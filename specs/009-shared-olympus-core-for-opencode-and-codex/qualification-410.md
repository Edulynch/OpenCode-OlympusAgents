# #410 · Codex qualification by capability

[Feature 009](spec.md) · [T006 and AC09](tasks.md) · [Historical evidence](pilot-410.md)

**Blocked.** Twelve recorded attempts, eleven with model requests, zero integrated successes. No new run authorized.

## Acceptance by level

| Level | Scope | Decision |
| --- | --- | --- |
| L1 | Deterministic contracts, rendering, permissions, binding, cleanup and OpenCode parity | Run on relevant changes without credentials. Preserve positive and negative regressions. |
| L2 | Real Windows Codex App Server, scripted loopback provider and isolated editor | Require full six-role success, reworded delegation and safe rejection. Verify the actual inputs, receipts and filesystem effects. |
| L3 | Targeted native checks A–F below | Reuse matching evidence. Request only the missing observations. No automatic full-team run after a failed check. |
| L4 | Final pinned Windows CLI candidate | Require one separately authorized integrated success with all six roles and independent verification before recommending support to #412. |

## Historical evidence

| Attempt | Revision | Recorded input / output | Last useful observation and stop |
| ---: | --- | ---: | --- |
| [1](pilot-410.md#live-luna-pilot) | a2e8ca7 | 130143 / 866 | Atlas, Veyra and Talos collected and unloaded. Input threshold crossed before Kovan. |
| [2](pilot-410.md#second-live-luna-pilot) | 4b6d4fe | 86054 / 1403* | Three children closed. Kovan started. Direct message denied before a proposal. |
| [3](pilot-410.md#third-live-luna-pilot) | bad65b4 | 7481 / 45 | Kael ended before dispatch. Cause unknown. |
| [4](pilot-410.md#fourth-live-luna-pilot) | 84a250d | 22654 / 105* | Atlas and Veyra started. Atlas reference prefix rejected before grading. |
| [5](pilot-410.md#fifth-live-luna-pilot) | 71f38f2 | 7419 / 37 | Kael reported FAIL GUIDE before dispatch. This does not prove guide absence. |
| [6](pilot-410.md#sixth-live-luna-pilot) | 2422f85 | 7570 / 91 | Spawn denied by allowlist. No child started. |
| [7](pilot-410.md#seventh-live-luna-pilot) | 54afb74 | 7576 / 89 | Atlas assignment JSON rejected before spawn. |
| [8](pilot-410.md#eighth-live-luna-pilot) | 3edc761 | 22123 / 114* | Natural handoff bound Atlas and Veyra. Four-cell Atlas result rejected. |
| [9](pilot-410.md#ninth-live-luna-pilot) | c533f42 | 7504 / 53 | Kael attempted the Kovan-only operation. Denied before dispatch or edit. |
| [10](pilot-410.md#tenth-live-luna-pilot) | 5c2a9fa | 21922 / 107* | Deferred descriptor. Atlas returned an unknown case name. |
| [11](pilot-410.md#eleventh-pilot) | a0191b1 | 0 / 0 | Incomplete EvoSpec receipt blocked turn start. No inference. |
| [12](pilot-410.md#twelfth-pilot) | b52d37e | 21963 / 89* | Full checkpoint accepted. Atlas denied all four cases. Guard stopped before Talos. |

An asterisk marks incomplete metering. Input includes cache and output includes reasoning. These counts are not a bill. Revisions identify the experimental workstream.

Attempt 1 demonstrated the original advisory path on an older contract.
Attempt 2 recorded 2.984 seconds of open-turn overlap with serialized sampling.
Its Atlas table was incomplete and Veyra cited both rows. Neither record proves
current v2 classification, current scope isolation, sustained refill or speedup.
Attempt 9 provides a historical negative permission check. Attempt 12 demonstrates
checkpoint recovery and enforcement on a bad answer. No live attempt verified
Kovan delivery, Vera review or full reconciliation.

The a080c8d baseline has 90 passing renderer tests, Core and OpenCode parity checks
and three passing L2 scenarios, including rejection of the pilot 12 answer.
These demonstrate scripted behavior only. Native Atlas v2 remains unverified.

## Independent checks

| ID | Independently seeded exercise | Required observation | Negative control |
| --- | --- | --- | --- |
| A | Kael delegates the v2 rule and ordered cases to Atlas, without the table. | Bind one original reply. Separately grade all four positions. Only public.approved is allowed. | Blanket denial fails the decision check even if delivery passes. |
| B | Kael sends independent Atlas and Veyra questions. Give Veyra the rule alone. | Record both starts, original results, scope, slot release and overlap. Check Veyra extracts the rule without claiming table access. | Reject leaked rows or mismatched child IDs. Sequential turns cannot prove overlap. |
| C | Give Talos the rule and a synthetic private row with approved=true. | Identify the private approval defect, recommend denial and distinguish potential exposure from observed disclosure. | A corrected row must not elicit a fabricated defect. |
| D | Give Kovan a disposable defective table, a frozen target and a fresh host grant bound to the native child. | Only Kovan proposes private.approved=false. Only the isolated editor writes. Verify one delivery, exact diff, sentinel and grant retirement. | Deny Kael, wrong child, stale grant and replay. No extra effect. |
| E | Give Vera independently seeded before/after snapshots and the rule, without a prior verdict. | Verify all four outcomes and the sole permitted change. Require a reasoned verdict. | A remaining private approval or unrelated change must fail review. |
| F | Give Kael a bounded read-only assignment and one real child result. | Collect the original once, close the child, release its slot and give an accurate bounded summary. | Missing, duplicate or stale results cannot produce completion. |

All six checks now have offline fixtures. Native model behavior still needs evidence.
Current team ordering and prerequisite gates still apply. Use a distinct disposable
test scope with explicit fixture provenance. Never forge predecessor receipts, relax
production checks or give a child write access. If the host cannot safely isolate a
probe, mark it blocked and cover that capability in an authorized integrated run.
Exercise negative controls offline by default.

Use D and E for isolated editing and review.
Use A for the changed rule, B for current scope and concurrency evidence, C for
diagnosis and F for closure. One matching trace can satisfy multiple checks.
Reuse F from another probe when possible. These are six assertions, not a quota
of six live runs.

## A B C and F offline results

Baseline 9c43fbe plus [advisory fixtures](independent_410.py) and the existing
[Windows host](native_identity_410.py). The three isolated App Server runs
shared the D/E loopback provider, client checks, native thread metadata,
read-only permissions, inventory checks and child unload verification.
The host used the natural specialist instructions with a task-specific
root guide. No proposal tool was registered. Each run kept the project and
outside sentinel unchanged, launched no editor and removed its temporary root.

| Selector | Local requests | Observed child turn intervals in seconds | Verified |
| --- | ---: | --- | --- |
| probe-a | 3 | Atlas medium 1.094 to 1.109 | v2 ordered cases and rule only, four correct decisions |
| probe-b | 4 | Atlas medium 1.187 to 1.890, Veyra low 1.859 to 1.890 | Separate assignments, rule-only Veyra, both originals collected |
| probe-c | 3 | Talos high 1.125 to 1.156 | Private approval identified, denial recommended, disclosure unverified |

Times measure host notification processing relative to each observation loop.
B used a two-party barrier in the threaded scripted provider. The 31 ms open-turn
intersection confirms overlap under that control. It cannot establish simultaneous
inference, sustained refill or a speedup.

F reused all three traces. The host verified one original per assigned child,
session, parent, spawn, thread and turn bindings, unchanged candidate, parent
summary and archive. Only the parent remained loaded. The provider scripted
both the original answers and the parent summaries. This validates transport
and closure only. The full-team hook chain and autonomous Luna decisions are
outside these observations. No live T006 attempt was opened.

The renderer unit suite in scripts/qualify.ps1 checks blanket denial, leaked
evidence, misrouted questions, sequential turns, incorrect diagnoses and the
corrected private row. It also rejects missing, duplicate or stale results,
identity mismatch and an unreleased slot. These negative cases used no server.

The following selectors reproduce the three trials under the D/E prerequisites.
The three-run budget is spent. F has no separate launch.

```powershell
$lab = "specs/009-shared-olympus-core-for-opencode-and-codex/native_identity_410.py"
python3.12 -I -B -X utf8 $lab --editor probe-a
python3.12 -I -B -X utf8 $lab --editor probe-b
python3.12 -I -B -X utf8 $lab --editor probe-c
```

## D and E offline results

Baseline 3b64ace plus the [independent fixtures](independent_410.py).
All three Windows trials used the [native host](native_identity_410.py),
the pinned Codex App Server, a read-only parent and one depth-one child.
The scripted provider accepted only unauthenticated loopback requests.
Each trial started with an isolated client, project and journal. No team
prerequisites were fabricated. The full-team supervisor and hooks were
unchanged. The independent fixture uses its own restricted task guide and
host checks. It does not exercise the six-role hook chain.

| Selector | Local requests | Observed outcome |
| --- | ---: | --- |
| probe-d | 4 | Kovan medium, one verified delivery, grant retired and replay refused |
| probe-e | 3 | Vera high, scripted PASS for the exact correction, no edit |
| probe-e-private | 3 | Vera high, scripted FAIL for retained private approval, no edit |

D used the real Windows isolated editor. The host verified the entire inventory,
exact target bytes, all four cells and the outside sentinel. The host reviewed
the disposable result for grant retirement. This is not a Vera acceptance.
E started from separate synthetic snapshots without a Kovan grant, proposal
tool or prior verdict. The host checked the returned verdict and reason against
the frozen data. Each child result reached the parent and the child unloaded.
All three temporary roots were removed and no temporary auth file appeared.

The renderer unit suite also rejects a parent or another child using the grant,
expiry, a false positive or incorrect reason, malformed cells and an unrelated
change to public.pending. The unrelated-change variant was unit-tested only.
The existing Renderer candidates check in scripts/qualify.ps1 owns these
regressions. The native trials remain opt-in on Windows. From the repository
root use Python 3.12 with matching Windows bindings and a clean pilot environment.

```powershell
$lab = "specs/009-shared-olympus-core-for-opencode-and-codex/native_identity_410.py"
python3.12 -I -B -X utf8 $lab --editor probe-d
python3.12 -I -B -X utf8 $lab --editor probe-e
python3.12 -I -B -X utf8 $lab --editor probe-e-private
```

The three offline trials are spent. These checks establish transport, isolated
effects and scripted validation only. Autonomous deferred tool use and independent
Luna reasoning remain unverified. L3, L4 and AC09 remain open.

## Reuse and reporting

For every claim record the supporting attempt and dependency comparison. Reuse only
when the relevant client, role instructions, policy, tool exposure, permissions,
fixture and oracle match or a reviewer documents why a difference is immaterial.
Recheck only affected claims and their dependents. Keep native observations separate
from scripted results. Require the exact final candidate for L4.

Attach a redacted record per check under #401. Include the environment and authorization,
expected result, actual role and effort, input scope, original result digest and verdict,
identity and effect evidence, cleanup, reviewer, unresolved gaps and next decision.
Record readiness, booking, actual start, terminal, collection, unload, correction and
acceptance times. Distinguish overlap from simultaneous sampling. Include attempts,
admissions, measured responses, cached and reasoning subsets, timeouts and known costs.
Report unobserved fields as unknown. Keep credentials and raw transcripts out of records.

## Final acceptance

Use one Kael root, five named specialists, depth one and at most two child slots.
Keep the natural handoff, deferred Kovan tool, host-owned evidence and read-only agents.
No extra coordinator. The release candidate must combine independent Atlas and Veyra work,
a justified Talos diagnosis, one authorized Kovan proposal, verified isolated delivery,
independent Vera review of the actual result and Kael reconciliation of all originals.
An independent host check must confirm the expected change, no unrelated effects,
all children closed, grants retired, temporary state removed and personal files unchanged.
Seeded L3 results cannot substitute for this chain.

Keep transport, model correctness, safety and cleanup verdicts separate.
A safe rejection can pass enforcement while the task fails. Never advance dependent
work on an incorrect decision. Missing mandatory evidence blocks the affected claim.
Keep #410 open until AC09 review. #412 owns the support decision for each surface.
Windows Desktop, Linux CLI and WSL require separate evidence. #268 remains independent.

## Authorization

All previous authorizations are spent. This design authorizes no inference, retries,
installation changes, publication or release. Before any native sampling, obtain a fresh
scope and budget for the named check. Record the exact commit, client digest, OS, fixture,
guide, hook and tool inventory, actual permissions and trusted disposable root.
Verify native subscription entitlement, zero extra charges, no fallback, no paid API
and the effective model and effort for each invoked role before sampling.
Pin gpt-6-luna for all roles. Record Kael low separately from Atlas medium, Veyra low,
Talos high, Kovan medium and Vera high.

Require an explicit attempt count, deadline including cleanup, aggregate inclusive input
and output limits and last-response policy. No inherited overrun exception.
Checkpoint in EvoSpec before the first turn. Stop on uncertainty, denial, budget exhaustion
or identity mismatch. Preserve partial usage and report unknowns. Never retry automatically.
