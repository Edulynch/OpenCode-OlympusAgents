[CmdletBinding()]
param([string]$SourceRoot = (Join-Path $PSScriptRoot '../..'))

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$source = (Resolve-Path -LiteralPath $SourceRoot -ErrorAction Stop).Path
$projectVersionPath = Join-Path $source '.project-version'
if (-not (Test-Path -LiteralPath $projectVersionPath -PathType Leaf)) {
    throw 'TEST_SOURCE_VERSION_INVALID: canonical project version is unavailable.'
}
$versionBytes = [IO.File]::ReadAllBytes($projectVersionPath)
if ($versionBytes.Length -gt 128) {
    throw 'TEST_SOURCE_VERSION_INVALID: canonical project version is malformed.'
}
try { $projectVersionText = [Text.UTF8Encoding]::new($false, $true).GetString($versionBytes) }
catch { throw 'TEST_SOURCE_VERSION_INVALID: canonical project version is malformed.' }
$projectVersion = [regex]::Match(
    $projectVersionText,
    '\A(?<version>v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*))(?:\r?\n)?\z')
if (-not $projectVersion.Success) {
    throw 'TEST_SOURCE_VERSION_INVALID: canonical project version is malformed.'
}
$candidateVersion = $projectVersion.Groups['version'].Value
$candidateVersionPattern = [regex]::Escape($candidateVersion)
$run = Join-Path (Join-Path ([IO.Path]::GetFullPath([IO.Path]::GetTempPath())) 'opencode') ('olympus-132-postinstall-' + [guid]::NewGuid().ToString('N'))
$uvToolDir = Join-Path $run 'uv/tools'
$uvToolBinDir = Join-Path $run 'uv/bin'
$uvCacheDir = Join-Path $run 'uv/cache'
$uvPackageSource = Join-Path $run 'uv-package-source'
$runCreated = $false
$utf8 = [Text.UTF8Encoding]::new($false)
$envNames = @('PATH','TEMP','TMP','APPDATA','LOCALAPPDATA','USERPROFILE','HOME',
    'OPENCODE_CONFIG_DIR','OPENCODE_DATA_DIR','OPENCODE_CACHE_DIR','OPENCODE_STATE_DIR',
    'OLYMPUS_CONFIG_HOME','OLYMPUS_CONFIG_FILE','OLYMPUS_132_FIXTURE_ROOT','OLYMPUS_132_RUNTIME_MODE',
    'XDG_CONFIG_HOME','XDG_DATA_HOME','XDG_CACHE_HOME','XDG_STATE_HOME',
    'CODEX_HOME','UV_TOOL_DIR','UV_TOOL_BIN_DIR','UV_CACHE_DIR','UV_NO_CONFIG','UV_NO_PROGRESS')
$originalEnvironment = @{}
foreach ($name in $envNames) { $originalEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }
$originalUserPath = [Environment]::GetEnvironmentVariable('Path', 'User')
$originalMachinePath = [Environment]::GetEnvironmentVariable('Path', 'Machine')
$script:UvToolInstalled = $false

function Check([string]$id, [bool]$condition) {
    if (-not $condition) { throw "$id FAIL" }
    Write-Output "$id PASS"
}

function Get-ProjectSnapshot([string]$target) {
    $root = (Resolve-Path -LiteralPath $target).Path.TrimEnd([char[]]@('\','/'))
    $prefix = $root + [IO.Path]::DirectorySeparatorChar
    @(
        Get-ChildItem -LiteralPath $root -Force -Recurse -File | Sort-Object FullName | ForEach-Object {
            $relative = $_.FullName.Substring($prefix.Length)
            $relative + ':' + (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash
        }
    ) -join "`n"
}

function New-Target([string]$name) {
    $target = Join-Path $run $name
    [IO.Directory]::CreateDirectory($target) | Out-Null
    & git -C $target init --quiet
    if ($LASTEXITCODE -ne 0) { throw "GIT_FIXTURE_INIT_FAIL: $name" }
    return $target
}

function Copy-UvPackageSource([string]$Destination) {
    $sourcePrefix = [IO.Path]::GetFullPath($source).TrimEnd([char[]]@('\','/')) + [IO.Path]::DirectorySeparatorChar
    if ([IO.Path]::GetFullPath($Destination).StartsWith($sourcePrefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'UV_SOURCE_FIXTURE_INVALID: uv package fixture must be outside the source checkout.'
    }
    [IO.Directory]::CreateDirectory($Destination) | Out-Null
    foreach ($relative in @(
        '.project-version','README.md','LICENSE','MANIFEST.in','pyproject.toml','install.ps1',
        'scripts/bootstrap.ps1','scripts/global-install.ps1','scripts/retired-preferences.ps1','scripts/model-catalog.ps1',
        'scripts/target-writer-lock.ps1','opencode.jsonc',
        'scripts/render_harnesses.py','scripts/olympus_cli.py','scripts/olympus','scripts/launch-latest.ps1','scripts/launch-latest.py'
    )) {
        $sourceFile = Join-Path $source ($relative -replace '/', [IO.Path]::DirectorySeparatorChar)
        if (-not (Test-Path -LiteralPath $sourceFile -PathType Leaf)) {
            throw "UV_SOURCE_FIXTURE_INVALID: Required package file is missing: $relative"
        }
        $destinationFile = Join-Path $Destination ($relative -replace '/', [IO.Path]::DirectorySeparatorChar)
        [IO.Directory]::CreateDirectory((Split-Path -Parent $destinationFile)) | Out-Null
        Copy-Item -LiteralPath $sourceFile -Destination $destinationFile
    }
    foreach ($directory in @('olympus','.opencode')) {
        $sourceDirectory = Join-Path $source $directory
        if (-not (Test-Path -LiteralPath $sourceDirectory -PathType Container)) {
            throw "UV_SOURCE_FIXTURE_INVALID: Required package directory is missing: $directory"
        }
        Copy-Item -LiteralPath $sourceDirectory -Destination (Join-Path $Destination $directory) -Recurse
    }
}

function Invoke-Installer([string]$target, [switch]$VerifyOnly) {
    # This suite protects the retained internal project engine and isolated uv package install.
    $arguments = @('-NoProfile','-File',(Join-Path $source 'scripts/bootstrap.ps1'),
        '-SourceVersion',$candidateVersion,'-Target',$target)
    if ($VerifyOnly) { $arguments += '-VerifyOnly' }
    $previousPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $text = (& pwsh @arguments 2>&1 | Out-String)
        $code = $LASTEXITCODE
        if ($code -eq 0 -and -not $VerifyOnly) {
            if (-not $script:UvToolInstalled) {
                $uv = Get-Command uv -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
                if ($null -eq $uv) { throw 'UV_REQUIRED: uv must be installed for the isolated CLI smoke.' }
                $text += (& $uv.Source tool install $uvPackageSource 2>&1 | Out-String)
                $code = $LASTEXITCODE
                if ($code -eq 0) { $script:UvToolInstalled = $true }
            }
        }
    } finally { $ErrorActionPreference = $previousPreference }
    return [pscustomobject]@{ Text=$text; Code=$code }
}

function Copy-InvalidModelSource([string]$destination) {
    foreach ($directory in @('scripts','.opencode','.opencode/plugins','.opencode/scripts','olympus/core')) {
        [IO.Directory]::CreateDirectory((Join-Path $destination $directory)) | Out-Null
    }
    foreach ($relative in @('scripts/bootstrap.ps1','scripts/model-catalog.ps1','scripts/target-writer-lock.ps1','opencode.jsonc','olympus/core/models-dev.json')) {
        $target = Join-Path $destination ($relative -replace '/', [IO.Path]::DirectorySeparatorChar)
        Copy-Item -LiteralPath (Join-Path $source ($relative -replace '/', [IO.Path]::DirectorySeparatorChar)) -Destination $target
    }
    Copy-Item -LiteralPath (Join-Path $source '.opencode/agents') -Destination (Join-Path $destination '.opencode/agents') -Recurse
    Copy-Item -LiteralPath (Join-Path $source '.opencode/plugins/olympus-activity') -Destination (Join-Path $destination '.opencode/plugins/olympus-activity') -Recurse
    Copy-Item -LiteralPath (Join-Path $source '.opencode/scripts/worktree-setup.ps1') -Destination (Join-Path $destination '.opencode/scripts/worktree-setup.ps1')
    Copy-Item -LiteralPath (Join-Path $source '.opencode/scripts/olympus-shell-deadline') -Destination (Join-Path $destination '.opencode/scripts/olympus-shell-deadline') -Recurse
    $agent = Join-Path $destination '.opencode/agents/kael.md'
    $text = [IO.File]::ReadAllText($agent)
    $changed = [regex]::new('(?m)^mode: primary\s*$').Replace($text, 'mode: invalid', 1)
    if ($changed -ceq $text) { throw 'STATIC_FIXTURE_SETUP_FAIL: Could not invalidate the generated source role metadata.' }
    [IO.File]::WriteAllText($agent, $changed, $utf8)
}

try {
    if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) { throw 'PLATFORM_UNQUALIFIED: This focused installer test requires Windows.' }
    if (Test-Path -LiteralPath $run) { throw "TEMP_PATH_PREEXISTS: refusing to use $run" }
    [IO.Directory]::CreateDirectory($run) | Out-Null
    $runCreated = $true

    $profile = Join-Path $run 'profile'
    $mockBin = Join-Path $run 'mock-bin'
    $systemTemp = Join-Path $run 'system-temp'
    foreach ($path in @($profile,$mockBin,$systemTemp,$uvToolDir,$uvToolBinDir,$uvCacheDir)) {
        [IO.Directory]::CreateDirectory($path) | Out-Null
    }
    Copy-UvPackageSource $uvPackageSource
    foreach ($name in @('appdata','localappdata','opencode-config','opencode-data','opencode-cache','opencode-state',
            'olympus-config','xdg-config','xdg-data','xdg-cache','xdg-state')) {
        [IO.Directory]::CreateDirectory((Join-Path $run $name)) | Out-Null
    }
    foreach ($mapping in @(
        @('TEMP',$systemTemp), @('TMP',$systemTemp), @('APPDATA',(Join-Path $run 'appdata')),
        @('LOCALAPPDATA',(Join-Path $run 'localappdata')), @('USERPROFILE',$profile), @('HOME',$profile),
        @('OPENCODE_CONFIG_DIR',(Join-Path $run 'opencode-config')), @('OPENCODE_DATA_DIR',(Join-Path $run 'opencode-data')),
        @('OPENCODE_CACHE_DIR',(Join-Path $run 'opencode-cache')), @('OPENCODE_STATE_DIR',(Join-Path $run 'opencode-state')),
        @('OLYMPUS_CONFIG_HOME',(Join-Path $run 'olympus-config')), @('OLYMPUS_CONFIG_FILE',''),
        @('XDG_CONFIG_HOME',(Join-Path $run 'xdg-config')), @('XDG_DATA_HOME',(Join-Path $run 'xdg-data')),
        @('XDG_CACHE_HOME',(Join-Path $run 'xdg-cache')), @('XDG_STATE_HOME',(Join-Path $run 'xdg-state')),
        @('CODEX_HOME',(Join-Path $run 'codex')),
        @('UV_TOOL_DIR',$uvToolDir), @('UV_TOOL_BIN_DIR',$uvToolBinDir), @('UV_CACHE_DIR',$uvCacheDir),
        @('UV_NO_CONFIG','1'), @('UV_NO_PROGRESS','1'),
        @('OLYMPUS_132_FIXTURE_ROOT',$run), @('OLYMPUS_132_RUNTIME_MODE','config-fails'))) {
        [Environment]::SetEnvironmentVariable([string]$mapping[0], [string]$mapping[1], 'Process')
    }

    $fixture = @'
param([Parameter(ValueFromRemainingArguments=$true)][string[]]$Command)
Set-StrictMode -Version Latest
$log = Join-Path $env:OLYMPUS_132_FIXTURE_ROOT 'opencode-calls.log'
$name = $Command -join ' '
if ($name -eq 'debug config' -and $env:OLYMPUS_132_RUNTIME_MODE -eq 'config-fails') {
    [IO.File]::AppendAllText($log, "$name exit=23`n")
    exit 23
}
if ($name -eq 'debug config') {
    [IO.File]::AppendAllText($log, "$name exit=0`n")
    Write-Output '[]'
    exit 0
}
if ($name -eq 'debug agents' -and $env:OLYMPUS_132_RUNTIME_MODE -eq 'agents-invalid-json') {
    [IO.File]::AppendAllText($log, "$name exit=0 invalid-json`n")
    Write-Output '{'
    exit 0
}
if ($name -eq 'debug agents') {
    [IO.File]::AppendAllText($log, "$name exit=0`n")
    Write-Output '[]'
    exit 0
}
if ($name -eq '--version') {
    [IO.File]::AppendAllText($log, "$name exit=0`n")
    Write-Output 'OpenCode issue132 fixture'
    exit 0
}
[IO.File]::AppendAllText($log, "$name exit=2 unsupported`n")
exit 2
'@
    [IO.File]::WriteAllText((Join-Path $mockBin 'opencode.ps1'), $fixture, $utf8)
    [IO.File]::WriteAllText((Join-Path $mockBin 'opencode.cmd'), "@echo off`r`npwsh -NoProfile -File `"%~dp0opencode.ps1`" %*`r`nexit /b %ERRORLEVEL%`r`n", [Text.Encoding]::ASCII)
    $env:PATH = $mockBin + [IO.Path]::PathSeparator + $uvToolBinDir +
        [IO.Path]::PathSeparator + $originalEnvironment['PATH']

    $target = New-Target 'config-failure'
    $install = Invoke-Installer $target
    $logPath = Join-Path $run 'opencode-calls.log'
    $calls = if (Test-Path -LiteralPath $logPath) { @(Get-Content -LiteralPath $logPath) } else { @() }
    $failureEvidence = @($install.Text -split '\r?\n' | Where-Object { $_ -match 'OPENCODE_VALIDATION_FAILED|BOOTSTRAP_FAILED' } | Select-Object -First 1)
    $cliCommand = Get-Command olympus -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    $cliPath = if ($cliCommand) { [IO.Path]::GetFullPath($cliCommand.Source) } else { $null }
    $cliPrefix = [IO.Path]::GetFullPath($uvToolBinDir).TrimEnd([char[]]@('\','/')) + [IO.Path]::DirectorySeparatorChar
    $cliVersion = $null
    if ($cliCommand) {
        $cliVersionText = (& $cliCommand.Source --version --json 2>&1 | Out-String)
        if ($LASTEXITCODE -eq 0) {
            try { $cliVersion = ($cliVersionText | ConvertFrom-Json -AsHashtable -Depth 30 -ErrorAction Stop).data.local_version }
            catch { $cliVersion = $null }
        }
    }
    $cliCreated = ($null -ne $cliPath -and
        $cliPath.StartsWith($cliPrefix, [StringComparison]::OrdinalIgnoreCase) -and
        $cliVersion -ceq $candidateVersion)
    Write-Output "MOCKED_CONFIG_FAILURE_CASE: installer_exit=$($install.Code); cli_created=$cliCreated; fixture_log=$($calls -join ','); failure=$($failureEvidence -join '')"
    $warning = "OLYMPUS_RUNTIME_VALIDATION_WARNING: OpenCode runtime configuration and effective agents could not be verified; installation continues. Run 'olympus doctor' for static checks."
    Check 'RUNTIME_CONFIG_FAILURE_REMAINS_WARNING' ($install.Code -eq 0 -and $install.Text.Contains($warning) -and
        $install.Text -match '(?m)^READY\s*$' -and
        @($calls | Where-Object { $_ -ceq 'debug config exit=23' }).Count -eq 1 -and $cliCreated -and
        $install.Text -notmatch '(?i)runtime[^\r\n]*\bPASS\b')
    Check 'ISOLATED_UV_CLI_INSTALL_CREATED' ($cliCreated -and
        (Test-Path -LiteralPath $uvToolDir -PathType Container) -and
        (Test-Path -LiteralPath $uvToolBinDir -PathType Container) -and
        (Test-Path -LiteralPath $uvCacheDir -PathType Container))

    $beforeVerifyCalls = @($calls | Where-Object { $_ -match '^debug ' }).Count
    $verify = Invoke-Installer $target -VerifyOnly
    $calls = @(Get-Content -LiteralPath $logPath)
    Check 'VERIFY_ONLY_STATIC_CHECKS_SKIP_RUNTIME_DISCOVERY' ($verify.Code -eq 0 -and
        $verify.Text -match "OLYMPUS_VERIFY: $candidateVersionPattern PASS" -and
        @($calls | Where-Object { $_ -match '^debug ' }).Count -eq $beforeVerifyCalls)

    $agentPath = Join-Path $target '.opencode/agents/kael.md'
    [IO.File]::AppendAllText($agentPath, "`n# task fixture drift`n", $utf8)
    $driftHash = (Get-FileHash -LiteralPath $agentPath -Algorithm SHA256).Hash
    $manifestPath = Join-Path $target '.opencode/orchestrator-install.json'
    $manifestHash = (Get-FileHash -LiteralPath $manifestPath -Algorithm SHA256).Hash
    $driftInstall = Invoke-Installer $target
    Check 'MANAGED_FILE_DRIFT_REJECTED_WITHOUT_OVERWRITE' ($driftInstall.Code -ne 0 -and
        $driftInstall.Text -match 'MANAGED_FILE_DRIFT' -and
        (Get-FileHash -LiteralPath $agentPath -Algorithm SHA256).Hash -ceq $driftHash -and
        (Get-FileHash -LiteralPath $manifestPath -Algorithm SHA256).Hash -ceq $manifestHash)

    $conflict = New-Target 'unowned-config'
    $conflictPath = Join-Path $conflict 'opencode.jsonc'
    [IO.File]::WriteAllText($conflictPath, '{"user_owned":true}' + "`n", $utf8)
    $conflictHash = (Get-FileHash -LiteralPath $conflictPath -Algorithm SHA256).Hash
    $uvSnapshot = Get-ProjectSnapshot $uvToolDir
    $conflictResult = Invoke-Installer $conflict
    Check 'USER_OWNED_DESTINATION_CONFLICT_PRESERVED' ($conflictResult.Code -ne 0 -and
        $conflictResult.Text -match 'INSTALL_CONFLICT' -and
        (Get-FileHash -LiteralPath $conflictPath -Algorithm SHA256).Hash -ceq $conflictHash -and
        -not (Test-Path -LiteralPath (Join-Path $conflict '.opencode/orchestrator-install.json')) -and
        (Get-ProjectSnapshot $uvToolDir) -ceq $uvSnapshot)

    $invalidSource = Join-Path $run 'invalid-static-source-copy'
    Copy-InvalidModelSource $invalidSource
    $staticTarget = New-Target 'invalid-static-target'
    $debugCallsBeforeStatic = @($calls | Where-Object { $_ -match '^debug ' }).Count
    $bootstrap = Join-Path $invalidSource 'scripts/bootstrap.ps1'
    $previousPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $staticOutput = (& pwsh -NoProfile -File $bootstrap -Target $staticTarget -Harness opencode 2>&1 | Out-String)
        $staticExit = $LASTEXITCODE
    } finally { $ErrorActionPreference = $previousPreference }
    $calls = @(Get-Content -LiteralPath $logPath)
    $staticPass = $staticExit -ne 0 -and
        $staticOutput -match 'SOURCE_AGENT_MODEL_INVALID' -and
        $staticOutput -notmatch 'OLYMPUS_RUNTIME_VALIDATION_WARNING' -and
        @($calls | Where-Object { $_ -match '^debug ' }).Count -eq $debugCallsBeforeStatic
    if (-not $staticPass) {
        Write-Output "INVALID_SOURCE_CASE: exit=$staticExit; output=$(($staticOutput -replace '\s+',' ').Trim()); debug_calls=$(@($calls | Where-Object { $_ -match '^debug ' }).Count)"
    }
    Check 'INVALID_SOURCE_METADATA_REJECTED_BEFORE_RUNTIME_DISCOVERY' $staticPass

    $agentsTarget = New-Target 'invalid-runtime-agents-json'
    $env:OLYMPUS_132_RUNTIME_MODE = 'agents-invalid-json'
    $agentsInstall = Invoke-Installer $agentsTarget
    $calls = @(Get-Content -LiteralPath $logPath)
    Check 'INVALID_AGENT_DISCOVERY_JSON_REMAINS_WARNING' ($agentsInstall.Code -eq 0 -and
        $agentsInstall.Text.Contains($warning) -and
        @($calls | Where-Object { $_ -ceq 'debug agents exit=0 invalid-json' }).Count -eq 1 -and
        $script:UvToolInstalled)

    foreach ($name in $envNames) {
        [Environment]::SetEnvironmentVariable($name, $originalEnvironment[$name], 'Process')
    }
    # Expand persisted PATH values in the same process environment as the baseline snapshot.
    Check 'USER_AND_MACHINE_PATH_UNCHANGED' ([Environment]::GetEnvironmentVariable('Path','User') -ceq $originalUserPath -and
        [Environment]::GetEnvironmentVariable('Path','Machine') -ceq $originalMachinePath)
    Write-Output 'INSTALLER POST-INSTALL VALIDATION: PASS (isolated Windows fixtures; mocked OpenCode only; persistent PATH unchanged)'
} catch {
    Write-Output ('EVIDENCE: ' + $_.Exception.Message)
    Write-Output 'INSTALLER POST-INSTALL VALIDATION: FAIL'
    exit 1
} finally {
    foreach ($name in $envNames) {
        [Environment]::SetEnvironmentVariable($name, $originalEnvironment[$name], 'Process')
    }
    if ($runCreated -and (Test-Path -LiteralPath $run)) {
        for ($attempt = 1; $attempt -le 10; $attempt++) {
            try { Remove-Item -LiteralPath $run -Recurse -Force -ErrorAction Stop; break }
            catch {
                if ($attempt -eq 10) { Write-Output "CLEANUP_DEFERRED: $run"; break }
                Start-Sleep -Milliseconds 500
            }
        }
    }
}
