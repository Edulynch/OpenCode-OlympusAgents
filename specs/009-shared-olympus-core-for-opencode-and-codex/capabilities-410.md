# #410 · Capability and effect policy for the isolated D supervisor

[Plan](plan.md) · [Attempt 16](l3-runbook-410.md#attempt-16) · [Qualification](qualification-410.md)

**Original research proposal.** See the [offline shadow results](#offline-shadow-comparison) below. Baseline `a3d73bd`, Feature 009, T006, AC09 blocked.
No changes to runtime permissions, shared Core, installed clients or historical evidence.
Windows Codex CLI 0.179.0, real App Server with scripted loopback responses. No live sampling.

## Decision

Keep Kael as the only orchestrator. The supervisor checks whether a specific actor may cause
a particular effect on a bound target at this point in the session. It never chooses a child,
repairs a request, replays a call or decides the task outcome for Kael.

Keep a small versioned registry of exact native names and argument schemas. Resolve the raw
event against that registry before considering authority. A diagnostic alias, role string,
tool description, model statement or matching name fragment cannot grant a capability.
A tool with unknown effects still stops the session. This would also stop attempt 16.
The retained evidence does not establish its tool or prove it was harmless.

## Observed offline

1. We inspected both developer catalogs and the actual hook sequence in a disposable copy.
   The D status path completed with six model requests and one verified delivery. The sequence
   was Kael spawn, Kael list pre-check, Kovan proposal pre-check, Kael list post-check,
   Kael wait. These hook observations do **not** establish that a write preceded validation.
   They show that the two operations can overlap. A parent-only next-request check leaves
   a separate editor admission question.
2. In a second disposable copy we removed the generic `functionsexec` exception for Kovan.
   Direct `olympus_policy.set_flag` still reached the isolated editor. The four-request
   scripted path verified the effect, closed Kovan and retired the grant. A scripted call
   demonstrates routing. It does not prove a live model will choose that route.
3. In a third temporary copy we kept the structured denial of a filtered list request
   before spawn, suppressing only the immediate global halt for that argument error.
   The next Kael input contained the denial code and no agent statuses. The script stopped
   with FAIL TOOLS. Two calls were metered, no child spawned, neither status marker was
   set, inventory and sentinel matched and the disposable root was removed. The final
   no-denials check still rejected the run. This establishes transport feasibility only.
4. On the unchanged baseline 117 renderer tests, Core qualification and the read-only
   OpenCode parity check passed. Temporary variants were discarded.

### Eleven synthetic PreToolUse events

The isolated hook received synthetic identities and no executable tool was invoked in this
matrix. Passing the hook alone conveys no editor authority. The native client can also
reject malformed arguments before a hook runs.

| Actor and request | Current hook | Proposed treatment |
| --- | --- | --- |
| Kael wait_agent with defaults | Pass | Wait for the bound batch within the remaining deadline |
| Kael wait_agent at 3,600,000 ms | Pass | Reject an excessive delay before execution |
| Kael wait_agent with an extra field | Pass | Reject the unsupported schema |
| Kael functions.wait with terminate | Halt | Halt, it affects an execution cell |
| Kael functions.exec | Halt | Halt, arbitrary execution is outside D |
| Kael set_flag | Halt | Halt, the parent has no proposal authority |
| Kovan functions.exec | Pass | Halt, use the typed proposal exclusively |
| Kovan set_flag with only value=true | Pass | Reject before dispatch and retain independent editor checks |
| Kovan list_agents | Halt | Halt, specialist has no roster access |
| Kael list_agent_models | Halt | Keep unavailable, D pins the model and forbids discovery |
| Kael unmapped name | Halt | Halt and retain a sanitized fingerprint |

See the [hook](pilot_hook_410.py), [supervisor](supervisor_410.py),
[diagnostics](../../olympus/harnesses/codex/pilot_guard.py) and
[editor gate](../../olympus/harnesses/codex/kovan.py).

## Proposed effect boundaries

| Capability | Preconditions | Evidence required |
| --- | --- | --- |
| Start Kovan | Kael root, fresh D grant, no prior spawn, approved assignment and fixed model | One native spawn ID, child and turn bound to root, session, candidate and provider |
| Wait | Kael only, pending spawn or outstanding child result, no unrelated cell | Empty object or timeout_ms only. Check the native 10 s minimum and 30 s default against remaining time and cleanup reserve. Recheck state on wake |
| Read status | Kael only, once, empty object, active bound Kovan | Existing exclusive claim and correlated response containing only expected names and states |
| Propose | Bound Kovan only, exact assigned section, flag and Boolean, no path or commands | Check typed delta twice, at admission and inside the host editor. Never infer success from a tool call |
| Commit and verify | Isolated Windows editor only, live single-use grant, unchanged file identity and baseline | Exact target digest, unchanged unrelated inventory and sentinel, terminal receipt, ownership retired |
| Stop and close | Host only | Preserve uncertain ownership, prevent retries, reconcile usage and effects, unload children and verify cleanup |

Serialize status admission and editor reservation in the host. A pending status check must
resolve before granting a write. Once reservation starts, close the status window.
If the host cannot check the result before the deadline, stop without dispatch. Do not
hold the event pump while waiting for a post-hook. Check identity and grant again after
the wait. A late halt after reservation requires reconciliation, never a replacement grant.

## Recovery boundary and budget

Separate rejection of an operation from permission to continue the session. Begin with
shadow decisions only. A possible future recoverable case is **one** recognized, root-bound,
malformed read with no execution, no disclosure, no outstanding status check and no editor
reservation. Require a correlated denial and a verified unchanged state. Preserve the denial
record. A second error, unknown effect, identity mismatch, uncertain outcome, mutation,
permission change, cancellation or exhausted budget always stops the session.

The current D guide says to stop on denial. A future implementation would need a matching
guide, hook, supervisor verdict and audit contract. Continue only after a narrow host decision.
Never silently ignore the denial, count it as a successful read, or authorize the rejected
operation. The final report must distinguish a clean run from a recovered denial.

Count every model admission including continuations. Reserve enough calls for the remaining
work before offering recovery. Before spawn, the observed shortest clean path needs four
more calls. After spawn, allow for Kovan's proposal and confirmation plus Kael's wait and
summary where pending. The measured 4/5/6 paths leave 2/1/0 slots. Do not assume an extra
slot on the status path. Keep the six-call, 60,000 inclusive input, 3,000 inclusive output
and 300-second limits. Prior authorizations are spent.

## Original offline qualification plan

- Compare the proposed verdict to the current hook without changing actual admissions.
  Record only canonical operation, argument shape, binding status, effect, decision and stage.
- Replay concurrent status and editor reservation in both orders, malformed or missing
  post-check, stale session, duplicate proposal, forged parent, exhausted budget and timeout.
  Assert zero unauthorized writes and at most one verified delivery.
- Prove the optional denial path through cleanup with a simulated provider before considering
  any policy switch. Require an explicit fresh budget for any native model session.

## Offline shadow comparison

Baseline `926f53f` plus this change. Local Windows CLI 0.179.0 and a scripted loopback
provider. No native model calls or new EvoSpec attempt. The [observer](shadow_410.py)
is opt-in for disposable D only. The original hook, policy, editor and supervisor
retain authority. Real grants, login callbacks, remote endpoints and other scopes
are rejected in shadow mode.

### Reproduce

From the repository root, with the [D lab prerequisites](l3-runbook-410.md#reproduce-without-credentials),
run the following commands. The first requires Python only and never starts a client or editor.

```powershell
$p = 'specs/009-shared-olympus-core-for-opencode-and-codex'
python3.12 -I -B -X utf8 "$p/shadow_cases_410.py"
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" D --shadow
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" D --shadow --split-wait
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" D --shadow --status
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" D --shadow --negative list-agents
python3.12 -I -B -X utf8 "$p/l3_mock_410.py" D --shadow --negative wrong-role
```

The observer takes a bounded snapshot before invoking the unmodified hook on the same
input. It preserves stdout and exit behavior. Only sanitized classifications and control
flags are retained temporarily. Comparison runs after cleanup. The candidate receives
no grant, callback, client, actor ID, raw arguments or directory handle. The report
contains actor, binding check, operation, effect, input shape, stage and both decisions.
A hook pass means the event can proceed to subsequent checks. It never proves a write.
Use host receipts, inventory, cleanup and the isolated editor verdict separately.

### Paired comparison

The [matrix](shadow_cases_410.py) ran 28 isolated cases, each against the original hook
with and without observation. Structured output, denial reasons and compared marker
effects matched in all 28 pairs. The comparison excludes timestamps, generated denial
file names, instrumentation files and host acknowledgment markers.

| Active hook | Shadow | Cases | Interpretation |
| --- | --- | ---: | --- |
| Same | Same | 17 | Includes normal waits and proposals, malformed status results, stale identity and unknown operations |
| pass | stop | 9 | Long or invalid waits, generic child exec, two invalid proposals, duplicate proposal, status after reservation, expired deadline and exhausted continuation budget |
| pass | defer | 1 | A typed proposal arrived while the status result was pending |
| stop | deny-review | 1 | A filtered status read was denied with at least four slots remaining |

No denied operation became a pass. The historical attempt 16 remains unmapped. This
comparison cannot establish that its denial was avoidable. A proposed stop at the hook
can also move a downstream rejection earlier. It does not demonstrate an unauthorized
write in the original system.

### Native event sequences with simulated responses

| D run | Model requests | Active result | Shadow observations |
| --- | ---: | --- | --- |
| Combined wait | 4 | One verified delivery | All three tool events matched |
| Separate wait | 5 | One verified delivery | All three tool events matched |
| Status read | 6 | One verified delivery | Proposal observed during pending status. Post-check saw the writer lock in one of two runs |
| Status before spawn | 1 | Denied without delivery | Both stop |
| Wrong specialist | 1 | Denied without delivery | Both stop |

Both status rehearsals showed the same first divergence. The later post-check was
classified as pass before reservation in one run and stop after reservation in another.
The observer samples real markers without locking them. It does not simulate the state
that would have followed a different decision. A writer lock proves reservation only.
Timing and instrumentation can change event order. Do not count a later divergence as
an independent failure or use a single trace to claim enforcement.

### Recommendation

Keep the candidate observational. Enforce mutual exclusion between pending status
validation and writer reservation in a separate offline candidate before promotion.
A deferred proposal must be revalidated while its original binding and grant remain
valid. No second tool call or second grant. A missing result or expired deadline must
stop before editing. Keep the typed editor as the only writer.

The deny-review label grants no continuation. The shadow can flag remaining call
capacity, but a future host would still need to prove no disclosure, no effects,
no earlier recovery, sufficient tokens and time, and correlated denial before continuing.
The recovery path through cleanup has not been qualified. Retain the existing limits.

FAST Windows discovery includes [focused shadow tests](../../tests/harness-core/test_renderer_l3.py).
The complete matrix stays a separate offline command. Local validation passed 120
renderer tests, Core qualification and OpenCode parity. AC09 remains open.

### D status exclusion and controlled recovery

This supersedes the recommendation above for supervised D only. The historical
28-case comparison still uses the previous hook configuration. It reproduced
11 differences. The observer remains offline and has no authority.

[Arbitration](d_effects_410.py) uses exclusive creation in the disposable host
directory. A read holds the slot until the matching post-hook validates the exact
running pair. A single typed Kovan proposal waits up to eight seconds within the
session deadline. A writer that wins first closes the read window for good.
Dispatch and editor authorization both check the original call fingerprint.
The isolated editor still requires its own live identity, single grant and inventory.
A late read stops the session. It cannot undo a previously delivered edit.

Only an otherwise valid Kael status call with the sole path_prefix /root or
/root/kovan can enter review. The hook denies it before execution and retains
the denial. The host requires one blocked native hook completion with the
expected feedback, matching start, session, root, turn and call, untouched
inventory and sentinel, live unspent child, empty journal and no prior read.
No retry or renewed grant. Kael may wait and summarize after acknowledgment.
Unknown operations, including the unresolved attempt 16, remain ineligible.

The first rehearsal stopped with three admissions and only two receipts.
The host now drains events for up to eight seconds and excludes new admissions
while checking receipts. Allow only two Kael receipts, optionally followed by
one Kovan receipt. Require at least 30 seconds and reserve four or three calls
respectively at 8,000 input and 500 output tokens each. These are provisional
admission margins, not predictions. Keep six calls, 60,000 input, 3,000 output
and the five-minute ceiling. Scripted usage cannot prove real consumption.

[Process tests](../../tests/harness-core/test_renderer_effects.py) force both
orders, missing proof, replay, invalid proposals and insufficient reserves.
On Windows, the native App Server with scripted loopback responses completed
D in four calls, D with status in six and D with recovery in six. Each delivered
once and cleaned up. Recovery retained one bound denial without a status result.
The observer saw a deferred proposal during review. On a separate status trace it
predicted deferral before the post-hook released the slot, while the actual
proposal acquired it immediately. Sampling precedes acquisition. Other runs
observed real contention. Early status, wrong role and budget controls stopped.
No live inference, attempt increment or change to AC09 acceptance.
EF passed. ABC showed no overlap at baseline and 688 ms with 750 ms scripted latency.

### Native recovery coverage

**Hold the next D pilot.** Reviewed local candidate `a35e901` with Windows Codex
CLI 0.179.0. Only the in-memory scripted provider replies changed. The native App
Server, supervised D hooks, shadow observer and isolated editor ran unchanged.
No credentials, live inference, installation updates or new T006 attempt.
The cases below are selected controls, not a sample of model behavior.

The catalog supplied to the local provider allows an optional string path_prefix
without a trailing slash. It does not specify a canonical relative form. Native
wait_agent allows an optional numeric timeout_ms from 10,000 to 3,600,000 with
30,000 default. Neither schema accepts extra fields. A valid native timeout can
still exceed the remaining D session.

To reproduce, use [D rehearsal](l3_mock_410.py) in a disposable process. For the
first row use D with an empty wait object. For the others start from D --recover
--shadow and vary only the second Kael reply or the subsequent wait arguments.
For blocked cases inspect the audit after the supervisor stops. Keep failure
separate from the editor receipt. All temporary roots were removed.

| Scripted variation | Observed outcome |
| --- | --- |
| Spawn with default wait | Completed with one confirmed change |
| Replace /root with /root/kovan | Denied read, deferred proposal, verified recovery and one confirmed change |
| Relative kovan or null prefix, separately | Both stopped before delivery. No evidence either is a valid alias |
| Append wait_agent({}) to the filtered call in the same response | Both runs stopped before delivery. The wait was labeled status_repeat while review was pending |
| After recovery wait 3,600,000 ms | Active hook passed, shadow stopped. Child finished early and D completed. No hour-long delay observed |
| After recovery wait with only unknown=true | Both runs failed with a confirmed temporary change. Hook admitted the malformed wait twice |

In the instrumented extra-field replay, the sixth request saw a native unknown-field
error and the script issued the malformed wait again. The request limit stopped a
seventh admission. All six receipts matched. Kovan had one matched, verified and
spent grant. Inventory differed from baseline after delivery, the sentinel was
intact and no auth file persisted. This is a failed session with an effect, never
a reason to replay the edit. The observed ordering cannot prove that an earlier
wait check would prevent an already authorized delivery.

**Before reconsidering live D**

1. Enforce the wait schema, bound the delay by remaining time with cleanup reserve,
   and reject invalid waits before returning native argument errors to Kael.
2. Distinguish a same-response wait during review from a second status query.
   Test safe deferral with the event pump running, or explicitly stop with a
   distinct reason if the native client cannot complete review in that order.
3. Preserve a distinct failed-after-delivery outcome. Verify no retry, no second
   grant, exact final inventory and cleanup. Repeat these controls offline.
4. Keep the two exact filters and current budget. Shadow classifies any string
   prefix as filtered and checks slots only for recovery. It cannot authorize
   other prefixes. The real attempt 16 was unmapped, not a recognized filter.
   None of attempts 13–16 proves this exception would have resolved its blocker.

### D wait and failure controls

Baseline `a551e00` plus this change. Supersedes the three pending controls in
the preceding review for supervised D only. Windows Codex CLI 0.179.0, native
App Server and isolated editor with loopback scripted replies. No live sampling.

- Only the bound parent after spawn may wait. Accept an empty object or the sole
  integer timeout_ms from 10,000 through 3,600,000, default 30,000. Reject
  booleans, fractions, extra fields and waits that cannot leave six seconds
  inside the host deadline. This is an additional shutdown margin.
- For a filtered query then wait in one response, the wait hook can pause up to
  eight seconds while the host drains events and validates the denied operation.
  The acknowledgment is published by rename. Check its call fingerprint and
  remaining time before continuing. Missing proof, halt or timeout stops D.
  The denied read stays denied. The supervisor never resubmits it.
- After a spent grant, capture the matching journal fingerprint and verification
  result before removing the disposable root. A failed session with a verified
  editor dispatch, matching journal, exact target inventory and intact sentinel
  is failed_after_delivery. Otherwise a spent grant is effect_unconfirmed.
  Neither case retries, releases the grant for reuse or counts as L3 acceptance.
  A confirmed editor effect can precede the child's final answer. It does not
  establish that Kael consumed the result. Inspect the final caller audit after
  teardown. The earlier supervisor trace precedes final inventory verification.

| Local D replay | Scripted requests | Result |
| --- | ---: | --- |
| Filtered status and default wait together | 5 | One reviewed denial, one verified change and closure |
| One-hour wait after recovery | 4 | wait_budget before native wait |
| Unknown wait field after recovery | 4 | wait_shape before native wait |
| Invalid wait after Kovan's final answer | 6 | failed_after_delivery, one spent grant and no seventh call |
| Normal and split wait | 4 and 5 | Verified once and closed |
| Status and recovery separately | 6 each | Verified once and closed |

In both four-request runs the editor had already verified the single change.
The host confirmed the expected final inventory and classified both failures
after delivery. Other schedules can stop before dispatch. A denied wait never
implies rollback. The [process tests](../../tests/harness-core/test_renderer_effects.py)
force pending review and distinguish missing or altered evidence. All 130 renderer
tests, Core qualification and OpenCode parity passed locally. The historical
attempt 16 remains unidentified. No automatic retry or fresh live authorization.

### D ten-second wait probe

Baseline `602d96a` after [attempt 17](l3-runbook-410.md#attempt-17).
The pinned D guide now asks Kael to append collaboration.wait_agent with
`{"timeout_ms":10000}` to the spawn response and use that duration every time.
The local provider verified the instruction in the first Kael input. This is
a guide change for D. The shared roles, EF and ABC pins remain unchanged.

**Experimental recovery is restricted to --wait-probe on loopback D.**
Windows Codex CLI 0.179.0 and the isolated editor ran with scripted responses.
The provider deliberately requested 3,600,000 ms in a separate response after
spawn. The historical duration is unknown. The hook denied the long wait before
execution and held the editor slot. Only a valid over-budget wait with Kovan
already bound and no other recovery, read or writer can enter review. The host
checks the native blocked completion, identity, inventory, unspent grant,
metering and reserves just as for status recovery. It never changes the call
arguments or repeats the spawn. Kael can consume the result or issue at most
one fresh explicit 10-second wait. Repeated, malformed or late calls stop.

| Scripted path | Requests | Estimated input | Serialized request tokens |
| --- | ---: | ---: | ---: |
| Spawn and explicit short wait | 4 | 26,054 | 28,584 |
| Rejected long wait then short wait | 6 | 39,822 | 43,662 |

Local o200k_base estimates include repeated input. They are not subscription
metering. Both paths confirmed one edit, retired the grant and removed the lab.
The recovery path used every request slot. In one run the proposal waited
during review. Shadow retained its stop recommendation for the rejected wait.
Regular filtered and batched status controls passed. An excessive wait after a
status recovery and a malformed wait after delivery stopped without a second
edit. Local validation passed 134 renderer tests, Core and OpenCode parity.

Prefer the explicit short wait. Do not generalize recovery to a wait before
binding or after reservation. Keep the existing real wait_budget stop until
a separate promotion decision. Scripted routing cannot establish Luna behavior
or L3 acceptance. No new live authorization or attempt.

### Supervised D wait recovery

This change after `47cebcb` supersedes the loopback-only decision above. The
same D hook, host review and guide apply to subscription and offline sessions.
Only [the scripted provider](l3_mock_410.py) has a --wait-probe option. It
selects the synthetic request, never a supervisor permission. Shadow observation
remains loopback-only. No live attempt was authorized or executed here.

Kael should send a 10,000 ms wait with the spawn. If a later explicit integer
wait is within the native range but exceeds the available deadline, the host
may acknowledge its denial once. Kovan must already be bound and the editor
unreserved. A status filter and an excessive wait share one recovery slot.
The native blocked event, root binding, file inventory, sentinel, grant,
receipts and reserves must all pass the existing checks before release.
The editor cannot acquire the write slot during review. A fresh wait needs a
different call ID, exactly 10,000 ms and enough time for shutdown. A second
attempt, ambiguous proof, malformed input or insufficient budget stops D.
No tool arguments are rewritten and there is no new grant or automatic retry.

Windows CLI 0.179.0 and App Server with scripted loopback responses yielded
the following results. Input estimates use local o200k_base including repeats.

| Case | Requests | Outcome |
| --- | ---: | --- |
| Normal D | 4 | One verified edit, estimated 26,285 input tokens |
| Denied excessive wait, then one short wait | 6 | One verified edit, estimated 40,135 input tokens |
| Denied status filter | 6 | One verified edit |
| Excessive wait after status recovery | 4 | Stopped, failed_after_delivery |
| Malformed wait after delivery | 6 | Stopped, failed_after_delivery |

Temporary roots were removed. The two stopped cases preserved the effect
evidence without a repeat edit. Process tests also forced a pending writer,
stale call ID, duplicate wait, spent slot and insufficient reserves. All 138
renderer tests, Core qualification and parity for 12 OpenCode outputs passed.
Estimates cannot establish actual billing or model behavior. Recovery used all
six requests. The D limits remain 60,000 inclusive input, 3,000 output and
300 seconds. The historical attempt 17 remains blocked pending real evidence.
