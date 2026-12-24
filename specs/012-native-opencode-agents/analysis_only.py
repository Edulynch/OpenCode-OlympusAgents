"""Native no-tool Kovan handoff, including a scripted tool call and restart."""

import tempfile
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

from children import MODEL, child_path, decision, idle_ids, wait_for
from execution import results
from probe import executable, require
from worker_permissions import WorkerReplay, dispatch, native_fixture, server


def exercise(exe, root, project, sink):
    env, work = native_fixture(root, sink, project)
    sink.trace = []
    sink.marker = "unused"
    with server(exe, env, work) as api:
        parent = (
            "session/"
            + api(
                "session", {"title": "Analysis check", "agent": "kael", "model": MODEL}
            )["id"]
        )
        for marker in ("ANALYSIS_ONLY\nAssess the supplied facts", "Unclassified task"):
            args = {"agent": "kovan", "description": "Assess", "prompt": marker}
            sink.root = [("subagent", args)]
            sink.worker = [("shell", {"command": "node --version"})]
            start = len(sink.trace)
            previous = idle_ids(api, parent)
            api(parent + "/prompt", {"text": marker})
            child = wait_for(
                lambda marker=marker: child_path(api, parent, marker), "analysis"
            )
            wait_for(
                lambda previous=previous: len(idle_ids(api, parent) - previous) >= 2,
                "analysis completion",
            )
            surfaces = [
                tools for primary, _, tools, _ in sink.trace[start:] if not primary
            ]
            (state,) = results(api, child)
            require(surfaces and not any(surfaces), "Worker received tools")
            require(
                not sink.worker
                and state["status"] == "error"
                and "Worker authority" in state["error"]["message"],
                "Tool escaped",
            )
            for action in ("shell", "edit", "read", "execute", "subagent"):
                require(
                    decision(api, child, "kovan", action, "*") == "deny",
                    "Worker permission escaped",
                )
            dispatch(api, sink, parent, "escalate", child, blocked=True)
    with server(exe, env, work) as api:
        require(
            decision(api, child, "kovan", "shell", "node --version") == "deny",
            "Lost restriction",
        )
        dispatch(api, sink, parent, "restart", child, blocked=True)
        fresh = dispatch(api, sink, parent, "fresh")
        require(
            decision(api, fresh, "kovan", "shell", "node --version") == "allow",
            "Fresh authorized work lost",
        )
    print("Project" if project else "Global", "analysis passed", flush=True)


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
