"""Offline Codex writer checks for the renderer qualification job."""

import os
import tempfile
import threading
import time
import tomllib
import unittest
from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock

from olympus.harnesses.codex.kovan import TOOL, Blocked, Grant, KovanGate, digest, proposal
from olympus.harnesses.codex import kovan_windows
from olympus.harnesses.codex.qualification import Assignment, Host
from olympus.harnesses.codex.tool_catalog import project_request
from scripts.render_harnesses import RenderError, experimental_outputs

BASE = b'{"row":{"flag":false,"other":true}}\n'
RESULT = b'{"row":{"flag":true,"other":true}}\n'


class KovanTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.state = Path(temp.name).resolve() / "private"
        self.root = self.state.parent / "project"
        self.root.mkdir()
        self.state.mkdir()
        self.policy = self.root / "policy.json"
        self.policy.write_bytes(BASE)
        self.assignment = Assignment(
            "task", "attempt", "revision", "kovan", str(self.root), True
        )
        self.g = Grant(
            self.assignment,
            "session",
            "parent",
            "root-turn",
            "spawn",
            "offline",
            "row",
            "flag",
            True,
            digest(BASE),
            digest(RESULT),
            time.monotonic() + 30,
        )
        self.h = Host(
            "read-only",
            "never",
            frozenset({"olympus_policy.set_flag"}),
            frozenset(),
            True,
            True,
            True,
        )
        self.channel = object()
        self.call = {
            "threadId": "child",
            "turnId": "turn",
            "callId": "call",
            "namespace": "olympus_policy",
            "tool": "set_flag",
            "arguments": {"section": "row", "flag": "flag", "value": True},
        }
        self.meta = {
            "id": "child",
            "parentThreadId": "parent",
            "sessionId": "session",
            "agentRole": "kovan",
            "cwd": str(self.root),
            "model": "gpt-6-luna",
            "reasoningEffort": "medium",
            "modelProvider": "offline",
            "status": {"type": "active"},
            "source": {
                "subAgent": {
                    "thread_spawn": {
                        "parent_thread_id": "parent",
                        "depth": 1,
                        "agent_role": "kovan",
                    }
                }
            },
        }
        self.launches = 0

    def ready(self, *, state=None, grant=None):
        gate = KovanGate(grant or self.g, self.h, self.channel, state or self.state)
        gate.observe(
            self.channel,
            "item/completed",
            {
                "threadId": "parent",
                "turnId": "root-turn",
                "item": {
                    "id": "spawn",
                    "type": "subAgentActivity",
                    "kind": "started",
                    "model": "gpt-6-luna",
                    "reasoningEffort": "medium",
                    "agentThreadId": "child",
                },
            },
        )
        gate.observe(
            self.channel, "turn/started", {"threadId": "child", "turn": {"id": "turn"}}
        )
        gate.observe(self.channel, "item/started", self.event("inProgress"))
        self.assertEqual(gate.status, "LIVE")
        return gate

    def event(self, status):
        return {
            "threadId": "child",
            "turnId": "turn",
            "item": self.call
            | {
                "type": "dynamicToolCall",
                "id": "call",
                "status": status,
                "success": status == "completed",
            },
        }

    def submit(self, gate, **overrides):
        def edit(scope):
            self.launches += 1
            self.policy.write_bytes(scope.output)
            return True

        defaults = {
            "connection": self.channel,
            "params": self.call,
            "read": lambda: (self.meta, self.h),
            "authorize": lambda g: g == self.g,
            "editor": edit,
            "verify": lambda: self.policy.read_bytes() == RESULT,
        }
        return gate.handle(**(defaults | overrides))

    def test_editor_requires_only_the_fixed_policy_path_in_the_effective_profile(self):
        client = Mock()
        python = self.state / "python"
        config = tomllib.loads(kovan_windows._profile(python))
        client.rpc.return_value = {"config": config}
        kovan_windows._verify_profile(client, self.root, python)
        writer = config["permissions"]["writer"]
        workspace = writer["filesystem"][":workspace_roots"]
        self.assertEqual(workspace, {"policy.json": "write"})
        for key, mode in ((".", "read"), ("other", "write"), ("policy.json", "read")):
            writer["filesystem"][":workspace_roots"] = {**workspace, key: mode}
            with self.assertRaises(Blocked):
                kovan_windows._verify_profile(client, self.root, python)
        writer["filesystem"][":workspace_roots"] = workspace
        writer["network"] = {"enabled": True}
        with self.assertRaises(Blocked):
            kovan_windows._verify_profile(client, self.root, python)

    def test_independent_writer_rejects_parent_other_child_and_expired_grant(self):
        from unittest.mock import patch

        for actor in ("parent", "other-child"):
            self.assertFalse(self.submit(self.ready(), params=self.call | {"threadId": actor}))
        gate = self.ready()
        with patch("olympus.harnesses.codex.kovan.time.monotonic", return_value=self.g.deadline):
            self.assertFalse(self.submit(gate))
        self.assertEqual(self.launches, 0)
        self.assertEqual(self.policy.read_bytes(), BASE)
        self.assertFalse(gate.owner.exists())
        self.assertFalse(gate.receipt.exists())

    def test_reconciliation_and_restart(self):
        gate = self.ready()
        self.assertTrue(self.submit(gate))
        self.assertFalse(self.submit(gate))
        with self.assertRaises(Blocked):
            gate.reconcile(self.assignment, effects_verified=True, reviewed=True)
        gate.observe(self.channel, "item/completed", self.event("completed"))
        gate.observe(
            self.channel,
            "turn/completed",
            {"threadId": "child", "turn": {"id": "turn", "status": "completed"}},
        )
        with self.assertRaises(Blocked):
            gate.reconcile(self.assignment, effects_verified=True, reviewed=False)
        gate.reconcile(self.assignment, effects_verified=True, reviewed=True)
        self.policy.write_bytes(BASE)
        self.assertFalse(self.submit(self.ready()))
        other = self.state.with_name("another-journal")
        other.mkdir()
        prompt = Mock(return_value=True)
        self.assertFalse(self.submit(self.ready(state=other), authorize=prompt))
        prompt.assert_not_called()
        self.assertFalse(gate.owner.exists())
        self.assertFalse(gate.claim.exists())
        self.assertTrue(gate.original.exists())
        self.assertEqual(self.launches, 1)

    def test_distinct_journals_compete_for_one_workspace_before_launch(self):
        other = self.state.with_name("another-journal")
        other.mkdir()
        first = self.ready()
        second = self.ready(state=other, grant=replace(self.g, assignment=replace(self.assignment,
                                                                               attempt="another")))
        self.assertEqual(first.claim, second.claim)
        barrier = threading.Barrier(2, timeout=5)

        def consent(grant):
            barrier.wait()
            return True

        def compete(gate):
            return self.submit(gate, authorize=consent)

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(compete, (first, second)))
        self.assertEqual(sorted(outcomes), [False, True])
        self.assertEqual(self.launches, 1)
        winner = (first, second)[outcomes.index(True)]
        self.assertEqual(winner.claim.read_bytes(), winner.record)
        self.assertEqual(self.policy.read_bytes(), RESULT)

    def test_interruption_preserves_claim_across_journals_and_rejects_replay(self):
        other = self.state.with_name("another-journal")
        other.mkdir()
        first = self.ready()
        second = self.ready(state=other)
        self.assertFalse(self.submit(first, editor=lambda gate: False))
        self.assertEqual(first.status, "COMPLETION_UNCONFIRMED")
        self.assertEqual(first.inspect_effect(), "MATCHES_BASE")
        self.assertTrue(first.claim.exists())
        self.assertEqual(first.original.read_bytes(), first.receipt.read_bytes())
        self.assertFalse(self.submit(second))
        self.assertEqual(self.launches, 0)
        self.assertEqual(self.policy.read_bytes(), BASE)

    def test_missing_common_receipt_does_not_release_the_original_writer(self):
        gate = self.ready()
        self.assertTrue(self.submit(gate))
        gate.observe(self.channel, "item/completed", self.event("completed"))
        gate.observe(self.channel, "turn/completed", {
            "threadId": "child", "turn": {"id": "turn", "status": "completed"}})
        gate.original.unlink()
        self.assertEqual(gate.inspect_effect(), "UNCONFIRMED")
        with self.assertRaises((Blocked, OSError)):
            gate.reconcile(self.assignment, effects_verified=True, reviewed=True)
        self.assertTrue(gate.claim.exists())
        self.assertTrue(gate.owner.exists())

    def test_observations_cannot_be_replaced_by_arguments(self):
        for field in ("threadId", "turnId", "callId", "namespace", "tool"):
            self.assertFalse(
                self.submit(self.ready(), params=self.call | {field: "other"})
            )
        for args in (
            {"role": "kovan"},
            {"value": 1},
            {"path": "../policy.json"},
            {"flag": "other"},
        ):
            self.assertFalse(
                self.submit(
                    self.ready(),
                    params=self.call | {"arguments": self.call["arguments"] | args},
                )
            )
        self.assertFalse(self.submit(self.ready(), connection=object()))
        self.assertFalse(self.submit(self.ready(), authorize=lambda _: False))
        for field in (
            "sessionId",
            "parentThreadId",
            "agentRole",
            "model",
            "reasoningEffort",
            "modelProvider",
            "cwd",
        ):
            self.assertFalse(
                self.submit(
                    self.ready(),
                    read=lambda f=field: (self.meta | {f: "atlas"}, self.h),
                )
            )
        self.assertEqual(self.launches, 0)

    def test_conflicting_authority_and_host(self):
        for change in (
            {"sandbox": "full-access"},
            {"mcp": frozenset({"other"})},
            {"trusted_disposable": False},
            {"tools": frozenset({"shell"})},
            {"depth_one": False},
            {"reductions_verified": False},
        ):
            with self.assertRaises(Blocked):
                KovanGate(self.g, replace(self.h, **change), self.channel, self.state)
        for grant in (
            replace(self.g, assignment=replace(self.assignment, role="atlas")),
            replace(self.g, deadline=0),
            replace(self.g, result=digest(BASE)),
        ):
            with self.assertRaises(Blocked):
                KovanGate(grant, self.h, self.channel, self.state)

    def test_cancel_after_reservation_preserves_ownership(self):
        gate = self.ready()

        def read():
            if gate.spent:
                gate.revoke()
            return self.meta, self.h

        self.assertFalse(self.submit(gate, read=read))
        self.assertTrue(gate.owner.exists())
        self.g = replace(self.g, assignment=replace(self.assignment, attempt="another"))
        self.assertFalse(self.submit(self.ready()))
        self.assertEqual(self.launches, 0)

    def test_revoked_read_does_not_consume_authorization(self):
        gate = self.ready()

        def read():
            gate.revoke()
            return self.meta, self.h

        self.assertFalse(self.submit(gate, read=read, authorize=lambda _: self.fail("already revoked")))
        self.assertEqual(gate.status, "DENIED")
        self.assertFalse(gate.spent)
        self.assertFalse(gate.owner.exists())
        self.assertEqual(self.launches, 0)

    def test_expiry_during_authorization_never_reserves(self):
        from unittest.mock import patch

        gate = self.ready()
        with patch("olympus.harnesses.codex.kovan.time.monotonic", return_value=self.g.deadline - 1) as clock:
            def authorize(_):
                clock.return_value = self.g.deadline
                return True

            self.assertFalse(self.submit(gate, authorize=authorize))
        self.assertFalse(gate.spent)
        self.assertFalse(gate.owner.exists())
        self.assertEqual(self.launches, 0)

    def assert_unconfirmed(self, gate, verify):
        self.assertFalse(self.submit(gate, verify=verify))
        self.assertEqual(gate.status, "COMPLETION_UNCONFIRMED")
        self.assertTrue(gate.owner.exists())
        self.assertTrue(gate.spent)
        self.assertFalse(self.submit(gate))
        self.assertEqual(self.launches, 1)

    def test_revocation_during_verification_cannot_report_success(self):
        gate = self.ready()

        def verify():
            gate.revoke()
            return True

        self.assert_unconfirmed(gate, verify)

    def test_expiry_during_verification_cannot_report_success(self):
        from unittest.mock import patch

        gate = self.ready()
        with patch("olympus.harnesses.codex.kovan.time.monotonic", return_value=self.g.deadline - 1) as clock:
            def verify():
                clock.return_value = self.g.deadline
                return True

            self.assert_unconfirmed(gate, verify)

    def test_missing_receipt_during_verification_cannot_report_success(self):
        gate = self.ready()

        def verify():
            gate.receipt.unlink()
            return True

        self.assert_unconfirmed(gate, verify)

    def test_lost_reservation_before_editor_stops_launch(self):
        gate = self.ready()

        def read():
            if gate.spent:
                gate.owner.write_bytes(b"unexpected")
            return self.meta, self.h

        self.assertFalse(self.submit(gate, read=read))
        self.assertEqual(gate.status, "COMPLETION_UNCONFIRMED")
        self.assertTrue(gate.spent)
        self.assertEqual(self.launches, 0)
        self.assertEqual(self.policy.read_bytes(), BASE)

    def test_dirty_or_replaced_target(self):
        gate = self.ready()
        self.policy.rename(self.root / "old")
        self.policy.write_bytes(BASE)
        self.assertFalse(self.submit(gate))
        self.assertEqual(self.launches, 0)
        os.link(self.policy, self.root / "alias")
        with self.assertRaises(Blocked):
            self.ready()

    def test_unconfirmed_write_never_retries(self):
        gate = self.ready()
        self.assertFalse(self.submit(gate, verify=lambda: False))
        self.assertEqual(gate.inspect_effect(), "MATCHES_RESULT")
        self.assertEqual(gate.status, "COMPLETION_UNCONFIRMED")
        self.assertTrue(gate.owner.exists())
        self.assertFalse(self.submit(gate))
        self.assertEqual(self.launches, 1)

    def test_changed_effective_host_on_second_read(self):
        gate = self.ready()

        def read():
            h = replace(self.h, sandbox="full-access") if gate.spent else self.h
            return self.meta, h

        self.assertFalse(self.submit(gate, read=read))
        self.assertTrue(gate.receipt.is_file())
        self.assertEqual(self.launches, 0)

    def test_duplicate_spawn_and_terminal_before_delivery(self):
        gate = self.ready()
        gate.observe(
            self.channel,
            "item/completed",
            {
                "threadId": "parent",
                "turnId": "root-turn",
                "item": {"type": "subAgentActivity", "kind": "started", "id": "spawn"},
            },
        )
        self.assertFalse(self.submit(gate))
        gate = self.ready()
        self.assertTrue(self.submit(gate))
        gate.observe(
            self.channel,
            "turn/completed",
            {"threadId": "child", "turn": {"id": "turn", "status": "completed"}},
        )
        self.assertEqual(gate.status, "COMPLETION_UNCONFIRMED")
        self.assertTrue(gate.owner.is_file())

    def test_identical_bytes_on_replaced_file_are_not_verified(self):
        gate = self.ready()

        def replace_file():
            self.policy.rename(self.root / "renamed")
            self.policy.write_bytes(RESULT)
            return True

        self.assertFalse(self.submit(gate, verify=replace_file))
        self.assertEqual(gate.status, "COMPLETION_UNCONFIRMED")

    def test_only_one_boolean(self):
        self.assertEqual(proposal(BASE, "row", "flag", True), RESULT)
        for data in (
            b'{"row":{"flag":true,"flag":false}}\n',
            BASE.replace(b"false", b"0"),
            RESULT,
            b" " * 4100,
        ):
            with self.assertRaises(ValueError):
                proposal(data, "row", "flag", True)

    def test_deferred_function_is_named_only_in_the_mediated_writer(self):
        root = Path(__file__).resolve().parents[2]
        host = dict(launch_dir=".", trusted_root=True, discovery=True, project_doc_max_bytes=32768,
                    models={"gpt-6-luna": ["low", "medium", "high"]})
        function, = TOOL["tools"]
        self.assertIs(function["deferLoading"], True)
        self.assertNotIn("deferLoading", TOOL)
        name = function["name"]
        for options in ({}, {"mediated": True}, {"mediated": True, "host_references": True},
                        {"mediated": True, "host_references": True, "natural": True}):
            rendered = experimental_outputs(root, host, **options)
            found = {path.name for path, content in rendered.items() if name in content}
            self.assertEqual(found, {"kovan.toml"} if options else set())

    def test_opt_in_only_changes_kael_and_kovan(self):
        root = Path(__file__).resolve().parents[2]
        host = {
            "launch_dir": ".",
            "trusted_root": True,
            "discovery": True,
            "project_doc_max_bytes": 32768,
            "models": {"gpt-6-luna": ["low", "medium", "high"]},
        }
        default = experimental_outputs(root, host)
        opted = experimental_outputs(root, host, mediated=True)
        self.assertEqual(
            {k.name for k in default if default[k] != opted[k]},
            {"AGENTS.md", "kovan.toml"},
        )
        self.assertEqual(default, experimental_outputs(root, host))

        # The mediated guide fits a smaller discovery window without truncation.
        limit = len(opted[root / "AGENTS.md"].encode("utf-8"))
        window = dict(host, project_doc_max_bytes=limit)
        self.assertEqual(opted, experimental_outputs(root, window, mediated=True))
        with self.assertRaises(RenderError):
            experimental_outputs(root, window)
        with self.assertRaises(RenderError):
            experimental_outputs(root, dict(window, project_doc_max_bytes=limit - 1), mediated=True)

class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.history = {"type": "message", "role": "user", "content": "role=kovan"}
        self.catalog = {
            "type": "additional_tools",
            "role": "developer",
            "tools": [
                {"type": "namespace", "name": "functions", "tools": [
                    {"type": "custom", "name": "exec", "description": "olympus_policy__set_flag"},
                ]},
                {"type": "namespace", "name": "collaboration", "tools": [
                    {"type": "function", "name": name}
                    for name in ("list_agents", "spawn_agent", "wait_agent")
                ]},
            ],
        }
        self.data = {"input": [self.catalog, self.history], "model": "gpt-6-luna"}

    def test_role_catalogs_preserve_history_and_registered_schema(self):
        for role in ("atlas", "veyra", "talos", "vera"):
            self.assertEqual(project_request(self.data, role)["input"], [self.history])
        kael = project_request(self.data, "kael")["input"][0]["tools"]
        self.assertEqual([ns["name"] for ns in kael], ["collaboration"])
        self.assertEqual([t["name"] for t in kael[0]["tools"]], ["spawn_agent", "wait_agent"])
        writer, = project_request(self.data, "kovan")["input"][0]["tools"]
        call, = writer["tools"]
        self.assertEqual((writer["name"], call["name"]), ("olympus_policy", "set_flag"))
        self.assertFalse(call["parameters"]["additionalProperties"])
        self.assertEqual(set(call["parameters"]["required"]), {"section", "flag", "value"})
        self.assertEqual(len(self.catalog["tools"][1]["tools"]), 3)
        prior = {"type": "function_call", "name": "set_flag", "namespace": "olympus_policy"}
        self.data["input"].append(prior)
        self.assertEqual(project_request(self.data, "kovan")["input"], [self.history, prior])

    def test_missing_ambiguous_or_unexpected_catalog_is_blocked(self):
        for data, role in (
            (self.data, "unknown"),
            (dict(self.data, tools=[self.catalog]), "kael"),
            (dict(self.data, input=[self.history]), "kovan"),
            (dict(self.data, input=[self.catalog, self.catalog]), "kael"),
            (dict(self.data, model="other"), "atlas"),
        ):
            with self.assertRaises(Blocked):
                project_request(data, role)
        self.catalog["tools"][0]["tools"].clear()
        with self.assertRaises(Blocked):
            project_request(self.data, "kovan")
        self.catalog["tools"][1]["tools"].pop()
        with self.assertRaises(Blocked):
            project_request(self.data, "kael")
