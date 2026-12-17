# 🎛️ Choose a profile for your team

[👥 Meet the six agents](../../README.md#the-team) · [🌐 Español](perfiles-de-modelos.md)

## 🌐 Olympus Studio · Web Preview

🧰 Use Python 3.11+, Node.js 24+ and npm. Check for `--web` in `olympus profiles --help`.
From this repository you can use `python -m olympus` in place of `olympus`.
Studio prepares React locally. When dependencies are missing, npm downloads them to a temporary folder.

🧪 **Try it first.** Use the bundled catalog to save, apply and restore temporary profiles.
Closing the server discards them. Your installed team stays unchanged.

```sh
olympus profiles --web --sandbox
```

🌍 **Use your global team.** Keep Olympus and OpenCode on your PATH. Saving a profile updates your
library. Review the changes and confirm **Aplicar al equipo** to change the active assignments.
The web preview checks for updates but cannot install them.

```sh
olympus profiles --web
```

🔒 The browser opens on a random loopback port. Add `--no-browser` to print a private link instead.
Keep it private. Choose **Cerrar sesión web** or press Ctrl+C to stop the server.
Closing a tab alone leaves the server running for up to 30 minutes after the last request.

## 🖥️ Olympus Studio · optional desktop app

🧪 **Preview.** GitHub Actions builds and tests Studio for Windows and Linux.
Executables are not available for download. You can [use the terminal](#terminal) today.

1. 🧰 If you already have a trusted build, keep Python 3.11+, Olympus and OpenCode on `PATH`.
   Windows uses WebView2. Linux needs a desktop session and WebKitGTK 4.1.
2. 🚀 Open the executable. With a CLI that lists `profiles` in its help, put the executable on
   `PATH` to launch it with `olympus profiles`.
3. 💾 Use **Crear perfil** to snapshot your global team or **Duplicar** to copy a template.
   **Guardar cambios** edits your saved copy. The **…** menu lets you rename or delete it.
4. 🔍 **Revisar y aplicar** shows the differences. Confirm to apply all six assignments.
   **Restaurar** recalls the last active team during this session. Start a new OpenCode session.

Studio is in Spanish. It stores named profiles in `profiles.json` beside your global preferences.
Applying a profile writes explicit models and variants. Project overrides keep priority.
Studio checks GitHub for OlympusAgents updates and reads OpenCode's model list without sending prompts.
Updating requires confirmation and a uv-managed CLI. Use the commands below for terminal-only use.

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

- 👥 Compare all six models and effort levels with the [team table](../../README.md#the-team).
- 🩺 When you see `doctor: ok`, open a new OpenCode session.
- 🔧 If the switch stops midway, fix the error and repeat the block or [return to Token Efficient](#efficient).
  If the CLI reports pending recovery, follow the [installation guide](../INSTALLATION.md) before continuing.

🧪 Profile switching verified on Windows with PowerShell 7, Olympus v0.18.2 and OpenCode v2.5.1.
Local checks don’t verify model access.
