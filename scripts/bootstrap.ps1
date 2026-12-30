[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$Target,
    [ValidateSet('opencode')]
    [string]$Harness = 'opencode',
    [string]$SourceVersion = 'local',
    [switch]$DryRun,
    [switch]$VerifyOnly,
    [switch]$Update
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$SourceRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot ".."))
$Utf8NoBom = [Text.UTF8Encoding]::new($false)
# One notice per exact model ID per installer invocation; all validation still runs.
$script:WarnedCatalogModels = [System.Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
. (Join-Path $PSScriptRoot 'model-catalog.ps1')
$OpenCodeManifestRel = '.opencode/orchestrator-install.json'
$CurrentOpenCodeRoles = @('atlas', 'kael', 'kovan', 'talos', 'vera', 'veyra')
$ProjectRosterMigrationVersion = 'v0.16.5'
$RetiredProjectAgentPaths = @('.opencode/agents/helios.md', '.opencode/agents/nox.md', '.opencode/agents/thales.md')
$script:IsProjectRosterMigration = $false
$ManifestRel = $null
$CurrentManifestRel = $null
$SelectedHarnesses = @()
$OpenCodeGenerated = @{}
$GeneratedByHarness = @{}
$Managed = @()
$OpenCodeManaged = @()
$ExistingHarnesses = @()
$InstalledHarnesses = @()
$ExistingEntries = @()
$AllContent = [ordered]@{}
$ModifiedManagedAgents = @()
$ConfirmedModifiedAgentPaths = @()
$writerLock = $null
$manifestPathSnapshot = $null
$manifestHashSnapshot = $null
$PathComparison = if ([Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT) {
    [StringComparison]::OrdinalIgnoreCase
} else {
    [StringComparison]::Ordinal
}
if ($SourceVersion -cne 'local' -and $SourceVersion -notmatch '^v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-(?:alpha|beta|rc)\.(?:0|[1-9][0-9]*))?$') {
    throw 'SOURCE_VERSION_INVALID: Expected an Olympus SemVer release or local.'
}
$RetiredOpenCodeResources = @('.opencode/agents/sorin.md', '.opencode/agents/maintenance.md',
    '.opencode/agents/aegis.md', '.opencode/agents/orin.md', '.opencode/agents/argus.md',
    '.opencode/agents/helios.md', '.opencode/agents/nox.md', '.opencode/agents/thales.md',
    '.opencode/commands/maintain.md')

function Fail([string]$Code, [string]$Message) { throw "$Code`: $Message" }
function Rel([string]$Path) { ($Path -replace "\\", "/").TrimStart([char[]]@('/')) }
function Has-Cmd([string]$Name) { $null -ne (Get-Command $Name -ErrorAction SilentlyContinue) }

function Assert-No-Config-Recovery([string]$Repo) {
    $pendingPath = Join-Path $Repo '.olympus-cli-config-apply'
    try { $pending = Get-Item -LiteralPath $pendingPath -Force -ErrorAction Stop }
    catch {
        if ($_.CategoryInfo.Category -eq 'ObjectNotFound') { return }
        Fail 'CONFIG_RECOVERY_PENDING' "Cannot safely inspect project recovery state: $($_.Exception.Message)"
    }
    if ($null -ne $pending) {
        Fail 'CONFIG_RECOVERY_PENDING' 'A project config/settings transaction is pending; recover it explicitly before installing or updating.'
    }
}

$ReparseTagCache = @{}

function Normalize-Path([string]$Path) {
    $full = [IO.Path]::GetFullPath($Path)
    $root = [IO.Path]::GetPathRoot($full)
    if (-not [string]::Equals($full, $root, $PathComparison)) {
        $full = $full.TrimEnd([char[]]@([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar))
    }
    return $full
}

function Get-ReparseTag([string]$Path) {
    $full = Normalize-Path $Path
    if ($ReparseTagCache.ContainsKey($full)) { return [uint32]$ReparseTagCache[$full] }
    $fsutil = Get-Command fsutil.exe -ErrorAction SilentlyContinue
    if (-not $fsutil) { throw ('REPARSE_PATH_UNVERIFIABLE: fsutil.exe is unavailable for ' + $full) }
    $output = & $fsutil.Source reparsepoint query $full 2>&1
    $exitCode = $LASTEXITCODE
    $match = [regex]::Match(($output | Out-String), '(?i)0x([0-9a-f]{8})')
    if ($exitCode -ne 0 -or -not $match.Success) {
        throw ('REPARSE_PATH_UNVERIFIABLE: cannot read the reparse tag for ' + $full)
    }
    $tag = [Convert]::ToUInt32($match.Groups[1].Value, 16)
    $ReparseTagCache[$full] = $tag
    return $tag
}

function Resolve-PhysicalPath([string]$Path) {
    $full = Normalize-Path $Path
    $volumeRoot = [IO.Path]::GetPathRoot($full)
    $parts = $full.Substring($volumeRoot.Length).Split(
        [char[]]@([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar),
        [StringSplitOptions]::RemoveEmptyEntries)
    $current = $volumeRoot
    for ($i = 0; $i -lt $parts.Count; $i++) {
        $next = Join-Path $current $parts[$i]
        $entry = Get-Item -LiteralPath $next -Force -ErrorAction SilentlyContinue
        if ($null -eq $entry) {
            $remaining = @()
            for ($j = $i; $j -lt $parts.Count; $j++) { $remaining += $parts[$j] }
            $current = Join-Path $current ($remaining -join [IO.Path]::DirectorySeparatorChar)
            break
        }
        $isLink = [bool]($entry.Attributes -band [IO.FileAttributes]::ReparsePoint)
        if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT -and
            $null -ne $entry.PSObject.Properties['LinkTarget'] -and $entry.LinkTarget) {
            $isLink = $true
        }
        if ($isLink) {
            if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) {
                try { $resolved = $entry.ResolveLinkTarget($true) }
                catch { throw ('SYMLINK_PATH_UNVERIFIABLE: cannot resolve ' + $next + ': ' + $_.Exception.Message) }
                if ($null -eq $resolved) { throw ('SYMLINK_PATH_UNVERIFIABLE: no target for ' + $next) }
                $current = Normalize-Path $resolved.FullName
            } else {
                $tag = Get-ReparseTag $next
                if (($tag -band [uint32]0x20000000) -ne 0) {
                    try { $resolved = $entry.ResolveLinkTarget($true) }
                    catch { throw ('REPARSE_PATH_UNVERIFIABLE: cannot resolve ' + $next + ': ' + $_.Exception.Message) }
                    if ($null -eq $resolved) { throw ('REPARSE_PATH_UNVERIFIABLE: no redirect target for ' + $next) }
                    $current = Normalize-Path $resolved.FullName
                } else {
                    # Cloud Files and other non-name-surrogate reparse tags annotate files;
                    # they do not redirect path traversal.
                    $current = Normalize-Path $entry.FullName
                }
            }
        } else {
            $current = Normalize-Path $entry.FullName
        }
    }
    return Normalize-Path $current
}

function Path-Is-Within([string]$Candidate, [string]$Base, [switch]$AllowEqual) {
    $candidatePath = Resolve-PhysicalPath $Candidate
    $basePath = Resolve-PhysicalPath $Base
    if ([string]::Equals($candidatePath, $basePath, $PathComparison)) { return [bool]$AllowEqual }
    $prefix = if ($basePath.EndsWith([IO.Path]::DirectorySeparatorChar)) { $basePath } else { $basePath + [IO.Path]::DirectorySeparatorChar }
    return $candidatePath.StartsWith($prefix, $PathComparison)
}

function Canonical-Dir([string]$Path) {
    $resolved = (Resolve-Path -LiteralPath $Path -ErrorAction Stop).Path
    $item = Get-Item -LiteralPath $resolved -Force
    if (-not $item.PSIsContainer) { Fail "TARGET_NOT_DIRECTORY" $Path }
    return Resolve-PhysicalPath $item.FullName
}

function Sha-Bytes([byte[]]$Bytes) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try { ([BitConverter]::ToString($sha.ComputeHash($Bytes))).Replace("-", "").ToLowerInvariant() }
    finally { $sha.Dispose() }
}
function Sha-Text([string]$Text) { Sha-Bytes $Utf8NoBom.GetBytes($Text) }
function Sha-File([string]$Path) { Sha-Bytes ([IO.File]::ReadAllBytes($Path)) }

function Get-ManifestPropertyNames($Manifest) {
    if ($Manifest -is [System.Collections.IDictionary]) {
        return @($Manifest.Keys | ForEach-Object { [string]$_ })
    }
    return @($Manifest.PSObject.Properties | ForEach-Object Name)
}

function Write-Text([string]$Path, [string]$Content) {
    $parent = Split-Path -Parent $Path
    if (-not (Test-Path -LiteralPath $parent)) { [IO.Directory]::CreateDirectory($parent) | Out-Null }
    [IO.File]::WriteAllText($Path, $Content, $Utf8NoBom)
}

function Get-GeneratedHarnessOutputs([string]$Name) {
    if ($Name -cne 'opencode') { Fail 'HARNESS_INVALID' "Unsupported harness '$Name'." }
    $adapterRoot = Join-Path $SourceRoot '.opencode'
    $outputs = [ordered]@{}
    if (-not (Test-Path -LiteralPath $adapterRoot -PathType Container)) {
        Fail 'SOURCE_FILE_MISSING' ("Generated $Name output directory is missing.")
    }
    $prefix = [IO.Path]::GetFullPath($SourceRoot).TrimEnd([char[]]@('\','/')) + [IO.Path]::DirectorySeparatorChar
    # Validate the adapter's generated-output inventory, not every unrelated
    # project file placed beside those outputs (for example, SpecKit commands
    # under .opencode/commands). The generated role files are inventoried in
    # their dedicated agents directory; the remaining generated destinations
    # are explicit renderer outputs. Unmanaged sibling files are preserved and
    # are not misclassified as generated Olympus source.
    $managedSourcePaths = [System.Collections.Generic.List[string]]::new()
    $agentsRoot = Join-Path $adapterRoot 'agents'
    if (-not (Test-Path -LiteralPath $agentsRoot -PathType Container)) {
        Fail 'SOURCE_FILE_MISSING' ("Generated $Name agent directory is missing.")
    }
    foreach ($agentFile in @(Get-ChildItem -LiteralPath $agentsRoot -Filter '*.md' -File -Recurse -Force | Sort-Object FullName)) {
        $managedSourcePaths.Add($agentFile.FullName.Substring($prefix.Length).Replace('\', '/'))
    }
    $sourceRoles = @($managedSourcePaths |
        Where-Object { $_ -match '^\.opencode/agents/(?<role>[a-z][a-z0-9_-]*)\.md$' } |
        ForEach-Object { [regex]::Match($_, '^\.opencode/agents/(?<role>[a-z][a-z0-9_-]*)\.md$').Groups['role'].Value } |
        Sort-Object)
    if (($sourceRoles -join "`n") -cne (@($CurrentOpenCodeRoles | Sort-Object) -join "`n")) {
        Fail 'SOURCE_AGENT_ROSTER_INVALID' 'Generated OpenCode role files do not match the current six-role roster.'
    }
    $managedSourcePaths.AddRange([string[]]@(
        '.opencode/plugins/olympus-activity/activity.ts',
        '.opencode/plugins/olympus-activity/tui.tsx',
        '.opencode/scripts/worktree-setup.ps1',
        '.opencode/scripts/olympus-shell-deadline/index.ts'
    ))

    foreach ($managedRelative in $managedSourcePaths) {
        $sourcePath = Join-Path $SourceRoot ($managedRelative -replace '/', [IO.Path]::DirectorySeparatorChar)
        if (-not (Test-Path -LiteralPath $sourcePath -PathType Leaf)) {
            Fail 'SOURCE_FILE_MISSING' ("Generated $Name output is missing: $managedRelative")
        }
        $file = Get-Item -LiteralPath $sourcePath -Force
        $relative = $file.FullName.Substring($prefix.Length).Replace('\', '/')
        $text = [IO.File]::ReadAllText($file.FullName)
        if ($text -notmatch 'GENERATED BY scripts/render_harnesses\.py') {
            Fail 'SOURCE_INVALID' ("Harness source file is not a generated Harness Core output: $relative")
        }
        $outputs[$relative] = $text
    }
    $rootOutput = 'opencode.jsonc'
    $rootPath = Join-Path $SourceRoot $rootOutput
    if (-not (Test-Path -LiteralPath $rootPath -PathType Leaf)) {
        Fail 'SOURCE_FILE_MISSING' ("Generated harness root output is missing: $rootOutput")
    }
    $rootText = [IO.File]::ReadAllText($rootPath)
    if ($rootText -notmatch 'GENERATED BY scripts/render_harnesses\.py') {
        Fail 'SOURCE_INVALID' ("Harness root file is not a generated Harness Core output: $rootOutput")
    }
    $outputs[$rootOutput] = $rootText
    if ($outputs.Count -ne 11) { Fail 'SOURCE_INVALID' "Unexpected OpenCode project output inventory: $($outputs.Count)." }
    return ,$outputs
}

function Get-HarnessSelection([string]$Name) {
    if ($Name -cne 'opencode') { Fail 'HARNESS_INVALID' "Unsupported harness '$Name'." }
    return @('opencode')
}

function Get-SelectedGeneratedContent([string[]]$Harnesses) {
    $content = [ordered]@{}
    foreach ($harness in $Harnesses) {
        foreach ($path in $GeneratedByHarness[$harness].Keys) { $content[$path] = [string]$GeneratedByHarness[$harness][$path] }
    }
    return ,$content
}

function Apply-OpenCodeProjectOverrides([string]$Repo, [System.Collections.IDictionary]$Outputs) {
    $projectPath = Join-Path $Repo '.opencode/olympus-config.json'
    if (-not (Path-Is-Within $projectPath $Repo)) { Fail 'UNSAFE_TARGET' 'Project Olympus configuration escapes the target.' }
    $globalPath = if ($env:OLYMPUS_CONFIG_FILE) { [IO.Path]::GetFullPath($env:OLYMPUS_CONFIG_FILE) }
        elseif ($env:OLYMPUS_CONFIG_HOME) { Join-Path ([IO.Path]::GetFullPath($env:OLYMPUS_CONFIG_HOME)) 'config.json' }
        else { Join-Path $(if ($env:APPDATA) { $env:APPDATA } else { [Environment]::GetFolderPath([Environment+SpecialFolder]::ApplicationData) }) 'Olympus/config.json' }
    if ($env:OLYMPUS_CONFIG_FILE -and -not [IO.Path]::IsPathFullyQualified($env:OLYMPUS_CONFIG_FILE)) {
        Fail 'USER_CONFIG_INVALID' 'OLYMPUS_CONFIG_FILE must be an absolute path.'
    }
    $configs = @()
    $globalMaxChildren = $null
    foreach ($layerName in @('global', 'project')) {
        $configPath = if ($layerName -eq 'global') { $globalPath } else { $projectPath }
        if (-not (Test-Path -LiteralPath $configPath)) { continue }
        if (-not (Test-Path -LiteralPath $configPath -PathType Leaf)) { Fail 'USER_CONFIG_INVALID' "The $layerName Olympus configuration is not a file." }
        try {
            $configText = [IO.File]::ReadAllText($configPath)
            $config = $configText | ConvertFrom-Json -AsHashtable -Depth 100 -ErrorAction Stop
        }
        catch { Fail 'USER_CONFIG_INVALID' "The $layerName Olympus configuration is not valid JSON." }
        $allowedConfigKeys = @('schema_version', 'overrides')
        if ($layerName -eq 'global') { $allowedConfigKeys += 'orchestration', 'extensions', 'previous_profile' }
        if ($config -isnot [System.Collections.IDictionary] -or $config.schema_version -ne 1 -or
            $config.overrides -isnot [System.Collections.IDictionary] -or
            @($config.Keys | Where-Object { $_ -cnotin $allowedConfigKeys }).Count -gt 0) {
            Fail 'USER_CONFIG_INVALID' "The $layerName Olympus configuration must use schema_version 1 and an overrides object."
        }
        Assert-OlympusPreviousProfile $config $CurrentOpenCodeRoles
        if ($layerName -eq 'global' -and $config.Contains('extensions') -and
            ($config.extensions -isnot [array] -or $config.extensions.Count)) {
            $python = if ($env:OLYMPUS_PYTHON) { $env:OLYMPUS_PYTHON } else { 'python' }
            $exe = Get-Command $python -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
            if (-not $exe) { Fail 'PYTHON_UNAVAILABLE' 'Global extensions require Python 3.11+.' }
            $snapshot = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($configText))
            $snapshot | & $exe.Source -I -B (Join-Path $SourceRoot 'olympus/extensions.py') validate $configPath 2>&1 | Out-Null
            if ($LASTEXITCODE -ne 0) { Fail 'USER_CONFIG_INVALID' 'Invalid global extension preferences.' }
        }
        if ($layerName -eq 'global' -and $config.Contains('orchestration')) {
            $orchestration = $config['orchestration']
            if ($orchestration -isnot [System.Collections.IDictionary] -or
                @($orchestration.Keys | Where-Object { $_ -cne 'max_children' }).Count -gt 0 -or
                @($orchestration.Keys | Where-Object { $_ -ceq 'max_children' }).Count -ne 1) {
                Fail 'USER_CONFIG_INVALID' 'Global orchestration may contain only max_children.'
            }
            $maxChildren = $orchestration['max_children']
            if (($maxChildren -isnot [int] -and $maxChildren -isnot [long]) -or
                $maxChildren -lt 1 -or $maxChildren -gt 20) {
                Fail 'USER_CONFIG_INVALID' 'Global max_children must be an integer from 1 to 20.'
            }
            $globalMaxChildren = [int]$maxChildren
        }
        $configs += ,$config
    }
    if (-not $configs.Count) { return }
    if ($null -ne $globalMaxChildren) {
        $python = if ($env:OLYMPUS_PYTHON) {
            Get-Command -Name $env:OLYMPUS_PYTHON -CommandType Application -ErrorAction SilentlyContinue
        } else { $null }
        if (-not $python) {
            $python = Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue |
                Select-Object -First 1
        }
        if (-not $python) {
            $python = Get-Command python -CommandType Application -ErrorAction SilentlyContinue |
                Select-Object -First 1
        }
        if (-not $python) {
            Fail 'PYTHON_UNAVAILABLE' 'Python is required to apply the shared max-parallel prompt preference.'
        }
        $rendererPath = Join-Path $SourceRoot 'scripts/render_harnesses.py'
        $renderedJson = & $python.Source -B $rendererPath primaries --root $SourceRoot --max-children $globalMaxChildren 2>&1 |
            Out-String
        $rendererExitCode = $LASTEXITCODE
        if ($rendererExitCode -ne 0) {
            Fail 'SOURCE_INVALID' "Could not render the current primary prompts for max_children=$globalMaxChildren."
        }
        try { $primaries = $renderedJson | ConvertFrom-Json -AsHashtable -Depth 30 -ErrorAction Stop }
        catch { Fail 'SOURCE_INVALID' 'The current primary-prompt renderer returned invalid JSON.' }
        if ($primaries -isnot [System.Collections.IDictionary] -or
            (@($primaries.Keys | Sort-Object) -join "`n") -cne "atlas`nkael") {
            Fail 'SOURCE_INVALID' 'The current primary-prompt renderer returned an unexpected role set.'
        }
        foreach ($role in @('kael', 'atlas')) {
            $relative = ".opencode/agents/$role.md"
            if (-not $Outputs.Contains($relative) -or $primaries[$role] -isnot [string] -or
                $primaries[$role] -notmatch 'GENERATED BY scripts/render_harnesses\.py') {
                Fail 'SOURCE_INVALID' "The current primary-prompt renderer returned invalid content for $role."
            }
            $Outputs[$relative] = [string]$primaries[$role]
        }
    }
    $catalog = Get-OlympusModelsCatalog $SourceRoot
    $effectiveOverrides = [ordered]@{}
    foreach ($config in $configs) {
        foreach ($role in $config.overrides.Keys) {
            $override = $config.overrides[$role]
            if ($role -cnotmatch '^[a-z][a-z0-9_-]*$' -or $override -isnot [System.Collections.IDictionary] -or
                $override.Count -eq 0 -or @($override.Keys | Where-Object { $_ -cnotin @('model', 'effort') }).Count -gt 0) {
                Fail 'USER_CONFIG_INVALID' "Olympus configuration has an unsupported override for '$role'."
            }
            if ($role -cin @('argus','helios','nox','orin','thales') -and ".opencode/agents/$role.md" -cnotin $Outputs.Keys) {
                . (Join-Path $PSScriptRoot 'retired-preferences.ps1')
                Assert-OlympusRetiredPreference $role $override $catalog
                continue
            }
            if (-not $effectiveOverrides.Contains($role)) { $effectiveOverrides[$role] = [ordered]@{} }
            foreach ($field in $override.Keys) { $effectiveOverrides[$role][$field] = $override[$field] }
        }
    }
    foreach ($role in $effectiveOverrides.Keys) {
        $override = $effectiveOverrides[$role]
        $relative = ".opencode/agents/$role.md"
        if ($relative -cnotin $Outputs.Keys) { Fail 'USER_CONFIG_INVALID' "Olympus configuration has an unsupported override for '$role'." }
        $modelLine = [regex]::Match([string]$Outputs[$relative], '(?m)^model:\s*(?:"(?<quoted>[^"]+)"|(?<plain>[^\r\n]+))\s*$')
        if (-not $modelLine.Success) { Fail 'SOURCE_INVALID' "The generated OpenCode agent has no single model field: $role." }
        $current = if ($modelLine.Groups['quoted'].Success) { $modelLine.Groups['quoted'].Value } else { $modelLine.Groups['plain'].Value.Trim() }
        $separator = $current.LastIndexOf('#')
        if ($separator -lt 1) { Fail 'SOURCE_INVALID' "The generated OpenCode agent model is malformed: $role." }
        $model = if ($override.Contains('model')) { $override['model'] } else { $current.Substring(0, $separator) }
        $effort = if ($override.Contains('effort')) { $override['effort'] } else { $current.Substring($separator + 1) }
        if ($model -isnot [string] -or $model -notmatch '^[A-Za-z0-9][A-Za-z0-9._:-]*/[A-Za-z0-9][A-Za-z0-9._:/-]*$' -or
            $effort -isnot [string] -or $effort -notmatch '^[A-Za-z][A-Za-z0-9_-]*$') {
            Fail 'USER_CONFIG_INVALID' "Project Olympus configuration has an invalid model or effort for '$role'."
        }
        $modelInfo = $catalog.models[$model]
        if ($null -eq $modelInfo) {
            # A bundled snapshot can lag a newly released or custom model.
            if ($script:WarnedCatalogModels.Add($model)) {
                Write-Warning "The local Models.dev catalog does not list $model; model and effort compatibility are unverified."
            }
        } elseif ($modelInfo.tool_call -ne $true -or $modelInfo.reasoning -ne $true -or
                  $effort -cnotin @($modelInfo.efforts)) {
            Fail 'USER_CONFIG_INVALID' "Models.dev does not declare tool, reasoning, and '$effort' support for '$model'."
        }
        $replacement = 'model: "' + $model + '#' + $effort + '"'
        $Outputs[$relative] = [regex]::Replace([string]$Outputs[$relative], '(?m)^model:\s*(?:"[^"]+"|[^\r\n]+)\s*$',
            [System.Text.RegularExpressions.MatchEvaluator]{ param($match) $replacement }, 1)
    }
}

function Assert-Target([string]$Raw) {
    if (-not [IO.Path]::IsPathFullyQualified($Raw)) { Fail "UNSAFE_TARGET" "Target must be absolute." }
    $target = Canonical-Dir $Raw
    $root = [IO.Path]::GetPathRoot($target).TrimEnd([char[]]@('\','/'))
    if ([string]::Equals($target, $root, $PathComparison)) {
        Fail "UNSAFE_TARGET" "Filesystem root is not allowed."
    }
    $homes = @($HOME, [Environment]::GetFolderPath([Environment+SpecialFolder]::UserProfile)) |
        Where-Object { $_ } | ForEach-Object { Resolve-PhysicalPath $_ }
    if ($homes | Where-Object { [string]::Equals($_, $target, $PathComparison) }) {
        Fail "UNSAFE_TARGET" "User home/profile is not allowed."
    }
    $gitRootRaw = (& git -C $target rev-parse --show-toplevel 2>$null | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $gitRootRaw) { Fail "TARGET_NOT_GIT" "Target must be a Git worktree." }
    $gitRoot = Canonical-Dir $gitRootRaw
    if (-not [string]::Equals($target, $gitRoot, $PathComparison)) {
        Fail "TARGET_NOT_GIT_ROOT" "Use the worktree root: $gitRoot"
    }
    foreach ($surface in @('.opencode')) {
        $surfacePath = Join-Path $target $surface
        if (Test-Path -LiteralPath $surfacePath) {
            $surfaceItem = Get-Item -LiteralPath $surfacePath -Force
            if (-not $surfaceItem.PSIsContainer) { Fail "UNSAFE_TARGET_PATH" "$surface is not a directory." }
            if (-not (Path-Is-Within $surfacePath $target -AllowEqual)) {
                Fail "UNSAFE_TARGET_PATH" "$surface resolves outside the target repository."
            }
        }
    }
    return $target
}

function Assert-Install-Destinations([string]$Repo) {
    foreach ($p in @($Managed) + @($OpenCodeManifestRel) + @($RetiredOpenCodeResources)) {
        $path = Join-Path $Repo ($p -replace "/", [IO.Path]::DirectorySeparatorChar)
        if (-not (Path-Is-Within $path $Repo)) {
            Fail "UNSAFE_TARGET_PATH" "Install destination escapes the target repository: $p"
        }
    }
}

function Read-Manifest([string]$Repo) {
    $opencodePath = Join-Path $Repo ($OpenCodeManifestRel -replace '/', [IO.Path]::DirectorySeparatorChar)
    $codexPath = Join-Path $Repo ('.codex/orchestrator-install.json' -replace '/', [IO.Path]::DirectorySeparatorChar)
    if (Test-Path -LiteralPath $codexPath) {
        Fail 'INSTALL_MANIFEST_INCOMPATIBLE' 'Codex project manifests are unsupported and will not be migrated.'
    }
    if ((Test-Path -LiteralPath $opencodePath) -and -not (Test-Path -LiteralPath $opencodePath -PathType Leaf)) {
        Fail 'INSTALL_CONFLICT' 'OpenCode install manifest path is not a file.'
    }
    if (-not (Test-Path -LiteralPath $opencodePath -PathType Leaf)) { return $null }
    $script:CurrentManifestRel = $OpenCodeManifestRel
    $path = $opencodePath
    try { $manifest = [IO.File]::ReadAllText($path) | ConvertFrom-Json -AsHashtable -Depth 100 }
    catch { Fail 'INSTALL_CONFLICT' 'Invalid existing install manifest.' }
    # schema_version remains 1. Provenance is optional metadata, never ownership;
    # validate its envelope while leaving each harness-specific object opaque.
    [void](Get-HarnessProvenance $manifest)
    return $manifest
}

function Get-HarnessProvenance($Manifest) {
    # JSON object keys are case-sensitive. Preserve opaque future harness names
    # exactly instead of collapsing keys that differ only by case.
    $result = [System.Collections.Specialized.OrderedDictionary]::new([StringComparer]::Ordinal)
    if ($null -eq $Manifest) { return $result }
    $manifestProperties = @(Get-ManifestPropertyNames $Manifest)
    if ('harness_provenance' -notin $manifestProperties) { return $result }

    $provenance = $Manifest.harness_provenance
    if ($null -eq $provenance -or
        ($provenance -isnot [System.Management.Automation.PSCustomObject] -and
         $provenance -isnot [System.Collections.IDictionary])) {
        Fail 'INSTALL_MANIFEST_INCOMPATIBLE' 'harness_provenance must be an object keyed by harness.'
    }
    $properties = if ($provenance -is [System.Collections.IDictionary]) {
        @($provenance.Keys | ForEach-Object { [pscustomobject]@{ Name=[string]$_; Value=$provenance[$_] } })
    } else {
        @($provenance.PSObject.Properties)
    }
    foreach ($property in $properties) {
        $name = [string]$property.Name
        $value = $property.Value
        if ([string]::IsNullOrWhiteSpace($name) -or
            ($value -isnot [System.Management.Automation.PSCustomObject] -and
             $value -isnot [System.Collections.IDictionary])) {
            Fail 'INSTALL_MANIFEST_INCOMPATIBLE' 'Each harness_provenance entry must be a non-empty keyed object.'
        }
        $result[$name] = $value
    }
    return $result
}

function Get-RetainedHarnessProvenance($Manifest, [string[]]$ReplacedHarnesses) {
    $retained = [System.Collections.Specialized.OrderedDictionary]::new([StringComparer]::Ordinal)
    $provenance = Get-HarnessProvenance $Manifest
    foreach ($name in $provenance.Keys) {
        if ($name -cnotin $ReplacedHarnesses) { $retained[$name] = $provenance[$name] }
    }
    return $retained
}

function Get-ManifestHarnesses($Manifest) {
    if ($null -eq $Manifest) { return @() }
    $properties = @(Get-ManifestPropertyNames $Manifest)
    if ('installed_harnesses' -notin $properties) {
        Fail 'INSTALL_MANIFEST_INCOMPATIBLE' 'Manifest must explicitly declare only the OpenCode harness.'
    }
    if ($Manifest.installed_harnesses -isnot [System.Collections.IList]) {
        Fail 'INSTALL_MANIFEST_INCOMPATIBLE' 'Manifest installed_harnesses must be an array.'
    }
    $values = @($Manifest.installed_harnesses | ForEach-Object { [string]$_ })
    if ($values.Count -ne 1 -or $values[0] -cne 'opencode') {
        Fail 'INSTALL_MANIFEST_INCOMPATIBLE' 'Manifest installed_harnesses must be exactly ["opencode"].'
    }
    return @('opencode')
}

function Assert-Managed([string]$Repo, $Manifest) {
    $script:ModifiedManagedAgents = @()
    $script:IsProjectRosterMigration = $false
    if ($null -eq $Manifest) { $script:ExistingHarnesses = @(); $script:ExistingEntries = @(); return @() }
    if ($Manifest.schema_version -ne 1 -or [string]$Manifest.scope -cne 'project' -or
        $Manifest.installed_version -isnot [string] -or [string]::IsNullOrWhiteSpace($Manifest.installed_version) -or
        $Manifest.installed_from_commit -isnot [string] -or [string]::IsNullOrWhiteSpace($Manifest.installed_from_commit) -or
        $null -eq $Manifest.managed_files) {
        Fail 'INSTALL_MANIFEST_INCOMPATIBLE' 'Current schema v1 project metadata is incomplete or unsupported.'
    }
    if ($Manifest.installed_version -ceq 'v0.10.0') {
        Fail 'PROJECT_MANIFEST_LEGACY' "Project manifest records '$($Manifest.installed_version)'; uninstall with its source version before installing the current version."
    }
    $script:ExistingHarnesses = @(Get-ManifestHarnesses $Manifest)
    $entries = @($Manifest.managed_files)
    $trustedRosterMigration = $Manifest.installed_version -ceq $ProjectRosterMigrationVersion
    $allowedPaths = @($OpenCodeManaged)
    if ($trustedRosterMigration) { $allowedPaths += $RetiredProjectAgentPaths }
    $legacyCount = $OpenCodeManaged.Count + $RetiredProjectAgentPaths.Count
    if ($entries.Count -ne $OpenCodeManaged.Count -and
        (-not $trustedRosterMigration -or $entries.Count -ne $legacyCount)) {
        Fail 'INSTALL_MANIFEST_INCOMPATIBLE' 'Managed file set is not the exact current or trusted v0.16.5 OpenCode inventory.'
    }
    $seen = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
    foreach ($e in $entries) {
        if ($e.path -isnot [string]) {
            Fail 'INSTALL_MANIFEST_INCOMPATIBLE' 'Managed paths must be exact relative path strings.'
        }
        $rawPath = [string]$e.path
        $p = Rel $rawPath
        if ($p -notin $allowedPaths -or
            ($trustedRosterMigration -and ($rawPath -cne $p -or $p -cnotin $allowedPaths)) -or
            -not $seen.Add($p) -or
            ([string]$e.sha256) -notmatch '^(?i:[0-9a-f]{64})$') {
            Fail "INSTALL_MANIFEST_INCOMPATIBLE" "Unexpected or duplicate managed path: $p"
        }
        $full = Join-Path $Repo ($p -replace "/", [IO.Path]::DirectorySeparatorChar)
        $isRetiredMigrationPath = $trustedRosterMigration -and $p -cin $RetiredProjectAgentPaths
        if (-not (Test-Path -LiteralPath $full -PathType Leaf)) {
            Fail "MANAGED_FILE_DRIFT" "Missing managed file: $p"
        }
        if ((Sha-File $full) -cne ([string]$e.sha256).ToLowerInvariant()) {
            if ($isRetiredMigrationPath) {
                Fail "MANAGED_FILE_DRIFT" "Retired managed file modified: $p"
            }
            if ($Update -and $p -match '^\.opencode/agents/(?<role>[a-z][a-z0-9_-]*)\.md$') {
                $script:ModifiedManagedAgents += $Matches.role
                continue
            }
            Fail "MANAGED_FILE_DRIFT" "Managed file modified: $p"
        }
    }
    $script:IsProjectRosterMigration = $trustedRosterMigration -and $entries.Count -eq $legacyCount
    foreach ($old in $RetiredOpenCodeResources) {
        if ($old -cnotin $OpenCodeManaged -and
            -not ($script:IsProjectRosterMigration -and $old -cin $RetiredProjectAgentPaths) -and
            (Test-Path -LiteralPath (Join-Path $Repo ($old -replace '/', [IO.Path]::DirectorySeparatorChar)))) {
            Fail 'INSTALL_CONFLICT' "Unowned retired agent exists: $old"
        }
    }
    $script:ExistingEntries = @($entries)
    return @()
}

function Confirm-ModifiedManagedAgents {
    $roles = @($script:ModifiedManagedAgents | Sort-Object -Unique)
    if ($roles.Count -eq 0) { return }
    $names = @($roles | ForEach-Object {
        $parts = $_ -split '[-_]'
        ($parts | ForEach-Object { if ($_.Length) { $_.Substring(0, 1).ToUpperInvariant() + $_.Substring(1) } }) -join ' '
    })
    Write-Host "The following $($names.Count) Olympus agents have been modified in this project:"
    foreach ($name in $names) { Write-Host "- $name" }
    $readHost = Get-Command Read-Host -ErrorAction SilentlyContinue
    $mockedPrompt = $null -ne $readHost -and $readHost.CommandType -eq 'Function'
    $nonInteractiveHost = @([Environment]::GetCommandLineArgs() | Where-Object { $_ -match '^(?i:-NonInteractive|-noni)$' }).Count -gt 0
    if ((-not [Environment]::UserInteractive -or [Console]::IsInputRedirected -or $nonInteractiveHost) -and -not $mockedPrompt) {
        Fail 'MODIFIED_AGENT_CONFIRMATION_REQUIRED' 'Managed agents changed; rerun the project bootstrap in an interactive PowerShell 7 terminal to confirm.'
    }
    $answer = Read-Host 'Overwrite them with the new version? [y/N]'
    if ($answer -notmatch '^(?i:y|yes)$') {
        Fail 'MODIFIED_AGENT_UPDATE_DECLINED' 'Update cancelled; modified agents were preserved.'
    }
    $script:ConfirmedModifiedAgentPaths = @($roles | ForEach-Object { ".opencode/agents/$_.md" })
}

function Assert-No-Conflicts([string]$Repo, $Manifest, $Content) {
    if ('opencode' -in $SelectedHarnesses) {
        foreach ($p in @('opencode.json', '.opencode/opencode.json', '.opencode/opencode.jsonc')) {
            if (Test-Path -LiteralPath (Join-Path $Repo ($p -replace '/', [IO.Path]::DirectorySeparatorChar))) {
                Fail 'INSTALL_CONFLICT' "Foreign OpenCode config exists: $p"
            }
        }
    }
    $owned = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
    foreach ($entry in $ExistingEntries) { [void]$owned.Add((Rel ([string]$entry.path))) }
    foreach ($p in $Managed) {
        $full = Join-Path $Repo ($p -replace '/', [IO.Path]::DirectorySeparatorChar)
        if (-not (Test-Path -LiteralPath $full) -or $owned.Contains($p)) { continue }
        $actual = [IO.File]::ReadAllText($full)
        if ('opencode' -in $SelectedHarnesses -and ($p -eq 'opencode.jsonc' -or $p.StartsWith('.opencode/', [StringComparison]::OrdinalIgnoreCase))) {
            Fail 'INSTALL_CONFLICT' "Destination exists without ownership metadata: $p"
        }
        if ($actual -cne [string]$Content[$p]) {
            Fail 'INSTALL_CONFLICT' "Destination exists without ownership metadata and differs from generated output: $p"
        }
    }
    if ('opencode' -in $SelectedHarnesses) {
        foreach ($old in $RetiredOpenCodeResources) {
            $full = Join-Path $Repo ($old -replace '/', [IO.Path]::DirectorySeparatorChar)
            if ((Test-Path -LiteralPath $full) -and -not $owned.Contains($old)) {
                Fail 'INSTALL_CONFLICT' "Unowned retired agent exists: $old"
            }
        }
    }
}

function Add-Unique([System.Collections.Generic.List[string]]$List, [System.Collections.Generic.HashSet[string]]$Seen, [string]$Value) {
    if ($Seen.Add($Value)) { $List.Add($Value) }
}

function Detect-Project([string]$Repo) {
    $stacks = [System.Collections.Generic.List[string]]::new()
    $commands = [System.Collections.Generic.List[string]]::new()
    $warnings = [System.Collections.Generic.List[string]]::new()
    $stackSeen = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
    $commandSeen = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::Ordinal)
    $packageManager = $null

    $packagePath = Join-Path $Repo "package.json"
    if (Test-Path -LiteralPath $packagePath) {
        [void]$stackSeen.Add("node"); $stacks.Add("node")
        try { $pkg = [IO.File]::ReadAllText($packagePath) | ConvertFrom-Json -Depth 100 }
        catch { Fail "INVALID_PACKAGE_JSON" "package.json could not be parsed." }

        $pm = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
        foreach ($pair in @(
            @("npm","package-lock.json"),
            @("pnpm","pnpm-lock.yaml"),
            @("yarn","yarn.lock"),
            @("bun","bun.lock"),
            @("bun","bun.lockb")
        )) {
            if (Test-Path -LiteralPath (Join-Path $Repo $pair[1])) { [void]$pm.Add($pair[0]) }
        }
        if ($pkg.PSObject.Properties.Name -contains "packageManager" -and $pkg.packageManager) {
            $declared = ([string]$pkg.packageManager).Split("@")[0].ToLowerInvariant()
            if ($declared -in @("npm","pnpm","yarn","bun")) { [void]$pm.Add($declared) }
        }
        if ($pm.Count -gt 1) { Fail "AMBIGUOUS_PACKAGE_MANAGER" (($pm | Sort-Object) -join ", ") }
        if ($pm.Count -eq 1) { $packageManager = @($pm)[0] }
        else { $warnings.Add("NODE_PACKAGE_MANAGER_UNDETERMINED") }

        if ($packageManager) {
            if (-not (Has-Cmd $packageManager)) { $warnings.Add("VALIDATION_TOOL_UNAVAILABLE: $packageManager") }
            else {
                $scriptNames = @{}
                if ($pkg.PSObject.Properties.Name -contains "scripts" -and $pkg.scripts) {
                    foreach ($p in $pkg.scripts.PSObject.Properties) { $scriptNames[$p.Name] = $true }
                }
                foreach ($name in @("test","lint","typecheck","build")) {
                    if (-not $scriptNames.ContainsKey($name)) { continue }
                    $cmd = $null
                    switch ($packageManager) {
                        "npm"  { if ($name -eq "test") { $cmd = "npm test" } else { $cmd = "npm run $name" } }
                        "pnpm" { $cmd = "pnpm $name" }
                        "yarn" { $cmd = "yarn $name" }
                        "bun"  { if ($name -eq "test") { $cmd = "bun test" } else { $warnings.Add("VALIDATION_COMMAND_DEFERRED: bun $name") } }
                    }
                    if ($cmd) { Add-Unique $commands $commandSeen $cmd }
                }
            }
        }
    }

    $py = Join-Path $Repo "pyproject.toml"
    $pytestIni = Join-Path $Repo "pytest.ini"
    $setupCfg = Join-Path $Repo "setup.cfg"
    $reqs = @(Get-ChildItem -LiteralPath $Repo -File -Filter "requirements*.txt" -ErrorAction SilentlyContinue)
    if ((Test-Path $py) -or (Test-Path $pytestIni) -or (Test-Path $setupCfg) -or $reqs.Count) {
        if ($stackSeen.Add("python")) { $stacks.Add("python") }
        $pyText = if (Test-Path $py) { [IO.File]::ReadAllText($py) } else { "" }
        $setupText = if (Test-Path $setupCfg) { [IO.File]::ReadAllText($setupCfg) } else { "" }
        $reqText = ($reqs | ForEach-Object { [IO.File]::ReadAllText($_.FullName) }) -join "`n"

        $usesPytest = (Test-Path $pytestIni) -or $pyText -match "(?m)^\s*\[tool\.pytest" -or
            $setupText -match "(?m)^\s*\[tool:pytest\]" -or $reqText -match "(?mi)^\s*pytest(?:\s*[<>=!~].*)?\s*$"
        if ($usesPytest) {
            if (Has-Cmd "pytest") { Add-Unique $commands $commandSeen "pytest" }
            else { $warnings.Add("VALIDATION_TOOL_UNAVAILABLE: pytest") }
        }
        $usesRuff = (Test-Path (Join-Path $Repo "ruff.toml")) -or (Test-Path (Join-Path $Repo ".ruff.toml")) -or
            $pyText -match "(?m)^\s*\[tool\.ruff"
        if ($usesRuff) {
            if (Has-Cmd "ruff") { Add-Unique $commands $commandSeen "ruff check ." }
            else { $warnings.Add("VALIDATION_TOOL_UNAVAILABLE: ruff") }
        }
        if ($pyText -match "(?m)^\s*\[tool\.basedpyright") {
            if (Has-Cmd "basedpyright") { Add-Unique $commands $commandSeen "basedpyright" }
            else { $warnings.Add("VALIDATION_TOOL_UNAVAILABLE: basedpyright") }
        }
        elseif ((Test-Path (Join-Path $Repo "pyrightconfig.json")) -or $pyText -match "(?m)^\s*\[tool\.pyright") {
            if (Has-Cmd "pyright") { Add-Unique $commands $commandSeen "pyright" }
            else { $warnings.Add("VALIDATION_TOOL_UNAVAILABLE: pyright") }
        }
    }

    if (Test-Path (Join-Path $Repo "pom.xml")) {
        if ($stackSeen.Add("maven")) { $stacks.Add("maven") }
        if (Test-Path (Join-Path $Repo "mvnw.cmd")) {
            Add-Unique $commands $commandSeen ".\mvnw.cmd test"; Add-Unique $commands $commandSeen ".\mvnw.cmd verify"
        } elseif (Has-Cmd "mvn") {
            Add-Unique $commands $commandSeen "mvn test"; Add-Unique $commands $commandSeen "mvn verify"
        } else { $warnings.Add("VALIDATION_TOOL_UNAVAILABLE: mvn") }
    }

    if ((Test-Path (Join-Path $Repo "build.gradle")) -or (Test-Path (Join-Path $Repo "build.gradle.kts"))) {
        if ($stackSeen.Add("gradle")) { $stacks.Add("gradle") }
        if (Test-Path (Join-Path $Repo "gradlew.bat")) {
            Add-Unique $commands $commandSeen ".\gradlew.bat test"; Add-Unique $commands $commandSeen ".\gradlew.bat check"
        } else { $warnings.Add("VALIDATION_TOOL_UNAVAILABLE: gradle wrapper") }
    }

    $pubspec = Join-Path $Repo "pubspec.yaml"
    if (Test-Path $pubspec) {
        $text = [IO.File]::ReadAllText($pubspec)
        if ($text -match "(?m)^\s*flutter\s*:") {
            if ($stackSeen.Add("flutter")) { $stacks.Add("flutter") }
            if (Has-Cmd "flutter") {
                Add-Unique $commands $commandSeen "flutter analyze"; Add-Unique $commands $commandSeen "flutter test"
            } else { $warnings.Add("VALIDATION_TOOL_UNAVAILABLE: flutter") }
        } else {
            if ($stackSeen.Add("dart")) { $stacks.Add("dart") }
            if (Has-Cmd "dart") {
                Add-Unique $commands $commandSeen "dart analyze"; Add-Unique $commands $commandSeen "dart test"
            } else { $warnings.Add("VALIDATION_TOOL_UNAVAILABLE: dart") }
        }
    }

    if (Test-Path (Join-Path $Repo "Cargo.toml")) {
        if ($stackSeen.Add("rust")) { $stacks.Add("rust") }
        if (Has-Cmd "cargo") {
            Add-Unique $commands $commandSeen "cargo check"; Add-Unique $commands $commandSeen "cargo test"
        } else { $warnings.Add("VALIDATION_TOOL_UNAVAILABLE: cargo") }
    }
    if (Test-Path (Join-Path $Repo "go.mod")) {
        if ($stackSeen.Add("go")) { $stacks.Add("go") }
        if (Has-Cmd "go") { Add-Unique $commands $commandSeen "go test ./..." }
        else { $warnings.Add("VALIDATION_TOOL_UNAVAILABLE: go") }
    }

    [pscustomobject]@{
        Stacks = @($stacks)
        ValidationCommands = @($commands)
        Warnings = @($warnings)
        PackageManager = $packageManager
    }
}

function Manifest-Text($Detection, $Content, [string]$Version, $ExistingManifest) {
    $files = foreach ($p in @($Content.Keys | Sort-Object)) { [ordered]@{ path=$p; sha256=Sha-Text ([string]$Content[$p]) } }
    $commit = 'unknown'
    # A rendered package may live inside an unrelated checkout. Its ancestor's
    # HEAD is not provenance for a source root with no Git metadata of its own.
    if (Test-Path -LiteralPath (Join-Path $SourceRoot '.git')) {
        $head = (& git -C $SourceRoot rev-parse HEAD 2>$null | Out-String).Trim()
        if ($LASTEXITCODE -eq 0 -and $head -match '^(?:[0-9a-f]{40}|[0-9a-f]{64})$') { $commit = $head }
    }
    $record = [ordered]@{
        schema_version = 1
        scope = 'project'
        installed_version = $Version
        installed_from_commit = $commit
        installed_harnesses = @($InstalledHarnesses)
        managed_files = @($files)
        detected_stacks = @($Detection.Stacks)
        package_manager = $Detection.PackageManager
        validation_commands = @($Detection.ValidationCommands)
    }
    $retainedProvenance = Get-RetainedHarnessProvenance $ExistingManifest $SelectedHarnesses
    if ($retainedProvenance.Count -gt 0) { $record['harness_provenance'] = $retainedProvenance }
    ($record | ConvertTo-Json -Depth 100) + "`n"
}

function Plan([string]$Repo, $Content, [string]$ManifestText) {
    $create = [System.Collections.Generic.List[string]]::new()
    $update = [System.Collections.Generic.List[string]]::new()
    $remove = [System.Collections.Generic.List[string]]::new()
    foreach ($p in @($Content.Keys | Sort-Object)) {
        $full = Join-Path $Repo ($p -replace "/", [IO.Path]::DirectorySeparatorChar)
        if (-not (Test-Path $full)) { $create.Add($p) }
        elseif ((Sha-File $full) -ne (Sha-Text ([string]$Content[$p]))) { $update.Add($p) }
    }
    $mf = Join-Path $Repo ($ManifestRel -replace "/", [IO.Path]::DirectorySeparatorChar)
    if (-not (Test-Path $mf)) { $create.Add($ManifestRel) }
    elseif ((Sha-File $mf) -ne (Sha-Text $ManifestText)) { $update.Add($ManifestRel) }
    if ($script:IsProjectRosterMigration) {
        foreach ($entry in $script:ExistingEntries) {
            $relative = Rel ([string]$entry.path)
            if ($relative -in $RetiredProjectAgentPaths -and
                (Test-Path -LiteralPath (Join-Path $Repo ($relative -replace '/', [IO.Path]::DirectorySeparatorChar)))) {
                $remove.Add($relative)
            }
        }
    }
    [pscustomobject]@{ Creates=@($create); Updates=@($update); Removes=@($remove) }
}

function Report([string]$Repo, $Detection, $Plan, [string]$Status, [string]$Version, [string]$ModelCheck) {
    Write-Output "TARGET:"; Write-Output $Repo
    Write-Output "TRUST:"; Write-Output "EXPLICIT_BOOTSTRAP"
    Write-Output "STACKS:"; if ($Detection.Stacks.Count) { $Detection.Stacks } else { "(none)" }
    Write-Output "PACKAGE_MANAGER:"; if ($Detection.PackageManager) { $Detection.PackageManager } else { "(none)" }
    Write-Output "VALIDATION:"; $Detection.ValidationCommands
    Write-Output "WARNINGS:"; if ($Detection.Warnings.Count) { $Detection.Warnings } else { "(none)" }
    Write-Output "FILES_TO_CREATE:"; if ($Plan.Creates.Count) { $Plan.Creates } else { "(none)" }
    Write-Output "FILES_TO_UPDATE:"; if ($Plan.Updates.Count) { $Plan.Updates } else { "(none)" }
    Write-Output "FILES_TO_REMOVE:"; if ($Plan.Removes.Count) { $Plan.Removes } else { "(none)" }
    Write-Output "CONFLICTS:"; Write-Output "(none)"
    Write-Output "HARNESS:"; Write-Output ($SelectedHarnesses -join ', ')
    if ('opencode' -in $SelectedHarnesses) { Write-Output "OPENCODE:"; Write-Output $Version }
    Write-Output "MODEL_CHECK:"; Write-Output $ModelCheck
    Write-Output "STATUS:"; Write-Output $Status
}

function Get-Expected-Agents($Content) {
    $files = @($Content.Keys | Where-Object { $_ -match '^\.opencode/agents/[^/]+\.md$' } | Sort-Object)
    $catalog = Get-OlympusModelsCatalog $SourceRoot
    $expected = @{}
    foreach ($path in $files) {
        $text = [string]$Content[$path]
        $model = [regex]::Match($text, '(?m)^model:\s*["'']?(?<id>[A-Za-z0-9][A-Za-z0-9._:-]*/[A-Za-z0-9][A-Za-z0-9._:/-]*)#(?<effort>[A-Za-z][A-Za-z0-9_-]*)["'']?\s*$')
        $mode = [regex]::Match($text, '(?m)^mode:\s*(?<mode>primary|subagent|all)\s*$')
        if (-not $model.Success -or -not $mode.Success) {
            Fail 'SOURCE_AGENT_MODEL_INVALID' ("Generated role metadata is incomplete: " + [IO.Path]::GetFileName($path))
        }
        $role = [IO.Path]::GetFileNameWithoutExtension($path)
        $expectedMode = switch ($role) {
            'atlas' { 'all' }
            'kael' { 'primary' }
            default { 'subagent' }
        }
        if ($mode.Groups['mode'].Value -cne $expectedMode) {
            Fail 'SOURCE_AGENT_MODEL_INVALID' "Generated role metadata has an invalid mode: $role."
        }
        $modelId = $model.Groups['id'].Value
        $effort = $model.Groups['effort'].Value
        $modelInfo = $catalog.models[$modelId]
        if ($null -eq $modelInfo) {
            # The absence of catalog metadata is not proof of denied access.
            if ($script:WarnedCatalogModels.Add($modelId)) {
                Write-Warning "The local Models.dev catalog does not list $modelId; model and effort compatibility are unverified."
            }
        } elseif ($modelInfo.tool_call -ne $true -or $modelInfo.reasoning -ne $true -or
                  $effort -cnotin @($modelInfo.efforts)) {
            Fail 'SOURCE_AGENT_MODEL_INVALID' "Models.dev does not declare tool, reasoning, and '$effort' support for '$modelId'."
        }
        $expected[$role] = @($modelId, $effort, $expectedMode)
    }
    $managedRoles = @($OpenCodeManaged |
        Where-Object { $_ -match '^\.opencode/agents/[^/]+\.md$' } |
        ForEach-Object { [IO.Path]::GetFileNameWithoutExtension($_) } | Sort-Object)
    if ((@($expected.Keys | Sort-Object) -join "`n") -cne ($managedRoles -join "`n") -or
        (@($expected.Keys | Sort-Object) -join "`n") -cne (@($CurrentOpenCodeRoles | Sort-Object) -join "`n")) {
        Fail 'SOURCE_AGENT_ROSTER_INVALID' 'Generated OpenCode role files do not match the installer-managed six-role roster.'
    }
    return $expected
}

function Validate-Install([string]$Repo) {
    $expected = Get-Expected-Agents $ManagedContent
    Push-Location $Repo
    try {
        try {
            $lastMismatch = $null
            for ($attempt = 1; $attempt -le 5; $attempt++) {
                & opencode debug config *> $null
                if ($LASTEXITCODE -ne 0) { throw 'debug config did not return a verifiable result.' }
                $json = (& opencode debug agents 2>$null | Out-String)
                if ($LASTEXITCODE -ne 0) { throw 'debug agents did not return a verifiable result.' }
                try { $agents = $json | ConvertFrom-Json -Depth 100 -ErrorAction Stop }
                catch { throw 'debug agents output was not verifiable JSON.' }

                $lastMismatch = $null
                foreach ($name in $expected.Keys) {
                    $a = @($agents | Where-Object id -eq $name)
                    if ($a.Count -ne 1) {
                        $lastMismatch = "Unexpected effective agent: $name (count=$($a.Count); attempt=$attempt)."
                        break
                    }
                    $modelId = [string]$a[0].model.providerID + '/' + [string]$a[0].model.id
                    $variant = [string]$a[0].model.variant
                    $mode = [string]$a[0].mode
                    if ($modelId -ne $expected[$name][0] -or $variant -ne $expected[$name][1] -or $mode -ne $expected[$name][2]) {
                        $actual = "$modelId#$variant/$mode"
                        $wanted = "$($expected[$name][0])#$($expected[$name][1])/$($expected[$name][2])"
                        $lastMismatch = "Unexpected effective agent: $name (got $actual; expected $wanted; attempt=$attempt)."
                        break
                    }
                }
                $retiredAgentIds = @($RetiredOpenCodeResources |
                    Where-Object { $_ -match '^\.opencode/agents/' } |
                    ForEach-Object { [IO.Path]::GetFileNameWithoutExtension($_) })
                if ($null -eq $lastMismatch -and
                    @($agents | Where-Object { $_.id -in $retiredAgentIds }).Count -gt 0) {
                    $lastMismatch = 'A retired Olympus agent remains active.'
                }
                if ($null -eq $lastMismatch) { return }
                if ($attempt -lt 5) { Start-Sleep -Milliseconds 250 }
            }
            throw $lastMismatch
        } catch {
            Write-Warning "OLYMPUS_RUNTIME_VALIDATION_WARNING: OpenCode runtime configuration and effective agents could not be verified; installation continues. Run 'olympus doctor' for static checks."
        }
    } finally { Pop-Location }
}

function Assert-InstalledHarness([string]$Repo, $Manifest) {
    if ($null -eq $Manifest) { Fail 'MANAGED_FILE_MISMATCH' 'Olympus install manifest is missing.' }
    if ($Manifest.schema_version -ne 1 -or [string]$Manifest.scope -cne 'project' -or
        $Manifest.installed_version -isnot [string] -or [string]::IsNullOrWhiteSpace($Manifest.installed_version) -or
        $Manifest.installed_from_commit -isnot [string] -or [string]::IsNullOrWhiteSpace($Manifest.installed_from_commit) -or
        $null -eq $Manifest.managed_files) {
        Fail 'MANAGED_FILE_MISMATCH' 'Current schema v1 project metadata is incomplete or unsupported.'
    }
    if ($Manifest.installed_version -notin @('unknown', 'local') -and $Manifest.installed_version -cne $SourceVersion) {
        Fail 'INSTALLED_VERSION_MISMATCH' "Manifest records '$($Manifest.installed_version)'; requested '$SourceVersion'."
    }
    try { [void](Get-ManifestHarnesses $Manifest) }
    catch { Fail 'MANAGED_FILE_MISMATCH' $_.Exception.Message }
    $entries = @($Manifest.managed_files)
    if ($entries.Count -ne $OpenCodeManaged.Count) {
        Fail 'MANAGED_FILE_MISMATCH' 'Installed managed file set is not the exact current OpenCode inventory.'
    }
    foreach ($relative in $OpenCodeManaged) {
        $matched = @($entries | Where-Object { (Rel ([string]$_.path)) -ceq $relative })
        if ($matched.Count -ne 1 -or ([string]$matched[0].sha256) -notmatch '^(?i:[0-9a-f]{64})$') {
            Fail 'MANAGED_FILE_MISMATCH' "Manifest does not uniquely own '$relative' with a valid SHA-256."
        }
        $full = Join-Path $Repo ($relative -replace '/', [IO.Path]::DirectorySeparatorChar)
        if (-not (Test-Path -LiteralPath $full -PathType Leaf)) { Fail 'MANAGED_FILE_MISSING' "Installed managed file is missing: $relative" }
        $expectedHash = Sha-Text ([string]$GeneratedByHarness['opencode'][$relative])
        $targetHash = Sha-File $full
        if ($targetHash -cne $expectedHash -or ([string]$matched[0].sha256).ToLowerInvariant() -cne $targetHash) {
            Fail 'MANAGED_FILE_MISMATCH' "Installed managed content differs from the requested release: $relative"
        }
    }
    foreach ($retiredPath in $RetiredOpenCodeResources) {
        $retiredFile = Join-Path $Repo ($retiredPath -replace '/', [IO.Path]::DirectorySeparatorChar)
        if (Test-Path -LiteralPath $retiredFile) {
            Fail 'ROSTER_MISMATCH' "Retired or unowned OpenCode agent remains present: $retiredPath"
        }
    }
    # VerifyOnly never calls runtime discovery, which may initialize local integrations.
    if (-not $VerifyOnly) {
        if (-not (Has-Cmd 'opencode')) { Fail 'ROSTER_MISMATCH' 'OpenCode CLI is required to validate the active agent roster.' }
        Validate-Install $Repo
    }
}

try {
    if ($VerifyOnly -and $DryRun) { Fail 'VERIFY_MODE_INVALID' '-VerifyOnly and -DryRun cannot be combined.' }
    if ($Update -and ($VerifyOnly -or $DryRun)) { Fail 'UPDATE_MODE_INVALID' '-Update cannot be combined with -VerifyOnly or -DryRun.' }
    $SelectedHarnesses = @(Get-HarnessSelection $Harness)
    if (-not (Has-Cmd 'git')) { Fail 'GIT_UNAVAILABLE' 'git is required.' }
    $Repo = Assert-Target $Target
    $manifest = Read-Manifest $Repo
    $manifestPathSnapshot = $CurrentManifestRel
    if ($null -ne $manifest) {
        $manifestPathSnapshot = $CurrentManifestRel
        $manifestHashSnapshot = Sha-File (Join-Path $Repo ($CurrentManifestRel -replace '/', [IO.Path]::DirectorySeparatorChar))
    }
    $OpenCodeGenerated = Get-GeneratedHarnessOutputs 'opencode'
    $OpenCodeManaged = @($OpenCodeGenerated.Keys | Sort-Object)
    $GeneratedByHarness['opencode'] = $OpenCodeGenerated
    Apply-OpenCodeProjectOverrides $Repo $OpenCodeGenerated
    $GeneratedByHarness['opencode'] = $OpenCodeGenerated
    $ModelCheck = 'MODELS_DEV_STATIC_VALIDATION'
    $ManagedContent = Get-SelectedGeneratedContent $SelectedHarnesses
    $Managed = @($ManagedContent.Keys | Sort-Object)
    Assert-Install-Destinations $Repo
    $Version = 'NOT_REQUIRED'
    $ModelCheck = 'NOT_REQUIRED'
    $ModelCheck = 'MODELS_DEV_STATIC_VALIDATION'
    if (-not $VerifyOnly) {
        if (-not (Has-Cmd 'opencode')) { Fail 'OPENCODE_UNAVAILABLE' 'OpenCode is required for the OpenCode harness.' }
        $Version = (& opencode --version 2>$null | Out-String).Trim()
        if ($LASTEXITCODE -ne 0) { Fail 'OPENCODE_UNAVAILABLE' 'opencode --version failed.' }
    }

    if ($VerifyOnly) {
        Assert-InstalledHarness $Repo $manifest
        Write-Output "OLYMPUS_VERIFY: $SourceVersion PASS"
        exit 0
    }

    [void](Assert-Managed $Repo $manifest)
    $ExistingHarnesses = @($script:ExistingHarnesses)
    $InstalledHarnesses = @('opencode')
    $ManifestRel = $OpenCodeManifestRel
    Assert-No-Conflicts $Repo $manifest $ManagedContent
    # Ownership and destination checks above, not repository-wide Git status,
    # decide whether installation is safe. Unrelated work stays untouched.

    $detection = Detect-Project $Repo
    $AllContent = [ordered]@{}
    if ($null -ne $manifest) {
        foreach ($entry in $ExistingEntries) {
            $p = Rel ([string]$entry.path)
            if ($script:IsProjectRosterMigration -and $p -in $RetiredProjectAgentPaths) { continue }
            $full = Join-Path $Repo ($p -replace '/', [IO.Path]::DirectorySeparatorChar)
            $AllContent[$p] = [IO.File]::ReadAllText($full)
        }
    }
    foreach ($p in $Managed) { $AllContent[$p] = [string]$ManagedContent[$p] }
    $manifestText = Manifest-Text $detection $AllContent $SourceVersion $manifest
    $plan = Plan $Repo $AllContent $manifestText

    if ($DryRun) {
        Report $Repo $detection $plan "DRY_RUN_READY" $Version $ModelCheck
        exit 0
    }

    if (-not $plan.Creates.Count -and -not $plan.Updates.Count -and -not $plan.Removes.Count) {
        # A no-op stays target-read-only: runtime discovery may initialize local
        # integrations, so do not call it when there is nothing to install.
        Report $Repo $detection $plan "NO_CHANGES" $Version $ModelCheck
        exit 0
    }

    # Complete all read-only rejection checks before creating/acquiring the
    # stable lock. Re-read critical target state under the lock before writing.
    . (Join-Path $PSScriptRoot 'target-writer-lock.ps1')
    $writerLock = Enter-OlympusTargetWriterLock $Repo
    Assert-No-Config-Recovery $Repo
    $revalidatedManifest = Read-Manifest $Repo
    if ($CurrentManifestRel -cne $manifestPathSnapshot) {
        Fail 'TARGET_CHANGED' 'Project manifest location changed after preflight.'
    }
    if ($null -ne $revalidatedManifest) {
        $revalidatedManifestHash = Sha-File (Join-Path $Repo ($CurrentManifestRel -replace '/', [IO.Path]::DirectorySeparatorChar))
        if ($revalidatedManifestHash -cne $manifestHashSnapshot) {
            Fail 'TARGET_CHANGED' 'Project manifest changed after preflight.'
        }
    } elseif ($null -ne $manifestHashSnapshot) {
        Fail 'TARGET_CHANGED' 'Project manifest disappeared after preflight.'
    }
    $manifest = $revalidatedManifest
    [void](Assert-Managed $Repo $manifest)
    $ExistingHarnesses = @($script:ExistingHarnesses)
    $InstalledHarnesses = @('opencode')
    Assert-No-Conflicts $Repo $manifest $ManagedContent
    Assert-Install-Destinations $Repo
    Confirm-ModifiedManagedAgents
    $revalidatedPlan = Plan $Repo $AllContent $manifestText
    if (($revalidatedPlan.Creates -join "`n") -cne ($plan.Creates -join "`n") -or
        ($revalidatedPlan.Updates -join "`n") -cne ($plan.Updates -join "`n") -or
        ($revalidatedPlan.Removes -join "`n") -cne ($plan.Removes -join "`n")) {
        Fail 'TARGET_CHANGED' 'Project destinations changed after preflight.'
    }
    if ($null -ne $writerLock) { Assert-OlympusTargetWriterLock $writerLock }
    foreach ($p in $plan.Removes) {
        [IO.File]::Delete((Join-Path $Repo ($p -replace '/', [IO.Path]::DirectorySeparatorChar)))
    }
    foreach ($p in $Managed) {
        $full = Join-Path $Repo ($p -replace "/", [IO.Path]::DirectorySeparatorChar)
        Write-Text $full ([string]$ManagedContent[$p])
    }
    Write-Text (Join-Path $Repo ($ManifestRel -replace "/", [IO.Path]::DirectorySeparatorChar)) $manifestText

    foreach ($p in $Managed) {
        $full = Join-Path $Repo ($p -replace "/", [IO.Path]::DirectorySeparatorChar)
        if ((Sha-File $full) -ne (Sha-Text ([string]$ManagedContent[$p]))) { Fail 'INSTALL_VERIFY_FAILED' $p }
    }

    Validate-Install $Repo
    Report $Repo $detection $plan "READY" $Version $ModelCheck
    exit 0
}
catch {
    if ($VerifyOnly) {
        $message = $_.Exception.Message
        $reason = if ($message -match '^([A-Z][A-Z0-9_]+):') { $Matches[1] } else { 'VERIFY_FAILED' }
        Write-Output "OLYMPUS_VERIFY: $SourceVersion FAIL"
        Write-Output "OLYMPUS_VERIFY_REASON: $reason"
        Write-Output "OLYMPUS_VERIFY_DETAIL: $message"
    }
    Write-Error $_.Exception.Message
    exit 1
}
finally {
    if ($null -ne $writerLock) { Exit-OlympusTargetWriterLock $writerLock }
}
