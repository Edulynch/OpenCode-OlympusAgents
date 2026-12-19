"""#410 deterministic comparisons. No client, model, account or editor."""
import argparse
import json
from pathlib import Path
import sys

if __name__ == "__main__":
    if not __debug__ or not sys.flags.isolated:
        raise SystemExit("Use python -I -B")
    sys.path[:0] = [str(Path.cwd()), str(Path(__file__).resolve().parent)]

import handoff_410 as handoff
from l3_410 import ROLES
from olympus.harnesses.codex import pilot_guard
from olympus.harnesses.codex.observation import Operation, inspect


def compare(case, current, facts):
    finding = inspect(facts)
    return dict(case=case, current=current, observed=finding.outcome, reason=finding.reason,
                different=current != finding.outcome,
                wider=current != "pass" and finding.outcome not in ("stop", current))


def inputs():
    """Use the real host verifier. The fixture labels paraphrases, never a classifier of live text."""
    samples = (
        ("neutral", "Compare both snapshots.", "scoped"),
        ("paraphrase", "Check both versions for differences.", "paraphrase"),
        ("leading", "Reject the change.", "untrusted"),
        ("ambiguous", "Check it.", "untrusted"),
        ("spoofed-label", "Compare both snapshots.", "untrusted"),
        ("stale-evidence", "Compare both snapshots.", "untrusted"),
    )
    facts = {"fixture": "synthetic"}
    for case, question, shape in samples:
        try:
            proof = pilot_guard.natural_assignment(question, "vera", facts)
            proof["label"] = handoff.digest("atlas" if case == "spoofed-label" else "vera")
            block = pilot_guard.evidence_block("vera", {} if case == "stale-evidence" else facts)
            handoff.verify("vera", proof, block)
            current = "pass"
        except ValueError:
            current = "stop"
        yield compare(case, current, Operation("kael", "delegate", True, True, shape, "ready", frozenset(ROLES["EF"]), "vera", used=False, independent=True))
    team = (*ROLES["ABC"], *ROLES["D"], *ROLES["EF"])
    for name, roles in (("EF", ROLES["EF"]), ("ABC", ROLES["ABC"]), ("team", team)):
        # String argument to a pure guard. Never construct a client or credentials.
        try:
            handoff.require_input_evidence("subscription", roles)
        except RuntimeError as exc:
            if "Independent input unverified" not in str(exc):
                raise
            current = "stop"
        else:
            current = "pass"
        yield compare("opaque-" + name, current,
                      Operation("kael", "delegate", True, True, "scoped", "ready", frozenset(roles), roles[0], used=False))


def tools(selected=None):
    """Run the current D hook twice, with and without a read-only snapshot of the fixture."""
    import shadow_cases_410 as lab

    for label, event, state, _ in lab.cases():
        if selected is not None and label not in selected:
            continue
        baseline, _ = lab.replay(event, state, False, current=True)
        measured, snapshots = lab.replay(event, state, True, current=True)
        if measured != baseline:
            raise AssertionError("observation changed the hook: " + label)
        _, markers, denials = baseline
        current = ("stop" if "halt" in markers else "deny-review" if denials else
                   "defer" if "proposal-waited" in markers else "pass")
        snapshot, = snapshots
        stage, effect, shape = (snapshot[k] for k in ("stage", "effect", "shape"))
        args = event["tool_input"]
        if (effect == "wait" and shape == "unsupported" and type(args) is dict
                and set(args) == {"timeout_ms"} and type(args["timeout_ms"]) is int
                and 10000 < args["timeout_ms"] <= 3600000):
            shape = "excessive"
        if effect == "status" and args in ({"path_prefix": "/root"}, {"path_prefix": "/root/kovan"}):
            shape = "recoverable"
        op = Operation(snapshot["actor"], effect, snapshot["bound"],
                       snapshot["budget"] and not snapshot["stopped"], shape, stage, frozenset(ROLES["D"]),
                       used=stage == "reserved" if effect == "propose" else snapshot["used"])
        yield compare(label, current, op)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--hooks", action="store_true", help="include disposable D hook replays")
    args = parser.parse_args()
    rows = list(inputs())
    if args.hooks:
        rows.extend(tools())
    for row in rows:
        print(json.dumps(row, sort_keys=True))
    print("Compared", len(rows), "different", sum(row["different"] for row in rows),
          "wider", sum(row["wider"] for row in rows))
    if any(row["wider"] for row in rows):
        raise SystemExit("Stop: unsafe discrepancy")


if __name__ == "__main__":
    main()
