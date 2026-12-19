"""An explicit, immutable input set. Model output is data, never a path or a patch."""

import difflib
import hashlib
import io
import ntpath
import re
from dataclasses import dataclass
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

    def encode(self, text):
        return (BOM if self.bom else b"") + text.replace("\n", self.newline).encode()

    def describe(self):
        raw = self.encode(self.text)
        return {"file": self.name, "access": self.mode, "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest() if self.mode != "new" else None}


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
            if mode == "new":
                if path.exists():
                    raise WorkError("A --new path already exists. Review it before using --file.")
                raw = b""
            else:
                with path.open("rb") as stream:
                    raw = stream.read(remaining + 1)
                remaining -= len(raw)
                if remaining < 0:
                    raise WorkError("Select at most 128 KiB of source text in total.")
            text = raw.decode("utf-8-sig")
            newline = "\r\n" if "\r\n" in text else "\n"
            text = text.replace(newline, "\n")
            item = Source(name, mode, text, newline, raw.startswith(BOM))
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
    for name, operations in grouped.items():
        source = sources[name]
        after = _replace(source.text, operations)
        if after == source.text:
            raise WorkError("The proposal contains an unchanged file.")
        parts.extend(_diff(source, after))
    return "".join(parts).encode(), list(grouped)
