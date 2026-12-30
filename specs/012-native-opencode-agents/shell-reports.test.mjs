import { createHash } from "node:crypto"
import assert from "node:assert/strict"
import { test } from "node:test"
import { mkdtempSync, writeFileSync, rmSync } from "node:fs"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { after } from "node:test"
import plugin from "../../olympus/harnesses/opencode/native/index.ts"
import { dispatchLimits } from "./dispatch-limits.mjs"

const directory = mkdtempSync(join(tmpdir(), "native-reports-"))
after(() => rmSync(directory, { recursive: true }))
const prompts = join(directory, "prompts.json")
writeFileSync(prompts, "{}")

async function nativeHooks(records, approve) {
  const hooks = {}
  const hook = (name, fn) => {
    const previous = hooks[name]
    hooks[name] = previous ? event => Promise.all([previous(event), fn(event)]) : fn
  }
  await plugin.setup({
    options: { prompts },
    location: { directory }, tool: { hook }, permission: { hook, assert: approve }, agent: { transform() {} },
    session: { hook, get: async ({ sessionID }) => records.get(sessionID),
      update: async ({ sessionID, ...changes }) => { Object.assign(records.get(sessionID), changes) } },
  })
  return hooks
}

async function fixture(prompt) {
  const hooks = await nativeHooks(new Map())
  const after = hooks["execute.after"]
  function dispatch() {
    after({ agent: "kael", tool: "subagent", sessionID: "root", input: { agent: "kovan", prompt },
      status: "completed", result: { metadata: { sessionID: "child" } } })
  }
  function shell(code, extra = {}) {
    const content = [{ type: "text", text: "private stdout" }]
    after({ agent: "kovan", tool: "shell", sessionID: "child", codemode: false,
      status: "completed", result: { output: { exitCode: code }, content }, ...extra })
    return content.at(-1).text
  }
  const notice = id => ({ role: "user", id, content: [],
    metadata: { source: "subagent", agent: "kovan", childID: "child" } })
  function deliver(message, extra = {}) {
    hooks.context({ agent: "kael", sessionID: "root", messages: [message], ...extra })
    return message.content.map(part => part.text)
  }
  dispatch()
  function worker(tool, input, result, extra = {}) {
    after({ agent: "kovan", sessionID: "child", codemode: false, status: "completed", tool, input, result, ...extra })
  }
  return { dispatch, shell, notice, deliver, worker }
}

test("review evidence binds observed edits, text comparisons and shell order to one attempt", async () => {
  const { worker, shell, dispatch, notice, deliver } = await fixture()
  const read = (path, content) => worker("read", { path }, {
    output: { type: "text", offset: 1, content }, metadata: { truncated: false },
  })
  read("check.py", "private baseline")
  read("changed.txt", "original")
  worker("patch", {}, { metadata: { files: [
    { file: "one.py", patch: "secret diff" }, { file: "two.py" },
  ] } })
  shell(0)
  read("check.py", "private baseline")
  read("changed.txt", "different")
  const msg = notice("first")
  assert.deepEqual(deliver(msg, { sessionID: "other" }), [])
  const [receipt] = deliver(msg)
  assert.match(receipt, /VALIDATION, EXPECTED_OUTPUT.*native data/)
  assert.match(receipt, /"path":"one.py","afterShellCalls":0/)
  assert.match(receipt, /"path":"two.py"/)
  assert.match(receipt, /"path":"check.py","equal":true/)
  assert.match(receipt, /"path":"changed.txt","equal":false/)
  assert.match(receipt, /"exit":0/)
  assert.doesNotMatch(receipt, /secret|private|different|original/)
  assert.deepEqual(deliver(msg), [receipt])
  dispatch()
  shell(7)
  read("check.py", "private baseline")
  assert.doesNotMatch(deliver(notice("second"))[0], /check.py|one.py|two.py/)
})

test("partial reads, untrusted paths and later edits cannot certify unchanged text", async () => {
  const { worker, shell, notice, deliver } = await fixture()
  const result = { output: { type: "text", offset: 1, content: "private" }, metadata: { truncated: false } }
  for (const path of ["a", "b", "c", "d"]) worker("read", { path }, result)
  shell(0)
  worker("read", { path: "a" }, result)
  worker("edit", {}, { metadata: { files: [{ file: "late" }, { file: "../outside" }, { file: "C:\\outside" }] } })
  worker("read", { path: "b", limit: 1 }, result)
  worker("read", { path: "c" }, { ...result, metadata: { truncated: true } })
  worker("read", { path: "d" }, result, { status: "error" })
  const [receipt] = deliver(notice("review"))
  assert.match(receipt, /"path":"late","afterShellCalls":1/)
  assert.match(receipt, /"incompleteEditMetadata":true/)
  assert.match(receipt, /"beforeAfterText":\[\]/)
  assert.doesNotMatch(receipt, /outside|private/)
})

test("command comparison is literal, scoped and independent of execution status", async () => {
  const line = "EXACT_COMMAND: private check"
  const { shell, deliver, notice } = await fixture("SCOPED_WORK\r\n" + line)
  for (const input of [{ command: "private check " }, { command: "private check", workdir: "elsewhere" },
    { command: "private check", background: true }]) shell(0, { input })
  const [text] = deliver(notice("n"))
  assert.doesNotMatch(text, /private|elsewhere/)
  const { calls } = JSON.parse(text.split("Olympus Kovan shell report ")[1])
  assert.deepEqual(calls.map(c => c.matchesExactCommand), [false, true, true])
  assert.deepEqual(calls.map(c => c.foregroundDefaultDirectory), [true, false, false])
  const ambiguous = await fixture(line + "\n" + line)
  ambiguous.shell(0, { input: { command: "private check" } })
  assert.doesNotMatch(ambiguous.deliver(notice("other"))[0], /matchesExactCommand/)
})

test("missing, conflicting and pending results cannot produce zero", async () => {
  const { shell, deliver, notice } = await fixture()
  assert.equal(shell(undefined), "Olympus shell exit: unknown")
  shell(0, { status: "error" })
  shell(0, { result: { output: { exitCode: 0 }, metadata: { exit: 1 } } })
  shell(0, { input: { background: true } })
  const [text] = deliver(notice("a"))
  assert.deepEqual(JSON.parse(text.slice(text.indexOf("{"))).calls.map(c => c.exit),
    ["unknown", "unknown", "unknown", "pending"])
})

test("only the originating Kael notice gets the report, once per render", async () => {
  const { dispatch, shell, deliver, notice } = await fixture()
  shell(9)
  shell(0, { sessionID: "other" })
  shell(0, { codemode: true })
  assert.deepEqual(deliver(notice("a"), { sessionID: "other" }), [])
  assert.deepEqual(deliver(notice("a"), { agent: "atlas" }), [])
  assert.deepEqual(deliver({ ...notice("a"), metadata: {} }), [])
  const first = notice("a")
  const receipt = deliver(first)
  assert.equal(receipt.length, 1)
  assert.match(receipt[0], /"exit":9/)
  assert.doesNotMatch(receipt[0], /private|stdout|"exit":0/)
  assert.deepEqual(deliver(first), receipt)
  assert.deepEqual(deliver(notice("b")), [])
  dispatch()
  shell(0)
  assert.deepEqual(deliver(notice("a")), receipt)
  assert.match(deliver(notice("c"))[0], /"exit":0/)
})

test("bounded history discloses omitted calls", async () => {
  const { shell, deliver, notice } = await fixture()
  for (let i = 0; i < 65; i++) shell(i)
  const [text] = deliver(notice("a"))
  const report = JSON.parse(text.slice(text.indexOf("{")))
  assert.equal(report.omitted, 1)
  assert.equal(report.calls.length, 64)
  assert.deepEqual(report.calls[0], { step: 2, exit: 1 })
})

test("specialists require the current direct Kael parent and identical ordered rules", async () => {
  const parent = { id: "root", agent: "kael" }
  const child = { id: "child", parentID: "root" }
  const records = new Map([["root", parent], ["child", child]])
  const hooks = await nativeHooks(records)
  const before = hooks["execute.before"]
  for (const agent of ["kovan", "veyra", "talos", "vera", "atlas"]) {
    child.agent = agent
    child.metadata = agent === "kovan" ? { olympusScopedKovan: child.id } : {}
    const call = { agent, sessionID: child.id, tool: "read", codemode: false }
    const resume = { agent: "kael", sessionID: parent.id, tool: "subagent",
      input: { agent, sessionID: child.id, prompt: "SCOPED_WORK\nTest" } }
    const deny = { action: "read", resource: "private.txt", effect: "deny" }
    const ask = { action: "read", resource: "*", effect: "ask" }
    parent.permissions = [ask, deny]
    child.permissions = [ask, deny]
    await before(call)
    await before(resume)
    for (const effect of ["ask", "deny"]) {
      const native = { ...call, action: "read", effect }
      await hooks.evaluate(native)
      assert.equal(native.effect, effect)
    }
    child.permissions = [deny, ask]
    await assert.rejects(before(call), /Worker authority/)
    await assert.rejects(before(resume), /Worker authority/)
    const stale = { ...call, action: "read", effect: "allow" }
    await hooks.evaluate(stale)
    assert.equal(stale.effect, "deny")
    child.permissions = [ask, deny]
    parent.agent = "atlas"
    await assert.rejects(before(call), /Worker authority/)
    parent.agent = "kael"
    child.parentID = "other"
    await assert.rejects(before(resume), /Worker authority/)
    await assert.rejects(before(call), /Worker authority/)
    child.parentID = "root"
  }
})

test("missing or cyclic origins fail closed and unrelated native children keep their tools", async () => {
  const parent = { id: "root", agent: "build" }
  const child = { id: "child", parentID: "root", agent: "general" }
  const records = new Map([["root", parent], ["child", child]])
  const before = (await nativeHooks(records))["execute.before"]
  const call = { agent: "general", sessionID: "child", tool: "read" }
  await before(call)
  parent.fork = { sessionID: "missing" }
  await assert.rejects(before(call), /Worker authority/)
  parent.fork.sessionID = "root"
  await assert.rejects(before(call), /Worker authority/)
})

test("abort the handoff if OpenCode does not persist the denial", async () => {
  const parent = { id: "root", agent: "kael", permissions: [] }
  const child = { id: "child", parentID: "root", agent: "vera",
    get permissions() { return [] }, set permissions(value) {} }
  const hooks = await nativeHooks(new Map([["root", parent], ["child", child]]))
  await assert.rejects(hooks.prompt({ sessionID: child.id, prompt: {
    text: "You are a subagent spawned by another session.\nANALYSIS_ONLY\nReview",
  } }), /Worker authority/)
  assert.equal(child.metadata.olympusAnalysisOnly, true)
})

test("analysis mode cannot gain tools from a follow-up or copied metadata", async () => {
  const parent = { id: "root", agent: "kael" }
  const child = { id: "child", parentID: "root", agent: "kovan" }
  const hooks = await nativeHooks(new Map([["root", parent], ["child", child]]))
  const prompt = text => hooks.prompt({ sessionID: child.id,
    prompt: { text: "You are a subagent spawned by another session.\n" + text } })
  const call = { sessionID: child.id, agent: child.agent, tool: "shell", input: { command: "node --version" } }
  for (const label of ["ANALYSIS_ONLY\nReview", "Missing mode", "SCOPED_WORK\nANALYSIS_ONLY", "SCOPED_WORK"]) {
    child.metadata = { unrelated: "preserved" }
    child.permissions = []
    await prompt(label)
    await assert.rejects(prompt("SCOPED_WORK\nRun a command"), /Worker authority/)
    assert.deepEqual(child.permissions, [{ action: "*", resource: "*", effect: "deny" }])
    assert.equal(child.metadata.unrelated, "preserved")
    const event = { ...call, messages: [], tools: { shell: {}, edit: {} }, system: [] }
    await hooks.context(event)
    assert.deepEqual(event.tools, {})
    await assert.rejects(hooks["execute.before"](call), /Worker authority/)
  }
  child.agent = "veyra"
  await assert.rejects(hooks["execute.before"]({ ...call, agent: child.agent }), /Worker authority/)
  child.agent = "kovan"
  child.metadata = { olympusScopedKovan: "other" }
  await assert.rejects(hooks["execute.before"](call), /Worker authority/)
  child.metadata = {}
  child.permissions = []
  await prompt("SCOPED_WORK\r\nRun the authorized test")
  await hooks["execute.before"](call)
  await assert.rejects(hooks["execute.before"]({ sessionID: "root", agent: "kael",
    tool: "subagent", input: { sessionID: "child", agent: "kovan", prompt: "ANALYSIS_ONLY\nReview" }
  }), /Worker authority/)
})

test("trial start and resume limits are independent and scoped to one run", () => {
  const start = { tool: "subagent", input: {} }
  const resume = { tool: "subagent", input: { sessionID: "child" } }
  const guard = dispatchLimits(1, 1)
  guard({ tool: "read" })
  guard(resume)
  assert.throws(() => guard(resume), /resumes/)
  guard(start)
  assert.throws(() => guard(start), /starts/)
  const next = dispatchLimits(0, 1)
  assert.throws(() => next(start), /starts/)
  next(resume)
  assert.throws(() => dispatchLimits(-1, 1), RangeError)
})

test("Kael gets a wait notice and cannot resume an active worker", async () => {
  const parent = { id: "root", agent: "kael" }
  const child = { id: "child", parentID: "root", agent: "veyra" }
  const hooks = await nativeHooks(new Map([["root", parent], ["child", child]]))
  const call = { sessionID: parent.id, agent: parent.agent, tool: "subagent", input: { agent: child.agent } }
  const result = { metadata: { sessionID: child.id }, content: [{ type: "text", text: "Started" }] }
  await hooks["execute.after"]({ ...call, result, status: "completed" })
  assert.equal(result.content[0].text, "Started")
  assert.match(result.content[1].text, /end your turn/)
  const resume = { ...call, input: { ...call.input, sessionID: child.id, prompt: "Continue" } }
  for (const time of [{ busy: 5 }, { busy: 5, idle: 3 }]) {
    child.time = time
    await assert.rejects(hooks["execute.before"](resume), /Do not poll/)
    await hooks["execute.before"](call)
  }
  child.time = { busy: 5, idle: 6 }
  await hooks["execute.before"](resume)
})

test("an exclusive command is distinct from a complete execution prohibition", async () => {
  const parent = { id: "root", agent: "kael" }
  const child = { id: "child", parentID: "root", agent: "kovan" }
  const hooks = await nativeHooks(new Map([["root", parent], ["child", child]]))
  for (const [limit, mode] of [
    ["Do not run anything else.", child.id], ["No ejecutes nada más.", child.id],
    ["Do not run any command other than exactly `python -I -B check_case.py`.", child.id],
    ["Do not execute any commands other than node --version.", child.id],
    ["Do not run anything other than ./check.", child.id],
    ["Do not run any command other than .", "analysis"],
    ["Do not run any command other than", "analysis"],
    ["Do not run any command other than node. Do not execute anything.", "analysis"],
    ["Do not run any commands.", "analysis"],
    ["Do not run anything.", "analysis"], ["No ejecutes nada.", "analysis"],
  ]) {
    child.metadata = {}
    child.permissions = []
    await hooks.prompt({ sessionID: child.id, prompt: {
      text: "You are a subagent spawned by another session.\nSCOPED_WORK\n" + limit,
    } })
    assert.equal(child.metadata.olympusScopedKovan, mode)
  }
})

test("only a scoped literal check distinguishes a Spanish limit from a ban", async () => {
  const opening = "You are a subagent spawned by another session.\n"
  const exact = "EXACT_COMMAND: node --version"
  const bounded = "SCOPED_WORK\n" + exact + "\n"
  const limit = "No ejecutar comandos adicionales."
  const permissions = [{ action: "edit", resource: "*", effect: "deny" }]
  for (const [task, user, isolated] of [
    [bounded + "No ejecutar nada adicional.", "", false],
    [bounded + "No ejecutes comandos adicionales; reporta el resultado.", "", false],
    [bounded.replaceAll("\n", "\r\n") + limit, "", false],
    [bounded + limit, "No ejecutar nada.", true],
    [bounded + limit, limit, true],
    [bounded + limit + " No ejecutar nada.", "", true],
    [bounded + "No ejecutar comandos. " + limit, "", true],
    [bounded + "No ejecutar nada adicional ni el control.", "", true],
    [bounded + "ANALYSIS_ONLY\n" + limit, "", true],
    ["ANALYSIS_ONLY\n" + exact + "\n" + limit, "", true],
    ["SCOPED_WORK\n" + limit, "", true],
    ["SCOPED_WORK\nEXACT_COMMAND:   \n" + limit, "", true],
    [bounded + exact + "\n" + limit, "", true],
    [bounded + "  EXACT_COMMAND: node other.js\n" + limit, "", true],
    [bounded + "exact_command : node other.js\n" + limit, "", true],
  ]) {
    const parent = { id: "root", agent: "kael", permissions }
    const child = { id: "child", parentID: "root", agent: "kovan", permissions: structuredClone(permissions) }
    const hooks = await nativeHooks(new Map([["root", parent], ["child", child]]))
    await hooks.prompt({ sessionID: parent.id, prompt: { text: user } })
    await hooks.prompt({ sessionID: child.id, prompt: { text: opening + task } })
    assert.equal(child.metadata.olympusScopedKovan, isolated ? "analysis" : child.id, task)
    assert.deepEqual(child.permissions, isolated ? [{ action: "*", resource: "*", effect: "deny" }] : permissions)
    const denied = { sessionID: child.id, agent: child.agent, action: "edit", effect: "deny" }
    await hooks.evaluate(denied)
    assert.equal(denied.effect, "deny")
    await assert.rejects(hooks.prompt({ sessionID: child.id, prompt: { text: bounded + "No ejecutar comandos." } }))
  }
})

test("a scoped read exception cannot unlock another tool or clear a veto", async () => {
  const opening = "You are a subagent spawned by another session.\n"
  const assignment = "SCOPED_WORK\nREAD_SCOPE: preview.txt\nSolo Read sobre este archivo.\n"
  const exception = "No ejecutar nada además de la lectura autorizada."
  const inline = "SCOPED_WORK\nREAD_SCOPE=preview.txt. Solo la herramienta Read sobre este archivo.\n"
  const qualified = "Leer el archivo, sin ejecutar nada más."
  const permissions = [{ action: "edit", resource: "*", effect: "deny" }]
  for (const [task, user, allowed] of [
    [inline + qualified, "", true],
    [inline + "No ejecutar comandos, no editar.", "", true],
    [inline + "No ejecutar comandos. No leer.", "", false],
    [inline + "No ejecutar comandos. Sin herramientas.", "", false],
    [inline + "No ejecutar comandos. No usar Read.", "", false],
    [inline + "No ejecutar comandos.", "No ejecutar comandos.", false],
    [inline.replace("preview.txt", "Solo `preview.txt` mediante Read") + "No ejecutar comandos.", "", true],
    [inline + "Sin ejecutar nada.", "", false],
    [inline + qualified + " Sin ejecutar nada.", "", false],
    [inline + qualified, "Sin ejecutar nada.", false],
    [inline + qualified + "\nREAD_SCOPE: other.txt", "", false],
    [inline + qualified + "\nEXACT_COMMAND: node --version", "", false],
    [inline.replace("preview.txt", "a.txt,b.txt") + qualified, "", false],
    [inline.replace("Solo la herramienta Read", "Read") + qualified, "", false],
    [assignment + exception, "", true],
    [assignment + exception, "No ejecutar nada.", false],
    [assignment + exception + " No ejecutar nada.", "", false],
    [assignment + "No ejecutar nada.", "", false],
    [assignment + exception + "\nEXACT_COMMAND: node --version", "", false],
    ["SCOPED_WORK\n" + exception, "", false],
    [assignment + "READ_SCOPE: other.txt\n" + exception, "", false],
    [assignment.replace("preview.txt", "../other.txt") + exception, "", false],
    [assignment.replace("preview.txt", ".") + exception, "", false],
    [assignment.replace("preview.txt", "files/") + exception, "", false],
    [assignment.replace("preview.txt", "`preview.txt` `other.txt`") + exception, "", false],
    [assignment.replace("preview.txt", "`preview.txt` únicamente.") + exception, "", true],
    [assignment.replace("preview.txt", "C:/other.txt") + exception, "", false],
    [assignment.replace("SCOPED_WORK", "ANALYSIS_ONLY") + exception, "", false],
  ]) {
    const parent = { id: "root", agent: "kael", permissions }
    const child = { id: "child", parentID: "root", agent: "kovan", permissions: structuredClone(permissions) }
    const hooks = await nativeHooks(new Map([["root", parent], ["child", child]]))
    const worker = { sessionID: child.id, agent: child.agent }
    const prompt = text => hooks.prompt({ ...worker, prompt: { text } })
    await hooks.prompt({ sessionID: parent.id, prompt: { text: user } })
    await prompt(opening + task)
    const context = { ...worker, system: [], messages: [], tools: { read: {}, shell: {}, edit: {} } }
    await hooks.context(context)
    assert.deepEqual(Object.keys(context.tools), allowed ? ["read"] : [])
    assert.equal(context.system.at(-1).text.split(".")[0], allowed ? "SCOPED_WORK" : "ANALYSIS_ONLY")
    for (const tool of ["edit", "shell", "glob", "execute"]) {
      const evaluation = { ...worker, action: tool, effect: "allow" }
      await hooks.evaluate(evaluation)
      assert.equal(evaluation.effect, "deny")
      await assert.rejects(hooks["execute.before"]({ ...worker, tool, input: {} }))
    }
    if (!allowed) {
      await assert.rejects(prompt("SCOPED_WORK\nResume"))
      continue
    }
    const read = { ...worker, action: "read", effect: "deny" }
    await hooks.evaluate(read)
    assert.equal(read.effect, "deny")
    await hooks["execute.before"]({ ...worker, tool: "read", input: { path: "preview.txt" } })
    await assert.rejects(hooks["execute.before"]({ ...worker, tool: "read", input: { path: "other.txt" } }))
    await assert.rejects(hooks["execute.before"]({ ...worker, tool: "read", codemode: true, input: { path: "preview.txt" } }))
    assert.ok(!JSON.stringify(child.metadata).includes("preview.txt"))
    await prompt("Completion notice")
    await assert.rejects(hooks["execute.before"]({ ...worker, tool: "shell", input: { command: "node --version" } }))
    parent.agent = "atlas"
    await assert.rejects(prompt("SCOPED_WORK\nFollow up"))
    parent.agent = "kael"
    await prompt("SCOPED_WORK\nFollow up")
    const resumed = { ...worker, system: [], messages: [], tools: { read: {}, shell: {} } }
    await hooks.context(resumed)
    assert.match(resumed.system.at(-1).text, /^SCOPED_WORK\b/)
    assert.deepEqual(Object.keys(resumed.tools), ["read", "shell"])
    const pending = { ...worker, action: "shell", effect: "ask" }
    await hooks.evaluate(pending)
    assert.equal(pending.effect, "ask")
    assert.deepEqual(child.permissions, permissions)
  }
})

test("a scoped command limit keeps native approval for a continuing effect", async () => {
  const parent = { id: "root", agent: "kael" }
  const child = { id: "child", parentID: "root", agent: "kovan" }
  const requests = []
  const hooks = await nativeHooks(new Map([["root", parent], ["child", child]]), async request => requests.push(request))
  const command = "node monitor.js"
  const task = "SCOPED_WORK\nPERSISTENT_EFFECT\nEXACT_COMMAND: " + command + "\nNo ejecutar nada adicional."
  await hooks.prompt({ sessionID: child.id, prompt: { text: "You are a subagent spawned by another session.\n" + task } })
  const event = { sessionID: child.id, agent: child.agent, tool: "shell", input: { command } }
  assert.ok(!JSON.stringify(child.metadata).includes(command))
  for (const extra of [{ input: { command: command + " --other" } }, { codemode: true }, { tool: "execute" }, { tool: "command" }]) {
    await assert.rejects(hooks["execute.before"]({ ...event, ...extra }))
  }
  assert.equal(requests.length, 0)
  await hooks["execute.before"](event)
  assert.equal(requests.length, 1)
  assert.equal(requests[0].resources[0], command)
})

test("persistent shell approval binds to one command and current authority", async () => {
  const parent = { id: "root", agent: "kael" }
  const child = { id: "child", parentID: "root", agent: "kovan", metadata: { olympusScopedKovan: "child" } }
  const requests = []
  let onAsk
  const hooks = await nativeHooks(new Map([["root", parent], ["child", child]]), async request => {
    requests.push(request)
    onAsk?.()
  })
  const before = hooks["execute.before"]
  const call = { sessionID: child.id, agent: child.agent, tool: "shell", messageID: "m", id: "c" }
  const input = { command: "node --version" }
  await before({ ...call, input })
  assert.equal(requests.length, 0)
  for (const command of ["Start-Process node", "docker run -d demo", "nohup worker", "schtasks /create"]) {
    const count = requests.length
    await before({ ...call, input: { command } })
    assert.equal(requests.length, count + 1)
    const request = requests.at(-1)
    assert.equal(request.action, "shell")
    assert.equal(request.source, undefined)
    assert.deepEqual(request.resources, [command, request.metadata.risk, "Directorio: " + directory])
    assert.match(request.metadata.risk, /Kovan · Riesgo: .*procesos/)
    assert.equal(request.metadata.callID, call.id)
    assert.equal(request.metadata.messageID, call.messageID)
    const evaluation = { ...request, effect: "allow" }
    await hooks.evaluate(evaluation)
    assert.equal(evaluation.effect, "ask")
    assert.equal(requests.at(-1).save, undefined)
  }
  await hooks.prompt({ sessionID: "child", prompt: { text: "SCOPED_WORK\nPERSISTENT_EFFECT\nUpdate" } })
  onAsk = () => { input.command = "git status" }
  await assert.rejects(before({ ...call, input }), /Worker authority/)
  onAsk = () => { parent.agent = "atlas" }
  await assert.rejects(before({ ...call, input }), /Worker authority/)
  parent.agent = "kael"
  const deny = { ...requests[0], effect: "deny" }
  await hooks.evaluate(deny)
  assert.equal(deny.effect, "deny")
})

test("a denied native request reports no start without losing other shell results", async () => {
  const records = new Map([
    ["root", { id: "root", agent: "kael" }],
    ["child", { id: "child", parentID: "root", agent: "kovan", metadata: { olympusScopedKovan: "child" } }],
  ])
  const hooks = await nativeHooks(records, async () => { throw new Error("rejected") })
  hooks["execute.after"]({ agent: "kael", sessionID: "root", tool: "subagent", input: { agent: "kovan" },
    status: "completed", result: { metadata: { sessionID: "child" } } })
  const call = { agent: "kovan", sessionID: "child", tool: "shell", codemode: false }
  hooks["execute.after"]({ ...call, status: "completed", result: { output: { exitCode: 7 } } })
  await assert.rejects(hooks["execute.before"]({ ...call, input: { command: "Start-Process private" } }), /rejected/)
  const message = { role: "user", id: "n", content: [],
    metadata: { source: "subagent", agent: "kovan", childID: "child" } }
  await hooks.context({ sessionID: "root", agent: "kael", messages: [message] })
  const text = message.content[0].text
  assert.match(text, /blocked before execution.*: 1/)
  assert.doesNotMatch(text, /private/)
  assert.equal(JSON.parse(text.split("Olympus Kovan shell report ")[1]).calls[0].exit, 7)
})

test("EvoSpec binds the effective route to a fresh inspection in this worker", async () => {
  const records = new Map([["root", { id: "root", agent: "kael" }]])
  for (const id of ["a", "b"]) records.set(id, {
    id, agent: "kovan", parentID: "root", metadata: { olympusScopedKovan: id },
  })
  const hooks = await nativeHooks(records)
  let serial = 0
  const call = (command, sessionID = "a") => ({
    sessionID, agent: "kovan", id: String(++serial), tool: "shell", codemode: false, input: { command },
  })
  const prefix = "evospec --client opencode --session OLYMPUS_SESSION delegation "
  let hints = 0
  const finish = (event, text, truncated = false) => {
    const result = { content: [{ type: "text", text }], output: { exitCode: 0 }, metadata: { exit: 0, truncated } }
    Object.freeze(result.content[0])
    hooks["execute.after"]({ ...event, status: "completed", result })
    const hint = result.content.find(part => part.text.startsWith("Delegated decision syntax"))
    if (hint) {
      hints++
      const grant = JSON.parse(text).continuity.delegation
      assert.equal(grant.approval, "auto")
      assert.equal(grant.state, "ACTIVE")
      assert.equal(hint.text.includes('"advisor":true'), grant.review_policy === "INDEPENDENT_ADVISOR")
      assert.match(hint.text, /OLYMPUS_SESSION delegation --revision 7 --data /)
      if (grant.review_policy === "INDEPENDENT_SESSION") assert.match(hint.text, /--data '\{.*\}' --json$/)
    }
    return result.content[0].text
  }
  const before = hooks["execute.before"]
  for (const child of ["a", "b"]) {
    const open = call("evospec --client opencode session open", child)
    await before(open)
    finish(open, "oc1." + child.repeat(32) + "." + "c".repeat(64))
  }
  async function inspect(overrides = {}, truncated = false) {
    const event = call(prefix + "--json")
    await before(event)
    finish(event, JSON.stringify({ continuity: { revision: 7, delegation: {
      state: "ACTIVE", permissions: ["review"], approval: "auto", authorization: "INTEGRATION_AUTO",
      review_policy: "INDEPENDENT_ADVISOR", grant_reviewer: "INDEPENDENT_SESSION", ...overrides,
    } } }), truncated)
  }
  const decision = (data = {}, child = "a", revision = 7) => call(
    "'" + JSON.stringify({ phase: "preview", action: "review", ...data }) + "' | " +
    prefix + "--revision " + revision + " --data - --json", child)
  const unavailable = /EvoSpec review policy/
  const flag = { advisor: true }
  await assert.rejects(before(decision(flag)), unavailable)
  await inspect()
  assert.equal(hints, 1)
  await assert.rejects(before(decision(flag, "b")), unavailable)
  await before(decision(flag))
  await assert.rejects(before(decision(flag)), unavailable)
  await inspect()
  await assert.rejects(before(decision()), unavailable)
  await inspect()
  await assert.rejects(before(decision(flag, "a", 8)), unavailable)
  await inspect()
  await assert.rejects(before(decision({ ...flag, action: "close" })), unavailable)
  for (const change of [{ decision_transport: "unknown" }, { approval: "manual" }, { state: "REVOKED" }, { review_policy: "unknown" },
    { authorization: "OWNER_SIGNED" }, { review_policy: "INDEPENDENT_SESSION" }]) {
    await inspect(change)
    await assert.rejects(before(decision(flag)), unavailable)
  }
  const beforeInvalid = hints
  await inspect({}, true)
  assert.equal(hints, beforeInvalid)
  await assert.rejects(before(decision(flag)), unavailable)
  const proposal_id = "e".repeat(64)
  const nonce = "a".repeat(32)
  const apply = { ...flag, phase: "apply", proposal_id }
  async function preview(version, truncated = false) {
    await inspect()
    const event = decision(flag)
    await before(event)
    const response = finish(event, JSON.stringify({ continuity: {
      proposal_id, advisor_request: { opencode_sibling: version },
      statement: { reviewer: "INDEPENDENT_ADVISOR", session_id: "cli:opencode:" + nonce },
    } }), truncated)
    assert.ok(!response.includes("oc1."))
    return JSON.parse(response).continuity.olympus_binding
  }
  for (const args of [[undefined], ["olympus-v1", true]]) {
    assert.equal(await preview(...args), undefined)
    await inspect()
    await assert.rejects(before(decision(apply)), unavailable)
  }
  assert.equal(await preview("olympus-v1"), createHash("sha256")
    .update(["olympus-v1", "root", "a", nonce, proposal_id].join(":")).digest("hex"))
  const handoff = (sessionID, id) => ({
    agent: "kael", tool: "subagent", sessionID, codemode: false,
    input: { agent: "vera", prompt: "ANALYSIS_ONLY\nEVOSPEC_REVIEW\n" + id },
  })
  records.set("other", { id: "other", agent: "kael" })
  await assert.rejects(before(handoff("other", proposal_id)), unavailable)
  await assert.rejects(before(handoff("root", "f".repeat(64))), unavailable)
  await assert.rejects(before(handoff("root", "f" + proposal_id)), unavailable)
  const review = handoff("root", proposal_id)
  await before(review)
  assert.match(review.input.prompt, /Native EvoSpec preview/)
  assert.doesNotMatch(review.input.prompt, /olympus_binding|oc1\./)
  assert.equal(JSON.parse(review.input.prompt.split("\n").at(-1)).proposal_id, proposal_id)
  await assert.rejects(before(handoff("root", proposal_id)), unavailable)
  await inspect()
  await assert.rejects(before(decision({ ...apply, proposal_id: "f".repeat(64) })), unavailable)
  await preview("olympus-v1")
  await inspect()
  await before(decision(apply))
  await inspect()
  await assert.rejects(before(decision(apply)), unavailable)
  await preview("olympus-v1")
  await inspect({ review_policy: "INDEPENDENT_SESSION" })
  await assert.rejects(before(decision(apply)), unavailable)
  await inspect({ review_policy: "INDEPENDENT_SESSION" })
  await before(decision())
  const direct = prefix + `--revision 7 --data '{"action":"review","phase":"preview"}' --json`
  await inspect()
  await assert.rejects(before(call(direct)), unavailable)
  const inline = { decision_transport: "inline-json-v1" }
  await inspect(inline)
  await assert.rejects(before(decision(flag)), unavailable)
  await inspect(inline)
  const advisorInline = direct.replace('"phase"', '"advisor":true,"phase"')
  await before(call(advisorInline))
  await assert.rejects(before(call(advisorInline)), unavailable)
  await inspect({ review_policy: "INDEPENDENT_SESSION" })
  await assert.rejects(before(call(direct + "; echo x")), /Invalid EvoSpec/)
  const malformed = prefix + `--revision 7 --data '({"action":"review","phase":"preview"})' --json`
  await assert.rejects(before(call(malformed)), /Invalid EvoSpec/)
  await before(call(direct))
  await assert.rejects(before(call(direct)), unavailable)
})

test("EvoSpec references stay private to one authorized child and launcher", async () => {
  const worker = id => ({ id, agent: "kovan", parentID: "root", metadata: { olympusScopedKovan: id } })
  const records = new Map([["root", { id: "root", agent: "kael" }], ["a", worker("a")], ["b", worker("b")]])
  const hooks = await nativeHooks(records)
  const before = hooks["execute.before"]
  const after = hooks["execute.after"]
  const prefix = "evospec --client opencode "
  const open = prefix + "session open"
  const status = prefix + "--session OLYMPUS_SESSION status --json"
  const delegation = prefix + "--session OLYMPUS_SESSION delegation --json"
  const suffix = "; $code=$LASTEXITCODE; Write-Output $code; exit $code"
  const call = (command, sessionID = "a") => ({
    sessionID, agent: "kovan", id: "tool1", tool: "shell", codemode: false, input: { command },
  })
  const handle = "oc1." + "a".repeat(32) + "." + "b".repeat(64)
  const finish = (event, text, exit = 0) => {
    const result = { content: [{ type: "text", text }], output: { exitCode: exit }, metadata: { exit } }
    after({ ...event, status: "completed", result })
    assert.ok(!JSON.stringify(result.content).includes(handle))
    return result.content[0].text
  }
  async function notice(runtime) {
    const context = { agent: "kovan", sessionID: "a", messages: [], system: [], tools: {} }
    await runtime.context(context)
    return context.system.map(item => item.text).join("\n")
  }
  assert.match(await notice(hooks), /Private EvoSpec binding: available/)
  assert.match(await notice(hooks), /reuse current evidence .*"evospec doctor" without any prefix/)
  const diagnostic = call("evospec doctor")
  await before(diagnostic)
  assert.equal(diagnostic.input.command, "evospec doctor")
  assert.match(await notice(hooks), /Private EvoSpec binding: available/)
  const missing = /EvoSpec session unavailable/
  const invalidFormat = /Invalid EvoSpec command format/
  await assert.rejects(before(call(status)), missing)
  await assert.rejects(before(call(open + suffix)), invalidFormat)
  const explicitDirectory = call(open)
  explicitDirectory.input.workdir = "."
  await assert.rejects(before(explicitDirectory), invalidFormat)
  assert.match(await notice(hooks), /Private EvoSpec binding: available/)
  await assert.rejects(before(call(prefix + "session olympus" + suffix)), invalidFormat)
  await assert.rejects(before(call(prefix + "session olympus --json")), invalidFormat)
  const privateOpen = call(prefix + "session olympus")
  await before(privateOpen)
  assert.equal(privateOpen.input.command, open)
  await assert.rejects(before(call(prefix + "session olympus")), missing)
  assert.match(await notice(hooks), /Private EvoSpec binding: lost/)
  await assert.rejects(before(call(open)))
  await assert.rejects(before(call(status)))
  assert.equal(finish(call(open), handle + "\r\n"), "OLYMPUS_SESSION")
  assert.match(await notice(hooks), /Private EvoSpec binding: bound\. .*available BEFORE .*bound AFTER .*without reopening/)
  assert.match(await notice(hooks), /reuse current evidence .*"evospec doctor" without any prefix/)
  await assert.rejects(before(call(open)))
  for (const command of ["evospec doctor", "evospec doctor --json"]) {
    const plain = call(command)
    await before(plain)
    assert.equal(plain.input.command, command)
    const invalid = call(status.replace("status --json", command.slice("evospec ".length)))
    await assert.rejects(before(invalid))
    assert.ok(!invalid.input.command.includes(handle))
  }
  records.get("a").parentID = "different"
  assert.match(await notice(hooks), /Private EvoSpec binding: lost/)
  await assert.rejects(before(call(status)))
  await assert.rejects(before(call(open)))
  records.get("a").parentID = "root"
  const data = "'{\"reason\":\"CSV\",\"phase\":\"preview\"}' | " + prefix +
    "--session OLYMPUS_SESSION delegation --revision 6 --data - --json"
  for (const command of [delegation, data, status]) {
    const compound = call(command + suffix)
    await assert.rejects(before(compound), error => {
      assert.match(error.message, invalidFormat)
      for (const secret of [handle, "CSV", "LASTEXITCODE", "OLYMPUS_SESSION"]) {
        assert.ok(!error.message.includes(secret))
      }
      return true
    })
    assert.equal(compound.input.command, command + suffix)
    assert.match(await notice(hooks), /Private EvoSpec binding: bound/)
    const event = call(command)
    await before(event)
    assert.equal(event.input.command, command.replace("OLYMPUS_SESSION", handle))
    const result = { content: [{ type: "text", text: "{}" }], output: { exitCode: 0 }, metadata: { exit: 0 } }
    after({ ...event, status: "completed", result })
    assert.equal(result.content.at(-1).text, "Olympus shell exit: 0")
  }
  await assert.rejects(before(call(status, "b")))
  assert.match(await notice(hooks), /Private EvoSpec binding: bound/)
  assert.ok(!JSON.stringify(records.get("a")).includes(handle))
  const restarted = await nativeHooks(records)
  assert.match(await notice(restarted), /Private EvoSpec binding: lost/)
  assert.doesNotMatch(await notice(restarted), /evospec doctor/)
  await assert.rejects(restarted["execute.before"](call(status)), missing)
  await assert.rejects(restarted["execute.before"](call(open)))
  for (const command of [open, "echo " + status, status + "; echo other", status + " --session other"]) {
    await assert.rejects(before(call(command)))
  }
  for (const extra of [{ workdir: "elsewhere" }, { background: true }]) {
    const event = call(status)
    Object.assign(event.input, extra)
    await assert.rejects(before(event))
  }
  const other = call(open + " --json", "b")
  await before(other)
  assert.equal(JSON.parse(finish(other, JSON.stringify({ session: { handle } }))).session.handle, "OLYMPUS_SESSION")
  records.get("root").agent = "atlas"
  await assert.rejects(before(call(status)), /Worker authority/)
  records.get("root").agent = "kael"
  records.get("a").metadata.olympusAnalysisOnly = true
  await assert.rejects(before(call(status)))
  for (const [text, exit] of [[handle, 1], [handle + " extra", 0], ["invalid", 0]]) {
    records.set("b", worker("b"))
    const isolated = await nativeHooks(records)
    const start = call(open, "b")
    await isolated["execute.before"](start)
    const result = { content: [{type: "text", text}], output: {exitCode: exit}, metadata: {exit} }
    isolated["execute.after"]({ ...start, status: "completed", result })
    assert.ok(!JSON.stringify(result.content).includes(handle))
    await assert.rejects(isolated["execute.before"](call(status, "b")))
  }
})
