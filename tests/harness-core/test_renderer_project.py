"""Exercise native global file ownership without starting a client or a provider."""

from contextlib import chdir, redirect_stdout, redirect_stderr
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from olympus import cli
from olympus.harnesses.codex import project


ROOT = Path(__file__).resolve().parents[2]


def snapshot(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() if p.is_file() else None
            for p in root.rglob("*")}


class CodexProjectTests(unittest.TestCase):
    """Native Codex discovery, ownership and atomic updates in the Windows FAST job."""

    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory(prefix="global Olympus ñ "))
        self.area = Path(folder).resolve()
        self.home = self.area / "global"
        self.home.mkdir()
        self.enterContext(patch.dict(os.environ, {"CODEX_HOME": str(self.home)}))
        self.renderer = cli.load_renderer(ROOT)
        self.config = self.home / "config.toml"
        self.config.write_bytes(b'model = "personal"\n[agents]\nmax_threads = 16\n')
        self.guide = self.home / "AGENTS.md"
        self.advisor = self.home / "agents/codex-kovan.toml"
        self.guide.write_bytes("Usuario Ω\r\n".encode())
        self.auth = self.home / "auth.json"
        self.auth.write_bytes(b"private-test")
        self.personal = self.home / "agents/scout.toml"
        self.personal.parent.mkdir()
        self.personal.write_bytes(b'name="scout"\n')
        self.initial = snapshot(self.home)

    def invoke(self, action, *options, ok=True, source=ROOT):
        buf = StringIO()
        with redirect_stdout(buf), redirect_stderr(buf):
            code = cli.main(["--source", str(source), "codex", action, "--global", "--json", *options])
        self.assertEqual(code == 0, ok, buf.getvalue())
        self.assertNotIn("private-test", buf.getvalue())
        return json.loads(buf.getvalue())

    def test_global_roundtrip_and_inherited_session(self):
        self.assertEqual(len(self.invoke("install")["changes"]), 7)
        self.assertEqual(snapshot(self.home), self.initial)
        self.invoke("doctor", ok=False)
        self.invoke("install", "--execute")
        self.assertEqual(self.invoke("install", "--execute")["changes"], [])
        self.assertTrue(self.invoke("doctor")["matches_source"])
        self.assertEqual(self.invoke("profiles")["specialists"], {
            "codex-atlas": "xhigh", "codex-kovan": "medium", "codex-talos": "high",
            "codex-vera": "high", "codex-veyra": "low"})
        profiles = self.invoke("profiles")
        self.assertEqual(profiles["primary"], "inherited")
        self.assertEqual(profiles["delegation_policy"], "native_first")
        self.assertEqual(self.invoke("doctor")["delegation_policy"], "native_first")
        for key, value in self.initial.items():
            if key != "AGENTS.md":
                self.assertEqual(snapshot(self.home)[key], value)
        self.assertEqual(len(list(self.personal.parent.glob("codex-*.toml"))), 5)
        self.assertNotIn(b"private-test", (self.home / project.STATE).read_bytes())
        self.guide.write_bytes(b"prefix\n" + self.guide.read_bytes() + b"tail")
        self.assertTrue(self.invoke("doctor")["matches_source"])
        self.invoke("uninstall", "--execute")
        self.initial["AGENTS.md"] = b"prefix\n" + self.initial["AGENTS.md"] + b"tail"
        self.assertEqual(snapshot(self.home), self.initial)
        self.assertEqual(self.invoke("uninstall", "--execute")["changes"], [])

    def test_only_exact_experiment_can_be_adopted_and_restored(self):
        for name, data in self.renderer.codex_profiles(ROOT).items():
            (self.home / name).write_bytes(data.replace("\n", "\r\n").encode())
        before = snapshot(self.home)
        self.invoke("install", "--execute", ok=False)
        self.assertEqual(before, snapshot(self.home))
        self.assertTrue(self.invoke("install", "--adopt")["adoptable"])
        unmanaged = self.invoke("doctor")
        self.assertTrue(unmanaged["matches_source"])
        self.assertEqual((unmanaged["ownership"], unmanaged["owned"]), ("unmanaged", []))
        self.assertEqual(before, snapshot(self.home))
        self.invoke("install", "--adopt", "--execute")
        self.assertEqual(self.invoke("doctor")["ownership"], "managed")
        original = self.renderer.codex_profiles
        revision = original(ROOT)
        revision["AGENTS.md"] += "Additional safeguards.\n"
        with patch.object(self.renderer, "codex_profiles", return_value=revision), patch.object(
                cli, "load_renderer", return_value=self.renderer):
            self.invoke("update", "--execute")
            self.assertTrue(self.invoke("doctor")["matches_source"])
        self.invoke("uninstall", "--execute")
        self.assertEqual(before, snapshot(self.home))
        self.advisor.write_bytes(self.advisor.read_bytes() + b"# custom\n")
        self.invoke("install", "--adopt", "--execute", ok=False)
        self.assertTrue(self.advisor.read_bytes().endswith(b"# custom\n"))

    def test_shadow_budget_and_unowned_files_block_before_write(self):
        for path, data in ((self.home / "AGENTS.override.md", b"override"),
                           (self.home / project.LOCK, b"pending"),
                           (self.config, b"[features]\nmulti_agent=false"),
                           (self.config, b"[agents.codex-vera]\ndescription='duplicate'"),
                           (self.config, b"project_doc_max_bytes=16"),
                           (self.config, b"private-test !"),
                           (self.guide, project.BEGIN),
                           (self.guide, b"\xff"),
                           (self.personal, b'name="CODEX-ATLAS"'),
                           (self.advisor, b"private-test"),
                           (self.home / project.STATE, b'{"format": "unknown"}')):
            with self.subTest(path=path, data=data):
                path.write_bytes(data)
                before = snapshot(self.home)
                self.invoke("install", "--execute", ok=False)
                self.assertEqual(snapshot(self.home), before)
                path.unlink()
                if path.name in self.initial:
                    path.write_bytes(self.initial[path.name])
                if path == self.personal:
                    path.write_bytes(self.initial["agents/scout.toml"])

    def test_sources_and_restore_previous(self):
        old = self.area / "checkout"
        shutil.copytree(ROOT / "olympus", old / "olympus")
        (old / "scripts").mkdir()
        shutil.copy(ROOT / "scripts/render_harnesses.py", old / "scripts")
        shutil.copy(ROOT / "install.ps1", old)
        with (old / "olympus/harnesses/codex/coordinator.md").open("a") as fd:
            fd.write("\nPrevious guide.\n")
        self.invoke("install", "--execute", source=old)
        first = snapshot(self.home)
        self.invoke("install", "--execute", ok=False)
        self.invoke("update", "--execute")
        self.assertTrue(self.invoke("doctor")["rollback_available"])
        self.invoke("rollback", "--execute", ok=False)
        self.invoke("rollback", "--execute", source=old)
        self.assertEqual(snapshot(self.home), first)
        self.invoke("uninstall", "--execute")
        self.assertEqual(snapshot(self.home), self.initial)

    def test_drift_modified_manifest_and_duplicate_block_are_preserved(self):
        self.invoke("install", "--execute")
        for path in (self.guide, self.advisor, self.home / project.STATE):
            saved = path.read_bytes()
            for corrupt in ([saved.replace(project.BEGIN, project.BEGIN * 2), saved.replace(project.END, b"diff\n" + project.END)]
                            if path == self.guide else [saved + b"private-test"]):
                path.write_bytes(corrupt)
                before = snapshot(self.home)
                for action in ("doctor", "update", "uninstall"):
                    self.invoke(action, *([] if action == "doctor" else ["--execute"]), ok=False)
                    self.assertEqual(before, snapshot(self.home))
            path.write_bytes(saved)
        self.advisor.unlink()
        self.invoke("doctor", ok=False)
        self.invoke("uninstall", "--execute", ok=False)
        self.assertFalse(self.advisor.exists())

    def test_clean_home_partial_failure_and_unrelated_files(self):
        self.personal.unlink()
        self.personal.parent.rmdir()
        self.guide.unlink()
        before = snapshot(self.home)
        replace = project._replace

        def fail_once(path, *args):
            if path.name == "codex-kovan.toml":
                raise OSError("fixture")
            replace(path, *args)

        with patch.object(project, "_replace", fail_once):
            self.invoke("install", "--execute", ok=False)
        self.assertEqual(snapshot(self.home), before)
        self.invoke("install", "--execute")
        self.personal.write_text('name="scout"')
        self.invoke("uninstall", "--execute")
        self.assertEqual(self.personal.read_text(), 'name="scout"')
        self.assertFalse(self.guide.exists())

    def test_redirected_paths_and_unsafe_homes_fail_closed(self):
        for invalid in ("relative", "", str(ROOT), str(self.home / "..")):
            with self.subTest(root=invalid), patch.dict(os.environ, {"CODEX_HOME": invalid}):
                self.invoke("install", "--execute", ok=False)
        other = self.area / "private"
        other.write_bytes(b"private-test")
        os.link(other, self.advisor)
        self.invoke("install", "--execute", ok=False)
        self.assertEqual(other.read_bytes(), b"private-test")
        self.advisor.unlink()
        try:
            self.advisor.symlink_to(other)
        except OSError:
            return
        self.invoke("install", "--execute", ok=False)
        self.assertEqual(other.read_bytes(), b"private-test")

    def test_preflight_cannot_publish_late_configuration_or_identity_collisions(self):
        from argparse import Namespace
        args = Namespace(action="install", target=self.home)
        for path, content in ((self.config, "[features]\nmulti_agent=false"),
                              (self.personal, 'name="codex-kovan"'), (self.guide, "unexpected")):
            original = path.read_bytes()
            prepared = project.plan(args, ROOT, self.renderer, {})
            path.write_text(content)
            before = snapshot(self.home)
            with self.assertRaises(project.Blocked):
                project.commit(self.home, prepared, self.renderer)
            self.assertEqual(snapshot(self.home), before)
            path.write_bytes(original)

    def test_manifest_rejects_unexpected_original_paths(self):
        self.invoke("install", "--execute")
        manifest = self.home / project.STATE
        data = json.loads(manifest.read_bytes())
        data["originals"] = {"../personal": "foreign"}
        manifest.write_text(json.dumps(data))
        before = snapshot(self.home)
        self.invoke("uninstall", "--execute", ok=False)
        self.assertEqual(before, snapshot(self.home))

    def test_context_only_edit_request_is_rejected_before_dispatch(self):
        workspace = self.area / "project"
        workspace.mkdir()
        (workspace / "price.py").write_text("def total(price, count): return price\n", encoding="utf-8")
        before = snapshot(self.area)
        # The bare action with valid global scope must also fail, independently of the options.
        for options in (["--global"], ["--target", ".", "--context", "price.py",
                                      "--task", "Fix total to multiply price by count"]):
            with self.subTest(options=options), chdir(workspace), patch.object(project, "run") as dispatch:
                output = StringIO()
                with redirect_stdout(output), redirect_stderr(output):
                    code = cli.main(["codex", "work", "--json", *options])
                dispatch.assert_not_called()
                self.assertEqual(2, code, output.getvalue())
                report = json.loads(output.getvalue())
                self.assertEqual("arguments", report["operation"])
                self.assertEqual("invalid_arguments", report["issues"][0]["code"])
                self.assertEqual({}, report["data"])
                self.assertEqual(before, snapshot(self.area))

    def test_read_only_actions_produce_no_patch_or_receipt(self):
        self.invoke("install", "--execute")
        before = snapshot(self.area)
        for action in ("doctor", "profiles"):
            with self.subTest(action=action), patch.object(project, "commit") as commit:
                report = self.invoke(action)
                commit.assert_not_called()
                self.assertEqual("read-only", report["mode"])
                self.assertNotIn("patch", report)
                self.assertNotIn("proposal_receipt", report)
                self.assertEqual(before, snapshot(self.area))

    def test_removed_entrypoints_and_invalid_flags_never_dispatch(self):
        for args in (["install"], ["install", "--global", "--default"], ["install", "--kael-skill"],
                     ["install", "--target", "."], ["work"], ["login"], ["integrations"], ["assess"],
                     ["doctor", "--global", "--execute"], ["update", "--global", "--adopt"]):
            with self.subTest(args=args), redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                self.assertNotEqual(cli.main(["codex", *args]), 0)
        self.assertEqual(self.initial, snapshot(self.home))
