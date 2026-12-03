// OA242.C1: isolated experiment, not part of the installed Olympus runtime.

// Keep native execution/permission ownership in OpenCode; never spawn or kill OS processes here.

function validateDeadlineOptions(options) {
  // This spike is opt-in for one disposable mission, never a global policy.
  if (!options || typeof options !== "object" ||
      typeof options.rootSessionID !== "string" ||
      !/^ses_[A-Za-z0-9_-]+$/.test(options.rootSessionID) ||
      typeof options.directory !== "string" || !options.directory.trim() ||
      !Number.isSafeInteger(options.defaultTimeoutMs) || options.defaultTimeoutMs <= 0 ||
      !Number.isSafeInteger(options.maxTimeoutMs) ||
      options.maxTimeoutMs < options.defaultTimeoutMs ||
      options.maxTimeoutMs > 30 * 60 * 1000) {
    throw new Error("OA242_INVALID_FIXTURE_OPTIONS");
  }
  return Object.freeze({
    rootSessionID: options.rootSessionID,
    directory: options.directory,
    defaultTimeoutMs: options.defaultTimeoutMs,
    maxTimeoutMs: options.maxTimeoutMs,
  });
}

export function createDeadlineHook(context, options) {
  const config = validateDeadlineOptions(options);
  return async function beforeShell(event) {
    // Do not affect other tools, roles, root sessions, or missions.
    if (event.tool !== "shell" || !["nox", "kovan"].includes(event.agent)) return;
    const child = await context.session.get({ sessionID: event.sessionID });
    if (!child || child.id !== event.sessionID || child.agent !== event.agent) {
      throw new Error("OA242_CHILD_IDENTITY_UNCONFIRMED");
    }
    if (child.parentID !== config.rootSessionID) return;
    const root = await context.session.get({ sessionID: config.rootSessionID });
    if (!root || root.id !== config.rootSessionID || root.agent !== "kael" ||
        root.parentID != null || root.location?.directory !== config.directory ||
        child.location?.directory !== config.directory) {
      throw new Error("OA242_FIXTURE_OWNERSHIP_UNCONFIRMED");
    }

    // The V2.4.3 Code Mode shell schema cannot express background=true.
    // Refuse that route inside the fixture instead of inventing a deadline.
    if (event.codemode !== false) throw new Error("OA242_DIRECT_SHELL_REQUIRED");
    const input = event.input;
    if (!input || typeof input !== "object" || Array.isArray(input) ||
        typeof input.command !== "string" || !input.command.trim() ||
        (input.background !== undefined && typeof input.background !== "boolean") ||
        (input.workdir !== undefined && input.workdir !== config.directory)) {
      throw new Error("OA242_INVALID_FIXTURE_SHELL_INPUT");
    }
    const requested = input.timeout;
    if (requested !== undefined && (!Number.isSafeInteger(requested) || requested < 0)) {
      throw new Error("OA242_INVALID_TIMEOUT");
    }
    // Zero is unbounded for a native background shell. Give it a finite,
    // explicit budget, but never silently shorten a requested longer operation.
    const timeout = requested === undefined || requested === 0
      ? config.defaultTimeoutMs : requested;
    if (timeout > config.maxTimeoutMs) throw new Error("OA242_TIMEOUT_EXCEEDS_FIXTURE_BUDGET");

    // Use the original native shell tool and preserve the command and workdir.
    // Explicit background + positive timeout is the runtime's hard-stop path.
    // This intentionally changes foreground return semantics in the spike.
    event.input = { ...input, background: true, timeout };
  };
}

export async function setupDeadlineSpike(context) {
  const options = validateDeadlineOptions(context.options);
  // The isolated operator passes the exact npm stable V2 version verified
  // by the harness. Equality is an activation gate, not native qualification.
  const expectedRuntime = context.options.runtimeVersion;
  if (typeof expectedRuntime !== "string" ||
      !/^2\.\d+\.\d+$/.test(expectedRuntime) ||
      context.app?.version !== expectedRuntime ||
      context.location?.directory !== options.directory) {
    throw new Error("OA242_FIXTURE_RUNTIME_UNQUALIFIED");
  }
  await context.tool.hook("execute.before", createDeadlineHook(context, options));
}

export default { id: "olympus.oa242-native-deadline-spike", setup: setupDeadlineSpike };

