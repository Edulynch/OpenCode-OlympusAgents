# Future proposals and known limitations

This register separates proposals, evaluations, and open bugs from capabilities already present in v0.4.9. Inclusion here does not authorize implementation or create tasks, a plan, or acceptance criteria. Issue statuses in the initial snapshot were checked on 2026-10-14; #28 was updated with the approved decision of 2026-11-07.

## Under review

- [#410 · Codex supervisor responsibilities](codex-native-supervisor.md) — [offline observation implemented](../009-shared-olympus-core-for-opencode-and-codex/supervisor-observation-410.md). Live changes remain under review.

## Approved implementation decision

| Issue | Direction | Status |
|---|---|---|
| [#28](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/28) | Clean break: keep Kael contextual, with no Aegis role or `/maintain` command; preserve historical evidence. | Implementation in progress on `feat/28-single-kael-maintenance`; open a Draft PR, do not merge or release. |

## Open proposals

| Issue | Recorded status / intent | Related current state | Retrospective treatment |
|---|---|---|---|
| [#64](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/64) | OPEN; portable CLI for operators | Centralized model configuration already exists. The proposed gap is safe, portable editing/applying through the CLI, not centralizing models from scratch; hosted cross-platform qualification also remains future work. The Python renderer uses the standard library and does not make Core Windows-only. | **PLANNED as a proposal**, not an implementation commitment; no feature spec, plan, or tasks here. |
| [#66](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/66) | OPEN; unified `fast` UX without a checkout | Legacy remote wrappers already exist; the issue concerns a unified no-checkout experience, not an installation-engine failure. | **PLANNED as a proposal**, not a commitment; separate from 006/007. |
| [#67](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/67) | OPEN; Wiki evaluation | Evaluation only; no decision to adopt or publish a Wiki. | **PLANNED for evaluation only**; no approved decision, publication, or product. |

## Exploration without an implementation decision

| Issue | Status / topic | Interpretation limit |
|---|---|---|
| [#13](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/13) | OPEN; optional auto-review | Uncommitted exploration. It does not create an approval gate. |
| [#26](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/26) | OPEN; hierarchy | Uncommitted exploration; it does not change Kael's current ownership or the depth policy. |
| [#37](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/37) | OPEN; adaptive supervision and skills fidelity | Uncommitted future exploration. |

## Represented open limitations and bugs

Issues [#1](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/1), [#8](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/8), [#41](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/41), and [#51](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/51) remain open and are treated as limitations or uncertainties in capabilities 004, 004/005, 002, and 007, respectively. They do not automatically generate future features:

- **#1**: Intermittent result-correlation errors; historical observations do not establish the runtime trigger.
- **#8**: Ordinary resume had a historical PASS report ([comment](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/8#issuecomment-5934781194)); the later report about compaction ([comment](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/8#issuecomment-6093432997)) and the final audit ([comment](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/8#issuecomment-6121112547)) have a different scope. The ordinary result does not prove authority continuity after compaction or certify a `/maintain` entry.
- **#41**: A prompt-fidelity/presentation difference related to 002 routing was reported; the cause among generation, transport, and display is not established. It is not classified as a HUD 009-specific defect.
- **#51**: A write/manifest/validation sequence without outer rollback was inspected. Partial-state risk is inferred; no data loss or stuck recovery was reproduced.

Phase reports preserve UX differences between versions: historical startup-flag evidence does not become a uniform expectation for v0.4.9. GNU-style syntax suggested in #61 was a proposal; the current interface uses native PowerShell parameters. README #66 is valid for installation from a checkout, but does not establish a primary no-checkout UX. Consult the source documents for each feature and [EVIDENCE.md](../retrospective/v0.4.9/EVIDENCE.md) before interpreting those findings.
