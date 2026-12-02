[CmdletBinding()]
param(
    [Parameter(Mandatory)][Net.Http.HttpClient]$Client,
    [Parameter(Mandatory)][string]$Base,
    [Parameter(Mandatory)][string]$AppRoot,
    [Parameter(Mandatory)][string]$RootSessionID,
    [Parameter(Mandatory)][string]$PluginRoot,
    [Parameter(Mandatory)][int]$ModelPort,
    [Parameter(Mandatory)][int]$TimeoutSeconds
)
# Called only inside the existing disposable native permission harness.
# Get-Json and Post-Json are its timeout-bound HTTP helpers.
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '../owned-process-tree-cleanup.ps1')
function Require-OA242([bool]$Condition, [string]$Label) {
    if (-not $Condition) { throw "OA242_C2_FAIL: $Label" }
}
function Get-Field($Object, [string]$Name) {
    if ($null -ne $Object) {
        $property = $Object.PSObject.Properties[$Name]
        if ($null -ne $property) { return $property.Value }
    }
}
function Get-OA242ProcessObservation($Expected) {
    $process = Get-Process -Id ([int]$Expected.pid) -ErrorAction SilentlyContinue
    if ($null -eq $process) {
        return [pscustomobject]@{ Matching=$false; Process=$null; Identity=$null }
    }
    $identity = Get-ProcessIdentity $process
    if ($identity.Id -ne [int]$Expected.pid -or
        -not (Test-ProcessCreationMatch $identity.StartTicks ([long]$Expected.started))) {
        $process.Dispose()
        return [pscustomobject]@{ Matching=$false; Process=$null; Identity=$null }
    }
    return [pscustomobject]@{ Matching=$true; Process=$process; Identity=$identity }
}
Require-OA242 ($env:GITHUB_ACTIONS -eq 'true') 'ephemeral CI only'
$locationQuery = 'location%5Bdirectory%5D=' + [Uri]::EscapeDataString($AppRoot)
$clock = [Diagnostics.Stopwatch]::StartNew()
$plugin = $null
do {
    # No prompt until the actual local plugin is active in this exact location.
    $plugins = (Get-Json $Client "$Base/api/plugin?$locationQuery").data
    $matches = @($plugins | Where-Object { $_.id -ceq 'olympus.oa242-native-deadline-spike' })
    if ($matches.Count -eq 1 -and $matches[0].state.status -eq 'active') {
        $plugin = $matches[0]
        break
    }
    Start-Sleep -Milliseconds 200
} while ($clock.Elapsed.TotalSeconds -lt $TimeoutSeconds)
Require-OA242 ($null -ne $plugin) 'native plugin did not activate'
Require-OA242 ($plugin.source.type -eq 'local' -and
    [IO.Path]::GetFullPath($plugin.source.path) -eq [IO.Path]::GetFullPath($PluginRoot)) 'plugin source mismatch'
$ready = $false
do {
    try {
        $reply = $Client.GetAsync("http://127.0.0.1:$ModelPort/health").GetAwaiter().GetResult()
        $ready = $reply.IsSuccessStatusCode
        $reply.Dispose()
    } catch [Net.Http.HttpRequestException] { }
    if (-not $ready) { Start-Sleep -Milliseconds 200 }
} while (-not $ready -and $clock.Elapsed.TotalSeconds -lt $TimeoutSeconds)
Require-OA242 $ready 'local provider not ready'
Write-Output 'OA242_NATIVE_PLUGIN: ACTIVE (exact fixture source)'

# Set the local model on every session, including the receiving parent.
# The control is outside the configured family, so the hook must leave it alone.
$model = @{ providerID='oa121local'; id='reader' }
$root = (Post-Json $Client "$Base/api/session" @{
    id=$RootSessionID; agent='kael'; title='OA242 root'; model=$model
    location=@{ directory=$AppRoot }
}).data
$control = (Post-Json $Client "$Base/api/session" @{
    agent='kovan'; title='OA242 independent control'; model=$model
    location=@{ directory=$AppRoot }
}).data
$child = (Post-Json $Client "$Base/api/session" @{
    parentID=$RootSessionID; agent='kovan'; title='OA242 guarded child'; model=$model
}).data
Require-OA242 ($root.id -ceq $RootSessionID -and $root.agent -ceq 'kael' -and
    -not (Get-Field $root 'parentID')) 'root identity'
Require-OA242 ($child.parentID -ceq $RootSessionID -and $child.agent -ceq 'kovan' -and
    -not (Get-Field $control 'parentID') -and $control.agent -ceq 'kovan' -and
    $control.id -cne $child.id) 'child/control ownership'
foreach ($session in @($root, $control, $child)) {
    Require-OA242 ($session.location.directory -ceq $AppRoot -and
        $session.model.providerID -ceq 'oa121local' -and $session.model.id -ceq 'reader') 'session location or model mismatch'
}
# The parent must be capable of ordinary model execution before a child is
# launched. This synthetic warm-up does not request any tool or retry a job.
$null = Post-Json $Client "$Base/api/session/$RootSessionID/prompt" @{
    text='OA242 parent readiness: acknowledge the isolated fixture and wait.'
}
$clock.Restart()
$parentReady = $false
do {
    $initialMessages = @((Get-Json $Client "$Base/api/session/$RootSessionID/message").data)
    $initialState = (Get-Json $Client "$Base/api/session/$RootSessionID").data
    $parentReady = @($initialMessages | Where-Object {
        $_.type -ceq 'assistant' -and $_.agent -ceq 'kael' -and
        (Get-Field $_ 'finish') -ceq 'stop' -and
        (Get-Field $_.time 'completed') -and
        -not (Get-Field $_ 'error') -and
        @($_.content | Where-Object {
            $_.type -ceq 'text' -and $_.text -ceq 'OA242 synthetic fixture acknowledgement.'
        }).Count -ge 1
    }).Count -ge 1
    $initialIdle = @($initialMessages | Where-Object { $_.type -ceq 'idle' }) |
        Sort-Object { $_.time.created } | Select-Object -Last 1
    $parentReady = $parentReady -and $null -ne $initialIdle -and
        $initialIdle.outcome -ceq 'succeeded' -and
        (Get-Field $initialState 'outcome') -ceq 'succeeded' -and
        (Get-Field $initialState.time 'idle') -ge (Get-Field $initialState.time 'busy')
    if ($null -ne $initialIdle -and $initialIdle.outcome -eq 'failed') {
        $errorType = Get-Field (Get-Field $initialIdle 'error') 'type'
        throw "OA242_PARENT_PREFLIGHT_FAIL: error_type=$errorType"
    }
    if (-not $parentReady) { Start-Sleep -Milliseconds 150 }
} while (-not $parentReady -and $clock.Elapsed.TotalSeconds -lt $TimeoutSeconds)
Require-OA242 $parentReady 'parent local model readiness not established'
Require-OA242 (@((Get-Json $Client "$Base/api/shell?$locationQuery").data).Count -eq 0) 'unexpected shell during parent readiness'
Write-Output 'OA242_PARENT_PREFLIGHT: PASS (local provider, completed idle turn)'

$cases = @{ CONTROL=$control.id; GUARDED=$child.id }
foreach ($name in @('CONTROL','GUARDED')) {
    $null = Post-Json $Client "$Base/api/session/$($cases[$name])/prompt" @{
        text="OA242_CASE_$name"
    }
}

# Inspect actual shell records, not tool acknowledgements or assistant text.
# This bounded observer runs in the test harness, never in an LLM.
$ids = @{}
$results = @{}
$deadlineEvidence = $null
$clock.Restart()
do {
    if ($ids.Count -lt 2) {
        $running = @((Get-Json $Client "$Base/api/shell?$locationQuery").data)
        foreach ($name in $cases.Keys) {
            if ($ids.ContainsKey($name)) { continue }
            $owned = @($running | Where-Object {
                (Get-Field $_.metadata 'sessionID') -ceq $cases[$name]
            })
            Require-OA242 ($owned.Count -le 1) 'duplicate shell'
            if ($owned.Count -eq 1) { $ids[$name] = $owned[0].id }
        }
    }
    foreach ($name in @($ids.Keys)) {
        if ($results.ContainsKey($name)) { continue }
        $info = (Get-Json $Client "$Base/api/shell/$($ids[$name])?$locationQuery").data
        Require-OA242 ($info.id -ceq $ids[$name] -and
            (Get-Field $info.metadata 'sessionID') -ceq $cases[$name]) 'shell identity drift'
        if ($info.status -ne 'running') { $results[$name] = $info }
    }
    if ($null -eq $deadlineEvidence -and $results.ContainsKey('GUARDED')) {
        $guardedMarker = Join-Path $AppRoot 'OA242_CASE_GUARDED.json'
        $descendantMarker = Join-Path $AppRoot 'OA242_CASE_GUARDED_DESCENDANT.json'
        $controlMarker = Join-Path $AppRoot 'OA242_CASE_CONTROL.json'
        Require-OA242 (Test-Path -LiteralPath $guardedMarker -PathType Leaf) 'guarded shell identity missing at native terminal result'
        Require-OA242 (Test-Path -LiteralPath $descendantMarker -PathType Leaf) 'guarded descendant identity missing at native terminal result'
        Require-OA242 (Test-Path -LiteralPath $controlMarker -PathType Leaf) 'independent control identity missing at native terminal result'
        $guardedIdentity = Get-Content -LiteralPath $guardedMarker -Raw | ConvertFrom-Json
        $descendantIdentity = Get-Content -LiteralPath $descendantMarker -Raw | ConvertFrom-Json
        $controlIdentity = Get-Content -LiteralPath $controlMarker -Raw | ConvertFrom-Json
        Require-OA242 ($descendantIdentity.parentPid -eq $guardedIdentity.pid -and
            (Test-ProcessCreationMatch ([long]$descendantIdentity.parentStarted) ([long]$guardedIdentity.started))) `
            'descendant parent PID/start identity does not match the guarded shell process'

        $descendantObservation = Get-OA242ProcessObservation $descendantIdentity
        $controlObservation = Get-OA242ProcessObservation $controlIdentity
        $descendantRunningAtDeadline = $descendantObservation.Matching -and
            -not $descendantObservation.Identity.HasExited
        $controlRunningAtDeadline = $controlObservation.Matching -and
            -not $controlObservation.Identity.HasExited
        $guardedDurationAtObservation = [long]$results.GUARDED.time.completed -
            [long]$results.GUARDED.time.started
        $observationLagMs = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() -
            [long]$results.GUARDED.time.completed
        $descendantAgeMs = [long](([DateTime]::UtcNow.Ticks -
            [long]$descendantIdentity.started) / [TimeSpan]::TicksPerMillisecond)
        $nativeTimeoutObserved = $results.GUARDED.status -ceq 'timeout' -and
            $guardedDurationAtObservation -ge 3500 -and $guardedDurationAtObservation -le 9000 -and
            $observationLagMs -ge 0 -and $observationLagMs -le 2000 -and $descendantAgeMs -lt 14000
        $descendantStatus = if (-not $nativeTimeoutObserved) { 'NOT_QUALIFIED' }
            elseif ($descendantRunningAtDeadline) { 'RUNNING' } else { 'STOPPED' }
        $controlStatus = if (-not $nativeTimeoutObserved) { 'NOT_QUALIFIED' }
            elseif ($controlRunningAtDeadline) { 'RUNNING' } else { 'STOPPED_OR_IDENTITY_CHANGED' }
        $deadlineEvidence = [pscustomobject]@{
            Descendant = $descendantIdentity
            NativeTimeout = $nativeTimeoutObserved
            DescendantRunningAtTimeout = if ($nativeTimeoutObserved) { $descendantRunningAtDeadline } else { $null }
            ControlRunningAtTimeout = if ($nativeTimeoutObserved) { $controlRunningAtDeadline } else { $null }
        }
        Write-Output "OA242_NATIVE_GUARDED_TERMINAL_OBSERVATION_LAG_MS: $observationLagMs"
        Write-Output "OA242_NATIVE_GUARDED_DESCENDANT_AGE_MS: $descendantAgeMs"
        Write-Output "OA242_NATIVE_GUARDED_DESCENDANT_AT_DEADLINE: $descendantStatus"
        Write-Output "OA242_NATIVE_CONTROL_AT_GUARDED_DEADLINE: $controlStatus"

        try {
            # The child has a finite 16-second self-exit. Wait for it on a
            # failure path before using the shared exact-identity cleanup.
            if ($descendantRunningAtDeadline) {
                $null = $descendantObservation.Process.WaitForExit(12000)
                $descendantObservation.Process.Refresh()
                if (-not $descendantObservation.Process.HasExited) {
                    $cleanup = Invoke-OwnedProcessTreeCleanup $descendantObservation.Process 8000
                    Write-Output "OA242_NATIVE_DESCENDANT_FAILURE_CLEANUP: $($cleanup.Success) (identified processes=$($cleanup.ProcessCount))"
                    Require-OA242 $cleanup.Success "fixture descendant cleanup unconfirmed: $($cleanup.Reason)"
                }
            }
        } finally {
            if ($null -ne $descendantObservation.Process) { $descendantObservation.Process.Dispose() }
            if ($null -ne $controlObservation.Process) { $controlObservation.Process.Dispose() }
        }
    }
    if ($results.Count -lt 2) { Start-Sleep -Milliseconds 150 }
} while ($results.Count -lt 2 -and $clock.Elapsed.TotalSeconds -lt $TimeoutSeconds)
Require-OA242 ($results.Count -eq 2 -and $ids.CONTROL -cne $ids.GUARDED) 'both shell terminal results required'
Require-OA242 ($null -ne $deadlineEvidence) 'guarded deadline process evidence missing'
Require-OA242 $deadlineEvidence.NativeTimeout 'guarded command ended without the bounded native timeout needed to attribute descendant state'
Require-OA242 (-not $deadlineEvidence.DescendantRunningAtTimeout) 'identified guarded descendant survived the native deadline'
Require-OA242 $deadlineEvidence.ControlRunningAtTimeout 'unrelated control process did not survive the guarded deadline'
$controlMs = [long]$results.CONTROL.time.completed - [long]$results.CONTROL.time.started
$guardedMs = [long]$results.GUARDED.time.completed - [long]$results.GUARDED.time.started
Require-OA242 ($results.CONTROL.status -ceq 'exited' -and $results.CONTROL.exit -eq 0 -and
    $controlMs -ge 14000) 'foreground control did not run to its finite natural exit'
Require-OA242 ($results.GUARDED.status -ceq 'timeout' -and
    $guardedMs -ge 3500 -and $guardedMs -le 9000) 'guarded shell did not observe native hard deadline'
Write-Output "OA242_NATIVE_FOREGROUND_CONTROL: EXITED duration_ms=$controlMs"
Write-Output "OA242_NATIVE_GUARDED_SHELL: TIMEOUT duration_ms=$guardedMs"

# The child writes its PID and creation time before sleeping. Never kill by name
# or infer descendant termination just from the outer shell's terminal status.
foreach ($name in $cases.Keys) {
    $marker = Join-Path $AppRoot "OA242_CASE_$name.json"
    Require-OA242 (Test-Path -LiteralPath $marker -PathType Leaf) "child identity missing: $name"
    $identity = Get-Content -LiteralPath $marker -Raw | ConvertFrom-Json
    $observation = Get-OA242ProcessObservation $identity
    $sameProcess = $observation.Matching -and -not $observation.Identity.HasExited
    if ($null -ne $observation.Process) { $observation.Process.Dispose() }
    Require-OA242 (-not $sameProcess) "identified process survived: $name"
}
$descendantObservation = Get-OA242ProcessObservation $deadlineEvidence.Descendant
$descendantStillRunning = $descendantObservation.Matching -and -not $descendantObservation.Identity.HasExited
if ($null -ne $descendantObservation.Process) { $descendantObservation.Process.Dispose() }
Require-OA242 (-not $descendantStillRunning) 'identified guarded descendant survived fixture observation'
Write-Output 'OA242_NATIVE_MARKER_PROCESSES: NOT_RUNNING (shells and identified descendant)'

# Require the native shell notification with timeout metadata and a completed
# child report, not merely the first partial report that says work is running.
$clock.Restart()
$delivered = $false
$childResumed = $false
$parentResumed = $false
do {
    $childMessages = @((Get-Json $Client "$Base/api/session/$($child.id)/message").data)
    $shellNotice = @($childMessages | Where-Object {
        $_.type -eq 'synthetic' -and (Get-Field (Get-Field $_ 'metadata') 'source') -eq 'shell' -and
        (Get-Field (Get-Field $_ 'metadata') 'shellID') -ceq $ids.GUARDED -and
        (Get-Field (Get-Field $_ 'metadata') 'timeout') -eq $true
    })
    $parentMessages = @((Get-Json $Client "$Base/api/session/$RootSessionID/message").data)
    $parentNotice = @($parentMessages | Where-Object {
        $_.type -eq 'synthetic' -and (Get-Field (Get-Field $_ 'metadata') 'source') -eq 'subagent' -and
        (Get-Field (Get-Field $_ 'metadata') 'childID') -ceq $child.id -and
        $_.text -match 'state="completed"'
    })
    $delivered = $shellNotice.Count -eq 1 -and $parentNotice.Count -ge 1
    if ($shellNotice.Count -eq 1) {
        $shellNoticeTime = $shellNotice[0].time.created
        $childResumed = @($childMessages | Where-Object {
            $_.type -ceq 'assistant' -and $_.agent -ceq 'kovan' -and
            $_.time.created -ge $shellNoticeTime -and
            (Get-Field $_.time 'completed') -and
            (Get-Field $_ 'finish') -ceq 'stop' -and
            -not (Get-Field $_ 'error')
        }).Count -ge 1
    }
    if ($delivered) {
        $lastNotice = ($parentNotice | Sort-Object { $_.time.created } | Select-Object -Last 1).time.created
        $parentResumed = @($parentMessages | Where-Object {
            $_.type -ceq 'assistant' -and $_.agent -ceq 'kael' -and
            $_.time.created -ge $lastNotice -and
            (Get-Field $_.time 'completed') -and
            (Get-Field $_ 'finish') -ceq 'stop' -and
            -not (Get-Field $_ 'error') -and
            @($_.content | Where-Object {
                $_.type -ceq 'text' -and $_.text -ceq 'OA242 synthetic fixture acknowledgement.'
            }).Count -ge 1
        }).Count -ge 1
        $parentIdle = @($parentMessages | Where-Object {
            $_.type -ceq 'idle' -and $_.time.created -ge $lastNotice
        }) | Sort-Object { $_.time.created } | Select-Object -Last 1
        $parentResumed = $parentResumed -and $null -ne $parentIdle -and
            $parentIdle.outcome -ceq 'succeeded'
    }
    if (-not ($delivered -and $childResumed -and $parentResumed)) { Start-Sleep -Milliseconds 200 }
} while (-not ($delivered -and $childResumed -and $parentResumed) -and $clock.Elapsed.TotalSeconds -lt $TimeoutSeconds)
# Report independent gates and, on failure, bounded lifecycle evidence only.
# Never print the model transcript, shell command, output, or credentials.
Write-Output "OA242_CHILD_SHELL_NOTICE_COUNT: $($shellNotice.Count)"
Write-Output "OA242_PARENT_COMPLETED_NOTICE_COUNT: $($parentNotice.Count)"
Write-Output "OA242_CHILD_RESUMED: $childResumed"
Write-Output "OA242_PARENT_RESUMED: $parentResumed"
if (-not ($delivered -and $childResumed -and $parentResumed)) {
    function Get-LifecycleRows($Records, [bool]$Pending = $false) {
        foreach ($record in @($Records)) {
            if ($null -eq $record) { continue }
            $item = if ($Pending) { Get-Field $record 'payload' } else { $record }
            $metadata = Get-Field $item 'metadata'
            $errorValue = Get-Field $record 'error'
            $messageTime = Get-Field $record 'time'
            $textValue = Get-Field $item 'text'
            $reportState = $null
            if ($textValue -is [string]) {
                $match = [regex]::Match($textValue, '^<background-result [^>\r\n]*\bstate="(running|completed|cancelled|error)"')
                if ($match.Success) { $reportState = $match.Groups[1].Value }
            }
            [ordered]@{
                type = Get-Field $record 'type'
                created = Get-Field $messageTime 'created'
                completed = Get-Field $messageTime 'completed'
                source = Get-Field $metadata 'source'
                state = Get-Field $metadata 'state'
                reportState = $reportState
                timeout = Get-Field $metadata 'timeout'
                guardedShellMatch = ((Get-Field $metadata 'shellID') -ceq $ids.GUARDED)
                childMatch = ((Get-Field $metadata 'childID') -ceq $child.id)
                agent = Get-Field $record 'agent'
                finish = Get-Field $record 'finish'
                outcome = Get-Field $record 'outcome'
                errorTag = Get-Field $errorValue '_tag'
                errorType = Get-Field $errorValue 'type'
                hasError = ($null -ne $errorValue)
            }
        }
    }
    $diagnostic = [ordered]@{
        childMessages = @(Get-LifecycleRows $childMessages)
        parentMessages = @(Get-LifecycleRows $parentMessages)
    }
    # The inbox and promoted message history are separate native stores.
    # A missing history row may be queued rather than lost.
    foreach ($role in @('child', 'parent')) {
        $sessionKey = if ($role -eq 'child') { $child.id } else { $RootSessionID }
        try {
            $pending = (Get-Json $Client "$Base/api/session/$sessionKey/inbox").data
            $state = (Get-Json $Client "$Base/api/session/$sessionKey").data
            $diagnostic[$role + 'Inbox'] = @(Get-LifecycleRows $pending $true)
            $diagnostic[$role + 'State'] = [ordered]@{
                agent = Get-Field $state 'agent'
                outcome = Get-Field $state 'outcome'
                time = Get-Field $state 'time'
            }
        } catch {
            # Diagnostics must not replace the original failed assertion.
            $diagnostic[$role + 'Diagnostic'] = 'unavailable'
        }
    }
    Write-Output ('OA242_LIFECYCLE_EVIDENCE: ' + ($diagnostic | ConvertTo-Json -Depth 12 -Compress))
}
Require-OA242 ($shellNotice.Count -eq 1) 'exact native child shell timeout notification missing or duplicated'
Require-OA242 $childResumed 'child completed assistant response after shell timeout missing'
Require-OA242 ($parentNotice.Count -ge 1) 'native completed child report not delivered to parent'
Require-OA242 $parentResumed 'parent assistant response after completed child report missing'
Write-Output 'OA242_NATIVE_DEADLINE_C2: PASS (local deterministic provider; deadline-stopped descendant and surviving independent control; not full tree or production qualification)'

# OA242.C3: compare short commands after the original C2 recovery gates.
# Use fresh sessions to avoid attributing previous assistant turns to this case.
# Count completed transcript messages, not billed tokens or all provider requests.
function Invoke-OA242FastCase([bool]$Guarded) {
    $caseName = if ($Guarded) { 'OA242_CASE_FAST_GUARDED' } else { 'OA242_CASE_FAST_CONTROL' }
    $sessionInput = @{
        agent='kovan'; title=$caseName; model=$model
    }
    if ($Guarded) { $sessionInput.parentID = $RootSessionID }
    else { $sessionInput.location = @{ directory=$AppRoot } }
    $session = (Post-Json $Client "$Base/api/session" $sessionInput).data
    Require-OA242 ($session.agent -ceq 'kovan' -and
        $session.location.directory -ceq $AppRoot -and
        $session.model.providerID -ceq 'oa121local' -and $session.model.id -ceq 'reader') "C3 session identity: $caseName"
    if ($Guarded) {
        Require-OA242 ($session.parentID -ceq $RootSessionID) 'C3 guarded ownership'
    } else {
        Require-OA242 (-not (Get-Field $session 'parentID')) 'C3 independent control ownership'
    }

    $watch = [Diagnostics.Stopwatch]::StartNew()
    $null = Post-Json $Client "$Base/api/session/$($session.id)/prompt" @{ text=$caseName }
    $info = $null
    $observedID = $null
    $ready = $false
    $expectedNoticeCount = if ($Guarded) { 1 } else { 0 }
    $expectedToolStatus = if ($Guarded) { 'running' } else { 'completed' }
    do {
        # Native terminal state and exact session ownership must agree with the
        # returned tool metadata and the delivered result.
        if ($null -eq $observedID) {
            $owned = @((Get-Json $Client "$Base/api/shell?$locationQuery").data | Where-Object {
                (Get-Field $_.metadata 'sessionID') -ceq $session.id
            })
            Require-OA242 ($owned.Count -le 1) "C3 duplicate shell: $caseName"
            if ($owned.Count -eq 1) { $observedID = $owned[0].id }
        }
        if ($null -ne $observedID) {
            $info = (Get-Json $Client "$Base/api/shell/$($observedID)?$locationQuery").data
            Require-OA242 ($info.id -ceq $observedID -and
                (Get-Field $info.metadata 'sessionID') -ceq $session.id) "C3 shell identity: $caseName"
            if ($info.status -ne 'running') {
                Require-OA242 ($info.status -ceq 'exited' -and (Get-Field $info 'exit') -eq 0) "C3 short shell did not exit naturally: $caseName"
            }
        }
        $messages = @((Get-Json $Client "$Base/api/session/$($session.id)/message").data)
        $shellCalls = @($messages | Where-Object { $_.type -ceq 'assistant' } |
            ForEach-Object { $_.content } | Where-Object { $_.type -ceq 'tool' -and $_.name -ceq 'shell' })
        Require-OA242 ($shellCalls.Count -le 1) "C3 duplicate tool call: $caseName"
        $notices = @($messages | Where-Object {
            $_.type -ceq 'synthetic' -and (Get-Field (Get-Field $_ 'metadata') 'source') -ceq 'shell'
        })
        Require-OA242 ($notices.Count -le $expectedNoticeCount) "C3 unexpected shell notices: $caseName"
        $idle = @($messages | Where-Object { $_.type -ceq 'idle' }) |
            Sort-Object { $_.time.created } | Select-Object -Last 1
        $state = (Get-Json $Client "$Base/api/session/$($session.id)").data
        if ($null -ne $idle -and $idle.outcome -ceq 'failed') {
            throw "OA242_C3_FAIL: failed idle for $caseName"
        }

        $ready = $false
        if ($null -ne $info -and $info.status -ceq 'exited' -and $shellCalls.Count -eq 1 -and
            $shellCalls[0].state.status -ceq 'completed' -and $notices.Count -eq $expectedNoticeCount) {
            $call = $shellCalls[0]
            $metadata = Get-Field $call.state 'metadata'
            Require-OA242 ((Get-Field $metadata 'status') -ceq $expectedToolStatus) "C3 unexpected return semantics: $caseName"
            $resultTime = [long]$call.time.completed
            $outputMarker = $caseName + '_DONE'
            if ($Guarded) {
                $notice = $notices[0]
                Require-OA242 ((Get-Field $notice.metadata 'shellID') -ceq $observedID -and
                    (Get-Field $notice.metadata 'exit') -eq 0 -and
                    $notice.text.Contains($outputMarker)) 'C3 guarded output notice mismatch'
                Require-OA242 ((Get-Field $metadata 'shellID') -ceq $observedID) 'C3 background acknowledgement identity mismatch'
                $resultTime = [long]$notice.time.created
            } else {
                Require-OA242 (-not (Get-Field $metadata 'shellID')) 'C3 foreground unexpectedly returned a pending shell'
                Require-OA242 (@($call.state.content | Where-Object {
                    $_.type -ceq 'text' -and $_.text.Contains($outputMarker)
                }).Count -ge 1) 'C3 foreground output missing from direct result'
            }
            $afterResult = @($messages | Where-Object {
                $_.type -ceq 'assistant' -and $_.agent -ceq 'kovan' -and
                $_.time.created -ge $resultTime -and (Get-Field $_.time 'completed') -and
                (Get-Field $_ 'finish') -ceq 'stop' -and -not (Get-Field $_ 'error') -and
                @($_.content | Where-Object {
                    $_.type -ceq 'text' -and $_.text -ceq 'OA242 synthetic fixture acknowledgement.'
                }).Count -ge 1
            })
            $ready = $afterResult.Count -ge 1 -and $null -ne $idle -and
                $idle.outcome -ceq 'succeeded' -and $idle.time.created -ge $resultTime -and
                (Get-Field $state 'outcome') -ceq 'succeeded' -and
                (Get-Field $state.time 'idle') -ge (Get-Field $state.time 'busy')
        }
        if (-not $ready) { Start-Sleep -Milliseconds 150 }
    } while (-not $ready -and $watch.Elapsed.TotalSeconds -lt $TimeoutSeconds)
    Require-OA242 $ready "C3 final result/reconciliation missing: $caseName"

    $marker = Join-Path $AppRoot ($caseName + '.json')
    Require-OA242 (Test-Path -LiteralPath $marker -PathType Leaf) "C3 child identity missing: $caseName"
    $identity = Get-Content -LiteralPath $marker -Raw | ConvertFrom-Json
    $process = Get-Process -Id $identity.pid -ErrorAction SilentlyContinue
    Require-OA242 (-not ($null -ne $process -and
        $process.StartTime.ToUniversalTime().Ticks -eq [long]$identity.started)) "C3 identified process survived: $caseName"
    $assistants = @($messages | Where-Object {
        $_.type -ceq 'assistant' -and (Get-Field $_.time 'completed') -and -not (Get-Field $_ 'error')
    })
    [ordered]@{
        mode = if ($Guarded) { 'bounded_background' } else { 'foreground' }
        shellDurationMs = [long]$info.time.completed - [long]$info.time.started
        observedReconciliationMs = $watch.ElapsedMilliseconds
        completedAssistantMessages = $assistants.Count
        completedShellNotifications = $notices.Count
        toolReturnStatus = $expectedToolStatus
    }
}

$fastForeground = Invoke-OA242FastCase $false
$fastBackground = Invoke-OA242FastCase $true
Write-Output ('OA242_C3_SHORT_FOREGROUND: ' + ($fastForeground | ConvertTo-Json -Compress))
Write-Output ('OA242_C3_SHORT_BACKGROUND: ' + ($fastBackground | ConvertTo-Json -Compress))
Write-Output 'OA242_C3_SHORT_COMPARISON: PASS (one sample per mode; transcript counts, not token or provider-request benchmark)'
