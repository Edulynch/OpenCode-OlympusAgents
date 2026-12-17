# EvoSpec tool exposure in delegated OpenCode requests

## Decision

For [#358](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/358),
keep the optional role-wide denial out of the bundled extensions. It saved
3,274 tool tokens across two file-reading requests but removed the same
agent's legitimate status capability. Talos, the specialist limited to
supplied evidence, already received no tool schemas.

## Measurement

On 2026-12-16 in Mexico City, the experiment used OlympusAgents
`dddf2336102b028fc0650b8d92cf2db92c2970f4`, OpenCode 2.5.1 and EvoSpec 0.17.0
on Windows. [EvoSpec's adapter](https://github.com/Edulynch/OpenCode-EvoSpec/blob/d51f52c56541eaf9508e9885c08169e89d025c35/evospec/resources/opencode/plugins/evospec/index.ts#L1486)
registers a context instruction to invoke continuity. Its special handling of
completion results does not apply to these ordinary delegations.
[Upstream #198](https://github.com/Edulynch/OpenCode-EvoSpec/issues/198)
concerns verification replies, not incoming tool definitions.

1. Create a temporary Git project, home and XDG directories. Render the global
   profile with no model overrides. Point each role at a distinct model ID
   on one loopback OpenAI-compatible streaming provider. Install EvoSpec in
   the temporary project with `evospec integrate opencode`.
2. Initialize one synthetic Feature through the installed continuity protocol
   with `specify` at expected revision 0. Use a single unbound criterion.
   Save the initial status. Add a one-line marker file.
3. Start fresh standalone Kael sessions with explicit titles. Script a single
   native subagent call. For ordinary evidence, request a read of the marker
   with no workflow access. For workflow evidence, request a single status
   read. Return a short acknowledgement after the tool result. For Talos
   supply a complete synthetic classification brief with no discovery.
4. Capture every provider request. Count each compact JSON array separately
   with tiktoken 0.9.0 and `o200k_base`, preserving Unicode and field order.
   Sum tool arrays and message arrays across parent and child. Messages
   include system instructions, briefs, tool results and background notices.
   Small variations in generated identifiers affect message totals.
5. Compare the same workload with a disposable #356 declaration denying
   only `evospec_continuity` for Veyra. Regenerate without the declaration
   and repeat status. Recheck the initial status after each run. Repeat the
   marker test in a clean project without EvoSpec.

These are serialized input estimates. They exclude transport framing, outputs
and provider billing. OpenCode dispatch, plugin registration, file reads and
continuity responses were real. A scripted provider chose the operations.
The measurements do not establish autonomous model behavior or latency.

## Observed inventories

| Role | Tools per request | Tool tokens | Continuity tokens |
|---|---:|---:|---:|
| Kael | 19 | 5,873 | 1,637 |
| Atlas | 9 | 3,148 | 1,637 |
| Kovan | 23 | 6,127 | 1,637 |
| Vera | 17 | 5,002 | 1,637 |
| Veyra | 19 | 5,267 | 1,637 |
| Talos | 0 | 1 | 0 |

One token represents the serialized empty array. EvoSpec's instruction was
present even when the corresponding tool was absent.

## Matched requests

| Workload | Trial denial | Kael + child calls | Tools | Messages | Combined | Observed outcome |
|---|---|---:|---:|---:|---:|---|
| Veyra file | Off | 3 + 2 | 28,153 | 33,996 | 62,149 | Marker read |
| Veyra file | On | 3 + 2 | 24,879 | 34,002 | 58,881 | Same marker |
| Veyra status | Off | 3 + 2 | 28,153 | 34,273 | 62,426 | Feature returned |
| Veyra status | On | 3 + 1 | 21,249 | 31,793 | 53,042 | Blocked before status |
| Veyra status | Removed | 3 + 2 | 28,153 | 34,276 | 62,429 | Feature returned |
| Kovan status | Off | 3 + 2 | 29,873 | 44,599 | 74,472 | Feature returned |
| Kovan status | On | 3 + 2 | 29,873 | 44,590 | 74,463 | Feature returned |
| Veyra file without EvoSpec | Off | 3 + 2 | 19,968 | 33,511 | 53,479 | Marker read |
| Veyra file without EvoSpec | On | 3 + 2 | 19,968 | 33,517 | 53,485 | Same marker |

The file case removed two of five schema exposures. Net estimated savings
were 3,268 tokens (5.26%) with no extra handoff or recovery call. The blocked
case is a failed outcome and cannot count as savings. The status snapshot
remained unchanged, including the blockers for missing evidence and acceptance.
The test did not submit approvals, run recovery, or close a Feature.

## Per-turn trial with the new contract

On the same Windows host, use the #358 working tree based on `dddf233`,
OpenCode 2.5.1 and the adapter from
[EvoSpec #207](https://github.com/Edulynch/OpenCode-EvoSpec/commit/6dbf9aa1d551055914b97e245b9201f2fe461a3d).
Use a temporary project with the adapter generated from source and a
temporary Olympus preference file. Start an authenticated loopback OpenCode
server with the configured models. Create a Kael parent and Veyra child
through the session API for each arm. Pass the returned records to
[child_prompt](../../olympus/extensions.py) with `workflow_required=False`.
Submit the returned body to the child's prompt endpoint. Ask for exactly
one read of the known marker path and its single line, excluding discovery,
writes and workflow access. Wait for Veyra and the parent acknowledgement.

A final context hook counted compact JSON tools, system instructions and
messages separately with `o200k_base` before provider conversion, including
the marker metadata. These live estimates differ in scope from the scripted
provider measurements above. Neither measures billing. Both arms included
two child requests and one parent request, one successful read and the
same marker. No retries, added handoff text or recovery calls occurred.

| Extension | Tools | System | Messages | Total | Continuity exposures |
|---|---:|---:|---:|---:|---:|
| Off | 42,686 | 36,978 | 505 | 80,169 | 3 |
| On | 39,470 | 36,900 | 542 | 76,912 | 1 |
| Change | −3,216 | −78 | +37 | −3,257 (−4.06%) | −2 |

The Feature was active in both arms. Veyra went from 56 tools to 55 and
lost the invocation guidance during the read. Kael retained continuity.
A subsequent unmarked prompt on the same child restored both the tool and
guidance on both requests. One status call returned the open Feature and
its blocked close readiness. Core status was identical before and after.
Approvals, recovery and completion were not executed in this read-only trial.

In a separate empty project the same read scored 80,158 disabled, 76,884
enabled and 80,221 after disabling. Both child requests regained the tool
and instruction after removal. With the extension enabled in a project
without EvoSpec, the read still succeeded and neither session had the tool.

This applies only to explicit prompt API clients. The built-in subagent
path does not pass the flag. Different discovery steps or longer replies
can outweigh the saving. No session scheduler, permission override or
workflow mutation is part of this extension.

## Regression checks

The local Olympus qualification passed 12 selected tests covering declaration
validation, per-turn scope, CLI listing, managed settings, reset and release
inventory. Renderer checks, Core qualification and a temporary wheel smoke
test passed. The OpenCode review led by Kael found no blockers for Python
prompt clients.

Separately, EvoSpec at `6dbf9aa` ran `tests.test_continuity` and
`tests.test_opencode_integration` via unittest. Of 242 tests, 241 passed
and one was skipped. The composed adapter/Core fixtures covered lifecycle
and partial recovery through closure with simulated permission assertions.
They do not establish native permission or approval interactions.
