[CmdletBinding()]
param(
    [string]$SourceRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..')),
    [int]$TimeoutSeconds = 45,
    [switch]$NativeToolRead,
    [switch]$NativeDeadline,
    [switch]$CleanupSelfTest
)

# The default smoke validates V2's permission engine without a model or GUI.
# NativeToolRead additionally uses a loopback-only, deterministic fake model
# to exercise the real read tool; no paid provider or user approval is involved.
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$run = Join-Path ([IO.Path]::GetFullPath([IO.Path]::GetTempPath())) ('opencode/oa121-native-api-' + [guid]::NewGuid().ToString('N'))
$configRoot = Join-Path $run 'xdg-config/opencode'
$appRoot = Join-Path $run 'app'
$allowedRoot = Join-Path $run 'allowed'
$forbiddenRoot = Join-Path $run 'forbidden'
$envNames = @('OPENCODE_CONFIG_DIR', 'OPENCODE_CONFIG_CONTENT', 'OPENCODE_CONFIG',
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

function Get-ProcessIdentityValue($Process, [string]$Name) {
    $getter = "get_$Name"
    if ($null -ne $Process.PSObject.Methods[$getter]) {
        return $Process.$getter()
    }
    return $Process.$Name
}

function Get-IdentityRootException($Exception) {
    while ($null -ne $Exception.InnerException) {
        $Exception = $Exception.InnerException
    }
    return $Exception
}

function Get-ProcessIdentity($Process) {
    $field = 'Process'
    try {
        if ($null -eq $Process) {
            throw 'PROCESS_IDENTITY_UNREADABLE: process handle is null'
        }
        $field = 'Id'
        $idValue = Get-ProcessIdentityValue $Process 'Id'
        if ($null -eq $idValue) {
            throw 'PROCESS_IDENTITY_UNREADABLE: PID is unavailable'
        }
        $id = [int]$idValue
        if ($null -ne $Process.PSObject.Properties['StartTicks']) {
            $startTicks = [long]$Process.StartTicks
        } else {
            $field = 'StartTime'
            $startTime = Get-ProcessIdentityValue $Process 'StartTime'
            if ($null -eq $startTime) { throw 'StartTime is null' }
            if ($startTime -isnot [DateTime]) { throw "StartTime has unsupported type '$($startTime.GetType().FullName)'" }
            $startTicks = $startTime.ToUniversalTime().Ticks
        }
        $field = 'HasExited'
        $hasExitedValue = Get-ProcessIdentityValue $Process 'HasExited'
        if ($null -eq $hasExitedValue) {
            throw 'HasExited is unavailable'
        }
        $hasExited = [bool]$hasExitedValue
        $exitTicks = $null
        $exitTimeKnown = $false
        $exitTimeError = ''
        if ($hasExited) {
            if ($null -ne $Process.PSObject.Properties['ExitTicks']) {
                if ($null -ne $Process.ExitTicks) {
                    $candidateExitTicks = [long]$Process.ExitTicks
                    if ($candidateExitTicks -gt 0) {
                        $exitTicks = $candidateExitTicks
                        $exitTimeKnown = $true
                    } else {
                        $exitTimeError = 'ExitTicks is not positive'
                    }
                } else {
                    $exitTimeError = 'ExitTicks is null'
                }
            } else {
                $field = 'ExitTime'
                try {
                    $exitTime = Get-ProcessIdentityValue $Process 'ExitTime'
                    if ($null -eq $exitTime) {
                        $exitTimeError = 'ExitTime getter returned null'
                    } elseif ($exitTime -isnot [DateTime]) {
                        $exitTimeError = "ExitTime has unsupported type '$($exitTime.GetType().FullName)'"
                    } else {
                        $exitTicks = $exitTime.ToUniversalTime().Ticks
                        $exitTimeKnown = $true
                    }
                } catch {
                    $exitFailure = Get-IdentityRootException $_.Exception
                    if ($exitFailure -isnot [InvalidOperationException]) {
                        throw "PROCESS_IDENTITY_UNREADABLE: ExitTime: $($exitFailure.GetType().FullName): $($exitFailure.Message)"
                    }
                    $exitTimeError = "$($exitFailure.GetType().Name): $($exitFailure.Message)"
                }
            }
        }
        if ($id -lt 0 -or $startTicks -le 0 -or
            ($hasExited -and $exitTimeKnown -and $exitTicks -lt $startTicks)) {
            throw 'process identity fields are invalid'
        }
        return [pscustomobject]@{
            Id = $id
            StartTicks = $startTicks
            HasExited = $hasExited
            ExitTicks = $exitTicks
            ExitTimeKnown = $exitTimeKnown
            ExitTimeError = $exitTimeError
            State = if ($hasExited) { 'ABSENT' } else { 'PRESENT' }
        }
    } catch {
        $failure = Get-IdentityRootException $_.Exception
        if ($failure.Message -match '^PROCESS_IDENTITY_(?:UNREADABLE|MISMATCH|ABSENT):') { throw }
        throw "PROCESS_IDENTITY_UNREADABLE: $field`: $($failure.GetType().FullName): $($failure.Message)"
    }
}

function Test-ProcessCreationMatch([long]$Left, [long]$Right) {
    # CIM rounds DMTF creation times to microseconds; Process.StartTime can retain 100 ns ticks.
    $delta = [decimal]$Left - [decimal]$Right
    return $delta -ge -10 -and $delta -le 10
}

function Test-ProcessCreationWithinLifetime([long]$CreatedTicks, $ParentIdentity) {
    if ([decimal]$CreatedTicks -lt ([decimal]$ParentIdentity.StartTicks - 10)) { return $false }
    if ($ParentIdentity.HasExited) {
        if (-not $ParentIdentity.ExitTimeKnown) {
            throw "PROCESS_ANCESTRY_UNPROVABLE: exited PID $($ParentIdentity.Id) has no exact ExitTime ($($ParentIdentity.ExitTimeError))"
        }
        return [decimal]$CreatedTicks -le ([decimal]$ParentIdentity.ExitTicks + 10)
    }
    # The row was captured before this later exact-parent check while the parent is live.
    return $true
}

function Get-ProcessSnapshot {
    $rows = @(Get-CimInstance -ClassName Win32_Process -OperationTimeoutSec 2 `
        -Property ProcessId, ParentProcessId, CreationDate -ErrorAction Stop)
    $snapshot = foreach ($row in $rows) {
        if ($null -eq $row.ProcessId -or $null -eq $row.ParentProcessId) {
            throw 'process enumeration returned a row without PID/parent identity'
        }
        $createdTicks = $null
        if ($null -ne $row.CreationDate) {
            try {
                $created = if ($row.CreationDate -is [DateTime]) {
                    $row.CreationDate
                } else {
                    [Management.ManagementDateTimeConverter]::ToDateTime([string]$row.CreationDate)
                }
                $createdTicks = $created.ToUniversalTime().Ticks
            } catch {
                # Creation time is required only for a row whose parent may be
                # an owned process. Such a row fails closed during tree proof.
                $createdTicks = $null
            }
        }
        [pscustomobject]@{
            Id = [int]$row.ProcessId
            ParentId = [int]$row.ParentProcessId
            CreationTicks = $createdTicks
        }
    }
    return @($snapshot)
}

function New-ProcessNode($Process, $Identity, [int]$Depth, [string]$ParentKey) {
    return [pscustomobject]@{
        Id = [int]$Identity.Id
        StartTicks = [long]$Identity.StartTicks
        HasExited = [bool]$Identity.HasExited
        ExitTicks = $Identity.ExitTicks
        ExitTimeKnown = [bool]$Identity.ExitTimeKnown
        ExitTimeError = [string]$Identity.ExitTimeError
        State = [string]$Identity.State
        Process = $Process
        Depth = $Depth
        ParentKey = $ParentKey
        Key = "$($Identity.Id):$($Identity.StartTicks)"
    }
}

function Update-ProcessNode($Node) {
    $identity = Get-ProcessIdentity $Node.Process
    if ($identity.Id -ne $Node.Id -or
        -not (Test-ProcessCreationMatch $identity.StartTicks $Node.StartTicks)) {
        throw "PROCESS_IDENTITY_MISMATCH: process handle changed while tracking PID $($Node.Id)."
    }
    $Node.HasExited = $identity.HasExited
    $Node.ExitTicks = $identity.ExitTicks
    $Node.ExitTimeKnown = $identity.ExitTimeKnown
    $Node.ExitTimeError = $identity.ExitTimeError
    $Node.State = $identity.State
    return $identity
}

function Add-VerifiedProcessDescendants(
    [System.Collections.Generic.List[object]]$Nodes,
    [object[]]$Snapshot,
    [scriptblock]$OpenProcessProvider,
    [System.Collections.Generic.List[int]]$AbsentPids
) {
    if ($Snapshot.Count -eq 0) { throw 'process enumeration returned no rows' }
    $rows = [System.Collections.Generic.List[object]]::new()
    $seenIds = @{}
    foreach ($item in $Snapshot) {
        if ($null -eq $item -or
            $null -eq $item.PSObject.Properties['Id'] -or
            $null -eq $item.PSObject.Properties['ParentId']) {
            throw 'process enumeration returned an incomplete row'
        }
        $id = [int]$item.Id
        $parentId = [int]$item.ParentId
        if ($id -lt 0 -or $parentId -lt 0 -or $seenIds.ContainsKey($id)) {
            throw 'process enumeration returned an invalid or duplicate PID'
        }
        $seenIds[$id] = $true
        $createdTicks = $null
        if ($null -ne $item.PSObject.Properties['CreationTicks'] -and
            $null -ne $item.CreationTicks) {
            $createdTicks = [long]$item.CreationTicks
        }
        $null = $rows.Add([pscustomobject]@{
            Id = $id
            ParentId = $parentId
            CreationTicks = $createdTicks
        })
    }

    $root = $Nodes[0]
    $rootIdentity = Update-ProcessNode $root
    $rootRows = @($rows | Where-Object { $_.Id -eq $root.Id })
    foreach ($row in $rootRows) {
        if ($null -eq $row.CreationTicks) {
            throw 'the server PID has no verifiable creation time'
        }
        if (Test-ProcessCreationMatch $row.CreationTicks $root.StartTicks) { continue }
        if ($rootIdentity.HasExited -and $rootIdentity.ExitTimeKnown -and
            [decimal]$row.CreationTicks -gt ([decimal]$rootIdentity.ExitTicks + 10)) {
            continue
        }
        if ($rootIdentity.HasExited -and -not $rootIdentity.ExitTimeKnown) {
            throw "PROCESS_IDENTITY_UNREADABLE: root PID $($root.Id) has no exact ExitTime to distinguish PID reuse ($($rootIdentity.ExitTimeError))"
        }
        throw 'PROCESS_IDENTITY_MISMATCH: the server PID was reused with a different creation identity'
    }
    if (-not $rootIdentity.HasExited -and $rootRows.Count -ne 1) {
        throw 'the live server process is missing from the complete process snapshot'
    }

    $queue = [System.Collections.Generic.Queue[object]]::new()
    foreach ($node in $Nodes) { $queue.Enqueue($node) }
    $visited = @{}
    while ($queue.Count -gt 0) {
        $parent = $queue.Dequeue()
        if ($visited.ContainsKey($parent.Key)) { continue }
        $visited[$parent.Key] = $true
        $null = Update-ProcessNode $parent
        foreach ($row in @($rows | Where-Object { $_.ParentId -eq $parent.Id })) {
            if ($null -eq $row.CreationTicks) {
                throw "a possible child of PID $($parent.Id) has no verifiable creation time"
            }
            if ([decimal]$row.CreationTicks -gt ([decimal][DateTime]::UtcNow.Ticks + 10)) {
                throw 'process enumeration returned a future creation time'
            }
            if ($row.Id -eq $parent.Id) { throw 'process enumeration returned a self-parented process' }

            $existing = @($Nodes | Where-Object {
                $_.Id -eq $row.Id -and (Test-ProcessCreationMatch $_.StartTicks $row.CreationTicks)
            })
            if ($existing.Count -gt 1) { throw 'multiple tracked generations match one process row' }
            if ($existing.Count -eq 1) {
                $child = $existing[0]
                # ParentKey retains the ancestry proof established before this parent exited.
                if ($child.ParentKey -ceq $parent.Key) {
                    $null = Update-ProcessNode $child
                    $queue.Enqueue($child)
                    continue
                }
                $knownParent = @($Nodes | Where-Object { $_.Key -ceq $child.ParentKey })
                if ($knownParent.Count -eq 1 -and $knownParent[0].Id -eq $row.ParentId) { continue }
                throw 'a tracked process has conflicting parent identity'
            }

            $matchingParents = @()
            foreach ($candidateParent in $Nodes) {
                if ($candidateParent.Id -ne $row.ParentId) { continue }
                $candidateParentIdentity = Update-ProcessNode $candidateParent
                if (Test-ProcessCreationWithinLifetime $row.CreationTicks $candidateParentIdentity) {
                    $matchingParents += $candidateParent
                }
            }
            if ($matchingParents.Count -eq 0) { continue }
            if ($matchingParents.Count -ne 1) {
                throw 'a child PID maps to multiple parent process generations'
            }
            $matchedParent = $matchingParents[0]
            if ($matchedParent.Key -ne $parent.Key) { continue }

            $process = $null
            try {
                $process = & $OpenProcessProvider $row.Id
                if ($null -eq $process) {
                    throw "PROCESS_IDENTITY_UNREADABLE: opener returned null for PID $($row.Id) without absence proof"
                }
                if ($null -ne $process.PSObject.Properties['IdentityState'] -and
                    $process.IdentityState -ceq 'ABSENT') {
                    if ([int]$process.Id -ne $row.Id) {
                        throw "PROCESS_IDENTITY_MISMATCH: absent-process result names a different PID than $($row.Id)"
                    }
                    $AbsentPids.Add([int]$row.Id) | Out-Null
                    $process = $null
                    continue
                }
                $identity = Get-ProcessIdentity $process
                if ($identity.Id -ne $row.Id -or
                    -not (Test-ProcessCreationMatch $identity.StartTicks $row.CreationTicks)) {
                    throw "PROCESS_IDENTITY_MISMATCH: PID $($row.Id) was reused or its creation identity disagrees with the snapshot"
                }
                $parentIdentity = Update-ProcessNode $parent
                if (-not (Test-ProcessCreationWithinLifetime $row.CreationTicks $parentIdentity)) {
                    if ($process -is [IDisposable]) { $process.Dispose() }
                    continue
                }
                $child = New-ProcessNode $process $identity ($parent.Depth + 1) $parent.Key
                $null = $Nodes.Add($child)
                $process = $null
                $queue.Enqueue($child)
            } catch {
                if ($null -ne $process -and $process -is [IDisposable]) { $process.Dispose() }
                throw
            }
        }
    }

    foreach ($row in $rows) {
        if ($row.ParentId -eq 0) { continue }
        if ($AbsentPids.Contains([int]$row.Id)) { continue }
        $tracked = @($Nodes | Where-Object {
            $_.Id -eq $row.Id -and $null -ne $row.CreationTicks -and
            (Test-ProcessCreationMatch $_.StartTicks $row.CreationTicks)
        })
        if ($tracked.Count -gt 0) { continue }
        $parentRows = @($rows | Where-Object { $_.Id -eq $row.ParentId })
        $parentMissing = $parentRows.Count -eq 0 -or $AbsentPids.Contains([int]$row.ParentId)
        $parentGenerationUnclear = $false
        if ($parentRows.Count -eq 1) {
            $parentGenerationUnclear = $null -eq $parentRows[0].CreationTicks -or
                ($null -ne $row.CreationTicks -and
                    [decimal]$parentRows[0].CreationTicks -gt ([decimal]$row.CreationTicks + 10))
        }
        if (-not $parentMissing -and -not $parentGenerationUnclear) { continue }
        if ($null -eq $row.CreationTicks) {
            throw 'an orphaned process has no creation time to exclude it from the owned tree'
        }
        # A child may outlive the server and create another process afterward.
        # Without an intact parent chain, only pre-server processes can be ruled out.
        if ([decimal]$row.CreationTicks -ge ([decimal]$root.StartTicks - 10)) {
            throw 'an orphaned process may descend from an exited owned process; ancestry is unprovable'
        }
    }
}

function Open-ProcessById([int]$Id) {
    try {
        return [Diagnostics.Process]::GetProcessById($Id)
    } catch [ArgumentException] {
        return [pscustomobject]@{ IdentityState = 'ABSENT'; Id = $Id }
    } catch {
        throw "PROCESS_IDENTITY_UNREADABLE: unable to open PID $Id`: $($_.Exception.Message)"
    }
}

function Invoke-OwnedProcessTreeCleanup(
    $RootProcess,
    [int]$TimeoutMilliseconds = 8000,
    [scriptblock]$SnapshotProvider = { Get-ProcessSnapshot },
    [scriptblock]$OpenProcessProvider = { param($Id) Open-ProcessById ([int]$Id) },
    [scriptblock]$StopProcessProvider = { param($Process) $Process.Kill() },
    [scriptblock]$WaitProcessProvider = { param($Process, $Milliseconds) $Process.WaitForExit([int]$Milliseconds) }
) {
    $watch = [Diagnostics.Stopwatch]::StartNew()
    $nodes = [System.Collections.Generic.List[object]]::new()
    try {
        if ($TimeoutMilliseconds -lt 1) { throw 'cleanup timeout must be positive' }
        $rootIdentity = Get-ProcessIdentity $RootProcess
        $rootNode = New-ProcessNode $RootProcess $rootIdentity 0 ''
        $rootNode.State = $rootIdentity.State
        $null = $nodes.Add($rootNode)
        $stopRequested = @{}
        $cleanScans = 0

        while ($watch.ElapsedMilliseconds -lt $TimeoutMilliseconds) {
            $snapshot = @(& $SnapshotProvider)
            if ($watch.ElapsedMilliseconds -ge $TimeoutMilliseconds) {
                throw 'process enumeration exceeded the cleanup deadline'
            }
            $absentPids = [System.Collections.Generic.List[int]]::new()
            Add-VerifiedProcessDescendants $nodes $snapshot $OpenProcessProvider $absentPids

            $active = @()
            foreach ($node in $nodes) {
                $identity = Update-ProcessNode $node
                if (-not $identity.HasExited) { $active += $node }
            }
            if ($active.Count -eq 0) {
                $cleanScans++
                if ($cleanScans -ge 2) {
                    return [pscustomobject]@{ Success = $true; Reason = ''; ProcessCount = $nodes.Count }
                }
                $remaining = [int]($TimeoutMilliseconds - $watch.ElapsedMilliseconds)
                if ($remaining -gt 0) { Start-Sleep -Milliseconds ([Math]::Min(75, $remaining)) }
                continue
            }
            $cleanScans = 0

            foreach ($node in @($active | Sort-Object Depth, StartTicks)) {
                $identity = Update-ProcessNode $node
                if ($identity.HasExited -or $stopRequested.ContainsKey($node.Key)) { continue }
                try {
                    $null = & $StopProcessProvider $node.Process
                    $stopRequested[$node.Key] = $true
                } catch {
                    $afterStop = Update-ProcessNode $node
                    if (-not $afterStop.HasExited) {
                        throw "termination request failed for an identified process: $($_.Exception.Message)"
                    }
                    $stopRequested[$node.Key] = $true
                }
            }

            foreach ($node in @($active | Sort-Object Depth, StartTicks)) {
                $identity = Update-ProcessNode $node
                if ($identity.HasExited) { continue }
                $remaining = [int]($TimeoutMilliseconds - $watch.ElapsedMilliseconds)
                if ($remaining -le 0) { break }
                $waitMilliseconds = [Math]::Min(250, $remaining)
                $null = & $WaitProcessProvider $node.Process $waitMilliseconds
                $null = Update-ProcessNode $node
            }
            $remaining = [int]($TimeoutMilliseconds - $watch.ElapsedMilliseconds)
            if ($remaining -gt 0) { Start-Sleep -Milliseconds ([Math]::Min(25, $remaining)) }
        }
        return [pscustomobject]@{
            Success = $false
            Reason = 'the identified server process tree did not terminate before the bounded deadline'
            ProcessCount = $nodes.Count
        }
    } catch {
        return [pscustomobject]@{
            Success = $false
            Reason = $_.Exception.Message
            ProcessCount = $nodes.Count
        }
    } finally {
        foreach ($node in $nodes) {
            if ($node.Key -ceq "$($RootProcess.Id):$($node.StartTicks)") { continue }
            if ($node.Process -is [IDisposable]) { $node.Process.Dispose() }
        }
    }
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
    $result = Invoke-OwnedProcessTreeCleanup $ownedRoot 400 `
        $ownedSnapshot $fixture.Open $ownedStop $fixture.Wait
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
        'a child proven while its exact parent was live remains safely cleanable after parent ExitTime becomes unavailable'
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
        @{ Id=80; ParentId=1; StartTicks=100; HasExited=$true; ExitTicks=200 },
        @{ Id=81; ParentId=99; StartTicks=250; HasExited=$false; ExitTicks=0 }
    )
    $result = Invoke-OwnedProcessTreeCleanup $fixture.Processes['80:100'] 400 $fixture.Snapshot $fixture.Open $fixture.Stop $fixture.Wait
    Assert-CleanupRegression (-not $result.Success -and -not $fixture.Processes['81:250'].HasExited -and
        $fixture.Processes['81:250'].StopCalls -eq 0) 'orphaned process with ambiguous ownership is untouched'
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
    if ($NativeDeadline -and ($NativeToolRead -or $env:GITHUB_ACTIONS -ne 'true')) {
        Block-NativeIsolation 'OA242 deadline mode is exclusive and currently qualified only for an ephemeral CI attempt.'
    }
    $opencode = (opencode --version | Out-String).Trim()
    $latest = (npm view @opencode/cli version | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or $opencode -cne "opencode v$latest") {
        Fail "Latest stable OpenCode V2 gate failed (native=$opencode; published=$latest)."
    }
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

    if ($NativeToolRead -or $NativeDeadline) {
        # A canned local provider issues exactly one read call. A real model
        # could choose a different tool, which would weaken the security test.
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
        if ($NativeDeadline) {
            # Each command has a finite natural exit even if the native deadline fails.
            $oaDeadlineRoot = 'ses_oa242_' + [guid]::NewGuid().ToString('N')
            $oaDeadlinePlugin = Join-Path $run 'oa242-plugin'
            [IO.Directory]::CreateDirectory($oaDeadlinePlugin) | Out-Null
            $prototype = Join-Path $SourceRoot 'tests/external-work-ownership/native-deadline-prototype.mjs'
            $entry = Join-Path $oaDeadlinePlugin 'index.ts'
            Copy-Item -LiteralPath $prototype -Destination $entry
            if ((Get-FileHash $prototype).Hash -cne (Get-FileHash $entry).Hash) {
                Fail 'OA242 prototype copy does not match the candidate.'
            }
            $oaCases = @{}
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
            $oaCaseJson = $oaCases | ConvertTo-Json -Depth 10 -Compress
        }
        $modelJob = Start-Job -ArgumentList @($modelPort, $sentinelFile, [bool]$NativeDeadline, $oaCaseJson) -ScriptBlock {
            param($Port, $SentinelPath, $DeadlineMode, $CaseJson)
            $ErrorActionPreference = 'Stop'
            $http = [Net.HttpListener]::new()
            $http.Prefixes.Add("http://127.0.0.1:$Port/")
            try {
                $http.Start()
                $turn = 0
                $limit = if ($DeadlineMode) { 48 } else { 2 }
                $issued = @{}
                $cases = $CaseJson | ConvertFrom-Json -AsHashtable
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
                        # Each of the four synthetic case prompts may launch one exact shell.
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
        if ($NativeDeadline) {
            # Kael carries a larger system prompt and tool catalog than Kovan.
            # The tiny reader window is appropriate for OA121 but can force
            # premature compaction before OA242's first ordinary model turn.
            # Widen only this canned provider; keep real auto-compaction intact.
            $fixtureConfig.providers.oa121local.models.reader.limit.context = 262144
            $fixtureConfig.plugins = @(@{
                package=$oaDeadlinePlugin
                options=@{
                    rootSessionID=$oaDeadlineRoot; directory=$appRoot
                    defaultTimeoutMs=4000; maxTimeoutMs=10000
                }
            })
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
    $env:OPENCODE_CONFIG_DIR = $configRoot
    $installText = (& pwsh -NoProfile -File $installer -Harness opencode -SourceVersion local -ProjectTarget $appRoot 2>&1 | Out-String)
    Remove-Item Env:OPENCODE_CONFIG_DIR -ErrorAction SilentlyContinue
    if ($LASTEXITCODE -ne 0) { Fail "Isolated global installation failed: $installText" }
    $manifest = Get-Content -LiteralPath (Join-Path $configRoot 'olympus/orchestrator-install.json') -Raw | ConvertFrom-Json
    if (@($manifest.managed_files).Count -ne 15) { Fail 'Global-only manifest does not own 15 expected resources.' }

    $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0)
    try {
        $listener.Start()
        $port = $listener.LocalEndpoint.Port
    } finally { $listener.Stop() }
    $base = "http://127.0.0.1:$port"
    $serverProcess = Start-Process -FilePath (Get-Process -Id $PID).Path `
        -WorkingDirectory $appRoot -ArgumentList @('-NoProfile', '-Command', "opencode serve --hostname 127.0.0.1 --port $port") `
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
