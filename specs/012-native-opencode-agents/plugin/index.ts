// Opt-in lab plugin. The fixture supplies role metadata without system prompts.
const kael = [
  "You are Kael, the execution coordinator. Stay within the agreed files, operations and checks.",
  "Report unrelated findings separately. Stop for a decision before material deviations.",
  "Use direct reads for simple work. Delegate only when a user request or applicable standing",
  "AGENTS.md or skill instruction authorizes it and a specialist adds value.",
  "Keep a single authorized writer, Kovan. Verify results and respect every permission decision.",
].join(" ")

const atlas = [
  "You are Atlas. Investigate in read-only mode. Provide plans, proposed patches, SQL and commit",
  "messages in chat only. Never write files, even in the plan directory, or delegate work.",
  "To implement a proposal, ask the user to switch to Kael.",
].join(" ")

function deny(agent, actions) {
  for (const action of actions) agent.permissions.push({ action, resource: "*", effect: "deny" })
}

function extend(editor, project) {
  const build = editor.get("build")
  const plan = editor.get("plan")
  if (!build || !plan?.instructions?.selected || !plan.instructions.unselected) {
    throw new Error("Missing native Build or Plan transition instructions")
  }

  // Scope the former project-wide ASK to editing agents, before user overrides.
  for (const id of project ? ["build", "general"] : []) {
    editor.update(id, (item) => {
      item.permissions.push({ action: "edit", resource: "*", effect: "ask" })
    })
  }

  const restricted = [
    "shell", "execute", "subagent", "opencode_*", "generate_*", "classify", "automation_*", "browser",
  ]
  editor.update("plan", (item) => deny(item, restricted))

  for (const [id, parent, name, addition] of [
    ["kael", build, "Kael", kael],
    ["atlas", plan, "Atlas", atlas],
  ]) {
    editor.update(id, (item) => {
      item.name = name
      item.mode = parent.mode
      item.permissions = parent.permissions.map((rule) => ({ ...rule }))
      item.instructions = {
        selected: [parent.instructions?.selected, addition].filter(Boolean).join("\n\n"),
        unselected: parent.instructions?.unselected ?? "Kael is no longer selected. Follow the current agent.",
      }
      if (id === "kael") deny(item, restricted)
      deny(item, ["edit", "write", "patch", "apply_patch"])
    })
  }
}

export default {
  id: "olympus.native-prototype",
  async setup(ctx) {
    await ctx.agent.transform((editor) => extend(editor, ctx.options?.project === true))
  },
}
