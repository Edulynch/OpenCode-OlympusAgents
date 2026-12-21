"""Opt-in Windows qualification. Run with an isolated Python host and pywin32."""

from contextlib import redirect_stdout
from functools import partial
from io import StringIO
import json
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


def assignment(repo):
    return work_trial.Scope.prepare(
        repo, "invoice-1", "Correct the total and cover zero quantity",
        [("edit", "invoice.py"), ("new", "test_zero.py"), ("context", "test_invoice.py")],
        work_trial._hashes({"invoice.py": EXPECTED.encode(), "test_zero.py": REGRESSION.encode()}),
        ("test_invoice.py", "test_zero.py"), renderer)


def qualify(area, scenario):
    repo = area / "original"
    repo.mkdir()
    (repo / "invoice.py").write_bytes(ORIGINAL.encode())
    (repo / "test_invoice.py").write_bytes(CHECK.encode())
    (repo / ".env").write_text("outside-fixture-sentinel")
    original = manifest(repo)
    scope = assignment(repo)
    decisions = []

    def approve(assigned, receipt):
        assert assigned == scope and not decisions
        decisions.append(receipt.sha256)
        return scenario != "deny"

    def witness(phase, reference):
        with (area / "host-receipts").open("a", encoding="ascii") as stream:
            stream.write(reference + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        # Interrupt only the disposable child, after the native server or command has stopped.
        if ((scenario == "before" and phase == "command" and len(trial.results) == 1)
                or (scenario == "after" and phase == "command" and trial.results[-1]["operation"] == "edit")
                or (scenario == "sealed" and phase == "verified")):
            os._exit(79)
        return True

    trial = work_trial.Trial(scope, renderer, FixtureAccount(scenario == "workspace"), approve,
                             time.monotonic() + 120, lambda: False, witness)
    script = Script("proposal")
    output = StringIO()
    args = ["codex", "work", "--target", str(repo), "--file", "invoice.py", "--new", "test_zero.py",
            "--context", "test_invoice.py", "--task", scope.task, "--budget", "8", "90000", "4000",
            "--json", "--run"]
    with patch.object(native, "execute", partial(native.execute, trial=trial)), \
            patch.object(native, "run", script.run), redirect_stdout(output):
        rc = cli.main(args)
    result = json.loads(output.getvalue())
    assert original == manifest(repo)
    print("Native responses", len(script.requests), "receipts", result.get("receipts_complete"),
          "commands", trial.results, "error", result.get("error"), flush=True)
    if scenario in ("deny", "workspace"):
        assert rc and result["mode"] == "blocked" and "patch" not in result
        assert not trial.results and not trial.candidate.exists()
        assert len(decisions) == (1 if scenario == "deny" else 0)
        assert ("refused" if scenario == "deny" else "workspace") in result["error"]
        if scenario == "workspace":
            assert script.requests == ["kael"]
        print("PASS", scenario, "no editor or patch", flush=True)
        return
    assert rc == 0 and result["mode"] == "proposed" and not result["project_modified"]
    assert result["receipts_complete"] and result["usage"]["requests"] == len(script.requests)
    assert decisions == [result["sha256"]]
    assert [r["exit_code"] for r in trial.results] == [11, 0, 0, 0]
    assert all(r["active_processes"] == 0 for r in trial.results)
    assert (trial.candidate / "invoice.py").read_bytes() == EXPECTED.encode()
    assert (trial.candidate / "test_zero.py").read_bytes() == REGRESSION.encode()
    assert not (trial.candidate / ".env").exists()
    path = Path(result["patch"])
    assert path.is_relative_to(area.parent) and not path.is_relative_to(repo)
    recovered = work_trial.recover(scope, renderer, trial.journal.reference)
    assert recovered["patch"] == path.read_bytes() and recovered["answers"] == result["answers"]
    subprocess.run(["git", "-c", "core.autocrlf=false", "apply", "--check", "--", str(path)],
                   cwd=repo, check=True)
    assert original == manifest(repo)
    print("PASS original untouched, check failed before, two passed after, Git check", result["sha256"][:12])


CRASH_CASES = ("before", "after", "sealed")


def restart(area):
    # The parent holds the private root, independently of the process that performs the work.
    child = subprocess.run([sys.executable, "-I", "-B", __file__, "--child", str(area)],
                           stdin=subprocess.DEVNULL, timeout=180)
    assert child.returncode == 79, child.returncode
    scope = assignment(area / "original")
    assert (scope.target / "invoice.py").read_bytes() == ORIGINAL.encode()
    assert (scope.target / "test_invoice.py").read_bytes() == CHECK.encode()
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
    expected = {"before": [11], "after": [11, 0], "sealed": [11, 0, 0, 0]}[area.name]
    assert [row["exit_code"] for row in commands] == expected
    edited = area.name != "before"
    candidate = scope.state / "candidate"
    assert (candidate / "invoice.py").read_bytes() == (EXPECTED if edited else ORIGINAL).encode()
    assert (candidate / "test_zero.py").exists() == edited
    if area.name == "sealed":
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
            for case in sys.argv[1:] or ["pass", "deny", "workspace", *CRASH_CASES]:
                assert case in {"pass", "deny", "workspace", *CRASH_CASES}
                (base / case).mkdir()
                if case in CRASH_CASES:
                    restart(base / case)
                else:
                    qualify(base / case, case)
        assert not list(base.rglob("auth.json"))
    assert not base.exists()
    print("PASS removed disposable state and profile, no live provider")
