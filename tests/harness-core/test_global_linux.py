"""Fixture-only tests for the PowerShell-free local global installer backend."""

from __future__ import annotations

import base64
import errno
import hashlib
import json
import contextlib
import io
import os
import re
import shutil
import stat
import subprocess
import struct
import sys
import tempfile
import tarfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]
HISTORICAL_DOCTOR_VERSION = "v0.15.5"
HISTORICAL_DOCTOR_COMMIT = "f4a34e89068b5bb1cff5fd370f0bf27ff719f809"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from olympus import config_apply_transaction, global_install, global_readonly, source_edit, user_config
from olympus.cli import load_renderer, main
from test_global_cli import GlobalPreferenceResetChecks


def _extended_posix_acl_xattr() -> bytes:
    undefined = 0xFFFFFFFF
    named_user = (os.getuid() + 1) & undefined
    entries = (
        (0x01, 0x06, undefined), (0x02, 0x04, named_user),
        (0x04, 0x04, undefined), (0x10, 0x04, undefined),
        (0x20, 0x00, undefined),
    )
    return struct.pack("<I", 0x0002) + b"".join(
        struct.pack("<HHI", *entry) for entry in entries
    )


class LinuxGlobalBackend(GlobalPreferenceResetChecks, unittest.TestCase):
    def setUp(self):
        # Fixture directories must not inherit group write from a 002 umask.
        self.addCleanup(os.umask, os.umask(0o022))
        self.temporary = tempfile.TemporaryDirectory(prefix="olympus-global-linux-")
        self.addCleanup(self.temporary.cleanup)
        self.sandbox = Path(self.temporary.name)
        self.root = self.sandbox / "opencode"
        self.preferences = self.sandbox / "preferences" / "config.json"
        self.env = mock.patch.dict(os.environ, {
            "OLYMPUS_OPENCODE_CONFIG_DIR": str(self.root),
            "OLYMPUS_CONFIG_FILE": str(self.preferences),
            "OLYMPUS_DISABLE_MODELS_FETCH": "1",
            "OLYMPUS_CONFIG_HOME": "",
            "APPDATA": str(self.sandbox / "inherited-appdata"),
            "XDG_CONFIG_HOME": str(self.sandbox / "xdg"),
            "HOME": str(self.sandbox / "home"),
            "USERPROFILE": str(self.sandbox / "profile"),
            "PYTHONDONTWRITEBYTECODE": "1",
        })
        self.env.start()
        self.addCleanup(self.env.stop)

    def _reset_source(self, *, install=True):
        if install:
            self.root.mkdir()
            (self.root / "opencode.jsonc").write_bytes(self._safe_user_config())
            self.assertEqual("committed", global_install.install(ROOT, version="local", commit="fixture-local").result)
        return ROOT

    def _reset_fixture_update(self, source, *, force):
        result = global_install.update(source, version="local", commit="fixture-local", force=force)
        self.assertEqual("committed" if force else "no_changes", result.result)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Global reset ACL checks require Linux.")
    def test_global_reset_rejects_acl_bearing_managed_agent(self):
        source = self._reset_source()
        self._reset_cli(source, "kovan", "set-effort", "max", "--scope", "global")
        self._require_acl_free_fixture(self.root)
        agent = self.root / "agents/kovan.md"
        try:
            os.setxattr(agent, "system.posix_acl_access", _extended_posix_acl_xattr())
        except OSError as error:
            if error.errno in (errno.ENOTSUP, errno.EOPNOTSUPP, errno.ENOSYS):
                self.skipTest("fixture storage does not support POSIX ACLs")
            raise
        before = self._files()
        preferences = self.preferences.read_bytes()
        self.assertIn("ACL-bearing", self._reset_cli(source, "kovan", "reset-effort", "--scope", "global", expected=None))
        self.assertEqual(before, self._files())
        self.assertEqual(preferences, self.preferences.read_bytes())
        self.assertIn("system.posix_acl_access", os.listxattr(agent))

    def _source(self, name: str, *, change_kael: bool = False) -> Path:
        source = self.sandbox / name
        ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
        shutil.copytree(ROOT / "olympus", source / "olympus", ignore=ignore)
        shutil.copytree(ROOT / ".opencode", source / ".opencode", ignore=ignore)
        (source / "scripts").mkdir()
        shutil.copy2(ROOT / "scripts/render_harnesses.py", source / "scripts/render_harnesses.py")
        if change_kael:
            path = source / "olympus/core/models.toml"
            text = path.read_text(encoding="utf-8")
            path.write_text(text.replace("[roles.kael]\nfamily = \"sol\"\neffort = \"medium\"",
                                         "[roles.kael]\nfamily = \"sol\"\neffort = \"high\"", 1), encoding="utf-8")
        return source

    def _files(self) -> dict[str, tuple[bytes, int]]:
        if not self.root.exists():
            return {}
        return {
            path.relative_to(self.root).as_posix():
            (path.read_bytes(), path.stat().st_mtime_ns)
            for path in self.root.rglob("*") if path.is_file()
        }

    def _tree_snapshot(self) -> dict[str, tuple[int, int, bytes | None]]:
        if not self.root.exists():
            return {}
        snapshot = {}
        for path in (self.root, *self.root.rglob("*")):
            metadata = path.lstat()
            relative = "." if path == self.root else path.relative_to(self.root).as_posix()
            snapshot[relative] = (
                metadata.st_mode, metadata.st_mtime_ns,
                path.read_bytes() if path.is_file() else None,
            )
        return snapshot

    def _require_acl_free_fixture(self, *roots: Path) -> None:
        if not hasattr(os, "listxattr"):
            self.skipTest("force ACL regression requires Linux ACL xattr inspection")
        unsupported = {
            getattr(errno, name, None) for name in ("ENOTSUP", "EOPNOTSUPP", "ENOSYS")
        } - {None}
        for root in roots:
            for path in (root, *root.rglob("*")):
                try:
                    attributes = set(os.listxattr(path))
                except OSError as error:
                    if error.errno in unsupported:
                        self.skipTest("fixture storage does not support POSIX ACL xattr inspection")
                    raise
                if attributes & {"system.posix_acl_access", "system.posix_acl_default"}:
                    self.skipTest("ACL regression fixture already has POSIX ACL policy")

    def _safe_user_config(self, default_agent: str = "other") -> bytes:
        return (
            '{\n  // keep this comment and all unrelated preferences\n'
            f'  "default_agent": "{default_agent}",\n'
            '  "permissions": [\n'
            '    {"action": "external_directory", "resource": "*", "effect": "ask"},\n'
            '  ],\n'
            '  "user_setting": {"theme": "dark",},\n'
            '}\n'
        ).encode("utf-8")

    def _set_prior_kael_receipt(self) -> None:
        path = self.root / "olympus/orchestrator-install.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        receipt = manifest["default_agent_receipt"]
        receipt.update({
            "previous_present": True,
            "previous_value_json": json.dumps("kael"),
            "restore_action": "remove",
        })
        path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def test_absent_config_install_verify_and_same_source_no_rewrites(self):
        installed = global_install.install(ROOT, version="local", commit="fixture-local")
        self.assertEqual("committed", installed.result)
        manifest_path = self.root / "olympus/orchestrator-install.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        paths = {item["path"] for item in manifest["managed_files"]}
        self.assertEqual(9, len(paths))
        self.assertEqual(
            {"atlas", "kael", "kovan", "talos", "vera", "veyra"},
            {path.removeprefix("agents/").removesuffix(".md") for path in paths if path.startswith("agents/")},
        )
        self.assertEqual(set(), {path for path in paths if path.startswith("commands/")})
        self.assertIn("opencode.jsonc", paths)
        self.assertEqual("committed", manifest["default_agent_receipt"]["state"])
        guard = (self.root / "opencode.jsonc").read_bytes()
        self.assertIn(b'"default_agent": "kael"', guard)

        verified = global_install.verify(ROOT, version="local", commit="fixture-local")
        self.assertEqual("verified", verified.result)
        before = self._files()
        self.assertEqual("no_changes", global_install.install(
            ROOT, version="local", commit="fixture-local",
        ).result)
        self.assertEqual("no_changes", global_install.update(
            ROOT, version="local", commit="fixture-local",
        ).result)
        self.assertEqual(before, self._files())

        expected = global_readonly._expected(
            ROOT, load_renderer(ROOT), ("opencode",), include_default_agent=True,
        )["opencode"]
        state, _, issue, code = global_readonly._python_verify(
            ROOT, self.root, "local", expected,
        )
        self.assertEqual(("verified", None, 0), (state, issue, code))

    def test_refresh_installs_then_updates_without_downgrade_or_implicit_repair(self):
        version = "v1.0.0"
        newer = "v1.0.1"
        first = global_install.refresh(ROOT, version=version)
        self.assertEqual(("install", "committed"), (first.operation, first.result))
        user_file = self.root / "user-note.txt"
        user_file.write_bytes(b"preserve me")
        second = global_install.refresh(ROOT, version=newer)
        self.assertEqual(("update", "committed"), (second.operation, second.result))
        before = self._files()
        self.assertEqual("no_changes", global_install.refresh(ROOT, version=newer).result)
        for force in (False, True):
            with self.assertRaisesRegex(global_install.GlobalInstallError, "downgrade"):
                global_install.refresh(ROOT, version=version, force=force)
        self.assertEqual(before, self._files())
        agent = self.root / "agents/kael.md"
        expected = agent.read_bytes()
        agent.write_bytes(b"changed managed agent")
        with self.assertRaises(global_install.GlobalInstallError):
            global_install.refresh(ROOT, version=newer)
        self.assertEqual(b"changed managed agent", agent.read_bytes())
        self._require_acl_free_fixture(self.root)
        global_install.refresh(ROOT, version=newer, force=True)
        self.assertEqual(expected, agent.read_bytes())
        self.assertEqual(b"preserve me", user_file.read_bytes())

    def test_v01210_inventory_is_read_only_rejected_before_lifecycle_actions(self):
        global_install.install(ROOT, version="local", commit="fixture-previous")
        manifest_path = self.root / "olympus/orchestrator-install.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

        # Recreate the previous 11-role, no-command inventory in this disposable root.
        old_roles = ("argus", "atlas", "helios", "kael", "kovan", "nox",
                     "orin", "talos", "thales", "vera", "veyra")
        old_entries = [
            item for item in manifest["managed_files"]
            if item["path"].startswith("plugins/") or item["path"] == "opencode.jsonc"
            or item["path"].startswith("agents/")
        ]
        for role in ("argus", "helios", "nox", "orin", "thales"):
            path = self.root / f"agents/{role}.md"
            path.write_bytes(f"previous {role} agent\n".encode())
            old_entries.append({
                "path": f"agents/{role}.md",
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            })
        self.assertEqual(old_roles, tuple(sorted(
            item["path"].removeprefix("agents/").removesuffix(".md")
            for item in old_entries if item["path"].startswith("agents/")
        )))
        manifest["managed_files"] = sorted(old_entries, key=lambda item: item["path"])
        manifest["installed_version"] = "v0.12.10"
        manifest["installed_from_commit"] = "c8a4eb442b274dcf6dd6ce674d1986d7c28f3c74"
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                 encoding="utf-8")
        before = self._tree_snapshot()
        guidance = "Olympus version that created this installation"

        for name, operation in (
            ("install", lambda: global_install.install(ROOT, version="local", commit="new")),
            ("update", lambda: global_install.update(ROOT, version="v1.0.0", commit="new")),
            ("force", lambda: global_install.update(
                ROOT, version="v1.0.0", commit="new", force=True,
            )),
            ("uninstall", lambda: global_install.uninstall(ROOT)),
            ("verify", lambda: global_install.verify(ROOT, version="local")),
        ):
            with self.subTest(operation=name):
                with self.assertRaisesRegex(global_install.GlobalInstallError, guidance):
                    operation()
                self.assertEqual(before, self._tree_snapshot())

        expected = global_readonly._expected(
            ROOT, load_renderer(ROOT), ("opencode",), include_default_agent=True,
        )["opencode"]
        state, detail, issue, code = global_readonly._python_verify(
            ROOT, self.root, "local", expected,
        )
        self.assertEqual(("unsupported_inventory", "unsupported_global_inventory", 3),
                         (state, issue, code))
        self.assertIn(guidance, detail)
        with self.assertRaisesRegex(global_readonly.GlobalFault, guidance):
            global_readonly._manifest(self.root, "opencode", None)
        self.assertEqual(before, self._tree_snapshot())

    def test_pinned_v0155_global_doctor_verifies_only_exact_historical_inventory(self):
        archive = subprocess.run(
            ["git", "archive", "--format=tar", HISTORICAL_DOCTOR_COMMIT],
            cwd=ROOT, capture_output=True, check=False, timeout=60,
        )
        self.assertEqual(0, archive.returncode, archive.stderr.decode("utf-8", errors="replace"))
        source = self.sandbox / "v0.15.5-source"
        source.mkdir()
        with tarfile.open(fileobj=io.BytesIO(archive.stdout), mode="r:") as historical_archive:
            historical_archive.extractall(source, filter="data")
        self.assertFalse((source / ".git").exists())
        self.assertEqual(
            HISTORICAL_DOCTOR_VERSION,
            (source / ".project-version").read_text(encoding="ascii").strip(),
        )

        historical_expected = subprocess.run(
            [
                sys.executable, "-B", "-c",
                "import base64, json; from pathlib import Path; "
                "from olympus import global_readonly; from olympus.cli import load_renderer; "
                "source = Path.cwd(); expected = global_readonly._expected("
                "source, load_renderer(source), ('opencode',), include_default_agent=True"
                ")['opencode']; print(json.dumps({path: base64.b64encode(raw).decode('ascii') "
                "for path, raw in expected.items()}))",
            ],
            cwd=source, capture_output=True, text=True, encoding="utf-8",
            check=False, timeout=60,
        )
        self.assertEqual(
            0, historical_expected.returncode,
            historical_expected.stderr,
        )
        expected = {
            path: base64.b64decode(raw)
            for path, raw in json.loads(historical_expected.stdout).items()
        }
        self.assertEqual(
            global_readonly._HISTORICAL_DOCTOR_BASE | {"opencode.jsonc"},
            frozenset(expected),
        )
        self.root.mkdir()
        (self.root / "opencode.jsonc").write_bytes(self._safe_user_config("kael"))
        entries = []
        for relative, raw in sorted(expected.items()):
            if relative == "opencode.jsonc":
                continue
            target = self.root.joinpath(*relative.split("/"))
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            entries.append({
                "path": relative,
                "sha256": hashlib.sha256(raw).hexdigest(),
            })
        manifest = {
            "schema_version": 1,
            "scope": "global",
            "installed_harnesses": ["opencode"],
            "installed_version": HISTORICAL_DOCTOR_VERSION,
            "installed_from_commit": HISTORICAL_DOCTOR_COMMIT,
            "managed_files": entries,
            "default_agent_receipt": {
                "version": 1,
                "state": "committed",
                "config_path": "opencode.jsonc",
                "installed_value": "kael",
                "previous_present": True,
                "previous_value_json": json.dumps("build"),
                "restore_action": "set",
            },
        }
        manifest_path = self.root / global_readonly._MANIFEST
        manifest_path.parent.mkdir(parents=True)
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
        )

        def run_doctor():
            output = io.StringIO()

            def python_verify(source_arg, root_arg, version, expected=None, **kwargs):
                return global_readonly._python_verify(
                    source_arg, root_arg, version, expected, **kwargs,
                )

            verifier = (
                mock.patch("olympus.global_readonly._native_verify", side_effect=python_verify)
                if not sys.platform.startswith("linux") else contextlib.nullcontext()
            )
            with verifier:
                with contextlib.redirect_stdout(output):
                    code = main([
                        "--source", str(source), "doctor", "--scope", "global", "--json",
                    ])
            return code, json.loads(output.getvalue())

        def run_historical_list():
            output = io.StringIO()

            def python_verify(source_arg, root_arg, version, expected=None, **kwargs):
                return global_readonly._python_verify(
                    source_arg, root_arg, version, expected, **kwargs,
                )

            verifier = (
                mock.patch("olympus.global_readonly._native_verify", side_effect=python_verify)
                if not sys.platform.startswith("linux") else contextlib.nullcontext()
            )
            with verifier:
                with contextlib.redirect_stdout(output):
                    code = main([
                        "--source", str(source), "--json", "config", "list", "--scope", "global",
                    ])
            return code, json.loads(output.getvalue())

        before = self._tree_snapshot()
        code, diagnosis = run_doctor()
        self.assertEqual(0, code, diagnosis)
        self.assertEqual("ok", diagnosis["result"], diagnosis["issues"])
        self.assertEqual(
            "verified", diagnosis["data"]["harnesses"]["opencode"]["state"],
        )
        self.assertEqual(
            HISTORICAL_DOCTOR_COMMIT,
            diagnosis["data"]["harnesses"]["opencode"]["installed_from_commit"],
        )
        self.assertEqual(before, self._tree_snapshot())

        listing_code, listing = run_historical_list()
        self.assertEqual(0, listing_code, listing)
        self.assertEqual(
            {"atlas", "helios", "kael", "kovan", "nox", "talos", "thales", "vera", "veyra"},
            {row["role"] for row in listing["data"]["roles"]},
        )
        self.assertEqual(
            user_config.effective_roles(source, "global", allow_historical_roster=True),
            listing["data"]["roles"],
        )
        self.assertEqual(before, self._tree_snapshot())
        self.assertFalse(self.preferences.exists())

        authentic_manifest = manifest_path.read_bytes()
        for mutation, expected_message in (
            (lambda: manifest_path.unlink(), "No Olympus global OpenCode manifest exists."),
            (lambda: manifest_path.write_text(
                json.dumps({
                    **manifest,
                    "installed_from_commit": "0" * 40,
                }, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            ), "Historical doctor requires the exact pinned v0.15.5 manifest identity"),
        ):
            with self.subTest(expected_message=expected_message):
                mutation()
                denied_before = self._tree_snapshot()
                denied_code, denied_listing = run_historical_list()
                self.assertNotEqual(0, denied_code, denied_listing)
                self.assertEqual("blocked", denied_listing["result"])
                self.assertIn(expected_message, denied_listing["issues"][0]["message"])
                self.assertEqual(denied_before, self._tree_snapshot())
                self.assertFalse(self.preferences.exists())
                manifest_path.write_bytes(authentic_manifest)
        before = self._tree_snapshot()

        mutation_output = io.StringIO()
        with contextlib.redirect_stdout(mutation_output):
            mutation_code = main([
                "--source", str(source), "--json", "config", "set-max-parallel", "5",
            ])
        self.assertNotEqual(0, mutation_code, mutation_output.getvalue())
        self.assertEqual(before, self._tree_snapshot())
        self.assertFalse(self.preferences.exists())

        changed_source = self.sandbox / "v0.15.5-changed-roster"
        shutil.copytree(
            source, changed_source,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
        )
        models_path = changed_source / "olympus/core/models.toml"
        models_text = models_path.read_text(encoding="utf-8")
        pinned_thales = '[roles.thales]\nfamily = "sol"\neffort = "xhigh"'
        self.assertIn(pinned_thales, models_text)
        models_path.write_text(
            models_text.replace(pinned_thales, pinned_thales.replace('"xhigh"', '"high"'), 1),
            encoding="utf-8",
        )
        changed_output = io.StringIO()
        with contextlib.redirect_stdout(changed_output):
            changed_code = main([
                "--source", str(changed_source), "--json", "config", "list", "--scope", "global",
            ])
        changed_listing = json.loads(changed_output.getvalue())
        self.assertNotEqual(0, changed_code, changed_listing)
        self.assertIn(
            "Expected six canonical roles",
            changed_listing["issues"][0]["message"],
        )
        self.assertEqual(before, self._tree_snapshot())

        with self.assertRaises(global_readonly.GlobalFault):
            global_readonly._manifest(self.root, "opencode", None)

        for mutation, expected_issue in (
            (lambda value: value.update(installed_from_commit="0" * 40),
             "invalid_global_manifest"),
            (lambda value: next(
                item for item in value["managed_files"]
                if item["path"] == "agents/helios.md"
            ).update(path="agents/argus.md"), "unsupported_global_inventory"),
        ):
            with self.subTest(expected_issue=expected_issue):
                invalid = json.loads(json.dumps(manifest))
                mutation(invalid)
                manifest_path.write_text(
                    json.dumps(invalid, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
                )
                code, diagnosis = run_doctor()
                self.assertEqual(3, code, diagnosis)
                self.assertEqual("blocked", diagnosis["result"])
                self.assertEqual(expected_issue, diagnosis["issues"][0]["code"])

    def test_previous_default_agent_receipt_is_rejected_even_with_force_without_mutation(self):
        global_install.install(ROOT, version="local", commit="fixture-local")
        manifest_path = self.root / "olympus/orchestrator-install.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["default_agent_receipt"]["version"] = 0
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                 encoding="utf-8")
        before = self._tree_snapshot()
        guidance = "Olympus version that created this installation"

        for name, operation in (
            ("install", lambda: global_install.install(ROOT, version="local", commit="fixture-local")),
            ("force", lambda: global_install.update(
                ROOT, version="local", commit="fixture-local", force=True,
            )),
            ("uninstall", lambda: global_install.uninstall(ROOT)),
        ):
            with self.subTest(operation=name):
                with self.assertRaisesRegex(global_install.GlobalInstallError, guidance):
                    operation()
                self.assertEqual(before, self._tree_snapshot())

        expected = global_readonly._expected(
            ROOT, load_renderer(ROOT), ("opencode",), include_default_agent=True,
        )["opencode"]
        state, detail, issue, code = global_readonly._python_verify(
            ROOT, self.root, "local", expected,
        )
        self.assertEqual(("invalid_manifest", "invalid_global_manifest", 3),
                         (state, issue, code))
        self.assertIn(guidance, detail)
        self.assertEqual(before, self._tree_snapshot())

    def test_v010_version_is_rejected_with_current_inventory_and_receipt_before_mutations(self):
        before = self._tree_snapshot()
        guidance = "Olympus version that created this installation"
        with self.assertRaisesRegex(global_install.GlobalInstallError, "historically unsupported"):
            global_install.install(ROOT, version="v0.10.0", commit="old-source")
        self.assertFalse(self.root.exists())
        self.assertEqual(before, self._tree_snapshot())

        global_install.install(ROOT, version="local", commit="fixture-local")
        manifest_path = self.root / "olympus/orchestrator-install.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(9, len(manifest["managed_files"]))
        self.assertEqual(1, manifest["default_agent_receipt"]["version"])
        self.assertEqual("committed", manifest["default_agent_receipt"]["state"])
        manifest["installed_version"] = "v0.10.0"
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                 encoding="utf-8")
        before = self._tree_snapshot()

        for name, operation in (
            ("install", lambda: global_install.install(ROOT, version="local", commit="new")),
            ("update", lambda: global_install.update(ROOT, version="v1.0.0", commit="new")),
            ("force", lambda: global_install.update(
                ROOT, version="v1.0.0", commit="new", force=True,
            )),
            ("uninstall", lambda: global_install.uninstall(ROOT)),
            ("verify", lambda: global_install.verify(ROOT, version="v0.10.0")),
        ):
            with self.subTest(operation=name):
                with self.assertRaisesRegex(global_install.GlobalInstallError, guidance):
                    operation()
                self.assertEqual(before, self._tree_snapshot())

        expected = global_readonly._expected(
            ROOT, load_renderer(ROOT), ("opencode",), include_default_agent=True,
        )["opencode"]
        state, detail, issue, code = global_readonly._python_verify(
            ROOT, self.root, "v0.10.0", expected,
        )
        self.assertEqual(("unsupported_version", "unsupported_global_version", 3),
                         (state, issue, code))
        self.assertIn(guidance, detail)
        with self.assertRaisesRegex(global_readonly.GlobalFault, guidance):
            global_readonly._manifest(self.root, "opencode", None)
        self.assertEqual(before, self._tree_snapshot())

    def test_update_with_or_without_force_does_not_create_missing_global_root(self):
        before = self._tree_snapshot()
        self.assertFalse(self.root.exists())
        for force in (False, True):
            with self.subTest(force=force):
                with self.assertRaises(global_install.GlobalInstallError):
                    global_install.update(
                        ROOT, version="v1.0.0", commit="missing-root", force=force,
                    )
                self.assertFalse(self.root.exists())
                self.assertEqual(before, self._tree_snapshot())

    def test_existing_jsonc_splices_only_default_agent_and_restores_exact_bytes(self):
        self.root.mkdir()
        original = self._safe_user_config()
        (self.root / "opencode.jsonc").write_bytes(original)

        global_install.install(ROOT, version="local", commit="fixture-local")
        installed = (self.root / "opencode.jsonc").read_bytes()
        self.assertEqual(original.replace(b'"other"', b'"kael"', 1), installed)
        manifest = json.loads((self.root / "olympus/orchestrator-install.json").read_text(encoding="utf-8"))
        self.assertEqual(8, len(manifest["managed_files"]))
        self.assertNotIn("opencode.jsonc", {item["path"] for item in manifest["managed_files"]})
        self.assertIn(b"keep this comment and all unrelated preferences", installed)
        self.assertIn(b'"user_setting": {"theme": "dark",}', installed)
        self.assertEqual("verified", global_install.verify(ROOT, version="local").result)

        removed = global_install.uninstall(ROOT)
        self.assertEqual("committed", removed.result)
        self.assertEqual(original, (self.root / "opencode.jsonc").read_bytes())
        self.assertFalse((self.root / "olympus/orchestrator-install.json").exists())

    def test_prior_kael_restore_action_removes_field_and_rollback_keeps_original_bytes(self):
        self.root.mkdir()
        config_path = self.root / "opencode.jsonc"
        config_path.write_bytes(self._safe_user_config("other"))
        global_install.install(ROOT, version="local", commit="fixture-local")
        self._set_prior_kael_receipt()
        installed_bytes = config_path.read_bytes()

        global_install.uninstall(ROOT)
        self.assertEqual(global_install._splice_default_agent(installed_bytes, None),
                         config_path.read_bytes())
        self.assertNotIn(b'"default_agent"', config_path.read_bytes())

        self.root.mkdir(exist_ok=True)
        config_path.write_bytes(self._safe_user_config("other"))
        global_install.install(ROOT, version="local", commit="fixture-local")
        self._set_prior_kael_receipt()
        rollback_bytes = config_path.read_bytes()

        def interrupt_after_config_restore(path: Path):
            if Path(path) == self.root and b'"default_agent": "kael"' not in config_path.read_bytes():
                raise KeyboardInterrupt()

        with mock.patch("olympus.global_install.source_edit._sync_directory",
                        side_effect=interrupt_after_config_restore):
            with self.assertRaises(KeyboardInterrupt):
                global_install.uninstall(ROOT)
        self.assertNotIn(b'"default_agent"', config_path.read_bytes())
        self.assertTrue(config_apply_transaction.pending(self.root))
        recovered = global_install.recover(ROOT)
        self.assertEqual("rolled_back", recovered.result)
        self.assertEqual(rollback_bytes, config_path.read_bytes())
        self.assertIn(b'"default_agent": "kael"', config_path.read_bytes())

    def test_newer_staged_source_updates_manifest_last_and_same_version_mismatch_is_not_repaired(self):
        first = self._source("source-v1")
        second = self._source("source-v2", change_kael=True)
        global_install.install(first, version="v1.0.0", commit="source-one")
        before_kael = (self.root / "agents/kael.md").read_bytes()
        result = global_install.update(second, version="v1.1.0", commit="source-two")
        self.assertEqual("committed", result.result)
        after_kael = (self.root / "agents/kael.md").read_bytes()
        self.assertNotEqual(before_kael, after_kael)
        self.assertIn(b"openai/gpt-6.2-sol#high", after_kael)
        manifest = json.loads((self.root / "olympus/orchestrator-install.json").read_text(encoding="utf-8"))
        self.assertEqual(("v1.1.0", "source-two"),
                         (manifest["installed_version"], manifest["installed_from_commit"]))
        self.assertEqual("verified", global_install.verify(
            second, version="v1.1.0", commit="source-two",
        ).result)

        before = self._files()
        with self.assertRaisesRegex(global_install.GlobalInstallError, "Same-version"):
            global_install.update(first, version="v1.1.0", commit="changed-source")
        with self.assertRaisesRegex(global_install.GlobalInstallError, "downgrade"):
            global_install.update(first, version="v1.0.0", commit="source-one")
        self.assertEqual(before, self._files())

    def test_force_same_version_repairs_only_manifest_owned_files_and_preserves_user_config(self):
        self.root.mkdir()
        config_path = self.root / "opencode.jsonc"
        config_path.write_bytes(self._safe_user_config())
        global_install.install(ROOT, version="local", commit="fixture-local")
        if sys.platform.startswith("linux"):
            self._require_acl_free_fixture(self.root)

        user_config = config_path.read_bytes().replace(b'"theme": "dark"', b'"theme": "light"')
        config_path.write_bytes(user_config)
        managed = self.root / "agents/kael.md"
        if sys.platform.startswith("linux"):
            try:
                self.assertNotIn("system.posix_acl_access", os.listxattr(managed))
                self.assertNotIn("system.posix_acl_default", os.listxattr(self.root))
            except OSError as error:
                unsupported = {
                    getattr(errno, name, None) for name in ("ENOTSUP", "EOPNOTSUPP", "ENOSYS")
                } - {None}
                if error.errno in unsupported:
                    self.skipTest("mode-only force repair requires ACL-capable fixture storage")
                raise
        damaged = b"damaged managed resource\n"
        managed.write_bytes(damaged)
        missing = self.root / "plugins/olympus-activity/activity.ts"
        expected_missing = missing.read_bytes()
        missing.unlink()

        with self.assertRaisesRegex(global_install.GlobalInstallError, "drifted"):
            global_install.update(ROOT, version="local", commit="fixture-local")
        self.assertEqual(damaged, managed.read_bytes())
        self.assertFalse(missing.exists())

        real_replace = os.replace
        interrupted = False

        def interrupt_owned_replace(source, destination):
            nonlocal interrupted
            if Path(destination) == managed and not interrupted:
                interrupted = True
                raise OSError("fixture force-repair interruption")
            return real_replace(source, destination)

        with mock.patch("olympus.global_install.os.replace", side_effect=interrupt_owned_replace):
            with self.assertRaisesRegex(global_install.GlobalInstallError, "rollback was confirmed"):
                global_install.update(
                    ROOT, version="local", commit="fixture-local", force=True,
                )
        self.assertTrue(interrupted)
        self.assertEqual(damaged, managed.read_bytes())
        self.assertFalse(config_apply_transaction.pending(self.root))

        result = global_install.update(
            ROOT, version="local", commit="fixture-local", force=True,
        )
        self.assertEqual("committed", result.result)
        self.assertNotEqual(b"damaged managed resource\n", managed.read_bytes())
        self.assertEqual(expected_missing, missing.read_bytes())
        self.assertEqual(user_config, config_path.read_bytes())
        self.assertEqual("verified", global_install.verify(
            ROOT, version="local", commit="fixture-local",
        ).result)
        no_op = global_install.update(ROOT, version="local", commit="fixture-local", force=True)
        self.assertEqual(("no_changes", ()), (no_op.result, no_op.changed_paths))

    @unittest.skipUnless(sys.platform.startswith("linux"), "native POSIX ACL xattrs require Linux.")
    def test_force_acl_preflights_all_global_targets_before_any_write(self):
        self.root.mkdir()
        global_install.install(ROOT, version="local", commit="fixture-local")
        self._require_acl_free_fixture(self.root)
        earlier = self.root / "agents/kael.md"
        later = self.root / "agents/veyra.md"
        earlier.write_bytes(b"earlier managed drift\n")
        later.write_bytes(b"later managed drift\n")
        try:
            os.setxattr(later, "system.posix_acl_access", _extended_posix_acl_xattr())
        except OSError as error:
            unsupported = {
                getattr(errno, name, None) for name in ("ENOTSUP", "EOPNOTSUPP", "ENOSYS", "EPERM")
            } - {None}
            if error.errno in unsupported:
                self.skipTest("fixture storage/user cannot create POSIX access ACL xattrs")
            raise
        self.assertIn("system.posix_acl_access", os.listxattr(later))
        before = self._files()
        old_manifest = (self.root / global_readonly._MANIFEST).read_bytes()

        with self.assertRaisesRegex(global_install.GlobalInstallError, "access-ACL-bearing"):
            global_install.update(ROOT, version="local", commit="fixture-local", force=True)

        self.assertEqual(before, self._files())
        self.assertEqual(b"earlier managed drift\n", earlier.read_bytes())
        self.assertEqual(b"later managed drift\n", later.read_bytes())
        self.assertEqual(old_manifest, (self.root / global_readonly._MANIFEST).read_bytes())
        self.assertIn("system.posix_acl_access", os.listxattr(later))

    @unittest.skipUnless(sys.platform.startswith("linux"), "native POSIX ACL xattrs require Linux.")
    def test_force_rollback_preserves_journal_when_replaced_target_gains_acl(self):
        self.root.mkdir()
        global_install.install(ROOT, version="local", commit="fixture-local")
        self._require_acl_free_fixture(self.root)
        first = self.root / "agents/kael.md"
        second = self.root / "agents/veyra.md"
        first.write_bytes(b"first managed drift\n")
        second.write_bytes(b"second managed drift\n")
        real_replace = os.replace
        replaced = []

        def add_acl_then_interrupt(source, destination):
            target = Path(destination)
            if target == first:
                result = real_replace(source, destination)
                os.setxattr(target, "system.posix_acl_access", _extended_posix_acl_xattr())
                replaced.append(target)
                return result
            if target == second:
                raise OSError("fixture interruption after first global replacement")
            return real_replace(source, destination)

        with mock.patch(
            "olympus.global_install.os.replace", side_effect=add_acl_then_interrupt,
        ):
            with self.assertRaisesRegex(
                global_install.GlobalInstallError, "recovery is unconfirmed",
            ):
                global_install.update(
                    ROOT, version="local", commit="fixture-local", force=True,
                )

        self.assertEqual([first], replaced)
        self.assertNotEqual(b"first managed drift\n", first.read_bytes())
        self.assertEqual(b"second managed drift\n", second.read_bytes())
        self.assertIn("system.posix_acl_access", os.listxattr(first))
        self.assertTrue(config_apply_transaction.pending(self.root))

    @unittest.skipUnless(sys.platform.startswith("linux"), "native POSIX ACL xattrs require Linux.")
    def test_force_rejects_default_acl_on_global_staging_parent_before_write(self):
        self.root.mkdir()
        global_install.install(ROOT, version="local", commit="fixture-local")
        self._require_acl_free_fixture(self.root)
        earlier = self.root / "agents/kael.md"
        earlier.write_bytes(b"managed drift\n")
        try:
            os.setxattr(self.root, "system.posix_acl_default", _extended_posix_acl_xattr())
        except OSError as error:
            unsupported = {
                getattr(errno, name, None) for name in ("ENOTSUP", "EOPNOTSUPP", "ENOSYS", "EPERM")
            } - {None}
            if error.errno in unsupported:
                self.skipTest("fixture storage/user cannot create POSIX default ACL xattrs")
            raise
        self.assertIn("system.posix_acl_default", os.listxattr(self.root))
        before = self._files()
        old_manifest = (self.root / global_readonly._MANIFEST).read_bytes()

        with self.assertRaisesRegex(global_install.GlobalInstallError, "default-ACL-bearing"):
            global_install.update(ROOT, version="local", commit="fixture-local", force=True)

        self.assertEqual(before, self._files())
        self.assertEqual(b"managed drift\n", earlier.read_bytes())
        self.assertEqual(old_manifest, (self.root / global_readonly._MANIFEST).read_bytes())

    @unittest.skipUnless(sys.platform.startswith("linux"), "native POSIX ACL xattrs require Linux.")
    def test_force_acl_probe_errors_fail_closed_before_any_write(self):
        self.root.mkdir()
        global_install.install(ROOT, version="local", commit="fixture-local")
        managed = self.root / "agents/kael.md"
        managed.write_bytes(b"managed drift\n")
        before = self._files()
        unsupported = getattr(errno, "ENOTSUP", getattr(errno, "EOPNOTSUPP", 95))
        with mock.patch.object(
            global_install.os, "listxattr",
            side_effect=OSError(unsupported, "fixture unsupported ACL probe"),
            create=True,
        ):
            with self.assertRaisesRegex(
                global_install.GlobalInstallError, "Cannot establish Linux ACL state",
            ):
                global_install.update(ROOT, version="local", commit="fixture-local", force=True)
        self.assertEqual(before, self._files())
        self.assertEqual(b"managed drift\n", managed.read_bytes())

    def test_force_update_rejects_unowned_or_unsafe_owned_nodes(self):
        global_install.install(ROOT, version="local", commit="fixture-local")
        package_note = self.root / "user-owned-note"
        package_note.write_bytes(b"keep\n")
        before = package_note.read_bytes()
        global_install.update(ROOT, version="local", commit="fixture-local", force=True)
        self.assertEqual(before, package_note.read_bytes())
        package_note.unlink()

        managed = self.root / "agents/kael.md"
        outside = self.sandbox / "outside.txt"
        outside.write_bytes(b"outside\n")
        managed.unlink()
        managed.symlink_to(outside)
        with self.assertRaises(global_install.GlobalInstallError):
            global_install.update(ROOT, version="local", commit="fixture-local", force=True)
        self.assertTrue(managed.is_symlink())
        self.assertEqual(b"outside\n", outside.read_bytes())

    def test_user_default_change_or_deletion_survives_update_verify_drift_and_uninstall(self):
        first = self._source("preferences-v1")
        second = self._source("preferences-v2")
        self.root.mkdir(exist_ok=True)
        initial = self._safe_user_config()
        config_path = self.root / "opencode.jsonc"
        config_path.write_bytes(initial)
        global_install.install(first, version="v1.0.0", commit="source-one")

        user_choice = config_path.read_bytes().replace(b'"kael"', b'"manual-choice"', 1)
        config_path.write_bytes(user_choice)
        global_install.update(second, version="v1.1.0", commit="source-two")
        with self.assertRaises(global_install.GlobalInstallError):
            global_install.verify(second, version="v1.1.0", commit="source-two")
        global_install.uninstall(second)
        self.assertEqual(user_choice, config_path.read_bytes())

        self.root.mkdir(exist_ok=True)
        config_path = self.root / "opencode.jsonc"
        config_path.write_bytes(initial)
        global_install.install(first, version="v1.0.0", commit="source-one")
        config_path.unlink()
        global_install.update(second, version="v1.1.0", commit="source-two")
        with self.assertRaises(global_install.GlobalInstallError):
            global_install.verify(second, version="v1.1.0", commit="source-two")
        global_install.uninstall(second)
        self.assertFalse(config_path.exists())

    def test_collisions_unsafe_configs_and_foreign_pending_state_fail_closed(self):
        self.root.mkdir()
        collision = self.root / "agents/kael.md"
        collision.parent.mkdir()
        collision.write_bytes(b"user-owned collision\n")
        with self.assertRaisesRegex(global_install.GlobalInstallError, "Unowned global destination"):
            global_install.install(ROOT)
        self.assertEqual(b"user-owned collision\n", collision.read_bytes())
        self.assertFalse((self.root / "olympus/orchestrator-install.json").exists())

        shutil.rmtree(self.root / "agents")
        (self.root / "opencode.json").write_bytes(self._safe_user_config())
        (self.root / "opencode.jsonc").write_bytes(self._safe_user_config())
        with self.assertRaisesRegex(global_install.GlobalInstallError, "Both OpenCode"):
            global_install.install(ROOT)

        (self.root / "opencode.json").unlink()
        (self.root / "opencode.jsonc").unlink()
        foreign = self.root / ".olympus-cli-config-apply"
        foreign.mkdir()
        (foreign / "foreign-note").write_bytes(b"preserve\n")
        with self.assertRaisesRegex(global_install.GlobalInstallError, "pending"):
            global_install.verify(ROOT)
        expected = global_readonly._expected(
            ROOT, load_renderer(ROOT), ("opencode",), include_default_agent=True,
        )["opencode"]
        state, _, issue, code = global_readonly._python_verify(ROOT, self.root, "local", expected)
        self.assertEqual(("recovery_pending", "global_apply_recovery_pending", 3),
                         (state, issue, code))
        lock = source_edit._acquire_lock(self.root, create=True)
        source_edit._release_lock(lock)
        with self.assertRaises(global_install.GlobalInstallError):
            global_install.recover(ROOT)
        self.assertEqual(b"preserve\n", (foreign / "foreign-note").read_bytes())

    def test_pending_manifest_receipt_blocks_all_lifecycle_mutations(self):
        global_install.install(ROOT, version="local", commit="fixture-local")
        manifest_path = self.root / "olympus/orchestrator-install.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["default_agent_receipt"]["state"] = "pending_set"
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                 encoding="utf-8")
        before = self._files()
        expected = global_readonly._expected(
            ROOT, load_renderer(ROOT), ("opencode",), include_default_agent=True,
        )["opencode"]
        state, _, issue, code = global_readonly._python_verify(
            ROOT, self.root, "local", expected,
        )
        self.assertEqual(("recovery_pending", "global_default_agent_recovery_pending", 3),
                         (state, issue, code))

        for operation in (
            lambda: global_install.install(ROOT, version="local", commit="fixture-local"),
            lambda: global_install.update(ROOT, version="v1.0.0", commit="next"),
            lambda: global_install.uninstall(ROOT),
        ):
            with self.assertRaisesRegex(global_install.GlobalInstallError, "pending_set"):
                operation()
        self.assertEqual(before, self._files())

    def test_noop_reuses_existing_lock_and_missing_lock_is_never_created(self):
        global_install.install(ROOT, version="local", commit="fixture-local")
        lock_path = self.root / source_edit._LOCK_NAME
        self.assertTrue(lock_path.is_file())
        before = self._files()
        acquire = source_edit._acquire_lock
        with mock.patch("olympus.global_install.source_edit._acquire_lock", wraps=acquire) as mocked:
            commit = global_install._commit
            with mock.patch("olympus.global_install._commit", wraps=commit) as committed:
                self.assertEqual("no_changes", global_install.install(
                    ROOT, version="local", commit="fixture-local",
                ).result)
            committed.assert_called_once()
        self.assertTrue(any(call.kwargs.get("create") is False for call in mocked.call_args_list))
        self.assertEqual(before, self._files())

        lock_path.unlink()
        before = self._files()
        with self.assertRaisesRegex(global_install.GlobalInstallError, "no stable writer lock"):
            global_install.install(ROOT, version="local", commit="fixture-local")
        self.assertFalse(lock_path.exists())
        self.assertEqual(before, self._files())

    def test_missing_lock_still_checks_root_identity_on_both_sides(self):
        self.root.mkdir()
        identity = (self.root.stat().st_dev, self.root.stat().st_ino)
        verify = global_install._verify_root
        with mock.patch("olympus.global_install._verify_root", wraps=verify) as checked:
            self.assertIsNone(global_install._existing_lock(self.root, identity))
        self.assertEqual(2, checked.call_count)

    def test_absent_uninstall_noop_does_not_create_a_lock(self):
        self.root.mkdir()
        before = self._files()
        self.assertEqual("no_changes", global_install.uninstall(ROOT).result)
        self.assertEqual(before, self._files())
        self.assertFalse((self.root / source_edit._LOCK_NAME).exists())

    def test_uninstall_without_manifest_fails_closed_on_pending_scratch_and_bad_locks(self):
        self.root.mkdir()
        scratch = self.root / ".olympus-cli-config-apply"
        scratch.mkdir()
        note = scratch / "foreign-note"
        note.write_bytes(b"preserve\n")
        lock_path = self.root / source_edit._LOCK_NAME
        before = self._files()

        with self.assertRaisesRegex(global_install.GlobalInstallError, "no stable writer lock"):
            global_install.uninstall(ROOT)
        self.assertEqual(before, self._files())
        self.assertFalse(lock_path.exists())

        lock_path.mkdir()
        before = self._files()
        with self.assertRaisesRegex(global_install.GlobalInstallError, "existing stable global writer lock"):
            global_install.uninstall(ROOT)
        self.assertEqual(before, self._files())
        lock_path.rmdir()

        stable_lock = source_edit._acquire_lock(self.root, create=True)
        source_edit._release_lock(stable_lock)
        before = self._files()
        with self.assertRaisesRegex(global_install.GlobalInstallError, "pending"):
            global_install.uninstall(ROOT)
        self.assertEqual(before, self._files())

        shutil.rmtree(scratch)
        before = self._files()
        commit = global_install._commit
        with mock.patch("olympus.global_install._commit", wraps=commit) as committed:
            self.assertEqual("no_changes", global_install.uninstall(ROOT).result)
        committed.assert_called_once()
        self.assertEqual(before, self._files())

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux removal isolation")
    def test_removal_preserves_substitution_after_last_target_read(self):
        self._reset_source()
        target = self.root / "agents/atlas.md"
        replacement = self.root / "personal"
        replacement.write_bytes(b"unmanaged")
        original = replacement.stat()
        ensure = global_install._ensure_parent
        read = global_install._read
        ready = False

        def before_change(root, relative, *args):
            nonlocal ready
            ensure(root, relative, *args)
            ready = root / relative == target

        def after_read(root, relative):
            nonlocal ready
            result = read(root, relative)
            if ready and root / relative == target:
                ready = False
                replacement.replace(target)
            return result

        with mock.patch.object(global_install, "_ensure_parent", before_change), \
                mock.patch.object(global_install, "_read", after_read):
            with self.assertRaises(global_install.GlobalInstallError):
                global_install.uninstall(ROOT, version="local", commit="fixture-local")
        self.assertTrue(os.path.samestat(original, target.stat()))
        self.assertEqual(b"unmanaged", target.read_bytes())
        self.assertTrue(config_apply_transaction.pending(self.root))

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux removal isolation")
    def test_removal_capture_restores_foreign_inode_even_with_identical_bytes(self):
        self._reset_source()
        target = self.root / "agents/atlas.md"
        foreign = self.root / "personal"
        shutil.copyfile(target, foreign)
        original = foreign.stat()
        move = global_install._rename_noreplace

        def swap(src, name, dst, held):
            if name == target.name and held.startswith("removed-"):
                foreign.replace(target)
            move(src, name, dst, held)

        with mock.patch.object(global_install, "_rename_noreplace", swap):
            with self.assertRaises(global_install.GlobalInstallError):
                global_install.uninstall(ROOT, version="local", commit="fixture-local")
        self.assertTrue(os.path.samestat(original, target.stat()))
        self.assertFalse(config_apply_transaction.pending(self.root))

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux removal isolation")
    def test_removal_capture_preserves_both_entries_if_restore_is_occupied(self):
        self._reset_source()
        target = self.root / "agents/atlas.md"
        foreign = self.root / "personal"
        foreign.write_bytes(b"first writer")
        original = foreign.stat()
        move = global_install._rename_noreplace

        def swap(src, name, dst, held):
            if name == target.name and held.startswith("removed-"):
                foreign.replace(target)
                move(src, name, dst, held)
                target.write_bytes(b"second writer")
            else:
                move(src, name, dst, held)

        with mock.patch.object(global_install, "_rename_noreplace", swap):
            with self.assertRaises(global_install.GlobalInstallError):
                global_install.uninstall(ROOT, version="local", commit="fixture-local")
        with self.assertRaises(global_install.GlobalInstallError):
            global_install.recover(ROOT)
        self.assertEqual(b"second writer", target.read_bytes())
        held, = (self.root / global_install._SCRATCH).glob("removed-*")
        self.assertTrue(os.path.samestat(original, held.stat()))
        self.assertEqual(b"first writer", held.read_bytes())

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux removal isolation")
    def test_removal_interruption_after_capture_rolls_back(self):
        self._reset_source()
        target = self.root / "agents/atlas.md"
        before = target.read_bytes()
        move = global_install._rename_noreplace

        def stop(src, name, dst, held):
            move(src, name, dst, held)
            if name == target.name and held.startswith("removed-"):
                raise KeyboardInterrupt()

        with mock.patch.object(global_install, "_rename_noreplace", stop):
            with self.assertRaises(KeyboardInterrupt):
                global_install.uninstall(ROOT, version="local", commit="fixture-local")
        self.assertFalse(target.exists())
        self.assertEqual("rolled_back", config_apply_transaction.recover_global(
            self.root, ROOT, load_renderer=load_renderer))
        self.assertEqual(before, target.read_bytes())
        self.assertEqual("no_changes", global_install.recover(ROOT).result)
        self.assertFalse(list(self.root.glob(".olympus-lifecycle-*")))

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux removal isolation")
    def test_removal_cleanup_restores_substituted_private_evidence(self):
        self._reset_source()
        move = global_install._rename_noreplace
        foreign = self.root / "personal"
        foreign.write_bytes(b"foreign evidence")
        original = foreign.stat()

        def swap(src, name, dst, held):
            if name == global_install._RECORD and held.startswith(".removing-"):
                os.replace(foreign, name, dst_dir_fd=src)
            move(src, name, dst, held)

        with mock.patch.object(global_install, "_rename_noreplace", swap):
            with self.assertRaises(global_install.GlobalInstallError):
                global_install.uninstall(ROOT, version="local", commit="fixture-local")
        retired, = self.root.glob(".olympus-lifecycle-*")
        saved = retired / global_install._RECORD
        self.assertTrue(os.path.samestat(original, saved.stat()))
        self.assertEqual(b"foreign evidence", saved.read_bytes())
        self.assertFalse(config_apply_transaction.pending(self.root))

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux removal isolation")
    def test_removal_interrupted_substitution_preserves_unverified_inode(self):
        self._reset_source()
        target = self.root / "agents/atlas.md"
        foreign = self.root / "personal"
        shutil.copy2(target, foreign)
        original = foreign.stat()
        move = global_install._rename_noreplace

        def interrupt(src, name, dst, held):
            if name == target.name and held.startswith("removed-"):
                foreign.replace(target)
                move(src, name, dst, held)
                raise KeyboardInterrupt()
            move(src, name, dst, held)

        with mock.patch.object(global_install, "_rename_noreplace", interrupt):
            with self.assertRaises(KeyboardInterrupt):
                global_install.uninstall(ROOT, version="local", commit="fixture-local")
        with self.assertRaisesRegex(global_install.GlobalInstallError, "identity changed"):
            global_install.recover(ROOT)
        held, = (self.root / global_install._SCRATCH).glob("removed-*")
        self.assertTrue(os.path.samestat(original, held.stat()))
        self.assertTrue(config_apply_transaction.pending(self.root))

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux removal isolation")
    def test_removal_rollback_preserves_reoccupied_path_after_interruption(self):
        target = self.root / "agents/atlas.md"
        move = global_install._rename_noreplace

        def stop_after_publish(src, name, dst, destination):
            move(src, name, dst, destination)
            if destination == target.name:
                raise KeyboardInterrupt()

        with mock.patch.object(global_install, "_rename_noreplace", stop_after_publish):
            with self.assertRaises(KeyboardInterrupt):
                global_install.install(ROOT, version="local", commit="fixture-local")
        before = target.read_bytes()
        mode = stat.S_IMODE(target.stat().st_mode)

        def stop_rollback(src, name, dst, destination):
            move(src, name, dst, destination)
            if name == target.name and destination.startswith("removed-"):
                raise KeyboardInterrupt()

        with mock.patch.object(global_install, "_rename_noreplace", stop_rollback):
            with self.assertRaises(KeyboardInterrupt):
                global_install.recover(ROOT)
        target.write_bytes(before)
        target.chmod(mode)
        replacement = target.stat()
        with self.assertRaisesRegex(global_install.GlobalInstallError, "occupied again"):
            global_install.recover(ROOT)
        self.assertTrue(os.path.samestat(replacement, target.stat()))
        self.assertTrue(config_apply_transaction.pending(self.root))
        target.rename(self.root / "preserved")
        self.assertEqual("rolled_back", global_install.recover(ROOT).result)
        self.assertEqual(before, (self.root / "preserved").read_bytes())

    def _interrupt_journal_boundary(self, *, committed):
        self.root.mkdir()
        foreign = self.root / "personal.txt"
        foreign.write_bytes(b"untouched")
        make_directory = source_edit._make_directory
        safe_remove = global_install._safe_remove

        def after_mkdir(path, *args, **kwargs):
            make_directory(path, *args, **kwargs)
            if path.parent == self.root:
                raise KeyboardInterrupt()

        def after_remove(root, relative, *args, **kwargs):
            safe_remove(root, relative, *args, **kwargs)
            if Path(relative).name == global_install._RECORD:
                raise KeyboardInterrupt()

        hook = (mock.patch.object(global_install, "_safe_remove", after_remove) if committed
                else mock.patch.object(source_edit, "_make_directory", after_mkdir))
        with hook, self.assertRaises(KeyboardInterrupt):
            global_install.install(ROOT, version="local", commit="fixture-local")
        manifest = self.root / "olympus/orchestrator-install.json"
        self.assertEqual(manifest.exists(), committed)
        for _ in range(2):
            self.assertEqual("no_changes", config_apply_transaction.recover_global(
                self.root, ROOT, load_renderer=load_renderer))
            self.assertFalse(config_apply_transaction.pending(self.root))
        result = global_install.install(ROOT, version="local", commit="fixture-local")
        self.assertEqual("no_changes" if committed else "committed", result.result)
        self.assertEqual(foreign.read_bytes(), b"untouched")

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux lifecycle recovery")
    def test_journal_boundary_after_directory_creation(self):
        self._interrupt_journal_boundary(committed=False)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux lifecycle recovery")
    def test_journal_boundary_after_committed_record_removal(self):
        self._interrupt_journal_boundary(committed=True)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux lifecycle recovery")
    def test_journal_boundary_publication_preserves_foreign_empty_directory(self):
        active = self.root / global_install._SCRATCH
        move = global_install._move_journal
        foreign = None

        def occupy_destination(source, destination, *args):
            nonlocal foreign
            self.assertEqual(destination, active)
            active.mkdir()
            foreign = active.stat()
            move(source, destination, *args)

        with mock.patch.object(global_install, "_move_journal", occupy_destination):
            with self.assertRaises(global_install.GlobalInstallError):
                global_install.install(ROOT, version="local", commit="fixture-local")
        self.assertTrue(os.path.samestat(foreign, active.stat()))
        self.assertEqual([], list(active.iterdir()))
        with self.assertRaises(config_apply_transaction.TransactionError):
            config_apply_transaction.recover_global(self.root, ROOT, load_renderer=load_renderer)
        self.assertTrue(os.path.samestat(foreign, active.stat()))
        self.assertFalse((self.root / "olympus/orchestrator-install.json").exists())

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux lifecycle recovery")
    def test_journal_boundary_interrupted_update_before_retirement(self):
        first = self._source("source-v1")
        second = self._source("source-v2", change_kael=True)
        global_install.install(first, version="v1.0.0", commit="source-one")
        move = global_install._move_journal

        def interrupt_retirement(source, destination, *args):
            if source == self.root / global_install._SCRATCH:
                raise KeyboardInterrupt()
            move(source, destination, *args)

        with mock.patch.object(global_install, "_move_journal", interrupt_retirement):
            with self.assertRaises(KeyboardInterrupt):
                global_install.update(second, version="v1.1.0", commit="source-two")
        self.assertTrue(config_apply_transaction.pending(self.root))
        self.assertEqual("committed_cleanup", config_apply_transaction.recover_global(
            self.root, second, load_renderer=load_renderer))
        self.assertEqual("verified", global_install.verify(
            second, version="v1.1.0", commit="source-two").result)
        self.assertEqual("no_changes", global_install.recover(second).result)
        self.assertFalse(list(self.root.glob(".olympus-lifecycle-*")))

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux lifecycle recovery")
    def test_journal_boundary_after_retirement_leaves_only_private_evidence(self):
        self._reset_source()
        lock = self.root / source_edit._LOCK_NAME
        original_lock = lock.stat()
        foreign = self.root / ".olympus-lifecycle-foreign"
        foreign.mkdir()
        (foreign / "personal").write_bytes(b"keep")
        move = global_install._move_journal

        def interrupt_after_move(source, destination, *args):
            move(source, destination, *args)
            if source == self.root / global_install._SCRATCH:
                raise KeyboardInterrupt()

        with mock.patch.object(global_install, "_move_journal", interrupt_after_move):
            with self.assertRaises(KeyboardInterrupt):
                global_install.uninstall(ROOT, version="local", commit="fixture-local")
        retired, = set(self.root.glob(".olympus-lifecycle-*")) - {foreign}
        self.assertEqual(0, retired.stat().st_mode & 0o077)
        record = json.loads((retired / global_install._RECORD).read_bytes())
        self.assertEqual("COMMITTED", record["state"])
        self.assertEqual(retired.stat().st_ino, record["scratch_identity"]["st_ino"])
        self.assertFalse(config_apply_transaction.pending(self.root))
        for _ in range(2):
            self.assertEqual("no_changes", config_apply_transaction.recover_global(
                self.root, ROOT, load_renderer=load_renderer))
        self.assertEqual("no_changes", global_install.uninstall(
            ROOT, version="local", commit="fixture-local").result)
        self.assertTrue(os.path.samestat(original_lock, lock.stat()))
        self.assertEqual(b"keep", (foreign / "personal").read_bytes())
        self.assertEqual(self._safe_user_config(), (self.root / "opencode.jsonc").read_bytes())

    def test_interrupted_first_publish_recovers_to_the_old_state(self):
        original_sync = source_edit._sync_directory
        interrupted = False

        def stop_after_first_published_file(path: Path):
            nonlocal interrupted
            if Path(path) == self.root / "agents" and not interrupted:
                interrupted = True
                raise KeyboardInterrupt()
            original_sync(path)

        with mock.patch("olympus.global_install.source_edit._sync_directory",
                        side_effect=stop_after_first_published_file):
            with self.assertRaises(KeyboardInterrupt):
                global_install.install(ROOT, version="local", commit="fixture-local")
        self.assertTrue((self.root / ".olympus-cli-config-apply").exists())
        self.assertTrue(config_apply_transaction.pending(self.root))
        self.assertTrue((self.root / "agents/atlas.md").exists())

        if sys.platform.startswith("linux"):
            outcome = config_apply_transaction.recover_global(
                self.root, ROOT, load_renderer=load_renderer,
            )
        else:
            outcome = global_install.recover(ROOT).result
        self.assertEqual("rolled_back", outcome)
        self.assertFalse((self.root / "agents/atlas.md").exists())
        self.assertFalse((self.root / "olympus/orchestrator-install.json").exists())
        self.assertFalse((self.root / ".olympus-cli-config-apply").exists())
        self.assertFalse(config_apply_transaction.pending(self.root))

    def test_preparing_journal_with_existing_config_recovers_without_user_byte_changes(self):
        self.root.mkdir()
        original = self._safe_user_config()
        (self.root / "opencode.jsonc").write_bytes(original)
        make_directory = source_edit._make_directory

        def interrupt_before_staging(path, *args, **kwargs):
            if Path(path) == self.root / ".olympus-cli-config-apply/backups":
                raise KeyboardInterrupt()
            return make_directory(path, *args, **kwargs)

        with mock.patch("olympus.global_install.source_edit._make_directory",
                        side_effect=interrupt_before_staging):
            with self.assertRaises(KeyboardInterrupt):
                global_install.install(ROOT, version="local", commit="fixture-local")
        self.assertTrue((self.root / ".olympus-cli-config-apply/record.json").exists())

        outcome = global_install.recover(ROOT)
        self.assertEqual("discarded_incomplete_prepare", outcome.result)
        self.assertEqual(original, (self.root / "opencode.jsonc").read_bytes())
        self.assertFalse((self.root / "olympus/orchestrator-install.json").exists())
        self.assertFalse((self.root / ".olympus-cli-config-apply").exists())

    def test_recovery_preserves_foreign_bytes_and_pending_evidence(self):
        original_sync = source_edit._sync_directory
        interrupted = False

        def stop_after_first_published_file(path: Path):
            nonlocal interrupted
            if Path(path) == self.root / "agents" and not interrupted:
                interrupted = True
                raise KeyboardInterrupt()
            original_sync(path)

        with mock.patch("olympus.global_install.source_edit._sync_directory",
                        side_effect=stop_after_first_published_file):
            with self.assertRaises(KeyboardInterrupt):
                global_install.install(ROOT, version="local", commit="fixture-local")
        target = self.root / "agents/atlas.md"
        target.write_bytes(b"changed outside the pending lifecycle\n")
        before = self._files()

        with self.assertRaisesRegex(global_install.GlobalInstallError, "preserve"):
            global_install.recover(ROOT)
        self.assertEqual(before, self._files())
        self.assertTrue((self.root / ".olympus-cli-config-apply/record.json").exists())

    def test_linux_user_config_ignores_inherited_appdata(self):
        values = {
            "APPDATA": str(self.sandbox / "appdata"),
            "XDG_CONFIG_HOME": str(self.sandbox / "xdg"),
            "HOME": str(self.sandbox / "home"),
            "USERPROFILE": str(self.sandbox / "profile"),
        }
        with mock.patch.dict(os.environ, values, clear=True):
            expected = (Path(values["APPDATA"]) / "Olympus/config.json" if os.name == "nt"
                        else Path(values["XDG_CONFIG_HOME"]) / "olympus/config.json")
            self.assertEqual(expected, user_config.config_path())

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux directory-descriptor checks require Linux.")
    def test_linux_root_walk_uses_no_follow_directory_descriptors(self):
        target = self.sandbox / "secure-parent" / "opencode"
        real_open = os.open
        real_mkdir = os.mkdir
        with mock.patch("olympus.global_readonly.os.open", wraps=real_open) as opened:
            with mock.patch("olympus.global_readonly.os.mkdir", wraps=real_mkdir) as made:
                result_path, identity = global_readonly._ensure_linux_directory(target, create=True)
        self.assertEqual(target, result_path)
        self.assertTrue(target.is_dir())
        self.assertEqual(identity, (target.stat().st_dev, target.stat().st_ino))
        flags = [call.args[1] for call in opened.call_args_list]
        self.assertTrue(flags)
        self.assertTrue(all(flag & os.O_DIRECTORY and flag & os.O_NOFOLLOW for flag in flags))
        self.assertTrue(made.call_args_list)
        self.assertTrue(all(isinstance(call.args[0], str) and "dir_fd" in call.kwargs
                            for call in made.call_args_list))
        before = sorted(item.name for item in target.parent.iterdir())
        global_readonly._verify_linux_directory(target, identity)
        self.assertEqual(before, sorted(item.name for item in target.parent.iterdir()))
        with self.assertRaises(global_readonly.GlobalFault):
            global_readonly._verify_linux_directory(target, (identity[0], identity[1] + 1))

    @unittest.skipUnless(sys.platform.startswith("linux") and os.geteuid() != 0, "Requires a non-root Linux user.")
    def test_group_writable_root_is_named_by_full_path_with_fix(self):
        self.root.mkdir()
        self.root.chmod(0o775)
        with self.assertRaises(global_readonly.GlobalFault) as raised:
            global_readonly._ensure_linux_directory(self.root, create=False)
        self.assertEqual("unsafe_global_root", raised.exception.reason)
        self.assertIn(f"writable by other users: {self.root};", str(raised.exception))
        self.assertIn("for your use only", str(raised.exception))
        self.assertIn("chmod go-w", str(raised.exception))
        with self.assertRaisesRegex(global_install.GlobalInstallError, re.escape(str(self.root))):
            global_install.install(ROOT, version="local", commit="fixture-local")
        self.assertEqual([], list(self.root.iterdir()))

    @unittest.skipUnless(sys.platform.startswith("linux") and os.geteuid() != 0, "Requires a non-root Linux user.")
    def test_writable_parent_is_named_without_suggesting_permission_changes(self):
        parent = self.sandbox / "shared"
        parent.mkdir()
        parent.chmod(0o775)
        target = parent / "opencode"
        with self.assertRaises(global_readonly.GlobalFault) as raised:
            global_readonly._ensure_linux_directory(target, create=True)
        self.assertEqual("unsafe_global_root", raised.exception.reason)
        self.assertIn(str(parent), str(raised.exception))
        self.assertNotIn("chmod", str(raised.exception))
        self.assertFalse(target.exists())

    @unittest.skipUnless(sys.platform.startswith("linux") and os.geteuid() != 0, "Requires a non-root Linux user.")
    def test_shared_root_never_suggests_chmod(self):
        parent = self.sandbox / "config"
        target = parent / "opencode"
        target.mkdir(parents=True)
        for parent_mode, mode in ((0o700, 0o1777), (0o700, 0o2775), (0o755, 0o775)):
            with self.subTest(parent_mode=oct(parent_mode), mode=oct(mode)):
                parent.chmod(parent_mode)
                target.chmod(mode)
                with self.assertRaises(global_readonly.GlobalFault) as raised:
                    global_readonly._ensure_linux_directory(target, create=False)
                self.assertIn(str(target), str(raised.exception))
                self.assertNotIn("chmod", str(raised.exception))
                self.assertEqual(mode, stat.S_IMODE(target.stat().st_mode))

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux directory-permission checks require Linux.")
    def test_root_user_never_gets_chmod_advice_for_shared_tmp(self):
        shared = os.stat_result((stat.S_IFDIR | 0o1777, 1, 1, 1, 0, 0, 0, 0, 0, 0))
        target = Path("/") / self.sandbox.name
        with (mock.patch.object(global_readonly, "_root", return_value=target),
              mock.patch.object(os, "geteuid", return_value=0),
              mock.patch.object(os, "stat", return_value=shared)):
            with self.assertRaises(global_readonly.GlobalFault) as raised:
                global_readonly._ensure_linux_directory(target, create=False)
        self.assertIn(str(target), str(raised.exception))
        self.assertNotIn("chmod", str(raised.exception))

    @unittest.skipUnless(sys.platform.startswith("linux"), "Global setter root checks require Linux.")
    def test_global_setters_use_the_secure_root_helper_on_fixture_only_paths(self):
        ensure = global_readonly._ensure_linux_directory
        with mock.patch("olympus.global_readonly._ensure_linux_directory", wraps=ensure) as secured:
            override_path, applied = user_config.set_override(ROOT, "kael", "effort", "high")
            children_path, updated = user_config.set_max_children(ROOT, 3)
        self.assertEqual(user_config.config_path(), override_path)
        self.assertEqual(user_config.config_path(), children_path)
        self.assertFalse(applied)
        self.assertFalse(updated)
        self.assertGreaterEqual(
            sum(call.kwargs.get("create") is True for call in secured.call_args_list), 2,
        )
        self.assertTrue((self.root / source_edit._LOCK_NAME).is_file())
        self.assertFalse((self.root / ".olympus-cli-config-apply").exists())

    @unittest.skipUnless(sys.platform.startswith("linux"), "Directory durability checks require Linux.")
    def test_standalone_preferences_do_not_return_success_when_parent_sync_fails(self):
        settings = self.preferences
        real_fsync = os.fsync
        failed_syncs = []

        def fail_preferences_directory(descriptor):
            metadata = os.fstat(descriptor)
            try:
                parent = settings.parent.stat()
            except FileNotFoundError:
                parent = None
            if (parent is not None and stat.S_ISDIR(metadata.st_mode)
                    and (metadata.st_dev, metadata.st_ino) == (parent.st_dev, parent.st_ino)
                    and settings.exists()):
                failed_syncs.append((metadata.st_dev, metadata.st_ino))
                raise OSError(errno.EIO, "injected preferences-directory sync failure")
            real_fsync(descriptor)

        with mock.patch("os.fsync", side_effect=fail_preferences_directory):
            with self.assertRaises(OSError):
                user_config.set_override(ROOT, "kovan", "effort", "max")

        self.assertTrue(failed_syncs, "the published preference parent must be synchronized before success")
        self.assertEqual(
            {"schema_version": 1, "overrides": {"kovan": {"effort": "max"}}},
            json.loads(settings.read_text(encoding="utf-8")),
        )

    @unittest.skipUnless(sys.platform.startswith("linux"), "Directory durability checks require Linux.")
    def test_transactional_preferences_keep_recovery_evidence_after_parent_sync_failure(self):
        global_install.install(ROOT, version="local", commit="fixture-local")
        settings = self.preferences
        real_fsync = os.fsync
        failed_syncs = []

        def fail_preferences_directory(descriptor):
            metadata = os.fstat(descriptor)
            try:
                parent = settings.parent.stat()
            except FileNotFoundError:
                parent = None
            if (parent is not None and stat.S_ISDIR(metadata.st_mode)
                    and (metadata.st_dev, metadata.st_ino) == (parent.st_dev, parent.st_ino)
                    and settings.exists()):
                failed_syncs.append((metadata.st_dev, metadata.st_ino))
                raise OSError(errno.EIO, "injected preferences-directory sync failure")
            real_fsync(descriptor)

        with mock.patch("os.fsync", side_effect=fail_preferences_directory):
            with self.assertRaises(user_config.UserConfigError):
                user_config.set_override(ROOT, "kovan", "effort", "max")

        self.assertTrue(failed_syncs, "the preference namespace barrier must be attempted after replacement")
        record_path = self.root / ".olympus-cli-config-apply/record.json"
        self.assertTrue(record_path.is_file())
        self.assertEqual("PREPARED", json.loads(record_path.read_bytes())["state"])
        self.assertEqual(
            {"schema_version": 1, "overrides": {"kovan": {"effort": "max"}}},
            json.loads(settings.read_text(encoding="utf-8")),
        )
        self.assertEqual(
            "committed_cleanup",
            config_apply_transaction.recover_global(self.root, ROOT, load_renderer=load_renderer),
        )
        self.assertFalse((self.root / ".olympus-cli-config-apply").exists())

    @unittest.skipUnless(sys.platform.startswith("linux"), "Directory durability checks require Linux.")
    def test_committed_record_sync_failure_is_unconfirmed_and_recoverable(self):
        global_install.install(ROOT, version="local", commit="fixture-local")
        settings = self.preferences
        scratch = self.root / ".olympus-cli-config-apply"
        real_fsync = os.fsync
        failed_syncs = []

        def fail_committed_record_directory(descriptor):
            metadata = os.fstat(descriptor)
            record_path = scratch / "record.json"
            if (stat.S_ISDIR(metadata.st_mode) and record_path.is_file()
                    and (metadata.st_dev, metadata.st_ino)
                    == (scratch.stat().st_dev, scratch.stat().st_ino)):
                record = json.loads(record_path.read_bytes())
                if record.get("state") == "COMMITTED":
                    failed_syncs.append((metadata.st_dev, metadata.st_ino))
                    raise OSError(errno.EIO, "injected COMMITTED journal-directory sync failure")
            real_fsync(descriptor)

        with mock.patch("os.fsync", side_effect=fail_committed_record_directory):
            with self.assertRaisesRegex(user_config.UserConfigError, "COMMITTED record.*preserve recovery evidence"):
                user_config.set_override(ROOT, "kovan", "effort", "max")

        self.assertTrue(failed_syncs, "COMMITTED must be directory-synchronized before success")
        record = json.loads((scratch / "record.json").read_bytes())
        self.assertEqual("COMMITTED", record["state"])
        self.assertEqual(
            {"schema_version": 1, "overrides": {"kovan": {"effort": "max"}}},
            json.loads(settings.read_text(encoding="utf-8")),
        )
        self.assertEqual(
            "committed_cleanup",
            config_apply_transaction.recover_global(self.root, ROOT, load_renderer=load_renderer),
        )
        self.assertFalse(scratch.exists())

    @unittest.skipUnless(sys.platform.startswith("linux"), "Directory durability checks require Linux.")
    def test_record_removal_sync_failure_restores_committed_recovery_journal(self):
        global_install.install(ROOT, version="local", commit="fixture-local")
        settings = self.preferences
        scratch = self.root / ".olympus-cli-config-apply"
        record_path = scratch / "record.json"
        real_sync = config_apply_transaction._settings_sync_directory
        observed_committed = []
        failed_syncs = []

        def fail_after_record_removal(path, expected_identity=None):
            if Path(path) == scratch:
                if record_path.is_file():
                    record = json.loads(record_path.read_bytes())
                    if record.get("state") == "COMMITTED":
                        observed_committed.append(True)
                elif observed_committed and not failed_syncs:
                    failed_syncs.append(path)
                    raise OSError(errno.EIO, "injected final journal-removal sync failure")
            real_sync(path, expected_identity)

        with mock.patch(
                "olympus.config_apply_transaction._settings_sync_directory",
                side_effect=fail_after_record_removal):
            with self.assertRaisesRegex(
                    user_config.UserConfigError,
                    "final record-removal synchronization failed; recovery record was restored"):
                user_config.set_override(ROOT, "kovan", "effort", "max")

        self.assertTrue(observed_committed, "the COMMITTED journal must be observed before cleanup")
        self.assertEqual([scratch], failed_syncs, "only the post-COMMITTED record-removal barrier may fail")
        record = json.loads(record_path.read_bytes())
        self.assertEqual("COMMITTED", record["state"])
        self.assertEqual(
            {"schema_version": 1, "overrides": {"kovan": {"effort": "max"}}},
            json.loads(settings.read_text(encoding="utf-8")),
        )
        self.assertEqual(
            "committed_cleanup",
            config_apply_transaction.recover_global(self.root, ROOT, load_renderer=load_renderer),
        )
        self.assertFalse(scratch.exists())

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux global settings recovery requires Linux.")
    def test_global_user_settings_recovery_rolls_back_interrupted_setters(self):
        self.assertEqual("committed", global_install.install(ROOT, version="local", commit="fixture-local").result)
        settings = user_config.config_path()
        kovan = self.root / "agents/kovan.md"
        manifest = self.root / "olympus/orchestrator-install.json"
        publish = config_apply_transaction._settings_publish

        for change, stop_path, role_path, commit_point in (
            ("override", "agents/kovan.md", kovan, False),
            ("max_children", "@global-user-config", self.root / "agents/kael.md", True),
        ):
            with self.subTest(change=change):
                before_agent = role_path.read_bytes()
                before_manifest = manifest.read_bytes()

                if commit_point:
                    commit = config_apply_transaction._settings_commit_preferences

                    def stop_after_publish(*args, **kwargs):
                        commit(*args, **kwargs)
                        raise KeyboardInterrupt("fixture interruption after preference commit")

                    attempt = mock.patch(
                        "olympus.config_apply_transaction._settings_commit_preferences",
                        side_effect=stop_after_publish,
                    )
                else:
                    def stop_after_publish(*args, **kwargs):
                        result = publish(*args, **kwargs)
                        if args[4] == stop_path:
                            raise KeyboardInterrupt("fixture process interruption")
                        return result

                    attempt = mock.patch(
                        "olympus.config_apply_transaction._settings_publish",
                        side_effect=stop_after_publish,
                    )
                with attempt:
                    with self.assertRaises(KeyboardInterrupt):
                        if change == "override":
                            user_config.set_override(ROOT, "kovan", "effort", "max")
                        else:
                            user_config.set_max_children(ROOT, 3)

                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    code = main([
                        "--source", str(ROOT), "config", "recover", "--scope", "global",
                        "--harness", "opencode",
                    ])
                self.assertEqual(0, code, output.getvalue())
                if commit_point:
                    self.assertIn("Recovery: committed_cleanup", output.getvalue())
                    self.assertNotEqual(before_agent, role_path.read_bytes())
                    self.assertIn(b"MAX_ACTIVE_CHILDREN = 3", role_path.read_bytes())
                    self.assertTrue(settings.exists())
                    self.assertNotEqual(before_manifest, manifest.read_bytes())
                else:
                    self.assertIn("Recovery: rolled_back", output.getvalue())
                    self.assertEqual(before_agent, role_path.read_bytes())
                    self.assertEqual(before_manifest, manifest.read_bytes())
                    self.assertFalse(settings.exists())
                self.assertFalse((self.root / ".olympus-cli-config-apply").exists())


    @unittest.skipUnless(os.name == "posix" and shutil.which("sh"), "POSIX launcher checks require sh.")
    def test_posix_launcher_python_default_minimum_missing_and_override(self):
        launcher_dir = self.sandbox / "launcher"
        launcher_dir.mkdir()
        launcher = launcher_dir / "olympus"
        shutil.copy2(ROOT / "scripts/olympus", launcher)
        (launcher_dir / "olympus_cli.py").write_text("print('LAUNCH_OK')\n", encoding="utf-8")

        def run(env):
            return subprocess.run(
                ["sh", str(launcher)], env=env, capture_output=True, text=True,
                encoding="utf-8", timeout=15, check=False,
            )

        default = os.environ.copy()
        default.pop("OLYMPUS_PYTHON", None)
        actual_python3 = shutil.which("python3")
        if actual_python3:
            result = run(default)
            version = subprocess.run(
                [actual_python3, "-c", "import sys; print(sys.version_info >= (3, 11))"],
                capture_output=True, text=True, timeout=10, check=False,
            )
            if version.returncode == 0 and version.stdout.strip() == "True":
                self.assertEqual(0, result.returncode, result.stderr)
                self.assertIn("LAUNCH_OK", result.stdout)
            else:
                self.assertEqual(3, result.returncode)
                self.assertIn("Python 3.11 or newer", result.stderr)
        else:
            self.skipTest("No stock python3 interpreter is available for the default-selection check.")

        missing = {**default, "OLYMPUS_PYTHON": str(self.sandbox / "missing-python")}
        missing_result = run(missing)
        self.assertEqual(3, missing_result.returncode)
        self.assertIn("Python 3.11 or newer", missing_result.stderr)

        fake_bin = self.sandbox / "fake-bin"
        fake_bin.mkdir()
        too_old = fake_bin / "python-too-old"
        too_old.write_text(
            "#!/bin/sh\n"
            "if [ \"$1\" = \"-c\" ]; then exit 1; fi\n"
            f"exec {json.dumps(sys.executable)} \"$@\"\n",
            encoding="utf-8",
        )
        too_old.chmod(0o755)
        old_result = run({**default, "OLYMPUS_PYTHON": str(too_old)})
        self.assertEqual(3, old_result.returncode)
        self.assertIn("Python 3.11 or newer", old_result.stderr)

        override = fake_bin / "python-override"
        override.write_text(
            "#!/bin/sh\n"
            "if [ \"$1\" = \"-c\" ]; then exit 0; fi\n"
            f"exec {json.dumps(sys.executable)} \"$@\"\n",
            encoding="utf-8",
        )
        override.chmod(0o755)
        override_result = run({
            **default, "OLYMPUS_PYTHON": str(override),
            "PATH": str(fake_bin) + os.pathsep + default.get("PATH", ""),
        })
        self.assertEqual(0, override_result.returncode, override_result.stderr)
        self.assertIn("LAUNCH_OK", override_result.stdout)


if __name__ == "__main__":
    unittest.main()
