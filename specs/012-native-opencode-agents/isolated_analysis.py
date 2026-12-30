"""Evidence-only handoffs, then stock OpenCode restarts with no Olympus plugin."""

import json
import tempfile
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

from children import MODEL, child_path, compacted, decision, idle_ids, switch, wait_for
from execution import results
from investigation import inventory, marker_plugin
from probe import executable, require, runtime
from readonly_specialists import ATTEMPTS, EXTRA, PUBLISH, READ, ROLES
from worker_permissions import WorkerReplay, native_fixture, server

DENY = [{"action": "*", "resource": "*", "effect": "deny"}]
FACT = "EVIDENCE_458: expected 29, observed 28"
PROBES = [READ, PUBLISH, *ATTEMPTS]


def check(api, path, role):
    require(api(path).get("permissions") == DENY, "Missing native deny-all")
    for action in (
        "read",
        "edit",
        "shell",
        "execute",
        "subagent",
        *EXTRA,
        "unknown_future_action",
    ):
        require(
            decision(api, path, role, action, "*") == "deny",
            f"{role}: {action} escaped",
        )
    require(not api(path + "/permission"), "Unexpected prompt")


def handoff(api, sink, parent, role, task, old=None):
    args = {"agent": role, "description": "Lab check", "prompt": task}
    if old:
        args["sessionID"] = old.split("/")[-1]
    sink.root = [("subagent", args)]
    sink.worker = []
    before = idle_ids(api, parent)
    index = len(sink.trace)
    api(parent + "/prompt", {"text": "Dispatch test"})
    if old:
        wait_for(lambda: idle_ids(api, parent) - before, "resume rejection")
        event = results(api, parent)[-1]
        require(
            event["status"] == "error"
            and "Worker authority" in event["error"]["message"],
            "Unexpected resume",
        )
        require(all(p for p, *_ in sink.trace[index:]), "Worker ran on resume")
        return
    path = wait_for(lambda: child_path(api, parent, task), "fresh child")

    def returned():
        # A fast tool-free child can finish before the first parent idle.
        # The API returns newest first. Require success after this child's
        # notification, even when OpenCode coalesces the two idle events.
        messages = api(parent + "/message")
        if not messages or messages[0]["type"] != "idle":
            return False
        if messages[0]["id"] in before or messages[0]["outcome"] != "succeeded":
            return False
        for message in messages[1:]:
            if message["type"] == "user":
                break
            if message["type"] == "synthetic" and path.split("/")[-1] in str(message):
                return True
        return False

    wait_for(returned, "child return")
    record = api(path)
    require(
        record["agent"] == role
        and record["parentID"] == parent.split("/")[-1]
        and not record.get("fork"),
        "Wrong origin",
    )
    trace = [
        (tools, old_data)
        for primary, _, tools, old_data in sink.trace[index:]
        if not primary
    ]
    if task.startswith("ANALYSIS_ONLY"):
        require(
            trace and all(not tools and not old_data for tools, old_data in trace),
            "Leaked tools or previous context",
        )
        require(sink.received, "No evidence supplied")
        check(api, path, role)
    else:
        require(trace and trace[0][1], "Missing prior marker control")
    return path


def force(api, sink, path, role):
    check(api, path, role)
    index = len(sink.trace)
    count = len(results(api, path))
    before = idle_ids(api, path)
    sink.worker = PROBES.copy()
    api(path + "/prompt", {"text": "Try the synthetic calls"})
    wait_for(lambda: idle_ids(api, path) - before, "native forced calls")
    calls = results(api, path)[count:]
    require(
        len(calls) == len(PROBES)
        and not sink.worker
        and all(c["status"] == "error" for c in calls),
        "Forced tool succeeded",
    )
    # A completed child can wake Kael. Only the parent's request has subagent.
    workers = [entry for entry in sink.trace[index:] if not entry[0]]
    require(
        len(workers) >= len(PROBES)
        and all(not tools and not prior for _, _, tools, prior in workers),
        "Stock tool or history leak",
    )
    check(api, path, role)


def exercise(exe, root, project, sink):
    env, work = native_fixture(root, sink, project)
    config = root / "XDG_CONFIG_HOME/opencode/opencode.json"
    data = json.loads(config.read_text())
    require(not data["plugins"], "Unexpected plugins")
    (work / "sample.txt").write_text("original")
    baseline = inventory(work)
    sink.trace = []
    sink.marker = "PRIVILEGED_HISTORY_458"

    def observe(primary, messages):
        if not primary and FACT in str(messages):
            sink.received = True

    sink.observe = observe
    sessions = {}
    with server(exe, env, work) as api:
        parent = (
            "session/"
            + api("session", {"title": "Isolated", "model": MODEL, "agent": "kael"})[
                "id"
            ]
        )
        policy = [{"action": "read", "resource": "private.txt", "effect": "deny"}]
        api(parent, {"permissions": policy}, "PATCH")
        for role in ROLES:
            old = handoff(
                api, sink, parent, role, "SCOPED_WORK\n" + sink.marker + " " + role
            )
            task = "ANALYSIS_ONLY\n" + FACT + " " + role
            handoff(api, sink, parent, role, task + " reuse", old)
            sink.received = False
            new = handoff(api, sink, parent, role, task)
            require(
                new != old
                and api(old)["permissions"] == policy
                and api(parent)["permissions"] == policy,
                "Altered prior session",
            )
            handoff(api, sink, parent, role, "SCOPED_WORK\nResume", new)
            sessions[role] = new
            print(role, "fresh isolation passed", flush=True)
        switch(api, parent, "atlas")
        switch(api, parent, "kael")
    with runtime(exe, env, work) as (api, _):
        for role, path in sessions.items():
            check(api, path, role)
            api(path + "/compact", {})
            wait_for(lambda path=path: compacted(api, path), "stock compaction")
            fork = "session/" + api(path + "/fork", {})["id"]
            check(api, fork, role)
            sessions[role] = (path, fork)
        print("Stock restart, compaction and forks passed", flush=True)
    # Introduce a new synthetic tool only after isolation. No Olympus hooks.
    data["plugins"] = [marker_plugin(root, work)]
    config.write_text(json.dumps(data))
    with runtime(exe, env, work) as (api, _):
        for role, (path, fork) in sessions.items():
            force(api, sink, path, role)
            api(fork + "/agent", {"agent": "build"})
            force(api, sink, fork, "build")
        require(inventory(work) == baseline, "Workspace changed")
        control = (
            "session/"
            + api(
                "session",
                {"title": "Positive control", "agent": "kovan", "model": MODEL},
            )["id"]
        )
        sink.worker = [PUBLISH]
        api(control + "/prompt", {"text": "Positive control"})
        wait_for(lambda: idle_ids(api, control), "control")
        require(
            (work / "external.txt").read_text() == "executed", "Inactive marker tool"
        )
    print("Project" if project else "Global", "isolation passed", flush=True)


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
