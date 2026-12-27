<div align="center">

# 🏛️ Olympus Agents

<img src="docs/assets/olympus-cover.png" alt="Olympus Agents team on Mount Olympus" width="100%">

**Your AI coding team. One prompt. Six roles. You stay in control.**

🌐 **English · [Español](README.ES.md)**

[![Latest release](https://img.shields.io/github/v/release/Edulynch/OpenCode-OlympusAgents?style=flat-square)](https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest) [![Windows qualified](https://img.shields.io/badge/Windows-qualified-2563eb?style=flat-square)](docs/HARNESSES.md) [![Linux (WSL 2)](https://img.shields.io/badge/Linux-WSL%202-2563eb?style=flat-square)](docs/INSTALLATION.md#linux-sh-entrypoint) [![OpenCode v2.6.7](https://img.shields.io/badge/OpenCode-v2.6.7-2563eb?style=flat-square)](https://github.com/anomalyco/opencode/releases/tag/v2.6.7) [![MIT](https://img.shields.io/badge/License-MIT-f59e0b?style=flat-square)](LICENSE)

**[⚡ Install](#fast-install) · [🎯 First task](#your-first-task) · [🧩 Team](#the-team) ·
[🌐 Studio Web](#studio-web) ·
[🧪 Codex CLI](#codex) · [🧭 Workflows](#task-parallelism) · [🛠️ CLI](#portable-cli) · [📚 Guides](#guides)**

</div>

<a id="fast-install"></a>

## ⚡ Install or update

📦 **You’ll need** Python 3.11+, Git and [uv](https://docs.astral.sh/uv/getting-started/installation/).
On Windows, you’ll also need PowerShell 7 (`pwsh`).

🧭 **Choose your client.** For OpenCode V2, run both commands. For [Codex CLI](#codex),
run only the first command and continue in the Codex section.

🔄 **Already using Olympus with OpenCode?** Install the [latest stable release][latest] with the same two commands.
Your custom profile and enabled extensions carry over.

📌 Replace `v0.22.0` with a published, immutable tag (`vX.Y.Z`).

```sh
uv tool install git+https://github.com/Edulynch/OpenCode-OlympusAgents@v0.22.0
olympus install
```

✅ Check the CLI with `olympus version`. For OpenCode, run `olympus doctor --scope global`.

💡 Check with `olympus update`. If `olympus update --help` lists `--execute`, use [`olympus update --execute`](docs/INSTALLATION.md#update-the-cli-and-opencode-together) to upgrade the CLI and global OpenCode resources together.
The `olympus install` command is global and OpenCode-only. Kael is the default agent on first install.

**Current source, Windows and OpenCode 2.6.7.** Run `opencode` for the ordinary client
or `olympus` for Kael on Build and Atlas on Plan. Both profiles keep Build and Plan.
Use `olympus --check` to verify the [native launcher](docs/WORKFLOWS.md#start-kael-on-build-and-atlas-on-plan)
without sending a prompt. See [moving an existing installation](docs/INSTALLATION.md#isolated-opencode-profile)
before switching. The published v0.22.0 example above still uses its [previous launcher](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.22.0/docs/WORKFLOWS.md#start-kael-on-build-and-atlas-on-plan).

[📖 Before v0.17.0](docs/INSTALLATION.md#install-a-specific-version)

<a id="your-first-task"></a>

## 🎯 Your First Task

After [installing Olympus](#fast-install), open the Olympus profile in your project and tell Kael what you want to do:

> 📱 **Build:** Create a Flutter habit tracker with local storage and a simple first screen.

> 🐛 **Fix:** Find why this API fails, fix the cause, and run the relevant tests.

**🧭 Start with Kael.** It brings in specialists when they help. You don't have to pick an agent for each step.

Kael carries applicable validation evidence forward across implementation, pull requests, CI, and
release handoffs, so checks need not be repeated just because the stage changed. If an acceptance
criterion is still unsupported, it asks for the smallest needed check; required reviews and release gates still apply.

For ordinary work, describe the outcome to Kael; no Olympus slash command or forced fan-out is needed.

### 💬 What will Kael tell you?

If you ask Kael to fix the API, here’s what you might hear depending on the outcome.

| Status | Example reply |
| --- | --- |
| 🔎 In progress | Kovan is reproducing the API error. |
| ✅ Fixed | The API works again. All 14 tests passed. |
| 🚧 Blocked | Can you start the local database? |
| 🧪 Unverified | The live API check is still pending. |

<a id="the-team"></a>

## 🧩 Meet the team

🧭 In **OpenCode**, **Kael** coordinates four specialists. 🗺️ **Atlas** plans in read-only mode.

| Agent | Role | Task | Default model and effort |
| --- | --- | --- | --- |
| **🧭 Kael** | Orchestrator | Coordinates and verifies work. | gpt-6-luna · medium |
| **🗺️ Atlas** | Planner | Plans without delegating. | gpt-6.3-astra · low |
| **🔎 Veyra** | Explorer | Finds code and documentation. | gpt-6.3-astra · low |
| **💻 Kovan** | Developer | Implements and tests changes. | gpt-6-luna · high |
| **⚖️ Vera** | Reviewer | Checks for bugs and regressions. | gpt-6-luna · high |
| **🛡️ Talos** | Sentinel | Assesses security risks. | gpt-6.3-astra · low |

**In the current source**, choose [Lite, Plus, Pro or Premium](docs/guide/model-profiles.md)
for all six agents in Studio or the terminal. `olympus profiles list` shows the global team.
Use `olympus profiles plus` to preview Plus and `olympus profiles plus --execute` to apply it.
Plus is the [default team](olympus/core/models.toml). Explicit overrides take precedence.

<a id="studio-web"></a>

## 🌐 Olympus Studio Web

🧰 Manage profiles in your browser with Node.js 24+ and npm.

- 🧪 `olympus ui --sandbox` opens a temporary session without changing your team.
- 🌍 `olympus ui` (also `olympus profiles`) lets you save profiles and review changes before applying them.
- 🌐 Switch between **English** and **Spanish** with **EN / ES** without losing edits.
- 🎨 In the top right, choose 🖥️ **System**, ☀️ **Light** or 🌙 **Dark**.

<a id="codex"></a>

## 🧪 Codex CLI · experimental

🧭 **Start with Kael** · [Choose one project, all projects or the `$kael` skill](docs/guide/codex.md#kael).
With automatic setup, open `codex` and ask your question. Desktop is optional.

🧬 **EvoSpec Direct** · Resume work without MCP. Connect each project separately, even with global Kael.
All three Kael options work without a manual `host.toml`.

🔎 **Preview without using quota.** Replace `README.md` with a text file in your project.

```powershell
olympus codex work --target . --file README.md --task "Clarify installation" --budget 8 90000 4000
```

🛠️ **To request the patch**, run `olympus codex login --execute` and add `--run` to the previous command.
Kael coordinates and Kovan proposes changes. You review, apply and test the patch.

🛡️ [One task with Luna](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/428) passed on
Windows x64 with Codex CLI 0.179.0. Live tasks require that exact build. Six-role execution
still needs validation. The platform badges apply to OpenCode.

[📖 Budgets, file access and patch review →](docs/guide/codex.md#work)

<a id="extensions"></a>

<a id="project-compatibility"></a>

## 🔌 Project compatibility

Using Engram or EvoSpec with **OpenCode**? Install each project separately and enable its extension
in Olympus. Both are off by default. The [Codex guide](docs/guide/codex.md) explains reviewed
snapshots and how to check a separate EvoSpec Direct installation.

| Project | Purpose | Compatibility |
| --- | --- | --- |
| 🧠 [Engram][engram] | Memory | Kael can search and read memories. |
| 📋 [EvoSpec][evo] | Requirements | Veyra can skip status checks. |

🧠 **Engram** restricts 12 memory actions for the global Kael agent. A compatible client decides when
Veyra can skip an EvoSpec check.

💡 **For EvoSpec**, you need the project adapter and a client that sends metadata. Native OpenCode
2.5.1 delegations send only text.

🎛️ Run the line for the project you use. Run the last command to check `Global OpenCode extensions`.

```sh
olympus config enable-extension engram
olympus config enable-extension evospec
olympus config list --scope global
```

[📖 Configure each integration](docs/reference/extensions.md)

<a id="task-parallelism"></a>

## 🧭 Ordinary Workflows

Ask Kael for an outcome in plain language. It chooses the smallest useful workflow and adapts parallel
work to ready, independent tasks; Atlas is read-only and does not spawn children. Olympus provides no
task slash commands.

Kael's default prompt ceiling is 10 direct children per root session and can be configured from 1 to 20.
It is a limit, not a target or a native scheduler guarantee. Explicit optimization requests still
require approval of an unsettled direction and measured before/after, delta, target, and correctness
evidence. [Workflow details →](docs/WORKFLOWS.md#ordinary-workflows)

<a id="portable-cli"></a>

## 🛠️ CLI commands

| Command | What it does |
| --- | --- |
| `olympus --help` | Show help and examples. |
| `olympus update` | Check for a newer stable release. Add `--execute` to apply and verify it. |
| `olympus install` | Refresh global resources. |
| `olympus agents list` | Show models and effort levels. |
| `olympus config set-max-parallel 10` | Set the agent limit (1–20). |
| `olympus doctor --scope global` | Check the global installation. |

🔍 **Need detail?** Try `olympus update --help` for command help or add `--verbose` to see what ran.
Use `--json` where supported for scripts. [📖 CLI options →](docs/INSTALLATION.md#olympus-cli)

<a id="troubleshooting"></a>

## 🩺 Troubleshooting

### Can’t find `olympus` in your terminal?

1. Run `uv tool dir --bin` to find the executable directory.
2. Add that directory to your user `PATH` and open a new terminal.
3. Run `olympus version`. If you missed the second install step, run `olympus install`.

## Fast Uninstall

```sh
olympus uninstall
uv tool uninstall olympusagents
```

🗑️ The first command removes unchanged Olympus-managed global OpenCode resources only.
Run the second after successful resource removal to remove the uv-managed CLI package.
The package operation alone leaves OpenCode resources untouched. [Removal details →](docs/INSTALLATION.md)

<a id="guides"></a>

## 📚 Guides

- ⚡ [Installation and removal](docs/INSTALLATION.md)
- 🎯 [Workflows](docs/WORKFLOWS.md)
- 🛠️ [CLI options](docs/INSTALLATION.md#olympus-cli)
- 🧩 [OpenCode support](docs/HARNESS-CAPABILITIES.md)
- 🛡️ [Report a security issue](SECURITY.md)
- 🧑‍💻 [Development](docs/DEVELOPMENT.md) · [Roadmap](docs/ROADMAP.md)
- 🌳 [Worktrees](docs/WORKTREES.md)
- 📦 [Releases][releases] · [Changelog](CHANGELOG.md) · [Latest][latest]
- 📖 [Documentation index](docs/README.md) · [License](LICENSE)

## 🔗 Mentions

- [XERJ Corpus Hub][xerj] — a catalog of open-source projects that gives AI tools more context.

## ⚖️ Use and responsibility

Agents can modify files and run commands depending on the permissions you grant. Start on a test
branch, check that the permissions fit the task, and review suggested changes before applying or
merging them. Run relevant checks and confirm the results before relying on them.

Olympus is provided “as is”, without warranty. See the [MIT License](LICENSE) for the full terms,
including the limitation of liability.

[engram]: https://github.com/Gentleman-Programming/engram
[evo]: https://github.com/Edulynch/OpenCode-EvoSpec
[latest]: https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest
[releases]: https://github.com/Edulynch/OpenCode-OlympusAgents/releases
[xerj]: https://hub.xerj.org/corpus/edulynch--opencode-olympusagents
