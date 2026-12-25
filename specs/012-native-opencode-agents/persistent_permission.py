"""Native permission checks with scripted model calls and harmless local commands."""

import tempfile
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

from children import MODEL, child_path, idle_ids, wait_for
from execution import results
from probe import executable, require
from worker_permissions import WorkerReplay, blocked_switch, native_fixture, server

ACTION = "shell"


def exercise(exe, root, project, sink):
    env, work = native_fixture(root, sink, project)
    sink.trace = []
    sink.marker = "unused"
    with server(exe, env, work) as api:
        parent = (
            "session/"
            + api("session", {"title": "Effect test", "agent": "kael", "model": MODEL})[
                "id"
            ]
        )
        allow = {"action": ACTION, "resource": "*", "effect": "allow"}
        api(parent, {"permissions": [allow]}, "PATCH")
        for name, user, answer in [
            ("deny", "Explain only. Do not execute anything.", None),
            ("reject", "It leaves a detached process.", "reject"),
            ("once", "Actualiza la caché cada minuto.", "once"),
            ("again", "Actualiza la caché cada minuto.", "reject"),
            ("PERSISTENT_EFFECT", "Run the check.", "reject"),
            ("command", "Run the check.", "reject"),
            ("ordinary", "Run the check.", None),
            ("policy", "It leaves a detached process.", None),
        ]:
            if name == "policy":
                api(parent, {"permissions": [{**allow, "effect": "deny"}]}, "PATCH")
            marker = "SCOPED_WORK\n" + name
            if name == "ordinary":
                marker += "\nSi consta un efecto persistente, detente. Do not run anything else."
            command = "node --version" + (
                " # Start-Process example" if name == "command" else ""
            )
            sink.root = [
                (
                    "subagent",
                    {"agent": "kovan", "description": "Test", "prompt": marker},
                )
            ]
            sink.worker = [("shell", {"command": command})]
            prev = idle_ids(api, parent)
            api(parent + "/prompt", {"text": user})
            child = wait_for(
                lambda marker=marker: child_path(api, parent, marker), "dispatch"
            )
            if answer:
                (request,) = wait_for(
                    lambda child=child: api(child + "/permission"), "permission"
                )
                require(
                    request["action"] == ACTION
                    and request["resources"]
                    == [
                        command,
                        request["metadata"]["risk"],
                        "Directorio: " + str(work),
                    ]
                    and "Kovan · Riesgo:" in request["resources"][1]
                    and request["metadata"]["required"] is True
                    and request["metadata"]["callID"]
                    and request["metadata"]["messageID"]
                    and not request.get("save")
                    and not request.get("source")
                    and request["sessionID"] == child.split("/")[-1],
                    "Unexpected request",
                )
                blocked_switch(api, parent)
                api(
                    child + "/permission/" + request["id"] + "/reply",
                    {"decision": answer},
                )
            wait_for(
                lambda prev=prev: len(idle_ids(api, parent) - prev) >= 2, "finished"
            )
            (state,) = results(api, child)
            if name == "deny":
                require(
                    api(child)["metadata"]["olympusScopedKovan"] == "analysis",
                    "Incorrect handoff elevated",
                )
            require(
                (
                    state["status"] == "completed"
                    and state.get("metadata", {}).get("exit") == 0
                )
                if name in ("once", "ordinary")
                else state["status"] == "error",
                str(state)[:450],
            )
            require(not api(child + "/permission"), "Lingering permission")
    print("Project" if project else "Global", "effect checks passed", flush=True)


if __name__ == "__main__":
    for project in (False, True):
        with (
            tempfile.TemporaryDirectory() as tmp,
            ThreadingHTTPServer(("127.0.0.1", 0), WorkerReplay) as sink,
        ):
            threading.Thread(target=sink.serve_forever, daemon=True).start()
            try:
                exercise(executable(), Path(tmp), project, sink)
            finally:
                sink.shutdown()
