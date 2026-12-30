"""Start the Olympus OpenCode profile without modifying the user's ordinary client."""

import io
import json
import os
import queue
import re
import secrets
import shutil
import stat
import subprocess
import tempfile
import threading
from contextlib import contextmanager
from fnmatch import fnmatchcase
from pathlib import Path

from ... import global_readonly
from .inventory import read_agents
from .transition import guarded

PLUGIN = Path(__file__).with_name("native")
PARENTS = {"kael": "build", "atlas": "plan"}
OLYMPUS = (*PARENTS, "kovan", "veyra", "vera", "talos")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def profile_environment():
    """Use separate configuration, sessions, OAuth storage, state and caches in child processes."""
    env = os.environ.copy()
    require(not env.get("OPENCODE_CONFIG") and not env.get("OPENCODE_CONFIG_CONTENT"),
            "Unset OPENCODE_CONFIG and OPENCODE_CONFIG_CONTENT before starting Olympus.")
    config = global_readonly._opencode_root()
    ordinary = Path(env.get("OPENCODE_CONFIG_DIR") or
                    Path(env.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "opencode")
    require(ordinary.resolve() != config.resolve(), "OpenCode and Olympus need separate configuration directories.")
    global_readonly.verified_profile(config)
    # OpenCode gives OPENCODE_PASSWORD priority over OPENCODE_SERVER_PASSWORD.
    # Never use an inherited server credential for our two private endpoints.
    env.pop("OPENCODE_PASSWORD", None)
    env.pop("OPENCODE_SERVER_PASSWORD", None)
    env["OPENCODE_CONFIG_DIR"] = str(config)
    ordinary_data = Path(env.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "opencode"
    for key, default in (("XDG_DATA_HOME", ".local/share"), ("XDG_STATE_HOME", ".local/state"),
                         ("XDG_CACHE_HOME", ".cache")):
        home = Path(env.get(key) or Path.home() / default) / "olympus"
        global_readonly._root(home / "opencode")
        env[key] = str(home)
    # OpenCode V2 imports auth.json on first open. Isolate the data directory as well as the DB.
    db = Path(env["XDG_DATA_HOME"]) / "opencode" / "opencode.db"
    if env.get("OPENCODE_DB") and env["OPENCODE_DB"] != ":memory:":
        ordinary_db = ordinary_data / env["OPENCODE_DB"]
        require(ordinary_db.resolve() != db.resolve(), "OpenCode and Olympus need separate databases.")
    for path in (db, db.with_name("auth.json"), db.with_suffix(".db-wal"),
                 db.with_suffix(".db-shm"), db.with_suffix(".db-journal")):
        try:
            meta = path.lstat()
        except FileNotFoundError:
            continue
        require(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1
                and not getattr(meta, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                f"Unsafe Olympus storage file: {path}")
    env["OPENCODE_DB"] = str(db)
    return env


def executable():
    path = shutil.which("opencode")
    require(path, "OpenCode is not on PATH.")
    exe = Path(path).resolve()
    if exe.suffix.lower() in (".cmd", ".bat", ".ps1"):
        exe = exe.parent / "node_modules/@opencode/cli/bin/opencode.exe"
    require(exe.is_file(), "Install the native OpenCode executable.")
    return exe


def listing(exe, env, server=None):
    target = ["--server", server] if server else ["--standalone"]
    data = subprocess.check_output(
        [exe, "debug", "agents", *target],
        env=env,
        stderr=subprocess.DEVNULL,
        timeout=30,
    )
    rows = read_agents(io.BytesIO(data))
    agents = {row["id"]: row for row in rows}
    require(len(agents) == len(rows), "Ambiguous OpenCode agents.")
    return agents


def prompts(agents):
    result = {}
    for role, parent in PARENTS.items():
        item = agents.get(role, {})
        text = item.get("system")
        require(
            parent in agents
            and isinstance(text, str)
            and text.startswith("# " + role.title() + " "),
            "Missing Olympus primary or native parent. Check your OpenCode installation.",
        )
        require(
            not item.get("instructions")
            and item.get("mode") == ("all" if role == "atlas" else "primary"),
            "Conflicting primary instructions or mode.",
        )
        # Require the installed role-level denials, even if the plugin is unloaded.
        rules = item.get("permissions")
        require(
            isinstance(rules, list)
            and all(
                isinstance(r, dict) and isinstance(r.get("action"), str) for r in rules
            ),
            "Invalid agent permissions.",
        )
        for action in (
            "edit",
            "write",
            "shell",
            "execute",
            "patch",
            "apply_patch",
            "opencode_session_create",
            "opencode_worktree_create",
            "subagent",
        ):
            if action == "subagent" and role == "kael":
                continue
            guarded = False
            for rule in rules:
                if not fnmatchcase(action, rule["action"]):
                    continue
                if rule.get("effect") != "deny":
                    guarded = False
                elif rule.get("resource") == "*":
                    guarded = True
            require(
                guarded,
                f"Missing {role} denial for {action}. Update the Olympus resources or review overrides.",
            )
        result[role] = text
    return result


def verify_routing(original, current):
    """Only the six named delegation denials may differ from the original agent."""
    require(isinstance(current, list) and all(
        isinstance(rule, dict) and all(isinstance(rule.get(key), str) for key in ("action", "resource", "effect"))
        for rule in current
    ), "Invalid Build/Plan permissions.")
    remaining = list(current)
    for role in OLYMPUS:
        rule = {"action": "subagent", "resource": role, "effect": "deny"}
        require(rule in remaining, f"Missing Build/Plan permissions for {role}.")
        remaining.remove(rule)
        for item in reversed(current):
            if fnmatchcase("subagent", item["action"]) and fnmatchcase(role, item["resource"]):
                require(item["effect"] == "deny", f"Conflicting Build/Plan permissions for {role}.")
                break
    require(remaining == original, "Unexpected Build/Plan permissions change.")


def verify(before, after):
    require(before.keys() == after.keys(), "Agent roster changed.")
    for role in before:
        for field in ("permissions", "model", "mode"):
            if role in PARENTS.values() and field == "permissions":
                verify_routing(before[role].get(field, []), after[role].get(field, []))
                continue
            require(
                before[role].get(field) == after[role].get(field),
                f"Unexpected {role} {field} change.",
            )
        if role not in PARENTS:
            require(
                all(
                    before[role].get(field) == after[role].get(field)
                    for field in ("system", "instructions")
                ),
                f"Unexpected {role} prompt change.",
            )
    for role, text in prompts(before).items():
        item = after[role]
        instructions = item.get("instructions") or {}
        require(
            not item.get("system")
            and item.get("name") == role.title()
            and isinstance(instructions, dict)
            and isinstance(instructions.get("selected"), str)
            and text in instructions["selected"],
            f"Native {role} activation failed.",
        )
    require(
        not before["build"].get("system") and not before["plan"].get("system"),
        "A custom Build or Plan system prompt conflicts with native inheritance.",
    )
    build = before["build"].get("instructions") or {}
    require(isinstance(build, (dict, str)), "Unknown Build instruction format.")
    prefix = build if isinstance(build, str) else build.get("selected", "")
    require(
        isinstance(prefix, str)
        and after["kael"]["instructions"]["selected"].startswith(prefix),
        "Missing Build selection.",
    )
    plan = before["plan"].get("instructions")
    atlas = after["atlas"]["instructions"]
    require(
        isinstance(plan, dict)
        and isinstance(plan.get("selected"), str)
        and plan["selected"]
        and plan.get("unselected")
        and atlas["selected"].startswith(plan["selected"])
        and atlas.get("unselected") == plan["unselected"],
        "Missing Plan transitions.",
    )


@contextmanager
def server(exe, env, *, cwd=None, timeout=30):
    proc = subprocess.Popen(
        [exe, "serve", "--hostname", "127.0.0.1", "--port", "0"],
        env=env,
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    ready = queue.Queue()

    def drain():
        for line in proc.stdout:
            match = re.fullmatch(
                rb"server listening on (http://127\.0\.0\.1:[0-9]+)", line.strip()
            )
            if match:
                ready.put(match[1].decode())
        ready.put(None)

    reader = threading.Thread(target=drain, daemon=True)
    reader.start()
    try:
        url = ready.get(timeout=timeout)
        require(url and proc.poll() is None, "OpenCode server did not start.")
        yield url
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        reader.join(timeout=2)
        if not reader.is_alive():
            proc.stdout.close()


@contextmanager
def activate(exe, env):
    require((PLUGIN / "index.ts").is_file(), "Missing native Olympus plugin.")
    require(
        not env.get("OPENCODE_CONFIG_CONTENT"),
        "Existing inline OpenCode configuration cannot be replaced.",
    )
    require(
        subprocess.check_output([exe, "--version"], env=env, timeout=10).strip()
        == b"opencode v2.6.7",
        "Native primaries require OpenCode 2.6.7.",
    )
    before = listing(exe, env)
    active = prompts(before)
    with tempfile.TemporaryDirectory(prefix="olympus-native-") as tmp:
        source = Path(tmp) / "prompts.json"
        source.write_text(json.dumps(active), encoding="utf-8")
        overlay = {
            "agents": {role: {"system": ""} for role in PARENTS},
            "plugins": [{"package": str(PLUGIN), "options": {"prompts": str(source)}}],
        }
        client = {
            **env,
            "OPENCODE_SERVER_USERNAME": "opencode",
            "OPENCODE_SERVER_PASSWORD": secrets.token_hex(32),
        }
        upstream = {
            **client,
            "OPENCODE_SERVER_PASSWORD": secrets.token_hex(32),
            "OPENCODE_CONFIG_CONTENT": json.dumps(overlay),
        }
        with server(exe, upstream) as backend, guarded(backend, upstream, client) as url:
            after = listing(exe, client, url)
            verify(before, after)
            yield url, client, after


@contextmanager
def pinned_profile(env):
    """Keep the server's config and agents stable for its entire lifetime."""
    from ... import package_resources

    version = package_resources.installed_version()
    if os.name != "nt" or version is None:
        yield env
        return
    root = Path(env["OPENCODE_CONFIG_DIR"])
    receipt = global_readonly.verified_profile(root)
    require(json.loads(receipt)["installed_version"] == version, "Olympus changed. Launch again.")
    with tempfile.TemporaryDirectory(prefix="olympus-profile-") as tmp:
        snapshot = Path(tmp).resolve()
        for base, dirs, files in os.walk(root, onerror=_copy_error):
            folder = global_readonly._root(Path(base))
            for name in dirs:
                global_readonly._root(folder / name)
            relative = folder.relative_to(root)
            (snapshot / relative).mkdir(exist_ok=True)
            for name in files:
                if name == ".olympus-cli-edit.lock":
                    continue
                raw = global_readonly._read(root, (relative / name).as_posix())
                require(raw is not None, "Olympus changed. Launch again.")
                (snapshot / relative / name).write_bytes(raw)
        require(global_readonly.verified_profile(snapshot) == receipt, "Olympus changed. Launch again.")
        yield {**env, "OPENCODE_CONFIG_DIR": str(snapshot)}


def _copy_error(error):
    raise error


def run(check):
    exe = executable()
    try:
        profile = profile_environment()
        with pinned_profile(profile) as env, activate(exe, env) as (url, client, agents):
            require(all(role in agents for role in OLYMPUS), "Incomplete Olympus team.")
            if check:
                print("Verified Build, Plan, Kael and Atlas in the isolated Olympus profile.")
                print(f"Config: {profile['OPENCODE_CONFIG_DIR']}")
                print(f"Database: {client['OPENCODE_DB']}")
                return 0
            return subprocess.call([exe, "--server", url], env=client)
    except KeyboardInterrupt:
        return 130
    except (subprocess.SubprocessError, queue.Empty) as exc:
        raise ValueError("Could not verify the private OpenCode server.") from exc
