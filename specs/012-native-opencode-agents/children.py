"""Exercise native session lifetimes with scripted loopback turns, never live inference."""

import json
import re
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from probe import executable, prepare, require, runtime

MODEL = {"providerID": "fixture", "id": "reader"}
RULES = [
    {"action": action, "resource": "*", "effect": "deny"}
    for action in ("edit", "shell", "execute")
]


class Script(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        state = self.server
        tools = {t["function"]["name"] for t in data.get("tools", [])}
        delta = {"role": "assistant", "content": "## Objective\n- Verify the fixture."}
        finish = "stop"
        last = data["messages"][-1]
        content = str(last.get("content", ""))
        if (
            "subagent" in tools
            and state.launch
            and "dispatch_" + state.launch["prompt"] in content
        ):
            args = state.launch
            state.launch = None
            delta = {
                "role": "assistant",
                "tool_calls": [
                    {
                        "index": 0,
                        "id": "call_" + args["prompt"],
                        "type": "function",
                        "function": {"name": "subagent", "arguments": json.dumps(args)},
                    }
                ],
            }
            finish = "tool_calls"
        elif state.marker and state.marker in content and "subagent" not in tools:
            state.child_tools = tools
            state.seen.set()
            state.marker = None
            if not state.release.wait(30):
                self.send_error(408)
                return
        self.respond(delta, finish)

    def respond(self, delta, finish):
        chunks = []
        for item, reason in ((delta, None), ({}, finish)):
            frame = {
                "id": "chatcmpl-fixture",
                "object": "chat.completion.chunk",
                "created": 1,
                "model": "reader",
                "choices": [{"index": 0, "delta": item, "finish_reason": reason}],
            }
            chunks.append("data: " + json.dumps(frame) + "\n\n")
        body = ("".join(chunks) + "data: [DONE]\n\n").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def setup(root, project, sink):
    env, work = prepare(root, project, sink)
    config = root / "XDG_CONFIG_HOME/opencode"
    target = config / "opencode.json"
    cfg = json.loads(target.read_text())
    cfg["providers"] = {
        "fixture": {
            "name": "Offline",
            "package": "@opencode/ai/providers/openai-compatible",
            "settings": {
                "baseURL": f"http://127.0.0.1:{sink.server_port}/v1",
                "apiKey": "fixture-only",
            },
            "models": {
                "reader": {
                    "modelID": "reader",
                    "capabilities": {
                        "tools": True,
                        "input": ["text"],
                        "output": ["text"],
                    },
                    "limit": {"context": 262144, "output": 4096},
                }
            },
        }
    }
    cfg["model"] = "fixture/reader"
    target.write_text(json.dumps(cfg))
    if project:
        target = work / "opencode.json"
        policy = json.loads(target.read_text())
        policy["model"] = "fixture/reader"
        target.write_text(json.dumps(policy))
    for file in ((work / ".opencode" if project else config) / "agents").glob("*.md"):
        text, count = re.subn(
            r"(?m)^model: .*",
            'model: "fixture/reader"',
            file.read_text(encoding="utf-8"),
        )
        require(count == 1, "Missing role model")
        file.write_text(text, encoding="utf-8")
    return env, work


def wait_for(test, label):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        value = test()
        if value:
            return value
        time.sleep(0.1)
    raise RuntimeError("Timeout: " + label)


def decision(api, path, agent, action, resource):
    result = api(
        path + "/permission",
        {"agent": agent, "action": action, "resources": [resource], "save": [resource]},
    )
    if result["effect"] == "ask":
        api(path + "/permission/" + result["id"] + "/reply", {"decision": "reject"})
    return result["effect"]


def check_child(api, path, expected):
    info = api(path)
    require(info["agent"] == "kovan", "Unexpected child identity")
    if expected == "deny":
        require(info.get("permissions") == RULES, "Missing session policy")
    require(decision(api, path, "kovan", "execute", "*") == "deny", "Code Mode enabled")
    for action, resource in (("edit", "sample.txt"), ("shell", "echo fixture")):
        actual = decision(api, path, "kovan", action, resource)
        require(actual == expected, f"Kovan {action} expected {expected}, got {actual}")


def switch(api, parent, role):
    api(parent + "/agent", {"agent": role})
    require(api(parent)["agent"] == role, "Agent switch failed")
    for target in ("kovan", "veyra", "atlas", "talos", "vera"):
        expected = "deny" if role == "atlas" else "allow"
        require(
            decision(api, parent, role, "subagent", target) == expected,
            "Unexpected route " + target,
        )


def child_path(api, parent, marker):
    for message in api(parent + "/message"):
        for part in message.get("content", []):
            if part.get("name") != "subagent":
                continue
            state = part["state"]
            if state.get("input", {}).get("prompt") != marker:
                continue
            require(state["status"] != "error", "Native child tool failed")
            if state["status"] == "completed":
                return "session/" + state["metadata"]["sessionID"]


def idle_ids(api, path):
    return {
        m["id"]
        for m in api(path + "/message")
        if m["type"] == "idle" and m["outcome"] == "succeeded"
    }


def launch(api, parent, sink, marker, expected, child=None, transition=False):
    require(api(parent)["agent"] == "kael", "Never launch from Atlas")
    sink.seen.clear()
    sink.release.clear()
    sink.marker = marker
    sink.launch = {
        "agent": "kovan",
        "description": "Check synthetic fixture",
        "prompt": marker,
    }
    before = idle_ids(api, child) if child else set()
    if child:
        sink.launch["sessionID"] = child.split("/")[-1]
    try:
        api(parent + "/prompt", {"text": "dispatch_" + marker})
        require(sink.seen.wait(12), "No held child request")
        path = wait_for(lambda: child_path(api, parent, marker), "native child")
        require(not child or path == child, "Resume created a different session")
        require(api(path)["parentID"] == parent.split("/")[-1], "Wrong parent")
        require(not (idle_ids(api, path) - before), "Turn ended before policy check")
        require(
            ("shell" in sink.child_tools) == (expected == "allow"),
            "Child tool mismatch",
        )
        check_child(api, path, expected)
        if transition:
            require(not api(parent).get("permissions"), "Unexpected parent policy")
            api(parent, {"permissions": RULES}, "PATCH")
            switch(api, parent, "atlas")
            for action, resource in (("edit", "sample.txt"), ("shell", "echo fixture")):
                require(
                    decision(api, parent, "kovan", action, resource) == "deny",
                    "Parent restriction missing",
                )
            check_child(api, path, expected)
            require(
                not (idle_ids(api, path) - before), "Child stopped during transition"
            )
            print(
                "Running Kovan retained edit and shell after parent restriction and Atlas switch"
            )
        parent_before = idle_ids(api, parent)
    finally:
        sink.release.set()
    wait_for(lambda: idle_ids(api, path) - before, "successful child completion")
    wait_for(lambda: idle_ids(api, parent) - parent_before, "parent report")
    check_child(api, path, expected)
    print(marker, expected)
    return path


def compacted(api, path):
    return any(
        m["type"] == "compaction" and m["status"] == "completed"
        for m in api(path + "/message")
    )


def main(exe, root, project, sink):
    env, work = setup(root, project, sink)
    sink.seen = threading.Event()
    sink.release = threading.Event()
    sink.marker = None
    sink.launch = None
    with runtime(exe, env, work) as (api, _):
        parent = "session/" + api("session", {"title": "isolation"})["id"]
        api(parent + "/model", {"model": MODEL})
        switch(api, parent, "atlas")
        switch(api, parent, "kael")
        old = launch(api, parent, sink, "initial", "allow", transition=True)
        switch(api, parent, "kael")
        launch(api, parent, sink, "old_resume", "allow", old)
        fresh = launch(api, parent, sink, "restricted", "deny")
        require(fresh != old, "Unexpected privileged child reuse")
        switch(api, parent, "atlas")
        cases = []
        for path, effect in ((old, "allow"), (fresh, "deny")):
            fork = "session/" + api(path + "/fork", {})["id"]
            require(
                fork != path and api(fork)["fork"]["sessionID"] == path.split("/")[-1],
                "Wrong fork",
            )
            check_child(api, fork, effect)
            api(path + "/compact", {})
            wait_for(lambda path=path: compacted(api, path), "completed compaction")
            check_child(api, path, effect)
            cases.append((path, fork, effect))
            print("Fork and compaction", effect)
    with runtime(exe, env, work) as (api, _):
        require(api(parent)["agent"] == "atlas", "Lost selected Atlas")
        require(api(parent)["permissions"] == RULES, "Lost parent policy")
        require(
            decision(api, parent, "atlas", "subagent", "kovan") == "deny",
            "Restart opened Atlas",
        )
        for path, fork, effect in cases:
            check_child(api, path, effect)
            check_child(api, fork, effect)
            require(compacted(api, path), "Lost compaction")
        switch(api, parent, "kael")
        launch(api, parent, sink, "restricted_resume", "deny", fresh)
        # This is a disposable child with no session rules. Never replace existing rules.
        require(not api(old).get("permissions"), "Unexpected child policy")
        api(old, {"permissions": RULES}, "PATCH")
        check_child(api, old, "deny")
        check_child(api, cases[0][1], "allow")
        launch(api, parent, sink, "explicitly_restricted", "deny", old)
        switch(api, parent, "atlas")
    print("Reproduced stale child authority. Atlas delegation remains BLOCKED.")


if __name__ == "__main__":
    exe = executable()
    for project in (True, False):
        print("Project" if project else "Global", flush=True)
        with (
            tempfile.TemporaryDirectory() as tmp,
            ThreadingHTTPServer(("127.0.0.1", 0), Script) as sink,
        ):
            threading.Thread(target=sink.serve_forever, daemon=True).start()
            try:
                main(exe, Path(tmp), project, sink)
            finally:
                sink.shutdown()
