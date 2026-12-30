// Pure presentation logic; OpenCode's session store remains the source of truth.
export type ActivitySession = { id: string; parentID?: string | null; agent?: string; title?: string }
type Session = ActivitySession
type Row = { id: string; agent: string; title: string }
export type Job = { kind?: string; sessionID?: string; childSessionID?: string; status?: string }
export type ActivityState = {
  observedChildren: ReadonlySet<string>
  peakActive: number
  attribution: "initial" | "trusted" | "view-local"
}
export type ActivitySnapshot = {
  observed: number
  active: number
  peak: number
  visibleRows: Row[]
  state: ActivityState
}
export type InboxEvent = {
  type?: unknown
  data?: {
    sessionID?: unknown
    info?: Job
    inboxID?: unknown
    item?: { type?: unknown } | null
  } | null
  durable?: { aggregateID?: unknown; seq?: unknown } | null
}
export type InboxBoundaryState = {
  lastSequence: number
  pendingInbox: ReadonlyMap<string, PendingInboxObservation>
}
export type ActivityEventSource = {
  listen?: unknown
  session: { list: () => readonly Session[] }
}
export type ActivityObservationSource = ActivityEventSource & {
  session: { status: (id: string) => string }
  job?: { list: (id: string) => readonly Job[] }
}
type PendingInboxObservation = {
  sequence: number
  itemType: unknown
  invalid: boolean
}

const jobKinds = new Set(["shell", "subagent", "image", "video", "codemode"])

const names: Record<string, string> = {
// {{display_names}}
}

type DisplayNames = Readonly<Record<string, string>>

export function isOlympusRootSession(currentID: string, sessions: readonly Session[]): boolean {
  const current = sessions.find((session) => session.id === currentID)
  return current !== undefined && current.parentID == null && current.agent === "kael"
}

export function emptyInboxBoundaryState(): InboxBoundaryState {
  return {
    lastSequence: 0,
    pendingInbox: new Map(),
  }
}

export function observeInboxEvent(
  previous: InboxBoundaryState,
  rootSessionID: string,
  event: InboxEvent,
): { state: InboxBoundaryState; deliveredUserInput: boolean; connectionGap: boolean } {
  if (event.type === "server.connected") {
    return {
      state: { ...previous, pendingInbox: new Map() },
      deliveredUserInput: false,
      connectionGap: true,
    }
  }

  const durable = event.durable
  if (durable?.aggregateID !== rootSessionID) {
    return { state: previous, deliveredUserInput: false, connectionGap: false }
  }

  const sequence = durable.seq
  const validSequence =
    typeof sequence === "number" && Number.isSafeInteger(sequence) && sequence > 0
      ? sequence
      : undefined
  const freshSequence =
    validSequence !== undefined && validSequence > previous.lastSequence ? validSequence : undefined
  const state: InboxBoundaryState = {
    lastSequence: freshSequence ?? previous.lastSequence,
    pendingInbox: previous.pendingInbox,
  }
  const type = event.type
  if (type !== "session.inbox.enqueued" &&
      type !== "session.inbox.delivered" &&
      type !== "session.inbox.cancelled") {
    return { state, deliveredUserInput: false, connectionGap: false }
  }

  const data = event.data
  const inboxID = data?.inboxID
  if (data?.sessionID !== rootSessionID || typeof inboxID !== "string" || !inboxID) {
    return { state, deliveredUserInput: false, connectionGap: false }
  }
  const key = JSON.stringify([rootSessionID, inboxID])
  const pendingInbox = new Map(state.pendingInbox)
  const previousObservation = pendingInbox.get(key)
  const itemType = data.item?.type
  const finish = (deliveredUserInput = false) => ({
    state: { ...state, pendingInbox },
    deliveredUserInput,
    connectionGap: false,
  })
  const invalidatePending = (sequence = state.lastSequence) => {
    if (previousObservation) {
      pendingInbox.set(key, {
        sequence: Math.max(previousObservation.sequence, sequence),
        itemType: previousObservation.itemType,
        invalid: true,
      })
    }
    return finish()
  }

  if (type === "session.inbox.enqueued") {
    if (previousObservation) {
      if (
        !previousObservation.invalid &&
        previousObservation.sequence === validSequence &&
        Object.is(previousObservation.itemType, itemType)
      ) {
        return { state, deliveredUserInput: false, connectionGap: false }
      }
      return invalidatePending(Math.max(state.lastSequence, validSequence ?? 0))
    }
    if (freshSequence === undefined) {
      return invalidatePending(Math.max(state.lastSequence, validSequence ?? 0))
    }
    pendingInbox.set(key, { sequence: freshSequence, itemType, invalid: false })
    return finish()
  }

  if (!previousObservation) return { state, deliveredUserInput: false, connectionGap: false }
  if (freshSequence === undefined || freshSequence <= previousObservation.sequence) {
    return invalidatePending(Math.max(state.lastSequence, validSequence ?? 0))
  }
  pendingInbox.delete(key)
  return finish(
    type === "session.inbox.delivered" &&
      !previousObservation.invalid &&
      previousObservation.itemType === "user",
  )
}

export function subscribeActivityBoundary(
  sessionID: string,
  source: ActivityEventSource,
  getState: () => ActivityState,
  snapshot: (sessions: readonly Session[], deliveredUserInput?: boolean) => ActivitySnapshot,
  setState: (state: ActivityState) => void,
  onChange: () => void,
): () => void {
  let boundaryState = emptyInboxBoundaryState()
  let disposed = false
  let unsubscribe: unknown
  const listen = source.listen
  if (typeof listen === "function") {
    unsubscribe = listen.call(source, ({ details }: { details: unknown }) => {
      if (disposed || !details || typeof details !== "object") return
      const event = details as InboxEvent
      const sessions = source.session.list()
      if (event.type === "session.agent.selected" && event.data?.sessionID === sessionID) {
        // A selection can be batched with the next input. Do not carry a
        // previous agent's inbox correlation or peak into another agent.
        const next = observeInboxEvent(boundaryState, sessionID, event)
        boundaryState = { ...next.state, pendingInbox: new Map() }
        setState(markActivityViewLocal(emptyActivityState()))
        onChange()
        return
      }
      if (event.type === "server.connected") {
        const result = observeInboxEvent(boundaryState, sessionID, event)
        boundaryState = result.state
        if (!result.connectionGap) return
        const previous = isOlympusRootSession(sessionID, sessions) ? snapshot(sessions).state : getState()
        setState(markActivityViewLocal(previous))
        onChange()
        return
      }
      if (!isOlympusRootSession(sessionID, sessions)) {
        // Events skipped while the root is unavailable cannot safely complete
        // an input correlation that started before that gap.
        const skipped = observeInboxEvent(boundaryState, sessionID, event)
        boundaryState = { ...skipped.state, pendingInbox: new Map() }
        return
      }
      const result = observeInboxEvent(boundaryState, sessionID, event)
      boundaryState = result.state
      // OpenCode batches events before Solid effects run. Sample the native
      // store now so a short execution can finish before the next render.
      const job = event.type === "experimental.job.updated" ? event.data?.info : undefined
      const childID = job?.kind === "subagent" ? job.childSessionID : job?.sessionID
      const execution = typeof event.type === "string" && event.type.startsWith("session.execution.")
      const changedID = execution ? event.data?.sessionID : childID
      if (changedID && sessions.some((row) => row.id === changedID && row.parentID === sessionID)) {
        setState(snapshot(sessions).state)
        onChange()
        return
      }
      if (!result.deliveredUserInput) return
      setState(snapshot(sessions, true).state)
      onChange()
    })
  }
  return () => {
    if (disposed) return
    disposed = true
    if (typeof unsubscribe === "function") unsubscribe()
  }
}

export function markActivityViewLocal(previous: ActivityState): ActivityState {
  return { ...previous, attribution: "view-local" }
}

function emptyActivityState(): ActivityState {
  return { observedChildren: new Set(), peakActive: 0, attribution: "initial" }
}

// The observer belongs to the current native route, not to a composer slot.
// A presentation remount must neither reset observations nor miss input events.
export function createActivityObserver(
  sessionID: string,
  source: ActivityObservationSource,
  onChange: () => void,
) {
  let state = emptyActivityState()
  const readSnapshot = (sessions = source.session.list(), deliveredUserInput = false) =>
    activitySnapshot(sessionID, sessions, (id) => source.session.status(id),
      source.job?.list(sessionID) ?? [], state, deliveredUserInput)
  const dispose = subscribeActivityBoundary(sessionID, source, () => state, readSnapshot,
    (next) => { state = next }, onChange)
  const snapshot = () => {
    const next = readSnapshot()
    state = next.state
    return next
  }
  return { snapshot, dispose }
}

function label(agent: string | undefined, displayNames: DisplayNames): string {
  const id = agent?.trim() || ""
  return displayNames[id.toLowerCase()] ?? (id || "Subagent")
}

function taskTitle(session: Session, displayNames: DisplayNames): string {
  let value = (session.title || "").replace(/\s+/g, " ").trim()
  const isGeneric = (text: string) =>
    !text || /^(?:(?:new |child )?session|(?:subagent )?task|untitled)(?: \d+)?$/i.test(text)
  if (isGeneric(value)) return "Subagent task"
  const identity = displayNames[session.agent?.trim().toLowerCase() ?? ""]
  if (identity) {
    // OpenCode titles use either a middle dot or a colon after the identity.
    // Strip only this child's exact leading presentation prefix, before truncation.
    while (value.startsWith(identity)) {
      const suffix = value.slice(identity.length)
      const delimiter = /^\s*[:·]\s*/.exec(suffix)
      if (!delimiter) break
      value = suffix.slice(delimiter[0].length).trim()
    }
    if (value === identity) return "Subagent task"
  }
  if (isGeneric(value)) return "Subagent task"
  return value.length > 64 ? value.slice(0, 61) + "…" : value
}

function jobOwner(job: Job, children: Set<string>, sessions: Map<string, Session>): string | undefined {
  if (job.status !== "running" || !jobKinds.has(job.kind ?? "")) return
  let current: string | null | undefined = job.kind === "subagent" ? job.childSessionID : job.sessionID
  const seen = new Set<string>()
  while (current && !seen.has(current)) {
    if (children.has(current)) return current
    seen.add(current)
    current = sessions.get(current)?.parentID ??
      (job.kind === "subagent" && current === job.childSessionID ? job.sessionID : undefined)
  }
}

export function activeChildren(
  currentID: string,
  sessions: readonly Session[],
  status: (id: string) => string,
  jobs: readonly Job[] = [],
  displayNames: DisplayNames = names,
): Row[] {
  const current = sessions.find((session) => session.id === currentID)
  if (!current || current.parentID != null || current.agent !== "kael") return []
  const children = new Set(sessions.filter((session) => session.parentID === currentID).map((session) => session.id))
  const sessionByID = new Map(sessions.map((session) => [session.id, session] as const))
  const jobOwners = new Set(jobs.map((job) => jobOwner(job, children, sessionByID))
    .filter((owner): owner is string => owner !== undefined))
  return sessions.filter((session) => session.parentID === currentID &&
      (status(session.id) === "running" || jobOwners.has(session.id)))
    .map((session) => ({
      id: session.id,
      agent: label(session.agent, displayNames),
      title: taskTitle(session, displayNames),
    }))
}

export function activitySnapshot(
  currentID: string,
  sessions: readonly Session[],
  status: (id: string) => string,
  jobs: readonly Job[] = [],
  previous: ActivityState = emptyActivityState(),
  deliveredUserInput = false,
): ActivitySnapshot {
  const current = sessions.find((session) => session.id === currentID)
  if (!current) {
    // Incomplete native data is not a new view or a delivered user input.
    // Hide the HUD until root evidence returns; retain its observed history,
    // but no longer claim trusted turn attribution across the gap.
    const state = previous.attribution === "initial" && previous.observedChildren.size === 0
      ? previous : markActivityViewLocal(previous)
    return { observed: 0, active: 0, peak: 0, visibleRows: [], state }
  }
  if (current.parentID != null) {
    const state = emptyActivityState()
    return { observed: 0, active: 0, peak: 0, visibleRows: [], state }
  }
  if (current.agent !== "kael") {
    // A native Plan/Build/Atlas root is not an Olympus orchestration view.
    // Discard attribution so switching agents cannot show a previous Kael peak.
    const state = markActivityViewLocal(emptyActivityState())
    return { observed: 0, active: 0, peak: 0, visibleRows: [], state }
  }
  const activeRows = activeChildren(currentID, sessions, status, jobs)
  const observedChildren = deliveredUserInput
    ? new Set(activeRows.map((row) => row.id))
    : new Set(previous.observedChildren)
  if (!deliveredUserInput) {
    if (previous.attribution !== "initial") {
      for (const row of activeRows) observedChildren.add(row.id)
    } else {
      for (const session of sessions) {
        if (session.parentID === currentID) observedChildren.add(session.id)
      }
    }
  }
  const peakActive = deliveredUserInput
    ? activeRows.length
    : Math.max(previous.peakActive, activeRows.length)
  const attribution = deliveredUserInput ? "trusted" : previous.attribution
  return {
    observed: observedChildren.size,
    active: activeRows.length,
    peak: peakActive,
    visibleRows: activeRows.slice(0, 8),
    state: { observedChildren, peakActive, attribution },
  }
}
