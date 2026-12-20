"""Explicit, offline, project-only Codex lifecycle. No client or provider calls."""

from hashlib import sha256
import json
import os
from pathlib import Path
import re
import tempfile

from . import diagnostics, skill
from .integrations import EvidenceError, inspect_evidence


FILES = ("AGENTS.md", *(f".codex/agents/{role}.toml" for role in ("atlas", "kovan", "talos", "vera", "veyra")))
SKILL_FILES = (skill.GUIDE, skill.POLICY, *FILES[1:])
STATE = ".olympus-codex.json"
LOCK = ".olympus-codex.lock"
DIRS = (".codex", ".codex/agents")


class Blocked(Exception):
    """Only fixed diagnostics and managed relative names can reach the user."""


def _digest(data):
    return sha256(data).hexdigest()


def _target(root, source, renderer):
    if not root.is_absolute() or ".." in root.parts or root == root.parent:
        raise Blocked("absolute project directory required")
    renderer._validate_output_path(root, directory=True)
    if not root.is_dir() or renderer._paths_overlap(root, source):
        raise Blocked("missing project or overlapping trusted source")
    home = Path.home()
    global_root = Path(os.environ.get("CODEX_HOME") or home / ".codex").absolute()
    if (renderer._paths_overlap(root, global_root) or renderer._is_within(home, root)
            or any(part.casefold() in {".codex", ".opencode", ".git", ".agents"} for part in root.parts)
            or any(os.path.lexists(root / name) for name in ("auth.json", "config.toml", "sessions"))):
        raise Blocked("global or ambiguous target")
    renderer._validate_output_path(root / STATE, directory=False, boundary=root)


def _read(path):
    if not path.exists():
        return None
    if path.stat().st_size > 1024 * 1024:
        raise Blocked("oversized project file")
    return path.read_bytes()


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise Blocked("duplicate ownership fields")
    return obj


def _manifest(root, raw):
    if raw is None:
        return None
    data = json.loads(raw, object_pairs_hook=_unique)
    if (not isinstance(data, dict) or set(data) != {"format", "root", "files", "previous", "created"}
            or data["format"] not in ("olympus-codex-v1", skill.FORMAT)
            or data["root"] != _digest(os.fsencode(root))):
        raise Blocked("invalid or relocated ownership manifest")
    explicit = data["format"] == skill.FORMAT
    extra = skill.DIRS if explicit else ()
    # Only trailing directories in either tree could have been created together.
    if data["created"] not in [list(DIRS[i:] + extra[j:]) for i in range(len(DIRS) + 1)
                               for j in range(len(extra) + 1)]:
        raise Blocked("invalid directory ownership")
    inventories = [data["files"]]
    if data["previous"] is not None:
        inventories.append(data["previous"])
    for hashes in inventories:
        if (not isinstance(hashes, dict) or hashes.keys() != set(SKILL_FILES if explicit else FILES)
                or any(not isinstance(v, str) or not re.fullmatch("[a-f0-9]{64}", v) for v in hashes.values())):
            raise Blocked("invalid ownership hashes")
    return data


def _replace(path, expected, content, renderer):
    renderer._validate_output_path(path, directory=False)
    if _read(path) != expected:
        raise Blocked("project changed during transaction")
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
            os.replace(scratch, path)
    finally:
        scratch.unlink(missing_ok=True)


def _apply(root, before, after, created, limit, renderer):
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
                raise Blocked("project changed since preflight")
        explicit = skill.GUIDE in before and after[STATE] is not None
        if explicit:
            skill.check(root, renderer, FILES[1:], before[STATE] is not None, limit, after[skill.GUIDE])
        if after[STATE] is not None and before[STATE] is None:
            for name in created:
                (root / name).mkdir()
                made.append(name)
        for name in changed:
            _replace(root / name, before[name], after[name], renderer)
            done.append(name)
        if explicit:
            skill.check(root, renderer, FILES[1:], True, limit, after[skill.GUIDE])
        for name, expected in after.items():
            renderer._validate_output_path(root / name, directory=False)
            if _read(root / name) != expected:
                raise Blocked("project verification failed")
    except BaseException as failure:
        try:
            for name in reversed(done):
                _replace(root / name, after[name], before[name], renderer)
            for name in reversed(made):
                (root / name).rmdir()
        except (OSError, Blocked, renderer.RenderError):
            raise Blocked("rollback unconfirmed, preserve lock and inspect project") from None
        lock.rmdir()
        raise Blocked("transaction aborted, prior changes reversed") from failure
    if after[STATE] is None:
        for name in reversed(created):
            try:
                (root / name).rmdir()
            except OSError:
                pass  # preserve new or unrelated contents
    lock.rmdir()


def plan(args, source, renderer, report):
    root = args.target
    _target(root, source, renderer)
    if os.path.lexists(root / LOCK):
        raise Blocked("pending project transaction")
    raw = _read(root / STATE)
    state = _manifest(root, raw)
    requested = getattr(args, "kael_skill", False)
    explicit = state["format"] == skill.FORMAT if state else requested
    if requested and not explicit:
        raise Blocked("remove the existing managed guide before switching to a skill")
    files = SKILL_FILES if explicit else FILES
    for name in files:
        renderer._validate_output_path(root / name, directory=False, boundary=root)
    before = {name: _read(root / name) for name in files}
    before[STATE] = raw
    report["entrypoint"] = "explicit_skill" if explicit else "project_guide"
    report["discovered"] = [name for name in files if before[name] is not None]
    observed = {name: _digest(before[name]) for name in report["discovered"]}
    owned = state["files"] if state else {}
    report["owned"] = sorted(owned)
    report["missing"] = sorted(set(files) - observed.keys())
    report["rollback_available"] = bool(state and state["previous"])
    report["conflicts"] = [name for name in files if observed.get(name) != owned.get(name)]
    report["profile"] = "experimental"
    report["primary"] = "inherited"
    report["specialists"] = dict(renderer.EXPERIMENTAL_EFFORTS)
    report["model"] = "gpt-6-luna"
    report["settings_changed"] = []
    action = args.action
    if action == "profiles":
        if report["conflicts"]:
            raise Blocked("cannot verify managed profile")
        return
    observations = {}
    limit = None
    if action != "uninstall" and not explicit:
        try:
            renderer.check_experimental_root(root, {root / name: None for name in FILES})
        except renderer.RenderError:
            report["conflicts"].append("shadowing guide, project configuration or extra agent")
    if action in ("doctor", "install", "update", "rollback"):
        local_skill = explicit and hasattr(renderer, "codex_skill_outputs")
        if args.host is None and not local_skill:
            raise Blocked("supply --host for the classic guide or use install --kael-skill")
        report["compatibility"] = "unverified or incompatible"
        host = None
        try:
            if args.host is not None:
                renderer._validate_output_path(args.host, directory=False)
                if not args.host.is_file() or args.host.stat().st_size > 65536:
                    raise Blocked("missing or oversized host observations")
                host = renderer.read_toml(args.host)
                observations = diagnostics.host_observations(host)
            render = renderer.codex_skill_outputs if local_skill else renderer.experimental_outputs
            output = render(source, host)
            limit = renderer.SKILL_BYTE_LIMIT if host is None else host["project_doc_max_bytes"]
        except (ValueError, renderer.RenderError):
            raise Blocked("check host discovery, instruction budget, model inventory and overrides") from None
        desired = {path.relative_to(source).as_posix(): value.encode() for path, value in output.items()}
        if desired.keys() != set(FILES):
            raise Blocked("unexpected Experimental roster")
        if explicit:
            skill.render(desired)
            try:
                skill.check(root, renderer, FILES[1:], bool(state), limit, desired[skill.GUIDE])
            except skill.Conflict as exc:
                report["conflicts"].append(str(exc))
            except (ValueError, OSError, renderer.RenderError, RecursionError):
                report["conflicts"].append("cannot verify project guides, configuration, agents or skills")
        if not report["conflicts"]:
            report["compatibility"] = ("local files checked; runtime unverified" if host is None
                                       else "compatible with supplied observations only")
        hashes = {name: _digest(value) for name, value in desired.items()}
        report["matches_source"] = bool(state and hashes == observed)
    if action in ("doctor", "integrations") and not (report["conflicts"] and args.read):
        report.update(inspect_evidence(args, renderer))
        kovan = ".codex/agents/kovan.toml"
        intact = kovan in owned and kovan not in report["conflicts"]
        report["evospec_direct"] = diagnostics.diagnose(
            root, renderer, observations, report["integrations"]["evospec"], before[kovan] if intact else None
        )
        if explicit and action == "doctor":
            direct = report["evospec_direct"]
            ready = (local_skill and not report["conflicts"] and report.get("matches_source")
                     and direct["installation"] == "files_match" and direct["runtime_binding"] != "stale"
                     and direct["effective_shell"] != "reported_no"
                     and direct["skill_discovery"] != "reported_no"
                     and direct["execution"] != "reported_no" and direct["kovan_configured_shell"] == "disabled")
            direct["handoff"] = "native_thread" if ready else "unavailable"
    if report["conflicts"]:
        raise Blocked("unowned, modified, missing or shadowed project files")
    if action == "integrations":
        return
    if action == "doctor":
        if not state or not report["matches_source"]:
            raise Blocked("missing installation or different source revision")
        return
    if action in ("update", "rollback") and not state:
        raise Blocked("managed installation required")
    dirs = DIRS + skill.DIRS if explicit else DIRS
    created = state["created"] if state else [name for name in dirs if not (root / name).exists()]
    if action == "uninstall":
        after = dict.fromkeys(before)
    else:
        if action == "install" and state and owned != hashes:
            raise Blocked("use update to change a managed installation")
        if action == "rollback" and hashes != state["previous"]:
            raise Blocked("rollback requires the trusted previous --source and matching host observations")
        previous = None if not state or action == "rollback" else state["files"]
        data = {"format": skill.FORMAT if explicit else "olympus-codex-v1", "root": _digest(os.fsencode(root)),
                "files": hashes, "previous": previous, "created": created}
        desired[STATE] = before[STATE] if hashes == owned else (json.dumps(data, sort_keys=True) + "\n").encode()
        after = desired
    if action == "install" and not state:
        report["create_directories"] = created
    elif action == "uninstall" and state:
        report["remove_if_empty"] = list(reversed(created))
    report["changes"] = [name for name in before if before[name] != after[name]]
    return before, after, created, limit


def commit(root, prepared, renderer):
    """Publish exactly the preflighted file set after rechecking ownership."""
    _apply(root, *prepared, renderer)


def run(args, source, renderer):
    report = dict(harness="codex", action=args.action, route="offline_profile",
                  routes={"native_session": "codex", "offline_profile": "olympus codex install",
                          "isolated_proposal": "olympus codex work"},
                  activation="unknown, no client started",
                  mode="read-only" if args.action in ("profiles", "doctor", "integrations") else "preview",
                  safeguards="unverified sandbox, approvals, tool isolation, MCP and child depth",
                  compatibility="unknown", pilot="blocked")
    try:
        if not all(hasattr(renderer, key) for key in ("experimental_outputs", "check_experimental_root",
                                                      "EXPERIMENTAL_EFFORTS", "RenderError")):
            raise Blocked("trusted source lacks Experimental Codex support")
        prepared = plan(args, source, renderer, report)
        if args.execute and prepared is not None:
            commit(args.target, prepared, renderer)
            report["mode"] = "applied"
    except (Blocked, EvidenceError) as exc:
        report["error"] = str(exc)
    except (OSError, ValueError, RecursionError, renderer.RenderError):
        report["error"] = "unsafe path, invalid input or filesystem error"
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        for key, value in report.items():
            print(f"{key}: {value}")
    return 1 if "error" in report else 0
