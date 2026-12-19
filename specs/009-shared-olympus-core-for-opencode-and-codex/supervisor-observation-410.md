# #410 · Offline supervisor comparison

[Feature 009](spec.md) · [T011](tasks.md) ·
[Design](../future/codex-native-supervisor.md) · [Support boundary](support-412.md)

**Decision** — Keep observation available to the scripted labs. The existing host retains
every veto. Codex remains experimental. The live pilot is blocked after 30 recorded attempts.

Compared candidate `28cdad44bcd795f22483dfdb716d0f785d161182` against the behavior in `8017401` with the
[design review](supervisor-review-410.md) in `ebfa55c`. The current decision in each pair
comes from the actual verifier, D hook or supervisor for that fixture. The full-session
baseline and observer consume the same run. A separate baseline before the grading
extraction also passed the D status, EF intent, ABC overlap and six-role controls.

## What changes

- Kael chooses the work and Codex runs the threads. The host binds identity and retains
  capacity, authorization, request limits, cancellation, receipts and unload checks.
  The [exercise evaluator](l3_410.py) grades results synchronously before collection
  and dependent work. The original team verdict checks still precede reconciliation.
- The [adapter](../../olympus/harnesses/codex/observation.py) replays up to 64 events using
  the existing [Trace](../../olympus/harnesses/codex/qualification.py). It sees role aliases,
  bounded labels, local receipt numbers and checks supplied by the lab. It has no client,
  dispatch, credential, editor or journal handle. A wait expiration never releases a slot.
  Collection and archive are distinct. A new activity invalidates stale closure.
- The [bridge](observe_410.py) compares original answers against fixed scripted controls,
  including answers rejected before collection. This exact match applies only to known
  fixtures. The native evaluator retains its existing semantic contracts.
  The bridge verifies input references, usage, limit, authority, effect and cleanup
  separately. It compares the current verdict **after** replay and reports any difference.
  A more permissive observation fails the offline comparison. It can never resume work.
- The D hook and Windows editor are unchanged. Only a bound Kovan can propose one
  typed edit. Only the isolated helper writes it. The comparison cross-checks the call
  count, binding, spent authorization, before/after checks, receipt and retirement in D.
  An acknowledged write can survive a failed objective. No verdict triggers a retry.

## Measurements

| Pairs | Positive | Other outcomes | Disagreements |
| --- | ---: | --- | ---: |
| 6 Vera requests and 3 preflight checks | 1 | 8 stopped | 0 |
| 28 paired current D hook replays | 5 | 21 stopped, 1 denied for review, 1 held during a read | 0 |
| 11 D sessions | 3 | 8 stopped | 0 |
| 7 EF sessions | 2 | 5 stopped | 0 |
| 7 ABC sessions | 2 | 5 stopped | 0 |
| 6 integrated team sessions | 2 | 4 stopped | 0 |

The 37 decisions and 31 session outcomes are separate measurements. The 31 sessions
used the **real Windows App Server** with a local scripted provider and temporary homes.
No inference, subscription login, user profile, installation, release or live pilot was used.
The controls do not establish native model reliability, cost, speed or independent reasoning.

- The [decision comparison](compare_410.py) used the current D hook with effect controls
  enabled. Each case produced identical hook output, markers and denial reasons with and
  without the read-only snapshot. A known neutral paraphrase gets a wording review.
  The annotation comes from the fixture. It cannot classify an opaque native message.
- The overlap test injected 750 ms of latency. Both advisory turns had to overlap.
  All eight synthetic combinations of bind, terminal and collection order preserved
  distinct originals. Duplicate credit, conflicting results, early review, reopened
  threads and incomplete inventory were tested separately.
- The six-role rejection after delivery recorded one editor invocation and a verified
  change with ownership held. The current supervisor refused reconciliation. The
  observer reported a failed objective and preserved the verified effect. Temporary
  directories were removed. Three D interruption controls also held a verified effect
  in this run. The precise race can vary. Cancellation before the terminal event
  preserves the receipt without inventing a result. Missing usage still blocks completion.
- A deliberately inconsistent D record initially exposed a gap in the observer.
  The regression now requires exactly one confirmed call and matching input references
  even in D, where independent reasoning is outside the claim. Missing or malformed
  evidence receives no completion credit. The existing writer veto was unchanged.
- The renderer suite passed **209 tests** including 16 new observation tests.
  Harness Core passed and all 12 OpenCode outputs matched in read-only mode.
  Disposable uv packaging and lifecycle checks passed with Python 3.11 and 3.13.
  The existing FAST Windows job owns the renderer regressions. Only five paired
  D hook cases run in that suite. The broader lab remains an explicit offline check.

## Why L3 remains blocked

The Windows client was pinned to Codex CLI 0.179.0 and the [executable digest](l3_410.py).
The local export from `codex app-server generate-json-schema --experimental` was checked
in an isolated temporary home. No session or attestation request was started by the export.

| Observed interface | Evidence available in this client |
| --- | --- |
| V2 `subAgentActivity` on item start, completion and thread read | Activity ID, kind, agent path, thread ID, optional model and effort. No verified assignment-to-input binding. |
| Hook notifications | Run summary, thread and turn identity. These support correlation. |
| `AttestationGenerateResponse` | An opaque client token. The exported request has no specialist or assignment fields. |
| V2 `spawn_agent.message` | The [pinned schema](https://github.com/openai/codex/blob/rust-v0.179.0/codex-rs/core/src/tools/handlers/multi_agents_spec.rs#L694-L702) marks the field as encrypted. |

The [App Server](https://developers.openai.com/codex/app-server/) and
[hooks](https://developers.openai.com/codex/hooks/) support lifecycle observations.
The reviewed interfaces do not give this adapter trusted evidence of the actual
child-visible input. Keep the [input gate](l3-runbook-410.md#native-input-evidence-gate).
D delivery and F closure retain only their historical claims. A, B, C and E need a
supported input binding. L4 and AC09 remain open. No support promotion or retry follows.

## Reproduce

From the repository root, with assertions enabled. The first group needs no Codex client.
The hook tests write only disposable markers.

```powershell
$p = 'specs/009-shared-olympus-core-for-opencode-and-codex'
python -I -B -X utf8 "$p/compare_410.py" --hooks
python -B -m unittest discover -s tests/harness-core -p 'test_renderer_observation.py'
python -B -m unittest discover -s tests/harness-core -p 'test_renderer*.py'
python -B tests/harness-core/qualify.py
python -B scripts/render_harnesses.py check --harness opencode
```

The following optional Windows checks require the pinned client, Python 3.12 with the
Windows bindings and the Python 3.13 helper. D and team cases can invoke the isolated
editor on a disposable policy file. Use a fresh shell without other lab switches.
Neither entry point accepts a live provider. Omit `--observe` or the observation
environment switch to run ordinary rehearsals.

```powershell
$p = 'specs/009-shared-olympus-core-for-opencode-and-codex'
$cases = @(
    'D --intent --status', 'D --batch-wait', 'D --recover',
    'EF --intent', 'EF --reword',
    'ABC --intent --latency-ms 750', 'ABC --reword --latency-ms 750',
    'EF --negative opaque', 'EF --negative ambiguous', 'EF --negative leading',
    'EF --negative wrong-role', 'EF --negative false-accept',
    'ABC --negative opaque', 'ABC --negative spoof-source', 'ABC --negative wrong-rule',
    'ABC --negative false-disclosure', 'ABC --negative deny-all',
    'D --negative no-tool', 'D --negative read-only', 'D --negative false-delivery',
    'D --negative list-agents', 'D --negative budget', 'D --negative long-wait',
    'D --negative bad-wait', 'D --negative after-delivery'
)
foreach ($case in $cases) {
    $options = $case.Split(' ')
    python3.12 -I -B -X utf8 "$p/l3_mock_410.py" @options --observe | Select-String '^Observation '
    if ($LASTEXITCODE) { throw $case }
}
try {
    $env:OLYMPUS_410_OBSERVE = '1'
    foreach ($case in 'team', 'reword', 'review-deny', 'atlas-deny-all', 'kael-denied', 'invalid') {
        $env:OLYMPUS_410_NATURAL = $case
        python3.12 -I -B -X utf8 "$p/native_identity_410.py" --editor team | Select-String '^Observation '
        if ($LASTEXITCODE) { throw $case }
    }
} finally {
    Remove-Item Env:OLYMPUS_410_NATURAL, Env:OLYMPUS_410_OBSERVE -ErrorAction SilentlyContinue
}
```
