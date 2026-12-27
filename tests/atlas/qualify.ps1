[CmdletBinding()]
param([ValidateSet('Both','Offline','Runtime')][string]$QualificationSlice = 'Both')
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$source = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$run = Join-Path (Join-Path ([IO.Path]::GetTempPath()) 'opencode') ('atlas-qualification-' + [guid]::NewGuid().ToString('N'))
$script:CollectOfflineContracts = $QualificationSlice -eq 'Offline'
$script:OfflineContractFailures = [Collections.Generic.List[string]]::new()
function Check([string]$id, [bool]$ok) {
    if (-not $ok) {
        if ($script:CollectOfflineContracts) {
            $null = $script:OfflineContractFailures.Add($id)
            Write-Output "$id FAIL (recorded; continuing offline coverage)"
            return
        }
        throw "$id FAIL"
    }
    Write-Output "$id PASS"
}
function Get-CanonicalRoleDisplay([string]$SourceRoot, [string]$RoleId) {
    $identities = [IO.File]::ReadAllText((Join-Path $SourceRoot 'olympus/core/identities.toml'))
    $pattern = '(?ms)^\[roles\.' + [regex]::Escape($RoleId) + '\]\s+display\s*=\s*"([^"]+)"'
    $match = [regex]::Match($identities, $pattern)
    if (-not $match.Success) { return $null }
    return $match.Groups[1].Value
}
function Install([string]$root, [string]$repo) {
    $args = @('-NoProfile','-File',(Join-Path $root 'scripts/bootstrap.ps1'),'-Target',$repo)
    $result = (& pwsh @args 2>&1 | Out-String)
    [pscustomobject]@{ Code=$LASTEXITCODE; Output=$result }
}
try {
    [IO.Directory]::CreateDirectory($run) | Out-Null
    if ($QualificationSlice -ne 'Runtime') {
    $models = [IO.File]::ReadAllText((Join-Path $source 'olympus/core/models.toml'))
    $atlasMetadata = [IO.File]::ReadAllText((Join-Path $source 'olympus/harnesses/opencode/agent-metadata/atlas.md')).Replace("`r`n", "`n")
    $kaelMetadata = [IO.File]::ReadAllText((Join-Path $source 'olympus/harnesses/opencode/agent-metadata/kael.md'))
    $display = Get-CanonicalRoleDisplay $source 'atlas'
    $atlasChildren = @([regex]::Matches($atlasMetadata, '(?m)^  - action: subagent\r?\n    resource: ([^\r\n]+)\r?\n    effect: allow\r?$') |
        ForEach-Object { $_.Groups[1].Value.Trim('"') })
    Check AT1 ($null -ne $display -and $atlasMetadata -match '(?m)^mode: all\r?$')
    Check AT2 ($atlasMetadata -match 'model: "\{\{opencode_model\}\}#\{\{effort\}\}"' -and
        $models -match '(?ms)^\[roles\.atlas\]\s+family = "astra"\s+effort = "low"')
    Check AT3 ($kaelMetadata -match '(?s)action: subagent\s+resource: atlas\s+effect: allow')
    Check AT4 ($atlasMetadata -match '(?m)^  - action: shell\r?\n    resource: "\*"\r?\n    effect: deny\r?$' -and
        $atlasMetadata -match '(?m)^  - action: apply_patch\r?\n    resource: "\*"\r?\n    effect: deny\r?$')
    Check AT5 ($atlasMetadata -match '(?m)^  - action: edit\r?\n    resource: "\*"\r?\n    effect: deny$' -and
        $atlasMetadata -match '(?m)^  - action: write\r?\n    resource: "\*"\r?\n    effect: deny$')
    Check AT6 ($atlasMetadata -match '(?m)^  - action: subagent\r?\n    resource: "\*"\r?\n    effect: deny$' -and
        $atlasMetadata -match '(?m)^  - action: question\r?\n    resource: "\*"\r?\n    effect: deny$' -and
        $atlasMetadata -match '(?m)^  - action: execute\r?\n    resource: "\*"\r?\n    effect: deny\r?$')
    Check AT16 ($atlasChildren.Count -eq 0)
    # Native permission tests check allowed and denied reads on the installed agent.
    $readOverrides = @('read','glob','grep','list','lsp','webfetch','websearch') | Where-Object {
        $atlasMetadata -match ('(?m)^  - action: ' + $_ + '$')
    }
    Check 'AT_READ_INHERITED' (@($readOverrides).Count -eq 0)
    }
    $script:CollectOfflineContracts = $false

    if ($QualificationSlice -ne 'Offline') {
    $fresh = Join-Path $run 'fresh'
    [IO.Directory]::CreateDirectory($fresh) | Out-Null
    & git -C $fresh init --quiet
    $freshResult = Install $source $fresh
    Push-Location $fresh
    try { $agents = ((& opencode debug agents 2>$null | Out-String) | ConvertFrom-Json -Depth 100) }
    finally { Pop-Location }
    Check 'AT_FRESH_EFFECTIVE' ($freshResult.Code -eq 0 -and
        @($agents | Where-Object { $_.id -eq 'atlas' -and $_.model.id -eq 'gpt-6.3-astra' -and $_.model.variant -eq 'low' -and $_.mode -eq 'all' }).Count -eq 1)
    }
    if ($QualificationSlice -eq 'Offline' -and $script:OfflineContractFailures.Count -gt 0) {
        throw ('Offline metadata check failures: ' + ($script:OfflineContractFailures -join ', '))
    }
    if ($QualificationSlice -eq 'Runtime') {
        Write-Output 'ATLAS RUNTIME QUALIFICATION: PASS (fresh installed effective agent; no interactive session executed)'
    } elseif ($QualificationSlice -eq 'Offline') {
        Write-Output 'ATLAS OFFLINE QUALIFICATION: PASS (native metadata checks; effective OpenCode queries not run)'
    } else {
        Write-Output 'ATLAS QUALIFICATION: PASS'
    }
} catch {
    Write-Output ('EVIDENCE: ' + $_.Exception.Message)
    Write-Output 'ATLAS QUALIFICATION: FAIL'
    exit 1
} finally {
    if (Test-Path -LiteralPath $run) {
        try { Remove-Item -LiteralPath $run -Recurse -Force -ErrorAction Stop }
        catch { Write-Output "CLEANUP_DEFERRED: $run" }
    }
}
