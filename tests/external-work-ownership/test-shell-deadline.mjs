// Deterministic production hook and worktree-consent checks; no OpenCode process is started.

import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtemp, mkdir, readFile, rm, symlink, writeFile } from "node:fs/promises";
import { realpathSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const sourcePath = fileURLToPath(new URL(
  "../../olympus/harnesses/opencode/shell-deadline/index.ts",
  import.meta.url,
));
const source = await readFile(sourcePath, "utf8");
const moduleUrl = `data:text/javascript;base64,${Buffer.from(source).toString("base64")}`;
const deadline = await import(moduleUrl);
assert.equal(deadline.default.id, "olympus.shell-deadline");
assert.equal(deadline.ENROLLMENT_FILE, "olympus-shell-deadline.json");

const options = { enabled: true };
const validOptions = {
  enabled: true,
  defaultTimeoutMs: 120_000,
  maxTimeoutMs: 1_800_000,
};
assert.deepEqual(deadline.validateShellDeadlineOptions(options), {
  enabled: true,
  defaultTimeoutMs: 120_000,
  maxTimeoutMs: 1_800_000,
});
assert.equal(deadline.validateShellDeadlineOptions({
  ...validOptions,
  defaultTimeoutMs: 86_400_000,
  maxTimeoutMs: 86_400_000,
}).defaultTimeoutMs, 86_400_000);

for (const invalid of [
  undefined,
  null,
  [],
  {},
  { enabled: false },
  { ...validOptions, projectRoot: "C:/mutable-option-is-not-consent" },
  { ...validOptions, defaultTimeoutMs: 0 },
  { ...validOptions, defaultTimeoutMs: -1 },
  { ...validOptions, defaultTimeoutMs: 1.5 },
  { ...validOptions, defaultTimeoutMs: "120000" },
  { ...validOptions, defaultTimeoutMs: null },
  { ...validOptions, defaultTimeoutMs: Number.NaN },
  { ...validOptions, defaultTimeoutMs: Number.POSITIVE_INFINITY },
  { ...validOptions, defaultTimeoutMs: Number.MAX_SAFE_INTEGER + 1 },
  { ...validOptions, defaultTimeoutMs: 2_000_000, maxTimeoutMs: 1_999_999 },
  { ...validOptions, maxTimeoutMs: 0 },
  { ...validOptions, maxTimeoutMs: 1.5 },
  { ...validOptions, maxTimeoutMs: "1800000" },
  { ...validOptions, maxTimeoutMs: Number.POSITIVE_INFINITY },
  { ...validOptions, maxTimeoutMs: Number.MAX_SAFE_INTEGER + 1 },
  { ...validOptions, maxTimeoutMs: 86_400_001 },
]) {
  assert.throws(() => deadline.validateShellDeadlineOptions(invalid));
}

const hook = deadline.createShellDeadlineHook(validOptions);
const originalInput = {
  command: "echo fixture",
  background: false,
  workdir: "C:/other-working-directory",
  description: "preserved",
  env: { FIXTURE: "yes" },
};
const shellEvent = { tool: "shell", codemode: false, input: originalInput };
hook(shellEvent);
assert.deepEqual(shellEvent.input, {
  ...originalInput,
  background: true,
  timeout: 120_000,
});
assert.deepEqual(originalInput, {
  command: "echo fixture",
  background: false,
  workdir: "C:/other-working-directory",
  description: "preserved",
  env: { FIXTURE: "yes" },
}, "the hook does not mutate the caller's input object");

const explicit = {
  tool: "shell",
  codemode: false,
  input: { command: "echo explicit", timeout: 1_800_000, background: true },
};
hook(explicit);
assert.equal(explicit.input.timeout, 1_800_000, "explicit budget boundary is preserved");
assert.equal(explicit.input.background, true);

const unrelated = { tool: "read", input: { path: "fixture.txt" } };
hook(unrelated);
assert.deepEqual(unrelated, { tool: "read", input: { path: "fixture.txt" } });
assert.throws(() => hook({
  tool: "shell",
  codemode: true,
  input: { command: "echo Code Mode" },
}), { message: "OA242_DIRECT_SHELL_REQUIRED" });
assert.throws(() => hook({
  tool: "shell",
  input: { command: "echo unmarked" },
}), { message: "OA242_DIRECT_SHELL_REQUIRED" });

for (const timeout of [0, -1, 1.5, "1000", null, Number.NaN,
  Number.POSITIVE_INFINITY, Number.MAX_SAFE_INTEGER + 1, 1_800_001]) {
  const input = { command: "echo invalid", timeout };
  assert.throws(() => hook({ tool: "shell", codemode: false, input }), (error) =>
    error.message === (timeout === 1_800_001
      ? "OA242_TIMEOUT_EXCEEDS_PROJECT_BUDGET" : "OA242_INVALID_TIMEOUT"));
}
assert.throws(() => hook({
  tool: "shell",
  codemode: false,
  input: { command: "echo invalid", timeout: undefined },
}), { message: "OA242_INVALID_TIMEOUT" });
for (const input of [
  null,
  [],
  { command: "" },
  { command: "echo", background: "false" },
]) {
  assert.throws(() => hook({ tool: "shell", codemode: false, input }), {
    message: "OA242_INVALID_SHELL_INPUT",
  });
}

const tempRoot = await mkdtemp(path.join(os.tmpdir(), "oa242-shell-deadline-"));
try {
  const git = (...args) => execFileSync("git", args, {
    encoding: "utf8",
    stdio: ["ignore", "pipe", "pipe"],
  }).trim();
  const initRepo = async (root) => {
    await mkdir(root, { recursive: true });
    git("init", "--quiet", root);
    return realpathSync.native(root);
  };
  const worktreeInfo = (root) => {
    const lines = execFileSync("git", [
      "-C", root, "rev-parse", "--show-toplevel", "--absolute-git-dir",
    ], { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] }).trimEnd().split(/\r?\n/);
    assert.equal(lines.length, 2, "Git reports the worktree root and worktree-specific git dir");
    return {
      projectRoot: realpathSync.native(lines[0]),
      gitDir: realpathSync.native(lines[1]),
    };
  };
  const enroll = async (root, changes = {}) => {
    const identity = worktreeInfo(root);
    const marker = {
      version: 1,
      enabled: true,
      projectRoot: identity.projectRoot,
      ...changes,
    };
    const markerPath = path.join(identity.gitDir, deadline.ENROLLMENT_FILE);
    await writeFile(markerPath, JSON.stringify(marker), "utf8");
    return { ...identity, markerPath };
  };
  const makeContext = (config, directory) => {
    const registrations = [];
    return {
      registrations,
      value: {
        options: config,
        location: { project: { directory } },
        tool: {
          async hook(name, callback) { registrations.push({ name, callback }); },
        },
      },
    };
  };
  const start = async (config, directory) => {
    const result = makeContext(config, directory);
    const warnings = [];
    const oldWarn = console.warn;
    console.warn = (message) => warnings.push(String(message));
    try {
      await deadline.setupShellDeadline(result.value);
    } finally {
      console.warn = oldWarn;
    }
    return { ...result, warnings };
  };

  const parentRoot = await initRepo(path.join(tempRoot, "parent"));
  const parentIdentity = worktreeInfo(parentRoot);
  const parentAbsent = await start(options, parentRoot);
  assert.equal(parentAbsent.registrations.length, 0, "no consent means no hook");
  assert.match(parentAbsent.warnings[0], /OA242_WORKTREE_NOT_ENROLLED/);
  assert.match(parentAbsent.warnings[0], new RegExp(parentRoot.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));

  const parentEnrollment = await enroll(parentRoot);
  const parentOwn = await start(options, parentRoot);
  assert.equal(parentOwn.registrations.length, 1, "valid own physical-worktree consent registers once");
  assert.equal(parentOwn.registrations[0].name, "execute.before");

  if (process.platform === "win32") {
    const caseAlias = parentRoot.replace(/[a-z]/gi, (letter) => letter.toUpperCase());
    const caseMatched = await start(options, caseAlias);
    assert.equal(caseMatched.registrations.length, 1, "Windows root comparison is case-insensitive after canonicalization");
  }
  const pathAlias = path.join(tempRoot, "parent-alias");
  await symlink(parentRoot, pathAlias, process.platform === "win32" ? "junction" : "dir");
  const aliasMatched = await start(options, pathAlias);
  assert.equal(aliasMatched.registrations.length, 1, "filesystem aliases resolve to the enrolled physical worktree");

  const childRoot = path.join(parentRoot, "inherited-child");
  git("-C", parentRoot, "config", "user.name", "OA242 fixture");
  git("-C", parentRoot, "config", "user.email", "oa242-fixture@example.invalid");
  git("-C", parentRoot, "commit", "--allow-empty", "--quiet", "-m", "fixture");
  git("-C", parentRoot, "worktree", "add", "--quiet", "--detach", childRoot, "HEAD");
  const childAbsent = await start(options, childRoot);
  assert.equal(childAbsent.registrations.length, 0, "inherited plugin options do not enroll another worktree");
  assert.match(childAbsent.warnings[0], /OA242_WORKTREE_NOT_ENROLLED/);
  const childEnrollment = await enroll(childRoot);
  assert.notEqual(childEnrollment.gitDir, parentEnrollment.gitDir, "linked worktree has its own Git administrative directory");
  const childOwn = await start(options, childRoot);
  assert.equal(childOwn.registrations.length, 1, "child worktree's own consent enables inherited project registration");

  const foreignRoot = await initRepo(path.join(tempRoot, "foreign"));
  const foreignAbsent = await start(options, foreignRoot);
  assert.equal(foreignAbsent.registrations.length, 0, "foreign repository stays un-enrolled");
  assert.match(foreignAbsent.warnings[0], /target=.*foreign/);
  await enroll(foreignRoot, { projectRoot: parentRoot });
  const foreignCopiedMarker = await start(options, foreignRoot);
  assert.equal(foreignCopiedMarker.registrations.length, 0, "consent naming another physical root is rejected");
  assert.match(foreignCopiedMarker.warnings[0], /OA242_ENROLLMENT_ROOT_MISMATCH/);

  const plainRoot = path.join(tempRoot, "not-a-repository");
  await mkdir(plainRoot);
  const noGitIdentity = await start(options, plainRoot);
  assert.equal(noGitIdentity.registrations.length, 0, "a non-Git project does not activate the hook");
  assert.match(noGitIdentity.warnings[0], /OA242_GIT_WORKTREE_IDENTITY_FAILED/);

  await writeFile(parentEnrollment.markerPath, "{not-json", "utf8");
  const malformed = await start(options, parentRoot);
  assert.equal(malformed.registrations.length, 0, "malformed marker fails closed without startup denial");
  assert.match(malformed.warnings[0], /OA242_INVALID_ENROLLMENT_FILE/);

  await writeFile(parentEnrollment.markerPath, JSON.stringify({
    version: 2,
    enabled: true,
    projectRoot: parentRoot,
  }), "utf8");
  const unsupported = await start(options, parentRoot);
  assert.equal(unsupported.registrations.length, 0, "unsupported marker version fails closed");
  assert.match(unsupported.warnings[0], /OA242_UNSUPPORTED_ENROLLMENT/);

  const nestedPath = path.join(childRoot, "nested");
  await mkdir(nestedPath);
  const nestedDirectory = await start(options, nestedPath);
  assert.equal(nestedDirectory.registrations.length, 0, "a subdirectory is not substituted for the active worktree root");
  assert.match(nestedDirectory.warnings[0], /OA242_ACTIVE_DIRECTORY_IS_NOT_WORKTREE_ROOT/);

  const invalidOptions = await start({ ...options, projectRoot: parentRoot }, parentRoot);
  assert.equal(invalidOptions.registrations.length, 0, "mutable plugin options cannot supply enrollment");
  assert.match(invalidOptions.warnings[0], /OA242_UNSUPPORTED_DEADLINE_OPTION/);

  const disabled = await start({ enabled: false, defaultTimeoutMs: 0 }, parentRoot);
  assert.equal(disabled.registrations.length, 0, "disabled plugin remains open and registers no hook");
  assert.equal(disabled.warnings.length, 0);

  const unconfigured = await start(undefined, parentRoot);
  assert.equal(unconfigured.registrations.length, 0, "unconfigured plugin registers no hook");
  assert.match(unconfigured.warnings[0], /target=/, "inactive diagnostics identify their target");
  assert.equal(parentIdentity.projectRoot, parentRoot);
} finally {
  await rm(tempRoot, { recursive: true, force: true });
}

console.log("OA242_C4_HOOK_CONTRACT: PASS (budgets, direct shell, physical Git worktree consent, inherited/foreign/malformed activation; native behavior NOT_RUN)");
