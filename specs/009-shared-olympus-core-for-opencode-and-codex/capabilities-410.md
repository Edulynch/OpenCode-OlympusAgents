# #410 · Capability and effect policy for the isolated D supervisor

[Plan](plan.md) · [Attempt 16](l3-runbook-410.md#attempt-16) · [Qualification](qualification-410.md)

**Research proposal only.** Baseline `a3d73bd`, Feature 009, T006, AC09 blocked.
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

## Next offline gate

- Compare the proposed verdict to the current hook without changing actual admissions.
  Record only canonical operation, argument shape, binding status, effect, decision and stage.
- Replay concurrent status and editor reservation in both orders, malformed or missing
  post-check, stale session, duplicate proposal, forged parent, exhausted budget and timeout.
  Assert zero unauthorized writes and at most one verified delivery.
- Prove the optional denial path through cleanup with a simulated provider before considering
  any policy switch. Require an explicit fresh budget for any native model session.
