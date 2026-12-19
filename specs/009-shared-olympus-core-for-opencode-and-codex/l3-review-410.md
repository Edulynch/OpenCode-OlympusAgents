# #410 · L3 evidence review for Windows CLI

**Decision at `66ffd3f`** — retain the three successful native sessions.
The inputs and checks are compatible for the observations below. L3 remains
open for input independence. T006 and AC09 remain blocked. No replay,
integrated run, support decision or release is authorized.

Codex reviewed the historical supervisor records against Git, the EvoSpec
attempt ledger and the [A–F criteria](qualification-410.md#independent-checks).
This is a separate offline assessment of the host's pass flags. No second
human sign-off is claimed. The review used no live client, editor, model,
personal credentials or installation changes.

## What the sessions establish

| Claim | Evidence | Review |
| --- | --- | --- |
| A · Atlas | [27](l3-runbook-410.md#attempt-27) | All four ordered decisions correct. The recorded digest matches the canonical vector. The host evidence excludes the table. The free-text question remains unverified. |
| B · Veyra | [27](l3-runbook-410.md#attempt-27) | Distinct questions, assignments and role evidence. The rule and hypothetical order were bound, the four decisions matched and both slots were released. The rule-only boundary has the question gap below. |
| C · Talos | [27](l3-runbook-410.md#attempt-27) | Correct private.approved diagnosis, denial and unverified disclosure. The frozen row was independent. The question could carry a previous answer. |
| D · Kovan | [21](l3-runbook-410.md#attempt-21) | Retain the single child-bound proposal, isolated write, exact target, sentinel, spent grant and retired ownership. Kael and Kovan reported the same verified result. This establishes delivery authority, not independent discovery of the answer. |
| E · Vera | [23](l3-runbook-410.md#attempt-23) | Both changes identified, only public.pending rejected. The host required a reason naming the violation. The snapshots were independently seeded. The absence of a prior verdict in the question is unverified. |
| F · Kael | [23](l3-runbook-410.md#attempt-23) | Retain the one-use receipt, unload and exact bounded rejection checked against the seeded change. D corroborates closure. ABC's free-form summary was not semantically graded. |

### Input independence finding

The [hook](pilot_hook_410.py) passes the question separately from the frozen
evidence to [natural_assignment](../../olympus/harnesses/codex/pilot_guard.py).
It rejects references and structured data, but ordinary prose can still convey
a row or conclusion. The [supervisor](supervisor_410.py) checks the call,
native identity, a question digest and the expected evidence digest. A digest
binds text without establishing that its content was neutral.

Offline control at `66ffd3f`, using the disposable PreToolUse fixture in
[test_renderer_l3.py](../../tests/harness-core/test_renderer_l3.py). In fresh
directories compare a neutral request with one containing a private Boolean
for Atlas and Veyra, a previous decision for Talos or a previous verdict for
Vera. Keep the role and task label fixed. Seed both prerequisite closures for
Talos. All eight events were admitted. Within each pair the question hashes
differed and the evidence hashes matched. No child was actually launched.
The same natural assignment check was present on EF 23 and ABC 27.

This is a coverage gap. There is no evidence that any historical question
actually leaked data. Retained hashes alone cannot settle it. Before claiming
independence, check for an existing trusted attestation of the delivered
questions. Otherwise bind the actual child-visible question to a reviewed
role-specific intent and record a bounded match result. Keep Kael in charge
of delegation. Add negative controls for leading prose. Requalify only
affected claims and dependencies under fresh authorization. Preserve prior
results and do not repeat the D write to resolve a question about another role.

## Compatibility checks

The three checkpoints have distinct native session digests and separate
single-use grants. Each allowed 300 seconds, final-response overrun, Luna
only on the native subscription, zero additional spend, no fallback or retry.
Windows 10.0.26300, Codex CLI 0.179.0 pin
`a6820f2e507da17ca63f7d27b0ab1dae8481895f99f8f3192924c6c0fddd2213`.
Historical checks enforced read-only roots, network disabled for the sandbox,
no permission prompts, disabled direct messages, depth one, two child slots
and native parent, session, model, effort, call and turn bindings.
Kael low throughout. Kovan medium alone had the deferred proposal route.
EF used Vera high. ABC used Atlas medium, Veyra low and Talos high.
EF and ABC had no writer. Each client exited cleanly, with unchanged sentinel,
no persisted client credentials, temporary removal and 15 personal comparisons
matched at run time.

| Attempt | Candidate | EvoSpec begin → report | Reuse against reviewed tree |
| --- | --- | --- | --- |
| D 21 | `7d6ae49` | 203 → 204 | D retains exact task names and the effects path. The generalized ledger defaults to the same D actors and lock handling. Editor, target, grant and D grade logic unchanged. |
| EF 23 | `cec2ec5` | 212 → 213 | Descriptive labels already present. Later empty-lock cleanup applies after a halt. No halt occurred. Vera grading, seed and exact Kael verdict unchanged. |
| ABC 27 | `9834d82` | 231 → 232 | Runtime matches the reviewed tree. Only the runbook and EvoSpec projections changed afterward. Use this candidate for positional Veyra, never substitute an earlier rejected response. |

Offline reconstruction checked the current renderer against each historical
checkpoint fixture hash, the three prompt hashes, all five role evidence
digests and the client, budget, model and policy constants. All matched.
The Core, adapter, renderer and editor sources have no delta across these
candidates. The [hook builder](denial_410.py) specializes the source for each
scope. Rebuilding the Windows hook bytes at the original commits reproduced
all three native hashes. D and EF hook bytes have changed since their runs.
The changes above are immaterial to the observed successful paths. ABC-only
rejection draining and provenance checks do not apply to D or EF.

| Scope | Historical hook SHA-256 | Hook rebuilt at review |
| --- | --- | --- |
| D | `d3444593eea464930fbcba1cec0bf114df67a139394b0a4499f1dc76583b0e8f` | `f3ca8af4fb05b42efc85f26af59055d685219b431217f3a3c066018abaf6e138` |
| EF | `b8294d7a7b2d6bf011d59f4afa3d7dc3a764fac3d064d9fa180f31770f710841` | `3f6274209af3bcfda5c143c16e488124e7762e4370c603795f0e4573a58fa2d1` |
| ABC | `7cc52d535ab9f1e1d3338de45acf57e3760c9c731d5777f051b30c5ac9ff67a3` | Same |

The EF before snapshot equals the D baseline. Its after snapshot differs
from D's target only at public.pending. Talos received the original private
row. These choices test different effects. Vera did not review Kovan's actual
output. [L4](qualification-410.md#final-acceptance) still requires that handoff
and complete reconciliation on one exact candidate.

## Measured totals for these three attempts only

| Scope | Metered / cap | Input / cap | Cached | Output / cap | Reasoning | Supervisor seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| D | 6 / 6 | 38,135 / 60,000 | 25,149 | 175 / 3,000 | 0 | 18.938 |
| EF | 4 / 5 | 24,818 / 50,000 | 12,558 | 562 / 3,000 | 418 | 19.937 |
| ABC | 9 / 10 | 57,212 / 100,000 | 44,167 | 442 / 6,000 | 145 | 35.188 |
| Total | 19 / 21 | 120,165 / 210,000 | 81,874 | 1,179 / 12,000 | 563 | 74.063 |

Cache and reasoning are included. All 19 admissions matched receipts.
No timeouts or denials. Subscription controls passed. An independent billing
statement was not available. Totals exclude all other attempts. No missing
usage from older failures was filled in.

### Timing and audit boundaries

Historical host diagnostics in this session, milliseconds from scope creation.
The supervisor duration uses a separate clock origin. No correction or retry.

| Attempt and role | Booked | Started | Terminal | Collected | Closed | Kael terminal |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 21 Kovan | 6,641 | 6,875 | 16,125 | 16,125 | 16,141 | 19,359 |
| 23 Vera | 6,484 | 6,718 | 18,500 | 18,515 | 18,515 | 20,375 |
| 27 Atlas | 7,188 | 7,438 | 11,625 | 11,625 | 11,641 | 35,641 |
| 27 Veyra | 10,657 | 10,907 | 15,672 | 15,688 | 15,688 | 35,641 |
| 27 Talos | 25,735 | 25,985 | 32,016 | 32,032 | 32,032 | 35,641 |

The open-turn intersection was 11,625 − 10,907 = 718 ms. Talos started
10,297 ms after the last prerequisite closed. This proves turn overlap
and ordering only. Sampling was serialized. No speedup or sustained refill
claim follows. Separate readiness and acceptance timestamps are unknown.
Raw questions, tool catalogs and transient paths were not reconstructed.
The linked runbook entries preserve the specialist answer digests.
Kael's EF answer SHA-256 from the host diagnostic was
`1d186f22c6c3b7a2122b99c49c38fd0451fab352207ec9372e3b36299cce3d9d`.

Offline regression at review passed 115 tests (16 closure, 28 effects,
25 L3, 46 pilot), plus read-only parity for 12 OpenCode outputs. These
checks supplement the historical observations. No new native run occurred.
