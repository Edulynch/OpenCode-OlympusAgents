# Release notes

## [Unreleased]

## v0.29.0

### Highlights

- Codex handles short tasks directly and prioritizes native agents for code exploration, planning and parallel implementation. Atlas, Vera and Talos remain available for specialist work. Request Kovan and Veyra explicitly when needed.
- Codex diagnostics report `native_first`. The five advisor files remain available. OpenCode keeps its existing agents, permissions and workflow.

### Capability limits

- In 72 isolated Codex Desktop trials with explicit routing, native and native-first routes each met 24 of 24 functional objectives on first delivery. The previous route met 21 of 24 and passed the other three after correction. Two analysis responses per Olympus route required a separate formatting check.
- EvoSpec 0.27.1 recorded all 27 independent decisions and closed nine disposable features. This measures explicit role selection in one Desktop session. Automatic selection in a fresh personal session remains unverified.

## Installation

After updating the CLI, preview `olympus codex update --global` and add `--execute` to apply the managed guide. For Fast Install, Fast Uninstall and recovery, see the [v0.29.0 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.29.0/docs/INSTALLATION.md) and [Codex setup](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.29.0/docs/guide/codex.md).

## Verify installation

For a read-only check, confirm that `olympus version` reports `v0.29.0`. Run `olympus codex doctor --global --json` and check for `matches_source=true` and `delegation_policy=native_first`. Start a fresh Codex session. See [release identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.29.0/docs/INSTALLATION.md#release-selection-identity-and-executable-source).

## v0.28.3

### Highlights

- The native launcher isolates optional EvoSpec integration and reads the active transport capability before each delegated decision. Compatible clients pass a single JSON argument for both review policies.
- Vera distinguishes an acceptance proposal from a closure check. Kael preserves rejection findings and the private session stays with the launcher.

### Capability limits

- Use OpenCode 2.6.7 and EvoSpec v0.27.0 for the direct advisor transport. Older compatible advisor installations use the recorded pipeline. Unknown transport versions block the decision.
- Existing host permissions remain in force. Stop on missing evidence, rejection, lost binding or an unexpected directory request.

## Installation

Run `olympus update --execute` to update the uv-managed CLI and global OpenCode resources. For Fast Install, Fast Uninstall and recovery, see the [v0.28.3 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.28.3/docs/INSTALLATION.md).

## Verify installation

For a read-only check, confirm that `olympus version` reports `v0.28.3`. Run `olympus doctor --scope global` and, on Windows, `olympus --check` for OpenCode. See [release identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.28.3/docs/INSTALLATION.md#release-selection-identity-and-executable-source).

## v0.28.2

### Highlights

- Kael and Kovan follow the effective EvoSpec policy before each delegated decision. Independent sessions compare the reviewer with the implementation actors at preview.
- For advisor reviews the launcher sends each fresh, isolated Vera the exact statement and review evidence for her proposal. The private session locator stays in the launcher.

### Capability limits

- Use EvoSpec v0.26.2 or newer for private advisor decisions. Upgrade all readers before creating Vera receipts.
- Use the native Olympus launcher with OpenCode 2.6.7. An explicit rejection, lost binding or missing authority stops the action. No automatic switch to manual consent occurs.

## Installation

Run `olympus update --execute` to update the uv-managed CLI and global OpenCode resources. For Fast Install, Fast Uninstall and recovery, see the [v0.28.2 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.28.2/docs/INSTALLATION.md).

## Verify installation

For a read-only check, confirm that `olympus version` reports `v0.28.2`. Run `olympus doctor --scope global` and, on Windows, `olympus --check` for OpenCode. See [release identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.28.2/docs/INSTALLATION.md#release-selection-identity-and-executable-source).

## v0.28.1

### Highlights

- On Linux, Olympus now publishes the recovery journal only when it is complete and retires it before cleanup. An interruption during either step can no longer expose a partially built or partially deleted journal as an active one.
- Before deleting a managed file on Linux, Olympus moves it into the private journal and checks its identity, contents and permissions. If another process replaced the file, Olympus tries to restore it without overwriting a newer file.

### Capability limits

- Linux global changes require atomic moves without replacement (`renameat2` with `RENAME_NOREPLACE`). File removal also requires `O_PATH`.
- Avoid concurrent edits by other processes running as your user. If restoration conflicts, preserve both the destination and the reported journal for inspection.

## Installation

Run `olympus update --execute` to update the uv-managed CLI and global OpenCode resources. For Fast Install, Fast Uninstall and recovery, see the [v0.28.1 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.28.1/docs/INSTALLATION.md).

## Verify installation

For a read-only check, confirm that `olympus version` reports `v0.28.1`. Run `olympus doctor --scope global` and, on Windows, `olympus --check` for OpenCode. See [release identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.28.1/docs/INSTALLATION.md#release-selection-identity-and-executable-source).

## v0.28.0

### Highlights

- The main Codex thread coordinates work, edits files and runs checks with the tools and permissions of the current session. Five global advisors help with planning, implementation, evidence, review and defensive security analysis.
- Preview the global instructions and profiles in the CLI or Olympus Studio. The installer preserves personal instructions outside its block and leaves the session model, tools and permissions in your hands.

### Capability limits

- This replaces the former Codex setup and isolated work commands. Codex now uses one global setup. OpenCode keeps its own roles and team profiles.
- Advisor availability depends on your Codex client, model access and project rules. Start a new session after changing the files. The offline doctor checks files and ownership. It cannot confirm runtime delegation or sandbox enforcement.

## Installation

Run `olympus update --execute` to update the uv-managed CLI and global OpenCode resources. For Fast Install, Fast Uninstall and recovery, see the [v0.28.0 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.28.0/docs/INSTALLATION.md).

For Codex, preview `olympus codex install --global`. If you already use the complete experimental guide and all five identical advisors, preview `olympus codex install --global --adopt --json` instead. Add `--execute` to apply the selected preview. See the [Codex guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.28.0/docs/guide/codex.md) for ownership and removal.

## Verify installation

For a read-only check, confirm that `olympus version` reports `v0.28.0`. Run `olympus doctor --scope global` and, on Windows, `olympus --check` for OpenCode. After setting up Codex, run `olympus codex doctor --global --json` and try a task in a fresh session. See [release identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.28.0/docs/INSTALLATION.md#release-selection-identity-and-executable-source).

## v0.27.0

### Highlights

- Choose from five team profiles in the CLI and Studio. Lite uses Luna for all six roles. Plus, the default for new teams, pairs Kael and Atlas with Sol and keeps the other four roles on Luna.
- Pro adds Astra for Atlas and Sol for Vera. Premium pairs Astra with Sol. The new Ultra profile uses Astra for all six roles.

### Capability limits

- Existing role overrides take precedence over the new defaults. A team using an earlier preset can appear as Custom when its assignments differ from the new presets.
- Each profile fixes the model and reasoning effort for each role. Check model access with your provider before applying a profile.

## Installation

Run `olympus update --execute` to update the uv-managed CLI and global OpenCode resources together. For Fast Install, Fast Uninstall and recovery, see the [v0.27.0 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.27.0/docs/INSTALLATION.md).

## Verify installation

For a read-only check, confirm that `olympus version` reports `v0.27.0` and `olympus profiles list` includes Ultra. Run `olympus doctor --scope global` and, on Windows, `olympus --check`. See [release identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.27.0/docs/INSTALLATION.md#release-selection-identity-and-executable-source).


## v0.26.0

### Highlights

- On Windows, the new updater keeps running Olympus terminals on their original package and OpenCode configuration. New launches use the updated release.
- Studio protects saved profiles and team settings during updates. Reopen an older tab with `olympus ui` before editing the updated team.

### Capability limits

- Upgrading from an older Windows updater requires closing sessions once. Subsequent updates retain packages inside the uv tool directory until removal and require compatible Python, OpenCode and storage versions.
- Atlas remains read-only with delegation disabled. Linux keeps its existing update workflow.

## Installation

When upgrading from v0.25.x on Windows, close Studio and finish active Olympus work first. Run `olympus update --execute` to update the uv-managed CLI and global OpenCode resources. For Fast Install, Fast Uninstall and recovery, see the [v0.26.0 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.26.0/docs/INSTALLATION.md).

## Verify installation

For a read-only check, confirm that `olympus version` reports `v0.26.0`. Run `olympus doctor --scope global`, `olympus profiles list` and, on Windows, `olympus --check`. See [release identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.26.0/docs/INSTALLATION.md#release-selection-identity-and-executable-source).


## v0.25.6

### Highlights

- Kael and Kovan use shorter OpenCode instructions for assigning work, checking permissions and reporting results. Their combined role text is about 16% shorter than in v0.25.5 when measured with o200k_base.
- The installer drops an unused check from the former CLI manager. Active ownership checks, write locks, repair and rollback remain in place.

### Capability limits

- The reduction measures role text only. Actual token usage depends on the model, tools and session history.
- Atlas remains read-only with delegation disabled. Existing EvoSpec approvals and permission boundaries still apply.

## Installation

Close Studio and finish any work using the installed CLI. From v0.25.5, run `olympus update --execute` to update the uv-managed CLI and global OpenCode resources. For Fast Install, Fast Uninstall, older versions and recovery, see the [v0.25.6 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.25.6/docs/INSTALLATION.md).

## Verify installation

For a read-only check, confirm that `olympus version` reports `v0.25.6`. Run `olympus doctor --scope global`, `olympus profiles list` and, on Windows, `olympus --check`. See [release identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.25.6/docs/INSTALLATION.md#release-selection-identity-and-executable-source).

## v0.25.5

### Highlights

- Installed Studio reuses its compiled interface across launches. It checks the source files, images and dependency lockfile before reuse and rebuilds when they change.
- You can edit profiles with the local catalog as soon as they appear. Studio checks the Olympus OpenCode profile in the background and shows when its models are ready. If discovery fails, select **Retry** to refresh the catalog without losing your edits.
- Catalog and release checks can run while you review or apply a profile. Studio still asks for confirmation before changing the active team. The update dialog shows how to close Studio and update from the terminal.

### Capability limits

- The first launch and a rebuild still require Node.js and npm. Preparation time depends on the machine and which dependencies npm has cached.
- A local catalog entry does not guarantee access to a model. Check provider availability before applying a selection. Atlas remains read-only with delegation disabled.

## Installation

Select **End web session** in Studio and finish work that uses the installed CLI. From v0.25.4, run `olympus update --execute` to update the uv-managed CLI and global OpenCode resources. For Fast Install, Fast Uninstall, older versions and recovery, see the [v0.25.5 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.25.5/docs/INSTALLATION.md).

## Verify installation

For a read-only check, confirm that `olympus version` reports `v0.25.5`. Run `olympus doctor --scope global`, `olympus profiles list` and, on Windows, `olympus --check`. Open `olympus ui`, end the web session and reopen it to check startup and the catalog. See [release identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.25.5/docs/INSTALLATION.md#release-selection-identity-and-executable-source).

## v0.25.4

### Highlights

- Kael now previews EvoSpec chat grants, replacements and revocations in two lines. A question explains the permission changes and duration. A trust note explains who relays consent. The revision and proposal ID stay private.
- Veyra and Vera can still search and read permitted files. OpenCode now denies session and worktree management, media generation, classification and direct writes for both investigators.
- The OpenCode launcher checks the full response header block before forwarding it. A malformed field produces a single error response without exposing upstream data.
- Kael and Kovan use OpenCode's native exit status for standalone EvoSpec commands. The launcher distinguishes an invalid command from a lost session. A rejected call stays stopped.
- On Windows, the updater reports the process ID and executable name when the verified uv installation is in use. With this version installed, `olympus update --execute --wait 300` can wait up to five minutes for those processes to exit on their own.
- The English and Spanish guides show how to open Studio with `olympus ui` and finish the web session before an update.

### Capability limits

- Investigator restrictions use native action names. Review third-party tools separately or start a fresh analysis-only session for work on supplied evidence.
- The Windows check covers accessible executable paths. It cannot identify every file lock. Keep the backup directory and check the reported recovery state if activation fails.
- EvoSpec decisions require an active grant, an independent reviewer and verified evidence. A lost binding requires a fresh state check before recovery. Atlas remains read-only with delegation disabled.

## Installation

Close Studio and finish work that uses the installed CLI. From v0.25.3, run `olympus update --execute` to update the uv-managed CLI and global OpenCode resources. The optional wait flag becomes available after this upgrade. For Fast Install, Fast Uninstall, older versions and recovery, see the [v0.25.4 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.25.4/docs/INSTALLATION.md).

## Verify installation

For a read-only check, confirm that `olympus version` reports `v0.25.4`. Run `olympus doctor --scope global`, `olympus profiles list` and, on Windows, `olympus --check`. See [release identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.25.4/docs/INSTALLATION.md#release-selection-identity-and-executable-source).

## v0.25.3

### Highlights

- Kael and Kovan reuse current EvoSpec readiness checks or run `evospec doctor` separately. The native launcher keeps the private workflow session out of diagnostics.
- Kovan recognizes a successful session opening and continues with the same binding when Kael resumes the review. Delegated reviews, acceptance and closure now have separate instructions for the fields each action requires.

### Capability limits

- Start `olympus` in the project and keep the launcher running. If the private binding is lost, stop and check the Feature before recovery. Delegated decisions still require an active grant, independent review and verified evidence.
- Atlas remains read-only with delegation disabled.

## Installation

From v0.25.2, run `olympus update --execute` to update the uv-managed CLI and global OpenCode resources together. Keep the backup directory shown by the updater. For Fast Install, Fast Uninstall, earlier versions and recovery, see the [v0.25.3 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.25.3/docs/INSTALLATION.md).

## Verify installation

For a read-only check, confirm that `olympus version` reports `v0.25.3`. Run `olympus doctor --scope global`, `olympus profiles list` and, on Windows, `olympus --check`. See [release identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.25.3/docs/INSTALLATION.md#release-selection-identity-and-executable-source).

## v0.25.2

### Highlights

- Open Studio with `olympus ui`, `olympus studio` or `olympus profiles`. Use `olympus help` for the command map and `olympus help config apply` for a specific action.
- Studio shows progress during global profile changes and reports stage timings in the terminal. It reuses the renderer during each change and avoids starting a second CLI to read the version. File checks, backups and recovery remain in place.
- Kael and Kovan check for private EvoSpec session support before delegated evidence review. Kovan verifies the closed Feature directly, including its revision and pending reports.

### Capability limits

- Start `olympus` in the project and keep the launcher running for EvoSpec continuity. Standalone OpenCode lacks the private binding. Stop if it is lost and verify state before recovery.
- Atlas remains read-only with delegation disabled. Studio timings vary by machine. If the browser disconnects, reload and check the active team before making another change.

## Installation

From v0.25.1, run `olympus update --execute` to update the uv-managed CLI and global OpenCode resources together. Keep the backup directory shown by the updater. For Fast Install, Fast Uninstall, earlier versions and recovery, see the [v0.25.2 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.25.2/docs/INSTALLATION.md).

## Verify installation

For a read-only check, confirm that `olympus version` reports `v0.25.2`. Run `olympus doctor --scope global`, `olympus profiles list` and, on Windows, `olympus --check`. See [release identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.25.2/docs/INSTALLATION.md#release-selection-identity-and-executable-source).

## v0.25.1

### Highlights

- Run `olympus update` to check the latest stable version. Starting with this CLI, `olympus update --execute` upgrades an existing uv installation and its global OpenCode resources together. It checks the installed version, managed files, preferences and saved profiles.
- Studio closes disconnected browser requests without sending a second response or repeating an operation. If the connection drops while saving, reload Studio to check whether the profile was saved.

### Capability limits

- The updater requires Git, uv, a healthy global installation and locally available build dependencies. It builds offline after fetching the official tag. It keeps a backup for each upgrade and restores the previous CLI when the previous managed state is verified. A late failure or forced interruption can require [manual recovery](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.25.1/docs/INSTALLATION.md#update-the-cli-and-opencode-together).
- Atlas remains read-only with delegation disabled. Existing personal profiles and role settings stay in place.

## Installation

For Fast Install and Fast Uninstall, see the [v0.25.1 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.25.1/docs/INSTALLATION.md). From v0.24.0 or earlier, use the public installer or upgrade the CLI manually once. After a manual CLI upgrade, preview with `olympus install --dry-run` and refresh global resources with `olympus install --execute`.

## Verify installation

For a read-only check, confirm that `olympus version` reports `v0.25.1`. Run `olympus doctor --scope global`, `olympus profiles list` and, on Windows, `olympus --check`. See [release identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.25.1/docs/INSTALLATION.md#release-selection-identity-and-executable-source).

## v0.24.0

### Highlights

- Studio groups Lite, Plus, Pro and Premium under Official profiles. My profiles holds personal copies. The active team stays visible while you review another profile.
- List saved teams with `olympus profiles list`. Preview a personal team with `olympus profiles --saved "My team"` and add `--execute` to apply it. A personal copy can share a name with an official profile.
- Restore the previous six model and reasoning assignments after restarting Studio or switching from the terminal. Preview with `olympus profiles restore` and confirm with `olympus profiles restore --execute`. See the [profile guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.24.0/docs/guide/model-profiles.md#terminal).

### Capability limits

- Each profile change keeps one previous team. Restoring swaps the two teams. The sandbox forgets changes when its server stops.
- Balanced and Token Efficient retire as templates. Active assignments stay in place. Use **Save as…** in the updated Studio to keep a named copy before switching. Older readers cannot load the new restore field after a switch.
- Atlas remains read-only with delegation disabled. Profile selection preserves permissions, extensions and the parallelism limit.

## Installation

For Fast Install and Fast Uninstall, see the [v0.24.0 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.24.0/docs/INSTALLATION.md). After upgrading the CLI, preview the global refresh with `olympus install --dry-run` and apply it with `olympus install --execute`.

## Verify installation

For a read-only check, confirm that `olympus version` reports `v0.24.0`. Run `olympus doctor --scope global`, `olympus profiles list` and, on Windows, `olympus --check`. See [release identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.24.0/docs/INSTALLATION.md#release-selection-identity-and-executable-source).

## v0.23.0

### Highlights

- Choose [Lite, Plus, Pro or Premium](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.23.0/docs/guide/model-profiles.md) for all six OpenCode roles in Studio or with `olympus profiles`. Preview a preset by name and add `--execute` to apply it globally.
- Roles without explicit overrides inherit Plus. Existing overrides and saved profiles are preserved. The bundled offline catalog recognizes GPT-6.3 Astra. Token Efficient remains available in Studio.

- Run `olympus` to open a dedicated OpenCode 2.6.7 profile on Windows. `opencode` keeps the ordinary client. Both retain Build and Plan. Use `olympus --check` to verify the dedicated profile without submitting a prompt.
- [Migrate an existing global installation](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.23.0/docs/INSTALLATION.md#isolated-opencode-profile) with an explicit preview and execution. The two profiles keep separate OpenCode credentials and histories.
- Build and Plan cannot start or resume Olympus specialists in the dedicated profile. Atlas remains read-only with delegation disabled.
- Kael and Kovan distinguish exercising an active EvoSpec 0.23.0 chat grant from human approvals and grant changes. Each delegated action requires independent evidence review and its own verified receipt.
- Enabling an extension preserves canonical line endings even in mixed Windows checkouts.

### Capability limits

- Atlas cannot delegate. An EvoSpec chat grant never authorizes self-review, changes to its own scope or human-only decisions.
- Catalog recognition does not guarantee provider access. The dedicated OpenCode profile requires its own sign-in. On Windows with OpenCode 2.6.7, [one renewal per profile](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/459) succeeded using the same ChatGPT account and independent token-sharing authorizations.

## Installation

For Fast Install and Fast Uninstall, see the [v0.23.0 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.23.0/docs/INSTALLATION.md). For existing global installations, review the migration preview before switching profiles.

## Verify installation

For a read-only check, confirm that `olympus version` reports `v0.23.0`. Run `olympus doctor --scope global` and, on Windows, `olympus --check`. Inspect assignments with `olympus profiles list`. See [release identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.23.0/docs/INSTALLATION.md#release-selection-identity-and-executable-source).

## v0.22.0

### Highlights

- On Windows with OpenCode 2.6.7, use the [optional native launcher](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.22.0/docs/WORKFLOWS.md#start-kael-on-build-and-atlas-on-plan) to run Kael on Build and Atlas on Plan. Check the configuration without sending a prompt with `olympus opencode native --check`.
- Kael routes multi-file investigations to Veyra, reuses findings and passes Kovan’s edit and test evidence to Vera. Independent investigations can overlap. The activity display tracks active and peak work.
- The native launcher isolates evidence-only assignments in fresh sessions. For recognized persistent shell operations, the permission dialog shows the command, risk and working directory. Kovan reports observed exit codes to Kael.
- In EvoSpec chat, Kael can resume the same Kovan for report review and Feature closure. Each action requires its own preview and explicit confirmation. Use [EvoSpec commands with the closure preview fix](https://github.com/Edulynch/OpenCode-EvoSpec/pull/283).

### Capability limits

- Atlas remains read-only and cannot delegate. The native terminal blocks a switch to Atlas while tracked work or approvals remain open. Processes detached from OpenCode can outlive that check.
- The launcher is opt-in and requires OpenCode 2.6.7. Standard launches keep the installed agents. The model defaults are unchanged.

## Installation

For Fast Install and Fast Uninstall, see the [v0.22.0 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.22.0/docs/INSTALLATION.md). After upgrading the CLI, run `olympus install` to refresh global OpenCode resources.

## Verify installation

For a read-only check, confirm that `olympus version` reports `v0.22.0` and run `olympus doctor --scope global`. See [release identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.22.0/docs/INSTALLATION.md#release-selection-identity-and-executable-source).

## v0.21.0

### Highlights

- Start Codex CLI with Kael automatically. Preview one project with `olympus codex install --default` or all projects with `olympus codex install --global --default`. Review the paths before adding `--execute`.
- Prefer to ask for Kael by name? Use `olympus codex install --kael-skill` to preview the optional `$kael` skill. All three options include five native specialists and work without a manual `host.toml`.
- Keep your own instructions outside the managed block in `AGENTS.md`. Updates and removal preserve that text. Switch modes by uninstalling the old setup first.
- Resume work with EvoSpec Direct in the current project without MCP. Connect each project separately, even when Kael is global.
- [English guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.21.0/docs/guide/codex.md#kael) · [Guía en español](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.21.0/docs/guide/codex-es.md#kael)

### Capability limits

- Codex remains experimental. [Windows discovery checks](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.21.0/specs/010-default-kael-for-codex-cli/evidence.md) confirmed the guide and five specialist definitions on Codex CLI 0.179.0 without running a model. Six-role execution and autonomous writes remain unqualified.
- Kael inherits the session model and permissions. Protected EvoSpec decisions still require human review. OpenCode remains the supported runtime.

## Installation

For Fast Install and Fast Uninstall, see the [v0.21.0 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.21.0/docs/INSTALLATION.md). Install the CLI with uv. For OpenCode, run `olympus install` to refresh global resources. For Codex, choose one setup in the guide above.

## Verify installation

For a read-only version check, confirm `olympus version` reports `v0.21.0`. From the project root, run `olympus codex doctor --json` for a local profile or `olympus codex doctor --global --json` for global Kael. For OpenCode, run `olympus doctor --scope global`. See [release identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.21.0/docs/INSTALLATION.md#release-selection-identity-and-executable-source).

## v0.20.0

### Highlights

- Try Codex CLI from a project without replacing local instructions. Preview the optional Kael skill or ask for a Git patch with `olympus codex work`. You review, apply and test the patch.
- Add `--budget 8 90000 4000` to share up to eight model requests between Kael and Kovan. Token thresholds apply between responses. The final response can exceed them.
- Preview independent Codex profiles in Studio Web and check an optional EvoSpec Direct integration separately from OpenCode.
- [English guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.20.0/docs/guide/codex.md) · [Guía en español](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.20.0/docs/guide/codex-es.md)

### Capability limits

- Codex remains experimental. [One Windows x64 pilot](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/428#issuecomment-7884416204) used Codex CLI 0.179.0 and GPT-6 Luna. The live path checks the exact client build and a separate ChatGPT profile. Six-role execution and autonomous writes remain unqualified.
- OpenCode remains the supported runtime. No personal migration is required.

## Installation

For Fast Install and Fast Uninstall, see the [v0.20.0 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.20.0/docs/INSTALLATION.md). Install the CLI with uv. For OpenCode, run `olympus install` to refresh global resources. For Codex CLI, skip the OpenCode setup.

## Verify installation

For a read-only check, confirm `olympus version` reports `v0.20.0`. For Codex, preview a task without `--run`. For OpenCode, run `olympus doctor --scope global`. See [release identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.20.0/docs/INSTALLATION.md#release-selection-identity-and-executable-source).

## v0.19.2

### Highlights

- Olympus Studio Web now supports English and Spanish. Use **EN / ES** beside the theme controls to switch languages without losing unsaved edits or changing your theme.
- Try `olympus profiles --sandbox` with temporary profiles or open your global team with `olympus profiles`. Studio translates agent roles, dialogs, accessible labels, notices and errors. Your profile names, model identifiers and release notes stay as written.
- See the [English guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.19.2/docs/guide/model-profiles.md) or [guía en español](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.19.2/docs/guide/perfiles-de-modelos.md).

### Capability limits

- Studio uses the first supported browser language and defaults to English. Reloading keeps your choice when browser storage is available. A new port starts with the browser preference.
- Studio requires Node.js 24+ and npm and may download dependencies. Keep the local session link private. End the web session from the sidebar or press Ctrl+C.

## Installation

For Fast Install and Fast Uninstall, follow the [v0.19.2 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.19.2/docs/INSTALLATION.md). For an existing uv installation, install the v0.19.2 tag and run `olympus install` to refresh global resources.

## Verify installation

For read-only verification, confirm `olympus version` reports `v0.19.2` and run `olympus doctor --scope global`. See [release identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.19.2/docs/INSTALLATION.md#release-selection-identity-and-executable-source).

## v0.19.1

### Highlights

- Olympus Studio Web opens in your browser with `olympus profiles`. Try `olympus profiles --sandbox` to experiment with temporary profiles. Both commands still accept `--web`.
- Choose **Sistema** (system), **Claro** (light) or **Oscuro** (dark mode) in the header without losing unsaved changes. The theme survives a reload. A new browser port starts with the system theme.
- Studio now runs entirely in your browser and a local Python process. Review all six assignments before applying a profile. See the [English guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.19.1/docs/guide/model-profiles.md) or [guía en español](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.19.1/docs/guide/perfiles-de-modelos.md).

### Capability limits

- Studio requires Node.js 24+ and npm and may download dependencies. Keep the local session link private. Choose **Cerrar sesión web** or press Ctrl+C to stop the server.
- Studio displays release notes. Install updates from your terminal. Upgrades preserve profile settings, extensions and the parallelism limit.

## Installation

For Fast Install and Fast Uninstall, follow the [v0.19.1 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.19.1/docs/INSTALLATION.md). For an existing uv installation, install the v0.19.1 tag and run `olympus install` to refresh global resources.

## Verify installation

For read-only verification, confirm `olympus version` reports `v0.19.1` and run `olympus doctor --scope global`. See [release identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.19.1/docs/INSTALLATION.md#release-selection-identity-and-executable-source).

## v0.19.0

### Highlights

- Try Olympus Studio Web Preview with `olympus profiles --web --sandbox`. Save, rename, apply and restore temporary profiles without changing your OpenCode team.
- Run `olympus profiles --web` to manage saved profiles, compare model and reasoning changes for all six agents, and confirm before applying them. Existing overrides, extensions and the parallelism limit are preserved during upgrades.
- See your installed version, check for updates and browse model variants from OpenCode. Read the [English guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.19.0/docs/guide/model-profiles.md) or [guía en español](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.19.0/docs/guide/perfiles-de-modelos.md).

### Capability limits

- The optional web client requires Node.js 24+ and npm. It prepares React locally and may download dependencies. It listens only on loopback. Keep the session link private and stop the server with **Cerrar sesión web** or Ctrl+C.
- Web Preview checks for updates without installing them.

## Installation

For Fast Install and Fast Uninstall, follow the [v0.19.0 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.19.0/docs/INSTALLATION.md). For an existing uv installation, install the v0.19.0 tag and run `olympus install` to refresh global resources.

## Verify installation

For read-only verification, confirm `olympus version` reports `v0.19.0` and run `olympus doctor --scope global`. See [release identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.19.0/docs/INSTALLATION.md#release-selection-identity-and-executable-source).

## v0.18.4

### Highlights

- You can now select `persistent` for GPT-6.3 Astra and Astra Fast in OpenCode. If Kael already uses either model, run `olympus kael set-effort persistent --scope global` to opt in for Kael only.
- The CLI and Windows installer preserve the variant across updates even when Models.dev lists efforts only up to `max`. The CLI keeps the source column aligned for longer variant names.

### Capability limits

- Token Efficient and Balanced keep their existing settings. Upgrading leaves your model and effort overrides in place.
- OpenCode and your provider determine variant availability. Olympus validates configuration without checking account access or quota.

## Installation

For Fast Install and Fast Uninstall, follow the [v0.18.4 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.18.4/docs/INSTALLATION.md). For an existing uv installation, install the v0.18.4 tag and run `olympus install` to refresh global resources.

## Verify installation

For read-only verification, confirm `olympus version` reports `v0.18.4` and run `olympus doctor --scope global`. See [release identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.18.4/docs/INSTALLATION.md#release-selection-identity-and-executable-source).

## v0.18.3

### Highlights

- Compare Token Efficient and Balanced in the [English](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.18.3/docs/guide/model-profiles.md) and [Spanish](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.18.3/docs/guide/perfiles-de-modelos.md) guides. Both include commands for switching profiles while keeping your extensions.
- Valid draft pull requests now wait for review. The promotion check ignores outdated commits and reads the current pull request state.
- Authenticated promotion and release requests now reject redirects. The Windows installation test selects the latest immutable release and verifies its tag, installer, CLI version and cleanup.

### Capability limits

- Balanced remains in testing. This patch leaves the default profile and installed configuration unchanged.
- The Windows lifecycle test uses a simulated OpenCode host. Native V2 permission checks run separately.

## Installation

For Fast Install and Fast Uninstall, follow the [v0.18.3 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.18.3/docs/INSTALLATION.md). For an existing uv installation, install the v0.18.3 tag and run `olympus install` to refresh global resources.

## Verify installation

For read-only verification, confirm `olympus version` reports `v0.18.3` and run `olympus doctor --scope global`. See [release identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.18.3/docs/INSTALLATION.md#release-selection-identity-and-executable-source).

## v0.18.2

### Highlights

- On Linux, when the global installer refuses a directory because other users can write to it, the error now shows the full path of the affected directory, including a parent directory. Thanks to [Han Ming](https://github.com/hanming5) for [#349](https://github.com/Edulynch/OpenCode-OlympusAgents/pull/349).
- The installer suggests `chmod go-w` only for a non-root user's final directory under a private parent they own, with neither the sticky nor setgid bit on the directory. Use that advice only for a directory intended for your exclusive use.

### Capability limits

- The installer still rejects unsafe permissions and never changes them automatically. For shared paths, choose a private configuration directory. The diagnostic does not suggest changing permissions on ancestors or when running as root.

## Installation

Use the [v0.18.2 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.18.2/docs/INSTALLATION.md) for Fast Install, Fast Uninstall, the uv-managed CLI, and the explicit global resource lifecycle. For an existing uv installation, install the verified v0.18.2 tag, then run `olympus install` to refresh global resources. Preserve user configuration and explicitly preview and apply any intended managed project updates.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.18.2/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only verification. Confirm `olympus version` reports v0.18.2 and run `olympus doctor --scope global`. Observe fresh OpenCode sessions; a configured ceiling is not proof of parallel execution.

## v0.18.1

### Highlights

- Run OpenCode permission checks, project deadlines and shell cancellation on separate Windows runners so cleanup can verify process ownership independently.
- Require all three native jobs to confirm the same source, workflow, runtime and run attempt before publication.

### Capability limits

- This patch changes CI and release verification. Agent behavior, models, installer commands and extension defaults remain unchanged.
- Native checks use isolated fixtures and a local model stub. They do not exercise hosted inference or interactive permission dialogs.

## Installation

Use the [v0.18.1 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.18.1/docs/INSTALLATION.md) for Fast Install, Fast Uninstall, the uv-managed CLI, and the explicit global resource lifecycle. For an existing uv installation, install the verified v0.18.1 tag, then run `olympus install` to refresh global resources. Preserve user configuration and explicitly preview and apply any intended managed project updates.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.18.1/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only verification. Confirm `olympus version` reports v0.18.1 and run `olympus doctor --scope global`. Observe fresh OpenCode sessions; a configured ceiling is not proof of parallel execution.

## v0.18.0

### Highlights

- Manage optional Engram and EvoSpec integrations with `olympus config enable-extension` and `disable-extension`. Both start disabled. See the [extension guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.18.0/docs/reference/extensions.md) for setup and scope.
- Kael reassesses independent work as results arrive. Kael and Kovan now have clearer guidance for bounded tasks, preserving test outcomes and checking local documentation before external lookups.
- Windows CI runs independent shell probes concurrently and distributes CLI lifecycle checks across five runners.

### Capability limits

- Engram restrictions apply to managed global Kael permissions. EvoSpec continuity filtering requires a compatible prompt API client and adapter. OpenCode 2.5.1's built-in delegation forwards only text.
- Agent guidance does not guarantee parallel execution or lower costs. Model and effort defaults are unchanged.

## Installation

Use the [v0.18.0 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.18.0/docs/INSTALLATION.md) for Fast Install, Fast Uninstall, the uv-managed CLI, and the explicit global resource lifecycle. For an existing uv installation, install the verified v0.18.0 tag, then run `olympus install` to refresh global resources. Preserve user configuration and explicitly preview and apply any intended managed project updates.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.18.0/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only verification. Confirm `olympus version` reports v0.18.0 and run `olympus doctor --scope global`. Observe fresh OpenCode sessions; a configured ceiling is not proof of parallel execution.

## v0.17.6

### Highlights

- Hide the Olympus activity HUD when Kael has no child sessions. Refresh the counters when switching sessions and when OpenCode batches activity events (#350, #351).
- Keep the completed turn summary visible after delegated work finishes. Hide it on the next turn without delegation and after submitting a Build or Plan message.

### Capability limits

- OpenCode 2.5.1 keeps agent selection local until submission. A previous Kael summary can remain visible while drafting a Build or Plan message.
- Returning to a session can show historical children under View. The live turn peak is not persisted across navigation.

## Installation

Use the [v0.17.6 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.17.6/docs/INSTALLATION.md) for Fast Install, Fast Uninstall, the uv-managed CLI, and the explicit global resource lifecycle. For an existing uv installation, install the verified v0.17.6 tag, then run `olympus install` to refresh global resources. Preserve user configuration and explicitly preview and apply any intended managed project updates.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.17.6/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only verification. Confirm `olympus version` reports v0.17.6 and run `olympus doctor --scope global`. Observe fresh OpenCode sessions; a configured ceiling is not proof of parallel execution.

## v0.17.5

### Highlights

- Show the activity HUD only for Kael sessions and remove redundant role prefixes from child task labels (#344, #345).
- Kael can assign independent work to isolated native worktrees when the expected benefit justifies setup and integration. It reassesses ready work as individual results arrive and keeps coupled edits with one writer (#268, #346).
- Kovan checks the destination before editing after a move. On a confirmed patch context mismatch with no applied changes, it rereads the affected lines and tries one smaller correction.
- Carry offline constraints through delegation and verification. Check tool attempts separately from functional results.

### Capability limits

- Concurrency depends on the task, native permissions and available isolation. There is no guaranteed speedup. Offline instructions do not enforce network isolation. The four-stream Windows trial used additional project-local tool denials and an external grader.

## Installation

Use the [v0.17.5 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.17.5/docs/INSTALLATION.md) for Fast Install, Fast Uninstall, the uv-managed CLI, and the explicit global resource lifecycle. For an existing uv installation, install the verified v0.17.5 tag, then run `olympus install` to refresh global resources. Preserve user configuration and explicitly preview and apply any intended managed project updates.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.17.5/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only verification. Confirm `olympus version` reports v0.17.5 and run `olympus doctor --scope global`. Observe fresh OpenCode sessions; a configured ceiling is not proof of parallel execution.

## v0.17.4

### Highlights

- Supersede unpublished v0.17.3. Authenticate repository-bound proof metadata reads in the isolated tag, draft and publish jobs with minimal Actions read permission; keep exact proof, source, runtime, immutable release and write-boundary checks unchanged. The job token is never sent to npm or forwarded on redirects.

- Preserve observed Activity HUD turn and peak metrics while the composer slot is temporarily unavailable, without polling, persistent state, or new dependencies. Dispose the observer on a genuine route change (#268, #342).
- Identify independent ready assignments before the first non-trivial delegation and reassess demand after relevant results or decisions. Dispatch eligible work without forced fan-out or unsafe overlapping writers (#268, #342).
- Render the exact Kovan delegation contract from one canonical source for Kael and Kovan. Clarify applicable effect scopes, excluded targets, role-specific result reconciliation, writer isolation, and truthful scope reporting (#268, #342).

### Capability limits

- A live OpenCode 2.5.1 bounded read-only probe of the HUD and adaptive dispatch change observed two specialist sessions overlapping for about 27.5 seconds and a final `Active 0 · Turn 2 · Peak 2`. This does not establish arbitrary-mission decomposition, rolling refill, or a guaranteed concurrency level. The final contract clarifications are renderer-verified; the earlier probe did not execute those clarifications. #268 remains open for real-workload acceptance.

## Installation

Use the [v0.17.4 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.17.4/docs/INSTALLATION.md) for Fast Install, Fast Uninstall, the uv-managed CLI, and the explicit global resource lifecycle. For an existing uv installation, install the verified v0.17.4 tag, then run `olympus install` to refresh global resources. Preserve user configuration and explicitly preview and apply any intended managed project updates.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.17.4/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only verification. Confirm `olympus version` reports v0.17.4 and run `olympus doctor --scope global`. Observe fresh OpenCode sessions; a configured ceiling is not proof of parallel execution.

## v0.17.3

### Highlights

- Preserve observed Activity HUD turn and peak metrics while the composer slot is temporarily unavailable, without polling, persistent state, or new dependencies. Dispose the observer on a genuine route change (#268, #342).
- Identify independent ready assignments before the first non-trivial delegation and reassess demand after relevant results or decisions. Dispatch eligible work without forced fan-out or unsafe overlapping writers (#268, #342).
- Render the exact Kovan delegation contract from one canonical source for Kael and Kovan. Clarify applicable effect scopes, excluded targets, role-specific result reconciliation, writer isolation, and truthful scope reporting (#268, #342).

### Capability limits

- A live OpenCode 2.5.1 bounded read-only probe of the HUD and adaptive dispatch change observed two specialist sessions overlapping for about 27.5 seconds and a final `Active 0 · Turn 2 · Peak 2`. This does not establish arbitrary-mission decomposition, rolling refill, or a guaranteed concurrency level. The final contract clarifications are renderer-verified; the earlier probe did not execute those clarifications. #268 remains open for real-workload acceptance.

## Installation

Use the [v0.17.3 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.17.3/docs/INSTALLATION.md) for Fast Install, Fast Uninstall, the uv-managed CLI, and the explicit global resource lifecycle. For an existing uv installation, install the verified v0.17.3 tag, then run `olympus install` to refresh global resources. Preserve user configuration and explicitly preview and apply any intended managed project updates.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.17.3/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only verification. Confirm `olympus version` reports v0.17.3 and run `olympus doctor --scope global`. Observe fresh OpenCode sessions; a configured ceiling is not proof of parallel execution.

## v0.17.2

### Highlights

- Remove the remaining NORMAL child-count heuristics from Kael's default adaptive, latency-first delegation policy. Preserve the configurable direct-child ceiling and safe independent-work, writer, authority, and result-reconciliation boundaries. Reuse reconciled worker sessions without needlessly serializing independent ready work (#268, #341).
- Keep observed Activity HUD peaks through temporary root-data gaps and same-route slot reattachment, without carrying trusted turn attribution across an unobserved gap. Correct the display of `Turn` versus `View`; reset turn-local metrics only on verified new user input (#268, #341).

### Capability limits

- The child ceiling is a policy limit, not a guaranteed native concurrency level or a target to fill. The HUD reports observed activity, not durable session telemetry or total delegation attempts. Focused regressions cover the corrected reducer and presentation paths; live interactive peak retention and rolling native parallelism remain subject to real-use acceptance under #268.

## Installation

Use the [v0.17.2 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.17.2/docs/INSTALLATION.md) for Fast Install, Fast Uninstall, the uv-managed CLI, and the explicit global resource lifecycle. For an existing uv installation, install the verified v0.17.2 tag with uv, then run `olympus install` to refresh global resources. Preserve user configuration; preview and explicitly apply intended managed project changes separately.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.17.2/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only verification. Confirm `olympus version` reports v0.17.2 and run `olympus doctor --scope global`. Verify the configured dispatch ceiling and observe real work in a fresh OpenCode session. The Models.dev cache remains independently refreshable using `olympus model refresh`.

## v0.17.1

### Highlights

- Refresh the Models.dev catalog independently of Olympus releases using a shared per-user cache. Doctor, install, and role model/effort setters attempt a refresh on a missing or 24-hour-old cache or an unrecognized model; `olympus model refresh` forces a manual refresh. Keep the last valid cache or bundled snapshot if the service is unavailable, and show manual refresh guidance in human-readable doctor only if an unrecognized model remains (#337, #338).
- Preserve Unicode in project primary-agent rendering on Windows consoles using legacy code pages. Resolve the discrepancy between direct installation verification and project doctor when applying a configured concurrency ceiling; retain exact managed-content and manifest integrity checks (#295, #339).

### Capability limits

- Refresh is command-driven, not a scheduled background job. Catalog validation is not a provider-access check; the bundled catalog remains an offline fallback. Explicit historical source diagnostics retain their own snapshot.
- Doctor does not rewrite managed project files. Previously affected projects need an explicit managed resource update; verify ownership and review the intended changes before applying. The Windows encoding regression and controlled refresh/fallback behavior were qualified; live Models.dev download from the local development environment was not verified.

## Installation

Use the [v0.17.1 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.17.1/docs/INSTALLATION.md) for Fast Install, Fast Uninstall, the uv-managed CLI, and the explicit global resource lifecycle. For an existing uv installation, install the verified v0.17.1 tag with uv, then run `olympus install` to refresh global resources. Preview and explicitly apply intended managed project changes separately.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.17.1/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only verification. Confirm `olympus version` reports v0.17.1, run `olympus doctor --scope global`, and check affected managed projects with project doctor. Run `olympus model refresh` if the catalog needs an immediate refresh; successful refresh requires access to Models.dev.

## v0.17.0

### Highlights

- Consolidate Olympus into six stable roles: Kael, Atlas, Kovan, Veyra, Vera and Talos. Kael remains the default orchestrator; Atlas is also available as a read-only primary or direct adviser. Retire Helios, Nox, Thales and the three Olympus task slash commands. Ordinary tasks use plain language and adaptive delegation with a default ceiling of 10 direct children, configurable from 1 to 20. Align Activity HUD agent identities with the new roster and preserve the current roles' model defaults (#327).
- Let Kael use native project-scoped Read, Glob, Grep and List when permitted, before delegating discovery. Keep shell, execution and edits delegated; use concise evidence handoffs rather than transcribing whole documents (#331).
- Simplify the uv-managed lifecycle: `olympus version` is local/offline; `olympus update` checks the official immutable stable release and prints the exact pinned uv install command instead of writing resources. Run that command separately, then use `olympus install` to install or refresh bundled global OpenCode resources. The `upgrade` alias is retired; explicit resource repair uses `olympus install --force` (#333).
- Support ownership-safe migration of the exact v0.16.5 project and global resource inventories. Retain preferences for current agents, preserve unrelated user resources, refuse drift and reconcile interrupted migrations without restoring retired files (#327).
- Focus FAST qualification on executable behavior, packaging, native permissions, security, ownership and recovery; retire simulated prompt-policy checks. Improve release metadata failure guidance without weakening publication or provenance gates (#325, #328, #329).

### Capability limits

- The direct-child ceiling is prompt guidance, not native scheduler enforcement. Interactive selector captions, model-provider task outcomes and performance improvements are not qualified by deterministic tests or native permission checks.
- Migration coverage is limited to the exact owned v0.16.5 inventory and isolated fixtures. Unsupported or incomplete historical manifests fail closed. Authentic pre-uv migration remains qualified on Linux only; macOS remains unqualified.
- The public bootstrap remains a separate lifecycle. Updating or removing the uv package alone does not install or remove global resources. Native permission coverage does not prove every OpenCode/runtime or model combination.

## Installation

Use the [v0.17.0 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.17.0/docs/INSTALLATION.md) for Fast Install, Fast Uninstall, and the uv-managed CLI and explicit resource lifecycle. For an existing uv installation, install the verified v0.17.0 tag with uv, then run `olympus install` to refresh resources. Earlier CLI versions, including v0.16.5, retain their original command semantics.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.17.0/docs/INSTALLATION.md#release-selection-identity-and-executable-source). Confirm that the intended uv-managed `olympus` resolves on PATH, `olympus version` reports v0.17.0 and `olympus doctor --scope global` passes after applying resources. Use `olympus update` for a read-only stable-release check.

## v0.16.5

### Highlights

- Avoid redundant immutable release acquisition and global installer dispatch when the installed uv CLI and verified global OpenCode resources already match the latest stable release (#321, #323). Report `Already up to date` without changing installed resources.
- Preserve the existing update path for version skew, unavailable metadata, incomplete or unhealthy installations, explicit checkout sources, and `--force` repair.
- Qualify repeated healthy updates, unchanged managed files and uv tool state, and the existing failure and force-repair paths in the isolated Windows smoke and CLI regression suite.

### Capability limits

- Local read-only verification still runs; uv package upgrades remain separate. No measured latency improvement is claimed.
- No changes to models, prompts, permissions, public bootstrap behavior, or platform support. macOS remains unqualified.

## Installation

Use the [v0.16.5 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.16.5/docs/INSTALLATION.md) for uv-first CLI management, global resource operations, Fast Install and Fast Uninstall, and transition safeguards.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.16.5/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only verification. Confirm `olympus version` and `olympus doctor --scope global`, then repeat `olympus update` to verify the healthy no-op.

## v0.16.4

### Highlights

- Avoid materializing the installed source tree for ordinary human-readable `olympus version` and `olympus --version` calls and default `olympus help`. Preserve the canonical version marker, bounded update lookup, explicit source validation and existing JSON version context (#317).
- Remove three obsolete manual qualification fixture preparers while retaining active behavioral and security checks (#317).
- Reuse identical workflow-owned release validation functions across tag, draft and publish jobs. Preserve independent writer permissions, exact native/FAST proof and immutable release guards; do not execute candidate code in privileged jobs (#318).
- Deduplicate identical FAST Windows runner setup and verification steps while preserving all job identities, shards, test-count checks and permissions (#319).

### Capability limits

- CLI package management and global OpenCode resources remain separate. A pinned Git tag is not a floating release channel. No changes to agent prompts, default models, permissions, or supported runtime behavior.
- The startup optimization avoids unnecessary staging; no measured latency improvement is claimed. JSON version output and operations that require the resource tree retain the existing materialization path.
- Existing mocked writer qualification is not evidence of a real public installer lifecycle or model-provider access. The representative pre-uv transition is qualified on Linux; the maintainer's Windows v0.16.3 migration was verified in that particular installation, not a general historical migration guarantee. macOS remains unqualified.

## Installation

Use the [v0.16.4 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.16.4/docs/INSTALLATION.md) for uv-first CLI management, global resource operations, Fast Install and Fast Uninstall, and transition safeguards.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.16.4/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only verification. Confirm the intended uv launcher resolves on PATH, run `olympus version` and `olympus doctor --scope global`, and distinguish CLI identity from installed resource state.

## v0.16.3

### Highlights

- Reuse the candidate's official stable OpenCode GitHub/npm proof in release write jobs. Recheck npm latest identity and SHA-512 integrity without repeated upstream GitHub release-history scans; retain exact native/FAST proof, source, asset, tag and immutability guards. v0.16.2 was integrated but remained unpublished after upstream GitHub HTTP 403 failures.
- Fix installed wheel resource materialization on Python implementations whose namespace-package Traversable accepts one joinpath component at a time.
- Exercise the existing real uv package lifecycle on the minimum supported Python 3.11 on Windows and Linux.
- Make uv the primary CLI installation, upgrade and removal route in both README languages. Keep global OpenCode resource operations explicit and the existing verified bootstrap as an advanced alternative.

### Capability limits

- CLI package management and OpenCode resources are separate. A pinned Git tag selects the CLI package, not a floating release channel; resource install/update selects the latest immutable stable release. Historical resource selection uses the matching release guidance.
- The representative authentic pre-uv transition is qualified on Linux only. Do not remove a working Windows launcher or existing configuration before the replacement has been verified. macOS remains unqualified.
- Mocked release qualification does not establish a real public installer lifecycle or model-provider access.

## Installation

Use the [v0.16.3 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.16.3/docs/INSTALLATION.md) for the uv-first CLI lifecycle, global resource operations, Fast Install and Fast Uninstall, and transition safeguards.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.16.3/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only verification. Confirm the intended uv launcher resolves on PATH, run `olympus version` and `olympus doctor --scope global`, and distinguish CLI identity from installed resource state.

## v0.16.2

**Publication status:** integrated but not published. The automatic promotion stopped before creating the tag after upstream GitHub metadata returned HTTP 403. Superseded by v0.16.3; the changes below remain in source history.

### Highlights

- Fix installed wheel resource materialization on Python implementations whose namespace-package Traversable accepts one joinpath component at a time.
- Exercise the existing real uv package lifecycle on the minimum supported Python 3.11 on Windows and Linux.
- Make uv the primary CLI installation, upgrade and removal route in both README languages. Keep global OpenCode resource operations explicit and the existing verified bootstrap as an advanced alternative.

### Capability limits

- CLI package management and OpenCode resources are separate. A pinned Git tag selects the CLI package, not a floating release channel; resource install/update selects the latest immutable stable release. Historical resource selection uses the matching release guidance.
- The representative authentic pre-uv transition is qualified on Linux only. Do not remove a working Windows launcher or existing configuration before the replacement has been verified. macOS remains unqualified.
- Mocked release qualification does not establish a real public installer lifecycle or model-provider access.

## Installation

No public v0.16.2 installation route exists. See the v0.16.3 installation guide in the succeeding release notes once publication is verified.

## Verify installation

There is no public v0.16.2 release identity to verify. The original integrated source remains in repository history.

## v0.16.1

### Highlights

- Provision Python and uv explicitly in the read-only candidate and tagged-source qualification jobs. v0.16.0 remained unpublished because its release qualifier lacked the required runner prerequisite.
- Adopt standard Python packaging and the global `olympus` entry point with uv-managed environments, installation, upgrades, launchers and removal (#309, #310).
- Separate CLI package management from explicit OpenCode resource installation, update, removal and doctor operations. Package all required runtime resources, retain one canonical version and preserve ownership, user preferences and permission protections.
- Apply Zero Legacy Code: retire the custom distribution manager, superseded activation paths and obsolete historical migration fixtures, including the v0.12.10 to v0.15.0 qualification.
- Preserve immutable-release selection, provenance and existing applicable security checks. Use a verified newer source for CLI upgrades; an immutable source reference is not a floating update channel.

### Capability limits

- Real uv package lifecycle checks passed on hosted Windows and Linux. The representative authentic pre-uv v0.15.5 transition was qualified on Linux using separate tool/bin directories and preserving the original installation and resources. Historical Windows migration has not been qualified; do not assume an automatic in-place migration.
- Release qualification uses mocked OpenCode where documented. It does not prove real public installer lifecycle, universal runtime discovery or model-backed behavior. macOS remains unqualified.
- Package removal alone does not remove managed OpenCode resources. Older unsupported resource inventories are not automatically adopted or migrated.

## Installation

Use the [v0.16.1 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.16.1/docs/INSTALLATION.md) for uv prerequisites, Fast Install or Fast Uninstall and explicit CLI/resource operations. Existing pre-uv users should review the transition guidance and command-resolution limitations before replacing their working installation. Install or upgrade the CLI from an intended verified source, separately from resource updates.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.16.1/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only verification. Confirm the intended `olympus` executable resolves on PATH, run `olympus version` and `olympus doctor`, and distinguish CLI identity from installed resource state.

## v0.16.0

**Publication status:** integrated but not published. The pre-tag release qualifier failed on its uv prerequisite; no v0.16.0 tag or public release was created. Superseded by the v0.16.1 release preparation. The distribution changes below are preserved as source history.

### Highlights

- Adopt standard Python packaging and the global `olympus` entry point with uv-managed environments, installation, upgrades, launchers and removal (#309, #310).
- Separate CLI package management from explicit OpenCode resource installation, update, removal and doctor operations. Package all required runtime resources, retain one canonical version and preserve ownership, user preferences and permission protections.
- Apply Zero Legacy Code: retire the custom distribution manager, superseded activation paths and obsolete historical migration fixtures, including the v0.12.10 to v0.15.0 qualification.
- Preserve immutable-release selection, provenance and existing applicable security checks. Use a verified newer source for CLI upgrades; an immutable source reference is not a floating update channel.

### Capability limits

- Real uv package lifecycle checks passed on hosted Windows and Linux. The representative authentic pre-uv v0.15.5 transition was qualified on Linux using separate tool/bin directories and preserving the original installation and resources. Historical Windows migration has not been qualified; do not assume an automatic in-place migration.
- Release qualification uses mocked OpenCode where documented. It does not prove real public installer lifecycle, universal runtime discovery or model-backed behavior. macOS remains unqualified.
- Package removal alone does not remove managed OpenCode resources. Older unsupported resource inventories are not automatically adopted or migrated.

## Installation

No public v0.16.0 installation route exists. See the v0.16.1 installation guide in the succeeding release notes once publication is verified.

## Verify installation

There is no public v0.16.0 release identity to verify. The original integrated source remains available in repository history.

## v0.15.5

### Highlights

- Allow a single scoped Kovan writer to inspect relevant in-scope code and callers, diagnose bounded local defects, implement, and perform focused validation. Additional discovery and validation specialists are used only for materially distinct evidence or expertise (#306, #307).
- Distinguish an initially unknown local root cause from diagnosis that requires separate expertise or evidence beyond the authorized scope. Preserve required independent review, security routing, native permissions, ownership and result reconciliation (#306).
- Limit iterative evidence-loop guidance to Thales and remove hardcoded model-effort guidance from the diagnostic prompt. Configured model defaults and the agent topology remain unchanged (#306).
- Enforce the existing retry limit and deadline during eligible OpenCode runtime-metadata GET response reads in the release workflow. Mutation writes are not retried (#304, #305).

### Capability limits

- Routing remains prompt-mediated. Static and deterministic synthetic qualification does not establish real-model latency, token savings, delegation frequency, or autonomous runtime behavior; those outcomes remain unmeasured. No new scheduler, native permission expansion, concurrency change, model-default change, or cross-worktree capability is introduced.
- Release metadata retry improvements do not guarantee successful publication when upstream access is unavailable; publication provenance and immutability checks remain in force.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.15.5 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.15.5/docs/INSTALLATION.md). For an existing canonical-version installation, use the documented update command while retaining preferences.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.15.5/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and source-validation guidance.

## v0.15.4

### Highlights

- Carry the #299 live-effect correction forward: generic runtime reload or rediscovery capability alone does not require isolation for otherwise-authorized ordinary development. Concrete target-specific live dependencies or unresolved material uncertainty after a bounded check still require a proved isolated executor; ownership, managed-resource, and native permission safeguards remain intact.

### Capability limits

- Static policy qualification does not establish whether a particular target is loaded in an executing session or demonstrate downstream behavior. Separate downstream demonstration/live validation for #299 remains outstanding; no runtime acceptance is claimed here.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.15.4 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.15.4/docs/INSTALLATION.md). For an existing canonical-version installation, use the documented update command while retaining preferences.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.15.4/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and source-validation guidance.

## v0.15.3

**Publication status:** The `v0.15.3` source tag exists, but its release was not published. This historical entry does not imply that a v0.15.3 installer or release assets are available.

### Highlights

- Narrow live-effect checks to the exact proposed writes: generic runtime reload or rediscovery capability alone does not trigger isolation for otherwise-authorized ordinary development; unbound, incomplete, or negative inventory is inconclusive, and a target-specific live dependency or unresolved material uncertainty still requires a proved isolated executor (#299).

### Capability limits

- Static policy qualification does not establish whether a particular target is loaded in an executing session or reproduce a downstream live dependency. An unavailable, unbound, incomplete, or negative inventory is inconclusive, not proof of safety where concrete contrary target-specific evidence exists.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.15.3 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.15.3/docs/INSTALLATION.md). For an existing canonical-version installation, use the documented update command while retaining preferences.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.15.3/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and source-validation guidance.

## v0.15.2

### Highlights

- Prefer one scoped writer in the authorized primary's native checkout for ordinary implementation. Serialize writers when an eligible isolated route is unavailable; do not provision additional worktrees merely to fill Ultra slots (#296, #297).
- Distinguish Git provisioning, read access, and shell access from native session binding and edit eligibility. Require a supported native writer route when isolation is materially necessary, and request a primary in the intended authorized checkout when linked-child binding is unavailable (#296).
- Bound live-source and configuration isolation checks to material risks to the executing session. Retain fail-closed ownership, native ASK/DENY, and managed-resource protection without introducing extra permission probes for ordinary eligible in-scope work (#296).

### Capability limits

- Routing remains prompt-mediated. No new native cross-worktree writer capability, permission expansion, role topology, concurrency ceiling, or model defaults are introduced. Deferred native qualification remains tracked in #280.
- A representative disposable implementation changed one tracked source file in the original checkout, with no additional worktree; three existing tests passed with exit code 0. The precise native edit invocation was not captured in the supplied receipt. This does not establish the historical denial's effective rule or general cross-location support.
- Installation remains global and OpenCode-only. The independent launcher transition and project-doctor discrepancies remain tracked in #294 and #295.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.15.2 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.15.2/docs/INSTALLATION.md). For an existing canonical-version installation, use the documented update command while retaining preferences.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.15.2/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and source-validation guidance.

## v0.15.1

### Highlights

- Compact the Activity HUD into one activity-only header showing Active, Turn (or View when the input boundary is unverified), and Peak. Keep active direct-child rows, task titles, and concise overflow without adding permission or orchestration diagnostics (#268, #292).
- Remove the automatic Ultra receipt from user-facing responses for both Ultra commands; keep observed agent activity in the separate HUD. Preserve the exact admission, workstream, reconciliation, ownership, and underfill fields for internal use and requested diagnostics, explicit EXPECTED_OUTPUT contracts, and required performance measurements (#272, #292).
- Use protected master as the trunk for canonical same-repository pull requests. Automate immutable release publication from the exact integrated master candidate and its successful FAST and native OpenCode qualification proofs. Unchanged versions are a no-op; version-increasing releases retain the protected PR and maintainer admission requirements (#284, #287, #289, #290).
- Centralize the stable product version in `.project-version`. Both `olympus version` and `olympus --version` report the selected local version and its update status against the eligible published stable release, distinguishing an unavailable lookup from an available update (#284).
- Align Windows and Linux installer and update flows with canonical source-version identity and historical compatibility checks. Retain fail-closed release selection, existing preference preservation, and ownership-scoped repair (#284).

### Capability limits

- The Activity HUD remains passive, observational, and root-local. View does not establish a verified turn boundary. Compact presentation does not qualify actual rolling native concurrency, persistent orchestration, or capacity beyond eight direct children (#268).
- Ultra remains prompt-mediated rather than a native scheduler. No production model or effort defaults, role topology, concurrency ceilings, or native permission rules change; compact output is not proof of latency, token, or cost improvements (#272).
- The historical native ASK delegation stall was not reproduced in the current-source read and shell-hash baselines. No defect fix or complete native consent qualification is claimed (#286).
- Installation remains global and OpenCode-only. Existing automated mocked and native Windows qualification scopes do not establish interactive agent behavior, full public installer lifecycle acceptance, or native Linux/macOS qualification. Deferred native capabilities remain tracked in #280.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.15.1 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.15.1/docs/INSTALLATION.md). Use the documented update command to upgrade an existing installation while retaining preferences.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.15.1/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and source-validation guidance.

## v0.15.0

### Highlights

- Introduce a methodology-agnostic Execution Graph in the Ultra orchestration contract. Use Mini-Tasks with dependencies and scoped ownership, reserve capacity before dispatch, reconcile original native child results, and refill available slots as independent work becomes ready. Retain a default ceiling of four and a configurable range of one to eight (#268, #279).
- Consolidate duplicated Kael DAG instructions while preserving admission, identity, ownership, mode boundaries, and result reconciliation. The generated Kael prompt is 1,147 bytes smaller; no model or effort defaults change (#272, #281).
- Scope Activity HUD counters to observed root-user input delivery boundaries. Preserve completed-window metrics until a fresh, verified boundary, carry active children across turns, exclude inactive historical children from new-window counts, and retain passive view-local observation when turn attribution is unavailable. Invalidate uncertain pending correlations across reconnection gaps and reject stale enqueue evidence without leaving residual pending records (#268, #282).

### Capability limits

- The Execution Graph is an in-context orchestration contract, not a native scheduler, hard runtime quota, or durable persistence mechanism. Deterministic qualification does not establish actual rolling native concurrency, compaction recovery, or capacity beyond eight agents.
- The HUD reports observed activity and user-input attribution, not authoritative execution epochs or mission assignments. Offline tests cover reconnection and correlation behavior; interactive TUI qualification remains outstanding. Missed events are not replayed or reconstructed.
- No new production model or effort defaults, permissions, or role topology. Prompt-byte reduction is not proof of token, latency, cost, or quality improvements; broader real-model calibration remains pending (#272).
- The deferred native acceptance backlog remains tracked in #280. Production task-bound cancellation authority, active crash/restart recovery, cross-worktree writers, durable task admission and continuity, Goal composition, and higher-capacity execution remain unqualified. Installation remains global and OpenCode-only. Mocked release qualification and disposable Windows native compatibility checks do not establish interactive HUD or public installer lifecycle acceptance, or new native Linux/macOS OpenCode qualification.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.15.0 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.15.0/docs/INSTALLATION.md). Use the documented update command to upgrade an existing installation while retaining preferences.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.15.0/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and source-validation guidance.

## v0.14.0

### Highlights

- Improve agent display identities, the Activity HUD, and user-facing communication while retaining canonical native role IDs. Show up to eight distinct active direct children with conditional overflow and keep activity telemetry scoped to the current view (#271).
- Simplify capability preflight by separating the root delegation route from the selected executor's effective authority for the exact operation and resource. Reuse established ownership and validation evidence, reconcile original worker results once, and keep native DENY and scope boundaries intact (#272, #273).
- Consolidate duplicated lifecycle and JSON helpers in the global CLI and installer implementation without introducing a new runtime component (#263, #269).
- Reduce Windows CI critical-path work through permission-guard sharding while preserving required coverage and check identities (#264, #270).
- Require current stable OpenCode V2 compatibility evidence for a version-changing release. Bind the native qualification to the reviewed source, tree, workflow, runtime and successful attempt, and preserve the existing immutable publication checks (#261, #267).

### Capability limits

- Production model and effort defaults, native permission configuration, and concurrency settings are unchanged. The Activity HUD reports observed activity; it is not a scheduler or a hard runtime concurrency limit.
- The orchestration correction has scoped positive native evidence from a disposable Python correction task under experimental model-effort overlays. One accepted run does not establish general model calibration, consistent latency or token savings, independent production cancellation authority, or universal native ASK/DENY behavior.
- Installation remains global and OpenCode-only. Mocked release and disposable native permission qualification have different scopes from the public installation lifecycle and real-model engineering workloads. No new native Linux/macOS OpenCode qualification is claimed.
- Task admission and compaction continuity, production task-bound cancellation authority, active crash/restart recovery, and cross-worktree writer binding remain unqualified (#240, #242, #245).

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.14.0 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.14.0/docs/INSTALLATION.md). Use the documented update command to upgrade an existing installation while retaining preferences.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.14.0/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and source-validation guidance.

## v0.13.3

### Highlights

- Add explicit global preference reset commands for OpenCode (#257, #258). Use `olympus config reset --scope global` to restore model, effort, and orchestration inheritance; use `olympus config reset --models --scope global` to remove model and effort overrides while preserving the orchestration preference.
- Restore individual role preferences using `olympus <role> reset-model --scope global` or `olympus <role> reset-effort --scope global`. Remove the selected override instead of storing a copy of the current Core default. Validate the resulting model/effort pair before changing files.
- Require explicit `--scope global` for every reset, even from a managed project. OpenCode remains the only supported harness and may be selected explicitly with `--harness opencode`. Missing scope and unsupported scope, target, or harness selections fail before mutation.
- Extend the existing recoverable user-settings transaction to coordinate preference changes with affected managed agent files and manifest receipts. Preserve unrelated preferences, project files, and user-owned data. An already-inherited setting is a no-op. Ordinary update and force repair still preserve explicit preferences.

### Capability limits

- Reset operations are global and OpenCode-only; project-level reset and other harnesses are not supported. A reset restores Olympus preferences, not the entire OpenCode profile, provider configuration, credentials, permissions, or session history. Project override files remain unchanged; inherited values may follow global changes.
- Windows and Linux reset and recovery qualification uses disposable fixtures and injected interruptions. This evidence is not an end-to-end public installation lifecycle or real-model behavioral qualification.
- Task admission and compaction continuity, production task-bound cancellation authority, active crash/restart recovery, and cross-worktree writer binding remain unqualified (#240, #242, #245). No new native permission authority, performance guarantee, or native Linux/macOS OpenCode qualification is claimed.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.13.3 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.13.3/docs/INSTALLATION.md). Use the documented update command to upgrade an existing installation while retaining preferences. See [Olympus CLI](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.13.3/docs/INSTALLATION.md#olympus-cli) for the reset commands and recovery guidance.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.13.3/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and source-validation guidance.

## v0.13.2

### Highlights

- Support an explicit, ownership-verified migration from the v0.12.10 global installation to the nine-agent inventory. Windows uses the installed `olympus update`; Linux uses the official bootstrap's explicit non-force update action. Preserve user configuration, credentials, permissions, retained-role preferences, and `max_children`; retain valid Argus and Orin preferences as inactive data. Reject drifted retired files, unowned collisions, and unsupported inventories, and preserve recovery evidence across interruptions (#239, #254).
- Add opt-in project-local native direct-shell deadlines with physical-worktree consent and a finite execution budget. The deadline hook is disabled by default and is excluded from the global OpenCode runtime inventory (#242, #251).
- Qualify the native same-location delegation fallback and share exact-identity process cleanup across disposable Windows fixtures (#243, #248).
- Extend native Windows fixture coverage for directed cancellation of an exact shell job and its identified descendant, independent-workload survival, and reconciliation of original terminal shell results and partial effects across idle location reloads. These are test-only qualification increments, not production cancellation or automatic recovery features (#252, #253).
- Strengthen Windows preference-file identity checks, including the full native file identity and volume information, without claiming a reproduced ReFS-specific failure (#246, #247).
- Report unknown Models.dev model IDs once per CLI command or native installer invocation, while retaining capability validation and read-only diagnostic behavior (#238).
- Standardize contributor guidance and installer-facing messages in English; clarify the global agent overwrite confirmation (#244).

### Capability limits

- Migration qualification uses authentic prior installations, disposable Windows and Linux profiles, and controlled release transport. It does not establish public endpoint lifecycle acceptance. Linux requires the one-time bootstrap transition; other unsupported historical inventories remain fail-closed. Public installation remains global and OpenCode-only.
- Native Windows fixture evidence is scoped to the tested OpenCode V2 contracts. Direct-shell deadlines are opt-in, not a general process-tree guarantee. Production task-bound cancellation authority, active crash/restart recovery, cross-worktree writers, and full real-model task-admission and compaction continuity are not qualified (#240, #242, #245). No broader native permissions or cancellation authority is granted.
- Ultra remains a prompt-level strategy rather than a scheduler or hard runtime quota. No comparative performance, token savings, unattended factory throughput, joint OlympusAgents/EvoSpec compatibility, or new native Linux/macOS qualification is claimed.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.13.2 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.13.2/docs/INSTALLATION.md). For the supported historical transition, follow [Migrate a v0.12.10 installation](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.13.2/docs/INSTALLATION.md#migrate-a-v01210-installation) instead of uninstalling.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.13.2/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and source-validation guidance.

## v0.13.1

### Highlights

- Repair the release documentation gate for the nine-role inventory and current fail-closed legacy-manifest policy. Run tag-transition stability in FAST and require mocked release qualification before promotion to master (and on release-preparation PRs), without changing release write permissions or the immutable publication workflow.
- This version supersedes the unpublished v0.13.0 candidate, whose promotion failed pre-tag semantic qualification.
- Consolidate OlympusAgents into nine roles: Kael remains the execution coordinator, Atlas becomes a distinct planning and analysis primary, and the responsibilities of retired Orin and Argus move into the retained roster. Helios remains the performance specialist (#227, #228).
- Make `/olympus.ultra <prompt>`, `/olympus.performance <prompt>`, and the new `/olympus.performance-ultra <prompt>` respect the selected primary. Share the canonical Ultra admission and final receipt contract between Kael and Atlas, with useful independent workstreams, explicit underfill reasons, one writer per worktree, and improved Activity HUD reporting.
- Clarify ownership and self-development: distinguish project-owned extensions, canonical source edits, generated candidates, and protected installations. Retain the official renderer and separate candidate generation from activation.
- Strengthen configuration-apply recovery, writer-lock safety, manifest validation, and Windows archive rendering and diagnostic handling (#226, #228).
- Add the disjoint `EFFECT_ONLY` task contract for authorized non-source, non-Git effects with exact task-bound grants (#232). Extend offline Mission Readiness regression coverage for safe defaults, missing indispensable capabilities, and independent work despite optional or release-only checks (#233).

### Capability limits

- This release is intended for practical evaluation of the revised architecture. Contributor CI, offline regressions, and static or mocked release checks do not establish complete native behavioral acceptance of the nine-role candidate. Live OpenCode qualification, including command behavior from both primaries, effective permissions, Ultra ceilings 6 and 8, HUD observation, and unattended continuity, remains unverified for this release line (see #227 and #231).
- Ultra is a prompt-level strategy, not a scheduler or a hard runtime quota; no latency, token savings, or concurrency guarantee is claimed. Atlas remains read-only by contract, and task grants cannot override native DENY or replace native ASK consent.
- No joint OlympusAgents/EvoSpec compatibility or comparative benchmark result is claimed. Public installation remains global and OpenCode-only; no new native Linux or macOS qualification is claimed.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.13.1 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.13.1/docs/INSTALLATION.md). Public installation remains global and OpenCode-only.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.13.1/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and source-validation guidance.

## v0.13.0

Historical candidate: promotion failed before tag creation or publication. Superseded by v0.13.1.

### Highlights

- Consolidate OlympusAgents into nine roles: Kael remains the execution coordinator, Atlas becomes a distinct planning and analysis primary, and the responsibilities of retired Orin and Argus move into the retained roster. Helios remains the performance specialist (#227, #228).
- Make `/olympus.ultra <prompt>`, `/olympus.performance <prompt>`, and the new `/olympus.performance-ultra <prompt>` respect the selected primary. Share the canonical Ultra admission and final receipt contract between Kael and Atlas, with useful independent workstreams, explicit underfill reasons, one writer per worktree, and improved Activity HUD reporting.
- Clarify ownership and self-development: distinguish project-owned extensions, canonical source edits, generated candidates, and protected installations. Retain the official renderer and separate candidate generation from activation.
- Strengthen configuration-apply recovery, writer-lock safety, manifest validation, and Windows archive rendering and diagnostic handling (#226, #228).
- Add the disjoint `EFFECT_ONLY` task contract for authorized non-source, non-Git effects with exact task-bound grants (#232). Extend offline Mission Readiness regression coverage for safe defaults, missing indispensable capabilities, and independent work despite optional or release-only checks (#233).

### Capability limits

- This release is intended for practical evaluation of the revised architecture. Contributor CI, offline regressions, and static or mocked release checks do not establish complete native behavioral acceptance of the nine-role candidate. Live OpenCode qualification, including command behavior from both primaries, effective permissions, Ultra ceilings 6 and 8, HUD observation, and unattended continuity, remains unverified for this release line (see #227 and #231).
- Ultra is a prompt-level strategy, not a scheduler or a hard runtime quota; no latency, token savings, or concurrency guarantee is claimed. Atlas remains read-only by contract, and task grants cannot override native DENY or replace native ASK consent.
- No joint OlympusAgents/EvoSpec compatibility or comparative benchmark result is claimed. Public installation remains global and OpenCode-only; no new native Linux or macOS qualification is claimed.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.13.0 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.13.0/docs/INSTALLATION.md). Public installation remains global and OpenCode-only.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.13.0/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and source-validation guidance.

## v0.12.10

### Highlights

- Add `olympus update --force` on Windows and Linux to request a full reinstall of manifest-proven managed files and permit replacing drift only on those owned paths; preserve the normal update default and alias.
- Provide official Windows and Linux bootstrap force-update routes for installations whose older CLI cannot dispatch the option, without authorizing changes to unowned files, user-owned configuration/authentication/permissions, or newer installations.

### Capability limits

- Forced update is limited to manifest-proven managed paths. It does not adopt or remove unowned resources, create backups, authorize downgrades, or add macOS support.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.12.10 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.12.10/docs/INSTALLATION.md). Public installation remains global and OpenCode-only.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.12.10/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and source-validation guidance.

## v0.12.9

### Highlights

- Align all eleven OpenCode role configurations with OpenCode 2.4.0, including updated automation/browser rules and job-aware passive Activity HUD status with fallback behavior (#217).
- Narrow OpenCode 2.4.1 adjustments to the Windows Kael-to-Veyra handoff and Activity HUD; update Linux/WSL2 runtime badge and XERJ project-link documentation (#218).
- Add a hosted Windows public-installer lifecycle qualification workflow for immutable tagged-source, asset, and install/VerifyOnly/uninstall checks (#216).

### Capability limits

- A local mocked qualification does not establish a public v0.12.9 tag or endpoint result; Windows public latest-endpoint install/VerifyOnly/uninstall remains a separate hosted acceptance gate.
- OpenCode 2.4.1 changes are limited to the stated Windows handoff and Activity HUD scope; Linux/WSL2 badges and the XERJ link are documentation, not platform or project runtime qualification. No universal OpenCode/Linux, Desktop/catalog, or broader compatibility claim is made.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.12.9 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.12.9/docs/INSTALLATION.md). Public installation remains global and OpenCode-only.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.12.9/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and source-validation guidance.

## v0.12.8

### Highlights

- Since the public v0.12.3 release, add standalone workflows with evidence handling; clarify supported scope and evidence; keep Kael coordinator-only; and distinguish tool results from native permission and user-decision evidence.
- Carry applicable validation evidence across PR, CI, and release handoffs, requesting only the smallest check for a named gap. Separate `develop` contributor CI from manually merged `develop` → `master` promotion, and add the opt-in provenance-checked immutable GitHub Release path without a migration-time version bump.
- Fix the numeric release-draft ID handoff and allow a same-SHA draft to resume without repeating an already-completed mutation.
- Fix Windows release qualification when `TEMP`/`TMP` points to a fresh missing parent by creating the `opencode` temp directory before writing qualification receipts and transcripts.
- Fix Windows tagged-source qualification by keeping process temporary files at a short runner-temp root and validating the explicit Git archive inventory before running extracted source without `.git` metadata.

### Capability limits

- Mocked candidate qualification does not establish public tagged-archive or public-endpoint install, `VerifyOnly`, or uninstall behavior, and does not exercise a live OpenCode session or native permission decisions. No native Linux/macOS or WSL first-task support is claimed.
- Hosted contributor CI, human-only manual promotion, public-tag validation, and public-endpoint lifecycle qualification remain separate gates.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.12.8 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.12.8/docs/INSTALLATION.md). Public installation remains global and OpenCode-only.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.12.8/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and source-validation guidance.

## v0.12.7

### Highlights

- Since the public v0.12.3 release, add standalone workflows with evidence handling; clarify supported scope and evidence; keep Kael coordinator-only; and distinguish tool results from native permission and user-decision evidence.
- Carry applicable validation evidence across PR, CI, and release handoffs, requesting only the smallest check for a named gap. Separate `develop` contributor CI from manually merged `develop` → `master` promotion, and add the opt-in provenance-checked immutable GitHub Release path without a migration-time version bump.
- Fix Windows release qualification when `TEMP`/`TMP` points to a fresh missing parent by creating the `opencode` temp directory before writing qualification receipts and transcripts. The clean-root mocked qualification passed 60 markers after reproducing the missing-parent failure.
- Fix Windows tagged-source qualification by keeping process temporary files at a short runner-temp root and validating the Git-created archive inventory before running the extracted source without `.git` metadata.

### Capability limits

- Mocked qualification and Windows contributor CI are not public tagged-archive qualification or a public-endpoint install, `VerifyOnly`, or uninstall result. Linux lifecycle evidence remains limited to Ubuntu 24.04 under WSL 2; no WSL first-task, native Linux/macOS, or broader platform support is claimed.
- Static and mocked checks do not establish live native ASK UI or user approval/rejection. Hosted contributor CI, manual promotion, public-tag validation, and public-endpoint lifecycle qualification remain separate gates.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.12.7 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.12.7/docs/INSTALLATION.md). Public installation remains global and OpenCode-only.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.12.7/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and source-validation guidance.

## v0.12.6

### Highlights

- Since the public v0.12.3 release, add standalone workflows with evidence handling; clarify supported scope and evidence; keep Kael coordinator-only; and distinguish tool results from native permission and user-decision evidence.
- Carry applicable validation evidence across PR, CI, and release handoffs, requesting only the smallest check for a named gap. Separate `develop` contributor CI from manually merged `develop` → `master` promotion, and add the opt-in provenance-checked immutable GitHub Release path without a migration-time version bump.
- Fix Windows release qualification when `TEMP`/`TMP` points to a fresh missing parent by creating the `opencode` temp directory before writing qualification receipts and transcripts. The clean-root mocked qualification passed 60 markers after reproducing the missing-parent failure.

### Capability limits

- The Windows clean-`TEMP` result is mocked qualification evidence, not a public-endpoint install, `VerifyOnly`, or uninstall result. Linux lifecycle evidence remains limited to Ubuntu 24.04 under WSL 2; no WSL first-task, native Linux/macOS, or broader platform support is claimed.
- Static and mocked checks do not establish live native ASK UI or user approval/rejection. Hosted contributor CI, manual promotion, public-tag validation, and public-endpoint lifecycle qualification remain separate gates.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.12.6 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.12.6/docs/INSTALLATION.md). Public installation remains global and OpenCode-only.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.12.6/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and source-validation guidance.

## v0.12.5

### Highlights

- Add standalone workflows with evidence handling; clarify supported scope and evidence, keep Kael coordinator-only, and distinguish tool results from native permission and user-decision observability.
- Carry applicable validation evidence across PR, CI, and release handoffs; request only the smallest check for a named acceptance gap without repeating checks solely because the stage changed. Required reviews and release gates remain in force.
- Separate contributor CI on `develop` from manually merged `develop` → `master` promotions; add an opt-in, provenance-checked immutable GitHub Release path with no migration-time version bump.

### Capability limits

- The Windows first-task result remains user-reported after an unpublished install; it does not verify public release bytes or provenance. Linux lifecycle evidence is separate and limited to Ubuntu 24.04 in WSL 2; no WSL first-task, native Linux/macOS, or broader platform support is claimed.
- Static and mocked checks do not establish live native ASK UI or user approval/rejection. Contributor CI, manual promotion, public-tag validation, and public-endpoint installation/VerifyOnly/uninstall qualification remain separate gates.

## Installation

When published, use **Fast Install** or **Fast Uninstall** from the [v0.12.5 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.12.5/docs/INSTALLATION.md). Public installation remains global and OpenCode-only.

## Verify installation

After publication, see [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.12.5/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and source-validation guidance.

## v0.12.4

### Highlights

- Add standalone workflows with evidence handling (#175, #180); clarify supported scope and evidence (#178), narrow Kael's coordinator-only active rules (#177), and distinguish tool results from native permission/decision observability (#176).

### Capability limits

- The Windows first-task result is user-reported after an unpublished install; it does not verify public release bytes or provenance. Linux lifecycle evidence is separate and limited to Ubuntu 24.04 in WSL 2; no WSL first-task, native Linux/macOS, or broader platform support is claimed.
- Static checks do not establish a live native ASK UI or user approval/rejection.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.12.4 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.12.4/docs/INSTALLATION.md). Public installation remains global and OpenCode-only.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.12.4/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and source-validation guidance.

## v0.12.3

### Highlights

- Clarify Kael's coordinator-only role: route eligible scoped implementation through one Kovan writer and avoid redundant coordinator research, implementation, or testing.
- Add focused routing comparisons for closed arithmetic, targeted Veyra reads, and scoped Kovan edits, with terminal-result and permission-evidence checks.

### Capability limits

- Existing OpenCode 2.3.2 arithmetic/Veyra/Kovan traces were accepted by offline replay; live Nox smoke was not rerun. No token or billing savings are claimed.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.12.3 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.12.3/docs/INSTALLATION.md). Public installation remains global and OpenCode-only.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.12.3/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and source-validation guidance.

## v0.12.2

### Highlights

- Add attributed, focused guidance and status-first localized operational reporting without changing the user/worker result schema.
- Separate the repository-root probe from scoped reads in preflight without widening permissions.
- Keep the original Nox shell run when it moves to the background; Kael reports an unresolved result without assuming the command is still running.
- Add the opt-in Prompt Book, which blocks when a required file is missing.

### Capability limits

- Prompt Book runtime evidence covers three read-only scenarios on OpenCode V2.3.2, including the missing-required-file block; it does not qualify write chains, native permission prompts, or user approval.
- Public installation remains per-user/global and OpenCode-only; no public-endpoint installation result is claimed here.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.12.2 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.12.2/docs/INSTALLATION.md). Public installation remains global and OpenCode-only.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.12.2/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and source-validation guidance.

## v0.12.1

### Highlights

- Make Linux release updates safely repeatable after interruption by recovering only an exact recorded tag and commit.
- Contain Windows CLI uninstall to verified Olympus paths and refuse reparse-point redirects before local changes.
- Clarify command-specific permissions and worktree boundaries; journal coordinated settings and managed-agent updates for matching recovery after interruption.
- Harden Spec Kit feature paths against checkout escapes and links, and create implementation plans without overwriting existing files.
- Bound doctor subprocess checks with timeouts and clearer diagnostics; correct renderer-check documentation without implying runtime qualification.

### Capability limits

- Public installation remains per-user/global and OpenCode-only. Focused regressions, disposable Windows installer fixtures, and loaded-rule checks are local evidence, not full release qualification.
- Hosted CI, real user installation, and public-endpoint install/VerifyOnly/uninstall results remain separate; no new runtime or platform support is claimed.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.12.1 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.12.1/docs/INSTALLATION.md). Public installation remains global and OpenCode-only.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.12.1/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and source-validation guidance.

## v0.12.0

### Highlights

- Add a PowerShell-free POSIX `sh`/Python entrypoint for per-user Linux install, update, and uninstall, with stable latest-release selection and exact-tag installs; preserve the existing Windows PowerShell 7 installer and CLI behavior.

### Capability limits

- Linux checks (17 tests) and Windows installer fixtures passed; a two-version lifecycle was simulated. Real OpenCode runtime discovery was observed only on Ubuntu 24.04 under WSL 2 with OpenCode V2.3.2.
- This does not qualify native Linux or macOS, other OpenCode versions, provider inference, or a public-endpoint install/VerifyOnly/uninstall smoke.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.12.0 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.12.0/docs/INSTALLATION.md). Public installation remains global and OpenCode-only.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.12.0/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and source-validation guidance.

## v0.11.1

### Highlights

- Shorten `olympus --help` to a 24-line overview. All 54 CLI command/subcommand routes retain their own help with examples.
- Make `olympus update` a no-op when the recorded CLI and global OpenCode versions both match the latest stable release: report that Olympus is up to date without downloading or running the installer. Native warnings, confirmations, and exit codes are preserved; use `--verbose` for technical details.
- Clarify CI/test labels and their documentation without changing which checks run.

### Capability limits

- The update no-op compares recorded versions only; it is not an integrity check.
- Windows with PowerShell 7 is the qualified installer platform; Python 3.11+ is required by the CLI. OpenCode V2 is the supported runtime.
- Local static and mock fixtures do not establish a public-endpoint install, provider access or inference, or native permission UI/approval.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.11.1 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.11.1/docs/INSTALLATION.md). Public installation is global/OpenCode-only; project-scoped OpenCode configuration remains separate CLI behavior.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.11.1/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and static validation guidance. Matching recorded versions are not an integrity check, and local fixtures do not substitute for a separate public-endpoint install/VerifyOnly/uninstall smoke.

## v0.11.0

### Highlights

- Let Kael yield its model turn while native children run, without completing the task or releasing ownership; prohibit active reasoning/tool loops used only to wait and retain terminal-result reconciliation.
- Add `/olympus.ultra <prompt>` for useful, safe native batched dispatch within the configured child ceiling, and `/olympus.performance <prompt>` for baseline evidence, a bounded optimization proposal, approval before implementation, and before/after correctness validation. Neither has a bare alias. Remove user-facing FAST, `fast-mode`, `long-mode`, and `surgical-mode`; keep the internal FAST qualification profile and trivial fast path.
- Make human CLI output concise by default: assignment tables, single-line setter confirmations, visible planned paths, verification states, and actionable native-operation summaries. `--verbose` exposes technical details; existing `--json` payloads and exit codes remain unchanged.
- Upgrade canonical Sol defaults to `openai/gpt-6.2-sol`, preserving existing reasoning efforts, Luna assignments, and explicit user overrides. Refresh the offline Models.dev snapshot without relaxing runtime model-ID validation.

### Capability limits

- Blank-argument usage is a prompt-level guard, not deterministic native argument validation. Ultra is not a hard runtime or concurrent-root quota and does not guarantee simultaneous CPU inference or a latency improvement.
- Global command ownership adds two resources. Exact, hash-verified v0.10.0 global 13/14-path inventories can be upgraded by the installer; global config apply does not create the commands. Unowned command collisions fail closed.
- Human-readable output has changed; scripts should use existing `--json` output where available instead of parsing presentation text.
- Windows with PowerShell 7 is the qualified installer platform; Python 3.11+ is required by the CLI. OpenCode V2 is the supported runtime.
- Local static and mock fixtures do not establish a public-endpoint install, provider access or inference, or native permission UI/approval.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.11.0 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.11.0/docs/INSTALLATION.md). Public installation is global/OpenCode-only; project-scoped OpenCode configuration remains separate CLI behavior.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.11.0/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and static validation guidance. Local fixtures do not substitute for a separate public-endpoint install/VerifyOnly/uninstall smoke.

## v0.10.0

### Highlights

- Add `olympus config set-max-parallel N` for the global Kael direct-child prompt policy per root session: integer 1–8, default 4, excluding the root. This is not a hard runtime or concurrent-root quota; it does not cancel work or change existing context retroactively. Preserve optional schema-1 `orchestration.max_children` alongside model/effort settings; the setter updates the global preference only, and explicit project config apply consumes it.
- Add opt-in current-shell native `olympus completion powershell|bash` with a shared argparse-derived pure backend and safe typed-data transport: PowerShell 7 on Windows and Bash on Linux, with no profile writes, provider/filesystem lookups, or model-catalog evaluation. Bash completion is not a Linux installer/update port.

### Capability limits

- The optional schema-1 `orchestration.max_children` field is rejected by older CLIs; the prompt policy is not a hard runtime or concurrent-root quota.
- Windows with PowerShell 7 is the qualified installer platform; Python 3.11+ is required by the CLI. OpenCode V2 is the supported runtime.
- Local static and mock fixtures do not establish a public-endpoint install, provider access or inference, or native permission UI/approval.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.10.0 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.10.0/docs/INSTALLATION.md). Public installation is global/OpenCode-only; project-scoped OpenCode configuration remains separate CLI behavior.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.10.0/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and static validation guidance. Local fixtures do not substitute for a separate public-endpoint install/VerifyOnly/uninstall smoke.

## v0.9.0

### Highlights

- Make OpenCode the only currently supported Olympus runtime. Public install, update, and uninstall remain global/OpenCode-only and independent of the current directory; project-scoped OpenCode configuration, overrides, apply/recovery, status, and read-only doctor remain separate CLI behavior.
- Retire the `-Harness codex` and `-Harness all` selectors, project/Codex installer wrappers, and Codex adapter. No current Codex capability or parity is claimed. Keep `upgrade` as an alias of `update`.
- Coordinate global model/effort setters with the shared `.olympus-cli-edit.lock`, refuse pending recovery controls, and fail closed when the OpenCode root cannot be resolved safely.
- Reject unsupported or incomplete legacy installation formats without automatic migration, conversion, adoption, or deletion. Complete current-format installations remain valid regardless of which release created them; remove an older unsupported installation with its matching release.

### Capability limits

- Windows with PowerShell 7 is the qualified installer platform; Python 3.11+ is required by the CLI. OpenCode V2 is the only currently supported runtime.
- Local fixtures and static checks do not establish a public-endpoint install smoke, behavior in every real OpenCode session/version, provider access or inference, or native permission UI/approval. The separate public-endpoint install/VerifyOnly/uninstall smoke remains a release acceptance check.
- The shared root lock coordinates same-root cooperating Olympus writers; it does not make writes atomic against arbitrary editors or guarantee crash-atomic changes across resources. GitHub immutability and tag identity are not independent cryptographic verification.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.9.0 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.9.0/docs/INSTALLATION.md). Public installation is global/OpenCode-only; project-scoped OpenCode configuration remains separate CLI behavior.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.9.0/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and static validation guidance. Local fixtures do not substitute for the separate public-endpoint install/VerifyOnly/uninstall smoke.

## v0.8.0

### Highlights

- Restrict public install/update/uninstall to global OpenCode, independent of CWD. This removes public project/Codex installation and their selectors; ten wrappers reject before effects and two global/OpenCode aliases remain.
- Provide one versionless installer asset for an immutable stable release. The bootstrap validates release metadata and executes the installer/archive from the same selected tag; attach the asset while the release is a draft.
- Select Kael through a reversible `default_agent_receipt`, preserving existing config bytes, comments, encoding, actual prior values, later preferences and deleted configs. Reconcile `pending_set`, `committed` and `pending_uninstall` under the existing writer lock; `VerifyOnly` remains read-only.
- Preserve the receipted config across `config apply --dry-run`, `--execute` and transaction recovery. Reject an intervening field change before set/restore, and retain coherent CRLF source bytes to match native installation.
- Retain internal project/configuration engines and frozen Codex adapters.

### Capability limits

- Windows with PowerShell 7 remains the qualified installer platform; Python 3.11+ is required by the CLI. OpenCode V2 remains in active development; Codex remains frozen compatibility.
- Codex retains `DENY = GAP` and `CONTEXTUAL_OLYMPUS_MAINTENANCE = GAP`; `QUESTION_CENTRALIZATION = PARTIAL`, `RESULT_RECONCILIATION = PARTIAL`, and `ACTIVITY_VISIBILITY = PARTIAL`. No full parity is claimed.
- Scoped OpenCode v2.3.0 evidence covers isolated global config discovery and registration of eleven Olympus agents with Kael as primary; it does not establish broad version compatibility, provider inference, interactive default-agent selection, native permission UI or TUI rendering.
- Field preconditions are not an atomic compare-and-swap against arbitrary editors writing after the last check. GitHub immutability and tag identity are not independent cryptographic verification.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.8.0 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.8.0/docs/INSTALLATION.md). Installation is global/OpenCode-only. The generic installer asset must be attached before immutable publication; the historical v0.7.0 release has no such asset.

## Verify installation

See [release selection, identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.8.0/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and static validation guidance. Fixture and local runtime evidence do not replace a public-endpoint smoke.

## v0.7.0

### Highlights

- Add explicit `olympus config apply --dry-run` previews before `--execute`, OpenCode-only global apply/recovery, and read-only `olympus doctor` diagnostics with actionable guidance. Recovery is only for the matching pending operation.
- Reconcile OpenCode background child lifecycle reports without treating a partial result as terminal; keep the runtime evidence and limits separate from static checks.
- Keep MCP servers optional when the host does not provide them; clarify CLI effects and qualification scopes.
- Keep the two public Fast entrypoints pinned to the published `v0.6.1` bootstrap. It selects a published stable release by metadata and loads the installer/archive from the selected immutable tag; this bootstrap pin is distinct from the product version declared by the selected source.

### Capability limits

- Windows with PowerShell 7 remains the only qualified installer platform. OpenCode V2 remains in active development; Codex remains frozen compatibility.
- Codex retains `DENY = GAP` and `CONTEXTUAL_OLYMPUS_MAINTENANCE = GAP`; `QUESTION_CENTRALIZATION = PARTIAL`, `RESULT_RECONCILIATION = PARTIAL`, and `ACTIVITY_VISIBILITY = PARTIAL`. No full parity is claimed.
- The scoped OpenCode 2.3 lifecycle evidence is recorded in the [harness guide](docs/HARNESSES.md#opencode-23-subagent-compatibility); it does not establish broad version compatibility, cancellation/crash handling, HUD visibility, Windows shell-handoff survival, or native permission UI/approval.
- Static release checks do not establish a public-tag install, real provider inference, or independent cryptographic verification. GitHub's immutability assertion and tag identity are not a signature.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.7.0 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.7.0/docs/INSTALLATION.md). The public entrypoints remain pinned to the published bootstrap and resolve the selected product tag through release metadata.

## Verify installation

See [release selection, identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.7.0/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and static validation guidance. `olympus doctor` is read-only and does not prove native runtime discovery.

## v0.6.1

### Highlights

- Allow a project installation that already passed static source validation, ownership checks, and post-write managed-file hashes to complete even when OpenCode's runtime inspection cannot be verified.
- Report `OLYMPUS_RUNTIME_VALIDATION_WARNING` rather than aborting when `opencode debug config` fails, `debug agents` fails, or its output is invalid/mismatched. Suggest `olympus doctor` for static checks.
- Keep `VerifyOnly` read-only, preserve existing user files and manifest drift protection, and continue failing on invalid source metadata or installation conflicts.
- This maintenance patch does **not** relax the existing global `external_directory` ASK/DENY guard and does not implement Auto/YOLO autoapproval.

### Validation

- [PR #133](https://github.com/Edulynch/OpenCode-OlympusAgents/pull/133) passed CI / FAST, Security and Native V2 before merge; its targeted Windows P1–P8 post-install runtime tests and isolated Windows smoke passed.
- The test uses isolated internal destinations and a mocked OpenCode runtime. It does not qualify a fully public first-install entrypoint with a real OpenCode session; a public-tag smoke is a separate acceptance step after publication.
- No FULL/RUNTIME general suite, real provider inference or access checks were performed.

### Capability limits

- Windows with PowerShell 7 remains the qualified installer platform; Python 3.11+ is an internal CLI dependency.
- Runtime discovery is **unverified** when Olympus emits the new warning. Successful static installation does not establish effective discovery of all eleven agents.
- Existing global OpenCode configurations without an explicit safe `external_directory` fallback still fail closed with `GLOBAL_EXTERNAL_GUARD_UNSAFE`. Do not create a parallel `opencode.jsonc` or overwrite user-owned `opencode.json` to work around it.
- OpenCode V2 is primary and Codex remains frozen compatibility. Exact-tag release identity and GitHub immutability are not independent cryptographic signature verification.

## Installation

Use **Fast Install** or **Fast Uninstall** from the [v0.6.1 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.6.1/docs/INSTALLATION.md), including supported modes and safety constraints.

## Verify installation

See [release selection, identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.6.1/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` and static validation guidance. `olympus doctor` checks static configuration; it does not prove native runtime discovery.

## v0.6.0

### Highlights

- Install the Windows Olympus CLI as `olympus` on the current user's PATH, usable in a new shell and from any directory without a source checkout or `python -m olympus` in the public workflow.
- Manage the product with `olympus version`, `update`/`upgrade`, `install`, `uninstall` and `help`.
- List and change effective agent models and efforts with `olympus agents list` and `olympus <agent> set-model`/`set-effort`, preserving project and global overrides.
- Validate known model capabilities using a bundled Models.dev snapshot; accept well-formed unlisted custom/new model identifiers with a compatibility warning and without access checks.
- Show configuration precedence and absolute source paths with `olympus config list`; use static `olympus doctor` after manual edits.
- Update installed projects safely: identify modified managed agents by name and ask once before overwriting them; No is the default.

### Validation

- [PR #130](https://github.com/Edulynch/OpenCode-OlympusAgents/pull/130) merged with required CI workflows successful, including FAST / Windows, security/docs and native V2 permission API.
- Focused CLI tests and an isolated Windows fresh-shell smoke covered installation, model/effort overrides, controlled stable-update and uninstall preservation. No real user installation, provider inference or local FULL/RUNTIME was exercised.

### Capability limits

- Windows with PowerShell 7 is the qualified installer platform; Python 3.11+ remains an internal dependency for the global CLI.
- OpenCode V2 is primary; Codex remains frozen compatibility, not full parity. Global configuration apply/recovery outside the scoped CLI assignments remains deferred.
- The bundled Models.dev snapshot may lag new/private models. Compatibility for unlisted models remains unverified; provider entitlement belongs to the user.
- GitHub immutable-release metadata and exact-tag source identity checks are not independent cryptographic signature verification.

## Installation

Use **Fast Install** or **Fast Uninstall** on Windows with PowerShell 7. Exact commands and safety guidance: [v0.6.0 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.6.0/docs/INSTALLATION.md).

## Verify installation

See [release selection, identity and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.6.0/docs/INSTALLATION.md#release-selection-identity-and-executable-source) for read-only `VerifyOnly` guidance. Controlled fixtures do not establish success for every real installation.

## v0.5.0

### Highlights

- Deliver the bounded Python CLI A/B and managed project C1–C6 workflow, including current/proposed assignment disclosure before `config apply --execute`; provide C7 read-only global status, doctor and preview.
- Make first-time onboarding icon-first and example-first, keep the two published no-clone Fast Install/Uninstall entrypoints, and link detailed modes and roles in [the workflow guide](docs/WORKFLOWS.md).
- Keep installation ownership, hash/drift protection, `VerifyOnly`, exact source identity and immutable-release selection. The existing public bootstrap remains pinned to its published source; the installer and twelve compatibility wrappers declare the release version.

### Validation

- Focused CLI/project evidence and the platform/operation support matrix are recorded in [the release record](docs/RELEASE-v0.5.0.md). On candidate commit `7b8a08b`, GitHub FAST, security and native permission checks were green; the separate Windows native OpenCode v2.2.7 project install/discovery smoke also passed in an isolated `--standalone` environment. The final documentation-reconciled SHA needs its own release gate; local-source tests are not public-tag or paid-provider evidence.

### Capability limits

- Windows with PowerShell 7 is the qualified native installer platform. Linux Python CLI checks do not qualify native Linux/macOS installation or runtime parity.
- Global configuration execute/recovery remains unsupported and tracked in [#122](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/122); the CLI remains bound to an Olympus source checkout rather than a universally installed `olympus` executable.
- An earlier OpenCode v2.2.7 smoke encountered the user's pre-existing shared-service port 28894. The corrected **isolated standalone** clean-runtime and native project installer checks passed at `7b8a08b`, after separately verifying the required model IDs in the real host profile. Credentials were not copied; managed-service parity, provider inference, and full runtime/provider acceptance remain unqualified.
- OpenCode V2 is in ACTIVE DEVELOPMENT. Codex remains in FROZEN COMPATIBILITY, without implied feature parity.

## Installation

See the [installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.5.0/docs/INSTALLATION.md) for Fast Install, Fast Uninstall, direct selectors, and safety limits.

## Verify installation

See [release selection, identity, and executable source](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.5.0/docs/INSTALLATION.md#release-selection-identity-and-executable-source) and the read-only `VerifyOnly` instructions. A local candidate check does not establish published-source availability, integrity, shared-service parity or successful provider inference.

## v0.4.12

### Highlights

- Fix optional `-ProjectPath` and `-Harness` validation in the public install and uninstall entrypoints when invoked through `Invoke-Expression` (`IEX`); interactive prompts and direct argument validation remain covered.
- Prepare exact-tag Fast Install and Fast Uninstall bootstrap URLs. The URL pins the bootstrap source only: each bootstrap consults `releases/latest` metadata to select an eligible published release and tag, so it does not pin the installed version.
- Preserve release-metadata rejection, tag and installer identity checks, project/global scope selection, Git worktree-root checks, ownership manifests, managed-file hash/drift protection, safe uninstall of unchanged manifest-owned resources, and read-only `VerifyOnly` behavior.
- Preserve the additive **Dual Harness Installer** for `-Harness opencode`, `-Harness codex`, and `-Harness all`, `installed_harnesses`, legacy OpenCode installations, PowerShell 5.1 / PowerShell 7 launch compatibility, user-owned file protection, and shared Olympus Harness Core. `VerifyOnly` remains read-only; this release does not claim full parity.

### Validation

- Local candidate checks exercise release identity, the twelve wrapper sources, public entrypoint argument flows, release-note and README contracts, tag-transition stability, and installer ownership/security regressions using isolated fixtures.
- Local candidate qualification is not acceptance of a published v0.4.12 source: it does not establish that public source exists, remote bytes or GitHub metadata, a published integrity signature, or native runtime behavior.

### Capability limits

- The installer is Windows-qualified only and requires PowerShell 7; project-scope operations require Git and a trusted Git worktree root. Static installation does not establish runtime discovery on every runtime or version.
- OpenCode V2 remains in **ACTIVE DEVELOPMENT**; Codex remains in **FROZEN COMPATIBILITY**. Codex retains `DENY = GAP`, `AEGIS = GAP`, and `ACTIVITY_VISIBILITY = PARTIAL/BASIC`; this release does not claim full parity.
- OpenCode Issue #1 (child-result correlation) and Issue #8 (authorization continuity after compaction) remain **OPEN/deferred**; no upstream or compaction fix is claimed. GitHub's `immutable` metadata is not independent cryptographic signature verification.

## Installation

See the [v0.4.12 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.4.12/docs/INSTALLATION.md) for the Fast Install and Fast Uninstall entrypoints, scope and harness selection, requirements, and safety details.

## Verify installation

Read-only `VerifyOnly` instructions and release-source verification limits are documented in the [installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.4.12/docs/INSTALLATION.md#release-selection-identity-and-executable-source). Local candidate fixtures do not establish remote source availability or native runtime behavior.

## v0.4.11

### Highlights

- Correct GitHub `published_at` handling in both Fast bootstraps and the latest-release launcher: preserve UTC-aware `DateTime`/`DateTimeOffset` values and accept valid ISO 8601 timestamps ending in `Z` or an explicit numeric `±HH:MM` offset, comparing the represented instant consistently.
- Continue rejecting missing, incomplete, malformed, or timezone-naive timestamps, invalid or ambiguous local times, and timestamps more than five minutes in the future. Mutable, draft, prerelease, and otherwise invalid release metadata still fails closed.
- Keep `releases/latest` as metadata selection only. The selected tag supplies the launcher, installer, and source archive; GitHub's `immutable` flag is not independent signature or cryptographic source verification.
- Preserve managed-file ownership, hash/drift checks, user-file protections, and read-only `VerifyOnly`; no new harness or runtime capability is claimed.
- Preserve the existing additive **Dual Harness Installer** for `-Harness opencode`, `-Harness codex`, and `-Harness all`; retain `installed_harnesses` ownership, legacy OpenCode installations, user-owned file protections, the PowerShell 5.1 / PowerShell 7 launch path, and shared Olympus Harness Core. `VerifyOnly` remains read-only. This release does not claim full parity.

### Validation

- Local regression fixtures exercise typed UTC values, `Z` and numeric-offset timestamps across both Fast bootstraps and the latest-release launcher, and check that invalid metadata is rejected before download or execution.
- Local fixtures do not establish current remote GitHub metadata, remote source bytes, tag immutability, or native runtime behavior.

### Capability limits

- OpenCode Issue #1 (child-result correlation) remains **OPEN/deferred**; Olympus reconciliation guidance does not fix the upstream behavior.
- OpenCode Issue #8 (authorization continuity after compaction) remains **OPEN/deferred**. The earlier scoped same-session PASS did not test compaction; no fix is claimed.
- The Codex adapter remains `SUPPORTED_WITH_DECLARED_GAPS`: `DENY = GAP`, `AEGIS = GAP`, `QUESTION_CENTRALIZATION = PARTIAL`, `RESULT_RECONCILIATION = PARTIAL`, and `ACTIVITY_VISIBILITY = PARTIAL/BASIC`; native ASK is `ADAPTABLE`. This release does not claim full parity.

## Installation

See the [v0.4.11 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.4.11/docs/INSTALLATION.md) for the pinned Fast Install and Fast Uninstall entrypoints, requirements, scope/harness selection, and safety details.

## Verify installation

Read-only verification examples and release-verification limits are documented in the [installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.4.11/docs/INSTALLATION.md#release-selection-identity-and-executable-source). Local fixtures do not establish published remote metadata, source bytes, tag immutability, or runtime behavior.

## v0.4.10

### Highlights

- Prepare the Fast Install and Fast Uninstall entrypoints and the twelve legacy install/uninstall wrappers with a consistent `v0.4.10` candidate identity.
- Keep `releases/latest` as metadata discovery only. Reject missing, malformed, unpublished, mutable, or identity-mismatched releases before the selected release installer runs; executable acquisition remains pinned to a release tag, with no mutable-branch fallback.
- Preserve the existing additive **Dual Harness Installer**: `-Harness opencode`, `-Harness codex`, and `-Harness all`; `installed_harnesses`; legacy OpenCode installations; user-owned file protection; the PowerShell 5.1 / PowerShell 7 launch path; and shared Olympus Harness Core. `VerifyOnly` remains read-only. This release does not claim full parity.
- Keep OpenCode V2 in **ACTIVE DEVELOPMENT** and Codex in **FROZEN COMPATIBILITY**. No new Codex capabilities are added.

### Validation

- Focused local fixtures cover release identity, entrypoint routing, metadata rejection, and preservation of installation ownership and drift protections.
- These fixtures do not establish remote GitHub release metadata, remote source bytes, release immutability, or native runtime behavior.

### Capability limits

- OpenCode Issue #1 (child-result correlation) remains **OPEN/deferred**; Olympus reconciliation guidance does not fix the upstream behavior.
- OpenCode Issue #8 (authorization continuity after compaction) remains **OPEN/deferred**. The earlier scoped same-session PASS did not test compaction; no fix is claimed.
- The Codex adapter remains `SUPPORTED_WITH_DECLARED_GAPS`: `DENY = GAP`, `AEGIS = GAP`, `QUESTION_CENTRALIZATION = PARTIAL`, `RESULT_RECONCILIATION = PARTIAL`, and `ACTIVITY_VISIBILITY = PARTIAL/BASIC`; native ASK is `ADAPTABLE`. No new Codex version or full parity is claimed.

## Installation

See the [v0.4.10 installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.4.10/docs/INSTALLATION.md) for the pinned Fast Install and Fast Uninstall entrypoints, requirements, scope/harness selection, and safety details.

## Verify installation

Read-only verification examples and release-verification limits are documented in the [installation guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.4.10/docs/INSTALLATION.md#release-selection-and-safety). Local fixture qualification is not evidence of published, immutable remote source.

## v0.4.9

### Highlights

- Promote the unified interactive and direct PowerShell installer and uninstaller as the primary interface, while retaining all twelve project/global and harness-specific compatibility entrypoints and the existing safety checks (PR #63).
- Preserve the existing additive **Dual Harness Installer**: `-Harness opencode`, `-Harness codex`, and `-Harness all`; `installed_harnesses`; legacy OpenCode installations; user-owned file protection; the PowerShell 5.1 / PowerShell 7 launch path; and shared Olympus Harness Core. `VerifyOnly` remains read-only. This release does not claim full parity.

### Validation

- Deterministic local fixtures cover installer UX, release contracts, and source identity; they do not establish native OpenCode or Codex behavior.
- Installation and `VerifyOnly` against the immutable remote source are separate release acceptance checks; local-source fixtures do not replace them.

### Capability limits

- OpenCode Issue #1 (child-result correlation) remains **OPEN/deferred**; Olympus reconciliation guidance does not fix the upstream behavior.
- OpenCode Issue #8 (authorization continuity after compaction) remains **OPEN/deferred**. The earlier scoped same-session PASS did not test compaction; no fix is claimed.
- Global OpenCode agent discovery is **SUPPORTED only for isolated Windows with OpenCode V2.0.26**, based on the recorded v0.4.6 global install, active loader, 12 Olympus agents plus two controls, and configuration-level Kael selection. No model-backed prompt or support for other versions or operating systems is established.
- The Codex adapter classification is `SUPPORTED_WITH_DECLARED_GAPS`, based on user-provided runtime evidence accepted as supplied. Separate historical root-only metrics do not establish Kovan→Nox runtime evidence or comparative results. Codex retains `DENY = GAP`, `AEGIS = GAP`, `QUESTION_CENTRALIZATION = PARTIAL`, `RESULT_RECONCILIATION = PARTIAL`, and `ACTIVITY_VISIBILITY = PARTIAL/BASIC`; native ASK is `ADAPTABLE`.
- Codex `DENY = GAP` and `AEGIS = GAP`; `ACTIVITY_VISIBILITY = PARTIAL/BASIC`; native ASK is adaptable. This release does not claim full parity.

## Installation

From a trusted checkout, use the unified entrypoints. For example, install both harnesses in the current project:

```powershell
pwsh -NoProfile -File ./install-olympus.ps1 -Project -Here -Harness all
```

The matching unified uninstaller is also available from the checkout:

```powershell
pwsh -NoProfile -File ./uninstall-olympus.ps1 -Project -Here -Harness all
```

## Verify installation

Read-only verification against a local checkout and the selected harness subset:

```powershell
pwsh -NoProfile -File ./install.ps1 -SourceRoot . -Version 'v0.4.9' -Target (Get-Location).Path -Scope project -Harness opencode -VerifyOnly
pwsh -NoProfile -File ./install.ps1 -SourceRoot . -Version 'v0.4.9' -Target (Get-Location).Path -Scope project -Harness codex -VerifyOnly
pwsh -NoProfile -File ./install.ps1 -SourceRoot . -Version 'v0.4.9' -Target (Get-Location).Path -Scope project -Harness all -VerifyOnly
```

## v0.4.8

### Highlights

- Refresh the README with an illustrated cover, clearer spacing, copyable commands, and a working Compatibility navigation anchor ([#43](https://github.com/Edulynch/OpenCode-OlympusAgents/commit/adc4b35), [#44](https://github.com/Edulynch/OpenCode-OlympusAgents/commit/6adcf81), [#45](https://github.com/Edulynch/OpenCode-OlympusAgents/commit/1527fba)).
- Add a Windows FAST GitHub Actions workflow with pinned actions and meaning-based README contract checks ([#52](https://github.com/Edulynch/OpenCode-OlympusAgents/commit/3056179)).
- Add contributor guidance, responsible security-reporting instructions, and weekly GitHub Actions dependency updates ([#53](https://github.com/Edulynch/OpenCode-OlympusAgents/commit/8b63b3d)).
- Keep generated OpenCode Activity plugin bytes unchanged while making its source template parseable by CodeQL ([#54](https://github.com/Edulynch/OpenCode-OlympusAgents/commit/23bbc96)).
- Require the global ownership manifest for read-only `VerifyOnly`; missing-manifest fixtures cover OpenCode and Codex and assert verification leaves files unchanged ([#55](https://github.com/Edulynch/OpenCode-OlympusAgents/commit/fcae2bf)).
- Let FAST and FULL qualification create the approved temporary Python shim root when it is absent ([#56](https://github.com/Edulynch/OpenCode-OlympusAgents/commit/88170ea)).
- Document risk-based selection of existing focused checks. Clarify that an original operation can be reissued only with evidence it did not execute, while a corrective retry requires a reconciled, consumed terminal result and a material failed acceptance gate; existing permission, ownership, scope, and retry limits still apply ([#57](https://github.com/Edulynch/OpenCode-OlympusAgents/commit/392ebcf), [#58](https://github.com/Edulynch/OpenCode-OlympusAgents/commit/835f107)).
- Clarify that the OpenCode authority prompts allow omission of `AUTHORITY_GRANT` only for an exact, confirmed-ALLOW assignment with ownership and in-scope evidence. NATIVE_ASK still requires an exact current-task grant; this does not bypass DENY or explicit constraints ([#59](https://github.com/Edulynch/OpenCode-OlympusAgents/commit/79a9c55)).
- Clarify current harness support and the provenance and limits of historical runtime evidence ([#60](https://github.com/Edulynch/OpenCode-OlympusAgents/commit/18b7669)).
- Preserve the existing additive **Dual Harness Installer**: `-Harness opencode`, `-Harness codex`, and `-Harness all`; `installed_harnesses`; legacy OpenCode installations; user-owned file protection; the PowerShell 5.1 / PowerShell 7 launch path; and shared Olympus Harness Core. `VerifyOnly` remains read-only. This release does not claim full parity.

### Validation

- Deterministic fixtures cover project-owned contracts; static qualification does not establish native OpenCode or Codex behavior.
- Installation and `VerifyOnly` against the immutable remote v0.4.8 tag are separate release acceptance gates; local-source fixtures do not replace them.

### Capability limits

- OpenCode Issue #1 (child-result correlation) remains **OPEN/deferred**; Olympus reconciliation guidance does not fix the upstream behavior.
- OpenCode Issue #8 (authorization continuity after compaction) remains **OPEN/deferred**. The earlier scoped same-session PASS did not test compaction; no fix is claimed.
- Global OpenCode agent discovery is **SUPPORTED only for isolated Windows with OpenCode V2.0.26**, based on the recorded v0.4.6 global install, active loader, 12 Olympus agents plus two controls, and configuration-level Kael selection. No model-backed prompt or support for other versions or operating systems is established.
- The Codex adapter classification is `SUPPORTED_WITH_DECLARED_GAPS`, based on user-provided runtime evidence accepted as supplied. Separate historical root-only metrics do not establish Kovan→Nox runtime evidence or comparative results. Codex retains `DENY = GAP`, `AEGIS = GAP`, `QUESTION_CENTRALIZATION = PARTIAL`, `RESULT_RECONCILIATION = PARTIAL`, and `ACTIVITY_VISIBILITY = PARTIAL/BASIC`; native ASK is `ADAPTABLE`.
- Codex `DENY = GAP` and `AEGIS = GAP`; `ACTIVITY_VISIBILITY = PARTIAL/BASIC`; native ASK is adaptable. This release does not claim full parity.

## Installation

From a trusted Git project root, use the immutable tag. OpenCode is the default; choose Codex or both explicitly:

```powershell
irm https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.8/install.ps1 | iex
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.8/install.ps1'))) -Harness codex
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.8/install.ps1'))) -Harness all
```

For project/global scope and safe uninstall, use the tagged installer's `-Scope`, `-Harness`, and `-Uninstall` parameters.

## Verify installation

Read-only verification with the same immutable tag and exact installed harness subset:

```powershell
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.8/install.ps1'))) -Harness opencode -Version 'v0.4.8' -Target (Get-Location).Path -VerifyOnly
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.8/install.ps1'))) -Harness codex -Version 'v0.4.8' -Target (Get-Location).Path -VerifyOnly
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.8/install.ps1'))) -Harness all -Version 'v0.4.8' -Target (Get-Location).Path -VerifyOnly
```

## v0.4.7

### Highlights

- Deliver **TFR risk-based focused testing** as a canonical Olympus policy for both OpenCode and Codex: risk-based checks, conditional Nox/Vera, mandatory gates preserved, and original-result reconciliation. No additional review agent or testing tier.
- Qualify isolated Windows/OpenCode V2.0.26 global agent discovery using the real v0.4.6 installer: 12 Olympus agents and two controls, native loader active, and configuration-level Kael selection. No other runtime/version parity is implied.
- Fix OpenCode V2 startup documentation: select Kael in the native agent picker, or opt in to `default_agent`; do not use the unsupported top-level `--agent kael` flag.
- Document Codex 0.162.1 root `CODEX.md` instructions and the observed native `/subagents` UI, a scoped Veyra delegation, and original-result return; preserve the distinction from `/agents` task lists.
- Source all twelve public install/uninstall entrypoint scripts and their second-stage launcher from the **immutable v0.4.7 tag**, never from `master`. The launcher queries `releases/latest` for **metadata only**; any newer selected installer's executable code and archive are fetched from its own immutable release tag.
- Preserve the **Dual Harness Installer** as **additive** for `-Harness opencode`, `-Harness codex`, and `-Harness all`, including `installed_harnesses` manifests, `legacy OpenCode installations`, `user-owned` file protection, `VerifyOnly`, Windows PowerShell 5.1 / PowerShell 7 launchers and **Olympus Harness Core**.
- Clarify Issue #8's historical same-session continuation PASS (OpenCode v2.0.21) versus its later reopened compaction/authorization failure (v2.0.26), without altering historical evidence.

### Validation

- Existing TFR and completion-gate changes received focused deterministic qualification during development; these static checks do not prove every live runtime outcome.
- Historical Windows OpenCode global-loader evidence and Codex native delegation evidence predate this candidate; no new live prompt or permission-enforcement PASS is asserted.
- Install and VerifyOnly on the immutable remote tag are release acceptance gates, separate from local-source fixtures.

### Capability limits

- Issue #1 (upstream OpenCode child-result correlation) remains **OPEN/deferred**. Olympus reconciliation mitigates indeterminate outcomes but does not fix upstream.
- Issue #8 (authorization continuity after compaction) remains **OPEN/deferred** despite the earlier scoped same-session PASS; no new fix is claimed.
- Codex `DENY = GAP`, `AEGIS = GAP`, `ACTIVITY_VISIBILITY = PARTIAL/BASIC`; this release **does not claim full parity**.
- A pinned `v0.4.7` public wrapper may choose a newer published installer using latest-release metadata. To fix the **installed** version instead, invoke that exact tag's root `install.ps1` directly.

## Installation

From a trusted Git project root, use the immutable tag. OpenCode is the default; choose Codex or both explicitly:

```powershell
irm https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.7/install.ps1 | iex
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.7/install.ps1'))) -Harness codex
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.7/install.ps1'))) -Harness all
```

For project/global scope and safe uninstall, use the tagged installer's `-Scope`, `-Harness`, and `-Uninstall` parameters.

## Verify installation

Read-only verification with the same immutable tag and exact installed harness subset:

```powershell
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.7/install.ps1'))) -Harness opencode -Version 'v0.4.7' -Target (Get-Location).Path -VerifyOnly
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.7/install.ps1'))) -Harness codex -Version 'v0.4.7' -Target (Get-Location).Path -VerifyOnly
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.7/install.ps1'))) -Harness all -Version 'v0.4.7' -Target (Get-Location).Path -VerifyOnly
```

## v0.4.6

### Highlights

- Make the README installation-first: short sections, direct project/global install and uninstall commands, compact agent and compatibility tables, and minimal prose.
- Move the OpenCode worktree opt-in, manual setup, safety guarantees, and troubleshooting details to `docs/WORKTREES.md`.
- Correct the version history: the v0.4.5 notes incorrectly said agent permissions were unchanged. The worktree qualification hotfix added a **specific native edit DENY** for Kovan on `.opencode/scripts/worktree-setup.ps1`; this version preserves that protection.
- Keep the **Dual Harness Installer** additive for `-Harness opencode`, `-Harness codex`, and `-Harness all`. Its `installed_harnesses` inventory, legacy OpenCode installations, user-owned file protections, `VerifyOnly`, Windows PowerShell 5.1 / PowerShell 7 launchers, and Olympus Harness Core behavior remain unchanged. This patch updates documentation and the release identity only.

### Validation

- The v0.4.5 remote tagged archive passed a project `-Harness all` install and read-only `VerifyOnly` checks for OpenCode, Codex, and all; the user's fixture file hash was preserved.
- The v0.4.5 master FULL qualification passed 35/35 offline suites, including the OpenCode V2 `location[directory]` diagnostic contract and the Kovan worktree-helper DENY checks. No model request or OpenCode global runtime discovery is inferred from those qualifications.
- Worktree native smoke evidence preceded the later permission/qualification fixes; no additional model smoke is claimed by this documentation patch.

### Capability limits

- OpenCode global files install and verify, but global agent discovery remains **GAP/not runtime-proven** (Issue #7). Codex global discovery remains SUPPORTED on user-provided evidence, not a new smoke here.
- Codex `DENY = GAP`, `AEGIS = GAP`, and `ACTIVITY_VISIBILITY = PARTIAL/BASIC`; this release does not claim full parity. OpenCode has native DENY and the explicit `/maintain` entry, but the latter is not available through Codex.
- This patch corrects README usability and release-note accuracy; it does not extend runtime capabilities.

## Installation

From a trusted Git project root, use the immutable release installer. OpenCode is the direct installer's default; select Codex or both explicitly:

```powershell
irm https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.6/install.ps1 | iex
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.6/install.ps1'))) -Harness codex
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.6/install.ps1'))) -Harness all
```

For project-local OpenCode Git worktrees, see the [opt-in guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.4.6/docs/WORKTREES.md).

## Verify installation

Read-only checks for the exact installed harness subset:

```powershell
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.6/install.ps1'))) -Harness opencode -Version 'v0.4.6' -Target (Get-Location).Path -VerifyOnly
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.6/install.ps1'))) -Harness codex -Version 'v0.4.6' -Target (Get-Location).Path -VerifyOnly
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.6/install.ps1'))) -Harness all -Version 'v0.4.6' -Target (Get-Location).Path -VerifyOnly
```

## v0.4.5

### Highlights

- Fix OpenCode V2 project-local activation in newly created Git worktrees with an opt-in `Project.Commands.start` command and a local, manifest-verified setup helper (Issue #27). Two isolated worktrees processed a read-only first prompt using Kael on OpenCode v2.0.26.
- Require the exact Olympus-owned resource inventory, 17 OpenCode files or 29 for an OpenCode + Codex installation, including SHA-256 validation and strict source/destination isolation. Reject missing, extra, and drifted resources before installation.
- Preserve user-owned files: reject competing `opencode.json` / `opencode.jsonc` configuration locations, and never adopt an existing file without a matching worktree-local ownership manifest, even if its content hash is identical. Fail safely rather than overwriting or silently changing the effective configuration.
- Keep startup opt-in and idempotent: re-running a verified setup reports no changes. Respect existing startup commands; no global installation or mutable download is required.
- Retain compatibility with legacy OpenCode installations and the additive Dual Harness Installer using explicit `-Harness opencode`, `-Harness codex`, and `-Harness all`. Existing `installed_harnesses`, PowerShell 5.1 / PowerShell 7 entrypoints, Olympus Harness Core, and read-only `VerifyOnly` behavior are unchanged.

### Validation

- Windows fixture qualification: 23 checks passed for worktree provisioning, manifests, hashes, idempotence, alternate configuration conflicts, and preservation of byte-identical preexisting files (including files tracked by Git).
- Release `-MockOpenCode`, Phase4C `-QualificationSlice Offline`, and installer compatibility qualifications passed during this change; PowerShell 5.1 and PowerShell 7 installer compatibility were exercised.
- Fix the noninteractive global OpenCode diagnostic (Issue #7) to query `agent.list` using V2 `location[directory]`. An offline FULL qualification checks the URI contract and refuses to classify missing agents as a proven runtime GAP without evidence that registration completed. Global runtime discovery remains unverified.
- Native worktree activation and a read-only first prompt through Kael were observed in two isolated checkouts on an earlier candidate commit. Later updates were limited to manifest and user-file protection; those model prompts were not repeated.
- Python 3.11 renderer checks now pass for all 30 managed outputs on Windows, alongside source/generated worktree helper parity. These checks do not establish universal runtime behavior.

### Capability limits

- Worktree provisioning is opt-in and qualified for OpenCode V2 on Windows. It addresses missing Olympus project resources in linked worktrees; it does not establish the cause of every possible prompt cancellation.
- OpenCode global runtime discovery remains a documented GAP. Codex `DENY = GAP`, `AEGIS = GAP`, and `ACTIVITY_VISIBILITY = PARTIAL/BASIC`; this release does not claim full parity between harnesses.
- Issue #8 (authorization continuity across compaction/resume) and Issue #28 (explicit Kael-to-Aegis maintenance delegation) remain independent. No privileged maintenance route or agent permissions change in this patch.

## Installation

From the root of a trusted Git project, use the immutable release tag. OpenCode project installation is the default; select the other harnesses explicitly:

```powershell
irm https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.5/install.ps1 | iex
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.5/install.ps1'))) -Harness codex
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.5/install.ps1'))) -Harness all
```

The Git worktree startup hook is optional; see the README for the per-project OpenCode setup and precautions when another startup command already exists.

## Verify installation

These checks verify the exact managed installation subset without changing files:

```powershell
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.5/install.ps1'))) -Harness opencode -Version 'v0.4.5' -Target (Get-Location).Path -VerifyOnly
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.5/install.ps1'))) -Harness codex -Version 'v0.4.5' -Target (Get-Location).Path -VerifyOnly
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.5/install.ps1'))) -Harness all -Version 'v0.4.5' -Target (Get-Location).Path -VerifyOnly
```

## v0.4.4

### Highlights

- Freeze the existing Olympus architecture for this maintenance release: no new tiers or commands, and no changes to models, roles, authority policy, or concurrency limits.
- Publish version-neutral project/global install and uninstall entrypoints in the README. Install entrypoints resolve the latest published release and then invoke the installer from that exact immutable tag; installation remains explicit about harness and scope.
- Close the Command UX exploration: `/power`, `/plan`, `/performance`, and `/fast` are not Olympus commands. Natural language and existing routing remain primary; `/maintain` remains the explicit privileged entry.
- Warn during Codex install and `-VerifyOnly` when a non-empty project-root `AGENTS.override.md` or `AGENTS.md` takes precedence over generated `CODEX.md`. The warning is non-fatal and leaves user-owned instructions unchanged; an existing isolated regression is included in FULL.
- Correct stale roadmap model labels to GPT-6.1 Sol and refresh release/concurrency status; preserve Issue #7 as an observed global-discovery GAP with its root cause unproven.
- Strengthen the existing release/documentation qualification for all six version-neutral project/global install entrypoints, rejecting wrong-scope, directly pinned, root-installer, or foreign README install commands. Qualification profiles now report elapsed time and the five slowest checks; the existing R27 release assertion handles the source-mismatch diagnostic accurately.
- Make the existing PowerShell 5.1/7 compatibility check accept the line-wrapped missing-`pwsh` diagnostic while still requiring early failure before target creation.
- Document risk-proportionate validation guidance for documentation, localized changes, shared policy, installer/release, and runtime-dependent changes without changing FAST, FULL, or RUNTIME behavior.
- Retain the Dual Harness Installer with explicit `-Harness opencode`, `-Harness codex`, and `-Harness all` selections. Installation is additive; `installed_harnesses` records manifest ownership; legacy OpenCode installations remain upgradeable. The public installer launches from PowerShell 5.1 or PowerShell 7, with PowerShell 7 running bootstrap. Olympus Harness Core remains the shared source; `VerifyOnly` is read-only and user-owned files are preserved.

### Capability limits

- OpenCode global runtime discovery remains **GAP**: isolated evidence observed the expected global Olympus roster missing, but does not establish the root cause. Issue #7 remains OPEN. Codex global runtime discovery is **SUPPORTED** on user-provided PASS evidence; it was not rerun here. Static global installation does not prove runtime discovery.
- OpenCode V2 Issue #1 remains OPEN upstream (`No tool output found`). Olympus reconciles original results where possible and forbids blind retry; it does not fix upstream result correlation.
- Codex `DENY = GAP`, `AEGIS = GAP`, `RESULT_RECONCILIATION = PARTIAL`, `QUESTION_CENTRALIZATION = PARTIAL`, and `ACTIVITY_VISIBILITY = PARTIAL/BASIC`; Codex ASK is adaptable, not identical to OpenCode ASK. This release does not claim full parity.
- Codex root-instruction and specialist-visibility follow-up #23 remains OPEN. The precedence warning detects only non-empty project-root `AGENTS.override.md` / `AGENTS.md`; it does not prove which instructions or specialist activity are effective in every session. Codex has no Olympus Aegis or `/maintain` equivalent.
- Optional Codex auto-review evaluation in Issue #13 remains deferred; this release does not enable it or change permission behavior.
- Global installation is Windows-qualified. No Unix global install/runtime qualification is claimed.

## Installation

Open PowerShell in the root of the trusted Git project. These commands use the same exact v0.4.4 tag for installer source and version identity:

```powershell
irm https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.4/install.ps1 | iex
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.4/install.ps1'))) -Harness codex
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.4/install.ps1'))) -Harness all
```

The default is project-local OpenCode; use `-Scope global` explicitly for global installation. Global OpenCode installation does not imply runtime discovery support.

## Verify installation

Each command verifies only the selected managed project-local harness subset and is read-only:

```powershell
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.4/install.ps1'))) -Harness opencode -Version 'v0.4.4' -Target (Get-Location).Path -VerifyOnly
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.4/install.ps1'))) -Harness codex -Version 'v0.4.4' -Target (Get-Location).Path -VerifyOnly
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.4/install.ps1'))) -Harness all -Version 'v0.4.4' -Target (Get-Location).Path -VerifyOnly
```

## v0.4.3

### Highlights

- Add a contributor-facing qualification entry point with the `FAST`, `FULL`, and `RUNTIME` profiles. FAST and FULL remain offline and deterministic; RUNTIME is separate and contains only supported runtime boundaries. Authority Runtime uses an isolated, hermetic fixture environment ([qualification details](docs/DEVELOPMENT.md#unified-contributor-profiles-issue-11)).
- Phase 11 Integrated Routing Qualification is **SHIPPED** with no pending native cases; Case I remains guided PARTIAL and Argus/Thales same-session follow-up runtime coverage remains NOT_EXERCISED ([closure evidence](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/8534e94337797f0c734d5abcf91b10a13b013c62/tests/phase11-integrated-routing/baseline.md)).
- Phase 12 cross-harness evaluation is **CLOSED**: 3 matched pairs / 6 verified executions, with PASS limited to tested invariants; capability gaps remain and no total parity or winner is claimed ([results](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/5e9bec1a5eb51d9bfcac93931f0d165a48b4a53c/docs/history/PHASE12-CROSS-HARNESS-RESULTS.md)).
- [Issue #10 is CLOSED](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/10) after the maintenance-specific exact-field handoff fix was integrated ([commit](https://github.com/Edulynch/OpenCode-OlympusAgents/commit/a83847b84d6603aed144f5a8ce4b77de8a48fe32)); its Runtime fidelity PASS predates integration, and no post-integration smoke was repeated.
- Retain the Dual Harness Installer with explicit `-Harness opencode`, `-Harness codex`, and `-Harness all` entrypoints. Installation is additive; `installed_harnesses` records manifest ownership, and existing legacy OpenCode installations remain upgradeable. Project scope remains the default, and installation and uninstall are available for both project and global scope.
- Project uninstall uses the ownership manifest and SHA-256 hashes, refuses managed-file drift, and preserves the other harness when uninstalling only one harness. Global uninstall removes only manifest/hash-verified resources.
- Keep the Windows-qualified global static-install foundation. The installer can be launched from PowerShell 5.1 or PowerShell 7; PowerShell 7 selection is deterministic when PATH contains multiple `pwsh` executables.
- Retain Olympus Harness Core as the shared source for OpenCode and Codex outputs; `VerifyOnly` checks the selected managed harness subset read-only, and user-owned files are preserved.

### Capability limits

- OpenCode V2 Issue #1 remains OPEN upstream (`No tool output found`); Olympus reconciles original results where possible and forbids blind retry, but does not fix upstream result correlation.
- Issue #7 remains OPEN because OpenCode global runtime discovery remains a known GAP.
- Global static installation is supported for both harnesses, but global runtime discovery is **GAP** for OpenCode and **SUPPORTED** for Codex (based on supplied runtime evidence). OpenCode global installation must not be treated as runtime-qualified.
- Codex `DENY = GAP`, `AEGIS = GAP`, `RESULT_RECONCILIATION = PARTIAL`, and `ACTIVITY_VISIBILITY = PARTIAL/BASIC`; Codex ASK is adaptable, not identical to OpenCode ASK. This release does not claim full parity.
- Global installation is Windows-qualified. No Unix global install/runtime qualification is claimed.

## Installation

Choose the immutable v0.4.3 release source from the root of the trusted Git project:

```powershell
irm https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.3/install.ps1 | iex
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.3/install.ps1'))) -Harness codex
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.3/install.ps1'))) -Harness all
```

The default is project-local OpenCode; use `-Scope global` explicitly for global installation. Global static installation does not imply OpenCode global runtime discovery support.

## Verify installation

Each command verifies only the selected managed project-local harness subset and is read-only:

```powershell
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.3/install.ps1'))) -Harness opencode -Version 'v0.4.3' -Target (Get-Location).Path -VerifyOnly
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.3/install.ps1'))) -Harness codex -Version 'v0.4.3' -Target (Get-Location).Path -VerifyOnly
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.3/install.ps1'))) -Harness all -Version 'v0.4.3' -Target (Get-Location).Path -VerifyOnly
```

## v0.4.2

This corrective release makes release-facing documentation remain truthful when
the exact validated `master` commit becomes an immutable tag. Product/version
content is kept separate from per-release execution state. Release validation
history is recorded below; neither validation tag is represented as a published
GitHub Release.

### Highlights

- Carry forward the Olympus Harness Core and its deterministic OpenCode and Codex adapters.
- Derive full agent display identities from one Core source and map Sol roles to GPT-6.1 Sol while Luna roles remain on GPT-6 Luna.
- Retain the Dual Harness Installer for OpenCode and Codex. `-Harness opencode`, `-Harness codex`, and `-Harness all` are additive; `installed_harnesses` records manifest ownership, VerifyOnly is read-only, and user-owned files are preserved. Existing legacy OpenCode installations remain upgradeable.
- Keep the public Windows installer launchable from PowerShell 5.1 and PowerShell 7; PowerShell 7 runs the bootstrap.
- Carry forward the Windows-qualified global static-install foundation with manifests, hash-checked update, safe uninstall of owned files only, and non-destructive project-to-global migration; project scope remains the default.
- Replace transient pre-tag claims with tag-transition-stable product and version documentation; add semantic regression coverage for the same bytes before and after tagging.
- Record the historical v0.4.0 and v0.4.1 validation-tag failures without representing either as a published GitHub Release.

### Capability limits

- Global static installation is supported for both harnesses, but global runtime discovery is **GAP** for OpenCode and **SUPPORTED** for Codex (based on supplied runtime evidence). OpenCode global installation must not be treated as runtime-qualified.
- Codex `DENY = GAP`, `AEGIS = GAP`, `RESULT_RECONCILIATION = PARTIAL`, and `ACTIVITY_VISIBILITY = PARTIAL/BASIC`; Codex ASK is adaptable, not identical to OpenCode ASK. This release does not claim full parity.
- OpenCode V2 Issue #1 remains OPEN upstream (`No tool output found`); Olympus reconciles original results where possible and forbids blind retry, but does not fix upstream result correlation.
- Issue #7 remains OPEN because OpenCode global runtime discovery is a known GAP. Issue #10 remains OPEN because child-to-parent summaries may omit exact structured fields.
- Global installation is Windows-qualified. No Unix global install/runtime qualification is claimed.

## Installation

Choose a published version from [GitHub Releases](https://github.com/Edulynch/OpenCode-OlympusAgents/releases), then run the matching immutable-tag command from the root of the trusted Git project:

```powershell
irm https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.2/install.ps1 | iex
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.2/install.ps1'))) -Harness codex
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.2/install.ps1'))) -Harness all
```

The default is project-local OpenCode. Global commands are separate; their static install success does not imply OpenCode global runtime discovery support.

## Verify installation

Each command verifies only the selected managed project-local harness subset and is read-only:

```powershell
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.2/install.ps1'))) -Harness opencode -Version 'v0.4.2' -Target (Get-Location).Path -VerifyOnly
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.2/install.ps1'))) -Harness codex -Version 'v0.4.2' -Target (Get-Location).Path -VerifyOnly
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.2/install.ps1'))) -Harness all -Version 'v0.4.2' -Target (Get-Location).Path -VerifyOnly
```

## v0.4.1

**History: v0.4.1 is an immutable validation tag. Release validation failed because release-facing documentation still described that version as upcoming and advised against publishing it. No GitHub Release v0.4.1 was created.**

The corrective release line records the documentation and qualification fixes in v0.4.2.

## v0.4.0

**History: v0.4.0 is an immutable validation tag on the integrated `master` foundation. Release validation failed because release-facing documentation still named beta.5 as the active baseline and contradicted the established integration/tag state. No GitHub Release v0.4.0 was created.**

### Highlights

- Add Olympus Harness Core as the canonical role, policy, model-intent, display-identity, orchestration, and capability source; deterministically render the OpenCode and Codex adapters.
- Derive full agent display identities from one Core source and migrate Sol roles to GPT-6.1 Sol while Luna roles remain on GPT-6 Luna.
- Retain the Dual Harness Installer for OpenCode and Codex. `-Harness opencode`, `-Harness codex`, and `-Harness all` are additive; `installed_harnesses` records manifest ownership, VerifyOnly is read-only, and user-owned files are preserved. Existing legacy OpenCode installations remain upgradeable.
- Keep the public Windows installer launchable from PowerShell 5.1 and PowerShell 7; PowerShell 7 runs the bootstrap.
- Add a Windows-qualified global static-install foundation with manifests, hash-checked update, safe uninstall of owned files only, and non-destructive project-to-global migration; project scope remains the default.
- Close Issue #8 after the supplied same-child runtime continuation PASS retained Aegis identity, marker, task scope, `MAINTENANCE_AUTH`, and `AEGIS_SCOPE`.

### Capability limits

- Global static installation is supported for both harnesses, but global runtime discovery is **GAP** for OpenCode and **SUPPORTED** for Codex (based on supplied runtime evidence). OpenCode global installation must not be treated as runtime-qualified.
- Codex `DENY = GAP`, `AEGIS = GAP`, `RESULT_RECONCILIATION = PARTIAL`, and `ACTIVITY_VISIBILITY = PARTIAL/BASIC`; Codex ASK is adaptable, not identical to OpenCode ASK. This release does not claim full parity.
- OpenCode V2 Issue #1 remains OPEN upstream (`No tool output found`); Olympus seeks and consumes the original result when recoverable, reports `COMPLETION_UNCONFIRMED` when it is not, and forbids blind retry, but does not fix upstream result correlation.
- Issue #10 remains OPEN: child-to-parent summaries may omit exact structured fields. Existing completion gates and no-blind-retry semantics remain in place; the observed loss reduces orchestration fidelity and may require blocking/recovery when exact fields are needed.
- Global installation is Windows-qualified. No Unix global install/runtime qualification is claimed.

## Installation

Open PowerShell in the root of the trusted Git project and use the exact immutable v0.4.0 tag:

```powershell
irm https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.0/install.ps1 | iex
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.0/install.ps1'))) -Harness codex
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.0/install.ps1'))) -Harness all
```

The default is project-local OpenCode. Global commands are separate; their static install success does not imply OpenCode global runtime discovery support:

```powershell
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.0/install.ps1'))) -Scope global -Harness opencode
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.0/install.ps1'))) -Scope global -Harness codex
```

## Verify installation

Each command verifies only the selected managed project-local harness subset and is read-only:

```powershell
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.0/install.ps1'))) -Harness opencode -Version 'v0.4.0' -Target (Get-Location).Path -VerifyOnly
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.0/install.ps1'))) -Harness codex -Version 'v0.4.0' -Target (Get-Location).Path -VerifyOnly
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.0/install.ps1'))) -Harness all -Version 'v0.4.0' -Target (Get-Location).Path -VerifyOnly
```

Global `VerifyOnly` checks installed global manifests and managed hashes; it does not prove runtime discovery:

```powershell
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.0/install.ps1'))) -Scope global -Harness opencode -VerifyOnly
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.0/install.ps1'))) -Scope global -Harness codex -VerifyOnly
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.4.0/install.ps1'))) -Scope global -Harness all -VerifyOnly
```

## v0.3.0-beta.5

### Highlights

- Add the project-local Dual Harness Installer for OpenCode and Codex, both rendered from Olympus Harness Core.
- OpenCode remains the backwards-compatible default when `-Harness` is omitted; select `-Harness opencode`, `-Harness codex`, or `-Harness all` explicitly as needed.
- Harness installation is additive. The `installed_harnesses` ownership-manifest field records selected harnesses, and `-VerifyOnly` checks the selected harness or subset without modifying files.
- Preserve differing user-owned files and refuse conflicting destinations or drifted managed files instead of silently overwriting them.
- Support Codex-only installation without creating `.opencode/**`; safely upgrade legacy OpenCode installations and add either harness to the other.
- Keep Windows PowerShell 5.1 launcher and PowerShell 7 compatibility within the existing qualification coverage.

### Harness capabilities

OpenCode and Codex both use Olympus Harness Core, but their capabilities are not identical. Codex `DENY = GAP`, `AEGIS = GAP`, and `ACTIVITY_VISIBILITY = PARTIAL/BASIC`; this release does not claim full parity.

## Installation

### OpenCode (default and backwards-compatible)

```powershell
irm https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.3.0-beta.5/install.ps1 | iex
```

This is the normal installer command and defaults to `-Harness opencode`.

### Codex

```powershell
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.3.0-beta.5/install.ps1'))) -Harness codex
```

### OpenCode + Codex

```powershell
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.3.0-beta.5/install.ps1'))) -Harness all
```

## Verify installation

Each command verifies the exact same immutable beta.5 source and only the selected harness subset:

```powershell
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.3.0-beta.5/install.ps1'))) -Harness opencode -Version 'v0.3.0-beta.5' -Target (Get-Location).Path -VerifyOnly
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.3.0-beta.5/install.ps1'))) -Harness codex -Version 'v0.3.0-beta.5' -Target (Get-Location).Path -VerifyOnly
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.3.0-beta.5/install.ps1'))) -Harness all -Version 'v0.3.0-beta.5' -Target (Get-Location).Path -VerifyOnly
```

## v0.3.0-beta.4

**Status: local release candidate; no tag or GitHub Release created.**

### Highlights

- Add Olympus Harness Core as the single canonical role, policy, model-intent, orchestration, and capability source; render deterministic OpenCode and Codex adapters from it.
- Retain experimental Codex runtime support and bounded multi-agent orchestration (up to four children); this is not full Codex parity.
- Map Sol roles to GPT-6.1 Sol while Luna roles remain GPT-6 Luna, with canonical reasoning efforts preserved.
- Publish the adapter capability contract: OpenCode hard DENY remains supported; Codex DENY and Codex Aegis remain documented gaps.
- Add the Aegis Early Scope Gate and classify maintenance by target ownership, not by the requested operation.
- Fix `/maintain` generated frontmatter and the runtime handoff so the explicit command routes to hidden Aegis.
- Retain the tagged-source installer contract, managed-file hashes, and read-only `-VerifyOnly` checks.

### Known limitations

- OpenCode V2 Issue #1 (`No tool output found`) remains open and upstream; Olympus does not claim to fix it.
- Codex does not provide Olympus hard DENY or Aegis support; its capability contract continues to report both as `GAP`.

## Installation

```powershell
irm https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.3.0-beta.4/install.ps1 | iex
```

## Verify installation

```powershell
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.3.0-beta.4/install.ps1'))) -Version 'v0.3.0-beta.4' -Target (Get-Location).Path -VerifyOnly
```

## v0.3.0-beta.3 critical fixes candidate

**Status: source candidate; this task creates no tag or release.**

- Add exact current-task ALLOW/NATIVE_ASK Authority Grants: native ASK scopes may reach OpenCode's permission layer without duplicate textual pre-authorization, while Olympus-owned protections and `/maintain`'s Olympus-only boundary remain enforced.
- Make the release installer accept Olympus SemVer prereleases, bind requested versions to resolved source identity, and qualify archive/version/roster/manifest end-to-end.
- Add read-only `-VerifyOnly` installation verification against the requested release's managed files, hashes, and roster; do not infer installed version from manifest text alone.

## Installation

```powershell
irm https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.3.0-beta.3/install.ps1 | iex
```

## Verify installation

```powershell
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.3.0-beta.3/install.ps1'))) -Version 'v0.3.0-beta.3' -Target (Get-Location).Path -VerifyOnly
```

# 0.3.0-beta.1 (published prerelease)

**Status: published 2026-09-28 as prerelease tag `v0.3.0-beta.1`.**

## Highlights

- Add gated specialists: Argus for functional-defect diagnosis, Atlas for execution planning, Talos for security-defect diagnosis, and Thales (evolved from Sorin) for high-uncertainty technical diagnosis.
- Add Helios for explicitly requested, evidence-bounded optimization proposals that stop for user approval.
- Rename the hidden privileged maintenance executor to Aegis while preserving explicit `/maintain` entry; Kael cannot route to Aegis. Bootstrap migrates hash-verified owned legacy installs and rejects unowned or modified retired-agent files.
- Strengthen completion/result reconciliation and ownership: reconcile original work rather than blindly retrying, and collect and validate required terminal results before claiming completion.
- Add qualification fixtures and update bootstrap, Activity HUD, and maintainer documentation for the expanded roster and handoffs.

## Why beta

This prerelease is intended for real-project use before stable v0.3.0 so regressions and operational problems can be found and addressed.

## Known limitations

- The intermittent OpenCode result-correlation trigger tracked by Issue #1 remains unidentified and unfixed; Olympus mitigates unsafe retries by reconciling original work, but does not fix the runtime cause.
- Automated Aegis qualification covers bootstrap, routing boundaries, and synthetic handoff behavior; interactive `/maintain` result delivery is not simulated and remains a real-use validation target.
- OpenCode's visible maintenance-failure badge is outside Olympus control; whether an early badge persists after later result reconciliation is unproven.

## Requirements and install

- Windows, PowerShell 7, Git, an existing trusted Git project, and OpenCode V2 with GPT-6 Sol and GPT-6 Luna available (including the variants Olympus uses).
- Run the installer only from the root of a Git project you trust; review the installer first if preferred.

```powershell
irm https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/v0.3.0-beta.1/install.ps1 | iex
```

# 0.2.0

## Added

- Capability Preflight decides routing boundaries before unnecessary research or delegation.
- Task-scoped, progressive repository discovery starts narrow and expands only when warranted.
- Reliable completion gates require delegated results to be terminal, collected and consumed before claiming completion.
- Maintenance keeps external work foreground-owned through its terminal outcome, including parallel work.
- A maintainer-facing [development roadmap](docs/ROADMAP.md).

## Changed

- Repository administration can be redirected to explicit `/maintain` before application research.
- Missing parent tool output does not imply child failure or authorize a blind retry: Olympus reconciles the original child when possible and reports `COMPLETION_UNCONFIRMED` when execution cannot be established safely.

## Known limitations

- The intermittent OpenCode result-correlation trigger tracked by Issue #1 remains unidentified and unfixed; v0.2.0 mitigates unsafe retry behavior.
- NORMAL and FAST remain capped at four concurrent children. Planned Role Purity and new specialist agents are not included.

# 0.1.2

Installer/bootstrap hotfix:

- Installation and reinstall no longer require an otherwise clean project worktree.
- Preserve unrelated modified, staged, untracked and tool-generated project files without touching their index state.
- Keep managed destination conflict, ownership, unsafe-target and managed-file drift protections enforced.

# 0.1.1

Windows installer hotfix:

- Launch the one-line installer from Windows PowerShell 5.1 or PowerShell 7.
- PowerShell 7 remains required and runs the bootstrap; missing `pwsh` now fails early with a clear message.

# 0.1.0

Initial Windows-qualified OpenCode V2 release candidate:

- Kael orchestration and six specialist children, with a separate hidden Maintenance Plane.
- Passive live Activity HUD; adaptive concurrency 0–4 and explicit FAST fan-out.
- Zero-prompt trusted-project Kovan implementation and Nox validation.
- Managed project bootstrap with target safety, drift checks, idempotency and qualification harnesses.
