"""Focused tests for detached OpenCode renderer candidates."""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import stat
import sys
import tempfile
import tomllib
import unittest
from contextlib import redirect_stderr, redirect_stdout
from fnmatch import fnmatchcase
from io import StringIO
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("candidate_renderer", ROOT / "scripts/render_harnesses.py")
renderer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(renderer)
launcher_spec = importlib.util.spec_from_file_location(
    "renderer_linux_release_launcher", ROOT / "scripts/launch-latest.py",
)
if launcher_spec is None or launcher_spec.loader is None:
    raise RuntimeError("Cannot load the Linux release launcher fixture.")
launcher = importlib.util.module_from_spec(launcher_spec)
sys.modules[launcher_spec.name] = launcher
launcher_spec.loader.exec_module(launcher)


class CandidateRendererTests(unittest.TestCase):
    def setUp(self):
        temp_root = Path(tempfile.gettempdir())
        preferred_temp = temp_root / "opencode"
        if preferred_temp.is_dir():
            temp_root = preferred_temp
        self.temporary = tempfile.TemporaryDirectory(prefix="olympus-renderer-", dir=temp_root)
        self.addCleanup(self.temporary.cleanup)
        self.sandbox = Path(self.temporary.name)
        self.source = self.sandbox / "source fixture"
        self.destination = self.sandbox / "candidate fixture"
        shutil.copytree(
            ROOT / "olympus",
            self.source / "olympus",
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        self.expected = renderer.outputs_for(self.source, "opencode")
        capabilities = renderer.checked_sources(self.source)[2]
        self.expected[self.source / "docs" / "HARNESS-CAPABILITIES.md"] = renderer.capability_doc(capabilities)

    def invoke(self, *arguments: str):
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = renderer.main(["--root", str(self.source), *arguments])
        return code, stdout.getvalue(), stderr.getvalue()

    @staticmethod
    def snapshot(root: Path):
        if not root.exists():
            return {}
        inventory = {}
        for path in root.rglob("*"):
            metadata = path.lstat()
            relative = path.relative_to(root).as_posix()
            if stat.S_ISLNK(metadata.st_mode):
                inventory[relative] = ("symlink", os.readlink(path))
            elif stat.S_ISDIR(metadata.st_mode):
                inventory[relative] = ("directory", metadata.st_mtime_ns)
            elif stat.S_ISREG(metadata.st_mode):
                inventory[relative] = ("file", path.read_bytes(), metadata.st_mtime_ns)
            else:
                inventory[relative] = ("other", metadata.st_mode)
        return inventory

    def assert_source_outputs_absent(self):
        self.assertTrue(all(not path.exists() for path in self.expected))

    HOST = """trusted_root = true
discovery = true
launch_dir = "."
project_doc_max_bytes = 32768
[models]
gpt-6-luna = ["low", "medium", "high"]
"""

    def experimental(self, action="render", host=None):
        fixture = self.sandbox / "host.toml"
        fixture.write_text(self.HOST if host is None else host, encoding="utf-8")
        return self.invoke(action, "--harness", "codex", "--experimental-host", str(fixture),
                           "--output-root", str(self.destination))

    def test_experimental_native_schema_and_shared_sources(self):
        self.assertEqual(self.experimental()[0], 0)
        before = self.snapshot(self.destination)
        self.assertEqual(self.experimental("check")[0], 0)
        self.assertEqual(self.experimental()[0], 0)
        self.assertEqual(before, self.snapshot(self.destination))
        guide = (self.destination / "AGENTS.md").read_text(encoding="utf-8")
        roles = self.source / "olympus/roles"
        self.assertIn((roles / "kael.md").read_text(encoding="utf-8").strip(), guide)
        routing = self.source / "olympus/policies/routing.md"
        self.assertIn(renderer.markdown_section(routing.read_text(encoding="utf-8"),
                                               "# Canonical routing policy", routing), guide)
        expected = dict(atlas="medium", veyra="low", kovan="medium", vera="high", talos="high")
        self.assertEqual({k for k, v in before.items() if v[0] == "file"},
                         {"AGENTS.md", *(f".codex/agents/{role}.toml" for role in expected)})
        descriptions = set()
        for role, effort in expected.items():
            doc = tomllib.loads((self.destination / f".codex/agents/{role}.toml").read_text(encoding="utf-8"))
            self.assertEqual(doc.pop("features"), dict(shell_tool=False, apps=False, plugins=False,
                                                       memories=False, request_permissions_tool=False))
            self.assertEqual(doc.pop("skills"), {"include_instructions": False, "bundled": {"enabled": False}})
            self.assertEqual(set(doc), {"name", "description", "developer_instructions", "model",
                                        "model_reasoning_effort"})
            self.assertTrue(all(isinstance(v, str) and v.strip() for v in doc.values()))
            self.assertEqual((doc["name"], doc["model"], doc["model_reasoning_effort"]),
                             (role, "gpt-6-luna", effort))
            self.assertIn((roles / f"{role}.md").read_text(encoding="utf-8").strip(),
                          doc["developer_instructions"])
            self.assertIn(doc["description"], guide)
            descriptions.add(doc["description"])
        self.assertEqual(len(descriptions), 5)
        for entry in before.values():
            if entry[0] == "file":
                self.assertNotRegex(entry[1].decode(), r"(?i)opencode|task_id:|todowrite|task_status|task_cancel|\{\{")
        self.assertEqual(renderer.outputs_for(self.source, "opencode", include_docs=True), self.expected)

    def test_experimental_requires_verified_profile(self):
        for host in ("", self.HOST.replace("trusted_root = true", "trusted_root = false"),
                     self.HOST.replace("discovery = true", "discovery = false"),
                     self.HOST.replace("gpt-6-luna", "other"), self.HOST.replace('"high"', '"max"'),
                     self.HOST + '[overrides.kael]\nmodel = "other"',
                     self.HOST + '[overrides.vera]\nmodel = "other"',
                     self.HOST + '[overrides.atlas]\nmodel_reasoning_effort = "low"',
                     self.HOST + '[overrides.unknown]\nmodel = "gpt-6-luna"'):
            with self.subTest(host=host):
                self.assertEqual(self.experimental(host=host)[0], 2)
                self.assertFalse(self.destination.exists())
        self.assertEqual(self.experimental(host=self.HOST + '[overrides.atlas]\nmodel = "gpt-6-luna"')[0], 0)

    def test_experimental_discovery_budget_and_drift(self):
        self.assertEqual(self.experimental()[0], 0)
        guide = self.destination / "AGENTS.md"
        size = guide.stat().st_size
        self.assertEqual(self.experimental("check", self.HOST.replace("32768", str(size)))[0], 0)
        self.assertEqual(self.experimental("check", self.HOST.replace("32768", str(size - 1)))[0], 2)
        nested = self.destination / "sub/AGENTS.override.md"
        nested.parent.mkdir()
        nested.write_text("local", encoding="utf-8")
        self.assertEqual(self.experimental("check", self.HOST.replace('"."', '"sub"'))[0], 2)
        guide.write_bytes(guide.read_bytes()[:-1])
        before = self.snapshot(self.destination)
        self.assertEqual(self.experimental("check")[0], 1)
        self.assertEqual(self.experimental()[0], 2)
        self.assertEqual(self.snapshot(self.destination), before)

    def test_experimental_conflicts_block_before_writes(self):
        for name in ("AGENTS.md", "AGENTS.override.md", "CODEX.md", ".codex/config.toml",
                     ".codex/agents/vera.toml", ".codex/agents/duplicate.toml"):
            with self.subTest(name=name):
                path = self.destination / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('name = "vera"', encoding="utf-8")
                before = self.snapshot(self.destination)
                self.assertEqual(self.experimental()[0], 2)
                self.assertEqual(self.snapshot(self.destination), before)
                path.unlink()

    def test_legacy_sources_render_identical_opencode_bytes(self):
        models = self.source / "olympus/core/models.toml"
        original = models.read_text(encoding="utf-8").split("[efforts.opencode]")[0]
        models.write_text(re.sub(r"(?m)^codex = .*\n", "", original), encoding="utf-8")
        caps = self.source / "olympus/harnesses/capabilities.toml"
        caps.write_text(caps.read_text(encoding="utf-8").split("[codex]")[0], encoding="utf-8")
        self.assertEqual(0, self.invoke("render", "--output-root", str(self.destination))[0])
        for path, content in self.expected.items():
            self.assertEqual(content.encode(), (self.destination / path.relative_to(self.source)).read_bytes())
        with self.assertRaisesRegex(renderer.RenderError, "not declared"):
            renderer.outputs_for(self.source, "codex")

    def test_adapter_scoped_contract_and_pruning(self):
        args = ("--output-root", str(self.destination))
        codex = ("--harness", "codex", *args)
        self.assertEqual(0, self.invoke("render", *args)[0])
        self.assertEqual(0, self.invoke("render", *codex)[0])
        directory = self.destination / "olympus-contracts/codex"
        contract = directory / "contract.json"
        data = json.loads(contract.read_bytes())
        self.assertEqual("gpt-6-luna", data["roles"]["kovan"]["model"])
        self.assertEqual("max", data["roles"]["kovan"]["effort"])
        self.assertEqual("GAP", data["capabilities"]["DENY"])
        self.assertEqual(set(data["roles"]), renderer.role_ids(self.source))
        self.assertFalse((self.destination / ".codex").exists())
        before = self.snapshot(self.destination)
        for flags in (codex, args):
            for action in ("check", "render"):
                self.assertEqual(0, self.invoke(action, *flags)[0])
                self.assertEqual(before, self.snapshot(self.destination))

        retired = directory / "old.json"
        retired.write_bytes(contract.read_bytes())
        custom = directory / "custom.json"
        custom.write_text('{"adapter":"codex"}', encoding="utf-8")
        agents = self.destination / ".opencode/agents"
        old = agents / "retired.md"
        old.write_bytes((agents / "kael.md").read_bytes())
        before = self.snapshot(self.destination)
        self.assertEqual(1, self.invoke("check", *codex)[0])
        self.assertEqual(before, self.snapshot(self.destination))
        self.assertEqual(0, self.invoke("render", *args)[0])
        self.assertFalse(old.exists())
        self.assertTrue(retired.exists())
        old.write_bytes((agents / "kael.md").read_bytes())
        self.assertEqual(0, self.invoke("render", *codex)[0])
        self.assertTrue(old.exists())
        self.assertTrue(custom.exists())
        self.assertFalse(retired.exists())
        contract.write_bytes(custom.read_bytes())
        before = self.snapshot(self.destination)
        self.assertEqual(2, self.invoke("render", *codex)[0])
        self.assertEqual(before, self.snapshot(self.destination))

    def test_codex_mapping_changes_do_not_change_opencode_output(self):
        models = self.source / "olympus/core/models.toml"
        before = renderer.outputs_for(self.source, "opencode", include_docs=True)
        isolated = models.read_text(encoding="utf-8").replace('"gpt-6.2-sol"', '"fixture-sol"')
        models.write_text(isolated, encoding="utf-8")
        self.assertEqual(before, renderer.outputs_for(self.source, "opencode", include_docs=True))
        codex = renderer.outputs_for(self.source, "codex")
        contract = json.loads(next(iter(codex.values())))
        self.assertEqual("fixture-sol", contract["roles"]["kael"]["model"])
        self.assertEqual("gpt-6-luna", contract["roles"]["kovan"]["model"])

    def test_invalid_adapter_inputs_fail_before_writes(self):
        models = self.source / "olympus/core/models.toml"
        original = models.read_text(encoding="utf-8")
        args = ("--output-root", str(self.destination))
        self.assertEqual(0, self.invoke("render", *args)[0])
        before = self.snapshot(self.destination)
        for old, new in (
            ('codex = "gpt-6-luna"', ''),
            ('codex = "gpt-6-luna"', 'other = "gpt-6-luna"'),
            ('codex = "gpt-6-luna"', 'codex = "openai/gpt-6-luna"'),
            ('codex = "gpt-6-luna"', 'codex = "missing-model"'),
            ('codex = "gpt-6-luna"', 'codex = "gpt-6-luna"\\ncodex = "other"'),
            ('effort = "medium"', 'effort = "persistent"'),
            ('"openai/gpt-6.3-astra" = ["low", "medium", "high", "xhigh", "max"]',
             '"openai/gpt-6.3-astra" = ["high"]'),
            ('"gpt-6-luna" = ["low", "medium", "high", "xhigh", "max"]', '"gpt-6-luna" = ["low"]'),
        ):
            with self.subTest(value=new):
                self.assertIn(old, original)
                models.write_text(original.replace(old, new, 1), encoding="utf-8")
                for selected in ("codex", "opencode"):
                    self.assertEqual(2, self.invoke("render", "--harness", selected, *args)[0])
                self.assertEqual(before, self.snapshot(self.destination))
        models.write_text(original, encoding="utf-8")
        with self.assertRaises(renderer.RenderError):
            renderer.outputs_for(self.source, "unknown")
        self.assertEqual(2, self.invoke("render", "--harness", "codex")[0])
        self.assert_source_outputs_absent()

    def test_detached_render_check_drift_and_idempotence(self):
        managed_count = len(self.expected)
        self.assert_source_outputs_absent()
        code, stdout, stderr = self.invoke("render", "--output-root", str(self.destination))
        self.assertEqual(0, code, stderr)
        self.assertIn(f"wrote {managed_count} changed output(s), 0 unchanged", stdout)
        expected_paths = {path.relative_to(self.source).as_posix() for path in self.expected}
        actual_paths = {
            path.relative_to(self.destination).as_posix()
            for path in self.destination.rglob("*")
            if path.is_file()
        }
        self.assertEqual(expected_paths, actual_paths)
        self.assert_source_outputs_absent()

        before_check = self.snapshot(self.destination)
        code, stdout, stderr = self.invoke("check", "--output-root", str(self.destination))
        self.assertEqual(0, code, stderr)
        self.assertIn(f"{managed_count} managed output(s); read-only", stdout)
        self.assertEqual(before_check, self.snapshot(self.destination))

        drifted = self.destination / ".opencode" / "agents" / "kael.md"
        drifted.write_text(drifted.read_text(encoding="utf-8") + "\nfixture drift\n", encoding="utf-8")
        before_drift_check = self.snapshot(self.destination)
        code, stdout, stderr = self.invoke("check", "--output-root", str(self.destination))
        self.assertEqual(1, code, stderr)
        self.assertIn("DRIFT drift: .opencode/agents/kael.md", stdout)
        self.assertEqual(before_drift_check, self.snapshot(self.destination))

        code, stdout, stderr = self.invoke("render", "--output-root", str(self.destination))
        self.assertEqual(0, code, stderr)
        self.assertIn(f"wrote 1 changed output(s), {managed_count - 1} unchanged", stdout)
        code, stdout, stderr = self.invoke("render", "--output-root", str(self.destination))
        self.assertEqual(0, code, stderr)
        self.assertIn(f"wrote 0 changed output(s), {managed_count} unchanged", stdout)
        self.assert_source_outputs_absent()

    def test_overlapping_roots_are_rejected_before_writing(self):
        for destination in (self.source, self.source / "nested", self.source.parent):
            with self.subTest(destination=destination):
                before = self.snapshot(self.sandbox)
                code, stdout, stderr = self.invoke("render", "--output-root", str(destination))
                self.assertEqual(2, code)
                self.assertIn("--output-root must not overlap", stderr)
                self.assert_source_outputs_absent()
                self.assertEqual(before, self.snapshot(self.sandbox))

    def test_prunes_only_stale_generated_headers_in_managed_namespaces(self):
        destination = str(self.destination)
        code, _, stderr = self.invoke("render", "--output-root", destination)
        self.assertEqual(0, code, stderr)
        marker = renderer.GENERATED
        stale = {
            ".opencode/agents/retired.md": (
                f"---\n# {marker} Canonical Olympus role: olympus/roles/retired.md (Retired).\n---\n"
            ),
            ".opencode/commands/olympus.retired.md": f"---\ndescription: Retired\n---\n<!-- {marker} -->\n",
            ".opencode/plugins/olympus-activity/retired.ts": f"// {marker}\n",
            ".opencode/scripts/retired.ps1": f"# {marker}\n",
            ".opencode/scripts/olympus-shell-deadline/retired.ts": f"// {marker}\n",
        }
        preserved = {
            ".opencode/agents/custom.md": f"---\ndescription: Custom\n---\nNotes mention {marker}\n",
            ".opencode/commands/olympus.custom.md": f"---\ndescription: Custom\n---\n<!-- {marker} (example) -->\n",
            ".opencode/agents/nested/retired.md": stale[".opencode/agents/retired.md"],
            ".opencode/plugins/custom/retired.ts": stale[".opencode/plugins/olympus-activity/retired.ts"],
            "scripts/retired.ps1": stale[".opencode/scripts/retired.ps1"],
            ".opencode/scripts/custom/retired.ts": stale[".opencode/scripts/olympus-shell-deadline/retired.ts"],
        }
        for relative, content in (stale | preserved).items():
            target = self.destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")

        before = self.snapshot(self.destination)
        code, stdout, stderr = self.invoke("check", "--output-root", destination)
        self.assertEqual(1, code, stderr)
        self.assertEqual(set(stale), set(re.findall(r"^DRIFT obsolete: (.+)$", stdout, re.M)))
        self.assertEqual(before, self.snapshot(self.destination))
        code, stdout, stderr = self.invoke("render", "--output-root", destination)
        self.assertEqual(0, code, stderr)
        self.assertIn(f"pruned {len(stale)} obsolete output(s)", stdout)
        after = self.snapshot(self.destination)
        self.assertFalse(set(stale) & after.keys())
        self.assertEqual({path: before[path] for path in preserved}, {path: after[path] for path in preserved})
        code, stdout, stderr = self.invoke("render", "--output-root", destination)
        self.assertEqual(0, code, stderr)
        self.assertIn("wrote 0 changed output(s)", stdout)
        self.assertIn("pruned 0 obsolete output(s)", stdout)
        self.assertEqual(after, self.snapshot(self.destination))
        self.assertEqual(0, self.invoke("check", "--output-root", destination)[0])
        self.assert_source_outputs_absent()

    def test_symlinked_output_parent_is_rejected_before_writing(self):
        self.destination.mkdir()
        redirected = self.sandbox / "redirected"
        redirected.mkdir()
        link = self.destination / ".opencode"
        try:
            os.symlink(redirected, link, target_is_directory=True)
        except (NotImplementedError, OSError) as error:
            self.skipTest(f"directory symlink creation unavailable: {error}")

        before_redirect = self.snapshot(redirected)
        code, stdout, stderr = self.invoke("render", "--output-root", str(self.destination))
        self.assertEqual(2, code)
        self.assertIn("symlink or reparse point", stderr)
        self.assertEqual(before_redirect, self.snapshot(redirected))
        self.assertEqual([link], list(self.destination.iterdir()))
        self.assert_source_outputs_absent()

    def test_pruning_does_not_follow_or_remove_unexpected_file_symlink(self):
        sentinel = self.sandbox / "linked-sentinel.md"
        sentinel.write_text(f"---\n# {renderer.GENERATED}\n---\n", encoding="utf-8")
        target = self.destination / ".opencode/agents/custom-link.md"
        target.parent.mkdir(parents=True)
        try:
            target.symlink_to(sentinel)
        except (NotImplementedError, OSError) as error:
            self.skipTest(f"file symlink creation unavailable: {error}")
        before = sentinel.read_bytes()
        for action in ("render", "check"):
            code, stdout, stderr = self.invoke(action, "--output-root", str(self.destination))
            self.assertEqual(0, code, stderr)
            self.assertNotIn("custom-link", stdout)
            self.assertTrue(target.is_symlink())
            self.assertEqual(before, sentinel.read_bytes())

    def test_hardlinked_output_is_rejected_before_render_or_check(self):
        target = self.destination / ".opencode" / "agents" / "kael.md"
        target.parent.mkdir(parents=True)
        sentinel = self.sandbox / "external-sentinel.txt"
        sentinel.write_text("preserve", encoding="utf-8")
        try:
            os.link(sentinel, target)
        except (NotImplementedError, OSError) as error:
            self.skipTest(f"hardlink creation unavailable: {error}")

        before = sentinel.read_bytes()
        for action in ("render", "check"):
            with self.subTest(action=action):
                code, stdout, stderr = self.invoke(action, "--output-root", str(self.destination))
                self.assertEqual(2, code)
                self.assertIn("hardlinked candidate output", stderr)
                self.assertEqual(before, sentinel.read_bytes())
                self.assertEqual(before, target.read_bytes())
                self.assert_source_outputs_absent()

    def test_legacy_source_output_and_kael_behavior_without_output_root(self):
        managed_count = len(self.expected)
        stdout = StringIO()
        with redirect_stdout(stdout):
            code = renderer.run(self.source, "render", "opencode")
        self.assertEqual(0, code)
        self.assertIn(f"wrote {managed_count} changed output(s), 0 unchanged", stdout.getvalue())
        for path, content in self.expected.items():
            self.assertEqual(content, path.read_text(encoding="utf-8"))
        activity = self.expected[self.source / ".opencode" / "plugins" / "olympus-activity" / "activity.ts"]
        identities = renderer.checked_sources(self.source)[3]
        for role in ("kael", "vera"):
            self.assertIn(f'{role}: {json.dumps(identities[role], ensure_ascii=False)},', activity)

        code, kael, stderr = self.invoke("kael", "--max-children", "4")
        self.assertEqual(0, code, stderr)
        self.assertEqual(renderer.rendered_kael(self.source, 4), kael)
        for role, identity in renderer.checked_sources(self.source)[3].items():
            if role != "kael":
                self.assertIn(f"- `{role}` → {identity}", kael)
        with redirect_stderr(StringIO()) as error:
            with self.assertRaises(SystemExit) as raised:
                renderer.main([
                    "kael", "--root", str(self.source), "--max-children", "4",
                    "--output-root", str(self.destination),
                ])
        self.assertEqual(2, raised.exception.code)
        self.assertIn("--output-root is only supported with render/check", error.getvalue())

    def test_renderer_works_from_exact_linux_package_inputs(self):
        from olympus.cli import load_renderer

        package = self.sandbox / "package inputs"
        # No checkout fallback: the Linux CLI stage carries only this verified
        # source inventory plus generated outputs, not every Core document.
        for relative in launcher._PACKAGE_FILES:
            target = package / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, target)
        # Match the real loader's canonical source root, including when the
        # Windows runner supplies TEMP through an 8.3 alias.
        package = package.resolve(strict=True)
        from_package = load_renderer(package).outputs_for(package, "opencode")
        self.assertEqual(
            {path.relative_to(ROOT): text for path, text in renderer.outputs_for(ROOT, "opencode").items()},
            {path.relative_to(package): text for path, text in from_package.items()},
        )

    def test_project_extensions_and_inventory_denials_follow_last_matching_rule(self):
        def decision(resource, content):
            header = content.split("\n---\n", 1)[0]
            rules = re.findall(r'\n  - action: edit\n    resource: "([^"]+)"\n    effect: (\w+)', header)
            return [effect for pattern, effect in rules if fnmatchcase(resource, pattern)][-1]

        kovan = self.source / ".opencode/agents/kovan.md"
        content = self.expected[kovan]
        project_paths = (
            ".opencode/skills/example/SKILL.md",
            ".opencode/plugins/example/index.ts",
            ".opencode/agents/project-reviewer.md",
            ".opencode/commands/project-release.md",
        )
        for path in project_paths:
            self.assertEqual("allow", decision(path, content), path)
            target = self.source / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("project-owned fixture\n", encoding="utf-8")
        for config in ("opencode.json", "opencode.jsonc", ".opencode/opencode.json", ".opencode/opencode.jsonc"):
            self.assertEqual("ask", decision(config, content), config)
        for target in self.expected.keys() - {self.source / "opencode.jsonc"}:
            relative = target.relative_to(self.source).as_posix()
            self.assertEqual("deny", decision(relative, content), relative)
        for path in (
            ".opencode/orchestrator-install.json",
            ".opencode/olympus-config.json",
            ".opencode/plugins/olympus-activity/other.ts",
            ".opencode/plugins/example/private.env",
            "/home/fixture/.config/opencode/opencode.jsonc",
            "/home/fixture/.local/share/opencode/auth.json",
            "C:/Users/fixture/AppData/Roaming/opencode/opencode.jsonc",
        ):
            self.assertEqual("deny", decision(path, content), path)

        # Exercise an actual canonical roster change in an isolated source
        # fixture. The same inventory must drive both candidates and exact rules.
        self.assertEqual(0, self.invoke("render")[0])
        fixture_role = "fixture-specialist"
        for base in ("olympus/roles", "olympus/harnesses/opencode/agent-metadata",
                     "olympus/harnesses/opencode/agent-prompts"):
            shutil.copyfile(self.source / base / "veyra.md", self.source / base / f"{fixture_role}.md")
        for relative, snippet in (
            ("olympus/core/models.toml", 'family = "luna"\neffort = "max"'),
            ("olympus/core/identities.toml", f'display = "{fixture_role} — Fixture"'),
        ):
            with (self.source / relative).open("a", encoding="utf-8") as stream:
                stream.write(f"\n[roles.{fixture_role}]\n{snippet}\n")
        role_path = f".opencode/agents/{fixture_role}.md"
        self.assertEqual("allow", decision(role_path, content))
        self.assertEqual(1, self.invoke("check")[0])
        code, stdout, stderr = self.invoke("render")
        self.assertEqual(0, code, stderr)
        self.assertIn("pruned 0 obsolete output(s)", stdout)
        self.assertTrue((self.source / role_path).is_file())
        self.assertEqual("deny", decision(role_path, kovan.read_text(encoding="utf-8")))
        self.assertEqual(0, self.invoke("check")[0])
        before = self.snapshot(self.source)
        code, stdout, stderr = self.invoke("render")
        self.assertEqual(0, code, stderr)
        self.assertIn("wrote 0 changed output(s)", stdout)
        self.assertIn("pruned 0 obsolete output(s)", stdout)
        self.assertEqual(before, self.snapshot(self.source))
        for path in project_paths:
            self.assertEqual("project-owned fixture\n", (self.source / path).read_text(encoding="utf-8"))

    def test_six_role_adapter_uses_one_default_adaptive_policy_without_commands(self):
        roles = {"kael", "atlas", "kovan", "veyra", "vera", "talos"}
        outputs = renderer.outputs_for(self.source, "opencode")
        agent_dir = self.source / ".opencode" / "agents"
        self.assertEqual(
            {path.stem for path in outputs if path.parent == agent_dir},
            roles,
        )
        self.assertFalse(any(path.parent == self.source / ".opencode" / "commands" for path in outputs))

        config = outputs[self.source / "opencode.jsonc"]
        self.assertIn('"default_agent": "kael"', config)
        self.assertNotIn('"default_agent": "atlas"', config)

        atlas_path = self.source / ".opencode" / "agents" / "atlas.md"
        atlas = outputs[atlas_path]
        atlas_header = atlas.split("\n---\n", 1)[0]
        self.assertRegex(atlas_header, r"(?m)^mode: all$")
        self.assertRegex(atlas_header, r"(?s)action: subagent\n\s+resource: \"\*\"\n\s+effect: deny")
        self.assertNotRegex(atlas_header, r"(?s)action: subagent\n\s+resource: [^\n]+\n\s+effect: allow")
        for action in ("edit", "write"):
            self.assertRegex(
                atlas_header,
                rf'(?s)action: {action}\n\s+resource: "\*"\n\s+effect: deny',
            )
        self.assertNotRegex(
            atlas_header,
            r"(?s)action: (?:shell|execute)\n\s+resource: [^\n]+\n\s+effect: allow",
        )

        kael_header = outputs[self.source / ".opencode" / "agents" / "kael.md"].split("\n---\n", 1)[0]
        child_rules = re.findall(
            r'\n  - action: subagent\n    resource: ([^\n]+)\n    effect: (\w+)',
            kael_header,
        )
        self.assertEqual(
            {resource for resource, effect in child_rules if effect == "allow"},
            {"atlas", "veyra", "kovan", "vera", "talos"},
        )
        self.assertIn("MAX_ACTIVE_CHILDREN = 10", outputs[self.source / ".opencode" / "agents" / "kael.md"])

        smallest = renderer.rendered_kael(self.source, 1)
        largest = renderer.rendered_kael(self.source, 20)
        self.assertIn("MAX_ACTIVE_CHILDREN = 1", smallest)
        self.assertIn("MAX_ACTIVE_CHILDREN = 20", largest)

        rendered_primaries = renderer.rendered_primaries(self.source, 20)
        self.assertEqual(set(rendered_primaries), {"kael", "atlas"})
        self.assertIn("MAX_ACTIVE_CHILDREN = 20", rendered_primaries["kael"])
        self.assertNotIn("MAX_ACTIVE_CHILDREN", rendered_primaries["atlas"])

    def test_dispatch_policy_update_is_scoped_to_kael_at_every_ceiling(self):
        routing = self.source / "olympus" / "policies" / "routing.md"
        original = routing.read_text(encoding="utf-8")
        section = renderer.markdown_section(original, "## Adaptive latency-first dispatch", routing)
        marker = "fixture-dispatch-policy-update"
        routing.write_text(original.replace(section, section + "\n\n" + marker, 1), encoding="utf-8")
        kael = self.source / ".opencode" / "agents" / "kael.md"
        outputs = renderer.outputs_for(self.source, "opencode")
        self.assertEqual({path for path, data in outputs.items() if data != self.expected[path]}, {kael})
        header = self.expected[kael].split("\n---\n", 1)[0]
        for ceiling in (1, 10, 20):
            with self.subTest(ceiling=ceiling):
                rendered = renderer.rendered_kael(self.source, ceiling)
                self.assertEqual(rendered.count(marker), 1)
                self.assertEqual(rendered.split("\n---\n", 1)[0], header)

    def test_kovan_contract_is_rendered_from_one_source_for_both_roles(self):
        routing_path = self.source / "olympus" / "policies" / "routing.md"
        contract = renderer.markdown_section(
            routing_path.read_text(encoding="utf-8"), "## Kovan delegation contract", routing_path,
        )
        outputs = renderer.outputs_for(self.source, "opencode")
        for role in ("kael", "kovan"):
            prompt = outputs[self.source / ".opencode" / "agents" / f"{role}.md"]
            self.assertEqual(prompt.count(contract), 1)
        self.assertEqual(renderer.rendered_kael(self.source, 20).count(contract), 1)


if __name__ == "__main__":
    unittest.main()
