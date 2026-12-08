"""Strict reader for the repository's single stable product-version identity."""

from __future__ import annotations

import re
import stat
from pathlib import Path


_VERSION = re.compile(rb"v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\Z")
_MAX_VERSION_BYTES = 128


class ProjectVersionError(ValueError):
    """The canonical project version file is missing or malformed."""


def parse_project_version(raw: bytes) -> str:
    if not isinstance(raw, bytes):
        raise ProjectVersionError("Project version must be read as bytes.")
    if raw.endswith(b"\r\n"):
        raw = raw[:-2]
    elif raw.endswith(b"\n"):
        raw = raw[:-1]
    if _VERSION.fullmatch(raw) is None:
        raise ProjectVersionError("Project version must be exactly one stable vMAJOR.MINOR.PATCH identity.")
    return raw.decode("ascii")


def read_project_version(root: Path) -> str:
    path = root / ".project-version"
    try:
        metadata = path.lstat()
        if not stat.S_ISREG(metadata.st_mode) or path.is_symlink():
            raise ProjectVersionError("Canonical project version must be a regular, non-linked file.")
        with path.open("rb") as stream:
            raw = stream.read(_MAX_VERSION_BYTES + 1)
        if len(raw) > _MAX_VERSION_BYTES:
            raise ProjectVersionError("Canonical project version file exceeds its size limit.")
        return parse_project_version(raw)
    except ProjectVersionError:
        raise
    except OSError as error:
        raise ProjectVersionError(f"Cannot read canonical project version: {path}") from error
