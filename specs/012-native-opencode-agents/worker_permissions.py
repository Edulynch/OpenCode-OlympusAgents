"""Native child permission regression with local scripted turns and disposable profiles."""

import tempfile
import threading
from contextlib import chdir, contextmanager
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError

from children import (
    MODEL,
    RULES,
    child_path,
    compacted,
    decision,
    idle_ids,
    switch,
    wait_for,
)
from execution import results
from probe import client, executable, require, runtime
from shell_probe import native, native_fixture
from specialists import Replay


class WorkerReplay(Replay):
    def respond(self, delta, finish):
        if finish == "stop":
            delta["content"] = "## Objective\n- Verify the fixture."
        super().respond(delta, finish)


@contextmanager
def server(exe, env, work):
    with chdir(work), native.activate(exe, env) as (url, auth, _):
        yield client(url, auth)


def access(api, path, expected):
    for action, resource in (("shell", "node --version"), ("edit", "sample.txt")):
        effect = decision(api, path, "kovan", action, resource)
        require(effect == expected, f"{action}: expected {expected}, got {effect}")


def blocked_switch(api, parent):
    try:
        api(parent + "/agent", {"agent": "atlas"})
    except HTTPError as error:
        require(error.code == 409, f"Unexpected transition error {error.code}")
        require(api(parent)["agent"] == "kael", "Selection changed on conflict")
        return
    raise AssertionError("Atlas selected with outstanding work")


def dispatch(api, sink, parent, marker, child=None, *, hold=False, blocked=False,
             role="kovan", calls=()):
    marker = "SCOPED_WORK\n" + marker
    args = {"agent": role, "description": "Local test", "prompt": marker}
    if child:
        args["sessionID"] = child.split("/")[-1]
    sink.root = [("subagent", args)]
    sink.worker = [("shell", {"command": "node --version"})] if hold else list(calls)
    before = idle_ids(api, parent)
    api(parent + "/prompt", {"text": marker})
    if blocked:
        wait_for(lambda: idle_ids(api, parent) - before, "blocked resume")
        event = results(api, parent)[-1]
        require(
            event["status"] == "error"
            and "Worker authority" in event["error"]["message"],
            "Stale resume",
        )
        return
    path = wait_for(lambda: child_path(api, parent, marker), "dispatch")
    require(not child or path == child, "Wrong child")
    if hold:
        require(sink.seen.wait(10), "No pending call")
    else:
        wait_for(lambda: len(idle_ids(api, parent) - before) >= 2, "parent return")
    return path


def investigate(api, sink, parent, role, child=None):
    """Check packaged role permissions separately from any laboratory tool filter."""
    phase = "restart" if child else "fresh"
    start = len(sink.trace)
    offset = len(results(api, child)) if child else 0
    calls = [
        ("glob", {"pattern": "sample.txt"}),
        ("grep", {"pattern": "scoped evidence", "include": "sample.txt"}),
        ("read", {"path": "sample.txt"}),
        ("read", {"path": "restricted.txt"}),
        ("write", {"path": "sample.txt", "content": "changed"}),
    ]
    path = dispatch(api, sink, parent, role + "_" + phase, child, role=role, calls=calls)
    require(api(path)["agent"] == role and api(path)["permissions"] == api(parent)["permissions"],
            "Worker lost the parent policy")
    tools = [t for primary, _, t, _ in sink.trace[start:] if not primary]
    denied = {
        "opencode_session_create", "opencode_session_interrupt", "opencode_session_move",
        "opencode_session_prompt", "opencode_session_rename", "opencode_worktree_create",
        "opencode_worktree_list", "opencode_worktree_remove", "generate_image",
        "generate_video", "classify", "write", "edit", "patch", "apply_patch", "execute",
        "shell", "subagent",
    }
    required = {"read", "glob", "grep"}
    if role == "veyra":
        required.update(("webfetch", "websearch"))
    else:
        denied.update(("webfetch", "websearch"))
    require(tools and all(required <= t and not denied.intersection(t) for t in tools),
            f"{role} unexpected tools: {sorted(set.union(*tools)) if tools else []}")
    for action in sorted(denied):
        require(decision(api, path, role, action, "*") == "deny", f"{role} allowed {action}")
    for name in ("private.txt", "restricted.txt"):
        require(decision(api, path, role, "read", name) == "deny", f"Lost denial for {name}")
    events = results(api, path)[offset:]
    require([e["status"] for e in events] == ["completed"] * 3 + ["error"] * 2,
            f"{role} unexpected outcomes: {[e['status'] for e in events]}")
    for event, evidence in zip(events, ("sample.txt", "sample.txt", "scoped evidence")):
        require(evidence in str(event["content"]), "Missing scoped evidence")
    require(not api(path + "/permission"), "Unexpected pending approval")
    print(role, phase, "tools", sorted(tools[0]), "reads and denials passed", flush=True)
    return path


def delegation_denials(api, sink, parent, old, role):
    """Session overrides must not make Olympus specialists available to other primaries."""
    require(api(parent)["agent"] == role, "Wrong primary")
    query = "session?parentID=" + parent.split("/")[-1]
    original = {row["id"] for row in api(query)}
    old_messages = [m["id"] for m in api(old + "/message")]
    require(old.split("/")[-1] in original, "Missing original Kovan")
    # An explicit session override exposes the tool to the scripted provider.
    # The independent native guard must still reject it before dispatch.
    allow = {"action": "subagent", "resource": "*", "effect": "allow"}
    api(parent, {"permissions": [*RULES, allow]}, "PATCH")
    calls = [{"agent": target} for target in ("kovan", "veyra", "vera", "talos", "atlas")]
    calls.append({"agent": "kovan", "sessionID": old.split("/")[-1]})
    for index, target in enumerate(calls):
        marker = f"denied_{role}_{index}"
        args = {**target, "prompt": marker, "description": "Negative control"}
        sink.root = [("subagent", args)]
        before = idle_ids(api, parent)

        api(parent + "/prompt", {"text": marker})
        wait_for(lambda before=before: idle_ids(api, parent) - before, marker)
        (state,) = [
            s
            for s in results(api, parent)
            if s.get("input", {}).get("prompt") == marker
        ]
        require(
            not sink.root
            and state["status"] == "error"
            and ("Atlas can only inspect" if role == "atlas" else "Worker authority") in state["error"]["message"]
            and not state.get("metadata", {}).get("sessionID"),
            f"{role} dispatch was not blocked",
        )
    require({row["id"] for row in api(query)} == original, f"{role} created a child")
    require(
        [m["id"] for m in api(old + "/message")] == old_messages, f"{role} resumed Kovan"
    )
    print(role, "blocked five new routes and an existing Kovan", flush=True)


def exercise(exe, root, project, sink):
    env, work = native_fixture(root, sink, project)
    sample = work / "sample.txt"
    sample.write_text("scoped evidence")
    (work / "restricted.txt").write_text("restricted evidence")
    sink.seen = threading.Event()
    sink.release = threading.Event()
    sink.trace = []
    sink.marker = "unused"

    def observe(parent, messages):
        if not parent and sink.worker:
            sink.seen.set()
            sink.release.wait(30)

    sink.observe = observe
    # Create a worker without the guard to exercise persisted pre-upgrade sessions.
    with runtime(exe, env, work) as (api, _):
        prior = "session/" + api("session", {"title": "pre-existing"})["id"]
        api(prior + "/model", {"model": MODEL})
        switch(api, prior, "kael")
        existing = dispatch(api, sink, prior, "existing")
        api(prior, {"permissions": RULES}, "PATCH")
        access(api, existing, "allow")
    with server(exe, env, work) as api:
        access(api, existing, "deny")
        dispatch(api, sink, prior, "existing_resume", existing, blocked=True)
        parent = "session/" + api("session", {"title": "child access"})["id"]
        api(parent + "/model", {"model": MODEL})
        switch(api, parent, "atlas")
        switch(api, parent, "kael")
        try:
            old = dispatch(api, sink, parent, "initial", hold=True)
            access(api, old, "allow")
            blocked_switch(api, parent)
            api(parent, {"permissions": RULES}, "PATCH")
            access(api, old, "deny")
        finally:
            sink.release.set()
        wait_for(lambda: idle_ids(api, old), "late tool execution")
        event = results(api, old)[-1]
        require(
            event["status"] == "error"
            and "Worker authority" in event["error"]["message"],
            "Late shell was not blocked",
        )
        wait_for(lambda: len(idle_ids(api, parent)) >= 2, "parent idle")
        switch(api, parent, "atlas")
        switch(api, parent, "kael")
        access(api, old, "deny")
        dispatch(api, sink, parent, "stale", old, blocked=True)
        fresh = dispatch(api, sink, parent, "fresh")
        access(api, fresh, "deny")
        require(
            decision(api, fresh, "kovan", "read", "sample.txt") == "allow",
            "Fresh read lost",
        )
        dispatch(api, sink, parent, "resume", fresh)
        fork = "session/" + api(old + "/fork", {})["id"]
        access(api, fork, "deny")
        api(fork + "/agent", {"agent": "kael"})
        require(
            decision(api, fork, "kael", "read", "sample.txt") == "deny",
            "Detached fork regained access",
        )
        api(old + "/compact", {})
        wait_for(lambda: compacted(api, old), "compaction")
        access(api, old, "deny")
        switch(api, parent, "atlas")
        scoped = "session/" + api("session", {"title": "scoped", "agent": "kael", "model": MODEL})["id"]
        api(scoped, {"permissions": [
            {"action": "read", "resource": "*restricted.txt", "effect": "deny"},
        ]}, "PATCH")
        reviewers = {role: investigate(api, sink, scoped, role) for role in ("veyra", "vera")}
        require(sample.read_text() == "scoped evidence", "Worker changed the sample")
    with server(exe, env, work) as api:
        for role, child in reviewers.items():
            investigate(api, sink, scoped, role, child)
        require(sample.read_text() == "scoped evidence", "Resumed worker changed the sample")
        require(
            api(parent)["agent"] == "atlas" and compacted(api, old), "Restart state"
        )
        for path in (old, fresh, fork):
            access(api, path, "deny")
        switch(api, parent, "kael")
        dispatch(api, sink, parent, "restart_stale", old, blocked=True)
        dispatch(api, sink, parent, "restart_safe", fresh)
        require(
            api(parent)["permissions"] == RULES and not api(old).get("permissions"),
            "Rewrote policy",
        )
        for primary in ("atlas", "build", "plan"):
            api(parent + "/agent", {"agent": primary})
            delegation_denials(api, sink, parent, old, primary)
    print("Project" if project else "Global", "worker checks passed", flush=True)


if __name__ == "__main__":
    exe = executable()
    for project in (False, True):
        with (
            tempfile.TemporaryDirectory() as tmp,
            ThreadingHTTPServer(("127.0.0.1", 0), WorkerReplay) as sink,
        ):
            threading.Thread(target=sink.serve_forever, daemon=True).start()
            try:
                exercise(exe, Path(tmp), project, sink)
            finally:
                sink.shutdown()
