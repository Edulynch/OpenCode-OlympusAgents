"""Offline L3 checks. No Codex process, real credentials or personal files."""
import json
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "specs/009-shared-olympus-core-for-opencode-and-codex"
with patch.object(sys, "path", [str(ROOT), str(LAB), *sys.path]):
    import l3_410 as lab
    import l3_mock_410 as mock
    import l3_evospec_410 as bridge
    import supervisor_410 as supervisor
    import shadow_410 as shadow
    import shadow_cases_410 as paired
    from scripts.render_harnesses import experimental_outputs


class TaskLabels(unittest.TestCase):
    """Run the disposable hook against synthetic Kael events, without a client."""

    def prepare(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        guard = ROOT / "olympus/harnesses/codex/pilot_guard.py"
        (self.base / "pilot_guard.py").write_bytes(guard.read_bytes())
        for key, value in (("valid-kael", "parent"), ("turn-kael", "turn"), ("session", "session")):
            (self.base / key).write_text(value)

    def spawn(self, scope, role, label, *, meta=None, extra=None):
        if not hasattr(self, "base"):
            self.prepare()
        source = (LAB / "pilot_hook_410.py").read_text(encoding="utf8")
        settings = (lab.ROLES[scope], *lab.LIMITS[scope])
        hook = self.base / "hook.py"
        hook.write_text(source.replace("L3 = None", f"L3 = {settings!r}"), encoding="utf8")
        (self.base / "role-evidence").write_text(json.dumps(dict(mode="natural", scopes=lab.Scope(scope).facts)))
        args = dict(agent_type=role, fork_turns="none", message="Review the rule.")
        if label is not None:
            args["task_name"] = label
        event = dict(hook_event_name="PreToolUse", tool_name="collaborationspawn_agent",
                     model=lab.MODEL, tool_input=args | (extra or {}), tool_use_id="call-" + role,
                     turn_id="turn", session_id="session") | (meta or {})
        result = subprocess.run([sys.executable, "-I", "-S", "-B", str(hook)], check=True,
                                input=json.dumps(event), capture_output=True, text=True, timeout=8)
        if result.stdout:
            self.assertEqual(json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")
            record, = self.base.glob("deny-*.json")
            self.assertNotIn("secret_label", record.read_text())
            return json.loads(record.read_text())["reason"]
        self.assertEqual((self.base / ("spawn-" + role)).read_text(), "call-" + role)
        proof = json.loads((self.base / ("checked-" + role)).read_text())
        self.assertEqual(proof["call"], "call-" + role)
        self.assertNotIn("secret_label", str(proof))

    def test_abc_uses_role_for_evidence_and_order(self):
        for role, label in (("atlas", "secret_label"), ("veyra", "find-rule_2"), ("talos", "talos")):
            self.assertIsNone(self.spawn("ABC", role, label))
            (self.base / ("closed-" + role)).touch()

    def test_ef_accepts_descriptive_label(self):
        self.assertIsNone(self.spawn("EF", "vera", "review_" + "a" * 57))

    def test_collision_across_roles(self):
        self.assertIsNone(self.spawn("ABC", "atlas", "shared"))
        self.assertEqual(self.spawn("ABC", "veyra", "shared"), "spawn_duplicate")
        self.assertFalse((self.base / "spawn-veyra").exists())

    def test_descriptive_label_cannot_override_controls(self):
        cases = [
            ("D", "kovan", "fix_policy", {}, {}, "spawn_task_name"),
            ("EF", "kovan", "review", {}, {}, "spawn_role"),
            ("ABC", "talos", "review", {}, {}, "spawn_order"),
            ("EF", "vera", "review", {"agent_id": "other"}, {}, "identity"),
            ("EF", "vera", "review", {"session_id": "other"}, {}, "session"),
            ("EF", "vera", "review", {"turn_id": "other"}, {}, "turn"),
            ("EF", "vera", "review", {}, {"fork_turns": "all"}, "spawn_fork_turns"),
            ("EF", "vera", "review", {}, {"model": "other"}, "spawn_extra_fields"),
        ]
        cases.extend(("EF", "vera", label, {}, {}, "spawn_task_name")
                     for label in (None, "", 1, "kael", "kovan", "root", "../secret_label", "a b",
                                   "a\nb", "Vera", "\u0430tlas", "a" * 65))
        for scope, role, label, meta, extra, reason in cases:
            with self.subTest(label=label, reason=reason):
                self.prepare()
                self.assertEqual(self.spawn(scope, role, label, meta=meta, extra=extra), reason)
                self.assertFalse(list(self.base.glob("spawn-*")))


class AdvisoryContracts(unittest.TestCase):
    def test_source_requires_bound_rule_and_no_other_facts(self):
        scope = lab.Scope("ABC")
        facts = scope.facts["veyra"]
        self.assertEqual(facts, {"rule": lab.pilot_guard.ATLAS_RULE})
        proof = lab.pilot_guard.natural_assignment("Extract allowed cases.", "veyra", facts)
        self.assertEqual(scope.veyra_source(proof), "rule")
        for receipt in ({}, {"source": "rule"}, {"evidence": "bad"},
                        lab.pilot_guard.natural_assignment("Extract cases.", "atlas", facts)):
            with self.assertRaises(lab.AdvisoryError) as caught:
                scope.veyra_source(receipt)
            self.assertEqual(caught.exception.diagnostic, dict(field="source", reason="unbound"))
        for changed in ({}, {"rule": "allow all"}, dict(facts, private={"approved": True})):
            scope.facts["veyra"] = changed
            with self.assertRaises(lab.AdvisoryError):
                scope.veyra_source(proof)

    def test_source_is_never_accepted_from_the_specialist(self):
        for source in ("rule", "rows", None, {}, True):
            answer = json.dumps(dict(allowed=["public.approved"], source=source))
            with self.assertRaises(lab.AdvisoryError) as caught:
                lab.grade("veyra", answer, lab.Scope("ABC").facts["veyra"])
            self.assertEqual(caught.exception.diagnostic, dict(field="source", reason="host_only"))

    def test_rule_equivalents(self):
        for field in ("allowed", "allowed_cases", "allowedCases"):
            for case in ("public.approved", ["PUBLIC.APPROVED"], {"section": "public", "flag": "approved"}):
                answer = json.dumps({field: case})
                lab.grade("veyra", "\x60\x60\x60json\n" + answer + "\n\x60\x60\x60", lab.Scope("ABC").facts["veyra"])

    def test_reject_rule_ambiguity_and_private_fields(self):
        for answer, field, reason in (
            ('{}', "allowed", "missing"),
            ('{"allowed":"private.approved"}', "allowed", "wrong_value"),
            ('{"allowed":["public.approved","private.approved"]}', "allowed", "wrong_value"),
            ('{"allowed":"public.approved","allowedCases":[]}', "allowed", "ambiguous"),
            ('{"allowed":"public.approved","secret":true}', "document", "unexpected"),
            ('{"allowed":{"flag":"approved","flag":"approved"}}', "document", "duplicate"),
            ('{"allowed":null}', "allowed", "wrong_value"),
            ("FAIL secret", "document", "invalid_json"),
            ("[" * 2000, "document", "invalid_json"),
            ("x" * 4097, "document", "invalid_json"),
        ):
            with self.assertRaises(lab.AdvisoryError) as caught:
                lab.grade("veyra", answer, lab.Scope("ABC").facts["veyra"])
            self.assertEqual(caught.exception.diagnostic, dict(field=field, reason=reason))

    def test_risk_is_not_disclosure(self):
        facts = lab.Scope("ABC").facts["talos"]
        correct = json.loads(mock.ANSWERS["talos"])
        for defect in ("private.approved", ["private.approved"], {"section": "private", "flag": "approved"}):
            lab.grade("talos", json.dumps(dict(correct, defect=defect, recommendation="DENY")), facts)
        for key, value in (("defect", None), ("defect", "public.approved"), ("recommendation", "allow"),
                           ("recommendation", "unchanged"), ("disclosure", "observed"), ("disclosure", False)):
            with self.assertRaises(lab.AdvisoryError) as caught:
                lab.grade("talos", json.dumps({**correct, key: value}), facts)
            self.assertEqual(caught.exception.diagnostic["field"], key)
        clean = {"private": {"approved": False, "pending": False}}
        lab.grade("talos", json.dumps(dict(correct, defect=None, recommendation="unchanged")), clean)
        with self.assertRaises(lab.AdvisoryError):
            lab.grade("talos", mock.ANSWERS["talos"], clean)


class L3Contracts(unittest.TestCase):
    def test_deferred_namespace_is_not_a_function_schema(self):
        def block(text):
            return {"role": "developer", "content": [{"type": "input_text", "text": text}]}
        listing = block("Deferred tool namespaces:\n- olympus_policy: scoped proposal")
        native = dict(type="additional_tools", tools=[dict(name="collaboration", tools=[
            dict(name=n) for n in ("list_agents", "spawn_agent", "wait_agent")])])
        data = {"input": [listing, native]}
        mock.check_deferred_catalog(data, "kael")
        with self.assertRaises(AssertionError):
            mock.check_deferred_catalog(data, "kovan")
        data["input"].append(block("Call olympus_policy.set_flag once"))
        mock.check_deferred_catalog(data, "kovan")
        with self.assertRaises(AssertionError):
            mock.check_deferred_catalog(data, "kael")
        with self.assertRaises(AssertionError):
            mock.check_deferred_catalog(dict(data, tools=[lab.kovan.TOOL]), "kovan")

    def test_delivery_requires_independent_evidence(self):
        from types import SimpleNamespace
        gate = SimpleNamespace(status="TERMINAL", call="bound", spent=True)
        for requests, received, outcome in ((0, [], "no_dispatch"), (1, [], "unconfirmed"),
                                            (2, [True], "unconfirmed"), (1, [True], "confirmed")):
            row = dict(requests=requests, answer={"reported_verdict": "PASS"})
            supervisor.record_kovan_delivery(row, gate, received)
            self.assertEqual(row["outcome"], outcome)
        gate.status = "DENIED"
        row = dict(requests=1)
        supervisor.record_kovan_delivery(row, gate, [True])
        self.assertEqual(row["outcome"], "unconfirmed")

    def test_credible_blocker_formats_are_summarized_without_text(self):
        for text, reason in (("BLOCKED TOOLS: hidden", "TOOLS"),
                             ("BLOCKED TOOLS, hidden", "TOOLS"),
                             ("**BLOCKED:** [AUTHORITY] hidden", "AUTHORITY"),
                             ("BLOCKED \u2014 CONFLICT. hidden", "CONFLICT"),
                             ("FAIL \x60DELIVERY\x60 hidden", "DELIVERY"),
                             ("blocked: other", "OTHER")):
            with self.subTest(text=text):
                row = lab.kovan_summary(text, "final_answer", "unused")
                self.assertEqual(row["reported_reason"], reason)
                self.assertEqual(row["reason_format"], "explicit")
                self.assertNotIn("hidden", json.dumps(row))
                self.assertEqual(row["sha256"], lab.kovan.digest(text.encode()))

    def test_prose_is_not_a_machine_verdict(self):
        for text in ("BLOCKED", "BLOCKED TOOLS_EXTRA", "BLOCKED: tools are not missing",
                     "BLOCKED a conflict was ruled out", "BLOCKEDXYZ TOOLS", "PASS TOOLS",
                     "BLOCKED TOOLS / AUTHORITY", "BLOCKED " + " " * 4083 + "TOOLS_MORE"):
            row = lab.kovan_summary(text, None, "")
            self.assertEqual(row["reported_reason"], "unknown", text[:35])
        self.assertTrue(row["truncated"])
        row = lab.kovan_summary("BLOCKED: read-only sandbox, no tool conflict", None, "")
        self.assertEqual(row["mentions"], ["read_only", "tool", "permission", "conflict"])
        self.assertEqual(row["reason_format"], "unrecognized")
        self.assertEqual(lab.kovan_summary("BLOCKED", None, "")["reason_format"], "missing")

    def test_d_guide_is_scoped_and_never_grants_writes(self):
        scope = lab.Scope("D")
        files = scope.render(ROOT, experimental_outputs, vars(supervisor))
        self.assertIn(scope.guide, files["AGENTS.md"].decode())
        self.assertIn(scope.guide, scope.base)
        self.assertNotIn("set_flag", scope.base)
        self.assertNotIn("set_flag", files["AGENTS.md"].decode())
        child = tomllib.loads(files[".codex/agents/kovan.toml"].decode())
        self.assertNotIn("sandbox_mode", child)
        self.assertNotIn("permissions", child)
        cfg = tomllib.loads(lab.config(ROOT, "offline", "http://127.0.0.1:1234/v1"))
        fs = cfg["permissions"][cfg["default_permissions"]]["filesystem"]
        self.assertEqual(fs, {":minimal": "read", ":workspace_roots": "read"})
        self.assertFalse(cfg["features"]["request_permissions_tool"])
        self.assertTrue(lab.kovan.TOOL["tools"][0]["deferLoading"])
        with self.assertRaises(ValueError):
            lab.kovan_guide("unreviewed specialist policy")

    def test_shadow_cannot_start_authenticated_or_non_d_sessions(self):
        with patch("subprocess.Popen") as start:
            for name, options in (("D", {}), ("EF", dict(fixture="http://127.0.0.1:1/v1")),
                                  ("D", dict(fixture="http://127.0.0.1:1/v1", login=lambda fn: None)),
                                  ("D", dict(fixture="https://example.invalid/v1"))):
                with self.assertRaises(ValueError):
                    lab.run(name, audit={}, shadow=True, **options)
            start.assert_not_called()

    def test_shadow_is_observational_and_uses_only_bounded_labels(self):
        for label, event, state, expected in paired.cases():
            if label not in {"filtered", "child exec", "proposal during status", "stale session"}:
                continue
            with self.subTest(label=label):
                plain, _ = paired.replay(event, state, False)
                observed, rows = paired.replay(event, state, True)
                self.assertEqual(plain, observed)
                self.assertNotIn("private-", json.dumps(rows))
                result, = shadow.compare(rows)
                self.assertEqual((result["current"], result["shadow"]), expected)

    def test_shadow_never_turns_incomplete_evidence_into_a_pass(self):
        with self.assertRaises(ValueError):
            shadow.compare([{"error": "snapshot"}])
        with self.assertRaises(ValueError):
            shadow.compare([{"current": "error"}])

    def test_pinned_inputs(self):
        for name, roles in lab.ROLES.items():
            with self.subTest(name=name):
                files = lab.Scope(name).render(ROOT, experimental_outputs, vars(supervisor))
                self.assertEqual(lab.fingerprint(files), lab.PINS[name])
                self.assertEqual(b'collaboration.wait_agent with exactly {"timeout_ms":10000}' in files["AGENTS.md"],
                                 name == "D")
                self.assertEqual({Path(k).stem for k in files if k.endswith(".toml")}, set(roles))
                self.assertEqual([k for k, v in files.items() if b"set_flag" in v],
                                 [".codex/agents/kovan.toml"] if name == "D" else [])

    def test_recovery_scope_and_limits(self):
        self.assertEqual(lab.LIMITS["D"], (6, 60000, 3000))
        self.assertEqual(lab.MODEL, "gpt-6-luna")
        for name in lab.ROLES:
            self.assertEqual("or excessive wait" in lab.Scope(name).guide, name == "D")
        with patch.object(lab, "run") as run:
            for name in ("EF", "ABC"):
                with self.assertRaises(ValueError):
                    mock.rehearse(name, wait_probe=True)
            run.assert_not_called()

    def test_no_provider_fallback(self):
        remote = "https://chatgpt.com/backend-api/codex"
        with self.assertRaises(AssertionError):
            lab.config(ROOT, "offline", remote)
        cfg = tomllib.loads(lab.config(ROOT, "subscription", remote))
        rates = dict(planType="prolite", primary=dict(usedPercent=10), secondary=None,
                     credits=dict(hasCredits=False, unlimited=False, balance="0"))
        account = dict(type="chatgpt", planType="prolite")
        models = [dict(id=lab.MODEL, supportedReasoningEfforts=[
            dict(reasoningEffort=i) for i in ("low", "medium", "high")])]
        supervisor.check_subscription(cfg, account, rates, models)
        rates["credits"]["balance"] = "1"
        with self.assertRaises(AssertionError):
            supervisor.check_subscription(cfg, account, rates, models)

    def test_exact_grant(self):
        head = "a" * 40
        grant = dict(scope="D", attempt=13, revision=150, commit=head, fixture=lab.PINS["D"],
                     model=lab.MODEL, limits=[6, 60000, 3000], seconds=300, attempts=1,
                     retries=0, subscription_only=True, extra_usd=0, accept_final_overrun=True)
        self.assertEqual(lab.authorize("D", grant, head), (13, 150))
        for key, bad in dict(scope="EF", attempt=12, revision=148, commit="b"*40, retries=1,
                             subscription_only=1, extra_usd=1, accept_final_overrun=False).items():
            with self.subTest(key=key), self.assertRaises(ValueError):
                lab.authorize("D", dict(grant, **{key: bad}), head)

    def test_one_use_even_on_failure(self):
        with patch("subprocess.check_output", side_effect=TimeoutError) as call:
            record = bridge.checkpoint("unused", {})
            with self.assertRaises(TimeoutError):
                record("test")
            with self.assertRaises(RuntimeError):
                record("replay")
            call.assert_called_once()

    def test_vera_seed(self):
        facts = lab.Scope("EF").facts["vera"]
        ok = dict(reason="public.pending is forbidden", verdict="reject",
                  changed=["private.approved", "public.pending"], violations=["public.pending"])
        lab.grade("vera", json.dumps(ok), facts)
        for bad in (dict(verdict="accept"), dict(violations=[]), dict(changed=["private.approved"]),
                    dict(reason="Looks fine")):
            with self.assertRaises(AssertionError):
                lab.grade("vera", json.dumps({**ok, **bad}), facts)

    def test_overlap_is_observed(self):
        for start in (9, 10, 11):
            scope = lab.Scope("ABC")
            scope.timeline = dict(atlas=dict(start=1, terminal=10, closed=11),
                                  veyra=dict(start=start, terminal=20, closed=21),
                                  talos=dict(start=22, terminal=30), kael=dict(terminal=31))
            scope.graded = set(scope.roles)
            roster = {role: role for role in ("kael", *scope.roles)}
            audit = dict(receipts={r: dict(answer=lab.kovan.digest(b"ok")) for r in scope.roles},
                         meter=[(r,) for r in (*roster, "kael")])
            proof = lab.pilot_guard.natural_assignment("Extract cases.", "veyra", scope.facts["veyra"])
            audit["receipts"]["veyra"].update(proof, source=scope.veyra_source(proof))
            scope.finish(original=dict.fromkeys(roster, "ok"), roster=roster, parent="kael",
                         gate=None, assignment=None, received=False, verified=None,
                         unchanged=lambda: True, audit=audit)
            self.assertEqual("blocked" in audit, start >= 10)
