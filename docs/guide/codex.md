# 🧪 Try the Codex adapter

[🏛️ Overview](../../README.md#codex) · [🌐 Español](codex-es.md) · [📋 Support decision][decision]

**Start with a small, reviewable task.** Use `codex work` with an existing project. It reads
the files you choose and can export a Git patch. Your code and local settings stay in place.
OpenCode remains the supported runtime. Full six-role execution is still unqualified.

<a id="work"></a>

## 🛠️ Work on existing code

From this checkout, use PowerShell 7, Python 3.11+ and Git. You can preview without a Codex account.
For the native demo and tasks, use the tested Windows x64 build of Codex CLI 0.179.0 on `PATH`.
A different executable stops before login or dispatch.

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
session limit does not cap tokens or guarantee billing. The live path still needs qualification.

```powershell
py -3 -I -B $cli @job --run
```

Kael coordinates. All specialists can read the same input. Only Kovan can submit a proposal.
Reviews are advisory. If the original files change during the request, Olympus withholds the patch.

### ✅ Review and apply

From your project root, use the exact PowerShell commands printed by Olympus. Inspect the patch,
run the Git check and decide whether to apply it. Run the project's tests yourself.
Delete the temporary patch when done. It can contain private code.

To sign out of the separate profile, run

```powershell
py -3 -I -B $cli codex logout --execute
```

The remaining sections describe the separate Studio preview and disposable project installation.
Neither is required for `codex work`.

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

## 📁 Prepare a separate project

These steps were checked on Windows with PowerShell 7 and Python 3.13.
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
python -B -m olympus codex install --target "$project" --host "$hostFile"
```

Check for `AGENTS.md`, five TOML files under `.codex/agents/` and the ownership record
`.olympus-codex.json`. Only proceed if the preview targets that new folder.

```powershell
python -B -m olympus codex install --target "$project" --host "$hostFile" --execute
python -B -m olympus codex profiles --target "$project"
python -B -m olympus codex doctor --target "$project" --host "$hostFile" --json
```

✅ Expect six owned files, `matches_source: true` and `pilot: blocked`. The CLI checks files
against the supplied observations. It cannot confirm activation, permissions or account access.

Open this project in Studio to inspect the same profile. End the session before using the CLI again.

```powershell
python -B -m olympus profiles --web --codex-target "$project" --codex-host "$hostFile"
```

## 🔌 Check integrations

[Engram][engram] and [EvoSpec][evo] are optional. Check the default state without connecting to either.

```powershell
python -B -m olympus codex integrations --target "$project" --json
```

Expect both sources to be absent. You may supply [reviewed snapshots][snapshots] for one or both.
Live memory access, workflow changes, inherited MCP and automatic approvals are disabled.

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
| Project setup finds existing files | Use `work` or choose an empty folder for installation. |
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
