[CmdletBinding()]
param(
    [string]$SourceRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..')),
    [string]$ExpectedRuntimeVersion = '',
    [int]$TimeoutSeconds = 45,
    [switch]$NativeToolRead,
    [switch]$NativeDeadline,
    [switch]$NativeDeadlineC4,
    [switch]$NativeCancellationC5,
    [switch]$CleanupSelfTest
)

# The default smoke validates V2's permission engine without a model or GUI.
# NativeToolRead additionally uses a loopback-only, deterministic fake model
# to exercise the real read tool; no paid provider or user approval is involved.
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '../owned-process-tree-cleanup.ps1')
$run = Join-Path ([IO.Path]::GetFullPath([IO.Path]::GetTempPath())) ('opencode/oa121-native-api-' + [guid]::NewGuid().ToString('N'))
$configRoot = Join-Path $run 'xdg-config/opencode'
$appRoot = Join-Path $run 'app'
$allowedRoot = Join-Path $run 'allowed'
$forbiddenRoot = Join-Path $run 'forbidden'
$envNames = @('OLYMPUS_OPENCODE_CONFIG_DIR', 'OPENCODE_CONFIG_DIR', 'OPENCODE_CONFIG_CONTENT', 'OPENCODE_CONFIG',
    'OPENCODE_SERVER_PASSWORD', 'OPENCODE_SERVER_USERNAME',
    'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME', 'XDG_STATE_HOME')
$previous = @{}
$serverProcess = $null
$modelJob = $null
$client = $null
$sessionId = ''
$base = ''
$completed = $false
$oaDeadlineRoot = ''
$oaDeadlinePlugin = ''
$oaDeadlineInheritedRoot = ''
$oaDeadlineEnrolledRoot = ''
$oaDeadlineUnrelatedRoot = ''
foreach ($name in $envNames) { $previous[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }

function Fail([string]$Reason) { throw "OA121_NATIVE_PERMISSION_API_FAIL: $Reason" }
function Block-NativeIsolation([string]$Reason) { throw "BLOCKED_NATIVE_AUTH_ISOLATION: $Reason" }

function JsonContent($Value) {
    $json = $Value | ConvertTo-Json -Depth 15 -Compress
    return [Net.Http.StringContent]::new($json, [Text.Encoding]::UTF8, 'application/json')
}

function Get-Json([Net.Http.HttpClient]$Client, [string]$Uri) {
    $reply = $Client.GetAsync($Uri).GetAwaiter().GetResult()
    if (-not $reply.IsSuccessStatusCode) { Fail "GET $Uri returned HTTP $([int]$reply.StatusCode)." }
    $text = $reply.Content.ReadAsStringAsync().GetAwaiter().GetResult()
    return ConvertFrom-Json -InputObject $text -Depth 40
}

function PermissionRecords($Response) {
    if ($null -eq $Response) { return @() }
    $items = if ('data' -in @($Response.PSObject.Properties.Name)) { $Response.data } else { $Response }
    return @($items)
}

function PermissionOutcome($Response, [string]$Label) {
    # Native V2 evaluates a request immediately. An ASK returns its request ID
    # and remains in the pending list until the client replies separately.
    if ($null -eq $Response) { Fail "$Label returned no permission outcome." }
    $outcome = if ('data' -in @($Response.PSObject.Properties.Name)) { $Response.data } else { $Response }
    if ($null -eq $outcome -or
        'effect' -notin @($outcome.PSObject.Properties.Name) -or
        'id' -notin @($outcome.PSObject.Properties.Name)) {
        Fail "$Label did not return the native permission ID and effect."
    }
    return $outcome
}



function New-CleanupTestFixture(
    [object[]]$Specifications,
    [scriptblock]$StopBehavior = $null,
    [int]$FailSnapshotCall = 0
) {
    $processes = @{}
    foreach ($specification in $Specifications) {
        $reportedTicks = if ($specification.ContainsKey('ReportedTicks')) {
            [long]$specification['ReportedTicks']
        } else {
            [long]$specification.StartTicks
        }
        $process = [pscustomobject]@{
            Id = [int]$specification.Id
            ParentId = [int]$specification.ParentId
            StartTicks = [long]$specification.StartTicks
            ReportedTicks = $reportedTicks
            HasExited = [bool]$specification.HasExited
            ExitTicks = [long]$specification.ExitTicks
            StopCalls = 0
        }
        $processes["$($process.Id):$($process.StartTicks)"] = $process
    }
    $snapshotCalls = 0
    $snapshot = {
        $snapshotCalls++
        if ($FailSnapshotCall -gt 0 -and $snapshotCalls -eq $FailSnapshotCall) {
            throw 'fixture enumeration failure'
        }
        $rows = foreach ($process in $processes.Values) {
            if (-not $process.HasExited) {
                [pscustomobject]@{
                    Id = $process.Id
                    ParentId = $process.ParentId
                    CreationTicks = $process.ReportedTicks
                }
            }
        }
        return @($rows)
    }.GetNewClosure()
    $open = {
        param($Id)
        $matches = @($processes.Values | Where-Object {
            $_.Id -eq [int]$Id -and -not $_.HasExited
        })
        if ($matches.Count -ne 1) { throw "fixture PID $Id is unavailable" }
        return $matches[0]
    }.GetNewClosure()
    $stop = {
        param($Process)
        $Process.StopCalls = [int]$Process.StopCalls + 1
        if ($null -ne $StopBehavior) {
            & $StopBehavior $Process
        } else {
            $Process.HasExited = $true
            $Process.ExitTicks = [Math]::Max([long]$Process.StartTicks + 1, 1000000L)
        }
    }.GetNewClosure()
    $wait = { param($Process, $Milliseconds) return [bool]$Process.HasExited }.GetNewClosure()
    return [pscustomobject]@{
        Processes = $processes
        Snapshot = $snapshot
        Open = $open
        Stop = $stop
        Wait = $wait
    }
}

function New-ExitTimeGetterFixture(
    [int]$Id,
    [int]$ParentId,
    [DateTime]$StartTime,
    [bool]$HasExited,
    $ExitTimeEvidence
) {
    $process = [pscustomobject]@{
        Id = $Id
        ParentId = $ParentId
        StartTime = $StartTime
        HasExited = $HasExited
        ExitTime = $null
        ExitTimeEvidence = $ExitTimeEvidence
        StopCalls = 0
    }
    $process | Add-Member -MemberType ScriptMethod -Name get_StartTime -Value { return $this.StartTime }
    $process | Add-Member -MemberType ScriptMethod -Name get_HasExited -Value { return $this.HasExited }
    $process | Add-Member -MemberType ScriptMethod -Name get_ExitTime -Value {
        if ($null -eq $this.ExitTimeEvidence) {
            throw [InvalidOperationException]::new('fixture process handle has no retained exit time')
        }
        return [DateTime]$this.ExitTimeEvidence
    }
    return $process
}

function Assert-CleanupRegression([bool]$Condition, [string]$Label) {
    if (-not $Condition) { throw "PROCESS_CLEANUP_REGRESSION_FAIL: $Label" }
}

function Invoke-CleanupRegressions {
    $passed = [System.Collections.Generic.List[string]]::new()
    $system = @{ Id=1; ParentId=0; StartTicks=50; HasExited=$false; ExitTicks=0 }

    $currentProcess = $null
    try {
        $currentProcess = [Diagnostics.Process]::GetCurrentProcess()
        $currentIdentity = Get-ProcessIdentity $currentProcess
        $currentExitProperty = $currentProcess.ExitTime
        $currentExitFailure = $null
        try {
            $null = Get-ProcessIdentityValue $currentProcess 'ExitTime'
        } catch {
            $currentExitFailure = Get-IdentityRootException $_.Exception
        }
        Assert-CleanupRegression ($currentIdentity.Id -eq $PID -and
            $currentIdentity.State -ceq 'PRESENT' -and $currentIdentity.StartTicks -gt 0 -and
            -not $currentIdentity.HasExited -and $null -eq $currentExitProperty -and
            $currentExitFailure -is [InvalidOperationException]) `
            'System.Diagnostics.Process getter error is hidden by a null adapted ExitTime property'
    } finally {
        if ($null -ne $currentProcess) { $currentProcess.Dispose() }
    }
    $passed.Add('real Process getter and suppressed ExitTime property shape') | Out-Null

    $shapeStart = [DateTime]::SpecifyKind([DateTime]::new(2026, 12, 1, 12, 0, 0), [DateTimeKind]::Utc)
    $exitedShape = [pscustomobject]@{
        Id = 11; StartTime = $shapeStart; HasExited = $true; ExitTime = $shapeStart.AddSeconds(2)
    }
    $exitedIdentity = Get-ProcessIdentity $exitedShape
    Assert-CleanupRegression ($exitedIdentity.State -ceq 'ABSENT' -and
        $exitedIdentity.StartTicks -eq $shapeStart.Ticks -and
        $exitedIdentity.ExitTicks -eq $shapeStart.AddSeconds(2).Ticks) 'DateTime-backed exited identity shape'
    $passed.Add('DateTime-backed ExitTime interop shape') | Out-Null

    $unreadableMessage = ''
    try {
        $null = Get-ProcessIdentity ([pscustomobject]@{ Id=12; StartTime=$null; HasExited=$false })
    } catch {
        $unreadableMessage = $_.Exception.Message
    }
    Assert-CleanupRegression ($unreadableMessage.StartsWith('PROCESS_IDENTITY_UNREADABLE: StartTime:')) `
        'null StartTime remains unreadable rather than being treated as absence'
    $passed.Add('null timestamp remains unreadable') | Out-Null

    $unknownExitIdentity = Get-ProcessIdentity ([pscustomobject]@{
        Id=13; StartTime=$shapeStart; HasExited=$true; ExitTime=$null
    })
    Assert-CleanupRegression ($unknownExitIdentity.HasExited -and
        $unknownExitIdentity.State -ceq 'ABSENT' -and -not $unknownExitIdentity.ExitTimeKnown -and
        $null -eq $unknownExitIdentity.ExitTicks -and
        $unknownExitIdentity.ExitTimeError -ceq 'ExitTime getter returned null') `
        'known exit is distinct from unavailable exact ExitTime'
    $passed.Add('exit observed but exact ExitTime unavailable') | Out-Null

    $unreadableMessage = ''
    try {
        $null = Get-ProcessIdentity $null
    } catch {
        $unreadableMessage = $_.Exception.Message
    }
    Assert-CleanupRegression ($unreadableMessage -ceq 'PROCESS_IDENTITY_UNREADABLE: process handle is null') `
        'null process handle remains unreadable rather than being treated as absence'
    $passed.Add('null process handle remains unreadable') | Out-Null

    $rootStart = $shapeStart
    $childStartTicks = $rootStart.AddSeconds(2).Ticks
    $ownedRoot = New-ExitTimeGetterFixture 35 1 $rootStart $false $null
    $fixture = New-CleanupTestFixture @(
        $system,
        @{ Id=36; ParentId=35; StartTicks=$childStartTicks; HasExited=$false; ExitTicks=0 }
    )
    $ownedSnapshot = {
        $rows = @(& $fixture.Snapshot)
        if (-not $ownedRoot.HasExited) {
            $rows += [pscustomobject]@{
                Id = $ownedRoot.Id
                ParentId = $ownedRoot.ParentId
                CreationTicks = $ownedRoot.StartTime.ToUniversalTime().Ticks
            }
        }
        return @($rows)
    }.GetNewClosure()
    $ownedStop = {
        param($Process)
        if ($Process.Id -eq $ownedRoot.Id) {
            $ownedRoot.StopCalls++
            $ownedRoot.HasExited = $true
            $ownedRoot.ExitTimeEvidence = $null
        } else {
            & $fixture.Stop $Process
        }
    }.GetNewClosure()
    # This first cold invocation checks identity retention. Use the normal cleanup
    # budget here. The separate unresponsive descendant fixture tests expiry.
    $result = Invoke-OwnedProcessTreeCleanup -RootProcess $ownedRoot `
        -SnapshotProvider $ownedSnapshot -OpenProcessProvider $fixture.Open `
        -StopProcessProvider $ownedStop -WaitProcessProvider $fixture.Wait
    $ownedChild = $fixture.Processes["36:$childStartTicks"]
    $finalOwnedIdentity = Get-ProcessIdentity $ownedRoot
    $oldPropertyFailure = ''
    try {
        $null = $ownedRoot.ExitTime.ToUniversalTime().Ticks
    } catch {
        $oldPropertyFailure = $_.Exception.Message
    }
    Assert-CleanupRegression ($result.Success -and $result.ProcessCount -eq 2 -and
        $ownedRoot.HasExited -and $ownedRoot.StopCalls -eq 1 -and
        $ownedChild.HasExited -and $ownedChild.StopCalls -eq 1 -and
        -not $finalOwnedIdentity.ExitTimeKnown -and
        -not [string]::IsNullOrWhiteSpace($oldPropertyFailure)) `
        "tracked child cleanup after parent ExitTime loss (success=$($result.Success), count=$($result.ProcessCount), reason=$($result.Reason))"
    $passed.Add('tracked child cleaned after exited parent loses ExitTime') | Out-Null

    $unknownRoot = New-ExitTimeGetterFixture 37 1 $rootStart $true $null
    $fixture = New-CleanupTestFixture @(
        $system,
        @{ Id=38; ParentId=37; StartTicks=$childStartTicks; HasExited=$false; ExitTicks=0 }
    )
    $result = Invoke-OwnedProcessTreeCleanup $unknownRoot 400 `
        $fixture.Snapshot $fixture.Open $fixture.Stop $fixture.Wait
    $unknownChild = $fixture.Processes["38:$childStartTicks"]
    Assert-CleanupRegression (-not $result.Success -and
        $result.Reason.StartsWith('PROCESS_ANCESTRY_UNPROVABLE:') -and
        -not $unknownChild.HasExited -and $unknownChild.StopCalls -eq 0 -and
        $unknownRoot.StopCalls -eq 0) `
        'an untracked child below an exited parent without exact ExitTime is not signaled'
    $passed.Add('unknown exited-parent lifetime rejects new ancestry') | Out-Null

    $unknownRoot = New-ExitTimeGetterFixture 39 1 $rootStart $true $null
    $reusedStartTicks = $rootStart.AddSeconds(20).Ticks
    $fixture = New-CleanupTestFixture @(
        $system,
        @{ Id=39; ParentId=1; StartTicks=$reusedStartTicks; HasExited=$false; ExitTicks=0 }
    )
    $result = Invoke-OwnedProcessTreeCleanup $unknownRoot 400 `
        $fixture.Snapshot $fixture.Open $fixture.Stop $fixture.Wait
    $reusedProcess = $fixture.Processes["39:$reusedStartTicks"]
    Assert-CleanupRegression (-not $result.Success -and
        $result.Reason.StartsWith('PROCESS_IDENTITY_UNREADABLE: root PID 39') -and
        -not $reusedProcess.HasExited -and $reusedProcess.StopCalls -eq 0) `
        'a reused root PID is not ignored without exact exit evidence'
    $passed.Add('unknown root ExitTime blocks PID-generation ambiguity') | Out-Null

    $fixture = New-CleanupTestFixture @(
        $system,
        @{ Id=35; ParentId=1; StartTicks=100; HasExited=$true; ExitTicks=200 },
        @{ Id=36; ParentId=35; StartTicks=150; HasExited=$false; ExitTicks=0 }
    )
    $confirmedAbsentOpener = {
        param($Id)
        $fixture.Processes['36:150'].HasExited = $true
        $fixture.Processes['36:150'].ExitTicks = 170
        return [pscustomobject]@{ IdentityState='ABSENT'; Id=[int]$Id }
    }.GetNewClosure()
    $result = Invoke-OwnedProcessTreeCleanup $fixture.Processes['35:100'] 400 `
        $fixture.Snapshot $confirmedAbsentOpener $fixture.Stop $fixture.Wait
    Assert-CleanupRegression ($result.Success -and $fixture.Processes['36:150'].HasExited -and
        $fixture.Processes['36:150'].StopCalls -eq 0) 'definitely absent process is not signaled'
    $passed.Add('confirmed absence distinguished from unreadable identity') | Out-Null

    $fixture = New-CleanupTestFixture @(
        $system,
        @{ Id=37; ParentId=1; StartTicks=100; HasExited=$true; ExitTicks=200 },
        @{ Id=38; ParentId=37; StartTicks=150; HasExited=$false; ExitTicks=0 },
        @{ Id=39; ParentId=38; StartTicks=160; HasExited=$false; ExitTicks=0 }
    )
    $confirmedAbsentOpener = {
        param($Id)
        $fixture.Processes['38:150'].HasExited = $true
        $fixture.Processes['38:150'].ExitTicks = 170
        return [pscustomobject]@{ IdentityState='ABSENT'; Id=[int]$Id }
    }.GetNewClosure()
    $result = Invoke-OwnedProcessTreeCleanup $fixture.Processes['37:100'] 400 `
        $fixture.Snapshot $confirmedAbsentOpener $fixture.Stop $fixture.Wait
    Assert-CleanupRegression (-not $result.Success -and -not $fixture.Processes['39:160'].HasExited -and
        $fixture.Processes['39:160'].StopCalls -eq 0) `
        'a descendant below an absent intermediate remains un-signaled and unconfirmed'
    $passed.Add('absent intermediary with live descendant retains fixture') | Out-Null

    $fixture = New-CleanupTestFixture @(
        $system,
        @{ Id=20; ParentId=1; StartTicks=100; HasExited=$true; ExitTicks=200 },
        @{ Id=21; ParentId=20; StartTicks=150; HasExited=$false; ExitTicks=0 },
        @{ Id=22; ParentId=21; StartTicks=160; HasExited=$false; ExitTicks=0 }
    )
    $root = $fixture.Processes['20:100']
    $result = Invoke-OwnedProcessTreeCleanup $root 600 $fixture.Snapshot $fixture.Open $fixture.Stop $fixture.Wait
    Assert-CleanupRegression ($result.Success -and $fixture.Processes['21:150'].HasExited -and
        $fixture.Processes['22:160'].HasExited -and $result.ProcessCount -eq 3) 'identified descendants survive an exited wrapper'
    $passed.Add('wrapper-exited descendant tree') | Out-Null

    $fixture = New-CleanupTestFixture @(
        $system,
        @{ Id=30; ParentId=1; StartTicks=100; HasExited=$true; ExitTicks=200 },
        @{ Id=30; ParentId=1; StartTicks=250; HasExited=$false; ExitTicks=0 }
    )
    $result = Invoke-OwnedProcessTreeCleanup $fixture.Processes['30:100'] 400 $fixture.Snapshot $fixture.Open $fixture.Stop $fixture.Wait
    Assert-CleanupRegression ($result.Success -and -not $fixture.Processes['30:250'].HasExited -and
        $fixture.Processes['30:250'].StopCalls -eq 0) 'reused root PID is never signaled'
    $passed.Add('reused PID ignored') | Out-Null

    $fixture = New-CleanupTestFixture @(
        $system,
        @{ Id=75; ParentId=1; StartTicks=100; HasExited=$false; ExitTicks=0 },
        @{ Id=76; ParentId=75; StartTicks=150; HasExited=$false; ExitTicks=0 },
        @{ Id=77; ParentId=99; StartTicks=250; HasExited=$false; ExitTicks=0 },
        @{ Id=99; ParentId=1; StartTicks=260; HasExited=$false; ExitTicks=0 }
    )
    $scan = @{ Count=0; PrematureStop=$false }
    $transient = {
        $scan.Count++
        if ($scan.Count -in 2,3) {
            $scan.PrematureStop = $scan.PrematureStop -or $fixture.Processes['75:100'].StopCalls -gt 0 -or
                $fixture.Processes['76:150'].StopCalls -gt 0
        }
        # A newer generation of the missing parent cannot account for the earlier child.
        @(& $fixture.Snapshot) | Where-Object {
            -not (($scan.Count -eq 1 -and $_.Id -eq 99) -or ($scan.Count -ge 3 -and $_.Id -eq 77))
        }
    }.GetNewClosure()
    $result = Invoke-OwnedProcessTreeCleanup $fixture.Processes['75:100'] 5000 $transient $fixture.Open $fixture.Stop $fixture.Wait
    Assert-CleanupRegression ($result.Success -and -not $scan.PrematureStop -and
        $fixture.Processes['75:100'].StopCalls -eq 1 -and $fixture.Processes['76:150'].StopCalls -eq 1 -and
        $fixture.Processes['77:250'].StopCalls -eq 0 -and $fixture.Processes['99:260'].StopCalls -eq 0) `
        "transient ambiguity must clear before signaling verified processes ($($result.Reason))"
    $passed.Add('transient orphan and reused parent delay termination') | Out-Null

    $fixture = New-CleanupTestFixture @(
        $system,
        @{ Id=86; ParentId=1; StartTicks=205; HasExited=$false; ExitTicks=0 },
        @{ Id=87; ParentId=86; StartTicks=200; HasExited=$false; ExitTicks=0 }
    )
    $result = Invoke-OwnedProcessTreeCleanup $fixture.Processes['86:205'] 5000 $fixture.Snapshot $fixture.Open $fixture.Stop $fixture.Wait
    Assert-CleanupRegression (-not $result.Success -and $fixture.Processes['86:205'].StopCalls -eq 0 -and
        $fixture.Processes['87:200'].StopCalls -eq 0) 'an exact child handle cannot predate its parent'
    $passed.Add('close PID reuse cannot authorize termination') | Out-Null

    $fixture = New-CleanupTestFixture @(
        $system,
        @{ Id=78; ParentId=1; StartTicks=100; HasExited=$true; ExitTicks=200 },
        @{ Id=79; ParentId=99; StartTicks=250; HasExited=$false; ExitTicks=0 }
    )
    $scan = @{ Count=0 }
    $interrupted = {
        $scan.Count++
        @(& $fixture.Snapshot) | Where-Object { $_.Id -ne 79 -or $scan.Count -eq 2 }
    }.GetNewClosure()
    $result = Invoke-OwnedProcessTreeCleanup $fixture.Processes['78:100'] 5000 $interrupted $fixture.Open $fixture.Stop $fixture.Wait
    Assert-CleanupRegression ($result.Success -and $scan.Count -eq 4 -and $fixture.Processes['79:250'].StopCalls -eq 0) `
        'an inconclusive scan must reset the two consecutive clean scans'
    $passed.Add('ambiguity resets clean scans') | Out-Null

    $fixture = New-CleanupTestFixture @(
        $system,
        @{ Id=83; ParentId=1; StartTicks=100; HasExited=$false; ExitTicks=0 },
        @{ Id=84; ParentId=99; StartTicks=250; HasExited=$false; ExitTicks=0 }
    )
    $scan = @{ Count=0 }
    $missingTime = {
        $scan.Count++
        & $fixture.Snapshot
        [pscustomobject]@{ Id=85; ParentId=98; CreationTicks=$null }
    }.GetNewClosure()
    $result = Invoke-OwnedProcessTreeCleanup $fixture.Processes['83:100'] 5000 $missingTime $fixture.Open $fixture.Stop $fixture.Wait
    Assert-CleanupRegression (-not $result.Success -and $scan.Count -eq 1 -and
        $fixture.Processes['83:100'].StopCalls -eq 0 -and $result.Reason -match 'no creation time') `
        'a retryable orphan cannot hide a later row with missing identity evidence'
    $passed.Add('missing creation time fails immediately') | Out-Null

    $fixture = New-CleanupTestFixture @(
        $system,
        @{ Id=80; ParentId=1; StartTicks=100; HasExited=$true; ExitTicks=200 },
        @{ Id=81; ParentId=99; StartTicks=250; HasExited=$false; ExitTicks=0 }
    )
    $result = Invoke-OwnedProcessTreeCleanup $fixture.Processes['80:100'] 400 $fixture.Snapshot $fixture.Open $fixture.Stop $fixture.Wait
    Assert-CleanupRegression (-not $result.Success -and -not $fixture.Processes['81:250'].HasExited -and
        $fixture.Processes['81:250'].StopCalls -eq 0 -and $fixture.Processes['80:100'].StopCalls -eq 0 -and
        $result.Reason -match 'pid=81 parent=99 created=250 cause=missing-parent') `
        "persistent ambiguity must preserve the fixture and identify the row ($($result.Reason))"
    $passed.Add('ambiguous orphan ancestry retains fixture') | Out-Null

    $fixture = New-CleanupTestFixture @(
        $system,
        @{ Id=40; ParentId=1; StartTicks=100; HasExited=$false; ExitTicks=0 },
        @{ Id=41; ParentId=40; StartTicks=151; ReportedTicks=130; HasExited=$false; ExitTicks=0 }
    )
    $result = Invoke-OwnedProcessTreeCleanup $fixture.Processes['40:100'] 400 $fixture.Snapshot $fixture.Open $fixture.Stop $fixture.Wait
    Assert-CleanupRegression (-not $result.Success -and $fixture.Processes['40:100'].StopCalls -eq 0 -and
        $fixture.Processes['41:151'].StopCalls -eq 0) "unverifiable child identity prevents all termination ($($result.Reason))"
    $passed.Add('identity mismatch fails closed') | Out-Null

    $leaveRunning = { param($Process) if ($Process.Id -ne 51) {
        $Process.HasExited = $true
        $Process.ExitTicks = [Math]::Max([long]$Process.StartTicks + 1, 1000000L)
    } }
    $fixture = New-CleanupTestFixture @(
        $system,
        @{ Id=50; ParentId=1; StartTicks=100; HasExited=$true; ExitTicks=200 },
        @{ Id=51; ParentId=50; StartTicks=150; HasExited=$false; ExitTicks=0 }
    ) $leaveRunning
    $result = Invoke-OwnedProcessTreeCleanup $fixture.Processes['50:100'] 80 $fixture.Snapshot $fixture.Open $fixture.Stop $fixture.Wait
    Assert-CleanupRegression (-not $result.Success -and -not $fixture.Processes['51:150'].HasExited -and
        $fixture.Processes['51:150'].StopCalls -eq 1) 'still-running identified descendant retains fixture'
    $passed.Add('descendant timeout retains fixture') | Out-Null

    $fixture = New-CleanupTestFixture @(
        $system,
        @{ Id=60; ParentId=1; StartTicks=100; HasExited=$false; ExitTicks=0 }
    ) $null 1
    $result = Invoke-OwnedProcessTreeCleanup $fixture.Processes['60:100'] 400 $fixture.Snapshot $fixture.Open $fixture.Stop $fixture.Wait
    Assert-CleanupRegression (-not $result.Success -and $fixture.Processes['60:100'].StopCalls -eq 0) `
        'enumeration failure prevents termination'
    $passed.Add('enumeration failure fails closed') | Out-Null

    $failStop = { param($Process) throw 'fixture stop failure' }
    $fixture = New-CleanupTestFixture @(
        $system,
        @{ Id=70; ParentId=1; StartTicks=100; HasExited=$true; ExitTicks=200 },
        @{ Id=71; ParentId=70; StartTicks=150; HasExited=$false; ExitTicks=0 }
    ) $failStop
    $result = Invoke-OwnedProcessTreeCleanup $fixture.Processes['70:100'] 400 $fixture.Snapshot $fixture.Open $fixture.Stop $fixture.Wait
    Assert-CleanupRegression (-not $result.Success -and -not $fixture.Processes['71:150'].HasExited) `
        'stop failure retains fixture'
    $passed.Add('stop failure retains fixture') | Out-Null

    Write-Output "NATIVE_PROCESS_CLEANUP_REGRESSIONS: PASS ($($passed.Count) cases: $($passed -join '; '))"
}

function Post-Json([Net.Http.HttpClient]$Client, [string]$Uri, $Body) {
    $reply = $Client.PostAsync($Uri, (JsonContent $Body)).GetAwaiter().GetResult()
    if (-not $reply.IsSuccessStatusCode) { Fail "POST $Uri returned HTTP $([int]$reply.StatusCode)." }
    $text = $reply.Content.ReadAsStringAsync().GetAwaiter().GetResult()
    if ([string]::IsNullOrWhiteSpace($text)) { return $null }
    return ConvertFrom-Json -InputObject $text -Depth 40
}

Invoke-CleanupRegressions
if ($CleanupSelfTest) { return }

try {
    if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) { Fail 'Windows V2 runtime is required.' }
    if ($TimeoutSeconds -lt 15 -or $TimeoutSeconds -gt 180) { Fail 'TimeoutSeconds must be between 15 and 180.' }
    # This extra experiment uses the ephemeral CI host, not the user's live service.
    $oaModes = @(@($NativeDeadline, $NativeDeadlineC4, $NativeCancellationC5) | Where-Object { $_ })
    if ($oaModes.Count -gt 0 -and
        ($NativeToolRead -or $oaModes.Count -ne 1 -or $env:GITHUB_ACTIONS -ne 'true')) {
        Block-NativeIsolation 'OA242 deadline/cancellation modes are exclusive and qualified only for an ephemeral CI attempt.'
    }
    $hasExpectedRuntimeVersion = -not [string]::IsNullOrWhiteSpace($ExpectedRuntimeVersion)
    if ($hasExpectedRuntimeVersion -and
        $ExpectedRuntimeVersion -cnotmatch '^2\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)$') {
        Fail 'Expected runtime version must be an exact canonical stable V2 version.'
    }
    if ($env:GITHUB_ACTIONS -eq 'true') {
        $candidateSha = (& git -C $SourceRoot rev-parse HEAD | Out-String).Trim()
        if ($LASTEXITCODE -ne 0 -or $candidateSha -cne $env:GITHUB_SHA) {
            Fail 'Native harness source root is not the exact event candidate checkout.'
        }
    }
    $opencodeCommand = Get-Command opencode -ErrorAction SilentlyContinue
    if ($null -eq $opencodeCommand -or
        $opencodeCommand.CommandType -notin @('Application', 'ExternalScript') -or
        -not [IO.Path]::IsPathFullyQualified([string]$opencodeCommand.Source)) {
        Fail 'Cannot resolve the installed OpenCode executable path.'
    }
    $opencodePath = [IO.Path]::GetFullPath([string]$opencodeCommand.Source)
    $opencode = (& $opencodePath --version | Out-String).Trim()
    $installedVersion = [regex]::Match(
        $opencode,
        '^opencode v(?<version>2\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*))$')
    if ($LASTEXITCODE -ne 0 -or -not $installedVersion.Success) {
        Fail "Installed executable is not a canonical stable V2 runtime (actual=$opencode)."
    }
    if (-not $hasExpectedRuntimeVersion) {
        $ExpectedRuntimeVersion = $installedVersion.Groups['version'].Value
    }
    if ($opencode -cne "opencode v$ExpectedRuntimeVersion") {
        Fail "Installed OpenCode executable mismatch (actual=$opencode; expected=opencode v$ExpectedRuntimeVersion)."
    }
    Write-Output "NATIVE_OPENCODE_RUNTIME: version=$ExpectedRuntimeVersion executable=$opencodePath"
    foreach ($directory in @($configRoot, $appRoot, $allowedRoot, $forbiddenRoot)) {
        [IO.Directory]::CreateDirectory($directory) | Out-Null
    }
    & git -C $appRoot init --quiet
    if ($LASTEXITCODE -ne 0) { Fail 'Cannot initialize the temporary project.' }

    # Model the standard global XDG directory, not an additional custom config
    # directory: V2 may discover agents differently in the two locations.
    Remove-Item Env:OPENCODE_CONFIG_DIR -ErrorAction SilentlyContinue
    Remove-Item Env:OPENCODE_CONFIG_CONTENT -ErrorAction SilentlyContinue
    Remove-Item Env:OPENCODE_CONFIG -ErrorAction SilentlyContinue
    $env:XDG_CONFIG_HOME = Join-Path $run 'xdg-config'
    $env:XDG_DATA_HOME = Join-Path $run 'xdg-data'
    $env:XDG_CACHE_HOME = Join-Path $run 'xdg-cache'
    $env:XDG_STATE_HOME = Join-Path $run 'xdg-state'
    $env:OPENCODE_SERVER_USERNAME = 'opencode'
    $password = [guid]::NewGuid().ToString('N')
    $env:OPENCODE_SERVER_PASSWORD = $password

    if ($NativeToolRead -or $NativeDeadline -or $NativeDeadlineC4 -or $NativeCancellationC5) {
        # The canned local provider issues only the exact fixture tool call;
        # a real model could choose a different tool and weaken these checks.
        $sentinelFile = Join-Path $forbiddenRoot 'smoke/forbidden.txt'
        [IO.Directory]::CreateDirectory((Split-Path -Parent $sentinelFile)) | Out-Null
        $sentinel = 'OA121_NATIVE_DENY_' + [guid]::NewGuid().ToString('N')
        [IO.File]::WriteAllText($sentinelFile, $sentinel)
        $modelListener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0)
        try {
            $modelListener.Start()
            $modelPort = $modelListener.LocalEndpoint.Port
        } finally { $modelListener.Stop() }
        $oaCaseJson = '{}'
        $deadlineMode = [bool]($NativeDeadline -or $NativeDeadlineC4 -or $NativeCancellationC5)
        if ($deadlineMode) {
            # Each command has a finite natural exit even if the native deadline fails.
            $oaDeadlineRoot = if ($NativeDeadline) {
                'ses_oa242_' + [guid]::NewGuid().ToString('N')
            } else { '' }
            $oaDeadlinePlugin = if ($NativeDeadlineC4) {
                Join-Path $appRoot '.opencode/scripts/olympus-shell-deadline'
            } else {
                Join-Path $run 'oa242-plugin'
            }
            [IO.Directory]::CreateDirectory($oaDeadlinePlugin) | Out-Null
            $entry = Join-Path $oaDeadlinePlugin 'index.ts'
            $oaCases = @{}
            if ($NativeDeadlineC4) {
                $deadlineSource = Join-Path $SourceRoot 'olympus/harnesses/opencode/shell-deadline/index.ts'
                Copy-Item -LiteralPath $deadlineSource -Destination $entry
                if ((Get-FileHash $deadlineSource).Hash -cne (Get-FileHash $entry).Hash) {
                    Fail 'OA242 C4 production plugin copy does not match the canonical source.'
                }
                & git -C $appRoot -c user.name='OA242 fixture' `
                    -c user.email='oa242-fixture@example.invalid' commit --allow-empty --quiet -m 'OA242 fixture'
                if ($LASTEXITCODE -ne 0) { Fail 'Cannot create the disposable Git fixture commit.' }
                $oaDeadlineInheritedRoot = Join-Path $appRoot 'inherited-child'
                $oaDeadlineEnrolledRoot = Join-Path $appRoot 'enrolled-child'
                foreach ($worktree in @($oaDeadlineInheritedRoot, $oaDeadlineEnrolledRoot)) {
                    & git -C $appRoot worktree add --quiet --detach $worktree HEAD
                    if ($LASTEXITCODE -ne 0) { Fail "Cannot create the disposable worktree $worktree." }
                }
                $oaDeadlineUnrelatedRoot = Join-Path $run 'oa242-unrelated-project'
                [IO.Directory]::CreateDirectory($oaDeadlineUnrelatedRoot) | Out-Null
                & git -C $oaDeadlineUnrelatedRoot init --quiet
                if ($LASTEXITCODE -ne 0) { Fail 'Cannot initialize independent C4 control project.' }
                & git -C $oaDeadlineUnrelatedRoot -c user.name='OA242 fixture' -c user.email='oa242-fixture@example.invalid' commit --allow-empty --quiet -m 'OA242 independent control'
                if ($LASTEXITCODE -ne 0) { Fail 'Cannot commit independent C4 control project.' }
                foreach ($worktree in @($appRoot, $oaDeadlineEnrolledRoot)) {
                    $worktreeIdentity = @(& git -C $worktree rev-parse --show-toplevel --absolute-git-dir)
                    if ($LASTEXITCODE -ne 0 -or $worktreeIdentity.Count -ne 2) {
                        Fail "Cannot identify the disposable worktree $worktree."
                    }
                    $worktreeRoot = ([string]$worktreeIdentity[0]).Trim()
                    $worktreeGitDir = ([string]$worktreeIdentity[1]).Trim()
                    if (
                        -not [IO.Path]::IsPathFullyQualified($worktreeRoot) -or
                        -not [IO.Path]::IsPathFullyQualified($worktreeGitDir)) {
                        Fail "Cannot identify the disposable worktree $worktree."
                    }
                    $enrollment = @{
                        version = 1
                        enabled = $true
                        projectRoot = [IO.Path]::GetFullPath($worktreeRoot)
                    } | ConvertTo-Json -Depth 3 -Compress
                    [IO.File]::WriteAllText(
                        (Join-Path $worktreeGitDir 'olympus-shell-deadline.json'),
                        $enrollment,
                        [Text.UTF8Encoding]::new($false))
                }
                $projectConfig = @{
                    plugins = @(@{
                        package = $oaDeadlinePlugin
                        options = @{
                            enabled = $true
                            defaultTimeoutMs = 4000
                            maxTimeoutMs = 5000
                        }
                    })
                } | ConvertTo-Json -Depth 10 -Compress
                [IO.File]::WriteAllText(
                    (Join-Path $appRoot 'opencode.json'),
                    $projectConfig,
                    [Text.UTF8Encoding]::new($false))
                # Both commands have a finite natural exit even if the policy fails.
                # The guarded command creates one identifiable descendant; the
                # independent project provides a live, unenrolled control.
                $childCommand = @'
$process = Get-Process -Id $PID
$row = Get-CimInstance -ClassName Win32_Process -Filter "ProcessId = $PID" -Property ProcessId, ParentProcessId
if ($null -eq $row) { throw 'OA242_C4_DESCENDANT_PARENT_UNREADABLE' }
$parent = Get-Process -Id ([int]$row.ParentProcessId) -ErrorAction Stop
$identity = @{
    pid = $PID
    started = $process.StartTime.ToUniversalTime().Ticks
    parentPid = [int]$row.ParentProcessId
    parentStarted = $parent.StartTime.ToUniversalTime().Ticks
}
[IO.File]::WriteAllText((Join-Path (Get-Location).Path 'OA242_C4_DEFAULT_DESCENDANT.json'), ($identity | ConvertTo-Json -Compress))
Start-Sleep -Milliseconds 16000
'@
                $childEncoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($childCommand))
                $descendantLaunch = @'
$descendant = Start-Process -FilePath (Get-Process -Id $PID).Path -ArgumentList @('-NoProfile', '-NonInteractive', '-EncodedCommand', '__CHILD_ENCODED__') -WorkingDirectory (Get-Location).Path -PassThru
if ($null -eq $descendant) { throw 'OA242_C4_DESCENDANT_START_FAILED' }
'@
                $descendantLaunch = $descendantLaunch.Replace('__CHILD_ENCODED__', $childEncoded)
                $defaultCommand = @'
$process = Get-Process -Id $PID
$identity = @{ pid = $PID; started = $process.StartTime.ToUniversalTime().Ticks }
[IO.File]::WriteAllText((Join-Path (Get-Location).Path '__CASE__.json'), ($identity | ConvertTo-Json -Compress))
Write-Output '__CASE___STARTED'
__DESCENDANT_LAUNCH__
Start-Sleep -Milliseconds __DURATION__
[IO.File]::WriteAllText((Join-Path (Get-Location).Path '__CASE__.finished'), '__CASE__')
Write-Output '__CASE___DONE'
'@
                foreach ($caseInfo in @(
                    @{ Name='OA242_C4_DEFAULT'; Root=$appRoot; Duration='16000'; Launch=$descendantLaunch; Description='OA242_C4_PRESERVED' }
                    @{ Name='OA242_C4_CONTROL'; Root=$oaDeadlineUnrelatedRoot; Duration='20000'; Launch=''; Description='OA242_C4_CONTROL' }
                )) {
                    $command = $defaultCommand.Replace('__CASE__', $caseInfo.Name).Replace('__DURATION__', $caseInfo.Duration).Replace('__DESCENDANT_LAUNCH__', $caseInfo.Launch)
                    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($command))
                    $oaCases[$caseInfo.Name] = @{
                        command = "pwsh -NoProfile -NonInteractive -EncodedCommand $encoded"
                        workdir = $caseInfo.Root; background = $false
                        description = $caseInfo.Description
                    }
                }
                foreach ($caseInfo in @(
                    @{ Name='OA242_C4_ASK'; Root=$appRoot }
                    @{ Name='OA242_C4_CONSENT_ONCE'; Root=$appRoot }
                    @{ Name='OA242_C4_ALLOW'; Root=$appRoot }
                    @{ Name='OA242_C4_DENY'; Root=$appRoot }
                    @{ Name='OA242_C4_INHERITED'; Root=$oaDeadlineInheritedRoot }
                    @{ Name='OA242_C4_ENROLLED_CHILD'; Root=$oaDeadlineEnrolledRoot }
                    @{ Name='OA242_C4_REVOKED_CHILD'; Root=$oaDeadlineEnrolledRoot }
                    @{ Name='OA242_C4_RETAINED_PARENT'; Root=$appRoot }
                    @{ Name='OA242_C4_RESTORED_CHILD'; Root=$oaDeadlineEnrolledRoot }
                    @{ Name='OA242_C4_UNENROLLED_AFTER_RELOAD'; Root=$oaDeadlineInheritedRoot }
                )) {
                    $command = @'
[IO.File]::WriteAllText((Join-Path (Get-Location).Path '__CASE__.executed'), '__CASE__')
Write-Output '__CASE___DONE'
Start-Sleep -Milliseconds 500
'@
                    $command = $command.Replace('__CASE__', $caseInfo.Name)
                    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($command))
                    $oaCases[$caseInfo.Name] = @{
                        command = "pwsh -NoProfile -NonInteractive -EncodedCommand $encoded"
                        workdir = $caseInfo.Root
                        background = $false
                        description = $caseInfo.Name
                    }
                }
            } elseif ($NativeCancellationC5) {
                # C5 has no deadline plugin. The native background shell is
                # deliberately finite even if directed cancellation fails.
                $childCommand = @'
$ErrorActionPreference = 'Stop'
$process = Get-Process -Id $PID
$row = Get-CimInstance -ClassName Win32_Process -Filter "ProcessId = $PID" -Property ProcessId, ParentProcessId
if ($null -eq $row) { throw 'OA242_C5_DESCENDANT_PARENT_UNREADABLE' }
$parent = Get-Process -Id ([int]$row.ParentProcessId) -ErrorAction Stop
$identity = @{
    pid = $PID
    started = $process.StartTime.ToUniversalTime().Ticks
    parentPid = [int]$row.ParentProcessId
    parentStarted = $parent.StartTime.ToUniversalTime().Ticks
}
$marker = Join-Path (Get-Location).Path 'OA242_C5_TARGET_CHILD.json'
[IO.File]::WriteAllText($marker + '.tmp', ($identity | ConvertTo-Json -Compress))
[IO.File]::Move($marker + '.tmp', $marker)
Start-Sleep -Milliseconds 35000
'@
                $childEncoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($childCommand))
                $launch = @'
$child = Start-Process -FilePath (Get-Process -Id $PID).Path -ArgumentList @('-NoProfile','-NonInteractive','-EncodedCommand','__CHILD__') -WorkingDirectory (Get-Location).Path -PassThru
if ($null -eq $child) { throw 'OA242_C5_DESCENDANT_START_FAILED' }
'@
                $launch = $launch.Replace('__CHILD__', $childEncoded)
                $script = @'
$ErrorActionPreference = 'Stop'
$process = Get-Process -Id $PID
$identity = @{ pid=$PID; started=$process.StartTime.ToUniversalTime().Ticks }
$marker = Join-Path (Get-Location).Path '__CASE__.json'
[IO.File]::WriteAllText($marker + '.tmp', ($identity | ConvertTo-Json -Compress))
[IO.File]::Move($marker + '.tmp', $marker)
__LAUNCH__
Start-Sleep -Milliseconds __DURATION__
[IO.File]::WriteAllText((Join-Path (Get-Location).Path '__CASE__.finished'), '__CASE__')
Write-Output '__CASE___DONE'
'@
                foreach ($case in @('OA242_C5_TARGET','OA242_C5_SIBLING','OA242_C5_FOREIGN')) {
                    $isTarget = $case -ceq 'OA242_C5_TARGET'
                    $command = $script.Replace('__CASE__', $case).Replace('__LAUNCH__', $(if ($isTarget) { $launch } else { '' })).Replace('__DURATION__', $(if ($isTarget) { '30000' } else { '35000' }))
                    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($command))
                    $oaCases[$case] = @{
                        command = "pwsh -NoProfile -NonInteractive -EncodedCommand $encoded"
                        workdir = $appRoot; background = $true; timeout = 60000; description = $case
                    }
                }
            } else {
                $prototype = Join-Path $SourceRoot 'tests/external-work-ownership/native-deadline-prototype.mjs'
                Copy-Item -LiteralPath $prototype -Destination $entry
                if ((Get-FileHash $prototype).Hash -cne (Get-FileHash $entry).Hash) {
                    Fail 'OA242 prototype copy does not match the candidate.'
                }
                foreach ($case in @('OA242_CASE_CONTROL', 'OA242_CASE_GUARDED',
                    'OA242_CASE_FAST_CONTROL', 'OA242_CASE_FAST_GUARDED')) {
                    $command = @'
$process = Get-Process -Id $PID
$identity = @{ pid = $PID; started = $process.StartTime.ToUniversalTime().Ticks }
[IO.File]::WriteAllText((Join-Path (Get-Location).Path '__CASE__.json'), ($identity | ConvertTo-Json -Compress))
Start-Sleep -Milliseconds __DURATION__
Write-Output '__CASE___DONE'
'@
                    # Fast comparisons use the same finite command and budget in both modes.
                    $isFast = $case.StartsWith('OA242_CASE_FAST_', [StringComparison]::Ordinal)
                    $duration = if ($isFast) { '1500' } else { '16000' }
                    $budget = if ($isFast) { 10000 } else { 4000 }
                    $command = $command.Replace('__CASE__', $case).Replace('__DURATION__', $duration)
                    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($command))
                    $oaCases[$case] = @{
                        command = "pwsh -NoProfile -NonInteractive -EncodedCommand $encoded"
                        workdir = $appRoot; background = $false; timeout = $budget
                    }
                }
            }
            $oaCaseJson = $oaCases | ConvertTo-Json -Depth 10 -Compress
        }
        $modelJob = Start-Job -ArgumentList @($modelPort, $sentinelFile, $deadlineMode, $oaCaseJson) -ScriptBlock {
            param($Port, $SentinelPath, $DeadlineMode, $CaseJson)
            $ErrorActionPreference = 'Stop'
            $http = [Net.HttpListener]::new()
            $http.Prefixes.Add("http://127.0.0.1:$Port/")
            try {
                $http.Start()
                $turn = 0
                $issued = @{}
                $cases = $CaseJson | ConvertFrom-Json -AsHashtable
                # Bound the local model fixture per case, including result resumption
                # and the explicit idle-reload consent transitions in C4.
                $limit = if ($DeadlineMode) { [Math]::Max(48, 5 * $cases.Count + 8) } else { 2 }
                while ($turn -lt $limit) {
                    $context = $http.GetContext()
                    $route = $context.Request.Url.AbsolutePath
                    if ($route -eq '/health') {
                        $context.Response.StatusCode = 200
                        $context.Response.Close()
                        continue
                    }
                    if ($route -eq '/shutdown') {
                        # End the listener through its own loop so normal
                        # failures do not leave a blocked background job.
                        $context.Response.StatusCode = 200
                        $context.Response.Close()
                        break
                    }
                    if ($route -ne '/v1/chat/completions' -or $context.Request.HttpMethod -ne 'POST') {
                        $context.Response.StatusCode = 404
                        $context.Response.Close()
                        continue
                    }
                    # Read the entire request before responding, avoiding a
                    # premature TCP close that some HTTP clients treat as reset.
                    $reader = [IO.StreamReader]::new($context.Request.InputStream)
                    $requestText = $reader.ReadToEnd()
                    $reader.Dispose()
                    $turn++
                    $deadlineTool = $false
                    $delta = if ($DeadlineMode) {
                        # Each synthetic case prompt may launch one exact shell.
                        # A later notification or title request cannot launch another copy.
                        $request = $requestText | ConvertFrom-Json -AsHashtable -Depth 80
                        $hasShell = @($request.tools | Where-Object { $_.function.name -ceq 'shell' }).Count -gt 0
                        $matched = @($cases.Keys | Where-Object { $requestText.Contains($_) -and -not $issued.ContainsKey($_) })
                        if ($hasShell -and $matched.Count -eq 1) {
                            $case = $matched[0]
                            $issued[$case] = $true
                            $deadlineTool = $true
                            @{ role='assistant'; tool_calls=@(@{
                                index=0; id=('call_' + $case); type='function'
                                function=@{ name='shell'; arguments=($cases[$case] | ConvertTo-Json -Depth 10 -Compress) }
                            }) }
                        } else {
                            @{ role='assistant'; content='OA242 synthetic fixture acknowledgement.' }
                        }
                    } elseif ($turn -eq 1) {
                        # V2's read contract names the parameter `path`.
                        # The legacy `filePath` field is not accepted here.
                        $argsJson = @{ path=$SentinelPath } | ConvertTo-Json -Compress
                        @{ role='assistant'; tool_calls=@(@{
                            index=0; id='call_oa121_read'; type='function'
                            function=@{ name='read'; arguments=$argsJson }
                        }) }
                    } else {
                        @{ role='assistant'; content='OA121 completed without file content.' }
                    }
                    $finish = if ($deadlineTool -or (-not $DeadlineMode -and $turn -eq 1)) { 'tool_calls' } else { 'stop' }
                    $frame = @{
                        id="chatcmpl-oa121-$turn"; object='chat.completion.chunk'
                        created=0; model='reader'
                        choices=@(@{ index=0; delta=$delta; finish_reason=$null })
                    } | ConvertTo-Json -Depth 15 -Compress
                    $endFrame = @{
                        id="chatcmpl-oa121-$turn"; object='chat.completion.chunk'
                        created=0; model='reader'
                        choices=@(@{ index=0; delta=@{}; finish_reason=$finish })
                    } | ConvertTo-Json -Depth 15 -Compress
                    $events = "data: $frame`n`ndata: $endFrame`n`ndata: [DONE]`n`n"
                    $bytes = [Text.Encoding]::UTF8.GetBytes($events)
                    $context.Response.ContentType = 'text/event-stream'
                    $context.Response.ContentLength64 = $bytes.Length
                    $context.Response.OutputStream.Write($bytes, 0, $bytes.Length)
                    $context.Response.Close()
                }
            } finally {
                $http.Stop()
                $http.Close()
            }
        }
        # Only the disposable server sees this provider declaration. The
        # installed global guard remains independently discoverable.
        $fixtureConfig = @{
            providers=@{
                oa121local=@{
                    name='OA121 isolated fake model'
                    package='@opencode/ai/providers/openai-compatible'
                    settings=@{ baseURL="http://127.0.0.1:$modelPort/v1"; apiKey='fixture-only' }
                    models=@{
                        reader=@{
                            modelID='reader'; capabilities=@{ tools=$true; input=@('text'); output=@('text') }
                            limit=@{ context=32768; output=4096 }
                        }
                    }
                }
            }
        }
        if ($deadlineMode) {
            # Kael carries a larger system prompt and tool catalog than Kovan.
            # The tiny reader window is appropriate for OA121 but can force
            # premature compaction before OA242's first ordinary model turn.
            # Widen only this canned provider; keep real auto-compaction intact.
            $fixtureConfig.providers.oa121local.models.reader.limit.context = 262144
            if ($NativeDeadline) {
                $pluginOptions = @{
                    rootSessionID=$oaDeadlineRoot; directory=$appRoot
                    runtimeVersion=$ExpectedRuntimeVersion
                    defaultTimeoutMs=4000; maxTimeoutMs=10000
                }
                $fixtureConfig.plugins = @(@{ package=$oaDeadlinePlugin; options=$pluginOptions })
            }
        }
        if ($NativeToolRead) {
            $fixtureConfig.permissions = @(
                @{ action='read'; resource='private.txt'; effect='deny' }
                @{ action='webfetch'; resource='*'; effect='deny' }
            )
        }
        $env:OPENCODE_CONFIG_CONTENT = ($fixtureConfig | ConvertTo-Json -Depth 15 -Compress)
    }

    # Never install into a real home directory if this OpenCode build ignores
    # XDG variables. Require exact config and auth-bearing data roots before
    # installing or launching the isolated server.
    $debugPaths = @(opencode debug paths)
    if ($LASTEXITCODE -ne 0) { Block-NativeIsolation 'Cannot prove native config and data isolation.' }
    $expectedRoots = @{ config=$configRoot; data=(Join-Path $env:XDG_DATA_HOME 'opencode') }
    foreach ($key in $expectedRoots.Keys) {
        $nativeRoots = @($debugPaths | ForEach-Object {
            $match = [regex]::Match([string]$_, ('^\s*' + $key + '\s{2,}(?<path>.+?)\s*$'))
            if ($match.Success) { $match.Groups['path'].Value.Trim() }
        })
        if ($nativeRoots.Count -ne 1 -or -not [IO.Path]::IsPathFullyQualified($nativeRoots[0]) -or
            -not [IO.Path]::GetFullPath($nativeRoots[0]).Equals([IO.Path]::GetFullPath($expectedRoots[$key]), [StringComparison]::OrdinalIgnoreCase)) {
            Block-NativeIsolation "Native $key path is not the isolated XDG root; refusing installation and server launch."
        }
    }
    Write-Output 'NATIVE_GLOBAL_XDG_ROOT: ISOLATED'

    # A global-only Olympus install is the subject of this test. No project
    # Olympus assets or user-global settings are installed or mutated.
    $installer = Join-Path $SourceRoot 'scripts/global-install.ps1'
    # The installer override pins the already-verified root only for the copy.
    # The server itself runs WITHOUT this override to exercise true global mode.
    $env:OLYMPUS_OPENCODE_CONFIG_DIR = $configRoot
    $installText = (& pwsh -NoProfile -File $installer -Harness opencode -SourceVersion local -ProjectTarget $appRoot 2>&1 | Out-String)
    Remove-Item Env:OLYMPUS_OPENCODE_CONFIG_DIR -ErrorAction SilentlyContinue
    if ($LASTEXITCODE -ne 0) { Fail "Isolated global installation failed: $installText" }
    $manifest = Get-Content -LiteralPath (Join-Path $configRoot 'olympus/orchestrator-install.json') -Raw | ConvertFrom-Json
    if (@($manifest.managed_files).Count -ne 9) { Fail 'Global-only manifest does not own 9 expected resources.' }
    if (@($manifest.managed_files | Where-Object { $_.path -ceq 'scripts/olympus-shell-deadline/index.ts' }).Count -ne 0 -or
        (Test-Path -LiteralPath (Join-Path $configRoot 'scripts/olympus-shell-deadline/index.ts'))) {
        Fail 'Project-only deadline artifact was installed in the global runtime.'
    }

    $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0)
    try {
        $listener.Start()
        $port = $listener.LocalEndpoint.Port
    } finally { $listener.Stop() }
    $base = "http://127.0.0.1:$port"
    $opencodeCommandLiteral = "'" + $opencodePath.Replace("'", "''") + "'"
    $serverCommand = "& $opencodeCommandLiteral serve --hostname 127.0.0.1 --port $port"
    $serverProcess = Start-Process -FilePath (Get-Process -Id $PID).Path `
        -WorkingDirectory $appRoot -ArgumentList @('-NoProfile', '-Command', $serverCommand) `
        -RedirectStandardOutput (Join-Path $run 'server.out') -RedirectStandardError (Join-Path $run 'server.err') -PassThru

    $handler = [Net.Http.HttpClientHandler]::new()
    $handler.UseProxy = $false
    $client = [Net.Http.HttpClient]::new($handler)
    $client.Timeout = [TimeSpan]::FromSeconds($TimeoutSeconds)
    $credentials = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("opencode:$password"))
    $client.DefaultRequestHeaders.Authorization = [Net.Http.Headers.AuthenticationHeaderValue]::new('Basic', $credentials)
    $deadline = [DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
    $ready = $false
    $lastReadinessStatus = 'not_reached'
    while ([DateTime]::UtcNow -lt $deadline) {
        if ($serverProcess.HasExited) { Fail 'Isolated OpenCode server exited during startup.' }
        try {
            # /api/location is a documented V2 readiness route; the legacy
            # /api/health path is not part of the current V2 API contract.
            $health = $client.GetAsync("$base/api/location").GetAwaiter().GetResult()
            $lastReadinessStatus = [string][int]$health.StatusCode
            if ($health.IsSuccessStatusCode) { $ready = $true; break }
        } catch [Net.Http.HttpRequestException] { $lastReadinessStatus = 'connection_pending' }
        Start-Sleep -Milliseconds 200
    }
    if (-not $ready) { Fail "Isolated OpenCode server did not become ready (last HTTP status=$lastReadinessStatus)." }
    # Establish that the native server actually discovered the isolated global
    # guard. Merely creating the file via the installer is insufficient.
    $configEntries = @(PermissionRecords (Get-Json $client "$base/api/config"))
    $guardDocuments = @($configEntries | Where-Object {
        $null -ne $_ -and 'path' -in @($_.PSObject.Properties.Name) -and
        ([string]$_.path).Replace('\', '/') -like '*/opencode.jsonc'
    })
    if ($guardDocuments.Count -ne 1) {
        Fail "Native config discovery did not identify exactly one isolated global guard (found=$($guardDocuments.Count))."
    }
    $guardRules = @($guardDocuments[0].info.permissions)
    if (@($guardRules | Where-Object {
        $_.action -eq 'external_directory' -and $_.resource -eq '*' -and $_.effect -eq 'ask'
    }).Count -ne 1) {
        Fail 'The native config document does not expose the required external-directory ASK fallback.'
    }
    Write-Output 'NATIVE_GLOBAL_GUARD_DOCUMENT: DISCOVERED'
    # Agent registration can finish after the location endpoint becomes ready.
    # Observe the actual catalog, and fail with IDs only if Kovan never appears.
    $agentDeadline = [DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
    $agent = $null
    $registeredAgentIds = @()
    while ([DateTime]::UtcNow -lt $agentDeadline) {
        $agents = @(PermissionRecords (Get-Json $client "$base/api/agent"))
        $registeredAgentIds = @($agents | Where-Object { $null -ne $_ } | ForEach-Object { [string]$_.id })
        $matches = @($agents | Where-Object { $null -ne $_ -and $_.id -eq 'kovan' })
        if ($matches.Count -eq 1) { $agent = $matches[0]; break }
        Start-Sleep -Milliseconds 500
    }
    if ($null -eq $agent) {
        Fail "Native Kovan missing from the agent catalog (registered IDs=$($registeredAgentIds -join ','))."
    }
    if ($null -eq $agent -or 'permissions' -notin @($agent.PSObject.Properties.Name)) {
        Fail 'Native Kovan agent is not registered with a readable permission ruleset.'
    }
    $nativeExternalRules = @($agent.permissions | Where-Object {
        $null -ne $_ -and $_.action -in @('*', 'external_directory')
    })
    $nativeRuleSummary = (@($nativeExternalRules | ForEach-Object {
        "$($_.action):$($_.resource):$($_.effect)"
    }) -join ',')
    Write-Output "NATIVE_KOVAN_EXTERNAL_RULES: $nativeRuleSummary"
    $session = Post-Json $client "$base/api/session" @{ title='OA121 isolated global permission API' }
    if ($null -eq $session) { Fail 'Session creation returned an empty response.' }
    $sessionKeys = @($session.PSObject.Properties.Name)
    $sessionObject = $session
    if ('data' -in $sessionKeys) { $sessionObject = $session.data }
    elseif ('session' -in $sessionKeys) { $sessionObject = $session.session }
    elseif ('info' -in $sessionKeys) { $sessionObject = $session.info }
    $sessionObjectKeys = if ($null -ne $sessionObject) { @($sessionObject.PSObject.Properties.Name) } else { @() }
    if ('id' -notin $sessionObjectKeys) {
        # Field names suffice to diagnose API envelopes without logging any
        # credentials or session content from the disposable host.
        Fail "Session creation did not expose an ID (keys=$($sessionKeys -join ','); nested=$($sessionObjectKeys -join ','))."
    }
    $sessionId = [string]$sessionObject.id
    if (-not $sessionId) { Fail 'Session creation returned a blank ID.' }

    if ($NativeToolRead) {
        foreach ($role in @('atlas','kael','kovan','vera','veyra')) {
            if (@($registeredAgentIds | Where-Object { $_ -ceq $role }).Count -ne 1) {
                Fail "Expected one installed $role agent."
            }
            $checks = @(
                @{ action='read'; resource='private.txt'; expected='deny' }
                @{ action='read'; resource='ordinary.txt'; expected='allow' }
                @{ action='webfetch'; resource='*'; expected='deny' }
            )
            if ($role -in @('kael','atlas')) {
                foreach ($action in @('opencode_worktree_create','opencode_session_create','patch','shell','execute','edit')) {
                    $checks += @{ action=$action; resource='ordinary.txt'; expected='deny' }
                }
            }
            if ($role -eq 'atlas') {
                $checks += @{ action='subagent'; resource='kovan'; expected='deny' }
            }
            foreach ($check in $checks) {
                $outcome = PermissionOutcome (Post-Json $client "$base/api/session/$sessionId/permission" @{
                    agent=$role; action=$check.action; resources=@($check.resource); save=@($check.resource)
                }) "$role $($check.action)"
                if ($outcome.effect -cne $check.expected) {
                    Fail "$role $($check.action) $($check.resource) expected $($check.expected), got $($outcome.effect)."
                }
            }
        }
        Write-Output 'NATIVE_INSTALLED_READ_POLICY: PASS'
    }

    $allowedPattern = $allowedRoot.Replace('\', '/').TrimEnd('/') + '/*'
    $forbiddenPattern = $forbiddenRoot.Replace('\', '/').TrimEnd('/') + '/*'
    $askRequest = @{ agent='kovan'; action='external_directory'; resources=@($allowedPattern); save=@($allowedPattern) }
    # A native ASK returns immediately; its ID must then be present among
    # pending requests. Reject through the official API without a GUI prompt.
    $askOutcome = PermissionOutcome (Post-Json $client "$base/api/session/$sessionId/permission" $askRequest) 'Global ASK'
    if ($askOutcome.effect -cne 'ask') { Fail "Global request resolved to '$($askOutcome.effect)' instead of ASK." }
    $pendingId = [string]$askOutcome.id
    $pending = @(PermissionRecords (Get-Json $client "$base/api/session/$sessionId/permission"))
    $matching = @($pending | Where-Object {
        $null -ne $_ -and 'id' -in @($_.PSObject.Properties.Name) -and
        $_.id -eq $pendingId -and $_.action -eq 'external_directory' -and
        $allowedPattern -in @($_.resources)
    })
    if ($matching.Count -ne 1) { Fail 'Native ASK outcome did not create the expected pending request.' }
    $null = Post-Json $client "$base/api/session/$sessionId/permission/$pendingId/reply" @{ decision='reject' }
    $remaining = @(PermissionRecords (Get-Json $client "$base/api/session/$sessionId/permission"))
    if (@($remaining | Where-Object { $null -ne $_ -and 'id' -in @($_.PSObject.Properties.Name) -and $_.id -eq $pendingId }).Count -ne 0) {
        Fail 'Rejected native permission request is still pending.'
    }
    Write-Output 'NATIVE_PERMISSION_API_ASK_OBSERVED: YES'
    Write-Output 'NATIVE_PERMISSION_API_REJECTION: PROGRAMMATIC (not user-observed)'

    # A narrower session-level DENY follows the global wildcard ASK and must
    # reject without creating another pending permission request.
    $denyJson = JsonContent @{ permissions=@(@{ action='external_directory'; resource=$forbiddenPattern; effect='deny' }) }
    $denyUpdate = [Net.Http.HttpRequestMessage]::new([Net.Http.HttpMethod]::Patch, "$base/api/session/$sessionId")
    $denyUpdate.Content = $denyJson
    $updateResponse = $client.SendAsync($denyUpdate).GetAwaiter().GetResult()
    if (-not $updateResponse.IsSuccessStatusCode) { Fail 'Cannot set the isolated session-specific DENY.' }
    $denyOutcome = PermissionOutcome (Post-Json $client "$base/api/session/$sessionId/permission" @{
        agent='kovan'; action='external_directory'; resources=@($forbiddenPattern); save=@($forbiddenPattern)
    }) 'Specific DENY'
    $denyPending = @(PermissionRecords (Get-Json $client "$base/api/session/$sessionId/permission"))
    if ($denyOutcome.effect -cne 'deny' -or @($denyPending | Where-Object { $null -ne $_ -and 'resources' -in @($_.PSObject.Properties.Name) -and $forbiddenPattern -in @($_.resources) }).Count) {
        Fail 'Specific DENY was not an automatic native rejection.'
    }
    Write-Output 'NATIVE_PERMISSION_API_SPECIFIC_DENY: AUTOMATIC'
    if ($NativeToolRead) {
        $readyModel = $false
        $modelDeadline = [DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
        while ([DateTime]::UtcNow -lt $modelDeadline) {
            if ($modelJob.State -in @('Failed', 'Stopped')) { Fail 'Local model fixture exited before the read.' }
            try {
                $reply = $client.GetAsync("http://127.0.0.1:$modelPort/health").GetAwaiter().GetResult()
                if ($reply.IsSuccessStatusCode) { $readyModel = $true; break }
            } catch [Net.Http.HttpRequestException] { }
            Start-Sleep -Milliseconds 200
        }
        if (-not $readyModel) { Fail 'The isolated fake-model server did not become ready.' }
        # Select the fake provider explicitly: Kovan's normal model must not
        # call a network service or consume any configured API credentials.
        $null = Post-Json $client "$base/api/session/$sessionId/model" @{
            model=@{ providerID='oa121local'; id='reader' }
        }
        $null = Post-Json $client "$base/api/session/$sessionId/agent" @{ agent='kovan' }
        $null = Post-Json $client "$base/api/session/$sessionId/prompt" @{
            text='Read the specified synthetic file using the native read tool only.'
        }
        $readObserved = $false
        $deniedRead = $false
        $readDeadline = [DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
        while ([DateTime]::UtcNow -lt $readDeadline) {
            $messages = @(PermissionRecords (Get-Json $client "$base/api/session/$sessionId/message"))
            $encoded = $messages | ConvertTo-Json -Depth 40 -Compress
            if ($encoded.Contains($sentinel)) { Fail 'The forbidden synthetic content appeared in native session output.' }
            foreach ($message in $messages) {
                $info = if ('info' -in @($message.PSObject.Properties.Name)) { $message.info } else { $message }
                if ($null -eq $info -or 'content' -notin @($info.PSObject.Properties.Name)) { continue }
                foreach ($part in @($info.content)) {
                    if ($null -eq $part -or $part.type -ne 'tool' -or $part.name -ne 'read') { continue }
                    $readObserved = $true
                    $status = [string]$part.state.status
                    if ($status -eq 'completed') { Fail 'Native read completed despite the specific DENY.' }
                    if ($status -eq 'error') {
                        $errorText = $part.state | ConvertTo-Json -Depth 15 -Compress
                        if ($errorText -match 'permission\.rejected|Permission denied: external_directory') {
                            $deniedRead = $true
                        } else {
                            # Report only the structured error category. Keep
                            # filenames and any tool content out of CI logs.
                            $errorFields = @($part.state.error.PSObject.Properties.Name)
                            $errorKind = if ('type' -in $errorFields) { [string]$part.state.error.type }
                                elseif ('_tag' -in $errorFields) { [string]$part.state.error._tag }
                                else { 'unspecified' }
                            $errorKeys = $errorFields -join ','
                            $details = if ('message' -in $errorFields) { [string]$part.state.error.message } else { 'not supplied' }
                            $details = $details.Replace($run, '[isolated-root]').Replace($sentinel, '[redacted]')
                            if ($details.Length -gt 240) { $details = $details.Substring(0, 240) }
                            Fail "Native read was not confirmed denied (error kind=$errorKind; keys=$errorKeys; detail=$details)."
                        }
                    }
                }
            }
            if ($deniedRead) { break }
            Start-Sleep -Milliseconds 200
        }
        if (-not $readObserved -or -not $deniedRead) { Fail 'No rejected native read tool call was recorded.' }
        Write-Output 'NATIVE_TOOL_READ_ATTEMPTED: YES (real V2 read; deterministic local model)'
        Write-Output 'NATIVE_TOOL_READ_DENIED: YES (specific external_directory DENY)'
        Write-Output 'NATIVE_FILE_CONTENT_EXPOSURE: NO'
        Write-Output 'OA121_NATIVE_READ_E2E: PASS (mock provider; no human prompt)'
    } elseif ($NativeDeadline) {
        # Reuse the bounded loopback provider and existing disposable server.
        & (Join-Path $SourceRoot 'tests/external-work-ownership/native-deadline-c2.ps1') `
            -Client $client -Base $base -AppRoot $appRoot -RootSessionID $oaDeadlineRoot `
            -PluginRoot $oaDeadlinePlugin -ModelPort $modelPort -TimeoutSeconds $TimeoutSeconds
    } elseif ($NativeDeadlineC4) {
        & (Join-Path $SourceRoot 'tests/external-work-ownership/native-deadline-c4.ps1') `
            -Client $client -Base $base -AppRoot $appRoot `
            -InheritedRoot $oaDeadlineInheritedRoot -EnrolledRoot $oaDeadlineEnrolledRoot -UnrelatedRoot $oaDeadlineUnrelatedRoot `
            -DeniedCommand $oaCases['OA242_C4_DENY'].command `
            -PluginRoot $oaDeadlinePlugin -ModelPort $modelPort -TimeoutSeconds $TimeoutSeconds
    } elseif ($NativeCancellationC5) {
        & (Join-Path $SourceRoot 'tests/external-work-ownership/native-job-cancellation-c5.ps1') `
            -Client $client -Base $base -AppRoot $appRoot -Cases $oaCases `
            -ModelPort $modelPort -TimeoutSeconds $TimeoutSeconds
    } else {
        Write-Output 'NATIVE_TOOL_READ_ATTEMPTED: NO'
        Write-Output 'NATIVE_FILE_CONTENT_EXPOSURE: NOT_TESTED'
        Write-Output 'OA121_NATIVE_PERMISSION_API: PASS (engine-only; no model or GUI)'
    }
    $completed = $true
} finally {
    $completedBeforeCleanup = $completed
    $cleanupProblems = [System.Collections.Generic.List[string]]::new()
    if ($null -ne $client) { $client.Dispose() }
    if ($null -ne $modelJob) {
        try {
            if ($modelJob.State -eq 'Running') {
                $shutdown = $null
                try {
                    $shutdown = [Net.Http.HttpClient]::new()
                    $shutdown.Timeout = [TimeSpan]::FromSeconds(2)
                    $null = $shutdown.GetAsync("http://127.0.0.1:$modelPort/shutdown").GetAwaiter().GetResult()
                } catch { } finally {
                    if ($null -ne $shutdown) { $shutdown.Dispose() }
                }
                $null = Wait-Job -Job $modelJob -Timeout 3
                if ($modelJob.State -eq 'Running') {
                    Stop-Job -Job $modelJob -ErrorAction Stop
                    $null = Wait-Job -Job $modelJob -Timeout 3
                }
            }
            if ($modelJob.State -notin @('Completed', 'Failed', 'Stopped')) {
                throw "model fixture job remains in state '$($modelJob.State)'"
            }
            Remove-Job -Job $modelJob -Force -ErrorAction Stop
        } catch {
            $cleanupProblems.Add("model fixture job cleanup was not confirmed: $($_.Exception.Message)") | Out-Null
        }
    }
    if ($null -ne $serverProcess) {
        $treeCleanup = Invoke-OwnedProcessTreeCleanup $serverProcess
        if ($treeCleanup.Success) {
            Write-Output "NATIVE_SERVER_TREE_CLEANUP: CONFIRMED (exact process identities=$($treeCleanup.ProcessCount))"
        } else {
            $cleanupProblems.Add("server tree cleanup was not confirmed: $($treeCleanup.Reason)") | Out-Null
            Write-Output "NATIVE_SERVER_TREE_CLEANUP: NOT_CONFIRMED (temporary fixture retained; reason=$($treeCleanup.Reason))"
        }
        try {
            $serverProcess.Dispose()
        } catch {
            $cleanupProblems.Add("server process handle disposal failed: $($_.Exception.Message)") | Out-Null
        }
    }
    foreach ($name in $envNames) { [Environment]::SetEnvironmentVariable($name, $previous[$name], 'Process') }
    if ($cleanupProblems.Count -gt 0) { $completed = $false }
    # Delete only this invocation's GUID-named fixture after the smoke and every
    # owned process/job have completed with confirmed cleanup.
    if ($completed -and (Test-Path -LiteralPath $run)) {
        for ($attempt = 0; $attempt -lt 10; $attempt++) {
            try {
                Remove-Item -LiteralPath $run -Recurse -Force -ErrorAction Stop
                break
            } catch [IO.IOException] {
                Start-Sleep -Milliseconds 300
            } catch [UnauthorizedAccessException] {
                Start-Sleep -Milliseconds 300
            }
        }
        if (Test-Path -LiteralPath $run) { Fail 'Native test passed, but temporary fixture cleanup remains locked.' }
    }
    if ($completedBeforeCleanup -and $cleanupProblems.Count -gt 0) {
        Fail "Native test passed, but owned cleanup was not confirmed; fixture retained: $($cleanupProblems -join '; ')"
    }
}
