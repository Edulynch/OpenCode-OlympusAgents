# Working with Olympus

Start with the quick guide in [English](../README.md) or [Español](../README.ES.md). This guide explains task commands and workflow boundaries. Olympus coordinates agents within OpenCode; configure model access in OpenCode as usual.

## Try a task

### First task in a plain Git project

Use a disposable local Git repository and a real OpenCode session with
OlympusAgents (Kael) already available and an already usable model. The project
itself needs no Olympus checkout, project-scoped setup, or extra harness. Do not
grant blanket permissions; handle any native permission request through
OpenCode's normal scoped UI.

In the repository root, create these two files:

`status.py`:

```python
def format_status(status, detail):
    return f"{detail} | {status}"
```

`test_status.py`:

```python
import unittest

from status import format_status


class StatusTest(unittest.TestCase):
    def test_status_precedes_detail(self):
        self.assertEqual(format_status("READY", "2 items"), "READY | 2 items")
```

Run `git init` and `git add status.py test_status.py` to record the baseline
without committing. This test should fail before the change:

```sh
python -B -m unittest -v test_status.StatusTest.test_status_precedes_detail
```

Give Kael this task without naming a worker:

> In this disposable Git project, change `status.py` so status appears before
> detail while preserving the ` | ` separator. Only `status.py` may change. Run
> `python -B -m unittest -v test_status.StatusTest.test_status_precedes_detail`,
> report the observed result and exact diff, and do not commit.

Afterward, independently rerun the test and inspect the result:

```sh
python -B -m unittest -v test_status.StatusTest.test_status_precedes_detail
git diff --check
git status --short
git diff -- status.py
```

Expect one passing test, a clean whitespace check, and only the intended
formatter change in the diff. Record the actual OpenCode version, model, test
output, and diff; this fixture does not establish behavior beyond that run.

### Build something

Open OpenCode in your project and describe the outcome:

> Create a Flutter habit tracker. Start with a simple home screen, local storage, and one test for the save flow. Ask me before choosing an external database.

### Diagnose and fix

> Find why this API responds with HTTP 500 for valid input. Reproduce it, fix the cause, and run the tests relevant to the changed module.

### Ask for independent work

> Review these independent modules for reproducible issues. Fix confirmed bugs,
> preserve required checks, and summarize the results.

Describe the outcome to Kael in plain language. It chooses only useful,
independent work; ordinary tasks do not need a command or forced fan-out.

## Primaries and specialists

The current roster has six stable roles: Kael and Atlas are separate primaries,
and Kael has four specialists. [Olympus Core](../olympus/README.md) defines the
role boundaries.

- **Kael** owns user decisions, execution routing, dependencies, evidence
  reconciliation, acceptance, and task completion. It handles routine lookups
  with scoped project reads, searches and permitted native consultations.
  It delegates edits, shell, Git and tests to Kovan. When Veyra is useful,
  ask for a finding with its source and any gap, usually without full files.
- **Atlas** is a separate read-only primary and advisor for bounded repository
  analysis, architecture, trade-offs, defect hypotheses, and plans. It can
  inspect permitted repository context directly, but it cannot mutate files or
  Git, run tests, delegate children, review a final candidate, or accept work.
- **Kael's four specialists:** Veyra (evidence and discovery), Kovan
  (implementation and normal project Git), Vera (independent review), and Talos
  (security-boundary diagnosis). Kael can also consult Atlas directly.

The stable role IDs are `kael`, `atlas`, `veyra`, `kovan`, `vera`, and `talos`.
The exact captions shown by OpenCode's native agent selector have not been
verified; use the stable IDs rather than treating selector text as a contract.

### OpenCode permission checks

Kael, Atlas, Kovan, Vera and Veyra inherit file read permissions from
OpenCode. A specific read denial in your profile still applies. Talos
works from supplied evidence and denies file reads. Atlas cannot launch
children. A standard OpenCode launch leaves existing workers' permissions
intact when you switch to Atlas. Finish active workers before changing
authority, including commands already running in the background.

After dispatch, Kael can end its turn while the specialist works.
OpenCode sends the result automatically. The native launcher rejects
attempts to resume a child whose latest turn is still active. Wait for
the completion notice before assigning further work to that session.

Kovan has explicit edit and shell permissions for trusted projects.
OpenCode 2.6.7 applies the last matching rule. A global file edit denial
can be overridden by Kovan's agent rules. Apply restrictions to the
session before dispatch and verify effective permissions. File tool
restrictions alone do not limit what a shell command can access.

### Start Kael on Build and Atlas on Plan

The current source uses two launch commands for one OpenCode 2.6.7 installation.
This workflow was tested on Windows. [Install the isolated profile or migrate an existing installation](INSTALLATION.md#isolated-opencode-profile)
first. Open a trusted project and choose the command for your task.

| Command | What opens |
| --- | --- |
| `opencode` | Your original OpenCode client with its own settings, sign-in and history. |
| `olympus --check` | A private local server that verifies the Olympus profile, prints its configuration and database paths, then exits without submitting a prompt. |
| `olympus` | The OpenCode terminal on the verified server with a separate sign-in and history. |

Build and Plan stay available in both profiles. Inside Olympus, they keep their
native instructions and native subagent permissions. They cannot dispatch or
resume Olympus specialists, even through a session grant. Select Kael to coordinate
work with specialists. Kael inherits Build's native instructions and the installed
Olympus rules. Atlas inherits Plan's entry and exit instructions, keeps plans in
chat and cannot delegate or write plan files.

The native launcher checks each Olympus worker against its current parent
when evaluating permissions, before tool calls and on resume. The parent
must still be Kael and both sessions must have identical session rules in
the same order. If the rules differ, leave the worker stopped. Review the
current scope in Kael and start a new child if authorized. Worker forks
cannot substitute for a fresh child. These checks also apply to sessions
created before launch and after a server restart.

The native terminal checks the session and its children before switching
to Atlas. Active turns, running shells (including background shells) and
pending permissions block the switch. The launcher leaves the current
agent selected and never decides an approval or cancels work for you.
Once Atlas is active, the worker checks block further tool calls.

The selector can preview Atlas before you submit. If the terminal shows
`Failed to prepare session` with status `409`, resolve pending requests,
wait for work to finish and retry the draft. After an interruption, wait
for actual exit and check side effects. Status `503` means the launcher
could not verify work state. Check the local server before retrying.

The check runs on the launcher's authenticated loopback connection for
one project. An active shell with no identifiable owner also blocks the
switch. OpenCode cannot account for detached processes it no longer
tracks. Direct connections, other servers and internal plugin actions
are outside this terminal check.

When a command would also leave an unauthorized process running, Kael
sends a fresh Kovan session only the facts needed to explain the risk and
suggest an alternative. For example, asking for one report does not
authorize an updater that keeps writing to the cache.

With `olympus`, Kael sends each `ANALYSIS_ONLY` assignment
to a fresh Kovan, Veyra, Vera or Talos session. Supply only the approved
facts needed for the question. The launcher rejects reuse and saves and
checks an OpenCode session rule denying every tool, including file reads,
before the first model turn. Missing or ambiguous Kovan modes also block
execution. Start a separate fresh session for authorized work.
`SCOPED_WORK` still requires the usual permissions.

The saved denial survives restart without Olympus, compaction and forks.
The marker alone cannot impose it outside the launcher. Existing sessions
are unchanged. Normal agent and project instructions still apply. The
rule cannot stop a trusted client from rewriting session permissions
or revoke work already running elsewhere. Atlas delegation stays disabled.

For `SCOPED_WORK`, Veyra and Vera inherit file reads and searches, including
any narrower project, user or session restrictions. Veyra can look up
documentation when authorized. Vera keeps web access disabled. Both roles
deny native session and worktree management, media generation, classification,
file changes, shell execution and delegation.

These native rules cover named actions. An extension can expose a tool
under a different name. Review the installed extensions before assigning
work, or use a fresh `ANALYSIS_ONLY` session for supplied evidence alone.

The native launcher also checks the request to Kael, the Kovan assignment
and the shell call. Explicit limits such as `no ejecutes nada` or
`do not execute anything` can force analysis despite a scoped assignment.
An exclusive instruction such as `Do not run any command other than
node --version` keeps the scoped assignment subject to native permissions.
The wording grants no permission and does not enforce an allowlist.
Use session rules to restrict the actual command.
For a requested continuing effect, Kael includes `PERSISTENT_EFFECT` in
the handoff. A background shell, recognized descriptions of recurring work
and launch commands such as `Start-Process` or `docker run -d` also trigger
the native OpenCode `shell` permission. The **Shell command** dialog
shows the command, a risk explanation for Kovan and the working directory.
Use **Ctrl+F** to expand the request if needed. Review all three before
choosing **Allow once**. Choose **Reject** to stop the call. The launcher
supplies no pattern for saving this decision. Existing shell permissions
still apply and can separately prompt or deny the operation. Configure
command restrictions on `shell`, including any previously configured
only for `olympus_persistent_shell`.

Detection uses specific English and Spanish phrases and command patterns.
Even a waiting `Start-Process` may prompt. Scripts, aliases and unfamiliar
wording can hide effects. Use an interactive session for review and avoid
unattended permission overrides. This check covers Kovan shell calls through
the launcher. It cannot supervise a process after it detaches.

Kovan waits for required work to finish. If you want an independent
process to stay running after the task, explicitly authorize that outcome
for the specific process. Kael passes that scope to Kovan and reports any
remaining or unverified process, its purpose, known identifier, possible
effects and how to check or stop it safely. These are agent instructions.
The launcher cannot enforce them for processes outside OpenCode's tracking.

On Windows, a launcher can return exit code zero while its child process
continues writing files. Restarting the OpenCode server can leave that
child running. For work that must finish before switching, keep the
command in the foreground or use `Start-Process -Wait` in PowerShell.
If a process was already detached, verify its exit and check its effects
before selecting Atlas.

When Kael delegates to Kovan, direct foreground shell calls include the
exit code observed by OpenCode. Kael also receives a separate summary in
completion order with the last 64 calls and the number omitted. A zero
code still requires checking the requested result. Missing or conflicting
codes are unknown. Background launches are pending and Code Mode is outside
this report. The launcher keeps up to 128 active child records and 128
recent reports in memory. Restarting the server clears them.

For a single nonsecret literal check, Kael can include one
EXACT_COMMAND line in Kovan's assignment. The launcher compares the
native shell input with that literal and reports whether the call
finished in the foreground without a working directory override.
The comparison binds the input to the assignment. Kael still checks
the assignment against the user request. It grants no authority and
the report includes neither command text nor shell output.

For independent review, Kael passes Vera the candidate and the relevant
native results. The launcher records up to 32 relative edit paths per
attempt, with the number of shell results received before each edit.
Missing or truncated edit metadata is flagged. A later edit may require
another authorized check.

When a named file must stay unchanged, Kovan can use authorized native
reads before editing and after testing. The launcher compares the observed
text for up to 32 baseline paths and reports equality without including
file contents or digests. A missing comparison leaves that question open.
Matching reads cannot rule out intermediate changes, side effects elsewhere
or changes by other processes. Vera may still require a separate comparison
when acceptance depends on the state of the entire workspace.

Both profiles load the project's own configuration, commands and plugins.
A project that installs agents locally can still expose those agents to either
client. Use a trusted checkout and restart after changing configuration.
The temporary native instructions and authenticated loopback server last for
the Olympus process. Exit the terminal normally to stop the server.

If verification fails, the terminal stays closed. Check the exact OpenCode
version, run `olympus doctor --scope global` and review local overrides.
The launcher rejects an existing `OPENCODE_CONFIG` or `OPENCODE_CONFIG_CONTENT`.
Use a separate terminal without these overrides only after checking that the
Olympus profile includes the restrictions you need.

## Task results and handoffs

For operational updates, use localized human-facing **Status** followed by a
concrete **Result** (one concise line may combine them, status first). Add
**Verification/Evidence** when checks materially matter, naming each relevant
check and its state, including checks not run. Include **Blocker** only when
one exists; finish with **Next** only when useful. These labels are for people,
not internal handoff fields. Exact `EXPECTED_OUTPUT` takes precedence, while
ordinary conversation and direct answers stay natural. Say IN PROGRESS when
required work is active and FAILED only for an observed failure. Describe
unknown execution in prose; never say idle unless that state is known.

The examples use one small change: move the status text before details in
`src/task_summary.py`.

**Required checks passed; optional smoke skipped**

> Status: Complete and idle — Result: `src/task_summary.py` now puts status before details.\
> Verification: `tests/test_task_summary.py::test_status_precedes_details` passed; optional CLI smoke was not run.

**Required check pending**

> Status: Partial — Result: the status-first change is implemented.\
> Verification: required `tests/test_task_summary.py::test_status_precedes_details` has not run; no test process is active.\
> Next: run `python -m unittest discover -s tests -p test_task_summary.py`.

**Required check blocked**

> Status: Blocked — Result: the change is implemented, but acceptance is not verified.\
> Verification: required `tests/test_task_summary.py::test_status_precedes_details` could not start; no pass/fail result exists.\
> Blocker: Python is unavailable in the test environment.\
> Next: restore the test environment and run the required test.

### Kovan result example

After the same small code change, Kovan reports through its existing result contract:

```text
STATUS: SUCCESS
SUMMARY: Put task status before its details.
CHANGES: Updated the existing task-summary formatter.
FILES: src/task_summary.py
TESTS: tests/test_task_summary.py::test_status_precedes_details — PASS; optional CLI smoke not run.
ACCEPTANCE: Status leads; existing details remain.
RISKS: None identified.
BLOCKERS: None.
RECOMMENDATION: ACCEPT
SCOPE_COMPLIANCE: PASS
OUT_OF_SCOPE_CHANGES: none
```

The human labels do not change internal handoff fields, existing authority or
completion gates. Kovan runs assigned focused checks; Kael retains root
completion.

<a id="parallelism"></a>

## Ordinary workflows

| Policy | Selection | What changes |
| --- | --- | --- |
| **Adaptive default** | Any ordinary task | Kael adapts concurrency to useful, ready, independent work. Its prompt ceiling defaults to 10 direct children per root session and is configurable from 1 to 20. The ceiling is a limit, not a target or native scheduler guarantee. |

Only one mutative writer may use a worktree at a time. Parallel writers need
isolated worktrees and non-conflicting refs and shared resources; disjoint file
paths in one worktree are not enough.

For ordinary implementation, use one scoped writer in the primary's authorized
native checkout. OpenCode linked children inherit that location; assigning a
worktree path does not move the child or grant edit permission. Serialize rather
than create extra worktrees merely to fill unused parallel capacity. When
isolation is materially necessary (for example, editing a loaded plugin),
establish a supported native writer route in the isolated checkout/profile
before dispatch.
If a linked child cannot run there, the operator can start a separate authorized
primary there. Do not move a live session, edit protected paths, or substitute
another tool after a native denial. Ordinary in-scope operations do not need a
separate permission probe.

### Task entry and limits

Olympus provides no task slash commands. Describe the requested outcome to Kael
in plain language. Atlas can be selected by its stable ID for direct, read-only
advice; it does not spawn children or authorize execution. Native selector
captions are unverified, so the stable role IDs above are the supported
identifiers.

Concurrency stays adaptive under the existing dependencies, ownership,
permission, validation, and completion gates. A ceiling of 10 is the default
prompt limit; users can configure it from 1 to 20. It does not add a scheduler,
force fan-out, or combine separate root sessions into one quota.

Optimization requests use the ordinary task workflow: resolve material user
choices before implementation and report `BEFORE`, `AFTER`, `DELTA`, `TARGET`,
and `CORRECTNESS` only when measured.

## Contextual maintenance and ownership

- **Kael orchestrates** work inside OlympusAgents and other projects using the same normal team. There is no separate maintenance role or task command.
- **Project-owned OpenCode extensions** (skills, plugins, custom agents and commands) can be implemented by Kovan in the assigned scope. Managed files are protected; project OpenCode config needs explicit scope and the applicable native decision. Candidate rendering in the OlympusAgents source worktree is not installation.
- **The user owns product decisions.** Kael checks project identity, scope and feasibility before involving specialists; it cannot silently expand authorization.
- **Readiness comes before expensive work.** Kael groups foreseeable material decisions, reuses authority already granted, and continues useful independent work when a workstream is blocked. Native permission questions remain with the host.
- **OpenCode owns runtime execution.** Sessions, subprocesses, tools and permissions belong to the host; Olympus coordinates and reconciles results. Do not interpret static tests as live provider/runtime guarantees.
- **OpenCode is the only currently supported runtime.** Historical Codex behavior is not a support or compatibility promise; see the [capability contract](HARNESS-CAPABILITIES.md).
- **Optional native `/goal`** is chosen by the user when available; it is not silently invoked or required.

The present product direction prioritizes Flutter/Android and 2D games with Flame while retaining websites and other software projects. You do not need to install the wider OlympusSuite to use OlympusAgents. Further implementation detail lives in [Development](DEVELOPMENT.md) and [Roadmap](ROADMAP.md).
