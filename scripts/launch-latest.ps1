# Resolves the latest published Olympus release, then delegates to that immutable release installer.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('install', 'uninstall')]
    [string]$Action,
    [switch]$DryRun,
    [switch]$Update,
    [switch]$Force,
    [switch]$ResourcesOnly
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$owned = $null
$script:UpdateNativeStarted = $false
$script:CompactUpdate = $false
$script:ResourceOnlyUpdate = $false
$script:ResourceOnlyInstall = $false

function Get-ReleaseField([object]$Metadata, [string]$Name) {
    if ($null -eq $Metadata) { throw 'LATEST_RELEASE_METADATA_INVALID: GitHub returned no release metadata.' }
    if ($Metadata -is [System.Collections.IDictionary]) {
        if (-not $Metadata.Contains($Name)) {
            throw "LATEST_RELEASE_METADATA_INCOMPLETE: GitHub release metadata is missing '$Name'."
        }
        return $Metadata[$Name]
    }

    $property = $Metadata.PSObject.Properties[$Name]
    if ($null -eq $property) {
        throw "LATEST_RELEASE_METADATA_INCOMPLETE: GitHub release metadata is missing '$Name'."
    }
    return $property.Value
}

function Assert-ReleaseBoolean([object]$Metadata, [string]$Name, [bool]$Expected) {
    $value = Get-ReleaseField $Metadata $Name
    if ($value -isnot [bool] -or $value -ne $Expected) {
        if ($Name -eq 'immutable' -and $Expected) {
            throw 'LATEST_RELEASE_MUTABLE: GitHub release metadata does not assert immutable=true.'
        }
        throw "LATEST_RELEASE_NOT_PUBLISHED: GitHub release metadata field '$Name' is not $Expected."
    }
}

function ConvertTo-ReleasePublishedTimestamp([object]$Value) {
    if ($null -eq $Value) { throw 'published_at is null.' }
    if ($Value -is [DateTimeOffset]) { return $Value }
    if ($Value -is [DateTime]) {
        if ($Value.Kind -eq [DateTimeKind]::Unspecified) {
            throw 'published_at DateTime has no time-zone kind.'
        }
        if ($Value.Kind -eq [DateTimeKind]::Local) {
            $localWallTime = [DateTime]::SpecifyKind($Value, [DateTimeKind]::Unspecified)
            if ([TimeZoneInfo]::Local.IsInvalidTime($localWallTime) -or
                [TimeZoneInfo]::Local.IsAmbiguousTime($localWallTime)) {
                throw 'published_at DateTime has an invalid or ambiguous local time.'
            }
        }
        return [DateTimeOffset]::new([DateTime]$Value)
    }
    if ($Value -isnot [string] -or
        $Value -notmatch '^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,7})?(?:Z|[+-]\d{2}:\d{2})$') {
        throw 'published_at must be a time-zone-aware ISO 8601 timestamp.'
    }

    $timestamp = [DateTimeOffset]::MinValue
    if (-not [DateTimeOffset]::TryParse(
        $Value,
        [Globalization.CultureInfo]::InvariantCulture,
        [Globalization.DateTimeStyles]::None,
        [ref]$timestamp
    )) {
        throw 'published_at is not a valid ISO 8601 timestamp.'
    }
    return $timestamp
}

function Compare-ReleaseTag([string]$Left, [string]$Right) {
    $pattern = '^v(?<major>0|[1-9][0-9]*)\.(?<minor>0|[1-9][0-9]*)\.(?<patch>0|[1-9][0-9]*)(?:-(?<stage>alpha|beta|rc)\.(?<sequence>0|[1-9][0-9]*))?$'
    $a = [regex]::Match($Left, $pattern)
    $b = [regex]::Match($Right, $pattern)
    if (-not $a.Success -or -not $b.Success) { throw 'UPDATE_VERSION_UNKNOWN: Cannot compare an unrecognized Olympus release tag.' }
    foreach ($part in @('major','minor','patch')) {
        $comparison = ([long]$a.Groups[$part].Value).CompareTo([long]$b.Groups[$part].Value)
        if ($comparison -ne 0) { return $comparison }
    }
    $aStable = -not $a.Groups['stage'].Success
    $bStable = -not $b.Groups['stage'].Success
    if ($aStable -ne $bStable) { return $(if ($aStable) { 1 } else { -1 }) }
    if ($aStable) { return 0 }
    $stageOrder = @{ alpha=1; beta=2; rc=3 }
    $stageComparison = ([int]$stageOrder[$a.Groups['stage'].Value]).CompareTo([int]$stageOrder[$b.Groups['stage'].Value])
    if ($stageComparison -ne 0) { return $stageComparison }
    return ([long]$a.Groups['sequence'].Value).CompareTo([long]$b.Groups['sequence'].Value)
}

function Get-ExistingUpdateCliItem([string]$Path) {
    try { return Get-Item -LiteralPath $Path -Force -ErrorAction Stop }
    catch {
        if ($_.Exception -is [Management.Automation.ItemNotFoundException] -or
            $_.FullyQualifiedErrorId -like 'PathNotFound,*') { return $null }
        throw 'UPDATE_CLI_VERSION_UNKNOWN: An active CLI path could not be inspected safely.'
    }
}

function Read-ProjectVersion([string]$Root) {
    $path = Join-Path $Root '.project-version'
    $item = Get-ExistingUpdateCliItem $path
    if ($null -eq $item) { return $null }
    if ($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'UPDATE_CLI_VERSION_UNKNOWN: Canonical project version is not a regular file.'
    }
    try { $bytes = [IO.File]::ReadAllBytes($path) }
    catch { throw 'UPDATE_CLI_VERSION_UNKNOWN: Canonical project version cannot be read.' }
    if ($bytes.Length -gt 128 -or @($bytes | Where-Object { $_ -gt 127 }).Count -gt 0) {
        throw 'UPDATE_CLI_VERSION_UNKNOWN: Canonical project version is not a small ASCII file.'
    }
    $value = [Text.Encoding]::ASCII.GetString($bytes)
    if ($value.EndsWith("`r`n", [StringComparison]::Ordinal)) {
        $value = $value.Substring(0, $value.Length - 2)
    } elseif ($value.EndsWith("`n", [StringComparison]::Ordinal)) {
        $value = $value.Substring(0, $value.Length - 1)
    }
    if ($value -notmatch '\Av(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\z') {
        throw 'UPDATE_CLI_VERSION_UNKNOWN: Canonical project version is malformed.'
    }
    return $value
}

function Get-InstalledGlobalVersion {
    $root = $null
    if ($env:OPENCODE_CONFIG_DIR) { $root = [IO.Path]::GetFullPath($env:OPENCODE_CONFIG_DIR) }
    else {
        $commands = @(Get-Command opencode -CommandType Application -ErrorAction SilentlyContinue)
        if ($commands.Count -eq 0) {
            throw 'UPDATE_INSTALLATION_UNKNOWN: OpenCode configuration could not be resolved; set OPENCODE_CONFIG_DIR to the installed global root or run olympus doctor.'
        }
        $paths = @(& $commands[0].Source debug paths 2>$null | ForEach-Object {
            if ($_ -match '^\s*config\s{2,}(.+?)\s*$') { $Matches[1].Trim() }
        })
        if ($LASTEXITCODE -ne 0 -or $paths.Count -ne 1 -or -not [IO.Path]::IsPathFullyQualified($paths[0])) {
            throw 'UPDATE_INSTALLATION_UNKNOWN: OpenCode configuration could not be resolved; set OPENCODE_CONFIG_DIR to the installed global root or run olympus doctor.'
        }
        $root = $paths[0]
    }
    if (-not $root -or -not [IO.Path]::IsPathFullyQualified($root) -or
        [IO.Path]::GetFullPath($root) -eq [IO.Path]::GetPathRoot([IO.Path]::GetFullPath($root))) {
        throw 'UPDATE_INSTALLATION_UNKNOWN: The global OpenCode configuration root is unavailable or unsafe; run olympus doctor before updating.'
    }
    $manifestPath = Join-Path $root 'olympus/orchestrator-install.json'
    if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) {
        throw 'UPDATE_INSTALLATION_UNKNOWN: No managed global Olympus installation was found; run olympus install before updating.'
    }
    try { $manifest = [IO.File]::ReadAllText($manifestPath) | ConvertFrom-Json -Depth 30 -ErrorAction Stop }
    catch { throw 'UPDATE_MANIFEST_INVALID: The installed Olympus version record is unreadable; run olympus doctor before updating.' }
    if ($null -eq $manifest -or $null -eq $manifest.PSObject.Properties['scope'] -or
        $null -eq $manifest.PSObject.Properties['installed_harnesses'] -or
        $null -eq $manifest.PSObject.Properties['installed_version'] -or
        $manifest.scope -cne 'global' -or @($manifest.installed_harnesses).Count -ne 1 -or
        [string]$manifest.installed_harnesses[0] -cne 'opencode') {
        throw 'UPDATE_MANIFEST_INVALID: The installed Olympus version record is not a supported global installation; run olympus doctor before updating.'
    }
    $installed = [string]$manifest.installed_version
    if (-not [regex]::IsMatch($installed, '\Av(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-(?:alpha|beta|rc)\.(?:0|[1-9][0-9]*))?\z')) {
        throw 'UPDATE_VERSION_UNKNOWN: The global installation has no recognized release version; run olympus doctor and reinstall before updating.'
    }
    return [pscustomobject]@{ GlobalVersion=$installed }
}

try {
    if ($Force -and ($Action -ne 'install' -or $DryRun)) {
        throw 'UPDATE_FORCE_MODE_INVALID: -Force is available only for a non-dry-run install/update.'
    }
    if ($Force) { $Update = $true }
    if ($ResourcesOnly -and ($Action -ne 'install' -or $Update)) {
        throw 'RESOURCE_ONLY_MODE_INVALID: -ResourcesOnly is available only for a standalone resource install.'
    }
    if ($DryRun -and $Action -ne 'install') {
        throw 'DRY_RUN_UNSUPPORTED: -DryRun is available only for install.'
    }
    if ($Update -and ($Action -ne 'install' -or $DryRun)) {
        throw 'UPDATE_MODE_INVALID: -Update is available only for a normal install.'
    }
    $installed = $null
    if ($Update) {
        $installed = Get-InstalledGlobalVersion
        $script:CompactUpdate = $env:OLYMPUS_UPDATE_COMPACT -ceq '1'
        $script:ResourceOnlyUpdate = $env:OLYMPUS_UPDATE_RESOURCES_ONLY -ceq '1'
        Write-Verbose "Global OpenCode version is $($installed.GlobalVersion); update preflight does not verify installed file integrity."
    }
    $script:ResourceOnlyInstall = [bool]$ResourcesOnly
    $pwsh = @(Get-Command pwsh -CommandType Application -ErrorAction SilentlyContinue)
    if ($pwsh.Count -eq 0) {
        throw 'OLYMPUS_REQUIRES_POWERSHELL_7: PowerShell 7 (pwsh) is required.'
    }

    $headers = @{ 'User-Agent' = 'OlympusAgents-Installer' }
    # GitHub's HTTPS metadata and raw source are the acquisition channel. The
    # immutable flag is GitHub's assertion; this does not independently verify
    # a signature or cryptographic provenance for the downloaded bytes.
    $releaseUri = 'https://api.github.com/repos/Edulynch/OpenCode-OlympusAgents/releases/latest'
    $release = Invoke-RestMethod -Uri $releaseUri -Headers $headers -ErrorAction Stop
    Assert-ReleaseBoolean $release 'immutable' $true
    Assert-ReleaseBoolean $release 'draft' $false
    Assert-ReleaseBoolean $release 'prerelease' $false

    $tag = [string](Get-ReleaseField $release 'tag_name')
    if (-not [regex]::IsMatch($tag, '\Av(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-(?:alpha|beta|rc)\.(?:0|[1-9][0-9]*))?\z')) {
        throw "LATEST_RELEASE_INVALID: GitHub latest release returned malformed tag '$tag'."
    }
    if ($tag -match '-(?:alpha|beta|rc)\.' -and -not [bool](Get-ReleaseField $release 'prerelease')) {
        throw "LATEST_RELEASE_METADATA_INCONSISTENT: tag '$tag' is prerelease but GitHub reports prerelease=false."
    }

    $publishedAt = Get-ReleaseField $release 'published_at'
    if ($null -eq $publishedAt -or ($publishedAt -is [string] -and [string]::IsNullOrWhiteSpace($publishedAt))) {
        throw 'LATEST_RELEASE_NOT_PUBLISHED: GitHub release has no published_at timestamp.'
    }
    try {
        $publishedTimestamp = ConvertTo-ReleasePublishedTimestamp $publishedAt
    } catch {
        throw "LATEST_RELEASE_METADATA_INVALID: published_at '$publishedAt' is not a valid time-zone-aware timestamp."
    }
    if ($publishedTimestamp -gt [DateTimeOffset]::UtcNow.AddMinutes(5)) {
        throw "LATEST_RELEASE_METADATA_INVALID: published_at '$publishedAt' is in the future."
    }

    if ($Action -eq 'install' -and $Update) {
        $installedForComparison = $installed.GlobalVersion
        if ($Force) {
            if ((Compare-ReleaseTag $tag $installed.GlobalVersion) -lt 0) {
                throw "UPDATE_DOWNGRADE_BLOCKED: Latest stable release $tag is older than installed $($installed.GlobalVersion); no downgrade was started."
            }
        }
        $comparison = Compare-ReleaseTag $tag $installedForComparison
        Write-Verbose "Latest stable release tag is $tag."
        if ($comparison -lt 0 -and -not $Force) {
            Write-Output "Already up to date ($installedForComparison is newer than latest stable $tag)."
            $global:LASTEXITCODE = 0
            return
        }
        if ($Force) {
            Write-Output "Repairing OpenCode from $($installed.GlobalVersion) to $tag..."
        } elseif ($comparison -eq 0) {
            if ($script:ResourceOnlyUpdate) {
                Write-Output "Refreshing global OpenCode resources for $tag..."
            } else {
                Write-Output "Refreshing the uv-managed CLI for OpenCode $tag..."
            }
        } elseif ($script:ResourceOnlyUpdate) {
            Write-Output "Updating global OpenCode resources from $($installed.GlobalVersion) to $tag..."
        } elseif ($script:ResourceOnlyInstall) {
            Write-Output "Installing global OpenCode resources for $tag without changing the uv-managed CLI..."
        } else {
            Write-Output "Updating Olympus from $($installed.GlobalVersion) to $tag..."
        }
    }
    if (-not $script:CompactUpdate) {
        Write-Output "OLYMPUS_RELEASE_SELECTED: tag=$tag immutable=true published_at=$($publishedTimestamp.ToUniversalTime().ToString('o'))"
    }

    $tempBase = Join-Path ([IO.Path]::GetFullPath([IO.Path]::GetTempPath())) 'olympus'
    [IO.Directory]::CreateDirectory($tempBase) | Out-Null
    $owned = Join-Path $tempBase ('entrypoint-' + [guid]::NewGuid().ToString('N'))
    [IO.Directory]::CreateDirectory($owned) | Out-Null
    $installer = Join-Path $owned 'install.ps1'

    $installerUrl = "https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/$tag/install.ps1"
    Invoke-WebRequest -Uri $installerUrl -OutFile $installer -Headers $headers -ErrorAction Stop

    # "latest" chooses a release; execution itself is pinned to the exact tag the API returned.
    $installerText = [IO.File]::ReadAllText($installer)
    $defaultMatch = [regex]::Match($installerText, '(?m)^\s*\[string\]\$Version\s*=\s*''([^'']+)''\s*,?\s*$')
    $releaseMatch = [regex]::Match($installerText, '(?m)^\s*\$ReleaseVersion\s*=\s*''([^'']+)''\s*(?:#.*)?$')
    $versionFile = Join-Path $owned '.project-version'
    $versionUrl = "https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/$tag/.project-version"
    Invoke-WebRequest -Uri $versionUrl -OutFile $versionFile -Headers $headers -ErrorAction Stop
    $projectVersion = Read-ProjectVersion $owned
    if ($projectVersion -cne $tag -or
        ($defaultMatch.Success -and $defaultMatch.Groups[1].Value -cne $projectVersion) -or
        ($releaseMatch.Success -and $releaseMatch.Groups[1].Value -cne $projectVersion) -or
        $installerText -notmatch 'function\s+Get-CanonicalProjectVersion' -or
        $installerText -match '(?m)^\s*\$ReleaseVersion\s*=\s*''[^'']+''') {
        throw "LATEST_RELEASE_IDENTITY_MISMATCH: Downloaded installer and canonical version file do not identify $tag."
    }
    $requiredInstallerMarkers = @('UV_TOOL_INSTALL', 'UV_TOOL_UNINSTALL')
    $missingInstallerMarkers = @($requiredInstallerMarkers | Where-Object { -not $installerText.Contains($_) })
    if ($missingInstallerMarkers.Count -gt 0) {
        throw "LATEST_RELEASE_CLI_CONTRACT_MISSING: Release '$tag' installer lacks uv-owned CLI install/removal markers ($($missingInstallerMarkers -join ', '))."
    }
    if ($script:ResourceOnlyUpdate -and
        -not $installerText.Contains('OLYMPUS_CLI_RESOURCE_ONLY_UPDATE: 1')) {
        throw "LATEST_RELEASE_RESOURCE_ONLY_UPDATE_UNSUPPORTED: Release '$tag' installer cannot separate resource updates from uv package replacement."
    }
    if ($script:ResourceOnlyInstall -and
        -not $installerText.Contains('OLYMPUS_CLI_RESOURCE_ONLY_INSTALL: 1')) {
        throw "LATEST_RELEASE_RESOURCE_ONLY_INSTALL_UNSUPPORTED: Release '$tag' installer cannot install resources without replacing the uv-managed CLI."
    }

    $args = @(
        '-NoProfile'
    )
    if (-not $Update) { $args += '-NonInteractive' }
    $args += @(
        '-File', $installer,
        '-Version', $tag,
        '-Scope', 'global',
        '-Harness', 'opencode'
    )
    if ($Action -eq 'uninstall') { $args += '-Uninstall' }
    if ($Update) { $args += '-Update' }
    if ($script:ResourceOnlyUpdate -or $script:ResourceOnlyInstall) { $args += '-ResourcesOnly' }
    if ($Force) { $args += '-Force' }
    if ($DryRun) { $args += '-DryRun' }

    if (-not $script:CompactUpdate) {
        Write-Output "OLYMPUS_ENTRYPOINT: action=$Action scope=global harness=opencode release=$tag"
        Write-Output "OLYMPUS_RELEASE_EXECUTING: tag=$tag installer=$installerUrl"
    }
    if ($Update) { $script:UpdateNativeStarted = $true }
    & $pwsh[0].Source @args
    if ($LASTEXITCODE -ne 0) {
        $installerExitCode = $LASTEXITCODE
        if ($Update) {
            Write-Output "Update failed; native installer exited $installerExitCode. Effects may be partial; inspect olympus doctor before retrying."
            exit $installerExitCode
        }
        Write-Output "OLYMPUS_ENTRYPOINT_FAILED: release installer exited $installerExitCode."
        exit $installerExitCode
    }
    if ($Update) {
        $installed = Get-InstalledGlobalVersion
        if ($installed.GlobalVersion -cne $tag) {
            throw "UPDATE_RESULT_UNCONFIRMED: The installer returned success, but global OpenCode is not $tag."
        }
        if ($script:ResourceOnlyUpdate) {
            Write-Output "Updated global OpenCode resources to $tag."
            Write-Output "CLI package unchanged; run 'uv tool install <verified_newer_source>' to upgrade; pinned sources do not float."
        } else {
            Write-Output "Updated to $tag."
        }
    }
    if ($script:ResourceOnlyInstall) {
        Write-Output "CLI package unchanged; run 'uv tool install <verified_newer_source>' to upgrade; pinned sources do not float."
    }
    if (-not $script:CompactUpdate) { Write-Output "OLYMPUS_RELEASE_EXECUTED: tag=$tag exit_code=0" }
} catch {
    if ($Update) {
        Write-Error $_.Exception.Message -ErrorAction Continue
        if ($script:UpdateNativeStarted) {
            Write-Output 'Update effects are unconfirmed; inspect olympus doctor before retrying.'
            exit 4
        }
        Write-Output 'Update did not start; no installation changes were made.'
        exit 3
    }
    throw
} finally {
    if ($owned -and (Test-Path -LiteralPath $owned)) {
        Remove-Item -LiteralPath $owned -Recurse -Force -ErrorAction SilentlyContinue
    }
}
