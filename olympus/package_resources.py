"""Resolve checkout resources or materialize the resources bundled in a wheel."""

from __future__ import annotations

from importlib.resources import files
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory

from .project_version import ProjectVersionError, read_project_version


_BUNDLED_FILES = (
    ".project-version",
    "install.ps1",
    "scripts/bootstrap.ps1",
    "scripts/global-install.ps1",
    "scripts/retired-preferences.ps1",
    "scripts/model-catalog.ps1",
    "scripts/render_harnesses.py",
    "scripts/olympus_cli.py",
    "scripts/olympus",
    "scripts/target-writer-lock.ps1",
    "scripts/launch-latest.ps1",
    "scripts/launch-latest.py",
    "opencode.jsonc",
    "olympus/harnesses/opencode/extensions/engram.toml",
    "olympus/harnesses/opencode/extensions/evospec.toml",
    ".opencode/agents/atlas.md",
    ".opencode/agents/kael.md",
    ".opencode/agents/kovan.md",
    ".opencode/agents/talos.md",
    ".opencode/agents/vera.md",
    ".opencode/agents/veyra.md",
    ".opencode/plugins/olympus-activity/activity.ts",
    ".opencode/plugins/olympus-activity/tui.tsx",
    ".opencode/scripts/olympus-shell-deadline/index.ts",
    ".opencode/scripts/worktree-setup.ps1",
)
_MATERIALIZED_MARKER = ".olympus-package-source"
_source_temporary: TemporaryDirectory | None = None
_materialized_root: Path | None = None


class PackageResourceError(RuntimeError):
    """The installed distribution is missing a required bundled resource."""


def _has_bundled_resources() -> bool:
    package = f"{__package__}.source"
    try:
        files(package)
    except ModuleNotFoundError as error:
        if error.name != package:
            raise
        return False
    return True


def _is_checkout(root: Path) -> bool:
    return all(
        (root / relative).is_file()
        for relative in ("install.ps1", "scripts/render_harnesses.py", "olympus/core/models.toml")
    )


def installed_version() -> str | None:
    """Read the installed version marker without staging the resource tree.

    Checkouts and non-filesystem resource providers keep the normal source
    resolution path.
    """
    if _is_checkout(Path(__file__).resolve().parent.parent):
        return None
    try:
        if not _has_bundled_resources():
            return None
        marker = files(f"{__package__}.source").joinpath(".project-version")
        if not isinstance(marker, Path):
            return None
        return read_project_version(marker.parent)
    except (ModuleNotFoundError, OSError, ProjectVersionError, TypeError) as error:
        raise PackageResourceError(f"Cannot read installed Olympus version: {error}") from error


def installed_commit() -> str:
    """Read uv's recorded VCS commit when the installed package has one."""
    import json
    import re
    from importlib.metadata import PackageNotFoundError, distribution

    try:
        metadata = json.loads(distribution("olympusagents").read_text("direct_url.json") or "{}")
        commit = metadata.get("vcs_info", {}).get("commit_id", "")
        if isinstance(commit, str) and re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", commit):
            return commit
    except (PackageNotFoundError, OSError, ValueError, AttributeError):
        pass
    return "unknown"


def _copy_package_tree(source, destination: Path, relative: tuple[str, ...] = ()) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    for item in sorted(source.iterdir(), key=lambda entry: entry.name):
        if item.name == "__pycache__" or item.name.endswith((".pyc", ".pyo")):
            continue
        if not relative and item.name == "source":
            continue
        target = destination / item.name
        if item.is_dir():
            _copy_package_tree(item, target, (*relative, item.name))
        elif item.is_file():
            target.write_bytes(item.read_bytes())
        else:
            raise PackageResourceError(f"Unsupported bundled package resource: {'/'.join((*relative, item.name))}")


def _materialize_source_root() -> Path:
    global _source_temporary, _materialized_root
    if _materialized_root is not None:
        return _materialized_root

    temporary = TemporaryDirectory(prefix="olympus-source-")
    root = Path(temporary.name)
    try:
        _copy_package_tree(files(__package__), root / "olympus")
        bundled = files(f"{__package__}.source")
        for relative in _BUNDLED_FILES:
            resource = bundled
            for part in PurePosixPath(relative).parts:
                resource = resource.joinpath(part)
            if not resource.is_file():
                raise PackageResourceError(f"Missing bundled source resource: {relative}")
            destination = root.joinpath(*PurePosixPath(relative).parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            content = resource.read_bytes()
            if relative == "opencode.jsonc" or relative.startswith(".opencode/"):
                # Git may check out generated resources as CRLF; renderer output is LF.
                content = content.replace(b"\r\n", b"\n")
            destination.write_bytes(content)
        read_project_version(root)
        (root / _MATERIALIZED_MARKER).write_text("bundled package resources\n", encoding="utf-8")
    except (ModuleNotFoundError, OSError, ProjectVersionError, TypeError) as error:
        temporary.cleanup()
        raise PackageResourceError(f"Cannot materialize installed Olympus resources: {error}") from error
    except PackageResourceError:
        temporary.cleanup()
        raise

    _source_temporary = temporary
    _materialized_root = root.resolve()
    return _materialized_root


def source_root() -> Path:
    """Return the checkout root, or a private temporary source tree for a wheel."""
    package_root = Path(__file__).resolve().parent
    checkout = package_root.parent
    if _is_checkout(checkout):
        return checkout
    if not _has_bundled_resources():
        raise PackageResourceError(
            "Installed Olympus distribution is missing its bundled source resources."
        )
    return _materialize_source_root()


def is_materialized_source(root: Path) -> bool:
    """Identify the read-only temporary source tree created for an installed wheel."""
    try:
        resolved = root.resolve()
        return (
            resolved == _materialized_root
            or (resolved / _MATERIALIZED_MARKER).is_file()
        )
    except (OSError, RuntimeError):
        return False
