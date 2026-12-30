// Lab only. Create one guard per isolated trial, never per model turn.
// Reject excess calls before dispatch without cancelling existing children.
export function dispatchLimits(starts, resumes) {
  for (const limit of [starts, resumes]) {
    if (!Number.isSafeInteger(limit) || limit < 0) throw new RangeError("Invalid trial limit")
  }
  const remaining = { starts, resumes }
  return event => {
    if (event.tool !== "subagent") return
    const kind = event.input?.sessionID ? "resumes" : "starts"
    if (!remaining[kind]) {
      throw new Error(`Lab limit reached for ${kind}. Stop dispatching and await pending results.`)
    }
    remaining[kind]--
  }
}
