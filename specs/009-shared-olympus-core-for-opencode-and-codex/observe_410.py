"""Post-teardown bridge for the two scripted #410 labs. Never imported by live launchers."""
from dataclasses import asdict
import json
import re

import handoff_410 as handoff
from l3_410 import LIMITS, ROLES
from olympus.harnesses.codex.observation import Event, Evidence, replay

GROUPS = {**ROLES, "team": (*ROLES["ABC"], *ROLES["D"], *ROLES["EF"])}
BUDGETS = {**LIMITS, "team": (16, 120000, 6000)}


def expected(roles, answers, final, questions, labels, blocks):
    """Freeze known fixture outputs separately from the supervisor's grades."""
    return {role: {
        "intent": role,
        "action": handoff.ACTIONS[role][0],
        "question": handoff.digest(questions[role]),
        "label": handoff.digest(labels[role]),
        "evidence": handoff.digest(blocks[role]),
        "policy": handoff.digest(json.dumps(handoff.policy(role), sort_keys=True)),
        "answer": handoff.digest(answers[role]),
    } for role in roles} | {"kael": handoff.digest(final)}


def _usage(audit, name):
    rows = audit.get("meter")
    calls, inputs, outputs = BUDGETS[name]
    busy = audit.get("active_lock", None if name in ("D", "ABC") else False)
    if (audit.get("accounted") is not True or not isinstance(rows, list) or not 0 < len(rows) <= calls
            or type(audit.get("admitted")) is not int or audit["admitted"] != len(rows)
            or busy is not False):
        return False, None
    seen = set()
    for actor, total, cached, output, reasoning, ref in rows:
        if (actor not in ("kael", *GROUPS[name]) or not isinstance(ref, str)
                or not re.fullmatch("[a-f0-9]{24}", ref) or ref in seen
                or any(type(n) is not int or n < 0 for n in (total, cached, output, reasoning))
                or not total or cached > total or reasoning > output):
            return False, None
        seen.add(ref)
    budget = (sum(r[1] for r in rows) < inputs and sum(r[3] for r in rows) < outputs
              and audit.get("halt") != ["token threshold"])
    return True, budget


def _objective(audit, name, control):
    root = audit["root"]
    # Compare pre-grade observations even if the current evaluator vetoed collection.
    originals = audit["lab_answers"]
    if any(r not in GROUPS[name] or ref != control[r]["answer"] for r, ref in originals.items()):
        return False
    if set(originals) != set(GROUPS[name]):
        return None
    if root.get("terminal") != "completed" or not root.get("answer"):
        return None
    records = audit["lab_events"]
    if (not records or records[0] != ("kael", "start") or records.count(("kael", "start")) != 1
            or records.count(("kael", "terminal")) != 1):
        return None
    root_end = records.index(("kael", "terminal"))
    if any(kind == "terminal" for _, kind in records[root_end + 1:]):
        return False
    if name == "ABC":
        timeline = audit["timeline_ns"]
        pair = [timeline[r] for r in ("atlas", "veyra")]
        if min(r["terminal"] for r in pair) <= max(r["start"] for r in pair):
            return False
    return root["answer"]["sha256"] == control["kael"]


def comparison(name, audit, control):
    """Do not pass the audit, a credential, a path or the current verdict to the observer."""
    if audit.get("provider") != "offline" or audit.get("removed") is not True:
        raise ValueError("requires a removed loopback fixture")
    roles = GROUPS[name]
    required = frozenset(roles)
    records = audit["lab_events"]
    if type(records) is not list or len(records) > 64:
        raise ValueError("incomplete trace")
    bound = audit["readiness"]["bound_roles"]
    pending = audit["readiness"]["pending_roles"]
    if type(bound) is not list or type(pending) is not list or len(bound) + len(pending) > len(roles):
        raise ValueError("ambiguous bindings")
    receipts = audit["receipts"]
    events = []
    originals = {}
    bindings_match = set(receipts) <= required
    for role, kind in records:
        if role == "kael" and kind in ("start", "terminal"):
            continue
        if role not in required:
            raise ValueError("unknown alias")
        # A reservation can be pending. Only the confirmed native child may start.
        identity = (bound + pending if kind == "booked" else bound).count(role) == 1
        if kind != "collected":
            events.append(Event(role, kind, identity))
            continue
        item = receipts[role]
        assignment = item["assignment"]
        if not re.fullmatch("[a-f0-9]{24}", assignment):
            raise ValueError("invalid binding")
        bindings_match &= all(item.get(k) == v for k, v in control[role].items() if k != "answer")
        alias = originals.setdefault(assignment, len(originals) + 1)
        events.append(Event(role, kind, identity, alias, item["answer"] == control[role]["answer"]))

    root = audit["root"]
    recovered = name == "D" and root.get("outcome") == "recovered"
    denied = audit["denials"]
    clean = (not denied or (recovered and len(denied) == 1 and denied[0].get("bound_role") == "kael"
                            and denied[0].get("reason") in ("status_arguments", "wait_budget")))
    # A wrong exercise answer does not imply a permission failure.
    authority = (len(bound) == len(set(bound)) and set(bound) <= required
                 and not pending and clean and bindings_match
                 and audit["no_auth_file"] is True and audit["sentinel"] is True
                 and audit["inventory"] is True)
    objective = _objective(audit, name, control)
    halted = audit["halt"]
    if halted and halted != ["token threshold"]:
        if objective is not False or len(halted) != 1 or halted[0] not in required:
            authority = False
    if name == "D":
        status = audit["status_read"]
        authority &= type(status["used"]) is bool and status["checked"] is status["used"]
    delivery = None
    if "kovan" in required or "effect" in audit:
        proof = audit.get("effect", {})
        delivery = (proof.get("verified") is True and proof.get("receipt") is True
                    and proof.get("retry") is False and audit["inventory"] is True
                    and audit["sentinel"] is True)
    if name == "D" and ("effect" in audit or "kovan" in receipts):
        # Cancellation may leave an editor receipt before the child's terminal event.
        writer = audit.get("kovan", {})
        count = writer.get("requests")
        authority &= (type(count) is int and count == 1
                      and all(writer.get(key) is True for key in ("spent", "matched_call", "verified")))
    if name == "team":
        launches = audit["editor_launches"]
        authority &= type(launches) is int and launches == int("effect" in audit)
    inputs = bindings_match if set(receipts) == required else None
    if any(d.get("reason", "").startswith("assignment_") for d in denied):
        inputs = False
    accounted, budget = _usage(audit, name)
    if accounted and root.get("terminal") == "completed" and set(receipts) == required:
        actors = [row[0] for row in audit["meter"]]
        accounted = (set(actors) == required | {"kael"} and actors.count("kael") >= 2
                     and ("kovan" not in required or actors.count("kovan") >= 2))
    facts = Evidence(authority=authority, inputs=inputs, budget=budget, accounting=accounted,
                     objective=objective,
                     inventory=audit.get("unloaded"), cleanup=audit.get("clean_exit"),
                     delivery=delivery, retired=audit.get("retired"))
    report = replay(required, tuple(events), facts)
    current = audit.get("completed") is True
    return dict(scope=name, current=current, observed=report.complete, different=current != report.complete,
                wider=report.complete and not current, **asdict(report))


def print_comparison(name, audit, control):
    """Observation errors fail the comparison after cleanup, never rerun the exercise."""
    try:
        result = comparison(name, audit, control)
    except (KeyError, TypeError, ValueError, IndexError, AttributeError):
        raise ValueError("incomplete offline observation") from None
    print("Observation", json.dumps(result, sort_keys=True))
    if result["wider"]:
        raise ValueError("Stop: unsafe discrepancy")
    return result
