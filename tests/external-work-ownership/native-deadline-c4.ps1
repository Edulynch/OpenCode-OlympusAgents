[CmdletBinding()]
param(
    [Parameter(Mandatory)][Net.Http.HttpClient]$Client,
    [Parameter(Mandatory)][string]$Base,
    [Parameter(Mandatory)][string]$AppRoot,
    [Parameter(Mandatory)][string]$InheritedRoot,
    [Parameter(Mandatory)][string]$EnrolledRoot,
    [Parameter(Mandatory)][string]$PluginRoot,
    [Parameter(Mandatory)][int]$ModelPort,
    [Parameter(Mandatory)][int]$TimeoutSeconds
)
# Called only inside the disposable native permission harness; C1-C3 remain separate.
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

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
    $content = JsonContent @{ permissions=@(@{
        action='shell'; resource='*'; effect=$Effect
    }) }
    $request = [Net.Http.HttpRequestMessage]::new(
        [Net.Http.HttpMethod]::Patch, "$Base/api/session/$($Session.id)")
    $request.Content = $content
    $response = $Client.SendAsync($request).GetAwaiter().GetResult()
    if (-not $response.IsSuccessStatusCode) {
        throw "OA242_C4_FAIL: cannot set isolated shell $Effect"
    }
    $response.Dispose()

    $outcome = PermissionOutcome (Post-Json $Client "$Base/api/session/$($Session.id)/permission" @{
        agent='kovan'; action='shell'; resources=@('*'); save=@('*')
    }) "Native shell $Effect"
    Require-OA242C4 ($outcome.effect -ceq $Effect) `
        "native shell permission resolved to '$($outcome.effect)', expected '$Effect'"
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

function Wait-C4Outcome(
    [string]$SessionId,
    [string]$Root,
    [bool]$ExpectBackgroundShell
) {
    $clock = [Diagnostics.Stopwatch]::StartNew()
    do {
        $calls = Get-C4ShellCalls $SessionId
        Require-OA242C4 ($calls.Count -le 1) "duplicate native shell call in $SessionId"
        if ($calls.Count -eq 1) {
            $call = $calls[0]
            $state = Get-Field $call 'state'
            $status = [string](Get-Field $state 'status')
            if ($ExpectBackgroundShell) {
                $query = 'location%5Bdirectory%5D=' + [Uri]::EscapeDataString($Root)
                $running = @((Get-Json $Client "$Base/api/shell?$query").data |
                    Where-Object { (Get-Field $_.metadata 'sessionID') -ceq $SessionId })
                Require-OA242C4 ($running.Count -le 1) "duplicate background shell in $SessionId"
                if ($running.Count -eq 1) {
                    $shell = (Get-Json $Client "$Base/api/shell/$($running[0].id)?$query").data
                    if ($shell.status -ne 'running') { return @{ Call=$call; Shell=$shell } }
                }
                if ($status -ceq 'error') { return @{ Call=$call; Shell=$null } }
            } elseif ($status -in @('completed', 'error')) {
                return @{ Call=$call; Shell=$null }
            }
        }
        Start-Sleep -Milliseconds 150
    } while ($clock.Elapsed.TotalSeconds -lt $TimeoutSeconds)
    throw "OA242_C4_FAIL: native shell terminal result missing for $SessionId"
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

# Exercise an ASK raised by the real direct shell tool, then reject it through the
# isolated API. This is scripted evidence, not interactive user consent.
$askSession = New-C4Session $AppRoot 'OA242 C4 shell ASK'
$askPattern = 'pwsh -NoProfile -NonInteractive -EncodedCommand *'
$askMarker = Join-Path $AppRoot 'OA242_C4_ASK.executed'
Require-OA242C4 (-not (Test-Path -LiteralPath $askMarker)) 'ASK sentinel existed before the shell request'
$askContent = JsonContent @{ permissions=@(@{
    action='shell'; resource=$askPattern; effect='ask'
}) }
$askUpdate = [Net.Http.HttpRequestMessage]::new(
    [Net.Http.HttpMethod]::Patch, "$Base/api/session/$($askSession.id)")
$askUpdate.Content = $askContent
$askResponse = $Client.SendAsync($askUpdate).GetAwaiter().GetResult()
if (-not $askResponse.IsSuccessStatusCode) { throw 'OA242_C4_FAIL: cannot set isolated shell ASK' }
$askResponse.Dispose()
$askPromptTask = $Client.PostAsync(
    "$Base/api/session/$($askSession.id)/prompt",
    (JsonContent @{ text='OA242_C4_ASK' }))
$askClock = [Diagnostics.Stopwatch]::StartNew()
$askPending = $null
$askCall = $null
$askCommand = ''
do {
    $calls = Get-C4ShellCalls $askSession.id
    Require-OA242C4 ($calls.Count -le 1) 'duplicate shell call during ASK qualification'
    $pending = @(PermissionRecords (Get-Json $Client "$Base/api/session/$($askSession.id)/permission"))
    if ($pending.Count -gt 0) {
        Require-OA242C4 ($pending.Count -eq 1) 'unrelated or duplicate native ASK appeared'
        $candidate = $pending[0]
        $resources = @($candidate.resources | ForEach-Object { [string]$_ })
        Require-OA242C4 ($candidate.action -ceq 'shell') 'pending request is not a shell ASK'
        Require-OA242C4 ($resources.Count -eq 1) 'shell ASK has ambiguous permission resources'
        Require-OA242C4 ($resources[0] -like $askPattern) `
            'pending request does not match the specific C4 shell ASK pattern'
        if ($calls.Count -eq 1) {
            $call = $calls[0]
            $input = Get-Field (Get-Field $call 'state') 'input'
            $askCommand = [string](Get-Field $input 'command')
            $descriptionValue = Get-Field $input 'description'
            $backgroundValue = Get-Field $input 'background'
            $timeoutValue = Get-Field $input 'timeout'
            $descriptionMatches = $descriptionValue -ceq 'OA242_C4_ASK'
            $backgroundMatches = $backgroundValue -eq $true
            $timeoutMatches = $timeoutValue -eq 1500
            $commandPatternMatches = $askCommand -like $askPattern
            $resourceMatchesCommand = $resources[0] -ceq $askCommand
            if (-not ($descriptionMatches -and $backgroundMatches -and $timeoutMatches -and
                $commandPatternMatches -and $resourceMatchesCommand)) {
                $descriptionPresent = $false
                $backgroundPresent = $false
                $timeoutPresent = $false
                $commandPresent = $false
                if ($null -ne $input) {
                    $descriptionPresent = $null -ne $input.PSObject.Properties['description']
                    $backgroundPresent = $null -ne $input.PSObject.Properties['background']
                    $timeoutPresent = $null -ne $input.PSObject.Properties['timeout']
                    $commandPresent = $null -ne $input.PSObject.Properties['command']
                }
                $permissionAction = Get-Field $candidate 'action'
                $permissionResources = Get-Field $candidate 'resources'
                $permissionActionType = if ($null -eq $permissionAction) { 'null' } else { $permissionAction.GetType().Name }
                $permissionResourcesType = if ($null -eq $permissionResources) { 'null' } else { $permissionResources.GetType().Name }
                $messageInputType = if ($null -eq $input) { 'null' } else { $input.GetType().Name }
                $descriptionType = if ($null -eq $descriptionValue) { 'null' } else { $descriptionValue.GetType().Name }
                $backgroundType = if ($null -eq $backgroundValue) { 'null' } else { $backgroundValue.GetType().Name }
                $timeoutType = if ($null -eq $timeoutValue) { 'null' } else { $timeoutValue.GetType().Name }
                $commandValue = Get-Field $input 'command'
                $commandType = if ($null -eq $commandValue) { 'null' } else { $commandValue.GetType().Name }
                Write-Output "OA242_C4_ASK_DIAGNOSTIC stage=pending_permission_vs_recorded_message description_matches=$descriptionMatches background_is_true=$backgroundMatches timeout_matches_1500=$timeoutMatches command_matches_fixed_pattern=$commandPatternMatches permission_resource_matches_recorded_command=$resourceMatchesCommand pending_action_present=$($null -ne $candidate.PSObject.Properties['action']) pending_action_type=$permissionActionType pending_resources_present=$($null -ne $candidate.PSObject.Properties['resources']) pending_resources_type=$permissionResourcesType pending_resource_count_is_one=$($resources.Count -eq 1) message_input_present=$($null -ne $input) message_input_type=$messageInputType description_present=$descriptionPresent description_type=$descriptionType background_present=$backgroundPresent background_type=$backgroundType timeout_present=$timeoutPresent timeout_type=$timeoutType command_present=$commandPresent command_type=$commandType"
            }
            Require-OA242C4 ((Get-Field $input 'description') -ceq 'OA242_C4_ASK' -and
                (Get-Field $input 'background') -eq $true -and
                (Get-Field $input 'timeout') -eq 1500 -and
                $askCommand -like $askPattern -and
                $resources[0] -ceq $askCommand) `
                'pending ASK does not match the enabled C4 shell case and exact command'
            $askPending = $candidate
            $askCall = $call
            break
        }
    }
    if ($askPromptTask.IsFaulted -or $askPromptTask.IsCanceled) {
        throw 'OA242_C4_FAIL: shell ASK prompt request failed before a matching pending request'
    }
    if ($calls.Count -eq 1) {
        $callState = Get-Field $calls[0] 'state'
        if ((Get-Field $callState 'status') -in @('completed', 'error') -and $pending.Count -eq 0) {
            throw 'OA242_C4_FAIL: shell case reached a terminal result without a native ASK'
        }
    }
    Require-OA242C4 (-not (Test-Path -LiteralPath $askMarker)) `
        'ASK sentinel executed before permission rejection'
    Start-Sleep -Milliseconds 100
} while ($askClock.Elapsed.TotalSeconds -lt $TimeoutSeconds)
Require-OA242C4 ($null -ne $askPending -and $null -ne $askCall) `
    'no actual C4 shell call was bound to a pending native ASK'
$askId = [string]$askPending.id
Require-OA242C4 (-not [string]::IsNullOrWhiteSpace($askId)) 'native shell ASK has no request ID'
$null = Post-Json $Client "$Base/api/session/$($askSession.id)/permission/$askId/reply" @{ decision='reject' }
$remaining = @(PermissionRecords (Get-Json $Client "$Base/api/session/$($askSession.id)/permission"))
Require-OA242C4 ($remaining.Count -eq 0) 'programmatically rejected shell ASK remains pending'
$askOutcome = Wait-C4Outcome $askSession.id $AppRoot $false
$askResult = $askOutcome.Call
$askState = Get-Field $askResult 'state'
$askError = $askState | ConvertTo-Json -Depth 20 -Compress
$askResultInput = Get-Field $askState 'input'
Require-OA242C4 ($askResult.name -ceq 'shell' -and
    (Get-Field $askState 'status') -ceq 'error' -and
    ($askError -match '(?i)permission[._ ]?(rejected|denied)|(?:rejected|denied)[._ ]?permission')) `
    'rejected native shell ASK did not deliver a permission-refusal result'
Require-OA242C4 ((Get-Field $askResultInput 'command') -ceq $askCommand -and
    (Get-Field $askResultInput 'description') -ceq 'OA242_C4_ASK') `
    'terminal refusal belongs to a different shell case'
Require-OA242C4 (-not (Test-Path -LiteralPath $askMarker)) `
    'shell command executed despite the native ASK rejection'
try {
    if (-not $askPromptTask.Wait([TimeSpan]::FromSeconds($TimeoutSeconds))) {
        throw 'OA242_C4_FAIL: asynchronous ASK prompt did not reach a terminal response'
    }
    $askPromptResponse = $askPromptTask.GetAwaiter().GetResult()
} catch {
    throw "OA242_C4_FAIL: asynchronous ASK prompt response failed: $($_.Exception.GetType().Name)"
}
Require-OA242C4 $askPromptResponse.IsSuccessStatusCode 'ASK prompt response was not acknowledged'
$askPromptResponse.Dispose()
Write-Output 'OA242_C4_SHELL_ASK: ACTUAL_TOOL_PENDING; API_REJECTED; TOOL_REFUSED; SENTINEL_ABSENT (not interactive consent)'

$default = Invoke-C4Case $AppRoot 'OA242_C4_DEFAULT' 'allow' $true
$normal = Invoke-C4Case $AppRoot 'OA242_C4_ALLOW' 'allow' $true
$denied = Invoke-C4Case $AppRoot 'OA242_C4_DENY' 'deny' $false
$inherited = Invoke-C4Case $InheritedRoot 'OA242_C4_INHERITED' 'allow' $false
$enrolledChild = Invoke-C4Case $EnrolledRoot 'OA242_C4_ENROLLED_CHILD' 'allow' $true

$defaultCall = $default.Outcome.Call
$defaultInput = Get-Field (Get-Field $defaultCall 'state') 'input'
$defaultShell = $default.Outcome.Shell
Require-OA242C4 ($null -ne $defaultInput -and
    (Get-Field $defaultInput 'background') -eq $true -and
    (Get-Field $defaultInput 'timeout') -eq 1500 -and
    (Get-Field $defaultInput 'workdir') -ceq $AppRoot -and
    (Get-Field $defaultInput 'description') -ceq 'OA242_C4_PRESERVED') `
    'native default input did not show the finite project budget and preserved fields'
Require-OA242C4 ($defaultShell.status -ceq 'timeout') 'native timeout outcome was not delivered'
$durationMs = [long]$defaultShell.time.completed - [long]$defaultShell.time.started
Require-OA242C4 ($durationMs -ge 1000 -and $durationMs -le 7000) `
    "native timeout duration outside expected bounds ($durationMs ms)"
Write-Output "OA242_C4_NATIVE_TIMEOUT: TIMEOUT duration_ms=$durationMs"

$normalInput = Get-Field (Get-Field $normal.Outcome.Call 'state') 'input'
Require-OA242C4 ((Get-Field $normalInput 'background') -eq $true -and
    (Get-Field $normalInput 'timeout') -eq 1500) 'allowed native shell missed the deadline hook'
Require-OA242C4 ($normal.Outcome.Shell.status -ceq 'exited' -and $normal.Outcome.Shell.exit -eq 0) `
    'allowed native shell did not deliver a normal successful result'
$normalMarker = Join-Path $AppRoot 'OA242_C4_ALLOW.executed'
Require-OA242C4 (Test-Path -LiteralPath $normalMarker -PathType Leaf) `
    'explicitly allowed shell action did not execute'
Write-Output 'OA242_C4_NATIVE_ALLOW: EFFECT=ALLOW STATUS=EXITED EXIT=0 ACTION_EXECUTED'

$deniedCall = $denied.Outcome.Call
$deniedState = Get-Field $deniedCall 'state'
$deniedMarker = Join-Path $AppRoot 'OA242_C4_DENY.executed'
Require-OA242C4 ((Get-Field $deniedState 'status') -ceq 'error' -and
    -not (Test-Path -LiteralPath $deniedMarker)) `
    'specific native shell DENY did not block the harmless marker action'
Write-Output 'OA242_C4_NATIVE_DENY: EFFECT=DENY STATUS=ERROR ACTION_NOT_EXECUTED'

$inheritedInput = Get-Field (Get-Field $inherited.Outcome.Call 'state') 'input'
Require-OA242C4 ((Get-Field $inheritedInput 'background') -eq $false -and
    (Get-Field $inheritedInput 'timeout') -ne 1500) `
    'inherited project registration applied the deadline without worktree consent'
Require-OA242C4 ((Get-Field (Get-Field $inherited.Outcome.Call 'state') 'status') -ceq 'completed' -and
    (Test-Path -LiteralPath (Join-Path $InheritedRoot 'OA242_C4_INHERITED.executed') -PathType Leaf)) `
    'unenrolled child worktree did not complete normally'
Write-Output 'OA242_C4_INHERITED: REGISTERED_BUT_UNENROLLED POLICY_NOT_APPLIED'

$childInput = Get-Field (Get-Field $enrolledChild.Outcome.Call 'state') 'input'
Require-OA242C4 ((Get-Field $childInput 'background') -eq $true -and
    (Get-Field $childInput 'timeout') -eq 1500) `
    'child worktree own consent did not enable inherited project registration'
Require-OA242C4 ($enrolledChild.Outcome.Shell.status -ceq 'exited' -and
    $enrolledChild.Outcome.Shell.exit -eq 0 -and
    (Test-Path -LiteralPath (Join-Path $EnrolledRoot 'OA242_C4_ENROLLED_CHILD.executed') -PathType Leaf)) `
    'enrolled child worktree did not deliver a normal native shell result'
Write-Output 'OA242_C4_ENROLLED_CHILD: OWN_WORKTREE_CONSENT_APPLIED'

$marker = Join-Path $AppRoot 'OA242_C4_DEFAULT.json'
Require-OA242C4 (Test-Path -LiteralPath $marker -PathType Leaf) 'identified command marker missing'
$identity = Get-Content -LiteralPath $marker -Raw | ConvertFrom-Json
Require-OA242C4 ($null -ne $identity) 'command identity JSON is empty'
$pidValue = 0
$startedTicks = 0L
Require-OA242C4 ([int]::TryParse([string]$identity.pid, [ref]$pidValue) -and
    [long]::TryParse([string]$identity.started, [ref]$startedTicks) -and
    $pidValue -gt 0 -and $startedTicks -gt 0) `
    'initial own command PID/start identity was not positive and readable'

$process = $null
$observation = ''
try {
    try {
        $process = [Diagnostics.Process]::GetProcessById($pidValue)
    } catch [ArgumentException] {
        $observation = 'SUCCESSFUL_NEGATIVE_LOOKUP'
    }
    if ($null -ne $process) {
        try {
            $observedStart = $process.StartTime.ToUniversalTime().Ticks
            $hasExited = $process.HasExited
        } catch {
            throw "OA242_C4_FAIL: process handle identity/exit observation inconclusive: $($_.Exception.GetType().Name)"
        }
        if ($observedStart -ne $startedTicks) {
            $observation = 'PID_REUSED_DIFFERENT_START_IDENTITY'
        } elseif ($hasExited) {
            $observation = 'PROCESS_HANDLE_EXIT_CONFIRMED'
        } else {
            throw 'OA242_C4_FAIL: identified command process remains alive after native timeout'
        }
    }
} catch {
    throw
} finally {
    if ($null -ne $process) { $process.Dispose() }
}
Require-OA242C4 (-not [string]::IsNullOrWhiteSpace($observation)) `
    'process absence was not distinguished from a lookup/identity error'
Write-Output "OA242_C4_PROCESS: $observation (own command only; descendants not asserted)"
Write-Output 'OA242_NATIVE_DEADLINE_C4: PASS (project-local registration; worktree-local consent; native allow/deny/ASK/timeout; Code Mode not tested)'
