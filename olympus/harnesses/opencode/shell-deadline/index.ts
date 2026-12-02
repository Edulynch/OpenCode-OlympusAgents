import { execFileSync } from "node:child_process"
import { lstatSync, readFileSync, realpathSync } from "node:fs"
import path from "node:path"

export const DEFAULT_TIMEOUT_MS = 120_000
export const DEFAULT_MAX_TIMEOUT_MS = 1_800_000
export const ABSOLUTE_MAX_TIMEOUT_MS = 86_400_000
export const ENROLLMENT_FILE = "olympus-shell-deadline.json"

const MAX_ENROLLMENT_BYTES = 4096
const OPTION_KEYS = new Set(["enabled", "defaultTimeoutMs", "maxTimeoutMs"])

function isPositiveSafeInteger(value) {
  return Number.isSafeInteger(value) && value > 0
}

function canonicalPath(value, field) {
  if (typeof value !== "string" || !value || value.includes("\0") || !path.isAbsolute(value)) {
    throw new Error(`OA242_INVALID_${field}`)
  }
  try {
    return path.normalize(realpathSync.native(path.resolve(value)))
  } catch {
    throw new Error(`OA242_INVALID_${field}`)
  }
}

function samePath(left, right) {
  if (process.platform === "win32") return left.toLowerCase() === right.toLowerCase()
  return left === right
}

function identifyWorktree(projectRoot) {
  let output
  try {
    output = execFileSync("git", ["rev-parse", "--show-toplevel", "--absolute-git-dir"], {
      cwd: projectRoot,
      encoding: "utf8",
      timeout: 2000,
      windowsHide: true,
      stdio: ["ignore", "pipe", "ignore"],
    })
  } catch (error) {
    if (error?.code === "ENOENT") throw new Error("OA242_GIT_COMMAND_UNAVAILABLE")
    if (error?.code === "ETIMEDOUT") throw new Error("OA242_GIT_IDENTITY_TIMEOUT")
    if (typeof error?.status === "number") throw new Error("OA242_GIT_WORKTREE_IDENTITY_FAILED")
    throw new Error("OA242_GIT_IDENTITY_UNAVAILABLE")
  }

  const lines = output.trimEnd().split(/\r?\n/)
  if (lines.length !== 2 || lines.some((line) => !line)) {
    throw new Error("OA242_INVALID_GIT_WORKTREE_IDENTITY")
  }
  const root = canonicalPath(lines[0], "GIT_ROOT")
  const gitDir = canonicalPath(lines[1], "GIT_DIRECTORY")
  if (!samePath(root, projectRoot)) throw new Error("OA242_ACTIVE_DIRECTORY_IS_NOT_WORKTREE_ROOT")
  return { projectRoot: root, gitDir }
}

function validateEnrollment(worktree) {
  const markerPath = path.join(worktree.gitDir, ENROLLMENT_FILE)
  let stat
  try {
    stat = lstatSync(markerPath)
  } catch (error) {
    if (error?.code === "ENOENT") {
      throw new Error(`OA242_WORKTREE_NOT_ENROLLED: create ${markerPath} as a regular JSON file with ${JSON.stringify({
        version: 1,
        enabled: true,
        projectRoot: worktree.projectRoot,
      })}`)
    }
    throw new Error(`OA242_ENROLLMENT_UNREADABLE: ${markerPath}`)
  }
  if (!stat.isFile() || stat.isSymbolicLink() || stat.size > MAX_ENROLLMENT_BYTES) {
    throw new Error(`OA242_INVALID_ENROLLMENT_FILE: ${markerPath} must be a regular JSON file no larger than ${MAX_ENROLLMENT_BYTES} bytes`)
  }

  let marker
  try {
    if (!samePath(path.dirname(canonicalPath(markerPath, "ENROLLMENT_FILE")), worktree.gitDir)) {
      throw new Error("redirected")
    }
    const content = readFileSync(markerPath)
    if (content.byteLength > MAX_ENROLLMENT_BYTES) throw new Error("oversized")
    marker = JSON.parse(content.toString("utf8"))
  } catch {
    throw new Error(`OA242_INVALID_ENROLLMENT_FILE: repair ${markerPath}; expected version 1, enabled true, and this worktree's canonical projectRoot`)
  }

  const keys = marker && typeof marker === "object" && !Array.isArray(marker)
    ? Object.keys(marker).sort()
    : []
  if (keys.join(",") !== "enabled,projectRoot,version" ||
      marker.version !== 1 || marker.enabled !== true ||
      typeof marker.projectRoot !== "string") {
    throw new Error(`OA242_UNSUPPORTED_ENROLLMENT: repair ${markerPath}; expected only version 1, enabled true, and projectRoot`)
  }

  let enrolledRoot
  try {
    enrolledRoot = canonicalPath(marker.projectRoot, "ENROLLMENT_PROJECT_ROOT")
  } catch {
    throw new Error(`OA242_INVALID_ENROLLMENT_PROJECT_ROOT: repair ${markerPath} with the canonical root ${worktree.projectRoot}`)
  }
  if (!samePath(enrolledRoot, worktree.projectRoot)) {
    throw new Error(`OA242_ENROLLMENT_ROOT_MISMATCH: ${markerPath} names ${marker.projectRoot}; update it for ${worktree.projectRoot}`)
  }
}

export function validateShellDeadlineOptions(options) {
  if (!options || typeof options !== "object" || Array.isArray(options) ||
      options.enabled !== true) {
    throw new Error("OA242_INVALID_DEADLINE_OPTIONS")
  }
  const unsupported = Object.keys(options).find((key) => !OPTION_KEYS.has(key))
  if (unsupported) throw new Error(`OA242_UNSUPPORTED_DEADLINE_OPTION: ${unsupported}`)

  const defaultTimeoutMs = options.defaultTimeoutMs === undefined
    ? DEFAULT_TIMEOUT_MS : options.defaultTimeoutMs
  const maxTimeoutMs = options.maxTimeoutMs === undefined
    ? DEFAULT_MAX_TIMEOUT_MS : options.maxTimeoutMs
  if (!isPositiveSafeInteger(defaultTimeoutMs) ||
      !isPositiveSafeInteger(maxTimeoutMs) ||
      maxTimeoutMs > ABSOLUTE_MAX_TIMEOUT_MS ||
      defaultTimeoutMs > maxTimeoutMs) {
    throw new Error("OA242_INVALID_DEADLINE_OPTIONS")
  }
  return Object.freeze({ enabled: true, defaultTimeoutMs, maxTimeoutMs })
}

export function createShellDeadlineHook(options) {
  const config = validateShellDeadlineOptions(options)
  return (event) => {
    if (event?.tool !== "shell") return
    if (event.codemode !== false) throw new Error("OA242_DIRECT_SHELL_REQUIRED")
    const input = event.input
    if (!input || typeof input !== "object" || Array.isArray(input) ||
        typeof input.command !== "string" || !input.command.trim() ||
        (input.background !== undefined && typeof input.background !== "boolean")) {
      throw new Error("OA242_INVALID_SHELL_INPUT")
    }

    const timeout = Object.prototype.hasOwnProperty.call(input, "timeout")
      ? input.timeout : config.defaultTimeoutMs
    if (!isPositiveSafeInteger(timeout)) throw new Error("OA242_INVALID_TIMEOUT")
    if (timeout > config.maxTimeoutMs) throw new Error("OA242_TIMEOUT_EXCEEDS_PROJECT_BUDGET")
    event.input = { ...input, background: true, timeout }
  }
}

function warn(context, message) {
  const target = context?.location?.project?.directory
  console.warn(`OA242_SHELL_DEADLINE_INACTIVE [target=${typeof target === "string" ? target : "unknown"}]: ${message}`)
}

export async function setupShellDeadline(context) {
  const options = context?.options
  if (options?.enabled === false) return
  if (options === undefined || options === null) {
    warn(context, "plugin options are absent; register this plugin in the project's local OpenCode config and set enabled=true")
    return
  }

  let config
  try {
    config = validateShellDeadlineOptions(options)
  } catch (error) {
    warn(context, error.message)
    return
  }

  let worktree
  try {
    const activeRoot = canonicalPath(context?.location?.project?.directory, "ACTIVE_PROJECT_ROOT")
    worktree = identifyWorktree(activeRoot)
    validateEnrollment(worktree)
  } catch (error) {
    warn(context, error.message)
    return
  }

  try {
    await context.tool.hook("execute.before", createShellDeadlineHook({
      enabled: config.enabled,
      defaultTimeoutMs: config.defaultTimeoutMs,
      maxTimeoutMs: config.maxTimeoutMs,
    }))
  } catch (error) {
    warn(context, `OA242_HOOK_REGISTRATION_FAILED: ${error.message}`)
  }
}

export default { id: "olympus.shell-deadline", setup: setupShellDeadline }
