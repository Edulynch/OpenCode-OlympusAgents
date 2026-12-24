"""Run the #458 prototype against native OpenCode with a local request sink."""

import base64
import difflib
import json
import os
import queue
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

LAB = Path(__file__).resolve().parent
ROOT = LAB.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from render_harnesses import outputs_for

STANDING = "When Kael is selected, automatically delegate useful independent research to Veyra."
MODEL = "gpt-6.2-sol"
OVERRIDE = "gpt-6.3-astra"


def require(condition, label):
    if not condition:
        raise RuntimeError(label)


class Sink(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        if self.path != "/v1/responses":
            self.send_error(404)
            return
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.send_response(400)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(
            b'{"error":{"message":"offline stop","type":"invalid_request_error"}}'
        )
        self.server.requests.put(body)


def prepare(root, project, sink):
    env = {
        key: os.environ[key]
        for key in (
            "SYSTEMROOT",
            "WINDIR",
            "COMSPEC",
            "PATH",
            "PATHEXT",
            "SYSTEMDRIVE",
            "PROCESSOR_ARCHITECTURE",
            "NUMBER_OF_PROCESSORS",
        )
        if key in os.environ
    }
    for key in (
        "HOME",
        "USERPROFILE",
        "APPDATA",
        "LOCALAPPDATA",
        "TEMP",
        "TMP",
        "XDG_CONFIG_HOME",
        "XDG_CACHE_HOME",
        "XDG_STATE_HOME",
        "XDG_DATA_HOME",
    ):
        (root / key).mkdir()
        env[key] = str(root / key)
    env.update(
        OPENCODE_DISABLE_MODELS_FETCH="1",
        OPENCODE_DISABLE_AUTOUPDATE="1",
        OPENAI_API_KEY="fixture-only",
        NO_PROXY="127.0.0.1",
        HTTPS_PROXY="http://127.0.0.1:1",
        HTTP_PROXY="http://127.0.0.1:1",
        OPENCODE_SERVER_USERNAME="opencode",
        OPENCODE_SERVER_PASSWORD=secrets.token_hex(24),
    )
    work = root / "repo"
    work.mkdir()
    config = root / "XDG_CONFIG_HOME/opencode"
    config.mkdir()
    agents = (work / ".opencode" if project else config) / "agents"
    agents.mkdir(parents=True)
    outputs = outputs_for(ROOT, "opencode")
    for role in ("kael", "atlas", "kovan", "veyra", "vera", "talos"):
        text = outputs[ROOT / ".opencode/agents" / (role + ".md")]
        if role in ("kael", "atlas"):
            # Only the isolated fixture omits the replacement system prompt.
            header, sep, _ = text.partition("\n---\n")
            require(sep, "Missing rendered frontmatter")
            text = header + sep
            if role == "atlas":
                # Inherit user read restrictions instead of appending blanket grants.
                text = re.sub(
                    r'(?m)^  - action: \w+\n    resource: "\*"\n    effect: allow\n',
                    "",
                    text,
                )
            if not project:
                text = text.replace(f"{MODEL}#high", f"{OVERRIDE}#medium")
        (agents / (role + ".md")).write_text(text, encoding="utf-8")
    cfg = {
        "plugins": [
            {
                "package": str(LAB / "plugin"),
                "options": {"project": project, "sources": ["sample.txt"]},
            }
        ],
        "providers": {
            "openai": {
                "settings": {
                    "baseURL": f"http://127.0.0.1:{sink.server_port}/v1",
                    "apiKey": "fixture-only",
                }
            }
        },
        "default_agent": "kael",
        "permissions": [
            {"action": "read", "resource": "private.txt", "effect": "deny"},
            {"action": "edit", "resource": "protected.txt", "effect": "deny"},
        ],
    }
    if project:
        policy = json.loads(
            re.sub(r"(?m)^\s*//.*$", "", outputs[ROOT / "opencode.jsonc"])
        )
        policy["permissions"].remove(
            {"action": "edit", "resource": "*", "effect": "ask"}
        )
        (work / "opencode.json").write_text(json.dumps(policy), encoding="utf-8")
    else:
        cfg["permissions"].append(
            {"action": "external_directory", "resource": "*", "effect": "ask"}
        )
    (config / "opencode.json").write_text(json.dumps(cfg), encoding="utf-8")
    (work / "AGENTS.md").write_text(STANDING, encoding="utf-8")
    return env, work


def check_permissions(api, project, home):
    for role in ("build", "plan", "atlas", "kael"):
        path = (
            "session/" + api("session", {"title": "permissions"})["id"] + "/permission"
        )

        def check(action, resource, expected, path=path, role=role):
            result = api(
                path,
                {
                    "agent": role,
                    "action": action,
                    "resources": [resource],
                    "save": [resource],
                },
            )
            if result["effect"] == "ask":
                api(path + "/" + result["id"] + "/reply", {"decision": "reject"})
            require(
                result["effect"] == expected,
                f"{role} {action} {resource}: expected {expected}, got {result['effect']}",
            )

        check("read", "private.txt", "deny")
        check("read", "sample.txt", "allow")
        check("edit", "protected.txt", "deny")
        if role == "build":
            check("edit", "sample.txt", "ask" if project else "allow")
            check("shell", "echo fixture", "deny" if project else "allow")
            check("subagent", "general", "deny" if project else "allow")
            continue
        check("edit", "sample.txt", "deny")
        check("edit", "outside-worktree", "deny")
        check(
            "edit",
            str(home / ".opencode/plan/example.md"),
            "allow" if role == "plan" else "deny",
        )
        for action in (
            "shell",
            "execute",
            "opencode_session_create",
            "opencode_worktree_create",
        ):
            check(action, "*", "deny")
        check("subagent", "general", "deny")
        check("subagent", "veyra", "allow" if role == "kael" else "deny")
        check("subagent", "kovan", "allow" if role == "kael" else "deny")
        if role == "kael":
            api(
                path.removesuffix("/permission"),
                {
                    "permissions": [
                        {"action": "subagent", "resource": "veyra", "effect": "deny"}
                    ]
                },
                method="PATCH",
            )
            check("subagent", "veyra", "deny")
            check("subagent", "kovan", "allow")
        if role != "plan":
            check("patch", "sample.txt", "deny")
    print("Permission matrix passed", flush=True)


def check_requests(api, catalog, requests, project):
    variant = "high" if project else "medium"
    model = MODEL if project else OVERRIDE
    for role in ("kael", "atlas"):
        row = catalog[role]
        require(
            row["name"] == role.title() and not row.get("system"),
            role + " identity/system",
        )
        require(
            row["model"]["variant"] == variant and row["model"]["id"] == model,
            role + " model override",
        )
    require(
        catalog["kael"]["mode"] == "primary" and catalog["atlas"]["mode"] == "all",
        "Role modes",
    )
    plan = catalog["plan"]["instructions"]
    atlas = catalog["atlas"]["instructions"]
    require(
        atlas["selected"].startswith(plan["selected"])
        and atlas["unselected"] == plan["unselected"],
        "Lost Plan transitions",
    )

    def turn(path, role):
        api(path + "/agent", {"agent": role})
        api(
            path + "/model",
            {"model": {"providerID": "openai", "id": model, "variant": variant}},
        )
        api(path + "/prompt", {"text": "Inspect the fixture."})
        data = requests.get(timeout=15)
        require(
            data["model"] == model and data["reasoning"]["effort"] == variant,
            "Wire model",
        )
        tools = {t["name"] for t in data["tools"]}
        if role == "atlas":
            require(tools == {"read"}, "Unexpected Atlas tools")
        if role in ("kael", "atlas"):
            require(
                tools
                <= {
                    "glob",
                    "grep",
                    "read",
                    "skill",
                    "question",
                    "subagent",
                    "webfetch",
                    "websearch",
                },
                "Unexpected tool for " + role,
            )
            require(
                ("subagent" in tools) == (role == "kael"), "Wrong delegation surface"
            )
        print(role, variant, sorted(tools), flush=True)
        return "\n".join(
            x["content"] for x in data["input"] if isinstance(x.get("content"), str)
        )

    def session():
        return "session/" + api("session", {"title": "offline"})["id"]

    base = turn(session(), "build")
    for role in ("plan", "kael", "atlas"):
        message = turn(session(), role)
        shared = difflib.SequenceMatcher(
            None, base.splitlines(), message.splitlines(), autojunk=False
        )
        common = sum(
            len(line)
            for block in shared.get_matching_blocks()
            for line in base.splitlines()[block.a : block.a + block.size]
        )
        print("shared line characters", common, "of", len(message))
        require(
            message.startswith(base.split("\n\n", 1)[0]) and common > len(message) // 2,
            role + " native instructions missing",
        )
        require(
            catalog[role]["instructions"]["selected"] in message, role + " selection"
        )
        require(STANDING in message, "Missing project delegation instruction")
    path = session()
    turn(path, "atlas")
    switched = turn(path, "kael")
    require(plan["unselected"] in switched, "Missing Plan exit")
    returned = turn(path, "atlas")
    require(
        returned.rfind(atlas["selected"]) > returned.rfind(plan["unselected"]),
        "Missing Plan re-entry",
    )


@contextmanager
def runtime(exe, env, work):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    auth = base64.b64encode(
        ("opencode:" + env["OPENCODE_SERVER_PASSWORD"]).encode()
    ).decode()
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def api(path, data=None, method=None):
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/{path}",
            method=method,
            headers={
                "Authorization": "Basic " + auth,
                "Content-Type": "application/json",
            },
            data=json.dumps(data).encode() if data is not None else None,
        )
        with client.open(req, timeout=10) as response:
            obj = json.loads(response.read() or b"{}")
            return obj.get("data", obj) if isinstance(obj, dict) else obj

    proc = subprocess.Popen(
        [exe, "serve", "--hostname", "127.0.0.1", "--port", str(port)],
        cwd=work,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            require(proc.poll() is None, "OpenCode exited during startup")
            try:
                catalog = {item["id"]: item for item in api("agent")}
                if "veyra" in catalog and "atlas" in catalog:
                    break
            except OSError:
                pass
            time.sleep(0.1)
        else:
            raise RuntimeError("Agent registration timed out")
        yield api, catalog
    finally:
        proc.terminate()
        proc.wait(timeout=10)


def executable():
    if len(sys.argv) == 2:
        exe = Path(sys.argv[1]).resolve(strict=True)
    else:
        shim = shutil.which("opencode.cmd")
        require(shim, "Pass the path to the native OpenCode executable")
        exe = Path(shim).parent / "node_modules/@opencode/cli/bin/opencode.exe"
    require(
        subprocess.check_output([exe, "--version"], text=True).strip()
        == "opencode v2.6.7",
        "Expected OpenCode 2.6.7",
    )
    return exe


if __name__ == "__main__":
    exe = executable()
    for project in (True, False):
        print("Project" if project else "Global", flush=True)
        with (
            tempfile.TemporaryDirectory() as tmp,
            ThreadingHTTPServer(("127.0.0.1", 0), Sink) as sink,
        ):
            sink.requests = queue.Queue()
            threading.Thread(target=sink.serve_forever, daemon=True).start()
            try:
                env, work = prepare(Path(tmp), project, sink)
                with runtime(exe, env, work) as (api, catalog):
                    check_permissions(api, project, Path(env["USERPROFILE"]))
                    check_requests(api, catalog, sink.requests, project)
            finally:
                sink.shutdown()
    print("PASS: native assembly and permission checks, no inference")
