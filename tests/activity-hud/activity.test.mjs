import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { test } from "node:test"
import {
  activitySnapshot,
  activeChildren,
  createActivityObserver,
  emptyInboxBoundaryState,
  isOlympusRootSession,
  markActivityViewLocal,
  observeInboxEvent,
  subscribeActivityBoundary,
} from "../../olympus/harnesses/opencode/activity.ts"

const root = { id: "root", agent: "kael" }
const child = (id, agent, title = "Inspect repository", parentID = "root") =>
  ({ id, parentID, agent, title })
const status = (running) => (id) => running.includes(id) ? "running" : "idle"
const inboxEvent = (type, sessionID, inboxID, seq, itemType) => ({
  type,
  data: { sessionID, inboxID, ...(itemType === undefined ? {} : { item: { type: itemType } }) },
  durable: { aggregateID: sessionID, seq, version: 1 },
})

test("H4 root-only and direct children only", () => {
  const sessions = [root, child("a", "orin"), child("nested", "talos", "Validate", "a")]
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
  const sessions = [root, child("a", "talos")]
  const jobs = [{ kind: "shell", sessionID: "a", status: "running" }]
  assert.deepEqual(activeChildren("root", sessions, status([]), jobs).map((row) => row.id), ["a"])
})

test("H5 all v2.4 job kinds use their native ownership anchor", () => {
  const sessions = [root, child("a", "talos")]
  for (const kind of ["shell", "subagent", "image", "video", "codemode"]) {
    const job = kind === "subagent"
      ? { kind, sessionID: "root", childSessionID: "a", status: "running" }
      : { kind, sessionID: "a", status: "running" }
    assert.deepEqual(activeChildren("root", sessions, status([]), [job]).map((row) => row.id), ["a"], kind)
  }
})

test("H5 active subagent jobs belong to a represented direct-child tree, not extra rows", () => {
  const sessions = [root, child("a", "talos"), child("nested", "orin", "Nested work", "a")]
  const jobs = [{ kind: "subagent", sessionID: "root", childSessionID: "nested", status: "running" }]
  assert.deepEqual(activeChildren("root", sessions, status([]), jobs).map((row) => row.id), ["a"])
  assert.deepEqual(activeChildren("root", [root, child("a", "talos")], status([]), jobs), [])
})

test("H5 root-owned, unknown-family, settled, and missing-status jobs do not activate a child", () => {
  const sessions = [root, child("a", "talos")]
  const jobs = [
    { kind: "shell", sessionID: "root", status: "running" },
    { kind: "shell", sessionID: "a", status: "completed" },
    { kind: "automation", sessionID: "a", status: "running" },
    { kind: "image", sessionID: "a" },
  ]
  assert.deepEqual(activeChildren("root", sessions, status([]), jobs), [])
})

test("H5 multiple jobs produce one row per direct child and parent cycles terminate", () => {
  const sessions = [root, child("a", "talos"), child("cycle-a", "orin", "Cycle", "cycle-b"), child("cycle-b", "veyra", "Cycle", "cycle-a")]
  const jobs = [
    { kind: "shell", sessionID: "a", status: "running" },
    { kind: "shell", sessionID: "a", status: "running" },
    { kind: "shell", sessionID: "cycle-a", status: "running" },
  ]
  assert.deepEqual(activeChildren("root", sessions, status([]), jobs).map((row) => row.id), ["a"])
})

test("H6 duplicate sessions remain distinct rows", () => {
  const names = { talos: "Talos — The Sentinel" }
  const rows = activeChildren("root", [root, child("a", "talos"), child("b", "talos")], status(["a", "b"]), [], names)
  assert.deepEqual(rows.map((row) => row.id), ["a", "b"])
  assert.deepEqual(rows.map((row) => row.agent), [names.talos, names.talos])
})

test("HUD removes only the current child's exact identity followed by a title delimiter", () => {
  const names = { kovan: "Kovan — The Developer", veyra: "Veyra — The Explorer", vera: "Vera — The Reviewer" }
  const fixtures = [
    ["kovan", `${names.kovan}: establish baseline`, "establish baseline"],
    ["veyra", `${names.veyra}: ${names.veyra} · Inspect docs`, "Inspect docs"],
    ["vera", `${names.vera} · ${names.vera}: Review changes`, "Review changes"],
    ["kovan", `${names.kovan}:`, "Subagent task"],
    ["kovan", `${names.vera}: Review changes`, `${names.vera}: Review changes`],
    ["kovan", `${names.kovan} investigates`, `${names.kovan} investigates`],
    ["unknown-role", `${names.kovan}: establish baseline`, `${names.kovan}: establish baseline`],
    ["kovan", `Inspect ${names.kovan}: context`, `Inspect ${names.kovan}: context`],
    ["kovan", `${names.kovan}: ${"x".repeat(90)}`, `${"x".repeat(61)}…`],
  ]
  const sessions = [root, ...fixtures.map(([agent, title], index) => child(String(index), agent, title))]
  const rows = activeChildren("root", sessions, status(fixtures.map((_, index) => String(index))), [], names)
  assert.deepEqual(rows.map(row => row.title), fixtures.map(([, , expected]) => expected))
})

test("H7 generic and unknown titles are safe; repeated identity prefixes are removed before truncation", () => {
  const names = { talos: "Talos — The Sentinel", vera: "Vera — The Reviewer" }
  const rows = activeChildren(
    "root",
    [
      root,
      child("a", "unknown-role", "New session"),
      child("b", "talos", `${names.talos} · ${names.talos} · ${"x".repeat(90)}`),
      child("c", "new-role", "A custom task"),
      child("d", "talos", `${names.vera} · Review findings`),
      child("e", "talos", `${names.talos} · `),
      child("f", "talos", names.talos),
      child("g", "new-role", `${names.talos} · Review findings`),
      child("h", "talos", `${names.talos} · ${names.talos} ·`),
    ],
    status(["a", "b", "c", "d", "e", "f", "g", "h"]),
    [],
    names,
  )
  assert.equal(rows[0].title, "Subagent task")
  assert.equal(rows[1].agent, names.talos)
  assert.equal(rows[1].title, `${"x".repeat(61)}…`)
  assert.equal(rows[2].agent, "new-role")
  assert.equal(rows[2].title, "A custom task")
  assert.equal(rows[3].title, `${names.vera} · Review findings`)
  assert.equal(rows[4].title, "Subagent task")
  assert.equal(rows[5].title, "Subagent task")
  assert.equal(rows[6].title, `${names.talos} · Review findings`)
  assert.equal(rows[7].title, "Subagent task")
})

test("H8 slot is passive and only reads native state", () => {
  const view = readFileSync(new URL("../../olympus/harnesses/opencode/tui.tsx", import.meta.url), "utf8")
  const observer = readFileSync(new URL("../../olympus/harnesses/opencode/activity.ts", import.meta.url), "utf8")
  assert.match(view, /append: "session\.composer\.top"/)
  assert.match(observer, /source\.session\.list\(\)/)
  assert.match(observer, /source\.session\.status\(id\)/)
  assert.match(observer, /job\?\.list\(sessionID\)/)
  assert.match(view, /createActivityObserver\(/)
  assert.match(view, /context\.data as unknown as ActivityObservationSource/)
  assert.match(view, /onCleanup\(observer\.dispose\)/)
  assert.match(view, /createEffect\(\(\) => \{ currentView\(\)\?\.activity\(\) \}\)/)
  assert.doesNotMatch(view.split('append: "session.composer.top"')[1], /createActivityObserver\(|subscribeActivityBoundary\(|onCleanup\(/)
  assert.match(view, /boundaryRevision\(\)/)
  assert.doesNotMatch(view, /job\.(?:sync|invalidate)\(/)
  assert.doesNotMatch(view, /context\.data\.session\.root\(/)
  assert.doesNotMatch(view, /context\.data\.(?:pending|message)\.|context\.data\.session\.(?:pending|message)\./)
  assert.doesNotMatch(view, /\b(?:onMouse\w*|onKey\w*|keymap|navigate|interrupt|cancel|setInterval|setTimeout|client\.)\b/)
  assert.match(view, /visibleRows/)
  assert.match(view, /⚡ Olympus · Active \{activity\(\)\.active\} · \{activity\(\)\.state\.attribution === "trusted" \? "Turn" : "View"\} \{activity\(\)\.observed\} · Peak \{activity\(\)\.peak\}/)
  assert.match(view, /<Show when=\{activity\(\)\.observed > 0\}>/)
  assert.match(view, /render\(input\)[^]*?const activity = createMemo\(\(\) => \{[^]*?const sessionID = input\.sessionID/)
  assert.match(view, /activity\(\)\.active > activity\(\)\.visibleRows\.length/)
  assert.match(view, /activity\(\)\.active - activity\(\)\.visibleRows\.length/)
  assert.doesNotMatch(view, /active direct children|direct child sessions observed|view-local, input boundary unknown|since last observed delivered user input/)
  assert.match(view, /● \{child\.agent\} · \{child\.title\}/)
})

test("OA350 a batch retains the direct execution and job peak even without an intermediate render", () => {
  let listener
  let running = []
  let jobs = []
  let changes = 0
  const sessions = [root, child("a", "kovan"), child("b", "kovan"), child("other", "vera", "Check", "elsewhere")]
  const observer = createActivityObserver("root", {
    session: { list: () => sessions, status: (id) => status(running)(id) },
    job: { list: () => jobs },
    listen(callback) { listener = callback },
  }, () => { changes++ })
  const emit = (details) => listener({ details })
  const counts = () => {
    const { active, observed, peak } = observer.snapshot()
    return [active, observed, peak]
  }
  emit(inboxEvent("session.inbox.enqueued", "root", "start", 1, "user"))
  emit(inboxEvent("session.inbox.delivered", "root", "start", 2))
  assert.deepEqual(counts(), [0, 0, 0])
  const before = changes
  emit({ type: "session.execution.started", data: { sessionID: "other" } })
  assert.equal(changes, before)
  running = ["a"]
  emit({ type: "session.execution.started", data: { sessionID: "a" } })
  const job = { kind: "subagent", sessionID: "root", childSessionID: "b", status: "running" }
  jobs = [job]
  emit({ type: "experimental.job.updated", data: { info: job } })
  running = []
  emit({ type: "session.execution.succeeded", data: { sessionID: "a" } })
  jobs = []
  emit({ type: "experimental.job.updated", data: { info: { ...job, status: "completed" } } })
  assert.deepEqual(counts(), [0, 2, 2])
  assert.equal(observer.snapshot().state.attribution, "trusted")
  emit(inboxEvent("session.inbox.enqueued", "root", "next", 3, "user"))
  emit(inboxEvent("session.inbox.delivered", "root", "next", 4))
  assert.deepEqual(counts(), [0, 0, 0])
  observer.dispose()
})

test("OA350 switching away and back within a batch drops both peak and pending delivery", () => {
  let listener
  let agent = "kael"
  let running = ["a"]
  const observer = createActivityObserver("root", {
    session: { list: () => [{ ...root, agent }, child("a", "kovan")], status: (id) => status(running)(id) },
    listen(callback) { listener = callback },
  }, () => {})
  const emit = (details) => listener({ details })
  assert.equal(observer.snapshot().peak, 1)
  emit(inboxEvent("session.inbox.enqueued", "root", "old", 1, "user"))
  running = []
  for (agent of ["build", "plan", "kael"]) {
    emit({ type: "session.agent.selected", data: { sessionID: "root", agent } })
  }
  emit(inboxEvent("session.inbox.delivered", "root", "old", 5))
  const view = observer.snapshot()
  assert.equal(view.observed, 0)
  assert.equal(view.peak, 0)
  assert.notEqual(view.state.attribution, "trusted")
  observer.dispose()
})

test("OA268 wired listener handles gaps and fresh input, falls back when unavailable, and disposes", () => {
  const sessions = [root, child("carry", "orin"), child("completed", "talos")]
  const sourceFor = (listen) => ({
    session: { list: () => sessions },
    ...(listen === undefined ? {} : { listen }),
  })

  for (const source of [sourceFor(undefined), sourceFor(null), sourceFor(1)]) {
    let state = activitySnapshot("root", sessions, status(["carry"])).state
    const initialState = state
    let changes = 0
    const dispose = subscribeActivityBoundary(
      "root",
      source,
      () => state,
      (currentSessions, delivered) =>
        activitySnapshot("root", currentSessions, status(["carry"]), [], state, delivered),
      (next) => { state = next },
      () => { changes++ },
    )
    assert.equal(state, initialState, "unavailable listener leaves the view-local snapshot alone")
    assert.equal(changes, 0)
    dispose()
    assert.equal(state, initialState)
  }

  let listener
  let unsubscribeCalls = 0
  let changes = 0
  let state = activitySnapshot("root", sessions, status(["carry"])).state
  const source = {
    session: { list: () => sessions },
    listen(callback) {
      listener = callback
      return () => { unsubscribeCalls++ }
    },
  }
  const dispose = subscribeActivityBoundary(
    "root",
    source,
    () => state,
    (currentSessions, delivered) =>
      activitySnapshot("root", currentSessions, status(["carry"]), [], state, delivered),
    (next) => { state = next },
    () => { changes++ },
  )

  listener({ details: { type: "server.connected" } })
  assert.equal(state.attribution, "view-local")
  assert.deepEqual([...state.observedChildren], ["carry", "completed"])
  assert.equal(state.peakActive, 1)

  listener({ details: inboxEvent("session.inbox.enqueued", "root", "before-gap", 1, "user") })
  listener({ details: { type: "server.connected" } })
  listener({ details: inboxEvent("session.inbox.delivered", "root", "before-gap", 2) })
  assert.equal(state.attribution, "view-local", "pre-gap enqueue cannot restore trusted attribution")

  listener({ details: inboxEvent("session.inbox.enqueued", "root", "after-gap", 3, "user") })
  listener({ details: inboxEvent("session.inbox.delivered", "root", "after-gap", 4) })
  assert.equal(state.attribution, "trusted")
  assert.deepEqual([...state.observedChildren], ["carry"])
  const finalState = state
  const finalChanges = changes

  dispose()
  dispose()
  assert.equal(unsubscribeCalls, 1)
  listener({ details: { type: "server.connected" } })
  listener({ details: inboxEvent("session.inbox.enqueued", "root", "after-dispose", 5, "user") })
  listener({ details: inboxEvent("session.inbox.delivered", "root", "after-dispose", 6) })
  assert.equal(state, finalState, "disposed callback cannot mutate the view")
  assert.equal(changes, finalChanges)
})

test("H9 observed, active, peak, and up-to-eight visible rows follow root-local transitions", () => {
  const sessions = [root, ...Array.from({ length: 9 }, (_, index) => child(String.fromCharCode(97 + index), "talos"))]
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
    assert.equal(snapshot.active - snapshot.visibleRows.length, Math.max(0, count - 8))
    assert.deepEqual(
      snapshot.visibleRows.map((row) => row.id),
      sessions.slice(1, Math.min(count, 8) + 1).map((session) => session.id),
    )
    state = snapshot.state
  }
  const resumed = activitySnapshot(
    "root", [...sessions, child("j", "talos")], status(["j"]), [], state,
  )
  assert.deepEqual(
    [resumed.observed, resumed.active, resumed.peak, resumed.visibleRows.length],
    [10, 1, 9, 1],
  )
  assert.deepEqual(resumed.visibleRows.map((row) => row.id), ["j"])
})

test("OA268 direct, queued, and steered user admissions need a fresh matching delivery", () => {
  for (const path of ["direct", "queued", "steered"]) {
    let state = emptyInboxBoundaryState()
    const enqueued = observeInboxEvent(
      state,
      "root",
      inboxEvent("session.inbox.enqueued", "root", `${path}-input`, 10, "user"),
    )
    assert.equal(enqueued.deliveredUserInput, false, path)
    state = enqueued.state
    const delivered = observeInboxEvent(
      state,
      "root",
      inboxEvent("session.inbox.delivered", "root", `${path}-input`, 11),
    )
    assert.equal(delivered.deliveredUserInput, true, path)
  }
})

test("OA268 batch deliveries are processed individually in native sequence order", () => {
  let state = emptyInboxBoundaryState()
  for (const [id, seq] of [["batch-a", 1], ["batch-b", 2]]) {
    state = observeInboxEvent(
      state, "root", inboxEvent("session.inbox.enqueued", "root", id, seq, "user"),
    ).state
  }
  const first = observeInboxEvent(
    state, "root", inboxEvent("session.inbox.delivered", "root", "batch-a", 3),
  )
  assert.equal(first.deliveredUserInput, true)
  const second = observeInboxEvent(
    first.state, "root", inboxEvent("session.inbox.delivered", "root", "batch-b", 4),
  )
  assert.equal(second.deliveredUserInput, true)
})

test("OA268 server.connected invalidates pre-gap correlation; a fresh post-gap pair restores attribution", () => {
  let state = observeInboxEvent(
    emptyInboxBoundaryState(),
    "root",
    inboxEvent("session.inbox.enqueued", "root", "before-gap", 10, "user"),
  ).state
  const gap = observeInboxEvent(state, "root", { type: "server.connected" })
  assert.equal(gap.connectionGap, true)
  assert.equal(gap.state.lastSequence, 10)
  assert.equal(gap.state.pendingInbox.size, 0)

  const preGapDelivery = observeInboxEvent(
    gap.state, "root", inboxEvent("session.inbox.delivered", "root", "before-gap", 11),
  )
  assert.equal(preGapDelivery.deliveredUserInput, false, "pre-gap enqueue cannot match after reconnect")
  assert.equal(preGapDelivery.state.pendingInbox.size, 0)

  state = observeInboxEvent(
    preGapDelivery.state, "root", inboxEvent("session.inbox.enqueued", "root", "after-gap", 12, "user"),
  ).state
  const postGapDelivery = observeInboxEvent(
    state, "root", inboxEvent("session.inbox.delivered", "root", "after-gap", 13),
  )
  assert.equal(postGapDelivery.deliveredUserInput, true)
})

test("OA268 synthetic, compaction, move, delivery changes, and execution do not prove user delivery", () => {
  for (const itemType of ["synthetic", "compaction", "move"]) {
    let state = observeInboxEvent(
      emptyInboxBoundaryState(),
      "root",
      inboxEvent("session.inbox.enqueued", "root", itemType, 1, itemType),
    ).state
    const delivered = observeInboxEvent(
      state, "root", inboxEvent("session.inbox.delivered", "root", itemType, 2),
    )
    assert.equal(delivered.deliveredUserInput, false, itemType)
  }

  let state = emptyInboxBoundaryState()
  for (const event of [
    { type: "session.execution.started", data: { sessionID: "root" }, durable: { aggregateID: "root", seq: 1 } },
    { type: "session.inbox.delivery.changed", data: { sessionID: "root", inboxID: "pending", delivery: "steer" }, durable: { aggregateID: "root", seq: 2 } },
    { type: "session.message.updated", data: { sessionID: "root" }, durable: { aggregateID: "root", seq: 3 } },
    { type: "session.message.part.updated", data: { sessionID: "root" }, durable: { aggregateID: "root", seq: 4 } },
  ]) {
    const result = observeInboxEvent(state, "root", event)
    assert.equal(result.deliveredUserInput, false)
    state = result.state
  }
})

test("OA268 missing, unrelated, duplicate, stale, and reordered evidence cannot prove a boundary", () => {
  let state = emptyInboxBoundaryState()
  const wrongAggregate = observeInboxEvent(
    state,
    "root",
    { ...inboxEvent("session.inbox.enqueued", "root", "wrong-root", 1, "user"),
      durable: { aggregateID: "other-root", seq: 1 } },
  )
  assert.equal(wrongAggregate.state, state)
  assert.equal(wrongAggregate.deliveredUserInput, false)

  state = observeInboxEvent(
    state, "root", inboxEvent("session.inbox.enqueued", "root", "stale", 4, "user"),
  ).state
  state = observeInboxEvent(
    state, "root", { type: "session.execution.started", durable: { aggregateID: "root", seq: 6 } },
  ).state
  const reordered = observeInboxEvent(
    state, "root", inboxEvent("session.inbox.delivered", "root", "stale", 5),
  )
  assert.equal(reordered.deliveredUserInput, false)
  state = reordered.state
  assert.equal(observeInboxEvent(
    state, "root", inboxEvent("session.inbox.delivered", "root", "stale", 7),
  ).deliveredUserInput, false)

  state = emptyInboxBoundaryState()
  state = observeInboxEvent(
    state, "root", inboxEvent("session.inbox.enqueued", "root", "duplicate", 1, "user"),
  ).state
  state = observeInboxEvent(
    state, "root", inboxEvent("session.inbox.enqueued", "root", "duplicate", 1, "user"),
  ).state
  const delivered = observeInboxEvent(
    state, "root", inboxEvent("session.inbox.delivered", "root", "duplicate", 3),
  )
  assert.equal(delivered.deliveredUserInput, true)
  assert.equal(observeInboxEvent(
    delivered.state, "root", inboxEvent("session.inbox.delivered", "root", "duplicate", 3),
  ).deliveredUserInput, false)

  state = emptyInboxBoundaryState()
  state = observeInboxEvent(
    state, "root", inboxEvent("session.inbox.enqueued", "root", "invalid-seq", Number.MAX_SAFE_INTEGER + 1, "user"),
  ).state
  assert.equal(observeInboxEvent(
    state, "root", inboxEvent("session.inbox.delivered", "root", "invalid-seq", 1),
  ).deliveredUserInput, false)
})

test("OA268 conflicting inbox identity invalidates its pending user match", () => {
  let state = observeInboxEvent(
    emptyInboxBoundaryState(),
    "root",
    inboxEvent("session.inbox.enqueued", "root", "conflict", 1, "user"),
  ).state
  const conflict = observeInboxEvent(
    state, "root", inboxEvent("session.inbox.enqueued", "root", "conflict", 2, "user"),
  )
  assert.equal(conflict.deliveredUserInput, false)
  assert.equal(conflict.state.pendingInbox.size, 1)
  assert.equal(conflict.state.pendingInbox.get(JSON.stringify(["root", "conflict"])).invalid, true)

  const delivery = observeInboxEvent(
    conflict.state, "root", inboxEvent("session.inbox.delivered", "root", "conflict", 3),
  )
  assert.equal(delivery.deliveredUserInput, false)
  const reenqueue = observeInboxEvent(
    delivery.state, "root", inboxEvent("session.inbox.enqueued", "root", "conflict", 4, "user"),
  )
  assert.equal(observeInboxEvent(
    reenqueue.state, "root", inboxEvent("session.inbox.delivered", "root", "conflict", 5),
  ).deliveredUserInput, true)
})

test("OA268 same-sequence contradictory enqueue poisons only the unresolved identity", () => {
  let state = emptyInboxBoundaryState()
  state = observeInboxEvent(
    state,
    "root",
    inboxEvent("session.inbox.enqueued", "root", "same-sequence", 1, "user"),
  ).state
  const contradiction = observeInboxEvent(
    state, "root", inboxEvent("session.inbox.enqueued", "root", "same-sequence", 1, "synthetic"),
  )
  assert.equal(contradiction.deliveredUserInput, false)
  assert.equal(contradiction.state.pendingInbox.get(JSON.stringify(["root", "same-sequence"])).invalid, true)
  const terminal = observeInboxEvent(
    contradiction.state, "root", inboxEvent("session.inbox.delivered", "root", "same-sequence", 2),
  )
  assert.equal(terminal.deliveredUserInput, false)
  assert.equal(terminal.state.pendingInbox.size, 0)
})

test("OA268 terminal inbox evidence is reclaimed; repeated identity reuse and post-gap recovery stay bounded", () => {
  let state = emptyInboxBoundaryState()
  let sequence = 1
  for (let turn = 0; turn < 512; turn++) {
    const id = `turn-${turn}`
    const enqueued = observeInboxEvent(
      state, "root", inboxEvent("session.inbox.enqueued", "root", id, sequence++, "user"),
    )
    assert.equal(enqueued.deliveredUserInput, false)
    assert.equal(enqueued.state.pendingInbox.size, 1)
    const delivered = observeInboxEvent(
      enqueued.state, "root", inboxEvent("session.inbox.delivered", "root", id, sequence++),
    )
    assert.equal(delivered.deliveredUserInput, true)
    state = delivered.state
    assert.equal(state.pendingInbox.size, 0, `completed turn ${turn} leaves no terminal history`)
  }
  assert.equal(state.lastSequence, 1024)
  assert.equal(Object.hasOwn(state, "inboxObservations"), false)

  state = observeInboxEvent(state, "root", { type: "server.connected" }).state
  const afterGap = observeInboxEvent(
    state, "root", inboxEvent("session.inbox.enqueued", "root", "turn-0", sequence++, "user"),
  )
  const restored = observeInboxEvent(
    afterGap.state, "root", inboxEvent("session.inbox.delivered", "root", "turn-0", sequence++),
  )
  assert.equal(restored.deliveredUserInput, true)
  assert.equal(restored.state.pendingInbox.size, 0)
})

test("OA268 stale terminal replay cannot capture a newer reused identity", () => {
  let state = observeInboxEvent(
    emptyInboxBoundaryState(), "root", inboxEvent("session.inbox.enqueued", "root", "replay", 1, "user"),
  ).state
  const firstDelivery = observeInboxEvent(
    state, "root", inboxEvent("session.inbox.delivered", "root", "replay", 2),
  )
  assert.equal(firstDelivery.deliveredUserInput, true)

  state = observeInboxEvent(
    firstDelivery.state, "root", inboxEvent("session.inbox.enqueued", "root", "replay", 3, "user"),
  ).state
  const oldReplay = observeInboxEvent(
    state, "root", inboxEvent("session.inbox.delivered", "root", "replay", 2),
  )
  assert.equal(oldReplay.deliveredUserInput, false)
  assert.equal(oldReplay.state.pendingInbox.get(JSON.stringify(["root", "replay"])).invalid, true)
  const invalidatedDelivery = observeInboxEvent(
    oldReplay.state, "root", inboxEvent("session.inbox.delivered", "root", "replay", 4),
  )
  assert.equal(invalidatedDelivery.deliveredUserInput, false)
  assert.equal(invalidatedDelivery.state.pendingInbox.size, 0)

  const freshEnqueue = observeInboxEvent(
    invalidatedDelivery.state, "root", inboxEvent("session.inbox.enqueued", "root", "replay", 5, "user"),
  )
  assert.equal(observeInboxEvent(
    freshEnqueue.state, "root", inboxEvent("session.inbox.delivered", "root", "replay", 6),
  ).deliveredUserInput, true)
})

test("OA268 cancellation invalidates pending evidence and permits a later fresh reuse", () => {
  let state = emptyInboxBoundaryState()
  state = observeInboxEvent(
    state, "root", inboxEvent("session.inbox.enqueued", "root", "cancelled", 2, "user"),
  ).state
  state = observeInboxEvent(
    state, "root", inboxEvent("session.inbox.cancelled", "root", "cancelled", 1),
  ).state
  assert.equal(observeInboxEvent(
    state, "root", inboxEvent("session.inbox.delivered", "root", "cancelled", 3),
  ).deliveredUserInput, false)

  state = emptyInboxBoundaryState()
  state = observeInboxEvent(
    state, "root", inboxEvent("session.inbox.cancelled", "root", "cancel-first", 1),
  ).state
  const reenqueued = observeInboxEvent(
    state, "root", inboxEvent("session.inbox.enqueued", "root", "cancel-first", 2, "user"),
  )
  assert.equal(observeInboxEvent(
    reenqueued.state, "root", inboxEvent("session.inbox.delivered", "root", "cancel-first", 3),
  ).deliveredUserInput, true)
})

test("OA268 a verified delivery resets to active carry-over and excludes inactive history", () => {
  const sessions = [root, child("carry", "orin"), child("old", "talos")]
  const initial = activitySnapshot("root", sessions, status(["carry"]))
  assert.deepEqual([initial.observed, initial.active, initial.peak], [2, 1, 1])
  assert.equal(initial.state.attribution, "initial")

  let inboxState = observeInboxEvent(
    emptyInboxBoundaryState(),
    "root",
    inboxEvent("session.inbox.enqueued", "root", "user-input", 1, "user"),
  ).state
  const pending = activitySnapshot("root", sessions, status([]), [], initial.state)
  assert.deepEqual([pending.observed, pending.active, pending.peak], [2, 0, 1])
  const delivered = observeInboxEvent(
    inboxState,
    "root",
    inboxEvent("session.inbox.delivered", "root", "user-input", 2),
  )
  assert.equal(delivered.deliveredUserInput, true)
  const boundary = activitySnapshot("root", sessions, status(["carry"]), [], pending.state, true)
  assert.deepEqual([boundary.observed, boundary.active, boundary.peak], [1, 1, 1])
  assert.deepEqual([...boundary.state.observedChildren], ["carry"])
  assert.deepEqual(boundary.visibleRows.map((row) => row.id), ["carry"])
  assert.equal(boundary.state.attribution, "trusted")
  assert.deepEqual([initial.observed, initial.peak], [2, 1], "completed-window state remains immutable")

  const lateHistory = activitySnapshot(
    "root", [...sessions, child("loaded-late", "talos")], status(["carry"]), [], boundary.state,
  )
  assert.deepEqual([lateHistory.observed, lateHistory.peak], [1, 1])
  const activeAgain = activitySnapshot(
    "root", [...sessions, child("loaded-late", "talos")], status(["carry", "old"]), [], lateHistory.state,
  )
  assert.deepEqual([activeAgain.observed, activeAgain.active, activeAgain.peak], [2, 2, 2])
  const zeroWindow = activitySnapshot("root", sessions, status([]), [], activeAgain.state, true)
  assert.deepEqual([zeroWindow.observed, zeroWindow.active, zeroWindow.peak], [0, 0, 0])
  assert.equal(zeroWindow.state.attribution, "trusted")
  const reusedID = activitySnapshot("root", sessions, status(["old"]), [], zeroWindow.state)
  assert.deepEqual([reusedID.observed, reusedID.active, reusedID.peak], [1, 1, 1])
})

test("OA268 reconnect downgrade preserves counts and excludes newly loaded inactive history", () => {
  const beforeGap = activitySnapshot(
    "root",
    [root, child("carry", "orin"), child("completed", "talos")],
    status(["carry"]),
    [],
    { observedChildren: new Set(["carry", "completed"]), peakActive: 7, attribution: "trusted" },
  )
  const downgraded = markActivityViewLocal(beforeGap.state)
  assert.equal(downgraded.attribution, "view-local")
  assert.deepEqual([...downgraded.observedChildren], ["carry", "completed"])
  assert.equal(downgraded.peakActive, 7)

  const afterGap = activitySnapshot(
    "root",
    [root, child("carry", "orin"), child("loaded-after-gap", "talos")],
    status(["carry"]),
    [],
    downgraded,
  )
  assert.deepEqual([afterGap.observed, afterGap.active, afterGap.peak], [2, 1, 7])
  assert.deepEqual([...afterGap.state.observedChildren], ["carry", "completed"])
  assert.equal(afterGap.state.attribution, "view-local")

  const activeAgain = activitySnapshot(
    "root",
    [root, child("carry", "orin"), child("loaded-after-gap", "talos")],
    status(["carry", "loaded-after-gap"]),
    [],
    afterGap.state,
  )
  assert.deepEqual([activeAgain.observed, activeAgain.active, activeAgain.peak], [3, 2, 7])
})

test("OA268 temporary root absence hides the HUD without erasing the completed peak", () => {
  const sessions = [root, child("a", "kovan"), child("b", "vera")]
  const before = activitySnapshot("root", sessions, status(["a"]))
  assert.deepEqual([before.active, before.observed, before.peak], [1, 2, 1])

  const missing = activitySnapshot("root", sessions.slice(1), status([]), [], before.state)
  assert.deepEqual([missing.active, missing.observed, missing.peak], [0, 0, 0])
  assert.deepEqual(missing.visibleRows, [])
  assert.equal(missing.state.attribution, "view-local")
  assert.equal(missing.state.peakActive, 1)

  const complete = activitySnapshot("root", sessions, status([]), [], missing.state)
  assert.deepEqual([complete.active, complete.observed, complete.peak], [0, 2, 1])

  const nextTurn = activitySnapshot("root", sessions, status([]), [], complete.state, true)
  assert.deepEqual([nextTurn.active, nextTurn.observed, nextTurn.peak], [0, 0, 0])
  assert.equal(nextTurn.state.attribution, "trusted")
})

test("OA268 skipped events across missing root data cannot complete a prior input correlation", () => {
  let sessions = [root, child("a", "kovan")]
  let state = activitySnapshot("root", sessions, status(["a"])).state
  let listener
  const unsubscribe = subscribeActivityBoundary(
    "root", {
      session: { list: () => sessions },
      listen: (callback) => { listener = callback; return () => {} },
    },
    () => state,
    (rows, delivered) => activitySnapshot("root", rows, status([]), [], state, delivered),
    (next) => { state = next },
    () => {},
  )
  const emit = (event) => listener({ details: event })
  emit(inboxEvent("session.inbox.enqueued", "root", "old", 1, "user"))
  sessions = sessions.slice(1)
  emit(inboxEvent("session.inbox.cancelled", "root", "old", 2))
  state = activitySnapshot("root", sessions, status([]), [], state).state
  sessions = [root, ...sessions]
  emit(inboxEvent("session.inbox.delivered", "root", "old", 3))
  assert.equal(state.peakActive, 1)
  assert.equal(state.attribution, "view-local")
  emit(inboxEvent("session.inbox.enqueued", "root", "fresh", 4, "user"))
  emit(inboxEvent("session.inbox.delivered", "root", "fresh", 5))
  assert.equal(state.peakActive, 0)
  assert.equal(state.attribution, "trusted")
  unsubscribe()
})

test("OA268 route observer retains two-child peak and input attribution across composer absence", () => {
  let sessions = [root]
  let running = []
  let listener
  let unsubscribed = 0
  const source = {
    session: { list: () => sessions, status: (id) => status(running)(id) },
    listen(callback) { listener = callback; return () => { unsubscribed++ } },
  }
  const observer = createActivityObserver("root", source, () => {})
  const read = () => observer.snapshot() // route-level reactive reads, independent of any slot
  const emit = (details) => listener({ details })
  const counts = (snapshot) => [snapshot.active, snapshot.observed, snapshot.peak]
  emit(inboxEvent("session.inbox.enqueued", "root", "first", 1, "user"))
  emit(inboxEvent("session.inbox.delivered", "root", "first", 2))
  sessions = [root, child("atlas", "atlas"), child("veyra", "veyra")]
  running = ["atlas", "veyra"]
  assert.deepEqual(counts(read()), [2, 2, 2])
  // Parent yields; composer is absent. The current route keeps observing.
  emit({ type: "session.execution.succeeded", data: { sessionID: "root" }, durable: { aggregateID: "root", seq: 3 } })
  running = ["veyra"]
  assert.deepEqual(counts(read()), [1, 2, 2])
  emit(inboxEvent("session.inbox.enqueued", "root", "child-notification", 4, "synthetic"))
  emit(inboxEvent("session.inbox.delivered", "root", "child-notification", 5))
  running = []
  // Slot reattaches: it reads the route's snapshot, not a new observer.
  const complete = read()
  assert.deepEqual(counts(complete), [0, 2, 2])
  assert.equal(complete.state.attribution, "trusted")
  emit(inboxEvent("session.inbox.enqueued", "root", "next-user", 6, "user"))
  emit(inboxEvent("session.inbox.delivered", "root", "next-user", 7))
  assert.deepEqual(counts(read()), [0, 0, 0])
  observer.dispose()
  assert.equal(unsubscribed, 1)
  // Navigation creates a fresh window, not a history cache.
  const reopened = createActivityObserver("root", source, () => {})
  assert.deepEqual(counts(reopened.snapshot()), [0, 2, 0])
  assert.equal(reopened.snapshot().state.attribution, "initial")
  reopened.dispose()
  assert.equal(unsubscribed, 2)
})

test("OA268 roots and child views remain isolated and require positive loaded root evidence", () => {
  const sessions = [root, child("child-view", "orin"), child("orphan", "talos", "Orphan", "missing-parent")]
  assert.equal(isOlympusRootSession("root", sessions), true)
  assert.equal(isOlympusRootSession("child-view", sessions), false)
  assert.equal(isOlympusRootSession("orphan", sessions), false)
  assert.equal(isOlympusRootSession("missing", sessions), false)
  assert.deepEqual(
    activitySnapshot("child-view", sessions, status(["child-view"])),
    {
      observed: 0,
      active: 0,
      peak: 0,
      visibleRows: [],
      state: { observedChildren: new Set(), peakActive: 0, attribution: "initial" },
    },
  )

  const rootA = emptyInboxBoundaryState()
  const rootB = emptyInboxBoundaryState()
  const enqueuedA = observeInboxEvent(
    rootA, "root-a", inboxEvent("session.inbox.enqueued", "root-a", "same-id", 1, "user"),
  )
  assert.equal(observeInboxEvent(
    rootB, "root-b", inboxEvent("session.inbox.delivered", "root-b", "same-id", 1),
  ).deliveredUserInput, false)
  assert.equal(observeInboxEvent(
    enqueuedA.state, "root-a", inboxEvent("session.inbox.delivered", "root-a", "same-id", 2),
  ).deliveredUserInput, true)
  assert.equal(observeInboxEvent(
    rootA, "root-a", inboxEvent("session.inbox.delivered", "child-view", "same-id", 2),
  ).deliveredUserInput, false)
})

test("OA268 stale enqueue after closure never creates pending history or blocks valid reuse", () => {
  for (const terminalType of ["session.inbox.delivered", "session.inbox.cancelled"]) {
    let state = emptyInboxBoundaryState()
    const step = (type, seq, itemType) => {
      const result = observeInboxEvent(state, "root", inboxEvent(type, "root", "reuse", seq, itemType))
      state = result.state
      return result
    }
    step("session.inbox.enqueued", 1, "user")
    assert.equal(step(terminalType, 2).deliveredUserInput, terminalType === "session.inbox.delivered")
    assert.equal(state.pendingInbox.size, 0)
    for (const seq of [1, 2, undefined, 0, Number.MAX_SAFE_INTEGER + 1]) {
      assert.equal(step("session.inbox.enqueued", seq, "user").deliveredUserInput, false)
      assert.equal(state.lastSequence, 2)
      assert.equal(state.pendingInbox.size, 0, `${terminalType}: stale or invalid ${seq} must not create a record`)
    }
    step("session.inbox.enqueued", 3, "user")
    assert.equal(step("session.inbox.delivered", 4).deliveredUserInput, true)
    assert.equal(state.pendingInbox.size, 0)
  }
})

test("OA268 stale pre-gap enqueue cannot recreate discarded pending correlation", () => {
  let state = observeInboxEvent(emptyInboxBoundaryState(), "root",
    inboxEvent("session.inbox.enqueued", "root", "reuse", 10, "user")).state
  state = observeInboxEvent(state, "root", { type: "server.connected" }).state
  state = observeInboxEvent(state, "root",
    inboxEvent("session.inbox.enqueued", "root", "reuse", 10, "user")).state
  assert.equal(state.pendingInbox.size, 0)
  const unmatched = observeInboxEvent(state, "root",
    inboxEvent("session.inbox.delivered", "root", "reuse", 11))
  assert.equal(unmatched.deliveredUserInput, false)
  state = observeInboxEvent(unmatched.state, "root",
    inboxEvent("session.inbox.enqueued", "root", "reuse", 12, "user")).state
  assert.equal(observeInboxEvent(state, "root",
    inboxEvent("session.inbox.delivered", "root", "reuse", 13)).deliveredUserInput, true)
})

test("OA268 stale unknown IDs cannot accumulate pending observations", () => {
  const initial = observeInboxEvent(emptyInboxBoundaryState(), "root", {
    type: "session.execution.started", durable: { aggregateID: "root", seq: 1024 },
  }).state
  let state = initial
  for (let i = 1; i <= 512; i++) {
    state = observeInboxEvent(state, "root",
      inboxEvent("session.inbox.enqueued", "root", `stale-${i}`, i, "user")).state
  }
  assert.equal(state.pendingInbox.size, 0)
  assert.equal(state.lastSequence, 1024)
  assert.equal(initial.pendingInbox.size, 0)
})


test("OA268 native Plan/Build and non-Kael roots never produce an Olympus HUD", () => {
  for (const agent of ["plan", "build", "atlas", undefined]) {
    const sessions = [{ ...root, agent }, child("a", "kovan")]
    assert.equal(isOlympusRootSession("root", sessions), false)
    assert.deepEqual(activeChildren("root", sessions, status(["a"])), [])
    const a = activitySnapshot("root", sessions, status(["a"]), [], undefined, true)
    assert.deepEqual([a.active, a.observed, a.peak], [0, 0, 0])
    assert.notEqual(a.state.attribution, "trusted")
    assert.deepEqual(a.visibleRows, [])
  }
})

test("OA268 agent switching hides the HUD and discards non-Kael turn history", () => {
  let sessions = [root, child("old", "kovan")]
  let running = ["old"]
  let listener
  const observer = createActivityObserver("root", {
    session: { list: () => sessions, status: (id) => status(running)(id) },
    listen: (fn) => { listener = fn; return () => {} },
  }, () => {})
  const emit = (event) => listener({ details: event })
  emit(inboxEvent("session.inbox.enqueued", "root", "kael", 1, "user"))
  emit(inboxEvent("session.inbox.delivered", "root", "kael", 2))
  assert.equal(observer.snapshot().state.attribution, "trusted")
  assert.equal(observer.snapshot().peak, 1)
  sessions = [{ ...root, agent: "plan" }, child("old", "kovan")]
  emit(inboxEvent("session.inbox.enqueued", "root", "plan", 3, "user"))
  emit(inboxEvent("session.inbox.delivered", "root", "plan", 4))
  const hidden = observer.snapshot()
  assert.notEqual(hidden.state.attribution, "trusted")
  assert.deepEqual([hidden.active, hidden.observed, hidden.peak], [0, 0, 0])
  sessions = [root, child("old", "kovan")]
  running = []
  const returned = observer.snapshot()
  assert.deepEqual([returned.active, returned.observed, returned.peak], [0, 0, 0])
  emit(inboxEvent("session.inbox.enqueued", "root", "new-kael", 5, "user"))
  emit(inboxEvent("session.inbox.delivered", "root", "new-kael", 6))
  assert.equal(observer.snapshot().state.attribution, "trusted")
  observer.dispose()
})
