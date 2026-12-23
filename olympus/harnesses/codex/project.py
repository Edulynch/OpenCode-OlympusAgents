"""Explicit, offline Codex lifecycle. No client or provider calls."""

from hashlib import sha256
import json
import os
from pathlib import Path
import re
import tempfile

from . import defaults, diagnostics, skill
from .integrations import EvidenceError, inspect_evidence


FILES = ("AGENTS.md", *(f".codex/agents/{role}.toml" for role in ("atlas", "kovan", "talos", "vera", "veyra")))
SKILL_FILES = (skill.GUIDE, skill.POLICY, *FILES[1:])
GLOBAL_FILES = (defaults.GUIDE, *(name.removeprefix(".codex/") for name in FILES[1:]))
CLASSIC = "olympus-codex-v1"
STATE = ".olympus-codex.json"
LOCK = ".olympus-codex.lock"
DIRS = (".codex", ".codex/agents")
LAYOUTS = {
    CLASSIC: (FILES, DIRS, "project_guide"),
    skill.FORMAT: (SKILL_FILES, DIRS + skill.DIRS, "explicit_skill"),
    defaults.PROJECT: (FILES, DIRS, "default_kael"),
    defaults.GLOBAL: (GLOBAL_FILES, ("agents",), "default_kael"),
}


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


def _manifest(root, raw, global_scope=False):
    if raw is None:
        return None
    data = json.loads(raw, object_pairs_hook=_unique)
    formats = (defaults.GLOBAL,) if global_scope else (CLASSIC, skill.FORMAT, defaults.PROJECT)
    if not isinstance(data, dict) or data.get("format") not in formats:
        raise Blocked("invalid or mismatched Codex scope")
    automatic = data["format"] in (defaults.PROJECT, defaults.GLOBAL)
    keys = {"format", "root", "files", "previous", "created"}
    if automatic:
        keys.add("guide_created")
    if (set(data) != keys or (automatic and type(data["guide_created"]) is not bool)
            or data["root"] != _digest(os.fsencode(root))):
        raise Blocked("invalid or relocated ownership manifest")
    files, _, _ = LAYOUTS[data["format"]]
    extra = skill.DIRS if data["format"] == skill.FORMAT else ()
    # Only trailing directories in either tree could have been created together.
    dirs = ("agents",) if global_scope else DIRS
    if data["created"] not in [list(dirs[i:] + extra[j:]) for i in range(len(dirs) + 1)
                               for j in range(len(extra) + 1)]:
        raise Blocked("invalid directory ownership")
    inventories = [data["files"]]
    if data["previous"] is not None:
        inventories.append(data["previous"])
    for hashes in inventories:
        if (not isinstance(hashes, dict) or hashes.keys() != set(files)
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
            if os.name == "posix" and path.name == defaults.GUIDE:
                scratch.chmod(path.stat().st_mode & 0o777)
            os.replace(scratch, path)
    finally:
        scratch.unlink(missing_ok=True)


def _apply(root, before, after, created, limit, profile, renderer):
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
        def recheck(installed):
            if after[STATE] is None:
                return
            defaults.check_other_scope(root, profile == defaults.GLOBAL, STATE, LOCK)
            if profile == skill.FORMAT:
                skill.check(root, renderer, FILES[1:], installed, limit, after[skill.GUIDE])
            elif profile in (defaults.PROJECT, defaults.GLOBAL):
                files = GLOBAL_FILES if profile == defaults.GLOBAL else FILES
                defaults.check(root, renderer, files[1:], limit, after[defaults.GUIDE], profile == defaults.GLOBAL)

        recheck(before[STATE] is not None)
        if after[STATE] is not None and before[STATE] is None:
            for name in created:
                (root / name).mkdir()
                made.append(name)
        for name in changed:
            _replace(root / name, before[name], after[name], renderer)
            done.append(name)
        recheck(True)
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
    global_scope = getattr(args, "global_scope", False)
    if global_scope:
        defaults.validate_home(root, source, renderer)
        renderer._validate_output_path(root / STATE, directory=False, boundary=root)
        report["location"] = "CODEX_HOME" if os.environ.get("CODEX_HOME") else "~/.codex"
    else:
        _target(root, source, renderer)
    if os.path.lexists(root / LOCK):
        raise Blocked("pending project transaction")
    raw = _read(root / STATE)
    state = _manifest(root, raw, global_scope)
    requested = None
    if global_scope:
        requested = defaults.GLOBAL
    elif getattr(args, "kael_default", False):
        requested = defaults.PROJECT
    elif getattr(args, "kael_skill", False):
        requested = skill.FORMAT
    profile = state["format"] if state else requested or CLASSIC
    if requested and profile != requested:
        raise Blocked("remove the existing managed profile before switching entrypoints")
    explicit = profile == skill.FORMAT
    automatic = profile in (defaults.PROJECT, defaults.GLOBAL)
    files, dirs, entrypoint = LAYOUTS[profile]
    for name in files:
        renderer._validate_output_path(root / name, directory=False, boundary=root)
    before = {name: _read(root / name) for name in files}
    before[STATE] = raw
    report["scope"] = "global" if global_scope else "project"
    report["entrypoint"] = entrypoint
    report["discovered"] = [name for name in files if before[name] is not None]
    observed = {name: _digest(before[name]) for name in report["discovered"]}
    if automatic:
        guide_created = state["guide_created"] if state else before[defaults.GUIDE] is None
        prefix, current, suffix = defaults.split(before[defaults.GUIDE], state)
        observed.pop(defaults.GUIDE, None)
        if current is not None:
            observed[defaults.GUIDE] = _digest(current)
        report["guide_ownership"] = "managed_block"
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
    if action != "uninstall" and profile == CLASSIC:
        try:
            renderer.check_experimental_root(root, {root / name: None for name in FILES})
        except renderer.RenderError:
            report["conflicts"].append("shadowing guide, project configuration or extra agent")
    if action in ("doctor", "install", "update", "rollback"):
        defaults.check_other_scope(root, global_scope, STATE, LOCK)
        local_skill = explicit and hasattr(renderer, "codex_skill_outputs")
        if automatic and not hasattr(renderer, "codex_default_outputs"):
            raise Blocked("trusted source lacks default Kael support")
        if args.host is None and not (local_skill or automatic):
            raise Blocked("supply --host for the classic guide or use install --default or --kael-skill")
        report["compatibility"] = "unverified or incompatible"
        host = None
        try:
            if args.host is not None:
                renderer._validate_output_path(args.host, directory=False)
                if not args.host.is_file() or args.host.stat().st_size > 65536:
                    raise Blocked("missing or oversized host observations")
                host = renderer.read_toml(args.host)
                observations = diagnostics.host_observations(host)
            if automatic:
                output = renderer.codex_default_outputs(source, host, global_scope=global_scope)
            else:
                render = renderer.codex_skill_outputs if local_skill else renderer.experimental_outputs
                output = render(source, host)
            limit = renderer.SKILL_BYTE_LIMIT if host is None else host["project_doc_max_bytes"]
        except (ValueError, renderer.RenderError):
            raise Blocked("check host discovery, instruction budget, model inventory and overrides") from None
        desired = {path.relative_to(source).as_posix(): value.encode() for path, value in output.items()}
        if desired.keys() != set(FILES):
            raise Blocked("unexpected Experimental roster")
        if automatic:
            if global_scope:
                desired = {name.removeprefix(".codex/"): value for name, value in desired.items()}
            desired[defaults.GUIDE] = defaults.block(desired[defaults.GUIDE], guide_created)
            combined = prefix + desired[defaults.GUIDE] + suffix
            defaults.check(root, renderer, files[1:], limit, combined, global_scope)
        elif explicit:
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
        if automatic:
            desired[defaults.GUIDE] = combined
        report["matches_source"] = bool(state and hashes == observed)
    if action in ("doctor", "integrations") and not (report["conflicts"] and args.read):
        report.update(inspect_evidence(args, renderer))
        kovan = "agents/kovan.toml" if global_scope else ".codex/agents/kovan.toml"
        intact = kovan in owned and kovan not in report["conflicts"]
        direct_root = defaults.direct_project(root, renderer) if global_scope else root
        report["evospec_direct"] = diagnostics.diagnose(
            direct_root, renderer, observations, report["integrations"]["evospec"], before[kovan] if intact else None
        )
        if (explicit or automatic) and action == "doctor":
            direct = report["evospec_direct"]
            ready = ((local_skill or automatic) and not report["conflicts"] and report.get("matches_source")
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
        if global_scope:
            policy = source / "olympus/harnesses/codex/adaptive-global.md"
            if policy.is_file():
                adaptive = renderer.read_text(policy).strip().encode()
                if adaptive and adaptive in desired[defaults.GUIDE]:
                    report["delegation_policy"] = "adaptive"
        return
    if action in ("update", "rollback") and not state:
        raise Blocked("managed installation required")
    created = state["created"] if state else [name for name in dirs if not (root / name).exists()]
    if action == "uninstall":
        after = dict.fromkeys(before)
        if automatic:
            after[defaults.GUIDE] = (prefix + suffix) or (None if guide_created else b"")
    else:
        if action == "install" and state and owned != hashes:
            raise Blocked("use update to change a managed installation")
        if action == "rollback" and hashes != state["previous"]:
            raise Blocked("rollback requires the trusted previous --source and matching host observations")
        previous = None if not state or action == "rollback" else state["files"]
        data = {"format": profile, "root": _digest(os.fsencode(root)),
                "files": hashes, "previous": previous, "created": created}
        if automatic:
            data["guide_created"] = guide_created
        desired[STATE] = before[STATE] if hashes == owned else (json.dumps(data, sort_keys=True) + "\n").encode()
        after = desired
    if action == "install" and not state:
        report["create_directories"] = created
    elif action == "uninstall" and state:
        report["remove_if_empty"] = list(reversed(created))
    report["changes"] = [name for name in before if before[name] != after[name]]
    return before, after, created, limit, profile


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
    except (Blocked, EvidenceError, skill.Conflict) as exc:
        report["error"] = str(exc)
    except (OSError, ValueError, RecursionError, renderer.RenderError):
        report["error"] = "unsafe path, invalid input or filesystem error"
    if args.action == "doctor":
        from ... import readiness
        matched = report.get("matches_source") and not report.get("conflicts") and "error" not in report
        report["capability"] = readiness.describe(
            "codex", "offline_profile", "kael", "discover", "READY" if matched else "BLOCKED",
            "The managed guidance matches its source." if matched else "Guidance is missing or differs from source.",
            "Check the requested operation independently." if matched else "Inspect the reported profile conflicts.",
            evidence="managed files only", scope="global" if args.global_scope else "project")
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        for key, value in report.items():
            if key == "capability":
                readiness.show(value)
            else:
                print(f"{key}: {value}")
    return 1 if "error" in report else 0
