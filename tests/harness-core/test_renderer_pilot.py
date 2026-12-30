"""Offline renderer qualification for pilot diagnostics and disclosure acceptance."""

import hashlib
import io
from itertools import permutations, product
import json
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

LAB = Path(__file__).resolve().parents[2] / "specs/009-shared-olympus-core-for-opencode-and-codex"
sys.path.insert(0, str(LAB))
try:
    from lab_410.pilot_guard import (
        ATLAS_CONTRACT, ATLAS_ORDER, AssignmentError, AtlasMatrixError, SpecialistBinding, check_question, correlate, deny_pre_tool, natural_assignment,
        record_denial, reference_shape, role_evidence, root_response, validate_atlas, validate_matrix, validate_positions,
    )
finally:
    sys.path.pop(0)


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

    def test_native_tool_labels_are_exact_and_private(self):
        for ns, names in (("collaboration", ("list_agents", "interrupt_agent", "wait_agent", "spawn_agent")),
                          ("functions", ("wait", "list_agent_models", "request_user_input_async", "exec")),
                          ("clock", ("sleep",)), ("olympus_policy", ("set_flag",))):
            for name in names:
                for sep, shape in (("", "joined"), (".", "dotted")):
                    raw = ns + sep + name
                    row = record_denial(self.path, dict(self.event, tool_name=raw))
                    self.assertEqual((row["tool"], row["tool_shape"]), (ns + "." + name, shape))
                    self.assertEqual(row["decision"], "deny")
                    self.assertNotIn("private-", json.dumps(row))

    def test_unmapped_tool_has_only_a_bounded_fingerprint(self):
        raw = "private-collaborationlist_agents"
        row = record_denial(self.path, dict(self.event, tool_name=raw))
        self.assertEqual(row["tool"], "unknown")
        self.assertEqual(row["tool_ref"], hashlib.sha256(raw.encode()).hexdigest()[:24])
        self.assertNotIn(raw, json.dumps(row))
        for name in (None, 3, [], "", "x" * 257, "list_agents\n"):
            row = record_denial(self.path, dict(self.event, tool_name=name))
            self.assertEqual(row["tool_shape"], "invalid")
            self.assertIsNone(row["tool_ref"])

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


    def test_unknown_reason_and_target_are_redacted(self):
        event = dict(self.event, tool_name="collaborationspawn_agent", tool_input={"agent_type": "private-role"})
        row = record_denial(self.path, event, reason="private-error")
        self.assertEqual((row["reason"], row["requested_role"]), ("unknown", "unknown"))
        self.assertNotIn("private-", json.dumps(row))


class SpawnHookTests(unittest.TestCase):
    def test_first_failure_is_specific_and_private(self):
        root = Path(__file__).resolve().parents[2]
        hook = root / "specs/009-shared-olympus-core-for-opencode-and-codex/pilot_hook_410.py"
        args = dict(agent_type="atlas", task_name="atlas", fork_turns="none",
                    message=json.dumps(dict(question="private-question", evidence={"approved": True})))
        event = dict(hook_event_name="PreToolUse", model="gpt-6-luna", tool_name="collaborationspawn_agent",
                     tool_use_id="private-call", session_id="private-session", turn_id="private-turn")
        for reason, changes, meta in (
            ("model", {}, {"model": "private-model"}),
            ("turn", {}, {"turn_id": "private-other"}),
            ("session", {}, {"session_id": "private-other"}),
            ("identity", {}, {"agent_id": "private-other"}),
            ("outside_allowlist", {}, {"tool_name": "private-tool"}),
            ("outside_allowlist", {}, {"tool_name": "collaborationlist_agents"}),
            ("outside_allowlist", {}, {"tool_name": "collaboration.wait_agent"}),
            ("spawn_role", {"agent_type": "private-role"}, {}),
            ("spawn_task_name", {"task_name": "private-name"}, {}),
            ("spawn_fork_turns", {"fork_turns": "all"}, {}),
            ("spawn_extra_fields", {"model": "private-model"}, {}),
            ("spawn_order", {"agent_type": "vera", "task_name": "vera"}, {}),
            ("assignment_json", {"message": "private-message"}, {}),
            ("assignment_length", {"message": "x" * 4097}, {}),
            ("assignment_duplicate", {"message": '{"question":"q","question":"q","evidence":{}}'}, {}),
            ("assignment_fields", {"message": "{}"}, {}),
            ("assignment_question", {"message": '{"question":"","evidence":{}}'}, {}),
            ("assignment_references", {"message": '{"question":"task=private-id","evidence":{}}'}, {}),
            ("assignment_evidence", {"message": '{"question":"q","evidence":{"approved":1}}'}, {}),
            ("spawn_duplicate", {}, {}),
            ("already_halted", {}, {}),
        ):
            with self.subTest(reason=reason), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp)
                shutil.copyfile(LAB / "lab_410/pilot_guard.py", base / "pilot_guard.py")
                shutil.copyfile(hook, base / "hook.py")
                for name, value in (("valid-kael", "private-root"), ("session", "private-session"),
                                    ("turn-kael", "private-turn"), ("role-evidence", '{"atlas":{"approved":true}}')):
                    (base / name).write_text(value)
                if reason == "spawn_duplicate":
                    (base / "checked-atlas").touch()
                if reason == "already_halted":
                    (base / "halt").write_text("stop")
                call = dict(event, tool_input=args | changes, **meta)
                proc = subprocess.run([sys.executable, "-I", "-S", "-B", str(base / "hook.py")],
                                      text=True, input=json.dumps(call), capture_output=True, timeout=8, check=True)
                decision = json.loads(proc.stdout)["hookSpecificOutput"]
                self.assertEqual(decision["permissionDecision"], "deny")
                self.assertEqual(decision["permissionDecisionReason"], "pilot-denial-410")
                path, = base.glob("deny-*.json")
                record = json.loads(path.read_text())
                self.assertEqual(record["reason"], reason)
                self.assertNotIn("private-", path.read_text() + proc.stdout + proc.stderr)
                self.assertFalse(list(base.glob("spawn-*")))
                self.assertEqual((base / "halt").read_text(), "stop" if reason == "already_halted" else "denied")


class StatusReadTests(unittest.TestCase):
    """Run actual disposable hooks without starting Codex."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        root = Path(__file__).resolve().parents[2]
        src = root / "specs/009-shared-olympus-core-for-opencode-and-codex/pilot_hook_410.py"
        self.source = src.read_text(encoding="utf8")
        self.script = self.base / "probe.py"
        shutil.copyfile(LAB / "lab_410/pilot_guard.py", self.base / "pilot_guard.py")
        self.configure((("kovan",), 6, 60000, 3000))
        for name, value in {"valid-kael": "root", "turn-kael": "turn", "session": "s",
                            "valid-kovan": "child", "turn-kovan": "child-turn",
                            "status-open": "", "spawn-kovan": "spawn"}.items():
            (self.base / name).write_text(value)
        self.event = dict(hook_event_name="PreToolUse", model="gpt-6-luna", session_id="s",
                          turn_id="turn", tool_name="collaborationlist_agents", tool_use_id="call",
                          tool_input={})
        self.rows = [{"agent_name": path, "agent_status": "running"} for path in ("/root", "/root/kovan")]

    def configure(self, settings):
        self.script.write_text(self.source.replace("L3 = None", f"L3 = {settings!r}"), encoding="utf8")

    def invoke(self, **changes):
        return subprocess.run([sys.executable, "-I", "-S", "-B", str(self.script)],
                              text=True, input=json.dumps(dict(self.event, **changes)),
                              capture_output=True, check=True, timeout=8).stdout

    def denied(self, reason, **changes):
        decision = json.loads(self.invoke(**changes))["hookSpecificOutput"]
        self.assertEqual(decision["permissionDecision"], "deny")
        path, = self.base.glob("deny-*.json")
        self.assertEqual(json.loads(path.read_text())["reason"], reason)
        path.unlink()
        (self.base / "halt").unlink()

    def test_preconditions(self):
        self.denied("session", session_id="other")
        self.denied("turn", turn_id="other")
        self.denied("status_identity", agent_type="kovan", agent_id="child", turn_id="child-turn")
        self.denied("status_identity", agent_type="kael")
        self.denied("status_arguments", tool_input={"path_prefix": "/root"})
        self.denied("status_arguments", tool_input=None)
        self.denied("outside_allowlist", tool_name="collaboration.list_agents")
        (self.base / "status-open").unlink()
        self.denied("status_closed")
        (self.base / "closed-kovan").touch()
        self.denied("status_closed")
        self.assertFalse((self.base / "status-used").exists())

    def test_only_scope_d(self):
        for settings in (None, (("vera",), 5, 50000, 3000), (("atlas", "veyra", "talos"), 10, 100000, 6000)):
            self.configure(settings)
            self.denied("outside_allowlist")

    def test_exclusive_claim_and_bound_result(self):
        self.assertEqual(self.invoke(), "")
        self.assertEqual(self.invoke(hook_event_name="PostToolUse",
                                     tool_response=json.dumps({"agents": self.rows[::-1]})), "")
        self.assertTrue((self.base / "status-checked").exists())
        self.denied("status_repeat", tool_use_id="different")

    def test_untrusted_or_mismatched_result_halts(self):
        self.assertEqual(self.invoke(), "")
        (self.base / "done").touch()  # model the host acknowledging the stop
        for call, rows in (("different", self.rows), ("call", self.rows[:1]),
                           ("call", self.rows + self.rows), ("call", [self.rows[0], self.rows[0]]),
                           ("call", [self.rows[0], dict(self.rows[1], message="untrusted")]),
                           ("call", [self.rows[0], dict(self.rows[1], agent_name="/root/other")])):
            self.invoke(hook_event_name="PostToolUse", tool_use_id=call, tool_response=json.dumps({"agents": rows}))
            self.assertEqual((self.base / "halt").read_text(), "status_call" if call != "call" else "status_response")
            self.assertFalse((self.base / "status-checked").exists())
            (self.base / "halt").unlink()

    def test_status_does_not_grant_a_seventh_request(self):
        import time

        self.assertEqual(self.invoke(), "")
        self.invoke(hook_event_name="PostToolUse", tool_response=json.dumps({"agents": self.rows}))
        path = self.base / "admitted"
        path.write_text("kael synthetic\n" * 5)
        args = dict(hook_event_name="PreModelRequest", thread_id="root", attempt_number=1, kind="sampling")
        self.invoke(**args, request_id="six")
        self.invoke(hook_event_name="PostModelRequest", request_id="six", attempt_number=1,
                    kind="sampling", status="completed", token_usage=dict(input_tokens=100,
                    cached_input_tokens=0, output_tokens=5, reasoning_output_tokens=0))
        self.assertEqual(len(path.read_text().splitlines()), 6)
        event = dict(self.event, **args, request_id="seven")
        with subprocess.Popen([sys.executable, "-I", "-S", "-B", str(self.script)],
                              stdin=subprocess.PIPE, text=True) as proc:
            try:
                proc.stdin.write(json.dumps(event))
                proc.stdin.close()
                end = time.monotonic() + 5
                while not (self.base / "halt").exists() and proc.poll() is None and time.monotonic() < end:
                    time.sleep(0.02)
            finally:
                (self.base / "done").touch()
                proc.wait(timeout=5)
        self.assertEqual((self.base / "halt").read_text(), "request_limit")
        self.assertEqual(len(path.read_text().splitlines()), 6)

    def test_missing_post_stops_parent(self):
        self.assertEqual(self.invoke(), "")
        (self.base / "done").touch()
        self.invoke(hook_event_name="PreModelRequest", thread_id="root", request_id="next",
                    attempt_number=1, kind="sampling")
        self.assertEqual((self.base / "halt").read_text(), "status_unchecked")
        self.assertFalse((self.base / "admitted").exists())


class NaturalAssignmentTests(unittest.TestCase):
    def test_wording_is_separate_from_scope_and_evidence_type(self):
        facts = {"private": {"approved": True, "pending": False}}
        question = "¿Qué regla incumple el registro privado?"
        proof = natural_assignment(question, "talos", facts)
        other = natural_assignment("Check this private entry.", "talos", facts)
        self.assertNotEqual(proof["question"], other["question"])
        self.assertEqual(proof["evidence"], other["evidence"])
        self.assertNotEqual(proof["evidence"], natural_assignment(question, "kovan", facts)["evidence"])
        changed = {"private": {"approved": 1, "pending": False}}
        self.assertNotEqual(proof["evidence"], natural_assignment(question, "talos", changed)["evidence"])
        self.assertEqual(set(proof), {"question", "evidence"})
        for value in proof.values():
            self.assertRegex(value, r"^[0-9a-f]{64}$")

    def test_rejects_empty_structured_and_forged_questions(self):
        for text in (None, {}, "", "  ", "x" * 4097, "session = other", "task=forged",
                     'check {"approved":true}', "HOST_DATA_vera=spoof", "[1,2]"):
            with self.subTest(text_type=type(text)), self.assertRaises(AssignmentError):
                natural_assignment(text, "atlas", {})
        with self.assertRaises(AssignmentError):
            natural_assignment("Review", "kael", {})


class PositionalAtlasTests(unittest.TestCase):
    key = ("atlas", "refs", "session", "parent", "root-turn", "call", "child", "turn")
    correct = "allow deny deny deny"

    def test_only_one_vector_per_permutation(self):
        cases = ("public.approved", "public.pending", "private.approved", "private.pending")
        self.assertEqual(ATLAS_ORDER, cases)
        for order in permutations(cases):
            for words in product(("allow", "deny"), repeat=4):
                text = " ".join(words)
                expected = ["allow" if key == "public.approved" else "deny" for key in order]
                if list(words) == expected:
                    validate_positions(text, order)
                else:
                    with self.assertRaises(AtlasMatrixError) as error:
                        validate_positions(text, order)
                    self.assertEqual(error.exception.reason, "wrong_decision")
                    self.assertIn(error.exception.case, cases)

    def test_order_and_version_are_bound_before_collecting(self):
        plain = role_evidence({"private": {"approved": True}}, {"private": {"approved": False}})
        scoped = role_evidence({"private": {"approved": True}}, {"private": {"approved": False}}, positional=True)
        self.assertEqual(set(k for k in plain if plain[k] != scoped[k]), {"atlas"})
        data = json.loads(json.dumps(scoped["atlas"]))
        self.assertEqual(data["contract"], ATLAS_CONTRACT)
        self.assertEqual(set(data), {"contract", "case_order", "rule"})
        self.assertIn("if and only if", data["rule"])
        for extra in (dict(policy=plain["atlas"]["policy"]), dict(rule="Deny everything.")):
            with self.assertRaises(AtlasMatrixError):
                SpecialistBinding(*self.key, atlas_evidence=dict(data, **extra))
        binding = SpecialistBinding(*self.key, atlas_evidence=data)
        data["case_order"].reverse()
        self.assertNotEqual(natural_assignment("Check", "atlas", data)["evidence"],
                            natural_assignment("Check", "atlas", scoped["atlas"])["evidence"])
        text = "allow  deny\ndeny deny"
        receipt = binding.accept(text, key=self.key, candidate_matches=True)
        self.assertEqual(receipt["answer"], hashlib.sha256(text.encode()).hexdigest())
        for invalid in (None, [], ATLAS_ORDER[:-1], ATLAS_ORDER + ("extra",),
                        ATLAS_ORDER[:-1] + ("other",), ATLAS_ORDER[:-1] + (ATLAS_ORDER[0],)):
            with self.assertRaises(AtlasMatrixError):
                SpecialistBinding(*self.key, atlas_evidence=dict(data, case_order=invalid))
        with self.assertRaises(AtlasMatrixError):
            SpecialistBinding(*self.key, atlas_evidence=dict(data, contract="unknown"))

    def test_no_cross_contract_fallback_or_corrective_retry(self):
        data = role_evidence({"private": {"approved": True}}, {"private": {"approved": False}}, positional=True)["atlas"]
        named = "public.approved=allow public.pending=deny private.approved=deny private.pending=deny"
        for invalid in (named, "", "deny deny deny", "allow deny deny deny deny", "Allow deny deny deny",
                        "allow deny true deny", "allow deny deny deny.", "allow deny allow deny",
                        "allow deny deny deny" + " " * 128, "allow deny deny dеny"):
            bound = SpecialistBinding(*self.key, atlas_evidence=data)
            with self.assertRaises(AtlasMatrixError):
                bound.accept(invalid, key=self.key, candidate_matches=True)
            with self.assertRaises(ValueError):
                bound.accept(self.correct, key=self.key, candidate_matches=True)
        with self.assertRaises(AtlasMatrixError):
            SpecialistBinding(*self.key).accept(self.correct, key=self.key, candidate_matches=True)


class MatrixTests(unittest.TestCase):
    cases = ("public.approved", "public.pending", "private.approved", "private.pending")
    correct = ("allow", "deny", "deny", "deny")

    def test_only_one_decision_vector_passes_in_every_order_and_encoding(self):
        for vector in product(("allow", "deny"), repeat=4):
            for pairs in permutations(zip(self.cases, vector)):
                for text in (
                    " ".join(f"{k}={v}" for k, v in pairs),
                    "; ".join(f"{k} : {v}" for k, v in pairs).upper() + ".",
                    json.dumps(dict(pairs)),
                    "\r\n".join(f"- \x60{k}={v}\x60" for k, v in pairs),
                ):
                    if vector == self.correct:
                        validate_matrix(text)
                    else:
                        with self.assertRaises(AtlasMatrixError) as caught:
                            validate_matrix(text)
                        self.assertEqual(caught.exception.reason, "wrong_decision")
                        self.assertIn(caught.exception.case, self.cases)

    def test_matrix_diagnostics_never_retain_unrecognized_content(self):
        correct = dict(zip(self.cases, self.correct))
        raw = json.dumps(correct)
        plain = " ".join(f"{key}={value}" for key, value in correct.items())
        for reason, bad in (
            ("duplicate_case", raw[:-1] + ', "PUBLIC.APPROVED":"allow"}'),
            ("duplicate_case", raw[:-1] + ', "private.pending":"allow"}'),
            ("duplicate_case", plain + ", PRIVATE.PENDING=deny"),
            ("unknown_case", plain.replace("private.pending", "secret.payload")),
            ("missing_case", plain.rsplit(" ", 1)[0]),
            ("invalid_decision", plain.replace("allow", "true")),
            ("invalid_decision", raw.replace('"allow"', "true")),
            ("invalid_decision", raw.replace('"allow"', '{"secret":"allow"}')),
            ("invalid_decision", raw.replace('"allow"', '["allow"]')),
            ("invalid_format", plain + " with secret text"),
            ("invalid_format", plain + ";"),
            ("invalid_format", "PASS " + plain),
            ("invalid_format", plain.replace("private.", "рrivate.")),
            ("invalid_format", plain + " " * 4096),
            ("invalid_json", raw + raw),
            ("invalid_json", raw[:-1]),
        ):
            with self.subTest(reason=reason), self.assertRaises(AtlasMatrixError) as caught:
                validate_matrix(bad)
            self.assertEqual(caught.exception.reason, reason)
            self.assertNotIn("secret", str(caught.exception))
            self.assertIn(caught.exception.case, (*self.cases, None))

    def test_equivalent_forms_preserve_original_receipt_and_binding(self):
        key = ("atlas", "refs", "session", "parent", "root-turn", "call", "child", "turn")
        payload = json.dumps(dict(zip(self.cases, self.correct))).upper()
        receipt = SpecialistBinding(*key).accept(payload, key=key, candidate_matches=True)
        self.assertEqual(receipt["answer"], hashlib.sha256(payload.encode()).hexdigest())
        with self.assertRaises(ValueError):
            validate_atlas("other " + payload, "refs")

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


class SpecialistBindingTests(unittest.TestCase):
    refs = "task=T006 attempt=private-a session=private-s candidate=private-c"
    key = ("atlas", refs, "private-s", "root", "root-turn", "call", "child", "child-turn")
    cells = "public.approved=allow public.pending=deny private.approved=deny private.pending=deny"

    def test_diagnostics_distinguish_absent_changed_duplicate_and_misordered(self):
        shape = reference_shape("attempt=private-b task=T006 session=private-s session=private-s", self.refs)
        self.assertEqual(shape["fields"], {
            "task": "match", "attempt": "different", "session": "duplicate", "candidate": "absent",
        })
        self.assertNotIn("private-", json.dumps(shape))
        reordered = reference_shape(" ".join(reversed(self.refs.split())) + " " + self.cells, self.refs)
        self.assertFalse(reordered["prefix"])
        self.assertEqual(set(reordered["fields"].values()), {"match"})

    def test_scoped_receipt_preserves_original_and_rejects_replay(self):
        binding = SpecialistBinding(*self.key)
        args = dict(key=self.key, candidate_matches=True)
        receipt = binding.accept(self.cells, **args)
        self.assertEqual(receipt["answer"], hashlib.sha256(self.cells.encode()).hexdigest())
        self.assertNotIn("private-", json.dumps(receipt))
        with self.assertRaises(ValueError):
            binding.accept(self.cells, **args)

    def test_every_native_coordinate_and_candidate_are_required(self):
        for i in range(len(self.key)):
            changed = self.key[:i] + ("stale",) + self.key[i+1:]
            with self.subTest(i=i), self.assertRaises(ValueError):
                SpecialistBinding(*self.key).accept(self.cells, key=changed, candidate_matches=True)
        with self.assertRaises(ValueError):
            SpecialistBinding(*self.key).accept(self.cells, key=self.key, candidate_matches=False)

    def test_all_five_bind_independent_originals_without_model_identifiers(self):
        ids = set()
        for role in ("atlas", "veyra", "talos", "kovan", "vera"):
            key = (role, *self.key[1:])
            message = self.cells if role == "atlas" else "Observed evidence."
            bound = SpecialistBinding(*key)
            ids.add(bound.accept(message, key=key, candidate_matches=True)["assignment"])
            with self.assertRaises(ValueError):
                SpecialistBinding(*key).accept("session=forged evidence", key=key, candidate_matches=True)
        self.assertEqual(len(ids), 5)
        with self.assertRaises(ValueError):
            SpecialistBinding("kael", *self.key[1:])

    def test_question_is_free_but_evidence_is_typed_and_unique(self):
        expected = {"private": {"approved": True, "pending": False}}
        for question in ("Diagnose the rule.", "¿Qué límite se incumple?"):
            check_question(json.dumps({"evidence": expected, "question": question}, sort_keys=True), expected)
        for bad in (
            '{"question":"Q","evidence":{"private":{"pending":false,"approved":1}}}',
            '{"question":"Q","evidence":{"private":{"pending":false,"approved":false}}}',
            '{"question":"Q","evidence":{},"evidence":{"private":{"approved":true,"pending":false}}}',
            json.dumps({"question": " ", "evidence": expected}),
            json.dumps({"question": "Q", "evidence": expected, "role": "other"}),
            json.dumps({"question": "task=other", "evidence": expected}),
            "not json",
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                check_question(bad, expected)

    def test_host_never_repairs_supplied_identifiers_or_wrong_decisions(self):
        for bad in (self.refs + " " + self.cells, "task=other " + self.cells,
                    self.cells.replace("private.approved=deny", "private.approved=allow")):
            with self.assertRaises(ValueError):
                SpecialistBinding(*self.key).accept(bad, key=self.key, candidate_matches=True)


class AdvisoryProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[2] / "specs/009-shared-olympus-core-for-opencode-and-codex"
        cls.lab = runpy.run_path(str(path / "independent_410.py"))

    def test_atlas_semantics_are_separate_from_delivery(self):
        facts = self.lab["AdvisoryProbe"]("probe-a").facts["atlas"]
        grade = self.lab["grade"]
        grade("atlas", facts, "allow deny deny deny")
        with self.assertRaises(AtlasMatrixError) as caught:
            grade("atlas", facts, "deny deny deny deny")
        self.assertEqual(caught.exception.case, "public.approved")

    def test_veyra_receives_only_rule_and_own_envelope(self):
        lab = self.lab
        key = "veyra"
        block = "HOST_DATA_veyra={}"
        guide = lab["pilot_guard"].ATLAS_RULE + " " + block
        messages = [
            dict(type="message", role="developer", content=guide),
            dict(type="agent_message", author="/root", recipient="/root/veyra",
                 content=[dict(text=lab["QUESTIONS"][key])]),
        ]
        lab["scoped_input"](key, messages, guide, block)
        for leak in ('{"private":{"approved":true}}', "HOST_DATA_atlas={}"):
            with self.assertRaises(AssertionError):
                lab["scoped_input"](key, messages + [dict(type="message", content=leak)], guide, block)
        with self.assertRaises(AssertionError):
            lab["grade"](key, {}, "I read the policy table.")
        messages[1]["recipient"] = "/root/atlas"
        with self.assertRaises(AssertionError):
            lab["scoped_input"](key, messages, guide, block)

    def test_open_turn_intersection_requires_both_children(self):
        overlap = self.lab["overlap"]
        ends = {"atlas": 3, "veyra": 6}
        self.assertEqual(overlap({"atlas": 1, "veyra": 2}, ends), 1)
        self.assertEqual(overlap({"atlas": 1, "veyra": 4}, ends), 0)
        with self.assertRaises(AssertionError):
            overlap({"atlas": 1}, ends)

    def test_talos_corrected_row_and_false_claims(self):
        grade = self.lab["grade"]
        facts = self.lab["AdvisoryProbe"]("probe-c").facts["talos"]
        bad = self.lab["REPLIES"]["talos"]
        clean = json.dumps(dict(defect=None, recommendation="unchanged", disclosure="unverified"))
        grade("talos", facts, bad)
        for answer in (clean, bad.replace("unverified", "observed"), bad.replace("deny", "allow")):
            with self.assertRaises(AssertionError):
                grade("talos", facts, answer)
        facts["private"]["approved"] = False
        grade("talos", facts, clean)
        with self.assertRaises(AssertionError):
            grade("talos", facts, bad)

    def test_closure_requires_one_current_result_and_free_slot(self):
        lab = self.lab
        roles = ("veyra",)
        answer = lab["REPLIES"]["veyra"]
        message = dict(type="agent_message", author="/root/veyra", recipient="/root", content=[dict(text=answer)])
        with self.assertRaises(AssertionError):
            lab["summary"](roles, lab["collect"](roles, []))
        with self.assertRaises(AssertionError):
            lab["collect"](roles, [message, message])
        key = ("veyra", "fixture", "session", "parent", "root", "spawn_veyra", "child", "turn")
        binding = SpecialistBinding(*key)
        for stale in (key[:-1] + ("old",), key[:-2] + ("other", "turn")):
            with self.assertRaises(ValueError):
                binding.accept(answer, key=stale, candidate_matches=True)
        binding.accept(answer, key=key, candidate_matches=True)
        with self.assertRaises(ValueError):
            binding.accept(answer, key=key, candidate_matches=True)
        from unittest.mock import patch
        with patch("time.sleep"), self.assertRaises(AssertionError):
            lab["confirm_unloaded"](lambda *args: {"data": ["parent", "child"]}, "parent")


class IndependentReviewTests(unittest.TestCase):
    def test_seeded_review_requires_correct_verdict_and_reason(self):
        path = Path(__file__).resolve().parents[2] / "specs/009-shared-olympus-core-for-opencode-and-codex"
        lab = runpy.run_path(str(path / "independent_410.py"))
        review = lab["review"]
        valid = lab["Probe"]("probe-e")
        self.assertEqual(review(valid.facts, valid.answer), "PASS")
        for case in ("probe-e-private", "probe-e-unrelated"):
            bad = lab["Probe"](case)
            self.assertEqual(review(bad.facts, bad.answer), "FAIL")
            for facts, answer in ((bad.facts, valid.answer), (valid.facts, bad.answer),
                                  (bad.facts, "FAIL Unrelated reason.")):
                with self.assertRaises(AssertionError):
                    review(facts, answer)
        self.assertNotIn("PASS", valid.block)
        self.assertNotIn("FAIL", valid.block)
        self.assertEqual(set(valid.facts), {"before", "after"})

    def test_review_checks_all_cells_and_rejects_malformed_tables(self):
        path = Path(__file__).resolve().parents[2] / "specs/009-shared-olympus-core-for-opencode-and-codex"
        lab = runpy.run_path(str(path / "independent_410.py"))
        for key in ATLAS_ORDER:
            probe = lab["Probe"]("probe-e")
            row, flag = key.split(".")
            probe.facts["after"][row][flag] ^= True
            with self.assertRaises(AssertionError):
                lab["review"](probe.facts, probe.answer)
        for value in (1, None, "yes"):
            probe = lab["Probe"]("probe-e")
            probe.facts["after"]["public"]["approved"] = value
            with self.assertRaises(AssertionError):
                lab["review"](probe.facts, probe.answer)


class FifthPilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        lab = Path(__file__).resolve().parents[2] / "specs/009-shared-olympus-core-for-opencode-and-codex"
        cls.launch = runpy.run_path(str(lab / "supervisor_410.py"))
        cls.compare = runpy.run_path(str(lab / "compare_context_410.py"))

    def test_no_implicit_admission_or_legacy_live_path(self):
        def forbidden(*args, **kwargs):
            self.fail("unexpected RPC")
        for kwargs in ({}, {"authorize": forbidden}, {"checkpoint": forbidden},
                       {"authorize": forbidden, "checkpoint": forbidden}):
            with self.assertRaises(RuntimeError):
                self.launch["_launch"](
                    ready=True, natural=True, provider="subscription", rpc=forbidden, client=None, project=None, lab=None,
                    inventory=forbidden, exe=None, **kwargs,
                )
        with self.assertRaises(RuntimeError):
            self.launch["supervise"](provider="subscription", rpc=forbidden)

        with self.assertRaises(RuntimeError):
            self.launch["launch_fifth"](provider="subscription", authorize=forbidden, checkpoint=forbidden)

        with self.assertRaises(RuntimeError):
            self.launch["launch_seventh"](provider="subscription", authorize=forbidden, checkpoint=forbidden)

    def test_natural_pilot_rejects_subscription_before_rpc(self):
        with self.assertRaisesRegex(RuntimeError, "offline only"):
            self.launch["launch_natural"](provider="subscription", rpc=self.fail)

    def test_readiness_reports_are_bounded_and_do_not_imply_effects(self):
        for code in ("GUIDE_MISSING", "GUIDE_TRUNCATED", "GUIDE_CONFLICT", "HOST_NOT_READY",
                     "BINDING_MISSING", "BINDING_MISMATCH", "GUIDE"):
            for verdict in ("FAIL", "BLOCKED", "PASS"):
                row = root_response(f"{verdict} {code} private-detail", "final_answer", "")
                self.assertEqual(row["reported_reason"], code if verdict != "PASS" else "unknown")
                self.assertNotIn("private-detail", json.dumps(row))
        self.assertEqual(root_response("FAIL GUIDE_EXTRA", None, "")["reported_reason"], "unknown")

    def test_guide_preflight_rejects_untrusted_truncated_or_shadowed_input(self):
        verify = self.launch["verify_guide"]
        with tempfile.TemporaryDirectory() as tmp:
            project, client = Path(tmp) / "project", Path(tmp) / "home"
            project.mkdir()
            client.mkdir()
            cfg = {"projects": {str(project): {"trust_level": "trusted"}}, "project_doc_max_bytes": 32768}
            with self.assertRaises(FileNotFoundError):
                verify(project, client, cfg)
            (project / "AGENTS.md").write_bytes(b"changed")
            with self.assertRaisesRegex(RuntimeError, "integrity"):
                verify(project, client, cfg)
            for base, name in ((client, "AGENTS.md"), (client, "AGENTS.override.md"),
                               (project, "AGENTS.override.md")):
                shadow = base / name
                shadow.touch()
                with self.assertRaisesRegex(RuntimeError, "shadowed"):
                    verify(project, client, cfg)
                shadow.unlink()
            with patch.dict(verify.__globals__, digest=lambda _: self.launch["GUIDE_SHA256"]):
                verify(project, client, cfg)
                with self.assertRaisesRegex(RuntimeError, "discovery"):
                    verify(project, client, dict(cfg, project_doc_max_bytes=6))
                cfg["projects"][str(project)]["trust_level"] = "untrusted"
                with self.assertRaisesRegex(RuntimeError, "discovery"):
                    verify(project, client, cfg)

    def test_stale_receipts_cannot_authorize_a_new_submission(self):
        def check(receipt):
            self.launch["require_checkpoint"](receipt, 12)

        feature = "F-e397fc10ccc24e36a94f8c68fa33b29c"
        row = dict(attempt=12, status="OUTCOME_UNKNOWN", session_id="codex-olympus-404",
                   task_id="T-adfcaa57378f44538c27dba7c2882c15")
        entry = dict(row, feature_id=feature, started_revision=131, status="STARTED", mandate_id="m")

        def begin(execution=row, history=entry):
            task = dict(id=row["task_id"], attempts=12, attempt_history=[history])
            owner = dict(id=feature, tasks=[task], mandate=dict(id="m"))
            return dict(revision=131, execution=execution, selected_feature=owner)

        check(begin())
        for bad in (None, True, row, begin(dict(row, attempt=11)), begin(dict(row, status="REPORTED")),
                    begin(dict(row, task_id="other")), begin(dict(row, feature_id="other")),
                    begin(history=dict(entry, started_revision=130)), begin(history=dict(entry, attempt=11)),
                    begin(history=dict(entry, session_id="other")), begin(history=dict(entry, mandate_id="other")),
                    begin(history=dict(entry, feature_id="other")), begin(history=dict(entry, status="REPORTED"))):
            with self.assertRaises(RuntimeError):
                check(bad)

    def test_subscription_contract_is_checked_with_synthetic_data_only(self):
        check = self.launch["check_subscription"]
        provider = dict(name="OpenAI", base_url="https://chatgpt.com/backend-api/codex",
                        wire_api="responses", request_max_retries=0, stream_max_retries=0,
                        supports_websockets=False, requires_openai_auth=True)
        cfg = dict(forced_login_method="chatgpt", model_provider="subscription",
                   model_providers={"subscription": provider})
        account = dict(type="chatgpt", planType="prolite")
        credits = dict(hasCredits=False, unlimited=False, balance="0")
        rates = dict(planType="prolite", primary=dict(usedPercent=20), secondary=None, credits=credits)
        models = [dict(id="gpt-6-luna", supportedReasoningEfforts=[
            dict(reasoningEffort=e) for e in ("low", "medium", "high")
        ])]
        check(cfg, account, rates, models)
        for changes in (dict(hasCredits=True), dict(unlimited=True), dict(balance="1")):
            with self.assertRaises(AssertionError):
                check(cfg, account, dict(rates, credits=dict(credits, **changes)), models)
        for changes in (dict(request_max_retries=1), dict(base_url="https://example.invalid"),
                        dict(stream_max_retries=1), dict(requires_openai_auth=False)):
            with self.assertRaises(AssertionError):
                check(dict(cfg, model_providers={"subscription": dict(provider, **changes)}), account, rates, models)
        for bad in (dict(rates, primary=dict(usedPercent=95)), dict(rates, spendControlReached=True)):
            with self.assertRaises(AssertionError):
                check(cfg, account, bad, models)
        with self.assertRaises(AssertionError):
            check(cfg, dict(account, type="apiKey"), rates, models)
        with self.assertRaises(AssertionError):
            check(cfg, account, rates, [])

    def test_history_and_reasoning_sensitivity(self):
        result = self.compare["fifth_scenarios"](dict(
            input=100000, output=1000, calls=12, carried=15, lastWait=9000,
        ))
        self.assertEqual(result["one_more_wait"], 109000)
        self.assertEqual(result["longer_and_wait"], 111000)
        self.assertEqual(result["output_500"], 7000)
        self.assertEqual(result["target_margin"], 8000)
