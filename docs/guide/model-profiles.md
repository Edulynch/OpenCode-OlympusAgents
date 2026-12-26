# 🎛️ Choose a profile for your team

[🧩 Meet the six agents](../../README.md#the-team) · [🌐 Español](perfiles-de-modelos.md)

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

## Premium in Studio

Open `olympus profiles --web` and select **Premium**. This template fixes all
six roles to GPT-6.3 Astra. Only reasoning effort varies. Kael and Vera use
High, Atlas and Talos XHigh, Kovan Medium and Veyra Low. Adjust the efforts
and review the changes before applying. A saved copy is an editable personal
profile.

Each release pins the model so refreshing the catalog cannot silently
change the team. Check access before applying. An existing personal profile
named Premium keeps its name and the template gets an Olympus suffix.
Premium is experimental and leaves the default team unchanged.

<a id="terminal"></a>

## ⌨️ Terminal

Already [installed Olympus](../../README.md#fast-install)? Pick **one profile** and copy its command
block into your terminal.

| If you want to… | Choose |
| --- | --- |
| ⚡ Save tokens with Luna in three roles | [Token Efficient](#efficient) · default |
| ⚖️ Combine Astra, Sol, Terra and Luna | [Balanced](#balanced) · in testing |

> ⚠️ **Before you switch**
>
> Both profiles keep your extensions and orchestration settings.
>
> 💾 Want to restore your settings later? Run `olympus config list --scope global` and back up the
> preferences file it lists, if present.

<a id="efficient"></a>

## ⚡ Token Efficient

Restore the installed version’s defaults with one command. In Olympus v0.18.2, Kovan, Vera and Veyra use Luna.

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

- 🧩 Compare all six models and effort levels with the [team table](../../README.md#the-team).
- 🩺 When you see `doctor: ok`, open a new OpenCode session.
- 🔧 If the switch stops midway, fix the error and repeat the block or [return to Token Efficient](#efficient).
  If the CLI reports pending recovery, follow the [installation guide](../INSTALLATION.md) before continuing.

🧪 Profile switching verified on Windows with PowerShell 7, Olympus v0.18.2 and OpenCode v2.5.1.
Local checks don’t verify model access.
