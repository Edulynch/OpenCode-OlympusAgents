# Tests and qualification

- Add regression tests to the existing suite for the behavior: Python `unittest` modules belong in the relevant `test_*.py` suite (shared CLI/Core coverage is under `harness-core/`), while Windows-specific integration belongs in the existing PowerShell or `.cmd` checks.
- For release policy and tagged-source qualifications, follow the [release test instructions](release/AGENTS.md); keep API, tag, and endpoint fixtures offline unless a separate hosted/live test is explicitly assigned.
- Keep small deterministic fixtures next to the suite that owns them. Use disposable paths for writable state; never reuse a real OpenCode profile, credentials, or a published release when a fixture can establish the contract.
- Run the smallest affected check first. Preserve CI-required test names and selectors, and distinguish mock and static results from actual native execution. See the [qualification guide](../docs/DEVELOPMENT.md#choosing-qualification-by-change-risk).
- For CI-covered tests, record the behavioral guarantee and owning job when changing coverage; justify material runtime increases, preserve fixture isolation and check/coverage contracts, and do not move or remove tests solely to meet timing targets.

## Test behavior, not prompt wording

- Test executable Olympus code, actual machine-readable metadata, generated output consistency, public behavior, lifecycle and security boundaries. Retain meaningful regressions; do not assert the internal implementation of a model's reasoning.
- Do not pin natural-language prompts, headings, token counts, exact delegation sequences or simulated prompt-only schedulers. A test-side implementation of a policy does not establish that the agent follows it. A structural assertion is appropriate for data actually consumed by code or the runtime.
- For agent behavior, use representative task outcomes and relevant independent evidence when risk warrants it. Do not require a live provider for every commit. Do not claim native behavior from mocked or static evidence. Keep checks proportional; no artificial coverage or test-count quota.
