<#
    Provision an OpenCode-created Git worktree from its Olympus-enabled base checkout.
    OpenCode V2 supplies OPENCODE_WORKTREE_BASE and OPENCODE_WORKTREE_PATH to
    Project.Commands.start. This script only copies resources owned by the
    project's verified Olympus install manifest; it never downloads or deletes.
#>
[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Fail([string]$Code, [string]$Message) { throw "$Code`: $Message" }

function Full-Path([string]$Path) {
    $full = [IO.Path]::GetFullPath($Path)
    $root = [IO.Path]::GetPathRoot($full)
    if (-not [string]::Equals($full, $root, [StringComparison]::OrdinalIgnoreCase)) {
        $full = $full.TrimEnd([char[]]@([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar))
    }
    return $full
}

function Git-Output([string]$Directory, [string[]]$Arguments) {
    $output = @(& git -C $Directory @Arguments 2>$null)
    $exitCode = $LASTEXITCODE
    if ($exitCode -ne 0) { Fail 'WORKTREE_SETUP_GIT_FAILED' "git $($Arguments -join ' ') failed in $Directory." }
    return (($output | Out-String).Trim())
}

function Get-Git-Root([string]$Directory) {
    $root = Git-Output $Directory @('rev-parse', '--show-toplevel')
    if (-not $root) { Fail 'WORKTREE_SETUP_NOT_GIT' "No Git worktree root was found for $Directory." }
    return Full-Path $root
}

function Get-Git-Common-Directory([string]$Directory) {
    $root = Get-Git-Root $Directory
    $common = Git-Output $Directory @('rev-parse', '--git-common-dir')
    if (-not [IO.Path]::IsPathFullyQualified($common)) { $common = Join-Path $root $common }
    $common = Full-Path $common
    if (-not (Test-Path -LiteralPath $common -PathType Container)) {
        Fail 'WORKTREE_SETUP_NOT_GIT' "Git common directory is unavailable for $Directory."
    }
    return Full-Path (Resolve-Path -LiteralPath $common -ErrorAction Stop).Path
}

function Normalize-Managed-Path([string]$Path) {
    $relative = $Path.Replace('\', '/')
    if (-not $relative -or [IO.Path]::IsPathRooted($relative) -or
        $relative -match '(^|/)\.\.(/|$)' -or $relative -match '(^|/)\.(?:/|$)' -or
        $relative -match '[:\x00]') {
        Fail 'WORKTREE_SETUP_MANIFEST_INVALID' "Unsafe managed path: $Path"
    }
    $allowed = $relative -ceq 'opencode.jsonc' -or
        $relative -match '^\.opencode/agents/[A-Za-z0-9_-]+\.md$' -or
        $relative -match '^\.opencode/plugins/olympus-activity/(activity\.ts|tui\.tsx)$' -or
        $relative -ceq '.opencode/scripts/olympus-shell-deadline/index.ts' -or
        $relative -ceq '.opencode/scripts/worktree-setup.ps1'
    if (-not $allowed) { Fail 'WORKTREE_SETUP_MANIFEST_INVALID' "Unexpected managed path: $relative" }
    return $relative
}

function Get-Literal-Attributes([string]$Path) {
    try { return [IO.File]::GetAttributes($Path) }
    catch [IO.FileNotFoundException] { return $null }
    catch [IO.DirectoryNotFoundException] { return $null }
}

function Get-Contained-Path([string]$Root, [string]$Relative) {
    $rootPath = Full-Path $Root
    $segments = $Relative -split '/'
    $full = Full-Path (Join-Path $rootPath ($segments -join [IO.Path]::DirectorySeparatorChar))
    $prefix = $rootPath.TrimEnd([char[]]@([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)) + [IO.Path]::DirectorySeparatorChar
    if (-not $full.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) {
        Fail 'WORKTREE_SETUP_PATH_UNSAFE' "Managed path escapes its checkout: $Relative"
    }

    $cursor = $rootPath
    for ($index = 0; $index -lt $segments.Count; $index++) {
        $cursor = Join-Path $cursor $segments[$index]
        $attributes = Get-Literal-Attributes $cursor
        if ($null -eq $attributes) { continue }
        if ($attributes -band [IO.FileAttributes]::ReparsePoint) {
            Fail 'WORKTREE_SETUP_PATH_UNSAFE' "Managed path traverses a reparse point: $Relative"
        }
        if ($index -lt ($segments.Count - 1) -and -not ($attributes -band [IO.FileAttributes]::Directory)) {
            Fail 'WORKTREE_SETUP_PATH_UNSAFE' "Managed parent is not a directory: $Relative"
        }
    }
    return $full
}

function Sha-Bytes([byte[]]$Bytes) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try { ([BitConverter]::ToString($sha.ComputeHash($Bytes))).Replace('-', '').ToLowerInvariant() }
    finally { $sha.Dispose() }
}

function Write-New-File([string]$Path, [byte[]]$Bytes) {
    $parent = Split-Path -Parent $Path
    [IO.Directory]::CreateDirectory($parent) | Out-Null
    $temp = Join-Path $parent ('.olympus-worktree-' + [guid]::NewGuid().ToString('N') + '.tmp')
    try {
        $stream = [IO.File]::Open($temp, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
        try {
            $stream.Write($Bytes, 0, $Bytes.Length)
            $stream.Flush($true)
        } finally { $stream.Dispose() }
        [IO.File]::Move($temp, $Path)
    } finally {
        if (Test-Path -LiteralPath $temp -PathType Leaf) { [IO.File]::Delete($temp) }
    }
}

try {
    if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) {
        Fail 'WORKTREE_SETUP_PLATFORM_UNQUALIFIED' 'This startup command is qualified for OpenCode V2 on Windows.'
    }
    if (-not (Get-Command git -CommandType Application -ErrorAction SilentlyContinue)) {
        Fail 'WORKTREE_SETUP_GIT_UNAVAILABLE' 'Git is required.'
    }
    if (-not $env:OPENCODE_WORKTREE_BASE -or -not $env:OPENCODE_WORKTREE_PATH) {
        Fail 'WORKTREE_SETUP_ENV_MISSING' 'OpenCode must provide OPENCODE_WORKTREE_BASE and OPENCODE_WORKTREE_PATH.'
    }

    $base = Full-Path $env:OPENCODE_WORKTREE_BASE
    $target = Full-Path $env:OPENCODE_WORKTREE_PATH
    if (-not (Test-Path -LiteralPath $base -PathType Container) -or
        -not (Test-Path -LiteralPath $target -PathType Container)) {
        Fail 'WORKTREE_SETUP_DIRECTORY_MISSING' 'The source and destination worktrees must already exist.'
    }
    $base = Get-Git-Root $base
    $target = Get-Git-Root $target
    if ([string]::Equals($base, $target, [StringComparison]::OrdinalIgnoreCase)) {
        Fail 'WORKTREE_SETUP_TARGET_INVALID' 'The source and destination worktrees must be different checkouts.'
    }
    $baseCommon = Get-Git-Common-Directory $base
    $targetCommon = Get-Git-Common-Directory $target
    if (-not [string]::Equals($baseCommon, $targetCommon, [StringComparison]::OrdinalIgnoreCase)) {
        Fail 'WORKTREE_SETUP_TARGET_INVALID' 'The destination is not a linked worktree of the Olympus-enabled source checkout.'
    }

    # Reject the same foreign OpenCode config locations as the bootstrap
    # installer, before calculating or applying any worktree writes.
    foreach ($alternative in @('opencode.json', '.opencode/opencode.json', '.opencode/opencode.jsonc')) {
        if ($null -ne (Get-Literal-Attributes (Get-Contained-Path $target $alternative))) {
            Fail 'WORKTREE_SETUP_CONFLICT' "Foreign OpenCode config exists: $alternative"
        }
    }

    $manifestRelative = '.opencode/orchestrator-install.json'
    foreach ($checkout in @($base, $target)) {
        $codexManifestPath = Get-Contained-Path $checkout '.codex/orchestrator-install.json'
        if ($null -ne (Get-Literal-Attributes $codexManifestPath)) {
            Fail 'WORKTREE_SETUP_MANIFEST_INVALID' "Codex project manifests are unsupported and will not be migrated: $checkout"
        }
    }
    $sourceManifestPath = Get-Contained-Path $base $manifestRelative
    $sourceManifestAttributes = Get-Literal-Attributes $sourceManifestPath
    if ($null -eq $sourceManifestAttributes) {
        Fail 'WORKTREE_SETUP_MANIFEST_MISSING' 'The source checkout has no Olympus project install manifest.'
    }
    if ($sourceManifestAttributes -band [IO.FileAttributes]::Directory) {
        Fail 'WORKTREE_SETUP_MANIFEST_INVALID' 'The source Olympus project install manifest is not a file.'
    }
    try { $manifestText = [IO.File]::ReadAllText($sourceManifestPath); $manifest = $manifestText | ConvertFrom-Json -Depth 100 }
    catch { Fail 'WORKTREE_SETUP_MANIFEST_INVALID' 'The source checkout has an invalid Olympus install manifest.' }
    if ($manifest.schema_version -ne 1 -or [string]$manifest.scope -cne 'project' -or
        $manifest.installed_version -isnot [string] -or [string]::IsNullOrWhiteSpace($manifest.installed_version) -or
        $manifest.installed_from_commit -isnot [string] -or [string]::IsNullOrWhiteSpace($manifest.installed_from_commit) -or
        $null -eq $manifest.managed_files) {
        Fail 'WORKTREE_SETUP_MANIFEST_INVALID' 'A current schema v1 project install manifest is required.'
    }
    if ($manifest.installed_harnesses -isnot [System.Collections.IList]) {
        Fail 'WORKTREE_SETUP_MANIFEST_INVALID' 'installed_harnesses must be an array.'
    }
    $harnesses = @($manifest.installed_harnesses | ForEach-Object { [string]$_ })
    if ($harnesses.Count -ne 1 -or $harnesses[0] -cne 'opencode') {
        Fail 'WORKTREE_SETUP_MANIFEST_INVALID' 'The source manifest must declare only OpenCode.'
    }

    # Installed projects lack Core renderer sources; require the current exact roster.
    $expectedOpenCode = @(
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
        '.opencode/scripts/olympus-shell-deadline/index.ts',
        '.opencode/scripts/worktree-setup.ps1',
        'opencode.jsonc'
    )
    $expected = @($expectedOpenCode)

    $seen = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $payloads = [Collections.Generic.List[object]]::new()
    $setupEntryFound = $false
    foreach ($entry in @($manifest.managed_files)) {
        $relative = Normalize-Managed-Path ([string]$entry.path)
        if ($expected -cnotcontains $relative) {
            Fail 'WORKTREE_SETUP_MANIFEST_INVALID' "Managed path is not in the approved current inventory: $relative"
        }
        if (-not $seen.Add($relative)) { Fail 'WORKTREE_SETUP_MANIFEST_INVALID' "Duplicate managed path: $relative" }
        $expectedHash = ([string]$entry.sha256).ToLowerInvariant()
        if ($expectedHash -notmatch '^[0-9a-f]{64}$') { Fail 'WORKTREE_SETUP_MANIFEST_INVALID' "Invalid SHA-256 for $relative" }
        $sourcePath = Get-Contained-Path $base $relative
        $sourceAttributes = Get-Literal-Attributes $sourcePath
        if ($null -eq $sourceAttributes -or $sourceAttributes -band [IO.FileAttributes]::Directory) {
            Fail 'WORKTREE_SETUP_SOURCE_MISSING' "Managed source file is missing: $relative"
        }
        $bytes = [IO.File]::ReadAllBytes($sourcePath)
        if ((Sha-Bytes $bytes) -cne $expectedHash) {
            Fail 'WORKTREE_SETUP_SOURCE_DRIFT' "Managed source file changed: $relative"
        }
        if ($relative -ceq '.opencode/scripts/worktree-setup.ps1') {
            $executingPath = Full-Path $PSCommandPath
            if (-not [string]::Equals($executingPath, $sourcePath, [StringComparison]::OrdinalIgnoreCase)) {
                Fail 'WORKTREE_SETUP_SOURCE_INVALID' 'The active setup script is not the manifest-owned source copy.'
            }
            $setupEntryFound = $true
        }
        $null = $payloads.Add([pscustomobject]@{ Relative=$relative; Bytes=$bytes; Hash=$expectedHash })
    }
    # An exact approved set with no duplicates must also have every expected entry.
    if ($seen.Count -ne $expected.Count -or -not $setupEntryFound -or 'opencode.jsonc' -notin $seen) {
        Fail 'WORKTREE_SETUP_MANIFEST_INVALID' 'The source manifest does not match the complete approved harness inventory.'
    }

    $manifestBytes = [Text.UTF8Encoding]::new($false).GetBytes($manifestText)
    $manifestHash = Sha-Bytes $manifestBytes
    $destinationManifest = Get-Contained-Path $target $manifestRelative
    $destinationManifestAttributes = Get-Literal-Attributes $destinationManifest
    $destinationOwned = $null -ne $destinationManifestAttributes

    # An existing, byte-identical file is not automatically Olympus-owned.
    # Only a matching manifest already present in this worktree proves ownership.
    if ($destinationOwned) {
        if (($destinationManifestAttributes -band [IO.FileAttributes]::Directory) -or
            (Sha-Bytes ([IO.File]::ReadAllBytes($destinationManifest))) -cne $manifestHash) {
            Fail 'WORKTREE_SETUP_CONFLICT' 'Refusing to use an existing or drifted Olympus manifest.'
        }
    }

    $writes = [Collections.Generic.List[object]]::new()
    foreach ($payload in $payloads) {
        $destination = Get-Contained-Path $target $payload.Relative
        $destinationAttributes = Get-Literal-Attributes $destination
        if ($null -ne $destinationAttributes) {
            if (-not $destinationOwned) {
                Fail 'WORKTREE_SETUP_CONFLICT' "Refusing to adopt an existing file without Olympus ownership: $($payload.Relative)"
            }
            if (($destinationAttributes -band [IO.FileAttributes]::Directory) -or
                (Sha-Bytes ([IO.File]::ReadAllBytes($destination))) -cne $payload.Hash) {
                Fail 'WORKTREE_SETUP_CONFLICT' "Refusing to replace an existing user or drifted file: $($payload.Relative)"
            }
        } else {
            $null = $writes.Add([pscustomobject]@{ Path=$destination; Bytes=$payload.Bytes; Relative=$payload.Relative })
        }
    }

    $created = 0
    if (-not $destinationOwned) {
        # Reserve the fully preflighted inventory before publishing any payload.
        if ($null -ne (Get-Literal-Attributes $destinationManifest)) {
            Fail 'WORKTREE_SETUP_CONFLICT' 'Destination appeared during setup: .opencode/orchestrator-install.json'
        }
        Write-New-File $destinationManifest $manifestBytes
        $created++
    }
    foreach ($write in $writes) {
        # A file appearing after preflight has no verified ownership, even when
        # its bytes match. File.Move independently prevents overwrites.
        $destination = Get-Contained-Path $target $write.Relative
        if ($null -ne (Get-Literal-Attributes $destination)) {
            Fail 'WORKTREE_SETUP_CONFLICT' "Destination appeared during setup: $($write.Relative)"
        }
        Write-New-File $destination $write.Bytes
        $created++
    }

    Write-Output "OLYMPUS_WORKTREE_SETUP: PASS (source=$base; target=$target; created=$created)"
    exit 0
} catch {
    Write-Error $_.Exception.Message
    exit 1
}
