"""Offline #410 D/E fixtures. Only the loopback provider scripts model responses."""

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
                       baseInstructions=SCOPE + pilot_guard.ATLAS_RULE,
                       dynamicTools=[kovan.TOOL] if self.writer else [])
        assert response["sandbox"] == {"type": "readOnly", "networkAccess": False}
        assert response["approvalPolicy"] == "never" and response["modelProvider"] == "offline"
        assert response["model"] == "gpt-6-luna"
        parent = response["thread"]["id"]
        session = response["thread"]["sessionId"]
        candidate = kovan.digest(json.dumps(before, sort_keys=True).encode())
        deadline = time.monotonic() + 45
        root = rpc(3, "turn/start", threadId=parent, input=[
            {"type": "text", "text": SCOPE + self.role, "text_elements": []}
        ])["turn"]["id"]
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
        for i in range(20):
            loaded = rpc(52+i, "thread/loaded/list")
            if loaded["data"] == [parent] and not loaded.get("nextCursor"):
                break
            time.sleep(0.05)
        else:
            raise AssertionError("child not unloaded")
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
