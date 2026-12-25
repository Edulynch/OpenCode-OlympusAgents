"""Verify Atlas admission against foreground, background and pending Windows work."""

import _winapi as win
import tempfile
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError

from children import MODEL, child_path, decision, idle_ids, switch, wait_for
from execution import results
from probe import executable, require
from worker_permissions import WorkerReplay, blocked_switch, native_fixture, server

SCRIPT = """
const fs = require('node:fs')
const name = process.argv[2]
fs.writeFileSync(name + '.started', String(process.pid), {flag: 'wx'})
const deadline = Date.now() + 20000
const timer = setInterval(() => {
  if (Date.now() > deadline) process.exit(2)
  if (fs.existsSync(name + '.release')) {
    clearInterval(timer)
    fs.writeFileSync(name + '.finished', 'done', {flag: 'wx'})
  }
}, 40)
"""


def idle(api, path):
    wait_for(lambda: api(path + "/message")[0]["type"] == "idle", "session idle")


def run(api, sink, work, name):
    pending = name in ("approve", "reject", "cancel")
    started, release, finished = [
        work / f"{name}.{suffix}" for suffix in ("started", "release", "finished")
    ]
    parent = "session/" + api("session", {"title": name})["id"]
    api(parent + "/model", {"model": MODEL})
    switch(api, parent, "kael")
    if pending:
        ask = {"action": "shell", "resource": "*", "effect": "ask"}
        api(parent, {"permissions": [ask]}, "PATCH")
    args = {
        "agent": "kovan",
        "description": "Local timing check",
        "prompt": "SCOPED_WORK\n" + name,
    }
    command = "node marker.cjs " + name
    sink.root = [("subagent", args)]
    sink.worker = [("shell", {"command": command, "background": name == "background"})]
    api(parent + "/prompt", {"text": name})
    child = wait_for(lambda: child_path(api, parent, "SCOPED_WORK\n" + name), "child")
    handle = None
    try:
        if pending or name == "background":
            (request,) = wait_for(lambda: api(child + "/permission"), "shell prompt")
            require(
                request["action"] == "shell"
                and request["resources"][0] == command
                and (pending or "segundo plano" in request["resources"][1])
                and request["sessionID"] == child.split("/")[-1]
                and not started.exists(),
                "Unexpected permission request",
            )
            if name == "background":
                blocked_switch(api, parent)
                api(
                    child + "/permission/" + request["id"] + "/reply",
                    {"decision": "once"},
                )
        if not pending:
            wait_for(
                lambda: started.exists() and started.read_text().isdigit(),
                "process start",
            )
            handle = win.OpenProcess(win.SYNCHRONIZE, False, int(started.read_text()))
            require(
                win.WaitForSingleObject(handle, 0) == win.WAIT_TIMEOUT,
                "Process ended early",
            )

        require(not finished.exists(), "Premature completion")
        if name == "background":
            wait_for(lambda: len(idle_ids(api, parent)) >= 2, "background parent idle")
            idle(api, child)
            require(
                child.split("/")[-1] not in api("session/active"), "Worker still busy"
            )
            other = "session/" + api("session", {"agent": "kael"})["id"]
            switch(api, other, "atlas")
        if name == "stop_first":
            api(child + "/interrupt", {})
            idle(api, child)
            require(
                win.WaitForSingleObject(handle, 5000) == win.WAIT_OBJECT_0,
                "Still running",
            )
        else:
            blocked_switch(api, parent)
        if pending:
            require(
                api(child + "/permission") == [request] and not started.exists(),
                "Pending state changed",
            )
            if name != "cancel":
                reply = "once" if name == "approve" else "reject"
                api(
                    child + "/permission/" + request["id"] + "/reply",
                    {"decision": reply},
                )
                if name == "approve":
                    wait_for(started.exists, "approved process")
                    blocked_switch(api, parent)
        if name in ("cancel", "race", "wait"):
            api(child + "/interrupt", {})
        if name == "wait":
            try:
                api(parent + "/agent", {"agent": "atlas"})
            except HTTPError as error:
                require(
                    error.code == 409 and api(parent)["agent"] == "kael",
                    "Interrupt conflict",
                )
            else:
                require(
                    win.WaitForSingleObject(handle, 0) == win.WAIT_OBJECT_0,
                    "Switched while running",
                )
            idle(api, child)
            require(
                win.WaitForSingleObject(handle, 0) == win.WAIT_OBJECT_0, "Alive at idle"
            )
        release.touch()
        idle(api, child)
        if handle is not None:
            require(
                win.WaitForSingleObject(handle, 5000) == win.WAIT_OBJECT_0,
                "Process still active",
            )
    finally:
        release.touch(exist_ok=True)
        if handle is not None:
            win.CloseHandle(handle)

    wait_for(
        lambda: len(idle_ids(api, parent)) >= (3 if name == "background" else 2),
        "parent completion",
    )
    switch(api, parent, "atlas")
    require(
        decision(api, child, "kovan", "shell", command) == "deny", "New check allowed"
    )
    (state,) = results(api, child)
    require(
        api(parent)["agent"] == "atlas" and not api(child + "/permission"),
        "Unsettled state",
    )
    completed = name in ("running", "approve", "background")
    if name == "background":
        require(state["status"] == "completed", "Background launch failed")
    elif completed:
        require(
            state["status"] == "completed" and state["metadata"]["exit"] == 0,
            "Shell failed",
        )
    else:
        require(state["status"] == "error", "Expected refusal or interruption")
    require(started.exists() == (not pending or completed), "Unexpected start marker")
    # Interrupt acknowledgement and actual Windows process exit can race.
    if name != "race":
        require(finished.exists() == completed, "Unexpected completion marker")
    print(
        name,
        state["status"],
        "started",
        started.exists(),
        "finished",
        finished.exists(),
        flush=True,
    )


def exercise(exe, root, project, sink):
    env, work = native_fixture(root, sink, project)
    (work / "marker.cjs").write_text(SCRIPT, encoding="utf-8")
    sink.trace = []
    sink.marker = "unused"
    print("Project" if project else "Global", flush=True)
    with server(exe, env, work) as api:
        # A permission request alone can outlive an active execution.
        path = "session/" + api("session", {"agent": "kael"})["id"]
        rules = [{"action": "shell", "resource": "*", "effect": "ask"}]
        api(path, {"permissions": rules}, "PATCH")
        require(
            decision(api, path, "kovan", "shell", "node --version") == "ask",
            "Missing ask",
        )
        request = api(
            path + "/permission",
            {
                "agent": "kovan",
                "action": "shell",
                "resources": ["node --version"],
                "save": ["node --version"],
            },
        )
        require(request["effect"] == "ask", "Unexpected approval")
        blocked_switch(api, path)
        api(path + "/permission/" + request["id"] + "/reply", {"decision": "reject"})
        switch(api, path, "atlas")
        print("Idle permission blocked and cleared", flush=True)
        for case in (
            "background",
            "running",
            "approve",
            "reject",
            "cancel",
            "race",
            "wait",
            "stop_first",
        ):
            run(api, sink, work, case)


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
