# Development & qualification

For Olympus maintainers, contributors, installation debugging, qualification, and release engineering. For first-time setup, start with the [README](../README.md).

## Promotion and automatic releases

Contributor work normally targets the long-lived `develop` branch; protected
`master` is the release branch. The intended steady-state topology admits
eligible canonical same-repository PRs from any valid non-`master` source
branch, including topic and `release/*` branches; the `develop` → `master`
bootstrap path remains supported. This topology change itself is delivered by a
PR targeting `develop`; do not retarget that bootstrap PR or retire `develop`.
Version-increasing automatic release admission additionally requires GitHub PR
metadata to identify the sole maintainer account (User ID `7959627`) as merger.
The ID is the authorization signal—not PR author, commit attribution, login
text, or a claimed ruleset bypass—and GitHub metadata cannot prove who operated
an account.

### Protected master cutover

This is the historical source-only rollout plan written for **v0.15.0**, not
evidence that live GitHub settings changed or current release guidance. Its
version-specific bootstrap steps do not describe the current published release
or the uv-distribution candidate.

1. The historical plan bootstrapped the new consumer from the **current default
   branch** at the exact `v0.15.0` version recorded in
   [`.project-version`](../.project-version) at that time.
   Verify the consumer's resolved version and source identity before activation.
   This bootstrap is not permission to point public installer downloads at a
   branch URL.
2. Before an integration merge, inspect the live `master` ruleset and branch
   settings. Confirm that PRs are required, the exact **`FAST / Windows`**
   aggregate remains required, and the configured review/approval requirements
   are present and unchanged. `FAST / Windows` requires the mocked Windows
   release-qualification lane for PRs into `master`; a skipped or failed lane is
   not a pass. **Native V2 / Permission API** also runs on master-target PRs in
   source, but count it as a merge prerequisite only if the live ruleset
   explicitly requires it. Do not weaken PR, review, or required CI protections
   to make the transition pass.
3. During bootstrap, use an open, ready-for-review, same-repository
   `develop` → `master` PR. Check
   the exact required contexts and the PR-specific `Release qualification /
   Windows (mocked)` result. If the product version is changing, its exact
   native compatibility proof must also pass; for this v0.15.0 cutover, do not
   invent a version change to manufacture that condition.
4. Handle the existing `Promotion source` context without a protection gap.
   The checked-in `pull_request_target` workflow reads base-owned PR metadata
   only (no checkout or PR code) and writes a status to the exact PR head for
   valid canonical non-`master` source branches → `master` (including
   `develop`). Valid drafts post a pending status without failing the job.
   Marking a PR ready for review revalidates its head. Converting it back to
   draft restores pending. Runs serialize per PR, read current PR metadata and
   ignore superseded heads. Invalid sources still fail in either state.
   If the live ruleset still requires this status, retain it while
   its applicability and GitHub Actions source attribution are verified. If it
   must be replaced or removed, first establish and hosted-verify equivalent
   protected PR/source checks; only then transition that one context. Never
   remove the PR, review, or `FAST / Windows` requirements as a shortcut. A
   status name or local YAML test alone does not prove status-app identity or
   ruleset enforcement.
5. Before merging, verify that `develop` will be retained. Check the live
   automatic-delete-merged-branches setting and disable automatic deletion
   before a merge that could delete `develop`. Do not assume branch protection
   alone prevents automatic deletion without hosted proof; if retention cannot
   be established, stop before merging. A 2026-11-23 hosted observation
   reported that merged branches were deleted, but that is historical evidence,
   not the current setting. Preserve `develop` as the contributor branch.
6. Confirm the PR is actually approvable under the live ruleset, then have the
   authorized human merge it normally. Verify that the exact resulting
   `master` push starts **Native V2 / Permission API** and that the run checks
   out and successfully qualifies that exact merge SHA. A draft PR, a status
   name, or the existence of a workflow file is not trigger evidence. Do not
   merge a probe solely to test Actions: the successful chain can publish a
   release if the target version is new.
7. Verify the subsequent **Release / immutable master promotion**
   `workflow_run` starts from either successful canonical producer completion
   (**Native V2 / Permission API** or **CI / FAST**) and joins both exact proofs
   for the same candidate before any release writer runs. Then verify the exact
   release outcome described below. Only after the approvable human
   integration and the Actions chain are evidenced should a default-branch
   change be considered. Switching the default branch is a separate,
   separately authorized GitHub maintenance action; verify the workflow files
   are available from the resulting default branch and keep `develop`. This
   documentation task changes no settings, refs, releases, or branches.

The public `master` ruleset response observed on 2026-12-08 required merge-only
PRs and the `FAST / Windows` and `Promotion source` contexts, reported zero
required independent approvals, and set
`require_extra_approval_for_unattributed_changes=true`. GitHub documents that
the extra approval applies to Copilot PRs opened without a human collaborator
only when the required-approval count is nonzero; with the observed zero count,
the flag is valid and does not justify demanding a local second reviewer. The
same response reported no required reviewers, code-owner review, or last-push
approval, and protected against deletion and non-fast-forward updates. This is
a dated public observation, not a guarantee of current settings or bypass
actors: the active rules response does not disclose who can bypass them.
Recheck the live policy before integration; never weaken it or infer a human
bypass from this response.

### Stable version and routine release

The stable installer version comes from [`.project-version`](../.project-version).
Routine stable release preparation changes `.project-version` and the
corresponding reviewed version block in `CHANGELOG.md`. A distribution-changing
release may also update directly affected publication documentation, as for
v0.16.1, including a narrowly scoped release-runner prerequisite correction. Keep the version monotonic and the notes valid; do not hand-edit
generated tags/releases or add installer-version copies. Source versions do not
establish public release identity: verify the immutable release and exact tag
before claiming availability. The historical branch cutover stayed at v0.15.0.

The production workflow has **no `OLYMPUS_RELEASE_ENABLED` switch and no manual
release dispatch**. It listens for completion of **Native V2 / Permission API**
or **CI / FAST** on canonical `master`; either successful master-push producer
starts **Release / immutable master promotion**. The read-only candidate joins
both independently validated proofs for that exact source SHA before producing
a release plan. The candidate is the producer's `workflow_run.head_sha`, not
the release consumer workflow's `github.sha`. It must be the exact current
`master` SHA and is revalidated at write boundaries.

Before the human merge, inspect the target version's existing tag/release state:
the integration can publish automatically if the version is new. An unchanged
version is expected to be a no-op. v0.15.5 is the preceding pre-uv release;
v0.16.0 remained unpublished after pre-tag qualification failed; v0.16.1 introduces the uv distribution under a new publishable identity. Promote one PR at a
time and wait for its complete release chain; Actions concurrency retains only
one pending run, not a FIFO queue.

For a version increase, automatic release admission rereads the active `master`
rules and the exact merged PR. It requires `merged_by` to be GitHub User ID
`7959627`; a different human, a bot, the PR author, or commit attribution does
not qualify. A zero required-approval count is valid, including with the
unattributed-change flag enabled; the local verifier does not fabricate a
second approval. If the live rules require approvals, the existing exact-head,
nonauthor, pre-merge human review checks remain enforced. Unsupported stronger
review policies fail closed. Same-version promotions remain no-ops and do not
need release admission or a native runtime proof.

The candidate binds the successful canonical native run and exact attempt to
the workflow ID/path and workflow blob, and the successful FAST run and exact
attempt to its canonical workflow ID/path and `FAST / Windows` job. Both proofs
bind the producer SHA; the native proof also binds the source tree and resolved
stable OpenCode V2 version/tag/npm integrity, and the source tree must match the
release candidate tree. A missing proof leaves the candidate waiting; a failed,
stale, ambiguous, or mismatched proof fails closed. Before a tag or publication
write, the workflow rechecks the current `master` SHA, version ordering, both
proofs, workflow content, runtime target, and immutable-release state. The
`tag`, `draft`, and `publish` jobs isolate their write permissions and grant
`actions: read` solely to recheck exact same-repository GitHub Actions proof
metadata using their job token. The same repository-bound read route covers
source and workflow identity metadata; credentials are not forwarded on
redirects or sent to npm. All proof and write-boundary checks remain fail-closed.
The tagged archive is qualified on Windows before the matching draft is prepared.

If GitHub's immutable-release setting endpoint is readable, it must report
enabled. If an administrator read is unavailable (401/403), the explicit
`OLYMPUS_RELEASE_IMMUTABILITY_CONFIRMED=true` variable is only an owner
precondition; it is not a release-enable switch or platform proof. A 404 or
other unexpected error fails closed, and publication must still report
`immutable=true`.

On any missing, stale, ambiguous, conflicting, or failed gate, stop at the
exact failed job and preserve its run ID, attempt, producer SHA, tag, and draft
state for diagnosis. Do not manually publish, delete or rewrite a tag, recreate
an orphan tag, or repair an immutable release. A matching draft for the same
version/SHA can use the workflow's supported resume path after all read-only
proofs pass; a mismatched draft, orphan tag, or published conflict is not
resumable. After publication, use the distinct read-only public verification
job; do not repeat publication to repair a verification failure.

### Hosted read-only qualification

The checked-in **Release / read-only hosted qualification** workflow is a
separate optional rehearsal. It accepts a manual dispatch only for the
canonical repository's `develop` ref while `OLYMPUS_RELEASE_ENABLED` is exactly
`false`; it has read-only permissions and does not publish. That variable is
not consulted by the production master-push release workflow. Use this
rehearsal only if its workflow remains available on the current default branch
and its current evidence is still required; it does not activate or authorize
production release.

The run checks the dispatch SHA against current `develop`, then reads current
`master`, its two parents, and associated PR metadata. It requires the current
master SHA to be the exact merge commit of one closed, merged canonical
`develop` → `master` PR whose head SHA is the merge's second parent. It reads
`install.ps1` at the first parent and current master and uses the release
helper's existing stable-version and no-op classifier. It requires the latest
immutable published stable release to match the current master version and its
annotated tag to have the exact workflow-owned identity. It then distinguishes
two valid states:

- **No-op promotion:** equal installer versions; the existing release tag
  points to a different commit and the production tag predicate rejects it for
  current master.
- **Versioned promotion:** the version increased and its published tag points
  to current master. No-op is not applicable. The same tag must be rejected by
  the production predicate when tested against the promotion's actual first
  parent (previous master). This is an explicitly labeled conflict rehearsal,
  not an attempted publication or a conflict on current master.

Missing, malformed, unpublished, inconsistent, or non-conflicting evidence
fails closed. Both paths re-read the branch, release and tag identities before
reporting success; the checks do not constitute an atomic snapshot.

This workflow creates or changes no tag or release and cannot verify
`contents: write` draft visibility or the public installer endpoint lifecycle.
It does not enable release, select a version, or replace the production
master-push/native-workflow-run chain. It is a hosted read-only metadata
rehearsal, not release authorization or an installability claim.

### OpenCode V2 release compatibility proof

Native V2 reads npm metadata anonymously. Only the runtime resolution step
passes the read-only Actions token to the resolver for the exact OpenCode
release tag on api.github.com. This avoids the shared anonymous GitHub quota.
The authenticated request refuses redirects and never falls back to anonymous
access. A 403 without a retry or quota signal fails immediately. When GitHub
signals throttling, the resolver retries only within its existing time budget.
If another attempt is needed, rerun the entire Native V2 workflow so all three
lanes share the same attempt.

For a pending product-version change, first merge the candidate source to
canonical `develop`, then manually dispatch **Native V2 / Permission API** from
`develop`. The reusable proof is emitted only for that exact
`workflow_dispatch` context, after the checkout, renderer check, runtime
resolution and install, all required native assertions, and clean-checkout
assertion succeed. A canonical release preparation PR also emits a
PR-scoped marker after the same assertions; it cannot satisfy the canonical
develop dispatch proof used for promotion or publication. The proof is a
fixed-schema final step name containing the
checked-out commit and tree, native workflow blob, exact resolved runtime
version, run ID, and attempt.

Optionally, dispatch **Release / read-only hosted qualification** from canonical
`develop` with `OLYMPUS_RELEASE_ENABLED=false` when that rehearsal is still
available and useful. Its current-master promotion and tag-conflict rehearsal
supports no-op and versioned promotions. If the develop installer version is
unchanged from master, the compatibility check is not applicable and does not
resolve or gate on current OpenCode drift. For a new product version, it
requires current stable V2 GitHub/npm agreement, matching badges in both
READMEs, and the exact successful native run for the current develop commit.
Dispatch the native lane once for that source SHA and reuse its successful
attempt; another distinct dispatch for the same SHA is ambiguous and blocks.
For a rerun, the latest attempt of the same Actions run is authoritative.
GitHub may add pull request associations to historical dispatch metadata after
a promotion PR opens. These associations do not establish or invalidate a
canonical dispatch: its exact event, repository, source, workflow, attempt
and successful proof marker remain mandatory. Release-preparation PR proof
still requires the exact PR association. This rehearsal remains optional and
does not gate or manually publish a production release.

The required `FAST / Windows` release-qualification lane checks an open
canonical `release/*` → `develop` preparation PR when its installer version
differs from current master. It requires both current stable V2 README badges
and the existing native PR run, bound to the exact PR number, head/base commits,
synthetic merge SHA, tree, workflow blob, runtime and successful attempt.
The gate waits for that run only within a bounded window; if proof is missing,
unfinished, failed, stale or ambiguous, FAST fails. Retry only the failed
release qualification gate after a successful native run becomes available.
No duplicate native suite is launched. A passing preparation PR does not
replace the canonical develop dispatch after integration.

The same lane checks an open canonical same-repository PR from any valid
non-`master` branch into `master` when the product version changes. It requires
the exact current master base, source branch tip, and two merge parents. The
legacy `develop` → `master` bootstrap path additionally retains its exact
develop-tree identity check; topic/release PRs prove the exact synthetic merge
candidate instead of incorrectly requiring its merged tree to equal the head
branch tree. Native V2 runs on that PR candidate and its proof binds the PR
number, head/base commits, synthetic merge SHA, tree, workflow blob, runtime
and successful attempt. Unchanged versions need no runtime proof; forks,
foreign repositories, invalid/self-source refs, stale source branches and
mismatched proofs fail closed.

The master-push candidate rechecks the exact native run/jobs/attempt, source
SHA/tree, workflow blob, and current stable GitHub/npm runtime agreement before
creating or resuming a tag or draft. The write jobs reuse that candidate's
official GitHub release proof and recheck the current npm latest version and
integrity before protected writes, rather than repeatedly scanning the upstream
GitHub release history. Immediately before publication, the publisher repeats the
exact proof, current-master, immutable-state, and npm runtime checks. The proof lookup
uses the fixed canonical workflow ID/path and official public REST API without
an Actions/Checks token permission. Three Windows jobs isolate permission and C2 checks,
the C4 project deadline, and C5 shell cancellation. Each must pass every required
step and report the same source, workflow, runtime and attempt. This prevents
one test's process cleanup from inspecting another test's live descendants.
If a retry is needed, rerun the **entire Native V2 workflow** so all three jobs
produce proof for the same attempt. Partial or mixed attempts block publication. A candidate PR status, display name, or
caller-supplied run ID alone is not proof.

If candidate preparation finds a newer stable V2 target, or the npm latest
identity changes during publication, update both README badges as applicable and
qualify the reviewed source with the current runtime. A stale proof blocks a new
tag/draft or final publication; any existing tag or draft
is retained as recovery evidence and must not be deleted or rewritten. Do not
rerun the campaign just to obtain a different run ID when the exact source,
tree, workflow content, and runtime remain applicable.

GitHub's repository immutable-release settings endpoint requires administrator
read access, which the ordinary Actions token may not have. The workflow uses
the endpoint when accessible and fails if it reports immutability disabled. If
the endpoint returns 401/403, the explicit repository variable
`OLYMPUS_RELEASE_IMMUTABILITY_CONFIRMED=true` is a manual activation
precondition: an administrator must first enable and verify immutable releases
in repository settings. That variable is an owner assertion, not live platform
proof; remove it before changing the setting. A 404, unset assertion, or any
other API error fails closed. The workflow additionally requires GitHub to
report `immutable=true` after publication.

The automated chain qualifies the exact producer SHA and native compatibility
proof read-only, creates or verifies an annotated tag, and runs the exact tagged
source archive through the isolated Windows release qualifier before preparing
a **draft**. The draft contains only `install-olympus.ps1` and
`install-olympus.sh` bytes read from that exact commit; their SHA-256 values and
the reviewed notes are checked before publication. Separate jobs hold
`contents: write` only for tag creation, draft/assets, or publication. Those
jobs do not check out repository code or execute tests/assets; there is no PAT
and no second workflow triggered by the `GITHUB_TOKEN` tag/release writes.
Existing mismatched tags, releases, asset digests, ownership, or immutable
state are conflicts; the workflow never moves, deletes, recreates, or edits a
published release. These steps are automatic: do not manually create or publish
the draft or attach assets. After tag qualification, the workflow creates or resumes the matching **draft**,
attaches both assets **before publishing**, and checks each uploaded asset's
reported SHA-256 digest and size against the tagged source to verify its bytes match the tag; it does not download
the uploaded files for a byte-for-byte comparison. Publication remains
workflow-only, requires immutability enabled, and verifies the release's
immutable status afterward.

The release workflow serializes its runs but GitHub keeps only one pending
concurrency run and a newer pending run may replace it; this is not a FIFO
queue. Promote one PR at a time and wait for its workflow to finish before
merging another. Every writer rechecks current `master`, but a branch update
can race with a remote API operation; sequential promotion is an operational
precondition. If a failed run left an orphan tag, do not delete or recreate it;
investigate and advance only through an authorized new version. A matching
draft for the same SHA can resume after the read-only gates pass.

### Public installer evidence

After publication, the workflow checks `releases/latest`, immutable stable
metadata, the annotated tag and both public asset downloads. Before announcing
availability, verify the installer lifecycle separately for the intended
version. Always use a published release or its exact tag for executable
installation sources. The historical Linux v0.12.8 result covers that version only.

For [v0.28.1](https://github.com/Edulynch/OpenCode-OlympusAgents/releases/tag/v0.28.1),
the [publication workflow](https://github.com/Edulynch/OpenCode-OlympusAgents/actions/runs/52710106098)
verified both assets. The [hosted Windows lifecycle run for PR #555](https://github.com/Edulynch/OpenCode-OlympusAgents/actions/runs/52712134462)
then installed the public latest release on a disposable runner. The CLI reported
v0.28.1. Tagged `-VerifyOnly` left the fixture unchanged and made zero OpenCode
calls. Uninstall removed the CLI and eight managed files, preserved the user
configuration and sentinel bytes, and left both PATH values intact. The run
used an OpenCode stub. The manifest reported `installed_from_commit: "unknown"`.
The verifier independently matched the annotated tag to
[`ce429ca`](https://github.com/Edulynch/OpenCode-OlympusAgents/commit/ce429cadca37c9aeabd63f31f9fac514bc31330d).

### Upgrade and removal evidence for v0.28.1

On 2026-12-30, a separate local check completed the public upgrade and
removal sequence on Windows with temporary profile and uv directories
(OpenCode stub) and as an unprivileged user in an Ubuntu 24.04 container
without host mounts. The first attempt had stopped at GitHub's anonymous API limit.
Both reruns completed after the quota reset.

1. Start with a user-owned OpenCode configuration and a binary sentinel.
   [Install the exact v0.28.0 tag](INSTALLATION.md#install-a-specific-version)
   and check both the CLI and manifest versions.
2. Check the public latest installer against the published digest and tagged
   bytes. Run `.\install-olympus.ps1 -Update` on Windows or
   `sh install-olympus.sh update` on Linux. Both reported v0.28.1 in the CLI
   and manifest, preserved the user marker and passed
   `olympus doctor --scope global`. On Windows the tagged `.\install.ps1 -VerifyOnly`
   also passed with an unchanged fixture snapshot and no OpenCode calls.
3. Run the tagged `.\uninstall-olympus.ps1` on Windows or
   `sh install-olympus.sh uninstall` on Linux. Both removed the launcher,
   uv package environment, manifest and all eight managed files tracked across
   both versions. Both restored the original configuration and preserved the
   binary sentinel byte for byte. Windows user and machine PATH stayed unchanged.
   The public latest release ID remained `503623789` throughout both checks.

The post-uninstall file inventory covered the OpenCode configuration, uv tool
and launcher directories. Both platforms retained the shared writer lock file
`.olympus-cli-edit.lock`. On Linux, uv also left `.lock` and `.gitignore` in
its tool directory. An empty uv uninstall in a separate container directory
produced those same two files. These checks cover the installer lifecycle
without provider calls or model inference.

### Hosted Windows lifecycle procedure

The [`public Windows lifecycle workflow`](../.github/workflows/public-windows-lifecycle.yml)
runs for same-repository PRs to `develop` or `master` that change that workflow or
`tests/release/verify-windows-public-lifecycle.ps1`. On a disposable Windows
runner it pins the latest stable, immutable release by ID, checks its annotated
tag against the target commit and verifies the public installer against the
release digest and the Git blob. A change to the selected release during the
test fails verification.

Only the parent verifier uses the read-only token for repository API calls.
It rejects redirects and removes the token from the environment before running
any downloaded script. Public downloads and the published installers run
without credentials. Authenticated release clients and writers also refuse
redirects, including those to another path on the same host.

The test installs into isolated uv directories, checks `olympus version`,
runs the tagged `.\install.ps1 -VerifyOnly` and verifies that uninstall removes
the CLI and managed files while preserving user data and PATH. Look for
`PUBLIC_WINDOWS_LIFECYCLE: PASS` in the hosted log. All other
profile/config/CLI roots and an OpenCode config sentinel are fixture-isolated;
the existing deterministic OpenCode stub is used, with no live OpenCode, model,
provider, or agent evidence. A `.git`-less public
archive may record `installed_from_commit: "unknown"`: the test reports that
value without treating it as provenance. The release commit is verified
separately through the exact immutable release and annotated tag, so the
manifest's `unknown` is not substituted for source verification. This check
does not independently verify a cryptographic signature.

The intended public URL is:
`https://github.com/Edulynch/OpenCode-OlympusAgents/releases/latest/download/install-olympus.ps1`.
This procedure is documentation, not authorization to change a version, tag,
release setting, PATH, or real installation. Public release identity must be
verified for the intended version; prior release availability does not establish
current public installer lifecycle qualification.

### Source and hosted-state boundaries

The checked-in `Promotion source` guard and reusable PR proof admit valid
canonical same-repository non-`master` sources into `master`, while preserving
the `develop` → `master` bootstrap flow. The separate read-only qualification
is still a manual `develop` dispatch gated by
`OLYMPUS_RELEASE_ENABLED=false`. Neither is a production release switch. The
production release workflow itself has no manual dispatch or
`OLYMPUS_RELEASE_ENABLED` gate.

Local workflow definitions do not establish the current default branch, file
availability from that branch, live required-check/review settings, status-app
attribution, whether an eligible human merge starts the full Actions chain,
`develop` retention/automatic branch deletion, immutable-release settings, or
public endpoint lifecycle. Verify each hosted prerequisite before the separate
maintenance action. The public Windows latest-endpoint install,
VerifyOnly/uninstall lifecycle remains a distinct hosted gate; static or
mocked qualification is not a substitute.

## Optional native Git hooks

The checked-in `.githooks/pre-commit` and `.githooks/pre-push` are **opt-in** and are never installed by cloning OlympusAgents or by an Olympus installer. The pre-commit hook runs the Python secret gate with the official Gitleaks `v8.30.1` executable acquired only from supported release archives whose pinned SHA-256 is verified before execution. It scans Git's active staged-index diff (including an alternate `GIT_INDEX_FILE` used for partial commits), fully redacts and suppresses scanner output, and blocks on a finding or any acquisition/scanner error. It requires Python 3.11+ and network access when no verified archive cache is available; it needs neither pre-commit nor Go. `OLYMPUS_GITLEAKS_CACHE_DIR` may name an optional cache, whose archive is hash-checked on every use.

The native pre-push hook reads Git's update records from stdin. Empty input and deletion-only pushes run no checks because no content is going out. Exactly one non-deletion ref is supported per invocation; multiple content updates are rejected rather than partially qualified. Its local object must peel to the clean checked-out `HEAD`, including annotated or lightweight tags pointing there. A first push/new remote ref checks all tracked paths; later updates use the remote-old-to-local commit diff, retaining deleted paths. If the remote's old object ID is unavailable in the local object database, the range cannot be verified and the push fails closed; fetch that remote history and retry. Push one checked-out branch or a tag at `HEAD` at a time.

For content pushes, the gate requires tracked files and the index to be clean and never stashes or resets user state. It always runs the documentation checker, then runs the existing offline **FAST** profile when any changed path is not documentation-only. Root Markdown and Markdown/images under `docs/` or `specs/` are documentation-only; Core/prompts, tests, code, configuration, and unknown paths select FAST. FAST requires PowerShell 7 (`pwsh`). A manual `python -B scripts/pre_push.py` invocation remains separate and checks all tracked paths without inventing a pushed ref. Push checks do not run Gitleaks, FULL, RUNTIME, or runtime/API checks. The hooks are locally qualified only on Windows with Git for Windows, Python 3.11+, and PowerShell 7; no Linux/macOS hook support is claimed. Hooks can be bypassed; CI secret/history and qualification gates remain mandatory.

From the source checkout root, before opting in, inspect all current Git hooks, the effective `core.hooksPath`, any hooks redirected there (not only `pre-commit`/`pre-push`), `.githooks`, the current branch, and linked worktrees. Switching `core.hooksPath` replaces the active hooks directory and can bypass unrelated hooks; reconcile existing hooks manually before proceeding. In Windows PowerShell:

```powershell
git status --short --branch
git branch --show-current
git worktree list

git config --show-origin --get core.hooksPath
$configuredHooks = (git config --path --get core.hooksPath 2>$null | Out-String).Trim()
if ($configuredHooks) {
    $hookDirectory = if ([IO.Path]::IsPathRooted($configuredHooks)) {
        $configuredHooks
    } else {
        Join-Path (Get-Location) $configuredHooks
    }
} else {
    $hookDirectory = (git rev-parse --path-format=absolute --git-path hooks).Trim()
}
Get-ChildItem -LiteralPath $hookDirectory -Force -ErrorAction SilentlyContinue
Get-ChildItem -LiteralPath .githooks -Force -ErrorAction SilentlyContinue
```

Only after reconciling that state, enable both native hooks for this repository:

```powershell
git config --local core.hooksPath .githooks
```

Git runs hooks only when their committed mode is executable. When publishing from Windows, maintainers must preserve mode `100755` for both hook files, for example with `git add --chmod=+x .githooks/pre-commit .githooks/pre-push`; this is a publication detail, not part of local activation.

The setting is local to the repository and may affect sibling worktrees. It persists across branch changes: before using an older branch, verify that it contains `.githooks` and the referenced scripts; otherwise restore the prior hook path or unset the local setting until returning to a branch with these hooks.

For rollback, restore the exact prior **local** value if one existed:

```powershell
git config --local core.hooksPath '<previous-local-value>'
```

If there was no prior local value, remove the opt-in setting:

```powershell
git config --local --unset core.hooksPath
```

That returns Git to an inherited global/system path if one exists, or its default `$GIT_DIR/hooks` directory if none exists. Local hooks remain optional and do not replace CI: CI independently scans tracked and non-ignored current files plus selected Git history. Its pinned release archive uses bounded retries and may be cached by the workflow; each downloaded or restored archive must pass the expected SHA-256 check before execution. A cache-write failure after verified download does not abort scanning, because caching is optional.

## Architecture

Olympus Core defines canonical role responsibilities, model intent, routing, authority, result lifecycle, and contextual maintenance semantics; see the [contextual maintenance policy](../olympus/policies/maintenance-context.md). OpenCode is the only currently supported runtime and the target for new capabilities. The six current roles include two OpenCode primaries: Kael is the execution orchestrator; Atlas is a separate primary and direct read-only advisor. Kovan is the developer for scoped implementation. Maintenance uses Kael's normal workflow, selected from the identified target repository and task intent.

### Current support and adapter contract

- **OpenCode — only supported runtime.** Preserve the installed contract and generated outputs.
- **Codex — native global delegation.** Follow the [adapter lifecycle](HARNESSES.md#native-codex-coordinator)
  and test in a temporary Codex home. The FAST renderer suite owns global ownership, discovery
  collisions, rollback, agent schema and the absence of parent overrides. Studio covers server-bound
  previews and stale requests. uv verifies packaged discovery and the update lifecycle.
- Public install/update/uninstall is global/OpenCode-only. Project-scoped OpenCode configuration, overrides, apply/recovery, status, and read-only doctor remain separate CLI behavior, not project installation.
- Use current OpenCode evidence for runtime qualification; static checks do not establish live runtime behavior.

The OpenCode capability contract and its evidence are documented in the [harness guide](HARNESSES.md) and [capability matrix](HARNESS-CAPABILITIES.md).

Kael checks feasibility, repository identity, and task scope using minimal preflight. For execution, Mission Readiness adds the acceptance path, roles and tool capabilities, Git/external effects, predictable native ASK/DENY, decisions, independent work and stop conditions before expensive work. `READY` proceeds without artificial questions; `NEEDS_UPFRONT_DECISION` groups material choices and missing authorities in one initial request, naming what each answer unlocks; `IMPOSSIBLE` stops doomed work early with the exact cause. Host ASK still requires a real native decision. Reuse existing authorization for investigation, edits, tests, corrections, commit, push and PR across phases.

For work on this repository, the [maintainer workflow](../AGENTS.md#change-and-validation-boundaries)
includes ordinary merge after review and successful CI, followed by verification of the integrated
commit and issue reconciliation. Follow any narrower task instructions. Release publication remains
a separate decision. This repository policy does not change permissions in consumer projects.

The same Kael workflow handles OlympusAgents development and ordinary project work; there is no separate maintenance command, role, or authorization plane. Kael reuses available evidence and handles routine project reads, targeted searches and native read-only consultations directly where authorized. It delegates implementation and technical validation to Kovan and retains acceptance. The native `/goal` surface remains opt-in and user-selected where available. Feasible work uses only materially needed task-scoped discovery (none, targeted, or bounded subsystem), widening only for an unresolved target/boundary, evidence of wider impact, or a genuinely repository-wide request.

Continue independent authorized work while another workstream is blocked. Preserve evidence, reconcile children, and group any late material questions when useful progress is exhausted; never replay an indeterminate effect. `BLOCKED` means a required acceptance criterion cannot be met, not that an optional check, release-only gate, or independent gap is unrun. See the [execution blocker dispositions](../olympus/policies/routing.md#execution-blockers).

### Authority Grants — beta.3

Permission outcomes are explicit: **ALLOW** means an in-scope tool can run
directly; **NATIVE_ASK** means an otherwise eligible exact operation may be
attempted so OpenCode can request one-shot user approval; **DENY** means do not
invoke the tool. NATIVE_ASK is not prior user approval. A worker returns
`NEED_AUTHORITY` only when it discovers a legitimate path/operation not yet
delegated to it, with exact operation, minimum scope, repository root, reason,
and blocked task. Children cannot ask the user or self-escalate. Kael reconciles
outstanding results, then verifies role, ownership, and user prohibitions before
classifying/redelegating. Native ASK consent is obtained in OpenCode's permission
UI, not duplicated by a Kael QUESTION.
If no applicable native ASK exists and the request is not already ALLOW,
compatible needs may be consolidated into one precise Kael QUESTION under the
Question Barrier.

An Authority Grant is a current-task delegation field, not a persistent ACL:

```text
agent: kovan
operation: WRITE_SCOPE (create/update only)
scope: .opencode/plugins/foo/**
repository_root: <canonical affected repository root>
permission_mode: NATIVE_ASK
lifetime: current_task
task_id: <current task identity>
```

The authorized agent, operation/effect, paths/refs, repository root, and task
must match exactly; the grant expires at task end and never covers siblings,
other agents or inferred operations. For NATIVE_ASK, Kael delegates the exact
agent, operation/effect, WRITE_SCOPE, repository root, task identity and
permission mode; Kovan attempts that tool once without textual pre-authorization
and waits for the native permission result. Approval allows continuation;
rejection/cancellation means stop with no fallback or retry. A write grant does
not authorize deletion, rename, destructive replacement, Git side effects or
other high-impact work. Role/tool limits continue to apply. User prohibitions
(including "do not modify .opencode") deny without a question. The `.opencode`
prefix is not proof of ownership. Kovan's native edit ALLOW rules for
`.opencode/{skills,plugins,agents,commands}/**` are followed by exact Olympus
asset denials from the renderer inventory, plus reserved Activity and
installation records. They never replace positive ownership evidence, exact
`WRITE_SCOPE`, and checks for manifest or receipt collisions. Manifest-owned
resources are protected even when a path matcher cannot identify ownership.
Do not special-case project names.

Project-owned root or `.opencode` `opencode.json[c]` requires explicitly
authorized scope and intended effects and reaches native ASK. Kael must not also send a duplicate QUESTION
for that consent. The same `opencode.jsonc` filename can be installer-owned or
a generated candidate; direct edits to those are still denied by contract.
Unknown ownership, global config, authentication and credentials remain outside
project write authority. For installed resources, use the separately authorized
supported install/update/apply/uninstall flow; `--force` is not ownership.

For authorized self-development, prove the OlympusAgents target and absence of
foreign work, then assign the exact `RENDER_GENERATED_OUTPUTS` effect to Kovan.
Kovan changes canonical source, runs the official renderer and its read-only
check, rerenders to verify zero writes/prunes, and inspects the diff. Kael
accepts the evidence; any additional check must establish a distinct required
criterion. Generated paths are
not manual edit targets, and candidate production does not activate or install
them. Shell is not a path sandbox and must not bypass scope, ASK or DENY. When
reload can affect the executing session, establish an isolated executor or
validation environment as appropriate; a new session alone is not isolation.
No switch to `build` is part of this workflow.

The project-wide `external_directory` default is ASK, not blanket ALLOW or DENY;
OpenCode agent metadata must not append wildcard `external_directory` rules.
OpenCode evaluates agent rules after project rules, so an agent-level wildcard
ASK can override a more-specific project or runtime DENY. This supports
repositories outside the current root—including monorepo/sibling/multi-repo
layouts—only with effective native permission and exact Kael scope. Layouts
are not hardcoded. Native DENY is never elevated by text, WRITE_SCOPE, or an Authority Grant. Repository identity
classifies whether canonical OlympusAgents source is the task target; it does
not grant access to a separate checkout or installed Olympus runtime resources.

The active repository is the verified target of the task, not implicitly the
OlympusAgents source checkout. Each repository receiving source edits needs its
own canonical root and bounded, repository-relative WRITE_SCOPE; a scope for one
root cannot grant access to another. Separately requested non-source external
effects (for example, temporary test artifacts, a shared Git hook, or a global
installation) require an exact target, operation, effect, and applicable native
permission rather than a fabricated repository-relative WRITE_SCOPE. Unrelated
external files, protected paths, and native DENY remain off-limits. Ordinary
test/build temporary output does not grant permission for unrelated source edits.

### Trivial task / authority fast path

For a small deterministic change with known scope and established ownership,
one scoped Kovan writer is sufficient when there is no
architecture/uncertain-diagnosis/cross-subsystem or high-risk work and acceptance
can be checked cheaply from supplied evidence. Kovan may run focused checks as
part of implementation. Kael evaluates that evidence for acceptance; it does
not implement or execute technical validation. Veyra is not
required to rediscover established ownership, and Vera/Atlas/other roles are not
invoked just because they exist. Kovan runs focused checks assigned to the
implementation; explicit independent review remains required
when requested. An answer available from existing context uses no tools or
children. This is an eligible-task policy, not an automatic route for every
apparently small task.

For an eligible scoped `NATIVE_ASK` write, Kael determines exact operation,
`WRITE_SCOPE`, repository root and ownership before launch; one Kovan writer is
the only child, attempts the exact native operation, and waits for OpenCode's
native Approve/Reject result. Approval permits the operation to continue but
does not expand scope. Kael evaluates supplied evidence against the requested
target and exact scope proportionally.
Acceptance follows the real objective: a trailing newline is immaterial unless
exact bytes were explicitly required. Material validation failure, uncertain
ownership, scope expansion, unknown root cause, cross-subsystem/architectural
work, security-sensitive or destructive/high-risk behavior, conflict/drift, or
a true need for review exits this path and returns to normal orchestration.
Reconcile the original writer before dependent work; do not retry a completed
and accepted operation or irrelevant formatting. Retry only for a material
acceptance failure with a reconciled original and a justified different bounded
strategy.

Evaluate orchestration effort proportionally to the task. Assess useful work, correct outcomes and unnecessary coordination using representative observed tasks when behavior changes; a synthetic scheduler does not prove agent behavior or wall-clock improvement.

### Phase 3 — role purity and iterative evidence (shipped)

This section preserves historical phase evidence and former role names; it is
not current dispatch guidance. Use the six-role roster and routing guidance
above for current work.

**DO YOUR ROLE; DO NOT ABSORB ANOTHER ROLE TO SAVE A HANDOFF.** Kael owns Preflight,
routing, dependencies, session families, reconciliation, retry decisions and final
synthesis; it evaluates supplied evidence and does not perform repository exploration,
technical research, implementation, or technical validation. Veyra supplies
discovery; Kovan implementation; Nox runtime/test evidence; Vera independent
review. Atlas, as a separate primary, can collect bounded read-only evidence,
analyze architecture and plan a handoff without implementing or running tests.
Thales reasons over actual
evidence under the existing Diagnostic Gate; straightforward bugs do not trigger
Thales. Reasoners identify hypotheses and discriminating evidence, not execute
specialist work or self-review in place of Vera.

The certified **KAEL_MEDIATED** topology is USER/ROOT → Kael → Thales →
EVIDENCE_REQUEST → Kael → worker → evidence → Kael → SAME Thales session → decision
→ Kael → execution/finalization. Reasoners and workers are direct Kael children;
reasoner-to-worker subagents hit the native depth limit (1). A bounded request
names TARGET_ROLE, QUESTION, SCOPE, WHY_NEEDED and EXPECTED_DISCRIMINATION.
Kael checks role, scope, novelty, dependencies and plane boundaries. Follow up
narrowly only when material new information is expected. The first Thales call
requires the Diagnostic Gate, the second requires completed bounded action and
material new evidence; no third automatic call.

An open evidence round inherits Issue #1 safety: missing tool output never means
FAILED worker evidence or retry permission. Retain the known original worker,
wait, reconcile, consume once and only then re-consult the SAME Thales session.
Pending or indeterminate evidence does not complete the round. Unknown execution
stops as COMPLETION_UNCONFIRMED without an invented empty packet or replacement
worker. Kael finalizes only after terminal reconciled workers, actual evidence,
consumed reasoner final result, root synthesis and zero unresolved/unknown work.
The conservative two-consultation Thales budget remains in force: initial request,
worker evidence, then a final Thales consultation is possible. If Thales asks for
a second evidence round on call two, a third automatic consultation to conclude
is **not** allowed. Stop for explicit user authorization before any third Thales
consultation, and require a terminal/reconciled/validated second evidence round;
do not count an unconsulted reasoner conclusion as complete.
The historical static/synthetic role-purity fixture is no longer a current qualification gate; review the actual outcome when changing agent behavior.
Live qualification was executed by the user, not by this integration task.
Issue #1's normal-child result reconciliation remains authoritative. Phase 3 user-executed
live Case A (`ses_f21e09d97ffeiyjqAvmZuDRxa9`) confirmed Kael-mediated,
role-pure one-round evidence and the same Sorin session continuing twice;
Case B (`ses_f21dad776ffevU6A5qKcenexjh`) confirmed zero Sorin consultations
on a simple deterministic defect. Both families completed with zero unknown or
unresolved work. Phase 3 evidence class: USER_EXECUTED_LIVE_EVIDENCE; see the
[historical manual fixture instructions](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/5e9bec1a5eb51d9bfcac93931f0d165a48b4a53c/tests/role-purity/RUNME.md).

## Local/bootstrap installation

The public installer is global/OpenCode-only; use the current [installation guide](INSTALLATION.md) for supported installation and safety instructions. Project-scoped CLI configuration features are also available for OpenCode: model overrides, preview/apply, matching recovery, status, and read-only doctor. They do not install a project.

### uv CLI distribution

The product release version has one canonical source in `.project-version`.
The `olympusagents` package uses that version; release-managed resource
manifests record the selected source version, while local-source manifests may
record `local`. Package and resource changes have separate lifecycle engines. [`olympus update --execute`](INSTALLATION.md#update-the-cli-and-opencode-together) coordinates both and preserves the previous CLI for recovery.
Installed `olympus install` and `uninstall` manage global OpenCode resources only. Install uses the selected local source for both installation and refresh; it never acquires a release. `olympus update` checks official latest immutable stable release metadata and prints the pinned uv install command when newer. `uv tool install <verified
newer source>` upgrades the CLI package only, while `uv tool uninstall
olympusagents` removes only that package. The public release bootstrap is a
separate combined lifecycle. `olympus version` reports only the local CLI version;
`olympus doctor` checks resources against the selected source and can report a
version or managed-resource mismatch without repairing it.

v0.16.1 introduces the uv-managed CLI, following the pre-uv v0.15.5 release.
Public Fast Install selects the latest immutable published stable release; source
qualification alone does not establish public availability or lifecycle.

Choose the fixture by the guarantee under review. All three use disposable
roots. Public release verification remains a separate gate.

| Guarantee | Local check | What it establishes |
| --- | --- | --- |
| Current uv lifecycle and recovery | [`python -B tests/uv_distribution.py`](../tests/uv_distribution.py) | Real uv installs local source versions. The self-update case forces a refresh failure, verifies rollback, then retries the update and checks personal data. |
| [Linux side-by-side transition](INSTALLATION.md#one-time-linux-cli-transition-from-v0155) | [`python -B tests/uv_migration.py`](../tests/uv_migration.py) | Separate uv tool and bin directories select the candidate via process-local `PATH`. The pre-uv launcher, package, settings and resources remain intact and verifiable with their original source. |
| Historical inventory and current installer safety | [`python -B -m unittest discover -s tests/harness-core -p test_global_linux.py -v`](../tests/harness-core/test_global_linux.py) on Linux | Read-only diagnostics require the exact historical manifest and inventory. Separate cases cover rejected inventories, ownership, locks, pending transactions, ACL checks and recovery. |

The two Linux checks need the v0.15.5 Git object pinned in
[`fast.yml`](../.github/workflows/fast.yml). Keep the source available in
each independent job. Launcher coexistence cannot establish that diagnostics
reject a mismatched inventory. Neither check authorizes an in-place migration
of old manifests or requires a release earlier than v0.15.5.

## Managed installation and recovery

An existing current-format project manifest at
`.opencode/orchestrator-install.json` uses `schema_version=1`,
`scope=project`, `installed_harnesses=["opencode"]`, an
explicit nonempty `installed_version` and `installed_from_commit`, and the
current 11-path managed inventory with SHA-256 hashes: six agents, two
Activity files, two generated scripts, and root `opencode.jsonc`. Optional opaque
harness-provenance or detection metadata is not ownership. An existing current
global manifest uses the same path and schema with `scope=global`, exactly
OpenCode, `installed_version=local` or a release tag, a nonempty
`installed_from_commit`, and a valid `default_agent_receipt`. With an existing
user-owned global config, the eight base resources (six agents and two Activity
files) are managed and the config remains unowned; when Olympus creates the
config, all nine resources are managed. Global inventory excludes the two
generated scripts and has no task-command files.
Both forms are current.

The generated direct-shell deadline artifact is project-only and inert unless explicitly registered. Its native `execute.before` behavior is checked by the isolated C4 lane in the [native permission API workflow](../.github/workflows/native-permission-api.yml); local hook tests do not establish native OpenCode behavior. See the [harness guide](HARNESSES.md#optional-direct-native-shell-deadline) for option provenance, bounds, foreground semantics, and unsupported Code Mode/service use.

The C6A read-only reconciliation witness extends the existing C4 native lane,
without another service startup or new model request. The operator retains
the fixture session, original shell call, shell ID, command, location and
start time, independently reads the exact terminal shell record and bounded
captured output, and checks partial file effects. It excludes the notification
from the observer input; the real native notice remains intact and is checked
independently. Missing or stale fixture receipts are refused. Existing idle
location reloads are reused to check the same original evidence and notice,
unchanged partial effects and absence of replay. A missing/incomplete retained
shell result after idle reload is explicitly COMPLETION_UNCONFIRMED and yields
the C6A PARTIAL marker, not a recovery PASS, even if the owning CI job passes.
A C6A PASS is fixture readback evidence only, not an actual lost-notification
injection, active restart/handoff qualification, automated task recovery, or
authorization to access real session results. No retry, new agent API tool,
production ownership release or automatic remediation is implemented.

The separate C5 native cancellation qualification in that workflow reuses the
disposable authenticated service and deterministic loopback provider, with no
C4 plugin registration. The fixture operator binds a task to a newly created
session before its shell starts; actual native tool-call, shell and job
records must agree before the fixture sends one exact job cancellation.
A sibling task and an independent root must remain running and complete
normally. Process termination is observed before harness cleanup using
PID/start identities. Synthetic mismatches exercise only the fixture's
fail-closed decision, not a native task-level authorization feature.
The public V2 plugin SDK does not expose the exact job-cancel operation;
the authenticated experimental endpoint accepts a job ID, not a task grant
or compare-and-cancel receipt. This test-only increment must not be used as
an agent tool or authority to obtain service credentials, cancel foreign
jobs, or act on real profiles. Missing/stale/terminal evidence is not a
reason to retry. Acknowledgement is not termination; termination is not
rollback or task completion. Cancellation notification evidence is recorded
separately for C6. The extra finite native lane adds one isolated service
startup and approximately one control-command lifetime; compare hosted
job duration after qualification.

Overrides use `schema_version=1` and an `overrides` map; a missing override file
means empty, with project values taking precedence over global overrides and Core
defaults. Unsupported or incomplete installation formats fail closed without
automatic conversion, adoption, or deletion. A complete current-format
installation remains valid regardless of the release that created it. Remove
an unsupported older installation only through its matching release. Managed
drift and unowned conflicts remain protected; no user files are silently
overwritten.

The global configuration may additionally contain
`"orchestration":{"max_children":N}` for integer `N` from 1 to 20; absence means
the Core default of 10. This is a Kael prompt ceiling for direct children per
root session, not scheduler enforcement or a shared cross-root quota. Model and
effort setters preserve it. The renderer accepts an in-memory ceiling, while
the ordinary render/check path retains the Core default bytes; global installer
updates obtain non-default Kael text from the renderer without writing generated
source outputs. Project config remains strict and consumes the global ceiling
only through explicit project config apply.

`olympus completion powershell|bash` prints opt-in current-shell registration.
Completion candidates come from the argparse command tree and do not resolve
the source checkout, read user configuration, inspect the filesystem, or query
providers/networks. Native shell input is passed as framed data to the read-only
candidate route; profiles are never modified automatically.

Olympus does **not** require a globally clean target Git worktree. Unrelated modified, staged, untracked and tool-generated files (including unrelated content under `.opencode/`) are allowed and preserved. Safety is based on explicit managed destinations and ownership hashes, Git-root validation, and path containment; unsafe targets and unmanaged destination collisions still block. The installer never stashes, resets, cleans, stages, or normalizes user work.

For ordinary managed-file drift (not role-consolidation migration), inspect the reported path and manifest, back up any intentional edits, then restore the affected owned file from a known-good installation/revision before retrying. Do not restore retired files after an interrupted role migration, delete the manifest, or force an overwrite to bypass ownership checks. If the manifest itself is damaged or you cannot establish the installed baseline, stop and investigate before reinstalling; preserve unrelated work.

## Qualification

Olympus provides no task slash commands; ordinary work is described to Kael in
plain language. Adaptive parallelism remains bounded by the configured prompt
ceiling and existing gates. `FAST` below names only OlympusAgents' offline
qualification profile, not a user-facing task mode or trigger.

### TFR in software built with Olympus

The canonical **TFR (risk-based focused testing)** decision rule lives in
`olympus/policies/routing.md` and is delivered to Kael through the supported
OpenCode adapter. For an unrelated user repository, Kael
discovers that project's real testing commands and chooses proportionate
  checks; it does **not** assume Olympus's own FAST/FULL/RUNTIME qualifier
  profiles exist there. Kovan runs assigned focused checks; Vera is used only
  when independent review is required, and passing static prompts is not a
  claim about live model decisions.

For example, [Issue #47](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/47)
calls for verifying creation and cleanup of Olympus's temporary Python command
shim, without reproducing generic operating-system permission handling.

The guidance below concerns **qualification of OlympusAgents itself**.
Keep historical coverage and mandatory gates until an evidenced contract
mapping and measured cost justify consolidation; do not delete tests just
because they are slow.

### Choosing qualification by change risk

Choose checks that provide evidence proportionate to the change's risk, affected
surface, available evidence, and acceptance criteria. Do not run FULL by default;
begin with the smallest focused check that establishes the changed contract.

- **Documentation-only changes:** review the content and run `git diff --check`. Do not run FULL or RUNTIME by default.
- **Localized bugs or changes:** first run the directly affected test or qualifier. Add FAST when shared contracts may also be affected.
- **Olympus Core, routing, authority, models, or shared policies:** use focused tests during development; add FAST for affected shared contracts. Use FULL only when cross-layer impact, insufficient narrower evidence, or an existing mandatory gate justifies it.
- **Installers, bootstrap, releases, or compatibility:** run affected fixtures during development. Use FULL only when change risk is material, impact is shared/cross-layer, narrower evidence is insufficient, or an existing mandatory integration/release gate requires it. Installer/bootstrap work alone does not make FULL mandatory.
- **Changes depending on actual runtime behavior:** use focused OpenCode RUNTIME evidence where available. Static or legacy Codex fixtures are not current runtime qualification.
- **Failures:** fix the issue and repeat only the affected verification before widening coverage. Do not automatically rerun all of FULL after every adjustment.
- **Evidence reuse:** reuse a recorded result when it proves the same acceptance criterion and the relevant source revision/working-tree state, configuration, dependencies, and runtime conditions remain applicable. Evidence does not expire solely with age; mark it stale when a relevant input changed or applicability/scope cannot be established. Use revision/diff/context evidence rather than repeating hashes unless integrity or ownership specifically requires them. Unknown evidence is not PASS.
- **External-provider boundaries:** Olympus qualification covers Olympus-controlled components and declared integration behavior. Respect each user's stated economic and authentication constraints; do not impose global prohibitions on API keys or paid providers, and do not change authentication without authorization. Do not investigate a user's subscriptions, billing, external entitlements, or authentication settings absent a specific authorized need. Classify `BLOCKED_PROVIDER_ENVIRONMENT` only when observable evidence shows a blocking failure originates outside the integration contract OlympusAgents controls; defects in OlympusAgents' own integration remain product defects.
- **Non-blocking diagnostics and time:** keep auxiliary-harness failures separate from product outcomes, insufficient evidence, and real security blockers; one does not automatically invalidate another. Whenever duration is collected or reported, record `TECHNICAL_EXECUTION_TIME` (active tool/process execution, excluding waiting and coordination) and `TOTAL_ORCHESTRATION_TIME` (task start through validated completion, including waiting and coordination) separately. Mark unobserved values unavailable; do not infer them.

FAST, FULL, and RUNTIME retain their current behavior, and these rules do not replace existing mandatory validation. RUNTIME does not replace FULL, nor FULL RUNTIME. Do not omit failures or report unrun checks as PASS. Avoid unnecessary FULL repetitions without imposing a rigid limit when material changes warrant further validation. Present the relevant diff and evidence for human review at the end; add no separate automated review stage unless required or justified by risk.

For Core or Codex changes, check both adapters without provider credentials.
Run `python -B tests/harness-core/qualify.py` and
`python -B -m unittest discover -s tests/harness-core -p 'test_renderer*.py'`.
Use `python -B tests/uv_distribution.py` for the installed package, project lifecycle
and OpenCode isolation. Run Studio's browser suite for profile or UI changes.
The hosted Windows offline job, Windows and Linux uv jobs and Studio workflow
cover these layers. Keep the [Windows lab](../specs/009-shared-olympus-core-for-opencode-and-codex/qualification-410.md)
separate. A scripted provider cannot qualify native behavior.

Use the following existing checks as starting points for development validation from the source checkout root. This selection does not replace mandatory project, CI, integration, or release gates. Run affected integration checks when shared contracts or installer behavior are affected. Use an existing RUNTIME slice or native smoke when correctness depends on actual harness, process, or UI behavior; static checks alone do not establish native behavior.

| Change | Recommended check |
| --- | --- |
| Release provenance and version/tag policy | `python -B -m unittest discover -s tests/release -p 'test_release_workflow.py' -v` |
| Release-facing README, changelog, or documentation contracts | `pwsh -NoProfile -File ./tests/release/tag-transition-stability.ps1` |
| Olympus Core, renderer, or OpenCode adapter contracts | `python3.11 -B ./scripts/render_harnesses.py check --harness opencode`<br>`python3.11 -B ./tests/harness-core/qualify.py` |
| Prompt-only behavior changes | Review the actual instructions and use representative outcome evaluation when needed; no synthetic prompt gate. |
| Activity HUD presentation logic | `node --test ./tests/activity-hud/activity.test.mjs` |

### Unified contributor profiles (Issue #11)

From the source checkout root, run exactly one selected profile:

```powershell
pwsh -NoProfile -File ./scripts/qualify.ps1 -Profile FAST
pwsh -NoProfile -File ./scripts/qualify.ps1 -Profile FULL
pwsh -NoProfile -File ./scripts/qualify.ps1 -Profile RUNTIME
```

The profile selections are defined in
[`scripts/qualify.ps1`](../scripts/qualify.ps1); CI can add checks outside those
profiles.

**FAST** is offline-only: tag-transition documentation stability, pre-push tests, Harness Core structural and renderer checks, detached renderer tests, bootstrap source validation, and native configuration metadata checks. It does not establish model compliance, native runtime behavior, or concurrency. It does not render outputs in the source checkout.

**FULL** runs the FAST checks once, with tag-transition stability covered only inside the nested release qualifier, then the offline global OpenCode API-query
contract, the Windows global-installer fixture, the release qualifier with
`-MockOpenCode`, installer compatibility, and dirty-worktree checks, followed by the Offline
slices of Authority, Activity HUD, roster retirement, Atlas, Talos, Phase 4C,
and Autonomy. These slices check the current six roles and reject retired agents. They run
local installation, history, upgrade, drift, conflict, and native metadata checks;
Activity also runs its local Node presentation tests. For bootstrap-driven
offline fixtures only, they temporarily put the existing
`tests/release/fixtures/opencode.ps1` qualification stub first on `PATH`, then
restore the original process environment. That explicit deterministic fixture
supports installation setup; its output is not treated as live OpenCode
discovery or effective-runtime evidence, and RUNTIME never uses its output as
runtime evidence. The
FULL dirty-worktree installer check uses the same fixture only for its local
OpenCode `--version` preflight. FULL does not contact a real OpenCode runtime.
It does not call tag-transition stability a second time; that check is
already nested in release qualification. Phase 11's historical corpus is
retained as evidence, not executed as current contract tests by these profiles.

| CI check | What it verifies |
| --- | --- |
| [`FAST / Windows`](../.github/workflows/fast.yml) | Required for `master`; contributor PR CI runs on both `develop` and `master`. Runs offline FAST (including tag-transition stability), release policy tests, authority checks, the packaged CLI lifecycle with mocked release downloads, native PowerShell completion, and isolated installer and worktree fixtures. Requires the separate mocked release qualification lane for PRs into master and from `release/` branches. The post-install fixture uses mocked OpenCode. |
| [`Read-only and integrated CLI coverage / Linux`](../.github/workflows/fast.yml) | Read-only CLI without TOML Kit, followed by integrated CLI tests in a dedicated environment. |
| [`Project manifest, writer-lock, and CLI safety`](../.github/workflows/fast.yml) | Shared Python manifest and lock tests on Windows and Linux. Windows retains PowerShell-specific coverage; Linux checks the POSIX launcher, global install, packaged CLI, and release routing without PowerShell. No macOS runner. |
| [`Secret and link gates`](../.github/workflows/secrets.yml) | Secret scanning and documentation links on Windows and Linux. |
| [`Native V2 / Permission API`](../.github/workflows/native-permission-api.yml) | Three Windows runners exercise real OpenCode V2 with local model stubs. The permission check rejects ASK through the API. It does not cover interactive UI or hosted inference. PR proof is scoped to the candidate. Publication requires the matching master push proof. |
| `Release qualification / Windows (mocked)` | Read-only full release qualification of the exact PR merge candidate on promotion and release-preparation PRs; required through the FAST aggregate. The separate manual hosted preparation also checks current native proof for a version-changing develop candidate. No tag, draft, publication, provider inference, or live permission evidence from the mocked lane. |
| [`Promotion source`](../.github/workflows/promotion-guard.yml) | Base-owned PR metadata check that writes a distinct status to the exact PR head. Hosted source-app attribution and ruleset association still require platform verification. |
| [`Release / immutable master promotion`](../.github/workflows/release.yml) | Opt-in exact-SHA provenance, read-only candidate/tag qualification, isolated tag/draft/publish jobs, and public metadata/asset-byte checks. Real public installer lifecycle remains a separate pending gate. |

A local FAST pass is not a pass for all CI jobs. Use display names that describe
the behavior and distinguish real runtime from mocked fixtures. Keep required
check names and internal `unittest -k` selectors stable; compare the selected
cases if you change a selector or the test names it matches.

**RUNTIME** does not include FULL or FAST. It runs external-work ownership
disposable process cases and the effective-agent/plugin checks selected in
[`scripts/qualify.ps1`](../scripts/qualify.ps1); consult that source for the
current slice list. A profile run is not by itself an all-role or model-prompt
qualification.
Managed-file drift and fail-closed refusal/preservation checks for unsupported
older manifests and retired-resource conflicts remain in FULL Offline and the
direct Both qualifier, not RUNTIME; they do not assert migration, adoption, or
automatic cleanup.
Authority Runtime builds a unique fixture under
`C:\Users\Public\olympus-authority-qualification`, copies only the current
canonical `olympus` sources plus the renderer and bootstrap scripts, renders
OpenCode outputs there, and bootstraps them into a minimal Git project. The
bootstrap uses the existing qualification stub from a child-only `PATH`; its
output is setup evidence only. Runtime runs its queries from the fixture
project: `debug paths` first confirms isolated paths, then Runtime starts an
owned loopback OpenCode service on an ephemeral port and verifies its isolated
XDG state registry. The subsequent `debug config`, authenticated
`GET /api/integration`, and `debug agents` queries use that same backend. The
integration request verifies only response shape and the returned
`location.directory`; a 200 may arrive before plugin activation completes
([upstream regression #63814](https://github.com/anomalyco/opencode/issues/63814)),
so it is not a readiness signal. `debug agents` uses OpenCode's bounded internal
wait in V2.3.2/V2.4.0; the fixture adds no polling loop or arbitrary sleep. The
Authority runtime check requires each of the 11 expected Olympus IDs exactly
once while allowing additional OpenCode built-ins, and evaluates their effective
permission rules. The API request uses only the service password from the
fixture registry. Runtime checks that the registry still names the owned
process after each query and verifies the owned loopback listener before
stopping the service.
Cleanup confirms process exit and drained streams, then removes the fixture;
cleanup or removal failures fail qualification.
Offline makes no real OpenCode calls; Both runs Offline plus this same Runtime
path.
Fresh fixture installs needed by runtime checks are part of their setup;
unrelated offline suites and manual interactive smokes are not run. If OpenCode
is unavailable, dependent checks are `NOT RUN`, never PASS; the
aggregate is `PARTIAL` (exit 2). Only an explicitly designated missing
prerequisite can produce `NOT RUN`; an unclassified child exit 2 is a failure.
OpenCode global custom-agent discovery is `SUPPORTED` for isolated Windows
V2.0.26 (Issue #7: real v0.4.6 global install, loader active, 12/12 agents,
2/2 controls, Kael configuration-level selection). The unified RUNTIME profile
still excludes the historical long-running `tests/global-runtime/qualify.ps1`:
that diagnostic does not yet observe plugin activation completion, so an early
empty roster is inconclusive. Do not repeat it as a release gate or infer model
execution from the reported discovery PASS. Historical Codex global-runtime
evidence is not current product support.
A completed RUNTIME profile still does **not** qualify interactive child
execution, native ASK UI or human approval/rejection, the question race, or
Activity TUI rendering; those remain separately observed/manual
evidence. The 2026-11-23 bundled Windows OpenCode V2.4.0 Authority Runtime
result and its evidence scope and limits are recorded in the
[V2.4.0 evidence](HARNESSES.md#opencode-240-role-tool-boundaries). That
effective-rule pass does not establish UI behavior or live result delivery;
`/api/integration` checks response shape and directory only, not plugin
readiness.

### Native subagent location and result delivery

OpenCode tag V2.4.3 (`4e517ca4987fd57daffef1b47dd16c31c165b114`) has a stable
transport limitation: the native `subagent` tool does not accept a target
location. In the focused native regression, a linked child follows its
parent's location. The linked worktree-create API also does not provide a way
to launch that child in a different checkout. A separate root session can
start in another worktree, but it has no native parent link and does not
automatically report completion into the earlier session.

`session.move` is a safe-boundary request, not an atomic launch-location
selection; it can also affect children that already exist. Do not move a live
parent as a workaround for a task intended for another checkout. Choose the
intended worktree before starting the parent mission so native children inherit
that location. If a parent is already rooted elsewhere, either keep its related
work serialized in that location or start a separate root in the intended
worktree and carry its completion back explicitly. Location or project
registration is not authorization. This regression does not qualify permission
propagation; continue using the existing task-scope and permission gates, without
reconfirming ordinary work already authorized.

The focused Windows regression
[`native-subagent-location-smoke.ps1`](../tests/worktree-activation/native-subagent-location-smoke.ps1)
drives the actual native subagent tool on OpenCode V2.4.3 and checks both
location inheritance and one automatic parent report after both child and
parent executions reach successful settled-idle states, counting matching
report tags individually. It uses an isolated loopback deterministic model and
does not exercise real LLM behavior, permission propagation, native protected
writes, or support for concurrent cross-location production writers. Run it
directly; it is not part of the FAST/CI profiles. The existing native startup
smoke remains separate evidence.

The [Prompt Book](../tests/prompt-book/README.md) includes historical
Nox-specific scenarios. They are not current-role execution instructions or
qualification evidence for the six-role roster; adapt any smoke to stable IDs
supported by the current candidate.

The profile runner uses a locally available Python 3.11+ interpreter, PowerShell
7, and Git; it does not download packages or choose an environment manager.
RUNTIME's external-process slice uses `ConvertFrom-Json -DateKind String` and
requires PowerShell 7.5+; FAST runs only its `StaticOnly` selector and has no
DateKind requirement. FULL's global installer is Windows-only. Release
qualification with `-MockOpenCode` requires Windows `Win32_Process` process
identity support and local historical refs `v0.2.0` and `v0.3.0-beta.3`.
Other existing history-sensitive suites require their checked-in Git objects,
including handoff `70f22...`, Argus `63357c4e8394a0646acb80e8725b576a12c91e62`,
Atlas `dea863168fc16a6b97e0b6404c4334f4265f1e52`, Helios
`a5b2c9a12f542217e7d9927034486f922756d17c`, Talos
`5911d06d998e5259ffa4b2aa4510e844f264f30f`, and Thales tag `v0.2.0`.
Phase 4C's historical identity fixture also needs commit
`3ab1495fdfcdb8503e2411effe81e814da3f6eb6`; its local migration checks run in
FULL and its existing effective-runtime portion is also selected by RUNTIME.

The direct qualifier commands below retain their original combined behavior when
called without a selector. The profile switches only select bounded existing
slices; they do not add suites, profiles to Olympus itself, or duplicate tests.

### Current model mapping

`olympus/core/models.toml` is the sole conceptual role→family/effort map.
Currently supported OpenCode identifiers are rendered from that file: Sol uses
`openai/gpt-6.2-sol`; Luna remains GPT-6 Luna. Sol roles retain `high`; Luna
roles retain `max`. Change a family identifier in Core
and re-render—do not update agent files or installer model tables by hand.
Qualify the model mapping and installer check with:

```powershell
python3.11 -B ./tests/harness-core/qualify.py
```

Earlier runtime evidence in the roadmap remains a historical record of the
model actually used at that time; it is not a current model assignment.

From the source checkout root, use the current harnesses (PowerShell 7; some require `opencode`, Git, and Node):

```powershell
python scripts/render_harnesses.py render --harness opencode
python scripts/render_harnesses.py check --harness opencode
python tests/harness-core/qualify.py
pwsh -NoProfile -File ./tests/worktree-activation/qualify.ps1
pwsh -NoProfile -File ./tests/worktree-activation/native-smoke.ps1
pwsh -NoProfile -File ./tests/worktree-activation/native-subagent-location-smoke.ps1
pwsh -NoProfile -File ./tests/phase4c/qualify.ps1
pwsh -NoProfile -File ./tests/authority/qualify.ps1
pwsh -NoProfile -File ./tests/activity-hud/qualify.ps1
pwsh -NoProfile -File ./tests/autonomy/qualify.ps1
pwsh -NoProfile -File ./tests/release/qualify.ps1 -MockOpenCode
pwsh -NoProfile -File ./tests/release/tag-transition-stability.ps1
pwsh -NoProfile -File ./tests/release/installer-compatibility.ps1
pwsh -NoProfile -File ./tests/release/dirty-worktree.ps1
python -B ./tests/maintenance-scope/qualify.py
```

`tests/maintenance-scope/qualify.py` checks canonical and native permission configuration. `tests/authority/qualify.ps1` stages generated runtime resources in a disposable project. Neither static evidence nor generated metadata establishes an interactive agent's behavior.

`check` is read-only. Harness-core qualification tests renderer idempotence,
drift/missing-output detection, canonical role/model/policy sources, and the
current OpenCode capability contract. Static checks do not establish live
runtime behavior.

Only the exact supported v0.16.5 role inventory has an ownership-safe migration;
other unsupported manifests and drifted retired resources remain fail-closed.
Migration checks recorded ownership and hashes, preserves user configuration
and unrelated resources, and reconciles retryably after interruption without
restoring retired files. The global-installer and CLI fixtures cover exact
inventory migration, preservation, drift refusal, and interrupted retry; they
do not establish live OpenCode behavior. The Activity HUD harness tests
presentation, installation, and plugin discovery, not interactive rendering.
The autonomy harness checks effective permissions and bootstrap, not
interactive child execution. The release qualification's `-MockOpenCode` mode
uses a task-local deterministic CLI fixture to exercise installer/bootstrap
and verification behavior without contacting a live OpenCode runtime; it does
not establish runtime agent/plugin discovery. The release, dirty-worktree, and
installer compatibility harnesses use **local source**, not the remote tag,
and do not test the interactive UI. The dirty-worktree harness checks
unrelated bytes, Git status, index diffs, managed conflict/drift, reinstall
and a local-source managed update. The compatibility harness launches the
installer via both Windows PowerShell 5.1 (when present) and PowerShell 7 into
separate disposable Git projects, and tests missing `pwsh` with a
process-local PATH. Some harnesses retain disposable fixtures; check their
output.

`tests/worktree-activation/qualify.ps1` is a Windows-only, disposable Git regression against the current local source. It bootstraps a main fixture using the local installer's version metadata, creates two linked worktrees (whose `.git` entries are files), confirms that neither initially discovers Kael, then provisions both through the manifest-owned helper. It checks per-checkout manifest hashes, user-file preservation, idempotence, conflicts, source drift, and invalid-manifest refusal without writes. Its OpenCode CLI is a deterministic stub; this does not verify live OpenCode runtime behavior.

`tests/worktree-activation/native-smoke.ps1` uses the installed OpenCode CLI with all OpenCode data/config/cache/state redirected to a task-owned temporary directory. It installs into a disposable Git repository, saves `Project.Commands.start` through the OpenCode API, creates two native worktrees through `worktree.create`, and validates each copied manifest and effective `default_agent`. OpenCode V2's awaited startup hook is exercised; **no model prompt, effective agent roster, Kael delegation, or cancellation event is claimed**. Those require a separately observed prompt/session smoke and are not established by these fixtures.

The Authority Grants harness inspects configured and effective OpenCode rules; its static cases do not establish interactive execution or human permission delivery. Use actual native evidence when a change depends on permission delivery. Report interactive evidence separately from static qualification output. The Question Barrier live race remains separate and must be reported as `RUNTIME_QUESTION_RACE: NOT AUTOMATED` unless observed.

Native ASK is a client-side permission event, not a requirement for literal `ASK`
transcript text. Keep four facts separate in a child report: `TOOL_ATTEMPT`,
`TOOL_EXECUTION` and its direct result, `NATIVE_PERMISSION_UI`, and
`USER_CONFIRMED_EXTERNAL_OBSERVATION`. Use
`NATIVE_PERMISSION_UI: OBSERVED_ASK | OBSERVED_NO_ASK | NOT_OBSERVABLE` and
`NATIVE_PERMISSION_DECISION: APPROVED | REJECTED | NOT_OBSERVABLE`; report UI or
decision only when directly observable in that agent's context/tool result.
Otherwise use `NOT_OBSERVABLE`. Tool success does not establish that ASK was
absent, and tool failure/denial alone does not establish a human rejection. A
later user confirmation may be recorded as attributed external/manual evidence,
without presenting it as the agent's own observation. Classify
`NATIVE_AUTHORITY_ASK_RUNTIME: PASS` only when an assigned child attempts the
exact tool, the native permission event remains pending for the client's
decision, and the tool executes only after approval; rejection/cancellation
must leave it unexecuted with no fallback or bypass. Static qualification can
test the delegation/tool-attempt contract but cannot establish that the native
UI appeared or that a human approved/rejected; it reports `NOT ASSESSED BY
STATIC QUALIFICATION`. Report observed interactive evidence separately. The
Question Barrier live-race status remains independent.

## Result correlation safety (Issue #1)

A missing parent tool output is **not** evidence that delegated work failed or never started. In the two historical observations, the parent correlation error preceded the original Nox child's terminal result; both terminal results persisted. The exact OpenCode runtime trigger is unproven. Kael first reconciles an identifiable original child through native completion/results, retaining its assignment until it can consume and validate the original result once. Observable terminal session truth outranks an earlier parent correlation error. If the original cannot be recovered or execution cannot be disproved, report completion unconfirmed rather than blindly retry, including for read-only work and especially for side effects. Only positive native evidence of non-execution makes a bounded retry eligible. No poller, resolver or persistent dedupe state is added. Phase 3's Kael-mediated iterative evidence loops inherit this rule: never feed a reasoner fabricated failure or replacement evidence for an indeterminate worker; reconcile the original or stop unconfirmed. The intermittent runtime trigger remains unproven; no current synthetic fixture or live reproduction is claimed.

## Exact structured task output

When a user specifies required terminal fields (for example through
`EXPECTED_OUTPUT`), preserve every required field name and produced value
verbatim in Kael's final result. A concise summary may accompany those fields but
cannot replace, rename, paraphrase, or omit them. Missing, renamed, duplicated,
or conflicting fields are `STRUCTURED_RESULT_INCOMPLETE`; do not infer missing
values or retry an otherwise completed operation. Assess required result fields in actual task outcomes rather than running a separate parser implemented only in a test.
Historical Issue #10 evidence remains in its issue and prior release records.

## Trusted-project execution

Explicitly bootstrapped projects are treated as trusted. Kovan can edit and use shell within its assigned task ownership; `WRITE_SCOPE` is an orchestration ownership contract, **not an OS sandbox**: shell can access paths beyond it, so agent instructions still matter. Native `external_directory` ASK prevents a blanket path-taking-tool grant outside the runtime root. Bootstrap target safety (Git root, containment, conflict and drift checks) remains separate and stricter; agent trust never relaxes installation checks.

## Activity HUD

The passive, read-only plugin keeps the existing root-only, direct-child rows
and labels. Its compact header shows `Active`, `Turn`, and `Peak`, using `View`
instead of `Turn` when the input boundary is not verified. These are observed
activity counters, not permission or orchestration diagnostics. A row is active
when the child session is running or, when the
reactive TUI store exposes `data.job.list(rootSessionID)`, while that child's
represented session tree owns a running job of kind `shell`, `subagent`,
`image`, `video`, or `codemode`; subagent jobs follow `childSessionID`, and
other kinds follow `sessionID`. OpenCode V2.3.2's TUI `Data` has no job API, so
feature detection preserves the session-status-only behavior there and on
other versions without the API. The plugin reads the store inside its existing
reactive memo; it does not poll, spawn sessions, or alter orchestration. The
focused Node test covers this union. **USER_REPORTED:** the post-change Windows
TUI visual check passed for one scenario: a yielded idle child stayed visible
while its original shell job was pending and disappeared after terminal
completion. The exact OpenCode version and native shell exit code are
unavailable; this is not broader runtime qualification (see the
[HUD evidence](HARNESSES.md#opencode-240-role-tool-boundaries)).

## External work ownership

Kael owns each process, controller, build/test job, and native child session
started for the current task. Keep the task open through tracking, wait/join,
collection, validation, and finalization. Background requests do not authorize
detachment. Before launch, establish that the full lifecycle is observable;
otherwise report BLOCKED without starting it. Missing output is not failure and
never authorizes a blind retry. `tests/external-work-ownership/qualify.ps1`
checks this shared Kael contract and disposable process ownership; it is not an
interactive-agent or runtime-permission test.

### Native child waiting without active reasoning

Keeping a task pending does not require keeping a model turn active. While a
child is pending, Kael may dispatch only work already necessary to the objective,
ready, and independent under existing dependencies and concurrency ceilings; it
does not start opportunistic research, verification, or unrelated work. With
native background children, Kael may continue only that work; otherwise, when
none remains, it sends at most one IN PROGRESS update and ends the turn. Native
child notifications resume the parent to reconcile the original results. If
work is still pending and no necessary independent work is ready, it awaits the
notification without repeating unchanged updates or polling. Treat an earlier
running/partial status as stale until new native evidence arrives.
Yielding does not complete the task, cancel children, release writer ownership,
or authorize replacement invocations. Final completion still requires all
required terminal results to be collected, validated, and consumed once.
Repeated reasoning, no-op calls, unrelated skill loads, sleeps, and polling are
not waiting mechanisms.

Prompt instructions alone do not establish live notification delivery or latency. When a change merits a focused live regression, use the persistent OpenCode service and
a new session loading the corrected Kael prompt, with a small explicitly
requested batch of independent token-only children and no file writes:

- Retain each original child session ID and use native trace/event timestamps
  for task start, each launch, each child's terminal result, parent receipt, and
  the final synthesis. Do not ask the model to estimate timestamps or add polling.
- Check that idle waiting produces no repeated reasoning or unrelated tool calls,
  that native notifications resume reconciliation, and that only the original
  children are consumed before the final response.
- Separate launch overhead, child execution, result-delivery delay, and final
  synthesis. Record `TECHNICAL_EXECUTION_TIME` and `TOTAL_ORCHESTRATION_TIME`
  separately; mark unavailable timestamps or active-execution totals unobserved.
  Overlapping child durations must not be summed as wall-clock latency.
- Report the actual timings and failures; a static PASS or successful invocation
  count is not proof of latency improvement.

OpenCode v2.0.15 completion semantics: `POST /api/session/{sessionID}/command` executes a slash-command callback immediately; `POST /api/session/{sessionID}/prompt` durably admits input and schedules execution. A CLI `opencode run` exit or a root assistant response is not a session-family completion signal. `POST /api/experimental/session/{sessionID}/wait` waits for **one** agent loop to become idle (HTTP 204), not its descendants or a terminal result. `GET /api/session/active` lists only foreground drains owned by that server process: absence is not proof of terminal completion. Use `GET /api/session?parentID=<root>` (paginate), recursively discover descendants, `GET /api/session/{sessionID}` (outcome, time.idle), `GET /api/session/{sessionID}/inbox` and messages/export to verify terminal result and parent consumption. Recheck family membership before concluding. There is no documented family-wide wait in this version. Distinguish MESSAGE_COMPLETE, ROOT_IDLE and FAMILY_COMPLETE (the last is a validated workflow condition, not an OpenCode API status). If a child has no terminal outcome/result, classify it as unconfirmed even if the root has gone idle. Bounded waits must end with an honest PARTIAL/BLOCKED report rather than fabricate success.

### Question Barrier

Kael does not ask a human question while any task child is running, an original result is pending/indeterminate, or a terminal result/completion notification has not been reconciled, collected, validated and consumed. Reconcile the existing family and consume each original result once before presenting a question. Unknown work is not an empty barrier. If a user decision is already known to be a prerequisite, ask before launching dependent children. A question that becomes necessary after fan-out is deferred until the barrier is empty; while it is pending, dependent children remain pending. Deterministic decisions already specified by the request, constraints, capabilities or routing have QUESTION COUNT = 0.

### Restart and process recovery

Recovery preserves chronological evidence. Later messages, tool/process activity, progress, or a collected result outrank an older metadata snapshot. An old `session.outcome=failed` cannot override later activity; classify that identity as `STATE_INCONSISTENT_AFTER_RESTART` and continue reconciliation. Absence from `/api/session/active` means only that the session is absent from that endpoint's current list, not that it completed. Distinguish `LIVE_OWNED_WORK`, `TERMINAL_COLLECTED_WORK`, `STATE_INCONSISTENT_AFTER_RESTART`, `ORPHAN_CANDIDATE`, and `CONFIRMED_OWNED_ORPHAN`.

For a process that may outlive its launcher/runtime, use the task's available lifecycle evidence to verify identity, progress, ownership, and terminal output before recovery. Parent disappearance, responsiveness, or process-name similarity alone is insufficient. Never retry a live or unreconciled original, and never terminate by process name or broad pattern. If safe cleanup or duplicate-free revalidation cannot be established, report the limitation rather than guessing.

## Release process

Release-facing documentation is committed as product/version content, not as an
ephemeral release-state ledger. A candidate commit must remain truthful both
before tagging and after that exact commit is tagged; do not write that the
active version is still future, untagged, unmerged, pending publication, or
forbidden from publication. Keep execution status in qualification output and
this procedure.

Agree on the product version before preparing a release. Keep version bumps
separate from workflow migrations. For a direct release PR, branch from the
reviewed `master` tip in the canonical repository and target `master` from an
eligible non-`master` branch such as `release/vX.Y.Z`. The `develop` → `master`
bootstrap path remains supported with its additional tree-identity check.

Review the exact merge candidate and wait for the required hosted checks,
including the native proof for a version increase. Obtain explicit release
authorization before merging a version increase because the merge can trigger
automatic publication. Wait for the release workflow to finish before merging
another promotion. The workflow proceeds in this order.

1. Validate the `master` push SHA, current branch tip, canonical merged PR and
   merge parents; validate the aligned installer markers, changelog section,
   prior/latest version ordering, and tag/release state.
2. Run
   `pwsh -NoProfile -File ./tests/release/qualify.ps1 -MockOpenCode -ExpectedVersion <tag>`
   and `tests/release/github-release-notes.ps1` on the exact candidate SHA. The
   candidate job has read-only permissions; the deterministic OpenCode stub is
   explicitly mocked and does not establish native runtime behavior.
3. Create (or verify on an exact same-SHA retry) the annotated tag. The
   read-only tagged-source job fetches that remote tag, checks its object,
   message, and peeled commit, archives the exact tree, then runs the release
   qualifier against that extracted source with isolated Windows temp/profile
   roots. No `-SourceRoot` or real user destination is used.
4. Only after tagged-source qualification, create/resume a matching draft and
   attach exactly the PS1 and `sh` installer bytes at that tag. Compare source
   SHA-256 digests and draft asset digests before publication. Publish only
   after rechecking the exact `master` tip, tag, release body, assets, and
   immutable-release setting. Do not use npm publication or a second
   release-trigger workflow.
5. Verify `immutable=true`, `draft=false`, `prerelease=false`, the exact
   annotated tag, a timezone-aware publication timestamp, `releases/latest`,
   and downloaded public bytes for both installer assets. Then complete a
   separate disposable public-endpoint install/VerifyOnly/uninstall using the
   supported Windows process-root/CLI-root/PATH-store isolation described in
   [installation qualification](#choosing-qualification-by-change-risk) and
   the documented Linux route. Current Actions automation reports this actual
   public lifecycle as **PENDING**; a dry run or mocked qualifier is not a
   substitute. Stop and investigate if any post-publication check fails; never
   rewrite the immutable tag or release.

An unchanged version is a successful migration no-op even if a historical tag
exists. A changed version colliding with any existing tag/release—including
the historical `v0.12.4` tag at its different target—is a hard conflict. Do not
move, delete, or recreate tags to recover. Only an exact matching draft can
resume. Because the public release-by-tag endpoint may return 404 for drafts, a
valid matching tag with no public release is only a provisional candidate
state: the write-enabled draft stage must enumerate the bounded authenticated
release list and re-read exactly one same-tag draft by numeric ID. A missing,
duplicate, or unverifiable draft is an orphan/conflict requiring maintainer
investigation and an authorized later version.

GitHub concurrency is serial but not FIFO: a newer pending run may replace an
older pending run. If a candidate becomes stale before a write, the workflow
fails closed; rerun that same SHA only if it remains current and eligible.
GitHub's immutability field and tagged-source identity checks are platform
assertions, not independent signature verification by the installer.
