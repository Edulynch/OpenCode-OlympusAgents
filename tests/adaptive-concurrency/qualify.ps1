[CmdletBinding()]
param()
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$kael = [IO.File]::ReadAllText((Join-Path $root 'olympus/harnesses/opencode/agent-prompts/kael.md'))
$routing = [IO.File]::ReadAllText((Join-Path $root 'olympus/policies/routing.md'))
$orchestration = [IO.File]::ReadAllText((Join-Path $root 'olympus/policies/orchestration.toml'))
$readme = [IO.File]::ReadAllText((Join-Path $root 'README.md'))
$workflows = [IO.File]::ReadAllText((Join-Path $root 'docs/WORKFLOWS.md'))
$lifecycle = [IO.File]::ReadAllText((Join-Path $root 'olympus/policies/result-lifecycle.md'))
$ultra = [IO.File]::ReadAllText((Join-Path $root 'olympus/harnesses/opencode/commands/olympus.ultra.md'))
$performance = [IO.File]::ReadAllText((Join-Path $root 'olympus/harnesses/opencode/commands/olympus.performance.md'))
$performanceUltra = [IO.File]::ReadAllText((Join-Path $root 'olympus/harnesses/opencode/commands/olympus.performance-ultra.md'))
$hud = [IO.File]::ReadAllText((Join-Path $root '.opencode/plugins/olympus-activity/tui.tsx'))
$activity = [IO.File]::ReadAllText((Join-Path $root '.opencode/plugins/olympus-activity/activity.ts'))
function Check([string]$Id, [bool]$Ok) {
    if (-not $Ok) { throw "$Id FAIL" }
    Write-Output "$Id PASS"
}
function New-Graph([int]$Ceiling) {
    [pscustomobject]@{
        ceiling=$Ceiling; nextAttempt=0
        nodes=[Collections.Generic.List[object]]::new()
        attempts=[Collections.Generic.List[object]]::new()
        events=@{}; consumedResults=@{}
    }
}
function Add-GraphNode($Graph, [string]$Id, [string]$Group, [string[]]$Dependencies=@(),
                       [string]$Effect='', [bool]$Useful=$true, [bool]$Authorized=$true,
                       [bool]$Writer=$false, [string]$Worktree='', [string[]]$Resources=@(),
                       [int]$Leverage=0, [string]$InitialStatus='PENDING') {
    if (@($Graph.nodes | Where-Object id -eq $Id).Count -ne 0) { throw "DUPLICATE_TASK_ID $Id" }
    $effectKey = if ($Effect) { $Effect } else { $Id }
    if (@($Graph.nodes | Where-Object effect -eq $effectKey).Count -ne 0) { throw "DUPLICATE_EFFECT $effectKey" }
    $node = [pscustomobject]@{
        id=$Id; group=$Group; dependencies=@($Dependencies); effect=$effectKey
        useful=$Useful; authorized=$Authorized; writer=$Writer; worktree=$Worktree; resources=@($Resources)
        leverage=$Leverage; status=$InitialStatus; attemptId=''; attemptState='UNASSIGNED'
        sessionId=''; nativeState=''; terminalEventId=''; resultEventId=''
        resultCollected=$false; resultValidated=$false; effectsState='UNRECONCILED'
        ownershipHeld=$false; resultConsumed=$false; consumedCount=0
    }
    $Graph.nodes.Add($node)
    $node
}
function Find-GraphAttempt($Graph, [string]$AttemptId) {
    if ([string]::IsNullOrWhiteSpace($AttemptId)) { return $null }
    $matches = @($Graph.attempts | Where-Object { $_.id -ceq $AttemptId })
    if ($matches.Count -eq 1) { return $matches[0] }
    $null
}
function Test-CurrentGraphAttempt($Graph, $Node, [string]$AttemptId, [string]$SessionId) {
    if ([string]::IsNullOrWhiteSpace($AttemptId) -or [string]::IsNullOrWhiteSpace($SessionId)) { return $false }
    $attempt = Find-GraphAttempt $Graph $AttemptId
    if (-not $attempt) { return $false }
    ($attempt.nodeId -ceq $Node.id -and $Node.attemptId -ceq $AttemptId -and
        $attempt.sessionId -ceq $SessionId -and $Node.sessionId -ceq $SessionId)
}
function Test-GraphConflict($Graph, $Node) {
    foreach ($other in $Graph.nodes) {
        if ($other.id -eq $Node.id -or -not $other.ownershipHeld) { continue }
        if ($other.effect -eq $Node.effect) { return $true }
        if ($Node.writer -and $other.writer -and $Node.worktree -and $Node.worktree -eq $other.worktree) { return $true }
        foreach ($resource in $Node.resources) {
            if ($resource -in $other.resources) { return $true }
        }
    }
    $false
}
function Get-ReadyGraphNodes($Graph) {
    $ready = [Collections.Generic.List[object]]::new()
    foreach ($node in $Graph.nodes) {
        if ($node.status -ne 'PENDING' -or
            $node.attemptState -ne 'UNASSIGNED' -or
            -not $node.useful -or -not $node.authorized) { continue }
        $dependenciesReady = $true
        foreach ($dependency in $node.dependencies) {
            $matches = @($Graph.nodes | Where-Object id -eq $dependency)
            if ($matches.Count -ne 1 -or $matches[0].status -ne 'SUCCESS') { $dependenciesReady = $false; break }
        }
        if ($dependenciesReady -and -not (Test-GraphConflict $Graph $node)) { $ready.Add($node) }
    }
    @($ready | Sort-Object @{Expression='leverage';Descending=$true}, @{Expression='id';Descending=$false})
}
function Get-CurrentActive($Graph) {
    $seen = @{}
    foreach ($node in $Graph.nodes) {
        if ($node.nativeState -eq 'ACTIVE' -and $node.sessionId) { $seen[$node.sessionId] = $true }
    }
    $seen.Count
}
function Get-BookedSlots($Graph) {
    $seen = @{}
    foreach ($node in $Graph.nodes) {
        if ($node.nativeState -eq 'ACTIVE') {
            $key = if ($node.attemptId) { "attempt:$($node.attemptId)" } else { "session:$($node.sessionId)" }
            $seen[$key] = $true
        }
        if ($node.ownershipHeld -and $node.attemptState -in @('RESERVED','ACKNOWLEDGED','ACTIVE','UNRESOLVED')) {
            $key = if ($node.attemptId) { "attempt:$($node.attemptId)" } else { "node:$($node.id)" }
            $seen[$key] = $true
        }
    }
    $seen.Count
}
function Get-AvailableSlots($Graph) {
    [Math]::Max(0, $Graph.ceiling - (Get-BookedSlots $Graph))
}
function Get-EligibleConcurrentDemand($Graph) {
    $readyCount = @(Get-ReadyGraphNodes $Graph).Count
    (Get-BookedSlots $Graph) + $readyCount
}
function Get-TargetActive($Graph) {
    [Math]::Min($Graph.ceiling, (Get-EligibleConcurrentDemand $Graph))
}
function Reserve-ReadyNodes($Graph) {
    $free = Get-AvailableSlots $Graph
    $reserved = [Collections.Generic.List[object]]::new()
    while ($reserved.Count -lt $free) {
        $next = @(Get-ReadyGraphNodes $Graph | Select-Object -First 1)
        if ($next.Count -eq 0) { break }
        $node = $next[0]
        $Graph.nextAttempt++
        $node.attemptId = "attempt-$($Graph.nextAttempt)"
        $node.attemptState = 'RESERVED'
        $node.sessionId = ''
        $node.nativeState = ''
        $node.terminalEventId = ''
        $node.resultEventId = ''
        $node.resultCollected = $false
        $node.resultValidated = $false
        $node.effectsState = 'UNRECONCILED'
        $node.resultConsumed = $false
        $node.ownershipHeld = $true
        $Graph.attempts.Add([pscustomobject]@{
            id=$node.attemptId; nodeId=$node.id; sessionId=''; state='RESERVED'
            lastSequence=0; terminalEventId=''; terminalSequence=0
            resultEventId=''; resultOutcome=''; resultCollected=$false
            resultValidated=$false; effectsState='UNRECONCILED'
        })
        $reserved.Add($node)
    }
    $reserved.ToArray()
}
function Bind-GraphSession($Graph, $Node, [string]$AttemptId, [string]$SessionId) {
    if ([string]::IsNullOrWhiteSpace($AttemptId) -or [string]::IsNullOrWhiteSpace($SessionId)) { return 'REJECTED' }
    $attempt = Find-GraphAttempt $Graph $AttemptId
    if (-not $attempt -or $attempt.nodeId -cne $Node.id -or $Node.attemptId -cne $AttemptId -or
        $attempt.state -cne $Node.attemptState -or $attempt.state -notin @('RESERVED','UNRESOLVED') -or
        -not $Node.ownershipHeld -or
        $attempt.sessionId -or $Node.sessionId) { return 'REJECTED' }
    $aliases = @($Graph.attempts | Where-Object {
        $_.sessionId -ceq $SessionId -and $_.state -notin @('CONSUMED','CONFIRMED_NOT_STARTED')
    })
    if ($aliases.Count -ne 0) { return 'REJECTED' }
    $attempt.sessionId = $SessionId
    $attempt.state = 'ACKNOWLEDGED'
    $Node.sessionId = $SessionId
    $Node.attemptState = 'ACKNOWLEDGED'
    'BOUND'
}
function Observe-GraphActive($Graph, $Node, [string]$AttemptId, [string]$SessionId,
                             [string]$EventId, [int]$Sequence) {
    $attempt = Find-GraphAttempt $Graph $AttemptId
    if (-not (Test-CurrentGraphAttempt $Graph $Node $AttemptId $SessionId) -or
        $attempt.state -cne 'ACKNOWLEDGED' -or [string]::IsNullOrWhiteSpace($EventId) -or
        $Sequence -le $attempt.lastSequence -or $Graph.events.ContainsKey($EventId)) { return 'REJECTED' }
    $Graph.events[$EventId] = 'ACTIVE'
    $attempt.state = 'ACTIVE'
    $attempt.lastSequence = $Sequence
    $Node.attemptState = 'ACTIVE'
    $Node.nativeState = 'ACTIVE'
    $Node.status = 'RUNNING'
    'ACTIVE'
}
function Start-GraphAttempt($Graph, $Node, [string]$SessionId) {
    $attemptId = $Node.attemptId
    if ((Bind-GraphSession $Graph $Node $attemptId $SessionId) -ne 'BOUND' -or
        (Observe-GraphActive $Graph $Node $attemptId $SessionId "active-$attemptId" 1) -ne 'ACTIVE') {
        throw "INVALID_SYNTHETIC_START $($Node.id)"
    }
}
function Start-ReservedNodes($Graph, $Nodes) {
    foreach ($node in @($Nodes)) {
        Start-GraphAttempt $Graph $node "session-$($node.id)-$($node.attemptId)"
    }
}
function Mark-GraphUnresolved($Graph, $Node) {
    $attempt = Find-GraphAttempt $Graph $Node.attemptId
    if (-not $attempt -or $attempt.nodeId -cne $Node.id -or
        $attempt.state -notin @('RESERVED','ACKNOWLEDGED','ACTIVE','UNRESOLVED')) { return 'REJECTED' }
    $attempt.state = 'UNRESOLVED'
    $Node.attemptState = 'UNRESOLVED'
    'UNRESOLVED'
}
function Observe-GraphTerminal($Graph, $Node, [string]$AttemptId, [string]$SessionId,
                               [string]$EventId, [int]$Sequence) {
    $attempt = Find-GraphAttempt $Graph $AttemptId
    if (-not (Test-CurrentGraphAttempt $Graph $Node $AttemptId $SessionId) -or
        $attempt.state -notin @('ACKNOWLEDGED','ACTIVE','UNRESOLVED') -or
        $Node.attemptState -notin @('ACKNOWLEDGED','ACTIVE','UNRESOLVED') -or
        $Node.nativeState -notin @('','ACTIVE') -or
        [string]::IsNullOrWhiteSpace($EventId) -or $Sequence -le $attempt.lastSequence -or
        $Graph.events.ContainsKey($EventId)) { return 'REJECTED' }
    $Graph.events[$EventId] = 'TERMINAL'
    $attempt.state = 'TERMINAL'
    $attempt.lastSequence = $Sequence
    $attempt.terminalEventId = $EventId
    $attempt.terminalSequence = $Sequence
    $Node.terminalEventId = $EventId
    $Node.nativeState = 'TERMINAL'
    $Node.attemptState = 'TERMINAL'
    'TERMINAL'
}
function Collect-GraphResult($Graph, $Node, [string]$AttemptId, [string]$SessionId,
                             [string]$TerminalEventId, [string]$ResultEventId,
                             [int]$Sequence, [string]$Outcome) {
    if ($ResultEventId -and $Graph.consumedResults.ContainsKey($ResultEventId)) { return 'DUPLICATE_NOOP' }
    $attempt = Find-GraphAttempt $Graph $AttemptId
    if (-not (Test-CurrentGraphAttempt $Graph $Node $AttemptId $SessionId) -or
        $attempt.state -cne 'TERMINAL' -or $TerminalEventId -cne $attempt.terminalEventId -or
        $Node.terminalEventId -cne $TerminalEventId -or
        [string]::IsNullOrWhiteSpace($ResultEventId) -or $Sequence -le $attempt.lastSequence -or
        $Graph.events.ContainsKey($ResultEventId) -or $Outcome -notin @('succeeded','failed','blocked','cancelled')) {
        return 'REJECTED'
    }
    $Graph.events[$ResultEventId] = 'RESULT'
    $attempt.lastSequence = $Sequence
    $attempt.resultEventId = $ResultEventId
    $attempt.resultOutcome = $Outcome
    $attempt.resultCollected = $true
    $Node.resultEventId = $ResultEventId
    $Node.resultCollected = $true
    'COLLECTED'
}
function Validate-GraphResult($Graph, $Node, [string]$AttemptId, [string]$SessionId,
                              [string]$ResultEventId, [bool]$Validated) {
    $attempt = Find-GraphAttempt $Graph $AttemptId
    if (-not (Test-CurrentGraphAttempt $Graph $Node $AttemptId $SessionId) -or
        $attempt.state -cne 'TERMINAL' -or -not $attempt.resultCollected -or
        $attempt.resultEventId -cne $ResultEventId -or $Node.resultEventId -cne $ResultEventId) {
        return 'REJECTED'
    }
    $attempt.resultValidated = $Validated
    $Node.resultValidated = $Validated
    if ($Validated) { 'VALIDATED' } else { 'UNVALIDATED' }
}
function Reconcile-GraphEffects($Graph, $Node, [string]$AttemptId, [string]$SessionId,
                                [string]$ResultEventId, [string]$State) {
    $attempt = Find-GraphAttempt $Graph $AttemptId
    if (-not (Test-CurrentGraphAttempt $Graph $Node $AttemptId $SessionId) -or
        $attempt.state -cne 'TERMINAL' -or -not $attempt.resultValidated -or
        $attempt.resultEventId -cne $ResultEventId -or $State -notin @('PARTIAL','RECONCILED') -or
        ($attempt.effectsState -eq 'RECONCILED' -and $State -ne 'RECONCILED')) { return 'REJECTED' }
    $attempt.effectsState = $State
    $Node.effectsState = $State
    $State
}
function Consume-GraphResult($Graph, $Node, [string]$AttemptId, [string]$SessionId,
                             [string]$TerminalEventId, [string]$ResultEventId) {
    if ($ResultEventId -and $Graph.consumedResults.ContainsKey($ResultEventId)) { return 'DUPLICATE_NOOP' }
    $attempt = Find-GraphAttempt $Graph $AttemptId
    if (-not (Test-CurrentGraphAttempt $Graph $Node $AttemptId $SessionId) -or
        $attempt.state -cne 'TERMINAL' -or $TerminalEventId -cne $attempt.terminalEventId -or
        $Node.terminalEventId -cne $TerminalEventId -or
        -not $attempt.resultCollected -or -not $attempt.resultValidated -or
        $attempt.resultEventId -cne $ResultEventId -or $Node.resultEventId -cne $ResultEventId -or
        $attempt.effectsState -cne 'RECONCILED' -or -not $Node.ownershipHeld) { return 'REJECTED' }
    $Node.resultConsumed = $true
    $Node.consumedCount++
    $attempt.state = 'CONSUMED'
    $Node.attemptState = 'CONSUMED'
    $Node.ownershipHeld = $false
    $Graph.consumedResults[$ResultEventId] = $true
    if ($attempt.resultOutcome -eq 'succeeded') { $Node.status = 'SUCCESS' }
    elseif ($attempt.resultOutcome -eq 'failed') { $Node.status = 'FAILED' }
    elseif ($attempt.resultOutcome -eq 'blocked') { $Node.status = 'BLOCKED' }
    elseif ($attempt.resultOutcome -eq 'cancelled') { $Node.status = 'CANCELLED' }
    else { $Node.status = 'FAILED' }
    'CONSUMED'
}
function Complete-GraphNode($Graph, $Node, [string]$Outcome='succeeded') {
    $attemptId = $Node.attemptId
    $sessionId = $Node.sessionId
    $terminalEventId = "terminal-$attemptId"
    $resultEventId = "result-$attemptId"
    if ((Observe-GraphTerminal $Graph $Node $attemptId $sessionId $terminalEventId 2) -ne 'TERMINAL' -or
        (Collect-GraphResult $Graph $Node $attemptId $sessionId $terminalEventId $resultEventId 3 $Outcome) -ne 'COLLECTED' -or
        (Validate-GraphResult $Graph $Node $attemptId $sessionId $resultEventId $true) -ne 'VALIDATED' -or
        (Reconcile-GraphEffects $Graph $Node $attemptId $sessionId $resultEventId 'RECONCILED') -ne 'RECONCILED') {
        throw "INVALID_SYNTHETIC_COMPLETION $($Node.id)"
    }
    Consume-GraphResult $Graph $Node $attemptId $sessionId $terminalEventId $resultEventId
}
function Confirm-NoGraphLaunch($Graph, $Node) {
    $attempt = Find-GraphAttempt $Graph $Node.attemptId
    if ($Node.sessionId -or $Node.attemptState -notin @('RESERVED','UNRESOLVED') -or
        -not $attempt -or $attempt.sessionId -or $attempt.state -notin @('RESERVED','UNRESOLVED')) {
        return 'REJECTED'
    }
    $attempt.state = 'CONFIRMED_NOT_STARTED'
    $Node.attemptState = 'CONFIRMED_NOT_STARTED'
    $Node.ownershipHeld = $false
    'CONFIRMED_NOT_STARTED'
}
function Test-SafeGraphSplit($Node) {
    (-not $Node.ownershipHeld) -and $Node.attemptState -in @('UNASSIGNED','CONFIRMED_NOT_STARTED','CONSUMED')
}
function Get-ActiveDistribution($Graph) {
    (@($Graph.nodes | Where-Object nativeState -eq 'ACTIVE' | Group-Object group |
        Sort-Object Name | ForEach-Object { "$($_.Name):$($_.Count)" }) -join ',')
}
function Add-ElasticNode($Graph, [string]$Group, [int]$Number) {
    [void](Add-GraphNode $Graph "$Group$Number" $Group)
}
try {
    Check AC1 ($orchestration -match '(?m)^max_children = 4\r?$' -and
        $kael.Contains('MAX_ACTIVE_CHILDREN = {{max_children}}'))
    Check AC2 ($kael -match 'never a target' -and $kael -match 'effective ceiling may be 1–8 per root')
    Check AC3 ($routing -match 'TARGET_ACTIVE = min\(ULTRA_CEILING, ELIGIBLE_CONCURRENT_DEMAND\)' -and
        $routing.Contains('observed `CURRENT_ACTIVE` (this primary''s currently active direct children)') -and
        $routing.Contains('`BOOKED_SLOTS` is the unique union of those children') -and
        $routing.Contains('`AVAILABLE_SLOTS = max(0, ULTRA_CEILING - BOOKED_SLOTS)`') -and
        $kael -match '(?ms)^### Exact OpenCode task commands\r?\n(?:(?!^### ).)*^\{\{ultra_policy\}\}\r?$')
    Check AC4 ($kael -match 'Exact OpenCode task commands' -and
        $kael -match '(?s)only the namespaced `/olympus\.ultra <prompt>`.*?/olympus\.performance-ultra <prompt>`' -and
        $kael -notmatch 'FAST is an explicit user-selected|fast-mode|long-mode|surgical-mode|FAST:')
    $ultraMetadata = [regex]::Match($ultra, '\A---\r?\n(?<metadata>.*?)\r?\n---[ \t]*(?:\r?\n|\z)', [Text.RegularExpressions.RegexOptions]::Singleline).Groups['metadata'].Value
    Check AC5 ($ultraMetadata -match '(?m)^subagent: false\r?$' -and
        $ultraMetadata -notmatch '(?m)^(agent|model|template):' -and
        $ultra -match '\$ARGUMENTS' -and $ultra -match 'empty or contains only whitespace' -and
        $ultra -match 'Do not call tools or launch agents' -and
        $ultra -match 'If it is neither Kael nor Atlas')
    Check AC6 ($ultra -match 'ULTRA_CEILING' -and $ultra -match 'READY_WORKSTREAMS' -and
        $ultra -match 'TARGET_ACTIVE' -and $ultra -match 'CURRENT_ACTIVE' -and
        @($ultra, $performanceUltra).Where({
            $_.Contains('exact `UNDERFILL_REASON` categories in the canonical routing policy') -and
            $_.Contains('Apply the canonical Ultra output policy') -and
            -not $_.Contains('Finish with the canonical compact Ultra receipt')
        }).Count -eq 2)
    Check 'ADAPTIVE_READY_SLOT_DISPATCH' (
        $routing -match 'Dispatch ready slots promptly and refill as slots become available' -and
        $routing -match 'no one-batch or wave is required' -and
        $routing -match 'Never wait for a previous child before dispatching already-ready independent work' -and
        $ultra -match 'keep filling available slots as work becomes ready' -and
        $ultra -match 'Do not wait for a whole wave')
    Check 'ULTRA_WRITER_OWNERSHIP_AND_RECONCILIATION' (
        $routing -match 'one mutative writer per worktree' -and
        $routing -match 'isolated worktrees and non-conflicting refs/shared resources' -and
        $routing -match 'disjoint file paths in one worktree do not permit concurrent mutation' -and
        $kael -match 'consume each result' -and
        $kael -match 'reconciles its\s+original result' -and
        $ultra -match 'one-mutative-writer-per-worktree' -and
        $ultra -match 'shared-resource conflicts')
    Check AC7 ($performance -match '\$ARGUMENTS' -and
        $performance -match 'explicit optimization intent' -and
        $performance -match 'approval for any concrete unsettled direction before implementation' -and
        $performance -match 'before/after/delta/target measurements' -and
        $performance -match 'does not select `/olympus\.ultra`')
    Check 'PERFORMANCE_ULTRA_COMBINES_MODES' (
        $performanceUltra -match 'DOMAIN_MODE: PERFORMANCE' -and
        $performanceUltra -match 'EXECUTION_MODE: ULTRA' -and
        $performanceUltra -match 'explicit optimization intent' -and
        $performanceUltra -match 'approval of a concrete unsettled direction' -and
        $performanceUltra -match 'before/after/delta/target measurements plus correctness validation')
    Check AC8 ($routing -match 'one mutative writer per worktree' -and
        $routing -match 'Parallel writers require isolated worktrees and non-conflicting refs/shared resources' -and
        $routing -notmatch 'Only DISJOINT file scopes')
    Check AC9 ($kael -match '## Diagnostic Gate' -and $kael -match 'default limit is one Thales consultation' -and
        $kael -match 'materially new evidence' -and
        $ultra -match 'follow the current primary.s canonical role, authority, ownership, validation, result, and completion rules')
    Check AC10 ($activity -match 'active:\s*activeRows\.length' -and
        $activity -match 'visibleRows:\s*activeRows\.slice\(0, 8\)' -and
        $hud -match '⚡ Olympus · Active \{activity\(\)\.active\} · \{activity\(\)\.attribution === "trusted" \? "Turn" : "View"\} \{activity\(\)\.observed\} · Peak \{activity\(\)\.peak\}' -and
        $hud -match 'activity\(\)\.active > activity\(\)\.visibleRows\.length' -and
        $hud -match 'activity\(\)\.active - activity\(\)\.visibleRows\.length' -and
        $hud -match 'context\.data\.session\.status' -and $activity -match 'current\.parentID != null' -and
        $activity -match 'status\(session\.id\) === "running"' -and $hud -notmatch 'setInterval|setTimeout|spawn|schedule')
    $commandDocs = [regex]::Match($readme, '(?ms)^<a id="task-parallelism"></a>\s+^## [^\r\n]+\r?\n(?<body>.*?)(?=^## |\z)').Groups['body'].Value
    Check 'DOC' ($commandDocs -match '(?s)/olympus\.ultra <prompt>.*?prompt-level ceiling.*?/olympus\.performance <prompt>.*?/olympus\.performance-ultra <prompt>' -and
        $readme -match 'There are no bare aliases' -and
        $workflows -match 'There are no bare aliases')
    Check 'COMMAND_DOCS_STATE_PROMPT_LEVEL_ARGUMENT_GUARD' (
        $readme -match 'Empty/whitespace arguments or an unsupported primary return usage or primary guidance without tools or agents' -and
        $workflows -match 'This is a\s+prompt guard, not deterministic native argument enforcement')
    Check 'RETIRED_USER_MODES' (
        $readme -notmatch 'NORMAL vs FAST|fast-mode|long-mode|surgical-mode|FAST:' -and
        $workflows -notmatch 'Optional OpenCode task modifiers|fast-mode|long-mode|surgical-mode|FAST:'
    )
    $dagPolicy = [regex]::Match($routing, '(?ms)^\*\*Kael''s Ultra Mini-Task DAG \(prompt-mediated\):\*\*\r?\n(?<body>.*?)(?=^## |\z)').Groups['body'].Value
    Check 'MINI_TASK_DAG_SOURCE_CONTRACT' (
        $routing.Contains('For Kael''s Ultra routing, evolve the single ephemeral task record in Kael''s prompt as the only Mini-Task DAG') -and
        $routing.Contains('Keep one `MISSION_ID` for the current root request') -and
        $routing.Contains('stable `TASK_ID` as a node identity within it') -and
        $routing.Contains('an identical effect/acceptance criterion appears only once') -and
        $routing.Contains('create one unique `ATTEMPT_ID`') -and
        $routing.Contains('`READY_WORKSTREAMS` counts only these additional, unassigned `PENDING` nodes') -and
        $routing.Contains('`CURRENT_ACTIVE` is the number of observed active direct-child sessions') -and
        $routing.Contains('`BOOKED_SLOTS` is the unique union of those children and reserved or possibly-active unresolved attempts') -and
        $routing.Contains('`AVAILABLE_SLOTS = max(0, ULTRA_CEILING - BOOKED_SLOTS)`') -and
        $routing.Contains('`ELIGIBLE_CONCURRENT_DEMAND = BOOKED_SLOTS + READY_WORKSTREAMS`') -and
        $routing.Contains('`TARGET_ACTIVE = min(ULTRA_CEILING, ELIGIBLE_CONCURRENT_DEMAND)`') -and
        $routing.Contains('bind the acknowledgement''s nonempty original `SESSION_ID` to exactly one unresolved attempt across the graph') -and
        $routing.Contains('Later observable activity outranks stale metadata') -and
        $routing.Contains('only positive native evidence that no child was created releases an unbound reservation') -and
        $routing.Contains('A duplicate result delivery is a no-op even after legitimate session reuse') -and
        $routing.Contains('not equal per-group quotas') -and
        $routing.Contains('methodology authority, permission/ASK behavior, question/result/acceptance/completion gates') -and
        $kael.Contains('MISSION_ID: <one stable, context-local identity for this root request>') -and
        $kael.Contains('ATTEMPTS (ATTEMPT_ID → original SESSION_ID/state/event IDs)') -and
        $dagPolicy.Contains('A session may be reused only after its prior attempt is reconciled; never overwrite its earlier attempt/result correlation.') -and
        $dagPolicy.Contains('Never complete undispatched work.') -and
        $kael -match 'Use the attempt reservation, correlation, and\s+terminal-result rules under Kael''s Ultra Mini-Task DAG above in every mode\.\s+Its admission, booking counts, and refill rules apply only in Ultra\.' -and
        $kael.Contains('Compact by omitting redundancy, never by merging words in natural prose; preserve natural spacing, fields, code and identifiers, evidence, scope, conditions, and security constraints.') -and
        $kael.Contains('no durable-recovery guarantee')
    )
    Check 'MINI_TASK_DAG_PRESERVES_EXISTING_GATES' (
        $kael.Contains('Allowed STATUS values are PENDING, RUNNING, SUCCESS, FAILED, BLOCKED, and') -and
        $kael.Contains('Do not present a human QUESTION while any child launched for this task is') -and
        $kael.Contains('Completion is DONE only when all required conditions hold') -and
        $lifecycle.Contains('Never retry an original operation while it is live, unknown, or unreconciled') -and
        $kael.Contains('Performance requires explicit optimization intent and uses the Helios method.')
    )

    # IDs and event sequences below are synthetic. This oracle qualifies prompt
    # contracts only; it is not a Kael scheduler, native-session emulator, or live fan-out test.
    $initialEight = New-Graph 8
    for ($i = 1; $i -le 5; $i++) { [void](Add-GraphNode $initialEight "A$i" 'A') }
    foreach ($group in @('B','C','D')) { [void](Add-GraphNode $initialEight "$($group)1" $group) }
    $initialEightReady = @(Get-ReadyGraphNodes $initialEight)
    $initialEightTarget = Get-TargetActive $initialEight
    $initialEightSlots = Get-AvailableSlots $initialEight
    $initialEightDispatch = @(Reserve-ReadyNodes $initialEight)
    Start-ReservedNodes $initialEight $initialEightDispatch
    Check 'GRAPH_CEILING8_INITIAL_5_1_1_1' (
        $initialEightReady.Count -eq 8 -and $initialEightTarget -eq 8 -and
        $initialEightSlots -eq 8 -and $initialEightDispatch.Count -eq 8 -and
        (Get-CurrentActive $initialEight) -eq 8 -and
        (Get-ActiveDistribution $initialEight) -eq 'A:5,B:1,C:1,D:1'
    )

    $demand = New-Graph 4
    for ($i = 1; $i -le 5; $i++) { [void](Add-GraphNode $demand "A$i" 'A') }
    foreach ($group in @('B','C','D')) { [void](Add-GraphNode $demand "$($group)1" $group -Leverage 10) }
    $demandReady = @(Get-ReadyGraphNodes $demand)
    $demandTarget = Get-TargetActive $demand
    $demandFirst = @(Reserve-ReadyNodes $demand)
    Start-ReservedNodes $demand $demandFirst
    Check 'GRAPH_CEILING4_CAPACITY_LIMITED_5_1_1_1' ($demandTarget -eq 4 -and $demandReady.Count -eq 8 -and
        $demandFirst.Count -eq 4 -and
        (Get-ActiveDistribution $demand) -eq 'A:1,B:1,C:1,D:1')
    foreach ($group in @('B','C','D')) {
        $node = @($demand.nodes | Where-Object group -eq $group)[0]
        [void](Complete-GraphNode $demand $node)
    }
    $demandRefill = @(Reserve-ReadyNodes $demand)
    Start-ReservedNodes $demand $demandRefill
    $a1 = @($demand.nodes | Where-Object id -eq 'A1')[0]
    [void](Complete-GraphNode $demand $a1)
    $lastDemandRefill = @(Reserve-ReadyNodes $demand)
    Start-ReservedNodes $demand $lastDemandRefill
    Check 'GRAPH_CEILING4_REFILLS_TO_4A' ($demandRefill.Count -eq 3 -and
        $lastDemandRefill.Count -eq 1 -and (Get-ActiveDistribution $demand) -eq 'A:4')

    $room = New-Graph 8
    [void](Add-GraphNode $room 'active-A1' 'A')
    [void](Add-GraphNode $room 'active-B1' 'B')
    $activeTwo = @(Reserve-ReadyNodes $room)
    Start-ReservedNodes $room $activeTwo
    for ($i = 1; $i -le 6; $i++) { [void](Add-GraphNode $room "ready-C$i" 'C') }
    $roomReady = @(Get-ReadyGraphNodes $room)
    $roomActiveBeforeDispatch = Get-CurrentActive $room
    $roomBooked = Get-BookedSlots $room
    $roomSlots = Get-AvailableSlots $room
    $roomDemand = Get-EligibleConcurrentDemand $room
    $roomTarget = Get-TargetActive $room
    $roomDispatch = @(Reserve-ReadyNodes $room)
    Start-ReservedNodes $room $roomDispatch
    Check 'GRAPH_CEILING8_TWO_ACTIVE_SIX_READY' (
        $activeTwo.Count -eq 2 -and $roomActiveBeforeDispatch -eq 2 -and
        $roomBooked -eq 2 -and $roomReady.Count -eq 6 -and $roomSlots -eq 6 -and
        $roomDemand -eq 8 -and $roomTarget -eq 8 -and $roomDispatch.Count -eq 6 -and
        (Get-CurrentActive $room) -eq 8
    )

    $elastic = New-Graph 8
    foreach ($group in @('A','B','C','D')) {
        for ($i = 1; $i -le 2; $i++) { Add-ElasticNode $elastic $group $i }
    }
    $elasticInitial = @(Reserve-ReadyNodes $elastic)
    Start-ReservedNodes $elastic $elasticInitial
    $initialDistribution = Get-ActiveDistribution $elastic
    $d1 = @($elastic.nodes | Where-Object id -eq 'D1')[0]
    [void](Complete-GraphNode $elastic $d1)
    # Later-ready nodes are manually injected synthetic demand, not native observations.
    Add-ElasticNode $elastic 'A' 3
    $staggeredA = @(Reserve-ReadyNodes $elastic)
    Start-ReservedNodes $elastic $staggeredA
    $d2 = @($elastic.nodes | Where-Object id -eq 'D2')[0]
    [void](Complete-GraphNode $elastic $d2)
    Add-ElasticNode $elastic 'B' 3
    $staggeredB = @(Reserve-ReadyNodes $elastic)
    Start-ReservedNodes $elastic $staggeredB
    $threeGroups = Get-ActiveDistribution $elastic
    $c1 = @($elastic.nodes | Where-Object id -eq 'C1')[0]
    [void](Complete-GraphNode $elastic $c1)
    Add-ElasticNode $elastic 'A' 4
    $refillA = @(Reserve-ReadyNodes $elastic)
    Start-ReservedNodes $elastic $refillA
    $c2 = @($elastic.nodes | Where-Object id -eq 'C2')[0]
    [void](Complete-GraphNode $elastic $c2)
    Add-ElasticNode $elastic 'B' 4
    $refillB = @(Reserve-ReadyNodes $elastic)
    Start-ReservedNodes $elastic $refillB
    $twoGroups = Get-ActiveDistribution $elastic
    $bNodes = @($elastic.nodes | Where-Object group -eq 'B')
    $aNumber = 5
    foreach ($node in $bNodes) {
        [void](Complete-GraphNode $elastic $node)
        Add-ElasticNode $elastic 'A' $aNumber
        $aNumber++
        $refill = @(Reserve-ReadyNodes $elastic)
        Start-ReservedNodes $elastic $refill
    }
    Check 'GRAPH_STAGGERED_REFILL_ELASTIC_CONCENTRATION' (
        $elasticInitial.Count -eq 8 -and $initialDistribution -eq 'A:2,B:2,C:2,D:2' -and
        $staggeredA.Count -eq 1 -and $staggeredB.Count -eq 1 -and
        $threeGroups -eq 'A:3,B:3,C:2' -and $refillA.Count -eq 1 -and
        $refillB.Count -eq 1 -and $twoGroups -eq 'A:4,B:4' -and
        (Get-ActiveDistribution $elastic) -eq 'A:8'
    )

    $sequential = New-Graph 4
    [void](Add-GraphNode $sequential 'only-useful' 'A')
    [void](Add-GraphNode $sequential 'needs-dependency' 'B' -Dependencies @('not-yet'))
    [void](Add-GraphNode $sequential 'authority-blocked' 'C' -Authorized $false)
    [void](Add-GraphNode $sequential 'not-useful' 'D' -Useful $false)
    [void](Add-GraphNode $sequential 'already-blocked' 'E' -InitialStatus 'BLOCKED')
    [void](Add-GraphNode $sequential 'already-failed' 'F' -InitialStatus 'FAILED')
    $sequentialReady = @(Get-ReadyGraphNodes $sequential)
    $sequentialTarget = Get-TargetActive $sequential
    $sequentialDispatch = @(Reserve-ReadyNodes $sequential)
    Start-ReservedNodes $sequential $sequentialDispatch
    Check 'GRAPH_SEQUENTIAL_UNDERFILL_AND_BLOCKED_NOT_READY' ($sequentialReady.Count -eq 1 -and
        $sequentialTarget -eq 1 -and $sequentialDispatch.Count -eq 1 -and
        $sequentialDispatch[0].id -eq 'only-useful' -and (Get-CurrentActive $sequential) -eq 1)

    $booking = New-Graph 4
    [void](Add-GraphNode $booking 'active-1' 'A')
    [void](Add-GraphNode $booking 'active-2' 'B')
    $activePair = @(Reserve-ReadyNodes $booking)
    Start-ReservedNodes $booking $activePair
    [void](Add-GraphNode $booking 'ambiguous-launch' 'C')
    [void](Add-GraphNode $booking 'reserved-launch' 'D')
    $unbound = @(Reserve-ReadyNodes $booking)
    $ambiguous = $unbound[0]
    [void](Mark-GraphUnresolved $booking $ambiguous)
    [void](Add-GraphNode $booking 'new-useful-work' 'E' -Leverage 20)
    [void](Add-GraphNode $booking 'new-useful-work-2' 'F' -Leverage 19)
    $full = @(Reserve-ReadyNodes $booking)
    $unknownReady = @(Get-ReadyGraphNodes $booking | Where-Object id -eq $ambiguous.id)
    $bookingReady = @(Get-ReadyGraphNodes $booking)
    $bookingDemand = Get-EligibleConcurrentDemand $booking
    $bookingTarget = Get-TargetActive $booking
    $bookingAvailable = Get-AvailableSlots $booking
    Check 'GRAPH_RESERVATION_CEILING_UNKNOWN_HOLD' ($activePair.Count -eq 2 -and
        $unbound.Count -eq 2 -and (Get-CurrentActive $booking) -eq 2 -and
        (Get-BookedSlots $booking) -eq 4 -and $bookingReady.Count -eq 2 -and
        $bookingDemand -eq 6 -and $bookingTarget -eq 4 -and $bookingAvailable -eq 0 -and
        $full.Count -eq 0 -and $unknownReady.Count -eq 0)
    [void](Confirm-NoGraphLaunch $booking $ambiguous)
    $afterConfirmedNoLaunch = Get-BookedSlots $booking
    $noAutomaticRetry = @(Get-ReadyGraphNodes $booking | Where-Object id -eq $ambiguous.id)
    $releasedSlot = @(Reserve-ReadyNodes $booking)
    Check 'GRAPH_ONLY_CONFIRMED_NO_LAUNCH_RELEASES_UNBOUND_SLOT' ($afterConfirmedNoLaunch -eq 3 -and
        $releasedSlot.Count -eq 1 -and $releasedSlot[0].id -eq 'new-useful-work' -and
        $noAutomaticRetry.Count -eq 0 -and (Get-CurrentActive $booking) -eq 2)

    $lateAckGraph = New-Graph 1
    [void](Add-GraphNode $lateAckGraph 'late-ack-node' 'A' -Leverage 20)
    [void](Add-GraphNode $lateAckGraph 'blocked-by-booking' 'B')
    $lateReservation = @(Reserve-ReadyNodes $lateAckGraph)[0]
    $lateAttemptId = $lateReservation.attemptId
    [void](Mark-GraphUnresolved $lateAckGraph $lateReservation)
    $lateBookedBeforeAck = Get-BookedSlots $lateAckGraph
    $lateAck = Bind-GraphSession $lateAckGraph $lateReservation $lateAttemptId 'late-session'
    $lateBookedAfterAck = Get-BookedSlots $lateAckGraph
    $lateAckState = $lateReservation.attemptState
    $lateDuplicateDispatch = @(Reserve-ReadyNodes $lateAckGraph)
    $lateActive = Observe-GraphActive $lateAckGraph $lateReservation $lateAttemptId `
        'late-session' 'late-ack-active' 1
    Check 'GRAPH_LATE_ACK_RECONCILES_SAME_UNRESOLVED_RESERVATION' (
        $lateBookedBeforeAck -eq 1 -and $lateAck -eq 'BOUND' -and
        $lateReservation.attemptId -ceq $lateAttemptId -and
        $lateReservation.sessionId -ceq 'late-session' -and
        $lateAckState -eq 'ACKNOWLEDGED' -and $lateReservation.attemptState -eq 'ACTIVE' -and
        $lateBookedAfterAck -eq 1 -and $lateDuplicateDispatch.Count -eq 0 -and
        $lateAckGraph.attempts.Count -eq 1 -and $lateAckGraph.nextAttempt -eq 1 -and
        $lateActive -eq 'ACTIVE' -and (Get-CurrentActive $lateAckGraph) -eq 1 -and
        (Get-BookedSlots $lateAckGraph) -eq 1
    )

    $unresolvedTerminalGraph = New-Graph 1
    [void](Add-GraphNode $unresolvedTerminalGraph 'bound-unresolved' 'A')
    $unresolvedLaunch = @(Reserve-ReadyNodes $unresolvedTerminalGraph)[0]
    [void](Bind-GraphSession $unresolvedTerminalGraph $unresolvedLaunch `
        $unresolvedLaunch.attemptId 'unresolved-session')
    [void](Mark-GraphUnresolved $unresolvedTerminalGraph $unresolvedLaunch)
    $unresolvedBooked = Get-BookedSlots $unresolvedTerminalGraph
    $unresolvedTerminal = Observe-GraphTerminal $unresolvedTerminalGraph $unresolvedLaunch `
        $unresolvedLaunch.attemptId 'unresolved-session' 'unresolved-terminal' 1
    Check 'GRAPH_AUTHORITATIVE_TERMINAL_RECONCILES_BOOKED_UNRESOLVED' (
        $unresolvedBooked -eq 1 -and $unresolvedTerminal -eq 'TERMINAL' -and
        (Get-BookedSlots $unresolvedTerminalGraph) -eq 0 -and
        (Get-CurrentActive $unresolvedTerminalGraph) -eq 0 -and
        $unresolvedLaunch.ownershipHeld -and $unresolvedLaunch.status -eq 'PENDING'
    )

    $binding = New-Graph 2
    [void](Add-GraphNode $binding 'bind-first' 'A')
    [void](Add-GraphNode $binding 'bind-second' 'B')
    $bindingReservations = @(Reserve-ReadyNodes $binding)
    $firstBinding = @($binding.nodes | Where-Object id -eq 'bind-first')[0]
    $secondBinding = @($binding.nodes | Where-Object id -eq 'bind-second')[0]
    $emptyAttempt = Bind-GraphSession $binding $firstBinding '' 'shared-session'
    $unknownAttempt = Bind-GraphSession $binding $firstBinding 'unknown-attempt' 'shared-session'
    $emptySession = Bind-GraphSession $binding $firstBinding $firstBinding.attemptId ''
    $firstBound = Bind-GraphSession $binding $firstBinding $firstBinding.attemptId 'shared-session'
    $firstActive = Observe-GraphActive $binding $firstBinding $firstBinding.attemptId `
        'shared-session' 'binding-active-first' 1
    $aliasedBinding = Bind-GraphSession $binding $secondBinding $secondBinding.attemptId 'shared-session'
    $unknownTerminal = Observe-GraphTerminal $binding $firstBinding 'unknown-attempt' `
        'shared-session' 'unknown-terminal' 2
    $mismatchedTerminal = Observe-GraphTerminal $binding $firstBinding $firstBinding.attemptId `
        'other-session' 'wrong-session-terminal' 2
    $staleTerminal = Observe-GraphTerminal $binding $firstBinding $firstBinding.attemptId `
        'shared-session' 'stale-terminal' 1
    Check 'GRAPH_BINDING_REJECTS_EMPTY_UNKNOWN_AND_ACTIVE_ALIAS' (
        $bindingReservations.Count -eq 2 -and $emptyAttempt -eq 'REJECTED' -and
        $unknownAttempt -eq 'REJECTED' -and $emptySession -eq 'REJECTED' -and
        $firstBound -eq 'BOUND' -and $firstActive -eq 'ACTIVE' -and
        $aliasedBinding -eq 'REJECTED' -and $unknownTerminal -eq 'REJECTED' -and
        $mismatchedTerminal -eq 'REJECTED' -and $staleTerminal -eq 'REJECTED' -and
        $secondBinding.attemptState -eq 'RESERVED' -and -not $secondBinding.sessionId -and
        (Get-CurrentActive $binding) -eq 1 -and (Get-BookedSlots $binding) -eq 2 -and
        $binding.events.Count -eq 1
    )
    $firstAttemptId = $firstBinding.attemptId
    [void](Complete-GraphNode $binding $firstBinding)
    $secondReuse = Bind-GraphSession $binding $secondBinding $secondBinding.attemptId 'shared-session'
    $secondActive = Observe-GraphActive $binding $secondBinding $secondBinding.attemptId `
        'shared-session' 'reuse-active-second' 1
    $staleEarlierAttempt = Observe-GraphTerminal $binding $secondBinding $firstAttemptId `
        'shared-session' 'stale-earlier-attempt' 99
    $mismatchedSecondTerminal = Observe-GraphTerminal $binding $secondBinding $secondBinding.attemptId `
        'other-session' 'second-wrong-session' 2
    $outOfOrderTerminal = Observe-GraphTerminal $binding $secondBinding $secondBinding.attemptId `
        'shared-session' 'second-out-of-order' 1
    Check 'GRAPH_SEQUENTIAL_SESSION_REUSE_AND_STALE_TERMINAL_NOOP' (
        $secondReuse -eq 'BOUND' -and $secondActive -eq 'ACTIVE' -and
        $staleEarlierAttempt -eq 'REJECTED' -and $mismatchedSecondTerminal -eq 'REJECTED' -and
        $outOfOrderTerminal -eq 'REJECTED' -and $secondBinding.nativeState -eq 'ACTIVE' -and
        $secondBinding.ownershipHeld -and (Get-CurrentActive $binding) -eq 1
    )
    $secondAttemptId = $secondBinding.attemptId
    $secondTerminalId = 'terminal-second-attempt'
    [void](Observe-GraphTerminal $binding $secondBinding $secondAttemptId `
        'shared-session' $secondTerminalId 2)
    $wrongResultAttempt = Collect-GraphResult $binding $secondBinding $firstAttemptId `
        'shared-session' $secondTerminalId 'wrong-result-attempt' 3 'succeeded'
    $wrongResultSession = Collect-GraphResult $binding $secondBinding $secondAttemptId `
        'other-session' $secondTerminalId 'wrong-result-session' 3 'succeeded'
    $wrongResultTerminal = Collect-GraphResult $binding $secondBinding $secondAttemptId `
        'shared-session' 'stale-terminal-id' 'wrong-result-terminal' 3 'succeeded'
    $outOfOrderResult = Collect-GraphResult $binding $secondBinding $secondAttemptId `
        'shared-session' $secondTerminalId 'out-of-order-result' 2 'succeeded'
    $validResult = Collect-GraphResult $binding $secondBinding $secondAttemptId `
        'shared-session' $secondTerminalId 'result-second-attempt' 3 'succeeded'
    $wrongConsumeSession = Consume-GraphResult $binding $secondBinding $secondAttemptId `
        'other-session' $secondTerminalId 'result-second-attempt'
    $secondValidation = Validate-GraphResult $binding $secondBinding $secondAttemptId `
        'shared-session' 'result-second-attempt' $true
    $secondEffects = Reconcile-GraphEffects $binding $secondBinding $secondAttemptId `
        'shared-session' 'result-second-attempt' 'RECONCILED'
    $secondConsume = Consume-GraphResult $binding $secondBinding $secondAttemptId `
        'shared-session' $secondTerminalId 'result-second-attempt'
    [void](Add-GraphNode $binding 'bind-third' 'C')
    $thirdDispatch = @(Reserve-ReadyNodes $binding)
    $thirdBinding = @($binding.nodes | Where-Object id -eq 'bind-third')[0]
    $thirdReuse = Bind-GraphSession $binding $thirdBinding $thirdBinding.attemptId 'shared-session'
    $thirdActive = Observe-GraphActive $binding $thirdBinding $thirdBinding.attemptId `
        'shared-session' 'reuse-active-third' 1
    $duplicateAfterReuse = Consume-GraphResult $binding $secondBinding $secondAttemptId `
        'shared-session' $secondTerminalId 'result-second-attempt'
    Check 'GRAPH_RESULT_IDENTITY_VALIDATION_AND_DUPLICATE_AFTER_REUSE' (
        $wrongResultAttempt -eq 'REJECTED' -and $wrongResultSession -eq 'REJECTED' -and
        $wrongResultTerminal -eq 'REJECTED' -and $outOfOrderResult -eq 'REJECTED' -and
        $validResult -eq 'COLLECTED' -and $wrongConsumeSession -eq 'REJECTED' -and
        $secondValidation -eq 'VALIDATED' -and $secondEffects -eq 'RECONCILED' -and
        $secondConsume -eq 'CONSUMED' -and $thirdDispatch.Count -eq 1 -and
        $thirdReuse -eq 'BOUND' -and $thirdActive -eq 'ACTIVE' -and
        $duplicateAfterReuse -eq 'DUPLICATE_NOOP' -and
        $thirdBinding.nativeState -eq 'ACTIVE' -and $thirdBinding.ownershipHeld -and
        $secondBinding.status -eq 'SUCCESS' -and (Get-CurrentActive $binding) -eq 1
    )

    $dependencies = New-Graph 2
    $parent = Add-GraphNode $dependencies 'parent' 'A'
    [void](Add-GraphNode $dependencies 'dependent' 'B' -Dependencies @('parent'))
    $parentDispatch = @(Reserve-ReadyNodes $dependencies)
    Start-ReservedNodes $dependencies $parentDispatch
    $parentAttemptId = $parent.attemptId
    $parentSessionId = $parent.sessionId
    $parentTerminalId = 'parent-terminal-event'
    $parentResultId = 'parent-result-event'
    [void](Observe-GraphTerminal $dependencies $parent $parentAttemptId `
        $parentSessionId $parentTerminalId 2)
    $beforeConsume = @(Get-ReadyGraphNodes $dependencies)
    Check 'GRAPH_TERMINAL_FREES_SLOT_BUT_HOLDS_OWNER_AND_DEPENDENCY' (
        (Get-CurrentActive $dependencies) -eq 0 -and (Get-BookedSlots $dependencies) -eq 0 -and
        $parent.ownershipHeld -and $parent.status -eq 'RUNNING' -and $beforeConsume.Count -eq 0
    )
    $collectedParent = Collect-GraphResult $dependencies $parent $parentAttemptId `
        $parentSessionId $parentTerminalId $parentResultId 3 'succeeded'
    $unvalidatedConsume = Consume-GraphResult $dependencies $parent $parentAttemptId `
        $parentSessionId $parentTerminalId $parentResultId
    $unvalidatedRetainsOwner = $parent.ownershipHeld -and -not $parent.resultValidated -and
        $parent.status -eq 'RUNNING' -and @(Get-ReadyGraphNodes $dependencies).Count -eq 0
    $parentValidation = Validate-GraphResult $dependencies $parent $parentAttemptId `
        $parentSessionId $parentResultId $true
    $partialEffects = Reconcile-GraphEffects $dependencies $parent $parentAttemptId `
        $parentSessionId $parentResultId 'PARTIAL'
    $partialConsume = Consume-GraphResult $dependencies $parent $parentAttemptId `
        $parentSessionId $parentTerminalId $parentResultId
    $partialRetainsOwner = $parent.ownershipHeld -and $parent.effectsState -eq 'PARTIAL' -and
        $parent.status -eq 'RUNNING' -and @(Get-ReadyGraphNodes $dependencies).Count -eq 0
    $completeEffects = Reconcile-GraphEffects $dependencies $parent $parentAttemptId `
        $parentSessionId $parentResultId 'RECONCILED'
    $firstResult = Consume-GraphResult $dependencies $parent $parentAttemptId `
        $parentSessionId $parentTerminalId $parentResultId
    $duplicateResult = Consume-GraphResult $dependencies $parent $parentAttemptId `
        $parentSessionId $parentTerminalId $parentResultId
    $afterConsume = @(Get-ReadyGraphNodes $dependencies)
    $dependentDispatch = @(Reserve-ReadyNodes $dependencies)
    $duplicateDispatch = @(Reserve-ReadyNodes $dependencies)
    Check 'GRAPH_UNVALIDATED_AND_PARTIAL_EFFECTS_RETAIN_OWNERSHIP' (
        $collectedParent -eq 'COLLECTED' -and $unvalidatedConsume -eq 'REJECTED' -and
        $unvalidatedRetainsOwner -and $parentValidation -eq 'VALIDATED' -and
        $partialEffects -eq 'PARTIAL' -and $partialConsume -eq 'REJECTED' -and $partialRetainsOwner
    )
    Check 'GRAPH_RECONCILED_SUCCESS_AND_DUPLICATE_RESULT_NOOP' ($completeEffects -eq 'RECONCILED' -and
        $firstResult -eq 'CONSUMED' -and
        $duplicateResult -eq 'DUPLICATE_NOOP' -and $parent.consumedCount -eq 1 -and
        $afterConsume.Count -eq 1 -and $afterConsume[0].id -eq 'dependent' -and
        $dependentDispatch.Count -eq 1 -and $duplicateDispatch.Count -eq 0)

    $failedDependencies = New-Graph 2
    $failedParent = Add-GraphNode $failedDependencies 'failed-parent' 'A'
    [void](Add-GraphNode $failedDependencies 'failed-dependent' 'B' -Dependencies @('failed-parent'))
    $failedDispatch = @(Reserve-ReadyNodes $failedDependencies)
    Start-ReservedNodes $failedDependencies $failedDispatch
    $failedCompletion = Complete-GraphNode $failedDependencies $failedParent 'failed'
    Check 'GRAPH_RECONCILED_FAILURE_RELEASES_WITHOUT_DEPENDENT_SUCCESS' (
        $failedCompletion -eq 'CONSUMED' -and $failedParent.status -eq 'FAILED' -and
        -not $failedParent.ownershipHeld -and (Get-CurrentActive $failedDependencies) -eq 0 -and
        @(Get-ReadyGraphNodes $failedDependencies).Count -eq 0
    )

    $undispatched = New-Graph 1
    $neverDispatched = Add-GraphNode $undispatched 'never-dispatched' 'A'
    $undispatchedCompletionRejected = $false
    try { [void](Complete-GraphNode $undispatched $neverDispatched) }
    catch { $undispatchedCompletionRejected = $_.Exception.Message -match 'INVALID_SYNTHETIC_COMPLETION' }
    Check 'GRAPH_UNDISPATCHED_COMPLETION_REJECTED' (
        $undispatchedCompletionRejected -and $neverDispatched.status -eq 'PENDING' -and
        $neverDispatched.attemptState -eq 'UNASSIGNED' -and -not $neverDispatched.ownershipHeld
    )

    $conflicts = New-Graph 4
    [void](Add-GraphNode $conflicts 'writer-a' 'A' -Writer $true -Worktree 'wt-A' -Resources @('shared-X') -Leverage 10)
    [void](Add-GraphNode $conflicts 'same-worktree' 'B' -Writer $true -Worktree 'wt-A' -Resources @('other') -Leverage 9)
    [void](Add-GraphNode $conflicts 'shared-resource' 'C' -Writer $true -Worktree 'wt-B' -Resources @('shared-X') -Leverage 8)
    [void](Add-GraphNode $conflicts 'isolated-writer' 'D' -Writer $true -Worktree 'wt-C' -Resources @('separate') -Leverage 7)
    $safeBatch = @(Reserve-ReadyNodes $conflicts)
    Start-ReservedNodes $conflicts $safeBatch
    $safeIds = @($safeBatch | ForEach-Object id)
    $writerA = @($conflicts.nodes | Where-Object id -eq 'writer-a')[0]
    $writerATerminal = Observe-GraphTerminal $conflicts $writerA $writerA.attemptId `
        $writerA.sessionId 'writer-a-terminal' 2
    $conflictedWhileUnconsumed = @(Get-ReadyGraphNodes $conflicts)
    $writerAResult = Collect-GraphResult $conflicts $writerA $writerA.attemptId `
        $writerA.sessionId 'writer-a-terminal' 'writer-a-result' 3 'succeeded'
    [void](Validate-GraphResult $conflicts $writerA $writerA.attemptId `
        $writerA.sessionId 'writer-a-result' $true)
    [void](Reconcile-GraphEffects $conflicts $writerA $writerA.attemptId `
        $writerA.sessionId 'writer-a-result' 'RECONCILED')
    [void](Consume-GraphResult $conflicts $writerA $writerA.attemptId `
        $writerA.sessionId 'writer-a-terminal' 'writer-a-result')
    $conflictedAfterConsume = @(Get-ReadyGraphNodes $conflicts)
    Check 'GRAPH_WRITER_WORKTREE_SHARED_RESOURCE_OWNERSHIP' (
        ($safeIds -join ',') -eq 'writer-a,isolated-writer' -and
        $writerATerminal -eq 'TERMINAL' -and $writerAResult -eq 'COLLECTED' -and
        (Get-CurrentActive $conflicts) -eq 1 -and $conflictedWhileUnconsumed.Count -eq 0 -and
        @($conflictedAfterConsume | Where-Object id -in @('same-worktree','shared-resource')).Count -eq 2
    )

    $split = New-Graph 1
    $splitNode = Add-GraphNode $split 'split-candidate' 'A'
    $splitBefore = Test-SafeGraphSplit $splitNode
    $splitDispatch = @(Reserve-ReadyNodes $split)
    Start-ReservedNodes $split $splitDispatch
    $splitDuring = Test-SafeGraphSplit $splitNode
    $splitTerminal = Observe-GraphTerminal $split $splitNode $splitNode.attemptId `
        $splitNode.sessionId 'split-terminal' 2
    $splitTerminalUnconsumed = Test-SafeGraphSplit $splitNode
    $splitResult = Collect-GraphResult $split $splitNode $splitNode.attemptId `
        $splitNode.sessionId 'split-terminal' 'split-result' 3 'succeeded'
    [void](Validate-GraphResult $split $splitNode $splitNode.attemptId `
        $splitNode.sessionId 'split-result' $true)
    [void](Reconcile-GraphEffects $split $splitNode $splitNode.attemptId `
        $splitNode.sessionId 'split-result' 'RECONCILED')
    [void](Consume-GraphResult $split $splitNode $splitNode.attemptId `
        $splitNode.sessionId 'split-terminal' 'split-result')
    Check 'GRAPH_SPLIT_ONLY_UNASSIGNED_OR_RECONCILED' ($splitBefore -and
        -not $splitDuring -and $splitTerminal -eq 'TERMINAL' -and $splitResult -eq 'COLLECTED' -and
        -not $splitTerminalUnconsumed -and (Test-SafeGraphSplit $splitNode))

    $duplicateEffect = New-Graph 2
    $originalEffect = Add-GraphNode $duplicateEffect 'original-effect' 'A' -Effect 'same-effect'
    $originalDispatch = @(Reserve-ReadyNodes $duplicateEffect)
    Start-ReservedNodes $duplicateEffect $originalDispatch
    $originalCompletion = Complete-GraphNode $duplicateEffect $originalEffect
    $duplicateRejected = $false
    try { [void](Add-GraphNode $duplicateEffect 'renamed-effect' 'B' -Effect 'same-effect') }
    catch { $duplicateRejected = $_.Exception.Message -match 'DUPLICATE_EFFECT' }
    Check 'GRAPH_DUPLICATE_EFFECT_REJECTED_AFTER_LEGITIMATE_ATTEMPT' (
        $originalDispatch.Count -eq 1 -and $originalCompletion -eq 'CONSUMED' -and
        $originalEffect.status -eq 'SUCCESS' -and $duplicateRejected
    )

    Write-Output 'ADAPTIVE CONCURRENCY QUALIFICATION: PASS (static contracts + synthetic transition oracle; live Kael scheduling/native fan-out not tested)'
    exit 0
} catch {
    Write-Output ('EVIDENCE: ' + $_.Exception.Message)
    Write-Output 'ADAPTIVE CONCURRENCY QUALIFICATION: FAIL'
    exit 1
}
