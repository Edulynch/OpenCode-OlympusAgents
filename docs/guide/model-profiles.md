# 🎛️ Choose a profile for your team

[🧩 Meet the six agents](../../README.md#the-team) · [🌐 Español](perfiles-de-modelos.md)

Choose a six-agent OpenCode team. Each preset fixes the model and reasoning
effort for every role until you change them. Responsibilities and permissions
stay the same. Atlas remains read-only with delegation disabled.

## Lite, Plus, Pro and Premium

The matrix uses **Luna** (`openai/gpt-6-luna`) and **Astra** (`openai/gpt-6.3-astra`).
Each cell shows the model and reasoning effort.

| Role | Lite | Plus | Pro | Premium |
| --- | --- | --- | --- | --- |
| Kael | Luna medium | Luna medium | Astra low | Astra low |
| Atlas | Astra low | Astra low | Astra low | Astra low |
| Kovan | Luna high | Luna high | Luna high | Astra medium |
| Veyra | Luna max | Astra low | Astra low | Astra low |
| Vera | Luna high | Luna high | Luna high | Astra low |
| Talos | Luna low | Astra low | Astra low | Astra low |

In the current source, check that `olympus profiles --help` includes `lite`. From
the repository with Python 3.11+ you can use `python -B -m olympus` in place of
`olympus`. The terminal works without Node.js. Both commands below are read-only.

```sh
olympus profiles list
olympus profiles plus
```

Replace `plus` with `lite`, `pro` or `premium`. The preview shows the six assignments
and which roles would change. It also accepts `--dry-run`. Add `--json` for scripts.
If the local catalog does not recognize a model, check your access before applying.
Olympus keeps the exact model ID.

To return to a custom setup later, save it first with **Create profile** in Studio.
Apply the chosen preset in one global operation.

```sh
olympus profiles plus --execute
olympus profiles list
```

Start a new Olympus session. Extensions, parallelism and project settings stay
intact. Project overrides take priority. The list identifies the global team by
matching all six assignments. A per-role edit can make it show as `Custom`.
The CLI selects the four built-in presets. Manage personal copies in Studio.

You choose the preset. Olympus never switches teams based on task difficulty.
See the [selection method by role](seleccion-de-modelos-por-rol.md) in Spanish
to evaluate other versions.

## 🌐 Olympus Studio Web

🧰 Use Python 3.11+, Node.js 24+ and npm. Check for `--web` in `olympus profiles --help`.
From this repository you can use `python -m olympus` in place of `olympus`.
Studio prepares React locally. When dependencies are missing, npm downloads them to a temporary folder.

🧪 **Try it first.** Use the bundled catalog to save, apply and restore temporary profiles.
Closing the server discards them. Your installed team stays unchanged.

```sh
olympus profiles --sandbox
```

🌍 **Use your global team.** Keep Olympus and OpenCode on your PATH. Saving a profile updates your
library. Review the changes and confirm **Apply to team** to change the active assignments.
The web preview checks for updates but cannot install them.

```sh
olympus profiles
```

🔒 The browser opens on a random loopback port. Add `--no-browser` to print a private link instead.
Keep it private. Choose **End web session** or press Ctrl+C to stop the server.
Closing a tab alone leaves the server running for up to 30 minutes after the last request.

<a id="codex-studio"></a>

## 🔀 Switch platforms in Studio

🧪 From this checkout, run `python -B -m olympus profiles --web --sandbox`. Select **Codex**
in the sidebar. See the [Codex guide](codex.md) for verified commands and platform limits.
The temporary project uses simulated host observations. Switch back to **OpenCode**
to resume your draft. The global library and its extensions stay separate.

🌙 **Codex Experimental** has one fixed profile. Kael inherits the session model and effort.
All five specialists use GPT-6 Luna. Custom models, copies and live execution are unavailable.
Without a bound project, the regular Codex view is read-only.

📂 To manage files, use an existing disposable project and a reviewed
[host file](../HARNESSES.md#preview-the-experimental-codex-team-offline).
Replace the example paths with your own. Use the checkout if the installed version lacks these flags.

```sh
python -B -m olympus profiles --web --codex-target "D:/staging/demo" --codex-host "./host.toml"
```

🔍 Review the project path and list of files before confirming. **Remove profile** undoes a first install.
For one-step rollback after updating, start with `--codex-previous` and the absolute path to the trusted
previous checkout. After a conflict, reload and preview again. See the
[ownership and recovery limits](../HARNESSES.md#reversible-codex-project-cli).

🔌 Add `--codex-evidence ./evidence.toml --codex-candidate demo-01` to show available
[offline evidence](../HARNESSES.md#optional-codex-evidence-from-engram-and-evospec).
Studio never displays the contents. Live connections remain disabled.

## 🌙 Appearance and profiles

🌓 Starting with v0.19.1, Studio opens in your browser by default. You can still add `--web`.

🌐 Studio uses your browser’s preferred supported language and defaults to English. Choose **EN** or
**ES** in the header to switch languages. Profile names, model IDs and release notes stay as written.

🎨 Choose **System**, **Light** or **Dark**. Switching themes or languages keeps unsaved edits.
Both choices survive a reload. A new port uses your browser language and system theme.

1. 💾 Use **Create profile** to snapshot your global team or **Duplicate** to copy a template.
   **Save changes** edits your saved copy. The **…** menu lets you rename or delete it.
2. 🔍 **Review and apply** shows the differences. Confirm to apply all six assignments.
   **Restore** recalls the last active team during this session. Start a new OpenCode session.

Studio stores named profiles in `profiles.json` beside your global preferences.
Applying a profile writes explicit models and variants. Project overrides keep priority.
Studio checks GitHub for OlympusAgents updates and reads OpenCode's model list without sending prompts.

<a id="premium-in-studio"></a>

## Model presets in Studio

Choose **Lite**, **Plus**, **Pro** or **Premium** under **Model presets**.
All four exclude Fast and Persistent. Premium lets you adjust only
the reasoning effort for each role. Use
**Duplicate** to customize a copy. If you already had a personal profile
named Plus, for example, it keeps its name and the built-in preset appears as
**Plus (Olympus 1)**. Catalog refreshes leave the matrix and active team unchanged.

<a id="terminal"></a>

## Other templates in the terminal

Studio also keeps two templates. To use either from the terminal, choose one
of the options below.

| If you want to… | Choose |
| --- | --- |
| ⚡ Save tokens with Luna in three roles | [Token Efficient](#efficient) · Studio |
| ⚖️ Combine Astra, Sol, Terra and Luna | [Balanced](#balanced) · in testing |

> ⚠️ **Before you switch**
>
> Both profiles keep your extensions and orchestration settings.
>
> 💾 Want to restore your settings later? Run `olympus config list --scope global` and back up the
> preferences file it lists, if present.

<a id="efficient"></a>

## ⚡ Token Efficient

Select Token Efficient in Studio for Sol High on Kael, Atlas and Talos and Luna Max on the other roles.

### Restore defaults

The command below restores the defaults of the installed version. In the current source, that is **Plus**.

⚠️ This command clears all global model and effort overrides, including inactive ones.

```sh
olympus config reset --models --scope global
```

[✅ Check your settings](#verify)

<a id="balanced"></a>

## ⚖️ Balanced

You’ll need access to all four models. This profile may use more tokens.

📋 Run all 12 commands in order. Each pair sets one agent’s effort and model without resetting other
preferences. Stop if a command fails.

```sh
olympus kael set-effort medium --scope global
olympus kael set-model openai/gpt-6.3-astra --scope global
olympus atlas set-effort medium --scope global
olympus atlas set-model openai/gpt-6.2-sol --scope global
olympus veyra set-effort low --scope global
olympus veyra set-model openai/gpt-6-luna --scope global
olympus kovan set-effort medium --scope global
olympus kovan set-model openai/gpt-6.1-terra --scope global
olympus vera set-effort high --scope global
olympus vera set-model openai/gpt-6.2-sol --scope global
olympus talos set-effort medium --scope global
olympus talos set-model openai/gpt-6.1-terra --scope global
```

<a id="verify"></a>

## ✅ Check your settings

```sh
olympus config list --scope global
olympus doctor --scope global
```

- 🧩 Review all six assignments with `olympus agents list --scope global`.
- 🩺 When you see `doctor: ok`, open a new OpenCode session.
- 🔧 If the switch stops midway, fix the error and repeat the block or [restore defaults](#restore-defaults).
  If the CLI reports pending recovery, follow the [installation guide](../INSTALLATION.md) before continuing.

🧪 All four presets were checked on Windows using a disposable installation and
Studio's sandbox. Local checks cover assignments and agent files. Provider
access requires separate verification.
