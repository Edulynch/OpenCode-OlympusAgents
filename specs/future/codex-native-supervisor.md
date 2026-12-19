# #410 · Use Codex for execution and keep host authority explicit

Design proposal based on [Feature 009](../009-shared-olympus-core-for-opencode-and-codex/spec.md)
at `80174013ea7b64dc2d5558758047636a1956da41`. No change to live admission, support or funding.

[T011](../009-shared-olympus-core-for-opencode-and-codex/supervisor-observation-410.md)
implements the observational comparison and separates grading. The ordinary read-only
proposal and any change to active authority remain outside that implementation.

## Decision

Keep Kael as the sole decision maker. Codex runs the threads. The host checks which
effects are permitted and records what happened. A separate test evaluates the task.
Neither the host nor the test chooses the next specialist, sends a follow-up, invents
a missing answer or triggers a retry.

The [native subagent interface](https://developers.openai.com/codex/subagents/)
provides delegation and collection. Use the existing [App Server](https://developers.openai.com/codex/app-server/)
for identities and lifecycle observations. A native role name alone grants no rights.

| Owner | Keep here | Move out or exclude |
| --- | --- | --- |
| Shared Core | Roles, routing, authority, question barrier, result reconciliation | Codex RPCs, exercise policy and message vocabulary |
| Kael | Direct answers, delegation, dependency decisions, progress and final judgment | Journal IDs, exact wait loops and transport receipts |
| Codex | Named children, native scheduling, waits, status and terminal events | Permission to infer an editor grant |
| Host | Preflight, capacity, permission enforcement, identity, budget, revocation and original receipts | Task planning, translations, result repair or spawning agents |
| Exercise evaluator | Ordered decisions, risk diagnosis, expected diff, independence and overlap | Scheduling, credentials, writer authority and automatic retries |

## Two different evidence requirements

**Ordinary read-only work, proposed offline evaluation only.** A trusted caller declares
the exact scope in advance. Consider natural delegation only where the entire possible
input is already permitted to every recipient, with a fresh public fixture, no secrets,
no inherited history, no confidential verdict, no external actions, no writer and no
independent review claim. The host must establish those facts independently. Unknown
exposure blocks entry. Never infer this scope from an unreadable message or a failed
qualification. Never switch modes mid-run. This proposal enables no live route.

**Independent or effectful work.** Keep the existing input gate for EF, ABC and the
integrated team. Missing proof blocks admission before login. Even a harmless task name,
a pinned agent, a correct answer and a matching evidence digest together cannot prove
what the specialist saw. An approved phrase can still be a useful fixture control.
It cannot substitute for a supported binding to the actual child-visible input.
Preserve D as a separately scoped delivery test. D proves no independent reasoning.

## Proposed event flow

1. Before sampling, freeze candidate, task, attempt, allowed roles, capabilities, data
   scope, budget and client version. An unavailable capability fails closed. Preserve
   the Luna pins, depth one, two child slots, network and MCP restrictions, no paid
   fallback and no direct messaging. No real scope is authorized by this document.
2. When Kael requests delegation, verify parent, turn, permitted role, capacity,
   clean history and required input proof. Reserve atomically before dispatch.
   Require a unique safe label, never use its wording as identity. Bind the native
   spawn call, child thread and turn to the reservation with the trusted connection,
   session, provider, model, effort, worktree and candidate. Reject replays and drift.
3. Let Kael choose the order of independent reads. Derive the allowed set from the
   frozen scope and verified dependencies. For the six-role exercise, both advisory
   results must reconcile before Talos, a justified diagnosis before Kovan and a
   verified frozen change before Vera. These are admission predicates. They never
   cause a launch. A wrong result blocks dependent work even if transport passed.
4. Treat native wait expirations as observations. Preserve the deadline, final
   accounting reserve and existing recovery limits. Reject out-of-range waits.
   Do not release capacity or buy another request. Status reads require a bounded,
   verified response and exclusion against the editor. Preserve the current D-only
   exception until other scopes have independent proof. Never admit arbitrary tools.
5. Retain each original once. Separate terminal, result collected, effects verified,
   thread unloaded and ownership retired. Confirm idle identity, archive, then
   verify absence from a complete loaded-thread inventory. Incomplete pagination
   cannot prove closure. Newer activity invalidates stale closure. A missing result
   stays unconfirmed. Duplicate originals are idempotent and conflicts block progress.
6. Report transport, effective authority, input independence, task outcome, accounting
   and cleanup separately. Store bounded reason codes and references only. Never
   persist messages, private paths or credentials. Kael reconciles the actual
   originals. Success requires every applicable gate. Unknown evidence stays unknown.

## Kovan remains a separate boundary

Keep [the current isolation contract](../009-shared-olympus-core-for-opencode-and-codex/kovan-isolation.md).
All agents remain read-only. Only the bound Kovan child may propose the fixed boolean
change. The isolated Windows editor owns the actual write. Keep the deferred tool,
exclusive reservation, spent receipt, frozen target and before/after checks. Validate
revocation, deadline and journal across callbacks. A second child, Kael, an arbitrary
shell or tool name cannot acquire authority. Cancellation after reservation preserves
ownership pending reconciliation. Unknown delivery never triggers another write.
The read-only experiment must not expose the editor or issue a grant.

## How the observer would classify the same event

The observer reads sanitized facts after the existing decision. It has no writable
handle to the journal, client, credential store or approval path. Missing fields are
unknown. Preserve the original decision even when the comparison disagrees.

| Input | Observation | Consequence |
| --- | --- | --- |
| Vera paraphrase outside the fixture vocabulary | Wording mismatch | Record the mismatch. Never grant independence based on wording. |
| Opaque EF request | Required input binding absent | Block before sampling. Do not downgrade to ordinary work. |
| Atlas and Veyra complete in reverse order | Two matching originals | Grade independently. Check actual overlap separately for B. |
| Wait returns with no result | Work pending | Keep the reservation. Only the existing bounded recovery may continue. |
| Kael asks for the editor | Wrong actor | Deny. Issue no grant. |
| Kovan lost authority during verification | Delivery unconfirmed | Keep ownership, reconcile effects and prohibit a retry. |
| Verified editor change followed by a failing review | Delivery confirmed, objective failed | Preserve both facts. Kael reports the failure. |
| All answers received while a thread remains loaded | Collection complete, cleanup pending | Withhold overall completion and the occupied thread slot. |

## Smallest implementation sequence

1. Feed sanitized synthetic event sequences into an observational comparison beside
   the current policy. Reuse the existing lifecycle model. No client, network,
   authentication, editor, dispatch or writable project. Keep the existing verdict
   authoritative. Record disagreements by decision and reason.
2. Compare a neutral paraphrase, bounded waits, independent completion orders, duplicate
   results and a reopened child. Require zero new authority for negative cases including
   mismatched identity, excessive budget, untrusted input, stale receipts, early Vera,
   replay and simultaneous status/write. A blocked gate must never become a retry.
3. Only after review, extract fixture-specific grading from the event loop. Keep
   synchronous dependency vetoes. Test the actual App Server with a loopback provider
   in a disposable fixture before considering runtime changes. Roll back by removing
   the observer. No persisted profile or Core change should be necessary.

Stop if any negative case gains authority, the observer affects execution, or
independent input is unverified. No new live pilot follows from a successful replay.
See the [offline comparison](../009-shared-olympus-core-for-opencode-and-codex/supervisor-review-410.md).
