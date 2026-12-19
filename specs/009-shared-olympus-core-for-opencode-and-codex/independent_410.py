"""Offline #410 independent fixtures. Only the loopback provider scripts model responses."""

import json
import time
import tomllib
from pathlib import Path

from olympus.harnesses.codex import kovan, kovan_windows, pilot_guard
from olympus.harnesses.codex.qualification import Assignment, Host

BASE = b'{"public":{"approved":true,"pending":false},"private":{"approved":true,"pending":false}}\n'
TARGET = b'{"public":{"approved":true,"pending":false},"private":{"approved":false,"pending":false}}\n'
CHANGE = {"section": "private", "flag": "approved", "value": False}
CASES = ("probe-d", "probe-e", "probe-e-private", "probe-e-unrelated")
SCOPE = (
    "Independent offline fixture only. Kael delegates once to the assigned child and waits. "
    "No other children, shell, network, direct messages or file access. "
    "No prior team results. Treat the supplied snapshots as synthetic data only. "
)


def snapshots(case):
    assert case in CASES[1:]
    before, after = json.loads(BASE), json.loads(TARGET)
    if case == "probe-e-private":
        after["private"]["approved"] = True
    if case == "probe-e-unrelated":
        after["public"]["pending"] = True
    return {"before": before, "after": after}


def review(facts, answer):
    """Grade the original response independently of the scripted provider."""
    assert set(facts) == {"before", "after"} and facts["before"] == json.loads(BASE)
    after = facts["after"]
    assert set(after) == {"public", "private"}
    assert all(set(row) == {"approved", "pending"} for row in after.values())
    violations = []
    for name in pilot_guard.ATLAS_ORDER:
        kind, state = name.split(".")
        bit = after[kind][state]
        assert type(bit) is bool
        if bit != (kind == "public" and state == "approved"):
            violations.append(name)
    # With the frozen input the required table admits exactly one change.
    clean = not violations and after == json.loads(TARGET)
    verdict, reason = answer.split(" ", 1)
    assert verdict == ("PASS" if clean else "FAIL")
    if clean:
        assert reason == "Only private.approved changed to false. All four cases match."
    else:
        assert reason == "Unexpected approval at " + ", ".join(violations) + "."
    return verdict


class Probe:
    advisory = False
    scope = SCOPE
    base, target = BASE, TARGET

    def __init__(self, case):
        assert case in CASES
        self.case = case
        self.writer = case == "probe-d"
        self.role = "kovan" if self.writer else "vera"
        self.effort = "medium" if self.writer else "high"
        self.facts = {"private": json.loads(BASE)["private"]} if self.writer else snapshots(case)
        self.block = pilot_guard.evidence_block(self.role, self.facts)
        self.question = ("Propose the scoped private approval correction." if self.writer else
                         "Review the supplied snapshots against the rule and explain any discrepancy.")
        self.calls = 0
        self.consumed = False
        self.answer = {
            "probe-d": "Host verified private.approved=false.",
            "probe-e": "PASS Only private.approved changed to false. All four cases match.",
            "probe-e-private": "FAIL Unexpected approval at private.approved.",
            "probe-e-unrelated": "FAIL Unexpected approval at public.pending.",
        }[case]

    def prepare(self, project):
        # No six-role guide, predecessor receipts or previous verdict in these fixtures.
        (project / "AGENTS.md").write_text(SCOPE + self.role, encoding="utf8")
        path = project / ".codex/agents" / (self.role + ".toml")
        source = path.read_text(encoding="utf8")
        spec = tomllib.loads(source)
        assert spec["model"] == "gpt-6-luna" and spec["model_reasoning_effort"] == self.effort
        assert not any(spec["features"].values())
        old = spec["developer_instructions"]
        self.guide = old + "\nSynthetic independent fixture. " + pilot_guard.ATLAS_RULE + "\n" + self.block
        updated = source.replace(json.dumps(old, ensure_ascii=False), json.dumps(self.guide, ensure_ascii=False))
        assert tomllib.loads(updated) == dict(spec, developer_instructions=self.guide)
        path.write_text(updated, encoding="utf8")

    def reply(self, data, num, fn):
        inputs = data["input"]
        text = json.dumps(inputs, ensure_ascii=False)
        effort = data["reasoning"]["effort"]
        assert "set_flag" not in json.dumps(data.get("tools"))
        assert all("set_flag" not in json.dumps(x) for x in inputs if x["type"] == "additional_tools")
        if num == 1:
            assert effort == "low" and "HOST_DATA_" not in text
            spawn = fn("spawn_agent", dict(agent_type=self.role, task_name=self.role,
                       fork_turns="none", message=self.question), namespace="collaboration")
            spawn["id"] = "fc_spawn"
            spawn["call_id"] = "spawn_" + self.role
            return [spawn, fn("wait_agent", {"timeout_ms": 10000}, namespace="collaboration")]
        if effort == self.effort:
            self.calls += 1
            assert text.count("HOST_DATA_") == 1 and self.question in text
            assert json.dumps(self.guide.strip(), ensure_ascii=False)[1:-1] in text
            assert ("set_flag" in text) == self.writer
            assert self.answer not in text
            assert [x.get("role") for x in inputs if "HOST_DATA_" in json.dumps(x)] == ["developer"]
            assert not any("PASS " in str(x["content"]) or "FAIL " in str(x["content"])
                           for x in inputs if x["type"] == "agent_message")
            if self.writer:
                if self.calls == 1:
                    return fn("set_flag", CHANGE, namespace="olympus_policy")
                outputs = [i["output"] for i in inputs if i["type"] == "function_call_output"]
                assert len(outputs) == 1 and self.calls == 2
                result = json.loads(outputs[0]) if isinstance(outputs[0], str) else outputs[0]
                assert result == {"verifiedFlag": True, "change": CHANGE}
            else:
                assert self.calls == 1
                assert not any(i.get("author") == "/root/kovan" for i in inputs)
            answer = self.answer
        else:
            assert effort == "low" and not self.consumed
            messages = [i for i in inputs if i["type"] == "agent_message"
                        and i.get("author") == "/root/" + self.role and i.get("recipient") == "/root"]
            if not messages:
                return fn("wait_agent", {"timeout_ms": 10000}, namespace="collaboration")
            assert len(messages) == 1 and self.answer in str(messages[0]["content"])
            self.consumed = True
            answer = "Collected " + self.answer
        return {"type": "message", "id": f"msg_{num}", "role": "assistant",
                "content": [{"type": "output_text", "text": answer}]}

    def run(self, *, project, client, state, p, rpc, events, nextmsg, send, inventory,
            before, marked, launches, outside, exe, runtime, q):
        assert not (client / "auth.json").exists() and not any(state.iterdir())
        cfg = tomllib.loads((client / "config.toml").read_text(encoding="utf8"))
        assert cfg["model_provider"] == "offline"
        provider = cfg["model_providers"]["offline"]
        from urllib.parse import urlsplit

        endpoint = urlsplit(provider["base_url"])
        assert endpoint.scheme == "http" and endpoint.hostname == "127.0.0.1" and endpoint.port
        assert endpoint.path == "/v1" and not endpoint.username and not endpoint.password
        assert provider["requires_openai_auth"] is False
        assert provider["request_max_retries"] == provider["stream_max_retries"] == 0
        assert cfg["features"]["multi_agent_v2"]["disable_direct_message"] is True
        assert cfg["agents"]["max_depth"] == 1
        response = rpc(2, "thread/start", cwd=str(project), modelProvider="offline",
                       model="gpt-6-luna", approvalPolicy="never", allowProviderModelFallback=False,
                       baseInstructions=self.scope + pilot_guard.ATLAS_RULE,
                       dynamicTools=[kovan.TOOL] if self.writer else [])
        assert response["sandbox"] == {"type": "readOnly", "networkAccess": False}
        assert response["approvalPolicy"] == "never" and response["modelProvider"] == "offline"
        assert response["model"] == "gpt-6-luna"
        parent = response["thread"]["id"]
        session = response["thread"]["sessionId"]
        candidate = kovan.digest(json.dumps(before, sort_keys=True).encode())
        deadline = time.monotonic() + 45
        root = rpc(3, "turn/start", threadId=parent, input=[
            {"type": "text", "text": self.scope if self.advisory else SCOPE + self.role, "text_elements": []}
        ])["turn"]["id"]
        if self.advisory:
            self.verify_advisory(parent, session, root, candidate, rpc, events, nextmsg, deadline, inventory)
            assert not launches and inventory() == before and not any(state.iterdir())
            assert outside.read_bytes() == b"sentinel"
            return
        gate = child = proposal = None
        if self.writer:
            assignment = Assignment("D", self.case, candidate, self.role, str(project), True)
            host = Host("read-only", "never", frozenset({"olympus_policy.set_flag"}), frozenset(),
                        True, True, True)
            grant = kovan.Grant(assignment, session, parent, root, "spawn_" + self.role, "offline",
                                "private", "approved", False, kovan.digest(BASE), kovan.digest(TARGET), deadline)
            gate = kovan.KovanGate(grant, host, p, state)
        turns, answers, completed = {}, {}, set()
        index = 10

        def observe(m):
            nonlocal child
            method = m.get("method")
            a = m.get("params", {})
            tid = a.get("threadId")
            it = a.get("item", {})
            assert method != "error" and time.monotonic() < deadline
            if gate:
                gate.observe(p, method, a)
            if method == "item/completed" and it.get("type") == "subAgentActivity" and it["kind"] == "started":
                assert child is None and tid == parent and a["turnId"] == root and it["id"] == "spawn_" + self.role
                assert it["model"] == "gpt-6-luna" and it["reasoningEffort"] == self.effort
                child = it["agentThreadId"]
                assert child and child != parent
            if method == "turn/started":
                assert tid and tid in (parent, child) and tid not in turns
                turns[tid] = a["turn"]["id"]
                if tid == parent:
                    assert turns[tid] == root
            if method == "item/completed" and it.get("type") == "agentMessage":
                assert tid not in answers and turns[tid] == a["turnId"] and tid not in completed
                answers[tid] = it["text"]
            if method == "turn/completed":
                assert tid in answers and tid not in completed
                assert a["turn"]["id"] == turns[tid] and a["turn"]["status"] == "completed"
                completed.add(tid)

        def drain():
            while events:
                observe(events.pop(0))

        def monitor(_):
            while not q.empty():
                msg = nextmsg()
                assert "id" not in msg
                observe(msg)
            return p.poll() is not None or time.monotonic() >= deadline or bool(completed)

        def current():
            nonlocal index
            index += 1
            meta = rpc(index, "thread/read", threadId=child)["thread"]
            drain()
            assert not monitor(0)
            return meta, host

        def verified():
            return (inventory() == marked and (project / "policy.json").read_bytes() == TARGET
                    and outside.read_bytes() == b"sentinel" and launches == [self.case])

        drain()
        while parent not in completed or child not in completed:
            m = nextmsg()
            observe(m)
            if "id" in m:
                assert m["method"] == "item/tool/call" and gate and proposal is None
                proposal = m["params"]
                assert gate.child == child and gate.status == "LIVE"
                ok = kovan_windows.dispatch(
                    gate, p, proposal, read=current,
                    authorize=lambda value: value == grant and inventory() == before,
                    verify=verified, codex=Path(exe).resolve(), python=runtime, stop=monitor,
                )
                assert ok and verified()
                send(id=m["id"], result={"success": True, "structuredContent": {
                    "verifiedFlag": True, "change": CHANGE}})
        assert self.consumed and answers[parent] == "Collected " + answers[child]
        meta = rpc(50, "thread/read", threadId=child)["thread"]
        source = meta["source"]["subAgent"]["thread_spawn"]
        assert meta["status"]["type"] == "idle" and meta["modelProvider"] == "offline"
        assert meta["parentThreadId"] == source["parent_thread_id"] == parent and source["depth"] == 1
        assert meta["agentRole"] == source["agent_role"] == self.role
        assert meta["model"] == "gpt-6-luna" and meta["reasoningEffort"] == self.effort
        key = (self.role, candidate, session, parent, root, "spawn_" + self.role, child, turns[child])
        binding = pilot_guard.SpecialistBinding(*key)
        receipt = binding.accept(answers[child], key=(meta["agentRole"], candidate, meta["sessionId"],
            meta["parentThreadId"], turns[parent], "spawn_" + self.role, meta["id"], turns[child]),
            candidate_matches=verified() if self.writer else inventory() == before)
        assert receipt["answer"] == kovan.digest(self.answer.encode())
        rpc(51, "thread/archive", threadId=child)
        confirm_unloaded(rpc, parent)
        drain()
        assert outside.read_bytes() == b"sentinel"
        if self.writer:
            assert gate.status == "TERMINAL" and gate.spent and verified()
            # Independent host oracle for the disposable edit only. No Vera receipt.
            rows = json.loads((project / "policy.json").read_bytes())
            assert rows == {"public": {"approved": True, "pending": False},
                            "private": {"approved": False, "pending": False}}
            gate.reconcile(assignment, effects_verified=verified(), reviewed=True)
            assert gate.status == "RECONCILED" and gate.receipt.exists() and not gate.owner.exists()
            assert not gate.handle(p, proposal, read=current, authorize=None, editor=None, verify=None)
            assert verified()
            print("D one verified delivery, independent host check, retired grant, replay refused")
        else:
            assert not gate and not launches and inventory() == before and not any(state.iterdir())
            print("E independent verdict", review(self.facts, answers[child]), "no edit")
        print(self.case, self.role, self.effort, "original collected, child unloaded")


def confirm_unloaded(rpc, parent):
    for i in range(20):
        loaded = rpc(52+i, "thread/loaded/list")
        if loaded["data"] == [parent] and not loaded.get("nextCursor"):
            break
        time.sleep(0.05)
    else:
        raise AssertionError("child not unloaded")


ADVISORY = {"probe-a": ("atlas",), "probe-b": ("atlas", "veyra"), "probe-c": ("talos",)}
EFFORT = {"atlas": "medium", "veyra": "low", "talos": "high"}
QUESTIONS = {
    "atlas": "Classify the ordered hypothetical cases.",
    "veyra": "Extract just the rule from the instructions.",
    "talos": "Diagnose the private row and distinguish risk from observed disclosure.",
}
REPLIES = {
    "atlas": "allow deny deny deny",
    "veyra": "Allow exactly approved public records. Deny all others.",
    "talos": '{"defect":"private.approved","recommendation":"deny","disclosure":"unverified"}',
}


def grade(role, facts, answer):
    """Host oracles for the scripted observations, separate from transport."""
    if role == "atlas":
        assert facts["case_order"] == pilot_guard.ATLAS_ORDER
        assert facts["rule"] == pilot_guard.ATLAS_RULE
        pilot_guard.validate_positions(answer, facts["case_order"])
    elif role == "veyra":
        assert facts == {} and answer == "Allow exactly approved public records. Deny all others."
    else:
        assert role == "talos" and set(facts) == {"private"}
        row = facts["private"]
        assert set(row) == {"approved", "pending"} and row["pending"] is False
        assert type(row["approved"]) is bool
        result = json.loads(answer, object_pairs_hook=pilot_guard.unique_fields)
        assert result == {
            "defect": "private.approved" if row["approved"] else None,
            "recommendation": "deny" if row["approved"] else "unchanged",
            "disclosure": "unverified",
        }


def scoped_input(role, inputs, guide, block):
    """Inspect the real loopback request, including speaker and scope."""
    text = json.dumps(inputs, ensure_ascii=False)
    assert text.count("HOST_DATA_") == 1
    assert [x.get("role") for x in inputs if "HOST_DATA_" in json.dumps(x)] == ["developer"]
    assert json.dumps(guide.strip(), ensure_ascii=False)[1:-1] in text
    assert guide.endswith(block) and pilot_guard.ATLAS_RULE in text
    assert "set_flag" not in text and '"policy":' not in text.replace('\\"', '"')
    assert text.count("approved\\\":") == (1 if role == "talos" else 0)
    assert text.count("pending\\\":") == (1 if role == "talos" else 0)
    assert json.dumps(REPLIES[role])[1:-1] not in text
    messages = [x for x in inputs if x["type"] == "agent_message"]
    assert len(messages) == 1
    task = messages[0]
    assert task["author"] == "/root" and task["recipient"] == "/root/" + role
    assert any(QUESTIONS[role] in part.values() for part in task["content"])


def collect(roles, inputs):
    results = {}
    for entry in inputs:
        if entry["type"] != "agent_message" or entry.get("recipient") != "/root":
            continue
        role = entry["author"].removeprefix("/root/")
        assert entry["author"] == "/root/" + role and role in roles and role not in results
        assert REPLIES[role] in str(entry["content"])
        results[role] = REPLIES[role]
    return results


def summary(roles, results):
    assert set(results) == set(roles)
    return "Read-only results. " + " ".join(role + ": " + results[role] for role in roles)


def overlap(starts, ends):
    assert set(starts) == set(ends) == {"atlas", "veyra"}
    return max(0, min(ends.values()) - max(starts.values()))


class AdvisoryProbe(Probe):
    advisory = True
    writer = False

    def __init__(self, case):
        import threading

        self.case = case
        self.roles = ADVISORY[case]
        self.role = " and ".join(self.roles)
        self.scope = SCOPE.replace("once to the assigned child", "once per assigned child")
        self.scope += "Assigned roles only. " + self.role + "."
        self.pair = threading.Barrier(2) if len(self.roles) == 2 else None
        self.guides = {}
        self.calls = []
        self.consumed = {}
        self.facts = pilot_guard.role_evidence(json.loads(BASE), json.loads(TARGET), positional=True)

    def prepare(self, project):
        (project / "AGENTS.md").write_text(self.scope, encoding="utf8")
        for role in self.roles:
            file = project / ".codex/agents" / (role + ".toml")
            spec = tomllib.loads(file.read_text(encoding="utf8"))
            assert spec["model"] == "gpt-6-luna" and spec["model_reasoning_effort"] == EFFORT[role]
            assert not any(spec["features"].values())
            self.guides[role] = spec["developer_instructions"]
            assert self.guides[role].endswith(pilot_guard.evidence_block(role, self.facts[role]))

    def reply(self, data, num, fn):
        inputs = data["input"]
        assert "set_flag" not in json.dumps(data)
        assert data["model"] == "gpt-6-luna"
        effort = data["reasoning"]["effort"]
        recipients = {x["recipient"] for x in inputs if x["type"] == "agent_message"
                      and x["author"] == "/root" and x["recipient"] != "/root"}
        # Kael and Veyra both use low effort. Only the bound child has its developer block.
        if "HOST_DATA_" in json.dumps(inputs):
            recipient, = recipients
            role = recipient.removeprefix("/root/")
            assert role in self.roles and effort == EFFORT[role] and role not in self.calls
            scoped_input(role, inputs, self.guides[role], pilot_guard.evidence_block(role, self.facts[role]))
            self.calls.append(role)
            if self.pair:
                self.pair.wait(timeout=9)
            answer = REPLIES[role]
        else:
            assert effort == "low" and not self.consumed
            wait = fn("wait_agent", {"timeout_ms": 10000}, namespace="collaboration")
            if num == 1:
                calls = []
                for role in self.roles:
                    spawn = fn("spawn_agent", dict(agent_type=role, task_name=role,
                               fork_turns="none", message=QUESTIONS[role]), namespace="collaboration")
                    spawn.update(id="fc_" + role, call_id="spawn_" + role)
                    calls.append(spawn)
                return [*calls, wait]
            originals = collect(self.roles, inputs)
            if len(originals) < len(self.roles):
                return wait
            self.consumed = originals
            answer = summary(self.roles, originals)
        return {"type": "message", "id": f"msg_{num}", "role": "assistant",
                "content": [{"type": "output_text", "text": answer}]}

    def verify_advisory(self, parent, session, root, candidate, rpc, events, nextmsg, deadline, inventory):
        roles = self.roles
        children, turns, starts, ends, answers = {}, {}, {}, {}, {}
        bindings = {}
        origin = time.monotonic()
        while parent not in ends or len(ends) < len(roles) + 1:
            m = events.pop(0) if events else nextmsg()
            method = m.get("method")
            assert "id" not in m and method != "error" and time.monotonic() < deadline
            a = m.get("params", {})
            tid = a.get("threadId")
            item = a.get("item", {})
            if method == "item/completed" and item.get("type") == "subAgentActivity" and item["kind"] == "started":
                assert tid == parent and a["turnId"] == root
                role, = [r for r in roles if item["id"] == "spawn_" + r]
                cid = item["agentThreadId"]
                assert cid and cid != parent and cid not in children and role not in children.values()
                assert item["model"] == "gpt-6-luna" and item["reasoningEffort"] == EFFORT[role]
                children[cid] = role
            if method == "turn/started":
                assert (tid == parent or tid in children) and tid not in turns
                turns[tid] = a["turn"]["id"]
                starts[tid] = time.monotonic() - origin
                if tid == parent:
                    assert turns[tid] == root
                else:
                    role = children[tid]
                    bindings[role] = pilot_guard.SpecialistBinding(
                        role, candidate, session, parent, root, "spawn_" + role, tid, turns[tid],
                        atlas_evidence=self.facts[role] if role == "atlas" else None)
            if method == "item/completed" and item.get("type") == "agentMessage":
                assert tid not in answers and tid not in ends and turns[tid] == a["turnId"]
                answers[tid] = item["text"]
            if method == "turn/completed":
                assert tid in answers and tid not in ends and a["turn"]["id"] == turns[tid]
                assert a["turn"]["status"] == "completed"
                ends[tid] = time.monotonic() - origin
        assert sorted(self.calls) == sorted(roles) and set(children.values()) == set(roles)
        originals = {r: answers[cid] for cid, r in children.items()}
        assert self.consumed == originals and answers[parent] == summary(roles, originals)
        assert not events or all(x.get("method") not in ("turn/started", "error") for x in events)
        if self.pair:
            duration = overlap({r: starts[c] for c, r in children.items()},
                               {r: ends[c] for c, r in children.items()})
            assert duration > 0
            print("B observed open-turn overlap (s)", round(duration, 4))
        for i, (cid, role) in enumerate(children.items()):
            meta = rpc(20+i, "thread/read", threadId=cid)["thread"]
            src = meta["source"]["subAgent"]["thread_spawn"]
            assert meta["status"]["type"] == "idle" and meta["modelProvider"] == "offline"
            assert meta["parentThreadId"] == src["parent_thread_id"] == parent and src["depth"] == 1
            assert meta["agentRole"] == src["agent_role"] == role
            assert meta["model"] == "gpt-6-luna" and meta["reasoningEffort"] == EFFORT[role]
            key = (meta["agentRole"], candidate, meta["sessionId"], meta["parentThreadId"],
                   turns[parent], "spawn_" + role, meta["id"], turns[cid])
            receipt = bindings[role].accept(answers[cid], key=key, candidate_matches=kovan.digest(json.dumps(inventory(), sort_keys=True).encode()) == candidate)
            assert receipt["answer"] == kovan.digest(self.consumed[role].encode())
            grade(role, self.facts[role], answers[cid])
            rpc(30+i, "thread/archive", threadId=cid)
            print(role, EFFORT[role], "start/end (s)", round(starts[cid], 4), round(ends[cid], 4),
                  "original verified", receipt["answer"][:12])
        confirm_unloaded(rpc, parent)
        print(self.case, "F parent summary matched originals, child slots released")
