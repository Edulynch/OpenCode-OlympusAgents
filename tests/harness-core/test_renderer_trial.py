"""Deterministic tests of the offline host boundary. Native MXC has its own opt-in runner."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
import tempfile
import threading
import time
import tomllib
import unittest
from unittest.mock import Mock, patch

from olympus.harnesses.codex import changes, kovan, kovan_windows, work_budget, work_client, work_session, work_trial
from scripts import render_harnesses as renderer


class TrialTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.target = self.root / "fixture"
        self.target.mkdir()
        (self.target / "amount.py").write_bytes(b"value = 1\n")
        (self.target / "test_amount.py").write_bytes(b"from amount import value\nassert value == 2\n")
        selection = [("edit", "amount.py"), ("context", "test_amount.py")]
        self.expected = {"amount.py": kovan.digest(b"value = 2\n")}
        self.scope = work_trial.Scope.prepare(self.target, "attempt-1", "task", selection, self.expected,
                                              ("test_amount.py",), renderer)
        self.approve = Mock(return_value=True)
        self.references = []
        self.trial = self.new()
        s = self.session = work_session.Session({f.name: f for f in self.scope.sources}, "task", {"kovan": "medium"})
        s.session, s.parent, s.root_turn, s.provider = "sid", "kael", "root", "offline"
        s.roles = {"kael": "kael", "worker": "kovan"}
        s.spawned = {"worker": {}}
        s.turns = {"kael": "root", "worker": "turn"}
        s.recheck = Mock()
        s.budget = Mock(limits=(8, 90000, 4000), report={"receipts_complete": True})
        s.budget.admitted = [["one", "kael", "kael", "sid", "root"], ["two", "kovan", "worker", "sid", "turn"]]
        s.turn_requested = True
        s.read("worker", {})
        s.patch, self.updated = changes.materialize(s.sources, [dict(file="amount.py", search="1", replace="2")])
        s.changed = list(self.updated)
        s.receipt = s._receipt("worker", "call")
        self.config = dict(model_provider='"offline"', cli_auth_credentials_store='"ephemeral"',
            model_providers=('{offline={base_url="http://127.0.0.1:1234/v1",requires_openai_auth=false,'
                             'supports_websockets=false,request_max_retries=0,stream_max_retries=0}}'))

    def new(self):
        def record(phase, reference):
            self.references.append(reference)
            return True

        return work_trial.Trial(self.scope, renderer, Mock(), self.approve, time.monotonic() + 30,
                                lambda: False, record)

    def reserve(self, trial):
        with patch.object(work_client, "verify_binary"):
            trial.reserve(self.session, self.root / "codex.exe", self.root / "project", self.root / "home", self.config)

    def close(self):
        self.session.finished = set(self.session.roles)
        self.session.answers = dict.fromkeys(self.session.roles, "complete")

    def test_live_route_and_untrusted_provider_rejected_before_connect(self):
        cfg = work_client.settings(self.target)
        with patch.object(work_client, "connect", side_effect=AssertionError):
            with self.assertRaises(changes.WorkError):
                work_client.execute(self.session, self.root, self.target, None, None, {}, cfg, trial=self.trial)
        self.config["model_providers"] = self.config["model_providers"].replace("127.0.0.1", "example.invalid")
        with self.assertRaises(changes.WorkError):
            self.reserve(self.trial)
        self.approve.assert_not_called()

    def test_unadmitted_or_substituted_assignment_cannot_request_approval(self):
        self.reserve(self.trial)
        for key, wrong in (("provider", "openai"), ("roles", {"worker": "vera"}), ("turns", {"worker": "other"}),
                           ("session", "other"), ("spawned", {}), ("finished", {"worker"})):
            with self.subTest(key=key), patch.object(self.session, key, wrong), self.assertRaises(changes.WorkError):
                self.trial.capture(self.session, self.updated)
        with self.assertRaises(changes.WorkError):
            self.trial.capture(self.session, {"amount.py": b"unapproved"})
        self.approve.assert_not_called()

    def test_competitor_denial_and_expiry_stop_before_any_command(self):
        self.reserve(self.trial)
        with self.assertRaises(FileExistsError):
            self.reserve(self.new())
        with patch.object(self.trial, "deadline", 0), self.assertRaises(changes.WorkError):
            self.trial.capture(self.session, self.updated)
        self.approve.assert_not_called()
        self.assertFalse(self.trial.approved)

    def test_simultaneous_attempts_reserve_only_one_copy(self):
        ready = threading.Barrier(2)

        def reserve(trial):
            ready.wait(timeout=5)
            try:
                trial.reserve(self.session, self.root / "codex.exe", self.root / "project",
                              self.root / "home", self.config)
            except FileExistsError:
                return False
            return True

        with patch.object(work_client, "verify_binary"), ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(pool.map(reserve, (self.trial, self.new())), (True, False))
        self.approve.assert_not_called()

    def test_denial_is_terminal_even_if_the_host_gets_a_late_approval(self):
        self.reserve(self.trial)
        self.approve.return_value = False
        with self.assertRaises(changes.WorkError):
            self.trial.capture(self.session, self.updated)
        self.approve.return_value = True
        with self.assertRaises(changes.WorkError):
            self.trial.capture(self.session, self.updated)
        self.close()
        with self.assertRaises(changes.WorkError):
            self.trial.finish(self.session)
        self.approve.assert_called_once()
        self.assertFalse(self.trial.candidate.exists())

    def test_no_effect_without_original_delivery(self):
        self.reserve(self.trial)
        self.trial.capture(self.session, self.updated)
        with self.assertRaises(changes.WorkError):
            self.trial.finish(self.session)
        self.assertFalse(self.trial.candidate.exists())

    def test_no_effect_without_complete_receipts(self):
        self.reserve(self.trial)
        self.trial.capture(self.session, self.updated)
        self.close()
        self.session.budget.report["receipts_complete"] = False
        with self.assertRaises(changes.WorkError):
            self.trial.finish(self.session)
        self.assertFalse(self.trial.candidate.exists())

    def test_lost_transport_preserves_proposal_but_withholds_export(self):
        self.reserve(self.trial)
        self.trial.capture(self.session, self.updated)
        original = self.references[-1]
        record = work_trial.recover(self.scope, renderer, original)
        self.assertEqual(record["status"], "COMPLETION_UNCONFIRMED")
        self.assertNotIn("patch", record)
        self.assertEqual((self.scope.state / "proposal.patch").read_bytes(), self.session.patch)
        for wrong in (replace(self.scope, attempt="other"), replace(self.scope, task="other"),
                      replace(self.scope, checks=()), replace(self.scope, expected=())):
            with self.assertRaises(changes.WorkError):
                work_trial.recover(wrong, renderer, original)
        with self.assertRaises(changes.WorkError):
            work_trial.recover(self.scope, renderer, "unknown")
        (self.scope.state / "proposal.patch").write_bytes(b"changed")
        with self.assertRaises(changes.WorkError):
            work_trial.recover(self.scope, renderer, original)

    def test_missing_host_receipt_does_not_authorize_checks(self):
        self.trial.witness = lambda *_: False
        self.reserve(self.trial)
        with self.assertRaises(changes.WorkError):
            self.trial.capture(self.session, self.updated)
        self.assertFalse(self.trial.approved)
        self.assertFalse(self.trial.candidate.exists())

    def simulate_commands(self, *, substitute=False):
        self.reserve(self.trial)
        self.trial.capture(self.session, self.updated)
        self.close()
        rows = [[owner, 20, 2] for owner in self.session.budget.admitted]
        self.session.budget.report["usage"] = work_budget.totals(rows)
        self.session.client = Mock()
        self.session.client.process.poll.return_value = 0

        def fake(root, _state, _exe, _python, paths, program, args, _deadline, _stop, check):
            check()
            if program == work_trial._EDIT:
                self.assertEqual(paths, {"amount.py": "write", "payload0": "read"})
                (root / "amount.py").write_bytes(self.updated["amount.py"])
                return 0
            self.assertEqual(program, work_trial._CHECK)
            self.assertEqual(paths, {"amount.py": "read", "test_amount.py": "read"})
            self.assertEqual(args[0], "test_amount.py")
            if substitute:
                selected = root / "amount.py"
                selected.rename(root.parent / "preserved")
                selected.write_bytes((root.parent / "preserved").read_bytes())
            return 0 if (root / "amount.py").read_bytes() == self.updated["amount.py"] else 11

        with patch.object(work_budget, "meter", return_value=rows), patch.object(kovan_windows, "_run", fake):
            self.trial.finish(self.session)

    def test_recovery_is_read_only_and_rejects_stale_evidence(self):
        self.simulate_commands()
        ref = self.references[-1]
        with patch.object(kovan_windows, "_run", side_effect=AssertionError):
            first = work_trial.recover(self.scope, renderer, ref)
            self.assertEqual(first["status"], "REVIEW_REQUIRED")
            self.assertEqual(first["patch"], self.session.patch)
            self.assertEqual(first["answers"], {"kael": "complete", "kovan": "complete"})
            self.assertEqual(first, work_trial.recover(self.scope, renderer, ref))
            with self.assertRaises(changes.WorkError):
                self.trial.finish(self.session)
            with self.assertRaises(changes.WorkError):
                work_trial.recover(self.scope, renderer, self.references[-2])
        self.approve.assert_called_once()
        (self.scope.state / "01.json").unlink()
        with self.assertRaises(changes.WorkError):
            work_trial.recover(self.scope, renderer, ref)

    def test_candidate_substitution_after_completion_blocks_recovery(self):
        self.simulate_commands()
        path = self.trial.candidate / "amount.py"
        path.rename(path.parent.parent / "preserved")
        path.write_bytes(self.updated["amount.py"])
        with self.assertRaises(changes.WorkError):
            work_trial.recover(self.scope, renderer, self.references[-1])

    def test_read_only_check_must_preserve_file_identity_before_edit(self):
        with self.assertRaisesRegex(changes.WorkError, "replaced"):
            self.simulate_commands(substitute=True)
        self.assertEqual(self.trial.results, [])
        result = work_trial.recover(self.scope, renderer, self.references[-1])
        self.assertEqual(result["status"], "COMPLETION_UNCONFIRMED")

    def test_stale_original_stops_even_after_native_delivery(self):
        self.reserve(self.trial)
        self.trial.capture(self.session, self.updated)
        self.close()
        (self.target / "amount.py").write_bytes(b"value = 3\n")
        with self.assertRaises(changes.WorkError):
            self.trial.finish(self.session)
        self.assertFalse(self.trial.candidate.exists())

    def test_only_named_mxc_permissions_pass(self):
        access = {"amount.py": "write", "payload0": "read"}
        python = self.root / "runtime/python.exe"
        config = tomllib.loads(kovan_windows._profile(python, access))
        client = Mock()
        client.rpc.return_value = {"config": config}
        kovan_windows._verify_profile(client, self.target, python, access)
        fs = config["permissions"]["writer"]["filesystem"][":workspace_roots"]
        fs["test_amount.py"] = "write"
        with self.assertRaises(kovan.Blocked):
            kovan_windows._verify_profile(client, self.target, python, access)
