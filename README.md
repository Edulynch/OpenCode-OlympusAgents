<div align="center">

# 🏛️ Olympus Agents

<img src="docs/assets/olympus-cover.png" alt="Olympus Agents team on Mount Olympus" width="100%">

**Your AI coding team. One prompt. Nine roles. You stay in control.**

🌐 **English · [Español](README.ES.md)**

[![Latest release](https://img.shields.io/github/v/release/Edulynch/OpenCode-OlympusAgents?style=flat-square)](https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest) [![Windows qualified](https://img.shields.io/badge/Windows-qualified-2563eb?style=flat-square)](docs/HARNESSES.md) [![Linux (WSL 2)](https://img.shields.io/badge/Linux-WSL%202-2563eb?style=flat-square)](docs/INSTALLATION.md#linux-sh-entrypoint) [![OpenCode v2.5.1](https://img.shields.io/badge/OpenCode-v2.5.1-2563eb?style=flat-square)](https://github.com/anomalyco/opencode/releases/tag/v2.5.1) [![MIT](https://img.shields.io/badge/License-MIT-f59e0b?style=flat-square)](LICENSE)

**[🎯 Try it](#your-first-task) · [⚡ Install](#fast-install) · [🧩 Team](#the-team) · [🧭 Commands](#task-parallelism) · [🛠️ CLI](#portable-cli) · [📚 Guides](#guides)**

</div>

<a id="your-first-task"></a>

## 🎯 Your First Task

After [installing Olympus](#fast-install), open OpenCode in your project and tell Kael what you want to do:

> 📱 **Build:** Create a Flutter habit tracker with local storage and a simple first screen.

> 🐛 **Fix:** Find why this API fails, fix the cause, and run the relevant tests.

**🧭 Start with Kael.** It brings in specialists when they help. You don't have to pick an agent for each step.

Kael carries applicable validation evidence forward across implementation, pull requests, CI, and release handoffs, so checks need not be repeated just because the stage changed. If an acceptance criterion is still unsupported, it asks for the smallest needed check; required reviews and release gates still apply.

Need parallel work or a performance review? See [OpenCode commands](#task-parallelism).

## Fast Install

**Requirements:** OpenCode V2, Python 3.11+, Git, and [uv](https://docs.astral.sh/uv/getting-started/installation/). On Windows, resource operations also require PowerShell 7 (`pwsh`). The same commands work on Windows and Linux.

Choose a tag from the [published stable releases](https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest). For example, install the v0.16.3 CLI package, then install global resources:

```sh
uv tool install git+https://github.com/Edulynch/OpenCode-OlympusAgents@v0.16.3
olympus install
```

Ensure the directory reported by `uv tool dir --bin` is on PATH and the intended uv-managed `olympus` resolves before running resource commands. Verify with `olympus version` and `olympus doctor --scope global`.

🛡️ **Scope:** installation is **global and OpenCode-only** for your user. Resource operations select a published, immutable stable release and set Kael as the global default. The CLI package and resources are managed separately.

**Upgrading from v0.15.5 or earlier?** Keep your working CLI until the uv launcher is verified. Authentic pre-uv migration is qualified on Linux only. See the [transition guidance](docs/INSTALLATION.md#one-time-linux-cli-transition-from-v0155) and [Windows launcher guidance](docs/INSTALLATION.md#advanced-install-from-a-local-source-checkout).

## Install a specific version

Choose a verified newer immutable release tag and replace `vX.Y.Z`. To update the CLI and global resources:

```sh
uv tool install git+https://github.com/Edulynch/OpenCode-OlympusAgents@vX.Y.Z
olympus update
```

The Git reference pins the CLI package only; `olympus install` and `olympus update` select the latest published immutable resources. For matching historical resources, use the [advanced installation guide](docs/INSTALLATION.md#install-a-specific-version). `@latest` is not a GitHub release selector. A pinned tag does not automatically float to newer versions.

<a id="the-team"></a>

## 🧩 Meet the team

| Primary | Responsibility |
| --- | --- |
| 🧭 **Kael — The Orchestrator** | Owns task decisions, execution routing, evidence reconciliation, acceptance, and completion. It does not inspect repositories, research, run shell/Git/tests, or edit files. |
| 🗺️ **Atlas — The Planner** | The separate read-only analysis and planning primary. It returns a scoped handoff to Kael; it does not execute or accept work. |

**Kael's seven specialists**

| Agent | When it helps |
| --- | --- |
| 🔎 **Veyra — The Explorer** | Finds relevant code, documentation, and evidence. |
| 💻 **Kovan — The Coder** | Implements scoped changes and performs normal authorized project Git work. |
| 🧪 **Nox — The Tester** | Reproduces issues, runs distinct checks, and measures results. |
| ⚖️ **Vera — The Reviewer** | Independently reviews a supplied candidate when review is needed. |
| 🛡️ **Talos — The Sentinel** | Diagnoses established security-boundary defects and assesses impact. |
| 🧠 **Thales — The Sage** | Helps untangle difficult technical failures when bounded evidence remains uncertain. |
| 🚀 **Helios — The Optimizer** | Evaluates explicit optimization requests using the performance method. |

Atlas is not a Kael child. Orin and Argus are retired and are not in the current nine-role roster.

## 💬 Clear updates

Lead with what happened. Name the actor, result, and relevant evidence; when
blocked, state the condition and a useful next step. Keep simple answers natural:
these before/after examples are guidance, not a required template.

| Case | Before | Better |
| --- | --- | --- |
| Direct | “I’ll look into it.” | “The API rejects requests without `X-Request-ID`; valid requests return `200`.” |
| In progress | “Still working.” | “IN PROGRESS — Nox is running the focused API test; I’ll report its result when it finishes.” |
| DONE | “Done.” | “DONE — Nox passed the focused API suite (14/14 tests); no requested work remains.” |
| BLOCKED | “It couldn’t be done.” | “BLOCKED — the missing local database prevents Nox from running the migration check. Start it, then rerun `pytest tests/test_migration.py`.” |
| NOT RUN | “All checks passed.” | “NOT RUN — I skipped the optional live check because no service was available; unit tests passed.” |

🧠 **Default models:** Sol roles use GPT‑6.2 Sol. Luna roles and your explicit model choices are unchanged. [Model configuration →](docs/INSTALLATION.md#olympus-cli)

<a id="task-parallelism"></a>

## 🧭 OpenCode Commands

⚡ **`/olympus.ultra <prompt>`** — seeks ready, independent work up to the prompt-level ceiling (1–8) for the current Kael or Atlas session. The ceiling is not a target; no scheduler is added.

> `/olympus.ultra Review these independent modules and summarize the checks.`

📈 **`/olympus.performance <prompt>`** — explicit optimization intent. Uses Helios's method when useful, and requires approval of an unsettled concrete direction before implementation. Validation compares before/after/delta/target and checks correctness.

> `/olympus.performance Evaluate how to reduce this endpoint's latency without changing its behavior.`

🚀 **`/olympus.performance-ultra <prompt>`** — combines explicit optimization intent with Ultra admission; it does not authorize implementation or bypass either gate.

💬 **All three commands run from a Kael or Atlas primary and need a prompt.** Empty/whitespace arguments or an unsupported primary return usage or primary guidance without tools or agents. There are no bare aliases. [Workflow details →](docs/WORKFLOWS.md#native-task-commands)

<a id="portable-cli"></a>

## 🛠️ Olympus CLI

| Command | What it does |
| --- | --- |
| `olympus --help` | See common commands and examples. |
| `olympus update` | Refresh global OpenCode resources; the uv-managed CLI package is unchanged. |
| `olympus agents list` | See agent models and reasoning settings. |
| `olympus config set-max-parallel 6` | Save the shared 1–8 prompt ceiling for Kael or Atlas direct children per root session. |
| `olympus doctor --scope global` | Check the global installation without changing it. |

🔍 **Need detail?** Try `olympus update --help` for command help or add `--verbose` to see what ran. Use `--json` where supported for scripts. [All CLI commands and advanced options →](docs/INSTALLATION.md#olympus-cli)

## Fast Uninstall

```sh
olympus uninstall
uv tool uninstall olympusagents
```

🗑️ The first command removes unchanged Olympus-managed global OpenCode resources only. Run the second after successful resource removal to remove the uv-managed CLI package. The package operation alone leaves OpenCode resources untouched. [Removal details →](docs/INSTALLATION.md)

<a id="guides"></a>

## 📚 Guides

| | Start here |
| --- | --- |
| ⚡ **Install / remove** | [Scopes, direct parameters and troubleshooting](docs/INSTALLATION.md) |
| 🎯 **Use Olympus** | [Team, task commands and prompt examples](docs/WORKFLOWS.md) |
| 🛠️ **CLI** | [Commands, model configuration, and diagnostics](docs/INSTALLATION.md#olympus-cli) |
| 🧩 **OpenCode support** | [Current capability contract](docs/HARNESS-CAPABILITIES.md) · [Installation and safety](docs/INSTALLATION.md) |
| 🛡️ **Security** | [Report a security issue](SECURITY.md) |
| 🧑‍💻 **Contribute** | [Development](docs/DEVELOPMENT.md) · [Roadmap](docs/ROADMAP.md) · [Worktrees](docs/WORKTREES.md) |
| 📦 **Releases** | [Latest stable release](https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest) · [All releases](https://github.com/Edulynch/OpenCode-OlympusAgents/releases) · [Changelog](CHANGELOG.md) |
| 📖 **All docs** | [Documentation index](docs/README.md) · [License](LICENSE) |

## 🔗 Mentions

- [XERJ Corpus Hub](https://hub.xerj.org/corpus/edulynch--opencode-olympusagents) — a catalog of open-source projects that gives AI tools more context.

## ⚖️ Use and responsibility

Agents can modify files and run commands depending on the permissions you grant. Start on a test branch, check that the permissions fit the task, and review suggested changes before applying or merging them. Run relevant checks and confirm the results before relying on them.

Olympus is provided “as is”, without warranty. See the [MIT License](LICENSE) for the full terms, including the limitation of liability.
