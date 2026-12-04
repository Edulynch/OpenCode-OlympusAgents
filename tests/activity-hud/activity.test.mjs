import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { test } from "node:test"
import { activitySnapshot, activeChildren } from "../../olympus/harnesses/opencode/activity.ts"

const root = { id: "root", agent: "kael" }
const child = (id, agent, title = "Inspect repository", parentID = "root") =>
  ({ id, parentID, agent, title })
const status = (running) => (id) => running.includes(id) ? "running" : "idle"

test("H4 root-only and direct children only", () => {
  const sessions = [root, child("a", "orin"), child("nested", "nox", "Validate", "a")]
  assert.deepEqual(activeChildren("a", sessions, status(["nested"])), [])
  assert.deepEqual(activeChildren("root", sessions, status(["nested"])), [])
  assert.deepEqual(activeChildren("missing", sessions, status(["a"])), [])
})

test("H5 running direct children appear and disappear on native status transitions", () => {
  const sessions = [root, child("a", "orin"), child("b", "kovan")]
  assert.deepEqual(activeChildren("root", sessions, status(["a"])).map((row) => row.agent), ["orin"])
  assert.deepEqual(activeChildren("root", sessions, status(["b"])).map((row) => row.agent), ["kovan"])
  assert.deepEqual(activeChildren("root", sessions, status([])), [])
})

test("H5 idle direct child stays visible for its active shell job", () => {
  const sessions = [root, child("a", "nox")]
  const jobs = [{ kind: "shell", sessionID: "a", status: "running" }]
  assert.deepEqual(activeChildren("root", sessions, status([]), jobs).map((row) => row.id), ["a"])
})

test("H5 all v2.4 job kinds use their native ownership anchor", () => {
  const sessions = [root, child("a", "nox")]
  for (const kind of ["shell", "subagent", "image", "video", "codemode"]) {
    const job = kind === "subagent"
      ? { kind, sessionID: "root", childSessionID: "a", status: "running" }
      : { kind, sessionID: "a", status: "running" }
    assert.deepEqual(activeChildren("root", sessions, status([]), [job]).map((row) => row.id), ["a"], kind)
  }
})

test("H5 active subagent jobs belong to a represented direct-child tree, not extra rows", () => {
  const sessions = [root, child("a", "nox"), child("nested", "orin", "Nested work", "a")]
  const jobs = [{ kind: "subagent", sessionID: "root", childSessionID: "nested", status: "running" }]
  assert.deepEqual(activeChildren("root", sessions, status([]), jobs).map((row) => row.id), ["a"])
  assert.deepEqual(activeChildren("root", [root, child("a", "nox")], status([]), jobs), [])
})

test("H5 root-owned, unknown-family, settled, and missing-status jobs do not activate a child", () => {
  const sessions = [root, child("a", "nox")]
  const jobs = [
    { kind: "shell", sessionID: "root", status: "running" },
    { kind: "shell", sessionID: "a", status: "completed" },
    { kind: "automation", sessionID: "a", status: "running" },
    { kind: "image", sessionID: "a" },
  ]
  assert.deepEqual(activeChildren("root", sessions, status([]), jobs), [])
})

test("H5 multiple jobs produce one row per direct child and parent cycles terminate", () => {
  const sessions = [root, child("a", "nox"), child("cycle-a", "orin", "Cycle", "cycle-b"), child("cycle-b", "veyra", "Cycle", "cycle-a")]
  const jobs = [
    { kind: "shell", sessionID: "a", status: "running" },
    { kind: "shell", sessionID: "a", status: "running" },
    { kind: "shell", sessionID: "cycle-a", status: "running" },
  ]
  assert.deepEqual(activeChildren("root", sessions, status([]), jobs).map((row) => row.id), ["a"])
})

test("H6 duplicate sessions remain distinct rows", () => {
  const names = { nox: "Nox — The Tester" }
  const rows = activeChildren("root", [root, child("a", "nox"), child("b", "nox")], status(["a", "b"]), [], names)
  assert.deepEqual(rows.map((row) => row.id), ["a", "b"])
  assert.deepEqual(rows.map((row) => row.agent), [names.nox, names.nox])
})

test("H7 generic and unknown titles are safe; repeated identity prefixes are removed before truncation", () => {
  const names = { nox: "Nox — The Tester", vera: "Vera — The Reviewer" }
  const rows = activeChildren(
    "root",
    [
      root,
      child("a", "unknown-role", "New session"),
      child("b", "nox", `${names.nox} · ${names.nox} · ${"x".repeat(90)}`),
      child("c", "new-role", "A custom task"),
      child("d", "nox", `${names.vera} · Review findings`),
      child("e", "nox", `${names.nox} · `),
      child("f", "nox", names.nox),
      child("g", "new-role", `${names.nox} · Review findings`),
      child("h", "nox", `${names.nox} · ${names.nox} ·`),
    ],
    status(["a", "b", "c", "d", "e", "f", "g", "h"]),
    [],
    names,
  )
  assert.equal(rows[0].title, "Subagent task")
  assert.equal(rows[1].agent, names.nox)
  assert.equal(rows[1].title, `${"x".repeat(61)}…`)
  assert.equal(rows[2].agent, "new-role")
  assert.equal(rows[2].title, "A custom task")
  assert.equal(rows[3].title, `${names.vera} · Review findings`)
  assert.equal(rows[4].title, "Subagent task")
  assert.equal(rows[5].title, "Subagent task")
  assert.equal(rows[6].title, `${names.nox} · Review findings`)
  assert.equal(rows[7].title, "Subagent task")
})

test("H8 slot is passive and only reads native state", () => {
  const view = readFileSync(new URL("../../olympus/harnesses/opencode/tui.tsx", import.meta.url), "utf8")
  assert.match(view, /append: "session\.composer\.top"/)
  assert.match(view, /context\.data\.session\.list\(\)/)
  assert.match(view, /context\.data\.session\.status\(id\)/)
  assert.match(view, /job\?\.list\(sessionID\)/)
  assert.doesNotMatch(view, /job\.(?:sync|invalidate)\(/)
  assert.doesNotMatch(view, /\b(?:onMouse\w*|onKey\w*|keymap|navigate|interrupt|cancel|setInterval|setTimeout|client\.)\b/)
  assert.match(view, /visibleRows/)
  assert.match(view, /active direct children/)
  assert.match(view, /activity\(\)\.active > activity\(\)\.visibleRows\.length/)
  assert.match(view, /Showing \{activity\(\)\.visibleRows\.length\} of \{activity\(\)\.active\}/)
  assert.match(view, /direct child sessions seen · peak/)
})

test("H9 observed, active, peak, and up-to-eight visible rows follow root-local transitions", () => {
  const sessions = [root, ...Array.from({ length: 9 }, (_, index) => child(String.fromCharCode(97 + index), "nox"))]
  let state
  let peak = 0
  for (const count of [0, 1, 4, 7, 8, 9, 2, 0]) {
    const activeIDs = new Set(sessions.slice(1, count + 1).map((session) => session.id))
    const snapshot = activitySnapshot(
      "root",
      sessions,
      (id) => activeIDs.has(id) ? "running" : "completed",
      [],
      state,
    )
    peak = Math.max(peak, count)
    assert.deepEqual(
      [snapshot.observed, snapshot.active, snapshot.peak, snapshot.visibleRows.length],
      [9, count, peak, Math.min(count, 8)],
    )
    assert.deepEqual(
      snapshot.visibleRows.map((row) => row.id),
      sessions.slice(1, Math.min(count, 8) + 1).map((session) => session.id),
    )
    state = snapshot.state
  }
  const resumed = activitySnapshot(
    "root", [...sessions, child("j", "nox")], status(["j"]), [], state,
  )
  assert.deepEqual(
    [resumed.observed, resumed.active, resumed.peak, resumed.visibleRows.length],
    [10, 1, 9, 1],
  )
  assert.deepEqual(resumed.visibleRows.map((row) => row.id), ["j"])
})
