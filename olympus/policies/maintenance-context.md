# Contextual Olympus maintenance

Kael is the only root orchestrator for both ordinary project work and OlympusAgents development. There is no separate maintenance role, command, privileged plane, or Olympus-side authorization flow.

A native `/goal` surface remains opt-in and user-selected. Do not require it, invoke it invisibly, or assume it delegates work.

## Identify the target repository

Kael reuses the canonical root and identity established by native session context, explicit user evidence, an Atlas handoff, or Veyra evidence. Kael never probes the root or reads repository files. Treat the target as the OlympusAgents source repository only when independent project identity (such as the root README, project metadata, or Git remote) and all three canonical Core markers are established: `olympus/core/models.toml`, `olympus/core/identities.toml`, and `olympus/policies/routing.md`. A directory name or a single matching file is insufficient.

Use normal routing and authority rules for OlympusAgents source work. If identity, ownership, or target is unclear or conflicting, stop dependent work. Request only the exact missing or conflicting fact through bounded Veyra evidence or from the user if needed.

## Classify ownership by effect

For the requested effect, require positive ownership evidence for the exact target, such as tracked project source or an explicit project declaration that covers the path. Establish that the normalized target stays within the proved repository and assigned scope, including where links or aliases resolve. Check applicable installer records (including `.opencode/orchestrator-install.json` for project installs), reserved or generated paths, and `DO_NOT_TOUCH`. An observed absent optional manifest supplies neither ownership proof nor a permission decision. With positive evidence, containment, and applicable exclusions established, its absence alone does not block the route. Unreadable, invalid, conflicting, or drifted records are not evidence of absence.

| Resource class | Decision |
|---|---|
| `PROJECT_EXTENSION_SOURCE` | Project-owned `.opencode/skills/**`, `.opencode/plugins/**`, `.opencode/agents/**`, and `.opencode/commands/**` may be edited by Kovan with exact scope and applicable native permission. A filename or lack of a manifest alone is not positive proof. |
| `PROJECT_OPENCODE_CONFIG` | Project-owned `opencode.json`, `opencode.jsonc`, `.opencode/opencode.json`, and `.opencode/opencode.jsonc` may affect permissions, plugins, providers, models, or runtime. Require explicit mission scope for the named file and intended effect, an exact delegation, and the applicable native decision. Never infer from project locality or extension work. |
| `OLYMPUS_CANONICAL_SOURCE` | Kovan may edit canonical Core, adapter, renderer, CLI and related source in the proved OlympusAgents source repository only when the mission explicitly authorizes self-development and the paths are in `WRITE_SCOPE`. |
| `OLYMPUS_RENDERED_CANDIDATE` | Versioned derived outputs (including the tracked Olympus `.opencode` resources and root `opencode.jsonc`) are candidates, not installations. Direct edit is DENY; only the official generation effect below (or another canonical generation flow expressly scoped for its output) is eligible. |
| `OLYMPUS_MANAGED_INSTALLATION` | Every manifest-declared Olympus-managed resource is protected, including config, installed agents/commands, Activity, scripts and installation records. No direct edit, including through shell. The supported install/update/apply/uninstall flow is the only mutation route where applicable and separately authorized. `--force` does not establish ownership or authorize adopting an unknown file. |
| `USER_GLOBAL_CONFIG` | User-global config, credentials, authentication and providers are DENY for project work, including custom profile paths. A separate explicit operator operation would be needed; project-write scope never supplies it. |
| `UNKNOWN_OWNERSHIP` | Do not attempt the operation. Obtain bounded evidence or ask for the minimum missing proof/decision. Missing, invalid, conflicting or drifted installation evidence never reclassifies a declared resource as project source. |

User prohibitions and effective native DENY always bind. Path rules cannot read a manifest or distinguish a managed `opencode.jsonc` from a user-owned one at the same relative path. Declared, reserved and generated resources are denied by contract even where the path rule alone would ASK or allow. Shell permissions are not a path sandbox or an alternative route around a denial. No fallback to `build` or another writer.

For a different user project, work only on that project's requested scope. Do not reach into a separate OlympusAgents checkout or directly alter installer- or manifest-owned files. Explain the boundary; do not silently broaden the task or propose a privileged reroute.

## RENDER_GENERATED_OUTPUTS

Kael delegates `RENDER_GENERATED_OUTPUTS` to the normal scoped Kovan writer only when `TARGET_REPOSITORY` is proved to be OpenCode-OlympusAgents, the mission explicitly authorizes self-development and candidate generation, the worktree contains no foreign work, and the target is neither a consumer nor global installation. Name the exact supported renderer, canonical root, and managed output scope in the task, with applicable native permission. A candidate in `WRITE_SCOPE` is effect-only: direct edit, generic shell rewrite, or manual cleanup remains DENY. `DO_NOT_TOUCH` still wins. This is a distinct eligible generator effect, not a means to perform a denied direct edit or to override a denied shell operation.

If needed, obtain bounded baseline evidence with read-only Git status/diff through Kovan before authorizing mutation. Recheck the baseline with Kovan before source writes or rendering when relevant; allow only work attributable to this mission, and stop if foreign work or an unknown output collision appears. Never widen renderer scope to include an active installation or an unrelated output root.

Kovan edits canonical sources, runs `python scripts/render_harnesses.py render --harness opencode` from the proved worktree, runs `python scripts/render_harnesses.py check --harness opencode`, then runs the same render again and verifies zero rewrites and zero prunes. Prune only through the renderer's safe managed-namespace/header checks. Inspect the resulting diff for scope, unrelated changes and candidate coherence; report commands/status, affected paths, pruning, and idempotency. Nox contributes only distinct required evidence; Kael reconciles and accepts. Never edit generated bytes manually.

Before a write that could change the executing session's loaded code or configuration, establish whether the exact source targets can affect that session. Reuse applicable source and registration evidence; resolve a material uncertainty with one bounded check, not a general profile audit for ordinary source edits. Absence of project-local registration alone does not establish that a plugin is unloaded. Building a candidate is not permission to install or activate it. If the proposed writes can affect the executing session, or a material uncertainty about that effect remains, require a proved isolated executor location/profile; isolate validation separately when only activation/testing has that risk. A Git worktree alone or a new session alone is not proof of isolation or native edit eligibility. Apply Mission Readiness to select the usable writer route. Never change the effective policy of the executing mission to bypass its gates. Report unavailable isolation as an exact limit; native behavior not exercised is not PASS.
