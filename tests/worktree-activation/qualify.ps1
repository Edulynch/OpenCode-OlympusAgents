[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if (Get-Variable -Name PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
    $PSNativeCommandUseErrorActionPreference = $false
}

$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$pwsh = Join-Path $PSHOME 'pwsh.exe'
$run = Join-Path ([IO.Path]::GetFullPath([IO.Path]::GetTempPath())) ('opencode\olympus-worktree-activation-' + [guid]::NewGuid().ToString('N'))
$main = Join-Path $run 'main'
$treeRoot = Join-Path $run 'trees'
$first = Join-Path $treeRoot 'checkout-b'
$second = Join-Path $treeRoot 'checkout-c'
$negative = Join-Path $treeRoot 'checkout-negative'
$recovery = Join-Path $treeRoot 'checkout-recovery'
$mockBin = Join-Path $run 'mock-bin'
$originalPath = [Environment]::GetEnvironmentVariable('PATH','Process')
$originalBase = [Environment]::GetEnvironmentVariable('OPENCODE_WORKTREE_BASE','Process')
$originalTarget = [Environment]::GetEnvironmentVariable('OPENCODE_WORKTREE_PATH','Process')
$utf8 = [Text.UTF8Encoding]::new($false)
. (Join-Path $root 'tests/installer-test-environment.ps1')
$isolatedEnvironment = $null
$identityTokens = $null
$identityParseErrors = $null
$identityAst = [Management.Automation.Language.Parser]::ParseFile(
    (Join-Path $root 'install.ps1'), [ref]$identityTokens, [ref]$identityParseErrors
)
if ($identityParseErrors.Count) { throw 'CANONICAL_VERSION_SOURCE_PARSE_FAILED' }
foreach ($name in @('Get-InstallItemOrNull','Get-CanonicalProjectVersion','Get-DeclaredReleaseVersion')) {
    $definition = $identityAst.Find({ param($node)
        $node -is [Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -ceq $name
    }.GetNewClosure(), $true)
    if ($null -eq $definition) { throw "CANONICAL_VERSION_HELPER_MISSING: $name" }
    . ([scriptblock]::Create($definition.Extent.Text))
}
$candidateVersion = Get-DeclaredReleaseVersion $root

function Check([string]$Id, [bool]$Condition, [string]$Evidence = '') {
    if (-not $Condition) {
        if ($Evidence) { throw "$Id FAIL`n$Evidence" }
        throw "$Id FAIL"
    }
    Write-Output "$Id PASS"
}

function Run-Git([string]$Directory, [string[]]$Arguments) {
    $output = @(& git -C $Directory @Arguments 2>&1)
    $code = $LASTEXITCODE
    if ($code -ne 0) { throw "GIT_FIXTURE_FAILED: git $($Arguments -join ' ') in $Directory`n$($output | Out-String)" }
    return $output
}

function Run-Script([string]$Path, [string[]]$Arguments = @()) {
    $output = @(& $pwsh -NoProfile -File $Path @Arguments 2>&1)
    $code = $LASTEXITCODE
    return [pscustomobject]@{ Code=$code; Text=($output | Out-String) }
}

function Sha-File([string]$Path) {
    (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Get-Worktree-Snapshot([string]$Directory) {
    # Include both paths and file bytes: a rejected setup must not create
    # directories, modify the original file, or write a new ownership manifest.
    $prefix = [IO.Path]::GetFullPath($Directory).TrimEnd([char[]]@('\','/')) + [IO.Path]::DirectorySeparatorChar
    $items = @(
        Get-ChildItem -LiteralPath $Directory -Force -Recurse | ForEach-Object {
            $relative = $_.FullName.Substring($prefix.Length).Replace('\', '/')
            if ($_.PSIsContainer) { "DIR|$relative" }
            else { "FILE|$relative|$(Sha-File $_.FullName)" }
        } | Sort-Object
    )
    return ($items -join "`n")
}

function Assert-InstalledManifest([string]$Directory) {
    $manifestPath = Join-Path $Directory '.opencode/orchestrator-install.json'
    if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) { return $false }
    $manifest = [IO.File]::ReadAllText($manifestPath) | ConvertFrom-Json -Depth 100
    if ($manifest.schema_version -ne 1 -or $manifest.scope -cne 'project' -or
        @($manifest.installed_harnesses).Count -ne 1 -or $manifest.installed_harnesses[0] -cne 'opencode' -or
        @($manifest.managed_files).Count -ne 14) { return $false }
    foreach ($entry in @($manifest.managed_files)) {
        $path = Join-Path $Directory ([string]$entry.path -replace '/', [IO.Path]::DirectorySeparatorChar)
        if (-not (Test-Path -LiteralPath $path -PathType Leaf) -or
            (Sha-File $path) -cne ([string]$entry.sha256).ToLowerInvariant()) { return $false }
    }
    return $true
}

function Get-Effective-Agent-Ids([string]$Directory) {
    Push-Location -LiteralPath $Directory
    try {
        $json = (& opencode debug agents 2>&1 | Out-String)
        if ($LASTEXITCODE -ne 0) { throw "OPENCode_AGENT_DISCOVERY_FAILED: $Directory`n$json" }
        return @($json | ConvertFrom-Json -Depth 100 | ForEach-Object { [string]$_.id })
    } finally { Pop-Location }
}

function Invoke-Worktree-Setup([string]$Target) {
    $env:OPENCODE_WORKTREE_BASE = $main
    $env:OPENCODE_WORKTREE_PATH = $Target
    $scriptPath = Join-Path $main '.opencode/scripts/worktree-setup.ps1'
    return Run-Script $scriptPath
}

try {
    if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) {
        throw 'PLATFORM_UNQUALIFIED: OpenCode V2 worktree startup qualification is Windows-only.'
    }
    [IO.Directory]::CreateDirectory($run) | Out-Null
    $isolatedEnvironment = Enter-OlympusInstallerTestEnvironment $run
    [IO.Directory]::CreateDirectory($treeRoot) | Out-Null
    [IO.Directory]::CreateDirectory($mockBin) | Out-Null

    [IO.Directory]::CreateDirectory($main) | Out-Null
    Run-Git $main @('init','--quiet') | Out-Null
    Run-Git $main @('config','user.name','Olympus Worktree Test') | Out-Null
    Run-Git $main @('config','user.email','olympus-worktree-test@example.invalid') | Out-Null
    [IO.File]::WriteAllText((Join-Path $main 'README.md'), "Disposable worktree fixture.`n", $utf8)
    Run-Git $main @('add','README.md') | Out-Null
    Run-Git $main @('commit','--quiet','-m','fixture') | Out-Null

    Copy-Item -LiteralPath (Join-Path $root 'tests/release/fixtures/opencode.ps1') -Destination (Join-Path $mockBin 'opencode.ps1')
    $wrapper = "@echo off`r`n`"$pwsh`" -NoProfile -File `"%~dp0opencode.ps1`" %*`r`nexit /b %ERRORLEVEL%`r`n"
    [IO.File]::WriteAllText((Join-Path $mockBin 'opencode.cmd'), $wrapper, [Text.Encoding]::ASCII)
    $env:PATH = $mockBin + [IO.Path]::PathSeparator + $originalPath

    $baseInstall = Run-Script (Join-Path $root 'scripts/bootstrap.ps1') @(
        '-Target',$main,'-Harness','opencode','-SourceVersion',$candidateVersion
    )
    Check 'MAIN_FIXTURE_BOOTSTRAPPED' ($baseInstall.Code -eq 0 -and $baseInstall.Text -match '(?m)^READY\s*$') $baseInstall.Text
    $sourceManifestPath = Join-Path $main '.opencode/orchestrator-install.json'
    $sourceManifest = Get-Content -LiteralPath $sourceManifestPath -Raw | ConvertFrom-Json
    Check 'INSTALL_MANIFEST_OWNS_EXPECTED_RESOURCES' ($sourceManifest.schema_version -eq 1 -and
        $sourceManifest.scope -ceq 'project' -and @($sourceManifest.installed_harnesses).Count -eq 1 -and
        $sourceManifest.installed_harnesses[0] -ceq 'opencode' -and $sourceManifest.managed_files.Count -eq 14 -and
        -not [string]::IsNullOrWhiteSpace([string]$sourceManifest.installed_version) -and
        -not [string]::IsNullOrWhiteSpace([string]$sourceManifest.installed_from_commit) -and
        $sourceManifest.managed_files.path -contains '.opencode/scripts/worktree-setup.ps1' -and
        $sourceManifest.managed_files.path -contains '.opencode/scripts/olympus-shell-deadline/index.ts')

    Run-Git $main @('worktree','add','--quiet','-b','worktree-activation-b',$first,'HEAD') | Out-Null
    Run-Git $main @('worktree','add','--quiet','-b','worktree-activation-c',$second,'HEAD') | Out-Null
    Check 'LINKED_WORKTREES_USE_GIT_METADATA_FILES' ((Get-Item -LiteralPath (Join-Path $first '.git') -Force).PSIsContainer -eq $false -and
        (Get-Item -LiteralPath (Join-Path $second '.git') -Force).PSIsContainer -eq $false)

    Check 'NEW_WORKTREES_START_WITHOUT_PROJECT_RESOURCES' (-not (Test-Path (Join-Path $first 'opencode.jsonc')) -and
        -not (Test-Path (Join-Path $first '.opencode/agents/kael.md')) -and
        -not (Test-Path (Join-Path $first '.opencode/orchestrator-install.json')) -and
        -not (Test-Path (Join-Path $second 'opencode.jsonc')) -and
        -not (Test-Path (Join-Path $second '.opencode/agents/kael.md')) -and
        -not (Test-Path (Join-Path $second '.opencode/orchestrator-install.json')))
    Check 'NO_PROJECT_AGENTS_MEANS_NO_KAEL_DISCOVERY' (@(Get-Effective-Agent-Ids $first).Count -eq 0)

    $userOwnedFile = Join-Path $first '.opencode/user-owned.md'
    [IO.Directory]::CreateDirectory((Split-Path -Parent $userOwnedFile)) | Out-Null
    [IO.File]::WriteAllText($userOwnedFile, "Preserve this user-owned file.`n", $utf8)
    $userOwnedHash = Sha-File $userOwnedFile
    $setupB = Invoke-Worktree-Setup $first
    Check 'FIRST_WORKTREE_PROVISIONED' ($setupB.Code -eq 0 -and $setupB.Text -match 'OLYMPUS_WORKTREE_SETUP: PASS') $setupB.Text
    Check 'FIRST_WORKTREE_MANIFEST_AND_KAEL_VALID' ((Assert-InstalledManifest $first) -and
        ((Get-Content -LiteralPath (Join-Path $first 'opencode.jsonc') -Raw) -match '"default_agent":\s*"kael"') -and
        ('kael' -in @(Get-Effective-Agent-Ids $first)))
    Check 'FIRST_WORKTREE_USER_FILE_PRESERVED' ((Sha-File $userOwnedFile) -ceq $userOwnedHash)

    [IO.File]::WriteAllText((Join-Path $first 'checkout-only.txt'), 'B', $utf8)
    [IO.File]::WriteAllText((Join-Path $second 'checkout-only.txt'), 'C', $utf8)
    $setupC = Invoke-Worktree-Setup $second
    Check 'SECOND_WORKTREE_PROVISIONED' ($setupC.Code -eq 0 -and $setupC.Text -match 'OLYMPUS_WORKTREE_SETUP: PASS') $setupC.Text
    Check 'SECOND_WORKTREE_MANIFEST_AND_KAEL_VALID' ((Assert-InstalledManifest $second) -and
        ((Get-Content -LiteralPath (Join-Path $second 'opencode.jsonc') -Raw) -match '"default_agent":\s*"kael"') -and
        ('kael' -in @(Get-Effective-Agent-Ids $second)))
    Check 'CHECKOUT_FILES_AND_USER_ASSETS_REMAIN_ISOLATED' ((Get-Content (Join-Path $first 'checkout-only.txt') -Raw) -ceq 'B' -and
        (Get-Content (Join-Path $second 'checkout-only.txt') -Raw) -ceq 'C' -and
        -not (Test-Path (Join-Path $second '.opencode/user-owned.md')))

    $idempotent = Invoke-Worktree-Setup $first
    Check 'REPEATED_PROVISIONING_MAKES_NO_CHANGES' ($idempotent.Code -eq 0 -and $idempotent.Text -match 'created=0') $idempotent.Text

    $missingKael = Join-Path $second '.opencode/agents/kael.md'
    [IO.File]::Delete($missingKael)
    $conflictConfig = Join-Path $second 'opencode.jsonc'
    [IO.File]::WriteAllText($conflictConfig, "{`"user_owned`": true}`n", $utf8)
    $conflictHash = Sha-File $conflictConfig
    $conflict = Invoke-Worktree-Setup $second
    Check 'USER_CONFIG_CONFLICT_BLOCKS_WITHOUT_PARTIAL_COPY' ($conflict.Code -ne 0 -and $conflict.Text -match 'WORKTREE_SETUP_CONFLICT' -and
        -not (Test-Path -LiteralPath $missingKael) -and (Sha-File $conflictConfig) -ceq $conflictHash) $conflict.Text

    $firstAgent = Join-Path $main '.opencode/agents/kael.md'
    $originalAgentBytes = [IO.File]::ReadAllBytes($firstAgent)
    try {
        [IO.File]::AppendAllText($firstAgent, "`n# intentional drift probe`n", $utf8)
        $drift = Invoke-Worktree-Setup $first
        Check 'SOURCE_DRIFT_BLOCKS_SETUP' ($drift.Code -ne 0 -and $drift.Text -match 'WORKTREE_SETUP_SOURCE_DRIFT') $drift.Text
    } finally { [IO.File]::WriteAllBytes($firstAgent, $originalAgentBytes) }


    # Exercise manifest and config negatives against a fresh linked checkout:
    # a failed preflight must not copy even one managed file.
    Run-Git $main @('worktree','add','--quiet','--detach',$negative,'HEAD') | Out-Null
    $negativeMarker = Join-Path $negative 'keep-user-file.txt'
    [IO.File]::WriteAllText($negativeMarker, 'unchanged', $utf8)
    $negativeMarkerHash = Sha-File $negativeMarker
    $originalManifestBytes = [IO.File]::ReadAllBytes($sourceManifestPath)
    $unexpectedSource = Join-Path $main '.opencode/agents/unexpected.md'

    $targetCodexManifest = Join-Path $negative '.codex/orchestrator-install.json'
    [IO.Directory]::CreateDirectory((Split-Path -Parent $targetCodexManifest)) | Out-Null
    [IO.File]::WriteAllText($targetCodexManifest, '{"scope":"project","installed_harnesses":["codex"]}', $utf8)
    $targetCodexBefore = Get-Worktree-Snapshot $negative
    $targetCodexResult = Invoke-Worktree-Setup $negative
    Check 'TARGET_CODEX_MANIFEST_REJECTED_WITHOUT_WRITES' ($targetCodexResult.Code -ne 0 -and
        $targetCodexResult.Text -match 'WORKTREE_SETUP_MANIFEST_INVALID' -and
        (Get-Worktree-Snapshot $negative) -ceq $targetCodexBefore) $targetCodexResult.Text
    [IO.File]::Delete($targetCodexManifest)
    [IO.Directory]::Delete((Split-Path -Parent $targetCodexManifest))

    $sourceCodexManifest = Join-Path $main '.codex/orchestrator-install.json'
    [IO.Directory]::CreateDirectory((Split-Path -Parent $sourceCodexManifest)) | Out-Null
    [IO.File]::WriteAllText($sourceCodexManifest, '{"scope":"project","installed_harnesses":["codex"]}', $utf8)
    $sourceCodexBefore = Get-Worktree-Snapshot $main
    $sourceCodexTargetBefore = Get-Worktree-Snapshot $negative
    $sourceCodexResult = Invoke-Worktree-Setup $negative
    Check 'SOURCE_CODEX_MANIFEST_REJECTED_WITHOUT_WRITES' ($sourceCodexResult.Code -ne 0 -and
        $sourceCodexResult.Text -match 'WORKTREE_SETUP_MANIFEST_INVALID' -and
        (Get-Worktree-Snapshot $main) -ceq $sourceCodexBefore -and
        (Get-Worktree-Snapshot $negative) -ceq $sourceCodexTargetBefore) $sourceCodexResult.Text
    [IO.File]::Delete($sourceCodexManifest)
    [IO.Directory]::Delete((Split-Path -Parent $sourceCodexManifest))

    try {
        # A missing managed agent must fail despite every supplied hash being valid.
        $missingManifest = [Text.Encoding]::UTF8.GetString($originalManifestBytes) | ConvertFrom-Json -Depth 100
        $missingManifest.managed_files = @($missingManifest.managed_files | Where-Object { $_.path -ne '.opencode/agents/kael.md' })
        [IO.File]::WriteAllText($sourceManifestPath, ($missingManifest | ConvertTo-Json -Depth 100), $utf8)
        $missing = Invoke-Worktree-Setup $negative
        Check 'MISSING_MANAGED_RESOURCE_REJECTED_WITHOUT_WRITES' ($missing.Code -ne 0 -and
            $missing.Text -match 'WORKTREE_SETUP_MANIFEST_INVALID' -and
            -not (Test-Path -LiteralPath (Join-Path $negative 'opencode.jsonc')) -and
            -not (Test-Path -LiteralPath (Join-Path $negative '.opencode/orchestrator-install.json')) -and
            (Sha-File $negativeMarker) -ceq $negativeMarkerHash) $missing.Text

        # A real extra source asset with a matching SHA previously passed.
        [IO.File]::WriteAllBytes($unexpectedSource, [IO.File]::ReadAllBytes((Join-Path $main '.opencode/agents/kael.md')))
        $extraManifest = [Text.Encoding]::UTF8.GetString($originalManifestBytes) | ConvertFrom-Json -Depth 100
        $extraManifest.managed_files = @($extraManifest.managed_files) +
            @([pscustomobject]@{ path='.opencode/agents/unexpected.md'; sha256=(Sha-File $unexpectedSource) })
        [IO.File]::WriteAllText($sourceManifestPath, ($extraManifest | ConvertTo-Json -Depth 100), $utf8)
        $extra = Invoke-Worktree-Setup $negative
        Check 'UNEXPECTED_MANAGED_RESOURCE_REJECTED_WITHOUT_WRITES' ($extra.Code -ne 0 -and
            $extra.Text -match 'WORKTREE_SETUP_MANIFEST_INVALID' -and
            -not (Test-Path -LiteralPath (Join-Path $negative 'opencode.jsonc')) -and
            -not (Test-Path -LiteralPath (Join-Path $negative '.opencode/orchestrator-install.json')) -and
            (Sha-File $negativeMarker) -ceq $negativeMarkerHash) $extra.Text
    } finally {
        [IO.File]::WriteAllBytes($sourceManifestPath, $originalManifestBytes)
        if (Test-Path -LiteralPath $unexpectedSource) { [IO.File]::Delete($unexpectedSource) }
    }

    # Match the bootstrap's three conflicting config locations.
    foreach ($alternative in @('opencode.json', '.opencode/opencode.json', '.opencode/opencode.jsonc')) {
        $alternativePath = Join-Path $negative ($alternative -replace '/', [IO.Path]::DirectorySeparatorChar)
        [IO.Directory]::CreateDirectory((Split-Path -Parent $alternativePath)) | Out-Null
        [IO.File]::WriteAllText($alternativePath, "{`"user_owned`": true}`n", $utf8)
        try {
            $blocked = Invoke-Worktree-Setup $negative
            $label = 'ALTERNATE_CONFIG_' + ($alternative -replace '[^a-zA-Z0-9]', '_')
            Check ($label + '_REJECTED_WITHOUT_WRITES') ($blocked.Code -ne 0 -and
                $blocked.Text -match 'WORKTREE_SETUP_CONFLICT' -and
                -not (Test-Path -LiteralPath (Join-Path $negative 'opencode.jsonc')) -and
                -not (Test-Path -LiteralPath (Join-Path $negative '.opencode/orchestrator-install.json')) -and
                (Sha-File $negativeMarker) -ceq $negativeMarkerHash) $blocked.Text
        } finally {
            if (Test-Path -LiteralPath $alternativePath) { [IO.File]::Delete($alternativePath) }
        }
    }

    # A byte-identical preexisting resource without an ownership manifest is
    # still a user file. Both untracked and Git-tracked variants must be safe.
    $unownedFile = Join-Path $negative 'opencode.jsonc'
    [IO.File]::WriteAllBytes($unownedFile, [IO.File]::ReadAllBytes((Join-Path $main 'opencode.jsonc')))
    $unownedSnapshot = Get-Worktree-Snapshot $negative
    $unownedResult = Invoke-Worktree-Setup $negative
    Check 'PREEXISTING_USER_CONFIG_REJECTED_WITHOUT_WRITES' ($unownedResult.Code -ne 0 -and
        $unownedResult.Text -match 'WORKTREE_SETUP_CONFLICT' -and
        (Get-Worktree-Snapshot $negative) -ceq $unownedSnapshot -and
        -not (Test-Path -LiteralPath (Join-Path $negative '.opencode/orchestrator-install.json'))) $unownedResult.Text

    # Commit only inside the disposable detached worktree to prove the helper
    # refuses ownership of an identical file already tracked by Git.
    Run-Git $negative @('add','--force','--','opencode.jsonc') | Out-Null
    Run-Git $negative @('commit','--quiet','-m','fixture: tracked user configuration') | Out-Null
    $trackedSnapshot = Get-Worktree-Snapshot $negative
    $trackedResult = Invoke-Worktree-Setup $negative
    $trackedFile = (Run-Git $negative @('ls-files','--','opencode.jsonc') | Out-String).Trim()
    Check 'GIT_TRACKED_USER_CONFIG_REJECTED_WITHOUT_WRITES' ($trackedResult.Code -ne 0 -and
        $trackedResult.Text -match 'WORKTREE_SETUP_CONFLICT' -and
        $trackedFile -ceq 'opencode.jsonc' -and
        (Get-Worktree-Snapshot $negative) -ceq $trackedSnapshot -and
        -not (Test-Path -LiteralPath (Join-Path $negative '.opencode/orchestrator-install.json'))) $trackedResult.Text

    # The final positive fixture must again contain no user-owned destination.
    Run-Git $negative @('rm','--quiet','--force','--','opencode.jsonc') | Out-Null

    $negativeValid = Invoke-Worktree-Setup $negative
    Check 'VALID_WORKTREE_PROVISIONED_AFTER_REJECTED_PROBES' ($negativeValid.Code -eq 0 -and
        (Assert-InstalledManifest $negative) -and (Sha-File $negativeMarker) -ceq $negativeMarkerHash) $negativeValid.Text

    # Run the scoped source candidate in an isolated fixture, injecting a
    # one-shot interruption after its first payload write.
    Run-Git $main @('worktree','add','--quiet','--detach',$recovery,'HEAD') | Out-Null
    $sourceSetupPath = Join-Path $main '.opencode/scripts/worktree-setup.ps1'
    $candidateSetup = [IO.File]::ReadAllText((Join-Path $root 'olympus/harnesses/opencode/worktree-setup.ps1'))
    $faultAnchor = '        Write-New-File $destination $write.Bytes'
    if ($candidateSetup.Split(@($faultAnchor), [StringSplitOptions]::None).Count -ne 2) {
        throw 'RECOVERY_FIXTURE_INSTRUMENTATION_ANCHOR_MISSING'
    }
    $interruptMarker = Join-Path (Split-Path -Parent $sourceSetupPath) '.worktree-activation-interrupt-once'
    $faultInjection = @'
        if (Test-Path -LiteralPath (Join-Path $PSScriptRoot '.worktree-activation-interrupt-once') -PathType Leaf) {
            [IO.File]::Delete((Join-Path $PSScriptRoot '.worktree-activation-interrupt-once'))
            Fail 'WORKTREE_SETUP_TEST_INTERRUPTED' 'Injected interruption after one managed payload.'
        }
'@.TrimEnd()
    $instrumentedSetup = $candidateSetup.Replace(
        $faultAnchor,
        $faultAnchor + [Environment]::NewLine + $faultInjection
    )
    [IO.File]::WriteAllText($sourceSetupPath, $instrumentedSetup, $utf8)
    $sourceManifest = [IO.File]::ReadAllText($sourceManifestPath) | ConvertFrom-Json -Depth 100
    $setupEntry = @($sourceManifest.managed_files | Where-Object { $_.path -ceq '.opencode/scripts/worktree-setup.ps1' })
    if ($setupEntry.Count -ne 1) { throw 'RECOVERY_FIXTURE_SETUP_ENTRY_MISSING' }
    $setupEntry[0].sha256 = Sha-File $sourceSetupPath
    [IO.File]::WriteAllText($sourceManifestPath, ($sourceManifest | ConvertTo-Json -Depth 100), $utf8)
    $sourceSetupHash = Sha-File $sourceSetupPath
    $sourceManifestHash = Sha-File $sourceManifestPath

    $recoveryUserFile = Join-Path $recovery '.opencode/user-owned.md'
    [IO.Directory]::CreateDirectory((Split-Path -Parent $recoveryUserFile)) | Out-Null
    [IO.File]::WriteAllText($recoveryUserFile, "Keep this user-owned file.`n", $utf8)
    $recoveryUserHash = Sha-File $recoveryUserFile
    [IO.File]::WriteAllText($interruptMarker, 'interrupt once', $utf8)
    $interrupted = Invoke-Worktree-Setup $recovery
    $recoveryManifestPath = Join-Path $recovery '.opencode/orchestrator-install.json'
    $recoveryPayloadPaths = @($sourceManifest.managed_files | ForEach-Object {
        Join-Path $recovery ($_.path -replace '/', [IO.Path]::DirectorySeparatorChar)
    })
    $presentAfterInterruption = @($recoveryPayloadPaths | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf })
    $missingAfterInterruption = @($recoveryPayloadPaths | Where-Object { -not (Test-Path -LiteralPath $_ -PathType Leaf) })
    $presentCopiesValid = $true
    foreach ($entry in @($sourceManifest.managed_files)) {
        $path = Join-Path $recovery ($entry.path -replace '/', [IO.Path]::DirectorySeparatorChar)
        if ((Test-Path -LiteralPath $path -PathType Leaf) -and (Sha-File $path) -cne ([string]$entry.sha256).ToLowerInvariant()) {
            $presentCopiesValid = $false
        }
    }
    Check 'INTERRUPTION_LEAVES_EXACT_MANIFEST_AND_PARTIAL_COPY' ($interrupted.Code -ne 0 -and
        $interrupted.Text -match 'WORKTREE_SETUP_TEST_INTERRUPTED' -and
        -not (Test-Path -LiteralPath $interruptMarker) -and
        (Test-Path -LiteralPath $recoveryManifestPath -PathType Leaf) -and
        (Sha-File $recoveryManifestPath) -ceq $sourceManifestHash -and
        $presentAfterInterruption.Count -ge 1 -and $missingAfterInterruption.Count -ge 1 -and
        $presentCopiesValid -and (Sha-File $recoveryUserFile) -ceq $recoveryUserHash) $interrupted.Text

    $retry = Invoke-Worktree-Setup $recovery
    Check 'INTERRUPTED_SETUP_RESUMES_ONLY_MISSING_FILES' ($retry.Code -eq 0 -and
        $retry.Text -match "created=$($missingAfterInterruption.Count)" -and
        (Assert-InstalledManifest $recovery) -and
        (Sha-File $recoveryManifestPath) -ceq $sourceManifestHash -and
        (Sha-File $sourceSetupPath) -ceq $sourceSetupHash -and
        (Sha-File $sourceManifestPath) -ceq $sourceManifestHash -and
        (Sha-File $recoveryUserFile) -ceq $recoveryUserHash) $retry.Text
    $recoveryIdempotent = Invoke-Worktree-Setup $recovery
    Check 'RECOVERY_RETRY_IS_IDEMPOTENT' ($recoveryIdempotent.Code -eq 0 -and
        $recoveryIdempotent.Text -match 'created=0') $recoveryIdempotent.Text

    Write-Output 'WORKTREE PROVISIONING SAFEGUARDS: PASS (isolated linked worktrees; mock OpenCode CLI; no live provider request)'
} catch {
    Write-Output ('EVIDENCE: ' + $_.Exception.Message)
    Write-Output 'WORKTREE PROVISIONING SAFEGUARDS: FAIL'
    exit 1
} finally {
    [Environment]::SetEnvironmentVariable('PATH',$originalPath,'Process')
    if ($null -eq $originalBase) { Remove-Item Env:OPENCODE_WORKTREE_BASE -ErrorAction SilentlyContinue }
    else { [Environment]::SetEnvironmentVariable('OPENCODE_WORKTREE_BASE',$originalBase,'Process') }
    if ($null -eq $originalTarget) { Remove-Item Env:OPENCODE_WORKTREE_PATH -ErrorAction SilentlyContinue }
    else { [Environment]::SetEnvironmentVariable('OPENCODE_WORKTREE_PATH',$originalTarget,'Process') }
    if ($run -and (Test-Path -LiteralPath $run)) {
        if (Test-Path -LiteralPath $main -PathType Container) {
            foreach ($tree in @($recovery, $negative, $second, $first)) {
                if (Test-Path -LiteralPath $tree -PathType Container) {
                    & git -C $main worktree remove --force $tree 2>$null | Out-Null
                }
            }
        }
        Remove-Item -LiteralPath $run -Recurse -Force -ErrorAction SilentlyContinue
    }
    if ($null -ne $isolatedEnvironment) { Exit-OlympusInstallerTestEnvironment $isolatedEnvironment }
}
