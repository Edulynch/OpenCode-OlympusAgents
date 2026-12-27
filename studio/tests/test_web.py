"""Exercise the real HTTP boundary with disposable global state."""
import contextlib
from concurrent.futures import ThreadPoolExecutor
import http.client
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from olympus import cli, profiles, studio_assets, studio_bridge, studio_web


class WebTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.settings = self.home / "outside" / "config.json"
        self.enterContext(patch.dict(os.environ, {
            "OLYMPUS_CONFIG_FILE": str(self.settings),
            "OLYMPUS_OPENCODE_CONFIG_DIR": str(self.home / "outside" / "opencode"),
            "OLYMPUS_DISABLE_MODELS_FETCH": "1",
        }))
        (self.home / "assets").mkdir()
        (self.home / "index.html").write_text('<html lang="es">')
        (self.home / "assets/private.txt").write_text("secret")

    def start(self, sandbox=True, codex=None):
        session = studio_web.Sandbox(self.home) if sandbox else None
        self.server = self.enterContext(studio_web.Preview(ROOT, studio_assets.read_dist(self.home), session, codex))
        thread = threading.Thread(target=self.server.serve_forever, args=(0.05,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def request(self, body=None, *, path="/api", status=200, headers=None):
        conn = http.client.HTTPConnection(self.server.host, timeout=8)
        auth = {"Authorization": "Bearer " + self.server.token, "Origin": self.server.origin,
                "Content-Type": "application/json", **(headers or {})}
        try:
            payload = None if body is None else json.dumps(body)
            if headers and payload and status in (400, 403):
                # Invalid headers must be rejected before reading the body.
                # Sending a second packet after an early refusal can reset the
                # Windows socket before the test reads the actual status.
                auth.setdefault("Content-Length", str(len(payload)))
                payload = None
            conn.request("GET" if body is None else "POST", path, payload, auth)
            response = conn.getresponse()
            raw = response.read()
            self.assertEqual(response.status, status, raw[:120])
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            self.assertIsNone(response.getheader("Access-Control-Allow-Origin"))
            return json.loads(raw)["data"] if body is not None and status == 200 else raw
        finally:
            conn.close()

    def test_disconnected_response_is_not_retried_or_redispatched(self):
        self.start()
        state = self.request({"action": "load"})
        save = {"action": "save", "revision": state["revision"], "name": "Review",
                "team": state["templates"]["Pro"]}
        handler = studio_web.Handler
        end_headers = handler.end_headers

        def disconnect_body(request):
            end_headers(request)
            request.wfile.write = Mock(side_effect=BrokenPipeError)

        for body, path in ((None, "/"), ({"action": "load"}, "/api"), (save, "/api")):
            with self.subTest(path=path, action=body and body["action"]):
                # Drop GET and load during headers, save after headers have already gone out.
                failure = disconnect_body if body is save else ConnectionAbortedError
                with (patch.object(handler, "end_headers", autospec=True, side_effect=failure) as headers,
                      patch.object(self.server, "dispatch", wraps=self.server.dispatch) as dispatch,
                      patch.object(self.server, "handle_error") as error):
                    with self.assertRaises((http.client.RemoteDisconnected, http.client.IncompleteRead,
                                            ConnectionResetError)):
                        self.request(body, path=path)
                    self.assertEqual(headers.call_count, 1)
                    self.assertEqual(dispatch.call_count, int(body is not None))
                    error.assert_not_called()
        after = self.request({"action": "load"})
        self.assertEqual(after["saved"], {"Review": save["team"]})
        self.assertEqual(after["current"], state["current"])

    def test_disconnect_during_read_skips_dispatch_but_backend_errors_return_500(self):
        self.start()
        setup = studio_web.Handler.setup

        def disconnect_read(request):
            setup(request)
            request.rfile = Mock(wraps=request.rfile)
            request.rfile.read.side_effect = ConnectionResetError

        with (patch.object(studio_web.Handler, "setup", disconnect_read),
              patch.object(self.server, "dispatch") as dispatch,
              patch.object(self.server, "handle_error") as error):
            with self.assertRaises((http.client.RemoteDisconnected, ConnectionResetError)):
                self.request({"action": "load"})
            dispatch.assert_not_called()
            error.assert_not_called()
        with patch.object(self.server, "dispatch", side_effect=ConnectionError("private")) as dispatch:
            self.assertEqual(self.request({"action": "load"}, status=500), b"")
            dispatch.assert_called_once()
        self.assertTrue(self.request({"action": "load"})["current"])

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

    def test_apply_progress_is_private_nonblocking_and_never_redispatches(self):
        self.start(False)
        ready, release = threading.Event(), threading.Event()
        poll = {"action": "progress", "platform": "opencode", "progress": "tab-one"}

        def hold(source, request):
            studio_web.user_config.settings_progress.get()("publishing")
            ready.set()
            if not release.wait(5):
                raise RuntimeError("progress blocked")
            return {"ok": True}

        output = io.StringIO()
        with ThreadPoolExecutor(1) as pool, patch.object(self.server, "dispatch", side_effect=hold) as run, \
                contextlib.redirect_stderr(output):
            writer = pool.submit(self.request, dict(poll, action="apply", team="private-value"))
            try:
                self.assertTrue(ready.wait(3))
                self.request(poll, headers={"Authorization": "Bearer bad"}, status=403)
                self.assertIsNone(self.request(dict(poll, progress="another-tab")))
                self.assertEqual(self.request(poll), "publishing")
            finally:
                release.set()
            self.assertEqual(writer.result(), {"ok": True})
            self.assertIsNone(self.request(poll))
            run.assert_called_once()
        self.assertRegex(output.getvalue(), r"publishing=\d+ total=\d+")
        self.assertNotIn("private-value", output.getvalue())
        self.assertNotIn("tab-one", output.getvalue())

    def test_slow_catalog_and_update_check_do_not_queue_an_edit_or_shutdown(self):
        self.start(False)
        entered = {key: threading.Event() for key in ("catalog", "check")}
        release = threading.Event()
        calls = []

        def dispatch(source, request):
            action = request["action"]
            calls.append(action)
            if action in entered:
                entered[action].set()
                if not release.wait(5):
                    raise TimeoutError("Read blocked other requests")
            return action

        with ThreadPoolExecutor(2) as pool, patch.object(self.server, "dispatch", side_effect=dispatch):
            queries = {name: pool.submit(self.request, {"action": name}) for name in entered}
            try:
                for event in entered.values():
                    self.assertTrue(event.wait(3))
                self.assertEqual(self.request({"action": "validate"}), "validate")
                self.assertEqual(self.request({"action": "apply"}), "apply")
                self.assertEqual(calls.count("apply"), 1)
                self.assertTrue(self.request({"action": "close"}))
            finally:
                release.set()
            for name, future in queries.items():
                self.assertEqual(future.result(), name)
                self.request({"action": name}, status=410)
                self.assertEqual(calls.count(name), 1)

    def test_failed_apply_clears_progress_even_if_timing_output_is_closed(self):
        self.start(False)
        poll = {"action": "progress", "platform": "opencode", "progress": "mine"}
        with patch.object(self.server, "dispatch", side_effect=ValueError), \
                patch("builtins.print", side_effect=BrokenPipeError):
            self.request(dict(poll, action="apply"), status=422)
        self.assertIsNone(self.request(poll))

    def test_sandbox_edits_are_disposable_and_apply_never_calls_core_writer(self):
        self.start()
        with patch.object(profiles, "apply", side_effect=AssertionError), \
                patch.object(studio_bridge, "_opencode_models", side_effect=AssertionError):
            state = self.request({"action": "load"})
            self.assertFalse(self.request({"action": "catalog"})["live"])
            team = state["templates"]["Pro"]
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
            team = state["templates"]["Pro"]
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
        self.assertEqual(result, b"")

    def codex(self, action="load", status=200, **fields):
        return self.request({"platform": "codex", "action": action, **fields}, status=status)

    def test_project_preview_is_one_use_and_rejects_cross_platform_writes(self):
        self.start()
        before = self.request({"action": "load"})
        target = self.home / "codex-project"
        self.codex("preview", status=422, operation="install")
        self.codex()
        for action in ("save", "apply", "delete"):
            self.codex(action, status=422)
        self.request({"action": "save", "name": "Wrong", "team": before["current"],
                      "revision": before["revision"]}, status=422)
        self.codex("preview", status=422, operation="install", target=str(self.settings.parent))
        plan = self.codex("preview", operation="install")
        self.assertEqual(len(plan["changes"]), 7)
        self.assertEqual(list(target.iterdir()), [])
        self.codex("cancel")
        self.codex("commit", status=422, ticket=plan["ticket"])
        plan = self.codex("preview", operation="install")
        guide = target / "AGENTS.md"
        guide.write_text("preserve")
        self.codex("commit", status=422, ticket=plan["ticket"])
        self.assertEqual(guide.read_text(), "preserve")
        guide.unlink()
        plan = self.codex("preview", operation="install")
        self.codex("commit", ticket=plan["ticket"])
        self.codex("commit", status=422, ticket=plan["ticket"])
        self.assertTrue(self.codex()["installed"])
        self.assertTrue(self.codex()["matches"])
        (self.home / "codex-host.toml").write_text("invalid = true")
        self.assertFalse(self.codex()["compatible"])
        self.codex("preview", status=422, operation="update")
        self.assertEqual(self.request({"action": "load"}), before)
        self.assertFalse(self.settings.parent.exists())

    def test_explicit_project_cli_update_rollback_and_evidence(self):
        from olympus.harnesses.codex import project
        from argparse import Namespace

        target = self.home / "proyecto ñ"
        target.mkdir()
        host = self.home / "host.toml"
        host.write_text('trusted_root=true\ndiscovery=true\nlaunch_dir="."\nproject_doc_max_bytes=32768\n'
                        '[models]\ngpt-6-luna=["low","medium","high"]\n')
        snapshot = self.home / "snapshot.toml"
        snapshot.write_text(f'project="{target.as_posix()}"\ncandidate="demo"\ninherited_mcp=[]\n'
                            '[engram]\nrecipients=["kael"]\nreference="note"\nsummary="private-test"\n',
                            encoding="utf-8")
        old = self.home / "prior"
        shutil.copytree(ROOT / "olympus", old / "olympus")
        (old / "scripts").mkdir()
        shutil.copy(ROOT / "scripts/render_harnesses.py", old / "scripts")
        shutil.copy(ROOT / "install.ps1", old)
        with (old / "olympus/harnesses/codex/primary.md").open("a") as stream:
            stream.write("\nOlder template\n")
        renderer = cli.load_renderer(old)
        args = Namespace(target=target, host=host, action="install")
        project.commit(target, project.plan(args, old, renderer, {}), renderer)
        original = {p: p.read_bytes() for p in target.rglob("*") if p.is_file()}
        self.settings.parent.mkdir()
        self.settings.write_text("unrelated")
        self.start(False, (target, host, old, snapshot, "demo"))
        self.assertIn(b'data-platform="codex"', self.request(path="/"))
        info = self.codex()
        self.assertEqual(info["integrations"]["engram"], "supplied evidence only")
        self.assertNotIn("private-test", str(info))
        plan = self.codex("preview", operation="update")
        self.assertEqual(plan["target"], str(target))
        self.codex("commit", ticket=plan["ticket"])
        self.assertTrue(self.codex()["rollback"])
        self.assertNotEqual((target / "AGENTS.md").read_bytes(), original[target / "AGENTS.md"])
        plan = self.codex("preview", operation="rollback")
        self.codex("commit", ticket=plan["ticket"])
        self.assertEqual(original, {p: p.read_bytes() for p in target.rglob("*") if p.is_file()})
        self.assertEqual(self.settings.read_text(), "unrelated")

    def test_opencode_root_cannot_be_used_as_a_codex_target(self):
        target = self.settings.parent / "opencode"
        target.mkdir(parents=True)
        self.start(False, (target, self.home / "host.toml", None, None, None))
        self.codex(status=422)
        self.assertEqual(list(target.iterdir()), [])

    def test_live_without_binding_and_sandbox_with_real_paths_fail_closed(self):
        self.start(False)
        self.assertIsNone(self.codex()["target"])
        self.codex("preview", status=422, operation="install")
        with patch.object(studio_web, "launch") as launch:
            self.assertNotEqual(cli.main(["profiles", "--sandbox", "--codex-target", str(self.home),
                                          "--codex-host", "host.toml"]), 0)
            launch.assert_not_called()

    def test_preset_cli_handles_missing_and_incompatible_catalog_entries_offline(self):
        astra = "openai/gpt-6.3-astra"
        catalog = {"models": {}}
        with patch.object(profiles.models_catalog, "select_catalog", return_value=(None, catalog)):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                self.assertEqual(cli.main(["profiles", "premium", "--dry-run", "--json"]), 0)
            self.assertEqual(json.loads(out.getvalue())["data"]["unverified_models"], [astra])
            self.assertEqual(err.getvalue().count(astra), 1)
            catalog["models"][astra] = {"tool_call": True, "reasoning": True, "efforts": ["low"]}
            for mode in ("--dry-run", "--execute"):
                with self.subTest(mode=mode), contextlib.redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(cli.main(["profiles", "premium", mode, "--json"]), 1)
                    self.assertEqual(json.loads(output.getvalue())["result"], "failed")
        self.assertFalse(self.settings.parent.exists())

    def test_preset_cli_rejects_ambiguous_or_unknown_actions_before_side_effects(self):
        with (patch.object(studio_web, "launch") as launch, patch.object(profiles, "apply") as apply,
              contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())):
            for args in (["--execute"], ["list", "--execute"], ["list", "--dry-run"],
                         ["lite", "--execute", "--sandbox"], ["pro", "--web"], ["plus", "--no-browser"],
                         ["premium", "--execute", "--dry-run"], ["plus", "--codex-host", "host.toml"],
                         ["personal", "--execute"], ["plus", "--saved", "Work"], ["--saved", "Work", "--web"], ["pro", "lite", "--execute"]):
                with self.subTest(args=args):
                    self.assertEqual(cli.main(["profiles", *args]), 2)
            launch.assert_not_called()
            apply.assert_not_called()
        self.assertFalse(self.settings.parent.exists())

    def test_profiles_without_a_preset_launches_web(self):
        for flags in ([], ["--web"], ["--sandbox"], ["--no-browser"], ["--web", "--sandbox", "--no-browser"]):
            with self.subTest(flags=flags), patch.object(studio_web, "launch", return_value=0) as launch:
                self.assertEqual(cli.main(["profiles", *flags]), 0)
                launch.assert_called_once_with(ROOT, sandbox="--sandbox" in flags, browser="--no-browser" not in flags)
