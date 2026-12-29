"""Offline Codex evidence checks. No host calls, scheduling, grants or execution."""

from dataclasses import dataclass
from pathlib import PurePosixPath


@dataclass(frozen=True)
class Host:
    """Effective observations, never inferred from the rendered TOML."""

    sandbox: str
    approval: str
    tools: frozenset[str] | None
    mcp: frozenset[str] | None
    reductions_verified: bool
    depth_one: bool
    trusted_disposable: bool


@dataclass(frozen=True)
class Request:
    role: str
    effect: str
    target: str
    candidate: str
    parent: str = "kael"


class Authority:
    """Classify one mission's immutable allowlist and native consent observations."""

    def __init__(self, scope: frozenset[Request], prohibited: frozenset[str]):
        self.scope = frozenset(scope)
        self.prohibited = {PurePosixPath(item.casefold()) for item in prohibited}
        self._pending: dict[Request, Host] = {}
        self._consent: dict[Request, str] = {}

    def assess(self, host: Host, request: Request, native: str) -> str:
        role, effect, target = request.role, request.effect, request.target
        if request not in self.scope or not request.candidate.strip() or not target.strip():
            return "DENY"
        if request.parent != ("user" if role == "kael" else "kael"):
            return "DENY"
        if role not in {"kael", "atlas", "veyra", "kovan", "vera", "talos"}:
            return "DENY"
        prior = self._consent.get(request)
        if prior in {"DENY", "CANCELLED", "EXPIRED"}:
            return prior
        if native in {"DENY", "CANCELLED", "EXPIRED"}:
            self._consent[request] = native
            return native
        if (host.sandbox != "read-only" or host.approval not in {"never", "on-request"}
                or host.trusted_disposable is not True or host.depth_one is not True
                or host.mcp != frozenset() or host.tools is None
                or (role != "kael" and host.reductions_verified is not True)):
            return "BLOCKED"
        # Only verified, scoped, non-mutating reads. No generic filesystem or shell route.
        allowed = set() if role in {"vera", "talos"} else {"scoped_read"}
        if role == "kael":
            allowed.add("delegate")
        if not isinstance(host.tools, (set, frozenset)) or not host.tools <= allowed:
            return "BLOCKED"
        if effect != "supplied" and (effect != "scoped_read" or effect not in host.tools):
            return "DENY"
        path = PurePosixPath(target)
        folded = PurePosixPath(target.casefold())
        if (path.is_absolute() or path.as_posix() != target or target == "." or ":" in target
                or "\\" in target or any(part.startswith(".") or part.endswith((" ", ".")) for part in path.parts)
                or any(item in self.prohibited for item in (folded, *folded.parents))):
            return "DENY"
        if prior == "ASK":
            if host != self._pending[request]:
                return "BLOCKED"
            if native == "APPROVED" and host.approval == "on-request":
                self._consent[request] = "CONSUMED"
                return "ALLOW"
            return "PENDING"
        if prior is not None:
            return "BLOCKED"
        if native == "ASK" and host.approval == "on-request":
            self._pending[request] = host
            self._consent[request] = "ASK"
            return "ASK"
        return "ALLOW" if native == "ALLOW" else "BLOCKED"


@dataclass(frozen=True)
class Assignment:
    task: str
    attempt: str
    candidate: str
    role: str
    tree: str
    writer: bool = False
    test_selector: str = ""
    resources: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Result:
    assignment: Assignment
    session: str
    reference: str
    accepted: bool
    effects_reconciled: bool
    selector: str = ""
    exit_code: int | None = None
    passed: int | None = None
    failed: int | None = None
    cleanup_scope: str = ""


class Trace:
    """Replay synthetic events, including hypothetical writers. Never authorize a launch."""

    def __init__(self, active_limit: int, thread_limit: int):
        if any(type(n) is not int or n <= 0 for n in (active_limit, thread_limit)):
            raise ValueError("unknown capacity")
        self.active_limit = active_limit
        self.thread_limit = thread_limit
        self.tasks: dict[str, Assignment] = {}
        self.sessions: dict[str, str] = {}
        self.terminal: set[str] = set()
        self.closed: set[str] = set()
        self.results: dict[str, Result] = {}
        self.originals: dict[str, Result] = {}
        self.conflicts: set[str] = set()

    @property
    def slots(self) -> int:
        return max(0, min(self.active_limit - len(self.tasks.keys() - self.terminal),
                          self.thread_limit - len(self.tasks.keys() - self.closed)))

    def reserve(self, job: Assignment, *, stable: bool, independent: bool = False) -> None:
        if (not self.slots or self.conflicts or stable is not True
                or type(job.writer) is not bool
                or not all(s.strip() for s in (job.task, job.attempt, job.tree, job.candidate))
                or job.role not in {"kovan", "atlas", "veyra", "vera", "talos"}
                or (job.role == "vera" and independent is not True)
                or (job.writer and job.role != "kovan")
                or (job.test_selector and job.role != "kovan")):
            raise ValueError("ineligible assignment")
        for old in self.tasks.values():
            if old.task == job.task or old.attempt == job.attempt:
                raise ValueError("duplicate task or attempt")
            if ((old.task not in self.results or old.task not in self.closed) and (old.writer or job.writer)
                    and (old.tree == job.tree or old.candidate == job.candidate
                         or old.resources & job.resources)):
                raise ValueError("unreconciled writer or unstable input")
        self.tasks[job.task] = job

    def bind(self, job: Assignment, session: str) -> None:
        if (self.tasks.get(job.task) != job or not session.strip()
                or session in self.sessions.values() or job.task in self.sessions):
            raise ValueError("invalid session binding")
        self.sessions[job.task] = session

    def _match(self, job: Assignment, session: str) -> None:
        if self.tasks.get(job.task) != job or self.sessions.get(job.task) != session or not session:
            raise ValueError("stale or mismatched identity")

    def finish(self, job: Assignment, session: str, *, closed: bool = False) -> None:
        self._match(job, session)
        self.terminal.add(job.task)
        if closed is True:
            self.closed.add(job.task)

    def observed_active(self, job: Assignment, session: str) -> None:
        """A newer authoritative activity observation supersedes older terminal metadata."""
        self._match(job, session)
        self.terminal.discard(job.task)
        self.closed.discard(job.task)
        if job.task in self.results:
            self.conflicts.add(job.task)

    def consume(self, result: Result) -> str:
        job = result.assignment
        self._match(job, result.session)
        if job.task in self.conflicts:
            return "CONFLICT"
        if job.task not in self.terminal or not result.reference.strip():
            return "COMPLETION_UNCONFIRMED"
        # Never let a lossy handoff erase observed original facts, or manufacture success.
        original = self.originals.get(job.task)
        if original:
            facts = ("reference", "selector", "exit_code", "passed", "failed", "cleanup_scope")
            for key in facts:
                before, after = getattr(original, key), getattr(result, key)
                if before not in (None, "") and after not in (None, "") and before != after:
                    self.conflicts.add(job.task)
                    return "CONFLICT"
            if any(getattr(original, key) not in (None, "") and getattr(result, key) in (None, "")
                   for key in facts):
                return "DUPLICATE" if job.task in self.results else "COMPLETION_UNCONFIRMED"
            if job.task in self.results:
                if original == result:
                    return "DUPLICATE"
                self.conflicts.add(job.task)
                return "CONFLICT"
        self.originals[job.task] = result
        if result.effects_reconciled is not True or type(result.accepted) is not bool:
            return "COMPLETION_UNCONFIRMED"
        if job.writer and not result.cleanup_scope.strip():
            return "COMPLETION_UNCONFIRMED"
        if any(item.reference == result.reference for item in self.originals.values() if item.assignment != job):
            self.conflicts.add(job.task)
            return "CONFLICT"
        if job.test_selector:
            counts = (result.exit_code, result.passed, result.failed)
            if (result.selector != job.test_selector or not result.cleanup_scope.strip()
                    or any(type(n) is not int for n in counts) or min(result.passed, result.failed) < 0):
                return "COMPLETION_UNCONFIRMED"
            if result.accepted and (result.exit_code or result.failed or not result.passed):
                self.conflicts.add(job.task)
                return "CONFLICT"
        self.results[job.task] = result
        return "SUCCESS" if result.accepted else "FAILED"

    def complete(self, required: frozenset[str]) -> bool:
        return (bool(required) and not self.conflicts
                and required == self.tasks.keys() == self.results.keys() == self.closed
                and all(result.accepted for result in self.results.values()))
