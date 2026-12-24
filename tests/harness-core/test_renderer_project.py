"""Exercise CLI ownership on disposable Windows and Linux projects, without a client."""

from contextlib import chdir, redirect_stdout, redirect_stderr
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import tempfile
import tomllib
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

    def direct_files(self):
        skill = self.target / ".agents/skills/evospec/SKILL.md"
        skill.parent.mkdir(parents=True, exist_ok=True)
        skill.write_bytes(b"---\nname: evospec\ndescription: Test\n---\nprivate-test\n")
        manifest = self.target / ".evospec/codex-resources.json"
        manifest.parent.mkdir(exist_ok=True)
        info = self.target.lstat()
        paths = (self.target, self.home / "private-test", self.home / "package")
        binding = json.dumps([info.st_dev, info.st_ino, *(os.path.normcase(p) for p in paths)])
        data = dict(schema=2, integration="codex", transport="direct",
                    skill_sha256=sha256(skill.read_bytes()).hexdigest(),
                    binding_sha256=sha256(binding.encode()).hexdigest())
        manifest.write_text(json.dumps(data), encoding="utf-8")
        return skill, manifest

    def local(self, action, *options, ok=True):
        stream = StringIO()
        with chdir(self.target), redirect_stdout(stream), redirect_stderr(stream):
            code = cli.main(["--source", str(ROOT), "codex", action, "--json", *options])
        self.assertEqual(code == 0, ok, stream.getvalue())
        return json.loads(stream.getvalue()) if ok else None

    def test_default_kael_project_and_global_round_trip(self):
        (self.target / ".git").mkdir()
        self.direct_files()
        for flags, root, files in (((), self.target, project.FILES),
                                   (("--global",), self.home / ".codex", project.GLOBAL_FILES)):
            with self.subTest(flags=flags):
                guide = root / "AGENTS.md"
                original = "Personal · Ω\r\nprivate-test".encode()
                guide.write_bytes(original)
                mode = guide.stat().st_mode
                before = snapshot(self.home)
                preview = self.local("install", "--default", *flags)
                self.assertEqual(set(preview["changes"]), {*files, project.STATE})
                self.assertEqual(preview["scope"], "global" if flags else "project")
                self.assertEqual(preview["guide_ownership"], "managed_block")
                self.assertNotIn("private-test", json.dumps(preview))
                self.assertEqual(snapshot(self.home), before)
                self.local("install", "--default", *flags, "--execute")
                self.assertTrue(guide.read_bytes().startswith(original))
                self.assertEqual(guide.stat().st_mode, mode)
                self.assertEqual(guide.read_bytes().count(project.defaults.BEGIN), 1)
                self.check_code_authorship(guide, adaptive=bool(flags))
                self.assertNotIn(b"private-test", (root / project.STATE).read_bytes())
                self.assertFalse((self.target / project.skill.GUIDE).exists())
                doctor = self.local("doctor", *flags)
                self.assertEqual(doctor.get("delegation_policy"), "adaptive" if flags else None)
                self.assertEqual(doctor["entrypoint"], "default_kael")
                self.assertEqual(doctor["primary"], "inherited")
                self.assertEqual(doctor["evospec_direct"]["handoff"], "native_thread")
                self.assertEqual(doctor["pilot"], "blocked")
                for name in files[1:]:
                    agent = tomllib.loads((root / name).read_text(encoding="utf-8"))
                    self.assertEqual(agent["name"], Path(name).stem)
                    self.assertEqual(agent["model"], "gpt-6-luna")
                    self.assertEqual(agent["model_reasoning_effort"], doctor["specialists"][agent["name"]])
                    self.assertFalse(agent["features"]["shell_tool"])
                self.assertEqual(self.local("install", "--default", *flags, "--execute")["changes"], [])
                self.assertEqual(self.local("update", *flags, "--execute")["changes"], [])
                self.local("uninstall", *flags, "--execute")
                self.assertEqual(snapshot(self.home), before)
                guide.unlink()

    def test_default_preserves_outside_edits_and_blocks_owned_drift(self):
        (self.target / ".git").mkdir()
        guide = self.target / "AGENTS.md"
        for original in (None, b"", b"User text\n"):
            with self.subTest(original=original):
                if original is not None:
                    guide.write_bytes(original)
                self.local("install", "--default", "--execute")
                intact = b"Before\n" + guide.read_bytes() + b"After\n"
                guide.write_bytes(intact)
                self.assertTrue(self.local("doctor")["matches_source"])
                for edited in (intact + project.defaults.END, intact.replace(project.defaults.BEGIN, b""),
                               intact.replace(project.defaults.END, b"changed\n" + project.defaults.END)):
                    guide.write_bytes(edited)
                    before = snapshot(self.home)
                    self.local("uninstall", "--execute", ok=False)
                    self.local("update", "--execute", ok=False)
                    self.assertEqual(snapshot(self.home), before)
                guide.write_bytes(intact)
                self.local("uninstall", "--execute")
                self.assertEqual(guide.read_bytes(), b"Before\n" + (original or b"") + b"After\n")
                guide.unlink()

    def test_default_update_rollback_and_interrupted_install(self):
        (self.target / ".git").mkdir()
        source = self.revision()
        with (source / "olympus/harnesses/codex/default.md").open("a") as stream:
            stream.write("\nRevised.\n")
        for flags, root in (((), self.target), (("--global",), self.home / ".codex")):
            guide = root / "AGENTS.md"
            guide.write_bytes(b"")
            before = snapshot(self.home)
            replace = project._replace

            def fail_once(path, *args):
                if path.name == "kovan.toml":
                    raise OSError("partial publication")
                replace(path, *args)

            with patch.object(project, "_replace", fail_once):
                self.local("install", "--default", *flags, "--execute", ok=False)
            self.assertEqual(snapshot(self.home), before)
            self.local("install", "--default", *flags, "--execute")
            installed = snapshot(self.home)
            with patch.object(cli, "source_root", return_value=source):
                self.local("update", *flags, "--execute")
            self.assertNotEqual(snapshot(self.home), installed)
            self.local("rollback", *flags, "--execute")
            self.assertEqual(snapshot(self.home), installed)
            self.local("uninstall", *flags, "--execute")
            self.assertEqual(snapshot(self.home), before)
            guide.unlink()

    def test_global_doctor_is_project_bound_and_rejects_local_role_shadowing(self):
        home = self.home / ".codex"
        self.local("install", "--global", "--default", "--execute")
        skill, _ = self.direct_files()
        installed = snapshot(home)
        self.assertEqual(self.local("doctor", "--global")["evospec_direct"]["handoff"], "native_thread")
        other = self.home / "other"
        other.mkdir()
        with patch.object(self, "target", other):
            self.assertEqual(self.local("doctor", "--global")["evospec_direct"]["handoff"], "unavailable")
        skill.write_bytes(b"stale")
        self.assertEqual(self.local("doctor", "--global")["evospec_direct"]["handoff"], "unavailable")
        agents = self.target / ".codex/agents"
        agents.mkdir(parents=True)
        (agents / "other.toml").write_text('name="KoVaN"')
        self.local("doctor", "--global", ok=False)
        self.assertEqual(snapshot(home), installed)
        self.local("uninstall", "--global", "--execute")
        self.assertEqual(snapshot(home), {"config.toml": b'provider = "private-test"', "auth.json": b"private-test"})

    def test_default_rejects_unsafe_paths_shadowing_budget_and_mode_changes(self):
        (self.target / ".git").mkdir()
        for flags, root in (((), self.target), (("--global",), self.home / ".codex")):
            for name, raw in (("AGENTS.override.md", b"user"), ("AGENTS.md", b"X" * 32768),
                              ("AGENTS.md", b"\xff"), ("AGENTS.md", project.defaults.BEGIN)):
                path = root / name
                path.write_bytes(raw)
                before = snapshot(self.home)
                self.local("install", "--default", *flags, "--execute", ok=False)
                self.assertEqual(snapshot(self.home), before)
                path.unlink()
            os.link(self.home / ".codex/auth.json", root / "AGENTS.md")
            self.local("install", "--default", *flags, "--execute", ok=False)
            (root / "AGENTS.md").unlink()
        self.local("install", "--default", "--execute")
        before = snapshot(self.home)
        self.local("install", "--kael-skill", "--execute", ok=False)
        self.assertEqual(snapshot(self.home), before)

    def test_managed_scopes_cannot_stack_at_the_active_root(self):
        (self.target / ".git").mkdir()
        self.local("install", "--default", "--execute")
        self.local("install", "--default", "--global", "--execute", ok=False)
        # Global setup cannot enumerate the user's other projects.
        other = self.home / "other"
        other.mkdir()
        with patch.object(self, "target", other):
            self.local("install", "--default", "--global", "--execute")
        self.local("doctor", "--global", ok=False)
        self.local("doctor", ok=False)
        self.local("uninstall", "--execute")
        self.local("install", "--default", "--execute", ok=False)
        self.local("install", "--kael-skill", "--execute", ok=False)
        self.assertTrue(self.local("doctor", "--global")["matches_source"])
        self.local("uninstall", "--global", "--execute")

    def test_custom_codex_home_and_uninstall_after_new_override(self):
        custom = self.home / "separate profile"
        custom.mkdir()
        with patch.dict(os.environ, CODEX_HOME=str(custom)):
            self.local("install", "--global", "--default", "--execute")
            self.assertTrue((custom / "agents/kovan.toml").is_file())
            self.assertFalse((self.home / ".codex/agents").exists())
            override = custom / "AGENTS.override.md"
            override.write_bytes(b"user")
            self.local("doctor", "--global", ok=False)
            self.local("uninstall", "--global", "--execute")
            self.assertEqual(snapshot(custom), {override.name: b"user"})

    def test_global_scope_is_explicit_and_separate(self):
        for flags in (("install", "--global"), ("install", "--global", "--kael-skill"),
                      ("install", "--global", "--default", "--target", str(self.target)),
                      ("install", "--global", "--default", "--host", str(self.host)),
                      ("update", "--default"), ("login", "--global"), ("work", "--global")):
            self.local(*flags, ok=False)
        for path in ("relative", "", str(self.home), str(self.home / "absent"), str(ROOT)):
            with patch.dict(os.environ, CODEX_HOME=path):
                self.local("install", "--global", "--default", ok=False)
        self.assertEqual(snapshot(self.home), self.initial)
        codex = self.home / ".codex"
        (codex / "config.toml").write_text("[agents]\nenabled=false")
        self.local("install", "--global", "--default", ok=False)
        (codex / "config.toml").write_text("project_doc_max_bytes=10")
        self.local("install", "--global", "--default", ok=False)
        (codex / "config.toml").write_text("[agents.vera]\ndescription='user'")
        self.local("install", "--global", "--default", ok=False)
        (codex / "config.toml").write_text("")
        (codex / "agents").mkdir()
        (codex / "agents/personal.toml").write_text('name="atlas"')
        self.local("install", "--global", "--default", ok=False)
        self.assertFalse((codex / "AGENTS.md").exists())

    def check_code_authorship(self, guide, *, adaptive=False):
        text = guide.read_text(encoding="utf-8")
        for filename, expected in (("adaptive-global.md", adaptive), ("code-authorship.md", not adaptive)):
            policy = (ROOT / "olympus/harnesses/codex" / filename).read_text(encoding="utf-8").strip()
            self.assertTrue(policy)
            self.assertEqual(text.count(policy), int(expected))

    def test_global_profile_without_kovan_fails_diagnosis_without_repair(self):
        (self.target / ".git").mkdir()
        self.local("install", "--default", "--global", "--execute")
        agent = self.home / ".codex/agents/kovan.toml"
        agent.unlink()
        before = snapshot(self.home)
        self.local("doctor", "--global", ok=False)
        self.assertEqual(snapshot(self.home), before)

    def test_native_skill_without_manual_host(self):
        self.local("install", "--kael-skill", "--execute", ok=False)
        self.assertEqual(snapshot(self.home), self.initial)
        (self.target / ".git").mkdir()
        self.local_project()
        before = snapshot(self.home)
        preview = self.local("install", "--kael-skill")
        self.assertEqual(set(preview["changes"]), {*project.SKILL_FILES, project.STATE})
        self.assertEqual(snapshot(self.home), before)
        self.local("install", "--kael-skill", "--execute")
        self.check_code_authorship(self.target / ".agents/skills/kael/SKILL.md")
        state = self.local("doctor")
        self.assertTrue(state["matches_source"])
        self.assertEqual(state["pilot"], "blocked")
        self.assertEqual(state["evospec_direct"]["handoff"], "unavailable")
        self.assertEqual(self.local("update", "--execute")["changes"], [])
        self.local("uninstall", "--execute")
        self.assertEqual(snapshot(self.home), before)

    def test_native_handoff_checks_files_at_use_time(self):
        skill, manifest = self.direct_files()
        self.local("install", "--kael-skill", "--execute")
        direct = self.local("doctor")["evospec_direct"]
        self.assertEqual(direct["handoff"], "native_thread")
        self.assertEqual(direct["runtime_binding"], "unknown")
        self.assertEqual(direct["kovan_configured_shell"], "disabled")
        self.host.write_text(HOST + "[direct]\nshell_enabled = false\n")
        self.assertEqual(self.invoke("doctor")["evospec_direct"]["handoff"], "unavailable")
        for path in (skill, manifest):
            original = path.read_bytes()
            path.write_bytes(original + b"changed")
            self.assertEqual(self.local("doctor")["evospec_direct"]["handoff"], "unavailable")
            path.write_bytes(original)
        self.local("uninstall", "--execute")
        self.assertTrue(skill.is_file() and manifest.is_file())

    def test_hostless_skill_keeps_local_conflict_and_budget_checks(self):
        (self.target / ".git").mkdir()
        (self.target / ".codex").mkdir()
        config = self.target / ".codex/config.toml"
        for value in ("project_doc_max_bytes = 8", "agents.enabled = false"):
            config.write_text(value)
            before = snapshot(self.home)
            self.local("install", "--kael-skill", "--execute", ok=False)
            self.assertEqual(snapshot(self.home), before)
        config.unlink()
        self.host.write_text(HOST.replace("gpt-6-luna", "missing"))
        self.local("install", "--kael-skill", "--host", str(self.host), "--execute", ok=False)
        self.local("install", "--target", str(self.target), "--execute", ok=False)
        self.assertFalse((self.target / project.STATE).exists())

    def test_direct_file_evidence_is_independent_of_snapshots_and_execution(self):
        self.invoke("install", execute=True)
        evidence = self.evidence("evospec")
        absent = self.invoke("integrations", extra=evidence)
        self.assertEqual(absent["route"], "offline_profile")
        self.assertEqual(absent["routes"]["native_session"], "codex")
        self.assertEqual(absent["routes"]["isolated_proposal"], "olympus codex work")
        self.assertEqual(absent["evospec_direct"]["installation"], "absent")
        self.direct_files()
        initial = snapshot(self.home)
        with (patch("subprocess.Popen", side_effect=AssertionError("client launch")),
              patch("socket.socket", side_effect=AssertionError("network"))):
            for action in ("doctor", "integrations"):
                for supplied in ((), evidence):
                    report = self.invoke(action, extra=supplied)
                    result = report["evospec_direct"]
                    if action == "doctor":
                        self.assertEqual(report["capability"]["readiness"], "READY")
                        self.assertFalse(report["capability"]["dispatch"])
                    self.assertEqual(report["integrations"]["evospec"], result["snapshot"])
                    self.assertEqual(result["snapshot"], "supplied evidence only" if supplied else "absent")
                    self.assertEqual(result["installation"], "files_match")
                    self.assertEqual(result["kovan_configured_shell"], "disabled")
                    for key in ("runtime_binding", "skill_discovery", "effective_shell", "execution"):
                        self.assertEqual(result[key], "unknown")
                    self.assertEqual(report["live_integrations"], "disabled")
                    self.assertEqual(report["integration_tools"], [])
            for executable, expected in (("private-test", "matches_supplied_paths"), ("moved", "stale")):
                observations = (f'[direct]\npython = "{self.home.as_posix()}/{executable}"\n'
                                f'package = "{self.home.as_posix()}/package"\n'
                                'skill_discovered = true\nshell_enabled = false\nexecuted = false\n')
                self.host.write_text(HOST + observations, encoding="utf-8")
                result = self.invoke("doctor")["evospec_direct"]
                self.assertEqual(result["runtime_binding"], expected)
                self.assertEqual(result["skill_discovery"], "reported_yes")
                self.assertEqual(result["effective_shell"], "reported_no")
                self.assertEqual(result["execution"], "reported_no")
        self.assertEqual(snapshot(self.home), initial)

    def test_direct_drift_and_ambiguous_inputs_never_grant_access(self):
        skill, manifest = self.direct_files()
        skill.write_bytes(b"modified")
        original = manifest.read_bytes()
        mcp = dict(schema=1, integration="codex", created_config=False, block_sha256="0" * 64,
                   skill_sha256=sha256(skill.read_bytes()).hexdigest())
        for raw, expected in ((original, "drifted"), (b'{"schema":2,"schema":2}', "unverified"),
                              (json.dumps(mcp).encode(), "other_transport"), (None, "unmanaged")):
            if raw is None:
                manifest.unlink()
            else:
                manifest.write_bytes(raw)
            result = self.invoke("integrations")["evospec_direct"]
            self.assertEqual(result["installation"], expected)
            self.assertEqual(result["execution"], "unknown")
        for field in ('python = "private-test"', 'executed = "true"', 'unknown = true'):
            self.host.write_text(HOST + "[direct]\n" + field)
            self.invoke("install", execute=True, ok=False)
        self.assertFalse((self.target / project.STATE).exists())

    def local_project(self):
        for name, data in {
            "AGENTS.md": b"private-test\r\n",
            "AGENTS.override.md": b"project override\n",
            "nested/AGENTS.md": b"nested instructions\n",
            ".codex/config.toml": b'model_reasoning_effort = "medium"\n[agents]\nmax_depth = 1\n',
            ".codex/agents/local.toml": b'name = "local"\ndescription = "Local"\ndeveloper_instructions = "Read"\n',
            ".opencode/agents/kael.md": b"OpenCode private-test\n",
            ".agents/skills/tools/other/SKILL.md": b'---\nname: "other"\ndescription: Example\n---\n',
        }.items():
            path = self.target / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(data)

    def test_explicit_skill_preserves_existing_project_and_both_direct_orders(self):
        self.local_project()
        options = ("--kael-skill",)
        for first in (False, True):
            with self.subTest(direct_first=first):
                if first:
                    self.direct_files()
                before = snapshot(self.home)
                self.invoke("install", execute=True, ok=False)
                preview = self.invoke("install", extra=options)
                self.assertEqual(snapshot(self.home), before)
                self.assertEqual(preview["entrypoint"], "explicit_skill")
                self.assertEqual(set(preview["changes"]), {*project.SKILL_FILES, project.STATE})
                self.assertNotIn("AGENTS.md", preview["changes"])
                self.assertEqual(preview["create_directories"], [".agents/skills/kael", ".agents/skills/kael/agents"])
                self.invoke("install", execute=True, extra=options)
                if not first:
                    self.direct_files()
                installed = snapshot(self.home)
                skill = self.target / project.skill.GUIDE
                policy = self.target / project.skill.POLICY
                self.assertIn(b"\nname: kael\n", skill.read_bytes().split(b"\n---\n", 1)[0])
                self.assertEqual(policy.read_bytes(), b"policy:\n  allow_implicit_invocation: false\n")
                self.assertEqual(self.invoke("install", execute=True, extra=options)["changes"], [])
                self.assertEqual(self.invoke("update", execute=True)["changes"], [])
                self.assertEqual(self.invoke("doctor")["evospec_direct"]["installation"], "files_match")
                self.assertEqual(self.invoke("profiles")["entrypoint"], "explicit_skill")
                self.assertEqual(snapshot(self.home), installed)
                self.invoke("uninstall", execute=True)
                managed = (*project.SKILL_FILES, project.STATE)
                self.assertFalse(any((self.target / name).exists() for name in managed))
                remaining = snapshot(self.home)
                self.assertTrue(before.items() <= remaining.items())
                if first:
                    self.assertEqual(remaining, before)
                self.assertEqual(self.invoke("integrations", ok=False)["evospec_direct"]["installation"], "files_match")

    def test_skill_rollback_and_drift_do_not_claim_project_guides(self):
        self.local_project()
        self.invoke("install", execute=True, extra=("--kael-skill",))
        before = snapshot(self.home)
        self.invoke("update", source=self.revision(), execute=True)
        self.assertNotEqual(before, snapshot(self.home))
        self.invoke("rollback", execute=True)
        self.assertEqual(before, snapshot(self.home))
        for name in (project.skill.GUIDE, project.skill.POLICY):
            path = self.target / name
            original = path.read_bytes()
            path.write_bytes(b"private-test")
            edited = snapshot(self.home)
            for action in ("update", "uninstall"):
                self.invoke(action, execute=True, ok=False)
            self.assertEqual(edited, snapshot(self.home))
            path.write_bytes(original)
        (self.target / "AGENTS.md").write_bytes(b"updated by user")
        self.invoke("uninstall", execute=True)
        self.assertEqual((self.target / "AGENTS.md").read_bytes(), b"updated by user")

    def test_skill_preflight_rejects_shadowing_and_unreviewed_settings(self):
        options = ("--kael-skill",)
        for name, data in (
            (".codex/agents/local.toml", b'name = "KoVaN"\n'),
            (".codex/agents/kael.toml", b'name = "other"\n'),
            (".codex/config.toml", b'[agents]\nenabled = false\n'),
            (".codex/config.toml", b'[mcp_servers.test]\ncommand = "private-test"\n'),
            (".codex/config.toml", b'project_doc_max_bytes = 12\n'),
            ("AGENTS.override.md", b"X" * 32769),
            (".agents/skills/example/SKILL.md", b"---\nname: 'Kael'\n---\n"),
            (".agents/skills/example/SKILL.md", b'---\nname: other\n"name": kael\n---\n'),
            (".agents/skills/kael/unowned", b"private-test"),
        ):
            with self.subTest(name=name):
                path = self.target / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes(data)
                initial = snapshot(self.home)
                result = self.invoke("install", execute=True, extra=options, ok=False)
                self.assertTrue(result["conflicts"])
                self.assertEqual(snapshot(self.home), initial)
                path.unlink()

    def test_skill_install_reverses_partial_write_and_rechecks_local_agents(self):
        initial = snapshot(self.home)
        original = project._replace

        def fail_once(path, expected, content, renderer):
            if path.name == "atlas.toml" and content:
                raise OSError("private-test")
            original(path, expected, content, renderer)

        with patch.object(project, "_replace", fail_once):
            failure = self.invoke("install", execute=True, extra=("--kael-skill",), ok=False)
        self.assertIn("reversed", failure["error"])
        self.assertEqual(snapshot(self.home), initial)
        self.local_project()
        replace = self.target / ".codex/agents/local.toml"

        def late_collision(path, expected, content, renderer):
            if path.name == "atlas.toml" and content:
                replace.write_text('name = "Kovan"')
            original(path, expected, content, renderer)

        with patch.object(project, "_replace", late_collision):
            failure = self.invoke("install", execute=True, extra=("--kael-skill",), ok=False)
        self.assertIn("reversed", failure["error"])
        self.assertEqual(replace.read_text(), 'name = "Kovan"')
        self.assertTrue(all(not (self.target / name).exists() for name in (*project.SKILL_FILES, project.STATE)))

    def test_skill_mode_is_explicit_and_respects_directory_ownership(self):
        options = ("--kael-skill",)
        self.invoke("install", execute=True)
        classic = snapshot(self.home)
        self.invoke("install", extra=options, execute=True, ok=False)
        self.invoke("update", extra=options, execute=True, ok=False)
        self.assertEqual(snapshot(self.home), classic)
        self.invoke("uninstall", execute=True)
        self.invoke("install", extra=options, execute=True)
        managed = snapshot(self.home)
        self.assertEqual(self.invoke("install", execute=True)["changes"], [])
        self.assertEqual(snapshot(self.home), managed)
        foreign = self.target / ".agents/skills/local/SKILL.md"
        foreign.parent.mkdir()
        foreign.write_bytes(b"---\nname: kael\n---\n")
        self.invoke("doctor", ok=False)
        self.invoke("update", execute=True, ok=False)
        self.assertTrue(managed.items() <= snapshot(self.home).items())
        self.invoke("uninstall", execute=True)
        self.assertTrue(foreign.exists())
        self.assertFalse((self.target / ".agents/skills/kael").exists())

    def test_redirected_project_inputs_cannot_be_claimed_or_read(self):
        secret = self.home / ".codex/auth.json"
        for name in ("AGENTS.md", ".agents/skills/other/SKILL.md", ".codex/config.toml"):
            path = self.target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            os.link(secret, path)
            before = snapshot(self.home)
            self.invoke("install", extra=("--kael-skill",), execute=True, ok=False)
            self.assertEqual(before, snapshot(self.home))
            path.unlink()
        skill, manifest = self.direct_files()
        for path in (skill, manifest):
            data = path.read_bytes()
            path.unlink()
            os.link(secret, path)
            result = self.invoke("integrations")["evospec_direct"]
            self.assertEqual(result["installation"], "unverified")
            path.unlink()
            path.write_bytes(data)

    def test_direct_executor_is_optional_and_never_inherits_snapshot_authority(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from olympus.harnesses.codex.direct import Unavailable, dispatch

        renderer = cli.load_renderer(ROOT)
        execute = Mock(return_value={"error": {"code": "STALE_REVISION"}})
        authorize = Mock(return_value=execute)
        host = SimpleNamespace(actor="kovan", parent="kael", root=self.target,
                               python=self.home / "private-test", package=self.home / "package", authorize=authorize)

        def send(tool="read", op="status", **kwargs):
            return dispatch(self.target, renderer, host, tool, op, **kwargs)

        self.invoke("install", execute=True)
        with self.assertRaises(Unavailable):
            send()
        self.assertTrue(self.invoke("doctor")["matches_source"])
        guide, _ = self.direct_files()
        initial = snapshot(self.home)
        for attribute, bad in (("actor", "kael"), ("parent", "atlas"), ("root", self.home),
                               ("python", self.home / "moved")):
            with patch.object(host, attribute, bad), self.assertRaises(Unavailable):
                send()
        for tool, op, payload in (("confirm", "clarify", {}), ("decide", "complete", {}),
                                  ("write", "implement", {"phase": "start", "close_feature": True}),
                                  ("read", "status", {"threadId": "forged"}),
                                  ("write", "plan", {"approval": True})):
            with self.assertRaises(Unavailable):
                send(tool, op, revision=1, data=payload)
        with self.assertRaises(Unavailable):
            send("write", "plan")
        authorize.assert_not_called()
        for refusal in (None, False, "allow", {"write_granted": True}):
            authorize.return_value = refusal
            with self.assertRaises(Unavailable):
                send()
        execute.assert_not_called()
        authorize.return_value = execute
        data = {"feature_id": "F-1", "plan": "user text --confirm"}
        result = send("write", "plan", revision=4, data=data)
        self.assertEqual(result["error"]["code"], "STALE_REVISION")
        execute.assert_called_once_with()
        call = authorize.call_args.args[0]
        self.assertEqual(call.argv, ("evospec", "direct", "write", "plan", "--ordinary", "--data", "-",
                                     "--revision", "4"))
        self.assertEqual(json.loads(call.stdin), data)
        self.assertEqual(snapshot(self.home), initial)

        def drift(_request):
            guide.write_bytes(b"changed during authorization")
            return execute

        authorize.side_effect = drift
        with self.assertRaises(Unavailable):
            send()
        execute.assert_called_once_with()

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
