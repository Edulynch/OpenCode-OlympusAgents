[CmdletBinding()]
param(
    [Parameter(Mandatory)][Net.Http.HttpClient]$Client,
    [Parameter(Mandatory)][string]$Base,
    [Parameter(Mandatory)][string]$AppRoot,
    [Parameter(Mandatory)][hashtable]$Cases,
    [Parameter(Mandatory)][int]$ModelPort,
    [Parameter(Mandatory)][int]$TimeoutSeconds
)
# Ephemeral maintainer-owned qualification only. No model receives this
# authenticated transport or the runner's task bindings.
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '../owned-process-tree-cleanup.ps1')

function Require-C5([bool]$Condition, [string]$Reason) {
    if (-not $Condition) { throw "OA242_C5_FAIL: $Reason" }
}
function Get-C5Field($Object, [string]$Name) {
    if ($null -ne $Object) {
        $property = $Object.PSObject.Properties[$Name]
        if ($null -ne $property) { return $property.Value }
    }
}
Require-C5 ($env:GITHUB_ACTIONS -ceq 'true' -and
    $Base -cmatch '^http://127\.0\.0\.1:[0-9]+$' -and
    $TimeoutSeconds -ge 15 -and $TimeoutSeconds -le 180) 'ephemeral loopback fixture only'
$fixtureParent = [IO.Path]::GetFullPath((Split-Path -Parent $AppRoot))
$expectedPrefix = (Join-Path ([IO.Path]::GetFullPath([IO.Path]::GetTempPath())) 'opencode').TrimEnd('\','/') + [IO.Path]::DirectorySeparatorChar
Require-C5 ($fixtureParent.StartsWith($expectedPrefix, [StringComparison]::OrdinalIgnoreCase) -and
    (Split-Path -Leaf $fixtureParent) -cmatch '^oa121-native-api-[a-f0-9]{32}$' -and
    (Split-Path -Leaf $AppRoot) -ceq 'app') 'unexpected fixture root'
$query = 'location%5Bdirectory%5D=' + [Uri]::EscapeDataString($AppRoot)
$caseNames = @('OA242_C5_TARGET','OA242_C5_SIBLING','OA242_C5_FOREIGN')
Require-C5 ($Cases.Count -eq $caseNames.Count -and
    @($caseNames | Where-Object { -not $Cases.ContainsKey($_) }).Count -eq 0) 'unexpected canned cases'

$clock = [Diagnostics.Stopwatch]::StartNew()
$ready = $false
do {
    try {
        $response = $Client.GetAsync("http://127.0.0.1:$ModelPort/health").GetAwaiter().GetResult()
        $ready = $response.IsSuccessStatusCode
        $response.Dispose()
    } catch [Net.Http.HttpRequestException] { }
    if (-not $ready) { Start-Sleep -Milliseconds 100 }
} while (-not $ready -and $clock.Elapsed.TotalSeconds -lt $TimeoutSeconds)
Require-C5 $ready 'loopback provider unavailable'
$plugins = (Get-Json $Client "$Base/api/plugin?$query").data
Require-C5 (@($plugins | Where-Object { $_.id -ceq 'olympus.shell-deadline' }).Count -eq 0) 'C5 must not rely on C4 activation'

function New-C5Session([string]$Agent, [string]$ParentId) {
    # Bind a fresh fixture-owned ID before creation, as in the qualified C2
    # root. Never use a returned ID alone to establish the intended identity.
    $expectedId = 'ses_oa242_c5_' + [guid]::NewGuid().ToString('N')
    $body = @{ id=$expectedId; agent=$Agent; title='OA242 C5 isolated fixture'; model=@{providerID='oa121local'; id='reader'} }
    if ($ParentId) { $body.parentID = $ParentId } else { $body.location = @{directory=$AppRoot} }
    $session = (Post-Json $Client "$Base/api/session" $body).data
    $role = if ($ParentId) { "$Agent child" } else { "$Agent root" }
    Require-C5 ($null -ne $session) "fixture session response missing ($role)"
    Require-C5 ((Get-C5Field $session 'id') -ceq $expectedId) "fixture session ID mismatch ($role)"
    Require-C5 ((Get-C5Field $session 'agent') -ceq $Agent) "fixture agent mismatch ($role)"
    $observedParent = Get-C5Field $session 'parentID'
    if ($ParentId) {
        Require-C5 ($observedParent -ceq $ParentId) "fixture parent identity mismatch ($role)"
    } else {
        Require-C5 (-not $observedParent) "fixture root unexpectedly has a parent ($role)"
    }
    Require-C5 ((Get-C5Field (Get-C5Field $session 'location') 'directory') -ceq $AppRoot) "fixture location mismatch ($role)"
    $observedModel = Get-C5Field $session 'model'
    Require-C5 ((Get-C5Field $observedModel 'providerID') -ceq 'oa121local') "fixture provider mismatch ($role)"
    Require-C5 ((Get-C5Field $observedModel 'id') -ceq 'reader') "fixture model mismatch ($role)"
    return $session
}

function New-C5Grant($Session, [string]$Task, [string]$RootId) {
    $argsValue = $Cases[$Task]
    Require-C5 ($argsValue.workdir -ceq $AppRoot -and $argsValue.description -ceq $Task -and
        $argsValue.background -eq $true -and $argsValue.timeout -eq 60000 -and
        $argsValue.command -cmatch '^pwsh -NoProfile -NonInteractive -EncodedCommand [A-Za-z0-9+/=]+$') 'invalid canned shell grant'
    # The runner creates this mapping before prompting the child. ParentID,
    # an agent name and a model-supplied task label alone are not grants.
    return @{
        Task=$Task; RootId=$RootId; SessionId=$Session.id
        ParentId=[string](Get-C5Field $Session 'parentID'); Location=$AppRoot; Command=$argsValue.command
    }
}

$rootSession = New-C5Session 'kael' ''
$targetSession = New-C5Session 'kovan' $rootSession.id
$siblingSession = New-C5Session 'kovan' $rootSession.id
$foreignSession = New-C5Session 'kovan' ''
$grants = @{
    OA242_C5_TARGET=(New-C5Grant $targetSession 'OA242_C5_TARGET' $rootSession.id)
    OA242_C5_SIBLING=(New-C5Grant $siblingSession 'OA242_C5_SIBLING' $rootSession.id)
    OA242_C5_FOREIGN=(New-C5Grant $foreignSession 'OA242_C5_FOREIGN' $foreignSession.id)
}
$sessionIds = @($rootSession.id, $targetSession.id, $siblingSession.id, $foreignSession.id)
Require-C5 (@($sessionIds | Select-Object -Unique).Count -eq 4) 'fixture session IDs not distinct'

function Read-C5LiveBinding($Grant) {
    $sid = [Uri]::EscapeDataString($Grant.SessionId)
    $session = (Get-Json $Client "$Base/api/session/$sid").data
    Require-C5 ($session.id -ceq $Grant.SessionId -and $session.location.directory -ceq $Grant.Location -and
        [string](Get-C5Field $session 'parentID') -ceq $Grant.ParentId) 'fixture session changed'
    $messages = @((Get-Json $Client "$Base/api/session/$sid/message").data)
    $calls = @($messages | Where-Object { $_.type -ceq 'assistant' } |
        ForEach-Object { $_.content } | Where-Object { $_.type -ceq 'tool' -and $_.name -ceq 'shell' })
    Require-C5 ($calls.Count -le 1) 'ambiguous native shell calls'
    if ($calls.Count -eq 0) { return $null }
    $call = $calls[0]
    $state = $call.state
    if ($state.status -ceq 'error') { throw 'OA242_C5_FAIL: fixture shell returned an error' }
    if ($state.status -cne 'completed') { return $null }
    $raw = Get-C5Field $state 'input'
    $metadata = Get-C5Field $state 'metadata'
    $nativeShellId = [string](Get-C5Field $metadata 'shellID')
    Require-C5 ($raw.command -ceq $Grant.Command -and $raw.workdir -ceq $Grant.Location -and
        $raw.description -ceq $Grant.Task -and $raw.background -eq $true -and $raw.timeout -eq 60000 -and
        (Get-C5Field $metadata 'status') -ceq 'running' -and $nativeShellId.StartsWith('sh_')) 'native call does not match fixture grant'
    $jobs = @((Get-Json $Client "$Base/api/experimental/job?sessionID=$sid&descendants=false&kind=shell&status=running").data)
    Require-C5 ($jobs.Count -le 1) 'ambiguous job inventory for exact fixture task'
    if ($jobs.Count -eq 0) { return $null }
    $job = $jobs[0]
    $shell = (Get-Json $Client "$Base/api/shell/$([Uri]::EscapeDataString($nativeShellId))?$query").data
    Require-C5 ($job.kind -ceq 'shell' -and $job.status -ceq 'running' -and
        $job.sessionID -ceq $Grant.SessionId -and $job.shellID -ceq $nativeShellId -and
        $job.command -ceq $Grant.Command -and -not [string]::IsNullOrWhiteSpace([string]$job.id) -and
        $shell.id -ceq $nativeShellId -and $shell.status -ceq 'running' -and
        $shell.command -ceq $Grant.Command -and
        [string]::Equals([IO.Path]::GetFullPath($shell.cwd), [IO.Path]::GetFullPath($Grant.Location), [StringComparison]::OrdinalIgnoreCase) -and
        (Get-C5Field $shell.metadata 'sessionID') -ceq $Grant.SessionId -and
        (Get-C5Field $shell.metadata 'callID') -ceq $call.id -and
        [long]$job.time.started -gt 0 -and [long]$shell.time.started -gt 0) 'native job/shell/call identity mismatch'
    return @{
        Task=$Grant.Task; RootId=$Grant.RootId; ParentId=$Grant.ParentId; SessionId=$Grant.SessionId
        Location=$Grant.Location; Command=$Grant.Command; CallId=$call.id
        JobId=$job.id; NativeShellId=$nativeShellId; JobStarted=[long]$job.time.started
        ShellStarted=[long]$shell.time.started; Status=$shell.status
    }
}

function Read-C5Shell($Receipt) {
    $record = (Get-Json $Client "$Base/api/shell/$([Uri]::EscapeDataString($Receipt.NativeShellId))?$query").data
    Require-C5 ($record.id -ceq $Receipt.NativeShellId -and $record.command -ceq $Receipt.Command -and
        [string]::Equals([IO.Path]::GetFullPath($record.cwd), [IO.Path]::GetFullPath($Receipt.Location), [StringComparison]::OrdinalIgnoreCase) -and
        [long]$record.time.started -eq $Receipt.ShellStarted -and
        (Get-C5Field $record.metadata 'sessionID') -ceq $Receipt.SessionId -and
        (Get-C5Field $record.metadata 'callID') -ceq $Receipt.CallId) 'native shell identity changed'
    return $record
}

function Get-C5Decision($Receipt, $Observed) {
    if ($null -eq $Receipt -or $null -eq $Observed) { return 'UNKNOWN' }
    foreach ($field in @('Task','RootId','ParentId','SessionId','Location','Command','CallId','JobId','NativeShellId','JobStarted','ShellStarted')) {
        if (-not $Receipt.ContainsKey($field) -or -not $Observed.ContainsKey($field) -or
            $null -eq $Receipt[$field] -or $null -eq $Observed[$field] -or
            $Receipt[$field] -cne $Observed[$field]) { return 'IDENTITY_MISMATCH' }
    }
    if ($Observed.Status -cne 'running') { return 'TERMINAL_OR_UNKNOWN' }
    return 'MATCH'
}

function Read-C5Marker([string]$Name) {
    $path = Join-Path $AppRoot ($Name + '.json')
    Require-C5 (Test-Path -LiteralPath $path -PathType Leaf) 'fixture process marker missing'
    $item = Get-Content -LiteralPath $path -Raw | ConvertFrom-Json
    Require-C5 ([int]$item.pid -gt 0 -and [long]$item.started -gt 0) 'invalid fixture process identity'
    return $item
}
function Test-C5Running($Expected) {
    $process = $null
    try {
        try { $process = [Diagnostics.Process]::GetProcessById([int]$Expected.pid) }
        catch [ArgumentException] { return $false }
        Require-C5 ($null -ne $process) 'process lookup inconclusive'
        $identity = Get-ProcessIdentity $process
        Require-C5 ($identity.Id -eq [int]$Expected.pid) 'process PID mismatch'
        if (-not (Test-ProcessCreationMatch $identity.StartTicks ([long]$Expected.started))) { return $false }
        return (-not $identity.HasExited)
    } finally {
        if ($null -ne $process) { $process.Dispose() }
    }
}

# Start both unrelated controls first so their simultaneous survival can be
# checked after cancelling only the target. Each command has a natural exit.
foreach ($name in @('OA242_C5_SIBLING','OA242_C5_FOREIGN','OA242_C5_TARGET')) {
    $grant = $grants[$name]
    $sid = [Uri]::EscapeDataString($grant.SessionId)
    $null = Post-Json $Client "$Base/api/session/$sid/prompt" @{text=$name}
}
$receipts = @{}
$markers = @{}
$clock.Restart()
do {
    foreach ($name in $caseNames) {
        if ($receipts.ContainsKey($name)) { continue }
        $grant = $grants[$name]
        $binding = Read-C5LiveBinding $grant
        if ($null -eq $binding -or -not (Test-Path -LiteralPath (Join-Path $AppRoot ($name + '.json')) -PathType Leaf)) { continue }
        $marker = Read-C5Marker $name
        Require-C5 (Test-C5Running $marker) 'fixture command exited before ownership evidence'
        $receipts[$name] = $binding
        $markers[$name] = $marker
    }
    $childReady = Test-Path -LiteralPath (Join-Path $AppRoot 'OA242_C5_TARGET_CHILD.json') -PathType Leaf
    if ($receipts.Count -eq 3 -and $childReady) { break }
    Start-Sleep -Milliseconds 100
} while ($clock.Elapsed.TotalSeconds -lt $TimeoutSeconds)
Require-C5 ($receipts.Count -eq 3 -and $childReady) 'missing native job or descendant ownership evidence'
Require-C5 (@($receipts.Values | ForEach-Object JobId | Select-Object -Unique).Count -eq 3 -and
    @($receipts.Values | ForEach-Object NativeShellId | Select-Object -Unique).Count -eq 3) 'ambiguous native job/shell IDs'
$target = $receipts['OA242_C5_TARGET']
$childMarker = Read-C5Marker 'OA242_C5_TARGET_CHILD'
$targetMarker = $markers['OA242_C5_TARGET']
Require-C5 ($childMarker.parentPid -eq $targetMarker.pid -and
    (Test-ProcessCreationMatch ([long]$childMarker.parentStarted) ([long]$targetMarker.started)) -and
    (Test-C5Running $childMarker)) 'target descendant identity not established'
Write-Output 'OA242_C5_NATIVE_BINDING: FIXTURE_GRANT; EXACT_SESSION; CALL; JOB; SHELL; IDENTIFIED_DESCENDANT'

# These are negative decisions of the fixture verifier, not native endpoint
# authorization tests. Never submit a foreign/unknown/stale job ID.
Require-C5 ((Get-C5Decision $target $receipts['OA242_C5_SIBLING']) -ceq 'IDENTITY_MISMATCH') 'sibling task accepted'
Require-C5 ((Get-C5Decision $target $receipts['OA242_C5_FOREIGN']) -ceq 'IDENTITY_MISMATCH') 'foreign root accepted'
Require-C5 ((Get-C5Decision $target $null) -ceq 'UNKNOWN') 'unknown target accepted'
foreach ($field in @('JobStarted','ShellStarted','CallId','JobId','NativeShellId','SessionId','Task')) {
    $stale = $target.Clone()
    $stale[$field] = if ($field -in @('JobStarted','ShellStarted')) { [long]$stale[$field] + 1 } else { [string]$stale[$field] + '-mismatch' }
    Require-C5 ((Get-C5Decision $target $stale) -ceq 'IDENTITY_MISMATCH') "stale/reused $field accepted"
}
$terminal = $target.Clone()
$terminal.Status = 'killed'
Require-C5 ((Get-C5Decision $target $terminal) -ceq 'TERMINAL_OR_UNKNOWN') 'terminal receipt accepted'
Write-Output 'OA242_C5_FIXTURE_NEGATIVES: SIBLING; FOREIGN; UNKNOWN; STALE; REUSED; TERMINAL; NO_CANCEL_REQUESTS'

# Re-read the exact live native record immediately before the only cancel
# request. The endpoint has no atomic compare-and-cancel grant parameter.
# This disposable single-writer harness does not prove a production race guard.
$live = Read-C5LiveBinding $grants['OA242_C5_TARGET']
Require-C5 ((Get-C5Decision $target $live) -ceq 'MATCH') 'target identity changed before cancel'
foreach ($name in $caseNames) {
    Require-C5 ((Read-C5Shell $receipts[$name]).status -ceq 'running' -and (Test-C5Running $markers[$name])) 'fixture not running before cancel'
}
Require-C5 (([DateTime]::UtcNow.Ticks - [long]$targetMarker.started) -lt (20 * [TimeSpan]::TicksPerSecond) -and
    (Test-C5Running $childMarker)) 'target lifetime no longer leaves a bounded observation window'
$cancelAt = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
$cancelRequest = [Net.Http.HttpRequestMessage]::new([Net.Http.HttpMethod]::Post,
    "$Base/api/experimental/job/$([Uri]::EscapeDataString($target.JobId))/cancel")
try {
    $response = $Client.SendAsync($cancelRequest).GetAwaiter().GetResult()
    try { Require-C5 ([int]$response.StatusCode -eq 204) 'native cancellation not acknowledged' }
    finally { $response.Dispose() }
} finally { $cancelRequest.Dispose() }
Write-Output 'OA242_C5_CANCEL_ACK: HTTP_204 (not termination evidence)'

$clock.Restart()
$stopped = $false
do {
    $targetShell = Read-C5Shell $target
    $stopped = $targetShell.status -ceq 'killed' -and
        -not (Test-C5Running $targetMarker) -and -not (Test-C5Running $childMarker)
    if ($stopped) { break }
    Require-C5 ($targetShell.status -in @('running','killed')) 'target did not reach native killed state'
    Start-Sleep -Milliseconds 100
} while ($clock.ElapsedMilliseconds -lt 8000)
Require-C5 ($stopped -and [long]$targetShell.time.completed -ge $cancelAt -and
    ([DateTime]::UtcNow.Ticks - [long]$targetMarker.started) -lt (29000 * [TimeSpan]::TicksPerMillisecond) -and
    -not (Test-Path -LiteralPath (Join-Path $AppRoot 'OA242_C5_TARGET.finished'))) 'termination not confirmed before natural exit'
foreach ($name in @('OA242_C5_SIBLING','OA242_C5_FOREIGN')) {
    Require-C5 ((Read-C5Shell $receipts[$name]).status -ceq 'running' -and (Test-C5Running $markers[$name])) 'unrelated control did not survive cancellation'
}
$observedMs = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() - $cancelAt
Write-Output "OA242_C5_NATIVE_CANCEL: KILLED; OWN_COMMAND_AND_DESCENDANT_STOPPED; BOTH_CONTROLS_RUNNING; observation_ms=$observedMs"

# No retry or second cancel. Observe both finite controls to their own
# terminal state; preserve earlier target effects rather than claim rollback.
$clock.Restart()
do {
    $remaining = 0
    foreach ($name in @('OA242_C5_SIBLING','OA242_C5_FOREIGN')) {
        $record = Read-C5Shell $receipts[$name]
        if ($record.status -ceq 'running') { $remaining++; continue }
        Require-C5 ($record.status -ceq 'exited' -and $record.exit -eq 0 -and
            -not (Test-C5Running $markers[$name]) -and
            (Test-Path -LiteralPath (Join-Path $AppRoot ($name + '.finished')) -PathType Leaf)) 'control did not complete naturally'
    }
    if ($remaining -eq 0) { break }
    Start-Sleep -Milliseconds 200
} while ($clock.Elapsed.TotalSeconds -lt $TimeoutSeconds)
Require-C5 ($remaining -eq 0 -and -not (Test-C5Running $targetMarker) -and
    -not (Test-C5Running $childMarker) -and
    -not (Test-Path -LiteralPath (Join-Path $AppRoot 'OA242_C5_TARGET.finished'))) 'terminal fixture process evidence incomplete'
$terminal.Status = (Read-C5Shell $target).status
Require-C5 ((Get-C5Decision $target $terminal) -ceq 'TERMINAL_OR_UNKNOWN') 'actual terminal target became eligible again'
Write-Output 'OA242_C5_CONTROLS: BOTH_NATURAL_EXIT; TARGET_STILL_STOPPED; NO_RETRY'

$messages = @((Get-Json $Client "$Base/api/session/$([Uri]::EscapeDataString($target.SessionId))/message").data)
$notices = @($messages | Where-Object {
    $_.type -ceq 'synthetic' -and (Get-C5Field (Get-C5Field $_ 'metadata') 'source') -ceq 'shell' -and
    (Get-C5Field (Get-C5Field $_ 'metadata') 'jobID') -ceq $target.JobId -and
    (Get-C5Field (Get-C5Field $_ 'metadata') 'shellID') -ceq $target.NativeShellId -and
    (Get-C5Field (Get-C5Field $_ 'metadata') 'state') -ceq 'cancelled'
})
Require-C5 ($notices.Count -le 1) 'duplicate cancellation notices'
Write-Output "OA242_C5_CANCEL_NOTICE_COUNT: $($notices.Count) (observation only; C6 reconciliation not qualified)"
Write-Output 'OA242_NATIVE_JOB_CANCELLATION_C5A: PASS (fixture-owned exact shell job; observed termination; unrelated sibling/root controls; production task authority NOT_QUALIFIED)'
