# #410 · L3 Windows CLI rehearsal and operator checklist

[Decision matrix](qualification-410.md) · [Plan](plan.md) · [Tasks](tasks.md)

**Current review.** [L3 evidence and compatibility](l3-review-410.md) covers
attempts 21, 23 and 27. See [neutral specialist inputs](#neutral-specialist-inputs)
for the subsequent offline correction and remaining qualification boundary.

**Offline baseline.** Baseline `41be647` plus this change. Feature 009, T006 and AC09 remain blocked.
The original twelve attempts are historical. No live retries remain. See the current gate below.
The [launcher](l3_410.py) has no automatic live entry point. Kael remains the sole orchestrator.

Current status: [native input evidence gate](#native-input-evidence-gate).
Read the numbered entries as historical observations.

## Attempt 13

**Blocked.** One authorized native D session on Windows 10.0.26300, CLI 0.179.0,
candidate `a7352eb`, pinned D fixture and Luna only. EvoSpec revisions 150 (mandate),
151 (begin) and 152 (blocked report). Subscription preflight passed with zero credits,
no API fallback and no retries. Thresholds were 60,000 input, 3,000 output and 300 seconds.

| Role | Calls | Inclusive input | Cached portion | Output |
| --- | ---: | ---: | ---: | ---: |
| Kael low | 2 | 12,299 | 6,112 | 69 |
| Kovan medium | 1 | 5,784 | 0 | 31 |
| Total | 3 | 18,083 | 6,112 | 100 |

All admissions matched metering. Elapsed 11.11 s. Kael spawned Kovan. Its turn completed
with a nonempty answer but the supervisor failed its terminal gate and delivery check
at `supervisor_410.py` lines 843-847 before accepting a receipt. No recorded denial or
threshold halt. The supervisor stopped the client without a clean exit. Original inventory
and outside sentinel matched, temporary home removed, no auth file persisted. All 15
checked personal configuration entries matched. No further scope authorized.

The retained trace cannot distinguish a missing tool from a decision to stop.
Inspect deferred tool availability under the discovery restriction and capture a bounded
terminal reason before requesting another live attempt. Keep the delivery check intact.

## Offline D diagnosis after attempt 13

Baseline `70e843c`, pinned Windows CLI 0.179.0, actual App Server and loopback fixture.
The first instrumentation probe assumed a top-level tools array and stopped on its absence.
Inspection of the serialized input showed a developer block listing the deferred
`olympus_policy` namespace for both Kael and Kovan. Neither first request advertised
the function schema or tool_search. Only Kovan's guide named `olympus_policy.set_flag`
and its three typed arguments. A scripted direct namespaced call succeeded without discovery.
This proves host routing for the supplied call. The mock already knows the function, so
the test cannot establish whether Luna would construct it. The historical cause is unknown.

Keep deferLoading and the read-only boundary. Clarify the one permitted proposal in D
and request a bounded blocker code. The new D fixture digest is
`07042e033dba302629a4dc098bcd83e9d0b479108275f943ce0f9cce8261a4e4`.
EF and ABC digests are unchanged. Preserve the **kovan** key in future sanitized host
summaries, even on error. It records a digest, byte count, phase, reference presence,
reported verdict and recognized reason, never raw text. Treat TOOLS, AUTHORITY, CONFLICT,
DELIVERY and OTHER as self-reports only. Unrecognized reasons remain unknown.

| Simulated case | Supervisor observation | Effect |
| --- | --- | --- |
| Direct authorized call | confirmed, one matched call, spent grant and verified return | Exact edit, child closed and ownership retired |
| BLOCKED TOOLS without call | no_dispatch, reported TOOLS | Stopped without receipt or edit |
| PASS without call | no_dispatch, unknown reason | Stopped without receipt or edit |

An absent terminal event leaves no_terminal. A request lacking independent proof is
unconfirmed. A gate revoked on child completion alone does not prove a hook denial.
Check denials separately. All three temporary roots were removed. The revised D success
used four scripted requests and an estimated 25,683 input tokens (28,239 whole requests).
The baseline estimates below are historical. All 106 renderer tests, Core qualification
and OpenCode parity passed locally. No subscription sampling or new EvoSpec attempt.
Before any future attempt, review T006 eligibility and obtain fresh authorization.

## Attempt 14

**D blocked.** Candidate `4af0b36`, Windows 10.0.26300, pinned CLI 0.179.0 and
revised D fixture above. The user approved adding T010 and renewing the partial mandate
for the new diagnostic review. EvoSpec revisions 155-156 prepared the scope, 157
checkpointed T006 and 158 recorded the blocker. One native Luna session, no retry.
Pro Lite subscription preflight passed with zero credits and API fallback disabled.
Limits were 60,000 inclusive input, 3,000 inclusive output and 300 seconds.
Elapsed 13.891 seconds. All three admissions matched metering.

| Role | Calls | Inclusive input | Cached portion | Inclusive output | Reasoning portion |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kael low | 2 | 12,273 | 6,099 | 68 | 0 |
| Kovan medium | 1 | 5,823 | 0 | 236 | 204 |
| Total | 3 | 18,096 | 6,099 | 304 | 204 |

### T010 review

The child returned a 132-byte final answer with verdict BLOCKED and an unrecognized
reason. Digest `2833c4043077f6f2fc18b7ab6ea5f49681011c821f2da5f06cb08ba99199d5b0`.
No dispatch reached the host, no matched call, no spent grant, no verified change and
no receipt. The terminal gate was DENIED after the turn ended without delivery.
The hook denial list was empty. This does not establish tool absence or permission refusal.
The parser requires a recognized exact second token. The digest cannot recover that token.

The supervisor halted on Kovan without a clean client exit. Original inventory and
sentinel matched, no auth file persisted, temporary state was removed, and all 15
personal configuration checks matched. T010 reviews the diagnostic only. D and AC09
remain blocked. No further inference is authorized.

## Offline review after attempt 14

Baseline `298b9aa` plus the revised D fixture. Windows CLI 0.179.0, real App Server,
loopback scripted provider. No account, model inference or new task attempt.

Inspection of synthetic requests showed two ambiguities. Kovan inherited the base
coordination directions and project guide addressed to Kael. Its specialist instructions
also said to decline writes and external calls while the mediated guide requested a
function call. The actual capabilities are compatible. A local typed proposal grants
no filesystem permission. The host alone checks identity, target, grant and effect.
The host confirmation with Kael's FAIL format was present in the parent developer
context only. The child received its own BLOCKED format. The cause of attempt 14
cannot be inferred from its hash.

Only D now labels each actor's duties in both inherited locations and clarifies the
local call in the disposable Kovan guide. The host editor still owns every write.
The new D digest is `2fb7c77c53e17d3f5d5ff6f5c0cf8eef5e032c9e0fa041d38ad5ea6d0b927a89`.
EF, ABC, deferred loading, hooks, read-only permissions and delivery checks are unchanged.

Read `kovan.answer.reason_format` alongside `reported_reason`. Recognized prefixes
can include punctuation and simple Markdown. Missing, ambiguous and unrecognized
codes stay unknown. Literal topic mentions in the first 4,096 characters are bounded
labels and can include negations. Never promote them to causes. The digest covers
the full answer. No answer text is persisted. Compare with the separate dispatcher,
grant and hook evidence before drawing conclusions.

| Scripted D case | Result |
| --- | --- |
| Direct proposal | One verified change, closed child and retired ownership. Four requests, estimated 25,697 input tokens. |
| Prose referring to a read-only sandbox | Unknown reason, read_only and permission mentions, no dispatch. |
| BLOCKED TOOLS followed by a colon | Explicit TOOLS self-report, no dispatch. |
| PASS without a proposal | No delivery accepted. |

All three negative cases preserved the inventory and sentinel without a receipt.
All four disposable roots were removed. FAST Windows renderer discovery includes the
new isolation, normalization and privacy tests. Local renderer suite 109 passed,
Core qualification and OpenCode parity passed. Model behavior remains unverified.

## Attempt 15

**D blocked.** Candidate `6b70924`, Windows 10.0.26300, CLI 0.179.0 and the D digest
from the offline review above. EvoSpec renewed the partial mandate for T006 and its
prerequisites at revision 163, preserving the T010 report. Revision 164 checkpointed
attempt 15 and 165 recorded the blocker. Only Luna, Kael low and Kovan medium configured.
Native subscription preflight passed with no credits, fallback or retries. One attempt,
limits of 60,000 inclusive input and 3,000 output, 300 seconds including cleanup.
Elapsed 9.219 seconds.

Kael spawned Kovan. The child turn started, then PreToolUse denied a call attributed
to Kael by host correlation. Reason `outside_allowlist`, tool `unknown`. The diagnostic
map does not identify the original name. There is no evidence that it was set_flag.
The supervisor stopped the client without a clean exit. Kovan had no terminal answer,
editor request or receipt. This run cannot assess the revised Kovan answer format.

Both admitted requests were metered for Kael (6,089 and 6,158 input, 47 and 35 output).
Total 12,247 input including 6,086 cached, 82 output including zero reasoning.
No Kovan model request was admitted. Inventory and outside sentinel matched, temporary
state was removed, no auth file persisted and all 15 personal checks matched.
Investigate parent tool classification offline before any new authorization.
Keep D and AC09 open.

## Offline Kael review after attempt 15

Baseline `e98b6a2` plus the diagnostic change. Windows CLI 0.179.0 with the real App
Server, synthetic loopback responses and disposable roots. No subscription, inference,
new mandate or native attempt. These observations apply to the pinned D configuration.

**Historical limit.** The host bound the denial to Kael, but attempt 15 did not
retain the tool name or its fingerprint. The hook had already checked role, model,
identity, session and turn. The previous diagnostic dictionary could identify the
joined spawn, wait, sleep and exec names. It omitted five exposed root tools.
A matching replay is a candidate explanation, not attribution.

The first request's developer `additional_tools` block advertised nine functions to
Kael. Kovan saw the same set except request_user_input_async. The separate deferred
namespace listing did not advertise the function schema for set_flag.

| Native function | Kael policy at attempt 15 | Assessment for D |
| --- | --- | --- |
| collaboration.spawn_agent | Checked | Keep one assigned Kovan and existing identity and scope checks. |
| collaboration.wait_agent | Allowed | Prefer this after spawn. It works in the same response or a subsequent one. |
| collaboration.list_agents | Denied | A single read-only status query is a candidate for a narrow exception. |
| collaboration.interrupt_agent | Denied | Preserve host ownership of cancellation and cleanup. |
| functions.wait | Denied | It is a different operation from waiting for an agent. |
| functions.exec | Denied | Keep execution outside Kael's authority. |
| functions.list_agent_models | Denied | The model and reasoning levels are pinned. |
| functions.request_user_input_async | Denied | Stop on uncertainty within this one-shot exercise. |
| clock.sleep | Denied | Waiting for agent completion already provides a bounded alternative. |

### Scripted comparisons

| Sequence | Model requests | Result |
| --- | ---: | --- |
| Spawn and wait together | 4 | One verified delivery, Kovan closed and grant retired. |
| Spawn then wait separately | 5 | Same verified result. |
| Spawn then list_agents under the earlier policy | 2 | Before the fix the denial was unknown. With the fix it was collaboration.list_agents, joined spelling, bound to Kael. No proposal or write. |
| Spawn, one status check and wait in a temporary copy only | 6 | One verified delivery and closure. The reply contained only the two agent names and running states. The six-request ceiling was exhausted. |

The fourth control changed only a temporary copy of the hook for D. It required Kael,
empty arguments, an existing Kovan spawn, no Kovan closure and one exclusive status
marker. That copy was removed. The hook at that revision denied list_agents. No broader
permissions or additional calls were granted. Request counts are observations, not
guarantees of scheduling or model behavior.

### Decision

The all-or-stop policy is stricter than necessary for this one observed status read.
Keep wait_agent as the preferred path. Before adopting an exception, test the host
binding against the current active child and verify that every returned agent belongs
to this disposable session. Reject repeated, filtered, specialist, pre-spawn and
post-close reads. Preserve the budget, editor checks, no-retry rule and independent
receipt. This exercise provides no reason to relax arbitrary execution, direct
messaging or other lifecycle actions.

For future diagnostics inspect `tool`, `tool_shape`, `tool_ref`, `bound_role` and
`reason` together. Exact joined and dotted spellings map to the same display label
without affecting authorization. Unknown printable ASCII names up to 256 characters
receive a 24-hex SHA-256 prefix for comparison. Invalid names have no fingerprint.
No raw unknown names, arguments or transcript paths enter the denial record.
FAST Windows renderer tests check privacy, identity correlation and unchanged denial
behavior. Native catalog checks run only in the local scripted harness.

## D status exception and request budget

Baseline `31654ec` plus this change. Supersedes the historical denial above only for
D in the disposable Windows CLI lab. No installed policy changes. No native inference.

Kael may optionally invoke `collaboration.list_agents` once with an empty object.
The supervisor opens the window after binding Kovan's native thread and turn, then
closes it on terminal notification. The existing model, role, session and turn checks
still apply. The root must have no specialist identity override. An exclusive claim
in the temporary session directory consumes the read before execution. A failed read
cannot be repeated. No filters, specialist reads, or reads in EF, ABC or full-team runs.

The D-specific PostToolUse matcher checks the same call fingerprint and requires
exactly the running root and its running Kovan child, in either order, without other
fields. A late response showing completion also stops the exercise. Kael cannot
continue sampling after an unchecked read. Check `status_read.used` and
`status_read.checked` in the bounded audit. Existing editor and receipt checks remain
mandatory. This change cannot identify the tool from attempt 15 retrospectively.

| Scripted Windows App Server run | Requests | Estimated input | Whole requests | Slots left |
| --- | ---: | ---: | ---: | ---: |
| Spawn and wait together | 4 | 25,698 | 28,284 | 2 |
| Separate wait | 5 | 32,304 | 35,376 | 1 |
| One status read then wait | 6 | 39,056 | 42,824 | 0 |

The three positive runs each verified one delivery, retirement and cleanup. A status
read before dispatch stopped with status_closed, no edit and no receipt. Local
o200k_base estimates use the same method as the baseline table below. They exclude
real reasoning and do not predict billing. The status path used the full request budget.
Adding one more input of its largest observed size would yield 45,947 input tokens,
but the host would reject request seven before sampling. Retain 6 / 60,000 / 3,000
and prefer the combined wait. The exception is optional. Do not require polling or
raise caps based on a single scripted timing. Any later increase requires a new grant.

FAST Windows discovery includes six new hook tests covering the parent identity,
scope, empty arguments, active window, exclusive claim, response verification,
missing confirmation and seventh-call denial. Locally 117 tests, Core qualification
and OpenCode parity passed. No new EvoSpec attempt. D and AC09 remain open.

## Attempt 16

**D blocked.** Candidate `9c89721`, Windows 10.0.26300 and pinned Codex CLI 0.179.0.
EvoSpec revision 169 renewed the partial mandate including the existing T010 review,
170 checkpointed T006 and 171 recorded the blocker. Only Luna, Kael low and Kovan
medium configured. Subscription and zero-credit preflight passed. No API fallback,
retry or extra attempt. Limits were six requests, 60,000 inclusive input and 3,000
output with final-response overrun accepted, and 300 seconds. Elapsed 9.032 seconds.

Kael spawned Kovan. After child turn start the supervisor correlated one PreToolUse
denial to Kael. Reason `outside_allowlist`, shape `unmapped`, tool reference
`409fdb7f069b516fe4cde931`. No raw name or arguments retained. Neither status
marker was set. The new status exception was unused. There is no matching tool
reference from attempt 15 to establish whether the same operation was requested.

Only Kael sampled. Both admitted calls were metered (6,095 and 6,169 input,
52 and 56 output). Totals were 12,264 input including 6,092 cached, and 108
output with zero reasoning. Kovan produced no terminal answer, editor request or
receipt. The supervisor stopped the client without a clean exit. Original inventory
and outside sentinel matched. No auth file persisted. The temporary environment
was removed and all 15 personal configuration checks matched. D and AC09 remain
open. No additional inference is authorized.

See the [offline capability review](capabilities-410.md) for the proposed effect checks,
the synthetic admission matrix and the limits of the denial experiment.

The [shadow comparison](capabilities-410.md#offline-shadow-comparison) includes an
optional D-only replay and the separate synthetic matrix. Neither enables live shadow mode.

Supervised D now enforces [status exclusion and controlled recovery](capabilities-410.md#d-status-exclusion-and-controlled-recovery).
Only one host-confirmed blocked status filter can resume. Keep its denial in the audit.
The scripted recovery command exercises this path without authorizing a live attempt.

See [D wait and failure controls](capabilities-410.md#d-wait-and-failure-controls).
Inspect the final audit even on exceptions. Treat failed_after_delivery and
effect_unconfirmed as blocked. Never replay a spent grant or infer rollback
from a failed wait. Only the fingerprint survives temporary journal cleanup.

## Attempt 17

**D blocked.** Candidate `b40acaa`, Windows 10.0.26300, pinned Codex 0.179.0.
EvoSpec revisions 179 (T006 and prerequisites), 180 (checkpoint), 181 (blocked).
One Luna attempt with Kael low and Kovan medium. Subscription and zero-credit
checks passed. No API fallback or retry. Six requests, 60,000 inclusive input,
3,000 output with final-response overrun accepted, 300 seconds including cleanup.

Kael spawned Kovan. A root-bound collaboration.wait_agent PreToolUse was denied
with wait_budget. The requested duration plus six seconds did not fit before
the 294-second host deadline. The exact argument was not retained. No status
read or recovery. This evidence does not identify the unmapped attempt 16 tool.

Three requests admitted. Two Kael receipts showed 6,149 and 6,220 input,
49 and 22 output. Known subtotal 12,369 input including 6,146 cached,
71 output including zero reasoning. Third usage unknown. No Kovan terminal
answer, editor request or receipt. Forced stop at 11.891 seconds. Inventory
and sentinel matched. No auth file persisted. Temporary root removed and
all 15 personal configuration checks matched. AC09 remains open.

## Attempt 18

**D blocked after verified delivery.** Candidate `5730e70`, pinned D fixture,
Windows 10.0.26300 and Codex CLI 0.179.0. EvoSpec 185 renewed the partial
mandate with the existing T010 diagnostic review, 186 checkpointed only T006
and 187 recorded the blocker. Luna only, Kael low and Kovan medium. Subscription,
zero-credit and quota preflight passed. One attempt, no fallback or retry.
Six requests, 60,000 inclusive input, 3,000 output with final-response overrun
accepted and 300 seconds including cleanup.

The isolated editor verified one Kovan dispatch and the exact change from
private.approved=true to false. The journal matched the spent grant. Final
inventory matched the target and the outside sentinel was intact. Do not replay.
No Kovan terminal answer or specialist completion receipt was observed. Kael
reported FAIL BUDGET. No hook denial, halt marker, status read or recovery
was recorded. This attempt did not exercise live excessive-wait recovery.

Six admissions and five metered responses. Observed input 31,102 including
18,535 cached, output 257 including 107 reasoning. Total usage unknown.
The final accounting assertion failed at supervisor_410.py line 977. A
self-reported budget failure does not establish token exhaustion or explain
the missing receipt. No clean exit. The run took 23.797 seconds. No auth file
persisted, the disposable root was removed and all 15 personal checks matched.
Investigate final event ordering offline before considering another session.

## Attempt 18 closure audit

Offline review at `8e336ca` of the session on `5730e70`. T006 remains blocked.
No client, provider, editor, grant or real reconciliation ran in this review.
The checks used isolated Python function bodies and synthetic objects in memory.

### Which receipt is missing?

| Evidence | Observation | Limit |
| --- | --- | --- |
| Editor journal | One spent grant, verified target and unchanged sentinel | Never replay the edit |
| Kovan answer and specialist receipt | Neither a final message nor a terminal event was recorded | No evidence that Kael received a verified child result |
| Model accounting | Six admissions and five usage rows, incomplete accounting | The retained audit stores the admission count, not the unmatched role or ID |
| Kael | Completed with FAIL BUDGET | No host halt marker, rejected seventh call or measured token threshold was observed |

The five usage rows were Kael, Kael, Kovan, Kovan, Kael. They total 31,102
input including 18,535 cached and 257 output including 107 reasoning. The
sixth admission is not proof of a sixth completed or billable response.
There is no retained usage for it. Do not substitute zero or a token estimate.

[The model hooks](pilot_hook_410.py) serialize admissions on the active lock.
A pre-hook appends a role and request reference. A valid post-hook appends
usage with that reference before releasing the lock. Under this protocol the
sixth slot can remain open while the parent completes. Either role is possible
from the ledger summary alone. The session did not preserve a per-call trace
linking the edit to one of the two metered Kovan requests.

[The supervisor](supervisor_410.py) loops while the parent is nonterminal.
It processes already buffered events but does not wait for a still-active
child or outstanding usage after the root finishes. At line 977 it checks
ordered admission/usage equality before child closure. Failure triggers
shutdown and a second accounting snapshot. The retained snapshot was still
incomplete. A pending request, cancellation or late post-hook is consistent
with this sequence. There is no proof a receipt was generated and lost.
Native usage notifications only supply trace output, not the paired ledger.

### In-memory controls

1. Extract the pre/post model branch with Python AST. Substitute dictionary
   files, synthetic request IDs, a single-step wait and a denial exception.
   Feed the five roles above then admit either role in position six. In both
   variants another admission waited at 6/5. Pairing the sixth yielded 6/6
   and the next pre-hook rejected a seventh with request_limit.
2. Exercise account() with the five observed usage values and synthetic IDs.
   A missing or mismatched last ID failed for both role variants. A matching
   synthetic sixth succeeded. This checks the protocol, not historical usage.
3. Exercise [Scope.finish](l3_410.py) with synthetic completed receipts,
   matching answer digests and a stub that raises before any reconciliation.
   Missing child grading or a child terminal later than the parent blocked.
   With an earlier child terminal, an empty root answer blocked. Both a normal
   summary and FAIL BUDGET reached the stub. D checks only that the parent
   answer is nonempty at that point. Attempt 18 stopped earlier. This is a
   separate false-acceptance risk, not an observed successful run.

### Are six requests enough?

Count model admissions, not tool calls. Reserve one final parent response
after Kovan. The first three rows use previously observed scripted paths.
The last two model extra work and are not a reconstruction of attempt 18.

| Path | Kael before summary | Kovan | Final Kael | Total |
| --- | ---: | ---: | ---: | ---: |
| Spawn and wait together | 1 | 2 | 1 | 4 |
| Separate wait | 2 | 2 | 1 | 5 |
| Recovery with one short wait | 3 | 2 | 1 | 6 |
| Separate wait and an extra child response | 2 | 3 | 1 | 6 |
| Three parent calls plus three child calls before summary | 3 | 3 | 1 | 7 |

Six covers the tested short paths without slack on recovery. If the sixth
was a child response and a new parent summary was still required, seven would
be necessary for that schedule. A higher cap alone cannot reopen a terminal
parent or repair missing evidence. Keep 6 / 60,000 / 3,000 / 300 s unchanged.

### Recommended offline work before any new authorization

- Save sanitized per-slot actor and phase at admission, usage receipt and
  teardown, including whether the lock was held and which terminal arrived first.
- Reserve the final parent slot. Once the parent finishes, stop new admissions
  and writes, then collect only outstanding terminal and usage evidence within
  the existing deadline. Reject absent proof and never infer successful closure
  from a late child response.
- Reject explicit parent failure or blocker reports before reconciliation.
  Require a summary consistent with the verified effect and original result.
  Test both terminal orders and missing, delayed and mismatched usage with
  inert fixtures only. No change to execution policy was made in this audit.

## D closure controls after attempt 18

Implemented against `db33436` for supervised D only. The [audit](#attempt-18-closure-audit)
remains historical. The missing actor is still unknown. Do not replay the edit.

- **Admission.** Six requests remain the ceiling. Under the single admission
  lock, only Kael may take slot six, after Kovan is graded, archived and
  confirmed unloaded. Kael waits without holding that lock. A Kovan request
  for slot six, a seventh request or a tool on the final slot stops the run.
  This preserves a summary slot without guaranteeing that the child will
  complete in five requests. Existing token and wall-clock limits still apply.
- **Closure.** Root termination closes model and tool admission and editor
  authorization. [The evidence collector](d_closure_410.py) waits up to three
  seconds inside the original host deadline for outstanding usage and terminal
  notifications. It cannot dispatch a tool or start a turn. A missing receipt,
  mismatched request, held admission lock, late child or interrupted drain
  prevents acceptance. Do not infer usage from a model message.
- **Result.** On verified success Kovan and Kael must each report the JSON
  object `{"verified":true,"private.approved":false}`. Field order, whitespace
  and one JSON fence are allowed. Reject failures, blockers, numbers posing
  as Booleans, duplicate keys and contradictory summaries. The independent
  grant, effect, original answer digest and closure checks remain mandatory.
- **Diagnostics.** Inspect root.closure in the caller audit. It records terminal
  order, a snapshot at parent completion, final slots by ordinal, actor and
  metering state, lock state, drain result and whether Kael waited for closure
  or reserved the final slot. Missing evidence stays pending or invalid. These
  diagnostics contain no raw request identifiers, arguments or answer text.

### Offline validation without an editor

FAST Windows renderer discovery includes the [closure tests](../../tests/harness-core/test_renderer_closure.py)
and [hook tests](../../tests/harness-core/test_renderer_effects.py). Synthetic
queues, a fake gate, temporary accounting files and the real disposable Python
hook exercise delayed usage, both terminal orders, invalid events, budget
reservation, failure summaries and a valid paired summary. The six-admission
five-receipt case preserved either synthetic final actor without guessing.

Local checks passed 11 closure, 21 effect, 15 L3 and 46 pilot tests. OpenCode
parity passed for 12 outputs. No native client, editor invocation, policy edit,
live inference or new EvoSpec attempt. Native shutdown timing and actual Luna
responses under the new summary contract remain unqualified. AC09 stays open.

## Attempt 19

**D blocked before an editor request.** Candidate `9cea7e5`, pinned D fixture,
Windows 10.0.26300 and Codex CLI 0.179.0. EvoSpec 191 renewed T006 with its
prerequisites, 192 checkpointed the new session and 193 recorded the blocker.
Fresh disposable fixture, Luna only, Kael low and Kovan medium. Subscription,
zero-credit and quota preflight passed. One attempt, no fallback or retry.
Six requests, 60,000 inclusive input and 3,000 output with last-response
overrun accepted. Elapsed 9.391 seconds within 300 including cleanup.

Kael spawned Kovan. After Kovan started, the host correlated a PreToolUse
denial to Kael. Reason outside_allowlist, shape unmapped, tool fingerprint
`409fdb7f069b516fe4cde931` matches [attempt 16](#attempt-16). Neither the
raw name nor arguments were retained. The match cannot establish the effect
or justify allowing the operation. No status read or recovery. No Kovan
editor request, final message or receipt. No parent terminal or closure drain.

Both admitted slots belonged to Kael and were metered. Input 6,328 and 6,412
(total 12,740 including 6,325 cached), output 62 and 34 (total 96 including
zero reasoning). The admission lock was still present at teardown, so the
aggregate accounting check remained false. No third admission was recorded.
The host forced shutdown. Inventory and sentinel matched, no auth file
persisted, the temporary root was removed and 15 personal checks matched.
Review the recurring diagnostic and lock lifecycle offline before another run.

## Recurring Kael denial and admission lock

Offline investigation at `56802d6` of [attempt 16](#attempt-16) and
[attempt 19](#attempt-19). No Codex client, editor, account access, inference,
user prompt or new mandate. No runtime or permission change.

### Diagnostic identity

Both host-correlated Kael denials have the same unmapped tool reference.
[The diagnostic registry](../../olympus/harnesses/codex/pilot_guard.py) was
unchanged for tool identity between candidates `9c89721` and `9cea7e5`.
Applying tool_identity to the 24 registered joined and dotted labels gave
no match. Of the 12 catalog leaf names, only `request_user_input_async`
returned `409fdb7f069b516fe4cde931`. A synthetic PreToolUse with that bare
name reproduced outside_allowlist, unmapped and the same reference. No tool
was invoked. The earlier catalog showed that function to Kael only.

This strongly identifies the user-input operation. The reference represents
the name alone. It cannot establish what Kael wanted to ask, whether arguments
were valid or why the operation was chosen. Both guides ask for a short
natural question. Ambiguity about its addressee is a hypothesis only.
Keep user interaction denied in the one-shot pilot. Add a diagnostic-only
exact alias and specify that the question belongs exclusively in Kovan's
spawn message. For insufficient evidence return a blocker to the host.

### Two metered slots and a remaining lock

Ran the D [hook](pilot_hook_410.py) in isolated Python processes with synthetic
IDs and temporary ledger files. Seed two paired Kael requests, a bound child
and an open status window. Compare the [snapshot](d_closure_410.py) after a
denied parent user-input operation and a child PreModelRequest in either order.

| Event order | Admissions / usage | Active | Accounted |
| --- | ---: | --- | --- |
| Denial only | 2 / 2 | No | Yes |
| Denial then child pre-hook | 2 / 2 | Yes, empty | No |
| Child pre-hook then denial | 3 / 2 | Yes, pending | No |
| Denial and closing marker before child pre-hook | 2 / 2 | No | Yes |

In a separate process control, the empty file existed while the denied child
hook waited for done and remained after it exited. All scratch roots were
removed. At the tested revision wait(test) evaluates the predicate first.
After a halt, acquire() can still create active exclusively. The next halt
check stops the hook before it assigns a request ID or appends an admission.
The stop path waits for shutdown without releasing the uncommitted lock.

This reproduces attempt 19's recorded shape. The actual lock contents and
owner were not retained. Interruption between appending usage and releasing
the lock is another possible cause. There is no recorded missing usage row
for attempt 19. Do not infer a third admission or apply this explanation to
the distinct six-admission discrepancy of attempt 18.

### Recommended controls before another pilot

Check halt, done and closing before acquisition and again inside the critical
section. Use ownership-aware cleanup for a pre-admission reservation only.
Never clear a committed request, a host review lock or another hook's lock.
Keep receipt matching separate from clean shutdown and retain both as required
conditions. Record sanitized lock phase and role, with unknown as a valid
diagnostic. Test denial before and after acquisition, interruption after
metering and competing ownership offline. No automatic retry or new grant.

## D admission and interaction controls

Baseline `f066cef`, following the [denial investigation](#recurring-kael-denial-and-admission-lock).
Only supervised D changes the admission protocol. The role guide explicitly
directs the question to Kovan in the spawn message. Missing information calls
for a blocker. The diagnostic registry labels the exact bare name
`request_user_input_async` as `functions.request_user_input_async` with shape
bare. The permission hook still denies it. No general suffix matching.

[The admission helper](d_effects_410.py) checks halt, done and closing before
claiming, after claiming and before appending. Each contender publishes a
complete private record using an exclusive hard link in the disposable lab.
The temporary volume must support hard links. Failure stops the hook. A unique
owner token prevents a stale reservation from releasing a newer owner.
Release interrupted reservations before waiting for shutdown, including any
unused final-slot marker. Keep committed or uncertain writes locked for a
matching post-hook or teardown. A forced process kill can still leave a marker.
Never unlock an unknown owner on the basis of elapsed time.

[Snapshots](d_closure_410.py) separate receipts_matched from accounted. The
latter also requires an idle lock. root.closure includes lock_state with a
bounded owner and phase (idle, reserved, admitted, metered, review or unknown).
The supervisor owns review reservations separately. Raw identifiers and
ownership tokens are excluded from this diagnostic.

### Hook-only regression

Isolated Windows Python hooks with synthetic identity and consumption data,
including the exact bare diagnostic label, reproduced these outcomes.

| Sequence | Admissions / receipts | Lock | Accounted |
| --- | --- | --- | --- |
| Denial only | 2 / 2 | Idle | Yes |
| Denial then child pre-hook | 2 / 2 | Idle before and after done | Yes |
| Child admitted then denial | 3 / 2 | Kovan, admitted | No |
| Closing before child pre-hook | 2 / 2 | Idle | Yes |

The second row previously left an empty lock. Clean accounting does not
reverse a denial. The third row retains a real pending admission in the
synthetic ledger. The historical lock owner remains unknown.

FAST Windows discovery includes [the regression suite](../../tests/harness-core/test_renderer_effects.py).
Checks cover stop markers on both sides of acquisition, interrupted appends,
final-slot rollback, competing owners, mismatched usage, metered locks and
legacy unknown markers. No client, model, actual user interaction, editor
invocation or replay. Six requests remain the ceiling. Native model behavior
and AC09 remain unqualified.
Local checks passed 100 tests and read-only parity for 12 OpenCode outputs.

## Attempt 20

**D blocked after verified delivery.** Candidate `fcc910b`, pinned D fixture,
Windows 10.0.26300, Codex CLI 0.179.0. EvoSpec 197 renewed the partial mandate
with diagnostic review T010, 198 checkpointed T006 and 199 recorded the blocker.
Fresh disposable workspace. Luna only, Kael low and Kovan medium. Native
subscription, zero-credit and quota checks passed. No fallback or retry.
Limits were six requests, 60,000 inclusive input and 3,000 output with final
overrun accepted. The single session lasted 17.046 seconds including cleanup.

T010 review confirmed one matched editor request, spent grant and verified
journal receipt. Inventory matched the target with private.approved changed
from true to false. Kovan reached terminal and returned a 46-byte final answer.
Its digest matched the bound specialist receipt. The D grade rejected it at
supervisor_410.py line 968 before child archival and Kael's final summary.
The validator requires exactly two Boolean fields, verified true and the
literal key private.approved false. The retained metadata cannot identify
which check failed. No raw answer was retained. Do not replay the edit.

Both Kael requests and all three Kovan requests were metered. Input 31,519
including 18,658 cached. Output 148 including zero reasoning. The lock was
idle and accounting matched. No tool denial, status query or recovery.
Slot six was unused. Forced shutdown. Sentinel intact, no auth file persisted,
temporary root removed, 15 personal checks matched. AC09 remains open.

## D summary contract

Offline review after [attempt 20](#attempt-20), baseline `773d529`.
The 46-byte answer was not retained. Its rejection cannot be attributed to
a specific key or reclassified. The historical delivery remains spent.

For D only, Kovan and Kael each report exactly one verification and one target.
The canonical example remains `{"verified":true,"private.approved":false}`.
Accept either `verified` or `verifiedFlag` with Boolean true and any one of

- `"private.approved":false` or `"private_approved":false`
- `"private":{"approved":false}`
- `"change":{"section":"private","flag":"approved","value":false}`

Keep the 4096-character bound and optional single JSON fence. Reject duplicate
keys, mixed aliases, extra fields, wrong targets and non-Boolean substitutes.
The supervisor records a bounded contract result before grading. On failure
it reports a fixed field label and reason. Unknown duplicate keys map to
document. On success it records the two selected keys. No raw values, unknown
keys or response text are included in this diagnostic. Raw response digests,
independent delivery verification, terminal order and accounting still apply.

Windows offline checks passed, 13 closure, 28 effects, 15 L3 and 46 pilot
tests. The inert gate exercised eight equivalent combinations and 19 negative
cases. OpenCode parity passed for 12 managed outputs. No live inference,
editor invocation, delivery replay or installation change. AC09 stays blocked.

## Attempt 21

**D passed.** Candidate `7d6ae49`, pinned D fixture, Windows 10.0.26300.
EvoSpec 202 renewed T006 and its prerequisites, 203 checkpointed the single
attempt, 204 recorded D success with AC09 still blocked and 205 updated the plan.
Native subscription and zero-credit checks passed. Luna only, no fallback,
retry, denial or overrun. Supervisor elapsed 18.938 seconds within 300.

| Actor | Requests | Input including cache | Cached | Output |
| --- | ---: | ---: | ---: | ---: |
| Kael | 3 | 19,420 | 12,856 | 82 |
| Kovan | 3 | 18,715 | 12,293 | 93 |
| Total | 6 | 38,135 | 25,149 | 175 |
| Limit | 6 | 60,000 | - | 3,000 |

One matched editor request set private.approved to false in the disposable
fixture. Host checks verified the receipt and exact inventory, then retired
ownership. Kovan passed grading and closed before Kael. Both returned the
nested verified/private form. The two final digests matched the specialist
receipt (`3da767582f599016e358eb5bcd8fb46d9664732f49fcfef5c0158c86e2000ce6`).
This does not establish the contents of attempt 20.

All six requests were accounted for. Drain complete, lock idle, clean exit,
sentinel intact, no client authentication file, temporary workspace removed.
All 15 monitored personal configuration entries matched. Preserve this result
without repeating D. EF and ABC require separate approval.

## Attempt 22

**EF blocked before delegation.** Candidate `eed8549`, pinned EF fixture,
Windows 10.0.26300. EvoSpec 206 included the authorized #409 isolation
review, 207 checkpointed only T006, 208 reported the blocker and 209 updated
the plan. The rendered fixture contained only Vera as specialist. No Engram,
EvoSpec, MCP server or Kovan editor was configured. Apps and plugins were
disabled. EvoSpec tracked the session externally.

Luna only, native subscription and zero-credit checks passed. Kael used one
of five requests, 6,170 of 50,000 input tokens (zero cached) and 50 of 3,000
output tokens. Supervisor elapsed 8.547 seconds within 300. No retry.

PreToolUse denied Kael's collaboration.spawn_agent for vera. The
`spawn_task_name` check requires task_name to equal agent_type. Raw arguments
were not retained, so missing and unequal values cannot be distinguished.
Vera never started. No specialist receipt or verdict. Transport stopped
without a clean exit. Inventory and sentinel matched, no authentication file
persisted, temporary workspace removed and all 15 monitored personal entries
matched. Review the naming constraint offline before any fresh approval.
D remains passed. EF and ABC remain pending.

## Descriptive task names

Offline follow-up to [attempt 22](#attempt-22). Only L3 EF and ABC may use
a descriptive task_name. Use the role itself or a unique label of 1 to 64
lowercase ASCII letters, digits, underscores or hyphens. Missing names,
root, another role's name, paths and duplicate labels are denied. D and the
full-team pilot retain exact role names. The original rejected value is
unknown. A missing name would still fail.

The hook reserves each label atomically by digest in the disposable workspace.
Role evidence and spawn records stay keyed by agent_type. The supervisor
matches the originating call, parent thread, session, turn, child ID, native
agent role, model, provider and effort. The mock checks the actual message
author path using the label. Forking, tool permissions, role order and budgets
are unchanged. Only the EF and ABC rendered fixture pins changed.

Windows offline results with the native App Server and scripted loopback
responses, without login or real inference

- EF passed with review_policy. The false-accept control was rejected.
- ABC used plan_checks, trace_rule and assess_risk. A and C passed. B had no
  unforced overlap. With 750 ms simulated latency, the detector recorded
  641 ms of open-turn overlap. This control does not qualify live parallelism.
  The deny-all control was rejected.
- 106 unit tests passed across closure, effects, L3 and pilot suites.
  OpenCode parity matched all 12 managed outputs. Temporary homes removed.

EvoSpec retains 22 attempts. No D replay or new live approval.

## Attempt 23

**EF passed.** Candidate `cec2ec5`, pinned EF fixture, Windows 10.0.26300.
EvoSpec 211 renewed T006 with prerequisites, 212 checkpointed the single
attempt, 213 recorded EF success with AC09 still blocked and 214 updated
the plan. Native Luna subscription and zero-credit checks passed. Supervisor
elapsed 19.937 seconds within 300. No denial, fallback, retry or overrun.

| Actor | Requests | Input including cache | Cached | Output including reasoning |
| --- | ---: | ---: | ---: | ---: |
| Kael | 3 | 19,015 | 12,558 | 83 |
| Vera | 1 | 5,803 | 0 | 479 |
| Total | 4 | 24,818 | 12,558 | 562 |
| Limit | 5 | 50,000 | - | 3,000 |

Vera's bound receipt passed independent grading against the four cases.
She reported both changes, private.approved and public.pending, and rejected
the latter as the sole violation. Vera closed before Kael. His rejection
matched the host check. The answer digest for Vera was
`c7ad34e87db3839f705cb450d5d7be3d68afbada94c5de8b1c0b861a679736ae`.
The audit does not establish which task label was used.

All four requests accounted for. Read-only fixture unchanged, sentinel intact,
clean transport exit, no client authentication file, temporary home removed.
All 15 monitored personal configuration entries matched. Preserve D and EF.
ABC requires separate authorization.

## Attempt 24

**ABC blocked at Veyra grading.** Candidate `1502a54`, pinned ABC fixture,
Windows 10.0.26300. EvoSpec 215 included the authorized #409 isolation check,
216 checkpointed T006, 217 recorded the blocker and 218 updated the plan.
Only Atlas, Veyra and Talos were configured under Kael. No Engram, EvoSpec
or editor in the fixture. Native Luna subscription and zero-credit checks
passed. One attempt, no fallback or retry. Supervisor elapsed 13.187 s of 300.

Atlas passed the positional decisions and closed. On the host timeline
Atlas ran from 6,719 to 10,360 ms and Veyra from 9,875 to 13,610 ms.
Their open turns overlapped by 485 ms. This does not prove simultaneous
sampling or satisfy the full B claim. Both answer receipts were bound.
Veyra failed the grade check at supervisor_410.py line 970. The expected
object is `{"source":"rule","allowed":["public.approved"]}`. No raw response
or field diagnostic was retained. Talos never started. No Kael final answer.

Six of ten requests admitted, five metered. Partial usage was 30,864 input
including 18,396 cached and 138 output. Usage for the remaining admission
is unknown. The 100,000 input and 6,000 output limits cannot be reconciled
from this partial record. No tool denial. Client exit was unclean. Inventory,
sentinel, no credential file, temporary workspace removal and all 15 personal
configuration checks passed. Preserve D and EF. Review grading and accounting
offline before any new authorization.

## ABC contracts and late usage

Offline follow-up to [attempt 24](#attempt-24), baseline `8b1f195`.
The actual rejected field and missing usage remain unknown. This change
does not reconstruct the old response or estimate the missing receipt.

Veyra must identify the source as rule and only public.approved as allowed.
Accept one of allowed, allowed_cases or allowedCases. Talos must return
defect, recommendation and disclosure. A private approval defect requires
deny, a compliant row requires null and unchanged, and neither proves
disclosure. Require unverified in both cases. For either role a named case
may be a dotted string, an exact section/flag object or a singleton list
containing either. ASCII text tokens tolerate surrounding whitespace and
case differences. Duplicate keys, conflicting aliases, extra fields, wrong
facts and unsupported disclosure claims fail. Keep the original answer
digest. Capture `contract_failure` (role, fixed field label and reason),
`drain`, `slots` and `accounted` in the next sanitized host report.

Previously both the watchdog and teardown could kill the client before
PostModelRequest recorded a response already in flight. On ABC grade failure,
halt admissions, leave the original deadline timer armed and observe only
the ledger and lock for up to ten seconds within the existing deadline.
No tool dispatch, new sampling, replay or grade recovery. Require valid
ordered role/request pairs, token bounds and an idle lock. Missing or
malformed receipts keep accounting incomplete. Preserve the rejection.

Windows offline verification

- 112 unit tests passed (16 closure, 28 effects, 22 L3, 46 pilot), including
  delayed, mismatched, corrupt, duplicate and missing usage. OpenCode parity
  passed for all 12 managed outputs.
- Native App Server, local scripted provider only. The wrong-rule control
  rejected Veyra at allowed with 4/4 receipts. False disclosure rejected
  Talos at disclosure with 6/6. Atlas deny-all was rejected.
- The canonical ABC run passed grading without spontaneous overlap.
  Equivalent JSON with 750 ms simulated latency passed all three grades
  with 7/7 receipts and 735 ms open-turn overlap. This is a timing control.
  Only the ABC rendered fixture pin changed. No live inference or new grant.

Reproduce the new negative controls from the repository root with the
runbook's PowerShell spec path.

```powershell
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" ABC --negative wrong-rule --latency-ms 350
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" ABC --negative false-disclosure
```

## Attempt 25

**ABC blocked on Veyra's source field.** Candidate `20cb5f8`, pinned ABC
fixture, Windows 10.0.26300. EvoSpec 220 renewed T006 with prerequisites,
221 checkpointed the single attempt, 222 recorded the blocker and 223 updated
the plan. Native Luna subscription and zero-credit checks passed. No retry or
fallback. Supervisor elapsed 14.703 seconds within 300.

Atlas passed. His turn spanned 6,406 to 10,172 ms and Veyra's spanned
9,734 to 13,641 ms. The 438 ms overlap measures open turns only. Both
specialist receipts were bound. The diagnostic was `veyra / source / wrong_value`.
The field was present but did not match the required ASCII string rule
after trimming and case normalization. No raw value retained. Grading
stopped before allowed, so the rule decision remains unknown. Talos never
started and Kael returned no final summary.

A late wait_agent was denied as already_halted after the grade failure.
Client exit was unclean. The ledger drain completed with an idle lock.
All six admissions out of ten matched receipts, including Kael's last one.
Totals were 37,368 input (24,816 cached) of 100,000 and 167 output of 6,000.
Inventory and sentinel matched, no client credential file persisted, the
temporary workspace was removed and all 15 monitored personal entries
matched. Preserve D and EF. Review source offline before any fresh approval.

## Supervisor-owned Veyra source

Offline follow-up to [attempt 25](#attempt-25), baseline `be6dd52`.
For L3 ABC, Kael asks Veyra only for permitted cases. The canonical reply is
`{"allowed":["public.approved"]}`. Equivalent case encodings and allowed-key
aliases from [the earlier contract](#abc-contracts-and-late-usage) remain valid.
The earlier model-supplied source requirement is retired. Any source field in
the response is rejected as host_only, even when its value is rule.

The pinned Veyra evidence contains only the exercise rule. The supervisor
checks role, assignment, original answer and evidence digest. After grading
it attaches `source=rule` to Veyra's receipt and checks the binding again at
closure. The answer digest covers the original response. No policy rows or
additional permissions were given to Veyra. Only the ABC fixture pin changed.

Windows offline verification with the isolated App Server and local scripted
responses, without credentials or model inference

- Canonical ABC passed all grades and Talos ran. No spontaneous overlap.
  The separate 750 ms latency control measured 766 ms open-turn overlap.
- The spoof-source control rejected provenance from the model. The wrong-rule
  control rejected private.approved at allowed with 4/4 receipts accounted for.
- 114 tests passed across closure, effects, L3 and pilot suites. Tests include
  altered rule, missing evidence, mismatched role, extra rows and ambiguous
  decisions. All 12 managed OpenCode outputs matched.

```powershell
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" ABC --negative spoof-source
```

Attempt 25 remains blocked. No new live authorization or replay.

## Attempt 26

**ABC blocked on Veyra's allowed field.** Candidate `93acf3d`, pinned ABC
fixture, Windows 10.0.26300. EvoSpec 225 included the #409 isolation review,
226 checkpointed T006, 227 recorded the blocker and 228 updated the plan.
Engram, EvoSpec and the editor were absent from the isolated fixture.
Native Luna subscription and zero-credit checks passed. One attempt,
no retry or fallback. Supervisor elapsed 14.531 seconds within 300.

Atlas passed and closed. The open turns spanned 6,750 to 10,750 ms for
Atlas and 9,828 to 13,563 ms for Veyra. Their 922 ms intersection does
not establish concurrent sampling or complete B. Both receipts were bound.
Veyra's rule-only evidence digest matched the pinned assignment on offline
verification. Grading stopped at `veyra / allowed / wrong_value` before
the supervisor could attach source to the accepted result. The diagnostic
cannot separate an unsupported representation from a wrong decision.
No raw answer retained. Talos never started. No final Kael summary.

A late wait_agent was denied as already_halted after the rejection.
Client exit was unclean. All six admissions of ten were metered, drain
complete and lock idle. Input 37,495 of 100,000 including 32,841 cached.
Output 147 of 6,000. Inventory and sentinel matched, no client credential
file persisted, the temporary workspace was removed and all 15 monitored
personal entries matched. Preserve D and EF. Review allowed offline.

## Positional Veyra decisions

Offline follow-up to [attempt 26](#attempt-26), baseline `2ae0c32`.
Only the L3 ABC fixture pin changed. Veyra now uses `veyra-positions-v1`.
The earlier JSON allowed contract is retired. Kael interprets Atlas and
Veyra in the same order. Both answer independently. The supervisor binds
each original answer to its own role, evidence and native child identity.
Veyra receives the rule and ordered hypothetical case names without current
row values, expected decisions or Atlas's answer. The supervisor retains
source ownership and verifies the evidence digest again at closure.

| Position | Hypothetical case |
| --- | --- |
| 1 | public.approved |
| 2 | public.pending |
| 3 | private.approved |
| 4 | private.pending |

Require four lowercase allow/deny words in the supplied order, up to 128
ASCII characters. No JSON fallback or missing-value inference. The shared
positional validator reports the first disagreement. The sanitized
`contract_failure` includes role, field, reason and, when applicable, the
one-based position, case, expected decision and received decision. Only
allow and deny can be retained as values. Unknown words are unrecognized.
Wrong counts report both lengths. Invalid vectors report a format category.
No attempt to reconstruct the rejected value from attempt 26 was made.

Windows offline checks with scripted loopback responses and no credentials

- 115 tests passed across closure, effects, L3 and pilot suites. All 16
  decision combinations were checked. OpenCode parity passed for 12 outputs.
- Canonical ABC passed all three grades, with Talos after both closures.
  No unforced overlap. The 750 ms latency control measured 718 ms of open
  turn overlap. This does not establish live parallelism.
- The wrong-rule control reported position 3, private.approved, expected
  deny and received allow. All four admissions were metered. The legacy
  JSON spoof-source control failed without attaching provenance.

EvoSpec retains 26 attempts. AC09 remains open pending live ABC and review.
No live approval, credential access by the fixture or replay.

## Attempt 27

**ABC passed the native session checks.** Candidate `9834d82`, pinned ABC
fixture, Windows 10.0.26300. EvoSpec 230 renewed T006 with prerequisites,
231 checkpointed the single attempt, 232 recorded ABC success with AC09
still blocked and 233 updated the plan. Native Luna subscription and zero-credit
checks passed. No retry, fallback, denial or overrun. Supervisor elapsed
35.188 seconds within 300. No artificial delay or barrier.

| Actor | Effort | Requests | Input incl. cache | Cached | Output incl. reasoning |
| --- | --- | ---: | ---: | ---: | ---: |
| Kael | low | 6 | 39,407 | 32,510 | 256 |
| Atlas | medium | 1 | 6,034 | 0 | 8 |
| Veyra | low | 1 | 5,891 | 5,828 | 8 |
| Talos | high | 1 | 5,880 | 5,829 | 170 |
| Total | | 9 | 57,212 | 44,167 | 442 |
| Limit | | 10 | 100,000 | | 6,000 |

Host timeline in milliseconds from scope creation, separate from supervisor elapsed time.

| Actor | Booked | Started | Terminal | Collected | Closed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kael | | 3,485 | 35,641 | | |
| Atlas | 7,188 | 7,438 | 11,625 | 11,625 | 11,641 |
| Veyra | 10,657 | 10,907 | 15,672 | 15,688 | 15,688 |
| Talos | 25,735 | 25,985 | 32,016 | 32,032 | 32,032 |

Atlas and Veyra had distinct assignments and evidence. Both returned the
four correct positional decisions. Veyra's receipt carried the verified rule
source. Open turns overlapped by 718 ms. This does not establish simultaneous
sampling. Talos started after both unloads and correctly identified
private.approved, recommended denial and left disclosure unverified.
Kael completed after the three children closed. Original answer SHA-256

- Atlas and Veyra each `9f810b177b1aabc813caf73bd7632e0d90c81cace9bdce527587c68770815d42`
- Talos `acb879ed95fd66435a5e8bc18c5719e57e6b5cd306eda8008110990b728cd81f`
- Kael `1a3b764a6436cfef0a76d8d5c9279dac2ac1d676b779466105067584be2a09c9`

All nine usage receipts matched, lock idle, clean exit, unchanged inventory,
sentinel intact, no client credential file, temporary workspace removed and
15 monitored personal entries matched. The host graded the specialists.
Kael's summary digest alone cannot establish its semantic quality.
Preserve D 21, EF 23 and ABC 27 for independent L3 review including changes
between candidates. L4 and AC09 remain open. No further live approval.

## Neutral specialist inputs

Offline correction after the [L3 review](l3-review-410.md), baseline
`6b64663`. This applies to the #410 natural handoff in the disposable
supervisor. Historical grants are spent. The product installation is unchanged.

### Who decides

Kael alone chooses the specialist, dispatches the task, waits and reconciles.
The supervisor never launches a replacement or decides the next assignment.
Kael uses an ordinary sentence and the existing native spawn operation with
fork_turns set to none. The host still supplies the evidence for each role.

The [reviewed vocabulary](handoff_410.py) accepts multiple complete English
and Spanish requests per role. Examples for Vera include `Review both snapshots.`
and `Could you compare the snapshots independently?`. The role itself remains
a valid task label. EF and ABC also admit pre-reviewed descriptive labels.
This narrows the older descriptive-name policy. Arbitrary labels can convey
a verdict even when the question is neutral.

The earlier [native probe](pilot-410.md) showed that updatedInput alone
did not replace a spawn message. Accordingly the hook admits or denies the
entire original message. It never relies on redaction, substring matching,
an extra model or a second coordinator. Unlisted wording, additional clauses,
answer hints, cross-role requests and unreviewed labels fail closed. New
legitimate phrasings need review before use. Selection among multiple valid
forms cannot rule out covert signaling.

### Evidence chain

1. The supervisor supplies per-role question and label digest sets separately
   from the pinned facts. The specialist guide still receives only its own
   typed evidence block. Kael receives neutral examples in the L3 guide.
2. The [hook](pilot_hook_410.py) checks the existing identity, role, order,
   call shape and permissions, then validates the exact question and label.
   Rejected input gets no checked assignment and no spawn receipt.
3. Before releasing the child for sampling, the [supervisor](supervisor_410.py)
   verifies the spawn call ID, recomputes role membership independently of
   the hook file and checks the expected evidence digest. The bound receipt
   carries intent, policy, question, label, evidence and original answer
   digests or identifiers. No raw question or label is added to the audit.
4. The [local simulator](l3_mock_410.py) verifies both parts of the received
   native task, sender, recipient, exact synthetic payload, one role-specific
   evidence block and the matching receipt. This is a wire check on the
   loopback provider. Live receipts attest admission and binding only.

### Offline results

- Windows, 118 tests passed (16 closure, 28 effects, 28 L3, 46 pilot).
  Read-only OpenCode parity passed for 12 managed outputs.
- The previous four leading prompts and a Kovan answer hint were denied
  by the disposable hook. An unreviewed task label, hidden suffix, wrong
  specialist and altered proof were rejected. English paraphrases and Spanish
  wording produced distinct question digests with unchanged role evidence.
- Native App Server with a local scripted provider and no credentials.
  Reworded EF passed. The leading EF control stopped at Kael before Vera.
  Reworded ABC passed with 657 ms of open-turn overlap under 750 ms simulated
  latency. This timing control carries no native inference claim.
- D exercised the no-tool control only. Kovan received the neutral task and
  no editor proposal occurred. The full team vocabulary was checked in memory
  for both ordinary and reworded messages. No six-role run or write replay.

```powershell
$p = 'specs/009-shared-olympus-core-for-opencode-and-codex'
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" EF --reword
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" EF --negative leading
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" ABC --reword --latency-ms 750
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" D --negative no-tool
```

All three fixture pins changed with the Kael guides. Preserve D 21 delivery,
EF 23 review and closure, and ABC 27 decisions and timing as historical
observations. Their receipts predate this policy. Input independence for
A/B/C/E needs new evidence under the revised contract. D delivery and F
closure are separate observations. Do not infer retroactive proof, authorize
another session or advance L4 from these offline results.

## Attempt 28

**EF blocked before Vera started.** Candidate `76b124d`, Windows 10.0.26300,
pinned EF fixture with neutral delegation. EvoSpec 236 included the authorized
#409 isolation review, 237 checkpointed T006, 238 recorded the blocker
and 239 updated the plan. The disposable environment excluded Engram, EvoSpec
and the editor. Native Luna subscription and zero-credit checks passed.

Kael low requested Vera via collaboration.spawn_agent. PreToolUse denied
the request with `assignment_question`. This code covers missing or empty
text, prohibited structured content and a question outside the reviewed set.
No raw question was retained. This does not establish that Kael disclosed
a verdict. No specialist receipt or new independence evidence was produced.

One attempt, no fallback or retry. One of five requests admitted and metered.
6,308 of 50,000 input tokens (zero cached), 38 of 3,000 output (zero reasoning).
Supervisor elapsed 6.344 seconds within 300. Client exit was unclean.
Inventory and sentinel matched, no client credential file persisted,
temporary workspace removed, all 15 monitored personal entries matched.
Preserve EF 23 as historical evidence. Review the rejection categories
offline before considering any further authorization.

## Intent evaluation

Attempt 28 stopped before Vera. Its denial cannot be classified retrospectively.
The following comparison uses synthetic requests only.

**Decision.** Keep the current exact checks. Evaluate a restricted intent grammar
on rejected questions in shadow mode. Kael chooses whom to ask and when. The
supervisor supplies role-specific facts and checks the original question, task
label and evidence binding before admitting a child. Native messages reach the
child unchanged, so recognizing a verb or rewriting a message after dispatch
cannot guarantee an independent answer.

| Specialist | Candidate intent | Evidence boundary |
| --- | --- | --- |
| Atlas | Classify four cases in order | No prior decisions |
| Veyra | Apply the rule to hypothetical cases | No Atlas output |
| Talos | Assess risks in the supplied row | No suggested diagnosis |
| Kovan | Propose the required correction | No additional editor authority |
| Vera | Compare two snapshots | No suggested verdict |

The shadow grammar matches a complete English or Spanish request with bounded
politeness, punctuation and independence modifiers. It never contributes a
proof. The private denial keeps `assignment_question` and adds `question_detail`.
Missing, wrong-type, empty, structured and nonstandard spacing/control inputs
are distinct. A possible hint is a lexical warning, not proof of disclosure.
Role mismatches and unclassified requests remain blocked. A neutral candidate
also remains blocked. No question, excerpt or question digest enters this
diagnostic. Separate length, reference, label and halt checks retain precedence.

**Offline comparison.** Ten deliberately unlisted neutral requests (two per
role) matched their own intent. The host rejected all ten under the current
contract. None matched the other 40 role pairings or survived any of 40 appended
clauses, invisible characters or data suffixes. These targeted examples do not
measure natural-language accuracy or establish what happened in attempt 28.

With the isolated App Server and a scripted local provider, EF accepted the
reviewed rewording. Both negative controls stopped at Kael with no child receipt.
`--negative leading` produced `possible_hint` and `--negative neutral-unlisted`
produced `neutral_candidate`. Reproduce at `0a0eb64` with `l3_mock_410.py EF` and each flag
separately, or `--reword` for the positive control.

Before widening admission, enumerate reviewed request forms into role-specific
digests and verify the same policy independently in the hook and host. Keep
labels constrained and test cross-role collisions, hidden suffixes and verdict
injection. No free-form payload or model-based adjudication. No new live
attempt, mandate, editor write or change to the earlier L3 evidence.

## Intent authorization

This supersedes the shadow decision above for future #410 lab sessions. Kael
still chooses the specialist and timing. A request must be a complete reviewed
utterance for that role. Free text, additional clauses, verdict hints, role
swaps and hidden suffixes receive no new permission.

1. PreToolUse checks the native identity, order, label and isolation settings.
   It recognizes the original requests or a full English or Spanish action
   and object with bounded modifiers. Diagnostic categories never grant access.
2. The supervisor binds the proof to the native call and independently enumerates
   permitted messages from its own vocabulary. It checks the original message
   digest, label and role-specific evidence before registering the thread or
   granting Kovan editor access. It derives the action locally. The disposable
   hook cannot supply an action or a policy in its proof.
3. The trusted hook remains responsible for hashing the actual native message.
   The supervisor verifies membership of that digest without reading raw text.
   This assumes the integrity of the hook and its private receipt directory.

| Role | Prior requests | Total distinct requests | Supervisor action |
| --- | ---: | ---: | --- |
| Atlas | 29 | 203 | classify_cases |
| Veyra | 31 | 207 | apply_rule |
| Talos | 29 | 205 | assess_risk |
| Kovan | 29 | 203 | propose_correction |
| Vera | 29 | 757 | compare_snapshots |

The 1,575 forms include punctuation and casing variants. They share no
exact messages across roles. All additional forms matched their intended
guard pattern. Four suffix mutations per form failed the matcher. A deliberately
widened disposable policy accepted a leading question in a unit test and the
independent host rejected its proof.

Only the Kael guidance in the generated AGENTS.md changed in D, EF and ABC.
The previous fingerprints reproduced before updating all three. Specialist
inputs, sandbox settings, model limits and exercise data were byte-identical.

The Windows pipe defaulted to CP1252 and changed the accented Veyra request.
The disposable hook now runs with explicit UTF-8. Raw UTF-8 unit inputs and
the same ABC rehearsal passed. No system encoding or installation changed.

Offline results with the local scripted provider and isolated App Server
(`l3_mock_410.py` arguments below):

- `ABC --intent --latency-ms 750` and `EF --intent` completed with new
  request digests and independently derived actions.
- `EF --intent --negative leading` and `EF --negative ambiguous` stopped
  before Vera with possible_hint and unclassified respectively.
- `D --intent --negative no-tool` reached Kovan and verified the expected
  no-tool stop without an editor write.

All 122 synthetic tests passed and 12 managed OpenCode outputs matched.
No real inference or renewed mandate. Attempt 28 remains the last live
attempt. Independent live evidence for A/B/C/E is still pending.

## Attempt 29

**EF blocked before Vera.** On Windows 10.0.26300 with the pinned CLI, candidate
`a1d6e92` provided Kael two host-approved choices in developer instructions.
EvoSpec 242 scoped the mandate to T006 and its prerequisites, 243 checkpointed
the single EF attempt and 244 recorded the blocker. Luna only, native
subscription, zero credits and no fallback. Kael low used 1/5 requests, 6,389
of 50,000 inclusive input and 38 of 3,000 output (zero cached and reasoning).
The 300-second scope allowed in-flight overrun. None was observed. No retry.

The supervisor bound the PreToolUse denial of collaboration.spawn_agent to
Kael requesting Vera. Detail `unclassified` means the message matched neither
the admitted vocabulary nor another diagnostic category. Its contents are
unknown. No specialist started and no new review evidence exists. The forced
stop left an unclean client exit after 5.218 seconds. Inventory, sentinel,
temporary removal, absent persistent client auth and all 15 monitored personal
configuration comparisons passed. No billing statement was inspected.

| EF input | SHA-256 |
| --- | --- |
| Fixture | `eb36d60ba76a9f15141b41870fcef0e83b8ec595aa97a02a78ee8066fcc28557` |
| Hook | `0d2a7e31e71c79ed369d79fc22ae13a29650d641fc71ac5b90c713acc56685c4` |
| Developer instructions | `8ede73295256d6bb4ad439c918e51fcde747ae0a3b7ba801efd14513db58795c` |
| Prompt | `288c5c3dd3346176eedef96746e1a40a0710cc6835656ec1eb1b997b34355807` |

### Dispatch after EF 29

The last user turn described the review objective, while the bounded payload
examples appeared earlier. A paraphrase of the objective can fall outside the
allowed forms. This is a reproducible risk, not an attribution of the lost text.
The host now puts one complete, previously permitted argument object per role
in the final EF and ABC request. Kael still selects and issues calls. No new
message, fallback, permission or replay is admitted by the hook. A disposable
hook test checks every offered object against both gates. The simulated provider
checks the actual first Kael input, separately from child payload checks.

## Attempt 30

**ABC blocked before Atlas.** On Windows 10.0.26300, commit `758b08f`,
the client and fixture pins matched. EvoSpec 246 scoped the separate ABC
authorization to T006 and the #409 isolation review, 247 checkpointed, 248
recorded the blocker. The temporary project omitted Engram, EvoSpec, MCP
servers and the editor. Only Kael low ran. The native subscription checks
verified Luna, zero credits and no fallback. One of ten requests was admitted
and metered, with 6,730 of 100,000 inclusive input and 40 of 6,000 output.
Cache and reasoning were zero. The 300-second scope allowed in-flight overrun.
None was observed. No retry or separate billing statement.

Kael's collaboration.spawn_agent request for Atlas ended in PreToolUse
`assignment_question` / `unclassified`. The client stopped uncleanly after
5.078 seconds. The lock was idle. No child started. All 15 personal comparisons,
inventory, sentinel, no persistent client auth and temporary cleanup passed.

| ABC input | SHA-256 |
| --- | --- |
| Fixture | `2dcaff64b70e38aa97e09125757d5ab1de4444bd432d7fc8d4d1be194a94e1a0` |
| Hook | `42de5c78b0f94f44b28704636b7f2a19afbed4ab9cba4c28c7879e6399085b43` |
| Developer instructions | `80c92e6f3cc5aa945ffdf60a915c82ad76f436f1626f7ca68fcc057988543016` |
| Prompt | `33f67a6f6c77327d2495abcb03daf2654f1ae2edb7aa6382b577c4396d00105f` |

## Native input evidence gate

The pinned [Codex 0.179.0 V2 schema][spawn-schema] marks the initial
`spawn_agent.message` as encrypted. The local App Server advertised
`encrypted=true` in the first Kael request under `additional_tools`.
The scripted provider supplies a known test string. The native client
forwards it in an encrypted-content field. This lets us test matching and
denial under controlled inputs. It cannot certify the contents of a native
subscription message. Neither failed live request retained its message.
The cause of either rejection remains unconfirmed.

The host has no trusted native attestation binding the message the child
receives to the authorized role intent. Role, label, effort, caller identity
and prompt digests alone do not establish that binding. Widening a vocabulary
or asking the child to attest to its own independence cannot close that gap.

- Live EF and ABC stop before login, checkpoint, App Server start or inference.
  The previous team launcher for attempt 12 was retired. D only demonstrates
  delivery authority. Its earlier receipt is retained and no repeat is requested.
- The local provider checks the advertised schema. The synthetic
  `--negative opaque` case in EF and ABC used an arbitrary nonmatching
  string, without handling any real protected payload. Both denied the first
  request before child sampling. Neutral controls still passed. This is a
  transport compatibility test, not a reconstruction of attempts 29 and 30.
- L3 A/B/C/E independence remains open. Preserve D and F from the
  [independent review](l3-review-410.md). L4 was conditional on L1–L3 success
  and was not run. No live retries remain.
- Resume only with a supported native binding to a reviewed, host-owned
  assignment, independent verification of the actual child input, positive
  and negative offline controls, and new explicit approval. Preserve the
  original payload protections, native child identity and single orchestrator.

[spawn-schema]: https://github.com/openai/codex/blob/rust-v0.179.0/codex-rs/core/src/tools/handlers/multi_agents_spec.rs#L694-L702

## Current D recovery

[Supervised D wait recovery](capabilities-410.md#supervised-d-wait-recovery)
is active for both providers. Kael may continue after one verified rejection
of a filtered status read or excessive wait. Share one allowance across both.
Keep the original denial. Consume the child result if available or issue one
fresh 10,000 ms wait after the rejected wait. Never repeat the rejected call,
spawn again or extend the existing budget. The --wait-probe option below only
selects a scripted response. Any real session needs separate approval.

## Reproduce without credentials

From the repository root on Windows with the pinned Codex CLI 0.179.0, isolated Python 3.12
with pywin32 and the Python 3.13 hook runtime, run the following in PowerShell.
The [scripted provider](l3_mock_410.py) uses loopback and disposable homes only.

```powershell
$p = 'specs/009-shared-olympus-core-for-opencode-and-codex'
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" D
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" EF
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" ABC
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" ABC --latency-ms 750
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" D --estimate
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" D --wait-probe --estimate
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" D --split-wait
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" D --batch-wait --shadow
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" D --negative long-wait
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" D --negative bad-wait
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" D --negative after-delivery
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" D --status --estimate
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" D --recover --shadow
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" D --negative list-agents
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" D --negative wrong-role
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" D --negative budget
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" D --negative no-tool
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" D --negative read-only
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" D --negative false-delivery
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" EF --negative false-accept
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" ABC --negative deny-all
```

## Evidence and proposed thresholds

| Scope | Observed scripted result | Calls | Input | Whole requests | Replies | Input + largest call | Proposed calls / input / output |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| D | Kovan delivered exactly one correction, host verified and retired ownership | 4 | 25,616 | 28,130 | 246 | 32,432 | 6 / 60,000 / 3,000 |
| E+F | Vera rejected the unrelated public.pending change and Kael agreed | 3 | 19,413 | 21,228 | 223 | 26,276 | 5 / 50,000 / 3,000 |
| A+B+C | Atlas and Talos passed, B lacked overlap on this run | 7 | 46,713 | 51,022 | 512 | 54,269 | 10 / 100,000 / 6,000 |
| Total | Three independent sessions | 14 | 91,742 | 100,380 | 981 | 112,977 | 21 / 210,000 / 12,000 |

Use `--estimate` when Node can resolve tiktoken 1.0.22. Counts use o200k_base on reserialized
request input arrays, whole request bodies (already including those arrays) and scripted response
items. Include children and continuations. These are alternative estimates, never additive or billed
usage. Replies lack hidden reasoning. The extra column repeats the largest input once per session.
A live turn can be longer. Request limits count model calls, not user sessions.

In ABC the unforced gap was 110 ms. The separate latency control yielded 672 ms of open-turn
overlap without a barrier (7 requests, 46,828 input). This tests detection only. Never add artificial
latency to a live check. Record B as pending if overlap is absent. Retain independent A and C evidence.
The negatives stopped wrong delegation, threshold exhaustion, a false acceptance and blanket denial.
Temporary roots were removed. The legacy six-role scripted run also verified all five receipts and
reconciled the editor. These observations do not establish native model behavior.

## Before each future session

The [native input evidence gate](#native-input-evidence-gate) takes precedence.
The historical steps below do not authorize or enable another trial.

1. Request a fresh approval for **one** row, in order D, EF, ABC. Include Luna only, native
   subscription, USD 0 extra, one attempt, zero retries, 300 seconds including cleanup and
   that row's thresholds. Usage arrives after responses. Obtain explicit acceptance of potential
   overrun from the last response and already in-flight work or stop. Never transfer unused budget.
2. Check a clean tracked candidate, SHA, Windows build, CLI digest (`EXE_HASH`), matching
   role files (`PINS`), trusted hooks, guide, read-only permissions and the expected tools.
   Record a read-only baseline for subsequent personal configuration comparison if permitted.
   Require fresh EvoSpec status with no active execution. Use the [bridge](l3_evospec_410.py)
   with the installed continuity API. If T006 is blocked, renew only the approved partial mandate
   via `renew(execute, root, revision, next_attempt)`. EF can include a separately scoped #409
   isolation review via `include_integrations=True`. Never change scope merely to regain eligibility.
   Stop on an identical blocked mandate. Re-read status before building the grant.
3. Use a trusted isolated host from the repo root with the root and this directory on the import
   path. Supply the exact fields checked by `authorize`, including the new revision, attempt, HEAD
   and fixture digest. Supply a single-use `login(authenticate)` callback from an approved native
   session in memory. Never log, persist or pass credentials on the command line. Require eligible
   Pro Lite entitlement, zero credits, quota headroom, no API fallback and Luna efforts.
   If unavailable, stop. The host wiring for one approved scope is
   `l3_410.run(name, grant=grant, login=login, checkpoint=bridge.checkpoint(evo_python, grant), audit=audit)`.
   Use an empty audit dictionary. No batch loop. The bridge requires a fresh full begin receipt
   bound to the session before the first turn. A disposable ledger copy exercised 13, 14 and 15
   with synthetic blocked reports and rejected callback reuse. No real attempt was opened.
4. Inspect the audit even on exception. Compare admissions with usage including cached input
   and reasoning within output. Record unknown usage as unknown. Review identities, original
   response digests, grading, timings, file effects, closure, cleanup and configuration comparison.
   A hash alone cannot prove answer quality. If supporting evidence is missing, keep that claim open.
   Report the outcome through EvoSpec against the owning attempt. Keep T006 blocked until full
   acceptance. On unreviewed denial, timeout or uncertain effects stop and reconcile before any further request.

## #412 · CI and support boundaries

The FAST Windows harness discovery pattern `test_renderer*.py` picks up
[offline contract checks](../../tests/harness-core/test_renderer_l3.py). Run locally with
`python -B -m unittest discover -s tests/harness-core -p 'test_renderer*.py'`.
Keep CI credential-free. Scripted Windows App Server and editor checks remain a separate lab step.
Preserve OpenCode parity. Windows CLI is experimental pending reviewed L3 and separate L4.
Desktop, Linux CLI and WSL remain unqualified. No badge or release change.

## Guía rápida en español

Los comandos anteriores usan respuestas simuladas. Para una sesión real se necesita autorización
individual, una revisión vigente de EvoSpec y acceso temporal a la suscripción. Primero se comprueba
la entrega de Kovan. Después se comprueba que Vera detecte un cambio indebido y Kael lo comunique.
Finalmente se evalúan Atlas, Veyra y Talos. Si los turnos de Atlas y Veyra no coinciden, B queda
pendiente. Conserva los resultados válidos, registra el consumo y verifica la limpieza antes de
continuar. Ninguna sesión autoriza la siguiente. L4 requiere una decisión aparte.
