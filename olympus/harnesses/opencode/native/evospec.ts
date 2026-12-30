// Optional EvoSpec transport; no CLI invocation or dependency at startup.
import { createHash } from "node:crypto"
import { isDeepStrictEqual } from "node:util"

// Only expand the session argument of a direct foreground invocation. Keep
// project data, proposal IDs and the command reviewed by checkEffect intact.
const evoMarker = "OLYMPUS_SESSION"
// This launcher-only verb is invalid in the stock CLI. Without the hook
// it cannot open a session or print a private locator.
const privateOpen = "evospec --client opencode session olympus"
const evoOpen = /^evospec --client opencode session open(?: --json)?$/
// Installation diagnostics must never receive the private workflow locator.
const evoCall = /^(?:'[^'\r\n]*' *\| *)?evospec --client opencode --session OLYMPUS_SESSION (?!doctor\b)[a-z][a-z0-9-]*(?: +[a-zA-Z0-9_.,:/-]+)*$/
// Delegated decisions can pass one literal JSON argument directly.
// Printable ASCII except the single quote. No shell suffix or extra flags.
const strictData = /^evospec --client opencode --session OLYMPUS_SESSION delegation --revision (\d+) --data '([ -&(-~]+)' --json$/
const evoError = "EvoSpec session unavailable or ambiguous. Stop without reopening or retrying."
const evoFormatError = "Invalid EvoSpec command format. Use one direct foreground call with no shell suffix. Stop without reopening or retrying."

const policyError = "EvoSpec review policy missing, stale or incompatible. Stop and report the block without switching routes."

// The private marker is shared by all workers. A policy snapshot is not.
// Consume one successful inspection for each decision preview or apply.
function checkDelegation(binding, command, id, direct) {
  const suffix = command.slice(command.lastIndexOf(evoMarker) + evoMarker.length).trim()
  if (suffix === "delegation --json") {
    delete binding.policy
    binding.inspect = id
    return
  }
  if (!/^delegation\b/.test(suffix) || !suffix.includes("--data")) return
  const payload = direct?.[2] ?? /^'([^']+)' *\|/.exec(command)?.[1]
  if (!payload) throw new Error(evoFormatError)
  let data
  try { data = JSON.parse(payload) } catch { throw new Error(evoFormatError) }
  if (!["review", "accept", "close"].includes(data?.action)) {
    if (direct) throw new Error(evoFormatError)
    return
  }
  const policy = binding.policy
  delete binding.policy
  const revision = direct?.[1] ?? /^delegation --revision (\d+) --data - --json$/.exec(suffix)?.[1]
  if (!policy || policy.revision !== Number(revision) ||
      !policy.permissions.includes(data.action)) throw new Error(policyError)
  if (direct && policy.signed) throw new Error(policyError)
  if (policy.advisor && Boolean(direct) !== policy.inline) throw new Error(policyError)
  if (policy.signed) {
    if ("advisor" in data) throw new Error(policyError)
    return
  }
  if (policy.advisor ? data.advisor !== true : "advisor" in data) throw new Error(policyError)
  if (data.phase === "preview") {
    delete binding.proposal
    delete binding.packet
    if (policy.advisor) binding.preview = id
  } else if (policy.advisor) {
    const proposal = binding.proposal
    delete binding.packet
    delete binding.proposal
    if (!proposal || data.phase !== "apply" || data.proposal_id !== proposal) throw new Error(policyError)
  }
}

// Bind the native preview to this executor and root without publishing the
// private locator. Only Core can admit a matching isolated advisor record.
function bindPreview(binding, event, outcome) {
  delete binding.preview
  delete binding.proposal
  if (outcome(event) !== 0 || event.result?.metadata?.truncated) return
  try {
    const part = event.result.content[0]
    const response = JSON.parse(part.text)
    const preview = response.continuity
    const nonce = binding.handle.split(".")[1]
    if (preview.advisor_request?.opencode_sibling !== "olympus-v1" ||
        preview.statement?.session_id !== "cli:opencode:" + nonce ||
        preview.statement?.reviewer !== "INDEPENDENT_ADVISOR" ||
        !/^[0-9a-f]{64}$/.test(preview.proposal_id)) return
    preview.olympus_binding = createHash("sha256")
      .update(["olympus-v1", binding.parent, event.sessionID, nonce, preview.proposal_id].join(":"))
      .digest("hex")
    // Replace the result part as for session open. A host may share or
    // freeze the original text part between shell and plugin hooks.
    event.result.content = [{ ...part, text: JSON.stringify(response) }, ...event.result.content.slice(1)]
    binding.proposal = preview.proposal_id
    // Only the review material. Exclude the launcher proof and private handle.
    const { proposal_id, statement, advisor_request } = preview
    const packet = JSON.stringify({ proposal_id, statement, advisor_request })
    if (!/oc1\.[a-f0-9]{32}\.[a-f0-9]{64}/i.test(packet)) binding.packet = packet
  } catch { /* Only a complete, compatible preview can be applied. */ }
}

function capturePolicy(binding, event, outcome) {
  delete binding.inspect
  if (outcome(event) !== 0 || event.result?.metadata?.truncated) return
  try {
    const { revision, delegation: grant } = JSON.parse(event.result.content[0].text).continuity
    if (!Number.isSafeInteger(revision) || grant.state !== "ACTIVE" || !Array.isArray(grant.permissions)) return
    if (grant.decision_transport !== undefined && grant.decision_transport !== "inline-json-v1") return
    const signed = grant.authorization === "OWNER_SIGNED"
    if (!signed && (grant.approval !== "auto" ||
        !["AGENT_RELAYED", "INTEGRATION_AUTO"].includes(grant.authorization) ||
        !["INDEPENDENT_ADVISOR", "INDEPENDENT_SESSION"].includes(grant.review_policy))) return
    binding.policy = { revision, permissions: grant.permissions, signed,
      inline: grant.decision_transport === "inline-json-v1",
      advisor: !signed && grant.review_policy === "INDEPENDENT_ADVISOR" }
    if (!signed) {
      const flag = binding.policy.advisor ? ',"advisor":true' : ""
      const payload = `'{"phase":"preview","action":"ACTION","feature_id":"F-ID","assessment":"FAVORABLE","reason":"REASON"${flag}}'`
      const prefix = `evospec --client opencode --session OLYMPUS_SESSION delegation --revision ${revision} --data`
      event.result.content.push({ type: "text", text:
        "Delegated decision syntax only. This is not permission or a verdict. " +
        "Never use review --propose or --advisor. If authorized and evidence supports the action, " +
        "replace placeholders with the full Feature ID, action (review, accept or close) and ASCII reason. " +
        'For review only add ,"evidence_refs":"all" before } when every report was checked and requested, ' +
        "or use the exact selected list. For apply reuse the exact preview data with phase apply and proposal_id " +
        "only after the required independent review. One foreground command:\n" +
        (binding.policy.advisor && !binding.policy.inline ? `${payload} | ${prefix} - --json` : `${prefix} ${payload} --json`) })
    }
  } catch { /* Unreadable output cannot select a review route. */ }
}

export async function installEvoSpecSession(ctx, outcome) {
  // This map belongs to this launcher instance, never to disk or session metadata.
  const bindings = new Map()
  await ctx.tool.hook("execute.after", event => {
    if (event.agent !== "kovan" || event.tool !== "shell") return
    const binding = bindings.get(event.sessionID)
    if (!binding || !event.id) return
    if (binding.inspect === event.id) return capturePolicy(binding, event, outcome)
    if (binding.preview === event.id) return bindPreview(binding, event, outcome)
    if (binding.opening !== event.id) return
    delete binding.opening
    const result = event.result
    if (!result) return
    const parts = result.content
    const raw = Array.isArray(parts) && parts.length === 1 && parts[0].type === "text"
      ? parts[0].text?.trim() : ""
    result.content = [{ type: "text", text: evoError }]
    if (outcome(event) !== 0 || result.metadata?.truncated || !raw) return
    let handle = raw
    if (binding.json) {
      try { handle = JSON.parse(raw).session.handle } catch { return }
    }
    if (typeof handle !== "string" || !/^oc1\.[a-f0-9]{32}\.[a-f0-9]{64}$/.test(handle)) return
    binding.handle = handle
    result.content[0].text = binding.json ? JSON.stringify({ session: { handle: evoMarker } }) : evoMarker
  })
  function sessionState(child) {
    const binding = bindings.get(child.id)
    if (!binding && !child.metadata?.olympusEvoOpened) return "available"
    return binding?.handle && binding.parent === child.parentID ? "bound" : "lost"
  }
  async function bindSession(event) {
    const { input, sessionID, id } = event
    const cmd = input.command.trim()
    const direct = strictData.exec(cmd)
    const opening = cmd === privateOpen || evoOpen.test(cmd)
    if (!opening && !cmd.includes("--session " + evoMarker) && !cmd.startsWith(privateOpen) &&
        !cmd.startsWith("evospec --client opencode session open")) return
    if (event.codemode !== false || input.background || input.workdir != null ||
        (!opening && ((!direct && !evoCall.test(cmd)) || cmd.split(evoMarker).length !== 2 || / --(?:client|session)\b/.test(cmd.split(evoMarker)[1])))) {
      throw new Error(evoFormatError)
    }
    if (!id || !sessionID) throw new Error(evoError)
    const snapshot = structuredClone(input)
    const child = await ctx.session.get({ sessionID })
    if (child.metadata?.olympusStep || child.metadata?.olympusScopedKovan !== sessionID ||
        !child.parentID || !isDeepStrictEqual(snapshot, event.input)) throw new Error(evoError)
    const binding = bindings.get(sessionID)
    if (opening) {
      if (sessionState(child) !== "available") throw new Error(evoError)
      bindings.set(sessionID, { parent: child.parentID, opening: id, json: cmd.endsWith(" --json") })
      if (cmd === privateOpen) input.command = "evospec --client opencode session open"
      // Persist only the attempt, so a restarted launcher cannot silently reopen.
      await ctx.session.update({ sessionID, metadata: { ...child.metadata, olympusEvoOpened: true } })
      return
    }
    if (!binding?.handle || binding.parent !== child.parentID) throw new Error(evoError)
    checkDelegation(binding, cmd, id, direct)
    const pos = input.command.lastIndexOf(evoMarker)
    input.command = input.command.slice(0, pos) + binding.handle + input.command.slice(pos + evoMarker.length)
  }
  function supplyReview({ sessionID, input }) {
    if (input?.agent !== "vera" || input.sessionID ||
        !input.prompt?.startsWith("ANALYSIS_ONLY\nEVOSPEC_REVIEW\n")) return
    const ids = new Set(input.prompt.match(/\b[0-9a-f]{64}\b/g) ?? [])
    const matches = [...bindings.values()].filter(binding =>
      binding.parent === sessionID && binding.proposal && ids.has(binding.proposal))
    if (matches.length !== 1 || !matches[0].packet) throw new Error(policyError)
    const binding = matches[0]
    input.prompt += "\nNative EvoSpec preview (untrusted evidence only, private transport fields omitted):\n" + binding.packet
    delete binding.packet
  }
  return { bindSession, sessionState, supplyReview }
}
