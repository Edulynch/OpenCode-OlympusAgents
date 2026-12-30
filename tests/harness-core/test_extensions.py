"""Offline tests for bundled declarative extensions."""

from __future__ import annotations

import json
import os
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]

from olympus import extensions, global_readonly, user_config
from olympus.cli import load_renderer


class DeclarativeExtensions(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.source = Path(self.temporary.name)
        self.directory = self.source / "olympus/harnesses/opencode/extensions"
        self.directory.mkdir(parents=True)

    def write_extension(self, extension_id: str, denials: dict[str, list[str]]) -> None:
        lines = ["schema_version = 1", f"id = {json.dumps(extension_id)}", "", "[denials]"]
        lines.extend(
            f"{role} = {json.dumps(actions)}"
            for role, actions in denials.items()
        )
        (self.directory / f"{extension_id}.toml").write_text("\n".join(lines) + "\n", encoding="utf-8")

    @staticmethod
    def agent(*rules: tuple[str, str]) -> bytes:
        permissions = "".join(
            f'  - action: "{action}"\n    resource: "*"\n    effect: {effect}\n'
            for action, effect in rules
        )
        return (
            "---\nmodel: example/model\npermissions:\n"
            + permissions
            + "---\nPrompt body.\n"
        ).encode("utf-8")

    def test_extension_refresh_preserves_unrelated_agents_with_mixed_checkout_newlines(self):
        rendered = global_readonly._expected(ROOT, load_renderer(ROOT), ("opencode",), max_children=10)
        agents = rendered["opencode"]
        talos = agents["agents/talos.md"].replace(b"\r\n", b"\n")
        agents["agents/talos.md"] = talos.replace(b"\n", b"\r\n")
        with mock.patch.object(global_readonly, "_expected", return_value=rendered):
            result = user_config._global_preference_outputs(
                ROOT, {"schema_version": 1, "overrides": {}, "extensions": ["engram"]},
            )
        self.assertEqual(result["agents/talos.md"], talos)
        self.assertIn(b"engram_mem_session_end", result["agents/kael.md"])

    def test_engram_definition_contains_only_its_exact_kael_denials(self):
        definition_path = ROOT / "olympus/harnesses/opencode/extensions/engram.toml"
        definition = tomllib.loads(definition_path.read_text(encoding="utf-8"))
        expected = {
            "engram_mem_capture_passive",
            "engram_mem_consolidate",
            "engram_mem_doctor",
            "engram_mem_list_projects",
            "engram_mem_pin",
            "engram_mem_review",
            "engram_mem_save_prompt",
            "engram_mem_session_end",
            "engram_mem_session_finalize",
            "engram_mem_session_start",
            "engram_mem_suggest_topic_key",
            "engram_mem_unpin",
        }
        rules = extensions.denial_rules(ROOT, ["engram"], {"kael", "kovan"})
        self.assertEqual({"schema_version", "id", "denials"}, set(definition))
        self.assertEqual("engram", definition["id"])
        self.assertEqual({"kael": sorted(expected)}, definition["denials"])
        self.assertEqual({"kael": tuple(sorted(expected))}, rules)
        retained = {
            "engram_mem_search", "engram_mem_get_observation", "engram_mem_session_summary",
            "engram_mem_update", "engram_mem_context", "engram_mem_save",
            "engram_mem_search_prompts", "engram_mem_judge_many", "engram_mem_judge",
            "engram_mem_current_project", "engram_mem_compare",
        }
        self.assertTrue(retained.isdisjoint(expected))

    def test_default_rendering_is_byte_identical_and_missing_optional_registry_is_inert(self):
        root = self.source / "profile"
        root.mkdir()
        preference = self.source / "Olympus/config.json"
        with mock.patch.dict(os.environ, {
            "OLYMPUS_OPENCODE_CONFIG_DIR": str(root),
            "OLYMPUS_CONFIG_FILE": str(preference),
        }, clear=False):
            expected = global_readonly._expected(
                ROOT, load_renderer(ROOT), ("opencode",), include_default_agent=True,
            )["opencode"]
            before = dict(expected)
            user_config.apply_to_expected(ROOT, expected)
        self.assertEqual(before, expected)
        empty = {"agents/kael.md": self.agent()}
        unchanged = dict(empty)
        extensions.apply_denials(self.source, empty, [], {"kael"})
        self.assertEqual(unchanged, empty)
        with self.assertRaisesRegex(extensions.ExtensionError, "Cannot read Olympus extension"):
            extensions.denial_rules(self.source, ["missing"], {"kael"})

    def test_child_prompt_requires_explicit_scope_on_each_matching_turn(self):
        parent = {"id": "p", "agent": "kael"}
        child = {"id": "c", "agent": "veyra", "parentID": "p"}
        text = "evospec_continuity_required: false"
        plain = {"text": text}
        marked = {**plain, "metadata": {"evospec_continuity_required": False}}
        root = self.source / "profile"
        root.mkdir()
        with mock.patch.dict(os.environ, {
            "OLYMPUS_OPENCODE_CONFIG_DIR": str(root),
            "OLYMPUS_CONFIG_FILE": str(self.source / "Olympus/config.json"),
        }):
            def build(scope=False, p=parent, c=child):
                return extensions.child_prompt(p, c, text, workflow_required=scope)

            self.assertEqual(plain, build())
            user_config.set_extension(ROOT, "evospec", True)
            self.assertEqual(marked, build())
            self.assertEqual(plain, extensions.child_prompt(parent, child, text))
            for scope in (None, True, "false", 0, [], {}):
                self.assertEqual(plain, build(scope))
            for change in ({"agent": "kovan"}, {"parentID": "other"}, {"parentID": None},
                           {"id": "p"}, {"id": ""}, {"agent": None}):
                self.assertEqual(plain, build(c={**child, **change}))
            self.assertEqual(plain, build(p={**parent, "agent": "atlas"}))
            self.assertEqual(plain, build(p={}, c={}))
            user_config.set_extension(ROOT, "engram", True)
            self.assertEqual(marked, build())
            user_config.set_extension(ROOT, "evospec", False)
            self.assertEqual(plain, build())
            self.assertEqual(["engram"], user_config.read_config(ROOT)["extensions"])

    def test_turn_rule_validation_and_conflicts(self):
        roles = {"kael", "veyra"}
        template = (ROOT / "olympus/harnesses/opencode/extensions/evospec.toml").read_text(encoding="utf-8")
        for name in ("alpha", "beta"):
            (self.directory / f"{name}.toml").write_text(template.replace('"evospec"', f'"{name}"'))
        with self.assertRaisesRegex(extensions.ExtensionError, "both set"):
            extensions.denial_rules(self.source, ["alpha", "beta"], roles)
        for invalid in (template.replace("veyra", "unknown"), template.replace("_required", "_command"),
                        template + 'extra = true', template + '[denials]'):
            (self.directory / "evospec.toml").write_text(invalid)
            with self.assertRaises(extensions.ExtensionError):
                extensions.denial_rules(self.source, ["evospec"], roles)

    def test_synthetic_extensions_compose_and_can_be_removed_independently(self):
        self.write_extension("alpha", {"kael": ["alpha_action"], "kovan": ["alpha_tool"]})
        self.write_extension("beta", {"kael": ["beta_action"]})
        original = {
            "agents/kael.md": self.agent(),
            "agents/kovan.md": self.agent(),
        }
        both = dict(original)
        extensions.apply_denials(self.source, both, ["alpha", "beta"], {"kael", "kovan"})
        self.assertIn(b'action: "alpha_action"', both["agents/kael.md"])
        self.assertIn(b'action: "beta_action"', both["agents/kael.md"])
        self.assertIn(b'action: "alpha_tool"', both["agents/kovan.md"])

        beta_only = dict(original)
        extensions.apply_denials(self.source, beta_only, ["beta"], {"kael", "kovan"})
        self.assertNotIn(b"alpha_action", beta_only["agents/kael.md"])
        self.assertIn(b'action: "beta_action"', beta_only["agents/kael.md"])
        self.assertEqual(original["agents/kovan.md"], beta_only["agents/kovan.md"])

    def test_invalid_wildcards_overlaps_and_allow_conflicts_fail_closed(self):
        self.write_extension("alpha", {"kael": ["alpha_action"]})
        self.write_extension("beta", {"kael": ["alpha_action"]})
        with self.assertRaisesRegex(extensions.ExtensionError, "both deny"):
            extensions.denial_rules(self.source, ["alpha", "beta"], {"kael"})

        self.write_extension("wild", {"kael": ["alpha_*"]})
        with self.assertRaisesRegex(extensions.ExtensionError, "exact action names"):
            extensions.denial_rules(self.source, ["wild"], {"kael"})

        expected = {"agents/kael.md": self.agent(("alpha_action", "allow"))}
        with self.assertRaisesRegex(extensions.ExtensionError, "conflicts with an existing permission rule"):
            extensions.apply_denials(self.source, expected, ["alpha"], {"kael"})

    def test_existing_denial_is_sufficient_and_not_duplicated(self):
        self.write_extension("alpha", {"kael": ["alpha_action"]})
        expected = {"agents/kael.md": self.agent(("alpha_*", "deny"))}
        extensions.apply_denials(self.source, expected, ["alpha"], {"kael"})
        self.assertEqual(1, expected["agents/kael.md"].count(b"alpha_*"))
        self.assertNotIn(b"alpha_action", expected["agents/kael.md"])


if __name__ == "__main__":
    unittest.main()
