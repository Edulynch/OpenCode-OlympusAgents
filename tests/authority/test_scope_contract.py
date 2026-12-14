"""Validate the native external-directory configuration boundary."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


class ScopeContractTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
