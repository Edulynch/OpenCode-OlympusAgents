"""Opt-in Windows qualification. Run with an isolated Python host and pywin32."""

import ast
from contextlib import redirect_stdout
from functools import partial
from io import StringIO
import json
import operator
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
if __name__ == "__main__":
    if os.name != "nt" or not __debug__ or not sys.flags.isolated or not sys.dont_write_bytecode:
        raise SystemExit("Requires Windows and Python -I -B")
    sys.path.insert(0, str(ROOT))
    sys.path.insert(1, str(ROOT / "specs/009-shared-olympus-core-for-opencode-and-codex"))

from olympus import cli
from olympus.harnesses.codex import work_client as native, work_trial
from scripts import render_harnesses as renderer
from work_demo_410 import CHECK, EXPECTED, ORIGINAL, REGRESSION, Script


def infer_edit(items, variant):
    """Enumerate a tiny grammar using only the native read_sources result."""
    outputs = [item["output"] for item in items if item.get("type") == "custom_tool_call_output"]
    if len(outputs) != 1:
        raise AssertionError(f"Unexpected read_sources envelope {[item.get('type') for item in items]}")
    value, = outputs
    if isinstance(value, list):
        # The native runner puts its completion banner and its JSON in separate text parts.
        value = "".join(part["text"] for part in value)
    snapshot = json.loads(value.partition("Output:\n")[2] if value.startswith("Script completed") else value)
    source, = snapshot["sources"]
    assert source["access"] == "edit" and "nextOffset" not in source
    fn, = ast.parse(source["text"]).body
    expr = ast.get_source_segment(source["text"], fn.body[0].value)
    names = [arg.arg for arg in fn.args.args]
    cases = json.loads(snapshot["task"].splitlines()[-1])
    order = {"reverse": [(1, 0)], "overfit": [(0, 0)]}.get(variant, [(0, 1)])
    for left, right in order:
        for op, evaluate in (("+", operator.add), ("-", operator.sub), ("*", operator.mul)):
            candidate = f"{names[left]} {op} {names[right]}"
            if candidate != expr and all(evaluate(row[left], row[right]) == row[2] for row in cases):
                return dict(file=source["file"], search=expr, replace=candidate)
    raise AssertionError("No edit fits the public examples.")


class RepairScript(Script):
    """Reuse only the local transport. No template edit, target hash or hidden test input."""

    def reply(self, body):
        items = body["input"]
        context = json.dumps(body)
        assert not any(s in context for s in ("outside-fixture-sentinel", "private-check-sentinel",
                                               "test_private.py", "test_visible.py"))
        calls = [x["recipient"] for x in items if x.get("type") == "agent_message" and x.get("author") == "/root"]
        role = "kovan" if calls else "kael"
        assert not calls or calls[0].endswith("/task_kovan")
        assert body["model"] == "gpt-6-luna" and body["reasoning"]["effort"] == (
            "medium" if role == "kovan" else "low")
        self.requests.append(role)
        n = len(self.requests)
        assert n <= 8

        def tool(name, **args):
            code = "text((await tools.olympus__" + name + "(" + json.dumps(args) + ")).structuredContent)"
            return dict(type="custom_tool_call", id=f"ct_{n}", call_id=f"call_{n}",
                        namespace="functions", name="exec", input=code)

        if self.requests.count(role) == 1:
            return tool("read_sources")
        if role == "kael" and "done-kovan" not in context:
            name, args = "wait_agent", dict(timeout_ms=10000)
            if "kovan" not in self.sent:
                self.sent.add("kovan")
                name = "spawn_agent"
                args = dict(agent_type="kovan", task_name="task_kovan", fork_turns="none",
                            message="Read the selected source and propose one correction using the examples.")
            return dict(type="function_call", id=f"fc_{n}", call_id=f"call_{n}", namespace="collaboration",
                        name=name, arguments=json.dumps(args))
        if role == "kovan" and self.requests.count(role) == 2:
            return tool("propose", edits=[infer_edit(items, self.scenario)])
        return dict(type="message", id=f"msg_{n}", role="assistant",
                    content=[dict(type="output_text", text="done-" + role)])


class FixtureAccount(native.Client):
    def __init__(self, switch):
        super().__init__(None, 0)
        self.switch = switch
        self.observations = 0

    def rpc(self, method, **params):
        if method == "account/read":
            self.observations += 1
            workspace = "other" if self.switch and self.observations >= 3 else "fixture"
            return dict(account=dict(type="chatgpt", email=None, planType="plus"),
                        requiresOpenaiAuth=True, userId="local-user",
                        workspaceRouting=dict(chatgptAccountId=workspace, accountRoutingOverride="NO_CONSTRAINT",
                                              backendOrigin="https://example.invalid"))
        assert method == "account/rateLimits/read"
        return dict(ordinaryUsageAllowed=True, rateLimits=dict(
            primary=dict(usedPercent=3), credits=dict(hasCredits=False, unlimited=False, balance="0")))


def manifest(repo):
    return {p.relative_to(repo): p.read_bytes() for p in repo.rglob("*") if p.is_file()}


REVIEW_CASES = ("derive", "reverse", "sum", "overfit", "unbound", "derive_after", "derive_sealed")
CRASH_CASES = ("before", "after", "sealed", "derive_after", "derive_sealed")


def exercise_files(scenario):
    if scenario not in REVIEW_CASES:
        return {"invoice.py": ORIGINAL, "test_invoice.py": CHECK}
    reference = "sum((a, b))" if scenario == "sum" else "sum(a for _ in range(b))"
    return {
        "charge.py": "def combine(left, right):\n    return left - right\n",
        "test_visible.py": ("from charge import combine\n"
                            f"assert all(combine(a,b) == c for a,b,c in {examples(scenario)})\n"),
        "test_private.py": ("# private-check-sentinel\nfrom charge import combine\n"
                            f"assert all(combine(a,b) == {reference} "
                            "for a in (-7,0,1,6,19) for b in (0,1,2,3,6,11))\n"),
    }


def examples(scenario):
    return [[5, 2, 7], [7, 2, 9]] if scenario == "sum" else [[5, 2, 10], [7, 2, 14]]


def assignment(repo, scenario):
    if scenario in REVIEW_CASES:
        task = "Correct the function using these examples [left, right, result].\n" + json.dumps(examples(scenario))
        return work_trial.Scope.for_review(repo, "repair-1", task, "charge.py",
                                           ("test_visible.py", "test_private.py"), renderer)
    return work_trial.Scope.prepare(
        repo, "invoice-1", "Correct the total and cover zero quantity",
        [("edit", "invoice.py"), ("new", "test_zero.py"), ("context", "test_invoice.py")],
        work_trial._hashes({"invoice.py": EXPECTED.encode(), "test_zero.py": REGRESSION.encode()}),
        ("test_invoice.py", "test_zero.py"), renderer)


def qualify(area, scenario):
    repo = area / "original"
    repo.mkdir()
    for name, text in exercise_files(scenario).items():
        (repo / name).write_bytes(text.encode())
    (repo / ".env").write_text("outside-fixture-sentinel")
    original = manifest(repo)
    scope = assignment(repo, scenario)
    derived = scenario in REVIEW_CASES
    decisions = []

    def approve(assigned, receipt):
        assert assigned == scope and not decisions
        if derived:
            assert scope.expected is None and trial.receipt.worker in trial.session.spawned
            assert trial.receipt.sha256 == work_trial.digest(receipt.patch) and not trial.candidate.exists()
            decisions.append(trial.receipt.sha256)
            return True if scenario == "unbound" else receipt.approval_id
        decisions.append(receipt.sha256)
        return scenario != "deny"

    def witness(phase, reference):
        with (area / "host-receipts").open("a", encoding="ascii") as stream:
            stream.write(reference + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        # Interrupt only the disposable child, after the native server or command has stopped.
        point = scenario.removeprefix("derive_")
        if ((point == "before" and phase == "command" and len(trial.results) == 1)
                or (point == "after" and phase == "command" and trial.results[-1]["operation"] == "edit")
                or (point == "sealed" and phase == "verified")):
            os._exit(79)
        return True

    trial = work_trial.Trial(scope, renderer, FixtureAccount(scenario == "workspace"), approve,
                             time.monotonic() + 120, lambda: False, witness)
    # Both business rules use exactly the same responder and receive no scenario label.
    strategy = scenario if scenario in ("reverse", "overfit") else "fit"
    script = RepairScript(strategy) if derived else Script("proposal")
    output = StringIO()
    files = ["--file", "charge.py"] if derived else [
        "--file", "invoice.py", "--new", "test_zero.py", "--context", "test_invoice.py"]
    args = ["codex", "work", "--target", str(repo), *files, "--task", scope.task, "--budget", "8", "90000", "4000",
            "--json", "--run"]
    with patch.object(native, "execute", partial(native.execute, trial=trial)), \
            patch.object(native, "run", script.run), redirect_stdout(output):
        rc = cli.main(args)
    result = json.loads(output.getvalue())
    assert original == manifest(repo)
    if script.failures:
        raise script.failures[0]
    print("Native responses", len(script.requests), "receipts", result.get("receipts_complete"),
          "commands", trial.results, "error", result.get("error"), flush=True)
    if scenario in ("deny", "workspace", "unbound"):
        assert rc and result["mode"] == "blocked" and "patch" not in result
        assert not trial.results and not trial.candidate.exists()
        assert len(decisions) == (0 if scenario == "workspace" else 1)
        assert ("workspace" if scenario == "workspace" else "refused") in result["error"]
        if scenario == "workspace":
            assert script.requests == ["kael"]
        print("PASS", scenario, "no editor or patch", flush=True)
        return
    assert result["receipts_complete"] and result["usage"]["requests"] == len(script.requests)
    assert all(r["active_processes"] == 0 for r in trial.results)
    exits = [r["exit_code"] for r in trial.results]
    recovered = work_trial.recover(scope, renderer, trial.journal.reference)
    if derived:
        assert [f["file"] for f in result["files"]] == ["charge.py"]
        changed = work_trial.digest((trial.candidate / "charge.py").read_bytes())
        assert trial.outputs == (("charge.py", changed),)
        assert all((trial.candidate / name).read_bytes() == original[Path(name)] for name in scope.checks)
        if scenario == "overfit":
            assert rc and result["mode"] == "blocked" and "patch" not in result
            assert exits == [11, 11, 0, 0, 11] and not result["proposal_receipt"]["exported"]
            assert result["proposal_receipt"]["status"] == recovered["status"] == "CHECK_FAILED"
            assert "patch" not in recovered
            print("PASS public examples fit, independent check failed, no patch exported")
            return
        assert exits == [11, 11, 0, 0, 0]
    else:
        assert exits == [11, 0, 0, 0]
        assert (trial.candidate / "invoice.py").read_bytes() == EXPECTED.encode()
        assert (trial.candidate / "test_zero.py").read_bytes() == REGRESSION.encode()
    assert rc == 0 and result["mode"] == "proposed" and not result["project_modified"]
    assert decisions == [result["sha256"]]
    assert not (trial.candidate / ".env").exists()
    path = Path(result["patch"])
    assert path.is_relative_to(area.parent) and not path.is_relative_to(repo)
    assert recovered["patch"] == path.read_bytes() and recovered["answers"] == result["answers"]
    subprocess.run(["git", "-c", "core.autocrlf=false", "apply", "--check", "--", str(path)],
                   cwd=repo, check=True)
    assert original == manifest(repo)
    print("PASS", scenario, "original untouched, baseline failed, two passed after, Git check", result["sha256"][:12])
    return result["sha256"]


def restart(area):
    # The parent holds the private root, independently of the process that performs the work.
    child = subprocess.run([sys.executable, "-I", "-B", __file__, "--child", str(area)],
                           stdin=subprocess.DEVNULL, timeout=180)
    assert child.returncode == 79, child.returncode
    scope = assignment(area / "original", area.name)
    for name, text in exercise_files(area.name).items():
        assert (scope.target / name).read_bytes() == text.encode()
    assert not (scope.target / "test_zero.py").exists()
    reference = (area / "host-receipts").read_text("ascii").splitlines()[-1]
    original = manifest(area)
    record = work_trial.recover(scope, renderer, reference)
    assert record == work_trial.recover(scope, renderer, reference)
    assert original == manifest(area)
    evidence = record["evidence"]
    assert evidence[0]["role"] == "kovan" and evidence[1]["server_stopped"]
    assert evidence[1]["usage"]["requests"] == len(evidence[1]["receipts"]) == 7
    commands = [row for row in evidence if row["phase"] == "command"]
    assert all(row["active_processes"] == 0 for row in commands)
    expected = {"before": [11], "after": [11, 0], "sealed": [11, 0, 0, 0],
                "derive_after": [11, 11, 0], "derive_sealed": [11, 11, 0, 0, 0]}[area.name]
    assert [row["exit_code"] for row in commands] == expected
    edited = area.name != "before"
    candidate = scope.state / "candidate"
    if area.name in REVIEW_CASES:
        assert evidence[0]["outputs"] == [["charge.py", work_trial.digest((candidate / "charge.py").read_bytes())]]
        assert evidence[0]["approval_id"] and scope.expected is None
    else:
        assert (candidate / "invoice.py").read_bytes() == (EXPECTED if edited else ORIGINAL).encode()
        assert (candidate / "test_zero.py").exists() == edited
    if area.name in ("sealed", "derive_sealed"):
        assert record["status"] == "REVIEW_REQUIRED"
        assert set(record["answers"]) == {"kael", "kovan"}
        assert record["answers"]["kovan"] == "done-kovan"
        assert work_trial.digest(record["patch"]) == record["sha256"]
        subprocess.run(["git", "-c", "core.autocrlf=false", "apply", "--check", "-"],
                       input=record["patch"], cwd=scope.target, check=True)
    else:
        assert record["status"] == "COMPLETION_UNCONFIRMED" and "patch" not in record
    print("PASS restart", area.name, "original commands", expected, record["status"],
          record["sha256"][:12], "no replay", flush=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--child"]:
        area = Path(sys.argv[2]).resolve(strict=True)
        assert area.name in CRASH_CASES and area.parent.name.startswith("Olympus-qualification-")
        assert area.parent == Path(os.environ["LOCALAPPDATA"]) and not list(area.iterdir())
        with patch.object(tempfile, "tempdir", str(area.parent)):
            qualify(area, area.name)
        raise SystemExit("Missing interruption")
    with tempfile.TemporaryDirectory(prefix="Olympus-qualification-") as temp:
        base = Path(temp).resolve()
        (base / "OlympusAgents/codex-work").mkdir(parents=True)
        with patch.dict(os.environ, LOCALAPPDATA=str(base), GIT_CONFIG_COUNT="0", GIT_CONFIG_NOSYSTEM="1",
                        GIT_CONFIG_GLOBAL=os.devnull), patch.object(tempfile, "tempdir", str(base)):
            cases = ("pass", "deny", "workspace", "before", "after", "sealed", *REVIEW_CASES)
            outputs = {}
            for case in sys.argv[1:] or cases:
                assert case in cases
                (base / case).mkdir()
                if case in CRASH_CASES:
                    restart(base / case)
                else:
                    outputs[case] = qualify(base / case, case)
            edits = [outputs[name] for name in ("derive", "reverse", "sum") if name in outputs]
            assert len(set(edits)) == len(edits)
        assert not list(base.rglob("auth.json"))
    assert not base.exists()
    print("PASS removed disposable state and profile, no live provider")
