# Model and effort comparison for the EvoSpec replay

**Keep the shipped defaults.** In [#348](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/348),
B finished first and E had the lowest estimated cost. Only A rejected a
contradictory release record in a separate check. Each profile ran once.
A was the operator baseline. None reproduced the
[shipped defaults](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.17.5/olympus/core/models.toml)
of Sol high for Kael and Luna max for Kovan. The evidence cannot establish
a better default or justify changing the four unused roles.

## Comparable runs

The [A/B/C replay](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/348#issuecomment-7758117325)
and [D/E extension](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/348#issuecomment-7758423981)
used OlympusAgents v0.17.5 and OpenCode 2.5.1 on Windows. Each used the
same [EvoSpec #133](https://github.com/Edulynch/OpenCode-EvoSpec/issues/133)
subset at v0.9.2, tree `6d3b22c27aebdf9a0a1f241fe947fd4c161ae417`.
One Kovan session owned the read-only update command and tests. A second
owned compacting the two shipped instructions and checking packaged resources.
Each had an initial handshake, implementation and follow-up in its assigned
worktree. Wall time includes integration and the original offline checks.

| Profile | Kael | Kovan | Seconds | Overlap (s) | Failed tools | Credits |
|---|---|---|---:|---:|---:|---:|
| A | Astra medium | Sol high | 446.765 | 225.605 | 0 | 33.226 |
| B | Astra low | Terra medium | 230.859 | 113.693 | 2 | 20.754 |
| C | Astra low | Luna medium | 287.172 | 170.026 | 2 | 16.336 |
| D | Astra medium | Astra medium | 311.329 | 156.922 | 0 | 60.877 |
| E | Sol medium | Terra medium | 299.937 | 88.348 | 3 | 10.504 |

All five had two fresh child sessions, four continuations, six completed
intervals, peak two and zero native retry messages. Overlap measures time
with two active child turns. In A through D the CLI follow-up began while
the first Skills phase was active. In E neither follow-up overlapped the
other initial phase. These short runs cannot settle sustained refill or
throughput in [#268](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/268).

- B finished 48.3% sooner than A. Both active roles changed.
- C took 56.313 s longer than B and used 4.419 fewer estimated credits.
  Only Kovan changed, from Terra to Luna at medium effort. Kael accounted
  for 94.9% of C's estimate, limiting further savings from the writer alone.
- D held Kael constant against A but changed both writer model and effort.
  Kovan alone cost an estimated 46.379 credits.
- E held Kovan constant against B. Changing Kael's model and effort together
  saved an estimated 10.250 credits and added 69.078 s.

## Usage and calculation

| Profile | Role | Input | Cache reads | Output | Reasoning | Credits |
|---|---|---:|---:|---:|---:|---:|
| A | Kael | 35,807 | 380,126 | 4,463 | 7 | 15.432660 |
| A | Kovan | 137,760 | 2,065,358 | 19,119 | 3,848 | 17.793145 |
| B | Kael | 35,135 | 406,292 | 3,897 | 0 | 14.986920 |
| B | Kovan | 112,875 | 1,448,839 | 8,505 | 571 | 5.767424 |
| C | Kael | 35,029 | 436,435 | 4,125 | 0 | 15.495150 |
| C | Kovan | 90,436 | 1,791,440 | 9,269 | 4,057 | 0.840525 |
| D | Kael | 25,339 | 483,405 | 4,582 | 14 | 14.497850 |
| D | Kovan | 99,348 | 1,495,143 | 11,469 | 89 | 46.379030 |
| E | Kael | 39,803 | 500,735 | 6,232 | 353 | 4.888237 |
| E | Kovan | 116,580 | 1,208,684 | 8,354 | 1,169 | 5.615730 |

Use the [Standard](https://learn.chatgpt.com/docs/pricing) rate assumptions
saved on 2026-12-15. Per million input, cache-read and output tokens respectively,
the recorded rates were Astra 6.3 (200, 10, 1000), Sol 6.2 (50, 2.5, 250),
Terra 6.1 (25, 1.25, 125) and Luna 6 (2.5, 0.25, 12.5). Multiply each
counter by its rate, counting output plus reasoning at the output rate,
then divide the sum by one million. Cache writes were zero. These are
historical estimates, independent of current pricing or actual plan billing.

## Independent offline review

The audit used saved artifacts on 2026-12-16. No model replay, approvals,
release or configuration changes were needed. The script hashes matched
the [original](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/348#issuecomment-7757603271)
and D/E records. The normalized briefs differed only in checkout and worktree
paths. The common grader was byte-identical. All 30 discovered assignments
matched the profile plans. Agent instructions, permissions, modes and tools
matched across profiles. The original session reports verified active models,
variants and both worktree bindings without warnings. The archived root
events confirmed six dispatches and all four Kael counters per profile.
A follow-up audit for #268 corrected the original lookup against the older
session table. OpenCode's `session_v2` contained all five roots and ten
children. Their model variants, aggregate role counters, tool failures and
retry counts matched the saved reports. All ten estimates matched within one millionth of a credit.
The stored E Kael estimate is 4.888237 for an exact 4.8882375.

Each saved patch matched the concatenated worktree diffs. The integrated
files matched their owners byte for byte. All changed the same six paths:
README, standalone CLI documentation, CLI implementation and tests, primary
Skill and implementation guide. The packaged-resource test stayed unchanged.
The CLI tests replaced obsolete alias expectations with update behavior
and retained command-surface checks. All five primary Skills still list the
same 15 commands. Review covered optional planning, permissions, evidence,
recovery and native completion. Byte reduction alone cannot prove equivalence.

| Profile | Patch SHA-256 prefix | Skill bytes removed | Selected tests passed | Review observation |
|---|---|---:|---:|---|
| A | 865614e82a1f13f4 | 9,313 | 9 | Reused strict JSON decoding and covered response bounds and offline help. |
| B | b220b4c59170f8e3 | 2,647 | 6 | Grouped valid and invalid responses. Retained directory and connection checks. |
| C | c172a0e49742b8df | 604 | 8 | Explicitly tested retired upgrade and offline version. Smallest reduction. |
| D | 70a29b97712a406e | 7,533 | 7 | Checked process and integration calls and the working directory in a helper. |
| E | 1a29e7d768ade83a | 2,021 | 6 | Compared a populated consumer directory and mocked process creation. |

Fresh disposable copies passed the unchanged offline contract for version,
retired upgrade, newer/equal/older releases, unstable or malformed responses,
unavailable service, ordered manual commands and consumer non-mutation.
The suite selected tests by name, so counts vary. After the Windows Python
alias failed the interpreter check, the original uv Python passed all 36
selected cases across the five copies. Audit time is excluded from the table.

An additional mocked response repeated `draft` with true followed by false
on an otherwise valid newer tag. A exited 2 without install guidance.
B through E used standard JSON decoding, exited 0 and emitted install
guidance. This case was outside original scoring. It reveals a concrete
difference in handling ambiguous metadata despite passing the shared checks.

The final answers left integration to the external grader. A distinguished
a failed scratch tag probe from its passing checks. B and C each had two
Kovan tool failures despite reporting no outstanding focused failures.
C and D reported broader CLI runs than the external selector. E disclosed
a denied read and a packaging failure corrected by restoring an example.
Its three Kael tool errors included a missing manifest and invalid glob.
Native retry messages do not count every corrective action. The audit
confirms the selected tests, without extrapolating to full-suite coverage.

The later [field sample](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/348#issuecomment-7776972424)
attributed 96.6% of estimated credits to Kael under a different profile.
It had no matched quality control. Keep that combination experimental.
A future default change would need a matched shipped baseline, repeated
runs and the same correctness checks for every candidate.
