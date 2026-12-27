[CmdletBinding()]
param(
    [ValidateSet('Full', 'Main', 'Preferences')]
    [string]$Mode = 'Full'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$source = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$installer = Join-Path $source 'install.ps1'
$globalInstaller = Join-Path $source 'scripts/global-install.ps1'
$projectInstaller = Join-Path $source 'scripts/bootstrap.ps1'
$projectUninstaller = Join-Path $source 'scripts/project-uninstall.ps1'
$identityTokens = $null
$identityParseErrors = $null
$identityAst = [Management.Automation.Language.Parser]::ParseFile(
    $installer, [ref]$identityTokens, [ref]$identityParseErrors
)
if ($identityParseErrors.Count) { throw 'CANONICAL_VERSION_SOURCE_PARSE_FAILED' }
foreach ($name in @('Get-InstallItemOrNull','Get-CanonicalProjectVersion','Get-DeclaredReleaseVersion')) {
    $definition = $identityAst.Find({ param($node)
        $node -is [Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -ceq $name
    }.GetNewClosure(), $true)
    if ($null -eq $definition) { throw "CANONICAL_VERSION_HELPER_MISSING: $name" }
    . ([scriptblock]::Create($definition.Extent.Text))
}
$candidateVersion = Get-DeclaredReleaseVersion $source
$V0165Commit = '82055072169175996ace5d45bfbe7bc03f7e6ad3'
$CurrentGlobalPaths = @(
    'agents/atlas.md', 'agents/kael.md', 'agents/kovan.md',
    'agents/talos.md', 'agents/vera.md', 'agents/veyra.md',
    'plugins/olympus-activity/activity.ts', 'plugins/olympus-activity/tui.tsx'
)
$RetiredGlobalRosterPaths = @(
    'agents/helios.md', 'agents/nox.md', 'agents/thales.md',
    'commands/olympus.ultra.md', 'commands/olympus.performance.md',
    'commands/olympus.performance-ultra.md'
)
$HistoricalGlobalPaths = @($CurrentGlobalPaths) + @('agents/helios.md', 'agents/nox.md', 'agents/thales.md') +
    @('commands/olympus.ultra.md', 'commands/olympus.performance.md', 'commands/olympus.performance-ultra.md')
$run = Join-Path ([IO.Path]::GetFullPath([IO.Path]::GetTempPath())) ('opencode\olympus-global-installer-' + [guid]::NewGuid().ToString('N'))
$originalPath = $env:PATH
$originalOpenCodeRoot = $env:OLYMPUS_OPENCODE_CONFIG_DIR
$originalFixtureOpenCodeRoot = $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT
$originalOlympusConfigFile = $env:OLYMPUS_CONFIG_FILE
$utf8 = [Text.UTF8Encoding]::new($false)
. (Join-Path $PSScriptRoot '../installer-test-environment.ps1')
$isolatedEnvironment = $null

function Check([string]$Id, [bool]$Condition, [string]$Evidence = '') {
    if (-not $Condition) {
        if ($Evidence) { throw "$Id FAIL`n$Evidence" }
        throw "$Id FAIL"
    }
    Write-Output "$Id PASS"
}

function New-Target([string]$Name) {
    $target = Join-Path $run $Name
    [IO.Directory]::CreateDirectory($target) | Out-Null
    & git -C $target init --quiet
    if ($LASTEXITCODE -ne 0) { throw "GIT_FIXTURE_INIT_FAIL: $Name" }
    return $target
}

function Run-Installer([string]$Target, [string[]]$Arguments) {
    $scope = 'project'
    $harness = 'opencode'
    $remaining = [System.Collections.Generic.List[string]]::new()
    for ($index = 0; $index -lt $Arguments.Count; $index++) {
        if ($Arguments[$index] -eq '-Scope' -and $index + 1 -lt $Arguments.Count) {
            $scope = $Arguments[++$index]
        } elseif ($Arguments[$index] -eq '-Harness' -and $index + 1 -lt $Arguments.Count) {
            $harness = $Arguments[++$index]
        } elseif ($Arguments[$index] -eq '-Target' -and $index + 1 -lt $Arguments.Count) {
            $index++
        } elseif ($Arguments[$index] -eq '-Uninstall' -and $scope -eq 'project') {
            continue
        } else { $remaining.Add($Arguments[$index]) }
    }
    $isUninstall = '-Uninstall' -in $Arguments
    if ($scope -eq 'project') {
        $engine = if ($isUninstall) { $projectUninstaller } else { $projectInstaller }
        $engineArgs = @('-NoProfile', '-File', $engine, '-Target', $Target, '-Harness', $harness)
        if (-not $isUninstall) { $engineArgs += @('-SourceVersion', $candidateVersion) }
        $engineArgs += $remaining
    } else {
        $engineArgs = @('-NoProfile', '-File', $globalInstaller, '-Harness', $harness,
            '-SourceVersion', $candidateVersion, '-ProjectTarget', $Target) + $remaining
    }
    $previousOpenCodeRoot = $env:OLYMPUS_OPENCODE_CONFIG_DIR
    if ($scope -eq 'global') {
        $env:OLYMPUS_OPENCODE_CONFIG_DIR = [string]$env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT
    }
    $previousErrorActionPreference = $ErrorActionPreference
    $locationPushed = $false
    try {
        Push-Location -LiteralPath $Target
        $locationPushed = $true
        # Windows PowerShell 5.1 turns native stderr into a terminating error
        # under Stop; preserve expected installer failures as captured evidence.
        $ErrorActionPreference = 'Continue'
        Push-Location -LiteralPath $Target
        try {
            $output = (& pwsh @engineArgs 2>&1 | Out-String)
            $code = $LASTEXITCODE
        } finally { Pop-Location }
    } finally {
        if ($locationPushed) { Pop-Location }
        $ErrorActionPreference = $previousErrorActionPreference
        if ($null -eq $previousOpenCodeRoot) { Remove-Item Env:OLYMPUS_OPENCODE_CONFIG_DIR -ErrorAction SilentlyContinue }
        else { $env:OLYMPUS_OPENCODE_CONFIG_DIR = $previousOpenCodeRoot }
    }
    return [pscustomobject]@{ Text=$output; Code=$code }
}

function Global-Install([string]$Target, [string]$Harness = 'opencode') {
    Run-Installer $Target @('-Scope','global','-Harness',$Harness)
}

function Global-Verify([string]$Target, [string]$Harness = 'opencode') {
    Run-Installer $Target @('-Scope','global','-Harness',$Harness,'-VerifyOnly')
}

function Snapshot([string]$Root) {
    if (-not (Test-Path -LiteralPath $Root -PathType Container)) { return '<MISSING_ROOT>' }
    $base = (Resolve-Path -LiteralPath $Root).Path.TrimEnd([char[]]@('\','/'))
    $prefix = $base + [IO.Path]::DirectorySeparatorChar
    @(
        Get-ChildItem -LiteralPath $base -Force -Recurse | Sort-Object FullName | ForEach-Object {
            $relative = $_.FullName.Substring($prefix.Length)
            if ($_.PSIsContainer) { $relative + ':DIRECTORY' }
            else { $relative + ':SHA256:' + (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash }
        }
    ) -join "`n"
}

function New-V0165GlobalFixture([string]$Root, [string]$OpenCodeConfigText) {
    [IO.Directory]::CreateDirectory($Root) | Out-Null
    foreach ($relative in $HistoricalGlobalPaths) {
        $path = Join-Path $Root ($relative -replace '/', [IO.Path]::DirectorySeparatorChar)
        [IO.Directory]::CreateDirectory((Split-Path -Parent $path)) | Out-Null
        [IO.File]::WriteAllText($path, "v0.16.5 fixture: $relative`n", $utf8)
    }
    foreach ($entry in @(
        @{ path='agents/evo-spec.md'; text="unrelated EvoSpec agent`n" },
        @{ path='commands/evo-spec.md'; text="unrelated EvoSpec command`n" },
        @{ path='settings.json'; text='{"user_setting":true}' + "`n" }
    )) {
        $path = Join-Path $Root $entry.path
        [IO.Directory]::CreateDirectory((Split-Path -Parent $path)) | Out-Null
        [IO.File]::WriteAllText($path, $entry.text, $utf8)
    }
    [IO.File]::WriteAllText((Join-Path $Root 'opencode.json'), $OpenCodeConfigText, $utf8)
    $managed = foreach ($relative in $HistoricalGlobalPaths) {
        $path = Join-Path $Root ($relative -replace '/', [IO.Path]::DirectorySeparatorChar)
        [pscustomobject]@{
            path = $relative
            sha256 = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
        }
    }
    $manifest = [ordered]@{
        schema_version = 1
        scope = 'global'
        installed_harnesses = @('opencode')
        installed_version = 'v0.16.5'
        installed_from_commit = $V0165Commit
        managed_files = @($managed)
        default_agent_receipt = [ordered]@{
            version = 1
            state = 'committed'
            config_path = 'opencode.json'
            installed_value = 'kael'
            previous_present = $false
            previous_value_json = $null
            restore_action = 'remove'
        }
    }
    [IO.Directory]::CreateDirectory((Join-Path $Root 'olympus')) | Out-Null
    [IO.File]::WriteAllText(
        (Join-Path $Root 'olympus/orchestrator-install.json'),
        (($manifest | ConvertTo-Json -Depth 30) + "`n"), $utf8
    )
}

function Test-CanonicalLfLineEndings([string]$TargetPath) {
    $targetText = [IO.File]::ReadAllText($TargetPath)
    return $targetText -notmatch '\r'
}

function Set-GlobalFixtureManifestState([string]$Root, [string]$InstalledVersion) {
    $manifestPath = Join-Path $Root 'olympus/orchestrator-install.json'
    $manifest = [IO.File]::ReadAllText($manifestPath) | ConvertFrom-Json
    $manifest.installed_version = $InstalledVersion
    foreach ($role in @('kael', 'atlas')) {
        $agentPath = Join-Path $Root "agents/$role.md"
        $entry = @($manifest.managed_files | Where-Object { $_.path -ceq "agents/$role.md" })
        if ($entry.Count -ne 1 -or -not (Test-Path -LiteralPath $agentPath -PathType Leaf)) {
            throw "GLOBAL_FIXTURE_INVALID: expected one receipt and installed prompt for $role"
        }
        $entry[0].sha256 = (Get-FileHash -LiteralPath $agentPath -Algorithm SHA256).Hash.ToLowerInvariant()
    }
    [IO.File]::WriteAllText($manifestPath, (($manifest | ConvertTo-Json -Depth 30) + "`n"), $utf8)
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

function Get-ExternalFallback([string]$ConfigPath) {
    # Model only the V2 last-matching wildcard fallback; runtime ASK and user
    # approval must still be observed separately in a native host smoke test.
    $jsonc = [IO.File]::ReadAllText($ConfigPath) -replace '(?m)^\s*//[^\r\n]*', ''
    $config = $jsonc | ConvertFrom-Json -Depth 30
    $effect = 'allow'
    foreach ($rule in @($config.permissions)) {
        if ('external_directory' -like $rule.action -and $rule.resource -ceq '*') {
            $effect = [string]$rule.effect
        }
    }
    return $effect
}

function Resolve-SyntheticExternalDecision([string]$ConfigPath, [string]$ExternalPath, [object[]]$ExtraRules = @()) {
    # This is an explicit ordered-rule model, not evidence of a native dialog.
    $jsonc = [IO.File]::ReadAllText($ConfigPath) -replace '(?m)^\s*//[^\r\n]*', ''
    $config = $jsonc | ConvertFrom-Json -Depth 30
    $decision = 'allow'
    foreach ($rule in (@($config.permissions) + @($ExtraRules))) {
        if ('external_directory' -like [string]$rule.action -and $ExternalPath -like [string]$rule.resource) {
            $decision = [string]$rule.effect
        }
    }
    return $decision
}

try {
    $isolatedEnvironment = Enter-OlympusInstallerTestEnvironment $run
    if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) { throw 'PLATFORM_UNQUALIFIED: global install qualification is Windows-only.' }
    [IO.Directory]::CreateDirectory($run) | Out-Null
    $openCodeRoot = Join-Path $run 'OpenCode Global Config'
    $env:OLYMPUS_CONFIG_FILE = Join-Path $run 'Olympus User Config/config.json'
    [IO.Directory]::CreateDirectory($openCodeRoot) | Out-Null
    $project = New-Target 'opencode-project'
    $mockBin = Join-Path $run 'mock-bin'
    [IO.Directory]::CreateDirectory($mockBin) | Out-Null
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot '../release/fixtures/opencode.ps1') -Destination (Join-Path $mockBin 'opencode.ps1')
    $mockCommand = "@echo off`r`npwsh -NoProfile -File `"%~dp0opencode.ps1`" %*`r`nexit /b %ERRORLEVEL%`r`n"
    [IO.File]::WriteAllText((Join-Path $mockBin 'opencode.cmd'), $mockCommand, [Text.Encoding]::ASCII)
    $env:PATH = $mockBin + [IO.Path]::PathSeparator + $env:PATH
    $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $openCodeRoot
    Remove-Item Env:OLYMPUS_OPENCODE_CONFIG_DIR -ErrorAction SilentlyContinue

    $openUserConfig = Join-Path $openCodeRoot 'opencode.json'
    # A user-owned V2 config with an ASK fallback and a later narrow DENY is
    # safe to preserve byte-for-byte; no manifest should claim ownership.
    $safeUserConfig = '{"user_owned":true,"permissions":[{"action":"external_directory","resource":"*","effect":"ask"},{"action":"external_directory","resource":"C:/fixture/prohibited/*","effect":"deny"}]}' + "`n"
    [IO.File]::WriteAllText($openUserConfig, $safeUserConfig, $utf8)
    $expectedOpenUserConfig = $safeUserConfig.Insert(1, '"default_agent":"kael",')

    # The existing project-local default stays project-scoped and records scope.
    $localInstall = Run-Installer $project @('-Harness','opencode')
    $localManifestPath = Join-Path $project '.opencode/orchestrator-install.json'
    $localManifest = Get-Content -LiteralPath $localManifestPath -Raw | ConvertFrom-Json
    # Every shard must validate the initial state it creates before testing its own scenarios.
    Check 'PROJECT_SCOPE_OPENCODE_INSTALL' ($localInstall.Code -eq 0 -and $localManifest.scope -eq 'project' -and
        $localManifest.installed_version -eq $candidateVersion -and $localManifest.installed_harnesses.Count -eq 1 -and
        $localManifest.installed_harnesses[0] -eq 'opencode') `
        ("exit=$($localInstall.Code)`n$($localInstall.Text)")
    $projectBeforeVerify = Snapshot $project
    $projectVerify = Run-Installer $project @('-Harness','opencode','-VerifyOnly')
    Check 'PROJECT_VERIFYONLY_UNAFFECTED' ($projectVerify.Code -eq 0 -and (Snapshot $project) -ceq $projectBeforeVerify)

    $projectBeforeGlobalInstall = Snapshot $project
    $globalInstall = Global-Install $project 'opencode'
    Check 'GLOBAL_OPENCODE_INSTALL' ($globalInstall.Code -eq 0 -and
        $globalInstall.Text -match 'OLYMPUS_GLOBAL_INSTALL: OPENCODE .* READY') ("exit=$($globalInstall.Code)`n$($globalInstall.Text)")
    if ($Mode -in @('Full', 'Preferences')) {
    $capRoot = Join-Path $run 'cap-global'
    [IO.Directory]::CreateDirectory($capRoot) | Out-Null
    $capConfig = Join-Path $run 'cap-config.json'
    $previousCapRoot = $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT
    $previousConfigFile = $env:OLYMPUS_CONFIG_FILE
    try {
        # A fresh preview checks repeated unknown IDs without modifying the target.
        $warningRoot = Join-Path $run 'catalog-warning-global'
        [IO.Directory]::CreateDirectory($warningRoot) | Out-Null
        $warningConfig = Join-Path $run 'catalog-warning-global.json'
        $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $warningRoot
        $env:OLYMPUS_CONFIG_FILE = $warningConfig
        $warningPreferences = '{"schema_version":1,"overrides":{"kael":{"model":"fixture/warning-shared","effort":"high"},"atlas":{"model":"fixture/warning-shared","effort":"max"},"vera":{"model":"fixture/warning-distinct","effort":"high"}}}'
        [IO.File]::WriteAllText($warningConfig, $warningPreferences, $utf8)
        $warningBefore = Snapshot $warningRoot
        for ($invocation = 1; $invocation -le 2; $invocation++) {
            $preview = Run-Installer $project @('-Scope','global','-Harness','opencode','-DryRun')
            Check "GLOBAL_CATALOG_WARNINGS_ONCE_$invocation" (
                $preview.Code -eq 0 -and $preview.Text -match 'GLOBAL_INSTALL_DRY_RUN: opencode' -and
                [regex]::Matches($preview.Text, 'The local Models\.dev catalog does not list fixture/warning-shared;').Count -eq 1 -and
                [regex]::Matches($preview.Text, 'The local Models\.dev catalog does not list fixture/warning-distinct;').Count -eq 1 -and
                (Snapshot $warningRoot) -ceq $warningBefore -and
                [IO.File]::ReadAllText($warningConfig) -ceq $warningPreferences
            ) $preview.Text
        }
        $capRegressionFailures = [System.Collections.Generic.List[string]]::new()
        foreach ($value in @(1, 6, 8, 10, 20)) {
            $existingCapRoot = Join-Path $run "existing-cap-$value"
            $existingCapConfig = Join-Path $run "existing-cap-config-$value.json"
            [IO.Directory]::CreateDirectory($existingCapRoot) | Out-Null
            $settings = [ordered]@{
                schema_version = 1
                overrides = [ordered]@{}
                orchestration = [ordered]@{ max_children = $value }
            }
            $settingsText = ($settings | ConvertTo-Json -Depth 10) + "`n"
            [IO.File]::WriteAllText($existingCapConfig, $settingsText, $utf8)
            $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $existingCapRoot
            $env:OLYMPUS_CONFIG_FILE = $existingCapConfig
            $existingCapInstall = Global-Install $project 'opencode'
            $existingCapManifest = [IO.File]::ReadAllText(
                (Join-Path $existingCapRoot 'olympus/orchestrator-install.json')
            ) | ConvertFrom-Json
            $existingCapEntries = @{}
            foreach ($entry in $existingCapManifest.managed_files) {
                $existingCapEntries[[string]$entry.path] = [string]$entry.sha256
            }
            $existingCapConsistent = $true
            $existingCapEvidence = @()
            foreach ($role in @('kael')) {
                $agentPath = Join-Path $existingCapRoot "agents/$role.md"
                $agentText = [IO.File]::ReadAllText($agentPath)
                $observedCap = [regex]::Match($agentText, 'MAX_ACTIVE_CHILDREN = (?<cap>\d+)').Groups['cap'].Value
                $actualHash = (Get-FileHash -LiteralPath $agentPath -Algorithm SHA256).Hash.ToLowerInvariant()
                $manifestHash = [string]$existingCapEntries["agents/$role.md"]
                $lineEndingsMatch = Test-CanonicalLfLineEndings $agentPath
                $existingCapEvidence += "$role expected_cap=$value observed_cap=$observedCap manifest_sha256=$manifestHash actual_sha256=$actualHash canonical_lf=$lineEndingsMatch"
                if (-not $agentText.Contains("MAX_ACTIVE_CHILDREN = $value") -or
                    -not $existingCapEntries.ContainsKey("agents/$role.md") -or
                    $manifestHash -cne $actualHash -or -not $lineEndingsMatch) {
                    $existingCapConsistent = $false
                }
            }
            $existingAtlasText = [IO.File]::ReadAllText((Join-Path $existingCapRoot 'agents/atlas.md'))
            $existingCapConsistent = $existingCapConsistent -and
                $existingAtlasText -notmatch 'MAX_ACTIVE_CHILDREN = \d+'
            $existingCapPreferencesUnchanged = [IO.File]::ReadAllText($existingCapConfig) -ceq $settingsText
            try {
                Check "GLOBAL_EXISTING_MAX_PARALLEL_INITIAL_$value" (
                    $existingCapInstall.Code -eq 0 -and $existingCapConsistent -and
                    $existingCapPreferencesUnchanged
                ) ("exit=$($existingCapInstall.Code) preferences_unchanged=$existingCapPreferencesUnchanged`n" +
                    ($existingCapEvidence -join "`n") +
                    "`n$($existingCapInstall.Text)")
            } catch { $capRegressionFailures.Add($_.Exception.Message) }

            if ($value -eq 6) {
                $settings.overrides = [ordered]@{
                    vera = [ordered]@{ model = 'openai/gpt-6.1-sol'; effort = 'high' }
                }
                $updateSettingsText = ($settings | ConvertTo-Json -Depth 10) + "`n"
                [IO.File]::WriteAllText($existingCapConfig, $updateSettingsText, $utf8)
                $existingCapUpdate = Run-Installer $project @(
                    '-Scope', 'global', '-Harness', 'opencode', '-Update'
                )
                $updatedCapManifest = [IO.File]::ReadAllText(
                    (Join-Path $existingCapRoot 'olympus/orchestrator-install.json')
                ) | ConvertFrom-Json
                $updatedCapEntries = @{}
                foreach ($entry in $updatedCapManifest.managed_files) {
                    $updatedCapEntries[[string]$entry.path] = [string]$entry.sha256
                }
                $updatedCapConsistent = $true
                $updatedCapEvidence = @()
                foreach ($role in @('kael')) {
                    $agentPath = Join-Path $existingCapRoot "agents/$role.md"
                    $agentText = [IO.File]::ReadAllText($agentPath)
                    $observedCap = [regex]::Match($agentText, 'MAX_ACTIVE_CHILDREN = (?<cap>\d+)').Groups['cap'].Value
                    $actualHash = (Get-FileHash -LiteralPath $agentPath -Algorithm SHA256).Hash.ToLowerInvariant()
                    $manifestHash = [string]$updatedCapEntries["agents/$role.md"]
                    $lineEndingsMatch = Test-CanonicalLfLineEndings $agentPath
                    $updatedCapEvidence += "$role expected_cap=6 observed_cap=$observedCap manifest_sha256=$manifestHash actual_sha256=$actualHash canonical_lf=$lineEndingsMatch"
                    if (-not $agentText.Contains('MAX_ACTIVE_CHILDREN = 6') -or
                        -not $updatedCapEntries.ContainsKey("agents/$role.md") -or
                        $manifestHash -cne $actualHash -or -not $lineEndingsMatch) {
                        $updatedCapConsistent = $false
                    }
                }
                $veraPath = Join-Path $existingCapRoot 'agents/vera.md'
                $veraHash = (Get-FileHash -LiteralPath $veraPath -Algorithm SHA256).Hash.ToLowerInvariant()
                $updatedCapConsistent = $updatedCapConsistent -and
                    [IO.File]::ReadAllText($veraPath).Contains('model: "openai/gpt-6.1-sol#high"') -and
                    $updatedCapEntries['agents/vera.md'] -ceq $veraHash
                $updatedAtlasText = [IO.File]::ReadAllText((Join-Path $existingCapRoot 'agents/atlas.md'))
                $updatedCapConsistent = $updatedCapConsistent -and
                    $updatedAtlasText -notmatch 'MAX_ACTIVE_CHILDREN = \d+'
                $updatePreferencesUnchanged = [IO.File]::ReadAllText($existingCapConfig) -ceq $updateSettingsText
                try {
                    Check 'GLOBAL_EXISTING_MAX_PARALLEL_UPDATE_WITH_MODEL_OVERRIDE' (
                        $existingCapUpdate.Code -eq 0 -and $updatedCapConsistent -and
                        $updatePreferencesUnchanged
                    ) ("exit=$($existingCapUpdate.Code) preferences_unchanged=$updatePreferencesUnchanged`n" +
                        ($updatedCapEvidence -join "`n") +
                        "`nvera model expected=openai/gpt-6.1-sol#high actual=" +
                        [regex]::Match([IO.File]::ReadAllText($veraPath),
                            '(?m)^model:\s*"(?<model>[^"]+)"').Groups['model'].Value +
                        " manifest_sha256=$($updatedCapEntries['agents/vera.md']) actual_sha256=$veraHash" +
                        "`n$($existingCapUpdate.Text)")
                } catch { $capRegressionFailures.Add($_.Exception.Message) }
            }
        }
        if ($capRegressionFailures.Count -gt 0) {
            throw ("GLOBAL_EXISTING_MAX_PARALLEL_REGRESSIONS FAIL`n" + ($capRegressionFailures -join "`n"))
        }

        foreach ($mismatchMode in @('install', 'update')) {
            $mismatchRoot = Join-Path $run "mismatched-primary-caps-$mismatchMode"
            $mismatchConfig = Join-Path $run "mismatched-primary-config-$mismatchMode.json"
            [IO.Directory]::CreateDirectory($mismatchRoot) | Out-Null
            $mismatchPreferences = '{"schema_version":1,"overrides":{},"orchestration":{"max_children":6}}' + "`n"
            [IO.File]::WriteAllText($mismatchConfig, $mismatchPreferences, $utf8)
            $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $mismatchRoot
            $env:OLYMPUS_CONFIG_FILE = $mismatchConfig
            $mismatchSeed = Global-Install $project 'opencode'
            $mismatchAtlasPath = Join-Path $mismatchRoot 'agents/atlas.md'
            $mismatchAtlasText = [IO.File]::ReadAllText($mismatchAtlasPath)
            if ($mismatchAtlasText -match 'MAX_ACTIVE_CHILDREN = \d+') {
                throw 'GLOBAL_FIXTURE_INVALID: current Atlas output unexpectedly contains a primary cap'
            }
            $mismatchAtlasText += "`nHistorical fixture cap: ``MAX_ACTIVE_CHILDREN = 6```n"
            $mismatchAtlasText = $mismatchAtlasText.Replace('MAX_ACTIVE_CHILDREN = 6', 'MAX_ACTIVE_CHILDREN = 4')
            [IO.File]::WriteAllText($mismatchAtlasPath, $mismatchAtlasText, $utf8)
            Set-GlobalFixtureManifestState $mismatchRoot 'v0.12.9'
            $mismatchBefore = Snapshot $mismatchRoot
            $mismatchPreferencesBefore = [IO.File]::ReadAllBytes($mismatchConfig)
            $mismatchKaelTextBefore = [IO.File]::ReadAllText((Join-Path $mismatchRoot 'agents/kael.md'))
            $mismatchKaelCapBefore = [regex]::Match($mismatchKaelTextBefore, 'MAX_ACTIVE_CHILDREN = (?<cap>\d+)').Groups['cap'].Value
            $mismatchAtlasCapBefore = [regex]::Match($mismatchAtlasText, 'MAX_ACTIVE_CHILDREN = (?<cap>\d+)').Groups['cap'].Value
            $mismatchArguments = @('-Scope', 'global', '-Harness', 'opencode')
            if ($mismatchMode -eq 'update') { $mismatchArguments += '-Update' }
            $mismatchRun = Run-Installer $project $mismatchArguments
            $mismatchAfter = Snapshot $mismatchRoot
            $mismatchPreferencesUnchanged = [Convert]::ToBase64String($mismatchPreferencesBefore) -ceq
                [Convert]::ToBase64String([IO.File]::ReadAllBytes($mismatchConfig))
            $mismatchNoJournal = -not (Test-Path -LiteralPath (Join-Path $mismatchRoot '.olympus-cli-config-apply')) -and
                -not (Test-Path -LiteralPath (Join-Path $mismatchRoot '.olympus-cli-edit')) -and
                -not (Test-Path -LiteralPath (Join-Path $mismatchRoot 'olympus/opencode-guard-pending.json'))
            $mismatchEvidence = "mode=$mismatchMode seed_exit=$($mismatchSeed.Code) run_exit=$($mismatchRun.Code) " +
                "installed_version_before=v0.12.9 candidate_version=$candidateVersion " +
                "caps_before=kael:$mismatchKaelCapBefore,atlas:$mismatchAtlasCapBefore " +
                "root_unchanged=$($mismatchBefore -ceq $mismatchAfter) " +
                "preferences_unchanged=$mismatchPreferencesUnchanged no_new_journal=$mismatchNoJournal`n" +
                "$($mismatchRun.Text)"
            $mismatchCheckId = if ($mismatchMode -eq 'update') {
                'GLOBAL_UPDATE_REJECTS_INCONSISTENT_SHARED_PRIMARY_CAPS_WITHOUT_WRITES'
            } else {
                'GLOBAL_INSTALL_REJECTS_INCONSISTENT_SHARED_PRIMARY_CAPS_WITHOUT_WRITES'
            }
            try {
                Check $mismatchCheckId (
                    $mismatchSeed.Code -eq 0 -and $candidateVersion -ne 'v0.12.9' -and
                    $mismatchKaelCapBefore -ceq '6' -and $mismatchAtlasCapBefore -ceq '4' -and
                    $mismatchRun.Code -ne 0 -and
                    $mismatchRun.Text -match 'GLOBAL_PRIMARY_CAP_INCONSISTENT' -and
                    $mismatchBefore -ceq $mismatchAfter -and $mismatchPreferencesUnchanged -and $mismatchNoJournal
                ) $mismatchEvidence
            } catch { $capRegressionFailures.Add($_.Exception.Message) }
        }

        $coherentUpdateRoot = Join-Path $run 'update-coherent-primary-caps'
        $coherentUpdateConfig = Join-Path $run 'update-coherent-primary-config.json'
        [IO.Directory]::CreateDirectory($coherentUpdateRoot) | Out-Null
        $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $coherentUpdateRoot
        $env:OLYMPUS_CONFIG_FILE = $coherentUpdateConfig
        $coherentSeed = Global-Install $project 'opencode'
        if ($coherentSeed.Code -ne 0) {
            throw "GLOBAL_FIXTURE_INVALID: coherent update seed failed`n$($coherentSeed.Text)"
        }
        foreach ($role in @('kael', 'atlas')) {
            $agentPath = Join-Path $coherentUpdateRoot "agents/$role.md"
            $oldText = [IO.File]::ReadAllText($agentPath)
            $newline = if ($oldText.Contains("`r`n")) { "`r`n" } else { "`n" }
            [IO.File]::WriteAllText($agentPath, $oldText + $newline + 'Fixture previous-release prompt text.' + $newline, $utf8)
        }
        $coherentPreferences = '{"schema_version":1,"overrides":{"vera":{"model":"openai/gpt-6.1-sol","effort":"high"}},"orchestration":{"max_children":6}}' + "`n"
        [IO.File]::WriteAllText($coherentUpdateConfig, $coherentPreferences, $utf8)
        Set-GlobalFixtureManifestState $coherentUpdateRoot 'v0.12.9'
        $coherentBefore = Snapshot $coherentUpdateRoot
        $coherentUpdate = Run-Installer $project @(
            '-Scope', 'global', '-Harness', 'opencode', '-Update'
        )
        $coherentManifestPath = Join-Path $coherentUpdateRoot 'olympus/orchestrator-install.json'
        $coherentManifest = [IO.File]::ReadAllText($coherentManifestPath) | ConvertFrom-Json
        $coherentEntries = @{}
        foreach ($entry in $coherentManifest.managed_files) {
            $coherentEntries[[string]$entry.path] = [string]$entry.sha256
        }
        $coherentPromptsValid = $true
        foreach ($role in @('kael', 'atlas')) {
            $agentPath = Join-Path $coherentUpdateRoot "agents/$role.md"
            $agentText = [IO.File]::ReadAllText($agentPath)
            $agentHash = (Get-FileHash -LiteralPath $agentPath -Algorithm SHA256).Hash.ToLowerInvariant()
            if (($role -ceq 'kael' -and -not $agentText.Contains('MAX_ACTIVE_CHILDREN = 6')) -or
                ($role -ceq 'atlas' -and $agentText -match 'MAX_ACTIVE_CHILDREN = \d+') -or
                $agentText.Contains('Fixture previous-release prompt text.') -or
                $coherentEntries["agents/$role.md"] -cne $agentHash) {
                $coherentPromptsValid = $false
            }
        }
        $coherentVeraPath = Join-Path $coherentUpdateRoot 'agents/vera.md'
        $coherentVeraHash = (Get-FileHash -LiteralPath $coherentVeraPath -Algorithm SHA256).Hash.ToLowerInvariant()
        $coherentOverrideValid = [IO.File]::ReadAllText($coherentVeraPath).Contains('model: "openai/gpt-6.1-sol#high"') -and
            $coherentEntries['agents/vera.md'] -ceq $coherentVeraHash
        $coherentPreferencesUnchanged = [IO.File]::ReadAllText($coherentUpdateConfig) -ceq $coherentPreferences
        $coherentAfter = Snapshot $coherentUpdateRoot
        $coherentUpdateEvidence = "seed_exit=$($coherentSeed.Code) update_exit=$($coherentUpdate.Code) " +
            "installed_version_before=v0.12.9 candidate_version=$candidateVersion root_changed=$($coherentBefore -cne $coherentAfter) " +
            "primary_prompts_valid=$coherentPromptsValid override_valid=$coherentOverrideValid " +
            "preferences_unchanged=$coherentPreferencesUnchanged`n$($coherentUpdate.Text)"
        try {
        Check 'GLOBAL_UPDATE_ACCEPTS_COHERENT_OLD_KAEL_CAP_AFTER_PREFERENCE_OVERRIDE_CHANGE' (
                $candidateVersion -ne 'v0.12.9' -and
                $coherentUpdate.Code -eq 0 -and
                [string]$coherentManifest.installed_version -ceq $candidateVersion -and
                $coherentBefore -cne $coherentAfter -and $coherentPromptsValid -and
                $coherentOverrideValid -and $coherentPreferencesUnchanged
            ) $coherentUpdateEvidence
        } catch { $capRegressionFailures.Add($_.Exception.Message) }

        if ($capRegressionFailures.Count -gt 0) {
            throw ("GLOBAL_UPDATE_CAP_REGRESSIONS FAIL`n" + ($capRegressionFailures -join "`n"))
        }

        $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $capRoot
        $env:OLYMPUS_CONFIG_FILE = $capConfig
        [IO.File]::WriteAllText($capConfig,
            '{"schema_version":1,"overrides":{},"orchestration":{"max_children":2}}' + "`n", $utf8)
        $capInstall = Global-Install $project 'opencode'
        $capAgent = Join-Path $capRoot 'agents/kael.md'
        $capManifest = Join-Path $capRoot 'olympus/orchestrator-install.json'
        $manifest = [IO.File]::ReadAllText($capManifest) | ConvertFrom-Json
        $kaelEntry = $manifest.managed_files | Where-Object { $_.path -ceq 'agents/kael.md' }
        Check 'GLOBAL_MAX_PARALLEL_INITIAL_INSTALL' (
            $capInstall.Code -eq 0 -and
            [IO.File]::ReadAllText($capAgent).Contains('MAX_ACTIVE_CHILDREN = 2') -and
            $kaelEntry.sha256 -ceq (Get-FileHash -LiteralPath $capAgent -Algorithm SHA256).Hash.ToLowerInvariant()
        ) ("exit=$($capInstall.Code)`n$($capInstall.Text)")

        [IO.File]::WriteAllText($capConfig,
            '{"schema_version":1,"overrides":{},"orchestration":{"max_children":1}}' + "`n", $utf8)
        $capUpdate = Run-Installer $project @('-Scope','global','-Harness','opencode','-Update')
        $beforeCapVerify = Snapshot $capRoot
        $capVerify = Global-Verify $project 'opencode'
        Check 'GLOBAL_MAX_PARALLEL_UPDATE_VERIFYONLY' (
            $capUpdate.Code -eq 0 -and
            [IO.File]::ReadAllText($capAgent).Contains('MAX_ACTIVE_CHILDREN = 1') -and
            $capVerify.Code -eq 0 -and $capVerify.Text -match 'OLYMPUS_GLOBAL_VERIFY: opencode' -and
            (Snapshot $capRoot) -ceq $beforeCapVerify
        ) ("update=$($capUpdate.Code)`n$($capUpdate.Text)`nverify=$($capVerify.Code)`n$($capVerify.Text)")

        [IO.File]::WriteAllText($capConfig,
            '{"schema_version":1,"overrides":{},"orchestration":{"max_children":true}}' + "`n", $utf8)
        $beforeInvalidCap = Snapshot $capRoot
        $invalidCap = Global-Install $project 'opencode'
        Check 'GLOBAL_MAX_PARALLEL_REJECTS_BOOLEAN_WITHOUT_WRITES' (
            $invalidCap.Code -ne 0 -and $invalidCap.Text -match 'USER_CONFIG_INVALID' -and
            (Snapshot $capRoot) -ceq $beforeInvalidCap
        ) ("exit=$($invalidCap.Code)`n$($invalidCap.Text)")

        $caseVariantConfig = '{"schema_version":1,"overrides":{},"Orchestration":{"max_children":2}}' + "`n"
        [IO.File]::WriteAllText($capConfig, $caseVariantConfig, $utf8)
        $beforeCaseVariant = Snapshot $capRoot
        $caseVariantInstall = Global-Install $project 'opencode'
        Check 'GLOBAL_USER_CONFIG_REJECTS_CASE_VARIANT_KEY_WITHOUT_WRITES' (
            $caseVariantInstall.Code -ne 0 -and
            $caseVariantInstall.Text -match 'USER_CONFIG_INVALID' -and
            (Snapshot $capRoot) -ceq $beforeCaseVariant -and
            [IO.File]::ReadAllText($capConfig) -ceq $caseVariantConfig
        ) ("exit=$($caseVariantInstall.Code)`n$($caseVariantInstall.Text)")
    } finally {
        $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $previousCapRoot
        $env:OLYMPUS_CONFIG_FILE = $previousConfigFile
    }
        if ($Mode -eq 'Preferences') {
            Write-Output 'GLOBAL INSTALLER PREFERENCE QUALIFICATION: PASS (isolated fixture roots; no real HOME writes or interactive harness session)'
            return
        }
    }
    Check 'GLOBAL_PROJECT_OVERRIDE_RETAINED' ($globalInstall.Text -match 'GLOBAL_INSTALLED PROJECT_LOCAL_REMAINS_AS_OVERRIDE' -and
        $globalInstall.Text -match 'PROJECT_LOCAL_OVERRIDE: opencode' -and
        (Snapshot $project) -ceq $projectBeforeGlobalInstall) ("exit=$($globalInstall.Code)`n$($globalInstall.Text)`nPROJECT_SNAPSHOT_UNCHANGED=$((Snapshot $project) -ceq $projectBeforeGlobalInstall)")
    Check 'GLOBAL_OPENCODE_CONTEXTUAL_KAEL_ROSTER' ((Test-Path (Join-Path $openCodeRoot 'agents/kael.md')) -and
        (Test-Path (Join-Path $openCodeRoot 'plugins/olympus-activity/activity.ts')) -and
        -not (Test-Path (Join-Path $openCodeRoot 'agents/aegis.md')) -and
        -not (Test-Path (Join-Path $openCodeRoot 'commands/maintain.md')))
    Check 'GLOBAL_USER_CONFIG_PROTECTED' ([IO.File]::ReadAllText($openUserConfig) -ceq $expectedOpenUserConfig -and
        -not (Test-Path (Join-Path $openCodeRoot 'opencode.jsonc')))
    Check 'GLOBAL_USER_SPECIFIC_DENY_REMAINS_LAST' ((Get-ExternalFallback $openUserConfig) -eq 'ask' -and
        (Resolve-SyntheticExternalDecision $openUserConfig 'C:/fixture/prohibited/sentinel.txt') -eq 'deny' -and
        (Resolve-SyntheticExternalDecision $openUserConfig 'C:/fixture/authorized/sentinel.txt') -eq 'ask')

    # Unsafe user-owned configs must fail before creating an agent, manifest,
    # or alternative config file; the user must correct their own settings.
    foreach ($unsafeCase in @(
        @{ Name='missing-permissions'; Text='{"user_owned":true}' },
        @{ Name='default-allow'; Text='{"permissions":[{"action":"external_directory","resource":"*","effect":"allow"}]}' },
        @{ Name='last-rule-allow'; Text='{"permissions":[{"action":"external_directory","resource":"*","effect":"ask"},{"action":"*","resource":"*","effect":"allow"}]}' },
        @{ Name='double-wildcard-allow'; Text='{"permissions":[{"action":"external_directory","resource":"*","effect":"ask"},{"action":"external_directory","resource":"**","effect":"allow"}]}' },
        @{ Name='wildcard-question-allow'; Text='{"permissions":[{"action":"external_directory","resource":"*","effect":"deny"},{"action":"*","resource":"?*","effect":"allow"}]}' },
        @{ Name='wildcard-path-allow'; Text='{"permissions":[{"action":"external_directory","resource":"*","effect":"ask"},{"action":"external_directory","resource":"*/**","effect":"allow"}]}' },
        @{ Name='drive-wildcard-allow'; Text='{"permissions":[{"action":"external_directory","resource":"*","effect":"ask"},{"action":"external_directory","resource":"?:/**","effect":"allow"}]}' },
        @{ Name='colon-wildcard-allow'; Text='{"permissions":[{"action":"external_directory","resource":"*","effect":"ask"},{"action":"external_directory","resource":"*:*","effect":"allow"}]}' },
        @{ Name='question-deny-false-fallback'; Text='{"permissions":[{"action":"external_directory","resource":"*","effect":"allow"},{"action":"external_directory","resource":"?","effect":"deny"}]}' },
        @{ Name='questions-ask-false-fallback'; Text='{"permissions":[{"action":"external_directory","resource":"*","effect":"allow"},{"action":"external_directory","resource":"??","effect":"ask"}]}' },
        @{ Name='malformed'; Text='{"permissions":[' }
    )) {
        $unsafeRoot = Join-Path $run ('OpenCode Unsafe ' + $unsafeCase.Name)
        [IO.Directory]::CreateDirectory($unsafeRoot) | Out-Null
        # Keep stable-lock initialization out of the rejection-side snapshot.
        [IO.File]::WriteAllBytes((Join-Path $unsafeRoot '.olympus-cli-edit.lock'), [byte[]]::new(0))
        $unsafeFile = Join-Path $unsafeRoot 'opencode.jsonc'
        [IO.File]::WriteAllText($unsafeFile, $unsafeCase.Text, $utf8)
        $unsafeBefore = Snapshot $unsafeRoot
        $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $unsafeRoot
        $unsafeInstall = Run-Installer $project @('-Scope','global','-Harness','opencode')
        Check ('GLOBAL_UNSAFE_USER_CONFIG_' + $unsafeCase.Name.ToUpperInvariant().Replace('-','_')) (
            $unsafeInstall.Code -ne 0 -and
            $unsafeInstall.Text -match 'GLOBAL_EXTERNAL_GUARD_UNSAFE' -and
            (Snapshot $unsafeRoot) -ceq $unsafeBefore
        ) ("exit=$($unsafeInstall.Code)`n$($unsafeInstall.Text)")
    }

    # A later universal ASK restores the safe fallback. Narrow user DENYs
    # remain intact; the validator must follow ordered rules, not first-match.
    $safeBroadRoot = Join-Path $run 'OpenCode Safe Broad Restoration'
    [IO.Directory]::CreateDirectory($safeBroadRoot) | Out-Null
    $safeBroadFile = Join-Path $safeBroadRoot 'opencode.jsonc'
    $safeBroadText = '{"permissions":[{"action":"external_directory","resource":"**","effect":"allow"},{"action":"external_directory","resource":"*","effect":"ask"},{"action":"external_directory","resource":"C:/fixture/authorized/*","effect":"allow"},{"action":"external_directory","resource":"C:\\fixture\\authorized-extra\\*","effect":"allow"},{"action":"external_directory","resource":"C:/fixture/prohibited/*","effect":"deny"}]}'
    [IO.File]::WriteAllText($safeBroadFile, $safeBroadText, $utf8)
    $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $safeBroadRoot
    $safeBroadInstall = Global-Install $project 'opencode'
    Check 'GLOBAL_LATER_ASK_AND_NARROW_DENY_PRESERVED' (
        $safeBroadInstall.Code -eq 0 -and
        [IO.File]::ReadAllText($safeBroadFile) -ceq $safeBroadText.Insert(1, '"default_agent":"kael",') -and
        (Resolve-SyntheticExternalDecision $safeBroadFile 'C:/fixture/prohibited/sentinel.txt') -eq 'deny'
    ) ("exit=$($safeBroadInstall.Code)`n$($safeBroadInstall.Text)")

    # A JSONC user config with trailing commas and an explicit DENY fallback
    # is a supported safe case; never rewrite it or adopt it into the manifest.
    $userDenyRoot = Join-Path $run 'OpenCode User Global DENY'
    [IO.Directory]::CreateDirectory($userDenyRoot) | Out-Null
    $userDenyPath = Join-Path $userDenyRoot 'opencode.jsonc'
    $userDenyText = "{`n // user-owned`n `"permissions`": [{`"action`":`"external_directory`",`"resource`":`"*`",`"effect`":`"deny`"},],`n}`n"
    [IO.File]::WriteAllText($userDenyPath, $userDenyText, $utf8)
    $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $userDenyRoot
    $denyInstall = Run-Installer $project @('-Scope','global','-Harness','opencode')
    $denyManifest = if ($denyInstall.Code -eq 0) { Get-Content (Join-Path $userDenyRoot 'olympus/orchestrator-install.json') -Raw | ConvertFrom-Json } else { $null }
    Check 'GLOBAL_USER_JSONC_DENY_PRESERVED' (
        $denyInstall.Code -eq 0 -and
        $null -ne $denyManifest -and $denyManifest.schema_version -eq 1 -and $denyManifest.scope -ceq 'global' -and
        @($denyManifest.installed_harnesses).Count -eq 1 -and $denyManifest.installed_harnesses[0] -ceq 'opencode' -and
        -not [string]::IsNullOrWhiteSpace([string]$denyManifest.installed_version) -and
        -not [string]::IsNullOrWhiteSpace([string]$denyManifest.installed_from_commit) -and
        $denyManifest.managed_files.Count -eq 8 -and
        @($denyManifest.managed_files | Where-Object { [string]$_.sha256 -notmatch '^(?i:[0-9a-f]{64})$' }).Count -eq 0 -and
        $denyManifest.default_agent_receipt.state -ceq 'committed' -and
        @($denyManifest.managed_files | Where-Object { $_.path -eq 'opencode.jsonc' }).Count -eq 0 -and
        [IO.File]::ReadAllText($userDenyPath) -ceq $userDenyText.Insert($userDenyText.IndexOf('"permissions"'), '"default_agent":"kael",')
    ) ("exit=$($denyInstall.Code)`n$($denyInstall.Text)")
    # An eight-resource current install is valid only with its user-config receipt.
    $userDenyManifestPath = Join-Path $userDenyRoot 'olympus/orchestrator-install.json'
    $userDenyManifestBytes = [IO.File]::ReadAllBytes($userDenyManifestPath)
    [void]$denyManifest.PSObject.Properties.Remove('default_agent_receipt')
    [IO.File]::WriteAllText($userDenyManifestPath, ($denyManifest | ConvertTo-Json -Depth 20), $utf8)
    $missingReceiptBefore = Snapshot $userDenyRoot
    $missingReceiptInstall = Global-Install $project 'opencode'
    $missingReceiptVerify = Global-Verify $project 'opencode'
    Check 'GLOBAL_8_RESOURCE_MANIFEST_REQUIRES_RECEIPT_READONLY' (
        $missingReceiptInstall.Code -ne 0 -and
        $missingReceiptInstall.Text -match 'GLOBAL_DEFAULT_AGENT_RECEIPT_MISSING' -and
        $missingReceiptVerify.Code -ne 0 -and
        $missingReceiptVerify.Text -match 'GLOBAL_DEFAULT_AGENT_RECEIPT_MISSING' -and
        $missingReceiptVerify.Text -match 'Uninstall it with the Olympus version that created this installation, then install the current version' -and
        (Snapshot $userDenyRoot) -ceq $missingReceiptBefore
    ) ("exit=$($missingReceiptInstall.Code)`n$($missingReceiptInstall.Text)")
    [IO.File]::WriteAllBytes($userDenyManifestPath, $userDenyManifestBytes)

    foreach ($selector in @('codex','all')) {
        $unsupportedBefore = Snapshot $userDenyRoot
        $unsupported = Global-Install $project $selector
        Check ('GLOBAL_UNSUPPORTED_SELECTOR_' + $selector.ToUpperInvariant() + '_NO_WRITES') (
            $unsupported.Code -ne 0 -and (Snapshot $userDenyRoot) -ceq $unsupportedBefore
        ) ("exit=$($unsupported.Code)`n$($unsupported.Text)")
    }
    $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $openCodeRoot

    # Qualify the sole current OpenCode global selector.
    $openCodeOnlyRoot = Join-Path $run 'OpenCode Only Global Config'
    [IO.Directory]::CreateDirectory($openCodeOnlyRoot) | Out-Null
    $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $openCodeOnlyRoot
    $openCodeOnly = Run-Installer $project @('-Scope','global','-Harness','opencode')
    $openCodeOnlyManifest = Get-Content (Join-Path $openCodeOnlyRoot 'olympus/orchestrator-install.json') -Raw | ConvertFrom-Json
    $retiredGlobalCommands = @(
        'commands/olympus.ultra.md',
        'commands/olympus.performance.md',
        'commands/olympus.performance-ultra.md'
    )
    $expectedGlobalPaths = @($CurrentGlobalPaths)
    Check 'GLOBAL_OPENCODE_ONLY_SELECTOR' ($openCodeOnly.Code -eq 0 -and $openCodeOnlyManifest.schema_version -eq 1 -and
        $openCodeOnlyManifest.scope -ceq 'global' -and $openCodeOnlyManifest.installed_harnesses.Count -eq 1 -and
        $openCodeOnlyManifest.installed_harnesses[0] -ceq 'opencode' -and
        -not [string]::IsNullOrWhiteSpace([string]$openCodeOnlyManifest.installed_version) -and
        -not [string]::IsNullOrWhiteSpace([string]$openCodeOnlyManifest.installed_from_commit) -and
        $openCodeOnlyManifest.managed_files.Count -eq 9 -and
        @($openCodeOnlyManifest.managed_files | Where-Object { [string]$_.sha256 -notmatch '^(?i:[0-9a-f]{64})$' }).Count -eq 0 -and
        $openCodeOnlyManifest.default_agent_receipt.state -ceq 'committed' -and
        [string]::Join("`n", @($openCodeOnlyManifest.managed_files | ForEach-Object { $_.path } | Sort-Object)) -ceq
            [string]::Join("`n", @($expectedGlobalPaths + 'opencode.jsonc' | Sort-Object)))
    Check 'GLOBAL_ZERO_COMMANDS' (
        @($openCodeOnlyManifest.managed_files | Where-Object { $_.path -like 'commands/*' }).Count -eq 0 -and
        @($retiredGlobalCommands | Where-Object {
            Test-Path -LiteralPath (Join-Path $openCodeOnlyRoot $_) -PathType Leaf
        }).Count -eq 0 -and (Global-Verify $project 'opencode').Code -eq 0
    )
    $ownedGuardPath = Join-Path $openCodeOnlyRoot 'opencode.jsonc'
    Check 'GLOBAL_ONLY_EXTERNAL_ASK_MANAGED' (
        (Get-ExternalFallback $ownedGuardPath) -eq 'ask' -and
        @($openCodeOnlyManifest.managed_files | Where-Object { $_.path -eq 'opencode.jsonc' }).Count -eq 1 -and
        (Global-Verify $project 'opencode').Code -eq 0
    )
    $legacyRoot = Join-Path $run 'OpenCode v0.10.0 Inventory Refused'
    [IO.Directory]::CreateDirectory($legacyRoot) | Out-Null
    Copy-Item -Path (Join-Path $openCodeOnlyRoot '*') -Destination $legacyRoot -Recurse
    $legacyManifestPath = Join-Path $legacyRoot 'olympus/orchestrator-install.json'
    $legacyManifest = Get-Content -LiteralPath $legacyManifestPath -Raw | ConvertFrom-Json
    $legacyManifest.installed_version = 'v0.10.0'
    $legacyManifest.managed_files = @($legacyManifest.managed_files | Where-Object {
        $_.path -notin $retiredGlobalCommands
    })
    [IO.File]::WriteAllText($legacyManifestPath, ($legacyManifest | ConvertTo-Json -Depth 30), $utf8)
    $legacyLockPath = Join-Path $legacyRoot '.olympus-cli-edit.lock'
    if (Test-Path -LiteralPath $legacyLockPath) { [IO.File]::Delete($legacyLockPath) }
    $beforeLegacy = Snapshot $legacyRoot
    $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $legacyRoot
    foreach ($operation in @('Install','Update','Force','Uninstall','VerifyOnly')) {
        $arguments = @('-Scope','global','-Harness','opencode')
        if ($operation -ne 'Install') { $arguments += ('-' + $operation) }
        $rejected = Run-Installer $project $arguments
        Check ('GLOBAL_V010_' + $operation.ToUpperInvariant() + '_REFUSED_BEFORE_LOCK') (
            $rejected.Code -ne 0 -and $rejected.Text -match 'GLOBAL_MANIFEST_INVALID' -and
            $rejected.Text -match 'Uninstall it with the Olympus version that created this installation, then install the current version' -and
            (Snapshot $legacyRoot) -ceq $beforeLegacy -and
            -not (Test-Path -LiteralPath $legacyLockPath)
        ) ("operation=$operation; exit=$($rejected.Code)`n$($rejected.Text)")
    }
    $legacyRosterRoot = Join-Path $run 'OpenCode v0.12.10 Inventory Refused'
    [IO.Directory]::CreateDirectory($legacyRosterRoot) | Out-Null
    $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $legacyRosterRoot
    $legacyRosterSeed = Global-Install $project 'opencode'
    if ($legacyRosterSeed.Code -ne 0) {
        throw "Legacy roster fixture seed failed: $($legacyRosterSeed.Text)"
    }
    $legacyRosterManifestPath = Join-Path $legacyRosterRoot 'olympus/orchestrator-install.json'
    $legacyRosterManifest = Get-Content -LiteralPath $legacyRosterManifestPath -Raw | ConvertFrom-Json
    $legacyRosterEntries = @($legacyRosterManifest.managed_files | Where-Object {
        $_.path -like 'agents/*' -or $_.path -like 'plugins/*' -or $_.path -ceq 'opencode.jsonc'
    })
    foreach ($role in @('argus','orin')) {
        $path = Join-Path $legacyRosterRoot "agents/$role.md"
        $bytes = $utf8.GetBytes("legacy $role agent`n")
        [IO.File]::WriteAllBytes($path, $bytes)
        $legacyRosterEntries += [pscustomobject]@{
            path = "agents/$role.md"
            sha256 = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
        }
    }
    $legacyRosterManifest.installed_version = 'v0.12.10'
    $legacyRosterManifest.installed_from_commit = 'c8a4eb442b274dcf6dd6ce674d1986d7c28f3c74'
    $legacyRosterManifest.managed_files = @($legacyRosterEntries | Sort-Object path)
    [IO.File]::WriteAllText($legacyRosterManifestPath,
        (($legacyRosterManifest | ConvertTo-Json -Depth 30) + "`n"), $utf8)
    $beforeLegacyRoster = Snapshot $legacyRosterRoot
    foreach ($operation in @('Install','Update','Force','Uninstall','VerifyOnly')) {
        $arguments = @('-Scope','global','-Harness','opencode')
        if ($operation -ne 'Install') { $arguments += ('-' + $operation) }
        $rejected = Run-Installer $project $arguments
        Check ('GLOBAL_V01210_' + $operation.ToUpperInvariant() + '_INVENTORY_REFUSED_NO_MUTATION') (
            $rejected.Code -ne 0 -and $rejected.Text -match 'GLOBAL_MANIFEST_INVALID' -and
            $rejected.Text -match 'Uninstall it with the Olympus version that created this installation, then install the current version' -and
            (Snapshot $legacyRosterRoot) -ceq $beforeLegacyRoster
        ) ("operation=$operation; exit=$($rejected.Code)`n$($rejected.Text)")
    }

    $rosterMigrationRoot = Join-Path $run 'OpenCode v0.16.5 Exact Roster Migration'
    New-V0165GlobalFixture $rosterMigrationRoot $expectedOpenUserConfig
    $rosterMigrationConfig = Join-Path $run 'v0165-roster-preferences.json'
    $rosterPreferencesText = '{"schema_version":1,"overrides":{"helios":{"effort":"high"},"nox":{"model":"openai/gpt-6-luna"},"thales":{"effort":"xhigh"},"vera":{"model":"openai/gpt-6.1-sol","effort":"high"}}}' + "`n"
    [IO.File]::WriteAllText($rosterMigrationConfig, $rosterPreferencesText, $utf8)
    $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $rosterMigrationRoot
    $env:OLYMPUS_CONFIG_FILE = $rosterMigrationConfig
    $migrationUserConfig = Join-Path $rosterMigrationRoot 'opencode.json'
    $migrationUserConfigBefore = [IO.File]::ReadAllBytes($migrationUserConfig)
    $migrationPreservedPaths = @(
        (Join-Path $rosterMigrationRoot 'agents/evo-spec.md'),
        (Join-Path $rosterMigrationRoot 'commands/evo-spec.md'),
        (Join-Path $rosterMigrationRoot 'settings.json')
    )
    $migrationPreservedHashes = @($migrationPreservedPaths | ForEach-Object {
        (Get-FileHash -LiteralPath $_ -Algorithm SHA256).Hash.ToLowerInvariant()
    })
    $rosterMigration = Run-Installer $project @('-Scope','global','-Harness','opencode','-Update')
    $rosterManifestPath = Join-Path $rosterMigrationRoot 'olympus/orchestrator-install.json'
    $rosterManifest = if ($rosterMigration.Code -eq 0) {
        Get-Content -LiteralPath $rosterManifestPath -Raw | ConvertFrom-Json
    } else { $null }
    $rosterPaths = if ($null -ne $rosterManifest) {
        @($rosterManifest.managed_files | ForEach-Object { [string]$_.path } | Sort-Object)
    } else { @() }
    $rosterModels = [ordered]@{
        atlas = 'openai/gpt-6.3-astra#low'
        kael = 'openai/gpt-6-luna#medium'
        kovan = 'openai/gpt-6-luna#high'
        talos = 'openai/gpt-6.3-astra#low'
        vera = 'openai/gpt-6.1-sol#high'
        veyra = 'openai/gpt-6.3-astra#low'
    }
    $rosterOutputsValid = $null -ne $rosterManifest
    foreach ($role in $rosterModels.Keys) {
        $agentPath = Join-Path $rosterMigrationRoot "agents/$role.md"
        $modelMatch = if (Test-Path -LiteralPath $agentPath -PathType Leaf) {
            [regex]::Match([IO.File]::ReadAllText($agentPath),
                '(?m)^model:\s*(?<quote>["'']?)(?<model>[^"''\s]+)\k<quote>\s*$')
        } else { $null }
        if ($null -eq $modelMatch -or -not $modelMatch.Success -or
            $modelMatch.Groups['model'].Value -cne $rosterModels[$role]) {
            $rosterOutputsValid = $false
        }
    }
    $retiredRosterAbsent = @($RetiredGlobalRosterPaths | Where-Object {
        Test-Path -LiteralPath (Join-Path $rosterMigrationRoot ($_ -replace '/', [IO.Path]::DirectorySeparatorChar))
    }).Count -eq 0
    $unrelatedRosterPreserved = (@($migrationPreservedPaths | ForEach-Object {
        (Get-FileHash -LiteralPath $_ -Algorithm SHA256).Hash.ToLowerInvariant()
    }) -join "`n") -ceq ($migrationPreservedHashes -join "`n")
    Check 'GLOBAL_V0165_EXACT_ROSTER_MIGRATION_PRESERVES_USER_STATE' (
        $rosterMigration.Code -eq 0 -and $null -ne $rosterManifest -and
        [string]$rosterManifest.installed_version -ceq $candidateVersion -and
        $rosterManifest.managed_files.Count -eq 8 -and
        ($rosterPaths -join "`n") -ceq (@($CurrentGlobalPaths | Sort-Object) -join "`n") -and
        $retiredRosterAbsent -and $rosterOutputsValid -and $unrelatedRosterPreserved -and
        [Convert]::ToBase64String($migrationUserConfigBefore) -ceq
            [Convert]::ToBase64String([IO.File]::ReadAllBytes($migrationUserConfig)) -and
        [IO.File]::ReadAllText($rosterMigrationConfig) -ceq $rosterPreferencesText -and
        [IO.File]::ReadAllText((Join-Path $rosterMigrationRoot 'agents/kael.md')).Contains('MAX_ACTIVE_CHILDREN = 10')
    ) ("exit=$($rosterMigration.Code) paths=$($rosterPaths -join ',') retired_absent=$retiredRosterAbsent models_valid=$rosterOutputsValid unrelated_preserved=$unrelatedRosterPreserved`n$($rosterMigration.Text)")

    $rosterDriftRoot = Join-Path $run 'OpenCode v0.16.5 Retired Role Drift'
    New-V0165GlobalFixture $rosterDriftRoot $expectedOpenUserConfig
    $rosterDriftConfig = Join-Path $run 'v0165-roster-drift-preferences.json'
    [IO.File]::WriteAllText($rosterDriftConfig, '{"schema_version":1,"overrides":{}}' + "`n", $utf8)
    [IO.File]::AppendAllText((Join-Path $rosterDriftRoot 'agents/helios.md'), 'drifted old bytes' + "`n", $utf8)
    $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $rosterDriftRoot
    $env:OLYMPUS_CONFIG_FILE = $rosterDriftConfig
    $rosterDriftBefore = Snapshot $rosterDriftRoot
    $rosterDriftUpdate = Run-Installer $project @('-Scope','global','-Harness','opencode','-Update')
    $rosterDriftForce = Run-Installer $project @('-Scope','global','-Harness','opencode','-Force')
    Check 'GLOBAL_V0165_RETIRED_DRIFT_REJECTED_WITHOUT_MUTATION' (
        $rosterDriftUpdate.Code -ne 0 -and $rosterDriftUpdate.Text -match 'GLOBAL_MANAGED_FILE_DRIFT' -and
        $rosterDriftForce.Code -ne 0 -and $rosterDriftForce.Text -match 'GLOBAL_MANAGED_FILE_DRIFT' -and
        (Snapshot $rosterDriftRoot) -ceq $rosterDriftBefore
    ) ("update=$($rosterDriftUpdate.Code)`n$($rosterDriftUpdate.Text)`nforce=$($rosterDriftForce.Code)`n$($rosterDriftForce.Text)")

    $rosterInterruptedRoot = Join-Path $run 'OpenCode v0.16.5 Migration Interrupted'
    New-V0165GlobalFixture $rosterInterruptedRoot $expectedOpenUserConfig
    $rosterInterruptedConfig = Join-Path $run 'v0165-roster-interrupted-preferences.json'
    [IO.File]::WriteAllText($rosterInterruptedConfig, '{"schema_version":1,"overrides":{}}' + "`n", $utf8)
    $rosterFaultSource = Join-Path $run 'v0165-roster-interruption-source'
    [IO.Directory]::CreateDirectory($rosterFaultSource) | Out-Null
    foreach ($relative in @('olympus','.opencode')) {
        Copy-Item -LiteralPath (Join-Path $source $relative) -Destination $rosterFaultSource -Recurse
    }
    Copy-Item -LiteralPath (Join-Path $source 'scripts') -Destination $rosterFaultSource -Recurse
    Copy-Item -LiteralPath (Join-Path $source 'opencode.jsonc') -Destination $rosterFaultSource
    $rosterFaultScript = Join-Path $rosterFaultSource 'scripts/global-install.ps1'
    $rosterFaultText = [IO.File]::ReadAllText($rosterFaultScript)
    $rosterFaultAnchor = 'Write-GlobalResource $destination ([string]$outputs[$relative])'
    if (($rosterFaultText.Split(@($rosterFaultAnchor), [StringSplitOptions]::None).Count - 1) -ne 1) {
        throw 'V0165_MIGRATION_INTERRUPTION_FIXTURE_ANCHOR_INVALID'
    }
    $rosterFaultNewline = if ($rosterFaultText.Contains("`r`n")) { "`r`n" } else { "`n" }
    $rosterFaultText = $rosterFaultText.Replace(
        $rosterFaultAnchor,
        $rosterFaultAnchor + $rosterFaultNewline +
            "            if (`$env:OLYMPUS_GLOBAL_FAIL_AFTER_MANAGED_WRITE -ceq '1') { throw 'QUALIFICATION_INTERRUPTED_AFTER_MANAGED_WRITE' }"
    )
    [IO.File]::WriteAllText($rosterFaultScript, $rosterFaultText, $utf8)
    $rosterManifestPath = Join-Path $rosterInterruptedRoot 'olympus/orchestrator-install.json'
    $rosterManifestBeforeFailure = [IO.File]::ReadAllBytes($rosterManifestPath)
    $priorOpenCodeRoot = $env:OLYMPUS_OPENCODE_CONFIG_DIR
    $priorFailureSwitch = $env:OLYMPUS_GLOBAL_FAIL_AFTER_MANAGED_WRITE
    $priorErrorPreference = $ErrorActionPreference
    try {
        $env:OLYMPUS_OPENCODE_CONFIG_DIR = $rosterInterruptedRoot
        $env:OLYMPUS_CONFIG_FILE = $rosterInterruptedConfig
        $env:OLYMPUS_GLOBAL_FAIL_AFTER_MANAGED_WRITE = '1'
        $ErrorActionPreference = 'Continue'
        $rosterFaultOutput = (& pwsh -NoProfile -File $rosterFaultScript -Harness opencode `
            -SourceVersion $candidateVersion -ProjectTarget $project -Update -Force 2>&1 | Out-String)
        $rosterFaultCode = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $priorErrorPreference
        if ($null -eq $priorOpenCodeRoot) { Remove-Item Env:OLYMPUS_OPENCODE_CONFIG_DIR -ErrorAction SilentlyContinue }
        else { $env:OLYMPUS_OPENCODE_CONFIG_DIR = $priorOpenCodeRoot }
        if ($null -eq $priorFailureSwitch) { Remove-Item Env:OLYMPUS_GLOBAL_FAIL_AFTER_MANAGED_WRITE -ErrorAction SilentlyContinue }
        else { $env:OLYMPUS_GLOBAL_FAIL_AFTER_MANAGED_WRITE = $priorFailureSwitch }
    }
    $rosterManifestAfterFailure = [IO.File]::ReadAllBytes($rosterManifestPath)
    $rosterFailureRetainedOldManifest = [Convert]::ToBase64String($rosterManifestBeforeFailure) -ceq
        [Convert]::ToBase64String($rosterManifestAfterFailure)
    $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $rosterInterruptedRoot
    $env:OLYMPUS_CONFIG_FILE = $rosterInterruptedConfig
    $rosterRetry = Run-Installer $project @('-Scope','global','-Harness','opencode','-Update','-Force')
    $rosterRetryManifest = if ($rosterRetry.Code -eq 0) {
        Get-Content -LiteralPath $rosterManifestPath -Raw | ConvertFrom-Json
    } else { $null }
    Check 'GLOBAL_V0165_INTERRUPTION_RETAINS_RECEIPT_AND_RETRIES' (
        $rosterFaultCode -ne 0 -and $rosterFaultOutput -match 'QUALIFICATION_INTERRUPTED_AFTER_MANAGED_WRITE' -and
        $rosterFailureRetainedOldManifest -and $rosterRetry.Code -eq 0 -and
        $null -ne $rosterRetryManifest -and $rosterRetryManifest.managed_files.Count -eq 8 -and
        @($RetiredGlobalRosterPaths | Where-Object {
            Test-Path -LiteralPath (Join-Path $rosterInterruptedRoot ($_ -replace '/', [IO.Path]::DirectorySeparatorChar))
        }).Count -eq 0
    ) ("failure_exit=$rosterFaultCode old_manifest_retained=$rosterFailureRetainedOldManifest retry_exit=$($rosterRetry.Code)`n$rosterFaultOutput`n$($rosterRetry.Text)")

    $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $openCodeOnlyRoot
    $env:OLYMPUS_CONFIG_FILE = $originalOlympusConfigFile
    # ASK requires approval (a rejected approval blocks the read). A following
    # explicit specific DENY rejects without prompting; these are modeled
    # outcomes, not a native observation of either prompt or rejection.
    $externalProbe = 'C:/fixture/prohibited/sentinel.txt'
    $explicitDeny = [pscustomobject]@{ action='external_directory'; resource='C:/fixture/prohibited/*'; effect='deny' }
    $askDecision = Resolve-SyntheticExternalDecision $ownedGuardPath $externalProbe
    $denyDecision = Resolve-SyntheticExternalDecision $ownedGuardPath $externalProbe @($explicitDeny)
    Check 'GLOBAL_ONLY_ASK_AND_SPECIFIC_DENY_SYNTHETIC' (
        $askDecision -eq 'ask' -and $denyDecision -eq 'deny' -and
        $askDecision -ne 'allow'
    )

    # Simulate a process interruption after the minimal guard was written but
    # before its ownership manifest. The durable intent must let a later
    # install adopt only the exact expected bytes and then retire the marker.
    $recoverRoot = Join-Path $run 'OpenCode Guard Interrupted Install'
    [IO.Directory]::CreateDirectory((Join-Path $recoverRoot 'olympus')) | Out-Null
    $recoverGuardPath = Join-Path $recoverRoot 'opencode.jsonc'
    $guardSourcePath = Join-Path $source 'olympus/harnesses/opencode/global-permissions.jsonc'
    $guardSourceText = [IO.File]::ReadAllText($guardSourcePath)
    $guardSourceHash = (Get-FileHash -LiteralPath $guardSourcePath -Algorithm SHA256).Hash.ToLowerInvariant()
    $defaultGuardText = $guardSourceText.Insert($guardSourceText.IndexOf('{') + 1, "`n  `"default_agent`": `"kael`",")
    $recoverIntentPath = Join-Path $recoverRoot 'olympus/opencode-guard-pending.json'
    $recoverIntent = ([ordered]@{
        schema_version = 1
        harness = 'opencode'
        resource = 'opencode.jsonc'
        sha256 = $guardSourceHash
    } | ConvertTo-Json -Depth 5) + "`n"
    [IO.File]::WriteAllText($recoverIntentPath, $recoverIntent, $utf8)
    [IO.File]::WriteAllText($recoverGuardPath, $guardSourceText, $utf8)
    $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $recoverRoot
    $recoverVerifyBefore = Global-Verify $project 'opencode'
    $recoverInstall = Global-Install $project 'opencode'
    $recoverManifestPath = Join-Path $recoverRoot 'olympus/orchestrator-install.json'
    $recoverManifest = if ($recoverInstall.Code -eq 0) { Get-Content -LiteralPath $recoverManifestPath -Raw | ConvertFrom-Json } else { $null }
    Check 'GLOBAL_INTERRUPTED_GUARD_RECOVERED_AND_OWNED' (
        $recoverVerifyBefore.Code -ne 0 -and
        $recoverInstall.Code -eq 0 -and $null -ne $recoverManifest -and
        $recoverManifest.managed_files.Count -eq 9 -and
        @($recoverManifest.managed_files | Where-Object { $_.path -eq 'opencode.jsonc' }).Count -eq 1 -and
        [IO.File]::ReadAllText($recoverGuardPath) -ceq $defaultGuardText -and
        -not (Test-Path -LiteralPath $recoverIntentPath) -and
        (Global-Verify $project 'opencode').Code -eq 0
    ) ("exit=$($recoverInstall.Code)`n$($recoverInstall.Text)")

    # Exercise the exact production writer in isolation. The concurrent-file
    # case is modeled at the final create syscall, where CreateNew must fail
    # without replacing existing config bytes.
    $nativeInstallerPath = Join-Path $source 'scripts/global-install.ps1'
    $parseTokens = $null
    $parseErrors = $null
    $installerAst = [System.Management.Automation.Language.Parser]::ParseFile($nativeInstallerPath, [ref]$parseTokens, [ref]$parseErrors)
    $guardWriters = @($installerAst.FindAll({
        param($node)
        $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -ceq 'Write-NewOpenCodeGuard'
    }, $true))
    Check 'GLOBAL_GUARD_EXCLUSIVE_WRITER_PARSES' ($parseErrors.Count -eq 0 -and $guardWriters.Count -eq 1)
    $exclusiveProbe = [scriptblock]::Create(
        'param([string]$path, [string]$text)' + "`n" +
        '$Utf8NoBom = [Text.UTF8Encoding]::new($false)' + "`n" +
        $guardWriters[0].Extent.Text + "`n" +
        'Write-NewOpenCodeGuard $path $text'
    )
    $raceConfigPath = Join-Path $run 'exclusive-writer-user-config.jsonc'
    $raceUserBytes = '{"user_owned":true,"permissions":[]}'
    [IO.File]::WriteAllText($raceConfigPath, $raceUserBytes, $utf8)
    $raceRejected = $false
    try { & $exclusiveProbe $raceConfigPath $guardSourceText }
    catch { $raceRejected = $true }
    Check 'GLOBAL_GUARD_EXCLUSIVE_CREATE_PRESERVES_RACING_USER_CONFIG' (
        $raceRejected -and [IO.File]::ReadAllText($raceConfigPath) -ceq $raceUserBytes
    )
    $freshConfigPath = Join-Path $run 'exclusive-writer-fresh-guard.jsonc'
    & $exclusiveProbe $freshConfigPath $guardSourceText
    Check 'GLOBAL_GUARD_EXCLUSIVE_CREATE_WRITES_NEW_FILE' (
        [IO.File]::ReadAllText($freshConfigPath) -ceq $guardSourceText
    )

    # The second config format can appear after an exclusive .jsonc create.
    # Exercise the production post-write collision check without changing
    # existing fixture files or depending on a nondeterministic timing race.
    $collisionFunctions = @($installerAst.FindAll({
        param($node)
        $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -ceq 'Assert-NoOpenCodeConfigCollision'
    }, $true))
    Check 'GLOBAL_GUARD_FORMAT_COLLISION_CHECK_PARSES' ($collisionFunctions.Count -eq 1)
    $formatProbe = [scriptblock]::Create(
        'param([string]$root)' + "`n" +
        '$OpenCodeConfigRelative = ''opencode.jsonc''' + "`n" +
        'function Assert-SafeDestination([string]$root, [string]$relative) { Join-Path $root $relative }' + "`n" +
        'function Fail([string]$code, [string]$message) { throw "$code`: $message" }' + "`n" +
        $collisionFunctions[0].Extent.Text + "`n" +
        'Assert-NoOpenCodeConfigCollision $root'
    )
    $formatCollisionRoot = Join-Path $run 'post-create-format-collision'
    [IO.Directory]::CreateDirectory($formatCollisionRoot) | Out-Null
    $formatCollisionJson = Join-Path $formatCollisionRoot 'opencode.json'
    $formatCollisionJsonc = Join-Path $formatCollisionRoot 'opencode.jsonc'
    [IO.File]::WriteAllText($formatCollisionJsonc, $guardSourceText, $utf8)
    [IO.File]::WriteAllText($formatCollisionJson, '{"permissions":[]}', $utf8)
    $formatCollisionBefore = Snapshot $formatCollisionRoot
    $formatCollisionRejected = $false
    try { & $formatProbe $formatCollisionRoot }
    catch { $formatCollisionRejected = $_.Exception.Message -match 'GLOBAL_EXTERNAL_GUARD_UNSAFE' }
    Check 'GLOBAL_GUARD_SECOND_CONFIG_APPEARING_AFTER_CREATE_REJECTED' (
        $formatCollisionRejected -and (Snapshot $formatCollisionRoot) -ceq $formatCollisionBefore
    )
    [IO.File]::Delete($formatCollisionJson)
    & $formatProbe $formatCollisionRoot
    Check 'GLOBAL_GUARD_NO_SECOND_CONFIG_ACCEPTED' (Test-Path -LiteralPath $formatCollisionJsonc -PathType Leaf)

    # A safe user-owned .json must receive the same collision protection if
    # another process creates .jsonc while agents are being installed.
    [IO.File]::Delete($formatCollisionJsonc)
    [IO.File]::WriteAllText($formatCollisionJson, $safeUserConfig, $utf8)
    & $formatProbe $formatCollisionRoot
    [IO.File]::WriteAllText($formatCollisionJsonc, $guardSourceText, $utf8)
    $unownedCollisionBefore = Snapshot $formatCollisionRoot
    $unownedCollisionRejected = $false
    try { & $formatProbe $formatCollisionRoot }
    catch { $unownedCollisionRejected = $_.Exception.Message -match 'GLOBAL_EXTERNAL_GUARD_UNSAFE' }
    Check 'GLOBAL_USER_OWNED_FORMAT_COLLISION_REJECTED' (
        $unownedCollisionRejected -and (Snapshot $formatCollisionRoot) -ceq $unownedCollisionBefore
    )

    # The interrupted-install recovery fixture resumes in its own root;
    # earlier upgrade and collision probes must not change its destination.
    $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $recoverRoot

    # A crash after manifest replacement but before intent cleanup must also
    # be idempotently reconciled, and only an owned guard is removed on uninstall.
    [IO.File]::WriteAllText($recoverIntentPath, $recoverIntent, $utf8)
    $recoverNoop = Global-Install $project 'opencode'
    $recoverUninstall = Run-Installer $project @('-Scope','global','-Harness','opencode','-Uninstall')
    Check 'GLOBAL_INTERRUPTED_GUARD_CLEANUP_AND_UNINSTALL' (
        $recoverNoop.Code -eq 0 -and $recoverUninstall.Code -eq 0 -and
        -not (Test-Path -LiteralPath $recoverIntentPath) -and
        -not (Test-Path -LiteralPath $recoverGuardPath) -and
        -not (Test-Path -LiteralPath $recoverManifestPath)
    ) ("install=$($recoverNoop.Code)`n$($recoverNoop.Text)`nuninstall=$($recoverUninstall.Code)`n$($recoverUninstall.Text)")

    # Intent persisted before any guard bytes were written is safe to resume.
    $intentOnlyRoot = Join-Path $run 'OpenCode Guard Intent Only'
    [IO.Directory]::CreateDirectory((Join-Path $intentOnlyRoot 'olympus')) | Out-Null
    $intentOnlyMarker = Join-Path $intentOnlyRoot 'olympus/opencode-guard-pending.json'
    [IO.File]::WriteAllText($intentOnlyMarker, $recoverIntent, $utf8)
    $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $intentOnlyRoot
    $intentOnlyInstall = Global-Install $project 'opencode'
    Check 'GLOBAL_INTERRUPTED_BEFORE_GUARD_WRITE_RECOVERED' (
        $intentOnlyInstall.Code -eq 0 -and
        -not (Test-Path -LiteralPath $intentOnlyMarker) -and
        [IO.File]::ReadAllText((Join-Path $intentOnlyRoot 'opencode.jsonc')) -ceq $defaultGuardText
    ) ("exit=$($intentOnlyInstall.Code)`n$($intentOnlyInstall.Text)")

    # An altered guard with the same pending marker cannot be adopted. A
    # failed recovery must leave the caller's current bytes untouched.
    $recoverConflictRoot = Join-Path $run 'OpenCode Guard Interrupted Conflict'
    [IO.Directory]::CreateDirectory((Join-Path $recoverConflictRoot 'olympus')) | Out-Null
    [IO.File]::WriteAllBytes((Join-Path $recoverConflictRoot '.olympus-cli-edit.lock'), [byte[]]::new(0))
    [IO.File]::WriteAllText((Join-Path $recoverConflictRoot 'olympus/opencode-guard-pending.json'), $recoverIntent, $utf8)
    [IO.File]::WriteAllText((Join-Path $recoverConflictRoot 'opencode.jsonc'), '{"permissions":[]}', $utf8)
    $recoverConflictBefore = Snapshot $recoverConflictRoot
    $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $recoverConflictRoot
    $recoverConflict = Global-Install $project 'opencode'
    Check 'GLOBAL_INTERRUPTED_GUARD_CONFLICT_FAIL_CLOSED' (
        $recoverConflict.Code -ne 0 -and
        $recoverConflict.Text -match 'GLOBAL_GUARD_RECOVERY_CONFLICT' -and
        (Snapshot $recoverConflictRoot) -ceq $recoverConflictBefore
    ) ("exit=$($recoverConflict.Code)`n$($recoverConflict.Text)")
    $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $openCodeOnlyRoot

    $doubleConfigRoot = Join-Path $run 'OpenCode Ambiguous Config'
    [IO.Directory]::CreateDirectory($doubleConfigRoot) | Out-Null
    [IO.File]::WriteAllBytes((Join-Path $doubleConfigRoot '.olympus-cli-edit.lock'), [byte[]]::new(0))
    [IO.File]::WriteAllText((Join-Path $doubleConfigRoot 'opencode.json'), $safeUserConfig, $utf8)
    [IO.File]::WriteAllText((Join-Path $doubleConfigRoot 'opencode.jsonc'), $safeUserConfig, $utf8)
    $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $doubleConfigRoot
    $doubleBefore = Snapshot $doubleConfigRoot
    $doubleInstall = Global-Install $project 'opencode'
    Check 'GLOBAL_AMBIGUOUS_USER_CONFIG_FAIL_CLOSED' ($doubleInstall.Code -ne 0 -and
        $doubleInstall.Text -match 'GLOBAL_EXTERNAL_GUARD_UNSAFE' -and
        (Snapshot $doubleConfigRoot) -ceq $doubleBefore)
    $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $openCodeOnlyRoot

    $ownedGuardOriginal = [IO.File]::ReadAllText($ownedGuardPath)
    [IO.File]::AppendAllText($ownedGuardPath, "// user changed managed guard`n", $utf8)
    $guardDriftBefore = Snapshot $openCodeOnlyRoot
    $guardDriftVerify = Global-Verify $project 'opencode'
    $guardDriftUninstall = Run-Installer $project @('-Scope','global','-Harness','opencode','-Uninstall')
    Check 'GLOBAL_MANAGED_GUARD_DRIFT_PRESERVED' (
        $guardDriftVerify.Code -ne 0 -and $guardDriftVerify.Text -match 'GLOBAL_MANAGED_FILE_DRIFT' -and
        $guardDriftUninstall.Code -ne 0 -and $guardDriftUninstall.Text -match 'GLOBAL_MANAGED_FILE_DRIFT' -and
        (Snapshot $openCodeOnlyRoot) -ceq $guardDriftBefore
    )
    [IO.File]::WriteAllText($ownedGuardPath, $ownedGuardOriginal, $utf8)

    # An old expanded inventory is rejected as a whole; obsolete files are not
    # automatically adopted, converted, or deleted.
    $obsoleteRoot = Join-Path $run 'OpenCode Obsolete Inventory Refused'
    [IO.Directory]::CreateDirectory($obsoleteRoot) | Out-Null
    $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $obsoleteRoot
    $obsoleteSeed = Global-Install $project 'opencode'
    if ($obsoleteSeed.Code -ne 0) { throw "Obsolete inventory fixture install failed: $($obsoleteSeed.Text)" }
    $obsoleteManifestPath = Join-Path $obsoleteRoot 'olympus/orchestrator-install.json'
    $obsoleteManifest = Get-Content -LiteralPath $obsoleteManifestPath -Raw | ConvertFrom-Json
    foreach ($entry in @(
        @{ path='agents/aegis.md'; text="historical generated agent`n" },
        @{ path='commands/maintain.md'; text="historical generated command`n" }
    )) {
        $obsoleteFile = Join-Path $obsoleteRoot $entry.path
        [IO.Directory]::CreateDirectory((Split-Path -Parent $obsoleteFile)) | Out-Null
        [IO.File]::WriteAllText($obsoleteFile, $entry.text, $utf8)
        $obsoleteManifest.managed_files += [pscustomobject]@{
            path=$entry.path
            sha256=(Get-FileHash -LiteralPath $obsoleteFile -Algorithm SHA256).Hash.ToLowerInvariant()
        }
    }
    [IO.File]::WriteAllText($obsoleteManifestPath, (($obsoleteManifest | ConvertTo-Json -Depth 20) + "`n"), $utf8)
    $obsoleteBefore = Snapshot $obsoleteRoot
    $obsoleteUpdate = Global-Install $project 'opencode'
    Check 'GLOBAL_OLD_INVENTORY_REFUSED_WITHOUT_CLEANUP' ($obsoleteUpdate.Code -ne 0 -and
        $obsoleteUpdate.Text -match 'GLOBAL_MANIFEST_INVALID' -and
        (Snapshot $obsoleteRoot) -ceq $obsoleteBefore -and
        (Test-Path (Join-Path $obsoleteRoot 'agents/aegis.md')) -and
        (Test-Path (Join-Path $obsoleteRoot 'commands/maintain.md')))
    $obsoleteForce = Run-Installer $project @('-Scope','global','-Harness','opencode','-Force')
    Check 'GLOBAL_FORCE_DOES_NOT_BYPASS_EXACT_INVENTORY' (
        $obsoleteForce.Code -ne 0 -and $obsoleteForce.Text -match 'GLOBAL_MANIFEST_INVALID' -and
        (Snapshot $obsoleteRoot) -ceq $obsoleteBefore
    ) ("exit=$($obsoleteForce.Code)`n$($obsoleteForce.Text)")

    $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $openCodeOnlyRoot
    $openCodeOnlyManifestPath = Join-Path $openCodeOnlyRoot 'olympus/orchestrator-install.json'
    $ownedGuardUninstall = Run-Installer $project @('-Scope','global','-Harness','opencode','-Uninstall')
    Check 'GLOBAL_OWNED_ONLY_GUARD_REMOVED_ON_UNINSTALL' (
        $ownedGuardUninstall.Code -eq 0 -and
        -not (Test-Path $ownedGuardPath) -and
        -not (Test-Path $openCodeOnlyManifestPath)
    )

    $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $openCodeRoot
    $openManifestPath = Join-Path $openCodeRoot 'olympus/orchestrator-install.json'
    $openManifestText = [IO.File]::ReadAllText($openManifestPath)
    $openManifest = $openManifestText | ConvertFrom-Json
    Check 'GLOBAL_USER_CONFIG_MANIFEST_CURRENT_8_RESOURCE_FORM' (
        $openManifest.schema_version -eq 1 -and $openManifest.scope -ceq 'global' -and
        @($openManifest.installed_harnesses).Count -eq 1 -and $openManifest.installed_harnesses[0] -ceq 'opencode' -and
        -not [string]::IsNullOrWhiteSpace([string]$openManifest.installed_version) -and
        -not [string]::IsNullOrWhiteSpace([string]$openManifest.installed_from_commit) -and
        $openManifest.managed_files.Count -eq 8 -and
        @($openManifest.managed_files | Where-Object { [string]$_.sha256 -notmatch '^(?i:[0-9a-f]{64})$' }).Count -eq 0 -and
        $openManifest.default_agent_receipt.state -ceq 'committed' -and
        (Test-Path -LiteralPath $openUserConfig) -and
        -not (Test-Path -LiteralPath (Join-Path $openCodeRoot 'opencode.jsonc'))
    )

    $openBeforeVerify = Snapshot $openCodeRoot
    $verify = Global-Verify $project 'opencode'
    Check 'GLOBAL_VERIFYONLY_OPENCODE_READONLY' ($verify.Code -eq 0 -and
        $verify.Text -match 'OLYMPUS_GLOBAL_VERIFY: opencode' -and (Snapshot $openCodeRoot) -ceq $openBeforeVerify)
    foreach ($selector in @('codex','all')) {
        $unsupported = Global-Verify $project $selector
        Check ('GLOBAL_VERIFYONLY_REJECTS_' + $selector.ToUpperInvariant()) (
            $unsupported.Code -ne 0 -and (Snapshot $openCodeRoot) -ceq $openBeforeVerify
        ) ("exit=$($unsupported.Code)`n$($unsupported.Text)")
    }
    $openManifestBytes = [IO.File]::ReadAllBytes($openManifestPath)
    [IO.File]::Delete($openManifestPath)
    $missingManifestBefore = Snapshot $openCodeRoot
    $missingManifestVerify = Global-Verify $project 'opencode'
    Check 'GLOBAL_VERIFYONLY_MISSING_MANIFEST_REJECTED_READONLY' ($missingManifestVerify.Code -ne 0 -and
        $missingManifestVerify.Text -match 'GLOBAL_MANIFEST_MISSING' -and
        (Snapshot $openCodeRoot) -ceq $missingManifestBefore)
    [IO.File]::WriteAllBytes($openManifestPath, $openManifestBytes)

    # Global update remains hash-owned and preserves the project override and user config.
    $openManifest.installed_version = 'v0.3.0-beta.4'
    [IO.File]::WriteAllText($openManifestPath, (($openManifest | ConvertTo-Json -Depth 20) + "`n"), $utf8)
    $versionDrift = Run-Installer $project @('-Scope','global','-Harness','opencode','-VerifyOnly')
    Check 'GLOBAL_VERSION_DRIFT_DETECTED' ($versionDrift.Code -ne 0 -and $versionDrift.Text -match 'GLOBAL_VERSION_DRIFT')
    $update = Run-Installer $project @('-Scope','global','-Harness','opencode')
    Check 'GLOBAL_UPDATE' ($update.Code -eq 0 -and $update.Text -match 'OLYMPUS_GLOBAL_INSTALL: OPENCODE .* READY' -and
        (Global-Verify $project 'opencode').Code -eq 0)

    $openAgentPath = Join-Path $openCodeRoot 'agents/kael.md'
    $openAgentBefore = [IO.File]::ReadAllText($openAgentPath)
    [IO.File]::AppendAllText($openAgentPath, "`n# qualification drift`n", $utf8)
    $openDrift = Run-Installer $project @('-Scope','global','-Harness','opencode','-VerifyOnly')
    Check 'GLOBAL_MANAGED_DRIFT_DETECTED' ($openDrift.Code -ne 0 -and $openDrift.Text -match 'GLOBAL_MANAGED_FILE_DRIFT')
    [IO.File]::WriteAllText($openAgentPath, $openAgentBefore, $utf8)

    $missingAgentPath = Join-Path $openCodeRoot 'agents/vera.md'
    $openUserConfigBeforeForce = [IO.File]::ReadAllBytes($openUserConfig)
    $userNotePath = Join-Path $openCodeRoot 'user-note.txt'
    [IO.File]::WriteAllText($userNotePath, 'preserve during force repair', $utf8)
    $forceManifest = [IO.File]::ReadAllText($openManifestPath) | ConvertFrom-Json -Depth 20
    $forceManifest.installed_version = 'v0.3.0-beta.4'
    [IO.File]::WriteAllText($openManifestPath, (($forceManifest | ConvertTo-Json -Depth 20) + "`n"), $utf8)
    $manifestDaclBeforeForce = Set-ProtectedFixtureDacl $openManifestPath
    $manifestBytesBeforeFault = [IO.File]::ReadAllBytes($openManifestPath)
    $agentDaclBeforeForce = Set-ProtectedFixtureDacl $openAgentPath
    $hardLinkAlias = Join-Path $run 'unowned-managed-agent-hardlink.md'
    New-Item -ItemType HardLink -Path $hardLinkAlias -Target $openAgentPath -ErrorAction Stop | Out-Null
    [IO.File]::AppendAllText($openAgentPath, "`n# qualification force drift`n", $utf8)
    $hardLinkBytesBeforeForce = [IO.File]::ReadAllBytes($hardLinkAlias)
    $hardLinkDaclBeforeForce = Get-AccessDaclSnapshot $hardLinkAlias
    [IO.File]::Delete($missingAgentPath)
    $beforeNonForceRepair = Snapshot $openCodeRoot
    $nonForceRepair = Run-Installer $project @('-Scope','global','-Harness','opencode','-Update')
    Check 'GLOBAL_NONFORCE_UPDATE_PRESERVES_CHANGED_AND_MISSING_RESOURCES' (
            $nonForceRepair.Code -ne 0 -and $nonForceRepair.Text -match 'GLOBAL_MANAGED_FILE_DRIFT' -and
            (Snapshot $openCodeRoot) -ceq $beforeNonForceRepair
    ) ("exit=$($nonForceRepair.Code)`n$($nonForceRepair.Text)")

    # Renderer-generated expectations are LF even when checkout files are CRLF.
    $canonicalKaelText = [regex]::Replace(
        [IO.File]::ReadAllText((Join-Path $source '.opencode/agents/kael.md')), '\r\n?', "`n"
    )
    $canonicalVeraText = [regex]::Replace(
        [IO.File]::ReadAllText((Join-Path $source '.opencode/agents/vera.md')), '\r\n?', "`n"
    )
    $faultRoot = Join-Path $run 'force-interruption-source'
    $faultScripts = Join-Path $faultRoot 'scripts'
    [IO.Directory]::CreateDirectory($faultRoot) | Out-Null
    foreach ($relative in @('olympus','.opencode')) {
        Copy-Item -LiteralPath (Join-Path $source $relative) -Destination $faultRoot -Recurse
    }
    Copy-Item -LiteralPath (Join-Path $source 'scripts') -Destination $faultRoot -Recurse
    Copy-Item -LiteralPath (Join-Path $source 'opencode.jsonc') -Destination $faultRoot
    $faultWriterPath = Join-Path $faultScripts 'global-install.ps1'
    $faultWriterText = [IO.File]::ReadAllText($globalInstaller)
    $faultAnchor = 'Write-GlobalResource $destination ([string]$outputs[$relative])'
    if (($faultWriterText.Split(@($faultAnchor), [StringSplitOptions]::None).Count - 1) -ne 1) {
        throw 'FORCE_INTERRUPTION_FIXTURE_ANCHOR_INVALID'
    }
    $faultNewline = if ($faultWriterText.Contains("`r`n")) { "`r`n" } else { "`n" }
    $faultInjection = $faultAnchor + $faultNewline +
        "            if (`$env:OLYMPUS_GLOBAL_FAIL_AFTER_MANAGED_WRITE -ceq '1') { throw 'QUALIFICATION_INTERRUPTED_AFTER_MANAGED_WRITE' }"
    $faultWriterText = $faultWriterText.Replace($faultAnchor, $faultInjection)
    [IO.File]::WriteAllText($faultWriterPath, $faultWriterText, $utf8)
    $previousOpenCodeRoot = $env:OLYMPUS_OPENCODE_CONFIG_DIR
    $previousFaultSwitch = $env:OLYMPUS_GLOBAL_FAIL_AFTER_MANAGED_WRITE
    $previousPreference = $ErrorActionPreference
    try {
        $env:OLYMPUS_OPENCODE_CONFIG_DIR = $openCodeRoot
        $env:OLYMPUS_GLOBAL_FAIL_AFTER_MANAGED_WRITE = '1'
        $ErrorActionPreference = 'Continue'
        $faultOutput = (& pwsh -NoProfile -File $faultWriterPath -Harness opencode `
            -SourceVersion $candidateVersion -ProjectTarget $project -Update -Force 2>&1 | Out-String)
        $faultCode = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previousPreference
        if ($null -eq $previousOpenCodeRoot) { Remove-Item Env:OLYMPUS_OPENCODE_CONFIG_DIR -ErrorAction SilentlyContinue }
        else { $env:OLYMPUS_OPENCODE_CONFIG_DIR = $previousOpenCodeRoot }
        if ($null -eq $previousFaultSwitch) { Remove-Item Env:OLYMPUS_GLOBAL_FAIL_AFTER_MANAGED_WRITE -ErrorAction SilentlyContinue }
        else { $env:OLYMPUS_GLOBAL_FAIL_AFTER_MANAGED_WRITE = $previousFaultSwitch }
    }
    $manifestAfterFault = if (Test-Path -LiteralPath $openManifestPath -PathType Leaf) {
        [IO.File]::ReadAllBytes($openManifestPath)
    } else { $null }
    $hardLinkDaclAfterFault = if (Test-Path -LiteralPath $hardLinkAlias -PathType Leaf) {
        Get-AccessDaclSnapshot $hardLinkAlias
    } else { $null }
    $faultReturnedNonzero = $faultCode -ne 0
    $interruptionMarkerObserved = $faultOutput -match 'QUALIFICATION_INTERRUPTED_AFTER_MANAGED_WRITE'
    $manifestReceiptUnchanged = $null -ne $manifestAfterFault -and
        [Convert]::ToBase64String($manifestBytesBeforeFault) -ceq [Convert]::ToBase64String($manifestAfterFault)
    $kaelMatchesCanonicalLf = (Test-Path -LiteralPath $openAgentPath -PathType Leaf) -and
        [IO.File]::ReadAllText($openAgentPath) -ceq $canonicalKaelText
    $missingAgentRemainsMissing = -not (Test-Path -LiteralPath $missingAgentPath)
    $hardLinkBytesUnchanged = (Test-Path -LiteralPath $hardLinkAlias -PathType Leaf) -and
        [Convert]::ToBase64String($hardLinkBytesBeforeForce) -ceq
            [Convert]::ToBase64String([IO.File]::ReadAllBytes($hardLinkAlias))
    $hardLinkDaclUnchanged = $null -ne $hardLinkDaclAfterFault -and
        $hardLinkDaclAfterFault.Sddl -ceq $hardLinkDaclBeforeForce.Sddl
    $userConfigBytesUnchanged = (Test-Path -LiteralPath $openUserConfig -PathType Leaf) -and
        [Convert]::ToBase64String($openUserConfigBeforeForce) -ceq
            [Convert]::ToBase64String([IO.File]::ReadAllBytes($openUserConfig))
    $interruptionEvidence = "exit=$faultCode nonzero_exit=$faultReturnedNonzero marker_observed=$interruptionMarkerObserved " +
        "receipt_unchanged=$manifestReceiptUnchanged " +
        "kael_matches_canonical_lf=$kaelMatchesCanonicalLf missing_vera_preserved=$missingAgentRemainsMissing " +
        "hardlink_bytes_unchanged=$hardLinkBytesUnchanged hardlink_dacl_unchanged=$hardLinkDaclUnchanged " +
        "user_config_unchanged=$userConfigBytesUnchanged`n$faultOutput"
    Check 'GLOBAL_FORCE_INTERRUPTION_AFTER_WRITE_RETAINS_RECEIPT_AND_RETRY_STATE' (
        $faultReturnedNonzero -and $interruptionMarkerObserved -and
        $manifestReceiptUnchanged -and $kaelMatchesCanonicalLf -and
        $missingAgentRemainsMissing -and $hardLinkBytesUnchanged -and
        $hardLinkDaclUnchanged -and $userConfigBytesUnchanged
    ) $interruptionEvidence

    $forceRepair = Run-Installer $project @('-Scope','global','-Harness','opencode','-Update','-Force')
    $manifestAfterForce = if (Test-Path -LiteralPath $openManifestPath) {
        [IO.File]::ReadAllText($openManifestPath) | ConvertFrom-Json -Depth 20
    } else { $null }
    $allManagedHashesMatch = $null -ne $manifestAfterForce -and @($manifestAfterForce.managed_files | Where-Object {
        $managedPath = Join-Path $openCodeRoot ($_.path -replace '/', [IO.Path]::DirectorySeparatorChar)
        -not (Test-Path -LiteralPath $managedPath -PathType Leaf) -or
        (Get-FileHash -LiteralPath $managedPath -Algorithm SHA256).Hash.ToLowerInvariant() -cne [string]$_.sha256
    }).Count -eq 0
    $forceRepairSucceeded = $forceRepair.Code -eq 0
    $kaelRepairedToCanonicalLf = (Test-Path -LiteralPath $openAgentPath -PathType Leaf) -and
        [IO.File]::ReadAllText($openAgentPath) -ceq $canonicalKaelText
    $veraRestoredToCanonicalLf = (Test-Path -LiteralPath $missingAgentPath -PathType Leaf) -and
        [IO.File]::ReadAllText($missingAgentPath) -ceq $canonicalVeraText
    $userConfigPreserved = (Test-Path -LiteralPath $openUserConfig -PathType Leaf) -and
        [Convert]::ToBase64String($openUserConfigBeforeForce) -ceq
            [Convert]::ToBase64String([IO.File]::ReadAllBytes($openUserConfig))
    $userNotePreserved = (Test-Path -LiteralPath $userNotePath -PathType Leaf) -and
        [IO.File]::ReadAllText($userNotePath) -ceq 'preserve during force repair'
    $manifestExistsAfterForce = $null -ne $manifestAfterForce
    $manifestVersionMatches = $manifestExistsAfterForce -and
        $manifestAfterForce.installed_version -ceq $candidateVersion
    $manifestDaclAfterForce = if (Test-Path -LiteralPath $openManifestPath -PathType Leaf) {
        Get-AccessDaclSnapshot $openManifestPath
    } else { $null }
    $agentDaclAfterForce = if (Test-Path -LiteralPath $openAgentPath -PathType Leaf) {
        Get-AccessDaclSnapshot $openAgentPath
    } else { $null }
    $hardLinkDaclAfterRepair = if (Test-Path -LiteralPath $hardLinkAlias -PathType Leaf) {
        Get-AccessDaclSnapshot $hardLinkAlias
    } else { $null }
    $manifestDaclPreserved = $null -ne $manifestDaclAfterForce -and
        $manifestDaclAfterForce.Sddl -ceq $manifestDaclBeforeForce.Sddl
    $manifestDaclRemainsProtected = $null -ne $manifestDaclAfterForce -and $manifestDaclAfterForce.Protected
    $agentDaclPreserved = $null -ne $agentDaclAfterForce -and
        $agentDaclAfterForce.Sddl -ceq $agentDaclBeforeForce.Sddl
    $hardLinkBytesPreservedAfterRepair = (Test-Path -LiteralPath $hardLinkAlias -PathType Leaf) -and
        [Convert]::ToBase64String($hardLinkBytesBeforeForce) -ceq
            [Convert]::ToBase64String([IO.File]::ReadAllBytes($hardLinkAlias))
    $hardLinkDaclPreservedAfterRepair = $null -ne $hardLinkDaclAfterRepair -and
        $hardLinkDaclAfterRepair.Sddl -ceq $hardLinkDaclBeforeForce.Sddl
    $forceRepairStateValid = $forceRepairSucceeded -and $kaelRepairedToCanonicalLf -and
        $veraRestoredToCanonicalLf -and $userConfigPreserved -and $userNotePreserved -and
        $manifestVersionMatches -and $allManagedHashesMatch -and $manifestDaclPreserved -and
        $manifestDaclRemainsProtected -and $agentDaclPreserved -and
        $hardLinkBytesPreservedAfterRepair -and $hardLinkDaclPreservedAfterRepair
    $forceVerify = if ($forceRepairStateValid) { Global-Verify $project 'opencode' } else { $null }
    $forceVerifySucceeded = $null -ne $forceVerify -and $forceVerify.Code -eq 0
    $forceVerifyExit = if ($null -ne $forceVerify) { $forceVerify.Code } else { 'NOT_RUN' }
    $forceVerifyOutput = if ($null -ne $forceVerify) { $forceVerify.Text } else { 'NOT_RUN' }
    $forceRepairEvidence = "exit=$($forceRepair.Code) kael_canonical_lf=$kaelRepairedToCanonicalLf " +
        "vera_canonical_lf=$veraRestoredToCanonicalLf user_config_preserved=$userConfigPreserved " +
        "user_note_preserved=$userNotePreserved manifest_exists=$manifestExistsAfterForce " +
        "manifest_version_matches=$manifestVersionMatches " +
        "all_receipts_match=$allManagedHashesMatch manifest_dacl_preserved=$manifestDaclPreserved " +
        "manifest_dacl_protected=$manifestDaclRemainsProtected agent_dacl_preserved=$agentDaclPreserved " +
        "hardlink_bytes_preserved=$hardLinkBytesPreservedAfterRepair " +
        "hardlink_dacl_preserved=$hardLinkDaclPreservedAfterRepair verify_exit=$forceVerifyExit`n" +
        "$($forceRepair.Text)`nverify=$forceVerifyOutput"
    Check 'GLOBAL_FORCE_REPAIRS_RECEIPTED_DRIFT_AND_PRESERVES_USER_STATE' (
        $forceRepairStateValid -and $forceVerifySucceeded
    ) $forceRepairEvidence

    # Uninstall removes only manifest-owned resources, keeping unrelated global state.
    [IO.File]::WriteAllText($userNotePath, 'preserve', $utf8)
    $uninstall = Run-Installer $project @('-Scope','global','-Harness','opencode','-Uninstall')
    Check 'GLOBAL_UNINSTALL_ONLY_OWNED_RESOURCES' ($uninstall.Code -eq 0 -and
        -not (Test-Path (Join-Path $openCodeRoot 'agents/kael.md')) -and
        -not (Test-Path $openManifestPath) -and
        (Test-Path $openUserConfig) -and
        (Test-Path (Join-Path $openCodeRoot 'user-note.txt')) -and
        (Snapshot $project) -ceq $projectBeforeGlobalInstall)
    Write-Output 'GLOBAL INSTALLER QUALIFICATION: PASS (isolated fixture roots; no real HOME writes or interactive harness session)'
} catch {
    Write-Output ('EVIDENCE: ' + $_.Exception.Message)
    Write-Output 'GLOBAL INSTALLER QUALIFICATION: FAIL'
    exit 1
} finally {
    if ($null -ne $isolatedEnvironment) { Exit-OlympusInstallerTestEnvironment $isolatedEnvironment }
    $env:PATH = $originalPath
    if ($null -eq $originalOpenCodeRoot) { Remove-Item Env:OLYMPUS_OPENCODE_CONFIG_DIR -ErrorAction SilentlyContinue }
    else { $env:OLYMPUS_OPENCODE_CONFIG_DIR = $originalOpenCodeRoot }
    if ($null -eq $originalFixtureOpenCodeRoot) { Remove-Item Env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT -ErrorAction SilentlyContinue }
    else { $env:OLYMPUS_GLOBAL_FIXTURE_OPENCODE_ROOT = $originalFixtureOpenCodeRoot }
    if ($null -eq $originalOlympusConfigFile) { Remove-Item Env:OLYMPUS_CONFIG_FILE -ErrorAction SilentlyContinue }
    else { $env:OLYMPUS_CONFIG_FILE = $originalOlympusConfigFile }
    if ($run -and (Test-Path -LiteralPath $run)) {
        for ($attempt = 1; $attempt -le 10; $attempt++) {
            try { Remove-Item -LiteralPath $run -Recurse -Force -ErrorAction Stop; break }
            catch {
                if ($attempt -eq 10) { Write-Output "CLEANUP_DEFERRED: $run"; break }
                Start-Sleep -Milliseconds 500
            }
        }
    }
}
