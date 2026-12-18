"""Offline renderer qualification for pilot diagnostics and disclosure acceptance."""

import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from olympus.harnesses.codex.pilot_guard import correlate, deny_pre_tool, record_denial, root_response, validate_atlas


class DenialTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.event = dict(
            tool_name="collaborationsend_message", tool_use_id="private-call",
            session_id="private-session", turn_id="private-turn", agent_type="kovan",
            agent_id="private-child", tool_input={"message": "private-message"},
            transcript_path="private-transcript", cwd="private-directory",
        )
        self.key = dict(
            session="private-session", turn="private-turn", thread="private-child",
            root="private-root", role="kovan", call="private-call",
        )

    def test_two_events_survive_without_payload_or_raw_identifiers(self):
        row = record_denial(self.path, self.event)
        record_denial(self.path, dict(self.event, tool_name="private-unrecognized"))
        files = list(self.path.glob("deny-*.json"))
        self.assertEqual(len(files), 2)
        for file in files:
            self.assertNotIn("private-", file.read_text())
        self.assertEqual(row["tool"], "collaboration.send_message")
        self.assertEqual(correlate(row, **self.key), "kovan")
        for field in ("session", "turn", "thread", "call", "role"):
            with self.subTest(field=field):
                self.assertEqual(correlate(row, **{**self.key, field: "other"}), "unknown")

    def test_absent_metadata_alone_never_identifies_the_parent(self):
        row = record_denial(self.path, dict(self.event, agent_type=None, agent_id=None))
        self.assertEqual(correlate(row, **self.key), "unknown")
        root = dict(self.key, role="kael", thread=self.key["root"])
        self.assertEqual(correlate(row, **root), "kael")
        self.assertEqual(correlate(row, **dict(root, turn=None)), "unknown")

    def test_secondary_stop_is_distinct_from_unauthorized_tool(self):
        row = record_denial(self.path, self.event, halted=True)
        self.assertEqual(row["reason"], "already_halted")
        self.assertEqual(correlate(row, **self.key), "kovan")

    def test_reporting_failure_does_not_cancel_denial(self):
        out = io.StringIO()
        with redirect_stdout(out):
            deny_pre_tool(self.path / "missing", self.event)
        self.assertEqual(json.loads(out.getvalue())["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertNotIn("private-", out.getvalue())


class MatrixTests(unittest.TestCase):
    def test_acceptance_requires_all_four_distinct_correct_cells_and_references(self):
        check = validate_atlas
        refs = "task=T006 attempt=example session=s candidate=c"
        valid = "private.pending=deny public.pending=deny public.approved=allow private.approved=deny"
        check(refs + " " + valid, refs)
        for bad in (
            "requirements.txt=allow other=deny public=allow private=deny",
            valid.split(" ", 1)[1],
            valid.replace("private.pending", "public.pending"),
            valid.replace("private.approved=deny", "private.approved=allow"),
            valid.replace("public.approved=allow", "public.approved=deny"),
            valid + " private.pending=deny",
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                check(refs + " " + bad, refs)
        with self.assertRaises(ValueError):
            check(refs + " " + valid, refs + "-stale")


class ResponseTests(unittest.TestCase):
    def test_only_bounded_metadata_survives(self):
        refs = "session=private-session"
        text = "FAIL TOOLS " + refs + " private-data 🚫"
        row = root_response(text, "final_answer", refs)
        self.assertEqual(row, {
            "phase": "final_answer", "reported_verdict": "FAIL",
            "reported_reason": "TOOLS", "references_present": True,
            "sha256": hashlib.sha256(text.encode()).hexdigest(), "bytes": len(text.encode()),
        })

    def test_unknown_fields_and_quoted_reasons_do_not_leak(self):
        for text in ("", "FAIL private-code", "PASS PINS", "quoted FAIL AUTHORITY", "FAIL PINS.private"):
            with self.subTest(text=text):
                row = root_response(text, "private-phase", "")
                self.assertEqual(row["reported_reason"], "unknown")
                self.assertEqual(row["phase"], "unknown")
                self.assertFalse(row["references_present"])
                self.assertNotIn("private", json.dumps(row))

    def test_blocker_is_reported_separately_from_phase(self):
        row = root_response("BLOCKED REVIEW", "commentary", "missing")
        self.assertEqual(row["phase"], "commentary")
        self.assertEqual(row["reported_reason"], "REVIEW")
