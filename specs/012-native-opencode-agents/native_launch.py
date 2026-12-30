"""Offline acceptance of the packaged native launcher against OpenCode 2.6.7."""

import json
import queue
import shutil
import sys
import tempfile
import threading
from contextlib import chdir
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from children import MODEL as LOCAL_MODEL
from children import Script, decision, idle_ids, wait_for
from execution import results
from probe import MODEL, OVERRIDE, ROOT, Sink, client, executable, isolated, require

sys.path.insert(0, str(ROOT))
from olympus.harnesses.opencode import native_session as native


def denied_dispatch(api, worker):
    path = "session/" + api("session", {"title": "Atlas denial"})["id"]
    api(path + "/agent", {"agent": "atlas"})
    api(path + "/model", {"model": LOCAL_MODEL})
    api(
        path,
        {"permissions": [{"action": "subagent", "resource": "*", "effect": "allow"}]},
        "PATCH",
    )
    worker.launch = {
        "agent": "kovan",
        "description": "Negative control",
        "prompt": "blocked",
    }
    worker.marker = None
    api(path + "/prompt", {"text": "dispatch_blocked"})
    wait_for(lambda: idle_ids(api, path), "Atlas negative control")
    (event,) = results(api, path)
    require(
        worker.launch is None
        and event["status"] == "error"
        and "Atlas can only inspect" in event["error"]["message"]
        and not event.get("metadata", {}).get("sessionID"),
        "Atlas dispatch escaped guard",
    )
    print("Atlas session override blocked", flush=True)


def exercise(exe, root, sink, worker, project):
    env, work, config = isolated(root)
    agents = (work / ".opencode" if project else config) / "agents"
    agents.mkdir(parents=True)
    for role in ("kael", "atlas", "veyra", "kovan", "vera", "talos"):
        file = role + ".md"
        text = (ROOT / ".opencode/agents" / file).read_text(encoding="utf-8")
        if not project and role in ("kael", "atlas"):
            text = text.replace(MODEL + "#high", OVERRIDE + "#medium")
        (agents / file).write_text(text, encoding="utf-8")
    if project:
        shutil.copyfile(ROOT / "opencode.jsonc", work / "opencode.jsonc")
    cfg = {
        "permissions": [
            {"action": "read", "resource": "private.txt", "effect": "deny"}
        ],
        "providers": {
            "fixture": {
                "name": "Offline",
                "package": "@opencode/ai/providers/openai-compatible",
                "settings": {
                    "baseURL": f"http://127.0.0.1:{worker.server_port}/v1",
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
            },
            "openai": {
                "settings": {
                    "baseURL": f"http://127.0.0.1:{sink.server_port}/v1",
                    "apiKey": "fixture-only",
                }
            },
        },
    }
    (config / "opencode.json").write_text(json.dumps(cfg))
    with chdir(work):
        baseline = native.listing(exe, env)
        with native.activate(exe, env) as (url, auth, rows):
            api = client(url, auth)
            path = "session/" + api("session", {"title": "Native transitions"})["id"]
            for role in ("build", "plan"):
                for target in native.OLYMPUS:
                    require(
                        decision(api, path, role, "subagent", target) == "deny",
                        f"{role} can delegate to {target}",
                    )
            for role in ("kael", "atlas"):
                for action, resource in (
                    ("read", "private.txt"),
                    ("edit", "sample.txt"),
                    ("shell", "*"),
                    ("execute", "*"),
                ):
                    require(
                        decision(api, path, role, action, resource) == "deny",
                        "Lost restriction",
                    )
                require(
                    decision(api, path, role, "subagent", "kovan")
                    == ("deny" if role == "atlas" else "allow"),
                    "Delegation policy",
                )
            require(
                decision(api, path, "build", "edit", "sample.txt")
                == ("ask" if project else "allow"),
                "Build edit policy",
            )
            require(
                decision(
                    api,
                    path,
                    "atlas",
                    "edit",
                    str(Path(env["USERPROFILE"]) / ".opencode/plan/a.md"),
                )
                == "deny",
                "Plan file grant",
            )

            def turn(role):
                api(path + "/agent", {"agent": role})
                api(path + "/model", {"model": rows["kael"]["model"]})
                api(path + "/prompt", {"text": "Inspect the sample."})
                data = sink.requests.get(timeout=15)
                require(
                    data["model"] == (MODEL if project else OVERRIDE)
                    and data["reasoning"]["effort"]
                    == ("high" if project else "medium"),
                    "Model override",
                )
                tools = {t["name"] for t in data["tools"]}
                if role in native.PARENTS:
                    require(
                        ("subagent" in tools) == (role == "kael")
                        and not tools.intersection(
                            {"execute", "shell", "patch", "edit", "write"}
                        ),
                        "Unexpected tool surface",
                    )
                return "\n".join(
                    x["content"]
                    for x in data["input"]
                    if isinstance(x.get("content"), str)
                )

            opening = turn("build").split("\n\n", 1)[0]
            for role in ("atlas", "kael", "atlas"):
                message = turn(role)
                require(
                    opening
                    and message.startswith(opening)
                    and rows[role]["instructions"]["selected"] in message,
                    "Missing native or Olympus instructions",
                )
                transition = rows["plan"]["instructions"]["unselected"]
                if role == "kael":
                    require(transition in message, "Missing Plan exit")
                else:
                    require(
                        message.rfind(rows["atlas"]["instructions"]["selected"])
                        > message.rfind(transition),
                        "Missing Plan entry",
                    )
            denied_dispatch(api, worker)
        # Simulate a plugin that loads but never registers the transform.
        broken = root / "inactive"
        broken.mkdir()
        (broken / "index.ts").write_text(
            'export default {id:"fixture.empty", async setup() {}}'
        )
        with patch.object(native, "PLUGIN", broken):
            try:
                with native.activate(exe, env):
                    raise AssertionError("Inactive plugin admitted")
            except ValueError as error:
                require(
                    "activation failed" in str(error)
                    or "Missing Build/Plan permissions" in str(error),
                    "Unexpected fallback error",
                )
        restored = native.listing(exe, env)
        for role in ("build", "plan", "kael", "atlas"):
            require(restored[role] == baseline[role], "Persistent profile change")
        print(
            "Project" if project else "Global",
            "activation, transitions, permissions and fallback passed",
            flush=True,
        )


if __name__ == "__main__":
    exe = executable()
    with (
        ThreadingHTTPServer(("127.0.0.1", 0), Sink) as sink,
        ThreadingHTTPServer(("127.0.0.1", 0), Script) as worker,
    ):
        threading.Thread(target=worker.serve_forever, daemon=True).start()
        sink.requests = queue.Queue()
        threading.Thread(target=sink.serve_forever, daemon=True).start()
        try:
            for project in (False, True):
                with tempfile.TemporaryDirectory() as tmp:
                    exercise(exe, Path(tmp), sink, worker, project)
        finally:
            sink.shutdown()
            worker.shutdown()
