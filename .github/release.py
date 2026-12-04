#!/usr/bin/env python3
"""Fail-closed metadata and public-release checks for the trusted release workflow."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPOSITORY = "Edulynch/OpenCode-OlympusAgents"
BOT_NAME = "github-actions[bot]"
BOT_EMAIL = "41898282+github-actions[bot]@users.noreply.github.com"
ASSET_PATHS = {
    "install-olympus.ps1": "install-olympus.ps1",
    "install-olympus.sh": "install-olympus.sh",
}
OPENCODE_REPOSITORY = "anomalyco/opencode"
OPENCODE_NPM_PACKAGE = "@opencode/cli"
OPENCODE_RELEASES_ROUTE = f"/repos/{OPENCODE_REPOSITORY}/releases"
OPENCODE_RELEASE_PAGE_SIZE = 100
OPENCODE_RELEASE_MAX_PAGES = 100
OPENCODE_STABLE_V2_VERSION = re.compile(
    r"\Av2\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z"
)
NATIVE_WORKFLOW_ID = 413329232
NATIVE_WORKFLOW_PATH = ".github/workflows/native-permission-api.yml"
NATIVE_WORKFLOW_REF = (
    f"{REPOSITORY}/{NATIVE_WORKFLOW_PATH}@refs/heads/develop"
)
NATIVE_JOB_NAME = "Global-only ASK/DENY / Windows V2 API"
NATIVE_PROOF_PREFIX = "OLYMPUS_NATIVE_V2_PROOF|v1"
NATIVE_PROOF_MAX_PAGES = 10
NATIVE_PR_PROOF_WAIT_ATTEMPTS = 20
NATIVE_PR_PROOF_WAIT_SECONDS = 15
MAX_PUBLIC_JSON_BYTES = 8 * 1024 * 1024
NATIVE_REQUIRED_STEPS = (
    "Checkout without credentials",
    "Verify exact candidate checkout",
    "Check source candidate before native qualification",
    "Resolve stable OpenCode V2 runtime",
    "Install exact resolved OpenCode V2",
    "Exercise isolated native permission API and denied read",
    "Exercise deadline hook contract and native shell experiment",
    "Exercise production C4 deadline hook in an isolated native project",
    "Exercise exact native C5 shell job cancellation",
    "Confirm checkout unchanged",
    "Prepare reusable native qualification marker",
)
STABLE_VERSION = re.compile(
    r"\Av(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z"
)
SHA = re.compile(r"\A(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")


class ReleaseError(RuntimeError):
    """A fail-closed release-policy rejection with a stable reason code."""


class ApiError(ReleaseError):
    def __init__(self, status: int, path: str):
        super().__init__(f"GITHUB_API_{status}: request failed for {path}")
        self.status = status


def reject(code: str, detail: str) -> None:
    raise ReleaseError(f"{code}: {detail}")


def version_key(version: str) -> tuple[int, int, int]:
    match = STABLE_VERSION.fullmatch(version)
    if not match:
        reject("RELEASE_VERSION_INVALID", f"{version!r} is not stable vX.Y.Z")
    return tuple(int(value) for value in match.groups())


def resolve_opencode_runtime(
    releases: object, npm_manifest: object
) -> dict[str, str]:
    """Select the newest stable V2 release and corroborate npm's exact package."""
    if not isinstance(releases, list) or not releases:
        reject("OPENCODE_RELEASES_INVALID", "release inventory is missing or malformed")

    candidates: dict[tuple[int, int, int], str] = {}
    seen: set[tuple[int, int, int]] = set()
    for release in releases:
        if not isinstance(release, dict):
            reject("OPENCODE_RELEASES_INVALID", "release inventory contains a malformed entry")
        tag = release.get("tag_name")
        if not isinstance(tag, str) or not tag:
            reject("OPENCODE_RELEASES_INVALID", "release entry has no tag name")
        match = OPENCODE_STABLE_V2_VERSION.fullmatch(tag)
        if match is None:
            continue
        key = (2, *(int(value) for value in match.groups()))
        if key in seen:
            reject("OPENCODE_RELEASE_AMBIGUOUS", f"multiple releases use tag {tag}")
        seen.add(key)
        draft = release.get("draft")
        prerelease = release.get("prerelease")
        if type(draft) is not bool or type(prerelease) is not bool:
            reject("OPENCODE_RELEASES_INVALID", f"stable V2 candidate {tag} has malformed flags")
        if not draft and not prerelease:
            candidates[key] = tag
    if not candidates:
        reject("OPENCODE_RELEASE_MISSING", "no published stable V2 release was found")

    key = max(candidates)
    version = ".".join(str(part) for part in key)
    tag = candidates[key]
    if (
        not isinstance(npm_manifest, dict)
        or npm_manifest.get("name") != OPENCODE_NPM_PACKAGE
        or npm_manifest.get("version") != version
    ):
        reject(
            "OPENCODE_NPM_MISMATCH",
            "npm latest name or version does not match the selected stable release",
        )
    npm_id = npm_manifest.get("_id")
    if npm_id is not None and npm_id != f"{OPENCODE_NPM_PACKAGE}@{version}":
        reject("OPENCODE_NPM_MISMATCH", "npm manifest identity does not match its name/version")

    dist = npm_manifest.get("dist")
    integrity = dist.get("integrity") if isinstance(dist, dict) else None
    tarball = dist.get("tarball") if isinstance(dist, dict) else None
    integrity_match = (
        re.fullmatch(r"sha512-([A-Za-z0-9+/]+={0,2})", integrity)
        if isinstance(integrity, str)
        else None
    )
    try:
        digest = (
            base64.b64decode(integrity_match.group(1), validate=True)
            if integrity_match
            else b""
        )
    except (ValueError, TypeError):
        digest = b""
    try:
        parsed_tarball = urllib.parse.urlparse(tarball) if isinstance(tarball, str) else None
    except ValueError:
        parsed_tarball = None
    if (
        len(digest) != 64
        or base64.b64encode(digest).decode("ascii") != integrity_match.group(1)
        or parsed_tarball is None
        or parsed_tarball.scheme != "https"
        or parsed_tarball.hostname != "registry.npmjs.org"
        or parsed_tarball.netloc != "registry.npmjs.org"
        or parsed_tarball.port is not None
        or not parsed_tarball.path.endswith(".tgz")
        or parsed_tarball.username is not None
        or parsed_tarball.password is not None
    ):
        reject("OPENCODE_NPM_MANIFEST_INVALID", "npm latest lacks an official exact-package integrity manifest")
    return {"version": version, "tag": tag, "npm_integrity": integrity}


def _request_public_json(url: str, purpose: str, *, opener=None):
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json, application/json",
            "User-Agent": "Olympus-opencode-runtime-resolver",
        },
    )
    open_url = urllib.request.urlopen if opener is None else opener
    try:
        with open_url(request, timeout=30) as response:
            raw = response.read(MAX_PUBLIC_JSON_BYTES + 1)
            if len(raw) > MAX_PUBLIC_JSON_BYTES:
                reject("OPENCODE_RUNTIME_METADATA_INVALID", f"{purpose} exceeded the response limit")
            try:
                payload = json.loads(raw)
            except (UnicodeDecodeError, json.JSONDecodeError, TypeError):
                reject("OPENCODE_RUNTIME_METADATA_INVALID", f"{purpose} returned malformed JSON")
            final_url = response.geturl() if hasattr(response, "geturl") else url
            return payload, response.headers.get("Link"), final_url
    except urllib.error.HTTPError as error:
        reject("OPENCODE_RUNTIME_NETWORK_ERROR", f"{purpose} returned HTTP {error.code}")
    except (urllib.error.URLError, TimeoutError, OSError):
        reject("OPENCODE_RUNTIME_NETWORK_ERROR", f"{purpose} request failed")


def _split_link_header(
    value: str, error_code: str = "OPENCODE_RELEASE_PAGINATION_INVALID"
) -> list[str]:
    entries: list[str] = []
    start = 0
    in_angle = False
    in_quote = False
    escaped = False
    for index, char in enumerate(value):
        if escaped:
            escaped = False
        elif char == "\\" and in_quote:
            escaped = True
        elif char == '"' and not in_angle:
            in_quote = not in_quote
        elif char == "<" and not in_quote:
            if in_angle:
                reject(error_code, "malformed GitHub Link header")
            in_angle = True
        elif char == ">" and not in_quote:
            if not in_angle:
                reject(error_code, "malformed GitHub Link header")
            in_angle = False
        elif char == "," and not in_angle and not in_quote:
            entries.append(value[start:index].strip())
            start = index + 1
    if in_angle or in_quote or escaped:
        reject(error_code, "malformed GitHub Link header")
    entries.append(value[start:].strip())
    if any(not entry for entry in entries):
        reject(error_code, "malformed GitHub Link header")
    return entries


def _validate_opencode_release_page_url(url: str, expected_page: int) -> None:
    try:
        parsed = urllib.parse.urlparse(url)
    except (TypeError, ValueError):
        reject("OPENCODE_RELEASE_PAGINATION_INVALID", "release page URL is malformed")
    if (
        parsed.scheme != "https"
        or parsed.netloc.casefold() != "api.github.com"
        or parsed.fragment
        or parsed.username is not None
        or parsed.password is not None
        or not (
            parsed.path == OPENCODE_RELEASES_ROUTE
            or re.fullmatch(r"/repositories/[0-9]+/releases", parsed.path)
        )
    ):
        reject("OPENCODE_RELEASE_PAGINATION_INVALID", "release page URL left the official inventory route")
    try:
        query = urllib.parse.parse_qs(parsed.query, strict_parsing=True)
    except ValueError:
        reject("OPENCODE_RELEASE_PAGINATION_INVALID", "release page query is malformed")
    if (
        set(query) != {"per_page", "page"}
        or query.get("per_page") != [str(OPENCODE_RELEASE_PAGE_SIZE)]
        or query.get("page") != [str(expected_page)]
    ):
        reject("OPENCODE_RELEASE_PAGINATION_INVALID", "release page URL has unexpected pagination")


def _next_opencode_release_page(link_header: object, current_page: int) -> int | None:
    if link_header is None or link_header == "":
        return None
    if not isinstance(link_header, str):
        reject("OPENCODE_RELEASE_PAGINATION_INVALID", "GitHub Link header is malformed")

    next_urls: list[str] = []
    for entry in _split_link_header(link_header):
        match = re.fullmatch(r"\s*<([^<>]+)>\s*(.*)", entry)
        if match is None:
            reject("OPENCODE_RELEASE_PAGINATION_INVALID", "malformed GitHub Link entry")
        target, parameters = match.groups()
        if parameters and not parameters.startswith(";"):
            reject("OPENCODE_RELEASE_PAGINATION_INVALID", "malformed GitHub Link parameters")
        relations = re.findall(
            r'(?:^|;)\s*rel\s*=\s*(?:"([^"]*)"|([^;\s]+))',
            parameters,
        )
        if len(relations) != 1:
            reject("OPENCODE_RELEASE_PAGINATION_INVALID", "GitHub Link relation is missing or ambiguous")
        relation = next(value for value in relations[0] if value)
        if "next" in relation.split():
            next_urls.append(target)
    if len(next_urls) > 1:
        reject("OPENCODE_RELEASE_PAGINATION_INVALID", "GitHub returned multiple next pages")
    if not next_urls:
        return None

    _validate_opencode_release_page_url(next_urls[0], current_page + 1)
    return current_page + 1


def fetch_opencode_release_inventory(*, opener=None) -> list[dict]:
    """Fetch every public release page while pinning requests to the named repo."""
    releases: list[dict] = []
    page = 1
    while page <= OPENCODE_RELEASE_MAX_PAGES:
        url = (
            f"https://api.github.com{OPENCODE_RELEASES_ROUTE}"
            f"?per_page={OPENCODE_RELEASE_PAGE_SIZE}&page={page}"
        )
        payload, link_header, final_url = _request_public_json(
            url, f"OpenCode release page {page}", opener=opener
        )
        _validate_opencode_release_page_url(final_url, page)
        if not isinstance(payload, list) or len(payload) > OPENCODE_RELEASE_PAGE_SIZE:
            reject("OPENCODE_RELEASES_INVALID", f"release page {page} is malformed")
        if page > 1 and not payload:
            reject("OPENCODE_RELEASE_PAGINATION_INVALID", "GitHub returned an empty linked release page")
        if any(not isinstance(item, dict) for item in payload):
            reject("OPENCODE_RELEASES_INVALID", f"release page {page} contains a malformed entry")
        releases.extend(payload)
        next_page = _next_opencode_release_page(link_header, page)
        if next_page is None:
            if len(payload) == OPENCODE_RELEASE_PAGE_SIZE:
                reject("OPENCODE_RELEASE_PAGINATION_INCOMPLETE", "full release page has no numeric next link")
            return releases
        if len(payload) != OPENCODE_RELEASE_PAGE_SIZE:
            reject("OPENCODE_RELEASE_PAGINATION_INVALID", "GitHub linked a page after a partial release page")
        page = next_page
    reject("OPENCODE_RELEASE_PAGINATION_INCOMPLETE", "release inventory exceeds the page limit")


def fetch_opencode_npm_latest(*, opener=None) -> dict:
    url = "https://registry.npmjs.org/%40opencode%2fcli/latest"
    payload, _, final_url = _request_public_json(
        url, "npm @opencode/cli latest", opener=opener
    )
    try:
        parsed = urllib.parse.urlparse(final_url)
    except (TypeError, ValueError):
        reject("OPENCODE_NPM_MANIFEST_INVALID", "npm latest response URL is malformed")
    if (
        parsed.scheme != "https"
        or parsed.netloc != "registry.npmjs.org"
        or urllib.parse.unquote(parsed.path).casefold() != "/@opencode/cli/latest"
        or parsed.query
        or parsed.fragment
    ):
        reject("OPENCODE_NPM_MANIFEST_INVALID", "npm latest response left the official package route")
    if not isinstance(payload, dict):
        reject("OPENCODE_NPM_MANIFEST_INVALID", "npm latest response is malformed")
    return payload


def _request_public_actions_json(url: str, purpose: str, *, opener=None):
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "Olympus-native-qualification-verifier",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    open_url = urllib.request.urlopen if opener is None else opener
    try:
        with open_url(request, timeout=30) as response:
            raw = response.read(MAX_PUBLIC_JSON_BYTES + 1)
            if len(raw) > MAX_PUBLIC_JSON_BYTES:
                reject("NATIVE_PROOF_API_INVALID", f"{purpose} exceeded the response limit")
            try:
                payload = json.loads(raw)
            except (UnicodeDecodeError, json.JSONDecodeError, TypeError):
                reject("NATIVE_PROOF_API_INVALID", f"{purpose} returned malformed JSON")
            final_url = response.geturl() if hasattr(response, "geturl") else url
            return payload, response.headers.get("Link"), final_url
    except urllib.error.HTTPError as error:
        reject("NATIVE_PROOF_API_UNAVAILABLE", f"{purpose} returned HTTP {error.code}")
    except (urllib.error.URLError, TimeoutError, OSError):
        reject("NATIVE_PROOF_API_UNAVAILABLE", f"{purpose} request failed")


def _validate_public_actions_url(
    url: str, route: str, expected_query: dict[str, str]
) -> None:
    try:
        parsed = urllib.parse.urlparse(url)
    except (TypeError, ValueError):
        reject("NATIVE_PROOF_API_INVALID", "Actions API URL is malformed")
    if (
        parsed.scheme != "https"
        or parsed.netloc.casefold() != "api.github.com"
        or parsed.path != route
        or parsed.fragment
        or parsed.username is not None
        or parsed.password is not None
    ):
        reject("NATIVE_PROOF_API_INVALID", "Actions API response left the canonical endpoint")
    try:
        query = urllib.parse.parse_qs(parsed.query, strict_parsing=True)
    except ValueError:
        reject("NATIVE_PROOF_API_INVALID", "Actions API query is malformed")
    if query != {key: [value] for key, value in expected_query.items()}:
        reject("NATIVE_PROOF_API_INVALID", "Actions API pagination query changed")


def _next_public_actions_page(
    link_header: object,
    route: str,
    fixed_query: dict[str, str],
    current_page: int,
) -> int | None:
    if link_header is None or link_header == "":
        return None
    if not isinstance(link_header, str):
        reject("NATIVE_PROOF_API_INVALID", "Actions API Link header is malformed")
    next_urls: list[str] = []
    for entry in _split_link_header(link_header, "NATIVE_PROOF_API_INVALID"):
        match = re.fullmatch(r"\s*<([^<>]+)>\s*(.*)", entry)
        if match is None:
            reject("NATIVE_PROOF_API_INVALID", "Actions API Link entry is malformed")
        target, parameters = match.groups()
        if parameters and not parameters.startswith(";"):
            reject("NATIVE_PROOF_API_INVALID", "Actions API Link parameters are malformed")
        relations = re.findall(
            r'(?:^|;)\s*rel\s*=\s*(?:"([^"]*)"|([^;\s]+))',
            parameters,
        )
        if len(relations) != 1:
            reject("NATIVE_PROOF_API_INVALID", "Actions API Link relation is missing or ambiguous")
        relation = next(value for value in relations[0] if value)
        if "next" in relation.split():
            next_urls.append(target)
    if len(next_urls) > 1:
        reject("NATIVE_PROOF_API_INVALID", "Actions API returned multiple next pages")
    if not next_urls:
        return None
    expected_query = {
        **fixed_query,
        "per_page": "100",
        "page": str(current_page + 1),
    }
    _validate_public_actions_url(next_urls[0], route, expected_query)
    return current_page + 1


def _fetch_public_actions_pages(
    route: str,
    fixed_query: dict[str, str],
    result_key: str,
    purpose: str,
    *,
    opener=None,
) -> list[dict]:
    records: list[dict] = []
    page = 1
    total_count = None
    while page <= NATIVE_PROOF_MAX_PAGES:
        query = {
            **fixed_query,
            "per_page": "100",
            "page": str(page),
        }
        url = (
            f"https://api.github.com{route}?"
            + urllib.parse.urlencode(query)
        )
        payload, link, final_url = _request_public_actions_json(
            url, f"{purpose} page {page}", opener=opener
        )
        _validate_public_actions_url(final_url, route, query)
        if (
            not isinstance(payload, dict)
            or type(payload.get("total_count")) is not int
            or payload["total_count"] < 0
            or payload["total_count"] >= NATIVE_PROOF_MAX_PAGES * 100
            or not isinstance(payload.get(result_key), list)
            or len(payload[result_key]) > 100
            or any(not isinstance(item, dict) for item in payload[result_key])
        ):
            reject("NATIVE_PROOF_API_INVALID", f"{purpose} page {page} is malformed or unbounded")
        if total_count is None:
            total_count = payload["total_count"]
        elif total_count != payload["total_count"]:
            reject("NATIVE_PROOF_API_INVALID", f"{purpose} total changed during pagination")
        items = payload[result_key]
        if page > 1 and not items:
            reject("NATIVE_PROOF_API_INVALID", f"{purpose} linked an empty page")
        records.extend(items)
        next_page = _next_public_actions_page(link, route, fixed_query, page)
        if next_page is None:
            if len(items) == 100 or len(records) != total_count:
                reject("NATIVE_PROOF_API_INCOMPLETE", f"{purpose} pagination is incomplete")
            return records
        if len(items) != 100:
            reject("NATIVE_PROOF_API_INVALID", f"{purpose} linked after a partial page")
        page = next_page
    reject("NATIVE_PROOF_API_INCOMPLETE", f"{purpose} exceeded the page limit")


def _public_canonical_commit(source_sha: str, *, opener=None) -> tuple[str, str]:
    route = f"/repos/{REPOSITORY}/git/commits/{source_sha}"
    url = f"https://api.github.com{route}"
    payload, _, final_url = _request_public_actions_json(
        url, "native proof source commit", opener=opener
    )
    _validate_public_actions_url(final_url, route, {})
    tree = payload.get("tree") if isinstance(payload, dict) else None
    tree_sha = tree.get("sha") if isinstance(tree, dict) else None
    if (
        not isinstance(payload, dict)
        or payload.get("sha") != source_sha
        or not isinstance(tree_sha, str)
        or not SHA.fullmatch(tree_sha)
    ):
        reject("NATIVE_PROOF_SOURCE_INVALID", "canonical source commit or tree is invalid")

    contents_route = f"/repos/{REPOSITORY}/contents/{NATIVE_WORKFLOW_PATH}"
    contents_query = {"ref": source_sha}
    contents_url = (
        f"https://api.github.com{contents_route}?"
        + urllib.parse.urlencode(contents_query)
    )
    content, _, final_contents_url = _request_public_actions_json(
        contents_url, "native proof workflow source", opener=opener
    )
    _validate_public_actions_url(final_contents_url, contents_route, contents_query)
    blob_sha = content.get("sha") if isinstance(content, dict) else None
    if (
        not isinstance(content, dict)
        or content.get("type") != "file"
        or not isinstance(blob_sha, str)
        or not SHA.fullmatch(blob_sha)
    ):
        reject("NATIVE_PROOF_SOURCE_INVALID", "canonical native workflow source is invalid")
    return tree_sha, blob_sha


def _public_canonical_ref_sha(branch: str, *, opener=None) -> str:
    if branch not in ("develop", "master"):
        reject("NATIVE_PROOF_EXPECTATION_INVALID", "canonical branch name is invalid")
    route = f"/repos/{REPOSITORY}/git/ref/heads/{branch}"
    payload, _, final_url = _request_public_actions_json(
        f"https://api.github.com{route}",
        f"canonical {branch} ref",
        opener=opener,
    )
    _validate_public_actions_url(final_url, route, {})
    object_data = payload.get("object") if isinstance(payload, dict) else None
    sha = object_data.get("sha") if isinstance(object_data, dict) else None
    if (
        not isinstance(payload, dict)
        or payload.get("ref") != f"refs/heads/{branch}"
        or not isinstance(object_data, dict)
        or object_data.get("type") != "commit"
        or not isinstance(sha, str)
        or not SHA.fullmatch(sha)
    ):
        reject("NATIVE_PROOF_SOURCE_INVALID", f"canonical {branch} ref is malformed")
    return sha


def resolve_opencode_runtime_command(_: argparse.Namespace) -> None:
    resolved = resolve_opencode_runtime(
        fetch_opencode_release_inventory(),
        fetch_opencode_npm_latest(),
    )
    write_output(resolved)
    print(
        f"OPENCODE_RUNTIME_RESOLVED: tag={resolved['tag']} "
        f"version={resolved['version']} package={OPENCODE_NPM_PACKAGE} "
        f"integrity={resolved['npm_integrity']}"
    )


def extract_release_version(installer: str, source: str) -> str:
    defaults = re.findall(
        r"(?m)^\s*\[string\]\$Version\s*=\s*'([^']+)'\s*,?\s*$", installer
    )
    markers = re.findall(
        r"(?m)^\s*\$ReleaseVersion\s*=\s*'([^']+)'\s*(?:#.*)?$", installer
    )
    if len(defaults) != 1 or len(markers) != 1 or defaults[0] != markers[0]:
        reject("RELEASE_MARKERS_MISMATCH", f"{source} installer markers must agree")
    version_key(defaults[0])
    return defaults[0]


def validate_promotion(
    event: dict,
    repository: str,
    sha: str,
    parents: list[str],
    associated_prs: list[dict],
    current_master_sha: str,
) -> dict:
    """Validate the exact canonical develop -> master merge push."""
    if not isinstance(repository, str) or repository.casefold() != REPOSITORY.casefold():
        reject("REPOSITORY_MISMATCH", "release runs only in the canonical repository")
    event_repository = event.get("repository") or {}
    event_full_name = event_repository.get("full_name") if isinstance(event_repository, dict) else None
    if not isinstance(event_full_name, str) or event_full_name.casefold() != REPOSITORY.casefold():
        reject("EVENT_REPOSITORY_MISMATCH", "push payload repository is not canonical")
    if event.get("ref") != "refs/heads/master":
        reject("PUSH_REF_INVALID", "event ref must be refs/heads/master")
    if event.get("deleted") is not False or event.get("forced") is not False:
        reject("PUSH_NOT_FAST_FORWARD", "deleted or forced pushes are not releases")
    if event.get("created") is not False:
        reject("PUSH_CREATED_REF", "creating a branch is not a promotion")
    before, after = event.get("before"), event.get("after")
    if not isinstance(before, str) or not SHA.fullmatch(before) or set(before) == {"0"}:
        reject("PUSH_BEFORE_INVALID", "push must identify a nonzero previous master SHA")
    if not isinstance(after, str) or not SHA.fullmatch(after) or after != sha:
        reject("PUSH_SHA_MISMATCH", "event after SHA must equal the workflow SHA")
    if current_master_sha != sha:
        reject("STALE_MASTER_SHA", "event SHA is not the current master tip")
    return _validate_promotion_merge(sha, parents, associated_prs, before=before)


def _validate_promotion_merge(
    sha: str,
    parents: list[str],
    associated_prs: list[dict],
    *,
    before: str | None = None,
) -> dict:
    if (
        not isinstance(parents, list)
        or len(parents) != 2
        or any(not isinstance(parent, str) or not SHA.fullmatch(parent) for parent in parents)
        or (before is not None and parents[0] != before)
        or parents[1] == parents[0]
    ):
        detail = (
            "merge commit must have first parent equal to push before"
            if before is not None
            else "current master commit must have two distinct valid parents"
        )
        reject("MERGE_PARENTS_INVALID", detail)

    exact = [
        pr for pr in associated_prs
        if isinstance(pr, dict) and pr.get("merge_commit_sha") == sha
    ]
    if len(exact) != 1:
        reject("PROMOTION_PR_AMBIGUOUS", "expected exactly one associated PR for this merge SHA")
    pr = exact[0]
    base, head = pr.get("base") or {}, pr.get("head") or {}
    base_repo_data = base.get("repo") or {} if isinstance(base, dict) else {}
    head_repo_data = head.get("repo") or {} if isinstance(head, dict) else {}
    base_repo = base_repo_data.get("full_name", "") if isinstance(base_repo_data, dict) else ""
    head_repo = head_repo_data.get("full_name", "") if isinstance(head_repo_data, dict) else ""
    if (
        pr.get("state") != "closed"
        or not pr.get("merged_at")
        or base_repo.casefold() != REPOSITORY.casefold()
        or base.get("ref") != "master"
        or head_repo.casefold() != REPOSITORY.casefold()
        or head.get("ref") != "develop"
        or not isinstance(head.get("sha"), str)
        or head.get("sha") != parents[1]
    ):
        reject(
            "PROMOTION_SOURCE_INVALID",
            "the associated merged PR must be canonical develop -> master with the exact second parent",
        )
    return pr


def validate_master_promotion(
    repository: str,
    sha: str,
    parents: list[str],
    associated_prs: list[dict],
    current_master_sha: str,
) -> dict:
    """Validate current master as an exact canonical develop -> master merge."""
    if not isinstance(repository, str) or repository.casefold() != REPOSITORY.casefold():
        reject("REPOSITORY_MISMATCH", "qualification runs only in the canonical repository")
    if current_master_sha != sha:
        reject("STALE_MASTER_SHA", "qualified SHA is not the current master tip")
    return _validate_promotion_merge(sha, parents, associated_prs)


def tag_message(version: str, sha: str) -> str:
    return f"Olympus automatic release\nversion: {version}\ncommit: {sha}\n"


def check_immutable_setting(status: int, response: object, confirmed: str) -> str:
    """Use the authenticated setting endpoint or an explicit owner attestation."""
    if status == 200:
        if not isinstance(response, dict) or response.get("enabled") is not True:
            reject("IMMUTABILITY_DISABLED", "GitHub reports immutable releases disabled")
        return "api"
    if status in (401, 403) and confirmed == "true":
        return "owner-precondition"
    if status == 404:
        reject("IMMUTABILITY_DISABLED", "GitHub reports no immutable-release policy")
    reject(
        "IMMUTABILITY_UNVERIFIED",
        "setting endpoint was unavailable and the explicit owner precondition was not satisfied",
    )


def _require_tag(tag_ref: dict, tag_object: dict, version: str, sha: str) -> None:
    expected_message = tag_message(version, sha)
    ref_object = tag_ref.get("object") or {}
    target = tag_object.get("object") or {}
    tagger = tag_object.get("tagger") or {}
    if (
        tag_ref.get("ref") != f"refs/tags/{version}"
        or ref_object.get("type") != "tag"
        or tag_object.get("tag") != version
        or target.get("type") != "commit"
        or target.get("sha") != sha
        or tag_object.get("message") != expected_message
        or tagger.get("name") != BOT_NAME
        or tagger.get("email") != BOT_EMAIL
    ):
        reject("TAG_CONFLICT", "existing tag is not the exact workflow-owned annotated tag")


def _valid_timestamp(value: object) -> bool:
    if not isinstance(value, str) or not value:
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return parsed.tzinfo is not None and parsed.utcoffset() is not None


def _validate_release_identity(
    release: dict,
    version: str,
    body: str,
    expected_assets: dict[str, str],
) -> dict[str, dict]:
    if (
        release.get("tag_name") != version
        or release.get("name") != version
        or release.get("body") != body
        or release.get("prerelease") is not False
        or (release.get("author") or {}).get("login") != BOT_NAME
    ):
        reject("RELEASE_OWNERSHIP_OR_IDENTITY_CONFLICT", "existing release identity/body/owner differs")
    assets = release.get("assets")
    if not isinstance(assets, list):
        reject("RELEASE_ASSETS_INVALID", "release assets are missing or malformed")
    by_name: dict[str, dict] = {}
    for asset in assets:
        if not isinstance(asset, dict) or not isinstance(asset.get("name"), str):
            reject("RELEASE_ASSETS_INVALID", "release contains a malformed asset")
        name = asset["name"]
        if name in by_name or name not in expected_assets:
            reject("RELEASE_ASSET_CONFLICT", f"unexpected or duplicate asset {name!r}")
        digest = asset.get("digest")
        if digest != f"sha256:{expected_assets[name]}":
            reject("RELEASE_ASSET_CONFLICT", f"asset {name!r} digest does not match the tag")
        by_name[name] = asset
    return by_name


def classify_existing_release(
    *,
    version_before: str,
    version_after: str,
    latest_release: dict | None,
    tag_ref: dict | None,
    tag_object: dict | None,
    release: dict | None,
    sha: str,
    body: str,
    expected_assets: dict[str, str],
) -> str:
    """Return noop/create/provisional/resume/published, rejecting conflicts."""
    before_key = version_key(version_before)
    after_key = version_key(version_after)
    if version_after == version_before:
        return "noop"
    if after_key <= before_key:
        reject("RELEASE_VERSION_NOT_INCREASING", "candidate must exceed the previous master version")

    latest_tag = None
    if latest_release is not None:
        latest_tag = latest_release.get("tag_name")
        if not isinstance(latest_tag, str):
            reject("LATEST_RELEASE_INVALID", "latest release metadata has no stable tag")
        latest_key = version_key(latest_tag)
        if latest_key > after_key:
            reject("RELEASE_VERSION_NOT_LATEST", "candidate must exceed the latest public release")

    if tag_ref is None:
        if release is not None:
            reject("RELEASE_WITHOUT_TAG", "release exists without its exact tag ref")
        if latest_tag == version_after:
            reject("LATEST_RELEASE_TAG_MISSING", "latest release tag ref is missing")
        return "create"
    if tag_object is None:
        reject("TAG_OBJECT_MISSING", "annotated tag object cannot be resolved")
    _require_tag(tag_ref, tag_object, version_after, sha)
    if release is None:
        # The public release-by-tag endpoint does not expose every draft.
        # Write-enabled jobs must resolve this provisional state by release ID.
        return "provisional"

    by_name = _validate_release_identity(release, version_after, body, expected_assets)
    if release.get("draft") is True:
        if release.get("published_at") is not None:
            reject("DRAFT_STATE_INVALID", "draft release unexpectedly has a publication timestamp")
        return "resume"
    if release.get("draft") is not False:
        reject("RELEASE_STATE_INVALID", "existing release draft state is malformed")
    if (
        release.get("immutable") is not True
        or not _valid_timestamp(release.get("published_at"))
        or set(by_name) != set(expected_assets)
        or latest_tag != version_after
    ):
        reject("PUBLISHED_RELEASE_CONFLICT", "published release is mutable, incomplete, or not latest")
    return "published"


def extract_release_notes(changelog: str, version: str) -> str:
    version_key(version)
    matches = list(re.finditer(r"(?m)^## " + re.escape(version) + r"[ \t]*$", changelog))
    if len(matches) != 1:
        reject("RELEASE_NOTES_SECTION_INVALID", f"expected one changelog section for {version}")
    start = matches[0].start()
    tail = changelog[matches[0].end():]
    next_section = re.search(r"(?m)^## v(?:0|[1-9][0-9]*)\.", tail)
    body = tail[:next_section.start()] if next_section else tail
    section = changelog[start:matches[0].end()] + body
    for heading in ("### Highlights", "### Capability limits", "## Installation", "## Verify installation"):
        if heading not in section:
            reject("RELEASE_NOTES_SECTION_INVALID", f"{version} notes lack {heading}")
    return section.rstrip() + "\n"


class GitHub:
    def __init__(self, token: str, repository: str):
        self.token = token
        self.repository = repository
        self.root = f"https://api.github.com/repos/{repository}"

    def request(self, method: str, path: str, body: dict | None = None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(
            self.root + path,
            data=data,
            method=method,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.token}",
                "User-Agent": "Olympus-release-workflow",
                "X-GitHub-Api-Version": "2022-11-28",
                **({"Content-Type": "application/json"} if data is not None else {}),
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = response.read()
                if not payload:
                    return response.status, None
                return response.status, json.loads(payload)
        except urllib.error.HTTPError as error:
            # Do not print response bodies; API errors can contain user-supplied data.
            raise ApiError(error.code, path) from None
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            reject("GITHUB_API_UNAVAILABLE", f"request failed for {path}")

    def get(self, path: str, *, optional: bool = False):
        try:
            return self.request("GET", path)[1]
        except ApiError as error:
            if optional and error.status == 404:
                return None
            raise


class ReadOnlyGitHub:
    """GitHub API client with no method capable of issuing a write request."""

    def __init__(self, token: str):
        self.token = token
        self.root = f"https://api.github.com/repos/{REPOSITORY}"

    def get(self, path: str, *, optional: bool = False):
        if not isinstance(path, str) or not path.startswith("/"):
            reject("GITHUB_API_PATH_INVALID", "read-only API paths must be repository-relative")
        request = urllib.request.Request(
            self.root + path,
            method="GET",
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.token}",
                "User-Agent": "Olympus-release-read-only-qualification",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = response.read()
                return json.loads(payload) if payload else None
        except urllib.error.HTTPError as error:
            if optional and error.code == 404:
                return None
            raise ApiError(error.code, path) from None
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            reject("GITHUB_API_UNAVAILABLE", f"read-only request failed for {path}")


def _api_ref_sha(ref: object, name: str) -> str:
    object_data = ref.get("object") if isinstance(ref, dict) else None
    sha = object_data.get("sha") if isinstance(object_data, dict) else None
    if not isinstance(sha, str) or not SHA.fullmatch(sha):
        reject("HOSTED_QUALIFICATION_METADATA_INVALID", f"{name} ref has no full object SHA")
    return sha


def _api_installer_version(api: ReadOnlyGitHub, sha: str, label: str) -> str:
    response = api.get(
        "/contents/install.ps1?ref=" + urllib.parse.quote(sha, safe="")
    )
    if (
        not isinstance(response, dict)
        or response.get("type") != "file"
        or response.get("encoding") != "base64"
        or not isinstance(response.get("content"), str)
    ):
        reject("HOSTED_INSTALLER_METADATA_INVALID", f"{label} install.ps1 is unavailable")
    try:
        content = base64.b64decode(
            "".join(response["content"].split()), validate=True
        ).decode("utf-8-sig")
    except (ValueError, UnicodeDecodeError):
        reject("HOSTED_INSTALLER_METADATA_INVALID", f"{label} install.ps1 is malformed")
    return extract_release_version(content, label)


def qualify_hosted_readonly(_: argparse.Namespace) -> None:
    """Qualify the current master promotion and rehearse an existing tag conflict."""
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    workflow_ref = (
        f"{REPOSITORY}/.github/workflows/release-qualification.yml@refs/heads/develop"
    )
    if (
        repository.casefold() != REPOSITORY.casefold()
        or os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch"
        or os.environ.get("GITHUB_REF") != "refs/heads/develop"
        or os.environ.get("GITHUB_WORKFLOW_REF") != workflow_ref
    ):
        reject(
            "HOSTED_QUALIFICATION_CONTEXT_INVALID",
            "dispatch must come from the canonical repository's develop workflow ref",
        )
    if os.environ.get("OLYMPUS_RELEASE_ENABLED") != "false":
        reject(
            "RELEASE_OPT_IN_NOT_DISABLED",
            "hosted qualification requires OLYMPUS_RELEASE_ENABLED=false",
        )
    token = os.environ.get("GITHUB_TOKEN", "")
    dispatch_sha = os.environ.get("GITHUB_SHA", "").lower()
    if not token or not SHA.fullmatch(dispatch_sha):
        reject(
            "HOSTED_QUALIFICATION_CONTEXT_INVALID",
            "a read-only token and full workflow SHA are required",
        )

    api = ReadOnlyGitHub(token)
    develop_sha = _api_ref_sha(api.get("/git/ref/heads/develop"), "develop")
    if develop_sha != dispatch_sha:
        reject("STALE_DEVELOP_SHA", "dispatch SHA is not the current develop tip")

    master_sha = _api_ref_sha(api.get("/git/ref/heads/master"), "master")
    commit = api.get("/commits/" + urllib.parse.quote(master_sha, safe=""))
    if not isinstance(commit, dict) or commit.get("sha") != master_sha:
        reject("HOSTED_QUALIFICATION_METADATA_INVALID", "master commit response SHA does not match")
    parent_objects = commit.get("parents") if isinstance(commit, dict) else None
    if not isinstance(parent_objects, list):
        reject("MERGE_PARENTS_INVALID", "current master commit has no parent list")
    parents = [
        parent.get("sha") if isinstance(parent, dict) else None
        for parent in parent_objects
    ]
    associated = api.get(
        "/commits/" + urllib.parse.quote(master_sha, safe="") + "/pulls?per_page=100"
    )
    if not isinstance(associated, list):
        reject("PROMOTION_PR_METADATA_INVALID", "associated PR response is malformed")
    promotion = validate_master_promotion(
        repository,
        master_sha,
        parents,
        associated,
        master_sha,
    )
    promotion_number = promotion.get("number")
    if not isinstance(promotion_number, int) or promotion_number <= 0:
        reject("PROMOTION_PR_METADATA_INVALID", "associated promotion PR has no valid number")

    version_before = _api_installer_version(api, parents[0], "previous")
    version_after = _api_installer_version(api, master_sha, "candidate")
    mode = classify_existing_release(
        version_before=version_before,
        version_after=version_after,
        latest_release=None,
        tag_ref=None,
        tag_object=None,
        release=None,
        sha=master_sha,
        body="",
        expected_assets={},
    )
    # A versioned promotion is normal after a successful release. Do not
    # demand a new no-op promotion just to rehearse the release safeguards.
    latest = api.get("/releases/latest", optional=True)
    if (
        not isinstance(latest, dict)
        or latest.get("draft") is not False
        or latest.get("prerelease") is not False
    ):
        reject(
            "TAG_CONFLICT_NOT_EVALUATED",
            "latest published stable release metadata is unavailable",
        )
    version = latest.get("tag_name")
    try:
        version_key(version)
    except (ReleaseError, TypeError):
        reject(
            "TAG_CONFLICT_NOT_EVALUATED",
            "latest published release does not have a stable version tag",
        )
    release_id = latest.get("id")
    if type(release_id) is not int or release_id <= 0:
        reject(
            "TAG_CONFLICT_NOT_EVALUATED",
            "latest published release has no stable identity",
        )
    if (
        version != version_after
        or latest.get("immutable") is not True
        or not _valid_timestamp(latest.get("published_at"))
    ):
        reject(
            "HOSTED_MASTER_RELEASE_NOT_CONFIRMED",
            "latest immutable stable release does not match the current master version",
        )
    release_identity = (release_id, version, latest["published_at"])
    tag_path = "/git/ref/tags/" + urllib.parse.quote(version, safe="")
    tag_ref = api.get(tag_path, optional=True)
    if not isinstance(tag_ref, dict) or tag_ref.get("ref") != f"refs/tags/{version}":
        reject("TAG_CONFLICT_NOT_EVALUATED", "latest stable tag ref is missing or malformed")
    ref_object = tag_ref.get("object")
    if (
        not isinstance(ref_object, dict)
        or ref_object.get("type") != "tag"
        or not isinstance(ref_object.get("sha"), str)
        or not SHA.fullmatch(ref_object["sha"])
    ):
        reject(
            "TAG_CONFLICT_NOT_EVALUATED",
            "latest stable release is not backed by a resolvable annotated tag",
        )
    tag_ref_identity = (
        tag_ref["ref"],
        ref_object["type"],
        ref_object["sha"],
    )
    tag_object = api.get(
        "/git/tags/" + urllib.parse.quote(ref_object["sha"], safe="")
    )
    target = tag_object.get("object") if isinstance(tag_object, dict) else None
    tag_target_sha = target.get("sha") if isinstance(target, dict) else None
    tagger = tag_object.get("tagger") if isinstance(tag_object, dict) else None
    if (
        not isinstance(tag_object, dict)
        or tag_object.get("tag") != version
        or not isinstance(target, dict)
        or target.get("type") != "commit"
        or not isinstance(tag_target_sha, str)
        or not SHA.fullmatch(tag_target_sha)
        or not isinstance(tagger, dict)
    ):
        reject(
            "TAG_CONFLICT_NOT_EVALUATED",
            "latest stable annotated tag does not resolve to a commit",
        )
    # Establish actual tag ownership before testing a different-commit conflict.
    # A versioned promotion must be the published tag target.
    if mode == "noop":
        conflict_sha = master_sha
    else:
        if tag_target_sha != master_sha:
            reject(
                "HOSTED_MASTER_TAG_MISMATCH",
                "the versioned master promotion is not the published tag target",
            )
        conflict_sha = parents[0]
    if tag_target_sha == conflict_sha:
        reject(
            "TAG_CONFLICT_NOT_EVALUATED",
            "the existing tag and conflict rehearsal target must differ",
        )
    _require_tag(tag_ref, tag_object, version, tag_target_sha)
    tag_object_identity = (
        tag_object.get("tag"),
        tag_object.get("message"),
        tagger.get("name"),
        tagger.get("email"),
        target.get("type"),
        tag_target_sha,
    )
    try:
        _require_tag(tag_ref, tag_object, version, conflict_sha)
    except ReleaseError as error:
        if not str(error).startswith("TAG_CONFLICT:"):
            raise
    else:
        reject(
            "TAG_CONFLICT_NOT_DETECTED",
            "existing tag unexpectedly satisfies the different-commit tag predicate",
        )

    latest_recheck = api.get("/releases/latest", optional=True)
    if (
        not isinstance(latest_recheck, dict)
        or type(latest_recheck.get("id")) is not int
        or latest_recheck.get("draft") is not False
        or latest_recheck.get("prerelease") is not False
        or latest_recheck.get("immutable") is not True
        or (
            latest_recheck.get("id"),
            latest_recheck.get("tag_name"),
            latest_recheck.get("published_at"),
        ) != release_identity
    ):
        reject(
            "HOSTED_RELEASE_IDENTITY_CHANGED",
            "latest published stable release changed or became unavailable during qualification",
        )

    tag_ref_recheck = api.get(tag_path, optional=True)
    rechecked_ref_object = (
        tag_ref_recheck.get("object")
        if isinstance(tag_ref_recheck, dict)
        else None
    )
    if (
        not isinstance(rechecked_ref_object, dict)
        or (
            tag_ref_recheck.get("ref"),
            rechecked_ref_object.get("type"),
            rechecked_ref_object.get("sha"),
        )
        != tag_ref_identity
    ):
        reject(
            "HOSTED_TAG_IDENTITY_CHANGED",
            "latest stable annotated tag ref changed or became unavailable during qualification",
        )

    tag_object_recheck = api.get(
        "/git/tags/" + urllib.parse.quote(ref_object["sha"], safe="")
    )
    rechecked_target = (
        tag_object_recheck.get("object")
        if isinstance(tag_object_recheck, dict)
        else None
    )
    rechecked_tagger = (
        tag_object_recheck.get("tagger")
        if isinstance(tag_object_recheck, dict)
        else None
    )
    if (
        not isinstance(tag_object_recheck, dict)
        or not isinstance(rechecked_target, dict)
        or not isinstance(rechecked_tagger, dict)
        or (
            tag_object_recheck.get("tag"),
            tag_object_recheck.get("message"),
            rechecked_tagger.get("name"),
            rechecked_tagger.get("email"),
            rechecked_target.get("type"),
            rechecked_target.get("sha"),
        )
        != tag_object_identity
    ):
        reject(
            "HOSTED_TAG_IDENTITY_CHANGED",
            "resolved annotated tag object changed or became unavailable during qualification",
        )

    if _api_ref_sha(api.get("/git/ref/heads/develop"), "develop") != dispatch_sha:
        reject("STALE_DEVELOP_SHA", "develop moved during hosted qualification")
    if _api_ref_sha(api.get("/git/ref/heads/master"), "master") != master_sha:
        reject("STALE_MASTER_SHA", "master moved during hosted qualification")

    if mode == "noop":
        print(
            f"HOSTED_READ_ONLY_NOOP: master_sha={master_sha} version={version_after} "
            f"previous_version={version_before} promotion_pr=#{promotion_number}"
        )
        print(
            f"HOSTED_TAG_CONFLICT_CONFIRMED: tag={version} target={tag_target_sha} "
            f"current_master={master_sha} predicate=TAG_CONFLICT"
        )
    else:
        print(
            f"HOSTED_READ_ONLY_VERSIONED_PROMOTION: master_sha={master_sha} "
            f"version={version_after} previous_version={version_before} "
            f"promotion_pr=#{promotion_number} no_op=NOT_APPLICABLE"
        )
        print(
            f"HOSTED_TAG_CONFLICT_REHEARSAL: tag={version} target={tag_target_sha} "
            f"previous_master={conflict_sha} predicate=TAG_CONFLICT"
        )
    print(
        "HOSTED_QUALIFICATION_LIMITS: no tag/release writes; draft write visibility "
        "and public endpoint installation are not verified; GitHub state is confirmed "
        "only through these final re-reads, not an atomic snapshot"
    )


def git_bytes(revision: str, path: str) -> bytes:
    try:
        return subprocess.run(
            ["git", "show", f"{revision}:{path}"],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        ).stdout
    except subprocess.CalledProcessError:
        reject("SOURCE_FILE_MISSING", f"{path} is unavailable at exact commit {revision}")


def git_tree_sha(revision: str) -> str:
    result = subprocess.run(
        ["git", "rev-parse", f"{revision}^{{tree}}"],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ).stdout.strip()
    if not SHA.fullmatch(result):
        reject("SOURCE_TREE_INVALID", "source tree is not a full Git object ID")
    return result


def git_blob_sha(revision: str, path: str) -> str:
    result = subprocess.run(
        ["git", "rev-parse", f"{revision}:{path}"],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ).stdout.strip()
    if not SHA.fullmatch(result):
        reject("SOURCE_BLOB_INVALID", f"{path} is not a full Git blob ID")
    return result


def _native_proof_marker(
    source_sha: str,
    source_tree: str,
    workflow_blob: str,
    runtime_version: str,
    run_id: int,
    attempt: int,
) -> str:
    return (
        f"{NATIVE_PROOF_PREFIX}|sha={source_sha}|tree={source_tree}"
        f"|workflow={workflow_blob}|runtime={runtime_version}"
        f"|run={run_id}|attempt={attempt}"
    )


def _matches_preparation_pr_association(run: object, preparation_pr: dict) -> bool:
    """Bind Actions metadata to the same canonical release-preparation PR."""
    associations = run.get("pull_requests") if isinstance(run, dict) else None
    if not isinstance(associations, list):
        return False
    expected_repo = f"https://api.github.com/repos/{REPOSITORY}".casefold()

    def matches_side(side, ref, sha):
        repo = side.get("repo") if isinstance(side, dict) else None
        return (
            isinstance(side, dict)
            and side.get("ref") == ref
            and side.get("sha") == sha
            and isinstance(repo, dict)
            and str(repo.get("url", "")).casefold() == expected_repo
        )

    matches = [
        item for item in associations
        if isinstance(item, dict)
        and item.get("number") == preparation_pr["number"]
        and matches_side(item.get("base"), "develop", preparation_pr["base_sha"])
        and matches_side(item.get("head"), preparation_pr["head_ref"], preparation_pr["head_sha"])
    ]
    return len(matches) == 1


def validate_native_qualification_proof(
    run: object,
    jobs: object,
    *,
    source_sha: str,
    source_tree: str,
    workflow_blob: str,
    runtime_version: str,
    run_id: int | None = None,
    attempt: int | None = None,
    preparation_pr: dict | None = None,
) -> dict[str, str]:
    """Validate an exact native attempt, distinguishing release PRs from develop proof."""
    expected_event = "workflow_dispatch" if preparation_pr is None else "pull_request"
    expected_branch = "develop" if preparation_pr is None else preparation_pr["head_ref"]
    expected_head = source_sha if preparation_pr is None else preparation_pr["head_sha"]
    if (
        not SHA.fullmatch(source_sha)
        or not SHA.fullmatch(source_tree)
        or not SHA.fullmatch(workflow_blob)
        or not OPENCODE_STABLE_V2_VERSION.fullmatch(f"v{runtime_version}")
    ):
        reject("NATIVE_PROOF_EXPECTATION_INVALID", "expected source or runtime identity is malformed")
    if (
        not isinstance(run, dict)
        or type(run.get("id")) is not int
        or run["id"] <= 0
        or type(run.get("run_attempt")) is not int
        or run["run_attempt"] <= 0
        or (run_id is not None and run["id"] != run_id)
        or (attempt is not None and run["run_attempt"] != attempt)
        or run.get("workflow_id") != NATIVE_WORKFLOW_ID
        or run.get("path") != NATIVE_WORKFLOW_PATH
        or run.get("event") != expected_event
        or run.get("head_branch") != expected_branch
        or run.get("head_sha") != expected_head
        or run.get("status") != "completed"
        or run.get("conclusion") != "success"
        or not isinstance(run.get("repository"), dict)
        or str(run["repository"].get("full_name", "")).casefold() != REPOSITORY.casefold()
        or not isinstance(run.get("head_repository"), dict)
        or str(run["head_repository"].get("full_name", "")).casefold() != REPOSITORY.casefold()
        # GitHub may associate an existing dispatch with a later PR.
        # The trigger identifies a dispatch; only PR proof binds an association.
        or (
            preparation_pr is not None
            and not _matches_preparation_pr_association(run, preparation_pr)
        )
        or run.get("referenced_workflows") not in (None, [])
    ):
        reject("NATIVE_PROOF_RUN_INVALID", "run identity, source, or conclusion is not canonical")
    if not isinstance(jobs, list) or len(jobs) != 1 or not isinstance(jobs[0], dict):
        reject("NATIVE_PROOF_JOB_INVALID", "the expected native qualification job is absent or ambiguous")
    job = jobs[0]
    if (
        job.get("name") != NATIVE_JOB_NAME
        or job.get("workflow_name") not in (None, "Native V2 / Permission API")
        or type(job.get("run_id")) is not int
        or job.get("run_id") != run["id"]
        or type(job.get("run_attempt")) is not int
        or job.get("run_attempt") != run["run_attempt"]
        or job.get("head_sha") != expected_head
        or job.get("head_branch") != expected_branch
        or job.get("status") != "completed"
        or job.get("conclusion") != "success"
        or not isinstance(job.get("steps"), list)
    ):
        reject("NATIVE_PROOF_JOB_INVALID", "native qualification job is failed or bound to another run")

    by_name: dict[str, list[dict]] = {}
    for step in job["steps"]:
        if not isinstance(step, dict) or not isinstance(step.get("name"), str):
            reject("NATIVE_PROOF_STEPS_INVALID", "native qualification steps are malformed")
        by_name.setdefault(step["name"], []).append(step)
        if step.get("conclusion") != "success":
            reject(
                "NATIVE_PROOF_STEP_INCOMPLETE",
                f"step {step['name']!r} did not conclude successfully",
            )
    for name in NATIVE_REQUIRED_STEPS:
        if len(by_name.get(name, [])) != 1:
            reject("NATIVE_PROOF_STEP_MISSING", f"required step {name!r} is absent or ambiguous")
    marker_names = [
        name for name in by_name
        if name.startswith(NATIVE_PROOF_PREFIX + "|")
    ]
    expected_marker = _native_proof_marker(
        source_sha,
        source_tree,
        workflow_blob,
        runtime_version,
        run["id"],
        run["run_attempt"],
    )
    if len(marker_names) != 1:
        reject("NATIVE_PROOF_MARKER_INVALID", "structured proof marker is absent or ambiguous")
    marker = marker_names[0]
    marker_match = re.fullmatch(
        r"OLYMPUS_NATIVE_V2_PROOF\|v1"
        r"\|sha=((?:[0-9a-f]{40}|[0-9a-f]{64}))"
        r"\|tree=((?:[0-9a-f]{40}|[0-9a-f]{64}))"
        r"\|workflow=((?:[0-9a-f]{40}|[0-9a-f]{64}))"
        r"\|runtime=(2\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*))"
        r"\|run=([1-9][0-9]*)\|attempt=([1-9][0-9]*)",
        marker,
    )
    if marker_match is None:
        reject("NATIVE_PROOF_MARKER_INVALID", "structured proof marker has an unknown schema")
    if marker_match.group(4) != runtime_version:
        reject(
            "OPENCODE_RELEASE_TARGET_STALE",
            "stable V2 target changed since native qualification; update both README badges and qualify the candidate with the current runtime",
        )
    if marker != expected_marker or len(by_name[marker]) != 1:
        reject("NATIVE_PROOF_MARKER_INVALID", "structured proof marker is mismatched")
    return {
        "run_id": str(run["id"]),
        "attempt": str(run["run_attempt"]),
        "source_sha": source_sha,
        "source_tree": source_tree,
        "workflow_blob": workflow_blob,
        "runtime_version": runtime_version,
    }


def fetch_native_qualification_proof(
    source_sha: str,
    source_tree: str,
    workflow_blob: str,
    runtime_version: str,
    *,
    opener=None,
    preparation_pr: dict | None = None,
) -> dict[str, str]:
    runs_route = (
        f"/repos/{REPOSITORY}/actions/workflows/{NATIVE_WORKFLOW_ID}/runs"
    )
    query = {
        "branch": "develop" if preparation_pr is None else preparation_pr["head_ref"],
        "event": "workflow_dispatch" if preparation_pr is None else "pull_request",
        "head_sha": source_sha if preparation_pr is None else preparation_pr["head_sha"],
    }
    # FAST and the native PR lane start independently. Wait only for this exact
    # PR run to appear or finish; never launch another native campaign.
    attempts = 1 if preparation_pr is None else NATIVE_PR_PROOF_WAIT_ATTEMPTS
    for index in range(attempts):
        runs = _fetch_public_actions_pages(
            runs_route, query, "workflow_runs", "native qualification runs", opener=opener
        )
        if preparation_pr is not None:
            runs = [
                item for item in runs
                if _matches_preparation_pr_association(item, preparation_pr)
            ]
        if len(runs) > 1:
            reject("NATIVE_PROOF_RUN_AMBIGUOUS", "multiple native runs match the exact source")
        if preparation_pr is None:
            if len(runs) != 1:
                reject(
                    "NATIVE_PROOF_RUN_AMBIGUOUS",
                    "expected exactly one canonical workflow_dispatch run for the source commit",
                )
            break
        if runs and runs[0].get("status") == "completed":
            break
        if runs and runs[0].get("status") not in (
            "queued", "in_progress", "requested", "waiting", "pending"
        ):
            reject("NATIVE_PROOF_RUN_INVALID", "native release PR run has an unknown status")
        if index + 1 < attempts:
            time.sleep(NATIVE_PR_PROOF_WAIT_SECONDS)
    else:
        reject("NATIVE_PR_PROOF_NOT_READY", "exact native release PR run is absent or unfinished; retry only the release qualification gate after it completes")
    run = runs[0]
    if (
        not isinstance(run.get("id"), int)
        or isinstance(run.get("id"), bool)
        or not isinstance(run.get("run_attempt"), int)
        or isinstance(run.get("run_attempt"), bool)
        or run["id"] <= 0
        or run["run_attempt"] <= 0
    ):
        reject("NATIVE_PROOF_RUN_INVALID", "workflow run ID or attempt is malformed")

    public_tree, public_workflow_blob = _public_canonical_commit(
        source_sha, opener=opener
    )
    if public_tree != source_tree or public_workflow_blob != workflow_blob:
        reject(
            "NATIVE_PROOF_SOURCE_MISMATCH",
            "canonical source tree or native workflow content differs from the candidate",
        )

    jobs_route = (
        f"/repos/{REPOSITORY}/actions/runs/{run['id']}/attempts/"
        f"{run['run_attempt']}/jobs"
    )
    jobs = _fetch_public_actions_pages(
        jobs_route,
        {},
        "jobs",
        "native qualification jobs",
        opener=opener,
    )
    if preparation_pr is not None:
        # Do not accept a superseded successful attempt after a rerun starts.
        run_route = f"/repos/{REPOSITORY}/actions/runs/{run['id']}"
        current, _, final_url = _request_public_actions_json(
            f"https://api.github.com{run_route}", "current native PR attempt", opener=opener
        )
        _validate_public_actions_url(final_url, run_route, {})
        return validate_native_qualification_proof(
            current, jobs, source_sha=source_sha, source_tree=source_tree,
            workflow_blob=workflow_blob, runtime_version=runtime_version,
            run_id=run["id"], attempt=run["run_attempt"], preparation_pr=preparation_pr,
        )
    return validate_native_qualification_proof(
        run,
        jobs,
        source_sha=source_sha,
        source_tree=source_tree,
        workflow_blob=workflow_blob,
        runtime_version=runtime_version,
    )


def verify_opencode_release_compatibility(
    source_sha: str,
    source_tree: str,
    release_version: str,
    *,
    opener=None,
    preparation_pr: dict | None = None,
) -> tuple[dict[str, str], dict[str, str]]:
    if not SHA.fullmatch(source_sha) or not SHA.fullmatch(source_tree):
        reject("NATIVE_PROOF_EXPECTATION_INVALID", "candidate source identity is malformed")
    resolved = resolve_opencode_runtime(
        fetch_opencode_release_inventory(opener=opener),
        fetch_opencode_npm_latest(opener=opener),
    )
    badge = (
        f"[![OpenCode {resolved['tag']}]"
        f"(https://img.shields.io/badge/OpenCode-{resolved['tag']}-2563eb?style=flat-square)]"
        f"(https://github.com/anomalyco/opencode/releases/tag/{resolved['tag']})"
    )
    for path in ("README.md", "README.ES.md"):
        try:
            content = git_bytes(source_sha, path).decode("utf-8-sig")
        except (OSError, subprocess.CalledProcessError, UnicodeDecodeError):
            reject("OPENCODE_README_INVALID", f"{path} is unavailable at the candidate source")
        if content.count(badge) != 1:
            reject(
                "OPENCODE_README_RUNTIME_MISMATCH",
                f"{path} must contain exactly one badge for current stable {resolved['tag']}",
            )
    try:
        source_installer = git_bytes(source_sha, "install.ps1").decode("utf-8-sig")
    except UnicodeDecodeError:
        reject("NATIVE_PROOF_SOURCE_INVALID", "candidate installer is not valid UTF-8")
    if extract_release_version(source_installer, "native-proof source") != release_version:
        reject("NATIVE_PROOF_SOURCE_MISMATCH", "installer version differs from the release candidate")
    workflow_blob = git_blob_sha(source_sha, NATIVE_WORKFLOW_PATH)
    proof = fetch_native_qualification_proof(
        source_sha,
        source_tree,
        workflow_blob,
        resolved["version"],
        opener=opener,
        **({} if preparation_pr is None else {"preparation_pr": preparation_pr}),
    )
    latest = resolve_opencode_runtime(
        fetch_opencode_release_inventory(opener=opener),
        fetch_opencode_npm_latest(opener=opener),
    )
    if latest["version"] != resolved["version"]:
        reject(
            "OPENCODE_RELEASE_TARGET_STALE",
            "stable V2 target changed during qualification; update both README badges and rerun the native lane",
        )
    return resolved, proof


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_output(values: dict[str, str]) -> None:
    output = os.environ.get("GITHUB_OUTPUT")
    if not output:
        return
    with open(output, "a", encoding="utf-8", newline="\n") as stream:
        for key, value in values.items():
            if "\n" in value or "\r" in value:
                reject("WORKFLOW_OUTPUT_INVALID", f"{key} must be a single line")
            stream.write(f"{key}={value}\n")


def verify_opencode_release_compatibility_command(_: argparse.Namespace) -> None:
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    sha = os.environ.get("GITHUB_SHA", "").lower()
    if (
        repository.casefold() != REPOSITORY.casefold()
        or os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch"
        or os.environ.get("GITHUB_REF") != "refs/heads/develop"
        or os.environ.get("GITHUB_WORKFLOW_REF")
        != f"{REPOSITORY}/.github/workflows/release-qualification.yml@refs/heads/develop"
    ):
        reject(
            "OPENCODE_COMPATIBILITY_CONTEXT_INVALID",
            "preparation must be the canonical develop read-only workflow_dispatch",
        )
    if os.environ.get("OLYMPUS_RELEASE_ENABLED") != "false":
        reject(
            "RELEASE_OPT_IN_NOT_DISABLED",
            "read-only compatibility preparation requires OLYMPUS_RELEASE_ENABLED=false",
        )
    token = os.environ.get("GITHUB_TOKEN", "")
    if not token or not SHA.fullmatch(sha):
        reject(
            "OPENCODE_COMPATIBILITY_CONTEXT_INVALID",
            "a read-only metadata token and full dispatch SHA are required",
        )
    checked_out_sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ).stdout.strip()
    if checked_out_sha != sha:
        reject("CHECKOUT_SHA_MISMATCH", "preparation checkout must equal the develop dispatch SHA")

    api = ReadOnlyGitHub(token)
    develop_sha = _api_ref_sha(api.get("/git/ref/heads/develop"), "develop")
    if develop_sha != sha:
        reject("STALE_DEVELOP_SHA", "preparation SHA is not the current develop tip")
    master_sha = _api_ref_sha(api.get("/git/ref/heads/master"), "master")
    previous_version = _api_installer_version(api, master_sha, "current master")
    candidate_version = extract_release_version(
        git_bytes(sha, "install.ps1").decode("utf-8-sig"),
        "develop candidate",
    )
    if candidate_version == previous_version:
        if _api_ref_sha(api.get("/git/ref/heads/develop"), "develop") != sha:
            reject("STALE_DEVELOP_SHA", "develop moved during compatibility preparation")
        if _api_ref_sha(api.get("/git/ref/heads/master"), "master") != master_sha:
            reject("STALE_MASTER_SHA", "master moved during compatibility preparation")
        print(
            f"OPENCODE_COMPATIBILITY_NOT_REQUIRED: installer version "
            f"{candidate_version} is unchanged from master"
        )
        return
    if version_key(candidate_version) < version_key(previous_version):
        reject(
            "RELEASE_VERSION_NOT_INCREASING",
            "develop installer version is older than current master",
        )

    source_tree = git_tree_sha(sha)
    resolved, proof = verify_opencode_release_compatibility(
        sha,
        source_tree,
        candidate_version,
    )
    if _api_ref_sha(api.get("/git/ref/heads/develop"), "develop") != sha:
        reject("STALE_DEVELOP_SHA", "develop moved during OpenCode compatibility qualification")
    if _api_ref_sha(api.get("/git/ref/heads/master"), "master") != master_sha:
        reject("STALE_MASTER_SHA", "master moved during OpenCode compatibility qualification")
    print(
        f"OPENCODE_RELEASE_COMPATIBILITY: source={sha} tree={source_tree} "
        f"version={resolved['version']} native_run={proof['run_id']} "
        f"attempt={proof['attempt']}"
    )


def _release_preparation_pr_identity(pull_request: object) -> dict:
    base = pull_request.get("base") if isinstance(pull_request, dict) else None
    head = pull_request.get("head") if isinstance(pull_request, dict) else None
    base_repo = base.get("repo") if isinstance(base, dict) else None
    head_repo = head.get("repo") if isinstance(head, dict) else None
    number = pull_request.get("number") if isinstance(pull_request, dict) else None
    if (
        type(number) is not int or number <= 0
        or pull_request.get("state") != "open"
        or pull_request.get("merged_at") is not None
        or pull_request.get("merged") is True
        or not isinstance(base, dict) or base.get("ref") != "develop"
        or not isinstance(head, dict)
        or not isinstance(head.get("ref"), str) or not head["ref"].startswith("release/")
        or not isinstance(base_repo, dict)
        or str(base_repo.get("full_name", "")).casefold() != REPOSITORY.casefold()
        or not isinstance(head_repo, dict)
        or str(head_repo.get("full_name", "")).casefold() != REPOSITORY.casefold()
        or not isinstance(base.get("sha"), str) or not SHA.fullmatch(base["sha"])
        or not isinstance(head.get("sha"), str) or not SHA.fullmatch(head["sha"])
    ):
        reject("OPENCODE_PREPARATION_PR_INVALID", "expected an open canonical release/ to develop PR")
    return {
        "number": number, "base_sha": base["sha"],
        "head_ref": head["ref"], "head_sha": head["sha"],
    }


def _assert_current_release_preparation_pr(preparation_pr: dict, merge_sha: str) -> None:
    route = f"/repos/{REPOSITORY}/pulls/{preparation_pr['number']}"
    payload, _, final_url = _request_public_actions_json(
        f"https://api.github.com{route}", "current release preparation PR"
    )
    _validate_public_actions_url(final_url, route, {})
    if (
        _release_preparation_pr_identity(payload) != preparation_pr
        or payload.get("merge_commit_sha") != merge_sha
    ):
        reject("OPENCODE_PREPARATION_PR_STALE", "release preparation PR or exact merge candidate changed")


def verify_opencode_preparation_pr_command(args: argparse.Namespace) -> None:
    sha = os.environ.get("GITHUB_SHA", "").lower()
    if (
        os.environ.get("GITHUB_REPOSITORY", "").casefold() != REPOSITORY.casefold()
        or os.environ.get("GITHUB_EVENT_NAME") != "pull_request"
        or os.environ.get("GITHUB_BASE_REF") != "develop"
        or not SHA.fullmatch(sha)
    ):
        reject("OPENCODE_PREPARATION_PR_INVALID", "release preparation requires a canonical PR event")
    with open(args.event, encoding="utf-8") as stream:
        event = json.load(stream)
    repository = event.get("repository") if isinstance(event, dict) else None
    if not isinstance(repository, dict) or str(repository.get("full_name", "")).casefold() != REPOSITORY.casefold():
        reject("OPENCODE_PREPARATION_PR_INVALID", "release preparation event repository is invalid")
    preparation_pr = _release_preparation_pr_identity(event.get("pull_request"))
    if (
        os.environ.get("GITHUB_REF") != f"refs/pull/{preparation_pr['number']}/merge"
        or os.environ.get("GITHUB_HEAD_REF") != preparation_pr["head_ref"]
    ):
        reject("OPENCODE_PREPARATION_PR_INVALID", "release preparation event ref is invalid")

    checked_out_sha = subprocess.run(
        ["git", "rev-parse", "HEAD"], check=True, text=True, stdout=subprocess.PIPE
    ).stdout.strip()
    parents = subprocess.run(
        ["git", "show", "-s", "--format=%P", sha],
        check=True, text=True, stdout=subprocess.PIPE,
    ).stdout.split()
    if checked_out_sha != sha or parents != [preparation_pr["base_sha"], preparation_pr["head_sha"]]:
        reject("OPENCODE_PREPARATION_PR_STALE", "checkout is not the exact release PR merge candidate")
    _assert_current_release_preparation_pr(preparation_pr, sha)
    master_sha = _public_canonical_ref_sha("master")
    if _public_canonical_ref_sha("develop") != preparation_pr["base_sha"]:
        reject("STALE_DEVELOP_SHA", "release preparation must use the current develop base")

    previous_version = extract_release_version(
        git_bytes(master_sha, "install.ps1").decode("utf-8-sig"), "current master"
    )
    candidate_version = extract_release_version(
        git_bytes(sha, "install.ps1").decode("utf-8-sig"), "release preparation candidate"
    )
    if version_key(candidate_version) < version_key(previous_version):
        reject("RELEASE_VERSION_NOT_INCREASING", "release preparation version is older than master")
    if candidate_version == previous_version:
        message = f"OPENCODE_PREPARATION_COMPATIBILITY_NOT_REQUIRED: installer version {candidate_version} is unchanged from master"
    else:
        source_tree = git_tree_sha(sha)
        resolved, proof = verify_opencode_release_compatibility(
            sha, source_tree, candidate_version, preparation_pr=preparation_pr
        )
        message = (
            f"OPENCODE_PREPARATION_COMPATIBILITY: source={sha} tree={source_tree} "
            f"version={candidate_version} runtime={resolved['version']} "
            f"native_run={proof['run_id']} attempt={proof['attempt']}"
        )

    _assert_current_release_preparation_pr(preparation_pr, sha)
    if _public_canonical_ref_sha("develop") != preparation_pr["base_sha"]:
        reject("STALE_DEVELOP_SHA", "develop moved during release preparation")
    if _public_canonical_ref_sha("master") != master_sha:
        reject("STALE_MASTER_SHA", "master moved during release preparation")
    print(message)


def verify_opencode_promotion_command(args: argparse.Namespace) -> None:
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    sha = os.environ.get("GITHUB_SHA", "").lower()
    if (
        repository.casefold() != REPOSITORY.casefold()
        or os.environ.get("GITHUB_EVENT_NAME") != "pull_request"
        or os.environ.get("GITHUB_BASE_REF") != "master"
        or os.environ.get("GITHUB_HEAD_REF") != "develop"
        or not SHA.fullmatch(sha)
    ):
        reject(
            "OPENCODE_PROMOTION_CONTEXT_INVALID",
            "compatibility proof applies only to a canonical develop-to-master pull request",
        )
    try:
        with open(args.event, encoding="utf-8") as stream:
            event = json.load(stream)
    except (OSError, UnicodeError, json.JSONDecodeError):
        reject("OPENCODE_PROMOTION_EVENT_INVALID", "pull request event metadata is unavailable")

    pull_request = event.get("pull_request") if isinstance(event, dict) else None
    base = pull_request.get("base") if isinstance(pull_request, dict) else None
    head = pull_request.get("head") if isinstance(pull_request, dict) else None
    base_repo = base.get("repo") if isinstance(base, dict) else None
    head_repo = head.get("repo") if isinstance(head, dict) else None
    number = pull_request.get("number") if isinstance(pull_request, dict) else None
    base_sha = base.get("sha") if isinstance(base, dict) else None
    source_sha = head.get("sha") if isinstance(head, dict) else None
    if (
        not isinstance(event, dict)
        or not isinstance(event.get("repository"), dict)
        or str(event["repository"].get("full_name", "")).casefold() != REPOSITORY.casefold()
        or type(number) is not int
        or number <= 0
        or not isinstance(base, dict)
        or base.get("ref") != "master"
        or not isinstance(base_repo, dict)
        or str(base_repo.get("full_name", "")).casefold() != REPOSITORY.casefold()
        or not isinstance(base_sha, str)
        or not SHA.fullmatch(base_sha)
        or not isinstance(head, dict)
        or head.get("ref") != "develop"
        or not isinstance(head_repo, dict)
        or str(head_repo.get("full_name", "")).casefold() != REPOSITORY.casefold()
        or not isinstance(source_sha, str)
        or not SHA.fullmatch(source_sha)
        or pull_request.get("state") != "open"
        or pull_request.get("merged_at") is not None
        or os.environ.get("GITHUB_REF") != f"refs/pull/{number}/merge"
    ):
        reject(
            "OPENCODE_PROMOTION_EVENT_INVALID",
            "event must identify one open canonical develop-to-master pull request",
        )

    if _public_canonical_ref_sha("master") != base_sha:
        reject("STALE_MASTER_SHA", "promotion pull request is not based on current master")
    if _public_canonical_ref_sha("develop") != source_sha:
        reject("STALE_DEVELOP_SHA", "promotion source is not the current canonical develop tip")

    checked_out_sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ).stdout.strip()
    if checked_out_sha != sha:
        reject("CHECKOUT_SHA_MISMATCH", "promotion checkout must equal the exact pull request merge SHA")
    parent_text = subprocess.run(
        ["git", "show", "-s", "--format=%P", sha],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ).stdout.strip()
    if parent_text.split() != [base_sha, source_sha]:
        reject(
            "OPENCODE_PROMOTION_SOURCE_MISMATCH",
            "pull request merge parents do not equal the canonical master base and develop head",
        )

    try:
        previous_installer = git_bytes(base_sha, "install.ps1").decode("utf-8-sig")
        candidate_installer = git_bytes(source_sha, "install.ps1").decode("utf-8-sig")
    except UnicodeDecodeError:
        reject("OPENCODE_PROMOTION_SOURCE_INVALID", "promotion installer source is not valid UTF-8")
    previous_version = extract_release_version(previous_installer, "promotion base")
    candidate_version = extract_release_version(candidate_installer, "promotion candidate")
    if candidate_version == previous_version:
        if _public_canonical_ref_sha("master") != base_sha:
            reject("STALE_MASTER_SHA", "master moved during promotion qualification")
        if _public_canonical_ref_sha("develop") != source_sha:
            reject("STALE_DEVELOP_SHA", "develop moved during promotion qualification")
        print(
            f"OPENCODE_PROMOTION_COMPATIBILITY_NOT_REQUIRED: installer version "
            f"{candidate_version} is unchanged from master"
        )
        return
    if version_key(candidate_version) < version_key(previous_version):
        reject(
            "RELEASE_VERSION_NOT_INCREASING",
            "develop installer version is older than current master",
        )

    source_tree = git_tree_sha(source_sha)
    if git_tree_sha(sha) != source_tree:
        reject(
            "NATIVE_PROOF_SOURCE_MISMATCH",
            "promotion merge tree differs from its canonical develop source tree",
        )
    resolved, proof = verify_opencode_release_compatibility(
        source_sha,
        source_tree,
        candidate_version,
    )
    if _public_canonical_ref_sha("master") != base_sha:
        reject("STALE_MASTER_SHA", "master moved during promotion compatibility qualification")
    if _public_canonical_ref_sha("develop") != source_sha:
        reject("STALE_DEVELOP_SHA", "develop moved during promotion compatibility qualification")
    print(
        f"OPENCODE_PROMOTION_COMPATIBILITY: source={source_sha} tree={source_tree} "
        f"version={candidate_version} runtime={resolved['version']} "
        f"native_run={proof['run_id']} attempt={proof['attempt']}"
    )


def prepare(args: argparse.Namespace) -> None:
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    sha = os.environ.get("GITHUB_SHA", "").lower()
    token = os.environ.get("GITHUB_TOKEN", "")
    if not token:
        reject("GITHUB_TOKEN_MISSING", "read-only metadata token is required")
    with open(args.event, encoding="utf-8") as stream:
        event = json.load(stream)
    if repository.casefold() != REPOSITORY.casefold() or os.environ.get("GITHUB_REF") != "refs/heads/master":
        reject("RELEASE_EVENT_INVALID", "release workflow accepts only the canonical master push")
    if os.environ.get("OLYMPUS_RELEASE_ENABLED") != "true":
        reject("RELEASE_OPT_IN_DISABLED", "OLYMPUS_RELEASE_ENABLED must be exactly true")
    if not SHA.fullmatch(sha):
        reject("RELEASE_SHA_INVALID", "workflow SHA must be a full Git object ID")

    api = GitHub(token, repository)
    checked_out_sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ).stdout.strip()
    if checked_out_sha != sha:
        reject("CHECKOUT_SHA_MISMATCH", "candidate checkout must equal the push SHA")
    current_master = api.get("/git/ref/heads/master")
    current_master_sha = (current_master.get("object") or {}).get("sha", "")
    parent_text = subprocess.run(
        ["git", "show", "-s", "--format=%P", sha],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ).stdout.strip()
    parents = parent_text.split() if parent_text else []
    associated = api.get(f"/commits/{sha}/pulls?per_page=100")
    if not isinstance(associated, list):
        reject("PROMOTION_PR_METADATA_INVALID", "associated PR response is malformed")
    validate_promotion(event, repository, sha, parents, associated, current_master_sha)

    before_installer = git_bytes(event["before"], "install.ps1").decode("utf-8-sig")
    candidate_installer = git_bytes(sha, "install.ps1").decode("utf-8-sig")
    version_before = extract_release_version(before_installer, "previous")
    version_after = extract_release_version(candidate_installer, "candidate")
    if version_before == version_after:
        print(f"RELEASE_NOOP: {version_after} unchanged from previous master; no tag or release mutation")
        write_output({"mode": "noop", "version": version_after, "sha": sha})
        return

    latest = api.get("/releases/latest", optional=True)
    if latest is not None:
        latest_tag = latest.get("tag_name")
        if not isinstance(latest_tag, str):
            reject("LATEST_RELEASE_INVALID", "latest release has no tag_name")
        latest_key = version_key(latest_tag)
        if latest_key > version_key(version_after):
            reject("RELEASE_VERSION_NOT_LATEST", "candidate is not newer than latest public release")

    try:
        immutable_status, immutable_body = api.request("GET", "/immutable-releases")
    except ApiError as error:
        immutable_status, immutable_body = error.status, None
    immutability_evidence = check_immutable_setting(
        immutable_status,
        immutable_body,
        os.environ.get("OLYMPUS_RELEASE_IMMUTABILITY_CONFIRMED", ""),
    )

    changelog = git_bytes(sha, "CHANGELOG.md").decode("utf-8-sig")
    body = extract_release_notes(changelog, version_after)
    assets = {name: git_bytes(sha, path) for name, path in ASSET_PATHS.items()}
    expected_assets = {name: sha256(data) for name, data in assets.items()}
    tag_path = "/git/ref/tags/" + urllib.parse.quote(version_after, safe="")
    tag_ref = api.get(tag_path, optional=True)
    release_path = "/releases/tags/" + urllib.parse.quote(version_after, safe="")
    try:
        release_status, release = api.request("GET", release_path)
    except ApiError as error:
        if error.status != 404:
            raise
        release_status, release = 404, None
    if release_status == 200 and release is None:
        reject("RELEASE_METADATA_INVALID", "release-by-tag returned an empty response")
    if release_status not in (200, 404):
        reject("RELEASE_METADATA_INVALID", "release-by-tag returned an unexpected status")
    if release_status == 404:
        release = None
    elif not isinstance(release, dict):
        reject("RELEASE_METADATA_INVALID", "release-by-tag response is malformed")
    tag_object = None
    if tag_ref is not None:
        ref_object = tag_ref.get("object") or {}
        if ref_object.get("type") == "tag" and isinstance(ref_object.get("sha"), str):
            tag_object = api.get("/git/tags/" + urllib.parse.quote(ref_object["sha"], safe=""))
    mode = classify_existing_release(
        version_before=version_before,
        version_after=version_after,
        latest_release=latest,
        tag_ref=tag_ref,
        tag_object=tag_object,
        release=release,
        sha=sha,
        body=body,
        expected_assets=expected_assets,
    )
    if mode == "published":
        print(f"RELEASE_ALREADY_PUBLISHED: {version_after}; read-only public verification required")
        write_output({
            "mode": mode,
            "version": version_after,
            "sha": sha,
            "body_b64": base64.b64encode(body.encode("utf-8")).decode("ascii"),
            "body_sha256": sha256(body.encode("utf-8")),
            "ps1_sha256": expected_assets["install-olympus.ps1"],
            "sh_sha256": expected_assets["install-olympus.sh"],
            "ps1_size": str(len(assets["install-olympus.ps1"])),
            "sh_size": str(len(assets["install-olympus.sh"])),
            "immutability_evidence": immutability_evidence,
        })
        return

    source_sha = parents[1]
    candidate_tree = git_tree_sha(sha)
    source_tree = git_tree_sha(source_sha)
    if source_tree != candidate_tree:
        reject(
            "NATIVE_PROOF_SOURCE_MISMATCH",
            "promoted candidate tree differs from its canonical develop source tree",
        )
    resolved_runtime, native_proof = verify_opencode_release_compatibility(
        source_sha,
        source_tree,
        version_after,
    )
    print(
        f"OPENCODE_RELEASE_COMPATIBILITY: source={source_sha} tree={source_tree} "
        f"runtime={resolved_runtime['version']} native_run={native_proof['run_id']} "
        f"attempt={native_proof['attempt']}"
    )

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, data in assets.items():
        (out_dir / name).write_bytes(data)
    (out_dir / "release-notes.md").write_text(body, encoding="utf-8", newline="\n")
    body_hash = sha256(body.encode("utf-8"))
    manifest = {
        "version": version_after,
        "sha": sha,
        "body_sha256": body_hash,
        "assets": expected_assets,
        "immutability_evidence": immutability_evidence,
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, sort_keys=True, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    output = {
        "mode": mode,
        "version": version_after,
        "sha": sha,
        "body_b64": base64.b64encode(body.encode("utf-8")).decode("ascii"),
        "body_sha256": body_hash,
        "ps1_sha256": expected_assets["install-olympus.ps1"],
        "sh_sha256": expected_assets["install-olympus.sh"],
        "ps1_size": str(len(assets["install-olympus.ps1"])),
        "sh_size": str(len(assets["install-olympus.sh"])),
        "immutability_evidence": immutability_evidence,
        "opencode_runtime_version": resolved_runtime["version"],
        "native_proof_run_id": native_proof["run_id"],
        "native_proof_attempt": native_proof["attempt"],
        "native_proof_source_sha": native_proof["source_sha"],
        "native_proof_source_tree": native_proof["source_tree"],
        "native_proof_workflow_blob": native_proof["workflow_blob"],
    }
    write_output(output)
    print(
        f"RELEASE_PLAN: mode={mode} version={version_after} sha={sha} "
        f"immutability={immutability_evidence}"
    )


def _download_public_asset(url: str) -> bytes:
    if not isinstance(url, str) or not url.startswith("https://"):
        reject("PUBLIC_ASSET_UNAVAILABLE", "latest-release asset URL is missing or not HTTPS")
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Olympus-release-verification"},
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            if urllib.parse.urlparse(response.geturl()).scheme != "https":
                reject("PUBLIC_ASSET_UNAVAILABLE", "asset download left HTTPS")
            content = response.read(8 * 1024 * 1024 + 1)
            if len(content) > 8 * 1024 * 1024:
                reject("PUBLIC_ASSET_TOO_LARGE", "installer asset exceeds the 8 MiB verification limit")
            return content
    except (urllib.error.URLError, TimeoutError):
        reject("PUBLIC_ASSET_UNAVAILABLE", "latest-release asset could not be downloaded")


def _verify_release_assets(
    release: dict,
    expected: dict[str, str],
    *,
    public: bool,
    version: str,
) -> None:
    assets = release.get("assets")
    if not isinstance(assets, list) or len(assets) != len(expected):
        reject("PUBLIC_ASSET_SET_INVALID", "release must contain exactly the two expected installer assets")
    found: set[str] = set()
    for asset in assets:
        name = asset.get("name") if isinstance(asset, dict) else None
        if name not in expected or name in found:
            reject("PUBLIC_ASSET_SET_INVALID", "release contains an unexpected or duplicate asset")
        found.add(name)
        digest = asset.get("digest")
        expected_digest = f"sha256:{expected[name]}"
        if digest is not None and digest != expected_digest:
            reject("PUBLIC_ASSET_DIGEST_MISMATCH", f"{name} API digest does not match the tagged source")
        if public:
            url = asset.get("browser_download_url", "")
            parsed = urllib.parse.urlparse(url)
            expected_path = f"/{REPOSITORY}/releases/download/{version}/{name}"
            if parsed.netloc.casefold() != "github.com" or parsed.path != expected_path:
                reject("PUBLIC_ASSET_URL_INVALID", f"{name} is not the exact canonical release asset URL")
            content = _download_public_asset(url)
            if sha256(content) != expected[name]:
                reject("PUBLIC_ASSET_BYTES_MISMATCH", f"{name} public bytes do not match the tagged source")
    if found != set(expected):
        reject("PUBLIC_ASSET_SET_INVALID", "one or more required installer assets are absent")


def verify_public(args: argparse.Namespace) -> None:
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    token = os.environ.get("GITHUB_TOKEN", "")
    if repository.casefold() != REPOSITORY.casefold() or not token:
        reject("PUBLIC_VERIFY_CONTEXT_INVALID", "canonical repository read token is required")
    version_key(args.version)
    if not SHA.fullmatch(args.sha):
        reject("PUBLIC_VERIFY_INPUT_INVALID", "expected commit SHA is malformed")
    if not re.fullmatch(r"[0-9a-f]{64}", args.body_sha256):
        reject("PUBLIC_VERIFY_INPUT_INVALID", "expected release-notes SHA-256 is malformed")
    expected_assets = {
        "install-olympus.ps1": args.ps1_sha256,
        "install-olympus.sh": args.sh_sha256,
    }
    for digest in expected_assets.values():
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            reject("PUBLIC_VERIFY_INPUT_INVALID", "expected asset SHA-256 is malformed")
    api = GitHub(token, repository)
    current_master = api.get("/git/ref/heads/master")
    if (current_master.get("object") or {}).get("sha") != args.sha:
        reject("PUBLIC_VERIFY_STALE_SHA", "the published release SHA is no longer current master")
    latest = api.get("/releases/latest")
    release = api.get("/releases/tags/" + urllib.parse.quote(args.version, safe=""))
    if latest.get("tag_name") != args.version:
        reject("PUBLIC_LATEST_MISMATCH", "the exact candidate is not the latest public release")
    body = release.get("body")
    if (
        release.get("tag_name") != args.version
        or release.get("draft") is not False
        or release.get("prerelease") is not False
        or release.get("immutable") is not True
        or not _valid_timestamp(release.get("published_at"))
        or (release.get("author") or {}).get("login") != BOT_NAME
        or not isinstance(body, str)
        or sha256(body.encode("utf-8")) != args.body_sha256
    ):
        reject("PUBLIC_RELEASE_STATE_INVALID", "published release identity or immutable state is invalid")
    published_at = datetime.fromisoformat(release["published_at"].replace("Z", "+00:00"))
    if published_at > datetime.now(timezone.utc) + timedelta(minutes=5):
        reject("PUBLIC_RELEASE_STATE_INVALID", "publication timestamp is more than five minutes in the future")
    tag_ref = api.get("/git/ref/tags/" + urllib.parse.quote(args.version, safe=""))
    ref_object = tag_ref.get("object") or {}
    if ref_object.get("type") != "tag" or not isinstance(ref_object.get("sha"), str):
        reject("PUBLIC_TAG_INVALID", "published release must reference an annotated tag")
    tag_object = api.get("/git/tags/" + urllib.parse.quote(ref_object["sha"], safe=""))
    _require_tag(tag_ref, tag_object, args.version, args.sha)
    _verify_release_assets(release, expected_assets, public=True, version=args.version)
    print(
        f"PUBLIC_RELEASE_VERIFIED: {args.version} immutable=true "
        "latest=true exact PS1/sh asset bytes verified"
    )
    print("PUBLIC_INSTALL_LIFECYCLE: PENDING (this workflow does not equate mock qualification with endpoint install)")


def main() -> int:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)
    prepare_parser = subparsers.add_parser("prepare")
    prepare_parser.add_argument("--event", required=True)
    prepare_parser.add_argument("--out-dir", required=True)
    prepare_parser.set_defaults(function=prepare)
    verify_parser = subparsers.add_parser("verify-public")
    verify_parser.add_argument("--version", required=True)
    verify_parser.add_argument("--sha", required=True)
    verify_parser.add_argument("--body-sha256", required=True)
    verify_parser.add_argument("--ps1-sha256", required=True)
    verify_parser.add_argument("--sh-sha256", required=True)
    verify_parser.set_defaults(function=verify_public)
    hosted_parser = subparsers.add_parser("qualify-hosted-readonly")
    hosted_parser.set_defaults(function=qualify_hosted_readonly)
    opencode_runtime_parser = subparsers.add_parser("resolve-opencode-runtime")
    opencode_runtime_parser.set_defaults(function=resolve_opencode_runtime_command)
    opencode_compatibility_parser = subparsers.add_parser(
        "verify-opencode-release-compatibility"
    )
    opencode_compatibility_parser.set_defaults(
        function=verify_opencode_release_compatibility_command
    )
    opencode_preparation_parser = subparsers.add_parser("verify-opencode-preparation-pr")
    opencode_preparation_parser.add_argument("--event", required=True)
    opencode_preparation_parser.set_defaults(function=verify_opencode_preparation_pr_command)
    opencode_promotion_parser = subparsers.add_parser(
        "verify-opencode-promotion"
    )
    opencode_promotion_parser.add_argument("--event", required=True)
    opencode_promotion_parser.set_defaults(
        function=verify_opencode_promotion_command
    )
    args = parser.parse_args()
    try:
        args.function(args)
    except (ReleaseError, OSError, json.JSONDecodeError, subprocess.CalledProcessError) as error:
        message = str(error)
        if not re.match(r"^[A-Z][A-Z0-9_]+:", message):
            message = "RELEASE_INTERNAL_ERROR: release gate failed closed"
        print(message, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
