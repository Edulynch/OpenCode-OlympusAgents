# #410 · Source tasks with reviewed Git patches

[Feature 009](spec.md) · [T012](tasks.md) · [Support decision](support-412.md) ·
[English instructions](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.27.0/docs/guide/codex.md#work) · [Instrucciones](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.27.0/docs/guide/codex-es.md#work)

**Decision on 2026-12-19** — Ship the opt-in source workflow for supervised evaluation.
Keep OpenCode as the supported runtime. Native six-role support remains unqualified.
Candidate `1002bb045ea07a413551c23a75ad1db13f334a92`, based on `6006505`. No change to the shared roles,
the strict supervisor, the Windows editor, T006's 30 attempts, AC09 or L4.

## Why this scope

The strict pilot needs proof that each specialist received neutral input.
For a developer asking for a patch, all roles may see the same explicitly selected files.
The developer decides whether to accept the change. An advisory review does not establish
independence or allow an agent to write to the project.

| Observation | Design decision |
| --- | --- |
| [Superpowers][superpowers] uses fresh child context for Codex roles. | Kael can delegate naturally with a clean fork. A fork setting alone cannot attest the initial assignment. |
| [Oh My Codex][omx] uses worktrees for team workers. | Separate the work area. This narrower workflow needs only the six role definitions there, never a checkout of the user's repository. |
| [Aider][aider] supports search and replace edits. | Receive original fragments and replacements. Reject ambiguous matches. Generate diff headers locally from selected paths. |
| [Codex App Server][server] exposes a local JSON protocol. | In a Windows probe, exec JSON showed a summary and child activity but omitted the original proposal. App Server exposed the child metadata, dynamic call and completion. |

## What the host enforces

- Preview reads the selected text without starting Codex. A separate explicit login uses
  [native authentication][auth]. Only the user can start a model turn with `work --run`.
- The client runs in a temporary workspace. This adapter checks the executable, profile,
  hooks, MCP list, sandbox, provider, Luna and effort. All roles use the same approved snapshot.
  Neither source contents nor a user-supplied filename are used as executable instructions.
- Bind a proposal to a direct native Kovan in the same session, including parent, source,
  model, effort, thread, turn, call and original arguments. Check the active thread again
  at delivery. Never infer ownership from a display name or Kael's answer.
- Accept one batch with up to 48 literal replacements. Resolve anchors against the same
  initial bytes. A rejected edit can be corrected once inside that task. No new launch.
- Withhold export on interruption, incomplete delivery, unfinished agents or changed input.
  The CLI writes a patch in a separate temporary directory. It never runs project code or
  applies the patch. The patch may contain sensitive source. Review it and remove it after use.

## Reproduce offline

Use a Windows host with the tested x64 Codex CLI 0.179.0, Python 3.11+ and Git on PATH.

```powershell
$spec = "specs/009-shared-olympus-core-for-opencode-and-codex"
py -3 -I -B "$spec/work_demo_410.py"
py -3 -B -m unittest discover -s tests/harness-core -p "test_renderer_work.py"
```

The [demo](https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.27.0/specs/009-shared-olympus-core-for-opencode-and-codex/work_demo_410.py) uses the installed executable in a disposable environment with
a scripted loopback provider and no account. It sends native collaboration and Code Mode calls.
It checks that existing instructions, configuration and a sentinel outside the selection remain
unchanged. Only the demo applies an exact fixture patch and executes the verified fixture bytes.

| Windows App Server scenario | Observed result |
| --- | --- |
| Kael and Kovan | Invoice test failed before application. Git check and apply succeeded. Both tests then passed. |
| Advice only | Kael returned an answer without exporting a patch. |
| Parent submits the same edits | Rejected. No export. |
| Concurrent user change | Preserved. No export. |
| Missing anchor, corrected once | Same two-file patch as the successful first case. |
| All six roles | Original results from five direct children. Vera read the proposed diff. Same two-file patch and two passing checks. |

The three exported patches shared SHA-256 prefix `eb86a53ae5ee`. Additional disposable Git
checks covered 20 text boundary cases and eight combinations of BOM, line ending and
autocrlf settings. The documented application command disables conversion for that invocation.
Project-specific Git attributes can still affect the result.

The existing FAST harness checks own the renderer and scope regressions. The uv distribution
check owns packaged CLI preview. Local qualification passed 221 renderer tests, Harness Core,
12 unchanged OpenCode outputs and the isolated uv suite on Python 3.11 and 3.13.
The native demo stays opt-in. No hosted runner needs a Codex account.

**Unverified** — Native sign-in, paid quota behavior, provider output quality, independent
instructions, concurrent development, Desktop and other operating systems. This record
authorizes no real inference, publication or migration of a personal installation.

[superpowers]: https://github.com/obra/superpowers/blob/main/skills/using-superpowers/references/codex-tools.md
[omx]: https://github.com/Yeachan-Heo/oh-my-codex#readme
[aider]: https://aider.chat/docs/more/edit-formats.html
[server]: https://developers.openai.com/codex/app-server/
[auth]: https://developers.openai.com/codex/auth/
