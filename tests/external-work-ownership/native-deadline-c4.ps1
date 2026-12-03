[CmdletBinding()]
param(
    [Parameter(Mandatory)][Net.Http.HttpClient]$Client,
    [Parameter(Mandatory)][string]$Base,
    [Parameter(Mandatory)][string]$AppRoot,
    [Parameter(Mandatory)][string]$InheritedRoot,
    [Parameter(Mandatory)][string]$EnrolledRoot,
    [Parameter(Mandatory)][string]$UnrelatedRoot,
    [Parameter(Mandatory)][string]$PluginRoot,
    [Parameter(Mandatory)][string]$DeniedCommand,
    [Parameter(Mandatory)][int]$ModelPort,
    [Parameter(Mandatory)][int]$TimeoutSeconds
)
# Called only inside the disposable native permission harness; C1-C3 remain separate.
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '../owned-process-tree-cleanup.ps1')

function Require-OA242C4([bool]$Condition, [string]$Label) {
    if (-not $Condition) { throw "OA242_C4_FAIL: $Label" }
}

function Get-Field($Object, [string]$Name) {
    if ($null -ne $Object) {
        $property = $Object.PSObject.Properties[$Name]
        if ($null -ne $property) { return $property.Value }
    }
}

function New-C4Session([string]$Root, [string]$Title) {
    $session = (Post-Json $Client "$Base/api/session" @{
        agent='kovan'; title=$Title
        model=@{ providerID='oa121local'; id='reader' }
        location=@{ directory=$Root }
    }).data
    Require-OA242C4 ($session.agent -ceq 'kovan' -and
        $session.location.directory -ceq $Root -and
        $session.model.providerID -ceq 'oa121local' -and $session.model.id -ceq 'reader') `
        "fixture session identity: $Title"
    return $session
}

function Set-C4ShellPermission($Session, [string]$Effect) {
    # A blanket DENY removes the shell definition from the model's tool
    # inventory. Deny the exact fixture command instead, so this case exercises
    # native execution-time permission enforcement with the deadline hook.
    $resource = '*'
    $rules = @(@{ action='shell'; resource='*'; effect='allow' })
    if ($Effect -ceq 'deny') {
        Require-OA242C4 ($DeniedCommand -cmatch '^pwsh -NoProfile -NonInteractive -EncodedCommand [A-Za-z0-9+/=]+$') 'invalid exact DENY fixture command'
        $resource = $DeniedCommand
        $rules += @{ action='shell'; resource=$resource; effect='deny' }
    } elseif ($Effect -cne 'allow') {
        throw 'OA242_C4_FAIL: unsupported shell permission fixture effect'
    }
    $content = JsonContent @{ permissions=$rules }
    $request = [Net.Http.HttpRequestMessage]::new(
        [Net.Http.HttpMethod]::Patch, "$Base/api/session/$($Session.id)")
    $request.Content = $content
    $response = $Client.SendAsync($request).GetAwaiter().GetResult()
    if (-not $response.IsSuccessStatusCode) {
        throw "OA242_C4_FAIL: cannot set isolated shell $Effect"
    }
    $response.Dispose()

    $outcome = PermissionOutcome (Post-Json $Client "$Base/api/session/$($Session.id)/permission" @{
        agent='kovan'; action='shell'; resources=@($resource); save=@($resource)
    }) "Native shell $Effect"
    Require-OA242C4 ($outcome.effect -ceq $Effect) `
        "native shell permission resolved to '$($outcome.effect)', expected '$Effect'"
    if ($Effect -ceq 'deny') {
        $other = PermissionOutcome (Post-Json $Client "$Base/api/session/$($Session.id)/permission" @{
            agent='kovan'; action='shell'; resources=@('Write-Output OA242_C4_UNRELATED_PERMISSION_PROBE')
        }) 'Native unrelated shell permission'
        Require-OA242C4 ($other.effect -ceq 'allow') 'DENY fixture unexpectedly blocks the whole shell action'
        Write-Output 'OA242_C4_DENY_POLICY: EXACT_FIXTURE_COMMAND_DENIED; OTHER_RESOURCE_ALLOWED'
    }
    return $outcome
}

function Assert-C4ProjectPlugin([string]$Root) {
    $query = 'location%5Bdirectory%5D=' + [Uri]::EscapeDataString($Root)
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $matches = @()
    do {
        $plugins = (Get-Json $Client "$Base/api/plugin?$query").data
        $matches = @($plugins | Where-Object { $_.id -ceq 'olympus.shell-deadline' })
        if ($matches.Count -eq 1 -and $matches[0].state.status -eq 'active') { break }
        Start-Sleep -Milliseconds 200
    } while ($clock.Elapsed.TotalSeconds -lt $TimeoutSeconds)
    Require-OA242C4 ($matches.Count -eq 1 -and $matches[0].state.status -eq 'active') `
        "project-local C4 plugin did not activate for $Root"
    Require-OA242C4 ($matches[0].source.type -eq 'local' -and
        [string]::Equals([IO.Path]::GetFullPath($matches[0].source.path),
            [IO.Path]::GetFullPath($PluginRoot), [StringComparison]::OrdinalIgnoreCase)) `
        "project-local C4 source mismatch for $Root"
}

function Get-C4ShellCalls([string]$SessionId) {
    $messages = @((Get-Json $Client "$Base/api/session/$SessionId/message").data)
    $calls = @($messages | Where-Object { $_.type -ceq 'assistant' } |
        ForEach-Object { $_.content } |
        Where-Object { $_.type -ceq 'tool' -and $_.name -ceq 'shell' })
    return ,$calls
}


# The persisted tool input is the original model request, published before
# executeTool. It establishes identity and input intent, never post-hook values.
function Get-C4RawInput($Call, [string]$Root, [string]$Description) {
    $inputValue = Get-Field (Get-Field $Call 'state') 'input'
    Require-OA242C4 ($null -ne $inputValue -and
        (Get-Field $inputValue 'description') -ceq $Description -and
        (Get-Field $inputValue 'workdir') -ceq $Root -and
        (Get-Field $inputValue 'background') -is [bool] -and
        (Get-Field $inputValue 'background') -eq $false -and
        $null -eq $inputValue.PSObject.Properties['timeout'] -and
        (Get-Field $inputValue 'command') -like 'pwsh -NoProfile -NonInteractive -EncodedCommand *') 'original fixture shell input does not match'
    return $inputValue
}

function Get-C4ShellRecord([string]$SessionId, [string]$Root, $Call, [string]$nativeShellId) {
    $query = 'location%5Bdirectory%5D=' + [Uri]::EscapeDataString($Root)
    $shell = (Get-Json $Client "$Base/api/shell/$($nativeShellId)?$query").data
    $raw = Get-Field (Get-Field $Call 'state') 'input'
    Require-OA242C4 ($shell.id -ceq $nativeShellId -and
        (Get-Field $shell.metadata 'sessionID') -ceq $SessionId -and
        (Get-Field $shell.metadata 'callID') -ceq $Call.id -and
        $shell.command -ceq (Get-Field $raw 'command') -and
        [string]::Equals([IO.Path]::GetFullPath($shell.cwd), [IO.Path]::GetFullPath($Root), [StringComparison]::OrdinalIgnoreCase)) 'native executor shell identity or command/cwd mismatch'
    return $shell
}

function Wait-C4Outcome([string]$SessionId, [string]$Root, [bool]$ExpectBackgroundShell) {
    $clock = [Diagnostics.Stopwatch]::StartNew()
    do {
        $calls = Get-C4ShellCalls $SessionId
        Require-OA242C4 ($calls.Count -le 1) "duplicate native shell call in $SessionId"
        if ($calls.Count -eq 1) {
            $call = $calls[0]
            $state = Get-Field $call 'state'
            $status = [string](Get-Field $state 'status')
            if ($status -ceq 'error') { return @{ Call=$call; Shell=$null } }
            if ($status -ceq 'completed') {
                if (-not $ExpectBackgroundShell) { return @{ Call=$call; Shell=$null } }
                $metadata = Get-Field $state 'metadata'
                $nativeShellId = [string](Get-Field $metadata 'shellID')
                Require-OA242C4 ((Get-Field $metadata 'status') -ceq 'running' -and $nativeShellId.StartsWith('sh_')) 'native background acknowledgement missing'
                # The running-list route omits exited commands. Use the exact
                # acknowledged ID, including for commands finishing between reads.
                $shell = Get-C4ShellRecord $SessionId $Root $call $nativeShellId
                if ($shell.status -ne 'running') { return @{ Call=$call; Shell=$shell } }
            }
        }
        Start-Sleep -Milliseconds 150
    } while ($clock.Elapsed.TotalSeconds -lt $TimeoutSeconds)
    $calls = Get-C4ShellCalls $SessionId
    $observedStatus = if ($calls.Count -eq 1) { [string](Get-Field $calls[0].state 'status') } else { 'none' }
    Write-Output "OA242_C4_OUTCOME_DIAGNOSTIC: shell_calls=$($calls.Count) last_tool_status=$observedStatus expected_background=$ExpectBackgroundShell"
    throw "OA242_C4_FAIL: native shell terminal result missing for $SessionId"
}

function Assert-C4Delivery($Result, [string]$Case, [bool]$Background, [bool]$TimedOut) {
    $sessionId = $Result.Session.id
    $call = $Result.Outcome.Call
    $state = Get-Field $call 'state'
    Require-OA242C4 ($state.status -ceq 'completed') "$Case did not produce a successful tool acknowledgement/result"
    $metadata = Get-Field $state 'metadata'
    if (-not $Background) {
        Require-OA242C4 ((Get-Field $metadata 'status') -ceq 'completed' -and
            -not (Get-Field $metadata 'shellID') -and
            @($state.content | Where-Object { $_.type -ceq 'text' -and $_.text.Contains($Case + '_DONE') }).Count -ge 1) "$Case missing direct foreground output"
    } else {
        Require-OA242C4 ($null -ne $Result.Outcome.Shell) "$Case missing exact native shell result"
        $terminal = $Result.Outcome.Shell
        if ($TimedOut) {
            Require-OA242C4 ($terminal.status -ceq 'timeout') "$Case missing native timeout"
        } else {
            Require-OA242C4 ($terminal.status -ceq 'exited' -and $terminal.exit -eq 0) "$Case missing natural exit"
        }
    }
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $ready = $false
    do {
        $messages = @((Get-Json $Client "$Base/api/session/$sessionId/message").data)
        $notices = @($messages | Where-Object {
            $_.type -ceq 'synthetic' -and (Get-Field (Get-Field $_ 'metadata') 'source') -ceq 'shell'
        })
        $expectedNotices = if ($Background) { 1 } else { 0 }
        Require-OA242C4 ($notices.Count -le $expectedNotices) "$Case unexpected or duplicate shell notice"
        $resultTime = $call.time.completed
        if ($Background -and $notices.Count -eq 1) {
            $notice = $notices[0]
            Require-OA242C4 ((Get-Field $notice.metadata 'shellID') -ceq $terminal.id) "$Case shell notice identity mismatch"
            if ($TimedOut) {
                Require-OA242C4 ((Get-Field $notice.metadata 'timeout') -eq $true) "$Case timeout notification missing"
            } else {
                Require-OA242C4 ((Get-Field $notice.metadata 'exit') -eq 0 -and $notice.text.Contains($Case + '_DONE')) "$Case background output missing"
            }
            $resultTime = $notice.time.created
        }
        $idle = @($messages | Where-Object { $_.type -ceq 'idle' }) |
            Sort-Object { $_.time.created } | Select-Object -Last 1
        $after = @($messages | Where-Object {
            $_.type -ceq 'assistant' -and $_.agent -ceq 'kovan' -and
            $_.time.created -ge $resultTime -and (Get-Field $_.time 'completed') -and
            (Get-Field $_ 'finish') -ceq 'stop' -and -not (Get-Field $_ 'error')
        })
        $ready = $notices.Count -eq $expectedNotices -and $after.Count -ge 1 -and
            $null -ne $idle -and $idle.outcome -ceq 'succeeded' -and $idle.time.created -ge $resultTime
        if (-not $ready) { Start-Sleep -Milliseconds 150 }
    } while (-not $ready -and $clock.Elapsed.TotalSeconds -lt $TimeoutSeconds)
    Require-OA242C4 $ready "$Case final notification/output and resumed response not reconciled"
}

function Read-C4ProcessMarker([string]$Path) {
    Require-OA242C4 (Test-Path -LiteralPath $Path -PathType Leaf) 'identified process marker missing'
    $identity = Get-Content -LiteralPath $Path -Raw | ConvertFrom-Json
    $pidValue = 0
    $startValue = 0L
    Require-OA242C4 ($null -ne $identity -and
        [int]::TryParse([string](Get-Field $identity 'pid'), [ref]$pidValue) -and
        [long]::TryParse([string](Get-Field $identity 'started'), [ref]$startValue) -and
        $pidValue -gt 0 -and $startValue -gt 0) 'invalid fixture process identity'
    return $identity
}

function Test-C4ProcessRunning($Expected) {
    # Only the documented negative PID lookup proves absence here. All other
    # lookup/handle/identity failures propagate rather than masquerade as exit.
    $process = $null
    try {
        try { $process = [Diagnostics.Process]::GetProcessById([int]$Expected.pid) }
        catch [ArgumentException] { return $false }
        Require-OA242C4 ($null -ne $process) 'process lookup returned no handle'
        $identity = Get-ProcessIdentity $process
        Require-OA242C4 ($identity.Id -eq [int]$Expected.pid) 'process lookup returned a different PID'
        if (-not (Test-ProcessCreationMatch $identity.StartTicks ([long]$Expected.started))) { return $false }
        return (-not $identity.HasExited)
    } finally {
        if ($null -ne $process) { $process.Dispose() }
    }
}

# C6A is a fixture-owned, read-only recovery observer. It does not receive the
# notification or the previously observed terminal status as input.
function Get-C6AData([string]$Uri) {
    $response = $Client.GetAsync($Uri).GetAwaiter().GetResult()
    try {
        if ([int]$response.StatusCode -eq 404) { return $null }
        if (-not $response.IsSuccessStatusCode) { throw "OA242_C6A_FAIL: exact read HTTP $([int]$response.StatusCode)" }
        $decoded = ConvertFrom-Json -InputObject ($response.Content.ReadAsStringAsync().GetAwaiter().GetResult()) -Depth 40
        if ($null -eq (Get-Field $decoded 'data')) { throw 'OA242_C6A_FAIL: missing native response data' }
        return $decoded.data
    } finally { $response.Dispose() }
}

function Read-C6AOriginal($Receipt) {
    if ($null -eq $Receipt) {
        return @{ Disposition='COMPLETION_UNCONFIRMED'; Reason='MISSING_RECEIPT' }
    }
    $sid = [Uri]::EscapeDataString($Receipt.SessionID)
    $session = Get-C6AData "$Base/api/session/$sid"
    if ($null -eq $session) {
        return @{ Disposition='COMPLETION_UNCONFIRMED'; Reason='SESSION_NOT_RETAINED' }
    }
    if ($session.id -cne $Receipt.SessionID -or $session.location.directory -cne $Receipt.Location) {
        return @{ Disposition='COMPLETION_UNCONFIRMED'; Reason='IDENTITY_MISMATCH' }
    }
    $calls = Get-C4ShellCalls $Receipt.SessionID
    if ($calls.Count -ne 1) {
        return @{ Disposition='COMPLETION_UNCONFIRMED'; Reason='CALL_MISSING_OR_AMBIGUOUS' }
    }
    $call = $calls[0]
    $raw = Get-Field $call.state 'input'
    $metadata = Get-Field $call.state 'metadata'
    if ($call.id -cne $Receipt.CallID -or $call.state.status -cne 'completed' -or
        (Get-Field $metadata 'shellID') -cne $Receipt.ShellID -or
        (Get-Field $metadata 'status') -cne 'running' -or
        (Get-Field $raw 'command') -cne $Receipt.Command -or
        (Get-Field $raw 'workdir') -cne $Receipt.Location) {
        return @{ Disposition='COMPLETION_UNCONFIRMED'; Reason='IDENTITY_MISMATCH' }
    }
    $encodedShellID = [Uri]::EscapeDataString($Receipt.ShellID)
    $locationQuery = 'location%5Bdirectory%5D=' + [Uri]::EscapeDataString($Receipt.Location)
    $record = Get-C6AData "$Base/api/shell/${encodedShellID}?$locationQuery"
    if ($null -eq $record) {
        return @{ Disposition='COMPLETION_UNCONFIRMED'; Reason='SHELL_NOT_RETAINED' }
    }
    if ($record.id -cne $Receipt.ShellID -or
        (Get-Field $record.metadata 'sessionID') -cne $Receipt.SessionID -or
        (Get-Field $record.metadata 'callID') -cne $Receipt.CallID -or
        $record.command -cne $Receipt.Command -or
        [long]$record.time.started -ne $Receipt.Started -or
        -not [string]::Equals([IO.Path]::GetFullPath($record.cwd),
            [IO.Path]::GetFullPath($Receipt.Location), [StringComparison]::OrdinalIgnoreCase)) {
        return @{ Disposition='COMPLETION_UNCONFIRMED'; Reason='IDENTITY_MISMATCH' }
    }
    if ($record.status -cnotin @('exited','timeout','killed') -or
        [long](Get-Field $record.time 'completed') -lt $Receipt.Started) {
        return @{ Disposition='COMPLETION_UNCONFIRMED'; Reason='NONTERMINAL_OR_UNKNOWN' }
    }
    # This small fixture must fit in one bounded native page. Missing,
    # incomplete or truncated output cannot establish the original result.
    $output = Get-C6AData "$Base/api/shell/$encodedShellID/output?$locationQuery&cursor=0&limit=65536"
    if ($null -eq $output) {
        return @{ Disposition='COMPLETION_UNCONFIRMED'; Reason='OUTPUT_NOT_RETAINED' }
    }
    if ($output.truncated -ne $false -or $output.size -le 0 -or
        $output.cursor -ne $output.size -or $output.size -gt 65536 -or
        [string]::IsNullOrWhiteSpace($output.output)) {
        return @{ Disposition='COMPLETION_UNCONFIRMED'; Reason='OUTPUT_INCOMPLETE' }
    }
    return @{ Disposition='TERMINAL_OBSERVED'; Shell=$record; Output=[string]$output.output }
}

function Assert-C6A([bool]$Condition, [string]$Reason) {
    if (-not $Condition) { throw "OA242_C6A_FAIL: $Reason" }
}

function Assert-C6APartialEffects($Recovered, $Receipt, $ExpectedShell) {
    Assert-C6A ($Recovered.Disposition -ceq 'TERMINAL_OBSERVED') 'original terminal result not recovered'
    Assert-C6A ($Recovered.Shell.status -ceq 'timeout' -and
        $Recovered.Shell.time.completed -eq $ExpectedShell.time.completed) 'recovered original terminal status differs'
    Assert-C6A ([regex]::Matches($Recovered.Output, 'OA242_C4_DEFAULT_STARTED').Count -eq 1 -and
        -not $Recovered.Output.Contains('OA242_C4_DEFAULT_DONE')) 'partial output does not match expected timeout effects'
    Assert-C6A ($Receipt.ShellID -ceq $Recovered.Shell.id) 'recovered shell identity differs'
}

function Get-C6ANoticeID($Receipt) {
    # Independent delivery witness; never an input to Read-C6AOriginal.
    $messages = @((Get-Json $Client "$Base/api/session/$($Receipt.SessionID)/message").data)
    $notices = @($messages | Where-Object {
        $_.type -ceq 'synthetic' -and
        (Get-Field (Get-Field $_ 'metadata') 'source') -ceq 'shell'
    })
    Assert-C6A ($notices.Count -eq 1 -and
        (Get-Field $notices[0].metadata 'shellID') -ceq $Receipt.ShellID -and
        (Get-Field $notices[0].metadata 'timeout') -eq $true -and
        -not [string]::IsNullOrWhiteSpace([string]$notices[0].id)) 'original timeout notice missing or duplicated'
    return $notices[0].id
}

function Invoke-C4Case([string]$Root, [string]$Name, [string]$Effect, [bool]$Background) {
    $session = New-C4Session $Root "OA242 C4 $Name"
    $null = Set-C4ShellPermission $session $Effect
    $null = Post-Json $Client "$Base/api/session/$($session.id)/prompt" @{ text=$Name }
    return @{ Session=$session; Outcome=(Wait-C4Outcome $session.id $Root $Background) }
}

Require-OA242C4 ($env:GITHUB_ACTIONS -eq 'true') 'ephemeral CI only'
Require-OA242C4 ($TimeoutSeconds -ge 15 -and $TimeoutSeconds -le 180) 'bounded test timeout'

$modelReady = $false
$modelClock = [Diagnostics.Stopwatch]::StartNew()
do {
    try {
        $health = $Client.GetAsync("http://127.0.0.1:$ModelPort/health").GetAwaiter().GetResult()
        $modelReady = $health.IsSuccessStatusCode
        $health.Dispose()
    } catch [Net.Http.HttpRequestException] { }
    if (-not $modelReady) { Start-Sleep -Milliseconds 200 }
} while (-not $modelReady -and $modelClock.Elapsed.TotalSeconds -lt $TimeoutSeconds)
Require-OA242C4 $modelReady 'isolated loopback model did not become ready'

$rootQuery = 'location%5Bdirectory%5D=' + [Uri]::EscapeDataString($AppRoot)
$plugin = $null
$clock = [Diagnostics.Stopwatch]::StartNew()
do {
    $plugins = (Get-Json $Client "$Base/api/plugin?$rootQuery").data
    $matches = @($plugins | Where-Object { $_.id -ceq 'olympus.shell-deadline' })
    if ($matches.Count -eq 1 -and $matches[0].state.status -eq 'active') {
        $plugin = $matches[0]
        break
    }
    Start-Sleep -Milliseconds 200
} while ($clock.Elapsed.TotalSeconds -lt $TimeoutSeconds)
Require-OA242C4 ($null -ne $plugin) 'project-local production plugin did not activate'
Require-OA242C4 ($plugin.source.type -eq 'local' -and
    [string]::Equals([IO.Path]::GetFullPath($plugin.source.path),
        [IO.Path]::GetFullPath($PluginRoot), [StringComparison]::OrdinalIgnoreCase)) `
    'production plugin source mismatch'
Assert-C4ProjectPlugin $InheritedRoot
Assert-C4ProjectPlugin $EnrolledRoot

# The ASK route must still correlate the real tool request and exact command.
# Only the executor outcome, not the pre-hook transcript, qualifies C4.
function Invoke-C4AskCase([string]$Name, [string]$Decision) {
    $session = New-C4Session $AppRoot "OA242 C4 $Name"
    $pattern = 'pwsh -NoProfile -NonInteractive -EncodedCommand *'
    $marker = Join-Path $AppRoot ($Name + '.executed')
    Require-OA242C4 (-not (Test-Path -LiteralPath $marker)) "$Name sentinel already exists"
    $request = [Net.Http.HttpRequestMessage]::new([Net.Http.HttpMethod]::Patch, "$Base/api/session/$($session.id)")
    $request.Content = JsonContent @{ permissions=@(@{ action='shell'; resource=$pattern; effect='ask' }) }
    $reply = $Client.SendAsync($request).GetAwaiter().GetResult()
    try { Require-OA242C4 $reply.IsSuccessStatusCode 'cannot set isolated shell ASK' }
    finally { $reply.Dispose(); $request.Dispose() }
    $prompt = $Client.PostAsync("$Base/api/session/$($session.id)/prompt", (JsonContent @{ text=$Name }))
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $ask = $null
    $call = $null
    $raw = $null
    do {
        $calls = Get-C4ShellCalls $session.id
        Require-OA242C4 ($calls.Count -le 1) "$Name duplicate shell call"
        $pending = @(PermissionRecords (Get-Json $Client "$Base/api/session/$($session.id)/permission"))
        Require-OA242C4 ($pending.Count -le 1) "$Name unexpected permission requests"
        if ($pending.Count -eq 1 -and $calls.Count -eq 1) {
            $call = $calls[0]
            $raw = Get-C4RawInput $call $AppRoot $Name
            $ask = $pending[0]
            $resources = @($ask.resources | ForEach-Object { [string]$_ })
            $source = Get-Field $ask 'source'
            Require-OA242C4 ($ask.action -ceq 'shell' -and $ask.sessionID -ceq $session.id -and
                $resources.Count -eq 1 -and $resources[0] -ceq $raw.command -and
                (Get-Field $source 'type') -ceq 'tool' -and (Get-Field $source 'id') -ceq $call.id -and
                -not [string]::IsNullOrWhiteSpace([string](Get-Field $source 'messageID'))) "$Name native ASK does not match original command and tool identity"
            $messages = @((Get-Json $Client "$Base/api/session/$($session.id)/message").data)
            $owner = @($messages | Where-Object {
                $_.type -ceq 'assistant' -and $_.id -ceq (Get-Field $source 'messageID') -and
                @($_.content | Where-Object { $_.type -ceq 'tool' -and $_.id -ceq $call.id }).Count -eq 1
            })
            Require-OA242C4 ($owner.Count -eq 1) "$Name native ASK source message mismatch"
            break
        }
        Require-OA242C4 (-not ($prompt.IsFaulted -or $prompt.IsCanceled)) "$Name prompt failed before native ASK"
        if ($calls.Count -eq 1 -and $pending.Count -eq 0) {
            Require-OA242C4 ((Get-Field $calls[0].state 'status') -notin @('completed','error')) "$Name reached terminal state without ASK"
        }
        Require-OA242C4 (-not (Test-Path -LiteralPath $marker)) "$Name executed before permission reply"
        Start-Sleep -Milliseconds 100
    } while ($clock.Elapsed.TotalSeconds -lt $TimeoutSeconds)
    Require-OA242C4 ($null -ne $ask -and $null -ne $call -and
        -not [string]::IsNullOrWhiteSpace([string]$ask.id)) "$Name matching ASK missing"
    Require-OA242C4 (-not (Test-Path -LiteralPath $marker)) "$Name executed before permission reply"
    $null = Post-Json $Client "$Base/api/session/$($session.id)/permission/$($ask.id)/reply" @{ decision=$Decision }
    $remaining = @(PermissionRecords (Get-Json $Client "$Base/api/session/$($session.id)/permission"))
    Require-OA242C4 ($remaining.Count -eq 0) "$Name permission remains pending"
    $outcome = Wait-C4Outcome $session.id $AppRoot ($Decision -ceq 'once')
    $finalRaw = Get-C4RawInput $outcome.Call $AppRoot $Name
    Require-OA242C4 ($outcome.Call.id -ceq $call.id -and $finalRaw.command -ceq $raw.command) "$Name terminal tool identity changed"
    if ($Decision -ceq 'reject') {
        $state = $outcome.Call.state
        # V2.4.3 session/runner/step.ts settles an explicit user decline as
        # an aborted tool call, not a permission.rejected policy error.
        $refusal = Get-Field $state 'error'
        $declined = (Get-Field $refusal 'type') -ceq 'aborted' -and
            (Get-Field $refusal 'message') -ceq 'The user declined this tool call'
        $markerAbsent = -not (Test-Path -LiteralPath $marker)
        Write-Output "OA242_C4_ASK_REFUSAL_EVIDENCE: status_error=$($state.status -ceq 'error') native_decline_matches=$declined sentinel_absent=$markerAbsent"
        Require-OA242C4 ($state.status -ceq 'error' -and $declined -and $markerAbsent) "$Name native refusal or no-effects evidence missing"
        Write-Output 'OA242_C4_SHELL_ASK: ACTUAL_TOOL_PENDING; API_REJECTED; TOOL_REFUSED; SENTINEL_ABSENT (not interactive consent)'
    } else {
        Require-OA242C4 (Test-Path -LiteralPath $marker -PathType Leaf) "$Name approved shell did not execute"
        Assert-C4Delivery @{ Session=$session; Outcome=$outcome } $Name $true $false
        Write-Output 'OA242_C4_SHELL_ASK_ONCE: ACTUAL_TOOL_PENDING; API_APPROVED_ONCE; BACKGROUND_RESULT_DELIVERED (not interactive consent)'
    }
    Require-OA242C4 ($prompt.Wait([TimeSpan]::FromSeconds($TimeoutSeconds))) "$Name prompt response remained pending"
    $response = $prompt.GetAwaiter().GetResult()
    try { Require-OA242C4 $response.IsSuccessStatusCode "$Name prompt not acknowledged" }
    finally { $response.Dispose() }
}

Invoke-C4AskCase 'OA242_C4_ASK' 'reject'
Invoke-C4AskCase 'OA242_C4_CONSENT_ONCE' 'once'

# Launch a finite independent foreground control, then the enrolled command.
# Confirm that the control really started before testing the guarded deadline.
$control = New-C4Session $UnrelatedRoot 'OA242 C4 independent control'
$null = Set-C4ShellPermission $control 'allow'
$otherQuery = 'location%5Bdirectory%5D=' + [Uri]::EscapeDataString($UnrelatedRoot)
$otherPlugins = (Get-Json $Client "$Base/api/plugin?$otherQuery").data
Require-OA242C4 (@($otherPlugins | Where-Object { $_.id -ceq 'olympus.shell-deadline' }).Count -eq 0) 'unrelated project inherited the C4 plugin registration'
$null = Post-Json $Client "$Base/api/session/$($control.id)/prompt" @{ text='OA242_C4_CONTROL' }
$clock = [Diagnostics.Stopwatch]::StartNew()
$controlId = $null
$controlIdentity = $null
$controlMarker = Join-Path $UnrelatedRoot 'OA242_C4_CONTROL.json'
do {
    $calls = Get-C4ShellCalls $control.id
    $running = @((Get-Json $Client "$Base/api/shell?$otherQuery").data |
        Where-Object { (Get-Field $_.metadata 'sessionID') -ceq $control.id })
    Require-OA242C4 ($calls.Count -le 1 -and $running.Count -le 1) 'ambiguous independent control'
    if ($calls.Count -eq 1 -and $running.Count -eq 1 -and
        (Test-Path -LiteralPath $controlMarker -PathType Leaf)) {
        $null = Get-C4RawInput $calls[0] $UnrelatedRoot 'OA242_C4_CONTROL'
        $controlId = $running[0].id
        $controlShell = Get-C4ShellRecord $control.id $UnrelatedRoot $calls[0] $controlId
        $controlIdentity = Read-C4ProcessMarker $controlMarker
        Require-OA242C4 ($controlShell.status -ceq 'running' -and (Test-C4ProcessRunning $controlIdentity)) 'independent control did not start'
        break
    }
    Start-Sleep -Milliseconds 100
} while ($clock.Elapsed.TotalSeconds -lt $TimeoutSeconds)
Require-OA242C4 ($null -ne $controlId -and $null -ne $controlIdentity) 'independent control startup unconfirmed'

$default = Invoke-C4Case $AppRoot 'OA242_C4_DEFAULT' 'allow' $true
$null = Get-C4RawInput $default.Outcome.Call $AppRoot 'OA242_C4_PRESERVED'
$defaultShell = $default.Outcome.Shell
Require-OA242C4 ($null -ne $defaultShell -and $defaultShell.status -ceq 'timeout') 'enrolled native deadline outcome missing'
$durationMs = [long]$defaultShell.time.completed - [long]$defaultShell.time.started
Require-OA242C4 ($durationMs -ge 3500 -and $durationMs -le 9000) "native 4000 ms timeout outside observed tolerance ($durationMs ms)"
$parentIdentity = Read-C4ProcessMarker (Join-Path $AppRoot 'OA242_C4_DEFAULT.json')
$descendantIdentity = Read-C4ProcessMarker (Join-Path $AppRoot 'OA242_C4_DEFAULT_DESCENDANT.json')
Require-OA242C4 ((Get-Field $descendantIdentity 'parentPid') -eq $parentIdentity.pid -and
    (Test-ProcessCreationMatch ([long](Get-Field $descendantIdentity 'parentStarted')) ([long]$parentIdentity.started))) 'guarded descendant ancestry mismatch'
$parentRunning = Test-C4ProcessRunning $parentIdentity
$descendantRunning = Test-C4ProcessRunning $descendantIdentity
$controlRunning = Test-C4ProcessRunning $controlIdentity
$controlAtDeadline = (Get-Json $Client "$Base/api/shell/$($controlId)?$otherQuery").data
$lag = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() - [long]$defaultShell.time.completed
$age = [long](([DateTime]::UtcNow.Ticks - [long]$descendantIdentity.started) / [TimeSpan]::TicksPerMillisecond)
Require-OA242C4 ($lag -ge 0 -and $lag -le 2000 -and $age -ge 0 -and $age -lt 14000) 'process observation too late to attribute to native deadline'
Require-OA242C4 (-not $parentRunning -and -not $descendantRunning) 'guarded shell or identified descendant survived the native deadline'
Require-OA242C4 ($controlRunning -and $controlAtDeadline.id -ceq $controlId -and
    (Get-Field $controlAtDeadline.metadata 'sessionID') -ceq $control.id -and
    $controlAtDeadline.status -ceq 'running') 'independent project control did not survive the guarded deadline'
Write-Output "OA242_C4_NATIVE_TIMEOUT: TIMEOUT duration_ms=$durationMs observation_lag_ms=$lag"
Write-Output 'OA242_C4_NATIVE_DESCENDANT: STOPPED_BEFORE_CLEANUP; INDEPENDENT_CONTROL_RUNNING'
Assert-C4Delivery $default 'OA242_C4_DEFAULT' $true $true

# Retain only the exact fixture identity, not the timeout notice. The
# observer obtains the terminal status and captured output independently.
$c6Receipt = @{
    SessionID=$default.Session.id; CallID=$default.Outcome.Call.id
    ShellID=$defaultShell.id; Location=$AppRoot; Command=$defaultShell.command
    Started=[long]$defaultShell.time.started
}
$c6MarkerPath = Join-Path $AppRoot 'OA242_C4_DEFAULT.json'
$c6ChildMarkerPath = Join-Path $AppRoot 'OA242_C4_DEFAULT_DESCENDANT.json'
$c6FinishPath = Join-Path $AppRoot 'OA242_C4_DEFAULT.finished'
$c6Marker = [IO.File]::ReadAllText($c6MarkerPath)
$c6ChildMarker = [IO.File]::ReadAllText($c6ChildMarkerPath)
$c6Original = Read-C6AOriginal $c6Receipt
Assert-C6A ($c6Original.Disposition -ceq 'TERMINAL_OBSERVED') 'same-service readback of original result failed'
Assert-C6APartialEffects $c6Original $c6Receipt $defaultShell
Assert-C6A (-not (Test-Path -LiteralPath $c6FinishPath)) 'post-deadline effect unexpectedly applied'
Assert-C6A ((Read-C6AOriginal $null).Disposition -ceq 'COMPLETION_UNCONFIRMED') 'missing receipt accepted'
$c6Stale = $c6Receipt.Clone()
$c6Stale.Started++
$c6StaleResult = Read-C6AOriginal $c6Stale
Assert-C6A ($c6StaleResult.Disposition -ceq 'COMPLETION_UNCONFIRMED' -and
    $c6StaleResult.Reason -ceq 'IDENTITY_MISMATCH') 'stale receipt accepted'
$c6NoticeID = Get-C6ANoticeID $c6Receipt
Assert-C6A ((Get-C4ShellCalls $c6Receipt.SessionID).Count -eq 1) 'original shell replayed'
Write-Output 'OA242_C6A_SAME_SERVICE: PASS (original ID and output recovered without consulting notice; partial effects; no replay; fixture-only missing/stale receipt refusal)'

$controlOutcome = Wait-C4Outcome $control.id $UnrelatedRoot $false
$controlShell = Get-C4ShellRecord $control.id $UnrelatedRoot $controlOutcome.Call $controlId
Require-OA242C4 ($controlShell.status -ceq 'exited' -and $controlShell.exit -eq 0 -and
    ([long]$controlShell.time.completed - [long]$controlShell.time.started) -ge 19000 -and
    -not (Test-C4ProcessRunning $controlIdentity)) 'independent project control failed to exit naturally'
Assert-C4Delivery @{ Session=$control; Outcome=$controlOutcome } 'OA242_C4_CONTROL' $false $false
Write-Output 'OA242_C4_INDEPENDENT_PROJECT: UNENROLLED_FOREGROUND; NATURAL_EXIT; OUTPUT_DELIVERED'

$normal = Invoke-C4Case $AppRoot 'OA242_C4_ALLOW' 'allow' $true
$null = Get-C4RawInput $normal.Outcome.Call $AppRoot 'OA242_C4_ALLOW'
Require-OA242C4 (Test-Path -LiteralPath (Join-Path $AppRoot 'OA242_C4_ALLOW.executed') -PathType Leaf) 'allowed action did not execute'
Assert-C4Delivery $normal 'OA242_C4_ALLOW' $true $false
Write-Output 'OA242_C4_NATIVE_ALLOW: EFFECT=ALLOW STATUS=EXITED EXIT=0 ACTION_EXECUTED'

$denied = Invoke-C4Case $AppRoot 'OA242_C4_DENY' 'deny' $false
$deniedInput = Get-C4RawInput $denied.Outcome.Call $AppRoot 'OA242_C4_DENY'
Require-OA242C4 ($deniedInput.command -ceq $DeniedCommand) 'native DENY tool call does not match the exact denied resource'
$deniedState = $denied.Outcome.Call.state
# A policy DENY remains a distinct structured permission.rejected error.
$deniedError = Get-Field $deniedState 'error'
Require-OA242C4 ($deniedState.status -ceq 'error' -and
    (Get-Field $deniedError 'type') -ceq 'permission.rejected' -and
    -not (Test-Path -LiteralPath (Join-Path $AppRoot 'OA242_C4_DENY.executed')) -and
    @(PermissionRecords (Get-Json $Client "$Base/api/session/$($denied.Session.id)/permission")).Count -eq 0) 'native DENY refusal/no-effects evidence missing'
Write-Output 'OA242_C4_NATIVE_DENY: EFFECT=DENY STATUS=ERROR ACTION_NOT_EXECUTED'

$inherited = Invoke-C4Case $InheritedRoot 'OA242_C4_INHERITED' 'allow' $false
$null = Get-C4RawInput $inherited.Outcome.Call $InheritedRoot 'OA242_C4_INHERITED'
Require-OA242C4 (Test-Path -LiteralPath (Join-Path $InheritedRoot 'OA242_C4_INHERITED.executed') -PathType Leaf) 'unenrolled inherited worktree did not execute'
Assert-C4Delivery $inherited 'OA242_C4_INHERITED' $false $false
Write-Output 'OA242_C4_INHERITED: REGISTERED_BUT_UNENROLLED POLICY_NOT_APPLIED'

$enrolled = Invoke-C4Case $EnrolledRoot 'OA242_C4_ENROLLED_CHILD' 'allow' $true
$null = Get-C4RawInput $enrolled.Outcome.Call $EnrolledRoot 'OA242_C4_ENROLLED_CHILD'
Require-OA242C4 (Test-Path -LiteralPath (Join-Path $EnrolledRoot 'OA242_C4_ENROLLED_CHILD.executed') -PathType Leaf) 'enrolled child worktree action did not execute'
Assert-C4Delivery $enrolled 'OA242_C4_ENROLLED_CHILD' $true $false
Write-Output 'OA242_C4_ENROLLED_CHILD: OWN_WORKTREE_CONSENT_APPLIED'


# Enrollment is a setup-time decision. Exercise the supported explicit
# location rebuild only after these disposable fixtures have finished.
function Invoke-C4IdleReload {
    foreach ($root in @($AppRoot, $InheritedRoot, $EnrolledRoot, $UnrelatedRoot)) {
        $query = 'location%5Bdirectory%5D=' + [Uri]::EscapeDataString($root)
        $activeShells = @((Get-Json $Client "$Base/api/shell?$query").data)
        Require-OA242C4 ($activeShells.Count -eq 0) 'refusing reload with running fixture shells'
    }
    $request = [Net.Http.HttpRequestMessage]::new(
        [Net.Http.HttpMethod]::Post, "$Base/api/location/reload")
    try {
        $reply = $Client.SendAsync($request).GetAwaiter().GetResult()
        try { Require-OA242C4 ([int]$reply.StatusCode -eq 204) 'native location reload did not complete' }
        finally { $reply.Dispose() }
    } finally { $request.Dispose() }
}

function Assert-C4ReloadCase([string]$Root, [string]$Name, [bool]$Background) {
    Assert-C4ProjectPlugin $Root
    $result = Invoke-C4Case $Root $Name 'allow' $Background
    $null = Get-C4RawInput $result.Outcome.Call $Root $Name
    Require-OA242C4 (Test-Path -LiteralPath (Join-Path $Root ($Name + '.executed')) -PathType Leaf) "$Name action did not execute"
    Assert-C4Delivery $result $Name $Background $false
}

# The parent and child markers are independent, and are written only by
# the enclosing ephemeral CI fixture. Do not derive a mutable target from
# a model call. Resolve the exact Git administrative directories.
$childGit = @(& git -C $EnrolledRoot rev-parse --show-toplevel --absolute-git-dir)
Require-OA242C4 ($LASTEXITCODE -eq 0 -and $childGit.Count -eq 2) 'cannot resolve enrolled fixture Git directory'
$parentGit = @(& git -C $AppRoot rev-parse --show-toplevel --absolute-git-dir)
Require-OA242C4 ($LASTEXITCODE -eq 0 -and $parentGit.Count -eq 2) 'cannot resolve parent fixture Git directory'
$childGitRoot = [IO.Path]::GetFullPath(([string]$childGit[0]).Trim())
$parentGitRoot = [IO.Path]::GetFullPath(([string]$parentGit[0]).Trim())
$childGitDir = [IO.Path]::GetFullPath(([string]$childGit[1]).Trim())
$parentGitDir = [IO.Path]::GetFullPath(([string]$parentGit[1]).Trim())
$worktreesPrefix = (Join-Path $parentGitDir 'worktrees').TrimEnd('\','/') + [IO.Path]::DirectorySeparatorChar
Require-OA242C4 ($childGitRoot.Equals([IO.Path]::GetFullPath($EnrolledRoot), [StringComparison]::OrdinalIgnoreCase) -and
    $parentGitRoot.Equals([IO.Path]::GetFullPath($AppRoot), [StringComparison]::OrdinalIgnoreCase) -and
    $parentGitDir.Equals([IO.Path]::GetFullPath((Join-Path $AppRoot '.git')), [StringComparison]::OrdinalIgnoreCase) -and
    $childGitDir.StartsWith($worktreesPrefix, [StringComparison]::OrdinalIgnoreCase)) 'reload marker target is not the isolated linked-worktree Git directory'
$childMarker = Join-Path $childGitDir 'olympus-shell-deadline.json'
$parentMarker = Join-Path $parentGitDir 'olympus-shell-deadline.json'
foreach ($markerPath in @($childMarker, $parentMarker)) {
    $markerItem = Get-Item -LiteralPath $markerPath -ErrorAction Stop
    Require-OA242C4 (-not $markerItem.PSIsContainer -and -not ($markerItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -and
        $markerItem.Length -le 4096) 'invalid isolated reload marker'
}
$childMarkerBytes = [IO.File]::ReadAllBytes($childMarker)
$parentMarkerBytes = [IO.File]::ReadAllBytes($parentMarker)
$childConsent = [Text.Encoding]::UTF8.GetString($childMarkerBytes) | ConvertFrom-Json
Require-OA242C4 ($childConsent.version -eq 1 -and $childConsent.enabled -eq $true -and
    [IO.Path]::GetFullPath($childConsent.projectRoot).Equals($childGitRoot, [StringComparison]::OrdinalIgnoreCase)) 'unexpected child consent before reload'

try {
    [IO.File]::Delete($childMarker)
    Require-OA242C4 (-not (Test-Path -LiteralPath $childMarker)) 'child consent removal failed'
    Invoke-C4IdleReload
    Assert-C4ReloadCase $EnrolledRoot 'OA242_C4_REVOKED_CHILD' $false
    Assert-C4ReloadCase $AppRoot 'OA242_C4_RETAINED_PARENT' $true
    Require-OA242C4 ([Convert]::ToBase64String([IO.File]::ReadAllBytes($parentMarker)) -ceq
        [Convert]::ToBase64String($parentMarkerBytes)) 'parent consent changed with child revocation'
    Write-Output 'OA242_C4_RELOAD_REVOKED: CHILD_FOREGROUND; PARENT_BACKGROUND'
} finally {
    [IO.File]::WriteAllBytes($childMarker, $childMarkerBytes)
}
Invoke-C4IdleReload
Assert-C4ReloadCase $EnrolledRoot 'OA242_C4_RESTORED_CHILD' $true
Assert-C4ReloadCase $InheritedRoot 'OA242_C4_UNENROLLED_AFTER_RELOAD' $false
$otherPlugins = (Get-Json $Client "$Base/api/plugin?$otherQuery").data
Require-OA242C4 (@($otherPlugins | Where-Object { $_.id -ceq 'olympus.shell-deadline' }).Count -eq 0) 'unrelated project acquired C4 registration after reload'
Write-Output 'OA242_C4_RELOAD_RESTORED: CHILD_BACKGROUND; UNENROLLED_FOREGROUND; UNRELATED_PLUGIN_ABSENT'

Write-Output 'OA242_NATIVE_DEADLINE_C4: PASS (project-local registration; worktree-local consent; idle location reload; native allow/deny/programmatic ASK/timeout; identified descendant; independent project; reconciled delivery; Code Mode not tested)'

# The existing C4 idle reloads already completed; do not add another service
# or rerun the original command. Verify that reads never replace ownership,
# and distinguish retained results from a genuinely missing native record.
$c6Reload = Read-C6AOriginal $c6Receipt
Assert-C6A ((Get-C4ShellCalls $c6Receipt.SessionID).Count -eq 1 -and
    (Get-C6ANoticeID $c6Receipt) -ceq $c6NoticeID) 'original call or notice changed across idle reload'
Assert-C6A ([IO.File]::ReadAllText($c6MarkerPath) -ceq $c6Marker -and
    [IO.File]::ReadAllText($c6ChildMarkerPath) -ceq $c6ChildMarker -and
    -not (Test-Path -LiteralPath $c6FinishPath) -and
    -not (Test-C4ProcessRunning $parentIdentity) -and
    -not (Test-C4ProcessRunning $descendantIdentity)) 'partial effects or stopped process identities changed'
if ($c6Reload.Disposition -ceq 'TERMINAL_OBSERVED') {
    Assert-C6APartialEffects $c6Reload $c6Receipt $defaultShell
    Assert-C6A ($c6Reload.Output -ceq $c6Original.Output) 'captured output changed across idle reload'
    Write-Output 'OA242_C6A_IDLE_RELOAD: PASS (same terminal result, retained output, original notice and partial effects; no replay)'
    Write-Output 'OA242_NATIVE_RECONCILIATION_C6A: PASS (fixture readback only; actual notification loss, active restart, and production recovery NOT_QUALIFIED)'
} else {
    Assert-C6A ($c6Reload.Reason -cin @('SHELL_NOT_RETAINED','OUTPUT_NOT_RETAINED','OUTPUT_INCOMPLETE')) 'unexpected recovery identity or lifecycle failure after idle reload'
    Write-Output "OA242_C6A_IDLE_RELOAD: COMPLETION_UNCONFIRMED ($($c6Reload.Reason)); original call and notice retained; no retry or ownership release"
    Write-Output 'OA242_NATIVE_RECONCILIATION_C6A: PARTIAL (same-service readback qualified; idle-reload exact result not retained or incomplete; production recovery NOT_QUALIFIED)'
}
