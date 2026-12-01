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
function Require-OA242([bool]$Condition, [string]$Label) {
    if (-not $Condition) { throw "OA242_C2_FAIL: $Label" }
}
function Get-Field($Object, [string]$Name) {
    if ($null -ne $Object) {
        $property = $Object.PSObject.Properties[$Name]
        if ($null -ne $property) { return $property.Value }
    }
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
    if ($results.Count -lt 2) { Start-Sleep -Milliseconds 150 }
} while ($results.Count -lt 2 -and $clock.Elapsed.TotalSeconds -lt $TimeoutSeconds)
Require-OA242 ($results.Count -eq 2 -and $ids.CONTROL -cne $ids.GUARDED) 'both shell terminal results required'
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
    $process = Get-Process -Id $identity.pid -ErrorAction SilentlyContinue
    $sameProcess = $null -ne $process -and
        $process.StartTime.ToUniversalTime().Ticks -eq [long]$identity.started
    Require-OA242 (-not $sameProcess) "identified process survived: $name"
}
Write-Output 'OA242_NATIVE_MARKER_PROCESSES: NOT_RUNNING'

# Require the native shell notification with timeout metadata and a completed
# child report, not merely the first partial report that says work is running.
$clock.Restart()
$delivered = $false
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
    if ($delivered) {
        $lastNotice = ($parentNotice | Sort-Object { $_.time.created } | Select-Object -Last 1).time.created
        $parentResumed = @($parentMessages | Where-Object {
            $_.type -eq 'assistant' -and $_.time.created -gt $lastNotice
        }).Count -ge 1
    }
    if (-not ($delivered -and $parentResumed)) { Start-Sleep -Milliseconds 200 }
} while (-not ($delivered -and $parentResumed) -and $clock.Elapsed.TotalSeconds -lt $TimeoutSeconds)
Require-OA242 ($delivered -and $parentResumed) 'native child notification or parent resumption missing'
Write-Output 'OA242_NATIVE_DEADLINE_C2: PASS (local deterministic provider; identified processes; not full tree or production qualification)'
