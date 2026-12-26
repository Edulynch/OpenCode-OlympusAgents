[CmdletBinding()]
param([ValidateSet('Both','Offline','Runtime')][string]$QualificationSlice = 'Both')
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$source = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))

function Text([string]$path) {
    [IO.File]::ReadAllText((Join-Path $source $path))
}

function Read-SubagentAllows([string]$metadata) {
    @([regex]::Matches($metadata, '(?ms)^\s{2}- action:\s*subagent\s*\r?\n\s{4}resource:\s*"?(?<resource>[^"\r\n]+)"?\s*\r?\n\s{4}effect:\s*allow\s*$') |
        ForEach-Object { $_.Groups['resource'].Value.Trim() })
}

function Has-DefaultSubagentDeny([string]$metadata) {
    $metadata -match '(?ms)^\s{2}- action:\s*subagent\s*\r?\n\s{4}resource:\s*"\*"\s*\r?\n\s{4}effect:\s*deny\s*$'
}

function Check([string]$id, [bool]$ok) {
    if (-not $ok) { throw "$id FAIL" }
    Write-Output "$id PASS"
}

try {
    $identities = Text 'olympus/core/identities.toml'
    $models = Text 'olympus/core/models.toml'
    $kaelMetadata = Text 'olympus/harnesses/opencode/agent-metadata/kael.md'
    $atlasMetadata = Text 'olympus/harnesses/opencode/agent-metadata/atlas.md'
    $current = @('atlas','kael','kovan','talos','vera','veyra')
    foreach ($document in @($identities,$models)) {
        $roles = @([regex]::Matches($document, '(?m)^\[roles\.([a-z0-9_-]+)\]\s*$') |
            ForEach-Object { $_.Groups[1].Value } | Sort-Object)
        Check 'AR_CURRENT_CANONICAL_ROSTER' (($roles -join ',') -ceq ($current -join ','))
    }
    foreach ($folder in @('olympus/roles','olympus/harnesses/opencode/agent-metadata',
                          'olympus/harnesses/opencode/agent-prompts','.opencode/agents')) {
        $roles = @(Get-ChildItem -LiteralPath (Join-Path $source $folder) -File -Filter '*.md' |
            ForEach-Object { $_.BaseName } | Sort-Object)
        Check 'AR_RETIRED_ROLE_HAS_NO_CANONICAL_ALIAS' (($roles -join ',') -ceq ($current -join ','))
    }
    $kaelChildren = @(Read-SubagentAllows $kaelMetadata | Sort-Object)
    Check 'AR_KAEL_CURRENT_CHILDREN_ONLY' (
        (Has-DefaultSubagentDeny $kaelMetadata) -and
        ($kaelChildren -join ',') -ceq 'atlas,kovan,talos,vera,veyra'
    )
    Check 'AR_ATLAS_NEVER_DELEGATES' (
        $atlasMetadata -match '(?m)^mode:\s*all\s*$' -and
        (Has-DefaultSubagentDeny $atlasMetadata) -and
        @(Read-SubagentAllows $atlasMetadata).Count -eq 0
    )

    if ($QualificationSlice -eq 'Runtime') {
        Write-Output 'ARGUS RUNTIME QUALIFICATION: NOT RUN (retired role; no native agent invoked)'
    } elseif ($QualificationSlice -eq 'Offline') {
        Write-Output 'ARGUS OFFLINE QUALIFICATION: PASS (static retirement and delegation checks; no native agent invoked)'
    } else {
        Write-Output 'ARGUS RETIREMENT QUALIFICATION: PASS (static retirement and delegation checks; no native agent invoked)'
    }
    exit 0
} catch {
    Write-Output ('EVIDENCE: ' + $_.Exception.Message)
    Write-Output 'ARGUS RETIREMENT QUALIFICATION: FAIL'
    exit 1
}
