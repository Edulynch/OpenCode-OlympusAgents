// Deterministic hook contract checks; no OpenCode process or model is started.

import { createDeadlineHook, setupDeadlineSpike } from "./native-deadline-prototype.mjs";

// Exercise option validation via the same exported hook factory.

function validateDeadlineOptions(options) { createDeadlineHook({}, options); }

async function runDeadlineChecks() {
  const directory = "C:/disposable-oa242";
  const options = {
    rootSessionID: "ses_fixture_root",
    directory,
    defaultTimeoutMs: 1500,
    maxTimeoutMs: 5000,
  };
  const session = (id, agent, parentID, path = directory) => ({
    id, agent, parentID, location: { directory: path },
  });
  const records = new Map([
    ["ses_fixture_root", session("ses_fixture_root", "kael", undefined)],
    ["ses_fixture_nox", session("ses_fixture_nox", "nox", "ses_fixture_root")],
    ["ses_fixture_kovan", session("ses_fixture_kovan", "kovan", "ses_fixture_root")],
    ["ses_foreign_nox", session("ses_foreign_nox", "nox", "ses_foreign_root")],
    ["ses_wrong_role", session("ses_wrong_role", "vera", "ses_fixture_root")],
    ["ses_wrong_location", session("ses_wrong_location", "nox", "ses_fixture_root", "C:/unrelated")],
  ]);
  let lookups = 0;
  const context = {
    session: {
      async get({ sessionID }) {
        lookups++;
        const found = records.get(sessionID);
        if (!found) throw new Error("FIXTURE_SESSION_NOT_FOUND");
        return found;
      },
    },
  };
  const hook = createDeadlineHook(context, options);
  const event = (input, overrides = {}) => ({
    tool: "shell", agent: "nox", sessionID: "ses_fixture_nox", codemode: false,
    input, ...overrides,
  });
  const results = [];
  function check(condition, name) {
    if (!condition) throw new Error(`FAIL: ${name}`);
    results.push(name);
  }
  async function rejects(action, reason, name) {
    try {
      await action();
    } catch (error) {
      check(error.message === reason, name);
      return;
    }
    throw new Error(`FAIL: ${name} did not reject`);
  }
  const command = "fixture-command";
  for (const [name, input, expected] of [
    ["foreground_default", { command }, 1500],
    ["foreground_explicit", { command, background: false, timeout: 1000 }, 1000],
    ["background_default", { command, background: true }, 1500],
    ["background_zero", { command, background: true, timeout: 0 }, 1500],
    ["background_explicit", { command, background: true, timeout: 3000, workdir: directory }, 3000],
    ["budget_boundary", { command, timeout: 5000 }, 5000],
  ]) {
    const current = event(input);
    const before = JSON.stringify(input);
    await hook(current);
    check(current.input.background === true && current.input.timeout === expected &&
      current.input.command === command && current.input.workdir === input.workdir &&
      JSON.stringify(input) === before, name);
  }
  const kovan = event({ command }, { agent: "kovan", sessionID: "ses_fixture_kovan" });
  await hook(kovan);
  check(kovan.input.background === true && kovan.input.timeout === 1500, "kovan_owned_child");
  const foreign = event({ command }, { sessionID: "ses_foreign_nox" });
  const foreignInput = foreign.input;
  await hook(foreign);
  check(foreign.input === foreignInput, "foreign_mission_unchanged");
  const beforeOther = lookups;
  for (const overrides of [{ tool: "read" }, { agent: "build" }, { agent: "kael" }]) {
    const current = event({ command }, overrides);
    const original = current.input;
    await hook(current);
    check(current.input === original && lookups === beforeOther,
      `unrelated_${overrides.tool ?? overrides.agent}`);
  }
  await rejects(() => hook(event({ command }, { codemode: true })),
    "OA242_DIRECT_SHELL_REQUIRED", "codemode_refused");
  await rejects(() => hook(event({ command, timeout: 5001 })),
    "OA242_TIMEOUT_EXCEEDS_FIXTURE_BUDGET", "over_budget_refused");
  for (const [name, timeout] of [["negative", -1], ["fractional", 1.5], ["string", "1000"], ["nonfinite", Infinity]]) {
    await rejects(() => hook(event({ command, timeout })), "OA242_INVALID_TIMEOUT", `invalid_${name}`);
  }
  await rejects(() => hook(event({ command, workdir: "C:/unrelated" })),
    "OA242_INVALID_FIXTURE_SHELL_INPUT", "foreign_workdir_refused");
  await rejects(() => hook(event({ command, background: "false" })),
    "OA242_INVALID_FIXTURE_SHELL_INPUT", "invalid_background_refused");
  await rejects(() => hook(event({ command }, { sessionID: "ses_wrong_role" })),
    "OA242_CHILD_IDENTITY_UNCONFIRMED", "child_role_mismatch");
  await rejects(() => hook(event({ command }, { sessionID: "ses_wrong_location" })),
    "OA242_FIXTURE_OWNERSHIP_UNCONFIRMED", "child_location_mismatch");
  await rejects(() => hook(event({ command }, { sessionID: "ses_missing" })),
    "FIXTURE_SESSION_NOT_FOUND", "missing_session_refused");
  records.set("ses_fixture_root", session("ses_fixture_root", "build", undefined));
  await rejects(() => hook(event({ command })),
    "OA242_FIXTURE_OWNERSHIP_UNCONFIRMED", "root_role_mismatch");
  records.set("ses_fixture_root", session("ses_fixture_root", "kael", undefined));
  await rejects(async () => validateDeadlineOptions({ ...options, defaultTimeoutMs: 0 }),
    "OA242_INVALID_FIXTURE_OPTIONS", "invalid_config_refused");
  let registered = 0;
  const pluginContext = {
    ...context, options: { ...options, runtimeVersion: "2.4.3" },
    app: { version: "2.4.3" }, location: { directory },
    tool: { async hook(name, callback) {
      if (name !== "execute.before" || typeof callback !== "function") throw new Error("FIXTURE_HOOK_WRONG");
      registered++;
    } },
  };
  await setupDeadlineSpike(pluginContext);
  check(registered === 1, "register_exactly_one_before_hook");
  await rejects(() => setupDeadlineSpike({ ...pluginContext, app: { version: "2.5.0" } }),
    "OA242_FIXTURE_RUNTIME_UNQUALIFIED", "other_runtime_refused");
  await rejects(() => setupDeadlineSpike({ ...pluginContext, location: { directory: "C:/unrelated" } }),
    "OA242_FIXTURE_RUNTIME_UNQUALIFIED", "other_location_refused");
  for (const [name, runtimeVersion] of [
    ["missing", undefined],
    ["beta", "2.4.4-beta.1"],
    ["wrong_major", "3.0.0"],
    ["not_exact", "2.4"],
  ]) {
    await rejects(() => setupDeadlineSpike({
      ...pluginContext, options: { ...options, runtimeVersion }, app: { version: runtimeVersion },
    }), "OA242_FIXTURE_RUNTIME_UNQUALIFIED", `invalid_runtime_${name}_refused`);
  }
  check(registered === 1, "no_registration_on_invalid_setup");
  await setupDeadlineSpike({
    ...pluginContext, options: { ...options, runtimeVersion: "2.4.4" }, app: { version: "2.4.4" },
  });
  check(registered === 2, "next_stable_runtime_exact_match");
  await rejects(() => setupDeadlineSpike({
    ...pluginContext, options: { ...options, runtimeVersion: "2.4.4" },
  }), "OA242_FIXTURE_RUNTIME_UNQUALIFIED", "stale_native_runtime_refused");
  check(registered === 2, "no_registration_on_stale_runtime");
  return results;
}

const results = await runDeadlineChecks();

for (const name of results) console.log(`${name}: PASS`);

console.log(`OA242_C1_HOOK_CONTRACT: PASS (${results.length} checks; native behavior NOT_RUN)`);

