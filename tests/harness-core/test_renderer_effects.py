"""Exercise the disposable D hook across processes without starting Codex."""
import json
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from olympus.harnesses.codex import pilot_guard as guard

LAB = Path(__file__).resolve().parents[2] / "specs/009-shared-olympus-core-for-opencode-and-codex"
sys.path.insert(0, str(LAB))
try:
    import d_effects_410 as effects
    import d_closure_410 as closure
finally:
    sys.path.pop(0)


class DControls(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = b = Path(tmp.name)
        (b / "journal").mkdir()
        shutil.copyfile(guard.__file__, b / "pilot_guard.py")
        shutil.copyfile(effects.__file__, b / "d_effects_410.py")
        source = (LAB / "pilot_hook_410.py").read_text(encoding="utf8")
        self.script = b / "probe.py"
        self.script.write_text(source.replace("L3 = None", 'L3 = (("kovan",), 6, 60000, 3000)')
                               .replace("EFFECTS = False", "EFFECTS = True"), encoding="utf8")
        for key, value in {"session": "s", "turn-kael": "turn", "turn-kovan": "t2", "valid-kael": "root",
                           "valid-kovan": "child", "status-open": "", "spawn-kovan": "spawn",
                           "effect-deadline": str(time.monotonic() + 90), "admitted": "kael aa\nkael bb\n",
                           "meter": '["kael",100,0,20,0,"aa"]\n["kael",100,0,20,0,"bb"]\n'}.items():
            (b / key).write_text(value)
        self.read = dict(session_id="s", turn_id="turn", tool_name="collaborationlist_agents",
                         tool_use_id="list", tool_input={}, hook_event_name="PreToolUse", model="gpt-6-luna")
        self.write = dict(self.read, agent_id="child", agent_type="kovan", turn_id="t2",
                          tool_name="olympus_policyset_flag", tool_use_id="edit",
                          tool_input=dict(section="private", flag="approved", value=False))
        self.run_info = dict(eventName="preToolUse", id="run:list", status="blocked",
                             entries=[dict(kind="feedback", text="pilot-denial-410")])

    def invoke(self, event):
        return subprocess.run([sys.executable, "-I", "-S", "-B", str(self.script)], check=True,
                              input=json.dumps(event), text=True, capture_output=True, timeout=12).stdout

    def denied(self, event):
        self.assertEqual(json.loads(self.invoke(event))["hookSpecificOutput"]["permissionDecision"], "deny")

    def review(self, **updates):
        args = dict(run=self.run_info, guard=guard, limits=(6, 60000, 3000), session="s", parent="root",
                    turn="turn", started=[("root", "turn", "run:list")], inventory_ok=True, gate_ok=True)
        return effects.review(self.base, **(args | updates))

    def filtered(self):
        self.denied(dict(self.read, tool_input={"path_prefix": "/root/kovan"}))
        self.assertFalse((self.base / "halt").exists())
        self.assertFalse((self.base / "status-used").exists())

    def test_reader_first(self):
        self.invoke(self.read)
        with ThreadPoolExecutor(max_workers=1) as pool:
            proposal = pool.submit(self.invoke, self.write)
            until = time.monotonic() + 4
            while not (self.base / "proposal-waited").exists() and time.monotonic() < until:
                time.sleep(.01)
            self.assertTrue((self.base / "proposal-waited").exists())
            self.assertFalse(proposal.done())
            self.assertFalse(effects.writer_ready(self.base, guard.reference("edit")))
            agents = [dict(agent_name=name, agent_status="running") for name in ("/root", "/root/kovan")]
            self.invoke(dict(self.read, hook_event_name="PostToolUse", tool_response=json.dumps(dict(agents=agents))))
            proposal.result()
        self.assertTrue(effects.writer_ready(self.base, guard.reference("edit")))
        self.assertFalse(effects.writer_ready(self.base, guard.reference("other")))
        self.denied(self.write)
        self.assertFalse(effects.writer_ready(self.base, guard.reference("edit")))

    def test_writer_first(self):
        self.invoke(self.write)
        self.denied(self.read)
        path, = self.base.glob("deny-*.json")
        self.assertEqual(json.loads(path.read_text())["reason"], "status_busy")
        self.assertFalse((self.base / "status-used").exists())
        self.assertFalse(effects.writer_ready(self.base, guard.reference("edit")))

    def test_missing_post(self):
        self.invoke(self.read)
        (self.base / "effect-deadline").write_text("0")
        self.denied(self.write)
        self.assertTrue((self.base / "halt").exists())
        self.assertTrue(effects.owns(self.base, "read-" + guard.reference("list")))

    def test_single_recovery(self):
        self.filtered()
        self.assertEqual(self.review()["reason"], "status_arguments")
        with self.assertRaises(ValueError):
            self.review()
        self.invoke(self.write)
        self.assertTrue(effects.writer_ready(self.base, guard.reference("edit")))
        self.denied(self.read)
        self.assertTrue((self.base / "halt").exists())

    def test_proof_and_reserves(self):
        self.filtered()
        for change in (dict(turn="other"), dict(started=[]), dict(session="other"), dict(gate_ok=False),
                       dict(inventory_ok=False), dict(run=dict(self.run_info, status="completed")),
                       dict(run=dict(self.run_info, entries=[])), dict(limits=(5, 60000, 3000)),
                       dict(limits=(6, 32000, 3000)), dict(limits=(6, 60000, 2000))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.review(**change)
        for name, value in (("meter", ""), ("effect-deadline", "0")):
            path = self.base / name
            original = path.read_text()
            path.write_text(value)
            with self.assertRaises(ValueError):
                self.review()
            path.write_text(original)
        (self.base / "journal/writer.lock").touch()
        with self.assertRaises(ValueError):
            self.review()
        self.assertFalse((self.base / "recovery-ok").exists())
        self.assertTrue(effects.owns(self.base, "read-" + guard.reference("list")))

    def test_other_denials_stop(self):
        for event in (dict(self.read, tool_input={"path_prefix": "/other"}),
                      dict(self.write, tool_name="functionsexec"),
                      dict(self.write, tool_input=dict(self.write["tool_input"], value=0))):
            self.denied(event)
            self.assertFalse((self.base / "recovery-request").exists())
            (self.base / "halt").unlink()

    def test_wait_schema_and_remaining_time(self):
        event = dict(self.read, tool_name="collaborationwait_agent")
        self.assertFalse(self.invoke(event))
        self.assertFalse(self.invoke(dict(event, tool_input={"timeout_ms": 10000})))
        for args in (None, [], {"unknown": True}, {"timeout_ms": True}, {"timeout_ms": 10000.0},
                     {"timeout_ms": 9999}, {"timeout_ms": 3600001}):
            with self.subTest(args=args):
                self.denied(dict(event, tool_input=args))
                (self.base / "halt").unlink()
        (self.base / "effect-deadline").write_text(str(time.monotonic() + 34))
        self.denied(event)
        (self.base / "halt").unlink()
        (self.base / "spawn-kovan").unlink()
        self.denied(dict(event, tool_input={"timeout_ms": 10000}))

    def test_batch_wait_for_review(self):
        self.filtered()
        event = dict(self.read, tool_name="collaborationwait_agent", tool_use_id="wait")
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(self.invoke, event)
            until = time.monotonic() + 4
            while not (self.base / "wait-pending").exists() and time.monotonic() < until:
                time.sleep(.01)
            self.assertTrue((self.base / "wait-pending").exists())
            self.assertFalse(pending.done())
            self.review()
            self.assertFalse(pending.result())
        self.assertFalse((self.base / "halt").exists())
        self.denied(self.read)

    def test_review_mismatch_and_deadline(self):
        self.filtered()
        event = dict(self.read, tool_name="collaborationwait_agent", tool_use_id="wait")
        (self.base / "recovery-ok").write_text("different")
        self.denied(event)
        (self.base / "halt").unlink()
        (self.base / "effect-deadline").write_text("0")
        self.denied(event)

    def test_effect_evidence_after_failure(self):
        from types import SimpleNamespace
        owner, receipt = self.base / "lock", self.base / "proof"
        gate = SimpleNamespace(owner=owner, receipt=receipt, record=b"bound", status="TERMINAL", spent=True)
        owner.write_bytes(gate.record)
        for valid, verified, inventory, sentinel in ((True, True, True, True), (False, True, True, True),
                                                      (True, False, True, True), (True, True, False, True),
                                                      (True, True, True, False)):
            audit = dict(root={}, editor_verified=verified, inventory=inventory, sentinel=sentinel)
            receipt.write_bytes(gate.record if valid else b"other")
            effects.capture_effect(gate, audit)
            effects.classify_failure(audit)
            expected = "failed_after_delivery" if valid and verified and inventory and sentinel else "effect_unconfirmed"
            self.assertEqual(audit["root"]["outcome"], expected)
            self.assertFalse(audit["effect"]["retry"])
            self.assertFalse(audit["completed"])
            self.assertTrue(owner.exists() and receipt.exists() and gate.spent)

    def excessive_wait(self):
        return dict(self.read, tool_name="collaborationwait_agent", tool_input={"timeout_ms": 3600000})

    def test_wait_recovery_requires_host_and_permits_only_one_short_wait(self):
        event = self.excessive_wait()
        self.denied(event)
        self.assertFalse((self.base / "halt").exists())
        for invalid in (dict(started=[]), dict(gate_ok=False), dict(inventory_ok=False),
                        dict(limits=(5, 60000, 3000)), dict(limits=(6, 31000, 3000)),
                        dict(limits=(6, 60000, 2000))):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.review(**invalid)
        self.assertFalse((self.base / "recovery-ok").exists())
        self.assertEqual(self.review()["reason"], "wait_budget")
        short = dict(event, tool_use_id="short", tool_input={"timeout_ms": 10000})
        self.assertFalse(self.invoke(short))
        self.denied(dict(short, tool_use_id="repeat"))
        self.assertTrue((self.base / "halt").exists())

    def test_wait_recovery_does_not_accept_another_long_wait(self):
        event = self.excessive_wait()
        self.denied(event)
        self.review()
        self.denied(dict(event, tool_use_id="again"))
        self.assertTrue((self.base / "halt").exists())
        self.assertFalse((self.base / "short-wait").exists())

    def test_wait_recovery_cannot_interrupt_a_writer(self):
        event = self.excessive_wait()
        self.invoke(self.write)
        self.denied(event)
        self.assertTrue((self.base / "halt").exists())
        self.assertFalse((self.base / "recovery-request").exists())

    def test_wait_recovery_preserves_denials_without_reserve_or_valid_shape(self):
        event = self.excessive_wait()
        for args in ({"timeout_ms": 3600001}, {"timeout_ms": 3600000, "extra": 1}, {"timeout_ms": True}):
            self.denied(dict(event, tool_input=args))
            (self.base / "halt").unlink()
            self.assertFalse((self.base / "recovery-request").exists())
        (self.base / "effect-deadline").write_text(str(time.monotonic() + 20))
        self.denied(event)
        self.assertTrue((self.base / "halt").exists())
        self.assertFalse((self.base / "recovery-request").exists())

    def test_wait_recovery_needs_fresh_call(self):
        event = self.excessive_wait()
        self.denied(event)
        self.review()
        self.denied(dict(event, tool_input={"timeout_ms": 10000}))
        self.assertTrue((self.base / "halt").exists())
        self.assertFalse((self.base / "short-wait").exists())

    def test_wait_recovery_cannot_follow_status_recovery(self):
        self.filtered()
        self.review()
        self.denied(dict(self.excessive_wait(), tool_use_id="long"))
        self.assertTrue((self.base / "halt").exists())
        self.assertFalse((self.base / "wait-denied").exists())

    def test_wait_denial_blocks_writer_until_host_review(self):
        self.denied(self.excessive_wait())
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(self.invoke, self.write)
            until = time.monotonic() + 4
            while not (self.base / "proposal-waited").exists() and time.monotonic() < until:
                time.sleep(.01)
            self.assertTrue((self.base / "proposal-waited").exists())
            self.assertFalse(pending.done())
            self.review()
            self.assertFalse(pending.result())
        self.assertTrue(effects.writer_ready(self.base, guard.reference("edit")))
        self.denied(self.write)
        self.assertFalse(effects.writer_ready(self.base, guard.reference("edit")))

    def seed_five(self):
        with (self.base / "admitted").open("a") as stream:
            stream.write("kovan cc\nkovan dd\nkael ee\n")
        with (self.base / "meter").open("a") as stream:
            for actor, ref in (("kovan", "cc"), ("kovan", "dd"), ("kael", "ee")):
                print(json.dumps([actor, 10, 0, 4, 0, ref]), file=stream)
        return dict(self.read, hook_event_name="PreModelRequest", attempt_number=1, kind="sampling",
                    request_id="six", thread_id="root")

    def blocked_model(self, event, reason):
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(self.invoke, event)
            try:
                until = time.monotonic() + 4
                while not (self.base / "halt").exists() and time.monotonic() < until:
                    time.sleep(.01)
                self.assertEqual((self.base / "halt").read_text(), reason)
            finally:
                (self.base / "done").touch()
            pending.result()

    def test_sixth_reserved_against_child(self):
        self.blocked_model(dict(self.seed_five(), agent_type="kovan", thread_id="child"), "reserved_for_kael")
        self.assertEqual(len((self.base / "admitted").read_text().splitlines()), 5)
        self.assertFalse((self.base / "active").exists())

    def test_final_slot_requires_closure_and_prevents_tools(self):
        event = self.seed_five()
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(self.invoke, event)
            try:
                until = time.monotonic() + 4
                while not (self.base / "awaiting-closure").exists() and time.monotonic() < until:
                    time.sleep(.01)
                self.assertTrue((self.base / "awaiting-closure").exists())
                self.assertFalse(pending.done())
            finally:
                (self.base / "closed-kovan").touch()
            pending.result()
        self.assertEqual(len((self.base / "admitted").read_text().splitlines()), 6)
        self.denied(dict(self.read, tool_name="collaborationwait_agent"))
        row, = self.base.glob("deny-*.json")
        self.assertEqual(json.loads(row.read_text())["reason"], "final_slot")

    def test_no_seventh_admission(self):
        event = self.seed_five()
        (self.base / "closed-kovan").touch()
        self.invoke(event)
        self.invoke(dict(event, hook_event_name="PostModelRequest", status="completed",
                         token_usage=dict(input_tokens=10, cached_input_tokens=0,
                                          output_tokens=2, reasoning_output_tokens=0)))
        self.blocked_model(dict(event, request_id="seven"), "request_limit")
        self.assertEqual(len((self.base / "meter").read_text().splitlines()), 6)

    def test_closing_blocks_new_requests(self):
        event = self.seed_five()
        (self.base / "closing").touch()
        self.blocked_model(event, "closing")
        self.assertEqual(len((self.base / "admitted").read_text().splitlines()), 5)

    def test_bare_input_alias_denied_then_child_stopped_without_lock(self):
        self.denied(dict(self.read, tool_name="request_user_input_async",
                         tool_input={"questions": ["private payload"]}))
        row, = self.base.glob("deny-*.json")
        record = json.loads(row.read_text())
        self.assertEqual(record["tool"], "functions.request_user_input_async")
        self.assertEqual(record["tool_shape"], "bare")
        self.assertEqual(record["tool_ref"], "409fdb7f069b516fe4cde931")
        self.assertEqual(record["reason"], "outside_allowlist")
        self.assertNotIn("private payload", row.read_text())
        self.assertEqual(guard.tool_identity("prefix_request_user_input_async")["tool"], "unknown")
        self.assertEqual(guard.tool_identity("wait_agent")["tool"], "unknown")
        self.assertFalse((self.base / "recovery-request").exists())
        (self.base / "done").touch()
        self.invoke(dict(self.write, hook_event_name="PreModelRequest", attempt_number=1,
                         kind="sampling", request_id="third", thread_id="child"))
        result = closure.snapshot(self.base, 6)
        self.assertEqual(result["admitted"], 2)
        self.assertTrue(result["receipts_matched"] and result["accounted"])
        self.assertEqual(result["lock_state"], {"owner": None, "phase": "idle"})

    def test_stop_checks_before_and_after_exclusive_claim(self):
        original = effects.reserve
        for marker in ("halt", "done", "closing"):
            def interrupted(*args):
                owner = original(*args)
                (self.base / marker).touch()
                return owner

            with self.subTest(marker=marker), patch.object(effects, "reserve", interrupted):
                with self.assertRaises(effects.AdmissionStopped):
                    effects.admit(self.base, "kovan", "cc", 6)
            with patch("os.link") as link, self.assertRaises(effects.AdmissionStopped):
                effects.admit(self.base, "kovan", "cc", 6)
            link.assert_not_called()
            self.assertFalse((self.base / "active").exists())
            self.assertFalse(list(self.base.glob("reservation-*")))
            self.assertTrue(closure.snapshot(self.base, 6)["accounted"])
            (self.base / marker).unlink()

    def test_final_slot_rollback_before_append(self):
        self.seed_five()
        (self.base / "closed-kovan").touch()
        check = effects.check_open

        def stop_before_write(base):
            if (base / "final-slot").exists():
                (base / "halt").touch()
            check(base)

        with patch.object(effects, "check_open", stop_before_write), self.assertRaises(effects.AdmissionStopped):
            effects.admit(self.base, "kael", "ff", 6)
        self.assertFalse((self.base / "final-slot").exists())
        self.assertFalse((self.base / "active").exists())
        self.assertEqual(closure.snapshot(self.base, 6)["admitted"], 5)

    def test_host_and_competing_owners_are_never_released_by_a_loser(self):
        host = effects.reserve(self.base, "supervisor")
        self.assertFalse(effects.admit(self.base, "kovan", "third", 6))
        state = closure.snapshot(self.base, 6)
        self.assertEqual(state["lock_state"], dict(owner="supervisor", phase="review"))
        self.assertTrue(state["receipts_matched"])
        self.assertFalse(state["accounted"])
        effects.release(self.base, host)
        owner = effects.reserve(self.base, "kovan", "private-ref")
        with self.assertRaises(effects.AdmissionStopped):
            effects.release(self.base, host)
        state = closure.snapshot(self.base, 6)["lock_state"]
        self.assertEqual(state, dict(owner="kovan", phase="reserved"))
        self.assertNotIn("private-ref", str(state))
        self.assertNotIn(owner[-1], str(state))
        effects.release(self.base, owner)

    def test_admitted_then_halted_preserves_owner_until_matching_usage(self):
        event = dict(self.write, hook_event_name="PreModelRequest", attempt_number=1,
                     kind="sampling", request_id="third", thread_id="child")
        self.invoke(event)
        (self.base / "halt").touch()
        state = closure.snapshot(self.base, 6)
        self.assertEqual(state["lock_state"], dict(owner="kovan", phase="admitted"))
        self.assertFalse(state["receipts_matched"])
        with self.assertRaises(effects.AdmissionStopped):
            effects.paired_owner(self.base, "kael", guard.reference("third"))
        with self.assertRaises(effects.AdmissionStopped):
            effects.paired_owner(self.base, "kovan", guard.reference("different"))
        self.invoke(dict(event, hook_event_name="PostModelRequest", status="completed",
                         token_usage=dict(input_tokens=10, cached_input_tokens=0,
                                          output_tokens=2, reasoning_output_tokens=0)))
        self.assertTrue(closure.snapshot(self.base, 6)["accounted"])

    def test_metered_lock_and_legacy_empty_lock_are_not_clean_exit(self):
        owner = effects.reserve(self.base, "kael", "bb")
        state = closure.snapshot(self.base, 6)
        self.assertEqual(state["lock_state"], dict(owner="kael", phase="metered"))
        self.assertTrue(state["receipts_matched"])
        self.assertFalse(state["accounted"])
        effects.release(self.base, owner)
        (self.base / "active").touch()
        state = closure.snapshot(self.base, 6)
        self.assertEqual(state["lock_state"], dict(owner="unknown", phase="unknown"))
        self.assertTrue(state["receipts_matched"])
        self.assertFalse(state["accounted"])

    def test_failed_append_preserves_only_ambiguous_reservations(self):
        from unittest.mock import MagicMock
        path = self.base / "admitted"
        original = Path.open

        def failing_open(target, *args, **kwargs):
            if target != path or args != ("a",):
                return original(target, *args, **kwargs)
            handle = MagicMock()
            handle.__enter__.return_value.write.side_effect = fail
            return handle

        def fail(line):
            if partial:
                with original(path, "a") as stream:
                    stream.write(line[:3])
            raise OSError("synthetic ledger interruption")

        for partial in (False, True):
            with patch.object(Path, "open", failing_open), self.assertRaises(OSError):
                effects.admit(self.base, "kovan", "cc", 6)
            state = closure.snapshot(self.base, 6)
            self.assertEqual(state["active_lock"], partial)
            self.assertEqual(state["accounted"], not partial)
