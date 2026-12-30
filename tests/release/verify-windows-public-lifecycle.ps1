[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$Repository = 'Edulynch/OpenCode-OlympusAgents'
$ApiRoot = "https://api.github.com/repos/$Repository"
$LatestInstallerUrl = "https://github.com/$Repository/releases/latest/download/install-olympus.ps1"
$Headers = @{
    Accept = 'application/vnd.github+json'
    'User-Agent' = 'OlympusAgents-Public-Windows-Lifecycle'
    'X-GitHub-Api-Version' = '2022-11-28'
}
$RawHeaders = @{ 'User-Agent' = 'OlympusAgents-Public-Windows-Lifecycle' }

function Block-UnsafeHost([string]$Reason) {
    Write-Output "PUBLIC_WINDOWS_LIFECYCLE_GUARD: BLOCKED reason=$Reason"
    exit 2
}

if ($env:GITHUB_ACTIONS -cne 'true' -or
    $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or
    $env:RUNNER_OS -cne 'Windows' -or
    [Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT -or
    $env:GITHUB_REPOSITORY -cne $Repository -or
    $env:GITHUB_EVENT_NAME -cne 'pull_request' -or
    $env:GITHUB_BASE_REF -cnotin @('develop','master') -or
    -not $env:GITHUB_EVENT_PATH -or
    -not (Test-Path -LiteralPath $env:GITHUB_EVENT_PATH -PathType Leaf)) {
    Block-UnsafeHost 'requires the canonical same-repository pull_request on a GitHub-hosted Windows runner'
}
try {
    $event = Get-Content -LiteralPath $env:GITHUB_EVENT_PATH -Raw |
        ConvertFrom-Json -Depth 50 -ErrorAction Stop
} catch {
    Block-UnsafeHost 'pull_request event metadata is unavailable'
}
if ($event.repository.full_name -cne $Repository -or
    $event.pull_request.base.repo.full_name -cne $Repository -or
    $event.pull_request.head.repo.full_name -cne $Repository -or
    $event.pull_request.base.ref -cne $env:GITHUB_BASE_REF) {
    Block-UnsafeHost 'event is not an official same-repository PR to a protected branch'
}
Write-Output 'PUBLIC_WINDOWS_LIFECYCLE_GUARD: PASS (GitHub-hosted Windows; the User PATH registry is disposable)'

# Only the parent verifier can use this credential. Never pass it to public scripts.
if ([string]::IsNullOrWhiteSpace($env:OLYMPUS_LIFECYCLE_TOKEN)) {
    throw 'PUBLIC_METADATA_TOKEN_MISSING'
}
$Headers.Authorization = "Bearer $env:OLYMPUS_LIFECYCLE_TOKEN"
Remove-Item Env:OLYMPUS_LIFECYCLE_TOKEN

function Get-GitHubJson([string]$Uri) {
    if (-not $Uri.StartsWith("$ApiRoot/", [StringComparison]::Ordinal)) {
        throw 'PUBLIC_METADATA_ORIGIN_INVALID'
    }
    return Invoke-RestMethod -Method Get -Uri $Uri -Headers $Headers -MaximumRedirection 0 -ErrorAction Stop
}

function Assert-ExpectedRelease($Release) {
    if ([long]$Release.id -ne $ExpectedReleaseId -or
        $Release.author.login -cne 'github-actions[bot]' -or
        $Release.target_commitish -cne $ExpectedCommit -or
        [DateTimeOffset]$Release.published_at -gt [DateTimeOffset]::UtcNow.AddMinutes(5) -or
        $Release.tag_name -cne $Version -or
        $Release.immutable -isnot [bool] -or -not $Release.immutable -or
        $Release.draft -isnot [bool] -or $Release.draft -or
        $Release.prerelease -isnot [bool] -or $Release.prerelease -or
        [string]::IsNullOrWhiteSpace([string]$Release.published_at)) {
        throw 'PUBLIC_RELEASE_IDENTITY_MISMATCH: latest must be the selected immutable stable release.'
    }
    $assets = @($Release.assets | Where-Object { $_.name -ceq 'install-olympus.ps1' })
    if ($assets.Count -ne 1 -or
        [long]$assets[0].size -ne $ExpectedInstallerSize -or
        $assets[0].digest -cne "sha256:$ExpectedInstallerSha256" -or
        $assets[0].browser_download_url -cne "https://github.com/$Repository/releases/download/$Version/install-olympus.ps1") {
        throw 'PUBLIC_INSTALL_ASSET_METADATA_MISMATCH: latest Windows asset metadata differs from the reviewed size or digest.'
    }
    return $assets[0]
}

function Get-CanonicalFileMetadata([string]$Path) {
    $file = Get-GitHubJson "$ApiRoot/contents/$Path`?ref=$ExpectedCommit"
    if ($file.type -cne 'file' -or $file.path -cne $Path -or
        $file.sha -notmatch '^[0-9a-f]{40}$' -or [long]$file.size -le 0) {
        throw "TAGGED_FILE_METADATA_INVALID: $Path is not a canonical file at the expected commit."
    }
    return $file
}

function Get-GitBlobSha1([byte[]]$Bytes) {
    $header = [Text.Encoding]::ASCII.GetBytes("blob $($Bytes.Length)`0")
    $gitObject = [byte[]]::new($header.Length + $Bytes.Length)
    [Array]::Copy($header, 0, $gitObject, 0, $header.Length)
    [Array]::Copy($Bytes, 0, $gitObject, $header.Length, $Bytes.Length)
    $sha = [Security.Cryptography.SHA1]::Create()
    try {
        return ([BitConverter]::ToString($sha.ComputeHash($gitObject))).Replace('-', '').ToLowerInvariant()
    } finally {
        $sha.Dispose()
    }
}

function Download-VerifiedTaggedFile([string]$Path, $Metadata, [string]$Destination) {
    $uri = "https://raw.githubusercontent.com/$Repository/$Version/$Path"
    Invoke-WebRequest -Uri $uri -OutFile $Destination -Headers $RawHeaders -ErrorAction Stop
    $bytes = [IO.File]::ReadAllBytes($Destination)
    $actualBlob = Get-GitBlobSha1 $bytes
    if ($bytes.Length -ne [long]$Metadata.size -or $actualBlob -cne $Metadata.sha) {
        throw "TAGGED_FILE_BLOB_MISMATCH: downloaded $Path does not match GitHub's canonical blob."
    }
    return $actualBlob
}

function Assert-TaggedInstallerIdentity([string]$Path, [string]$VersionPath) {
    $text = [IO.File]::ReadAllText($Path)
    $versionBytes = [IO.File]::ReadAllBytes($VersionPath)
    $versionText = [Text.Encoding]::ASCII.GetString($versionBytes)
    $default = [regex]::Match($text, '(?m)^\s*\[string\]\$Version\s*=\s*''([^'']*)''\s*,?\s*$')
    $marker = [regex]::Match($text, '(?m)^\s*\$ReleaseVersion\s*=\s*''([^'']+)''\s*(?:#.*)?$')
    if ($versionBytes.Length -gt 128 -or @($versionBytes | Where-Object { $_ -gt 127 }).Count -gt 0 -or
        $versionText -cnotin @($Version, "$Version`n", "$Version`r`n") -or
        -not $text.Contains('function Get-CanonicalProjectVersion') -or
        ($default.Success -and $default.Groups[1].Value -and $default.Groups[1].Value -cne $Version) -or
        ($marker.Success -and $marker.Groups[1].Value -cne $Version)) {
        throw "TAGGED_INSTALLER_IDENTITY_MISMATCH: verified source and canonical version file do not identify $Version."
    }
}

function Get-PathEntries([AllowNull()][string]$Value) {
    if ([string]::IsNullOrEmpty($Value)) { return @() }
    $entries = @($Value.Split(';'))
    if (@($entries | Where-Object { [string]::IsNullOrWhiteSpace($_) }).Count -gt 0) {
        throw 'USER_PATH_BASELINE_UNSAFE: empty PATH entries cannot be proven preserved.'
    }
    return $entries
}

function Test-SequenceEqual([string[]]$Actual, [string[]]$Expected) {
    if ($Actual.Count -ne $Expected.Count) { return $false }
    for ($index = 0; $index -lt $Actual.Count; $index++) {
        if ($Actual[$index] -cne $Expected[$index]) { return $false }
    }
    return $true
}

function Assert-UserPathUnchanged {
    if ([Environment]::GetEnvironmentVariable('Path', 'User') -cne $fixtureUserPath) {
        throw 'USER_PATH_CHANGED: uv lifecycle must preserve the controlled user PATH.'
    }
}

function Get-TreeSnapshot([string]$Root, [switch]$IgnorePowerShellStartupProfileCache) {
    $records = [Collections.Generic.List[string]]::new()
    $base = [IO.Path]::GetFullPath($Root).TrimEnd([char[]]@('\','/'))
    foreach ($item in @(Get-ChildItem -LiteralPath $base -Recurse -Force -ErrorAction Stop |
            Sort-Object FullName)) {
        $relative = $item.FullName.Substring($base.Length + 1).Replace('\','/')
        # Noninteractive PowerShell may create this host startup profile-optimization cache.
        if ($IgnorePowerShellStartupProfileCache -and
            [string]::Equals($relative,
                'profile/AppData/Local/Microsoft/PowerShell/StartupProfileData-NonInteractive',
                [StringComparison]::Ordinal) -and
            $item -is [IO.FileInfo] -and
            ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0) {
            continue
        }
        if ($item.PSIsContainer) {
            $records.Add("D:$relative")
        } else {
            $digest = (Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
            $records.Add(('F:{0}:{1}' -f @($relative, $digest)))
        }
    }
    return ($records.ToArray() -join "`n")
}

function Get-TreeSnapshotDifference([string]$Before, [string]$After) {
    $beforeMap = $null
    $afterMap = $null
    $snapshotIndex = 0
    foreach ($snapshot in @($Before, $After)) {
        $map = [Collections.Generic.Dictionary[string,string]]::new([StringComparer]::Ordinal)
        $records = @()
        if (-not [string]::IsNullOrEmpty($snapshot)) { $records = @($snapshot -split "`n") }
        if ($records.Count -gt 4096) { throw 'Snapshot diagnostic record limit exceeded.' }
        foreach ($record in $records) {
            if ($record -cmatch '^D:(?<relative>.+)$') {
                $relative = $Matches.relative
                $value = 'D'
            } elseif ($record -cmatch '^F:(?<relative>.+):(?<digest>[0-9a-f]{64})$') {
                $relative = $Matches.relative
                $value = 'F:' + $Matches.digest
            } else {
                throw 'Snapshot diagnostic record is invalid.'
            }
            if ($relative -notmatch '^[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*$' -or
                @($relative.Split('/') | Where-Object { $_ -in @('.','..') }).Count -gt 0 -or
                $relative.Length -gt 240 -or $map.ContainsKey($relative)) {
                throw 'Snapshot diagnostic path is unsafe or duplicated.'
            }
            $map.Add($relative, $value)
        }
        if ($snapshotIndex -eq 0) { $beforeMap = $map } else { $afterMap = $map }
        $snapshotIndex++
    }

    $added = [Collections.Generic.List[string]]::new()
    $removed = [Collections.Generic.List[string]]::new()
    $changed = [Collections.Generic.List[string]]::new()
    foreach ($relative in $afterMap.Keys) {
        if (-not $beforeMap.ContainsKey($relative)) {
            $added.Add($relative)
        } elseif ($beforeMap[$relative] -cne $afterMap[$relative]) {
            $changed.Add($relative)
        }
    }
    foreach ($relative in $beforeMap.Keys) {
        if (-not $afterMap.ContainsKey($relative)) { $removed.Add($relative) }
    }
    if ($added.Count -eq 0 -and $removed.Count -eq 0 -and $changed.Count -eq 0 -and
        $Before -cne $After) {
        throw 'Snapshot difference cannot be represented as relative path changes.'
    }
    $addedPaths = $added.ToArray()
    $removedPaths = $removed.ToArray()
    $changedPaths = $changed.ToArray()
    [Array]::Sort($addedPaths, [StringComparer]::Ordinal)
    [Array]::Sort($removedPaths, [StringComparer]::Ordinal)
    [Array]::Sort($changedPaths, [StringComparer]::Ordinal)
    return [pscustomobject]@{ Added=$addedPaths; Removed=$removedPaths; Changed=$changedPaths }
}

function Get-VerifyOnlyGuardResults($Lines, $Version, $BeforeTree, $AfterTree,
    $BeforeUserPath, $AfterUserPath, $BeforeMachinePath, $AfterMachinePath, $ProbeLog, $WorkRoot) {
    $markerPassed = @($Lines | Where-Object {
        $_ -match "(?m)^OLYMPUS_GLOBAL_VERIFY: opencode $([regex]::Escape($Version)) PASS\b"
    }).Count -eq 1
    return [pscustomobject]@{
        MarkerPassed = $markerPassed
        FixtureTreeUnchanged = $AfterTree -ceq $BeforeTree
        UserPathUnchanged = $AfterUserPath -ceq $BeforeUserPath
        MachinePathUnchanged = $AfterMachinePath -ceq $BeforeMachinePath
        ProbeLogAbsent = -not (Test-Path -LiteralPath $ProbeLog)
        SerenaAbsent = -not (Test-Path -LiteralPath (Join-Path $WorkRoot '.serena'))
    }
}

function Write-VerifyOnlyGuardDiagnostic($Results, [string]$BeforeTree, [string]$AfterTree) {
    $summary = @(
        "marker=$(if ($Results.MarkerPassed) { 'PASS' } else { 'FAIL' })"
        "fixture_tree=$(if ($Results.FixtureTreeUnchanged) { 'PASS' } else { 'FAIL' })"
        "user_path_unchanged=$(if ($Results.UserPathUnchanged) { 'PASS' } else { 'FAIL' })"
        "machine_path_unchanged=$(if ($Results.MachinePathUnchanged) { 'PASS' } else { 'FAIL' })"
        "discovery_probe_absent=$(if ($Results.ProbeLogAbsent) { 'PASS' } else { 'FAIL' })"
        "serena_absent=$(if ($Results.SerenaAbsent) { 'PASS' } else { 'FAIL' })"
    ) -join ' '
    Write-Host "PUBLIC_VERIFY_ONLY_GUARD_DIAGNOSTIC: $summary"
    if (-not $Results.FixtureTreeUnchanged) {
        try {
            $difference = Get-TreeSnapshotDifference $BeforeTree $AfterTree
            $added = if ($difference.Added.Count -eq 0) { '-' } else { $difference.Added -join ',' }
            $removed = if ($difference.Removed.Count -eq 0) { '-' } else { $difference.Removed -join ',' }
            $changed = if ($difference.Changed.Count -eq 0) { '-' } else { $difference.Changed -join ',' }
            Write-Host "PUBLIC_VERIFY_ONLY_GUARD_TREE_DELTA: added=$added removed=$removed changed=$changed"
        } catch {
            Write-Host 'PUBLIC_VERIFY_ONLY_GUARD_TREE_DELTA: evidence=UNSAFE_OR_UNAVAILABLE'
        }
    }
}

function Read-And-CheckManifest([string]$ManifestPath, [string]$ConfigRoot) {
    if (-not (Test-Path -LiteralPath $ManifestPath -PathType Leaf)) {
        throw 'PUBLIC_INSTALL_MANIFEST_MISSING: install did not create the global ownership manifest.'
    }
    try {
        $manifest = [IO.File]::ReadAllText($ManifestPath) | ConvertFrom-Json -Depth 40 -ErrorAction Stop
    } catch {
        throw 'PUBLIC_INSTALL_MANIFEST_INVALID: global manifest is not valid JSON.'
    }
    if ($manifest.schema_version -ne 1 -or $manifest.scope -cne 'global' -or
        $manifest.installed_version -cne $Version -or
        @($manifest.installed_harnesses).Count -ne 1 -or
        [string]$manifest.installed_harnesses[0] -cne 'opencode') {
        throw 'PUBLIC_INSTALL_MANIFEST_IDENTITY_MISMATCH: expected selected global OpenCode release.'
    }
    $installedCommit = [string]$manifest.installed_from_commit
    if ($installedCommit -cne $ExpectedCommit -and $installedCommit -cne 'unknown') {
        throw 'PUBLIC_INSTALL_MANIFEST_COMMIT_MISMATCH: value must be the independently verified commit or the documented archive value unknown.'
    }
    $seen = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $paths = [Collections.Generic.List[string]]::new()
    $root = [IO.Path]::GetFullPath($ConfigRoot).TrimEnd([char[]]@('\','/'))
    $prefix = $root + [IO.Path]::DirectorySeparatorChar
    foreach ($entry in @($manifest.managed_files)) {
        $relative = ([string]$entry.path).Replace('\','/')
        if ([string]::IsNullOrWhiteSpace($relative) -or [IO.Path]::IsPathRooted($relative) -or
            $relative -match '(^|/)\.\.?(/|$)' -or $relative.Contains(':') -or
            -not $seen.Add($relative)) {
            throw 'PUBLIC_INSTALL_MANIFEST_PATH_INVALID: refusing an unsafe or duplicate managed path.'
        }
        $full = [IO.Path]::GetFullPath((Join-Path $root ($relative.Replace('/', [IO.Path]::DirectorySeparatorChar))))
        if (-not $full.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase) -or
            -not (Test-Path -LiteralPath $full -PathType Leaf)) {
            throw 'PUBLIC_INSTALL_MANIFEST_FILE_MISSING: a declared managed file is missing or escapes the fixture root.'
        }
        $paths.Add($full)
    }
    if ($paths.Count -eq 0 -or $seen.Contains('opencode.jsonc')) {
        throw 'PUBLIC_INSTALL_MANIFEST_INVENTORY_INVALID: expected managed resources and a user-owned OpenCode config.'
    }
    return [pscustomobject]@{ Manifest=$manifest; Commit=$installedCommit; ManagedPaths=$paths.ToArray() }
}

function Invoke-ChildPwsh([string]$Path, [string[]]$Arguments, [string]$Label) {
    $lines = @(& $script:PwshPath -NoProfile -NonInteractive -File $Path @Arguments 2>&1 |
        ForEach-Object { [string]$_ })
    $code = $LASTEXITCODE
    foreach ($line in @($lines | Where-Object {
            $_ -match '^(OLYMPUS_(?:SOURCE|RELEASE_SELECTED|ENTRYPOINT|RELEASE_EXECUTING|RELEASE_EXECUTED|GLOBAL_VERIFY|CLI|CLI_PATH|RUNTIME_VALIDATION_WARNING)|PUBLIC_)'
        })) {
        Write-Host $line
    }
    if ($code -ne 0) {
        $diagnostic = @($lines | Where-Object { $_ -match 'OLYMPUS_|FAILED|ERROR' } | Select-Object -First 2) -join '; '
        throw "$Label failed with exit code $code. $diagnostic"
    }
    return [pscustomobject]@{ ExitCode=$code; Lines=$lines }
}

$runRoot = $null
$installAttempted = $false
$uninstallAttempted = $false
$uninstallSucceeded = $false
$environmentCaptured = $false
$failure = $null
$cleanupFailure = $null
$userPathRestoreRequired = $false
$userPathRestored = $false
$userPathRestoreFailure = $null
$originalEnvironment = @{}
$environmentNames = @(
    'PATH','TEMP','TMP','TMPDIR','USERPROFILE','HOME','APPDATA','LOCALAPPDATA',
    'OLYMPUS_OPENCODE_CONFIG_DIR','OPENCODE_CONFIG_DIR','OPENCODE_DATA_DIR','OPENCODE_CACHE_DIR','OPENCODE_STATE_DIR',
    'OLYMPUS_CONFIG_HOME','OLYMPUS_CONFIG_FILE','OLYMPUS_CLI_ROOT','OLYMPUS_CLI_PATH_STORE',
    'OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT','OLYMPUS_VERIFYONLY_PROBE',
    'OLYMPUS_VERIFYONLY_CALL_LOG','CODEX_HOME',
    'XDG_CONFIG_HOME','XDG_DATA_HOME','XDG_CACHE_HOME','XDG_STATE_HOME',
    'UV_TOOL_DIR','UV_TOOL_BIN_DIR','UV_CACHE_DIR','PYTHONDONTWRITEBYTECODE'
)

try {
try {
    $script:PwshPath = (Get-Command pwsh.exe -CommandType Application -ErrorAction Stop).Source
    $latest = Get-GitHubJson "$ApiRoot/releases/latest"
    $Version = [string]$latest.tag_name
    $ExpectedReleaseId = [long]$latest.id
    $ExpectedCommit = [string]$latest.target_commitish
    if ($Version -cnotmatch '\Av(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\z' -or
        $ExpectedReleaseId -le 0 -or $ExpectedCommit -cnotmatch '^[0-9a-f]{40}$') {
        throw 'PUBLIC_RELEASE_IDENTITY_INVALID'
    }
    $assets = @($latest.assets | Where-Object name -CEQ 'install-olympus.ps1')
    if ($assets.Count -ne 1 -or $assets[0].digest -cnotmatch '^sha256:[0-9a-f]{64}$' -or
        $assets[0].size -le 0 -or $assets[0].size -gt 8MB) {
        throw 'PUBLIC_INSTALL_ASSET_INVALID'
    }
    $ExpectedInstallerSize = $assets[0].size
    $ExpectedInstallerSha256 = $assets[0].digest.Substring(7)
    $latestAsset = Assert-ExpectedRelease $latest
    $byId = Get-GitHubJson "$ApiRoot/releases/$ExpectedReleaseId"
    $pinnedAsset = Assert-ExpectedRelease $byId
    if ($latest.id -ne $byId.id -or $latest.tag_name -cne $byId.tag_name -or
        $latestAsset.digest -cne $pinnedAsset.digest) {
        throw 'PUBLIC_LATEST_RELEASE_CHANGED: /latest and the reviewed immutable release ID disagree.'
    }

    $tagRef = Get-GitHubJson "$ApiRoot/git/ref/tags/$Version"
    $ExpectedTagObject = [string]$tagRef.object.sha
    if ($tagRef.ref -cne "refs/tags/$Version" -or $tagRef.object.type -cne 'tag' -or
        $ExpectedTagObject -cnotmatch '^[0-9a-f]{40}$') {
        throw 'PUBLIC_TAG_NOT_EXPECTED_ANNOTATED_OBJECT'
    }
    $tag = Get-GitHubJson "$ApiRoot/git/tags/$ExpectedTagObject"
    if ($tag.sha -cne $ExpectedTagObject -or $tag.tag -cne $Version -or
        $tag.tagger.name -cne 'github-actions[bot]' -or $tag.object.type -cne 'commit' -or
        $tag.object.sha -cne $ExpectedCommit -or
        $tag.message -cne "Olympus automatic release`nversion: $Version`ncommit: $ExpectedCommit`n") {
        throw 'PUBLIC_TAG_PEEL_MISMATCH: annotated tag does not match release identity.'
    }

    $wrapperMetadata = Get-CanonicalFileMetadata 'install-olympus.ps1'
    $installMetadata = Get-CanonicalFileMetadata 'install.ps1'
    $uninstallMetadata = Get-CanonicalFileMetadata 'uninstall-olympus.ps1'
    $versionMetadata = Get-CanonicalFileMetadata '.project-version'
    if (-not $env:RUNNER_TEMP -or -not [IO.Path]::IsPathFullyQualified($env:RUNNER_TEMP)) {
        throw 'RUNNER_TEMP_INVALID: no absolute GitHub-hosted runner temp is available.'
    }
    $runnerTemp = [IO.Path]::GetFullPath($env:RUNNER_TEMP)
    $volume = [IO.Path]::GetPathRoot($runnerTemp)
    if ($runnerTemp.TrimEnd([char[]]@('\','/')) -ceq $volume.TrimEnd([char[]]@('\','/'))) {
        throw 'RUNNER_TEMP_INVALID: filesystem root is not a fixture location.'
    }
    $approvedTemp = Join-Path $runnerTemp 'opencode'
    [IO.Directory]::CreateDirectory($approvedTemp) | Out-Null
    $runRoot = Join-Path $approvedTemp ('public-windows-lifecycle-' + [guid]::NewGuid().ToString('N'))
    if (Test-Path -LiteralPath $runRoot) { throw 'FIXTURE_PATH_COLLISION: refusing an existing fixture root.' }
    [IO.Directory]::CreateDirectory($runRoot) | Out-Null

    $latestInstallerPath = Join-Path $runRoot 'public-latest-install-olympus.ps1'
    Invoke-WebRequest -Uri $LatestInstallerUrl -OutFile $latestInstallerPath `
        -Headers $RawHeaders -ErrorAction Stop
    $assetBytes = [IO.File]::ReadAllBytes($latestInstallerPath)
    $assetSha = (Get-FileHash -LiteralPath $latestInstallerPath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ((Get-GitBlobSha1 $assetBytes) -cne $wrapperMetadata.sha -or
        $assetBytes.Length -ne $ExpectedInstallerSize -or $assetSha -cne $ExpectedInstallerSha256) {
        throw 'PUBLIC_INSTALL_ASSET_MISMATCH: downloaded latest asset differs from the reviewed byte length or SHA-256.'
    }

    $taggedInstallerPath = Join-Path $runRoot 'tagged-install.ps1'
    $taggedUninstallerPath = Join-Path $runRoot 'tagged-uninstall-olympus.ps1'
    $taggedVersionPath = Join-Path $runRoot 'tagged-project-version'
    $installBlob = Download-VerifiedTaggedFile 'install.ps1' $installMetadata $taggedInstallerPath
    $uninstallBlob = Download-VerifiedTaggedFile 'uninstall-olympus.ps1' $uninstallMetadata $taggedUninstallerPath
    $versionBlob = Download-VerifiedTaggedFile '.project-version' $versionMetadata $taggedVersionPath
    Assert-TaggedInstallerIdentity $taggedInstallerPath $taggedVersionPath
    Write-Output "PUBLIC_RELEASE_PROVENANCE: PASS id=$ExpectedReleaseId version=$Version tag_object=$ExpectedTagObject commit=$ExpectedCommit"
    Write-Output "PUBLIC_INSTALL_ASSET: PASS size=$($assetBytes.Length) sha256=$assetSha"
    Write-Output "PUBLIC_TAGGED_SOURCES: PASS install.ps1_blob=$installBlob uninstall_blob=$uninstallBlob project_version_blob=$versionBlob"

    $fixtureRoot = Join-Path $runRoot 'fixture'
    $configRoot = Join-Path $fixtureRoot 'opencode-config'
    $profileRoot = Join-Path $fixtureRoot 'profile'
    $localAppData = Join-Path $fixtureRoot 'localappdata'
    $mockBin = Join-Path $fixtureRoot 'mock-bin'
    $workRoot = Join-Path $fixtureRoot 'work'
    $processTemp = Join-Path $fixtureRoot 'temp'
    foreach ($directory in @(
        $configRoot, $profileRoot, $localAppData, $mockBin, $workRoot, $processTemp,
        (Join-Path $fixtureRoot 'appdata'), (Join-Path $fixtureRoot 'xdg-config'),
        (Join-Path $fixtureRoot 'xdg-data'), (Join-Path $fixtureRoot 'xdg-cache'),
        (Join-Path $fixtureRoot 'xdg-state'), (Join-Path $fixtureRoot 'codex'),
        (Join-Path $fixtureRoot 'olympus')
    )) {
        [IO.Directory]::CreateDirectory($directory) | Out-Null
    }

    $fixtureStub = Join-Path $PSScriptRoot 'fixtures/opencode.ps1'
    if (-not (Test-Path -LiteralPath $fixtureStub -PathType Leaf)) {
        throw 'OPENCODE_FIXTURE_MISSING: deterministic release fixture is unavailable.'
    }
    Copy-Item -LiteralPath $fixtureStub -Destination (Join-Path $mockBin 'opencode.ps1')
    $shim = "@echo off`r`npwsh -NoProfile -File `"%~dp0opencode.ps1`" %*`r`nexit /b %ERRORLEVEL%`r`n"
    [IO.File]::WriteAllText((Join-Path $mockBin 'opencode.cmd'), $shim, [Text.Encoding]::ASCII)

    $userConfigPath = Join-Path $configRoot 'opencode.jsonc'
    $userConfigText = @'
{
  "default_agent": "lifecycle-sentinel",
  "permissions": [
    {"action": "external_directory", "resource": "*", "effect": "ask"}
  ],
  "user_marker": "preserve-me"
}
'@
    [IO.File]::WriteAllText($userConfigPath, $userConfigText, [Text.UTF8Encoding]::new($false))
    $originalConfigBytes = [Convert]::ToBase64String([IO.File]::ReadAllBytes($userConfigPath))
    $sentinelPath = Join-Path $profileRoot 'preserve-bytes.bin'
    $sentinelBytes = [byte[]]@(0,1,2,127,128,255)
    [IO.File]::WriteAllBytes($sentinelPath, $sentinelBytes)
    $originalSentinel = [Convert]::ToBase64String([IO.File]::ReadAllBytes($sentinelPath))

    foreach ($name in $environmentNames) {
        $originalEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
    }
    $environmentCaptured = $true
    $processEnvironment = @{
        TEMP=$processTemp; TMP=$processTemp; TMPDIR=$processTemp
        USERPROFILE=$profileRoot; HOME=$profileRoot
        APPDATA=(Join-Path $fixtureRoot 'appdata'); LOCALAPPDATA=$localAppData
        OPENCODE_CONFIG_DIR=$configRoot
        OLYMPUS_OPENCODE_CONFIG_DIR=$configRoot
        OPENCODE_DATA_DIR=(Join-Path $fixtureRoot 'opencode-data')
        OPENCODE_CACHE_DIR=(Join-Path $fixtureRoot 'opencode-cache')
        OPENCODE_STATE_DIR=(Join-Path $fixtureRoot 'opencode-state')
        OLYMPUS_CONFIG_HOME=(Join-Path $fixtureRoot 'olympus')
        OLYMPUS_CONFIG_FILE=(Join-Path $fixtureRoot 'olympus/config.json')
        OLYMPUS_CLI_ROOT=(Join-Path $fixtureRoot 'cli')
        OLYMPUS_CLI_PATH_STORE=$null
        OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT=$configRoot
        OLYMPUS_VERIFYONLY_PROBE=$null
        OLYMPUS_VERIFYONLY_CALL_LOG=$null
        CODEX_HOME=(Join-Path $fixtureRoot 'codex')
        XDG_CONFIG_HOME=(Join-Path $fixtureRoot 'xdg-config')
        XDG_DATA_HOME=(Join-Path $fixtureRoot 'xdg-data')
        XDG_CACHE_HOME=(Join-Path $fixtureRoot 'xdg-cache')
        XDG_STATE_HOME=(Join-Path $fixtureRoot 'xdg-state')
        UV_TOOL_DIR=(Join-Path $fixtureRoot 'uv-tools')
        UV_TOOL_BIN_DIR=(Join-Path $fixtureRoot 'uv-bin')
        UV_CACHE_DIR=(Join-Path $runRoot 'uv-cache')
        PYTHONDONTWRITEBYTECODE='1'
    }
    foreach ($name in $processEnvironment.Keys) {
        [Environment]::SetEnvironmentVariable($name, [string]$processEnvironment[$name], 'Process')
    }
    $env:PATH = $mockBin + [IO.Path]::PathSeparator + $originalEnvironment['PATH']
    $resolvedOpenCode = (Get-Command opencode -CommandType Application -ErrorAction Stop |
        Select-Object -First 1).Source
    if (-not [string]::Equals([IO.Path]::GetFullPath($resolvedOpenCode),
            [IO.Path]::GetFullPath((Join-Path $mockBin 'opencode.cmd')),
            [StringComparison]::OrdinalIgnoreCase)) {
        throw 'LIVE_OPENCODE_REFUSED: the deterministic fixture is not first on process PATH.'
    }

    $cli = Join-Path $env:UV_TOOL_BIN_DIR 'olympus.exe'
    $pathSentinelBins = @(
        (Join-Path $fixtureRoot 'user-path-sentinels/one/bin'),
        (Join-Path $fixtureRoot 'user-path-sentinels/two/bin')
    )
    foreach ($path in $pathSentinelBins) {
        [IO.Directory]::CreateDirectory($path) | Out-Null
    }
    $fixtureRootPrefix = [IO.Path]::GetFullPath($fixtureRoot).TrimEnd([char[]]@('\','/')) +
        [IO.Path]::DirectorySeparatorChar
    $fixtureUserPathEntries = [Collections.Generic.List[string]]::new()
    $distinctPathEntries = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($path in $pathSentinelBins) {
        $full = [IO.Path]::GetFullPath($path)
        if (-not [IO.Path]::IsPathFullyQualified($full) -or
            $full.Contains([IO.Path]::PathSeparator) -or
            -not $full.StartsWith($fixtureRootPrefix, [StringComparison]::OrdinalIgnoreCase) -or
            -not (Test-Path -LiteralPath $full -PathType Container) -or
            -not $distinctPathEntries.Add($full)) {
            throw 'USER_PATH_FIXTURE_INVALID: sentinel bins must be distinct existing directories inside the unique fixture root.'
        }
        $fixtureUserPathEntries.Add($full)
    }
    if ($fixtureUserPathEntries.Count -lt 2) {
        throw 'USER_PATH_FIXTURE_INVALID: at least two controlled sentinel bins are required.'
    }
    $fixtureUserPathEntries = $fixtureUserPathEntries.ToArray()
    $fixtureUserPath = [string]::Join([IO.Path]::PathSeparator, $fixtureUserPathEntries)
    # Replace incidental runner entries only after the hosted guard; restore their exact original value in the enclosing finally.
    $originalUserPath = [Environment]::GetEnvironmentVariable('Path', 'User')
    $originalMachinePath = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $userPathRestoreRequired = $true
    [Environment]::SetEnvironmentVariable('Path', $fixtureUserPath, 'User')
    $configuredUserPath = [Environment]::GetEnvironmentVariable('Path', 'User')
    if (-not [string]::Equals($configuredUserPath, $fixtureUserPath, [StringComparison]::Ordinal) -or
        -not (Test-SequenceEqual @(Get-PathEntries $configuredUserPath) $fixtureUserPathEntries)) {
        throw 'USER_PATH_FIXTURE_SET_FAILED: disposable User PATH does not exactly match the controlled sentinel baseline.'
    }
    Write-Output 'PUBLIC_WINDOWS_LIFECYCLE_USER_PATH_BASELINE: PASS fixture_entries=2 unrelated_values_controlled=true'

    $globalManifestPath = Join-Path $configRoot 'olympus/orchestrator-install.json'
    $installAttempted = $true
    Push-Location $workRoot
    try {
        $installResult = Invoke-ChildPwsh $latestInstallerPath @() 'Public latest install'
        if (@($installResult.Lines | Where-Object {
                $_ -match "(?m)^OLYMPUS_ENTRYPOINT: action=install scope=global harness=opencode release=$([regex]::Escape($Version))$"
            }).Count -ne 1) {
            throw 'PUBLIC_INSTALL_ROUTE_MISMATCH: latest asset did not execute the expected global OpenCode route.'
        }
    } finally {
        Pop-Location
    }

    $cliVersion = & $cli version
    if ($LASTEXITCODE -ne 0 -or $cliVersion -cne "olympus $Version") { throw 'PUBLIC_UV_VERSION_MISMATCH' }
    Write-Output "PUBLIC_UV_VERSION: PASS $cliVersion"
    $installed = Read-And-CheckManifest $globalManifestPath $configRoot
    $installedConfig = [IO.File]::ReadAllText($userConfigPath) | ConvertFrom-Json -Depth 20
    if ($installedConfig.default_agent -cne 'kael' -or
        $installedConfig.user_marker -cne 'preserve-me' -or
        @($installed.Manifest.managed_files | Where-Object { $_.path -ceq 'opencode.jsonc' }).Count -ne 0) {
        throw 'PUBLIC_INSTALL_USER_CONFIG_MISMATCH: install did not preserve ownership of the sentinel config.'
    }
    Assert-UserPathUnchanged
    if ([Environment]::GetEnvironmentVariable('Path', 'Machine') -cne $originalMachinePath) {
        throw 'MACHINE_PATH_CHANGED: public install must never change machine PATH.'
    }
    $manifestCommitAttests = $installed.Commit -ceq $ExpectedCommit
    Write-Output "PUBLIC_INSTALL_MANIFEST: PASS installed_version=$Version installed_from_commit=$($installed.Commit) manifest_commit_attests=$($manifestCommitAttests.ToString().ToLowerInvariant()) source_identity=independently_verified"

    $beforeVerify = Get-TreeSnapshot $fixtureRoot -IgnorePowerShellStartupProfileCache
    $pathBeforeVerify = [Environment]::GetEnvironmentVariable('Path', 'User')
    $machinePathBeforeVerify = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $verifyCallLog = Join-Path $runRoot 'verify-only-opencode-calls.log'
    $env:OLYMPUS_VERIFYONLY_PROBE = '1'
    $env:OLYMPUS_VERIFYONLY_CALL_LOG = $verifyCallLog
    try {
        Push-Location $workRoot
        try {
            $verifyResult = Invoke-ChildPwsh $taggedInstallerPath @('-VerifyOnly') 'Exact tagged VerifyOnly'
        } finally {
            Pop-Location
        }
    } finally {
        $env:OLYMPUS_VERIFYONLY_PROBE = $null
        $env:OLYMPUS_VERIFYONLY_CALL_LOG = $null
    }
    $afterVerify = Get-TreeSnapshot $fixtureRoot -IgnorePowerShellStartupProfileCache
    $verifyGuard = Get-VerifyOnlyGuardResults $verifyResult.Lines $Version `
        $beforeVerify $afterVerify `
        $pathBeforeVerify ([Environment]::GetEnvironmentVariable('Path', 'User')) `
        $machinePathBeforeVerify ([Environment]::GetEnvironmentVariable('Path', 'Machine')) `
        $verifyCallLog $workRoot
    if (-not ($verifyGuard.MarkerPassed -and $verifyGuard.FixtureTreeUnchanged -and
        $verifyGuard.UserPathUnchanged -and $verifyGuard.MachinePathUnchanged -and
        $verifyGuard.ProbeLogAbsent -and $verifyGuard.SerenaAbsent)) {
        Write-VerifyOnlyGuardDiagnostic $verifyGuard $beforeVerify $afterVerify
        throw 'PUBLIC_VERIFY_ONLY_NOT_READ_ONLY: exact tagged VerifyOnly changed state or invoked OpenCode discovery.'
    }
    $installedAgain = Read-And-CheckManifest $globalManifestPath $configRoot
    if ($installedAgain.Commit -cne $installed.Commit -or
        $installedAgain.Manifest.installed_version -cne $installed.Manifest.installed_version) {
        throw 'PUBLIC_INSTALL_MANIFEST_CHANGED: manifest identity drifted during VerifyOnly.'
    }
    Assert-UserPathUnchanged
    Write-Output "PUBLIC_VERIFY_ONLY: PASS version=$Version read_only=true live_opencode_calls=0"

    $latestBeforeUninstall = Get-GitHubJson "$ApiRoot/releases/latest"
    [void](Assert-ExpectedRelease $latestBeforeUninstall)
    if ([long]$latestBeforeUninstall.id -ne $ExpectedReleaseId) {
        throw 'PUBLIC_LATEST_CHANGED_BEFORE_UNINSTALL: refusing to attribute an uninstall to another release.'
    }
} catch {
    $failure = $_.Exception.Message
}

if ($installAttempted -and $null -eq $failure) {
    try {
        $uninstallAttempted = $true
        Push-Location $workRoot
        try {
            $uninstallResult = Invoke-ChildPwsh $taggedUninstallerPath @() 'Public latest uninstall'
        } finally {
            Pop-Location
        }
        if (@($uninstallResult.Lines | Where-Object {
                $_ -match "(?m)^OLYMPUS_ENTRYPOINT: action=uninstall scope=global harness=opencode release=$([regex]::Escape($Version))$"
            }).Count -ne 1 -or
            @($uninstallResult.Lines | Where-Object {
                $_ -match "(?m)^OLYMPUS_RELEASE_EXECUTED: tag=$([regex]::Escape($Version)) exit_code=0$"
            }).Count -ne 1) {
            throw 'PUBLIC_UNINSTALL_ROUTE_MISMATCH: public uninstaller did not execute the selected release route.'
        }
        $latestAfterUninstall = Get-GitHubJson "$ApiRoot/releases/latest"
        [void](Assert-ExpectedRelease $latestAfterUninstall)
        if ([long]$latestAfterUninstall.id -ne $ExpectedReleaseId) {
            throw 'PUBLIC_LATEST_CHANGED_DURING_UNINSTALL: latest release identity changed during the lifecycle.'
        }

        if (Test-Path -LiteralPath $globalManifestPath -PathType Leaf) {
            throw 'PUBLIC_UNINSTALL_MANIFEST_REMAINS: global ownership manifest was not removed.'
        }
        foreach ($path in $installed.ManagedPaths) {
            if (Test-Path -LiteralPath $path) {
                throw 'PUBLIC_UNINSTALL_MANAGED_FILE_REMAINS: an unchanged manifest-owned resource was not removed.'
            }
        }
        if ([Convert]::ToBase64String([IO.File]::ReadAllBytes($userConfigPath)) -cne $originalConfigBytes -or
            [Convert]::ToBase64String([IO.File]::ReadAllBytes($sentinelPath)) -cne $originalSentinel) {
            throw 'PUBLIC_UNINSTALL_USER_DATA_CHANGED: sentinel config or binary bytes were not preserved.'
        }
        Assert-UserPathUnchanged
        if ((Test-Path -LiteralPath $cli) -or (Test-Path -LiteralPath (Join-Path $env:UV_TOOL_DIR 'olympusagents'))) {
            throw 'PUBLIC_UV_UNINSTALL_INCOMPLETE'
        }
        if ([Environment]::GetEnvironmentVariable('Path', 'Machine') -cne $originalMachinePath) {
            throw 'MACHINE_PATH_CHANGED: public uninstall changed machine PATH.'
        }
        $uninstallSucceeded = $true
        Write-Output "PUBLIC_UNINSTALL: PASS managed_files_removed=$($installed.ManagedPaths.Count) user_path_fixture_entries_preserved=true user_config_bytes_preserved=true sentinel_bytes_preserved=true machine_path_unchanged=true"
    } catch {
        $cleanupFailure = $_.Exception.Message
    }
}

if ($environmentCaptured) {
    foreach ($name in $environmentNames) {
        [Environment]::SetEnvironmentVariable($name, $originalEnvironment[$name], 'Process')
    }
}
} catch {
    if ($null -eq $failure) {
        $failure = $_.Exception.Message
    } elseif ($null -eq $cleanupFailure) {
        $cleanupFailure = $_.Exception.Message
    }
} finally {
    if ($userPathRestoreRequired) {
        try {
            [Environment]::SetEnvironmentVariable('Path', $originalUserPath, 'User')
            $restoredUserPath = [Environment]::GetEnvironmentVariable('Path', 'User')
            if (-not [string]::Equals($restoredUserPath, $originalUserPath, [StringComparison]::Ordinal)) {
                throw 'The original disposable User PATH value was not restored exactly.'
            }
            $userPathRestored = $true
        } catch {
            $userPathRestoreFailure = $_.Exception.Message
        }
    }
}
if ($userPathRestoreRequired) {
    if ($userPathRestored) {
        Write-Output 'PUBLIC_WINDOWS_LIFECYCLE_USER_PATH_RESTORE: PASS exact_original_value=true'
    } else {
        Write-Output "PUBLIC_WINDOWS_LIFECYCLE_USER_PATH_RESTORE: FAIL detail=$userPathRestoreFailure"
        if ($null -eq $failure) { $failure = 'USER_PATH_RESTORE_FAILED' }
    }
}
if ($null -eq $failure -and $null -ne $cleanupFailure) { $failure = $cleanupFailure }
if ($null -ne $failure) {
    Write-Output "PUBLIC_WINDOWS_LIFECYCLE: FAIL reason=$failure"
    if ($null -ne $cleanupFailure) {
        Write-Output "PUBLIC_WINDOWS_LIFECYCLE_CLEANUP: FAIL reason=$cleanupFailure"
    }
    exit 1
}
if (-not $installAttempted -or -not $uninstallAttempted -or -not $uninstallSucceeded) {
    Write-Output 'PUBLIC_WINDOWS_LIFECYCLE: FAIL reason=install/verify/uninstall lifecycle did not complete.'
    exit 1
}
try {
    Remove-Item -LiteralPath $runRoot -Recurse -Force -ErrorAction Stop
} catch {
    Write-Output "PUBLIC_WINDOWS_LIFECYCLE: FAIL reason=fixture cleanup failed under runner temp: $($_.Exception.Message)"
    exit 1
}
Write-Output "PUBLIC_WINDOWS_LIFECYCLE: PASS version=$Version commit=$ExpectedCommit manifest_from_commit=$($installed.Commit) manifest_commit_attests=$($manifestCommitAttests.ToString().ToLowerInvariant()) host=github-hosted-windows disposable_user_path=true user_path_fixture_entries=$($fixtureUserPathEntries.Count) mocked_opencode=true"
