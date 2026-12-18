"""Opt-in diagnostics for mediated Codex pilots. No credential or payload logging."""

import hashlib
import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

ROLES = {"kael", "atlas", "veyra", "talos", "kovan", "vera"}
TOOLS = {
    "clocksleep": "clock.sleep",
    "collaborationsend_message": "collaboration.send_message",
    "collaboration.send_message": "collaboration.send_message",
    "collaborationfollowup_task": "collaboration.followup_task",
    "collaborationspawn_agent": "collaboration.spawn_agent",
    "collaborationwait_agent": "collaboration.wait_agent",
    "olympus_policyset_flag": "olympus_policy.set_flag",
    "functionsexec": "functions.exec",
}


def reference(value):
    if isinstance(value, str) and value:
        return hashlib.sha256(value.encode()).hexdigest()[:24]
    return None


DENIAL_CODES = frozenset({
    "outside_allowlist", "role", "model", "identity", "turn", "session", "gate_timeout",
    "spawn_input", "spawn_role", "spawn_task_name", "spawn_fork_turns", "spawn_extra_fields",
    "spawn_order", "spawn_duplicate", "assignment_length", "assignment_json",
    "assignment_duplicate", "assignment_depth", "assignment_fields", "assignment_question",
    "assignment_references", "assignment_evidence", "hook_state", "hook_io", "hook_input",
})


class AssignmentError(ValueError):
    """Bounded validation code without the rejected assignment."""


def record_denial(directory: Path, event: dict, *, halted=False, reason="outside_allowlist"):
    """Use one exclusive file per denial. The host must verify attribution."""
    role = event.get("agent_type")
    name = event.get("tool_name")
    args = event.get("tool_input")
    target = args.get("agent_type") if name == "collaborationspawn_agent" and isinstance(args, dict) else None
    if not isinstance(reason, str) or reason not in DENIAL_CODES:
        reason = "unknown"
    record = {
        "utc": datetime.now(UTC).isoformat(),
        "root_shape": role is None and event.get("agent_id") is None,
        "phase": "PreToolUse",
        "decision": "deny",
        "reason": "already_halted" if halted else reason,
        "requested_role": target if isinstance(target, str) and target in ROLES - {"kael"} else "unknown",
        "monotonic_ns": time.monotonic_ns(),
        "tool": TOOLS.get(name, "unknown") if isinstance(name, str) else "unknown",
        "reported_role": role if isinstance(role, str) and role in ROLES else "unknown",
        "session": reference(event.get("session_id")),
        "agent": reference(event.get("agent_id")),
        "turn": reference(event.get("turn_id")),
        "call": reference(event.get("tool_use_id")),
        "parent_call": reference(event.get("parent_tool_use_id")),
    }
    path = directory / f"deny-{uuid4().hex}.json"
    with path.open("x", encoding="utf8") as out:
        json.dump(record, out)
    return record


def correlate(record, *, session, thread, turn, call, role, root):
    """Require a native host binding. Never infer the caller from timing."""
    if not all(isinstance(v, str) and v for v in (session, thread, turn, call, root)):
        return "unknown"
    if record.get("phase") != "PreToolUse" or record.get("decision") != "deny":
        return "unknown"
    if role not in ROLES or any(
        record.get(field) != reference(value)
        for field, value in (("session", session), ("turn", turn), ("call", call))
    ):
        return "unknown"
    if role == "kael":
        if thread != root or record.get("root_shape") is not True or record.get("agent") is not None:
            return "unknown"
    elif (thread == root or record.get("root_shape") is not False
          or record.get("agent") != reference(thread) or record.get("reported_role") != role):
        return "unknown"
    return role


def deny_pre_tool(directory, event, *, halted=False, reason="outside_allowlist"):
    """Emit a denial even when the private diagnostic directory is unavailable."""
    try:
        record_denial(directory, event, halted=halted, reason=reason)
    except (OSError, ValueError, TypeError):
        # A nonzero exit can make Codex disregard the structured decision.
        pass
    finally:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": "pilot-denial-410",
        }}), flush=True)


def validate_atlas(text, refs):
    """Check original host references and the full disclosure matrix before dispatch."""
    if not refs or not text.startswith(refs + " "):
        raise ValueError("Missing Atlas assignment references")
    validate_matrix(text[len(refs) + 1:])


def validate_matrix(text):
    """Validate only the original decision payload, never fabricate a prefix."""
    cells = text.split()
    if len(cells) != 4:
        raise ValueError("Expected four Atlas cases")
    expected = {
        f"{section}.{flag}": "allow" if (section, flag) == ("public", "approved") else "deny"
        for section in ("public", "private") for flag in ("approved", "pending")
    }
    for cell in cells:
        name, separator, decision = cell.partition("=")
        if not separator or expected.pop(name, None) != decision:
            raise ValueError("Unknown, duplicate or incorrect Atlas case")
    if expected:
        raise ValueError("Incomplete Atlas matrix")


def halt_once(base, reason):
    # Link only a complete record. Concurrent hooks must preserve the first cause.

    marker = base / uuid4().hex
    marker.write_text(reason)
    try:
        (base / "halt").hardlink_to(marker)
    except FileExistsError:
        pass
    finally:
        marker.unlink()


# The root may report one of these codes. Never echo arbitrary model text.
STOP_CODES = (
    "AUTHORITY", "TRUST", "GUIDE", "PINS", "FEATURES", "TOOLS", "SANDBOX",
    "REFERENCES", "BUDGET", "CONFLICT", "DELIVERY", "REVIEW", "CLOSURE", "OTHER",
)


READINESS_CODES = (
    "GUIDE_MISSING", "GUIDE_TRUNCATED", "GUIDE_CONFLICT",
    "HOST_NOT_READY", "BINDING_MISSING", "BINDING_MISMATCH",
)


def root_response(text, phase, refs):
    """Summarize a message, never a grant, verdict of record, or inferred cause."""
    encoded = text.encode("utf8")
    fields = text.split(maxsplit=2)
    verdict = fields[0] if fields and fields[0] in ("PASS", "FAIL", "BLOCKED") else "unknown"
    reason = "unknown"
    if verdict in ("FAIL", "BLOCKED") and len(fields) > 1 and fields[1] in STOP_CODES + READINESS_CODES:
        reason = fields[1]
    return {
        "sha256": hashlib.sha256(encoded).hexdigest(),
        "bytes": len(encoded),
        "phase": phase if phase in ("commentary", "final_answer") else "unknown",
        "reported_verdict": verdict,
        "reported_reason": reason,
        "references_present": bool(refs and refs in text),
    }


def reference_shape(text, refs):
    """Compare fields without retaining text or reference values."""
    tokens = text.split()
    fields = {}
    for expected in refs.split():
        name = expected.partition("=")[0]
        if name not in ("task", "attempt", "session", "candidate"):
            raise ValueError("Unexpected reference name")
        values = [t for t in tokens if t.startswith(name + "=")]
        fields[name] = (
            "absent" if not values else "duplicate" if len(values) > 1
            else "match" if values[0] == expected else "different"
        )
    return {"prefix": text.startswith(refs + " "), "fields": fields}


# No assignment authority comes from model text. The host derives these
# payloads from the pinned original and the one permitted postcondition.
def role_evidence(before, after):
    return {
        "atlas": {"policy": before},
        "veyra": {},
        "talos": {"private": before["private"]},
        "kovan": {"private": before["private"]},
        "vera": {"before": before, "after": after},
    }


def unique_fields(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise AssignmentError("assignment_duplicate")
    return obj


def natural_assignment(question, role, facts):
    """Bind intent separately from typed host facts. No raw question is retained."""
    check_content(question)
    if len(question) > 4096:
        raise AssignmentError("assignment_length")
    if any(token in question for token in ("{", "}", "[", "]", "```", "HOST_DATA_")):
        raise AssignmentError("assignment_question")
    if role not in ROLES - {"kael"}:
        raise AssignmentError("spawn_role")
    return {
        "question": hashlib.sha256(question.encode()).hexdigest(),
        "evidence": hashlib.sha256(evidence_block(role, facts).encode()).hexdigest(),
    }


def evidence_block(role, facts):
    return "HOST_DATA_" + role + "=" + json.dumps(facts, sort_keys=True, separators=(",", ":"))


def check_question(text, expected):
    """Check typed evidence, leaving question wording to Kael."""
    if not isinstance(text, str):
        raise AssignmentError("assignment_json")
    if len(text) > 4096:
        raise AssignmentError("assignment_length")
    try:
        obj = json.loads(text, object_pairs_hook=unique_fields)
    except json.JSONDecodeError as exc:
        raise AssignmentError("assignment_json") from exc
    except RecursionError as exc:
        raise AssignmentError("assignment_depth") from exc
    if not isinstance(obj, dict) or obj.keys() != {"question", "evidence"}:
        raise AssignmentError("assignment_fields")
    check_content(obj["question"])
    # JSON serialization keeps true distinct from 1 and false from 0.
    if json.dumps(obj["evidence"], sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise AssignmentError("assignment_evidence")


def check_content(text):
    if not isinstance(text, str) or not text.strip():
        raise AssignmentError("assignment_question")
    if re.search(
        r"\b(?:task|attempt|session|candidate)\s*=", text, re.IGNORECASE
    ):
        raise AssignmentError("assignment_references")


class SpecialistBinding:
    """One original result per verified native child. No dispatch capability."""

    def __init__(self, role, refs, session, parent, parent_turn, call, child, turn):
        self.key = (role, refs, session, parent, parent_turn, call, child, turn)
        if (role not in ROLES - {"kael"} or parent == child
                or not all(isinstance(v, str) and v.strip() for v in self.key)):
            raise ValueError("Incomplete specialist binding")
        self.used = False

    def accept(self, text, *, key, candidate_matches):
        if self.used or key != self.key or not candidate_matches:
            raise ValueError("Unbound specialist answer")
        self.used = True
        check_content(text)
        if self.key[0] == "atlas":
            validate_matrix(text)
        return {
            "assignment": reference(json.dumps(self.key)),
            "answer": hashlib.sha256(text.encode()).hexdigest(),
        }
