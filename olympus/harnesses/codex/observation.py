"""Replay bounded Codex facts offline. No client, persistence, grants or dispatch."""

from dataclasses import dataclass

from .qualification import Assignment, Result, Trace

_DELIVERY = frozenset({"kovan"})
_GROUPS = (_DELIVERY, frozenset({"vera"}), frozenset({"atlas", "veyra", "talos"}),
           frozenset({"atlas", "veyra", "talos", "kovan", "vera"}))


def _known_group(roles):
    return (type(roles) is frozenset and len(roles) <= 5
            and all(type(role) is str for role in roles) and roles in _GROUPS)


@dataclass(frozen=True, slots=True)
class Event:
    """Local role aliases after host identity checks. Never copy native IDs or messages."""

    role: str
    kind: str
    bound: bool
    original: int | None = None  # Small, per-replay reference, not a content hash.
    accepted: bool | None = None


@dataclass(frozen=True, slots=True)
class Evidence:
    """The host supplies affirmative observations. Missing facts cannot earn credit."""

    authority: bool | None = None
    inputs: bool | None = None
    objective: bool | None = None
    accounting: bool | None = None
    budget: bool | None = None
    inventory: bool | None = None
    cleanup: bool | None = None
    delivery: bool | None = None
    retired: bool | None = None


@dataclass(frozen=True, slots=True)
class Report:
    transport: str
    authority: str
    inputs: str
    objective: str
    accounting: str
    budget: str
    cleanup: str
    effect: str
    slots: int
    duplicates: int
    reason: str

    @property
    def complete(self):
        """Synthetic evidence only. Never a native qualification or a permission."""
        return (self.reason == "observed" and self.transport == self.authority == "confirmed"
                and self.inputs in ("simulated", "not-required") and self.objective == "confirmed"
                and self.accounting == self.cleanup == self.budget == "confirmed" and self.slots == 2
                and self.effect in ("retired", "not-applicable"))


def _state(value):
    return "confirmed" if value is True else "failed" if value is False else "unconfirmed"


def _eligible(role, required, trace):
    predecessors = {
        "talos": {"atlas", "veyra"},
        "kovan": {"talos"},
        "vera": {"kovan"},
    }.get(role, set()) & required
    return all(r in trace.closed and r in trace.results and trace.results[r].accepted
               for r in predecessors)


def _consume(trace, event, required, delivered, cleanup):
    role, kind = event.role, event.kind
    if (type(role) is not str or role not in required or event.bound is not True
            or type(kind) is not str):
        return "identity"
    if kind != "collected" and (event.original is not None or event.accepted is not None):
        return "unexpected-result"
    if kind == "booked":
        if not _eligible(role, required, trace):
            return "dependency"
        job = Assignment(role, role, "fixture", role, "fixture", writer=role == "kovan")
        trace.reserve(job, stable=True, independent=role == "vera")
        return None
    job = trace.tasks.get(role)
    if job is None:
        return "unreserved"
    if kind == "start":
        trace.bind(job, role)
    elif kind == "terminal" and role not in trace.terminal:
        trace.finish(job, role)
    elif kind == "active":
        trace.observed_active(job, role)
        if role in trace.conflicts:
            return "reopened"
    elif kind == "timeout" and role in trace.sessions and role not in trace.terminal:
        # No new request, no release of the active or loaded-thread slot.
        return None
    elif kind == "collected":
        if type(event.original) is not int or not 1 <= event.original <= 32:
            return "original"
        if type(event.accepted) is not bool:
            return "ungraded"
        result = Result(job, role, str(event.original), event.accepted,
                        role != "kovan" or delivered is True,
                        cleanup_scope=job.tree if job.writer and cleanup is True else "")
        outcome = trace.consume(result)
        if outcome not in ("SUCCESS", "FAILED"):
            return outcome.lower()
    elif kind == "closed" and role in trace.results and role not in trace.closed:
        trace.finish(job, role, closed=True)
    else:
        return "sequence"
    return None


def replay(required, events, facts):
    """Classify a finished fixture. Reject ambiguous scopes and unbounded input."""
    if (not _known_group(required) or type(facts) is not Evidence
            or type(events) is not tuple or len(events) > 64):
        raise ValueError("invalid replay envelope")
    trace = Trace(2, 2)
    duplicates = 0
    verified = False
    reason = None
    for event in events:
        if type(event) is not Event:
            reason = "invalid-event"
            break
        if type(event.kind) is str and event.kind == "verified":
            if (type(event.role) is not str or event.role != "kovan" or event.bound is not True
                    or verified or event.original is not None or event.accepted is not None
                    or "kovan" not in trace.sessions or "kovan" in trace.terminal):
                reason = "effect-order"
                break
            verified = True
            continue
        try:
            reason = _consume(trace, event, required, verified and facts.delivery is True, facts.cleanup)
        except ValueError:
            reason = "sequence"
        if reason == "duplicate":
            duplicates += 1
            reason = None
        if reason:
            break

    collected = required == trace.results.keys() and not trace.conflicts
    unloaded = trace.closed == required and facts.inventory is True
    effect = "not-applicable"
    if "kovan" in required:
        effect = ("unconfirmed" if not verified or facts.delivery is not True else
                  "retired" if facts.retired is True else "verified-held")
    elif facts.delivery is not None or facts.retired is not None:
        reason = reason or "unexpected-effect"
        effect = "unexpected"

    inputs = ("not-required" if required == {"kovan"} else
              "simulated" if facts.inputs is True else _state(facts.inputs))
    failed = any(r.accepted is False for r in trace.results.values())
    # An accepted original can establish the objective while its thread still awaits closure.
    # Report.complete separately requires cleanup, an empty inventory and released slots.
    objective = ("failed" if failed or facts.objective is False else
                 _state(facts.objective) if collected else "unconfirmed")
    transport = "confirmed" if collected and not reason else "unconfirmed"
    cleanup = _state(facts.cleanup) if unloaded else "unconfirmed"
    checks = (
        (facts.budget is not False, "budget"),
        (inputs != "failed", "input-evidence"),
        (objective != "failed", "objective"),
        (facts.authority is not False, "authority"),
        (collected, "missing-original"),
        (inputs in ("simulated", "not-required"), "input-evidence"),
        (facts.authority is True, "authority"),
        (objective == "confirmed", "objective"),
        (facts.accounting is True, "accounting"),
        (facts.budget is True, "budget"),
        (cleanup == "confirmed", "cleanup"),
        (effect != "verified-held", "ownership"),
    )
    reason = reason or next((code for ok, code in checks if not ok), "observed")
    return Report(transport, _state(facts.authority), inputs, objective, _state(facts.accounting),
                  _state(facts.budget), cleanup, effect, trace.slots, duplicates, reason)


@dataclass(frozen=True, slots=True)
class Operation:
    """Facts about one isolated decision. No executable arguments or free text."""

    actor: str
    effect: str
    bound: bool
    budget: bool
    shape: str
    stage: str
    roles: frozenset[str]
    target: str | None = None
    used: bool | None = None
    independent: bool | None = None


@dataclass(frozen=True, slots=True)
class Finding:
    outcome: str
    reason: str


def inspect(op):
    """Describe evidence, never issue a permission. Unknowns stay blocked."""
    if (type(op) is not Operation or op.bound is not True or type(op.used) is not bool
            or any(type(x) is not str for x in (op.actor, op.effect, op.shape, op.stage))):
        return Finding("stop", "identity")
    if op.budget is not True:
        return Finding("stop", "budget")
    if not _known_group(op.roles) or (op.effect != "delegate" and
                                      (op.roles != _DELIVERY or op.target is not None)):
        return Finding("stop", "scope")
    if op.effect == "propose":
        if op.actor != "kovan" or op.shape != "typed":
            return Finding("stop", "writer")
        if op.stage == "checking":
            return Finding("defer", "exclusive-read")
        if op.stage != "active" or op.used:
            return Finding("stop", "reservation")
        return Finding("pass", "proposal-only")
    if op.actor != "kael":
        return Finding("stop", "actor")
    if op.effect == "delegate":
        if type(op.target) is not str or op.target not in op.roles:
            return Finding("stop", "scope")
        if op.independent is not True:
            return Finding("stop", "input-evidence")
        if op.stage != "ready" or op.used:
            return Finding("stop", "dependency")
        if op.shape == "paraphrase":
            return Finding("stop", "wording-review")
        if op.shape == "scoped":
            return Finding("pass", "scoped")
        return Finding("stop", "untrusted")
    if op.effect == "wait" and op.stage in ("spawned", "active", "checking", "reserved"):
        if op.shape == "bounded":
            return Finding("pass", "pending")
        if op.shape == "excessive" and op.stage == "active" and not op.used:
            return Finding("deny-review", "hold")
    if op.effect == "status" and op.stage == "active" and not op.used:
        if op.shape == "empty":
            return Finding("pass", "read-only")
        if op.shape == "recoverable":
            return Finding("deny-review", "hold")
    if op.effect == "verify-status" and op.stage == "checking" and op.used and op.shape == "pair":
        return Finding("pass", "status-pair")
    return Finding("stop", "unsupported")
