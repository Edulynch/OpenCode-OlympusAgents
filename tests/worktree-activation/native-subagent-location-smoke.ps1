[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if (Get-Variable -Name PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
    $PSNativeCommandUseErrorActionPreference = $false
}
. (Join-Path $PSScriptRoot '../owned-process-tree-cleanup.ps1')

$run = Join-Path ([IO.Path]::GetFullPath([IO.Path]::GetTempPath())) ('opencode\oa245-subagent-location-' + [guid]::NewGuid().ToString('N'))
$main = Join-Path $run 'main'
$worktree = Join-Path $run 'worktree-b'
$pwsh = Join-Path $PSHOME 'pwsh.exe'
$openCodeCommand = Get-Command opencode -ErrorAction SilentlyContinue | Select-Object -First 1
$environmentNames = @(
    'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME', 'XDG_STATE_HOME',
    'OPENCODE_CONFIG', 'OPENCODE_CONFIG_DIR', 'OPENCODE_CONFIG_CONTENT',
    'OPENCODE_MODEL', 'OPENCODE_SMALL_MODEL',
    'OPENCODE_SERVER_USERNAME', 'OPENCODE_SERVER_PASSWORD'
)
$originalEnvironment = @{}
foreach ($name in $environmentNames) {
    $originalEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}
$utf8 = [Text.UTF8Encoding]::new($false)
$cleanupProblems = [System.Collections.Generic.List[string]]::new()
$failure = $null
$modelJob = $null
$serverProcess = $null
$client = $null
$port = 0
$modelPort = 0
$baseUrl = $null
$runCreated = $false
$modelJobLaunchAttempted = $false
$serverLaunchAttempted = $false
$modelJobCleanupConfirmed = $true
$serverTreeCleanupConfirmed = $true
$modelListenerClosed = $true
$serverListenerClosed = $true
$serverProcessCount = 0
$modelJobTerminalState = 'NOT_STARTED'
$fixtureRemoved = $false

function Check([string]$Id, [bool]$Condition, [string]$Evidence = '') {
    if (-not $Condition) {
        if ($Evidence) { throw "$Id FAIL`n$Evidence" }
        throw "$Id FAIL"
    }
    Write-Output "$Id PASS"
}

function Run-Git([string]$Directory, [string[]]$Arguments) {
    $output = @(& git -C $Directory @Arguments 2>&1)
    $code = $LASTEXITCODE
    if ($code -ne 0) {
        throw "GIT_FIXTURE_FAILED: git $($Arguments -join ' ')`n$($output | Out-String)"
    }
    return $output
}

function Run-OpenCode([string[]]$Arguments) {
    $output = @(& $openCodeCommand.Source @Arguments 2>&1)
    $code = $LASTEXITCODE
    return [pscustomobject]@{ Code = $code; Text = ($output | Out-String).Trim() }
}

function Has-Property([object]$Value, [string]$Name) {
    return $null -ne $Value -and $Name -in @($Value.PSObject.Properties.Name)
}

function Get-Field([object]$Value, [string]$Name) {
    if (Has-Property $Value $Name) { return $Value.$Name }
    return $null
}

function Get-ApiData([object]$Value) {
    if (Has-Property $Value 'data') { return $Value.data }
    return $Value
}

function Invoke-Api([string]$Method, [string]$Path, [object]$Body = $null) {
    $request = [Net.Http.HttpRequestMessage]::new([Net.Http.HttpMethod]::new($Method), ($script:baseUrl + $Path))
    if ($null -ne $Body) {
        $json = ConvertTo-Json -InputObject $Body -Depth 100 -Compress
        $request.Content = [Net.Http.StringContent]::new($json, [Text.Encoding]::UTF8, 'application/json')
    }
    try {
        $response = $script:client.SendAsync($request).GetAwaiter().GetResult()
        try {
            $text = $response.Content.ReadAsStringAsync().GetAwaiter().GetResult()
            if (-not $response.IsSuccessStatusCode) {
                if ($text.Length -gt 400) { $text = $text.Substring(0, 400) }
                throw "API $Method $Path returned HTTP $([int]$response.StatusCode): $text"
            }
            if ([string]::IsNullOrWhiteSpace($text)) { return $null }
            return (ConvertFrom-Json -InputObject $text -Depth 100)
        } finally { $response.Dispose() }
    } finally { $request.Dispose() }
}

function Get-Session([string]$SessionId) {
    return Get-ApiData (Invoke-Api 'GET' ("/api/session/$SessionId"))
}

function Get-Messages([string]$SessionId) {
    $data = Get-ApiData (Invoke-Api 'GET' ("/api/session/$SessionId/message"))
    return @($data)
}

function Get-SubagentTool([string]$ParentId) {
    $matches = [System.Collections.Generic.List[object]]::new()
    foreach ($message in (Get-Messages $ParentId)) {
        $info = if (Has-Property $message 'info') { $message.info } else { $message }
        foreach ($part in @(Get-Field $info 'content')) {
            if ((Get-Field $part 'type') -cne 'tool' -or (Get-Field $part 'name') -cne 'subagent') { continue }
            $state = Get-Field $part 'state'
            $status = [string](Get-Field $state 'status')
            if ($status -eq 'error') { throw "NATIVE_SUBAGENT_TOOL_ERROR: $($state | ConvertTo-Json -Depth 10 -Compress)" }
            if ($status -ne 'completed') { continue }
            $metadata = Get-Field $state 'metadata'
            $childId = [string](Get-Field $metadata 'sessionID')
            if (-not $childId) { $childId = [string](Get-Field (Get-Field $part 'metadata') 'sessionID') }
            if (-not $childId) { throw 'NATIVE_SUBAGENT_CHILD_ID_MISSING' }
            $matches.Add([pscustomobject]@{ childID = $childId; part = $part })
        }
    }
    return @($matches)
}

function Wait-ForSubagentTool([string]$ParentId, [int]$TimeoutSeconds) {
    $deadline = [DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
    while ([DateTime]::UtcNow -lt $deadline) {
        $tools = @(Get-SubagentTool $ParentId)
        if ($tools.Count -gt 1) { throw "NATIVE_SUBAGENT_TOOL_DUPLICATED: parent=$ParentId count=$($tools.Count)" }
        if ($tools.Count -eq 1) { return $tools[0] }
        Start-Sleep -Milliseconds 150
    }
    throw "NATIVE_SUBAGENT_TOOL_TIMEOUT: parent=$ParentId"
}

function Get-SessionTimestamp([object]$Value) {
    if ($Value -is [DateTimeOffset]) { return $Value.ToUniversalTime() }
    if ($Value -is [DateTime]) { return [DateTimeOffset]::new($Value.ToUniversalTime()) }
    if ([string]$Value -match '^\d{10,}$') {
        return [DateTimeOffset]::FromUnixTimeMilliseconds([long]$Value)
    }
    return [DateTimeOffset]::Parse(
        [string]$Value,
        [Globalization.CultureInfo]::InvariantCulture,
        [Globalization.DateTimeStyles]::AssumeUniversal
    ).ToUniversalTime()
}

function Wait-ForSettledSession([string]$SessionId, [int]$TimeoutSeconds, [string]$MinimumIdle = '') {
    $deadline = [DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
    $minimumIdleTime = if ($MinimumIdle) { Get-SessionTimestamp $MinimumIdle } else { [DateTimeOffset]::MinValue }
    while ([DateTime]::UtcNow -lt $deadline) {
        $session = Get-Session $SessionId
        $outcome = [string](Get-Field $session 'outcome')
        if ($outcome -eq 'failed' -or $outcome -eq 'interrupted') {
            throw "NATIVE_SESSION_EXECUTION_$($outcome.ToUpperInvariant()): session=$SessionId"
        }
        $time = Get-Field $session 'time'
        $busy = Get-Field $time 'busy'
        $idle = Get-Field $time 'idle'
        if ($outcome -eq 'succeeded' -and $null -ne $busy -and $null -ne $idle) {
            $busyTime = Get-SessionTimestamp $busy
            $idleTime = Get-SessionTimestamp $idle
            if ($idleTime -ge $busyTime -and $idleTime -ge $minimumIdleTime) {
                return [pscustomobject]@{
                    session = $session
                    outcome = $outcome
                    busy = $busyTime
                    idle = $idleTime
                }
            }
        }
        Start-Sleep -Milliseconds 150
    }
    throw "NATIVE_SESSION_SETTLEMENT_TIMEOUT: session=$SessionId minimumIdle=$MinimumIdle"
}

function Get-SubagentTagMatches([object]$Message, [string]$ChildId) {
    $tagPattern = '<background-result\b(?=[^>]*\bkind=\\?["'']subagent\\?["''])(?=[^>]*\bsessionID=\\?["'']' +
        [regex]::Escape($ChildId) + '\\?["''])[^>]*>'
    $serialized = ConvertTo-Json -InputObject $Message -Depth 30 -Compress
    return [regex]::Matches($serialized, $tagPattern)
}

function Get-SubagentReports([string]$ParentId, [string]$ChildId) {
    $reports = [System.Collections.Generic.List[object]]::new()
    foreach ($message in (Get-Messages $ParentId)) {
        $info = if (Has-Property $message 'info') { $message.info } else { $message }
        $metadata = Get-Field $info 'metadata'
        $attributed = (Get-Field $metadata 'source') -ceq 'subagent' -and
            [string](Get-Field $metadata 'childID') -ceq $ChildId
        $tagMatches = @(Get-SubagentTagMatches $message $ChildId)
        if ($tagMatches.Count -gt 0) {
            for ($index = 0; $index -lt $tagMatches.Count; $index++) {
                $reports.Add([pscustomobject]@{
                    id = [string](Get-Field $info 'id')
                    attribution = 'tag'
                    occurrence = $index + 1
                })
            }
        } elseif ($attributed) {
            $reports.Add([pscustomobject]@{
                id = [string](Get-Field $info 'id')
                attribution = 'metadata'
                occurrence = 1
            })
        }
    }
    return @($reports)
}

function Wait-ForSubagentReport([string]$ParentId, [string]$ChildId, [int]$TimeoutSeconds) {
    $deadline = [DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
    while ([DateTime]::UtcNow -lt $deadline) {
        $reports = @(Get-SubagentReports $ParentId $ChildId)
        if ($reports.Count -gt 0) { return $reports }
        Start-Sleep -Milliseconds 150
    }
    throw "NATIVE_SUBAGENT_REPORT_TIMEOUT: parent=$ParentId child=$ChildId"
}

function Normalize-Directory([string]$Directory) {
    return [IO.Path]::GetFullPath($Directory).TrimEnd([char[]]@('\', '/'))
}

function Test-PortOpen([int]$Port) {
    $probe = [Net.Sockets.TcpClient]::new()
    try {
        $probe.Connect('127.0.0.1', $Port)
        return $true
    } catch [Net.Sockets.SocketException] {
        if ($_.Exception.SocketErrorCode -eq [Net.Sockets.SocketError]::ConnectionRefused) {
            return $false
        }
        throw
    } finally { $probe.Dispose() }
}

try {
    if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) {
        throw 'PLATFORM_UNQUALIFIED: Native subagent location smoke is Windows-only.'
    }
    if (-not $openCodeCommand -or -not $openCodeCommand.Source) {
        throw 'OPENCODE_UNAVAILABLE: OpenCode V2 CLI was not found.'
    }
    if (Test-Path -LiteralPath $run) { throw 'SCRATCH_PATH_COLLISION: refusing to reuse an existing fixture path.' }
    [IO.Directory]::CreateDirectory($run) | Out-Null
    $runCreated = $true

    $isolatedRoots = @{
        XDG_CONFIG_HOME = Join-Path $run 'config'
        XDG_DATA_HOME = Join-Path $run 'data'
        XDG_CACHE_HOME = Join-Path $run 'cache'
        XDG_STATE_HOME = Join-Path $run 'state'
    }
    foreach ($name in $isolatedRoots.Keys) {
        [IO.Directory]::CreateDirectory($isolatedRoots[$name]) | Out-Null
        [Environment]::SetEnvironmentVariable($name, $isolatedRoots[$name], 'Process')
    }
    $configRoot = Join-Path $isolatedRoots.XDG_CONFIG_HOME 'opencode'
    [IO.Directory]::CreateDirectory($configRoot) | Out-Null
    [Environment]::SetEnvironmentVariable('OPENCODE_CONFIG_DIR', $configRoot, 'Process')
    $callerConfigSentinel = Join-Path $run 'caller-config-sentinel.json'
    [IO.File]::WriteAllText($callerConfigSentinel, '{"model":"oa245sentinel/should-not-load"}', $utf8)
    [Environment]::SetEnvironmentVariable('OPENCODE_CONFIG', $callerConfigSentinel, 'Process')
    foreach ($name in @('OPENCODE_CONFIG', 'OPENCODE_CONFIG_CONTENT', 'OPENCODE_MODEL', 'OPENCODE_SMALL_MODEL')) {
        Remove-Item -LiteralPath ("Env:" + $name) -ErrorAction SilentlyContinue
    }
    Check 'CALLER_CONFIG_AND_MODEL_OVERRIDES_CLEARED' (
        -not (Test-Path -LiteralPath 'Env:OPENCODE_CONFIG') -and
        -not (Test-Path -LiteralPath 'Env:OPENCODE_CONFIG_CONTENT') -and
        -not (Test-Path -LiteralPath 'Env:OPENCODE_MODEL') -and
        -not (Test-Path -LiteralPath 'Env:OPENCODE_SMALL_MODEL') -and
        (Test-Path -LiteralPath $callerConfigSentinel -PathType Leaf)
    )
    $reportTagProbe = @(
        [pscustomobject]@{ text = '<background-result kind="subagent" sessionID="oa245-tag-probe" state="completed">' },
        [pscustomobject]@{ text = '<background-result state="completed" sessionID="oa245-tag-probe" kind="subagent">' }
    )
    $reportTagMatches = @(Get-SubagentTagMatches $reportTagProbe 'oa245-tag-probe')
    Check 'NATIVE_REPORT_TAG_COUNTER_COUNTS_EACH_MATCH' ($reportTagMatches.Count -eq 2) (
        "matches=$($reportTagMatches.Count)"
    )
    $serverPassword = [guid]::NewGuid().ToString('N')
    [Environment]::SetEnvironmentVariable('OPENCODE_SERVER_USERNAME', 'opencode', 'Process')
    [Environment]::SetEnvironmentVariable('OPENCODE_SERVER_PASSWORD', $serverPassword, 'Process')

    $version = Run-OpenCode @('--version')
    Check 'NATIVE_OPENCODE_V243' ($version.Code -eq 0 -and $version.Text -ceq 'opencode v2.4.3') $version.Text
    Write-Output ('NATIVE_OPENCODE_VERSION: ' + $version.Text)

    $modelListener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0)
    try {
        $modelListener.Start()
        $modelPort = $modelListener.LocalEndpoint.Port
    } finally { $modelListener.Stop() }
    $observationsPath = Join-Path $run 'model-observations.txt'
    $modelJobLaunchAttempted = $true
    $modelJob = Start-Job -ArgumentList @($modelPort, $observationsPath) -ScriptBlock {
        param($Port, $ObservationPath)
        $ErrorActionPreference = 'Stop'
        $listener = [Net.HttpListener]::new()
        $listener.Prefixes.Add("http://127.0.0.1:$Port/")
        $utf8 = [Text.UTF8Encoding]::new($false)
        $requests = 0

        function Field([object]$Value, [string]$Name) {
            if ($null -ne $Value -and $Name -in @($Value.PSObject.Properties.Name)) { return $Value.$Name }
            return $null
        }

        function Reply([Net.HttpListenerContext]$Context, [int]$Status, [string]$Text, [string]$Type = 'application/json') {
            $Context.Response.StatusCode = $Status
            $Context.Response.ContentType = $Type
            $bytes = [Text.Encoding]::UTF8.GetBytes($Text)
            $Context.Response.ContentLength64 = $bytes.Length
            $Context.Response.OutputStream.Write($bytes, 0, $bytes.Length)
            $Context.Response.Close()
        }

        try {
            $listener.Start()
            while ($requests -lt 16) {
                $context = $listener.GetContext()
                $route = $context.Request.Url.AbsolutePath
                if ($route -eq '/health') {
                    Reply $context 200 '{"status":"ok"}'
                    continue
                }
                if ($route -eq '/shutdown') {
                    Reply $context 200 '{"status":"stopping"}'
                    break
                }
                if ($route -ne '/v1/chat/completions' -or $context.Request.HttpMethod -ne 'POST') {
                    Reply $context 404 '{"error":"not found"}'
                    continue
                }
                $reader = [IO.StreamReader]::new($context.Request.InputStream)
                try { $bodyText = $reader.ReadToEnd() } finally { $reader.Dispose() }
                $request = ConvertFrom-Json -InputObject $bodyText -Depth 100
                $requestText = ConvertTo-Json -InputObject $request -Depth 100 -Compress
                $history = @()
                foreach ($message in @(Field $request 'messages')) {
                    if ((Field $message 'role') -eq 'assistant' -and $null -ne (Field $message 'tool_calls')) {
                        $history += $message
                    }
                }
                $suffix = if ($requestText.Contains('OA245_PARENT_A') -or $requestText.Contains('OA245_CHILD_A')) { 'A' }
                    elseif ($requestText.Contains('OA245_PARENT_B') -or $requestText.Contains('OA245_CHILD_B')) { 'B' }
                    else { '' }
                $toolNames = [System.Collections.Generic.List[string]]::new()
                foreach ($tool in @(Field $request 'tools')) {
                    $function = Field $tool 'function'
                    $toolName = [string](Field $function 'name')
                    if ($toolName) { $toolNames.Add($toolName) }
                }
                $subagentAvailable = 'subagent' -in $toolNames
                $delta = $null
                $finish = 'stop'
                if ($suffix -and $history.Count -eq 0 -and $requestText.Contains("OA245_PARENT_$suffix")) {
                    [IO.File]::AppendAllText($ObservationPath, "PARENT_$suffix`_SUBAGENT=$([int]$subagentAvailable)`n", $utf8)
                    if ($subagentAvailable) {
                        $arguments = @{
                            agent = 'oa245-child'
                            description = "OA245 location case $suffix"
                            prompt = "Return the deterministic result for OA245_CHILD_$suffix."
                        } | ConvertTo-Json -Depth 10 -Compress
                        $delta = @{
                            role = 'assistant'
                            tool_calls = @(@{
                                index = 0
                                id = "call_oa245_$suffix"
                                type = 'function'
                                function = @{ name = 'subagent'; arguments = $arguments }
                            })
                        }
                        $finish = 'tool_calls'
                    } else {
                        $delta = @{ role = 'assistant'; content = 'OA245 subagent tool was unavailable.' }
                    }
                } elseif ($suffix -and $history.Count -eq 0 -and $requestText.Contains("OA245_CHILD_$suffix")) {
                    [IO.File]::AppendAllText($ObservationPath, "CHILD_$suffix`_TOOLS=$($toolNames.Count)`n", $utf8)
                    $delta = @{ role = 'assistant'; content = "OA245_CHILD_${suffix}_DONE" }
                } else {
                    $delta = @{ role = 'assistant'; content = 'OA245 deterministic parent completion.' }
                }
                $requests++
                $frame = @{
                    id = "chatcmpl-oa245-$requests"
                    object = 'chat.completion.chunk'
                    created = 0
                    model = 'fixture'
                    choices = @(@{ index = 0; delta = $delta; finish_reason = $null })
                } | ConvertTo-Json -Depth 20 -Compress
                $endFrame = @{
                    id = "chatcmpl-oa245-$requests"
                    object = 'chat.completion.chunk'
                    created = 0
                    model = 'fixture'
                    choices = @(@{ index = 0; delta = @{}; finish_reason = $finish })
                } | ConvertTo-Json -Depth 20 -Compress
                $events = "data: $frame`n`ndata: $endFrame`n`ndata: [DONE]`n`n"
                $bytes = [Text.Encoding]::UTF8.GetBytes($events)
                $context.Response.ContentType = 'text/event-stream'
                $context.Response.ContentLength64 = $bytes.Length
                $context.Response.OutputStream.Write($bytes, 0, $bytes.Length)
                $context.Response.Close()
            }
        } finally {
            $listener.Stop()
            $listener.Close()
        }
    }
    $modelReady = $false
    $modelDeadline = [DateTime]::UtcNow.AddSeconds(10)
    while ([DateTime]::UtcNow -lt $modelDeadline) {
        if ($modelJob.State -in @('Failed', 'Stopped')) { throw 'LOOPBACK_PROVIDER_EXITED_BEFORE_READY' }
        try {
            $health = [Net.Http.HttpClient]::new()
            $reply = $health.GetAsync("http://127.0.0.1:$modelPort/health").GetAwaiter().GetResult()
            $modelReady = $reply.IsSuccessStatusCode
            $reply.Dispose()
            $health.Dispose()
            if ($modelReady) { break }
        } catch [Net.Http.HttpRequestException] {
            Start-Sleep -Milliseconds 100
        }
    }
    Check 'LOOPBACK_PROVIDER_READY' $modelReady

    $env:OPENCODE_CONFIG_CONTENT = @{
        providers = @{
            oa245local = @{
                name = 'OA245 isolated deterministic loopback provider'
                package = '@opencode/ai/providers/openai-compatible'
                settings = @{ baseURL = "http://127.0.0.1:$modelPort/v1"; apiKey = 'fixture-only' }
                models = @{
                    fixture = @{
                        modelID = 'fixture'
                        capabilities = @{ tools = $true; input = @('text'); output = @('text') }
                        limit = @{ context = 262144; output = 4096 }
                    }
                }
            }
        }
    } | ConvertTo-Json -Depth 20 -Compress

    $debugPaths = Run-OpenCode @('debug', 'paths')
    Check 'NATIVE_RUNTIME_ROOTS_ISOLATED' ($debugPaths.Code -eq 0 -and
        $debugPaths.Text.Contains([IO.Path]::GetFullPath($configRoot)) -and
        $debugPaths.Text.Contains([IO.Path]::GetFullPath($isolatedRoots.XDG_DATA_HOME))) $debugPaths.Text

    [IO.Directory]::CreateDirectory($main) | Out-Null
    Run-Git $main @('init', '--quiet') | Out-Null
    Run-Git $main @('config', 'user.name', 'OA245 disposable fixture') | Out-Null
    Run-Git $main @('config', 'user.email', 'oa245@example.invalid') | Out-Null
    $agentDirectory = Join-Path $main '.opencode/agents'
    [IO.Directory]::CreateDirectory($agentDirectory) | Out-Null
    $parentAgent = @'
---
description: OA245 isolated native subagent transport parent.
mode: primary
model: oa245local/fixture
tools:
  "*": false
  subagent: true
---
Use the native subagent tool exactly once with the requested child agent and prompt.
'@
    $childAgent = @'
---
description: OA245 child with all model tools disabled.
mode: subagent
model: oa245local/fixture
tools:
  "*": false
---
Return only the deterministic result from the prompt. Do not call tools.
'@
    [IO.File]::WriteAllText((Join-Path $agentDirectory 'oa245-parent.md'), $parentAgent + "`n", $utf8)
    [IO.File]::WriteAllText((Join-Path $agentDirectory 'oa245-child.md'), $childAgent + "`n", $utf8)
    [IO.File]::WriteAllText((Join-Path $main 'README.md'), "OA245 disposable native session fixture.`n", $utf8)
    Run-Git $main @('add', '--', 'README.md', '.opencode/agents/oa245-parent.md', '.opencode/agents/oa245-child.md') | Out-Null
    Run-Git $main @('commit', '--quiet', '-m', 'OA245 disposable native session fixture') | Out-Null
    Run-Git $main @('worktree', 'add', '--quiet', '-b', 'oa245-worktree-b', $worktree, 'HEAD') | Out-Null

    $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0)
    try {
        $listener.Start()
        $port = $listener.LocalEndpoint.Port
    } finally { $listener.Stop() }
    $script:baseUrl = "http://127.0.0.1:$port"
    $client = [Net.Http.HttpClient]::new()
    $client.Timeout = [TimeSpan]::FromSeconds(15)
    $auth = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("opencode:$serverPassword"))
    $client.DefaultRequestHeaders.Authorization = [Net.Http.Headers.AuthenticationHeaderValue]::new('Basic', $auth)
    $script:client = $client
    $serverLaunchAttempted = $true
    $serverProcess = Start-Process -FilePath $pwsh -WorkingDirectory $main `
        -ArgumentList @('-NoProfile', '-NonInteractive', '-Command', "opencode serve --hostname 127.0.0.1 --port $port") `
        -RedirectStandardOutput (Join-Path $run 'server.out') -RedirectStandardError (Join-Path $run 'server.err') -PassThru

    $ready = $false
    $startupDeadline = [DateTime]::UtcNow.AddSeconds(30)
    while ([DateTime]::UtcNow -lt $startupDeadline) {
        if ($serverProcess.HasExited) { throw "NATIVE_SERVER_EXITED_EARLY: exit=$($serverProcess.ExitCode)" }
        try {
            $null = Invoke-Api 'GET' '/api/info'
            $ready = $true
            break
        } catch [Net.Http.HttpRequestException] {
            Start-Sleep -Milliseconds 150
        } catch {
            if ($_.Exception.Message -notmatch 'actively refused|connection refused|No connection could be made') { throw }
            Start-Sleep -Milliseconds 150
        }
    }
    Check 'NATIVE_SERVER_READY' $ready

    foreach ($case in @(
        [pscustomobject]@{ Suffix = 'A'; ParentDirectory = $main; IntendedDirectory = $worktree },
        [pscustomobject]@{ Suffix = 'B'; ParentDirectory = $worktree; IntendedDirectory = $worktree }
    )) {
        $parent = Get-ApiData (Invoke-Api 'POST' '/api/session' @{
            title = "OA245 parent $($case.Suffix)"
            location = @{ directory = $case.ParentDirectory }
            agent = 'oa245-parent'
            model = @{ providerID = 'oa245local'; id = 'fixture' }
        })
        $parentId = [string](Get-Field $parent 'id')
        Check "NATIVE_PARENT_$($case.Suffix)_CREATED" (-not [string]::IsNullOrWhiteSpace($parentId)) ($parent | ConvertTo-Json -Depth 10 -Compress)
        $parentInfo = Get-Session $parentId
        $parentLocation = [string](Get-Field (Get-Field $parentInfo 'location') 'directory')
        Check "NATIVE_PARENT_$($case.Suffix)_LOCATION" ([string]::Equals(
            (Normalize-Directory $parentLocation),
            (Normalize-Directory $case.ParentDirectory),
            [StringComparison]::OrdinalIgnoreCase
        )) $parentLocation

        $null = Invoke-Api 'POST' ("/api/session/$parentId/prompt") @{
            text = "OA245_PARENT_$($case.Suffix): use native subagent once with oa245-child and prompt OA245_CHILD_$($case.Suffix)."
        }
        $tool = Wait-ForSubagentTool $parentId 45
        $childId = [string]$tool.childID
        $childSession = Get-Session $childId
        $childLocation = [string](Get-Field (Get-Field $childSession 'location') 'directory')
        $childParentId = [string](Get-Field $childSession 'parentID')
        $childAgent = [string](Get-Field $childSession 'agent')
        $childProjectId = [string](Get-Field $childSession 'projectID')
        $parentProjectId = [string](Get-Field $parentInfo 'projectID')
        Check "NATIVE_CHILD_$($case.Suffix)_LINKED_TO_PARENT" ($childParentId -ceq $parentId -and
            -not [string]::IsNullOrWhiteSpace($parentProjectId) -and $childProjectId -ceq $parentProjectId) (
                $childSession | ConvertTo-Json -Depth 15 -Compress
            )
        Check "NATIVE_CHILD_$($case.Suffix)_USES_FIXTURE_AGENT" ($childAgent -ceq 'oa245-child') $childAgent
        Check "NATIVE_CHILD_$($case.Suffix)_INHERITS_PARENT_LOCATION" ([string]::Equals(
            (Normalize-Directory $childLocation),
            (Normalize-Directory $case.ParentDirectory),
            [StringComparison]::OrdinalIgnoreCase
        )) $childLocation
        $expectedMismatch = -not [string]::Equals(
            (Normalize-Directory $childLocation),
            (Normalize-Directory $case.IntendedDirectory),
            [StringComparison]::OrdinalIgnoreCase
        )
        Check "NATIVE_CHILD_$($case.Suffix)_INTENDED_LOCATION_MISMATCH" ($expectedMismatch -eq ($case.Suffix -eq 'A')) `
            "child=$childLocation intended=$($case.IntendedDirectory)"

        $childSettled = Wait-ForSettledSession $childId 45
        $childSession = $childSettled.session
        Check "NATIVE_CHILD_$($case.Suffix)_SETTLED" (
            $childSettled.outcome -ceq 'succeeded' -and $childSettled.idle -ge $childSettled.busy
        ) "outcome=$($childSettled.outcome) busy=$($childSettled.busy.ToString('o')) idle=$($childSettled.idle.ToString('o'))"
        Write-Output "NATIVE_CHILD_$($case.Suffix)_STATE: outcome=$($childSettled.outcome) busy=$($childSettled.busy.ToString('o')) idle=$($childSettled.idle.ToString('o'))"
        $childMessages = Get-Messages $childId
        $childText = ConvertTo-Json -InputObject $childMessages -Depth 50 -Compress
        Check "NATIVE_CHILD_$($case.Suffix)_DETERMINISTIC_REPLY" ($childText.Contains("OA245_CHILD_$($case.Suffix)_DONE")) $childText
        $admittedReports = Wait-ForSubagentReport $parentId $childId 20
        Check "NATIVE_PARENT_$($case.Suffix)_REPORT_ADMITTED" ($admittedReports.Count -gt 0) (
            $admittedReports | ConvertTo-Json -Depth 10 -Compress
        )
        $parentSettled = Wait-ForSettledSession $parentId 45 ($childSettled.idle.ToString('o'))
        Check "NATIVE_PARENT_$($case.Suffix)_SETTLED_AFTER_CHILD" (
            $parentSettled.outcome -ceq 'succeeded' -and
            $parentSettled.idle -ge $parentSettled.busy -and
            $parentSettled.idle -ge $childSettled.idle
        ) "outcome=$($parentSettled.outcome) busy=$($parentSettled.busy.ToString('o')) idle=$($parentSettled.idle.ToString('o')) childIdle=$($childSettled.idle.ToString('o'))"
        Write-Output "NATIVE_PARENT_$($case.Suffix)_STATE: outcome=$($parentSettled.outcome) busy=$($parentSettled.busy.ToString('o')) idle=$($parentSettled.idle.ToString('o'))"
        $settledReports = @(Get-SubagentReports $parentId $childId)
        Check "NATIVE_PARENT_$($case.Suffix)_REPORT_INSTANCES_EXACTLY_ONE" ($settledReports.Count -eq 1) (
            $settledReports | ConvertTo-Json -Depth 10 -Compress
        )
        Write-Output "NATIVE_PARENT_$($case.Suffix)_REPORT_INSTANCE_COUNT: $($settledReports.Count)"
        Write-Output ("NATIVE_PARENT_$($case.Suffix)_REPORT_ATTRIBUTION: " +
            (ConvertTo-Json -InputObject $settledReports -Depth 10 -Compress))
    }

    $providerObservations = if (Test-Path -LiteralPath $observationsPath -PathType Leaf) {
        Get-Content -LiteralPath $observationsPath -Raw
    } else { '' }
    Check 'LOOPBACK_PROVIDER_SAW_NATIVE_SUBAGENT_AND_TOOLLESS_CHILD' (
        $providerObservations -match '(?m)^PARENT_A_SUBAGENT=1$' -and
        $providerObservations -match '(?m)^CHILD_A_TOOLS=0$' -and
        $providerObservations -match '(?m)^PARENT_B_SUBAGENT=1$' -and
        $providerObservations -match '(?m)^CHILD_B_TOOLS=0$'
    ) $providerObservations
} catch {
    $failure = $_.Exception.Message
} finally {
    if ($null -ne $client) {
        try { $client.Dispose() } catch { $cleanupProblems.Add("HTTP client dispose failed: $($_.Exception.Message)") | Out-Null }
    }
    if ($serverLaunchAttempted -and $null -eq $serverProcess) {
        $serverTreeCleanupConfirmed = $false
        $cleanupProblems.Add('OpenCode server launch was attempted but no root process handle is available.') | Out-Null
    } elseif ($null -ne $serverProcess) {
        try {
            $treeCleanup = Invoke-OwnedProcessTreeCleanup $serverProcess 5000
            if ($null -ne $treeCleanup -and $treeCleanup.Success -eq $true -and
                $null -ne $treeCleanup.ProcessCount -and [int]$treeCleanup.ProcessCount -gt 0) {
                $serverTreeCleanupConfirmed = $true
                $serverProcessCount = [int]$treeCleanup.ProcessCount
                Write-Output "NATIVE_SERVER_TREE_CLEANUP: CONFIRMED (exact process identities=$serverProcessCount)"
            } else {
                $serverTreeCleanupConfirmed = $false
                $reason = if ($null -ne $treeCleanup) { [string]$treeCleanup.Reason } else { 'cleanup returned no result' }
                $cleanupProblems.Add("server process-tree cleanup was not confirmed: $reason") | Out-Null
            }
        } catch {
            $serverTreeCleanupConfirmed = $false
            $cleanupProblems.Add("server process-tree cleanup failed: $($_.Exception.Message)") | Out-Null
        }
        try { $serverProcess.Dispose() } catch { $cleanupProblems.Add("server process handle disposal failed: $($_.Exception.Message)") | Out-Null }
    }
    if ($modelJobLaunchAttempted -and $null -eq $modelJob) {
        $modelJobCleanupConfirmed = $false
        $cleanupProblems.Add('Loopback provider job launch was attempted but no job handle is available.') | Out-Null
    } elseif ($null -ne $modelJob) {
        try {
            if ($modelJob.State -in @('Running', 'NotStarted')) {
                $shutdownClient = $null
                try {
                    $shutdownClient = [Net.Http.HttpClient]::new()
                    $shutdownClient.Timeout = [TimeSpan]::FromSeconds(2)
                    $shutdownResponse = $shutdownClient.GetAsync("http://127.0.0.1:$modelPort/shutdown").GetAwaiter().GetResult()
                    try {
                        if (-not $shutdownResponse.IsSuccessStatusCode) {
                            throw "loopback provider shutdown returned HTTP $([int]$shutdownResponse.StatusCode)"
                        }
                    } finally { $shutdownResponse.Dispose() }
                } catch {
                    $cleanupProblems.Add("loopback provider shutdown request failed: $($_.Exception.Message)") | Out-Null
                } finally {
                    if ($null -ne $shutdownClient) {
                        try { $shutdownClient.Dispose() } catch {
                            $cleanupProblems.Add("loopback provider shutdown client disposal failed: $($_.Exception.Message)") | Out-Null
                        }
                    }
                }
            }
            $waitResult = Wait-Job -Job $modelJob -Timeout 3
            if ($modelJob.State -in @('Running', 'NotStarted')) {
                Stop-Job -Job $modelJob -ErrorAction Stop
                $waitResult = Wait-Job -Job $modelJob -Timeout 5
            }
            if ($null -eq $waitResult -or $modelJob.State -notin @('Completed', 'Failed', 'Stopped')) {
                throw "loopback provider job termination was not confirmed (state=$($modelJob.State); waitResult=$($null -ne $waitResult))"
            }
            $modelJobTerminalState = [string]$modelJob.State
            $modelJobCleanupConfirmed = $true
            Write-Output "LOOPBACK_PROVIDER_JOB_CLEANUP: CONFIRMED (state=$modelJobTerminalState)"
            Remove-Job -Job $modelJob -Force -ErrorAction Stop
        } catch {
            $modelJobCleanupConfirmed = $false
            $cleanupProblems.Add("loopback provider job cleanup was not confirmed: $($_.Exception.Message)") | Out-Null
        }
    }
    foreach ($name in $environmentNames) {
        try {
            [Environment]::SetEnvironmentVariable($name, $originalEnvironment[$name], 'Process')
        } catch { $cleanupProblems.Add("Environment restoration failed for $name.") | Out-Null }
    }
    if ($port -gt 0) {
        try {
            if (Test-PortOpen $port) {
                $serverListenerClosed = $false
                $cleanupProblems.Add("OpenCode listener remains open on port $port.") | Out-Null
            } else {
                $serverListenerClosed = $true
                Write-Output 'NATIVE_SERVER_LISTENER_CLOSED: CONFIRMED'
            }
        } catch {
            $serverListenerClosed = $false
            $cleanupProblems.Add("OpenCode listener closure was not confirmed: $($_.Exception.Message)") | Out-Null
        }
    } elseif ($serverLaunchAttempted) {
        $serverListenerClosed = $false
        $cleanupProblems.Add('OpenCode server launch was attempted without a verifiable listener port.') | Out-Null
    }
    if ($modelPort -gt 0) {
        try {
            if (Test-PortOpen $modelPort) {
                $modelListenerClosed = $false
                $cleanupProblems.Add("Loopback provider listener remains open on port $modelPort.") | Out-Null
            } else {
                $modelListenerClosed = $true
                Write-Output 'LOOPBACK_PROVIDER_LISTENER_CLOSED: CONFIRMED'
            }
        } catch {
            $modelListenerClosed = $false
            $cleanupProblems.Add("Loopback provider listener closure was not confirmed: $($_.Exception.Message)") | Out-Null
        }
    } elseif ($modelJobLaunchAttempted) {
        $modelListenerClosed = $false
        $cleanupProblems.Add('Loopback provider job was attempted without a verifiable listener port.') | Out-Null
    }
    if ($runCreated) {
        if (-not (Test-Path -LiteralPath $run -PathType Container)) {
            $cleanupProblems.Add("Owned fixture root disappeared before cleanup: $run") | Out-Null
            Write-Output "FIXTURE_RETAINED: $run (fixture root is missing)"
        } else {
            $cleanupConfirmed = $serverTreeCleanupConfirmed -and $modelJobCleanupConfirmed -and
                $serverListenerClosed -and $modelListenerClosed -and $cleanupProblems.Count -eq 0
            if (-not $cleanupConfirmed) {
                Write-Output "FIXTURE_RETAINED: $run (owned process, job, listener, or cleanup error is not confirmed clean)"
            } else {
                try {
                    if (Test-Path -LiteralPath $worktree -PathType Container) {
                        if (-not (Test-Path -LiteralPath $main -PathType Container)) {
                            throw 'main fixture repository is missing; cannot safely unregister owned worktree'
                        }
                        Run-Git $main @('worktree', 'remove', '--force', $worktree) | Out-Null
                        if (Test-Path -LiteralPath $worktree) {
                            throw 'owned Git worktree remains after removal command'
                        }
                    }
                    Remove-Item -LiteralPath $run -Recurse -Force -ErrorAction Stop
                    if (Test-Path -LiteralPath $run) { throw 'owned fixture root remains after removal command' }
                    $fixtureRemoved = $true
                } catch {
                    $cleanupProblems.Add("owned fixture cleanup failed; retained path $run`: $($_.Exception.Message)") | Out-Null
                    Write-Output "FIXTURE_RETAINED: $run"
                }
            }
        }
    }
}

if ($cleanupProblems.Count -gt 0) {
    $cleanupText = $cleanupProblems -join "`n"
    if ($failure) { $failure += "`nCLEANUP: $cleanupText" } else { $failure = "CLEANUP: $cleanupText" }
}
if ($failure) {
    Write-Output ('EVIDENCE: ' + $failure)
    Write-Output 'NATIVE SUBAGENT LOCATION SMOKE: FAIL'
    exit 1
}
if ($runCreated -and -not $fixtureRemoved) {
    Write-Output "FIXTURE_CLEANUP: NOT_CONFIRMED (run=$run)"
    exit 1
}
Write-Output 'NATIVE SUBAGENT LOCATION SMOKE: PASS (Windows OpenCode V2.4.3; native subagent transport; deterministic loopback model; no real LLM or protected writes)'
if ($fixtureRemoved) {
    Write-Output "FIXTURE_CLEANUP: PASS (server tree identities=$serverProcessCount; provider job=$modelJobTerminalState; both listeners closed; owned Git worktree/root removed)"
}
