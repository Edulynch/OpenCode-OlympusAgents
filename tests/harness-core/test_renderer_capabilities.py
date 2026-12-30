"""Capability evidence from disposable profiles and local protocol fixtures."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from olympus import cli
from olympus.harnesses.opencode import inventory, native_session, transition


def agent(role):
    return dict(id=role, mode="primary" if role == "kael" else "subagent",
                model=dict(providerID="fixture", id="test", variant="low"),
                permissions=[dict(action="subagent", resource="kovan", effect="allow")])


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
