"""Offline Windows qualification of one native proposal in a private, single-use copy.

The host pins the source and checks. Output bytes are pinned up front or reviewed after proposal.
No provider or CLI argument can select this path, supply a command or change the grant.
"""

from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import re
import sys
import time
import tomllib

from . import kovan_windows, work_budget, work_client, work_review
from .changes import MAX_BYTES, revision, snapshot
from .kovan import directory, digest, plain
from .work_result import Journal, encode
from .work_session import require


# Both programs are adapter-owned. Only already-approved source bytes enter the sandbox.
# The checks are individual assertion scripts, never directory discovery or a shell.
_CHECK = """
import ast,importlib.util,os,runpy,sys
class Selected:
    # MXC permits opening named files, not listing their directory.
    def find_spec(self, name, path, target=None):
        if path is None and name+'.py' in sys.argv[2:]:
            return importlib.util.spec_from_file_location(name,name+'.py')
sys.meta_path.append(Selected())
with open(sys.argv[1],'rb') as stream:
    body=ast.parse(stream.read()).body
if sys.flags.optimize or not body or not isinstance(body[-1],ast.Assert):
    raise SystemExit(15)
try:
    runpy.run_path(sys.argv[1],run_name='__main__')
except AssertionError as error:
    frame=error.__traceback__
    while frame.tb_next:
        frame=frame.tb_next
    if frame.tb_lineno!=body[-1].lineno or not os.path.samefile(frame.tb_frame.f_code.co_filename,sys.argv[1]):
        raise SystemExit(12)
    raise SystemExit(11)
except ImportError:
    raise SystemExit(14)
except PermissionError:
    raise SystemExit(13)
except BaseException:
    raise SystemExit(12)
"""

_EDIT = """
import hashlib,json,os,sys
for name,staged,old,new in json.loads(sys.argv[1]):
    with open(staged,'rb') as stream:
        data=stream.read(262145)
    if hashlib.sha256(data).hexdigest()!=new:
        raise SystemExit(41)
    with open(name,'r+b' if old else 'xb') as stream:
        if old and hashlib.sha256(stream.read(131073)).hexdigest()!=old:
            raise SystemExit(42)
        stream.seek(0)
        if stream.write(data)!=len(data):
            raise SystemExit(43)
        stream.truncate()
        stream.flush()
        os.fsync(stream.fileno())
"""


def _hashes(files):
    return {name: digest(data) for name, data in files.items()}


def _identity(path):
    s = plain(path, directory=True)
    require(s.st_ino)
    return s.st_dev, s.st_ino


def _manifest(path):
    result = {}
    ids = {}
    for entry in path.iterdir():
        info = plain(entry)
        require(info.st_size <= 2 * MAX_BYTES)
        with entry.open("rb") as stream:
            opened = os.fstat(stream.fileno())
            require(os.path.samestat(info, opened) and opened.st_ino)
            result[entry.name] = digest(stream.read(2 * MAX_BYTES + 1))
            closed = os.fstat(stream.fileno())
            require((opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns)
                    == (closed.st_size, closed.st_mtime_ns, closed.st_ctime_ns))
            ids[entry.name] = (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns)
        require(os.path.samestat(info, plain(entry)))
    return result, ids


def _candidate(path):
    directory(path)
    return digest(encode([_identity(path), *_manifest(path)]))


@dataclass(frozen=True)
class Scope:
    """One host-owned assignment in a private disposable directory."""
    target: Path
    attempt: str
    task: str
    sources: tuple
    base: tuple | None
    expected: tuple | None
    checks: tuple

    @classmethod
    def prepare(cls, target, attempt, task, selection, expected, checks, renderer):
        require(isinstance(expected, dict) and expected, "Missing pinned output hashes.")
        return cls._prepare(target, attempt, task, selection, expected, checks, renderer)

    @classmethod
    def for_review(cls, target, attempt, task, product, checks, renderer):
        """Expose only one existing function. The host owns the independent assertion scripts."""
        checks = tuple(checks)
        require(not product.lower().startswith("test_"))
        selected = [("edit", product), *(("context", name) for name in checks)]
        scope = cls._prepare(target, attempt, task, selected, None, checks, renderer)
        work_review.signature(scope.original[product])
        return scope

    @classmethod
    def _prepare(cls, target, attempt, task, selection, expected, checks, renderer):
        directory(target)
        sources = snapshot(target, selection, renderer)
        names = {name for name, source in sources.items() if source.mode != "context"}
        require(isinstance(attempt, str) and attempt.strip() and task.strip())
        require(names and 1 <= len(sources) <= 8)
        require(all(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}\.py", name) for name in sources))
        if expected is not None:
            require(set(expected) == names and all(re.fullmatch(r"[0-9a-f]{64}", value)
                                                   for value in expected.values()))
            expected = tuple(sorted(expected.items()))
        require(checks and len(set(checks)) == len(checks) and set(checks) <= set(sources))
        require(all(name.startswith("test_") and sources[name].mode != "edit" for name in checks))
        require(any(sources[name].mode == "context" for name in checks))
        return cls(target, attempt, task, tuple(sources.values()), revision(target), expected, tuple(checks))

    @property
    def visible(self):
        if self.expected is not None:
            return self.sources
        visible = tuple(s for s in self.sources if s.mode != "context")
        require(len(visible) == 1 and visible[0].mode == "edit"
                and self.checks and self.checks == tuple(s.name for s in self.sources if s.mode == "context"))
        return visible

    @property
    def original(self):
        return {s.name: s.encode(s.text) for s in self.sources if s.mode != "new"}

    def current(self, renderer):
        selection = [(s.mode, s.name) for s in self.sources]
        actual = snapshot(self.target, selection, renderer)
        require(tuple(actual.values()) == self.sources and revision(self.target) == self.base,
                "The approved source or base revision changed.")

    @property
    def state(self):
        key = "-".join(map(str, _identity(self.target)))
        return self.target.parent / (".olympus-trial-" + key)

    def binding(self):
        base = None if self.base is None else [str(self.base[0]), self.base[1].decode("ascii")]
        inputs = [(s.describe(), s.identity) for s in self.sources]
        return digest(encode([str(self.target), self.task, self.attempt, self.checks, base, inputs,
                              self.expected, _identity(self.state)]))


def recover(scope, renderer, reference):
    """Inspect a sealed attempt using the original host reference. Never launch or release a writer."""
    scope.current(renderer)
    state = scope.state
    records, patch = Journal.read(state, reference)
    require(records[0]["scope"] == scope.binding(), "The attempt or approved selection changed.")
    receipt = dict(status="COMPLETION_UNCONFIRMED", sha256=records[0]["sha256"], evidence=records)
    if records[-1]["phase"] in ("verified", "rejected"):
        require(records[-1]["candidate"] == _candidate(state / "candidate"),
                "The verified disposable copy changed.")
        scope.current(renderer)
        if records[-1]["phase"] == "rejected":
            receipt.update(status="CHECK_FAILED")
        else:
            receipt.update(status="REVIEW_REQUIRED", patch=patch, answers=records[1]["answers"])
    return receipt


class Trial:
    """Single-use offline host. The real user profile and the original files are never writable."""

    def __init__(self, scope, renderer, account, authorize, deadline, cancelled, witness):
        self.scope = scope
        self.renderer = renderer
        self.account = account
        self.authorize = authorize
        self.deadline = deadline
        self.cancelled = cancelled
        self.witness = witness
        self.receipt = None
        self.review = None
        self.rejected = False
        self.results = []
        self.started = False
        self.approved = False

    @property
    def outputs(self):
        return self.scope.expected if self.review is None else self.review.outputs

    def _lost(self, _active):
        return self.cancelled() or time.monotonic() >= self.deadline

    def reserve(self, session, exe, project, home, config):
        require(not self.started and math.isfinite(self.deadline) and not self._lost(0))
        self.started = True
        require(session.budget.limits and set(session.efforts) == {"kovan"} and session.writable)
        require(self.scope.task == session.task and tuple(session.sources.values()) == self.scope.visible)
        require(config["model_provider"] == '"offline"' and config["cli_auth_credentials_store"] == '"ephemeral"')
        providers = tomllib.loads("providers=" + config["model_providers"])["providers"]
        require(set(providers) == {"offline"})
        provider = providers["offline"]
        require(re.fullmatch(r"http://127\.0\.0\.1:[0-9]{1,5}/v1", provider["base_url"])
                and provider["requires_openai_auth"] is False and provider["supports_websockets"] is False
                and provider["request_max_retries"] == provider["stream_max_retries"] == 0)
        require(not os.path.lexists(home / "auth.json"))
        self.scope.current(self.renderer)
        work_client.verify_binary(exe)
        self.session = session
        self.budget = session.budget
        self.exe = exe
        self.python = Path(sys._base_executable).resolve(strict=True)
        # The host owns the private parent. Separate attempts and journals contend for one copy.
        self.state = self.scope.state
        require(not self.renderer._paths_overlap(self.state, project)
                and not self.renderer._paths_overlap(self.state, home))
        self.state.mkdir(mode=0o700)
        self.state_id = _identity(self.state)
        self.scope_id = self.scope.binding()
        self.journal = Journal(self.state, self.witness)
        self.candidate = self.state / "candidate"
        self.check_usage()

    def check_usage(self):
        require(not self._lost(0))
        self.account.check_subscription()

    def capture(self, session, updated):
        receipt = session.receipt
        require(session is self.session and session.budget is self.budget and self.receipt is None
                and session.provider == "offline" and session.roles[receipt.worker] == "kovan"
                and receipt.worker in session.spawned and receipt.worker not in session.finished)
        actor = ["kovan", receipt.worker, session.session, session.turns[receipt.worker]]
        require(any(owner[1:] == actor for owner in self.budget.admitted),
                "The original Kovan request was not admitted.")
        binding = dict(scope=self.scope_id, session=session.session, parent=session.parent,
                       root_turn=session.root_turn, worker=receipt.worker, role="kovan",
                       turn=session.turns[receipt.worker], call=receipt.call)
        if self.scope.expected is None:
            self.review = work_review.Review.from_call(session, updated, binding)
            binding.update(approval_id=self.review.approval_id, outputs=self.review.outputs)
        else:
            require(_hashes(updated) == dict(self.scope.expected), "Unapproved candidate bytes.")
        self.receipt = receipt
        self.updated = updated.copy()
        self._recheck(session)
        self.check_usage()
        decision = self.authorize(self.scope, self.review or receipt)
        if self.review is None:
            require(decision is True, "Offline correction refused.")
        else:
            require(type(decision) is str and decision == binding["approval_id"],
                    "Offline correction refused or the approval belongs to another proposal.")
        self._recheck(session)
        self.journal.capture(session.patch, **binding)
        self._recheck(session)
        self.approved = True

    def _recheck(self, session):
        directory(self.state)
        require(session is self.session and session.budget is self.budget
                and _identity(self.state) == self.state_id and not self._lost(0)
                and self.scope.binding() == self.scope_id)
        self.scope.current(self.renderer)
        self.journal.check()
        session.recheck()
        require(self.receipt == session.receipt == session._receipt(self.receipt.worker, self.receipt.call)
                and self.scope.task == session.task and tuple(session.sources.values()) == self.scope.visible
                and _hashes(self.updated) == dict(self.outputs))

    def _run(self, session, name, paths, program, args, before, after):
        def recheck():
            self._recheck(session)
            require(_identity(self.candidate) == self.candidate_id
                    and _manifest(self.candidate) == (before, self.file_ids))

        self.check_usage()
        rc = kovan_windows._run(self.candidate, self.state, self.exe, self.python, paths, program, args,
                                self.deadline, self._lost, recheck)
        self._recheck(session)
        contents, ids = _manifest(self.candidate)
        require(_identity(self.candidate) == self.candidate_id and contents == after)
        for path, old in self.file_ids.items():
            # The editor writes existing files in place. It may only create the granted new names.
            limit = 2 if paths.get(path) == "write" else len(old)
            require(ids[path][:limit] == old[:limit], "A selected file was replaced during verification.")
        self.file_ids = ids
        self.results.append(dict(operation=name, exit_code=rc, active_processes=0))
        self.journal.record("command", **self.results[-1], candidate=_candidate(self.candidate))
        return rc

    def finish(self, session):
        require(self.approved and not self.results and session.provider == "offline")
        self.approved = False
        session.require_completion()
        session.budget.finish(session.roles)
        require(session.budget.report["receipts_complete"] is True)
        self._recheck(session)
        rows = work_budget.meter(self.budget.root)
        require([row[0] for row in rows] == self.budget.admitted
                and work_budget.totals(rows) == self.budget.report["usage"]
                and session.client.process.poll() is not None)
        answers = {role: session.answers[tid] for tid, role in session.roles.items()}
        require(set(answers) == {"kael", "kovan"})
        self.journal.record("terminal", usage=self.budget.report["usage"], receipts=rows,
                            turns=session.turns, limits=self.budget.limits, answers=answers, server_stopped=True)
        self.candidate.mkdir()
        self.candidate_id = _identity(self.candidate)
        original = self.scope.original
        staged = {"payload" + str(i): data for i, data in enumerate(self.updated.values())}
        for name, data in (original | staged).items():
            with (self.candidate / name).open("xb") as stream:
                stream.write(data)
        before = _hashes(original | staged)
        initial, self.file_ids = _manifest(self.candidate)
        require(initial == before)
        after = before | dict(self.outputs)
        failures = 0
        for name in self.scope.checks:
            if name in original:
                rc = self._run(session, name, dict.fromkeys(original, "read"), _CHECK, [name, *original], before, before)
                require(rc in (0, 11), "The baseline did not complete an assertion check.")
                failures += int(rc == 11)
        require(failures > 0, "Expected a failing baseline before the correction.")
        edits = [[name, payload, before.get(name), after[name]]
                 for name, payload in zip(self.updated, staged, strict=True)]
        access = dict.fromkeys(self.updated, "write") | dict.fromkeys(staged, "read")
        require(self._run(session, "edit", access, _EDIT, [json.dumps(edits)], before, after) == 0,
                "The isolated correction failed.")
        for name in self.scope.checks:
            access = dict.fromkeys(original | self.updated, "read")
            rc = self._run(session, name, access, _CHECK, [name, *access], after, after)
            if rc == 11:
                self.journal.record("rejected", candidate=_candidate(self.candidate))
                self.rejected = True
            require(rc == 0, "The corrected copy did not pass its focused check.")
        self.check_usage()
        self._recheck(session)
        require(_manifest(self.candidate) == (after, self.file_ids))
        self.journal.record("verified", candidate=_candidate(self.candidate))
        self._recheck(session)
