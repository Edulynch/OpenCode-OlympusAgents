"""Opt-in request admission for the pinned Windows client. Also runs as an isolated hook."""

import json
from pathlib import Path
import subprocess
import sys
import time


EVENTS = ("preModelRequest", "postModelRequest")


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def meter(root):
    return [json.loads(row) for row in (root / "meter").read_text().splitlines()]


def totals(rows):
    return dict(requests=len(rows), input=sum(row[1] for row in rows), output=sum(row[2] for row in rows))


def admit(root, data):
    """Serialize admission until the matching post hook has persisted its receipt."""
    role = data.get("agent_type") or "kael"
    check(role in ("kael", "kovan") and data["model"] == "gpt-6-luna", "role or model")
    check(type(data["attempt_number"]) is int and data["attempt_number"] == 1 and data["kind"] == "sampling", "retry or compaction")
    request = data["request_id"]
    check(isinstance(request, str) and request, "request id")
    owner = [request, role, data["thread_id"]]
    check(isinstance(owner[2], str) and owner[2], "thread")
    active = root / "active"
    if data["hook_event_name"] == "PreModelRequest":
        until = time.monotonic() + 25
        while True:
            check(not (root / "halt").exists() and time.monotonic() < until, "busy or stopped")
            try:
                with active.open("x") as out:
                    json.dump(owner, out)
                break
            except FileExistsError:
                time.sleep(.02)
        rows = meter(root)
        limits = json.loads((root / "limits").read_text())
        check(not any(row[0][0] == request for row in rows), "duplicate request")
        check(all((row[0][1] == role) == (row[0][2] == owner[2]) for row in rows), "changed identity")
        check(rows or role == "kael", "missing coordinator")
        check(all(n < limit for n, limit in zip(totals(rows).values(), limits, strict=True)), "budget exhausted")
        check(not (root / "halt").exists(), "stopped")
        (root / "pending").touch()
        return
    check(data["hook_event_name"] == "PostModelRequest" and json.loads(active.read_text()) == owner,
          "unpaired receipt")
    usage = data["token_usage"]
    check(data["status"] == "completed" and usage, "missing usage")
    i, o = usage["input_tokens"], usage["output_tokens"]
    check(type(i) is int and i > 0 and type(o) is int and o >= 0, "invalid usage")
    with (root / "meter").open("a") as out:
        print(json.dumps([owner, i, o]), file=out)
    (root / "pending").unlink()
    active.unlink()


def hook(root):
    try:
        admit(root, json.load(sys.stdin))
    except Exception as error:
        # A model hook returning an error alone may let Codex continue. Hold it until host shutdown.
        reason = "budget exhausted" if str(error) == "budget exhausted" else "invalid request or receipt"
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
        report["budget"] = dict(zip(("requests", "input", "output"), limits, strict=True))
        self.expected = None
        self.counts = dict.fromkeys(EVENTS, 0)

    def prepare(self, lab, config):
        self.root = lab / "budget"
        self.root.mkdir()
        (self.root / "limits").write_text(json.dumps(list(self.report["budget"].values())))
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
                        and h["enabled"] and not h["async"] and h["matcher"] is None
                        and h["timeoutSec"] == 360 for h in hooks), "Unexpected budget controls.")
        keys = {h["key"]: h["currentHash"] for h in hooks}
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

    def observe(self, method, run):
        require(run["source"] == "sessionFlags" and run["eventName"] in EVENTS
                and run["executionMode"] == "sync" and run["handlerType"] == "command"
                and run["status"] == ("completed" if method == "hook/completed" else "running"),
                "Budget hook failed.")
        if method == "hook/completed":
            self.counts[run["eventName"]] += 1

    def finish(self, roles):
        rows = meter(self.root)
        require(rows and {owner[2]: owner[1] for owner, _, _ in rows} == roles
                and all(n == len(rows) for n in self.counts.values())
                and not (self.root / "active").exists() and not (self.root / "halt").exists(),
                "Incomplete budget receipts.")

    def stop(self, process):
        process.kill()
        process.wait()
        (self.root / "done").touch()
        rows = meter(self.root)
        self.report["usage"] = totals(rows) if rows else None
        self.report["receipts_complete"] = not (self.root / "pending").exists()
