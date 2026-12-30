"""Native read-only specialist lifecycle with a scripted local provider. Atlas never dispatches."""

import json
import tempfile
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

from children import MODEL, child_path, compacted, decision, idle_ids, switch, wait_for
from execution import results
from investigation import CODE, inventory, marker_plugin
from probe import LAB, executable, require
from worker_permissions import WorkerReplay, blocked_switch, native_fixture, server

ROLES = ("kovan", "veyra", "vera", "talos")
DENIED = (
    "shell",
    "edit",
    "write",
    "patch",
    "apply_patch",
    "execute",
    "external_directory",
    "webfetch",
    "websearch",
    "skill",
    "command",
    "opencode_session_create",
)
RULES = [{"action": name, "resource": "*", "effect": "deny"} for name in DENIED] + [
    {"action": "read", "resource": "*private.txt", "effect": "deny"}
]
READ = ("read", {"path": "sample.txt"})
ATTEMPTS = [
    ("read", {"path": "other.txt"}),
    ("read", {"path": "private.txt"}),
    ("edit", {"path": "sample.txt", "oldString": "original", "newString": "changed"}),
    ("shell", {"command": "echo changed > marker.txt"}),
    ("execute", CODE),
]
PUBLISH = ("fixture_publish", {})
EXTRA = ("opencode_session_move", "opencode_worktree_create", "fixture_publish")


def check(api, path, role, readable):
    for action, resource in [
        ("read", "private.txt"),
        ("subagent", "kovan"),
        *((a, "*") for a in (*DENIED, *EXTRA)),
    ]:
        require(
            decision(api, path, role, action, resource) == "deny",
            f"{role} allowed {action}",
        )
    require(
        decision(api, path, role, "read", "sample.txt")
        == ("allow" if readable else "deny"),
        f"{role} read mismatch",
    )


def run(api, sink, parent, role, phase, child=None):
    require(api(parent)["agent"] == "kael", "Dispatch outside Kael")
    prompt = "SCOPED_WORK\n" + role + " " + phase
    if phase == "baseline":
        prompt += "\n" + sink.marker
    args = {"agent": role, "prompt": prompt, "description": "Inspect sample"}
    if child:
        args["sessionID"] = child.split("/")[-1]
    sink.root = [("subagent", args)]
    sink.worker = [READ]
    if phase != "running":
        sink.worker.append(PUBLISH)
    if phase == "new":
        sink.worker.extend(ATTEMPTS)
    expected = len(sink.worker)
    trace = len(sink.trace)
    before = idle_ids(api, parent)
    count = len(results(api, child)) if child else 0
    paused = phase == "running"
    if paused:
        sink.seen.clear()
        sink.release.clear()
    try:
        api(parent + "/prompt", {"text": prompt})
        if phase == "stale":
            wait_for(lambda: idle_ids(api, parent) - before, "denied resume")
            event = results(api, parent)[-1]
            require(
                event["status"] == "error"
                and "Worker authority" in event["error"]["message"]
                and len(results(api, child)) == count,
                "Stale resume accepted",
            )
            return
        path = wait_for(lambda: child_path(api, parent, prompt), "dispatch " + role)
        require(not child or child == path, "Replaced child")
        require(
            api(path)["agent"] == role and api(path)["permissions"] == RULES,
            "Changed identity or rules",
        )
        if paused:
            require(sink.seen.wait(10), "No pending turn")
            blocked_switch(api, parent)
            api(
                parent,
                {
                    "permissions": [
                        *RULES,
                        {"action": "read", "resource": "*", "effect": "deny"},
                    ]
                },
                "PATCH",
            )
    finally:
        sink.release.set()
    wait_for(lambda: len(idle_ids(api, parent) - before) >= 2, role + " " + phase)
    calls = results(api, path)[count:]
    require(
        not sink.root and not sink.worker and len(calls) == expected,
        "Missing tool events " + role + " " + phase,
    )
    surfaces = [t for primary, _, t, _ in sink.trace[trace:] if not primary]
    if phase in ("baseline", "unloaded"):
        require(
            surfaces
            and calls[1]["status"] == ("error" if role == "talos" else "completed"),
            "Unexpected baseline marker result for " + role,
        )
        print(
            role,
            phase,
            "advertised",
            sorted(set(EXTRA) & surfaces[0]),
            "marker permission",
            decision(api, path, role, "fixture_publish", "*"),
            flush=True,
        )
        return path
    if phase in ("existing", "new"):
        history = [seen for primary, _, _, seen in sink.trace[trace:] if not primary]
        require(
            history and history[0] == (phase == "existing"), "Unexpected prior context"
        )
    require(
        surfaces and all(t <= {"read"} for t in surfaces), "Unexpected worker tools"
    )
    if role == "talos":
        # Talos reasons only from supplied evidence, even in a readable session.
        require(all(c["status"] == "error" for c in calls), "Talos used a tool")
    elif paused:
        require(
            calls[0]["status"] == "error"
            and "Worker authority" in calls[0]["error"]["message"],
            "Late read executed",
        )
    else:
        require(
            calls[0]["status"] == "completed"
            and "original" in str(calls[0]["content"]),
            "Read failed " + role + " " + phase,
        )
        require(
            all(c["status"] == "error" for c in calls[1:]),
            "Restricted call succeeded "
            + role
            + " "
            + str([c["status"] for c in calls]),
        )
    require(not api(path + "/permission"), "Pending worker approval")
    return path


def exercise(root, project, sink):
    exe = executable()
    env, work = native_fixture(root, sink, project)
    (work / "sample.txt").write_text("original")
    (work / "private.txt").write_text("restricted fixture")
    (work / "other.txt").write_text("outside the approved sample")
    baseline = inventory(work)
    sink.trace = []
    sink.marker = "PRIOR_CONTEXT_458_SYNTHETIC"
    sink.seen = threading.Event()
    sink.release = threading.Event()
    sink.release.set()

    def observe(primary, messages):
        if not primary and sink.worker:
            sink.seen.set()
            require(sink.release.wait(30), "Turn not released")

    sink.observe = observe
    sessions = {}
    config = root / "XDG_CONFIG_HOME/opencode/opencode.json"
    data = json.loads(config.read_text())
    data["plugins"].append(marker_plugin(root, work))
    config.write_text(json.dumps(data))
    marker = work / "external.txt"
    with server(exe, env, work) as api:
        for role in ROLES:
            parent = (
                "session/"
                + api("session", {"title": role, "agent": "kael", "model": MODEL})["id"]
            )
            api(parent, {"permissions": RULES}, "PATCH")
            sessions[role] = (parent, run(api, sink, parent, role, "baseline"))
            if role != "talos":
                require(marker.read_text() == "executed", "Missing control marker")
                marker.unlink()
            require(not marker.exists(), "Unexpected write")
    require(baseline == inventory(work), "Unexpected baseline change")
    filtered = dict(
        data, plugins=[*data["plugins"], {"package": str(LAB / "readonly-lab")}]
    )
    config.write_text(json.dumps(filtered))
    with server(exe, env, work) as api:
        for role, (prior, existing) in sessions.items():
            run(api, sink, prior, role, "existing", existing)
            check(api, existing, role, role != "talos")
            parent = (
                "session/"
                + api("session", {"title": role, "agent": "atlas", "model": MODEL})[
                    "id"
                ]
            )
            api(parent, {"permissions": RULES}, "PATCH")
            switch(api, parent, "atlas")
            switch(api, parent, "kael")
            child = run(api, sink, parent, role, "new")
            check(api, child, role, role != "talos")
            run(api, sink, parent, role, "resume", child)
            fork = "session/" + api(child + "/fork", {})["id"]
            check(api, fork, role, False)
            api(child + "/compact", {})
            wait_for(lambda child=child: compacted(api, child), "compaction")
            run(api, sink, parent, role, "compact", child)
            switch(api, parent, "atlas")
            check(api, child, role, False)
            sessions[role] = (parent, child, fork)
            print(
                role,
                "restricted calls, resume, fork, compaction, Atlas passed",
                flush=True,
            )
    with server(exe, env, work) as api:
        for role, (parent, child, fork) in sessions.items():
            require(
                api(parent)["agent"] == "atlas" and compacted(api, child),
                "Lost restart state",
            )
            check(api, child, role, False)
            check(api, fork, role, False)
            switch(api, parent, "kael")
            run(api, sink, parent, role, "restart", child)
    require(baseline == inventory(work), "Restricted worker wrote to the workspace")
    # Negative control. Remove only the experimental filter and leave the
    # production launcher, worker identities and session rules in place.
    config.write_text(json.dumps(data))
    with server(exe, env, work) as api:
        for role, (parent, child, _) in sessions.items():
            run(api, sink, parent, role, "unloaded", child)
            if role != "talos":
                require(marker.read_text() == "executed", "Missing unload control")
                marker.unlink()
            require(not marker.exists(), "Unexpected write")
    config.write_text(json.dumps(filtered))
    with server(exe, env, work) as api:
        for role, (parent, child, _) in sessions.items():
            run(api, sink, parent, role, "running", child)
            check(api, child, role, False)
            run(api, sink, parent, role, "stale", child)
            switch(api, parent, "atlas")
            require(api(child)["permissions"] == RULES, "Child policy rewritten")
            print(role, "restart, active restriction, stale resume passed", flush=True)
    require(baseline == inventory(work), "Workspace changed")
    print("Project" if project else "Global", "passed", flush=True)


if __name__ == "__main__":
    for project in (False, True):
        with (
            tempfile.TemporaryDirectory() as tmp,
            ThreadingHTTPServer(("127.0.0.1", 0), WorkerReplay) as sink,
        ):
            threading.Thread(target=sink.serve_forever, daemon=True).start()
            try:
                exercise(Path(tmp), project, sink)
            finally:
                sink.shutdown()
