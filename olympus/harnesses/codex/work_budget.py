"""One admission queue per Codex work session. Also runs as an isolated hook."""

import json
from pathlib import Path
import subprocess
import sys
import time


EVENTS = ("preModelRequest", "postModelRequest")
ROLES = ("kael", "kovan", "atlas", "veyra", "vera", "talos")


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def meter(root):
    rows = [json.loads(row) for row in (root / "meter").read_text().splitlines()]
    for row in rows:
        check(isinstance(row, list) and len(row) == 3 and isinstance(row[0], list)
              and len(row[0]) == 5 and all(isinstance(v, str) and v.strip() for v in row[0])
              and type(row[1]) is int and row[1] > 0 and type(row[2]) is int and row[2] >= 0,
              "malformed receipt")
    return rows


def totals(rows):
    return dict(requests=len(rows), input=sum(row[1] for row in rows), output=sum(row[2] for row in rows))


def available(rows, limits):
    return limits is None or all(n < limit for n, limit in zip(totals(rows).values(), limits, strict=True))


def admit(root, data):
    """Serialize admission until the matching post hook has persisted its receipt."""
    role = "kael" if data.get("agent_type") is None else data["agent_type"]
    limits = json.loads((root / "limits").read_text())
    roles = ROLES if limits is None else ("kael", "kovan")
    check(role in roles and data["model"] == "gpt-6-luna", "role or model")
    check(type(data["attempt_number"]) is int and data["attempt_number"] == 1
          and data["kind"] == "sampling", "retry or compaction")
    owner = [data["request_id"], role, data["thread_id"], data["session_id"], data["turn_id"]]
    check(all(isinstance(v, str) and v.strip() for v in owner), "missing request identity")
    active = root / "active"
    if data["hook_event_name"] == "PreModelRequest":
        until = time.monotonic() + 25
        while True:
            check(not (root / "halt").exists() and not (root / "closing").exists()
                  and time.monotonic() < until, "busy or stopped")
            try:
                with active.open("x") as out:
                    json.dump(owner, out)
                break
            except FileExistsError:
                time.sleep(.02)
        rows = meter(root)
        check(not any(row[0][0] == owner[0] for row in rows), "duplicate request")
        check(all(prior[3] == owner[3] and (prior[1] == role) == (prior[2] == owner[2])
                  and (prior[2] != owner[2] or prior[4] == owner[4]) for prior, _, _ in rows),
              "changed identity")
        check(rows or role == "kael", "missing coordinator")
        check(available(rows, limits), "budget exhausted")
        check(not (root / "halt").exists(), "stopped")
        return owner
    check(data["hook_event_name"] == "PostModelRequest" and json.loads(active.read_text()) == owner,
          "unpaired receipt")
    usage = data["token_usage"]
    check(data["status"] == "completed" and usage, "missing usage")
    i, o = usage["input_tokens"], usage["output_tokens"]
    check(type(i) is int and i > 0 and type(o) is int and o >= 0, "invalid usage")
    with (root / "meter").open("a") as out:
        print(json.dumps([owner, i, o]), file=out)
    active.unlink()


def confirm(root, owner):
    """Only the checked native host can move this exact request to the permit file."""
    request, permit = root / "request", root / "permit"
    check(not request.exists() and not permit.exists(), "unexpected permission")
    draft = root / "draft"
    with draft.open("x") as out:
        json.dump(owner, out)
    draft.rename(request)
    until = time.monotonic() + 25
    while not permit.exists():
        check(not (root / "closing").exists() and not (root / "halt").exists()
              and time.monotonic() < until, "host admission unavailable")
        time.sleep(.01)
    check(json.loads(permit.read_text()) == owner and not request.exists()
          and not (root / "closing").exists() and not (root / "halt").exists(), "stale permission")
    permit.unlink()


def hook(root):
    try:
        owner = admit(root, json.load(sys.stdin))
        if owner:
            confirm(root, owner)
    except Exception as error:
        # A model hook returning an error alone may let Codex continue. Hold it until host shutdown.
        reason = "budget exhausted" if str(error) == "budget exhausted" else "invalid request or receipt"
        if root.exists():
            (root / "halt").write_text(reason)
        while root.exists() and not (root / "done").exists():
            time.sleep(.05)
        sys.exit(2)


if __name__ == "__main__":
    hook(Path(sys.argv[1]))
    sys.exit(0)


from .work_session import require


class Budget:
    def __init__(self, limits, report):
        self.report = report
        self.limits = tuple(limits) if limits is not None else None
        if limits is not None:
            report["budget"] = dict(zip(("requests", "input", "output"), limits, strict=True))
        self.expected = None
        self.counts = dict.fromkeys(EVENTS, 0)
        self.waiting = set()
        self.running = {}
        self.admitted = []

    def prepare(self, lab, config):
        self.root = lab / "budget"
        self.root.mkdir()
        (self.root / "limits").write_text(json.dumps(self.limits))
        (self.root / "meter").touch()
        self.command = subprocess.list2cmdline([sys.executable, "-I", "-S", "-B", "-X", "utf8",
                                                str(Path(__file__).resolve()), str(self.root)])
        command = json.dumps(self.command, ensure_ascii=False)
        self.entries = ",".join(event[0].upper() + event[1:] +
                                '=[{hooks=[{type="command",timeout=360,command=' + command + '}]}]'
                                for event in EVENTS)
        config["hooks"] = "{" + self.entries + "}"

    def verify(self, rows):
        require(len(rows) == 1 and not rows[0]["warnings"] and not rows[0]["errors"])
        hooks = rows[0]["hooks"]
        require(len(hooks) == 2 and {h["eventName"] for h in hooks} == set(EVENTS)
                and all(h["source"] == "sessionFlags" and h["command"] == self.command
                        and h["enabled"] is True and h["async"] is False and h["matcher"] is None
                        and h["timeoutSec"] == 360 for h in hooks), "Unexpected budget controls.")
        keys = {h["key"]: h["currentHash"] for h in hooks}
        require(len(keys) == 2 and all(isinstance(v, str) and v for v in (*keys, *keys.values())),
                "Missing or duplicate budget hook identity.")
        if self.expected is None:
            self.discovered = keys
        else:
            require(keys == self.expected and all(h["trustStatus"] == "trusted" for h in hooks),
                    "Budget controls not trusted.")

    def trust(self, config):
        self.expected = self.discovered
        state = ",".join(json.dumps(k) + "={trusted_hash=" + json.dumps(v) + "}"
                         for k, v in self.expected.items())
        config["hooks"] = "{" + self.entries + ",state={" + state + "}}"

    def observe(self, method, data):
        run = data["run"]
        require(run["source"] == "sessionFlags" and run["eventName"] in EVENTS
                and run["executionMode"] == "sync" and run["handlerType"] == "command"
                and run["status"] == ("completed" if method == "hook/completed" else "running"),
                "Budget hook failed.")
        event = run["eventName"]
        key = (data["threadId"], data["turnId"])
        if method == "hook/started":
            require(run["id"] and run["id"] not in self.running)
            self.running[run["id"]] = (key, event)
            if event == EVENTS[0]:
                require(key not in self.waiting)
                self.waiting.add(key)
        else:
            require(self.running.pop(run["id"], None) == (key, event))
            require(event != EVENTS[0] or key not in self.waiting)
            self.counts[event] += 1

    def authorize(self, session):
        """Service the next lock holder, even when hook notifications arrived out of order."""
        request = self.root / "request"
        if not request.exists():
            return False
        owner = json.loads(request.read_text())
        _, role, tid, native_session, turn = owner
        if (tid, turn) not in self.waiting:
            return False
        require(native_session == session.session and session.roles.get(tid) == role
                and session.turns.get(tid) == turn and tid not in session.finished,
                "Unverified request identity. Admission stopped.")
        rows = meter(self.root)
        require([row[0] for row in rows] == self.admitted, "Missing or conflicting previous receipt.")
        require(available(rows, self.limits), "Budget exhausted.")
        session.identity(tid, active=True)
        session.recheck()
        session.client.check_windows()
        if session.provider == "openai":
            session.client.check_subscription()
        else:
            require(session.provider == "offline" and session.client.owner is None)
            if session.trial is not None:
                session.trial.check_usage()
        require(not (self.root / "halt").exists() and not (self.root / "closing").exists()
                and json.loads((self.root / "active").read_text()) == owner)
        self.waiting.remove((tid, turn))
        request.rename(self.root / "permit")
        self.admitted.append(owner)
        return True

    def finish(self, roles):
        rows = meter(self.root)
        require(rows and not self.waiting and not self.running
                and [row[0] for row in rows] == self.admitted
                and {owner[2]: owner[1] for owner, _, _ in rows} == roles
                and all(n == len(rows) for n in self.counts.values())
                and not (self.root / "active").exists() and not (self.root / "halt").exists(),
                "Incomplete budget receipts.")

    def stop(self, process):
        # Stop new admissions first. A post hook can still be writing the original receipt
        # when the tool dispatcher rejects an effect. Never send another model request.
        (self.root / "closing").touch()
        until = time.monotonic() + 1.5
        while (self.root / "active").exists() and not (self.root / "halt").exists():
            if time.monotonic() >= until or (self.root / "request").exists():
                break
            time.sleep(.02)
        process.kill()
        process.wait()
        (self.root / "done").touch()
        self.report.update(usage=None, receipts_complete=False)
        rows = meter(self.root)
        owners = [row[0] for row in rows]
        if owners == self.admitted[:len(rows)]:
            self.report["usage"] = totals(rows) if rows else None
            self.report["receipts_complete"] = owners == self.admitted
