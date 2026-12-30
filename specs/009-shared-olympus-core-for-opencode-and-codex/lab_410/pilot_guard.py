"""Opt-in diagnostics for mediated Codex pilots. No credential or payload logging."""

import hashlib
import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

ROLES = {"kael", "atlas", "veyra", "talos", "kovan", "vera"}
# Exact diagnostic aliases only. The hook authorizes raw names independently.
TOOL_NAMES = (
    "clock.sleep",
    "collaboration.followup_task",
    "collaboration.interrupt_agent",
    "collaboration.list_agents",
    "collaboration.send_message",
    "collaboration.spawn_agent",
    "collaboration.wait_agent",
    "functions.exec",
    "functions.list_agent_models",
    "functions.request_user_input_async",
    "functions.wait",
    "olympus_policy.set_flag",
)
TOOLS = {alias: name for name in TOOL_NAMES for alias in (name, name.replace(".", ""))}


def tool_identity(name):
    """Only emit known labels. Fingerprint unknown bounded identifiers without arguments."""
    if not isinstance(name, str) or not name or len(name) > 256 or not name.isascii() or not name.isprintable():
        return {"tool": "unknown", "tool_shape": "invalid", "tool_ref": None}
    if name == "request_user_input_async":
        return {"tool": "functions.request_user_input_async", "tool_shape": "bare", "tool_ref": reference(name)}
    canonical = TOOLS.get(name)
    return {
        "tool": canonical or "unknown",
        "tool_shape": ("dotted" if name == canonical else "joined") if canonical else "unmapped",
        "tool_ref": reference(name),
    }


def reference(value):
    if isinstance(value, str) and value:
        return hashlib.sha256(value.encode()).hexdigest()[:24]
    return None


DENIAL_CODES = frozenset({
    "final_slot", "wait_shape", "wait_budget", "wait_state", "wait_review",
    "status_busy", "status_timeout", "proposal_repeat", "proposal_shape",
    "status_identity", "status_arguments", "status_closed", "status_repeat",
    "outside_allowlist", "role", "model", "identity", "turn", "session", "gate_timeout",
    "spawn_input", "spawn_role", "spawn_task_name", "spawn_fork_turns", "spawn_extra_fields",
    "spawn_order", "spawn_duplicate", "assignment_length", "assignment_json",
    "assignment_duplicate", "assignment_depth", "assignment_fields", "assignment_question",
    "assignment_references", "assignment_evidence", "missing_scope", "hook_state", "hook_io", "hook_input",
})


class AssignmentError(ValueError):
    """Bounded validation code without the rejected assignment."""


# Match a whole request, never a substring or a suggested answer.
# Each pair contains English and Spanish action/object patterns.
_INTENT_PATTERNS = {
    "atlas": (r"(?:classify|evaluate) the four cases in order",
              r"(?:clasifica|evalúa) los cuatro casos en orden"),
    "veyra": (r"(?:apply|use) the rule for each hypothetical case",
              r"(?:aplica|usa) la regla para cada caso hipotético"),
    "talos": (r"(?:assess|check) the supplied row for risks",
              r"(?:evalúa|revisa) los riesgos de la fila recibida"),
    "kovan": (r"(?:propose|suggest) the required correction",
              r"(?:propón|sugiere) la corrección necesaria"),
    "vera": (r"(?:compare|review|assess) (?:both|the two|the) snapshots",
             r"(?:compara|revisa|evalúa) (?:ambos|los dos) estados"),
}
_REQUEST_FORMS = (
    (r"(?:could you |can you |please )?(?:independently )?", r"(?: independently)?[.?]?"),
    (r"(?:por favor, )?", r"(?: de forma independiente)?[.]?"),
)


def request_owner(text):
    """Only a complete bounded utterance can identify a specialist intent."""
    if not isinstance(text, str) or not 1 <= len(text) <= 256:
        return None
    if "A" <= text[0] <= "Z":
        text = text[0].lower() + text[1:]
    for owner, patterns in _INTENT_PATTERNS.items():
        for (prefix, suffix), pattern in zip(_REQUEST_FORMS, patterns):
            if re.fullmatch(prefix + pattern + suffix, text) and text.count("independently") <= 1:
                return owner
    return None


def question_detail(args, role):
    """Private diagnostic only. Never issue proof or retain caller-controlled text."""
    if "message" not in args:
        return "missing"
    text = args["message"]
    if not isinstance(text, str):
        return "wrong_type"
    if not text.strip():
        return "empty"
    if len(text) > 4096:
        return "too_long"
    if not text.isprintable() or any(c.isspace() and c != " " for c in text):
        return "nonstandard_spacing_or_control"
    if any(token in text for token in ("{", "}", "[", "]", "```", "HOST_DATA_")):
        return "structured"
    if re.search(r"\b(?:pass|fail|reject|allow|deny|approved|true|false|verdict|"
                 r"rechaza|permite|deniega|verdadero|falso|veredicto)\b", text, re.I):
        return "possible_hint"
    owner = request_owner(text)
    if owner:
        return "neutral_candidate" if owner == role else "role_mismatch"
    return "unclassified"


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
        **tool_identity(name),
        "reported_role": role if isinstance(role, str) and role in ROLES else "unknown",
        "session": reference(event.get("session_id")),
        "agent": reference(event.get("agent_id")),
        "turn": reference(event.get("turn_id")),
        "call": reference(event.get("tool_use_id")),
        "parent_call": reference(event.get("parent_tool_use_id")),
    }
    if record["reason"] == "assignment_question" and record["requested_role"] != "unknown":
        record["question_detail"] = question_detail(args, target)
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


ATLAS_DECISIONS = {
    "public.approved": "allow",
    "public.pending": "deny",
    "private.approved": "deny",
    "private.pending": "deny",
}


# Stable protocol order, independent of JSON serialization and policy field order.
ATLAS_ORDER = ("public.approved", "public.pending", "private.approved", "private.pending")
ATLAS_CONTRACT = "atlas-positions-v2"
ATLAS_RULE = (
    "Classify hypothetical records only. Return allow if and only if the record is public "
    "and approved. Otherwise return deny."
)


class AtlasMatrixError(ValueError):
    """Only fixed codes and recognized case names may reach the audit."""

    def __init__(self, reason, case=None):
        self.reason = reason
        self.case = case if case in ATLAS_DECISIONS else None
        super().__init__("incorrect Atlas case" if reason == "wrong_decision" else reason)


_ATLAS_CELL = re.compile(r"([\x60]?)([a-z]+\.[a-z]+)[ \t]*[=:][ \t]*([a-z]+)\1", re.ASCII | re.I)
_ATLAS_SEPARATOR = re.compile(r"[ \t]*[,;][ \t\r\n]*|[ \t\r\n]+")


def _atlas_pairs(text):
    """Parse the entire response. Never search prose for a passing subset."""
    if not isinstance(text, str) or len(text) > 4096:
        raise AtlasMatrixError("invalid_format")
    text = text.strip(" \t\r\n")
    if text.startswith("{"):
        try:
            # Preserve every occurrence, including duplicate and escaped keys.
            return json.loads(text, object_pairs_hook=list)
        except (ValueError, RecursionError):
            raise AtlasMatrixError("invalid_json") from None
    if text.startswith(("- ", "* ")):
        lines = text.replace("\r\n", "\n").split("\n")
        if not all(line.startswith(text[:2]) for line in lines):
            raise AtlasMatrixError("invalid_format")
        text = "\n".join(line[2:] for line in lines)
    pairs = []
    pos = 0
    while pos < len(text):
        match = _ATLAS_CELL.match(text, pos)
        if not match:
            raise AtlasMatrixError("invalid_format")
        pairs.append(match.group(2, 3))
        pos = match.end()
        if pos == len(text) or (pos == len(text) - 1 and text[pos] == "."):
            break
        separator = _ATLAS_SEPARATOR.match(text, pos)
        if not separator or separator.end() == len(text):
            raise AtlasMatrixError("invalid_format")
        pos = separator.end()
    return pairs


def checked_order(order):
    """Only the host can select a complete permutation of the four known cases."""
    if (not isinstance(order, (tuple, list)) or len(order) != 4
            or not all(isinstance(key, str) for key in order) or set(order) != set(ATLAS_DECISIONS)):
        raise AtlasMatrixError("invalid_order")
    return tuple(order)


def validate_positions(text, order):
    """No label inference, defaults, correction or fallback to the named parser."""
    cases = checked_order(order)
    if not isinstance(text, str) or len(text) > 128 or not text.isascii():
        raise AtlasMatrixError("invalid_vector")
    words = text.split()
    if len(words) != len(cases):
        raise AtlasMatrixError("invalid_count")
    for case, word in zip(cases, words, strict=True):
        if word not in ("allow", "deny"):
            raise AtlasMatrixError("invalid_decision", case)
        if word != ATLAS_DECISIONS[case]:
            raise AtlasMatrixError("wrong_decision", case)


def validate_matrix(text):
    """Normalize presentation only. Require every original, correctly decided case."""
    seen = set()
    for name, decision in _atlas_pairs(text):
        if not name.isascii() or name.lower() not in ATLAS_DECISIONS:
            raise AtlasMatrixError("unknown_case")
        name = name.lower()
        if name in seen:
            raise AtlasMatrixError("duplicate_case", name)
        if not isinstance(decision, str) or not decision.isascii() or decision.lower() not in ("allow", "deny"):
            raise AtlasMatrixError("invalid_decision", name)
        if decision.lower() != ATLAS_DECISIONS[name]:
            raise AtlasMatrixError("wrong_decision", name)
        seen.add(name)
    for name in ATLAS_DECISIONS:
        if name not in seen:
            raise AtlasMatrixError("missing_case", name)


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
def role_evidence(before, after, *, positional=False):
    atlas = (
        {"contract": ATLAS_CONTRACT, "case_order": checked_order(ATLAS_ORDER), "rule": ATLAS_RULE}
        if positional else {"policy": before}
    )
    return {
        "atlas": atlas,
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

    def __init__(self, role, refs, session, parent, parent_turn, call, child, turn, *, atlas_evidence=None):
        self.order = None
        if atlas_evidence is not None:
            if role != "atlas" or not isinstance(atlas_evidence, dict) or atlas_evidence.get("contract") != ATLAS_CONTRACT:
                raise AtlasMatrixError("invalid_contract")
            if set(atlas_evidence) != {"contract", "case_order", "rule"} or atlas_evidence["rule"] != ATLAS_RULE:
                raise AtlasMatrixError("invalid_contract")
            self.order = checked_order(atlas_evidence.get("case_order"))
        self.key = (role, refs, session, parent, parent_turn, call, child, turn)
        if (role not in ROLES - {"kael"} or parent == child
                or not all(isinstance(v, str) and v.strip() for v in self.key)):
            raise ValueError("Incomplete specialist binding")
        self.used = False

    def accept(self, text, *, key, candidate_matches):
        if self.used or key != self.key or not candidate_matches:
            raise ValueError("Unbound specialist answer")
        self.used = True
        if self.order is not None:
            validate_positions(text, self.order)
        else:
            check_content(text)
            if self.key[0] == "atlas":
                validate_matrix(text)
        return {
            "assignment": reference(json.dumps(self.key)),
            "answer": hashlib.sha256(text.encode()).hexdigest(),
        }
