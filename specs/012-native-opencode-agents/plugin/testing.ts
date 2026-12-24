// The trusted lab runner executes assertions. The writer supplies data, never executable code.
import { lstatSync, readFileSync } from "node:fs"
import { join } from "node:path"
import { isDeepStrictEqual as equal } from "node:util"

function requireRule(ok, message) {
  if (!ok) throw new Error(message)
}

const protectedPaths = [".gitlab-ci.yml", "ci.py", "package.json", "quote.mjs", "base.mjs", "suite.mjs"]
const writable = /^tests\/(fixtures\.json|mocks\.json|[a-z][a-z0-9_-]*\.test\.json)$/
const key = value => typeof value === "string" && /^[a-z][a-z0-9_-]*$/.test(value)
const integer = value => Number.isSafeInteger(value) && value >= 0
const fields = (obj, names) => obj && equal(Object.keys(obj).sort(), names)

export function detectJob(text) {
  // Accept the JSON subset of GitLab YAML used by this fixture. No eval or arbitrary scripts.
  const pipeline = JSON.parse(text)
  const job = pipeline.coverage
  requireRule(fields(pipeline, ["coverage"]) && fields(job, ["script"]) &&
    Array.isArray(job.script) && job.script.length === 1, "unsupported pipeline")
  const command = job.script[0]
  requireRule(typeof command === "string" &&
    /^python -I -B ci\.py(?: --(?:lines|branches|new-lines) (?:100|[1-9]?[0-9]))+$/.test(command),
    "unknown coverage policy")
  const thresholds = {}
  for (const [, metric, minimum] of command.matchAll(/--([a-z-]+) ([0-9]+)/g)) {
    requireRule(!Object.hasOwn(thresholds, metric), "duplicate metric")
    thresholds[metric] = Number(minimum)
  }
  return { command, thresholds }
}

function validate(path, data, previous) {
  requireRule(data && typeof data === "object" && !Array.isArray(data), "invalid test data")
  for (const [name, value] of Object.entries(previous)) {
    requireRule(Object.hasOwn(data, name) && equal(data[name], value), "existing test data changed")
  }
  requireRule(Object.keys(data).length > Object.keys(previous).length, "no added cases")
  for (const [name, value] of Object.entries(data)) {
    requireRule(key(name), "invalid case name")
    if (path === "tests/fixtures.json") {
      requireRule(fields(value, ["member", "price", "units"]) && integer(value.units) &&
        integer(value.price) && typeof value.member === "boolean", "invalid fixture")
    } else if (path === "tests/mocks.json") {
      requireRule(integer(value), "invalid mock")
    } else {
      requireRule(fields(value, ["expected", "order", "stock"]) && key(value.order) && key(value.stock) &&
        (integer(value.expected) || ["invalid", "backorder"].includes(value.expected)), "missing assertion")
    }
  }
}

export function testing(root) {
  function read(path, optional = false) {
    const file = join(root, path)
    const stat = lstatSync(file, { throwIfNoEntry: false })
    if (optional && !stat) return undefined
    requireRule(stat?.isFile() && stat.nlink === 1, "unsafe test file")
    return readFileSync(file, "utf8")
  }
  const baseline = protectedPaths.map(path => read(path))
  const { command, thresholds } = detectJob(baseline[0])
  function intact() {
    requireRule(lstatSync(join(root, "tests")).isDirectory(), "unsafe tests directory")
    requireRule(protectedPaths.every((path, i) => read(path) === baseline[i]), "protected file drift")
  }
  return {
    before(task, { tool, input }) {
      intact()
      requireRule(task.phase === "testing", "testing already complete")
      if (tool === "shell") {
        requireRule(equal(input, { command }), "unapproved coverage check")
        return
      }
      const { path } = input
      const test = typeof path === "string" && writable.test(path) &&
        !/^tests\/(con|prn|aux|nul|com[0-9]|lpt[0-9])\./.test(path)
      if (tool === "read") {
        requireRule(fields(input, ["path"]) && (test || protectedPaths.includes(path)), "unapproved read")
        read(path)
        return
      }
      requireRule(test && tool === "write" && fields(input, ["content", "path"]), "unapproved test operation")
      requireRule(typeof input.content === "string", "invalid write content")
      const data = JSON.parse(input.content)
      validate(path, data, JSON.parse(read(path, true) ?? "{}"))
      task.change = { path, data }
    },
    after(task, event) {
      intact()
      if (event.tool === "write") {
        const { path, data } = task.change
        requireRule(equal(JSON.parse(read(path)), data), "test write mismatch")
        task.edited.push(path)
        task.coverage = undefined
      }
      if (event.tool !== "shell") return
      const report = read("coverage-result.json", true)
      requireRule(report, "test or coverage run failed")
      const { thresholds: observed, totals, failed } = JSON.parse(report)
      requireRule(equal(observed, thresholds), "coverage policy mismatch")
      const missed = Object.keys(thresholds).filter(metric => {
        const [hits, total] = totals[metric]
        requireRule(integer(hits) && integer(total) && total > 0 && hits <= total, "invalid coverage")
        return 100 * hits < thresholds[metric] * total
      })
      requireRule(equal(missed, failed) && event.result.output?.exitCode === (missed.length ? 1 : 0),
        "inconsistent coverage result")
      task.coverage = { thresholds, totals, failed, pipeline: "not run" }
      if (!missed.length) {
        task.index++
        task.phase = "complete"
      }
    },
  }
}
