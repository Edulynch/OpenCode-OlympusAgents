# 🧪 Try the Codex adapter

[🏛️ Overview](../../README.md#codex) · [🌐 Español](codex-es.md) · [📋 Support decision][decision]

**Start from the terminal.** Desktop is optional. Choose the path that fits your task.

| Goal | Where to start |
| --- | --- |
| 💬 Use Codex normally | Run `codex` at the project root. Your session controls access and approvals. |
| 🧭 Start with Kael | [Choose automatic guidance or the explicit skill](#kael). |
| 🛠️ Request a Git patch | [Preview selected files](#work) with `olympus codex work`. |

Only the last path uses the isolated proposal workflow. OpenCode remains the supported runtime.
Full six-role execution in Codex still needs qualification.

🔎 [Assess one native request](../HARNESSES.md#assess-one-native-task-offline) with
`olympus codex assess`. Review a local diff or check the proposed actor, task, path and
reported permissions. This offline check never authorizes a write.

🧪 [See the offline workflow with and without EvoSpec Direct][offline-workflow].

[offline-workflow]: ../../specs/009-shared-olympus-core-for-opencode-and-codex/qualification-427.md

<a id="work"></a>

## 🛠️ Work on existing code

From this checkout, use PowerShell 7, Python 3.11+ and Git. You can preview without a Codex account.
For the native demo and tasks, use the tested Windows x64 build of Codex CLI 0.179.0 on `PATH`.
A different executable stops before login or dispatch.

With the installed CLI, use `olympus` in place of `py -3 -I -B $cli`. The demo requires a checkout.

### 🧪 Try the offline demo

```powershell
$spec = "specs/009-shared-olympus-core-for-opencode-and-codex"
py -3 -I -B "$spec/work_demo_410.py"
```

The real local client talks to a scripted provider. A failing invoice test becomes two passing tests
after the demo applies a known patch to a temporary copy. No account, quota or personal settings.

### 🔎 Choose files and preview

```powershell
$cli = (Resolve-Path ./scripts/olympus_cli.py).Path
$project = (Get-Location).Path
$job = @("codex", "work", "--target", $project, "--context", "olympus/project_version.py",
         "--new", "tests/harness-core/test_version_cases.py",
         "--task", "Add unittest cases for invalid versions with leading zeros.")
py -3 -I -B $cli @job
```

Replace `$project`, the paths and the task for your own repository. Repeat flags as needed.

| Option | What the team can use |
| --- | --- |
| 📖 `--context` | Read an existing file. With only context files, ask a question or request a review. |
| ✏️ `--file` | Propose replacements in an existing file. |
| ➕ `--new` | Propose a file at a path that does not exist yet. |

Choose up to 24 relative UTF-8 text files with consistent line endings, 128 KiB total.
Use ordinary local paths. Hidden files, links and common credential filenames are excluded.
Check the contents yourself for secrets. Include project instructions as context if needed.

### 🔐 Run only when ready

**These steps use a real account.** The native login opens a browser and stores a separate session
under `%LOCALAPPDATA%\OlympusAgents\codex-work`. Sign in once. Keep the directory private.
Your default Codex profile, OpenCode, Engram and EvoSpec stay separate.

```powershell
py -3 -I -B $cli codex login --execute
```

`--run` shares the request and selected files with Codex. It consumes ChatGPT quota.
Before opening a thread, Olympus checks that the Windows MXC sandbox is ready and that
Codex reports a read-only workspace with networking disabled. It checks the Luna model,
requires explicit permission to use included quota and refuses available paid credits.
The five-minute session limit does not cap tokens or guarantee billing.
One [live task](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/428) passed with Luna.

```powershell
py -3 -I -B $cli @job --run
```

Kael coordinates. All specialists can read the same input. Only Kovan can submit a proposal.
Reviews are advisory. Olympus checks the selected files before sharing them, accepting edits
and exporting the patch. Replacing a file, even with identical bytes, stops the task.
In a Git repository, the current commit must remain available and unchanged.
Commit the initial revision before starting work in a new Git repository.

Every run checks the native agent, turn, Windows sandbox and subscription before each request.
Olympus checks the active ChatGPT workspace using the account and quota responses. If the
workspace changes, cannot be identified or the two responses disagree, the task stops.
All participating roles share one queue. A missing receipt stops the next request.

### 🎛️ Share a budget between Kael and Kovan

Add `--budget REQUESTS INPUT OUTPUT` to limit the team to Kael and Kovan.
Preview the limits before adding `--run`. For example, to allow up to eight model requests
with thresholds of 90,000 input tokens and 4,000 output tokens, use

```powershell
py -3 -I -B $cli @job --budget 8 90000 4000
```

The request count is a limit. The last response can cross either token threshold.
Use these controls for a single run. Separate invocations keep their own totals.
If you need an absolute token or spending ceiling, stay in preview.

Use `--json` to see `usage` and `receipts_complete` after a run. The optional thresholds appear in
`budget`. Missing usage or an incomplete receipt list means the total is unknown.
A blocked session exports no patch. If Kovan already submitted a proposal, the
`proposal_receipt` field preserves its SHA-256 digest. You cannot apply a digest or use it
as proof that the session finished.

### ✅ Review and apply

From your project root, use the exact PowerShell commands printed by Olympus. Inspect the patch,
run the Git check and decide whether to apply it. Run the project's tests yourself.
Delete the temporary patch when done. It can contain private code.

To sign out of the separate profile, run

```powershell
py -3 -I -B $cli codex logout --execute
```

The project profile and Studio preview below are optional for `olympus codex work`.

## 🧭 Choose your setup

| Surface | What you can verify |
| --- | --- |
| OpenCode V2 | The [supported team](../HARNESS-CAPABILITIES.md), profiles and extensions |
| Studio Web | Switch platforms and preview files in a temporary project |
| Codex CLI 0.179.0 on Windows | Scoped proposals, project setup and limited [pilot evidence][pilot] |
| Codex Desktop on Windows | No independent qualification |
| Linux CLI or WSL | No native team qualification on either platform |
| Global Codex CLI | Personal instructions and five agent files. Hosted Codex is outside this preview. |

🛡️ The Windows lab cannot confirm that a specialist received a neutral request. The client marks
the initial task as encrypted. Passing file checks cannot certify what agents saw or could do.
See the [pilot limits][pilot] and [permissions matrix][permissions].

## 🌐 Start with Studio Web

From this checkout, use Python 3.11+, Node.js 24+ and npm. Allow npm to prepare the web dependencies
on first use. Select **Codex** in the sidebar, then **Review changes**.

```powershell
python -B -m olympus profiles --web --sandbox
```

Switch back to **OpenCode** to resume your draft. **End web session** discards the sandbox.
The [Studio guide](model-profiles.md#codex-studio) covers themes, language and project selection.

## 🧩 Meet the team

The Codex profile is fixed. Your OpenCode models, extensions and concurrency settings stay in place.
A normal Codex session keeps its own primary model. The isolated trials used Luna for Kael too.

| Agent | Role | Model | Effort |
| --- | --- | --- | --- |
| 🧭 Kael | Sole coordinator | Session model | Inherited |
| 🗺️ Atlas | Planning advisor | `gpt-6-luna` | `medium` |
| 🔎 Veyra | Explorer | `gpt-6-luna` | `low` |
| 💻 Kovan | Developer | `gpt-6-luna` | `medium` |
| ⚖️ Vera | Independent reviewer | `gpt-6-luna` | `high` |
| 🛡️ Talos | Security reviewer | `gpt-6-luna` | `high` |

🔒 The editor used by Kovan in the Windows lab handles one approved test change. The project
profile alone provides no such editor. A missing model or incompatible effort blocks the preview.

<a id="kael"></a>

## 🧭 Choose how Kael starts

💬 **Adaptive · global Kael.** Paste a function and ask for a small, low-risk correction.
Kael can suggest a diff in chat and should label it unverified. For changes across files,
sensitive work or tasks requiring tests, the guide tells Kael to delegate to Kovan. If that
is unavailable, Kael should explain the blocker. The global profile does not apply changes.

🔒 **Strict · Kovan proposal.** [Request a patch](#work) with `--file` or `--new`.
Olympus exports a patch only after verifying that Kovan submitted it for this task.
Review the patch itself before applying it. Using only `--context` keeps the task advisory.

🔎 Run `olympus codex doctor --global --json` and look for `"delegation_policy": "adaptive"`.
If you have an earlier version, [review the update steps](#update) first.
The project profile and explicit skill retain their instructions to delegate code to Kovan.

🧪 **Global activation requires OlympusAgents v0.21.0 or later.** Check with `olympus version`.
Version v0.21.0 predates adaptive guidance. Check the policy with `doctor` as shown above.
Close Codex and open PowerShell at the root of a trusted Git repository.
Back up your local instructions. These three options work without a manual `host.toml`.

🔎 Choose **one** option. Preview the paths before running the command with `--execute`.
Each option includes five specialists. Automatic setup adds a removable block to `AGENTS.md`.
Keep your own text outside that block. Your model, approval policy and sandbox stay in place.

### 📁 Automatically in this project

```powershell
olympus codex install --default
olympus codex install --default --execute
olympus codex doctor --json
```

### 🌍 Automatically across projects

Check that `CODEX_HOME` points to your trusted personal Codex directory. When unset,
Olympus uses the existing `~/.codex`. Local project instructions still apply.

```powershell
olympus codex install --global --default
olympus codex install --global --default --execute
olympus codex doctor --global --json
```

💬 For either automatic option, start a new `codex` session at the project root.
Ask “What work remains?” directly. There is no profile switch or skill prefix to remember.
Kael coordinates work. For an isolated patch proposal, use [Codex work](#work).

### 🧩 Only when you ask

```powershell
olympus codex install --kael-skill
olympus codex install --kael-skill --execute
olympus codex doctor --json
```

This leaves `AGENTS.md` untouched. Start `codex` and prefix the request with `$kael`.

### 🧬 Connect EvoSpec Direct per project

🧬 **To resume tasks with EvoSpec Direct**, use [EvoSpec][evo] v0.19.0 or later.
You can connect Direct before or after installing Kael. If you already use MCP, check
the EvoSpec guide first. Kael setup never switches your integration mode.

```powershell
evospec integrate codex --direct --dry-run
evospec integrate codex --direct
evospec doctor
```

Repeat the **Olympus doctor** command from your chosen option in the same project.
Even with global Kael, each project needs its own Direct integration.

✅ Look for `Codex readiness: READY (Direct, experimental)`, `matches_source: true` and
`evospec_direct.handoff: native_thread`. Kael also works without Direct.
The diagnostic checks local files. The session must check permissions, available models
and skill discovery when needed. The six-role pilot stays blocked.

💬 Try this in a new session. Only the skill option needs `$kael` before the request.
Sending a request consumes quota.

```text
Resume the active Feature with EvoSpec Direct. Summarize remaining tasks and propose a plan without writing.
```

Codex reads Direct in the primary thread and passes context to Kael. Request ordinary
progress updates explicitly. The thread needs permission and a current revision.
Protected decisions remain pending. Specialist shells stay disabled.

🧰 Outside a recognized root, use an absolute `--target`. The classic `AGENTS.md` profile and
advanced assessment still require [host observations][host]. These examples assume the project root.

## 🔌 Check integrations

[Engram][engram] and [EvoSpec][evo] are optional. Check the default state without connecting to either.

```powershell
olympus codex integrations --json
```

`integrations` lists [reviewed snapshots][snapshots]. A value of `absent` means none was supplied.
Check `evospec_direct.installation` separately. `files_match` means the local skill matches its
manifest. `doctor` can compare [runtime paths and observations][snapshots]. Missing evidence stays
`unknown`. Neither command runs EvoSpec, starts a model or checks live permissions.

<a id="update"></a>

## 🔄 Update or roll back

For the current CLI, preview `olympus codex update` and apply with `olympus codex update --execute`.
For global Kael, use `olympus codex update --global` then `olympus codex update --global --execute`.
In the advanced examples below, replace `@target` with `--global` for global setup.
Use `doctor --global --json` to check it.

Keep the original checkout unchanged. Use a second trusted checkout with revised Codex templates.
Replace `../olympus-next` with its path. Preview first and inspect the file list before each `--execute`.

```powershell
$old = (Resolve-Path "../olympus-previous").Path
$new = (Resolve-Path "../olympus-next").Path
$target = @("--target", (Get-Location).Path)
olympus --source "$new" codex update @target
olympus --source "$new" codex update @target --execute
```

A changed update retains one previous set of file hashes. To restore it, use the exact original
source and the same host observations. Rollback consumes that history. Skip this step after a no-op.

```powershell
olympus --source "$old" codex rollback @target
olympus --source "$old" codex rollback @target --execute
olympus --source "$old" codex doctor --json
```

## 🧹 Remove the profile

Before switching modes, remove the old setup. For a project default or skill, use

```powershell
olympus codex uninstall
olympus codex uninstall --execute
```

🌍 For global Kael, use

```powershell
olympus codex uninstall --global
olympus codex uninstall --global --execute
```

Olympus removes its intact block, owned files and empty directories it created.
Your other instructions and EvoSpec remain in place. Restart Codex after changes.

## 🩺 Troubleshooting

| Symptom | Next step |
| --- | --- |
| Unknown `codex` command | Run the source commands from this checkout. |
| Another Olympus profile overlaps | Remove the old setup in its own scope before switching. |
| A guide overrides Kael | Check `AGENTS.override.md`. Use the project skill to keep it in place. |
| Insufficient budget or unknown model | Check [discovery and model observations][host]. |
| Edited files or pending lock | Stop and compare against your backup. Follow [recovery][recovery]. |
| Doctor succeeds but the pilot is blocked | This is expected. Review the [native limits][pilot]. |

[engram]: https://github.com/Gentleman-Programming/engram
[evo]: https://github.com/Edulynch/OpenCode-EvoSpec
[host]: ../HARNESSES.md#preview-the-experimental-codex-team-offline
[recovery]: ../HARNESSES.md#reversible-codex-project-cli
[snapshots]: ../HARNESSES.md#optional-codex-evidence-from-engram-and-evospec
[permissions]: ../HARNESSES.md#experimental-isolation-and-pilot-gates
[pilot]: ../../specs/009-shared-olympus-core-for-opencode-and-codex/l3-runbook-410.md#native-input-evidence-gate
[decision]: ../../specs/009-shared-olympus-core-for-opencode-and-codex/support-412.md
