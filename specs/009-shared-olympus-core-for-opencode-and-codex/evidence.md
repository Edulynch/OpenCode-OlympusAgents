# Shared renderer qualification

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
