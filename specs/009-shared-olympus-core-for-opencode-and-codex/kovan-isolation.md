# #410 · Kovan write isolation for Codex

**Architecture decision for Feature 009 · T006 / AC09 · 2026-12-18**

Use the **existing Kovan child as the only eligible requester** for a scoped edit.
A fixed, isolated editor performs the physical write. Kael remains the only orchestrator.
The Codex host enforces the grant and returns evidence. It has no authority to assign work.

The default adapter remains read-only. The [opt-in host API](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.27.0/docs/HARNESSES.md#kovan-isolation-for-experimental-app-server-hosts)
implements the mediated path for a trusted disposable Windows project.
See [candidate evidence](pilot-410.md#official-adapter-candidate) for its measured limits.
The [feature contract](spec.md), [execution limits](plan.md) and [task status](tasks.md)
still apply. No permission change, support promotion, inference or pilot acceptance follows.
If acceptance requires a file handle owned by Kovan itself, record that requirement as blocked.

## Ownership

| Boundary | Owns | Must never do |
| --- | --- | --- |
| Shared Olympus Core | Six roles, routing, authority, result lifecycle | Depend on Codex events or Windows APIs |
| Kael | Scope, dependencies, delegation, reconciliation and completion | Edit files or grant itself exceptions |
| Codex runtime | Native threads, turns, tool events and host permissions | Treat an agent's text as proof of identity |
| Kovan | One proposed edit within the assigned scope | Select the backend, path or privilege level |
| Codex adapter | Validate calls and supervise grants and edits | Schedule work, choose models, retry or accept a task |
| Isolated editor | Apply one edit to the authorized file | Run arbitrary commands, call models or delegate |
| Vera | Independently review the frozen result | Approve its own changes or mutate the fixture |

Atlas, Veyra and Talos keep their existing read-only assignments. No role receives general
write access. A visible tool is not an authorization. The editor has no agent identity,
model, credentials, task queue or child slot. No second session is created for Kovan.
Only the existing parent and five specialists count as agents.

The adapter must preserve the [Core authority rules](../../olympus/policies/authority.md)
and [result lifecycle](../../olympus/policies/result-lifecycle.md). OpenCode keeps its own
renderer, profiles, permissions and behavior. Codex protocol handling and Windows supervision
stay outside the Core. No second roster, scheduler or persistent orchestration service.

## Grant contract

The host maintains a private record for the current mission. Tool arguments supply only
bounded edit data. Never accept the following fields as caller-provided authority.

| Binding | Evidence required before dispatch |
| --- | --- |
| Scope | Trusted project and worktree, task, attempt, candidate revision and approved effect |
| Parent | Original transport, root session, Kael thread, parent turn and authorized spawn |
| Child | One direct child thread, Kovan role, depth one and verified model and effort |
| Operation | Live child turn, unique call, namespace, tool, validated payload and digest |
| File | Existing approved file, stable identity, base digest and expected result digest |
| Lifetime | Consent when required, live reservation, deadline and unused grant |

A trusted registration must establish the expected spawn independently of the request.
The session ID is shared by siblings. A task name, role string, nickname, model or call ID
alone cannot authorize an edit. Reject ambiguous lineage, identity drift, stale candidates,
unexpected arguments, reconnects and missing evidence. Never transfer a grant to a new turn.

The operator controls sandbox and approvals. Observe effective settings without modifying
them. Host denial, missing containment or an unverified mutation route blocks the edit.
Do not broaden permissions, enable experimental flags globally or fall back to a writable
parent. Require any applicable native consent once. A permit cannot override a host denial.

## One edit from request to reconciliation

1. **Assign.** Kael validates prerequisites and assigns one bounded operation to the existing
   Kovan child. Preserve one writer per worktree. Keep separate the specialist slot, worktree
   ownership and single-use operation grant.
2. **Correlate.** On the original App Server connection, match the completed
   `subAgentActivity` event of kind `started` to Kael's expected spawn. Bind its
   `agentThreadId` to the direct child. Match `item/started` for a pending
   `dynamicToolCall` with `item/tool/call` by thread, turn, call and exact operation.
   Check `thread/read` and the live turn independently. History may omit pending items.
   Never reconstruct missing live authorization from history.
3. **Reserve.** Atomically consume the attempt's grant before launching anything. Persist
   enough evidence outside the writable project to detect replays through restart. If the
   record is missing after recovery or its integrity is uncertain, block and reconcile.
   Recheck the live binding, consent and cancellation after reservation.
4. **Execute.** The host fixes the editor and target. Permit only the agreed data operation.
   Check identity and bytes on an exclusive handle through mutation. Reject substitutions,
   traversal, streams, links and reparse ancestors. Supervise the process tree before it runs.
   No shell, general patch endpoint, MCP or alternate mutation path may bypass this gate.
5. **Stop and verify.** Watch terminal events, disconnect and deadline. On loss of authority,
   stop the entire editor tree. Confirm zero remaining processes. Independently compare the
   exact output and surrounding manifest. A process exit or a clean diff alone is insufficient.
6. **Reconcile.** Record the original result and observed effects. Successful tool delivery
   requires matching terminal evidence. Vera reviews the frozen candidate independently.
   Kael consumes each original result once and decides completion under the Core barriers.
   Never clear writer ownership merely because a process exited or a thread disappeared.

## Failure and recovery

| Observation | Required disposition |
| --- | --- |
| Invalid identity or operation before reservation | Deny without launching. Preserve unrelated safe work. |
| Revoked after reservation, before launch | Keep the grant spent. Verify the absence of effects. |
| Changed base or substituted target | Preserve existing bytes. Reject the stale candidate. |
| Interrupt or deadline after launch | Stop the tree. Recheck the file even if cancellation was acknowledged. |
| Mutation without confirmed success | Freeze ownership and evidence. Never retry or roll back automatically. |
| Missing result, lost channel or uncertain shutdown | Report `COMPLETION_UNCONFIRMED` until reconciliation. |
| Verified edit, pending review | Record the tool result only. Keep task acceptance pending. |

Preserve redacted task, attempt, candidate, session and operation references, decisions,
timestamps, before and after digests, termination evidence and independent review.
Do not retain secrets, raw exchanges or private instructions. Reconcile before any new
authorization. A new operation requires fresh authority and must respect the pilot budget.

## Qualification boundary

The [Windows laboratory record](pilot-410.md#native-app-server-and-isolated-editor) covers
Olympus `143c3635030244bc580375f00a10abde5f44c731` and Codex CLI 0.179.0. Ten cases used
real native threads, a scripted loopback provider and a fixed one-byte marker. Two interrupted
or timed-out writes left unconfirmed mutations. Cancellation is not atomic with a file write.

| Gate | Evidence still required |
| --- | --- |
| Core and OpenCode · #405 | Verify unchanged rendering, CLI, profiles and permissions for the new candidate |
| Identity · #406 | Real registration without fixture IDs, effective routes and no fallback for all six roles |
| Authority and lifecycle · #407 | Review template changes, block bypasses and test restart, races and lost evidence |
| Pilot · #410 | Verify the actual policy edit, original results, review, timing, cost and cleanup |
| Support · #412 | Separate client and platform qualification before any support claim |

The laboratory used experimental V2 tool inheritance. It did not establish production
readiness, durable recovery across machine failure, arbitrary edit safety, native model
behavior or direct file ownership by Kovan. Keep unsupported configurations read-only.
T006 remains unstarted. AC09 requires separate authorization and independent evidence.
