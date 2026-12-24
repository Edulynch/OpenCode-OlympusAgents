import assert from "node:assert/strict"
import { test } from "node:test"
import { mkdtempSync, writeFileSync, rmSync } from "node:fs"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { after } from "node:test"
import plugin from "../../olympus/harnesses/opencode/native/index.ts"

const directory = mkdtempSync(join(tmpdir(), "native-reports-"))
after(() => rmSync(directory, { recursive: true }))
const prompts = join(directory, "prompts.json")
writeFileSync(prompts, "{}")

async function fixture() {
  const hooks = {}
  const hook = (name, fn) => { hooks[name] = fn }
  await plugin.setup({
    options: { prompts },
    tool: { hook }, session: { hook }, agent: { transform() {} },
  })
  const after = hooks["execute.after"]
  function dispatch() {
    after({ agent: "kael", tool: "subagent", sessionID: "root", input: { agent: "kovan" },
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
  return { dispatch, shell, notice, deliver }
}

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
