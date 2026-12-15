# Windows-qualified release acquisition; scripts/bootstrap.ps1 owns all target checks.
# OLYMPUS_CLI_RESOURCE_ONLY_UPDATE: 1
# OLYMPUS_CLI_RESOURCE_ONLY_INSTALL: 1
[CmdletBinding()]
param(
    [string]$Version = '',
    [ValidateSet('global')]
    [string]$Scope = 'global',
    [ValidateSet('opencode')]
    [string]$Harness = 'opencode',
    [switch]$DryRun,
    [switch]$VerifyOnly,
    [switch]$Uninstall,
    [switch]$Update,
    [switch]$ResourcesOnly,
    [switch]$Force,
    # Qualification-only source overrides. Source identity is always checked.
    [string]$SourceRoot,
    [string]$SourceArchive
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$owned = $null
$ArchiveGeneratedInventories = @(
    [pscustomobject]@{
        Name = 'current'
        Paths = [string[]]@(
            'opencode.jsonc',
            '.opencode/agents/atlas.md',
            '.opencode/agents/kael.md',
            '.opencode/agents/kovan.md',
            '.opencode/agents/talos.md',
            '.opencode/agents/vera.md',
            '.opencode/agents/veyra.md',
            '.opencode/plugins/olympus-activity/activity.ts',
            '.opencode/plugins/olympus-activity/tui.tsx',
            '.opencode/scripts/worktree-setup.ps1',
            '.opencode/scripts/olympus-shell-deadline/index.ts',
            'docs/HARNESS-CAPABILITIES.md'
        )
    },
    [pscustomobject]@{
        Name = 'historical-v0.15.5'
        Paths = [string[]]@(
            'opencode.jsonc',
            '.opencode/agents/atlas.md',
            '.opencode/agents/helios.md',
            '.opencode/agents/kael.md',
            '.opencode/agents/kovan.md',
            '.opencode/agents/nox.md',
            '.opencode/agents/talos.md',
            '.opencode/agents/thales.md',
            '.opencode/agents/vera.md',
            '.opencode/agents/veyra.md',
            '.opencode/plugins/olympus-activity/activity.ts',
            '.opencode/plugins/olympus-activity/tui.tsx',
            '.opencode/scripts/worktree-setup.ps1',
            '.opencode/scripts/olympus-shell-deadline/index.ts',
            '.opencode/commands/olympus.ultra.md',
            '.opencode/commands/olympus.performance.md',
            '.opencode/commands/olympus.performance-ultra.md',
            'docs/HARNESS-CAPABILITIES.md'
        )
    }
)

function Get-CanonicalProjectVersion([string]$Source) {
    $path = Join-Path $Source '.project-version'
    $item = Get-InstallItemOrNull $path
    if ($null -eq $item) { return [pscustomobject]@{ Found=$false; Value=$null } }
    if ($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'SOURCE_INVALID: Canonical .project-version must be a regular, non-linked file.'
    }
    try { $bytes = [IO.File]::ReadAllBytes($path) }
    catch { throw "SOURCE_INVALID: Cannot read canonical project version: $path" }
    if ($bytes.Length -gt 128 -or @($bytes | Where-Object { $_ -gt 127 }).Count -gt 0) {
        throw 'SOURCE_INVALID: Canonical .project-version must be a small ASCII file.'
    }
    $text = [Text.Encoding]::ASCII.GetString($bytes)
    if ($text.EndsWith("`r`n", [StringComparison]::Ordinal)) {
        $text = $text.Substring(0, $text.Length - 2)
    } elseif ($text.EndsWith("`n", [StringComparison]::Ordinal)) {
        $text = $text.Substring(0, $text.Length - 1)
    }
    if ($text -notmatch '\Av(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-(?:alpha|beta|rc)\.(?:0|[1-9][0-9]*))?\z') {
        throw 'SOURCE_INVALID: Canonical .project-version must be one stable or supported prerelease version line.'
    }
    return [pscustomobject]@{ Found=$true; Value=$text }
}

function Get-OfficialReleaseTag([string]$RequestedVersion) {
    $endpoint = if ($RequestedVersion) {
        "https://api.github.com/repos/Edulynch/OpenCode-OlympusAgents/releases/tags/$([Uri]::EscapeDataString($RequestedVersion))"
    } else {
        'https://api.github.com/repos/Edulynch/OpenCode-OlympusAgents/releases/latest'
    }
    $headers = @{ 'Accept'='application/vnd.github+json'; 'User-Agent'='OlympusAgents-Installer' }
    try {
        $response = Invoke-WebRequest -Uri $endpoint -Headers $headers -ErrorAction Stop
        $releaseJson = [string]$response.Content
        $release = $releaseJson | ConvertFrom-Json -ErrorAction Stop
        $releaseDocument = [System.Text.Json.JsonDocument]::Parse($releaseJson)
    }
    catch { throw "RELEASE_METADATA_UNAVAILABLE: Cannot authenticate the selected published release: $($_.Exception.Message)" }
    # ConvertFrom-Json may coerce ISO strings; restore the unchanged wire token for strict checks.
    $publishedAt = $null
    try {
        if ($releaseDocument.RootElement.ValueKind -eq [System.Text.Json.JsonValueKind]::Object) {
            try {
                $publishedElement = $releaseDocument.RootElement.GetProperty('published_at')
                if ($publishedElement.ValueKind -eq [System.Text.Json.JsonValueKind]::String) {
                    $publishedAtMatch = [regex]::Match(
                        $publishedElement.GetRawText(), '\A"(?<value>[^"\\]*)"\z'
                    )
                    if ($publishedAtMatch.Success) { $publishedAt = $publishedAtMatch.Groups['value'].Value }
                }
            } catch {}
        }
    } finally { $releaseDocument.Dispose() }
    $publishedProperty = $release.PSObject.Properties['published_at']
    if ($null -ne $publishedProperty) { $publishedProperty.Value = $publishedAt }
    $tag = [string]$release.tag_name
    $tagPattern = '\Av(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-(?:alpha|beta|rc)\.(?:0|[1-9][0-9]*))?\z'
    if ($tag -notmatch $tagPattern -or ($RequestedVersion -and $tag -cne $RequestedVersion) -or
        (-not $RequestedVersion -and $tag -match '-(?:alpha|beta|rc)\.')) {
        throw 'RELEASE_METADATA_INVALID: Published release tag is malformed or differs from the requested pin.'
    }
    $isPrerelease = $tag -match '-(?:alpha|beta|rc)\.'
    if ($release.immutable -isnot [bool] -or -not $release.immutable -or
        $release.draft -isnot [bool] -or $release.draft -or
        $release.prerelease -isnot [bool] -or $release.prerelease -ne $isPrerelease -or
        (($release.id -isnot [long]) -and ($release.id -isnot [int])) -or $release.id -le 0 -or
        $release.html_url -cne "https://github.com/Edulynch/OpenCode-OlympusAgents/releases/tag/$tag") {
        throw 'RELEASE_METADATA_INVALID: Published release metadata does not authenticate the selected tag.'
    }
    $published = [DateTimeOffset]::MinValue
    if ($release.published_at -isnot [string] -or
        $release.published_at -notmatch '^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,7})?(?:Z|[+-]\d{2}:\d{2})$' -or
        -not [DateTimeOffset]::TryParse(
            $release.published_at,
            [Globalization.CultureInfo]::InvariantCulture,
            [Globalization.DateTimeStyles]::None,
            [ref]$published
        ) -or $published -gt [DateTimeOffset]::UtcNow.AddMinutes(5)) {
        throw 'RELEASE_METADATA_INVALID: Published release timestamp is missing, invalid, or in the future.'
    }
    return $tag
}

function Get-DeclaredReleaseVersion([string]$Source) {
    $scriptPath = Join-Path $Source 'install.ps1'
    if (-not (Test-Path -LiteralPath $scriptPath -PathType Leaf)) {
        throw 'SOURCE_INVALID: Release source has no install.ps1 identity.'
    }
    $text = [IO.File]::ReadAllText($scriptPath)
    $projectVersion = Get-CanonicalProjectVersion $Source
    $defaultMatch = [regex]::Match($text, '(?m)^\s*\[string\]\$Version\s*=\s*''([^'']*)''\s*,?\s*$')
    $releaseMatch = [regex]::Match($text, '(?m)^\s*\$ReleaseVersion\s*=\s*''([^'']+)''\s*(?:#.*)?$')
    if (-not $projectVersion.Found) {
        throw 'SOURCE_INVALID: Canonical .project-version is required.'
    }
    if (($releaseMatch.Success -and $releaseMatch.Groups[1].Value -cne $projectVersion.Value) -or
        ($defaultMatch.Success -and $defaultMatch.Groups[1].Value -and
            $defaultMatch.Groups[1].Value -cne $projectVersion.Value)) {
        throw 'SOURCE_VERSION_MISMATCH: Canonical project version contradicts an installer marker.'
    }
    return $projectVersion.Value
}

function Compare-ReleaseTag([string]$Left, [string]$Right) {
    $pattern = '^v(?<major>0|[1-9][0-9]*)\.(?<minor>0|[1-9][0-9]*)\.(?<patch>0|[1-9][0-9]*)(?:-(?<stage>alpha|beta|rc)\.(?<sequence>0|[1-9][0-9]*))?$'
    $a = [regex]::Match($Left, $pattern)
    $b = [regex]::Match($Right, $pattern)
    if (-not $a.Success -or -not $b.Success) { throw 'CLI_VERSION_UNKNOWN: Cannot compare an unrecognized Olympus release tag.' }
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

function ConvertFrom-UvToolVersion([string]$Version) {
    $match = [regex]::Match(
        $Version,
        '\Av?(?<major>0|[1-9][0-9]*)\.(?<minor>0|[1-9][0-9]*)\.(?<patch>0|[1-9][0-9]*)(?:(?<stage>a|b|rc)(?<sequence>0|[1-9][0-9]*))?\z'
    )
    if (-not $match.Success) { throw 'CLI_VERSION_UNKNOWN: uv reports an unsupported Olympus CLI version.' }
    $tag = "v$($match.Groups['major'].Value).$($match.Groups['minor'].Value).$($match.Groups['patch'].Value)"
    if ($match.Groups['stage'].Success) {
        $stage = switch ($match.Groups['stage'].Value) {
            'a' { 'alpha' }
            'b' { 'beta' }
            'rc' { 'rc' }
        }
        $tag += "-$stage.$($match.Groups['sequence'].Value)"
    }
    return $tag
}

function Get-UvToolVersion([string]$Uv) {
    $output = (& $Uv tool list 2>&1 | Out-String)
    if ($LASTEXITCODE -ne 0) { throw "UV_TOOL_LIST_FAILED: uv tool list exited $LASTEXITCODE. $($output.Trim())" }
    $lines = @($output -split '\r?\n' | Where-Object { $_ -match '^\s*olympusagents(?:\s|$)' })
    if ($lines.Count -eq 0) { return $null }
    if ($lines.Count -ne 1) { throw 'CLI_VERSION_UNKNOWN: uv reported duplicate Olympus CLI tools.' }
    $match = [regex]::Match($lines[0], '^\s*olympusagents\s+v?(?<version>\S+)\s*$')
    if (-not $match.Success) { throw 'CLI_VERSION_UNKNOWN: uv did not report the installed Olympus CLI version.' }
    return ConvertFrom-UvToolVersion $match.Groups['version'].Value
}

function Set-UpGlobalCli([string]$Source, [string]$Version, [string]$Action,
                         [bool]$ValidateOnly = $false) {
    $uv = Get-Command uv -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($null -eq $uv) { throw 'UV_REQUIRED: Install uv and rerun the Olympus CLI operation; no Python or PATH changes were attempted.' }
    if ($Action -eq 'uninstall') {
        $installedVersion = Get-UvToolVersion $uv.Source
        if ($ValidateOnly) {
            Write-Output 'UV_TOOL_UNINSTALL: VALIDATED uv availability and tool state; no files or PATH entries changed.'
            return
        }
        if ($null -ne $installedVersion) {
            & $uv.Source tool uninstall olympusagents
            $uvExitCode = $LASTEXITCODE
            if ($uvExitCode -ne 0) { throw "UV_TOOL_UNINSTALL_FAILED: uv tool uninstall exited $uvExitCode." }
            if ($null -ne (Get-UvToolVersion $uv.Source)) {
                throw 'UV_TOOL_UNINSTALL_FAILED: uv still reports olympusagents after uninstall.'
            }
            Write-Output 'OLYMPUS_CLI: UNINSTALLED by uv.'
        } else {
            Write-Output 'OLYMPUS_CLI: NOT_INSTALLED (uv reports no olympusagents tool).'
        }
        return
    }

    $pyproject = Join-Path $Source 'pyproject.toml'
    $metadataItem = Get-InstallItemOrNull $pyproject
    if ($null -eq $metadataItem -or $metadataItem.PSIsContainer -or
        ($metadataItem.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'SOURCE_INVALID: The uv CLI package metadata is missing or unsafe in the verified release source.'
    }
    $projectText = [IO.File]::ReadAllText($pyproject)
    if ($projectText -notmatch '(?m)^\[project\]\s*$' -or
        $projectText -notmatch '(?m)^\s*name\s*=\s*["'']olympusagents["'']\s*$' -or
        $projectText -notmatch '(?m)^\s*dynamic\s*=\s*\[\s*["'']version["'']\s*\]\s*$' -or
        $projectText -notmatch '(?m)^\s*version\s*=\s*\{\s*file\s*=\s*["'']\.project-version["'']\s*\}\s*$' -or
        $projectText -notmatch '(?m)^\[project\.scripts\]\s*$' -or
        $projectText -notmatch '(?m)^\s*olympus\s*=\s*["'']olympus\.cli:main["'']\s*$') {
        throw 'SOURCE_INVALID: The verified release does not declare the expected olympusagents CLI package.'
    }
    $installedVersion = Get-UvToolVersion $uv.Source
    if ($installedVersion -and (Compare-ReleaseTag $Version $installedVersion) -lt 0) {
        throw "CLI_NO_DOWNGRADE: Refusing to replace uv-managed Olympus $installedVersion with older release $Version."
    }
    if ($ValidateOnly) {
        Write-Output 'UV_TOOL_INSTALL: VALIDATED release source and uv tool target; no files or PATH entries changed.'
        return
    }

    $uvArgs = @('tool','install', $Source)
    & $uv.Source @uvArgs
    $uvExitCode = $LASTEXITCODE
    if ($uvExitCode -ne 0) { throw "UV_TOOL_INSTALL_FAILED: uv tool install exited $uvExitCode." }
    $installedVersion = Get-UvToolVersion $uv.Source
    if ($installedVersion -cne $Version) {
        throw "UV_TOOL_INSTALL_UNCONFIRMED: uv reports '$installedVersion' after installing release $Version."
    }
    Write-Output "OLYMPUS_CLI: INSTALLED by uv ($Version)."
}

function Assert-ArchiveTag([string]$RootName, [string]$RequestedVersion) {
    # GitHub's generated archive directory may omit the tag's leading v.
    $withoutV = $RequestedVersion.Substring(1)
    $acceptedRoots = @("OpenCode-OlympusAgents-$RequestedVersion", "OpenCode-OlympusAgents-$withoutV")
    if (@($acceptedRoots | Where-Object { $_ -ceq $RootName }).Count -ne 1) {
        throw "SOURCE_VERSION_MISMATCH: Archive root '$RootName' does not identify requested tag '$RequestedVersion'."
    }
}

function Get-InstallItemOrNull([string]$Path) {
    try { return Get-Item -LiteralPath $Path -Force -ErrorAction Stop }
    catch {
        if ($_.Exception -is [Management.Automation.ItemNotFoundException] -and
            $_.FullyQualifiedErrorId -like 'PathNotFound,*') { return $null }
        throw "SOURCE_PATH_INSPECTION_FAILED: Cannot inspect '$Path': $($_.Exception.Message)"
    }
}

function Assert-ContainedInstallPath([string]$Boundary, [string]$Root, [string]$Relative, [string]$Kind) {
    if ($Kind -notin @('File','Directory')) { throw 'SOURCE_RENDER_PATH_UNSAFE: Invalid path kind.' }
    $boundaryFull = [IO.Path]::GetFullPath($Boundary)
    $rootFull = [IO.Path]::GetFullPath($Root)
    $boundaryPrefix = $boundaryFull.TrimEnd([char[]]@('\','/')) + [IO.Path]::DirectorySeparatorChar
    if ((-not [string]::Equals($rootFull, $boundaryFull, [StringComparison]::OrdinalIgnoreCase) -and
            -not $rootFull.StartsWith($boundaryPrefix, [StringComparison]::OrdinalIgnoreCase)) -or
        ($Relative -and ([IO.Path]::IsPathRooted($Relative) -or
            $Relative -match '(^|[\\/])\.\.?([\\/]|$)'))) {
        throw 'SOURCE_RENDER_PATH_UNSAFE: Render path is outside its owned directory.'
    }
    $relativePath = if ($Relative) { $Relative -replace '/', [IO.Path]::DirectorySeparatorChar } else { '' }
    $targetPath = if ($relativePath) { Join-Path $rootFull $relativePath } else { $rootFull }
    $full = [IO.Path]::GetFullPath($targetPath)
    if (-not $full.StartsWith($boundaryPrefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'SOURCE_RENDER_PATH_UNSAFE: Render path escapes its owned directory.'
    }
    foreach ($directory in @($boundaryFull, $rootFull)) {
        $item = Get-InstallItemOrNull $directory
        if ($null -eq $item -or -not $item.PSIsContainer -or
            ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "SOURCE_RENDER_PATH_UNSAFE: Render directory is missing, not a directory, or a reparse point: $directory"
        }
    }
    $volume = [IO.Path]::GetPathRoot($full)
    $parts = @($full.Substring($volume.Length) -split '[\\/]' | Where-Object { $_ })
    $cursor = $volume
    for ($index = 0; $index -lt $parts.Count; $index++) {
        $cursor = Join-Path $cursor $parts[$index]
        $item = Get-InstallItemOrNull $cursor
        if ($null -eq $item) { continue }
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw "SOURCE_RENDER_PATH_UNSAFE: Render path traverses a reparse point: $cursor"
        }
        $isLeaf = $index -eq ($parts.Count - 1)
        if ((-not $isLeaf -or $Kind -eq 'Directory') -and -not $item.PSIsContainer) {
            throw "SOURCE_RENDER_PATH_UNSAFE: Render path has a non-directory component: $cursor"
        }
        if ($isLeaf -and $Kind -eq 'File' -and $item.PSIsContainer) {
            throw "SOURCE_RENDER_PATH_UNSAFE: Render output is a directory: $cursor"
        }
    }
    return $full
}

function Get-ArchiveRenderInventory([string]$Boundary, [string]$Root) {
    [void](Assert-ContainedInstallPath $Boundary $Root '' 'Directory')
    $prefix = [IO.Path]::GetFullPath($Root).TrimEnd([char[]]@('\','/')) + [IO.Path]::DirectorySeparatorChar
    $files = @{}
    $directories = [System.Collections.Generic.List[string]]::new()
    foreach ($item in @(Get-ChildItem -LiteralPath $Root -Force -Recurse -ErrorAction Stop)) {
        $relative = $item.FullName.Substring($prefix.Length).Replace('\','/')
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw "SOURCE_RENDER_STAGE_INVALID: Stage contains a reparse point: $relative"
        }
        if ($item.PSIsContainer) {
            [void](Assert-ContainedInstallPath $Boundary $Root $relative 'Directory')
            $directories.Add($relative)
        } else {
            $path = Assert-ContainedInstallPath $Boundary $Root $relative 'File'
            $files[$relative] = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
        }
    }
    return [pscustomobject]@{ Files=$files; Directories=@($directories.ToArray()) }
}

function Get-ArchiveGeneratedDirectories([string[]]$Paths) {
    $directories = @{}
    foreach ($relative in $Paths) {
        $parent = Split-Path -Parent ($relative -replace '/', [IO.Path]::DirectorySeparatorChar)
        while ($parent) {
            $directories[$parent.Replace('\','/')] = $true
            $parent = Split-Path -Parent $parent
        }
    }
    return @($directories.Keys | Sort-Object)
}

function Resolve-Python311 {
    foreach ($name in @('python3.11','python3','python.exe','python')) {
        $command = Get-Command $name -CommandType Application -ErrorAction SilentlyContinue |
            Select-Object -First 1
        if ($null -eq $command) { continue }
        try {
            & $command.Source -B -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>$null
            if ($LASTEXITCODE -eq 0) { return $command.Source }
        } catch {}
    }
    throw 'PYTHON_UNAVAILABLE: Python 3.11+ is required to render tag-archive installs; no environment or package installation was attempted.'
}

function Invoke-ArchiveRender([string]$Source, [string]$OwnedRoot) {
    $python = Resolve-Python311
    $renderer = Assert-ContainedInstallPath $OwnedRoot $Source 'scripts/render_harnesses.py' 'File'
    if (-not (Test-Path -LiteralPath $renderer -PathType Leaf)) {
        throw 'SOURCE_INVALID: Release archive is missing scripts/render_harnesses.py.'
    }
    $stage = Join-Path $OwnedRoot 'render-stage'
    [void](Assert-ContainedInstallPath $OwnedRoot $OwnedRoot 'render-stage' 'Directory')
    [IO.Directory]::CreateDirectory($stage) | Out-Null
    [void](Assert-ContainedInstallPath $OwnedRoot $OwnedRoot 'render-stage' 'Directory')
    $renderOutput = (& $python -B $renderer render --harness opencode --root $Source --output-root $stage 2>&1 | Out-String)
    $renderCode = $LASTEXITCODE
    if ($renderCode -ne 0) {
        throw "SOURCE_RENDERER_FAILED: Rendering archive sources exited $renderCode. $($renderOutput.Trim())"
    }

    $rendered = Get-ArchiveRenderInventory $OwnedRoot $stage
    $actualPaths = @($rendered.Files.Keys | Sort-Object)
    $matchedInventories = @()
    foreach ($candidate in $ArchiveGeneratedInventories) {
        $candidatePaths = @($candidate.Paths | Sort-Object)
        if ($actualPaths.Count -eq $candidatePaths.Count -and
            [string]::Join("`n", [string[]]$actualPaths) -ceq
                [string]::Join("`n", [string[]]$candidatePaths)) {
            $matchedInventories += $candidate
        }
    }
    if ($matchedInventories.Count -ne 1) {
        throw 'SOURCE_RENDER_STAGE_INVALID: Renderer stage inventory does not match one exact supported generated-file inventory.'
    }
    $expectedPaths = @($matchedInventories[0].Paths | Sort-Object)
    $expectedDirectories = @(Get-ArchiveGeneratedDirectories $expectedPaths)
    $actualDirectories = @($rendered.Directories | Sort-Object)
    if ([string]::Join("`n", [string[]]$actualDirectories) -cne
            [string]::Join("`n", [string[]]$expectedDirectories)) {
        throw "SOURCE_RENDER_STAGE_INVALID: Renderer stage directory inventory does not match the exact '$($matchedInventories[0].Name)' file inventory. $($renderOutput.Trim())"
    }

    $checkOutput = (& $python -B $renderer check --harness opencode --root $Source --output-root $stage 2>&1 | Out-String)
    $checkCode = $LASTEXITCODE
    $checked = Get-ArchiveRenderInventory $OwnedRoot $stage
    $checkedPaths = @($checked.Files.Keys | Sort-Object)
    $stageUnchanged = [string]::Join("`n", [string[]]$checkedPaths) -ceq
        [string]::Join("`n", [string[]]$expectedPaths)
    foreach ($relative in $expectedPaths) {
        if (-not $checked.Files.ContainsKey($relative) -or
            $checked.Files[$relative] -cne $rendered.Files[$relative]) { $stageUnchanged = $false }
    }
    if ($checkCode -ne 0 -or
        $checkOutput -notmatch "HARNESS_RENDER_CHECK: PASS \(opencode; $($expectedPaths.Count) managed output\(s\); read-only\)" -or
        -not $stageUnchanged -or
        [string]::Join("`n", [string[]]@($checked.Directories | Sort-Object)) -cne
            [string]::Join("`n", [string[]]$expectedDirectories)) {
        throw "SOURCE_RENDERER_CHECK_FAILED: Rendered archive stage failed its read-only inventory check. $($checkOutput.Trim())"
    }

    foreach ($relative in $expectedPaths) {
        $stageFile = Assert-ContainedInstallPath $OwnedRoot $stage $relative 'File'
        $destination = Assert-ContainedInstallPath $OwnedRoot $Source $relative 'File'
        $parentRelative = Split-Path -Parent ($relative -replace '/', [IO.Path]::DirectorySeparatorChar)
        if ($parentRelative) {
            $parent = Assert-ContainedInstallPath $OwnedRoot $Source $parentRelative 'Directory'
            [IO.Directory]::CreateDirectory($parent) | Out-Null
            [void](Assert-ContainedInstallPath $OwnedRoot $Source $parentRelative 'Directory')
        }
        $destination = Assert-ContainedInstallPath $OwnedRoot $Source $relative 'File'
        $temporaryName = '.olympus-render-' + [guid]::NewGuid().ToString('N') + '.tmp'
        $temporaryRelative = if ($parentRelative) { Join-Path $parentRelative $temporaryName } else { $temporaryName }
        $temporary = Assert-ContainedInstallPath $OwnedRoot $Source $temporaryRelative 'File'
        $backup = $null
        try {
            [IO.File]::Copy($stageFile, $temporary)
            if ((Get-FileHash -LiteralPath $temporary -Algorithm SHA256).Hash.ToLowerInvariant() -cne
                $rendered.Files[$relative]) {
                throw "SOURCE_RENDER_COPY_FAILED: Staged bytes changed while copying '$relative'."
            }
            $existing = Get-InstallItemOrNull $destination
            if ($null -ne $existing) {
                [void](Assert-ContainedInstallPath $OwnedRoot $Source $relative 'File')
                $backupName = '.olympus-render-' + [guid]::NewGuid().ToString('N') + '.bak'
                $backupRelative = if ($parentRelative) { Join-Path $parentRelative $backupName } else { $backupName }
                $backup = Assert-ContainedInstallPath $OwnedRoot $Source $backupRelative 'File'
                if ($null -ne (Get-InstallItemOrNull $backup)) {
                    throw "SOURCE_RENDER_COPY_FAILED: Temporary backup path already exists for '$relative'."
                }
                [IO.File]::Replace($temporary, $destination, $backup)
                [IO.File]::Delete($backup)
            } else {
                [IO.File]::Move($temporary, $destination)
            }
            if ((Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash.ToLowerInvariant() -cne
                $rendered.Files[$relative]) {
                throw "SOURCE_RENDER_COPY_FAILED: Destination bytes do not match the verified render for '$relative'."
            }
        } finally {
            $temporaryItem = Get-InstallItemOrNull $temporary
            if ($null -ne $temporaryItem) {
                [void](Assert-ContainedInstallPath $OwnedRoot $Source $temporaryRelative 'File')
                [IO.File]::Delete($temporary)
            }
            if ($backup) {
                $backupItem = Get-InstallItemOrNull $backup
                if ($null -ne $backupItem) {
                    [void](Assert-ContainedInstallPath $OwnedRoot $Source $backupRelative 'File')
                    [IO.File]::Delete($backup)
                }
            }
        }
    }
    Write-Output "OLYMPUS_SOURCE_RENDER: PASS ($($expectedPaths.Count) generated files; isolated stage checked read-only before install)"
}

try {
    if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) { throw 'PLATFORM_UNQUALIFIED: Olympus installer is Windows-qualified only.' }
    $versionPattern = '^v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-(?:alpha|beta|rc)\.(?:0|[1-9][0-9]*))?$'
    if ($Version -and $Version -notmatch $versionPattern) { throw 'VERSION_INVALID: Requested release version is malformed.' }
    if ($Version -cne $Version.Trim()) { throw 'VERSION_INVALID: Whitespace is not allowed.' }
    if ($VerifyOnly -and $DryRun) { throw 'VERIFY_MODE_INVALID: -VerifyOnly and -DryRun cannot be combined.' }
    if ($VerifyOnly -and $Uninstall) { throw 'VERIFY_MODE_INVALID: -VerifyOnly and -Uninstall cannot be combined.' }
    if ($Force -and ($Uninstall -or $DryRun -or $VerifyOnly)) {
        throw 'UPDATE_FORCE_MODE_INVALID: -Force cannot be combined with uninstall, dry-run, or VerifyOnly.'
    }
    if ($Force) { $Update = $true }
    if ($Update -and ($Uninstall -or $DryRun -or $VerifyOnly)) {
        throw 'UPDATE_MODE_INVALID: -Update cannot be combined with uninstall, dry-run, or VerifyOnly.'
    }
    if ($ResourcesOnly -and ($Uninstall -or $VerifyOnly)) {
        throw 'RESOURCE_ONLY_MODE_INVALID: -ResourcesOnly is available only for install or update.'
    }
    if ($SourceRoot -and $SourceArchive) { throw 'SOURCE_INVALID: Select only one qualification source override.' }

    $pwsh = Get-Command pwsh -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $pwsh) { throw 'OLYMPUS_REQUIRES_POWERSHELL_7: PowerShell 7 (pwsh) is required. Install PowerShell 7 and run this command again.' }

    $origin = ''
    if ($SourceRoot) {
        $source = (Resolve-Path -LiteralPath $SourceRoot -ErrorAction Stop).Path
        if (-not (Test-Path -LiteralPath $source -PathType Container)) { throw 'SOURCE_INVALID: SourceRoot must be a directory.' }
        if (-not $Version) { $Version = Get-DeclaredReleaseVersion $source }
        $origin = 'LOCAL_SOURCE'
    } else {
        if ($SourceArchive -and -not $Version) {
            throw 'VERSION_REQUIRED: -SourceArchive requires an explicit release version.'
        }
        if (-not $SourceArchive) {
            $Version = Get-OfficialReleaseTag $Version
        }
        $tempBase = Join-Path ([IO.Path]::GetFullPath([IO.Path]::GetTempPath())) 'opencode'
        [IO.Directory]::CreateDirectory($tempBase) | Out-Null
        $owned = Join-Path $tempBase ('olympus-install-' + [guid]::NewGuid().ToString('N'))
        [IO.Directory]::CreateDirectory($owned) | Out-Null
        $archive = Join-Path $owned 'release.zip'
        $expanded = Join-Path $owned 'expanded'

        if ($SourceArchive) {
            $archive = (Resolve-Path -LiteralPath $SourceArchive -ErrorAction Stop).Path
            if (-not (Test-Path -LiteralPath $archive -PathType Leaf)) { throw 'SOURCE_INVALID: SourceArchive must be a file.' }
            $origin = 'LOCAL_ARCHIVE'
        } else {
            # The immutable requested release tag is the sole remote source.
            $url = "https://github.com/Edulynch/OpenCode-OlympusAgents/archive/refs/tags/$Version.zip"
            Invoke-WebRequest -Uri $url -OutFile $archive -ErrorAction Stop
            $origin = 'REMOTE_ARCHIVE'
        }

        Expand-Archive -LiteralPath $archive -DestinationPath $expanded -ErrorAction Stop
        $entries = @(Get-ChildItem -LiteralPath $expanded -Force)
        if ($entries.Count -ne 1 -or -not $entries[0].PSIsContainer) { throw 'SOURCE_INVALID: Release archive has no single source root.' }
        Assert-ArchiveTag $entries[0].Name $Version
        $source = $entries[0].FullName
    }

    $resolvedVersion = Get-DeclaredReleaseVersion $source
    if ($resolvedVersion -cne $Version) {
        throw "SOURCE_VERSION_MISMATCH: requested '$Version' but resolved source reports '$resolvedVersion'."
    }
    $bootstrap = Join-Path $source 'scripts/bootstrap.ps1'
    if (-not (Test-Path -LiteralPath $bootstrap -PathType Leaf)) { throw 'SOURCE_INVALID: Release source has no bootstrap script.' }
    if (-not ($Update -and $env:OLYMPUS_UPDATE_COMPACT -ceq '1')) {
        Write-Output "OLYMPUS_SOURCE: requested=$Version resolved=$resolvedVersion origin=$origin"
    }

    if ($Uninstall -and $DryRun) { throw 'UNINSTALL_MODE_INVALID: -Uninstall and -DryRun cannot be combined.' }
    $globalScript = Join-Path $source 'scripts/global-install.ps1'
    if (-not (Test-Path -LiteralPath $globalScript -PathType Leaf)) { throw 'SOURCE_INVALID: Global installer is missing.' }
    if ($origin -in @('LOCAL_ARCHIVE','REMOTE_ARCHIVE') -and -not $Uninstall) {
        Invoke-ArchiveRender -Source $source -OwnedRoot $owned
    }
    $globalArgs = @('-NoProfile', '-File', $globalScript, '-Harness', 'opencode', '-SourceVersion', $resolvedVersion)
    if ($VerifyOnly) { $globalArgs += '-VerifyOnly' }
    if ($DryRun) { $globalArgs += '-DryRun' }
    if ($Uninstall) { $globalArgs += '-Uninstall' }
    if ($Update) { $globalArgs += '-Update' }
    if ($Force) { $globalArgs += '-Force' }
    if (-not $DryRun -and -not $VerifyOnly -and -not $ResourcesOnly) {
        $cliAction = if ($Uninstall) { 'uninstall' } else { 'install' }
        Set-UpGlobalCli -Source $source -Version $resolvedVersion -Action $cliAction -ValidateOnly $true
    }
    & $pwsh.Source @globalArgs
    if ($LASTEXITCODE -ne 0) { throw "GLOBAL_BOOTSTRAP_FAILED: global installer exited $LASTEXITCODE." }
    if (-not $DryRun -and -not $VerifyOnly -and -not $ResourcesOnly) {
        $cliAction = if ($Uninstall) { 'uninstall' } else { 'install' }
        Set-UpGlobalCli -Source $source -Version $resolvedVersion -Action $cliAction
    }
    exit 0
} catch {
    if ($VerifyOnly) {
        $message = $_.Exception.Message
        $reason = if ($message -match '^([A-Z][A-Z0-9_]+):') { $Matches[1] } else { 'VERIFY_FAILED' }
        Write-Output "OLYMPUS_VERIFY: $Version FAIL"
        Write-Output "OLYMPUS_VERIFY_REASON: $reason"
        Write-Output "OLYMPUS_VERIFY_DETAIL: $message"
    }
    Write-Error $_.Exception.Message
    exit 1
} finally {
    # Only the unique directory allocated above is owned by this installer.
    if ($owned -and (Test-Path -LiteralPath $owned)) {
        Remove-Item -LiteralPath $owned -Recurse -Force
    }
}
