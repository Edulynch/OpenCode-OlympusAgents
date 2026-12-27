[CmdletBinding()]
param(
    [switch]$MockOpenCode,
    [switch]$ResumeAtR1,
    [switch]$ResumeAtPermissions,
    [string]$RecoveryRunId = '',
    [string]$ExpectedVersion,
    [string]$SourceInventoryPath = ''
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$source = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$installer = Join-Path $source 'install.ps1'
$installerText = [IO.File]::ReadAllText($installer)
# Reuse current source identity guards without executing the global installer body.
$tokens = $null; $parseErrors = $null
$installerAst = [Management.Automation.Language.Parser]::ParseFile($installer, [ref]$tokens, [ref]$parseErrors)
if ($parseErrors.Count) { throw 'QUALIFICATION_INSTALLER_PARSE_FAILED' }
foreach ($name in @('Get-InstallItemOrNull','Get-CanonicalProjectVersion','Get-DeclaredReleaseVersion','Assert-ArchiveTag')) {
    $definition = $installerAst.Find({ param($node)
        $node -is [Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -ceq $name
    }.GetNewClosure(), $true)
    if ($null -eq $definition) { throw "QUALIFICATION_SOURCE_GUARD_MISSING: $name" }
    . ([scriptblock]::Create($definition.Extent.Text))
}
$script:CandidateVersion = Get-DeclaredReleaseVersion $source
$script:CandidateRegex = [regex]::Escape($script:CandidateVersion)
$script:CandidateHeading = "## $($script:CandidateVersion)"
if ($PSBoundParameters.ContainsKey('ExpectedVersion')) {
    if ($ExpectedVersion -cne $script:CandidateVersion) {
        throw "EXPECTED_VERSION_MISMATCH: expected '$ExpectedVersion' but validated candidate is '$($script:CandidateVersion)'."
    }
    Write-Output "R0_EXPECTED_TARGET_VERSION PASS: expected '$ExpectedVersion' exactly matches candidate '$($script:CandidateVersion)'."
}

function Test-CanonicalSourceInventoryPath([string]$Path) {
    if ([string]::IsNullOrWhiteSpace($Path) -or $Path.Contains('\') -or
        $Path.Contains(':') -or $Path -match '[\x00-\x1f<>:"|?*]' -or
        [IO.Path]::IsPathRooted($Path)) {
        return $false
    }
    foreach ($segment in $Path.Split('/')) {
        if ([string]::IsNullOrEmpty($segment) -or $segment -in @('.', '..') -or
            $segment.EndsWith('.') -or $segment.EndsWith(' ') -or $segment -ieq '.git' -or
            $segment -match '^(?i:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)') {
            return $false
        }
    }
    return $true
}

function Read-SourceInventory([string]$InventoryPath, [string]$SourceRoot) {
    if ([string]::IsNullOrWhiteSpace($InventoryPath) -or
        -not [IO.Path]::IsPathFullyQualified($InventoryPath) -or
        -not (Test-Path -LiteralPath $InventoryPath -PathType Leaf)) {
        throw 'SOURCE_INVENTORY_PATH_INVALID'
    }
    $inventoryFullPath = [IO.Path]::GetFullPath($InventoryPath)
    $root = [IO.Path]::GetFullPath($SourceRoot).TrimEnd([char[]]@('\','/'))
    $rootPrefix = $root + [IO.Path]::DirectorySeparatorChar
    if ($inventoryFullPath.StartsWith($rootPrefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'SOURCE_INVENTORY_PATH_INVALID'
    }
    if (Test-Path -LiteralPath (Join-Path $root '.git')) {
        throw 'SOURCE_INVENTORY_GIT_METADATA_PRESENT'
    }
    try {
        $document = [IO.File]::ReadAllText($inventoryFullPath) | ConvertFrom-Json -ErrorAction Stop
    } catch {
        throw 'SOURCE_INVENTORY_INVALID'
    }
    if ($null -eq $document -or $document -is [array]) { throw 'SOURCE_INVENTORY_INVALID' }
    $propertyNames = @($document.PSObject.Properties.Name)
    if ($propertyNames.Count -ne 2 -or
        $propertyNames -cnotcontains 'schema_version' -or $propertyNames -cnotcontains 'files' -or
        (($document.schema_version -isnot [int]) -and ($document.schema_version -isnot [long])) -or
        $document.schema_version -ne 1 -or $document.files -isnot [array] -or $document.files.Count -eq 0) {
        throw 'SOURCE_INVENTORY_INVALID'
    }
    $seen = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $validated = [Collections.Generic.List[string]]::new()
    foreach ($relative in $document.files) {
        if ($relative -isnot [string] -or -not (Test-CanonicalSourceInventoryPath $relative)) {
            throw 'SOURCE_INVENTORY_ENTRY_INVALID'
        }
        if (-not $seen.Add($relative)) { throw 'SOURCE_INVENTORY_ENTRY_DUPLICATE' }
        $filePath = [IO.Path]::GetFullPath((Join-Path $root `
            ($relative.Replace('/', [IO.Path]::DirectorySeparatorChar))))
        if (-not $filePath.StartsWith($rootPrefix, [StringComparison]::OrdinalIgnoreCase)) {
            throw 'SOURCE_INVENTORY_ENTRY_ESCAPES_SOURCE'
        }
        try {
            $item = Get-Item -LiteralPath $filePath -Force -ErrorAction Stop
        } catch {
            throw 'SOURCE_INVENTORY_MEMBER_MISSING'
        }
        if ($item.PSIsContainer -or (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0)) {
            throw 'SOURCE_INVENTORY_MEMBER_TYPE_INVALID'
        }
        $validated.Add($relative)
    }
    foreach ($relative in $validated) {
        $separator = $relative.IndexOf('/')
        while ($separator -ge 0) {
            if ($seen.Contains($relative.Substring(0, $separator))) {
                throw 'SOURCE_INVENTORY_MEMBER_TYPE_COLLISION'
            }
            $separator = $relative.IndexOf('/', $separator + 1)
        }
    }
    foreach ($required in @('.project-version','olympus/project_version.py')) {
        if (-not $seen.Contains($required)) { throw 'SOURCE_INVENTORY_MEMBER_MISSING' }
    }
    return $validated.ToArray()
}

$script:SourceArchiveInventory = $null
if ($PSBoundParameters.ContainsKey('SourceInventoryPath')) {
    $script:SourceArchiveInventory = @(Read-SourceInventory $SourceInventoryPath $source)
    Write-Output "SOURCE_ARCHIVE_INVENTORY: $($script:SourceArchiveInventory.Count) validated file members."
}

$tempOpencode = Join-Path ([IO.Path]::GetFullPath([IO.Path]::GetTempPath())) 'opencode'
if (-not $RecoveryRunId) { $RecoveryRunId = [guid]::NewGuid().ToString('N') }
if ($RecoveryRunId -notmatch '^[A-Za-z0-9-]{8,80}$') { throw 'RECOVERY_RUN_ID_INVALID' }
$run = Join-Path $tempOpencode ('olympus-release-qualification-' + $RecoveryRunId)
$receiptPath = Join-Path $tempOpencode ('olympus-release-qualification-' + $RecoveryRunId + '.json')
$transcriptPath = Join-Path $tempOpencode ('olympus-release-qualification-' + $RecoveryRunId + '.log')
[IO.Directory]::CreateDirectory($tempOpencode) | Out-Null
$uvRoot = Join-Path $run 'uv-cli'
$uvToolDir = Join-Path $uvRoot 'tools'
$uvToolBinDir = Join-Path $uvRoot 'bin'
$uvCacheDir = Join-Path $uvRoot 'cache'
$uvEnvironmentNames = @('UV_TOOL_DIR','UV_TOOL_BIN_DIR','UV_CACHE_DIR','UV_NO_CONFIG','UV_NO_PROGRESS')
$originalUvEnvironment = @{}
$originalPath = [Environment]::GetEnvironmentVariable('Path', 'Process')
$script:UvCliInstalled = $false
$script:QualificationCliPath = $null
$script:QualificationCliVersion = $null
foreach ($name in $uvEnvironmentNames) {
    $originalUvEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}
. (Join-Path $PSScriptRoot '../installer-test-environment.ps1')
$isolatedEnvironment = $null
$utf8 = [Text.UTF8Encoding]::new($false)
$script:QualificationReceipt = $null
function Save-QualificationReceipt {
    if ($null -ne $script:QualificationReceipt) {
        $script:QualificationReceipt.latest_progress_timestamp = (Get-Date).ToString('o')
        [IO.File]::WriteAllText($receiptPath, ($script:QualificationReceipt | ConvertTo-Json -Depth 15), $utf8)
    }
}

$self = Get-CimInstance Win32_Process -Filter "ProcessId=$PID" -ErrorAction SilentlyContinue
if (-not $self) { throw 'PROCESS_OWNERSHIP_UNAVAILABLE: Cannot record qualification process identity.' }
$parentProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$($self.ParentProcessId)" -ErrorAction SilentlyContinue
if (-not $parentProcess) { throw 'PROCESS_OWNERSHIP_UNAVAILABLE: Cannot record qualification parent identity.' }
$script:QualificationReceipt = [ordered]@{
    task_run_id = $RecoveryRunId
    task = "Olympus $($script:CandidateVersion) release qualification"
    state = 'LIVE_OWNED_WORK'
    ownership_marker = $RecoveryRunId
    expected_result_path = $transcriptPath
    progress_counter = 0
    latest_progress_timestamp = (Get-Date).ToString('o')
    process = [ordered]@{
        pid = [int]$self.ProcessId
        start_time = ([datetime]$self.CreationDate).ToString('o')
        executable_path = [string]$self.ExecutablePath
        exact_command_line = [string]$self.CommandLine
        working_directory = (Get-Location).Path
        parent_pid = [int]$self.ParentProcessId
        parent_start_time = ([datetime]$parentProcess.CreationDate).ToString('o')
        ownership_marker = $RecoveryRunId
    }
}
Save-QualificationReceipt

function Check([string]$id, [bool]$valid, [string]$evidence = '') {
    if (-not $valid) {
        if ($evidence) { throw "$id FAIL`n$evidence" }
        throw "$id FAIL"
    }
    Write-Output "$id PASS"
    $script:QualificationReceipt.progress_counter++
    Save-QualificationReceipt
}

function Invoke-QualificationDiscovery([ValidateSet('agents','plugins')][string]$Query) {
    # An unrelated OpenCode profile can already own the managed service port.
    $arguments = if ($Query -eq 'agents') { @('debug','agents') } else { @('plugin','list') }
    $PSNativeCommandUseErrorActionPreference = $false
    try {
        $stdout = & opencode @arguments --standalone 2>$null | Out-String
        $code = $LASTEXITCODE
    } catch {
        throw "OPENCODE_DISCOVERY_FAILED: could not run $Query."
    }
    if ($code -ne 0) { throw "OPENCODE_DISCOVERY_FAILED: $Query exited with code $code." }
    if ($Query -eq 'plugins') { return $stdout }

    # Never echo the runtime configuration or parser diagnostics in CI logs.
    try { $agents = ConvertFrom-Json -InputObject $stdout -Depth 100 -NoEnumerate -ErrorAction Stop }
    catch { throw 'OPENCODE_DISCOVERY_INVALID: expected a JSON agent list.' }
    if ($agents -isnot [array]) { throw 'OPENCODE_DISCOVERY_INVALID: expected a JSON agent list.' }
    return ,$agents
}

function New-Target([string]$name) {
    $target = Join-Path $run $name
    [IO.Directory]::CreateDirectory($target) | Out-Null
    [IO.File]::WriteAllText((Join-Path $target 'user-notes.txt'), "preserve me`n", $utf8)
    & git -C $target init --quiet
    if ($LASTEXITCODE -ne 0) { throw 'GIT_FIXTURE_INIT_FAIL' }
    & git -C $target -c user.name=Qualification -c user.email=qualification@example.invalid add -- user-notes.txt
    if ($LASTEXITCODE -ne 0) { throw 'GIT_FIXTURE_ADD_FAIL' }
    & git -C $target -c user.name=Qualification -c user.email=qualification@example.invalid commit --quiet -m 'qualification fixture'
    if ($LASTEXITCODE -ne 0) { throw 'GIT_FIXTURE_COMMIT_FAIL' }
    return $target
}

function New-SourceArchive(
    [string]$sourceRoot, [string]$tag, [string]$archivePath, [switch]$MisreportVersion,
    [string[]]$SourceInventory = $null, [switch]$ArchiveSource
) {
    $pack = Join-Path $run ('package-' + [guid]::NewGuid().ToString('N'))
    $top = Join-Path $pack "OpenCode-OlympusAgents-$tag"
    [IO.Directory]::CreateDirectory($top) | Out-Null
    if ($ArchiveSource) {
        if ($null -eq $SourceInventory -or $SourceInventory.Count -eq 0) {
            throw 'SOURCE_INVENTORY_INVALID'
        }
        $files = @($SourceInventory)
    } else {
        # Keep the local archive fixture hermetic: untracked files are excluded and deletions are omitted.
        $files = @(& git -C $sourceRoot ls-files --cached)
        if ($LASTEXITCODE -ne 0 -or $files.Count -eq 0) { throw 'GIT_FIXTURE_SOURCE_INVENTORY_FAIL' }
        $deletedFiles = @(& git -C $sourceRoot ls-files --deleted)
        if ($LASTEXITCODE -ne 0) { throw 'GIT_FIXTURE_SOURCE_DELETION_INVENTORY_FAIL' }
        $files = @($files | Where-Object { $_ -notin $deletedFiles })
        if ($files.Count -eq 0) { throw 'GIT_FIXTURE_SOURCE_INVENTORY_FAIL' }
        $installationGuide = 'docs/INSTALLATION.md'
        if ((Test-Path -LiteralPath (Join-Path $sourceRoot $installationGuide) -PathType Leaf) -and $installationGuide -notin $files) {
            $files += $installationGuide
        }
        # Include only these new release resources before they are committed, not arbitrary untracked files.
        foreach ($relative in @(
            '.project-version',
            'olympus/project_version.py',
            'olympus/package_resources.py',
            'pyproject.toml',
            'MANIFEST.in',
            'olympus/harnesses/opencode/commands/olympus.ultra.md',
            'olympus/harnesses/opencode/commands/olympus.performance.md',
            'olympus/harnesses/opencode/commands/olympus.performance-ultra.md',
            '.opencode/commands/olympus.ultra.md',
            '.opencode/commands/olympus.performance.md',
            '.opencode/commands/olympus.performance-ultra.md'
        )) {
            if ((Test-Path -LiteralPath (Join-Path $sourceRoot $relative) -PathType Leaf) -and $relative -notin $files) {
                $files += $relative
            }
        }
    }
    foreach ($relative in $files) {
        $sourceFile = Join-Path $sourceRoot $relative
        $destination = Join-Path $top $relative
        $destinationParent = Split-Path -Parent $destination
        [IO.Directory]::CreateDirectory($destinationParent) | Out-Null
        Copy-Item -LiteralPath $sourceFile -Destination $destination -Force
    }
    if ($MisreportVersion) {
        [IO.File]::WriteAllText((Join-Path $top '.project-version'), "v0.2.0`n", $utf8)
    } elseif ($tag -in @('v0.3.0-alpha.1','v0.3.0-beta.2','v0.3.0-rc.1')) {
        [IO.File]::WriteAllText((Join-Path $top '.project-version'), "$tag`n", $utf8)
    }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::CreateFromDirectory($pack, $archivePath)
    return $archivePath
}

function Test-QualificationUvTargets {
    $fixturePrefix = [IO.Path]::GetFullPath($run).TrimEnd([char[]]@('\','/')) + [IO.Path]::DirectorySeparatorChar
    foreach ($path in @($uvRoot,$uvToolDir,$uvToolBinDir,$uvCacheDir)) {
        if (-not [IO.Path]::IsPathFullyQualified($path) -or
            -not [IO.Path]::GetFullPath($path).StartsWith($fixturePrefix, [StringComparison]::OrdinalIgnoreCase)) {
            return $false
        }
    }
    return $true
}

function Install-QualificationCli([string]$SourceRoot) {
    if ($script:UvCliInstalled) {
        return [pscustomobject]@{ Text="UV_TOOL_INSTALL: reused isolated candidate CLI`n"; Code=0 }
    }
    $uv = Get-Command uv -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($null -eq $uv) {
        return [pscustomobject]@{ Text='UV_REQUIRED: uv must be installed for release qualification.'; Code=1 }
    }
    $output = (& $uv.Source tool install $SourceRoot 2>&1 | Out-String)
    $code = $LASTEXITCODE
    if ($code -ne 0) { return [pscustomobject]@{ Text=$output; Code=$code } }

    $cli = Get-Command olympus -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($null -eq $cli) {
        return [pscustomobject]@{ Text=$output + "`nUV_TOOL_INSTALL_UNCONFIRMED: uv did not expose the Olympus launcher."; Code=1 }
    }
    $cliPath = [IO.Path]::GetFullPath($cli.Source)
    $binPrefix = [IO.Path]::GetFullPath($uvToolBinDir).TrimEnd([char[]]@('\','/')) + [IO.Path]::DirectorySeparatorChar
    if (-not $cliPath.StartsWith($binPrefix, [StringComparison]::OrdinalIgnoreCase)) {
        return [pscustomobject]@{ Text=$output + "`nUV_TOOL_TARGET_INVALID: Olympus launcher is outside the isolated uv bin directory."; Code=1 }
    }
    $versionOutput = (& $cli.Source --version --json 2>&1 | Out-String)
    $code = $LASTEXITCODE
    if ($code -ne 0) { return [pscustomobject]@{ Text=$output + $versionOutput; Code=$code } }
    try { $versionData = $versionOutput | ConvertFrom-Json -AsHashtable -Depth 30 -ErrorAction Stop }
    catch { return [pscustomobject]@{ Text=$output + "`nUV_TOOL_VERSION_INVALID: Olympus did not return valid JSON version data."; Code=1 } }
    if ($null -eq $versionData.data -or $versionData.data.local_version -cne $script:CandidateVersion) {
        return [pscustomobject]@{ Text=$output + "`nUV_TOOL_VERSION_MISMATCH: Installed CLI version does not match the release candidate."; Code=1 }
    }
    $script:UvCliInstalled = $true
    $script:QualificationCliPath = $cliPath
    $script:QualificationCliVersion = [string]$versionData.data.local_version
    return [pscustomobject]@{
        Text=$output + "OLYMPUS_UV_CLI: version=$($script:QualificationCliVersion) path=$cliPath`n"
        Code=0
    }
}

function Install([string]$target, [string]$archive, [string]$version = '') {
    if (-not $version) { $version = $script:CandidateVersion }
    try {
        $fixture = Expand-ProjectQualificationSource $archive $version
        $output = "OLYMPUS_SOURCE: requested=$version resolved=$version origin=LOCAL_ARCHIVE`n"
        $output += (& pwsh -NoProfile -File (Join-Path $fixture 'scripts/bootstrap.ps1') `
            -Target $target -SourceVersion $version 2>&1 | Out-String)
        $code = $LASTEXITCODE
        if ($code -eq 0) {
            $output += "OLYMPUS_INSTALL: $version READY_OR_NO_CHANGES`n"
            if ($version -ceq $script:CandidateVersion) {
                $cliResult = Install-QualificationCli $fixture
                $output += $cliResult.Text
                $code = $cliResult.Code
            }
        }
        return [pscustomobject]@{ Text=$output; Code=$code }
    } catch { return [pscustomobject]@{ Text=$_.Exception.Message; Code=1 } }
}

function Verify([string]$target, [string]$archive, [string]$version) {
    try {
        $fixture = Expand-ProjectQualificationSource $archive $version
        $bootstrap = Join-Path $fixture 'scripts/bootstrap.ps1'
        $output = (& pwsh -NoProfile -File $bootstrap -Target $target -SourceVersion $version -VerifyOnly 2>&1 | Out-String)
        return [pscustomobject]@{ Text=$output; Code=$LASTEXITCODE }
    } catch {
        $message = $_.Exception.Message
        $reason = if ($message -match '^([A-Z_]+):') { $Matches[1] } else { 'VERIFY_FAILED' }
        return [pscustomobject]@{ Text="OLYMPUS_VERIFY: $version FAIL`nOLYMPUS_VERIFY_REASON: $reason`n$message"; Code=1 }
    }
}

function Expand-ProjectQualificationSource([string]$Archive, [string]$Version) {
    $expanded = Join-Path $run ('project-source-' + [guid]::NewGuid().ToString('N'))
    Expand-Archive -LiteralPath $Archive -DestinationPath $expanded
    $roots = @(Get-ChildItem -LiteralPath $expanded -Force)
    if ($roots.Count -ne 1 -or -not $roots[0].PSIsContainer) { throw 'SOURCE_INVALID: No single archive root.' }
    Assert-ArchiveTag $roots[0].Name $Version
    $declared = Get-DeclaredReleaseVersion $roots[0].FullName
    if ($declared -cne $Version) {
        throw "SOURCE_VERSION_MISMATCH: requested '$Version' but resolved source reports '$declared'."
    }
    return $roots[0].FullName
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

try {
    $isolatedEnvironment = Enter-OlympusInstallerTestEnvironment $run
    [IO.Directory]::CreateDirectory($run) | Out-Null
    foreach ($path in @($uvToolDir,$uvToolBinDir,$uvCacheDir)) {
        [IO.Directory]::CreateDirectory($path) | Out-Null
    }
    $env:UV_TOOL_DIR = $uvToolDir
    $env:UV_TOOL_BIN_DIR = $uvToolBinDir
    $env:UV_CACHE_DIR = $uvCacheDir
    $env:UV_NO_CONFIG = '1'
    $env:UV_NO_PROGRESS = '1'
    $env:PATH = $uvToolBinDir + [IO.Path]::PathSeparator + $env:PATH
    Start-Transcript -LiteralPath $transcriptPath -Force | Out-Null
    $uv = Get-Command uv -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    Check 'R0_UV_CLI_TARGETS_ISOLATED' ((Test-QualificationUvTargets) -and $null -ne $uv) `
        "uv tool, launcher, and cache directories are confined to the disposable qualification run"
    if ($MockOpenCode) {
        $mockBin = Join-Path $run 'mock-bin'
        [IO.Directory]::CreateDirectory($mockBin) | Out-Null
        $fixtureMock = Join-Path $PSScriptRoot 'fixtures/opencode.ps1'
        if (-not (Test-Path -LiteralPath $fixtureMock -PathType Leaf)) { throw 'OPENCODE_STUB_MISSING' }
        $mockScript = Join-Path $mockBin 'opencode.ps1'
        [IO.File]::WriteAllText((Join-Path $mockBin 'opencode.cmd'), "@echo off`r`npwsh -NoProfile -File `"%~dp0opencode.ps1`" %*`r`nexit /b %ERRORLEVEL%`r`n", [Text.Encoding]::ASCII)
        $env:PATH = $mockBin + [IO.Path]::PathSeparator + $env:PATH
        # Exercise both standalone commands with an unusable response before
        # installing the normal fixture. Only the exit code should be reported.
        [IO.File]::WriteAllText($mockScript, @'
if (($args -join ' ') -notin @('debug agents --standalone','plugin list --standalone')) { exit 64 }
Write-Output 'private non-JSON output'
exit 23
'@, $utf8)
        foreach ($query in 'agents','plugins') {
            $failure = $null
            try { $null = Invoke-QualificationDiscovery $query } catch { $failure = $_.Exception.Message }
            Check "R0_DISCOVERY_FAILURE_$query" ($failure -ceq "OPENCODE_DISCOVERY_FAILED: $query exited with code 23.")
        }
        Copy-Item -LiteralPath $fixtureMock -Destination $mockScript -Force
        Write-Output 'RUNTIME_OPEN_CODE: local stub responses; no live OpenCode session or authority smoke.'
    }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $archiveInventoryRepo = Join-Path $run ('archive-inventory-' + [guid]::NewGuid().ToString('N'))
    [IO.Directory]::CreateDirectory($archiveInventoryRepo) | Out-Null
    [IO.File]::WriteAllText((Join-Path $archiveInventoryRepo 'kept.txt'), "staged bytes`n", $utf8)
    [IO.File]::WriteAllText((Join-Path $archiveInventoryRepo 'removed.txt'), "removed bytes`n", $utf8)
    & git -C $archiveInventoryRepo init --quiet
    if ($LASTEXITCODE -ne 0) { throw 'ARCHIVE_INVENTORY_GIT_INIT_FAIL' }
    & git -C $archiveInventoryRepo add -- kept.txt removed.txt
    if ($LASTEXITCODE -ne 0) { throw 'ARCHIVE_INVENTORY_GIT_ADD_FAIL' }
    [IO.File]::WriteAllText((Join-Path $archiveInventoryRepo 'kept.txt'), "current worktree bytes`n", $utf8)
    Remove-Item -LiteralPath (Join-Path $archiveInventoryRepo 'removed.txt') -Force
    [IO.File]::WriteAllText((Join-Path $archiveInventoryRepo 'user-untracked.txt'), "untracked bytes`n", $utf8)
    $archiveInventoryZip = Join-Path $run 'archive-inventory-regression.zip'
    [void](New-SourceArchive $archiveInventoryRepo 'inventory-regression' $archiveInventoryZip)
    $archiveInventoryExpanded = Join-Path $run ('archive-inventory-expanded-' + [guid]::NewGuid().ToString('N'))
    Expand-Archive -LiteralPath $archiveInventoryZip -DestinationPath $archiveInventoryExpanded -ErrorAction Stop
    $archiveInventoryRoot = Join-Path $archiveInventoryExpanded 'OpenCode-OlympusAgents-inventory-regression'
    $keptArchivePath = Join-Path $archiveInventoryRoot 'kept.txt'
    Check 'R0_SOURCE_ARCHIVE_CURRENT_WORKTREE_INVENTORY' (
        (Test-Path -LiteralPath $keptArchivePath -PathType Leaf) -and
        [IO.File]::ReadAllText($keptArchivePath) -eq "current worktree bytes`n" -and
        -not (Test-Path -LiteralPath (Join-Path $archiveInventoryRoot 'removed.txt')) -and
        -not (Test-Path -LiteralPath (Join-Path $archiveInventoryRoot 'user-untracked.txt')))
    $archiveSourceArguments = @{}
    if ($null -ne $script:SourceArchiveInventory) {
        $archiveSourceArguments = @{
            ArchiveSource = $true
            SourceInventory = $script:SourceArchiveInventory
        }
    }
    $candidateArchive = New-SourceArchive $source $script:CandidateVersion (Join-Path $run "candidate-$($script:CandidateVersion).zip") @archiveSourceArguments
    $alphaArchive = New-SourceArchive $source 'v0.3.0-alpha.1' (Join-Path $run 'alpha.zip') @archiveSourceArguments
    $betaArchive = New-SourceArchive $source 'v0.3.0-beta.2' (Join-Path $run 'beta.zip') @archiveSourceArguments
    $rcArchive = New-SourceArchive $source 'v0.3.0-rc.1' (Join-Path $run 'rc.zip') @archiveSourceArguments
    $mismatchArchive = New-SourceArchive $source $script:CandidateVersion (Join-Path $run "mismatch-$($script:CandidateVersion)-to-v020.zip") -MisreportVersion @archiveSourceArguments

    $versionText = $installerText
    $releaseIdentityValid = (Get-DeclaredReleaseVersion $source) -ceq $script:CandidateVersion
    $patternMatch = [regex]::Match($versionText, "(?s)\`$tagPattern\s*=\s*'([^']+)'")
    $versionPattern = if ($patternMatch.Success) { $patternMatch.Groups[1].Value } else { '' }
    $acceptedSyntax = @('v1.2.3','v0.3.0-alpha.1',$script:CandidateVersion,'v2.4.0-rc.12' | Where-Object { $_ -match $versionPattern }).Count -eq 4
    if (-not ($ResumeAtR1 -or $ResumeAtPermissions)) {
        Check 'R0_RELEASE_IDENTITY' $releaseIdentityValid
        Check 'R0_STABLE_CANDIDATE_VERSION' ($script:CandidateVersion -match '^v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)$')
        Check 'R0_SEMVER_VALIDATOR' ($acceptedSyntax -and 'v1.2.3-preview.1' -notmatch $versionPattern)
        Check 'R23_ALPHA_RC_PARSING' (@('v0.3.0-alpha.1','v0.3.0-rc.12' | Where-Object { $_ -match $versionPattern }).Count -eq 2)
        $transitionScript = Join-Path $PSScriptRoot 'tag-transition-stability.ps1'
        $transitionOutput = (& pwsh -NoProfile -File $transitionScript 2>&1 | Out-String)
        Check 'R0_TAG_TRANSITION_STABILITY' ($LASTEXITCODE -eq 0 -and
            $transitionOutput -match 'PRE_TAG_SEMANTIC_VALIDATION: PASS' -and
            $transitionOutput -match 'SIMULATED_POST_TAG_SEMANTIC_VALIDATION: PASS' -and
            $transitionOutput -match 'TAG-TRANSITION-STABILITY QUALIFICATION: PASS') ("exit=$LASTEXITCODE`n$transitionOutput")
    } elseif ($ResumeAtR1) { Write-Output 'REVALIDATION_START: R1 (previously collected R0/alpha/RC gates not rerun).' }
    else { Write-Output 'REVALIDATION_START: permission checks (previously collected R0/alpha/RC gates not rerun).' }

    # The current prerelease request uses a local ZIP with the same GitHub tag-root layout.
    $target = New-Target 'fresh-candidate-default'
    $first = Install $target $candidateArchive
    $expectedCliBin = [IO.Path]::GetFullPath($uvToolBinDir).TrimEnd([char[]]@('\','/'))
    $reportedCliPath = $script:QualificationCliPath
    $cliPathIsIsolated = ($null -ne $reportedCliPath -and
        $reportedCliPath.StartsWith($expectedCliBin + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase))
    $cliVersionMatches = $script:QualificationCliVersion -ceq $script:CandidateVersion
    $uvToolDirExists = Test-Path -LiteralPath $uvToolDir -PathType Container
    $uvToolBinExists = Test-Path -LiteralPath $uvToolBinDir -PathType Container
    $cliFixtureCheckResult = if ($first.Code -ne 0) { 'INSTALL_FAILED' }
        elseif ((Test-QualificationUvTargets) -and $cliPathIsIsolated -and $cliVersionMatches -and
            $uvToolDirExists -and $uvToolBinExists) { 'PASS' }
        else { 'FAIL' }
    $script:QualificationReceipt.cli_fixture = [ordered]@{
        expected_bin = $expectedCliBin
        reported_launcher = $reportedCliPath
        launcher_is_isolated = $cliPathIsIsolated
        installed_version = $script:QualificationCliVersion
        version_matches_candidate = $cliVersionMatches
        tool_dir_exists = $uvToolDirExists
        tool_bin_exists = $uvToolBinExists
        check_result = $cliFixtureCheckResult
    }
    Save-QualificationReceipt
    Check 'R1_ISOLATED_CLI_FIXTURE_DESTINATION' ($cliFixtureCheckResult -eq 'PASS') `
        ("result=$cliFixtureCheckResult; expected_bin=$expectedCliBin; launcher=$reportedCliPath; " +
            "launcher_is_isolated=$cliPathIsIsolated; installed_version=$($script:QualificationCliVersion); " +
            "version_matches_candidate=$cliVersionMatches; tool_dir_exists=$uvToolDirExists; tool_bin_exists=$uvToolBinExists")
    $currentRoles = @('kael','veyra','kovan','vera','atlas','talos')
    if (-not $ResumeAtPermissions) {
        $r1Pass = ($first.Code -eq 0 -and
            $first.Text -match "OLYMPUS_SOURCE: requested=$($script:CandidateRegex) resolved=$($script:CandidateRegex) origin=LOCAL_ARCHIVE" -and
            $first.Text -match "OLYMPUS_INSTALL: $($script:CandidateRegex) READY_OR_NO_CHANGES")
        if (-not $r1Pass) { Write-Output "R1_INSTALL_OUTPUT: $($first.Text)" }
        Check 'R1_CANDIDATE_RESOLVED_CANDIDATE' $r1Pass
        $paths = @('opencode.jsonc', '.opencode/orchestrator-install.json',
            '.opencode/plugins/olympus-activity/activity.ts', '.opencode/plugins/olympus-activity/tui.tsx',
            '.opencode/scripts/worktree-setup.ps1',
            '.opencode/scripts/olympus-shell-deadline/index.ts')
        $paths += @($currentRoles | ForEach-Object { ".opencode/agents/$_.md" })
        Check 'R2_CANDIDATE_ROSTER_FILES' (@($paths | Where-Object { -not (Test-Path -LiteralPath (Join-Path $target $_) -PathType Leaf) }).Count -eq 0 -and
            -not (Test-Path -LiteralPath (Join-Path $target '.opencode/agents/aegis.md')) -and
            -not (Test-Path -LiteralPath (Join-Path $target '.opencode/commands/maintain.md')))
        $manifestPath = Join-Path $target '.opencode/orchestrator-install.json'
        $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
        Check 'R2_CANDIDATE_MANIFEST_VERSION_AND_OWNERSHIP' ($manifest.schema_version -eq 1 -and
            $manifest.installed_version -eq $script:CandidateVersion -and $manifest.managed_files.Count -eq 11 -and
            @($manifest.managed_files | Where-Object path -match '^\.opencode/(commands/|agents/(?:orin|argus|aegis|maintenance|helios|nox|thales|sorin)\.md$)').Count -eq 0)

        $betaVerify = Verify $target $candidateArchive $script:CandidateVersion
        Check 'R24_CANDIDATE_INSTALL_VERIFY_PASS' ($betaVerify.Code -eq 0 -and $betaVerify.Text -match "(?m)^OLYMPUS_VERIFY: $($script:CandidateRegex) PASS\s*$")

        Push-Location $target
        try {
            $agents = Invoke-QualificationDiscovery agents
            Check 'R3_EFFECTIVE_AGENTS' (@($agents | Where-Object id -in $currentRoles).Count -eq 6 -and
                @($agents | Where-Object id -in @('maintenance','sorin','aegis','orin','argus','helios','nox','thales')).Count -eq 0)
            $plugins = Invoke-QualificationDiscovery plugins
            Check 'R9_HUD_DISCOVERY' ($plugins -match 'olympus-activity')
        } finally { Pop-Location }
        $expected = @{
            kael=@('gpt-6-luna', 'medium','primary'); atlas=@('gpt-6.3-astra', 'low','all')
            talos=@('gpt-6.3-astra', 'low','subagent'); veyra=@('gpt-6.3-astra', 'low','subagent')
            kovan=@('gpt-6-luna', 'high','subagent'); vera=@('gpt-6-luna', 'high','subagent')
        }
        foreach ($id in $expected.Keys) {
            $agent = @($agents | Where-Object id -eq $id)
            Check "R5_MODEL_$id" ($agent.Count -eq 1 -and $agent[0].model.id -eq $expected[$id][0] -and
                $agent[0].model.variant -eq $expected[$id][1] -and $agent[0].mode -eq $expected[$id][2])
        }
        $kaelText = [IO.File]::ReadAllText((Join-Path $target '.opencode/agents/kael.md'))
        Check 'R4_CONTEXTUAL_MAINTENANCE_ON_KAEL' ($kaelText -match 'Kael is the only root orchestrator' -and
            $kaelText -match 'There is no separate maintenance role, command' -and
            -not (Test-Path -LiteralPath (Join-Path $target '.opencode/agents/aegis.md')) -and
            -not (Test-Path -LiteralPath (Join-Path $target '.opencode/commands/maintain.md')))
    } else {
        Write-Output 'REVALIDATION_START: R4_PERMISSION_CHECKS (R1-R4 discovery gates already collected; no gate assertions rerun).'
        if ($first.Code -ne 0) { throw 'Fixture setup failed while restoring permission check context.' }
        Push-Location $target
        try { $agents = Invoke-QualificationDiscovery agents }
        finally { Pop-Location }
    }
    $k = @($agents | Where-Object id -eq kovan)[0]
    $talos = @($agents | Where-Object id -eq talos)[0]
    $kael = @($agents | Where-Object id -eq kael)[0]
    $kaelChildren = @($kael.permissions | Where-Object { $_.action -eq 'subagent' -and $_.effect -eq 'allow' } | ForEach-Object resource)
    $expectedChildren = @('atlas','veyra','kovan','vera','talos')
    Check 'R4_KAEL_CAN_ROUTE_CANONICAL_SPECIALISTS' ($kaelChildren.Count -eq $expectedChildren.Count -and
        @($expectedChildren | Where-Object { $_ -notin $kaelChildren }).Count -eq 0)
    $atlas = @($agents | Where-Object id -eq atlas)[0]
    $atlasChildren = @($atlas.permissions | Where-Object { $_.action -eq 'subagent' -and $_.effect -eq 'allow' } | ForEach-Object resource | Sort-Object)
    Check 'R4_ATLAS_CANNOT_ROUTE_CHILDREN' ($atlasChildren.Count -eq 0)
    function Perm($a, [string]$action, [string]$effect) {
        @($a.permissions | Where-Object { $_.action -eq $action -and $_.resource -eq '*' -and $_.effect -eq $effect }).Count -gt 0
    }
    Check 'R10_TRUSTED_AUTONOMY' ((Perm $k shell allow) -and (Perm $k edit allow) -and
        (Perm $talos shell deny) -and (Perm $talos edit deny))
    $kaelText = [IO.File]::ReadAllText((Join-Path $target '.opencode/agents/kael.md'))
    $modelRegistry = [IO.File]::ReadAllText((Join-Path $source 'olympus/core/models.toml'))
    $canonicalRoles = @([regex]::Matches($modelRegistry, '(?m)^\[roles\.([a-z][a-z0-9_-]*)\]\s*$') |
        ForEach-Object { $_.Groups[1].Value } | Sort-Object -Unique)
    $expectedRoles = @($currentRoles | Sort-Object -Unique)
    $effectiveRoles = @($agents | Where-Object { $_.id -in $canonicalRoles } |
        ForEach-Object { $_.id } | Sort-Object -Unique)
    $policyText = [IO.File]::ReadAllText((Join-Path $source 'olympus/policies/orchestration.toml'))
    $policyCap = [regex]::Match($policyText, '(?m)^max_children\s*=\s*(\d+)\s*$')
    $renderedCaps = @([regex]::Matches($kaelText, 'MAX_ACTIVE_CHILDREN\s*=\s*(\d+)'))
    $roleContract = ($canonicalRoles.Count -eq 6 -and $expectedRoles.Count -eq 6 -and
        @($canonicalRoles | Where-Object { $_ -notin $expectedRoles }).Count -eq 0 -and
        @($expectedRoles | Where-Object { $_ -notin $canonicalRoles }).Count -eq 0 -and
        $effectiveRoles.Count -eq 6 -and
        @($effectiveRoles | Where-Object { $_ -notin $canonicalRoles }).Count -eq 0)
    $capContract = ($policyCap.Success -and $policyCap.Groups[1].Value -eq '10' -and
        $renderedCaps.Count -gt 0 -and
        @($renderedCaps | Where-Object { $_.Groups[1].Value -ne $policyCap.Groups[1].Value }).Count -eq 0)
    Check 'R11_NAMESPACED_PARALLEL_POLICY' ($roleContract -and $capContract)

    # Prerelease identifiers are accepted end-to-end for current source archives.
    foreach ($entry in @(@('alpha','v0.3.0-alpha.1',$alphaArchive), @('beta','v0.3.0-beta.2',$betaArchive), @('rc','v0.3.0-rc.1',$rcArchive))) {
        $semverTarget = New-Target ('semver-' + $entry[0])
        $result = Install $semverTarget $entry[2] $entry[1]
        $semverManifestPath = Join-Path $semverTarget '.opencode/orchestrator-install.json'
        $semverManifest = if (Test-Path -LiteralPath $semverManifestPath) { Get-Content -LiteralPath $semverManifestPath -Raw | ConvertFrom-Json } else { $null }
        Check ('R14_' + $entry[0].ToUpperInvariant() + '_ACCEPTED') ($result.Code -eq 0 -and
            $result.Text -match ('OLYMPUS_SOURCE: requested=' + [regex]::Escape($entry[1]) + ' resolved=' + [regex]::Escape($entry[1])) -and
            $null -ne $semverManifest -and $semverManifest.installed_version -eq $entry[1])
    }
    function New-SourceIdentityFixture([string]$Name, [string]$CanonicalVersion, [string]$InstallerVersion = '') {
        $identityRoot = Join-Path $run ('source-identity-' + $Name)
        [IO.Directory]::CreateDirectory($identityRoot) | Out-Null
        [IO.File]::WriteAllText((Join-Path $identityRoot 'install.ps1'),
            "[string]`$Version = '$InstallerVersion'`n", $utf8)
        [IO.File]::WriteAllText((Join-Path $identityRoot '.project-version'), "$CanonicalVersion`n", $utf8)
        return $identityRoot
    }
    function Test-SourceIdentityRejected(
        [string]$Fixture, [string]$ExpectedError
    ) {
        $rejected = $false
        try { [void](Get-DeclaredReleaseVersion $Fixture) }
        catch { $rejected = $_.Exception.Message.StartsWith($ExpectedError + ':', [StringComparison]::Ordinal) }
        return $rejected
    }
    $unsupportedIdentity = New-SourceIdentityFixture 'unsupported' 'v0.3.0-preview.1'
    $malformedIdentity = New-SourceIdentityFixture 'malformed' 'v0.3.0-alpha.01'
    Check 'R14_INVALID_PRERELEASE_IDENTITIES_REJECTED' (
        (Test-SourceIdentityRejected $unsupportedIdentity 'SOURCE_INVALID') -and
        (Test-SourceIdentityRejected $malformedIdentity 'SOURCE_INVALID')
    )
    $contradictoryIdentity = New-SourceIdentityFixture 'contradictory' 'v0.3.0-alpha.1' 'v0.3.0-beta.2'
    Check 'R14_CONTRADICTORY_PRERELEASE_IDENTITY_REJECTED' (
        Test-SourceIdentityRejected $contradictoryIdentity 'SOURCE_VERSION_MISMATCH'
    )

    $otherBetaTarget = New-Target 'verify-other-beta'
    $otherBetaInstall = Install $otherBetaTarget $betaArchive 'v0.3.0-beta.2'
    if ($otherBetaInstall.Code -ne 0) { throw 'Other-beta fixture install failed before version verification.' }
    $otherBetaVerify = Verify $otherBetaTarget $candidateArchive $script:CandidateVersion
    Check 'R24_CANDIDATE_VS_OTHER_BETA_FAIL' ($otherBetaVerify.Code -ne 0 -and
        $otherBetaVerify.Text -match 'OLYMPUS_VERIFY_REASON: INSTALLED_VERSION_MISMATCH')

    $driftTarget = New-Target 'verify-managed-hash-drift'
    $driftInstall = Install $driftTarget $candidateArchive $script:CandidateVersion
    if ($driftInstall.Code -ne 0) { throw 'Candidate fixture install failed before managed drift verification.' }
    $driftFile = Join-Path $driftTarget '.opencode/agents/kael.md'
    [IO.File]::AppendAllText($driftFile, "`n# verification drift`n", $utf8)
    $driftSnapshot = Get-ProjectSnapshot $driftTarget
    $hashDrift = Verify $driftTarget $candidateArchive $script:CandidateVersion
    Check 'R24_MANAGED_HASH_DRIFT_FAIL' ($hashDrift.Code -ne 0 -and
        $hashDrift.Text -match 'OLYMPUS_VERIFY_REASON: MANAGED_FILE_MISMATCH' -and
        (Get-ProjectSnapshot $driftTarget) -ceq $driftSnapshot)

    $missingTarget = New-Target 'verify-managed-file-missing'
    $missingInstall = Install $missingTarget $candidateArchive $script:CandidateVersion
    if ($missingInstall.Code -ne 0) { throw 'Candidate fixture install failed before missing-file verification.' }
    $missingFile = Join-Path $missingTarget '.opencode/agents/kael.md'
    Remove-Item -LiteralPath $missingFile -Force
    $missingSnapshot = Get-ProjectSnapshot $missingTarget
    $missingVerify = Verify $missingTarget $candidateArchive $script:CandidateVersion
    Check 'R24_MANAGED_FILE_MISSING_FAIL' ($missingVerify.Code -ne 0 -and
        $missingVerify.Text -match "(?m)^OLYMPUS_VERIFY: $($script:CandidateRegex) FAIL\s*$" -and
        $missingVerify.Text -match 'OLYMPUS_VERIFY_REASON: MANAGED_FILE_MISSING' -and
        (Get-ProjectSnapshot $missingTarget) -ceq $missingSnapshot)

    $retiredAgentTarget = New-Target 'verify-retired-agent-active'
    $retiredInstall = Install $retiredAgentTarget $candidateArchive $script:CandidateVersion
    if ($retiredInstall.Code -ne 0) { throw 'Candidate fixture install failed before retired-agent verification.' }
    [IO.File]::WriteAllText((Join-Path $retiredAgentTarget '.opencode/agents/aegis.md'), "id: aegis`n", $utf8)
    $retiredAgentSnapshot = Get-ProjectSnapshot $retiredAgentTarget
    $retiredVerify = Verify $retiredAgentTarget $candidateArchive $script:CandidateVersion
    Check 'R24_CANDIDATE_ROSTER_REJECTS_MAINTENANCE' ($retiredVerify.Code -ne 0 -and
        $retiredVerify.Text -match 'OLYMPUS_VERIFY_REASON: ROSTER_MISMATCH' -and
        (Get-ProjectSnapshot $retiredAgentTarget) -ceq $retiredAgentSnapshot)

    $sourceMismatchVerify = Verify $target $mismatchArchive $script:CandidateVersion
    Check 'R24_REQUESTED_SOURCE_VERSION_MISMATCH_FAIL' ($sourceMismatchVerify.Code -ne 0 -and
        $sourceMismatchVerify.Text -match 'OLYMPUS_VERIFY_REASON: SOURCE_VERSION_MISMATCH')

    # Only the two global/OpenCode public wrappers remain.
    function Test-PublicWrapperSource([string]$Content, [string]$Action) {
        $valid = if ($Action -eq 'install') {
            $Content.Contains('https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest/download/install-olympus.ps1')
        } else { $Content.Contains('uninstall --execute') }
        return ($valid -and $Content -notmatch '-Harness|-Scope|-Target|/master/')
    }

    $wrapperIssues = @()
    foreach ($entry in @(
        @('install/global/opencode.ps1','install'),
        @('uninstall/global/opencode.ps1','uninstall')
    )) {
        $relative = $entry[0]
        $wrapperText = [IO.File]::ReadAllText((Join-Path $source ($relative -replace '/', [IO.Path]::DirectorySeparatorChar)))
        if (-not (Test-PublicWrapperSource $wrapperText $entry[1])) {
            $wrapperIssues += $relative
        }
    }
    Check 'R25_CURRENT_GLOBAL_OPENCODE_WRAPPERS' ($wrapperIssues.Count -eq 0) ($wrapperIssues -join ', ')

    function Test-UnifiedEntrypointSource([string]$Content, [string]$Action) {
        $forceContract = $true
        if ($Action -eq 'install') {
            $forceContract = $Content.Contains('[switch]$Force') -and
                $Content.Contains('UPDATE_FORCE_MODE_INVALID') -and
                $Content.Contains("'UPDATE_DOWNGRADE_BLOCKED'") -and
                $Content.Contains('[switch]$Force') -and
                $Content.Contains("`$launcherArgs += '-Force'") -and
                $Content.Contains("`$requiredLauncherMarkers")
        }
        return ($Content.Contains('$launcherUrl = "https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/$tag/scripts/launch-latest.ps1"') -and
            $Content.Contains('https://api.github.com/repos/Edulynch/OpenCode-OlympusAgents/releases/latest') -and
            $Content.Contains("Assert-BootstrapReleaseBoolean `$release 'immutable' `$true") -and
            $Content.Contains('LATEST_RELEASE_MUTABLE') -and
            $Content.Contains('LATEST_RELEASE_IDENTITY_MISMATCH') -and
            $Content.Contains('LAUNCHER_BOOTSTRAP_CONTRACT_MISSING') -and
            $Content.Contains('no older launcher fallback is attempted') -and
            -not $Content.Contains('/master/scripts/launch-latest.ps1') -and
            $Content.Contains('Invoke-WebRequest -Uri $launcherUrl -OutFile $ownedLauncher -Headers $headers -ErrorAction Stop') -and
            $Content.Contains("'-Action', '$Action'") -and
            -not $Content.Contains('$selectedHarness') -and -not $Content.Contains("'-Target'") -and
            $forceContract)
    }
    $unifiedEntrypointIssues = @()
    foreach ($entry in @(@('install-olympus.ps1','install'), @('uninstall-olympus.ps1','uninstall'))) {
        $entryText = [IO.File]::ReadAllText((Join-Path $source $entry[0]))
        if (-not (Test-UnifiedEntrypointSource $entryText $entry[1])) {
            $unifiedEntrypointIssues += $entry[0]
        }
    }
    Check 'R25_UNIFIED_ENTRYPOINTS_IMMUTABLE_BOOTSTRAP_AND_ACTION' ($unifiedEntrypointIssues.Count -eq 0) ($unifiedEntrypointIssues -join ', ')
    $installEntryText = [IO.File]::ReadAllText((Join-Path $source 'install-olympus.ps1'))
    $uninstallEntryText = [IO.File]::ReadAllText((Join-Path $source 'uninstall-olympus.ps1'))
    Check 'R25_UNIFIED_ENTRYPOINT_MUTATIONS_REJECTED' (
        -not (Test-UnifiedEntrypointSource ($installEntryText.Replace('/$tag/scripts/launch-latest.ps1', '/master/scripts/launch-latest.ps1')) 'install') -and
        -not (Test-UnifiedEntrypointSource ($installEntryText.Replace("'-Action', 'install'", "'-Action', 'uninstall'")) 'install') -and
        -not (Test-UnifiedEntrypointSource ($installEntryText.Replace("`$launcherArgs += '-Force'", "`$launcherArgs += '-Update'")) 'install') -and
        -not (Test-UnifiedEntrypointSource ($uninstallEntryText.Replace("'-Action', 'uninstall'", "'-Action', 'install'")) 'uninstall'))

    $launcherSource = [IO.File]::ReadAllText((Join-Path $source 'scripts/launch-latest.ps1'))
    Check 'R25_FORCE_REQUIRES_IMMUTABLE_BOOTSTRAP_AND_NO_DOWNGRADE' (
        $installEntryText.Contains('[switch]$Force') -and
        $installEntryText.Contains('UPDATE_FORCE_MODE_INVALID') -and
        $installEntryText.Contains('UPDATE_DOWNGRADE_BLOCKED') -and
        $launcherSource.Contains('[switch]$Force') -and
        $launcherSource.Contains('UPDATE_FORCE_MODE_INVALID') -and
        $launcherSource.Contains('UPDATE_DOWNGRADE_BLOCKED') -and
        $launcherSource.Contains("`$args += '-Force'") -and
        $launcherSource.Contains("`$Update = `$true")
    )

    $sample = [IO.File]::ReadAllText((Join-Path $source 'install/global/opencode.ps1'))
    $badMutable = $sample.Replace('/releases/latest/download/install-olympus.ps1',
        '/master/scripts/launch-latest.ps1')
    $badWrongHarness = $sample + "`n# -Harness all"
    $badForeignSource = $sample.Replace('https://github.com/Edulynch/OpenCode-OlympusAgents/',
        'https://example.invalid/')
    $badOldTag = $sample.Replace('/releases/latest/download/install-olympus.ps1',
        '/v0.4.6/scripts/launch-latest.ps1')
    Check 'R25_PUBLIC_WRAPPER_MUTATIONS_REJECTED' (
        -not (Test-PublicWrapperSource $badMutable 'install') -and
        -not (Test-PublicWrapperSource $badWrongHarness 'install') -and
        -not (Test-PublicWrapperSource $badForeignSource 'install') -and
        -not (Test-PublicWrapperSource $badOldTag 'install'))

    $changelog = [IO.File]::ReadAllText((Join-Path $source 'CHANGELOG.md'))
    $notesStart = $changelog.IndexOf($script:CandidateHeading, [StringComparison]::Ordinal)
    if ($notesStart -lt 0) { throw "Release-notes section for $($script:CandidateVersion) is missing." }
    $afterCandidate = $changelog.Substring($notesStart + $script:CandidateHeading.Length)
    $nextRelease = [regex]::Match($afterCandidate, '(?m)^##[ \t]+v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-(?:alpha|beta|rc)\.(?:0|[1-9][0-9]*))?(?:[ \t]+[^\r\n]*)?\r?$')
    $notesEnd = if ($nextRelease.Success) { $notesStart + $script:CandidateHeading.Length + $nextRelease.Index } else { $changelog.Length }
    if ($notesEnd -le $notesStart) { throw "Release-notes section for $($script:CandidateVersion) is unbounded." }
    $releaseNotes = $changelog.Substring($notesStart, $notesEnd - $notesStart)
    $historicalHeading = [regex]::Match($changelog, '(?m)^## v0\.11\.0\r?$')
    if (-not $historicalHeading.Success) { throw 'Historical v0.11.0 release notes are missing.' }
    $historicalStart = $historicalHeading.Index
    $afterHistorical = $changelog.Substring($historicalStart + $historicalHeading.Length)
    $nextHistoricalRelease = [regex]::Match($afterHistorical, '(?m)^##[ \t]+v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-(?:alpha|beta|rc)\.(?:0|[1-9][0-9]*))?(?:[ \t]+[^\r\n]*)?\r?$')
    $historicalEnd = if ($nextHistoricalRelease.Success) {
        $historicalStart + $historicalHeading.Length + $nextHistoricalRelease.Index
    } else { $changelog.Length }
    $historicalNotes = $changelog.Substring($historicalStart, $historicalEnd - $historicalStart)
    $historicalV0111Heading = [regex]::Match($changelog, '(?m)^## v0\.11\.1\r?$')
    if (-not $historicalV0111Heading.Success) { throw 'Historical v0.11.1 release notes are missing.' }
    $historicalV0111Start = $historicalV0111Heading.Index
    $afterHistoricalV0111 = $changelog.Substring($historicalV0111Start + $historicalV0111Heading.Length)
    $nextHistoricalV0111Release = [regex]::Match($afterHistoricalV0111, '(?m)^##[ \t]+v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-(?:alpha|beta|rc)\.(?:0|[1-9][0-9]*))?(?:[ \t]+[^\r\n]*)?\r?$')
    $historicalV0111End = if ($nextHistoricalV0111Release.Success) {
        $historicalV0111Start + $historicalV0111Heading.Length + $nextHistoricalV0111Release.Index
    } else { $changelog.Length }
    $historicalV0111Notes = $changelog.Substring($historicalV0111Start, $historicalV0111End - $historicalV0111Start)
    $installGuideUrl = "https://github.com/Edulynch/OpenCode-OlympusAgents/blob/$($script:CandidateVersion)/docs/INSTALLATION.md"
    $installGuide = [IO.File]::ReadAllText((Join-Path $source 'docs/INSTALLATION.md'))
    $verifyGuideUrl = "$installGuideUrl#release-selection-identity-and-executable-source"
    $verifyGuideHeadingExists = $installGuide -match '(?im)^##\s+Release selection, identity, and executable source\s*$'
    Check 'R25_RELEASE_NOTES_INSTALLATION' ($releaseNotes -match '(?im)^##\s+Installation\s*$' -and
        $releaseNotes.Contains($installGuideUrl) -and $releaseNotes -match '(?i)Fast Install' -and
        $releaseNotes -match '(?i)Fast Uninstall')
    Check 'R25_RELEASE_NOTES_VERIFY_INSTALLATION' ($releaseNotes -match '(?im)^##\s+Verify installation\s*$' -and
        $releaseNotes.Contains($verifyGuideUrl) -and $verifyGuideHeadingExists -and
        $releaseNotes -match '(?i)read-only|VerifyOnly')
    Check 'R25_RELEASE_NOTES_KEEP_COMMANDS_IN_INSTALL_GUIDE' ($releaseNotes -notmatch '(?i)(?:raw\.githubusercontent\.com/Edulynch/OpenCode-OlympusAgents/|github\.com/Edulynch/OpenCode-OlympusAgents/(?:raw|blob)/)[^\r\n]+?\.ps1' -and
        $releaseNotes -notmatch '(?i)\b(?:irm|iwr|Invoke-WebRequest)\b[^\r\n]*\.ps1')
    $historicalHighlightsMatch = [regex]::Match($historicalNotes, '(?ims)^### Highlights\r?\n(?<body>.*?)(?=^### |^## |\z)')
    $historicalHighlights = if ($historicalHighlightsMatch.Success) { $historicalHighlightsMatch.Groups['body'].Value } else { '' }
    $requiredHighlights = @('yield its model turn', 'terminal-result reconciliation',
        '/olympus.ultra <prompt>', '/olympus.performance <prompt>', 'native batched dispatch',
        'approval before implementation', 'before/after correctness validation',
        'internal FAST qualification profile', 'human CLI output',
        '`--verbose`', '`--json` payloads and exit codes remain unchanged',
        '`openai/gpt-6.2-sol`', 'explicit user overrides')
    $missingHighlights = @($requiredHighlights | Where-Object { -not $historicalHighlights.Contains($_) })
    Check 'R25_V0110_RELEASE_HIGHLIGHTS' ($missingHighlights.Count -eq 0)
    $historicalCapabilityMatch = [regex]::Match($historicalNotes, '(?ims)^### Capability limits\r?\n(?<body>.*?)(?=^### |^## |\z)')
    $capabilityLimits = if ($historicalCapabilityMatch.Success) { $historicalCapabilityMatch.Groups['body'].Value } else { '' }
    $compatibilityDocs = [IO.File]::ReadAllText((Join-Path $source 'README.md')) + "`n" +
        [IO.File]::ReadAllText((Join-Path $source 'docs/INSTALLATION.md')) + "`n" +
        [IO.File]::ReadAllText((Join-Path $source 'docs/DEVELOPMENT.md'))
    Check 'R25_V0110_CAPABILITY_LIMITS_NOT_OVERCLAIMED' (
        $capabilityLimits -match '(?i)prompt-level guard, not deterministic native argument validation' -and
        $capabilityLimits -match '(?i)not a hard runtime or concurrent-root quota' -and
        $capabilityLimits -match '(?i)does not guarantee simultaneous CPU inference or a latency improvement' -and
        $capabilityLimits -match '(?i)Unowned command collisions fail closed' -and
        $capabilityLimits -match '(?i)Windows with PowerShell 7' -and
        $capabilityLimits -match '(?i)Python 3\.11\+' -and
        $capabilityLimits -match '(?i)OpenCode V2' -and
        $capabilityLimits -match '(?i)Local static and mock fixtures do not establish a public-endpoint install' -and
        $capabilityLimits -match '(?i)provider access or inference' -and
        $capabilityLimits -match '(?i)native permission UI/approval' -and
        $compatibilityDocs -notmatch '(?i)older CLIs|orchestration\.max_children.{0,80}rejected')
    $activeHighlightsMatch = [regex]::Match($releaseNotes, '(?ims)^### Highlights\r?\n(?<body>.*?)(?=^### |^## |\z)')
    $activeHighlights = if ($activeHighlightsMatch.Success) { $activeHighlightsMatch.Groups['body'].Value } else { '' }
    $activeCapabilityMatch = [regex]::Match($releaseNotes, '(?ims)^### Capability limits\r?\n(?<body>.*?)(?=^### |^## |\z)')
    $activeCapabilityLimits = if ($activeCapabilityMatch.Success) { $activeCapabilityMatch.Groups['body'].Value } else { '' }
    $historicalV0111HighlightsMatch = [regex]::Match($historicalV0111Notes, '(?ims)^### Highlights\r?\n(?<body>.*?)(?=^### |^## |\z)')
    $historicalV0111Highlights = if ($historicalV0111HighlightsMatch.Success) { $historicalV0111HighlightsMatch.Groups['body'].Value } else { '' }
    $historicalV0111CapabilityMatch = [regex]::Match($historicalV0111Notes, '(?ims)^### Capability limits\r?\n(?<body>.*?)(?=^### |^## |\z)')
    $historicalV0111CapabilityLimits = if ($historicalV0111CapabilityMatch.Success) { $historicalV0111CapabilityMatch.Groups['body'].Value } else { '' }
    Check 'R25_ACTIVE_RELEASE_NOTES_REQUIRED_SECTIONS' (
        -not [string]::IsNullOrWhiteSpace($activeHighlights) -and
        -not [string]::IsNullOrWhiteSpace($activeCapabilityLimits))
    Check 'R25_V0111_RELEASE_HIGHLIGHTS_AND_LIMITS' (
        $historicalV0111Highlights -match '(?i)24-line overview' -and
        $historicalV0111Highlights -match '(?i)54 CLI command/subcommand routes' -and
        $historicalV0111Highlights -match '(?i)without downloading or running the installer' -and
        $historicalV0111Highlights -match '(?i)without changing which checks run' -and
        $historicalV0111CapabilityLimits -match '(?i)recorded versions only; it is not an integrity check' -and
        $historicalV0111CapabilityLimits -match '(?i)Windows with PowerShell 7' -and
        $historicalV0111CapabilityLimits -match '(?i)Python 3\.11\+' -and
        $historicalV0111CapabilityLimits -match '(?i)OpenCode V2')
    $mutableExecutableUrl = '(?i)(?:raw\.githubusercontent\.com/Edulynch/OpenCode-OlympusAgents/(?:master|main|refs/heads/(?:master|main))/[^\s]+?\.ps1|github\.com/Edulynch/OpenCode-OlympusAgents/(?:raw|blob)/(?:master|main)/[^\s]+?\.ps1)'
    Check 'R25_RELEASE_NO_MUTABLE_EXECUTABLE_SOURCE' ($releaseNotes -notmatch $mutableExecutableUrl -and
        $versionText -match 'archive/refs/tags/\$Version\.zip')

    $releaseGate = Join-Path $PSScriptRoot 'github-release-notes.ps1'
    $gateGood = (& pwsh -NoProfile -File $releaseGate -Version $script:CandidateVersion -ReleaseBody $releaseNotes 2>&1 | Out-String)
    Check 'R26_RELEASE_GATE_ACCEPTS_PINNED_HARNESS_COMMANDS' ($LASTEXITCODE -eq 0 -and $gateGood -match "RELEASE_NOTES_CONTRACT: $($script:CandidateRegex) PASS") ("exit=$LASTEXITCODE`n$gateGood")
    $gateDerived = (& pwsh -NoProfile -File $releaseGate -ReleaseBody $releaseNotes 2>&1 | Out-String)
    Check 'R26_RELEASE_GATE_DERIVES_CANDIDATE_VERSION' ($LASTEXITCODE -eq 0 -and
        $gateDerived -match "RELEASE_NOTES_CONTRACT: $($script:CandidateRegex) PASS")
    $gateBad = (& pwsh -NoProfile -File $releaseGate -Version $script:CandidateVersion -ReleaseBody ($releaseNotes -replace '(?s)## Verify installation.*', '') 2>&1 | Out-String)
    Check 'R26_RELEASE_GATE_REJECTS_MISSING_VERIFY' ($LASTEXITCODE -ne 0 -and $gateBad -match 'RELEASE_NOTES_VERIFY_MISSING')
    $gateMutableWrapperBody = $releaseNotes + [Environment]::NewLine + 'irm https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/master/install/global/opencode.ps1 | iex'
    $gateMutableWrapper = (& pwsh -NoProfile -File $releaseGate -Version $script:CandidateVersion -ReleaseBody $gateMutableWrapperBody 2>&1 | Out-String)
    Check 'R26_GATE_REJECTS_MUTABLE_WRAPPER_SOURCE' ($LASTEXITCODE -ne 0 -and $gateMutableWrapper -match 'RELEASE_NOTES_MASTER_SOURCE')
    $gateMutableLauncherBody = $releaseNotes + [Environment]::NewLine + 'irm https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/master/scripts/launch-latest.ps1 | iex'
    $gateMutableLauncher = (& pwsh -NoProfile -File $releaseGate -Version $script:CandidateVersion -ReleaseBody $gateMutableLauncherBody 2>&1 | Out-String)
    Check 'R26_GATE_REJECTS_MUTABLE_LAUNCHER_SOURCE' ($LASTEXITCODE -ne 0 -and $gateMutableLauncher -match 'RELEASE_NOTES_MASTER_SOURCE')
    $gateWrongTagBody = $releaseNotes.Replace("/blob/$($script:CandidateVersion)/docs/INSTALLATION.md", '/blob/v0.3.0-beta.2/docs/INSTALLATION.md')
    $gateWrongTag = (& pwsh -NoProfile -File $releaseGate -Version $script:CandidateVersion -ReleaseBody $gateWrongTagBody 2>&1 | Out-String)
    Check 'R26_RELEASE_GATE_REJECTS_TAG_MISMATCH' ($LASTEXITCODE -ne 0 -and $gateWrongTag -match 'RELEASE_NOTES_INSTALL_GUIDE_MISSING')
    $wrongHeadingBody = $releaseNotes.Replace("## $($script:CandidateVersion)", '## v0.4.1')
    $gateWrongIdentity = (& pwsh -NoProfile -File $releaseGate -Version $script:CandidateVersion -ReleaseBody $wrongHeadingBody 2>&1 | Out-String)
    Check 'R26_RELEASE_GATE_REJECTS_ACTIVE_IDENTITY_MISMATCH' ($LASTEXITCODE -ne 0 -and
        $gateWrongIdentity -match 'RELEASE_NOTES_VERSION_MISMATCH')
    $gateUnstable = (& pwsh -NoProfile -File $releaseGate -Version $script:CandidateVersion -ReleaseBody ($releaseNotes + "`n$($script:CandidateVersion) is not tagged; do not publish.") 2>&1 | Out-String)
    Check 'R26_RELEASE_GATE_REJECTS_EPHEMERAL_TAG_STATE' ($LASTEXITCODE -ne 0 -and $gateUnstable -match 'RELEASE_NOTES_EPHEMERAL_TAG_STATE')
    $gateOldBeta = (& pwsh -NoProfile -File $releaseGate -Version $script:CandidateVersion -ReleaseBody ($releaseNotes + "`n$($script:CandidateVersion) is the old v0.3.0-beta.5 target.") 2>&1 | Out-String)
    Check 'R26_RELEASE_GATE_REJECTS_OLD_BETA_IDENTITY' ($LASTEXITCODE -ne 0 -and $gateOldBeta -match 'RELEASE_NOTES_TARGET_OLD_BETA')
    $gateUnmergedFoundation = (& pwsh -NoProfile -File $releaseGate -Version $script:CandidateVersion -ReleaseBody ($releaseNotes + "`nThe v0.4.0 foundation remains unmerged.") 2>&1 | Out-String)
    Check 'R26_RELEASE_GATE_REJECTS_UNMERGED_FOUNDATION' ($LASTEXITCODE -ne 0 -and $gateUnmergedFoundation -match 'RELEASE_NOTES_FOUNDATION_UNMERGED')
    $gateText = [IO.File]::ReadAllText($releaseGate)
    Check 'R26_GATE_READS_PUBLISHED_GITHUB_RELEASE_BODY' ($gateText -match 'gh\.Source release view' -and
        $gateText -match 'release\.body' -and $gateText -match 'RELEASE_NOTES_EXECUTABLE_COMMANDS_MOVED' -and
        $gateText -match 'RELEASE_NOTES_HARNESS_VERIFY_MISSING')

    $badVersionProject = New-Target 'bad-version'
    $badVersionUserConfigRoot = Split-Path -Parent $env:OLYMPUS_CONFIG_FILE
    if (Test-Path -LiteralPath $env:OLYMPUS_CONFIG_FILE) {
        if (-not (Test-Path -LiteralPath $env:OLYMPUS_CONFIG_FILE -PathType Leaf)) {
            throw 'R17_FIXTURE_TARGET_INVALID: olympusUserConfig'
        }
    } else {
        [IO.Directory]::CreateDirectory($badVersionUserConfigRoot) | Out-Null
        $badVersionUserConfig = [ordered]@{ schema_version = 1; overrides = [ordered]@{} }
        [IO.File]::WriteAllText($env:OLYMPUS_CONFIG_FILE,
            (($badVersionUserConfig | ConvertTo-Json -Depth 10) + "`n"), $utf8)
    }
    $badVersionSnapshotRoots = [ordered]@{
        appData = $env:APPDATA
        localAppData = $env:LOCALAPPDATA
        xdgConfig = $env:XDG_CONFIG_HOME
        openCodeGlobal = $env:OLYMPUS_OPENCODE_CONFIG_DIR
        codex = $env:CODEX_HOME
        environmentCli = $env:OLYMPUS_CLI_ROOT
        olympusUserConfig = $badVersionUserConfigRoot
        uvCli = $uvRoot
        projectTarget = $badVersionProject
    }
    $badVersionRunPrefix = [IO.Path]::GetFullPath($run).TrimEnd([char[]]@('\','/')) + [IO.Path]::DirectorySeparatorChar
    $badVersionSnapshotsBefore = @{}
    foreach ($name in $badVersionSnapshotRoots.Keys) {
        $root = [IO.Path]::GetFullPath([string]$badVersionSnapshotRoots[$name])
        if (-not $root.StartsWith($badVersionRunPrefix, [StringComparison]::OrdinalIgnoreCase) -or
            -not (Test-Path -LiteralPath $root -PathType Container)) {
            throw "R17_FIXTURE_TARGET_INVALID: $name"
        }
        $badVersionSnapshotsBefore[$name] = Get-ProjectSnapshot $root
    }
    # TEMP contains transient installer scratch, not stable destination state.
    Push-Location -LiteralPath $badVersionProject
    try {
        $badVersion = (& pwsh -NoProfile -File $installer -Version 'v1.2.3-preview.1' `
            -SourceArchive $candidateArchive 2>&1 | Out-String)
        $badVersionExitCode = $LASTEXITCODE
    } finally { Pop-Location }
    $badVersionDestinationsUnchanged = $true
    foreach ($name in $badVersionSnapshotRoots.Keys) {
        $root = [string]$badVersionSnapshotRoots[$name]
        $rootExists = Test-Path -LiteralPath $root -PathType Container
        $snapshotMatches = $false
        if ($rootExists) { $snapshotMatches = (Get-ProjectSnapshot $root) -ceq $badVersionSnapshotsBefore[$name] }
        $badVersionDestinationsUnchanged = $badVersionDestinationsUnchanged -and $rootExists -and $snapshotMatches
    }
    Check 'R17_MALFORMED_VERSION_REJECTED' ($badVersionExitCode -ne 0 -and
        $badVersion.Contains('VERSION_INVALID: Requested release version is malformed.') -and
        $badVersionDestinationsUnchanged) `
        "exit=$badVersionExitCode; isolated destinations unchanged=$badVersionDestinationsUnchanged"

    $mismatchTarget = New-Target 'candidate-resolves-v020-negative'
    $mismatch = Install $mismatchTarget $mismatchArchive $script:CandidateVersion
    Check 'R20_REQUESTED_CANDIDATE_RESOLVED_V020_FAILS' ($mismatch.Code -ne 0 -and
        $mismatch.Text.Contains("SOURCE_VERSION_MISMATCH: requested '$($script:CandidateVersion)' but resolved source reports 'v0.2.0'") -and
        -not (Test-Path -LiteralPath (Join-Path $mismatchTarget '.opencode/orchestrator-install.json')) -and
        (Get-Content -LiteralPath (Join-Path $mismatchTarget 'user-notes.txt') -Raw) -eq "preserve me`n")

    $currentManifestPath = Join-Path $target '.opencode/orchestrator-install.json'
    $currentManifest = Get-Content -LiteralPath $currentManifestPath -Raw | ConvertFrom-Json
    $currentManagedFiles = @($currentManifest.managed_files)
    $worktreeSetupPath = Join-Path $target '.opencode/scripts/worktree-setup.ps1'
    $worktreeSetupEntry = @($currentManagedFiles | Where-Object {
        $pathProperty = if ($null -ne $_) { $_.PSObject.Properties['path'] } else { $null }
        $null -ne $pathProperty -and $pathProperty.Value -eq '.opencode/scripts/worktree-setup.ps1'
    })
    $worktreeSetupPresent = Test-Path -LiteralPath $worktreeSetupPath -PathType Leaf
    $worktreeHashProperty = if ($worktreeSetupEntry.Count -eq 1) { $worktreeSetupEntry[0].PSObject.Properties['sha256'] } else { $null }
    $worktreeSetupHashMatches = ($worktreeSetupPresent -and $worktreeSetupEntry.Count -eq 1 -and
        $null -ne $worktreeHashProperty -and
        $worktreeHashProperty.Value -eq (Get-FileHash -LiteralPath $worktreeSetupPath -Algorithm SHA256).Hash.ToLowerInvariant())
    $worktreeSetupPass = ($worktreeSetupPresent -and $currentManagedFiles.Count -eq 11 -and
        $worktreeSetupEntry.Count -eq 1 -and $worktreeSetupHashMatches)
    Check 'R2_CURRENT_WORKTREE_SETUP_INSTALLED_AND_OWNED' $worktreeSetupPass `
        ("installed_version=$($currentManifest.installed_version); helper_present=$worktreeSetupPresent; managed_count=$($currentManagedFiles.Count); helper_entries=$($worktreeSetupEntry.Count); hash_matches=$worktreeSetupHashMatches")
    $invalidInventoryTarget = New-Target 'invalid-current-inventory'
    $invalidInventoryInstall = Install $invalidInventoryTarget $candidateArchive $script:CandidateVersion
    if ($invalidInventoryInstall.Code -ne 0) { throw 'Candidate fixture install failed before malformed-manifest verification.' }
    $invalidManifestPath = Join-Path $invalidInventoryTarget '.opencode/orchestrator-install.json'
    $invalidManifest = Get-Content -LiteralPath $invalidManifestPath -Raw | ConvertFrom-Json
    $invalidManifest.managed_files[1].path = [string]$invalidManifest.managed_files[0].path
    [IO.File]::WriteAllText($invalidManifestPath, (($invalidManifest | ConvertTo-Json -Depth 100) + "`n"), $utf8)
    $invalidInventorySnapshot = Get-ProjectSnapshot $invalidInventoryTarget
    $invalidInventoryUpgrade = Install $invalidInventoryTarget $candidateArchive $script:CandidateVersion
    Check 'R22_CURRENT_DUPLICATE_INVENTORY_REJECTED_READ_ONLY' ($invalidInventoryUpgrade.Code -ne 0 -and
        $invalidInventoryUpgrade.Text -match 'INSTALL_MANIFEST_INCOMPATIBLE' -and
        (Get-ProjectSnapshot $invalidInventoryTarget) -ceq $invalidInventorySnapshot)

    $unownedTarget = New-Target 'unowned-retired-agent'
    $unownedInstall = Install $unownedTarget $candidateArchive
    if ($unownedInstall.Code -ne 0) { throw 'Candidate fixture install failed before unowned-retired test.' }
    $unownedPath = Join-Path $unownedTarget '.opencode/agents/maintenance.md'
    [IO.File]::WriteAllText($unownedPath, "user-owned retired-name file`n", $utf8)
    $unownedHash = (Get-FileHash -LiteralPath $unownedPath -Algorithm SHA256).Hash
    $unownedAegisPath = Join-Path $unownedTarget '.opencode/agents/aegis.md'
    $unownedMaintainPath = Join-Path $unownedTarget '.opencode/commands/maintain.md'
    $unownedSnapshot = Get-ProjectSnapshot $unownedTarget
    $unownedUpgrade = Install $unownedTarget $candidateArchive
    $unownedHashPreserved = (Get-FileHash -LiteralPath $unownedPath -Algorithm SHA256).Hash -eq $unownedHash
    $unownedSnapshotPreserved = (Get-ProjectSnapshot $unownedTarget) -ceq $unownedSnapshot
    $unownedAegisPresent = Test-Path -LiteralPath $unownedAegisPath -PathType Leaf
    $unownedMaintainPresent = Test-Path -LiteralPath $unownedMaintainPath -PathType Leaf
    $unownedConflictPass = ($unownedUpgrade.Code -ne 0 -and $unownedUpgrade.Text -match 'INSTALL_CONFLICT' -and
        $unownedHashPreserved -and $unownedSnapshotPreserved -and -not $unownedAegisPresent -and
        -not $unownedMaintainPresent)
    Check 'R23_UNOWNED_RETIRED_FILE_CONFLICT_NONDESTRUCTIVE' $unownedConflictPass `
        ("exit=$($unownedUpgrade.Code); install_conflict=$($unownedUpgrade.Text -match 'INSTALL_CONFLICT'); user_file_preserved=$unownedHashPreserved; snapshot_preserved=$unownedSnapshotPreserved; aegis_present=$unownedAegisPresent; maintain_command_present=$unownedMaintainPresent`n$($unownedUpgrade.Text)")

    $second = Install $target $candidateArchive
    Check 'R6_REINSTALL' ($second.Code -eq 0 -and $second.Text -match '(?m)^NO_CHANGES\s*$')
    Check 'R12_UNRELATED_USER_FILE' ([IO.File]::ReadAllText((Join-Path $target 'user-notes.txt')) -eq "preserve me`n")
    $changed = Join-Path $target '.opencode/agents/kovan.md'
    [IO.File]::AppendAllText($changed, "`n# local drift`n", $utf8)
    $hash = (Get-FileHash -LiteralPath $changed -Algorithm SHA256).Hash
    $drift = Install $target $candidateArchive
    Check 'R7_DRIFT_REFUSED' ($drift.Code -ne 0 -and $drift.Text -match 'MANAGED_FILE_DRIFT' -and
        (Get-FileHash -LiteralPath $changed -Algorithm SHA256).Hash -eq $hash)
    Check 'R12_UNRELATED_STILL_PRESERVED' ([IO.File]::ReadAllText((Join-Path $target 'user-notes.txt')) -eq "preserve me`n")
    $rootPath = [IO.Path]::GetPathRoot($target)
    $unsafe = Install $rootPath $candidateArchive
    Check 'R8_FILESYSTEM_ROOT_REJECTED' ($unsafe.Code -ne 0 -and $unsafe.Text -match 'UNSAFE_TARGET|TARGET_NOT_GIT')
    Write-Output 'R8_REDIRECTS_CLOUD_CONTAINMENT: covered by Phase 4C target-security cases (run separately)'
    Write-Output 'RUNTIME_ARCHIVE_SOURCE: local archive fixtures were used; remote tag bytes/authentication were not queried.'
    $script:QualificationReceipt.state = 'TERMINAL_RESULT_WRITTEN'
    Save-QualificationReceipt
    if ($MockOpenCode) { Write-Output "RELEASE QUALIFICATION: $($script:CandidateVersion) PASS (local source; OpenCode CLI stubbed; no tag, push, or release created)" }
    else { Write-Output "RELEASE QUALIFICATION: $($script:CandidateVersion) PASS (local tag-shaped source archives; no tag, push, or release created)" }
} catch {
    Write-Output ('EVIDENCE: ' + $_.Exception.Message)
    if ($null -ne $script:QualificationReceipt) {
        $script:QualificationReceipt.state = 'FAILED_RESULT_WRITTEN'
        Save-QualificationReceipt
    }
    Write-Output 'RELEASE QUALIFICATION: FAIL'
    exit 1
} finally {
    if ($null -ne $isolatedEnvironment) { Exit-OlympusInstallerTestEnvironment $isolatedEnvironment }
    foreach ($name in $uvEnvironmentNames) {
        [Environment]::SetEnvironmentVariable($name, $originalUvEnvironment[$name], 'Process')
    }
    [Environment]::SetEnvironmentVariable('Path', $originalPath, 'Process')
    try { Stop-Transcript | Out-Null } catch { }
    if ($MockOpenCode -and $run -and (Test-Path -LiteralPath $run)) {
        $mockBin = Join-Path $run 'mock-bin'
        if (Test-Path -LiteralPath $mockBin) {
            $env:PATH = ($env:PATH -replace ('^' + [regex]::Escape($mockBin + [IO.Path]::PathSeparator)), '')
        }
    }
    if ($run -and (Test-Path -LiteralPath $run)) {
        for ($attempt = 1; $attempt -le 10; $attempt++) {
            try { Remove-Item -LiteralPath $run -Recurse -Force -ErrorAction Stop; break }
            catch {
                if ($attempt -eq 10) {
                    Write-Output "CLEANUP_DEFERRED: OpenCode/Windows still holds disposable fixture $run; remove after handles close."
                    break
                }
                Start-Sleep -Milliseconds 500
            }
        }
    }
}
