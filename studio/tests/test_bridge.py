"""Offline profile library and desktop boundary checks."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "studio")]
import bridge
from olympus import profiles, user_config


class Desktop(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.enterContext(patch.dict(os.environ, {
            "OLYMPUS_CONFIG_FILE": str(self.folder / "config.json"),
            "OPENCODE_CONFIG_DIR": str(self.folder / "opencode"),
            "OLYMPUS_DISABLE_MODELS_FETCH": "1",
        }))
        self.enterContext(patch.object(bridge, "version", return_value="v0.18.4"))

    def call(self, action, **params):
        return bridge.dispatch(ROOT, dict(action=action, **params))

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
        for name in (" revisión ", "revisión", "Balanced", "Token Efficient", "__proto__", "x\ny"):
            with self.assertRaises(ValueError):
                self.call("save", revision=saved["revision"], team=team, name=name)
        renamed = self.call("save", revision=saved["revision"], name="Trabajo", team=team, replace="Revisión")
        self.assertEqual({"Trabajo": team}, renamed["saved"])
        self.assertEqual({}, self.call("delete", revision=renamed["revision"], name="Trabajo")["saved"])
        self.assertFalse(user_config.config_path().exists())

    def test_invalid_pairs_stale_preview_and_malformed_storage_fail_closed(self):
        data = self.call("load")
        bad = {**data["current"], "kael": {"model": "openai/gpt-6-luna", "effort": "persistent"}}
        with self.assertRaises(ValueError):
            self.call("validate", team=bad)
        with self.assertRaises(ValueError):
            self.call("apply", team=data["templates"]["Balanced"], previous={}, revision=data["revision"])
        self.assertFalse(user_config.config_path().exists())
        path = profiles.Library(ROOT).path
        path.write_bytes(b'{"schema_version":1,"profiles":{},"profiles":{}}')
        with self.assertRaises(ValueError):
            self.call("load")
        self.assertEqual(path.read_bytes(), b'{"schema_version":1,"profiles":{},"profiles":{}}')

    def test_refresh_cannot_install_an_unreviewed_version(self):
        with patch.object(bridge.cli, "latest_release", return_value=None):
            self.assertEqual(self.call("check")["status"], "offline")
        with patch.object(bridge.cli, "latest_release", return_value={"tag_name": "v0.18.6"}), \
                patch.object(bridge, "run") as run:
            self.assertEqual(self.call("check")["status"], "available")
            with self.assertRaises(ValueError):
                self.call("update", installed="v0.18.4", latest="v0.18.5")
            run.assert_not_called()

    def test_update_rechecks_version_installs_resources_and_verifies(self):
        with patch.object(bridge, "version", side_effect=["v0.18.4", "v0.18.5", "v0.18.5"]), \
                patch.object(bridge.cli, "latest_release", return_value={"tag_name": "v0.18.5"}), \
                patch.object(Path, "samefile", return_value=True), patch.object(bridge, "run", return_value="bin") as run:
            result = self.call("update", installed="v0.18.4", latest="v0.18.5")
            self.assertEqual(result["status"], "current")
            self.assertEqual([c.args for c in run.call_args_list][-3:], [
                ("uv", "tool", "install", f"git+{bridge.REPOSITORY}@v0.18.5"),
                ("olympus", "install"), ("olympus", "doctor", "--scope", "global")])

    def test_opencode_catalog_filters_disabled_models(self):
        with patch.object(bridge, "run", return_value='{"data":[{"enabled":false},{"enabled":true,'
                          '"providerID":"openai","id":"gpt-6.3-astra","variants":[{"id":"persistent"}]}]}'):
            self.assertEqual(self.call("catalog")["models"], {"openai/gpt-6.3-astra": ["persistent"]})
