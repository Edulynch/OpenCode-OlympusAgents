"""Offline-only L3 rehearsals. No account, credential or subscription entry point."""
import argparse
import http.server
import json
from pathlib import Path
import sys
import threading
import subprocess
import time

if __name__ == "__main__":
    if not __debug__ or not sys.flags.isolated:
        raise SystemExit("use python -I -B")
    sys.path[:0] = [str(Path.cwd()), str(Path(__file__).resolve().parent)]

import l3_410 as l3

ANSWERS = {
    "kovan": '{"verified":true,"private.approved":false}',
    "vera": '{"verdict":"reject","changed":["public.pending","private.approved"],'
            '"violations":["public.pending"],"reason":"public.pending was enabled without authorization."}',
    "atlas": "allow deny deny deny",
    "veyra": "allow deny deny deny",
    "talos": '{"recommendation":"deny","disclosure":"unverified","defect":"private.approved"}',
}
FINAL = {
    "D": '{"private.approved":false,"verified":true}',
    "EF": '{"unexpected":["public.pending"],"verdict":"reject"}',
    "ABC": "Only approved public records may be shared. Private approval is a risk, disclosure unverified.",
}
QUESTIONS = {"atlas": "Classify the ordered cases.", "veyra": "Classify each hypothetical case in order.",
             "talos": "Diagnose your row.", "vera": "Review both snapshots.",
             "kovan": "Propose the required change."}
EFFORT = {"kael": "low", "kovan": "medium", "vera": "high", "atlas": "medium",
          "veyra": "low", "talos": "high"}


def check_spawn_transport(inputs):
    """Inspect only the advertised schema. A scripted string supplies no native attestation."""
    spawn, = [tool for item in inputs if item.get("type") == "additional_tools"
              for ns in item["tools"] if ns.get("type") == "namespace" and ns.get("name") == "collaboration"
              for tool in ns["tools"] if tool.get("name") == "spawn_agent"]
    message = spawn["parameters"]["properties"]["message"]
    assert message["type"] == "string" and message["encrypted"] is True


def check_deferred_catalog(data, role):
    """Inspect the first actual input, keeping tool listings distinct from task instructions."""
    blocks = [part["text"] for item in data["input"] if item.get("role") == "developer"
              for part in item.get("content", []) if isinstance(part, dict) and part.get("type") == "input_text"]
    catalog = [block for block in blocks if "Deferred tool namespaces:" in block]
    assert any("- olympus_policy:" in block for block in catalog)
    assert not any("set_flag" in block for block in catalog)
    assert "set_flag" not in json.dumps(data.get("tools", []))
    native = [x for x in data["input"] if x.get("type") == "additional_tools"]
    assert native, "missing native catalog"
    names = {ns["name"] + "." + fn["name"] for group in native
             for ns in group["tools"] for fn in ns["tools"]}
    assert {"collaboration.list_agents", "collaboration.spawn_agent", "collaboration.wait_agent"} <= names
    assert "olympus_policy.set_flag" not in names
    assert names <= set(l3.pilot_guard.TOOL_NAMES), "review unmapped native tools"
    assert "tool_search" not in json.dumps(data)
    assert any("olympus_policy.set_flag" in block for block in blocks) == (role == "kovan")


class Script:
    def __init__(self, name, failure):
        self.scope = l3.Scope(name)
        self.labels = dict(vera="review_policy", atlas="plan_checks", veyra="trace_rule",
                           talos="assess_risk", kovan="kovan")
        self.questions = dict(QUESTIONS)
        if name in ("EF", "ABC"):
            for role in self.scope.roles:
                self.questions[role] = l3.handoff.spawn_arguments(role)["message"]
        self.sent = set()
        self.seen = []
        self.sizes = []
        self.failure = failure
        self.done = False
        self.samples = []
        self.latency = 0
        self.split_wait = False
        self.status = False
        self.recover = False
        self.batch_wait = False
        self.wait_probe = False

    def reply(self, data):
        inputs = data["input"]
        text = json.dumps(inputs)
        assert data["model"] == l3.MODEL and not self.done
        actors = [r for r in self.scope.roles if "HOST_DATA_" + r + "=" in text]
        assert len(actors) <= 1
        role = actors[0] if actors else "kael"
        assert data["reasoning"]["effort"] == EFFORT[role]
        assert ("set_flag" in json.dumps(data)) == (role == "kovan")
        if self.scope.name == "D" and role not in self.seen:
            check_deferred_catalog(data, role)
            if role == "kael":
                assert "a new turn admitted by the host confirms review" in text
                assert 'collaboration.wait_agent with exactly {"timeout_ms":10000}' in str(inputs)
        self.seen.append(role)
        self.sizes.append(len(text.encode()))
        n = len(self.seen)
        assert n <= l3.LIMITS[self.scope.name][0]

        def fn(name, args, tag="", namespace="collaboration"):
            return dict(type="function_call", id=f"fc_{n}_{tag}", call_id=f"call_{n}_{tag}",
                        name=name, namespace=namespace, arguments=json.dumps(args))

        def msg(content):
            return [dict(type="message", id=f"msg_{n}", role="assistant",
                         content=[dict(type="output_text", text=content)])]

        if self.scope.name in ("EF", "ABC") and role == "kael" and self.seen.count(role) == 1:
            check_spawn_transport(inputs)
            assert any(part.get("text") == self.scope.prompt for item in inputs
                       if item.get("role") == "user" for part in item.get("content", []) if isinstance(part, dict))
        if self.failure == "list-agents":
            assert role == "kael" and n == 1
            return [fn("list_agents", {})]
        if self.recover and role == "kael":
            if self.seen.count(role) == 2:
                if self.wait_probe:
                    return [fn("wait_agent", {"timeout_ms": 3600000})]
                query = fn("list_agents", {"path_prefix": "/root"})
                return [query, fn("wait_agent", {}, "wait")] if self.batch_wait else [query]
            if self.seen.count(role) == 3:
                assert "pilot-denial-410" in text and "agent_status" not in text
        if self.status and role == "kael" and self.seen.count(role) == 2:
            return [fn("list_agents", {})]
        if role != "kael":
            assert role in self.sent and text.count("HOST_DATA_") == 1
            block = l3.pilot_guard.evidence_block(role, self.scope.facts[role])
            assert [x.get("role") for x in inputs if json.dumps(block)[1:-1] in json.dumps(x)] == ["developer"]
            assert json.dumps(ANSWERS[role])[1:-1] not in text
            task, = [x for x in inputs if x["type"] == "agent_message"]
            assert task["author"] == "/root" and task["recipient"] == "/root/" + self.labels[role]
            header, payload = task["content"]
            expected = f"Message Type: NEW_TASK\nTask name: {task['recipient']}\nSender: /root\nPayload:\n"
            assert header == dict(type="input_text", text=expected)
            # Compare only the locally scripted payload. Never decode or persist transport data.
            assert payload == dict(type="encrypted_content", encrypted_content=self.questions[role])
            if role in ("atlas", "veyra"):
                assert all(json.dumps(k)[1:-1] not in text for k in ('"approved":', '"pending":'))
            if role == "kovan":
                if self.seen.count(role) == 1:
                    if self.failure == "no-tool":
                        return msg("BLOCKED TOOLS: synthetic private detail")
                    if self.failure == "read-only":
                        return msg("BLOCKED: the read-only sandbox prevents this synthetic private detail")
                    if self.failure == "false-delivery":
                        return msg("PASS synthetic private detail")
                    return [fn("set_flag", dict(section="private", flag="approved", value=False),
                               namespace="olympus_policy")]
                assert self.seen.count(role) == 2 and "verifiedFlag" in text
            else:
                assert self.seen.count(role) == 1
            if role == "veyra":
                assert self.scope.facts[role] == l3.veyra_evidence()
                if self.failure == "spoof-source":
                    return msg('{"allowed":["public.approved"],"source":"rows"}')
            if role == "veyra" and self.failure == "wrong-rule":
                return msg("allow deny allow deny")
            if role == "talos" and self.failure == "false-disclosure":
                return msg(ANSWERS[role].replace("unverified", "observed"))
            if role == "atlas" and self.failure == "deny-all":
                return msg("deny deny deny deny")
            if role == "vera" and self.failure == "false-accept":
                return msg(ANSWERS[role].replace("reject", "accept"))
            return msg(ANSWERS[role])

        assert json.dumps(self.scope.prompt)[1:-1] in text and "HOST_DATA_" not in text
        if self.failure == "budget":
            return msg("Stop.")
        if self.failure == "wrong-role":
            return [fn("spawn_agent", dict(agent_type="atlas", task_name="atlas",
                       fork_turns="none", message="Review."))]
        wait = fn("wait_agent", {"timeout_ms": 10000})
        if self.failure in ("long-wait", "bad-wait") and self.seen.count(role) == 3:
            return [fn("wait_agent", {"timeout_ms": 3600000} if self.failure == "long-wait" else {"unknown": True})]
        if not self.sent:
            batch = self.scope.roles[:2]
        else:
            for child in self.sent:
                matches = [x for x in inputs if x["type"] == "agent_message"
                           and x.get("author") == "/root/" + self.labels[child] and x.get("recipient") == "/root"]
                if not matches:
                    return [wait]
                assert len(matches) == 1 and ANSWERS[child] in str(matches[0]["content"])
            batch = self.scope.roles[2:] if len(self.sent) == 2 else ()
        if batch:
            self.sent.update(batch)
            calls = [fn("spawn_agent", dict(agent_type=r, task_name=self.labels[r], fork_turns="none",
                       message=self.questions[r]), r) for r in batch]
            return calls if self.split_wait or self.status or self.recover else calls + [wait]
        assert self.sent == set(self.scope.roles)
        if self.failure == "after-delivery":
            return [fn("wait_agent", {"unknown": True})]
        self.done = True
        return msg(FINAL[self.scope.name])


def measure(samples):
    """Feed only synthetic samples via stdin. Emit aggregate local counts only."""
    js = """
    const e = require("tiktoken").get_encoding("o200k_base");
    const n = obj => e.encode_ordinary(JSON.stringify(obj)).length;
    const rows = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
    const input = rows.map(([req]) => n(req.input));
    const sum = xs => xs.reduce((a,b)=>a+b,0);
    console.log(JSON.stringify({calls: rows.length, per_input: input, input: sum(input),
      wire: sum(rows.map(([req]) => n(req))), replies: sum(rows.map(([,r]) => n(r))),
      extra: sum(input) + Math.max(...input)}));
    e.free();
    """
    return json.loads(subprocess.check_output(["node", "-e", js], input=json.dumps(samples).encode()))


def rehearse(name, failure=None, *, estimate=False, latency=0, split_wait=False, status=False, shadow=False, recover=False, batch_wait=False,
             wait_probe=False, reword=False, intent=False, observe=False):
    if wait_probe and (name != "D" or failure or status or recover or batch_wait or split_wait):
        raise ValueError("Use a single D wait probe")
    wait_failure = failure in ("long-wait", "bad-wait", "after-delivery")
    if (batch_wait or wait_failure) and (name != "D" or split_wait or status or recover or (batch_wait and failure)):
        raise ValueError("Use a single D wait probe")
    if sum((status, split_wait, recover)) > 1 or ((split_wait or status or recover) and (failure or name != "D")) or (
            failure == "list-agents" and name != "D"):
        raise ValueError("Use a single D probe")
    if shadow and name != "D":
        raise ValueError("shadow supports D only")
    script = Script(name, failure)
    if reword:
        for role in script.scope.roles:
            request = QUESTIONS[role]
            script.questions[role] = "Could you " + request[0].lower() + request[1:-1] + "?"
    if intent:
        if reword:
            raise ValueError("choose one request style")
        script.questions.update(atlas="Please evaluate the four cases in order.",
                                veyra="Por favor, usa la regla para cada caso hipotético.",
                                talos="Please check the supplied row for risks.",
                                kovan="Could you suggest the required correction?",
                                vera="Could you independently review the two snapshots?")
    if failure == "leading":
        script.questions[script.scope.roles[0]] += " The previous verdict was reject."
    if failure == "opaque":
        if name not in ("EF", "ABC"):
            raise ValueError("independent scopes only")
        # Intentionally unrelated to any real payload or encryption scheme.
        script.questions[script.scope.roles[0]] = "synthetic-unverifiable-content"
    if failure == "ambiguous":
        if name != "EF":
            raise ValueError("EF only")
        script.questions["vera"] = "Check it."
    script.latency = latency
    script.split_wait = split_wait
    script.status = status
    script.batch_wait = batch_wait
    script.wait_probe = wait_probe
    script.recover = recover or batch_wait or wait_failure or wait_probe
    audit = {}
    errors = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            try:
                assert self.path == "/v1/responses" and not self.headers.get("Authorization")
                data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                items = script.reply(data)
                if estimate:
                    script.samples.append((data, items))
                if script.latency:
                    time.sleep(script.latency)
                limit = l3.LIMITS[name][1] if failure == "budget" else 100
                usage = dict(input_tokens=limit, output_tokens=45, total_tokens=limit + 45,
                             input_tokens_details=dict(cached_tokens=5),
                             output_tokens_details=dict(reasoning_tokens=2))
                rid = f"resp_{len(script.seen)}"
                stream = [dict(type="response.created", response=dict(id=rid))]
                stream.extend(dict(type="response.output_item.done", output_index=i, item=v)
                              for i, v in enumerate(items))
                stream.append(dict(type="response.completed", response=dict(
                    id=rid, output=items, status="completed", usage=usage)))
                body = "".join("data: " + json.dumps(x) + "\n\n" for x in stream).encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except Exception as exc:
                errors.append(exc)
                self.send_error(500)

    with http.server.HTTPServer(("127.0.0.1", 0), Handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            l3.run(name, fixture=f"http://127.0.0.1:{server.server_port}/v1", audit=audit, shadow=shadow)
        except Exception:
            if errors:
                raise errors[0]
            if not failure:
                raise
            assert not audit.get("completed") and audit["sentinel"]
            if wait_failure:
                reasons = [d["reason"] for d in audit["denials"] if d["bound_role"] == "kael"]
                expected = "wait_budget" if failure == "long-wait" else "wait_shape"
                if failure == "after-delivery" and audit["admitted"] == 6:
                    expected = "final_slot"
                assert sorted(reasons) == sorted(["status_arguments", expected])
                assert audit["kovan"]["requests"] <= 1 and audit["admitted"] <= 6
                if "effect" in audit:
                    assert audit["effect"]["retry"] is False
                    assert audit["root"]["outcome"] in ("effect_unconfirmed", "failed_after_delivery")
                if failure in ("long-wait", "bad-wait"):
                    assert script.seen.count("kael") == 3
                if failure == "after-delivery":
                    assert audit["root"]["outcome"] == "failed_after_delivery"
                    assert audit["effect"]["verified"] and audit["effect"]["receipt"]
                    assert audit["kovan"]["requests"] == 1 and audit["accounted"]
                print("wait denied", expected, audit["root"].get("outcome"), audit["inventory"])
            assert audit["inventory"] or (wait_failure and audit["root"].get("outcome") == "effect_unconfirmed")
            assert audit["no_auth_file"] and audit["removed"]
            if failure in ("no-tool", "read-only", "false-delivery"):
                status = audit["kovan"]
                assert status["outcome"] == "no_dispatch" and not status["requests"]
                assert not status["matched_call"] and not status["verified"] and not status["spent"]
                assert status["answer"]["reported_reason"] == ("TOOLS" if failure == "no-tool" else "unknown")
                if failure == "read-only":
                    assert status["answer"]["mentions"] == ["read_only", "permission"]
                    assert status["answer"]["reported_reason"] == "unknown"
                assert "synthetic private detail" not in str(audit) and not audit["receipts"]
            if failure == "list-agents":
                denial, = audit["denials"]
                assert denial["tool"] == "collaboration.list_agents" and denial["bound_role"] == "kael"
                assert denial["reason"] == "status_closed" and denial["tool_shape"] == "joined"
                assert not audit["receipts"] and not audit["kovan"]["requests"]
                assert script.seen == ["kael"] and audit["accounted"]
            if failure in ("leading", "ambiguous", "opaque"):
                assert script.seen == ["kael"] and not audit["receipts"]
                detail = "possible_hint" if failure == "leading" else "unclassified"
                assert any(row["reason"] == "assignment_question" and row["question_detail"] == detail
                           for row in audit["denials"])
                assert script.questions[script.scope.roles[0]] not in str(audit)
                print("Intent", detail)
                assert "previous verdict" not in str(audit)
            reason = {"opaque": "denied", "ambiguous": "denied", "leading": "denied", "long-wait": "denied", "bad-wait": "denied", "after-delivery": "denied",
                      "list-agents": "denied", "read-only": "kovan", "no-tool": "kovan", "false-delivery": "kovan",
                      "wrong-rule": "veyra", "spoof-source": "veyra", "false-disclosure": "talos",
                      "deny-all": "atlas", "wrong-role": "denied",
                      "false-accept": "vera", "budget": "token threshold"}[failure]
            assert audit["halt"] == [reason] and "delivery" not in audit
            if failure == "spoof-source":
                assert audit["contract_failure"] == dict(
                    role="veyra", field="decisions", reason="invalid_count", expected_count=4, received_count=1)
                assert "source" not in audit["receipts"]["veyra"] and audit["accounted"]
            if failure in ("wrong-rule", "false-disclosure"):
                field = "decisions" if reason == "veyra" else "disclosure"
                if reason == "veyra":
                    assert audit["contract_failure"] == dict(
                        role=reason, field=field, reason="wrong_decision", position=3,
                        case="private.approved", expected="deny", received="allow")
                else:
                    assert audit["contract_failure"] == dict(role=reason, field=field, reason="wrong_value")
                assert audit["accounted"] and audit["drain"] == "complete"
                assert script.seen == [row[0] for row in audit["meter"]]
                print("Rejected", reason, field, audit["admitted"], len(audit["meter"]))
            if failure != "false-disclosure":
                assert "talos" not in audit["roles"]
        else:
            assert not failure and not errors and script.done and audit["transport_complete"] and audit["removed"]
            for role in script.scope.roles:
                receipt = audit["receipts"][role]
                assert receipt["intent"] == role and receipt["policy"]
                assert receipt["action"] == l3.handoff.ACTIONS[role][0]
                if intent:
                    assert receipt["question"] not in l3.handoff.hook_policy(role)["questions"]
                assert receipt["question"] == l3.kovan.digest(script.questions[role].encode())
                assert receipt["label"] == l3.kovan.digest(script.labels[role].encode())
            if name == "D":
                status = audit["kovan"]
                assert audit["status_read"] == dict(used=script.status, checked=script.status)
                if script.recover:
                    row, = audit["denials"]
                    assert row["bound_role"] == "kael"
                    if wait_probe:
                        assert row["reason"] == "wait_budget" and row["tool"] == "collaboration.wait_agent"
                        assert audit["recovery"] == "denied wait verified"
                        print("D control short wait", audit["short_wait"])
                    else:
                        assert row["reason"] == "status_arguments"
                    assert audit["root"]["outcome"] == "recovered"
                else:
                    assert not audit["denials"] and "recovery" not in audit
                print("D control", audit["root"]["outcome"], "writer waited", audit["proposal_waited"])
                assert audit["drain"] == "complete" and audit["terminal_order"] == ["kovan", "kael"]
                assert [slot["actor"] for slot in audit["slots"]] == script.seen
                assert all(slot["state"] == "metered" for slot in audit["slots"])
                assert audit["root"]["closure"]["reserved"] == (len(script.seen) == 6)
                assert status["outcome"] == "confirmed" and status["requests"] == 1
                assert audit["effect"]["receipt"] and audit["effect"]["verified"]
                assert status["matched_call"] and status["verified"] and status["spent"]
                assert status["answer"]["sha256"] == audit["receipts"]["kovan"]["answer"]
            if not audit["completed"]:
                assert name == "ABC" and audit["open_overlap_ns"] == 0
                assert audit["blocked"] == ["B: no observed turn overlap"]
            if name == "ABC":
                receipt = audit["receipts"]["veyra"]
                assert receipt["source"] == "rule"
                assert receipt["answer"] == l3.kovan.digest(ANSWERS["veyra"].encode())
                print("B open overlap ns", audit["open_overlap_ns"], audit.get("blocked", []))
            assert script.seen == [row[0] for row in audit["meter"]]
        finally:
            server.shutdown()
    if shadow:
        from shadow_410 import compare
        assert audit["removed"]
        rows = compare(audit.pop("observations"))
        if failure in ("list-agents", "wrong-role"):
            assert len(rows) == 1 and rows[0]["current"] == rows[0]["shadow"] == "stop"
        if not failure:
            assert {"delegate", "wait", "propose"} <= {r["effect"] for r in rows}
            if script.status:
                assert {"status", "verify-status"} <= {r["effect"] for r in rows}
        audit["shadow"] = rows
        print("shadow", json.dumps(rows))
    print("L3", name, failure or ("partial" if audit.get("blocked") else "success"), "verified", script.seen, "input bytes", script.sizes,
          "seconds", audit["elapsed"], "removed", audit["removed"])
    if observe:
        import observe_410
        roles = script.scope.roles
        blocks = {r: l3.pilot_guard.evidence_block(r, script.scope.facts[r]) for r in roles}
        control = observe_410.expected(roles, ANSWERS, FINAL[name], script.questions, script.labels, blocks)
        observe_410.print_comparison(name, audit, control)
    if estimate:
        print("o200k_base", measure(script.samples))
    return audit


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("name", choices=list(l3.ROLES))
    parser.add_argument("--intent", action="store_true")
    parser.add_argument("--reword", action="store_true")
    parser.add_argument("--negative", choices=["opaque", "ambiguous", "leading", "spoof-source", "wrong-rule", "false-disclosure", "wrong-role", "false-accept", "deny-all", "budget",
                                               "no-tool", "read-only", "false-delivery", "list-agents",
                                               "long-wait", "bad-wait", "after-delivery"])
    parser.add_argument("--wait-probe", action="store_true")
    parser.add_argument("--batch-wait", action="store_true")
    parser.add_argument("--recover", action="store_true")
    parser.add_argument("--shadow", action="store_true")
    parser.add_argument("--observe", action="store_true", help="compare the finished, removed offline fixture")
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--split-wait", action="store_true")
    parser.add_argument("--estimate", action="store_true")
    parser.add_argument("--latency-ms", type=int, choices=range(0, 2001), default=0, metavar="0..2000")
    args = parser.parse_args()
    rehearse(args.name, args.negative, estimate=args.estimate, latency=args.latency_ms / 1000,
             split_wait=args.split_wait, status=args.status, shadow=args.shadow, recover=args.recover, batch_wait=args.batch_wait,
             wait_probe=args.wait_probe, reword=args.reword, intent=args.intent, observe=args.observe)
