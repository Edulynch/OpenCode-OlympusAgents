"""Local Codex App Server transport for the opt-in Windows development workflow."""

from collections import deque
from contextlib import contextmanager
import hashlib
import json
from itertools import islice
import os
from pathlib import Path
import queue
import shutil
import subprocess
import threading
import time

from .changes import WorkError
from .work_access import account_event, subscription
from .work_session import MODEL, require


VERSION = "0.179.0"
WINDOWS_SHA256 = "a6820f2e507da17ca63f7d27b0ab1dae8481895f99f8f3192924c6c0fddd2213"


def binary():
    # The native event contract is qualified against one Windows build.
    require(os.name == "nt", "Running a task requires the qualified Windows Codex CLI.")
    found = shutil.which("codex.exe", path=os.environ["PATH"])
    require(found, "Install Codex CLI 0.179.0 for Windows first.")
    exe = Path(found).resolve(strict=True)
    verify_binary(exe)
    return exe


def verify_binary(exe):
    with exe.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == WINDOWS_SHA256,
                "Unrecognized Codex executable. This preview requires the tested Windows 0.179.0 build.")


def profile(renderer, *, create=False):
    location = os.environ.get("LOCALAPPDATA", "")
    require(os.name == "nt" and Path(location).is_absolute(), "A local Windows profile is required.")
    home = Path(location) / "OlympusAgents" / "codex-work"
    renderer._validate_output_path(home, directory=True)
    if create:
        home.mkdir(parents=True, exist_ok=True)
    require(home.is_dir(), "Run olympus codex login --execute to sign in to the separate work profile.")
    for name in ("config.toml", "AGENTS.md", "AGENTS.override.md", "hooks.json", "agents",
                 "rules", ".codex", "plugins", "instructions.md"):
        require(not os.path.lexists(home / name), "Unexpected configuration in the isolated work profile.")
    skills = home / "skills"
    renderer._validate_output_path(skills / ".system", directory=True)
    if skills.exists():
        require(all(item.name == ".system" for item in skills.iterdir()),
                "Unexpected custom skill in the isolated work profile.")
    renderer._validate_output_path(home / "auth.json", directory=False)
    return home


def environment(home, lab):
    env = {k: v for k, v in os.environ.items() if k.upper() in {
        "SYSTEMROOT", "WINDIR", "PATH", "PATHEXT", "SYSTEMDRIVE", "COMSPEC",
        "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE", "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMDATA"}}
    for key in ("USERPROFILE", "LOCALAPPDATA", "APPDATA", "TEMP"):
        directory = lab / key
        directory.mkdir()
        env[key] = str(directory)
    env.update(HOME=env["USERPROFILE"], TMP=env["TEMP"], CODEX_HOME=str(home),
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, NO_COLOR="1")
    return env


def options(values):
    return [arg for pair in values.items() for arg in ("-c", "=".join(pair))]


AUTH = {"forced_login_method": '"chatgpt"', "cli_auth_credentials_store": '"file"'}
DISABLED_FEATURES = ("shell_tool", "apps", "plugins", "memories", "request_permissions_tool")


def authenticate(action, renderer, lab):
    exe = binary()
    home = profile(renderer, create=action == "login")
    result = subprocess.run([str(exe), action, *options(AUTH)], env=environment(home, lab), cwd=lab)
    require(result.returncode == 0, "The native Codex account command did not complete.")


def settings(project):
    return {**AUTH, "model": json.dumps(MODEL), "model_reasoning_effort": '"low"',
            "model_provider": '"openai"', "default_permissions": '"scope"', "approval_policy": '"never"',
            "web_search": '"disabled"', "check_for_update_on_startup": "false", "analytics.enabled": "false",
            "projects": "{" + json.dumps(str(project)) + '={trust_level="trusted"}}',
            "windows.sandbox": '"mxc"', "agents.max_depth": "1", "agents.max_concurrent_threads_per_session": "2",
            "permissions.scope.filesystem": '{":minimal"="read",":workspace_roots"="read"}',
            "features.multi_agent_v2": "{enabled=true,disable_direct_message=true}",
            "features.multi_agent_v2_dynamic_tools": "true",
            **{"features." + name: "false" for name in DISABLED_FEATURES}}


class Client:
    budget = None

    def __init__(self, process, deadline):
        self.process = process
        self.deadline = deadline
        self.pending = deque()
        self.messages = queue.Queue()
        self.number = 0
        self.owner = None

    def pump(self):
        try:
            for line in self.process.stdout:
                self.messages.put(json.loads(line))
        except (OSError, ValueError, RecursionError):
            pass
        finally:
            self.messages.put(None)

    def receive(self):
        try:
            left = self.deadline - time.monotonic()
            if left <= 0:
                raise queue.Empty
            if self.budget:
                while True:
                    halt = self.budget.root / "halt"
                    if halt.exists():
                        raise WorkError("Budget stopped: " + halt.read_text())
                    try:
                        event = self.messages.get(timeout=min(.1, left))
                        break
                    except queue.Empty:
                        left = self.deadline - time.monotonic()
                        if left <= 0:
                            raise
            else:
                event = self.messages.get(timeout=left)
        except queue.Empty as exc:
            raise WorkError("Timed out waiting for Codex. No patch exported.") from exc
        require(isinstance(event, dict), "Codex disconnected. Check the client and work account.")
        # Do not defer revocation while another RPC is waiting for a reply.
        if self.owner is not None:
            account_event(event.get("method"), event.get("params"), MODEL)
            require(event.get("method") != "account/updated",
                    "Codex routing changed after subscription verification. Stop this task.")
        return event

    def send(self, **message):
        self.process.stdin.write(json.dumps(message) + "\n")
        self.process.stdin.flush()

    def rpc(self, method, **params):
        self.number += 1
        self.send(id=self.number, method=method, params=params)
        while True:
            message = self.receive()
            if "method" in message:
                self.pending.append(message)
            else:
                require(message.get("id") == self.number and "result" in message,
                        f"Native {method} failed. No patch exported.")
                return message["result"]

    def next_event(self, session):
        # The first hook notification need not be the first hook to acquire the meter.
        # Keep consuming native events until the owner and its notification both exist.
        while self.budget and self.budget.waiting and not self.pending and self.messages.empty():
            require(time.monotonic() < self.deadline, "Timed out waiting for request admission.")
            if (self.budget.root / "halt").exists():
                break
            if not self.budget.authorize(session):
                time.sleep(.01)
        return self.pending.popleft() if self.pending else self.receive()

    def check_hooks(self, **params):
        rows = self.rpc("hooks/list", **params)["data"]
        if self.budget:
            return self.budget.verify(rows)
        require(len(rows) == 1 and all(rows[0][key] == [] for key in ("hooks", "warnings", "errors")),
                "Active or unresolved hooks in the work profile.")

    def check_windows(self):
        ready = self.rpc("windowsSandbox/readiness")
        require(isinstance(ready, dict) and ready.get("status") == "ready",
                "Windows sandbox is unavailable. Check MXC readiness before trying a new task.")

    def check_project(self, project, provider, *, specialists):
        """Read effective native settings, including overrides, before spending a turn."""
        self.check_windows()
        result = self.rpc("config/read", cwd=str(project), includeLayers=False)
        config = result.get("config") if isinstance(result, dict) else None
        require(isinstance(config, dict), "Codex did not return a configuration.")
        projects = config.get("projects")
        require(isinstance(projects, dict) and isinstance(projects.get(str(project)), dict)
                and projects[str(project)].get("trust_level") == "trusted",
                "Codex did not confirm trust for the isolated work directory. Stop and inspect its configuration.")
        require(config.get("model_provider") == provider and config.get("model") == MODEL
                and config.get("model_reasoning_effort") == "low",
                "Unexpected Codex provider, model or reasoning effort.")
        require(isinstance(config.get("windows"), dict) and config["windows"].get("sandbox") == "mxc"
                and config.get("default_permissions") == "scope" and config.get("approval_policy") == "never",
                "Cannot verify the Codex work sandbox or permission profile.")
        profiles = config.get("permissions")
        scope = profiles.get("scope") if isinstance(profiles, dict) else None
        filesystem = scope.get("filesystem") if isinstance(scope, dict) else None
        require(isinstance(filesystem, dict)
                and {k: v for k, v in filesystem.items() if v is not None}
                == {":minimal": "read", ":workspace_roots": "read"}
                and all(scope.get(k) is None for k in ("extends", "workspace_roots", "network", "credentials")),
                "Codex did not confirm read-only access limited to the isolated work scope.")
        features = config.get("features")
        require(config.get("web_search") == "disabled" and isinstance(features, dict)
                and all(features.get(name) is False for name in DISABLED_FEATURES),
                "Unexpected tool access or memory settings in the isolated Codex session.")
        if specialists:
            agents = config.get("agents")
            delegation = features.get("multi_agent_v2")
            require(isinstance(delegation, dict) and delegation.get("enabled") is True
                    and delegation.get("disable_direct_message") is True
                    and features.get("multi_agent_v2_dynamic_tools") is True,
                    "Codex did not confirm the isolated specialist route for Kovan.")
            require(isinstance(agents, dict) and agents.get("enabled") is not False
                    and type(agents.get("max_depth")) is int and agents["max_depth"] == 1
                    and type(agents.get("max_concurrent_threads_per_session")) is int
                    and agents["max_concurrent_threads_per_session"] == 2,
                    "Codex must confirm one delegation level and two active threads.")

    def check_servers(self):
        servers = self.rpc("mcpServerStatus/list")
        require(isinstance(servers, dict) and servers.get("data") == [] and not servers.get("nextCursor"),
                "External MCP servers are unavailable here.")

    def initialize(self, home, project):
        reply = self.rpc("initialize", clientInfo=dict(name="olympuswork", version="1"),
                         capabilities=dict(experimentalApi=True))
        require(Path(reply["codexHome"]).resolve() == home.resolve()
                and reply["userAgent"].startswith(f"olympuswork/{VERSION} "), "Unexpected client or profile.")
        self.send(method="initialized", params={})
        self.check_windows()
        self.check_hooks(cwds=[str(project)])
        self.check_servers()

    def _initial_updates(self, offset=0):
        # Preserve all notifications for the session, including revocations during either RPC.
        updates = []
        for event in islice(self.pending, offset, None):
            account_event(event.get("method"), event.get("params"), MODEL)
            if event.get("method") == "account/updated":
                updates.append(event)
        return updates

    def check_subscription(self):
        current = subscription(self, MODEL)
        # Codex 0.179.0 may finish initial routing between the account and quota reads.
        # workspaceRoutingReady permits one fresh observation, never a grant by itself.
        if self.owner is None and (updates := self._initial_updates()):
            user, _, plan = current
            require(len(updates) == 1 and "id" not in updates[0] and user and plan and plan != "unknown"
                    and updates[0]["params"].get("planType") in (None, plan),
                    "Codex routing changed without a stable initial identity. Stop this task.")
            offset = len(self.pending)
            confirmed = subscription(self, MODEL)
            require(not self._initial_updates(offset),
                    "Codex routing changed again during verification. Stop this task.")
            require(confirmed == current, "The initial Codex account, workspace or plan changed. Stop this task.")
        require(self.owner is None or self.owner == current,
                "The Codex account, workspace or plan changed. Stop this task.")
        self.owner = current

    def check_account(self):
        self.check_subscription()
        response = self.rpc("model/list", limit=200)
        models = response.get("data") if isinstance(response, dict) else None
        require(isinstance(models, list) and any(
            isinstance(m, dict) and m.get("id") == MODEL
            and isinstance(m.get("supportedReasoningEfforts"), list)
            and {"low", "medium", "high"} <= {e["reasoningEffort"] for e in m["supportedReasoningEfforts"]
                                             if isinstance(e, dict) and isinstance(e.get("reasoningEffort"), str)}
            for m in models),
            "The subscription does not advertise Luna and the required efforts.")


@contextmanager
def connect(exe, home, project, env, config, *, budget=None):
    with subprocess.Popen([str(exe), "app-server", "--listen", "stdio://", "--strict-config", *options(config)],
                          cwd=project, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, text=True, encoding="utf8") as process:
        client = Client(process, time.monotonic() + 300)
        client.budget = budget
        reader = threading.Thread(target=client.pump, daemon=True)
        watchdog = threading.Timer(300, process.kill)
        watchdog.daemon = True
        watchdog.start()
        reader.start()
        try:
            client.initialize(home, project)
            yield client
        finally:
            try:
                process.stdin.close()
                process.wait(timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                process.kill()
                process.wait()
            finally:
                watchdog.cancel()
                watchdog.join()
                reader.join(timeout=2)


def run(session, lab, project, renderer):
    exe = binary()
    home = profile(renderer)
    return execute(session, lab, project, exe, home, environment(home, lab), settings(project))


def execute(session, lab, project, exe, home, env, config, *, offline=False, trial=None):
    require(callable(session.recheck), "Missing preflight for the isolated Codex session.")
    session.recheck()
    require(config.get("projects") == settings(project)["projects"],
            "The isolated Codex work root is not trusted. Check the project binding.")
    budget = session.budget
    require(budget is not None, "Missing request admission controls.")
    require(session.trial is None, "Cannot reuse a verification session.")
    if trial is not None:
        require(offline is True, "Verification is for isolated offline qualification only.")
        trial.reserve(session, exe, project, home, config)
        session.trial = trial
    budget.prepare(lab, config)
    with connect(exe, home, project, env, config, budget=budget):
        budget.trust(config)
    with connect(exe, home, project, env, config, budget=budget) as client:
        if offline:
            require(config["model_provider"] == '"offline"'
                    and client.rpc("account/read", refreshToken=False)["account"] is None)
        else:
            client.check_account()
        try:
            result = session.start(client, project, "offline" if offline else "openai")
            budget.finish(session.roles)
        finally:
            budget.stop(client.process)
    if trial is not None:
        # The provider, all native turns and the meter must be closed before any effect.
        trial.finish(session)
    return result
