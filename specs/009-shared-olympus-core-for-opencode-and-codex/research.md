# Codex adapter research and minimum pilot decision

Feature 009 · #403 · #404 · 2026-12-17 (Mexico City)

**Decision: proceed to design only.** First qualification target is Codex CLI on Windows in a trusted, disposable
Git project with a disposable configuration home. Windows Desktop is a separate target. Linux CLI and WSL
each require their own records. No Codex surface is qualified for release. Hosted use is outside this proposal.

## Evidence and limits

- Current [Core contract](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/42404fdf04d9c69052d483acee01cc216f787407/docs/HARNESSES.md), [renderer guards](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/42404fdf04d9c69052d483acee01cc216f787407/scripts/render_harnesses.py#L100-L120)
  and [Constitution 3.0.0](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/42404fdf04d9c69052d483acee01cc216f787407/.specify/memory/constitution.md) at 42404fdf04d9c69052d483acee01cc216f787407.
  OpenCode remains the sole supported runtime. Reconcile governance and capability declarations before a support claim.
- Local version observations only: Codex CLI 0.175.0, EvoSpec Core 0.18.0. The Desktop build and effective
  session settings were not measured. The current public guides are living references, not a frozen 0.175.0 contract.
- [Instruction discovery](https://developers.openai.com/codex/guides/agents-md/),
  [custom agents](https://developers.openai.com/codex/subagents/) and
  [configuration reference](https://developers.openai.com/codex/config-reference/) consulted on the date above.
  Validate against each target client before relying on a documented capability.
- No adapter code, model call, native execution trial, installation change or approval in this review.

## What the historical adapter established

At 8534e94337797f0c734d5abcf91b10a13b013c62 the [root](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/8534e94337797f0c734d5abcf91b10a13b013c62/olympus/harnesses/codex/root.md) used Kael as primary
and listed ten specialists. The [project config](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/8534e94337797f0c734d5abcf91b10a13b013c62/olympus/harnesses/codex/config.toml) selected CODEX.md by fallback,
specified a document budget and named Windows permission profiles. [Veyra](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/8534e94337797f0c734d5abcf91b10a13b013c62/olympus/harnesses/codex/agents/veyra.toml)
illustrates the old per-agent permission assumption. The [old capability table](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/8534e94337797f0c734d5abcf91b10a13b013c62/olympus/harnesses/capabilities.toml)
already recorded denial and contextual maintenance gaps and partial activity visibility.

[Issue #23](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/23) and
[PR #40](https://github.com/Edulynch/OpenCode-OlympusAgents/pull/40) documented CLI 0.162.1 root discovery,
a Veyra handoff and partial visibility. Separate IDE evidence concerned another root. The observed permissive
session could not verify protected writes. It also did not prove the effective model for every child.
[PR #157](https://github.com/Edulynch/OpenCode-OlympusAgents/pull/157) retired Codex routes, installers and
qualification artifacts to simplify support around OpenCode. It did not establish a single native defect as
the cause. Preserve the ownership and unsupported-format protections. Do not revive retired roles or auto-review #13.

## Six-role contract

| Core role | Codex representation and evidence required |
|---|---|
| Kael | Primary guidance. Own decisions, authority, questions, assignments and final acceptance. No child Kael. |
| Atlas | Advisory specialist, bounded read-only planning. Independent primary mode deferred. |
| Veyra | Bounded read-only evidence with source references. No implementation decision. |
| Kovan | Sole scoped writer for the pilot. Report exact effects, validation and unresolved work. |
| Vera | Independent review of the supplied final candidate and its evidence. No corrective writes. |
| Talos | Diagnose a material trust issue using supplied evidence only. No discovery or effects. |

The Experimental profile inherits the parent selection and requires gpt-6-luna for all children.
Use medium for Atlas and Kovan, low for Veyra, high for Vera and Talos. No implicit model fallback.
A manual six-role exercise with explicit instructions is a feasibility observation only.

## Capability matrix

Ratings describe available primitives and design gaps. SUPPORTED means the cited host or Core primitive exists.
ADAPTABLE requires a translation. PARTIAL leaves an explicit limitation. GAP blocks the affected behavior.
NOT_NEEDED excludes a mechanism from the pilot. None of these ratings certifies a client installation.

| Capability | Rating | Evidence owner and required behavior when uncertain |
|---|---|---|
| Canonical role definitions | SUPPORTED | #405 checks a single six-role source and unchanged OpenCode output. Reject divergent mappings. |
| Primary activation | ADAPTABLE | #406 verifies trusted root, instruction precedence and full guidance. Report inactive when shadowed or truncated. |
| Specialist identity | ADAPTABLE | #406 resolves five project TOMLs and detects collisions. Refuse missing or ambiguous roles. |
| Models and effort | ADAPTABLE | #406 and #410 check effective model and effort per child. Block an unverified route before spending. |
| Tools and skills | PARTIAL | #407 verifies effective restrictions including alternate write paths. Withhold actions lacking containment. |
| Role-specific denial | GAP | #407 must demonstrate protected paths and read-only boundaries. A prompt cannot qualify a writer or reviewer. |
| Approval and cancellation | PARTIAL | #407 preserves host consent. Stop denied or uncertain effects without substitution. |
| MCP and extensions | PARTIAL | #409 assesses inherited access, legitimate status reads and isolation. Disable unsupported integration paths. |
| Concurrency and ownership | PARTIAL | #407 and #410 separate open threads, active children and reservations. Serialize conflicting work. |
| Result delivery and resumption | PARTIAL | #407 correlates task, original attempt, child, candidate and terminal evidence. Hold unresolved effects. |
| Compaction recovery | GAP | #407 rechecks authority and original evidence per #354. Missing evidence stays unknown. Never replay to fill a summary. |
| Visibility | PARTIAL | #410 records observed identity, state and result delivery for each client. Do not infer active work from a listed thread. |
| Install, update and uninstall | GAP | #408 verifies ownership, preview, conflict refusal and rollback. Preserve unmanaged files and prior formats. |
| Studio Web | GAP | #411 verifies target isolation, sandbox preview and recovery before enabling apply. |
| Custom HUD, worker nesting, scheduler | NOT_NEEDED | Outside the pilot. Retain direct children and native visibility. |

## Decisions before the pilot

1. **Discovery.** Codex selects the first eligible guide per directory, with overrides and AGENTS.md ahead
   of fallback names. A project with AGENTS.md can therefore hide CODEX.md. The default combined budget is
   32 KiB. The OpenCode body measured in #402 was 43,828 bytes. That is a portability warning, not a Codex
   token measurement. Generate a dedicated representation. Preview conflicts and preserve user guidance.
   Include fixtures for nested overrides, truncation and disabled project configuration. Never claim activation
   from file presence or silently raise a global limit.
2. **Inheritance.** Current custom agents inherit the parent sandbox, approval posture, provider and MCP
   access. Supported feature switches can reduce exposure. Disabling shell alone cannot prove a read-only role.
   First qualify an entirely read-only fixture with no external effects. A writable task requires evidence
   that Kael and non-writers cannot use any enabled mutation route and Kovan is restricted to owned targets.
   Otherwise stop at the read-only milestone and record the missing control. Do not weaken the parent.
3. **Routing.** A host cap on concurrently open threads excludes the primary. It does not directly measure
   active jobs. Use the lower available capacity and keep unresolved work booked. Observe actual overlap and
   prerequisite reconciliation separately. No assumption of an automatic relay or closure of #268.
4. **Pilot authorization.** #410 requires separate budget approval, exact versions, a disposable trusted root,
   validated model selection, clean pre-state, data boundaries and stop conditions. Use #401 for final-state
   comparisons. Record failed attempts and unknown billing. No real repository, global migration or provider
   call during specification. #412 owns a separate go/no-go per client with rollback and governance review.

## Evidence ownership

The [epic](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/403) tracks the delivery sequence.
The [specification](spec.md) defines the user journeys and observable outcomes. #404 records the research.
#405 through #409 own offline proofs. #410 owns separately authorized native observations. #411 owns
Studio isolation. #412 owns CI, bilingual documentation and the support decision. No acceptance is implied.
