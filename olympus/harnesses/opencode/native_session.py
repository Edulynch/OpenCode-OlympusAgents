"""One OpenCode process with additive Build and Plan instructions."""

import io
import json
import os
import queue
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
from contextlib import contextmanager
from fnmatch import fnmatchcase
from pathlib import Path

from .inventory import read_agents
from .transition import guarded

PLUGIN = Path(__file__).with_name("native")
PARENTS = {"kael": "build", "atlas": "plan"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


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


def verify(before, after):
    require(before.keys() == after.keys(), "Agent roster changed.")
    for role in before:
        for field in ("permissions", "model", "mode"):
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
def server(exe, env):
    proc = subprocess.Popen(
        [exe, "serve", "--hostname", "127.0.0.1", "--port", "0"],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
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
        url = ready.get(timeout=30)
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


def run(check):
    exe = executable()
    try:
        with activate(exe, os.environ) as (url, client, _):
            if check:
                print(
                    "Verified Kael on Build and Atlas on Plan with unchanged permissions."
                )
                return 0
            return subprocess.call([exe, "--server", url], env=client)
    except KeyboardInterrupt:
        return 130
    except (subprocess.SubprocessError, queue.Empty) as exc:
        raise ValueError("Could not verify the private OpenCode server.") from exc
