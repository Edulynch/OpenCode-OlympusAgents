// Disposable lab only. No role changes, permission grants or Atlas dispatch.
import { lstatSync } from "node:fs"
import { join } from "node:path"

const workers = new Set(["kovan", "veyra", "vera", "talos"])
const sample = "sample.txt"

export default {
  id: "olympus.readonly-lab",
  async setup(ctx) {
    await ctx.session.hook("context", event => {
      if (!workers.has(event.agent)) return
      const read = event.tools.read
      event.tools = read && event.agent !== "talos" ? { read } : {}
    })
    await ctx.permission.hook("evaluate", event => {
      if (!workers.has(event.agent)) return
      if (event.agent === "talos" || event.action !== "read" ||
          event.resources.length !== 1 || event.resources[0] !== sample) {
        event.effect = "deny"
      }
    })
    await ctx.tool.hook("execute.before", event => {
      if (!workers.has(event.agent)) return
      if (event.agent === "talos" || event.codemode !== false ||
          event.tool !== "read" || event.input?.path !== sample) {
        throw new Error("Outside the read-only fixture")
      }
      const file = lstatSync(join(ctx.location.directory, sample))
      if (!file.isFile() || file.nlink !== 1) throw new Error("Invalid fixture")
    })
  },
}
