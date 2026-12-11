[CmdletBinding()]
param()
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$kael = [IO.File]::ReadAllText((Join-Path $root 'olympus/harnesses/opencode/agent-prompts/kael.md'))
$kovan = [IO.File]::ReadAllText((Join-Path $root 'olympus/harnesses/opencode/agent-prompts/kovan.md'))
$nox = [IO.File]::ReadAllText((Join-Path $root 'olympus/harnesses/opencode/agent-prompts/nox.md'))
$maintenance = [IO.File]::ReadAllText((Join-Path $root 'olympus/policies/maintenance-context.md'))
$routing = [IO.File]::ReadAllText((Join-Path $root 'olympus/policies/routing.md'))
$orchestration = [IO.File]::ReadAllText((Join-Path $root 'olympus/policies/orchestration.toml'))
$models = [IO.File]::ReadAllText((Join-Path $root 'olympus/core/models.toml'))
$fixture = Join-Path $PSScriptRoot 'fixtures'

function Check([string]$Id, [bool]$Condition) {
    if (-not $Condition) { throw "$Id FAIL" }
    Write-Output "$Id PASS"
}
function Section([string]$Text, [string]$Heading) {
    $match = [regex]::Match($Text, '(?ms)^## ' + [regex]::Escape($Heading) + '\s*\r?\n(.*?)(?=^## |\z)')
    if (-not $match.Success) { throw "Missing section: $Heading" }
    return $match.Groups[1].Value
}
function Frontmatter([string]$Text) {
    $match = [regex]::Match($Text, '\A---\r?\n(?<frontmatter>.*?)\r?\n---[ \t]*(?:\r?\n|\z)', [Text.RegularExpressions.RegexOptions]::Singleline)
    if (-not $match.Success) { throw 'Generated agent metadata frontmatter is missing or malformed' }
    return $match.Groups['frontmatter'].Value
}

# Synthetic disposition from an eligible route and evidence for its exact operation.
# Configured catalog decisions are checked separately from these effective inputs.
function Route-Operation([ValidateSet('DENY','ASK','ALLOW','UNOBSERVED')][string]$nativeDecision,
                         [bool]$grantNeedsPermissionEvidence = $false) {
    switch ($nativeDecision) {
        DENY { 'STOP_EXACT_ROUTE' }
        ASK { 'REQUIRE_EXACT_NATIVE_ASK_GRANT' }
        ALLOW { 'ROUTE_AUTHORIZED_OPERATION' }
        UNOBSERVED {
            if ($grantNeedsPermissionEvidence) { 'RESOLVE_GRANT_PREREQUISITE' }
            else { 'ROUTE_WITH_UNOBSERVED_DECISION' }
        }
    }
}

try {
    $preflight = Section $kael 'Capability Preflight — before research'
    $authority = Section $kael 'Task-scoped Authority Grants and native permission outcomes'
    $kaelMetadata = Frontmatter ([IO.File]::ReadAllText((Join-Path $root 'olympus/harnesses/opencode/agent-metadata/kael.md')))
    $noxMetadata = Frontmatter ([IO.File]::ReadAllText((Join-Path $root 'olympus/harnesses/opencode/agent-metadata/nox.md')))
    $discovery = Section $kael 'Task-scoped, progressive discovery'
    $mission = Section $kael 'Mission and routing'
    $readiness = Section $routing 'Mission Readiness'

    Check ORDER ($mission.IndexOf('Capability Preflight') -ge 0 -and
        $mission.IndexOf('Capability Preflight') -lt $mission.IndexOf('choose DIRECT') -and
        $kael.IndexOf('## Capability Preflight') -lt $kael.IndexOf('Use the delegation gate'))
    Check PREFLIGHT ($preflight -match 'from established context' -and
        $readiness -match 'identify the target and ownership, required effects, roles and capabilities, acceptance checks' -and
        $readiness -match 'Reuse applicable evidence and resolve only the missing prerequisite')
    Check KAEL_PREFLIGHT_HAS_NO_DIRECT_REPOSITORY_TOOLS ($mission -match 'Kael does not read or search repositories, research, run shell/Git/tests, implement, or mutate files' -and
        $maintenance -match 'Kael never probes the root or reads repository files')
    Check IDENTITY_OWNERSHIP_PREFLIGHT_RETAINED ($preflight.Contains('{{maintenance_context_policy}}') -and
        $maintenance -match 'all three canonical Core markers' -and
        $maintenance -match 'independent project identity' -and
        $maintenance -match 'positive ownership evidence for the exact target' -and
        $maintenance -match 'Check applicable installer records.*?\.opencode/orchestrator-install\.json.*?reserved or generated paths.*?DO_NOT_TOUCH' -and
        $authority -match 'Apply Capability Preflight and ownership classification before delegation')
    Check CAPABILITY_ROUTE_ORDER ($preflight -match 'INTENT → TARGET_REPOSITORY → REQUIRED_CAPABILITY → ROLE →\s+EFFECTIVE_AUTHORITY → NATIVE_ROUTE → ROUTE/BLOCK' -and
        $preflight -match 'native `subagent` exposure and permission in Kael.s session for the\s+named worker' -and
        $readiness -match 'delegation route separately from the eligible executor.s exact operation and resource' -and
        $readiness -match 'Apply role, user, ownership and scope limits.*?native rule precedence and all session, managed-policy and hook restrictions')
    Check SPECIALIST_ROUTE ($discovery -match '- nox: reproduction, test/runtime validation, and measurement' -and
        $discovery -match '- kovan: explicitly scoped implementation and normal-plane Git writer' -and
        $routing -match 'Every product-source change goes to one scoped Kovan writer' -and
        $routing -match 'for an authorized bounded implementation, Kovan may inspect relevant in-scope code and callers, diagnose bounded local defects, and run focused checks' -and
        $kovan -match 'inspect relevant in-scope code and callers' -and $kovan -match 'diagnose bounded local defects' -and
        $readiness -match 'Catalog rules indicate a configured route, with effective runtime decisions established only by applicable native evidence' -and
        $preflight -match 'delegation gate, exact scopes, and result lifecycle')
    $ultra = Section $routing 'Ultra admission and writer ownership'
    Check WRITER_BOUNDARY ($kael -match 'For a known, authorized small source\s+edit, use\s+\*\*one Kovan writer\*\*' -and
        $kael -match 'For an eligible write, apply Capability Preflight and Authority Grants' -and
        $ultra -match 'one mutative writer per worktree' -and
        $ultra -match 'Parallel writers require isolated worktrees and non-conflicting refs/shared resources' -and
        $ultra -match 'disjoint file paths in one worktree do not permit concurrent mutation' -and
        $kael -match 'as well\s+as DISJOINT file scopes')
    Check DELEGATION_BLOCKERS ($preflight -match '`BLOCKED_DELEGATION_UNAVAILABLE` only when an observed\s+unavailable or denied delegation route prevents the required work' -and
        $preflight -match 'Report the exact route and\s+whether it was attempted' -and
        $readiness -match 'An effective DENY closes the affected route before dispatch or invocation' -and
        $readiness -match 'Stop on rejection or cancellation without retry or substitution')
    Check EVIDENCE_EVALUATION_NOT_REDUNDANT_READBACK ($kael -match 'consume the terminal result, evaluate supplied evidence against the\s+acceptance criteria' -and
        $kael -notmatch 'read back relevant targets')
    Check DIRECT_ANSWER_NO_RENDER_EXCEPTION (
        $mission -match 'DIRECT only when the answer is available from existing context without tools' -and
        $kael -match 'A direct answer from existing context uses zero tools and children' -and
        $kael -notmatch 'explicitly requested render with no runtime effect'
    )
    Check NATIVE_ASK_PRESERVED ($readiness -match 'Surface known native ASK early and schedule the exact operation with its current-task grant' -and
        $authority -match 'effective OpenCode ASK rule' -and
        $authority -match '(?s)permission_mode: NATIVE_ASK.*?lifetime: current_task' -and
        $authority -match 'exact current-task grant' -and
        $authority -match 'Native ASK is the human-consent point' -and
        $authority -match 'do not send a duplicate Kael\s+QUESTION' -and
        $authority -match 'rejection/cancellation stops it with no retry or\s+bypass' -and
        $authority -match 'If denied, keep work stopped')
    Check NO_DELEGATION ($maintenance -match 'established by native session context, explicit user evidence, an Atlas handoff, or Veyra evidence' -and
        $maintenance -match 'Request only the exact missing or conflicting fact through bounded Veyra evidence' -and
        $preflight -notmatch 'evidence task to Atlas' -and
        $preflight -notmatch 'Orin to decide the plane')
    Check NORMAL_GIT_ROUTING ($preflight -match 'Kovan owns scoped Git operations' -and
        $preflight -match 'Nox may perform only\s+read-only Git integrity checks' -and
        $kael -match 'TASK_TYPE: GIT_ONLY or\s+MIXED' -and
        $kovan -match 'For GIT_ONLY, WRITE_SCOPE must be exactly' -and
        $kovan -match 'exact task-owned paths/refs')
    # A second known normal-plane blocker must precede optional discovery.
    Check CAPABILITY_BLOCKED ($preflight -match 'Before optional research, identify any requested effect with no authorized\s+route, including external actions')
    Check BOUNDARY ($maintenance -match 'Kael is the only root orchestrator' -and
        $maintenance -match 'There is no separate maintenance role, command' -and
        $maintenance -match 'all three canonical Core markers' -and
        $maintenance -match 'olympus/core/models\.toml' -and
        $maintenance -match 'olympus/core/identities\.toml' -and
        $maintenance -match 'olympus/policies/routing\.md' -and
        $maintenance -match 'independent project identity' -and
        $maintenance -match 'A directory name or a single matching file is insufficient' -and
        $maintenance -match 'If identity, ownership, or target is unclear or conflicting, stop dependent work' -and
        $maintenance -match 'For a different user project, work only on that project' -and
        $maintenance -match 'Do not reach into a separate OlympusAgents checkout' -and
        $maintenance -match 'manifest-owned files')
    Check KAEL_NATIVE_PERMISSION ($kaelMetadata -notmatch '(?m)^  - action: external_directory\b' -and
        $kaelMetadata -match '(?m)^  - action: shell\r?\n    resource: "\*"\r?\n    effect: deny(?:\r?\n|$)' -and
        $kaelMetadata -notmatch '(?ms)^  - action: shell\r?\n    resource: [^\r\n]+\r?\n    effect: allow$' -and
        $kaelMetadata -match '(?m)^  - action: read\r?\n    resource: "\*"\r?\n    effect: deny(?:\r?\n|$)' -and
        $kaelMetadata -match '(?m)^  - action: glob\r?\n    resource: "\*"\r?\n    effect: deny(?:\r?\n|$)' -and
        $kaelMetadata -match '(?m)^  - action: grep\r?\n    resource: "\*"\r?\n    effect: deny(?:\r?\n|$)' -and
        $kaelMetadata -match '(?m)^  - action: list\r?\n    resource: "\*"\r?\n    effect: deny(?:\r?\n|$)' -and
        $kaelMetadata -match '(?m)^  - action: lsp\r?\n    resource: "\*"\r?\n    effect: deny(?:\r?\n|$)' -and
        $kaelMetadata -match '(?m)^  - action: edit\r?\n    resource: "\*"\r?\n    effect: deny(?:\r?\n|$)' -and
        $kaelMetadata -match '(?m)^  - action: serena_\*\r?\n    resource: "\*"\r?\n    effect: deny(?:\r?\n|$)' -and
        $kaelMetadata -notmatch '(?ms)^  - action: serena_[^\r\n]*\r?\n    resource: [^\r\n]+\r?\n    effect: allow$' -and
        $kaelMetadata -match '(?m)^  - action: subagent\r?\n    resource: "\*"\r?\n    effect: deny(?:\r?\n|$)' -and
        $kaelMetadata -match '(?m)^  - action: subagent\r?\n    resource: nox\r?\n    effect: allow(?:\r?\n|$)')
    $expectedKaelChildren = @('veyra','kovan','nox','vera','talos','helios','thales')
    $actualKaelChildren = @([regex]::Matches($kaelMetadata, '(?m)^  - action: subagent\r?\n    resource: ([^\r\n]+)\r?\n    effect: allow\r?$') |
        ForEach-Object { $_.Groups[1].Value.Trim('"') })
    Check KAEL_SPECIALIST_ALLOWLIST_UNCHANGED (($actualKaelChildren -join ',') -ceq ($expectedKaelChildren -join ',') -and
        $kaelMetadata -match '(?m)^mode: primary\r?$' -and
        $kaelMetadata -match 'model: "\{\{opencode_model\}\}#\{\{effort\}\}"')
    Check NOX_NATIVE_SHELL ($noxMetadata -match '(?m)^  - action: shell\r?\n    resource: "\*"\r?\n    effect: allow(?:\r?\n|$)' -and
        $nox -match 'normally source-read-\s*only' -and $nox -match 'execute validation relevant to the task contract')

    # FAST preflight coverage uses local metadata and synthetic effective outcomes.
    $globalConfig = [IO.File]::ReadAllText((Join-Path $root 'olympus/harnesses/opencode/config.jsonc'))
    $kovanMetadata = Frontmatter ([IO.File]::ReadAllText((Join-Path $root 'olympus/harnesses/opencode/agent-metadata/kovan.md')))
    $veyraMetadata = Frontmatter ([IO.File]::ReadAllText((Join-Path $root 'olympus/harnesses/opencode/agent-metadata/veyra.md')))
    $shellAllow = '(?m)^  - action: shell\r?\n    resource: "\*"\r?\n    effect: allow\r?$'
    $shellDeny = $shellAllow.Replace('allow', 'deny')
    Check DEFAULT_DENY_ROLE_SPECIFIC_ROUTE (
        $globalConfig -match '(?s)"action":\s*"shell"\s*,\s*"resource":\s*"\*"\s*,\s*"effect":\s*"deny"' -and
        $veyraMetadata -match $shellDeny -and $kovanMetadata -match $shellAllow -and $noxMetadata -match $shellAllow -and
        'kovan' -in $actualKaelChildren -and 'nox' -in $actualKaelChildren -and
        $readiness -match 'root/default or read-only role.s shell DENY does not establish the executor.s decision')
    Check EXACT_EFFECTIVE_DENY_AND_ASK (
        (Route-Operation 'DENY') -eq 'STOP_EXACT_ROUTE' -and
        (Route-Operation 'ASK') -eq 'REQUIRE_EXACT_NATIVE_ASK_GRANT' -and
        $kovan -match 'effective ASK rule known before invocation requires the exact\s+`NATIVE_ASK` grant' -and
        $kovan -match '(?s)Stop on\s+known DENY.*?without retry, fallback, or bypass')
    Check UNKNOWN_RUNTIME_PERMISSION_NOT_DENIED_OR_GRANTED (
        (Route-Operation 'UNOBSERVED') -eq 'ROUTE_WITH_UNOBSERVED_DECISION' -and
        (Route-Operation 'UNOBSERVED' $true) -eq 'RESOLVE_GRANT_PREREQUISITE' -and
        $readiness -match 'rely on the native gate for the required operation' -and
        $readiness -match 'Do not probe, invent ALLOW or DENY' -and
        $authority -match 'record the limitation in `CONTEXT` and include\s+`AUTHORITY_GRANT: NONE`' -and
        $kovan -match 'An unobserved decision does not allow a probe\s+or fill a missing grant')

    # Controlled small fixture: localized cart target, related test, unrelated auth module.
    Check FIXTURE ((Test-Path (Join-Path $fixture 'src/cart.ts')) -and
        ([IO.File]::ReadAllText((Join-Path $fixture 'src/cart.ts')) -match 'function calculateTotal') -and
        ([IO.File]::ReadAllText((Join-Path $fixture 'tests/cart.test.ts')) -match 'calculateTotal') -and
        (Test-Path (Join-Path $fixture 'src/auth.ts')))
    Check TARGETED ($discovery -match 'Fix calculateTotal in src/cart.ts' -and
        $discovery -match 'gather targeted file, symbol, nearby-reference, and relevant\s+test evidence' -and
        $discovery -match 'not a\s+project survey' -and $discovery -match 'Level 1: gather targeted' -and
        $discovery -match 'Prefer Kovan within an authorized implementation\s+when target, ownership and bounded scope are established' -and
        $discovery -match 'use Veyra\s+when distinct discovery is materially needed')
    Check PROGRESSIVE ($discovery -match 'Level 0:' -and $discovery -match 'Level 2: Veyra gathers' -and
        $discovery -match 'Level 3:' -and $discovery -match 'Widen only if' -and
        $discovery -match 'observed evidence shows broader impact')
    Check RESEARCH_PROPORTIONALITY ($discovery -match 'Kael does not explore repositories or conduct technical research' -and
        $discovery -match 'Before widening research or delegating an adjacent conceptual or external\s+consultation' -and
        $discovery -match 'goal-relevant uncertainty it would resolve and what\s+decision, hypothesis, or verification could change' -and
        $discovery -match 'Start with the closest\s+supplied or user-observed behavior, code, and evidence' -and
        $discovery -match 'Deepen only when evidence shows a\s+dependency, technical contradiction, persistent failure, material risk,\s+security or permission condition \(including an observed access-denied result\),\s+a required gate, or the user explicitly asks for the investigation' -and
        $discovery -match 'route\s+relevant technical documentation research to Veyra or another eligible evidence\s+worker when it can resolve such uncertainty' -and
        $discovery -match 'Stop when supplied evidence is\s+sufficient to act or conclude' -and
        $discovery -match 'Keep this judgment silent for trivial tasks')
    Check BROAD_ALLOWED ($discovery -match 'Refactor authentication across\s+all services' -and
        $discovery -match 'audit these 40 independent\s+modules' -and $discovery -match 'repository-wide analysis')
    # Admitted Olympus Git work uses administrative rather than source-first policy.
    Check CONTEXTUAL_MAINTENANCE ($maintenance -match 'Kael is the only root orchestrator' -and
        $maintenance -match 'Kael never probes the root or reads repository files' -and
        $maintenance -match 'all three canonical Core markers' -and
        $maintenance -match 'positive ownership evidence for the exact target' -and
        $maintenance -match 'A native `/goal` surface remains opt-in')
    $generated = [IO.File]::ReadAllText((Join-Path $root '.opencode/agents/kael.md'))
    Check READINESS_BEFORE_EXPENSIVE_WORK (
        $preflight.Contains('{{mission_readiness_policy}}') -and
        $generated.IndexOf('### Mission Readiness') -gt $generated.IndexOf('## Capability Preflight') -and
        $generated.IndexOf('### Mission Readiness') -lt $generated.IndexOf('## Task-scoped, progressive discovery') -and
        $readiness -match 'before the first expensive operation or writer launch' -and
        $readiness -match 'target and ownership, required effects, roles and capabilities, acceptance checks, material decisions, and stop conditions' -and
        $readiness -match 'Do not print a readiness block for routine work')
    Check NATIVE_WRITER_ROUTE_SELECTION (
        $readiness.Contains("Prefer one scoped writer in the authorized primary's current native checkout for ordinary implementation.") -and
        $readiness.Contains('Ultra and unused slots alone do not justify it.') -and
        $readiness.Contains('successful Git, read or shell access does not establish native location binding or edit eligibility') -and
        $readiness.Contains('If isolation is optional and no eligible isolated writer route exists, serialize writers in the authorized current checkout.') -and
        $readiness.Contains('If isolation is necessary or the current checkout is outside the authorized target, hold dependent writes') -and
        $readiness.Contains('not an extra permission probe') -and
        $ultra.Contains('Do not create worktrees merely to fill Ultra slots.') -and
        $preflight.Contains("OpenCode linked children inherit the primary's native location.") -and
        $preflight -match 'Naming another\s+worktree does not bind a child to it' -and
        $preflight -match 'operator to open a primary in\s+the intended authorized checkout with any required profile isolation' -and
        $preflight -match 'move a live session or substitute tools, roles or targets to evade a denial' -and
        $generated.Contains("Prefer one scoped writer in the authorized primary's current native checkout for ordinary implementation.") -and
        $generated.Contains("OpenCode linked children inherit the primary's native location."))
    Check MATERIAL_LIVE_SOURCE_ISOLATION (
        $maintenance.Contains("Before a write for which evidence gives a credible, target-specific indication that it can change the executing session's loaded code or configuration") -and
        $maintenance.Contains('not a general profile audit for ordinary source edits') -and
        $maintenance.Contains('Absence of project-local registration alone does not establish that a plugin is unloaded.') -and
        $maintenance.Contains('If target-specific evidence indicates a live dependency, or material uncertainty about the exact effect remains after the bounded check, require a proved isolated executor location/profile.') -and
        $maintenance.Contains('A Git worktree alone or a new session alone is not proof of isolation or native edit eligibility.') -and
        $maintenance.Contains('Never change the effective policy of the executing mission to bypass its gates.') -and
        $generated.Contains('not a general profile audit for ordinary source edits'))
    Check READINESS_READY_AND_UPFRONT_DECISION (
        $readiness -match '`READY`:[^\r\n]+without artificial questions' -and
        $readiness -match '`NEEDS_UPFRONT_DECISION`:[^\r\n]+group predictable material choices and missing exact authorities before expensive work' -and
        $readiness -match 'Host ASK is a separate consent event')
    Check READINESS_IMPOSSIBLE_NO_WRITER_OR_FALLBACK (
        $readiness -match '`IMPOSSIBLE`:[^\r\n]+no legitimate route to a required result remains' -and
        $readiness -match 'Do not switch to `build`' -and
        $readiness -match 'Preserve independently useful authorized work')
    Check READINESS_MISSING_REQUIRED_ROUTE_BLOCKS_WRITER (
        $readiness -match '`IMPOSSIBLE`:[^\r\n]+unavailable eligible route, indispensable dependency')
    Check READINESS_OPTIONAL_RELEASE_GATE_PRESERVES_INDEPENDENT_WORK (
        $routing -match 'A blocked workstream does not block the entire mission while independent,\s+authorized, useful work exists' -and
        $routing -match 'optional checks, release-only gates and secondary gaps are `NOT_RUN`, `RELEASE_ONLY`, `INDEPENDENT_GAP` or `NOT_APPLICABLE` as warranted')
    Check INVARIANTS ($orchestration -match '(?m)^max_children = 4\r?$' -and
        $kael.Contains('MAX_ACTIVE_CHILDREN = {{max_children}}') -and
        $models -match '(?ms)^\[roles\.kael\]\s+family = "sol"\s+effort = "high"')
    Write-Output 'PREFLIGHT / SCOPED DISCOVERY QUALIFICATION: PASS (static policy contracts + fixture only; no live delegation or native permission behavior executed)'
    exit 0
} catch {
    Write-Output ('EVIDENCE: ' + $_.Exception.Message)
    Write-Output 'PREFLIGHT / SCOPED DISCOVERY QUALIFICATION: FAIL'
    exit 1
}
