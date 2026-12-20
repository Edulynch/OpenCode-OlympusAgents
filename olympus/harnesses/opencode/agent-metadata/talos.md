---
description: Conditional security defect and trust-boundary diagnosis specialist; reasons from Kael-supplied evidence without implementation or discovery.
mode: subagent
model: {{opencode_model}}#{{effort}}
permissions:
  - action: apply_patch
    resource: "*"
    effect: deny
  - action: "*"
    resource: "*"
    effect: deny
  - action: shell
    resource: "*"
    effect: deny
  - action: edit
    resource: "*"
    effect: deny
  - action: subagent
    resource: "*"
    effect: deny
  - action: question
    resource: "*"
    effect: deny
  - action: read
    resource: "*"
    effect: deny
  - action: glob
    resource: "*"
    effect: deny
  - action: grep
    resource: "*"
    effect: deny
  - action: list
    resource: "*"
    effect: deny
  - action: lsp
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
