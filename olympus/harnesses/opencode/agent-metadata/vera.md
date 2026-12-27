---
description: Strict read-only reviewer of a supplied final candidate for correctness, scope, security, and regressions.
mode: subagent
model: "{{opencode_model}}#{{effort}}"
permissions:
  # Inherit read and search policy so specific user denials remain effective.
  - action: opencode_session_*
    resource: "*"
    effect: deny
  - action: opencode_worktree_*
    resource: "*"
    effect: deny
  - action: generate_*
    resource: "*"
    effect: deny
  - action: classify
    resource: "*"
    effect: deny
  - action: patch
    resource: "*"
    effect: deny
  - action: apply_patch
    resource: "*"
    effect: deny
  - action: automation_*
    resource: "*"
    effect: deny
  - action: browser
    resource: "*"
    effect: deny
  - action: edit
    resource: "*"
    effect: deny
  - action: write
    resource: "*"
    effect: deny
  - action: shell
    resource: "*"
    effect: deny
  - action: subagent
    resource: "*"
    effect: deny
  - action: question
    resource: "*"
    effect: deny
  - action: execute
    resource: "*"
    effect: deny
  - action: serena_*
    resource: "*"
    effect: deny
  - action: webfetch
    resource: "*"
    effect: deny
  - action: websearch
    resource: "*"
    effect: deny
  - action: edit
    resource: "olympus/**"
    effect: deny
  - action: edit
    resource: ".codex/**"
    effect: deny
  - action: edit
    resource: "CODEX.md"
    effect: deny
  - action: edit
    resource: "scripts/render_harnesses.py"
    effect: deny
---
