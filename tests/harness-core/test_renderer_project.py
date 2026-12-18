"""Exercise CLI ownership on disposable Windows and Linux projects, without a client."""

from contextlib import redirect_stdout, redirect_stderr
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
HOST = """trusted_root = true
discovery = true
launch_dir = "."
project_doc_max_bytes = 32768
[models]
gpt-6-luna = ["low", "medium", "high"]
"""


def snapshot(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() if p.is_file() else None
            for p in root.rglob("*")}


class CodexProjectTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="Olympus pruebas ")
        self.addCleanup(directory.cleanup)
        root = Path(directory.name).resolve()
        self.home = root / "mi hogar"
        self.target = self.home / "código de prueba Ω"
        self.target.mkdir(parents=True)
        global_dir = self.home / ".codex"
        global_dir.mkdir()
        (global_dir / "config.toml").write_text('provider = "private-test"')
        (global_dir / "auth.json").write_text("private-test")
        (self.target / "opencode.jsonc").write_text("private-test")
        self.host = root / "observations.toml"
        self.host.write_text(HOST)
        env = patch.dict(os.environ, {k: str(self.home) for k in ("HOME", "USERPROFILE")} |
                         {"CODEX_HOME": str(global_dir)})
        env.start()
        self.addCleanup(env.stop)
        self.initial = snapshot(self.home)

    def invoke(self, action, *, execute=False, source=None, target=None, ok=True, extra=()):
        args = ["--source", str(source or ROOT), "codex", action, "--json",
                "--target", str(target or self.target), *extra]
        if action not in ("uninstall", "profiles", "integrations"):
            args.extend(["--host", str(self.host)])
        if execute:
            args.append("--execute")
        output = StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            code = cli.main(args)
        self.assertEqual(code == 0, ok, output.getvalue())
        self.assertNotIn("private-test", output.getvalue())
        return json.loads(output.getvalue())

    def evidence(self, *sources):
        path = self.home.parent / "evidence.toml"
        text = f'project = {json.dumps(self.target.as_posix(), ensure_ascii=False)}\n'
        text += 'candidate = "revision-1"\ninherited_mcp = []\n'
        if "engram" in sources:
            text += ('[engram]\nreference = "note-12"\nsummary = "reviewed note"\n'
                     'recipients = ["kael"]\n')
        if "evospec" in sources:
            text += ('[evospec]\nfeature = "009"\nrevision = 20\nstatus = "OPEN"\n'
                     'recipients = ["kael", "veyra"]\n')
        path.write_text(text, encoding="utf-8")
        return ("--candidate", "revision-1", "--evidence", str(path))

    def test_optional_evidence_matrix_and_removal(self):
        self.invoke("install", execute=True)
        installed = snapshot(self.home)
        with (patch("subprocess.Popen", side_effect=AssertionError("client launch")),
              patch("socket.socket", side_effect=AssertionError("network"))):
            for sources in ((), ("engram",), ("evospec",), ("engram", "evospec")):
                args = self.evidence(*sources)
                for action in ("doctor", "integrations"):
                    report = self.invoke(action, extra=args)
                    self.assertEqual(report["integration_tools"], [])
                    self.assertEqual(report["live_integrations"], "disabled")
                    self.assertNotIn("reviewed note", json.dumps(report))
                    self.assertNotIn("untrusted_evidence", report)
                    for name, state in report["integrations"].items():
                        self.assertEqual(state, "supplied evidence only" if name in sources else "absent")
                for name in ("engram", "evospec"):
                    read = (*args, "--read", name, "--recipient", "kael")
                    report = self.invoke("integrations", extra=read, ok=name in sources)
                    if name in sources:
                        item = report["untrusted_evidence"]
                        self.assertEqual(item["source"], name)
                        self.assertEqual(set(item["data"]), {"feature", "revision", "status"} if name == "evospec"
                                         else {"reference", "summary"})
                self.assertEqual(snapshot(self.home), installed)
        self.assertEqual(self.invoke("doctor")["integrations"], {"engram": "absent", "evospec": "absent"})
        self.invoke("uninstall", execute=True)
        self.assertEqual(snapshot(self.home), self.initial)
        self.assertTrue(Path(args[-1]).is_file())

    def test_veyra_file_then_status_without_metadata_or_role_suppression(self):
        from olympus.harnesses.codex.qualification import Authority, Host, Request
        host = Host("read-only", "never", frozenset({"scoped_read"}), frozenset(), True, True, True)
        file = Request("veyra", "scoped_read", "opencode.jsonc", "revision-1")
        status = Request("veyra", "supplied", "workflow/status", "revision-1")
        scope = Authority(frozenset({file, status}), frozenset())
        args = self.evidence("engram", "evospec")
        for _ in range(2):
            self.assertEqual(scope.assess(host, file, "ALLOW"), "ALLOW")
            self.assertTrue((self.target / file.target).read_bytes())
            self.assertEqual(scope.assess(host, status, "ALLOW"), "ALLOW")
            report = self.invoke("integrations", extra=(*args, "--read", "evospec", "--recipient", "veyra"))
            self.assertEqual(report["untrusted_evidence"]["data"],
                             dict(feature="009", revision=20, status="OPEN"))
            self.assertNotIn("reviewed note", json.dumps(report))
        self.invoke("integrations", extra=(*args, "--read", "engram", "--recipient", "veyra"), ok=False)
        self.assertEqual(snapshot(self.home), self.initial)

    def test_snapshot_boundary_and_redaction(self):
        args = self.evidence("engram")
        path = Path(args[-1])
        local = self.target / "evidence.toml"
        shutil.copyfile(path, local)
        self.invoke("integrations", extra=(*args[:-1], str(local)), ok=False)
        local.unlink()
        path.write_text('broken = "private-test', encoding="utf-8")
        self.invoke("integrations", extra=args, ok=False)
        path.write_bytes(b"x" * 16385)
        self.invoke("integrations", extra=args, ok=False)
        self.assertEqual(snapshot(self.home), self.initial)

    def test_no_implicit_consent_or_inherited_mcp(self):
        args = self.evidence("engram", "evospec")
        snapshot_file = Path(args[-1])
        clean = snapshot_file.read_text(encoding="utf-8")
        for old, new in (("revision-1", "different"), (self.target.as_posix(), "other"),
                         ("inherited_mcp = []", 'inherited_mcp = ["private-test"]'),
                         ("inherited_mcp = []", ""), ("revision = 20", "revision = true"),
                         ("[engram]", 'evospec_continuity_required = false\n[engram]'),
                         ("[engram]", 'approval = true\n[engram]'),
                         ("[evospec]", 'mem_save = "private-test"\n[evospec]'),
                         ("[evospec]", '[evospec]\ntransition = "accept"')):
            snapshot_file.write_text(clean.replace(old, new), encoding="utf-8")
            report = self.invoke("integrations", extra=args, ok=False)
            self.assertNotIn("untrusted_evidence", report)
        snapshot_file.write_text(clean, encoding="utf-8")
        for action, extra, execute in (("install", args, True), ("integrations", args, True),
                                       ("integrations", args[2:], False),
                                       ("integrations", (*args, "--read", "engram"), False),
                                       ("doctor", (*args, "--read", "engram", "--recipient", "kael"), False)):
            self.invoke(action, extra=extra, execute=execute, ok=False)
        self.assertEqual(snapshot(self.home), self.initial)
        self.assertEqual(snapshot_file.read_text(encoding="utf-8"), clean)

    def revision(self):
        source = self.home.parent / "revisión"
        shutil.copytree(ROOT / "olympus", source / "olympus")
        (source / "scripts").mkdir()
        shutil.copy(ROOT / "scripts/render_harnesses.py", source / "scripts")
        shutil.copy(ROOT / "install.ps1", source)
        for name in ("primary", "specialist"):
            with (source / f"olympus/harnesses/codex/{name}.md").open("a") as stream:
                stream.write("\nRevised.\n")
        return source

    def test_preview_repeated_install_doctor_profiles_update_rollback_uninstall(self):
        self.assertEqual(len(self.invoke("install")["changes"]), 7)
        self.assertEqual(snapshot(self.home), self.initial)
        self.invoke("doctor", ok=False)
        self.invoke("install", execute=True)
        original = snapshot(self.home)
        self.assertEqual(self.invoke("install", execute=True)["changes"], [])
        doctor = self.invoke("doctor")
        self.assertIn("unknown", doctor["activation"])
        self.assertIn("unverified", doctor["safeguards"])
        self.assertEqual(len(doctor["owned"]), 6)
        self.assertEqual(self.invoke("profiles")["model"], "gpt-6-luna")
        self.assertEqual(snapshot(self.home), original)
        revision = self.revision()
        self.invoke("install", source=revision, execute=True, ok=False)
        self.invoke("update", source=revision)
        self.assertEqual(snapshot(self.home), original)
        self.invoke("update", source=revision, execute=True)
        self.assertNotEqual(snapshot(self.home), original)
        self.invoke("rollback", source=revision, execute=True, ok=False)
        self.invoke("rollback", execute=True)
        self.assertEqual(snapshot(self.home), original)
        self.invoke("uninstall", execute=True)
        self.invoke("uninstall", execute=True)
        self.assertEqual(snapshot(self.home), self.initial)

    def test_preflight_and_doctor_redaction(self):
        for name in ("AGENTS.md", "AGENTS.override.md", "CODEX.md", ".codex/agents/atlas.toml",
                     ".codex/config.toml", ".codex/agents/personal.toml", project.STATE, project.LOCK):
            with self.subTest(name=name):
                path = self.target / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_text('[mcp_servers.personal]\ncommand = "private-test"')
                original = snapshot(self.home)
                self.invoke("install", execute=True, ok=False)
                self.invoke("doctor", ok=False)
                self.assertEqual(snapshot(self.home), original)
                path.unlink()
        self.host.write_text(HOST.replace("gpt-6-luna", "private-test"))
        self.assertIn("incompatible", self.invoke("doctor", ok=False)["compatibility"])
        self.invoke("install", execute=True, ok=False)

    def test_preserve_edited_agents_and_unrelated_files(self):
        self.invoke("install", execute=True)
        agent = self.target / project.FILES[1]
        old = agent.read_bytes()
        agent.write_text("private-test")
        original = snapshot(self.home)
        for action in ("install", "update", "rollback", "uninstall"):
            self.invoke(action, execute=True, ok=False)
            self.assertEqual(snapshot(self.home), original)
        agent.write_bytes(old)
        personal = agent.with_name("personal.toml")
        personal.write_text("private-test")
        self.invoke("uninstall", execute=True)
        self.assertEqual(personal.read_text(), "private-test")
        self.assertFalse(agent.exists())

    def test_unowned_identical_bytes_and_tampered_manifest_are_not_authority(self):
        self.invoke("install", execute=True)
        manifest = self.target / project.STATE
        record = json.loads(manifest.read_bytes())
        manifest.unlink()
        before = snapshot(self.home)
        self.invoke("install", execute=True, ok=False)
        self.invoke("uninstall", execute=True, ok=False)
        self.assertEqual(snapshot(self.home), before)
        record["files"]["../.codex/config.toml"] = "a" * 64
        manifest.write_text(json.dumps(record))
        before = snapshot(self.home)
        self.invoke("uninstall", execute=True, ok=False)
        self.assertEqual(snapshot(self.home), before)

    def test_preserve_preexisting_directories_and_reject_read_only_execution(self):
        (self.target / ".codex/agents").mkdir(parents=True)
        before = snapshot(self.home)
        self.invoke("install", execute=True)
        for action in ("doctor", "profiles"):
            self.invoke(action, execute=True, ok=False)
        self.invoke("uninstall", execute=True)
        self.assertEqual(snapshot(self.home), before)

    def test_rollback_after_partial_publication(self):
        original = project._replace
        for action in ("install", "update", "uninstall"):
            if action == "update":
                self.invoke("install", execute=True)
            source = self.revision() if action == "update" else ROOT
            before = snapshot(self.home)
            calls = []

            def fail_once(path, *args):
                calls.append(path)
                if len(calls) == 4:
                    raise OSError("private-test")
                original(path, *args)

            with patch.object(project, "_replace", fail_once):
                failure = self.invoke(action, source=source, execute=True, ok=False)
            self.assertIn("reversed", failure["error"])
            self.assertEqual(len(calls), 7)
            self.assertEqual(snapshot(self.home), before)

    def test_reject_global_ambiguous_and_linked_targets(self):
        for target in (self.home, self.home / ".codex", ROOT, "relative", self.target / ".."):
            self.invoke("install", target=target, execute=True, ok=False)
        for extra in (("--target", str(self.home)), ("--scope", "global"), ("--harness", "all")):
            self.invoke("install", extra=extra, execute=True, ok=False)
        self.assertEqual(snapshot(self.home), self.initial)
        artifact = self.target / "AGENTS.md"
        os.link(self.home / ".codex/config.toml", artifact)
        self.invoke("install", execute=True, ok=False)
        artifact.unlink()
        try:
            (self.target / ".codex").symlink_to(self.home / ".codex", target_is_directory=True)
        except OSError:
            self.skipTest("directory symlinks unavailable")
        self.invoke("install", execute=True, ok=False)
        self.assertEqual((self.home / ".codex/config.toml").read_text(), 'provider = "private-test"')
