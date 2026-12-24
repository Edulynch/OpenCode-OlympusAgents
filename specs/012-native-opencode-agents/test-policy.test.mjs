import { strict as assert } from "node:assert"
import { test } from "node:test"
import { detectJob } from "./plugin/testing.ts"

const pipeline = (...script) => JSON.stringify({ coverage: { script } })
const command = "python -I -B ci.py"

test("only configured metrics apply, including a new-code-only rule", () => {
  const job = command + " --new-lines 92"
  assert.deepEqual(detectJob(pipeline(job)), { command: job, thresholds: { "new-lines": 92 } })
  assert.deepEqual(detectJob(pipeline(command + " --branches 85")).thresholds, { branches: 85 })
})

test("ambiguous or unsupported policy cannot authorize a shell command", () => {
  for (const input of [
    "{}",
    pipeline(command),
    pipeline(command + " --lines 101"),
    pipeline(command + " --lines 80 --lines 0"),
    pipeline(command + " --lines 80", "another step"),
    pipeline(command + " --lines 80 && echo extra"),
    pipeline(command + " --lines $MINIMUM"),
    pipeline(command + " --statements 80"),
  ]) assert.throws(() => detectJob(input))
})
