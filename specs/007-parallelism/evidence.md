# Reassessing ready work on long assignments

[Issue #268](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/268)
remains open for sustained native refill. **Keep adaptive dispatch and the
current limits.** The new field sample shows one writer still receiving
work past an hour. It cannot tell us whether another independent outcome
was ready. No evidence here supports a higher ceiling or forced fan-out.

## Field sample before the change

Read-only OpenCode 2.5.1 observations on Windows. Include Kael roots created
from 2026-12-16 15:45 UTC to 2026-12-17 02:15 UTC in the primary OlympusGate
and EvoSpec checkouts. The start includes the whole request still pending at
the [earlier cutoff](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/268#issuecomment-7776979564).
Treat this as a separate cohort. Do not pool the two samples.

Three idle roots had eleven user requests. Five delegated. All 23 child
turns matched direct Kovan calls, four fresh sessions and 19 continuations.
No two child intervals overlapped within a request. Overlap across
different roots is irrelevant to per-root capacity.

| Project and request start (UTC, Dec 16) | Turns | Span (s) | Child active (s) | Turns with patch calls | Estimated credits |
|---|---:|---:|---:|---:|---:|
| OlympusGate 15:47 | 14 | 4,592.779 | 4,166.388 | 13 | 251.67 |
| OlympusGate 19:28 | 3 | 981.234 | 895.398 | 2 | 57.93 |
| OlympusGate 20:40 | 1 | 264.328 | 158.605 | 0 | 55.75 |
| OlympusGate 22:34 | 2 | 167.268 | 73.537 | 0 | 53.30 |
| EvoSpec 20:47 | 3 | 752.044 | 635.143 | 1 | 35.51 |
| Total | 23 | 6,757.653 | 5,929.071 | 16 | 454.16 |

For the longest request, the same Kovan session started four turns in the
first ten minutes, four in minutes 10–30, three in minutes 30–60 and three
after minute 60. It occupied 880.098 of the final 992.779 seconds. The
13 gaps between consecutive child turns totaled 340.616 seconds, median
28.080 and range 14.058–39.409. Gaps include orchestration and possible
validation. They cannot be counted as avoidable idle time. A recorded root
compaction followed the final child interval. It cannot explain earlier
serialization in that request.

Handoffs referenced prior edits, corrections and successful checks.
Repeated patch activity in one checkout makes writer ownership material.
The longest request included nine child reports of success, four partial
reports and one blocker despite 14 successful native idle outcomes.
Role reports, tool completion and accepted integration are separate.
Neither the dependency declarations nor timestamps establish the complete
set of eligible unassigned work. No cost per accepted output can be inferred.

## Method and limits

- Match the primary directory and project in `session_v2`. Group by root
  and original direct child ID. Partition each root at user messages in
  sequence order. End at its last idle before the next user message. Exclude
  the gaps between requests. Count a child interval from delivered user
  message to its corresponding idle. Check alternating events and containment
  within the root span. Match subagent tool result session IDs and explicit
  resume targets against the child intervals in chronological order.
- Measure half-open intervals separately per root. Count turns containing
  a patch tool call regardless of success. Use only aggregate results.
  These timings cannot measure CPU utilization, permission decisions or HUD
  presentation. No task payloads or session identifiers are published.
- Sum assistant usage for root and child within each delegated request using
  the [historical rate assumptions](../006-model-comparison/evidence.md#usage-and-calculation).
  Kael used Astra medium and Kovan used Terra medium. Totals use unrounded
  estimates. Billing, accepted-output latency and model comparisons are
  outside this sample. The exact deployed prompt revision is unverified.

### Counters for the estimates

Use the request start time above to join the two role rows. Apply the
rates per million from the linked comparison to input, cache reads and
the sum of output and reasoning. Round after adding both roles.

| UTC | Role | Input | Cache reads | Output | Reasoning |
|---|---|---:|---:|---:|---:|
| 15:47 | Kael | 378,990 | 6,781,977 | 13,769 | 74 |
| 15:47 | Kovan | 368,993 | 56,157,730 | 76,784 | 41,487 |
| 19:28 | Kael | 95,443 | 948,237 | 2,963 | 29 |
| 19:28 | Kovan | 95,307 | 16,924,829 | 11,634 | 11,025 |
| 20:40 | Kael | 197,395 | 1,171,689 | 2,580 | 15 |
| 20:40 | Kovan | 22,528 | 659,623 | 3,417 | 1,143 |
| 22:34 | Kael | 125,390 | 2,396,101 | 2,851 | 17 |
| 22:34 | Kovan | 43,670 | 144,461 | 669 | 290 |
| 20:47 | Kael | 60,404 | 966,757 | 3,926 | 57 |
| 20:47 | Kovan | 113,285 | 3,769,854 | 11,927 | 5,949 |

## Decision and remaining acceptance

The [four-stream trial](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/268#issuecomment-7756904237)
demonstrated short controlled overlap. The [matched replay](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/268#issuecomment-7753855344)
took 651.703 seconds in one checkout and 658.593 with explicit isolation.
A higher peak alone does not justify more workers.

Starting from `9699745`, the [routing policy](../../olympus/policies/routing.md#adaptive-latency-first-dispatch)
asks Kael to reconsider unassigned outcomes before continuing a chain and
identify the limiting fact in an existing handoff or wait notice when
remaining work must run serially. Keep one writer per worktree, required
order, authority and acceptance gates. The default remains ten and the
configurable range remains 1–20. No scheduler or persistent ledger is added.

For native acceptance, look for repeated cases where an eligible successor
starts after reconciliation while an independent peer is still active.
Identify the ready work and its authority, stable inputs, original attempt
and session, accepted prerequisites and integration result. Compare elapsed
time through acceptance, rework and cost on comparable real work. Leave
uncertain readiness unknown. This sample cannot validate sustained refill,
a multi-hour decline, or a performance improvement from this prompt change.
Persistence and scale work under #280 remain separate.

## Candidate verification

The renderer changed only Kael. Core qualification and the offline HUD
suite passed, including 36 Node tests and installation checks. During
the actual review in this checkout, Kael delegated the policy review to
Vera and the field arithmetic review to Veyra. Their native user-to-idle
intervals overlapped for 70.670 seconds. This separate observation shows
concurrent review only. Neither assignment required a follow-up task,
so the review cannot demonstrate rolling refill. No interactive HUD
acceptance or causal performance claim follows from it.
