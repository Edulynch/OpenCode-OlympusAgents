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
                # The CIM-to-handle tolerance cannot override two exact process start times.
                if ($identity.StartTicks -lt $parentIdentity.StartTicks) {
                    throw "PROCESS_IDENTITY_MISMATCH: PID $($row.Id) predates parent PID $($parent.Id)"
                }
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

    $ambiguity = $null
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
            # Both rows use the same CIM precision. A later generation is never this parent.
            $parentGenerationUnclear = $null -eq $parentRows[0].CreationTicks -or
                ($null -ne $row.CreationTicks -and
                    $parentRows[0].CreationTicks -gt $row.CreationTicks)
        }
        if (-not $parentMissing -and -not $parentGenerationUnclear) { continue }
        if ($null -eq $row.CreationTicks) {
            throw 'an orphaned process has no creation time to exclude it from the owned tree'
        }
        # A child may outlive the server and create another process afterward.
        # Without an intact parent chain, only pre-server processes can be ruled out.
        if ([decimal]$row.CreationTicks -ge ([decimal]$root.StartTicks - 10)) {
            $cause = if ($parentMissing) { 'missing-parent' } else { 'uncertain-parent-generation' }
            $detail = "pid=$($row.Id) parent=$($row.ParentId) created=$($row.CreationTicks) cause=$cause"
            if ($AbsentPids.Contains([int]$row.ParentId)) {
                throw "a live descendant has a confirmed absent intermediary: $detail"
            }
            if (-not $parentMissing -and $null -eq $parentRows[0].CreationTicks) {
                throw "parent creation time is unavailable: $detail"
            }
            # Keep scanning so an inconclusive row cannot hide a hard identity failure.
            if ($null -eq $ambiguity) { $ambiguity = $detail }
        }
    }
    return $ambiguity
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
        $ambiguity = $null

        while ($watch.ElapsedMilliseconds -lt $TimeoutMilliseconds) {
            $snapshot = @(& $SnapshotProvider)
            if ($watch.ElapsedMilliseconds -ge $TimeoutMilliseconds) {
                if ($null -ne $ambiguity) { break }
                throw 'process enumeration exceeded the cleanup deadline'
            }
            $absentPids = [System.Collections.Generic.List[int]]::new()
            $ambiguity = Add-VerifiedProcessDescendants $nodes $snapshot $OpenProcessProvider $absentPids
            if ($null -ne $ambiguity) {
                # A fresh snapshot can resolve missing ancestry. Never signal from this scan.
                Write-Verbose "Rechecking orphan ancestry: $ambiguity"
                $cleanScans = 0
                $remaining = [int]($TimeoutMilliseconds - $watch.ElapsedMilliseconds)
                if ($remaining -gt 0) { Start-Sleep -Milliseconds ([Math]::Min(75, $remaining)) }
                continue
            }
            if ($watch.ElapsedMilliseconds -ge $TimeoutMilliseconds) { break }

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
        if ($null -ne $ambiguity) {
            throw "orphan ancestry remained unprovable at the cleanup deadline: $ambiguity"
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
