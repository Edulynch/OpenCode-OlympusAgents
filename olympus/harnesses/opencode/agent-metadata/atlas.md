---
description: Read-only technical analyst and planner; available as a primary or Kael's direct advisory child.
mode: all
model: "{{opencode_model}}#{{effort}}"
permissions:
  # Inherit read and search policy so specific user denials remain effective.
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
  - action: edit
    resource: "*"
    effect: deny
  - action: write
    resource: "*"
    effect: deny
  - action: execute
    resource: "*"
    effect: deny
  - action: subagent
    resource: "*"
    effect: deny
  - action: question
    resource: "*"
    effect: deny
  # Inherit the external-directory fallback; a local wildcard ASK would
  # override an existing specific DENY at the project/global layer.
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
