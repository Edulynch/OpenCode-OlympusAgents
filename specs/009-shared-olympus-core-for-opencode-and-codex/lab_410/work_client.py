"""Pinned transport fixture for the historical Windows qualification lab."""

from collections import deque
from contextlib import contextmanager
import hashlib
import json
from itertools import islice
import os
from pathlib import Path
import queue
import subprocess
import threading
import time

from .changes import WorkError
from .work_access import account_event, subscription

# The archived offline qualification fixtures bind to this exact client and model.
MODEL = "gpt-6-luna"


def require(condition, message="Incomplete Codex protocol evidence."):
    if not condition:
        raise WorkError(message)


VERSION = "0.179.0"
WINDOWS_SHA256 = "a6820f2e507da17ca63f7d27b0ab1dae8481895f99f8f3192924c6c0fddd2213"


def verify_binary(exe):
    with exe.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == WINDOWS_SHA256,
                "Unrecognized Codex executable. This preview requires the tested Windows 0.179.0 build.")


DISABLED_FEATURES = ("shell_tool", "apps", "plugins", "memories", "request_permissions_tool")


def options(values):
    return [arg for pair in values.items() for arg in ("-c", "=".join(pair))]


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
