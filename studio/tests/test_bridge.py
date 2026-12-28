"""Offline profile library and web operation checks."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from olympus import profiles, studio_bridge as bridge, user_config


class StudioOperations(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.enterContext(patch.dict(os.environ, {
            "OLYMPUS_CONFIG_FILE": str(self.folder / "config.json"),
            "OLYMPUS_OPENCODE_CONFIG_DIR": str(self.folder / "opencode"),
            "OLYMPUS_DISABLE_MODELS_FETCH": "1",
        }))
        self.enterContext(patch.object(bridge, "version", return_value="v0.18.4"))

    def call(self, action, **params):
        return bridge.dispatch(ROOT, dict(action=action, **params))

    def test_renderer_is_scoped_and_rechecks_script_and_registry_bytes(self):
        # Match Studio's canonical source even with Windows 8.3 TEMP aliases.
        source = self.folder.resolve(strict=True)
        script = source / "scripts/render_harnesses.py"
        script.parent.mkdir()
        script.write_bytes((ROOT / "scripts/render_harnesses.py").read_bytes())
        registry = source / "models.toml"
        registry.write_bytes(b"value = 1")
        with bridge.cli.renderer_scope():
            renderer = bridge.cli.load_renderer(source)
            self.assertIs(renderer, bridge.cli.load_renderer(source))
            renderer.read_toml(registry, registry=True)["value"] = 7
            self.assertEqual(renderer.read_toml(registry, registry=True)["value"], 1)
            registry.write_bytes(b"value = 2")
            self.assertEqual(renderer.read_toml(registry, registry=True)["value"], 2)
            script.write_bytes(script.read_bytes() + b"\n")
            with self.assertRaises(bridge.cli.CLIError):
                bridge.cli.load_renderer(source)
        with bridge.cli.renderer_scope():
            self.assertIsNot(renderer, bridge.cli.load_renderer(source))

    def test_resolved_renderer_stays_inside_aliased_source(self):
        team = self.call("load")["current"]
        alias = ROOT / "studio" / ".."
        self.assertEqual(bridge.dispatch(alias, {"action": "validate", "team": team}), [])

    def test_renderer_outside_source_is_still_rejected(self):
        scripts = self.folder / "scripts"
        scripts.mkdir()
        try:
            (scripts / "render_harnesses.py").symlink_to(ROOT / "scripts" / "render_harnesses.py")
        except OSError as error:
            if getattr(error, "winerror", None) == 1314:
                self.skipTest("Creating symlinks requires Windows privileges")
            raise
        with self.assertRaisesRegex(bridge.cli.CLIError, "Renderer escapes trusted source"):
            bridge.dispatch(self.folder, {"action": "validate", "team": self.call("load")["current"]})

    def test_profiles_are_separate_protected_and_concurrency_checked(self):
        first = self.call("load")
        self.assertFalse(list(self.folder.iterdir()))
        lib = profiles.Library(ROOT)
        team = first["current"]
        saved = self.call("save", revision=first["revision"], team=team, name="Revisión")
        with self.assertRaises(OSError):
            lib.save("Stale", team)
        with self.assertRaises(ValueError):
            self.call("delete", revision=first["revision"], name="Revisión")
        for name in (" revisión ", "revisión", "lite", "PLUS", "Pro",
                     "premium", "ultra", "__proto__", "x\ny"):
            with self.assertRaises(ValueError):
                self.call("save", revision=saved["revision"], team=team, name=name)
        renamed = self.call("save", revision=saved["revision"], name="Trabajo", team=team, replace="Revisión")
        self.assertEqual({"Trabajo": team}, renamed["saved"])
        self.assertEqual({}, self.call("delete", revision=renamed["revision"], name="Trabajo")["saved"])
        self.assertFalse(user_config.config_path().exists())

    def test_existing_personal_names_survive_new_presets(self):
        team = self.call("load")["current"]
        path = self.folder / "profiles.json"
        saved = dict.fromkeys(("lite", "Lite (Olympus 1)", "PLUS", "Pro", "Premium", "Ultra"), team)
        path.write_text(json.dumps({"schema_version": 1, "profiles": saved}))
        before = path.read_bytes()
        data = self.call("load")
        self.assertEqual(data["saved"], saved)
        originals = profiles.templates(ROOT)
        for name in ("Lite", "Plus", "Pro", "Premium", "Ultra"):
            label = f"{name} (Olympus {2 if name == 'Lite' else 1})"
            self.assertNotIn(name, data["templates"])
            self.assertEqual(data["templates"][label], originals[name])
        self.assertEqual(before, path.read_bytes())
        renamed = self.call("save", revision=data["revision"], name="Personal", replace="Premium", team=team)
        self.assertIn("Premium", renamed["templates"])
        saved["Personal"] = saved.pop("Premium")
        self.assertEqual(saved, renamed["saved"])

    def test_cli_preset_and_studio_share_assignments_without_overwriting_saved_names(self):
        data = self.call("load")
        path = self.folder / "profiles.json"
        path.write_text(json.dumps({"schema_version": 1, "profiles": {"Pro": data["current"]}}))
        before = path.read_bytes()
        with patch.object(bridge.models_catalog, "_download") as download, patch.object(bridge, "_opencode_models") as run:
            self.assertEqual(bridge.cli.main(["profiles", "pro", "--execute"]), 0)
            active = self.call("load")
            self.assertEqual(active["current"], active["templates"]["Pro (Olympus 1)"])
            self.assertEqual(active["saved"]["Pro"], data["current"])
            self.assertEqual(bridge.cli.main(["profiles", "--saved", "Pro", "--execute"]), 0)
            self.assertEqual(self.call("load")["current"], data["current"])
            self.assertEqual(path.read_bytes(), before)
            download.assert_not_called()
            run.assert_not_called()

    def test_personal_cli_restore_survives_reload_and_ignores_noops(self):
        data = self.call("load")
        team = {**data["current"], "kael": {"model": "openai/gpt-6.3-astra", "effort": "medium"}}
        library = profiles.Library(ROOT)
        library.save("Mi equipo", team)
        with self.assertRaises(bridge.cli.CLIError):
            bridge.cli._profile_result(ROOT, "restore", False)
        preview = bridge.cli._profile_result(ROOT, None, False, "MI EQUIPO")
        self.assertEqual(preview["assignments"], team)
        self.assertFalse(user_config.config_path().exists())
        self.assertEqual(bridge.cli.main(["profiles", "--saved", "Mi equipo", "--execute"]), 0)
        listing = bridge.cli._profile_result(ROOT, "list", False)
        self.assertTrue(listing["active_saved"])
        self.assertEqual(listing["active"], "Mi equipo")
        self.assertEqual(listing["saved"], ["Mi equipo"])
        before = user_config.config_path().read_bytes()
        self.assertEqual(bridge.cli.main(["profiles", "--saved", "Mi equipo", "--execute"]), 0)
        self.assertEqual(bridge.cli.main(["profiles", "restore"]), 0)
        self.assertEqual(user_config.config_path().read_bytes(), before)
        self.assertEqual(self.call("load")["previous"], data["current"])
        self.assertEqual(bridge.cli.main(["profiles", "restore", "--execute"]), 0)
        restored = self.call("load")
        self.assertEqual(restored["current"], data["current"])
        self.assertEqual(restored["previous"], team)
        library.delete("Mi equipo")
        self.assertEqual(self.call("load")["previous"], team)
        with self.assertRaises(bridge.cli.CLIError):
            bridge.cli._profile_result(ROOT, None, True, "Mi equipo")

    def test_invalid_pairs_stale_preview_and_malformed_storage_fail_closed(self):
        data = self.call("load")
        bad = {**data["current"], "kael": {"model": "openai/gpt-6-luna", "effort": "persistent"}}
        with self.assertRaises(ValueError):
            self.call("validate", team=bad)
        with self.assertRaises(ValueError):
            self.call("apply", team=data["templates"]["Pro"], previous={}, revision=data["revision"])
        self.assertFalse(user_config.config_path().exists())
        path = profiles.Library(ROOT).path
        path.write_bytes(b'{"schema_version":1,"profiles":{},"profiles":{}}')
        with self.assertRaises(ValueError):
            self.call("load")
        self.assertEqual(path.read_bytes(), b'{"schema_version":1,"profiles":{},"profiles":{}}')

    def test_version_check_never_installs_updates(self):
        with patch.object(bridge.cli, "latest_release", return_value=None):
            self.assertEqual(self.call("check")["status"], "offline")
        with patch.object(bridge.cli, "latest_release", return_value={"tag_name": "v0.18.6"}), \
                patch.object(bridge, "_opencode_models") as run:
            self.assertEqual(self.call("check")["status"], "available")
            with self.assertRaises(ValueError):
                self.call("update", installed="v0.18.4", latest="v0.18.6")
            run.assert_not_called()

    def test_opencode_catalog_filters_disabled_models(self):
        rows = [{"enabled": False}, {"enabled": True, "providerID": "openai", "id": "gpt-6.3-astra",
                                     "variants": [{"id": "persistent"}]}]
        with patch.object(bridge, "_opencode_models", return_value=rows):
            self.assertEqual(self.call("catalog")["models"], {"openai/gpt-6.3-astra": ["persistent"]})

    def test_local_catalog_works_before_discovery_and_on_unavailable_opencode(self):
        with patch.object(bridge, "_opencode_models") as query:
            initial = self.call("load")["catalog"]
            query.assert_not_called()
            self.assertFalse(initial["live"])
            self.assertIn("openai/gpt-6.3-astra", initial["models"])
            for unavailable in (subprocess.TimeoutExpired("opencode", 10), OSError(), [], [None], "invalid",
                                [{"enabled": True, "id": "model", "providerID": "lab", "variants": [{"id": []}]}]):
                with self.subTest(result=unavailable):
                    query.side_effect = [unavailable]
                    self.assertEqual(self.call("catalog"), initial)

    def test_private_catalog_waits_for_activation_before_its_single_model_read(self):
        exe = Path("opencode.exe")
        rows = [{"enabled": True, "providerID": "test", "id": "model", "variants": [{"id": "medium"}]}]
        with patch.object(bridge.native_session, "executable", return_value=exe), \
                patch.object(bridge.native_session, "profile_environment", return_value={"OPENCODE_DB": "private"}), \
                patch.object(bridge.native_session, "server") as server, \
                patch.object(bridge.transition, "read_data", side_effect=[[], ["ready"], rows]) as read:
            server.return_value.__enter__.return_value = "http://127.0.0.1:4280"
            self.assertEqual(self.call("catalog"), {"live": True, "models": {"test/model": ["medium"]}})
            server.return_value.__exit__.assert_called_once()
            self.assertEqual(server.call_args.args[0], exe)
            env = server.call_args.args[1]
            self.assertEqual(env["OPENCODE_DB"], "private")
            self.assertTrue(env["OPENCODE_SERVER_PASSWORD"])
            self.assertFalse(Path(server.call_args.kwargs["cwd"]).exists())
            auth = bridge.transition.authorization(env)
            self.assertEqual([call.args for call in read.call_args_list],
                             [(4280, auth, endpoint) for endpoint in ("plugin", "plugin", "model")])

    def test_activation_timeout_closes_server_without_reading_models(self):
        with patch.object(bridge.native_session, "executable", return_value="opencode"), \
                patch.object(bridge.native_session, "profile_environment", return_value={}), \
                patch.object(bridge.native_session, "server") as server, \
                patch.object(bridge.time, "monotonic", side_effect=[0, 6]), \
                patch.object(bridge.transition, "read_data", return_value=[]) as read:
            server.return_value.__enter__.return_value = "http://127.0.0.1:4280"
            self.assertFalse(self.call("catalog")["live"])
            read.assert_called_once()
            self.assertEqual(read.call_args.args[2], "plugin")
            server.return_value.__exit__.assert_called_once()
