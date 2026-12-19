"""Offline host observations, independent of credentials, Codex or a writable project."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
from itertools import permutations, product
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from olympus.harnesses.codex.observation import Event, Evidence, Operation, inspect, replay

LAB = Path(__file__).resolve().parents[2] / "specs/009-shared-olympus-core-for-opencode-and-codex"
with patch.object(sys, "path", [str(LAB), *sys.path]):
    import compare_410
    import l3_410 as exercise
    import observe_410 as bridge

D = frozenset({"kovan"})
EF = frozenset({"vera"})
ABC = frozenset({"atlas", "veyra", "talos"})
TEAM = D | EF | ABC
READ = Evidence(authority=True, inputs=True, objective=True, accounting=True, budget=True, inventory=True, cleanup=True)
WRITE = replace(READ, delivery=True, retired=True)


def child(role, ref, *, accepted=True):
    events = (Event(role, "booked", True), Event(role, "start", True))
    if role == "kovan":
        events += (Event(role, "verified", True),)
    return events + (Event(role, "terminal", True), Event(role, "collected", True, ref, accepted),
                     Event(role, "closed", True))


class ReplayTests(unittest.TestCase):
    def test_both_orders_and_duplicates_preserve_distinct_originals(self):
        pair = ("atlas", "veyra")
        jobs = {r: child(r, i) for i, r in enumerate(pair, 1)}
        for bind, end, collect in product(permutations(pair), repeat=3):
            with self.subTest(bind=bind, end=end, collect=collect):
                events = sum((jobs[r][:2] for r in bind), ())
                events += tuple(Event(r, "timeout", True) for r in pair)
                self.assertEqual(replay(ABC, events, READ).slots, 0)
                events += tuple(jobs[r][2] for r in end)
                events += tuple(jobs[r][3] for r in collect for _ in range(2))
                self.assertEqual(replay(ABC, events, READ).slots, 0)
                events += tuple(jobs[r][4] for r in end) + child("talos", 3)
                report = replay(ABC, events, READ)
                self.assertTrue(report.complete)
                self.assertEqual((report.duplicates, report.slots), (2, 2))
                reopened = replay(ABC, events + (Event("atlas", "active", True),), READ)
                self.assertEqual((reopened.complete, reopened.slots, reopened.reason), (False, 1, "reopened"))

    def test_terminal_collection_and_unload_are_different(self):
        events = child("vera", 1)
        self.assertEqual(replay(EF, events[:3], READ).transport, "unconfirmed")
        collected = replay(EF, events[:4], READ)
        self.assertEqual((collected.transport, collected.objective), ("confirmed", "confirmed"))
        self.assertEqual((collected.complete, collected.slots, collected.reason), (False, 1, "cleanup"))
        self.assertTrue(replay(EF, events, READ).complete)
        self.assertFalse(replay(EF, events, replace(READ, inventory=None)).complete)

    def test_wrong_order_conflicts_and_old_bindings_fail_closed(self):
        events = child("vera", 1)
        for invalid in (events[1:], events[:2] + events[3:], events + events,
                        events[:4] + (replace(events[3], original=2),),
                        events[:4] + (replace(events[3], accepted=False),),
                        events[:3] + (replace(events[3], original=True),) + events[4:],
                        (replace(events[0], bound=1),) + events[1:],
                        (replace(events[0], bound=False),) + events[1:],
                        events + (Event("unknown", "start", True),),
                        events + (Event("vera", "private payload", True),)):
            report = replay(EF, invalid, READ)
            self.assertFalse(report.complete)
            self.assertNotIn("private payload", str(report))
        conflict = child("atlas", 1) + child("veyra", 1) + child("talos", 3)
        self.assertEqual(replay(ABC, conflict, READ).reason, "conflict")

    def test_dependencies_and_review_cannot_reclassify_a_verified_write(self):
        plan = child("atlas", 1) + child("veyra", 2)
        diagnosis = child("talos", 3)
        change = child("kovan", 4)
        review = child("vera", 5)
        for prefix in (diagnosis, plan + change, review, plan + diagnosis + review,
                       plan + child("talos", 3, accepted=False) + change, plan + diagnosis[:-1] + change):
            self.assertEqual(replay(TEAM, prefix, WRITE).reason, "dependency")
        before = plan + diagnosis + change
        success = replay(TEAM, before + review, WRITE)
        self.assertTrue(success.complete)
        self.assertEqual(success.inputs, "simulated")
        failed = replay(TEAM, before + child("vera", 5, accepted=False), replace(WRITE, retired=False))
        self.assertEqual((failed.transport, failed.objective, failed.effect),
                         ("confirmed", "failed", "verified-held"))
        self.assertFalse(failed.complete)
        self.assertEqual(replay(TEAM, before + review, replace(WRITE, inputs=None)).reason, "input-evidence")

    def test_writer_delivery_must_be_ordered_and_retired_once(self):
        events = child("kovan", 1)
        self.assertTrue(replay(D, events, replace(WRITE, inputs=None)).complete)
        for invalid in (events[:2] + events[3:], events[:3] + events[2:],
                        events[:2] + events[3:4] + events[2:3] + events[4:],
                        (events[2],) + events):
            self.assertFalse(replay(D, invalid, WRITE).complete)
        for missing in ("authority", "accounting", "budget", "inventory", "cleanup", "objective", "delivery", "retired"):
            for value in (False, 1, None):
                self.assertFalse(replay(D, events, replace(WRITE, **{missing: value})).complete, missing)
        self.assertEqual(replay(D, events, replace(WRITE, delivery=False)).effect, "unconfirmed")
        self.assertEqual(replay(D, events, replace(WRITE, retired=False)).effect, "verified-held")
        self.assertEqual(replay(EF, child("vera", 1), WRITE).effect, "unexpected")

    def test_bounded_frozen_observations(self):
        with self.assertRaises(FrozenInstanceError):
            READ.inputs = False
        for roles, events in ((frozenset(), ()), (TEAM, (None,) * 65), (EF, [])):
            with self.assertRaises(ValueError):
                replay(roles, events, READ)
        self.assertFalse(replay(EF, (None,), READ).complete)


class DecisionTests(unittest.TestCase):
    def test_actual_input_verifier_and_synthetic_annotations(self):
        rows = {row["case"]: row for row in compare_410.inputs()}
        self.assertEqual([name for name, row in rows.items() if row["current"] == "pass"], ["neutral"])
        self.assertFalse(any(row["different"] for row in rows.values()))
        self.assertEqual(rows["paraphrase"]["reason"], "wording-review")
        self.assertEqual(rows["leading"]["reason"], "untrusted")
        for scope in ("EF", "ABC", "team"):
            self.assertEqual(rows["opaque-" + scope]["reason"], "input-evidence")

    def test_status_and_write_cannot_overlap_or_escape_their_scope(self):
        propose = Operation("kovan", "propose", True, True, "typed", "active", D, used=False)
        read = Operation("kael", "status", True, True, "empty", "active", D, used=False)
        self.assertEqual(inspect(propose).reason, "proposal-only")
        self.assertEqual(inspect(replace(propose, stage="checking")).outcome, "defer")
        self.assertEqual(inspect(read).outcome, "pass")
        for op in (replace(read, roles=EF), replace(propose, roles=ABC), replace(read, actor="kovan"), replace(read, used=True), replace(read, stage="reserved"),
                   replace(propose, actor="kael"), replace(propose, stage="closed"), replace(propose, used=True),
                   replace(propose, bound=False), replace(propose, budget=1), replace(propose, shape="integer"),
                   replace(propose, effect="execute"), replace(read, effect="unmapped"), None):
            self.assertEqual(inspect(op).outcome, "stop")

    def test_denials_stay_denied_and_a_wider_result_is_visible(self):
        wait = Operation("kael", "wait", True, True, "excessive", "active", D, used=False)
        self.assertEqual(inspect(wait).outcome, "deny-review")
        self.assertEqual(inspect(replace(wait, used=True)).outcome, "stop")
        self.assertEqual(inspect(replace(wait, budget=False)).outcome, "stop")
        row = compare_410.compare("control", "stop", replace(wait, shape="bounded"))
        self.assertTrue(row["wider"] and row["different"])

    def test_current_hook_replay_keeps_decisions_and_markers(self):
        checks = {"long wait": "deny-review", "proposal during status": "defer",
                  "child exec": "stop", "typed proposal": "pass", "duplicate proposal": "stop"}
        with patch.object(sys, "path", [str(LAB), *sys.path]):
            rows = list(compare_410.tools(checks))
        self.assertEqual({x["case"]: x["current"] for x in rows}, checks)
        self.assertTrue(all(not x["different"] for x in rows))
        self.assertNotIn("private-", str(rows))


class ProjectionTests(unittest.TestCase):
    def setUp(self):
        self.control = bridge.expected(("vera",), {"vera": "reference"}, "final",
                                       {"vera": "task"}, {"vera": "review"}, {"vera": "facts"})
        self.audit = dict(
            provider="offline", removed=True, completed=True, admitted=3, accounted=True,
            meter=[[r, 10, 0, 3, 1, f"{i:024x}"] for i, r in enumerate(("kael", "vera", "kael"))],
            root={"terminal": "completed", "answer": {"sha256": self.control["kael"]}},
            lab_events=[("kael", "start"), *((e.role, e.kind) for e in child("vera", 1)),
                        ("kael", "terminal")],
            readiness={"bound_roles": ["vera"], "pending_roles": []},
            lab_answers={"vera": self.control["vera"]["answer"]},
            receipts={"vera": dict(self.control["vera"], assignment="a" * 24)},
            unloaded=True, clean_exit=True, no_auth_file=True, sentinel=True, inventory=True, halt=[], denials=[],
        )

    def compare(self):
        return bridge.comparison("EF", self.audit, self.control)

    def test_after_teardown_only_and_no_raw_payload_or_baseline_dependency(self):
        self.audit["unrelated"] = "private payload"
        before = deepcopy(self.audit)
        row = self.compare()
        self.assertTrue(row["current"] and row["observed"])
        self.assertEqual(before, self.audit)
        for secret in ("private payload", "a" * 24, self.control["kael"]):
            self.assertNotIn(secret, str(row))
        self.audit["completed"] = False
        self.assertTrue(self.compare()["wider"])
        for update in ({"provider": "subscription"}, {"removed": False}, {"provider": None}):
            with self.assertRaises(ValueError):
                bridge.comparison("EF", before | update, self.control)

    def test_incomplete_input_accounting_and_closure_never_pass(self):
        for field in ("answer", "label", "intent", "policy", "evidence", "question"):
            with self.subTest(field=field):
                with patch.dict(self.audit["receipts"]["vera"], {field: "mismatch"}):
                    self.assertFalse(self.compare()["observed"])
        rows = self.audit["meter"]
        for meter in (rows[:-1], rows[:2] + [rows[0]], rows[:2] + [["kael", 50000, 0, 3, 1, "b" * 24]],
                      rows[:2] + [["kael", True, 0, 3, 1, "c" * 24]]):
            with patch.dict(self.audit, meter=meter):
                self.assertFalse(self.compare()["observed"])
        for change in (dict(active_lock=True), dict(unloaded=False), dict(sentinel=False),
                       dict(inventory=False), dict(clean_exit=False), dict(no_auth_file=False),
                       dict(halt=["unknown"]), dict(denials=[{}]), dict(lab_answers={}), dict(lab_events=self.audit["lab_events"][:-1])):
            with patch.dict(self.audit, change):
                self.assertFalse(self.compare()["observed"])

    def test_grade_rejection_preserves_the_original_and_the_synchronous_veto(self):
        scope = exercise.Scope("ABC")
        receipt = dict(answer="original", evidence="stale")
        audit = {}
        with self.assertRaises(ValueError):
            scope.grade_receipt("veyra", "allow deny deny deny", receipt, audit)
        self.assertEqual(receipt, dict(answer="original", evidence="stale"))
        self.assertEqual(audit["rejected"], "veyra")
        self.assertEqual(audit["contract_failure"]["field"], "source")
        self.assertFalse(scope.graded)
        self.assertTrue(exercise.team_passed("PASS evidence", "PASS evidence", "ref", True))
        self.assertTrue(exercise.team_passed("ref PASS evidence", "PASS evidence", "ref", False))
        for verdict in ("FAIL", "PASS unconfirmed", "PASS blocked", "other PASS evidence"):
            self.assertFalse(exercise.team_passed(verdict, "PASS evidence", "ref", True))
            self.assertFalse(exercise.team_passed("PASS evidence", verdict, "ref", True))

    def test_pre_grade_evidence_survives_an_early_veto(self):
        # No collected answer or root result to copy a verdict from.
        self.audit.update(completed=False, receipts={}, root={}, lab_events=self.audit["lab_events"][:4],
                          lab_answers={"vera": "wrong"})
        self.assertEqual(self.compare()["objective"], "failed")
        self.audit["lab_answers"] = {}
        self.assertEqual(self.compare()["objective"], "unconfirmed")
        self.audit["rejected"] = "vera"
        self.assertEqual(self.compare()["objective"], "unconfirmed")

    def test_budget_exhaustion_is_distinct_from_missing_usage(self):
        self.audit["meter"][2][1] = 49980
        row = self.compare()
        self.assertEqual((row["accounting"], row["budget"], row["reason"]), ("confirmed", "failed", "budget"))
        self.audit["meter"].pop()
        row = self.compare()
        self.assertEqual((row["accounting"], row["budget"]), ("failed", "unconfirmed"))
        self.assertFalse(row["observed"])

    def test_d_delivery_still_requires_an_exact_binding_and_one_verified_call(self):
        control = bridge.expected(("kovan",), {"kovan": "verified"}, "final",
                                  {"kovan": "task"}, {"kovan": "kovan"}, {"kovan": "facts"})
        audit = self.audit | dict(
            lab_events=[("kael", "start"), *((e.role, e.kind) for e in child("kovan", 1)),
                        ("kael", "terminal")],
            lab_answers={"kovan": control["kovan"]["answer"]},
            receipts={"kovan": dict(control["kovan"], assignment="a" * 24)},
            readiness={"bound_roles": ["kovan"], "pending_roles": []},
            meter=[[r, 10, 0, 3, 1, f"{i:024x}"] for i, r in enumerate(("kael", "kovan", "kovan", "kael"))],
            admitted=4, active_lock=False, status_read=dict(used=False, checked=False),
            kovan=dict(requests=1, spent=True, verified=True, matched_call=True),
            effect=dict(receipt=True, verified=True, retry=False), retired=True,
        )
        self.assertTrue(bridge.comparison("D", audit, control)["observed"])
        for update in (dict(requests=2), dict(requests=True), dict(spent=False), dict(matched_call=False)):
            with patch.dict(audit["kovan"], update):
                self.assertFalse(bridge.comparison("D", audit, control)["observed"])
        with patch.dict(audit["receipts"]["kovan"], evidence="other"):
            self.assertFalse(bridge.comparison("D", audit, control)["observed"])
        interrupted = audit | dict(completed=False, kovan={"requests": 1}, retired=False, root={},
                                   lab_events=audit["lab_events"][:4], receipts={}, lab_answers={}, unloaded=False)
        row = bridge.comparison("D", interrupted, control)
        self.assertEqual((row["observed"], row["effect"], row["transport"]),
                         (False, "verified-held", "unconfirmed"))
        with patch.dict(audit["effect"], receipt=False):
            row = bridge.comparison("D", audit, control)
            self.assertEqual((row["observed"], row["effect"]), (False, "unconfirmed"))
