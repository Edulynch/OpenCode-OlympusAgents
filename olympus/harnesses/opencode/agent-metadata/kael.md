---
description: Primary OpenCode V2 orchestrator for scoped project reads, decisions, delegation, and acceptance.
mode: primary
model: "{{opencode_model}}#{{effort}}"
permissions:
  - action: opencode_*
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
  - action: shell
    resource: "*"
    effect: deny
  - action: execute
    resource: "*"
    effect: deny
  - action: write
    resource: "*"
    effect: deny
  # Inherit read, glob, grep and list so user and project restrictions keep their precedence.
  - action: lsp
    resource: "*"
    effect: deny
  - action: webfetch
    resource: "*"
    effect: deny
  - action: websearch
    resource: "*"
    effect: deny
  - action: serena_*
    resource: "*"
    effect: deny
  - action: edit
    resource: "*"
    effect: deny
  - action: subagent
    resource: "*"
    effect: deny
  - action: subagent
    resource: atlas
    effect: allow
  - action: subagent
    resource: veyra
    effect: allow
  - action: subagent
    resource: kovan
    effect: allow
  - action: subagent
    resource: vera
    effect: allow
  - action: subagent
    resource: talos
    effect: allow
  - action: edit
    resource: ".opencode/agents/**"
    effect: deny
  - action: edit
    resource: ".opencode/plugins/olympus-activity/**"
    effect: deny
  - action: edit
    resource: ".opencode/commands/olympus.ultra.md"
    effect: deny
  - action: edit
    resource: ".opencode/commands/olympus.performance.md"
    effect: deny
  - action: edit
    resource: ".opencode/commands/olympus.performance-ultra.md"
    effect: deny
  - action: edit
    resource: ".opencode/scripts/worktree-setup.ps1"
    effect: deny
  - action: edit
    resource: ".opencode/orchestrator-install.json"
    effect: deny
  - action: edit
    resource: "opencode.jsonc"
    effect: deny
  - action: edit
    resource: ".codex/**"
    effect: deny
  - action: edit
    resource: "CODEX.md"
    effect: deny
---
