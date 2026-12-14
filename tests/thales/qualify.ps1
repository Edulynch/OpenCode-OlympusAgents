[CmdletBinding()]
param([ValidateSet('Both','Offline','Runtime')][string]$QualificationSlice = 'Both')
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$source = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$run = Join-Path (Join-Path ([IO.Path]::GetFullPath([IO.Path]::GetTempPath())) 'opencode') ('thales-qualification-' + [guid]::NewGuid().ToString('N'))
function Check([string]$id, [bool]$ok) {
    if (-not $ok) { throw "$id FAIL" }
    Write-Output "$id PASS"
}
function Install([string]$root, [string]$repo) {
    $args = @('-NoProfile','-File',(Join-Path $root 'scripts/bootstrap.ps1'),'-Target',$repo)
    $output = (& pwsh @args 2>&1 | Out-String)
    [pscustomobject]@{ Code=$LASTEXITCODE; Output=$output }
}
try {
    [IO.Directory]::CreateDirectory($run) | Out-Null
    if ($QualificationSlice -ne 'Runtime') {
    $kaelMetadata = [IO.File]::ReadAllText((Join-Path $source 'olympus/harnesses/opencode/agent-metadata/kael.md'))
    $thalesMetadata = [IO.File]::ReadAllText((Join-Path $source 'olympus/harnesses/opencode/agent-metadata/thales.md'))
    $models = [IO.File]::ReadAllText((Join-Path $source 'olympus/core/models.toml'))
    Check 'TH1_TH2_TH17_SINGLE_IDENTITY' ((Test-Path (Join-Path $source 'olympus/roles/thales.md')) -and
        $thalesMetadata -match '(?m)^mode: subagent\r?$')
    Check 'TH3_TH4_ROUTING' ($kaelMetadata -match '(?s)action: subagent\s+resource: thales\s+effect: allow')
    Check 'TH5_TH8_MODEL_PERMISSIONS' ($thalesMetadata -match 'model: \{\{opencode_model\}\}#\{\{effort\}\}' -and
        $models -match '(?ms)^\[roles\.thales\]\s+family = "sol"\s+effort = "xhigh"' -and
        @(@('shell','edit','subagent') | ForEach-Object { $thalesMetadata -match ('(?s)action: ' + $_ + '\s+resource: "\*"\s+effect: deny') }) -notcontains $false)
    }
    if ($QualificationSlice -ne 'Offline') {
    $fresh = Join-Path $run 'fresh'
    [IO.Directory]::CreateDirectory($fresh) | Out-Null
    & git -C $fresh init --quiet
    $freshResult = Install $source $fresh
    # The CLI must be queried from the installed project, not this source checkout.
    Push-Location $fresh
    try { $effective = (& opencode debug agents 2>$null | Out-String) }
    finally { Pop-Location }
    $agents = $effective | ConvertFrom-Json -Depth 100
    Check 'TH_FRESH_INSTALL' ($freshResult.Code -eq 0 -and
        (Test-Path (Join-Path $fresh '.opencode/agents/thales.md')) -and
        @($agents | Where-Object { $_.id -eq 'thales' -and $_.model.id -eq 'gpt-6.2-sol' -and $_.model.variant -eq 'xhigh' -and $_.mode -eq 'subagent' }).Count -eq 1)
    }

    if ($QualificationSlice -eq 'Runtime') {
        Write-Output 'THALES RUNTIME QUALIFICATION: PASS (fresh installed effective agent; no interactive session executed)'
    } elseif ($QualificationSlice -eq 'Offline') {
        Write-Output 'THALES OFFLINE QUALIFICATION: PASS (native metadata checks; effective OpenCode queries not run)'
    } else {
        Write-Output 'THALES QUALIFICATION: PASS'
    }
} catch {
    Write-Output ('EVIDENCE: ' + $_.Exception.Message)
    Write-Output 'THALES QUALIFICATION: FAIL'
    exit 1
} finally {
    if (Test-Path -LiteralPath $run) {
        try { Remove-Item -LiteralPath $run -Recurse -Force -ErrorAction Stop }
        catch { Write-Output "CLEANUP_DEFERRED: $run" }
    }
}
