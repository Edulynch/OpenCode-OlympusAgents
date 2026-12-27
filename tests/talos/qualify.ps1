[CmdletBinding()]
param([ValidateSet('Both','Offline','Runtime')][string]$QualificationSlice = 'Both')
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$source = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$run = Join-Path (Join-Path ([IO.Path]::GetTempPath()) 'opencode') ('talos-qualification-' + [guid]::NewGuid().ToString('N'))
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
function Install([string]$root, [string]$target) {
    $args = @('-NoProfile','-File',(Join-Path $root 'scripts/bootstrap.ps1'),'-Target',$target)
    $oldPath = $env:PATH
    try {
        # Avoid a duplicate Microsoft Store pwsh app-execution alias in installer subprocesses.
        $windowsApps = Join-Path $env:LOCALAPPDATA 'Microsoft\WindowsApps'
        $pathParts = @($oldPath -split [IO.Path]::PathSeparator | Where-Object { $_ -and $_.Trim('"') -ne $windowsApps })
        if ($pathParts -notcontains $PSHOME) { $pathParts += $PSHOME }
        $env:PATH = $pathParts -join [IO.Path]::PathSeparator
        $executable = Join-Path $PSHOME 'pwsh.exe'
        $output = (& $executable @args 2>&1 | Out-String)
        [pscustomobject]@{ Code=$LASTEXITCODE; Output=$output }
    } finally {
        $env:PATH = $oldPath
    }
}
$expected = @{ kael='gpt-6-luna#medium'; atlas='gpt-6.3-astra#low'; talos='gpt-6.3-astra#low'; veyra='gpt-6.3-astra#low'; kovan='gpt-6-luna#high'; vera='gpt-6-luna#high' }
try {
    [IO.Directory]::CreateDirectory($run) | Out-Null
    if ($QualificationSlice -ne 'Runtime') {
    $t = [IO.File]::ReadAllText((Join-Path $source '.opencode/agents/talos.md'))
    $k = [IO.File]::ReadAllText((Join-Path $source '.opencode/agents/kael.md'))
    Check TA1 ($t -match '(?m)^mode: subagent\r?$')
    Check TA2 ($t -match 'model: openai/gpt-6.3-astra#low')
    Check TA3 ($k -match '(?s)action: subagent\s+resource: talos\s+effect: allow')
    foreach ($pair in @(@('TA4','shell'),@('TA5','edit'),@('TA6','subagent'))) { Check $pair[0] ($t -match ('(?s)action: ' + $pair[1] + '\s+resource: "\*"\s+effect: deny')) }
    Check TA7 (@('read','glob','grep','list','lsp' | Where-Object { $t -notmatch ('(?s)action: ' + $_ + '\s+resource: "\*"\s+effect: deny') }).Count -eq 0)
    Check TA32 (@($expected.Keys | Where-Object { ([IO.File]::ReadAllText((Join-Path $source ".opencode/agents/$_.md"))) -notmatch ('(?m)^model: "?openai/' + [regex]::Escape($expected[$_]) + '"?\r?$') }).Count -eq 0)
    Check TA35 ((& git -C $source grep -n -i 'gpt-6-luna#fast' -- '.opencode/agents' 'opencode.jsonc' | Out-String).Length -eq 0)
    }
    $script:CollectOfflineContracts = $false

    if ($QualificationSlice -ne 'Offline') {
    $fresh = Join-Path $run 'fresh'; [IO.Directory]::CreateDirectory($fresh) | Out-Null; & git -C $fresh init --quiet
    $freshResult = Install $source $fresh
    Push-Location $fresh
    try { $agents = ((& opencode debug agents 2>$null | Out-String) | ConvertFrom-Json -Depth 100) }
    finally { Pop-Location }
    $effective = @($agents | Where-Object id -eq 'talos')
    Check F_FRESH ($freshResult.Code -eq 0 -and @($effective | Where-Object { $_.model.id -eq 'gpt-6.2-sol' -and $_.model.variant -eq 'high' -and $_.mode -eq 'subagent' }).Count -eq 1 -and @($agents | Where-Object id -eq 'sorin').Count -eq 0)
    Check F_EFFECTIVE_DENY ($effective.Count -eq 1 -and @('shell','edit','subagent','read','glob','grep','list','lsp' | Where-Object { $action = $_; @($effective[0].permissions | Where-Object { $_.action -eq $action -and $_.resource -eq '*' -and $_.effect -eq 'deny' }).Count -lt 1 -or @($effective[0].permissions | Where-Object { $_.action -eq $action -and $_.resource -eq '*' -and $_.effect -eq 'allow' }).Count -gt 0 }).Count -eq 0)
    Check F_RETIRED_ABSENT (@($agents | Where-Object id -in @('helios','thales','nox','argus','orin')).Count -eq 0)
    Check F_ROSTER (@($expected.Keys | Where-Object { $id = $_; $want = $expected[$id].Split('#'); @($agents | Where-Object { $_.id -eq $id -and $_.model.id -eq $want[0] -and $_.model.variant -eq $want[1] }).Count -ne 1 }).Count -eq 0)
    }
    if ($QualificationSlice -eq 'Offline' -and $script:OfflineContractFailures.Count -gt 0) {
        throw ('Offline metadata check failures: ' + ($script:OfflineContractFailures -join ', '))
    }
    if ($QualificationSlice -eq 'Runtime') {
        Write-Output 'TALOS RUNTIME QUALIFICATION: PASS (fresh installed effective agent; no interactive session executed)'
    } elseif ($QualificationSlice -eq 'Offline') {
        Write-Output 'TALOS OFFLINE QUALIFICATION: PASS (native metadata checks; effective OpenCode queries not run)'
    } else {
        Write-Output 'TALOS QUALIFICATION: PASS'
    }
} catch {
    Write-Output ('EVIDENCE: ' + $_.Exception.Message)
    Write-Output 'TALOS QUALIFICATION: FAIL'
    exit 1
} finally {
    if (Test-Path -LiteralPath $run) {
        try { Remove-Item -LiteralPath $run -Recurse -Force -ErrorAction Stop }
        catch { Write-Output "CLEANUP_DEFERRED: $run" }
    }
}
