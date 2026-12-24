import { readFileSync } from "node:fs"

// Loaded only by the native launcher. OpenCode applies installed agent metadata
// after this transform. Never copy Plan's file exception or Build's grants.
export default {
  id: "olympus.native-primaries",
  async setup(ctx) {
    const prompts = JSON.parse(readFileSync(ctx.options.prompts, "utf8"))
    await ctx.agent.transform((editor) => {
      const build = editor.get("build")
      const plan = editor.get("plan")
      if (!build || !plan?.instructions?.selected || !plan.instructions.unselected) {
        throw new Error("Native Build and Plan instructions unavailable")
      }
      for (const [id, name, parent] of [["kael", "Kael", build], ["atlas", "Atlas", plan]]) {
        const native = parent.instructions
        const selected = typeof native === "string" ? native : native?.selected
        const exit = typeof native === "string" ? undefined : native?.unselected
        editor.update(id, (item) => {
          item.name = name
          item.instructions = {
            selected: [
              selected, prompts[id],
              id === "atlas"
                ? "Keep plans in chat. Never write a plan file or delegate, even on request. Switch to Kael for execution."
                : "Delegate only within the user's authority and applicable standing instructions.",
            ].filter(Boolean).join("\n\n"),
            unselected: exit ?? "Kael is no longer selected. Follow the current agent.",
          }
        })
      }
    })
    // A session override must never turn Atlas into a writer or dispatcher.
    const inspection = new Set(["read", "glob", "grep", "list", "lsp", "skill", "webfetch", "websearch"])
    await ctx.tool.hook("execute.before", (event) => {
      if (event.agent === "atlas" && (event.codemode !== false || !inspection.has(event.tool))) {
        throw new Error("Atlas can only inspect permitted sources")
      }
    })
  },
}
