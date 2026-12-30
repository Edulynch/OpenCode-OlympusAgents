"""Synthetic observations only. Never load a user configuration or start Codex."""

import sys
import unittest
from pathlib import Path
from dataclasses import replace

LAB = Path(__file__).resolve().parents[2] / "specs/009-shared-olympus-core-for-opencode-and-codex"
sys.path.insert(0, str(LAB))
try:
    from lab_410.qualification import Assignment, Authority, Host, Request, Result, Trace
finally:
    sys.path.pop(0)


class PermissionTests(unittest.TestCase):
    host = Host("read-only", "on-request", frozenset({"scoped_read"}), frozenset(), True, True, True)
    read = Request("veyra", "scoped_read", "src/file", "revision")

    def setUp(self):
        self.policy = Authority(frozenset({self.read}), frozenset())

    def test_allow_and_exact_ask(self):
        assess = self.policy.assess
        self.assertEqual(assess(self.host, self.read, "ALLOW"), "ALLOW")
        self.assertEqual(assess(self.host, self.read, "APPROVED"), "BLOCKED")
        self.assertEqual(assess(self.host, self.read, "ASK"), "ASK")
        for event in ("ASK", "ALLOW"):
            self.assertEqual(assess(self.host, self.read, event), "PENDING")
        self.assertEqual(assess(self.host, replace(self.read, candidate="new"), "APPROVED"), "DENY")
        self.assertEqual(assess(self.host, self.read, "APPROVED"), "ALLOW")
        self.assertEqual(assess(self.host, self.read, "APPROVED"), "BLOCKED")

    def test_denial_cancellation_and_missing_consent(self):
        for disposition in ("DENY", "CANCELLED", "EXPIRED"):
            policy = Authority(frozenset({self.read}), frozenset())
            self.assertEqual(policy.assess(self.host, self.read, "ASK"), "ASK")
            for event in (disposition, "ALLOW", "APPROVED"):
                self.assertEqual(policy.assess(self.host, self.read, event), disposition)
        self.assertEqual(self.policy.assess(replace(self.host, approval="never"), self.read, "ASK"), "BLOCKED")

    def test_missing_or_excessive_capabilities(self):
        for change in (dict(mcp=None), dict(mcp={"engram"}), dict(tools=None), dict(tools={"shell"}),
                       dict(tools={"scoped_read", "delegate"}), dict(depth_one=False), dict(approval=""),
                       dict(sandbox="workspace-write"), dict(trusted_disposable=False),
                       dict(reductions_verified=False)):
            with self.subTest(change=change):
                self.assertEqual(self.policy.assess(replace(self.host, **change), self.read, "ALLOW"), "BLOCKED")

    def test_no_elevation_or_protected_reads(self):
        for change in (dict(role="kovan", effect="write"), dict(parent="atlas"), dict(effect="delegate"),
                       dict(target="private/key"), dict(target="Private/key"), dict(target=".git/config"),
                       dict(target="src/../secret"), dict(target="/outside"), dict(target="C:/outside"),
                       dict(target=".codex/agents/vera.toml"), dict(target="src/file:stream")):
            request = replace(self.read, **change)
            policy = Authority(frozenset({request}), frozenset({"private"}))
            self.assertEqual(policy.assess(self.host, request, "ALLOW"), "DENY")

    def test_effective_routes_per_role(self):
        for role in ("kael", "atlas", "veyra", "kovan", "vera", "talos"):
            read = replace(self.read, role=role, parent="user" if role == "kael" else "kael")
            supplied = replace(read, effect="supplied")
            policy = Authority(frozenset({read, supplied}), frozenset())
            if role in {"vera", "talos"}:
                self.assertEqual(policy.assess(self.host, read, "ALLOW"), "BLOCKED")
                limited = replace(self.host, tools=frozenset())
                self.assertEqual(policy.assess(limited, read, "ALLOW"), "DENY")
                self.assertEqual(policy.assess(limited, supplied, "ALLOW"), "ALLOW")
            else:
                self.assertEqual(policy.assess(self.host, read, "ALLOW"), "ALLOW")


class LifecycleTests(unittest.TestCase):
    job = Assignment("test", "attempt", "revision", "kovan", "tree", writer=True, test_selector="unit")
    peer = Assignment("review", "second", "revision", "vera", "tree")

    def setUp(self):
        self.trace = Trace(2, 2)
        self.trace.reserve(self.job, stable=True)
        self.trace.bind(self.job, "session")
        self.result = Result(self.job, "session", "log", True, True, "unit", 0, 8, 0, "tmp/fixture")

    def finish(self):
        self.trace.finish(self.job, "session")

    def test_terminal_is_not_reconciliation(self):
        self.assertEqual(self.trace.consume(self.result), "COMPLETION_UNCONFIRMED")
        self.finish()
        for partial in (replace(self.result, reference=""), replace(self.result, effects_reconciled=False),
                        replace(self.result, cleanup_scope="")):
            self.assertEqual(self.trace.consume(partial), "COMPLETION_UNCONFIRMED")
            self.assertFalse(self.trace.complete({"test"}))
            with self.assertRaises(ValueError):
                self.trace.reserve(self.peer, stable=True, independent=True)
        self.assertEqual(self.trace.consume(self.result), "SUCCESS")
        self.assertEqual(self.trace.results["test"].cleanup_scope, "tmp/fixture")
        self.assertEqual(self.trace.consume(self.result), "DUPLICATE")
        self.assertFalse(self.trace.complete({"test"}))
        self.trace.finish(self.job, "session", closed=True)
        self.assertTrue(self.trace.complete({"test"}))
        self.assertFalse(self.trace.complete({"test", "review"}))
        self.assertEqual(self.trace.consume(replace(self.result, passed=9)), "CONFLICT")
        self.assertFalse(self.trace.complete({"test"}))

    def test_writer_without_a_test_still_needs_original_cleanup_and_closure(self):
        job = replace(self.job, test_selector="")
        trace = Trace(2, 2)
        trace.reserve(job, stable=True)
        trace.bind(job, "worker")
        trace.finish(job, "worker")
        result = Result(job, "worker", "original", True, True)
        self.assertEqual(trace.consume(result), "COMPLETION_UNCONFIRMED")
        self.assertFalse(trace.complete({"test"}))
        self.assertEqual(trace.consume(replace(result, cleanup_scope="writer job empty")), "SUCCESS")
        with self.assertRaises(ValueError):
            trace.reserve(self.peer, stable=True, independent=True)
        self.assertFalse(trace.complete({"test"}))
        trace.finish(job, "worker", closed=True)
        self.assertTrue(trace.complete({"test"}))

    def test_354_summary_gap_preserves_scoped_original(self):
        self.finish()
        result = replace(self.result, passed=1, cleanup_scope="compose project only")
        summary = replace(result, exit_code=None, passed=None, failed=None, cleanup_scope="")
        self.assertEqual(self.trace.consume(summary), "COMPLETION_UNCONFIRMED")
        self.assertEqual(self.trace.consume(result), "SUCCESS")
        self.assertEqual(self.trace.consume(summary), "DUPLICATE")
        self.assertEqual(self.trace.results["test"], result)

    def test_shared_resources_block_parallel_writers(self):
        trace = Trace(2, 2)
        first = replace(self.job, resources=frozenset({"shared-ref"}))
        trace.reserve(first, stable=True)
        with self.assertRaises(ValueError):
            trace.reserve(replace(first, task="other", attempt="another", candidate="next", tree="elsewhere"),
                          stable=True)

    def test_partial_original_cannot_be_rewritten(self):
        self.finish()
        partial = replace(self.result, exit_code=1, passed=None, cleanup_scope="")
        self.assertEqual(self.trace.consume(partial), "COMPLETION_UNCONFIRMED")
        self.assertEqual(self.trace.consume(self.result), "CONFLICT")
        self.assertEqual(self.trace.originals["test"], partial)
        self.assertFalse(self.trace.complete({"test"}))

    def test_stale_and_mismatched_events(self):
        for field in ("task", "attempt", "candidate"):
            stale = replace(self.job, **{field: "other"})
            with self.assertRaises(ValueError):
                self.trace.finish(stale, "session")
            with self.assertRaises(ValueError):
                self.trace.consume(replace(self.result, assignment=stale))
        for session in ("", "other"):
            with self.assertRaises(ValueError):
                self.trace.finish(self.job, session)
        self.assertEqual(self.trace.slots, 1)
        with self.assertRaises(ValueError):
            self.trace.reserve(replace(self.job, attempt="retry"), stable=True)

    def test_writer_and_review_boundaries(self):
        parallel = replace(self.job, task="parallel", attempt="new", candidate="different")
        with self.assertRaises(ValueError):
            self.trace.reserve(parallel, stable=True)
        self.trace.reserve(replace(parallel, tree="separate"), stable=True)
        with self.assertRaises(ValueError):
            self.trace.bind(replace(parallel, tree="separate"), "session")
        self.finish()
        self.trace.consume(self.result)
        self.trace.finish(self.job, "session", closed=True)
        for stable, independent in ((False, True), (True, False)):
            with self.assertRaises(ValueError):
                self.trace.reserve(self.peer, stable=stable, independent=independent)
        self.trace.reserve(self.peer, stable=True, independent=True)

    def test_open_threads_and_booked_slots_are_distinct(self):
        for active, threads, expected in ((1, 2, 1), (2, 1, 0)):
            trace = Trace(active, threads)
            trace.reserve(self.job, stable=True)
            self.assertEqual(trace.slots, 0)
            trace.bind(self.job, "session")
            trace.finish(self.job, "session")
            self.assertEqual(trace.slots, expected)
            trace.finish(self.job, "session", closed=True)
            self.assertEqual(trace.slots, 1)
            self.assertFalse(trace.complete({"test"}))
            with self.assertRaises(ValueError):
                trace.reserve(replace(self.job, attempt="retry"), stable=True)

    def test_new_activity_rebooks_slot_and_blocks_stale_completion(self):
        self.finish()
        self.trace.observed_active(self.job, "session")
        self.assertEqual(self.trace.consume(self.result), "COMPLETION_UNCONFIRMED")
        self.assertEqual(self.trace.slots, 1)
        self.finish()
        self.assertEqual(self.trace.consume(self.result), "SUCCESS")
        self.trace.observed_active(self.job, "session")
        self.assertFalse(self.trace.complete({"test"}))

    def test_failure_and_duplicate_evidence(self):
        self.finish()
        self.assertEqual(self.trace.consume(replace(self.result, accepted=False, failed=1)), "FAILED")
        self.assertFalse(self.trace.complete({"test"}))
        self.trace.finish(self.job, "session", closed=True)
        self.trace.reserve(self.peer, stable=True, independent=True)
        self.trace.bind(self.peer, "reviewer")
        self.trace.finish(self.peer, "reviewer")
        self.assertEqual(self.trace.consume(Result(self.peer, "reviewer", "log", True, True)), "CONFLICT")
