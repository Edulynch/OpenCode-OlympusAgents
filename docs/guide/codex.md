# 🧪 Try the Codex adapter

[🏛️ Overview](../../README.md#codex) · [🌐 Español](codex-es.md) · [📋 Support decision][decision]

**Start from the terminal.** Desktop is optional. Choose the path that fits your task.

| Goal | Where to start |
| --- | --- |
| 💬 Use Codex normally | Run `codex` at the project root. Your session controls access and approvals. |
| 🧭 Add Kael to a project | [Preview the offline profile](#kael) with `olympus codex install`. |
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
The client checks for Luna, available subscription quota and no extra credits. The five-minute
session limit does not cap tokens or guarantee billing.
One [live task](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/428) passed with Luna.

```powershell
py -3 -I -B $cli @job --run
```

Kael coordinates. All specialists can read the same input. Only Kovan can submit a proposal.
Reviews are advisory. If the original files change during the request, Olympus withholds the patch.

### 🎛️ Share a budget between Kael and Kovan

Add `--budget REQUESTS INPUT OUTPUT` to limit the team to Kael and Kovan.
Preview the limits before adding `--run`. For example, to allow up to eight model requests
with thresholds of 90,000 input tokens and 4,000 output tokens, use

```powershell
py -3 -I -B $cli @job --budget 8 90000 4000
```

The client waits for the previous usage receipt before admitting another request.
The last response can cross a token threshold. A blocked request ends the session without
exporting a patch. These controls apply only to this session. They do not set a billing limit.
Use `--json` to inspect `budget`, reported `usage` and `receipts_complete` after a run.
Missing usage means consumption is unknown.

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
| Hosted or global Codex | Outside this preview |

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

## 📁 Prepare the project profile

We checked the skill on Windows with PowerShell 7, Python 3.11 and Codex CLI 0.179.0.
Start in a trusted checkout that contains `olympus codex`. Keep this terminal open.
The examples use the source tree so they also work before release. No installed CLI is needed.

1. Keep your current OpenCode setup. Leave older Codex files and personal settings untouched.
2. Close the target client. Create a fresh temporary folder and **simulated** host observations.
3. Review the preview. These values only describe the fixture. They do not test your account.

```powershell
$lab = Join-Path ([IO.Path]::GetTempPath()) ("olympus-" + [guid]::NewGuid())
$project = Join-Path $lab "demo"
$hostFile = Join-Path $lab "host.toml"
New-Item -ItemType Directory -Path $project | Out-Null
@'
trusted_root = true
discovery = true
launch_dir = "."
project_doc_max_bytes = 32768

[models]
gpt-6-luna = ["low", "medium", "high"]
'@ | Set-Content -LiteralPath $hostFile -Encoding utf8NoBOM
```

### 🧭 Add Kael without replacing local instructions

For a first trial, keep the temporary folder. For an existing repository, set
`$project = (Resolve-Path "../my-project").Path` to its trusted root, outside this checkout.
Replace the simulated observations with [your own checks][host]. Keep a backup and close Codex.

```powershell
$setup = @("codex", "install", "--target", $project, "--host", $hostFile, "--kael-skill")
python -B -m olympus @setup
```

Review the eight paths. Expect `SKILL.md` and `agents/openai.yaml` in `.agents/skills/kael/`,
five specialist files in `.codex/agents/` and `.olympus-codex.json`. Your guides, configuration,
EvoSpec Direct and custom agents stay in place. Resolve any [conflicts][recovery] before continuing.

💡 For the original empty-project setup, omit `--kael-skill` from `$setup` and preview again.
That mode creates `AGENTS.md` instead of the two skill files. Choose one mode per project.

```powershell
python -B -m olympus @setup --execute
python -B -m olympus codex profiles --target "$project"
python -B -m olympus codex doctor --target "$project" --host "$hostFile" --json
```

✅ Expect `entrypoint: explicit_skill`, seven owned files, `matches_source: true` and `pilot: blocked`.
The original profile shows `project_guide` and six files. Later commands read the chosen mode
from the ownership record. Both profiles keep the same specialist permissions.

💬 In a new native `codex` session at the project root, type `$kael` to select the skill explicitly.
Check that the listed skill belongs to this project. Stop if the name is missing or ambiguous.
A listing confirms discovery only. Sending a request can consume quota.

Open this project in Studio to inspect the same profile. End the session before using the CLI again.

```powershell
python -B -m olympus profiles --web --codex-target "$project" --codex-host "$hostFile"
```

## 🔌 Check integrations

[Engram][engram] and [EvoSpec][evo] are optional. Check the default state without connecting to either.

```powershell
python -B -m olympus codex integrations --target "$project" --json
```

`integrations` lists [reviewed snapshots][snapshots]. A value of `absent` means none was supplied.
Check `evospec_direct.installation` separately. `files_match` means the local skill matches its
manifest. `doctor` can compare [runtime paths and observations][snapshots]. Missing evidence stays
`unknown`. Neither command runs EvoSpec, starts a model or checks live permissions.

## 🔄 Update or roll back

Keep the original checkout unchanged. Use a second trusted checkout with revised Codex templates.
Replace `../olympus-next` with its path. Preview first and inspect the file list before each `--execute`.

```powershell
$old = (Get-Location).Path
$new = (Resolve-Path "../olympus-next").Path
$target = @("--target", $project, "--host", $hostFile)
python -B -m olympus --source "$new" codex update @target
python -B -m olympus --source "$new" codex update @target --execute
```

A changed update retains one previous set of file hashes. To restore it, use the exact original
source and the same host observations. Rollback consumes that history. Skip this step after a no-op.

```powershell
python -B -m olympus --source "$old" codex rollback @target
python -B -m olympus --source "$old" codex rollback @target --execute
python -B -m olympus codex doctor --target "$project" --host "$hostFile" --json
```

## 🧹 Remove the profile

To undo a first install or return to OpenCode, preview removal and confirm the target.

```powershell
python -B -m olympus codex uninstall --target "$project"
python -B -m olympus codex uninstall --target "$project" --execute
```

Only intact managed files and empty directories created by Olympus are removed. Your temporary
folder and external host file remain yours. No global uninstall is needed.

## 🩺 Troubleshooting

| Symptom | Next step |
| --- | --- |
| Unknown `codex` command | Run the source commands from this checkout. |
| Project setup finds existing files | Preview `install --kael-skill` and check for conflicts. |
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
