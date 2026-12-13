"""Focused Linux regressions for the uv-distributed CLI and shared lifecycle helpers."""

from __future__ import annotations

import json
import sys
import tomllib
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from olympus import (config_apply, global_apply, global_install, models_catalog,
                     package_resources, source_edit, user_config)


class SharedLifecycleHelpers(unittest.TestCase):
    def test_digest_and_canonical_bytes_remain_stable(self):
        for digest in (config_apply._digest, global_apply._digest, global_install._digest):
            self.assertEqual(
                digest(b"abc"),
                "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
            )
        self.assertEqual(
            global_install._canonical({"z": "é", "a": 1}),
            '{"a":1,"z":"é"}\n'.encode("utf-8"),
        )

    def test_duplicate_json_keys_keep_their_original_diagnostics(self):
        for hook, message in (
            (source_edit._json_object_no_duplicates, "duplicate JSON field: x"),
            (user_config._unique_object, "Duplicate key: x"),
            (models_catalog._unique_object, "Duplicate key: x"),
        ):
            with self.subTest(hook=hook.__name__, message=message):
                self.assertEqual(
                    json.loads('{"x":{"y":1}}', object_pairs_hook=hook),
                    {"x": {"y": 1}},
                )
                with self.assertRaises(ValueError) as caught:
                    json.loads('{"nested":{"x":1,"x":2}}', object_pairs_hook=hook)
                self.assertEqual(str(caught.exception), message)


class UvCliDistributionContract(unittest.TestCase):
    def test_project_declares_uv_cli_entrypoint_and_dynamic_version(self):
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual("olympusagents", project["project"]["name"])
        self.assertEqual("olympus.cli:main", project["project"]["scripts"]["olympus"])
        self.assertEqual(["version"], project["project"]["dynamic"])
        self.assertEqual(
            {"file": ".project-version"},
            project["tool"]["setuptools"]["dynamic"]["version"],
        )

    def test_checkout_has_every_bundled_cli_resource_without_materializing_a_copy(self):
        self.assertEqual(ROOT.resolve(), package_resources.source_root())
        self.assertFalse(package_resources.is_materialized_source(ROOT))
        resources = package_resources._BUNDLED_FILES
        self.assertEqual(len(resources), len(set(resources)))
        self.assertFalse([item for item in resources if not (ROOT / item).is_file()])


if __name__ == "__main__":
    unittest.main()
