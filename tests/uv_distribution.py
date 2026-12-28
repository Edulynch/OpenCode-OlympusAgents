"""Real uv CLI lifecycle with synthetic version fixtures in disposable homes."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
PINNED_BASE_VERSION = "v0.15.5"
PINNED_BASE_COMMIT = "f4a34e89068b5bb1cff5fd370f0bf27ff719f809"
SYNTHETIC_BASELINE_COMMIT = "a" * 40
SYNTHETIC_NEWER_COMMIT = "b" * 40
GENERATED_OUTPUTS = (
    "opencode.jsonc",
    ".opencode/plugins/olympus-activity/activity.ts",
    ".opencode/plugins/olympus-activity/tui.tsx",
    ".opencode/scripts/worktree-setup.ps1",
    ".opencode/scripts/olympus-shell-deadline/index.ts",
    ".opencode/agents/kael.md",
    ".opencode/agents/atlas.md",
    ".opencode/agents/veyra.md",
    ".opencode/agents/kovan.md",
    ".opencode/agents/vera.md",
    ".opencode/agents/talos.md",
)

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from olympus import global_install  # noqa: E402
from olympus.cli import load_renderer  # noqa: E402


def _working_python() -> Path:
    executable = Path(sys.executable)
    try:
        executable = executable.resolve(strict=True)
    except OSError:
        executable = executable.absolute()

    if os.name == "nt" and any(part.casefold() == "windowsapps" for part in executable.parts):
        launcher = shutil.which("py")
        if launcher is None:
            raise RuntimeError(
                "The active Python is a WindowsApps alias and the Python launcher is unavailable."
            )
        result = subprocess.run(
            [launcher, "-c", "import sys; print(sys.executable)"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=30, check=False,
        )
        if result.returncode != 0 or not result.stdout.strip():
            raise RuntimeError(
                f"Could not resolve a working Python through the Windows launcher: "
                f"{result.stdout}\n{result.stderr}"
            )
        executable = Path(result.stdout.strip()).resolve(strict=True)

    if (
        not executable.is_absolute()
        or not executable.is_file()
        or (os.name == "nt" and any(part.casefold() == "windowsapps" for part in executable.parts))
    ):
        raise RuntimeError(
            f"Python for uv must be an absolute, working, non-alias executable: {executable}"
        )
    return executable


def _inside(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def _uv_launcher_is_isolated(executable: Path, tool_bin: Path, tool_dir: Path) -> bool:
    try:
        executable.absolute().relative_to(tool_bin.absolute())
    except ValueError:
        return False
    return _inside(executable, tool_bin) or _inside(executable, tool_dir)


def _tree_snapshot(root: Path) -> dict[str, bytes]:
    if not root.exists():
        return {}
    return {
        item.relative_to(root).as_posix(): item.read_bytes()
        for item in root.rglob("*")
        if item.is_file()
    }


class UvLauncherProvenanceTests(unittest.TestCase):
    def test_launcher_copy_must_be_selected_from_isolated_bin(self) -> None:
        with tempfile.TemporaryDirectory(prefix="olympus-uv-launcher-") as temporary:
            root = Path(temporary)
            tool_bin = root / "uv" / "bin"
            tool_dir = root / "uv" / "tools"
            outside = root / "outside"
            tool_bin.mkdir(parents=True)
            tool_dir.mkdir()
            outside.mkdir()
            copied = tool_bin / "olympus.exe"
            copied.write_bytes(b"isolated copy")
            foreign = outside / "olympus.exe"
            foreign.write_bytes(b"foreign executable")

            self.assertTrue(_uv_launcher_is_isolated(copied, tool_bin, tool_dir))
            self.assertFalse(_uv_launcher_is_isolated(foreign, tool_bin, tool_dir))

    def test_launcher_symlink_must_target_the_isolated_tool_environment(self) -> None:
        with tempfile.TemporaryDirectory(prefix="olympus-uv-launcher-") as temporary:
            root = Path(temporary)
            tool_bin = root / "uv" / "bin"
            tool_dir = root / "uv" / "tools" / "olympus"
            outside = root / "outside"
            tool_bin.mkdir(parents=True)
            tool_dir.mkdir(parents=True)
            outside.mkdir()
            isolated_target = tool_dir / "bin" / "olympus"
            isolated_target.parent.mkdir()
            isolated_target.write_bytes(b"isolated tool")
            foreign_target = outside / "olympus"
            foreign_target.write_bytes(b"foreign tool")
            isolated_link = tool_bin / "olympus"
            foreign_link = tool_bin / "foreign-olympus"
            outside_link = outside / "isolated-olympus"
            try:
                isolated_link.symlink_to(isolated_target)
                foreign_link.symlink_to(foreign_target)
                outside_link.symlink_to(isolated_target)
            except (NotImplementedError, OSError) as error:
                self.skipTest(f"File symlinks are unavailable: {error}")

            self.assertTrue(_uv_launcher_is_isolated(isolated_link, tool_bin, tool_dir))
            self.assertFalse(_uv_launcher_is_isolated(foreign_link, tool_bin, tool_dir))
            self.assertFalse(_uv_launcher_is_isolated(outside_link, tool_bin, tool_dir))


class UvDistributionQualification(unittest.TestCase):
    def setUp(self) -> None:
        uv = shutil.which("uv")
        if uv is None:
            self.fail("uv must be installed by the hosted qualification job.")
        self.uv = str(Path(uv).resolve())
        git = shutil.which("git")
        if git is None:
            self.fail("Git must be available to create and validate the disposable project.")
        self.python = _working_python()

        self.temporary = tempfile.TemporaryDirectory(prefix="olympus-uv-distribution-")
        self.addCleanup(self.temporary.cleanup)
        self.sandbox = Path(self.temporary.name).resolve()
        self.home = self.sandbox / "home"
        self.tool_dir = self.sandbox / "uv" / "tools"
        self.tool_bin = self.sandbox / "uv" / "bin"
        self.uv_cache = self.sandbox / "uv" / "cache"
        self.global_root = self.sandbox / "opencode-global"
        self.preferences = self.sandbox / "olympus-config" / "config.json"
        self.outside = self.sandbox / "outside-checkout"
        self.project = self.sandbox / "managed-project"
        self.git_config = self.sandbox / "gitconfig"
        self.outside.mkdir(parents=True)
        self.home.mkdir()
        self.tool_bin.mkdir(parents=True)
        self.git_config.write_text("", encoding="utf-8")

        path_entries = [
            str(self.tool_bin),
            str(self.python.parent),
            str(Path(git).resolve().parent),
        ]
        if os.name == "nt" and os.environ.get("SYSTEMROOT"):
            path_entries.append(str(Path(os.environ["SYSTEMROOT"]) / "System32"))
        env = {
            "PATH": os.pathsep.join(dict.fromkeys(path_entries)),
            "HOME": str(self.home),
            "USERPROFILE": str(self.home),
            "APPDATA": str(self.home / "AppData" / "Roaming"),
            "LOCALAPPDATA": str(self.home / "AppData" / "Local"),
            "XDG_CONFIG_HOME": str(self.home / ".config"),
            "XDG_DATA_HOME": str(self.home / ".local" / "share"),
            "XDG_STATE_HOME": str(self.home / ".local" / "state"),
            "XDG_CACHE_HOME": str(self.home / ".cache"),
            "TEMP": str(self.sandbox),
            "TMP": str(self.sandbox),
            "TMPDIR": str(self.sandbox),
            "PYTHONUTF8": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONNOUSERSITE": "1",
            "UV_NO_CONFIG": "1",
            "UV_NO_PROGRESS": "1",
            "UV_TOOL_DIR": str(self.tool_dir),
            "UV_TOOL_BIN_DIR": str(self.tool_bin),
            "UV_CACHE_DIR": str(self.uv_cache),
            "UV_PYTHON": str(self.python),
            "OLYMPUS_OPENCODE_CONFIG_DIR": str(self.global_root),
            "OLYMPUS_CONFIG_FILE": str(self.preferences),
            "OLYMPUS_DISABLE_MODELS_FETCH": "1",
            "GIT_CONFIG_GLOBAL": str(self.git_config),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_TERMINAL_PROMPT": "0",
        }
        for name in ("SYSTEMROOT", "WINDIR", "PATHEXT", "COMSPEC"):
            if name in os.environ:
                env[name] = os.environ[name]
        self.env = env
        self.tool_installed = False
        self.cli_executable: Path | None = None

        self.current_version = (ROOT / ".project-version").read_text(encoding="ascii").strip()
        self.assertRegex(
            self.current_version, r"\Av(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\Z",
        )
        self.newer_version = self._next_patch(self.current_version)
        self.baseline_source = self._copy_source("baseline-source", self.current_version)
        self.newer_source = self._copy_source("newer-source", self.newer_version)

        for path in (
            self.home, self.tool_dir, self.tool_bin, self.uv_cache, self.global_root,
            self.preferences, self.outside, self.project,
        ):
            if not _inside(path, self.sandbox):
                self.fail(f"Qualification target escaped its disposable sandbox: {path}")
        if _inside(self.outside, ROOT):
            self.fail("CLI working directory must be outside the source checkout.")

    @staticmethod
    def _next_patch(version: str) -> str:
        major, minor, patch = (int(part) for part in version.removeprefix("v").split("."))
        return f"v{major}.{minor}.{patch + 1}"

    def _copy_source(self, name: str, version: str) -> Path:
        destination = self.sandbox / name
        destination.mkdir()
        package_data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf8"))[
            "tool"]["setuptools"]["package-data"]["olympus.source"]
        for relative in (
            *(item for item in package_data if item.startswith(("studio/", "docs/assets/"))),
            ".project-version", "README.md", "LICENSE", "MANIFEST.in",
            "pyproject.toml", "install.ps1",
            "scripts/bootstrap.ps1", "scripts/global-install.ps1",
            "scripts/retired-preferences.ps1", "scripts/target-writer-lock.ps1", "scripts/model-catalog.ps1",
            "scripts/render_harnesses.py", "scripts/olympus_cli.py",
            "scripts/olympus", "scripts/launch-latest.ps1", "scripts/launch-latest.py",
            *GENERATED_OUTPUTS,
        ):
            source = ROOT / relative
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        shutil.copytree(
            ROOT / "olympus",
            destination / "olympus",
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo", "secrets"),
        )
        # Model a Windows checkout even when this qualification runs on an LF-native host.
        for relative in GENERATED_OUTPUTS:
            path = destination / relative
            content = path.read_bytes().replace(b"\r\n", b"\n")
            path.write_bytes(content.replace(b"\n", b"\r\n"))
        (destination / ".project-version").write_text(version + "\n", encoding="ascii")
        return destination

    def tearDown(self) -> None:
        if self.tool_installed:
            subprocess.run(
                [self.uv, "tool", "uninstall", "olympusagents"],
                cwd=self.outside, env=self.env, capture_output=True, text=True,
                timeout=120, check=False,
            )

    def _run(self, command: list[str], *, cwd: Path | None = None,
             timeout: int = 1200, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            command, cwd=cwd or self.outside, env=self.env if env is None else env,
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=timeout, check=False,
        )

    def _require_success(self, result: subprocess.CompletedProcess[str], label: str) -> None:
        self.assertEqual(
            0, result.returncode,
            f"{label} failed ({result.returncode}):\n{result.stdout}\n{result.stderr}",
        )

    def _tool_version(self) -> str | None:
        result = self._run([self.uv, "tool", "list"])
        self._require_success(result, "uv tool list")
        lines = [
            line.strip() for line in result.stdout.splitlines()
            if line.strip().startswith("olympusagents ")
        ]
        self.assertLessEqual(len(lines), 1, result.stdout)
        if not lines:
            return None
        return lines[0].split(maxsplit=1)[1].removeprefix("v")

    def _cli(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        executable = shutil.which("olympus", path=self.env["PATH"])
        self.assertIsNotNone(executable, "uv did not expose the isolated Olympus tool launcher.")
        self.assertTrue(
            _uv_launcher_is_isolated(Path(executable), self.tool_bin, self.tool_dir),
            f"uv launcher is not isolated: {executable}",
        )
        self.cli_executable = Path(executable)
        return self._run([executable, *arguments], cwd=self.outside)

    def _install_source(self, source: Path, version: str) -> None:
        result = self._run([
            self.uv, "tool", "install", "--python", str(self.python), str(source),
        ])
        self._require_success(result, f"real uv tool install from {source.name}")
        self.tool_installed = True
        self.assertEqual(version.removeprefix("v"), self._tool_version())

    def _initialize_project(self) -> None:
        self.project.mkdir(parents=True, exist_ok=True)
        result = self._run(
            ["git", "-C", str(self.project), "init", "--quiet"],
            cwd=self.outside,
        )
        self._require_success(result, "git init in isolated project")

    def _seed_baseline_project(self) -> Path:
        renderer = load_renderer(self.baseline_source)
        entries = []
        for output, content in renderer.outputs_for(self.baseline_source, "opencode").items():
            relative = output.relative_to(self.baseline_source).as_posix()
            if not (relative.startswith(".opencode/") or relative == "opencode.jsonc"):
                continue
            if relative.startswith(".opencode/commands/"):
                continue
            raw = content.encode("utf-8")
            if relative == ".opencode/agents/kael.md":
                raw = raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            destination = self.project / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw)
            entries.append({
                "path": relative,
                "sha256": hashlib.sha256(raw).hexdigest(),
            })

        user_file = self.project / ".opencode" / "user-owned-note.md"
        user_file.write_bytes(b"preserve project-local data\n")
        manifest = {
            "schema_version": 1,
            "scope": "project",
            "installed_version": self.current_version,
            "installed_from_commit": SYNTHETIC_BASELINE_COMMIT,
            "installed_harnesses": ["opencode"],
            "managed_files": sorted(entries, key=lambda item: item["path"]),
        }
        manifest_path = self.project / ".opencode" / "orchestrator-install.json"
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False) + "\n", encoding="utf-8",
        )
        return user_file

    def _codex(self, action: str, *, execute: bool = False, previous: bool = False) -> dict:
        # Use the installed entry point outside both source trees. No provider or client.
        args = ["--source", str(self.baseline_source)] if previous else []
        root = self.sandbox / "Codex staging"
        args.extend(["codex", action, "--target", str(root), "--json"])
        if action not in ("uninstall", "profiles"):
            args.extend(["--host", str(self.sandbox / "host.toml")])
        if execute:
            args.append("--execute")
        result = self._cli(*args)
        self._require_success(result, f"packaged Codex {action}")
        report = json.loads(result.stdout)
        self.assertEqual("blocked", report["pilot"])
        self.assertEqual([], report["settings_changed"])
        return report

    def _install_codex_fixture(self) -> dict[str, bytes]:
        root = self.sandbox / "Codex staging"
        root.mkdir()
        (root / "opencode.jsonc").write_bytes(b"{}\n")
        # Exercise all native entrypoints without the classic host fixture.
        codex_home = self.home / ".codex"
        codex_home.mkdir(exist_ok=True)
        baseline = _tree_snapshot(codex_home)
        for entry, scope in (("--kael-skill", ["--target", str(root)]),
                             ("--default", ["--target", str(root)]), ("--default", ["--global"])):
            for action, flags in (("install", [entry, "--execute"]), ("doctor", []),
                                  ("uninstall", ["--execute"])):
                result = self._cli("codex", action, *scope, "--json", *flags)
                self._require_success(result, f"packaged {entry} {scope[0]} {action}")
                if action == "doctor":
                    report = json.loads(result.stdout)
                    self.assertTrue(report["matches_source"])
                    self.assertEqual(report["evospec_direct"]["handoff"], "unavailable")
            self.assertEqual(baseline, _tree_snapshot(codex_home))
        self.assertEqual({"opencode.jsonc": b"{}\n"}, _tree_snapshot(root))
        (self.sandbox / "host.toml").write_text(
            'trusted_root=true\ndiscovery=true\nlaunch_dir="."\nproject_doc_max_bytes=32768\n'
            '[models]\ngpt-6-luna=["low","medium","high"]\n', encoding="utf8",
        )
        initial = _tree_snapshot(root)
        preview = self._cli("codex", "work", "--target", str(root), "--context", "opencode.jsonc",
                            "--task", "Inspect the configuration", "--json")
        self._require_success(preview, "packaged Codex work preview")
        scope = json.loads(preview.stdout)
        self.assertEqual("preview", scope["mode"])
        self.assertEqual("context", scope["files"][0]["access"])
        self.assertEqual(7, len(self._codex("install")["changes"]))
        self.assertEqual(initial, _tree_snapshot(root))
        self._codex("install", execute=True)
        doctor = self._codex("doctor")
        self.assertEqual(6, len(doctor["owned"]))
        self.assertTrue(doctor["matches_source"])
        self.assertEqual("disabled", doctor["live_integrations"])
        self.assertEqual("gpt-6-luna", self._codex("profiles")["model"])
        files = _tree_snapshot(root)
        self.assertEqual(set(files), {
            "opencode.jsonc", "AGENTS.md", ".olympus-codex.json",
            *(f".codex/agents/{role}.toml" for role in ("atlas", "veyra", "talos", "kovan", "vera")),
        })
        return files

    def _migrate_codex_fixture(self, baseline: dict[str, bytes]) -> None:
        root = self.sandbox / "Codex staging"
        self.assertEqual(baseline, _tree_snapshot(root))
        self.assertEqual(7, len(self._codex("update")["changes"]))
        self.assertEqual(baseline, _tree_snapshot(root))
        self._codex("update", execute=True)
        self.assertTrue(self._codex("doctor")["rollback_available"])
        self.assertNotEqual(baseline, _tree_snapshot(root))
        self._codex("rollback", execute=True, previous=True)
        self.assertEqual(baseline, _tree_snapshot(root))
        self._codex("uninstall", execute=True)
        self.assertEqual({"opencode.jsonc": b"{}\n"}, _tree_snapshot(root))
        self.assertFalse((root / ".codex").exists())

    def test_self_update_and_rollback_with_real_uv(self):
        # Only the fixture release discovery and remote are substituted. The
        # running launcher, pinned fetch, wheel, uv receipt and native refresh are real.
        bins = [str(Path(self.uv).parent)]
        if os.name == "nt":
            bins.append(str(Path(shutil.which("pwsh")).parent))
        self.env["PATH"] += os.pathsep + os.pathsep.join(bins)
        for key in ("UV_OFFLINE", "UV_NO_INDEX", "UV_FIND_LINKS"):
            if key in os.environ:
                self.env[key] = os.environ[key]
        for args in (["init"], ["add", "-f", "."], ["commit", "-m", "candidate"],
                     ["tag", "-a", self.newer_version, "-m", "fixture"]):
            self._require_success(self._run(["git", "-c", "user.name=Test", "-c",
                "user.email=test@example.invalid", *args], cwd=self.newer_source), "local release")
        with (self.baseline_source / "olympus/cli.py").open("a", encoding="utf8") as stream:
            stream.write(f"\nlatest_published_version = lambda: {self.newer_version!r}\n")
        with (self.baseline_source / "olympus/updater.py").open("a", encoding="utf8") as stream:
            stream.write(f"\n_REPO = {self.newer_source.as_uri()!r}\n"
                         "_real_run = _run\n"
                         "def _run(*args, **kwargs):\n"
                         "    if args[-2:] == ('install', '--execute') and os.getenv('TEST_FAIL_REFRESH'):\n"
                         "        raise UpdateError('simulated refresh failure')\n"
                         "    return _real_run(*args, **kwargs)\n")
        self._install_source(self.baseline_source, self.current_version)
        self._require_success(self._cli("install", "--execute"), "baseline")
        self._require_success(self._cli("profiles", "pro", "--execute"), "preferences")
        personal = self.preferences.with_name("profiles.json")
        prefs = self.preferences.read_bytes()
        personal.write_text(json.dumps({"schema_version": 1, "profiles": {
            "My team": json.loads(prefs)["overrides"]}}), encoding="utf8")
        saved = personal.read_bytes()
        note = self.global_root / "user-note.txt"
        note.write_bytes(b"preserved")
        if os.name == "nt":
            from olympus import updater

            python = self.tool_dir / "olympusagents" / "Scripts" / "python.exe"
            with subprocess.Popen(
                [python, "-I", "-c", "import sys; sys.stdin.read()", "private-argument"],
                cwd=self.outside, env=self.env, stdin=subprocess.PIPE,
            ) as worker:
                try:
                    busy = self._cli("update", "--execute", "--wait", "1", "--json")
                    self.assertEqual(busy.returncode, 1, busy.stderr)
                    self.assertEqual(json.loads(busy.stdout)["data"]["execution"], "blocked")
                    self.assertIn(f"PID {worker.pid} (python.exe)", busy.stdout)
                    self.assertNotIn("private-argument", busy.stdout + busy.stderr)
                    self.assertIsNone(worker.poll())
                    self.assertFalse(list(self.tool_dir.parent.glob(".olympus-v*")))
                    self.assertEqual((prefs, saved), (self.preferences.read_bytes(), personal.read_bytes()))
                    self.assertEqual(self._tool_version(), self.current_version[1:])
                    # End only this temporary worker, by EOF, once the wait starts.
                    def finish(message):
                        self.assertIn(f"PID {worker.pid}", message)
                        worker.stdin.close()
                        worker.wait(timeout=20)

                    updater._wait_for_users(python.parent.parent, self.cli_executable, 30, finish)
                    self.assertEqual(worker.returncode, 0)
                finally:
                    worker.stdin.close()
                    worker.wait(timeout=20)
        self.env["TEST_FAIL_REFRESH"] = "1"
        failed = self._cli("update", "--execute", "--json")
        self.assertNotEqual(failed.returncode, 0)
        self.assertEqual(json.loads(failed.stdout)["data"]["execution"], "rolled_back", failed.stdout)
        self.assertIn("simulated refresh failure", failed.stdout)
        self.assertEqual(self._tool_version(), self.current_version[1:])
        self._require_success(self._cli("doctor", "--scope", "global"), "rollback")
        del self.env["TEST_FAIL_REFRESH"]
        if os.name == "nt":
            # Hold a real installed Studio handler and the same private profile
            # snapshot as a terminal, without requiring a provider or a browser.
            probe = """
import json
from pathlib import Path
from olympus import cli, studio_web, package_resources
from olympus.harnesses.opencode import native_session as native
with native.pinned_profile(native.profile_environment()) as env, studio_web.Preview(
        cli.source_root(None), {"index.html": b"<html >"}, None) as server:
    handler = object.__new__(studio_web.Handler)
    handler.server = server
    path = Path(env["OPENCODE_CONFIG_DIR"]) / "olympus/orchestrator-install.json"
    before = path.read_bytes()
    assert handler._api_response({"action":"load"})[0] == 200
    print("ready", flush=True)
    input()
    assert before == path.read_bytes()
    assert json.loads(before)["installed_version"] == package_resources.installed_version()
    for action in ("save", "delete", "apply"):
        assert handler._api_response({"action":action})[0] == 409
    assert handler._api_response({"action":"close"})[0] == 200
    print(package_resources.installed_version())
"""
            worker = subprocess.Popen(
                [python, "-I", "-c", probe], cwd=self.outside, env=self.env,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        try:
            if os.name == "nt":
                self.assertEqual(worker.stdout.readline().strip(), "ready")
            updated = self._cli("update", "--execute", "--json")
        finally:
            if os.name == "nt":
                result = worker.communicate("\n", timeout=20)[0]
                self.assertEqual(worker.returncode, 0)
                self.assertEqual(result.strip(), self.current_version)
        self._require_success(updated, "self-update")
        self.assertEqual(json.loads(updated.stdout)["data"]["execution"], "verified")
        self.assertEqual(self._tool_version(), (self.current_version if os.name == "nt" else self.newer_version)[1:])
        self.assertEqual(self._cli("version").stdout.strip(), "olympus " + self.newer_version)
        self._require_success(self._cli("doctor", "--scope", "global"), "updated resources")
        self.assertEqual((prefs, saved, b"preserved"),
                         (self.preferences.read_bytes(), personal.read_bytes(), note.read_bytes()))
        if os.name == "nt":
            self._require_success(self._cli("uninstall", "--execute"), "remove updated resources")
            self._require_success(self._run([self.uv, "tool", "uninstall", "olympusagents"]), "remove runtime")
            self.tool_installed = False
            self.assertFalse((self.tool_dir / "olympusagents").exists())
            self.assertEqual((prefs, saved, b"preserved"),
                             (self.preferences.read_bytes(), personal.read_bytes(), note.read_bytes()))

    def test_real_uv_distribution_and_lifecycle(self) -> None:
        # Exercise the current uv source and a synthetic next-patch upgrade.
        self.assertIn(
            b"\r\n", (self.baseline_source / ".opencode/agents/atlas.md").read_bytes(),
        )
        self._install_source(self.baseline_source, self.current_version)

        package_resources = list(self.tool_dir.rglob("olympus/package_resources.py"))
        self.assertEqual(1, len(package_resources), "uv must install one Olympus package.")
        installed_packages = package_resources[0].parent.parent
        payload_env = {**self.env, "PYTHONPATH": str(installed_packages)}
        payload_check = self._run(
            [
                str(self.python), "-B", "-c",
                "from importlib.resources import files\n"
                "from contextlib import redirect_stdout\n"
                "from io import StringIO\n"
                "from unittest.mock import patch\n"
                "from olympus import cli, package_resources\n"
                "from olympus.package_resources import is_materialized_source, source_root\n"
                "assert package_resources._materialized_root is None\n"
                "with patch.object(package_resources, '_materialize_source_root', side_effect=AssertionError('unnecessary staging')) as stage:\n"
                "    with patch.object(cli, 'latest_published_version', return_value=None) as lookup:\n"
                "        for command in (['help'], ['completion', 'bash']):\n"
                "            with redirect_stdout(StringIO()):\n"
                "                assert cli.main(command) == 0, command\n"
                "        lookup.assert_not_called()\n"
                "        for command in (['version'], ['--version']):\n"
                "            with redirect_stdout(StringIO()) as output:\n"
                "                assert cli.main(command) == 0, command\n"
                "            assert output.getvalue() == 'olympus " + self.current_version + "\\n', output.getvalue()\n"
                "        lookup.assert_not_called()\n"
                "        with redirect_stdout(StringIO()):\n"
                "            assert cli.main(['version', '--json']) == 0\n"
                "            assert cli.main(['update']) == 1\n"
                "        lookup.assert_called_once_with()\n"
                "    stage.assert_not_called()\n"
                "assert package_resources._materialized_root is None\n"
                "bundled_atlas = files('olympus.source').joinpath('.opencode').joinpath('agents').joinpath('atlas.md').read_bytes()\n"
                "assert b'\\r\\n' in bundled_atlas, 'fixture must package a CRLF Windows checkout'\n"
                "source = source_root()\n"
                "required = ('.project-version', 'install.ps1', "
                "'scripts/bootstrap.ps1', 'scripts/global-install.ps1', "
                "'scripts/retired-preferences.ps1', 'scripts/target-writer-lock.ps1', 'scripts/model-catalog.ps1', "
                "'scripts/launch-latest.ps1', 'scripts/launch-latest.py')\n"
                "missing = [item for item in required if not (source / item).is_file()]\n"
                "atlas = (source / '.opencode/agents/atlas.md').read_bytes()\n"
                "assert b'\\r\\n' not in atlas and b'\\n' in atlas, 'materialized renderer output must use LF'\n"
                "assert is_materialized_source(source), source\n"
                "from olympus.harnesses.codex.observation import Evidence, replay\n"
                "assert not replay(frozenset({'vera'}), (), Evidence()).complete\n"
                "from olympus.studio_web import CodexSession\n"
                "view = CodexSession(None, None).dispatch(source, dict(action='load', platform='codex'))\n"
                "assert view['model'] == 'gpt-6-luna' and len(view['efforts']) == 5 and not view['installed']\n"
                "assets = files('olympus.source')\n"
                "for asset in ('studio/index.html', 'studio/package-lock.json', 'studio/src/main.tsx', "
                "'studio/src/i18n.ts', 'docs/assets/olympus-cover.png'):\n"
                # Python 3.11 namespace packages accept one path component per joinpath.
                "    resource = assets\n"
                "    for part in asset.split('/'):\n"
                "        resource = resource.joinpath(part)\n"
                "    assert resource.is_file(), asset\n"
                "assert not missing, f'missing installed payload: {missing}'\n"
                "print(source)\n",
            ],
            cwd=self.outside,
            env=payload_env,
        )
        self._require_success(payload_check, "installed launcher payload materialization")

        help_result = self._cli("--help")
        self._require_success(help_result, "installed Olympus help outside checkout")
        self.assertIn("Olympus global CLI", help_result.stdout)

        self._initialize_project()
        global_doctor = self._cli("doctor", "--scope", "global", "--json")
        self._require_success(global_doctor, "installed global doctor outside checkout")
        global_diagnostic = json.loads(global_doctor.stdout)
        self.assertEqual("global", global_diagnostic["context"]["scope"])
        self.assertEqual("absent", global_diagnostic["result"])

        source_check = self._cli("config", "check", "--json")
        self._require_success(source_check, "installed generated-source inventory outside checkout")
        source_diagnostic = json.loads(source_check.stdout)
        self.assertEqual(11, source_diagnostic["data"]["managed_outputs"])
        self.assertTrue(source_diagnostic["data"]["coherent"], source_diagnostic["issues"])

        project_doctor = self._cli(
            "doctor", "--scope", "project", "--target", str(self.project), "--json",
        )
        self._require_success(project_doctor, "installed project doctor outside checkout")
        project_diagnostic = json.loads(project_doctor.stdout)
        self.assertEqual("project", project_diagnostic["context"]["scope"])
        self.assertEqual("absent", project_diagnostic["result"])
        self.assertFalse(_inside(Path(project_diagnostic["context"]["source"]), ROOT))

        conflict = self.global_root / "agents" / "kael.md"
        conflict.parent.mkdir(parents=True)
        conflict.write_bytes(b"unmanaged global conflict\n")
        before_conflict = _tree_snapshot(self.global_root)
        with patch.dict(os.environ, self.env, clear=True), patch(
            "olympus.global_install.Path.cwd", return_value=self.outside,
        ):
            with self.assertRaises(global_install.GlobalInstallError):
                global_install.install(
                    self.baseline_source,
                    version=self.current_version,
                    commit=SYNTHETIC_BASELINE_COMMIT,
                )
        self.assertEqual(before_conflict, _tree_snapshot(self.global_root))
        conflict.unlink()
        conflict.parent.rmdir()

        with patch.dict(os.environ, self.env, clear=True), patch(
            "olympus.global_install.Path.cwd", return_value=self.outside,
        ):
            installed = global_install.install(
                self.baseline_source,
                version=self.current_version,
                commit=SYNTHETIC_BASELINE_COMMIT,
            )
        self.assertEqual(("install", "committed"), (installed.operation, installed.result))
        with patch.dict(os.environ, self.env, clear=True), patch(
            "olympus.global_install.Path.cwd", return_value=self.outside,
        ):
            verified_baseline = global_install.verify(
                self.baseline_source,
                version=self.current_version,
                commit=SYNTHETIC_BASELINE_COMMIT,
            )
        self.assertEqual("verified", verified_baseline.result)

        project_user_file = self._seed_baseline_project()
        project_config = self._cli(
            "kael", "set-model", "openai/gpt-6-luna",
            "--scope", "project", "--target", str(self.project),
        )
        self._require_success(project_config, "project-scoped configuration lifecycle")
        override_path = self.project / ".opencode" / "olympus-config.json"
        override = json.loads(override_path.read_text(encoding="utf-8"))
        self.assertEqual("openai/gpt-6-luna", override["overrides"]["kael"]["model"])
        self.assertEqual(b"preserve project-local data\n", project_user_file.read_bytes())

        # This is the same plain uv source-install operation used by the release
        # installer, with an explicit newer local source and no public-release fetch.
        protected = [self.project, self.global_root, self.preferences.parent, self.home / ".codex"]
        snapshots = [_tree_snapshot(path) for path in protected]
        codex_baseline = self._install_codex_fixture()
        self.assertEqual(snapshots, [_tree_snapshot(path) for path in protected])
        for template in ("primary", "specialist"):
            with (self.newer_source / "olympus/harnesses/codex" / f"{template}.md").open("a", encoding="utf8") as dst:
                dst.write("\nSynthetic adapter update.\n")
        self._install_source(self.newer_source, self.newer_version)
        self._migrate_codex_fixture(codex_baseline)
        self.assertEqual(snapshots, [_tree_snapshot(path) for path in protected])
        version_result = self._cli("--version", "--json")
        self._require_success(version_result, "installed Olympus version outside checkout")
        version_data = json.loads(version_result.stdout)
        self.assertEqual(self.newer_version, version_data["data"]["local_version"])
        self.assertFalse(_inside(Path(version_data["context"]["source"]), ROOT))

        user_note = self.global_root / "user-owned-note.txt"
        user_note.write_bytes(b"preserve global user data\n")
        if sys.platform.startswith("linux"):
            before = _tree_snapshot(self.global_root)
            preview = self._cli("install", "--dry-run", "--json")
            self._require_success(preview, "packaged resource refresh preview")
            self.assertEqual(before, _tree_snapshot(self.global_root))
            updated = self._cli("install", "--json")
            self._require_success(updated, "packaged resource refresh")
            result = json.loads(updated.stdout)
            self.assertEqual(self.newer_version, result["data"]["release_version"])
            self.assertEqual("committed", result["data"]["lifecycle_result"])
            before = _tree_snapshot(self.global_root)
            self._require_success(self._cli("install"), "same-version resource refresh")
            self.assertEqual(before, _tree_snapshot(self.global_root))
            self._require_success(self._cli("doctor", "--scope", "global"), "verify normalized packaged resources")
        else:
            with patch.dict(os.environ, self.env, clear=True), patch(
                "olympus.global_install.Path.cwd", return_value=self.outside,
            ):
                updated = global_install.update(
                    self.newer_source,
                    version=self.newer_version,
                    commit=SYNTHETIC_NEWER_COMMIT,
                )
            self.assertEqual(("update", self.newer_version), (updated.operation, updated.version))
            with patch.dict(os.environ, self.env, clear=True), patch(
                "olympus.global_install.Path.cwd", return_value=self.outside,
            ):
                verified_newer = global_install.verify(
                    self.newer_source,
                    version=self.newer_version,
                    commit=SYNTHETIC_NEWER_COMMIT,
                )
            self.assertEqual("verified", verified_newer.result)

        project_agent = self.project / ".opencode" / "agents" / "kael.md"
        manifest_path = self.project / ".opencode" / "orchestrator-install.json"
        manifest_before_conflict = manifest_path.read_bytes()
        agent_before_conflict = project_agent.read_bytes()
        self.assertIn(b"\r\n", agent_before_conflict)
        kael_entry = next(
            item for item in json.loads(manifest_before_conflict)["managed_files"]
            if item["path"] == ".opencode/agents/kael.md"
        )
        self.assertEqual(hashlib.sha256(agent_before_conflict).hexdigest(), kael_entry["sha256"])
        project_agent.write_bytes(b"local edit must not be overwritten\n")
        drift = self._cli(
            "config", "apply", "--scope", "project", "--target", str(self.project),
            "--harness", "opencode", "--execute",
        )
        self.assertNotEqual(0, drift.returncode, drift.stdout + drift.stderr)
        self.assertIn("managed_file_drift", drift.stdout + drift.stderr)
        self.assertIn(".opencode/agents/kael.md", drift.stdout + drift.stderr)
        self.assertEqual(b"local edit must not be overwritten\n", project_agent.read_bytes())
        self.assertEqual(manifest_before_conflict, manifest_path.read_bytes())
        project_agent.write_bytes(agent_before_conflict)
        self.assertEqual(agent_before_conflict, project_agent.read_bytes())

        apply = self._cli(
            "config", "apply", "--scope", "project", "--target", str(self.project),
            "--harness", "opencode", "--execute",
        )
        self._require_success(apply, "newer-source project migration")
        project_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual("local", project_manifest["installed_version"])
        self.assertEqual("unknown", project_manifest["installed_from_commit"])
        self.assertEqual(b"preserve project-local data\n", project_user_file.read_bytes())
        self.assertEqual("openai/gpt-6-luna", json.loads(
            override_path.read_text(encoding="utf-8"),
        )["overrides"]["kael"]["model"])

        with patch.dict(os.environ, self.env, clear=True), patch(
            "olympus.global_install.Path.cwd", return_value=self.outside,
        ):
            removed_resources = global_install.uninstall(
                self.newer_source,
                version=self.newer_version,
                commit=SYNTHETIC_NEWER_COMMIT,
            )
        self.assertEqual("uninstall", removed_resources.operation)
        self.assertEqual(b"preserve global user data\n", user_note.read_bytes())
        self.assertFalse((self.global_root / "olympus" / "orchestrator-install.json").exists())

        # Tool removal is a separate real uv operation after resource removal.
        removed_tool = self._run([self.uv, "tool", "uninstall", "olympusagents"])
        self._require_success(removed_tool, "separate uv tool removal")
        self.tool_installed = False
        self.assertIsNone(self._tool_version())
        self.assertIsNotNone(self.cli_executable)
        self.assertFalse(self.cli_executable.exists())
        self.assertEqual(b"preserve global user data\n", user_note.read_bytes())


if __name__ == "__main__":
    unittest.main(verbosity=2)
