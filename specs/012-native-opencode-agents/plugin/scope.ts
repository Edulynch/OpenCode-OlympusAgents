// Disposable, host-controlled scopes. No model input can create or amend one.
import { lstatSync, readFileSync, writeFileSync } from "node:fs"
import { join } from "node:path"
import { testing } from "./testing.ts"

function matches(input, expected) {
  return Object.keys(input).length === Object.keys(expected).length &&
    Object.entries(expected).every(([key, value]) => input[key] === value)
}

function check(condition, reason) {
  if (!condition) throw new Error(reason)
}

function summary(task) {
  const status = task.stopped ? "stopped" : task.phase === "complete" ? "verified" : "pending"
  return JSON.stringify({
    status, reason: task.stopped, edited: task.edited, verified: task.index, coverage: task.coverage,
  })
}

function record(task) {
  writeFileSync(task.receipt, summary(task))
}

function stop(task, reason) {
  if (task) {
    task.stopped ??= reason
    record(task)
  }
  // A native refusal or failed check is not a request to grant more access.
  const missing = reason === "no active decision" || reason.startsWith("unapproved")
  throw new Error((missing ? "NEED_AUTHORITY: " : "SCOPE_STOPPED: ") + reason)
}

function validateEdits(plan) {
  check(["professional", "personal"].includes(plan.mode) && plan.objective?.trim(), "missing objective")
  check(Array.isArray(plan.files) && plan.files.length, "missing files")
  const seen = new Set()
  for (const file of plan.files) {
    check(typeof file.path === "string" && /^[a-z][a-z0-9_-]*\.(json|py)$/.test(file.path) &&
      !/^(con|prn|aux|nul|com[0-9]|lpt[0-9])\./.test(file.path) && !seen.has(file.path), "invalid target")
    seen.add(file.path)
    check(typeof file.before === "string" && file.before.length > 0, "missing original")
    check(Array.isArray(file.after) && file.after.length &&
      file.after.every(text => typeof text === "string" && text && text !== file.before), "missing change")
    check(plan.mode === "personal" || file.after.length === 1, "ambiguous professional change")
    check(file.check === (file.path.endsWith(".py") ? "ast" : "json"), "unapproved verification")
  }
}

function loadPlan(directory, id) {
  check(/^ses_[A-Za-z0-9_-]+$/.test(id), "invalid session")
  const plan = JSON.parse(readFileSync(join(directory, id + ".json"), "utf8"))
  if (plan.mode === "testing") {
    check(matches(plan, { mode: "testing", objective: plan.objective }) &&
      typeof plan.objective === "string" && plan.objective.trim(), "invalid testing decision")
  } else {
    validateEdits(plan)
  }
  // A restart or plugin reload cannot replay a consumed decision.
  const receipt = join(directory, id + ".used")
  writeFileSync(receipt, "", { flag: "wx" })
  const task = { plan, receipt, index: 0, edited: [], phase: "dispatch" }
  record(task)
  return task
}

export async function installScope(ctx, directory) {
  const sessions = new Map()
  const pending = new Map()
  let active
  const get = sessionID => ctx.session.get({ sessionID })
  function contents(path) {
    const file = join(ctx.location.directory, path)
    const stat = lstatSync(file)
    check(stat.isFile() && stat.nlink === 1, "unsafe file")
    return readFileSync(file, "utf8")
  }

  await ctx.tool.transform(editor => editor.add({
    name: "scope_status",
    description: "Read the current Kael task receipt before reporting a result.",
    input: { type: "object", properties: {}, additionalProperties: false },
    options: { codemode: { pinned: true } },
    async execute(_, context) {
      const task = sessions.get(context.sessionID)
      check(context.agent === "kael" && task, "no active scope")
      return { content: summary(task) }
    },
  }))

  await ctx.tool.hook("execute.before", async event => {
    if (event.agent !== "kael" && event.agent !== "kovan") return
    const { agent, sessionID, tool, input } = event
    let task
    try {
      const session = await get(sessionID)
      check(session.id === sessionID && session.agent === agent, "wrong session")
      const root = agent === "kael" ? session : await get(session.parentID)
      task = sessions.get(root.id)
      if (!task && agent === "kael") {
        check(!active || (!active.busy && (active.stopped || active.phase === "complete")), "writer busy")
        task = loadPlan(directory, root.id)
        active = task
        sessions.set(root.id, task)
        if (task.plan.mode === "testing") task.tests = testing(ctx.location.directory)
      }
      check(task && !root.parentID && !root.fork, "inactive scope")
      if (agent === "kael" && tool === "scope_status" && event.codemode === false) return
      check(!task.stopped && !task.busy && event.codemode === false, "scope stopped or busy")
      check(root.agent === "kael", "inactive scope")
      if (agent === "kael") {
        check(task.phase === "dispatch" && tool === "subagent" &&
          matches(input, { agent: "kovan", prompt: task.plan.objective, description: input.description }),
          "unapproved dispatch")
      } else {
        check(session.agent === "kovan" && !session.fork && task.child === sessionID, "wrong writer")
        if (task.tests) {
          task.tests.before(task, event)
        } else {
          const file = task.plan.files[task.index]
          check(file && tool === task.phase, "unexpected operation")
          const { path, before } = file
          if (tool === "read") {
            check(matches(input, { path }), "unexpected read")
          } else if (tool === "edit") {
            check(matches(input, { path, oldString: before, newString: input.newString }) &&
              file.after.includes(input.newString), "unapproved edit")
            task.selected = input.newString
          } else {
            const module = file.check === "ast" ? "ast" : "json.tool"
            check(tool === "shell" && matches(input, { command: "python -I -B -m " + module + " " + path }),
              "unapproved verification")
          }
          check(contents(path) === (tool === "shell" ? task.selected : before), "file changed")
        }
      }
      task.busy = true
      pending.set(event.sessionID + "/" + event.id, task)
    } catch (error) {
      stop(task, task ? error.message : "no active decision")
    }
  })

  await ctx.tool.hook("execute.after", event => {
    const key = event.sessionID + "/" + event.id
    const task = pending.get(key)
    if (!task) return
    pending.delete(key)
    task.busy = false
    try {
      check(event.status === "completed", "native operation failed")
      if (event.tool === "subagent") {
        task.child = event.result.metadata?.sessionID
        check(task.child, "missing child")
        task.phase = task.tests ? "testing" : "read"
      } else if (task.tests) {
        task.tests.after(task, event)
      } else if (event.tool === "read") {
        task.phase = "edit"
      } else if (event.tool === "edit") {
        check(contents(task.plan.files[task.index].path) === task.selected, "unexpected edit result")
        task.edited.push(task.plan.files[task.index].path)
        task.phase = "shell"
      } else {
        check(event.result.output?.exitCode === 0, "verification failed")
        check(contents(task.plan.files[task.index].path) === task.selected, "verification drift")
        task.index++
        task.phase = task.index === task.plan.files.length ? "complete" : "read"
      }
      record(task)
    } catch (error) {
      stop(task, error.message)
    }
  })
}
