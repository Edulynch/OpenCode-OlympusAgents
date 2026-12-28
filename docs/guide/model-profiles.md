# 🎛️ Choose a profile for your team

[🧩 Meet the six agents](../../README.md#the-team) · [🌐 Español](perfiles-de-modelos.md)

Choose a six-agent OpenCode team. Each preset fixes the model and reasoning
effort for every role until you change them. Responsibilities and permissions
stay the same. Atlas remains read-only with delegation disabled.

## Lite, Plus, Pro, Premium and Ultra

**Plus** is the default. The matrix uses **Luna** (`openai/gpt-6-luna`),
**Sol** (`openai/gpt-6.2-sol`) and **Astra** (`openai/gpt-6.3-astra`).
Each cell shows the model and reasoning effort.

| Role | Lite | Plus | Pro | Premium | Ultra |
| --- | --- | --- | --- | --- | --- |
| Kael | Luna medium | Sol medium | Sol medium | Astra medium | Astra medium |
| Atlas | Luna xhigh | Sol high | Astra high | Astra xhigh | Astra xhigh |
| Kovan | Luna medium | Luna medium | Luna medium | Sol medium | Astra medium |
| Veyra | Luna low | Luna low | Luna low | Sol low | Astra low |
| Vera | Luna high | Luna high | Sol high | Sol xhigh | Astra high |
| Talos | Luna high | Luna high | Luna high | Sol high | Astra high |

In the current source, check that `olympus profiles --help` includes `ultra`. From
the repository with Python 3.11+ you can use `python -B -m olympus` in place of
`olympus`. The terminal works without Node.js. Both commands below are read-only.

```sh
olympus profiles list
olympus profiles plus
```

Replace `plus` with `lite`, `pro`, `premium` or `ultra`. The preview shows the six assignments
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
The CLI selects both official and personal profiles.

You choose the preset. Olympus never switches teams based on task difficulty.
See the [selection method by role](seleccion-de-modelos-por-rol.md) in Spanish
to evaluate other versions.

## 🌐 Olympus Studio Web

🧰 Use Python 3.11+, Node.js 24+ and npm. Run `olympus ui` to open Studio.
`olympus studio` and `olympus profiles` open the same interface.
From this repository you can use `python -m olympus` in place of `olympus`.
On first launch, the installed app builds its web interface in a temporary folder with npm.
It reuses the static files on later launches. Changes to the source, images or dependency lockfile
trigger a new build. Deleting the cache leaves your saved profiles intact.

🧪 **Try it first.** Use the bundled catalog to save, apply and restore temporary profiles.
Closing the server discards them. Your installed team stays unchanged.

```sh
olympus ui --sandbox
```

🌍 **Use your global team.** Keep Olympus and OpenCode on your PATH. Saving a profile updates your
library. Review the changes and confirm **Apply to team** to change the active assignments.
You can edit with the local catalog while Studio checks the Olympus OpenCode profile. If the
check fails, **Retry** refreshes the catalog without discarding your edits. Verify model access
before applying a local selection.

Run `olympus update --execute` in your terminal. With the Windows v0.26.0
updater or later, Studio can stay open. Reopen it with `olympus ui` before
editing the updated team. Earlier Windows updaters require ending the session
first. See the [upgrade guide](../INSTALLATION.md#update-the-cli-and-opencode-together).

```sh
olympus ui
```

🔒 The browser opens on a random loopback port. Add `--no-browser` to print a private link instead.
Keep it private. Choose **End web session** or press Ctrl+C to stop the server.
Closing a tab alone leaves the server running for up to 30 minutes after the last request.

During a global profile change, the dialog shows the current server step. Short
steps may finish between screen updates. The terminal prints elapsed milliseconds
for the queue, team check, validation, preparation, publication, verification and
reload when those steps run. Recovery appears only when attempted. These timings
contain no model choices, profile names or private links. The browser console
shows the total request time. If the browser disconnects, reload and verify the
active team before deciding whether another change is needed.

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
   **Restore** recalls the last active team even after restarting Studio. Start a new OpenCode session.

Studio stores named profiles in `profiles.json` beside your global preferences.
Applying a profile writes explicit models and variants. Project overrides keep priority.
Studio checks GitHub for OlympusAgents updates and reads OpenCode's model list without sending prompts.

<a id="premium-in-studio"></a>

## Model presets in Studio

Choose **Lite**, **Plus**, **Pro**, **Premium** or **Ultra** under **Official profiles**.
All five exclude Fast and Persistent. Lite and Ultra let you adjust only
the reasoning effort for each role. Use
**Duplicate** to customize a copy. If you already had a personal profile
named Plus, for example, it keeps its name and the built-in preset appears as
**Plus (Olympus 1)**. Catalog refreshes leave the matrix and active team unchanged.

<a id="terminal"></a>

## Personal profiles and recovery

Save a copy under **My profiles**. Use its full name with `--saved`, even if it matches an official profile.
Commands without `--execute` preview the changes.

```sh
olympus profiles --saved "My team"
olympus profiles --saved "My team" --execute
olympus profiles restore
olympus profiles restore --execute
```

Each profile switch retains one previous team, including model and effort for each role.
Restoring swaps the teams. Previewing, cancelling or applying an identical team preserves the snapshot.
The sandbox discards changes when the server closes.
Balanced and Token Efficient have retired as templates. Their assignments remain as current settings.
Use **Save as…** to keep a named copy before switching.

### Restore defaults

The command below restores the defaults of the installed version. In the current source, that is **Plus**.

⚠️ This command clears all global model and effort overrides, including inactive ones.

```sh
olympus config reset --models --scope global
```

[✅ Check your settings](#verify)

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

🧪 All five presets were checked on Windows using a disposable installation and
Studio's sandbox. Local checks cover assignments and agent files. Provider
access requires separate verification.
