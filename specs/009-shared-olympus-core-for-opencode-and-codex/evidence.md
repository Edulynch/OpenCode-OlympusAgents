# Shared renderer qualification

[Review all 11 criteria](#feature-009-review-index) ·
[Native pilot](qualification-410.md) · [Support decision](support-412.md)

[Issue #405](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/405) · Feature 009 · T001 · AC02

## Matched OpenCode output

Compared the original 42404fdf04d9c69052d483acee01cc216f787407 with the implementation
cbc21b4bf15b151f5e74d15febf5d2baef9aee3c on Windows. Rendered the original before editing
and the candidate in separate empty temporary directories. The same 11 runtime files and
OpenCode capability document matched byte for byte. A second render wrote and pruned zero
files. Read-only check passed. An independent comparison using the two Git archives matched
both primary bodies for every child limit from 1 through 20 (40 comparisons).

For each output, take its relative POSIX path, one space, the lowercase SHA-256 hex digest
of its bytes and LF. Sort by path and hash the concatenated UTF-8 rows. Both inventories gave
`ebfe11b852f57c34e7ca08671e09ba024dad0767053a60d9bf4024dab24c017d`.

## Offline checks and ownership

- Renderer suite grew from 12 to 16 passing tests. FAST owns legacy inputs, role resolution,
  isolated inventories, invalid mappings and effort rejection, unchanged check mode, stale
  cleanup and preservation of unrelated content.
- FAST passed all six checks. The first tag gate rejected a second table. It now checks the
  published OpenCode rows against their own table and rejects unknown or duplicate sections.
- Maintenance-scope qualification passed. The release workflow suite passed 141 tests.
  The model editor regression suite passed 58 tests in an isolated environment with TOML Kit.
  The PR carries the hosted checks for the assembled changes.
- No real model inference or personal installation changes. The detached Codex contract
  represents Core intent only. User profile precedence and the OpenCode installer stay in
  their existing runtime paths. Codex activation and the experimental profile remain #406.

EvoSpec recorded a scoped implementation report and review evidence. The human verdict and
Feature closure remain separate. The earlier #404 research is in [research.md](research.md).

## #406 · Experimental Codex team

Implementation `591efe4b6e09e13f794d5826503486fe5c07c07d` against master
`78d0ea432fb1055fb657d6af2debf23f57b8a4a3`. Reproduce with the
[offline fixture](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.27.0/docs/HARNESSES.md#preview-the-experimental-codex-team-offline)
and `python -B -m unittest discover -s tests/harness-core -p test_renderer.py`.

- AC03. The detached root guide was 7,934 UTF-8 bytes. It includes Core routing,
  direct answers and the native delegation boundary. Five project TOMLs parsed
  with unique names, descriptions and shared role bodies. Repeat rendering and
  check preserved bytes and timestamps. Disabled discovery, nested launch,
  conflicting guides, agents and insufficient byte budgets blocked generation
  or validation. A one-byte edit was detected and preserved.
- AC04. No primary model setting was emitted. All five agents specify
  `gpt-6-luna`, with Atlas and Kovan medium, Veyra low, Vera and Talos high.
  Simulated model or effort absence and conflicting overrides failed before writes.
- All 20 renderer tests and Harness Core qualification passed. All 12 default
  OpenCode outputs matched the base render byte for byte.

Trust, model availability and discovery were simulated. This does not demonstrate
native activation, permission enforcement (#407), installation (#408) or behavior
under inference (#410). No live inference, profile changes or installation writes.
EvoSpec T002 and both reviews were reported. Human acceptance remains pending.

## #407 · Codex isolation and lifecycle

Implementation `6096da880bda897f765fcab857174993b453343d` against master
`e465164cba05f02b84d6551f9e0247242c52aa87`. The
[role matrix and entry gates](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.27.0/docs/HARNESSES.md#experimental-isolation-and-pilot-gates)
distinguish static, simulated and blocked checks.

- AC05. Five parsed specialist files reduce features and skills. Kael receives
  Core authority and lifecycle rules in a 15,316-byte guide. Simulated scoped
  reads, native ASK, denial, cancellation, prohibited targets, missing controls,
  inherited MCP, recursion and supplied-only roles exercised offline.
- AC06. Synthetic traces cover reservations, thread closure, independent review,
  stable inputs, conflicting resources, stale identities, delayed activity,
  duplicates, partial and conflicting results. The #354 regression preserves the
  original selector, exit, counts and exact reported cleanup through a summary gap.
  Simulated writer traces grant no write permission.
- All 34 tests passed with
  `python -B -m unittest discover -s tests/harness-core -p "test_renderer*.py"`.
  The default check passed against all 12 outputs rendered from the base archive.
  The documentation checker passed with six pre-existing historical exclusions.

Effective client restrictions remain partial. Both native pilots remain blocked.
No model calls, host permission changes, personal installations or real child
sessions. EvoSpec recorded T003 and both evidence reports for human review.

## #408 · Reversible offline project CLI

Implementation `f8f6d7eafb5009165fe94476cf046a13c529984a` against master
`09f4f5e87373d3159222f2a38df136a8a0ff5273`. See the
[project CLI guide](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.27.0/docs/HARNESSES.md#reversible-codex-project-cli).

- AC07. Seven local Windows tests in `tests/harness-core/test_renderer_project.py`
  used synthetic homes and paths with spaces and non-ASCII characters. Preview,
  repeat installation, profile inspection, doctor, update, verified rollback and
  repeat uninstall preserved unrelated content. Edited and unowned files,
  tampered ownership, linked paths and global targets blocked writes.
- Injecting a failure on the fourth publication reversed the first three
  changes during install, update and uninstall. The snapshots compare names,
  directories and file bytes. They do not qualify crash recovery or hostile
  concurrent filesystem mutation.
- An extracted local wheel ran install, doctor, profiles, update and uninstall
  in a fresh temporary home without installation. The project ended empty.
  Existing CLI Slice A cases were run separately on Windows because restoring
  the shared test environment dropped an empty Git configuration variable.
- FAST on Windows picks up the renderer test pattern. The Linux read-only and
  integrated CLI job runs the same project suite explicitly. Hosted outcomes
  belong to the PR. No real client, inference, credentials or user installation.

EvoSpec T004 and AC07 were reported for human review. Runtime activation and
effective containment remain unverified. No global or combined adapter install.

## #409 · Optional evidence for Codex

Implementation `dac3099cd05109d1c8ef42ff9ee55cb6fb91579b` against master
`ba3879abdd152ea2f191cdfb97641fb47880a3f9`. See the
[setup, role and removal boundaries](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.27.0/docs/HARNESSES.md#optional-codex-evidence-from-engram-and-evospec).

| AC08 fixture | Explicit disclosure | Added client tools |
| --- | --- | --- |
| Neither | No integration evidence | None |
| Engram | Reviewed reference and summary | None |
| EvoSpec | Feature, revision and reported status | None |
| Both | One selected item per request | None |

- Eleven Windows tests passed in `tests/harness-core/test_renderer_project.py`.
  The matrix blocked network and subprocess calls. Doctor omitted content.
  Removal preserved the external snapshot and the original home. Windows FAST
  and the existing integrated Linux CLI job own this coverage.
- Veyra read an ordinary fixture file and received supplied EvoSpec status
  twice under the same synthetic scope. No role suppression, continuity metadata
  or change to the OpenCode decision path (#358, #402). Wrong candidate, project,
  recipient, inherited MCP, mutation fields and malformed inputs failed closed.
- An extracted wheel returned each selected item in a disposable project.
  All 12 default OpenCode outputs matched the base render. No client, server
  configuration, personal installation, live inference or token measurement.

Only explicit offline handoffs are supported. Snapshot claims are unverified.
Recipients are output filters, not host authentication. Live MCP and direct
integration operations remain disabled. Future live verification requires
separate permission and isolation evidence. EvoSpec T005 and AC08 are reported
for human review.

## #411 · Platform selection in Studio Web

Implementation `7555baf972f4daa3cdfd76c476c9d435a1fd0f12` against master
`b6a8ec164089c2d15d391567c1dabf015d01a8ef`. See the
[English](../../docs/guide/model-profiles.md#codex-studio) and
[Spanish](../../docs/guide/perfiles-de-modelos.md#codex-studio) operator guides.

- AC10. In `studio/`, 15 Python tests passed with
  `python -B -m unittest discover -s tests`. The loopback API rejected cross-platform
  operations, injected paths, replayed or stale previews and overlapping OpenCode
  settings. A disposable non-sandbox project exercised CLI update and rollback
  against a trusted synthetic prior checkout. All original bytes were restored.
  The operator-supplied Engram snapshot exposed availability only.
- TypeScript and Vite built successfully. Seven Playwright cases passed with
  `npm test`. The sandbox browser exercised both themes, English and Spanish,
  retained the OpenCode draft, cancelled a preview, recovered from an injected
  HTTP 422 and installed and removed Codex files. Local screenshots were inspected.
  The existing Studio jobs own Windows and Linux coverage.
- Codex has one immutable Experimental template, with inherited primary settings.
  The OpenCode library remains independently editable. The server requires
  an explicit startup binding for non-sandbox project changes. No client activation,
  live MCP or inference, personal installation change or desktop dependency.

EvoSpec T007 and AC10 were reported for human review. The separate #410 pilot
remains gated by authorization and containment evidence.

## Feature 009 review index

Use the [specification](spec.md) and [task status](tasks.md) with the records below.
Each row names the scope a reviewer can check. This index records no human verdict.

| Criterion | Issue | Review material |
| --- | --- | --- |
| AC01 | #404 | [Historical audit](research.md) and [client matrix](research.md#capability-matrix). Keep the retired adapter separate. |
| AC02 | #405 | [OpenCode byte comparison](#matched-opencode-output) and [render checks](../../tests/harness-core/test_renderer.py). |
| AC03 | #406 | [Project discovery and drift](../../tests/harness-core/test_renderer.py). Rendering cannot prove activation. |
| AC04 | #406 | [Specialist pins and inherited primary](../../docs/guide/codex.md) and [override checks](../../tests/harness-core/test_renderer.py). |
| AC05 | #407 | [Host permissions](../../tests/harness-core/test_renderer_codex.py), [writer limits](kovan-isolation.md) and [revocation](support-412.md#writer-review). |
| AC06 | #407 | [Result lifecycle](../../tests/harness-core/test_renderer_codex.py), [closure](../../tests/harness-core/test_renderer_closure.py) and [effect controls](../../tests/harness-core/test_renderer_effects.py). |
| AC07 | #408 | [Project ownership](../../tests/harness-core/test_renderer_project.py) and [installed CLI migration](../../tests/uv_distribution.py). |
| AC08 | #409 | [Snapshot isolation and consent](../../tests/harness-core/test_renderer_project.py) and [live isolation scope](l3-runbook-410.md#attempt-30). |
| AC09 | #410 | [Native review](l3-review-410.md), [input blocker](l3-runbook-410.md#native-input-evidence-gate) and [L4 prerequisites](qualification-410.md#final-acceptance). Open. |
| AC10 | #411 | [Studio project binding](../../studio/tests/test_web.py) and [browser flows](../../studio/tests/web.spec.ts). |
| AC11 | #412 | [Support decision, CI and recovery](support-412.md). A documented no-go leaves AC09 open. |

The project can publish a compatibility assessment while the pilot is blocked.
T008 still depends on T006 in EvoSpec. The assessment does not change task dependencies
or supply the human verdicts required for formal acceptance.
