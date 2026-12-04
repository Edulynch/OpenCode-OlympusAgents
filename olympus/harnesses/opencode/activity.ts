// Pure presentation logic; OpenCode's session store remains the source of truth.
type Session = { id: string; parentID?: string | null; agent?: string; title?: string }
type Row = { id: string; agent: string; title: string }
export type Job = { kind?: string; sessionID?: string; childSessionID?: string; status?: string }
export type ActivityState = { observedChildren: ReadonlySet<string>; peakActive: number }
export type ActivitySnapshot = {
  observed: number
  active: number
  peak: number
  visibleRows: Row[]
  state: ActivityState
}

const jobKinds = new Set(["shell", "subagent", "image", "video", "codemode"])

const names: Record<string, string> = {
// {{display_names}}
}

type DisplayNames = Readonly<Record<string, string>>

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
    // Remove only this child's presentation prefix, not another agent's task text.
    const prefix = `${identity} ·`
    while (value.startsWith(`${prefix} `)) {
      value = value.slice(prefix.length).trim()
    }
    if (value === identity || value === prefix) return "Subagent task"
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
  if (!current || current.parentID != null) return []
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
  previous: ActivityState = { observedChildren: new Set(), peakActive: 0 },
): ActivitySnapshot {
  const current = sessions.find((session) => session.id === currentID)
  const observedChildren = new Set(previous.observedChildren)
  if (current && current.parentID == null) {
    for (const session of sessions) {
      if (session.parentID === currentID) observedChildren.add(session.id)
    }
  }
  const activeRows = activeChildren(currentID, sessions, status, jobs)
  const peakActive = Math.max(previous.peakActive, activeRows.length)
  return {
    observed: observedChildren.size,
    active: activeRows.length,
    peak: peakActive,
    visibleRows: activeRows.slice(0, 8),
    state: { observedChildren, peakActive },
  }
}
