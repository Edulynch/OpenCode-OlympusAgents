"""Offline Codex work demo. Run from the checkout with py -3 -I -B. No login or live provider."""

from contextlib import redirect_stdout
import http.server
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from unittest.mock import patch

if __name__ == "__main__":
    if not __debug__ or not sys.flags.isolated or not sys.dont_write_bytecode:
        raise SystemExit("Use py -3 -I -B")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from olympus import cli
from olympus.harnesses.codex import work_client as native
from olympus.harnesses.codex.work_session import MODEL

ORIGINAL = "def total(price, count):\n    return price + count\n"
EXPECTED = ORIGINAL.replace("price + count", "price * count")
CHECK = "from invoice import total\nassert total(5, 3) == 15\n"
REGRESSION = "from invoice import total\nassert total(5, 0) == 0\n"
EDITS = [
    dict(file="invoice.py", search="price + count", replace="price * count"),
    dict(file="test_zero.py", search="", replace=REGRESSION),
]


class Script:
    def __init__(self, scenario):
        self.scenario = scenario
        self.requests = []
        self.failures = []
        self.sent = set()

    def reply(self, body):
        context = json.dumps(body["input"])
        assert "outside-fixture-sentinel" not in context and body["model"] == MODEL
        assignments = [x["recipient"] for x in body["input"]
                       if x.get("type") == "agent_message" and x.get("author") == "/root"]
        role = assignments[0].split("/")[-1].removeprefix("task_") if assignments else "kael"
        assert body["reasoning"]["effort"] == {"kael": "low", "atlas": "medium", "kovan": "medium",
                                                "veyra": "low", "vera": "high", "talos": "high"}[role]
        self.requests.append(role)
        n = len(self.requests)
        assert n <= 34

        def message(text):
            return dict(type="message", id=f"msg_{n}", role="assistant",
                        content=[dict(type="output_text", text=text)])

        def call(name, **args):
            return dict(type="function_call", id=f"fc_{n}", call_id=f"call_{n}", namespace="collaboration",
                        name=name, arguments=json.dumps(args))

        def tool(name, **args):
            code = "text((await tools.olympus__" + name + "(" + json.dumps(args) + ")).structuredContent)"
            return dict(type="custom_tool_call", id=f"ct_{n}", call_id=f"call_{n}",
                        namespace="functions", name="exec", input=code)

        if self.requests.count(role) == 1:
            return tool("read_sources")
        assert "price + count" in context
        if self.scenario == "advice":
            assert role == "kael"
            return message("The total uses addition instead of multiplication.")
        if self.scenario == "forged":
            assert role == "kael"
            return tool("propose", edits=EDITS)
        if role == "kael":
            questions = {
                "veyra": "Localiza el cálculo.",
                "atlas": "Recomienda el cambio más pequeño.",
                "talos": "Revisa los límites de acceso a datos.",
                "kovan": "Corrige el cálculo y añade un caso para cantidad cero.",
                "vera": "Comprueba el parche propuesto y su alcance.",
            }
            roster = list(questions) if self.scenario == "team" else ["kovan"]
            if self.scenario == "review":
                roster.append("vera")
            for next_role in roster:
                if next_role not in self.sent:
                    self.sent.add(next_role)
                    return call("spawn_agent", agent_type=next_role, task_name="task_" + next_role,
                                fork_turns="none", message=questions[next_role])
                if "done-" + next_role not in context:
                    return call("wait_agent", timeout_ms=10000)
            return message("Review the proposed calculation and regression check.")
        if role == "vera":
            if self.requests.count(role) == 2:
                return tool("read_sources", diff=True)
            assert "diff --git" in context and "price * count" in context
        if role != "kovan":
            return message("done-" + role)
        if self.requests.count(role) == 2:
            if self.scenario == "correction":
                return tool("propose", edits=[dict(file="invoice.py", search="missing", replace="x")])
            return tool("propose", edits=EDITS)
        if self.scenario == "correction" and self.requests.count(role) == 3:
            return tool("propose", edits=EDITS)
        assert "sha256" in context
        return message("done-kovan")

    def handler(self):
        script = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                try:
                    assert self.path == "/v1/responses" and not self.headers.get("Authorization")
                    item = script.reply(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                    rid = f"resp_{len(script.requests)}"
                    usage = dict(input_tokens=50, output_tokens=10, total_tokens=60,
                                 input_tokens_details=dict(cached_tokens=0),
                                 output_tokens_details=dict(reasoning_tokens=0))
                    events = [dict(type="response.created", response=dict(id=rid)),
                              dict(type="response.output_item.done", output_index=0, item=item),
                              dict(type="response.completed", response=dict(
                                  id=rid, output=[item], status="completed", usage=usage))]
                    data = "".join("data: " + json.dumps(e) + "\n\n" for e in events).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                except Exception as error:
                    script.failures.append(error)
                    self.send_error(500)

        return Handler

    def run(self, session, lab, project, renderer):
        home = native.profile(renderer)
        env = native.environment(home, lab)
        env.update(HTTPS_PROXY="http://127.0.0.1:1", HTTP_PROXY="http://127.0.0.1:1",
                   ALL_PROXY="http://127.0.0.1:1", NO_PROXY="127.0.0.1,localhost")
        assert not (home / "auth.json").exists()
        with http.server.HTTPServer(("127.0.0.1", 0), self.handler()) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                settings = native.settings(project)
                settings.update(
                    model_provider='"offline"', cli_auth_credentials_store='"ephemeral"',
                    model_providers=('{offline={name="Fixture",base_url="http://127.0.0.1:'
                                     + str(server.server_port) + '/v1",wire_api="responses",request_max_retries=0,'
                                     'stream_max_retries=0,requires_openai_auth=false,supports_websockets=false}}'))
                native.execute(session, lab, project, native.binary(), home, env, settings, offline=True)
            finally:
                server.shutdown()
                thread.join()
                assert not (home / "auth.json").exists()
                if self.failures:
                    raise self.failures[0]
        if self.scenario == "stale":
            (self.repo / "invoice.py").write_bytes(b"# concurrent update\n")


def check(repo, name):
    cmd = "import sys,runpy; sys.path.insert(0,'.'); runpy.run_path(" + repr(name) + ")"
    result = subprocess.run([sys.executable, "-I", "-B", "-c", cmd], cwd=repo, capture_output=True)
    assert result.returncode == 0 or b"AssertionError" in result.stderr
    return result.returncode


def demo(root, scenario, budget=None):
    repo = root / ("Proyecto de práctica " + scenario)
    repo.mkdir()
    (repo / "invoice.py").write_bytes(ORIGINAL.encode())
    (repo / "test_invoice.py").write_bytes(CHECK.encode())
    (repo / ".env").write_bytes(b"outside-fixture-sentinel")
    (repo / ".codex").mkdir()
    (repo / ".codex/config.toml").write_bytes(b"outside-fixture-sentinel")
    (repo / "AGENTS.md").write_bytes(b"outside-fixture-sentinel")
    exercise(root, repo, scenario, budget)


def exercise(root, repo, scenario, budget=None):
    """Run against an already seeded disposable invoice fixture."""
    original = {p: p.read_bytes() for p in repo.rglob("*") if p.is_file()}
    assert check(repo, "test_invoice.py") == 1
    scripted = Script(scenario)
    scripted.repo = repo
    args = ["codex", "work", "--run", "--json", "--target", str(repo),
            "--task", "Revisa el cálculo del total", "--context", "test_invoice.py"]
    if scenario == "advice":
        args.extend(["--context", "invoice.py"])
    else:
        args.extend(["--file", "invoice.py", "--new", "test_zero.py"])
    if budget:
        args.extend(["--budget", *map(str, budget)])
    out = StringIO()
    with patch.object(native, "run", scripted.run), redirect_stdout(out):
        code = cli.main(args)
    result = json.loads(out.getvalue())
    if scenario == "stale":
        original[repo / "invoice.py"] = b"# concurrent update\n"
    assert original == {p: p.read_bytes() for p in repo.rglob("*") if p.is_file()}
    if budget:
        n = len(scripted.requests)
        assert result.get("usage") == dict(requests=n, input=50*n, output=10*n), result
        if "error" in result:
            assert n == min(budget[0], (budget[1]+49)//50, (budget[2]+9)//10)
            assert code and "budget exhausted" in result["error"] and "patch" not in result
            print("PASS budget", budget, "stopped at", n, "no patch")
            return
        assert n == 7
    assert scripted.requests and not scripted.failures, result
    if scenario in ("stale", "forged"):
        reason = "changed during" if scenario == "stale" else "Only the assigned Kovan"
        assert code and "patch" not in result and reason in result["error"], result
        print(f"PASS {scenario} · blocked · no export")
        return
    assert code == 0, result
    if scenario == "advice":
        assert "patch" not in result and set(result["answers"]) == {"kael"}
        print("PASS advice · read-only answer")
        return
    expected = {"kael", "kovan", "atlas", "veyra", "talos", "vera"} if scenario == "team" else {"kael", "kovan"}
    if scenario == "review":
        expected.add("vera")
    assert set(result["answers"]) == expected
    path = Path(result["patch"])
    assert path.resolve().is_relative_to(root) and not path.is_relative_to(repo)
    git = ["git", "-c", "core.autocrlf=false", "apply"]
    subprocess.run([*git, "--check", "--", str(path)], cwd=repo, check=True)
    subprocess.run([*git, "--", str(path)], cwd=repo, check=True)
    # Execute only the exact, locally authored fixture after checking every byte.
    original[repo / "invoice.py"] = EXPECTED.encode()
    original[repo / "test_zero.py"] = REGRESSION.encode()
    assert original == {p: p.read_bytes() for p in repo.rglob("*") if p.is_file()}
    assert check(repo, "test_invoice.py") == check(repo, "test_zero.py") == 0
    print(f"PASS {scenario} · Git check + apply · 1 failed before, 2 passed after · {result['sha256'][:12]}")


if __name__ == "__main__":
    if os.name != "nt":
        raise SystemExit("Requires the qualified Windows Codex CLI")
    sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix="Olympus-local-") as temp:
        base = Path(temp).resolve()
        (base / "OlympusAgents/codex-work").mkdir(parents=True)
        with patch.dict(os.environ, LOCALAPPDATA=str(base), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull), \
                patch.object(tempfile, "tempdir", str(base)):
            for case in ("proposal", "advice", "forged", "stale", "correction", "team"):
                demo(base, case)
    assert not base.exists()
    print("PASS isolated workspace and profile removed · no account or live inference")
