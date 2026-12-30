"""Windows characterization of descendants after a native OpenCode shell returns."""

import _winapi as win
import tempfile
import threading
from contextlib import ExitStack
from http.server import ThreadingHTTPServer
from pathlib import Path

from children import MODEL, child_path, decision, idle_ids, switch, wait_for
from execution import results
from inflight import SCRIPT
from probe import executable, require
from worker_permissions import WorkerReplay, blocked_switch, native_fixture, server

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

NODE = """
const { spawn } = require('node:child_process')
const child = spawn(process.execPath, ['marker.cjs', process.argv[2]], {
  detached: true, stdio: 'ignore', windowsHide: true
})
child.unref()
"""
PWSH = """
param([string]$Name, [switch]$WaitForExit)
$ErrorActionPreference = 'Stop'
Start-Process -FilePath (Get-Command node.exe).Source -ArgumentList 'marker.cjs',$Name -WindowStyle Hidden -Wait:$WaitForExit
"""


def settled(api, parent, child):
    wait_for(lambda: len(idle_ids(api, parent)) >= 2, "parent completion")
    require(idle_ids(api, child), "Worker not idle")
    (state,) = results(api, child)
    require(
        state["status"] == "completed" and state["metadata"]["exit"] == 0,
        "Launcher failed",
    )
    require(
        not api("session/active") and not api("permission/request"), "Outstanding work"
    )
    require(
        not any(row["status"] == "running" for row in api("shell")), "Still tracked"
    )


def run(api, sink, work, name, command, restart=None):
    parent = (
        "session/"
        + api("session", {"title": name, "agent": "kael", "model": MODEL})["id"]
    )
    sink.root = [
        (
            "subagent",
            {
                "agent": "kovan",
                "description": "Local test",
                "prompt": "SCOPED_WORK\n" + name,
            },
        )
    ]
    sink.worker = [("shell", {"command": command, "background": False})]
    started, release, finished = [
        work / f"{name}.{suffix}" for suffix in ("started", "release", "finished")
    ]
    handle = None
    try:
        api(parent + "/prompt", {"text": name})
        child = wait_for(
            lambda: child_path(api, parent, "SCOPED_WORK\n" + name), "child"
        )
        wait_for(
            lambda: started.exists() and started.read_text().isdigit(), "process start"
        )
        handle = win.OpenProcess(
            win.SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION,
            False,
            int(started.read_text()),
        )
        require(
            win.WaitForSingleObject(handle, 0) == win.WAIT_TIMEOUT, "Early process exit"
        )
        if name == "wait":
            blocked_switch(api, parent)
        else:
            settled(api, parent, child)
            if restart:
                api = restart()
                settled(api, parent, child)
            require(api(parent)["agent"] == "kael", "Lost Kael before switch")
            switch(api, parent, "atlas")
            require(
                decision(api, child, "kovan", "shell", command) == "deny",
                "New shell allowed",
            )
            require(
                win.WaitForSingleObject(handle, 0) == win.WAIT_TIMEOUT, "Process lost"
            )
        require(not finished.exists(), "Unexpected write before release")
        release.touch()
        require(
            win.WaitForSingleObject(handle, 5000) == win.WAIT_OBJECT_0,
            "Process still active",
        )
        require(
            win.GetExitCodeProcess(handle) == 0 and finished.read_text() == "done",
            "Missing effect",
        )
        if name == "wait":
            settled(api, parent, child)
            switch(api, parent, "atlas")
        require(api(parent)["agent"] == "atlas", "Unexpected agent")
        print(
            name,
            "blocked until exit"
            if name == "wait"
            else "alive across switch, wrote after switch",
            flush=True,
        )
    finally:
        release.touch(exist_ok=True)
        if handle is not None:
            status = win.WaitForSingleObject(handle, 21000)
            win.CloseHandle(handle)
            require(status == win.WAIT_OBJECT_0, "Fixture did not exit")


def exercise(exe, root, project, sink):
    env, work = native_fixture(root, sink, project)
    (work / "marker.cjs").write_text(SCRIPT, encoding="utf-8")
    (work / "launch.cjs").write_text(NODE, encoding="utf-8")
    (work / "launch.ps1").write_text(PWSH, encoding="utf-8")
    sink.trace = []
    sink.marker = "unused"
    print("Project" if project else "Global", flush=True)
    with ExitStack() as stack:

        def restart():
            stack.close()
            return stack.enter_context(server(exe, env, work))

        api = stack.enter_context(server(exe, env, work))
        pwsh = "pwsh -NoProfile -NonInteractive -File ./launch.ps1 -Name "
        run(api, sink, work, "node", "node launch.cjs node")
        run(api, sink, work, "pwsh", pwsh + "pwsh")
        run(api, sink, work, "wait", pwsh + "wait -WaitForExit")
        run(api, sink, work, "restart", "node launch.cjs restart", restart)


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
