"""Paired hook replays for #410. No Codex client, editor, account or grant."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if __name__ == "__main__":
    sys.path[:0] = [str(HERE), str(ROOT)]

from olympus.harnesses.codex import pilot_guard
import shadow_410
from l3_410 import LIMITS, ROLES

WAIT = "collaborationwait_agent"
LIST = "collaborationlist_agents"
FLAG = "olympus_policyset_flag"
DELTA = dict(section="private", flag="approved", value=False)
CHILD = dict(agent_type="kovan", agent_id="private-child", turn_id="private-child-turn")
PAIR = [{"agent_name": n, "agent_status": "running"} for n in ("/root", "/root/kovan")]


def cases():
    # Each case is independent. The shadow never feeds a changed decision into a later call.
    def case(label, name, args, expected, state="", **overrides):
        event = dict(hook_event_name="PreToolUse", model="gpt-6-luna", session_id="private-session",
                     turn_id="private-turn", tool_name=name, tool_input=args, tool_use_id="private-call")
        return label, event | overrides, state, tuple(expected.split())

    yield case("default wait", WAIT, {}, "pass pass")
    yield case("long wait", WAIT, {"timeout_ms": 3600000}, "pass stop")
    yield case("invalid wait", WAIT, {"extra": True}, "pass stop")
    yield case("cell termination", "functionswait", {"terminate": True}, "stop stop")
    yield case("parent exec", "functionsexec", {}, "stop stop")
    yield case("parent proposal", FLAG, DELTA, "stop stop")
    yield case("child exec", "functionsexec", {}, "pass stop", **CHILD)
    yield case("partial proposal", FLAG, {"value": True}, "pass stop", **CHILD)
    yield case("child status", LIST, {}, "stop stop", **CHILD)
    yield case("model discovery", "functionslist_agent_models", {}, "stop stop")
    yield case("unmapped", "private-unknown", {"private": "private-data"}, "stop stop")
    yield case("status", LIST, {}, "pass pass")
    yield case("status after reservation", LIST, {}, "pass stop", "reserved")
    yield case("repeat status", LIST, {}, "stop stop", "checked")
    yield case("filtered", LIST, {"path_prefix": "private-path"}, "stop deny-review")
    yield case("filtered without reserve", LIST, {"path_prefix": "private-path"}, "stop stop", "tight")
    yield case("typed proposal", FLAG, DELTA, "pass pass", **CHILD)
    yield case("proposal during status", FLAG, DELTA, "pass defer", "pending", **CHILD)
    yield case("proposal after status", FLAG, DELTA, "pass pass", "checked", **CHILD)
    yield case("duplicate proposal", FLAG, DELTA, "pass stop", "reserved", **CHILD)
    yield case("integer is not Boolean", FLAG, DELTA | {"value": 0}, "pass stop", **CHILD)
    yield case("stale session", WAIT, {}, "stop stop", session_id="stale")
    yield case("forged root", WAIT, {}, "stop stop", agent_id="private-child")
    yield case("expired", WAIT, {}, "pass stop", "expired")
    yield case("no continuation", WAIT, {}, "pass stop", "exhausted")
    yield case("valid response", LIST, {}, "pass pass", "pending",
               hook_event_name="PostToolUse", tool_response=json.dumps({"agents": PAIR}))
    yield case("extra agent", LIST, {}, "stop stop", "pending",
               hook_event_name="PostToolUse", tool_response=json.dumps({"agents": PAIR + PAIR}))
    yield case("missing status proof", LIST, {}, "stop stop", "pending", hook_event_name="PreModelRequest",
               thread_id="private-root", request_id="private-request", attempt_number=1, kind="sampling")


def replay(event, state, observed, *, current=False):
    with tempfile.TemporaryDirectory(prefix="d-shadow-") as tmp:
        base = Path(tmp)
        shutil.copyfile(pilot_guard.__file__, base / "pilot_guard.py")
        hook = (HERE / "pilot_hook_410.py").read_text(encoding="utf8")
        assert hook.count("L3 = None") == 1
        settings = (ROLES["D"], *LIMITS["D"])
        if current:
            # Exercise today's D arbitration. Retain the original baseline for historical replay.
            import d_effects_410
            assert hook.count("EFFECTS = False") == 1
            hook = hook.replace("EFFECTS = False", "EFFECTS = True")
            shutil.copyfile(d_effects_410.__file__, base / "d_effects_410.py")
        (base / "probe.py").write_text(hook.replace("L3 = None", f"L3 = {settings!r}"), encoding="utf8")
        if observed and not current:
            shutil.copyfile(shadow_410.__file__, base / "observer.py")
        journal = base / "journal"
        journal.mkdir()
        if state == "reserved":
            (journal / "writer.lock").write_text("private-reservation")
        if state in ("pending", "checked"):
            (base / "status-used").write_text(pilot_guard.reference("private-call"))
        if state == "checked":
            (base / "status-checked").touch()
        count = {"tight": 3, "exhausted": 6}.get(state, 2)
        for name, value in {
            "session": "private-session", "valid-kael": "private-root", "turn-kael": "private-turn",
            "valid-kovan": "private-child", "turn-kovan": "private-child-turn", "spawn-kovan": "private-spawn",
            "status-open": "", "admitted": "kael private-call\n" * count,
            "shadow-limit": str(LIMITS["D"][0]),
            "shadow-deadline": str(time.monotonic() + (-1 if state == "expired" else 290)),
        }.items():
            (base / name).write_text(value)
        if current:
            (base / "effect-deadline").write_bytes((base / "shadow-deadline").read_bytes())
            if state == "reserved":
                (base / "effect-owner").write_text("write-private-call")
                (base / "proposal-once").touch()
                (base / "status-open").unlink()
            if state == "pending":
                (base / "effect-owner").write_text("read-" + pilot_guard.reference("private-call"))
            if state == "exhausted":
                (base / "final-slot").touch()
        before = [shadow_410.snapshot(base, event, pilot_guard)] if current and observed else []
        script = base / ("observer.py" if observed and not current else "probe.py")
        with subprocess.Popen([sys.executable, "-I", "-S", "-B", str(script)], text=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
            try:
                proc.stdin.write(json.dumps(event))
                proc.stdin.close()
                end = time.monotonic() + 8
                while proc.poll() is None and time.monotonic() < end:
                    if current and state == "pending" and (base / "proposal-waited").exists():
                        if not (base / "status-checked").exists():
                            # Simulate a verified read finishing after the proposal queued.
                            (base / "status-checked").touch()
                            d_effects_410.release_read(base, pilot_guard.reference("private-call"))
                    if (base / "halt").exists():
                        (base / "done").touch(exist_ok=True)
                    time.sleep(0.01)
                if proc.poll() is None:
                    raise TimeoutError("hook timeout")
                assert proc.returncode == 0 and not proc.stderr.read()
                output = proc.stdout.read()
            finally:
                if proc.poll() is None:
                    proc.kill()
        effects = {p.relative_to(base).as_posix(): p.read_bytes() for p in base.rglob("*") if p.is_file()
                   and p.suffix not in (".py", ".json") and p.name not in {"shadow-deadline", "effect-deadline", "done"}}
        reasons = [json.loads(x.read_text())["reason"] for x in base.glob("deny-*.json")]
        if reasons:
            assert json.loads(output)["hookSpecificOutput"]["permissionDecision"] == "deny"
        return (output, effects, reasons), before if current else shadow_410.collect(base)


def run():
    report = []
    for label, event, state, expected in cases():
        plain, _ = replay(event, state, False)
        measured, rows = replay(event, state, True)
        assert plain == measured, label
        assert "private-" not in json.dumps(rows)
        row, = shadow_410.compare(rows)
        assert row["current"] == ("stop" if "halt" in plain[1] else "pass"), label
        assert (row["current"], row["shadow"]) == expected, (label, row)
        report.append({"case": label, **row})
    return report


if __name__ == "__main__":
    if not __debug__ or not sys.flags.isolated:
        raise SystemExit("Use python -I -B")
    results = run()
    for row in results:
        print(row["case"], row["current"], row["shadow"])
    print(len(results), "paired cases,", sum(x["different"] for x in results), "differences")
