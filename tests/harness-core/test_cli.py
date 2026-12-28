"""Focused CLI checks across query, source-edit, and project/global workflow slices."""

from __future__ import annotations

import argparse
import base64
import hashlib
import importlib.util
import io
import json
import os
import queue
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import tomllib
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from urllib.error import HTTPError
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]
CURRENT_ROLE_IDS = {"atlas", "kael", "kovan", "talos", "vera", "veyra"}
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from olympus import cli as cli_module
from olympus import config_apply, config_apply_transaction, doctor, global_readonly, install_routing, source_edit
from olympus import user_config
from olympus.cli import (_completion_candidates, load_renderer as cli_load_renderer,
                         emit as cli_emit, main as cli_main, model_assignments as cli_model_assignments,
                         parser as cli_parser, release_version, source_query as cli_source_query)


def load_file(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Import only helpers: neither qualification main nor its broad suite is run.
helpers = load_file("core_snapshot_helpers", ROOT / "tests/harness-core/qualify.py")


class SliceA(unittest.TestCase):
    def setUp(self):
        temp_root = Path(tempfile.gettempdir())
        preferred_temp = temp_root / "opencode"
        if preferred_temp.is_dir():
            temp_root = preferred_temp
        self.temporary = tempfile.TemporaryDirectory(prefix="olympus-cli-a-", dir=temp_root)
        self.addCleanup(self.temporary.cleanup)
        self.sandbox = Path(self.temporary.name)
        self.source = self.sandbox / "source espacio ñ"
        self.target = self.sandbox / "target espacio ñ"
        self.target.mkdir()
        subprocess.run(["git", "init", "--quiet", str(self.target)], check=True,
                       capture_output=True, text=True, encoding="utf-8", timeout=15)
        shutil.copytree(ROOT / "olympus", self.source / "olympus",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (self.source / "scripts").mkdir()
        for name in ("render_harnesses.py", "olympus_cli.py", "olympus", "olympus.cmd", "bootstrap.ps1",
                     "launch-latest.ps1", "launch-latest.py", "project-uninstall.ps1", "global-install.ps1",
                     "target-writer-lock.ps1", "model-catalog.ps1"):
            shutil.copy2(ROOT / "scripts" / name, self.source / "scripts" / name)
        launcher = self.source / "scripts" / "olympus"
        launcher.write_bytes(launcher.read_bytes().replace(b"\r\n", b"\n"))
        shutil.copy2(ROOT / "install.ps1", self.source / "install.ps1")
        shutil.copy2(ROOT / ".project-version", self.source / ".project-version")
        self.source_version = release_version(self.source)
        self.renderer = load_file("fixture_renderer", self.source / "scripts/render_harnesses.py")
        self.outputs = self.renderer.outputs_for(self.source, "opencode")
        for path, content in self.outputs.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8", newline="\n")
        self.env = os.environ.copy()
        self.env.pop("PYTHONPATH", None)
        for key in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "XDG_CONFIG_HOME",
                    "XDG_CACHE_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "CODEX_HOME",
                    "OLYMPUS_OPENCODE_CONFIG_DIR", "TMP", "TEMP", "TMPDIR"):
            directory = self.sandbox / key.lower()
            directory.mkdir()
            (directory / "sentinel.txt").write_text("preserve", encoding="utf-8")
            self.env[key] = str(directory)
        self.env["PYTHONDONTWRITEBYTECODE"] = "1"
        self.env["PYTHONUTF8"] = "1"
        self.env["OLYMPUS_PYTHON"] = sys.executable
        self.env["OLYMPUS_CONFIG_FILE"] = str(self.sandbox / "user-config.json")
        self.env["OLYMPUS_DISABLE_MODELS_FETCH"] = "1"
        # In-process plans and subprocesses must use the same isolated preferences.
        environment = mock.patch.dict(os.environ, self.env, clear=True)
        environment.start()
        self.addCleanup(environment.stop)

    def snapshot(self):
        paths = set(self.sandbox.rglob("*"))
        inventory = {}
        files = set()
        for path in paths:
            relative = path.relative_to(self.sandbox).as_posix()
            metadata = path.lstat()
            if path.is_symlink():
                inventory[relative] = ("symlink", metadata.st_mode, os.readlink(path), metadata.st_mtime_ns)
            elif path.is_file():
                inventory[relative] = ("file", metadata.st_mode)
                files.add(path)
            else:
                inventory[relative] = ("directory", metadata.st_mode)
        return inventory, helpers.snapshot_outputs(files)

    def query(self, *arguments: str, entry="module"):
        environment = self.env.copy()
        if entry == "module":
            command = [sys.executable, "-B", "-m", "olympus", *arguments]
            cwd = self.source
        elif entry == "module_external":
            # Explicit trusted import context, never code discovered in the target.
            environment["PYTHONPATH"] = str(self.source)
            command = [sys.executable, "-B", "-m", "olympus", *arguments]
            cwd = self.target
        elif entry == "python_launcher":
            command = [sys.executable, "-B", str(self.source / "scripts/olympus_cli.py"), *arguments]
            cwd = self.target
        elif entry == "windows_launcher":
            # /d disables personal cmd AutoRun. All arguments are controlled fixtures.
            batch = subprocess.list2cmdline([str(self.source / "scripts/olympus.cmd"), *arguments])
            command = f'"{environment["COMSPEC"]}" /d /s /c "{batch}"'
            cwd = self.target
        else:
            command = [str(self.source / "scripts/olympus"), *arguments]
            cwd = self.target
        before = self.snapshot()
        try:
            return subprocess.run(command, cwd=cwd, env=environment, capture_output=True,
                                  text=True, encoding="utf-8", check=False, timeout=20)
        finally:
            self.assertEqual(before, self.snapshot(), "Read-only command changed files, directories, hashes or mtimes")

    def invoke_cli(self, *arguments: str):
        return subprocess.run([sys.executable, "-B", "-m", "olympus", *arguments], cwd=self.source,
                              env=self.env, capture_output=True, text=True, encoding="utf-8",
                              check=False, timeout=30)

    def call_main(self, *arguments: str):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = cli_main(["--source", str(self.source), *arguments])
        return code, stdout.getvalue(), stderr.getvalue()

    def execution_plan(self):
        args = cli_parser().parse_args(("--source", str(self.source),
                                        *self.config_apply_arguments()[:-1], "--execute"))
        response = {"schema_version": 1, "operation": "config apply", "result": "ok",
                    "context": {}, "data": {}, "issues": []}
        code = config_apply.preview(self.source, args, response, source_query=cli_source_query,
                                    load_renderer=cli_load_renderer, release_version=release_version,
                                    assignment_query=cli_model_assignments)
        self.assertEqual(0, code, response)
        return args, response, config_apply._execution_plan(
            self.source, args, response, load_renderer=cli_load_renderer,
        )

    def json_query(self, *arguments: str, code=0, entry="module"):
        result = self.query(*arguments, "--json", entry=entry)
        self.assertEqual(code, result.returncode, (result.stdout, result.stderr))
        self.assertNotIn("Traceback", result.stderr)
        response = json.loads(result.stdout)
        self.assertEqual({"schema_version", "operation", "result", "context", "data", "issues"}, set(response))
        self.assertEqual(1, response["schema_version"])
        self.assertIsInstance(response["issues"], list)
        return response

    def write_manifest(self, harnesses=None, **changes):
        harnesses = ["opencode"] if harnesses is None else harnesses
        if harnesses == ["opencode"]:
            path = self.create_managed_install(version="v0.4.9")
            data = json.loads(path.read_text(encoding="utf-8"))
        else:
            folder = ".codex" if "opencode" not in harnesses else ".opencode"
            path = self.target / folder / "orchestrator-install.json"
            path.parent.mkdir(exist_ok=True)
            data = {"schema_version": 1, "scope": "project", "installed_harnesses": harnesses,
                    "installed_version": "v0.4.9", "installed_from_commit": "unknown", "managed_files": []}
        data.update(changes)
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def create_managed_install(self, version="v0.4.11", *, include_deadline=True):
        entries = []
        for path, content in self.renderer.outputs_for(self.source, "opencode").items():
            relative = path.relative_to(self.source).as_posix()
            if (not (relative.startswith(".opencode/") or relative == "opencode.jsonc")
                    or relative.startswith(".opencode/commands/")):
                continue
            if not include_deadline and relative == ".opencode/scripts/olympus-shell-deadline/index.ts":
                continue
            raw = content.encode("utf-8")
            destination = self.target / Path(relative)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw)
            entries.append({"path": relative, "sha256": hashlib.sha256(raw).hexdigest()})
        manifest = {
            "schema_version": 1,
            "scope": "project",
            "installed_version": version,
            "installed_from_commit": "fixture-commit",
            "installed_harnesses": ["opencode"],
            "managed_files": sorted(entries, key=lambda item: item["path"]),
        }
        manifest_path = self.target / ".opencode/orchestrator-install.json"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(manifest) + "\n", encoding="utf-8")
        return manifest_path

    def update_managed_bytes(self, relative, raw):
        path = self.target / relative
        path.write_bytes(raw)
        manifest_path = self.target / ".opencode/orchestrator-install.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        entry = next(item for item in manifest["managed_files"] if item["path"] == relative)
        entry["sha256"] = hashlib.sha256(raw).hexdigest()
        manifest_path.write_text(json.dumps(manifest) + "\n", encoding="utf-8")

    def create_global_managed_install(self, version="local"):
        """Prepare official global inventories under synthetic, isolated roots."""
        inventories = global_readonly._expected(self.source, self.renderer, ("opencode",),
                                                include_default_agent=True, max_children=10)
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        entries = []
        for relative, raw in sorted(inventories["opencode"].items()):
            destination = root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw)
            entries.append({"path": relative, "sha256": hashlib.sha256(raw).hexdigest()})
        manifest = {"schema_version": 1, "scope": "global", "installed_harnesses": ["opencode"],
                    "installed_version": version, "installed_from_commit": "synthetic-commit",
                    "managed_files": entries}
        manifest["default_agent_receipt"] = {
            "version": 1, "state": "committed", "config_path": "opencode.jsonc",
            "installed_value": "kael", "previous_present": False,
            "previous_value_json": None, "restore_action": "remove",
        }
        manifest_path = root / "olympus/orchestrator-install.json"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(manifest) + "\n", encoding="utf-8")
        return {"opencode": manifest_path}

    def update_global_managed_bytes(self, harness, relative, raw):
        """An independently owned fixture may change a model without losing its hash evidence."""
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        (root / relative).write_bytes(raw)
        manifest_path = root / "olympus/orchestrator-install.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        entry = next(item for item in manifest["managed_files"] if item["path"] == relative)
        entry["sha256"] = hashlib.sha256(raw).hexdigest()
        manifest_path.write_text(json.dumps(manifest) + "\n", encoding="utf-8")

    def make_global_user_config_install(self):
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        manifest_path = root / "olympus/orchestrator-install.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["managed_files"] = [item for item in manifest["managed_files"]
                                     if item["path"] != "opencode.jsonc"]
        config_path = root / "opencode.json"
        config_path.write_text(
            '{"default_agent":"kael","permissions":[{"action":"external_directory","resource":"*","effect":"ask"}]}\n',
            encoding="utf-8",
        )
        manifest["default_agent_receipt"] = {
            "version": 1, "state": "committed", "config_path": "opencode.json",
            "installed_value": "kael", "previous_present": True,
            "previous_value_json": '"other"', "restore_action": "set",
        }
        manifest_path.write_text(json.dumps(manifest) + "\n", encoding="utf-8")
        (root / "opencode.jsonc").unlink()
        return manifest_path

    def downgrade_global_install_to_v010(self, manifest_path):
        root = manifest_path.parent.parent
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        commands_added_since_v010 = {
            "commands/olympus.ultra.md", "commands/olympus.performance.md",
            "commands/olympus.performance-ultra.md",
        }
        manifest["managed_files"] = [
            item for item in manifest["managed_files"] if item["path"] not in commands_added_since_v010
        ]
        for relative in commands_added_since_v010:
            (root / relative).unlink(missing_ok=True)
        # The older inventory still owned two roles that are no longer shipped.
        for role in ("orin", "argus"):
            relative = f"agents/{role}.md"
            payload = f"Historical {role} fixture, not a current agent.\n".encode("utf-8")
            (root / relative).write_bytes(payload)
            manifest["managed_files"].append({"path": relative, "sha256": hashlib.sha256(payload).hexdigest()})
        manifest["installed_version"] = "v0.10.0"
        manifest_path.write_text(json.dumps(manifest) + "\n", encoding="utf-8")
        return manifest

    def canonical_role(self, role):
        return next(item for item in cli_model_assignments(self.renderer, self.source)["roles"]
                    if item["role"] == role)

    def config_apply_arguments(self, harness="opencode", target=None):
        return ("config", "apply", "--scope", "project", "--target", str(target or self.target),
                "--harness", harness, "--dry-run")

    def test_slice_a_studio_shortcuts_and_help(self):
        with mock.patch("olympus.studio_web.launch", return_value=0) as launch:
            for name in ("ui", "studio", "profiles"):
                self.assertEqual(0, cli_main([name, "--no-browser", "--sandbox"]))
                launch.assert_called_once_with(mock.ANY, sandbox=True, browser=False)
                launch.reset_mock()
            self.assertEqual(0, cli_main(["ui"]))
            launch.assert_called_once_with(mock.ANY, sandbox=False, browser=True)
            launch.reset_mock()
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                for args in (["ui", "--execute"], ["ui", "plus"], ["--json", "ui"],
                             ["--source", str(self.source), "ui"], ["help", "ui", "unknown"]):
                    self.assertEqual(2, cli_main(args))
            launch.assert_not_called()
        for path in (("ui",), ("config", "apply"), ("atlas", "set-effort")):
            topic = self.query("help", *path)
            self.assertEqual(0, topic.returncode, topic.stderr)
            self.assertEqual(self.query(*path, "--help").stdout, topic.stdout)
        bad = self.query("uii")
        self.assertEqual(2, bad.returncode)
        self.assertFalse(bad.stdout)
        self.assertEqual(1, len(bad.stderr.splitlines()))
        self.assertIn("--help", bad.stderr)
        self.assertNotIn("choose from", bad.stderr)
        self.assertIn("ui", _completion_candidates(cli_parser(), [], "u"))

    def test_slice_a_help_version(self):
        help_result = self.query("--help")
        self.assertEqual(0, help_result.returncode)
        for text in ("--source CHECKOUT", "olympus ui", "Studio", "olympus profiles",
                     "olympus <command> --help", "--check", "--verbose", "--version"):
            self.assertIn(text, help_result.stdout)
        self.assertLessEqual(len(help_result.stdout.splitlines()), 25)
        short_help = self.query("-h")
        help_command = self.query("help")
        self.assertEqual(0, short_help.returncode)
        self.assertEqual(0, help_command.returncode)
        self.assertEqual(help_result.stdout, short_help.stdout)
        self.assertEqual(help_result.stdout, help_command.stdout)

        paths = []

        def collect_help_paths(current, prefix=()):
            for action in current._actions:
                if isinstance(action, argparse._SubParsersAction):
                    for name, child in action.choices.items():
                        route = (*prefix, name)
                        paths.append(route)
                        collect_help_paths(child, route)

        collect_help_paths(cli_parser())
        self.assertTrue(CURRENT_ROLE_IDS <= {path[0] for path in paths})
        for path in paths:
            with self.subTest(help_path=path):
                self.assertRegex(help_result.stdout, rf"(?<![\w-]){re.escape(path[-1])}(?![\w-])")
                result = self.query(*path, "--help")
                self.assertEqual(0, result.returncode, result.stderr)
                self.assertIn("Example:", result.stdout)

        apply_help = self.query("config", "apply", "--help")
        self.assertIn("--dry-run", apply_help.stdout)
        self.assertIn("--execute", apply_help.stdout)
        self.assertIn("Project scope needs", apply_help.stdout)
        for route in (("config", "reset"), ("veyra", "reset-model"), ("veyra", "reset-effort")):
            reset_help = self.query(*route, "--help")
            self.assertIn("Requires --scope global", " ".join(reset_help.stdout.split()))
            self.assertNotIn("--target", reset_help.stdout)
        install_help = self.query("install", "--help")
        install_help_text = " ".join(install_help.stdout.split())
        self.assertNotIn("--version", install_help.stdout)
        self.assertNotIn("--scope", install_help.stdout)
        self.assertIn("Preview may leave temporary/cache effects", install_help_text)
        self.assertIn("without installing or replacing the uv-managed CLI", install_help_text)
        self.assertIn("No release is downloaded", install_help_text)
        self.assertIn("--force", install_help.stdout)
        self.assertNotIn("uv tool upgrade", install_help_text)
        update_help = self.query("update", "--help")
        update_help_text = " ".join(update_help.stdout.split())
        self.assertNotIn("--force", update_help.stdout)
        self.assertIn("pinned uv install command", update_help_text)
        self.assertIn("No files are changed", update_help_text)
        self.assertNotIn("uv tool upgrade", update_help_text)
        uninstall_help = self.query("uninstall", "--help")
        self.assertIn("--execute", uninstall_help.stdout)
        self.assertIn("Remove unchanged manifest-owned", uninstall_help.stdout)
        with mock.patch.object(cli_module, "latest_published_version", return_value=None):
            code, version, _ = self.call_main("--version")
            self.assertEqual(0, code)
            self.assertEqual([f"olympus {self.source_version}"], version.splitlines())
            self.assertNotIn(str(self.source), version)
            code, alias, _ = self.call_main("version")
            self.assertEqual(0, code)
            self.assertEqual(version, alias)
        self.assertEqual(0, self.query("help").returncode)

    def test_slice_a_version_is_local_and_update_checks_only_metadata(self):
        for local, latest, state, code in (
            ("v0.15.0", "v0.16.0", "update_available", 0),
            ("v0.16.0", "v0.16.0", "up_to_date", 0),
            ("v0.16.0", "v0.15.9", "local_newer", 0),
            ("v0.9.0", "v0.10.0", "update_available", 0),
            ("v0.16.0", None, "unavailable", 1),
        ):
            with self.subTest(local=local, latest=latest):
                (self.source / ".project-version").write_text(local, encoding="ascii")
                before = self.snapshot()
                with (
                    mock.patch.object(cli_module, "latest_published_version", return_value=latest) as lookup,
                    mock.patch("olympus.install_routing.run", side_effect=AssertionError("update must not install")),
                    mock.patch("olympus.install_routing.subprocess.run", side_effect=AssertionError("update must not spawn")),
                ):
                    self.assertEqual((0, f"olympus {local}\n", ""), self.call_main("version"))
                    version_code, version_json, _ = self.call_main("--json", "--version")
                    self.assertEqual(0, version_code)
                    self.assertEqual({"local_version": local}, json.loads(version_json)["data"])
                    lookup.assert_not_called()
                    update_code, output, _ = self.call_main("update", "--json")
                    self.assertEqual(code, update_code)
                    lookup.assert_called_once_with()
                    data = json.loads(output)["data"]
                    self.assertEqual((local, latest, state),
                                     (data["local_version"], data["latest_published_version"], data["update_check"]))
                    command = f"uv tool install git+https://github.com/Edulynch/OpenCode-OlympusAgents.git@{latest}"
                    self.assertEqual(command if state == "update_available" else None, data["install_command"])
                    update_code, output, _ = self.call_main("update")
                    self.assertEqual(code, update_code)
                    if state == "update_available":
                        self.assertIn(command + "\n", output)
                        self.assertIn("olympus install", output)
                    else:
                        self.assertNotIn("uv tool install", output)
                self.assertEqual(before, self.snapshot())

    def test_slice_a_latest_release_transport_is_single_fixed_bounded_get(self):
        endpoint = cli_module._LATEST_RELEASE_URL

        class Response:
            def __init__(self, raw, *, url=endpoint, code=200):
                self.raw = raw
                self.url = url
                self.code = code
                self.read_limit = None

            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def geturl(self):
                return self.url

            def getcode(self):
                return self.code

            def read(self, limit):
                self.read_limit = limit
                return self.raw[:limit]

        class Opener:
            def __init__(self, response=None, error=None):
                self.response = response
                self.error = error
                self.calls = []

            def open(self, request, *, timeout):
                self.calls.append((request, timeout))
                if self.error is not None:
                    raise self.error
                return self.response

        def metadata(**changes):
            value = {
                "tag_name": "v1.10.0",
                "html_url": "https://github.com/Edulynch/OpenCode-OlympusAgents/releases/tag/v1.10.0",
                "id": 123,
                "immutable": True,
                "draft": False,
                "prerelease": False,
                "published_at": "2020-01-01T00:00:00Z",
            }
            value.update(changes)
            return json.dumps(value).encode("utf-8")

        response = Response(metadata())
        opener = Opener(response)
        self.assertEqual("v1.10.0", cli_module.latest_published_version(opener=opener))
        self.assertEqual(1, len(opener.calls))
        request, timeout = opener.calls[0]
        self.assertEqual(endpoint, request.full_url)
        self.assertEqual("GET", request.get_method())
        self.assertIsNone(request.data)
        self.assertEqual("application/vnd.github+json", request.get_header("Accept"))
        self.assertEqual(cli_module._LATEST_RELEASE_TIMEOUT, timeout)
        self.assertEqual(cli_module._LATEST_RELEASE_MAX_BYTES + 1, response.read_limit)

        redirected = HTTPError(endpoint, 302, "redirect", {}, io.BytesIO())
        oversized_tag = "v" + ("9" * 5000) + ".0.0"
        failures = (
            ("malformed-json", Response(b'{"tag_name":')),
            ("draft", Response(metadata(draft=True))),
            ("prerelease", Response(metadata(prerelease=True))),
            ("malformed-tag", Response(metadata(tag_name="v01.2.3"))),
            ("oversized-tag", Response(metadata(
                tag_name=oversized_tag,
                html_url=f"https://github.com/Edulynch/OpenCode-OlympusAgents/releases/tag/{oversized_tag}",
            ))),
            ("redirect-target", Response(metadata(), url="https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest")),
            ("non-success-status", Response(metadata(), code=503)),
            ("oversized-response", Response(b"x" * (cli_module._LATEST_RELEASE_MAX_BYTES + 1))),
            ("redirect-response", None, redirected),
            ("network-error", None, OSError("fixture network failure")),
        )
        for case in failures:
            name, failed_response, *errors = case
            with self.subTest(case=name):
                failed_opener = Opener(failed_response, errors[0] if errors else None)
                self.assertIsNone(cli_module.latest_published_version(opener=failed_opener))
                self.assertEqual(1, len(failed_opener.calls), "the version check must not retry")
                if (failed_response is not None and failed_response.url == endpoint
                        and failed_response.code == 200):
                    self.assertEqual(
                        cli_module._LATEST_RELEASE_MAX_BYTES + 1,
                        failed_response.read_limit,
                    )
                elif failed_response is not None:
                    self.assertIsNone(failed_response.read_limit)

        self.assertIsNone(cli_module._RejectRedirects().redirect_request(
            request, None, 302, "redirect", {}, "https://example.invalid/releases/latest",
        ))

    def test_slice_a_help_and_invalid_local_identity_never_check_latest(self):
        original = (self.source / ".project-version").read_bytes()
        try:
            with mock.patch.object(cli_module, "latest_published_version") as lookup:
                code, output, error = self.call_main("help")
                self.assertEqual(0, code, error)
                self.assertIn("Olympus global CLI", output)
                lookup.assert_not_called()

            with mock.patch.object(cli_module, "latest_published_version") as lookup:
                self.call_main("doctor", "--scope", "global")
                lookup.assert_not_called()

            (self.source / ".project-version").write_bytes(b"v00.15.0\n")
            with mock.patch.object(cli_module, "latest_published_version") as lookup:
                code, _, _ = self.call_main("--version")
                self.assertNotEqual(0, code)
                lookup.assert_not_called()
        finally:
            (self.source / ".project-version").write_bytes(original)

    def test_slice_a_update_execute_requires_newer_verified_release_and_installed_cli(self):
        from olympus import updater

        with mock.patch.object(updater, "execute") as execute, \
                mock.patch.object(cli_module, "_local_version", return_value=("v1.0.0", "fixture")):
            for latest, code in ((None, 1), ("v0.9.0", 0), ("v1.0.0", 0)):
                with (self.subTest(latest=latest), redirect_stdout(io.StringIO()),
                      mock.patch.object(cli_module, "latest_published_version", return_value=latest)):
                    self.assertEqual(cli_main(["update", "--execute"]), code)
            with mock.patch.object(cli_module, "latest_published_version") as lookup:
                self.assertEqual(self.call_main("update", "--execute")[0], 2)
                lookup.assert_not_called()
            execute.assert_not_called()
            execute.side_effect = updater.UpdateError("Inspect receipt", "unconfirmed")
            with (mock.patch.object(cli_module, "latest_published_version", return_value="v1.0.1"),
                  redirect_stdout(io.StringIO()) as output):
                self.assertEqual(cli_main(["update", "--execute", "--json"]), 4)
            execute.assert_called_once_with("v1.0.0", "v1.0.1", wait=0, notify=None)
            result = json.loads(output.getvalue())
            self.assertEqual(result["result"], "unconfirmed")
            self.assertIsNone(result["data"]["local_version"])

    def test_slice_a_update_wait_requires_windows_execute_and_a_bound(self):
        from olympus import updater

        invalid = [["--wait", "1"]] + [
            ["--execute", "--wait", value] for value in ("0", "-1", "86401", "forever")
        ]
        if os.name != "nt":
            invalid.append(["--execute", "--wait", "3"])
        with mock.patch.object(cli_module, "latest_published_version") as lookup:
            for args in invalid:
                with self.subTest(args=args), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                    self.assertEqual(cli_main(["update", *args]), 2)
            lookup.assert_not_called()
        if os.name == "nt":
            with (mock.patch.object(cli_module, "_local_version", return_value=("v1.0.0", "fixture")),
                  mock.patch.object(cli_module, "latest_published_version", return_value="v1.0.1"),
                  mock.patch.object(updater, "execute", return_value="backup") as execute,
                  redirect_stdout(io.StringIO()) as output):
                self.assertEqual(cli_main(["update", "--execute", "--wait", "3", "--json"]), 0)
            execute.assert_called_once_with("v1.0.0", "v1.0.1", wait=3, notify=None)
            self.assertEqual(json.loads(output.getvalue())["data"]["execution"], "verified")

    def test_slice_a_update_only_exempts_its_own_launcher_chain(self):
        from olympus import updater

        tool = self.target / "tools" / "olympusagents"
        launcher = self.target / "bin" / "olympus.exe"
        redirector = tool / "Scripts/python.exe"
        rows = [
            (1, 0, launcher), (2, 1, redirector), (3, 2, self.target / "base/python.exe"),
            (4, 0, launcher), (5, 4, redirector), (6, 0, tool.with_name("olympusagents-old") / "python.exe"),
            (7, 0, self.target / "other/olympus.exe"),
        ]
        with mock.patch.object(updater.os, "getpid", return_value=3):
            self.assertEqual(updater._other_users(tool, launcher, reversed(rows)),
                             ["PID 4 (olympus.exe)", "PID 5 (python.exe)"])
            self.assertEqual(updater._other_users(tool, launcher, [(3, 1, redirector), rows[0]]), [])
            with self.assertRaisesRegex(updater.UpdateError, "Cannot identify"):
                updater._other_users(tool, launcher, [])

    def test_slice_a_update_wait_can_finish_time_out_or_be_interrupted(self):
        from olympus import updater

        busy = ["PID 123 (python.exe)"]
        with (mock.patch.object(updater, "_windows_users", side_effect=[busy, busy, []]),
              mock.patch.object(updater.time, "monotonic", side_effect=[0, 0, 1, 2]),
              mock.patch.object(updater.time, "sleep") as sleep):
            messages = []
            self.assertEqual(updater._wait_for_users(None, None, 5, messages.append), 3)
            self.assertEqual(sleep.call_count, 2)
            self.assertEqual(len(messages), 1)
            self.assertIn("PID 123", messages[0])
        with (mock.patch.object(updater, "_windows_users", return_value=busy),
              mock.patch.object(updater.time, "monotonic", side_effect=[0, 0, 1]),
              mock.patch.object(updater.time, "sleep") as sleep,
              self.assertRaisesRegex(updater.UpdateError, "PID 123") as caught):
            updater._wait_for_users(None, None, 1)
        self.assertEqual(caught.exception.state, "blocked")
        sleep.assert_called_once_with(1)
        with (mock.patch.object(updater, "_windows_users", return_value=busy),
              mock.patch.object(updater.time, "sleep", side_effect=KeyboardInterrupt),
              self.assertRaisesRegex(updater.UpdateError, "interrupted")):
            updater._wait_for_users(None, None, 60)

    def test_slice_a_update_rechecks_before_staging_after_wait(self):
        from olympus import updater

        tool = self.target / "tools" / "olympusagents"
        launcher = self.target / "bin" / "olympus"
        with (mock.patch.object(updater.shutil, "which", return_value="uv"),
              mock.patch.object(updater, "_layout", return_value=(tool, launcher)),
              mock.patch.object(updater.global_readonly, "_opencode_root", return_value=self.target),
              mock.patch.object(updater, "_snapshot", return_value=b"same"),
              mock.patch.object(updater, "_preferences", side_effect=[(b"before",), (b"edited",)]),
              mock.patch.object(updater, "_wait_for_users", return_value=3),
              mock.patch.object(updater, "_run") as run,
              mock.patch.object(updater, "_stage") as stage,
              self.assertRaisesRegex(updater.UpdateError, "changed while waiting")):
            updater.execute("v1.0.0", "v1.0.1", wait=5)
        run.assert_not_called()
        stage.assert_not_called()

    def test_slice_a_update_busy_after_build_stops_before_backup(self):
        from olympus import updater

        tool = self.target / "tools" / "olympusagents"
        launcher = self.target / "bin" / "olympus"
        with (mock.patch.object(updater.shutil, "which", return_value="uv"),
              mock.patch.object(updater, "_layout", return_value=(tool, launcher)),
              mock.patch.object(updater.global_readonly, "_opencode_root", return_value=self.target),
              mock.patch.object(updater, "_snapshot", return_value=b"same"),
              mock.patch.object(updater, "_preferences", return_value=()),
              mock.patch.object(updater, "_windows_users", side_effect=[[], ["PID 321 (python.exe)"]]),
              mock.patch.object(updater.time, "monotonic", side_effect=[0, 1]),
              mock.patch.object(updater, "_run"), mock.patch.object(updater, "_check"),
              mock.patch.object(updater, "_stage") as stage,
              mock.patch.object(updater, "_activate") as activate,
              self.assertRaisesRegex(updater.UpdateError, "PID 321")):
            updater.execute("v1.0.0", "v1.0.1", wait=1)
        stage.assert_called_once()
        activate.assert_not_called()
        self.assertFalse(list(self.target.glob(".olympus-v*")))

    def test_slice_a_update_locked_tool_or_interrupt_restores_moved_launcher(self):
        from olympus import updater

        launcher = self.target / "launcher"
        launcher.write_bytes(b"old")
        tool, backup = self.target / "tool", self.target / "backup"
        tool.mkdir()
        backup.mkdir()
        rename = Path.rename
        for error in (PermissionError("locked"), KeyboardInterrupt()):
            def move(path, target):
                if path == tool:
                    raise error
                return rename(path, target)

            with (self.subTest(failure=type(error).__name__),
                  mock.patch.object(Path, "rename", move), mock.patch.object(updater, "_check") as check,
                  mock.patch.object(updater, "_run") as run, self.assertRaises(updater.UpdateError) as caught):
                updater._activate("uv", tool, launcher, backup / "release.whl", self.target,
                                  b"before", (), "v1.0.0", "v1.0.1", {})
            self.assertEqual(caught.exception.state, "rolled_back")
            check.assert_called_once_with(launcher, "v1.0.0", {}, backup)
            run.assert_called_once_with(launcher, "doctor", "--scope", "global", env={}, cwd=backup)
            self.assertEqual(launcher.read_bytes(), b"old")
            self.assertTrue(tool.is_dir())

    def test_slice_a_update_rejects_mismatched_source_before_build(self):
        from olympus import updater

        def fetch(folder, version, env):
            folder.mkdir()
            (folder / ".project-version").write_text("v1.0.0", encoding="ascii")

        with mock.patch.object(updater, "_fetch", fetch), mock.patch.object(updater, "_run") as run:
            with self.assertRaisesRegex(updater.UpdateError, "does not match"):
                updater._stage("uv", self.target, "v1.0.1", {})
            run.assert_not_called()

    def test_slice_a_update_live_late_failure_preserves_committed_profile(self):
        from olympus import live_update, updater

        with (mock.patch.object(live_update, "stage", return_value=self.target),
              mock.patch.object(updater, "_run") as run,
              mock.patch.object(updater, "_check", side_effect=OSError("late failure")),
              mock.patch.object(updater, "_preferences", return_value=()),
              mock.patch.object(updater, "_snapshot", side_effect=[b"old", b"new", b"new"]),
              self.assertRaises(updater.UpdateError) as caught):
            updater._activate_live("uv", self.target, "olympus", self.target / "release.whl",
                                   self.target, b"old", (), "v1.0.0", "v1.0.1", {})
        self.assertEqual(caught.exception.state, "unconfirmed")
        self.assertEqual([call.args[-2:] for call in run.call_args_list],
                         [("install", "--dry-run"), ("install", "--execute")])

    def test_slice_a_update_does_not_undo_new_or_unknown_managed_state(self):
        from olympus import updater

        tool, launcher = self.target / "tool", self.target / "launcher"
        tool.mkdir()
        launcher.write_bytes(b"old")
        backup = self.target / "backup"
        backup.mkdir()
        wheel = backup / "release.whl"

        def run(exe, *args, **kwargs):
            if exe == "uv":
                tool.mkdir()
                launcher.write_bytes(b"new")
            if args == ("install", "--execute"):
                raise OSError("late failure")

        with (mock.patch.object(updater, "_run", run), mock.patch.object(updater, "_check"),
              mock.patch.object(updater, "_preferences", return_value=()),
              mock.patch.object(updater, "_snapshot", side_effect=[b"before", b"changed"]),
              self.assertRaises(updater.UpdateError) as caught):
            updater._activate("uv", tool, launcher, wheel, self.target, b"before", (), "v1.0.0", "v1.0.1", {})
        self.assertEqual(caught.exception.state, "unconfirmed")
        self.assertEqual(launcher.read_bytes(), b"new")
        self.assertEqual((backup / "launcher").read_bytes(), b"old")

    def test_slice_a_retired_update_routes_rejected_without_lookup(self):
        with mock.patch.object(cli_module, "latest_published_version") as lookup:
            for command in (("upgrade",), ("update", "--force")):
                with self.subTest(command=command):
                    code, _, _ = self.call_main(*command)
                    self.assertEqual(2, code)
            lookup.assert_not_called()

    def test_slice_a_completion_candidates_are_argparse_derived_and_source_free(self):
        cli = cli_parser()
        self.assertEqual(["update"], _completion_candidates(cli, [], "up"))
        self.assertTrue(CURRENT_ROLE_IDS <= set(_completion_candidates(cli, [], "")))
        self.assertIn("set-effort", _completion_candidates(cli, ["veyra"], ""))
        self.assertIn("reset-model", _completion_candidates(cli, ["veyra"], ""))
        self.assertIn("reset-effort", _completion_candidates(cli, ["veyra"], ""))
        self.assertIn("reset", _completion_candidates(cli, ["config"], ""))
        self.assertIn("--models", _completion_candidates(cli, ["config", "reset"], "-"))
        for route in (["config", "reset"], ["veyra", "reset-model"], ["veyra", "reset-effort"]):
            self.assertEqual(["global"], _completion_candidates(cli, [*route, "--scope"], ""))
            self.assertEqual(["opencode"], _completion_candidates(cli, [*route, "--harness"], ""))
            self.assertNotIn("--target", _completion_candidates(cli, route, "-"))
        self.assertEqual({
            "list", "set-max-parallel", "enable-extension", "disable-extension",
            "reset", "check", "apply", "recover", "--verbose", "-h", "--help",
        },
                         set(_completion_candidates(cli, ["config"], "")))
        self.assertIn("--scope", _completion_candidates(cli, ["config", "list"], ""))
        self.assertIn("--target", _completion_candidates(cli, ["config", "apply", "--json"], ""))
        self.assertEqual(["project", "global"],
                         _completion_candidates(cli, ["config", "list", "--scope"], ""))
        self.assertEqual(["--scope=project"],
                         _completion_candidates(cli, ["config", "apply"], "--scope=pro"))
        self.assertEqual(["powershell"],
                         _completion_candidates(cli, ["completion"], "p"))
        self.assertEqual([], _completion_candidates(cli, ["config", "list"], "x;"))

        missing_source = self.sandbox / "missing-source"
        generation = self.query("--source", str(missing_source), "completion", "bash")
        self.assertEqual(0, generation.returncode, generation.stderr)
        self.assertIn("complete -F _olympus_complete", generation.stdout)
        powershell = self.query("completion", "powershell")
        self.assertEqual(0, powershell.returncode, powershell.stderr)
        self.assertIn("Register-ArgumentCompleter -Native", powershell.stdout)
        self.assertNotIn("Invoke-Expression", powershell.stdout)

        broken_config = self.sandbox / "broken-config.json"
        broken_config.write_text("{invalid", encoding="utf-8")
        environment = self.env.copy()
        environment["OLYMPUS_CONFIG_FILE"] = str(broken_config)
        sentinel = self.sandbox / "completion-token-executed.txt"
        payload = b"OLYMPUS-COMPLETE-PS-V1\n" + json.dumps({
            "words": ["--source", str(missing_source), "config"],
            "current": "",
        }).encode("utf-8")
        result = subprocess.run(
            [sys.executable, "-B", "-m", "olympus", "--_completion-query-v1"],
            cwd=self.source, env=environment, input=payload, capture_output=True, timeout=20, check=False,
        )
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn(b"set-max-parallel", result.stdout)
        malicious = f'&& echo PWNED > "{sentinel}"'
        payload = b"OLYMPUS-COMPLETE-PS-V1\n" + json.dumps({
            "words": ["olympus", "config", "list"], "current": malicious,
        }).encode("utf-8")
        result = subprocess.run(
            [sys.executable, "-B", "-m", "olympus", "--_completion-query-v1"],
            cwd=self.source, env=environment, input=payload, capture_output=True, timeout=20, check=False,
        )
        self.assertEqual((0, b"", False), (result.returncode, result.stdout, sentinel.exists()))

    def test_slice_a_bash_native_completion(self):
        bash = shutil.which("bash")
        if bash is None or os.name == "nt":
            self.skipTest("Native Bash completion integration requires Linux Bash.")
        environment = self.env.copy()
        environment.update({
            "OLYMPUS_PYTHON": sys.executable,
            "PATH": str(self.source / "scripts") + os.pathsep + self.env.get("PATH", ""),
        })
        sentinel = self.sandbox / "bash-token-executed.txt"
        script = f'''
source <(python3 -B -m olympus completion bash)
COMP_WORDS=(olympus config "")
COMP_CWORD=2
_olympus_complete
printf 'COMMANDS:%s\\n' "${{COMPREPLY[*]}}"
COMP_WORDS=(olympus config list --scope = pro)
COMP_CWORD=5
_olympus_complete
printf 'VALUE:%s\\n' "${{COMPREPLY[*]}}"
COMP_WORDS=(olympus config list '&& echo PWNED > "{sentinel}"')
COMP_CWORD=3
_olympus_complete
test ! -e "{sentinel}"
'''
        result = subprocess.run(
            [bash, "--noprofile", "--norc", "-c", script], cwd=self.source, env=environment,
            capture_output=True, text=True, encoding="utf-8", timeout=30, check=False,
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn(
            "COMMANDS:list set-max-parallel enable-extension disable-extension reset check apply recover",
            result.stdout,
        )
        self.assertIn("VALUE:project", result.stdout)
        self.assertFalse(sentinel.exists())

    def test_global_config_extension_list_text_json_and_help(self):
        default = self.json_query("config", "list", "--scope", "global")
        self.assertEqual([], default["data"]["global_extensions"])
        user_config.set_extension(self.source, "engram", True)

        text = self.query("config", "list", "--scope", "global")
        self.assertEqual(0, text.returncode, text.stdout + text.stderr)
        self.assertIn("Global OpenCode extensions: engram", text.stdout)
        enabled = self.json_query("config", "list", "--scope", "global")
        self.assertEqual(["engram"], enabled["data"]["global_extensions"])

        help_result = self.query("config", "--help")
        self.assertEqual(0, help_result.returncode, help_result.stdout + help_result.stderr)
        self.assertIn("enable-extension", help_result.stdout)
        self.assertIn("disable-extension", help_result.stdout)
        action_help = self.query("config", "enable-extension", "--help")
        self.assertEqual(0, action_help.returncode, action_help.stdout + action_help.stderr)
        self.assertIn("bundled extension ID", action_help.stdout)

    def test_slice_a_powershell_native_completion(self):
        if os.name != "nt":
            self.skipTest("Native PowerShell completion integration requires Windows PowerShell 7.")
        pwsh = shutil.which("pwsh")
        if pwsh is None:
            self.skipTest("PowerShell 7 is unavailable.")
        environment = self.env.copy()
        environment.update({
            "OLYMPUS_PYTHON": sys.executable,
            "PATH": str(self.source / "scripts") + os.pathsep + self.env.get("PATH", ""),
            "OLYMPUS_CONFIG_FILE": str(self.sandbox / "broken-config.json"),
        })
        Path(environment["OLYMPUS_CONFIG_FILE"]).write_text("{invalid", encoding="utf-8")
        registration = self.query("completion", "powershell").stdout
        script = self.sandbox / "completion.ps1"
        script.write_text(
            "$registration = @'\n" + registration + "\n'@\n"
            ". ([scriptblock]::Create($registration))\n"
            "$line = 'olympus --source \"C:\\missing\" config '\n"
            "$result = TabExpansion2 -inputScript $line -cursorColumn $line.Length\n"
            "$result.CompletionMatches.CompletionText\n"
            "$line = 'olympus config list --scope g'\n"
            "$result = TabExpansion2 -inputScript $line -cursorColumn $line.Length\n"
            "$result.CompletionMatches.CompletionText\n",
            encoding="utf-8",
        )
        result = subprocess.run(
            [pwsh, "-NoProfile", "-NonInteractive", "-File", str(script)],
            cwd=self.source, env=environment, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=30, check=False,
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("set-max-parallel", result.stdout)
        self.assertRegex(result.stdout, r"(?m)^global$")

        launcher = self.source / "scripts" / "olympus.cmd"
        batch = subprocess.list2cmdline([str(launcher), "--_completion-query-v1"])
        command = f'"{environment["COMSPEC"]}" /d /s /c "{batch}"'
        sentinel = self.sandbox / "cmd-token-executed.txt"
        payload = b"OLYMPUS-COMPLETE-PS-V1\n" + json.dumps({
            "words": ["olympus", "config", f'& echo PWNED > "{sentinel}"'],
            "current": "",
        }).encode("utf-8")
        adapter = subprocess.run(
            command, cwd=self.source, env=environment, input=payload, capture_output=True,
            timeout=30, check=False,
        )
        self.assertEqual(0, adapter.returncode, adapter.stderr)
        self.assertFalse(sentinel.exists())

    def test_slice_a_models_human_json_canonical_assignments(self):
        response = self.json_query("models", "list")
        self.assertEqual("models list", response["operation"])
        self.assertEqual("ok", response["result"])
        rows = response["data"]["roles"]
        self.assertEqual(CURRENT_ROLE_IDS, {row["role"] for row in rows})
        with (self.source / "olympus/core/models.toml").open("rb") as stream:
            models = tomllib.load(stream)
        human = self.query("models", "list")
        self.assertEqual(0, human.returncode)
        self.assertEqual(set(models["roles"]), {row["role"] for row in rows})
        for row in rows:
            intent = models["roles"][row["role"]]
            self.assertEqual(intent["family"], row["family"])
            self.assertEqual(intent["effort"], row["effort"])
            # The public CLI still exposes only the installable OpenCode adapter.
            family = models["families"][intent["family"]]
            self.assertEqual({"opencode": family["opencode"]}, row["models"])
            for value in (row["role"], row["family"], row["effort"], *row["models"].values()):
                self.assertIn(value, human.stdout)
        verbose = self.query("models", "list", "--verbose")
        for row in rows:
            self.assertIn(row["identity"], verbose.stdout)
        activity = self.outputs[
            self.source / ".opencode/plugins/olympus-activity/activity.ts"
        ]
        for row in rows:
            self.assertIn(
                f'  {row["role"]}: {json.dumps(row["identity"], ensure_ascii=False)},',
                activity,
            )
        self.assertIn("AGENT", human.stdout)
        self.assertIn("MODEL", human.stdout)
        by_role = {row["role"]: row for row in rows}
        self.assertEqual({"opencode"}, set(by_role["kael"]["models"]))
        self.assertEqual({"opencode"}, set(by_role["kael"]["representation"]))
        self.assertNotIn("aegis", by_role)

    def test_slice_a_unknown_model_warnings_are_scoped_to_each_command(self):
        # Reproduce a managed global install with multiple roles sharing a
        # model that is absent from the bundled catalog.
        self.create_global_managed_install()
        overrides = {
            "kael": {"model": "fixture/warning-shared", "effort": "high"},
            "atlas": {"model": "fixture/warning-shared", "effort": "max"},
            "kovan": {"model": "fixture/warning-distinct", "effort": "high"},
        }
        preference = Path(self.env["OLYMPUS_CONFIG_FILE"])
        preference.write_text(json.dumps({"schema_version": 1, "overrides": overrides}),
                              encoding="utf-8")
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        for role, override in overrides.items():
            relative = f"agents/{role}.md"
            raw = (root / relative).read_bytes()
            model_line = f'model: "{override["model"]}#{override["effort"]}"'.encode("utf-8")
            raw, count = re.subn(rb"(?m)^model: [^\r\n]+", model_line, raw)
            self.assertEqual(1, count)
            self.update_global_managed_bytes("opencode", relative, raw)
        expected = {
            f"WARNING: {model} is not in the local Models.dev catalog; model and effort compatibility are unverified."
            for model in ("fixture/warning-shared", "fixture/warning-distinct")
        }
        before = self.snapshot()
        # The same Python process runs independent commands; do not suppress
        # a warning permanently, or let warnings contaminate JSON stdout.
        for args in (("doctor", "--scope", "global", "--json"),
                     ("doctor", "--scope", "global"),
                     ("config", "list", "--scope", "global"),
                     ("agents", "list", "--scope", "global", "--json")):
            with self.subTest(args=args):
                code, stdout, stderr = self.call_main(*args)
                self.assertEqual(0, code, stdout + stderr)
                warnings = [line for line in stderr.splitlines() if "not in the local Models.dev catalog" in line]
                self.assertCountEqual(expected, warnings)
                if "--json" in args:
                    self.assertEqual("ok", json.loads(stdout)["result"])
                elif args[0] == "doctor":
                    self.assertIn("doctor: ok", stdout)
                else:
                    self.assertIn("config list: ok", stdout)
        self.assertEqual(before, self.snapshot(), "Read-only warning deduplication changed the fixture.")
        # A known model with an unsupported effort still fails validation.
        overrides["kovan"] = {"model": "openai/gpt-6-luna", "effort": "unsupported-fixture"}
        preference.write_text(json.dumps({"schema_version": 1, "overrides": overrides}),
                              encoding="utf-8")
        code, stdout, stderr = self.call_main("doctor", "--scope", "global", "--json")
        self.assertNotEqual(0, code)
        self.assertEqual("failed", json.loads(stdout)["result"])
        self.assertIn("does not declare reasoning effort", stdout)
        self.assertNotIn("WARNING: openai/gpt-6-luna is not in the local", stderr)

    def test_slice_a_max_parallel_default_and_range(self):
        with mock.patch.object(user_config, "_canonical_rows", return_value=[]):
            self.assertEqual(10, user_config.max_children(self.source))
        config_path = Path(self.env["OLYMPUS_CONFIG_FILE"])

        for value in (1, 10, 20):
            with self.subTest(value=value):
                raw = json.dumps({
                    "schema_version": 1,
                    "overrides": {},
                    "orchestration": {"max_children": value},
                }).encode("utf-8")
                with (
                    mock.patch.object(user_config, "_canonical_rows", return_value=[]),
                    mock.patch.object(user_config, "_read_atomic_target", return_value=(raw, None)),
                ):
                    loaded = user_config.read_config(self.source)
                self.assertEqual(value, loaded["orchestration"]["max_children"])

                with mock.patch.object(
                        user_config, "set_max_children", return_value=(config_path, False)) as setter:
                    code, stdout, stderr = self.call_main("config", "set-max-parallel", str(value))
                self.assertEqual((0, ""), (code, stderr))
                setter.assert_called_once_with(self.source, value)
                self.assertIn(f"Saved global prompt ceiling: {value} children", stdout)

        for value in (0, 21):
            with self.subTest(value=value):
                raw = json.dumps({
                    "schema_version": 1,
                    "overrides": {},
                    "orchestration": {"max_children": value},
                }).encode("utf-8")
                with (
                    mock.patch.object(user_config, "_canonical_rows", return_value=[]),
                    mock.patch.object(user_config, "_read_atomic_target", return_value=(raw, None)),
                ):
                    with self.assertRaisesRegex(user_config.UserConfigError, "1 to 20"):
                        user_config.read_config(self.source)
                with self.assertRaisesRegex(user_config.UserConfigError, "1 to 20"):
                    user_config.set_max_children(self.source, value)
                with mock.patch.object(user_config, "set_max_children") as setter:
                    code, _, _ = self.call_main("config", "set-max-parallel", str(value))
                self.assertEqual(2, code)
                setter.assert_not_called()

    def test_slice_a_compact_verbose_and_json_output_contract(self):
        human = self.query("agents", "list")
        verbose = self.query("agents", "list", "--verbose")
        json_plain = self.query("agents", "list", "--json")
        json_verbose = self.query("agents", "list", "--json", "--verbose")
        self.assertEqual((0, 0, 0, 0), (
            human.returncode, verbose.returncode, json_plain.returncode, json_verbose.returncode,
        ))
        self.assertIn("agents list: ok", human.stdout)
        self.assertIn("Scope: global", human.stdout)
        self.assertRegex(human.stdout, r"(?m)^  kael\s+openai/")
        self.assertIn("canonical default", human.stdout)
        self.assertNotIn("schema_version", human.stdout)
        self.assertNotIn('"roles":', human.stdout)
        self.assertNotIn("sha256", human.stdout)
        status = self.query("status", "--target", str(self.target))
        self.assertEqual(0, status.returncode, status.stdout + status.stderr)
        self.assertIn("Installation: absent", status.stdout)
        self.assertIn("Integrity: unverified (metadata only; not verified)", status.stdout)
        self.assertIn("Next step: run 'olympus doctor' to verify installation integrity.", status.stdout)
        self.create_managed_install()
        project_config = self.query("config", "list", "--scope", "project", "--target", str(self.target))
        self.assertEqual(0, project_config.returncode, project_config.stdout + project_config.stderr)
        self.assertIn(f"Target: {self.target}", project_config.stdout)
        self.assertIn("Global prompt ceiling: 10 children", project_config.stdout)
        self.assertIn("not an effective project setting", project_config.stdout)
        check = self.query("config", "check")
        check_verbose = self.query("config", "check", "--verbose")
        self.assertEqual((0, 0), (check.returncode, check_verbose.returncode))
        self.assertIn("Renderer outputs: coherent", check.stdout)
        self.assertIn("model access: unknown", check.stdout)
        self.assertNotIn('"coherent":', check.stdout)
        self.assertIn("coherent: true", check_verbose.stdout)
        self.assertIn(str(self.source / "olympus/core/models.toml"), verbose.stdout)
        self.assertEqual(json.loads(json_plain.stdout), json.loads(json_verbose.stdout))
        for result in (json_plain, json_verbose):
            self.assertEqual(1, len(result.stdout.splitlines()))
            payload = json.loads(result.stdout)
            self.assertEqual({"schema_version", "operation", "result", "context", "data", "issues"}, set(payload))
            self.assertEqual(1, payload["schema_version"])
            self.assertEqual("agents list", payload["operation"])

    def test_slice_a_unknown_and_empty_human_sections_are_explicit(self):
        empty = {"operation": "agents list", "result": "ok", "context": {},
                 "data": {"roles": []}, "issues": []}
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            cli_emit(empty, False)
        self.assertIn("Assignments:\n  (none)", stdout.getvalue())
        self.assertEqual("", stderr.getvalue())

        unknown = {
            "operation": "doctor", "result": "blocked", "context": {"scope": "global"},
            "data": {
                "installation_state": "unknown", "integrity": "unverified",
                "verification": {"state": "unavailable"},
                "harnesses": {"opencode": {"state": "blocked", "root": str(self.target)}},
            },
            "issues": [{"code": "verification_unavailable", "message": "Verification was not established."}],
        }
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            cli_emit(unknown, False)
        text = stdout.getvalue()
        self.assertIn("Installation: unknown", text)
        self.assertIn("Integrity: unverified", text)
        self.assertIn("Verification: unavailable", text)
        self.assertIn("opencode: blocked", text)
        self.assertIn("verification_unavailable", stderr.getvalue())
        self.assertNotIn("schema_version", text)
        self.assertNotIn("sha256", text)

        setter = {
            "operation": "config set-max-parallel", "result": "ok", "context": {},
            "data": {"max_children": 2, "scope": "global", "preference_scope": "global",
                     "installed_agent_updated": False},
            "issues": [],
        }
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            cli_emit(setter, False)
        self.assertIn("Saved global prompt ceiling: 2 children (prompt policy only).", stdout.getvalue())
        self.assertIn("Installed agent: not updated (saved only)", stdout.getvalue())
        self.assertEqual(1, len(stdout.getvalue().splitlines()))
        self.assertNotIn("effective project", stdout.getvalue())
        self.assertEqual("", stderr.getvalue())
        setter["result"] = "blocked"
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            cli_emit(setter, False)
        self.assertNotIn("Saved ", stdout.getvalue())
        self.assertIn("No setting change confirmed.", stdout.getvalue())

    def test_slice_a_native_install_summary_keeps_actions_preservation_and_unknown_output(self):
        native_stdout = (
            "GLOBAL_INSTALL_DRY_RUN: opencode\n"
            "CREATE: agents/kael.md\n"
            "UPDATE: agents/kovan.md\n"
            "REMOVE: agents/old.md\n"
            "PRESERVE_DEFAULT_AGENT: user value or deletion\n"
            "A future native safety diagnostic\n"
        )
        response = {
            "operation": "install", "result": "preview", "context": {"scope": "global"},
            "data": {
                "mode": "dry-run", "engine": "scripts/launch-latest.ps1", "state": "preview",
                "effects": "target_read_only_preview; temporary/cache effects may remain",
                "installation_state": "not_installed", "native_stdout": native_stdout,
                "native_stderr": "Native warning: retained user configuration\n",
            },
            "issues": [],
        }
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            cli_emit(response, False)
        text = stdout.getvalue()
        self.assertIn("install: preview", text)
        self.assertNotIn("Installation: not_installed", text)
        self.assertIn("Target was not changed; temporary/cache effects may remain.", text)
        self.assertIn("Planned resources: create 1, update 1, remove 1", text)
        self.assertIn("PRESERVE_DEFAULT_AGENT: user value or deletion", text)
        self.assertIn("Native notice: A future native safety diagnostic", text)
        self.assertIn("Next step: review the native plan, then rerun with --execute", text)
        self.assertNotIn("agents/kael.md", text)
        self.assertIn("Native warning: retained user configuration", stderr.getvalue())

        verbose = io.StringIO()
        with redirect_stdout(verbose):
            cli_emit(response, False, verbose=True)
        self.assertIn(json.dumps(native_stdout, ensure_ascii=False), verbose.getvalue())

        response.update({
            "result": "ok",
            "data": {
                "mode": "execute", "engine": "scripts/launch-latest.ps1", "state": "ok",
                "effects": "native_engine_confirmed_success",
                "native_stdout": (
                    "OLYMPUS_RELEASE_SELECTED: tag=v0.11.0 immutable=true published_at=2026-11-18T00:00:00Z\n"
                    "OLYMPUS_GLOBAL_INSTALL: OPENCODE v0.11.0 NO_CHANGES "
                    "(15 managed resources; root=C:\\Users\\Ada\\OpenCode)\n"
                    "GLOBAL_DEFAULT_AGENT: kael selected on first install; later user choices and deletions preserved.\n"
                ),
            },
        })
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            cli_emit(response, False)
        text = stdout.getvalue()
        self.assertIn("install: ok", text)
        self.assertIn("Selected release: v0.11.0", text)
        self.assertIn("Native result: OPENCODE v0.11.0 NO_CHANGES (15 managed resources).", text)
        self.assertIn("later user choices and deletions preserved", text)
        self.assertIn("run 'olympus doctor' to verify the installation", text)
        self.assertNotIn("C:\\Users\\Ada", text)

        response.update({
            "operation": "uninstall", "result": "unconfirmed",
            "data": {"mode": "execute", "engine": "scripts/global-install.ps1",
                     "state": "unconfirmed", "effects": "unconfirmed_after_native_failure",
                     "native_stdout": "PRESERVE_USER_CONFIG: opencode.json\npartial native result\n"},
        })
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            cli_emit(response, False)
        text = stdout.getvalue()
        self.assertIn("uninstall: unconfirmed", text)
        self.assertIn("PRESERVE_USER_CONFIG: opencode.json", text)
        self.assertIn("Native notice: partial native result", text)
        self.assertIn("Effects are unconfirmed after native failure.", text)
        self.assertNotIn("uninstall: ok", text)

        response.update({
            "result": "blocked",
            "data": {"mode": "execute", "engine": "not_started", "state": "not_started",
                     "effects": "none_confirmed", "native_stderr": "PowerShell 7 is unavailable."},
            "issues": [{"code": "powershell_unavailable", "message": "No native operation was started."}],
        })
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            cli_emit(response, False)
        self.assertIn("uninstall: blocked", stdout.getvalue())
        self.assertIn("No effects confirmed.", stdout.getvalue())
        self.assertIn("no native engine was started", stdout.getvalue())
        self.assertIn("PowerShell 7 is unavailable.", stderr.getvalue())
        self.assertIn("No native operation was started.", stderr.getvalue())

    def test_slice_a_doctor_guidance_is_shared_by_compact_and_verbose_output(self):
        response = {
            "operation": "doctor", "result": "failed", "context": {"scope": "global"},
            "data": {},
            "issues": [{"code": "global_managed_file_drift", "message": "Managed path changed."}],
        }
        recommendation = (
            "Inspect the listed global managed path and preserve local edits; "
            "reconcile ownership before any update or uninstall."
        )
        for verbose in (False, True):
            stdout, stderr = io.StringIO(), io.StringIO()
            with self.subTest(verbose=verbose), redirect_stdout(stdout), redirect_stderr(stderr):
                cli_emit(response, False, verbose=verbose)
            self.assertEqual(1, stdout.getvalue().count(recommendation))

    def test_slice_a_apply_blocked_and_model_no_changes_are_compact(self):
        blocked = self.query(*self.config_apply_arguments())
        self.assertEqual(3, blocked.returncode, blocked.stdout + blocked.stderr)
        self.assertIn("config apply: blocked", blocked.stdout)
        self.assertIn("Resources to update (0):", blocked.stdout)
        self.assertIn("manifest_missing", blocked.stderr)
        self.assertNotIn("sha256", blocked.stdout)
        self.assertNotIn("managed_files", blocked.stdout)
        self.assertNotIn('"data":', blocked.stdout)

        blocked_json = self.query(*self.config_apply_arguments(), "--json", "--verbose")
        self.assertEqual(3, blocked_json.returncode)
        response = json.loads(blocked_json.stdout)
        self.assertEqual("blocked", response["result"])
        self.assertEqual("manifest_missing", response["issues"][0]["code"])
        self.assertEqual(1, len(blocked_json.stdout.splitlines()))


    def test_slice_a_check_renderer_interface_and_human_json(self):
        response = self.json_query("config", "check", "--harness", "opencode")
        self.assertTrue(response["data"]["coherent"])
        self.assertEqual(len(self.renderer.outputs_for(self.source, "opencode")), response["data"]["managed_outputs"])
        default_outputs = self.renderer.outputs_for(self.source, "opencode")
        self.assertEqual(default_outputs, self.renderer.outputs_for(self.source, "opencode", 10))
        for path, content in default_outputs.items():
            self.assertEqual(content.encode("utf-8"), path.read_bytes())
        one_child = self.renderer.outputs_for(self.source, "opencode", 1)[
            self.source / ".opencode/agents/kael.md"
        ]
        two_children = self.renderer.outputs_for(self.source, "opencode", 2)[
            self.source / ".opencode/agents/kael.md"
        ]
        self.assertIn("MAX_ACTIVE_CHILDREN = 1", one_child)
        self.assertIn("MAX_ACTIVE_CHILDREN = 2", two_children)
        twenty_children = self.renderer.outputs_for(self.source, "opencode", 20)[
            self.source / ".opencode/agents/kael.md"
        ]
        self.assertIn("MAX_ACTIVE_CHILDREN = 20", twenty_children)
        self.assertFalse(any(path.parent == self.source / ".opencode" / "commands" for path in default_outputs))
        human = self.query("config", "check", "--harness", "opencode", "--verbose")
        self.assertEqual(0, human.returncode)
        for key, value in response["data"].items():
            self.assertIn(f"{key}: {json.dumps(value, ensure_ascii=False)}", human.stdout)
        self.assertEqual("unknown", response["data"]["model_availability"])
        self.assertEqual("not_performed", response["data"]["installation_verification"])
        for harness in ("codex", "all"):
            self.json_query("config", "check", "--harness", harness, code=2)

    def test_slice_a_invalid_arguments_and_unavailable_commands(self):
        for arguments in (("models", "missing"), ("models", "set-family", "sol"),
                          ("agents", "set-model", "kael"), ("config", "recover"),
                          ("config", "apply"), ("doctor", "--scope", "invalid"),
                          ("config", "check", "--harness", "invalid"), ("models", "list", "--force"),
                          ("config", "check", "--harness", "codex"), ("config", "check", "--harness", "all"),
                          ("update", "--unsupported"), ("upgrade", "--unsupported"),
                          ("--source", "relative", "models", "list"),
                          ("models", "list", "--source", str(self.source)),
                          ("--version", "models", "list"), ("config",)):
            with self.subTest(arguments=arguments):
                response = self.json_query(*arguments, code=2)
                self.assertEqual("failed", response["result"])
                self.assertTrue(response["issues"])
        human = self.query("models", "list", "--bad")
        self.assertEqual(2, human.returncode)
        self.assertIn("--help", human.stderr)
        self.assertEqual(2, self.query("--check", "install").returncode)
        self.assertEqual(2, self.query("opencode", "native").returncode)

    def test_slice_a_invalid_source(self):
        response = self.json_query("--source", str(self.sandbox / "missing"), "models", "list", code=2)
        self.assertIn("Invalid source", response["issues"][0]["message"])

    def test_slice_a_malformed_toml(self):
        path = self.source / "olympus/core/models.toml"
        path.write_text("[malformed", encoding="utf-8")
        for arguments in (("models", "list"), ("config", "check")):
            response = self.json_query(*arguments, code=1)
            self.assertIn("models.toml", response["issues"][0]["message"])

    def test_slice_a_invalid_source_structure(self):
        (self.source / "olympus/core/models.toml").write_text('roles = "invalid"\n', encoding="utf-8")
        response = self.json_query("models", "list", code=1)
        self.assertEqual("failed", response["result"])

    def test_slice_a_roster_mismatch(self):
        (self.source / "olympus/roles/veyra.md").unlink()
        response = self.json_query("config", "check", code=1)
        self.assertIn("roster", response["issues"][0]["message"])

    def test_slice_a_output_drift_and_missing(self):
        path = self.source / ".opencode/agents/veyra.md"
        path.write_text("fixture drift", encoding="utf-8")
        response = self.json_query("config", "check", "--harness", "opencode", code=1)
        self.assertEqual("drift", response["issues"][0]["code"])
        path.unlink()
        response = self.json_query("config", "check", "--harness", "opencode", code=1)
        self.assertEqual("missing", response["issues"][0]["code"])

    def test_slice_a_status_absent_and_human_json(self):
        arguments = ("status", "--target", str(self.target))
        response = self.json_query(*arguments)
        self.assertEqual("absent", response["result"])
        self.assertEqual([], response["data"]["installed_harnesses"])
        human = self.query(*arguments, "--verbose")
        self.assertEqual(0, human.returncode)
        for key, value in response["data"].items():
            self.assertIn(f"{key}: {json.dumps(value, ensure_ascii=False)}", human.stdout)

    def test_slice_a_status_reported_never_verified(self):
        self.write_manifest()
        arguments = ("status", "--target", str(self.target), "--harness", "opencode")
        response = self.json_query(*arguments)
        self.assertEqual(["opencode"], response["data"]["installed_harnesses"])
        self.assertEqual("v0.4.9", response["data"]["recorded_version"])
        self.assertEqual("unverified", response["data"]["integrity"])
        self.assertEqual("unverified", response["data"]["ownership"])
        self.assertEqual("unknown", response["data"]["assignments"])
        human = self.query(*arguments, "--verbose")
        for key, value in response["data"].items():
            self.assertIn(f"{key}: {json.dumps(value, ensure_ascii=False)}", human.stdout)

    def test_slice_a_status_invalid_metadata(self):
        path = self.write_manifest()
        for value, code in (("{broken", 1), ("[]", 1),
                            (json.dumps({"schema_version": 2, "managed_files": []}), 1),
                            (json.dumps({"schema_version": 1, "managed_files": [], "installed_harnesses": []}), 3)):
            with self.subTest(value=value):
                path.write_text(value, encoding="utf-8")
                response = self.json_query("status", "--target", str(self.target), code=code)
                self.assertEqual("failed" if code == 1 else "blocked", response["result"])
                self.assertEqual("invalid", response["data"]["installation_state"])

    def test_slice_a_status_contradictory_manifests(self):
        self.write_manifest(["opencode"])
        self.write_manifest(["codex"])
        response = self.json_query("status", "--target", str(self.target), code=3)
        self.assertEqual("blocked", response["result"])
        self.assertEqual("contradictory", response["data"]["installation_state"])

    def test_slice_a_status_rejects_missing_current_metadata_without_writes(self):
        path = self.write_manifest(["opencode"])
        data = json.loads(path.read_text(encoding="utf-8"))
        del data["installed_harnesses"]
        path.write_text(json.dumps(data), encoding="utf-8")
        before = path.read_bytes()
        response = self.json_query("status", "--target", str(self.target), code=1)
        self.assertEqual("invalid", response["data"]["installation_state"])
        self.assertEqual(before, path.read_bytes())

    def test_slice_a_status_context_and_global_absent(self):
        for arguments in (("status",), ("status", "--target", "relative"),
                          ("status", "--target", str(self.source)),
                          ("status", "--scope", "global", "--target", str(self.target))):
            with self.subTest(arguments=arguments):
                self.json_query(*arguments, code=2)
        response = self.json_query("status", "--scope", "global")
        self.assertEqual("absent", response["result"])
        self.assertEqual("global", response["context"]["scope"])
        self.assertEqual("absent", response["data"]["harnesses"]["opencode"]["state"])

    def test_slice_a_pending_scratch_is_reported_not_repaired(self):
        scratch = self.source / ".olympus-cli-edit"
        scratch.mkdir()
        (scratch / "unconfirmed.txt").write_text("unrelated pending state", encoding="utf-8")
        response = self.json_query("models", "list")
        self.assertIn("unconfirmed", response["context"]["source_edit"])

    def test_slice_c_preview_lists_opencode_updates_without_writes(self):
        manifest_path = self.create_managed_install()
        old_path = self.target / ".opencode/agents/kael.md"
        old_bytes = b"previous managed OpenCode configuration\n"
        old_path.write_bytes(old_bytes)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        entry = next(item for item in manifest["managed_files"] if item["path"] == ".opencode/agents/kael.md")
        entry["sha256"] = hashlib.sha256(old_bytes).hexdigest()
        manifest_path.write_text(json.dumps(manifest) + "\n", encoding="utf-8")

        response = self.json_query(*self.config_apply_arguments("opencode"))
        self.assertEqual("ok", response["result"])
        self.assertTrue(response["data"]["apply_available"])
        self.assertEqual("ready", response["data"]["preview_state"])
        self.assertEqual("managed_paths_and_hashes_match", response["data"]["manifest"]["ownership"])
        changed = {item["path"]: item for item in response["data"]["changes"]}
        self.assertIn(".opencode/agents/kael.md", changed)
        self.assertEqual("update", changed[".opencode/agents/kael.md"]["action"])
        self.assertTrue(response["data"]["unchanged"])
        self.assertEqual([], response["data"]["preserved"]["resources"])
        self.assertEqual([], response["data"]["preserved"]["harnesses"])

        human = self.query(*self.config_apply_arguments("opencode"))
        self.assertEqual(0, human.returncode, human.stderr)
        self.assertIn("Resources to update (2):", human.stdout)
        self.assertIn(".opencode/agents/kael.md", human.stdout)
        self.assertIn(".opencode/orchestrator-install.json", human.stdout)
        self.assertIn("no target writes", human.stdout)

    def test_slice_c7_project_inventory_excludes_global_only_commands(self):
        expected = config_apply._render_managed_outputs(
            self.source.resolve(), self.renderer, ("opencode",),
        )["opencode"]
        command_paths = {
            ".opencode/commands/olympus.ultra.md",
            ".opencode/commands/olympus.performance.md",
            ".opencode/commands/olympus.performance-ultra.md",
        }
        roles = CURRENT_ROLE_IDS
        expected_inventory = {
            f".opencode/agents/{role}.md" for role in roles
        } | {
            ".opencode/plugins/olympus-activity/activity.ts",
            ".opencode/plugins/olympus-activity/tui.tsx",
            ".opencode/scripts/olympus-shell-deadline/index.ts",
            ".opencode/scripts/worktree-setup.ps1",
            "opencode.jsonc",
        }
        self.assertEqual(expected_inventory, set(expected))
        self.assertTrue(command_paths.isdisjoint(expected))

        manifest_path = self.create_managed_install()
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(expected_inventory, {item["path"] for item in manifest["managed_files"]})
        self.assertTrue(command_paths.isdisjoint(
            {item["path"] for item in manifest["managed_files"]}
        ))
        preview = self.json_query(*self.config_apply_arguments())
        self.assertEqual("ok", preview["result"])
        self.assertEqual([], preview["data"]["changes"])
        self.assertTrue(all(not (self.target / relative).exists() for relative in command_paths))

    def test_slice_c7_project_apply_uses_the_kael_prompt_ceiling_only(self):
        self.create_managed_install()
        Path(self.env["OLYMPUS_CONFIG_FILE"]).write_text(json.dumps({
            "schema_version": 1,
            "overrides": {},
            "orchestration": {"max_children": 2},
        }) + "\n", encoding="utf-8")

        arguments = self.config_apply_arguments()
        preview = self.json_query(*arguments)
        self.assertEqual("ok", preview["result"])
        changes = {item["path"]: item for item in preview["data"]["changes"]}
        rendered = self.renderer.outputs_for(self.source, "opencode", 2)
        kael_relative = ".opencode/agents/kael.md"
        expected_kael = rendered[self.source / kael_relative].encode("utf-8")
        self.assertIn("MAX_ACTIVE_CHILDREN = 2", expected_kael.decode("utf-8"))
        self.assertEqual(hashlib.sha256(expected_kael).hexdigest(),
                         changes[kael_relative]["proposed_sha256"])
        atlas_relative = ".opencode/agents/atlas.md"
        expected_atlas = rendered[self.source / atlas_relative].encode("utf-8")
        self.assertNotIn("MAX_ACTIVE_CHILDREN =", expected_atlas.decode("utf-8"))
        self.assertNotIn(atlas_relative, changes)

        applied = self.invoke_cli(*arguments[:-1], "--execute")
        self.assertEqual(0, applied.returncode, applied.stdout + applied.stderr)
        self.assertEqual(expected_kael, (self.target / kael_relative).read_bytes())
        self.assertEqual(expected_atlas, (self.target / atlas_relative).read_bytes())

    def test_slice_c7_project_apply_rejects_v010_manifest_before_writes(self):
        manifest_path = self.create_managed_install(version="v0.10.0")
        before = self.snapshot()
        preview = self.json_query(*self.config_apply_arguments(), code=3)
        self.assertEqual("legacy_project_manifest", preview["issues"][0]["code"])
        self.assertIn("uninstall with its source version", preview["issues"][0]["message"])
        executed = self.invoke_cli(*self.config_apply_arguments()[:-1], "--execute")
        self.assertEqual(3, executed.returncode, executed.stdout + executed.stderr)
        self.assertIn("legacy_project_manifest", executed.stdout + executed.stderr)
        self.assertEqual(before, self.snapshot())
        self.assertFalse((self.target / ".olympus-cli-edit.lock").exists())
        self.assertFalse((self.target / ".olympus-cli-config-apply").exists())
        self.assertTrue(manifest_path.is_file())

    def test_slice_c7_project_recovery_rejects_v010_manifest_receipt_without_writes(self):
        # Recovery gets the canonical trusted source from CLI preflight. Mirror
        # that boundary when calling internals directly (Windows TEMP may use
        # an 8.3 alias that is not a valid lexical containment base).
        trusted_source = self.source.resolve(strict=True)
        manifest_path = self.create_managed_install(version="v0.10.0")
        legacy_raw = manifest_path.read_bytes()
        current_data = json.loads(legacy_raw)
        current_data["installed_version"] = "local"
        current_raw = (json.dumps(current_data) + "\n").encode("utf-8")
        record_path = ".opencode/orchestrator-install.json"

        for legacy_side in ("old", "new"):
            with self.subTest(legacy_side=legacy_side):
                old_raw, new_raw = ((legacy_raw, current_raw) if legacy_side == "old"
                                    else (current_raw, legacy_raw))
                manifest_path.write_bytes(old_raw)
                old_hash, new_hash = hashlib.sha256(old_raw).hexdigest(), hashlib.sha256(new_raw).hexdigest()
                record = {
                    "state": "PREPARED",
                    "manifest_path": record_path,
                    "manifest_old_b64": base64.b64encode(old_raw).decode("ascii"),
                    "manifest_new_b64": base64.b64encode(new_raw).decode("ascii"),
                }
                file_map = {record_path: {"old_sha256": old_hash, "new_sha256": new_hash}}
                before = self.snapshot()
                with self.assertRaisesRegex(
                    config_apply_transaction.TransactionError, "Legacy project manifest receipt",
                ):
                    config_apply_transaction._manifest_maps(
                        self.target, record, file_map, {}, trusted_source, self.renderer,
                    )
                self.assertEqual(before, self.snapshot())

        manifest_path.write_bytes(legacy_raw)
        before = self.snapshot()
        with self.assertRaisesRegex(
            config_apply_transaction.TransactionError, "Legacy project manifest receipt",
        ):
            config_apply_transaction._settings_manifest_data(
                self.target, trusted_source,
                {"scope": "project", "manifest_path": record_path},
                legacy_raw, legacy_raw,
            )
        self.assertEqual(before, self.snapshot())

    def test_slice_c6_opencode_reports_custom_agent_and_independent_root_assignments(self):
        self.create_managed_install()
        veyra = self.canonical_role("veyra")
        kael = self.canonical_role("kael")
        agent_relative = ".opencode/agents/veyra.md"
        agent = self.outputs[self.source / agent_relative].replace(
            f'model: "{veyra["models"]["opencode"]}#{veyra["effort"]}"',
            'model: "vendor/custom-veyra#medium"', 1,
        ).encode("utf-8")
        self.assertIn(f'model: "{veyra["models"]["opencode"]}#{veyra["effort"]}"',
                      self.outputs[self.source / agent_relative])
        root_relative = "opencode.jsonc"
        root = self.outputs[self.source / root_relative].replace(
            f'  "model": "{kael["models"]["opencode"]}",',
            '  "model": "vendor/custom-root",', 1,
        ).encode("utf-8")
        self.update_managed_bytes(agent_relative, agent)
        self.update_managed_bytes(root_relative, root)

        response = self.json_query(*self.config_apply_arguments("opencode"))
        assignments = response["data"]["assignments"]
        role = next(item for item in assignments["roles"] if item["role"] == "veyra")
        self.assertEqual("partial", assignments["status"])
        self.assertEqual("managed_hash_verified_bytes", assignments["evidence"])
        self.assertEqual("unknown", assignments["family"])
        self.assertEqual({"model": "vendor/custom-veyra", "effort": "medium"},
                         role["harnesses"]["opencode"]["current"])
        self.assertEqual({"model": veyra["models"]["opencode"], "effort": veyra["effort"]},
                         role["harnesses"]["opencode"]["proposed"])
        self.assertEqual("unknown", role["family"]["current"])
        self.assertEqual(veyra["family"], role["family"]["proposed"])
        self.assertEqual({"model": "vendor/custom-root"}, assignments["roots"]["opencode"]["current"])
        self.assertEqual({"model": kael["models"]["opencode"]}, assignments["roots"]["opencode"]["proposed"])
        self.assertIn(f'  "model": "{kael["models"]["opencode"]}",',
                      self.outputs[self.source / root_relative])
        kael_role = next(item for item in assignments["roles"] if item["role"] == "kael")
        self.assertEqual("agent", kael_role["harnesses"]["opencode"]["representation"])
        self.assertEqual("selected", assignments["roots"]["opencode"]["state"])

        human = self.query(*self.config_apply_arguments("opencode"), "--verbose")
        self.assertEqual(0, human.returncode, human.stdout + human.stderr)
        self.assertIn(f"assignments: {json.dumps(assignments, ensure_ascii=False)}", human.stdout)

    def test_slice_c_fr008_execute_discloses_the_dry_run_assignments_before_writing(self):
        self.create_managed_install()
        veyra = self.canonical_role("veyra")
        relative = ".opencode/agents/veyra.md"
        canonical = self.outputs[self.source / relative]
        custom = canonical.replace(
            f'model: "{veyra["models"]["opencode"]}#{veyra["effort"]}"',
            'model: "vendor/custom-veyra#medium"', 1,
        )
        self.assertNotEqual(canonical, custom)
        self.update_managed_bytes(relative, custom.encode("utf-8"))

        # The explicit execution must show the same verified values as the read-only preview.
        arguments = self.config_apply_arguments("opencode")
        expected = self.json_query(*arguments)["data"]["assignments"]
        role = next(row for row in expected["roles"] if row["role"] == "veyra")
        self.assertEqual("vendor/custom-veyra", role["harnesses"]["opencode"]["current"]["model"])

        applied = self.invoke_cli(*arguments[:-1], "--execute", "--verbose")
        self.assertEqual(0, applied.returncode, applied.stdout + applied.stderr)
        disclosure = next(line.removeprefix("assignments: ") for line in applied.stdout.splitlines()
                          if line.startswith("assignments: "))
        self.assertEqual(expected, json.loads(disclosure))
        self.assertLess(applied.stdout.index("assignments: "), applied.stdout.index("execution: committed"))
        self.assertEqual(canonical.encode("utf-8"), (self.target / relative).read_bytes())

        # A no-op remains informative without rewriting the managed target.
        before_noop = self.snapshot()
        repeated = self.invoke_cli(*arguments[:-1], "--execute", "--verbose")
        self.assertEqual(0, repeated.returncode, repeated.stdout + repeated.stderr)
        self.assertIn("assignments: ", repeated.stdout)
        self.assertIn("execution: no_changes", repeated.stdout)
        self.assertEqual(before_noop, self.snapshot())

    def test_slice_c6_unsupported_opencode_envelopes_never_guess_values(self):
        self.create_managed_install()
        relative = ".opencode/agents/veyra.md"
        expected = self.outputs[self.source / relative]
        model = self.canonical_role("veyra")
        scalar = f'model: "{model["models"]["opencode"]}#{model["effort"]}"'
        variants = {
            "extra_field": expected.replace("\n---\n", "\nextra: true\n---\n", 1),
            "duplicate_model": expected.replace(scalar, scalar + "\nmodel: vendor/other", 1),
            "single_quoted_scalar": expected.replace(scalar, "model: 'vendor/quoted'", 1),
            "escaped_quoted_scalar": expected.replace(scalar, 'model: "vendor\\/quoted"', 1),
            "ambiguous_effort": expected.replace(scalar, 'model: "vendor/model#high#max"', 1),
            "bare_boolean": expected.replace(scalar, "model: true", 1),
            "bare_null": expected.replace(scalar, "model: null", 1),
            "bare_numeric": expected.replace(scalar, "model: 123", 1),
            "bare_identifier": expected.replace(scalar, "model: vendor/bare", 1),
            "missing_model": expected.replace(scalar + "\n", "", 1),
        }
        for name, value in variants.items():
            with self.subTest(case=name):
                self.update_managed_bytes(relative, value.encode("utf-8"))
                response = self.json_query(*self.config_apply_arguments("opencode"))
                self.assertEqual("ok", response["result"])
                self.assertTrue(response["data"]["apply_available"])
                data = response["data"]["assignments"]
                row = next(item for item in data["roles"] if item["role"] == "veyra")
                self.assertEqual("unsupported", row["harnesses"]["opencode"]["current_status"])
                self.assertIsNone(row["harnesses"]["opencode"]["current"])

        root_relative = "opencode.jsonc"
        root = self.outputs[self.source / root_relative]
        kael = self.canonical_role("kael")
        root_line = f'  "model": "{kael["models"]["opencode"]}",'
        malformed_root = root.replace(root_line, root_line + "\n  \"model\": \"vendor/duplicate\",", 1)
        self.update_managed_bytes(root_relative, malformed_root.encode("utf-8"))
        response = self.json_query(*self.config_apply_arguments("opencode"))
        self.assertEqual("ok", response["result"])
        self.assertTrue(response["data"]["apply_available"])
        assignments = response["data"]["assignments"]
        self.assertEqual("unsupported", assignments["roots"]["opencode"]["current_status"])
        self.assertIsNone(assignments["roots"]["opencode"]["current"])

    def test_slice_c6_quoted_boolean_like_opencode_model_is_a_string(self):
        self.create_managed_install()
        relative = ".opencode/agents/veyra.md"
        expected = self.outputs[self.source / relative]
        role = self.canonical_role("veyra")
        scalar = f'model: "{role["models"]["opencode"]}#{role["effort"]}"'
        self.update_managed_bytes(relative, expected.replace(scalar, 'model: "true"', 1).encode("utf-8"))
        response = self.json_query(*self.config_apply_arguments("opencode"))
        self.assertEqual("ok", response["result"])
        current = next(item for item in response["data"]["assignments"]["roles"] if item["role"] == "veyra")
        self.assertEqual("verified", current["harnesses"]["opencode"]["current_status"])
        self.assertEqual({"model": "true"}, current["harnesses"]["opencode"]["current"])

    def test_slice_c6_blocked_inventory_keeps_assignments_unknown(self):
        self.create_managed_install()
        resource = self.target / ".opencode/agents/veyra.md"
        resource.write_bytes(resource.read_bytes() + b"drift\n")
        response = self.json_query(*self.config_apply_arguments("opencode"), code=3)
        assignments = response["data"]["assignments"]
        self.assertEqual("unknown", assignments["status"])
        self.assertEqual("not_verified", assignments["evidence"])
        self.assertEqual([], assignments["roles"])
        self.assertIsNone(assignments["roots"]["opencode"]["current"])
        self.assertIn("managed_file_drift", {issue["code"] for issue in response["issues"]})

    def test_slice_c6_noop_assignments_leave_execution_plan_unchanged(self):
        manifest_path = self.create_managed_install(version="local")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["installed_from_commit"] = "unknown"
        manifest_path.write_text(json.dumps(manifest) + "\n", encoding="utf-8")
        response = self.json_query(*self.config_apply_arguments("opencode"))
        self.assertEqual("no_changes", response["result"])
        self.assertEqual("no_changes", response["data"]["preview_state"])
        self.assertEqual("partial", response["data"]["assignments"]["status"])
        _, plan_response, plan = self.execution_plan()
        self.assertEqual((), plan[0])
        self.assertEqual("no_changes", plan_response["data"]["preview_state"])

    def test_slice_c2_3_schema1_provenance_preview_is_read_only(self):
        manifest_path = self.create_managed_install()
        provenance = {
            "opencode": {"kind": "custom", "source_digest": "a" * 64},
            "codex": {"historical": ["opaque", 1]},
        }
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["harness_provenance"] = provenance
        manifest_path.write_text(json.dumps(manifest) + "\n", encoding="utf-8")
        before = manifest_path.read_bytes()

        response = self.json_query(*self.config_apply_arguments("opencode"))

        self.assertIn(response["result"], ("ok", "no_changes"))
        self.assertTrue(response["data"]["preview_only"])
        self.assertTrue(response["data"]["apply_available"])
        self.assertEqual(["opencode"], response["data"]["installed_harnesses"])
        self.assertEqual(before, manifest_path.read_bytes())

        execute = self.json_query(*self.config_apply_arguments("opencode"), "--execute", code=2)
        self.assertEqual("failed", execute["result"])
        self.assertEqual("invalid_arguments", execute["issues"][0]["code"])
        self.assertIn("--execute", execute["issues"][0]["message"])
        self.assertEqual(before, manifest_path.read_bytes())

    def test_slice_c_preview_blocks_manifest_hash_drift_and_writes_nothing(self):
        self.create_managed_install()
        path = self.target / ".opencode/agents/kael.md"
        path.write_bytes(path.read_bytes() + b"user edit\n")
        response = self.json_query(*self.config_apply_arguments(), code=3)
        self.assertEqual("blocked", response["result"])
        self.assertEqual([], response["data"]["changes"])
        self.assertIn("managed_file_drift", {item["code"] for item in response["issues"]})

    def test_slice_c_oversized_manifest_read_is_bounded_and_preview_is_read_only(self):
        limit = 2_000_000
        manifest_path = self.create_managed_install()
        manifest_path.write_bytes(b"x" * (limit * 2))
        reads = []
        original_fdopen = os.fdopen

        class ReadProbe:
            def __init__(self, stream):
                self.stream = stream

            def __enter__(self):
                return self

            def __exit__(self, *exc_info):
                return self.stream.__exit__(*exc_info)

            def read(self, size=-1):
                raw = self.stream.read(size)
                reads.append((size, len(raw)))
                return raw

            def fileno(self):
                return self.stream.fileno()

        def tracked_fdopen(*args, **kwargs):
            return ReadProbe(original_fdopen(*args, **kwargs))

        before = self.snapshot()
        with mock.patch("olympus.config_apply.os.fdopen", side_effect=tracked_fdopen):
            record, raw, blockers = config_apply._manifest_record(self.target)
        self.assertEqual(before, self.snapshot())
        self.assertIsNone(record)
        self.assertIsNone(raw)
        self.assertIn("manifest_too_large", {item["code"] for item in blockers})
        self.assertEqual([(limit + 1, limit + 1)], reads)

        response = self.json_query(*self.config_apply_arguments(), code=3)
        self.assertEqual("blocked", response["result"])
        self.assertTrue(response["data"]["preview_only"])
        self.assertFalse(response["data"]["apply_available"])
        self.assertEqual([], response["data"]["changes"])
        self.assertIn("manifest_too_large", {item["code"] for item in response["issues"]})

    def test_slice_c_preview_refuses_absent_install_or_harness_and_foreign_config(self):
        response = self.json_query(*self.config_apply_arguments(), code=3)
        self.assertIn("manifest_missing", {item["code"] for item in response["issues"]})

        self.create_managed_install()
        response = self.json_query(*self.config_apply_arguments("all"), code=2)
        self.assertEqual("failed", response["result"])
        self.assertEqual("invalid_arguments", response["issues"][0]["code"])

        (self.target / "opencode.json").write_text("user config\n", encoding="utf-8")
        response = self.json_query(*self.config_apply_arguments(), code=3)
        self.assertIn("unowned_destination_conflict", {item["code"] for item in response["issues"]})

    def test_slice_c_preview_rejects_codex_project_manifest_without_writes(self):
        manifest_path = self.create_managed_install(version=self.source_version)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["installed_harnesses"] = ["codex"]
        manifest_path.write_text(json.dumps(manifest) + "\n", encoding="utf-8")
        before = self.snapshot()
        response = self.json_query(*self.config_apply_arguments("opencode"), code=3)
        self.assertIn(response["issues"][0]["code"], {"invalid_manifest", "invalid_harnesses"})
        self.assertEqual(before, self.snapshot())

    def test_slice_c_preview_rejects_non_root_and_incoherent_source_without_writes(self):
        child = self.target / "child"
        child.mkdir()
        response = self.json_query(*self.config_apply_arguments(target=child), code=2)
        self.assertEqual("invalid_target", response["issues"][0]["code"])

        self.create_managed_install()
        generated = self.source / ".opencode/agents/kael.md"
        generated.write_text(generated.read_text(encoding="utf-8") + "source drift\n", encoding="utf-8")
        response = self.json_query(*self.config_apply_arguments(), code=3)
        self.assertIn("source_output_drift", {item["code"] for item in response["issues"]})

    def test_slice_c_project_target_omitted_is_controlled_and_read_only(self):
        cases = (
            ("config apply", ("config", "apply", "--scope", "project", "--harness", "opencode", "--dry-run")),
            ("doctor", ("doctor", "--scope", "project", "--harness", "opencode")),
        )
        for command, arguments in cases:
            with self.subTest(command=command, output="json"):
                response = self.json_query(*arguments, code=2)
                self.assertEqual("failed", response["result"])
                self.assertEqual("invalid_target", response["issues"][0]["code"])
            with self.subTest(command=command, output="human"):
                human = self.query(*arguments)
                self.assertEqual(2, human.returncode, human.stdout + human.stderr)
                self.assertNotIn("Traceback", human.stdout + human.stderr)
                self.assertIn("invalid_target", human.stderr)

    def test_slice_c_apply_without_dry_run_is_not_an_execution_path(self):
        arguments = ("config", "apply", "--scope", "project", "--target", str(self.target),
                     "--harness", "opencode", "--json")
        response = self.json_query(*arguments, code=2)
        self.assertEqual("failed", response["result"])

    def test_slice_c4_doctor_reports_absence_in_human_and_json_without_writes(self):
        arguments = ("doctor", "--scope", "project", "--target", str(self.target), "--harness", "opencode")
        response = self.json_query(*arguments)
        self.assertEqual("absent", response["result"])
        self.assertEqual("absent", response["data"]["installation_state"])
        self.assertEqual("absent", response["data"]["harnesses"]["opencode"])
        human = self.query(*arguments)
        self.assertEqual(0, human.returncode, human.stdout + human.stderr)
        self.assertIn("Installation: absent", human.stdout)
        self.assertIn("Integrity: unverified", human.stdout)
        self.assertNotIn("schema_version", human.stdout)
        self.assertNotIn("managed_files", human.stdout)

    def test_slice_c4_invalid_requests_and_manifest_ownership_are_read_only(self):
        invalid = self.query("doctor", "--scope", "global", "--target", str(self.target), "--harness", "opencode")
        self.assertEqual(2, invalid.returncode)
        invalid_path = self.json_query("doctor", "--scope", "project", "--target", "relative", "--harness", "opencode", code=2)
        self.assertEqual("invalid_target", invalid_path["issues"][0]["code"])

        manifest_path = self.create_managed_install(version=self.source_version)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["scope"] = "global"
        manifest_path.write_text(json.dumps(manifest) + "\n", encoding="utf-8")
        invalid_manifest = self.json_query("doctor", "--scope", "project", "--target", str(self.target),
                                           "--harness", "opencode", code=3)
        self.assertEqual("invalid", invalid_manifest["data"]["manifest_state"])
        self.assertEqual("invalid_manifest", invalid_manifest["issues"][0]["code"])
        auto_detected = self.json_query("doctor", code=3, entry="module_external")
        self.assertEqual("project", auto_detected["context"]["scope"])
        self.assertEqual(str(self.target.resolve()), auto_detected["context"]["target"])
        self.assertEqual("invalid", auto_detected["data"]["manifest_state"])
        self.assertEqual("invalid_manifest", auto_detected["issues"][0]["code"])

        manifest["scope"] = "project"
        manifest_path.write_text(json.dumps(manifest) + "\n", encoding="utf-8")
        args = cli_parser().parse_args(("doctor", "--scope", "project", "--target", str(self.target),
                                        "--harness", "opencode"))
        response = {}
        with mock.patch("olympus.doctor._windows_verifier_supported", return_value=True), \
             mock.patch("olympus.doctor.shutil.which", return_value="pwsh"), \
             mock.patch("olympus.doctor._powershell_7", return_value=False), \
             mock.patch("olympus.doctor._run_verify_only") as run_verify:
            code = doctor.diagnose(self.source, args, response, source_version=self.source_version,
                                   source_query=cli_source_query)
        self.assertEqual(3, code)
        self.assertEqual("verifier_version_unsupported", response["issues"][0]["code"])
        run_verify.assert_not_called()

        real_run = subprocess.run
        before = self.snapshot()
        for timed_out_stage in ("version check", "VerifyOnly"):
            with self.subTest(timed_out_stage=timed_out_stage):
                probe_calls = []

                def time_out_powershell(command, **options):
                    if command[0] != "pwsh":
                        return real_run(command, **options)
                    stage = "version check" if command[1] == "-Version" else "VerifyOnly"
                    probe_calls.append(stage)
                    timeout = options["timeout"]
                    self.assertGreater(timeout, 0)
                    if stage == timed_out_stage:
                        raise subprocess.TimeoutExpired(command, timeout)
                    return subprocess.CompletedProcess(command, 0, "PowerShell 7.4.0\n", "")

                with mock.patch("olympus.doctor._windows_verifier_supported", return_value=True), \
                     mock.patch("olympus.doctor.shutil.which", return_value="pwsh"), \
                     mock.patch("olympus.doctor.subprocess.run", side_effect=time_out_powershell):
                    timed_out = {}
                    self.assertEqual(3, doctor.diagnose(self.source, args, timed_out,
                                                        source_version=self.source_version,
                                                        source_query=cli_source_query))
                self.assertEqual("blocked", timed_out["result"])
                self.assertEqual("unavailable", timed_out["data"]["verification"]["state"])
                self.assertEqual("verification_unavailable", timed_out["issues"][0]["code"])
                self.assertIn(f"{timed_out_stage} timed out", timed_out["issues"][0]["message"])
                self.assertEqual(["version check"] if timed_out_stage == "version check"
                                 else ["version check", "VerifyOnly"], probe_calls)
                self.assertEqual(before, self.snapshot())

    def test_slice_c4_doctor_classifies_drift_and_invalid_inventory_without_writes(self):
        manifest_path = self.create_managed_install(version=self.source_version)
        managed = self.target / ".opencode/agents/veyra.md"
        original = managed.read_bytes()
        managed.write_bytes(original + b"foreign drift\n")
        drift_output = (f"OLYMPUS_VERIFY: {self.source_version} FAIL\n"
                        "OLYMPUS_VERIFY_REASON: MANAGED_FILE_MISMATCH\n"
                        "OLYMPUS_VERIFY_DETAIL: MANAGED_FILE_MISMATCH: Installed managed content differs from the requested release: .opencode/agents/veyra.md\n")
        args = cli_parser().parse_args(("doctor", "--scope", "project", "--target", str(self.target),
                                        "--harness", "opencode"))
        before = self.snapshot()
        with mock.patch("olympus.doctor._windows_verifier_supported", return_value=True), \
             mock.patch("olympus.doctor.shutil.which", return_value="pwsh"), \
             mock.patch("olympus.doctor._powershell_7", return_value=True), \
             mock.patch("olympus.doctor._run_verify_only", return_value=subprocess.CompletedProcess([], 1, drift_output, "")):
            drift = {}
            self.assertEqual(1, doctor.diagnose(self.source, args, drift, source_version=self.source_version,
                                                source_query=cli_source_query))
        self.assertEqual(before, self.snapshot())
        self.assertEqual("drift", drift["data"]["installation_state"])
        self.assertEqual("drift", drift["data"]["integrity"])
        self.assertEqual("managed_file_drift", drift["issues"][0]["code"])

        managed.write_bytes(original)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["managed_files"].append(dict(manifest["managed_files"][0]))
        manifest_path.write_text(json.dumps(manifest) + "\n", encoding="utf-8")
        invalid_output = (f"OLYMPUS_VERIFY: {self.source_version} FAIL\n"
                          "OLYMPUS_VERIFY_REASON: MANAGED_FILE_MISMATCH\n"
                          "OLYMPUS_VERIFY_DETAIL: MANAGED_FILE_MISMATCH: Installed managed file set differs for requested harness 'opencode'.\n")
        before = self.snapshot()
        with mock.patch("olympus.doctor._windows_verifier_supported", return_value=True), \
             mock.patch("olympus.doctor.shutil.which", return_value="pwsh"), \
             mock.patch("olympus.doctor._powershell_7", return_value=True), \
             mock.patch("olympus.doctor._run_verify_only", return_value=subprocess.CompletedProcess([], 1, invalid_output, "")):
            invalid = {}
            self.assertEqual(3, doctor.diagnose(self.source, args, invalid, source_version=self.source_version,
                                                source_query=cli_source_query))
        self.assertEqual(before, self.snapshot())
        self.assertEqual("invalid", invalid["data"]["manifest_state"])
        self.assertEqual("invalid_manifest", invalid["issues"][0]["code"])

    def test_slice_c4_doctor_diagnoses_a_c3_applied_project_read_only(self):
        self.assertEqual("'C:\\one''two'", doctor._powershell_literal("C:\\one'two"))
        self.create_managed_install(version=self.source_version)
        role = self.source / "olympus/roles/veyra.md"
        role.write_text(role.read_text(encoding="utf-8") + "\nC4 isolated fixture change.\n", encoding="utf-8")
        self.assertEqual(0, self.renderer.run(self.source, "render", "opencode"))
        applied = self.invoke_cli("config", "apply", "--scope", "project", "--target", str(self.target),
                                  "--harness", "opencode", "--execute")
        self.assertEqual(0, applied.returncode, applied.stdout + applied.stderr)
        self.assertIn("execution: committed", applied.stdout)

        arguments = ("doctor", "--scope", "project", "--target", str(self.target), "--harness", "opencode")
        if sys.platform == "win32" and doctor.shutil.which("pwsh"):
            expected_code = 0
            expected_state = "verified"
        else:
            expected_code = 3
            expected_state = "verification_unavailable"
        response = self.json_query(*arguments, code=expected_code)
        self.assertEqual(expected_state, response["data"]["installation_state"])
        self.assertEqual("local", response["data"]["recorded_version"])
        self.assertEqual("unknown", response["data"]["assignments"])
        if expected_code == 0:
            self.assertEqual("verified", response["data"]["integrity"])
            self.assertEqual("verified", response["data"]["harnesses"]["opencode"])
        else:
            self.assertEqual("platform_unqualified", response["issues"][0]["code"])
        human = self.query(*arguments, "--verbose")
        self.assertEqual(expected_code, human.returncode, human.stdout + human.stderr)
        for key, value in response["data"].items():
            self.assertIn(f"{key}: {json.dumps(value, ensure_ascii=False)}", human.stdout)

    @unittest.skipUnless(os.name == "nt", "Native project bootstrap is Windows-qualified only")
    def test_slice_c4_doctor_verifies_project_bootstrapped_with_legacy_console_encoding(self):
        if shutil.which("pwsh") is None:
            self.skipTest("PowerShell 7 is unavailable")

        # Isolate renderer transport from Git's own legacy-console path decoding.
        ascii_target = self.sandbox / "bootstrap project"
        self.target.rename(ascii_target)
        self.target = ascii_target

        Path(self.env["OLYMPUS_CONFIG_FILE"]).write_text(json.dumps({
            "schema_version": 1, "overrides": {}, "orchestration": {"max_children": 8},
        }), encoding="utf-8")
        fake_bin = self.sandbox / "fake-bin"
        fake_bin.mkdir()
        (fake_bin / "opencode.cmd").write_bytes(
            b'@echo off\r\nif "%1"=="--version" (echo opencode fixture&exit /b 0)\r\nexit /b 2\r\n'
        )
        environment = self.env.copy()
        environment["PATH"] = str(fake_bin) + os.pathsep + environment.get("PATH", "")

        def bootstrap():
            # Force the historic OEM code page independently of CI console defaults.
            script = (
                "[Console]::OutputEncoding = [Text.Encoding]::GetEncoding(850); "
                f"& {doctor._powershell_literal(str(self.source / 'scripts/bootstrap.ps1'))} "
                f"-Target {doctor._powershell_literal(str(self.target))} "
                f"-SourceVersion {doctor._powershell_literal(self.source_version)}"
            )
            return subprocess.run(
                ["pwsh", "-NoProfile", "-NonInteractive", "-Command", script],
                cwd=self.source, env=environment, capture_output=True, text=True,
                encoding="utf-8", errors="replace", check=False, timeout=45,
            )

        installed = bootstrap()
        self.assertEqual(0, installed.returncode, installed.stdout + installed.stderr)
        arguments = ("doctor", "--scope", "project", "--target", str(self.target), "--harness", "opencode")
        def snapshot_managed_inputs():
            paths = (self.source, *self.source.rglob("*"), self.target, *self.target.rglob("*"),
                     Path(self.env["OLYMPUS_CONFIG_FILE"]))
            return {path: (path.stat().st_mtime_ns, path.read_bytes() if path.is_file() else None)
                    for path in paths}

        def diagnose(expected_code):
            before = snapshot_managed_inputs()
            result = self.invoke_cli(*arguments, "--json")
            self.assertEqual(before, snapshot_managed_inputs(), "Doctor modified source, target, or configuration")
            self.assertEqual(expected_code, result.returncode, result.stdout + result.stderr)
            return json.loads(result.stdout)

        diagnosed = diagnose(0)
        self.assertEqual("verified", diagnosed["data"]["integrity"])
        manifest = json.loads((self.target / ".opencode/orchestrator-install.json").read_bytes())
        hashes = {entry["path"]: entry["sha256"] for entry in manifest["managed_files"]}
        for role, prompt in self.renderer.rendered_primaries(self.source, 8).items():
            relative = f".opencode/agents/{role}.md"
            actual = (self.target / relative).read_bytes()
            self.assertEqual(prompt.encode("utf-8"), actual)
            self.assertEqual(hashlib.sha256(actual).hexdigest(), hashes[relative])

        atlas = self.target / ".opencode/agents/atlas.md"
        atlas.write_bytes(atlas.read_bytes() + b"\nreal drift\n")
        drift = diagnose(1)
        self.assertEqual("drift", drift["data"]["integrity"])
        self.assertEqual("managed_file_drift", drift["issues"][0]["code"])

    def test_slice_c3_explicit_apply_updates_selected_harness_and_is_idempotent(self):
        manifest_path = self.create_managed_install()
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        provenance = {"opencode": {"kind": "custom", "source_digest": "a" * 64},
                     "codex": {"historical": {"opaque": True}}}
        manifest["harness_provenance"] = provenance
        manifest_path.write_text(json.dumps(manifest) + "\n", encoding="utf-8")
        custom = self.target / ".opencode/custom-user-file.md"
        custom.parent.mkdir(parents=True, exist_ok=True)
        custom.write_text("preserve me\n", encoding="utf-8")
        kael = self.target / ".opencode/agents/kael.md"
        kael.write_bytes(b"old managed content\n")
        current_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        next(item for item in current_manifest["managed_files"] if item["path"] == ".opencode/agents/kael.md")["sha256"] = hashlib.sha256(kael.read_bytes()).hexdigest()
        manifest_path.write_text(json.dumps(current_manifest) + "\n", encoding="utf-8")

        result = self.invoke_cli("config", "apply", "--scope", "project", "--target", str(self.target),
                                 "--harness", "opencode", "--execute")
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("execution: committed", result.stdout)
        self.assertEqual(self.outputs[self.source / ".opencode/agents/kael.md"].encode("utf-8"), kael.read_bytes())
        self.assertEqual("preserve me\n", custom.read_text(encoding="utf-8"))
        updated = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual("local", updated["installed_version"])
        self.assertEqual("unknown", updated["installed_from_commit"])
        self.assertEqual(provenance, updated["harness_provenance"])
        self.assertFalse((self.target / ".olympus-cli-config-apply").exists())
        self.assertTrue((self.target / ".olympus-cli-edit.lock").is_file())

        before_noop = self.snapshot()
        repeated = self.invoke_cli("config", "apply", "--scope", "project", "--target", str(self.target),
                                   "--harness", "opencode", "--execute")
        self.assertEqual(0, repeated.returncode, repeated.stdout + repeated.stderr)
        self.assertIn("execution: no_changes", repeated.stdout)
        self.assertEqual(before_noop, self.snapshot(), "Idempotent apply must not rewrite a no-op target")

    def test_slice_c3_execute_rejects_drift_before_lock_or_target_writes(self):
        self.create_managed_install()
        managed = self.target / ".opencode/agents/kael.md"
        managed.write_bytes(managed.read_bytes() + b"user drift\n")
        before = self.snapshot()
        result = self.invoke_cli("config", "apply", "--scope", "project", "--target", str(self.target),
                                 "--harness", "opencode", "--execute")
        self.assertEqual(3, result.returncode, result.stdout + result.stderr)
        self.assertIn("managed_file_drift", result.stdout + result.stderr)
        self.assertFalse((self.target / ".olympus-cli-edit.lock").exists())
        self.assertEqual(before, self.snapshot())

    def test_slice_c3_execute_rejects_invalid_ownership_and_linked_resources(self):
        manifest_path = self.create_managed_install()
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["managed_files"].append(dict(manifest["managed_files"][0]))
        manifest_path.write_text(json.dumps(manifest) + "\n", encoding="utf-8")
        invalid_before = self.snapshot()
        invalid = self.invoke_cli("config", "apply", "--scope", "project", "--target", str(self.target),
                                  "--harness", "opencode", "--execute")
        self.assertEqual(3, invalid.returncode, invalid.stdout + invalid.stderr)
        self.assertFalse((self.target / ".olympus-cli-edit.lock").exists())
        self.assertEqual(invalid_before, self.snapshot())

        # Restore valid ownership, then replace one managed regular file by a
        # link whose bytes still match the manifest.
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["managed_files"].pop()
        manifest_path.write_text(json.dumps(manifest) + "\n", encoding="utf-8")
        managed = self.target / ".opencode/agents/kael.md"
        external = self.sandbox / "linked managed output"
        external.write_bytes(managed.read_bytes())
        managed.unlink()
        try:
            os.symlink(external, managed)
        except (OSError, NotImplementedError) as error:
            self.skipTest(f"Host cannot create the symlink safety fixture: {error}")
        before_link_check = self.snapshot()
        linked = self.invoke_cli("config", "apply", "--scope", "project", "--target", str(self.target),
                                 "--harness", "opencode", "--execute")
        self.assertEqual(3, linked.returncode, linked.stdout + linked.stderr)
        self.assertFalse((self.target / ".olympus-cli-edit.lock").exists())
        self.assertEqual(before_link_check, self.snapshot())

    def test_slice_c3_partial_failure_rolls_back_and_preserves_evidence_on_interruption(self):
        manifest_target = self.create_managed_install()
        kael_path = self.target / ".opencode/agents/kael.md"
        kael_old = b"previous valid managed configuration\n"
        kael_path.write_bytes(kael_old)
        manifest_data = json.loads(manifest_target.read_text(encoding="utf-8"))
        next(item for item in manifest_data["managed_files"] if item["path"] == ".opencode/agents/kael.md")["sha256"] = hashlib.sha256(kael_old).hexdigest()
        manifest_target.write_text(json.dumps(manifest_data) + "\n", encoding="utf-8")
        args, response, plan = self.execution_plan()
        changes, manifest_path, manifest_old, manifest_new = plan
        manifest_target = self.target / manifest_path
        original_replace = os.replace
        failed = False

        def fail_manifest_replace(source, destination):
            nonlocal failed
            if Path(destination) == manifest_target and not failed:
                failed = True
                raise OSError("fixture replacement failure")
            return original_replace(source, destination)

        with mock.patch("olympus.config_apply_transaction.os.replace", side_effect=fail_manifest_replace):
            with self.assertRaises(config_apply_transaction.TransactionError) as failure:
                config_apply_transaction.commit(
                    self.target, self.source, changes, manifest_path, manifest_old, manifest_new,
                    lambda: (changes, manifest_old, manifest_new),
                )
        self.assertEqual(1, failure.exception.code)
        self.assertIn("rollback was confirmed", str(failure.exception))
        self.assertEqual([], list((self.target / ".olympus-cli-config-apply").glob("**/*")))
        self.assertFalse((self.target / ".olympus-cli-config-apply").exists())
        self.assertEqual(manifest_old, manifest_target.read_bytes())
        self.assertEqual(kael_old, kael_path.read_bytes())

        # Simulate termination immediately after a target replacement: the OS
        # releases the stable lock and explicit recovery rolls the PREPARED batch back.
        failed = False

        def interrupt_after_manifest_replace(source, destination):
            nonlocal failed
            result = original_replace(source, destination)
            if Path(destination) == manifest_target and not failed:
                failed = True
                raise KeyboardInterrupt
            return result

        with mock.patch("olympus.config_apply_transaction.os.replace", side_effect=interrupt_after_manifest_replace):
            with self.assertRaises(KeyboardInterrupt):
                config_apply_transaction.commit(
                    self.target, self.source, changes, manifest_path, manifest_old, manifest_new,
                    lambda: (changes, manifest_old, manifest_new),
                )
        project_record = self.target / ".olympus-cli-config-apply/record.json"
        self.assertTrue(project_record.is_file())
        self.assertEqual(1, json.loads(project_record.read_text(encoding="utf-8"))["schema_version"])
        recovered = self.invoke_cli("config", "recover", "--scope", "project", "--target", str(self.target))
        self.assertEqual(0, recovered.returncode, recovered.stdout + recovered.stderr)
        self.assertIn("rolled_back", recovered.stdout)
        self.assertEqual(manifest_old, manifest_target.read_bytes())
        self.assertEqual(kael_old, kael_path.read_bytes())
        self.assertFalse((self.target / ".olympus-cli-config-apply").exists())

    def test_slice_a_explicit_source_and_python_launcher(self):
        response = self.json_query("--source", str(self.source), "models", "list", entry="python_launcher")
        self.assertEqual(str(self.source), response["context"]["source"])
        response = self.json_query("models", "list", entry="python_launcher")
        self.assertEqual(str(self.source), response["context"]["source"])
        self.json_query("models", "bad", code=2, entry="python_launcher")

    def smoke_entry(self, entry):
        self.assertGreaterEqual(sys.version_info, (3, 11))
        result = self.query("--help", entry=entry)
        self.assertEqual(0, result.returncode, result.stderr)
        for command in ("agents", "models", "olympus ui"):
            self.assertRegex(result.stdout, rf"(?m)^  {command} +")
        for arguments in (("models", "list"), ("config", "check"),
                          ("status", "--scope", "project", "--target", str(self.target))):
            with self.subTest(entry=entry, arguments=arguments):
                response = self.json_query("--source", str(self.source), *arguments, entry=entry)
                self.assertEqual(str(self.source), response["context"]["source"])
                human = self.query("--source", str(self.source), *arguments, "--verbose", entry=entry)
                self.assertEqual(0, human.returncode, human.stderr)
                self.assertIn(str(self.source), human.stdout)
                if arguments[0] == "models":
                    self.assertEqual(
                        CURRENT_ROLE_IDS,
                        {row["role"] for row in response["data"]["roles"]},
                    )
                    for row in response["data"]["roles"]:
                        for value in (row["identity"], row["family"], row["effort"], *row["models"].values()):
                            self.assertIn(value, human.stdout)
                else:
                    for key, value in response["data"].items():
                        self.assertIn(f"{key}: {json.dumps(value, ensure_ascii=False)}", human.stdout)
                if arguments[0] == "status":
                    self.assertEqual(str(self.target), response["context"]["target"])
                    self.assertEqual("absent", response["result"])
        # The launcher's default source must remain its checkout even from target cwd.
        self.assertEqual(str(self.source), self.json_query("models", "list", entry=entry)["context"]["source"])
        self.json_query("models", "bad", code=2, entry=entry)
        self.assertEqual("absent", self.json_query("status", "--scope", "global", entry=entry)["result"])
        # Fixture drift prepared outside the snapshot window; verify exit propagation.
        (self.source / ".opencode/agents/veyra.md").write_text("fixture drift", encoding="utf-8")
        self.json_query("config", "check", "--harness", "opencode", code=1, entry=entry)

    def test_slice_a_module_external_context(self):
        self.smoke_entry("module_external")

    @unittest.skipUnless(os.name == "nt", "Native .cmd execution requires Windows")
    def test_slice_a_windows_native_launcher(self):
        self.smoke_entry("windows_launcher")

    @unittest.skipUnless(os.name == "posix", "Native POSIX execution requires Linux CI evidence")
    def test_slice_a_posix_launcher(self):
        self.assertTrue(os.access(ROOT / "scripts/olympus", os.X_OK), "Prepare the checkout launcher executable before tests")
        self.assertTrue(os.access(self.source / "scripts/olympus", os.X_OK))
        self.smoke_entry("posix_launcher")

    def test_slice_c5_parser_and_root_version_are_separate(self):
        self.assertTrue(cli_parser().parse_args(("--version",)).version)
        for arguments in (("install",), ("install", "--dry-run"), ("install", "--execute"),
                          ("uninstall",), ("uninstall", "--dry-run"), ("uninstall", "--execute")):
            with self.subTest(arguments=arguments):
                args = cli_parser().parse_args(arguments)
                for name in ("scope", "harness", "target", "release_version"):
                    self.assertFalse(hasattr(args, name))
        self.assertTrue(cli_parser().parse_args(("install", "--dry-run")).dry_run)
        self.assertTrue(cli_parser().parse_args(("uninstall", "--execute")).execute)

    def test_slice_c5_isolated_profile_migration(self):
        old = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        manifest = self.create_global_managed_install()["opencode"]
        new = self.sandbox / "new profile"
        os.environ["OLYMPUS_OPENCODE_CONFIG_DIR"] = str(new)
        os.environ["OPENCODE_CONFIG_DIR"] = str(old)
        args = ("install", "--migrate-from", str(old), "--json")
        calls = []

        def engine(source, command, response, *, emit, as_json, root):
            calls.append((command.command, root, command.dry_run))
            if command.command == "install" and not command.dry_run:
                # Concurrent preference change after the new profile commits.
                shutil.copytree(old, new)
                manifest.write_bytes(manifest.read_bytes() + b" ")
            response["result"] = "preview" if command.dry_run else "ok"
            emit(response, as_json)
            return 0

        with mock.patch.object(install_routing, "_native", side_effect=engine):
            pending = old / ".olympus-cli-config-apply"
            pending.mkdir()
            self.assertNotEqual(0, self.call_main(*args, "--execute")[0])
            self.assertFalse(calls)
            pending.rmdir()
            conflict = old / "opencode.json"
            conflict.write_text("{}", encoding="utf-8")
            self.assertNotEqual(0, self.call_main(*args, "--execute")[0])
            self.assertFalse(calls)
            conflict.unlink()
            before = self.snapshot()
            code, output, _ = self.call_main(*args, "--dry-run")
            self.assertEqual((0, "preview"), (code, json.loads(output)["result"]))
            self.assertEqual(calls, [("uninstall", old, True), ("install", new, True)])
            self.assertEqual(before, self.snapshot())
            calls.clear()
            code, output, _ = self.call_main(*args, "--execute")
            self.assertEqual((4, "unconfirmed"), (code, json.loads(output)["result"]))
            self.assertEqual(calls, [("uninstall", old, True), ("install", new, False)])
            self.assertTrue(manifest.exists())
            self.assertTrue((new / manifest.relative_to(old)).exists())
            calls.clear()
            (old / "agents/kael.md").write_text("personal edits", encoding="utf-8")
            self.assertNotEqual(0, self.call_main(*args, "--execute")[0])
            for overlap in (old, old.parent, old / "nested"):
                os.environ["OLYMPUS_OPENCODE_CONFIG_DIR"] = str(overlap)
                self.assertEqual(3, self.call_main(*args, "--execute")[0])
            self.assertFalse(calls)

    def test_slice_c5_invalid_requests_do_not_start_subprocesses(self):
        invalid = (
            ("install", "--scope", "project"),
            ("install", "--harness", "codex"),
            ("install", "--target", str(self.target)),
            ("install", "--version", "v1.2.3"),
            ("install", "--migrate-from", str(self.target)),
            ("install", "--migrate-from", str(self.target), "--force", "--execute"),
            ("uninstall", "--scope", "project", "--target", str(self.target)),
            ("uninstall", "--harness", "all"),
            ("update", "--scope", "project"),
        )
        before = self.snapshot()
        with mock.patch("olympus.install_routing.subprocess.run") as run_process, \
             mock.patch("olympus.install_routing.shutil.which") as find_pwsh:
            for arguments in invalid:
                with self.subTest(arguments=arguments):
                    code, stdout, stderr = self.call_main(*arguments)
                    self.assertIn(code, (2, 3))
                    self.assertTrue(stderr.strip())
                    if "--migrate-from" not in arguments:
                        self.assertEqual("", stdout)
                        self.assertIn("--help", stderr)
            run_process.assert_not_called()
            find_pwsh.assert_not_called()
        self.assertEqual(before, self.snapshot())

    def test_slice_c5_platform_and_missing_pwsh_block_without_engine(self):
        arguments = ("uninstall", "--dry-run", "--json")
        for platform in ("darwin",):
            with self.subTest(platform=platform), \
                 mock.patch("olympus.install_routing.sys.platform", platform), \
                 mock.patch("olympus.install_routing.subprocess.run") as run_process, \
                 mock.patch("olympus.install_routing.shutil.which") as find_pwsh:
                code, stdout, _ = self.call_main(*arguments)
                response = json.loads(stdout)
                self.assertEqual(3, code)
                self.assertEqual("platform_unqualified", response["issues"][0]["code"])
            run_process.assert_not_called()
            find_pwsh.assert_not_called()

        with mock.patch("olympus.install_routing.sys.platform", "win32"), \
             mock.patch("olympus.install_routing.shutil.which", return_value=None), \
             mock.patch("olympus.install_routing.subprocess.run") as run_process:
            code, stdout, _ = self.call_main(*arguments)
            self.assertEqual(3, code)
            self.assertEqual("powershell_unavailable", json.loads(stdout)["issues"][0]["code"])
            run_process.assert_not_called()

    def test_slice_c5_linux_install_route_uses_isolated_python_launcher_and_captures_json(self):
        native = {
            "schema_version": 1, "operation": "uninstall", "result": "preview",
            "context": {"kind": "native_install_routing"},
            "data": {"engine": "scripts/launch-latest.py", "native_stdout": "", "native_stderr": ""},
            "issues": [],
        }
        emitted = []
        args = argparse.Namespace(command="uninstall", dry_run=True)
        with mock.patch("olympus.install_routing.sys.platform", "linux"), \
             mock.patch("olympus.install_routing.os.name", "posix"), \
             mock.patch(
                 "olympus.install_routing.subprocess.run",
                 return_value=subprocess.CompletedProcess([], 0, json.dumps(native), ""),
             ) as run_process, \
             mock.patch("olympus.install_routing.shutil.which") as find_pwsh:
            code = install_routing.run(
                self.source, args, {}, emit=lambda response, as_json: emitted.append((response, as_json)),
                as_json=True,
            )
        self.assertEqual(0, code)
        self.assertEqual("preview", emitted[0][0]["result"])
        self.assertTrue(emitted[0][1])
        command = run_process.call_args.args[0]
        self.assertEqual(sys.executable, command[0])
        self.assertEqual(["-I", "-S", "-B"], command[1:4])
        self.assertEqual(str(self.source / "scripts/launch-latest.py"), command[4])
        self.assertEqual(["uninstall", "--_response", "--dry-run"], command[5:])
        self.assertEqual(1200, run_process.call_args.kwargs["timeout"])
        self.assertTrue(run_process.call_args.kwargs["capture_output"])
        self.assertFalse(run_process.call_args.kwargs["shell"])
        find_pwsh.assert_not_called()

    def test_slice_c5_linux_release_unconfirmed_exit_is_preserved(self):
        native = {
            "schema_version": 1, "operation": "install", "result": "unconfirmed",
            "context": {"kind": "native_install_routing"},
            "data": {
                "engine": "scripts/launch-latest.py", "native_stdout": "",
                "native_stderr": "cleanup is pending", "state": "unconfirmed",
            },
            "issues": [{"code": "lifecycle_unconfirmed", "message": "cleanup is pending"}],
        }
        emitted = []
        with mock.patch("olympus.install_routing.sys.platform", "linux"), \
             mock.patch("olympus.install_routing.os.name", "posix"), \
             mock.patch(
                 "olympus.install_routing.subprocess.run",
                 return_value=subprocess.CompletedProcess([], 4, json.dumps(native), ""),
             ):
            code = install_routing.run(
                self.source, argparse.Namespace(command="install", dry_run=False), {},
                emit=lambda response, as_json: emitted.append(response), as_json=True,
            )
        self.assertEqual(4, code)
        self.assertEqual("unconfirmed", emitted[0]["result"])
        self.assertEqual("cleanup is pending", emitted[0]["data"]["native_stderr"])

    def test_slice_c5_force_install_uses_local_linux_engine(self):
        # Resolve the real host path before mocking the platform. On Windows,
        # changing os.name while constructing a Path selects the wrong flavor.
        source = self.source.resolve()
        native = {"schema_version": 1, "operation": "install", "result": "ok",
                  "context": {}, "data": {}, "issues": []}
        emitted = []
        with (
            mock.patch("olympus.install_routing.sys.platform", "linux"),
            mock.patch("olympus.install_routing.os.name", "posix"),
            mock.patch("olympus.install_routing.subprocess.run",
                       return_value=subprocess.CompletedProcess([], 0, json.dumps(native), "")) as run_process,
            mock.patch("olympus.install_routing.shutil.which") as find_pwsh,
        ):
            code = install_routing.run(
                source, argparse.Namespace(command="install", dry_run=False, force=True), {},
                emit=lambda response, as_json: emitted.append(response), as_json=True,
            )
        self.assertEqual(0, code)
        self.assertEqual("ok", emitted[0]["result"])
        command = run_process.call_args.args[0]
        self.assertEqual(
            [sys.executable, "-I", "-S", "-B", str(source / "scripts/launch-latest.py"),
             "install", "--_response", "--_resources-only", "--force"],
            command,
        )
        run_process.assert_called_once()
        find_pwsh.assert_not_called()

    def test_slice_c5_force_install_uses_local_windows_engine(self):
        source = self.source.resolve()
        with (
            mock.patch("olympus.install_routing.sys.platform", "win32"),
            mock.patch("olympus.install_routing.shutil.which", return_value="pwsh"),
            mock.patch("olympus.install_routing._powershell_version",
                       return_value=(True, "PowerShell 7.5.0", "")),
            mock.patch("olympus.install_routing.subprocess.run",
                       return_value=subprocess.CompletedProcess([], 0, "ready", "")) as run_process,
        ):
            code, stdout, _ = self.call_main("install", "--force", "--json")
        self.assertEqual(0, code)
        self.assertEqual("ok", json.loads(stdout)["result"])
        command = run_process.call_args.args[0]
        self.assertEqual(str(source / "scripts/global-install.ps1"), command[4])
        self.assertIn("-Force", command)
        self.assertIn("-Update", command)
        self.assertEqual(self.source_version, command[command.index("-SourceVersion") + 1])
        run_process.assert_called_once()

    def test_slice_c5_force_preview_cannot_reach_native_writer(self):
        before = self.snapshot()
        with (
            mock.patch("olympus.install_routing.run") as route,
            mock.patch("olympus.install_routing.subprocess.run") as run_process,
        ):
            code, stdout, _ = self.call_main("install", "--force", "--dry-run", "--json")
        self.assertEqual(2, code)
        self.assertEqual("failed", json.loads(stdout)["result"])
        route.assert_not_called()
        run_process.assert_not_called()
        self.assertEqual(before, self.snapshot())

    def test_slice_c5_powershell_probe_is_bounded_and_requires_v7(self):
        with mock.patch("olympus.install_routing.subprocess.run",
                        return_value=subprocess.CompletedProcess([], 0, "PowerShell 5.1.0\n", "")) as run_process:
            supported, version, issue = install_routing._powershell_version("pwsh")
        self.assertFalse(supported)
        self.assertEqual("PowerShell 5.1.0", version)
        self.assertIn("PowerShell 7", issue)
        self.assertEqual(10, run_process.call_args.kwargs["timeout"])
        self.assertFalse(run_process.call_args.kwargs["shell"])
        self.assertNotEqual(os.environ.get("USERPROFILE"), run_process.call_args.kwargs["env"]["USERPROFILE"])
        self.assertEqual("1", run_process.call_args.kwargs["env"]["PYTHONDONTWRITEBYTECODE"])

        with mock.patch("olympus.install_routing.subprocess.run",
                        side_effect=subprocess.TimeoutExpired(["pwsh", "-Version"], 10)) as run_process:
            supported, version, issue = install_routing._powershell_version("pwsh")
        self.assertFalse(supported)
        self.assertEqual("", version)
        self.assertIn("timed out", issue)
        run_process.assert_called_once()

    def test_slice_c5_argv_is_literal_and_dry_run_keeps_one_json_document(self):
        before = self.snapshot()
        completed = subprocess.CompletedProcess([], 0, "native preview\n", "native diagnostic\n")
        with mock.patch("olympus.install_routing.sys.platform", "win32"), \
             mock.patch("olympus.install_routing.shutil.which", return_value="C:/PowerShell/pwsh.exe"), \
             mock.patch("olympus.install_routing._powershell_version", return_value=(True, "PowerShell 7.5.0", "")), \
              mock.patch("olympus.install_routing.subprocess.run", return_value=completed) as run_process:
            code, stdout, stderr = self.call_main(
                "install", "--dry-run", "--json",
            )
        response = json.loads(stdout)
        command = run_process.call_args.args[0]
        self.assertEqual(0, code)
        self.assertEqual("preview", response["result"])
        self.assertEqual(0, response["data"]["native_exit_code"])
        self.assertEqual("native preview\n", response["data"]["native_stdout"])
        self.assertEqual("native diagnostic\n", response["data"]["native_stderr"])
        self.assertEqual("", stderr)
        self.assertIsInstance(command, list)
        self.assertFalse(run_process.call_args.kwargs["shell"])
        self.assertEqual(300, run_process.call_args.kwargs["timeout"])
        self.assertIn("-NonInteractive", command)
        self.assertIn("-DryRun", command)
        self.assertIn("-Update", command)
        self.assertNotIn("-Target", command)
        self.assertNotIn("-Scope", command)
        self.assertEqual("opencode", command[command.index("-Harness") + 1])
        self.assertEqual("global", response["context"]["scope"])
        self.assertEqual("opencode", response["context"]["harness"])
        self.assertEqual(before, self.snapshot())

    def test_slice_c5_native_failure_and_timeout_are_unconfirmed_without_retry(self):
        failed = subprocess.CompletedProcess([], 17, "partial output", "native error")
        with mock.patch("olympus.install_routing.sys.platform", "win32"), \
              mock.patch("olympus.install_routing.shutil.which", return_value="pwsh"), \
              mock.patch("olympus.install_routing._powershell_version", return_value=(True, "PowerShell 7.4.0", "")), \
              mock.patch("olympus.install_routing.subprocess.run", return_value=failed) as run_process:
            code, stdout, _ = self.call_main(
                "uninstall", "--execute", "--json",
            )
        response = json.loads(stdout)
        self.assertEqual(4, code)
        self.assertEqual("unconfirmed", response["result"])
        self.assertEqual(17, response["data"]["native_exit_code"])
        self.assertEqual("partial output", response["data"]["native_stdout"])
        self.assertEqual("native error", response["data"]["native_stderr"])
        run_process.assert_called_once()

        timeout = subprocess.TimeoutExpired(["pwsh"], 300, output=b"partial", stderr=b"diagnostic")
        with mock.patch("olympus.install_routing.sys.platform", "win32"), \
              mock.patch("olympus.install_routing.shutil.which", return_value="pwsh"), \
              mock.patch("olympus.install_routing._powershell_version", return_value=(True, "PowerShell 7.4.0", "")), \
              mock.patch("olympus.install_routing.subprocess.run", side_effect=timeout) as run_process:
            code, stdout, _ = self.call_main(
                "uninstall", "--execute", "--json",
            )
        response = json.loads(stdout)
        self.assertEqual(4, code)
        self.assertEqual("unconfirmed", response["result"])
        self.assertEqual("partial", response["data"]["native_stdout"])
        self.assertEqual("diagnostic", response["data"]["native_stderr"])
        run_process.assert_called_once()

        with mock.patch("olympus.install_routing.sys.platform", "win32"), \
              mock.patch("olympus.install_routing.shutil.which", return_value="pwsh"), \
              mock.patch("olympus.install_routing._powershell_version", return_value=(True, "PowerShell 7.4.0", "")), \
              mock.patch("olympus.install_routing.subprocess.run", side_effect=KeyboardInterrupt) as run_process:
            code, stdout, _ = self.call_main(
                "uninstall", "--execute", "--json",
            )
        response = json.loads(stdout)
        self.assertEqual(4, code)
        self.assertEqual("unconfirmed", response["result"])
        self.assertEqual("unconfirmed", response["data"]["state"])
        run_process.assert_called_once()

    def test_slice_c5_obsolete_project_route_is_blocked_and_fixed_global_routes(self):
        with mock.patch("olympus.install_routing.subprocess.run") as run_process, \
              mock.patch("olympus.install_routing.shutil.which") as find_pwsh:
            code, stdout, _ = self.call_main(
                "uninstall", "--scope", "project", "--dry-run", "--json",
            )
        self.assertEqual(2, code)
        self.assertTrue(stdout)
        run_process.assert_not_called()
        find_pwsh.assert_not_called()

        with mock.patch("olympus.install_routing.sys.platform", "win32"), \
             mock.patch("olympus.install_routing.shutil.which", return_value="pwsh"), \
             mock.patch("olympus.install_routing._powershell_version", return_value=(True, "PowerShell 7.4.0", "")), \
             mock.patch("olympus.install_routing.subprocess.run", return_value=subprocess.CompletedProcess([], 0, "preview", "")) as run_process:
            code, stdout, _ = self.call_main(
                "uninstall", "--dry-run", "--json",
            )
        response = json.loads(stdout)
        command = run_process.call_args.args[0]
        self.assertEqual(0, code)
        self.assertEqual("preview", response["result"])
        self.assertEqual("scripts/global-install.ps1", response["data"]["engine"])
        self.assertIn("-Uninstall", command)
        self.assertIn("-DryRun", command)
        self.assertEqual("opencode", command[command.index("-Harness") + 1])
        self.assertNotIn("-Target", command)
        self.assertEqual("ignored_for_global_target_resolution", response["data"]["cwd_role"])

        with mock.patch("olympus.install_routing.sys.platform", "win32"), \
             mock.patch("olympus.install_routing.shutil.which", return_value="pwsh"), \
             mock.patch("olympus.install_routing._powershell_version", return_value=(True, "PowerShell 7.4.0", "")), \
             mock.patch("olympus.install_routing.subprocess.run", return_value=subprocess.CompletedProcess([], 0, "preview", "")) as run_process:
            code, stdout, _ = self.call_main(
                "install", "--dry-run", "--json",
            )
        response = json.loads(stdout)
        command = run_process.call_args.args[0]
        self.assertEqual(0, code)
        self.assertEqual("preview", response["result"])
        self.assertEqual("scripts/global-install.ps1", response["data"]["engine"])
        self.assertIn("-Update", command)
        self.assertEqual(self.source_version, command[command.index("-SourceVersion") + 1])
        self.assertIn("-DryRun", command)
        self.assertNotIn("-Target", command)
        self.assertNotIn("-Scope", command)
        self.assertEqual("opencode", command[command.index("-Harness") + 1])

    def test_slice_c5_installed_install_routes_resources_only(self):
        native = {
            "schema_version": 1, "operation": "install", "result": "preview",
            "context": {"kind": "native_install_routing"},
            "data": {"engine": "scripts/launch-latest.py", "native_stdout": "", "native_stderr": ""},
            "issues": [],
        }
        emitted = []
        with mock.patch("olympus.install_routing.sys.platform", "linux"), \
             mock.patch("olympus.install_routing.os.name", "posix"), \
             mock.patch(
                 "olympus.install_routing.subprocess.run",
                 return_value=subprocess.CompletedProcess([], 0, json.dumps(native), ""),
             ) as run_process:
            code = install_routing.run(
                self.source, argparse.Namespace(command="install", dry_run=True), {},
                emit=lambda response, as_json: emitted.append((response, as_json)), as_json=True,
            )
        self.assertEqual(0, code)
        self.assertEqual(("preview", True), (emitted[0][0]["result"], emitted[0][1]))
        command = run_process.call_args.args[0]
        self.assertEqual("install", command[5])
        self.assertIn("--_resources-only", command)

        emitted = []
        with mock.patch("olympus.install_routing.sys.platform", "win32"), \
             mock.patch("olympus.install_routing.shutil.which", return_value="pwsh"), \
             mock.patch("olympus.install_routing._powershell_version",
                        return_value=(True, "PowerShell 7.4.0", "")), \
             mock.patch(
                 "olympus.install_routing.subprocess.run",
                 return_value=subprocess.CompletedProcess([], 0, "preview", ""),
             ) as run_process:
            code = install_routing.run(
                self.source, argparse.Namespace(command="install", dry_run=True), {},
                emit=lambda response, as_json: emitted.append((response, as_json)), as_json=True,
            )
        self.assertEqual(0, code)
        self.assertEqual(("preview", True), (emitted[0][0]["result"], emitted[0][1]))
        self.assertIn("-Update", run_process.call_args.args[0])

    @unittest.skipUnless(os.name == "nt", "Native project bootstrap is Windows-qualified only")
    def test_slice_c5_windows_bootstrap_rejects_v010_before_lock_without_writes(self):
        if shutil.which("pwsh") is None:
            self.skipTest("PowerShell 7 is unavailable")

        bootstrap_target = self.sandbox / "bootstrap target"
        bootstrap_target.mkdir()
        subprocess.run(["git", "init", "--quiet", str(bootstrap_target)], check=True, timeout=15,
                       capture_output=True, text=True, encoding="utf-8")
        self.target = bootstrap_target
        # The historical v0.10 fixture predates the project-only deadline artifact.
        manifest_path = self.create_managed_install(version="v0.10.0", include_deadline=False)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertNotIn(".opencode/scripts/olympus-shell-deadline/index.ts", {item["path"] for item in manifest["managed_files"]})
        self.assertFalse((self.target / ".opencode/scripts/olympus-shell-deadline/index.ts").exists())
        for entry in manifest["managed_files"]:
            managed_path = self.target / entry["path"]
            self.assertEqual(entry["sha256"], hashlib.sha256(managed_path.read_bytes()).hexdigest())

        lock_marker = self.sandbox / "writer-lock-entered.txt"
        lock_script = self.source / "scripts/target-writer-lock.ps1"
        lock_script.write_text(
            "function Enter-OlympusTargetWriterLock([string]$Repo) {\n"
            "    [IO.File]::WriteAllText($env:OLYMPUS_TEST_LOCK_MARKER, 'entered')\n"
            "    return [pscustomobject]@{ Root = $Repo }\n"
            "}\n"
            "function Assert-OlympusTargetWriterLock($Lock) {}\n"
            "function Exit-OlympusTargetWriterLock($Lock) {}\n",
            encoding="utf-8",
        )
        fake_bin = self.sandbox / "fake-bin"
        fake_bin.mkdir()
        (fake_bin / "opencode.cmd").write_text(
            "@echo off\r\necho opencode fixture 1.0\r\nexit /b 0\r\n",
            encoding="ascii",
        )
        environment = self.env.copy()
        environment["PATH"] = str(fake_bin) + os.pathsep + environment.get("PATH", "")
        environment["OLYMPUS_TEST_LOCK_MARKER"] = str(lock_marker)

        def target_snapshot():
            return {
                path.relative_to(bootstrap_target).as_posix(): (
                    path.read_bytes() if path.is_file() else None,
                    stat.S_IMODE(path.stat().st_mode),
                )
                for path in (bootstrap_target, *bootstrap_target.rglob("*"))
            }

        before = target_snapshot()
        rejected = subprocess.run(
            ["pwsh", "-NoProfile", "-NonInteractive", "-File",
             str(self.source / "scripts/bootstrap.ps1"), "-Target", str(self.target),
             "-SourceVersion", self.source_version],
            cwd=self.source, env=environment, capture_output=True, text=True, encoding="utf-8",
            errors="replace", check=False, timeout=30,
        )
        self.assertNotEqual(0, rejected.returncode, rejected.stdout + rejected.stderr)
        self.assertIn("PROJECT_MANIFEST_LEGACY", rejected.stdout + rejected.stderr)
        self.assertIn("uninstall with its source version", rejected.stdout + rejected.stderr)
        self.assertFalse(lock_marker.exists(), "legacy rejection must precede writer-lock acquisition")
        self.assertEqual(before, target_snapshot())

        verified = subprocess.run(
            ["pwsh", "-NoProfile", "-NonInteractive", "-File",
             str(self.source / "scripts/bootstrap.ps1"), "-Target", str(self.target),
             "-SourceVersion", self.source_version, "-VerifyOnly"],
            cwd=self.source, env=environment, capture_output=True, text=True, encoding="utf-8",
            errors="replace", check=False, timeout=30,
        )
        self.assertNotEqual(0, verified.returncode, verified.stdout + verified.stderr)
        self.assertIn("OLYMPUS_VERIFY:", verified.stdout)
        self.assertIn("FAIL", verified.stdout)
        self.assertEqual(before, target_snapshot())

        diagnosed = subprocess.run(
            [sys.executable, "-B", "-m", "olympus", "doctor", "--scope", "project",
             "--target", str(bootstrap_target), "--harness", "opencode", "--json"],
            cwd=self.source, env=environment, capture_output=True, text=True, encoding="utf-8",
            errors="replace", check=False, timeout=30,
        )
        self.assertNotEqual(0, diagnosed.returncode, diagnosed.stdout + diagnosed.stderr)
        self.assertEqual(before, target_snapshot())

    def test_slice_c5_install_ignores_managed_project_cwd(self):
        self.create_managed_install()
        previous = Path.cwd()
        try:
            os.chdir(self.target)
            with (
                mock.patch("olympus.install_routing.sys.platform", "win32"),
                mock.patch("olympus.install_routing.shutil.which", return_value="pwsh"),
                mock.patch("olympus.install_routing._powershell_version",
                           return_value=(True, "PowerShell 7.5", "")),
                mock.patch("olympus.user_config.select_scope", side_effect=AssertionError("CWD must not select install target")),
                mock.patch("olympus.install_routing.subprocess.run",
                           return_value=subprocess.CompletedProcess([], 0, "ready", "")) as native,
            ):
                code, _, _ = self.call_main("install")
            self.assertEqual(0, code)
            self.assertIn("-Update", native.call_args.args[0])
            self.assertNotIn("-Target", native.call_args.args[0])
        finally:
            os.chdir(previous)

    @unittest.skipUnless(os.name == "nt", "Native project uninstall is Windows-qualified only")
    def test_slice_c5_windows_project_uninstall_preserves_unmanaged_and_blocks_drift(self):
        if shutil.which("pwsh") is None:
            self.skipTest("PowerShell 7 is unavailable")
        def invoke_internal_uninstall(target: Path):
            return subprocess.run(
                ["pwsh", "-NoProfile", "-NonInteractive", "-File",
                 str(self.source / "scripts/project-uninstall.ps1"), "-Target", str(target),
                 "-Harness", "opencode"],
                cwd=self.source, env=self.env, capture_output=True, text=True, encoding="utf-8",
                errors="replace", check=False, timeout=30,
            )

        sentinel = self.target / "user sentinel.txt"
        sentinel.write_bytes(b"keep this file\n")
        sentinel_mode = stat.S_IMODE(sentinel.stat().st_mode)
        install_target = self.sandbox / "project install verification"
        install_target.mkdir()
        subprocess.run(["git", "init", "--quiet", str(install_target)], check=True, timeout=15,
                       capture_output=True, text=True, encoding="utf-8")
        original_target = self.target
        self.target = install_target
        self.create_managed_install(version=self.source_version)
        install_before = {
            path.relative_to(install_target).as_posix():
            (path.read_bytes() if path.is_file() else None, stat.S_IMODE(path.stat().st_mode))
            for path in (install_target, *install_target.rglob("*"))
        }
        verified_install = subprocess.run(
            ["pwsh", "-NoProfile", "-NonInteractive", "-File",
             str(self.source / "scripts/bootstrap.ps1"), "-Target", str(install_target),
             "-SourceVersion", self.source_version, "-VerifyOnly"],
            cwd=self.source, env=self.env, capture_output=True, text=True, encoding="utf-8",
            errors="replace", check=False, timeout=30,
        )
        self.assertEqual(0, verified_install.returncode, verified_install.stdout + verified_install.stderr)
        self.assertIn(f"OLYMPUS_VERIFY: {self.source_version} PASS", verified_install.stdout)
        install_after = {
            path.relative_to(install_target).as_posix():
            (path.read_bytes() if path.is_file() else None, stat.S_IMODE(path.stat().st_mode))
            for path in (install_target, *install_target.rglob("*"))
        }
        self.assertEqual(install_before, install_after, "VerifyOnly must not mutate the project fixture")
        self.target = original_target
        self.create_managed_install(version=self.source_version)
        source_before = {
            path.relative_to(self.source).as_posix():
            (path.read_bytes() if path.is_file() else None, stat.S_IMODE(path.stat().st_mode))
            for path in self.source.rglob("*")
        }
        removed = invoke_internal_uninstall(self.target)
        self.assertEqual(0, removed.returncode, removed.stdout + removed.stderr)
        self.assertIn("OLYMPUS_PROJECT_UNINSTALL", removed.stdout)
        self.assertEqual(b"keep this file\n", sentinel.read_bytes())
        self.assertEqual(sentinel_mode, stat.S_IMODE(sentinel.stat().st_mode))
        self.assertFalse((self.target / ".opencode/orchestrator-install.json").exists())
        source_after = {
            path.relative_to(self.source).as_posix():
            (path.read_bytes() if path.is_file() else None, stat.S_IMODE(path.stat().st_mode))
            for path in self.source.rglob("*")
        }
        self.assertEqual(source_before, source_after)

        drift_target = self.sandbox / "drift target"
        drift_target.mkdir()
        subprocess.run(["git", "init", "--quiet", str(drift_target)], check=True, timeout=15,
                       capture_output=True, text=True, encoding="utf-8")
        original_target = self.target
        self.target = drift_target
        self.create_managed_install()
        drifted = drift_target / ".opencode/agents/kael.md"
        drifted.write_bytes(drifted.read_bytes() + b"foreign edit\n")
        drift_before = {
            path.relative_to(drift_target).as_posix():
            (path.read_bytes() if path.is_file() else None, stat.S_IMODE(path.stat().st_mode))
            for path in drift_target.rglob("*")
        }
        blocked = invoke_internal_uninstall(drift_target)
        self.assertNotEqual(0, blocked.returncode, blocked.stdout + blocked.stderr)
        self.assertIn("MANAGED_FILE_DRIFT", blocked.stderr + blocked.stdout)
        drift_after = {
            path.relative_to(drift_target).as_posix():
            (path.read_bytes() if path.is_file() else None, stat.S_IMODE(path.stat().st_mode))
            for path in drift_target.rglob("*")
        }
        self.assertEqual(drift_before, drift_after)

        ownership_target = self.sandbox / "ownership target"
        ownership_target.mkdir()
        subprocess.run(["git", "init", "--quiet", str(ownership_target)], check=True, timeout=15,
                       capture_output=True, text=True, encoding="utf-8")
        self.target = ownership_target
        manifest_path = self.create_managed_install()
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["installed_harnesses"] = ["codex"]
        manifest_path.write_text(json.dumps(manifest) + "\n", encoding="utf-8")
        ownership_before = {
            path.relative_to(ownership_target).as_posix():
            (path.read_bytes() if path.is_file() else None, stat.S_IMODE(path.stat().st_mode))
            for path in ownership_target.rglob("*")
        }
        invalid_ownership = invoke_internal_uninstall(ownership_target)
        self.assertNotEqual(0, invalid_ownership.returncode, invalid_ownership.stdout + invalid_ownership.stderr)
        self.assertIn("PROJECT_MANIFEST_INVALID", invalid_ownership.stderr + invalid_ownership.stdout)
        ownership_after = {
            path.relative_to(ownership_target).as_posix():
            (path.read_bytes() if path.is_file() else None, stat.S_IMODE(path.stat().st_mode))
            for path in ownership_target.rglob("*")
        }
        self.assertEqual(ownership_before, ownership_after)

        legacy_target = self.sandbox / "legacy target"
        legacy_target.mkdir()
        subprocess.run(["git", "init", "--quiet", str(legacy_target)], check=True, timeout=15,
                       capture_output=True, text=True, encoding="utf-8")
        self.target = legacy_target
        manifest_path = self.create_managed_install(version="v0.10.0")
        legacy_before = {
            path.relative_to(legacy_target).as_posix():
            (path.read_bytes() if path.is_file() else None, stat.S_IMODE(path.stat().st_mode))
            for path in legacy_target.rglob("*")
        }
        legacy_uninstall = invoke_internal_uninstall(legacy_target)
        self.assertNotEqual(0, legacy_uninstall.returncode, legacy_uninstall.stdout + legacy_uninstall.stderr)
        self.assertIn("PROJECT_MANIFEST_LEGACY", legacy_uninstall.stderr + legacy_uninstall.stdout)
        self.assertIn("uninstall with its source version", legacy_uninstall.stderr + legacy_uninstall.stdout)
        legacy_after = {
            path.relative_to(legacy_target).as_posix():
            (path.read_bytes() if path.is_file() else None, stat.S_IMODE(path.stat().st_mode))
            for path in legacy_target.rglob("*")
        }
        self.assertEqual(legacy_before, legacy_after)
        self.assertTrue(manifest_path.is_file())
        self.assertFalse((legacy_target / ".olympus-cli-edit.lock").exists())
        self.target = original_target

        roots = {
            "opencode": Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"]),
            "codex": Path(self.env["CODEX_HOME"]),
        }
        self.create_global_managed_install()
        foreign_codex = roots["codex"] / "agents/kael.toml"
        foreign_codex.parent.mkdir(parents=True, exist_ok=True)
        foreign_codex.write_bytes(b"unrelated foreign data\n")

        def tree_snapshot(root: Path):
            return {
                path.relative_to(root).as_posix(): (
                    path.read_bytes() if path.is_file() else None,
                    stat.S_IMODE(path.stat().st_mode),
                )
                for path in (root, *root.rglob("*"))
            }

        roots_before = {name: tree_snapshot(root) for name, root in roots.items()}
        source_before = tree_snapshot(self.source)
        real_run = subprocess.run
        child_calls = []

        def observe_child(*call_args, **call_kwargs):
            child_calls.append((call_args, dict(call_kwargs)))
            return real_run(*call_args, **call_kwargs)

        with mock.patch.dict(os.environ, self.env, clear=True), \
             mock.patch("olympus.install_routing.subprocess.run", side_effect=observe_child):
            preview_code, preview_stdout, preview_stderr = self.call_main(
                "uninstall", "--dry-run", "--json",
            )
        preview = json.loads(preview_stdout)
        native_output = preview["data"]["native_stdout"]
        self.assertEqual(0, preview_code, preview_stderr + preview_stdout)
        self.assertEqual("preview", preview["result"])
        self.assertEqual(0, preview["data"]["native_exit_code"])
        self.assertIn("GLOBAL_UNINSTALL_DRY_RUN: opencode", native_output)
        self.assertNotIn("GLOBAL_UNINSTALL_DRY_RUN: codex", native_output)
        self.assertIn("REMOVE: agents/kael.md", native_output)
        self.assertNotIn("REMOVE: agents/kael.toml", native_output)
        self.assertEqual(2, len(child_calls), "Only the bounded pwsh probe and one global preview should run")
        probe_args, probe_kwargs = child_calls[0]
        engine_args, engine_kwargs = child_calls[1]
        self.assertIn("-Version", probe_args[0])
        self.assertIn("-File", engine_args[0])
        self.assertEqual(10, probe_kwargs["timeout"])
        self.assertEqual(300, engine_kwargs["timeout"])
        self.assertFalse(engine_kwargs["shell"])
        probe_environment = probe_kwargs["env"]
        engine_environment = engine_kwargs["env"]
        for environment in (probe_environment, engine_environment):
            self.assertEqual("1", environment["PYTHONDONTWRITEBYTECODE"])
            self.assertEqual(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"], environment["OLYMPUS_OPENCODE_CONFIG_DIR"])
            self.assertEqual(self.env["CODEX_HOME"], environment["CODEX_HOME"])
        self.assertNotEqual(self.env["USERPROFILE"], probe_environment["USERPROFILE"])
        self.assertEqual(self.env["USERPROFILE"], engine_environment["USERPROFILE"])
        self.assertEqual(roots_before, {name: tree_snapshot(root) for name, root in roots.items()})
        self.assertEqual(source_before, tree_snapshot(self.source))

    def test_slice_c7_global_status_reports_metadata_without_integrity_claim(self):
        manifests = self.create_global_managed_install()
        response = self.json_query("status", "--scope", "global", "--harness", "opencode")
        self.assertEqual("ok", response["result"])
        manifest = manifests["opencode"]
        item = response["data"]["harnesses"]["opencode"]
        self.assertEqual("reported", item["state"])
        self.assertEqual("unverified", item["integrity"])
        self.assertEqual("synthetic-commit", item["installed_from_commit"])
        self.assertEqual(str(manifest.parent.parent), item["root"])
        self.assertEqual(
            len(json.loads(manifest.read_text(encoding="utf-8"))["managed_files"]),
            item["managed_files"],
        )
        self.assertEqual("not_performed", response["data"]["runtime_discovery"])

    def test_slice_c7_v010_global_status_doctor_and_apply_refuse_historical_inventory(self):
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        for owned_guard in (True, False):
            with self.subTest(owned_guard=owned_guard):
                shutil.rmtree(root)
                root.mkdir()
                manifest_path = self.create_global_managed_install()["opencode"]
                if not owned_guard:
                    manifest_path = self.make_global_user_config_install()
                manifest = self.downgrade_global_install_to_v010(manifest_path)
                managed_paths = {item["path"] for item in manifest["managed_files"]}
                self.assertTrue({"agents/orin.md", "agents/argus.md"} <= managed_paths)
                self.assertEqual(owned_guard, "opencode.jsonc" in managed_paths)
                before = self.snapshot()

                for arguments in (
                    ("status", "--scope", "global", "--harness", "opencode"),
                    ("doctor", "--scope", "global", "--harness", "opencode"),
                    ("config", "apply", "--scope", "global", "--harness", "opencode", "--dry-run"),
                ):
                    with self.subTest(operation=arguments[0]):
                        response = self.json_query(*arguments, code=3)
                        self.assertEqual("blocked", response["result"])
                        self.assertEqual("unsupported_global_version", response["issues"][0]["code"])
                        self.assertIn("v0.10.0", response["issues"][0]["message"])
                        if arguments[0] == "config":
                            self.assertEqual([], response["data"]["changes"])
                self.assertEqual(before, self.snapshot(), "Legacy status, doctor, and apply must not write.")

    def test_slice_c7_global_current_user_config_is_preserved(self):
        manifest_path = self.create_global_managed_install()
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        manifest_path = self.make_global_user_config_install()
        user_config = (root / "opencode.json").read_bytes()
        preview = self.json_query("config", "apply", "--scope", "global", "--harness", "opencode", "--dry-run")
        self.assertEqual("no_changes", preview["result"])
        self.assertEqual([], preview["data"]["changes"])
        self.assertEqual(user_config, (root / "opencode.json").read_bytes())
        self.assertTrue(manifest_path.is_file())

    def test_slice_c7_global_inventory_without_receipted_config_is_refused(self):
        manifests = self.create_global_managed_install()
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        manifest = json.loads(manifests["opencode"].read_text(encoding="utf-8"))
        manifest["managed_files"] = [item for item in manifest["managed_files"]
                                     if item["path"] != "opencode.jsonc"]
        manifests["opencode"].write_text(json.dumps(manifest) + "\n", encoding="utf-8")
        (root / "opencode.jsonc").unlink()
        before = self.snapshot()
        response = self.json_query("config", "apply", "--scope", "global", "--harness", "opencode",
                                   "--dry-run", code=3)
        self.assertEqual("global_default_agent_drift", response["issues"][0]["code"])
        self.assertEqual(before, self.snapshot())
        self.assertFalse((root / "opencode.jsonc").exists())

    def test_slice_c7_global_current_unsafe_user_config_blocks_preview(self):
        self.create_global_managed_install()
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        self.make_global_user_config_install()
        (root / "opencode.json").write_text(
            '{"default_agent":"kael","permissions":[{"action":"external_directory","resource":"*","effect":"allow"}]}',
            encoding="utf-8",
        )
        response = self.json_query("config", "apply", "--scope", "global", "--harness", "opencode", "--dry-run", code=3)
        self.assertEqual("blocked", response["result"])
        self.assertEqual("global_external_guard_unsafe", response["issues"][0]["code"])
        # An alternative JSON file makes ownership/precedence ambiguous too.
        (root / "opencode.jsonc").write_text('{"permissions":[]}', encoding="utf-8")
        again = self.json_query("config", "apply", "--scope", "global", "--harness", "opencode", "--dry-run", code=3)
        self.assertEqual("global_external_guard_unsafe", again["issues"][0]["code"])

    def test_slice_c7_global_current_ambiguous_wildcards_do_not_bypass_ask(self):
        # V2 treats '**', '?*', '*/**', and '?:/**' as broad matches on paths.
        # A later ALLOW must not be certified as an ASK/DENY fallback.
        self.create_global_managed_install()
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        self.make_global_user_config_install()
        user_config = root / "opencode.json"
        cases = ("**", "?*", "*/**", "***", "?:/**", "*:*")
        for broad in cases:
            with self.subTest(pattern=broad):
                text = json.dumps({"permissions": [
                    {"action": "default_agent", "resource": "*", "effect": "kael"},
                    {"action": "external_directory", "resource": "*", "effect": "ask"},
                    {"action": "external_directory", "resource": broad, "effect": "allow"},
                ]})
                text = json.dumps({"default_agent": "kael", "permissions": [
                    {"action": "external_directory", "resource": "*", "effect": "ask"},
                    {"action": "external_directory", "resource": broad, "effect": "allow"},
                ]})
                user_config.write_text(text, encoding="utf-8")
                response = self.json_query("config", "apply", "--scope", "global", "--harness", "opencode",
                                           "--dry-run", code=3)
                self.assertEqual("global_external_guard_unsafe", response["issues"][0]["code"])
                self.assertEqual(text, user_config.read_text(encoding="utf-8"))

        # '?' and '??' are not catchalls: they cannot restore a safe fallback
        # after a prior ALLOW on full absolute external paths.
        for pattern, effect in (("?", "deny"), ("??", "ask")):
            with self.subTest(false_fallback=pattern):
                text = json.dumps({"permissions": [
                    {"action": "default_agent", "resource": "*", "effect": "kael"},
                    {"action": "external_directory", "resource": "*", "effect": "allow"},
                    {"action": "external_directory", "resource": pattern, "effect": effect},
                ]})
                text = json.dumps({"default_agent": "kael", "permissions": [
                    {"action": "external_directory", "resource": "*", "effect": "allow"},
                    {"action": "external_directory", "resource": pattern, "effect": effect},
                ]})
                user_config.write_text(text, encoding="utf-8")
                response = self.json_query("config", "apply", "--scope", "global", "--harness", "opencode",
                                           "--dry-run", code=3)
                self.assertEqual("global_external_guard_unsafe", response["issues"][0]["code"])

        # The effective last broad rule can restore ASK, while a narrow DENY
        # remains a user-owned exception and is never claimed by Olympus.
        safe_text = json.dumps({"default_agent": "kael", "permissions": [
            {"action": "external_directory", "resource": "**", "effect": "allow"},
            {"action": "external_directory", "resource": "*", "effect": "ask"},
            {"action": "external_directory", "resource": "C:/fixture/authorized/*", "effect": "allow"},
            {"action": "external_directory", "resource": r"C:\fixture\authorized-extra\*", "effect": "allow"},
            {"action": "external_directory", "resource": "C:/fixture/prohibited/*", "effect": "deny"},
        ]})
        user_config.write_text(safe_text, encoding="utf-8")
        response = self.json_query("config", "apply", "--scope", "global", "--harness", "opencode", "--dry-run")
        self.assertEqual("no_changes", response["result"])
        self.assertEqual("safe_user_config", response["data"]["harnesses"]["opencode"]["external_guard"])
        self.assertEqual(safe_text, user_config.read_text(encoding="utf-8"))

    def test_slice_c7_global_current_safe_jsonc_is_preserved(self):
        # Comments, URLs in strings, and trailing commas are supported by V2.
        manifests = self.create_global_managed_install()
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        manifest = json.loads(manifests["opencode"].read_text(encoding="utf-8"))
        manifest["managed_files"] = [item for item in manifest["managed_files"]
                                     if item["path"] != "opencode.jsonc"]
        manifests["opencode"].write_text(json.dumps(manifest) + "\n", encoding="utf-8")
        safe = '{"url":"https://local.invalid/a,b",/* user guard */"default_agent":"kael","permissions":[{"action":"external_directory","resource":"*","effect":"ask",},],}'
        (root / "opencode.jsonc").write_text(safe, encoding="utf-8")
        response = self.json_query("config", "apply", "--scope", "global", "--harness", "opencode", "--dry-run")
        self.assertEqual("no_changes", response["result"])
        self.assertEqual("safe_user_config", response["data"]["harnesses"]["opencode"]["external_guard"])
        self.assertEqual(safe, (root / "opencode.jsonc").read_text(encoding="utf-8"))

    def test_slice_c7_global_pending_guard_recovery_blocks_preview(self):
        # An unfinished native install is not equivalent to a complete manifest.
        self.create_global_managed_install()
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        intent = root / "olympus/opencode-guard-pending.json"
        intent.write_text('{"schema_version":1}', encoding="utf-8")
        response = self.json_query("config", "apply", "--scope", "global", "--harness", "opencode", "--dry-run", code=3)
        self.assertEqual("blocked", response["result"])
        self.assertEqual("global_guard_recovery_pending", response["issues"][0]["code"])
        self.assertTrue(intent.exists())

    def test_slice_c7_global_preview_single_harness_and_canonical_proposals(self):
        self.create_global_managed_install()
        response = self.json_query("config", "apply", "--scope", "global", "--harness", "opencode", "--dry-run")
        self.assertEqual("no_changes", response["result"])
        human = self.query("config", "apply", "--scope", "global", "--harness", "opencode", "--dry-run")
        self.assertIn("config apply: no_changes", human.stdout)
        self.assertIn("Scope: global", human.stdout)
        self.assertIn("Resources to update (0):", human.stdout)
        self.assertIn("Next step: none; the target is already current.", human.stdout)
        self.assertNotIn("sha256", human.stdout)
        self.assertNotIn('"roles":', human.stdout)
        assignments = response["data"]["assignments"]
        self.assertEqual(["opencode"], assignments["selected_harnesses"])
        self.assertEqual("partial", assignments["status"])
        for role in assignments["roles"]:
            current = role["harnesses"]["opencode"]
            self.assertIn(current["current_status"], ("verified", "unsupported"))
            if current["current_status"] == "unsupported":
                self.assertIsNone(current["current"])
            self.assertEqual(self.canonical_role(role["role"])["models"]["opencode"], current["proposed"]["model"])

    def test_slice_c7_global_preview_explicit_unsupported_no_guess(self):
        self.create_global_managed_install()
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        relative = "agents/kael.md"
        raw = (root / relative).read_bytes()
        altered = raw.replace(b'model: "', b'model: bare-value # "', 1)
        self.assertNotEqual(raw, altered)
        self.update_global_managed_bytes("opencode", relative, altered)
        response = self.json_query("config", "apply", "--scope", "global", "--harness", "opencode", "--dry-run")
        self.assertEqual("ok", response["result"])
        self.assertEqual("partial", response["data"]["assignments"]["status"])
        role = next(item for item in response["data"]["assignments"]["roles"] if item["role"] == "kael")
        self.assertEqual("unsupported", role["harnesses"]["opencode"]["current_status"])
        self.assertIsNone(role["harnesses"]["opencode"]["current"])
        self.assertIn({"harness": "opencode", "path": relative, "action": "update",
                       "current_sha256": hashlib.sha256(altered).hexdigest(),
                       "proposed_sha256": hashlib.sha256(raw).hexdigest()}, response["data"]["changes"])
        human = self.query("config", "apply", "--scope", "global", "--harness", "opencode", "--dry-run")
        self.assertEqual(0, human.returncode, human.stdout + human.stderr)
        self.assertIn("Resources to update (2):", human.stdout)
        self.assertIn("agents/kael.md", human.stdout)
        self.assertIn("olympus/orchestrator-install.json", human.stdout)
        self.assertIn("Next step: rerun this command with --execute", human.stdout)
        self.assertNotIn("sha256", human.stdout)
        self.assertNotIn('"assignments":', human.stdout)

    def test_slice_c7_global_preview_manifest_drift_and_foreign_inventory_block(self):
        manifests = self.create_global_managed_install()
        # A trusted manifest cannot authorize arbitrary paths or outdated bytes.
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        managed = root / "agents/veyra.md"
        original = managed.read_bytes()
        managed.write_text("drift", encoding="utf-8")
        response = self.json_query("config", "apply", "--scope", "global", "--harness", "opencode",
                                   "--dry-run", code=1)
        self.assertEqual("failed", response["result"])
        self.assertEqual("global_managed_file_drift", response["issues"][0]["code"])
        self.assertEqual("drift", response["data"]["harnesses"]["opencode"]["state"])
        managed.write_bytes(original)
        manifest = json.loads(manifests["opencode"].read_text(encoding="utf-8"))
        manifest["managed_files"].append({"path": "private.txt", "sha256": "0" * 64})
        manifests["opencode"].write_text(json.dumps(manifest), encoding="utf-8")
        response = self.json_query("config", "apply", "--scope", "global", "--harness", "opencode", "--dry-run", code=3)
        self.assertEqual("unsupported_global_inventory", response["issues"][0]["code"])
        manifest["managed_files"].pop()
        text = json.dumps(manifest).replace('"scope": "global"', '"scope": "global", "scope": "global"')
        manifests["opencode"].write_text(text, encoding="utf-8")
        response = self.json_query("config", "apply", "--scope", "global", "--harness", "opencode", "--dry-run", code=3)
        self.assertEqual("invalid_global_manifest", response["issues"][0]["code"])

    def test_slice_c7_global_hardlinked_resource_fails_closed(self):
        self.create_global_managed_install()
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        os.link(root / "agents/kael.md", root / "linked-sentinel.txt")
        response = self.json_query("config", "apply", "--scope", "global", "--harness", "opencode", "--dry-run", code=3)
        self.assertEqual("unsafe_global_resource", response["issues"][0]["code"])

    def test_slice_c7_global_unlocked_recovery_remains_blocked(self):
        self.create_global_managed_install()
        # Recovery does not create a lock when no journal exists.
        before = self.snapshot()
        recovery = self.query("config", "recover", "--scope", "global", "--harness", "opencode")
        self.assertEqual(3, recovery.returncode, recovery.stdout + recovery.stderr)
        self.assertEqual(before, self.snapshot())
        self.assertFalse((Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"]) / ".olympus-cli-edit.lock").exists())

    def test_slice_c8_global_apply_noop_updates_and_preserves_unowned_bytes(self):
        self.create_global_managed_install()
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        before_noop = self.snapshot()
        noop = self.invoke_cli("config", "apply", "--scope", "global", "--harness", "opencode", "--execute", "--json")
        self.assertEqual(0, noop.returncode, noop.stdout + noop.stderr)
        self.assertEqual("no_changes", json.loads(noop.stdout)["result"])
        self.assertEqual(before_noop, self.snapshot(), "A global no-op must not create a lock or journal")

        user_bytes = b"user-owned bytes\x00\xff\r\n"
        user_file = root / "custom-user-file.bin"
        user_file.write_bytes(user_bytes)
        role = self.source / "olympus/harnesses/opencode/agent-prompts/veyra.md"
        role.write_text(role.read_text(encoding="utf-8") + "\nIssue 122 isolated renderer delta.\n", encoding="utf-8")
        self.assertEqual(0, self.renderer.run(self.source, "render", "opencode"))
        expected = (self.source / ".opencode/agents/veyra.md").read_bytes()
        applied = self.invoke_cli("config", "apply", "--scope", "global", "--harness", "opencode", "--execute", "--json")
        self.assertEqual(0, applied.returncode, applied.stdout + applied.stderr)
        response = json.loads(applied.stdout)
        self.assertEqual("ok", response["result"])
        self.assertEqual("committed", response["data"]["execution"])
        self.assertEqual(expected, (root / "agents/veyra.md").read_bytes())
        self.assertEqual(user_bytes, user_file.read_bytes())
        manifest = json.loads((root / "olympus/orchestrator-install.json").read_text(encoding="utf-8"))
        entry = next(item for item in manifest["managed_files"] if item["path"] == "agents/veyra.md")
        self.assertEqual(hashlib.sha256(expected).hexdigest(), entry["sha256"])
        self.assertTrue((root / ".olympus-cli-edit.lock").is_file())
        self.assertFalse((root / ".olympus-cli-config-apply").exists())

    def test_slice_c8_global_transaction_rejects_receipted_config_rewrite(self):
        self.create_global_managed_install()
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        manifest = root / "olympus/orchestrator-install.json"
        old = manifest.read_bytes()
        proposed = json.loads(old)
        expected = config_apply_transaction._global_expected(self.source, cli_load_renderer)
        guard = expected["opencode.jsonc"]
        for entry in proposed["managed_files"]:
            if entry["path"] == "opencode.jsonc":
                entry["sha256"] = hashlib.sha256(guard).hexdigest()
        changes = (
            config_apply_transaction.GlobalChange("opencode.jsonc", (root / "opencode.jsonc").read_bytes(),
                                                  guard, 0o600),
            config_apply_transaction.GlobalChange("olympus/orchestrator-install.json", old,
                                                  json.dumps(proposed).encode(), 0o600, manifest=True),
        )
        before = self.snapshot()
        with self.assertRaisesRegex(config_apply_transaction.TransactionError, "preserve.*receipted"):
            config_apply_transaction._validate_global_candidates(changes, expected)
        self.assertEqual(before, self.snapshot())

    def test_slice_c8_global_expected_retains_coherent_crlf_source_bytes(self):
        agent = self.source / ".opencode/agents/veyra.md"
        crlf = agent.read_bytes().replace(b"\n", b"\r\n")
        agent.write_bytes(crlf)
        expected = global_readonly._expected(self.source, self.renderer, ("opencode",))["opencode"]
        self.assertEqual(crlf, expected["agents/veyra.md"])
        self.create_global_managed_install()
        preview = self.json_query("config", "apply", "--scope", "global", "--harness", "opencode", "--dry-run")
        self.assertEqual([], preview["data"]["changes"])

    def test_slice_c8_global_apply_rejects_drift_inventory_and_unsafe_guard(self):
        self.create_global_managed_install()

        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        managed = root / "agents/kael.md"
        managed.write_bytes(managed.read_bytes() + b"foreign drift\n")
        before = self.snapshot()
        drift = self.invoke_cli("config", "apply", "--scope", "global", "--harness", "opencode", "--execute", "--json")
        self.assertEqual(1, drift.returncode, drift.stdout + drift.stderr)
        self.assertEqual("global_managed_file_drift", json.loads(drift.stdout)["issues"][0]["code"])
        self.assertEqual("not_started", json.loads(drift.stdout)["data"]["execution"])
        self.assertEqual(before, self.snapshot())
        self.assertFalse((root / ".olympus-cli-edit.lock").exists())

        shutil.rmtree(root)
        root.mkdir()
        self.create_global_managed_install()
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        manifest_path = root / "olympus/orchestrator-install.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["managed_files"].append({"path": "foreign.txt", "sha256": "0" * 64})
        manifest_path.write_text(json.dumps(manifest) + "\n", encoding="utf-8")
        before = self.snapshot()
        foreign = self.invoke_cli("config", "apply", "--scope", "global", "--harness", "opencode", "--execute", "--json")
        self.assertEqual(3, foreign.returncode, foreign.stdout + foreign.stderr)
        self.assertEqual("unsupported_global_inventory", json.loads(foreign.stdout)["issues"][0]["code"])
        self.assertEqual(before, self.snapshot())
        self.assertFalse((root / ".olympus-cli-edit.lock").exists())

        shutil.rmtree(root)
        root.mkdir()
        self.create_global_managed_install()
        self.make_global_user_config_install()
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        (root / "opencode.jsonc").write_bytes(b"unowned competing config")
        before = self.snapshot()
        conflict = self.invoke_cli("config", "apply", "--scope", "global", "--harness", "opencode", "--execute", "--json")
        self.assertEqual(3, conflict.returncode, conflict.stdout + conflict.stderr)
        self.assertEqual("global_external_guard_unsafe", json.loads(conflict.stdout)["issues"][0]["code"])
        self.assertEqual(before, self.snapshot())
        self.assertFalse((root / ".olympus-cli-edit.lock").exists())

        shutil.rmtree(root)
        root.mkdir()
        self.create_global_managed_install()
        self.make_global_user_config_install()
        (root / "opencode.json").write_text(
            '{"default_agent":"kael","permissions":[{"action":"external_directory","resource":"*","effect":"allow"}]}',
            encoding="utf-8",
        )
        before = self.snapshot()
        unsafe = self.invoke_cli("config", "apply", "--scope", "global", "--harness", "opencode", "--execute", "--json")
        self.assertEqual(3, unsafe.returncode, unsafe.stdout + unsafe.stderr)
        self.assertEqual("global_external_guard_unsafe", json.loads(unsafe.stdout)["issues"][0]["code"])
        self.assertEqual(before, self.snapshot())
        self.assertFalse((root / ".olympus-cli-edit.lock").exists())

    def test_slice_c8_global_apply_preserves_safe_current_user_config_without_adoption(self):
        self.create_global_managed_install()
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        self.make_global_user_config_install()
        user_config = b'{"default_agent":"kael","permissions":[{"action":"external_directory","resource":"*","effect":"deny"}]}\n'
        (root / "opencode.json").write_bytes(user_config)
        prompt = self.source / "olympus/harnesses/opencode/agent-prompts/veyra.md"
        prompt.write_text(prompt.read_text(encoding="utf-8") + "\nPreserve current user guard.\n", encoding="utf-8")
        self.assertEqual(0, self.renderer.run(self.source, "render", "opencode"))
        expected = (self.source / ".opencode/agents/veyra.md").read_bytes()

        applied = self.invoke_cli("config", "apply", "--scope", "global", "--harness", "opencode", "--execute", "--json")
        self.assertEqual(0, applied.returncode, applied.stdout + applied.stderr)
        self.assertEqual(expected, (root / "agents/veyra.md").read_bytes())
        self.assertEqual(user_config, (root / "opencode.json").read_bytes())
        manifest = json.loads((root / "olympus/orchestrator-install.json").read_text(encoding="utf-8"))
        self.assertNotIn("opencode.json", {item["path"] for item in manifest["managed_files"]})

    def test_slice_c8_global_apply_blocks_a_pending_journal_before_lock_or_writes(self):
        self.create_global_managed_install()
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        journal = root / ".olympus-cli-config-apply"
        journal.mkdir()
        (journal / "record.json").write_bytes(b"incomplete pending record")
        before = self.snapshot()

        result = self.invoke_cli("config", "apply", "--scope", "global", "--harness", "opencode", "--execute", "--json")
        self.assertEqual(3, result.returncode, result.stdout + result.stderr)
        self.assertEqual("global_apply_recovery_pending", json.loads(result.stdout)["issues"][0]["code"])
        self.assertEqual("not_started", json.loads(result.stdout)["data"]["execution"])
        self.assertEqual(before, self.snapshot())
        self.assertFalse((root / ".olympus-cli-edit.lock").exists())

    def test_slice_c8_global_apply_revalidates_resolved_root_under_lock(self):
        self.create_global_managed_install()
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        alternate = self.sandbox / "alternate_opencode_root"
        shutil.copytree(root, alternate)
        original_agent = (root / "agents/veyra.md").read_bytes()
        original_manifest = (root / "olympus/orchestrator-install.json").read_bytes()
        prompt = self.source / "olympus/harnesses/opencode/agent-prompts/veyra.md"
        prompt.write_text(prompt.read_text(encoding="utf-8") + "\nRoot-drift fixture delta.\n", encoding="utf-8")
        self.assertEqual(0, self.renderer.run(self.source, "render", "opencode"))

        with mock.patch("olympus.global_readonly.resolve_roots",
                        side_effect=({"opencode": root}, {"opencode": alternate})):
            code, output, errors = self.call_main(
                "config", "apply", "--scope", "global", "--harness", "opencode", "--execute",
            )
        self.assertEqual(3, code, output + errors)
        self.assertIn("global OpenCode root changed after preview", output + errors)
        self.assertEqual(original_agent, (root / "agents/veyra.md").read_bytes())
        self.assertEqual(original_manifest, (root / "olympus/orchestrator-install.json").read_bytes())
        self.assertEqual(original_agent, (alternate / "agents/veyra.md").read_bytes())
        self.assertEqual(original_manifest, (alternate / "olympus/orchestrator-install.json").read_bytes())
        self.assertFalse((root / ".olympus-cli-config-apply").exists())
        self.assertFalse((alternate / ".olympus-cli-edit.lock").exists())

    def test_slice_c8_global_recovery_can_resume_an_interrupted_rollback(self):
        self.create_global_managed_install()
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        managed = root / "agents/veyra.md"
        manifest = root / "olympus/orchestrator-install.json"
        old_agent, old_manifest = managed.read_bytes(), manifest.read_bytes()
        config = (root / "opencode.jsonc").read_bytes()
        prompt = self.source / "olympus/harnesses/opencode/agent-prompts/veyra.md"
        prompt.write_text(prompt.read_text(encoding="utf-8") + "\nInterrupted rollback fixture.\n", encoding="utf-8")
        self.assertEqual(0, self.renderer.run(self.source, "render", "opencode"))
        new_agent = (self.source / ".opencode/agents/veyra.md").read_bytes()

        original_replace = os.replace

        def interrupt_after_manifest(source, destination):
            result = original_replace(source, destination)
            if Path(destination) == manifest:
                raise KeyboardInterrupt
            return result

        with mock.patch.dict(os.environ, self.env, clear=True), \
             mock.patch("olympus.config_apply_transaction.os.replace", side_effect=interrupt_after_manifest):
            code, output, errors = self.call_main(
                "config", "apply", "--scope", "global", "--harness", "opencode", "--execute",
            )
        self.assertEqual(4, code, output + errors)
        self.assertEqual(new_agent, managed.read_bytes())
        new_manifest = manifest.read_bytes()
        self.assertNotEqual(old_manifest, new_manifest)

        interrupted = False

        def interrupt_rollback(source, destination):
            nonlocal interrupted
            result = original_replace(source, destination)
            if Path(destination) == managed and not interrupted:
                interrupted = True
                raise KeyboardInterrupt
            return result

        with mock.patch.dict(os.environ, self.env, clear=True), \
             mock.patch("olympus.config_apply_transaction.os.replace", side_effect=interrupt_rollback):
            rollback_code, rollback_output, rollback_errors = self.call_main(
                "config", "recover", "--scope", "global", "--harness", "opencode",
            )
        self.assertEqual(4, rollback_code, rollback_output + rollback_errors)
        self.assertTrue(interrupted)
        self.assertEqual(old_agent, managed.read_bytes())
        self.assertEqual(new_manifest, manifest.read_bytes())
        self.assertTrue((root / ".olympus-cli-config-apply/record.json").is_file())

        with mock.patch.dict(os.environ, self.env, clear=True):
            recovered, recovery_output, recovery_errors = self.call_main(
                "config", "recover", "--scope", "global", "--harness", "opencode",
            )
        self.assertEqual(0, recovered, recovery_output + recovery_errors)
        self.assertIn("rolled_back", recovery_output)
        self.assertEqual(old_manifest, manifest.read_bytes())
        self.assertFalse((root / ".olympus-cli-config-apply").exists())
        self.assertEqual(config, (root / "opencode.jsonc").read_bytes())

    def test_slice_c8_global_recovery_cleans_a_committed_journal(self):
        self.create_global_managed_install()
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        managed = root / "agents/veyra.md"
        config = (root / "opencode.jsonc").read_bytes()
        prompt = self.source / "olympus/harnesses/opencode/agent-prompts/veyra.md"
        prompt.write_text(prompt.read_text(encoding="utf-8") + "\nCommitted cleanup fixture.\n", encoding="utf-8")
        self.assertEqual(0, self.renderer.run(self.source, "render", "opencode"))
        expected = (self.source / ".opencode/agents/veyra.md").read_bytes()
        original_cleanup = config_apply_transaction._cleanup_scratch

        def interrupt_cleanup(*args, **kwargs):
            if kwargs.get("allowed_states") == {"COMMITTED"}:
                raise KeyboardInterrupt
            return original_cleanup(*args, **kwargs)

        with mock.patch.dict(os.environ, self.env, clear=True), \
             mock.patch("olympus.config_apply_transaction._cleanup_scratch", side_effect=interrupt_cleanup):
            code, output, errors = self.call_main(
                "config", "apply", "--scope", "global", "--harness", "opencode", "--execute",
            )
        self.assertEqual(4, code, output + errors)
        self.assertEqual(expected, managed.read_bytes())
        journal = root / ".olympus-cli-config-apply"
        self.assertEqual("COMMITTED", json.loads((journal / "record.json").read_text(encoding="utf-8"))["state"])

        with mock.patch.dict(os.environ, self.env, clear=True):
            recovered, recovery_output, recovery_errors = self.call_main(
                "config", "recover", "--scope", "global", "--harness", "opencode",
            )
            repeated, repeat_output, _ = self.call_main(
                "config", "recover", "--scope", "global", "--harness", "opencode",
            )
        self.assertEqual(0, recovered, recovery_output + recovery_errors)
        self.assertIn("committed_cleanup", recovery_output)
        self.assertEqual(0, repeated, repeat_output)
        self.assertIn("no_changes", repeat_output)
        self.assertEqual(expected, managed.read_bytes())
        self.assertFalse(journal.exists())
        self.assertEqual(config, (root / "opencode.jsonc").read_bytes())

    def test_slice_c8_global_apply_recovery_preserves_current_user_config(self):
        self.create_global_managed_install()
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        manifest_path = self.make_global_user_config_install()
        old_manifest = manifest_path.read_bytes()
        user_config = (root / "opencode.json").read_bytes()
        user_bytes = b"unowned and preserved\x00\xff"
        (root / "custom-user-file.bin").write_bytes(user_bytes)
        managed = root / "agents/veyra.md"
        old_managed = managed.read_bytes()
        prompt = self.source / "olympus/harnesses/opencode/agent-prompts/veyra.md"
        prompt.write_text(prompt.read_text(encoding="utf-8") + "\nCurrent receipt recovery fixture.\n",
                          encoding="utf-8")
        self.assertEqual(0, self.renderer.run(self.source, "render", "opencode"))
        original = os.replace

        def interrupt_after_replace(source, destination):
            result = original(source, destination)
            if Path(destination) == managed:
                raise KeyboardInterrupt
            return result

        with mock.patch.dict(os.environ, self.env, clear=True), \
             mock.patch("olympus.config_apply_transaction.os.replace", side_effect=interrupt_after_replace):
             code, output, errors = self.call_main("config", "apply", "--scope", "global", "--harness", "opencode",
                                                  "--execute", "--verbose")
        self.assertEqual(4, code, output + errors)
        self.assertIn("config recover --scope global --harness opencode", output + errors)
        self.assertIn('execution: "unconfirmed"', output)
        journal = root / ".olympus-cli-config-apply"
        record = json.loads((journal / "record.json").read_text(encoding="utf-8"))
        self.assertEqual((2, "global", "PREPARED"),
                         (record["schema_version"], record["scope"], record["state"]))
        self.assertNotEqual(old_managed, managed.read_bytes())
        self.assertEqual(old_manifest, manifest_path.read_bytes())

        with mock.patch.dict(os.environ, self.env, clear=True):
            recovered, output, recovery_error = self.call_main("config", "recover", "--scope", "global", "--harness", "opencode")
            repeated, repeat_output, _ = self.call_main("config", "recover", "--scope", "global", "--harness", "opencode")
        self.assertEqual(0, recovered, output + recovery_error)
        self.assertIn("rolled_back", output)
        self.assertEqual(0, repeated, repeat_output)
        self.assertIn("no_changes", repeat_output)
        self.assertEqual(old_managed, managed.read_bytes())
        self.assertEqual(old_manifest, manifest_path.read_bytes())
        self.assertEqual(user_config, (root / "opencode.json").read_bytes())
        self.assertEqual(user_bytes, (root / "custom-user-file.bin").read_bytes())
        self.assertFalse(journal.exists())

    def test_slice_c8_global_recovery_preserves_changed_user_config_bytes(self):
        self.create_global_managed_install()
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        manifest_path = self.make_global_user_config_install()
        original_manifest = manifest_path.read_bytes()
        managed = root / "agents/veyra.md"
        prompt = self.source / "olympus/harnesses/opencode/agent-prompts/veyra.md"
        prompt.write_text(prompt.read_text(encoding="utf-8") + "\nChanged user config recovery fixture.\n",
                          encoding="utf-8")
        self.assertEqual(0, self.renderer.run(self.source, "render", "opencode"))
        original = os.replace

        def interrupt_after_replace(source, destination):
            result = original(source, destination)
            if Path(destination) == managed:
                raise KeyboardInterrupt
            return result

        with mock.patch.dict(os.environ, self.env, clear=True), \
             mock.patch("olympus.config_apply_transaction.os.replace", side_effect=interrupt_after_replace):
            code, _, _ = self.call_main("config", "apply", "--scope", "global", "--harness", "opencode", "--execute")
        self.assertEqual(4, code)
        foreign = b"foreign bytes in user-owned OpenCode config"
        user_config = root / "opencode.json"
        user_config.write_bytes(foreign)
        with mock.patch.dict(os.environ, self.env, clear=True):
            recovered, output, recovery_error = self.call_main("config", "recover", "--scope", "global", "--harness", "opencode")
        self.assertEqual(0, recovered, output + recovery_error)
        self.assertIn("rolled_back", output)
        self.assertEqual(foreign, user_config.read_bytes())
        self.assertEqual(original_manifest, manifest_path.read_bytes())
        self.assertFalse((root / ".olympus-cli-config-apply").exists())

    @unittest.skipUnless(os.name == "nt" and shutil.which("pwsh"), "Cross-runtime target lock requires Windows PowerShell 7")
    def test_slice_c8_global_apply_and_installer_share_python_powershell_lock(self):
        self.create_global_managed_install()
        root = Path(self.env["OLYMPUS_OPENCODE_CONFIG_DIR"])
        manifest = root / "olympus/orchestrator-install.json"
        manifest_before = manifest.read_bytes()
        lock = source_edit._acquire_lock(root, create=True)
        script = self.source / "scripts/global-install.ps1"
        try:
            native = subprocess.run(
                [shutil.which("pwsh"), "-NoProfile", "-NonInteractive", "-File", str(script),
                 "-Harness", "opencode", "-SourceVersion", self.source_version, "-Update"],
                cwd=self.source, env=self.env, capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=30, check=False,
            )
        finally:
            source_edit._release_lock(lock)
        self.assertNotEqual(0, native.returncode, native.stdout + native.stderr)
        self.assertIn("OLYMPUS_TARGET_LOCK_BUSY", native.stdout + native.stderr)
        self.assertEqual(manifest_before, manifest.read_bytes())

        role = self.source / "olympus/harnesses/opencode/agent-prompts/veyra.md"
        role.write_text(role.read_text(encoding="utf-8") + "\nPowerShell-held lock fixture delta.\n", encoding="utf-8")
        self.assertEqual(0, self.renderer.run(self.source, "render", "opencode"))
        helper = self.source / "scripts/target-writer-lock.ps1"
        ps_quote = lambda value: str(value).replace("'", "''")
        body = (f". '{ps_quote(helper)}'; $l = Enter-OlympusTargetWriterLock '{ps_quote(root)}'; "
                "[Console]::Out.WriteLine('LOCKED'); [Console]::Out.Flush(); "
                "Start-Sleep -Seconds 8; Exit-OlympusTargetWriterLock $l")
        process = subprocess.Popen([shutil.which("pwsh"), "-NoProfile", "-NonInteractive", "-Command", body],
                                   cwd=self.source, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   text=True, encoding="utf-8")
        try:
            self.assertEqual("LOCKED", process.stdout.readline().strip())
            before = {path.name: path.read_bytes() for path in (manifest, root / "agents/veyra.md")}
            blocked = self.invoke_cli("config", "apply", "--scope", "global", "--harness", "opencode", "--execute", "--json")
            self.assertEqual(3, blocked.returncode, blocked.stdout + blocked.stderr)
            response = json.loads(blocked.stdout)
            self.assertEqual("blocked", response["result"])
            self.assertEqual("not_started", response["data"]["execution"])
            self.assertIn("stable global target writer lock", response["issues"][0]["message"])
            self.assertEqual(before, {path.name: path.read_bytes() for path in (manifest, root / "agents/veyra.md")})
            self.assertFalse((root / ".olympus-cli-config-apply").exists())
        finally:
            if process.poll() is None:
                process.terminate()
            process.communicate(timeout=15)

    def test_slice_c7_global_doctor_native_gate_is_explicit(self):
        self.create_global_managed_install()
        supported = os.name == "nt" or sys.platform.startswith("linux")
        response = self.json_query("doctor", "--scope", "global", "--harness", "opencode",
                                   code=0 if supported else 3)
        if supported:
            self.assertEqual("ok", response["result"])
            self.assertEqual("verified", response["data"]["harnesses"]["opencode"]["state"])
        else:
            self.assertEqual("blocked", response["result"])
            self.assertEqual(["native_verify_unavailable"], [issue["code"] for issue in response["issues"]])
            self.assertEqual("unavailable", response["data"]["harnesses"]["opencode"]["state"])

    def test_slice_c7_global_native_failure_reason_mapping(self):
        cases = {
            "GLOBAL_MANAGED_FILE_DRIFT": ("drift", "global_managed_file_drift", 1),
            "GLOBAL_VERSION_DRIFT": ("version_mismatch", "version_mismatch", 3),
            "GLOBAL_MANIFEST_INVALID": ("invalid_manifest", "invalid_global_manifest", 3),
            "GLOBAL_INSTALL_CONFLICT": ("conflict", "global_install_conflict", 3),
        }
        for reason, expected in cases.items():
            with self.subTest(reason=reason):
                line = f"GLOBAL_HARNESS_FAILED: opencode {reason}: synthetic detail"
                self.assertEqual(expected, global_readonly._native_failure_reason(line, "opencode"))
        self.assertEqual(("unavailable", "native_verify_unavailable", 3),
                         global_readonly._native_failure_reason("no trustworthy marker", "opencode"))

    def test_slice_c7_global_path_discovery_and_unsafe_symlinks(self):
        with mock.patch.dict(os.environ, self.env, clear=True):
            os.environ.pop("OLYMPUS_OPENCODE_CONFIG_DIR")
            os.environ["OPENCODE_CONFIG_DIR"] = str(self.sandbox / "plain-opencode")
            self.assertEqual(Path(self.env["XDG_CONFIG_HOME"]) / "olympus/opencode",
                             global_readonly._opencode_root())
        link = self.sandbox / "linked_opencode_root"
        link_target = self.sandbox / "opencode_root"
        try:
            link.symlink_to(link_target, target_is_directory=True)
        except (OSError, NotImplementedError) as error:
            self.skipTest(f"Host cannot create dangling symlink safety fixture: {error}")
        self.assertTrue(link.is_symlink())
        self.assertFalse(link_target.exists())
        self.env["OLYMPUS_OPENCODE_CONFIG_DIR"] = str(link)
        before = self.snapshot()
        link_entry = link.relative_to(self.sandbox).as_posix()
        self.assertEqual(os.readlink(link), before[0][link_entry][2])
        blocked = self.json_query("status", "--scope", "global", "--harness", "opencode", code=3)
        self.assertEqual("unsafe_global_root", blocked["issues"][0]["code"])
        self.assertEqual(before, self.snapshot(), "Unsafe global-root refusal must preserve the dangling link")
        self.assertTrue(link.is_symlink())
        self.assertFalse(link_target.exists())

    def test_slice_c7_global_doctor_version_mismatch_is_explicit(self):
        self.create_global_managed_install(version="v0.0.1")
        response = self.json_query("doctor", "--scope", "global", "--harness", "opencode", code=3)
        if os.name == "nt" or sys.platform.startswith("linux"):
            self.assertEqual("version_mismatch", response["data"]["harnesses"]["opencode"]["state"])
            self.assertEqual("version_mismatch", response["issues"][0]["code"])
        else:
            self.assertEqual("unavailable", response["data"]["harnesses"]["opencode"]["state"])
            self.assertEqual("native_verify_unavailable", response["issues"][0]["code"])


class SliceBLock(unittest.TestCase):
    _WORKER = r'''
import os
import sys
from pathlib import Path
from olympus import source_edit

source = Path(sys.argv[1])
route = sys.argv[2]
action = sys.argv[3]
inspection = Path(sys.argv[4]) if sys.argv[4] else None
lock = None
try:
    lock = source_edit._acquire_lock(source, create=(route == "edit"))
except source_edit.LockBusy:
    print("BUSY", flush=True)
    raise SystemExit(23)
except Exception as error:
    print("ERROR " + type(error).__name__, flush=True)
    raise SystemExit(24)

try:
    if route == "recover" and inspection is not None:
        inspection.write_text("inspected", encoding="utf-8")
    print("LOCKED", flush=True)
    if action == "hold":
        sys.stdin.readline()
    elif action == "raise":
        raise RuntimeError("fixture exception")
except RuntimeError:
    print("EXCEPTION", flush=True)
    raise SystemExit(17)
finally:
    if lock is not None:
        source_edit._release_lock(lock)
'''

    def setUp(self):
        temp_root = Path(tempfile.gettempdir())
        preferred_temp = temp_root / "opencode"
        if preferred_temp.is_dir():
            temp_root = preferred_temp
        self.temporary = tempfile.TemporaryDirectory(prefix="olympus-cli-lock espacio ñ-",
                                                     dir=temp_root)
        self.addCleanup(self.temporary.cleanup)
        self.sandbox = Path(self.temporary.name)
        self.source = self.sandbox / "origen canónico ñ"
        self.source.mkdir()
        self.environment = os.environ.copy()
        self.environment["PYTHONPATH"] = str(ROOT)
        self.environment["PYTHONDONTWRITEBYTECODE"] = "1"
        self.environment["PYTHONUTF8"] = "1"

    def _identity(self, path):
        metadata = path.stat()
        return metadata.st_dev, metadata.st_ino

    def _prepare_existing_lock(self, source):
        lock = source_edit._acquire_lock(source, create=True)
        identity = source_edit._lock_identity(lock)
        source_edit._release_lock(lock)
        return identity

    def _command(self, source, route, action, inspection=None):
        return [sys.executable, "-B", "-c", self._WORKER, str(source), route, action,
                str(inspection) if inspection is not None else ""]

    def _spawn_owner(self, source, route="edit", inspection=None):
        process = subprocess.Popen(self._command(source, route, "hold", inspection), cwd=ROOT,
                                   env=self.environment, stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   text=True, encoding="utf-8", bufsize=1)
        first_line = queue.Queue()
        reader = threading.Thread(target=lambda: first_line.put(process.stdout.readline()), daemon=True)
        reader.start()
        try:
            line = first_line.get(timeout=15)
        except queue.Empty:
            process.kill()
            process.communicate(timeout=5)
            self.fail("Lock owner did not report acquisition within 15 seconds")
        if line.strip() != "LOCKED":
            stdout, stderr = process.communicate(timeout=5)
            self.fail(f"Lock owner failed: {line!r} {stdout!r} {stderr!r}")
        return process

    def _stop_owner(self, process):
        if process.poll() is None:
            process.stdin.write("release\n")
            process.stdin.flush()
            stdout, stderr = process.communicate(timeout=10)
        else:
            stdout, stderr = process.communicate(timeout=10)
        self.assertEqual(0, process.returncode, (stdout, stderr))

    def _try_worker(self, source, route, inspection=None):
        return subprocess.run(self._command(source, route, "once", inspection), cwd=ROOT,
                              env=self.environment, capture_output=True, text=True,
                              encoding="utf-8", timeout=15, check=False)

    def test_slice_b_lock_creation_is_exclusive_empty_stable_and_private(self):
        path = self.source / ".olympus-cli-edit.lock"
        missing_recovery = self._try_worker(self.source, "recover")
        self.assertEqual(24, missing_recovery.returncode, missing_recovery.stdout + missing_recovery.stderr)
        self.assertFalse(path.exists(), "Recovery must not create a missing stable lock")

        lock = source_edit._acquire_lock(self.source, create=True)
        identity = source_edit._lock_identity(lock)
        self.assertFalse(os.get_inheritable(lock.descriptor))
        self.assertTrue(path.is_file())
        self.assertEqual(0, path.stat().st_size)
        source_edit._release_lock(lock)

        self.assertTrue(path.exists(), "Normal release must preserve the stable lock path")
        self.assertEqual(identity, self._identity(path))
        self.assertEqual(0, path.stat().st_size)
        stable_snapshot = helpers.snapshot_outputs({path})
        reopened = source_edit._acquire_lock(self.source, create=False)
        self.assertEqual(identity, source_edit._lock_identity(reopened))
        source_edit._release_lock(reopened)
        self.assertEqual(stable_snapshot, helpers.snapshot_outputs({path}))

    def test_slice_b_lock_aliases_resolve_to_one_canonical_lock(self):
        alias = self.source.parent / self.source.name / ".." / self.source.name
        lock = source_edit._acquire_lock(alias, create=True)
        try:
            self.assertEqual(self.source.resolve(), lock.path.parent)
            identity = source_edit._lock_identity(lock)
            with self.assertRaises(source_edit.LockBusy):
                source_edit._acquire_lock(self.source, create=False)
            self.assertEqual(identity, self._identity(self.source / ".olympus-cli-edit.lock"))
        finally:
            source_edit._release_lock(lock)

    def test_slice_b_lock_rejects_symlink_paths(self):
        link_target = self.sandbox / "external empty lock"
        link_target.touch()
        symlink = self.source / ".olympus-cli-edit.lock"
        try:
            os.symlink(link_target, symlink)
        except (NotImplementedError, OSError) as error:
            self.skipTest(f"Host cannot create a file symlink for the safety fixture: {error}")
        with self.assertRaises(source_edit.LockError):
            source_edit._acquire_lock(self.source, create=False)
        symlink.unlink()

    def test_slice_b_lock_rejects_hardlink_paths(self):
        link_target = self.sandbox / "external empty lock"
        link_target.touch()
        hardlink = self.source / ".olympus-cli-edit.lock"
        try:
            os.link(link_target, hardlink)
        except (NotImplementedError, OSError) as error:
            self.skipTest(f"Host cannot create a hard-link safety fixture: {error}")
        with self.assertRaises(source_edit.LockError):
            source_edit._acquire_lock(self.source, create=False)
        self.assertEqual(2, link_target.stat().st_nlink)

    def test_slice_b_lock_detects_identity_contradiction_and_path_substitution(self):
        lock = source_edit._acquire_lock(self.source, create=True)
        path = self.source / ".olympus-cli-edit.lock"
        identity = source_edit._lock_identity(lock)
        with self.assertRaises(source_edit.LockIdentityError):
            source_edit._lock_identity(lock, expected=(identity[0], identity[1] + 1))
        source_edit._release_lock(lock)

        replacement = self.source / "replacement"
        replacement.touch()
        replacement_identity = self._identity(replacement)
        os.replace(replacement, path)
        self.assertEqual(replacement_identity, self._identity(path))
        self.assertNotEqual(identity, replacement_identity)
        replacement_lock = source_edit._acquire_lock(self.source, create=False)
        try:
            with self.assertRaises(source_edit.LockIdentityError):
                source_edit._lock_identity(replacement_lock, expected=identity)
        finally:
            source_edit._release_lock(replacement_lock)
        self.assertTrue(path.exists(), "Identity failure must not unlink or recreate the substituted path")
        self.assertEqual(replacement_identity, self._identity(path))

    def test_slice_b_lock_edit_edit_contention_uses_kernel_locking(self):
        source = self.sandbox / "edit edit"
        source.mkdir()
        path = source / ".olympus-cli-edit.lock"
        owner = self._spawn_owner(source, "edit")
        try:
            identity = self._identity(path)
            self.assertEqual(0, path.stat().st_size)
            contender = self._try_worker(source, "edit")
            self.assertEqual(23, contender.returncode, contender.stdout + contender.stderr)
            self.assertEqual("BUSY", contender.stdout.strip())
            self.assertEqual(identity, self._identity(path))
            self.assertEqual(0, path.stat().st_size)
        finally:
            self._stop_owner(owner)

    def test_slice_b_lock_edit_recover_blocks_before_batch_inspection(self):
        source = self.sandbox / "edit recovery"
        source.mkdir()
        inspection = source / "batch inspection marker"
        owner = self._spawn_owner(source, "edit")
        try:
            identity = self._identity(source / ".olympus-cli-edit.lock")
            contender = self._try_worker(source, "recover", inspection)
            self.assertEqual(23, contender.returncode, contender.stdout + contender.stderr)
            self.assertEqual("BUSY", contender.stdout.strip())
            self.assertFalse(inspection.exists(), "Recovery inspected its batch before acquiring the active lock")
            self.assertEqual(identity, self._identity(source / ".olympus-cli-edit.lock"))
        finally:
            self._stop_owner(owner)

        recovered = self._try_worker(source, "recover", inspection)
        self.assertEqual(0, recovered.returncode, recovered.stdout + recovered.stderr)
        self.assertEqual("inspected", inspection.read_text(encoding="utf-8"))
        self.assertEqual(identity, self._identity(source / ".olympus-cli-edit.lock"))

    def test_slice_b_lock_recover_recover_contention(self):
        source = self.sandbox / "recovery recovery"
        source.mkdir()
        self._prepare_existing_lock(source)
        owner_inspection = source / "owner inspection marker"
        contender_inspection = source / "contender inspection marker"
        owner = self._spawn_owner(source, "recover", owner_inspection)
        try:
            identity = self._identity(source / ".olympus-cli-edit.lock")
            self.assertEqual("inspected", owner_inspection.read_text(encoding="utf-8"))
            contender = self._try_worker(source, "recover", contender_inspection)
            self.assertEqual(23, contender.returncode, contender.stdout + contender.stderr)
            self.assertEqual("BUSY", contender.stdout.strip())
            self.assertFalse(contender_inspection.exists())
            self.assertEqual(identity, self._identity(source / ".olympus-cli-edit.lock"))
        finally:
            self._stop_owner(owner)

    def test_slice_b_lock_releases_after_python_exception(self):
        path = self.source / ".olympus-cli-edit.lock"
        lock = source_edit._acquire_lock(self.source, create=True)
        identity = source_edit._lock_identity(lock)
        with self.assertRaisesRegex(ValueError, "fixture exception"):
            try:
                raise ValueError("fixture exception")
            finally:
                source_edit._release_lock(lock)
        self.assertTrue(path.exists())
        self.assertEqual(identity, self._identity(path))
        following = source_edit._acquire_lock(self.source, create=False)
        self.assertEqual(identity, source_edit._lock_identity(following))
        source_edit._release_lock(following)

    def test_slice_b_lock_releases_after_abrupt_process_termination(self):
        source = self.sandbox / "abrupt termination"
        source.mkdir()
        path = source / ".olympus-cli-edit.lock"
        owner = self._spawn_owner(source, "edit")
        identity = self._identity(path)
        owner.kill()
        owner.wait(timeout=10)
        owner.stdout.close()
        owner.stderr.close()
        owner.stdin.close()
        self.assertNotEqual(0, owner.returncode, "Owner must be terminated rather than normally releasing")
        self.assertEqual(identity, self._identity(path))

        following = source_edit._acquire_lock(source, create=False)
        self.assertEqual(identity, source_edit._lock_identity(following))
        self.assertEqual(0, path.stat().st_size)
        source_edit._release_lock(following)
        self.assertEqual(identity, self._identity(path))


def _model_edit_fixture(source):
    """Exercise multi-file Sol edits, Luna no-ops and both effort levels independently of live defaults."""
    path = source / "olympus/core/models.toml"
    text = path.read_text(encoding="utf-8")
    for role in CURRENT_ROLE_IDS:
        family, effort = ("sol", "high") if role in {"kael", "atlas", "talos"} else ("luna", "max")
        text = re.sub(rf'\[roles\.{role}\]\nfamily = "[^"]+"\neffort = "[^"]+"',
                      f'[roles.{role}]\nfamily = "{family}"\neffort = "{effort}"', text)
    path.write_text(text, encoding="utf-8")


class SliceBModelEdit(unittest.TestCase):
    def setUp(self):
        temp_root = Path(tempfile.gettempdir())
        preferred_temp = temp_root / "opencode"
        if preferred_temp.is_dir():
            temp_root = preferred_temp
        self.temporary = tempfile.TemporaryDirectory(prefix="olympus-cli-model espacio ñ-",
                                                     dir=temp_root)
        self.addCleanup(self.temporary.cleanup)
        self.sandbox = Path(self.temporary.name)
        self.source = self.sandbox / "source fixture ñ"
        shutil.copytree(ROOT / "olympus", self.source / "olympus",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        scripts = self.source / "scripts"
        scripts.mkdir()
        shutil.copy2(ROOT / "scripts/render_harnesses.py", scripts / "render_harnesses.py")
        _model_edit_fixture(self.source)
        self.renderer = load_file("slice_b_fixture_renderer", scripts / "render_harnesses.py")
        initial_outputs = self.renderer.outputs_for(self.source, "opencode")
        initial_outputs[self.source / "docs/HARNESS-CAPABILITIES.md"] = self.renderer.capability_doc(
            self.renderer.checked_sources(self.source)[2],
        )
        for path, content in initial_outputs.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content.encode("utf-8"))

    def model_edit(self):
        # Do not import TOML Kit at test-module import time; lock/A tests stay stdlib-only.
        from olympus import model_edit
        return model_edit

    def snapshot(self):
        paths = set(self.source.rglob("*"))
        inventory = {
            path.relative_to(self.source).as_posix():
            ("directory" if path.is_dir() else "file", path.stat().st_mode,
             path.stat().st_size, path.stat().st_mtime_ns)
            for path in paths
        }
        files = {path for path in paths if path.is_file()}
        return inventory, helpers.snapshot_outputs(files)

    def rendered_candidate_outputs(self, candidate):
        model_file = next(item for item in candidate.files
                          if item.relative_path == "olympus/core/models.toml")
        models, policies, capabilities, identities, roles = self.renderer.checked_sources(self.source)
        candidate_models = tomllib.loads(model_file.new_bytes.decode("utf-8"))
        outputs = self.renderer.opencode_outputs(self.source, candidate_models, policies, identities, roles)
        outputs[self.source / "docs/HARNESS-CAPABILITIES.md"] = self.renderer.capability_doc(capabilities)
        return outputs

    def assert_preview_matches_renderer(self, candidate):
        model_file = next(item for item in candidate.files
                          if item.relative_path == "olympus/core/models.toml")
        rendered = self.rendered_candidate_outputs(candidate)
        expected = {"olympus/core/models.toml"} if model_file.new_bytes != model_file.old_bytes else set()
        for path, content in rendered.items():
            expected_bytes = content.encode("utf-8")
            if expected_bytes != path.read_bytes():
                expected.add(path.relative_to(self.source).as_posix())
        self.assertEqual(expected, set(candidate.preview["data"]["write_set"]))
        self.assertEqual(expected, {item.relative_path for item in candidate.files})
        by_path = {item.relative_path: item for item in candidate.files}
        for path, content in rendered.items():
            relative = path.relative_to(self.source).as_posix()
            if relative in by_path:
                self.assertEqual(content.encode("utf-8"), by_path[relative].new_bytes)

    def test_slice_b_tomlkit_import_is_lazy_and_missing_dependency_blocks(self):
        result = subprocess.run(
            [sys.executable, "-B", "-c",
             "import sys; from olympus import model_edit; print('tomlkit' in sys.modules)"],
            cwd=ROOT,
            env={**os.environ, "PYTHONPATH": str(ROOT), "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True, text=True, encoding="utf-8", check=False, timeout=15,
        )
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("False", result.stdout.strip())

        model_edit = self.model_edit()
        before = self.snapshot()
        from unittest.mock import patch
        with patch.object(model_edit.importlib, "import_module", side_effect=ImportError("fixture absent")):
            with self.assertRaisesRegex(model_edit.ModelEditError, "tomlkit==0.13.3"):
                model_edit._build_set_family_candidate(self.source, "sol", "new-sol")
        self.assertEqual(before, self.snapshot(), "Missing optional dependency must not mutate the fixture")
        self.assertFalse((self.source / ".olympus-cli-edit.lock").exists())
        self.assertFalse((self.source / ".olympus-cli-edit").exists())

    def test_slice_b_toml_round_trip_preserves_bytes_newlines_and_final_newline(self):
        model_edit = self.model_edit()
        source = (self.source / "olympus/core/models.toml").read_bytes()
        lf = source.replace(b"\r\n", b"\n")
        variants = {
            "lf": lf,
            "crlf": lf.replace(b"\n", b"\r\n"),
            "no_final_newline": lf.rstrip(b"\n"),
        }
        for label, raw in variants.items():
            with self.subTest(label=label):
                candidate = model_edit._prepare_toml_candidate(
                    raw, {("families", "sol", "opencode"): "openai/new-sol"}
                )
                self.assertEqual(raw, candidate.old_bytes)
                self.assertEqual("openai/new-sol", tomllib.loads(candidate.new_bytes.decode("utf-8"))
                                 ["families"]["sol"]["opencode"])
                if label == "crlf":
                    self.assertEqual(0, candidate.new_bytes.replace(b"\r\n", b"").count(b"\n"))
                    self.assertTrue(candidate.new_bytes.endswith(b"\r\n"))
                elif label == "lf":
                    self.assertNotIn(b"\r", candidate.new_bytes)
                    self.assertTrue(candidate.new_bytes.endswith(b"\n"))
                else:
                    self.assertFalse(candidate.new_bytes.endswith(b"\n"))

    def test_slice_b_toml_preserves_comments_order_quoted_dotted_inline_and_string_style(self):
        model_edit = self.model_edit()
        raw = (
            b"# unrelated target text: families.sol.opencode = 'fake-id'\n"
            b"families.\"sol\".opencode = 'old-opencode' # preserve comment\n"
            b"families.luna = { opencode = 'openai/luna' }\n"
            b"note = \"opencode = 'not-a-target'\"\n"
            b"[roles.\"kael\"]\n"
            b"family = 'sol'\n"
            b"effort = \"\"\"high\"\"\"\n"
            b"[roles.veyra]\n"
            b"family = 'luna'\n"
            b"effort = 'max'"
        )
        candidate = model_edit._prepare_toml_candidate(raw, {
            ("families", "sol", "opencode"): "new-opencode",
            ("families", "luna", "opencode"): "openai/new-luna",
            ("roles", "kael", "effort"): "max",
        })
        self.assertEqual(b"families.\"sol\".opencode = 'new-opencode' # preserve comment\n",
                         next(line for line in candidate.new_bytes.splitlines(keepends=True)
                              if line.startswith(b'families."sol".opencode')))
        self.assertIn(b"families.luna = { opencode = 'openai/new-luna' }\n",
                      candidate.new_bytes)
        self.assertIn(b"note = \"opencode = 'not-a-target'\"\n", candidate.new_bytes)
        self.assertIn(b'effort = """max"""\n', candidate.new_bytes)
        self.assertEqual("max", tomllib.loads(candidate.new_bytes.decode("utf-8"))["roles"]["kael"]["effort"])

    def test_slice_b_ids_require_full_ascii_identifier_match(self):
        model_edit = self.model_edit()
        for valid in ("openai/gpt-6.1-sol", "gpt-6-luna", "A1._:/-Z"):
            with self.subTest(valid=valid):
                self.assertEqual(valid, model_edit._validate_id(valid, "fixture ID"))
        for invalid in ("", " starts-with-space", "ends-with-space ", "has space", "quote'", "quote\"",
                        "back\\slash", "line\nbreak", "trailing-newline\n", "hash#", "brace{", "tab\t", "éclair"):
            with self.subTest(invalid=invalid):
                with self.assertRaises(model_edit.ModelEditError):
                    model_edit._validate_id(invalid, "fixture ID")
        with self.assertRaises(model_edit.ModelEditError):
            model_edit._prepare_toml_candidate(
                (self.source / "olympus/core/models.toml").read_bytes(),
                {("families", "sol", "opencode"): "bad ID"},
            )

    def test_slice_b_toml_rejects_mixed_malformed_incompatible_and_unauthorized_edits(self):
        model_edit = self.model_edit()
        baseline = (self.source / "olympus/core/models.toml").read_bytes()
        normalized = baseline.replace(b"\r\n", b"\n")
        mixed = normalized.replace(b"\n", b"\r\n", 1)
        with self.assertRaisesRegex(model_edit.ModelEditError, "Mixed LF/CRLF"):
            model_edit._prepare_toml_candidate(mixed, {("families", "sol", "opencode"): "new-id"})
        invalid_effort = baseline.replace(b'effort = "high"', b'effort = "bad\\nvalue"', 1)
        for raw in (b"[families\n", baseline.replace(b"openai/gpt-6.2-sol", b"invalid id", 1), invalid_effort):
            with self.subTest(raw=raw[:24]):
                with self.assertRaises(model_edit.ModelEditError):
                    model_edit._prepare_toml_candidate(raw, {("families", "sol", "codex"): "new-codex"})
        for updates in (
            {("identities", "kael", "display"): "New identity"},
            {("families", "sol", "opencode"): 42},
            {("roles", "unknown", "effort"): "high"},
            {("roles", "kael", "effort"): "vendor-invented"},
        ):
            with self.subTest(updates=updates):
                with self.assertRaises(model_edit.ModelEditError):
                    model_edit._prepare_toml_candidate(baseline, updates)

    def test_slice_b_accepts_declared_effort_unused_by_default_roles(self):
        candidate = self.model_edit()._build_set_role_candidate(ROOT, "veyra", effort="max")
        self.assertEqual("max", candidate.preview["data"]["request"]["effort"]["new"])

    def test_slice_b_family_candidate_identifies_all_roles_and_exact_renderer_outputs(self):
        model_edit = self.model_edit()
        before = self.snapshot()
        candidate = model_edit._build_set_family_candidate(
            self.source, "sol", "openai/sol-next"
        )
        self.assertEqual(before, self.snapshot(), "Preview must be completely in memory")
        self.assertEqual(["atlas", "kael", "talos"],
                         candidate.preview["data"]["affected_roles"])
        self.assertEqual("openai/gpt-6.2-sol", candidate.preview["data"]["roles"][0]
                         ["models"]["opencode"]["old"])
        rows = {row["role"]: row for row in candidate.preview["data"]["roles"]}
        self.assertEqual({"opencode": "agent"}, rows["kael"]["representation"])
        self.assertNotIn("aegis", rows)
        self.assertEqual("openai/sol-next", rows["kael"]["models"]["opencode"]["new"])
        self.assertEqual({"opencode"}, set(rows["kael"]["models"]))
        self.assertEqual(1, candidate.preview["schema_version"])
        self.assertEqual(candidate.preview, json.loads(json.dumps(candidate.preview, ensure_ascii=False)))
        human = model_edit._format_preview_human(candidate.preview)
        for row in rows.values():
            for field in ("family", "effort"):
                self.assertIn(row[field]["old"], human)
                self.assertIn(row[field]["new"], human)
            self.assertIn(row["models"]["opencode"]["old"], human)
            self.assertIn(row["models"]["opencode"]["new"], human)
        self.assert_preview_matches_renderer(candidate)
        self.assertFalse((self.source / ".olympus-cli-edit.lock").exists())
        self.assertFalse((self.source / ".olympus-cli-edit").exists())

    def test_slice_b_specialist_candidate_preserves_other_roles_and_outputs(self):
        model_edit = self.model_edit()
        before = self.snapshot()
        candidate = model_edit._build_set_role_candidate(self.source, "veyra", family="sol", effort="high")
        self.assertEqual(before, self.snapshot())
        self.assertEqual(["veyra"], candidate.preview["data"]["affected_roles"])
        model_file = next(item for item in candidate.files if item.relative_path == "olympus/core/models.toml")
        old = tomllib.loads(model_file.old_bytes.decode("utf-8"))
        new = tomllib.loads(model_file.new_bytes.decode("utf-8"))
        self.assertEqual("sol", new["roles"]["veyra"]["family"])
        self.assertEqual("high", new["roles"]["veyra"]["effort"])
        for role in set(old["roles"]) - {"veyra"}:
            self.assertEqual(old["roles"][role], new["roles"][role])
        self.assertEqual({"olympus/core/models.toml", ".opencode/agents/veyra.md"},
                         set(candidate.preview["data"]["write_set"]))
        self.assert_preview_matches_renderer(candidate)

    def test_slice_b_effort_only_candidate_changes_one_role_and_is_renderer_exact(self):
        model_edit = self.model_edit()
        candidate = model_edit._build_set_role_candidate(self.source, "talos", effort="max")
        self.assertEqual(["talos"], candidate.preview["data"]["affected_roles"])
        row = candidate.preview["data"]["roles"][0]
        self.assertEqual({"old": "high", "new": "max"}, row["effort"])
        self.assertEqual(row["models"]["opencode"]["old"], row["models"]["opencode"]["new"])
        self.assert_preview_matches_renderer(candidate)

    def test_slice_b_kael_root_and_retired_aegis_role_is_rejected(self):
        model_edit = self.model_edit()
        kael = model_edit._build_set_role_candidate(self.source, "kael", family="luna", effort="max")
        kael_row = kael.preview["data"]["roles"][0]
        self.assertEqual({"opencode": "agent"}, kael_row["representation"])
        self.assertNotIn("CODEX.md", kael.preview["data"]["write_set"])
        self.assert_preview_matches_renderer(kael)

        with self.assertRaisesRegex(model_edit.ModelEditError, "Unknown canonical role"):
            model_edit._build_set_role_candidate(self.source, "aegis", family="sol", effort="high")

    def test_slice_b_noop_has_no_files_lock_scratch_or_source_mutations(self):
        model_edit = self.model_edit()
        before = self.snapshot()
        family = model_edit._build_set_family_candidate(
            self.source, "sol",
            tomllib.loads((self.source / "olympus/core/models.toml").read_text(encoding="utf-8"))
            ["families"]["sol"]["opencode"],
        )
        role = model_edit._build_set_role_candidate(self.source, "veyra", family="luna", effort="max")
        self.assertTrue(family.preview["data"]["no_op"])
        self.assertEqual("no_changes", family.preview["result"])
        self.assertEqual([], family.preview["data"]["write_set"])
        self.assertEqual((), family.files)
        self.assertEqual("no_changes", role.preview["result"])
        self.assertEqual([], role.preview["data"]["write_set"])
        self.assertEqual(before, self.snapshot())
        self.assertFalse((self.source / ".olympus-cli-edit.lock").exists())
        self.assertFalse((self.source / ".olympus-cli-edit").exists())

    def test_slice_b_candidate_rejects_drift_missing_and_mixed_newline_outputs(self):
        model_edit = self.model_edit()
        drift = self.source / ".opencode/agents/veyra.md"
        original = drift.read_bytes()
        drift.write_bytes(original + b"# drift\n")
        with self.assertRaisesRegex(model_edit.ModelEditError, "drift"):
            model_edit._build_set_family_candidate(self.source, "sol", "openai/new-sol")
        drift.write_bytes(original)

        drift.unlink()
        with self.assertRaisesRegex(model_edit.ModelEditError, "Missing renderer resource"):
            model_edit._build_set_family_candidate(self.source, "sol", "openai/new-sol")
        drift.write_bytes(original)

        drift.write_bytes(original.replace(b"\n", b"\r\n", 1))
        with self.assertRaisesRegex(model_edit.ModelEditError, "Mixed LF/CRLF"):
            model_edit._build_set_family_candidate(self.source, "sol", "openai/new-sol")

    def test_slice_b_candidate_rejects_linked_outputs(self):
        model_edit = self.model_edit()
        output = self.source / ".opencode/agents/veyra.md"
        link_target = self.sandbox / "linked-output-target"
        link_target.write_bytes(output.read_bytes())
        output.unlink()
        try:
            os.link(link_target, output)
        except (NotImplementedError, OSError) as error:
            output.write_bytes(link_target.read_bytes())
            self.skipTest(f"Host cannot create a hard-link safety fixture: {error}")
        with self.assertRaisesRegex(model_edit.ModelEditError, "Hard-linked"):
            model_edit._build_set_family_candidate(self.source, "sol", "openai/new-sol")

    def test_slice_b_candidate_rejects_symlinked_outputs(self):
        model_edit = self.model_edit()
        output = self.source / ".opencode/agents/veyra.md"
        link_target = self.sandbox / "symlink-output-target"
        link_target.write_bytes(output.read_bytes())
        output.unlink()
        try:
            os.symlink(link_target, output)
        except (NotImplementedError, OSError) as error:
            output.write_bytes(link_target.read_bytes())
            self.skipTest(f"Host cannot create a symlink safety fixture: {error}")
        with self.assertRaisesRegex(model_edit.ModelEditError, "Linked/reparse"):
            model_edit._build_set_family_candidate(self.source, "sol", "openai/new-sol")

    def _snapshot_without_batch_control(self):
        inventory, contents = self.snapshot()
        inventory = {
            relative: value for relative, value in inventory.items()
            if relative != ".olympus-cli-edit.lock"
            and relative != ".olympus-cli-edit"
            and not relative.startswith(".olympus-cli-edit/")
        }
        contents = {
            path: value for path, value in contents.items()
            if path.name != ".olympus-cli-edit.lock"
            and self._relative_from(path, self.source) != ".olympus-cli-edit"
            and not self._relative_from(path, self.source).startswith(".olympus-cli-edit/")
        }
        return inventory, contents

    def _snapshot_outside_targets(self, candidate):
        inventory, contents = self._snapshot_without_batch_control()
        targets = {item.relative_path for item in candidate.files}
        changed_parent_directories = set()
        for target in targets:
            parent = Path(target).parent
            while parent != Path("."):
                changed_parent_directories.add(parent.as_posix())
                parent = parent.parent
        inventory = {
            path: ((value[0], value[1], value[2], None)
                   if path in changed_parent_directories and value[0] == "directory" else value)
            for path, value in inventory.items() if path not in targets
        }
        contents = {
            path: value for path, value in contents.items()
            if self._relative_from(path, self.source) not in targets
        }
        return inventory, contents

    def _relative_from(self, path, root):
        return path.relative_to(root).as_posix()

    def test_slice_b_batch_persists_prepared_record_backups_and_staging_only(self):
        model_edit = self.model_edit()
        candidate = model_edit._build_set_family_candidate(
            self.source, "sol", "openai/sol-batch"
        )
        before = self._snapshot_without_batch_control()
        original_targets = {
            item.relative_path: (item.old_bytes, item.mode, item.path.stat().st_mtime_ns,
                                 (item.path.stat().st_dev, item.path.stat().st_ino))
            for item in candidate.files
        }

        prepared = source_edit._prepare_batch(candidate)

        self.assertIsInstance(prepared, source_edit._PreparedBatch)
        self.assertEqual("PREPARED", prepared.record["state"])
        self.assertEqual(1, prepared.record["schema_version"])
        self.assertEqual(prepared.operation_id, prepared.record["operation_id"])
        self.assertTrue(prepared.operation_id)
        self.assertEqual(str(self.source.resolve()), prepared.record["source_root"])
        self.assertEqual(".olympus-cli-edit.lock", prepared.record["lock_identity"]["path"])
        lock_path = self.source / ".olympus-cli-edit.lock"
        self.assertEqual((lock_path.stat().st_dev, lock_path.stat().st_ino),
                         (prepared.record["lock_identity"]["st_dev"],
                          prepared.record["lock_identity"]["st_ino"]))
        self.assertEqual(tuple(candidate.preview["data"]["write_set"]), prepared.write_set)
        self.assertEqual(prepared.record, json.loads(prepared.record_path.read_text(encoding="utf-8")))

        file_records = {entry["path"]: entry for entry in prepared.record["files"]}
        self.assertEqual(set(candidate.preview["data"]["write_set"]), set(file_records))
        self.assertIn("olympus/core/models.toml", file_records)
        for item in candidate.files:
            entry = file_records[item.relative_path]
            backup = prepared.scratch_path / entry["backup"]
            staged = prepared.scratch_path / entry["staged"]
            self.assertEqual(item.old_bytes, backup.read_bytes())
            self.assertEqual(item.new_bytes, staged.read_bytes())
            self.assertEqual(item.old_bytes, item.path.read_bytes(), "T015 must not replace original targets")
            self.assertEqual(item.mode, os.stat(backup).st_mode & 0o7777)
            self.assertEqual(item.mode, os.stat(staged).st_mode & 0o7777)
            self.assertEqual(hashlib.sha256(item.old_bytes).hexdigest(), entry["old_sha256"])
            self.assertEqual(hashlib.sha256(item.new_bytes).hexdigest(), entry["new_sha256"])
            self.assertEqual(item.old_sha256, entry["old_sha256"])
            self.assertEqual(item.new_sha256, entry["new_sha256"])
            self.assertEqual(item.mode, entry["mode"])
            self.assertEqual(original_targets[item.relative_path],
                             (item.path.read_bytes(), item.mode, item.path.stat().st_mtime_ns,
                              (item.path.stat().st_dev, item.path.stat().st_ino)))

        read_records = {entry["path"]: entry for entry in prepared.record["read_set"]}
        self.assertEqual(set(candidate.read_set), set(read_records))
        self.assertIn("docs/HARNESS-CAPABILITIES.md", read_records)
        for relative, signature in candidate.read_set.items():
            entry = read_records[relative]
            self.assertEqual(signature[0], entry["kind"])
            self.assertEqual(signature[3], entry["mode"])
            self.assertEqual(signature[-1] if signature[0] == "file" else None, entry["sha256"])
        self.assertEqual(before, self._snapshot_without_batch_control(),
                         "Only the stable lock and private batch scratch may be added")
        self.assertEqual(0, lock_path.stat().st_size)
        self.assertFalse((prepared.scratch_path / ".record.json.tmp").exists())

    def test_slice_b_batch_noop_creates_no_lock_or_scratch(self):
        model_edit = self.model_edit()
        candidate = model_edit._build_set_family_candidate(
            self.source, "sol",
            tomllib.loads((self.source / "olympus/core/models.toml").read_text(encoding="utf-8"))
            ["families"]["sol"]["opencode"],
        )
        before = self.snapshot()

        result = source_edit._prepare_batch(candidate)

        self.assertIsNone(result)
        self.assertEqual(before, self.snapshot())
        self.assertFalse((self.source / ".olympus-cli-edit.lock").exists())
        self.assertFalse((self.source / ".olympus-cli-edit").exists())

    def test_slice_b_batch_rejects_readset_drift_before_creating_control_files(self):
        model_edit = self.model_edit()
        for relative in ("olympus/policies/orchestration.toml", "docs/HARNESS-CAPABILITIES.md"):
            with self.subTest(relative=relative):
                candidate = model_edit._build_set_role_candidate(
                    self.source, "veyra", family="sol", effort="high"
                )
                unrelated_input = self.source / relative
                original = unrelated_input.read_bytes()
                unrelated_input.write_bytes(original + b"\n# fixture drift\n")
                before = self.snapshot()

                with self.assertRaises(source_edit.BatchConflict):
                    source_edit._prepare_batch(candidate)

                self.assertEqual(before, self.snapshot())
                self.assertFalse((self.source / ".olympus-cli-edit.lock").exists())
                self.assertFalse((self.source / ".olympus-cli-edit").exists())
                unrelated_input.write_bytes(original)

    def test_slice_b_batch_rejects_mode_drift_before_creating_control_files(self):
        model_edit = self.model_edit()
        candidate = model_edit._build_set_role_candidate(
            self.source, "veyra", family="sol", effort="high"
        )
        target = self.source / "olympus/core/models.toml"
        original_mode = stat.S_IMODE(target.stat().st_mode)
        changed_mode = (original_mode & ~stat.S_IWRITE
                        if original_mode & stat.S_IWRITE else original_mode | stat.S_IWRITE)
        os.chmod(target, changed_mode)
        if stat.S_IMODE(target.stat().st_mode) == original_mode:
            self.skipTest("Host filesystem does not expose a mutable fixture mode")
        before = self.snapshot()

        with self.assertRaisesRegex(source_edit.BatchConflict, "read-set drift"):
            source_edit._prepare_batch(candidate)

        self.assertEqual(before, self.snapshot())
        self.assertFalse((self.source / ".olympus-cli-edit.lock").exists())
        self.assertFalse((self.source / ".olympus-cli-edit").exists())

    def test_slice_b_batch_rejects_unsafe_target_path_before_control_files(self):
        from dataclasses import replace

        model_edit = self.model_edit()
        candidate = model_edit._build_set_role_candidate(
            self.source, "veyra", family="sol", effort="high"
        )
        unsafe = replace(candidate.files[0], relative_path="../outside", path=self.source.parent / "outside")
        invalid_candidate = replace(candidate, files=(unsafe, *candidate.files[1:]))
        before = self.snapshot()

        with self.assertRaisesRegex(source_edit.BatchBlocked, "Unsafe source-relative path"):
            source_edit._prepare_batch(invalid_candidate)

        self.assertEqual(before, self.snapshot())
        self.assertFalse((self.source / ".olympus-cli-edit.lock").exists())
        self.assertFalse((self.source / ".olympus-cli-edit").exists())

    def test_slice_b_batch_rejects_symlinked_output_before_control_files(self):
        model_edit = self.model_edit()
        candidate = model_edit._build_set_role_candidate(
            self.source, "veyra", family="sol", effort="high"
        )
        target = self.source / ".opencode/agents/veyra.md"
        link_target = self.sandbox / "unsafe-output-target"
        link_target.write_bytes(target.read_bytes())
        target.unlink()
        try:
            os.symlink(link_target, target)
        except (NotImplementedError, OSError) as error:
            target.write_bytes(link_target.read_bytes())
            self.skipTest(f"Host cannot create a symlink safety fixture: {error}")
        before = self.snapshot()

        with self.assertRaisesRegex(source_edit.BatchBlocked, "Linked/reparse"):
            source_edit._prepare_batch(candidate)

        self.assertEqual(before, self.snapshot())
        self.assertTrue(target.is_symlink())
        self.assertEqual(link_target.read_bytes(), target.read_bytes())
        self.assertFalse((self.source / ".olympus-cli-edit.lock").exists())
        self.assertFalse((self.source / ".olympus-cli-edit").exists())

    def test_slice_b_batch_rejects_hardlinked_target_without_changing_it(self):
        model_edit = self.model_edit()
        candidate = model_edit._build_set_role_candidate(
            self.source, "veyra", family="sol", effort="high"
        )
        target = self.source / ".opencode/agents/veyra.md"
        external_alias = self.sandbox / "external-hardlink-target"
        original = target.read_bytes()
        external_alias.write_bytes(original)
        target.unlink()
        try:
            os.link(external_alias, target)
        except (NotImplementedError, OSError) as error:
            target.write_bytes(original)
            self.skipTest(f"Host cannot create a hard-link safety fixture: {error}")
        before = self.snapshot()

        with self.assertRaisesRegex(source_edit.BatchBlocked, "Hard-linked"):
            source_edit._prepare_batch(candidate)

        self.assertEqual(before, self.snapshot())
        self.assertEqual(original, target.read_bytes())
        self.assertEqual(original, external_alias.read_bytes())
        self.assertFalse((self.source / ".olympus-cli-edit.lock").exists())
        self.assertFalse((self.source / ".olympus-cli-edit").exists())

    def test_slice_b_batch_record_failure_preserves_staging_and_never_replaces_targets(self):
        from unittest.mock import patch

        model_edit = self.model_edit()
        candidate = model_edit._build_set_role_candidate(
            self.source, "veyra", family="sol", effort="high"
        )
        before_targets = {
            item.relative_path: (item.old_bytes, item.mode, item.path.stat().st_mtime_ns,
                                 (item.path.stat().st_dev, item.path.stat().st_ino))
            for item in candidate.files
        }
        original_replace = os.replace
        target_replacements = []
        record_path = self.source / ".olympus-cli-edit/record.json"

        def fail_record_replace(source, destination):
            destination = Path(destination)
            if destination in {item.path for item in candidate.files}:
                target_replacements.append(destination)
                raise AssertionError("T015 must not replace a target")
            if destination == record_path:
                raise OSError("fixture failure before PREPARED record replacement")
            return original_replace(source, destination)

        with patch.object(source_edit.os, "replace", side_effect=fail_record_replace):
            with self.assertRaises(source_edit.BatchBlocked):
                source_edit._prepare_batch(candidate)

        self.assertEqual([], target_replacements)
        self.assertTrue((self.source / ".olympus-cli-edit.lock").is_file())
        self.assertFalse(record_path.exists())
        self.assertTrue((self.source / ".olympus-cli-edit/.record.json.tmp").is_file())
        for item in candidate.files:
            self.assertEqual(before_targets[item.relative_path],
                             (item.path.read_bytes(), item.mode, item.path.stat().st_mtime_ns,
                              (item.path.stat().st_dev, item.path.stat().st_ino)))
        scratch = self.source / ".olympus-cli-edit"
        for index, item in enumerate(candidate.files):
            self.assertEqual(item.old_bytes, (scratch / "backups" / f"file-{index:04d}.old").read_bytes())
            self.assertEqual(item.new_bytes, (scratch / "staged" / f"file-{index:04d}.new").read_bytes())

    def _family_candidate(self):
        return self.model_edit()._build_set_family_candidate(
            self.source, "sol", "openai/sol-t016"
        )

    def _prepared_family(self):
        candidate = self._family_candidate()
        prepared = source_edit._prepare_batch(candidate)
        self.assertIsNotNone(prepared)
        return candidate, prepared

    def _replace_prepared_targets(self, prepared, relatives):
        selected = set(relatives)
        lock = source_edit._acquire_lock(self.source, create=False)
        try:
            identity = source_edit._lock_identity(lock)
            for index, entry in enumerate(prepared.record["files"]):
                if entry["path"] not in selected:
                    continue
                source_edit._lock_identity(lock, identity)
                os.replace(prepared.scratch_path / entry["staged"], self.source / entry["path"])
        finally:
            source_edit._release_lock(lock)

    def _run_abrupt_commit(self, prepared, target_count):
        payload = {
            "operation_id": prepared.operation_id,
            "source_root": str(prepared.source_root),
            "scratch_path": str(prepared.scratch_path),
            "record_path": str(prepared.record_path),
            "write_set": list(prepared.write_set),
            "record": prepared.record,
        }
        script = r'''
import json, os, sys
from pathlib import Path
from olympus import source_edit
data = json.loads(sys.argv[1])
prepared = source_edit._PreparedBatch(
    operation_id=data["operation_id"], source_root=Path(data["source_root"]),
    scratch_path=Path(data["scratch_path"]), record_path=Path(data["record_path"]),
    write_set=tuple(data["write_set"]), record=data["record"],
)
targets = {str(Path(data["source_root"]) / relative) for relative in data["write_set"]}
original = os.replace
count = 0
def abrupt_replace(src, dst):
    global count
    result = original(src, dst)
    if str(Path(dst)) in targets:
        count += 1
        if count == int(sys.argv[2]):
            os._exit(91)
    return result
source_edit.os.replace = abrupt_replace
source_edit._commit_batch(prepared)
'''
        result = subprocess.run(
            [sys.executable, "-B", "-c", script, json.dumps(payload), str(target_count)],
            cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT), "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True, text=True, encoding="utf-8", check=False, timeout=30,
        )
        self.assertEqual(91, result.returncode, result.stderr)

    def _run_abrupt_recovery(self, source, restore_count):
        script = r'''
import builtins, os, sys
from pathlib import Path
original_import = builtins.__import__
def stdlib_only(name, *args, **kwargs):
    if name == "tomlkit" or name.startswith("tomlkit."):
        raise AssertionError("recovery attempted to import TOML Kit")
    return original_import(name, *args, **kwargs)
builtins.__import__ = stdlib_only
from olympus import source_edit
original_replace = os.replace
count = 0
def abrupt_restore(src, dst):
    global count
    result = original_replace(src, dst)
    if "rollback-file-" in Path(src).name:
        count += 1
        if count == int(sys.argv[2]):
            os._exit(92)
    return result
source_edit.os.replace = abrupt_restore
source_edit._recover_batch(Path(sys.argv[1]))
'''
        base_executable = Path(sys.base_prefix) / "python.exe"
        if os.name != "nt":
            base_executable = Path(sys.base_prefix) / "bin" / "python3.11"
        python = str(base_executable) if base_executable.is_file() else sys.executable
        result = subprocess.run(
            [python, "-B", "-c", script, str(source), str(restore_count)],
            cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT), "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True, text=True, encoding="utf-8", check=False, timeout=30,
        )
        self.assertEqual(92, result.returncode, result.stderr)

    def _assert_targets_old(self, candidate):
        for item in candidate.files:
            self.assertEqual(item.old_bytes, item.path.read_bytes(), item.relative_path)
            self.assertEqual(item.mode, stat.S_IMODE(item.path.stat().st_mode), item.relative_path)
        self.assertEqual("PASS", self.renderer_check())

    def renderer_check(self):
        for path, expected in self.renderer.outputs_for(self.source, "opencode").items():
            if path.read_bytes() != expected.encode("utf-8"):
                return "FAIL"
        return "PASS"

    def test_slice_b_commit_uses_individual_replace_and_confirms_complete_renderer_state(self):
        from unittest.mock import patch

        candidate, prepared = self._prepared_family()
        before = self._snapshot_outside_targets(candidate)
        target_paths = {item.path for item in candidate.files}
        replacements = []
        original_replace = os.replace

        def record_replacements(source, destination):
            destination = Path(destination)
            if destination in target_paths:
                replacements.append(destination)
            return original_replace(source, destination)

        with patch.object(source_edit.os, "replace", side_effect=record_replacements):
            self.assertEqual("committed", source_edit._commit_batch(prepared))

        self.assertEqual(list(sorted(target_paths)), replacements)
        self.assertEqual(before, self._snapshot_outside_targets(candidate))
        self.assertFalse((self.source / ".olympus-cli-edit").exists())
        lock = self.source / ".olympus-cli-edit.lock"
        self.assertTrue(lock.is_file())
        self.assertEqual(0, lock.stat().st_size)
        self.assertEqual((prepared.record["lock_identity"]["st_dev"],
                          prepared.record["lock_identity"]["st_ino"]),
                         (lock.stat().st_dev, lock.stat().st_ino))
        for item in candidate.files:
            self.assertEqual(item.new_bytes, item.path.read_bytes(), item.relative_path)
            self.assertEqual(item.mode, stat.S_IMODE(item.path.stat().st_mode), item.relative_path)
        self.assertEqual("PASS", self.renderer_check())

    def test_slice_b_caught_replacement_failure_rolls_back_under_same_lock(self):
        from unittest.mock import patch

        candidate, prepared = self._prepared_family()
        before = self._snapshot_outside_targets(candidate)
        fail_target = candidate.files[2].path
        target_paths = {item.path for item in candidate.files}
        failed = False
        touched = []
        original_replace = os.replace

        def fail_one_target(source, destination):
            nonlocal failed
            destination = Path(destination)
            if destination == fail_target and not failed:
                failed = True
                raise OSError("fixture replacement failure")
            if destination in target_paths:
                touched.append(destination)
            return original_replace(source, destination)

        with patch.object(source_edit.os, "replace", side_effect=fail_one_target):
            with self.assertRaisesRegex(source_edit.BatchError, "rollback was confirmed"):
                source_edit._commit_batch(prepared)

        self.assertTrue(failed)
        self.assertGreaterEqual(len(touched), 4, "two committed targets must be restored individually")
        self._assert_targets_old(candidate)
        self.assertEqual(before, self._snapshot_outside_targets(candidate))
        self.assertFalse((self.source / ".olympus-cli-edit").exists())
        lock = self.source / ".olympus-cli-edit.lock"
        self.assertTrue(lock.is_file())
        self.assertEqual(0, lock.stat().st_size)
        self.assertEqual((prepared.record["lock_identity"]["st_dev"],
                          prepared.record["lock_identity"]["st_ino"]),
                         (lock.stat().st_dev, lock.stat().st_ino))

    def test_slice_b_abrupt_partial_commit_and_interrupted_recovery_are_repeatable(self):
        candidate, prepared = self._prepared_family()
        before = self._snapshot_outside_targets(candidate)
        self._run_abrupt_commit(prepared, 3)
        persisted = json.loads(prepared.record_path.read_text(encoding="utf-8"))
        self.assertEqual("PREPARED", persisted["state"])
        self.assertEqual(3, sum(item.path.read_bytes() == item.new_bytes for item in candidate.files))

        # Recovery itself dies after two verified restore renames. Its backups
        # remain intact, and a second explicit recovery completes the rollback.
        self._run_abrupt_recovery(self.source, 2)
        self.assertTrue(prepared.record_path.is_file())
        self.assertEqual("PREPARED", json.loads(prepared.record_path.read_text(encoding="utf-8"))["state"])
        for entry in prepared.record["files"]:
            backup = prepared.scratch_path / entry["backup"]
            self.assertEqual(entry["old_sha256"], hashlib.sha256(backup.read_bytes()).hexdigest())

        from unittest.mock import patch
        original_import = __import__

        def reject_editor(name, *args, **kwargs):
            if name == "tomlkit" or name.startswith("tomlkit."):
                raise AssertionError("recovery imported the optional editor")
            return original_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=reject_editor):
            self.assertEqual("rolled_back", source_edit._recover_batch(self.source))
        self._assert_targets_old(candidate)
        self.assertEqual(before, self._snapshot_outside_targets(candidate))
        self.assertFalse((self.source / ".olympus-cli-edit").exists())
        self.assertEqual("no_changes", source_edit._recover_batch(self.source))

    def test_slice_b_recovery_prepared_old_and_all_new_both_finish_old(self):
        candidate, prepared = self._prepared_family()
        self.assertEqual("rolled_back", source_edit._recover_batch(self.source))
        self._assert_targets_old(candidate)
        self.assertFalse(prepared.scratch_path.exists())

        candidate, prepared = self._prepared_family()
        self._replace_prepared_targets(prepared, prepared.write_set)
        self.assertEqual("rolled_back", source_edit._recover_batch(self.source))
        self._assert_targets_old(candidate)
        self.assertFalse(prepared.scratch_path.exists())

    def test_slice_b_committed_partial_cleanup_is_explicitly_repeatable_without_removed_backups(self):
        from unittest.mock import patch

        candidate, prepared = self._prepared_family()
        original_remove = source_edit._remove_owned_file
        removed_one_backup = False

        def interrupt_cleanup(source, lock, relative, expected_hash, expected_mode):
            nonlocal removed_one_backup
            original_remove(source, lock, relative, expected_hash, expected_mode)
            if "/backups/" in relative.replace("\\", "/") and not removed_one_backup:
                removed_one_backup = True
                raise OSError("fixture interruption during COMMITTED cleanup")

        with patch.object(source_edit, "_remove_owned_file", side_effect=interrupt_cleanup):
            with self.assertRaisesRegex(source_edit.BatchBlocked, "COMMITTED"):
                source_edit._commit_batch(prepared)

        self.assertTrue(removed_one_backup)
        self.assertEqual("COMMITTED", json.loads(prepared.record_path.read_text(encoding="utf-8"))["state"])
        self.assertFalse((prepared.scratch_path / prepared.record["files"][0]["backup"]).exists())
        self.assertEqual("committed_cleanup", source_edit._recover_batch(self.source))
        for item in candidate.files:
            self.assertEqual(item.new_bytes, item.path.read_bytes(), item.relative_path)
            self.assertEqual(item.mode, stat.S_IMODE(item.path.stat().st_mode), item.relative_path)
        self.assertEqual("PASS", self.renderer_check())
        self.assertFalse(prepared.scratch_path.exists())

    def test_slice_b_recovery_blocks_third_hash_missing_target_and_external_readset_drift(self):
        candidate, prepared = self._prepared_family()
        changed = candidate.files[0]
        self._replace_prepared_targets(prepared, [changed.relative_path])
        third = candidate.files[1]
        third.path.write_bytes(b"third party state")
        third_state = third.path.read_bytes()
        with self.assertRaises(source_edit.BatchConflict):
            source_edit._recover_batch(self.source)
        self.assertEqual(changed.new_bytes, changed.path.read_bytes(), "no restore before full-set validation")
        self.assertEqual(third_state, third.path.read_bytes())
        self.assertTrue(prepared.record_path.is_file())

        # Rebuild the isolated fixture for a missing target conflict.
        shutil.rmtree(self.source)
        self._reset_source_fixture()
        candidate, prepared = self._prepared_family()
        changed = candidate.files[0]
        self._replace_prepared_targets(prepared, [changed.relative_path])
        missing = candidate.files[1]
        missing.path.unlink()
        with self.assertRaises(source_edit.BatchBlocked):
            source_edit._recover_batch(self.source)
        self.assertEqual(changed.new_bytes, changed.path.read_bytes(), "missing target blocks before restore")
        self.assertFalse(missing.path.exists())
        self.assertTrue(prepared.record_path.is_file())

        # An unrelated canonical input is part of the read-set; do not restore
        # any new target when its recorded content has drifted.
        for relative in ("olympus/policies/orchestration.toml", "docs/HARNESS-CAPABILITIES.md"):
            with self.subTest(relative=relative):
                shutil.rmtree(self.source)
                self._reset_source_fixture()
                candidate, prepared = self._prepared_family()
                changed = candidate.files[0]
                self._replace_prepared_targets(prepared, [changed.relative_path])
                unrelated = self.source / relative
                unrelated.write_bytes(unrelated.read_bytes() + b"\n# external fixture drift\n")
                current_target = changed.path.read_bytes()
                with self.assertRaises(source_edit.BatchConflict):
                    source_edit._recover_batch(self.source)
                self.assertEqual(current_target, changed.path.read_bytes())
                self.assertTrue(prepared.record_path.is_file())
                for entry in prepared.record["files"]:
                    backup = prepared.scratch_path / entry["backup"]
                    self.assertEqual(entry["old_sha256"], hashlib.sha256(backup.read_bytes()).hexdigest())

    def _reset_source_fixture(self):
        shutil.copytree(ROOT / "olympus", self.source / "olympus",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        scripts = self.source / "scripts"
        scripts.mkdir()
        shutil.copy2(ROOT / "scripts/render_harnesses.py", scripts / "render_harnesses.py")
        _model_edit_fixture(self.source)
        self.renderer = load_file("slice_b_fixture_renderer_reset", scripts / "render_harnesses.py")
        outputs = self.renderer.outputs_for(self.source, "opencode")
        outputs[self.source / "docs/HARNESS-CAPABILITIES.md"] = self.renderer.capability_doc(
            self.renderer.checked_sources(self.source)[2],
        )
        for path, content in outputs.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content.encode("utf-8"))

    def test_slice_b_recovery_blocks_mode_and_required_backup_conflicts_before_restore(self):
        candidate, prepared = self._prepared_family()
        changed = candidate.files[0]
        self._replace_prepared_targets(prepared, [changed.relative_path])
        original_mode = stat.S_IMODE(changed.path.stat().st_mode)
        changed_mode = (original_mode & ~stat.S_IWRITE
                        if original_mode & stat.S_IWRITE else original_mode | stat.S_IWRITE)
        os.chmod(changed.path, changed_mode)
        if stat.S_IMODE(changed.path.stat().st_mode) == original_mode:
            self.skipTest("Host filesystem does not expose a mutable fixture target mode")
        changed_mode_observed = stat.S_IMODE(changed.path.stat().st_mode)
        with self.assertRaises(source_edit.BatchConflict):
            source_edit._recover_batch(self.source)
        self.assertEqual(changed_mode_observed, stat.S_IMODE(changed.path.stat().st_mode))
        self.assertTrue(prepared.record_path.is_file())
        os.chmod(changed.path, original_mode)

        shutil.rmtree(self.source)
        self._reset_source_fixture()
        candidate, prepared = self._prepared_family()
        changed = candidate.files[0]
        self._replace_prepared_targets(prepared, [changed.relative_path])
        entry = prepared.record["files"][0]
        backup = prepared.scratch_path / entry["backup"]
        backup.write_bytes(b"corrupt backup")
        current_target = changed.path.read_bytes()
        with self.assertRaises(source_edit.BatchBlocked):
            source_edit._recover_batch(self.source)
        self.assertEqual(current_target, changed.path.read_bytes())
        self.assertEqual(b"corrupt backup", backup.read_bytes())
        self.assertTrue(prepared.record_path.is_file())

        shutil.rmtree(self.source)
        self._reset_source_fixture()
        candidate, prepared = self._prepared_family()
        changed = candidate.files[0]
        self._replace_prepared_targets(prepared, [changed.relative_path])
        backup = prepared.scratch_path / prepared.record["files"][0]["backup"]
        backup.unlink()
        current_target = changed.path.read_bytes()
        with self.assertRaises(source_edit.BatchBlocked):
            source_edit._recover_batch(self.source)
        self.assertEqual(current_target, changed.path.read_bytes())
        self.assertTrue(prepared.record_path.is_file())

        # Any staged candidate that remains must still be byte-for-byte new,
        # even when the current target is already old and no restore is needed.
        shutil.rmtree(self.source)
        self._reset_source_fixture()
        candidate, prepared = self._prepared_family()
        staged = prepared.scratch_path / prepared.record["files"][0]["staged"]
        staged.write_bytes(b"corrupt staged candidate")
        original_targets = {item.relative_path: item.path.read_bytes() for item in candidate.files}
        with self.assertRaises(source_edit.BatchBlocked):
            source_edit._recover_batch(self.source)
        self.assertEqual(original_targets,
                         {item.relative_path: item.path.read_bytes() for item in candidate.files})
        self.assertTrue(prepared.record_path.is_file())

    def test_slice_b_incomplete_or_invalid_record_blocks_without_cleanup_or_target_changes(self):
        candidate, prepared = self._prepared_family()
        scratch = prepared.scratch_path
        record_path = prepared.record_path
        original_targets = {item.relative_path: item.path.read_bytes() for item in candidate.files}
        scratch_names = set(os.listdir(scratch))
        record_path.unlink()
        with self.assertRaises(source_edit.BatchBlocked):
            source_edit._recover_batch(self.source)
        self.assertEqual(original_targets,
                         {item.relative_path: item.path.read_bytes() for item in candidate.files})
        self.assertEqual(scratch_names - {"record.json"}, set(os.listdir(scratch)))

        shutil.rmtree(self.source)
        self._reset_source_fixture()
        candidate, prepared = self._prepared_family()
        record = dict(prepared.record)
        record["schema_version"] = 2
        prepared.record_path.write_bytes(source_edit._record_bytes(record))
        original_targets = {item.relative_path: item.path.read_bytes() for item in candidate.files}
        invalid_record_bytes = prepared.record_path.read_bytes()
        with self.assertRaises(source_edit.BatchBlocked):
            source_edit._recover_batch(self.source)
        self.assertEqual(invalid_record_bytes, prepared.record_path.read_bytes())
        self.assertEqual(original_targets,
                         {item.relative_path: item.path.read_bytes() for item in candidate.files})

        shutil.rmtree(self.source)
        self._reset_source_fixture()
        candidate, prepared = self._prepared_family()
        record = dict(prepared.record)
        record["source_root"] = str(self.source.parent / "other-source")
        prepared.record_path.write_bytes(source_edit._record_bytes(record))
        with self.assertRaisesRegex(source_edit.BatchBlocked, "different canonical source"):
            source_edit._recover_batch(self.source)
        self.assertTrue(prepared.record_path.is_file())

        shutil.rmtree(self.source)
        self._reset_source_fixture()
        candidate, prepared = self._prepared_family()
        record = dict(prepared.record)
        record["files"] = [dict(entry) for entry in prepared.record["files"]]
        record["files"][0]["path"] = "../outside"
        prepared.record_path.write_bytes(source_edit._record_bytes(record))
        with self.assertRaises(source_edit.BatchBlocked):
            source_edit._recover_batch(self.source)
        self.assertTrue(prepared.record_path.is_file())

        shutil.rmtree(self.source)
        self._reset_source_fixture()
        candidate, prepared = self._prepared_family()
        record = dict(prepared.record)
        record["lock_identity"] = dict(prepared.record["lock_identity"])
        record["lock_identity"]["st_ino"] += 1
        prepared.record_path.write_bytes(source_edit._record_bytes(record))
        with self.assertRaisesRegex(source_edit.BatchBlocked, "stable lock identity"):
            source_edit._recover_batch(self.source)
        self.assertTrue(prepared.record_path.is_file())

        shutil.rmtree(self.source)
        self._reset_source_fixture()
        candidate, prepared = self._prepared_family()
        lock_path = self.source / ".olympus-cli-edit.lock"
        lock_path.unlink()  # Fixture simulates a missing control file; recovery must not recreate it.
        record_before = prepared.record_path.read_bytes()
        with self.assertRaises(source_edit.BatchBlocked):
            source_edit._recover_batch(self.source)
        self.assertFalse(lock_path.exists())
        self.assertEqual(record_before, prepared.record_path.read_bytes())
        self.assertTrue(prepared.scratch_path.exists())

    def _t017_seed_sentinels(self):
        """Create non-target sentinels before T017 snapshots, only in fixtures."""
        cache = self.source / "olympus" / "__pycache__" / "t017_fixture.pyc"
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(b"T017 fixture cache sentinel\x00")
        for relative, payload in (
            (".opencode/olympus-install-manifest.sentinel", b"fixture opencode manifest\n"),
            (".codex/olympus-install-manifest.sentinel", b"fixture codex manifest\n"),
        ):
            path = self.source / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)

        self.t017_external_root = self.sandbox / "installed manifest sentinels"
        external_payloads = {
            ".opencode/agents/veyra.md": b"installed sentinel prompt\n",
            ".opencode/olympus-install-manifest.json": b'{"sentinel":"opencode"}\n',
            ".codex/agents/veyra.toml": b'model = "installed-sentinel"\n',
            ".codex/olympus-install-manifest.json": b'{"sentinel":"codex"}\n',
            "cache/__pycache__/installed_fixture.pyc": b"installed cache sentinel\x00",
        }
        for relative, payload in external_payloads.items():
            path = self.t017_external_root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)

    def _t017_external_snapshot(self):
        root = self.t017_external_root
        paths = set(root.rglob("*"))
        inventory = {
            path.relative_to(root).as_posix(): (
                "directory" if path.is_dir() else "file",
                stat.S_IMODE(path.stat().st_mode),
                path.stat().st_size,
                path.stat().st_mtime_ns,
            )
            for path in paths
        }
        return inventory, helpers.snapshot_outputs({path for path in paths if path.is_file()})

    def _t017_reset_fixture(self):
        if self.source.exists():
            shutil.rmtree(self.source)
        self._reset_source_fixture()
        self._t017_seed_sentinels()

    def _run_t017_abrupt_commit(self, prepared, boundary):
        """Exit a real child at boundary 0..N around target os.replace calls."""
        payload = {
            "operation_id": prepared.operation_id,
            "source_root": str(prepared.source_root),
            "scratch_path": str(prepared.scratch_path),
            "record_path": str(prepared.record_path),
            "write_set": list(prepared.write_set),
            "record": prepared.record,
        }
        script = r'''
import json, os, sys
from pathlib import Path
from olympus import source_edit
data = json.loads(sys.argv[1])
prepared = source_edit._PreparedBatch(
    operation_id=data["operation_id"], source_root=Path(data["source_root"]),
    scratch_path=Path(data["scratch_path"]), record_path=Path(data["record_path"]),
    write_set=tuple(data["write_set"]), record=data["record"],
)
targets = {(Path(data["source_root"]) / relative).resolve() for relative in data["write_set"]}
boundary = int(sys.argv[2])
original = os.replace
count = 0
def abrupt_replace(src, dst):
    global count
    if Path(dst).resolve() in targets:
        if boundary == 0 and count == 0:
            os._exit(91)
        result = original(src, dst)
        count += 1
        if count == boundary:
            os._exit(91)
        return result
    return original(src, dst)
source_edit.os.replace = abrupt_replace
source_edit._commit_batch(prepared)
'''
        result = subprocess.run(
            [sys.executable, "-B", "-c", script, json.dumps(payload, ensure_ascii=False), str(boundary)],
            cwd=ROOT,
            env={**os.environ, "PYTHONPATH": str(ROOT), "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"},
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
            timeout=45,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self.assertEqual(91, result.returncode, result.stdout + result.stderr)

    def _run_t017_abrupt_recovery(self, source, restore_count):
        script = r'''
import builtins, os, sys
from pathlib import Path
original_import = builtins.__import__
def stdlib_only(name, *args, **kwargs):
    if name == "tomlkit" or name.startswith("tomlkit."):
        raise AssertionError("recovery attempted to import TOML Kit")
    return original_import(name, *args, **kwargs)
builtins.__import__ = stdlib_only
from olympus import source_edit
original_replace = os.replace
count = 0
def abrupt_restore(src, dst):
    global count
    result = original_replace(src, dst)
    if "rollback-file-" in Path(src).name:
        count += 1
        if count == int(sys.argv[2]):
            os._exit(92)
    return result
source_edit.os.replace = abrupt_restore
source_edit._recover_batch(Path(sys.argv[1]))
'''
        result = subprocess.run(
            [sys.executable, "-B", "-c", script, str(source), str(restore_count)],
            cwd=ROOT,
            env={**os.environ, "PYTHONPATH": str(ROOT), "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"},
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
            timeout=45,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self.assertEqual(92, result.returncode, result.stdout + result.stderr)

    def test_slice_b_t017_failure_before_prepared_retains_fixture_evidence(self):
        from unittest.mock import patch

        self._t017_seed_sentinels()
        candidate = self._family_candidate()
        self.assertEqual(5, len(candidate.files), "T017 must use the current OpenCode write-set")
        before_targets = {
            item.relative_path: (item.old_bytes, item.mode, item.path.stat().st_mtime_ns)
            for item in candidate.files
        }
        before_outside = self._snapshot_outside_targets(candidate)
        before_external = self._t017_external_snapshot()
        record_path = self.source / ".olympus-cli-edit" / "record.json"
        original_replace = os.replace

        def fail_before_prepared(source, destination):
            if Path(destination) == record_path:
                raise OSError("T017 fixture interruption before PREPARED record persistence")
            return original_replace(source, destination)

        with patch.object(source_edit.os, "replace", side_effect=fail_before_prepared):
            with self.assertRaises(source_edit.BatchBlocked):
                source_edit._prepare_batch(candidate)

        self.assertFalse(record_path.exists())
        scratch = self.source / ".olympus-cli-edit"
        self.assertTrue((scratch / ".record.json.tmp").is_file())
        self.assertTrue((scratch / "backups").is_dir())
        self.assertTrue((scratch / "staged").is_dir())
        lock_path = self.source / ".olympus-cli-edit.lock"
        self.assertTrue(lock_path.is_file())
        self.assertEqual(0, lock_path.stat().st_size)
        for item in candidate.files:
            self.assertEqual(
                before_targets[item.relative_path],
                (item.path.read_bytes(), stat.S_IMODE(item.path.stat().st_mode), item.path.stat().st_mtime_ns),
            )
        self.assertEqual(before_outside, self._snapshot_outside_targets(candidate))
        self.assertEqual(before_external, self._t017_external_snapshot())

    def test_slice_b_t017_crash_at_all_current_write_set_boundaries_recovers_old(self):
        expected_targets = 5
        for boundary in range(expected_targets + 1):
            with self.subTest(replacement_boundary=boundary):
                if boundary:
                    self._t017_reset_fixture()
                else:
                    self._t017_seed_sentinels()
                candidate, prepared = self._prepared_family()
                self.assertEqual(expected_targets, len(candidate.files), "current family edit must have five targets")
                self.assertEqual(expected_targets, len(prepared.write_set))
                before_outside = self._snapshot_outside_targets(candidate)
                before_external = self._t017_external_snapshot()

                self._run_t017_abrupt_commit(prepared, boundary)

                persisted = json.loads(prepared.record_path.read_text(encoding="utf-8"))
                self.assertEqual("PREPARED", persisted["state"])
                self.assertEqual(prepared.operation_id, persisted["operation_id"])
                self.assertEqual(boundary, sum(item.path.read_bytes() == item.new_bytes for item in candidate.files))
                for index, (item, entry) in enumerate(zip(candidate.files, prepared.record["files"])):
                    self.assertEqual(item.relative_path, entry["path"])
                    self.assertEqual(item.mode, stat.S_IMODE(item.path.stat().st_mode))
                    backup = prepared.scratch_path / entry["backup"]
                    self.assertEqual(entry["old_sha256"], hashlib.sha256(backup.read_bytes()).hexdigest())
                    staged = prepared.scratch_path / entry["staged"]
                    self.assertEqual(index >= boundary, staged.exists())
                    self.assertEqual(boundary <= index, item.path.read_bytes() == item.old_bytes)
                self.assertEqual(before_outside, self._snapshot_outside_targets(candidate))
                self.assertEqual(before_external, self._t017_external_snapshot())

                self.assertEqual("rolled_back", source_edit._recover_batch(self.source))
                self._assert_targets_old(candidate)
                self.assertEqual(before_outside, self._snapshot_outside_targets(candidate))
                self.assertEqual(before_external, self._t017_external_snapshot())
                self.assertFalse(prepared.scratch_path.exists())
                self.assertEqual("no_changes", source_edit._recover_batch(self.source))
                lock_path = self.source / ".olympus-cli-edit.lock"
                self.assertEqual((prepared.record["lock_identity"]["st_dev"],
                                  prepared.record["lock_identity"]["st_ino"]),
                                 (lock_path.stat().st_dev, lock_path.stat().st_ino))

    def test_slice_b_t017_interrupted_rollback_repeats_without_consuming_backups(self):
        self._t017_seed_sentinels()
        candidate, prepared = self._prepared_family()
        before_outside = self._snapshot_outside_targets(candidate)
        before_external = self._t017_external_snapshot()
        self._run_t017_abrupt_commit(prepared, 3)
        self.assertEqual("PREPARED", json.loads(prepared.record_path.read_text(encoding="utf-8"))["state"])
        self.assertEqual(3, sum(item.path.read_bytes() == item.new_bytes for item in candidate.files))

        self._run_t017_abrupt_recovery(self.source, 2)
        self.assertEqual("PREPARED", json.loads(prepared.record_path.read_text(encoding="utf-8"))["state"])
        self.assertEqual(len(candidate.files) - 1,
                         sum(item.path.read_bytes() == item.old_bytes for item in candidate.files))
        self.assertEqual(1, sum(item.path.read_bytes() == item.new_bytes for item in candidate.files))
        for entry in prepared.record["files"]:
            backup = prepared.scratch_path / entry["backup"]
            self.assertEqual(entry["old_sha256"], hashlib.sha256(backup.read_bytes()).hexdigest())
            self.assertEqual(entry["mode"], stat.S_IMODE(backup.stat().st_mode))

        self.assertEqual("rolled_back", source_edit._recover_batch(self.source))
        self._assert_targets_old(candidate)
        self.assertEqual(before_outside, self._snapshot_outside_targets(candidate))
        self.assertEqual(before_external, self._t017_external_snapshot())
        self.assertFalse(prepared.scratch_path.exists())
        self.assertEqual("no_changes", source_edit._recover_batch(self.source))

    def test_slice_b_t017_committed_cleanup_pending_and_partial_are_repeatable(self):
        from unittest.mock import patch

        self._t017_seed_sentinels()
        candidate, prepared = self._prepared_family()
        before_outside = self._snapshot_outside_targets(candidate)
        before_external = self._t017_external_snapshot()
        original_cleanup = source_edit._cleanup_batch

        def interrupt_before_cleanup(source, lock, record, record_raw, record_metadata, *, final_state):
            if final_state == "new":
                raise OSError("T017 interruption after COMMITTED and before cleanup")
            return original_cleanup(source, lock, record, record_raw, record_metadata,
                                   final_state=final_state)

        with patch.object(source_edit, "_cleanup_batch", side_effect=interrupt_before_cleanup):
            with self.assertRaises(source_edit.BatchBlocked):
                source_edit._commit_batch(prepared)
        self.assertEqual("COMMITTED", json.loads(prepared.record_path.read_text(encoding="utf-8"))["state"])
        self.assertTrue(all((prepared.scratch_path / entry["backup"]).is_file()
                            for entry in prepared.record["files"]))
        self.assertTrue(all(item.path.read_bytes() == item.new_bytes for item in candidate.files))
        self.assertEqual("committed_cleanup", source_edit._recover_batch(self.source))
        self.assertTrue(all(item.path.read_bytes() == item.new_bytes for item in candidate.files))
        self.assertEqual("PASS", self.renderer_check())
        self.assertEqual(before_outside, self._snapshot_outside_targets(candidate))
        self.assertEqual(before_external, self._t017_external_snapshot())
        self.assertFalse(prepared.scratch_path.exists())

        self._t017_reset_fixture()
        candidate, prepared = self._prepared_family()
        before_outside = self._snapshot_outside_targets(candidate)
        before_external = self._t017_external_snapshot()
        original_remove = source_edit._remove_owned_file
        removed_backup = False

        def interrupt_partial_cleanup(source, lock, relative, expected_hash, expected_mode):
            nonlocal removed_backup
            original_remove(source, lock, relative, expected_hash, expected_mode)
            if "/backups/" in relative.replace("\\", "/") and not removed_backup:
                removed_backup = True
                raise OSError("T017 interruption during partial COMMITTED cleanup")

        with patch.object(source_edit, "_remove_owned_file", side_effect=interrupt_partial_cleanup):
            with self.assertRaises(source_edit.BatchBlocked):
                source_edit._commit_batch(prepared)
        record = json.loads(prepared.record_path.read_text(encoding="utf-8"))
        self.assertEqual("COMMITTED", record["state"])
        self.assertTrue(removed_backup)
        self.assertFalse((prepared.scratch_path / record["files"][0]["backup"]).exists())
        self.assertTrue(all(item.path.read_bytes() == item.new_bytes for item in candidate.files))
        self.assertEqual("committed_cleanup", source_edit._recover_batch(self.source))
        self.assertTrue(all(item.path.read_bytes() == item.new_bytes for item in candidate.files))
        self.assertEqual("PASS", self.renderer_check())
        self.assertEqual(before_outside, self._snapshot_outside_targets(candidate))
        self.assertEqual(before_external, self._t017_external_snapshot())
        self.assertFalse(prepared.scratch_path.exists())

    def test_slice_b_t017_conflicts_never_overwrite_external_or_ambiguous_resources(self):
        self._t017_seed_sentinels()
        candidate, prepared = self._prepared_family()
        self._replace_prepared_targets(prepared, [candidate.files[0].relative_path])
        external_target = candidate.files[1]
        external_target.path.write_bytes(b"external third-hash state")
        before_source = self.snapshot()
        before_external = self._t017_external_snapshot()
        with self.assertRaises(source_edit.BatchConflict):
            source_edit._recover_batch(self.source)
        self.assertEqual(before_source, self.snapshot())
        self.assertEqual(before_external, self._t017_external_snapshot())
        self.assertEqual(b"external third-hash state", external_target.path.read_bytes())
        self.assertTrue(prepared.record_path.is_file())

        self._t017_reset_fixture()
        candidate, prepared = self._prepared_family()
        self._replace_prepared_targets(prepared, [candidate.files[0].relative_path])
        unrelated = self.source / "olympus/policies/orchestration.toml"
        unrelated.write_bytes(unrelated.read_bytes() + b"\n# external read-set drift\n")
        before_source = self.snapshot()
        before_external = self._t017_external_snapshot()
        with self.assertRaises(source_edit.BatchConflict):
            source_edit._recover_batch(self.source)
        self.assertEqual(before_source, self.snapshot())
        self.assertEqual(before_external, self._t017_external_snapshot())
        self.assertEqual(candidate.files[0].new_bytes, candidate.files[0].path.read_bytes())
        self.assertTrue(prepared.record_path.is_file())

        self._t017_reset_fixture()
        candidate, prepared = self._prepared_family()
        self._replace_prepared_targets(prepared, [candidate.files[0].relative_path])
        missing_target = candidate.files[1].path
        missing_target.unlink()
        before_source = self.snapshot()
        with self.assertRaises(source_edit.BatchBlocked):
            source_edit._recover_batch(self.source)
        self.assertEqual(before_source, self.snapshot())
        self.assertFalse(missing_target.exists())
        self.assertTrue(prepared.record_path.is_file())

        for damage in ("corrupt", "missing"):
            with self.subTest(backup=damage):
                self._t017_reset_fixture()
                candidate, prepared = self._prepared_family()
                self._replace_prepared_targets(prepared, [candidate.files[0].relative_path])
                backup = prepared.scratch_path / prepared.record["files"][0]["backup"]
                if damage == "corrupt":
                    backup.write_bytes(b"corrupt recovery backup")
                else:
                    backup.unlink()
                before_source = self.snapshot()
                before_external = self._t017_external_snapshot()
                with self.assertRaises(source_edit.BatchBlocked):
                    source_edit._recover_batch(self.source)
                self.assertEqual(before_source, self.snapshot())
                self.assertEqual(before_external, self._t017_external_snapshot())
                self.assertEqual(candidate.files[0].new_bytes, candidate.files[0].path.read_bytes())
                self.assertTrue(prepared.record_path.is_file())

        self._t017_reset_fixture()
        candidate, prepared = self._prepared_family()
        self._replace_prepared_targets(prepared, [candidate.files[0].relative_path])
        mode_target = candidate.files[0].path
        original_mode = stat.S_IMODE(mode_target.stat().st_mode)
        alternate_mode = (original_mode & ~stat.S_IWRITE
                          if original_mode & stat.S_IWRITE else original_mode | stat.S_IWRITE)
        os.chmod(mode_target, alternate_mode)
        changed_mode = stat.S_IMODE(mode_target.stat().st_mode)
        self.assertNotEqual(original_mode, changed_mode, "Windows fixture filesystem must expose mode divergence")
        before_source = self.snapshot()
        before_external = self._t017_external_snapshot()
        with self.assertRaises(source_edit.BatchConflict):
            source_edit._recover_batch(self.source)
        self.assertEqual(before_source, self.snapshot())
        self.assertEqual(before_external, self._t017_external_snapshot())
        self.assertEqual(changed_mode, stat.S_IMODE(mode_target.stat().st_mode))
        self.assertTrue(prepared.record_path.is_file())

    def test_slice_b_t017_incomplete_schema_context_and_path_records_block(self):
        cases = ("truncated", "schema", "context", "path", "lock_identity")
        for case in cases:
            with self.subTest(record_case=case):
                self._t017_reset_fixture()
                candidate, prepared = self._prepared_family()
                if case == "truncated":
                    prepared.record_path.write_bytes(b'{"schema_version":1,"state":"PREPARED"')
                else:
                    record = json.loads(prepared.record_path.read_text(encoding="utf-8"))
                    if case == "schema":
                        record["schema_version"] = 2
                    elif case == "context":
                        record["source_root"] = str(self.sandbox / "another source")
                    elif case == "path":
                        record["files"][0]["path"] = "../outside"
                    else:
                        record["lock_identity"]["st_ino"] += 1
                    prepared.record_path.write_bytes(source_edit._record_bytes(record))
                invalid_record = prepared.record_path.read_bytes()
                before_source = self.snapshot()
                before_external = self._t017_external_snapshot()
                with self.assertRaises(source_edit.BatchBlocked):
                    source_edit._recover_batch(self.source)
                self.assertEqual(before_source, self.snapshot())
                self.assertEqual(before_external, self._t017_external_snapshot())
                self.assertEqual(invalid_record, prepared.record_path.read_bytes())
                self.assertTrue(prepared.scratch_path.exists())
                for item in candidate.files:
                    self.assertEqual(item.old_bytes, item.path.read_bytes(), item.relative_path)

    def test_slice_b_t017_occupied_lock_blocks_before_batch_inspection(self):
        self._t017_seed_sentinels()
        candidate, prepared = self._prepared_family()
        before_targets = {
            item.relative_path: (item.path.read_bytes(), stat.S_IMODE(item.path.stat().st_mode),
                                 item.path.stat().st_mtime_ns)
            for item in candidate.files
        }
        record_before = prepared.record_path.read_bytes()
        before_outside = self._snapshot_outside_targets(candidate)
        before_external = self._t017_external_snapshot()
        marker = self.sandbox / "recovery inspection marker"
        owner_script = r'''
import sys
from pathlib import Path
from olympus import source_edit
lock = source_edit._acquire_lock(Path(sys.argv[1]), create=False)
print("LOCKED", flush=True)
sys.stdin.readline()
source_edit._release_lock(lock)
'''
        owner = subprocess.Popen(
            [sys.executable, "-B", "-c", owner_script, str(self.source)],
            cwd=ROOT,
            env={**os.environ, "PYTHONPATH": str(ROOT), "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"},
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        ready = queue.Queue()
        reader = threading.Thread(target=lambda: ready.put(owner.stdout.readline()), daemon=True)
        reader.start()
        owner_output = ("", "")
        try:
            try:
                line = ready.get(timeout=15)
            except queue.Empty:
                self.fail("T017 lock owner did not acquire the existing lock")
            self.assertEqual("LOCKED\n", line)
            contender_script = r'''
import sys
from pathlib import Path
from olympus import source_edit
marker = Path(sys.argv[2])
original = source_edit._record_context
def observed(*args, **kwargs):
    marker.write_text("inspected", encoding="utf-8")
    return original(*args, **kwargs)
source_edit._record_context = observed
try:
    source_edit._recover_batch(Path(sys.argv[1]))
except source_edit.BatchBlocked as error:
    print("BLOCKED", str(error))
    raise SystemExit(23)
raise SystemExit(0)
'''
            contender = subprocess.run(
                [sys.executable, "-B", "-c", contender_script, str(self.source), str(marker)],
                cwd=ROOT,
                env={**os.environ, "PYTHONPATH": str(ROOT), "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"},
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
                timeout=20,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            self.assertEqual(23, contender.returncode, contender.stdout + contender.stderr)
            self.assertIn("BLOCKED", contender.stdout)
            self.assertFalse(marker.exists(), "Recovery inspected the record while the native lock was occupied")
            self.assertEqual(before_targets, {
                item.relative_path: (item.path.read_bytes(), stat.S_IMODE(item.path.stat().st_mode),
                                     item.path.stat().st_mtime_ns)
                for item in candidate.files
            })
            self.assertEqual(record_before, prepared.record_path.read_bytes())
            self.assertEqual(before_external, self._t017_external_snapshot())
            self.assertTrue(prepared.record_path.is_file())
        finally:
            if owner.poll() is None:
                try:
                    owner.stdin.write("release\n")
                    owner.stdin.flush()
                except (BrokenPipeError, OSError):
                    owner.kill()
            try:
                owner_output = owner.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                owner.kill()
                owner_output = owner.communicate(timeout=10)

        self.assertEqual(0, owner.returncode, owner_output)
        self.assertEqual("rolled_back", source_edit._recover_batch(self.source))
        self._assert_targets_old(candidate)
        self.assertEqual(before_outside, self._snapshot_outside_targets(candidate))
        self.assertEqual(before_external, self._t017_external_snapshot())
        self.assertEqual("no_changes", source_edit._recover_batch(self.source))


class SliceBCLIIntegration(unittest.TestCase):
    """Public T018 dispatch tests; every writer targets a disposable source fixture."""

    def setUp(self):
        temp_root = Path(tempfile.gettempdir())
        preferred_temp = temp_root / "opencode"
        if preferred_temp.is_dir():
            temp_root = preferred_temp
        self.temporary = tempfile.TemporaryDirectory(
            prefix="olympus-cli-t018-space ñ-", dir=temp_root,
        )
        self.addCleanup(self.temporary.cleanup)
        self.sandbox = Path(self.temporary.name)
        self.source = self.sandbox / "source fixture ñ"
        self._make_source_fixture(self.source)
        self.env = os.environ.copy()
        self.env.update({
            "PYTHONPATH": str(ROOT),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONUTF8": "1",
        })

    def _make_source_fixture(self, source):
        shutil.copytree(ROOT / "olympus", source / "olympus",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        scripts = source / "scripts"
        scripts.mkdir()
        shutil.copy2(ROOT / "scripts/render_harnesses.py", scripts / "render_harnesses.py")
        shutil.copy2(ROOT / "install.ps1", source / "install.ps1")
        shutil.copy2(ROOT / ".project-version", source / ".project-version")
        _model_edit_fixture(source)
        self.renderer = load_file("slice_b_t018_fixture_renderer", scripts / "render_harnesses.py")
        outputs = self.renderer.outputs_for(source, "opencode")
        outputs[source / "docs/HARNESS-CAPABILITIES.md"] = self.renderer.capability_doc(
            self.renderer.checked_sources(source)[2],
        )
        for path, content in outputs.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content.encode("utf-8"))
        sentinel = source / ".opencode" / "unmanaged-fixture.sentinel"
        sentinel.parent.mkdir(parents=True, exist_ok=True)
        sentinel.write_bytes(b"unmanaged fixture must remain byte-identical\n")

    def _run(self, *arguments, source=None, timeout=30):
        selected_source = self.source if source is None else source
        command = [sys.executable, "-B", "-m", "olympus", "--source", str(selected_source), *arguments]
        return subprocess.run(
            command, cwd=ROOT, env=self.env, capture_output=True, text=True,
            encoding="utf-8", check=False, timeout=timeout,
        )

    def _run_with_optional_imports_blocked(self, *arguments, block_editor=True,
                                            block_tomlkit=True, timeout=30):
        script = r'''
import builtins, importlib, os, sys
block_editor = os.environ.get("OLYMPUS_TEST_BLOCK_EDITOR") == "1"
block_tomlkit = os.environ.get("OLYMPUS_TEST_BLOCK_TOMLKIT") == "1"
original_import = builtins.__import__
def guarded_import(name, globals=None, locals=None, fromlist=(), level=0):
    if block_tomlkit and (name == "tomlkit" or name.startswith("tomlkit.")):
        raise ModuleNotFoundError("No module named 'tomlkit'")
    if block_editor and (name == "olympus.model_edit"
                         or name == "olympus" and "model_edit" in (fromlist or ())):
        raise AssertionError("Slice A/recovery attempted to import the Slice B model editor")
    return original_import(name, globals, locals, fromlist, level)
builtins.__import__ = guarded_import
original_import_module = importlib.import_module
def guarded_import_module(name, package=None):
    if block_tomlkit and (name == "tomlkit" or name.startswith("tomlkit.")):
        raise ModuleNotFoundError("No module named 'tomlkit'")
    if block_editor and name == "olympus.model_edit":
        raise AssertionError("Slice A/recovery attempted to import the Slice B model editor")
    return original_import_module(name, package)
importlib.import_module = guarded_import_module
from olympus.cli import main
raise SystemExit(main(sys.argv[1:]))
'''
        env = self.env.copy()
        env["OLYMPUS_TEST_BLOCK_EDITOR"] = "1" if block_editor else "0"
        env["OLYMPUS_TEST_BLOCK_TOMLKIT"] = "1" if block_tomlkit else "0"
        return subprocess.run(
            [sys.executable, "-B", "-c", script, "--source", str(self.source), *arguments],
            cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8",
            check=False, timeout=timeout,
        )

    def _call_main(self, *arguments):
        import io
        from contextlib import redirect_stderr, redirect_stdout
        from olympus import cli

        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = cli.main(["--source", str(self.source), *arguments])
        return code, stdout.getvalue(), stderr.getvalue()

    def _model_edit(self):
        from olympus import model_edit
        return model_edit

    def _file_snapshot(self, source=None):
        root = self.source if source is None else source
        snapshot = {}
        for path in root.rglob("*"):
            if path.is_file():
                raw = path.read_bytes()
                metadata = path.stat()
                snapshot[path.relative_to(root).as_posix()] = (
                    hashlib.sha256(raw).hexdigest(), stat.S_IMODE(metadata.st_mode),
                    metadata.st_size, metadata.st_mtime_ns,
                )
        return snapshot

    def _assert_renderer_coherent(self):
        for path, content in self.renderer.outputs_for(self.source, "opencode").items():
            self.assertEqual(content.encode("utf-8"), path.read_bytes(), path.relative_to(self.source))

    def test_slice_b_t018_parser_rejects_invalid_surface_before_artifacts(self):
        before = self._file_snapshot()
        help_result = self._run("--help")
        self.assertEqual(0, help_result.returncode, help_result.stderr)
        # The root map points to command help, where preview and write modes are explicit.
        for command in ("set-family", "set-model", "recover",
                        "olympus <command> --help"):
            self.assertIn(command, help_result.stdout)
        apply_help = self._run("config", "apply", "--help")
        self.assertEqual(0, apply_help.returncode, apply_help.stderr)
        normalized_apply_help = " ".join(apply_help.stdout.split())
        for mode in ("--dry-run", "--execute", "Project scope needs an absolute Git worktree --target"):
            self.assertIn(mode, normalized_apply_help)
        self.assertEqual(before, self._file_snapshot())
        cases = (
            ("models", "set-family", "sol"),
            ("models", "set-family", "sol", "--opencode", "valid-id", "--codex", "valid-codex",
              "--json"),
            ("models", "set-family", "sol", "--opencode", "valid-id",
              "--scope", "project", "--target", str(self.sandbox)),
            ("agents", "set-model", "veyra"),
        )
        for arguments in cases:
            with self.subTest(arguments=arguments):
                result = self._run(*arguments)
                self.assertEqual(2, result.returncode, (result.stdout, result.stderr))
                self.assertNotIn("Traceback", result.stderr)
                self.assertFalse((self.source / ".olympus-cli-edit.lock").exists())
                self.assertFalse((self.source / ".olympus-cli-edit").exists())
                self.assertEqual(before, self._file_snapshot())

        invalid_json = self._run(
            "models", "set-family", "sol", "--opencode", "valid-id", "--json",
        )
        self.assertEqual(2, invalid_json.returncode)
        error_doc = json.loads(invalid_json.stdout)
        self.assertEqual(1, error_doc["schema_version"])
        self.assertEqual("failed", error_doc["result"])
        self.assertIn("requires --dry-run", error_doc["issues"][0]["message"])
        self.assertEqual(before, self._file_snapshot())

    def test_slice_b_t018_preview_human_json_and_retired_role_rejection_are_read_only(self):
        before = self._file_snapshot()
        family = self._run(
            "models", "set-family", "sol", "--opencode", "openai/t018-sol",
            "--dry-run", "--json",
        )
        self.assertEqual(0, family.returncode, family.stderr)
        preview = json.loads(family.stdout)
        self.assertEqual({"schema_version", "operation", "result", "context", "data", "issues"}, set(preview))
        self.assertEqual(1, preview["schema_version"])
        self.assertEqual("models set-family", preview["operation"])
        self.assertEqual("ok", preview["result"])
        self.assertEqual(5, len(preview["data"]["write_set"]))
        self.assertEqual("openai/t018-sol", preview["data"]["request"]["models"]["opencode"])

        human = self._run("agents", "set-model", "veyra", "--effort", "high", "--dry-run")
        self.assertEqual(0, human.returncode, human.stderr)
        self.assertIn("agents set-model: ok", human.stdout)
        self.assertIn("veyra", human.stdout)
        self.assertIn("Files to update (2):", human.stdout)
        self.assertNotIn('"schema_version"', human.stdout)
        self.assertNotIn("sha256", human.stdout)

        kael = self._run("agents", "set-model", "kael", "--family", "luna", "--effort", "max",
                         "--dry-run", "--json")
        self.assertEqual(0, kael.returncode, kael.stderr)
        kael_row = json.loads(kael.stdout)["data"]["roles"][0]
        self.assertEqual({"opencode": "agent"}, kael_row["representation"])
        self.assertNotIn(".codex/agents/kael.toml", json.loads(kael.stdout)["data"]["write_set"])
        aegis = self._run("agents", "set-model", "aegis", "--family", "sol", "--effort", "high",
                          "--dry-run", "--json")
        self.assertEqual(2, aegis.returncode)
        self.assertEqual(before, self._file_snapshot())
        self.assertFalse((self.source / ".olympus-cli-edit.lock").exists())
        self.assertFalse((self.source / ".olympus-cli-edit").exists())

    def test_slice_b_t018_invalid_identifiers_and_drift_do_not_create_write_artifacts(self):
        before = self._file_snapshot()
        invalid = self._run(
            "models", "set-family", "sol", "--opencode", "bad id",
        )
        self.assertEqual(2, invalid.returncode, (invalid.stdout, invalid.stderr))
        self.assertEqual(before, self._file_snapshot())
        self.assertFalse((self.source / ".olympus-cli-edit.lock").exists())
        self.assertFalse((self.source / ".olympus-cli-edit").exists())

        drift = self.source / ".opencode/agents/veyra.md"
        original = drift.read_bytes()
        drift.write_bytes(original + b"# fixture drift\n")
        before_drift_command = self._file_snapshot()
        result = self._run(
            "models", "set-family", "sol", "--opencode", "openai/new-sol",
        )
        self.assertEqual(3, result.returncode, (result.stdout, result.stderr))
        self.assertIn("drift", (result.stdout + result.stderr).lower())
        self.assertEqual(before_drift_command, self._file_snapshot())
        self.assertFalse((self.source / ".olympus-cli-edit.lock").exists())
        self.assertFalse((self.source / ".olympus-cli-edit").exists())

    def test_slice_b_t018_explicit_commit_noop_and_unmanaged_file_preservation(self):
        initial_noop_before = self._file_snapshot()
        initial_noop = self._run(
            "models", "set-family", "sol", "--opencode", "openai/gpt-6.2-sol",
        )
        self.assertEqual(0, initial_noop.returncode, (initial_noop.stdout, initial_noop.stderr))
        self.assertIn("execution: no_changes", initial_noop.stdout)
        self.assertIn("models set-family: no_changes", initial_noop.stdout)
        self.assertNotIn("sha256", initial_noop.stdout)
        self.assertNotIn("write_set:", initial_noop.stdout)
        self.assertEqual(initial_noop_before, self._file_snapshot())
        self.assertFalse((self.source / ".olympus-cli-edit.lock").exists())
        self.assertFalse((self.source / ".olympus-cli-edit").exists())

        preview_result = self._run(
            "models", "set-family", "sol", "--opencode", "openai/applied-sol",
            "--dry-run", "--json",
        )
        self.assertEqual(0, preview_result.returncode, preview_result.stderr)
        preview = json.loads(preview_result.stdout)
        changed = set(preview["data"]["write_set"])
        before = self._file_snapshot()

        applied = self._run(
            "models", "set-family", "sol", "--opencode", "openai/applied-sol",
        )
        self.assertEqual(0, applied.returncode, (applied.stdout, applied.stderr))
        self.assertIn("Execution preview (not yet applied):", applied.stdout)
        self.assertIn("execution: committed", applied.stdout)
        self.assertEqual(5, len(changed))
        self._assert_renderer_coherent()
        self.assertTrue((self.source / ".olympus-cli-edit.lock").is_file())
        self.assertEqual(0, (self.source / ".olympus-cli-edit.lock").stat().st_size)
        self.assertFalse((self.source / ".olympus-cli-edit").exists())
        after = self._file_snapshot()
        for relative, signature in before.items():
            if relative not in changed and relative != ".olympus-cli-edit.lock":
                self.assertEqual(signature, after.get(relative), relative)
        self.assertEqual("unmanaged fixture must remain byte-identical\n",
                         (self.source / ".opencode/unmanaged-fixture.sentinel").read_text(encoding="utf-8"))

        role_preview_result = self._run(
            "agents", "set-model", "veyra", "--family", "sol", "--effort", "high", "--dry-run", "--json",
        )
        self.assertEqual(0, role_preview_result.returncode, role_preview_result.stderr)
        role_write_set = set(json.loads(role_preview_result.stdout)["data"]["write_set"])
        self.assertEqual({"olympus/core/models.toml", ".opencode/agents/veyra.md"},
                         role_write_set)
        role_apply = self._run("agents", "set-model", "veyra", "--family", "sol", "--effort", "high")
        self.assertEqual(0, role_apply.returncode, (role_apply.stdout, role_apply.stderr))
        self.assertIn("execution: committed", role_apply.stdout)
        self._assert_renderer_coherent()

        noop_before = self._file_snapshot()
        noop = self._run(
            "agents", "set-model", "veyra", "--family", "sol", "--effort", "high",
        )
        self.assertEqual(0, noop.returncode, (noop.stdout, noop.stderr))
        self.assertIn("execution: no_changes", noop.stdout)
        self.assertEqual(noop_before, self._file_snapshot())
        self.assertFalse((self.source / ".olympus-cli-edit").exists())

    def test_slice_b_t018_pending_scratch_blocks_without_overwrite_and_recovery_context_is_minimal(self):
        scratch = self.source / ".olympus-cli-edit"
        scratch.mkdir()
        marker = scratch / "unconfirmed.sentinel"
        marker.write_bytes(b"preserve unconfirmed evidence\n")
        before = self._file_snapshot()
        blocked = self._run(
            "agents", "set-model", "veyra", "--effort", "high",
        )
        self.assertEqual(3, blocked.returncode, (blocked.stdout, blocked.stderr))
        self.assertEqual(before, self._file_snapshot())
        self.assertEqual(b"preserve unconfirmed evidence\n", marker.read_bytes())
        self.assertFalse((self.source / ".olympus-cli-edit.lock").exists())

        recovery_only = self.sandbox / "recovery without models"
        recovery_only.mkdir()
        recovery = self._run("config", "recover", source=recovery_only)
        self.assertEqual(3, recovery.returncode, (recovery.stdout, recovery.stderr))
        self.assertIn("Recovery requires the existing stable lock", recovery.stdout + recovery.stderr)
        self.assertNotIn("Invalid source: missing", recovery.stdout + recovery.stderr)
        self.assertFalse((recovery_only / ".olympus-cli-edit.lock").exists())

    def test_slice_b_t018_recovery_command_rolls_back_a_fixture_pending_batch(self):
        from olympus import source_edit

        candidate = self._model_edit()._build_set_family_candidate(
            self.source, "sol", "openai/recovery-sol",
        )
        prepared = source_edit._prepare_batch(candidate)
        self.assertIsNotNone(prepared)
        lock = source_edit._acquire_lock(self.source, create=False)
        try:
            identity = source_edit._lock_identity(lock)
            for entry in prepared.record["files"][:3]:
                source_edit._lock_identity(lock, identity)
                os.replace(prepared.scratch_path / entry["staged"], self.source / entry["path"])
        finally:
            source_edit._release_lock(lock)
        self.assertEqual("PREPARED", json.loads(prepared.record_path.read_text(encoding="utf-8"))["state"])

        recovered = self._run("config", "recover")
        self.assertEqual(0, recovered.returncode, (recovered.stdout, recovered.stderr))
        self.assertIn("config recover: rolled_back", recovered.stdout)
        self.assertFalse(prepared.scratch_path.exists())
        for item in candidate.files:
            self.assertEqual(item.old_bytes, item.path.read_bytes(), item.relative_path)
            self.assertEqual(item.mode, stat.S_IMODE(item.path.stat().st_mode), item.relative_path)
        self._assert_renderer_coherent()
        self.assertEqual("no_changes", source_edit._recover_batch(self.source))

        # Also route an authoritative COMMITTED record with cleanup pending
        # through the public recovery command; the operation is confirmed only
        # after every managed output is already in the new renderer state.
        committed_candidate = self._model_edit()._build_set_family_candidate(
            self.source, "luna", "openai/committed-luna",
        )
        committed_prepared = source_edit._prepare_batch(committed_candidate)
        original_cleanup = source_edit._cleanup_batch

        def interrupt_committed_cleanup(source, lock, record, record_raw, record_metadata, *, final_state):
            if final_state == "new":
                raise OSError("fixture cleanup interruption after COMMITTED")
            return original_cleanup(source, lock, record, record_raw, record_metadata, final_state=final_state)

        from unittest.mock import patch
        with patch.object(source_edit, "_cleanup_batch", side_effect=interrupt_committed_cleanup):
            with self.assertRaises(source_edit.BatchBlocked):
                source_edit._commit_batch(committed_prepared)
        self.assertEqual("COMMITTED", json.loads(committed_prepared.record_path.read_text(encoding="utf-8"))["state"])

        original_remove = source_edit._remove_owned_file
        removed_backup = False

        def interrupt_recovery_cleanup(source, lock, relative, expected_hash, expected_mode):
            nonlocal removed_backup
            original_remove(source, lock, relative, expected_hash, expected_mode)
            if "/backups/" in relative.replace("\\", "/") and not removed_backup:
                removed_backup = True
                raise source_edit.BatchBlocked("fixture interruption during COMMITTED cleanup")

        with patch.object(source_edit, "_remove_owned_file", side_effect=interrupt_recovery_cleanup):
            recovery_code, recovery_stdout, recovery_stderr = self._call_main("config", "recover")
        self.assertTrue(removed_backup)
        self.assertEqual(4, recovery_code, recovery_stdout + recovery_stderr)
        self.assertIn("unconfirmed", recovery_stdout.lower())
        self.assertFalse((committed_prepared.scratch_path
                          / committed_prepared.record["files"][0]["backup"]).exists())
        self.assertTrue(committed_prepared.record_path.is_file())

        committed_recovery = self._run("config", "recover")
        self.assertEqual(0, committed_recovery.returncode, (committed_recovery.stdout, committed_recovery.stderr))
        self.assertIn("config recover: committed_cleanup", committed_recovery.stdout)
        self.assertFalse(committed_prepared.scratch_path.exists())
        self._assert_renderer_coherent()

    def test_slice_b_t018_busy_lock_blocks_public_recovery_and_preserves_batch(self):
        from olympus import source_edit

        candidate = self._model_edit()._build_set_family_candidate(
            self.source, "sol", "openai/contended-sol",
        )
        prepared = source_edit._prepare_batch(candidate)
        self.assertIsNotNone(prepared)
        record_before = prepared.record_path.read_bytes()
        targets_before = {item.relative_path: item.path.read_bytes() for item in candidate.files}
        owner_script = r'''
import sys
from pathlib import Path
from olympus import source_edit
lock = source_edit._acquire_lock(Path(sys.argv[1]), create=False)
print("LOCKED", flush=True)
sys.stdin.readline()
source_edit._release_lock(lock)
'''
        owner = subprocess.Popen(
            [sys.executable, "-B", "-c", owner_script, str(self.source)], cwd=ROOT,
            env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", bufsize=1,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        ready = queue.Queue()
        reader = threading.Thread(target=lambda: ready.put(owner.stdout.readline()), daemon=True)
        reader.start()
        owner_output = ("", "")
        try:
            try:
                self.assertEqual("LOCKED\n", ready.get(timeout=15))
            except queue.Empty:
                self.fail("T018 lock owner did not acquire the fixture's existing lock")
            blocked = self._run("config", "recover")
            self.assertEqual(3, blocked.returncode, (blocked.stdout, blocked.stderr))
            self.assertIn("blocked", blocked.stdout.lower())
            self.assertEqual(record_before, prepared.record_path.read_bytes())
            self.assertEqual(targets_before, {item.relative_path: item.path.read_bytes() for item in candidate.files})
            self.assertTrue(prepared.scratch_path.exists())
        finally:
            if owner.poll() is None:
                try:
                    owner.stdin.write("release\n")
                    owner.stdin.flush()
                except (BrokenPipeError, OSError):
                    owner.kill()
            try:
                owner_output = owner.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                owner.kill()
                owner_output = owner.communicate(timeout=10)
        self.assertEqual(0, owner.returncode, owner_output)
        self.assertEqual("rolled_back", source_edit._recover_batch(self.source))

    def test_slice_b_t018_confirmed_rollback_exit_1_and_unconfirmed_exit_4(self):
        from unittest.mock import patch
        from olympus import source_edit

        for unconfirmed in (False, True):
            with self.subTest(unconfirmed=unconfirmed):
                if unconfirmed:
                    shutil.rmtree(self.source)
                    self._make_source_fixture(self.source)
                candidate = self._model_edit()._build_set_family_candidate(
                    self.source, "sol", "openai/exit-sol",
                )
                fail_target = candidate.files[2].path
                original_replace = os.replace
                failed_initial = False
                failed_rollback = False

                def inject_commit_failure(source, destination):
                    nonlocal failed_initial, failed_rollback
                    source_path, destination_path = Path(source), Path(destination)
                    if destination_path == fail_target and source_path.name.endswith(".new") and not failed_initial:
                        failed_initial = True
                        raise OSError("fixture target replacement fault")
                    if (unconfirmed and "rollback-file-" in source_path.name
                            and not failed_rollback):
                        failed_rollback = True
                        raise OSError("fixture rollback replacement fault")
                    return original_replace(source, destination)

                before_targets = {item.relative_path: item.old_bytes for item in candidate.files}
                with patch.object(source_edit.os, "replace", side_effect=inject_commit_failure):
                    code, stdout, stderr = self._call_main(
                        "models", "set-family", "sol", "--opencode", "openai/exit-sol",
                    )

                self.assertTrue(failed_initial)
                if unconfirmed:
                    self.assertTrue(failed_rollback)
                    self.assertEqual(4, code, stdout)
                    self.assertIn("unconfirmed", stdout.lower())
                    self.assertTrue((self.source / ".olympus-cli-edit").exists())
                    self.assertEqual("rolled_back", source_edit._recover_batch(self.source))
                else:
                    self.assertEqual(1, code, stdout)
                    self.assertIn("rollback was confirmed", stdout + stderr)
                self.assertEqual(before_targets,
                                 {item.relative_path: item.path.read_bytes() for item in candidate.files})
                self.assertFalse((self.source / ".olympus-cli-edit").exists())

    def test_slice_b_t018_slice_a_stays_independent_of_tomlkit_and_model_editor(self):
        script = r'''
import builtins, sys
original_import = builtins.__import__
def stdlib_only(name, *args, **kwargs):
    if name == "tomlkit" or name.startswith("tomlkit.") or name == "olympus.model_edit":
        raise AssertionError("Slice A imported an optional Slice B editor")
    return original_import(name, *args, **kwargs)
builtins.__import__ = stdlib_only
from olympus.cli import main
raise SystemExit(main(sys.argv[1:]))
'''
        result = subprocess.run(
            [sys.executable, "-B", "-c", script, "--source", str(self.source), "models", "list", "--json"],
            cwd=ROOT, env=self.env, capture_output=True, text=True, encoding="utf-8", check=False, timeout=20,
        )
        self.assertEqual(0, result.returncode, (result.stdout, result.stderr))
        self.assertEqual(CURRENT_ROLE_IDS, {
            row["role"] for row in json.loads(result.stdout)["data"]["roles"]
        })
        self.assertEqual("False", subprocess.run(
            [sys.executable, "-B", "-c",
             "import sys; import olympus.cli; print('tomlkit' in sys.modules)"]
            , cwd=ROOT, env=self.env, capture_output=True, text=True, encoding="utf-8", check=False,
        ).stdout.strip())

    def test_slice_b_t019_public_preview_write_sets_match_fixture_mutations(self):
        cases = (
            ("sol", ("models", "set-family", "sol", "--opencode", "openai/t019-sol"), 5),
            ("luna", ("models", "set-family", "luna", "--opencode", "openai/t019-luna"), 4),
            ("specialist", ("agents", "set-model", "veyra", "--family", "sol", "--effort", "high"), 2),
            ("kael", ("agents", "set-model", "kael", "--family", "luna", "--effort", "max"), 3),
            ("no-op", ("models", "set-family", "sol", "--opencode", "openai/gpt-6.2-sol"), 0),
        )
        for label, command, expected_count in cases:
            with self.subTest(case=label):
                source = self.sandbox / f"write set {label} ñ"
                self._make_source_fixture(source)
                models_path = source / "olympus/core/models.toml"
                original_models = models_path.read_bytes()
                newline = b"\r\n" if b"\r\n" in original_models else b"\n"
                comment = "# T019 unrelated TOML trivia ñ".encode("utf-8") + newline
                models_path.write_bytes(comment + original_models)

                before_preview = self._file_snapshot(source)
                preview_result = self._run(*command, "--dry-run", "--json", source=source)
                self.assertEqual(0, preview_result.returncode, preview_result.stdout + preview_result.stderr)
                preview = json.loads(preview_result.stdout)
                write_set = set(preview["data"]["write_set"])
                self.assertIn(len(write_set), expected_count if isinstance(expected_count, set)
                              else {expected_count})
                self.assertEqual(before_preview, self._file_snapshot(source))
                self.assertFalse((source / ".olympus-cli-edit.lock").exists())
                self.assertFalse((source / ".olympus-cli-edit").exists())

                applied = self._run(*command, source=source)
                self.assertEqual(0, applied.returncode, applied.stdout + applied.stderr)
                after_apply = self._file_snapshot(source)
                actual_changed = {
                    relative for relative, signature in after_apply.items()
                    if relative != ".olympus-cli-edit.lock" and before_preview.get(relative) != signature
                }
                actual_changed.update(
                    relative for relative in before_preview
                    if relative not in after_apply and relative != ".olympus-cli-edit.lock"
                )
                self.assertEqual(write_set, actual_changed)
                self.assertEqual(len(write_set), len(actual_changed))
                self.assertTrue(models_path.read_bytes().startswith(comment))
                if write_set:
                    self.assertIn("execution: committed", applied.stdout)
                    self.assertTrue((source / ".olympus-cli-edit.lock").is_file())
                    self.assertEqual(0, (source / ".olympus-cli-edit.lock").stat().st_size)
                else:
                    self.assertIn("execution: no_changes", applied.stdout)
                    self.assertFalse((source / ".olympus-cli-edit.lock").exists())
                self.assertFalse((source / ".olympus-cli-edit").exists())
                for path, content in self.renderer.outputs_for(source, "opencode").items():
                    self.assertEqual(content.encode("utf-8"), path.read_bytes(), path.relative_to(source))

    def test_slice_b_t019_slice_a_entrypoints_are_read_only_without_editor(self):
        target = self.sandbox / "status target ñ"
        (target / ".git").mkdir(parents=True)
        (target / ".git" / "HEAD").write_text("ref: refs/heads/fixture\n", encoding="utf-8")
        target_sentinel = target / "unmanaged.sentinel"
        target_sentinel.write_bytes(b"status must remain read-only\n")

        def snapshot_tree(root):
            snapshot = {}
            for path in root.rglob("*"):
                if path.is_file():
                    raw = path.read_bytes()
                    metadata = path.stat()
                    snapshot[path.relative_to(root).as_posix()] = (
                        hashlib.sha256(raw).hexdigest(), stat.S_IMODE(metadata.st_mode),
                        metadata.st_size, metadata.st_mtime_ns,
                    )
            return snapshot

        target_before = snapshot_tree(target)
        source_before = self._file_snapshot()
        commands = (
            (("--help",), lambda result: self.assertRegex(result.stdout, r"(?m)^  config +.*\brecover\b")),
            (("help", "config", "recover"), lambda result: self.assertIn("olympus config recover", result.stdout)),
            (("--version",), lambda result: self.assertIn("olympus ", result.stdout)),
            (("models", "list", "--json"), lambda result: self.assertEqual(
                CURRENT_ROLE_IDS,
                {row["role"] for row in json.loads(result.stdout)["data"]["roles"]})),
            (("config", "check", "--json"), lambda result: self.assertTrue(
                json.loads(result.stdout)["data"]["coherent"])),
            (("status", "--scope", "project", "--target", str(target), "--json"),
             lambda result: self.assertEqual("absent", json.loads(result.stdout)["result"])),
        )
        for arguments, validate in commands:
            with self.subTest(arguments=arguments):
                result = self._run_with_optional_imports_blocked(*arguments)
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)
                validate(result)
                self.assertEqual(source_before, self._file_snapshot())
                self.assertEqual(target_before, snapshot_tree(target))
                self.assertFalse((self.source / ".olympus-cli-edit.lock").exists())
                self.assertFalse((self.source / ".olympus-cli-edit").exists())

    def test_slice_b_t019_missing_editor_blocks_edits_and_recovery_is_stdlib_only(self):
        before_missing_dependency = self._file_snapshot()
        for arguments in (
            ("models", "set-family", "sol", "--opencode", "openai/missing-sol", "--dry-run", "--json"),
            ("models", "set-family", "sol", "--opencode", "openai/missing-sol"),
        ):
            with self.subTest(arguments=arguments):
                result = self._run_with_optional_imports_blocked(
                    *arguments, block_editor=False, block_tomlkit=True,
                )
                self.assertEqual(3, result.returncode, result.stdout + result.stderr)
                self.assertIn("tomlkit==0.13.3", result.stdout + result.stderr)
                self.assertEqual(before_missing_dependency, self._file_snapshot())
                self.assertFalse((self.source / ".olympus-cli-edit.lock").exists())
                self.assertFalse((self.source / ".olympus-cli-edit").exists())

        from olympus import source_edit
        candidate = self._model_edit()._build_set_family_candidate(
            self.source, "sol", "openai/recovery-sol",
        )
        prepared = source_edit._prepare_batch(candidate)
        self.assertIsNotNone(prepared)
        lock = source_edit._acquire_lock(self.source, create=False)
        try:
            identity = source_edit._lock_identity(lock)
            for entry in prepared.record["files"][:3]:
                source_edit._lock_identity(lock, identity)
                os.replace(prepared.scratch_path / entry["staged"], self.source / entry["path"])
        finally:
            source_edit._release_lock(lock)

        recovered = self._run_with_optional_imports_blocked("config", "recover")
        self.assertEqual(0, recovered.returncode, recovered.stdout + recovered.stderr)
        self.assertIn("config recover: rolled_back", recovered.stdout)
        self.assertFalse((prepared.scratch_path).exists())
        self.assertTrue((self.source / ".olympus-cli-edit.lock").is_file())
        self.assertEqual(0, (self.source / ".olympus-cli-edit.lock").stat().st_size)
        self.assertFalse((self.source / ".olympus-cli-edit").exists())
        for item in candidate.files:
            self.assertEqual(item.old_bytes, item.path.read_bytes(), item.relative_path)
            self.assertEqual(item.mode, stat.S_IMODE(item.path.stat().st_mode), item.relative_path)
        self._assert_renderer_coherent()
        self.assertEqual("no_changes", source_edit._recover_batch(self.source))


if __name__ == "__main__":
    unittest.main()
