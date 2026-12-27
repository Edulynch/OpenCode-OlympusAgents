"""Capability evidence from disposable profiles and local protocol fixtures."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.parse import urlsplit

from olympus import cli
from olympus.harnesses.codex import work_client, work_session
from olympus.harnesses.codex.changes import WorkError
from olympus.harnesses.opencode import inventory, native_session, transition


def agent(role):
    return dict(id=role, mode="primary" if role == "kael" else "subagent",
                model=dict(providerID="fixture", id="test", variant="low"),
                permissions=[dict(action="subagent", resource="kovan", effect="allow")])


def config(project):
    return dict(projects={str(project): dict(trust_level="trusted")},
                windows=dict(sandbox="mxc"), default_permissions="scope",
                model_provider="offline", model=work_session.MODEL, model_reasoning_effort="low",
                web_search="disabled", approval_policy="never",
                permissions=dict(scope=dict(filesystem={":minimal": "read", ":workspace_roots": "read",
                                                        "glob_scan_max_depth": None})),
                features=dict(shell_tool=False, apps=False, plugins=False, memories=False,
                              request_permissions_tool=False,
                              multi_agent_v2=dict(enabled=True, disable_direct_message=True),
                              multi_agent_v2_dynamic_tools=True),
                agents=dict(max_depth=1, max_concurrent_threads_per_session=2))


class DiscoveryTests(unittest.TestCase):
    def test_permission_and_registration_must_agree_each_time(self):
        rows = [agent("kael"), agent("kovan")]
        def observe(version="2.6.4"):
            return inventory.assess(rows, version, "kael", "delegate", "kovan")
        self.assertEqual(observe(), "configured_only")
        self.assertEqual(observe("99.0"), "unknown_version")
        child = rows.pop()
        self.assertEqual(observe(), "role_missing")
        self.assertEqual(inventory.assess(rows, "2.6.4", "kael", "discover"), "role_discovered")
        rows.append(child)
        self.assertEqual(observe(), "configured_only")
        rows.append(child)
        self.assertEqual(observe(), "role_ambiguous")
        rows.pop()
        for value, expected in (("deny", "native_deny"), ("ask", "native_consent_required")):
            rows[0]["permissions"][0]["effect"] = value
            self.assertEqual(observe(), expected)

    def test_role_discovery_uses_the_native_roster(self):
        listing = [agent("kael"), agent("kovan")]
        for rows, expected in ((listing, None), (listing[:1], "role_missing"),
                               (listing + [agent("Kovan")], "role_ambiguous"),
                               ([dict(agent("kovan"), model={})], "model_unverified"),
                               ([dict(agent("kovan"), mode=None)], "mode_unverified")):
            items = inventory.read_agents(io.StringIO(json.dumps(rows)))
            self.assertEqual(inventory.discover(items, "kovan")[1], expected)
        for raw in ('{"id":"kael"}', '[{"id":"kael","id":"kovan"}]', '[null]', '[{"id":0}]'):
            with self.assertRaises(ValueError):
                inventory.read_agents(io.StringIO(raw))

    def test_sandbox_changes(self):
        safe = dict(type="readOnly", networkAccess=False)
        work_session.check_sandbox(safe)
        work_session.check_sandbox(dict(safe, futureOptionalField=False))
        for value in (None, {}, dict(type="readOnly"), dict(safe, networkAccess=0),
                      dict(safe, networkAccess=True), dict(safe, type="workspaceWrite"),
                      dict(safe, writableRoots=["other"]), dict(safe, futurePermission=True)):
            with self.subTest(value=value), self.assertRaises(WorkError):
                work_session.check_sandbox(value)

    def test_effective_project_config_is_scoped(self):
        project = Path("fixture")
        client = work_client.Client(None, 0)
        observed = config(project)
        client.rpc = Mock(side_effect=lambda method, **kw: {"status": "ready"}
                          if method == "windowsSandbox/readiness" else {"config": observed})
        client.check_project(project, "offline", specialists=True)
        for field in ("projects", "windows", "model", "features", "default_permissions",
                      "model_provider", "model_reasoning_effort", "agents", "web_search", "permissions"):
            with self.subTest(field=field), patch.dict(observed):
                del observed[field]
                if field == "agents":
                    client.check_project(project, "offline", specialists=False)
                with self.assertRaises(WorkError):
                    client.check_project(project, "offline", specialists=True)
        for changed in (dict(projects={"elsewhere": {"trust_level": "trusted"}}),
                        dict(projects={str(project): dict(trust_level="untrusted")}),
                        dict(agents=dict(max_depth=True, max_concurrent_threads_per_session=2)),
                        dict(agents=dict(observed["agents"], enabled=False)),
                        dict(web_search="live"), dict(approval_policy="on-request"),
                        dict(permissions=dict(scope=dict(observed["permissions"]["scope"], extends="foreign"))),
                        dict(features=dict(observed["features"], request_permissions_tool=True)),
                        dict(features=dict(observed["features"], multi_agent_v2_dynamic_tools=False)),
                        dict(features=dict(observed["features"], multi_agent_v2={})),
                        dict(features=dict(observed["features"], shell_tool=True))):
            with patch.dict(observed, changed), self.assertRaises(WorkError):
                client.check_project(project, "offline", specialists=True)

    def test_version_mismatch_stops_at_handshake(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = work_client.Client(None, 0)
            client.rpc = Mock(return_value=dict(codexHome=tmp, userAgent="olympuswork/99.0 fixture"))
            with self.assertRaisesRegex(WorkError, "Unexpected client"):
                client.initialize(Path(tmp), Path(tmp))
            self.assertEqual(client.rpc.call_count, 1)


    def test_missing_or_weak_mxc_blocks_before_thread_start(self):
        project = Path("fixture")
        for readiness in (None, {}, {"status": "updateRequired"}, {"status": "notConfigured"},
                          {"status": "unknown"}, {"status": True}, {"status": "ready"}):
            with self.subTest(readiness=readiness):
                client = work_client.Client(None, 0)
                data = config(project)
                data["windows"]["sandbox"] = "unelevated"
                client.rpc = Mock(side_effect=[readiness, {"config": data}])
                session = work_session.Session({}, "private-sentinel", {})
                with self.assertRaises(WorkError):
                    session.start(client, project, "offline")
                self.assertFalse(session.turn_requested)
                self.assertNotIn("thread/start", [c.args[0] for c in client.rpc.call_args_list])


class CapabilityReportTests(unittest.TestCase):
    def inspect(self, rows, *args, version="2.6.4"):
        base = ["opencode", "assess", "--client-version", version, *args]
        results = []
        for option in (["--json"], []):
            out = io.StringIO()
            with (patch("sys.stdin", io.StringIO(json.dumps(rows))),
                  patch("subprocess.Popen", side_effect=AssertionError("unexpected process")),
                  patch("socket.socket", side_effect=AssertionError("unexpected network")), redirect_stdout(out)):
                rc = cli.main(base + option)
            results.append((rc, out.getvalue()))
        report = json.loads(results[0][1])
        self.assertEqual(results[0][0], results[1][0])
        self.assertEqual(results[0][0] == 0, report["readiness"] == "READY")
        self.assertFalse(report["dispatch"])
        self.assertIsNone(report["quota"])
        for key in ("role", "effect", "readiness", "reason", "recovery", "scope", "evidence"):
            self.assertIn(report[key], results[1][1])
        for _, text in results:
            self.assertNotIn("private-sentinel", text)
        return report

    def test_inventory_is_not_execution_authority(self):
        kael = dict(agent("kael"), system="private-sentinel")
        both = [kael, agent("kovan")]
        self.assertEqual(self.inspect(both)["readiness"], "READY")
        self.assertEqual(self.inspect(both, version="opencode v2.6.4")["client_version"], "2.6.4")
        self.assertEqual(self.inspect(both, version="9.9.9")["readiness"], "UNVERIFIED")
        self.assertEqual(self.inspect(None)["code"], "invalid_inventory")
        args = ("--effect", "delegate", "--to", "kovan")
        self.assertEqual(self.inspect(both, *args)["readiness"], "LIMITED")
        self.assertEqual(self.inspect([kael], *args)["code"], "role_missing")
        self.assertEqual(self.inspect([kael])["readiness"], "READY")
        self.assertEqual(self.inspect(both, *args)["readiness"], "LIMITED")
        self.assertEqual(self.inspect(both, "--role", "nox", "--effect", "test")["code"],
                         "nox_unqualified")

    def test_native_prompt_cannot_override_core(self):
        atlas = agent("atlas")
        atlas["permissions"] = [dict(action="shell", resource="*", effect="ask")]
        result = self.inspect([atlas], "--role", "atlas", "--effect", "shell")
        self.assertEqual((result["readiness"], result["code"]), ("BLOCKED", "role_denied"))


class NativePrimaryTests(unittest.TestCase):
    def test_atlas_checks_only_related_work_and_unattributed_shells(self):
        state = {
            "session/active": {"ses_other": {}},
            "permission/request": [],
            "shell": [],
            "session/ses_child": {"id": "ses_child", "parentID": "ses_root"},
            "session/ses_nested": {"id": "ses_nested", "parentID": "ses_child"},
            "session/ses_other": {"id": "ses_other"},
        }

        def check():
            return transition.blocker(state.__getitem__, "ses_root")

        self.assertIsNone(check())
        state["session/active"]["ses_nested"] = {}
        self.assertTrue(check())
        state["session/active"].clear()
        state["permission/request"].append({"sessionID": "ses_child"})
        self.assertTrue(check())
        state["permission/request"].clear()
        shell = {"status": "running", "metadata": {}}
        state["shell"].append(shell)
        self.assertTrue(check())
        shell["metadata"]["sessionID"] = "ses_other"
        self.assertIsNone(check())
        shell["metadata"]["sessionID"] = "ses_child"
        self.assertTrue(check())
        shell["status"] = "exited"
        self.assertIsNone(check())

    def test_atlas_rejects_unverifiable_state(self):
        state = {
            "session/active": {"ses_child": {}},
            "permission/request": [],
            "shell": [],
            "session/ses_child": {"id": "ses_child", "parentID": "ses_child"},
        }
        with self.assertRaises(transition.Unverified):
            transition.blocker(state.__getitem__, "ses_root")
        state["session/active"] = []
        with self.assertRaises(transition.Unverified):
            transition.blocker(state.__getitem__, "ses_root")

    def test_guard_rejects_wrong_credentials_and_unavailable_state(self):
        client = {
            "OPENCODE_SERVER_USERNAME": "fixture",
            "OPENCODE_SERVER_PASSWORD": "local",
        }
        backend = {**client, "OPENCODE_SERVER_PASSWORD": "private"}
        with transition.guarded("http://127.0.0.1:1", backend, client) as url:

            def attempt(password):
                connection = HTTPConnection("127.0.0.1", urlsplit(url).port, timeout=3)
                try:
                    connection.request(
                        "POST",
                        "/api/session/ses_root/agent",
                        json.dumps({"agent": "atlas"}),
                        {"Authorization": transition.authorization(password)},
                    )
                    with connection.getresponse() as response:
                        return response.status
                finally:
                    connection.close()

            with patch.object(
                transition, "HTTPConnection", side_effect=OSError
            ) as upstream:
                self.assertEqual(attempt(backend), 401)
                upstream.assert_not_called()
                self.assertEqual(attempt(client), 503)
                self.assertEqual(upstream.call_count, 1)

    def test_guard_validates_all_response_headers_before_sending_status(self):
        client = {"OPENCODE_SERVER_USERNAME": "fixture", "OPENCODE_SERVER_PASSWORD": "local"}
        backend = {**client, "OPENCODE_SERVER_PASSWORD": "private"}
        with (transition.guarded("http://127.0.0.1:1", backend, client) as url,
              patch.object(transition, "HTTPConnection") as connect):
            source = connect.return_value.getresponse.return_value.__enter__.return_value
            source.status = 200

            def relay(fields):
                source.getheaders.return_value = fields
                source.read1.side_effect = [b"data: ready\n\n", b""]
                conn = HTTPConnection("127.0.0.1", urlsplit(url).port, timeout=3)
                try:
                    conn.request("GET", "/api/event", headers={
                        "Authorization": transition.authorization(client),
                    })
                    with conn.getresponse() as result:
                        return result.status, result.headers, result.read()
                finally:
                    conn.close()

            stream = ("Content-Type", "text/event-stream")
            status, headers, body = relay([
                stream, ("X-Sample", "one: two"), ("X-Sample", "two\titems"),
                ("X-Empty", ""), ("X-Latin", "café"), ("Connection", "close"),
                ("Authorization", "private"), ("Content-Length", "13"),
            ])
            self.assertEqual((status, headers["Content-Type"], body),
                             (200, stream[1], b"data: ready\n\n"))
            self.assertEqual(headers.get_all("X-Sample"), ["one: two", "two\titems"])
            self.assertEqual(headers["X-Empty"], "")
            self.assertEqual(headers["X-Latin"], "café")
            for key in ("Connection", "Authorization", "Content-Length"):
                self.assertNotIn(key, headers)

            invalid = [("", "ok"), ("Bad Name", "ok"), ("Bad:Name", "ok"),
                       ("Nómbré", "ok"), ("X-Sample", "outside latin-1 \u2603")]
            for control in ("\r", "\n", "\0", "\x1f", "\x7f"):
                invalid.extend([("X" + control, "ok"), ("X-Sample", "private" + control)])
            for field in invalid:
                with self.subTest(field=field):
                    status, headers, body = relay([stream, ("X-First", "private"), field])
                    self.assertEqual(status, 502)
                    self.assertEqual(headers["Content-Type"], "application/json")
                    self.assertNotIn("X-First", headers)
                    self.assertNotIn(b"private", body)
                    self.assertIn("message", json.loads(body))

    def test_native_check_is_explicit(self):
        with patch.object(native_session, "run", return_value=0) as launch:
            self.assertEqual(cli.main([]), 0)
            launch.assert_called_once_with(False)
            launch.reset_mock()
            self.assertEqual(cli.main(["--check"]), 0)
            launch.assert_called_once_with(True)

    def test_isolated_storage_and_environment(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            env = {key: str(base / key) for key in (
                "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME", "XDG_CONFIG_HOME",
            )}
            env.update(OPENCODE_CONFIG_DIR=str(base / "ordinary"), OPENCODE_DB=str(base / "plain.db"),
                       OPENCODE_PASSWORD="ambient", OPENCODE_SERVER_PASSWORD="inherited")
            with patch.dict(os.environ, env, clear=True), patch.object(
                native_session.global_readonly, "verified_profile", return_value=b"receipt"
            ):
                child = native_session.profile_environment()
                self.assertEqual(dict(os.environ), env)
                for key in ("XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME"):
                    self.assertEqual(Path(child[key]), Path(env[key]) / "olympus")
                self.assertEqual(Path(child["OPENCODE_CONFIG_DIR"]), base / "XDG_CONFIG_HOME/olympus/opencode")
                self.assertNotIn("OPENCODE_PASSWORD", child)
                self.assertNotIn("OPENCODE_SERVER_PASSWORD", child)
                db = Path(child["OPENCODE_DB"])
                self.assertEqual(db, base / "XDG_DATA_HOME/olympus/opencode/opencode.db")
                db.parent.mkdir(parents=True)
                original = base / "plain.db"
                original.write_bytes(b"keep")
                for file in (db, db.with_name("auth.json"), db.with_suffix(".db-wal")):
                    file.hardlink_to(original)
                    with self.assertRaisesRegex(ValueError, "Unsafe Olympus"):
                        native_session.profile_environment()
                    file.unlink()
                self.assertEqual(original.read_bytes(), b"keep")
                for key in ("OPENCODE_CONFIG_DIR", "OPENCODE_DB"):
                    with patch.dict(os.environ, {key: child[key]}), self.assertRaisesRegex(ValueError, "separate"):
                        native_session.profile_environment()
                for key in ("OPENCODE_CONFIG", "OPENCODE_CONFIG_CONTENT"):
                    with patch.dict(os.environ, {key: "conflict"}), self.assertRaises(ValueError):
                        native_session.profile_environment()

    def test_inline_config_preserved(self):
        with patch("subprocess.Popen", side_effect=AssertionError("unexpected process")):
            with self.assertRaisesRegex(ValueError, "inline"):
                with native_session.activate("unused", {"OPENCODE_CONFIG_CONTENT": "{}"}):
                    self.fail("Conflicting configuration started")

    def test_activation_is_bound_to_original_policy_and_transitions(self):
        agents = {"plan": {"instructions": {"selected": "enter", "unselected": "exit"}}, "build": {}}
        for role in ("kael", "atlas"):
            agents[role] = dict(mode="all" if role == "atlas" else "primary",
                                system="# " + role.title() + " fixture",
                                permissions=[dict(action="*", resource="*", effect="deny")])
        rows = json.loads(json.dumps(agents))
        for role in ("build", "plan"):
            rows[role]["permissions"] = [
                dict(action="subagent", resource=child, effect="deny")
                for child in ("kael", "atlas", "kovan", "veyra", "vera", "talos")
            ]
        for role in ("kael", "atlas"):
            row = rows[role]
            row["name"] = role.title()
            row["instructions"] = {"selected": "enter " + row.pop("system"), "unselected": "exit"}
        native_session.verify(agents, rows)
        rows["atlas"]["instructions"]["unselected"] = "other"
        with self.assertRaisesRegex(ValueError, "Plan transitions"):
            native_session.verify(agents, rows)
        rows["atlas"]["instructions"]["unselected"] = "exit"
        rows["build"]["permissions"].append({"action": "subagent"})
        with self.assertRaisesRegex(ValueError, "Invalid Build/Plan permissions"):
            native_session.verify(agents, rows)
        rows["build"]["permissions"][-1] = dict(action="subagent", resource="*", effect="allow")
        with self.assertRaisesRegex(ValueError, "Conflicting Build/Plan permissions"):
            native_session.verify(agents, rows)
        rows["build"]["permissions"] = []
        with self.assertRaisesRegex(ValueError, "permissions"):
            native_session.verify(agents, rows)
        agents["atlas"]["permissions"].append(dict(action="subagent", resource="kovan", effect="allow"))
        with self.assertRaisesRegex(ValueError, "subagent"):
            native_session.prompts(agents)


class DispatchTests(unittest.TestCase):
    """Exercise the real CLI and gates up to a counted, inert turn boundary."""

    def setUp(self):
        lab = tempfile.TemporaryDirectory()
        self.addCleanup(lab.cleanup)
        root = Path(lab.name).resolve()
        self.home = root / "home"
        self.repo = root / "source"
        self.home.mkdir()
        self.repo.mkdir()
        self.source = self.repo / "total.py"
        self.source.write_bytes(b"def total(): return 1\n")

    def run_case(self, change=None, *, late=False, advice=False, reached=False):
        calls = []
        opened = []
        original = self.source.read_bytes()

        def local(session, box, project, renderer):
            settings = work_client.settings(project)
            settings["model_provider"] = '"offline"'
            observed = config(project)
            child = project / ".codex/agents/kovan.toml"
            meta = dict(id="root", sessionId="session", ephemeral=True, cwd=str(project),
                        model=work_session.MODEL, modelProvider="offline",
                        parentThreadId=None, reasoningEffort="low")
            sandbox = dict(type="readOnly", networkAccess=False)
            mcp = []

            def mutate():
                if change == "missing":
                    child.unlink()
                elif change == "modified":
                    child.write_bytes(b'name = "kovan"\n')
                elif change == "duplicate":
                    child.with_name("another.toml").write_bytes(child.read_bytes())
                elif change == "override":
                    (project / "AGENTS.override.md").write_bytes(b"private-sentinel")
                elif change == "config":
                    (project / ".codex/config.toml").write_bytes(b"# marker")
                elif change == "untrusted":
                    settings["projects"] = settings["projects"].replace("trusted", "untrusted")
                elif change == "observed-trust":
                    observed["projects"][str(project)]["trust_level"] = "untrusted"
                elif change == "unexpected-shell":
                    observed["features"]["shell_tool"] = True
                elif change == "extra-root":
                    observed["permissions"]["scope"]["filesystem"][str(self.home)] = "read"
                elif change == "web-search":
                    observed["web_search"] = "live"
                elif change == "no-delegation":
                    observed["features"]["multi_agent_v2"]["enabled"] = False
                elif change == "network":
                    sandbox["networkAccess"] = True
                elif change == "mcp":
                    mcp.append({"name": "fixture"})
                elif change == "source":
                    self.source.write_bytes(b"new selection")
                elif change == "other-root":
                    meta["cwd"] = str(self.home)
                elif change is not None:
                    self.fail(change)

            def rpc(method, **params):
                if method == "turn/start":
                    calls.append(method)
                    raise WorkError("Stopped by the test counter.")
                if method == "thread/start":
                    if late:
                        mutate()
                    return dict(sandbox=sandbox, approvalPolicy="never", model=work_session.MODEL,
                                modelProvider="offline", thread=meta)
                replies = {
                    "windowsSandbox/readiness": {"status": "ready"},
                    "account/read": {"account": None}, "thread/read": {"thread": meta},
                    "hooks/list": {"data": [{"hooks": [], "warnings": [], "errors": []}]},
                    "config/read": {"config": observed}, "mcpServerStatus/list": {"data": mcp},
                }
                return replies[method]

            if not late:
                mutate()
            client = work_client.Client(Mock(), 0)
            client.rpc = rpc
            # This stub stops at turn/start. The separate discovery connection has no process.
            session.budget.discovered = {"pre": "fixture", "post": "fixture"}
            with patch.object(work_client, "connect") as connect:
                connect.return_value.__enter__.return_value = client
                try:
                    work_client.execute(session, box, project, None, self.home, {}, settings, offline=True)
                finally:
                    opened.append(connect.call_count)

        stream = io.StringIO()
        args = ["codex", "work", "--run", "--json", "--target", str(self.repo), "--task", "Check",
                "--context" if advice else "--file", "total.py"]
        with (patch.object(work_client, "profile", return_value=self.home),
              patch.object(work_client, "run", local),
              patch("subprocess.Popen", side_effect=AssertionError("client launch")),
              patch("socket.socket", side_effect=AssertionError("network")), redirect_stdout(stream)):
            self.assertEqual(cli.main(args), 1)
        report = json.loads(stream.getvalue())
        self.assertEqual(calls, ["turn/start"] if reached else [])
        self.assertEqual(report["capability"]["dispatch"], reached)
        self.assertEqual(report["capability"]["readiness"], "READY" if reached else "BLOCKED")
        self.assertEqual(opened, [2 if late or reached else 0])
        self.assertNotIn("patch", report)
        self.assertNotIn("private-sentinel", stream.getvalue())
        if change != "source":
            self.assertEqual(self.source.read_bytes(), original)
        else:
            self.source.write_bytes(original)

    def test_launch_and_last_moment_drift(self):
        self.run_case(reached=True)
        for change in ("missing", "modified", "duplicate", "override", "config", "source"):
            for late in (False, True):
                with self.subTest(change=change, late=late):
                    self.run_case(change, late=late)
        self.run_case("missing", advice=True, reached=True)
        self.run_case(reached=True)

    def test_effective_host_controls(self):
        self.run_case("untrusted")
        for change in ("observed-trust", "other-root", "network", "mcp", "unexpected-shell", "no-delegation",
                       "extra-root", "web-search"):
            with self.subTest(change=change):
                self.run_case(change, late=True)
        self.run_case("no-delegation", late=True, advice=True, reached=True)
