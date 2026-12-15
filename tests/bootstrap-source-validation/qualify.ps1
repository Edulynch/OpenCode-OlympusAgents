[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$repoRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$approvedTempRoot = Join-Path ([IO.Path]::GetFullPath([IO.Path]::GetTempPath())) 'opencode'
$runRoot = Join-Path $approvedTempRoot ('bootstrap-source-validation-' + [guid]::NewGuid().ToString('N'))
$originalPath = [Environment]::GetEnvironmentVariable('PATH','Process')
$originalOlympusConfig = [Environment]::GetEnvironmentVariable('OLYMPUS_CONFIG_FILE','Process')
$originalOlympusPython = [Environment]::GetEnvironmentVariable('OLYMPUS_PYTHON','Process')
$originalRetiredAgentIds = [Environment]::GetEnvironmentVariable('OLYMPUS_TEST_RETIRED_AGENT_IDS','Process')
$utf8 = [Text.UTF8Encoding]::new($false)
$createdRunRoot = $false

function Assert-Condition([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
}

function New-SourceFixture([string]$Name) {
    $source = Join-Path $runRoot $Name
    [IO.Directory]::CreateDirectory($source) | Out-Null
    $trackedOpenCodeFiles = @(& git -C $repoRoot ls-files -- '.opencode')
    if ($LASTEXITCODE -ne 0) { throw 'Unable to list tracked OpenCode fixture files.' }
    $agentSources = @($trackedOpenCodeFiles | Where-Object { $_ -match '^\.opencode/agents/[^/]+\.md$' })
    $requiredGeneratedSources = @(
        '.opencode/plugins/olympus-activity/activity.ts',
        '.opencode/plugins/olympus-activity/tui.tsx',
        '.opencode/scripts/olympus-shell-deadline/index.ts',
        '.opencode/scripts/worktree-setup.ps1'
    )
    if ($agentSources.Count -ne 6 -or
        @($requiredGeneratedSources | Where-Object {
            -not (Test-Path -LiteralPath (Join-Path $repoRoot $_) -PathType Leaf)
        }).Count -ne 0) {
        throw 'Current OpenCode source fixture does not contain the 11-resource project inventory.'
    }
    $trackedOpenCodeFiles = @($trackedOpenCodeFiles) + @(
        $requiredGeneratedSources | Where-Object { $_ -notin $trackedOpenCodeFiles }
    )
    foreach ($relative in $trackedOpenCodeFiles) {
        $sourcePath = Join-Path $repoRoot $relative
        if (-not (Test-Path -LiteralPath $sourcePath -PathType Leaf)) {
            throw "Tracked OpenCode fixture file is missing: $relative"
        }
        $destinationPath = Join-Path $source $relative
        [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($destinationPath)) | Out-Null
        Copy-Item -LiteralPath $sourcePath -Destination $destinationPath
    }
    $commands = Join-Path $source '.opencode/commands'
    [IO.Directory]::CreateDirectory($commands) | Out-Null
    [IO.File]::WriteAllText((Join-Path $commands 'speckit.foreign.md'),
        "# Foreign command fixture`nDeterministic unmanaged content.`n", $utf8)
    Copy-Item -LiteralPath (Join-Path $repoRoot 'opencode.jsonc') -Destination $source
    $scripts = Join-Path $source 'scripts'
    [IO.Directory]::CreateDirectory($scripts) | Out-Null
    Copy-Item -LiteralPath (Join-Path $repoRoot 'scripts/bootstrap.ps1') -Destination $scripts
    Copy-Item -LiteralPath (Join-Path $repoRoot 'scripts/target-writer-lock.ps1') -Destination $scripts
    Copy-Item -LiteralPath (Join-Path $repoRoot 'scripts/retired-preferences.ps1') -Destination $scripts
    Copy-Item -LiteralPath (Join-Path $repoRoot 'scripts/model-catalog.ps1') -Destination $scripts
    $core = Join-Path $source 'olympus/core'
    [IO.Directory]::CreateDirectory($core) | Out-Null
    Copy-Item -LiteralPath (Join-Path $repoRoot 'olympus/core') -Destination (Split-Path -Parent $core) -Recurse -Force
    foreach ($directory in @('roles','policies','harnesses')) {
        Copy-Item -LiteralPath (Join-Path $repoRoot "olympus/$directory") -Destination (Split-Path -Parent $core) -Recurse
    }
    Copy-Item -LiteralPath (Join-Path $repoRoot 'scripts/render_harnesses.py') -Destination $scripts
    return $source
}

function New-Target([string]$Name) {
    $target = Join-Path $runRoot $Name
    [IO.Directory]::CreateDirectory($target) | Out-Null
    [IO.File]::WriteAllText((Join-Path $target 'README.md'), "source-validation fixture`n", $utf8)
    & git -C $target init --quiet
    if ($LASTEXITCODE -ne 0) { throw 'Fixture Git init failed.' }
    & git -C $target -c user.name=Qualification -c user.email=qualification@example.invalid add -- README.md
    if ($LASTEXITCODE -ne 0) { throw 'Fixture Git add failed.' }
    & git -C $target -c user.name=Qualification -c user.email=qualification@example.invalid commit --quiet -m fixture
    if ($LASTEXITCODE -ne 0) { throw 'Fixture Git commit failed.' }
    return $target
}

function Get-SpecKitHashes([string]$Source) {
    $commands = Join-Path $Source '.opencode/commands'
    $files = @(Get-ChildItem -LiteralPath $commands -Filter 'speckit.*.md' -File -Force | Sort-Object FullName)
    Assert-Condition ($files.Count -gt 0) 'SpecKit fixture commands are absent.'
    $hashes = [ordered]@{}
    foreach ($file in $files) {
        $text = [IO.File]::ReadAllText($file.FullName)
        Assert-Condition ($text -notmatch 'GENERATED BY scripts/render_harnesses\.py') ('SpecKit fixture unexpectedly has the managed marker: ' + $file.Name)
        $relative = $file.FullName.Substring($Source.Length + 1).Replace('\', '/')
        $hashes[$relative] = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash
    }
    return $hashes
}

function Assert-SpecKitUnchanged([string]$Source, $Expected) {
    foreach ($relative in $Expected.Keys) {
        $path = Join-Path $Source ($relative -replace '/', [IO.Path]::DirectorySeparatorChar)
        Assert-Condition (Test-Path -LiteralPath $path -PathType Leaf) ('Unmanaged SpecKit file disappeared: ' + $relative)
        Assert-Condition ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ceq $Expected[$relative]) ('Unmanaged SpecKit file changed: ' + $relative)
    }
}

function Invoke-Bootstrap([string]$Source, [string]$Target, [switch]$DryRun) {
    $pwsh = Join-Path $PSHOME 'pwsh.exe'
    $bootstrap = Join-Path $Source 'scripts/bootstrap.ps1'
    $arguments = @('-NoProfile', '-File', $bootstrap, '-Target', $Target)
    if ($DryRun) { $arguments += '-DryRun' }
    $output = @(& $pwsh @arguments 2>&1)
    [pscustomobject]@{ ExitCode=[int]$LASTEXITCODE; Text=($output | Out-String) }
}

try {
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw 'Git is unavailable.' }
    if (-not (Test-Path -LiteralPath $approvedTempRoot -PathType Container)) { throw 'Approved opencode temporary directory is unavailable.' }
    [IO.Directory]::CreateDirectory($runRoot) | Out-Null
    $createdRunRoot = $true
    $env:OLYMPUS_CONFIG_FILE = Join-Path $runRoot 'isolated-user-config.json'

    $mockBin = Join-Path $runRoot 'mock-bin'
    [IO.Directory]::CreateDirectory($mockBin) | Out-Null
    $mockOpenCode = Join-Path $mockBin 'opencode.ps1'
    Copy-Item -LiteralPath (Join-Path $repoRoot 'tests/release/fixtures/opencode.ps1') -Destination $mockOpenCode
    $mockOpenCodeText = [IO.File]::ReadAllText($mockOpenCode)
    $mockOpenCodeAnchor = '    ConvertTo-Json -InputObject @($agents) -Depth 10 -Compress'
    if (($mockOpenCodeText.Split(@($mockOpenCodeAnchor), [StringSplitOptions]::None).Count - 1) -ne 1) {
        throw 'RETIRED_AGENT_RUNTIME_FIXTURE_ANCHOR_INVALID'
    }
    $mockOpenCodeText = $mockOpenCodeText.Replace($mockOpenCodeAnchor, @'
    if ($env:OLYMPUS_TEST_RETIRED_AGENT_IDS) {
        $agents += @($env:OLYMPUS_TEST_RETIRED_AGENT_IDS -split ',') |
            ForEach-Object { [pscustomobject]@{ id=$_ } }
    }
    ConvertTo-Json -InputObject @($agents) -Depth 10 -Compress
'@)
    [IO.File]::WriteAllText($mockOpenCode, $mockOpenCodeText, $utf8)
    $pwsh = Join-Path $PSHOME 'pwsh.exe'
    $wrapper = "@echo off`r`n`"$pwsh`" -NoProfile -File `"%~dp0opencode.ps1`" %*`r`nexit /b %ERRORLEVEL%`r`n"
    [IO.File]::WriteAllText((Join-Path $mockBin 'opencode.cmd'), $wrapper, [Text.Encoding]::ASCII)
    $python = Get-Command 'python.exe' -CommandType Application -ErrorAction SilentlyContinue
    if ($null -eq $python) { $python = Get-Command 'python' -CommandType Application -ErrorAction SilentlyContinue }
    if ($null -eq $python) { throw 'Python is unavailable for isolated bootstrap preference validation.' }
    $env:OLYMPUS_PYTHON = $python.Source
    $windowsApps = Join-Path $env:LOCALAPPDATA 'Microsoft/WindowsApps'
    $pathParts = @($originalPath -split [regex]::Escape([IO.Path]::PathSeparator) | Where-Object {
        $_ -and $_.Trim('"') -ine $windowsApps -and $_.Trim('"') -ine $PSHOME
    })
    $env:PATH = (@($mockBin,$PSHOME) + $pathParts) -join [IO.Path]::PathSeparator

    $validSource = New-SourceFixture 'valid-source'
    $foreignHashes = Get-SpecKitHashes $validSource
    $validTarget = New-Target 'valid-target'
    $valid = Invoke-Bootstrap $validSource $validTarget -DryRun
    Assert-Condition ($valid.ExitCode -eq 0 -and $valid.Text -match '(?m)^DRY_RUN_READY\s*$') ('Unmanaged SpecKit commands were rejected: ' + $valid.Text)
    Assert-SpecKitUnchanged $validSource $foreignHashes
    $validTargetStatus = (& git -C $validTarget status --porcelain --untracked-files=all | Out-String).Trim()
    Assert-Condition (-not $validTargetStatus) ('Dry run changed the fixture target: ' + $validTargetStatus)
    Write-Output 'BOOTSTRAP_FOREIGN_SPECKIT: PASS (accepted as unmanaged; hashes unchanged)'

    $invalidSource = New-SourceFixture 'invalid-managed-source'
    $invalidTarget = New-Target 'invalid-target'
    $managedPath = Join-Path $invalidSource '.opencode/agents/vera.md'
    $managedText = [IO.File]::ReadAllText($managedPath)
    $damaged = $managedText.Replace('GENERATED BY scripts/render_harnesses.py', 'INVALIDATED BY focused regression')
    Assert-Condition ($damaged -cne $managedText) 'Regression could not locate the managed generated marker.'
    [IO.File]::WriteAllText($managedPath, $damaged, $utf8)
    $invalid = Invoke-Bootstrap $invalidSource $invalidTarget -DryRun
    Assert-Condition ($invalid.ExitCode -ne 0 -and $invalid.Text -match 'SOURCE_INVALID') ('Invalid managed generated source was not rejected: ' + $invalid.Text)
    $invalidTargetStatus = (& git -C $invalidTarget status --porcelain --untracked-files=all | Out-String).Trim()
    Assert-Condition (-not $invalidTargetStatus) ('Rejected-source dry run changed the fixture target: ' + $invalidTargetStatus)
    Write-Output 'BOOTSTRAP_INVALID_MANAGED_SOURCE: PASS (SOURCE_INVALID; target unchanged)'

    $preferenceTarget = New-Target 'global-preferences-target'
    $globalConfigPath = $env:OLYMPUS_CONFIG_FILE
    $projectPreferenceFile = Join-Path $preferenceTarget '.opencode/olympus-config.json'
    [IO.Directory]::CreateDirectory((Split-Path -Parent $projectPreferenceFile)) | Out-Null
    $retiredProjectPreference = '{"schema_version":1,"overrides":{"orin":{"effort":"max"}}}'
    [IO.File]::WriteAllText($projectPreferenceFile, $retiredProjectPreference, $utf8)
    [IO.File]::WriteAllText($globalConfigPath,
        '{"schema_version":1,"overrides":{"argus":{"effort":"high"},"kael":{"model":"openai/gpt-6-luna","effort":"max"}},"orchestration":{"max_children":1}}', $utf8)
    $preferred = Invoke-Bootstrap $validSource $preferenceTarget
    Assert-Condition ($preferred.ExitCode -eq 0 -and $preferred.Text -match '(?m)^READY\s*$') ('Valid global preferences were rejected: ' + $preferred.Text)
    $manifest = [IO.File]::ReadAllText((Join-Path $preferenceTarget '.opencode/orchestrator-install.json')) | ConvertFrom-Json
    foreach ($role in @('kael','atlas')) {
        $relative = ".opencode/agents/$role.md"
        $installed = Join-Path $preferenceTarget $relative
        $text = [IO.File]::ReadAllText($installed)
        if ($role -eq 'kael') {
            Assert-Condition ($text -match 'MAX_ACTIVE_CHILDREN = 1\b') 'Global max_children did not reach project Kael.'
            Assert-Condition ($text -match '(?m)^model:\s*"openai/gpt-6-luna#max"\s*$') 'Global Kael model override was not applied.'
        }
        $entry = @($manifest.managed_files | Where-Object path -ceq $relative)
        Assert-Condition ($entry.Count -eq 1 -and $entry[0].sha256 -ieq (Get-FileHash -LiteralPath $installed).Hash) "Manifest does not identify the installed $role bytes."
    }
    Assert-Condition ([IO.File]::ReadAllText($projectPreferenceFile) -ceq $retiredProjectPreference -and
        -not (Test-Path -LiteralPath (Join-Path $preferenceTarget '.opencode/agents/orin.md')) -and
        -not (Test-Path -LiteralPath (Join-Path $preferenceTarget '.opencode/agents/argus.md'))) 'Retired preferences did not remain inactive and unchanged.'
    Write-Output 'BOOTSTRAP_GLOBAL_PREFERENCES: PASS (Kael model override and orchestration preference)'

    # Exercise both project override rendering and installed-agent validation
    # against the same custom IDs in the existing deterministic OpenCode fixture.
    [IO.File]::WriteAllText($globalConfigPath,
        '{"schema_version":1,"overrides":{"kael":{"model":"fixture/warning-shared","effort":"high"},"atlas":{"model":"fixture/warning-shared","effort":"max"},"talos":{"model":"fixture/warning-distinct","effort":"high"}}}', $utf8)
    $warningTarget = New-Target 'catalog-warning-project'
    $warnings = Invoke-Bootstrap $validSource $warningTarget
    Assert-Condition ($warnings.ExitCode -eq 0 -and $warnings.Text -match '(?m)^READY\s*$' -and
        [regex]::Matches($warnings.Text, 'The local Models\.dev catalog does not list fixture/warning-shared;').Count -eq 1 -and
        [regex]::Matches($warnings.Text, 'The local Models\.dev catalog does not list fixture/warning-distinct;').Count -eq 1) ('Unexpected catalog warnings: ' + $warnings.Text)
    Write-Output 'BOOTSTRAP_CATALOG_WARNINGS_ONCE: PASS'

    $retiredAgentTarget = New-Target 'retired-runtime-agents-target'
    $env:OLYMPUS_TEST_RETIRED_AGENT_IDS = 'helios,nox,thales'
    $retiredAgentValidation = Invoke-Bootstrap $validSource $retiredAgentTarget
    $env:OLYMPUS_TEST_RETIRED_AGENT_IDS = $originalRetiredAgentIds
    Assert-Condition ($retiredAgentValidation.ExitCode -eq 0 -and
        $retiredAgentValidation.Text -match '(?m)^READY\s*$' -and
        $retiredAgentValidation.Text -match 'OLYMPUS_RUNTIME_VALIDATION_WARNING') (
        'Retired runtime agents were not reported: ' + $retiredAgentValidation.Text
    )
    Write-Output 'BOOTSTRAP_RETIRED_RUNTIME_AGENTS: PASS (effective retired roster)'

    $invalidGlobalConfigs = @(
        '{"schema_version":1,"overrides":{},"orchestration":{"max_children":0}}',
        '{"schema_version":1,"overrides":{},"orchestration":{"max_children":1.5}}',
        '{"schema_version":1,"overrides":{},"orchestration":true}',
        '{"schema_version":1,"overrides":{},"orchestration":{"max_children":1,"extra":true}}',
        '{"schema_version":1,"overrides":{},"orchestration":{"Max_children":1}}',
        '{"schema_version":1,"overrides":{},"unexpected":true}',
        '{"schema_version":1,"overrides":{"argus":{"effort":"?"}}}',
        '{"schema_version":1,"overrides":{"unknown-role":{"effort":"high"}}}'
    )
    for ($index = 0; $index -lt $invalidGlobalConfigs.Count; $index++) {
        [IO.File]::WriteAllText($globalConfigPath, $invalidGlobalConfigs[$index], $utf8)
        $invalidPreferenceTarget = New-Target "invalid-global-preferences-$index"
        $invalidPreference = Invoke-Bootstrap $validSource $invalidPreferenceTarget -DryRun
        Assert-Condition ($invalidPreference.ExitCode -ne 0 -and $invalidPreference.Text -match 'USER_CONFIG_INVALID') ('Malformed or unsupported global preferences were accepted: ' + $invalidPreference.Text)
        Assert-Condition (-not (Test-Path -LiteralPath (Join-Path $invalidPreferenceTarget '.olympus-cli-edit.lock'))) 'Rejected preference preflight created a lock.'
    }
    Write-Output 'BOOTSTRAP_INVALID_GLOBAL_PREFERENCES: PASS (range, extra fields, and case mismatches rejected)'

    Remove-Item -LiteralPath $globalConfigPath -Force
    $projectPreferenceTarget = New-Target 'project-global-preference-rejected'
    $projectConfigDirectory = Join-Path $projectPreferenceTarget '.opencode'
    [IO.Directory]::CreateDirectory($projectConfigDirectory) | Out-Null
    [IO.File]::WriteAllText((Join-Path $projectConfigDirectory 'olympus-config.json'),
        '{"schema_version":1,"overrides":{},"orchestration":{"max_children":1}}', $utf8)
    $projectPreference = Invoke-Bootstrap $validSource $projectPreferenceTarget -DryRun
    Assert-Condition ($projectPreference.ExitCode -ne 0 -and $projectPreference.Text -match 'USER_CONFIG_INVALID') ('Project-level global orchestration was accepted: ' + $projectPreference.Text)
    Write-Output 'BOOTSTRAP_PROJECT_ORCHESTRATION_REJECTED: PASS (project config remains strict)'
    Write-Output 'BOOTSTRAP SOURCE VALIDATION QUALIFICATION: PASS'
    exit 0
} catch {
    Write-Output ('BOOTSTRAP SOURCE VALIDATION QUALIFICATION: FAIL (' + $_.Exception.Message + ')')
    exit 1
} finally {
    [Environment]::SetEnvironmentVariable('PATH',$originalPath,'Process')
    [Environment]::SetEnvironmentVariable('OLYMPUS_CONFIG_FILE',$originalOlympusConfig,'Process')
    [Environment]::SetEnvironmentVariable('OLYMPUS_PYTHON',$originalOlympusPython,'Process')
    [Environment]::SetEnvironmentVariable('OLYMPUS_TEST_RETIRED_AGENT_IDS',$originalRetiredAgentIds,'Process')
    if ($createdRunRoot -and (Test-Path -LiteralPath $runRoot)) {
        Remove-Item -LiteralPath $runRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}
