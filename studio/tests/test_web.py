"""Exercise the real HTTP boundary with disposable global state."""
import http.client
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from olympus import cli, profiles, studio_bridge, studio_web


class WebTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.settings = self.home / "outside" / "config.json"
        self.enterContext(patch.dict(os.environ, {
            "OLYMPUS_CONFIG_FILE": str(self.settings),
            "OPENCODE_CONFIG_DIR": str(self.home / "outside" / "opencode"),
            "OLYMPUS_DISABLE_MODELS_FETCH": "1",
        }))
        (self.home / "assets").mkdir()
        (self.home / "index.html").write_text('<html lang="es">')
        (self.home / "assets/private.txt").write_text("secret")

    def start(self, sandbox=True):
        session = studio_web.Sandbox(self.home) if sandbox else None
        self.server = self.enterContext(studio_web.Preview(ROOT, self.home, session))
        thread = threading.Thread(target=self.server.serve_forever, args=(0.05,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def request(self, body=None, *, path="/api", status=200, headers=None):
        conn = http.client.HTTPConnection(self.server.host, timeout=8)
        auth = {"Authorization": "Bearer " + self.server.token, "Origin": self.server.origin,
                "Content-Type": "application/json", **(headers or {})}
        try:
            conn.request("GET" if body is None else "POST", path,
                         None if body is None else json.dumps(body), auth)
            response = conn.getresponse()
            raw = response.read()
            self.assertEqual(response.status, status, raw[:120])
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            self.assertIsNone(response.getheader("Access-Control-Allow-Origin"))
            return json.loads(raw)["data"] if body is not None and status == 200 else raw
        finally:
            conn.close()

    def test_origin_host_session_and_allowlist(self):
        self.start()
        self.assertIn(b'data-preview="sandbox"', self.request(path="/"))
        self.assertNotIn(self.server.token.encode(), self.request(path="/"))
        for path in ("/assets/private.txt", "/../config.json", "/api", "/?query"):
            self.request(path=path, status=404)
        for headers in ({"Origin": "null"}, {"Origin": "https://other.invalid"},
                        {"Host": "example.com"}, {"Authorization": ""}, {"Authorization": "Bearer old"}):
            self.request({"action": "load"}, headers=headers, status=403)
        self.request({"action": "load"}, headers={"Content-Type": "text/plain"}, status=400)
        self.request({"action": "load"}, headers={"Content-Length": "262145"}, status=400)
        for action in ("update", "shell", "open", "install"):
            self.request({"action": action}, status=400)
        self.request({"action": "close"})
        self.request({"action": "load"}, status=410)

    def test_sandbox_edits_are_disposable_and_apply_never_calls_core_writer(self):
        self.start()
        with patch.object(profiles, "apply", side_effect=AssertionError), \
                patch.object(studio_bridge, "run", side_effect=AssertionError):
            state = self.request({"action": "load"})
            self.assertFalse(self.request({"action": "catalog"})["live"])
            team = state["templates"]["Balanced"]
            change = {"action": "save", "name": "Review", "team": team, "revision": state["revision"]}
            saved = self.request(change)
            self.request(change, status=422)
            self.assertIn("Review", saved["saved"])
            applied = self.request({"action": "apply", "previous": state["current"],
                                    "team": team, "revision": saved["revision"]})
            self.assertEqual(applied["current"], team)
            self.assertFalse(self.settings.parent.exists())

    def test_global_storage_and_real_boundary_with_disposable_settings(self):
        self.start(False)
        with patch.object(studio_bridge, "version", return_value="v0.18.4"):
            state = self.request({"action": "load"})
            team = state["templates"]["Balanced"]
            saved = self.request({"action": "save", "name": "Test", "team": team, "revision": state["revision"]})
            self.assertEqual(profiles.Library(ROOT).saved, {"Test": team})
            with patch.object(profiles, "apply") as apply:
                self.request({"action": "apply", "team": team, "previous": state["current"],
                              "revision": saved["revision"]})
                apply.assert_called_once_with(ROOT, team, state["current"])
            self.request({"action": "delete", "name": "Test", "revision": saved["revision"]})
            self.assertEqual(profiles.Library(ROOT).saved, {})
            self.request({"action": "update"}, status=400)

    def test_sandbox_ignores_global_settings_and_error_messages_are_private(self):
        self.start()
        self.settings.parent.mkdir()
        self.settings.with_name("profiles.json").write_text("corrupt")
        self.assertEqual(self.request({"action": "load"})["saved"], {})
        self.assertEqual(os.environ["OLYMPUS_CONFIG_FILE"], str(self.settings))
        with patch.object(profiles, "validate", side_effect=ValueError("private-location")):
            result = self.request({"action": "validate", "team": {}}, status=422)
        self.assertNotIn(b"private-location", result)

    def test_profiles_always_launches_web(self):
        for flags in ([], ["--web"], ["--sandbox"], ["--no-browser"], ["--web", "--sandbox", "--no-browser"]):
            with self.subTest(flags=flags), patch.object(studio_web, "launch", return_value=0) as launch:
                self.assertEqual(cli.main(["profiles", *flags]), 0)
                launch.assert_called_once_with(ROOT, sandbox="--sandbox" in flags, browser="--no-browser" not in flags)
