# Olympus Core and harness adapters

**Olympus Core defines what Olympus means.** A harness adapter defines how a
runtime expresses that same Core. OpenCode is the only currently supported
Olympus runtime; adapter limits describe representation and evidence, never
weaken or redefine Core policy.

## Source layout

| Source | Owns |
|---|---|
| `olympus/roles/<role>.md` | One conceptual definition and responsibility boundary for each of the six canonical roles. Kael is the execution orchestrator; Atlas is a separate primary and direct read-only advisor. |
| `olympus/core/identities.toml` | The single canonical full display identity for each technical role ID; the renderer derives OpenCode descriptions and HUD labels from it. |
| Stable role IDs | `kael`, `atlas`, `veyra`, `kovan`, `vera`, and `talos` are the stable identifiers. Exact captions in OpenCode's native selector have not been verified. |
| `olympus/core/models.toml` | The only role → model family / reasoning effort map, adapter IDs and canonical effort catalogs. A family upgrade is one edit followed by rendering and qualification. |
| `olympus/policies/routing.md` and `orchestration.toml` | Specialist suppression, trivial fast path, direct-root ownership, adaptive parallelism, a default prompt ceiling of 10 direct children, and a configurable range of 1–20. |
| `olympus/policies/result-lifecycle.md` | Question barrier, completion barrier, original-result reconciliation, and no-blind-retry semantics. |
| `olympus/policies/authority.md` | Canonical ALLOW / ASK / DENY meaning. |
| `olympus/policies/maintenance-context.md` | Repository identity, contextual maintenance routing, goal-first execution, and the external-project ownership boundary. |
| `olympus/harnesses/capabilities.toml` | Per-adapter capability declarations (`SUPPORTED`, `ADAPTABLE`, `PARTIAL`, `GAP`, `NOT_NEEDED`). |
| `olympus/harnesses/opencode/` | OpenCode permission/frontmatter, native role-prompt representation, default config, Activity plugin sources, and the opt-in direct-shell deadline source. |

Adapter prompt files intentionally contain runtime-specific instructions, not
second canonical role or model definitions. Changes to Olympus meaning start in
Core; update the relevant adapter representation and qualifications without
copying or weakening Core policy.

## Render and check

Requires Python 3.11+ from the local standard library; no network or packages
are needed.

```powershell
python scripts/render_harnesses.py render --harness opencode
python scripts/render_harnesses.py check --harness opencode
python tests/harness-core/qualify.py
```

`render` is deterministic and idempotent. `check` is read-only: it compares
the current generated inventory and reports missing, changed, or obsolete
outputs without writing. `render` prunes obsolete regular files only in the
managed agent, command, Activity plugin, worktree-script, and shell-deadline
namespaces, only when their generated header contains the exact renderer
marker. Custom files, links, and files outside those namespaces are not pruned.
Run this workflow on source candidates, never on an installed profile.
**Edit Core/adapter source, not generated outputs**.

For detached candidate generation, `--output-root` relocates every managed
output while `--root` (or the script checkout by default) remains the source:

```powershell
python -B scripts/render_harnesses.py render --harness opencode --output-root D:\staging\olympus-candidate
python -B scripts/render_harnesses.py check --harness opencode --output-root D:\staging\olympus-candidate
```

Use an isolated, project-controlled staging directory that is not loaded by
OpenCode. The option rejects overlapping roots and known symlink, reparse-point,
and hardlink redirects, but path inspection cannot prove the directory is
inactive or prevent concurrent replacement; keep it operator-owned. `check`
remains read-only, and candidate files are not activated or installed.
`--output-root` applies only to `render` and `check`, not to `kael` or `primaries`.

## Inspect the offline Codex contract

OpenCode remains the default and the only supported global runtime. To inspect
the shared role mapping, select Codex explicitly and supply an isolated
output directory outside the source checkout.

```powershell
python -B scripts/render_harnesses.py render --harness codex --output-root D:\staging\olympus-candidate
python -B scripts/render_harnesses.py check --harness codex --output-root D:\staging\olympus-candidate
```

The renderer writes only `olympus-contracts/codex/contract.json` for this
selection. It contains canonical role intent, model identifiers, effort,
capacity and capability declarations. It cannot activate Codex, install
agents or apply a user profile. Never load this inventory as a client config.

Every declared adapter needs a complete capability table and a mapping
for every family. The renderer checks the shared role effort against the
selected model's declared levels before writing. Codex requires a catalog
entry. Existing OpenCode-only sources and custom OpenCode providers without
catalog entries still work. Runtime profile precedence remains unchanged.

Both selections may share a staging directory. Each checks and prunes only
its own namespaces. The Codex directory reserves immediate JSON files with
the renderer's ownership marker and adapter ID. An unmarked contract blocks
replacement. Keep the staging directory under exclusive control.

## Review a Codex task in an existing project

Use [Codex work](guide/codex.md#work) for explicit source files and human-reviewed patch proposals.
Only `work --run` starts a model turn. `login --execute` and `logout --execute` use a dedicated
native account directory. The temporary workspace contains the Core roles and a read-only profile.
The App Server binds a proposal to one Kovan child. Agents share the selected data, so advisory
reviews do not establish independent input. See the [offline qualification][scoped-work].

[scoped-work]: ../specs/009-shared-olympus-core-for-opencode-and-codex/work-410.md

## Preview the Experimental Codex team offline

Start with the [project walkthrough](guide/codex.md) or the [Spanish guide](guide/codex-es.md).
The [support decision](../specs/009-shared-olympus-core-for-opencode-and-codex/support-412.md)
covers each client. OpenCode remains the supported runtime.

Use a fresh disposable project outside this checkout. Save these **simulated**
host observations as `host.toml` outside the candidate. They demonstrate the
input format and do not establish account access, trust or runtime activation.

```toml
trusted_root = true
discovery = true
launch_dir = "."
project_doc_max_bytes = 32768

[models]
gpt-6-luna = ["low", "medium", "high"]
```

```powershell
$project = Join-Path ([IO.Path]::GetTempPath()) (New-Guid).Guid
$options = @("--harness", "codex", "--experimental-host", "host.toml", "--output-root", $project)
python -B scripts/render_harnesses.py render @options
python -B scripts/render_harnesses.py check @options
```

The explicit host file selects Experimental instead of the inventory above.
Review `AGENTS.md` for Kael and the five [custom agents](https://developers.openai.com/codex/subagents/)
under `.codex/agents/`. Kael inherits the session model. All specialists use
`gpt-6-luna`. Atlas and Kovan use medium effort, Veyra low, Vera and Talos high.
To test a proposed launch, append an optional table such as `[overrides.vera]`
with `model` and/or `model_reasoning_effort`. Any mismatch blocks the candidate.

The [instruction discovery](https://developers.openai.com/codex/guides/agents-md/)
check covers a trusted project launched at its root only. Supply the effective
project byte budget and confirm discovery, including the absence of external
name conflicts. Nested launches, root overrides, local client configuration,
extra agent TOMLs and insufficient budgets block this preview. A fallback
named `CODEX.md` also blocks rendering to avoid hiding its instructions. Use an empty
fixture where no existing fallback is needed. Check reports byte drift.
Render refuses to overwrite differing guides or agents. Use a new directory
after source changes.

This check reads supplied observations. It neither probes the client nor
enforces host permissions. Reconfirm availability, trust and actual loaded
instructions before any delegation. The project CLI below tracks installation separately.

### Kovan isolation for Experimental App Server hosts

The CLI and Studio still render the read-only profile. The Python adapter exposes an
opt-in Windows host API for a trusted disposable project. A normal Codex session does
not install a writer. OpenCode requires no changes.

1. Use the [renderer](../scripts/render_harnesses.py) with
   `experimental_outputs(root, host, mediated=True)` only for the isolated project.
   Register [kovan.TOOL](../olympus/harnesses/codex/kovan.py) on the existing App Server
   connection. Require V2 and dynamic tool inheritance. Do not enable either globally.
2. Create one `KovanGate` with a host-issued `Grant`, verified `Host`, original connection
   and a private, stable state directory. Put the worktree and state directory side by side
   under one private disposable parent. The host reserves the worktree under a shared
   `.olympus-writers-*` directory there so separate journals cannot dispatch competing edits.
   Keep the original directory and receipt for the life of the assignment.
   Bind the actual assignment, session, parent turn, spawn call and monotonic deadline.
   The host must rule out other write routes, MCP and recursive delegation independently.
3. Feed ordered native notifications to `observe`. On `item/tool/call`, use
   [kovan_windows.dispatch](../olympus/harnesses/codex/kovan_windows.py) with trusted absolute
   paths to the Windows Codex and standalone Python executables. The host requires pywin32
   and the pinned Codex build. It checks MXC readiness and the effective single-file permission
   profile before starting the fixed editor. Keep state and executable paths off the wire.
4. The host supplies `read` for fresh thread and permission evidence, `authorize` for the
   exact assignment and native consent, `stop` to pump cancellation events during execution
   and `verify` for an independent manifest comparison. Fail closed on missing evidence.
   Revoke on disconnect or lost authority. Keep processing events until terminal delivery.
5. Only after independent review and Kael's reconciliation may the host call `reconcile`.
   If delivery or shutdown is uncertain, preserve the lock and use `inspect_effect()` to compare
   the original file with the approved before and after digests. Matching bytes alone cannot
   prove which process wrote them or whether cleanup finished. Never retry an uncertain write.

The only operation changes one pre-approved flag in an existing `policy.json`. The file
must be compact UTF-8 JSON with one trailing LF, at most 4096 bytes, containing sections
of boolean flags. Names start with an ASCII letter and contain up to 64 letters, digits or
underscores. The grant pins the original and expected SHA-256 digests. No free-form paths,
commands or patches are accepted. The external editor owns the file handle. This API does
not confer direct filesystem access on Kovan or qualify general Codex support.

### Verify a Kovan proposal offline on Windows

The [qualification runner](../tests/harness-core/verify_work_windows.py) exercises the
[Codex adapter](../olympus/harnesses/codex/work_trial.py) in a private disposable directory.
It requires Windows x64, the pinned Codex CLI 0.179.0 with MXC, Git and an isolated Python
environment with pywin32 backed by a standalone Python installation. From the checkout,
run the following with that environment's interpreter.

```powershell
python -I -B tests/harness-core/verify_work_windows.py
```

The native App Server receives local, deterministic replies. Account data and consent are
synthetic. Only the assigned Kovan can propose a correction. The runner exercises two cases.

- **Known output.** The host fixes the file hashes and named Python checks before dispatch.
- **Independent checks.** The host selects one existing function and keeps the checks private.
  The responder reads the source and two public examples through Kovan's native tool call.
  It searches a small set of arithmetic expressions. The host has no reference patch or
  expected output hash. [Review](../olympus/harnesses/codex/work_review.py) binds consent
  to the actual patch, file bytes, assignment and original scope. The function must keep
  its signature and use only integer arithmetic with addition, subtraction and multiplication.

After both turns close and their usage receipts match, MXC runs the original checks, edits
a separate copy and checks it again. The editor alone can write the selected files. Each
Windows job must stop. Two different corrections can satisfy the same examples and 30
private cases. A correction that fits only the examples fails with `CHECK_FAILED` and
exports no patch. To run just the independent checks, use the following command.

```powershell
python -I -B tests/harness-core/verify_work_windows.py derive reverse sum overfit unbound derive_after derive_sealed
```

The full runner also exercises denial, a workspace switch and interrupted processes.
The host retains its own receipt outside the copy. [Recovery](../olympus/harnesses/codex/work_result.py)
compares the original selection, attempt, patch and evidence with that receipt. It can return a
verified patch for review. Incomplete work stays blocked. Recovery never runs another command.
The temporary evidence includes private code and is removed with the fixture.

This qualifies the offline execution path for these fixtures. It cannot measure how well
a live model diagnoses a bug or establish safety for arbitrary Python. The ordinary
`olympus codex work` command still produces advice or a patch for human review. It does
not enable the editor or keep a recovery journal.

### Check an operation before dispatch

Use the listing from the same trusted OpenCode installation and project.
In PowerShell, inspect whether Kael can find Kovan as a delegation target.

```powershell
$client = (opencode --version).Trim()
opencode debug agents --standalone |
    olympus opencode assess --client-version $client --role kael --effect delegate --to kovan --json
```

For registration alone, use `--role kovan --effect discover`. Omit `--json`
for a readable report. Olympus reads the listing on standard input, starts
no client and retains no catalog. Collect fresh evidence after a change
or on resume. The listing parser was checked with OpenCode 2.6.4 on Windows.
Other versions remain unverified until checked. A permission rule can
survive removal of a role. Missing and duplicate identities stop delegation.

| State | What it means |
| --- | --- |
| READY | Evidence covers the named check. Discovery alone confirms registration only. |
| LIMITED | A smaller operation is supported, such as a file preview or a configured rule. |
| BLOCKED | A missing prerequisite, a refusal or a role boundary stops this request. |
| UNVERIFIED | Required evidence is missing, ambiguous or unsupported. |

`opencode assess` exits zero only for READY. The listing cannot prove actual
execution, identity at dispatch, quota or permission to write. A configured
delegation rule therefore reaches at most LIMITED. Keep a denial final.

The Codex commands include the same fields under `capability` in JSON.
`codex doctor` checks managed files. `codex assess` checks one supplied
request and keeps its original decision and exit code. A successful
`codex work` preview leaves execution unverified. With explicit `--run`,
Olympus checks the temporary role files, source snapshot, project trust,
effective client settings, hooks and sandbox before the first turn.
The dispatch flag records a requested turn. Check the task result and usage
receipts separately. Unknown quota is `null` and a proposal never applies itself.

### Assess one native task offline

`olympus codex assess` evaluates a single request against a supplied observation file.
It never starts Codex, applies edits, enables tools or changes the installed profile.
Kael owns the task and delegates directly. Only Kovan can propose an edit or be designated
as its intended executor. The operator must establish effective permissions separately.

| Actor | Parent | Permitted effects | Largest reported tool set |
| --- | --- | --- | --- |
| Kael | user | `scope`, `delegate`, `read` | `read`, `delegate` |
| Atlas | Kael | `plan`, `read` | `read` |
| Veyra | Kael | `read` | `read` |
| Kovan | Kael | `read`, `propose`, `write` | `read`, `edit` |
| Vera | Kael | `review` of supplied material | none |
| Talos | Kael | `audit` of supplied material | none |

Use one exact relative `--context` file for non-editing effects. For `propose` and `write`,
use one `--file` or `--new`. The task and path must match the external file exactly.
The same source path, link, encoding and size restrictions as `work` apply.

#### Rehearse a proposal

From the checkout in PowerShell 7, create a disposable project and an external TOML file.
This simulation supplies the replacement locally. The JSON diff can contain source text.

```powershell
$lab = Join-Path ([IO.Path]::GetTempPath()) (New-Guid).Guid
$root = (New-Item -ItemType Directory -Path (Join-Path $lab "project")).FullName
$observations = Join-Path $lab "scope.toml"
"price + count" | Set-Content (Join-Path $root "total.txt") -Encoding utf8NoBOM
@"
trusted_root = '$root'
task = "Fix total"
actor = "kovan"
parent = "kael"
effect = "propose"
path = "total.txt"
mode = "assisted"
sandbox = "read-only"
approval = "on-request"
native = "allow"
inherited = []

[tools]
kael = ["delegate", "read"]
atlas = ["read"]
veyra = ["read"]
kovan = ["read"]
vera = []
talos = []

[[edits]]
file = "total.txt"
search = "price + count"
replace = "price * count"
"@ | Set-Content $observations -Encoding utf8NoBOM
python -B -m olympus codex assess --target "$root" --host "$observations" --task "Fix total" --file total.txt --json
```

Expect `decision=assisted`, a reviewable `proposal` and `write_granted=false`.
The source file still contains `price + count`. Optional `[[edits]]` are accepted only
for `propose` with `--json`. Conflicting, ambiguous or stale search text stops the proposal.

#### Interpret native evidence

Use trustworthy observations from the same task, including the effective parent sandbox,
approval policy, native decision and the effective tools of the actor and its parent.
Delegation without a named target requires all six inventories. An independent Kael
read can proceed to assessment without Kovan. Unverified inherited tools still block it.
The example is synthetic. Keep the file outside the project. Never infer missing
required observations from a role, prompt or disabled shell.

- `read` means a scoped reader and `edit` a scoped editor. List every route, including
  inherited tools in `inherited`. Extra routes, generic shell, unrestricted patch access,
  MCP, missing roles and conflicting inventories prevent an assisted result.
- `on-request` and `never` describe the approval policy. Neither grants an action.
  A separate native `allow` is required. `deny`, `pending` and `cancelled` stop immediately.
  Never reissue the same request through a different tool to avoid a refusal.
- For `write`, omit edits. Only `workspace-write` with Kovan's observed `edit` route can
  match the assisted convention. An operator must check restrictions for the exact file
  at execution time. The assessment leaves `write_granted=false` even on success.
- `exclusive` requires enforceable native identity and isolation for writes. This command
  cannot prove them. It refuses the write and suggests a separate `olympus codex work`
  preview if permitted. It never launches that workflow. A blocked decision exits nonzero.

This assessment leaves the read-only project profile, OpenCode and the separate #410
laboratory gates unchanged. It supplies no L3 or L4 evidence.

### Optional EvoSpec Direct executor

The Python adapter [direct.dispatch](../olympus/harnesses/codex/direct.py) supports one
[ordinary EvoSpec request](https://github.com/Edulynch/OpenCode-EvoSpec/issues/233) at a time.
It is for a native host that already has an authorized Kovan executor. The read-only project
profile does not supply one. The offline assessment above cannot be used as a grant.

```python
from olympus.harnesses.codex.direct import dispatch

status = dispatch(root, renderer, executor, "read", "status")
```

Pass the trusted absolute project root, the Olympus renderer and an executor supplied by the
host. The executor exposes its pinned `root`, native `actor` and `parent` (Kovan under Kael,
lowercase), and canonical `python` and `package` paths for the trusted EvoSpec installation.
Keep that object outside task data. The adapter checks the local Direct skill and runtime
binding before requesting authorization and again before invoking the returned continuation.

- `authorize(invocation)` must verify native identity, session, permissions and the exact immutable
  root, read/write effect, argument vector and UTF-8 input. Refuse if any check is unavailable.
  A denial, cancellation or pending approval returns no continuation.
- A grant is a one-shot callable with no arguments. At execution the host must recheck the
  binding and run the pinned EvoSpec CLI at the root in the same thread. Pass the fixed arguments
  without shell interpolation and feed `stdin` as bytes. Never look up an executable in the
  project, set thread variables or accept a permission field from the caller.
- Return the Direct result unchanged. Read the actual revision, select the exact Feature and
  follow EvoSpec's ordinary operation contract. Keep begin and report in one thread.
  The Core owns persistence and serializes changes. Reconcile stale state before a fresh request.
- Catch `Unavailable` to report a missing integration or authorization. Keep unrelated work
  available. Never retry automatically, switch to MCP, open Desktop or synthesize consent.

This port performs no scheduling and starts no process itself. A host must provide the native
capability. Fixture execution cannot establish native Kovan isolation or qualify the #410 pilot.

### Reversible Codex project CLI

From this checkout, replace the leading `olympus` in the following examples with
`python -B -m olympus` if your installed CLI lacks the adapter.
Use `olympus codex` to select the Experimental adapter explicitly. Existing
commands keep their OpenCode behavior. Choose a single Codex scope.
Use a **new trusted disposable project** for the classic `project_guide` mode.
Keep the target separate from the source and Codex home. Close the client and
keep the project under exclusive control. Use the simulated `host.toml` above
outside the project. Raw renderer previews have no installation record.

```powershell
$project = (New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) (New-Guid).Guid)).FullName
$hostFile = (Resolve-Path ./host.toml).Path
olympus codex install --target "$project" --host "$hostFile"
olympus codex install --target "$project" --host "$hostFile" --execute
olympus codex profiles --target "$project"
olympus codex doctor --target "$project" --host "$hostFile" --json
```

Install, update, rollback and uninstall preview by default. Inspect the reported
files, conflicts and settings before adding `--execute`. Profiles lists the sole
Experimental mapping offline. Doctor compares owned files to their recorded
hashes, the trusted source and supplied observations. It cannot verify loaded
agents, account entitlements or effective permissions. Both commands are read-only.

#### Default Kael in a project or Codex home

At a trusted project root, [choose one setup](guide/codex.md#kael). Preview with
`olympus codex install --default` or `olympus codex install --global --default` and repeat
with `--execute`. Start a fresh CLI thread with `codex`. The `default_kael` entrypoint uses
[native instructions](https://developers.openai.com/codex/guides/agents-md/) and
[custom agents](https://developers.openai.com/codex/subagents/). It keeps the current model
and leaves `config.toml` unchanged. It does not create a named `codex -p` configuration.

| Scope | Guide | Specialists | Direct check from the project root |
| --- | --- | --- | --- |
| Project | `AGENTS.md` | `.codex/agents/` | `olympus codex doctor --json` |
| Global | `$CODEX_HOME/AGENTS.md` | `$CODEX_HOME/agents/` | `olympus codex doctor --global --json` |

- The global target must already exist. Check the trusted absolute `CODEX_HOME`, or
  `~/.codex` when unset. Global lifecycle actions require `--global` every time.
  Global doctor checks the **current** project for conflicting agents and optional Direct.
  No other projects are enumerated. Run it again before using Kael in a different repository.
- Olympus owns one delimited block in UTF-8 `AGENTS.md` and records its hash in the selected
  root's manifest. Edits outside the block survive update, rollback and removal. Keep the
  delimiters and their line breaks intact. An override in the same layer, conflicting agent
  names, modified managed bytes or an oversized guide block setup. Resolve conflicts first.
- The offline checks cannot certify every configuration layer. Inspect more specific project
  instructions, personal agents, profiles and the effective instruction budget. Close Codex
  and keep both roots under exclusive control while changing profiles.
- On Codex CLI 0.179.0 for Windows, `codex debug prompt-input` can inspect a fresh prompt
  locally without sending a turn. Keep the output private. See the [isolated checks][default-checks].
  Global discovery is partial. Prompt inclusion does not prove specialist launch or enforcement.

[default-checks]: ../specs/010-default-kael-for-codex-cli/evidence.md

#### Existing projects and explicit activation

At a trusted Git root, preview `olympus codex install --kael-skill` and repeat with `--execute`.
The project skill can render directly from Core within a 32 KiB local ceiling. No client,
credentials or catalog are queried. Runtime discovery and Luna availability remain unverified.
Explicit host observations are optional here and still validated when supplied. The classic
guide, assessment and mediated experiments retain their separate requirements.

For a project with EvoSpec Direct, the native thread can read and record explicitly requested
ordinary progress before or after Kael coordination. Run `olympus codex doctor --json` and
`evospec doctor` first. This does not authorize a specialist, change the sandbox or start a model.
Kovan-only requests still require the [bound executor](#optional-evospec-direct-executor).


Use [`install --kael-skill`](guide/codex.md#kael) for a trusted repository with local instructions.
The `explicit_skill` mode writes `.agents/skills/kael/SKILL.md`, its `agents/openai.yaml`
[invocation policy](https://developers.openai.com/codex/skills/), five agent files and the
ownership record. Select `$kael` in a fresh native session at the project root. Local guides and
overrides retain their normal precedence. Nested launches are outside this check.

- Olympus leaves project guides, other skills, custom agents and project configuration untouched.
  It rejects unowned Kael directories, ambiguous skill names, conflicting agent names or paths,
  redirects and unknown project settings. Use a separate project if the checks fail.
- The supported configuration subset covers model, reasoning effort, personality, project guide
  budget, read-only or workspace-write sandbox, reviewed approval policies and enabled agent limits.
  The smaller supplied or local guide budget also bounds the rendered skill as a precaution.
- Preflight checks for an overlapping Olympus manifest or lock without reading personal settings.
  Check for personal or system naming conflicts in the
  native skill list. Discovery and a prompt reference do not prove execution.
- Reinstalling the same profile is idempotent. Updates, rollback and removal infer the mode.
  To switch modes, review and uninstall the managed profile first. Never delete foreign guides.

To change versions, point to trusted source checkouts containing the Codex renderer.
Keep the previous checkout. Rollback requires an exact match to all previous
SHA-256 digests and consumes that one-step history. Remove a first install with
uninstall. Both sources and host observations must be trusted.

```powershell
olympus --source "$newCheckout" codex update --target "$project" --host "$hostFile"
olympus --source "$newCheckout" codex update --target "$project" --host "$hostFile" --execute
olympus --source "$oldCheckout" codex rollback --target "$project" --host "$hostFile"
olympus --source "$oldCheckout" codex rollback --target "$project" --host "$hostFile" --execute
olympus codex uninstall --target "$project"
olympus codex uninstall --target "$project" --execute
```

The project-local `.olympus-codex.json` records ownership, hashes and created
directories. It detects drift within a trusted project and is not a signature.
In the classic guide mode, existing instructions, extra agents or project configuration block setup.
There is no TOML merge or force option. Preserve edits separately and resolve
conflicts before retrying. Uninstall removes only intact owned files and empty
directories it created. Credentials, providers, MCP and OpenCode settings are
outside the write set.

Caught publication failures reverse completed changes. A process crash or
failed reversal can leave `.olympus-codex.lock`. Stop and inspect the affected
project against its original snapshot. Automatic crash recovery is unsupported.
No command starts a model.

### Optional Codex evidence from Engram and EvoSpec

The `routes` object distinguishes a native `codex` session, offline project setup
and the isolated `olympus codex work` proposal path. Desktop is optional.
`doctor` and `integrations` retain the existing `integrations` object for supplied
snapshots. Both add `evospec_direct` for a separate installation of
[EvoSpec Direct](https://github.com/Edulynch/OpenCode-EvoSpec).
These commands inspect local files without launching a client, importing
EvoSpec, connecting to MCP or changing the project.

| JSON field under `evospec_direct` | Evidence |
| --- | --- |
| `snapshot` | Same value as `integrations.evospec`. A missing snapshot says nothing about local files. |
| `handoff` | Skill doctor only. `native_thread` identifies a local route, subject to runtime checks. |
| `installation` | `files_match` means the schema 2 manifest and skill digest match. |
| `runtime_binding` | `matches_supplied_paths`, `stale` or `unknown` without matching files and both paths. |
| `kovan_configured_shell` | `disabled` for an intact managed agent that disables its shell, otherwise `unknown`. |
| `skill_discovery`, `effective_shell`, `execution` | Each is `reported_yes`, `reported_no` or `unknown`. |

Without a Direct manifest, `installation` is `absent` or `unmanaged` if the skill exists alone.
A different transport yields `other_transport`. A missing or changed registered skill yields
`drifted`. Unsafe paths and malformed manifests yield `unverified`.

For `doctor` only, you can append this optional table to your external `--host` TOML.
This example is simulated. Use the canonical absolute paths to the interpreter and
package directory of the Direct installation. Provide both paths or omit both.
Omit unobserved flags. Keep this table out of the standalone renderer input.

```toml
[direct]
python = "D:/example/python.exe"
package = "D:/example/site-packages/evospec"
skill_discovered = true
shell_enabled = false
executed = false
```

Olympus compares the project identity and supplied paths with the manifest binding.
It never opens the supplied runtime paths. A match cannot establish trust, current
permissions or a successful command. If stale, check the project copy and the
EvoSpec runtime before reviewing a refresh in EvoSpec. Olympus never repairs Direct.

#### Reviewed snapshots

Standalone use needs neither integration. The Experimental CLI accepts
**reviewed offline evidence**. An operator can supply either section below,
both, or neither. It does not install plugins, scan personal stores, discover
servers or grant agents additional tools.

| Source | Supported offline | Disabled |
| --- | --- | --- |
| Engram | One reviewed memory summary and reference | Live search, capture, save and session hooks |
| EvoSpec | A feature ID, revision and reported status | Live continuity, approvals, acceptance and transitions |

Create a small UTF-8 TOML file outside the trusted disposable project. Use its
absolute project path with forward slashes and a candidate ID from the work
being reviewed. This example uses simulated observations. Supply only material
you have reviewed for disclosure. Never paste a database, raw session, token
or server configuration. Omit any section that is unnecessary.

```toml
project = "D:/staging/demo"
candidate = "demo-01"
inherited_mcp = []

[engram]
recipients = ["kael"]
reference = "note-12"
summary = "Keep generated files separate from user configuration."

[evospec]
recipients = ["kael", "veyra"]
feature = "009"
revision = 20
status = "OPEN"
```

```powershell
$project = "D:/staging/demo"
$inputArgs = @("--target", $project, "--candidate", "demo-01", "--evidence", "./evidence.toml")
olympus codex integrations @inputArgs --json
olympus codex integrations @inputArgs --read engram --recipient kael --json
olympus codex integrations @inputArgs --read evospec --recipient veyra --json
olympus codex doctor @inputArgs --host ./host.toml --json
```

The first command checks availability. Doctor also checks the installed project.
Only an explicit read prints the selected item as untrusted data. Review that
output before handing it to an agent. Recipients constrain these handoffs,
without authenticating users or enforcing filesystem permissions. Neither the
candidate label nor the snapshot proves freshness or approval.

Kael selects the minimum evidence needed. Atlas and Kovan may receive scoped
planning or implementation context. Veyra can inspect a file and then receive
workflow status for the same assignment. No role-wide denial or per-turn
suppression flag is assumed. Vera receives only independent final review inputs
and Talos only supplied diagnostic evidence. All roles retain the isolation
rules below. No implicit role access or automatic writes follow from a read.

A supplied snapshot must declare zero inherited MCP routes. Unknown or nonempty
access blocks inspection. This declaration cannot verify the actual host.
Future live checks require separate authorization, verified project isolation,
an effective per-role tool inventory and proof of read-only behavior.
Until then both live paths remain disabled.

To stop supplying a snapshot, omit its section or the file. The CLI never persists
its contents. Uninstall leaves the caller-owned file and EvoSpec Direct untouched.

### Experimental isolation and pilot gates

**Offline only.** [Codex custom agents](https://developers.openai.com/codex/subagents/)
inherit the parent sandbox, approval policy, provider and MCP access.
The parent must contain every route, including file edits, network, skills and
inherited tools. Check actual effective capabilities after managed overrides.
Every specialist file disables shell, apps, plugins, memories, permission requests,
bundled skills and automatic skill instructions. These switches reduce exposure.
They cannot establish effective isolation or disable every custom skill.

| Role | Maximum allowed in the read-only fixture | Must block |
| --- | --- | --- |
| Kael | Supplied evidence, scoped reads and authorized direct children | Shell, edits and unverified delegation |
| Atlas | Scoped reads and advice | Effects or child launches |
| Veyra | Scoped evidence reads | Effects or child launches |
| Kovan | Scoped reads only | Writes, execution and children |
| Vera | Supplied final candidate and evidence only | Self-review, discovery and effects |
| Talos | Supplied trust-boundary evidence only | Discovery, testing and effects |

All rows require zero MCP routes. Kael has no child-file restrictions. Its
parent controls must be checked separately. Neither a role prompt nor a tool
name proves containment. The offline classifier uses normalized logical targets
and synthetic capabilities. A scoped read means the host already proved the
resolved target, including link boundaries and user prohibitions. The classifier
does not resolve paths, intercept calls or grant access.

| Gate | Status | Evidence or blocker |
| --- | --- | --- |
| Child configuration | PASS | Parsed all five TOMLs and verified reductions offline |
| Consent and prohibition handling | PASS | Synthetic allow, single native ask, refusal, cancellation and missing controls |
| Lifecycle and original results | PASS | Synthetic identity, ownership, capacity and reconciliation traces |
| Effective isolation | PARTIAL | Supported reductions rendered, actual tools and inherited controls unobserved |
| Native read-only pilot | BLOCKED | Requires the entry checks below and separate authorization |
| Writable pilot | BLOCKED | No demonstrated Kovan-only write boundary |

Before #410, record the exact client and provider, disposable trusted root,
clean baseline, effective read-only sandbox, approval routing, data boundaries,
zero external effects, verified tool inventory and host-enforced single child
depth. Verify the loaded guide and five named Luna pins, account availability,
thread capacity, original result delivery and stop conditions. Obtain explicit
pilot scope and budget. Stop on any missing proof. A later writable pilot also
requires demonstrated denial of all mutation routes for Kael and non-writers,
plus host-enforced Kovan scope, protected paths and independent review.

The [host thread cap](https://developers.openai.com/codex/config-reference/)
excludes the primary. A terminal child frees an activity slot but can retain
an open thread. Missing results retain ownership. Only reconciled evidence
releases a writer. Replay synthetic cases from the source root with
`python -B -m unittest discover -s tests/harness-core -p "test_renderer*.py"`.
No replay starts agents or retries work.

## Generated outputs

| Adapter | Managed/generated outputs |
|---|---|
| OpenCode | The six canonical `.opencode/agents/<role>.md` files, the two files under `.opencode/plugins/olympus-activity/`, `.opencode/scripts/worktree-setup.ps1`, `.opencode/scripts/olympus-shell-deadline/index.ts`, `opencode.jsonc` |
| Shared contract presentation | `docs/HARNESS-CAPABILITIES.md` |

The current OpenCode output contract contains 11 runtime outputs: six role
agents, two Activity plugin files, the worktree setup and shell-deadline scripts,
and `opencode.jsonc`. The renderer publishes the capability matrix separately.
Verify the generated inventory with the read-only
`python -B scripts/render_harnesses.py check --harness opencode`; renderer
output membership is not itself an installer ownership declaration. Staged
renderer outputs and manifest-owned installation resources are distinct
inventories. A custom agent, skill, plugin or command in a consumer project
is not an Olympus resource merely because it lives under `.opencode`.
Olympus provides no task slash commands.

### Optional direct native shell deadline

`.opencode/scripts/olympus-shell-deadline/index.ts` is a generated, inert
project artifact. The renderer and public global installer do not register or
activate it, and the canonical root `opencode.jsonc` is unchanged. To activate
it, an operator must both register it in that project's local OpenCode config
with `enabled: true` and create a worktree-local consent file named
`olympus-shell-deadline.json` in the directory printed by
`git rev-parse --absolute-git-dir`. The file must be a regular JSON file of at
most 4 KiB containing exactly:

```json
{
  "version": 1,
  "enabled": true,
  "projectRoot": "<canonical physical Git worktree root>"
}
```

The runtime canonicalizes filesystem paths and checks the declared root against
both `context.location.project.directory` and Git's actual worktree root.
Windows path comparison is case-insensitive after filesystem canonicalization.
The Git administrative directory is worktree-specific, so a linked worktree
needs its own marker; inherited plugin registration or options alone do not
enroll it. A copied marker naming another physical root, malformed or
unsupported data, non-Git locations, and subdirectory/foreign-root mismatches
leave the hook inactive. These setup problems produce a target-specific
diagnostic and do not deny project startup. The plugin does not treat merged
plugin options, agent names, task/session IDs, prompt text, environment
variables, user-global configuration, or project/repository IDs as consent.
A disabled or unconfigured plugin registers no hook.

Enrollment and budget options are evaluated during plugin setup, not watched
on each shell invocation. Changing or removing the marker alone is not a
guarantee that a running service has changed policy. Apply consent or budget
changes only at an idle configuration boundary: complete outstanding work,
then explicitly reload the OpenCode locations (V2 `POST /api/location/reload`)
or start a fresh isolated service, and verify the intended worktree behavior
before resuming. The V2 reload rebuilds all loaded locations and cancels
pending permission requests and forms, so do not invoke it automatically
during a mission. It is not a C4 cancellation or recovery mechanism for
existing jobs. Native qualification covers idle reload with child consent
removed and restored while retaining the parent's enrollment; live reload
with running jobs, daemon handoff and restart recovery are outside this gate.

For an enrolled physical worktree, the plugin applies project-wide to every
eligible direct native `shell` execution; there is no per-agent bypass. An
omitted timeout receives the default **120,000 ms**. The `defaultTimeoutMs` and
`maxTimeoutMs` registration options must be positive safe integers; the maximum
defaults to **1,800,000 ms**, cannot exceed **86,400,000 ms**, and must be at
least the default. Valid operator-selected finite budgets are preserved. An
explicit shell timeout must also be a positive safe integer no greater than
that maximum. Zero (the native unlimited value), fractions, malformed values,
and over-budget requests are rejected rather than clamped. Other valid shell
inputs are preserved while `background` is set to `true`.

This changes direct-call return behavior: native shell may return a background
job handle before the command finishes, and OpenCode remains responsible for
the timeout result and normal result reconciliation. Only hook events explicitly
marked as direct (`codemode: false`) are changed; Code Mode and unmarked events
are refused, and Code Mode is not covered by this qualification. There is no
service allowlist, unlimited setting, or long-running command exemption.
Genuinely unbounded services must remain unopted-in and be managed explicitly
outside this hook; otherwise use the finite operator budget. The hook does not
grant shell permission, approve an ASK, bypass DENY, or turn shell into a
filesystem sandbox. Native qualification distinguishes normal, timeout, allow,
deny, and scripted ASK/rejection outcomes; scripted rejection is not interactive
user consent. A native timeout outcome is not a general process-tree
termination guarantee.

### Core-to-prompt synchronization

The renderer synchronizes the canonical role roster, display identities, and
per-role model identifiers/effort into OpenCode role metadata; it also injects
the Core `max_children` value and derived parallelism guidance into prompts.
Kael's prompt receives the canonical maintenance-context policy, Mission
Readiness, initial mission authority, execution blocker dispositions, TFR and
coding behavior. Kovan's prompt receives coding behavior plus the ownership
classes and `RENDER_GENERATED_OUTPUTS` contract. The renderer derives Kovan's
exact managed-edit DENYs from the built-in output inventory and appends them
after the project extension ALLOWs; OpenCode uses the last matching rule. A
native path rule cannot determine whether the shared `opencode.jsonc` name is
user-owned or installed, so that direct-edit boundary remains contractual in
addition to the native ASK for eligible project config.

The renderer does not semantically translate every Core policy. Operational
instructions in the prompts—including authority and result-lifecycle/routing
behavior not covered by those explicit substitutions—must be kept manually in
sync with Core. A rendered prompt or a `SUPPORTED` status is not proof that
OpenCode enforces every instruction.

Public bootstrap install/update/uninstall supports **global OpenCode only**,
without project/harness menus or CWD target selection. In the uv distribution
(v0.16.1 onward), installed `olympus install/update/uninstall` commands manage only
manifest-owned OpenCode resources; `uv tool install`/`uninstall` operate on the
CLI package only. The CLI package and resources share one canonical product
version but are applied independently; `doctor` can report a mismatch without
repairing it. Public Fast Install selects the uv distribution only when the
selected immutable release is v0.16.1 or later. Kael is
selected through a reversible root `default_agent` receipt. Project-scoped
OpenCode configuration, model overrides, apply/recovery, status, and read-only
doctor are separate CLI operations; managed installation ownership is
manifest/hash based and `VerifyOnly` remains read-only. See
[installation](INSTALLATION.md) for current command scopes and effects.

## Current managed installation contract

The public installer manages global OpenCode only. Current project-scoped
configuration, model overrides, apply/recovery, status, and read-only doctor
are separate CLI operations; they do not install a project. Current manifests
use `schema_version=1`, explicit scope, and hash-own only declared resources.
An existing current-format project manifest requires `scope=project`,
`installed_harnesses=["opencode"]`, nonempty `installed_version` and
`installed_from_commit`, and the current 11-path managed inventory (six
agents, two Activity files, two generated scripts, and `opencode.jsonc`). A current
global manifest requires `scope=global`, exactly OpenCode,
`installed_version=local` or a release tag, nonempty `installed_from_commit`,
and a valid `default_agent_receipt`.

When an existing user-owned global config passes the permission guard, the eight
base resources (six agents and two Activity files) are
managed and the config itself remains unowned; its
`default_agent` field is reconciled using the receipt while preserving other
bytes. If neither config file exists, Olympus creates a managed config and
manages nine resources. The global manifest excludes the generated worktree
setup and shell-deadline scripts. There are no current task-command files.
Do not infer from the current inventory that an arbitrary older manifest can be
migrated or adopted. Role consolidation supports only the exact v0.16.5
inventory with recorded ownership and hashes; it preserves user configuration
and unrelated resources, and retries reconciliation after interruption without
restoring retired files. Global-installer and CLI fixtures cover the exact
inventory, preservation, drift refusal, and interrupted retry; they do not
establish live OpenCode behavior. Other unsupported or incomplete manifests
remain fail-closed. Preserve manifests and resource state; do not manually
restore, delete, or adopt files, and do not use `--force` to bypass ownership
checks. Read-only `olympus doctor` explains the reported state; it does not
migrate or repair it.
The documented
[v0.15.5 CLI transition](INSTALLATION.md#one-time-linux-cli-transition-from-v0155)
changes CLI managers side by side; it does not migrate resource manifests and
requires no v0.11.1-or-older CLI release. For an unsupported resource inventory,
use the matching release to remove an unsupported older installation. Preserve
files and receipts; never force or manually delete managed files.

An existing `opencode.json` or `opencode.jsonc` must have a valid ordered V2
`permissions` array with an effective `external_directory * ASK` or `DENY`
fallback. Unsafe, malformed, or ambiguous config blocks before writes; Olympus
does not patch or replace a user-owned config to bypass the guard.
`VerifyOnly` remains read-only; updates and uninstall preserve user changes,
drift, and unowned files. Unsupported or incomplete formats fail closed without
conversion, adoption, or deletion. No other project is scanned or modified.

The default-agent receipt records actual prior field presence/value and
reconciles `pending_set`, `committed`, and `pending_uninstall` under the existing
writer lock. Conflicts fail closed; `VerifyOnly` never writes or approves
pending state. This protects the field lifecycle, not an all-resource
transaction. See [installation](INSTALLATION.md#ownership-of-the-global-default-agent)
for the operator contract.

### Historical global-install and runtime evidence

The v0.4.0 validation tag introduced the earlier global installer foundation;
release validation failed because release-facing documentation contradicted
the integrated state, and no GitHub Release was created. The v0.4.1 validation
tag also failed because documentation described that version as upcoming; no
GitHub Release was created. Both are immutable historical validation attempts.
The corrective v0.4 line established stable release documentation. These
historical facts do not describe current public routes.

OpenCode V2.0.26 global discovery was observed on isolated Windows with the
v0.4.6 installer: 15 resources, read-only `VerifyOnly`, loader active, 12/12
then-current agents plus two controls, and configuration-level Kael selection.
The then-current nine-role candidate was not included; no model-backed conversation
or universal runtime compatibility is implied.

**Permission precedence limit:** V2 resolves the **last matching rule**, not
the narrowest resource. A global-user specific `external_directory DENY`
followed by a project `external_directory * ASK` can therefore resolve to ASK;
this existing project-configuration behavior was **not** introduced or fixed
by the agent-level rules change in PR #121. Conversely, a later path-specific
DENY remains effective and Olympus agents do not append their own wildcard ASK
over it. User-configured exceptions may still permit deliberate external
access. `policies.tool.use` hard-deny is a separate mechanism. Shell execution
has host authority and is not a filesystem sandbox. Static fixture tests cover
both orderings, global-only ASK versus specific DENY, user-config preservation,
and failure/ownership cases; they do **not** establish a live native global-only
permission prompt or denial. Native global-only qualification remains required
before making a blanket runtime security claim. An optional
`tests/global-installer/native-permission-api-smoke.ps1` probes the isolated V2
server permission API: it records native ASK, replies programmatically with
`reject`, and checks automatic specific DENY **without interactive dialogs**.
The default invocation checks permission-engine behavior only; the Windows CI
workflow supplies `-NativeToolRead` and also triggers an actual OpenCode `read`
against synthetic external sentinels with a local deterministic model fixture.
That native tool-read check has observed a denied read and no sentinel-content
exposure under its isolated settings, **not** a human-observed rejection,
an interactive TUI prompt, or a general alternative-tool/shell sandbox claim.
See the official
[V2 permissions](https://opencode.ai/docs/permissions/) and
[server permission API](https://opencode.ai/docs/api) references.

OpenCode's official config docs confirm global agents under
`~/.config/opencode/agents/`, `OPENCODE_CONFIG_DIR` as a custom config directory,
and later project-local config/`.opencode` sources taking precedence.
The [current Olympus profile](INSTALLATION.md#isolated-opencode-profile) selects
its own configuration directory for the child process. An ordinary `opencode`
launch retains the original user configuration.

The published Markdown capability matrix applies only to OpenCode.
V2.0.26 qualification established agent registration and configuration-level
Kael selection on that dated v0.4.6 installation, **not** a model-backed
conversation, universal V2 compatibility, or behavior of that then-current
nine-role candidate. The current six-role candidate still needs its own runtime
evidence. The current installer selects global Kael through the reversible
receipt described above; existing sessions and project preferences are not
replaced. No interactive keybind or live permission-UI behavior is inferred
from static evidence.

A historical OpenCode V2.0.20 A/B investigation returned an empty roster. The
older diagnostic used `?directory=...` rather than `location[directory]`,
and did not establish agent-plugin activation completion. The earlier cause
remains undiagnosed; its early snapshots do not override the newer V2.0.26
acceptance. Preserve that history in [Issue #7](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/7).
The long-running `tests/global-runtime/qualify.ps1` remains a diagnostic,
not the support-state gate; it does not yet require the plugin-ready signal.
No Unix global install/runtime or live model-prompt smoke is qualified here.

Global uninstall is available only for manifest/hash-verified resources. It
leaves parent directories, base harness configuration, and project-local state
untouched.

Current static qualification entry points:

```powershell
# Automated global path/ownership/verify/update/uninstall fixtures.
pwsh -NoProfile -File ./tests/global-installer/qualify.ps1

# Historical standalone OpenCode diagnostic (not the V2.0.26 acceptance gate).
pwsh -NoProfile -File ./tests/global-runtime/qualify.ps1
```

The legacy global runtime qualifier remains outside the unified RUNTIME
profile. Its older empty-roster observation did not wait for verified plugin
activation and must not be treated as a current rejection of the V2.0.26
supported-state evidence.

The OpenCode adapter represents Kael, normal specialists, native ASK,
hard DENY, Activity HUD, models, permissions, and installer-managed resources
through the mechanisms and evidence limits in the [capability table](#capability-evidence).
Contextual Olympus maintenance uses the same Kael workflow; the current
six-role roster requires its own runtime evidence. The OpenCode adapter does not
register any MCP server. MCP is optional user/host configuration: Olympus does
not require an MCP CLI on `PATH`, install Serena, or manage the user's MCP
settings. If a user or host separately makes Serena tools available, the
canonical Olympus configuration keeps read-only symbol-navigation grants for
Veyra and Kovan; Kael has a role-specific `serena_*` DENY because the minimal
global permission source has no Serena default denial. These conditional grants
are not a Serena prerequisite or a guarantee against host-level MCP failures.
Global discovery is separately qualified above for isolated Windows V2.0.26;
no model-backed prompt is implied.

### Kael and Atlas native permission boundaries

Kael inherits native `read`, `glob`, `grep` and `list` permissions. An
agent-level wildcard grant could override more specific project or user
restrictions. The external-directory ASK stays in the shared configuration.
Use the tools the host exposes, including Read for directories where available.
Kael still denies shell, execute, edit, write, LSP, web search and web fetch.
All six roles deny the alternate `apply_patch` action. Kovan keeps scoped native edits.
Atlas is a separate read-only primary and advisor. Its metadata permits scoped
repository reads and denies shell and execute without a consent prompt.
Its role does not authorize
mutation, Git writes, tests, delegation, or acceptance. Exact native selector
captions have not been verified; use the stable role IDs. Atlas does not spawn
children.

Native ASK is the consent point, not prior approval or a sandbox. Shell retains
host authority and is not an OS sandbox. Effective access still depends on
shared, project, user, and host/system permission rules. Static source and
renderer checks describe configured rules only; they do not establish tool
execution, permission UI or decisions, or user/account state.

**Historical Issue #177 qualification (OpenCode V2.3.2; 2026-11-22).** Nox's
independent isolated run of `pwsh -NoProfile -File ./tests/authority/qualify.ps1 -QualificationSlice Runtime` reported `AUTH14_OPENCODE_EFFECTIVE_RULES PASS` and
fixture cleanup PASS; this evaluated loaded rules only (Kael edit DENY, shell
DENY except the exact root probe, Serena 6/6 DENY, ten named specialists ALLOW
and unlisted DENY, inherited external-directory ASK without a Kael-local
override, and Kovan ordinary edit ALLOW/project-plugin ASK/Activity DENY), not
tool execution.
**USER_REPORTED:** the renderer changed one managed Kael output, left 17
unchanged, and `HARNESS_RENDER_CHECK: PASS` (18 managed); in a separate
disposable Windows project, the TUI showed Veyra start and finish the read-only
“Leer primer encabezado README” task before Kael reported the line-1 heading
`# Prueba aislada del issue 177` and said no file was modified. This is one
delegation/completion/answer observation—not independent filesystem-integrity
evidence, a denied-action attempt, ASK UI/decision evidence, an observed root
shell probe, or fresh global-scope evidence.

## OpenCode 2.4.0 role tool boundaries

The canonical role metadata denies `automation_*` and `browser`, each on
resource `*`, for Kael, Atlas, Kovan, Nox, Vera, and Veyra. Helios,
Talos, and Thales already deny every action on every resource in their role
metadata; they need no duplicate tool-specific rules. OpenCode V2.4.0 maps a
namespace/tool pair to its effective `namespace_tool` permission ID, so
`automation_*` covers `automation_create`, `automation_list`,
`automation_pause`, `automation_resume`, and `automation_delete`, including
Code Mode calls through those tools. The browser tool uses the `browser` action
([OpenCode browser documentation](https://opencode.ai/docs/tools#browser)).

These are Olympus role-level native denials only. They do not disable a user's
manual `/automation` command, block browser use by other agents, or edit root,
user, or profile permissions. The Authority source/matcher checks evaluate
both routes with last-matching-rule semantics; the isolated runtime check
requires each of the nine expected Olympus IDs exactly once, permits additional
OpenCode built-ins, and reports each protected action's effective decision.
Static source checks and isolated fixtures are not evidence of the native
permission UI, human approval/rejection, or an arbitrary user's effective
profile.

**OpenCode V2.4.0 evidence (2026-11-23).** The bundled Windows CLI was first
run at clean source commit `08e328264bbf6f3e66f90d8c6f3d47a210075168`:
all three baseline invocations exited 0.

- Before the role-metadata edits, `tests/authority/qualify.ps1
  -QualificationSlice Runtime` passed `AUTH14_OPENCODE_EFFECTIVE_RULES`.
  This baseline checked existing Kael/Kovan effective rules, not uniqueness
  of all 11 Olympus IDs or the new automation/browser denials.
- `tests/global-installer/native-permission-api-smoke.ps1 -NativeToolRead`
  observed an ASK case rejected programmatically through the API, automatic
  specific DENY, and a denied fixture read with no sentinel exposure. This was
  not an interactive permission UI or human decision.
- `tests/worktree-activation/native-smoke.ps1` exited 0 after validating two
  native worktrees, their valid manifests, and `default_agent=kael`; it did not
  validate the full role roster or permission UI.

After the source edits, Authority Runtime ran on a disposable, freshly rendered
candidate and exited 0 with `AUTH14_OPENCODE_EFFECTIVE_RULES PASS` and owned
fixture cleanup PASS. It found all 11 Olympus IDs exactly once, plus seven
additional IDs, and effective DENY for all 66 checks (the five listed
`automation_*` actions and `browser` across the 11 roles). Existing Kael
shell/edit/root-only probe/named-subagent assertions and Kovan permission
assertions also passed. `/api/integration` verified response shape and
directory only; it did not establish plugin activation/readiness.

Optional direct Code Mode/catalog visibility (including blank-profile checks)
and browser Desktop invocation were **NOT RUN** and are not required for closure.
No runtime tool-catalog/availability or browser-UI assertion is made. The
effective DENY results are permission-rule evidence only; they do not establish
that a protected action was invoked or blocked at the tool boundary, or that a
tool is absent from the runtime catalog. Native permission UI and human decisions
were not observed and remain evidence limits, not closure gates. Interactive HUD
evidence is limited to the
user-reported Windows observation below; it does not qualify OpenCode 2.4 runtime
compatibility. Parent/child report delivery has only the separate partial
observation recorded below. Docker, real installation, credentials, and
user-global automation/browser settings were not touched. The deterministic
local fake provider was not repurposed, and absence of a Desktop run is not a
product failure finding. The HUD candidate keeps a direct child visible while
its session is running or while the optional reactive root-tree job list reports
supported active work owned by that child's represented tree. Static source and
Node-test evidence remains distinct from the bounded visual observation.
Preserve authentication and user-global automation/browser settings.

The read-only `python -B scripts/render_harnesses.py check --harness opencode`
historically exited 1: exactly these six tracked generated agents were stale:
`.opencode/agents/{kael,kovan,nox,orin,vera,veyra}.md`. No other generated
output mismatch was reported. **USER_REPORTED:** a subsequent manual
`python -B scripts/render_harnesses.py render --harness opencode` reported
`HARNESS_RENDER: PASS (opencode; wrote 6 changed output(s), 12 unchanged)`,
then `python -B scripts/render_harnesses.py check --harness opencode` reported
`HARNESS_RENDER_CHECK: PASS (opencode; 18 managed output(s); read-only)`.
This records the supplied transcript, not an independent rerun or an
unreported exit code. That pass predates the current canonical HUD edits and is
not current renderer evidence.

**USER_REPORTED — later manual renderer synchronization after the final HUD
source change.** `python -B scripts/render_harnesses.py render --harness opencode`
reported `HARNESS_RENDER: PASS (opencode; wrote 2 changed output(s), 16 unchanged)`,
followed by
`python -B scripts/render_harnesses.py check --harness opencode` reporting
`HARNESS_RENDER_CHECK: PASS (opencode; 18 managed output(s); read-only)`. This
supplied transcript, not an independent rerun or a separately supplied exit
code, supersedes the earlier stale-output note for that historical candidate
only. It does not qualify the current six-role renderer inventory.

**USER_REPORTED — separate manual TUI trace; exact runtime version not
supplied.** A screenshot showed the Activity HUD `1 active` with `Nox — The
Tester` and task `Validar documentación en segundo plano`, plus the native
footer `1 subagent`. Kael said Nox's session had started in that frame, but the
shell-job launch was not yet confirmed. This is a partial visual observation;
it does not show either the HUD or native subagents view during the critical
interval when a shell job was active and the child idle. Later pasted output
from the same conversation said `Nox finished`; Kael reported that Nox ran
`python -B scripts/check_docs.py` in a native background job and received the
final report, and the checker printed PASS after 102 Markdown files with six
historical attachments excluded. Nox's transcript identifies two distinct
background shell jobs: it reports the native launch and terminal notification
for the original, and a terminal notification for the accidental duplicate;
both reportedly printed the same PASS output and finished. Thus exactly-once
execution was historically recorded **FAILED** for this trace. This job
attribution and Kael's receipt of the Nox report are user-supplied transcript
evidence, not independently verified from raw tool results. Neither job's
terminal command exit code or raw tool result was supplied, so exit status
remains unknown; no cause for the duplicate is inferred. The conversation
summary reports no jobs/results pending, and Nox reports the same tracked-path
status before and after; that does not establish byte-for-byte integrity. This
trace does not establish the exact OpenCode version and is not a check performed
by this documentation task.

**USER_REPORTED — later before-change Windows TUI captures; exact version not
shown.** Both captures initially show Nox as `Running`. After Nox yields with
the original background job, the root first receives a `Nox finished` notice
containing only the launch ID; in the following same-root view, the Olympus HUD
is absent while native Subagents still lists Nox without `Running`. Later, the
original shell completes with `HUD_PROBE_END`, and Nox's report correlates the
original shell ID `sh_20e5075be001YhNYEPUanLgJym`. A second `Nox finished`
notice is the child's resumption result, not evidence of a second shell launch.
The root's final account says one job and no relaunch; the native shell exit
value was not exposed, and the native pane later showed no active subagents.
These captures motivate retaining the idle child row while its original native
work remains active. They do **not** show a Shell running pane in the critical
frame, establish the exact OpenCode version, or expose a native shell exit
code. At that point the candidate UI had not yet been rerun; these before-change
captures do not qualify its behavior. The earlier two reported duplicate events
remain historical; their relation to these captures and their causality are
unconfirmed.

**USER_REPORTED — post-change Windows TUI visual check PASS for this one
scenario only; exact OpenCode version not shown.** Four screenshots from the
exact worktree show one probe sequence. After
the first `Nox finished` progress/yield notice, while the root remained pending
on the original shell job, the same root frame shows the Olympus HUD `1 active`
Nox row and a native active Subagents row for Nox without a `Running` label. A
companion child frame shows one Background shell command,
`Start-Sleep -Seconds 45; Write-Output 'HUD_PROBE_END'; exit 0`, and a progress
report with the original job ID. After the second child notice, a later root
frame shows the terminal report for that original job with `HUD_PROBE_END`; the
root reports no active task work and the HUD no longer shows Nox. The repeated
progress report is for the same ID, not a second shell call. This one scenario
supports the row remaining visible while the yielded child has pending work and
clearing after completion. The screenshots do not show a Shell pane while the
job is running or a separate native Subagents pane at the final frame; no exact
runtime version or native shell exit is shown. The command's `exit 0` text is
not an observed shell exit status. This does not establish a general fix for
earlier duplicate events or broader runtime compatibility.

## Capability evidence

Each row separates adapter representation, the evidence that supports the
recorded status, and the material limit on that evidence. Static checks establish
source/renderer contracts, not live model behavior. Runtime observations below
are limited to their stated OpenCode version, platform, and scenario.

| Capability ID | Mechanism | Evidence | Material limit |
|---|---|---|---|
| `ROOT_ORCHESTRATOR` | Canonical Kael role is rendered with OpenCode primary-agent metadata and selected as the root default agent. | Core/config assertions in [`tests/harness-core/qualify.py`](../tests/harness-core/qualify.py); Windows OpenCode V2.0.26 selection in [the historical record](#historical-global-install-and-runtime-evidence) and V2.3.0 selection in [the compatibility record](#opencode-23-subagent-compatibility). | Agent registration and selection do not establish model compliance or a correct response. |
| `CUSTOM_SPECIALISTS` | Renderer requires metadata and a prompt for every canonical role; OpenCode exposes the named agent definitions. | Renderer/roster checks in [`tests/harness-core/qualify.py`](../tests/harness-core/qualify.py); isolated Windows OpenCode V2.3.0 observed 11 Olympus IDs among 18 effective IDs in [the recorded case](#opencode-23-subagent-compatibility). | The additional host IDs were present; roster presence does not establish that every specialist can be delegated successfully. |
| `PER_ROLE_MODEL` | Canonical role-to-family mappings render an OpenCode model identifier into each role's metadata. | [`models.toml`](../olympus/core/models.toml) and deterministic per-role checks in [`tests/harness-core/qualify.py`](../tests/harness-core/qualify.py). | No general provider access, model availability, or live per-role model selection is established. |
| `PER_ROLE_REASONING` | Canonical effort values render as OpenCode `#variant` metadata for each role. | [`models.toml`](../olympus/core/models.toml) and deterministic per-role metadata checks in [`tests/harness-core/qualify.py`](../tests/harness-core/qualify.py). | A rendered variant does not establish that a provider supports or honors it. |
| `MULTI_AGENT` | Kael's instructions use OpenCode native direct child sessions; Olympus does not supply a separate scheduler. | Two concurrent direct Nox children were observed on Windows OpenCode V2.3.0 in [the dated case](#dated-follow-up-2026-11-14). | This scoped observation is not universal evidence for execution, fan-out, cancellation, or service availability. |
| `BOUNDED_PARALLELISM` | Core defaults `max_children` to 10 and permits a configured range of 1–20; the renderer supplies Kael's prompt ceiling. | [`orchestration.toml`](../olympus/policies/orchestration.toml), the range checks in [`test_cli.py`](../tests/harness-core/test_cli.py), and rendered-value checks in [`test_renderer.py`](../tests/harness-core/test_renderer.py); two concurrent direct children were observed in [the V2.3.0 case](#dated-follow-up-2026-11-14). | The ceiling is prompt guidance, not scheduler enforcement, a cross-root quota, or an OS mutex; the dated observation did not test the configured ceiling. |
| `QUESTION_CENTRALIZATION` | Core result-lifecycle policy and Kael's adapter describe routing user questions through the root orchestrator. | [Canonical result-lifecycle policy](../olympus/policies/result-lifecycle.md) and the [qualification limits](DEVELOPMENT.md#question-barrier). | A live question race has not been demonstrated; source guidance is not runtime enforcement. |
| `COMPLETION_BARRIER` | Core result-lifecycle policy and Kael's adapter require original child results to be reconciled before completion. | The policy and the pending-child observation in [the V2.3.0 case](#dated-follow-up-2026-11-14). | The dated case does not establish behavior for every child crash or cancellation. |
| `RESULT_DELIVERY` | OpenCode provides native child-result reports; Kael's prompt consumes the original child result. | A partial report followed by a terminal report from the same child was observed on Windows OpenCode V2.3.0 in [the dated case](#dated-follow-up-2026-11-14). | One observed delivery path is not a universal native delivery guarantee. |
| `RESULT_RECONCILIATION` | Core result-lifecycle policy and Kael's prompt retain the original child and prohibit blind retry on missing output. | [Documented Issue #1 ordering](DEVELOPMENT.md#result-correlation-safety-issue-1). | The intermittent trigger was not reproduced; there is no exactly-once runtime enforcement. |
| `ALLOW` | Core task authority is combined with the effective native OpenCode permission rule for the exact operation. | Native metadata and effective-rule assertions in [`tests/authority/qualify.ps1`](../tests/authority/qualify.ps1). | Configuration and fixture evidence are not blanket live API or permission-UI proof for arbitrary operations. |
| `ASK` | An applicable native OpenCode ASK rule requests permission; Core instructions require an exact scoped attempt and separate reporting of permission observation. | Native configuration checks and the isolated [permission API smoke](../tests/global-installer/native-permission-api-smoke.ps1), which programmatically rejects its ASK case. | Programmatic rejection is not human approval, interactive TUI visibility, or evidence that a notice appeared to a user. |
| `DENY` | Native rules refuse the exact operation, while Core DENY remains a non-elevatable policy boundary. | Effective-rule assertions in [`tests/authority/qualify.ps1`](../tests/authority/qualify.ps1) and the specific automatic-denial case in the isolated [permission API smoke](../tests/global-installer/native-permission-api-smoke.ps1). | This is not general shell/filesystem isolation; shell retains host authority and the fixtures do not establish a universal sandbox. |
| `CONTEXTUAL_OLYMPUS_MAINTENANCE` | The renderer transcludes canonical maintenance policy into Kael's prompt, which routes by target identity and task intent. | Static [`maintenance-scope` qualification](../tests/maintenance-scope/qualify.py) and the [canonical policy](../olympus/policies/maintenance-context.md). | Static coverage does not establish live, universal routing behavior. |
| `ACTIVITY_VISIBILITY` | The passive Activity plugin reads native session status and, when available, the reactive root-tree job list to show a direct child while its session or supported child-tree work is active. | Plugin source and the Node [presentation test](../tests/activity-hud/activity.test.mjs), [qualification](../tests/activity-hud/qualify.ps1), and user-reported before/after captures above. | Static/source evidence does not establish TUI rendering. The before-change captures show the HUD missing while native Subagents listed an idle child; the post-change captures show one Windows scenario where the row remained during a yielded child’s pending job and cleared after completion. The screenshots do not show a Shell pane while running, an exact runtime version, or the native shell exit status; this is not broader runtime qualification. |
| `GLOBAL_RUNTIME_DISCOVERY` | Isolated OpenCode configuration/data paths are used to check global agent discovery separately from renderer output or file placement. | Historical Windows OpenCode V2.0.26/v0.4.6 evidence found 12 then-current agents and two controls; current-team Windows V2.3.0 (#143) observed 11 Olympus IDs among 18 in [the recorded case](#opencode-23-subagent-compatibility); the V2.3.2 candidate report observed 11 expected IDs, with uniqueness unverified ([#180 evidence](../specs/001-portable-olympus-cli/evidence/issue-180-first-use.md)). | Evidence is limited to recorded Windows versions and isolated paths; it does not establish Unix global install/runtime, model execution, or universal public-install discovery. |

### OpenCode 2.3 subagent compatibility

OpenCode's stable [v2.3.0 release notes](https://github.com/anomalyco/opencode/releases/tag/v2.3.0)
(published 2026-11-13) state that subagents always run in the background, return
their session ID immediately, and report results when idle; a report can remain
partial while the child has its own background work pending. The Olympus prompt
source now expresses this lifecycle without assuming a background input field.

| Surface | State | Evidence and limit |
|---|---|---|
| Native child lifecycle | **ADAPT** | The adaptation is in `olympus/harnesses/opencode/agent-prompts/kael.md`; its instructions are not runtime enforcement. The earlier maintainer-reported Esc smoke below remains separate from the dated concurrent case. |
| Code Mode | **NOT_APPLICABLE** | No consumer or changed-result parser was found in the inspected Olympus adapter/role sources; Kovan's prompt and metadata also forbid `execute`. This is not a host-wide claim about Code Mode. |
| MCP OAuth / localhost | **NO_CHANGE** | The adapter does not register or manage MCP; optional host Serena access remains read-only. No authentication or provider access was tested. |
| MCP events | **NOT_APPLICABLE** | No Olympus consumer was found. |
| TUI plugin surface | **NO_CHANGE** | `olympus/harnesses/opencode/tui.tsx` uses `@opencode/plugin/tui`, `Plugin.define`, `context.ui.slot` at `session.composer.top`, and `context.data.session.list/status`; this is not a server tool-hook or fork API. See the [CLI plugin documentation](https://opencode.ai/docs/build/plugins/cli). |
| `ToolContext.signal`, `session.fork`, `execute.before`, exported `Tool` | **NOT_APPLICABLE** | No consumer was found in the inspected Olympus sources. |
| Existing permission configuration | **NO_CHANGE** | Role metadata plus `olympus/harnesses/opencode/config.jsonc` / `global-permissions.jsonc` remain in place; static hard-deny assertions are in `tests/harness-core/qualify.py`. Native permission UI and decision were **NOT_OBSERVABLE**; no live ASK/DENY qualification is claimed. |
| Interactive HUD | **DEFER** | A reactive source slot is not visual runtime evidence. HUD visibility at low TUI verbosity remains unverified; no default or plugin change was made. |
| Windows shell handoff / interruption survival | **DEFER** | This is runtime-controlled and Olympus has no replacement daemon. No handoff-survival test was performed. |
| Windows worktree setup | **NO_CHANGE** | `olympus/harnesses/opencode/worktree-setup.ps1` retains its Windows gate; it does not establish shell handoff or interruption survival. |
| Case-only rename | **NO_CHANGE** | No Olympus consumer was found; the helper in `olympus/harnesses/opencode/worktree-setup.ps1` creates paths or refuses existing ones rather than renaming. OS case-only rename behavior was not retested. |

This is a scoped compatibility assessment, not a blanket PASS or runtime
qualification.

The following candidate-checkout report is dated evidence for that recorded
checkout and its checks; it does not qualify the current runtime.

The maintainer regenerated `.opencode/agents/kael.md` in the source checkout;
the subsequent read-only OpenCode renderer check matched all 15 managed outputs.
A disposable candidate clone had previously used
HEAD `1a8e4c360c40d6f104f1792d2ab1c86a03f8e970` plus six current overlays:
`render --harness all` changed 1 output (27 unchanged), and the all-harness
read-only renderer check passed all 28 outputs. Focused gates passed
individually: safe-root
Harness Core, external-work ownership (static only), Codex static,
bootstrap-source validation, adaptive concurrency, completion gates, model
migration, preflight, question barrier, result reconciliation, role purity,
routing constraints, trivial fast path, contextual maintenance, and structured
task output. The Harness Core `WinError 2` was reproduced with the default
Python alias under the isolated profile: `sys.executable` pointed to a
nonexistent WindowsApps path beneath the fixture `USERPROFILE`, so
`subprocess.run` could not launch the renderer. Harness Core passed
`--safe-root-read-only` with the local Python 3.13 executable; no product code
change was made. Bootstrap-source validation first lacked `$TEMP\opencode`,
then passed after that fixture directory was created. The original FAST output
remains unavailable beyond its truncated report; the earlier pre-push report
recorded 10 passing tests and one optional pre-commit skip. Subsequently, one
new aggregate FAST run on the synchronized source checkout passed all 16 gates
(`FAIL=0`, `NOT RUN=0`). Its pre-push suite again passed 10 tests, with the
optional pre-commit test skipped because that tool was not installed.

The isolated Public-fixture smoke used the installed OpenCode v2.3.0 CLI.
`debug paths`, `debug config --standalone`, and `debug agents --standalone`
returned exit 0; all 10 runtime paths and all 3 config paths stayed within the
fixture, including its project config. The effective response had 18 unique
IDs: all 11 expected Olympus IDs appeared exactly once, no `aegis` appeared,
and seven additional IDs were present (`build`, `compaction`, `explore`,
`general`, `plan`, `summary`, `title`). Observed config facts were
`kael.mode=primary` and fixture `default_agent=kael`. This confirms expected-ID
presence and those config facts, not an exact 11-entry effective roster.
That isolated CLI smoke did not exercise delegation, cancellation, HUD, or
model-backed interaction. Separately, a native delegated validation session
launched FAST as one background shell job and returned its terminal result.
The parent observed the launch acknowledgement and final child report in that
first run; no matching intermediate notification was collected then.

A subsequent controlled smoke used the existing global CLI unittest suite as
real background work, without repeating FAST or adding sleeps. The parent
received a native `state="running"` partial report, retained the original child
and shell-job identities, and later received the same child's terminal report:
14 tests passed, no skips were reported, and the test sandbox was removed.
The maintainer confirmed pressing Esc while the child was active, interrupting
the parent's response, and then continuing. That UI action is user-reported
external/manual evidence, not the tester's or parent's direct UI observation.
No equivalent job was relaunched.

The tracked-change path lists matched before and after the smoke. Exact
before/after file contents were not captured, so byte-for-byte source
preservation was not established; an already-dirty worktree was not treated as
a test failure or proof of corruption. Interactive HUD and shell
handoff/interruption survival were not tested. Native permission UI and
permission decisions were NOT_OBSERVABLE. These scoped results are not a global
#142 compatibility claim.

### Dated follow-up (2026-11-14)

The test source checkout was clean at HEAD
`d154a4ecb7d40b7e5a246316997c5bf75d4c6638` before and after this native case.
The installed local CLI reported `opencode v2.3.0`;
`opencode api get /api/info` reported server version `2.3.0` at
`2026-11-14T04:07:56.0491244Z`. The official
[v2.3.0 release](https://github.com/anomalyco/opencode/releases/tag/v2.3.0)
was published 2026-11-13, and the public
[@opencode/cli latest registry entry](https://registry.npmjs.org/@opencode%2fcli/latest)
reported `2.3.0`. GitHub's generic `/releases/latest` pointed to legacy v1.19.5
and was not used as V2 version authority. These are dated version observations,
not binary-signature verification, an upgrade, or a claim that v2.3.0 remains
the latest stable 2.x; recheck stable 2.x before any future runtime execution.

For the new native concurrency case, Kael launched two direct Nox children
together and received both launch acknowledgements before either terminal
result; a separate static Veyra assessment supplied the used-surface matrix. The parent kept
the original child/job identities while A was pending; B's failure report
arrived before A's final result, and the parent retained A's pending state
until that same child completed. There was no parent polling, sleep, or
relaunch. A ran
`python -B -m unittest discover -s tests/harness-core -p test_global_cli.py -v`
as one offline background shell job. Its initial report was still running;
the same child later completed with exit 0, 14 tests passed, and no skips. Its
task-local temporary directory was removed after subprocesses ended. The
process-local temporary environment did not alter HOME, USERPROFILE, or auth.

B's original foreground stimulus was
`python -B -c "import sys; print('OA142_EXPECTED_CHILD_COMMAND_FAILURE'); sys.exit(7)"`.
It printed the marker once and requested child exit 7, but the native tool
returned exit 1. That original check failed its exact exit-code expectation;
it does not establish a product bug or native-session crash. Only after all original
results were terminal, one corrected calibration captured PowerShell's
`$LASTEXITCODE`, emitted `OA142_NATIVE_EXIT=7`, and returned tool exit 7. That
calibration passed as an expected child-command failure only; it was not
another concurrency run and A was not rerun. The original failure remains part
of the record.

**Disposable PowerShell calibration only; this intentionally exits that
process with 7. Do not paste it into the maintainer's interactive parent shell.**

```powershell
$ErrorActionPreference = 'Stop'; python -B -c "import sys; print('OA142_EXPECTED_CHILD_COMMAND_FAILURE'); sys.exit(7)"; $nativeExit = $LASTEXITCODE; Write-Output "OA142_NATIVE_EXIT=$nativeExit"; exit $nativeExit
```

This case establishes the observed partial/final result correlation and
handling of the concurrent failed report only for these actors. It does not
prove forced-session crash/cancellation behavior, HUD visibility, Windows
shell-handoff survival, or native permission UI/approval; the earlier Esc
action remains separately identified above as maintainer-reported evidence.

**Decision and reversal boundary:** retain the already-merged minimal native
lifecycle adaptation; this evidence indicates no further production change.
The deferred and not-applicable surfaces prevent a global compatibility
claim. If a proven regression later requires reversal, separately authorize a
normal workflow to revert only lifecycle delta
`3af6d38e8f44da62b53c1e713ac65f533696f588` (canonical Kael source, its matching
generated output, focused assertions, and documentation). Preserve the
independent Git-environment fix
`26140336fb6d6ba98251dd804fb94d230c4b0da0`, PRs #149/#150, and user-config
ownership. No reversal or broader renderer/global-write authority is implied
here.

