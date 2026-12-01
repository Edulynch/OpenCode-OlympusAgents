"""Static regression checks for multi-repository task authority.

These tests verify the source/generated policy contract and native boundaries.
They do not simulate OpenCode's permission UI or an interactive agent run.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def read(relative: str) -> str:
    """Keep each assertion tied to the files installed by the real renderer."""
    return (ROOT / relative).read_text(encoding="utf-8")


class ScopeContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.kael = read("olympus/harnesses/opencode/agent-prompts/kael.md")
        self.kovan = read("olympus/harnesses/opencode/agent-prompts/kovan.md")
        self.docs = read("docs/DEVELOPMENT.md")

    def test_task_root_is_not_implicitly_olympusagents(self) -> None:
        # An installed Olympus agent must be able to work on the user's project.
        self.assertIn("do not assume that it is the OlympusAgents source checkout", self.kael)
        self.assertIn("The active repository is the verified target of the task", self.docs)
        self.assertNotIn("Master verifies every requested target is within the active repository", self.kael)

    def test_each_source_repository_needs_its_own_scope(self) -> None:
        # A matching relative path in a sibling repository is not the same grant.
        self.assertRegex(
            self.kael,
            r"For each repository receiving source edits, WRITE_SCOPE must be explicit,\s+"
            r"non-empty, relative to that repository's declared canonical root",
        )
        self.assertIn("One repository's WRITE_SCOPE never authorizes another root", self.kael)
        self.assertIn("Do not source-edit another repository", self.kovan)
        self.assertRegex(self.docs, r"a scope for one\s+root cannot grant access to another")

    def test_external_effects_are_separate_and_do_not_override_deny(self) -> None:
        # Temporary fixtures and local hooks need explicit authority of their own.
        self.assertRegex(self.kael, r"(?s)Non-source external operations.*?declared exact target, operation, effect")
        self.assertIn("Native DENY remains final", self.kael)
        self.assertIn("separately assigned non-source external effect", self.kovan)
        self.assertIn("native DENY", self.docs)

    def test_external_directory_ask_does_not_override_project_deny(self) -> None:
        # The project supplies the default ASK; a later role wildcard would
        # downgrade a more-specific DENY supplied by the user or task runtime.
        config = read("olympus/harnesses/opencode/config.jsonc")
        self.assertRegex(
            config,
            r'"action":\s*"external_directory"\s*,\s*'
            r'"resource":\s*"\*"\s*,\s*"effect":\s*"ask"',
        )
        metadata_dir = ROOT / "olympus/harnesses/opencode/agent-metadata"
        for path in sorted(metadata_dir.glob("*.md")):
            with self.subTest(agent=path.stem):
                metadata = path.read_text(encoding="utf-8")
                self.assertNotRegex(metadata, r"(?m)^\s+- action:\s*external_directory\b")

    def test_effect_only_contract_is_disjoint_and_exact(self) -> None:
        for role in ("kael", "kovan"):
            prompts = (
                read(f"olympus/harnesses/opencode/agent-prompts/{role}.md"),
                read(f".opencode/agents/{role}.md"),
            )
            for prompt in prompts:
                with self.subTest(role=role):
                    self.assertIn("TASK_TYPE: EFFECT_ONLY", prompt)
                    self.assertIn("NOT_APPLICABLE (no source-file edits)", prompt)
                    self.assertIn("GIT_SCOPE: NONE", prompt)
                    self.assertIn("EFFECT_SCOPE", prompt)
                    self.assertIn(
                        "neither a source edit nor a Git operation", prompt
                    )
                    self.assertRegex(prompt, r"Do not use\s+placeholders")
                    self.assertIn("otherwise-role-eligible", prompt)
                    self.assertRegex(
                        prompt,
                        r"EFFECT_ONLY does not\s+authorize\s+RENDER_GENERATED_OUTPUTS",
                    )

    def test_effect_only_requires_explicit_scope_bound_grant(self) -> None:
        for role in ("kael", "kovan"):
            prompts = (
                read(f"olympus/harnesses/opencode/agent-prompts/{role}.md"),
                read(f".opencode/agents/{role}.md"),
            )
            for prompt in prompts:
                with self.subTest(role=role):
                    self.assertIn("AUTHORITY_GRANT` is mandatory", prompt)
                    self.assertIn("scope` must exactly equal", prompt)
                    self.assertRegex(prompt, r"(?i)native\s+DENY")
                    self.assertRegex(
                        prompt,
                        r"A missing,\s+ambiguous, or mismatched EFFECT_SCOPE/AUTHORITY_GRANT",
                    )
                    self.assertRegex(
                        prompt,
                        r"source\s+edit or Git operation\s+under EFFECT_ONLY",
                    )

    def test_effect_only_does_not_replace_existing_file_or_git_contracts(self) -> None:
        self.assertIn(
            "TASK_TYPE: FILE_WRITE | GIT_ONLY | MIXED | EFFECT_ONLY", self.kovan
        )
        self.assertIn("For GIT_ONLY, WRITE_SCOPE must be exactly", self.kovan)
        self.assertRegex(
            self.kovan,
            r"MIXED requires both\s+valid WRITE_SCOPE and exact GIT_SCOPE",
        )
        self.assertIn(
            "use the existing FILE_WRITE, GIT_ONLY, or MIXED contract",
            self.kael,
        )
        self.assertIn("EFFECT_ONLY requires its exact EFFECT_SCOPE heading", self.kael)
        self.assertRegex(
            self.kovan,
            r"NATIVE_ASK`\s+authorizes a tool attempt only; it is not evidence",
        )

    def test_compact_ordinary_contract_is_shared_and_rendered_once(self) -> None:
        # Both participants use one canonical definition; no new permission layer.
        routing = read("olympus/policies/routing.md")
        heading = "## Ordinary file-write assignment and continuity"
        self.assertEqual(1, routing.count(heading))
        # The renderer stops at the next Markdown heading.
        policy = routing.split(heading + "\n", 1)[1].split("\n## Coding behavior", 1)[0].strip()
        fields = re.findall(r"(?m)^([A-Z_]+):", policy.split("Only this explicit ordinary form", 1)[0])
        self.assertEqual(
            ["TASK_ID", "TARGET", "OBJECTIVE", "WRITE_SCOPE", "CONSTRAINTS", "ACCEPTANCE"],
            fields,
        )
        for role in ("kael", "kovan"):
            with self.subTest(role=role):
                template = read(f"olympus/harnesses/opencode/agent-prompts/{role}.md")
                generated = read(f".opencode/agents/{role}.md")
                self.assertEqual(1, template.count("{{ordinary_write_policy}}"))
                self.assertEqual(1, generated.count(heading))
                self.assertIn(heading + "\n\n" + policy, generated)
                self.assertNotIn("{{ordinary_write_policy}}", generated)
        self.assertIn("TASK_TYPE to FILE_WRITE and GIT_SCOPE to NONE", policy)
        self.assertIn("No Git mutation", policy)
        self.assertIn("Accept a complete legacy FILE_WRITE contract", policy)
        self.assertRegex(policy, r"add the exact\s+AUTHORITY_GRANT")
        self.assertIn("Use the extended contract for Git", policy)
        self.assertRegex(policy, r"Missing or conflicting\s+scope, ownership or authority")

    def test_assignment_loss_does_not_grant_authority_or_allow_blind_retry(self) -> None:
        routing = read("olympus/policies/routing.md")
        policy = routing.split("## Ordinary file-write assignment and continuity\n", 1)[1]
        policy = policy.split("\n## Coding behavior", 1)[0]
        for required in (
            "compaction summary preserves progress, not",
            "A checkpoint alone cannot prove",
            "ASSIGNMENT_UNAVAILABLE",
            "INVALID_ASSIGNMENT",
            "specific missing/invalid field",
            "terminal result and effects first",
            "same child's native",
            "at most one corrective re-delivery per unchanged task and child",
            "No retry of live, unknown,",
            "never reconstruct a grant from summarized context",
            "including after parent compaction",
            "A partial configuration listing is not evidence of effective",
        ):
            with self.subTest(required=required):
                self.assertIn(required, policy)
        self.assertIn("Preserve the Question and Completion Barriers", policy)
        self.assertIn("not a native continuity PASS", self.docs)

    def test_generated_agents_contain_the_contract(self) -> None:
        # Source edits are only effective after the harness outputs are rendered.
        for role in ("kael", "kovan"):
            canonical = read(f"olympus/harnesses/opencode/agent-prompts/{role}.md")
            generated = read(f".opencode/agents/{role}.md")
            if role == "kael":
                marker = "One repository's WRITE_SCOPE never authorizes another root"
            else:
                marker = "separately assigned non-source external effect"
            self.assertIn(marker, canonical)
            self.assertIn(marker, generated)


if __name__ == "__main__":
    unittest.main()
