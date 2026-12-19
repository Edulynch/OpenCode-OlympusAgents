"""Offline L3 checks. No Codex process, real credentials or personal files."""
import json
import sys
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
            scope.finish(original=dict.fromkeys(roster, "ok"), roster=roster, parent="kael",
                         gate=None, assignment=None, received=False, verified=None,
                         unchanged=lambda: True, audit=audit)
            self.assertEqual("blocked" in audit, start >= 10)
