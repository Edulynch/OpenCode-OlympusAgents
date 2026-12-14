[CmdletBinding()]
param(
    [switch]$Child,
    [switch]$MockLatest,
    [string]$Action,
    [string]$Scope,
    [string]$Harness,
    [string]$Target,
    [string]$Version,
    [switch]$DryRun,
    [switch]$Update,
    [switch]$Force
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$Utf8NoBom = [Text.UTF8Encoding]::new($false)
# Opt-in loopback HTTP diagnostic: pwsh -NoProfile -Command '$env:TEMP = "C:\Users\eduma\AppData\Local\Temp\opencode"; $env:OLYMPUS_SMOKE_HTTP_FIXTURE = "1"; & .\tests\global-cli\smoke.ps1'

function Assert([string]$Name, [bool]$Condition, [string]$Evidence = '') {
    if (-not $Condition) { throw "$Name FAIL`n$Evidence" }
    Write-Output "$Name PASS"
}

function Invoke-PowerShell([string[]]$Arguments) {
    $output = (& $script:Pwsh -NoProfile -NonInteractive @Arguments 2>&1 | Out-String)
    $code = $LASTEXITCODE
    if ($code -ne 0) { throw "POWERSHELL_FAILED: exit=$code`n$output" }
    return $output
}

function Invoke-PowerShellResult([string[]]$Arguments) {
    $previousPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $output = (& $script:Pwsh -NoProfile -NonInteractive @Arguments 2>&1 | Out-String)
        $code = $LASTEXITCODE
    } finally { $ErrorActionPreference = $previousPreference }
    return [pscustomobject]@{ Text=$output; Code=$code }
}

function Invoke-Olympus([string]$Name, [string[]]$CommandArguments, [string]$Expected) {
    $oldHttpCli = [Environment]::GetEnvironmentVariable('OLYMPUS_SMOKE_HTTP_CLI', 'Process')
    try {
        [Environment]::SetEnvironmentVariable(
            'OLYMPUS_SMOKE_HTTP_CLI', 'olympus ' + ($CommandArguments -join ' '), 'Process')
        $output = (& olympus @CommandArguments 2>&1 | Out-String)
        $code = $LASTEXITCODE
    } finally {
        [Environment]::SetEnvironmentVariable('OLYMPUS_SMOKE_HTTP_CLI', $oldHttpCli, 'Process')
    }
    if ($code -ne 0) { throw "CLI_FAILED: $Name exit=$code`n$output" }
    if ($Expected -and $output.TrimEnd() -notmatch $Expected) { throw "CLI_OUTPUT_MISMATCH: $Name`n$output" }
    Write-Host "CLI $Name PASS"
    return $output
}

function Invoke-OlympusFailure([string]$Name, [string[]]$CommandArguments, [int]$ExpectedExitCode, [string]$Expected) {
    $oldHttpCli = [Environment]::GetEnvironmentVariable('OLYMPUS_SMOKE_HTTP_CLI', 'Process')
    try {
        [Environment]::SetEnvironmentVariable(
            'OLYMPUS_SMOKE_HTTP_CLI', 'olympus ' + ($CommandArguments -join ' '), 'Process')
        $output = (& olympus @CommandArguments 2>&1 | Out-String)
        $code = $LASTEXITCODE
    } finally {
        [Environment]::SetEnvironmentVariable('OLYMPUS_SMOKE_HTTP_CLI', $oldHttpCli, 'Process')
    }
    if ($code -ne $ExpectedExitCode -or $output -notmatch $Expected) {
        throw "CLI_FAILURE_MISMATCH: $Name exit=$code expected=$ExpectedExitCode`n$output"
    }
    Write-Host "CLI $Name PASS"
    return $output
}

function Get-TreeSnapshot([string]$Root) {
    $prefix = $Root.TrimEnd('\','/') + [IO.Path]::DirectorySeparatorChar
    return @(Get-ChildItem -LiteralPath $Root -File -Recurse -Force | Sort-Object FullName | ForEach-Object {
        $relative = $_.FullName.Substring($prefix.Length).Replace('\','/')
        "$relative=$((Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash)"
    })
}

function Get-FirstByteDifference([byte[]]$Expected, [byte[]]$Actual) {
    $limit = [Math]::Min($Expected.Length, $Actual.Length)
    for ($index = 0; $index -lt $limit; $index++) {
        if ($Expected[$index] -ne $Actual[$index]) {
            return ('offset={0} expected=0x{1:X2} actual=0x{2:X2}' -f
                $index, $Expected[$index], $Actual[$index])
        }
    }
    if ($Expected.Length -ne $Actual.Length) {
        return "length expected=$($Expected.Length) actual=$($Actual.Length)"
    }
    return $null
}

function Get-UvToolVersion {
    $output = (& $script:Uv tool list 2>&1 | Out-String)
    if ($LASTEXITCODE -ne 0) { throw "UV_TOOL_LIST_FAILED: exit=$LASTEXITCODE`n$output" }
    $lines = @($output -split '\r?\n' | Where-Object { $_ -match '^\s*olympusagents(?:\s|$)' })
    if ($lines.Count -gt 1) { throw "UV_TOOL_STATE_INVALID: duplicate olympusagents entries.`n$output" }
    if ($lines.Count -eq 0) { return $null }
    $match = [regex]::Match($lines[0], '^\s*olympusagents\s+v?(?<version>\S+)\s*$')
    if (-not $match.Success) { throw "UV_TOOL_STATE_INVALID: version is unreadable.`n$output" }
    $version = $match.Groups['version'].Value
    if ($version.StartsWith('v', [StringComparison]::Ordinal)) { $version = $version.Substring(1) }
    return 'v' + $version
}

function Copy-SmokePackageSource([string]$Source, [string]$Destination) {
    [IO.Directory]::CreateDirectory($Destination) | Out-Null
    foreach ($relative in @('olympus', 'scripts', '.opencode')) {
        Copy-Item -LiteralPath (Join-Path $Source $relative) -Destination $Destination -Recurse
    }
    foreach ($relative in @(
            'opencode.jsonc', '.project-version', 'install.ps1', 'install-olympus.ps1',
            'README.md', 'LICENSE', 'MANIFEST.in', 'pyproject.toml')) {
        Copy-Item -LiteralPath (Join-Path $Source $relative) -Destination $Destination
    }
}

function Get-AccessDaclSnapshot([string]$Path) {
    $acl = [IO.FileSystemAclExtensions]::GetAccessControl(
        [IO.FileInfo]::new($Path), [Security.AccessControl.AccessControlSections]::Access)
    $rules = @($acl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier]))
    return [pscustomobject]@{
        Sddl = $acl.GetSecurityDescriptorSddlForm([Security.AccessControl.AccessControlSections]::Access)
        Protected = $acl.AreAccessRulesProtected
        ExplicitCount = @($rules | Where-Object { -not $_.IsInherited }).Count
        InheritedCount = @($rules | Where-Object { $_.IsInherited }).Count
    }
}

function Set-ProtectedFixtureDacl([string]$Path) {
    $acl = [IO.FileSystemAclExtensions]::GetAccessControl(
        [IO.FileInfo]::new($Path), [Security.AccessControl.AccessControlSections]::Access)
    $acl.SetAccessRuleProtection($true, $false)
    $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User
    $rule = [Security.AccessControl.FileSystemAccessRule]::new(
        $sid, [Security.AccessControl.FileSystemRights]::FullControl,
        [Security.AccessControl.AccessControlType]::Allow)
    $acl.SetAccessRule($rule)
    [IO.FileSystemAclExtensions]::SetAccessControl([IO.FileInfo]::new($Path), $acl)
    $snapshot = Get-AccessDaclSnapshot $Path
    if (-not $snapshot.Protected -or $snapshot.ExplicitCount -eq 0 -or $snapshot.InheritedCount -ne 0) {
        throw "FIXTURE_DACL_SETUP_FAILED: $Path"
    }
    return $snapshot
}

$script:Pwsh = (Get-Command pwsh -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
$script:Uv = (Get-Command uv -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source

if ($MockLatest) {
    function global:Invoke-SmokeFixtureHttp(
        [string]$Caller, [string]$UpstreamUri, [string]$Route,
        [hashtable]$Headers = @{}, [string]$OutFile = ''
    ) {
        $installerUri = $env:OLYMPUS_SMOKE_RAW_BASE + '/' +
            $env:OLYMPUS_SMOKE_RELEASE_VERSION + '/install.ps1'
        $versionUri = $env:OLYMPUS_SMOKE_RAW_BASE + '/' +
            $env:OLYMPUS_SMOKE_RELEASE_VERSION + '/.project-version'
        $expectedRoute = if ($Caller -ceq 'Invoke-RestMethod' -and
            $UpstreamUri -ceq $env:OLYMPUS_SMOKE_METADATA_URI) {
            '/api/releases/latest'
        } elseif ($Caller -ceq 'Invoke-WebRequest' -and $UpstreamUri -ceq $installerUri) {
            '/raw/' + $env:OLYMPUS_SMOKE_RELEASE_VERSION + '/install.ps1'
        } elseif ($Caller -ceq 'Invoke-WebRequest' -and $UpstreamUri -ceq $versionUri) {
            '/raw/' + $env:OLYMPUS_SMOKE_RELEASE_VERSION + '/.project-version'
        } else { $null }
        if ($null -eq $expectedRoute -or $Route -cne $expectedRoute) {
            throw "Unexpected stable-update upstream request blocked: $Caller $UpstreamUri"
        }
        $base = [string]$env:OLYMPUS_SMOKE_HTTP_BASE
        if ($base -notmatch '\Ahttp://127\.0\.0\.1:[1-9][0-9]*\z') {
            throw 'SMOKE_LOOPBACK_FIXTURE_NOT_READY: No owned loopback endpoint was handed to the launcher fixture.'
        }
        $fixtureUri = $base + $Route
        if ($OutFile) {
            $root = [IO.Path]::GetFullPath($env:OLYMPUS_SMOKE_FIXTURE_ROOT).TrimEnd('\','/')
            $destination = [IO.Path]::GetFullPath($OutFile)
            if (-not $destination.StartsWith(
                    $root + [IO.Path]::DirectorySeparatorChar,
                    [StringComparison]::OrdinalIgnoreCase)) {
                throw 'SMOKE_LOOPBACK_OUTPUT_ESCAPES_FIXTURE: Launcher output must remain inside the unique smoke run.'
            }
        }
        $request = @{
            Uri = $fixtureUri
            Headers = $Headers
            NoProxy = $true
            SkipHttpErrorCheck = $true
            ConnectionTimeoutSeconds = 5
            OperationTimeoutSeconds = 10
            ErrorAction = 'Stop'
        }
        if ($OutFile) {
            $request.OutFile = $OutFile
            $request.PassThru = $true
        }
        $request.MaximumRedirection = 0
        $logicalCli = if ($env:OLYMPUS_SMOKE_HTTP_CLI) {
            $env:OLYMPUS_SMOKE_HTTP_CLI
        } else { 'smoke-fixture' }
        try {
            $response = Microsoft.PowerShell.Utility\Invoke-WebRequest @request
        } catch {
            [IO.File]::AppendAllText($env:OLYMPUS_SMOKE_HTTP_TRACE,
                "response fixture_id=oa284-stable-update-v1 transport=loopback-http logical_cli=`"$logicalCli`" caller=$Caller upstream_uri=$UpstreamUri fixture_uri=$fixtureUri status_code=unavailable error=$($_.Exception.GetType().Name)`n",
                [Text.UTF8Encoding]::new($false))
            throw "SMOKE_LOOPBACK_REQUEST_FAILED: $Caller $UpstreamUri via $fixtureUri"
        }
        $status = [int]$response.StatusCode
        [IO.File]::AppendAllText($env:OLYMPUS_SMOKE_HTTP_TRACE,
            "response fixture_id=oa284-stable-update-v1 transport=loopback-http logical_cli=`"$logicalCli`" caller=$Caller upstream_uri=$UpstreamUri fixture_uri=$fixtureUri status_code=$status`n",
            [Text.UTF8Encoding]::new($false))
        if ($status -ne 200) {
            throw "SMOKE_LOOPBACK_STATUS_INVALID: $Caller $UpstreamUri via $fixtureUri returned $status."
        }
        return $response
    }

    function global:Invoke-RestMethod {
        [CmdletBinding()]
        param([string]$Uri, [hashtable]$Headers)
        [IO.File]::AppendAllText($env:OLYMPUS_SMOKE_REQUEST_LOG, "metadata $Uri`n", [Text.UTF8Encoding]::new($false))
        if ($Uri -cne $env:OLYMPUS_SMOKE_METADATA_URI) { throw "Unexpected metadata request blocked: $Uri" }
        if ($env:OLYMPUS_SMOKE_METADATA_FAIL -eq '1') { throw 'SMOKE_METADATA_UNAVAILABLE' }
        if ($env:OLYMPUS_SMOKE_HTTP_FIXTURE -eq '1') {
            $response = Invoke-SmokeFixtureHttp -Caller 'Invoke-RestMethod' `
                -UpstreamUri $Uri -Route '/api/releases/latest' -Headers $Headers
            return ($response.Content | ConvertFrom-Json -Depth 20 -ErrorAction Stop)
        }
        return [IO.File]::ReadAllText($env:OLYMPUS_SMOKE_METADATA_FIXTURE) | ConvertFrom-Json -Depth 20 -ErrorAction Stop
    }

    function global:Invoke-WebRequest {
        [CmdletBinding()]
        param([string]$Uri, [string]$OutFile, [hashtable]$Headers)
        $installerUri = $env:OLYMPUS_SMOKE_RAW_BASE + '/' + $env:OLYMPUS_SMOKE_RELEASE_VERSION + '/install.ps1'
        if ($Uri -ceq $installerUri) {
            [IO.File]::AppendAllText($env:OLYMPUS_SMOKE_REQUEST_LOG, "installer $Uri`n", [Text.UTF8Encoding]::new($false))
            if ($env:OLYMPUS_SMOKE_HTTP_FIXTURE -eq '1') {
                [void](Invoke-SmokeFixtureHttp -Caller 'Invoke-WebRequest' -UpstreamUri $Uri `
                    -Route ('/raw/' + $env:OLYMPUS_SMOKE_RELEASE_VERSION + '/install.ps1') `
                    -Headers $Headers -OutFile $OutFile)
                return
            }
            [IO.File]::Copy($env:OLYMPUS_SMOKE_RELEASE_INSTALLER, $OutFile, $true)
            return
        }
        $versionUri = $env:OLYMPUS_SMOKE_RAW_BASE + '/' + $env:OLYMPUS_SMOKE_RELEASE_VERSION + '/.project-version'
        if ($Uri -ceq $versionUri) {
            [IO.File]::AppendAllText($env:OLYMPUS_SMOKE_REQUEST_LOG, "version $Uri`n", [Text.UTF8Encoding]::new($false))
            if ($env:OLYMPUS_SMOKE_HTTP_FIXTURE -eq '1') {
                [void](Invoke-SmokeFixtureHttp -Caller 'Invoke-WebRequest' -UpstreamUri $Uri `
                    -Route ('/raw/' + $env:OLYMPUS_SMOKE_RELEASE_VERSION + '/.project-version') `
                    -Headers $Headers -OutFile $OutFile)
                return
            }
            $versionPath = Join-Path (Split-Path -Parent $env:OLYMPUS_SMOKE_RELEASE_INSTALLER) '.project-version'
            [IO.File]::Copy($versionPath, $OutFile, $true)
            return
        }
        throw "Unexpected release request blocked: $Uri"
    }

    if (-not $env:OLYMPUS_SMOKE_LAUNCHER) { throw 'SMOKE_LAUNCHER_MISSING' }
    $launchArguments = @{}
    foreach ($name in @('Action', 'DryRun', 'Update', 'Force')) {
        if ($PSBoundParameters.ContainsKey($name)) { $launchArguments[$name] = $PSBoundParameters[$name] }
    }
    if ($PSBoundParameters.ContainsKey('Verbose')) { $launchArguments['Verbose'] = $true }
    & $env:OLYMPUS_SMOKE_LAUNCHER @launchArguments
    exit $LASTEXITCODE
}

if ($Child) {
    Set-Location -LiteralPath $env:OLYMPUS_SMOKE_OTHER_DIR
    Assert 'CHILD_CWD_ISOLATED' ((Get-Location).Path -ceq $env:OLYMPUS_SMOKE_OTHER_DIR)
    Assert 'ISOLATED_LAUNCHER_RESOLVES' ((Get-Command olympus -CommandType Application -ErrorAction Stop).Source -ieq $env:OLYMPUS_SMOKE_LAUNCHER_PATH)

    [void](Invoke-Olympus 'version-before-update' @('version') (
        '\Aolympus ' + [regex]::Escape($env:OLYMPUS_SMOKE_SOURCE_VERSION) +
        ' \(Update available: ' + [regex]::Escape($env:OLYMPUS_SMOKE_RELEASE_VERSION) +
        '\)\r?\nRun `uv tool install <verified_newer_source>` to upgrade the CLI; the source must be newer and pinned sources do not float\.\z'
    ))
    $earlyPythonLatest = @([IO.File]::ReadAllLines($env:OLYMPUS_SMOKE_PYTHON_LATEST_LOG))
    Assert 'PYTHON_LATEST_EARLY_VERSION_MOCKED' (
        $earlyPythonLatest.Count -eq 1 -and $earlyPythonLatest[0] -ceq
            'python-latest https://api.github.com/repos/Edulynch/OpenCode-OlympusAgents/releases/latest'
    ) ("requests=$($earlyPythonLatest -join ',')")
    [void](Invoke-Olympus 'help' @('help') 'Olympus global CLI')
    [void](Invoke-Olympus 'agents-list' @('agents', 'list') '(?m)^[ \t]+nox[ \t]+openai/gpt-6-luna[ \t]+max[ \t]+canonical default\r?$')
    [void](Invoke-Olympus 'nox-set-model' @('nox', 'set-model', 'openai/gpt-6.1-sol') 'openai/gpt-6\.1-sol')
    [void](Invoke-Olympus 'nox-set-effort' @('nox', 'set-effort', 'high') 'high')
    [void](Invoke-Olympus 'config-list' @('config', 'list') 'Run ''olympus doctor'' after manual edits\.')

    $oldPythonPath = [Environment]::GetEnvironmentVariable('PYTHONPATH', 'Process')
    $oldHook = [Environment]::GetEnvironmentVariable('OLYMPUS_SMOKE_UPDATE_HOOK', 'Process')
    $manifestDaclBeforeStableUpdate = Get-AccessDaclSnapshot $env:OLYMPUS_SMOKE_GLOBAL_MANIFEST
    try {
        $env:PYTHONPATH = $env:OLYMPUS_SMOKE_HOOK_DIR
        $env:OLYMPUS_SMOKE_UPDATE_HOOK = '1'
        $updateOutput = Invoke-Olympus 'stable-update' @('update') (
            "Updated global OpenCode resources to " +
            [regex]::Escape($env:OLYMPUS_SMOKE_RELEASE_VERSION) + '\.'
        )
        Assert 'UPDATE_PROGRESS_AND_RESULT_VISIBLE' (
            $updateOutput.Contains('Checking for updates...') -and
            $updateOutput.Contains("Updating global OpenCode resources from") -and
            $updateOutput.Contains("Updated global OpenCode resources to $($env:OLYMPUS_SMOKE_RELEASE_VERSION).") -and
            $updateOutput.Contains("uv tool install <verified_newer_source>")
        )
        Assert 'UPDATE_DEFAULT_OUTPUT_IS_CONCISE' (
            $updateOutput -notmatch '(?m)^OLYMPUS_(SOURCE|RELEASE_SELECTED|ENTRYPOINT|RELEASE_EXECUTING|RELEASE_EXECUTED|GLOBAL_INSTALL|CLI|CLI_PATH):' -and
            $updateOutput -match 'GLOBAL_DEFAULT_AGENT:'
        ) $updateOutput
        Assert 'STABLE_UPDATE_PRESERVES_PROTECTED_MANIFEST_DACL' (
            (Get-AccessDaclSnapshot $env:OLYMPUS_SMOKE_GLOBAL_MANIFEST).Sddl -ceq
                $manifestDaclBeforeStableUpdate.Sddl
        )
    } finally {
        [Environment]::SetEnvironmentVariable('PYTHONPATH', $oldPythonPath, 'Process')
        [Environment]::SetEnvironmentVariable('OLYMPUS_SMOKE_UPDATE_HOOK', $oldHook, 'Process')
    }
    Assert 'INSTALLED_CLI_UPDATE_PRESERVES_UV_TOOL' (
        (Get-UvToolVersion) -ceq $env:OLYMPUS_SMOKE_SOURCE_VERSION
    ) ([string](Get-UvToolVersion))

    [void](Invoke-Olympus 'version-after-update' @('version') (
        '\Aolympus ' + [regex]::Escape($env:OLYMPUS_SMOKE_SOURCE_VERSION) +
        ' \(Update available: ' + [regex]::Escape($env:OLYMPUS_SMOKE_RELEASE_VERSION) +
        '\)\r?\nRun `uv tool install <verified_newer_source>` to upgrade the CLI; the source must be newer and pinned sources do not float\.\z'
    ))
    $allPythonLatest = @([IO.File]::ReadAllLines($env:OLYMPUS_SMOKE_PYTHON_LATEST_LOG))
    Assert 'PYTHON_LATEST_VERSION_MOCKS_REMAIN_CONTAINED' (
        $allPythonLatest.Count -eq 3 -and
        @($allPythonLatest | Where-Object {
            $_ -cne 'python-latest https://api.github.com/repos/Edulynch/OpenCode-OlympusAgents/releases/latest'
        }).Count -eq 0
    ) ("requests=$($allPythonLatest -join ',')")
    [void](Invoke-Olympus 'agents-list-after-update' @('agents', 'list') '(?m)^[ \t]+nox[ \t]+openai/gpt-6\.1-sol[ \t]+high[ \t]+global override\r?$')
    Assert 'DOCTOR_POWERSHELL_RESOLVES_ON_ISOLATED_PATH' (
        $null -ne (Get-Command pwsh -CommandType Application -ErrorAction SilentlyContinue)
    )

    $resourceManifest = [IO.File]::ReadAllText($env:OLYMPUS_SMOKE_GLOBAL_MANIFEST) |
        ConvertFrom-Json -AsHashtable -Depth 20
    Assert 'RESOURCE_ONLY_UPDATE_ADVANCES_RESOURCES_NOT_PACKAGE' (
        $resourceManifest.installed_version -ceq $env:OLYMPUS_SMOKE_RELEASE_VERSION -and
        (Get-UvToolVersion) -ceq $env:OLYMPUS_SMOKE_SOURCE_VERSION
    ) ("resources=$($resourceManifest.installed_version); package=$(Get-UvToolVersion)")
    $versionMismatchOutput = Invoke-OlympusFailure 'doctor-detects-resource-package-version-mismatch' `
        @('doctor', '--json') 3 'version_mismatch'
    $versionMismatch = $versionMismatchOutput | ConvertFrom-Json -AsHashtable -Depth 20
    Assert 'DOCTOR_REPORTS_RESOURCE_PACKAGE_VERSION_MISMATCH' (
        $versionMismatch.result -ceq 'blocked' -and
        $versionMismatch.data.harnesses.opencode.installed_version -ceq $env:OLYMPUS_SMOKE_RELEASE_VERSION -and
        $versionMismatch.data.harnesses.opencode.state -ceq 'version_mismatch' -and
        $versionMismatch.issues[0].code -ceq 'version_mismatch'
    ) $versionMismatchOutput

    # Reuse the exact archive that the authenticated fixture release installed.
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $uvArchiveRoot = Join-Path $env:OLYMPUS_SMOKE_FIXTURE_ROOT 'uv-archive-source'
    [IO.Directory]::CreateDirectory($uvArchiveRoot) | Out-Null
    [IO.Compression.ZipFile]::ExtractToDirectory($env:OLYMPUS_SMOKE_RELEASE_ARCHIVE, $uvArchiveRoot)
    $uvArchiveSource = Join-Path $uvArchiveRoot (Split-Path -Leaf $env:OLYMPUS_SMOKE_SOURCE_ROOT)
    if (-not (Test-Path -LiteralPath $uvArchiveSource -PathType Container)) {
        throw "UV_ARCHIVE_SOURCE_MISSING: $uvArchiveSource"
    }
    $archiveSourceDifferences = @(Compare-Object `
        (Get-TreeSnapshot $env:OLYMPUS_SMOKE_SOURCE_ROOT) (Get-TreeSnapshot $uvArchiveSource))
    Assert 'UV_ARCHIVE_SOURCE_MATCHES_ARCHIVE_INPUT' ($archiveSourceDifferences.Count -eq 0) `
        ($archiveSourceDifferences | Select-Object -First 1 | Out-String)

    $uvUpgradeOutput = (& $script:Uv tool install --force $uvArchiveSource 2>&1 | Out-String)
    $uvUpgradeExitCode = $LASTEXITCODE
    $toolVersionAfterUpgrade = Get-UvToolVersion
    Assert 'FIXTURE_UV_TOOL_UPGRADED_TO_RESOURCE_VERSION' (
        $uvUpgradeExitCode -eq 0 -and
        $toolVersionAfterUpgrade -ceq $env:OLYMPUS_SMOKE_RELEASE_VERSION
    ) $uvUpgradeOutput
    $packageVersionOutput = Invoke-Olympus 'fixture-cli-version-after-uv-upgrade' @('--version', '--json') (
        '"local_version"\s*:\s*"' + [regex]::Escape($env:OLYMPUS_SMOKE_RELEASE_VERSION) + '"'
    )
    $packageVersion = $packageVersionOutput | ConvertFrom-Json -AsHashtable -Depth 20
    Assert 'FIXTURE_CLI_REPORTS_RESOURCE_VERSION' (
        $packageVersion.data.local_version -ceq $env:OLYMPUS_SMOKE_RELEASE_VERSION
    ) $packageVersionOutput

    $archiveInputSha256 = (Get-FileHash -LiteralPath $env:OLYMPUS_SMOKE_RELEASE_ARCHIVE -Algorithm SHA256).Hash
    $packagePython = Get-ChildItem -LiteralPath $env:UV_TOOL_DIR -Filter 'python.exe' -File -Recurse |
        Select-Object -First 1
    Assert 'UV_TOOL_PYTHON_FOUND_FOR_SOURCE_DIAGNOSTIC' ($null -ne $packagePython)
    $expectedPackageRoot = Join-Path $env:OLYMPUS_SMOKE_FIXTURE_ROOT 'doctor-package-expected'
$expectedPackageScript = @'
import json
import sys
from pathlib import Path

from olympus import cli, global_readonly, user_config
from olympus.package_resources import source_root

source = source_root()
renderer = cli.load_renderer(source)
canonical = global_readonly._expected(
    source, renderer, ("opencode",), include_default_agent=True
)["opencode"]
def write_outputs(root, outputs):
    root.mkdir(parents=True, exist_ok=False)
    for relative, content in outputs.items():
        path = Path(*relative.split("/"))
        if path.is_absolute() or ".." in path.parts:
            raise ValueError(f"Unsafe expected resource path: {relative}")
        destination = root / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)

write_outputs(Path(sys.argv[1]), canonical)
expected = dict(canonical)
user_config.apply_to_expected(source, expected)
write_outputs(Path(sys.argv[2]), expected)
print(json.dumps({
    "source_root": str(source),
    "version": (source / ".project-version").read_text(encoding="utf-8").strip(),
    "files": sorted(expected),
}))
'@
    $canonicalPackageRoot = Join-Path $env:OLYMPUS_SMOKE_FIXTURE_ROOT 'doctor-package-canonical'
    $expectedPackageOutput = (& $packagePython.FullName -B -c $expectedPackageScript `
        $canonicalPackageRoot $expectedPackageRoot 2>&1 | Out-String)
    $expectedPackageExitCode = $LASTEXITCODE
    Assert 'DOCTOR_PACKAGE_EXPECTED_BYTES_CAPTURED' ($expectedPackageExitCode -eq 0) $expectedPackageOutput
    $expectedPackageEvidence = $expectedPackageOutput | ConvertFrom-Json -AsHashtable -Depth 10
    $resourceManifest = [IO.File]::ReadAllText($env:OLYMPUS_SMOKE_GLOBAL_MANIFEST) |
        ConvertFrom-Json -AsHashtable -Depth 20
    $sourceComparisons = foreach ($entry in @($resourceManifest.managed_files | Sort-Object path)) {
        $relative = ([string]$entry.path).Replace('\','/')
        $archiveResource = if ($relative -in @('agents/kael.md','agents/atlas.md','agents/helios.md',
                'agents/kovan.md','agents/nox.md','agents/talos.md','agents/thales.md','agents/vera.md',
                'agents/veyra.md') -or
            $relative.StartsWith('plugins/olympus-activity/', [StringComparison]::Ordinal) -or
            $relative.StartsWith('commands/', [StringComparison]::Ordinal)) {
            Join-Path $uvArchiveSource ('.opencode/' + $relative)
        } elseif ($relative -ceq 'opencode.jsonc') {
            Join-Path $uvArchiveSource 'olympus/harnesses/opencode/global-permissions.jsonc'
        } else {
            throw "DOCTOR_SOURCE_PATH_UNMAPPED: $relative"
        }
        $canonicalResource = Join-Path $canonicalPackageRoot $relative
        $expectedResource = Join-Path $expectedPackageRoot $relative
        $actualResource = Join-Path $env:OPENCODE_CONFIG_DIR $relative
        foreach ($path in @($archiveResource, $canonicalResource, $expectedResource, $actualResource)) {
            if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
                throw "DOCTOR_SOURCE_RESOURCE_MISSING: $relative ($path)"
            }
        }
        $archiveBytes = [IO.File]::ReadAllBytes($archiveResource)
        $canonicalBytes = [IO.File]::ReadAllBytes($canonicalResource)
        $expectedBytes = [IO.File]::ReadAllBytes($expectedResource)
        $actualBytes = [IO.File]::ReadAllBytes($actualResource)
        $archiveCanonicalDifference = if ($relative -ceq 'opencode.jsonc') {
            $null
        } else {
            # Package materialization normalizes raw bundled CRLF; keep installed bytes exact below.
            $materializedArchiveBytes = [Text.Encoding]::UTF8.GetBytes(
                [Text.Encoding]::UTF8.GetString($archiveBytes).Replace("`r`n", "`n")
            )
            Get-FirstByteDifference $materializedArchiveBytes $canonicalBytes
        }
        $actualHash = (Get-FileHash -LiteralPath $actualResource -Algorithm SHA256).Hash.ToLowerInvariant()
        [pscustomobject]@{
            Path = $relative
            Receipt = ([string]$entry.sha256).ToLowerInvariant()
            Archive = (Get-FileHash -LiteralPath $archiveResource -Algorithm SHA256).Hash.ToLowerInvariant()
            Canonical = (Get-FileHash -LiteralPath $canonicalResource -Algorithm SHA256).Hash.ToLowerInvariant()
            Expected = (Get-FileHash -LiteralPath $expectedResource -Algorithm SHA256).Hash.ToLowerInvariant()
            Actual = $actualHash
            ArchiveCanonicalDifference = $archiveCanonicalDifference
            CanonicalExpectedDifference = Get-FirstByteDifference $canonicalBytes $expectedBytes
            ExpectedActualDifference = (Get-FirstByteDifference $expectedBytes $actualBytes)
            ReceiptActualMatch = ([string]$entry.sha256).ToLowerInvariant() -ceq $actualHash
        }
    }
    Write-Output "DOCTOR_SOURCE_PROVENANCE: archive_sha256=$archiveInputSha256 archive_source=$uvArchiveSource package_python=$($packagePython.FullName) package_source=$($expectedPackageEvidence.source_root) package_version=$($expectedPackageEvidence.version) installed_root=$($env:OPENCODE_CONFIG_DIR) managed=$($sourceComparisons.Count)"
    $firstSourceDifference = @($sourceComparisons | Where-Object {
        $_.ArchiveCanonicalDifference -or $_.ExpectedActualDifference -or -not $_.ReceiptActualMatch
    } | Select-Object -First 1)
    if ($firstSourceDifference.Count -gt 0) {
        Write-Output ("DOCTOR_SOURCE_FIRST_DIFFERENCE: " +
            ($firstSourceDifference[0] | ConvertTo-Json -Compress -Depth 5))
        throw 'DOCTOR_SOURCE_BYTES_DIFFER: The exact release archive input, packaged VerifyOnly expectation, installed bytes, and receipt did not agree.'
    }
    Assert 'DOCTOR_SOURCE_ARCHIVE_EXPECTATION_ACTUAL_AND_RECEIPT_MATCH' (
        $expectedPackageEvidence.version -ceq $env:OLYMPUS_SMOKE_RELEASE_VERSION -and
        $sourceComparisons.Count -eq 14
    ) ("archive_sha256=$archiveInputSha256; source=$($expectedPackageEvidence.source_root); managed=$($sourceComparisons.Count)")
    [void](Invoke-Olympus 'doctor' @('doctor') 'doctor: ok')

    $globalBeforeNoOp = @(Get-TreeSnapshot $env:OPENCODE_CONFIG_DIR)
    $requestCountBeforeNoOp = @([IO.File]::ReadAllText($env:OLYMPUS_SMOKE_REQUEST_LOG) -split "`n" |
        Where-Object { $_ }).Count
    try {
        $env:PYTHONPATH = $env:OLYMPUS_SMOKE_HOOK_DIR
        $env:OLYMPUS_SMOKE_UPDATE_HOOK = '1'
        $sameVersionResult = "Already up to date ($($env:OLYMPUS_SMOKE_RELEASE_VERSION))."
        $defaultNoOp = Invoke-Olympus 'same-version-update-1' @('update') ([regex]::Escape($sameVersionResult))
        $verboseNoOp = Invoke-Olympus 'same-version-update-2' @('update', '--verbose') ([regex]::Escape($sameVersionResult))
    } finally {
        [Environment]::SetEnvironmentVariable('PYTHONPATH', $oldPythonPath, 'Process')
        [Environment]::SetEnvironmentVariable('OLYMPUS_SMOKE_UPDATE_HOOK', $oldHook, 'Process')
    }
    Assert 'UPDATE_VERBOSE_OUTPUT_RETAINS_TECHNICAL_DETAILS' (
        $verboseNoOp -match 'Global OpenCode resources verified; no update was started\.' -and
        $defaultNoOp -notmatch 'Global OpenCode resources verified'
    )
    Assert 'SAME_VERSION_UPDATE_GLOBAL_FILES_UNCHANGED' (@(Compare-Object $globalBeforeNoOp (Get-TreeSnapshot $env:OPENCODE_CONFIG_DIR)).Count -eq 0)
    Assert 'SAME_VERSION_UPDATE_UV_TOOL_UNCHANGED' (
        (Get-UvToolVersion) -ceq $toolVersionAfterUpgrade
    )
    $sameVersionRequests = @([IO.File]::ReadAllText($env:OLYMPUS_SMOKE_REQUEST_LOG) -split "`n" |
        Where-Object { $_ })
    $sameVersionPythonLatest = @([IO.File]::ReadAllLines($env:OLYMPUS_SMOKE_PYTHON_LATEST_LOG))
    Assert 'SAME_VERSION_UPDATE_CHECKS_METADATA_TWICE' (
        $sameVersionPythonLatest.Count -eq 6 -and
        @($sameVersionPythonLatest | Where-Object {
            $_ -cne 'python-latest https://api.github.com/repos/Edulynch/OpenCode-OlympusAgents/releases/latest'
        }).Count -eq 0
    )
    Assert 'SAME_VERSION_UPDATE_SKIPS_RELEASE_INSTALLER' (
        $sameVersionRequests.Count -eq $requestCountBeforeNoOp
    )

    $originalManifestBytes = [IO.File]::ReadAllBytes($env:OLYMPUS_SMOKE_GLOBAL_MANIFEST)
    $requestCountBeforeBlocked = $sameVersionRequests.Count
    try {
        $env:PYTHONPATH = $env:OLYMPUS_SMOKE_HOOK_DIR
        $env:OLYMPUS_SMOKE_UPDATE_HOOK = '1'
        [IO.File]::Delete($env:OLYMPUS_SMOKE_GLOBAL_MANIFEST)
        $preflightFailure = Invoke-OlympusFailure 'missing-installation-update-blocked' @('update') 3 'UPDATE_INSTALLATION_UNKNOWN'
        Assert 'UPDATE_PREFLIGHT_FAILURE_CONFIRMS_NO_CHANGE' ($preflightFailure -match 'Update did not start; no installation changes were made')
        [IO.File]::WriteAllBytes($env:OLYMPUS_SMOKE_GLOBAL_MANIFEST, $originalManifestBytes)

        $manifest = [IO.File]::ReadAllText($env:OLYMPUS_SMOKE_GLOBAL_MANIFEST) | ConvertFrom-Json -AsHashtable -Depth 20
        $manifest.installed_version = 'local'
        [IO.File]::WriteAllText($env:OLYMPUS_SMOKE_GLOBAL_MANIFEST,
            ($manifest | ConvertTo-Json -Depth 20) + "`n", $Utf8NoBom)
        [void](Invoke-OlympusFailure 'unknown-global-version-update-blocked' @('update') 3 'UPDATE_VERSION_UNKNOWN')
        [IO.File]::WriteAllBytes($env:OLYMPUS_SMOKE_GLOBAL_MANIFEST, $originalManifestBytes)

        $requestsBeforeNetworkFailure = @([IO.File]::ReadAllText($env:OLYMPUS_SMOKE_REQUEST_LOG) -split "`n" |
            Where-Object { $_ })
        Assert 'BLOCKED_LOCAL_VERSIONS_FAIL_BEFORE_METADATA' (@($requestsBeforeNetworkFailure | Where-Object { $_ -like 'metadata *' }).Count -eq 1)
        $env:OLYMPUS_SMOKE_METADATA_FAIL = '1'
        [void](Invoke-OlympusFailure 'metadata-network-failure-no-write' @('update') 3 'SMOKE_METADATA_UNAVAILABLE')
    } finally {
        [IO.File]::WriteAllBytes($env:OLYMPUS_SMOKE_GLOBAL_MANIFEST, $originalManifestBytes)
        [Environment]::SetEnvironmentVariable('PYTHONPATH', $oldPythonPath, 'Process')
        [Environment]::SetEnvironmentVariable('OLYMPUS_SMOKE_UPDATE_HOOK', $oldHook, 'Process')
        [Environment]::SetEnvironmentVariable('OLYMPUS_SMOKE_METADATA_FAIL', $null, 'Process')
    }
    Assert 'BLOCKED_UPDATES_DO_NOT_CHANGE_GLOBAL_FILES' (@(Compare-Object $globalBeforeNoOp (Get-TreeSnapshot $env:OPENCODE_CONFIG_DIR)).Count -eq 0)
    Assert 'BLOCKED_UPDATES_DO_NOT_CHANGE_UV_TOOL' ((Get-UvToolVersion) -ceq $toolVersionAfterUpgrade)
    $requestsAfterFailures = @([IO.File]::ReadAllText($env:OLYMPUS_SMOKE_REQUEST_LOG) -split "`n" | Where-Object { $_ })
    Assert 'NETWORK_FAILURE_ONLY_ADDS_METADATA_REQUEST' (@($requestsAfterFailures | Where-Object { $_ -like 'metadata *' }).Count -eq 2)
    Assert 'NETWORK_FAILURE_DOES_NOT_FETCH_ASSETS' (
        @($requestsAfterFailures | Where-Object { $_ -like 'installer *' }).Count -eq 1 -and
        @($requestsAfterFailures | Where-Object { $_ -like 'archive *' }).Count -eq 1 -and
        $requestsAfterFailures.Count -eq ($requestCountBeforeBlocked + 1)
    )

    $originalFixtureInstallerBytes = [IO.File]::ReadAllBytes($env:OLYMPUS_SMOKE_RELEASE_INSTALLER)
    $requestCountBeforeInstallerFailure = $requestsAfterFailures.Count
    try {
        $env:PYTHONPATH = $env:OLYMPUS_SMOKE_HOOK_DIR
        $env:OLYMPUS_SMOKE_UPDATE_HOOK = '1'
        $manifest = [IO.File]::ReadAllText($env:OLYMPUS_SMOKE_GLOBAL_MANIFEST) | ConvertFrom-Json -AsHashtable -Depth 20
        $manifest.installed_version = $env:OLYMPUS_SMOKE_SOURCE_VERSION
        [IO.File]::WriteAllText($env:OLYMPUS_SMOKE_GLOBAL_MANIFEST,
            ($manifest | ConvertTo-Json -Depth 20) + "`n", $Utf8NoBom)
        $installerText = [Text.Encoding]::UTF8.GetString($originalFixtureInstallerBytes)
        $installerEntry = [regex]::Match($installerText, '(?m)^try \{')
        if (-not $installerEntry.Success) { throw 'FIXTURE_INSTALLER_ENTRYPOINT_ANCHOR_MISSING' }
        $installerNewline = if ($installerText.Contains("`r`n")) { "`r`n" } else { "`n" }
        $failingInstaller = $installerText.Insert($installerEntry.Index, 'exit 23' + $installerNewline)
        [IO.File]::WriteAllText($env:OLYMPUS_SMOKE_RELEASE_INSTALLER, $failingInstaller, $Utf8NoBom)
        [void](Invoke-OlympusFailure 'installer-failure-exit-23-preserved' @('update') 23 'Effects may be partial')
        [IO.File]::WriteAllText($env:OLYMPUS_SMOKE_RELEASE_INSTALLER, $failingInstaller.Replace('exit 23', 'exit 3'), $Utf8NoBom)
        $nativeExit3 = Invoke-OlympusFailure 'installer-failure-exit-3-preserved' @('update') 3 'Effects may be partial'
        Assert 'NATIVE_EXIT_3_IS_NOT_PREFLIGHT_FAILURE' (
            $nativeExit3 -notmatch 'Update did not start; no installation changes were made' -and
            $nativeExit3 -match 'Effects may be partial'
        )
    } finally {
        [IO.File]::WriteAllBytes($env:OLYMPUS_SMOKE_GLOBAL_MANIFEST, $originalManifestBytes)
        [IO.File]::WriteAllBytes($env:OLYMPUS_SMOKE_RELEASE_INSTALLER, $originalFixtureInstallerBytes)
        [Environment]::SetEnvironmentVariable('PYTHONPATH', $oldPythonPath, 'Process')
        [Environment]::SetEnvironmentVariable('OLYMPUS_SMOKE_UPDATE_HOOK', $oldHook, 'Process')
    }
    Assert 'INSTALLER_FAILURE_DOES_NOT_CHANGE_GLOBAL_FILES' (@(Compare-Object $globalBeforeNoOp (Get-TreeSnapshot $env:OPENCODE_CONFIG_DIR)).Count -eq 0)
    Assert 'INSTALLER_FAILURE_DOES_NOT_CHANGE_UV_TOOL' ((Get-UvToolVersion) -ceq $toolVersionAfterUpgrade)
    $requestsAfterInstallerFailure = @([IO.File]::ReadAllText($env:OLYMPUS_SMOKE_REQUEST_LOG) -split "`n" | Where-Object { $_ })
    Assert 'INSTALLER_FAILURE_IS_FIXTURED_WITHOUT_ARCHIVE' (
        @($requestsAfterInstallerFailure | Where-Object { $_ -like 'installer *' }).Count -eq 3 -and
        @($requestsAfterInstallerFailure | Where-Object { $_ -like 'version *' }).Count -eq 3 -and
        @($requestsAfterInstallerFailure | Where-Object { $_ -like 'archive *' }).Count -eq 1 -and
        $requestsAfterInstallerFailure.Count -eq ($requestCountBeforeInstallerFailure + 6)
    )

    $globalAgent = Join-Path $env:OPENCODE_CONFIG_DIR 'agents/kael.md'
    $missingGlobalAgent = Join-Path $env:OPENCODE_CONFIG_DIR 'agents/nox.md'
    $expectedGlobalNox = [IO.File]::ReadAllText($missingGlobalAgent)
    [IO.File]::AppendAllText($globalAgent, "`n# fixture-only managed drift`n", $Utf8NoBom)
    [IO.File]::Delete($missingGlobalAgent)
    $manifest = [IO.File]::ReadAllText($env:OLYMPUS_SMOKE_GLOBAL_MANIFEST) |
        ConvertFrom-Json -AsHashtable -Depth 20
    $manifest.installed_version = $env:OLYMPUS_SMOKE_SOURCE_VERSION
    [IO.File]::WriteAllText($env:OLYMPUS_SMOKE_GLOBAL_MANIFEST,
        ($manifest | ConvertTo-Json -Depth 20) + "`n", $Utf8NoBom)

    $globalBeforeForceChecks = @(Get-TreeSnapshot $env:OPENCODE_CONFIG_DIR)
    $nonForceGlobalRepair = Invoke-PowerShellResult @('-File',
        (Join-Path $env:OLYMPUS_SMOKE_SOURCE_ROOT 'scripts/global-install.ps1'),
        '-Harness','opencode','-SourceVersion',$env:OLYMPUS_SMOKE_RELEASE_VERSION,
        '-ProjectTarget',$env:OLYMPUS_SMOKE_OTHER_DIR,'-Update')
    Assert 'GLOBAL_NONFORCE_UPDATE_REFUSES_MANAGED_DRIFT' (
        $nonForceGlobalRepair.Code -ne 0 -and $nonForceGlobalRepair.Text -match 'GLOBAL_MANAGED_FILE_DRIFT' -and
        @(Compare-Object $globalBeforeForceChecks (Get-TreeSnapshot $env:OPENCODE_CONFIG_DIR)).Count -eq 0
    ) $nonForceGlobalRepair.Text

    $userConfigBeforeForce = [IO.File]::ReadAllBytes($env:OLYMPUS_SMOKE_OPENCODE_CONFIG)
    $globalMarkerBeforeForce = [IO.File]::ReadAllBytes($env:OLYMPUS_SMOKE_GLOBAL_MARKER)
    $env:OLYMPUS_SMOKE_LAUNCHER = Join-Path $env:OLYMPUS_SMOKE_SOURCE_ROOT 'scripts/launch-latest.ps1'
    $forceRepair = Invoke-PowerShellResult @('-File',$env:OLYMPUS_SMOKE_SCRIPT,
        '-MockLatest','-Action','install','-Update','-Force')
    Assert 'FORCE_UPDATE_SUCCEEDED_FROM_RECOGNIZED_SPLIT' (
        $forceRepair.Code -eq 0 -and $forceRepair.Text -match 'Updated to'
    ) $forceRepair.Text
    $forcedGlobalManifest = [IO.File]::ReadAllText($env:OLYMPUS_SMOKE_GLOBAL_MANIFEST) |
        ConvertFrom-Json -Depth 20
    Assert 'FORCE_REPAIRS_GLOBAL_VERSION_MARKER' (
        $forcedGlobalManifest.installed_version -ceq $env:OLYMPUS_SMOKE_RELEASE_VERSION
    ) ([string]$forcedGlobalManifest.installed_version)
    Assert 'FORCE_UPDATES_UV_TOOL_VERSION' (
        (Get-UvToolVersion) -ceq $env:OLYMPUS_SMOKE_RELEASE_VERSION
    ) ([string](Get-UvToolVersion))
    $globalAgentSource = $env:OLYMPUS_SMOKE_EXPECTED_GLOBAL_AGENT
    $installedAgentHash = (Get-FileHash -LiteralPath $globalAgent -Algorithm SHA256).Hash
    $expectedAgentHash = (Get-FileHash -LiteralPath $globalAgentSource -Algorithm SHA256).Hash
    $forceRepairAgentEvidence = "renderer_sha256=$expectedAgentHash; installed_sha256=$installedAgentHash"
    Assert 'FORCE_REPAIRS_CHANGED_GLOBAL_AGENT' (
        [Convert]::ToBase64String([IO.File]::ReadAllBytes($globalAgent)) -ceq
            [Convert]::ToBase64String([IO.File]::ReadAllBytes($globalAgentSource))
    ) $forceRepairAgentEvidence
    Write-Output "FORCE_REPAIR_GLOBAL_AGENT_COMPARE: $forceRepairAgentEvidence"
    Assert 'FORCE_RESTORES_MISSING_GLOBAL_AGENT' (
        [IO.File]::ReadAllText($missingGlobalAgent) -ceq $expectedGlobalNox
    )
    Assert 'FORCE_PRESERVES_USER_GLOBAL_FILES' (
        [Convert]::ToBase64String($userConfigBeforeForce) -ceq
            [Convert]::ToBase64String([IO.File]::ReadAllBytes($env:OLYMPUS_SMOKE_OPENCODE_CONFIG)) -and
        [Convert]::ToBase64String($globalMarkerBeforeForce) -ceq
            [Convert]::ToBase64String([IO.File]::ReadAllBytes($env:OLYMPUS_SMOKE_GLOBAL_MARKER))
    )
    $originalFixtureMetadataBytes = [IO.File]::ReadAllBytes($env:OLYMPUS_SMOKE_METADATA_FIXTURE)
    try {
        $lowerRelease = [IO.File]::ReadAllText($env:OLYMPUS_SMOKE_METADATA_FIXTURE) |
            ConvertFrom-Json -AsHashtable -Depth 10
        $lowerRelease.tag_name = $env:OLYMPUS_SMOKE_SOURCE_VERSION
        [IO.File]::WriteAllText($env:OLYMPUS_SMOKE_METADATA_FIXTURE,
            ($lowerRelease | ConvertTo-Json -Depth 10), $Utf8NoBom)
        $requestsBeforeDowngradeBlock = @([IO.File]::ReadAllText($env:OLYMPUS_SMOKE_REQUEST_LOG) -split "`n" |
            Where-Object { $_ })
        $downgradeBlocked = Invoke-PowerShellResult @('-File',$env:OLYMPUS_SMOKE_SCRIPT,
            '-MockLatest','-Action','install','-Update','-Force')
        $requestsAfterDowngradeBlock = @([IO.File]::ReadAllText($env:OLYMPUS_SMOKE_REQUEST_LOG) -split "`n" |
            Where-Object { $_ })
        Assert 'FORCE_REJECTS_RELEASE_BELOW_EITHER_INSTALLED_IDENTITY' (
            $downgradeBlocked.Code -ne 0 -and $downgradeBlocked.Text -match 'UPDATE_DOWNGRADE_BLOCKED' -and
            @($requestsAfterDowngradeBlock | Where-Object { $_ -like 'installer *' }).Count -eq
                @($requestsBeforeDowngradeBlock | Where-Object { $_ -like 'installer *' }).Count -and
            @($requestsAfterDowngradeBlock | Where-Object { $_ -like 'archive *' }).Count -eq
                @($requestsBeforeDowngradeBlock | Where-Object { $_ -like 'archive *' }).Count
        ) $downgradeBlocked.Text
    } finally {
        [IO.File]::WriteAllBytes($env:OLYMPUS_SMOKE_METADATA_FIXTURE, $originalFixtureMetadataBytes)
    }
    [Environment]::SetEnvironmentVariable('OLYMPUS_SMOKE_LAUNCHER', $null, 'Process')
    try {
        $env:PYTHONPATH = $env:OLYMPUS_SMOKE_HOOK_DIR
        $env:OLYMPUS_SMOKE_UPDATE_HOOK = '1'
        [void](Invoke-Olympus 'uninstall' @('uninstall', '--execute') 'REMOVED_MANAGED_RESOURCES_ONLY')
    } finally {
        [Environment]::SetEnvironmentVariable('PYTHONPATH', $oldPythonPath, 'Process')
        [Environment]::SetEnvironmentVariable('OLYMPUS_SMOKE_UPDATE_HOOK', $oldHook, 'Process')
    }
    Assert 'USER_OPENCODE_CONFIG_PRESERVED' (Test-Path -LiteralPath $env:OLYMPUS_SMOKE_OPENCODE_CONFIG -PathType Leaf)
    Assert 'USER_GLOBAL_FILE_PRESERVED' (Test-Path -LiteralPath $env:OLYMPUS_SMOKE_GLOBAL_MARKER -PathType Leaf)
    Assert 'GLOBAL_MANIFEST_UNINSTALLED' (-not (Test-Path -LiteralPath $env:OLYMPUS_SMOKE_GLOBAL_MANIFEST))
    Assert 'UV_TOOL_PRESERVED_AFTER_RESOURCE_UNINSTALL' (
        (Get-UvToolVersion) -ceq $env:OLYMPUS_SMOKE_RELEASE_VERSION
    ) ([string](Get-UvToolVersion))
    Write-Output 'INSTALLED_CLI_LIFECYCLE: PASS'
    exit 0
}

$source = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$pythonCommand = (Get-Command python.exe -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
$pythonPath = & $pythonCommand -B -c 'import sys; print(sys.executable)'
if ($LASTEXITCODE -ne 0 -or -not $pythonPath) { throw 'PYTHON_UNQUALIFIED: Cannot resolve the active Python executable.' }
$python = [IO.Path]::GetFullPath(($pythonPath | Select-Object -Last 1).ToString().Trim())
if ($python -match '(?i)[\\/]WindowsApps[\\/]') {
    $pythonLauncher = Get-Command py -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($null -eq $pythonLauncher) { throw 'PYTHON_UNQUALIFIED: WindowsApps Python requires the Python launcher.' }
    $pythonPath = & $pythonLauncher.Source -c 'import sys; print(sys.executable)'
    if ($LASTEXITCODE -ne 0 -or -not $pythonPath) { throw 'PYTHON_UNQUALIFIED: Python launcher did not resolve an interpreter.' }
    $python = [IO.Path]::GetFullPath(($pythonPath | Select-Object -Last 1).ToString().Trim())
    if ($python -match '(?i)[\\/]WindowsApps[\\/]') { throw 'PYTHON_UNQUALIFIED: Python launcher resolved another WindowsApps alias.' }
}
$git = (Get-Command git.exe -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) { throw 'PLATFORM_UNQUALIFIED: This smoke requires Windows.' }
$powerShellVersion = & $script:Pwsh -NoProfile -Command '$PSVersionTable.PSVersion.Major'
if ($LASTEXITCODE -ne 0 -or [int]($powerShellVersion | Select-Object -Last 1) -lt 7) {
    throw 'POWERSHELL_UNQUALIFIED: PowerShell 7 is required.'
}

$identityText = [IO.File]::ReadAllText((Join-Path $source 'install.ps1'))
$sourceVersion = [IO.File]::ReadAllText((Join-Path $source '.project-version')).TrimEnd([char[]]@([char]13, [char]10))
$defaultVersion = [regex]::Match($identityText, '(?m)^\s*\[string\]\$Version\s*=\s*''(?<version>[^'']*)''')
$releaseVersionMatch = [regex]::Match($identityText, '(?m)^\s*\$ReleaseVersion\s*=\s*''(?<version>[^'']+)''')
if (-not $defaultVersion.Success -or
    $sourceVersion -notmatch '^v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)$' -or
    (-not [string]::IsNullOrEmpty($defaultVersion.Groups['version'].Value) -and
        $defaultVersion.Groups['version'].Value -cne $sourceVersion) -or
    ($releaseVersionMatch.Success -and $releaseVersionMatch.Groups['version'].Value -cne $sourceVersion)) {
    throw 'SOURCE_VERSION_INVALID: Canonical version and installer markers disagree.'
}
$stableVersion = [regex]::Match($sourceVersion, '^v(?<major>0|[1-9][0-9]*)\.(?<minor>0|[1-9][0-9]*)\.(?<patch>0|[1-9][0-9]*)$')
if (-not $stableVersion.Success) { throw "SOURCE_VERSION_UNSUPPORTED: $sourceVersion" }
$nextVersion = 'v{0}.{1}.{2}' -f $stableVersion.Groups['major'].Value, $stableVersion.Groups['minor'].Value,
    ([long]$stableVersion.Groups['patch'].Value + 1)

$launcherPath = Join-Path $source 'scripts/launch-latest.ps1'
$launcherText = [IO.File]::ReadAllText($launcherPath)
$apiRepo = [regex]::Match($launcherText, 'https://api\.github\.com/repos/(?<repo>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/releases/latest')
$rawRepo = [regex]::Match($launcherText, 'https://raw\.githubusercontent\.com/(?<repo>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/\$tag/install\.ps1')
if (-not $apiRepo.Success -or -not $rawRepo.Success -or $apiRepo.Groups['repo'].Value -cne $rawRepo.Groups['repo'].Value) {
    throw 'RELEASE_ENDPOINT_INVALID: Cannot derive matching metadata and installer fixture endpoints.'
}
$repository = $apiRepo.Groups['repo'].Value

$tempRoot = if ($env:TEMP) { [IO.Path]::GetFullPath($env:TEMP) } else { [IO.Path]::GetFullPath([IO.Path]::GetTempPath()) }
$fixtureParent = Join-Path $tempRoot 'olympus-cli-smoke'
$run = Join-Path $fixtureParent ('run-' + [guid]::NewGuid().ToString('N'))
$runCreated = $false
$environmentNames = @(
    'APPDATA', 'LOCALAPPDATA', 'USERPROFILE', 'HOME', 'TEMP', 'TMP', 'TMPDIR',
    'OPENCODE_CONFIG_DIR', 'OLYMPUS_CONFIG_HOME',
    'OLYMPUS_CONFIG_FILE', 'PYTHONDONTWRITEBYTECODE',
    'OLYMPUS_SMOKE_RELEASE_VERSION', 'OLYMPUS_SMOKE_RELEASE_INSTALLER',
    'OLYMPUS_SMOKE_RELEASE_ARCHIVE', 'OLYMPUS_SMOKE_SOURCE_ROOT', 'OLYMPUS_SMOKE_METADATA_FIXTURE', 'OLYMPUS_SMOKE_REQUEST_LOG',
    'OLYMPUS_SMOKE_METADATA_URI', 'OLYMPUS_SMOKE_METADATA_TAG_URI', 'OLYMPUS_SMOKE_RAW_BASE',
    'OLYMPUS_SMOKE_ARCHIVE_URI', 'OLYMPUS_SMOKE_PWSH',
    'OLYMPUS_SMOKE_HTTP_FIXTURE', 'OLYMPUS_SMOKE_HTTP_BASE', 'OLYMPUS_SMOKE_HTTP_TRACE', 'OLYMPUS_SMOKE_HTTP_CLI',
    'OLYMPUS_SMOKE_PYTHON_LATEST_FIXTURE', 'OLYMPUS_SMOKE_PYTHON_LATEST_LOG', 'OLYMPUS_SMOKE_FIXTURE_ROOT',
    'OLYMPUS_SMOKE_METADATA_FAIL', 'OLYMPUS_SMOKE_SOURCE_VERSION',
    'OLYMPUS_UPDATE_COMPACT', 'OLYMPUS_UPDATE_RESOURCES_ONLY',
    'OLYMPUS_SMOKE_SCRIPT', 'OLYMPUS_SMOKE_HOOK_DIR', 'OLYMPUS_SMOKE_OTHER_DIR', 'OLYMPUS_SMOKE_LAUNCHER_PATH',
    'OLYMPUS_SMOKE_EXPECTED_GLOBAL_AGENT',
    'OLYMPUS_SMOKE_OPENCODE_CONFIG', 'OLYMPUS_SMOKE_GLOBAL_MARKER',
    'OLYMPUS_SMOKE_GLOBAL_MANIFEST', 'OLYMPUS_SMOKE_USER_CONFIG',
    'UV_TOOL_DIR', 'UV_TOOL_BIN_DIR', 'UV_CACHE_DIR', 'UV_PYTHON', 'UV_NO_CONFIG',
    'UV_NO_PROGRESS', 'XDG_CONFIG_HOME'
)
$originalEnvironment = @{}
foreach ($name in $environmentNames) { $originalEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }
$httpFixtureEnabled = $originalEnvironment['OLYMPUS_SMOKE_HTTP_FIXTURE'] -ceq '1'
$httpFixtureProcess = $null
$httpFixtureStderrTask = $null
$httpFixtureStopped = $true
$httpTracePath = Join-Path $run 'http-fixture-trace.log'
$httpStopPath = Join-Path $run 'http-fixture.stop'
$originalProcessPath = $env:PATH
$originalUserPath = [Environment]::GetEnvironmentVariable('Path', 'User')

try {
    foreach ($name in @('OLYMPUS_SMOKE_HTTP_BASE', 'OLYMPUS_SMOKE_HTTP_TRACE', 'OLYMPUS_SMOKE_HTTP_CLI')) {
        [Environment]::SetEnvironmentVariable($name, $null, 'Process')
    }
    if (-not (Test-Path -LiteralPath $fixtureParent -PathType Container)) {
        [IO.Directory]::CreateDirectory($fixtureParent) | Out-Null
    }
    [IO.Directory]::CreateDirectory($run) | Out-Null
    $runCreated = $true

    $appData = Join-Path $run 'appdata'
    $localAppData = Join-Path $run 'localappdata'
    $profile = Join-Path $run 'profile'
    $opencodeRoot = Join-Path $run 'opencode-global'
    $otherDirectory = Join-Path $run 'other-folder'
    $tempDirectory = Join-Path $run 'temp'
    $uvRoot = Join-Path $run 'uv'
    $uvToolDir = Join-Path $uvRoot 'tools'
    $uvToolBinDir = Join-Path $uvRoot 'bin'
    $uvCacheDir = Join-Path $uvRoot 'cache'
    $cliSource = Join-Path $run 'cli-package-source'
    $releaseSource = Join-Path $run ("OpenCode-OlympusAgents-$nextVersion")
    $releaseArchive = Join-Path $run ("release-$nextVersion.zip")
    $metadataFixture = Join-Path $run 'release-metadata.json'
    $requestLog = Join-Path $run 'requests.log'
    $pythonLatestLog = Join-Path $run 'python-latest-requests.log'
    $hookDirectory = Join-Path $run 'python-hook'
    $opencodeConfig = Join-Path $opencodeRoot 'opencode.jsonc'
    $globalMarker = Join-Path $opencodeRoot 'user-owned.txt'
    $manifest = Join-Path $opencodeRoot 'olympus/orchestrator-install.json'
    $userConfig = Join-Path $appData 'Olympus/config.json'

    foreach ($directory in @($appData, $localAppData, $profile, $opencodeRoot, $otherDirectory,
            $tempDirectory, $hookDirectory)) {
        [IO.Directory]::CreateDirectory($directory) | Out-Null
    }
    foreach ($directory in @($uvToolDir, $uvToolBinDir, $uvCacheDir)) {
        [IO.Directory]::CreateDirectory($directory) | Out-Null
    }

    $wrapperFixture = Join-Path $run 'checkout-wrapper'
    $wrapperScripts = Join-Path $wrapperFixture 'scripts'
    $versionedScripts = Join-Path $wrapperFixture 'versions/v0.15.0/scripts'
    foreach ($directory in @($wrapperScripts, $versionedScripts)) {
        [IO.Directory]::CreateDirectory($directory) | Out-Null
    }
    Copy-Item -LiteralPath (Join-Path $source 'scripts/olympus.cmd') `
        -Destination (Join-Path $wrapperScripts 'olympus.cmd')
    [IO.File]::WriteAllText(
        (Join-Path $wrapperScripts 'olympus_cli.py'), "print('checkout-source')`n", $Utf8NoBom
    )
    [IO.File]::WriteAllText(
        (Join-Path $versionedScripts 'olympus_cli.py'), "print('pointer-release')`n", $Utf8NoBom
    )
    [IO.File]::WriteAllText((Join-Path $wrapperFixture 'current.txt'), "v0.15.0`n", $Utf8NoBom)
    $previousOlympusPython = [Environment]::GetEnvironmentVariable('OLYMPUS_PYTHON', 'Process')
    try {
        [Environment]::SetEnvironmentVariable('OLYMPUS_PYTHON', $python, 'Process')
        $wrapperOutput = (& (Join-Path $wrapperScripts 'olympus.cmd') 2>&1 | Out-String)
        $wrapperExitCode = $LASTEXITCODE
    } finally {
        [Environment]::SetEnvironmentVariable('OLYMPUS_PYTHON', $previousOlympusPython, 'Process')
    }
    Assert 'CHECKOUT_WRAPPER_IGNORES_CURRENT_POINTER' (
        $wrapperExitCode -eq 0 -and $wrapperOutput.Trim() -ceq 'checkout-source'
    ) $wrapperOutput

    $legacyIdentityFixture = Join-Path $run 'legacy-identity'
    [IO.Directory]::CreateDirectory($legacyIdentityFixture) | Out-Null
    [IO.File]::WriteAllText(
        (Join-Path $legacyIdentityFixture 'install.ps1'),
        "[string]`$Version = 'v0.15.0'`n`$ReleaseVersion = 'v0.15.0'`n",
        $Utf8NoBom
    )
    $legacyIdentityResult = Invoke-PowerShellResult @(
        '-File', (Join-Path $source 'install.ps1'), '-Version', 'v0.15.0',
        '-SourceRoot', $legacyIdentityFixture, '-DryRun'
    )
    Assert 'LEGACY_INSTALLER_MARKERS_CANNOT_REPLACE_PROJECT_VERSION' (
        $legacyIdentityResult.Code -ne 0 -and
        $legacyIdentityResult.Text -match 'Canonical \.project-version is required'
    ) $legacyIdentityResult.Text

    $env:APPDATA = $appData
    $env:LOCALAPPDATA = $localAppData
    $env:USERPROFILE = $profile
    $env:HOME = $profile
    $env:TEMP = $tempDirectory
    $env:TMP = $tempDirectory
    $env:TMPDIR = $tempDirectory
    $env:OPENCODE_CONFIG_DIR = $opencodeRoot
    $env:UV_TOOL_DIR = $uvToolDir
    $env:UV_TOOL_BIN_DIR = $uvToolBinDir
    $env:UV_CACHE_DIR = $uvCacheDir
    $env:UV_PYTHON = [IO.Path]::GetFullPath($python)
    $env:UV_NO_CONFIG = '1'
    $env:UV_NO_PROGRESS = '1'
    $env:XDG_CONFIG_HOME = Join-Path $run 'xdg'
    $env:PYTHONDONTWRITEBYTECODE = '1'
    foreach ($name in @('OLYMPUS_CONFIG_HOME', 'OLYMPUS_CONFIG_FILE')) {
        [Environment]::SetEnvironmentVariable($name, $null, 'Process')
    }
    foreach ($name in @('OLYMPUS_UPDATE_COMPACT', 'OLYMPUS_UPDATE_RESOURCES_ONLY')) {
        [Environment]::SetEnvironmentVariable($name, $null, 'Process')
    }
    $env:OLYMPUS_CONFIG_FILE = $userConfig

    $userOpenCodeConfig = '{"user_owned":true,"permissions":[{"action":"external_directory","resource":"*","effect":"ask"},{"action":"external_directory","resource":"C:/fixture/prohibited/*","effect":"deny"}]}' + "`n"
    [IO.File]::WriteAllText($opencodeConfig, $userOpenCodeConfig, $Utf8NoBom)
    $savedOpenCodeConfig = [IO.File]::ReadAllBytes($opencodeConfig)

    Copy-SmokePackageSource $source $cliSource
    Copy-SmokePackageSource $source $releaseSource

    $fixtureInstallerPath = Join-Path $releaseSource 'install.ps1'
    [IO.File]::WriteAllText(
        (Join-Path $releaseSource '.project-version'), $nextVersion + "`n", [Text.Encoding]::ASCII
    )
    $fixtureInstaller = [IO.File]::ReadAllText($fixtureInstallerPath)
    $fixtureDefault = [regex]::Match(
        $fixtureInstaller, '(?m)^\s*\[string\]\$Version\s*=\s*''(?<version>[^'']*)'''
    )
    $fixtureLegacyRelease = [regex]::Match(
        $fixtureInstaller, '(?m)^\s*\$ReleaseVersion\s*=\s*''(?<version>[^'']+)'''
    )
    if (-not $fixtureDefault.Success -or
        (-not [string]::IsNullOrEmpty($fixtureDefault.Groups['version'].Value) -and
            $fixtureDefault.Groups['version'].Value -cne $nextVersion) -or
        ($fixtureLegacyRelease.Success -and
            $fixtureLegacyRelease.Groups['version'].Value -cne $nextVersion)) {
        throw 'FIXTURE_VERSION_PATCH_FAILED: Current installer markers contradict the canonical fixture version.'
    }

    $newline = if ($fixtureInstaller.Contains("`r`n")) { "`r`n" } else { "`n" }
    $platformAnchor = '    if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT)'
    $platformPosition = $fixtureInstaller.IndexOf($platformAnchor, [StringComparison]::Ordinal)
    if ($platformPosition -lt 0) { throw 'FIXTURE_SOURCE_ARCHIVE_MOCK_ANCHOR_MISSING' }
    $tryPosition = $fixtureInstaller.LastIndexOf('try {', $platformPosition, [StringComparison]::Ordinal)
    if ($tryPosition -lt 0) { throw 'FIXTURE_SOURCE_ARCHIVE_MOCK_SCOPE_MISSING' }
    $archiveMock = @'
    function global:Invoke-RestMethod {
        [CmdletBinding()]
        param([string]$Uri, [hashtable]$Headers)
        throw "Unexpected installer metadata transport blocked: Invoke-RestMethod $Uri"
    }

    function global:Invoke-WebRequest {
        [CmdletBinding()]
        param([string]$Uri, [string]$OutFile, [hashtable]$Headers)
        if ($Uri -ceq $env:OLYMPUS_SMOKE_METADATA_TAG_URI) {
            [IO.File]::AppendAllText($env:OLYMPUS_SMOKE_REQUEST_LOG,
                "auth $Uri`n", [Text.UTF8Encoding]::new($false))
            if ($env:OLYMPUS_SMOKE_HTTP_FIXTURE -eq '1') {
                $base = [string]$env:OLYMPUS_SMOKE_HTTP_BASE
                if ($base -notmatch '\Ahttp://127\.0\.0\.1:[1-9][0-9]*\z') {
                    throw 'SMOKE_LOOPBACK_FIXTURE_NOT_READY: Installer metadata has no owned loopback endpoint.'
                }
                $route = '/api/releases/tags/' + $env:OLYMPUS_SMOKE_RELEASE_VERSION
                $fixtureUri = $base + $route
                $root = [IO.Path]::GetFullPath($env:OLYMPUS_SMOKE_FIXTURE_ROOT).TrimEnd('\','/')
                $trace = [IO.Path]::GetFullPath($env:OLYMPUS_SMOKE_HTTP_TRACE)
                if (-not $trace.StartsWith(
                        $root + [IO.Path]::DirectorySeparatorChar,
                        [StringComparison]::OrdinalIgnoreCase)) {
                    throw 'SMOKE_LOOPBACK_TRACE_ESCAPES_FIXTURE: Installer trace must remain inside the unique smoke run.'
                }
                $request = @{
                    Uri = $fixtureUri
                    Headers = $Headers
                    NoProxy = $true
                    SkipHttpErrorCheck = $true
                    ConnectionTimeoutSeconds = 5
                    OperationTimeoutSeconds = 10
                    MaximumRedirection = 0
                    ErrorAction = 'Stop'
                }
                $logicalCli = if ($env:OLYMPUS_SMOKE_HTTP_CLI) {
                    $env:OLYMPUS_SMOKE_HTTP_CLI
                } else { 'smoke-installer' }
                try {
                    $response = Microsoft.PowerShell.Utility\Invoke-WebRequest @request
                } catch {
                    [IO.File]::AppendAllText($trace,
                        "response fixture_id=oa284-stable-update-v1 transport=loopback-http logical_cli=`"$logicalCli`" caller=Invoke-WebRequest upstream_uri=$Uri fixture_uri=$fixtureUri status_code=unavailable error=$($_.Exception.GetType().Name)`n",
                        [Text.UTF8Encoding]::new($false))
                    throw "SMOKE_LOOPBACK_REQUEST_FAILED: Invoke-WebRequest $Uri via $fixtureUri"
                }
                $status = [int]$response.StatusCode
                $rawTimestampMatch = [regex]::Match(
                    [string]$response.Content, '"published_at"\s*:\s*"(?<value>[^"\\]*)"'
                )
                $rawTimestamp = if ($rawTimestampMatch.Success) {
                    $rawTimestampMatch.Groups['value'].Value
                } else { '<missing-or-escaped>' }
                [IO.File]::AppendAllText($trace,
                    "response fixture_id=oa284-stable-update-v1 transport=loopback-http logical_cli=`"$logicalCli`" caller=Invoke-WebRequest upstream_uri=$Uri fixture_uri=$fixtureUri status_code=$status published_at_raw=$rawTimestamp`n",
                    [Text.UTF8Encoding]::new($false))
                if ($status -ne 200) {
                    throw "SMOKE_LOOPBACK_STATUS_INVALID: Invoke-WebRequest $Uri via $fixtureUri returned $status."
                }
                return $response
            }
            $root = [IO.Path]::GetFullPath($env:OLYMPUS_SMOKE_FIXTURE_ROOT).TrimEnd('\','/')
            $fixture = [IO.Path]::GetFullPath($env:OLYMPUS_SMOKE_METADATA_FIXTURE)
            if (-not $fixture.StartsWith(
                    $root + [IO.Path]::DirectorySeparatorChar,
                    [StringComparison]::OrdinalIgnoreCase)) {
                throw 'SMOKE_METADATA_FIXTURE_ESCAPES_RUN: Installer metadata must remain inside the unique smoke run.'
            }
            return [pscustomobject]@{ Content = [IO.File]::ReadAllText($fixture) }
        }
        if ($Uri -cne $env:OLYMPUS_SMOKE_ARCHIVE_URI) {
            throw "Unexpected source archive request blocked: $Uri"
        }
        [IO.File]::AppendAllText($env:OLYMPUS_SMOKE_REQUEST_LOG,
            "archive $Uri`n", [Text.UTF8Encoding]::new($false))
        [IO.File]::Copy($env:OLYMPUS_SMOKE_RELEASE_ARCHIVE, $OutFile, $true)
}
'@
    $archiveMock = $archiveMock.Replace("`n", $newline) + $newline
    $fixtureInstaller = $fixtureInstaller.Insert($tryPosition, $archiveMock)

    [IO.File]::WriteAllText($fixtureInstallerPath, $fixtureInstaller, $Utf8NoBom)

    $expectedRenderRoot = Join-Path $run 'force-repair-expected-render'
    $expectedGlobalAgent = Join-Path $expectedRenderRoot '.opencode/agents/kael.md'
    $renderer = Join-Path $releaseSource 'scripts/render_harnesses.py'
    $renderOutput = (& $python -B $renderer render --harness opencode --root $releaseSource `
        --output-root $expectedRenderRoot 2>&1 | Out-String)
    $renderExitCode = $LASTEXITCODE
    Assert 'FORCE_REPAIR_EXPECTATION_RENDERED' (
        $renderExitCode -eq 0 -and $renderOutput -match 'HARNESS_RENDER: PASS \(opencode;' -and
        (Test-Path -LiteralPath $expectedGlobalAgent -PathType Leaf)
    ) $renderOutput

    # The installer installs renderer output, not CRLF checkout copies; package and archive must share those bytes.
    $releaseRenderOutput = (& $python -B $renderer render --harness opencode --root $releaseSource 2>&1 | Out-String)
    $releaseRenderExitCode = $LASTEXITCODE
    Assert 'FIXTURE_RELEASE_OUTPUTS_RENDERED_FROM_CANONICAL_SOURCE' (
        $releaseRenderExitCode -eq 0 -and
        $releaseRenderOutput -match 'HARNESS_RENDER: PASS \(opencode;' -and
        (Test-Path -LiteralPath (Join-Path $releaseSource '.opencode/agents/kael.md') -PathType Leaf)
    ) $releaseRenderOutput
    $releaseAtlasText = [IO.File]::ReadAllText(
        (Join-Path $releaseSource '.opencode/agents/atlas.md')
    )
    Assert 'FIXTURE_RELEASE_RENDERED_OUTPUT_HAS_LINE_BREAKS' (
        $releaseAtlasText.Contains("`n")
    )

    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::CreateFromDirectory(
        $releaseSource, $releaseArchive, [IO.Compression.CompressionLevel]::Optimal, $true
    )

$metadata = [ordered]@{
    id = 987654321
    immutable = $true
    draft = $false
    prerelease = $false
    tag_name = $nextVersion
    html_url = "https://github.com/$repository/releases/tag/$nextVersion"
    published_at = [DateTimeOffset]::UtcNow.AddMinutes(-1).ToString("yyyy-MM-dd'T'HH:mm:ss'Z'")
} | ConvertTo-Json -Depth 5
[IO.File]::WriteAllText($metadataFixture, $metadata, $Utf8NoBom)
[IO.File]::WriteAllText($requestLog, '', $Utf8NoBom)
[IO.File]::WriteAllText($pythonLatestLog, '', $Utf8NoBom)

    $pythonHook = @'
import os
import subprocess
import urllib.error
import urllib.request

_real_run = subprocess.run
_real_build_opener = urllib.request.build_opener
_latest_url = "https://api.github.com/repos/Edulynch/OpenCode-OlympusAgents/releases/latest"

class _FixtureResponse:
    def __init__(self, url, raw):
        self._url = url
        self._raw = raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def geturl(self):
        return self._url

    def getcode(self):
        return 200

    def read(self, size=-1):
        return self._raw if size < 0 else self._raw[:size]

class _LatestFixtureOpener:
    def open(self, request, timeout=None):
        url = getattr(request, "full_url", request)
        if url != _latest_url:
            raise urllib.error.URLError("Unexpected smoke Python request blocked: " + str(url))
        root = os.path.realpath(os.environ["OLYMPUS_SMOKE_FIXTURE_ROOT"])
        fixture = os.path.realpath(os.environ["OLYMPUS_SMOKE_METADATA_FIXTURE"])
        if os.path.normcase(os.path.commonpath((root, fixture))) != os.path.normcase(root):
            raise urllib.error.URLError("Smoke metadata fixture escaped its unique run directory")
        with open(fixture, "rb") as source:
            raw = source.read(1024 * 1024 + 1)
        with open(os.environ["OLYMPUS_SMOKE_PYTHON_LATEST_LOG"], "a", encoding="ascii") as log:
            log.write("python-latest " + url + "\n")
        if os.environ.get("OLYMPUS_SMOKE_METADATA_FAIL") == "1":
            raise urllib.error.URLError("SMOKE_METADATA_UNAVAILABLE")
        return _FixtureResponse(url, raw)

def _build_opener(*handlers):
    if os.environ.get("OLYMPUS_SMOKE_PYTHON_LATEST_FIXTURE") == "1":
        return _LatestFixtureOpener()
    return _real_build_opener(*handlers)

urllib.request.build_opener = _build_opener

def _run(command, *positional, **options):
    if os.environ.get("OLYMPUS_SMOKE_UPDATE_HOOK") == "1" and isinstance(command, (list, tuple)):
        try:
            index = command.index("-File")
            launcher = str(command[index + 1])
        except (ValueError, IndexError):
            launcher = ""
        if os.path.basename(launcher).lower() == "launch-latest.ps1":
            replacement = [
                os.environ["OLYMPUS_SMOKE_PWSH"], "-NoProfile", "-NonInteractive",
                "-File", os.environ["OLYMPUS_SMOKE_SCRIPT"], "-MockLatest",
                *[str(value) for value in command[index + 2:]],
            ]
            forwarded = dict(options)
            environment = dict(forwarded.get("env") or os.environ)
            environment["OLYMPUS_SMOKE_LAUNCHER"] = launcher
            forwarded["env"] = environment
            return _real_run(replacement, *positional, **forwarded)
    return _real_run(command, *positional, **options)

subprocess.run = _run
'@
    [IO.File]::WriteAllText((Join-Path $hookDirectory 'sitecustomize.py'), $pythonHook, $Utf8NoBom)

    $apiUri = "https://api.github.com/repos/$repository/releases/latest"
    $tagMetadataUri = "https://api.github.com/repos/$repository/releases/tags/$nextVersion"
    $rawBase = "https://raw.githubusercontent.com/$repository"
    $archiveUri = "https://github.com/$repository/archive/refs/tags/$nextVersion.zip"
    $env:OLYMPUS_SMOKE_RELEASE_VERSION = $nextVersion
    $env:OLYMPUS_SMOKE_SOURCE_VERSION = $sourceVersion
    $env:OLYMPUS_SMOKE_RELEASE_INSTALLER = $fixtureInstallerPath
    $env:OLYMPUS_SMOKE_RELEASE_ARCHIVE = $releaseArchive
    $env:OLYMPUS_SMOKE_SOURCE_ROOT = $releaseSource
    $env:OLYMPUS_SMOKE_EXPECTED_GLOBAL_AGENT = $expectedGlobalAgent
    $env:OLYMPUS_SMOKE_METADATA_FIXTURE = $metadataFixture
    $env:OLYMPUS_SMOKE_REQUEST_LOG = $requestLog
    $env:OLYMPUS_SMOKE_METADATA_URI = $apiUri
    $env:OLYMPUS_SMOKE_METADATA_TAG_URI = $tagMetadataUri
    $env:OLYMPUS_SMOKE_RAW_BASE = $rawBase
    $env:OLYMPUS_SMOKE_ARCHIVE_URI = $archiveUri
    $env:OLYMPUS_SMOKE_PWSH = $script:Pwsh
    $env:OLYMPUS_SMOKE_PYTHON_LATEST_FIXTURE = '1'
    $env:OLYMPUS_SMOKE_PYTHON_LATEST_LOG = $pythonLatestLog
    $env:OLYMPUS_SMOKE_FIXTURE_ROOT = $run
    $env:OLYMPUS_SMOKE_SCRIPT = [IO.Path]::GetFullPath($PSCommandPath)
    $env:OLYMPUS_SMOKE_HOOK_DIR = $hookDirectory
    $env:OLYMPUS_SMOKE_OTHER_DIR = $otherDirectory
    $env:OLYMPUS_SMOKE_OPENCODE_CONFIG = $opencodeConfig
    $env:OLYMPUS_SMOKE_GLOBAL_MARKER = $globalMarker
    $env:OLYMPUS_SMOKE_GLOBAL_MANIFEST = $manifest
    $env:OLYMPUS_SMOKE_USER_CONFIG = $userConfig

    [IO.Directory]::CreateDirectory((Split-Path -Parent $manifest)) | Out-Null
    [IO.File]::WriteAllText($globalMarker, 'unmanaged global file' + $newline, $Utf8NoBom)
    $globalInstall = Invoke-PowerShell @('-File', (Join-Path $source 'scripts/global-install.ps1'),
        '-Harness', 'opencode', '-SourceVersion', $sourceVersion, '-ProjectTarget', $otherDirectory)
    if ($globalInstall -notmatch ('OLYMPUS_GLOBAL_INSTALL: OPENCODE ' + [regex]::Escape($sourceVersion) + ' READY')) {
        throw "GLOBAL_INSTALL_ASSERTION_FAILED`n$globalInstall"
    }
    $initialManifest = [IO.File]::ReadAllText($manifest) | ConvertFrom-Json -AsHashtable -Depth 20
    $installedAtlasPath = Join-Path $opencodeRoot 'agents/atlas.md'
    $installedAtlasText = [Text.Encoding]::UTF8.GetString([IO.File]::ReadAllBytes($installedAtlasPath))
    $installedAtlasHash = (Get-FileHash -LiteralPath $installedAtlasPath -Algorithm SHA256).Hash.ToLowerInvariant()
    $atlasReceipt = @($initialManifest.managed_files | Where-Object { $_.path -ceq 'agents/atlas.md' })
    Assert 'GLOBAL_INSTALL_WRITES_RENDERER_LF_WITH_EXACT_RECEIPT' (
        $atlasReceipt.Count -eq 1 -and
        $installedAtlasText.Contains("`n") -and -not $installedAtlasText.Contains("`r") -and
        ([string]$atlasReceipt[0].sha256).ToLowerInvariant() -ceq $installedAtlasHash
    ) ("receipt_count=$($atlasReceipt.Count); receipt=$($atlasReceipt[0].sha256); installed=$installedAtlasHash")

    $cliInstall = Invoke-PowerShell @('-File', (Join-Path $source 'install.ps1'),
        '-Version', $sourceVersion, '-Scope', 'global', '-Harness', 'opencode', '-SourceRoot', $cliSource)
    if ($cliInstall -notmatch 'OLYMPUS_CLI: INSTALLED by uv') {
        throw "UV_TOOL_INSTALL_ASSERTION_FAILED`n$cliInstall"
    }
    Assert 'UV_TOOL_INSTALLED_IN_ISOLATED_DIR' ((Get-UvToolVersion) -ceq $sourceVersion)
    Assert 'PROJECT_DEADLINE_NOT_INSTALLED_GLOBALLY' (-not (Test-Path -LiteralPath (Join-Path $opencodeRoot 'scripts/olympus-shell-deadline/index.ts')))

    $processPathBeforeToolLookup = $env:PATH
    try {
        $env:PATH = $uvToolBinDir + [IO.Path]::PathSeparator + $processPathBeforeToolLookup
        $launcherCommand = Get-Command olympus -CommandType Application -ErrorAction Stop | Select-Object -First 1
        $launcherPath = [IO.Path]::GetFullPath($launcherCommand.Source)
        $toolBinPath = [IO.Path]::GetFullPath($uvToolBinDir).TrimEnd('\','/') + [IO.Path]::DirectorySeparatorChar
        if (-not $launcherPath.StartsWith($toolBinPath, [StringComparison]::OrdinalIgnoreCase)) {
            throw "UV_TOOL_LAUNCHER_ESCAPED_ISOLATION: $launcherPath"
        }
        $env:OLYMPUS_SMOKE_LAUNCHER_PATH = $launcherPath
    } finally { $env:PATH = $processPathBeforeToolLookup }

    $necessaryPath = @(
        $uvToolBinDir,
        (Split-Path -Parent $python),
        (Split-Path -Parent $script:Pwsh),
        (Split-Path -Parent $git),
        (Split-Path -Parent $script:Uv),
        (Join-Path $env:SystemRoot 'System32')
    ) | Select-Object -Unique
    $childPath = $necessaryPath -join ';'
    if ($httpFixtureEnabled) {
        $httpServerScript = Join-Path $run 'http-fixture-server.py'
        $httpServerSource = @'
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import sys

version, metadata_path, installer_path, version_path, stop_path = sys.argv[1:]
routes = {
    "/api/releases/latest": (Path(metadata_path), "application/json; charset=utf-8"),
    f"/api/releases/tags/{version}": (Path(metadata_path), "application/json; charset=utf-8"),
    f"/raw/{version}/install.ps1": (Path(installer_path), "text/plain; charset=utf-8"),
    f"/raw/{version}/.project-version": (Path(version_path), "text/plain; charset=utf-8"),
}

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        fixture = routes.get(self.path)
        if fixture is None:
            self.send_response(404)
            self.end_headers()
            return
        body = fixture[0].read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", fixture[1])
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass

server = HTTPServer(("127.0.0.1", 0), Handler)
server.timeout = 0.25
print(f"http://127.0.0.1:{server.server_port}", flush=True)
try:
    while not Path(stop_path).exists():
        server.handle_request()
finally:
    server.server_close()
'@
        [IO.File]::WriteAllText($httpServerScript, $httpServerSource, $Utf8NoBom)
        [IO.File]::WriteAllText($httpTracePath, '', $Utf8NoBom)
        $httpServerStart = [Diagnostics.ProcessStartInfo]::new([IO.Path]::GetFullPath($python))
        $httpServerStart.UseShellExecute = $false
        $httpServerStart.CreateNoWindow = $true
        $httpServerStart.RedirectStandardOutput = $true
        $httpServerStart.RedirectStandardError = $true
        foreach ($argument in @('-B', '-u', $httpServerScript, $nextVersion, $metadataFixture,
                $fixtureInstallerPath, (Join-Path $releaseSource '.project-version'), $httpStopPath)) {
            $httpServerStart.ArgumentList.Add($argument)
        }
        $httpFixtureProcess = [Diagnostics.Process]::new()
        $httpFixtureProcess.StartInfo = $httpServerStart
        if (-not $httpFixtureProcess.Start()) { throw 'SMOKE_HTTP_FIXTURE_START_FAILED' }
        $httpFixtureStderrTask = $httpFixtureProcess.StandardError.ReadToEndAsync()
        $httpReadyTask = $httpFixtureProcess.StandardOutput.ReadLineAsync()
        if (-not $httpReadyTask.Wait(10000)) { throw 'SMOKE_HTTP_FIXTURE_START_TIMEOUT' }
        $httpBase = $httpReadyTask.Result
        if ($httpBase -notmatch '\Ahttp://127\.0\.0\.1:[1-9][0-9]*\z') {
            $httpError = if ($httpFixtureStderrTask.IsCompleted) { $httpFixtureStderrTask.Result.Trim() } else { '' }
            throw "SMOKE_HTTP_FIXTURE_READY_INVALID: $httpError"
        }
        $env:OLYMPUS_SMOKE_HTTP_BASE = $httpBase
        $env:OLYMPUS_SMOKE_HTTP_TRACE = $httpTracePath
    }
    $start = [Diagnostics.ProcessStartInfo]::new([IO.Path]::GetFullPath($script:Pwsh))
    $start.UseShellExecute = $false
    $start.CreateNoWindow = $true
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    $start.WorkingDirectory = $otherDirectory
    $start.Environment.Clear()
    foreach ($key in @('SystemRoot', 'WINDIR', 'COMSPEC', 'PATHEXT', 'PSModulePath',
            'ProgramFiles', 'ProgramFiles(x86)', 'SystemDrive')) {
        $value = [Environment]::GetEnvironmentVariable($key, 'Process')
        if ($value) { $start.Environment[$key] = $value }
    }
    $start.Environment['PATH'] = $childPath
    $start.Environment['APPDATA'] = $appData
    $start.Environment['LOCALAPPDATA'] = $localAppData
    $start.Environment['USERPROFILE'] = $profile
    $start.Environment['HOME'] = $profile
    $start.Environment['TEMP'] = $tempDirectory
    $start.Environment['TMP'] = $tempDirectory
    $start.Environment['TMPDIR'] = $tempDirectory
    $start.Environment['OPENCODE_CONFIG_DIR'] = $opencodeRoot
    $start.Environment['PYTHONDONTWRITEBYTECODE'] = '1'
    $start.Environment['PYTHONPATH'] = $hookDirectory
    $start.Environment['OLYMPUS_PYTHON'] = [IO.Path]::GetFullPath($python)
    $start.Environment['UV_TOOL_DIR'] = $uvToolDir
    $start.Environment['UV_TOOL_BIN_DIR'] = $uvToolBinDir
    $start.Environment['UV_CACHE_DIR'] = $uvCacheDir
    $start.Environment['UV_PYTHON'] = [IO.Path]::GetFullPath($python)
    $start.Environment['UV_NO_CONFIG'] = '1'
    $start.Environment['UV_NO_PROGRESS'] = '1'
    foreach ($name in @('OLYMPUS_SMOKE_RELEASE_VERSION',
            'OLYMPUS_SMOKE_RELEASE_INSTALLER', 'OLYMPUS_SMOKE_RELEASE_ARCHIVE', 'OLYMPUS_SMOKE_SOURCE_ROOT', 'OLYMPUS_SMOKE_METADATA_FIXTURE',
            'OLYMPUS_SMOKE_REQUEST_LOG', 'OLYMPUS_SMOKE_METADATA_URI', 'OLYMPUS_SMOKE_METADATA_TAG_URI', 'OLYMPUS_SMOKE_RAW_BASE',
            'OLYMPUS_SMOKE_ARCHIVE_URI', 'OLYMPUS_SMOKE_PWSH', 'OLYMPUS_SMOKE_METADATA_FAIL',
            'OLYMPUS_SMOKE_HTTP_FIXTURE', 'OLYMPUS_SMOKE_HTTP_BASE', 'OLYMPUS_SMOKE_HTTP_TRACE', 'OLYMPUS_SMOKE_HTTP_CLI',
            'OLYMPUS_SMOKE_PYTHON_LATEST_FIXTURE', 'OLYMPUS_SMOKE_PYTHON_LATEST_LOG', 'OLYMPUS_SMOKE_FIXTURE_ROOT',
            'OLYMPUS_SMOKE_SOURCE_VERSION',
            'OLYMPUS_SMOKE_SCRIPT', 'OLYMPUS_SMOKE_HOOK_DIR', 'OLYMPUS_SMOKE_EXPECTED_GLOBAL_AGENT',
            'OLYMPUS_SMOKE_OTHER_DIR', 'OLYMPUS_SMOKE_LAUNCHER_PATH', 'OLYMPUS_SMOKE_OPENCODE_CONFIG',
            'OLYMPUS_SMOKE_GLOBAL_MARKER',
            'OLYMPUS_SMOKE_GLOBAL_MANIFEST', 'OLYMPUS_SMOKE_USER_CONFIG')) {
        $start.Environment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
    }
    foreach ($argument in @('-NoProfile', '-NonInteractive', '-File', [IO.Path]::GetFullPath($PSCommandPath), '-Child')) {
        $start.ArgumentList.Add($argument)
    }
    $childProcess = [Diagnostics.Process]::new()
    $childProcess.StartInfo = $start
    try {
        if (-not $childProcess.Start()) { throw 'CHILD_PROCESS_START_FAILED' }
        $stdout = $childProcess.StandardOutput.ReadToEndAsync()
        $stderr = $childProcess.StandardError.ReadToEndAsync()
        $childProcess.WaitForExit()
        Write-Output $stdout.GetAwaiter().GetResult()
        $childError = $stderr.GetAwaiter().GetResult()
        if ($childError) { Write-Output $childError }
        $childExitCode = $childProcess.ExitCode
        $httpTraceFailure = $null
        if ($httpFixtureEnabled) {
            $httpTraceText = if (Test-Path -LiteralPath $httpTracePath -PathType Leaf) {
                [IO.File]::ReadAllText($httpTracePath)
            } else { '' }
            $expectedTimestampMatch = [regex]::Match(
                $metadata, '"published_at"\s*:\s*"(?<value>[^"\\]*)"'
            )
            if (-not $expectedTimestampMatch.Success) { throw 'SMOKE_METADATA_TIMESTAMP_FIXTURE_INVALID' }
            $expectedPublishedAtRaw = $expectedTimestampMatch.Groups['value'].Value
            $expectedResponses = @(
                "fixture_id=oa284-stable-update-v1 transport=loopback-http logical_cli=`"olympus update`" caller=Invoke-RestMethod upstream_uri=$apiUri fixture_uri=$httpBase/api/releases/latest status_code=200",
                "fixture_id=oa284-stable-update-v1 transport=loopback-http logical_cli=`"olympus update`" caller=Invoke-WebRequest upstream_uri=$rawBase/$nextVersion/install.ps1 fixture_uri=$httpBase/raw/$nextVersion/install.ps1 status_code=200",
                "fixture_id=oa284-stable-update-v1 transport=loopback-http logical_cli=`"olympus update`" caller=Invoke-WebRequest upstream_uri=$rawBase/$nextVersion/.project-version fixture_uri=$httpBase/raw/$nextVersion/.project-version status_code=200",
                "fixture_id=oa284-stable-update-v1 transport=loopback-http logical_cli=`"olympus update`" caller=Invoke-WebRequest upstream_uri=$tagMetadataUri fixture_uri=$httpBase/api/releases/tags/$nextVersion status_code=200 published_at_raw=$expectedPublishedAtRaw"
            )
            $traceHasJourney = @($expectedResponses | Where-Object {
                $httpTraceText -match [regex]::Escape("response $_")
            }).Count -eq $expectedResponses.Count
            try {
                Assert 'HTTP_FIXTURE_REQUIRED_JOURNEY_TRACED' $traceHasJourney
            } catch {
                $httpTraceFailure = $_.Exception.Message
            }
        }
        if ($childExitCode -ne 0) {
            if ($httpTraceFailure) {
                throw "CHILD_SMOKE_FAILED: exit=$childExitCode; $httpTraceFailure"
            }
            throw "CHILD_SMOKE_FAILED: exit=$childExitCode"
        }
        if ($httpTraceFailure) { throw $httpTraceFailure }
    } finally { $childProcess.Dispose() }

    $requests = [IO.File]::ReadAllText($requestLog)
    $requestLines = @($requests -split "`n" | Where-Object { $_ })
    Assert 'MOCKED_STABLE_RELEASE_METADATA' ($requests -match ('(?m)^metadata ' + [regex]::Escape($apiUri) + '$'))
    Assert 'MOCKED_INSTALLER_RELEASE_METADATA' ($requests -match ('(?m)^auth ' + [regex]::Escape($tagMetadataUri) + '$'))
    Assert 'MOCKED_RELEASE_INSTALLER' ($requests -match ('(?m)^installer ' + [regex]::Escape("$rawBase/$nextVersion/install.ps1") + '$'))
    Assert 'MOCKED_RELEASE_VERSION_FILE' ($requests -match ('(?m)^version ' + [regex]::Escape("$rawBase/$nextVersion/.project-version") + '$'))
    Assert 'MOCKED_RELEASE_ARCHIVE' ($requests -match ('(?m)^archive ' + [regex]::Escape($archiveUri) + '$'))
    $pythonLatestRequests = @([IO.File]::ReadAllLines($pythonLatestLog))
    Assert 'PYTHON_LATEST_ENDPOINT_MOCK_TAKEN' (
        $pythonLatestRequests.Count -eq 11 -and
        @($pythonLatestRequests | Where-Object { $_ -cne "python-latest $apiUri" }).Count -eq 0
    ) ("count=$($pythonLatestRequests.Count); requests=$($pythonLatestRequests -join ',')")
    Assert 'ALL_RELEASE_REQUESTS_FIXTURED' (
        $requestLines.Count -eq 18 -and
        @($requestLines | Where-Object { $_ -like 'metadata *' }).Count -eq 6 -and
        @($requestLines | Where-Object { $_ -like 'auth *' }).Count -eq 2 -and
        @($requestLines | Where-Object { $_ -like 'installer *' }).Count -eq 4 -and
        @($requestLines | Where-Object { $_ -like 'version *' }).Count -eq 4 -and
        @($requestLines | Where-Object { $_ -like 'archive *' }).Count -eq 2
    ) ("total=$($requestLines.Count); metadata=$(@($requestLines | Where-Object { $_ -like 'metadata *' }).Count); auth=$(@($requestLines | Where-Object { $_ -like 'auth *' }).Count); installer=$(@($requestLines | Where-Object { $_ -like 'installer *' }).Count); version=$(@($requestLines | Where-Object { $_ -like 'version *' }).Count); archive=$(@($requestLines | Where-Object { $_ -like 'archive *' }).Count)")

    Assert 'USER_OPENCODE_CONFIG_UNCHANGED' ([Convert]::ToBase64String($savedOpenCodeConfig) -ceq
        [Convert]::ToBase64String([IO.File]::ReadAllBytes($opencodeConfig)))
    Assert 'USER_GLOBAL_FILE_PRESERVED' ([IO.File]::ReadAllText($globalMarker) -ceq ('unmanaged global file' + $newline))
    $userConfiguration = [IO.File]::ReadAllText($userConfig) | ConvertFrom-Json -AsHashtable -Depth 20
    Assert 'USER_OVERRIDE_PRESERVED' ($userConfiguration.overrides.nox.model -ceq 'openai/gpt-6.1-sol' -and
        $userConfiguration.overrides.nox.effort -ceq 'high')
    Assert 'GLOBAL_MANAGED_RESOURCES_UNINSTALLED' (-not (Test-Path -LiteralPath $manifest) -and
        -not (Test-Path -LiteralPath (Join-Path $opencodeRoot 'agents/nox.md')))
    Assert 'UV_TOOL_PRESERVED_AFTER_RESOURCE_UNINSTALL' (
        (Get-UvToolVersion) -ceq $nextVersion
    ) ([string](Get-UvToolVersion))
    # User PATH can expand %USERPROFILE%; compare under the original environment.
    foreach ($name in $environmentNames) {
        [Environment]::SetEnvironmentVariable($name, $originalEnvironment[$name], 'Process')
    }
    Assert 'USER_PATH_UNCHANGED' ([Environment]::GetEnvironmentVariable('Path', 'User') -ceq $originalUserPath)
    Assert 'PROCESS_PATH_UNCHANGED' ($env:PATH -ceq $originalProcessPath)
    Write-Output "GLOBAL_CLI_SMOKE: PASS (source=$sourceVersion fixture-release=$nextVersion; no published release or API used)"
} finally {
    if ($httpFixtureProcess) {
        try {
            if (-not $httpFixtureProcess.HasExited) {
                try { [IO.File]::WriteAllText($httpStopPath, 'stop', $Utf8NoBom) } catch {}
                if (-not $httpFixtureProcess.WaitForExit(5000)) {
                    $httpFixtureProcess.Kill()
                    if (-not $httpFixtureProcess.WaitForExit(5000)) {
                        $httpFixtureStopped = $false
                        Write-Warning 'SMOKE_HTTP_FIXTURE_STOP_TIMEOUT: Fixture temp files are being retained.'
                    }
                }
            }
            if ($httpFixtureProcess.HasExited -and $httpFixtureStderrTask -and $httpFixtureStderrTask.IsCompleted) {
                $serverError = $httpFixtureStderrTask.Result.Trim()
                if ($serverError) { Write-Warning "SMOKE_HTTP_FIXTURE_STDERR: $serverError" }
            }
        } catch {
            $httpFixtureStopped = $false
            Write-Warning "SMOKE_HTTP_FIXTURE_STOP_FAILED: $($_.Exception.GetType().Name); fixture temp files are being retained."
        } finally {
            $httpFixtureProcess.Dispose()
        }
    }
    if ($httpFixtureEnabled) {
        Write-Output 'SMOKE_HTTP_FIXTURE_TRACE_BEGIN'
        if (Test-Path -LiteralPath $httpTracePath -PathType Leaf) {
            foreach ($traceLine in [IO.File]::ReadAllLines($httpTracePath)) { Write-Output $traceLine }
            if ((Get-Item -LiteralPath $httpTracePath).Length -eq 0) {
                Write-Output 'no loopback HTTP responses were served'
            }
        } else {
            Write-Output 'trace file missing; no response status is inferred'
        }
        Write-Output 'SMOKE_HTTP_FIXTURE_TRACE_END'
    }
    foreach ($name in $environmentNames) {
        [Environment]::SetEnvironmentVariable($name, $originalEnvironment[$name], 'Process')
    }
    if ($runCreated -and $httpFixtureStopped -and (Test-Path -LiteralPath $run -PathType Container)) {
        Remove-Item -LiteralPath $run -Recurse -Force
    } elseif ($runCreated -and -not $httpFixtureStopped) {
        Write-Warning "SMOKE_HTTP_FIXTURE_TEMP_RETAINED: $run"
    }
}
