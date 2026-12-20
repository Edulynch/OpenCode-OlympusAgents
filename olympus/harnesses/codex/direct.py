"""Optional EvoSpec Direct port for a host-bound Kovan executor. No shell fallback."""

from dataclasses import dataclass
import json
from pathlib import Path

from .diagnostics import diagnose


class Unavailable(ValueError):
    """No dispatch. Other Olympus work can continue independently."""


@dataclass(frozen=True)
class Invocation:
    root: Path
    effect: str
    argv: tuple[str, ...]
    stdin: bytes


READS = {"status", "list", "use", "tasks", "review", "constitution", "stack", "verify_preflight"}
WRITES = {"use", "plan", "implement", "verify"}


def _check(root, renderer, executor):
    if (executor is None or executor.root != root or executor.actor != "kovan"
            or executor.parent != "kael" or not root.is_absolute() or ".." in root.parts):
        raise Unavailable("A host-bound Kovan executor at the trusted root is required.")
    paths = {"python": executor.python, "package": executor.package}
    if not all(isinstance(path, Path) and path.is_absolute() for path in paths.values()):
        raise Unavailable("Missing trusted Direct runtime paths.")
    evidence = diagnose(root, renderer, paths, "absent", None)
    if evidence["installation"] != "files_match" or evidence["runtime_binding"] != "matches_supplied_paths":
        raise Unavailable("Check the optional Direct installation and binding before dispatch.")


def dispatch(root, renderer, executor, tool, operation, *, revision=None, data=None):
    """Dispatch once through a trusted native host. Never take the executor from task data.

    authorize(invocation) must bind the exact request to native permissions and identity.
    It returns a zero-argument one-shot continuation, or no continuation on refusal.
    The host retains its thread and validates the binding again at execution.
    """
    if (tool not in ("read", "write") or not isinstance(operation, str)
            or operation not in (READS if tool == "read" else WRITES)):
        raise Unavailable("Protected or unsupported operation. Leave it pending.")
    if (revision is None and (tool == "write" or operation == "verify_preflight")
            or revision is not None and (type(revision) is not int or revision < 0)):
        raise Unavailable("Read the current revision before continuing.")
    if data is None:
        data = {}
    if not isinstance(data, dict) or data.keys() & {
        "session_id", "threadId", "thread_id", "CODEX_THREAD_ID", "_meta", "root", "actor",
        "role", "executor", "permission", "permissions", "approval", "approved", "native",
        "sandbox", "write_granted", "shell_observation", "decision_observation",
    }:
        raise Unavailable("Caller-supplied host metadata is not accepted.")
    if operation == "implement" and (data.get("phase") not in ("start", "begin", "report")
                                     or data.get("phase") == "start" and data.get("close_feature") is not False):
        raise Unavailable("Only ordinary implementation is supported.")
    raw = json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
    if len(raw) > 1024 * 1024:
        raise Unavailable("Direct input exceeds 1 MiB.")
    argv = ("evospec", "direct", tool, operation, "--ordinary", "--data", "-")
    if revision is not None:
        argv += ("--revision", str(revision))
    _check(root, renderer, executor)
    invoke = executor.authorize(Invocation(root, tool, argv, raw))
    if not callable(invoke):
        raise Unavailable("No native authorization. Stop without retry or transport change.")
    _check(root, renderer, executor)
    return invoke()
