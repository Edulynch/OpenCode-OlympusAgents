"""Windows qualification with a pinned Codex CLI, loopback scripts and fixture executor."""

from contextlib import chdir, redirect_stdout
from io import BytesIO, StringIO, TextIOWrapper
import json
import os
from pathlib import Path
import platform
import sys
import tempfile
from unittest.mock import patch
from uuid import uuid4


if __name__ != "__main__" or not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode):
    raise SystemExit("Run with Python 3.11+ -I -B and the trusted EvoSpec checkout path.")
ROOT = Path(__file__).resolve().parents[2]
EVO = Path(sys.argv[1]).resolve(strict=True)
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent), str(EVO)]

from evospec.agent_protocol import execute
from evospec.cli import main
from olympus import cli
from olympus.harnesses.codex import direct, work_client
from olympus.harnesses.codex.work_session import Session
import work_demo_410 as demo


def files(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def ev(*args, error=None):
    output = StringIO()
    code = main(args, output)
    assert code == (2 if error else 0), (args[:2], code)
    if args[0] == "direct":
        body = json.loads(output.getvalue())
        if error:
            assert body["error"]["code"] == error
        else:
            return body["continuity"]


class Fixture:
    """Test-only authorization and session identities. No native identity claim."""

    actor, parent = "kovan", "kael"
    python, package = Path(sys.executable).resolve(), EVO / "evospec"

    def __init__(self, repo):
        self.root = repo
        self.session = str(uuid4())
        self.permission = "allow"

    def authorize(self, request):
        assert request.root == self.root and request.argv[:2] == ("evospec", "direct")
        if self.permission != "allow":
            return None

        def invoke():
            with chdir(self.root), patch.dict(os.environ, CODEX_THREAD_ID=self.session), \
                    patch.object(sys, "stdin", TextIOWrapper(BytesIO(request.stdin))):
                output = StringIO()
                code = main(request.argv[1:], output)
                result = json.loads(output.getvalue())
                if code:
                    assert code == 2
                    return result["error"]["code"]
                return result["continuity"]
        return invoke

    def send(self, tool, op, revision=None, **data):
        return direct.dispatch(self.root, cli.load_renderer(ROOT), self, tool, op, revision=revision, data=data)

    def blocked(self):
        before = files(self.root)
        try:
            self.send("write", "plan", 1, feature_id="fixture", plan="Blocked")
        except direct.Unavailable:
            assert files(self.root) == before
            return
        raise AssertionError("expected refusal")


def begin(host):
    other = Fixture(host.root)
    spec = dict(title="Invoice", outcome="Calculate total",
                criteria=[dict(description="Zero regression", check_kind="artifact-present",
                               check_target="test_zero.py")],
                tasks=[dict(title="Fix calculation", criteria=[0])])
    with chdir(host.root):
        ev("integrate", "codex", "--direct")
        ev("integrate", "opencode")
        with patch.dict(os.environ, CODEX_THREAD_ID=host.session):
            first = ev("direct", "write", "specify", "--revision", "0", "--data", json.dumps(spec))["feature"]
        with patch.dict(os.environ, CODEX_THREAD_ID=other.session):
            second = ev("direct", "write", "specify", "--revision", "1", "--data",
                        json.dumps(dict(spec, title="Other")))["feature"]
    fid = first["id"]
    other.send("write", "use", 2, feature_id=fid)
    host.send("write", "use", 3, feature_id=second["id"])
    before = files(host.root)
    assert other.send("write", "plan", 3, feature_id=fid, plan="Obsolete") == "STALE_REVISION"
    assert files(host.root) == before
    view = other.send("read", "status")
    assert (view["revision"], view["feature"]["id"]) == (4, fid)
    assert host.send("read", "status")["feature"]["id"] == second["id"]
    for state in ("deny", "cancelled"):
        other.permission = state
        other.blocked()
    other.permission = "allow"
    with chdir(host.root), patch.dict(os.environ, CODEX_THREAD_ID=other.session):
        ev("direct", "confirm", "clarify", "--ordinary", "--revision", "4", "--data",
           json.dumps(dict(feature_id=fid, question="Approve?", decision="Yes")), error="CONFIRMATION_REQUIRED")
    assert files(host.root) == before
    assert other.send("write", "plan", 4, feature_id=fid, plan="Multiply and cover zero.")["revision"] == 5
    start = other.send("write", "implement", 5, feature_id=fid, phase="start", mode="ALL", close_feature=False)
    ids = dict(feature_id=fid, mandate_id=start["feature"]["mandate"]["id"], task_id=first["tasks"][0]["id"])
    assert other.send("write", "implement", 6, **ids, phase="begin")["revision"] == 7
    return other, ids, first["criteria"][0]["id"]


def finish(host, ids, criterion):
    assert host.send("write", "implement", 7, **ids, phase="report", result="SUCCEEDED",
                     report="Two fixture checks passed after applying the reviewed patch.")["revision"] == 8
    assert host.send("read", "verify_preflight", 8, **ids, criterion_id=criterion)["check_kind"] == "artifact-present"
    assert host.send("write", "verify", 8, **ids, criterion_id=criterion)["revision"] == 9

    def opencode(op, rev, data):
        request = dict(action="continuity", operation=op, session_id="opencode-fixture",
                       expected_revision=rev, data=data)
        return json.loads(execute(host.root, json.dumps(request)))["continuity"]

    selected = opencode("use", 9, {"feature_id": ids["feature_id"]})
    status = opencode("status", selected["revision"], {})
    current = host.send("read", "status")
    assert status["selected_feature_id"] == ids["feature_id"] == current["feature"]["id"]
    assert status["revision"] == current["revision"]
    assert current["feature"]["progress"]["criteria_verified"] == 1
    print("PASS handoff", current["revision"], "STALE_REVISION deny cancelled CONFIRMATION_REQUIRED")
    ledger = host.root / ".evospec/continuity.json"
    before = ledger.read_bytes()
    with chdir(host.root):
        for adapter in ("codex", "opencode"):
            ev("integrate", adapter, "--remove")
    assert ledger.read_bytes() == before
    host.blocked()


def discover(base, repo, enabled):
    """Use the pinned native client only for local skill discovery. No model turn."""
    lab = base / ("direct-discovery" if enabled else "kael-discovery")
    home = lab / "client"
    home.mkdir(parents=True)
    env = work_client.environment(home, lab)
    env.update(HTTPS_PROXY="http://127.0.0.1:1", HTTP_PROXY="http://127.0.0.1:1",
               ALL_PROXY="http://127.0.0.1:1", NO_PROXY="127.0.0.1,localhost")
    settings = work_client.settings(repo)
    settings["cli_auth_credentials_store"] = '"ephemeral"'
    with work_client.connect(work_client.binary(), home, repo, env, settings) as client:
        assert client.rpc("account/read", refreshToken=False)["account"] is None
        skills = client.rpc("skills/list", cwds=[str(repo)], forceReload=True)["data"][0]["skills"]
        found = sorted(s["name"] for s in skills if s["enabled"] and s["scope"] == "repo"
                       and s["name"] in ("kael", "evospec"))
        assert found == (["evospec", "kael"] if enabled else ["kael"]), found
        print("PASS Codex skills", found)


def exercise(base, enabled, budget=None):
    repo = base / ("with-direct" if enabled else "without-direct")
    repo.mkdir()
    for name, content in (("invoice.py", demo.ORIGINAL), ("test_invoice.py", demo.CHECK),
                          ("AGENTS.md", "outside-fixture-sentinel"), (".env", "outside-fixture-sentinel")):
        (repo / name).write_bytes(content.encode())
    initial = files(repo)
    host = Fixture(repo)
    host.blocked()
    (repo / ".git").mkdir()

    def profile(action, *options):
        stream = StringIO()
        with chdir(repo), redirect_stdout(stream):
            assert cli.main(["codex", action, "--json", *options]) == 0, stream.getvalue()
        return json.loads(stream.getvalue())

    profile("install", "--kael-skill")
    assert files(repo) == initial
    profile("install", "--kael-skill", "--execute")
    assert profile("doctor")["evospec_direct"]["handoff"] == "unavailable"
    if enabled:
        pending = begin(host)
    state = profile("doctor")
    assert state["evospec_direct"]["handoff"] == ("native_thread" if enabled else "unavailable")
    discover(base, repo, enabled)
    if enabled:
        with chdir(repo), patch.dict(os.environ, CODEX_THREAD_ID=pending[0].session):
            view = ev("direct", "read", "status", "--ordinary")
            assert view["revision"] == 7 and view["feature"]["id"] == pending[1]["feature_id"]
    assert state["evospec_direct"]["installation"] == ("files_match" if enabled else "absent")
    assert state["integration_tools"] == [] and state["evospec_direct"]["kovan_configured_shell"] == "disabled"
    scenarios = ("proposal",) if budget else ("advice", "review" if enabled else "proposal")
    for scenario in scenarios:
        calls = []
        collaboration = set()
        dispatch = Session.dispatch
        item = Session.item

        def observed_item(session, tid, value, completed):
            if completed and value["type"] == "collabAgentToolCall":
                collaboration.add(value["tool"])
            return item(session, tid, value, completed)

        def observed(session, event):
            data = event["params"]
            result = dispatch(session, event)
            calls.append((session.roles[data["threadId"]], data["tool"]))
            return result

        with patch.object(Session, "dispatch", observed), patch.object(Session, "item", observed_item):
            demo.exercise(base, repo, scenario, budget)
        assert ("kael", "read_sources") in calls
        if scenario == "advice":
            assert not collaboration and set(calls) == {("kael", "read_sources")}
        else:
            assert calls.count(("kovan", "propose")) == 1
            assert (("vera", "read_sources") in calls) == (enabled and not budget)
        print("TOOLS", scenario, calls, sorted(collaboration))
    if enabled:
        finish(*pending)
        assert profile("doctor")["evospec_direct"]["handoff"] == "unavailable"
    profile("uninstall", "--execute")
    expected = dict(initial, **{"invoice.py": demo.EXPECTED.encode(), "test_zero.py": demo.REGRESSION.encode()})
    remaining = files(repo)
    if enabled:
        assert all(name.startswith(("specs/", ".evospec/")) for name in remaining.keys() - expected.keys())
        assert json.loads(remaining[".evospec/integrations.json"]) == {"providers": [], "schema": 1}
        remaining = {name: content for name, content in remaining.items() if name in expected}
    assert remaining == expected
    print("PASS", repo.name, "invoice.py + test_zero.py, local guide and sentinel unchanged")


def qualify():
    assert os.name == "nt" and work_client.binary()
    print("Codex CLI", work_client.VERSION, platform.system(), platform.release(), platform.machine())
    with tempfile.TemporaryDirectory(prefix="cli427-") as tmp:
        base = Path(tmp).resolve()
        env = {k: v for k, v in os.environ.items() if k.upper() in {
            "SYSTEMROOT", "WINDIR", "PATH", "PATHEXT", "SYSTEMDRIVE", "COMSPEC", "NUMBER_OF_PROCESSORS",
            "PROCESSOR_ARCHITECTURE", "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMDATA"}}
        for key in ("HOME", "USERPROFILE", "LOCALAPPDATA", "APPDATA", "CODEX_HOME", "XDG_CONFIG_HOME",
                    "XDG_CACHE_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "TEMP"):
            (base / key).mkdir()
            env[key] = str(base / key)
        env.update(TMP=env["TEMP"], GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        work = base / "LOCALAPPDATA/OlympusAgents/codex-work"
        work.mkdir(parents=True)
        with patch.dict(os.environ, env, clear=True), patch.object(tempfile, "tempdir", env["TEMP"]), \
                patch("evospec.direct_confirmation.confirm", side_effect=AssertionError("unexpected UI")):
            settings = base / "CODEX_HOME/config.toml"
            settings.write_bytes(b'# outside-fixture-sentinel')
            config = base / "XDG_CONFIG_HOME/opencode/opencode.json"
            config.parent.mkdir()
            config.write_bytes(b'{}')
            baseline = {name: files(base / name) for name in ("HOME", "CODEX_HOME", "XDG_CONFIG_HOME", "APPDATA")}
            limited = sys.argv[2:] == ["--budget"]
            if limited:
                for i, limits in enumerate(((3, 90000, 4000), (8, 99, 4000), (8, 90000, 10))):
                    demo.demo(base, f"limit{i}", limits)
            for enabled in ((True,) if limited else (False, True)):
                exercise(base, enabled, (8, 90000, 4000) if limited else None)
                assert not list(base.rglob("auth.json"))
                assert all(files(base / name) == original for name, original in baseline.items())
                profile = files(base / "USERPROFILE")
                if enabled:
                    assert set(profile) == {".evospec-integrations/projects.json", ".evospec-integrations/projects.lock"}
                    assert json.loads(profile[".evospec-integrations/projects.json"]) == {"projects": {}, "schema": 1}
                else:
                    assert not profile
    assert not base.exists()
    print("PASS isolated homes and temporary outputs removed")


qualify()
