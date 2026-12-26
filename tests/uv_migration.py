"""Exercise the v0.15.5 global CLI beside a uv-managed CLI on Linux."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest

from uv_distribution import (
    PINNED_BASE_COMMIT,
    PINNED_BASE_VERSION,
    ROOT,
    _uv_launcher_is_isolated,
)


def _inside(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def _snapshot(*roots: Path) -> dict[str, tuple[str, int]]:
    snapshot: dict[str, tuple[str, int]] = {}
    for root in roots:
        if root.is_symlink() or not root.is_dir():
            continue
        for directory, directories, files in os.walk(root, followlinks=False):
            for name in (*directories, *files):
                path = Path(directory) / name
                if path.is_symlink():
                    snapshot[str(path)] = (
                        f"symlink:{os.readlink(path)}",
                        stat.S_IMODE(path.lstat().st_mode),
                    )
                    try:
                        target = path.resolve(strict=True)
                    except (OSError, RuntimeError):
                        continue
                    if (
                        any(_inside(target, candidate_root) for candidate_root in roots)
                        and target.is_file()
                    ):
                        snapshot[str(target)] = (
                            hashlib.sha256(target.read_bytes()).hexdigest(),
                            stat.S_IMODE(target.stat().st_mode),
                        )
                elif path.is_file():
                    snapshot[str(path)] = (
                        hashlib.sha256(path.read_bytes()).hexdigest(),
                        stat.S_IMODE(path.stat().st_mode),
                    )
    return snapshot


class UvMigrationSnapshotTests(unittest.TestCase):
    def test_snapshot_records_contained_symlink_targets_only(self) -> None:
        with tempfile.TemporaryDirectory(prefix="olympus-uv-snapshot-") as temporary:
            root = Path(temporary)
            preserved = root / "preserved"
            target_root = root / "targets"
            unrelated = root / "unrelated"
            preserved.mkdir()
            target_root.mkdir()
            unrelated.mkdir()
            target = target_root / "launcher"
            target.write_bytes(b"preserved target")
            external_target = unrelated / "launcher"
            external_target.write_bytes(b"unrelated target")
            internal_link = preserved / "internal"
            external_link = preserved / "external"
            try:
                internal_link.symlink_to(target)
                external_link.symlink_to(external_target)
            except (NotImplementedError, OSError) as error:
                self.skipTest(f"File symlinks are unavailable: {error}")

            snapshot = _snapshot(preserved, target_root)
            self.assertIn(str(internal_link), snapshot)
            self.assertIn(str(target), snapshot)
            self.assertNotIn(str(external_target), snapshot)
            self.assertIn(str(external_link), snapshot)


@unittest.skipUnless(sys.platform.startswith("linux"), "the historical CLI manager is Linux-only")
class UvSideBySideMigration(unittest.TestCase):
    def setUp(self) -> None:
        uv = shutil.which("uv")
        git = shutil.which("git")
        self.assertIsNotNone(uv, "uv must be installed by the hosted qualification job.")
        self.assertIsNotNone(git, "Git must be available to archive the pinned base.")
        self.uv = str(Path(uv).resolve())
        self.git = str(Path(git).resolve())
        self.python = Path(sys.executable).resolve(strict=True)

        self.temporary = tempfile.TemporaryDirectory(prefix="olympus-uv-migration-")
        self.addCleanup(self.temporary.cleanup)
        self.sandbox = Path(self.temporary.name).resolve()
        self.home = self.sandbox / "home"
        self.xdg_data = self.sandbox / "xdg-data"
        self.xdg_config = self.sandbox / "xdg-config"
        self.global_root = self.sandbox / "opencode"
        self.preferences = self.xdg_config / "olympus.json"
        self.tool_dir = self.sandbox / "uv" / "tools"
        self.tool_bin = self.sandbox / "uv" / "bin"
        self.uv_cache = self.sandbox / "uv" / "cache"
        self.outside = self.sandbox / "outside-checkout"
        self.temporary_files = self.sandbox / "tmp"
        self.base_source = self.sandbox / "base-v0.15.5"
        self.current_source = self.sandbox / "uv-source"
        self.old_bin = self.home / ".local" / "bin"
        self.old_data = self.xdg_data / "olympus"
        self.git_config = self.sandbox / "gitconfig"

        for path in (
            self.home, self.xdg_data, self.xdg_config, self.global_root, self.tool_bin,
            self.outside, self.temporary_files,
        ):
            path.mkdir(parents=True, exist_ok=True)
        self.git_config.write_text("", encoding="utf-8")
        self.preferences.write_text(
            json.dumps({
                "schema_version": 1,
                "overrides": {},
                "orchestration": {"max_children": 4},
            }, indent=2) + "\n",
            encoding="utf-8",
        )
        (self.global_root / "opencode.jsonc").write_bytes(
            b'{ // user configuration\n'
            b'  "default_agent": "build",\n'
            b'  "permission": {"bash": "ask"},\n'
            b'  "permissions": [{"action":"external_directory","resource":"*","effect":"ask"}]\n'
            b'}\n'
        )

        system_path = dict.fromkeys((
            str(self.tool_bin),
            str(self.old_bin),
            str(self.python.parent),
            str(Path(self.git).parent),
            "/usr/bin",
            "/bin",
        ))
        self.env = {
            "PATH": os.pathsep.join(system_path),
            "HOME": str(self.home),
            "USERPROFILE": str(self.home),
            "XDG_CONFIG_HOME": str(self.xdg_config),
            "XDG_DATA_HOME": str(self.xdg_data),
            "XDG_STATE_HOME": str(self.sandbox / "xdg-state"),
            "XDG_CACHE_HOME": str(self.sandbox / "xdg-cache"),
            "TEMP": str(self.temporary_files),
            "TMP": str(self.temporary_files),
            "TMPDIR": str(self.temporary_files),
            "PYTHONUTF8": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONNOUSERSITE": "1",
            "UV_NO_CONFIG": "1",
            "UV_NO_PROGRESS": "1",
            "UV_TOOL_DIR": str(self.tool_dir),
            "UV_TOOL_BIN_DIR": str(self.tool_bin),
            "UV_CACHE_DIR": str(self.uv_cache),
            "UV_PYTHON": str(self.python),
            "OPENCODE_CONFIG_DIR": str(self.global_root),
            "OLYMPUS_OPENCODE_CONFIG_DIR": str(self.global_root),
            "OLYMPUS_CONFIG_FILE": str(self.preferences),
            "GIT_CONFIG_GLOBAL": str(self.git_config),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_OPTIONAL_LOCKS": "0",
        }

        for path in (
            self.home, self.xdg_data, self.xdg_config, self.global_root, self.preferences,
            self.tool_dir, self.tool_bin, self.uv_cache, self.outside, self.temporary_files,
            self.base_source, self.current_source,
        ):
            self.assertTrue(_inside(path, self.sandbox), f"Fixture escaped its temporary root: {path}")
        self.assertFalse(_inside(self.outside, ROOT), "CLI cwd must be outside the source checkout.")
        self._archive_pinned_base()
        shutil.copytree(
            ROOT,
            self.current_source,
            ignore=shutil.ignore_patterns(
                ".git", "__pycache__", "*.pyc", "*.pyo", "*.egg-info", ".venv", "build", "dist",
            ),
        )

    def _run(
        self,
        command: list[str],
        *,
        cwd: Path | None = None,
        timeout: int = 1200,
        env: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            command,
            cwd=cwd or self.outside,
            env=self.env if env is None else env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )

    def _require_success(
        self, result: subprocess.CompletedProcess[str], label: str,
    ) -> None:
        self.assertEqual(
            0, result.returncode,
            f"{label} failed ({result.returncode}):\n{result.stdout}\n{result.stderr}",
        )

    def _archive_pinned_base(self) -> None:
        revision = self._run(
            [self.git, "rev-parse", f"{PINNED_BASE_COMMIT}^{{commit}}"], cwd=ROOT,
        )
        self._require_success(revision, "resolve pinned v0.15.5 commit")
        self.assertEqual(PINNED_BASE_COMMIT, revision.stdout.strip())
        version = self._run(
            [self.git, "show", f"{PINNED_BASE_COMMIT}:.project-version"], cwd=ROOT,
        )
        self._require_success(version, "read pinned base version")
        self.assertEqual(PINNED_BASE_VERSION, version.stdout.strip())

        archive_path = self.sandbox / "base.tar"
        archived = self._run(
            [self.git, "archive", "--format=tar", f"--output={archive_path}", PINNED_BASE_COMMIT],
            cwd=ROOT,
        )
        self._require_success(archived, "archive authentic v0.15.5 source")
        self.base_source.mkdir()
        with tarfile.open(archive_path) as archive:
            archive.extractall(self.base_source, filter="data")
        archive_path.unlink()
        self.assertEqual(
            PINNED_BASE_VERSION,
            (self.base_source / ".project-version").read_text(encoding="ascii").strip(),
        )

    def test_authentic_v0155_manager_coexists_with_uv_cli(self) -> None:
        legacy_install = self._run(
            [
                str(self.python), "-B", "-c",
                "from pathlib import Path; import sys; "
                "from olympus import global_cli; "
                "source = Path.cwd().resolve(); "
                "assert Path(global_cli.__file__).resolve() == source / 'olympus/global_cli.py'; "
                "outcome = global_cli.install(source, version=sys.argv[1], commit=sys.argv[2]); "
                "assert (outcome.operation, outcome.result) == ('install', 'committed'), outcome",
                PINNED_BASE_VERSION,
                PINNED_BASE_COMMIT,
            ],
            cwd=self.base_source,
        )
        self._require_success(legacy_install, "authentic v0.15.5 global_cli.install")

        old_launcher = self.old_bin / "olympus"
        legacy_package = self.old_data / "versions" / PINNED_BASE_VERSION
        self.assertTrue(old_launcher.is_file(), "Historical manager did not install its launcher.")
        self.assertTrue(legacy_package.is_dir(), "Historical manager did not install its CLI package.")
        manifest_path = self.global_root / "olympus" / "orchestrator-install.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(PINNED_BASE_VERSION, manifest["installed_version"])
        self.assertEqual(PINNED_BASE_COMMIT, manifest["installed_from_commit"])
        self.assertTrue(manifest["managed_files"], "Historical manager did not install global resources.")
        for entry in manifest["managed_files"]:
            installed = self.global_root / entry["path"]
            self.assertEqual(
                entry["sha256"], hashlib.sha256(installed.read_bytes()).hexdigest(),
                f"Historical manager resource does not match its manifest: {entry['path']}",
            )

        old_doctor = self._run([str(old_launcher), "doctor"])
        self._require_success(old_doctor, "historical CLI doctor before uv installation")
        self.assertIn("doctor: ok", old_doctor.stdout)
        legacy_snapshot = _snapshot(
            self.old_data, self.old_bin, self.global_root, self.xdg_config,
        )
        self.assertTrue(legacy_snapshot, "Historical install snapshot must not be empty.")

        installed = self._run([
            self.uv, "tool", "install", "--python", str(self.python), str(self.current_source),
        ])
        self._require_success(installed, "install uv-managed CLI beside the historical manager")

        selected = shutil.which("olympus", path=self.env["PATH"])
        self.assertIsNotNone(selected, "The disposable PATH must resolve Olympus.")
        self.assertTrue(
            _uv_launcher_is_isolated(Path(selected), self.tool_bin, self.tool_dir),
            f"uv launcher is not isolated or did not win PATH: {selected}",
        )
        self.assertTrue(old_launcher.is_file(), "uv installation removed the historical launcher.")

        version_result = self._run(["olympus", "--version", "--json"])
        self._require_success(version_result, "selected uv-managed CLI version")
        version_data = json.loads(version_result.stdout)
        self.assertEqual(
            (self.current_source / ".project-version").read_text(encoding="ascii").strip(),
            version_data["data"]["local_version"],
        )
        self.assertFalse(
            _inside(Path(version_data["context"]["source"]), self.old_data),
            "PATH-selected CLI unexpectedly loaded the historical package.",
        )

        doctor = self._run([
            "olympus", "--source", str(self.base_source),
            "doctor", "--scope", "global", "--json",
        ])
        self._require_success(doctor, "uv CLI verification of historical global resources")
        diagnosis = json.loads(doctor.stdout)
        self.assertEqual("ok", diagnosis["result"], diagnosis["issues"])
        self.assertEqual(
            PINNED_BASE_COMMIT,
            diagnosis["data"]["harnesses"]["opencode"]["installed_from_commit"],
        )

        settings = self._run([
            "olympus", "--json", "--source", str(self.base_source),
            "config", "list", "--scope", "global",
        ])
        self._require_success(settings, "read historical user's Olympus settings through uv CLI")
        listing = json.loads(settings.stdout)
        self.assertEqual(4, listing["data"]["max_parallel"]["max_children"])
        self.assertEqual(
            {"atlas", "helios", "kael", "kovan", "nox", "talos", "thales", "vera", "veyra"},
            {row["role"] for row in listing["data"]["roles"]},
        )

        mutation = self._run([
            "olympus", "--json", "--source", str(self.base_source),
            "config", "set-max-parallel", "5",
        ])
        self.assertNotEqual(0, mutation.returncode, mutation.stdout)
        self.assertEqual(
            legacy_snapshot,
            _snapshot(self.old_data, self.old_bin, self.global_root, self.xdg_config),
            "The current CLI accepted a mutating config command for the historical source.",
        )

        old_doctor = self._run([str(old_launcher), "doctor"])
        self._require_success(old_doctor, "historical CLI doctor beside uv installation")
        self.assertIn("doctor: ok", old_doctor.stdout)
        self.assertEqual(
            legacy_snapshot,
            _snapshot(self.old_data, self.old_bin, self.global_root, self.xdg_config),
            "uv CLI installation or inspection changed historical files or user configuration.",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
