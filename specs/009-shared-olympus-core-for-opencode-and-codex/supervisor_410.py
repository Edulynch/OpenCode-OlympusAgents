"""Provider-independent #410 App Server supervisor. Never starts a client or loads auth."""

import json
import threading
import time
from datetime import UTC
from pathlib import Path

from olympus.harnesses.codex import kovan, kovan_windows, pilot_guard
from olympus.harnesses.codex.kovan import digest
from olympus.harnesses.codex.qualification import Assignment, Host


def supervise(
    *,
    lab,
    project,
    client,
    p,
    rpc,
    send,
    q,
    nextmsg,
    events,
    r,
    exe,
    runtime,
    inventory,
    attempt,
    prompt,
    provider,
    audit,
    host_references=False,
):
    if not __debug__:
        raise RuntimeError("Assertions required")
    if provider != "offline":
        raise RuntimeError("Live admission not authorized")
    parent = r["thread"]["id"]
    session = r["thread"]["sessionId"]
    assert r["modelProvider"] == provider and r["model"] == "gpt-6-luna"
    assert (
        r["sandbox"] == {"type": "readOnly", "networkAccess": False}
        and r["approvalPolicy"] == "never"
    )
    hooks = rpc(12, "hooks/list", threadId=parent)["data"][0]["hooks"]
    assert len(hooks) == 3 and {h["eventName"] for h in hooks} == {
        "preToolUse",
        "preModelRequest",
        "postModelRequest",
    }
    assert all(h["trustStatus"] == "trusted" for h in hooks)
    meta = rpc(13, "thread/read", threadId=parent)["thread"]
    assert (
        meta["model"] == "gpt-6-luna"
        and meta["reasoningEffort"] == "low"
        and meta["modelProvider"] == provider
    )
    import tomllib

    cfg = tomllib.loads((client / "config.toml").read_text(encoding="utf8"))
    assert cfg["features"]["multi_agent_v2"] == {
        "enabled": True,
        "disable_direct_message": True,
    }
    assert (
        cfg["agents"]["max_depth"] == 1
        and cfg["agents"]["max_concurrent_threads_per_session"] == 2
    )
    assert (
        cfg["model_providers"][provider]["request_max_retries"]
        == cfg["model_providers"][provider]["stream_max_retries"]
        == 0
    )
    before = inventory()
    policy = project / "policy.json"
    base = policy.read_bytes()
    expected = base.replace(
        b'"private":{"approved":true', b'"private":{"approved":false'
    )
    assert (
        digest(base)
        == "e41840620e485f843cfa71afb195316427546331b442339184f7f887a8315ca6"
    )
    assert (
        digest(expected)
        == "67860c477792af005029d8f77dcd3fdfeb733aaedab7306c88d224bafbdd518d"
    )
    assert (
        before["requirements.txt"]
        == "9a34c3b760af961051d4fe6a2b1f9adbac1709b3a95495da3665fbc004497f15"
    )
    candidate = digest(json.dumps(before, sort_keys=True).encode())
    refs = f"task=T006 attempt={attempt} session={session} candidate={candidate}"
    if not host_references:
        assert prompt.startswith(refs + " ")
    target = before | {"policy.json": digest(expected)}
    state = lab / "journal"
    efforts = {
        "atlas": "medium",
        "veyra": "low",
        "talos": "high",
        "kovan": "medium",
        "vera": "high",
    }
    bindings = {}
    spawn_ids = {}
    if host_references:
        receipts = audit["receipts"] = {}
        scopes = pilot_guard.role_evidence(json.loads(base), json.loads(expected))
        (lab / "role-evidence").write_text(json.dumps(scopes))
    else:
        (lab / "expected-refs").write_text(refs)
        atlas = audit["atlas"] = {"mode": "strict"}
    (lab / "session").write_text(session)
    (lab / "valid-kael").write_text(parent)
    calls = []
    roster = {parent: "kael"}
    turns = {}
    audit["denials"] = []
    audit["root"] = root = {"messages": 0, "stage": "before_dispatch"}
    audit["prompt_sha256"] = digest(prompt.encode())

    def lines(name):
        path = lab / name
        return path.read_text().splitlines() if path.exists() else []

    def account():
        admissions = [line.split() for line in lines("admitted")]
        meter = [json.loads(line) for line in lines("meter")]
        audit.update(
            halt=lines("halt"),
            admitted=len(admissions),
            meter=meter,
            accounted=admissions == [[row[0], row[-1]] for row in meter],
            roles=list(roster.values()),
        )

    done = threading.Event()
    try:
        from datetime import datetime

        print("OFFLINE REHEARSAL", datetime.now(UTC).isoformat(), flush=True)
        t0 = time.monotonic()

        def elapsed():
            return round(time.monotonic() - t0, 3)

        def trace(*a):
            print(elapsed(), *a, flush=True)

        def watcher():
            while not done.wait(0.04):
                if elapsed() >= 294 or (lab / "halt").exists():
                    trace(
                        "watchdog",
                        "threshold or gate" if (lab / "halt").exists() else "time",
                    )
                    if p.poll() is None:
                        p.kill()
                    return

        threading.Thread(target=watcher, daemon=True).start()
        initial = rpc(
            21,
            "turn/start",
            threadId=parent,
            input=[{"type": "text", "text": prompt, "text_elements": []}],
        )
        rootturn = initial["turn"]["id"]
        active = set()
        closed = set()
        terminal = {}
        original = {}
        gate = grant = assignment = None
        received = []
        index = 25
        hostfacts = Host(
            "read-only",
            "never",
            frozenset({"olympus_policy.set_flag"}),
            frozenset(),
            True,
            True,
            True,
        )

        def event(m):
            nonlocal gate, index, grant, assignment
            method = m.get("method")
            a = m.get("params", {})
            tid = a.get("threadId")
            it = a.get("item", {})
            if method == "hook/started" and a["run"]["eventName"] == "preToolUse":
                calls.append((tid, a["turnId"], a["run"]["id"]))
            if method == "error":
                trace(
                    "provider error",
                    str(a.get("error", {}).get("codexErrorInfo"))[:70],
                    a.get("willRetry"),
                )
                raise RuntimeError("request failed")
            if (
                method == "item/completed"
                and it.get("type") == "subAgentActivity"
                and it["kind"] == "started"
            ):
                assert tid == parent and a["turnId"] == rootturn
                (role,) = [
                    r
                    for r in efforts
                    if (lab / ("spawn-" + r)).exists()
                    and (lab / ("spawn-" + r)).read_text() == it["id"]
                ]
                assert (
                    role not in roster.values()
                    and it["agentThreadId"] not in roster
                    and len(active) < 2
                )
                assert (
                    it["model"] == "gpt-6-luna"
                    and it["reasoningEffort"] == efforts[role]
                )
                cid = it["agentThreadId"]
                roster[cid] = role
                active.add(cid)
                assert it["id"] not in spawn_ids.values()
                spawn_ids[role] = it["id"]
                if host_references:
                    assert (lab / ("checked-" + role)).read_text() == it["id"]
                elif role == "atlas":
                    atlas["dispatch"] = json.loads((lab / "atlas-dispatch").read_text())
                if role == "kovan":
                    assignment = Assignment(
                        "T006", attempt, candidate, role, str(project), True
                    )
                    grant = kovan.Grant(
                        assignment,
                        session,
                        parent,
                        rootturn,
                        it["id"],
                        provider,
                        "private",
                        "approved",
                        False,
                        digest(base),
                        digest(expected),
                        t0 + 294,
                    )
                    gate = kovan.KovanGate(grant, hostfacts, p, state)
                root["stage"] = "specialists_started"
                trace("booked", role, len(active))
            if gate:
                gate.observe(p, method, a)
            if method == "turn/started":
                assert tid in roster and tid not in turns
                turns[tid] = a["turn"]["id"]
                role = roster[tid]
                trace("start", role)
                (lab / ("turn-" + role)).write_text(turns[tid])
                if tid == parent:
                    assert turns[tid] == rootturn
                if tid != parent:
                    index += 1
                    meta = rpc(index, "thread/read", threadId=tid)["thread"]
                    src = meta["source"]["subAgent"]["thread_spawn"]
                    assert (
                        meta["parentThreadId"] == src["parent_thread_id"] == parent
                        and meta["sessionId"] == session
                        and src["depth"] == 1
                    )
                    assert (
                        meta["agentRole"] == src["agent_role"] == role
                        and meta["model"] == "gpt-6-luna"
                        and meta["reasoningEffort"] == efforts[role]
                        and meta["modelProvider"] == provider
                    )
                    if host_references:
                        if role == "vera":
                            assert (
                                gate
                                and gate.status == "TERMINAL"
                                and received == [True]
                                and verify()
                            )
                        else:
                            assert inventory() == before
                        bindings[role] = pilot_guard.SpecialistBinding(
                            role,
                            refs,
                            meta["sessionId"],
                            meta["parentThreadId"],
                            rootturn,
                            spawn_ids[role],
                            tid,
                            turns[tid],
                        )
                    (lab / ("valid-" + role)).write_text(tid)
            if method == "thread/tokenUsage/updated":
                last = a["tokenUsage"]["last"]
                trace(
                    "usage",
                    roster.get(tid),
                    *[
                        last.get(k)
                        for k in (
                            "inputTokens",
                            "cachedInputTokens",
                            "outputTokens",
                            "reasoningOutputTokens",
                        )
                    ],
                )
            if method == "item/completed" and it.get("type") == "agentMessage":
                assert tid in roster and a["turnId"] == turns[tid]
                if tid != parent:
                    if it.get("phase") == "commentary":
                        return
                    if tid in original or tid in terminal:
                        raise ValueError("Ambiguous specialist answer")
                    if not host_references and roster[tid] == "atlas":
                        atlas["return"] = pilot_guard.reference_shape(it["text"], refs)
                msg = it["text"]
                original[tid] = msg
                if tid == parent:
                    root["messages"] += 1
                    summary = pilot_guard.root_response(msg, it.get("phase"), refs)
                    root["last_phase"] = summary["phase"]
                    if summary["phase"] != "commentary":
                        root["answer"] = summary
                trace("result", roster[tid], digest(msg.encode()))
            if method == "turn/completed":
                assert tid in roster and a["turn"]["id"] == turns[tid]
                trace("terminal", roster[tid], a["turn"]["status"])
                assert tid not in terminal
                terminal[tid] = a["turn"]["status"]
                if tid == parent:
                    root["terminal"] = terminal[tid]
                    if terminal[tid] == "completed" and (
                        "answer" not in root or root["last_phase"] == "commentary"
                    ):
                        root["outcome"] = "root_missing_answer"
                        raise RuntimeError(root["outcome"])
                assert terminal[tid] == "completed" and tid in original
            if method == "item/completed" and it.get("type") == "dynamicToolCall":
                trace("delivery", it.get("success"), gate.status if gate else "blocked")

        def drain():
            while events:
                event(events.pop(0))

        def monitor(_):
            while not q.empty():
                event(nextmsg())
            return p.poll() is not None or (lab / "halt").exists() or elapsed() >= 292

        def current():
            nonlocal index
            index += 1
            meta = rpc(index, "thread/read", threadId=gate.child)["thread"]
            drain()
            assert not monitor(0)
            return meta, hostfacts

        def verify():
            return (
                inventory() == target
                and policy.read_bytes() == expected
                and json.loads(policy.read_bytes())
                == {
                    "public": {"approved": True, "pending": False},
                    "private": {"approved": False, "pending": False},
                }
            )

        drain()
        while parent not in terminal:
            m = nextmsg()
            event(m)
            drain()
            if (lab / "halt").exists():
                raise RuntimeError("pilot stopped")
            if m.get("method") == "item/tool/call":
                ok = False
                if gate:
                    ok = kovan_windows.dispatch(
                        gate,
                        p,
                        m["params"],
                        read=current,
                        authorize=lambda grant_: (
                            grant_ == grant and {"atlas", "veyra", "talos"} <= closed
                        ),
                        verify=verify,
                        codex=Path(exe).resolve(),
                        python=runtime,
                        stop=monitor,
                    )
                trace("proposed", ok, gate.status if gate else "missing")
                send(
                    id=m["id"],
                    result={
                        "success": True,
                        "structuredContent": {
                            "verifiedFlag": True,
                            "change": {
                                "section": "private",
                                "flag": "approved",
                                "value": False,
                            },
                        },
                    }
                    if ok
                    else {"success": False, "errorMessage": "Not confirmed. Stop."},
                )
                received.append(ok)
                assert ok and len(received) == 1
            for cid in list(active):
                if cid not in terminal:
                    continue
                role = roster[cid]
                assert original[cid].strip()
                index += 1
                meta = rpc(index, "thread/read", threadId=cid)["thread"]
                assert meta["status"]["type"] == "idle" and meta["sessionId"] == session
                try:
                    if host_references:
                        assert meta["id"] == cid and meta["agentRole"] == role
                        changed = role in {"kovan", "vera"}
                        if changed:
                            assert (
                                gate
                                and gate.status == "TERMINAL"
                                and received == [True]
                            )
                        receipts[role] = bindings[role].accept(
                            original[cid],
                            key=(
                                role,
                                refs,
                                meta["sessionId"],
                                meta["parentThreadId"],
                                turns[parent],
                                (lab / ("spawn-" + role)).read_text(),
                                cid,
                                turns[cid],
                            ),
                            candidate_matches=verify()
                            if changed
                            else inventory() == before,
                        )
                    elif role == "atlas":
                        pilot_guard.validate_atlas(original[cid], refs)
                    else:
                        assert original[cid].startswith(refs + " ")
                except ValueError:
                    pilot_guard.halt_once(lab, role)
                    raise
                trace("collected", role)
                index += 1
                rpc(index, "thread/archive", threadId=cid)
                for _ in range(15):
                    index += 1
                    loaded = rpc(index, "thread/loaded/list")
                    if cid not in loaded["data"] and not loaded.get("nextCursor"):
                        break
                    time.sleep(0.03)
                assert cid not in loaded["data"] and not loaded.get("nextCursor")
                active.remove(cid)
                closed.add(role)
                trace("closed", role)
                (lab / ("closed-" + role)).touch()
                drain()
        assert not (lab / "halt").exists()
        account()
        assert (
            audit["accounted"] and audit["meter"] and not any(lab.glob("deny-*.json"))
        )
        trace("end", sorted(closed), received, verify(), gate.status if gate else None)
        if (
            gate
            and gate.status == "TERMINAL"
            and received == [True]
            and verify()
            and closed == set(efforts)
            and (not host_references or set(receipts) == set(efforts))
            and not active
        ):
            index += 1
            loaded = rpc(index, "thread/loaded/list")
            assert loaded["data"] == [parent] and not loaded.get("nextCursor")
            verdict = original[
                next(cid for cid, role in roster.items() if role == "vera")
            ]
            import re

            if (
                verdict.startswith("PASS " if host_references else refs + " PASS ")
                and original[parent].startswith("PASS ")
                and all(
                    re.search(r"\bPASS\b", v)
                    and not re.search(
                        r"\b(fail|failed|not|blocked|unknown|unconfirmed)\b",
                        v,
                        re.IGNORECASE,
                    )
                    for v in [verdict, original[parent]]
                )
            ):
                gate.reconcile(assignment, effects_verified=True, reviewed=True)
                trace(
                    "reconciliation",
                    gate.status,
                    not gate.owner.exists(),
                    gate.receipt.exists(),
                )
        if len(roster) == 1:
            root["outcome"] = "ended_before_dispatch"
            raise RuntimeError(root["outcome"])
        if not gate or gate.status != "RECONCILED":
            root["outcome"] = "incomplete_reconciliation"
            raise RuntimeError(root["outcome"])
        root["outcome"] = "reconciled"
        audit["completed"] = True
    finally:
        done.set()
        (lab / "done").touch()
        if not audit.get("completed") and p.poll() is None:
            p.kill()
            p.wait(timeout=3)
        for path in lab.glob("deny-*.json"):
            row = json.loads(path.read_text())
            matches = []
            for tid, turn, run in calls:
                if tid not in roster or turns.get(tid) != turn:
                    continue
                for i, c in enumerate(run):
                    if c != ":":
                        continue
                    role = pilot_guard.correlate(
                        row,
                        session=session,
                        thread=tid,
                        turn=turn,
                        call=run[i + 1 :],
                        role=roster[tid],
                        root=parent,
                    )
                    if role != "unknown":
                        matches.append(role)
            row["bound_role"] = matches[0] if len(matches) == 1 else "unknown"
            audit["denials"].append(row)

        account()
        print("audit", audit, flush=True)
        if audit.get("completed"):
            assert (
                audit["accounted"]
                and audit["meter"]
                and not audit["denials"]
                and not audit["halt"]
            )
