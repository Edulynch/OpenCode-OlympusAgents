# Set up global Codex advisors

[Overview](../../README.md#codex) · [Español](codex-es.md)

Use a terminal with OlympusAgents and Codex CLI. From a checkout, substitute
`python -B -m olympus` for `olympus`. Check the existing global Codex directory selected
by `CODEX_HOME` or the default `~/.codex` before applying changes.

## Install and check

```powershell
olympus codex install --global
olympus codex install --global --execute
olympus codex doctor --global --json
olympus codex profiles --global
```

Without `--execute`, each write operation previews its changes. Use `olympus profiles --codex-global`
to review changes in Studio. `doctor` checks the files, ownership, agent names and instruction budget.
Start a fresh session to verify activation. For an exact personal copy,
`doctor` reports `ownership=unmanaged` until you explicitly adopt it.

Olympus adds a delimited block to `AGENTS.md` and five TOML files under `agents/`. It preserves
instructions outside the block, other agent names and `config.toml`. The main thread owns decisions and checks the result.

## How work is assigned

After an update, check that `doctor` reports `matches_source=true` and
`delegation_policy=native_first`. Start a fresh session to load the guide.

Handle simple tasks directly. Use `explorer` to trace code, `default` for ordinary plans
and separate files per `worker` for parallel implementation. Try two independent test files
in a fresh session. Inspect the combined diff and run both tests. The client controls
permissions and availability.

Olympus advisors work read-only from evidence supplied by the coordinator. Reserve Atlas for
complex decisions, Vera for independent review and Talos for security. Request Kovan or Veyra
explicitly for a proposal. Follow the effective EvoSpec policy. A fresh advisor without tools
can assess the evidence under `INDEPENDENT_ADVISOR`. `INDEPENDENT_SESSION` requires a
separate session. OpenCode keeps its own workflow.

| Advisor | Assignment | Effort |
| --- | --- | --- |
| `codex-atlas` | Architecture, migrations and uncertain failures | `xhigh` |
| `codex-kovan` | Implementation and test proposals | `medium` |
| `codex-veyra` | Evidence and contracts | `low` |
| `codex-vera` | Independent final review | `high` |
| `codex-talos` | Defensive security diagnosis | `high` |

All five use `gpt-6-luna`. The main thread inherits its model and effort. Project instructions
and client limits still apply. When an advisor is unavailable, the coordinator should report
the missing check.

## Existing files, updates and removal

If you copied all five advisors and the complete experimental guide, preview
`olympus codex install --global --adopt --json`. All six files must match the source exactly,
allowing CRLF. Add `--execute` to register ownership and save the originals for uninstall.
Back up and reconcile differing files first. Unprefixed names and `scout.toml` can coexist.

```powershell
olympus codex update --global
olympus --source "D:/trusted/previous" codex rollback --global
olympus codex uninstall --global
```

Review each preview and add `--execute` to the selected command. Rollback requires the trusted
previous source with matching hashes. Keep `.olympus-codex.json`. Inspect local edits or a pending
lock before retrying. Uninstall removes the managed block and owned files and restores adopted
copies. Start a fresh session.
