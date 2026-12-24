import assert from "node:assert/strict"
import { readFileSync, readdirSync } from "node:fs"
import { test, mock } from "node:test"
import { quote } from "./quote.mjs"

const read = file => JSON.parse(readFileSync("tests/" + file, "utf8"))
const fixtures = read("fixtures.json")
const inventory = read("mocks.json")
for (const file of readdirSync("tests").filter(name => name.endsWith(".test.json"))) {
  for (const [name, { order, stock, expected }] of Object.entries(read(file))) {
    test(file + "/" + name, () => {
      assert.ok(Object.hasOwn(fixtures, order))
      assert.ok(Object.hasOwn(inventory, stock))
      const lookup = mock.fn(() => inventory[stock])
      const run = () => quote(fixtures[order], lookup)
      if (expected === "invalid") {
        assert.throws(run, { name: "RangeError", message: "units" })
        assert.equal(lookup.mock.callCount(), 0)
      } else {
        assert.strictEqual(run(), expected)
        assert.equal(lookup.mock.callCount(), 1)
      }
    })
  }
}
