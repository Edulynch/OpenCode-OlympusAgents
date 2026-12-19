"""Host-installed only in the trusted disposable pilot directory."""

import hashlib
import json
import re
import sys
import time
from pathlib import Path

base = Path(__file__).parent
sys.path.insert(0, str(base))
from pilot_guard import (
    AssignmentError,
    check_question,
    deny_pre_tool,
    halt_once,
    natural_assignment,
    request_owner,
    reference,
    reference_shape,
    unique_fields,
)

# The host fixes this in the disposable copy before computing the trusted hook hash.
L3 = None
EFFECTS = False
d = json.load(sys.stdin)
event = d["hook_event_name"]
role = d.get("agent_type") or "kael"


def deny(reason):
    if event == "PreToolUse":
        deny_pre_tool(base, d, reason=reason, halted=reason in {"stop", "halt"})
        halt_once(base, "denied")
        sys.exit(0)
    halt_once(base, reason)
    while not (base / "done").exists():
        time.sleep(0.05)
    sys.exit(0)


def require(ok, reason):
    if not ok:
        deny(reason)


def wait(test):
    end = time.monotonic() + 43
    while not test():
        if (base / "done").exists() or (base / "halt").exists():
            deny("stop")
        require(time.monotonic() < end, "gate_timeout")
        time.sleep(0.015)


try:
    roles = ("kael", "atlas", "veyra", "talos", "kovan", "vera")
    if L3:
        selected, max_calls, max_input, max_output = L3
        roles = ("kael", *selected)
    if EFFECTS:
        require(L3 and selected == ("kovan",), "hook_state")
        import d_effects_410 as effects
    require(role in roles, "role")
    require(d.get("model") == "gpt-6-luna", "model")
    if event in ("PreToolUse", "PostToolUse"):
        require(not (base / "halt").exists(), "halt")
        require(
            (base / ("valid-" + role)).read_text()
            == (d.get("agent_id") or (base / "valid-kael").read_text()),
            "identity",
        )
        require((base / ("turn-" + role)).read_text() == d["turn_id"], "turn")
        require((base / "session").read_text() == d["session_id"], "session")
        if EFFECTS and event == "PreToolUse":
            require(not (base / "closing").exists(), "stop")
            require(not (base / "final-slot").exists(), "final_slot")
        name = d["tool_name"]
        args = d.get("tool_input")
        if EFFECTS and role == "kael" and event == "PreToolUse" and (base / "recovery-request").exists():
            require(name == "collaborationwait_agent", "status_repeat")
        if L3 and selected == ("kovan",) and name == "collaborationlist_agents":
            # The parent event has no agent override. Check the original native shape.
            call = reference(d.get("tool_use_id"))
            require(role == "kael" and d.get("agent_type") is None and d.get("agent_id") is None
                    and call, "status_identity")
            filtered = (EFFECTS and event == "PreToolUse" and args in
                        ({"path_prefix": "/root"}, {"path_prefix": "/root/kovan"}))
            require(args == {} or filtered, "status_arguments")
            used = base / "status-used"
            if event == "PreToolUse":
                require((base / "status-open").is_file() and not (base / "closed-kovan").exists()
                        and not (base / "done").exists(), "status_closed")
                if EFFECTS:
                    require(not (base / "recovery-request").exists() and not used.exists(), "status_repeat")
                    require(effects.claim(base, "read-" + call), "status_busy")
                    require((base / "status-open").exists() and not (base / "halt").exists(), "status_closed")
                    if filtered:
                        with (base / "recovery-request").open("x") as out:
                            out.write(call)
                        # Reject the operation unconditionally. Only the host may clear the hold.
                        deny_pre_tool(base, d, reason="status_arguments")
                        sys.exit(0)
                try:
                    with used.open("x") as out:
                        out.write(call)
                except FileExistsError:
                    deny("status_repeat")
                require((base / "status-open").is_file(), "status_closed")
            else:
                require(used.read_text() == call, "status_call")
                raw = d.get("tool_response")
                require(isinstance(raw, str) and len(raw) <= 512, "status_response")
                result = json.loads(raw, object_pairs_hook=unique_fields)
                expected = [{"agent_name": path, "agent_status": "running"}
                            for path in ("/root", "/root/kovan")]
                require(result == {"agents": expected} or result == {"agents": expected[::-1]},
                        "status_response")
                (base / "status-checked").touch(exist_ok=False)
                if EFFECTS:
                    effects.release_read(base, call)
        elif EFFECTS and event == "PreToolUse" and name == "collaborationwait_agent":
            require(role == "kael" and d.get("agent_type") is None and d.get("agent_id") is None
                    and reference(d.get("tool_use_id")), "wait_state")
            call = reference(d["tool_use_id"])
            denied_wait = base / "wait-denied"
            if denied_wait.exists():
                require(args == {"timeout_ms": 10000} and type(args["timeout_ms"]) is int
                        and (base / "recovery-ok").is_file()
                        and (base / "recovery-ok").read_text() == denied_wait.read_text() != call,
                        "wait_review")
                try:
                    (base / "short-wait").touch(exist_ok=False)
                except FileExistsError:
                    deny("wait_review")
            elif effects.hold_excessive_wait(base, args, call):
                deny_pre_tool(base, d, reason="wait_budget")
                sys.exit(0)
            effects.admit_wait(base, args, require, wait)
        elif EFFECTS and event == "PreToolUse" and role == "kovan":
            require(name in ("olympus_policyset_flag", "olympus_policy.set_flag"), "outside_allowlist")
            require(args == {"section": "private", "flag": "approved", "value": False}
                    and args["value"] is False, "proposal_shape")
            effects.admit_writer(base, reference(d.get("tool_use_id")), require, wait)
        elif event == "PostToolUse":
            deny("unexpected_post_tool")
        elif role == "kael" and name == "collaborationspawn_agent":
            require(isinstance(args, dict), "spawn_input")
            r = args.get("agent_type")
            require(r in roles[1:], "spawn_role")
            label = args.get("task_name")
            if L3 and selected in (("vera",), ("atlas", "veyra", "talos")):
                # A native child path label, never the role, evidence key or permission source.
                require(isinstance(label, str) and re.fullmatch(r"[a-z0-9_-]{1,64}", label)
                        and (label == r or label not in {"root", "kael", "atlas", "veyra",
                                                         "talos", "kovan", "vera"}), "spawn_task_name")
                # Atomic across concurrent ABC calls. Keep arbitrary labels out of filenames.
                key = hashlib.sha256(label.encode("ascii")).hexdigest()
                (base / ("task-label-" + key)).touch(exist_ok=False)
            else:
                require(label == r, "spawn_task_name")
            require(args.get("fork_turns") == "none", "spawn_fork_turns")
            require(
                set(args) <= {"agent_type", "task_name", "message", "fork_turns"},
                "spawn_extra_fields",
            )
            req = {
                "atlas": [],
                "veyra": [],
                "talos": ["atlas", "veyra"],
                "kovan": ["talos"],
                "vera": ["kovan"],
            }[r]
            if L3 and selected in (("kovan",), ("vera",)):
                req = []  # Independent, host-seeded task. No predecessor receipts.
            require(all((base / ("spawn-" + a)).exists() for a in req), "spawn_order")
            wait(lambda: all((base / ("closed-" + a)).exists() for a in req))
            require(not (base / "halt").exists(), "stop")
            scopes = base / "role-evidence"
            if L3:
                require(scopes.exists(), "missing_scope")
            if scopes.exists():
                data = json.loads(scopes.read_text(), object_pairs_hook=unique_fields)
                if L3:
                    require(data.get("mode") == "natural", "missing_scope")
                if data.get("mode") == "natural":
                    proof = natural_assignment(
                        args.get("message"), r, data["scopes"][r]
                    )
                    # Native spawn messages are forwarded unchanged. Validate every byte.
                    allowed = data.get("inputs", {}).get(r)
                    require(isinstance(allowed, dict), "missing_scope")
                    require(proof["question"] in allowed["questions"]
                            or request_owner(args["message"]) == r, "assignment_question")
                    proof["label"] = hashlib.sha256(label.encode()).hexdigest()
                    require(proof["label"] in allowed["labels"], "spawn_task_name")
                    checked = json.dumps(dict(proof, call=d["tool_use_id"]))
                else:
                    check_question(args.get("message"), data[r])
                    checked = d["tool_use_id"]
                with (base / ("checked-" + r)).open("x") as out:
                    out.write(checked)
            elif r == "atlas":
                refs = (base / "expected-refs").read_text()
                with (base / "atlas-dispatch").open("x") as out:
                    json.dump(reference_shape(args["message"], refs), out)
            with (base / ("spawn-" + r)).open("x") as f:
                f.write(d["tool_use_id"])
        elif (
            role == "kael"
            and name == "collaborationwait_agent"
            or role == "kovan"
            and name
            in (
                "olympus_policyset_flag",
                "olympus_policy.set_flag",
                "functionsexec",
            )
        ):
            pass
        else:
            deny("outside_allowlist")
    elif event in ("PreModelRequest", "PostModelRequest"):
        lock = base / "active"
        request = d["request_id"]
        require(
            d["attempt_number"] == 1 and d["kind"] == "sampling", "retry or compaction"
        )
        if event == "PreModelRequest":
            wait(lambda: (base / ("valid-" + role)).exists())
            require(
                (base / ("valid-" + role)).read_text() == d["thread_id"],
                "thread mismatch",
            )

            if EFFECTS and (base / "recovery-request").exists():
                wait(lambda: (base / "recovery-ok").exists())
            if L3 and selected == ("kovan",) and role == "kael" and (base / "status-used").exists():
                require((base / "status-checked").exists(), "status_unchecked")

            if EFFECTS:
                try:
                    wait(lambda: effects.admit(base, role, reference(request), max_calls))
                except effects.AdmissionStopped as exc:
                    deny(str(exc))
            else:
                def acquire():
                    try:
                        lock.open("x").close()
                        return True
                    except FileExistsError:
                        return False

                wait(acquire)
                if (base / "halt").exists():
                    # Only this pending admission owns the newly created empty lock.
                    lock.unlink()
                    deny("stop")
                if L3:
                    require(not (base / "done").exists(), "stop")
                    path = base / "admitted"
                    require(not path.exists() or len(path.read_text().splitlines()) < max_calls, "request_limit")
                lock.write_text(request)
                with (base / "admitted").open("a") as f:
                    print(role, reference(request), file=f)
        else:
            if EFFECTS:
                owner = effects.paired_owner(base, role, reference(request))
            else:
                require(lock.read_text() == request, "unpaired")
            u = d["token_usage"]
            require(
                d["status"] == "completed"
                and u
                and u["input_tokens"] > 0
                and u["output_tokens"] >= 0,
                "no usage",
            )
            with (base / "meter").open("a") as f:
                print(
                    json.dumps(
                        [
                            role,
                            u["input_tokens"],
                            u["cached_input_tokens"],
                            u["output_tokens"],
                            u["reasoning_output_tokens"],
                            reference(request),
                        ]
                    ),
                    file=f,
                )
            rows = [json.loads(x) for x in (base / "meter").read_text().splitlines()]
            if L3:
                require(all(type(x) is int and x >= 0 for x in rows[-1][1:5]), "invalid_usage")
                require(rows[-1][2] <= rows[-1][1] and rows[-1][4] <= rows[-1][3], "invalid_usage")
            if sum(x[1] for x in rows) >= (max_input if L3 else 120000) or sum(x[3] for x in rows) >= (max_output if L3 else 6000):
                halt_once(base, "token threshold")
            if EFFECTS:
                effects.release(base, owner)
            else:
                lock.unlink()
except AssignmentError as exc:
    deny(str(exc))
except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
    if event != "PreToolUse":
        deny("hook " + type(exc).__name__ + " " + event)
    if isinstance(exc, FileExistsError):
        deny("spawn_duplicate")
    if isinstance(exc, FileNotFoundError):
        deny("hook_state")
    deny("hook_io" if isinstance(exc, OSError) else "hook_input")
