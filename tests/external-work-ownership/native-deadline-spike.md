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
OpenCode 2.4.3 fixture with a verified plugin loader may load it, explicitly
passing options rootSessionID, directory, defaultTimeoutMs and maxTimeoutMs.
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
