# Native Build and Plan prototype

[Task 2 of #458](https://github.com/Edulynch/OpenCode-OlympusAgents/issues/458)
on Windows with OpenCode 2.6.7, based on `d270ef7`. This is a disposable
experiment. No installer, generated output, default profile or Codex adapter
loads the plugin. Do not register it against an existing installation.

## Reproduce

From the repository root with Python 3.11+ and the npm Windows CLI, run
`py -3 -B specs/012-native-opencode-agents/probe.py`. An optional argument
selects the native executable. The probe requires version 2.6.7. It renders
the canonical adapter in memory, creates fresh global and project fixtures,
and runs authenticated OpenCode servers on loopback. The provider uses a
dummy key and returns an intentional HTTP 400 after reading each request.
The probe reports tool names and aggregate comparisons, never request bodies.
The temporary profiles and session databases are removed on exit.

## Design

The [plugin](plugin/index.ts) uses the native agent editor to derive Kael
from Build and Atlas from Plan. It adds selected instructions and reuses
Plan's own selected and unselected text. It keeps stable role IDs so callers
can still distinguish Kael from Build and Atlas from Plan. The lab uses the
rendered primary frontmatter with empty bodies. A replacement system prompt
would change native model instructions. Specialist files stay intact.

On this runtime the transform runs before the rendered agent metadata and
project rules. The [probe](probe.py) moves the generated project-wide edit
ASK to Build and General in the transform. It leaves project shell and
subagent denials in place. Atlas inherits read policy without appending the
rendered blanket read grants. Its final deny also covers the plan directory.
Kael retains the current coordinator boundary and Kovan remains the writer.
This experiment neither grants Atlas children nor enables direct Kael writes.

## Native observations

Both fixtures passed the permission API checks. The global fixture uses
a synthetic model override and the current rendered policies. It does not
import the user's installed agents or private configuration.

| Actor | Ordinary edit | Plan directory | Shell | Execute | Delegation checked |
| --- | --- | --- | --- | --- | --- |
| Build, project | ASK | untested | DENY | untested | general denied |
| Build, global | ALLOW | untested | ALLOW | untested | general allowed |
| Plan | DENY | ALLOW | DENY | DENY | DENY |
| Atlas | DENY | DENY | DENY | DENY | DENY |
| Kael | DENY | DENY | DENY | DENY | Veyra and Kovan allowed |

All four respected the specific read and edit denials. Kael rejected
General. A session denial for Veyra overrode Kael's allowlist without
blocking Kovan. The fixture rejected permission prompts programmatically.
Atlas advertised glob, grep, read, skill, webfetch and websearch. Kael
advertised glob, grep, read, skill, question and subagent. Neither advertised
session or worktree tools.

Native Plan still advertised patch and worktree removal. OpenCode maps
[worktree removal](https://github.com/anomalyco/opencode/blob/v2.6.7/packages/core/src/tool/plugin/opencode.ts)
to edit permission. The probe tested edit decisions only. It never attempted
a removal. Keep the distinction between a visible tool and authority to use it.

| Matched native Build control | Shared full-line characters with Kael | With Atlas |
| --- | ---: | ---: |
| Project, gpt-6.2-sol high | 12,354 | 12,354 |
| Global, gpt-6.3-astra medium | 10,120 | 10,120 |

The first global prefix comparison failed because the native tool-dependent
text diverged early. The probe now compares the opening paragraph and
matching blocks across the assembled text. Counts exclude line separators,
depend on paths and include shared context. They do not measure tokens,
cost, quality or complete preservation of every optimization.

On one session per profile, Atlas → Kael → Atlas produced Plan's native
exit instruction followed by renewed Atlas selection. We checked the
[outgoing instructions](https://github.com/anomalyco/opencode/blob/v2.6.7/packages/core/src/plugin/plan.ts)
before generation. Both Kael requests included the native condition allowing
delegation on an applicable explicit standing instruction and the synthetic
project AGENTS.md request to delegate useful independent research to Veyra.
The turn itself requested only inspection. No standing authority was added
to this repository. No model made a delegation decision.

## Boundaries before rollout

- The existing HUD suite passed 36 cases. Two default-agent install and
  override cases and one applied-project doctor case passed separately.
  These are compatibility checks on the shipping paths. The installer and
  doctor do not yet manage this prototype or verify plugin activation.
- The lab controls configuration order and checks effective decisions before
  prompting. Do not ship the modified fixture config on its own. Losing
  the transform could remove Build's edit prompt. Unrelated plugins, later
  permission overrides and arbitrary user profiles remain unqualified.
- The HTTP stop exercises request assembly and session selection. Successful
  model turns, child inheritance, live tool execution, compaction and restart
  remain untested. Keep Atlas delegation disabled pending task 3.
