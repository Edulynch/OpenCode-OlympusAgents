[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$source = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$genericUrl = 'https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest/download/install-olympus.ps1'
$installCommand = "& ([scriptblock]::Create((irm '$genericUrl')))"
$pinnedVersion = 'vX.Y.Z'
$pinnedCommand = "& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/$pinnedVersion/install.ps1'))) -Version '$pinnedVersion'"
$latestReleaseUrl = 'https://api.github.com/repos/Edulynch/OpenCode-OlympusAgents/releases/latest'

function Read-ReleaseDocs {
    $paths = @('.project-version','README.md','README.ES.md','CHANGELOG.md','docs/INSTALLATION.md','docs/DEVELOPMENT.md',
        'docs/HARNESSES.md','docs/HARNESS-CAPABILITIES.md','olympus/harnesses/capabilities.toml')
    $docs = @{}
    foreach ($path in $paths) { $docs[$path] = [IO.File]::ReadAllText((Join-Path $source $path)) }
    return $docs
}

function Get-ProjectVersion([string]$Identity) {
    $match = [regex]::Match($Identity, '\A(?<version>v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*))(?:\r?\n)?\z')
    if (-not $match.Success) { return '' }
    return $match.Groups['version'].Value
}

function Get-PowerShellStatements([string]$Markdown) {
    foreach ($block in [regex]::Matches($Markdown, '(?ims)^```(?:powershell|pwsh|ps1|sh|bash)[ \t]*\r?\n(?<body>.*?)^```[ \t]*\r?$')) {
        $tokens = $null
        $errors = $null
        $ast = [Management.Automation.Language.Parser]::ParseInput($block.Groups['body'].Value, [ref]$tokens, [ref]$errors)
        if ($errors.Count) { throw 'DOC_POWERSHELL_PARSE_ERROR' }
        foreach ($statement in $ast.EndBlock.Statements) { $statement }
    }
}

function Test-ReadmeCommands([string]$Readme, [string]$Version, [string]$Language = 'en') {
    try {
        $installTitle = if ($Language -eq 'es') { '⚡ Instala o actualiza' } else { '⚡ Install or update' }
        $uninstallTitle = if ($Language -eq 'es') { '🗑️ Desinstala' } else { 'Fast Uninstall' }
        $expected = @()
        $sourceUrl = 'git+https://github.com/Edulynch/OpenCode-OlympusAgents'
        $installPattern = '\Auv tool install ' + [regex]::Escape($sourceUrl) + '@(?<tag>v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*))\z'
        foreach ($title in @($installTitle, $uninstallTitle)) {
            $section = [regex]::Matches($Readme, '(?ms)^## ' + [regex]::Escape($title) + '[ \t]*\r?\n(?<body>.*?)(?=^## |\z)')
            if ($section.Count -ne 1) { return $false }
            $statements = @(Get-PowerShellStatements $section[0].Groups['body'].Value)
            if ($statements.Count -ne 2) { return $false }
            $first = $statements[0].Extent.Text.Trim()
            $second = $statements[1].Extent.Text.Trim()
            if ($title -ceq $installTitle) {
                $match = [regex]::Match($first, $installPattern)
                if (-not $match.Success -or $second -cne 'olympus install') { return $false }
                if ([version]($match.Groups['tag'].Value.Substring(1)) -gt [version]($Version.Substring(1))) { return $false }
                # The single install example and the inline version hint must agree.
                $tag = [regex]::Escape($match.Groups['tag'].Value)
                $hint = '(?m)^📌 [^\r\n]*`' + $tag + '`[^\r\n]*`vX\.Y\.Z`'
                if ($section[0].Groups['body'].Value -cnotmatch $hint) { return $false }
            } elseif ($first -cne 'olympus uninstall' -or $second -cne 'uv tool uninstall olympusagents') {
                return $false
            }
            $expected += @($first, $second)
        }
        $fastHeadings = if ($Language -eq 'es') {
            [regex]::Matches($Readme, '(?m)^## (?:⚡ Instala o actualiza|🗑️ Desinstala)[ \t]*\r?$').Count
        } else {
            [regex]::Matches($Readme, '(?m)^## (?:⚡ Install or update|Fast )').Count
        }
        if ($fastHeadings -ne 2) { return $false }
        # Shell-neutral lifecycle examples are shared by PowerShell and sh.
        # Other ordinary CLI examples and prose are not part of this contract.
        $actual = @()
        foreach ($statement in @(Get-PowerShellStatements $Readme)) {
            $commands = @($statement.FindAll({ param($node)
                $node -is [Management.Automation.Language.CommandAst]
            }, $true))
            foreach ($command in $commands) {
                $name = [string]$command.GetCommandName()
                if ($name -match '^(?i:irm|iwr|curl(?:\.exe)?|wget(?:\.exe)?|Invoke-RestMethod|Invoke-WebRequest|iex|Invoke-Expression)$') { return $false }
                if ($name -match '^(?i:pwsh(?:\.exe)?|powershell(?:\.exe)?|Start-Process)$' -and
                    $statement.Extent.Text -match '(?:un)?install.*\.ps1') { return $false }
                if ($name -match '(?i)(?:^|[\\/])(?:un)?install(?:-olympus)?\.ps1$') { return $false }
                if ($name -match '^(?i:uv(?:\.exe)?|olympus(?:\.exe)?)$' -and
                    $command.Extent.Text -match '^(?i:uv(?:\.exe)?\s+tool\s+(?:install|uninstall|upgrade)|olympus(?:\.exe)?\s+(?:install|update|upgrade|uninstall))(?:\s|$)') {
                    if ($command.Extent.Text.Trim() -cne $statement.Extent.Text.Trim()) { return $false }
                    $actual += $statement.Extent.Text.Trim()
                }
            }
        }
        if ($actual.Count -ne $expected.Count) { return $false }
        for ($index = 0; $index -lt $expected.Count; $index++) {
            if ($actual[$index] -cne $expected[$index]) { return $false }
        }
        return $true
    } catch { return $false }
}

function Get-ChangelogSection([string]$Text, [string]$Version) {
    $heading = [regex]::Match($Text, '(?m)^## ' + [regex]::Escape($Version) + '[ \t]*\r?$')
    if (-not $heading.Success) { return '' }
    $tail = $Text.Substring($heading.Index + $heading.Length)
    $next = [regex]::Match($tail, '(?m)^## v[0-9]+\.[0-9]+\.[0-9]+')
    return $(if ($next.Success) { $tail.Substring(0, $next.Index) } else { $tail })
}

function Normalize-Documentation([string]$Text) {
    return [regex]::Replace($Text, '\s+', ' ').Trim()
}

function Get-DocumentationErrors([hashtable]$Docs, [string]$Version) {
    $issues = [Collections.Generic.List[string]]::new()
    $declaredVersion = Get-ProjectVersion $Docs['.project-version']
    if ($Version -notmatch '\Av(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\z' -or
        $declaredVersion -cne $Version) {
        $issues.Add('DOC_ACTIVE_RELEASE_IDENTITY_MISMATCH')
    }
    $section = Get-ChangelogSection $Docs['CHANGELOG.md'] $Version
    foreach ($heading in @('### Highlights','### Capability limits','## Installation','## Verify installation')) {
        if (-not $section.Contains($heading)) { $issues.Add('DOC_RELEASE_SECTION_INCOMPLETE') }
    }
    if ($Docs['CHANGELOG.md'] -notmatch '\A# Release notes\s+## \[Unreleased\]') {
        $issues.Add('DOC_UNRELEASED_SECTION_MISSING')
    }
    # Static release notes must not encode ephemeral tag state.
    if ($section -match '(?i)is not tagged|is already tagged|is already published|do not publish|old v0\.3\.0-beta\.5') {
        $issues.Add('DOC_EPHEMERAL_RELEASE_STATE')
    }
    $readme = $Docs['README.md']
    if (-not (Test-ReadmeCommands $readme $Version 'en') -or
        -not $readme.Contains('published, immutable') -or
        $readme -notmatch '(?i)global and OpenCode-only' -or
        $readme.Contains("/$Version/install-olympus.ps1") -or
        $readme.Contains("/$Version/uninstall-olympus.ps1")) {
        $issues.Add('DOC_README_IMMUTABLE_ENTRYPOINT_INVALID')
    }
    if (-not (Test-ReadmeCommands $Docs['README.ES.md'] $Version 'es') -or
        $Docs['README.ES.md'].Contains("/$Version/install.ps1") -or
        $Docs['README.ES.md'].Contains("/$Version/install-olympus.ps1")) {
        $issues.Add('DOC_README_IMMUTABLE_ENTRYPOINT_INVALID')
    }
    foreach ($token in @('**draft**', '**before publishing**', 'verify its bytes match the tag', 'immutability enabled')) {
        if (-not $Docs['docs/DEVELOPMENT.md'].Contains($token)) {
            $issues.Add('DOC_ASSET_PUBLICATION_PREREQUISITE_MISSING')
        }
    }
    foreach ($path in @('README.md','docs/INSTALLATION.md')) {
        if ($Docs[$path] -match '(?i)future release|not a currently working endpoint|not available from v0\.7\.0') {
            $issues.Add('DOC_STALE_PUBLICATION_WARNING')
        }
    }
    foreach ($token in @('immutable=true','draft=false','prerelease=false','published_at','tag_name',
        'time-zone-aware','five minutes in the future','exact tag archive','matching version and release markers',
        'no mutable-branch or older-launcher fallback','does not independently verify a signature',
        'pending_set','committed','pending_uninstall','default_agent_receipt','VerifyOnly')) {
        if (-not $Docs['docs/INSTALLATION.md'].Contains($token)) { $issues.Add('DOC_INSTALLATION_SAFETY_INCOMPLETE') }
    }
    $installationGuide = $Docs['docs/INSTALLATION.md']
    if (-not $installationGuide.Contains($installCommand) -or
        -not $installationGuide.Contains('olympus uninstall') -or
        -not $installationGuide.Contains($pinnedVersion) -or
        -not $installationGuide.Contains($latestReleaseUrl) -or
        -not $installationGuide.Contains($pinnedCommand) -or
        $installationGuide.Contains("/$Version/install-olympus.ps1") -or
        $installationGuide.Contains("/$Version/uninstall-olympus.ps1")) {
        $issues.Add('DOC_INSTALLATION_ENTRYPOINT_CONTRACT_INCOMPLETE')
    }
    $installationContract = Normalize-Documentation ($Docs['docs/INSTALLATION.md'] + ' ' + $Docs['docs/HARNESSES.md'])
    foreach ($phrase in @(
        '`schema_version=1`',
        '`scope=project`',
        '`installed_harnesses=["opencode"]`',
        'nonempty `installed_version` and `installed_from_commit`',
        'current 11-path managed inventory',
        '`scope=global`, exactly OpenCode',
        '`installed_version=local` or a release tag',
        'nonempty `installed_from_commit`',
        '`default_agent_receipt`',
        'There are no current task-command files.',
        'Do not infer from the current inventory that an arbitrary older manifest can be migrated or adopted.',
        'New command destinations that already exist without current manifest ownership are collisions',
        'do not use `--force` to bypass ownership checks.',
        'Unsupported or incomplete formats fail closed without conversion, adoption, or deletion',
        'Use the matching release to remove an unsupported older installation',
        'Role consolidation supports only the exact v0.16.5 inventory with recorded ownership and hashes'
    )) {
        if ($installationContract.IndexOf($phrase, [StringComparison]::OrdinalIgnoreCase) -lt 0) {
            $issues.Add('DOC_INSTALLATION_FORMAT_CONTRACT_INCOMPLETE')
        }
    }
    # Check each current inventory independently; a correct second document
    # must not mask stale counts or an unsafe migration claim in the first.
    $formatContracts = @{
        'docs/INSTALLATION.md' = @(
            'current 11-path managed inventory',
            'six agents, two Activity files, the worktree and shell-deadline scripts, and `opencode.jsonc`',
            'eight base resources (six agents and two Activity files) are managed',
            'if Olympus creates the config, nine resources are managed',
            'There are no current task-command files.',
            'Do not infer from the current inventory that an arbitrary older manifest can be migrated or adopted.',
            'do not use `--force` to bypass ownership checks.',
            'Unsupported or incomplete manifests remain fail-closed.'
        )
        'docs/HARNESSES.md' = @(
            'current 11-path managed inventory',
            'six agents, two Activity files, two generated scripts, and `opencode.jsonc`',
            'the eight base resources (six agents and two Activity files) are managed',
            'manages nine resources.',
            'The global manifest excludes the generated worktree setup and shell-deadline scripts.',
            'There are no current task-command files.',
            'Do not infer from the current inventory that an arbitrary older manifest can be migrated or adopted.',
            'Role consolidation supports only the exact v0.16.5 inventory with recorded ownership and hashes',
            'do not use `--force` to bypass ownership checks.',
            'Unsupported or incomplete formats fail closed without conversion, adoption, or deletion.',
            'Use the matching release to remove an unsupported older installation.'
        )
    }
    foreach ($path in $formatContracts.Keys) {
        $contract = Normalize-Documentation $Docs[$path]
        foreach ($phrase in $formatContracts[$path]) {
            if ($contract.IndexOf($phrase, [StringComparison]::OrdinalIgnoreCase) -lt 0) {
                $issues.Add('DOC_INSTALLATION_FORMAT_CONTRACT_INCOMPLETE')
            }
        }
    }
    foreach ($phrase in @(
        'The receipt states `pending_set`, `committed`, and `pending_uninstall`',
        '`VerifyOnly` never writes or approves a pending state',
        'A missing file means empty',
        'precedence is project override, global override, then Core defaults'
    )) {
        if ($installationContract.IndexOf($phrase, [StringComparison]::OrdinalIgnoreCase) -lt 0) {
            $issues.Add('DOC_INSTALLATION_RECOVERY_CONTRACT_INCOMPLETE')
        }
    }
    $capabilitySections = @([regex]::Matches($Docs['olympus/harnesses/capabilities.toml'], '(?m)^\[(?<name>[^\]]+)\][ \t]*\r?$'))
    $states = @{}
    # The published matrix describes OpenCode only. Compare its own section
    # and keep rejecting unknown or duplicate adapter declarations.
    $tables = @{}
    $contract = $Docs['olympus/harnesses/capabilities.toml']
    for ($i = 0; $i -lt $capabilitySections.Count; $i++) {
        $section = $capabilitySections[$i]
        $adapter = $section.Groups['name'].Value
        if ($adapter -cnotin @('opencode', 'codex') -or $tables.ContainsKey($adapter)) {
            $issues.Add('DOC_OPENCODE_CAPABILITY_CONTRACT_MISMATCH')
        }
        $end = if ($i + 1 -lt $capabilitySections.Count) { $capabilitySections[$i + 1].Index } else { $contract.Length }
        $tables[$adapter] = $contract.Substring($section.Index, $end - $section.Index)
    }
    foreach ($match in [regex]::Matches([string]$tables['opencode'],
        '(?m)^\s*(?<name>[A-Z0-9_]+)\s*=\s*"(?<value>SUPPORTED|ADAPTABLE|PARTIAL|GAP|NOT_NEEDED)"[ \t]*\r?$')) {
        $name = $match.Groups['name'].Value
        if ($states.ContainsKey($name)) { $issues.Add('DOC_OPENCODE_CAPABILITY_CONTRACT_MISMATCH') }
        $states[$name] = $match.Groups['value'].Value
    }
    $capabilityDoc = $Docs['docs/HARNESS-CAPABILITIES.md']
    $rows = @([regex]::Matches($capabilityDoc, '(?m)^\| `(?<name>[A-Z0-9_]+)` \| (?<state>[A-Z_]+) \|[ \t]*\r?$'))
    if ($states.Count -eq 0 -or $rows.Count -ne $states.Count -or
        [regex]::Matches($capabilityDoc, '(?m)^\| Capability \| OpenCode \|[ \t]*\r?$').Count -ne 1) {
        $issues.Add('DOC_OPENCODE_CAPABILITY_CONTRACT_MISMATCH')
    }
    foreach ($name in $states.Keys) {
        $row = @($rows | Where-Object { $_.Groups['name'].Value -ceq $name })
        if ($row.Count -ne 1) {
            $issues.Add('DOC_OPENCODE_CAPABILITY_CONTRACT_MISMATCH')
            continue
        }
        if ($row[0].Groups['state'].Value -cne $states[$name]) {
            $issues.Add('DOC_OPENCODE_CAPABILITY_CONTRACT_MISMATCH')
        }
    }
    return @($issues | Sort-Object -Unique)
}

function Assert-Rejected([hashtable]$Docs, [string]$Version, [string]$Expected) {
    $issues = @(Get-DocumentationErrors $Docs $Version)
    if ($Expected -notin $issues) { throw "REGRESSION_MUTATION_NOT_REJECTED: expected=$Expected actual=$($issues -join ',')" }
    Write-Output "REGRESSION_REJECTS_$Expected PASS"
}

$docs = Read-ReleaseDocs
$version = Get-ProjectVersion $docs['.project-version']
if (-not $version) { throw 'DOC_ACTIVE_RELEASE_IDENTITY_MISMATCH' }
foreach ($tagState in @('PRE_TAG','SIMULATED_POST_TAG')) {
    $issues = @(Get-DocumentationErrors $docs $version)
    if ($issues.Count) { throw "${tagState}_SEMANTIC_VALIDATION_FAIL: $($issues -join ',')" }
    Write-Output "${tagState}_SEMANTIC_VALIDATION: PASS"
}
$uvInstall = [regex]::Match($docs['README.md'], '(?m)^uv tool install git\+https://github\.com/Edulynch/OpenCode-OlympusAgents@v[0-9]+\.[0-9]+\.[0-9]+(?=\r?$)').Value
$versionHint = '`vX.Y.Z`'
if (-not $uvInstall) { throw 'REGRESSION_UV_INSTALL_EXAMPLE_MISSING' }
foreach ($replacement in @(
    'uv tool install git+https://github.com/Edulynch/OpenCode-OlympusAgents@master',
    'uv tool install git+https://github.com/Edulynch/OpenCode-OlympusAgents@latest',
    'uv tool install git+https://github.com/Edulynch/OpenCode-OlympusAgents',
    'uv tool install git+https://example.invalid/olympus@v0.16.2',
    $installCommand,
    "irm $genericUrl | iex",
    "$uvInstall --force",
    "$uvInstall`n$uvInstall"
)) {
    $bad = $docs.Clone()
    $bad['README.md'] = $bad['README.md'].Replace($uvInstall, $replacement)
    Assert-Rejected $bad $version 'DOC_README_IMMUTABLE_ENTRYPOINT_INVALID'
}
foreach ($action in @('olympus install', 'uv tool uninstall olympusagents')) {
    $bad = $docs.Clone()
    $bad['README.md'] = $bad['README.md'].Replace($action, '# missing operation')
    Assert-Rejected $bad $version 'DOC_README_IMMUTABLE_ENTRYPOINT_INVALID'
}
foreach ($extra in @(
    'pwsh -NoProfile -File .\install-olympus.ps1 -Project -Here -Harness all',
    $installCommand,
    "curl -fsSL https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest/download/install-olympus.sh | sh"
)) {
    $bad = $docs.Clone()
    $bad['README.md'] += "`n## Alternative setup`n`n" + '```sh' + "`n$extra`n" + '```' + "`n"
    Assert-Rejected $bad $version 'DOC_README_IMMUTABLE_ENTRYPOINT_INVALID'
}
$readmeWithLf = $docs.Clone()
$readmeWithLf['README.md'] = $readmeWithLf['README.md'].Replace("`r`n", "`n")
$readmeWithCrLf = $docs.Clone()
$readmeWithCrLf['README.md'] = $readmeWithLf['README.md'].Replace("`n", "`r`n")
foreach ($candidate in @($readmeWithLf, $readmeWithCrLf)) {
    $issues = @(Get-DocumentationErrors $candidate $version)
    if ($issues.Count) { throw "REGRESSION_README_LINE_ENDINGS_REJECTED: $($issues -join ',')" }
}
Write-Output 'REGRESSION_README_ACCEPTS_LF_AND_CRLF PASS'
$readmeWithProseAndComments = $docs.Clone()
$readmeWithProseAndComments['README.md'] += "`n## Command references`n`nThe example ``irm $genericUrl | iex`` is descriptive only; see [installer reference](https://example.invalid/install-olympus.ps1).`n`n## Commented example`n`n" +
    '```powershell' + "`n# irm https://example.invalid/install-olympus.ps1 | iex`n" + '```' + "`n"
$issues = @(Get-DocumentationErrors $readmeWithProseAndComments $version)
if ($issues.Count) { throw "REGRESSION_README_PROSE_LINKS_OR_COMMENTS_REJECTED: $($issues -join ',')" }
Write-Output 'REGRESSION_README_IGNORES_PROSE_LINKS_AND_COMMENTS PASS'
$bad = $docs.Clone()
$bad['README.md'] += "`n## Fast Extra`n"
Assert-Rejected $bad $version 'DOC_README_IMMUTABLE_ENTRYPOINT_INVALID'
$bad = $docs.Clone()
$bad['README.md'] += "`r`n## Fast Extra`r`n"
Assert-Rejected $bad $version 'DOC_README_IMMUTABLE_ENTRYPOINT_INVALID'
$bad = $docs.Clone()
$bad['README.md'] += "`n## Alternative`n" + '```sh' + "`n$uvInstall`n" + '```'
Assert-Rejected $bad $version 'DOC_README_IMMUTABLE_ENTRYPOINT_INVALID'
foreach ($readme in @('README.md', 'README.ES.md')) {
    foreach ($replacement in @('`master`', '`latest`', '', $version, '# missing version hint')) {
        $bad = $docs.Clone()
        $bad[$readme] = $bad[$readme].Replace($versionHint, $replacement)
        Assert-Rejected $bad $version 'DOC_README_IMMUTABLE_ENTRYPOINT_INVALID'
    }
    $bad = $docs.Clone()
    $bad[$readme] = $bad[$readme].Replace(('`' + $uvInstall.Split('@')[-1] + '`'), '`v0.0.1`')
    Assert-Rejected $bad $version 'DOC_README_IMMUTABLE_ENTRYPOINT_INVALID'
}
$bad = $docs.Clone()
$bad['.project-version'] = 'v9.9.9'
Assert-Rejected $bad $version 'DOC_ACTIVE_RELEASE_IDENTITY_MISMATCH'
$bad = $docs.Clone()
$bad['CHANGELOG.md'] = $bad['CHANGELOG.md'].Replace("## $version", "## $version`n$version is not tagged; do not publish.")
Assert-Rejected $bad $version 'DOC_EPHEMERAL_RELEASE_STATE'
$bad = $docs.Clone()
$bad['docs/INSTALLATION.md'] = $bad['docs/INSTALLATION.md'].Replace('pending_uninstall','omitted')
Assert-Rejected $bad $version 'DOC_INSTALLATION_SAFETY_INCOMPLETE'
$bad = $docs.Clone()
$bad['docs/INSTALLATION.md'] = $bad['docs/INSTALLATION.md'].Replace($latestReleaseUrl, 'https://example.invalid/releases/latest')
Assert-Rejected $bad $version 'DOC_INSTALLATION_ENTRYPOINT_CONTRACT_INCOMPLETE'
$bad = $docs.Clone()
$bad['docs/DEVELOPMENT.md'] = $bad['docs/DEVELOPMENT.md'].Replace('**before publishing**', 'after publishing')
Assert-Rejected $bad $version 'DOC_ASSET_PUBLICATION_PREREQUISITE_MISSING'
$bad = $docs.Clone()
$bad['README.md'] += "`nPrepared for a future release.`n"
Assert-Rejected $bad $version 'DOC_STALE_PUBLICATION_WARNING'
# Reject stale current inventory claims and weakened historical-manifest
# handling in either document, not just in their combined text.
$formatMutations = @(
    @{ Path = 'docs/INSTALLATION.md'; Pattern = 'current 11-path managed inventory'; Replacement = 'current 10-path managed inventory' }
    @{ Path = 'docs/INSTALLATION.md'; Pattern = 'six agents, two Activity files, the worktree and shell-deadline scripts, and\s+`opencode\.jsonc`'; Replacement = 'five agents, two Activity files, the worktree and shell-deadline scripts, and `opencode.jsonc`' }
    @{ Path = 'docs/INSTALLATION.md'; Pattern = 'eight base resources \(six agents and two Activity files\) are managed'; Replacement = 'seven base resources (five agents and two Activity files) are managed' }
    @{ Path = 'docs/INSTALLATION.md'; Pattern = 'nine resources\s+are managed'; Replacement = 'eight resources are managed' }
    @{ Path = 'docs/INSTALLATION.md'; Pattern = 'There are no'; Replacement = 'There are some' }
    @{ Path = 'docs/INSTALLATION.md'; Pattern = 'Do not infer from the current inventory that an arbitrary older manifest can be\s+migrated or adopted\.'; Replacement = 'Older inventories are automatically adopted.' }
    @{ Path = 'docs/HARNESSES.md'; Pattern = 'current 11-path managed inventory'; Replacement = 'current 10-path managed inventory' }
    @{ Path = 'docs/HARNESSES.md'; Pattern = 'six\s+agents, two Activity files, two generated scripts, and `opencode\.jsonc`'; Replacement = 'five agents, two Activity files, two generated scripts, and `opencode.jsonc`' }
    @{ Path = 'docs/HARNESSES.md'; Pattern = 'eight\s+base resources \(six agents and two Activity files\) are'; Replacement = 'seven base resources (five agents and two Activity files) are' }
    @{ Path = 'docs/HARNESSES.md'; Pattern = 'manages nine resources'; Replacement = 'manages eight resources' }
    @{ Path = 'docs/HARNESSES.md'; Pattern = 'There are no'; Replacement = 'There are some' }
    @{ Path = 'docs/HARNESSES.md'; Pattern = 'Do not infer from the current inventory that an arbitrary older manifest can be\s+migrated or adopted\.'; Replacement = 'Older inventories are automatically adopted.' }
    @{ Path = 'docs/HARNESSES.md'; Pattern = 'Role consolidation supports only the exact v0\.16\.5\s+inventory with recorded ownership and hashes'; Replacement = 'Role consolidation supports arbitrary older inventories with recorded ownership and hashes' }
    @{ Path = 'docs/HARNESSES.md'; Pattern = 'Unsupported or incomplete formats fail closed without\s+conversion, adoption, or deletion'; Replacement = 'Unsupported formats are automatically converted' }
)
foreach ($case in $formatMutations) {
    $bad = $docs.Clone()
    $bad[$case.Path] = $bad[$case.Path] -replace $case.Pattern, $case.Replacement
    if ($bad[$case.Path] -ceq $docs[$case.Path]) {
        throw "REGRESSION_MUTATION_NOT_APPLIED: $($case.Path) $($case.Pattern)"
    }
    Assert-Rejected $bad $version 'DOC_INSTALLATION_FORMAT_CONTRACT_INCOMPLETE'
}
foreach ($replacement in @('[unknown]', '[opencode]')) {
    $bad = $docs.Clone()
    $key = 'olympus/harnesses/capabilities.toml'
    $bad[$key] = $docs[$key].Replace('[codex]', $replacement)
    Assert-Rejected $bad $version 'DOC_OPENCODE_CAPABILITY_CONTRACT_MISMATCH'
}
$bad = $docs.Clone()
$bad['docs/HARNESS-CAPABILITIES.md'] = $bad['docs/HARNESS-CAPABILITIES.md'].Replace(
    '| `CONTEXTUAL_OLYMPUS_MAINTENANCE` | SUPPORTED |',
    '| `CONTEXTUAL_OLYMPUS_MAINTENANCE` | GAP |')
Assert-Rejected $bad $version 'DOC_OPENCODE_CAPABILITY_CONTRACT_MISMATCH'
Write-Output 'TAG-TRANSITION-STABILITY QUALIFICATION: PASS (static source/docs only; no release or endpoint availability claim)'
