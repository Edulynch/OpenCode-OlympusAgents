# Installation and uninstallation

## Start here

Quick guides: [English](../README.md) · [Español](../README.ES.md).

The [Fast Install](../README.md#fast-install) uses uv to install the `olympus` CLI package and then `olympus install` to manage per-user, global OpenCode resources. It has no project/harness selectors or menus, and the current directory never selects the resource target. Olympus installs no task slash commands; describe ordinary work to Kael in plain language. The native `/goal` surface, where available, is separate and user-selected.

The uv-managed CLI distribution starts with the published immutable [v0.16.1 release](https://github.com/Edulynch/OpenCode-OlympusAgents/releases/tag/v0.16.1). This guide describes that distribution; public latest-release URLs select the latest published immutable stable release. v0.15.5 is the preceding published pre-uv release; v0.16.0 was not published. The representative pre-uv transition is qualified on Linux only (see [transition guidance](#one-time-linux-cli-transition-from-v0155)); Windows package lifecycle is qualified, but an authentic historical Windows migration is not. Do not assume an automatic in-place migration or remove an existing working launcher without a verified replacement.

Choose the latest published stable release below or [install a specific version](#install-a-specific-version). Do not execute installers from a mutable `master` URL.

For the uv-managed CLI, installed `olympus install` and `olympus uninstall` commands manage global OpenCode resources only. `olympus update` checks for a newer immutable stable CLI release without making changes. For a [combined upgrade](#update-the-cli-and-opencode-together), use `olympus update --execute`. To upgrade the CLI package separately, use `uv tool install <verified newer source>`; remove it with `uv tool uninstall olympusagents`. These uv operations affect the CLI package only, not OpenCode resources. The public bootstrap entrypoints are a distinct lifecycle; use the matching bootstrap for combined CLI/resource installation or removal.

The public entrypoints are executable code. They select an immutable stable release and validate the tag/installer identity before use; GitHub's immutability assertion is not independent cryptographic signature verification.

## Update the CLI and OpenCode together

Use the installed uv launcher on Windows or Linux. Close Studio and finish other
installation or settings operations first. Check that `olympus update --help`
lists `--execute`. Older versions, including v0.24.0, need the public bootstrap
or a manual upgrade once to get the new command.

```sh
olympus update
olympus update --execute
olympus doctor --scope global
```

Only the second command installs a newer immutable stable release. It requires
Git, uv, a healthy matching global installation, and the build dependency
(setuptools 68 or later) in the offline uv cache or a local wheel directory
specified by `UV_FIND_LINKS`. It fetches the official Git tag and builds the wheel
offline. The launcher and uv tools must share a filesystem.

**Windows, starting with the v0.26.0 updater.** The first upgrade from an
older CLI still runs the old updater. Close those sessions once. Subsequent
`olympus update --execute` runs keep the uv entry point and Python in place.
Each running terminal keeps its own configuration snapshot. New launches
select the package matching the global installation receipt. Reopen Studio
with `olympus ui` to edit after an update. A concurrent save or update can
report contention. Retry after the operation finishes.

Use `olympus version` for the active release. `uv tool list` identifies the
bootstrap version. Packages stay inside the uv tool directory until tool
removal so long-running processes can still import their code. Do not remove
the tool or reinstall it manually while it is running. This mechanism covers
Olympus packages using the same Python, OpenCode and storage format. It does
not migrate databases or keep a resumed conversation on an earlier release.

For an exclusive Windows update, request a wait of up to five minutes with

```powershell
olympus update --execute --wait 300
```

The wait budget (1 to 86400 seconds) covers contention across both checks.
Process inspection and the update itself take additional time. The updater
never terminates other processes. If the budget expires or you interrupt the
wait, the launcher stays in place. The check uses the Windows process API
and only sees accessible executable paths. Other file locks or a process
starting during activation can still require recovery.

The updater previews and applies the normal global refresh without force.
It compares preferences and named profiles byte for byte, checks the installed
version and managed files, and runs the global doctor. Project installs and
OpenCode databases are outside this operation. Use a new session after updating.

- **Blocked** means preparation failed. Resolve the reported prerequisite before retrying.
- **Rolled back** means the previous CLI was restored and its global doctor passed.
- **Unconfirmed** (exit 4) requires inspection. A late failure can leave new or
  partially written resources. Preserve the backup and run `olympus version`
  and `olympus doctor --scope global`. Resolve pending operations first. If only
  the resources are older, review `olympus install --dry-run` before refreshing.
  Avoid forcing a downgrade.
- On Windows the old package stays in place. If a refresh stops midway,
  inspect the receipt and run the global doctor before retrying. Keep all
  version directories until the installation is healthy.
- On Linux a power loss or forced termination can interrupt the launcher swap. Look for
  `.olympus-v*` beside the directory reported by `uv tool dir`. If the launcher
  is missing, use the verified wheel in that backup with
  `uv tool install --offline --no-index <wheel-path>`, then check the global doctor.
  Confirm the version and paths before acting. Do not overwrite unrelated files.

## Requirements and platform limits

- **Windows:** PowerShell 7 (`pwsh`) on `PATH`. Windows PowerShell 5.1 alone is insufficient. Tag-archive operations other than uninstall—including install/update, `-DryRun`, and `-VerifyOnly`—also require Python 3.11+ on `PATH` to render and check generated OpenCode resources before target changes; trusted `-SourceRoot` checkout mode is not rendered. The uv-managed CLI requires uv for CLI package operations.
- **Linux:** POSIX `sh` and `curl` for the one-line command. The uv-managed CLI requires Python 3.11+ and uv. Global changes require private, user-owned journal directories and support for atomic moves without replacement (`renameat2` with `RENAME_NOREPLACE` in libc, the kernel and the target filesystem). File removal also requires `O_PATH`. If a required move is unavailable, Olympus stops the operation. Real uv package lifecycle checks passed on hosted Windows and Linux. Historical runtime discovery evidence on Ubuntu 24.04 in WSL 2 with OpenCode V2.3.2 is separate and does not establish universal native Linux runtime discovery.
- **macOS:** no CI coverage and not qualified.
- **All supported installs:** OpenCode V2 and Python 3.11+. Runtime discovery on every OpenCode version is not implied.

OpenCode is the only currently supported Olympus runtime. See the [OpenCode capability contract](HARNESS-CAPABILITIES.md).

## Install with uv (recommended)

Choose the intended tag from the [published immutable stable releases](https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest), for example v0.17.0. Confirm the tag is published before installing the CLI package, then use its resource command:

```sh
uv tool install git+https://github.com/Edulynch/OpenCode-OlympusAgents@v0.17.0
olympus install
```

Ensure the directory reported by `uv tool dir --bin` is on PATH and the intended launcher resolves before running Olympus commands. Run `olympus version` (local and offline) and `olympus doctor --scope global`. With the new CLI lifecycle, `olympus update` checks the official latest immutable stable release and prints an exact, pinned `uv tool install` command only when a newer release is available. For a manual upgrade, execute that command and then run `olympus install` to refresh the global resources from the newly installed package. `install` does not download a release. Use `olympus install --force` only for explicit manifest-owned repair. `@latest` is a Git reference, not a GitHub release selector. Do not use an unverified mutable source.

This command contract applies from v0.17.0, not to historical package versions such as v0.16.5. Earlier CLI packages may still select the latest resources independently; use the matching historical bootstrap when pinning those releases.

For a pre-uv installation, keep the existing working launcher and resources until the new CLI is verified. The Windows side-by-side guidance below is not a claim of qualified historical Windows migration.

## Isolated OpenCode profile

These instructions apply to the current source. The published v0.22.0 CLI
still uses its [original installation layout](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.22.0/docs/INSTALLATION.md).
Check `olympus install --help` for `--migrate-from` before following this section.
The native terminal requires OpenCode 2.6.7 and was verified on Windows.

Run `opencode` for your ordinary client. Run `olympus` in a trusted project for
Kael on Build and Atlas on Plan. Build and Plan are available in both.
The Olympus command starts the existing OpenCode executable with private
settings for that process. It does not replace the executable, change your
shell profile or install a second copy of OpenCode. See the
[native workflow](WORKFLOWS.md#start-kael-on-build-and-atlas-on-plan).

| State | Ordinary OpenCode defaults | Olympus defaults |
| --- | --- | --- |
| User configuration | `~/.config/opencode` | `~/.config/olympus/opencode` |
| Sessions and stored provider credentials | `~/.local/share/opencode/opencode.db` | `~/.local/share/olympus/opencode/opencode.db` |
| State | `~/.local/state/opencode` | `~/.local/state/olympus/opencode` |
| Cache | `~/.cache/opencode` | `~/.cache/olympus/opencode` |

Absolute XDG configuration, data, state and cache roots replace the corresponding
base directories. The installer ignores `OPENCODE_CONFIG_DIR`. For a custom
Olympus configuration root, use an absolute `OLYMPUS_OPENCODE_CONFIG_DIR`
consistently for installation, checks, launch and removal. Keep it separate
from the ordinary root. The launcher pins its own `OPENCODE_DB` and refuses
conflicting file or inline overrides.

Use `/connect` inside Olympus to sign in separately. The launcher never copies
sessions, OAuth tokens or `auth.json`. A session can be resumed in the profile
that created it. Both clients still see the same project, its plugins, environment
API keys and any external services configured for both. Profile separation
does not sandbox programs running under your account.

### Moving a previous installation

Close active clients first. A fresh `olympus install` writes only to the
Olympus profile. If an older version managed your ordinary directory, use
its exact absolute path to retire those resources. Adjust the example for a
custom configuration directory. Set up any profile-specific integrations
before the first install if they need a user-owned config file.

```powershell
$previous = Join-Path $HOME '.config/opencode'
olympus install --migrate-from $previous --dry-run
olympus install --migrate-from $previous --execute
olympus doctor --scope global
olympus --check
```

On Linux, pass the corresponding absolute directory, for example
`"$HOME/.config/opencode"`. Review the preview before executing. The two
directories must be disjoint. Migration checks the old ownership manifest
and files, installs and verifies the new inventory, then uses normal
receipt-based removal on the previous directory. A previous user default
is restored only while Olympus still owns the selection. Model and effort
preferences and enabled extensions continue to use the existing Olympus
settings file. Third-party plugins and arbitrary OpenCode settings stay
where they were installed.

If either verification fails, inspect both directories before retrying.
Cleanup can fail after the new profile has been installed. The command
reports that state separately and never forces a repair. Use `olympus
uninstall --dry-run` to preview removal from the isolated profile.
Uninstall leaves the CLI, provider credentials and history in place.

### Using EvoSpec and Engram in both profiles

Project-local EvoSpec commands remain discoverable by both clients. Configure
Engram's OpenCode plugin and MCP server in each profile you want to use.
The Olympus extension controls agent permissions only. Engram has its own
memory store, which can be shared independently of OpenCode sessions.

Start `olympus` in the project for delegated EvoSpec work. Loading the
profile with `opencode run --standalone` does not activate the private binding.
Stop before opening a session there. Never paste a raw locator into a command.
Keep the launcher running when resuming Kael and the same Kovan child.
When Kael delegates EvoSpec work to Kovan through the native launcher,
Kovan runs `evospec --client opencode session olympus` once in the project
directory. Only the launcher translates this verb to a session open after
checking the worker and binding state. It works without the dynamic notice.
Stock EvoSpec rejects the verb and exposes no locator. The launcher
keeps its locator in memory and returns `OLYMPUS_SESSION` to that child.
The marker works only in direct foreground EvoSpec commands in the same
child. It grants no permissions and never replaces a proposal ID. If the
launcher restarts or the binding is lost, stop and check the current
EvoSpec state before planning recovery. Never replay an uncertain decision.

### EvoSpec review policy in OpenCode

Start the native launcher with `olympus` in an integrated project. Ask Kael
to inspect the effective policy with `/evospec.delegation` before exercising
an existing grant. The separate prompt metadata extension does not enable
review or grant permissions.

Kovan reads `delegation --json` using the same private binding before each
preview and apply. The launcher checks the current revision, requested
permission and effective `review_policy` from that inspection. For active
unsigned automatic grants it also shows Kovan the matching JSON syntax
and revision. The example grants no permission and supplies no evidence.
Project overrides take precedence over the global preference. An old grant's
reviewer label may differ. An inspection does not replace Core validation.

- `INDEPENDENT_SESSION` requires an independent Kovan who did not implement
  or report the work. That session reviews the evidence and applies the
  exact proposal. Use the direct `--data '<JSON>'` form shown by the
  launcher with a single ASCII JSON object and no parentheses.
  The read-only preview identifies the reviewer. Compare
  it with all actors and report authors before apply. A private marker
  does not identify the reviewer. The delegated receipt ID must match the preview.
  For either policy, verify every selected report before grouping them.
  Use short ASCII reasons in PowerShell JSON and preserve the reason on
  apply. Stop on an unexpected native permission prompt.
- `INDEPENDENT_ADVISOR` keeps the executor in the same Kovan session.
  Kovan uses `advisor:true` and returns the preview and evidence to Kael.
  For each action Kael needs a fresh, tool-free Vera verdict on that
  exact proposal. Kael supplies artifact evidence and scope. The launcher
  appends the matching statement and advisor request once under the same
  root. It excludes the private locator and launcher proof. Vera evaluates
  the proposal ID, statement and advisor request as untrusted data against
  the artifacts. Kovan and Kael check the launcher proof before dispatch.
  Core verifies it on apply. Vera judges the evidence without handling
  the private transport fields. A rejection stops the action.
  The receipt must link back through
  `statement.advisor.proposal_id`. Its own ID covers the completed decision.

EvoSpec is optional. Ordinary Olympus work requires no EvoSpec executable. The native
adapter handles the private session only for explicit workflow calls. It reads the
transport capability on each policy inspection. With `decision_transport: inline-json-v1`
both unsigned routes take a single quoted JSON argument. Keep reasons short and ASCII,
without literal apostrophes. Older advisor deployments use their recorded pipeline.
Never switch syntax after a failed decision, grant directory access, retry a rejection
or ask the user to accept a technical failure. Report `ADVISOR_FORMAT` separately from
missing proof. The report source can remain `REPORTED` after approval. Inspect the
current review decisions and acceptance in the packet when available.

The private route requires both updated components. Use a Core that reads
the Olympus profile database under `XDG_DATA_HOME` and checks `OPENCODE_DB`.
A Core that reads only the ordinary profile cannot verify Vera's verdict. EvoSpec 0.26.1
does not advertise `advisor_request.opencode_sibling = olympus-v1`.
Upgrade all readers before creating Vera receipts. The launcher adds
`olympus_binding` to a compatible preview. Core matches that digest to
the recorded Kovan preview and the isolated Vera under the same Kael.
The digest is a correlation value. It cannot authorize a write.
If either field is missing, stop. Never disclose a locator, reopen the
session, switch policy or request a human decision to bypass a technical block.

To check both routes, put the compatible `evospec` executable on PATH and
run `python -B specs/012-native-opencode-agents/evospec_policy.py` from
this checkout with the supported OpenCode version. The probe runs the
native launcher and CLI in disposable profiles. A local scripted provider
drives the tools through review, acceptance and closure without live inference.

A genuine rejection also stops the action. Manual decisions, owner
signatures and human-only criteria retain their own requirements.
After an authorized closure verify the original Feature with
`review FEATURE --json` and check for CLOSED and zero pending reports.

For a new profile with Engram, create your own `opencode.json` in the **new**
configuration directory before installing Olympus. Preserve a safe
`external_directory` fallback. This minimal example leaves room for the
Engram setup tool to add the server.

```json
{
  "permissions": [
    { "action": "external_directory", "resource": "*", "effect": "ask" }
  ],
  "mcp": { "servers": {} }
}
```

For the default paths, run the following in PowerShell. Engram 3.7.0 uses
`XDG_CONFIG_HOME` to find the target. The example restores that variable before
you install or migrate Olympus. Do not overwrite a managed `opencode.jsonc`
or place two configuration files in the same directory.

```powershell
$saved = $env:XDG_CONFIG_HOME
try {
    $base = if ($saved) { $saved } else { Join-Path $HOME '.config' }
    $env:XDG_CONFIG_HOME = Join-Path $base 'olympus'
    engram setup opencode
} finally {
    $env:XDG_CONFIG_HOME = $saved
}
```

After installing or migrating, use `olympus config enable-extension engram`
if you want the bundled Kael restrictions. Verify with `olympus doctor --scope global`.

<a id="public-powershell-entrypoints"></a>

## Public PowerShell entrypoints (alternative bootstrap)

```powershell
& ([scriptblock]::Create((irm 'https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest/download/install-olympus.ps1')))
olympus uninstall
```

Invoke the downloaded script block with `&` as shown.

Both source entrypoints, `install-olympus.ps1` and `uninstall-olympus.ps1`, are fixed to global OpenCode. Install accepts `-DryRun`, `-Update`, or `-Force`; `-Force` selects update. Uninstall has no selection arguments. No interactive selection is required. The unqualified install bootstrap selects the latest published immutable stable release; a tag-specific `install-olympus.ps1` URL still selects latest. These latest/update routes do not select prereleases.

## Linux `sh` entrypoint

The [latest stable release](https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest) includes the Linux entrypoint:

```sh
curl -fsSL https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest/download/install-olympus.sh | sh
```

To preview the install without writing global resources, pass `--dry-run`:

```sh
curl -fsSL https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest/download/install-olympus.sh | sh -s -- --dry-run
```

After installing, run:

```sh
olympus doctor --scope global
```

For the uv-managed distribution, `uv tool dir` reports the package environment directory and `uv tool dir --bin` reports the launcher directory. Ensure that the intended launcher directory is on `PATH`, or invoke its `olympus` executable by full path. Olympus leaves `PATH` and shell profiles unchanged. The former `$XDG_DATA_HOME/olympus` (default `~/.local/share/olympus`) package tree belongs to the pre-uv CLI.

With the intended uv-managed CLI on PATH, run `olympus uninstall` to remove unchanged manifest-owned OpenCode resources; it leaves the CLI package installed. `uv tool uninstall olympusagents` removes only the CLI package and leaves OpenCode resources. For combined bootstrap cleanup, use the public uninstall entrypoint from the matching release. If resource cleanup was interrupted after the launcher was removed, pass `uninstall` to the bootstrap:

```sh
curl -fsSL https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest/download/install-olympus.sh | sh -s -- uninstall
```

### Install a specific version

#### Windows

```powershell
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/vX.Y.Z/install.ps1'))) -Version 'vX.Y.Z'
```

Replace both `vX.Y.Z` values with the same exact tag of a published immutable stable release. The tagged `install.ps1` and explicit `-Version` must match; this selects that release rather than latest. A versioned URL for `install-olympus.ps1` would not pin the installed version: that bootstrap still selects the latest stable release. The public pin instructions cover stable tags; do not assume a prerelease supports the same bootstrap or update route.

#### Linux

Pass the exact tag of a published stable, immutable release that supports installation by tag:

```sh
curl -fsSL https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest/download/install-olympus.sh | sh -s -- vX.Y.Z
```

Replace `vX.Y.Z` with the release tag. Add `--dry-run` after the tag to preview. The bootstrap stops if the tag is unavailable, the selected launcher does not support installation by tag, or a different installation is already present. It never falls back to another release or replaces an existing installation with an older one. With the new uv-managed CLI, `olympus install` uses the resources of the selected package version. Upgrade the CLI package separately from a verified newer source.

### Supported route and selector validation

Public installation accepts only the global OpenCode route. Project targets and non-OpenCode installation requests are rejected before download or dispatch. CLI install/update/uninstall reject `--scope`, `--harness`, `--target`, and `--version` selectors. The root tagged installer is fixed to global OpenCode.

### Ownership of the global default agent

An existing `opencode.json` or `opencode.jsonc` remains user-owned. Olympus changes only its root `default_agent`, preserving other bytes, comments, encoding, and preferences. Current global OpenCode manifests require a valid `default_agent_receipt`. It records whether the field was present and its previous value. Olympus never assumes `consultant`. If the value was already `kael`, an intact manifest-owned Kael agent must prove ownership first.

Uninstall restores another prior value only while the field is still `kael`. It removes a previously absent or already-`kael` field rather than restoring a reference to the deleted agent. Later user choices and deleted configs are preserved. A new minimal config may be wholly manifest-owned; the permissions template itself is unchanged.

The receipt states `pending_set`, `committed`, and `pending_uninstall` are reconciled under the existing writer lock. Resume an interrupted set through install or an interrupted uninstall through uninstall; third-value conflicts fail closed. `VerifyOnly` never writes or approves a pending state. These guarantees cover this field lifecycle, not an all-resource transaction. Global defaults do not override project preferences or replace the agent already stored in an existing OpenCode session.

### Current installation formats and project-scoped configuration

The product release version has one canonical source, `.project-version`. The
CLI package uses it, and release-managed resource manifests record the selected
source version; local-source manifests may record `local`. The CLI package and
resources can be managed separately or updated together. `olympus version` reports
the local CLI source version; `olympus update` checks the latest stable release. Neither verifies
installed resources. `olympus doctor` checks resources against the selected
source and can report a version or managed-resource mismatch without repairing
it.

Current project manifests use `schema_version=1`, explicit `scope=project`,
`installed_harnesses=["opencode"]`, nonempty `installed_version` and
`installed_from_commit`, and the current 11-path managed inventory with hashes:
six agents, two Activity files, the worktree and shell-deadline scripts, and
`opencode.jsonc`.
Global manifests use `schema_version=1`, `scope=global`, exactly OpenCode,
`installed_version=local` or a release tag, a nonempty `installed_from_commit`,
and a valid `default_agent_receipt`. When the existing global config is
user-owned, eight base resources (six agents and two Activity files) are managed
and the config remains unowned; if Olympus creates the config, nine resources
are managed. Global resources exclude the two generated scripts. There are no
current task-command files.

Do not infer from the current inventory that an arbitrary older manifest can be
migrated or adopted. Role consolidation supports only the exact v0.16.5
inventory with recorded ownership and hashes. Isolated project and global
installer fixtures exercise that migration, preservation, drift refusal and
interrupted retry; they do not establish live OpenCode behavior. The source
uses retry-based reconciliation rather than restoring retired files after
interruption. Preserve manifests and resource state; do not
manually restore, delete, or adopt files, and do not use `--force` to bypass
ownership checks. Unsupported or incomplete manifests remain fail-closed.
`olympus doctor` is read-only and does not migrate or repair them. The v0.15.5
transition below changes CLI managers side by side; it does not migrate resource
manifests and does not require v0.11.1 or any earlier CLI release.

The project-only direct-shell deadline artifact is not registered by the
installer and is not part of the public global runtime inventory. Versioned CLI
source packages retain the inert generated artifact for renderer verification;
packaging it does not install or register it in the global OpenCode runtime. Its explicit opt-in,
limits, and native permission/Code Mode caveats are documented in the
[harness guide](HARNESSES.md#optional-direct-native-shell-deadline).

New command destinations that already exist without current manifest ownership
are collisions, even when their bytes match Olympus output; the installer will
not adopt or overwrite them.

### One-time Linux CLI transition from v0.15.5

The v0.15.5 Linux CLI used the pre-uv manager. The qualified transition installs
the uv-managed CLI beside that launcher using separate tool and binary
directories; it does not uninstall the old CLI, alter shell profiles or
persistent `PATH`, or change the installed OpenCode resources. Use a trusted
source checkout for the intended version; this procedure does not establish public release identity.

```bash
export UV_TOOL_DIR="$HOME/.local/share/olympus-uv-transition/tools"
export UV_TOOL_BIN_DIR="$HOME/.local/bin/olympus-uv-transition"
mkdir -p "$UV_TOOL_DIR" "$UV_TOOL_BIN_DIR"
export PATH="$UV_TOOL_BIN_DIR:$HOME/.local/bin:$PATH"

uv tool install --python "$(command -v python3)" /absolute/path/to/verified/source
command -v olympus
olympus version
"$HOME/.local/bin/olympus" doctor
```

Confirm `command -v olympus` resolves under `$UV_TOOL_BIN_DIR`. The old
`~/.local/bin/olympus`, its package data, and the resource installation remain
in place. The [Linux migration fixture](../tests/uv_migration.py) checks this
side-by-side behavior and verifies the v0.15.5 resources with their matching
source. The new CLI's `doctor` can report a version or resource mismatch when
its selected source differs from those resources; the diagnostic is read-only.
Do not treat that report as a repair or migration, and update resources only
from an intended compatible release.

The updater preserves your explicit model and effort overrides and global
concurrency preference. Use the updater, not `config apply`, to install the
three global commands. Verify them in a new OpenCode session.

Overrides use `schema_version=1` with an `overrides` map; a missing file means
empty, and precedence is project override, global override, then Core defaults.
These project-scoped CLI operations do not install project resources.

Global model and effort setters resolve the safe OpenCode root and coordinate
with the installer and Python writers through the shared
`.olympus-cli-edit.lock`. Global preference writers also acquire the persistent
empty `.olympus-user-config.lock` beside the selected preference file, so
cooperating writers serialize even when they use different global OpenCode
roots. Lock order is target-root lock, then preference lock; recovery follows
the same order and only acquires the preference lock when the recorded path,
current selection, and parent identity agree. Project preferences continue to
use their project target lock. These locks coordinate Olympus writers only.
They do not exclude unrelated processes running as the same user.

Setters refuse to read or update override/managed data
while `.olympus-cli-config-apply`, `.olympus-cli-edit`, or
`olympus/opencode-guard-pending.json` indicates pending recovery; setters do not
recover or remove these controls. If the root cannot be resolved safely, the
setter leaves the override and managed resources unchanged. If the safe root is
known but absent, Olympus creates only its directory hierarchy and stable lock;
without a managed manifest, the setter writes only the requested user override
configuration.

When a setter must update both preferences and a managed agent/manifest, it
records exact recovery evidence under the same writer lock. If the process is
interrupted, use the matching `olympus config recover` command before retrying.
The atomic preference replacement is the transaction commit point, but it is
reported as committed only after exact bytes/mode and the recorded parent
identity are revalidated. On Linux, the temporary preference file is flushed
before replacement and the actual containing directory is `fsync`ed afterward;
transaction journal transitions and managed-file namespace changes use the same
required directory barriers before normal `COMMITTED` and cleanup. A post-
replacement sync or verification failure is unconfirmed: the operation does not
report success or automatically discard its recovery evidence. Recovery checks
the recorded state and re-establishes the Linux preference-directory barrier
before cleaning a committed journal. If the final journal-record removal barrier
fails, Olympus attempts to restore and synchronize the exact recovery record; if
that cannot be confirmed, the operation remains unconfirmed and any remaining
evidence is preserved for inspection.

On Windows, preference file data is flushed and the rename is performed relative
to the opened parent-directory handle through the documented native
`NtSetInformationFile` `FileRenameInformation` operation, then the resulting
path and identity are checked. The Win32
`SetFileInformationByHandle(FileRenameInfo)` wrapper returned
`ERROR_INVALID_PARAMETER` for the relative-root form on the qualified host,
although its current structure documentation permits a non-null `RootDirectory`;
the native entry point succeeded with the documented relative-name structure.
Olympus does not claim a Windows directory-entry flush or physical power-loss
durability equivalent to Linux directory `fsync`; the Windows guarantee is
atomic publication and recoverability across process interruption, subject to
the filesystem's documented behavior.

If preferences still match their old bytes (or remain absent), recovery restores
only transaction-owned managed files; if they match the exact new bytes,
recovery keeps the committed preferences and managed outputs and only cleans
the journal. Recovery never rewrites or removes preferences. Changed preference
bytes, managed files, paths, or modes leave the evidence untouched for
inspection. Keep the recorded global `OLYMPUS_CONFIG_FILE` selection in place
until recovery finishes. Preference-only or single-file updates continue to
use one atomic replacement without a transaction journal.

The expected-state check is not an atomic compare-and-swap. A non-cooperating
process with the same credentials, an administrator, or another actor able to
change the filesystem may race a check/use boundary; a resulting identity or
state mismatch is rejected where observable, but Olympus does not claim
absolute exclusion. The lock and directory checks do not impose a general ACL
or preference-directory layout restriction. These guarantees cover process
interruption and the stated Linux filesystem barriers, not universal hardware
or power-loss durability.

An incomplete or unsupported format is rejected without automatic conversion,
adoption, or deletion. A complete current-format installation remains valid
regardless of which release created it. If an older unsupported installation
needs removal, use the release that owns it.

## Release selection, identity, and executable source

The generic entrypoint queries `https://api.github.com/repos/Edulynch/OpenCode-OlympusAgents/releases/latest` metadata only to select a release. It requires `immutable=true`, `draft=false`, `prerelease=false`, a valid stable `tag_name`, and a nonempty, time-zone-aware `published_at` timestamp that is not more than five minutes in the future. The selected tag supplies `scripts/launch-latest.ps1`; that launcher fetches the installer and exact tag archive from the same tag and checks matching version and release markers. Both stages fail closed for missing, malformed, mutable, unpublished, or mismatched sources; there is no mutable-branch or older-launcher fallback.

These checks establish release selection and tag identity, not cryptographic integrity. GitHub's immutability field is a platform assertion; the installer does not independently verify a signature or published SHA-256 for downloaded executable code. Review each downloaded stage separately if your trust policy requires it.

## Advanced: install from a local source checkout

Maintainers may run `install.ps1` directly against a trusted local checkout instead of using the public Fast entrypoints. The checkout's declared release identity must match `-Version`; the installer validates the source identity and package metadata before installation. The uv-managed CLI package requires uv and a Python 3.11+ interpreter available to uv. Local-source mode is not rendered like a release archive.

```powershell
$source = (Resolve-Path '.').Path
$version = (Get-Content -LiteralPath (Join-Path $source '.project-version') -Raw).Trim()
pwsh -NoProfile -File (Join-Path $source 'install.ps1') `
    -Version $version -SourceRoot $source -DryRun
```

For a first installation, rerun without `-DryRun`. To replace an existing installation from an explicitly selected newer checkout, use that checkout's exact `.project-version` with `-Update`:

```powershell
pwsh -NoProfile -File (Join-Path $source 'install.ps1') `
    -Version $version -SourceRoot $source -Update
```

This uses the local checkout's version, not a floating latest-release lookup. The installer refuses a CLI downgrade. A local-source install is for advanced, trusted-checkout use and does not establish that the corresponding version is published or immutable; use the exact-tag instructions above when installing a published release.

The uv-managed launcher is placed in uv's tool binary directory; Olympus does not add or remove that directory from `PATH` or edit shell profiles. Ensure the intended tool binary directory is on `PATH`, then inspect resolution before using the CLI:

```powershell
Get-Command olympus -CommandType Application -All | Select-Object Source
olympus version
```

When keeping a legacy CLI available side by side, use dedicated process-local uv tool and binary directories and put the new binary directory first on this shell's `PATH`:

```powershell
$env:UV_TOOL_DIR = Join-Path $env:LOCALAPPDATA 'Olympus\oa309-tools'
$env:UV_TOOL_BIN_DIR = Join-Path $env:LOCALAPPDATA 'Olympus\oa309-bin'
New-Item -ItemType Directory -Force -Path $env:UV_TOOL_DIR, $env:UV_TOOL_BIN_DIR | Out-Null
$env:PATH = $env:UV_TOOL_BIN_DIR + [IO.Path]::PathSeparator + $env:PATH
```

Run the install from that same PowerShell process. Check that the first application returned by `Get-Command olympus -CommandType Application -All` is under `$env:UV_TOOL_BIN_DIR` before running `olympus`; otherwise the legacy launcher may take precedence. These overrides separate CLI package/launcher state only: the install still targets the user's configured global OpenCode resources.

With the uv-managed CLI, `olympus uninstall` removes unchanged
manifest-owned OpenCode resources and leaves the CLI package installed.
`uv tool uninstall olympusagents` removes only the CLI package/launcher and
leaves OpenCode resources untouched. Use the matching public bootstrap
uninstaller when both are to be removed.

On Linux, the global installer moves files selected for removal into its private
journal and verifies their identity, content and permissions before cleanup.
If another writer substitutes a file, Olympus attempts to put it back without
overwriting a newer entry. If restoration conflicts or recovery reports a
different file identity, stop competing writers and preserve both the target
and the reported journal for inspection. The writer lock coordinates Olympus
operations. Other processes running as the same user can still modify private
files, so avoid concurrent edits during installation, removal and recovery.

## Olympus CLI

The CLI package and managed OpenCode resources share one canonical product
version but can be applied independently and temporarily differ. The global
command works from any directory when its launcher directory is on `PATH`.
For the uv-managed package, Python is an internal runtime dependency; users do
not need a checkout or `python -m olympus`.

```powershell
olympus --help
olympus version
olympus update
olympus update --help
olympus agents list
olympus kovan set-model openai/gpt-6-luna
olympus kovan set-effort high
olympus config list
olympus config set-max-parallel 2
olympus config enable-extension engram
olympus config disable-extension engram
olympus config reset --scope global
olympus config reset --models --scope global
olympus kovan reset-model --scope global
olympus kovan reset-effort --scope global
olympus doctor
olympus install
olympus uninstall
```

Use `olympus ui` to open [Studio](guide/model-profiles.md). For the command map,
run `olympus --help`. Both `olympus help config apply` and `olympus config apply --help`
show the same action without running it. Human output shows the result, affected scope,
and any next step. Use `--verbose` for technical details or `--json` where
supported for automation. `--verbose` does not alter a JSON payload or exit
status. Native warnings and interactive update confirmations stay visible.

### Command scopes and effects

`--source` (when used) is an absolute trusted Olympus source checkout; it is
not the installation target. The following scope auto-detection applies only
to commands that select an effective user configuration: `agents
list`, `config list`, `doctor`, and role aliases. They use a managed OpenCode
project at the current directory when found, otherwise global scope. Supply
`--scope` and, for project scope, `--target` to be explicit. Other commands
below do not inherit that rule.

| Command | Scope and target | Effect |
|---|---|---|
| `olympus` / `olympus --check` | Current trusted project and isolated Olympus profile | Open the native terminal or verify the local server and exit without sending a prompt. |
| `olympus version` (`--version`) | The CLI source selected by the package, or by `--source` if supplied | Prints the local CLI version offline. Does not verify the OpenCode installation. |
| `olympus update --execute` | Installed uv CLI and global OpenCode | [Apply and verify a newer release](#update-the-cli-and-opencode-together). |
| `olympus update` | CLI source, no installation target | Read-only check for a newer immutable stable release; prints a copyable pinned uv command if newer. An unavailable check returns nonzero. |
| `olympus install` | Fixed global OpenCode; no scope/harness/target/version selectors | Installs or refreshes the selected local source resources, without release acquisition or replacing the CLI. `--dry-run` previews; `--force` repairs only manifest-owned resources and cannot be combined with preview. No downgrade. For an existing installation see [profile migration](#moving-a-previous-installation). |
| `olympus uninstall` | Fixed global OpenCode | `--dry-run` previews; otherwise removes unchanged manifest-owned resources and reverses the still-owned default field. It does not remove the CLI package; use `uv tool uninstall olympusagents` separately. |
| `olympus <role> set-model <id>` / `set-effort <value>` | Current role IDs: `kael`, `atlas`, `veyra`, `kovan`, `vera`, and `talos`; auto-detects or accepts scope/target | Writes the user override immediately and updates a managed installed OpenCode agent when applicable. Global setters require a safely resolved root and honor the shared lock and pending-recovery controls above. This is not a canonical source edit and has no dry-run flag. |
| `olympus config set-max-parallel N` | Global user configuration; `N` is an integer from 1 to 20 | Updates the prompt-level concurrency ceiling; default is 10. It does not control the native scheduler, combine separate root sessions into one quota, cancel active children, or update existing project installations implicitly. |
| `olympus config enable-extension ID` / `disable-extension ID` | Global OpenCode preferences for `engram` or `evospec` | Adds or removes one declarative permission contribution. Updates the managed global agent and manifest receipt together when installed. Extensions are opt-in and global-only; project installations do not inherit them. |
| `olympus config reset --scope global` | Global OpenCode preferences | Removes all model and effort overrides, the explicit orchestration preference, and enabled extensions, restoring Core inheritance. |
| `olympus config reset --models --scope global` | Global OpenCode preferences | Removes all model and effort overrides, including inactive historical entries. Preserves orchestration and extension preferences. |
| `olympus <role> reset-model --scope global` / `reset-effort --scope global` | One current role's global OpenCode preferences | Removes the selected field and validates the resulting model and effort together. An incompatible pair blocks the reset. |
| `olympus models list`, `olympus agents list` | Canonical source for models; agents list uses auto-detection or explicit scope/target | Read-only lists. `models list` is offline; `agents list` shows effective values and their sources. |
| `olympus models set-family <family> --opencode <id>` / `olympus agents set-model <role> [--family <family>] [--effort <value>]` (at least one option required) | Canonical checkout selected by `--source`, or this CLI's bundled source | Edits canonical model intent. `--dry-run` previews; omitting it executes the source edit. JSON output for these edits requires `--dry-run`. |
| `olympus config list` / `olympus config check` | List uses auto-detection or explicit scope/target; check reads the selected source and OpenCode harness | Both are read-only. List shows effective values, precedence, and paths; check compares renderer output without writing. |
| `olympus config apply --scope project\|global --harness opencode` | Project requires an absolute existing worktree `--target`; global forbids `--target` | Exactly one of `--dry-run` or `--execute` is required. Preview does not write target resources; execution applies the selected managed OpenCode configuration. |
| `olympus config recover` | No scope recovers a pending canonical source edit; project recovery requires `--scope project --target`; global recovery uses `--scope global --harness opencode` | Explicitly reconciles pending source edits, config applies, or coordinated user-settings updates and may change files. Use only for the matching pending operation. |
| `olympus status` | Defaults to project and requires `--target`; use `--scope global` without a target for global metadata | Read-only reported manifest/install metadata; it does not verify file integrity. |
| `olympus doctor` | Auto-detects or accepts explicit scope/target; project scope requires `--target`; `--harness opencode` is the supported harness | Checks configuration and managed installation; may update the per-user model catalog cache. It does not apply repairs or check provider access. |
| `olympus model refresh` | Shared per-user catalog cache | Explicitly downloads and validates the current Models.dev catalog independently of the package release. |
| `olympus completion powershell` / `olympus completion bash` | Current shell only: PowerShell 7 on Windows or Bash on Linux | Prints optional native registration code. Load it explicitly in the current shell; completion uses local CLI commands/options/choices only and does not inspect files, providers, networks, or configuration. No profile is edited. |

Each reset requires `--scope global`, even when you run it from a managed project.
OpenCode is the only supported harness and can be selected explicitly with `--harness opencode`.
Resets preserve project files and user-owned OpenCode data. After a reset, updates
can carry new Core defaults through to the inherited settings. Use `olympus config list --scope global`
to see effective values and their sources.

With a managed global installation, Olympus updates the affected agents and their
manifest receipts together with the preferences. If interrupted, use
`olympus config recover --scope global --harness opencode` before retrying. With no
managed installation, a reset only changes existing Olympus preferences. An
already-inherited setting is a no-op. Ordinary update and force repair preserve
explicit preferences.

For a project copy, first preview `olympus config apply --scope project --target <absolute-worktree-root> --harness opencode --dry-run`, then execute only when the proposed change is intended. Project `config list` labels the concurrency ceiling as `GLOBAL`. Project apply uses the shared global prompt-ceiling preference when rendering Kael; changing that preference alone does not rewrite existing project agents or sessions, so explicitly apply the intended project update. Project apply uses the current project inventory and installs no task slash commands.

To enable completion only in the current shell:

```powershell
olympus completion powershell | Out-String | Invoke-Expression
```

```bash
eval "$(olympus completion bash)"
```

PowerShell registration is for Windows PowerShell 7; Bash registration is for Linux Bash. To persist it, review and copy the emitted registration into a user-owned profile yourself (for example `$PROFILE` or `~/.bashrc`). Olympus never creates or edits shell profiles automatically.

The installed CLI and global OpenCode resources can have different applied
versions. `olympus version` reports the local CLI version; `olympus update` checks the latest published release. Neither is an integrity check. `olympus doctor --scope global` compares
the selected source with the resource manifest and files, reports version or
managed-resource mismatches, and makes no repairs. `olympus install` is the
resource-only install and refresh route and refuses a downgrade.

On Windows and Linux, `olympus install --force` explicitly requests a repair of the manifest-proven managed files. It may replace drifted content
only on paths whose ownership is verified; it does not adopt or overwrite
unowned files, remove unknown files, create backups, or authorize a downgrade.
User-owned/custom configuration, authentication, and permissions remain outside
the force scope. Linux same-version force repair also requires the exact manifest
commit identity and matching owned inventory; an unverifiable identity is blocked.
macOS is not supported.

An older installed CLI may not recognize `install --force`, or its CLI/global version
preflight may block an update. For a current-format global manifest, the
official latest-release bootstrap can bypass the installed CLI parser:

```powershell
& ([scriptblock]::Create((irm 'https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest/download/install-olympus.ps1'))) -Force
```

```sh
curl -fsSL https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest/download/install-olympus.sh | sh -s -- --force
```

Windows `-Force` implies update; Linux `--force` selects update and is not
combined with an exact-version positional tag or `--dry-run`. These bootstraps
select the latest eligible stable release and do not pin the product version;
use the exact-tag `install.ps1` instructions above when pinning is required.
Unsupported older inventories are not a CLI-manager migration target and are
not converted or adopted by these bootstraps. Preserve the manifest and
resources and seek maintainer guidance; do not use `--force` or manually delete
managed files.

When a normal update runs, it preserves the override file. If managed agents
have changed, it lists them and asks once: `y` permits the update, while `n`,
Enter, or non-interactive input preserve the changes and stop. `--force` is the
explicit alternative for drift on verified manifest-owned files; it does not
create a backup.

`olympus <agent> set-model` accepts a syntactically valid `provider/model-id`. Known models are validated against explicit tool-call and reasoning-effort data from [Models.dev](https://models.dev). Newer or custom IDs absent from the local catalog remain allowed, with a compatibility warning. Warnings are deduplicated per command.

#### 🎯 Optional OpenCode variant

OpenCode lists `persistent` for `openai/gpt-6.3-astra` and `openai/gpt-6.3-astra-fast`.
Olympus accepts this variant even when Models.dev lists efforts only up to `max`.
If the model ID is missing from the catalog, the usual unverified-model warning still applies.

For a role already using either model, opt in explicitly with `olympus kael set-effort persistent --scope global`
(replace `kael` with your role). This writes the selected role's override immediately.
Before switching to a model without this variant, choose a shared effort such as `high`.
Neither bundled profile selects `persistent` by default.

#### Catalog updates

Olympus keeps a per-user catalog cache (`models-dev-cache.json` alongside the global Olympus configuration, shared across projects). Doctor, install, and role model/effort setters attempt a refresh when the cache is missing, is at least 24 hours old, or lacks a model being validated. Only one automatic attempt is made per command. If Models.dev is unavailable or returns invalid data, the last valid cache is retained; when no valid cache exists, the bundled snapshot remains the offline fallback. Direct PowerShell verification reads the same cache without contacting the network. Explicit historical source diagnostics retain their own bundled catalog and do not refresh the cache.

To force a refresh without updating OlympusAgents:

```powershell
olympus model refresh
```

Doctor recommends this command only if models remain unrecognized. Set `OLYMPUS_DISABLE_MODELS_FETCH=1` in the process environment for deterministic offline operations (the explicit refresh command also respects it). Catalog updates never change the package version, user model assignments, or managed agent files. Olympus does not check credentials, subscriptions, quotas, or actual provider availability.

#### Reproducing a Models.dev catalog snapshot

Refresh from a saved raw `https://models.dev/api.json` payload; this recipe
does not make a network or provider request. Preserve the payload bytes as
`models.dev.raw.json` (do not open and re-save it in an editor), set the date
the payload was captured, then run this PowerShell-compatible Python recipe.
It derives provider/model IDs from the API mapping, retains the declared
reasoning/tool-call booleans, and records only explicitly listed `effort`
values; it does not infer defaults. Duplicate or malformed data fails before
the catalog is written. Snapshot lookup keys preserve Models.dev's upstream
spelling, including nested or special-character IDs; they are not CLI
assignment syntax. Empty IDs and control characters remain invalid.

```powershell
$raw = (Resolve-Path '.\models.dev.raw.json').Path
$catalog = 'olympus/core/models-dev.json'
$snapshotDate = '2026-12-27' # Set to the saved payload's capture date.
@'
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, f"duplicate JSON key: {key}"
        result[key] = value
    return result

raw_path, catalog_path, snapshot_date = sys.argv[1:4]
assert date.fromisoformat(snapshot_date).isoformat() == snapshot_date
raw = Path(raw_path).read_bytes()
providers = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
assert isinstance(providers, dict) and providers
models = {}
for provider_id, provider in sorted(providers.items()):
    assert isinstance(provider_id, str) and provider_id and isinstance(provider, dict)
    assert not any(ord(char) < 32 or 127 <= ord(char) <= 159 for char in provider_id)
    provider_models = provider.get("models")
    assert isinstance(provider_models, dict)
    for model_key, model in sorted(provider_models.items()):
        assert isinstance(model_key, str) and model_key and isinstance(model, dict)
        assert not any(ord(char) < 32 or 127 <= ord(char) <= 159 for char in model_key)
        assert model.get("id") == model_key
        reasoning, tool_call = model.get("reasoning"), model.get("tool_call")
        assert type(reasoning) is bool and type(tool_call) is bool
        options = model.get("reasoning_options", [])
        assert isinstance(options, list)
        effort_options = []
        for option in options:
            assert isinstance(option, dict) and isinstance(option.get("type"), str)
            if option["type"] == "effort":
                effort_options.append(option)
        assert len(effort_options) <= 1
        efforts = effort_options[0].get("values", []) if effort_options else []
        assert isinstance(efforts, list)
        assert all(isinstance(value, str) and value for value in efforts)
        assert len(efforts) == len(set(efforts))
        model_id = f"{provider_id}/{model_key}"
        assert model_id not in models
        models[model_id] = {
            "efforts": efforts, "reasoning": reasoning, "tool_call": tool_call,
        }

assert models
catalog = {
    "model_count": len(models),
    "models": dict(sorted(models.items())),
    "provider_count": len(providers),
    "schema_version": 1,
    "snapshot_date": snapshot_date,
    "source": "https://models.dev/api.json",
    "source_sha256": hashlib.sha256(raw).hexdigest(),
}
assert catalog["model_count"] == len(catalog["models"])
assert catalog["model_count"] == sum(len(provider["models"]) for provider in providers.values())
assert catalog["provider_count"] == len(providers)
assert len(catalog["source_sha256"]) == 64
Path(catalog_path).write_bytes(
    (json.dumps(catalog, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
)
print(f"models={catalog['model_count']} providers={catalog['provider_count']} sha256={catalog['source_sha256']}")
'@ | python -B - $raw $catalog $snapshotDate
```

Review the resulting `model_count`, `provider_count`, source hash, and complete
diff against the saved payload before accepting it:

```powershell
git diff --check -- olympus/core/models-dev.json
git diff --stat -- olympus/core/models-dev.json
git diff -- olympus/core/models-dev.json
```

Keep unknown/custom-model warnings and offline behavior. A newly absent model
may be treated as unknown; never replace an explicit capability or effort
declaration with an inferred default.

`olympus config list` shows effective model/effort values, precedence (**project override > global override > canonical defaults**), and absolute paths to each source. Scope-aware commands such as `agents list`, `config list`, and `doctor` select the managed OpenCode project at the current directory when one exists; otherwise they use global scope. Use `--scope project --target <absolute-worktree-root>` or `--scope global` to select explicitly. For example, `olympus doctor --scope project --target 'C:\Users\Ada Lovelace\source\Sample Project'` checks that project. Doctor validates JSON and declared model/effort values, checks managed installation state, and may refresh the model catalog cache. It never applies resource or configuration edits or checks provider access. For managed configuration changes, review `olympus config apply ... --dry-run` first, then use `--execute` only for the intended target; global execution is OpenCode-only. `olympus config recover` may change files and is only for reconciling the matching pending operation. See the [command scopes and effects](#command-scopes-and-effects) table before applying or recovering.

Public resource installation, refresh, and uninstall remain global/OpenCode-only. This does not remove project-scoped configuration: model overrides, `config list`/`check`/`apply`, matching `config recover`, `status`, and read-only `doctor` remain separate CLI operations for OpenCode. They do not install missing resources or turn project configuration into project installation. Existing local overrides are not automatically cleaned.

`--dry-run` may use temporary acquisition/cache locations but does not write global resources. The official engine resolves the global root; the current project is not the installation target.

## Installation safety

- Execute installers only from trusted official release sources or an explicitly trusted local checkout.
- Installation uses ownership manifests and managed-file hashes; unrelated user files are preserved, and conflicting or drifted managed resources are not silently overwritten.
- Uninstall removes only unchanged, manifest-owned resources. Review any ownership or drift error; do not bypass it.
- Windows `-VerifyOnly` and `olympus doctor --scope global` check global OpenCode resources without approving pending default-agent receipts; doctor may separately refresh the per-user catalog cache.
- Static installation does not establish runtime discovery on every OpenCode version. See the [platform limits](#requirements-and-platform-limits).

## Troubleshooting

- **`OLYMPUS_REQUIRES_POWERSHELL_7`** — install PowerShell 7 and make `pwsh` available on `PATH`.
- **Unknown selector / `PUBLIC_INSTALL_ROUTE_UNSUPPORTED`** — remove legacy selectors from install/uninstall and use the global OpenCode route.
- **`LATEST_RELEASE_MUTABLE`, `LATEST_RELEASE_NOT_PUBLISHED`, or `LATEST_RELEASE_METADATA_*`** — stop. Do not switch to a branch URL or retry through a different installer.
- **`LATEST_RELEASE_IDENTITY_MISMATCH` / `LAUNCHER_BOOTSTRAP_CONTRACT_MISSING`** — stop; downloaded tag contents did not satisfy the expected release contract.
- **Managed-file drift errors** — review user changes. Do not delete or overwrite files to force installation.
- **`GLOBAL_DEFAULT_AGENT_*`** — preserve the config and manifest; use the matching install/uninstall recovery operation. Do not invent a prior default or discard a receipt.
- **Entrypoint URL returns not found** — check the official [Releases page](https://github.com/Edulynch/OpenCode-OlympusAgents/releases); do not substitute a branch URL or older launcher.
