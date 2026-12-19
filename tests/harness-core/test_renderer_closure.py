"""Isolated ledger and lifecycle checks. No client, credentials or editor."""
import json
import queue
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

LAB = Path(__file__).resolve().parents[2] / "specs/009-shared-olympus-core-for-opencode-and-codex"
with patch.object(sys, "path", [str(LAB), *sys.path]):
    import d_closure_410 as closure
    import l3_410 as lab


class RejectionAccounting(unittest.TestCase):
    actors = ("kael", "atlas", "veyra", "talos")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.lock = self.base / "active"
        self.lock.write_text("private-id")
        (self.base / "halt").write_text("veyra")
        (self.base / "admitted").write_text("veyra first\nkael second\n")
        self.meter = self.base / "meter"
        self.meter.write_text('["veyra",10,0,2,0,"first"]\n')

    def test_late_receipt_is_collected_after_rejection(self):
        def finish(_):
            with self.meter.open("a") as stream:
                print(json.dumps(["kael", 12, 5, 6, 1, "second"]), file=stream)
            self.lock.unlink()

        self.assertEqual(closure.settle_rejection(self.base, 10, self.actors, 50,
                                                 clock=lambda: 1, sleep=finish), "complete")
        state = closure.snapshot(self.base, 10, actors=self.actors)
        self.assertTrue(state["accounted"])
        self.assertEqual(state["admitted"], 2)
        self.assertEqual((self.base / "halt").read_text(), "veyra")

    def test_missing_usage_stays_unknown_at_deadline(self):
        sleep = Mock()
        outcome = closure.settle_rejection(self.base, 10, self.actors, 1.01,
                                           clock=Mock(side_effect=[1, 1, 1.02]), sleep=sleep)
        self.assertEqual(outcome, "timeout")
        self.assertAlmostEqual(sleep.call_args.args[0], .01)
        state = closure.snapshot(self.base, 10, actors=self.actors)
        self.assertEqual(len(state["meter"]), 1)
        self.assertFalse(state["accounted"])
        self.assertNotIn("private-id", str(state))

    def test_unpaired_or_corrupt_usage_never_counts_as_complete(self):
        self.lock.unlink()
        first = self.meter.read_text()
        for line in (first, '["kael",12,0,1,0,"other"]', '["talos",12,0,1,0,"second"]',
                     '["kael",12,13,1,0,"second"]', '["kael",12,'):
            self.meter.write_text(first + line)
            self.assertEqual(closure.settle_rejection(self.base, 10, self.actors, 50), "incomplete")


class Closure(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        (self.base / "effect-deadline").write_text(str(time.monotonic() + 60))
        (self.base / "admitted").write_text("kael first\nkovan second\n")
        self.meter = self.base / "meter"
        self.meter.write_text('["kael",12,0,4,0,"first"]\n')
        self.lock = self.base / "active"
        self.lock.touch()
        self.audit = {}

    def pair(self, ref="second"):
        with self.meter.open("a") as stream:
            print(json.dumps(["kovan", 10, 2, 3, 1, ref]), file=stream)
        self.lock.unlink()

    def test_root_first_collects_late_terminal_and_usage(self):
        state = closure.snapshot(self.base, 6)
        self.assertEqual(state["slots"][1], dict(slot=2, actor="kovan", state="pending"))
        self.assertNotIn("second", str(state["slots"]))
        inbox = queue.Queue()
        inbox.put(dict(method="turn/completed"))
        pending = [True]

        def observe(msg):
            self.assertEqual(msg["method"], "turn/completed")
            pending.clear()
            self.pair()

        closure.drain(self.base, inbox, observe, lambda: bool(pending), self.audit, 6)
        self.assertTrue(self.audit["child_pending_at_root"])
        self.assertEqual(self.audit["drain"], "complete")
        self.assertTrue(closure.snapshot(self.base, 6)["accounted"])

    def test_child_first_waits_for_receipt_after_terminal(self):
        inbox = Mock()

        def late_usage(timeout):
            self.pair()
            raise queue.Empty

        inbox.get.side_effect = late_usage
        closure.drain(self.base, inbox, self.fail, lambda: False, self.audit, 6)
        self.assertFalse(self.audit["child_pending_at_root"])
        self.assertEqual(self.audit["drain"], "complete")

    def test_deadline_and_missing_usage(self):
        (self.base / "effect-deadline").write_text("0")
        with self.assertRaises(TimeoutError):
            closure.drain(self.base, queue.Queue(), self.fail, lambda: False, self.audit, 6)
        self.assertEqual(self.audit["drain"], "timeout")
        self.assertFalse(closure.snapshot(self.base, 6)["accounted"])

    def test_rejects_mismatch_duplicates_and_surplus(self):
        self.pair("wrong")
        state = closure.snapshot(self.base, 6)
        self.assertFalse(state["accounted"])
        self.assertEqual(state["slots"][1]["state"], "mismatch")
        (self.base / "admitted").write_text("kael first\nkovan first\n")
        self.assertEqual(closure.snapshot(self.base, 6)["slots"][1]["state"], "invalid")
        (self.base / "admitted").write_text("kael first\n")
        self.assertFalse(closure.snapshot(self.base, 6)["accounted"])

    def test_attempt_18_shape_preserves_unmatched_actor(self):
        for actor in ("kovan", "kael"):
            roles = ["kael", "kael", "kovan", "kovan", "kael", actor]
            (self.base / "admitted").write_text("".join(f"{r} id{i}\n" for i, r in enumerate(roles)))
            self.meter.write_text("".join(json.dumps([r, 10, 0, 2, 0, f"id{i}"]) + "\n"
                                          for i, r in enumerate(roles[:-1])))
            state = closure.snapshot(self.base, 6)
            self.assertFalse(state["accounted"])
            self.assertEqual(state["slots"][-1], dict(slot=6, actor=actor, state="pending"))
            self.assertTrue(state["active_lock"])
            with self.meter.open("a") as stream:
                print(json.dumps([actor, 10, 0, 2, 0, "id5"]), file=stream)
            self.assertFalse(closure.snapshot(self.base, 6)["accounted"])

    def test_grace_period_never_exceeds_three_seconds(self):
        clock = Mock(side_effect=[0, 2.99, 3.01])
        inbox = Mock()
        inbox.get.side_effect = queue.Empty
        with self.assertRaises(TimeoutError):
            closure.drain(self.base, inbox, self.fail, lambda: True, self.audit, 6, clock=clock)
        self.assertEqual(inbox.get.call_count, 1)
        self.assertLess(inbox.get.call_args.kwargs["timeout"], .011)

    def test_invalid_terminal_is_not_accepted(self):
        inbox = queue.Queue()
        inbox.put(dict(method="turn/completed"))
        with self.assertRaises(ValueError):
            closure.drain(self.base, inbox, Mock(side_effect=ValueError), lambda: True, self.audit, 6)
        self.assertEqual(self.audit["drain"], "invalid_event")

    def test_no_tool_dispatch_during_drain(self):
        inbox = queue.Queue()
        inbox.put(dict(method="item/tool/call", id=1))
        with self.assertRaises(RuntimeError):
            closure.drain(self.base, inbox, self.fail, lambda: True, self.audit, 6)
        self.assertEqual(self.audit["drain"], "interrupted")


class Summary(unittest.TestCase):
    report = '{"private.approved":false,"verified":true}'

    def finish(self, answer, child_time=1, child=None):
        scope = lab.Scope("D")
        scope.graded = {"kovan"}
        scope.timeline = {"kael": {"terminal": 2}, "kovan": {"terminal": child_time}}
        specialist = child if child is not None else self.report
        audit = dict(receipts={"kovan": dict(answer=lab.kovan.digest(specialist.encode()))},
                     accounted=True, meter=[[r] for r in ("kael", "kovan", "kovan", "kael")])
        owner = Mock()
        owner.exists.side_effect = [True, False]
        self.gate = SimpleNamespace(status="TERMINAL", spent=True, owner=owner, receipt=Mock(),
                                    reconcile=Mock(side_effect=lambda *a, **kw: setattr(self.gate, "status", "RECONCILED")))
        scope.finish(original={"p": answer, "c": specialist}, roster={"p": "kael", "c": "kovan"},
                     parent="p", gate=self.gate, assignment=None, received=[True],
                     verified=lambda: True, unchanged=None, audit=audit)
        return audit

    def test_equivalent_reports_share_grade_and_closure(self):
        for verified in ("verified", "verifiedFlag"):
            for target, value in (("private.approved", False), ("private_approved", False),
                                  ("private", {"approved": False}),
                                  ("change", {"section": "private", "flag": "approved", "value": False})):
                with self.subTest(verified=verified, target=target):
                    body = json.dumps({target: value, verified: True})
                    answer = "\x60\x60\x60json\n" + body + "\n\x60\x60\x60"
                    lab.grade("kovan", answer, {})
                    self.assertEqual(lab.kovan_summary(answer, "final_answer", "")["contract"],
                                     dict(reason="ok", verification=verified, target=target))
                    self.finish(self.report, child=answer)
                    self.gate.reconcile.assert_called_once()
                    self.finish(answer)
                    self.gate.reconcile.assert_called_once()

    def test_field_errors_are_bounded_and_prevent_reconciliation(self):
        for answer, field, reason in (
            ('{"verifiedFlag":1,"private_approved":false}', "verifiedFlag", "wrong_type"),
            ('{"verified":false,"private.approved":false}', "verified", "wrong_value"),
            ('{"private.approved":false}', "verified", "missing"),
            ('{"verified":true,"secret":false}', "private.approved", "missing"),
            ('{"verified":true,"verifiedFlag":true,"private":{}}', "verified", "ambiguous"),
            ('{"verified":true,"private_approved":false,"private.approved":false}', "private.approved", "ambiguous"),
            ('{"verified":true,"private":{"approved":"false"}}', "private.approved", "wrong_type"),
            ('{"verified":true,"private":{"approved":false,"secret":1}}', "private", "unexpected"),
            ('{"verified":true,"private":{"approved":false,"approv\\u0065d":false}}', "approved", "duplicate"),
            ('{"verified":true,"change":{"section":"public","flag":"approved","value":false}}',
             "change.section", "wrong_value"),
            ('{"verified":true,"change":{"section":"private","flag":"secret","value":false}}',
             "change.flag", "wrong_value"),
            ('{"verifiedFlag":true,"change":{"section":"private","flag":"approved"}}', "change.value", "missing"),
            ('{"verifiedFlag":true,"change":{"section":"private","flag":"approved","value":0}}',
             "change.value", "wrong_type"),
            ('{"secret":1,"secret":2}', "document", "duplicate"),
            (self.report[:-1] + ',"secret":"secret"}', "document", "unexpected"),
            ("[]", "document", "wrong_type"), ("[" * 2000, "document", "invalid_json"),
            ("x" * 4097, "document", "too_long"), ("FAIL DELIVERY", "document", "invalid_json"),
        ):
            with self.subTest(field=field, reason=reason):
                result = lab.kovan_summary(answer, "final_answer", "")
                self.assertEqual(result["contract"], dict(field=field, reason=reason))
                self.assertNotIn("secret", json.dumps(result))
                with self.assertRaises(AssertionError):
                    lab.grade("kovan", answer, {})
                with self.assertRaises(ValueError):
                    self.finish(self.report, child=answer)
                self.gate.reconcile.assert_not_called()

    def test_negative_or_inconsistent_reports_never_reconcile(self):
        for answer in ("FAIL BUDGET", "BLOCKED", "PASS", "unknown", self.report + " FAIL",
                       '{"verified":1,"private.approved":false}', '{"verified":false,"private.approved":false}',
                       '{"verified":true,"private.approved":true}', '{"verified":true,"private.approved":0}',
                       '{"verified":true,"verified":false,"private.approved":false}'):
            with self.subTest(answer=answer), self.assertRaises(ValueError):
                self.finish(answer)
            self.gate.reconcile.assert_not_called()
        with self.assertRaises(ValueError):
            self.finish(self.report, child="BLOCKED DELIVERY")
        self.gate.reconcile.assert_not_called()

    def test_late_child_cannot_rescue_parent(self):
        with self.assertRaises(AssertionError):
            self.finish(self.report, child_time=3)
        self.gate.reconcile.assert_not_called()

    def test_matching_summary_with_inert_gate(self):
        self.assertEqual(self.finish('{"verified":true, "private.approved":false}')["delivery"],
                         "verified and retired")
        self.gate.reconcile.assert_called_once()
