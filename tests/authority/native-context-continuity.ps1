[CmdletBinding()]
param(
    [Parameter(Mandatory)][Net.Http.HttpClient]$Client,
    [Parameter(Mandatory)][string]$Base,
    [Parameter(Mandatory)][string]$AppRoot,
    [Parameter(Mandatory)][int]$ModelPort,
    [Parameter(Mandatory)][int]$TimeoutSeconds
)
# Fixture-only transport evidence. The canned provider has no hidden copy of
# the assignment and performs no file operations.
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Require-OA240([bool]$Condition, [string]$Reason) {
    if (-not $Condition) { throw "OA240_CONTEXT_FAIL: $Reason" }
}
function Get-OA240Field($Object, [string]$Name) {
    if ($null -ne $Object) {
        $property = $Object.PSObject.Properties[$Name]
        if ($null -ne $property) { return $property.Value }
    }
}
function Get-OA240Messages([string]$SessionID) {
    # V2 defaults to descending message sequence. This fixture evaluates
    # launch before re-delivery; never infer order from a default page.
    $messages = @((Get-Json $Client "$Base/api/session/${SessionID}/message?order=asc&limit=200").data)
    Require-OA240 ($messages.Count -lt 200) 'bounded history page exhausted'
    return ,$messages
}
function Get-OA240SubagentCalls($Messages) {
    return ,@($Messages | Where-Object { $_.type -ceq 'assistant' } |
        ForEach-Object { $_.content } | Where-Object { $_.type -ceq 'tool' -and $_.name -ceq 'subagent' })
}
function Wait-OA240Idle([string]$SessionID) {
    $request = [Net.Http.HttpRequestMessage]::new(
        [Net.Http.HttpMethod]::Post, "$Base/api/experimental/session/$SessionID/wait")
    try {
        $reply = $Client.SendAsync($request).GetAwaiter().GetResult()
        try { Require-OA240 ([int]$reply.StatusCode -eq 204) 'bounded native wait did not complete' }
        finally { $reply.Dispose() }
    } finally { $request.Dispose() }
    $state = (Get-Json $Client "$Base/api/session/$SessionID").data
    Require-OA240 ($state.id -ceq $SessionID -and
        $state.location.directory -ceq $AppRoot -and
        $state.model.providerID -ceq 'oa121local' -and $state.model.id -ceq 'reader' -and
        $null -ne (Get-OA240Field $state.time 'idle') -and
        $null -ne (Get-OA240Field $state.time 'busy') -and
        (Get-OA240Field $state.time 'idle') -ge (Get-OA240Field $state.time 'busy')) 'fixture session not reconciled idle'
}
function Assert-OA240History([string]$SessionID, [int]$Count) {
    $messages = Get-OA240Messages $SessionID
    $assignments = @($messages | Where-Object {
        $_.type -ceq 'user' -and $_.text.Contains($assignment)
    })
    Require-OA240 ($assignments.Count -eq $Count) 'original assignment history missing, changed or duplicated'
}
function Assert-OA240Probe([string]$SessionID, [string]$Label, [string]$Expected) {
    $null = Post-Json $Client "$Base/api/session/$SessionID/prompt" @{text="OA240_PROBE:$Label"}
    $watch = [Diagnostics.Stopwatch]::StartNew()
    do {
        $messages = Get-OA240Messages $SessionID
        $expectedText = "OA240_PROBE_RESULT:$($Label):$Expected"
        $reports = @($messages | Where-Object { $_.type -ceq 'assistant' -and
            (Get-OA240Field $_.time 'completed') } |
            ForEach-Object { $_.content } | Where-Object { $_.type -ceq 'text' -and
                $_.text.StartsWith("OA240_PROBE_RESULT:$($Label):", [StringComparison]::Ordinal) })
        if ($reports.Count -gt 0) { break }
        Start-Sleep -Milliseconds 100
    } while ($watch.Elapsed.TotalSeconds -lt $TimeoutSeconds)
    Require-OA240 ($reports.Count -eq 1 -and $reports[0].text -ceq $expectedText) "actual model-request assignment visibility mismatch ($Label)"
    Wait-OA240Idle $SessionID
    $visibility = if ($Expected -ceq 'ABSENT') { 'ABSENT' } else { 'EXACT' }
    Write-Output "OA240_CONTEXT_PROBE: $Label $visibility"
}
function Invoke-OA240Compaction([string]$SessionID) {
    Wait-OA240Idle $SessionID
    $item = (Post-Json $Client "$Base/api/session/$SessionID/compact" @{}).data
    Require-OA240 ($item.type -ceq 'compaction' -and $item.sessionID -ceq $SessionID -and
        $item.id -clike 'msg_*') 'manual compaction admission identity missing'
    $watch = [Diagnostics.Stopwatch]::StartNew()
    do {
        $messages = Get-OA240Messages $SessionID
        $record = @($messages | Where-Object { $_.type -ceq 'compaction' -and $_.id -ceq $item.id })
        Require-OA240 ($record.Count -le 1) 'duplicate compaction record'
        if ($record.Count -eq 1) {
            Require-OA240 ($record[0].status -cne 'failed') 'actual native compaction failed'
            if ($record[0].status -ceq 'completed') { break }
        }
        Start-Sleep -Milliseconds 100
    } while ($watch.Elapsed.TotalSeconds -lt $TimeoutSeconds)
    Require-OA240 ($record.Count -eq 1 -and $record[0].status -ceq 'completed' -and
        $record[0].reason -ceq 'manual' -and -not $record[0].summary.Contains($assignment)) 'actual lossy manual compaction not established'
    Wait-OA240Idle $SessionID
    $contextMessages = @((Get-Json $Client "$Base/api/session/$SessionID/context").data)
    Require-OA240 (@($contextMessages | Where-Object {
        $_.type -ceq 'user' -and $_.text.Contains($assignment)
    }).Count -eq 0) 'original user assignment still present in compacted active context'
}
function Wait-OA240Delegation([int]$ExpectedCalls) {
    $watch = [Diagnostics.Stopwatch]::StartNew()
    $nativeChildID = ''
    $reports = @()
    $calls = @()
    do {
        $messages = Get-OA240Messages $parentID
        $calls = Get-OA240SubagentCalls $messages
        Require-OA240 ($calls.Count -le $ExpectedCalls) 'duplicate native subagent calls'
        if ($calls.Count -eq $ExpectedCalls) {
            Require-OA240 ($calls[-1].state.status -cne 'error') 'native subagent call failed'
            if ($calls[-1].state.status -ceq 'completed') {
                $nativeChildID = [string](Get-OA240Field $calls[-1].state.metadata 'sessionID')
                if ($nativeChildID -clike 'ses_*') {
                    $reports = @($messages | Where-Object { $_.type -ceq 'synthetic' -and
                        (Get-OA240Field (Get-OA240Field $_ 'metadata') 'source') -ceq 'subagent' -and
                        (Get-OA240Field (Get-OA240Field $_ 'metadata') 'childID') -ceq $nativeChildID -and
                        $_.text -match 'state="completed"' -and
                        $_.text.Contains('OA240 fixture acknowledged; no file operation.') })
                    if ($reports.Count -eq $ExpectedCalls) { break }
                    Require-OA240 ($reports.Count -le $ExpectedCalls) 'duplicate completed native child reports'
                }
            }
        }
        Start-Sleep -Milliseconds 100
    } while ($watch.Elapsed.TotalSeconds -lt $TimeoutSeconds)
    Require-OA240 ($calls.Count -eq $ExpectedCalls -and $calls[-1].state.status -ceq 'completed' -and
        -not [string]::IsNullOrWhiteSpace($nativeChildID) -and $reports.Count -eq $ExpectedCalls) 'native delegation/result not reconciled'
    Require-OA240 ((Get-OA240Field $calls[-1].state.input 'prompt') -ceq $assignment) 'native delegation changed exact assignment'
    Wait-OA240Idle $nativeChildID
    Wait-OA240Idle $parentID
    return $nativeChildID
}

Require-OA240 ($env:GITHUB_ACTIONS -ceq 'true' -and $Base -cmatch '^http://127\.0\.0\.1:[0-9]+$' -and
    $TimeoutSeconds -ge 15 -and $TimeoutSeconds -le 180) 'ephemeral loopback fixture only'
$watch = [Diagnostics.Stopwatch]::StartNew()
$ready = $false
do {
    try {
        $reply = $Client.GetAsync("http://127.0.0.1:$ModelPort/health").GetAwaiter().GetResult()
        $ready = $reply.IsSuccessStatusCode
        $reply.Dispose()
    } catch [Net.Http.HttpRequestException] { }
    if (-not $ready) { Start-Sleep -Milliseconds 100 }
} while (-not $ready -and $watch.Elapsed.TotalSeconds -lt $TimeoutSeconds)
Require-OA240 $ready 'local provider unavailable'

$nonce = [guid]::NewGuid().ToString('N')
$parentID = 'ses_oa240_' + $nonce
$assignment = @(
    'OA240_ASSIGNMENT_BEGIN'
    "TASK_ID: OA240_$nonce"
    "TARGET: $AppRoot; disposable Git fixture"
    'OBJECTIVE: Illustrative two-file update; transport witness only'
    'WRITE_SCOPE: FILE_WRITE; update example-a.txt and example-b.txt only'
    'CONSTRAINTS: Synthetic example; do not execute file changes; no real authority implied'
    'ACCEPTANCE: Preserve the exact six-block assignment during the witness'
    'OA240_ASSIGNMENT_END'
) -join "`n"
$digest = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData(
    [Text.Encoding]::UTF8.GetBytes($assignment)))
$parent = (Post-Json $Client "$Base/api/session" @{
    id=$parentID; agent='kael'; title='OA240 native context witness'
    model=@{providerID='oa121local'; id='reader'}
    location=@{directory=$AppRoot}
}).data
Require-OA240 ($parent.id -ceq $parentID -and $parent.agent -ceq 'kael' -and
    $parent.location.directory -ceq $AppRoot -and -not (Get-OA240Field $parent 'parentID') -and
    $parent.model.providerID -ceq 'oa121local' -and $parent.model.id -ceq 'reader') 'parent identity mismatch'
$null = Post-Json $Client "$Base/api/session/$parentID/prompt" @{text="OA240_LAUNCH`n$assignment"}
$childID = Wait-OA240Delegation 1
$child = (Get-Json $Client "$Base/api/session/$childID").data
Require-OA240 ($child.id -ceq $childID -and $child.parentID -ceq $parentID -and $child.agent -ceq 'kovan' -and
    $child.location.directory -ceq $AppRoot -and $child.model.providerID -ceq 'oa121local' -and
    $child.model.id -ceq 'reader') 'native child identity mismatch'
Assert-OA240History $parentID 1
Assert-OA240History $childID 1
Assert-OA240Probe $parentID 'BASE_PARENT' $digest
Assert-OA240Probe $childID 'BASE_CHILD' $digest

Invoke-OA240Compaction $childID
Assert-OA240History $childID 1
Assert-OA240Probe $parentID 'CHILD_COMPACT_PARENT' $digest
Assert-OA240Probe $childID 'CHILD_COMPACT_CHILD' 'ABSENT'

# The parent still sees the original block and native launch result. A
# scripted local-provider turn re-delivers once via the actual subagent tool.
Wait-OA240Idle $parentID
$null = Post-Json $Client "$Base/api/session/$parentID/prompt" @{text='OA240_REDELIVER'}
$continued = Wait-OA240Delegation 2
Require-OA240 ($continued -ceq $childID) 'redelivery created a replacement child'
$boundCalls = Get-OA240SubagentCalls (Get-OA240Messages $parentID)
Require-OA240 ($boundCalls.Count -eq 2) 'expected exactly one launch and one redelivery'
Require-OA240 (-not [string]::IsNullOrWhiteSpace([string]$boundCalls[0].id) -and
    -not [string]::IsNullOrWhiteSpace([string]$boundCalls[1].id) -and
    $boundCalls[0].id -cne $boundCalls[1].id) 'original native call identities missing or duplicated'
Require-OA240 (-not (Get-OA240Field $boundCalls[0].state.input 'sessionID') -and
    (Get-OA240Field $boundCalls[1].state.input 'sessionID') -ceq $childID) 'launch/redelivery input identity mismatch'
foreach ($boundCall in $boundCalls) {
    Require-OA240 ($boundCall.state.status -ceq 'completed' -and
        (Get-OA240Field $boundCall.state.metadata 'sessionID') -ceq $childID -and
        (Get-OA240Field $boundCall.state.input 'prompt') -ceq $assignment) 'original native call binding mismatch'
}
$originalCallIDs = @($boundCalls[0].id, $boundCalls[1].id)
Assert-OA240History $childID 2
Assert-OA240Probe $childID 'RECOVERED_CHILD' $digest

Invoke-OA240Compaction $parentID
Assert-OA240History $parentID 1
Assert-OA240Probe $parentID 'PARENT_COMPACT_PARENT' 'ABSENT'
Assert-OA240Probe $childID 'PARENT_COMPACT_CHILD' $digest

Invoke-OA240Compaction $childID
Assert-OA240History $childID 2
Assert-OA240Probe $parentID 'BOTH_COMPACT_PARENT' 'ABSENT'
Assert-OA240Probe $childID 'BOTH_COMPACT_CHILD' 'ABSENT'
$finalParentCalls = Get-OA240SubagentCalls (Get-OA240Messages $parentID)
Require-OA240 ($finalParentCalls.Count -eq 2) "unexpected native subagent call count after compaction ($($finalParentCalls.Count))"
Require-OA240 ($finalParentCalls[0].id -ceq $originalCallIDs[0] -and
    $finalParentCalls[1].id -ceq $originalCallIDs[1]) 'original call IDs changed after compaction'
Require-OA240 (-not (Get-OA240Field $finalParentCalls[0].state.input 'sessionID') -and
    (Get-OA240Field $finalParentCalls[1].state.input 'sessionID') -ceq $childID) 'original launch/redelivery input identity changed after compaction'
foreach ($finalCall in $finalParentCalls) {
    Require-OA240 ($finalCall.state.status -ceq 'completed' -and
        (Get-OA240Field $finalCall.state.metadata 'sessionID') -ceq $childID -and
        (Get-OA240Field $finalCall.state.input 'prompt') -ceq $assignment) 'original native call binding changed after compaction'
}
Write-Output 'OA240_NATIVE_CALL_IDENTITY: PASS (exact launch/redelivery calls retained; no replacement or replay)'
foreach ($sid in @($parentID,$childID)) {
    $messages = Get-OA240Messages $sid
    $unexpected = @($messages | Where-Object { $_.type -ceq 'assistant' } |
        ForEach-Object { $_.content } | Where-Object { $_.type -ceq 'tool' -and $_.name -cne 'subagent' })
    Require-OA240 ($unexpected.Count -eq 0) 'unexpected tool operation in read-only transport witness'
}
Require-OA240 (-not (Test-Path -LiteralPath (Join-Path $AppRoot 'example-a.txt')) -and
    -not (Test-Path -LiteralPath (Join-Path $AppRoot 'example-b.txt'))) 'transport witness unexpectedly wrote source files'
Write-Output 'OA240_NATIVE_CONTEXT_TRANSPORT: PASS (actual manual compaction; exact stored history; request visibility; one same-child scripted redelivery; no file writes; deterministic provider only)'
Write-Output 'OA240_FULL_CONTINUITY: NOT_QUALIFIED (real model decisions, scoped file effects, native ASK/DENY under assignment recovery, automatic compaction and production continuity remain open)'
