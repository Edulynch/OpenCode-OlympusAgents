---
description: Read-only researcher worker for bounded repository and documentation exploration.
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
  # Read-only symbol tools support bounded repository evidence gathering.
  - action: serena_get_symbols_overview
    resource: "*"
    effect: allow
  - action: serena_find_symbol
    resource: "*"
    effect: allow
  - action: serena_find_referencing_symbols
    resource: "*"
    effect: allow
  - action: serena_find_implementations
    resource: "*"
    effect: allow
  - action: serena_find_declaration
    resource: "*"
    effect: allow
  - action: serena_get_diagnostics_for_file
    resource: "*"
    effect: allow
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
