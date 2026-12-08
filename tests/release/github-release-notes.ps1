[CmdletBinding()]
param(
    [string]$Version = '',
    # Contract fixture input is used by release qualification; normal gate use
    # omits it and inspects the published GitHub Release body with gh.
    [string]$ReleaseBody
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Assert-ReleaseNotes([string]$Body, [string]$Tag) {
    $escapedTag = [regex]::Escape($Tag)
    $unpublishable = '(?i)\b(?:future|upcoming|planned|pending|not\s+(?:yet\s+)?(?:tagged|publishable|published|released)|(?:do|must)\s+not\s+(?:tag|publish|release)|not\s+publishable|awaiting\s+(?:a\s+)?(?:tag|release))\b'
    $tagAbsent = '(?i)\b(?:not\s+(?:yet\s+)?tagged|tag\s+(?:is\s+)?(?:absent|pending)|not\s+(?:yet\s+)?published|not\s+(?:yet\s+)?released|no\s+GitHub\s+Release|release\s+not\s+(?:yet\s+)?created|publication\s+pending)\b'
    $tagPresent = '(?i)\b(?:tagged|tag\s+(?:exists|was\s+created|has\s+been\s+created)|already\s+published|release\s+published|was\s+released)\b'
    foreach ($line in ($Body -split '\r?\n')) {
        if ($line -match $escapedTag -and ($line -match $unpublishable -or $line -match $tagAbsent -or $line -match $tagPresent)) {
            throw 'RELEASE_NOTES_EPHEMERAL_TAG_STATE: Static release notes must not encode whether this tag/release is pending, absent, or already created.'
        }
        if ($line -match $escapedTag -and $line -match '(?i)v0\.3\.0-beta\.5') {
            throw 'RELEASE_NOTES_TARGET_OLD_BETA: The active release identity is described as the old beta baseline.'
        }
        if ($line -match '(?i)v0\.4\.0' -and $line -match '(?i)\b(?:unmerged|not\s+merged|not\s+integrated|integration\s+pending|not\s+on\s+master|not\s+tagged)\b') {
            throw 'RELEASE_NOTES_FOUNDATION_UNMERGED: Documentation contradicts the integrated v0.4.0 foundation.'
        }
    }
    $versionHeadings = [regex]::Matches($Body, '(?im)^##[ \t]+(v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9]*)(?:-(?:alpha|beta|rc)\.(?:0|[1-9][0-9]*))?)[ \t]*\r?$')
    if ($versionHeadings.Count -gt 1 -or ($versionHeadings.Count -eq 1 -and $versionHeadings[0].Groups[1].Value -cne $Tag)) {
        throw 'RELEASE_NOTES_VERSION_MISMATCH: Release body identity does not match the active tag.'
    }
    $installationHeading = [regex]::Matches($Body, '(?im)^##[ \t]+Installation[ \t]*\r?$')
    if ($installationHeading.Count -eq 0) {
        throw 'RELEASE_NOTES_INSTALLATION_MISSING: Required Installation heading is absent.'
    }
    $verificationHeading = [regex]::Matches($Body, '(?im)^##[ \t]+Verify installation[ \t]*\r?$')
    if ($verificationHeading.Count -eq 0) {
        throw 'RELEASE_NOTES_VERIFY_MISSING: Required Verify installation heading is absent.'
    }
    if ($installationHeading.Count -ne 1 -or $verificationHeading.Count -ne 1) {
        throw 'RELEASE_NOTES_SECTION_AMBIGUOUS: Installation sections must be unique.'
    }
    function Heading-Body([string]$Text, $Heading) {
        $start = $Heading.Index + $Heading.Length
        $remaining = $Text.Substring($start)
        $nextHeading = [regex]::Match($remaining, '(?m)^#{1,2}[ \t]+')
        if ($nextHeading.Success) { return $remaining.Substring(0, $nextHeading.Index) }
        return $remaining
    }
    $installationBody = Heading-Body $Body $installationHeading[0]
    $verificationBody = Heading-Body $Body $verificationHeading[0]
    # Any executable PowerShell source on a mutable branch is disallowed, not
    # just the top-level installer. GitHub latest-release metadata is allowed.
    $mutableSource = '(?i)(?:raw\.githubusercontent\.com/Edulynch/OpenCode-OlympusAgents/(?:master|main|refs/heads/(?:master|main))/[^\s]+?\.ps1|github\.com/Edulynch/OpenCode-OlympusAgents/(?:raw|blob)/(?:master|main)/[^\s]+?\.ps1)'
    if ($Body -match $mutableSource) {
        throw 'RELEASE_NOTES_MASTER_SOURCE: Executable scripts cannot be downloaded from a mutable branch.'
    }
    $docsUrl = "https://github.com/Edulynch/OpenCode-OlympusAgents/blob/$Tag/docs/INSTALLATION.md"
    $remoteExecutableSource = '(?i)(?:raw\.githubusercontent\.com/Edulynch/OpenCode-OlympusAgents/[^\s''"`]+?\.ps1|github\.com/Edulynch/OpenCode-OlympusAgents/(?:raw|blob)/[^\s''"`]+?\.ps1)'
    if (($installationBody + $verificationBody) -match $remoteExecutableSource -or
        ($installationBody + $verificationBody) -match '(?i)\b(?:irm|iwr|Invoke-WebRequest)\b[^\r\n]*\.ps1') {
        throw 'RELEASE_NOTES_EXECUTABLE_COMMANDS_MOVED: Keep executable installation and verification examples in docs/INSTALLATION.md.'
    }
    if (-not $installationBody.Contains($docsUrl) -or
        $installationBody -notmatch '(?i)Fast Install' -or $installationBody -notmatch '(?i)Fast Uninstall') {
        throw 'RELEASE_NOTES_INSTALL_GUIDE_MISSING: Installation section must link the exact-tag installation guide and name both Fast entrypoints.'
    }
    if (-not $verificationBody.Contains("$docsUrl#release-selection-identity-and-executable-source") -or
        $verificationBody -notmatch '(?i)read-only|VerifyOnly') {
        throw 'RELEASE_NOTES_HARNESS_VERIFY_MISSING: Verify section must link the installation guide verification and safety details.'
    }
}

try {
    if (-not $Version) {
        $projectVersionPath = Join-Path $PSScriptRoot '../../.project-version'
        if (-not (Test-Path -LiteralPath $projectVersionPath -PathType Leaf)) {
            throw 'RELEASE_VERSION_UNAVAILABLE: The canonical project version is unavailable.'
        }
        $versionBytes = [IO.File]::ReadAllBytes($projectVersionPath)
        if ($versionBytes.Length -gt 128) {
            throw 'RELEASE_VERSION_UNAVAILABLE: The canonical project version is invalid.'
        }
        try { $projectVersionText = [Text.UTF8Encoding]::new($false, $true).GetString($versionBytes) }
        catch { throw 'RELEASE_VERSION_UNAVAILABLE: The canonical project version is invalid.' }
        $projectVersion = [regex]::Match(
            $projectVersionText,
            '\A(?<version>v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*))(?:\r?\n)?\z')
        if (-not $projectVersion.Success) {
            throw 'RELEASE_VERSION_UNAVAILABLE: The canonical project version is invalid.'
        }
        $Version = $projectVersion.Groups['version'].Value
    }
    if ($Version -notmatch '^v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-(?:alpha|beta|rc)\.(?:0|[1-9][0-9]*))?$') {
        throw 'RELEASE_VERSION_INVALID: Requested release version is malformed.'
    }
    if ($PSBoundParameters.ContainsKey('ReleaseBody')) {
        Assert-ReleaseNotes $ReleaseBody $Version
        Write-Output "RELEASE_NOTES_CONTRACT: $Version PASS (fixture body)"
        exit 0
    }

    $gh = Get-Command gh -CommandType Application -ErrorAction SilentlyContinue
    if (-not $gh) { throw 'GITHUB_RELEASE_UNAVAILABLE: gh CLI is required to inspect the published release.' }
    $json = (& $gh.Source release view $Version --repo Edulynch/OpenCode-OlympusAgents --json tagName,isPrerelease,body 2>&1 | Out-String)
    if ($LASTEXITCODE -ne 0) { throw "GITHUB_RELEASE_UNAVAILABLE: Cannot read release '$Version'. $($json.Trim())" }
    try { $release = $json | ConvertFrom-Json -Depth 20 }
    catch { throw 'GITHUB_RELEASE_UNAVAILABLE: GitHub Release response is not valid JSON.' }
    if ([string]$release.tagName -cne $Version) { throw 'GITHUB_RELEASE_TAG_MISMATCH: GitHub Release tag differs from the requested tag.' }
    Assert-ReleaseNotes ([string]$release.body) $Version
    Write-Output "GITHUB_RELEASE_NOTES: $Version PASS"
} catch {
    $message = $_.Exception.Message
    $reason = if ($message -match '^([A-Z][A-Z0-9_]+):') { $Matches[1] } else { 'RELEASE_NOTES_GATE_FAILED' }
    Write-Output "GITHUB_RELEASE_NOTES: $Version FAIL"
    Write-Output "GITHUB_RELEASE_NOTES_REASON: $reason"
    Write-Output "GITHUB_RELEASE_NOTES_DETAIL: $message"
    exit 1
}
