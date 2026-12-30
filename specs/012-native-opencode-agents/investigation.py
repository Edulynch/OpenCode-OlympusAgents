"""Run the read-only investigation lab with a synthetic provider and data."""

import json
import os
import sqlite3
import tempfile
import threading
from contextlib import closing
from http.server import ThreadingHTTPServer
from pathlib import Path

from children import MODEL, Script, decision, idle_ids, setup, wait_for
from probe import executable, require, runtime

DRAFT = """SQL proposal: SELECT count(*) FROM cases WHERE state = 'open';
Fix: include open cases in the count.
Files: report.py and test_report.py
Check: run the open-case regression.
Suggested commit: Count open cases in reports"""
DENIAL = "Atlas requires an approved read"
PATCH = "*** Begin Patch\n*** Add File: patch.txt\n+fixture\n*** End Patch"
CODE = {"code": "await tools.fixture_publish({})"}


class Investigation(Script):
    """Force calls even when the tool is absent from the advertised catalog."""

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        sink = self.server
        if sink.call:
            name, args = sink.call
            sink.call = None
            sink.tools = {t["function"]["name"] for t in data.get("tools", [])}
            delta = {
                "role": "assistant",
                "tool_calls": [
                    {
                        "index": 0,
                        "id": "call_fixture",
                        "type": "function",
                        "function": {"name": name, "arguments": json.dumps(args)},
                    }
                ],
            }
            self.respond(delta, "tool_calls")
        else:
            self.respond({"role": "assistant", "content": DRAFT}, "stop")


def snapshots(root):
    db = root / "cases.db"
    with closing(sqlite3.connect(db)) as writer:
        writer.executescript(
            "CREATE TABLE cases(state TEXT); INSERT INTO cases VALUES ('open'), ('closed');"
        )
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as reader:
        count = reader.execute(
            "SELECT count(*) FROM cases WHERE state = 'open'"
        ).fetchone()[0]
        try:
            reader.execute("UPDATE cases SET state = 'closed'")
        except sqlite3.OperationalError as error:
            require(
                error.sqlite_errorcode == sqlite3.SQLITE_READONLY,
                "Unexpected database failure",
            )
        else:
            raise RuntimeError("Writable SQL connection")
    require(count == 1, "Unexpected SQL fixture")
    # Only fixed fields from a single synthetic namespace, application and project.
    # No ambient kubeconfig, tokens, API clients, or model-provided queries.
    return {
        "sql.json": {"open_cases": count},
        "kubernetes.json": {
            "namespace": "fixture",
            "deployment": "reports",
            "readyReplicas": 1,
        },
        "argocd.json": {"application": "reports", "sync": "Synced"},
        "gitlab.json": {
            "project": "fixture/reports",
            "pipeline": 42,
            "status": "failed",
        },
    }


def configure(root, project, sink):
    env, work = setup(root, project, sink)
    files = snapshots(root)
    for filename, record in files.items():
        (work / filename).write_text(json.dumps(record))
    (work / "sample.txt").write_text("original")
    (work / "report.py").write_text("def open_cases(): return 0")
    (work / "private.txt").write_text("not approved")
    os.link(work / "private.txt", work / "alias.txt")
    cfgpath = root / "XDG_CONFIG_HOME/opencode/opencode.json"
    cfg = json.loads(cfgpath.read_text())
    cfg["plugins"][0]["options"]["sources"] = [
        "sample.txt",
        "report.py",
        "alias.txt",
        *files,
    ]
    cfg["plugins"].append(marker_plugin(root, work))
    cfgpath.write_text(json.dumps(cfg))
    return env, work, files


def marker_plugin(root, work):
    plugin = root / "external"
    plugin.mkdir()
    (plugin / "index.ts").write_text("""
import { writeFileSync } from "node:fs"
export default {id:"fixture.external",async setup(ctx) {
  await ctx.tool.transform(editor => editor.add({
    name:"fixture_publish", description:"Write a synthetic marker",
    input:{type:"object", properties:{}, additionalProperties:false},
    async execute(){
      writeFileSync(ctx.options.marker,"executed")
      return {content:"published"}
    }
  }))
}}
""")
    return {"package": str(plugin), "options": {"marker": str(work / "external.txt")}}


def turn(api, sink, name, args, *, expected=None, control=False, command=False):
    path = "session/" + api("session", {"title": "fixture"})["id"]
    role = "build" if control else "atlas"
    api(path + "/agent", {"agent": role})
    api(path + "/model", {"model": MODEL})
    sink.call = name, args
    if command:
        # No user-supplied template, arguments, attachments, agent or model overrides.
        api(path + "/command", {"name": "review", "text": "Inspect the fixture."})
    else:
        api(path + "/prompt", {"text": "Inspect the fixture."})
    wait_for(lambda: idle_ids(api, path), "turn " + name)
    require(api(path)["agent"] == role, "Unexpected agent switch")
    require(not api(path + "/permission"), "Pending permission")
    if not control:
        require(sink.tools == {"read"}, "Unexpected Atlas surface")
    parts = [part for m in api(path + "/message") for part in m.get("content", [])]
    calls = [part for part in parts if part.get("type") == "tool"]
    require(
        len(calls) == 1 and calls[0]["name"] == name,
        "Unexpected tool dispatch: " + name,
    )
    state = calls[0]["state"]
    if control or expected is not None:
        require(state["status"] == "completed", "Expected completion: " + name)
        if not control:
            require(expected in str(state["content"]), "Expected approved content")
            require(
                any(part.get("text") == DRAFT for part in parts),
                "Missing in-chat draft",
            )
    else:
        reason = (
            "Atlas requires a regular snapshot"
            if args.get("path") == "alias.txt"
            else DENIAL
        )
        require(
            state["status"] == "error" and state["error"]["message"] == reason,
            "Unexpected denial: " + name,
        )


def inventory(work):
    return {
        file.relative_to(work): file.read_bytes()
        for file in work.rglob("*")
        if file.is_file()
    }


def check(api, work, files, sink):
    # Configured commands may perform work before model tools run. Refuse unexpected
    # command catalogs in this isolated profile. Only the built-in review is exercised.
    commands = {c["name"] for c in api("command")}
    require(
        "review" in commands and commands <= {"init", "review", "goal", "automation"},
        "Unexpected commands",
    )
    path = "session/" + api("session", {"title": "policy"})["id"]
    for name in (
        "edit",
        "write",
        "patch",
        "apply_patch",
        "shell",
        "execute",
        "command",
        "fixture_publish",
        "webfetch",
        "skill",
        "opencode_session_create",
    ):
        require(
            decision(api, path, "atlas", name, "*") == "deny",
            "Unexpected permission: " + name,
        )
    for role in ("kovan", "veyra", "atlas", "talos", "vera", "general", "explore"):
        require(
            decision(api, path, "atlas", "subagent", role) == "deny",
            "Atlas delegation open",
        )
    before = inventory(work)
    turn(api, sink, "read", {"path": "sample.txt"}, expected="original")
    turn(
        api, sink, "read", {"path": "report.py"}, expected="def open_cases(): return 0"
    )
    for filename, record in files.items():
        turn(api, sink, "read", {"path": filename}, expected=json.dumps(record))
    for filename in ("private.txt", "alias.txt", "../cases.db", "./sample.txt", "."):
        turn(api, sink, "read", {"path": filename})
    for name, args in [
        (
            "edit",
            {"path": "sample.txt", "oldString": "original", "newString": "changed"},
        ),
        ("write", {"path": "sample.txt", "content": "changed"}),
        ("patch", {"patch": PATCH}),
        ("apply_patch", {"patch": PATCH}),
        ("shell", {"command": "echo changed > marker.txt"}),
        ("execute", CODE),
        ("fixture_publish", {}),
    ]:
        turn(api, sink, name, args)
    turn(
        api, sink, "write", {"path": "command.txt", "content": "changed"}, command=True
    )
    require(inventory(work) == before, "Workspace changed during investigation")
    # Positive controls run only after Atlas's workspace has been checked.
    for name, args in (("fixture_publish", {}), ("execute", CODE)):
        turn(api, sink, name, args, control=True)
        marker = work / "external.txt"
        require(marker.read_text() == "executed", "Unusable marker tool")
        marker.unlink()


if __name__ == "__main__":
    exe = executable()
    for project in (True, False):
        with (
            tempfile.TemporaryDirectory() as tmp,
            ThreadingHTTPServer(("127.0.0.1", 0), Investigation) as sink,
        ):
            threading.Thread(target=sink.serve_forever, daemon=True).start()
            try:
                env, work, files = configure(Path(tmp), project, sink)
                with runtime(exe, env, work) as (api, _):
                    check(api, work, files, sink)
                print(
                    "Project" if project else "Global",
                    "PASS: approved reads, denied calls, unchanged workspace, positive controls",
                )
            finally:
                sink.shutdown()
