# Codex support decision · #412

[Feature 009](spec.md) · [Plan](plan.md) · [English guide](../../docs/guide/codex.md) ·
[Guía en español](../../docs/guide/codex-es.md) · [Qualification](qualification-410.md)

**2026-12-19 · NO-GO for native Codex support.** Keep OpenCode as the supported runtime.
The experimental profile can prepare and remove project files from source. Neither a successful
doctor check nor a rendered team establishes native activation. No release or personal migration.

### Development proposals from source

The [T012 workflow](work-410.md) adds an opt-in path to inspect existing files and
prepare a Git patch for human review. It used the real Windows App Server with scripted
responses in six scenarios. The developer owns application and verification. Specialists
can share the same inputs. This qualification leaves the support decision and AC09 unchanged.

## Scope by client

| Client and platform | Decision | Evidence and limits |
| --- | --- | --- |
| OpenCode V2 on Windows | Existing support unchanged | [Current contract](../../docs/HARNESS-CAPABILITIES.md) and byte parity. No new inference claim. |
| OpenCode on Linux and WSL 2 | Existing scope unchanged | [Linux installation](../../docs/INSTALLATION.md#linux-sh-entrypoint). Hosted Linux cannot certify WSL. |
| Studio Web on Windows and Linux | Experimental Codex view | Isolated project files and one fixed profile. OpenCode retains its own profiles and settings. |
| Codex CLI 0.179.0 on Windows 10.0.26300 | Experimental, native support blocked | Local lifecycle verified. L3 lacks independent specialist input evidence. No L4. |
| Codex Desktop on Windows | Unqualified | The CLI lab does not verify Desktop discovery, delegation or permissions. |
| Codex CLI on Linux | Native execution unqualified | Package checks exercise files only. No Windows editor evidence transfers. |
| Codex CLI in WSL 2 | Unqualified | Requires its own client, discovery, isolation and lifecycle observations. |
| Other Codex clients, macOS and hosted execution | Unqualified | No native client evidence. Global and combined installs are outside this adapter. |

Kael is the only Codex coordinator. Atlas provides planning advice.
Kael inherits the session model in the project profile. Five specialists require Luna.
See the [model table](../../docs/guide/codex.md) and [isolation rules][limits].
No model fallback, live Engram or EvoSpec calls, inherited MCP or implicit approval.
Optional [reviewed snapshots][snapshots] stay separate from live integrations.
A normal project profile does not include the Windows lab editor.

## Evidence

Local code candidate `b6a0d693cac76692dca4bcacdf21d199ddb1644b` includes the input gate
at `249614dee98ae63e9f2786e4d62a912b8d2ecd84` and packaging checks at
`fc73637a3bfb374e68799080cd07dedf2f354246`. Generated OpenCode files were compared
with `42404fdf04d9c69052d483acee01cc216f787407`. The Studio source and tests are unchanged
between these revisions of the experimental writer.

| Level | Result | Scope |
| --- | --- | --- |
| L1 | Pass | 193 renderer tests, Harness Core and 12 OpenCode outputs. Generated agents, activity plugin, scripts, configuration and capability page match the baseline. |
| Packaging | Pass | Three uv distribution tests. Installed CLI outside checkout, isolated project preview, install, profiles, doctor, changed update, rollback, removal, Studio view and preserved OpenCode state. |
| Studio | Pass | 15 Python tests, TypeScript and Vite build, seven browser tests. Checked both languages and light and dark Codex views. |
| Guides | Pass | Eight matching command blocks. PowerShell 7.6.9 and Python 3.13.0 on Windows. Ran six noninteractive blocks in a disposable folder with a synthetic next checkout. Exercised the web paths separately in Studio tests. |
| L2 | Pass with scripted provider | Real Windows App Server. Original and reworded team flows used 12 requests each, five original receipts and one isolated correction per fixture. Blanket denial stopped before Talos. Invalid assignment stopped before a child. |
| L2 controls | Pass with scripted provider | EF and ABC accepted controlled neutral inputs and rejected opaque ones. D stopped without a tool or edit. Scripted overlap cannot establish native parallelism. |
| L3 | Partial, blocked | Retain D delivery and F closure only. A, B, C and E lack proof of independent input. |
| L4 | Not run | Prerequisites unmet. No integrated success and no permission to retry. |

### Hosted PR verification

[PR #419][pr] passed all 31 checks at `121e8f099ed232f18ccd3bb9405028943245e054`.
The test merge `ed3a05960b8bbbfb1ad2630be6892abdb8cb8078` with `143c363` and the head
had identical Git trees (`714aedf7746a8d9bdd4ce4379df71fe5cfa44867`). Changes since
`b6a0d69` were limited to records and the Python 3.11 test fix below.

- [FAST][fast] verified 193 renderer tests, Harness Core, the 12 OpenCode outputs, package
  lifecycle on both runners, isolated CLI and permissions. Release qualification was mocked.
- [Studio][studio] passed 15 Python tests, the web build and seven browser tests on each OS.
- [Native V2][v2] passed OpenCode ASK/DENY, project deadline and shell cancellation.
  [Secrets and links][security], [promotion][promotion] and [CodeQL][ql] passed.
  The native Windows Codex lab remains separate from hosted checks.
- [The initial run][failed] at `7db337b` failed both uv jobs on Python 3.11. The test used
  a multi-component resource lookup unavailable on that namespace loader. Walking one
  component at a time preserved every assertion. All three distribution tests then passed
  locally with Python 3.11.16 and 3.13.0 and on both Python 3.11 runners.

#### Hosted timings

Compare [#418 FAST][basefast] and [Studio][basestudio] at `2f868a7` with the runs above.
Queue is job creation to start. Execution is start to completion. Durations are seconds.

| Job | #418 queue | #418 execution | #419 queue | #419 execution |
| --- | ---: | ---: | ---: | ---: |
| Default Agent and offline checks, Windows | 2 | 86 | 2 | 134 |
| uv package, Windows | 2 | 31 | 2 | 41 |
| uv package, Linux | 35 | 23 | 2 | 23 |
| OpenCode permission guard, Windows | 2 | 127 | 1 | 131 |
| Global CLI shard 4, Windows | 44 | 104 | 41 | 106 |
| Mock release qualification, Windows | 41 | 110 | 2 | 115 |
| FAST gate, Windows | 2 | 2 | 2 | 3 |
| Studio, Windows | 1 | 67 | 55 | 54 |
| Studio, Linux | 2 | 37 | 14 | 36 |

FAST elapsed time from run creation to final update was 156 s and 153 s respectively.
Both met the three-minute target and exceeded the two-minute ideal. The renderer suite grew
from 45 to 193 cases and from 4.1 to 20.2 seconds. Isolated processes exercise the actual
permission hook, denial paths and cleanup. Bootstrap also changed from 18.1 to 25.5 seconds.
A single pair of runs cannot attribute all timing differences to this change.

[pr]: https://github.com/Edulynch/OpenCode-OlympusAgents/pull/419
[fast]: https://github.com/Edulynch/OpenCode-OlympusAgents/actions/runs/50503034741
[studio]: https://github.com/Edulynch/OpenCode-OlympusAgents/actions/runs/50503035037
[v2]: https://github.com/Edulynch/OpenCode-OlympusAgents/actions/runs/50503034857
[security]: https://github.com/Edulynch/OpenCode-OlympusAgents/actions/runs/50503034878
[promotion]: https://github.com/Edulynch/OpenCode-OlympusAgents/actions/runs/50503031226
[ql]: https://github.com/Edulynch/OpenCode-OlympusAgents/actions/runs/50503029781
[failed]: https://github.com/Edulynch/OpenCode-OlympusAgents/actions/runs/50502690067
[basefast]: https://github.com/Edulynch/OpenCode-OlympusAgents/actions/runs/50231218323
[basestudio]: https://github.com/Edulynch/OpenCode-OlympusAgents/actions/runs/50231218391

### Writer review

At `e3bb806` six deterministic regressions exposed state changes during host callbacks.
A revoked read could reach authorization, expired approval could reserve ownership and
lost journal entries could escape detection until reconciliation. During verification,
late revocation or expiry could be overwritten by a success result. No such event is
established for the historical live attempts.

At `b6a0d69` the adapter rechecks authority after callbacks and validates both private
records before launch and confirmation. A lost reservation stays spent. A completion
without sufficient proof cannot be reported or retried. All six controls in
[the Windows offline suite](../../tests/harness-core/test_renderer_kovan.py) failed
before the change and passed afterward. The L1, packaging and scripted L2 rows above
were repeated on this revision. The 750 ms scripted overlap is a fixture observation.

The [D 21 receipt](l3-runbook-410.md#attempt-21) still establishes the observed single
delivery at that revision. The proposal, file target and editor operation remain the same.
The stricter journal and callback checks have offline coverage only. Reassess their
native relevance before reusing D on a future client. Do not replay the historical edit.

### Native observations

The [independent review](l3-review-410.md) separates delivery from model correctness.
See [attempts 1–12](qualification-410.md#historical-evidence) and
[attempts 13–30](l3-runbook-410.md#attempt-13) for the history, including missing measurements.

| Session | Revision | Requests | Inclusive input / output | Elapsed | Observation |
| --- | --- | ---: | ---: | ---: | --- |
| [EF 29](l3-runbook-410.md#attempt-29) | `a1d6e92` | 1/5 | 6,389 / 38 | 5.218 s | Kael stopped before Vera. |
| [ABC 30](l3-runbook-410.md#attempt-30) | `758b08f` | 1/10 | 6,730 / 40 | 5.078 s | Kael stopped before Atlas. The #409 integrations were absent. |

Both used only Luna at low effort under the native subscription with zero credits and no fallback.
No retries, timeouts or overrun. No billing statement was inspected. The client exits were forced.
Temporary removal and all 15 monitored configuration comparisons passed in each session.

The [native input evidence gate](l3-runbook-410.md#native-input-evidence-gate) records the pinned
schema and the scripted check. A denied request classified as `unclassified` does not reveal the
actual message or establish why it failed. The host cannot independently bind the encrypted task
to the neutral input a child receives. Live EF and ABC now stop before admission. Keep #410 open.

## Before reassessment

1. Obtain a supported client mechanism that binds a reviewed assignment to the actual child input.
   Verify it independently, including negative cases, without weakening message protections.
2. Recheck the affected contracts, client, isolation and effective role permissions offline.
   Preserve the original D and F claims only where their dependencies still match.
3. Obtain fresh, scoped authorization for any missing native observations. Require reviewed
   L1–L3 before a separately approved, pinned six-role L4. Verify effects and cleanup independently.
4. Review AC09 and AC11 in EvoSpec. A no-go is valid evidence for the decision.
   It cannot complete the prerequisite pilot, approve a task or promote a release.

## Recovery

- For the first installation, preview and confirm removal in the [project guide][guide].
- For a changed update, supply the exact preceding source and the original host observations.
  Preview rollback, inspect the file list, execute once and verify with doctor.
- On drift, a residual lock or an unknown owner, stop. Follow the [recovery procedure][recovery].
  Preserve personal files and existing OpenCode configuration. No global cleanup is required.
- To withdraw this candidate from source, revert the delivery merge through a reviewed branch
  and rerun both adapter checks. Project files require their own explicit cleanup first.

## Proposed changelog

- Added an experimental, reversible Codex project profile and a separate Studio Web view.
- Added independent adapter and package checks, Windows lab isolation and a guard against
  unverifiable specialist assignments. OpenCode remains the supported runtime.

[limits]: ../../docs/HARNESSES.md#experimental-isolation-and-pilot-gates
[snapshots]: ../../docs/HARNESSES.md#optional-codex-evidence-from-engram-and-evospec
[guide]: ../../docs/guide/codex.md
[recovery]: ../../docs/HARNESSES.md#reversible-codex-project-cli
