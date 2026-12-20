"""Read-only assessment of a single native Codex request. Never issue a grant."""

import json
import os
from pathlib import Path

from ... import readiness
from .changes import WorkError, proposal, snapshot


EFFECTS = {
    "kael": {"scope", "delegate", "read"},
    "atlas": {"plan", "read"},
    "veyra": {"read"},
    "kovan": {"read", "propose", "write"},
    "vera": {"review"},
    "talos": {"audit"},
}
FIELDS = {"trusted_root", "task", "actor", "parent", "effect", "path", "mode", "sandbox",
          "approval", "native", "tools", "inherited"}
TOOLS = {"kael": {"delegate", "read"}, "atlas": {"read"}, "veyra": {"read"},
         "kovan": {"read", "edit"}, "vera": set(), "talos": set()}


def _inventory(data):
    tools = data["tools"]
    if data["inherited"] != [] or not isinstance(tools, dict) or not tools.keys() <= TOOLS.keys():
        return False
    # Unrelated specialists are optional for an independent operation.
    if data["actor"] not in tools:
        return False
    if data["effect"] == "delegate" and tools.keys() != TOOLS.keys():
        return False
    if data["actor"] != "kael" and "kael" not in tools:
        return False
    for role, routes in tools.items():
        if not isinstance(routes, list) or any(not isinstance(r, str) or r not in TOOLS[role] for r in routes):
            return False
    return data["sandbox"] != "read-only" or "edit" not in tools.get("kovan", [])


def assess(args, renderer, report):
    root = args.target.absolute()
    host = args.host
    if not args.task or not args.task.strip() or len(args.task) > 4096 or not host:
        raise WorkError("Supply a bounded --task and external --host observations.")
    renderer._validate_output_path(host, directory=False)
    if not host.is_file() or host.stat().st_size > 65536 or renderer._is_within(host.resolve(), root.resolve()):
        raise WorkError("Use a small external --host TOML file.")
    data = renderer.read_toml(host)
    native = data.get("native")
    if data.get("actor") in (*EFFECTS, "nox"):
        report["actor"] = data["actor"]
    if data.get("effect") in ("scope", "delegate", "read", "plan", "propose", "write", "review",
                              "audit", "shell", "test"):
        report["effect"] = data["effect"]
    if native in ("deny", "cancelled", "pending", "expired"):
        report["native_consent"] = native
        return native
    if (set(data) - {"edits"} != FIELDS or not all(isinstance(data[k], str) for k in FIELDS - {"tools", "inherited"})
            or native != "allow" or data["mode"] not in ("assisted", "exclusive")
            or data["approval"] not in ("on-request", "never")
            or data["sandbox"] not in ("workspace-write", "read-only")):
        return "blocked"
    report.update(native_consent="reported_allow", sandbox=data["sandbox"])
    home = Path.home()
    global_root = Path(os.environ.get("CODEX_HOME") or home / ".codex").absolute()
    if (not Path(data["trusted_root"]).is_absolute() or Path(data["trusted_root"]) != root
            or data["task"] != args.task or ".." in root.parts or renderer._is_within(home, root)
            or renderer._paths_overlap(root, global_root)
            or any(part.casefold() in {".codex", ".agents", ".git", ".opencode"} for part in root.parts)):
        return "scope_mismatch"
    actor, effect, path = data["actor"], data["effect"], data["path"]
    if (effect not in EFFECTS.get(actor, ()) or data["parent"] != ("user" if actor == "kael" else "kael")
            or ("edits" in data and effect != "propose")):
        return "deny"
    editing = effect in ("write", "propose")
    selection = ([("edit", name) for name in args.file] + [("new", name) for name in args.new]
                 + [("context", name) for name in args.context])
    if len(selection) != 1 or path != selection[0][1] or editing != (selection[0][0] != "context"):
        return "scope_mismatch"
    if not _inventory(data):
        return "unverified_routes"
    available = data["tools"][actor]
    if effect in ("read", "delegate") and effect not in available:
        return "blocked"
    if effect == "write" and (data["sandbox"] != "workspace-write" or "edit" not in available):
        return "write_unavailable"
    if effect == "write" and data["mode"] == "exclusive":
        # A local inventory cannot establish native identity or exclusive enforcement.
        return "exclusive_unverified"
    sources = snapshot(root, selection, renderer)
    report["files"] = [src.describe() for src in sources.values()]
    if "edits" in data:
        if not args.json:
            raise WorkError("Review supplied edits with --json. The diff can contain project text.")
        patch, _ = proposal(sources, data["edits"])
        if snapshot(root, selection, renderer) != sources:
            return "scope_mismatch"
        report["proposal"] = patch.decode("utf-8")
    return "assisted"


def _capability(report):
    decision = report["decision"]
    state = "BLOCKED"
    reason = report.get("error", "The native operation is blocked.")
    recovery = "Check the role, project and exact task scope."
    if decision == "assisted":
        state = "LIMITED"
        reason = "Scope matches supplied observations only."
        recovery = "Confirm effective permissions in the active client before acting."
    elif decision in ("deny", "cancelled", "expired"):
        reason = f"Operation stopped ({decision})."
        recovery = "Do not retry or switch routes."
    elif decision == "pending":
        reason, recovery = "Native consent is pending.", "Wait for the original request."
    elif decision in ("exclusive_unverified", "unverified_routes"):
        state = "UNVERIFIED"
        reason = ("Exclusive writing is unproven." if decision == "exclusive_unverified"
                  else "The required roles or tool boundaries are unverified.")
        recovery = "Inspect the effective role inventory and inherited tools."
    elif decision == "write_unavailable":
        reason = "The selected route cannot write this file."
    elif decision == "scope_mismatch":
        reason = "The observation does not match this task, path or project."
    return readiness.describe(
        "codex", report["route"], report.get("actor"), report.get("effect"), state, reason, recovery,
        evidence="supplied host observations", scope="single request, freshness unknown",
        consent=report.get("native_consent", "unknown"), sandbox=report.get("sandbox"))


def run(args, renderer):
    report = dict(action="assess", route="native_session", mode="read-only", write_granted=False,
                  project_modified=False, isolation="unverified", decision="blocked")
    try:
        report["decision"] = assess(args, renderer, report)
    except WorkError as exc:
        report["error"] = str(exc)
    except (OSError, ValueError, RecursionError, renderer.RenderError):
        report["error"] = "Invalid or unsafe observation file or target."
    if report["decision"] in ("exclusive_unverified", "unverified_routes", "write_unavailable"):
        report["alternative"] = "Review a separate olympus codex work preview without --run."
    report["capability"] = _capability(report)
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        print("Native assessment only. No write granted.")
        readiness.show(report["capability"])
        for key in ("decision", "alternative", "error"):
            if key in report:
                print(f"{key}: {report[key]}")
    return int(report["decision"] != "assisted")
