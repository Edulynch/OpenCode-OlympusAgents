# #410 · Supervisor architecture review

[Feature 009](spec.md) · [Design proposal](../future/codex-native-supervisor.md) ·
[Current support decision](support-412.md)

Reviewed `80174013ea7b64dc2d5558758047636a1956da41` on Windows. Offline only.
No client, provider, credentials, pilot attempt or personal installation used for this review.

## Findings

- [PreToolUse](pilot_hook_410.py) and [the host verifier](handoff_410.py) both
  constrain assignment wording and labels. The first checks prerequisites, order and
  scope. The second recomputes allowed evidence and intent. These checks are useful for
  controlled inputs. The final verifier rejects some neutral paraphrases as well as
  leading requests. Expanding the vocabulary would leave the native proof gap intact.
- [The supervisor](supervisor_410.py) already binds native events to original results.
  It also knows the exercise's boolean edit, role order and verdicts. Keep veto power
  at each dependency boundary while separating [exercise grading](l3_410.py) from
  native event collection. Kael retains routing decisions. Preserve the current
  [writer checks](support-412.md#writer-review) and [effect exclusion](d_effects_410.py).
- [Trace](../../olympus/harnesses/codex/qualification.py) models synthetic result
  reconciliation. Its completion predicate can hold with two loaded threads and
  zero spare slots. The supervisor separately checks archive and unload. Preserve
  that distinction. The replay does not demonstrate a live client defect.
- The [pinned V2 schema](https://github.com/openai/codex/blob/rust-v0.179.0/codex-rs/core/src/tools/handlers/multi_agents_spec.rs#L694-L702)
  marks the initial message as encrypted. Neither failed native handoff retained its
  payload. The comparison below does not reconstruct attempts 29 or 30. Keep the
  [native input gate](l3-runbook-410.md#native-input-evidence-gate) intact.

## Results

| Check | Observed |
| --- | --- |
| Two bind orders × two terminal orders × two collection orders | All eight preserved original receipts, rejected duplicate credit and required separate close observations to recover both slots. |
| Fresh activity after closure | All eight invalidated completion and reclaimed one slot. |
| Local input gate with subscription as a string argument only | EF, ABC and the full team rejected before any client operation. |
| Vera host verifier with identical synthetic scope and label | Accepted the first neutral request. Rejected the second neutral request and the leading verdict. |
| Existing regression suite | 193 tests passed, Harness Core passed, 12 OpenCode outputs verified read-only. |

This review tested existing components at 8017401. The later
[T011 comparison](supervisor-observation-410.md) implements offline observation.
No performance gain, native independence, support promotion or new inference approval
is inferred. T006 and AC09 remain open. Preserve the 30 recorded attempts.

## Reproduce from the repository root in PowerShell

Use Python 3.13 with assertions enabled. This example passes only synthetic records
to local functions. It never calls a launcher or an editor.

```powershell
@'
from itertools import product, permutations
from pathlib import Path
import sys
from olympus.harnesses.codex.qualification import Assignment, Result, Trace

sys.path.insert(0, str(next(Path("specs").glob("009-*"))))
import handoff_410 as handoff

roles = ("atlas", "veyra")
orders = list(permutations(roles))
runs = 0
for bind, finish, collect in product(orders, repeat=3):
    trace = Trace(2, 2)
    jobs = {r: Assignment(r, "try-"+r, "rev", r, "tree") for r in roles}
    for r in bind:
        trace.reserve(jobs[r], stable=True)
        trace.bind(jobs[r], "child-"+r)
    for r in finish:
        trace.finish(jobs[r], "child-"+r)
    for r in collect:
        result = Result(jobs[r], "child-"+r, "ref-"+r, True, True)
        assert trace.consume(result) == "SUCCESS"
        assert trace.consume(result) == "DUPLICATE"
    assert trace.complete(set(roles)) and not trace.closed and trace.slots == 0
    for r in finish:
        trace.finish(jobs[r], "child-"+r, closed=True)
    assert trace.slots == 2 and trace.closed == set(roles)
    trace.observed_active(jobs["atlas"], "child-atlas")
    assert not trace.complete(set(roles)) and trace.slots == 1
    runs += 1
print("Read-only event orders:", runs)

for group in (("vera",), ("atlas", "veyra", "talos"), (*roles, "talos", "kovan", "vera")):
    try:
        handoff.require_input_evidence("subscription", group)
    except RuntimeError as error:
        assert "Independent input unverified" in str(error)
    else:
        raise AssertionError(group)
print("Blocked input checks: 3")

from olympus.harnesses.codex.pilot_guard import natural_assignment, evidence_block

facts = {"fixture": "synthetic"}
for text in ("Compare both snapshots.", "Check both versions for differences.",
             "Reject the change."):
    proof = natural_assignment(text, "vera", facts)
    proof["label"] = handoff.digest("vera")
    try:
        handoff.verify("vera", proof, evidence_block("vera", facts))
    except ValueError:
        print("Outside policy")
    else:
        print("Inside policy")
'@ | python -B -
python -B -m unittest discover -s tests/harness-core -p 'test_renderer*.py'
python -B tests/harness-core/qualify.py
python -B scripts/render_harnesses.py check --harness opencode
```
