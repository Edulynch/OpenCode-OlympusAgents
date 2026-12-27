"""Installed Studio startup, with a disposable build and a real private cache."""
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from olympus import studio_assets


class InstalledAssets(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.package = self.home / "package"
        self.source = self.package / "source"
        self.checkout = self.home / "outside"
        self.checkout.mkdir()
        for name in studio_assets.INPUTS:
            dest = self.source / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes((ROOT / name).read_bytes())
        self.enterContext(patch.object(studio_assets, "__file__", str(self.package / "studio_assets.py")))
        self.enterContext(patch.dict(os.environ, {
            "LOCALAPPDATA": str(self.home / "local"), "XDG_CACHE_HOME": str(self.home / "local"),
        }))
        self.enterContext(patch.object(studio_assets.shutil, "which", side_effect=lambda name: name))
        self.run = self.enterContext(patch.object(subprocess, "run", side_effect=self.build))

    def build(self, argv, *, cwd, **kwargs):
        if "ci" in argv:
            self.assertIn("--ignore-scripts", argv)
            self.assertTrue(cwd.is_relative_to(self.home))
            self.assertFalse(cwd.is_relative_to(self.package))
            return
        dist = Path(argv[argv.index("--outDir") + 1])
        (dist / "assets").mkdir(parents=True)
        (dist / "index.html").write_bytes(b'<html lang="en">')
        (dist / "assets/app.js").write_bytes((cwd / "src/main.tsx").read_bytes())
        (dist / "assets/icon.png").write_bytes((cwd.parent / "docs/assets/olympus-cover.png").read_bytes())
        (dist / "assets/private.txt").write_bytes(b"never public")

    def launch(self, cache=True):
        with tempfile.TemporaryDirectory(dir=self.home) as work:
            return studio_assets.build_ui(self.checkout, Path(work), cache=cache)

    def test_reuse_needs_neither_node_nor_npm_and_tracks_exact_inputs(self):
        package = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf8"))
        resources = package["tool"]["setuptools"]["package-data"]["olympus.source"]
        self.assertEqual(set(studio_assets.INPUTS),
                         {path for path in resources if path.startswith(("studio/", "docs/assets/"))})
        initial = self.launch()
        self.assertEqual(set(initial), {"index.html", "assets/app.js", "assets/icon.png"})
        self.assertEqual(self.run.call_count, 2)
        with patch.object(studio_assets.shutil, "which", return_value=None):
            self.assertEqual(self.launch(), initial)
        self.assertEqual(self.run.call_count, 2)
        for n, name in enumerate(("studio/package-lock.json", "docs/assets/olympus-cover.png",
                                  "studio/src/main.tsx"), start=2):
            (self.source / name).write_bytes(b"changed")
            latest = self.launch()
            self.assertEqual(self.run.call_count, n * 2)
        self.assertEqual(latest["assets/app.js"], b"changed")
        self.assertEqual(latest["assets/icon.png"], b"changed")
        self.assertEqual(self.launch(), latest)
        self.assertEqual(self.run.call_count, 8)

    def test_source_run_ignores_existing_dist_and_installed_cache(self):
        app = self.source / "studio"
        vite = app / "node_modules/vite/bin/vite.js"
        vite.parent.mkdir(parents=True)
        vite.touch()
        (app / "dist").mkdir()
        (app / "dist/index.html").write_bytes(b"stale")
        with patch.object(studio_assets, "_cache_file", side_effect=AssertionError):
            files = studio_assets.build_ui(self.source, self.home, cache=True)
        self.assertEqual(files["index.html"], b'<html lang="en">')
        self.run.assert_called_once()
        self.assertEqual(self.run.call_args.kwargs["cwd"], app)

    def test_corrupt_cache_is_rebuilt_and_failed_build_never_uses_stale_assets(self):
        assets = self.launch()
        target, _ = studio_assets._cache_file()
        target.write_bytes(target.read_bytes()[:-1])
        self.assertEqual(self.launch(), assets)
        self.assertEqual(self.run.call_count, 4)
        good = target.read_bytes()
        (self.source / "studio/index.html").write_bytes(b"new html")
        self.run.side_effect = subprocess.CalledProcessError(1, "vite")
        with self.assertRaises(subprocess.CalledProcessError):
            self.launch()
        self.assertEqual(target.read_bytes(), good)

    def test_private_build_survives_cache_failure_and_never_writes_in_sandbox(self):
        with patch.object(studio_assets, "_cache_file", side_effect=AssertionError):
            private = self.launch(cache=False)
        with patch.object(studio_assets.user_config, "_write_atomic", side_effect=OSError):
            self.assertEqual(self.launch(), private)
        with patch.object(studio_assets, "_cache_file", side_effect=PermissionError):
            self.assertEqual(self.launch(), private)
        self.assertEqual(self.run.call_count, 6)

    def test_linked_cache_is_never_used_or_replaced(self):
        expected = self.launch()
        path, _ = studio_assets._cache_file()
        alias = self.home / "other"
        os.link(path, alias)
        self.assertEqual(self.launch(), expected)
        self.assertEqual(self.run.call_count, 4)
        self.assertTrue(path.samefile(alias))

    @unittest.skipIf(os.name == "nt", "POSIX modes")
    def test_shared_writable_cache_is_ignored(self):
        expected = self.launch()
        path, _ = studio_assets._cache_file()
        path.chmod(0o666)
        self.assertEqual(self.launch(), expected)
        self.assertEqual(self.run.call_count, 4)
        self.assertTrue(path.stat().st_mode & 0o022)
