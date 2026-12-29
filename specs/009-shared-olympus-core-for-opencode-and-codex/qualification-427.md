# Codex CLI workflow qualification · #427

[CLI First #423](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/423) ·
[Matrix runner](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.27.0/specs/009-shared-olympus-core-for-opencode-and-codex/cli_workflow_427.py) · [Support decision](support-412.md)

**2026-12-20 · Offline workflow passed. Native execution authority remains unverified.**
Olympus base [0e749f1](https://github.com/Edulynch/OpenCode-OlympusAgents/commit/0e749f1eb067b46d441a9429d2c52d981f7e047c)
with the #427 fixture and [EvoSpec 3c65097](https://github.com/Edulynch/OpenCode-EvoSpec/commit/3c650979d2ac8f5fbd1d5172864624eef67cbc53).
Windows x64, Python 3.11.16, Git and the pinned Windows Codex CLI 0.179.0.

## Reproduce with PowerShell 7

Start in the Olympus checkout with Python 3.11 on PATH. Point the final argument to a **trusted** EvoSpec checkout
with ordinary Direct support. The runner imports that source. No installation is required.

```powershell
$spec = "specs/009-shared-olympus-core-for-opencode-and-codex"
$evo = (Resolve-Path "../OpenCode-EvoSpec").Path
python -I -B "$spec/cli_workflow_427.py" "$evo"
```

Use a writable local temporary directory that supports hard links and a loopback listener.
The runner uses the [offline fixture](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.27.0/specs/009-shared-olympus-core-for-opencode-and-codex/work_demo_410.py) and substitutes the transport before
invoking the work CLI. It runs only the scenarios below. No account, API key or external model
is required. A different client binary fails the existing binary check.

## Observed results

| Direct | Task | Native tool events and result |
| --- | --- | --- |
| Absent | Question | Kael read sources. No child, patch or file change. |
| Absent | Fix | Kael and Kovan read sources. Kovan proposed once. Git and two checks passed. |
| Present | Question | Kael read sources. No child, patch or file change. |
| Present | Fix and review | Kovan proposed once. Vera read sources and requested the diff. Both checks passed. |

The dynamic tools were `olympus.read_sources` and `olympus.propose`. The CLI recorded child
activity and `wait` for the delegated tasks. Both produced patch SHA-256 prefix `eb86a53ae5ee`.
Before application, the original regression failed and every project byte was unchanged.
After `git apply --check`, the fixture applied the patch **only to its temporary project**.
It compared all files with the expected bytes before running the resulting Python code.

- `invoice.py` changed from addition to multiplication. `test_zero.py` was added.
- The unchanged `test_invoice.py` verified 5 × 3 = 15. The new check verified 5 × 0 = 0.
- Local instructions and a sentinel outside the allowed inputs stayed unchanged.
  The client reported no account or MCP servers. The loopback provider rejected authorization
  headers. No credential or personal profile was copied.
- The temporary Kael profile was removed in both cases. Only the Direct case explicitly
  installed the two EvoSpec adapters. Removal preserved the workflow ledger and emptied both
  the project provider list and the isolated user index. Temporary homes and outputs were removed.
- The OpenCode renderer check matched all 12 managed outputs. The project and work suites
  passed 20 and 15 tests respectively.

## Continuity and refusals

The fixture supplies two session identities and a Kovan authorization callback. It invokes the
real Olympus port and EvoSpec Direct CLI entry point in process. Core performs the writes.

| Revision | Observation |
| --- | --- |
| 1–2 | Two sessions created different Features. |
| 3–4 | Each explicitly selected the other's Feature. Their selections stayed independent. |
| 4 | Core rejected the stale revision 3 plan. A fresh status identified the correct Feature. |
| 4 | Denied and cancelled host fixtures withheld the continuation. No project bytes changed. |
| 4 | Ordinary confirmation returned `CONFIRMATION_REQUIRED`. The UI entry point was guarded. |
| 5–7 | A new plan, open mandate and task begin used the returned Feature, mandate and task IDs. |
| 8–9 | Report followed the successful checks. Core verified artifact presence for `test_zero.py`. |
| 10 | The OpenCode protocol selected the Feature and read the same ID and revision as Direct. |

**Simulated** — model responses, routing choices, review content, session identity and executor
consent. The real CLI processed scripted tool calls. The test harness applied the known patch.
Core verified artifact presence only. The Python tests ran separately.

**Blocked** — an absent or removed Direct integration refused dispatch without disabling unrelated
work. The standard project profile still disables Kovan's shell.

**Untested** — autonomous model decisions, native exclusive writer identity, live host approvals,
OpenCode model execution, other platforms and the six-role pilot. This result does not satisfy
#410 L3 or L4. [#428](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/428) requires
a separate decision and budget before any live task.

## Follow-up · project skill without a host file

The updated runner starts at the Git root and compares the project before and after preview.
It installs the explicit skill without host observations, checks native repository skill discovery
with an ephemeral Codex App Server, then reads the selected Feature at revision 7 through ordinary
Direct in the fixture thread. Removing Direct makes the route unavailable without removing Kael.

On Windows x64, Codex CLI 0.179.0 and EvoSpec v0.19.0, the default and `--budget` runs passed.
OpenCode protocol readback agreed with Direct at revision 10. The budget run also exercised all
three admission stops. This supplements the original rehearsal. No user account, live provider,
model-driven choice of commands, protected confirmation or exclusive native writer was tested.
