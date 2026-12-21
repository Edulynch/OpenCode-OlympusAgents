"""An explicit, immutable input set. Model output is data, never a path or a patch."""

import difflib
import hashlib
import io
import ntpath
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path, PureWindowsPath


class WorkError(ValueError):
    """Short diagnostics safe to display without a model payload or file contents."""


MAX_BYTES = 128 * 1024
MAX_EDITS = 48
BOM = b"\xef\xbb\xbf"


def _valid_text(text):
    return not re.search(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069\ud800-\udfff]", text)


def _reserved(part):
    if hasattr(ntpath, "isreserved"):
        return ntpath.isreserved(part)
    return PureWindowsPath(part).is_reserved()


def _relative(name, mode):
    parts = name.replace("\\", "/").split("/")
    for part in parts:
        if (not re.fullmatch(r"[\w@+][\w .@+(),\[\]-]*", part) or part.endswith((" ", "."))
                or _reserved(part) or part.casefold() in {
                    "auth.json", "credentials", "credentials.json", "id_rsa", "id_ed25519",
                    "secrets", "secrets.json", "node_modules",
                } or part.lower().endswith((".pem", ".key", ".p12", ".pfx", ".env"))):
            raise WorkError("Use plain relative source paths. Hidden, reserved and credential paths are excluded.")
    if mode != "context" and parts[-1].lower() in {"agents.md", "agents.override.md"}:
        raise WorkError("Project instructions may only be supplied as --context.")
    return "/".join(parts)


@dataclass(frozen=True)
class Source:
    name: str
    mode: str
    text: str
    newline: str
    bom: bool
    identity: tuple = field(default=(), repr=False)

    def encode(self, text):
        return (BOM if self.bom else b"") + text.replace("\n", self.newline).encode()

    def describe(self):
        raw = self.encode(self.text)
        return {"file": self.name, "access": self.mode, "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest() if self.mode != "new" else None}


def revision(target):
    """Pin Git projects at run time. Plain source folders need no Git installation."""
    marker = next((p / ".git" for p in (target, *target.parents)
                   if os.path.lexists(p / ".git")), None)
    if marker is None:
        return None
    # Never resolve a program from the target or an implicit current directory.
    binary = "git.exe" if os.name == "nt" else "git"
    candidates = (Path(part) / binary for part in os.get_exec_path() if Path(part).is_absolute())
    git = next((p.resolve() for p in candidates if p.is_file()
                and not p.resolve().is_relative_to(marker.parent.resolve())), None)
    message = "Cannot pin the Git revision. Check the repository and the external Git executable."
    if not git:
        raise WorkError(message)
    env = {k: v for k, v in os.environ.items() if k.upper() in ("SYSTEMROOT", "WINDIR")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_NO_LAZY_FETCH="1",
               GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0")
    try:
        result = subprocess.run([str(git), "--no-optional-locks", "--no-replace-objects",
                                 "-C", str(target), "rev-parse", "--verify", "HEAD"],
                                cwd=git.parent, env=env, timeout=5, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise WorkError(message) from exc
    head = result.stdout.strip()
    if result.returncode or not re.fullmatch(rb"[0-9a-f]{40}(?:[0-9a-f]{24})?", head):
        raise WorkError(message)
    return marker.parent, head


def _parents(target, path):
    # New files may have missing ancestors. Pin the existing prefix too.
    chain = []
    for parent in reversed(path.relative_to(target).parents):
        try:
            stat = (target / parent).lstat()
        except FileNotFoundError:
            break
        if not stat.st_ino:
            raise WorkError("Cannot verify a selected directory.")
        chain.append((stat.st_dev, stat.st_ino))
    return tuple(chain)


def _file(stat):
    if stat.st_nlink != 1 or not stat.st_ino:
        raise WorkError("Cannot verify a unique source file.")
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns


def snapshot(target, selection, renderer):
    """Read only named local files, preserving the original bytes for freshness checks."""
    if not 1 <= len(selection) <= 24:
        raise WorkError("Select 1–24 files with --file, --context or --new.")
    if not target.is_absolute() or ".." in target.parts or target.parent == target or target.drive.startswith("\\\\"):
        raise WorkError("Select a local project directory.")
    out = {}
    seen = set()
    remaining = MAX_BYTES
    try:
        renderer._validate_output_path(target, directory=True)
        if not target.is_dir():
            raise WorkError("Project directory does not exist.")
        for mode, supplied in selection:
            name = _relative(supplied, mode)
            key = name.casefold()
            if any(key == x or key.startswith(x + "/") or x.startswith(key + "/") for x in seen):
                raise WorkError("Each file must have one distinct path and access level.")
            seen.add(key)
            path = target / name
            renderer._validate_output_path(path, directory=False, boundary=target)
            identity = _parents(target, path)
            if mode == "new":
                if os.path.lexists(path):
                    raise WorkError("A --new path already exists. Review it before using --file.")
                raw = b""
            else:
                with path.open("rb") as stream:
                    before = os.fstat(stream.fileno())
                    file_key = _file(before)
                    raw = stream.read(remaining + 1)
                    after = os.fstat(stream.fileno())
                    # Windows Python 3.12 can expose different ctime values by handle and path.
                    # Compare ctime only between handles, including across snapshot rechecks.
                    if (before.st_ctime_ns != after.st_ctime_ns or file_key != _file(after)
                            or file_key != _file(path.lstat())):
                        raise WorkError("A selected file changed while reading the snapshot.")
                    identity += ((*file_key, before.st_ctime_ns),)
                remaining -= len(raw)
                if remaining < 0:
                    raise WorkError("Select at most 128 KiB of source text in total.")
            text = raw.decode("utf-8-sig")
            newline = "\r\n" if "\r\n" in text else "\n"
            text = text.replace(newline, "\n")
            item = Source(name, mode, text, newline, raw.startswith(BOM), identity)
            if not _valid_text(text) or item.encode(text) != raw:
                raise WorkError("Supply UTF-8 text with consistent LF or CRLF line endings.")
            out[name] = item
    except (renderer.RenderError, OSError, UnicodeError) as exc:
        raise WorkError("Can't read the selected UTF-8 sources. Check paths, links and permissions.") from exc
    return out


def _replace(text, edits):
    # Resolve every span against the original. A replacement cannot create a later anchor.
    changes = []
    for search, replace in edits:
        start = text.find(search)
        if (not search and text) or start < 0 or text.find(search, start + 1) >= 0 or search == replace:
            raise WorkError("Use a unique exact search per edit. Empty search is for empty or new files.")
        changes.append((start, start + len(search), replace))
    result = []
    cursor = 0
    for start, end, replace in sorted(changes):
        if start < cursor or (start == end and len(changes) > 1):
            raise WorkError("Edits cannot overlap. Supply a single edit for a new file.")
        result.extend((text[cursor:start], replace))
        cursor = end
    result.append(text[cursor:])
    return "".join(result)


def _diff(source, after):
    name = source.name
    old = "a/" + name
    new = "b/" + name
    yield f"diff --git {old} {new}\n"
    if source.mode == "new":
        yield "new file mode 100644\n"
        old = "/dev/null"

    def lines(text):
        return io.StringIO(source.encode(text).decode()).readlines()

    # A tab separates filenames containing spaces from timestamps in unified diffs.
    for line in difflib.unified_diff(lines(source.text), lines(after),
                                    old + ("\t" if " " in old else ""), new + ("\t" if " " in new else "")):
        yield line
        if not line.endswith("\n"):
            yield "\n\\ No newline at end of file\n"


def proposal(sources, edits):
    patch, updated = materialize(sources, edits)
    return patch, list(updated)


def materialize(sources, edits):
    """Produce the patch and the exact candidate bytes from one validated edit set."""
    if not isinstance(edits, list) or not 1 <= len(edits) <= MAX_EDITS:
        raise WorkError("Send 1–48 exact replacements together.")
    grouped = {}
    total = 0
    for edit in edits:
        if (not isinstance(edit, dict) or set(edit) != {"file", "search", "replace"}
                or not all(isinstance(x, str) and _valid_text(x) for x in edit.values())):
            raise WorkError("Each edit needs file, search and replace strings using LF.")
        name = edit["file"]
        if name not in sources or sources[name].mode not in ("edit", "new"):
            raise WorkError("Only the exact --file and --new names can be proposed.")
        total += len(edit["replace"].encode()) + len(edit["search"].encode())
        if total > MAX_BYTES:
            raise WorkError("Reduce the size of the proposed edits.")
        grouped.setdefault(name, []).append((edit["search"], edit["replace"]))
    parts = []
    updated = {}
    for name, operations in grouped.items():
        source = sources[name]
        after = _replace(source.text, operations)
        if after == source.text:
            raise WorkError("The proposal contains an unchanged file.")
        parts.extend(_diff(source, after))
        updated[name] = source.encode(after)
    return "".join(parts).encode(), updated
