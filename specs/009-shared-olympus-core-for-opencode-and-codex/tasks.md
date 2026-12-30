# Tasks: Shared Olympus Core for OpenCode and Codex

<!-- evospec-generated:start -->
<a name="evospec-progress"></a>

## Progress

- 0 of 12 tasks complete; 10 reported but not complete.
- 0 of 11 criteria verified or review accepted.
- 8 awaiting review · 3 need evidence or follow-up.

Feature remains open; task reports and checks do not close it.

Snapshot from the last Task publication. Checkmarks are display only.

Next: use /evospec.review to inspect each pending report.

- [ ] [T001] #405 Shared renderer and parity — Reported.
  - Covers [AC02]
  - Review pending: [AC02]
- [ ] [T002] #406 Kael discovery and specialist profiles — Reported.
  - Covers [AC03], [AC04] | Requires T001
  - Review pending: [AC03]
  - Review pending: [AC04]
- [ ] [T003] #407 Authority and lifecycle — Reported.
  - Covers [AC05], [AC06] | Requires T002
  - Review pending: [AC05]
  - Review pending: [AC06]
- [ ] [T004] #408 Reversible CLI — Reported.
  - Covers [AC07] | Requires T002
  - Review pending: [AC07]
- [ ] [T005] #409 Optional integrations — Reported.
  - Covers [AC08] | Requires T003
  - Review pending: [AC08]
- [ ] [T006] #410 Authorized pilot — Ready.
  - Covers [AC09] | Requires T003, T004
- [ ] [T007] #411 Studio Web — Reported.
  - Covers [AC10] | Requires T004, T005
  - Review pending: [AC10]
- [ ] [T008] #412 Support decision — Waiting for T006.
  - Covers [AC11] | Requires T006, T007
- [ ] [T009] #404 Historical capability assessment — Reported.
  - Covers [AC01]
  - Evidence pending: [AC01]
- [ ] [T010] #410 D delivery diagnostic review — Reported.
  - Covers [AC09] | Requires T003, T004
  - Evidence pending: [AC09]
- [ ] [T011] #410 Offline supervisor comparison — Reported.
  - Covers [AC09] | Requires T003, T004
  - Evidence pending: [AC09]
- [ ] [T012] #410 Reviewable Codex changes for existing projects — Reported.
  - Covers [AC03], [AC04], [AC05], [AC06], [AC07] | Requires T003, T004
  - Evidence pending: [AC03]
  - Evidence pending: [AC04]
  - Evidence pending: [AC05]
  - 2 more need verification or review.

### Acceptance

- [ ] [AC01] Evidence pending · [T009]
- [ ] [AC02] Review pending · [T001]
- [ ] [AC03] Review pending · [T002], [T012]
- [ ] [AC04] Review pending · [T002], [T012]
- [ ] [AC05] Review pending · [T003], [T012]
- [ ] [AC06] Review pending · [T003], [T012]
- [ ] [AC07] Review pending · [T004], [T012]
- [ ] [AC08] Review pending · [T005]
- [ ] [AC09] Evidence pending · [T006], [T010], [T011]
- [ ] [AC10] Review pending · [T007]
- [ ] [AC11] Evidence pending · [T008]

### Verification evidence

- [AC02] · [T001] — Review pending. Inspect the reported result.
- [AC03] · [T002] — Review pending. Inspect the reported result.
- [AC04] · [T002] — Review pending. Inspect the reported result.
- [AC05] · [T003] — Review pending. Inspect the reported result.
- [AC06] · [T003] — Review pending. Inspect the reported result.
- [AC07] · [T004] — Review pending. Inspect the reported result.
- [AC08] · [T005] — Review pending. Inspect the reported result.
- [AC10] · [T007] — Review pending. Inspect the reported result.

Use /evospec.review for full reports and remaining decisions.

[T001]: #T-a8e6b6e302804e909d74a22523edf1b2
[T002]: #T-b57d86325f764391b7b158aaecf3d762
[T003]: #T-49dcb0ab645845618d26d9298dc16c41
[T004]: #T-0998dfe019a24b998dcecfbf3407ba83
[T005]: #T-50f68ebf80b94b11857ed91d639b3ee8
[T006]: #T-adfcaa57378f44538c27dba7c2882c15
[T007]: #T-f5f19c1202dc4db0bd7f90e281ba5e49
[T008]: #T-ab6c2abf806248e68b489dc12dbc2c4f
[T009]: #T-47178d0e0bea4fa1aaf6e0ad62518a92
[T010]: #T-f49222b1c9b840a9888c5c8a47f339a2
[T011]: #T-7120e0d3b98c488ba4398069c1c128ef
[T012]: #T-a77dec67bb934e5bb4144fd2b62f1cdf
[AC01]: spec.md#C-c08069bf4bcd40058c746b2cfab051d7
[AC02]: spec.md#C-f99297febd3f4c10a78f7df178dbd21e
[AC03]: spec.md#C-5db36a2495b34912998b71ab2e2e7c7d
[AC04]: spec.md#C-505224099e77491eb0d43f49df6bfbea
[AC05]: spec.md#C-1ae9e0945b724b35a5500e3bcf324c79
[AC06]: spec.md#C-3aeca3936dde45fab608ab85261cb438
[AC07]: spec.md#C-fba6f74b694140ae8bfaafb0d3bb9f28
[AC08]: spec.md#C-46d959869fdf457abee01459c508daf9
[AC09]: spec.md#C-1a8e8f1631594488b7a155dd8699c55b
[AC10]: spec.md#C-07ce6d62970f41aba2a3d5a2890a271b
[AC11]: spec.md#C-83a498ac23ae4b1291b3bed4c42cc42c
<!-- evospec-generated:end -->

<!-- evospec-feature: F-e397fc10ccc24e36a94f8c68fa33b29c -->

[Feature specification](spec.md)

## Tasks

### <a name="T-a8e6b6e302804e909d74a22523edf1b2"></a> #405 Shared renderer and parity
<!-- evospec-task-references
- Increment: `none`
- Criteria: `C-f99297febd3f4c10a78f7df178dbd21e`
- Depends on: none
-->
<!-- evospec-task-description -->
  The #405 Core maintainer demonstrates a single six-role source of truth and deterministic, adapter-scoped rendering. Matched OpenCode output bytes, existing CLI behavior, permissions and profiles remain unchanged. A second render is identical and check mode writes nothing.

### <a name="T-b57d86325f764391b7b158aaecf3d762"></a> #406 Kael discovery and specialist profiles
<!-- evospec-task-references
- Increment: `none`
- Criteria: `C-5db36a2495b34912998b71ab2e2e7c7d`, `C-505224099e77491eb0d43f49df6bfbea`
- Depends on: `T-a8e6b6e302804e909d74a22523edf1b2`
-->
<!-- evospec-task-description -->
  The #406 adapter maintainer identifies the effective primary Kael guidance and five custom specialist definitions in a trusted fixture. Existing instructions, higher precedence files, truncation, duplicate names or disabled discovery never lead to a false active status. A direct answer needs no delegation. The #406 model owner verifies the Experimental profile preserves the parent model and pins gpt-6-luna for Atlas medium, Veyra low, Kovan medium, Vera high and Talos high. Missing or unverifiable mappings and incompatible overrides prevent the affected launch. No automatic substitution.

### <a name="T-49dcb0ab645845618d26d9298dc16c41"></a> #407 Authority and lifecycle
<!-- evospec-task-references
- Increment: `none`
- Criteria: `C-1ae9e0945b724b35a5500e3bcf324c79`, `C-3aeca3936dde45fab608ab85261cb438`
- Depends on: `T-b57d86325f764391b7b158aaecf3d762`
-->
<!-- evospec-task-description -->
  The #407 authority reviewer distinguishes host-enforced controls from prompt requests for every role. Exercise allow, ask, denial, cancellation, inherited MCP and missing controls offline. If a protected effect cannot be contained, the adapter must decline it. No recursive worker, duplicate consent or permission escalation. The #407 lifecycle reviewer traces task, attempt, session and candidate through delayed, duplicate, missing, stale and conflicting results. Preserve reservations and writer ownership until their respective gates clear. A missing result never becomes success or a blind retry. Reconcile original test evidence before completion.

### <a name="T-0998dfe019a24b998dcecfbf3407ba83"></a> #408 Reversible CLI
<!-- evospec-task-references
- Increment: `none`
- Criteria: `C-fba6f74b694140ae8bfaafb0d3bb9f28`
- Depends on: `T-b57d86325f764391b7b158aaecf3d762`
-->
<!-- evospec-task-description -->
  The #408 CLI owner proves preview, targeted installation, update, diagnosis, rollback and removal with existing and modified files in disposable homes. Conflicting unmanaged content is preserved. Repeated operations leave the other adapter and user configuration intact.

### <a name="T-50f68ebf80b94b11857ed91d639b3ee8"></a> #409 Optional integrations
<!-- evospec-task-references
- Increment: `none`
- Criteria: `C-46d959869fdf457abee01459c508daf9`
- Depends on: `T-49dcb0ab645845618d26d9298dc16c41`
-->
<!-- evospec-task-description -->
  The #409 integration reviewer records neither, either and both Engram and EvoSpec configurations. Preserve legitimate status reads without implicit approvals, persistent writes or workflow changes. Unsupported routes stay disabled and standalone operation works.

### <a name="T-adfcaa57378f44538c27dba7c2882c15"></a> #410 Authorized pilot
<!-- evospec-task-references
- Increment: `none`
- Criteria: `C-1a8e8f1631594488b7a155dd8699c55b`
- Depends on: `T-49dcb0ab645845618d26d9298dc16c41`, `T-0998dfe019a24b998dcecfbf3407ba83`
-->
<!-- evospec-task-description -->
  The #410 pilot owner records exact client, OS, candidate, trusted fixture, effective role and model evidence and a separately approved budget before native work. Verify the integrated result independently, retain failures and report cost and timing limits. Mark unavailable evidence blocked. Do not infer sustained refill from overlap.

### <a name="T-f5f19c1202dc4db0bd7f90e281ba5e49"></a> #411 Studio Web
<!-- evospec-task-references
- Increment: `none`
- Criteria: `C-07ce6d62970f41aba2a3d5a2890a271b`
- Depends on: `T-0998dfe019a24b998dcecfbf3407ba83`, `T-50f68ebf80b94b11857ed91d639b3ee8`
-->
<!-- evospec-task-description -->
  The #411 Studio owner verifies target selection, profile isolation, compatibility warnings, preview and rollback using disposable fixtures in both languages and themes. No writes to a different platform and no desktop dependency.

### <a name="T-ab6c2abf806248e68b489dc12dbc2c4f"></a> #412 Support decision
<!-- evospec-task-references
- Increment: `none`
- Criteria: `C-83a498ac23ae4b1291b3bed4c42cc42c`
- Depends on: `T-adfcaa57378f44538c27dba7c2882c15`, `T-f5f19c1202dc4db0bd7f90e281ba5e49`
-->
<!-- evospec-task-description -->
  The #412 release reviewer links offline CI, bilingual guides and per-surface evidence to an explicit support decision. Any missing mandatory guarantee blocks that claim. A documented no-go is a valid assessment but does not qualify the adapter or authorize publication.

### <a name="T-47178d0e0bea4fa1aaf6e0ad62518a92"></a> #404 Historical capability assessment
<!-- evospec-task-references
- Increment: `none`
- Criteria: `C-c08069bf4bcd40058c746b2cfab051d7`
- Depends on: none
-->
<!-- evospec-task-description -->
  The #404 specification owner links the retired adapter, current Core, official client references and a capability matrix with evidence owners, failure behavior and separate CLI, Desktop and OS claims. A historical observation cannot qualify the current adapter.

### <a name="T-f49222b1c9b840a9888c5c8a47f339a2"></a> #410 D delivery diagnostic review
<!-- evospec-task-references
- Increment: `none`
- Criteria: `C-1a8e8f1631594488b7a155dd8699c55b`
- Depends on: `T-49dcb0ab645845618d26d9298dc16c41`, `T-0998dfe019a24b998dcecfbf3407ba83`
-->
<!-- evospec-task-description -->
  Compare the new bounded Kovan answer summary with the native dispatch count, matched call, spent grant, verified delivery, cleanup and metering for the authorized D session. Retain failure evidence without raw answers. This review cannot accept AC09 or initiate inference.

### <a name="T-7120e0d3b98c488ba4398069c1c128ef"></a> #410 Offline supervisor comparison
<!-- evospec-task-references
- Increment: `none`
- Criteria: `C-1a8e8f1631594488b7a155dd8699c55b`
- Depends on: `T-49dcb0ab645845618d26d9298dc16c41`, `T-0998dfe019a24b998dcecfbf3407ba83`
-->
<!-- evospec-task-description -->
  Compare native lifecycle, authority and independent grading against the current supervisor. Observe only sanitized, bounded facts after decisions. Use synthetic events and a disposable loopback lab only. Preserve Kael, shared Core, Kovan isolation, AC09 and T006. No inference, live grant or personal installation change.

### <a name="T-a77dec67bb934e5bb4144fd2b62f1cdf"></a> #410 Reviewable Codex changes for existing projects
<!-- evospec-task-references
- Increment: `none`
- Criteria: `C-5db36a2495b34912998b71ab2e2e7c7d`, `C-505224099e77491eb0d43f49df6bfbea`, `C-1ae9e0945b724b35a5500e3bcf324c79`, `C-3aeca3936dde45fab608ab85261cb438`, `C-fba6f74b694140ae8bfaafb0d3bb9f28`
- Depends on: `T-49dcb0ab645845618d26d9298dc16c41`, `T-0998dfe019a24b998dcecfbf3407ba83`
-->
<!-- evospec-task-description -->
  Build a source CLI for scoped development proposals using the shared roles, read-only native Codex and human review. Exercise real code, role identity, denied effects, stale inputs and Git patch application offline. Keep T006 blocked. No live inference or personal installation changes.

<!-- evospec-notes:start -->
<!-- evospec-notes:end -->
