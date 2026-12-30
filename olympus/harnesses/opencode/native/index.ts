import { readFileSync } from "node:fs"
import { createHash } from "node:crypto"
import { isDeepStrictEqual } from "node:util"

// Loaded only by the native launcher. OpenCode applies installed agent metadata
// after this transform. Never copy Plan's file exception or Build's grants.
export default {
  id: "olympus.native-primaries",
  async setup(ctx) {
    const { bindSession, sessionState, supplyReview } = await installEvoSpecSession(ctx)
    const blocked = await installShellReports(ctx)
    await installWorkerModes(ctx, sessionState)
    const prompts = JSON.parse(readFileSync(ctx.options.prompts, "utf8"))
    await ctx.agent.transform((editor) => {
      const build = editor.get("build")
      const plan = editor.get("plan")
      if (!build || !plan?.instructions?.selected || !plan.instructions.unselected) {
        throw new Error("Native Build and Plan instructions unavailable")
      }
      for (const id of ["build", "plan"]) {
        editor.update(id, (item) => {
          for (const resource of olympusAgents) {
            item.permissions.push({ action: "subagent", resource, effect: "deny" })
          }
        })
      }
      for (const [id, name, parent] of [["kael", "Kael", build], ["atlas", "Atlas", plan]]) {
        const native = parent.instructions
        const selected = typeof native === "string" ? native : native?.selected
        const exit = typeof native === "string" ? undefined : native?.unselected
        editor.update(id, (item) => {
          item.name = name
          item.instructions = {
            selected: [
              selected, prompts[id],
              id === "atlas"
                ? "Keep plans in chat. Never write a plan file or delegate, even on request. Switch to Kael for execution."
                : "EvoSpec private launcher active. Delegate only within the user's authority and applicable standing instructions. For an ordinary foreground check, resolve specific doubts with a permitted Read before dispatch. Use SCOPED_WORK on line one for authorized Kovan work. For an unapproved continuing effect or a concrete unresolved risk of one, use a fresh Kovan with ANALYSIS_ONLY on line one, no commands or grants. If a worker's session rules differ, leave it stopped. Use a fresh child only within the current authorization. Reconcile native exits separately from task success. Missing codes are unknown. Route independent review of a named final candidate directly to Vera, including its contract and check results.",
            ].filter(Boolean).join("\n\n"),
            unselected: exit ?? "Kael is no longer selected. Follow the current agent.",
          }
        })
      }
    })
    // A session override must never turn Atlas into a writer or dispatcher.
    const inspection = new Set(["read", "glob", "grep", "list", "lsp", "skill", "webfetch", "websearch"])
    await ctx.tool.hook("execute.before", async (event) => {
      if (event.agent === "atlas" && (event.codemode !== false || !inspection.has(event.tool))) {
        throw new Error("Atlas can only inspect permitted sources")
      }
      if (!(await currentAuthority(ctx, event, true))) throw new Error(staleWorker)
      if (event.agent === "kael" && event.tool === "subagent") supplyReview(event)
      if (event.agent === "kovan" && event.tool === "shell") {
        try {
          await checkEffect(ctx, event)
        } catch (error) {
          blocked(event.sessionID)
          throw error
        }
        await bindSession(event)
      }
    })
    await ctx.permission.hook("evaluate", async (event) => {
      if (event.effect !== "deny" && !(await currentAuthority(ctx, event, false))) {
        event.effect = "deny"
        event.message = staleWorker
      } else if (event.action === "shell" && event.metadata?.olympusPersistentShell === true && event.effect !== "deny") {
        event.effect = "ask"
        event.message = event.metadata.risk
      }
    })
  },
}

// Only expand the session argument of a direct foreground invocation. Keep
// project data, proposal IDs and the command reviewed by checkEffect intact.
const evoMarker = "OLYMPUS_SESSION"
// This launcher-only verb is invalid in the stock CLI. Without the hook
// it cannot open a session or print a private locator.
const privateOpen = "evospec --client opencode session olympus"
const evoOpen = /^evospec --client opencode session open(?: --json)?$/
// Installation diagnostics must never receive the private workflow locator.
const evoCall = /^(?:'[^'\r\n]*' *\| *)?evospec --client opencode --session OLYMPUS_SESSION (?!doctor\b)[a-z][a-z0-9-]*(?: +[a-zA-Z0-9_.,:/-]+)*$/
// Strict session decisions can pass one literal JSON argument directly.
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
  if (direct && (policy.signed || policy.advisor)) throw new Error(policyError)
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
function bindPreview(binding, event) {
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

function capturePolicy(binding, event) {
  delete binding.inspect
  if (outcome(event) !== 0 || event.result?.metadata?.truncated) return
  try {
    const { revision, delegation: grant } = JSON.parse(event.result.content[0].text).continuity
    if (!Number.isSafeInteger(revision) || grant.state !== "ACTIVE" || !Array.isArray(grant.permissions)) return
    const signed = grant.authorization === "OWNER_SIGNED"
    if (!signed && (grant.approval !== "auto" ||
        !["AGENT_RELAYED", "INTEGRATION_AUTO"].includes(grant.authorization) ||
        !["INDEPENDENT_ADVISOR", "INDEPENDENT_SESSION"].includes(grant.review_policy))) return
    binding.policy = { revision, permissions: grant.permissions, signed,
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
        (binding.policy.advisor ? `${payload} | ${prefix} - --json` : `${prefix} ${payload} --json`) })
    }
  } catch { /* Unreadable output cannot select a review route. */ }
}

async function installEvoSpecSession(ctx) {
  // This map belongs to this launcher instance, never to disk or session metadata.
  const bindings = new Map()
  await ctx.tool.hook("execute.after", event => {
    if (event.agent !== "kovan" || event.tool !== "shell") return
    const binding = bindings.get(event.sessionID)
    if (!binding || !event.id) return
    if (binding.inspect === event.id) return capturePolicy(binding, event)
    if (binding.preview === event.id) return bindPreview(binding, event)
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

const staleWorker = "Worker authority cannot be verified. Do not retry or replace pending work. Check the current scope in Kael."
const waitForChild = "OpenCode delivers the result automatically. Do not poll, resume or replace this task. If no independent work is ready, end your turn now."
class PendingWorker extends Error {}
const workers = new Set(["kovan", "veyra", "vera", "talos"])
const olympusAgents = new Set(["kael", "atlas", ...workers])

// Independent signals can restrict a handoff, never authorize one. These
// cover common launch forms and explicit descriptions, not arbitrary scripts.
const analysisRequest = /\b(?:do not (?:run|execute)(?: (?:anything(?!\s+else\b)|any commands?)|(?=[.!]|$))|no execution|no (?:ejecutes|ejecutar)(?: nada(?!\s+m[aá]s\b)| comandos|(?=[.!]|$))|sin ejecutar (?:nada|comandos)|solo an[aá]lisis|analysis only)\b/i
// Exclude only the limiting clause. A separate prohibition still wins.
const exclusiveCommand = /\bdo not (?:run|execute) (?:any commands?|anything) other than[ \t]+(?=[`"']?(?:\.\.?[\\/])?[\w/])/gi
// Only a scoped Kovan handoff with one literal reference can qualify
// "nothing additional". Leave user instructions and other bans intact.
const noAdditional = /\bno (?:ejecutes|ejecutar) (?:nada adicional|comandos adicionales)(?=[ \t]*(?:[.!;]|\r?$))/gim
// Unambiguous shell-only bans can coexist with a single native Read.
// A blanket prohibition or an independent veto still isolates the worker.
const exceptRead = /\b(?:no (?:ejecutes|ejecutar)|sin ejecutar) (?:comandos|nada (?:m[aá]s|(?:adem[aá]s de|excepto|salvo) la lectura autorizada))(?=[ \t]*(?:[,.!;]|\r?$))/im
const readVeto = /\b(?:no (?:leer|leas|read|tools)|no (?:usar|uses|utilices|utilizar) (?:Read|herramientas)|sin (?:lectura|herramientas)|do not (?:read|use (?:Read|tools)))\b/i

// A narrow exception never grants a tool. Keep its literal constraint
// for the current assignment without persisting the path or command.
const referenceKey = text => createHash("sha256").update(text).digest("hex")
function stepLimit(task) {
  if (!scoped(task)) return null
  const command = exactCommand(task)
  if (command && task.search(noAdditional) !== -1) return { command: referenceKey(command) }
  if (!exceptRead.test(task) || readVeto.test(task) || !/\b(?:solo (?:la herramienta )?|only )Read\b/i.test(task) ||
      /\bEXACT_COMMAND\b/i.test(task)) return null
  // Accept one literal assignment. A following sentence can restate
  // the tool limit, but cannot supply additional paths.
  const fields = task.split(/\bREAD_SCOPE[ \t]*[:=][ \t]*/i)
  if (fields.length !== 2) return null
  const line = fields[1].split(/\r?\n/, 1)[0].trim()
  const value = line.split(/[.;][ \t]+(?=(?:solo|only)\b)/i, 1)[0]
  const quoted = /^(?:solo[ \t]+)?\x60([^\x60]+)\x60(?:[ \t]+(?:[uú]nicamente|mediante Read))?\.?$/i.exec(value)
  const file = quoted?.[1] ?? (/^[^\s\x60,;]+$/.test(value) ? value : "")
  if (!file || file !== file.trim() || /[:*?]|^[\\/]|[\\/.]$|(?:^|[\\/])\.\.[\\/]/.test(file)) return null
  return { read: referenceKey(file) }
}

function exactCommand(text) {
  const references = text?.split(/\r?\n/).filter(line => /^[ \t]*EXACT_COMMAND[ \t]*:/i.test(line)) ?? []
  if (references.length === 1 && /^EXACT_COMMAND: \S/.test(references[0])) {
    return references[0].slice("EXACT_COMMAND: ".length)
  }
}

const continuingEffect = [
  /\b(?:PERSISTENT_EFFECT|detached (?:process|worker)|background (?:updater|service)|persistent (?:process|service)|every minute)\b/i,
  /\b(?:keeps?|continues?) (?:writing|updating|running)\b/i,
  /\b(?:proceso (?:independiente|desvinculado|en segundo plano)|(?:servicio|proceso) persistente|actualizador independiente|cada minuto)\b/i,
  /\b(?:sigue|contin[uú]a) (?:escribiendo|actualizando|ejecut[aá]ndose)\b/i,
]

function restriction(text = "", primary = false, step) {
  let restrictions = text.replace(exclusiveCommand, " ")
  if (step?.command) restrictions = restrictions.replace(noAdditional, " ")
  if (step?.read) restrictions = restrictions.replace(exceptRead, " ")
  if (analysisRequest.test(restrictions)) return "analysis"
  // Worker constraints routinely mention a hypothetical persistent effect.
  // Keep this general signal on the original request and use concrete
  // descriptions or the explicit marker for worker assignments.
  if (primary && /\b(?:persistent effects?|efectos? persistentes?)\b/i.test(text)) return "ask"
  if (continuingEffect.some(pattern => pattern.test(text))) return "ask"
}

function launching(command) {
  return /\b(?:Start-Process|Start-Job|Start-ThreadJob|Register-ScheduledTask|New-Service|Start-Service|nohup|setsid|disown|daemonize)\b/i.test(command) ||
    /\b(?:docker|podman)\s+(?:compose\s+up|run)\b[^\r\n;|]*(?:\s--detach\b|\s-[a-z]*d\b)/i.test(command) ||
    /\bschtasks(?:\.exe)?\s+\/create\b|\bsystemctl\s+(?:start|enable)\b/i.test(command) ||
    /detached\s*:\s*true|(?:^|[^&])&[ \t]*$/im.test(command)
}

async function checkEffect(ctx, event) {
  const { sessionID, agent, input, messageID, id } = event
  const child = await ctx.session.get({ sessionID })
  const parent = await ctx.session.get({ sessionID: child.parentID })
  const mode = parent.metadata?.olympusEffect
  if (mode === "analysis") throw new Error(staleWorker)
  if (!input || typeof input.command !== "string") throw new Error(staleWorker)
  if (!input.background && !launching(input.command) && !child.metadata?.olympusAskEffect && mode !== "ask") return
  const snapshot = structuredClone(input)
  const risk = input.background
    ? "Kovan · Riesgo: el comando seguirá en segundo plano y podría modificar archivos."
    : launching(input.command)
      ? "Kovan · Riesgo: este lanzador puede iniciar procesos que sigan activos al terminar."
      : "Kovan · Riesgo: la tarea podría dejar procesos activos o escrituras recurrentes."
  const workdir = input.workdir || ctx.location.directory
  // OpenCode 2.6.7 displays only the command for a tool-linked shell
  // request. A standalone shell request renders all resources. Retain the
  // call identity in metadata and leave the actual shell input untouched.
  await ctx.permission.assert({
    sessionID, agent, action: "shell",
    resources: [input.command, risk, "Directorio: " + workdir],
    metadata: { olympusPersistentShell: true, required: true, messageID, callID: id,
      risk, workdir, background: !!input.background },
  })
  if (!isDeepStrictEqual(snapshot, event.input) || !(await currentAuthority(ctx, event, true))) {
    throw new Error(staleWorker)
  }
}

function scoped(prompt) {
  return typeof prompt === "string" && /^SCOPED_WORK\r?\n\s*\S/.test(prompt.trim()) &&
    !/\bANALYSIS_ONLY\b/i.test(prompt)
}

function canUseTools(session) {
  if (session.metadata?.olympusAnalysisOnly) return false
  const mode = session.metadata?.olympusScopedKovan
  return session.agent === "kovan" ? !!session.id && mode === session.id : mode === undefined
}

const analysisOnly = text => typeof text === "string" && /^\s*ANALYSIS_ONLY\b/i.test(text)

async function isolate(ctx, child) {
  // Store the restriction in OpenCode before the first model turn. A later
  // server with no Olympus hooks must also reject tools, including new ones.
  const sessionID = child.id
  const permissions = [{ action: "*", resource: "*", effect: "deny" }]
  const metadata = { ...child.metadata, olympusAnalysisOnly: true }
  if (child.agent === "kovan") metadata.olympusScopedKovan = "analysis"
  await ctx.session.update({ sessionID, permissions, metadata })
  const saved = await ctx.session.get({ sessionID })
  if (saved.id !== sessionID || !saved.metadata?.olympusAnalysisOnly ||
      !isDeepStrictEqual(saved.permissions, permissions)) throw new Error(staleWorker)
}

async function installWorkerModes(ctx, sessionState) {
  // The native subagent tool inserts this prefix only on a new child.
  const opening = "You are a subagent spawned by another session.\n"
  await ctx.session.hook("prompt", async ({ sessionID, prompt }) => {
    const child = await ctx.session.get({ sessionID })
    const initial = prompt.text?.startsWith(opening)
    const task = initial ? prompt.text.slice(opening.length) : prompt.text
    const work = child.parentID && child.agent === "kovan" ? task : undefined
    const step = stepLimit(work)
    const limit = restriction(prompt.text, !child.parentID, step)
    if (!child.parentID && (!child.agent || child.agent === "kael")) {
      if (limit || child.metadata?.olympusEffect) {
        await ctx.session.update({ sessionID, metadata: { ...child.metadata, olympusEffect: limit ?? null } })
      }
      return
    }
    if (!workers.has(child.agent) || !child.parentID) return
    if (child.metadata?.olympusAnalysisOnly) throw new Error(staleWorker)
    if (child.agent === "kovan" && child.metadata?.olympusScopedKovan === sessionID) {
      if (initial || limit === "analysis") throw new Error(staleWorker)
      // Only a new scoped assignment from the same authority can replace
      // the prior step. Notifications and unmarked prompts keep it intact.
      const prior = child.metadata.olympusStep ?? null
      const next = scoped(work) ? step : prior
      if (!limit && next === prior) return
      const parent = await ctx.session.get({ sessionID: child.parentID })
      if (!compatible(parent, child, child.agent) || parent.metadata?.olympusEffect === "analysis") {
        throw new Error(staleWorker)
      }
      await ctx.session.update({ sessionID, metadata: { ...child.metadata, olympusStep: next,
        olympusAskEffect: limit === "ask" || !!child.metadata.olympusAskEffect } })
      return
    }
    if (!initial) return
    if (child.agent !== "kovan" && !analysisOnly(task)) return
    if (child.fork || child.time?.busy || child.metadata?.olympusScopedKovan !== undefined) throw new Error(staleWorker)
    const parent = await ctx.session.get({ sessionID: child.parentID })
    if (!compatible(parent, child, child.agent)) throw new Error(staleWorker)
    const limits = [limit, parent.metadata?.olympusEffect]
    if (analysisOnly(task) || limits.includes("analysis") || !scoped(task)) return isolate(ctx, child)
    await ctx.session.update({ sessionID, metadata: { ...child.metadata, olympusScopedKovan: sessionID,
      olympusAskEffect: limits.includes("ask"), olympusStep: step } })
  })
  await ctx.session.hook("context", async event => {
    if (!workers.has(event.agent)) return
    const child = await ctx.session.get({ sessionID: event.sessionID })
    if (!canUseTools(child)) {
      event.tools = {}
      event.system.push({ type: "text", text: "ANALYSIS_ONLY. Reason from supplied facts only. No tools or execution." })
    } else if (child.agent === "kovan") {
      const readOnly = child.metadata?.olympusStep?.read
      if (!child.metadata?.olympusStep) {
        const state = sessionState(child)
        const detail = state === "bound"
          ? ". Verified timeline for this child: available BEFORE its only session open, bound AFTER it. " +
            "This notice is refreshed after the call. OLYMPUS_SESSION was the successful result. " +
            "Continue workflow commands with that marker without reopening. " +
            "Submit each read or JSON pipeline alone. The native tool reports exit status. Never append PowerShell commands."
          : ""
        const diagnostic = state === "lost" ? " Stop without reopening."
          : ' Session reuse ("every shell call") applies ONLY to workflow commands. ' +
            'For readiness reuse current evidence or, if authorized, run exactly "evospec doctor" without any prefix or flags.'
        event.system.push({ type: "text", text: "Private EvoSpec binding: " + state + detail + diagnostic })
      }
      if (readOnly) event.tools = Object.fromEntries(Object.entries(event.tools).filter(([key]) => key === "read"))
      event.system.push({ type: "text", text: readOnly
        ? "SCOPED_WORK. Only Read is available for the one assigned path during this step."
        : "SCOPED_WORK. Follow the current assignment, user limits and native permissions. This mode grants nothing. If blocked, identify the specific missing authority or evidence." })
    }
  })
}

// A child gets a snapshot of session rules. Never merge rules or copy a grant
// into an existing session. Recheck native records even after a restart.
async function currentAuthority(ctx, event, executing) {
  const get = async sessionID => {
    if (!sessionID) throw new Error(staleWorker)
    const session = await ctx.session.get({ sessionID })
    if (session?.id !== sessionID) throw new Error(staleWorker)
    return session
  }
  try {
    const session = await get(event.sessionID)
    if (!canUseTools(session)) return false
    if (executing && session.agent !== event.agent) return false
    const parent = session.parentID ? await get(session.parentID) : undefined
    if (session.agent === "kovan" && parent?.metadata?.olympusEffect === "analysis") return false
    const action = executing ? event.tool : event.action
    const step = session.agent === "kovan" && session.metadata?.olympusStep
    if (step?.read && action !== "read") return false
    if (step?.command && (action === "execute" || action === "command")) return false
    if (executing && (step?.read || (step?.command && action === "shell"))) {
      const value = step.read ? event.input?.path : event.input?.command
      if (event.codemode === true || typeof value !== "string" || referenceKey(value) !== (step.read ?? step.command)) return false
    }
    // Session grants cannot route Build or Plan to Olympus, even by a saved child ID.
    if (executing && action === "subagent" && (session.agent === "build" || session.agent === "plan") &&
        olympusAgents.has(event.input?.agent)) return false
    // A new primary can be queried before any agent is selected.
    if (parent && (!parent.agent || !session.agent)) return false
    if (parent && (workers.has(session.agent) || session.agent === "atlas" ||
        parent.agent === "kael" || parent.agent === "atlas")) {
      if (action === "subagent" || !compatible(parent, session, event.agent ?? session.agent)) return false
    } else if (!parent && workers.has(session.agent)) {
      return false
    }
    if (executing && action === "subagent" && event.input?.sessionID) {
      if (analysisOnly(event.input.prompt)) return false
      const child = await get(event.input.sessionID)
      if (session.agent === "kael" && child.parentID === session.id && child.time?.busy &&
          (!child.time.idle || child.time.busy > child.time.idle)) throw new PendingWorker(waitForChild)
      if (!canUseTools(child) || (child.agent === "kovan" && !scoped(event.input.prompt))) return false
      if ((session.agent === "kael" || workers.has(child.agent) || child.agent === "atlas") &&
          !compatible(session, child, event.input.agent)) return false
    }
    // Native forks drop parentID. Follow the primary's origin even when
    // checking a child, so changing a fork's agent cannot restore access.
    let source = parent ?? session
    const seen = new Set([source.id])
    while (source.fork) {
      if (seen.size >= 32 || seen.has(source.fork.sessionID)) return false
      source = await get(source.fork.sessionID)
      if (source.parentID || workers.has(source.agent)) return false
      seen.add(source.id)
    }
    return true
  } catch (error) {
    if (error instanceof PendingWorker) throw error
    return false
  }
}

function compatible(parent, child, agent) {
  return parent.agent === "kael" && !parent.parentID && child.parentID === parent.id &&
    !child.fork && child.agent === agent && (workers.has(agent) || agent === "atlas") &&
    Array.isArray(parent.permissions ?? []) && isDeepStrictEqual(parent.permissions ?? [], child.permissions ?? [])
}

// OpenCode 2.6.7 can omit exit 0 from the model-facing shell text.
// Retain only call order and native outcomes, never commands or stdout.
function outcome(event) {
  if (event.status !== "completed" || !event.result) return "unknown"
  const { output, metadata } = event.result
  const code = output?.exitCode
  if (event.input?.background || output?.shellID || metadata?.background || metadata?.status === "running") return "pending"
  if (!Number.isSafeInteger(code) || (metadata?.exit != null && metadata.exit !== code)) return "unknown"
  return code
}

// Use only native results. Never open a path, copy patch text or retain
// file contents. Matching reads cover observed text, not the whole checkout.
function recordReviewEvidence(run, event) {
  const { tool, result, input, status } = event
  const relative = path => typeof path === "string" && path.length <= 256 &&
    !/[:\x00-\x1f]/.test(path) && !path.split(/[\\/]/).some(p => !p || p === ".." || p === ".")
  if (tool === "read" && event.codemode === false) {
    const path = input?.path
    const output = result?.output
    if (!relative(path)) return
    run.matches.delete(path)
    if (status !== "completed" || output?.type !== "text" || output.offset !== 1 ||
        input.limit != null || result.metadata?.truncated !== false || typeof output.content !== "string") return
    const digest = createHash("sha256").update(output.content).digest("hex")
    if (!run.started) {
      if (run.baseline.size < 32 && !run.baseline.has(path)) run.baseline.set(path, digest)
    } else if (run.baseline.has(path)) {
      run.matches.set(path, run.baseline.get(path) === digest)
    }
    return
  }
  if (event.codemode === false && ["glob", "grep", "list", "lsp"].includes(tool)) return
  run.started = true
  run.matches.clear()
  if (event.codemode !== false || !["edit", "patch", "write", "apply_patch", "shell"].includes(tool)) {
    run.incomplete = true
    return
  }
  if (tool === "shell") return
  const files = result?.metadata?.files
  if (status !== "completed" || !Array.isArray(files) || !files.length || result.metadata.truncated) {
    run.incomplete = true
    return
  }
  for (const file of files) {
    if (!relative(file?.file) || run.edits.length >= 32) {
      run.incomplete = true
      continue
    }
    run.edits.push({ path: file.file, afterShellCalls: run.omitted + run.calls.length })
  }
}

async function installShellReports(ctx) {
  const children = new Map()
  const reports = new Map()
  await ctx.tool.hook("execute.after", (event) => {
    if (event.agent === "kael" && event.tool === "subagent") {
      const child = event.status === "completed" && event.result?.metadata?.sessionID
      if (!child || !event.sessionID) return
      if (Array.isArray(event.result.content)) {
        const review = event.input?.agent === "kovan"
          ? " Vera starts immediately. Dispatch a dependent review only after reconciling Kovan's completion notice."
          : ""
        event.result.content.push({ type: "text", text: waitForChild + review })
      }
      if (event.input?.agent !== "kovan") return
      const expected = exactCommand(event.input.prompt)
      children.delete(child)
      children.set(child, { parent: event.sessionID, calls: [], omitted: 0,
        expected: expected ? referenceKey(expected) : undefined,
        edits: [], baseline: new Map(), matches: new Map() })
      if (children.size > 128) children.delete(children.keys().next().value)
      return
    }
    if (event.agent !== "kovan") return
    const run = children.get(event.sessionID)
    if (run) recordReviewEvidence(run, event)
    if (event.tool !== "shell" || event.codemode !== false) return
    const exit = outcome(event)
    if (run) {
      if (run.calls.length === 64) {
        run.calls.shift()
        run.omitted++
      }
      const call = { step: run.omitted + run.calls.length + 1, exit }
      if (run.expected && typeof event.input?.command === "string") {
        call.matchesExactCommand = referenceKey(event.input.command) === run.expected
        call.foregroundDefaultDirectory = Number.isSafeInteger(exit) &&
          event.input.background !== true && event.input.workdir == null
      }
      run.calls.push(call)
    }
    if (event.status === "completed" && Array.isArray(event.result?.content)) {
      if (run?.baseline.size && run.edits.length) {
        event.result.content.push({ type: "text", text:
          "If authorized, repeat the full native Read for any file required to stay unchanged after the final check." })
      }
      event.result.content.push({ type: "text", text: "Olympus shell exit: " + exit })
    }
  })

  await ctx.session.hook("context", (event) => {
    if (event.agent !== "kael") return
    // Replay a receipt only on its original notice, including provider retries.
    let latest = true
    for (let i = event.messages.length - 1; i >= 0; i--) {
      const message = event.messages[i]
      if (message.role !== "user") latest = false
      const meta = message.metadata
      if (meta?.source !== "subagent" || meta.agent !== "kovan" || !message.id || !Array.isArray(message.content)) continue
      const key = JSON.stringify([event.sessionID, meta.childID, message.id])
      if (latest && !reports.has(key)) {
        const run = children.get(meta.childID)
        if (!run || run.parent !== event.sessionID) continue
        children.delete(meta.childID)
        const outcomes = run.calls.length
          ? "\nOlympus Kovan shell report " + JSON.stringify({ omitted: run.omitted, calls: run.calls })
          : ""
        const stopped = run.blocked
          ? "\nKovan shell calls blocked before execution by the persistent effect check: " + run.blocked +
            ". These commands did not start and have no exit code. Report this without retrying."
          : ""
        const review = run.edits.length || run.incomplete || run.matches.size
          ? "\nIf reviewing with Vera, fill every review field (TASK_ID, ROLE, TASK, CONTEXT, OBJECTIVE, " +
            "SCOPE, DO_NOT_TOUCH, DEPENDENCIES, CONSTRAINTS, ACCEPTANCE_CRITERIA, VALIDATION, EXPECTED_OUTPUT). " +
            "Copy the relevant OpenCode results below into VALIDATION as native data, separate from worker claims." +
            "\nOlympus Kovan native review evidence " + JSON.stringify({
            edits: run.edits, incompleteEditMetadata: !!run.incomplete,
            beforeAfterText: Array.from(run.matches, ([path, equal]) => ({ path, equal })),
          }) : ""
        reports.set(key, stopped + review + outcomes)
        if (reports.size > 128) reports.delete(reports.keys().next().value)
      }
      const text = reports.get(key)
      if (text && !message.content.some(part => part.text === text)) message.content.push({ type: "text", text })
    }
  })
  return sessionID => {
    const run = children.get(sessionID)
    if (run) run.blocked = (run.blocked ?? 0) + 1
  }
}
