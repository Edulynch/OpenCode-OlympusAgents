"""Opt-in host boundary for the Experimental Codex adapter. Never dispatches agents."""

import hashlib
import json
import math
import os
import re
import stat
import time
from dataclasses import dataclass
from pathlib import Path

from .qualification import Assignment, Host

TOOL = {
    "type": "namespace",
    "name": "olympus_policy",
    "description": "One pre-authorized policy edit by the assigned Kovan child.",
    "tools": [
        {
            "type": "function",
            "name": "set_flag",
            "deferLoading": True,
            "description": "Propose the assigned boolean change. No paths or commands.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "section": {"type": "string"},
                    "flag": {"type": "string"},
                    "value": {"type": "boolean"},
                },
                "required": ["section", "flag", "value"],
                "additionalProperties": False,
            },
        }
    ],
}


class Blocked(ValueError):
    """Missing authority or incompatible evidence."""


def require(condition):
    if not condition:
        raise Blocked("Unverified Kovan operation")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def plain(path, directory=False):
    info = path.lstat()
    require(
        not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )
    require(
        stat.S_ISDIR(info.st_mode)
        if directory
        else stat.S_ISREG(info.st_mode) and info.st_nlink == 1
    )
    return info


def directory(path):
    require(path.is_absolute() and path.resolve(strict=True) == path)
    for part in (path, *path.parents):
        plain(part, True)


def _identity(directory_path):
    info = plain(directory_path, True)
    require(info.st_ino)
    return info.st_dev, info.st_ino


@dataclass(frozen=True)
class Grant:
    assignment: Assignment
    session: str
    parent: str
    parent_turn: str
    spawn: str
    provider: str
    section: str
    flag: str
    value: bool
    base: str
    result: str
    deadline: float


def proposal(data, section, flag, value):
    """Only canonical, small, two-level boolean maps. Reject ambiguous JSON."""
    require(len(data) <= 4096 and type(value) is bool)
    doc = json.loads(data)

    def valid(key):
        return isinstance(key, str) and re.fullmatch("[a-zA-Z][a-zA-Z0-9_]{0,63}", key)

    require(
        isinstance(doc, dict)
        and all(
            valid(k)
            and isinstance(row, dict)
            and all(valid(f) and type(v) is bool for f, v in row.items())
            for k, row in doc.items()
        )
    )

    def encode():
        return (json.dumps(doc, separators=(",", ":")) + "\n").encode()

    require(
        data == encode()
        and section in doc
        and flag in doc[section]
        and doc[section][flag] != value
    )
    doc[section][flag] = value
    require(len(encode()) <= 4096)
    return encode()


class KovanGate:
    """One trusted App Server connection, one pre-registered assignment, one effect.

    The host owns the private journal, transport and callbacks. Never populate
    these from tool arguments. Feed events serially, including during read waits.
    """

    def __init__(self, grant: Grant, host: Host, connection, state: Path):
        self.grant = grant
        self.connection = connection
        self.host = host
        a = grant.assignment
        require(connection is not None and a.role == "kovan" and a.writer is True)
        require(
            all(
                isinstance(v, str) and v.strip()
                for v in (
                    a.task,
                    a.attempt,
                    a.candidate,
                    a.tree,
                    grant.session,
                    grant.parent,
                    grant.parent_turn,
                    grant.spawn,
                    grant.provider,
                )
            )
        )
        require(math.isfinite(grant.deadline) and time.monotonic() < grant.deadline)
        require(
            host.trusted_disposable is True
            and host.depth_one is True
            and host.reductions_verified is True
            and host.sandbox == "read-only"
            and host.approval in ("never", "on-request")
            and host.mcp == frozenset()
            and host.tools == frozenset({"olympus_policy.set_flag"})
        )
        self.root = Path(a.tree)
        directory(self.root)
        directory(state)
        # The host owns one private disposable container. Project and journals are siblings.
        require(state.parent == self.root.parent and state != self.root and state.parent.parent != state.parent)
        self.root_id = _identity(self.root)
        self.state_id = _identity(state)
        key = digest(os.fsencode(os.path.normcase(self.root.name)))
        self.shared = self.root.parent / (".olympus-writers-" + key)
        require(self.shared not in (self.root, state))
        self.path = self.root / "policy.json"
        info = plain(self.path)
        require(info.st_size <= 4096 and info.st_ino)
        self.file_id = (info.st_dev, info.st_ino)
        data = self.path.read_bytes()
        self.output = proposal(data, grant.section, grant.flag, grant.value)
        require(digest(data) == grant.base and digest(self.output) == grant.result)
        self.offset = next(
            i for i, (old, new) in enumerate(zip(data, self.output)) if old != new
        )
        self.state = state
        self.owner = state / "writer.lock"
        self.receipt = state / digest(json.dumps([a.task, a.attempt]).encode())
        self.claim = self.shared / self.owner.name
        self.original = self.shared / self.receipt.name
        self.child = self.turn = self.call = None
        self.status = "WAITING"
        self.spent = False

    def _check_roots(self):
        directory(self.root)
        directory(self.state)
        require(_identity(self.root) == self.root_id and _identity(self.state) == self.state_id)

    def _available(self):
        self._check_roots()
        if os.path.lexists(self.shared):
            directory(self.shared)
        require(not any(os.path.lexists(path) for path in
                        (self.claim, self.original, self.owner, self.receipt)))

    def _reserve(self):
        g = self.grant
        a = g.assignment
        self._available()
        self.shared.mkdir(mode=0o700, exist_ok=True)
        directory(self.shared)
        self.shared_id = _identity(self.shared)
        record = json.dumps(
            [
                a.task,
                a.attempt,
                a.candidate,
                a.tree,
                g.session,
                g.parent,
                g.parent_turn,
                g.spawn,
                self.child,
                self.turn,
                self.call,
                g.base,
                g.result,
                self.root_id,
                self.file_id,
            ]
        ).encode()
        self.record = digest(record).encode()
        # Claim the project first, independently of the host's chosen journal.
        # A crash at any later point leaves the original claim in place.
        for path in (self.claim, self.original, self.owner, self.receipt):
            with path.open("xb") as f:
                f.write(self.record)
                f.flush()
                os.fsync(f.fileno())

    def require_reservation(self):
        """Verify the private journal before launch, confirmation or release."""
        require(self.spent)
        self._check_roots()
        directory(self.shared)
        require(_identity(self.shared) == self.shared_id)
        for path in (self.claim, self.original, self.owner, self.receipt):
            require(plain(path).st_size == len(self.record) and path.read_bytes() == self.record)

    def inspect_effect(self):
        """Observe bytes against the original reservation. Never infer execution or unlock."""
        try:
            self.require_reservation()
            with self.path.open("rb") as stream:
                info = os.fstat(stream.fileno())
                require((info.st_dev, info.st_ino) == self.file_id and info.st_size <= 4096)
                observed = digest(stream.read(4097))
            require(os.path.samestat(info, plain(self.path)))
            self.require_reservation()
            if observed == self.grant.base:
                return "MATCHES_BASE"
            if observed == self.grant.result:
                return "MATCHES_RESULT"
        except (Blocked, OSError, AttributeError):
            pass
        return "UNCONFIRMED"

    def revoke(self):
        self.status = "COMPLETION_UNCONFIRMED" if self.spent else "DENIED"

    def observe(self, connection, method, params):
        """Observe trusted notifications. A changed connection never inherits a grant."""
        if self.status in ("DENIED", "COMPLETION_UNCONFIRMED", "RECONCILED"):
            return
        try:
            require(connection is self.connection)
            g = self.grant
            thread = params.get("threadId")
            item = params.get("item", {})
            if (
                method == "item/completed"
                and item.get("type") == "subAgentActivity"
                and item.get("kind") == "started"
                and item.get("id") == g.spawn
            ):
                require(
                    self.child is None
                    and thread == g.parent
                    and params["turnId"] == g.parent_turn
                )
                require(
                    item["model"] == "gpt-6-luna"
                    and item["reasoningEffort"] == "medium"
                )
                child = item["agentThreadId"]
                require(isinstance(child, str) and child and child != g.parent)
                self.child = child
            elif self.child and thread == self.child:
                if method == "turn/started":
                    require(not self.turn)
                    self.turn = params["turn"]["id"]
                    require(isinstance(self.turn, str) and self.turn)
                elif method == "turn/completed":
                    require(
                        params["turn"]["id"] == self.turn
                        and params["turn"]["status"] == "completed"
                        and self.status == "DELIVERED"
                    )
                    self.status = "TERMINAL"
                elif method == "item/started" and item.get("type") == "dynamicToolCall":
                    if self.spent and self.status == "DELIVERED":
                        return
                    require(
                        self.status == "WAITING"
                        and self.turn
                        and params["turnId"] == self.turn
                    )
                    require(item["status"] == "inProgress" and self.matches(item))
                    self.call = item["id"]
                    require(isinstance(self.call, str) and self.call)
                    self.status = "LIVE"
                elif (
                    method == "item/completed"
                    and item.get("id") == self.call
                    and self.call
                ):
                    require(
                        self.status == "VERIFIED"
                        and params["turnId"] == self.turn
                        and self.matches(item)
                        and item["type"] == "dynamicToolCall"
                        and item["status"] == "completed"
                        and item["success"] is True
                    )
                    self.status = "DELIVERED"
        except (Blocked, KeyError, TypeError, AttributeError):
            self.revoke()

    def matches(self, item):
        g = self.grant
        args = item.get("arguments")
        return (
            item.get("namespace") == "olympus_policy"
            and item.get("tool") == "set_flag"
            and isinstance(args, dict)
            and args.get("value") is g.value
            and args == {"section": g.section, "flag": g.flag, "value": g.value}
        )

    def _check(self, thread, host):
        g = self.grant
        source = thread["source"]["subAgent"]["thread_spawn"]
        require(
            host == self.host
            and thread["id"] == self.child
            and thread["parentThreadId"] == g.parent
            and thread["sessionId"] == g.session
            and thread["agentRole"] == "kovan"
            and thread["modelProvider"] == g.provider
            and thread["model"] == "gpt-6-luna"
            and thread["reasoningEffort"] == "medium"
            and thread["status"]["type"] == "active"
            and Path(thread["cwd"]) == self.root
            and source["parent_thread_id"] == g.parent
            and source["agent_role"] == "kovan"
            and type(source["depth"]) is int
            and source["depth"] == 1
        )
        require(time.monotonic() < g.deadline)

    def handle(self, connection, params, *, read, authorize, editor, verify):
        """Return tool success only after independent verification, never task acceptance."""
        if connection is not self.connection:
            self.revoke()
            return False
        if self.spent or self.status != "LIVE":
            return False
        try:
            require(
                connection is self.connection
                and self.matches(params)
                and (params["threadId"], params["turnId"], params["callId"])
                == (self.child, self.turn, self.call)
            )
            self.status = "CHECKING"
            self._check(*read())
            # Host callbacks may drain terminal events or outlive the grant.
            require(self.status == "CHECKING")
            self._available()
            require(authorize(self.grant) is True)
            require(self.status == "CHECKING" and time.monotonic() < self.grant.deadline)
            self.spent = True
            self.status = "RESERVED"
            self._reserve()
            self._check(*read())
            self.require_reservation()
            directory(self.root)
            info = plain(self.path)
            require(
                (info.st_dev, info.st_ino) == self.file_id
                and info.st_size <= 4096
                and digest(self.path.read_bytes()) == self.grant.base
                and self.status == "RESERVED"
                and time.monotonic() < self.grant.deadline
            )
            self.status = "RUNNING"
            require(editor(self) is True and self.status == "RUNNING")
            self._check(*read())
            require(self.status == "RUNNING" and verify() is True)
            self.require_reservation()
            require(self._matches_result())
            require(self.status == "RUNNING" and time.monotonic() < self.grant.deadline)
            self.status = "VERIFIED"
            return True
        except (Blocked, KeyError, TypeError, AttributeError, OSError):
            return False
        finally:
            if self.status != "VERIFIED":
                self.revoke()

    def _matches_result(self):
        return self.inspect_effect() == "MATCHES_RESULT"

    def reconcile(self, assignment, *, effects_verified, reviewed):
        """The host calls this only after Kael consumes independent effect evidence."""
        require(
            self.status == "TERMINAL"
            and assignment == self.grant.assignment
            and effects_verified is True
            and reviewed is True
        )
        require(self._matches_result())
        self.require_reservation()
        self.owner.unlink()
        self.claim.unlink()
        self.status = "RECONCILED"
