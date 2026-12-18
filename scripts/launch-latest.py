#!/usr/bin/env python3
"""Acquire one immutable Olympus release and route its Linux lifecycle."""

from __future__ import annotations

# Olympus pinned-install protocol: 1
# Keep this exact column-zero line to advertise support for bootstrap --_pinned.
# Olympus force-update protocol: 1
# Keep this exact column-zero line to advertise support for bootstrap --force.
# Olympus bootstrap-update protocol: 1
# Keep this exact column-zero line to advertise support for explicit bootstrap update.

import argparse
import base64
import datetime as dt
import hashlib
import importlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path, PurePosixPath


_OWNER = "Edulynch"
_REPOSITORY = "OpenCode-OlympusAgents"
_API = f"https://api.github.com/repos/{_OWNER}/{_REPOSITORY}"
_RELEASE_TAG = re.compile(r"v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\Z")
_SHA = re.compile(r"[0-9a-f]{40}\Z")
_GIT_BLOB_SHA = re.compile(r"[0-9a-f]{40}\Z")
_MAX_JSON = 4 * 1024 * 1024
_MAX_LAUNCHER = 512 * 1024
_MAX_ARCHIVE = 100 * 1024 * 1024
_MAX_ARCHIVE_MEMBERS = 20_000
_MAX_ARCHIVE_BYTES = 256 * 1024 * 1024
_MAX_FILE_BYTES = 16 * 1024 * 1024
_OFFICIAL_HOSTS = frozenset(("api.github.com", "codeload.github.com", "github.com"))
_ROLE_NAMES = (
    "kael", "atlas", "veyra", "kovan", "vera", "talos",
)
_PYTHON_FILES = (
    "olympus/__init__.py",
    "olympus/__main__.py",
    "olympus/cli.py",
    "olympus/config_apply.py",
    "olympus/config_apply_transaction.py",
    "olympus/doctor.py",
    "olympus/extensions.py",
    "olympus/global_apply.py",
    "olympus/global_install.py",
    "olympus/global_readonly.py",
    "olympus/install_manifest.py",
    "olympus/install_routing.py",
    "olympus/model_edit.py",
    "olympus/models_catalog.py",
    "olympus/package_resources.py",
    "olympus/profiles.py",
    "olympus/studio_bridge.py",
    "olympus/studio_web.py",
    "olympus/project_version.py",
    "olympus/source_edit.py",
    "olympus/user_config.py",
)
_STATIC_FILES = (
    "studio/package.json",
    "studio/package-lock.json",
    "studio/index.html",
    "studio/logo.svg",
    "studio/tsconfig.json",
    "studio/src/api.ts",
    "studio/src/i18n.ts",
    "studio/src/main.tsx",
    "studio/src/style.css",
    "docs/assets/olympus-cover.png",
    ".project-version",
    "LICENSE",
    "MANIFEST.in",
    "README.md",
    "pyproject.toml",
    "olympus/core/models.toml",
    "olympus/core/identities.toml",
    "olympus/core/models-dev.json",
    "olympus/policies/orchestration.toml",
    "olympus/policies/routing.md",
    "olympus/policies/maintenance-context.md",
    "olympus/harnesses/capabilities.toml",
    "olympus/harnesses/opencode/config.jsonc",
    "olympus/harnesses/opencode/extensions/engram.toml",
    "olympus/harnesses/opencode/extensions/evospec.toml",
    "olympus/harnesses/opencode/activity.ts",
    "olympus/harnesses/opencode/tui.tsx",
    "olympus/harnesses/opencode/worktree-setup.ps1",
    "olympus/harnesses/opencode/shell-deadline/index.ts",
    "olympus/harnesses/opencode/global-permissions.jsonc",
    "scripts/render_harnesses.py",
    "scripts/olympus_cli.py",
    "scripts/olympus",
    "scripts/bootstrap.ps1",
    "scripts/global-install.ps1",
    "scripts/retired-preferences.ps1",
    "scripts/model-catalog.ps1",
    "scripts/target-writer-lock.ps1",
    "scripts/launch-latest.ps1",
    "scripts/launch-latest.py",
    "install.ps1",
)
_PACKAGE_FILES = frozenset(
    (
        *_PYTHON_FILES,
        *_STATIC_FILES,
        *(f"olympus/roles/{role}.md" for role in _ROLE_NAMES),
        *(f"olympus/harnesses/opencode/agent-metadata/{role}.md" for role in _ROLE_NAMES),
        *(f"olympus/harnesses/opencode/agent-prompts/{role}.md" for role in _ROLE_NAMES),
    )
)
_GENERATED_FILES = frozenset(
    {
        "opencode.jsonc",
        ".opencode/plugins/olympus-activity/activity.ts",
        ".opencode/plugins/olympus-activity/tui.tsx",
        ".opencode/scripts/worktree-setup.ps1",
        ".opencode/scripts/olympus-shell-deadline/index.ts",
        *(f".opencode/agents/{role}.md" for role in _ROLE_NAMES),
    }
)
_RELEASE_FILES = _PACKAGE_FILES | _GENERATED_FILES


class ReleaseError(RuntimeError):
    def __init__(self, message: str, code: int = 3, kind: str = "release_invalid"):
        super().__init__(message)
        self.code = code
        self.kind = kind


@dataclass(frozen=True, slots=True)
class Release:
    version: str
    commit: str
    tree: str
    published_at: str


class _OfficialRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        parsed = urllib.parse.urlsplit(new_url)
        if (parsed.scheme != "https" or parsed.hostname not in _OFFICIAL_HOSTS
                or parsed.username is not None or parsed.password is not None):
            raise ReleaseError("GitHub redirected release acquisition to a non-official HTTPS host.")
        return super().redirect_request(request, file_pointer, code, message, headers, new_url)


class _HTTPTransport:
    """Fixed-host, bounded HTTPS transport; environment proxies are not consulted."""

    def __init__(self):
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            urllib.request.HTTPSHandler(),
            _OfficialRedirect(),
        )

    def get(self, url: str, *, limit: int) -> tuple[str, bytes]:
        parsed = urllib.parse.urlsplit(url)
        if (parsed.scheme != "https" or parsed.hostname not in _OFFICIAL_HOSTS
                or parsed.username is not None or parsed.password is not None):
            raise ReleaseError("Release acquisition URL is not an official HTTPS endpoint.")
        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": "OlympusAgents-Linux-Installer",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        try:
            with self.opener.open(request, timeout=30) as response:
                final_url = response.geturl()
                final = urllib.parse.urlsplit(final_url)
                if (final.scheme != "https" or final.hostname not in _OFFICIAL_HOSTS
                        or final.username is not None or final.password is not None):
                    raise ReleaseError("Release acquisition ended at a non-official HTTPS URL.")
                raw = response.read(limit + 1)
                if len(raw) > limit:
                    raise ReleaseError("Official release response exceeded its bounded size.")
                return final_url, raw
        except ReleaseError:
            raise
        except (OSError, urllib.error.URLError, TimeoutError) as error:
            raise ReleaseError(f"Could not read official release metadata or bytes: {error}") from error


def _no_duplicate_keys(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON field: {key}")
        result[key] = value
    return result


def _json(transport, url: str, *, limit: int = _MAX_JSON) -> dict:
    _, raw = transport.get(url, limit=limit)
    try:
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_no_duplicate_keys,
            parse_constant=lambda token: (_ for _ in ()).throw(ValueError(token)),
        )
    except (UnicodeError, ValueError, TypeError) as error:
        raise ReleaseError(f"Official GitHub JSON is invalid: {url}") from error
    if not isinstance(value, dict):
        raise ReleaseError(f"Official GitHub metadata has an unexpected shape: {url}")
    return value


def _published_timestamp(value: object, *, label: str = "Latest") -> dt.datetime:
    if not isinstance(value, str) or re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})",
        value,
    ) is None:
        raise ReleaseError(f"{label} stable release has no timezone-aware published_at timestamp.")
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ReleaseError(f"{label} stable release published_at timestamp is invalid.") from error
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ReleaseError(f"{label} stable release published_at timestamp has no timezone.")
    if parsed > dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=5):
        raise ReleaseError(f"{label} stable release published_at timestamp is in the future.")
    return parsed.astimezone(dt.timezone.utc)


def _select_release(transport, url: str, expected_tag: str | None = None) -> Release:
    metadata = _json(transport, url)
    label = "Latest" if expected_tag is None else "Selected"
    for key, expected in (("immutable", True), ("draft", False), ("prerelease", False)):
        if type(metadata.get(key)) is not bool or metadata[key] is not expected:
            raise ReleaseError(f"{label} release metadata does not assert {key}={str(expected).lower()}.")
    version = metadata.get("tag_name")
    if not isinstance(version, str) or _RELEASE_TAG.fullmatch(version) is None:
        label = "latest" if expected_tag is None else "selected"
        raise ReleaseError(f"GitHub {label} release is not a supported stable Olympus version.")
    if expected_tag is not None and version != expected_tag:
        raise ReleaseError("GitHub release tag does not match the requested stable Olympus version.")
    timestamp = _published_timestamp(metadata.get("published_at"), label=label)
    commit_info = _json(transport, f"{_API}/commits/{version}")
    commit = commit_info.get("sha")
    tree = commit_info.get("commit", {}).get("tree", {}).get("sha")
    if not isinstance(commit, str) or _SHA.fullmatch(commit) is None:
        raise ReleaseError("The selected immutable release does not resolve to a full commit SHA.")
    if not isinstance(tree, str) or _SHA.fullmatch(tree) is None:
        raise ReleaseError("The selected immutable release has no valid Git tree identity.")
    return Release(version, commit, tree, timestamp.isoformat().replace("+00:00", "Z"))


def _select_latest(transport=None) -> Release:
    transport = transport or _HTTPTransport()
    return _select_release(transport, f"{_API}/releases/latest")


def _select_tag(transport, tag: str) -> Release:
    if not isinstance(tag, str) or _RELEASE_TAG.fullmatch(tag) is None:
        raise ReleaseError("Requested release is not a supported stable Olympus version.")
    return _select_release(transport, f"{_API}/releases/tags/{tag}", expected_tag=tag)


def _git_blob_sha(raw: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


def _fetch_launcher(transport, release: Release) -> tuple[bytes, str]:
    path = "scripts/launch-latest.py"
    url = f"{_API}/contents/{path}?ref={release.commit}"
    metadata = _json(transport, url, limit=_MAX_LAUNCHER * 2)
    if (metadata.get("type") != "file" or metadata.get("path") != path
            or metadata.get("encoding") != "base64"
            or type(metadata.get("size")) is not int
            or not 0 < metadata["size"] <= _MAX_LAUNCHER):
        raise ReleaseError("Official contents metadata does not identify the expected launcher file.")
    expected_html = f"https://github.com/{_OWNER}/{_REPOSITORY}/blob/{release.commit}/{path}"
    if metadata.get("html_url") != expected_html:
        raise ReleaseError("Official launcher contents identity does not match the selected commit and path.")
    blob_sha = metadata.get("sha")
    if not isinstance(blob_sha, str) or _GIT_BLOB_SHA.fullmatch(blob_sha) is None:
        raise ReleaseError("Official launcher contents metadata has no valid Git blob digest.")
    encoded = metadata.get("content")
    if not isinstance(encoded, str):
        raise ReleaseError("Official launcher contents response is incomplete.")
    try:
        raw = base64.b64decode("".join(encoded.split()), validate=True)
    except (ValueError, base64.binascii.Error) as error:
        raise ReleaseError("Official launcher contents are not valid base64.") from error
    if len(raw) != metadata["size"] or _git_blob_sha(raw) != blob_sha:
        raise ReleaseError("Official launcher bytes do not match their GitHub path, size, or digest.")
    return raw, blob_sha


def _verify_bootstrap(transport, release: Release, expected: tuple[str, str, str],
                      launcher_path: Path) -> None:
    version, commit, blob_sha = expected
    if (release.version, release.commit) != (version, commit):
        raise ReleaseError("Selected immutable release changed after the public bootstrap selected it.")
    try:
        running = launcher_path.read_bytes()
    except OSError as error:
        raise ReleaseError(f"Cannot verify the isolated bootstrap launcher: {error}") from error
    if _git_blob_sha(running) != blob_sha:
        raise ReleaseError("Isolated bootstrap launcher bytes differ from the selected official Git blob.")
    official, official_sha = _fetch_launcher(transport, release)
    if official_sha != blob_sha or official != running:
        raise ReleaseError("Official launcher path, commit, and executing bytes do not match.")


def _safe_archive_path(name: str) -> str:
    if (not isinstance(name, str) or not name or "\\" in name or "\0" in name
            or any(ord(char) < 32 or ord(char) == 127 for char in name)):
        raise ReleaseError("Release archive contains an invalid member name.")
    if name.startswith("/"):
        raise ReleaseError("Release archive contains an absolute member path.")
    clean = name[:-1] if name.endswith("/") else name
    parts = clean.split("/")
    if (not clean or any(part in ("", ".", "..") or ":" in part for part in parts)):
        raise ReleaseError("Release archive contains an unsafe or non-canonical member path.")
    return clean


def _fetch_tree(transport, release: Release) -> dict[str, str]:
    url = f"{_API}/git/trees/{release.tree}?recursive=1"
    metadata = _json(transport, url, limit=_MAX_JSON)
    if metadata.get("sha") != release.tree or metadata.get("truncated") is not False:
        raise ReleaseError("Official release tree metadata is incomplete or truncated.")
    entries = metadata.get("tree")
    if not isinstance(entries, list) or len(entries) > _MAX_ARCHIVE_MEMBERS:
        raise ReleaseError("Official release tree exceeds its bounded member inventory.")
    recorded: dict[str, str] = {}
    seen: set[str] = set()
    required_files = _RELEASE_FILES
    for entry in entries:
        if not isinstance(entry, dict):
            raise ReleaseError("Official release tree contains a malformed entry.")
        path = _safe_archive_path(entry.get("path"))
        if path in seen:
            raise ReleaseError("Official release tree contains a duplicate path.")
        seen.add(path)
        if path not in required_files:
            continue
        if (entry.get("type") != "blob" or entry.get("mode") not in ("100644", "100755")
                or not isinstance(entry.get("sha"), str)
                or _GIT_BLOB_SHA.fullmatch(entry["sha"]) is None):
            raise ReleaseError(f"Required release source is not a regular Git blob: {path}")
        recorded[path] = entry["sha"]
    if set(recorded) != required_files:
        missing = sorted(required_files - set(recorded))
        raise ReleaseError(f"Immutable release tree is missing required payload files: {', '.join(missing[:5])}")
    return recorded


def _archive_root_name(commit: str) -> tuple[str, str]:
    prefix = f"{_OWNER}-{_REPOSITORY}-"
    url = f"https://codeload.github.com/{_OWNER}/{_REPOSITORY}/legacy.tar.gz/{commit}"
    return prefix, url


def _extract_archive(raw: bytes, release: Release, tree: dict[str, str],
                     destination: Path) -> Path:
    if not isinstance(raw, bytes) or len(raw) > _MAX_ARCHIVE:
        raise ReleaseError("Official source archive exceeds its compressed-size bound.")
    root_prefix, _ = _archive_root_name(release.commit)
    root_name = None
    root_seen = False
    seen: set[str] = set()
    selected: dict[str, bytes] = {}
    member_count = 0
    total_size = 0
    try:
        archive = tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz")
    except (tarfile.TarError, OSError) as error:
        raise ReleaseError("Official source archive is not a valid gzip tarball.") from error
    with archive:
        for member in archive:
            member_count += 1
            if member_count > _MAX_ARCHIVE_MEMBERS:
                raise ReleaseError("Official source archive exceeds its member-count bound.")
            name = _safe_archive_path(member.name)
            parts = name.split("/")
            if root_name is None:
                root_name = parts[0]
                commit_suffix = root_name[len(root_prefix):] if root_name.startswith(root_prefix) else ""
                if (not commit_suffix or len(commit_suffix) < 7 or len(commit_suffix) > 40
                        or not re.fullmatch(r"[0-9a-f]+", commit_suffix)
                        or not release.commit.startswith(commit_suffix)):
                    raise ReleaseError("Source archive root does not identify the selected immutable commit.")
            if parts[0] != root_name:
                raise ReleaseError("Source archive contains more than one top-level root.")
            relative = "/".join(parts[1:])
            if not relative:
                if member.type != tarfile.DIRTYPE or member.size != 0:
                    raise ReleaseError("Source archive root is not a plain directory.")
                root_seen = True
            else:
                if relative in seen:
                    raise ReleaseError("Source archive contains a duplicate path.")
                seen.add(relative)
                if (any(
                    key in ("path", "linkpath", "size") or key.startswith("GNU.sparse")
                    for key in member.pax_headers
                ) or getattr(member, "sparse", None)):
                    raise ReleaseError("Source archive uses an overriding or sparse member header.")
                if member.type == tarfile.DIRTYPE:
                    if member.size != 0:
                        raise ReleaseError("Source archive directory has a nonzero payload size.")
                elif member.type in (tarfile.REGTYPE, tarfile.AREGTYPE):
                    if member.size < 0 or member.size > _MAX_FILE_BYTES:
                        raise ReleaseError("Source archive contains an oversized regular file.")
                    total_size += member.size
                    if total_size > _MAX_ARCHIVE_BYTES:
                        raise ReleaseError("Source archive exceeds its expanded-size bound.")
                    if relative in _RELEASE_FILES:
                        stream = archive.extractfile(member)
                        if stream is None:
                            raise ReleaseError(f"Required source archive member has no bytes: {relative}")
                        content = stream.read(member.size + 1)
                        if len(content) != member.size or _git_blob_sha(content) != tree.get(relative):
                            raise ReleaseError(f"Source archive bytes differ from the immutable Git tree: {relative}")
                        selected[relative] = content
                else:
                    raise ReleaseError("Source archive contains a link or special filesystem member.")
        if root_name is None or not root_seen or set(selected) != _RELEASE_FILES:
            raise ReleaseError("Source archive is missing one or more required canonical payload files.")

    try:
        destination.mkdir(mode=0o700)
        for relative, content in sorted(selected.items()):
            path = destination.joinpath(*PurePosixPath(relative).parts)
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            descriptor = os.open(
                path,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
                0o600,
            )
            try:
                with os.fdopen(descriptor, "wb", closefd=False) as stream:
                    stream.write(content)
                    stream.flush()
                    os.fsync(stream.fileno())
            finally:
                os.close(descriptor)
    except (OSError, ValueError) as error:
        raise ReleaseError(f"Cannot stage validated canonical release payload: {error}") from error
    return destination


def _download_source(transport, release: Release, tree: dict[str, str],
                    stage_root: Path) -> Path:
    _, url = _archive_root_name(release.commit)
    _, raw = transport.get(url, limit=_MAX_ARCHIVE)
    source = _extract_archive(raw, release, tree, stage_root / "source")
    return source


def _local_source_root() -> Path | None:
    path = Path(__file__).resolve()
    if (path.name == "launch-latest.py" and path.parent.name == "scripts"
            and (path.parent.parent / "olympus" / "global_install.py").is_file()):
        return path.parent.parent
    return None


def _load_lifecycle(source_root: Path, *, isolated_name: str | None = None):
    package_name = f"_olympus_release_{isolated_name or uuid.uuid4().hex}"
    init_path = source_root / "olympus" / "__init__.py"
    spec = importlib.util.spec_from_file_location(
        package_name, init_path, submodule_search_locations=[str(init_path.parent)],
    )
    if spec is None or spec.loader is None:
        raise ReleaseError("Cannot load the isolated immutable release package.")
    package = importlib.util.module_from_spec(spec)
    sys.modules[package_name] = package
    spec.loader.exec_module(package)
    return (
        importlib.import_module(f"{package_name}.global_install"),
        importlib.import_module(f"{package_name}.global_readonly"),
        importlib.import_module(f"{package_name}.cli"),
    )


def _validate_project_metadata(source_root: Path) -> None:
    try:
        project = tomllib.loads((source_root / "pyproject.toml").read_text(encoding="utf-8"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as error:
        raise ReleaseError(f"Verified release has invalid uv package metadata: {error}") from error
    metadata = project.get("project")
    dynamic_version = project.get("tool", {}).get("setuptools", {}).get("dynamic", {}).get("version", {})
    if (not isinstance(metadata, dict) or metadata.get("name") != "olympusagents"
            or metadata.get("dynamic") != ["version"]
            or metadata.get("scripts", {}).get("olympus") != "olympus.cli:main"
            or dynamic_version.get("file") != ".project-version"):
        raise ReleaseError("Verified release does not declare the expected Olympus uv tool package.")


def _validate_source(source_root: Path, lifecycle, release: Release,
                     tree: dict[str, str]) -> None:
    global_install, _, cli = lifecycle
    if set(tree) != _RELEASE_FILES:
        raise ReleaseError("Selected release payload does not match its exact authenticated inventory.")
    try:
        declared = cli.release_version(source_root)
        if declared != release.version:
            raise ReleaseError(
                f"Staged install.ps1 identity is {declared}, not selected release {release.version}.",
            )
        _validate_project_metadata(source_root)
        global_install._candidate(source_root, release.version, release.commit)
    except ReleaseError:
        raise
    except Exception as error:
        raise ReleaseError(f"Canonical release source failed package validation: {error}") from error


def _release_version_compare(global_install, left: str, right: str) -> int:
    comparison = global_install._version_compare(left, right)
    if comparison is None:
        raise ReleaseError("Installed and latest release versions cannot be ordered safely.")
    return comparison


def _change_plan(global_install, source_root: Path, release: Release, operation: str,
                 *, force: bool = False, refresh: bool = False) -> list[dict]:
    candidate = global_install._candidate(source_root, release.version, release.commit)
    try:
        root, root_identity = global_install._resolve_root(create=False)
    except global_install.GlobalInstallError:
        root = global_install.global_readonly.resolve_roots(("opencode",))["opencode"]
        global_install.global_readonly._root(root)
        if root.exists():
            raise
        if operation == "uninstall":
            return []
        if operation == "update":
            raise ReleaseError("Cannot preview update because the global OpenCode root is missing.")
        global_install._check_roots(candidate.source, root)
        return [
            {"action": "create", "path": path}
            for path in sorted((*candidate.expected, global_install._MANIFEST))
        ]
    global_install._check_roots(candidate.source, root)
    lock = global_install._existing_lock(root, root_identity)
    try:
        if global_install.config_apply_transaction.pending(root):
            raise ReleaseError("A pending global transaction blocks lifecycle preview.")
        manifest_raw, _ = global_install._read(root, global_install._MANIFEST)
        if refresh and manifest_raw is not None:
            operation = "update"
        if manifest_raw is not None and lock is None:
            raise ReleaseError("Global lifecycle preview requires the existing stable writer lock.")
        changes = (
            global_install._build_uninstall(root, candidate)
            if operation == "uninstall"
            else global_install._build_install(
                root, candidate, update=operation == "update", force=force,
            )
        )
        if operation == "update" and any(
            item.path in global_install.global_readonly._RETIRED_AGENTS and item.new is None
            for item in changes
        ):
            global_install._force_acl_preflight(root, root_identity, changes)
        return [
            {
                "action": "remove" if item.new is None else "create" if item.old is None else "update",
                "path": item.path,
            }
            for item in changes
        ]
    finally:
        if lock is not None:
            global_install.source_edit._release_lock(lock)


def _response(action: str, dry_run: bool, source_root: Path | None) -> dict:
    mode = "dry-run" if dry_run else "execute"
    return {
        "schema_version": 1,
        "operation": action,
        "result": "blocked",
        "context": {
            "source": str(source_root) if source_root else "official immutable release",
            "kind": "native_install_routing",
            "scope": "global",
            "harness": "opencode",
            "mode": mode,
        },
        "data": {
            "mode": mode,
            "engine": "scripts/launch-latest.py",
            "state": "not_started",
            "native_exit_code": None,
            "native_stdout": "",
            "native_stderr": "",
            "effects": "none_confirmed",
            "cwd_role": "ignored_for_global_target_resolution",
            "release_version": "latest stable",
        },
        "issues": [],
    }


def _plan_logs(plan: list[dict]) -> str:
    return "".join(f"{item['action'].upper()}: {item['path']}\n" for item in plan)


def _success(response: dict, release: Release | None, *, dry_run: bool,
             result: str, plan: list[dict] | None = None, outcome=None) -> tuple[dict, int]:
    data = response["data"]
    data.update({
        "native_exit_code": 0,
        "state": "preview" if dry_run else "ok",
        "effects": (
            "target_read_only_preview; temporary/cache effects may remain"
            if dry_run else "native_engine_confirmed_success"
        ),
        "installation_state": (
            "installed" if (response["operation"] == "install" and dry_run
                            and data.get("cli_tool", {}).get("installed_version"))
            else "not_installed" if response["operation"] == "install"
            else "not_removed" if response["operation"] == "uninstall"
            else "installed"
        ),
    })
    if release is not None:
        data.update({"release_version": release.version, "release_commit": release.commit})
        data["native_stdout"] += (
            f"OLYMPUS_RELEASE_SELECTED: tag={release.version} immutable=true "
            f"published_at={release.published_at}\n"
        )
    if plan is not None:
        data["plan"] = plan
        data["native_stdout"] += _plan_logs(plan)
    if outcome is not None:
        data.update({
            "installation_state": (
                "not_removed" if outcome.operation == "uninstall" and outcome.result == "no_changes"
                else "removed" if outcome.operation == "uninstall"
                else "installed"
            ),
            "changed_paths": list(outcome.changed_paths),
            "detail": outcome.detail,
            "lifecycle_result": outcome.result,
        })
        data["native_stdout"] += (
            f"OLYMPUS_GLOBAL_INSTALL: OPENCODE {outcome.version or 'absent'} "
            f"{outcome.result.upper()} ({len(outcome.changed_paths)} managed resources; "
            f"root={outcome.root})\n"
        )
    if (not dry_run and response["operation"] == "uninstall"
            and data.get("cli_tool", {}).get("state") == "uninstalled"):
        data["installation_state"] = "removed"
    response["result"] = "preview" if dry_run else "ok"
    return response, 0


def _failure(response: dict, error: BaseException, *, effects_started: bool) -> tuple[dict, int]:
    code = getattr(error, "code", 3)
    if not isinstance(code, int) or code not in (1, 2, 3, 4):
        code = 4 if effects_started else 1
    if effects_started and code != 4:
        code = 4
    result = {1: "failed", 2: "failed", 3: "blocked", 4: "unconfirmed"}[code]
    response["result"] = result
    response["data"].update({
        "state": "unconfirmed" if code == 4 else "not_started" if code == 3 else "failed",
        "effects": (
            "unconfirmed_after_native_failure" if code == 4
            else "none_confirmed" if code == 3
            else "target_read_only_preview; temporary/cache effects may remain"
            if response["data"]["mode"] == "dry-run"
            else "none_confirmed"
        ),
        "native_exit_code": code,
        "native_stderr": str(error),
    })
    response["issues"].append({
        "code": getattr(error, "kind", "lifecycle_unconfirmed" if code == 4 else "lifecycle_failed"),
        "message": str(error),
    })
    return response, code


_UV_LIST_TIMEOUT = 30
_UV_TOOL_TIMEOUT = 1200
_UV_PACKAGE = "olympusagents"
_UV_VERSION = re.compile(
    r"v?(?P<major>0|[1-9][0-9]*)\.(?P<minor>0|[1-9][0-9]*)\."
    r"(?P<patch>0|[1-9][0-9]*)(?:(?P<stage>a|b|rc)(?P<sequence>0|[1-9][0-9]*))?\Z"
)


def _uv_executable() -> str:
    executable = shutil.which("uv")
    if executable is None:
        raise ReleaseError(
            "uv is required to manage the Olympus CLI; install uv and rerun the operation.",
            kind="uv_required",
        )
    return executable


def _normalize_uv_version(value: str) -> str:
    match = _UV_VERSION.fullmatch(value)
    if match is None:
        raise ReleaseError("uv reports an unsupported Olympus CLI version.", kind="uv_version_unknown")
    version = f"v{match['major']}.{match['minor']}.{match['patch']}"
    if match["stage"]:
        stage = {"a": "alpha", "b": "beta", "rc": "rc"}[match["stage"]]
        version += f"-{stage}.{match['sequence']}"
    return version


def _uv_tool_version(uv: str) -> str | None:
    try:
        completed = subprocess.run(
            [uv, "tool", "list"], capture_output=True, text=True, encoding="utf-8",
            errors="replace", check=False, timeout=_UV_LIST_TIMEOUT, shell=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ReleaseError(f"Could not read uv tool state: {error}", kind="uv_tool_list_failed") from error
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip()
        raise ReleaseError(
            f"uv tool list exited {completed.returncode}. {detail}", kind="uv_tool_list_failed",
        )
    lines = [
        line for line in (completed.stdout or "").splitlines()
        if re.match(r"^\s*olympusagents(?:\s|$)", line)
    ]
    if not lines:
        return None
    if len(lines) != 1:
        raise ReleaseError("uv reports duplicate Olympus CLI tools.", kind="uv_version_unknown")
    match = re.fullmatch(r"\s*olympusagents\s+v?(?P<version>\S+)\s*", lines[0])
    if match is None:
        raise ReleaseError("uv did not report the installed Olympus CLI version.", kind="uv_version_unknown")
    return _normalize_uv_version(match["version"])


def _check_uv_install(uv: str, global_install, release: Release, action: str) -> str | None:
    installed = _uv_tool_version(uv)
    if action == "update" and installed is None:
        raise ReleaseError("Update requires an existing uv-managed Olympus CLI.", kind="lifecycle_blocked")
    if installed is not None and _release_version_compare(global_install, release.version, installed) < 0:
        raise ReleaseError(
            f"Refusing to replace uv-managed Olympus {installed} with older release {release.version}.",
            kind="lifecycle_blocked",
        )
    return installed


def _uv_command(uv: str, arguments: list[str]) -> tuple[str, str]:
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        completed = subprocess.run(
            [uv, *arguments], capture_output=True, text=True, encoding="utf-8", errors="replace",
            check=False, timeout=_UV_TOOL_TIMEOUT, env=environment, shell=False,
        )
    except subprocess.TimeoutExpired as error:
        raise ReleaseError(
            f"uv {' '.join(arguments[:2])} timed out; CLI effects are unconfirmed. Inspect the tool before retrying.",
            4, "uv_tool_unconfirmed",
        ) from error
    except OSError as error:
        raise ReleaseError(f"Could not start uv: {error}", kind="uv_tool_start_failed") from error
    stdout, stderr = completed.stdout or "", completed.stderr or ""
    if completed.returncode != 0:
        detail = (stderr or stdout).strip()
        raise ReleaseError(
            f"uv {' '.join(arguments[:2])} exited {completed.returncode}. {detail}",
            4, "uv_tool_unconfirmed",
        )
    return stdout, stderr


def _install_uv_tool(uv: str, source: Path, release: Release) -> tuple[str, str]:
    stdout, stderr = _uv_command(uv, ["tool", "install", str(source)])
    installed = _uv_tool_version(uv)
    if installed != release.version:
        raise ReleaseError(
            f"uv reports '{installed}' after installing release {release.version}; CLI state is unconfirmed.",
            4, "uv_tool_unconfirmed",
        )
    return stdout + f"OLYMPUS_CLI: INSTALLED by uv ({installed}).\n", stderr


def _uninstall_uv_tool(uv: str, installed: str | None) -> tuple[str, str]:
    if installed is None:
        return "OLYMPUS_CLI: NOT_INSTALLED (uv reports no olympusagents tool).\n", ""
    stdout, stderr = _uv_command(uv, ["tool", "uninstall", _UV_PACKAGE])
    remaining = _uv_tool_version(uv)
    if remaining is not None:
        raise ReleaseError(
            f"uv still reports olympusagents {remaining} after uninstall; CLI state is unconfirmed.",
            4, "uv_tool_unconfirmed",
        )
    return stdout + "OLYMPUS_CLI: UNINSTALLED by uv.\n", stderr


def _resource_lifecycle_result(response: dict, outcome) -> None:
    response["data"]["resource_lifecycle"] = {
        "result": outcome.result,
        "changed_paths": list(outcome.changed_paths),
    }


def _resource_identity(cli, source_root: Path, release: Release | None) -> tuple[str, str]:
    if release is not None:
        return release.version, release.commit
    return cli.release_version(source_root), "unknown"


def run_action(action: str, *, dry_run: bool = False, source_root: Path | None = None,
               bootstrap: tuple[str, str, str] | None = None, transport=None,
               temp_parent: Path | None = None, pinned_bootstrap: bool = False,
               force: bool = False, bootstrap_update: bool = False,
               resources_only: bool = False, source_commit: str = "unknown") -> tuple[dict, int]:
    """Manage explicit local resources or acquire an immutable public release."""
    if action not in ("install", "update", "uninstall"):
        raise ReleaseError("Unsupported Linux lifecycle operation.")
    if force and action != "update" and not (action == "install" and resources_only):
        raise ReleaseError("Force repair is available only for an update.")
    if force and resources_only and dry_run:
        raise ReleaseError("Force repair cannot be combined with a resource preview.")
    if force and (pinned_bootstrap or bootstrap is not None and dry_run):
        raise ReleaseError("Force repair cannot be combined with a pinned install or bootstrap dry-run.")
    if source_commit != "unknown" and (not resources_only or action != "install"
            or re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", source_commit) is None):
        raise ReleaseError("Invalid local package commit identity.")
    if resources_only and (action not in ("install", "update") or bootstrap is not None):
        raise ReleaseError("Resource-only routing is available only for installed CLI install/update commands.")
    if bootstrap is not None and len(bootstrap) != 3:
        raise ReleaseError("Bootstrap identity is incomplete.")
    if bootstrap_update and (action != "update" or bootstrap is None or force):
        raise ReleaseError("Explicit bootstrap update requires a verified bootstrap identity and no force flag.")
    resource_only_update = (
        action == "update" and bootstrap is None
        and (
            resources_only
            or os.environ.get("OLYMPUS_UPDATE_RESOURCES_ONLY") == "1"
        )
    )
    resource_only_uninstall = action == "uninstall" and bootstrap is None
    resource_only_install = action == "install" and bootstrap is None and resources_only
    manage_cli_package = (
        (action == "install" and not resource_only_install)
        or (action == "update" and not resource_only_update)
    )
    if pinned_bootstrap and (
        (action != "install" and not bootstrap_update) or bootstrap is None
        or not isinstance(bootstrap[0], str) or _RELEASE_TAG.fullmatch(bootstrap[0]) is None
    ):
        raise ReleaseError(
            "Pinned release selection requires a stable bootstrap install identity or explicit bootstrap update."
        )
    transport = transport or _HTTPTransport()
    source_root = source_root or _local_source_root()
    response = _response(action, dry_run, source_root)
    stage_root: Path | None = None
    effects_started = False
    preserve_stage = False
    release: Release | None = None
    release_selection_tag = bootstrap[0] if pinned_bootstrap else None
    try:
        if resource_only_install:
            if source_root is None:
                raise ReleaseError("Local CLI source is unavailable.")
            global_install, _, cli = _load_lifecycle(source_root)
            version = cli.release_version(source_root)
            selected = Release(version, source_commit, "", "")
            response["data"].update(release_version=version, release_commit=source_commit)
            if dry_run:
                plan = _change_plan(global_install, source_root, selected, "install", refresh=True)
                result, code = _success(response, None, dry_run=True, result="preview", plan=plan)
                result["data"]["installation_state"] = "unchanged"
                return result, code
            effects_started = True
            outcome = global_install.refresh(source_root, version=version, commit=source_commit, force=force)
            _resource_lifecycle_result(response, outcome)
            return _success(response, None, dry_run=False, result="ok", outcome=outcome)
        if bootstrap is not None or action in ("install", "update") or (
            action == "uninstall" and source_root is None
        ):
            release = (
                _select_tag(transport, release_selection_tag)
                if release_selection_tag is not None else _select_latest(transport)
            )
        if bootstrap is not None:
            if release is None:
                raise ReleaseError("Bootstrap release identity could not be resolved.")
            _verify_bootstrap(transport, release, bootstrap, Path(__file__).resolve())

        if action == "uninstall" and source_root is not None:
            global_install, _, cli = _load_lifecycle(source_root)
            version, commit = _resource_identity(cli, source_root, None)
            uv = None
            installed = None
            if not resource_only_uninstall:
                uv = _uv_executable()
                installed = _uv_tool_version(uv)
            selected = Release(version, commit, "", "")
            if dry_run:
                plan = _change_plan(global_install, source_root, selected, "uninstall")
                if not resource_only_uninstall:
                    response["data"]["cli_tool"] = {
                        "manager": "uv", "state": "preview",
                        "installed_version": installed, "operation": "uninstall",
                    }
                    response["data"]["native_stdout"] += (
                        "UV_TOOL_UNINSTALL: VALIDATED uv availability and tool state; "
                        "no files or PATH entries changed.\n"
                    )
                return _success(response, None, dry_run=True, result="preview", plan=plan)
            effects_started = True
            outcome = global_install.uninstall(source_root, version=version, commit=commit)
            _resource_lifecycle_result(response, outcome)
            if not resource_only_uninstall:
                response["data"]["cli_tool"] = {
                    "manager": "uv", "state": "uninstalling",
                    "installed_version": installed, "operation": "uninstall",
                }
                stdout, stderr = _uninstall_uv_tool(uv, installed)
                response["data"]["native_stdout"] += stdout
                response["data"]["native_stderr"] += stderr
                response["data"]["cli_tool"]["state"] = "uninstalled" if installed else "not_installed"
            return _success(response, None, dry_run=False, result="ok", outcome=outcome)

        tree = _fetch_tree(transport, release)
        stage_root = Path(tempfile.mkdtemp(prefix="olympus-release-", dir=temp_parent))
        staged_source = _download_source(transport, release, tree, stage_root)
        lifecycle = _load_lifecycle(staged_source, isolated_name=uuid.uuid4().hex)
        _validate_source(staged_source, lifecycle, release, tree)
        selected_release = (
            _select_tag(transport, release_selection_tag)
            if release_selection_tag is not None else _select_latest(transport)
        )
        if selected_release != release:
            raise ReleaseError("Selected immutable release changed during acquisition; no lifecycle was started.")
        global_install, _, _ = lifecycle

        uv = None
        installed = None
        if manage_cli_package:
            uv = _uv_executable()
            installed = _check_uv_install(uv, global_install, release, action)
        elif action == "uninstall" and not resource_only_uninstall:
            uv = _uv_executable()
            installed = _uv_tool_version(uv)
        if action in ("install", "update"):
            if dry_run:
                plan = _change_plan(global_install, staged_source, release, action, force=force)
                if manage_cli_package:
                    response["data"]["cli_tool"] = {
                        "manager": "uv", "state": "preview",
                        "installed_version": installed, "requested_version": release.version,
                        "operation": "install",
                    }
                    response["data"]["native_stdout"] += (
                        "UV_TOOL_INSTALL: VALIDATED immutable release source and uv tool target; "
                        "no files or PATH entries changed.\n"
                    )
                else:
                    response["data"]["native_stdout"] += (
                        "OLYMPUS_CLI: package unchanged; run `uv tool install <verified_newer_source>` "
                        "to upgrade; pinned sources do not float.\n"
                    )
                return _success(
                    response, release, dry_run=True, result="preview", plan=plan,
                )

            effects_started = True
            if manage_cli_package:
                stdout, stderr = _install_uv_tool(uv, staged_source, release)
                response["data"]["native_stdout"] += stdout
                response["data"]["native_stderr"] += stderr
                response["data"]["cli_tool"] = {
                    "manager": "uv", "state": "installed",
                    "installed_version": release.version, "requested_version": release.version,
                    "operation": "install",
                }
            else:
                response["data"]["native_stdout"] += (
                    "OLYMPUS_CLI: package unchanged; run `uv tool install <verified_newer_source>` "
                    "to upgrade; pinned sources do not float.\n"
                )
            outcome = (
                global_install.install(staged_source, version=release.version, commit=release.commit)
                if action == "install"
                else global_install.update(
                    staged_source, version=release.version, commit=release.commit, force=force,
                )
            )
            _resource_lifecycle_result(response, outcome)
            return _success(response, release, dry_run=False, result="ok", outcome=outcome)

        if dry_run:
            plan = _change_plan(global_install, staged_source, release, "uninstall")
            if not resource_only_uninstall:
                response["data"]["cli_tool"] = {
                    "manager": "uv", "state": "preview",
                    "installed_version": installed, "operation": "uninstall",
                }
                response["data"]["native_stdout"] += (
                    "UV_TOOL_UNINSTALL: VALIDATED uv availability and tool state; "
                    "no files or PATH entries changed.\n"
                )
            return _success(response, release, dry_run=True, result="preview", plan=plan)

        effects_started = True
        outcome = global_install.uninstall(
            staged_source, version=release.version, commit=release.commit,
        )
        _resource_lifecycle_result(response, outcome)
        if not resource_only_uninstall:
            response["data"]["cli_tool"] = {
                "manager": "uv", "state": "uninstalling",
                "installed_version": installed, "operation": "uninstall",
            }
            stdout, stderr = _uninstall_uv_tool(uv, installed)
            response["data"]["native_stdout"] += stdout
            response["data"]["native_stderr"] += stderr
            response["data"]["cli_tool"]["state"] = "uninstalled" if installed else "not_installed"
        return _success(response, release, dry_run=False, result="ok", outcome=outcome)
    except KeyboardInterrupt:
        preserve_stage = effects_started and stage_root is not None
        error = ReleaseError(
            "Lifecycle interrupted; effects are unconfirmed. Inspect the selected installation before retrying.",
            4 if effects_started else 3,
            "lifecycle_unconfirmed" if effects_started else "lifecycle_interrupted",
        )
        if preserve_stage:
            response["data"]["preserved_source"] = str(stage_root)
        return _failure(response, error, effects_started=effects_started)
    except BaseException as error:
        preserve_stage = effects_started
        if preserve_stage and stage_root is not None:
            response["data"]["preserved_source"] = str(stage_root)
        return _failure(response, error, effects_started=effects_started)
    finally:
        if stage_root is not None and not preserve_stage:
            shutil.rmtree(stage_root, ignore_errors=True)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="launch-latest.py",
        description="Acquire an official immutable Olympus release for a Linux lifecycle operation.",
    )
    parser.add_argument("action", choices=("install", "update", "uninstall"))
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true",
                        help="repair only manifest-owned OpenCode resources during update; never force uv")
    parser.add_argument("--_response", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--_bootstrap", nargs=3, metavar=("VERSION", "COMMIT", "BLOB_SHA"),
                        help=argparse.SUPPRESS)
    parser.add_argument("--_pinned", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--_bootstrap-update", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--_source-commit", default="unknown", help=argparse.SUPPRESS)
    parser.add_argument("--_resources-only", action="store_true", help=argparse.SUPPRESS)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args._pinned and ((args.action != "install" and not args._bootstrap_update) or args._bootstrap is None):
        _parser().error("--_pinned is only valid for a bootstrap install.")
    if args._resources_only and (
        args.action not in ("install", "update") or args._bootstrap is not None
    ):
        _parser().error("--_resources-only is only valid for installed CLI install/update commands.")
    if args.force and args.action != "update" and not (args.action == "install" and args._resources_only):
        _parser().error("--force is only valid for update.")
    options = {
        "dry_run": args.dry_run,
        "bootstrap": tuple(args._bootstrap) if args._bootstrap else None,
        "pinned_bootstrap": args._pinned,
    }
    if args.force:
        options["force"] = True
    if args._bootstrap_update:
        options["bootstrap_update"] = True
    if args._resources_only:
        options["resources_only"] = True
        options["source_commit"] = args._source_commit
    if args.force and args.dry_run and args._resources_only:
        _parser().error("--force cannot be combined with --dry-run.")
    response, code = run_action(args.action, **options)
    if args._response:
        print(json.dumps(response, ensure_ascii=False, separators=(",", ":")))
    else:
        print(f"Olympus {args.action}: {response['result']}")
        for line in response["data"]["native_stdout"].splitlines():
            print(line)
        if response["data"]["native_stderr"]:
            print(response["data"]["native_stderr"], file=sys.stderr)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
