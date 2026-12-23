"""Use existing projects without writing into them or consulting a Codex account."""

from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import time
import tomllib
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from olympus import cli
from olympus.harnesses.codex import changes, work_budget, work_client, work_session
from scripts import render_harnesses as renderer


ROOT = Path(__file__).resolve().parents[2]
EDIT = dict(file="lib/math.py", search="return price + count", replace="return price * count")


class WorkTests(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory(prefix="Olympus task ")
        self.addCleanup(area.cleanup)
        self.area = Path(area.name).resolve()
        self.project = self.area / "mi proyecto Ω"
        (self.project / "lib").mkdir(parents=True)
        (self.project / ".codex").mkdir()
        (self.project / ".codex/config.toml").write_bytes(b"unrelated")
        (self.project / ".env").write_bytes(b"secret-sentinel")
        (self.project / "AGENTS.md").write_bytes(b"existing")
        self.source = self.project / EDIT["file"]
        self.source.write_bytes(changes.BOM + b"def total(price, count):\r\n    return price + count")
        self.selection = [("edit", EDIT["file"]), ("context", "AGENTS.md"), ("new", "tests/sí más.py")]
        self.inputs = changes.snapshot(self.project, self.selection, renderer)

    def command(self, *args, ok=True):
        stream = StringIO()
        with redirect_stdout(stream):
            status = cli.main(["codex", *args, "--json"])
        self.assertEqual(ok, status == 0, stream.getvalue())
        self.assertNotIn("secret-sentinel", stream.getvalue())
        return json.loads(stream.getvalue())

    def test_shared_budget_preview_and_invalid_thresholds(self):
        args = ["work", "--target", str(self.project), "--file", EDIT["file"], "--task", "Repair"]
        with patch.object(work_client, "run", side_effect=AssertionError):
            self.assertNotIn("budget", self.command(*args))
            view = self.command(*args, "--budget", "8", "90000", "4000")
            self.assertEqual(view["budget"], dict(requests=8, input=90000, output=4000))
            self.command(*args, "--budget", "8", "0", "4000", ok=False)

    def test_scoped_route_uses_effect_not_a_specialist_name(self):
        with patch.object(work_client, "run", side_effect=AssertionError):
            for option, path, task, target in (
                ("--file", EDIT["file"], "Corrige el total", "kovan"),
                ("--new", "zero.py", "Cover zero quantity", "kovan"),
                ("--context", EDIT["file"], "Explain Kovan's calculation", None),
            ):
                with self.subTest(option=option):
                    view = self.command("work", "--target", str(self.project), option, path, "--task", task)
                    info = view["capability"]
                    self.assertEqual(view["delegation_policy"], "strict" if target else "advisory")
                    self.assertEqual((info["role"], info["target_role"], info["dispatch"]),
                                     ("kael", target, False))
                    mode = "edit" if option == "--file" else option[2:]
                    sources = changes.snapshot(self.project, [(mode, path)], renderer)
                    session = work_session.Session(sources, task, renderer.EXPERIMENTAL_EFFORTS)
                    client = Mock()
                    client.rpc.side_effect = changes.WorkError("stop before turn")
                    with self.assertRaises(changes.WorkError):
                        session.start(client, self.project, "offline")
                    request = client.rpc.call_args.kwargs
                    guide = work_session.render(ROOT, renderer, session.writable)["AGENTS.md"]
                    policy = renderer.read_text(ROOT / "olympus/harnesses/codex/code-authorship.md").strip()
                    self.assertEqual(guide.count(policy), 1)
                    route = work_session.assignment(target is not None)
                    self.assertNotEqual(route, work_session.assignment(target is None))
                    self.assertIn(route, guide)
                    self.assertIn(route, request["developerInstructions"])
                    self.assertNotIn(task, request["developerInstructions"])
                    tools = request["dynamicTools"][0]["tools"]
                    self.assertEqual(any(t["name"] == "propose" for t in tools), bool(target))

    def test_shared_budget_pairs_receipts_before_allowing_more_work(self):
        guard = work_budget.Budget([2, 100, 20], {})
        guard.prepare(self.area, {})
        root = guard.root
        before = dict(hook_event_name="PreModelRequest", thread_id="root", model=work_session.MODEL,
                      session_id="session", turn_id="turn",
                      attempt_number=1, kind="sampling", request_id="one")
        for invalid in (dict(attempt_number=2), dict(kind="compact"), dict(model="other"), dict(agent_type="vera")):
            with self.assertRaises(ValueError):
                work_budget.admit(root, {**before, **invalid})
        work_budget.admit(root, before)
        after = dict(before, hook_event_name="PostModelRequest", status="completed",
                     token_usage=dict(input_tokens=40, output_tokens=3))
        for invalid in (dict(token_usage=None), dict(request_id="wrong"), dict(status="failed")):
            with self.assertRaises(ValueError):
                work_budget.admit(root, {**after, **invalid})
        child = dict(request_id="two", agent_type="kovan", thread_id="child", turn_id="child-turn")
        worker = threading.Thread(target=work_budget.admit, args=(root, {**before, **child}))
        worker.start()
        worker.join(.1)
        self.assertTrue(worker.is_alive())
        work_budget.admit(root, after)
        worker.join(3)
        self.assertFalse(worker.is_alive())
        work_budget.admit(root, {**after, **child})
        self.assertEqual(work_budget.totals(work_budget.meter(root)), dict(requests=2, input=80, output=6))
        with self.assertRaisesRegex(ValueError, "budget exhausted"):
            work_budget.admit(root, dict(before, request_id="three"))

    def request(self, *, role="kovan", effect="write", option="--file", ok=True, extra=(), **overrides):
        values = dict(trusted_root=self.project.as_posix(), task="Repair", actor=role,
                      parent="user" if role == "kael" else "kael", effect=effect, path=EDIT["file"],
                      mode="assisted", sandbox="workspace-write", approval="on-request", native="allow",
                      inherited=[])
        routes = dict(kael=["read", "delegate"], atlas=["read"], veyra=["read"],
                      kovan=["read", "edit"], vera=[], talos=[])
        tools = overrides.pop("tools", routes)
        edits = overrides.pop("edits", [])
        values.update(overrides)
        host = self.area / "host.toml"
        lines = [f"{k} = {json.dumps(v, ensure_ascii=False)}" for k, v in values.items()]
        lines += ["[tools]"] + [f"{k} = {json.dumps(v)}" for k, v in tools.items()]
        for edit in edits:
            lines += ["[[edits]]"] + [f"{k} = {json.dumps(v)}" for k, v in edit.items()]
        host.write_text("\n".join(lines), encoding="utf-8")
        with patch.object(subprocess, "Popen", side_effect=AssertionError("unexpected launch")):
            result = self.command("assess", "--target", str(self.project), "--task", "Repair",
                                  "--host", str(host), option, EDIT["file"], *extra, ok=ok)
        self.assertFalse(result["write_granted"])
        self.assertFalse(result["project_modified"])
        return result

    def test_native_actor_effect_matrix(self):
        matrix = {"kael": ("scope", "delegate", "read"), "atlas": ("plan", "read"), "veyra": ("read",),
                  "kovan": ("read", "propose", "write"), "vera": ("review",), "talos": ("audit",)}
        for role, allowed in matrix.items():
            for effect in ("scope", "delegate", "plan", "read", "write", "propose", "review", "audit", "shell"):
                with self.subTest(role=role, effect=effect):
                    result = self.request(role=role, effect=effect, ok=effect in allowed,
                                          option="--file" if effect in ("write", "propose") else "--context")
                    self.assertEqual(result["decision"], "assisted" if effect in allowed else "deny")

    def test_native_denial_and_conflicts(self):
        for flag in ("--run", "--execute"):
            self.command("assess", "--target", str(self.project), "--task", "Repair", flag, ok=False)
        for native in ("deny", "cancelled", "pending", "expired"):
            with patch("olympus.harnesses.codex.scope.snapshot", side_effect=AssertionError("unexpected read")):
                result = self.request(native=native, ok=False)
            self.assertEqual(result["decision"], native)
            self.assertEqual(result["capability"]["readiness"], "BLOCKED")
            self.assertEqual(result["capability"]["native_consent"], native)
            self.assertFalse(result["capability"]["dispatch"])
            self.assertNotIn("alternative", result)
        with patch.dict(os.environ, {"CODEX_HOME": str(self.project)}):
            self.assertEqual(self.request(ok=False)["decision"], "scope_mismatch")
        for conflict in (dict(task="another"), dict(parent="atlas"), dict(path="other.py"),
                         dict(trusted_root=self.area.as_posix()), dict(option="--context"),
                         dict(sandbox="danger-full-access"), dict(approval="unknown"),
                         dict(native="unknown"), dict(tools={}), dict(inherited=["mcp.edit"]),
                         dict(extra=("--context", "AGENTS.md"))):
            self.request(ok=False, **conflict)
        for role in ("kael", "atlas", "veyra", "kovan", "vera", "talos"):
            tools = {key: [] for key in ("kael", "atlas", "veyra", "kovan", "vera", "talos")}
            tools["kovan"] = ["edit"]
            tools[role].append("apply_patch")
            self.assertEqual(self.request(tools=tools, ok=False)["decision"], "unverified_routes")
        self.assertEqual(self.request(mode="exclusive", ok=False)["decision"], "exclusive_unverified")
        tools = {key: [] for key in ("kael", "atlas", "veyra", "kovan", "vera", "talos")}
        for sandbox in ("workspace-write", "read-only"):
            blocked = self.request(sandbox=sandbox, tools=tools, ok=False)
            self.assertEqual(blocked["decision"], "write_unavailable")
            self.assertIn("alternative", blocked)

    def test_optional_role_loss_restricts_only_dependent_assessments(self):
        tools = {"kael": ["read", "delegate"]}
        read = dict(role="kael", effect="read", option="--context", tools=tools)
        self.assertEqual(self.request(**read)["decision"], "assisted")
        self.assertEqual(self.request(**{**read, "effect": "delegate"}, ok=False)["decision"],
                         "unverified_routes")
        self.assertEqual(self.request(tools=tools, ok=False)["decision"], "unverified_routes")
        for extra in ("apply_patch", "test_alias", "network"):
            tools["kael"] = ["read", extra]
            self.assertEqual(self.request(**read, ok=False)["decision"], "unverified_routes")
        tools["kael"] = ["read"]
        self.assertEqual(self.request(**read, inherited=["mcp"], ok=False)["decision"], "unverified_routes")

    def test_native_proposals_are_explicit_bounded_and_never_applied(self):
        before = {p: p.read_bytes() for p in self.project.rglob("*") if p.is_file()}
        result = self.request(effect="propose", edits=[EDIT], sandbox="read-only",
                              tools=dict(kael=["delegate"], atlas=[], veyra=[], kovan=["read"], vera=[], talos=[]))
        self.assertIn("+    return price * count", result["proposal"])
        for edits in ([EDIT, EDIT], [dict(EDIT, file="AGENTS.md")], [dict(EDIT, search="missing")]):
            self.assertNotIn("proposal", self.request(effect="propose", edits=edits, ok=False))
        self.assertNotIn("proposal", self.request(edits=[EDIT], ok=False))
        self.assertEqual(before, {p: p.read_bytes() for p in self.project.rglob("*") if p.is_file()})

    def test_ordinary_cli_never_starts_a_turn_and_preserves_the_user_tree(self):
        before = {p: p.read_bytes() for p in self.project.rglob("*") if p.is_file()}
        args = ["work", "--target", str(self.project), "--task", "Corregir", "--file", EDIT["file"]]
        with patch.object(subprocess, "Popen", side_effect=AssertionError("unexpected client")):
            result = self.command(*args, "--context", "AGENTS.md", "--new", "tests/sí más.py")
            self.assertEqual("preview", result["mode"])
            self.assertEqual("isolated_proposal", result["route"])
            self.assertEqual({"edit", "context", "new"}, {x["access"] for x in result["files"]})
            self.assertNotIn("return price", json.dumps(result))
            self.assertEqual("preview", self.command("login")["mode"])
            self.assertEqual("preview", self.command("logout")["mode"])
            for invalid in (["--execute"], ["--host", "fake"], ["--file", EDIT["file"]], ["--context", ".env"],
                            ["--task", "second"], ["--evidence", "private"], ["--new", "AGENTS.md"]):
                self.command(*args, *invalid, ok=False)
            self.command("doctor", "--target", str(self.project), "--run", ok=False)
            self.command("work", "--task", "inspect", "--run", ok=False)
            self.command("work", "--target", str(self.project), "--task", "inspect", "--run", ok=False)
            self.command("login", "--execute", ok=False)
            self.command("logout", "--target", str(self.project), "--execute", ok=False)
            self.command("install", "--file", "foo", "--target", str(self.project), ok=False)
        self.assertEqual(before, {p: p.read_bytes() for p in self.project.rglob("*") if p.is_file()})

    def test_reject_non_sources_credential_names_aliases_and_ambiguous_access(self):
        for name in ("../other", "..\\x", ".env", ".git/config", ".codex/agents/other.toml", "a\nb.py",
                     "auth.json", "keys/foo.pem", "/absolute", "foo:other", "C:\\other", "CON.txt",
                     "nested/.npmrc", "directory./info", "AGENTS.md", "x//a", "lib/MATH.PY", "lib/math.py/new"):
            with self.subTest(name=name), self.assertRaises(changes.WorkError):
                changes.snapshot(self.project, self.selection + [("new", name)], renderer)
        for data in (b"binary\0", b"\xff", b"\x1b[34m", b"a\nb\r\n", b"x" * (changes.MAX_BYTES + 1)):
            self.source.write_bytes(data)
            with self.assertRaises(changes.WorkError):
                changes.snapshot(self.project, self.selection, renderer)
        self.source.write_bytes(b"valid")
        os.link(self.source, self.area / "other-link")
        with self.assertRaises(changes.WorkError):
            changes.snapshot(self.project, self.selection, renderer)

    def test_escape_via_link_to_an_unselected_directory(self):
        external = self.area / "elsewhere"
        external.mkdir()
        (external / "other").write_bytes(b"unselected")
        try:
            (self.project / "alias").symlink_to(external, target_is_directory=True)
        except OSError as error:
            self.skipTest(str(error))
        with self.assertRaises(changes.WorkError):
            changes.snapshot(self.project, [("context", "alias/other")], renderer)

    def test_git_applies_exact_edits_in_new_and_existing_files(self):
        injected = "--- /dev/null\n+++ b/unselected\n@@ -0,0 +1 @@\n+hello\n"
        edits = [EDIT, dict(file="tests/sí más.py", search="", replace=injected)]
        diff, paths = changes.proposal(self.inputs, edits)
        self.assertEqual([e["file"] for e in edits], paths)
        old = self.source.read_bytes()
        self.assertEqual(old, self.inputs[EDIT["file"]].encode(self.inputs[EDIT["file"]].text))
        git = ["git", "-c", "core.autocrlf=false", "apply"]
        env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        for args in (["--check"], []):
            subprocess.run([*git, *args, "-"], input=diff, cwd=self.project, env=env, check=True)
        self.assertEqual(old.replace(b"price + count", b"price * count"), self.source.read_bytes())
        self.assertEqual(injected.encode(), (self.project / "tests/sí más.py").read_bytes())
        self.assertFalse((self.project / "unselected").exists())

    def test_model_cannot_add_paths_repeat_anchors_or_rewrite_an_earlier_replacement(self):
        for edits in ([], [EDIT, EDIT], [EDIT, dict(EDIT, search="price * count")],
                      [dict(EDIT, search="price")], [dict(EDIT, search="")], [dict(EDIT, search="missing")],
                      [dict(EDIT, file="AGENTS.md")], [dict(EDIT, file="../injected.py")],
                      [dict(EDIT, replace="\x00")], [dict(EDIT, replace="\u202e")],
                      [dict(EDIT, file="tests/sí más.py")], [dict(EDIT, extra=True)], [dict(EDIT, replace=False)]):
            with self.subTest(edits=edits), self.assertRaises(changes.WorkError):
                changes.proposal(self.inputs, edits)

    def test_codex_work_uses_core_roster_and_removes_proposal_from_advice_only(self):
        rendered = work_session.render(ROOT, renderer, False)
        self.assertEqual(set(rendered), {"AGENTS.md", *(
            f".codex/agents/{r}.toml" for r in renderer.EXPERIMENTAL_EFFORTS)})
        for role, effort in renderer.EXPERIMENTAL_EFFORTS.items():
            agent = tomllib.loads(rendered[f".codex/agents/{role}.toml"])
            self.assertEqual((role, work_session.MODEL, effort),
                             (agent["name"], agent["model"], agent["model_reasoning_effort"]))
            self.assertFalse(any(agent["features"].values()))
        self.assertEqual(["read_sources"], [tool["name"] for tool in work_session.tools(False)[0]["tools"]])

    def test_large_files_are_read_in_pages_from_the_immutable_input(self):
        self.source.write_bytes(b"y" * 8000 + b"last")
        session = work_session.Session(changes.snapshot(self.project, self.selection, renderer),
                                       "Check", renderer.EXPERIMENTAL_EFFORTS)
        first = session.read("parent", {})["sources"][0]
        self.source.write_bytes(b"replaced")
        second = session.read("parent", {"file": first["file"], "offset": first["nextOffset"]})["sources"][0]
        self.assertEqual("last", second["text"])
        self.assertNotIn("nextOffset", second)
        with self.assertRaises(changes.WorkError):
            session.read("parent", {"file": "../other"})

    def test_profile_environment_does_not_inherit_api_keys_plugins_or_real_homes(self):
        home = self.area / "isolated"
        with patch.dict(os.environ, OPENAI_API_KEY="private", OPENAI_BASE_URL="private", CODEX_HOME="private",
                        CODEX_ACCESS_TOKEN="private", HTTPS_PROXY="private"):
            env = work_client.environment(home, self.area)
        self.assertNotIn("private", env.values())
        self.assertEqual(str(home), env["CODEX_HOME"])
        self.assertTrue(Path(env["USERPROFILE"]).is_relative_to(self.area))

    def test_missing_subscription_model_or_quota_stops_before_any_turn(self):
        valid = {"primary": {"usedPercent": 4}, "credits": {"hasCredits": False, "unlimited": False, "balance": "0"}}
        inventory = {"data": [{"id": work_session.MODEL, "supportedReasoningEfforts":
                              [{"reasoningEffort": x} for x in ("low", "medium", "high")]}]}
        for account, limits, models in ((None, valid, inventory), ({"type": "apiKey"}, valid, inventory),
                                       ({"type": "chatgpt"}, {}, inventory),
                                       ({"type": "chatgpt"}, dict(valid, primary={"usedPercent": 96}), inventory),
                                       ({"type": "chatgpt"}, valid, {"data": []}),
                                       ({"type": "chatgpt"}, dict(valid, credits={"hasCredits": True}), inventory)):
            client = work_client.Client(None, 0)
            client.rpc = Mock(side_effect=[{"account": account},
                                          {"ordinaryUsageAllowed": True, "rateLimits": limits}, models])
            with self.assertRaises(changes.WorkError):
                client.check_account()
        client = work_client.Client(None, 0)
        positive = dict(ordinaryUsageAllowed=True, rateLimits=valid, accountId="workspace")
        owner = dict(account={"type": "chatgpt"}, userId="person")
        client.rpc = Mock(side_effect=[owner, positive, inventory])
        client.check_account()
        for response in (
            {"rateLimits": valid}, None, [],
            *(dict(positive, ordinaryUsageAllowed=x) for x in (False, None, 1, "true")),
            *(dict(positive, rateLimits=dict(valid, primary={"usedPercent": x}))
              for x in (True, "4", -1, 94.5, 95)),
            *(dict(positive, rateLimits=dict(valid, credits=dict(valid["credits"], balance=x)))
              for x in (False, 0, "1e-999", "0.01", "bad")),
            dict(positive, accountId="different"),
            dict(positive, rateLimits=dict(valid, secondary={})),
            dict(positive, rateLimitsByLimitId={"codex": {"spendControlReached": True}}),
            dict(positive, rateLimitsByLimitId={work_session.MODEL: {"primary": {"usedPercent": 99}}}),
        ):
            with self.subTest(response=response):
                client.rpc = Mock(side_effect=[owner, response, inventory])
                with self.assertRaises(changes.WorkError):
                    client.check_account()
                self.assertEqual(client.rpc.call_count, 2)
        client.rpc = Mock(side_effect=[dict(owner, userId="switched"), positive])
        with self.assertRaises(changes.WorkError):
            client.check_subscription()

    def test_workspace_continuity_with_optional_quota_identity(self):
        def replies(routing, quota):
            account = dict(account=dict(type="chatgpt", email=None, planType="plus"),
                           requiresOpenaiAuth=True, userId="user")
            if routing is not None:
                account["workspaceRouting"] = dict(chatgptAccountId=routing,
                    backendOrigin="https://example.invalid", accountRoutingOverride="NO_CONSTRAINT")
            limits = dict(ordinaryUsageAllowed=True, rateLimits=dict(
                primary=dict(usedPercent=4), credits=dict(hasCredits=False, unlimited=False, balance="0")))
            if quota is not None:
                limits["accountId"] = quota
            return [account, limits]

        for route, quota in (("A", None), (None, "A"), ("A", "A")):
            client = work_client.Client(None, 0)
            client.rpc = Mock(side_effect=replies(route, quota) * 2)
            client.check_subscription()
            client.check_subscription()
            for later in (("B", None), ("A", "B"), ("B", "B"), (None, "B"), (None, None)):
                with self.subTest(initial=(route, quota), later=later):
                    client.rpc = Mock(side_effect=replies(*later))
                    with self.assertRaises(changes.WorkError):
                        client.check_subscription()
        bad = [replies(*pair) for pair in ((None, None), ("A", "B"), (" ", None), ("A", True))]
        for invalid in ([], "A", {}, {"chatgptAccountId": 12}):
            account, limits = replies(None, "A")
            bad.append([dict(account, workspaceRouting=invalid), limits])
        for pair in bad:
            client = work_client.Client(None, 0)
            client.rpc = Mock(side_effect=pair)
            with self.assertRaises(changes.WorkError):
                client.check_subscription()
            self.assertIsNone(client.owner)

    def test_initial_routing_requires_a_second_stable_subscription_snapshot(self):
        account = dict(account=dict(type="chatgpt", planType="plus"), userId="user")
        limits = dict(ordinaryUsageAllowed=True, accountId="A", rateLimits=dict(
            primary=dict(usedPercent=4), credits=dict(hasCredits=False, unlimited=False, balance="0")))
        ready = dict(method="account/updated", params=dict(authMode="chatgpt", reason="workspaceRoutingReady"))
        routed = dict(account, workspaceRouting=dict(chatgptAccountId="A"))

        def check_stream(first=ready, second=routed, quota=limits, extra=()):
            client = work_client.Client(Mock(), time.monotonic() + 2)
            for message in (dict(id=1, result=account), first, dict(id=2, result=limits),
                            dict(id=3, result=second), *extra, dict(id=4, result=quota)):
                client.messages.put(message)
            client.messages.put(None)
            return client

        client = check_stream()
        client.check_subscription()
        self.assertEqual(client.owner, ("user", "A", "plus"))
        self.assertEqual([json.loads(call.args[0])["method"] for call in client.process.stdin.write.call_args_list],
                         ["account/read", "account/rateLimits/read"] * 2)
        self.assertEqual(list(client.pending), [ready])
        for changeset in (
            dict(first=dict(ready, id=42)),
            dict(first=dict(ready, params=dict(ready["params"], planType="pro"))),
            dict(first=dict(ready, params=dict(ready["params"], reason="unknown"))),
            dict(first=dict(ready, params=dict(ready["params"], authMode="apikey"))),
            dict(second=dict(routed, userId="other")),
            dict(second=dict(routed, account=dict(type="chatgpt", planType="pro"))),
            dict(second=account, quota=dict(limits, accountId="B")),
            dict(quota=dict(limits, ordinaryUsageAllowed=False)),
            dict(quota=dict(limits, rateLimits=dict(limits["rateLimits"], planType="pro"))),
            dict(quota=dict(limits, rateLimits=dict(limits["rateLimits"], credits=dict(hasCredits=True)))),
            dict(quota=dict(limits, rateLimits=dict(limits["rateLimits"], primary=dict(usedPercent=95)))),
            dict(extra=(ready,)),
            dict(extra=(dict(method="account/login/completed", params={}),)),
            dict(extra=(dict(method="account/rateLimits/updated",
                             params=dict(rateLimits=dict(spendControlReached=True))),)),
        ):
            with self.subTest(changeset=changeset):
                client = check_stream(**changeset)
                with self.assertRaises(changes.WorkError):
                    client.check_subscription()
                self.assertIsNone(client.owner)
                self.assertLessEqual(client.number, 4)

    def test_routing_change_during_admission_stops_an_otherwise_valid_check(self):
        client = work_client.Client(Mock(), time.monotonic() + 5)
        client.messages.put(dict(id=1, result=dict(account=dict(type="chatgpt"))))
        client.messages.put(dict(method="account/updated",
                                 params=dict(authMode="chatgpt", reason="workspaceRoutingReady")))
        client.messages.put(dict(id=2, result=dict(accountId="A", ordinaryUsageAllowed=True,
            rateLimits=dict(primary=dict(usedPercent=4), credits=dict(hasCredits=False,
                             unlimited=False, balance="0")))))
        with self.assertRaisesRegex(changes.WorkError, "routing changed"):
            client.check_subscription()
        self.assertIsNone(client.owner)

    def test_account_revocation_interrupts_pending_rpc_and_session(self):
        session = work_session.Session(self.inputs, "test", {})
        method = "account/rateLimits/updated"
        session.observe(dict(method=method, params={"rateLimits": {"secondary": None}}))
        for name, data in [
            ("account/updated", {"authMode": "apikey"}),
            (method, {"rateLimits": {"credits": {"hasCredits": True}}}),
            (method, {"rateLimits": {"primary": {"usedPercent": 100}}}),
            (method, {"rateLimits": {"secondary": {"usedPercent": 95}}}),
            (method, {"rateLimits": {"spendControlReached": True}}),
            (method, {"rateLimits": {}, "ordinaryUsageAllowed": False}),
        ]:
            event = dict(method=name, params=data)
            with self.subTest(event=event):
                client = work_client.Client(Mock(), time.monotonic() + 5)
                client.owner = ("user", "workspace", "plan")
                client.messages.put(event)
                client.messages.put({"id": 1, "result": {}})
                with self.assertRaises(changes.WorkError):
                    client.rpc("thread/read")
                with self.assertRaises(changes.WorkError):
                    session.observe(event)
                self.assertFalse(session.turn_requested)

    def test_revocation_queued_before_initial_account_reply_blocks_startup(self):
        client = work_client.Client(None, 0)
        client.pending.append(dict(method="account/rateLimits/updated",
                                   params={"rateLimits": {"spendControlReached": True}}))
        valid = dict(ordinaryUsageAllowed=True, accountId="workspace", rateLimits=dict(
            primary=dict(usedPercent=4), credits=dict(hasCredits=False, unlimited=False, balance="0")))
        client.rpc = Mock(side_effect=[{"account": {"type": "chatgpt"}}, valid])
        with self.assertRaises(changes.WorkError):
            client.check_account()
        self.assertIsNone(client.owner)
        self.assertEqual(client.rpc.call_count, 2)

    def session(self):
        session = work_session.Session(self.inputs, "fix", renderer.EXPERIMENTAL_EFFORTS)
        session.parent = "parent"
        session.session = "session"
        session.provider = "fixture"
        session.project = self.area
        session.roles["parent"] = "kael"
        session.turns.update(parent="root", child="turn")
        session.root_turn = "root"
        session.recheck = Mock()
        session.spawned["child"] = {"model": work_session.MODEL, "reasoningEffort": "medium",
                                    "agentPath": "/root/change"}
        meta = dict(id="child", sessionId="session", ephemeral=True, model=work_session.MODEL,
                    modelProvider="fixture", cwd=str(self.area), parentThreadId="parent", agentRole="kovan",
                    status={"type": "active"}, reasoningEffort="medium", source={"subAgent": {"thread_spawn": {
                        "parent_thread_id": "parent", "depth": 1, "agent_role": "kovan", "agent_path": "/root/change",
                    }}})
        session.client = Mock()
        session.client.rpc.return_value = {"thread": meta}
        session.identity("child")
        return session, meta

    def submit(self, session, call_id="tool", **extra):
        payload = dict(namespace="olympus", tool="propose", arguments={"edits": [EDIT]})
        session.item("child", dict(type="dynamicToolCall", id=call_id, status="inProgress", **payload), False)
        params = dict(threadId="child", turnId="turn", callId=call_id, supportedResultFormat="structuredContent",
                      **payload)
        session.observe({"method": "item/tool/call", "id": 5, "params": {**params, **extra}})

    def test_recheck_native_identity_and_dispatch_before_accepting_any_proposal(self):
        for override in ({"agentRole": "kael"}, {"model": "other"}, {"modelProvider": "other"},
                         {"id": "other"}, {"sessionId": "other"}, {"parentThreadId": "other"},
                         {"reasoningEffort": "high"}, {"status": {"type": "idle"}}, {"ephemeral": False}):
            with self.subTest(override=override):
                session, meta = self.session()
                session.read("child", {})
                meta.update(override)
                with self.assertRaises(changes.WorkError):
                    self.submit(session)
                self.assertIsNone(session.patch)
                session.client.send.assert_not_called()
        for key, value in (("agent_role", "other"), ("depth", 2), ("agent_path", "/root/other"),
                           ("parent_thread_id", "other")):
            session, meta = self.session()
            session.read("child", {})
            meta["source"]["subAgent"]["thread_spawn"][key] = value
            with self.assertRaises(changes.WorkError):
                self.submit(session)
            self.assertIsNone(session.patch)

    def test_compare_change_times_only_between_descriptors(self):
        actual = os.fstat

        def shifted(fd):
            info = actual(fd)
            return SimpleNamespace(st_nlink=info.st_nlink, st_dev=info.st_dev, st_ino=info.st_ino,
                                   st_size=info.st_size, st_mtime_ns=info.st_mtime_ns, st_ctime_ns=123)

        selected = self.selection[:1]
        with patch.object(os, "fstat", side_effect=shifted):
            self.assertTrue(changes.snapshot(self.project, selected, renderer))
        with self.source.open("rb") as source:
            before = shifted(source.fileno())
            after = shifted(source.fileno())
            after.st_ctime_ns += 1
        with patch.object(os, "fstat", side_effect=[before, after]), self.assertRaises(changes.WorkError):
            changes.snapshot(self.project, selected, renderer)

    def test_same_byte_substitution_and_new_parent_are_changes(self):
        replacement = self.project / "replacement"
        replacement.write_bytes(self.source.read_bytes())
        replacement.replace(self.source)
        fresh = changes.snapshot(self.project, self.selection, renderer)
        self.assertEqual(self.inputs[EDIT["file"]].describe(), fresh[EDIT["file"]].describe())
        self.assertNotEqual(self.inputs, fresh)
        (self.project / "tests").mkdir()
        self.assertNotEqual(fresh, changes.snapshot(self.project, self.selection, renderer))

    def test_revision_checks_even_an_empty_commit_and_never_runs_in_preview(self):
        self.assertIsNone(changes.revision(self.project))
        git = ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
               "-c", "commit.gpgsign=false", "-c", "core.hooksPath=" + str(self.area / "disabled")]
        subprocess.run([*git, "init", "--quiet"], cwd=self.project, check=True)
        with self.assertRaises(changes.WorkError):
            changes.revision(self.project)
        with patch("subprocess.run", side_effect=AssertionError("unexpected preview process")):
            self.command("work", "--target", str(self.project), "--file", EDIT["file"], "--task", "Repair")
        revisions = []
        for message in ("first", "second"):
            subprocess.run([*git, "commit", "-qm", message, "--allow-empty"], cwd=self.project, check=True)
            revisions.append(changes.revision(self.project / "lib"))
        self.assertNotEqual(*revisions)
        self.assertEqual(changes.snapshot(self.project, self.selection, renderer), self.inputs)

    def test_each_tool_rechecks_scope_before_sending_source_or_receiving_edits(self):
        for tool in ("read_sources", "propose"):
            session, _ = self.session()
            session.recheck.side_effect = changes.WorkError("stale selection")
            with self.assertRaisesRegex(changes.WorkError, "stale"):
                if tool == "propose":
                    session.read("child", {})
                    self.submit(session)
                else:
                    payload = dict(namespace="olympus", tool=tool, arguments={})
                    session.item("child", dict(type="dynamicToolCall", id="read", status="inProgress",
                                               **payload), False)
                    params = dict(threadId="child", turnId="turn", callId="read",
                                  supportedResultFormat="structuredContent", **payload)
                    session.observe(dict(method="item/tool/call", id=6, params=params))
            session.client.send.assert_not_called()
            self.assertIsNone(session.patch)

    def test_parent_suggestion_cannot_become_a_strict_proposal(self):
        session, _ = self.session()
        session.turn_requested = True
        session.read("parent", {})
        session.answers = {"child": "No proposal", "parent": "return price * count"}
        session.finished = set(session.answers)
        with self.assertRaises(changes.WorkError):
            session.require_completion()
        self.assertIsNone(session.patch)
        self.assertIsNone(session.receipt)

    def test_export_requires_original_proposal_and_all_terminal_results(self):
        session, _ = self.session()
        session.turn_requested = True
        session.read("child", {})
        self.submit(session)
        session.item("child", dict(type="dynamicToolCall", id="tool", status="completed", success=True,
                                   namespace="olympus", tool="propose", arguments={"edits": [EDIT]}), True)
        session.answers = {"child": "done", "parent": "ok"}
        session.finished = set(session.answers)
        session.require_completion()
        for key, value in (("task", "changed"), ("changed", []), ("patch", b"another proposal"),
                           ("finished", {"child"}), ("session", "other"), ("receipt", None)):
            with self.subTest(key=key), patch.object(session, key, value), self.assertRaises(changes.WorkError):
                session.require_completion()

    def test_unread_wrong_turn_substitution_replay_and_unfinished_delivery(self):
        session, _ = self.session()
        with self.assertRaises(changes.WorkError):
            self.submit(session)
        for extra in ({"turnId": "wrong"}, {"tool": "other"}, {"arguments": {"edits": []}}):
            session, _ = self.session()
            session.read("child", {})
            with self.assertRaises(changes.WorkError):
                self.submit(session, **extra)
            self.assertIsNone(session.patch)
        session, _ = self.session()
        session.read("child", {})
        self.submit(session)
        self.assertTrue(session.patch)
        with self.assertRaises(changes.WorkError):
            self.submit(session, call_id="again")
        session.answers["child"] = "finished"
        with self.assertRaises(changes.WorkError):
            session.observe({"method": "turn/completed", "params": {"threadId": "child",
                            "turn": {"id": "turn", "status": "completed"}}})
        self.assertFalse(session.finished)

    def test_unsupported_effect_or_duplicate_terminal_answer_is_not_success(self):
        for kind in ("fileChange", "commandExecution", "webSearch", "mcpToolCall"):
            session, _ = self.session()
            with self.assertRaises(changes.WorkError):
                session.item("child", {"type": kind}, False)
        session, _ = self.session()
        message = {"type": "agentMessage", "text": "summary"}
        session.item("child", message, True)
        with self.assertRaises(changes.WorkError):
            session.item("child", message, True)
        for status in ("failed", "interrupted"):
            with self.assertRaises(changes.WorkError):
                session.observe({"method": "turn/completed", "params": {"threadId": "child",
                                "turn": {"id": "turn", "status": status}}})
        self.assertFalse(session.finished)


class AdmissionTests(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.report = {}
        self.guard = work_budget.Budget(None, self.report)
        self.guard.prepare(Path(area.name), {})
        self.root = self.guard.root
        self.session = Mock(session="session", roles={"root": "kael"}, turns={"root": "turn"},
                            finished=set(), provider="openai")
        self.before = dict(hook_event_name="PreModelRequest", request_id="one", model=work_session.MODEL,
                           agent_type=None, thread_id="root", session_id="session", turn_id="turn",
                           attempt_number=1, kind="sampling")
        self.after = dict(self.before, hook_event_name="PostModelRequest", status="completed",
                          token_usage=dict(input_tokens=40, output_tokens=3))

    def event(self, name, completed=False):
        run = dict(id=name, source="sessionFlags", eventName=name, executionMode="sync",
                   handlerType="command", status="completed" if completed else "running")
        self.guard.observe("hook/completed" if completed else "hook/started",
                           dict(threadId="root", turnId="turn", run=run))

    def pending(self):
        self.event("preModelRequest")
        owner = work_budget.admit(self.root, self.before)
        (self.root / "request").write_text(json.dumps(owner))
        return owner

    def test_unlimited_session_still_checks_live_identity_and_quota_on_each_request(self):
        self.event("preModelRequest")
        owner = work_budget.admit(self.root, self.before)
        failures = []

        def wait_for_host():
            try:
                work_budget.confirm(self.root, owner)
            except Exception as error:
                failures.append(error)

        hook = threading.Thread(target=wait_for_host)
        hook.start()
        try:
            deadline = time.monotonic() + 3
            while not self.guard.authorize(self.session):
                self.assertLess(time.monotonic(), deadline)
                time.sleep(.01)
            hook.join(3)
            self.assertFalse(hook.is_alive())
        finally:
            if hook.is_alive():
                (self.root / "closing").touch()
                hook.join(3)
        self.assertEqual(failures, [])
        self.session.identity.assert_called_once_with("root", active=True)
        self.session.client.check_windows.assert_called_once_with()
        self.session.client.check_subscription.assert_called_once_with()
        self.event("preModelRequest", True)
        self.event("postModelRequest")
        work_budget.admit(self.root, self.after)
        self.event("postModelRequest", True)
        self.guard.finish(self.session.roles)
        self.before["request_id"] = "two"
        self.pending()
        self.session.client.check_subscription.side_effect = changes.WorkError("revoked")
        with self.assertRaises(changes.WorkError):
            self.guard.authorize(self.session)
        self.assertFalse((self.root / "permit").exists())
        self.guard.stop(Mock())
        self.assertTrue(self.report["receipts_complete"])
        self.assertEqual(self.report["usage"], {"input": 40, "output": 3, "requests": 1})
        self.assertNotIn("budget", self.report)

    def test_late_routing_ready_cannot_grant_a_model_request(self):
        self.pending()
        client = work_client.Client(Mock(), time.monotonic() + 2)
        client.owner = ("user", "A", "plus")
        client.check_windows = Mock()
        self.session.client = client
        client.messages.put(dict(method="account/updated",
                                 params=dict(authMode="chatgpt", reason="workspaceRoutingReady")))
        with self.assertRaisesRegex(changes.WorkError, "routing changed"):
            self.guard.authorize(self.session)
        self.assertFalse((self.root / "permit").exists())
        self.assertFalse(self.guard.admitted)
        self.assertEqual(client.number, 1)

    def test_no_grant_for_wrong_turn_session_role_or_missing_native_event(self):
        owner = self.pending()
        for index in (1, 2, 3, 4):
            stale = owner.copy()
            stale[index] = "unknown"
            (self.root / "request").write_text(json.dumps(stale))
            if index in (2, 4):
                self.assertFalse(self.guard.authorize(self.session))
            else:
                with self.assertRaises(changes.WorkError):
                    self.guard.authorize(self.session)
            self.assertFalse((self.root / "permit").exists())
        self.session.client.check_subscription.assert_not_called()
        self.assertFalse(self.guard.admitted)

    def test_missing_or_mismatched_receipt_stays_incomplete(self):
        self.pending()
        self.guard.authorize(self.session)
        (self.root / "permit").unlink()
        for change in (dict(session_id="stale"), dict(turn_id="other"), dict(request_id="other"),
                       dict(token_usage={"input_tokens": True, "output_tokens": 0})):
            with self.assertRaises(ValueError):
                work_budget.admit(self.root, dict(self.after, **change))
        (self.root / "halt").touch()
        self.guard.stop(Mock())
        self.assertIsNone(self.report["usage"])
        self.assertFalse(self.report["receipts_complete"])
        with self.assertRaises(changes.WorkError):
            self.guard.finish(self.session.roles)

    def test_host_enforces_the_original_limit_even_if_hook_input_changes(self):
        self.guard = work_budget.Budget([1, 100, 20], self.report)
        directory = self.root.parent / "another"
        directory.mkdir()
        self.guard.prepare(directory, {})
        self.root = self.guard.root
        self.pending()
        self.guard.authorize(self.session)
        (self.root / "permit").unlink()
        self.event("preModelRequest", True)
        work_budget.admit(self.root, self.after)
        (self.root / "limits").write_text("null")
        self.before["request_id"] = "two"
        self.pending()
        with self.assertRaisesRegex(changes.WorkError, "Budget exhausted"):
            self.guard.authorize(self.session)
        self.assertEqual(len(self.guard.admitted), 1)
        self.assertFalse((self.root / "permit").exists())

    def test_malformed_meter_cannot_be_reported_as_complete(self):
        (self.root / "meter").write_text('[["request"],false,1]' + "\n")
        with self.assertRaisesRegex(ValueError, "malformed receipt"):
            self.guard.stop(Mock())
        self.assertFalse(self.report["receipts_complete"])
        self.assertIsNone(self.report["usage"])

    def test_late_receipt_is_drained_without_admitting_another_request(self):
        self.pending()
        self.guard.authorize(self.session)
        (self.root / "permit").unlink()
        thread = threading.Timer(.05, work_budget.admit, (self.root, self.after))
        thread.start()
        try:
            self.guard.stop(Mock())
        finally:
            thread.join(3)
        self.assertFalse(thread.is_alive())
        self.assertTrue(self.report["receipts_complete"])
        self.assertEqual(self.report["usage"]["requests"], 1)
        with self.assertRaises(ValueError):
            work_budget.admit(self.root, dict(self.before, request_id="another"))
