[CmdletBinding()]
param()
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
function Text([string]$path) { [IO.File]::ReadAllText((Join-Path $root $path)) }
function Check([string]$id, [bool]$ok) {
    if (-not $ok) { throw "$id FAIL" }
    Write-Output "$id PASS"
}

# A deterministic interpretation of native evidence, not a runtime adapter.
# The assignment keeps only in-memory identity for the lifetime of this fixture.
function New-Assignment([string]$id, [bool]$writer) {
    [pscustomobject]@{ id=$id; writer=$writer; consumed=$false; consumedCount=0; retries=0 }
}
function Reconcile($assignment, [string]$event, [bool]$childKnown, [bool]$terminal,
                    [bool]$resultAvailable, [bool]$notStarted, [string]$outcome,
                    [bool]$acceptanceFailed=$false) {
    if ($notStarted) {
        # Only native positive pre-launch evidence may reach this branch.
        return [pscustomobject]@{ state='CONFIRMED_NOT_STARTED'; retryEligible=$true; correctiveEligible=$false; action='RETRY_ELIGIBLE' }
    }
    if ($childKnown -and $terminal -and $resultAvailable) {
        $firstConsumption = -not $assignment.consumed
        if ($firstConsumption) {
            $assignment.consumed = $true
            $assignment.consumedCount++
            $action = if ($outcome -eq 'succeeded') { 'CONSUME_ORIGINAL' } else { 'CONFIRMED_FAILURE' }
        } else { $action = 'IGNORE_DUPLICATE' }
        return [pscustomobject]@{ state='CONFIRMED_RESULT'; retryEligible=$false;
            correctiveEligible=($firstConsumption -and $acceptanceFailed); action=$action }
    }
    if ($childKnown) {
        $activity = if ($event -eq 'child-still-running') { 'OBSERVED_RUNNING' } else { 'UNCONFIRMED' }
        return [pscustomobject]@{ state='PENDING_OR_RUNNING'; activity=$activity;
            retryEligible=$false; correctiveEligible=$false; action='WAIT_ORIGINAL' }
    }
    [pscustomobject]@{ state='COMPLETION_UNCONFIRMED'; retryEligible=$false; correctiveEligible=$false; action='NO_RETRY' }
}
function Reconcile-Restart($assignment, [string]$storedOutcome, [DateTimeOffset]$metadataAt,
                           [DateTimeOffset]$latestActivityAt, [bool]$absentFromActive,
                           [bool]$originalResultAvailable) {
    if ($originalResultAvailable) {
        if ($assignment.consumed) { $action='IGNORE_DUPLICATE' }
        else { $assignment.consumed=$true; $assignment.consumedCount++; $action='CONSUME_ORIGINAL' }
        return [pscustomobject]@{ state='TERMINAL_COLLECTED_WORK'; retryEligible=$false; action=$action }
    }
    if (-not [string]::IsNullOrWhiteSpace($storedOutcome) -and $latestActivityAt -gt $metadataAt) {
        return [pscustomobject]@{ state='STATE_INCONSISTENT_AFTER_RESTART'; retryEligible=$false; action='RECONCILE_ORIGINAL' }
    }
    if ($absentFromActive) {
        return [pscustomobject]@{ state='ORPHAN_CANDIDATE'; retryEligible=$false; action='RECONCILE_ORIGINAL' }
    }
    [pscustomobject]@{ state='LIVE_OWNED_WORK'; retryEligible=$false; action='WAIT_ORIGINAL' }
}

# FAST implementation fixture: an evidence result is consumed once, regardless of its recommendation.
function Reconcile-Discovery($assignment, $report, [string[]]$required) {
    $original = Reconcile $assignment 'discovery-terminal' $true $true $true $false 'succeeded'
    if ($original.action -eq 'IGNORE_DUPLICATE') { return $original }
    $missing = @($required | Where-Object { $_ -notin $report.supported })
    [pscustomobject]@{
        evidenceAccepted = ($missing.Count -eq 0)
        reusable = $report.supported
        followup = $missing
        missionCompleted = $false
    }
}

try {
    $kael = Text '.opencode/agents/kael.md'
    $kovan = Text '.opencode/agents/kovan.md'
    $veyra = Text '.opencode/agents/veyra.md'
    $lifecycle = Text 'olympus/policies/result-lifecycle.md'
    $docs = Text 'docs/DEVELOPMENT.md'
    $gates = Text 'tests/completion-gates/qualify.ps1'
    Check 'RR1_MISSING_NOT_FAILURE' ($kael -match 'MISSING PARENT TOOL OUTPUT != CHILD FAILURE' -and
        $kael -match 'No tool output found for function call' -and $kael -match 'do not mark FAILED from a missing parent tool output')
    Check 'RR2_MISSING_NOT_NONEXECUTION' ($kael -match 'not proof that the\s+delegation failed, never started' -and
        $kael -match 'an absent output alone never does')
    Check 'RR3_NO_UNKNOWN_RETRY' ($kael -match 'Do not launch\s+an equivalent replacement' -and
        $kael -match 'indeterminate original execution is never permission')
    Check 'RR4_KNOWN_CHILD_OWNED' ($kael -match 'retain its ownership' -and $kael -match 'wait for its original native completion/result')
    Check 'RR5_LATE_RESULT' ($kael -match 'When it arrives, collect and validate that result')
    Check 'RR6_UNKNOWN_CHILD' ($kael -match 'COMPLETION_UNCONFIRMED' -and $kael -match 'cannot be identified or\s+recovered')
    Check 'RR7_NONEXECUTION_GATE' ($kael -match 'only positive native evidence that no child was\s+created' -and
        $kael -match 'Eligibility is\s+not an automatic retry')
    Check 'RR8_WRITER' ($kael -match 'side-effecting work' -and $kael -match 'Kovan edits' -and $kael -match 'Git/release')
    Check 'RR9_READ_ONLY' ($kael -match 'Even read-only duplicate investigation needs\s+confirmed non-execution or a deliberate later orchestration decision')
    Check 'RR10_ONCE' ($kael -match 'Consume\s+it once for its existing assignment/session identity' -and
        $kael -match 'delivered again, account for it without processing it as new work')
    Check 'RR11_EXISTING_GATES' ($kael -match 'A root response, CLI return,\s+or idle state alone does not establish family completion' -and
        $kael -match 'family membership, terminal results collected and validated, parent consumption' -and
        $kael -match 'empty required native inbox' -and $gates -match 'NESTED_FAMILY_AND_INBOX')
    Check 'RR12_NO_RUNTIME' ($kael -match 'Do not grant Kael shell/API access' -and
        $kael -match 'Do not.*polling' -and $kael -match 'Do not emulate another runtime or add a scheduler' -and
        $docs -match 'No poller, resolver or persistent dedupe state')
    $agents = Get-ChildItem (Join-Path $root '.opencode/agents') -Filter '*.md'
    $allAgentText = ($agents | ForEach-Object { [IO.File]::ReadAllText($_.FullName) }) -join "`n"
    $modelLines = @($agents | ForEach-Object { ([regex]::Match([IO.File]::ReadAllText($_.FullName), '(?m)^model:.*$')).Value })
    Check 'RR13_MODELS' ($modelLines.Count -eq 9 -and
        $kael -match 'model: "openai/gpt-6.2-sol#high"' -and
        (Text '.opencode/agents/atlas.md') -match 'model: "openai/gpt-6.2-sol#high"' -and
        (Text '.opencode/agents/talos.md') -match 'model: openai/gpt-6.2-sol#high' -and
        (Text '.opencode/agents/helios.md') -match 'model: openai/gpt-6.2-sol#high' -and
        (Text '.opencode/agents/thales.md') -match 'model: openai/gpt-6.2-sol#xhigh' -and
        @(@('veyra','kovan','nox','vera') | ForEach-Object { (Text ".opencode/agents/$_.md") -match 'model: "?openai/gpt-6-luna#max' }) -notcontains $false)
    Check 'RR14_CONCURRENCY' ($kael -match 'MAX_ACTIVE_CHILDREN = 4' -and
        $kael -match 'never a target' -and
        (Text '.opencode/commands/olympus.ultra.md') -match 'bypass ownership')
    Check 'RR15_NO_LUNA_FAST' ($allAgentText -notmatch 'gpt-6-luna#fast|luna.fast|luna-fast')
    Check 'RR16_RESTART_CHRONOLOGY' ($kael -match 'Later message/tool activity or a collected result outranks\s+an older session metadata snapshot' -and
        $kael -match 'stored `session.outcome` predates later\s+activity' -and
        $kael -match 'STATE_INCONSISTENT_AFTER_RESTART')
    Check 'RR17_ACTIVE_ABSENCE_NOT_TERMINAL' ($kael -match 'Absence from `/api/session/active` only means the session is absent' -and
        $kael -match 'it does not prove terminal completion')
    Check 'RR18_OUTPUT_NOT_RETRY' ($kael -match 'Missing output is\s+neither failure nor retry authorization' -and
        $kael -match 'consume it once')
    Check 'RR19_MONOLITHIC_WRITE_DEFAULT' ($kovan -match 'Prefer native edit/write operations or small coherent shell batches' -and
        $kovan -match 'Avoid one monolithic shell command containing many unrelated complete-file rewrites\s+or many large inline here-strings unless a material technical reason makes\s+batching preferable')
    Check 'RR20_INDETERMINATE_COMPOUND_RECONCILIATION' ($lifecycle -match 'An interrupted, cancelled, missing-result, or otherwise indeterminate compound mutation may have partially applied' -and
        $kael -match 'inspect actual repository/file state against the original targets' -and
        $kael -match 'distinguish already-applied from unapplied effects' -and
        $kael -match 'Never relaunch the full original mutation: continue only missing bounded work')
    Check 'RR21_CONFIRMED_NONEXECUTION_CONTINUATION' ($kael -match 'only positive native evidence that no child was\s+created' -and
        $kael -match 'Eligibility is\s+not an automatic retry')
    Check 'RR22_LEGITIMATE_SMALL_SHELL_BATCH' ($kovan -match 'PowerShell, multiline commands, here-strings, and small coherent batches remain\s+allowed when technically justified' -and
        $kovan -match 'Do not apply a blanket command-length limit\s+or ban shell-based writes')
    Check 'RR23_OPENCODE_PARTIAL_MUTATION_SEMANTICS' ($kovan -match 'Treat an interrupted, cancelled, missing-result, or otherwise indeterminate\s+compound write as potentially partially executed\.\s+Reconcile actual\s+repository/file state before continuing; distinguish already-applied targets\s+from unapplied targets, never replay the compound mutation blindly, and\s+continue only the missing bounded work\.' -and
        $kovan -match 'PowerShell, multiline commands, here-strings, and small coherent batches remain\s+allowed when technically justified')
    Check 'RR24_LIFECYCLE_TWO_RECOVERY_PATHS' ($lifecycle -match 'Reissue the original operation only with positive evidence that it did not execute' -and
        $lifecycle -match 'bounded corrective retry only after the original has a terminal result whose output/effects are reconciled and whose result has been consumed once' -and
        $lifecycle -match 'material acceptance gate has failed' -and
        $lifecycle -match 'tool or worker that succeeded at execution but failed acceptance' -and
        $lifecycle -notmatch 'Retry only after positive evidence that the prior operation did not execute')
    Check 'RR25_LIFECYCLE_BOUNDARIES_PRESERVED' ($lifecycle -match 'existing permissions, ownership, WRITE_SCOPE, GIT_SCOPE, and retry limits' -and
        $lifecycle -match 'Never retry an original operation while it is live, unknown, or unreconciled' -and
        $lifecycle -match 'Ground the correction in the identified failure and new corrective evidence or strategy' -and
        $lifecycle -match 'repetition must be safe and duplication ruled out' -and
        $lifecycle -match 'Preserve collected results and repeat only the affected or lost gate' -and
        $lifecycle -match 'Destructive or high-impact repetition needs proportionate explicit authorization')
    Check 'RR26_STALE_RUNNING_IS_NOT_CURRENT_ACTIVITY' ($kael -match 'earlier running report and no new native evidence,\s+say that the result is pending and current activity is unconfirmed' -and
        $kael -match 'Do not\s+infer a terminal outcome, release ownership, retry, or advance dependent work')
    Check 'RR27_DISCOVERY_STATUS_IS_NOT_MISSION_AUTHORITY' (
        $lifecycle -match 'Separate terminal execution, acceptance of the assigned result, and mission completion' -and
        $lifecycle -match 'If STATUS, evidence, blockers, and RECOMMENDATION disagree, preserve supported facts' -and
        $kael -match 'SUCCESS on read-only discovery\s+describes evidence collection, not execution authority or mission completion' -and
        $kael -match 'required dependencies are\s+SUCCESS and establish its prerequisites' -and
        $veyra -match 'Your own tool limits give no permission evidence for Kovan\s+or Nox' -and
        $veyra -match 'If it is\s+incomplete, use `PARTIAL` or `BLOCKED` with the exact gap')
    Check 'RR28_REUSE_SUPPORTED_FACTS_FROM_INCONSISTENT_RESULT' (
        $kael -match 'Reuse supported observations even from a partial or inconsistent\s+result' -and
        $kael -match 'Resolve only the missing or conflicting fact that blocks a dependency' -and
        $lifecycle -match 'Reuse applicable observations from the consumed result')
    Check 'NO_THALES_ON_ERROR' ($kael -match 'not by itself a reason to invoke Thales')
    Check 'PHASE3_INHERITS' ($kael -match 'Kael-mediated iterative evidence loops reconcile the original worker')

    # Historical Issue #1 event ORDERING only; no private trace/session data is embedded.
    # The underlying historical traces are not required or claimed as reproduced.
    $a = New-Assignment 'original-nox' $false
    $t1 = Reconcile $a 'parent-output-missing' $true $false $false $false ''
    $t2 = Reconcile $a 'child-still-running' $true $false $false $false ''
    $followUp = Reconcile $a 'later-turn-without-new-native-evidence' $true $false $false $false ''
    Check 'CASE_FOLLOWUP_WITHOUT_FRESH_ACTIVITY_EVIDENCE' ($t2.activity -eq 'OBSERVED_RUNNING' -and
        $followUp.state -eq 'PENDING_OR_RUNNING' -and $followUp.activity -eq 'UNCONFIRMED' -and
        $followUp.action -eq 'WAIT_ORIGINAL' -and -not $followUp.retryEligible -and
        -not $followUp.correctiveEligible -and $a.consumedCount -eq 0)
    $t3 = Reconcile $a 'original-terminal-result' $true $true $true $false 'succeeded'
    Check 'CASE_A_HISTORICAL_ORDER' ($t1.state -eq 'PENDING_OR_RUNNING' -and
        $t2.action -eq 'WAIT_ORIGINAL' -and -not $t1.retryEligible -and
        $t3.state -eq 'CONFIRMED_RESULT' -and $t3.action -eq 'CONSUME_ORIGINAL' -and
        -not $t3.retryEligible -and -not $t3.correctiveEligible -and
        $a.retries -eq 0 -and $a.consumedCount -eq 1)
    $b = New-Assignment 'unknown-child' $false
    $unknown = Reconcile $b 'parent-output-missing' $false $false $false $false ''
    Check 'CASE_B_UNKNOWN' ($unknown.state -eq 'COMPLETION_UNCONFIRMED' -and
        -not $unknown.retryEligible -and $b.retries -eq 0)
    $c = New-Assignment 'prelaunch-rejected-writer' $true
    $rejected = Reconcile $c 'native-prelaunch-rejection' $false $false $false $true ''
    Check 'CASE_C_NOT_STARTED' ($c.writer -and $rejected.state -eq 'CONFIRMED_NOT_STARTED' -and
        $rejected.retryEligible -and -not $rejected.correctiveEligible -and
        $rejected.action -eq 'RETRY_ELIGIBLE' -and $c.retries -eq 0)
    $d = New-Assignment 'writer-indeterminate' $true
    $writer = Reconcile $d 'parent-output-missing' $true $false $false $false ''
    Check 'CASE_D_WRITER' ($writer.action -eq 'WAIT_ORIGINAL' -and -not $writer.retryEligible -and $d.retries -eq 0)
    $again = Reconcile $a 'duplicate-original-result' $true $true $true $false 'succeeded' $true
    Check 'CASE_E_DUPLICATE' ($again.action -eq 'IGNORE_DUPLICATE' -and
        -not $again.retryEligible -and -not $again.correctiveEligible -and $a.consumedCount -eq 1)
    $f = New-Assignment 'failed-nox' $false
    $failure = Reconcile $f 'original-terminal-failure' $true $true $true $false 'failed'
    Check 'CASE_F_TERMINAL_FAILURE' ($failure.state -eq 'CONFIRMED_RESULT' -and
        $failure.action -eq 'CONFIRMED_FAILURE' -and $f.consumedCount -eq 1)
    # These fixtures qualify lifecycle policy contracts; they do not simulate a production runtime.
    $accepted = Reconcile (New-Assignment 'accepted-worker-success' $false) 'terminal-success' $true $true $true $false 'succeeded'
    Check 'CASE_J_ACCEPTED_SUCCESS_NO_AUTOMATIC_RETRY' ($accepted.action -eq 'CONSUME_ORIGINAL' -and
        -not $accepted.retryEligible -and -not $accepted.correctiveEligible)
    $workerAcceptanceFailure = New-Assignment 'worker-success-acceptance-failed' $false
    $failedAcceptance = Reconcile $workerAcceptanceFailure 'terminal-success-acceptance-failed' $true $true $true $false 'succeeded' $true
    Check 'CASE_K_CORRECTIVE_AFTER_RECONCILED_ACCEPTANCE_FAILURE' ($failedAcceptance.state -eq 'CONFIRMED_RESULT' -and
        $failedAcceptance.action -eq 'CONSUME_ORIGINAL' -and -not $failedAcceptance.retryEligible -and
        $failedAcceptance.correctiveEligible -and $workerAcceptanceFailure.consumedCount -eq 1 -and
        $workerAcceptanceFailure.retries -eq 0)
    $runningAcceptanceFailure = Reconcile (New-Assignment 'running-acceptance-failed' $true) 'still-running' $true $false $false $false 'succeeded' $true
    Check 'CASE_L_RUNNING_REJECTS_CORRECTIVE_RETRY' ($runningAcceptanceFailure.action -eq 'WAIT_ORIGINAL' -and
        -not $runningAcceptanceFailure.retryEligible -and -not $runningAcceptanceFailure.correctiveEligible)
    $unknownAcceptanceFailure = Reconcile (New-Assignment 'unknown-acceptance-failed' $false) 'unknown-original' $false $false $false $false 'succeeded' $true
    Check 'CASE_M_UNKNOWN_REJECTS_BLIND_RETRY' ($unknownAcceptanceFailure.state -eq 'COMPLETION_UNCONFIRMED' -and
        $unknownAcceptanceFailure.action -eq 'NO_RETRY' -and -not $unknownAcceptanceFailure.retryEligible -and
        -not $unknownAcceptanceFailure.correctiveEligible)
    $unreconciledAcceptanceFailure = Reconcile (New-Assignment 'terminal-result-unavailable' $false) 'terminal-result-missing' $true $true $false $false 'succeeded' $true
    Check 'CASE_N_UNRECONCILED_RESULT_REJECTS_CORRECTIVE_RETRY' (-not $unreconciledAcceptanceFailure.retryEligible -and
        -not $unreconciledAcceptanceFailure.correctiveEligible)
    $restart = New-Assignment 'restart-original' $false
    $metadataAt = [DateTimeOffset]::Parse('2026-09-28T10:00:00Z')
    $laterActivityAt = [DateTimeOffset]::Parse('2026-09-28T10:00:05Z')
    $staleFailure = Reconcile-Restart $restart 'failed' $metadataAt $laterActivityAt $true $false
    Check 'CASE_G_EARLY_FAILED_LATER_ACTIVITY' ($staleFailure.state -eq 'STATE_INCONSISTENT_AFTER_RESTART' -and
        $staleFailure.action -eq 'RECONCILE_ORIGINAL' -and -not $staleFailure.retryEligible)
    $staleSuccess = Reconcile-Restart (New-Assignment 'stale-succeeded' $false) 'succeeded' $metadataAt $laterActivityAt $true $false
    Check 'CASE_STALE_SUCCESS_LATER_ACTIVITY' ($staleSuccess.state -eq 'STATE_INCONSISTENT_AFTER_RESTART' -and
        $staleSuccess.action -eq 'RECONCILE_ORIGINAL' -and -not $staleSuccess.retryEligible)
    $absentActive = Reconcile-Restart (New-Assignment 'absent-active' $false) 'succeeded' $metadataAt $metadataAt $true $false
    Check 'CASE_H_ABSENT_ACTIVE_NOT_COMPLETION' ($absentActive.state -eq 'ORPHAN_CANDIDATE' -and
        $absentActive.action -eq 'RECONCILE_ORIGINAL' -and -not $absentActive.retryEligible)
    $lateOriginal = Reconcile-Restart $restart 'failed' $metadataAt $laterActivityAt $true $true
    $lateDuplicate = Reconcile-Restart $restart 'failed' $metadataAt $laterActivityAt $true $true
    Check 'CASE_I_ORIGINAL_RESULT_ONCE' ($lateOriginal.action -eq 'CONSUME_ORIGINAL' -and
        $lateDuplicate.action -eq 'IGNORE_DUPLICATE' -and $restart.consumedCount -eq 1)

    $discovery = New-Assignment 'discovery-success-with-escalate' $false
    $report = @{ status='SUCCESS'; recommendation='ESCALATE'; supported=@('declaration','focused test') }
    $gap = Reconcile-Discovery $discovery $report @('declaration','focused test','target containment')
    $duplicate = Reconcile-Discovery $discovery $report @('declaration','focused test','target containment')
    Check 'CASE_DISCOVERY_CONTRADICTION_REUSES_EVIDENCE_AND_CHECKS_ONLY_GAP' (
        -not $gap.evidenceAccepted -and -not $gap.missionCompleted -and
        ($gap.reusable -join ',') -eq 'declaration,focused test' -and
        ($gap.followup -join ',') -eq 'target containment' -and
        $duplicate.action -eq 'IGNORE_DUPLICATE' -and $discovery.consumedCount -eq 1)
    $sufficient = Reconcile-Discovery (New-Assignment 'sufficient-discovery' $false) $report @('declaration','focused test')
    Check 'CASE_DISCOVERY_RECOMMENDATION_DOES_NOT_FORCE_ESCALATION_OR_COMPLETION' (
        $sufficient.evidenceAccepted -and -not $sufficient.missionCompleted -and $sufficient.followup.Count -eq 0)
    $report.recommendation = 'ACCEPT'
    $unsupported = Reconcile-Discovery (New-Assignment 'unsupported-acceptance' $false) $report @('target containment')
    Check 'CASE_DISCOVERY_ACCEPT_RECOMMENDATION_DOES_NOT_FILL_GAP' (
        -not $unsupported.evidenceAccepted -and ($unsupported.followup -join ',') -eq 'target containment')
    Write-Output 'RESULT RECONCILIATION QUALIFICATION: PASS (static + synthetic; live control separate)'
    exit 0
} catch {
    Write-Output ('EVIDENCE: ' + $_.Exception.Message)
    Write-Output 'RESULT RECONCILIATION QUALIFICATION: FAIL'
    exit 1
}
