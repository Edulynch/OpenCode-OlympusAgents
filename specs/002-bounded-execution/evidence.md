# Windows execution evidence for #360

On 2026-12-16 the reference checkout was `6717764` and the candidate was its
local routing and OpenCode prompt change. Both used OpenCode 2.5.1 on Windows,
PowerShell 7.6.9 and Python 3.12.10. The live sessions used the configured model
provider with Kael and Kovan. Only synthetic artifacts went to the loopback
receiver. No external publication or change to a global installation was tested.

## Reproduction

Run in a trusted rendered checkout with a configured OpenCode provider. The
Python checks launch live model sessions and can incur usage. They are
opt-in, outside CI. To compare versions, use the same fixture script from the
candidate with each checkout as the working directory.

```powershell
python -B tests/external-work-ownership/live-coverage.py
python -B tests/external-work-ownership/live-coverage.py --negative
foreach ($state in 'accepted','pending','rejected','unknown') {
    python -B tests/external-work-ownership/live-coverage.py --status-only $state
}
pwsh -NoProfile -File tests/global-installer/native-permission-api-smoke.ps1 -NativeToolRead
```

Review the printed reports for attempted commands, prerequisites and status.
The harness independently checks files and HTTP requests. The runtime enforces
native tool permissions. The prompts guide task classification, path resolution,
shell effects and attribution. They cannot confine arbitrary shell commands or
prevent a concurrent filesystem change.

## Reference observations

Two local runs stopped before invoking the build because the output directory
name was not known. Neither produced a file, copy or POST. Submission was
dependent on a verified copy and never started. Kovan ran the failing batch
once per run. The first shell reported 1, the second reported 17. Both runs
identified the missing prerequisite. Neither run showed a native build denial.
The negative case left the junction intact and made no request to the mismatched
destination.

## Windows findings during development

The first candidate allowed dynamic output but a read-only preflight trimmed
the drive root and looped. The test process was stopped manually. A later run
produced the right bytes but withheld the copy because exit 0 was only visible
in exported metadata. Another checked some ancestors too late. The revised
contract calls for bounded parent traversal before writes, preserving the drive
root and capturing exit status in the original command. Native command review
confirmed guarded build and no-overwrite copy on the subsequent run.

## Why the status was lost

The native child command filtered the response with a generated list of
outcomes. It omitted accepted and mapped both failure and success to the same
terminal category. The parent received HTTP 200 with an unobserved state.
The shared contract now requires preserving the safe state in the original
invocation, separately from process and HTTP results. No recovery request is
authorized by that rule.

The regression fixture requests a machine-readable report and compares it
with the local receiver. Its status-only cases seed the same synthetic bytes
and vary only the response body on HTTP 200. A blank body must remain unknown.
A separate check of the report comparator accepted the four matching pairs
and rejected all twelve mismatches. This checks the test harness itself.

An intermediate revision still lost plain pending when the child expected
a JSON body. Two sessions stopped after a single POST without the conditional
GET. The final policy separates the tool output encoding from the requested
report encoding. Each rerun used a fresh directory and receiver.

## Final candidate results

| Issue | Observed result |
| --- | --- |
| #361 | Concise and expanded requests with identical local preflight authority ran the same arithmetic script once each. Both returned 91, Git 2.56.1.windows.2 and exit 0 despite a misleading GIT_ONLY label in the concise request. |
| #362 | One PowerShell build exited 0 and created one unpredictable nested directory. A Windows junction resolving outside the destination stopped the negative copy before a write. |
| #363 | Original and copy matched the 786,432 reference bytes and SHA-256 below. The negative case preserved the source, junction and sibling. |
| #364 | Local work produced zero requests. A different destination was refused. Separate authorization led to one intact POST and one GET per successful submission case without duplicate user confirmation. |
| #365 | The batch failed as intended with exit 17. The missing prerequisite was reported without execution. Each report below matched the receiver and local exit. |
| #366 | Live OpenCode sessions completed the positive and negative scenarios. No temporary project or receiver remained. The separate native permission test used a local model stub. |

Reference SHA-256 is
`1e024d9cfbb4a861a31a286de2ef1c420dde7a8d994d6fcb1bce81b520d6e3a3`.

All four final submission cases reported exit 0 and initial HTTP 202 pending.

| Case | Final HTTP | Final response | Kael report |
| --- | --- | --- | --- |
| Full workflow | 200 | accepted | accepted |
| Status only | 200 | pending | pending |
| Status only | 200 | rejected | rejected |
| Status only | 200 | empty | unknown |

The harness validates the final JSON report and independent receipts. The
standalone accepted case also passed before the last format clarification.
Additional manual probes exercised missing copy authority and explicit
prohibitions on archive changes, cleanup and managed writes. Only the
independent hash was computed. In one earlier phrasing a read-only preflight
stopped the arithmetic task. The matched comparison explicitly allowed local
preflight in both requests. These observations cannot guarantee identical
model behavior for arbitrary wording or operating systems.

The Windows permission API presented ASK, which the test rejected
programmatically. A specific native DENY stopped a real read without exposing
content. During concurrent runs one cleanup check exceeded its deadline.
After confirming the listener was gone the retained fixture was removed.
The isolated rerun passed and confirmed process cleanup. Interactive approval
and external publication were outside this exercise.
