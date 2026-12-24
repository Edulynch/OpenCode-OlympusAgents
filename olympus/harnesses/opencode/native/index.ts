import { readFileSync } from "node:fs"

// Loaded only by the native launcher. OpenCode applies installed agent metadata
// after this transform. Never copy Plan's file exception or Build's grants.
export default {
  id: "olympus.native-primaries",
  async setup(ctx) {
    await installShellReports(ctx)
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
                : "Delegate only within the user's authority and applicable standing instructions. Reconcile the native Kovan shell report with the requested checks. Report observed exit codes separately from whether the task succeeded. Missing codes are unknown.",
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

// OpenCode 2.6.7 can omit exit 0 from the model-facing shell text.
// Retain only call order and native outcomes, never commands or stdout.
function outcome(event) {
  if (event.status !== "completed" || !event.result) return "unknown"
  const { output, metadata } = event.result
  const code = output?.exitCode
  if (event.input?.background || output?.shellID || metadata?.background || metadata?.status === "running") return "pending"
  if (!Number.isSafeInteger(code) || (metadata?.exit != null && metadata.exit !== code)) return "unknown"
  return code
}

async function installShellReports(ctx) {
  const children = new Map()
  const reports = new Map()
  await ctx.tool.hook("execute.after", (event) => {
    if (event.agent === "kael" && event.tool === "subagent" && event.input?.agent === "kovan") {
      const child = event.status === "completed" && event.result?.metadata?.sessionID
      if (!child || !event.sessionID) return
      children.delete(child)
      children.set(child, { parent: event.sessionID, calls: [], omitted: 0 })
      if (children.size > 128) children.delete(children.keys().next().value)
      return
    }
    if (event.agent !== "kovan" || event.tool !== "shell" || event.codemode !== false) return
    const exit = outcome(event)
    const run = children.get(event.sessionID)
    if (run) {
      if (run.calls.length === 64) {
        run.calls.shift()
        run.omitted++
      }
      run.calls.push({ step: run.omitted + run.calls.length + 1, exit })
    }
    if (event.status === "completed" && Array.isArray(event.result?.content)) {
      event.result.content.push({ type: "text", text: "Olympus shell exit: " + exit })
    }
  })

  await ctx.session.hook("context", (event) => {
    if (event.agent !== "kael") return
    // Replay a receipt only on its original notice, including provider retries.
    let latest = true
    for (let i = event.messages.length - 1; i >= 0; i--) {
      const message = event.messages[i]
      if (message.role !== "user") latest = false
      const meta = message.metadata
      if (meta?.source !== "subagent" || meta.agent !== "kovan" || !message.id || !Array.isArray(message.content)) continue
      const key = JSON.stringify([event.sessionID, meta.childID, message.id])
      if (latest && !reports.has(key)) {
        const run = children.get(meta.childID)
        if (!run || run.parent !== event.sessionID) continue
        children.delete(meta.childID)
        reports.set(key, run.calls.length
          ? "\nOlympus Kovan shell report " + JSON.stringify({ omitted: run.omitted, calls: run.calls })
          : "")
        if (reports.size > 128) reports.delete(reports.keys().next().value)
      }
      const text = reports.get(key)
      if (text && !message.content.some(part => part.text === text)) message.content.push({ type: "text", text })
    }
  })
}
