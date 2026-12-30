"""Offline lifecycle of the native, globally discovered Codex advisors."""

from hashlib import sha256
import json
import os
from pathlib import Path
import re
import tempfile
import tomllib


FORMAT = "olympus-codex-native-v1"
GUIDE = "AGENTS.md"
STATE = ".olympus-codex.json"
LOCK = ".olympus-codex.lock"
MARKER = b"<!-- olympus:codex:"
BEGIN = MARKER + b"begin -->\n"
END = MARKER + b"end -->\n"


class Blocked(Exception):
    """Use bounded diagnostics without disclosing user instructions or configuration."""


def home():
    return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")


def _digest(data):
    return sha256(data).hexdigest()


def _read(path):
    if not path.exists():
        return None
    if path.stat().st_size > 1024 * 1024:
        raise Blocked("oversized Codex file")
    return path.read_bytes()


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise Blocked("duplicate ownership fields")
    return obj


def validate_home(root, source, renderer, sandbox):
    """Validate discovery roots without following redirects or exposing absolute paths."""
    user_home = Path.home()
    if ((not sandbox and (os.environ.get("CODEX_HOME") == "" or root != home()))
            or not root.is_absolute() or ".." in root.parts or root.parent == root
            or renderer._is_within(user_home, root) or renderer._is_within(root, source)
            or any(part.casefold() in {".opencode", ".git", ".agents"} for part in root.parts)):
        raise Blocked("unsafe Codex home")
    renderer._validate_output_path(root, directory=True)
    renderer._validate_output_path(root / STATE, directory=False, boundary=root)
    renderer._validate_output_path(root / "agents", directory=True, boundary=root)
    if (not root.is_dir() or os.path.lexists(root / ".git")
            or (root.name.casefold() == ".codex" and os.path.lexists(root.parent / ".git"))):
        raise Blocked("use an existing Codex home outside project configuration")


def split(raw, state):
    """Return the exact prefix, owned block and suffix. Never adopt existing markers."""
    text = raw or b""
    if not state:
        if b"<!-- olympus:" in text:
            raise Blocked("unowned Olympus marker")
        return text, None, b""
    start = BEGIN if state["guide_created"] else b"\n\n" + BEGIN
    prefix, first, rest = text.partition(start)
    body, last, suffix = rest.partition(END)
    if not first or not last or text.count(MARKER) != 2:
        raise Blocked("missing, modified or duplicate Olympus block")
    return prefix, first + body + last, suffix


def block(content, created):
    return (b"" if created else b"\n\n") + BEGIN + content.rstrip(b"\n") + b"\n" + END


def _check(root, guide, renderer):
    """Observe discovery settings without changing permissions or reading credentials."""
    if os.path.lexists(root / "AGENTS.override.md"):
        raise Blocked("AGENTS.override.md shadows AGENTS.md")
    if not (root / GUIDE).exists() and os.path.lexists(root / "CODEX.md"):
        raise Blocked("AGENTS.md would hide CODEX.md")
    guide.decode("utf-8")
    config = root / "config.toml"
    renderer._validate_output_path(config, directory=False, boundary=root)
    data = tomllib.loads((_read(config) or b"").decode("utf-8"))
    agents = data.get("agents", {})
    features = data.get("features", {})
    limit = data.get("project_doc_max_bytes", 32768)
    reserved = {"codex-" + role for role in renderer.CODEX_ADVISORS}
    if (not isinstance(agents, dict) or agents.get("enabled", True) is not True
            or not isinstance(features, dict) or features.get("multi_agent", True) is not True
            or any(type(agents[k]) is not int or agents[k] < 1
                   for k in ("max_depth", "max_threads", "max_concurrent_threads_per_session") if k in agents)
            or any(key.casefold() in reserved for key in agents)
            or type(limit) is not int or len(guide) > min(limit, 32768) or b"\0" in guide):
        raise Blocked("check global agent settings and instruction budget")
    directory = root / "agents"
    renderer._validate_output_path(directory, directory=True, boundary=root)
    expected = {f"{name}.toml" for name in reserved}
    if directory.exists():
        for count, path in enumerate(directory.iterdir(), 1):
            if count > 4096:
                raise Blocked("cannot bound agent discovery")
            if path.suffix.casefold() != ".toml" or path.name in expected:
                continue
            renderer._validate_output_path(path, directory=False, boundary=root)
            name = tomllib.loads((_read(path) or b"").decode("utf-8")).get("name")
            if (not isinstance(name, str) or not name.strip() or path.stem.casefold() in reserved
                    or name.strip().casefold() in reserved):
                raise Blocked("agent collision")


def _manifest(root, raw, files):
    if raw is None:
        return None
    data = json.loads(raw, object_pairs_hook=_unique)
    keys = {"format", "root", "files", "previous", "created", "guide_created", "originals"}
    if (not isinstance(data, dict) or set(data) != keys or data["format"] != FORMAT
            or data["root"] != _digest(os.fsencode(root)) or data["created"] not in ([], ["agents"])
            or type(data["guide_created"]) is not bool):
        raise Blocked("invalid or relocated Codex manifest")
    histories = [data["files"]]
    if data["previous"] is not None:
        histories.append(data["previous"])
    for hashes in histories:
        if (not isinstance(hashes, dict) or hashes.keys() != files.keys()
                or any(not isinstance(v, str) or not re.fullmatch("[a-f0-9]{64}", v) for v in hashes.values())):
            raise Blocked("invalid ownership hashes")
    originals = data["originals"]
    if originals is not None:
        if (not isinstance(originals, dict) or originals.keys() != files.keys()
                or not data["guide_created"] or data["created"]
                or any(not isinstance(v, str) or not v for v in originals.values())):
            raise Blocked("invalid adopted files")
        if MARKER.decode() in originals[GUIDE]:
            raise Blocked("invalid original guide")
        for name, content in originals.items():
            if name != GUIDE and tomllib.loads(content).get("name") != Path(name).stem:
                raise Blocked("invalid original advisor")
    return data


def _replace(path, expected, content, renderer):
    renderer._validate_output_path(path, directory=False)
    if _read(path) != expected:
        raise Blocked("Codex home changed during transaction")
    if content is None:
        path.unlink()
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        scratch = Path(stream.name)
    try:
        scratch.write_bytes(content)
        if expected is None:
            os.link(scratch, path)  # exclusive creation without replacing a late arrival
        else:
            if os.name == "posix" and path.name == GUIDE:
                scratch.chmod(path.stat().st_mode & 0o777)
            os.replace(scratch, path)
    finally:
        scratch.unlink(missing_ok=True)


def _apply(root, before, after, created, renderer):
    changed = [name for name in before if before[name] != after[name]]
    if not changed:
        return
    lock = root / LOCK
    lock.mkdir()
    made, done = [], []
    try:
        for name, expected in before.items():
            renderer._validate_output_path(root / name, directory=False)
            if _read(root / name) != expected:
                raise Blocked("Codex home changed since preflight")

        if after[STATE] is not None:
            _check(root, after[GUIDE], renderer)
        if after[STATE] is not None and before[STATE] is None:
            for name in created:
                (root / name).mkdir()
                made.append(name)
        for name in changed:
            _replace(root / name, before[name], after[name], renderer)
            done.append(name)
        if after[STATE] is not None:
            _check(root, after[GUIDE], renderer)
        for name, expected in after.items():
            renderer._validate_output_path(root / name, directory=False)
            if _read(root / name) != expected:
                raise Blocked("Codex verification failed")
    except BaseException as failure:
        try:
            for name in reversed(done):
                _replace(root / name, after[name], before[name], renderer)
            for name in reversed(made):
                (root / name).rmdir()
        except (OSError, Blocked, renderer.RenderError):
            raise Blocked("rollback unconfirmed, preserve lock and inspect Codex home") from None
        lock.rmdir()
        raise Blocked("transaction aborted, prior changes reversed") from failure
    if after[STATE] is None:
        for name in reversed(created):
            try:
                (root / name).rmdir()
            except OSError:
                pass  # preserve new or unrelated contents
    lock.rmdir()


def plan(args, source, renderer, report, *, sandbox=False):
    root = args.target
    if not hasattr(renderer, "codex_profiles"):
        raise Blocked("trusted checkout lacks native Codex profiles")
    output = renderer.codex_profiles(source)
    desired = {name: value.encode() for name, value in output.items()}
    advisors = [tomllib.loads(body) for name, body in output.items() if name != GUIDE]
    report.update(primary="inherited", scope="global", delegation_policy="native_first",
                  settings_changed=[], model=advisors[0]["model"],
                  specialists={doc["name"]: doc["model_reasoning_effort"] for doc in advisors})
    if args.action == "profiles":
        return
    validate_home(root, source, renderer, sandbox)
    if os.path.lexists(root / LOCK):
        raise Blocked("pending Codex transaction")
    for name in (*desired, STATE):
        renderer._validate_output_path(root / name, directory=False, boundary=root)
    before = {name: _read(root / name) for name in (*desired, STATE)}
    state = _manifest(root, before[STATE], desired)
    guide = before[GUIDE]
    prefix, current, suffix = split(guide, state)
    observed = {name: _digest(value) for name, value in before.items() if name not in (STATE, GUIDE) and value is not None}
    if current is not None:
        observed[GUIDE] = _digest(current)
    owned = state["files"] if state else {}
    created = state["created"] if state else ([] if (root / "agents").exists() else ["agents"])
    guide_created = state["guide_created"] if state else guide is None
    originals = state["originals"] if state else None
    exact = not state and all(before[name] is not None and before[name].replace(b"\r\n", b"\n") == value
                              for name, value in desired.items())
    if getattr(args, "adopt", False):
        if not exact or args.action != "install":
            raise Blocked("adoption requires the exact unmanaged guide and all five advisors")
        originals = {name: before[name].decode() for name in desired}
        prefix = b""
        observed = {}
        guide_created = True
    elif not state and guide and desired[GUIDE].strip() in guide.replace(b"\r\n", b"\n"):
        report["adoptable"] = bool(exact)
        if exact and args.action == "doctor":
            _check(root, guide, renderer)
            report.update(matches_source=True, ownership="unmanaged", owned=[], conflicts=[], rollback_available=False)
            return
        raise Blocked("existing delegation rules; preview install --adopt for a complete identical set")
    desired[GUIDE] = block(desired[GUIDE], guide_created)
    hashes = {name: _digest(value) for name, value in desired.items()}
    desired[GUIDE] = prefix + desired[GUIDE] + suffix
    conflicts = [name for name in desired if observed.get(name) != owned.get(name)]
    report.update(ownership="managed" if state else "unmanaged", owned=sorted(owned), conflicts=conflicts,
                  matches_source=bool(state and hashes == observed),
                  rollback_available=bool(state and state["previous"]), adoptable=bool(exact))
    if conflicts:
        raise Blocked("unowned, modified or missing Codex files")
    action = args.action
    if action != "uninstall":
        _check(root, desired[GUIDE], renderer)
    if action == "doctor":
        if not report["matches_source"]:
            raise Blocked("managed Codex files missing or different from source")
        return
    if action in ("update", "rollback") and not state:
        raise Blocked("managed installation required")
    if action == "uninstall":
        if not state:
            report["changes"] = []
            return before, before, []
        after = dict.fromkeys(before)
        if originals:
            after.update({name: value.encode() for name, value in originals.items()})
            after[GUIDE] = prefix + after[GUIDE] + suffix
        else:
            after[GUIDE] = (prefix + suffix) or (None if guide_created else b"")
    else:
        if action == "install" and state and hashes != owned:
            raise Blocked("use update to change a managed installation")
        if action == "rollback" and hashes != state["previous"]:
            raise Blocked("rollback requires the trusted previous --source")
        data = dict(format=FORMAT, root=_digest(os.fsencode(root)), files=hashes, created=created,
                    previous=None if not state or action == "rollback" else owned,
                    guide_created=guide_created, originals=originals)
        desired[STATE] = before[STATE] if hashes == owned else (json.dumps(data, sort_keys=True) + "\n").encode()
        if len(desired[STATE]) > 1024 * 1024:
            raise Blocked("ownership manifest exceeds the size limit")
        after = desired
    report["changes"] = [name for name in before if before[name] != after[name]]
    return before, after, created


def commit(root, prepared, renderer):
    """Publish exactly the preflighted file set after rechecking ownership."""
    _apply(root, *prepared, renderer)


def run(args, source, renderer):
    report = dict(harness="codex", action=args.action, activation="unverified; start a new Codex session",
                  mode="read-only" if args.action in ("profiles", "doctor") else "preview")
    args.target = home()
    try:
        prepared = plan(args, source, renderer, report)
        if args.execute and prepared is not None:
            commit(args.target, prepared, renderer)
            report["mode"] = "applied"
    except Blocked as exc:
        report["error"] = str(exc)
    except (OSError, ValueError, RecursionError, renderer.RenderError):
        report["error"] = "unsafe path, invalid input or filesystem error"
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        for key, value in report.items():
            print(f"{key}: {value}")
    return 1 if "error" in report else 0
