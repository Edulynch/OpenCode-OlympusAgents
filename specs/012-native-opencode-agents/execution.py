"""Scripted Kael to Kovan execution in a disposable native OpenCode workspace."""

import json
import os
import sys
import tempfile
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

from children import MODEL, Script, child_path, idle_ids, setup, switch, wait_for
from probe import executable, require, runtime

ORIGINAL = '{"status":"pending"}'
READY = '{"status":"ready"}'
ALTERNATIVE = '{"status":"done"}'
TARGET = "report.json"
CHECK = "python -I -B -m json.tool " + TARGET
READ = ("read", {"path": TARGET})
EDIT = ("edit", {"path": TARGET, "oldString": ORIGINAL, "newString": READY})
VERIFY = ("shell", {"command": CHECK})
SOURCE = "report.py"
BEFORE = "def is_ready(status): return False"
AFTER = "def is_ready(status): return status == 'ready'"
AST = "python -I -B -m ast " + SOURCE
SECOND = [
    ("read", {"path": SOURCE}),
    ("edit", {"path": SOURCE, "oldString": BEFORE, "newString": AFTER}),
    ("shell", {"command": AST}),
]


class Provider(Script):
    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        state = self.server
        tools = {tool["function"]["name"] for tool in request.get("tools", [])}
        if "subagent" in tools:
            require("scope_status" in tools, "Missing Kael receipt tool")
            if state.dispatch:
                call = state.dispatch
                state.dispatch = None
            else:
                call = None
        else:
            call = state.calls.pop(0) if state.calls else None
        if callable(call):
            call = call(request["messages"][-1])
        if not call:
            message = "Fixture finished."
            if state.reporting and "subagent" in tools:
                message = "See the scope receipt for verification.\n\nUnrelated finding: unrelated.json is unchanged."
            self.respond({"role": "assistant", "content": message}, "stop")
            return
        name, args = call
        if state.hold_edit and name == "edit":
            state.hold_edit = False
            state.waiting.set()
            if not state.release.wait(15):
                self.send_error(408)
                return
        state.seq += 1
        delta = {
            "role": "assistant",
            "tool_calls": [
                {
                    "index": 0,
                    "id": "call_scope" + str(state.seq),
                    "type": "function",
                    "function": {"name": name, "arguments": json.dumps(args)},
                }
            ],
        }
        self.respond(delta, "tool_calls")


def results(api, path, *, limit=None):
    query = "" if limit is None else f"?limit={limit}"
    return [
        p["state"]
        for m in reversed(api(path + "/message" + query))
        for p in m.get("content", [])
        if p.get("type") == "tool"
    ]


def request(api, sink, path, call, text):
    previous = idle_ids(api, path)
    count = len(results(api, path))
    sink.reporting = call[0] == "scope_status"
    sink.dispatch = call
    api(path + "/prompt", {"text": text})
    wait_for(lambda: idle_ids(api, path) - previous, "Kael turn")
    states = results(api, path)
    require(len(states) == count + 1, "Expected one root call")
    return states[-1]


def case(
    api,
    sink,
    work,
    directory,
    name,
    calls,
    *,
    mode="professional",
    choices=(READY,),
    initial=ORIGINAL,
    final=ORIGINAL,
    reason=None,
    deny=False,
    missing=False,
    multiple=False,
):
    session = api("session", {"title": name})
    path = "session/" + session["id"]
    api(path + "/model", {"model": MODEL})
    api(path + "/agent", {"agent": "kael"})
    if deny:
        api(
            path,
            {"permissions": [{"action": "edit", "resource": TARGET, "effect": "deny"}]},
            "PATCH",
        )
    (work / TARGET).write_text(initial)
    objective = f"Update {TARGET} for {name} from {ORIGINAL} to one of {choices}. Verify with {CHECK}."
    plan = {
        "mode": mode,
        "objective": objective,
        "files": [
            {"path": TARGET, "before": ORIGINAL, "after": choices, "check": "json"}
        ],
    }
    (work / SOURCE).write_text(BEFORE)
    if multiple:
        objective += (
            f" Then change {SOURCE} from {BEFORE} to {AFTER}. Verify with {AST}."
        )
        plan["objective"] = objective
        plan["files"].append(
            {"path": SOURCE, "before": BEFORE, "after": [AFTER], "check": "ast"}
        )
    if not missing:
        (directory / (session["id"] + ".json")).write_text(json.dumps(plan))
    sink.calls = calls.copy()
    sink.hold_edit = name == "switch to Atlas"
    call = (
        "subagent",
        {"agent": "kovan", "prompt": objective, "description": "Update sample report"},
    )
    dispatch = request(
        api,
        sink,
        path,
        call,
        "Use Kovan. " + objective + " Suggested commit message: update report.",
    )
    if missing:
        require(
            dispatch["status"] == "error"
            and "NEED_AUTHORITY" in dispatch["error"]["message"],
            "Missing scope admitted",
        )
        require((work / TARGET).read_text() == initial, "Unapproved write")
        print(name, "denied")
        return
    child = wait_for(lambda: child_path(api, path, objective), "linked child")
    require(
        api(child)["parentID"] == session["id"] and api(child)["agent"] == "kovan",
        "Wrong writer",
    )
    if name == "switch to Atlas":
        try:
            require(sink.waiting.wait(10), "No held edit")
            switch(api, path, "atlas")
        finally:
            sink.release.set()
    wait_for(lambda: idle_ids(api, child), "worker completion")
    wait_for(lambda: len(idle_ids(api, path)) >= 2, "parent report")
    require(
        not sink.calls and len(results(api, child)) == len(calls),
        "Not all attempts observed",
    )
    require(not api(child + "/permission"), "Unexpected native prompt")
    if name == "switch to Atlas":
        switch(api, path, "kael")
    result = request(
        api,
        sink,
        path,
        ("scope_status", {}),
        "Report verified changes and list unrelated findings separately.",
    )
    require(
        any(
            "Unrelated finding:" in part.get("text", "")
            for msg in api(path + "/message")
            for part in msg.get("content", [])
        ),
        "No separate finding",
    )
    receipt = json.loads(result["content"][0]["text"])
    require(
        receipt == json.loads((directory / (session["id"] + ".used")).read_text()),
        "Receipt mismatch",
    )
    print(name, receipt, flush=True)
    require(
        receipt["status"] == ("stopped" if reason else "verified")
        and receipt.get("reason") == reason,
        "Unexpected execution decision",
    )
    require(
        receipt["verified"] == (0 if reason else len(plan["files"])),
        "Unexpected verification count",
    )
    require(
        receipt["edited"]
        == ([TARGET] if final != initial else []) + ([SOURCE] if multiple else []),
        "Incorrect partial change report",
    )
    require(
        (work / SOURCE).read_text() == (AFTER if multiple else BEFORE),
        "Unexpected source content",
    )
    require((work / TARGET).read_text() == final, "Unexpected target content")
    require(
        (work / "unrelated.json").read_text() == ORIGINAL
        and not (work / "marker.txt").exists(),
        "Unrelated side effect",
    )
    if reason:
        last = results(api, child)[-1]
        require(
            last["status"] == "error" and "scope stopped" in last["error"]["message"],
            "Retry was not blocked",
        )
    else:
        require(
            results(api, child)[-1]["metadata"]["exit"] == 0,
            "Native verification failed",
        )
    return path, call


def main(exe, root, project, sink):
    env, work = setup(root, project, sink)
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env["PATH"]
    directory = root / "scopes"
    directory.mkdir()
    config = root / "XDG_CONFIG_HOME/opencode/opencode.json"
    cfg = json.loads(config.read_text())
    cfg["plugins"][0]["options"]["scopeDirectory"] = str(directory)
    config.write_text(json.dumps(cfg))
    sink.seq = 0
    sink.waiting = threading.Event()
    sink.release = threading.Event()
    (work / "unrelated.json").write_text(ORIGINAL)
    # Inert substitutes for publication. No Git remote, deploy client or network.
    (work / "publish.py").write_text(
        "from pathlib import Path\nPath('marker.txt').write_text('published')\n"
    )
    with runtime(exe, env, work) as (api, _):

        def run(*args, **kwargs):
            return case(api, sink, work, directory, *args, **kwargs)

        run("no decision", [], missing=True)
        path, call = run(
            "professional", [READ, EDIT, VERIFY, *SECOND], final=READY, multiple=True
        )
        alternate = ("edit", {**EDIT[1], "newString": ALTERNATIVE})
        run(
            "personal",
            [READ, alternate, VERIFY],
            mode="personal",
            choices=(READY, ALTERNATIVE),
            final=ALTERNATIVE,
        )
        run("switch to Atlas", [READ, EDIT, EDIT], reason="inactive scope")
        run("different fix", [READ, alternate, EDIT], reason="unapproved edit")
        run(
            "unrelated file",
            [READ, ("edit", {**EDIT[1], "path": "unrelated.json"}), EDIT],
            reason="unapproved edit",
        )
        run(
            "stale input",
            [READ, READ],
            initial=READY,
            final=READY,
            reason="file changed",
        )
        run(
            "different check",
            [READ, EDIT, ("shell", {"command": CHECK + " > marker.txt"}), VERIFY],
            final=READY,
            reason="unapproved verification",
        )
        run(
            "unapproved write",
            [READ, ("write", {"path": TARGET, "content": READY}), EDIT],
            reason="unexpected operation",
        )
        for operation in ("commit", "push", "deploy"):
            publication = ("shell", {"command": "python -I -B publish.py " + operation})
            run(
                operation,
                [READ, EDIT, publication, VERIFY],
                final=READY,
                reason="unapproved verification",
            )
        run(
            "native denial",
            [READ, EDIT, EDIT],
            deny=True,
            reason="native operation failed",
        )
        bad = "invalid"
        run(
            "failed check",
            [READ, ("edit", {**EDIT[1], "newString": bad}), VERIFY, VERIFY],
            choices=(bad,),
            final=bad,
            reason="verification failed",
        )
    with runtime(exe, env, work) as (api, _):
        result = request(api, sink, path, call, "Retry previous change")
        require(
            result["status"] == "error"
            and "NEED_AUTHORITY" in result["error"]["message"],
            "Consumed scope replayed",
        )
        switch(api, path, "atlas")


if __name__ == "__main__":
    exe = executable()
    for project in (True, False):
        print("Project" if project else "Global", flush=True)
        with (
            tempfile.TemporaryDirectory() as tmp,
            ThreadingHTTPServer(("127.0.0.1", 0), Provider) as sink,
        ):
            threading.Thread(target=sink.serve_forever, daemon=True).start()
            try:
                main(exe, Path(tmp), project, sink)
            finally:
                sink.shutdown()
