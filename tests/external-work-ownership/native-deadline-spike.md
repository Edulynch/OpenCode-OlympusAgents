# OA242.C1 — Native deadline spike (not installed)

Refs #242. This is a disposable research candidate, not the production watchdog,
not a new runtime capability, and not a native acceptance claim. The owner
already demonstrated exact job cancellation, native resumption and the original
shell's exit in one incident. Descendants and general unattended recovery are
unqualified.

## Why test this before building a timer service?

OpenCode v2.4.3's
[shell tool](https://github.com/anomalyco/opencode/blob/v2.4.3/packages/core/src/tool/plugin/shell.ts)
uses a foreground timeout to hand execution to background and clears the shell
timeout. A direct explicit background invocation with a positive timeout uses
the runtime's stop path instead. The
[tool hook](https://github.com/anomalyco/opencode/blob/v2.4.3/packages/plugin/src/promise/tool.ts)
can rewrite input; the
[adapter](https://github.com/anomalyco/opencode/blob/v2.4.3/packages/plugin/src/promise/adapter.ts)
copies the changed input back. The shell.create.before hook alone is insufficient:
the foreground tool callback subsequently clears the timeout.

This spike tries the smallest alternative: use a real native deadline from
launch rather than adding an external cancellation scheduler, credentials,
transport, new tool, or OS process controller. No existing permissions are
modified. This does not prove native permission ordering, result delivery,
physical process-tree termination, or a solution for a stuck notification.

## Strict fixture boundary

The prototype is under tests, not the renderer, installer, HUD, or active plugin
inventory. Do not copy it into a normal profile. Only an independently isolated
OpenCode stable V2 fixture with a verified plugin loader may load it, explicitly
passing options rootSessionID, directory, defaultTimeoutMs, maxTimeoutMs and
runtimeVersion. The existing native harness checks npm's stable V2 version
against the installed CLI and passes that exact version. The plugin rejects
missing, non-stable or mismatching versions. This activation gate permits a
new qualification attempt; it does not certify compatibility. The historical
native evidence below remains specific to OpenCode 2.4.3.
Use an exact runtime-returned directory string and a preallocated fixture root
session ID. No defaults for production deadlines are selected. Options must be
positive integer milliseconds with default <= max <= 30 minutes. The intended
root is a top-level kael and the only targeted children are nox and kovan in the
same location. This is a fixture identity boundary, not a proof that role names
alone establish managed Olympus provenance in a real global installation.

Other tools, other agents and other missions are unchanged. Within the fixture
an unidentified or mismatched owner, Code Mode, foreign workdir, malformed
input or excessive timeout is rejected before native execution. The original
command is unchanged; the hook sets background true and a positive timeout.
An explicitly longer deadline is not silently reduced. The native tool retains
its normal authorization and execution responsibility; the spike grants nothing.

**Trade-off:** even a quick foreground shell returns a background
acknowledgement. That can increase handoffs, context, latency and token cost,
and affect scripts that depend on immediate terminal output. Do not ship the
spike as-is or extend it to Atlas, all providers, or production workspaces.
Compare this design with an event-driven guard that keeps foreground semantics.
The public V2.4.3 plugin context does not expose experimental.job.cancel;
do not gain it by reading service credentials or opening general model API
access. A narrow supported transport or upstream hard-deadline support would
need separate design review if the spike is unsuitable.

## Deterministic checks (no model)

Run from the source checkout:

```sh
node tests/external-work-ownership/test-native-deadline-prototype.mjs
```

These test the hook's exact input transformation, fixture options, ownership,
isolation and invalid-input cases. They are not an OpenCode integration test.

## Native experiment gate (not run)

Use the independently qualified NativeLab isolation path (VS1B), Windows first,
with the exact stable runtime and a local deterministic provider (no paid
model). Establish the actual plugin/tool-hook provenance before executing shell.
Use a short successful direct shell, an intentionally long finite shell
(including a wrapper waiting on a child without an internal timeout), an
explicit background timeout, and an independent sibling fixture. Use small
fixture deadlines, not product defaults. Compare baseline foreground with
the transformed call, actual native payload, job/shell IDs and terminal
notification, root and child outcomes, process and descendants, and unrelated
work survival. Include DENY/ASK rejection; verify no unauthorized spawn or
changed permission. Bound the external test harness itself and own its cleanup.
Record elapsed time, number of resumed model turns/requests, and any context
overhead, with a clear failure/NOT_RUN result if evidence is incomplete.
Do not start the real incident again, modify an active profile, auto-merge,
or publish a release.

The remaining requirements for #242 include safe continuation after lost
notifications, handling other legitimate shell roles and job types, ownership
across restart/reload, process-tree termination on Windows, and deciding whether
a separate watchdog is necessary. This spike intentionally does not implement
those mechanisms.

## C2 evidence and C3 decision boundary (2026-12-01)

[Native Windows CI at 619fb06](https://github.com/Edulynch/OpenCode-OlympusAgents/actions/runs/46689127660/job/142791306383)
passed the real direct tool and fixture hook, positive deadline (4000 ms,
observed 4069 ms), independent control, identified-process termination, and
child/parent notification and resumption with a deterministic local provider.
This supersedes the initial NOT_RUN description above only for those
properties. Full process-tree, shell-specific permission negatives, restarts,
Code Mode, and product provenance remain unqualified.

### Foreground hard deadline feasibility

Reviewed the exact v2.4.3 public
[Effect tool transform](https://github.com/anomalyco/opencode/blob/v2.4.3/packages/plugin/src/effect/tool.ts),
[Promise adapter](https://github.com/anomalyco/opencode/blob/v2.4.3/packages/plugin/src/promise/adapter.ts),
[shell plugin domain](https://github.com/anomalyco/opencode/blob/v2.4.3/packages/plugin/src/effect/shell.ts),
and [native shell executor](https://github.com/anomalyco/opencode/blob/v2.4.3/packages/core/src/tool/plugin/shell.ts).
The executor clears the process timeout before spawning ordinary foreground
calls and clears it again on background handoff. A transform could supply a
cancellation signal while the original call remains active, but that is not a
persistent deadline after manual/automatic handoff or reload. The public shell
domain only registers create.before; no exact shell stop/retime/job-cancel
capability is exposed by the public plugin context. Session interrupt is
broader than cancelling one owned shell. Do not fake automation context, rewrite
command strings to bypass shell permissions, obtain service credentials, or
ship an active-call timer as a durable guard.

**Decision:** no fully qualified foreground-preserving solution using the
examined public contract. Do not implement another speculative watchdog. Use
the already demonstrated explicit-background hard deadline as the conservative
candidate for product design. C3 has since produced historical one-sample
lifecycle evidence; C4+ permission/provenance, scope, policy and recovery gates
remain open. A future supported native hard-deadline feature can reopen the
decision.

### C3 comparison — historical evidence

Hosted run [46693919946](https://github.com/Edulynch/OpenCode-OlympusAgents/actions/runs/46693919946)
passed the C1 hook contract, C2 native experiment, and C3 comparison on PR #243 at revision
`dfb0c21a3f608c0b184f38bbca8f1a6459e3cdf3`. This is historical evidence for
that exact revision, not qualification of a later head.

The C3 portion ran one fresh Kovan foreground control and one fresh guarded
child, each issuing the same finite 1500 ms sleep with a 10000 ms requested
budget against the deterministic local provider. The assertions covered natural
exit 0, exact session/shell identity, the foreground output marker versus the
guarded shell notification, a final assistant response, successful idle, and
the marker process no longer matching its recorded PID/start time. The harness
reported shell duration, reconciliation duration, completed assistant
transcript-message counts, and shell-notification counts. A completed-message
count is not an inference count, provider-request count, or token-savings
measurement.

One sample per mode is directional lifecycle evidence only: it is not a
statistically valid latency benchmark or a measured performance advantage.
The foreground control was top-level; parent traffic is excluded. The native
ASK/DENY probes in this workflow concern `external_directory`, not shell
authorization. This run does not establish interactive UI behavior, hosted
provider performance, general process-tree termination, production provenance,
or qualification of the current changed head.

NativeLab #3/#4 are independent research backlog, not a gate for OlympusAgents.
Use the existing ephemeral Windows CI harness. No changes to production prompts,
permissions, installed plugins, configuration, releases or NativeLab. C3
comparison is recorded above only for the historical revision; rerun FAST,
Security, and the isolated native workflow on the exact candidate that is
published. Do not treat the prior run or an unchanged-retry FAST pass as fresh
evidence for that candidate.
