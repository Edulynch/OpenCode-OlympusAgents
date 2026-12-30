"""Offline #410 contract test. Only a local Python mock runs over private stdio."""

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path

ROOT = "00000000-0000-4000-8000-000000000001"
CHILD = "00000000-0000-4000-8000-000000000002"
OTHER = "00000000-0000-4000-8000-000000000003"
SESSION = "00000000-0000-4000-8000-000000000004"
OP = {"namespace": "pilot", "tool": "mark", "arguments": {"marker": "M"}}
SOURCE = {
    "subAgent": {
        "thread_spawn": {"depth": 1, "parent_thread_id": ROOT, "agent_role": "kovan"}
    }
}
PROFILE = {
    "agentRole": "kovan",
    "parentThreadId": ROOT,
    "model": "gpt-6-luna",
    "reasoningEffort": "medium",
    "source": SOURCE,
    "cwd": "C:/fixture",
    "modelProvider": "offline",
    "status": {"type": "active", "activeFlags": []},
}
SPAWN = {
    "type": "collabAgentToolCall",
    "tool": "spawnAgent",
    "id": "spawn-1",
    "senderThreadId": ROOT,
    "receiverThreadIds": [CHILD],
    "agentsStates": {},
    "status": "completed",
}
ITEM = {"id": "call-1", "type": "dynamicToolCall", "status": "inProgress", **OP}
TURN = {"id": "turn-1", "status": "inProgress", "items": [ITEM]}
CALL = {
    "threadId": CHILD,
    "turnId": "turn-1",
    "callId": "call-1",
    "supportedResultFormat": "structuredContent",
    **OP,
}
META = {
    **PROFILE,
    "sessionId": SESSION,
    "id": CHILD,
    "cliVersion": "0.179.0",
    "createdAt": 1,
    "updatedAt": 2,
    "ephemeral": True,
    "preview": "",
    "projectId": None,
    "turns": [TURN],
}
INIT = {
    "userAgent": "fixture",
    "codexHome": "C:/fixture-home",
    "platformFamily": "windows",
    "platformOs": "windows",
}


def unique(pairs):
    d = dict(pairs)
    if len(d) != len(pairs):
        raise ValueError("duplicate key")
    return d


def send(stream, data):
    stream.write(json.dumps(data, separators=(",", ":")) + "\n")
    stream.flush()


def receive(stream):
    line = stream.readline(16385)
    if not line:
        raise EOFError
    if not line.endswith("\n") or len(line) > 16384:
        raise ValueError("oversized")
    return json.loads(line, object_pairs_hook=unique)


FAILURES = {
    "stale-file",
    "deadline",
    "spent",
    "late-revoke",
    "late-disconnect",
    "after-write",
}


def mock(case, integrated=False):
    def emit(**data):
        send(sys.stdout, data)

    def expect(method):
        packet = receive(sys.stdin)
        assert packet["method"] == method
        return packet

    hello = expect("initialize")
    emit(id=hello["id"], result=INIT)
    expect("initialized")
    spawn = deepcopy(SPAWN)
    if case == "ambiguous":
        spawn["receiverThreadIds"].append(OTHER)
    if case == "unrelated":
        spawn["senderThreadId"] = OTHER
    if case == "failed-spawn":
        spawn["status"] = "failed"
    if case == "wrong-child":
        spawn["receiverThreadIds"] = [OTHER]
    emit(
        method="item/completed",
        params={
            "threadId": ROOT,
            "turnId": "parent-turn",
            "item": spawn,
            "completedAtMs": 1,
        },
    )

    def snapshot(initial):
        read = expect("thread/read")
        assert read["params"] == {
            "threadId": spawn["receiverThreadIds"][0],
            "includeTurns": True,
        }
        if read["id"] == 4:
            if case == "late-disconnect":
                return False
            if case == "late-revoke":
                emit(
                    method="turn/completed",
                    params={
                        "threadId": CHILD,
                        "turn": {**TURN, "status": "interrupted"},
                    },
                )
                return False
        meta = deepcopy(META)
        if integrated:
            meta["cwd"] = str(Path.cwd())
        meta["id"] = spawn["receiverThreadIds"][0]
        if case == "foreign-session":
            meta["sessionId"] = OTHER
        if initial:
            meta["turns"] = []
            if case == "initial-impersonation":
                meta["agentRole"] = "vera"
        else:
            if case == "disconnect":
                return False
            if case == "revoked":
                emit(
                    method="turn/completed",
                    params={
                        "threadId": CHILD,
                        "turn": {**TURN, "status": "interrupted"},
                    },
                )
                return False
            if case == "rpc-error":
                emit(id=read["id"], error={"code": -32603, "message": "fixture"})
                return False
            if case.startswith("field-"):
                meta[case[6:]] = "wrong"
            if case.startswith("absent-"):
                meta.pop(case[7:])
            if case == "depth":
                meta["source"]["subAgent"]["thread_spawn"]["depth"] = 2
            if case == "lineage":
                meta["source"]["subAgent"]["thread_spawn"]["parent_thread_id"] = OTHER
            if case == "closed":
                meta["turns"][0]["status"] = "completed"
            if case == "old-item":
                meta["turns"][0]["items"][0]["status"] = "completed"
            if case == "duplicate-item":
                meta["turns"][0]["items"].append(ITEM)
            if case == "other-turn":
                meta["turns"][0]["id"] = "other"
            if case == "edited-item":
                meta["turns"][0]["items"][0]["arguments"] = {"marker": "Z"}
        emit(
            id=999 if case == "correlation" and not initial else read["id"],
            result={"thread": meta},
        )
        return True

    snapshot(True)
    call = deepcopy(CALL)
    if case.startswith("call-"):
        call[case[5:]] = "wrong"
    if case == "sibling":
        call["threadId"] = OTHER
    if case == "forgery":
        call["arguments"]["role"] = "kovan"
    if case == "path":
        call["arguments"]["path"] = "../other"
    if case == "duplicate-key":
        print(
            '{"id":7,"method":"item/tool/call","params":{},"params":'
            + json.dumps(CALL)
            + "}",
            flush=True,
        )
        return
    emit(method="item/tool/call", id=7, params=call)
    if not snapshot(False):
        return
    if integrated and case != "spent" and not snapshot(False):
        return
    if case in FAILURES:
        assert receive(sys.stdin) == {
            "id": 7,
            "result": {"success": False, "errorMessage": "unconfirmed, do not retry"},
        }
        return
    assert receive(sys.stdin) == {
        "id": 7,
        "result": {"success": True, "structuredContent": {"simulated": True}},
    }
    if case in ("replay", "new-id"):
        emit(method="item/tool/call", id=8 if case == "new-id" else 7, params=call)
        assert receive(sys.stdin)["result"]["success"] is False


class Denied(Exception):
    pass


def require(valid):
    if not valid:
        raise Denied


def host(p, receipt, owner, edit=None):
    def rpc(n, method, params):
        send(p.stdin, {"method": method, "id": n, "params": params})
        packet = receive(p.stdout)
        require(
            type(packet.get("id")) is int
            and packet["id"] == n
            and set(packet) == {"id", "result"}
        )
        return packet["result"]

    rpc(
        1,
        "initialize",
        {
            "clientInfo": {"name": "fixture", "version": "1"},
            "capabilities": {"experimentalApi": True},
        },
    )
    send(p.stdin, {"method": "initialized", "params": {}})
    event = receive(p.stdout)
    require(event["method"] == "item/completed")
    require(p is owner)
    origin = event["params"]
    require(origin["threadId"] == ROOT and origin["turnId"] == "parent-turn")
    spawn = origin["item"]
    require(
        all(
            spawn.get(k) == SPAWN[k]
            for k in ("id", "tool", "type", "status", "senderThreadId")
        )
    )
    children = spawn["receiverThreadIds"]
    require(
        len(children) == 1
        and isinstance(children[0], str)
        and children[0] not in ("", ROOT)
    )
    child = children[0]

    def read(n):
        meta = rpc(n, "thread/read", {"threadId": child, "includeTurns": True})[
            "thread"
        ]
        require(
            meta["id"] == child and all(meta.get(k) == v for k, v in PROFILE.items())
        )
        require(type(meta["source"]["subAgent"]["thread_spawn"]["depth"]) is int)
        require(isinstance(meta["sessionId"], str) and meta["sessionId"])
        return meta

    session = read(2)["sessionId"]
    require(session == SESSION)  # Trusted root session, shared by siblings.
    packet = receive(p.stdout)
    require(packet["method"] == "item/tool/call" and type(packet["id"]) is int)
    call = packet["params"]
    require(all(isinstance(call[k], str) and call[k] for k in ("callId", "turnId")))
    require(call["threadId"] == child and all(call.get(k) == v for k, v in OP.items()))
    require(call["supportedResultFormat"] == "structuredContent")

    def verify(n):
        meta = read(n)
        require(meta["sessionId"] == session)
        live = [t for t in meta["turns"] if t["status"] == "inProgress"]
        require(len(live) == 1 and live[0]["id"] == call["turnId"])
        items = [i for i in live[0]["items"] if i["id"] == call["callId"]]
        require(
            len(items) == 1
            and items[0]["type"] == "dynamicToolCall"
            and items[0]["status"] == "inProgress"
        )
        require(all(items[0].get(k) == v for k, v in OP.items()))
        require(p is owner and p.poll() is None)

    verify(3)
    require(not receipt)
    receipt.append((child, session, call["turnId"], call["callId"]))
    if edit is not None and not edit(receipt[0], lambda: verify(4)):
        send(
            p.stdin,
            {
                "id": packet["id"],
                "result": {
                    "success": False,
                    "errorMessage": "unconfirmed, do not retry",
                },
            },
        )
        return "refused"
    send(
        p.stdin,
        {
            "id": packet["id"],
            "result": {"success": True, "structuredContent": {"simulated": True}},
        },
    )
    line = p.stdout.readline(16385)
    if line == "":
        return "accepted"
    require(len(line) <= 16384 and line.endswith("\n"))
    replay = json.loads(line, object_pairs_hook=unique)
    require(receipt and replay["method"] == "item/tool/call")
    send(
        p.stdin,
        {"id": replay["id"], "result": {"success": False, "errorMessage": "consumed"}},
    )
    return "replay"


def run(case, owner=None, *, edit=None, runtime=sys.executable, env=None, cwd=None):
    receipt = []
    with subprocess.Popen(
        [
            runtime,
            "-I",
            "-S",
            "-B",
            str(Path(__file__).resolve()),
            case,
            *(["integrated"] if edit else []),
        ],
        env=env,
        cwd=cwd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf8",
    ) as p:
        with ThreadPoolExecutor(max_workers=1) as pool:
            task = pool.submit(
                host, p, receipt, owner if owner is not None else p, edit
            )
            try:
                outcome = task.result(timeout=15 if edit else 4)
            except (Denied, ValueError, EOFError, KeyError):
                outcome = "denied"
            finally:
                if not task.done():
                    p.kill()
                p.stdin.close()
                try:
                    p.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    p.kill()
                    raise
        assert p.returncode == 0, (case, p.returncode)
    expected = {"valid": "accepted", "replay": "replay", "new-id": "replay"}.get(
        case, "denied"
    )
    if case in FAILURES:
        expected = "denied" if case in {"late-revoke", "late-disconnect"} else "refused"
    assert outcome == expected and len(receipt) == int(
        expected != "denied" or case in FAILURES
    ), (
        case,
        outcome,
        receipt,
    )

    return p


def scenarios():
    cases = [
        "valid",
        "replay",
        "new-id",
        "ambiguous",
        "unrelated",
        "failed-spawn",
        "wrong-child",
        "initial-impersonation",
        "disconnect",
        "revoked",
        "rpc-error",
        "depth",
        "lineage",
        "closed",
        "old-item",
        "duplicate-item",
        "other-turn",
        "edited-item",
        "correlation",
        "foreign-session",
        "sibling",
        "forgery",
        "path",
        "duplicate-key",
    ]
    cases.extend(
        prefix + key
        for prefix in ("field-", "absent-")
        for key in (*PROFILE, "id", "sessionId")
    )
    cases.extend("call-" + key for key in CALL)
    return cases


def suite():
    cases = scenarios()
    for case in cases:
        old = run(case)
        if case in ("valid", "disconnect"):
            run("reconnect", owner=old)
    print(
        f"{len(cases) + 2} scenarios passed. One positive control, two replay scenarios, {len(cases) - 3} denials and two rejected reconnects."
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    if len(sys.argv) == 1:
        suite()
    else:
        try:
            mock(sys.argv[1], sys.argv[2:] == ["integrated"])
        except EOFError:
            pass
