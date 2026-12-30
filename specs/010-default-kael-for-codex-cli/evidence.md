# Default Kael discovery and removal

Candidate based on `df2455f`, tested on Windows with Codex CLI 0.179.0
and EvoSpec 0.19.0. The scope is local discovery. The six-role execution
gate in [Feature 009](../009-shared-olympus-core-for-opencode-and-codex/spec.md)
remains separate.

## Native discovery

The experiment used two trusted, disposable Git roots, a fresh personal
directory and an isolated Codex home for each scope. Both levels contained
pre-existing guidance. The configured provider pointed to an unused loopback
port. No account, model turn or delegated execution was required.

Run `codex debug prompt-input` without a prompt in each root. Inspect the
local JSON without publishing it. Count the delimited Kael blocks in the
instructions and check the specialist entries in `additional_tools` separately.

| Observed setup | First root | Second root |
| --- | --- | --- |
| Before installation | No block or roles | No block or roles |
| Global default | One block, five roles | One block, five roles |
| Project default in first root | One block, five roles | No block or roles |
| After each removal | No block or roles | No block or roles |

The second root served as the scope control. Both original guides were
present in the input. The tool declarations listed Luna with medium effort
for Atlas and Kovan, low for Veyra and high for Vera and Talos.
The primary guide referenced the doctor command for the selected scope.

After integrating Direct in the first root, `evospec doctor` reported
Direct ready. The appropriate Olympus doctor reported `native_thread`.
The global check in the second root reported `unavailable`.
Both original guide files matched their initial bytes after uninstall.

## Regression coverage

- FAST `slice-a-linux` runs `test_renderer_project.py`. Disposable tests
  exercise preview, ownership, scoped discovery, competing installations,
  drift, updates, rollback, interrupted publication and removal.
- FAST `uv-distribution` exercises the installed tool with a synthetic
  package version, both default scopes and the explicit skill.
- Local Windows checks passed for 246 renderer tests, three distribution
  tests, Harness Core qualification and 12 unchanged OpenCode outputs.
- In isolated Ubuntu, all 31 project tests passed. The Linux CLI slice
  passed with 34 tests and two skips. A separate Windows invocation of
  that Linux slice hit a missing Git environment value in fixture setup.

No live inference, protected workflow decision, user installation change,
account entitlement or new permission guarantee was tested.
