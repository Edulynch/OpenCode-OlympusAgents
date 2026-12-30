import argparse
import ast
import base64
from contextlib import redirect_stdout
import importlib.util
import io
import json
import os
import re
import tempfile
import textwrap
import time
import unittest
from pathlib import Path
from unittest import mock
import urllib.error
import urllib.parse


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("olympus_release", ROOT / ".github/release.py")
release = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(release)


def promotion_fixture(head_ref="develop"):
    sha = "a" * 40
    before = "b" * 40
    head_sha = "c" * 40
    event = {
        "repository": {"full_name": release.REPOSITORY},
        "ref": "refs/heads/master",
        "before": before,
        "after": sha,
        "created": False,
        "deleted": False,
        "forced": False,
    }
    pr = {
        "number": 12,
        "state": "closed",
        "merged_at": "2026-01-01T00:00:00Z",
        "merge_commit_sha": sha,
        "base": {
            "ref": "master",
            "repo": {"full_name": release.REPOSITORY},
        },
        "head": {
            "ref": head_ref,
            "sha": head_sha,
            "repo": {"full_name": release.REPOSITORY},
        },
    }
    return event, sha, before, head_sha, pr


def master_release_rules_fixture(
    *,
    approvals=1,
    extra_approval=False,
    contexts=("FAST / Windows", "Promotion source"),
    merge_methods=("merge",),
):
    return [
        {
            "type": "pull_request",
            "parameters": {
                "allowed_merge_methods": list(merge_methods),
                "dismiss_stale_reviews_on_push": True,
                "require_code_owner_review": False,
                "require_last_push_approval": False,
                "required_approving_review_count": approvals,
                "require_extra_approval_for_unattributed_changes": extra_approval,
                "required_review_thread_resolution": False,
                "required_reviewers": [],
            },
        },
        {
            "type": "required_status_checks",
            "parameters": {
                "required_status_checks": [
                    {"context": context, "integration_id": None}
                    for context in contexts
                ],
                "strict_required_status_checks_policy": False,
            },
        },
    ]


def release_pr_detail_fixture(associated, *, author_id=101, merger=None):
    head = associated["head"]
    base = associated["base"]
    return {
        "number": associated["number"],
        "state": "closed",
        "merged": True,
        "merged_at": associated["merged_at"],
        "merge_commit_sha": associated["merge_commit_sha"],
        "base": {
            "ref": base["ref"],
            "repo": {"full_name": release.REPOSITORY},
        },
        "head": {
            "ref": head["ref"],
            "sha": head["sha"],
            "repo": {"full_name": release.REPOSITORY},
        },
        "user": {"id": author_id, "login": "release-author", "type": "User"},
        "merged_by": merger
        or {
            "id": release.RELEASE_MAINTAINER_ID,
            "login": "human-merger",
            "type": "User",
        },
    }


def release_review_fixture(
    review_id=1,
    *,
    reviewer_id=202,
    state="APPROVED",
    commit_id="c" * 40,
    submitted_at="2025-12-31T23:59:00Z",
    login=None,
    user_type="User",
):
    return {
        "id": review_id,
        "state": state,
        "commit_id": commit_id,
        "submitted_at": submitted_at,
        "user": {
            "id": reviewer_id,
            "login": login or f"reviewer-{reviewer_id}",
            "type": user_type,
        },
    }


def native_push_event_fixture(sha, *, run_id=12345, attempt=2):
    return {
        "action": "completed",
        "repository": {"full_name": release.REPOSITORY},
        "workflow_run": {
            "id": run_id,
            "run_attempt": attempt,
            "workflow_id": release.NATIVE_WORKFLOW_ID,
            "path": release.NATIVE_WORKFLOW_PATH,
            "name": release.NATIVE_WORKFLOW_NAME,
            "event": "push",
            "head_branch": "master",
            "head_sha": sha,
            "status": "completed",
            "conclusion": "success",
            "repository": {"full_name": release.REPOSITORY},
            "head_repository": {"full_name": release.REPOSITORY},
        },
    }


def fast_push_event_fixture(
    sha, *, run_id=54321, attempt=3, workflow_id=987654
):
    return {
        "action": "completed",
        "repository": {"full_name": release.REPOSITORY},
        "workflow_run": {
            "id": run_id,
            "run_attempt": attempt,
            "workflow_id": workflow_id,
            "path": release.FAST_WORKFLOW_PATH,
            "name": release.FAST_WORKFLOW_NAME,
            "event": "push",
            "head_branch": "master",
            "head_sha": sha,
            "status": "completed",
            "conclusion": "success",
            "repository": {"full_name": release.REPOSITORY},
            "head_repository": {"full_name": release.REPOSITORY},
            "referenced_workflows": [],
        },
    }


def assert_reason(test, reason, callback):
    with test.assertRaisesRegex(release.ReleaseError, reason):
        callback()


def opencode_release(
    tag,
    *,
    draft=False,
    prerelease=False,
    published_at="2026-01-01T00:00:00Z",
):
    return {
        "tag_name": tag,
        "draft": draft,
        "prerelease": prerelease,
        "published_at": published_at,
    }


def npm_opencode_manifest(version):
    integrity = "sha512-" + base64.b64encode(b"x" * 64).decode("ascii")
    return {
        "_id": f"@opencode/cli@{version}",
        "name": "@opencode/cli",
        "version": version,
        "dist": {
            "integrity": integrity,
            "tarball": f"https://registry.npmjs.org/@opencode/cli/-/cli-{version}.tgz",
        },
    }


def valid_release_notes(version):
    guide = (
        f"https://github.com/{release.REPOSITORY}/blob/{version}/docs/INSTALLATION.md"
    )
    verify = guide + "#release-selection-identity-and-executable-source"
    return (
        f"# Release notes\n\n## {version}\n\n"
        "### Highlights\n\n- Release behavior.\n\n"
        "### Capability limits\n\n- Qualification limits.\n\n"
        "## Installation\n\n"
        f"Use the [installation guide]({guide}).\n\n"
        "## Verify installation\n\n"
        f"See the [verification guide]({verify}).\n"
    )


def extract_tag_guard_script():
    return extract_release_job_script("tag")


def extract_release_job_script(name):
    """Reassemble the exact workflow-owned source used by each privileged job."""
    if name not in ("tag", "draft", "publish"):
        raise AssertionError(f"unknown release writer: {name}")
    text = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    job = re.search(rf"(?ms)^  {re.escape(name)}:\n(?P<body>.*?)(?=^  [a-z][a-z-]*:\n|\Z)", text)
    if job is None:
        raise AssertionError(f"release {name} job is missing")
    directory = "$RUNNER_TEMP/olympus-release-writer"
    helpers = [("release_writer_common", "common.py")]
    if name != "publish":
        helpers.append(("release_writer_tag_draft", "tag-draft.py"))
    sources = []
    for anchor, filename in helpers:
        declaration = f"      - {'&' if name == 'tag' else '*'}{anchor}\n"
        if job.group("body").count(declaration) != 1:
            raise AssertionError(f"release {name} must use {anchor} exactly once")
        command = f'          cat > "{directory}/{filename}" <<\'PY\''
        script = re.search(
            rf"(?ms)^{re.escape(command)}\n(?P<body>.*?)^          PY[ \t]*$",
            text,
        )
        if script is None:
            raise AssertionError(f"release writer helper {filename} is missing")
        sources.append(textwrap.dedent(script.group("body")))
    inputs = " ".join(f'"{directory}/{filename}"' for _, filename in helpers)
    command = f'          cat {inputs} - > "{directory}/writer.py" <<\'PY\''
    execute = f'          python3 - < "{directory}/writer.py"'
    script = re.search(
        rf"(?ms)^{re.escape(command)}\n(?P<body>.*?)^          PY[ \t]*\n{re.escape(execute)}[ \t]*$",
        job.group("body"),
    )
    if script is None:
        raise AssertionError(f"release {name} writer assembly or execution is missing")
    sources.append(textwrap.dedent(script.group("body")))
    return "\n".join(sources)


def extract_promotion_guard_script():
    text = (ROOT / ".github/workflows/promotion-guard.yml").read_text(encoding="utf-8")
    script = re.search(
        r"(?ms)^          python3 - <<'PY'\r?\n(?P<body>.*?)^          PY[ \t]*\r?$",
        text,
    )
    if script is None:
        raise AssertionError("promotion guard heredoc is missing")
    return textwrap.dedent(script.group("body"))


class FakeResponse:
    status = 200

    def __init__(self, payload, headers=None):
        self.payload = json.dumps(payload).encode("utf-8")
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self, size=-1):
        return self.payload if size < 0 else self.payload[:size]


class FakeUrlResponse(FakeResponse):
    def __init__(self, payload, url, headers=None):
        super().__init__(payload, headers)
        self.url = url

    def geturl(self):
        return self.url


class FakeSignalTimer:
    SIGALRM = 14
    ITIMER_REAL = 0

    def __init__(self):
        self.initial_handler = object()
        self.handler = self.initial_handler
        self.timer = (0.0, 0.0)

    def getsignal(self, _signum):
        return self.handler

    def getitimer(self, _which):
        return self.timer

    def signal(self, _signum, handler):
        previous = self.handler
        self.handler = handler
        return previous

    def setitimer(self, _which, seconds, interval=0.0):
        previous = self.timer
        self.timer = (seconds, interval)
        return previous

    def expire(self):
        if self.timer[0] > 0:
            self.timer = (0.0, 0.0)
            self.handler(self.SIGALRM, None)


class FakeSlowBodyUrlResponse(FakeUrlResponse):
    def __init__(self, payload, url, timer, clock):
        super().__init__(payload, url)
        self.timer = timer
        self.clock = clock
        self.read_active = False
        self.interrupted_while_reading = False
        self.read_completed = False

    def read(self, size=-1):
        self.read_active = True
        try:
            self.clock["now"] = 91.0
            self.timer.expire()
            self.read_completed = True
            return super().read(size)
        except Exception:
            self.interrupted_while_reading = self.read_active
            raise
        finally:
            self.read_active = False


class OpenCodeRuntimeResolverTests(unittest.TestCase):
    def test_exact_published_stable_tag_matches_npm_latest(self):
        manifest = npm_opencode_manifest("2.4.10")
        resolved = release.resolve_opencode_runtime(
            opencode_release("v2.4.10"), manifest
        )
        self.assertEqual(
            resolved,
            {
                "version": "2.4.10",
                "tag": "v2.4.10",
                "npm_integrity": manifest["dist"]["integrity"],
            },
        )

    def test_requires_matching_published_stable_release_and_canonical_npm_manifest(self):
        valid = opencode_release("v2.4.4")
        manifest = npm_opencode_manifest("2.4.4")
        for bad_release in (
            opencode_release("v2.4.3"),
            opencode_release("v2.4.4", draft=True),
            opencode_release("v2.4.4", prerelease=True),
            opencode_release("v2.4.4", published_at=None),
        ):
            with self.subTest(bad_release=bad_release):
                assert_reason(
                    self,
                    "OPENCODE_RELEASE_MISMATCH",
                    lambda: release.resolve_opencode_runtime(bad_release, manifest),
                )
        for bad_manifest in (
            {**manifest, "name": "@opencode/wrong"},
            {**manifest, "_id": "@opencode/cli@2.4.3"},
            {**manifest, "version": "2.4.3"},
            {**manifest, "dist": {}},
        ):
            with self.subTest(bad_manifest=bad_manifest):
                assert_reason(
                    self,
                    "OPENCODE_NPM_MISMATCH"
                    if bad_manifest.get("name") != release.OPENCODE_NPM_PACKAGE
                    or bad_manifest.get("_id") != "@opencode/cli@2.4.4"
                    or bad_manifest.get("version") != "2.4.4"
                    else "OPENCODE_NPM_MANIFEST_INVALID",
                    lambda: release.resolve_opencode_runtime(valid, bad_manifest),
                )

        bad_integrity = npm_opencode_manifest("2.4.4")
        bad_integrity["dist"]["integrity"] = "sha512-not-base64"
        bad_tarballs = (
            "https://registry.npmjs.org/@opencode/cli/-/cli-2.4.4.tgz?alt=1",
            "https://user@registry.npmjs.org/@opencode/cli/-/cli-2.4.4.tgz",
            "https://registry.npmjs.org/@opencode/wrong/-/cli-2.4.4.tgz",
            "https://registry.npmjs.org/@opencode/cli/-/cli-2.4.4.tgz#other",
            "http://registry.npmjs.org/@opencode/cli/-/cli-2.4.4.tgz",
        )
        for bad in (bad_integrity, *(
            {**npm_opencode_manifest("2.4.4"), "dist": {
                **npm_opencode_manifest("2.4.4")["dist"],
                "tarball": tarball,
            }}
            for tarball in bad_tarballs
        )):
            with self.subTest(bad=bad):
                assert_reason(
                    self,
                    "OPENCODE_NPM_MANIFEST_INVALID",
                    lambda: release.resolve_opencode_runtime(valid, bad),
                )

    def test_fetches_npm_latest_then_the_exact_github_tag(self):
        responses = [
            FakeResponse(npm_opencode_manifest("2.4.4")),
            FakeResponse(opencode_release("v2.4.4")),
        ]
        requests = []

        def fake_open(request, timeout):
            self.assertLessEqual(timeout, 30)
            requests.append(request.full_url)
            return responses.pop(0)

        resolved = release.fetch_opencode_runtime(opener=fake_open)
        self.assertEqual(resolved["version"], "2.4.4")
        self.assertEqual(
            requests,
            [
                "https://registry.npmjs.org/%40opencode%2fcli/latest",
                "https://api.github.com/repos/anomalyco/opencode/releases/tags/v2.4.4",
            ],
        )

    def test_actions_token_is_confined_to_exact_tag_get(self):
        with (
            mock.patch.dict(os.environ, OLYMPUS_NATIVE_GITHUB_TOKEN="fixture-only"),
            mock.patch.object(release.urllib.request, "urlopen",
                              return_value=FakeResponse(npm_opencode_manifest("2.4.4"))) as npm,
            mock.patch.object(release.urllib.request, "build_opener") as build,
            mock.patch.object(release, "write_output") as output,
            redirect_stdout(io.StringIO()) as logs,
        ):
            build.return_value.open.return_value = FakeResponse(opencode_release("v2.4.4"))
            release.resolve_opencode_runtime_command(argparse.Namespace(actions=True))
            self.assertNotIn("OLYMPUS_NATIVE_GITHUB_TOKEN", os.environ)
        npm.assert_called_once()
        self.assertIsNone(npm.call_args.args[0].get_header("Authorization"))
        build.return_value.open.assert_called_once()
        request = build.return_value.open.call_args.args[0]
        self.assertEqual(request.get_method(), "GET")
        self.assertEqual(request.full_url,
                         "https://api.github.com/repos/anomalyco/opencode/releases/tags/v2.4.4")
        self.assertEqual(request.get_header("Authorization"), "Bearer fixture-only")
        self.assertNotIn("Authorization", request.headers)
        self.assertIn("github_auth=actions", logs.getvalue())
        self.assertNotIn("fixture-only", logs.getvalue() + str(output.call_args))
        for target in ("https://api.github.com/other", "https://example.org/"):
            with self.assertRaisesRegex(release.ReleaseError, "OPENCODE_RELEASE_INVALID"):
                build.call_args.args[0].redirect_request(request, None, 302, "", {}, target)

    def test_actions_rejects_missing_or_invalid_token_before_network(self):
        for token in ("", "bad token", "bad\nheader"):
            with (
                self.subTest(token=token),
                mock.patch.dict(os.environ, OLYMPUS_NATIVE_GITHUB_TOKEN=token),
                mock.patch.object(release, "fetch_opencode_runtime") as fetch,
                self.assertRaisesRegex(release.ReleaseError, "OPENCODE_RUNTIME_TOKEN_INVALID"),
            ):
                release.resolve_opencode_runtime_command(argparse.Namespace(actions=True))
            fetch.assert_not_called()

    def test_tag_403_respects_retry_signals_and_redacts_errors(self):
        for headers, expected in (
            ({}, "forbidden without"),
            ({"X-RateLimit-Remaining": "0", "Retry-After": "9999"}, "retry budget"),
            ({"Retry-After": "1"}, None),
        ):
            error = urllib.error.HTTPError("url", 403, "private detail", headers, None)
            opener = mock.Mock(side_effect=[error, FakeResponse(opencode_release("v2.4.4"))])
            with self.subTest(headers=headers), mock.patch.object(release.time, "sleep") as sleep:
                if expected:
                    with self.assertRaisesRegex(release.ReleaseError, expected) as caught:
                        release.fetch_opencode_release_tag("v2.4.4", opener=opener)
                    self.assertNotIn("private detail", str(caught.exception))
                    sleep.assert_not_called()
                    opener.assert_called_once()
                else:
                    release.fetch_opencode_release_tag("v2.4.4", opener=opener)
                    sleep.assert_called_once()
                    self.assertEqual(opener.call_count, 2)

    def test_official_response_routes_reject_alternate_hosts_queries_and_fragments(self):
        manifest = npm_opencode_manifest("2.4.4")
        for url in (
            "https://registry.npmjs.org.evil/@opencode/cli/latest",
            "https://registry.npmjs.org/@opencode/cli/latest?other=1",
            "https://user@registry.npmjs.org/@opencode/cli/latest",
            "https://registry.npmjs.org/@opencode/cli/latest#other",
        ):
            with self.subTest(url=url):
                assert_reason(
                    self,
                    "OPENCODE_NPM_MANIFEST_INVALID",
                    lambda: release.fetch_opencode_npm_latest(
                        opener=lambda request, timeout: FakeUrlResponse(
                            manifest, url
                        )
                    ),
                )

        for url in (
            "https://api.github.com.evil/repos/anomalyco/opencode/releases/tags/v2.4.4",
            "https://api.github.com/repos/anomalyco/opencode/releases/tags/v2.4.4?x=1",
            "https://api.github.com/repos/anomalyco/opencode/releases/tags/v2.4.4#x",
            "https://user@api.github.com/repos/anomalyco/opencode/releases/tags/v2.4.4",
        ):
            with self.subTest(url=url):
                assert_reason(
                    self,
                    "OPENCODE_RELEASE_INVALID",
                    lambda: release.fetch_opencode_release_tag(
                        "v2.4.4",
                        opener=lambda request, timeout: FakeUrlResponse(
                            opencode_release("v2.4.4"), url
                        ),
                    ),
                )

    def test_retries_transient_public_reads_and_respects_retry_after(self):
        manifest = npm_opencode_manifest("2.4.4")
        failure = urllib.error.HTTPError(
            "https://registry.npmjs.org/%40opencode%2fcli/latest",
            503,
            "unavailable",
            {"Retry-After": "4"},
            None,
        )
        calls = []

        def fake_open(request, timeout):
            calls.append(request.full_url)
            if len(calls) == 1:
                raise failure
            return FakeResponse(manifest)

        with (
            mock.patch.object(release.time, "monotonic", return_value=10.0),
            mock.patch.object(release.time, "sleep") as sleep,
        ):
            self.assertEqual(
                release.fetch_opencode_npm_latest(opener=fake_open), manifest
            )
        self.assertEqual(len(calls), 2)
        sleep.assert_called_once_with(4.0)
        with mock.patch.object(release.time, "time", return_value=100.0):
            self.assertEqual(
                release._public_retry_delay({"X-RateLimit-Reset": "105"}, 0),
                5.0,
            )

    def test_nontransient_reads_are_not_retried_and_diagnostics_hide_response_data(self):
        calls = []

        def not_found(request, timeout):
            calls.append(request.full_url)
            raise urllib.error.HTTPError(
                request.full_url, 404, "private body sentinel", {}, None
            )

        with mock.patch.object(release.time, "sleep") as sleep:
            with self.assertRaisesRegex(
                release.ReleaseError, "OPENCODE_RUNTIME_NETWORK_ERROR"
            ) as raised:
                release.fetch_opencode_npm_latest(opener=not_found)
        self.assertEqual(len(calls), 1)
        sleep.assert_not_called()
        self.assertNotIn("private body sentinel", str(raised.exception))

    def test_transient_retry_attempts_and_deadline_are_bounded(self):
        calls = []

        def unavailable(*_args, **_kwargs):
            calls.append(True)
            raise urllib.error.URLError("fixture")

        with (
            mock.patch.object(release, "PUBLIC_JSON_MAX_ATTEMPTS", 2),
            mock.patch.object(release.time, "monotonic", return_value=10.0),
            mock.patch.object(release.time, "sleep"),
        ):
            with self.assertRaisesRegex(
                release.ReleaseError, "OPENCODE_RUNTIME_NETWORK_ERROR"
            ):
                release.fetch_opencode_npm_latest(opener=unavailable)
        self.assertEqual(len(calls), 2)

    def test_readme_badges_match_the_fixture_selected_runtime(self):
        readmes = {
            name: (ROOT / name).read_text(encoding="utf-8")
            for name in ("README.md", "README.ES.md")
        }
        pattern = r"\[!\[OpenCode ([^\]]+)\]"
        tags = re.findall(pattern, readmes["README.md"])
        self.assertEqual(len(tags), 1)
        tag = tags[0]
        self.assertIsNotNone(release.OPENCODE_STABLE_V2_VERSION.fullmatch(tag))
        selected = release.resolve_opencode_runtime(
            opencode_release(tag), npm_opencode_manifest(tag[1:])
        )
        badge = (
            f"[![OpenCode {selected['tag']}]"
            f"(https://img.shields.io/badge/OpenCode-{selected['tag']}-2563eb?style=flat-square)]"
            f"(https://github.com/anomalyco/opencode/releases/tag/{selected['tag']})"
        )
        for readme, text in readmes.items():
            self.assertEqual(re.findall(pattern, text), [tag], readme)
            self.assertEqual(text.count(badge), 1, readme)

    def test_hosted_native_lane_installs_and_asserts_the_same_resolved_version(self):
        workflow = (ROOT / ".github/workflows/native-permission-api.yml").read_text(encoding="utf-8")
        smoke = (ROOT / "tests/global-installer/native-permission-api-smoke.ps1").read_text(encoding="utf-8")
        resolver = workflow.split("        id: resolve_runtime", 1)[1].split("      - name:", 1)[0]
        self.assertIn("python -B .github/release.py resolve-opencode-runtime --actions", resolver)
        self.assertIn("OLYMPUS_NATIVE_GITHUB_TOKEN: ${{ github.token }}", resolver)
        self.assertEqual(workflow.count("OLYMPUS_NATIVE_GITHUB_TOKEN"), 1)
        self.assertIn("steps.resolve_runtime.outputs.version", workflow)
        self.assertIn('npm install --global "@opencode/cli@$env:OPENCODE_RUNTIME_VERSION"', workflow)
        self.assertNotIn("@opencode/cli@latest", workflow)
        self.assertNotIn("npm view @opencode/cli", smoke)
        self.assertIn("OPENCODE_RUNTIME_VERSION: ${{ steps.resolve_runtime.outputs.version }}",
                      workflow.split("        id: native_probes", 1)[1].split("        run:", 1)[0])
        self.assertIn('$opencode -cne "opencode v$ExpectedRuntimeVersion"', smoke)
        self.assertIn('$serverCommand = "& $opencodeCommandLiteral serve', smoke)
        self.assertIn("git -C $SourceRoot rev-parse HEAD", smoke)
        self.assertIn("git rev-parse HEAD", workflow)


def native_proof_fixture(
    *,
    source_sha=None,
    source_tree=None,
    workflow_blob=None,
    runtime_version="2.4.4",
    runtime_tag=None,
    runtime_integrity=None,
    run_id=12345,
    attempt=2,
    event="workflow_dispatch",
    branch="develop",
):
    source_sha = source_sha or "a" * 40
    source_tree = source_tree or "b" * 40
    workflow_blob = workflow_blob or "c" * 40
    runtime_tag = runtime_tag or f"v{runtime_version}"
    runtime_integrity = runtime_integrity or npm_opencode_manifest(runtime_version)["dist"]["integrity"]
    run = {
        "id": run_id,
        "run_attempt": attempt,
        "workflow_id": release.NATIVE_WORKFLOW_ID,
        "path": release.NATIVE_WORKFLOW_PATH,
        "name": release.NATIVE_WORKFLOW_NAME,
        "event": event,
        "head_branch": branch,
        "head_sha": source_sha,
        "status": "completed",
        "conclusion": "success",
        "repository": {"full_name": release.REPOSITORY},
        "head_repository": {"full_name": release.REPOSITORY},
        "pull_requests": [],
        "referenced_workflows": [],
    }
    steps = [
        {"name": name, "conclusion": "success"}
        for name in release.NATIVE_REQUIRED_STEPS
    ]
    marker = release._native_proof_marker(
        source_sha, source_tree, workflow_blob, runtime_version, runtime_tag,
        runtime_integrity, run_id, attempt
    )
    steps.append({"name": marker, "conclusion": "success"})
    job = {
        "workflow_name": "Native V2 / Permission API",
        "run_id": run_id,
        "run_attempt": attempt,
        "head_sha": source_sha,
        "head_branch": branch,
        "status": "completed",
        "conclusion": "success",
        "steps": steps,
    }
    return run, [dict(job, name=name) for name in release.NATIVE_JOB_NAMES], {
        "source_sha": source_sha,
        "source_tree": source_tree,
        "workflow_blob": workflow_blob,
        "runtime_version": runtime_version,
        "runtime_tag": runtime_tag,
        "runtime_npm_integrity": runtime_integrity,
    }


def native_push_proof_fixture(
    source_sha,
    *,
    source_tree="b" * 40,
    workflow_blob="c" * 40,
    runtime_version="2.4.4",
    run_id=12345,
    attempt=2,
):
    run, jobs, expected = native_proof_fixture(
        source_sha=source_sha,
        source_tree=source_tree,
        workflow_blob=workflow_blob,
        runtime_version=runtime_version,
        run_id=run_id,
        attempt=attempt,
        event="push",
        branch="master",
    )
    return release.validate_native_qualification_proof(
        run,
        jobs,
        **expected,
        run_id=run_id,
        attempt=attempt,
        event="push",
        branch="master",
    )


def fast_push_proof_fixture(
    source_sha, *, run_id=54321, attempt=3, workflow_id=987654
):
    return {
        "run_id": str(run_id),
        "attempt": str(attempt),
        "workflow_id": str(workflow_id),
        "source_sha": source_sha,
    }


def fast_workflow_run_fixture(
    source_sha, *, run_id=54321, attempt=3, workflow_id=987654
):
    run = {
        "id": run_id,
        "run_attempt": attempt,
        "workflow_id": workflow_id,
        "path": release.FAST_WORKFLOW_PATH,
        "name": release.FAST_WORKFLOW_NAME,
        "event": "push",
        "head_branch": "master",
        "head_sha": source_sha,
        "status": "completed",
        "conclusion": "success",
        "repository": {"full_name": release.REPOSITORY},
        "head_repository": {"full_name": release.REPOSITORY},
        "referenced_workflows": [],
    }
    job = {
        "name": release.FAST_JOB_NAME,
        "workflow_name": release.FAST_WORKFLOW_NAME,
        "run_id": run_id,
        "run_attempt": attempt,
        "head_sha": source_sha,
        "head_branch": "master",
        "status": "completed",
        "conclusion": "success",
    }
    return run, [job]


def promotion_association(source_sha):
    """GitHub can attach this metadata to an already completed dispatch."""
    repo = {"url": f"https://api.github.com/repos/{release.REPOSITORY}"}
    return {
        "number": 276,
        "head": {"ref": "develop", "sha": source_sha, "repo": repo},
        "base": {"ref": "master", "sha": "f" * 40, "repo": repo},
    }


class ReleasePreparationNativeProofTests(unittest.TestCase):
    def setUp(self):
        self.run, self.jobs, self.expected = native_proof_fixture()
        self.preparation = {
            "number": 42, "base_sha": "d" * 40,
            "head_ref": "release/v1.2.4", "head_sha": "e" * 40,
        }
        repo = {"url": f"https://api.github.com/repos/{release.REPOSITORY}"}
        self.run.update(
            event="pull_request", head_branch=self.preparation["head_ref"],
            head_sha=self.preparation["head_sha"],
            pull_requests=[{
                "number": 42,
                "base": {"ref": "develop", "sha": self.preparation["base_sha"], "repo": repo},
                "head": {"ref": self.preparation["head_ref"], "sha": self.preparation["head_sha"], "repo": repo},
            }],
        )
        for job in self.jobs:
            job.update(head_sha=self.preparation["head_sha"], head_branch=self.preparation["head_ref"])

    def validate(self, run=None, jobs=None, **updates):
        return release.validate_native_qualification_proof(
            self.run if run is None else run, self.jobs if jobs is None else jobs,
            **{**self.expected, "preparation_pr": self.preparation, **updates},
        )

    def test_pr_proof_binds_head_and_actual_merge_candidate_not_develop_dispatch(self):
        self.assertEqual(self.validate()["source_sha"], self.expected["source_sha"])
        with self.assertRaisesRegex(release.ReleaseError, "NATIVE_PROOF_RUN_INVALID"):
            release.validate_native_qualification_proof(self.run, self.jobs, **self.expected)
        with self.assertRaisesRegex(release.ReleaseError, "NATIVE_PROOF_MARKER_INVALID"):
            self.validate(source_sha="f" * 40)
        with self.assertRaisesRegex(release.ReleaseError, "OPENCODE_RELEASE_TARGET_STALE"):
            self.validate(runtime_version="2.4.5", runtime_tag="v2.4.5")

    def test_wrong_pr_base_head_repo_and_failed_steps_reject(self):
        for field, value in (("number", 43), ("base_sha", "f" * 40),
                             ("head_sha", "f" * 40), ("head_ref", "release/other")):
            with self.subTest(field=field):
                with self.assertRaisesRegex(release.ReleaseError, "NATIVE_PROOF_RUN_INVALID"):
                    self.validate(preparation_pr={**self.preparation, field: value})
        with self.assertRaisesRegex(release.ReleaseError, "NATIVE_PROOF_RUN_INVALID"):
            self.validate(run={**self.run, "head_repository": {"full_name": "fork/repo"}})
        with self.assertRaisesRegex(release.ReleaseError, "NATIVE_PROOF_RUN_INVALID"):
            self.validate(run={**self.run, "conclusion": "cancelled"})
        bad = [dict(step) for step in self.jobs[0]["steps"]]
        bad[0]["conclusion"] = "skipped"
        with self.assertRaisesRegex(release.ReleaseError, "NATIVE_PROOF_STEP_INCOMPLETE"):
            self.validate(jobs=[{**self.jobs[0], "steps": bad}, *self.jobs[1:]])

    def test_discovery_waits_only_for_matching_pr_and_rechecks_latest_attempt(self):
        pending = {**self.run, "status": "in_progress", "conclusion": None}
        with (
            mock.patch.object(release, "_fetch_public_actions_pages", side_effect=[
                [], [pending], [self.run], self.jobs
            ]) as pages,
            mock.patch.object(release.time, "sleep") as sleep,
            mock.patch.object(release, "_public_canonical_commit", return_value=(
                self.expected["source_tree"], self.expected["workflow_blob"]
            )),
            mock.patch.object(release, "_request_public_actions_json", return_value=(
                self.run, None, f"https://api.github.com/repos/{release.REPOSITORY}/actions/runs/12345"
            )),
        ):
            proof = release.fetch_native_qualification_proof(
                **self.expected, preparation_pr=self.preparation
            )
        self.assertEqual(proof["attempt"], "2")
        self.assertEqual(sleep.call_count, 2)
        query = pages.call_args_list[0].args[1]
        self.assertEqual(query["event"], "pull_request")
        self.assertEqual(query["head_sha"], self.preparation["head_sha"])
        self.assertEqual(query["branch"], self.preparation["head_ref"])

    def test_missing_pending_or_ambiguous_proof_never_passes(self):
        pending = {**self.run, "status": "queued", "conclusion": None}
        with (
            mock.patch.object(release, "NATIVE_PR_PROOF_WAIT_ATTEMPTS", 2),
            mock.patch.object(release.time, "sleep"),
            mock.patch.object(release, "_fetch_public_actions_pages", return_value=[pending]),
        ):
            with self.assertRaisesRegex(release.ReleaseError, "NATIVE_PR_PROOF_NOT_READY"):
                release.fetch_native_qualification_proof(**self.expected, preparation_pr=self.preparation)
        with mock.patch.object(release, "_fetch_public_actions_pages", return_value=[self.run, dict(self.run)]):
            with self.assertRaisesRegex(release.ReleaseError, "NATIVE_PROOF_RUN_AMBIGUOUS"):
                release.fetch_native_qualification_proof(**self.expected, preparation_pr=self.preparation)

    def test_superseded_attempt_is_not_reused(self):
        with (
            mock.patch.object(release, "_fetch_public_actions_pages", side_effect=[[self.run], self.jobs]),
            mock.patch.object(release, "_public_canonical_commit", return_value=(
                self.expected["source_tree"], self.expected["workflow_blob"]
            )),
            mock.patch.object(release, "_request_public_actions_json", return_value=(
                {**self.run, "run_attempt": 3, "status": "in_progress"}, None,
                f"https://api.github.com/repos/{release.REPOSITORY}/actions/runs/12345",
            )),
        ):
            with self.assertRaisesRegex(release.ReleaseError, "NATIVE_PROOF_RUN_INVALID"):
                release.fetch_native_qualification_proof(**self.expected, preparation_pr=self.preparation)


class ReleasePreparationCompatibilityTests(unittest.TestCase):
    def invoke(
        self, *, version="v1.2.4", parents=None, foreign=False, stale=False,
        missing_master_version=False,
    ):
        base_sha, head_sha, merge_sha, master_sha = "a"*40, "b"*40, "c"*40, "d"*40
        identity = {"number": 42, "base_sha": base_sha,
                    "head_ref": "release/v1.2.4", "head_sha": head_sha}
        repo = {"full_name": release.REPOSITORY}
        event = {"repository": repo, "pull_request": {
            "number": 42, "state": "open", "merged_at": None,
            "base": {"ref": "develop", "sha": base_sha, "repo": repo},
            "head": {"ref": identity["head_ref"], "sha": head_sha,
                     "repo": {"full_name": "fork/repo"} if foreign else repo},
        }}
        env = {
            "GITHUB_REPOSITORY": release.REPOSITORY, "GITHUB_EVENT_NAME": "pull_request",
            "GITHUB_BASE_REF": "develop", "GITHUB_HEAD_REF": identity["head_ref"],
            "GITHUB_REF": "refs/pull/42/merge", "GITHUB_SHA": merge_sha,
        }
        def read_version(sha, path):
            if missing_master_version and sha == master_sha:
                release.reject("SOURCE_FILE_MISSING", path)
            if path != ".project-version":
                raise AssertionError(f"unexpected version source: {path}")
            return f"{'v1.2.3' if sha == master_sha else version}\n".encode()

        def fake_git(command, **_):
            stdout = merge_sha if command[1:] == ["rev-parse", "HEAD"] else " ".join(
                parents or (base_sha, head_sha)
            )
            return type("Result", (), {"stdout": stdout + "\n"})()

        with tempfile.TemporaryDirectory() as temp:
            event_path = Path(temp) / "event.json"
            event_path.write_text(json.dumps(event), encoding="utf-8")
            with (
                mock.patch.dict(os.environ, env, clear=True),
                mock.patch.object(release.subprocess, "run", side_effect=fake_git),
                mock.patch.object(release, "_assert_current_release_preparation_pr",
                    side_effect=release.ReleaseError("OPENCODE_PREPARATION_PR_STALE") if stale else None),
                mock.patch.object(release, "_public_canonical_ref_sha",
                    side_effect=lambda branch: master_sha if branch == "master" else base_sha),
                mock.patch.object(release, "git_bytes", side_effect=read_version),
                mock.patch.object(release, "git_tree_sha", return_value="e"*40),
                mock.patch.object(release, "verify_opencode_release_compatibility", return_value=(
                    {"version": "2.4.4"}, {"run_id": "12345", "attempt": "2"}
                )) as verify,
                redirect_stdout(io.StringIO()) as output,
            ):
                release.verify_opencode_preparation_pr_command(argparse.Namespace(event=str(event_path)))
            return output.getvalue(), verify, identity

    def test_pending_release_requires_exact_pr_proof(self):
        output, verify, identity = self.invoke()
        self.assertIn("OPENCODE_PREPARATION_COMPATIBILITY:", output)
        verify.assert_called_once_with("c"*40, "e"*40, "v1.2.4", preparation_pr=identity)

    def test_same_version_does_not_query_runtime_or_require_proof(self):
        output, verify, _ = self.invoke(version="v1.2.3")
        self.assertIn("OPENCODE_PREPARATION_COMPATIBILITY_NOT_REQUIRED", output)
        verify.assert_not_called()

    def test_missing_master_project_version_fails_closed(self):
        with mock.patch.object(
            release, "verify_opencode_release_compatibility"
        ) as verify:
            with self.assertRaisesRegex(
                release.ReleaseError, "SOURCE_FILE_MISSING"
            ):
                self.invoke(version="v0.15.0", missing_master_version=True)
        verify.assert_not_called()

    def test_foreign_stale_and_wrong_merge_candidates_fail_closed(self):
        for kwargs, reason in (
            ({"foreign": True}, "OPENCODE_PREPARATION_PR_INVALID"),
            ({"stale": True}, "OPENCODE_PREPARATION_PR_STALE"),
            ({"parents": ("f"*40, "b"*40)}, "OPENCODE_PREPARATION_PR_STALE"),
            ({"version": "v1.2.2"}, "RELEASE_VERSION_NOT_INCREASING"),
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaisesRegex(release.ReleaseError, reason):
                    self.invoke(**kwargs)


class IntegratedFastProofTests(unittest.TestCase):
    def setUp(self):
        self.sha = "a" * 40
        self.run, self.jobs = fast_workflow_run_fixture(self.sha)

    def fetch(
        self,
        *,
        runs=None,
        jobs=None,
        current=None,
        master_sha=None,
        selector=(54321, 3, 987654),
        workflow_metadata=None,
        metadata_error=None,
    ):
        run_id, attempt, workflow_id = selector
        selected_runs = [self.run] if runs is None else runs
        selected_jobs = self.jobs if jobs is None else jobs
        current_run = self.run if current is None else current
        requested = []
        self.last_requested = requested
        metadata_route = (
            f"/repos/{release.REPOSITORY}/actions/workflows/fast.yml"
        )
        metadata_requests = []

        def fetch_pages(route, query, result_key, purpose, *, opener=None):
            requested.append((route, query, result_key, purpose))
            if route == f"/repos/{release.REPOSITORY}/actions/runs":
                return selected_runs
            if route.endswith(f"/attempts/{attempt}/jobs"):
                return selected_jobs
            raise AssertionError(f"unexpected Actions API route: {route}")

        def request_public_json(url, purpose, *, opener=None):
            if urllib.parse.urlparse(url).path == metadata_route:
                metadata_requests.append((url, purpose))
                if metadata_error is not None:
                    raise metadata_error
                payload = workflow_metadata
                if payload is None:
                    payload = {
                        "id": self.run["workflow_id"],
                        "path": release.FAST_WORKFLOW_PATH,
                    }
                return payload, None, url
            return (
                current_run,
                None,
                f"https://api.github.com/repos/{release.REPOSITORY}/actions/runs/{run_id}",
            )

        with (
            mock.patch.object(
                release, "_fetch_public_actions_pages", side_effect=fetch_pages
            ),
            mock.patch.object(
                release,
                "_request_public_actions_json",
                side_effect=request_public_json,
            ),
            mock.patch.object(
                release,
                "_public_canonical_ref_sha",
                return_value=master_sha or self.sha,
            ),
        ):
            result = release.fetch_fast_push_qualification_proof(
                self.sha, run_id, attempt, workflow_id
            )
        self.assertEqual(
            urllib.parse.urlparse(metadata_requests[0][0]).path,
            metadata_route,
        )
        return result, requested

    def test_exact_canonical_fast_push_and_windows_aggregate_pass(self):
        proof, requested = self.fetch()
        self.assertEqual(
            proof,
            {
                "run_id": "54321",
                "attempt": "3",
                "workflow_id": "987654",
                "source_sha": self.sha,
            },
        )
        self.assertEqual(requested[0][0], f"/repos/{release.REPOSITORY}/actions/runs")
        self.assertEqual(
            requested[0][1],
            {"branch": "master", "event": "push", "head_sha": self.sha},
        )
        self.assertEqual(requested[1][2], "jobs")

    def test_event_id_and_metadata_shape_fail_closed_before_run_discovery(self):
        cases = (
            (
                {"id": 7, "path": release.FAST_WORKFLOW_PATH},
                "FAST_PROOF_EVENT_INVALID",
            ),
            (
                {"id": 987654, "path": ".github/workflows/other.yml"},
                "FAST_WORKFLOW_METADATA_INVALID",
            ),
            ({}, "FAST_WORKFLOW_METADATA_INVALID"),
            (
                {"id": "987654", "path": release.FAST_WORKFLOW_PATH},
                "FAST_WORKFLOW_METADATA_INVALID",
            ),
            (
                {"id": True, "path": release.FAST_WORKFLOW_PATH},
                "FAST_WORKFLOW_METADATA_INVALID",
            ),
            (
                {"id": 987654.0, "path": release.FAST_WORKFLOW_PATH},
                "FAST_WORKFLOW_METADATA_INVALID",
            ),
            (
                {"id": 0, "path": release.FAST_WORKFLOW_PATH},
                "FAST_WORKFLOW_METADATA_INVALID",
            ),
        )
        for metadata, reason in cases:
            with self.subTest(metadata=metadata):
                with self.assertRaisesRegex(release.ReleaseError, reason):
                    self.fetch(workflow_metadata=metadata)
                self.assertEqual(self.last_requested, [])

        with self.assertRaisesRegex(
            release.ReleaseError, "NATIVE_PROOF_API_UNAVAILABLE"
        ):
            self.fetch(
                metadata_error=release.ReleaseError(
                    "NATIVE_PROOF_API_UNAVAILABLE"
                )
            )

    def test_wrong_failed_ambiguous_stale_and_superseded_proofs_reject(self):
        cases = (
            ([{**self.run, "path": ".github/workflows/other.yml"}], "FAST_PROOF_RUN_INVALID"),
            ([{**self.run, "workflow_id": 7}], "FAST_PROOF_RUN_INVALID"),
            ([{**self.run, "head_branch": "develop"}], "FAST_PROOF_RUN_INVALID"),
            ([{**self.run, "head_sha": "b" * 40}], "FAST_PROOF_RUN_INVALID"),
            ([{**self.run, "repository": {"full_name": "fork/repo"}}], "FAST_PROOF_RUN_INVALID"),
            ([{**self.run, "head_repository": {"full_name": "fork/repo"}}], "FAST_PROOF_RUN_INVALID"),
            ([{**self.run, "run_attempt": 4}], "FAST_PROOF_RUN_INVALID"),
            ([{**self.run, "status": "completed", "conclusion": "failure"}], "FAST_PROOF_RUN_INVALID"),
            ([self.run, dict(self.run)], "FAST_PROOF_RUN_AMBIGUOUS"),
        )
        for runs, reason in cases:
            with self.subTest(reason=reason, runs=runs):
                with self.assertRaisesRegex(release.ReleaseError, reason):
                    self.fetch(runs=runs)

        with self.assertRaisesRegex(release.ProofNotReady, "FAST_PROOF_NOT_READY"):
            self.fetch(
                runs=[{**self.run, "status": "in_progress", "conclusion": None}]
            )
        with self.assertRaisesRegex(release.ProofNotReady, "FAST_PROOF_NOT_READY"):
            self.fetch(runs=[])
        with self.assertRaisesRegex(release.ReleaseError, "FAST_PROOF_RUN_INVALID"):
            self.fetch(current={**self.run, "run_attempt": 4})
        with self.assertRaisesRegex(release.ReleaseError, "STALE_MASTER_SHA"):
            self.fetch(master_sha="c" * 40)

    def test_wrong_or_duplicate_windows_job_never_passes(self):
        wrong = {**self.jobs[0], "conclusion": "failure"}
        for jobs in ([], [wrong], [self.jobs[0], dict(self.jobs[0])]):
            with self.subTest(jobs=jobs):
                with self.assertRaisesRegex(
                    release.ReleaseError, "FAST_PROOF_JOB_INVALID"
                ):
                    self.fetch(jobs=jobs)

    def test_fast_completion_event_binds_path_id_repository_head_and_attempt(self):
        event = fast_push_event_fixture(self.sha)
        self.assertEqual(
            release.fast_push_event_identity(event, release.REPOSITORY),
            {
                "run_id": 54321,
                "attempt": 3,
                "workflow_id": 987654,
                "source_sha": self.sha,
            },
        )
        for updates in (
            {"path": ".github/workflows/other.yml"},
            {"name": "FAST / Windows"},
            {"workflow_id": 0},
            {"head_sha": "invalid"},
            {"event": "pull_request"},
            {"conclusion": "failure"},
            {"repository": {"full_name": "fork/repo"}},
            {"head_repository": {"full_name": "fork/repo"}},
        ):
            bad_event = fast_push_event_fixture(self.sha)
            bad_event["workflow_run"].update(updates)
            with self.subTest(updates=updates):
                with self.assertRaisesRegex(
                    release.ReleaseError, "FAST_PROOF_EVENT_INVALID"
                ):
                    release.fast_push_event_identity(bad_event, release.REPOSITORY)


class CanonicalFastWorkflowMetadataTests(unittest.TestCase):
    def setUp(self):
        self.route = (
            f"/repos/{release.REPOSITORY}/actions/workflows/fast.yml"
        )
        self.url = f"https://api.github.com{self.route}"

    def response_opener(self, payload):
        def open_url(request, timeout):
            self.assertEqual(request.full_url, self.url)
            self.assertEqual(timeout, 30)
            return FakeUrlResponse(payload, self.url)

        return open_url

    def test_positive_integer_id_and_exact_path_are_required(self):
        self.assertEqual(
            release._canonical_fast_workflow_id(
                opener=self.response_opener(
                    {"id": 987654, "path": release.FAST_WORKFLOW_PATH}
                )
            ),
            987654,
        )
        for payload in (
            {},
            {"id": "987654", "path": release.FAST_WORKFLOW_PATH},
            {"id": True, "path": release.FAST_WORKFLOW_PATH},
            {"id": 987654.0, "path": release.FAST_WORKFLOW_PATH},
            {"id": 0, "path": release.FAST_WORKFLOW_PATH},
            {"id": -1, "path": release.FAST_WORKFLOW_PATH},
            {"id": 987654, "path": ".github/workflows/other.yml"},
            ["not", "an", "object"],
        ):
            with self.subTest(payload=payload):
                with self.assertRaisesRegex(
                    release.ReleaseError, "FAST_WORKFLOW_METADATA_INVALID"
                ):
                    release._canonical_fast_workflow_id(
                        opener=self.response_opener(payload)
                    )

    def test_duplicate_metadata_keys_and_unavailable_endpoint_fail_closed(self):
        duplicate = FakeUrlResponse({}, self.url)
        duplicate.payload = (
            b'{"id":987654,"id":7,"path":".github/workflows/fast.yml"}'
        )
        with self.assertRaisesRegex(
            release.ReleaseError, "NATIVE_PROOF_API_INVALID"
        ):
            release._canonical_fast_workflow_id(
                opener=lambda request, timeout: duplicate
            )

        def unavailable(request, timeout):
            raise urllib.error.HTTPError(
                self.url, 503, "Unavailable", None, None
            )

        with self.assertRaisesRegex(
            release.ReleaseError, "NATIVE_PROOF_API_UNAVAILABLE"
        ):
            release._canonical_fast_workflow_id(opener=unavailable)


class NativeQualificationProofTests(unittest.TestCase):
    def setUp(self):
        self.run, self.jobs, self.expected = native_proof_fixture()

    def validate(self, run=None, jobs=None, **updates):
        expected = {**self.expected, **updates}
        return release.validate_native_qualification_proof(
            self.run if run is None else run,
            self.jobs if jobs is None else jobs,
            **expected,
        )

    def test_exact_canonical_develop_run_tree_workflow_runtime_and_attempt_pass(self):
        result = self.validate()
        self.assertEqual(result["run_id"], "12345")
        self.assertEqual(result["attempt"], "2")
        self.assertEqual(result["source_tree"], self.expected["source_tree"])
        self.assertEqual(result["runtime_version"], "2.4.4")

    def test_master_target_topic_proof_binds_exact_pr_and_head_branch(self):
        branch = "release/v1.2.4"
        head_sha = "d" * 40
        run, jobs, expected = native_proof_fixture(
            event="pull_request", branch=branch
        )
        repo = {"url": f"https://api.github.com/repos/{release.REPOSITORY}"}
        run.update(
            head_sha=head_sha,
            pull_requests=[{
                "number": 42,
                "base": {"ref": "master", "sha": "e" * 40, "repo": repo},
                "head": {"ref": branch, "sha": head_sha, "repo": repo},
            }],
        )
        for job in jobs:
            job.update(head_sha=head_sha)
        promotion_pr = {
            "number": 42,
            "base_sha": "e" * 40,
            "head_ref": branch,
            "head_sha": head_sha,
        }
        proof = release.validate_native_qualification_proof(
            run, jobs, **expected, promotion_pr=promotion_pr
        )
        self.assertEqual(proof["source_sha"], expected["source_sha"])

        wrong_association = {
            **run,
            "pull_requests": [{
                **run["pull_requests"][0],
                "head": {**run["pull_requests"][0]["head"], "ref": "develop"},
            }],
        }
        with self.assertRaisesRegex(
            release.ReleaseError, "NATIVE_PROOF_RUN_INVALID"
        ):
            release.validate_native_qualification_proof(
                wrong_association, jobs, **expected, promotion_pr=promotion_pr
            )

        # Discovery must preserve the promotion PR context and re-read the
        # current attempt, just as it does for a release preparation PR.
        route = f"https://api.github.com/repos/{release.REPOSITORY}/actions/runs/{run['id']}"
        for label, current in (
            ("exact", run),
            ("superseded", {**run, "run_attempt": 3, "status": "in_progress", "conclusion": None}),
            ("wrong_association", wrong_association),
        ):
            with (
                self.subTest(current=label),
                mock.patch.object(release, "_fetch_public_actions_pages",
                                  side_effect=[[run], jobs]) as pages,
                mock.patch.object(release, "_public_canonical_commit", return_value=(
                    expected["source_tree"], expected["workflow_blob"]
                )),
                mock.patch.object(release, "_request_public_actions_json",
                                  return_value=(current, None, route)) as latest,
            ):
                if label == "exact":
                    discovered = release.fetch_native_qualification_proof(
                        **expected, promotion_pr=promotion_pr
                    )
                    self.assertEqual(discovered, proof)
                else:
                    with self.assertRaisesRegex(release.ReleaseError, "NATIVE_PROOF_RUN_INVALID"):
                        release.fetch_native_qualification_proof(**expected, promotion_pr=promotion_pr)
                latest.assert_called_once()
                self.assertEqual(latest.call_args.args[0], route)
                self.assertEqual(pages.call_args_list[0].args[1], {
                    "branch": branch, "event": "pull_request", "head_sha": head_sha,
                })

    def test_completed_dispatch_remains_valid_when_promotion_is_associated_later(self):
        before = self.validate()
        associated = {
            **self.run,
            "pull_requests": [promotion_association(self.expected["source_sha"])],
        }
        self.assertEqual(self.validate(run=associated), before)
        for changes in (
            {"event": "pull_request"},
            {"head_sha": "d" * 40},
            {"head_repository": {"full_name": "fork/repo"}},
        ):
            with self.subTest(changes=changes):
                with self.assertRaisesRegex(release.ReleaseError, "NATIVE_PROOF_RUN_INVALID"):
                    self.validate(run={**associated, **changes})

    def test_rejects_wrong_or_failed_run_identity_and_source(self):
        for field, value in (
            ("workflow_id", 7),
            ("path", ".github/workflows/other.yml"),
            ("event", "pull_request"),
            ("head_branch", "master"),
            ("head_sha", "d" * 40),
            ("status", "in_progress"),
            ("conclusion", "failure"),
            ("repository", {"full_name": "fork/repo"}),
            ("head_repository", {"full_name": "fork/repo"}),
            ("referenced_workflows", [{"path": "unreviewed.yml"}]),
        ):
            with self.subTest(field=field):
                run = {**self.run, field: value}
                with self.assertRaisesRegex(release.ReleaseError, "NATIVE_PROOF_RUN_INVALID"):
                    self.validate(run=run)

    def test_runtime_source_tree_workflow_blob_run_and_attempt_are_bound(self):
        with self.assertRaisesRegex(release.ReleaseError, "NATIVE_PROOF_RUN_INVALID"):
            self.validate(source_sha="d" * 40)
        for expected in (
            {"source_tree": "e" * 40},
            {"workflow_blob": "f" * 40},
        ):
            with self.subTest(expected=expected):
                with self.assertRaisesRegex(release.ReleaseError, "NATIVE_PROOF_MARKER_INVALID"):
                    self.validate(**expected)
        with self.assertRaisesRegex(
            release.ReleaseError, "OPENCODE_RELEASE_TARGET_STALE"
        ):
            self.validate(runtime_version="2.4.5", runtime_tag="v2.4.5")
        with self.assertRaisesRegex(release.ReleaseError, "NATIVE_PROOF_RUN_INVALID"):
            release.validate_native_qualification_proof(
                self.run, self.jobs, **self.expected, run_id=999
            )
        with self.assertRaisesRegex(release.ReleaseError, "NATIVE_PROOF_RUN_INVALID"):
            release.validate_native_qualification_proof(
                self.run, self.jobs, **self.expected, attempt=3
            )

    def test_native_lanes_require_complete_matching_attempt_and_source(self):
        self.validate(jobs=list(reversed(self.jobs)))
        for jobs in (self.jobs[:-1], [*self.jobs[:-1], self.jobs[0]]):
            with self.assertRaisesRegex(release.ReleaseError, "NATIVE_PROOF_JOB_INVALID"):
                self.validate(jobs=jobs)
        for change in ({"run_attempt": 99}, {"head_sha": "9" * 40}, {"conclusion": "failure"}):
            with self.subTest(change=change), self.assertRaisesRegex(release.ReleaseError, "NATIVE_PROOF_JOB_INVALID"):
                self.validate(jobs=[*self.jobs[:-1], {**self.jobs[-1], **change}])

    def test_missing_ambiguous_failed_or_skipped_required_steps_do_not_pass(self):
        job = self.jobs[0]
        missing_job = {**job, "steps": job["steps"][:-2]}
        with self.assertRaisesRegex(release.ReleaseError, "NATIVE_PROOF_STEP_MISSING"):
            self.validate(jobs=[missing_job, *self.jobs[1:]])

        failed_steps = [dict(step) for step in job["steps"]]
        failed_steps[0]["conclusion"] = "skipped"
        with self.assertRaisesRegex(release.ReleaseError, "NATIVE_PROOF_STEP_INCOMPLETE"):
            self.validate(jobs=[{**job, "steps": failed_steps}, *self.jobs[1:]])

        duplicate_steps = [*job["steps"], dict(job["steps"][0])]
        with self.assertRaisesRegex(release.ReleaseError, "NATIVE_PROOF_STEP_MISSING"):
            self.validate(jobs=[{**job, "steps": duplicate_steps}, *self.jobs[1:]])

        with self.assertRaisesRegex(release.ReleaseError, "NATIVE_PROOF_JOB_INVALID"):
            self.validate(jobs=[job, dict(job)])

    def test_public_run_discovery_is_anonymous_canonical_and_binds_source_content(self):
        run, jobs, expected = native_proof_fixture()
        responses = {
            "workflow_runs": {"total_count": 1, "workflow_runs": [run]},
            "commit": {"sha": expected["source_sha"], "tree": {"sha": expected["source_tree"]}},
            "workflow": {"type": "file", "sha": expected["workflow_blob"]},
            "jobs": {"total_count": len(jobs), "jobs": jobs},
        }
        requests = []

        def fake_open(request, timeout):
            self.assertEqual(timeout, 30)
            self.assertEqual(request.get_method(), "GET")
            self.assertFalse(any(key.casefold() == "authorization" for key, _ in request.header_items()))
            parsed = urllib.parse.urlparse(request.full_url)
            query = urllib.parse.parse_qs(parsed.query)
            requests.append((parsed.path, query))
            if parsed.path.endswith("/actions/workflows/413329232/runs"):
                key = "workflow_runs"
            elif parsed.path.endswith(f"/git/commits/{expected['source_sha']}"):
                key = "commit"
            elif parsed.path.endswith("/contents/.github/workflows/native-permission-api.yml"):
                key = "workflow"
            elif parsed.path.endswith("/attempts/2/jobs"):
                key = "jobs"
            else:
                raise AssertionError(f"unexpected anonymous API route: {parsed.path}")
            return FakeResponse(responses[key])

        proof = release.fetch_native_qualification_proof(
            expected["source_sha"],
            expected["source_tree"],
            expected["workflow_blob"],
            expected["runtime_version"],
            expected["runtime_tag"],
            expected["runtime_npm_integrity"],
            opener=fake_open,
        )
        self.assertEqual(proof["run_id"], "12345")
        run_query = next(query for path, query in requests if path.endswith("/actions/workflows/413329232/runs"))
        self.assertEqual(run_query["event"], ["workflow_dispatch"])
        self.assertEqual(run_query["branch"], ["develop"])
        self.assertEqual(run_query["head_sha"], [expected["source_sha"]])

    def test_ambiguous_runs_and_remote_source_drift_fail_closed(self):
        run, _, expected = native_proof_fixture()
        with mock.patch.object(
            release,
            "_fetch_public_actions_pages",
            return_value=[run, dict(run)],
        ):
            with self.assertRaisesRegex(release.ReleaseError, "NATIVE_PROOF_RUN_AMBIGUOUS"):
                release.fetch_native_qualification_proof(**expected)
        with mock.patch.object(
            release, "_fetch_public_actions_pages", return_value=[]
        ):
            with self.assertRaisesRegex(release.ReleaseError, "NATIVE_PROOF_RUN_AMBIGUOUS"):
                release.fetch_native_qualification_proof(**expected)
        with (
            mock.patch.object(
                release, "_fetch_public_actions_pages", return_value=[run]
            ) as fetch_pages,
            mock.patch.object(
                release,
                "_public_canonical_commit",
                return_value=("f" * 40, expected["workflow_blob"]),
            ),
        ):
            with self.assertRaisesRegex(
                release.ReleaseError, "NATIVE_PROOF_SOURCE_MISMATCH"
            ):
                release.fetch_native_qualification_proof(**expected)
            self.assertEqual(fetch_pages.call_count, 1)

    def test_canonical_promotion_refs_use_anonymous_exact_public_routes(self):
        requested = []

        def fake_open(request, timeout):
            self.assertEqual(timeout, 30)
            self.assertEqual(request.get_method(), "GET")
            self.assertFalse(
                any(key.casefold() == "authorization" for key, _ in request.header_items())
            )
            requested.append(request.full_url)
            return FakeUrlResponse(
                {
                    "ref": "refs/heads/develop",
                    "object": {"sha": "a" * 40, "type": "commit"},
                },
                request.full_url,
            )

        self.assertEqual(
            release._public_canonical_ref_sha("develop", opener=fake_open),
            "a" * 40,
        )
        self.assertEqual(
            requested,
            [
                "https://api.github.com/repos/Edulynch/OpenCode-OlympusAgents/"
                "git/ref/heads/develop"
            ],
        )
        with self.assertRaisesRegex(
            release.ReleaseError, "NATIVE_PROOF_SOURCE_INVALID"
        ):
            release._public_canonical_ref_sha(
                "master",
                opener=lambda request, timeout: FakeUrlResponse(
                    {
                        "ref": "refs/heads/develop",
                        "object": {"sha": "b" * 40},
                    },
                    request.full_url,
                ),
            )

    def test_compatibility_requires_current_badges_and_matching_candidate_version(self):
        selected = release.resolve_opencode_runtime(
            opencode_release("v2.4.4"), npm_opencode_manifest("2.4.4")
        )
        badge = (
            f"[![OpenCode {selected['tag']}]"
            f"(https://img.shields.io/badge/OpenCode-{selected['tag']}-2563eb?style=flat-square)]"
            f"(https://github.com/anomalyco/opencode/releases/tag/{selected['tag']})"
        )
        source = "a" * 40
        tree = "b" * 40
        proof = {
            "run_id": "12345",
            "attempt": "2",
            "source_sha": source,
            "source_tree": tree,
            "workflow_blob": "c" * 40,
            "runtime_version": "2.4.4",
        }
        contents = {
            "README.md": badge,
            "README.ES.md": badge,
            ".project-version": "v1.2.3\n",
        }
        with (
            mock.patch.object(release, "fetch_opencode_runtime", return_value=selected),
            mock.patch.object(release, "git_bytes", side_effect=lambda _sha, path: contents[path].encode()),
            mock.patch.object(release, "git_blob_sha", return_value="c" * 40),
            mock.patch.object(release, "fetch_native_qualification_proof", return_value=proof) as fetch_proof,
        ):
            resolved, verified = release.verify_opencode_release_compatibility(
                source, tree, "v1.2.3"
            )
        self.assertEqual(resolved["version"], "2.4.4")
        self.assertEqual(verified, proof)
        fetch_proof.assert_called_once_with(
            source, tree, "c" * 40, "2.4.4", "v2.4.4",
            npm_opencode_manifest("2.4.4")["dist"]["integrity"], opener=None,
        )

        contents["README.ES.md"] = "[![OpenCode v2.4.3](stale)](stale)"
        with (
            mock.patch.object(release, "fetch_opencode_runtime", return_value=selected),
            mock.patch.object(release, "git_bytes", side_effect=lambda _sha, path: contents[path].encode()),
            mock.patch.object(release, "fetch_native_qualification_proof") as fetch_proof,
        ):
            with self.assertRaisesRegex(release.ReleaseError, "OPENCODE_README_RUNTIME_MISMATCH"):
                release.verify_opencode_release_compatibility(source, tree, "v1.2.3")
            fetch_proof.assert_not_called()

    def test_stable_runtime_drift_during_proof_rejects_without_repeating_native_campaign(self):
        source = "a" * 40
        tree = "b" * 40
        workflow_blob = "c" * 40
        badge = (
            "[![OpenCode v2.4.4]"
            "(https://img.shields.io/badge/OpenCode-v2.4.4-2563eb?style=flat-square)]"
            "(https://github.com/anomalyco/opencode/releases/tag/v2.4.4)"
        )
        contents = {
            "README.md": badge,
            "README.ES.md": badge,
            ".project-version": "v1.2.3\n",
        }
        first = release.resolve_opencode_runtime(
            opencode_release("v2.4.4"), npm_opencode_manifest("2.4.4")
        )
        changed_manifest = npm_opencode_manifest("2.4.4")
        changed_manifest["dist"]["integrity"] = "sha512-" + base64.b64encode(
            b"y" * 64
        ).decode("ascii")
        changed = release.resolve_opencode_runtime(
            opencode_release("v2.4.4"), changed_manifest
        )
        proof = {
            "run_id": "12345",
            "attempt": "2",
            "source_sha": source,
            "source_tree": tree,
            "workflow_blob": workflow_blob,
            "runtime_version": "2.4.4",
        }
        with (
            mock.patch.object(
                release,
                "fetch_opencode_runtime",
                side_effect=[first, changed],
            ) as runtime,
            mock.patch.object(
                release, "git_bytes", side_effect=lambda _sha, path: contents[path].encode()
            ),
            mock.patch.object(release, "git_blob_sha", return_value=workflow_blob),
            mock.patch.object(
                release, "fetch_native_qualification_proof", return_value=proof
            ) as fetch_proof,
        ):
            with self.assertRaisesRegex(
                release.ReleaseError, "OPENCODE_RELEASE_TARGET_STALE"
            ):
                release.verify_opencode_release_compatibility(
                    source, tree, "v1.2.3"
                )
        self.assertEqual(runtime.call_count, 2)
        fetch_proof.assert_called_once_with(
            source, tree, workflow_blob, "2.4.4", "v2.4.4",
            npm_opencode_manifest("2.4.4")["dist"]["integrity"], opener=None
        )


class PromotionSourceTests(unittest.TestCase):
    def test_exact_same_repository_develop_merge_is_accepted(self):
        event, sha, before, head_sha, pr = promotion_fixture()
        accepted = release.validate_promotion(
            event, release.REPOSITORY, sha, [before, head_sha], [pr], sha
        )
        self.assertEqual(accepted["number"], 12)

    def test_canonical_source_ref_is_read_from_its_exact_public_branch_route(self):
        branch = "topic/change#42"
        route = (
            f"/repos/{release.REPOSITORY}/git/ref/heads/"
            "topic/change%2342"
        )
        url = f"https://api.github.com{route}"

        def fake_open(request, timeout):
            self.assertEqual(request.full_url, url)
            self.assertEqual(request.get_method(), "GET")
            return FakeUrlResponse(
                {
                    "ref": f"refs/heads/{branch}",
                    "object": {"type": "commit", "sha": "a" * 40},
                },
                url,
            )

        self.assertEqual(
            release._public_canonical_ref_sha(branch, opener=fake_open),
            "a" * 40,
        )

    def test_master_accepts_valid_same_repository_nonmaster_source_refs(self):
        for head_ref in (
            "develop",
            "feature/change",
            "fix/regression",
            "release/v1.2.3",
            "develop/topic",
            "bugfix/change",
            "Develop",
        ):
            with self.subTest(head_ref=head_ref):
                _, sha, before, head_sha, pr = promotion_fixture(head_ref)
                accepted = release.validate_master_promotion(
                    release.REPOSITORY, sha, [before, head_sha], [pr], sha
                )
                self.assertEqual(accepted["head"]["ref"], head_ref)

    def test_master_rejects_invalid_or_self_source_refs(self):
        for head_ref in (
            "master",
            "",
            None,
            "@",
            "feature/",
            "fix/ ",
            "release//candidate",
            "bad..name",
            ".hidden",
            "topic.lock",
        ):
            with self.subTest(head_ref=head_ref):
                _, sha, before, head_sha, pr = promotion_fixture(head_ref)
                assert_reason(
                    self,
                    "PROMOTION_SOURCE_INVALID",
                    lambda: release.validate_master_promotion(
                        release.REPOSITORY, sha, [before, head_sha], [pr], sha
                    ),
                )

    def test_rejects_wrong_repository_ref_and_push_flags(self):
        event, sha, before, head_sha, pr = promotion_fixture()
        assert_reason(
            self,
            "REPOSITORY_MISMATCH",
            lambda: release.validate_promotion(event, "attacker/fork", sha, [before, head_sha], [pr], sha),
        )
        wrong_ref = {**event, "ref": "refs/heads/develop"}
        assert_reason(
            self,
            "PUSH_REF_INVALID",
            lambda: release.validate_promotion(wrong_ref, release.REPOSITORY, sha, [before, head_sha], [pr], sha),
        )
        forced = {**event, "forced": True}
        assert_reason(
            self,
            "PUSH_NOT_FAST_FORWARD",
            lambda: release.validate_promotion(forced, release.REPOSITORY, sha, [before, head_sha], [pr], sha),
        )
        deleted = {**event, "deleted": True}
        assert_reason(
            self,
            "PUSH_NOT_FAST_FORWARD",
            lambda: release.validate_promotion(deleted, release.REPOSITORY, sha, [before, head_sha], [pr], sha),
        )
        created = {**event, "created": True}
        assert_reason(
            self,
            "PUSH_CREATED_REF",
            lambda: release.validate_promotion(created, release.REPOSITORY, sha, [before, head_sha], [pr], sha),
        )
        wrong_after = {**event, "after": "d" * 40}
        assert_reason(
            self,
            "PUSH_SHA_MISMATCH",
            lambda: release.validate_promotion(wrong_after, release.REPOSITORY, sha, [before, head_sha], [pr], sha),
        )

    def test_rejects_fork_source_wrong_pr_sha_and_parent_order(self):
        event, sha, before, head_sha, pr = promotion_fixture()
        fork_pr = {**pr, "head": {**pr["head"], "repo": {"full_name": "other/fork"}}}
        assert_reason(
            self,
            "PROMOTION_SOURCE_INVALID",
            lambda: release.validate_promotion(event, release.REPOSITORY, sha, [before, head_sha], [fork_pr], sha),
        )
        wrong_pr = {**pr, "merge_commit_sha": "d" * 40}
        assert_reason(
            self,
            "PROMOTION_PR_AMBIGUOUS",
            lambda: release.validate_promotion(event, release.REPOSITORY, sha, [before, head_sha], [wrong_pr], sha),
        )
        assert_reason(
            self,
            "MERGE_PARENTS_INVALID",
            lambda: release.validate_promotion(event, release.REPOSITORY, sha, [head_sha, before], [pr], sha),
        )
        assert_reason(
            self,
            "STALE_MASTER_SHA",
            lambda: release.validate_promotion(event, release.REPOSITORY, sha, [before, head_sha], [pr], "e" * 40),
        )

    def test_rejects_ambiguous_exact_merge_prs(self):
        event, sha, before, head_sha, pr = promotion_fixture()
        assert_reason(
            self,
            "PROMOTION_PR_AMBIGUOUS",
            lambda: release.validate_promotion(event, release.REPOSITORY, sha, [before, head_sha], [pr, pr], sha),
        )


class ReleaseAdmissionPolicyTests(unittest.TestCase):
    def setUp(self):
        _, self.merge_sha, self.before, self.head_sha, self.pr = promotion_fixture("develop")
        self.merged_at = release._parse_release_timestamp(
            self.pr["merged_at"], "merged_at"
        )
        self.author_id = 101

    def test_active_master_rules_require_merge_only_approval_and_existing_statuses(self):
        rules = master_release_rules_fixture(
            approvals=2,
            contexts=("FAST / Windows", "Promotion source", "Optional evidence"),
        )
        self.assertEqual(release._required_master_release_approvals(rules), 2)
        self.assertEqual(
            release._required_master_release_approvals(
                master_release_rules_fixture(approvals=0, extra_approval=True)
            ),
            0,
        )
        cases = (
            ([], "MASTER_RELEASE_RULES_INVALID"),
            (master_release_rules_fixture(approvals=True), "MASTER_RELEASE_APPROVAL_POLICY_INVALID"),
            (master_release_rules_fixture(approvals=11), "MASTER_RELEASE_APPROVAL_POLICY_INVALID"),
            (master_release_rules_fixture(extra_approval="true"), "MASTER_RELEASE_RULES_INVALID"),
            (master_release_rules_fixture(extra_approval=True), "MASTER_RELEASE_POLICY_UNSUPPORTED"),
            (master_release_rules_fixture(merge_methods=("merge", "squash")), "MASTER_RELEASE_APPROVAL_POLICY_INVALID"),
            (master_release_rules_fixture(contexts=("FAST / Windows",)), "MASTER_RELEASE_STATUS_POLICY_INVALID"),
            (master_release_rules_fixture()[:1], "MASTER_RELEASE_STATUS_POLICY_INVALID"),
            (master_release_rules_fixture()[1:], "MASTER_RELEASE_APPROVAL_POLICY_INVALID"),
        )
        for invalid_rules, reason in cases:
            with self.subTest(invalid_rules=invalid_rules):
                assert_reason(
                    self,
                    reason,
                    lambda: release._required_master_release_approvals(invalid_rules),
                )

    def test_effective_approvals_are_human_nonauthor_exact_head_and_premerge(self):
        valid = release_review_fixture(commit_id=self.head_sha)
        self.assertEqual(
            release._require_effective_release_approvals(
                [valid], self.author_id, self.head_sha, self.merged_at, 1
            ),
            1,
        )
        invalid_reviews = (
            [],
            [release_review_fixture(state="DISMISSED", commit_id=self.head_sha)],
            [
                release_review_fixture(
                    commit_id=self.head_sha,
                    submitted_at="2026-01-01T00:00:01Z",
                )
            ],
            [release_review_fixture(commit_id="d" * 40)],
            [
                release_review_fixture(
                    commit_id=self.head_sha,
                    user_type="Bot",
                    login="review-bot[bot]",
                )
            ],
            [
                release_review_fixture(
                    commit_id=self.head_sha,
                    reviewer_id=self.author_id,
                    login="release-author",
                )
            ],
            [
                release_review_fixture(
                    1,
                    commit_id=self.head_sha,
                    submitted_at="2025-12-31T23:58:00Z",
                ),
                release_review_fixture(
                    2,
                    commit_id=self.head_sha,
                    state="DISMISSED",
                    submitted_at="2025-12-31T23:59:00Z",
                ),
            ],
        )
        for reviews in invalid_reviews:
            with self.subTest(reviews=reviews):
                assert_reason(
                    self,
                    "RELEASE_APPROVALS_INSUFFICIENT",
                    lambda: release._require_effective_release_approvals(
                        reviews, self.author_id, self.head_sha, self.merged_at, 1
                    ),
                )

    def test_duplicate_reviewer_cannot_satisfy_multiple_required_approvals(self):
        reviews = [
            release_review_fixture(1, commit_id=self.head_sha),
            release_review_fixture(
                2,
                commit_id=self.head_sha,
                submitted_at="2025-12-31T23:59:30Z",
            ),
        ]
        assert_reason(
            self,
            "RELEASE_APPROVALS_INSUFFICIENT",
            lambda: release._require_effective_release_approvals(
                reviews, self.author_id, self.head_sha, self.merged_at, 2
            ),
        )
        reviews.append(
            release_review_fixture(
                3,
                reviewer_id=303,
                commit_id=self.head_sha,
                submitted_at="2025-12-31T23:59:45Z",
            )
        )
        self.assertEqual(
            release._require_effective_release_approvals(
                reviews, self.author_id, self.head_sha, self.merged_at, 2
            ),
            2,
        )

    def test_release_admission_uses_exact_public_pr_rules_and_review_routes(self):
        calls = []
        detail = release_pr_detail_fixture(self.pr)

        def fake_open(request, timeout):
            parsed = urllib.parse.urlparse(request.full_url)
            query = urllib.parse.parse_qs(parsed.query)
            calls.append((parsed.path, query, request.headers))
            if parsed.path == f"/repos/{release.REPOSITORY}/rules/branches/master":
                payload = master_release_rules_fixture()
            elif parsed.path == f"/repos/{release.REPOSITORY}/pulls/12":
                payload = detail
            elif parsed.path == f"/repos/{release.REPOSITORY}/pulls/12/reviews":
                self.assertEqual(query, {"per_page": ["100"], "page": ["1"]})
                payload = [release_review_fixture(commit_id=self.head_sha)]
            else:
                raise AssertionError(f"unexpected public route: {request.full_url}")
            return FakeUrlResponse(payload, request.full_url)

        release._verify_release_admission(
            self.pr, self.merge_sha, [self.before, self.head_sha], opener=fake_open
        )
        self.assertEqual(
            [path for path, _, _ in calls],
            [
                f"/repos/{release.REPOSITORY}/rules/branches/master",
                f"/repos/{release.REPOSITORY}/pulls/12",
                f"/repos/{release.REPOSITORY}/pulls/12/reviews",
            ],
        )
        self.assertTrue(all("Authorization" not in headers for _, _, headers in calls))

    def test_release_admission_accepts_canonical_topic_and_release_sources(self):
        rules_path = f"/repos/{release.REPOSITORY}/rules/branches/master"
        pull_path = f"/repos/{release.REPOSITORY}/pulls/12"
        for head_ref in (
            "feature/release-admission",
            "release/v1.2.3",
            "topic/without-prefix-policy",
        ):
            with self.subTest(head_ref=head_ref):
                associated = {
                    **self.pr,
                    "head": {**self.pr["head"], "ref": head_ref},
                }
                detail = release_pr_detail_fixture(associated)
                calls = []

                def fake_open(request, timeout):
                    path = urllib.parse.urlparse(request.full_url).path
                    calls.append(path)
                    if path == rules_path:
                        payload = master_release_rules_fixture()
                    elif path == pull_path:
                        payload = detail
                    elif path == f"{pull_path}/reviews":
                        payload = [release_review_fixture(commit_id=self.head_sha)]
                    else:
                        raise AssertionError(f"unexpected public route: {request.full_url}")
                    return FakeUrlResponse(payload, request.full_url)

                release._verify_release_admission(
                    associated,
                    self.merge_sha,
                    [self.before, self.head_sha],
                    opener=fake_open,
                )
                self.assertEqual(
                    calls,
                    [rules_path, pull_path, f"{pull_path}/reviews"],
                )

    def test_zero_approval_plus_unattributed_flag_uses_maintainer_without_reviews(self):
        rules_path = f"/repos/{release.REPOSITORY}/rules/branches/master"
        pull_path = f"/repos/{release.REPOSITORY}/pulls/12"
        detail = release_pr_detail_fixture(self.pr)
        calls = []

        def fake_open(request, timeout):
            path = urllib.parse.urlparse(request.full_url).path
            calls.append(path)
            if path == rules_path:
                payload = master_release_rules_fixture(
                    approvals=0, extra_approval=True
                )
            elif path == pull_path:
                payload = detail
            else:
                raise AssertionError(f"unexpected public route: {request.full_url}")
            return FakeUrlResponse(payload, request.full_url)

        output = io.StringIO()
        with redirect_stdout(output):
            release._verify_release_admission(
                self.pr,
                self.merge_sha,
                [self.before, self.head_sha],
                opener=fake_open,
            )
        self.assertEqual(calls, [rules_path, pull_path])
        self.assertIn(f"maintainer={release.RELEASE_MAINTAINER_ID} approvals=0", output.getvalue())

    def test_release_admission_rejects_bot_merger_and_association_mismatch(self):
        detail = release_pr_detail_fixture(
            self.pr,
            merger={"id": 404, "login": "automation[bot]", "type": "Bot"},
        )
        with self.assertRaisesRegex(release.ReleaseError, "RELEASE_MERGER_NOT_HUMAN"):
            release._validate_release_pr_for_approval(
                self.pr, detail, self.merge_sha, [self.before, self.head_sha]
            )
        detail = release_pr_detail_fixture(
            self.pr,
            merger={"id": 404, "login": "other-human", "type": "User"},
        )
        with self.assertRaisesRegex(
            release.ReleaseError, "RELEASE_MERGER_UNAUTHORIZED"
        ):
            release._validate_release_pr_for_approval(
                self.pr, detail, self.merge_sha, [self.before, self.head_sha]
            )
        detail = release_pr_detail_fixture(self.pr)
        detail["head"]["sha"] = "d" * 40
        with self.assertRaisesRegex(release.ReleaseError, "RELEASE_PR_METADATA_INVALID"):
            release._validate_release_pr_for_approval(
                self.pr, detail, self.merge_sha, [self.before, self.head_sha]
            )


class CandidatePolicyTests(unittest.TestCase):
    def setUp(self):
        self.version = "v1.2.3"
        self.sha = "a" * 40
        self.body = "reviewed notes"
        self.assets = {
            "install-olympus.ps1": "1" * 64,
            "install-olympus.sh": "2" * 64,
        }
        self.tag_ref = {
            "ref": f"refs/tags/{self.version}",
            "object": {"type": "tag", "sha": "f" * 40},
        }
        self.tag_object = {
            "tag": self.version,
            "message": release.tag_message(self.version, self.sha),
            "tagger": {"name": release.BOT_NAME, "email": release.BOT_EMAIL},
            "object": {"type": "commit", "sha": self.sha},
        }
        self.draft = {
            "tag_name": self.version,
            "name": self.version,
            "body": self.body,
            "draft": True,
            "prerelease": False,
            "author": {"login": release.BOT_NAME},
            "published_at": None,
            "assets": [
                {"name": name, "digest": f"sha256:{digest}"}
                for name, digest in self.assets.items()
            ],
        }

    def classify(self, **updates):
        values = {
            "version_before": "v1.2.2",
            "version_after": self.version,
            "latest_release": {"tag_name": "v1.2.2"},
            "tag_ref": self.tag_ref,
            "tag_object": self.tag_object,
            "release": self.draft,
            "sha": self.sha,
            "body": self.body,
            "expected_assets": self.assets,
        }
        values.update(updates)
        return release.classify_existing_release(**values)

    def test_unchanged_version_is_noop_even_with_historical_tag(self):
        self.assertEqual(
            self.classify(
                version_before=self.version,
                latest_release={"tag_name": "v9.9.9"},
                tag_ref={"ref": "refs/tags/v1.2.3", "object": {"type": "commit", "sha": "d" * 40}},
            ),
            "noop",
        )

    def test_requires_increasing_version_and_newer_than_latest(self):
        assert_reason(
            self,
            "RELEASE_VERSION_NOT_INCREASING",
            lambda: self.classify(version_before="v1.2.4"),
        )
        assert_reason(
            self,
            "RELEASE_VERSION_NOT_LATEST",
            lambda: self.classify(latest_release={"tag_name": "v1.2.4"}),
        )
        self.assertEqual(self.classify(tag_ref=None, tag_object=None, release=None), "create")

    def test_conflicting_tag_target_fails_and_hidden_draft_is_provisional(self):
        wrong_tag = {**self.tag_object, "object": {"type": "commit", "sha": "d" * 40}}
        assert_reason(
            self,
            "TAG_CONFLICT",
            lambda: self.classify(tag_object=wrong_tag),
        )
        self.assertEqual(self.classify(release=None), "provisional")

    def test_matching_draft_resumes_but_wrong_asset_digest_does_not(self):
        self.assertEqual(self.classify(), "resume")
        bad_draft = {**self.draft, "assets": [
            {"name": "install-olympus.ps1", "digest": "sha256:" + "0" * 64}
        ]}
        assert_reason(
            self,
            "RELEASE_ASSET_CONFLICT",
            lambda: self.classify(release=bad_draft),
        )

    def test_published_release_requires_immutable_complete_latest_state(self):
        public = {
            **self.draft,
            "draft": False,
            "immutable": True,
            "published_at": "2026-01-01T00:00:00Z",
        }
        self.assertEqual(self.classify(release=public, latest_release={"tag_name": self.version}), "published")
        assert_reason(
            self,
            "PUBLISHED_RELEASE_CONFLICT",
            lambda: self.classify(
                release={**public, "immutable": False},
                latest_release={"tag_name": self.version},
            ),
        )

    def test_immutability_setting_uses_explicit_fallback_only_on_auth_denial(self):
        self.assertEqual(release.check_immutable_setting(200, {"enabled": True}, ""), "api")
        self.assertEqual(release.check_immutable_setting(403, None, "true"), "owner-precondition")
        assert_reason(
            self,
            "IMMUTABILITY_DISABLED",
            lambda: release.check_immutable_setting(200, {"enabled": False}, "true"),
        )
        assert_reason(
            self,
            "IMMUTABILITY_DISABLED",
            lambda: release.check_immutable_setting(404, None, "true"),
        )
        assert_reason(
            self,
            "IMMUTABILITY_UNVERIFIED",
            lambda: release.check_immutable_setting(403, None, ""),
        )

    def test_markers_and_notes_are_candidate_specific(self):
        self.assertEqual(release.extract_release_version("v1.2.3\n", "test"), "v1.2.3")
        for malformed in ("v1.2.3\nv1.2.4\n", " v1.2.3\n", "v01.2.3\n", "v1.2.3\n\n"):
            with self.subTest(malformed=malformed):
                assert_reason(
                    self,
                    "RELEASE_VERSION_FILE_INVALID",
                    lambda: release.extract_release_version(malformed, "test"),
                )
        notes = valid_release_notes("v1.2.3")
        self.assertIn("## v1.2.3", release.extract_release_notes(notes, "v1.2.3"))
        assert_reason(
            self,
            "RELEASE_NOTES_SECTION_INVALID",
            lambda: release.extract_release_notes(notes + "\n## v1.2.3\n", "v1.2.3"),
        )
        assert_reason(
            self,
            "RELEASE_NOTES_SECTION_INVALID",
            lambda: release.extract_release_notes(
                notes.replace("## v1.2.3", "## v1.2.3 extra"), "v1.2.3"
            ),
        )
        assert_reason(
            self,
            "RELEASE_NOTES_SECTION_INVALID",
            lambda: release.extract_release_notes(
                notes.replace(
                    "### Highlights",
                    "### Highlights\n\n- More highlights.\n\n### Highlights",
                    1,
                ),
                "v1.2.3",
            ),
        )
        assert_reason(
            self,
            "RELEASE_NOTES_SECTION_INVALID",
            lambda: release.extract_release_notes(
                notes.replace("### Capability limits", "### Limits"), "v1.2.3"
            ),
        )
        assert_reason(
            self,
            "RELEASE_NOTES_SECTION_INVALID",
            lambda: release.extract_release_notes(
                notes.replace("### Highlights\n\n- Release behavior.", "### Highlights\n\n"),
                "v1.2.3",
            ),
        )
        assert_reason(
            self,
            "RELEASE_NOTES_SECTION_INVALID",
            lambda: release.extract_release_notes(
                notes.replace("- Release behavior.", "- TODO"), "v1.2.3"
            ),
        )
        assert_reason(
            self,
            "RELEASE_NOTES_SECTION_INVALID",
            lambda: release.extract_release_notes(
                notes.replace("/blob/v1.2.3/", "/blob/v1.2.2/"), "v1.2.3"
            ),
        )

    def test_existing_v0150_changelog_notes_satisfy_the_release_contract(self):
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        notes = release.extract_release_notes(changelog, "v0.15.0")
        self.assertIn("## v0.15.0", notes)
        self.assertIn(
            "https://github.com/Edulynch/OpenCode-OlympusAgents/blob/v0.15.0/docs/INSTALLATION.md",
            notes,
        )


class ProjectVersionSourceTests(unittest.TestCase):
    def test_git_version_always_reads_the_canonical_file(self):
        revision = "a" * 40
        with mock.patch.object(
            release, "git_bytes", return_value=b"v0.15.0\n"
        ) as read_bytes:
            self.assertEqual(
                release._git_project_version(revision, "previous master"),
                "v0.15.0",
            )
            read_bytes.assert_called_once_with(revision, ".project-version")

        with mock.patch.object(
            release,
            "git_bytes",
            side_effect=lambda _revision, path: release.reject(
                "SOURCE_FILE_MISSING", path
            ),
        ) as read_bytes:
            with self.assertRaisesRegex(
                release.ReleaseError, "SOURCE_FILE_MISSING"
            ):
                release._git_project_version(revision, "previous master")
            read_bytes.assert_called_once_with(revision, ".project-version")

    def test_missing_api_project_version_never_reads_installer(self):
        sha = "a" * 40

        class MissingVersionApi:
            def __init__(self):
                self.calls = []

            def get(self, path, *, optional=False):
                self.calls.append((path, optional))
                if path != f"/contents/.project-version?ref={sha}":
                    raise AssertionError(f"unexpected API read: {path}")
                return None

        api = MissingVersionApi()
        with self.assertRaisesRegex(
            release.ReleaseError, "RELEASE_VERSION_FILE_MISSING"
        ):
            release._api_project_version(api, sha, "previous")
        self.assertEqual(
            api.calls, [(f"/contents/.project-version?ref={sha}", True)]
        )


class HostedReadOnlyQualificationTests(unittest.TestCase):
    def setUp(self):
        self.develop_sha = "a" * 40
        self.master_sha = "b" * 40
        self.previous_sha = "c" * 40
        self.source_sha = "d" * 40
        self.tag_object_sha = "e" * 40
        self.version = "v1.2.3"
        self.pr = {
            "number": 42,
            "state": "closed",
            "merged_at": "2026-01-01T00:00:00Z",
            "merge_commit_sha": self.master_sha,
            "base": {
                "ref": "master",
                "repo": {"full_name": release.REPOSITORY},
            },
            "head": {
                "ref": "develop",
                "sha": self.source_sha,
                "repo": {"full_name": release.REPOSITORY},
            },
        }
        content = base64.b64encode(f"{self.version}\n".encode()).decode()
        self.responses = {
            "/git/ref/heads/develop": {"object": {"sha": self.develop_sha}},
            "/git/ref/heads/master": {"object": {"sha": self.master_sha}},
            f"/commits/{self.master_sha}": {
                "sha": self.master_sha,
                "parents": [
                    {"sha": self.previous_sha},
                    {"sha": self.source_sha},
                ],
            },
            f"/commits/{self.master_sha}/pulls?per_page=100": [self.pr],
            f"/contents/.project-version?ref={self.previous_sha}": {
                "type": "file",
                "path": ".project-version",
                "encoding": "base64",
                "content": content,
            },
            f"/contents/.project-version?ref={self.master_sha}": {
                "type": "file",
                "path": ".project-version",
                "encoding": "base64",
                "content": content,
            },
            "/releases/latest": {
                "id": 123,
                "tag_name": self.version,
                "draft": False,
                "prerelease": False,
                "immutable": True,
                "published_at": "2026-01-01T00:00:00Z",
            },
            f"/git/ref/tags/{self.version}": {
                "ref": f"refs/tags/{self.version}",
                "object": {"type": "tag", "sha": self.tag_object_sha},
            },
            f"/git/tags/{self.tag_object_sha}": {
                "tag": self.version,
                "message": release.tag_message(self.version, self.previous_sha),
                "tagger": {"name": release.BOT_NAME, "email": release.BOT_EMAIL},
                "object": {"type": "commit", "sha": self.previous_sha},
            },
        }
        self.calls = []
        self.response_counts = {}
        self.response_overrides = {}

    def env(self):
        return {
            "GITHUB_REPOSITORY": release.REPOSITORY,
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_REF": "refs/heads/develop",
            "GITHUB_WORKFLOW_REF": (
                f"{release.REPOSITORY}/.github/workflows/"
                "release-qualification.yml@refs/heads/develop"
            ),
            "GITHUB_SHA": self.develop_sha,
            "GITHUB_TOKEN": "offline-test-token",
            "OLYMPUS_RELEASE_ENABLED": "false",
        }

    def fake_urlopen(self, request, timeout):
        self.calls.append((request.get_method(), request.data, request.full_url))
        if request.get_method() != "GET" or request.data is not None:
            raise AssertionError("read-only client attempted a non-GET or request body")
        if timeout != 30:
            raise AssertionError(f"unexpected API timeout: {timeout}")
        parsed = urllib.parse.urlparse(request.full_url)
        route = parsed.path.removeprefix(f"/repos/{release.REPOSITORY}")
        if parsed.query:
            route += "?" + parsed.query
        if route not in self.responses:
            raise AssertionError(f"unexpected API read: {route}")
        count = self.response_counts.get(route, 0) + 1
        self.response_counts[route] = count
        payload = self.response_overrides.get(
            (route, count), self.responses[route]
        )
        return FakeResponse(payload)

    def run_qualification(self, env=None):
        output = io.StringIO()
        with (
            mock.patch.dict(os.environ, self.env() if env is None else env, clear=True),
            mock.patch("urllib.request.urlopen", side_effect=self.fake_urlopen),
            mock.patch("urllib.request.build_opener", return_value=mock.Mock(open=self.fake_urlopen)),
            redirect_stdout(output),
        ):
            release.qualify_hosted_readonly(argparse.Namespace())
        return output.getvalue()

    def assert_revalidation_failure(self, route, response, reason):
        self.calls.clear()
        self.response_counts.clear()
        self.response_overrides.clear()
        self.response_overrides[(route, 2)] = response
        output = io.StringIO()
        with (
            mock.patch.dict(os.environ, self.env(), clear=True),
            mock.patch("urllib.request.urlopen", side_effect=self.fake_urlopen),
            mock.patch("urllib.request.build_opener", return_value=mock.Mock(open=self.fake_urlopen)),
            redirect_stdout(output),
        ):
            with self.assertRaisesRegex(release.ReleaseError, reason):
                release.qualify_hosted_readonly(argparse.Namespace())
        self.assertEqual(output.getvalue(), "")
        self.assertTrue(self.calls)
        self.assertTrue(all(method == "GET" and body is None for method, body, _ in self.calls))

    def test_mocked_master_noop_and_existing_tag_conflict_use_get_only_client(self):
        client = release.ReadOnlyGitHub("offline-test-token")
        self.assertFalse(hasattr(client, "request"))
        self.assertFalse(hasattr(client, "post"))

        output = self.run_qualification()

        self.assertIn(
            f"HOSTED_READ_ONLY_NOOP: master_sha={self.master_sha} "
            f"version={self.version} previous_version={self.version} promotion_pr=#42",
            output,
        )
        self.assertIn(
            f"HOSTED_TAG_CONFLICT_CONFIRMED: tag={self.version} "
            f"target={self.previous_sha} current_master={self.master_sha} "
            "predicate=TAG_CONFLICT",
            output,
        )
        self.assertIn("draft write visibility", output)
        self.assertIn("not an atomic snapshot", output)
        self.assertTrue(self.calls)
        self.assertTrue(all(method == "GET" and body is None for method, body, _ in self.calls))
        for route in (
            "/git/ref/heads/develop",
            "/git/ref/heads/master",
            "/releases/latest",
            f"/git/ref/tags/{self.version}",
            f"/git/tags/{self.tag_object_sha}",
        ):
            self.assertEqual(self.response_counts.get(route), 2, route)

    def test_stale_refs_and_moved_release_or_tag_fail_before_success(self):
        scenarios = (
            (
                "/git/ref/heads/develop",
                {"object": {"sha": "f" * 40}},
                "STALE_DEVELOP_SHA",
            ),
            (
                "/git/ref/heads/master",
                {"object": {"sha": "f" * 40}},
                "STALE_MASTER_SHA",
            ),
            (
                "/releases/latest",
                {
                    "id": 124,
                    "tag_name": self.version,
                    "draft": False,
                    "prerelease": False,
                },
                "HOSTED_RELEASE_IDENTITY_CHANGED",
            ),
            (
                f"/git/ref/tags/{self.version}",
                {
                    "ref": f"refs/tags/{self.version}",
                    "object": {"type": "tag", "sha": "f" * 40},
                },
                "HOSTED_TAG_IDENTITY_CHANGED",
            ),
            (
                f"/git/tags/{self.tag_object_sha}",
                {
                    **self.responses[f"/git/tags/{self.tag_object_sha}"],
                    "object": {"type": "commit", "sha": "f" * 40},
                },
                "HOSTED_TAG_IDENTITY_CHANGED",
            ),
        )
        for route, response, reason in scenarios:
            with self.subTest(route=route):
                self.assert_revalidation_failure(route, response, reason)

    def set_versioned_master(self):
        content = base64.b64encode(
            b"v1.2.2\n"
        ).decode()
        self.responses[f"/contents/.project-version?ref={self.previous_sha}"]["content"] = content
        tag_object = self.responses[f"/git/tags/{self.tag_object_sha}"]
        tag_object["object"]["sha"] = self.master_sha
        tag_object["message"] = release.tag_message(self.version, self.master_sha)

    def test_versioned_master_qualifies_with_real_tag_and_historical_conflict_rehearsal(self):
        self.set_versioned_master()
        output = self.run_qualification()
        self.assertIn(
            f"HOSTED_READ_ONLY_VERSIONED_PROMOTION: master_sha={self.master_sha} "
            f"version={self.version} previous_version=v1.2.2 promotion_pr=#42 "
            "no_op=NOT_APPLICABLE",
            output,
        )
        self.assertIn(
            f"HOSTED_TAG_CONFLICT_REHEARSAL: tag={self.version} target={self.master_sha} "
            f"previous_master={self.previous_sha} predicate=TAG_CONFLICT",
            output,
        )
        self.assertNotIn("HOSTED_READ_ONLY_NOOP:", output)
        self.assertNotIn("HOSTED_TAG_CONFLICT_CONFIRMED:", output)
        self.assertTrue(all(method == "GET" and body is None for method, body, _ in self.calls))
        for route in (
            "/git/ref/heads/develop",
            "/git/ref/heads/master",
            "/releases/latest",
            f"/git/ref/tags/{self.version}",
            f"/git/tags/{self.tag_object_sha}",
        ):
            self.assertEqual(self.response_counts.get(route), 2, route)

    def test_versioned_master_requires_matching_immutable_published_release(self):
        self.set_versioned_master()
        latest = self.responses["/releases/latest"]
        original = latest.copy()
        for updates in (
            {"tag_name": "v1.2.2"},
            {"immutable": False},
            {"published_at": None},
        ):
            with self.subTest(updates=updates):
                latest.clear()
                latest.update(original, **updates)
                with self.assertRaisesRegex(release.ReleaseError, "HOSTED_MASTER_RELEASE_NOT_CONFIRMED"):
                    self.run_qualification()

    def test_versioned_master_rejects_wrong_tag_target_or_ownership(self):
        self.set_versioned_master()
        tag_object = self.responses[f"/git/tags/{self.tag_object_sha}"]
        tag_object["object"]["sha"] = self.previous_sha
        tag_object["message"] = release.tag_message(self.version, self.previous_sha)
        with self.assertRaisesRegex(release.ReleaseError, "HOSTED_MASTER_TAG_MISMATCH"):
            self.run_qualification()

        tag_object["object"]["sha"] = self.master_sha
        tag_object["message"] = release.tag_message(self.version, self.master_sha)
        tag_object["tagger"]["name"] = "unexpected-owner"
        with self.assertRaisesRegex(release.ReleaseError, "TAG_CONFLICT"):
            self.run_qualification()

    def test_versioned_master_rechecks_release_identity_before_success(self):
        self.set_versioned_master()
        self.assert_revalidation_failure(
            "/releases/latest",
            {**self.responses["/releases/latest"], "immutable": False},
            "HOSTED_RELEASE_IDENTITY_CHANGED",
        )

    def test_master_version_downgrade_fails_closed(self):
        self.set_versioned_master()
        content = base64.b64encode(
            b"v1.2.4\n"
        ).decode()
        self.responses[f"/contents/.project-version?ref={self.previous_sha}"]["content"] = content
        with self.assertRaisesRegex(release.ReleaseError, "RELEASE_VERSION_NOT_INCREASING"):
            self.run_qualification()

    def test_tag_matching_master_fails_closed_as_not_evaluated(self):
        tag_object = self.responses[f"/git/tags/{self.tag_object_sha}"]
        tag_object["object"]["sha"] = self.master_sha
        tag_object["message"] = release.tag_message(self.version, self.master_sha)
        output = io.StringIO()
        with (
            mock.patch.dict(os.environ, self.env(), clear=True),
            mock.patch("urllib.request.urlopen", side_effect=self.fake_urlopen),
            mock.patch("urllib.request.build_opener", return_value=mock.Mock(open=self.fake_urlopen)),
            redirect_stdout(output),
        ):
            with self.assertRaisesRegex(
                release.ReleaseError, "TAG_CONFLICT_NOT_EVALUATED"
            ):
                release.qualify_hosted_readonly(argparse.Namespace())
        self.assertEqual(output.getvalue(), "")
        self.assertTrue(all(method == "GET" and body is None for method, body, _ in self.calls))

    def test_release_opt_in_must_be_false_before_api_access(self):
        env = self.env()
        env["OLYMPUS_RELEASE_ENABLED"] = "true"
        with (
            mock.patch.dict(os.environ, env, clear=True),
            mock.patch("urllib.request.urlopen") as urlopen,
        ):
            with self.assertRaisesRegex(
                release.ReleaseError, "RELEASE_OPT_IN_NOT_DISABLED"
            ):
                release.qualify_hosted_readonly(argparse.Namespace())
        urlopen.assert_not_called()


class ExplicitRuntimeCompatibilityPreparationTests(unittest.TestCase):
    def setUp(self):
        self.develop_sha = "a" * 40
        self.master_sha = "b" * 40

    def env(self):
        return {
            "GITHUB_REPOSITORY": release.REPOSITORY,
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_REF": "refs/heads/develop",
            "GITHUB_WORKFLOW_REF": (
                f"{release.REPOSITORY}/.github/workflows/"
                "release-qualification.yml@refs/heads/develop"
            ),
            "GITHUB_SHA": self.develop_sha,
            "GITHUB_TOKEN": "offline-test-token",
            "OLYMPUS_RELEASE_ENABLED": "false",
        }

    def run_command(self, candidate_version, ref_values=None):
        master_version = b"v1.2.3\n"
        candidate_project_version = f"{candidate_version}\n".encode()

        class FakeReadApi:
            def __init__(_self):
                _self.ref_values = ref_values or {
                    "develop": [self.develop_sha, self.develop_sha],
                    "master": [self.master_sha, self.master_sha],
                }

            def get(_self, path, *, optional=False):
                if path == "/git/ref/heads/develop":
                    return {"object": {"sha": _self.ref_values["develop"].pop(0)}}
                if path == "/git/ref/heads/master":
                    return {"object": {"sha": _self.ref_values["master"].pop(0)}}
                if path == f"/contents/.project-version?ref={self.master_sha}":
                    return {
                        "type": "file",
                        "path": ".project-version",
                        "encoding": "base64",
                        "content": base64.b64encode(master_version).decode(),
                    }
                raise AssertionError(f"unexpected preparation read: {path}")

        def fake_git(command, **_):
            if command[1:] != ["rev-parse", "HEAD"]:
                raise AssertionError(f"unexpected git command: {command}")
            return type("Result", (), {"stdout": f"{self.develop_sha}\n"})()

        output = io.StringIO()
        with (
            mock.patch.dict(os.environ, self.env(), clear=True),
            mock.patch.object(release, "ReadOnlyGitHub", return_value=FakeReadApi()),
            mock.patch.object(release.subprocess, "run", side_effect=fake_git),
            mock.patch.object(
                release,
                "git_bytes",
                return_value=candidate_project_version,
            ),
            redirect_stdout(output),
        ):
            release.verify_opencode_release_compatibility_command(argparse.Namespace())
        return output.getvalue()

    def test_same_product_version_preserves_preparation_noop_despite_runtime_drift(self):
        with mock.patch.object(release, "verify_opencode_release_compatibility") as verify:
            output = self.run_command("v1.2.3")
        self.assertIn("OPENCODE_COMPATIBILITY_NOT_REQUIRED", output)
        verify.assert_not_called()

    def test_new_candidate_requires_current_native_proof(self):
        with (
            mock.patch.object(release, "git_tree_sha", return_value="c" * 40),
            mock.patch.object(
                release,
                "verify_opencode_release_compatibility",
                return_value=(
                    {"version": "2.4.4"},
                    {"run_id": "12345", "attempt": "2"},
                ),
            ) as verify,
        ):
            output = self.run_command("v1.2.4")
        verify.assert_called_once_with(self.develop_sha, "c" * 40, "v1.2.4")
        self.assertIn("native_run=12345 attempt=2", output)

    def test_noncanonical_or_stale_dispatch_fails_before_candidate_proof(self):
        env = self.env()
        env["GITHUB_REF"] = "refs/heads/feature"
        with (
            mock.patch.dict(os.environ, env, clear=True),
            mock.patch.object(release, "ReadOnlyGitHub") as api,
            mock.patch.object(release, "verify_opencode_release_compatibility") as verify,
        ):
            with self.assertRaisesRegex(
                release.ReleaseError, "OPENCODE_COMPATIBILITY_CONTEXT_INVALID"
            ):
                release.verify_opencode_release_compatibility_command(argparse.Namespace())
            api.assert_not_called()
            verify.assert_not_called()

    def test_dispatch_checkout_must_match_the_exact_develop_sha(self):
        with (
            mock.patch.dict(os.environ, self.env(), clear=True),
            mock.patch.object(release, "ReadOnlyGitHub") as api,
            mock.patch.object(
                release.subprocess,
                "run",
                return_value=type("Result", (), {"stdout": "d" * 40 + "\n"})(),
            ),
            mock.patch.object(release, "verify_opencode_release_compatibility") as verify,
        ):
            with self.assertRaisesRegex(release.ReleaseError, "CHECKOUT_SHA_MISMATCH"):
                release.verify_opencode_release_compatibility_command(argparse.Namespace())
            api.assert_not_called()
            verify.assert_not_called()

    def test_develop_moving_during_native_qualification_invalidates_preparation(self):
        refs = {
            "develop": [self.develop_sha, "d" * 40],
            "master": [self.master_sha],
        }
        with (
            mock.patch.object(release, "git_tree_sha", return_value="c" * 40),
            mock.patch.object(
                release,
                "verify_opencode_release_compatibility",
                return_value=(
                    {"version": "2.4.4"},
                    {"run_id": "12345", "attempt": "2"},
                ),
            ),
        ):
            with self.assertRaisesRegex(release.ReleaseError, "STALE_DEVELOP_SHA"):
                self.run_command("v1.2.4", refs)


class CanonicalPromotionCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.base_sha = "b" * 40
        self.source_sha = "c" * 40
        self.merge_sha = "d" * 40
        self.tree_sha = "e" * 40

    def event(self, head_ref="develop"):
        return {
            "repository": {"full_name": release.REPOSITORY},
            "pull_request": {
                "number": 42,
                "state": "open",
                "merged_at": None,
                "base": {
                    "ref": "master",
                    "sha": self.base_sha,
                    "repo": {"full_name": release.REPOSITORY},
                },
                "head": {
                    "ref": head_ref,
                    "sha": self.source_sha,
                    "repo": {"full_name": release.REPOSITORY},
                },
            },
        }

    def invoke(
        self,
        *,
        event=None,
        env_updates=None,
        versions=("v1.2.3", "v1.2.4"),
        ref_values=None,
        parents=None,
        ref_reads=None,
        tree_values=None,
        head_ref="develop",
    ):
        event = self.event(head_ref) if event is None else event
        event_head_ref = event["pull_request"]["head"]["ref"]
        ref_values = ref_values or {
            "master": [self.base_sha, self.base_sha],
            event_head_ref: [self.source_sha, self.source_sha],
        }
        ref_reads = [] if ref_reads is None else ref_reads
        with tempfile.TemporaryDirectory() as temp:
            event_path = Path(temp) / "event.json"
            event_path.write_text(json.dumps(event), encoding="utf-8")
            env = {
                "GITHUB_REPOSITORY": release.REPOSITORY,
                "GITHUB_EVENT_NAME": "pull_request",
                "GITHUB_BASE_REF": "master",
                "GITHUB_HEAD_REF": event_head_ref,
                "GITHUB_REF": "refs/pull/42/merge",
                "GITHUB_SHA": self.merge_sha,
                **(env_updates or {}),
            }

            def fake_git(command, **_):
                if command[1:] == ["rev-parse", "HEAD"]:
                    stdout = f"{self.merge_sha}\n"
                elif command[1:] == ["show", "-s", "--format=%P", self.merge_sha]:
                    stdout = " ".join(parents or (self.base_sha, self.source_sha)) + "\n"
                else:
                    raise AssertionError(f"unexpected git command: {command}")
                return type("Result", (), {"stdout": stdout})()

            def read_ref(branch):
                ref_reads.append(branch)
                values = ref_values.get(branch, [])
                if not values:
                    raise AssertionError(f"unexpected canonical ref read: {branch}")
                return values.pop(0)

            project_versions = {
                self.base_sha: versions[0],
                self.source_sha: versions[1],
            }
            contents = {
                (sha, ".project-version"): f"{version}\n".encode()
                for sha, version in project_versions.items() if version is not None
            }

            def fake_git_bytes(sha, path):
                if (sha, path) not in contents:
                    release.reject("SOURCE_FILE_MISSING", path)
                return contents[sha, path]

            output = io.StringIO()
            with (
                mock.patch.dict(os.environ, env, clear=True),
                mock.patch.object(release, "_public_canonical_ref_sha", side_effect=read_ref),
                mock.patch.object(release.subprocess, "run", side_effect=fake_git),
                mock.patch.object(
                    release, "git_bytes", side_effect=fake_git_bytes
                ),
                mock.patch.object(
                    release,
                    "git_tree_sha",
                    side_effect=lambda sha: (
                        tree_values[sha]
                        if tree_values is not None and sha in tree_values
                        else self.tree_sha
                        if sha in (self.source_sha, self.merge_sha)
                        else "f" * 40
                    ),
                ),
                redirect_stdout(output),
            ):
                release.verify_opencode_promotion_command(
                    argparse.Namespace(event=str(event_path))
                )
            return output.getvalue()

    def test_exact_canonical_promotion_requires_current_proof_and_rechecks_refs(self):
        with mock.patch.object(
            release,
            "verify_opencode_release_compatibility",
            return_value=(
                {"version": "2.4.4"},
                {"run_id": "12345", "attempt": "2"},
            ),
        ) as verify:
            output = self.invoke()

        verify.assert_called_once_with(
            self.merge_sha,
            self.tree_sha,
            "v1.2.4",
            promotion_pr={
                "number": 42,
                "base_sha": self.base_sha,
                "head_ref": "develop",
                "head_sha": self.source_sha,
            },
        )
        self.assertEqual(
            output.strip(),
            f"OPENCODE_PROMOTION_COMPATIBILITY: source={self.merge_sha} "
            f"tree={self.tree_sha} version=v1.2.4 runtime=2.4.4 "
            "native_run=12345 attempt=2",
        )

    def test_release_branch_into_master_uses_exact_branch_and_merge_candidate_proof(self):
        branch = "release/v1.2.4"
        refs = []
        with mock.patch.object(
            release,
            "verify_opencode_release_compatibility",
            return_value=(
                {"version": "2.4.4"},
                {"run_id": "12345", "attempt": "2"},
            ),
        ) as verify:
            output = self.invoke(
                head_ref=branch,
                ref_reads=refs,
                tree_values={self.merge_sha: self.tree_sha, self.source_sha: "f" * 40},
            )
        verify.assert_called_once_with(
            self.merge_sha,
            self.tree_sha,
            "v1.2.4",
            promotion_pr={
                "number": 42,
                "base_sha": self.base_sha,
                "head_ref": branch,
                "head_sha": self.source_sha,
            },
        )
        self.assertEqual(
            refs,
            ["master", branch, "master", branch],
        )
        self.assertIn("OPENCODE_PROMOTION_COMPATIBILITY:", output)

    def test_same_product_version_is_not_gated_on_runtime_or_native_proof(self):
        with mock.patch.object(
            release, "verify_opencode_release_compatibility"
        ) as verify:
            output = self.invoke(versions=("v1.2.3", "v1.2.3"))
        self.assertIn("OPENCODE_PROMOTION_COMPATIBILITY_NOT_REQUIRED", output)
        verify.assert_not_called()

    def test_missing_canonical_version_fails_closed_for_promotion(self):
        with mock.patch.object(release, "verify_opencode_release_compatibility") as verify:
            with self.assertRaisesRegex(release.ReleaseError, "SOURCE_FILE_MISSING"):
                self.invoke(versions=(None, "v0.15.0"))
            with self.assertRaisesRegex(release.ReleaseError, "SOURCE_FILE_MISSING"):
                self.invoke(versions=("v0.15.0", None))
            with self.assertRaisesRegex(release.ReleaseError, "RELEASE_VERSION_FILE_INVALID"):
                self.invoke(versions=("v0.15.0", "invalid"))
        verify.assert_not_called()

    def test_noncanonical_context_event_and_fork_are_rejected_before_api_reads(self):
        for updates, event, reason in (
            (
                {"GITHUB_EVENT_NAME": "push"},
                self.event(),
                "OPENCODE_PROMOTION_CONTEXT_INVALID",
            ),
            (
                {},
                {
                    **self.event(),
                    "pull_request": {
                        **self.event()["pull_request"],
                        "head": {
                            **self.event()["pull_request"]["head"],
                            "repo": {"full_name": "fork/OpenCode-OlympusAgents"},
                        },
                    },
                },
                "OPENCODE_PROMOTION_EVENT_INVALID",
            ),
            (
                {"GITHUB_REF": "refs/pull/43/merge"},
                self.event(),
                "OPENCODE_PROMOTION_EVENT_INVALID",
            ),
            (
                {},
                self.event("master"),
                "OPENCODE_PROMOTION_CONTEXT_INVALID",
            ),
            (
                {"GITHUB_HEAD_REF": "different-branch"},
                self.event(),
                "OPENCODE_PROMOTION_EVENT_INVALID",
            ),
        ):
            with self.subTest(reason=reason, updates=updates):
                refs = []
                with (
                    mock.patch.object(
                        release, "verify_opencode_release_compatibility"
                    ) as verify,
                ):
                    with self.assertRaisesRegex(release.ReleaseError, reason):
                        self.invoke(
                            event=event,
                            env_updates=updates,
                            ref_reads=refs,
                        )
                self.assertEqual(refs, [])
                verify.assert_not_called()

    def test_stale_refs_wrong_merge_parent_or_tree_block_before_proof(self):
        cases = (
            (
                {"master": [self.base_sha], "develop": ["f" * 40]},
                None,
                "STALE_DEVELOP_SHA",
            ),
            (
                None,
                (self.base_sha, "f" * 40),
                "OPENCODE_PROMOTION_SOURCE_MISMATCH",
            ),
        )
        for refs, parents, reason in cases:
            with self.subTest(reason=reason):
                with mock.patch.object(
                    release, "verify_opencode_release_compatibility"
                ) as verify:
                    with self.assertRaisesRegex(release.ReleaseError, reason):
                        self.invoke(ref_values=refs, parents=parents)
                verify.assert_not_called()

        with mock.patch.object(
            release, "verify_opencode_release_compatibility"
        ) as verify:
            with self.assertRaisesRegex(
                release.ReleaseError, "STALE_PROMOTION_SOURCE_SHA"
            ):
                self.invoke(
                    head_ref="release/v1.2.4",
                    ref_values={
                        "master": [self.base_sha],
                        "release/v1.2.4": ["f" * 40],
                    },
                )
        verify.assert_not_called()

        with (
            mock.patch.object(
                release, "verify_opencode_release_compatibility"
            ) as verify,
        ):
            with self.assertRaisesRegex(
                release.ReleaseError, "NATIVE_PROOF_SOURCE_MISMATCH"
            ):
                self.invoke(
                    tree_values={
                        self.source_sha: self.tree_sha,
                        self.merge_sha: "f" * 40,
                    }
                )
            verify.assert_not_called()

    def test_stale_develop_during_proof_or_failed_native_evidence_blocks(self):
        refs = {
            "master": [self.base_sha, self.base_sha],
            "develop": [self.source_sha, "f" * 40],
        }
        with (
            mock.patch.object(
                release,
                "verify_opencode_release_compatibility",
                return_value=(
                    {"version": "2.4.4"},
                    {"run_id": "12345", "attempt": "2"},
                ),
            ),
        ):
            with self.assertRaisesRegex(release.ReleaseError, "STALE_DEVELOP_SHA"):
                self.invoke(ref_values=refs)

        with mock.patch.object(
            release,
            "verify_opencode_release_compatibility",
            side_effect=release.ReleaseError("NATIVE_PROOF_STEP_INCOMPLETE"),
        ):
            with self.assertRaisesRegex(
                release.ReleaseError, "NATIVE_PROOF_STEP_INCOMPLETE"
            ):
                self.invoke()

    def test_older_candidate_and_wrong_merge_candidate_are_rejected(self):
        with mock.patch.object(
            release, "verify_opencode_release_compatibility"
        ) as verify:
            with self.assertRaisesRegex(
                release.ReleaseError, "RELEASE_VERSION_NOT_INCREASING"
            ):
                self.invoke(versions=("v1.2.4", "v1.2.3"))
            with self.assertRaisesRegex(
                release.ReleaseError, "CHECKOUT_SHA_MISMATCH"
            ):
                self.invoke(env_updates={"GITHUB_SHA": "a" * 40})
        verify.assert_not_called()


class PreTagReleaseConflictTests(unittest.TestCase):
    def test_prepare_missing_previous_version_fails_closed_after_both_proofs(self):
        _, sha, before, head_sha, pr = promotion_fixture()
        event = native_push_event_fixture(sha)
        project_version = b"v0.15.0\n"
        native_proof = native_push_proof_fixture(
            sha, source_tree="e" * 40, workflow_blob="f" * 40
        )
        with tempfile.TemporaryDirectory() as temp:
            event_path = Path(temp) / "event.json"
            event_path.write_text(json.dumps(event), encoding="utf-8")
            out_dir = Path(temp) / "plan"

            class FakeReadApi:
                def __init__(self):
                    self.reads = []

                def get(self, path, *, optional=False):
                    self.reads.append(path)
                    if path == "/git/ref/heads/master":
                        return {"object": {"sha": sha}}
                    if path == f"/commits/{sha}/pulls?per_page=100":
                        return [pr]
                    if path == f"/contents/.project-version?ref={before}":
                        return None
                    raise AssertionError(f"unexpected no-op API read: {path}")

                def request(self, method, path):
                    raise AssertionError(f"no-op performed unnecessary API request: {method} {path}")

            api = FakeReadApi()

            def fake_git(command, **_):
                if command[1:] == ["rev-parse", "HEAD"]:
                    stdout = f"{sha}\n"
                elif command[1:] == ["show", "-s", "--format=%P", sha]:
                    stdout = f"{before} {head_sha}\n"
                else:
                    raise AssertionError(f"unexpected git command: {command}")
                return type("Result", (), {"stdout": stdout})()

            env = {
                "GITHUB_REPOSITORY": release.REPOSITORY,
                "GITHUB_EVENT_NAME": "workflow_run",
                "GITHUB_SHA": sha,
                "GITHUB_REF": "refs/heads/master",
                "GITHUB_TOKEN": "offline-test-token",
                "GITHUB_OUTPUT": "",
            }
            with (
                mock.patch.dict(os.environ, env, clear=True),
                mock.patch.object(release, "GitHub", return_value=api),
                mock.patch.object(release.subprocess, "run", side_effect=fake_git),
                mock.patch.object(release, "git_bytes", return_value=project_version),
                mock.patch.object(release, "git_tree_sha", return_value="e" * 40),
                mock.patch.object(release, "git_blob_sha", return_value="f" * 40),
                mock.patch.object(
                    release,
                    "fetch_native_push_qualification_proof",
                    return_value=native_proof,
                ) as fetch_proof,
                mock.patch.object(
                    release,
                    "fetch_fast_push_qualification_proof",
                    return_value=fast_push_proof_fixture(sha),
                ) as fetch_fast_proof,
                mock.patch.object(release, "verify_opencode_release_compatibility") as verify,
                mock.patch.object(release, "_verify_release_admission") as admission,
                redirect_stdout(io.StringIO()) as output,
            ):
                with self.assertRaisesRegex(
                    release.ReleaseError, "RELEASE_VERSION_FILE_MISSING"
                ):
                    release.prepare(
                        argparse.Namespace(event=str(event_path), out_dir=str(out_dir))
                    )

            fetch_proof.assert_called_once_with(sha, 12345, 2)
            fetch_fast_proof.assert_called_once_with(sha)
            verify.assert_not_called()
            admission.assert_not_called()
            self.assertFalse(out_dir.exists())
            self.assertEqual(
                api.reads,
                [
                    "/git/ref/heads/master",
                    f"/commits/{sha}/pulls?per_page=100",
                    f"/contents/.project-version?ref={before}",
                ],
            )

    def assert_two_proof_order(self, first_kind):
        _, sha, before, head_sha, pr = promotion_fixture()
        native_event = native_push_event_fixture(sha)
        fast_event = fast_push_event_fixture(sha)
        events = {"native": native_event, "fast": fast_event}
        self.assertIn(first_kind, events)
        first_event = events[first_kind]
        second_event = events["fast" if first_kind == "native" else "native"]
        native_proof = native_push_proof_fixture(
            sha, source_tree="e" * 40, workflow_blob="f" * 40
        )
        fast_proof = fast_push_proof_fixture(sha)

        class FakeApi:
            def __init__(self):
                self.reads = []

            def get(self, path, *, optional=False):
                self.reads.append(path)
                if path == "/git/ref/heads/master":
                    return {"object": {"sha": sha}}
                if path == f"/commits/{sha}/pulls?per_page=100":
                    return [pr]
                if path == f"/contents/.project-version?ref={before}":
                    return {
                        "type": "file",
                        "path": ".project-version",
                        "encoding": "base64",
                        "content": base64.b64encode(
                            b"v0.15.0\n"
                        ).decode(),
                    }
                raise AssertionError(f"unexpected no-op API read: {path}")

            def request(self, method, path):
                raise AssertionError(
                    f"two-event proof gate attempted a write/API request: {method} {path}"
                )

        api = FakeApi()

        def fake_git(command, **_):
            if command[1:] == ["rev-parse", "HEAD"]:
                stdout = f"{sha}\n"
            elif command[1:] == ["show", "-s", "--format=%P", sha]:
                stdout = f"{before} {head_sha}\n"
            else:
                raise AssertionError(f"unexpected git command: {command}")
            return type("Result", (), {"stdout": stdout})()

        with tempfile.TemporaryDirectory() as temp:
            event_path = Path(temp) / "event.json"
            output_path = Path(temp) / "github-output"
            out_dir = Path(temp) / "plan"
            env = {
                "GITHUB_REPOSITORY": release.REPOSITORY,
                "GITHUB_EVENT_NAME": "workflow_run",
                "GITHUB_SHA": sha,
                "GITHUB_REF": "refs/heads/master",
                "GITHUB_TOKEN": "offline-test-token",
                "GITHUB_OUTPUT": str(output_path),
            }
            with (
                mock.patch.dict(os.environ, env, clear=True),
                mock.patch.object(release, "GitHub", return_value=api),
                mock.patch.object(release.subprocess, "run", side_effect=fake_git),
                mock.patch.object(
                    release, "git_bytes", return_value=b"v0.15.0\n"
                ),
                mock.patch.object(release, "git_tree_sha", return_value="e" * 40),
                mock.patch.object(release, "git_blob_sha", return_value="f" * 40),
                mock.patch.object(
                    release,
                    "fetch_native_push_qualification_proof",
                    side_effect=[
                        native_proof
                        if first_kind == "native"
                        else release.ProofNotReady("NATIVE_PROOF_NOT_READY: still running"),
                        native_proof,
                        native_proof,
                    ],
                ) as fetch_native,
                mock.patch.object(
                    release,
                    "fetch_fast_push_qualification_proof",
                    side_effect=[
                        release.ProofNotReady("FAST_PROOF_NOT_READY: still running")
                        if first_kind == "native"
                        else fast_proof,
                        fast_proof,
                        fast_proof,
                    ],
                ) as fetch_fast,
                mock.patch.object(
                    release, "verify_opencode_release_compatibility"
                ) as verify,
                mock.patch.object(release, "_verify_release_admission") as admission,
                redirect_stdout(io.StringIO()) as output,
            ):
                event_path.write_text(json.dumps(first_event), encoding="utf-8")
                release.prepare(argparse.Namespace(event=str(event_path), out_dir=str(out_dir)))
                self.assertIn("RELEASE_PROOF_NOT_READY", output.getvalue())
                self.assertIn("mode=waiting", output_path.read_text(encoding="utf-8"))
                self.assertFalse(out_dir.exists())
                event_path.write_text(json.dumps(second_event), encoding="utf-8")
                release.prepare(argparse.Namespace(event=str(event_path), out_dir=str(out_dir)))
                release.prepare(argparse.Namespace(event=str(event_path), out_dir=str(out_dir)))

            fetch_native.assert_any_call(sha, 12345, 2)
            fetch_native.assert_any_call(sha)
            fetch_fast.assert_any_call(sha)
            fetch_fast.assert_any_call(sha, 54321, 3, 987654)
            self.assertEqual(fetch_native.call_count, 3)
            self.assertEqual(fetch_fast.call_count, 3)
            self.assertIn("RELEASE_NOOP: v0.15.0 unchanged", output.getvalue())
            self.assertEqual(
                output.getvalue().count("RELEASE_NOOP: v0.15.0 unchanged"), 2
            )
            self.assertIn("mode=noop", output_path.read_text(encoding="utf-8"))
            self.assertNotIn("mode=create", output_path.read_text(encoding="utf-8"))
            self.assertFalse(out_dir.exists())
            verify.assert_not_called()
            admission.assert_not_called()
            self.assertTrue(api.reads)
            self.assertNotIn(
                f"/contents/install.ps1?ref={before}", api.reads
            )

    def test_native_then_fast_completions_recover_without_duplicate_effects(self):
        self.assert_two_proof_order("native")

    def test_fast_then_native_completions_recover_without_duplicate_effects(self):
        self.assert_two_proof_order("fast")

    def test_prepare_rejects_invalid_notes_before_release_state_reads_or_plan_output(self):
        _, sha, before, head_sha, pr = promotion_fixture()
        event = native_push_event_fixture(sha)
        version_before, version_after = "v1.2.2", "v1.2.3"
        native_proof = native_push_proof_fixture(
            sha, source_tree="e" * 40, workflow_blob="f" * 40
        )
        with tempfile.TemporaryDirectory() as temp:
            event_path = Path(temp) / "event.json"
            event_path.write_text(json.dumps(event), encoding="utf-8")
            out_dir = Path(temp) / "plan"

            class FakeApi:
                def __init__(self):
                    self.reads = []

                def get(self, path, *, optional=False):
                    self.reads.append(path)
                    if path == "/git/ref/heads/master":
                        return {"object": {"sha": sha}}
                    if path == f"/commits/{sha}/pulls?per_page=100":
                        return [pr]
                    if path == f"/contents/.project-version?ref={before}":
                        return {
                            "type": "file",
                            "path": ".project-version",
                            "encoding": "base64",
                            "content": base64.b64encode(
                                f"{version_before}\n".encode()
                            ).decode(),
                        }
                    raise AssertionError(f"release state queried before notes validation: {path}")

                def request(self, method, path):
                    raise AssertionError(f"unexpected API request before notes validation: {method} {path}")

            api = FakeApi()

            def fake_git(command, **_):
                if command[1:] == ["rev-parse", "HEAD"]:
                    stdout = f"{sha}\n"
                elif command[1:] == ["show", "-s", "--format=%P", sha]:
                    stdout = f"{before} {head_sha}\n"
                else:
                    raise AssertionError(f"unexpected git command: {command}")
                return type("Result", (), {"stdout": stdout})()

            def fake_git_bytes(revision, path):
                if path == ".project-version":
                    return f"{version_after}\n".encode()
                if path == "CHANGELOG.md":
                    return valid_release_notes(version_after).replace(
                        "- Release behavior.", "- TODO"
                    ).encode()
                raise AssertionError(f"unexpected source read: {revision}:{path}")

            env = {
                "GITHUB_REPOSITORY": release.REPOSITORY,
                "GITHUB_EVENT_NAME": "workflow_run",
                "GITHUB_SHA": sha,
                "GITHUB_REF": "refs/heads/master",
                "GITHUB_TOKEN": "offline-test-token",
                "GITHUB_OUTPUT": "",
            }
            with (
                mock.patch.dict(os.environ, env, clear=True),
                mock.patch.object(release, "GitHub", return_value=api),
                mock.patch.object(release.subprocess, "run", side_effect=fake_git),
                mock.patch.object(release, "git_bytes", side_effect=fake_git_bytes),
                mock.patch.object(release, "git_tree_sha", return_value="e" * 40),
                mock.patch.object(release, "git_blob_sha", return_value="f" * 40),
                mock.patch.object(
                    release,
                    "fetch_native_push_qualification_proof",
                    return_value=native_proof,
                ),
                mock.patch.object(
                    release,
                    "fetch_fast_push_qualification_proof",
                    return_value=fast_push_proof_fixture(sha),
                ),
            ):
                assert_reason(
                    self,
                    "RELEASE_NOTES_SECTION_INVALID",
                    lambda: release.prepare(
                        argparse.Namespace(event=str(event_path), out_dir=str(out_dir))
                    ),
                )
            self.assertFalse(out_dir.exists())
            self.assertFalse(
                any(
                    route.startswith(("/releases", "/git/ref/tags", "/immutable-releases"))
                    for route in api.reads
                )
            )

    def test_prepare_queries_release_without_tag_and_refuses_before_planning(self):
        _, sha, before, head_sha, pr = promotion_fixture()
        event = native_push_event_fixture(sha)
        version_before, version_after = "v1.2.2", "v1.2.3"
        native_proof = native_push_proof_fixture(
            sha, source_tree="e" * 40, workflow_blob="f" * 40
        )
        with tempfile.TemporaryDirectory() as temp:
            event_path = Path(temp) / "event.json"
            event_path.write_text(json.dumps(event), encoding="utf-8")
            out_dir = Path(temp) / "plan"

            class FakeReadApi:
                def __init__(self):
                    self.reads = []

                def get(self, path, *, optional=False):
                    self.reads.append(path)
                    if path == "/git/ref/heads/master":
                        return {"object": {"sha": sha}}
                    if path == f"/commits/{sha}/pulls?per_page=100":
                        return [pr]
                    if path == f"/contents/.project-version?ref={before}":
                        return {
                            "type": "file",
                            "path": ".project-version",
                            "encoding": "base64",
                            "content": base64.b64encode(
                                f"{version_before}\n".encode()
                            ).decode(),
                        }
                    if path == "/releases/latest":
                        return {"tag_name": version_before}
                    if path == f"/git/ref/tags/{version_after}":
                        return None
                    if path == f"/releases/tags/{version_after}":
                        return {"tag_name": version_after, "draft": True}
                    raise AssertionError(f"unexpected API read: {path}")

                def request(self, method, path):
                    self.reads.append(path)
                    if (method, path) == ("GET", "/immutable-releases"):
                        return 200, {"enabled": True}
                    if (method, path) == ("GET", f"/releases/tags/{version_after}"):
                        return 200, {"tag_name": version_after, "draft": True}
                    raise AssertionError(f"unexpected API request: {method} {path}")

            api = FakeReadApi()

            def fake_git(command, **_):
                if command[1:] == ["rev-parse", "HEAD"]:
                    stdout = f"{sha}\n"
                elif command[1:] == ["show", "-s", "--format=%P", sha]:
                    stdout = f"{before} {head_sha}\n"
                else:
                    raise AssertionError(f"unexpected git command: {command}")
                return type("Result", (), {"stdout": stdout})()

            def fake_git_bytes(revision, path):
                if path == ".project-version":
                    return f"{version_after}\n".encode()
                if path == "CHANGELOG.md":
                    return valid_release_notes(version_after).encode()
                if path in release.ASSET_PATHS.values():
                    return b"candidate installer"
                raise AssertionError(f"unexpected source read: {revision}:{path}")

            env = {
                "GITHUB_REPOSITORY": release.REPOSITORY,
                "GITHUB_EVENT_NAME": "workflow_run",
                "GITHUB_SHA": sha,
                "GITHUB_REF": "refs/heads/master",
                "GITHUB_TOKEN": "offline-test-token",
                "GITHUB_OUTPUT": "",
            }
            with (
                mock.patch.dict(os.environ, env),
                mock.patch.object(release, "GitHub", return_value=api),
                mock.patch.object(release.subprocess, "run", side_effect=fake_git),
                mock.patch.object(release, "git_bytes", side_effect=fake_git_bytes),
                mock.patch.object(release, "git_tree_sha", return_value="e" * 40),
                mock.patch.object(release, "git_blob_sha", return_value="f" * 40),
                mock.patch.object(
                    release,
                    "fetch_native_push_qualification_proof",
                    return_value=native_proof,
                ),
                mock.patch.object(
                    release,
                    "fetch_fast_push_qualification_proof",
                    return_value=fast_push_proof_fixture(sha),
                ),
                mock.patch.object(
                    release,
                    "verify_opencode_release_compatibility",
                    return_value=(
                        {
                            "version": "2.4.4",
                            "tag": "v2.4.4",
                            "npm_integrity": npm_opencode_manifest("2.4.4")["dist"]["integrity"],
                        },
                        native_proof,
                    ),
                ),
                mock.patch.object(
                    release,
                    "_fetch_active_master_rules",
                    side_effect=[
                        master_release_rules_fixture(approvals=True),
                        master_release_rules_fixture(),
                    ],
                ) as rules_read,
                mock.patch.object(
                    release,
                    "_fetch_public_pull_request",
                    return_value=release_pr_detail_fixture(pr),
                ) as pr_read,
                mock.patch.object(
                    release,
                    "_fetch_public_pull_request_reviews",
                    return_value=[release_review_fixture(commit_id=head_sha)],
                ) as reviews_read,
            ):
                assert_reason(
                    self,
                    "MASTER_RELEASE_APPROVAL_POLICY_INVALID",
                    lambda: release.prepare(
                        argparse.Namespace(event=str(event_path), out_dir=str(out_dir))
                    ),
                )
                self.assertFalse(out_dir.exists())
                pr_read.assert_not_called()
                reviews_read.assert_not_called()
                self.assertFalse(
                    any(
                        route.startswith(("/releases", "/git/ref/tags"))
                        for route in api.reads
                    )
                )
                api.reads.clear()
                assert_reason(
                    self,
                    "RELEASE_WITHOUT_TAG",
                    lambda: release.prepare(
                        argparse.Namespace(event=str(event_path), out_dir=str(out_dir))
                    ),
                )

            self.assertEqual(rules_read.call_count, 2)
            pr_read.assert_called_once_with(12, opener=None)
            reviews_read.assert_called_once_with(12, opener=None)
            self.assertIn(f"/releases/tags/{version_after}", api.reads)
            self.assertFalse(out_dir.exists())

    def test_prepare_marks_matching_tag_without_public_release_as_provisional(self):
        _, sha, before, head_sha, pr = promotion_fixture()
        event = native_push_event_fixture(sha)
        version_before, version_after = "v1.2.2", "v1.2.3"
        native_proof = native_push_proof_fixture(
            sha, source_tree="e" * 40, workflow_blob="f" * 40
        )
        tag_ref = {
            "ref": f"refs/tags/{version_after}",
            "object": {"type": "tag", "sha": "f" * 40},
        }
        tag_object = {
            "tag": version_after,
            "message": release.tag_message(version_after, sha),
            "tagger": {"name": release.BOT_NAME, "email": release.BOT_EMAIL},
            "object": {"type": "commit", "sha": sha},
        }
        with tempfile.TemporaryDirectory() as temp:
            event_path = Path(temp) / "event.json"
            event_path.write_text(json.dumps(event), encoding="utf-8")
            out_dir = Path(temp) / "plan"
            output_path = Path(temp) / "github-output"

            class FakeReadApi:
                def __init__(self):
                    self.reads = []

                def get(self, path, *, optional=False):
                    self.reads.append(path)
                    if path == "/git/ref/heads/master":
                        return {"object": {"sha": sha}}
                    if path == f"/commits/{sha}/pulls?per_page=100":
                        return [pr]
                    if path == f"/contents/.project-version?ref={before}":
                        return {
                            "type": "file",
                            "path": ".project-version",
                            "encoding": "base64",
                            "content": base64.b64encode(
                                f"{version_before}\n".encode()
                            ).decode(),
                        }
                    if path == "/releases/latest":
                        return {"tag_name": version_before}
                    if path == f"/git/ref/tags/{version_after}":
                        return tag_ref
                    if path == f"/git/tags/{'f' * 40}":
                        return tag_object
                    if path == f"/releases/tags/{version_after}":
                        return None
                    raise AssertionError(f"unexpected API read: {path}")

                def request(self, method, path):
                    self.reads.append(path)
                    if (method, path) == ("GET", "/immutable-releases"):
                        return 200, {"enabled": True}
                    if (method, path) == ("GET", f"/releases/tags/{version_after}"):
                        raise release.ApiError(404, path)
                    raise AssertionError(f"unexpected API request: {method} {path}")

            api = FakeReadApi()

            def fake_git(command, **_):
                if command[1:] == ["rev-parse", "HEAD"]:
                    stdout = f"{sha}\n"
                elif command[1:] == ["show", "-s", "--format=%P", sha]:
                    stdout = f"{before} {head_sha}\n"
                else:
                    raise AssertionError(f"unexpected git command: {command}")
                return type("Result", (), {"stdout": stdout})()

            def fake_git_bytes(revision, path):
                if path == ".project-version":
                    return f"{version_after}\n".encode()
                if path == "CHANGELOG.md":
                    return valid_release_notes(version_after).encode()
                if path in release.ASSET_PATHS.values():
                    return b"candidate installer"
                raise AssertionError(f"unexpected source read: {revision}:{path}")

            env = {
                "GITHUB_REPOSITORY": release.REPOSITORY,
                "GITHUB_EVENT_NAME": "workflow_run",
                "GITHUB_SHA": sha,
                "GITHUB_REF": "refs/heads/master",
                "GITHUB_TOKEN": "offline-test-token",
                "GITHUB_OUTPUT": str(output_path),
            }
            with (
                mock.patch.dict(os.environ, env, clear=True),
                mock.patch.object(release, "GitHub", return_value=api),
                mock.patch.object(release.subprocess, "run", side_effect=fake_git),
                mock.patch.object(release, "git_bytes", side_effect=fake_git_bytes),
                mock.patch.object(release, "git_tree_sha", return_value="e" * 40),
                mock.patch.object(release, "git_blob_sha", return_value="f" * 40),
                mock.patch.object(
                    release,
                    "fetch_native_push_qualification_proof",
                    return_value=native_proof,
                ),
                mock.patch.object(
                    release,
                    "fetch_fast_push_qualification_proof",
                    return_value=fast_push_proof_fixture(sha),
                ),
                mock.patch.object(
                    release,
                    "verify_opencode_release_compatibility",
                    return_value=(
                        {
                            "version": "2.4.4",
                            "tag": "v2.4.4",
                            "npm_integrity": npm_opencode_manifest("2.4.4")["dist"]["integrity"],
                        },
                        native_proof,
                    ),
                ) as verify_compatibility,
                mock.patch.object(release, "_verify_release_admission") as admission,
            ):
                release.prepare(
                    argparse.Namespace(event=str(event_path), out_dir=str(out_dir))
                )

            verify_compatibility.assert_called_once_with(
                sha, "e" * 40, version_after, native_proof=native_proof
            )
            admission.assert_called_once_with(pr, sha, [before, head_sha])
            outputs = dict(
                line.split("=", 1)
                for line in output_path.read_text(encoding="utf-8").splitlines()
            )
            self.assertEqual(outputs["mode"], "provisional")
            self.assertNotIn("release_id", outputs)
            self.assertEqual(outputs["opencode_runtime_version"], "2.4.4")
            self.assertEqual(outputs["opencode_runtime_tag"], "v2.4.4")
            self.assertEqual(
                outputs["opencode_runtime_npm_integrity"],
                npm_opencode_manifest("2.4.4")["dist"]["integrity"],
            )
            self.assertEqual(outputs["native_proof_run_id"], "12345")
            self.assertEqual(outputs["native_proof_attempt"], "2")
            self.assertEqual(outputs["native_proof_source_sha"], sha)
            self.assertEqual(outputs["native_proof_source_tree"], "e" * 40)
            self.assertEqual(outputs["native_proof_workflow_blob"], "f" * 40)
            self.assertEqual(outputs["fast_proof_run_id"], "54321")
            self.assertEqual(outputs["fast_proof_attempt"], "3")
            self.assertEqual(outputs["fast_proof_workflow_id"], "987654")
            self.assertEqual(outputs["fast_proof_source_sha"], sha)
            self.assertIn(f"/releases/tags/{version_after}", api.reads)

    def test_tag_guard_refuses_release_without_ref_before_any_write(self):
        version = "v1.2.3"
        sha = "a" * 40
        root_path = f"/repos/{release.REPOSITORY}"
        tag_path = f"/git/ref/tags/{version}"
        release_path = f"/releases/tags/{version}"
        calls = []

        def fake_urlopen(request, timeout):
            path = urllib.parse.urlparse(request.full_url).path.removeprefix(root_path)
            method = request.get_method()
            calls.append((method, path))
            if (method, path) == ("GET", "/immutable-releases"):
                return FakeResponse({"enabled": True})
            if (method, path) == ("GET", "/git/ref/heads/master"):
                return FakeResponse({"object": {"sha": sha}})
            if (method, path) == ("GET", tag_path):
                raise urllib.error.HTTPError(request.full_url, 404, "Not Found", None, None)
            if (method, path) == ("GET", release_path):
                return FakeResponse({"tag_name": version, "draft": True})
            raise AssertionError(f"unexpected API operation: {method} {path}")

        env = {
            "REPOSITORY": release.REPOSITORY,
            "GITHUB_TOKEN": "offline-test-token",
            "RELEASE_VERSION": version,
            "RELEASE_SHA": sha,
            "RELEASE_MODE": "create",
            "OPENCODE_RUNTIME_VERSION": "2.4.4",
            "OPENCODE_RUNTIME_TAG": "v2.4.4",
            "OPENCODE_RUNTIME_NPM_INTEGRITY": npm_opencode_manifest("2.4.4")["dist"]["integrity"],
            "NATIVE_PROOF_RUN_ID": "12345",
            "NATIVE_PROOF_ATTEMPT": "2",
            "NATIVE_PROOF_SOURCE_SHA": sha,
            "NATIVE_PROOF_SOURCE_TREE": "b" * 40,
            "NATIVE_PROOF_WORKFLOW_BLOB": "c" * 40,
            "FAST_PROOF_RUN_ID": "54321",
            "FAST_PROOF_ATTEMPT": "3",
            "FAST_PROOF_WORKFLOW_ID": "987654",
            "FAST_PROOF_SOURCE_SHA": sha,
            "OLYMPUS_RELEASE_IMMUTABILITY_CONFIRMED": "",
        }
        with mock.patch.dict(os.environ, env), mock.patch(
            "urllib.request.urlopen", side_effect=fake_urlopen
        ), mock.patch("urllib.request.build_opener", return_value=mock.Mock(open=fake_urlopen)):
            with self.assertRaisesRegex(SystemExit, "RELEASE_WITHOUT_TAG"):
                exec(compile(extract_tag_guard_script(), "release.yml:tag-guard", "exec"), {})

        self.assertIn(("GET", release_path), calls)
        self.assertLess(calls.index(("GET", tag_path)), calls.index(("GET", release_path)))
        self.assertFalse(any(method == "POST" for method, _ in calls), calls)

    def test_stale_runtime_blocks_tag_creation_before_the_first_write(self):
        version, sha = "v1.2.3", "a" * 40
        api_root = f"/repos/{release.REPOSITORY}"
        tag_path, release_path = f"/git/ref/tags/{version}", f"/releases/tags/{version}"
        calls = []

        def fake_urlopen(request, timeout):
            parsed = urllib.parse.urlparse(request.full_url)
            if parsed.netloc == "api.github.com" and parsed.path == "/repos/anomalyco/opencode/releases":
                return FakeUrlResponse([opencode_release("v2.4.5")], request.full_url)
            if (
                parsed.netloc == "api.github.com"
                and parsed.path == "/repos/anomalyco/opencode/releases/tags/v2.4.5"
            ):
                return FakeUrlResponse(opencode_release("v2.4.5"), request.full_url)
            if parsed.netloc == "registry.npmjs.org":
                return FakeUrlResponse(npm_opencode_manifest("2.4.5"), request.full_url)
            route = parsed.path.removeprefix(api_root)
            method = request.get_method()
            calls.append((method, route))
            if (method, route) == ("GET", "/immutable-releases"):
                return FakeResponse({"enabled": True})
            if (method, route) == ("GET", "/git/ref/heads/master"):
                return FakeResponse({"object": {"sha": sha}})
            if (method, route) in (("GET", tag_path), ("GET", release_path)):
                raise urllib.error.HTTPError(request.full_url, 404, "Not Found", None, None)
            if (method, route) == ("GET", "/releases/latest"):
                return FakeResponse({"tag_name": "v1.2.2"})
            if method == "GET" and route == "/releases":
                return FakeResponse([])
            raise AssertionError(f"unexpected API operation: {method} {route}")

        env = {
            "REPOSITORY": release.REPOSITORY,
            "GITHUB_TOKEN": "offline-test-token",
            "RELEASE_VERSION": version,
            "RELEASE_SHA": sha,
            "RELEASE_MODE": "create",
            "OPENCODE_RUNTIME_VERSION": "2.4.4",
            "OPENCODE_RUNTIME_TAG": "v2.4.4",
            "OPENCODE_RUNTIME_NPM_INTEGRITY": npm_opencode_manifest("2.4.4")["dist"]["integrity"],
            "NATIVE_PROOF_RUN_ID": "12345",
            "NATIVE_PROOF_ATTEMPT": "2",
            "NATIVE_PROOF_SOURCE_SHA": sha,
            "NATIVE_PROOF_SOURCE_TREE": "b" * 40,
            "NATIVE_PROOF_WORKFLOW_BLOB": "c" * 40,
            "FAST_PROOF_RUN_ID": "54321",
            "FAST_PROOF_ATTEMPT": "3",
            "FAST_PROOF_WORKFLOW_ID": "987654",
            "FAST_PROOF_SOURCE_SHA": sha,
            "OLYMPUS_RELEASE_IMMUTABILITY_CONFIRMED": "",
        }
        timer = FakeSignalTimer()
        with (
            mock.patch.dict(os.environ, env),
            mock.patch("urllib.request.urlopen", side_effect=fake_urlopen),
            mock.patch("urllib.request.build_opener", return_value=mock.Mock(open=fake_urlopen)),
            mock.patch("signal.SIGALRM", FakeSignalTimer.SIGALRM, create=True),
            mock.patch("signal.ITIMER_REAL", FakeSignalTimer.ITIMER_REAL, create=True),
            mock.patch("signal.getsignal", side_effect=timer.getsignal, create=True),
            mock.patch("signal.getitimer", side_effect=timer.getitimer, create=True),
            mock.patch("signal.signal", side_effect=timer.signal, create=True),
            mock.patch("signal.setitimer", side_effect=timer.setitimer, create=True),
        ):
            with self.assertRaisesRegex(SystemExit, "OPENCODE_RELEASE_TARGET_STALE"):
                exec(compile(extract_tag_guard_script(), "release.yml:tag-guard", "exec"), {})

        self.assertTrue(calls)
        self.assertFalse(any(method in ("POST", "PATCH", "DELETE") for method, _ in calls), calls)
        self.assertEqual(timer.timer, (0.0, 0.0))
        self.assertIs(timer.handler, timer.initial_handler)


class FakeDraftApi:
    def __init__(
        self,
        version,
        sha,
        body,
        contents,
        *,
        existing_release=None,
        list_pages=None,
        tag_present=True,
    ):
        self.version = version
        self.sha = sha
        self.body = body
        self.contents = contents
        self.tag_sha = "f" * 40
        self.tag_target_sha = sha
        self.master_sha = sha
        self.release = existing_release
        self.list_pages = list_pages
        self.tag_present = tag_present
        self.ref_visibility_delay = 0
        self.calls = []
        self.patch_ids = []
        self.fail_next_mutation = None
        self.signal_timer = None

    def response(self, payload):
        return FakeResponse(payload)

    def not_found(self, request):
        raise urllib.error.HTTPError(request.full_url, 404, "Not Found", None, None)

    def urlopen(self, request, timeout):
        parsed = urllib.parse.urlparse(request.full_url)
        prefix = f"/repos/{release.REPOSITORY}"
        route = parsed.path.removeprefix(prefix)
        query = urllib.parse.parse_qs(parsed.query)
        method = request.get_method()
        self.calls.append((method, parsed.netloc, route, query, request.data))

        if parsed.netloc == "api.github.com":
            if (
                method in ("POST", "PATCH", "DELETE")
                and self.signal_timer is not None
                and (
                    self.signal_timer.timer != (0.0, 0.0)
                    or self.signal_timer.handler is not self.signal_timer.initial_handler
                )
            ):
                raise AssertionError("public metadata timer remained active during a write")
            if method in ("POST", "PATCH", "DELETE") and self.fail_next_mutation == (method, route):
                self.fail_next_mutation = None
                raise urllib.error.HTTPError(
                    request.full_url, 503, "Unavailable", None, None
                )
            if method == "GET" and route == "/immutable-releases":
                return self.response({"enabled": True})
            if method == "GET" and route == "/git/ref/heads/master":
                return self.response({"object": {"sha": self.master_sha}})
            if method == "GET" and route == f"/git/ref/tags/{self.version}":
                if not self.tag_present:
                    return self.not_found(request)
                if self.ref_visibility_delay:
                    self.ref_visibility_delay -= 1
                    return self.not_found(request)
                return self.response({
                    "ref": f"refs/tags/{self.version}",
                    "object": {"type": "tag", "sha": self.tag_sha},
                })
            if method == "GET" and route == f"/git/tags/{self.tag_sha}":
                return self.response({
                    "tag": self.version,
                    "message": release.tag_message(self.version, self.sha),
                    "tagger": {"name": release.BOT_NAME, "email": release.BOT_EMAIL},
                    "object": {"type": "commit", "sha": self.tag_target_sha},
                })
            if method == "GET" and route.startswith("/contents/"):
                name = urllib.parse.unquote(route.rsplit("/", 1)[-1])
                if query.get("ref") != [self.sha] or name not in self.contents:
                    raise AssertionError(f"unexpected content request: {route} {query}")
                return self.response({
                    "type": "file",
                    "encoding": "base64",
                    "content": base64.b64encode(self.contents[name]).decode("ascii"),
                })
            if method == "GET" and route == f"/releases/tags/{self.version}":
                return self.not_found(request)
            if method == "POST" and route == "/git/tags":
                return self.response({"sha": self.tag_sha})
            if method == "POST" and route == "/git/refs":
                self.tag_present = True
                return self.response({
                    "ref": f"refs/tags/{self.version}",
                    "object": {"type": "tag", "sha": self.tag_sha},
                })
            if method == "GET" and route == "/releases":
                page = int(query["page"][0])
                if self.list_pages is not None:
                    return self.response(self.list_pages.get(page, []))
                return self.response([self.release] if self.release is not None else [])
            if method == "POST" and route == "/releases":
                if self.release is not None:
                    raise AssertionError("draft create would duplicate an existing release")
                payload = json.loads(request.data)
                self.release = {
                    "id": 456,
                    **payload,
                    "author": {"login": release.BOT_NAME},
                    "published_at": None,
                    "assets": [],
                    "upload_url": (
                        f"https://uploads.github.com/repos/{release.REPOSITORY}"
                        "/releases/456/assets{?name,label}"
                    ),
                }
                return self.response(self.release)
            if method == "GET" and route == "/releases/latest":
                if self.release is not None and self.release.get("draft") is False:
                    return self.response(self.release)
                return self.not_found(request)
            if method == "GET" and re.fullmatch(r"/releases/[0-9]+", route):
                if self.release is None:
                    return self.not_found(request)
                return self.response(self.release)
            if method == "PATCH" and re.fullmatch(r"/releases/[0-9]+", route):
                requested_id = int(route.rsplit("/", 1)[-1])
                self.patch_ids.append(requested_id)
                if self.release is None or requested_id != self.release.get("id"):
                    return self.not_found(request)
                payload = json.loads(request.data)
                if payload != {"draft": False, "make_latest": "true"}:
                    raise AssertionError(f"unexpected publish payload: {payload}")
                self.release.update({
                    "draft": False,
                    "immutable": True,
                    "published_at": "2026-01-01T00:00:00Z",
                })
                return self.response(self.release)

        if parsed.netloc == "uploads.github.com" and method == "POST":
            match = re.fullmatch(r"/releases/([0-9]+)/assets", route)
            if match is None or self.release is None or int(match.group(1)) != self.release.get("id"):
                return self.not_found(request)
            name = query.get("name", [None])[0]
            if name not in self.contents or request.data != self.contents[name]:
                raise AssertionError(f"unexpected upload: {name}")
            asset = {
                "name": name,
                "digest": "sha256:" + release.sha256(request.data),
                "size": len(request.data),
            }
            self.release["assets"].append(asset)
            return self.response(asset)

        raise AssertionError(f"unexpected API operation: {method} {parsed.netloc}{route} {query}")


class DraftReleaseWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.version = "v1.2.3"
        self.sha = "a" * 40
        self.runtime_tag = "v2.4.4"
        self.runtime_version = "2.4.4"
        self.proof_runtime_version = "2.4.4"
        self.proof_runtime_tag = "v2.4.4"
        self.proof_runtime_integrity = npm_opencode_manifest("2.4.4")["dist"]["integrity"]
        self.proof_source_sha = self.sha
        self.proof_source_tree = "d" * 40
        self.proof_workflow_blob = "e" * 40
        self.remote_source_tree = self.proof_source_tree
        self.remote_workflow_blob = self.proof_workflow_blob
        self.proof_run_overrides = {}
        self.proof_jobs_override = None
        self.runtime_versions = None
        self.runtime_npm_manifest = None
        self.fast_workflow_metadata = {
            "id": 987654,
            "path": release.FAST_WORKFLOW_PATH,
        }
        self.fast_workflow_metadata_unavailable = False
        self.native_proof_run_forbidden = False
        self.public_calls = []
        self.public_http_failures = []
        self.runtime_metadata_calls = []
        self.runtime_timeouts = []
        self.public_clock = {"now": 0.0}
        self.public_elapsed = 0.0
        self.runtime_slow_body = False
        self.slow_body_response = None
        self.signal_timer = None
        self.script_output = ""
        self.tag_script = extract_tag_guard_script()
        self.body = "reviewed release notes\n"
        self.contents = {
            "install-olympus.ps1": b"windows installer",
            "install-olympus.sh": b"linux installer",
        }
        self.expected = {
            name: {
                "sha256": release.sha256(content),
                "size": len(content),
            }
            for name, content in self.contents.items()
        }
        self.draft_script = extract_release_job_script("draft")
        self.publish_script = extract_release_job_script("publish")

    def make_draft(self, *, release_id=456, target_sha=None, assets=None):
        return {
            "id": release_id,
            "tag_name": self.version,
            "target_commitish": self.sha if target_sha is None else target_sha,
            "name": self.version,
            "body": self.body,
            "draft": True,
            "prerelease": False,
            "author": {"login": release.BOT_NAME},
            "published_at": None,
            "assets": list(assets or []),
            "upload_url": (
                f"https://uploads.github.com/repos/{release.REPOSITORY}"
                f"/releases/{release_id}/assets{{?name,label}}"
            ),
        }

    def env(self, output=None, *, mode="provisional", release_id="456"):
        values = {
            "REPOSITORY": release.REPOSITORY,
            "GITHUB_TOKEN": "offline-test-token",
            "RELEASE_VERSION": self.version,
            "RELEASE_SHA": self.sha,
            "RELEASE_MODE": mode,
            "RELEASE_BODY_B64": base64.b64encode(self.body.encode()).decode(),
            "RELEASE_BODY_SHA256": release.sha256(self.body.encode()),
            "RELEASE_PS1_SHA256": self.expected["install-olympus.ps1"]["sha256"],
            "RELEASE_SH_SHA256": self.expected["install-olympus.sh"]["sha256"],
            "RELEASE_PS1_SIZE": str(self.expected["install-olympus.ps1"]["size"]),
            "RELEASE_SH_SIZE": str(self.expected["install-olympus.sh"]["size"]),
            "OPENCODE_RUNTIME_VERSION": self.proof_runtime_version,
            "OPENCODE_RUNTIME_TAG": self.proof_runtime_tag,
            "OPENCODE_RUNTIME_NPM_INTEGRITY": self.proof_runtime_integrity,
            "NATIVE_PROOF_RUN_ID": "12345",
            "NATIVE_PROOF_ATTEMPT": "2",
            "NATIVE_PROOF_SOURCE_SHA": self.proof_source_sha,
            "NATIVE_PROOF_SOURCE_TREE": self.proof_source_tree,
            "NATIVE_PROOF_WORKFLOW_BLOB": self.proof_workflow_blob,
            "FAST_PROOF_RUN_ID": "54321",
            "FAST_PROOF_ATTEMPT": "3",
            "FAST_PROOF_WORKFLOW_ID": "987654",
            "FAST_PROOF_SOURCE_SHA": self.sha,
            "OLYMPUS_RELEASE_IMMUTABILITY_CONFIRMED": "true",
            "RELEASE_ID": release_id,
        }
        if output is not None:
            values["GITHUB_OUTPUT"] = str(output)
        return values

    def run_script(self, script, api, env):
        proof_run, proof_jobs, _ = native_proof_fixture(
            source_sha=self.proof_source_sha,
            source_tree=self.proof_source_tree,
            workflow_blob=self.proof_workflow_blob,
            runtime_version=self.proof_runtime_version,
            runtime_tag=self.proof_runtime_tag,
            runtime_integrity=self.proof_runtime_integrity,
            run_id=12345,
            attempt=2,
            event="push",
            branch="master",
        )
        if self.proof_jobs_override is not None:
            proof_jobs = self.proof_jobs_override
        # Keep discovery canonical while independently exercising the detail
        # endpoint's identity recheck, including later PR associations.
        if "pull_requests" in self.proof_run_overrides:
            proof_run["pull_requests"] = self.proof_run_overrides["pull_requests"]
        proof_run_details = {**proof_run, **self.proof_run_overrides}
        fast_run, fast_jobs = fast_workflow_run_fixture(self.sha)
        runtime_versions = iter(self.runtime_versions or ())
        active_runtime = {"version": self.runtime_version}
        self.public_calls = []
        self.runtime_metadata_calls = []
        self.runtime_timeouts = []
        output = io.StringIO()
        self.signal_timer = FakeSignalTimer()
        api.signal_timer = self.signal_timer

        def fake_open(request, timeout):
            headers = {
                key.casefold(): value
                for key, value in request.header_items()
            }
            parsed = urllib.parse.urlparse(request.full_url)
            prefix = f"/repos/{release.REPOSITORY}/"
            proof_metadata = parsed.netloc == "api.github.com" and (
                parsed.path.startswith(prefix + "actions/")
                or parsed.path.startswith(prefix + "git/commits/")
                or parsed.path == prefix + "contents/.github/workflows/native-permission-api.yml"
            )
            if proof_metadata:
                self.assertEqual(request.get_method(), "GET")
                self.assertEqual(headers.get("authorization"), f"Bearer {env['GITHUB_TOKEN']}")
                self.assertNotIn("authorization", {key.casefold() for key in request.headers})
            elif "authorization" in headers:
                self.assertIn(parsed.netloc, ("api.github.com", "uploads.github.com"))
                return api.urlopen(request, timeout)
            query = urllib.parse.parse_qs(parsed.query)
            self.public_calls.append(parsed.path)
            if parsed.path == "/%40opencode%2fcli/latest":
                self.runtime_metadata_calls.append(parsed.path)
                self.runtime_timeouts.append(timeout)
                if self.public_elapsed:
                    self.public_clock["now"] += self.public_elapsed
                    self.public_elapsed = 0.0
                if self.public_http_failures:
                    status, response_headers = self.public_http_failures.pop(0)
                    raise urllib.error.HTTPError(
                        request.full_url, status, "offline fixture", response_headers, None
                    )
            if parsed.path == (
                f"/repos/{release.REPOSITORY}/actions/workflows/fast.yml"
            ):
                if self.fast_workflow_metadata_unavailable:
                    raise urllib.error.HTTPError(
                        request.full_url, 503, "Unavailable", None, None
                    )
                payload = self.fast_workflow_metadata
            elif parsed.path == f"/repos/{release.REPOSITORY}/actions/runs":
                self.assertEqual(
                    query,
                    {
                        "branch": ["master"],
                        "event": ["push"],
                        "head_sha": [self.sha],
                        "per_page": ["100"],
                        "page": ["1"],
                    },
                )
                payload = {"total_count": 1, "workflow_runs": [fast_run]}
            elif parsed.path.endswith("/actions/runs/54321/attempts/3/jobs"):
                self.assertEqual(
                    query, {"per_page": ["100"], "page": ["1"]}
                )
                payload = {"total_count": len(fast_jobs), "jobs": fast_jobs}
            elif parsed.path.endswith("/actions/runs/54321"):
                payload = fast_run
            elif parsed.path.endswith("/actions/runs/12345"):
                if self.native_proof_run_forbidden:
                    raise urllib.error.HTTPError(
                        request.full_url, 403, "Forbidden", None, None
                    )
                payload = proof_run_details
            elif parsed.path.endswith("/actions/runs/12345/attempts/2/jobs"):
                self.assertEqual(
                    query, {"per_page": ["100"], "page": ["1"]}
                )
                payload = {"total_count": len(proof_jobs), "jobs": proof_jobs}
            elif parsed.path.endswith("/git/commits/" + self.proof_source_sha):
                payload = {
                    "sha": self.proof_source_sha,
                    "tree": {"sha": self.remote_source_tree},
                }
            elif parsed.path.endswith("/git/commits/" + self.sha):
                payload = {
                    "sha": self.sha,
                    "tree": {"sha": self.remote_source_tree},
                }
            elif parsed.path.endswith("/contents/.github/workflows/native-permission-api.yml"):
                self.assertEqual(query, {"ref": [self.proof_source_sha]})
                payload = {"type": "file", "sha": self.remote_workflow_blob}
            elif parsed.path == "/%40opencode%2fcli/latest":
                self.assertNotIn("authorization", headers)
                active_runtime["version"] = next(runtime_versions, self.runtime_version)
                payload = (
                    self.runtime_npm_manifest
                    if self.runtime_npm_manifest is not None
                    else npm_opencode_manifest(active_runtime["version"])
                )
                if self.runtime_slow_body:
                    self.runtime_slow_body = False
                    self.slow_body_response = FakeSlowBodyUrlResponse(
                        payload, request.full_url, self.signal_timer, self.public_clock
                    )
                    return self.slow_body_response
            else:
                raise AssertionError(f"unexpected unauthenticated request: {request.full_url}")
            return FakeUrlResponse(payload, request.full_url)

        try:
            with (
                mock.patch.dict(os.environ, env, clear=True),
                mock.patch("urllib.request.urlopen", side_effect=fake_open),
                mock.patch("urllib.request.build_opener", return_value=mock.Mock(open=fake_open)),
                mock.patch("signal.SIGALRM", FakeSignalTimer.SIGALRM, create=True),
                mock.patch("signal.ITIMER_REAL", FakeSignalTimer.ITIMER_REAL, create=True),
                mock.patch(
                    "signal.getsignal", side_effect=self.signal_timer.getsignal, create=True
                ),
                mock.patch(
                    "signal.getitimer", side_effect=self.signal_timer.getitimer, create=True
                ),
                mock.patch("signal.signal", side_effect=self.signal_timer.signal, create=True),
                mock.patch(
                    "signal.setitimer", side_effect=self.signal_timer.setitimer, create=True
                ),
                redirect_stdout(output),
            ):
                exec(compile(script, "release.yml:embedded-job", "exec"), {})
        finally:
            self.script_output = output.getvalue()

    def assert_no_release_writes(self, api):
        writes = [
            (method, route)
            for method, _, route, _, _ in api.calls
            if method in ("POST", "PATCH", "DELETE")
        ]
        self.assertEqual(writes, [])

    def retry_writer_cases(self):
        assets = [
            {
                "name": name,
                "digest": f"sha256:{item['sha256']}",
                "size": item["size"],
            }
            for name, item in self.expected.items()
        ]
        return (
            (
                "tag",
                self.tag_script,
                FakeDraftApi(
                    self.version, self.sha, self.body, self.contents, tag_present=False
                ),
                self.env(mode="create"),
            ),
            (
                "draft",
                self.draft_script,
                FakeDraftApi(self.version, self.sha, self.body, self.contents),
                self.env(mode="create"),
            ),
            (
                "publish",
                self.publish_script,
                FakeDraftApi(
                    self.version,
                    self.sha,
                    self.body,
                    self.contents,
                    existing_release=self.make_draft(assets=assets),
                ),
                self.env(),
            ),
        )

    def run_retry_writer(self, script, api, env):
        if script is self.draft_script and "GITHUB_OUTPUT" not in env:
            with tempfile.TemporaryDirectory() as temp:
                return self.run_script(
                    script, api, {**env, "GITHUB_OUTPUT": str(Path(temp) / "output")}
                )
        return self.run_script(script, api, env)

    def test_created_ref_visibility_only_retries_reads(self):
        for missing in (2, 5):
            with self.subTest(missing=missing), mock.patch.object(time, "sleep") as sleep:
                _, script, api, env = self.retry_writer_cases()[0]
                api.ref_visibility_delay = missing
                if missing == 5:
                    with self.assertRaisesRegex(SystemExit, "TAG_REF_NOT_VISIBLE"):
                        self.run_retry_writer(script, api, env)
                else:
                    self.run_retry_writer(script, api, env)
                    self.assertIn("TAG_READY", self.script_output)
                self.assertEqual(sleep.call_args_list, [mock.call(n) for n in (1, 2, 4, 8)[:missing]])
                self.assertEqual([path for method, _, path, _, _ in api.calls if method != "GET"],
                                 ["/git/tags", "/git/refs"])

    def test_each_writer_recovers_rate_limited_403_on_sixth_public_get(self):
        headers = {"X-RateLimit-Remaining": "0", "Retry-After": "0"}
        for name, script, api, env in self.retry_writer_cases():
            with self.subTest(writer=name), mock.patch.object(time, "sleep"):
                self.public_http_failures = [(403, headers)] * 5
                self.run_retry_writer(script, api, env)
                self.assertEqual(len(self.runtime_metadata_calls[:6]), 6)
                self.assertIn(
                    "PUBLIC_METADATA_RETRY: OPENCODE_NPM HTTP_403 "
                    "attempt=5/6 delay=0.0s",
                    self.script_output,
                )
                writes = [
                    route for method, _, route, _, _ in api.calls
                    if method in ("POST", "PATCH", "DELETE")
                ]
                if name == "tag":
                    self.assertEqual(writes, ["/git/tags", "/git/refs"])
                elif name == "draft":
                    self.assertEqual(writes.count("/releases"), 1)
                else:
                    self.assertEqual(api.patch_ids, [456])
                self.assertEqual(self.signal_timer.timer, (0.0, 0.0))
                self.assertIs(self.signal_timer.handler, self.signal_timer.initial_handler)

    def test_each_writer_honors_in_budget_rate_limit_reset(self):
        headers = {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "100"}
        for name, script, api, env in self.retry_writer_cases():
            with (
                self.subTest(writer=name),
                mock.patch.object(time, "time", return_value=100.0),
                mock.patch.object(time, "sleep") as sleep,
            ):
                self.public_http_failures = [(403, headers)]
                self.run_retry_writer(script, api, env)
                self.assertGreaterEqual(len(self.runtime_metadata_calls), 2)
                self.assertIn(
                    "PUBLIC_METADATA_RETRY: OPENCODE_NPM HTTP_403 "
                    "attempt=1/6 delay=0.0s",
                    self.script_output,
                )
                sleep.assert_called_once_with(0.0)

    def test_each_writer_fails_plain_403_once_before_protected_write(self):
        for name, script, api, env in self.retry_writer_cases():
            with self.subTest(writer=name):
                self.public_http_failures = [(403, {})]
                with self.assertRaisesRegex(SystemExit, "OPENCODE_NPM_HTTP_403"):
                    self.run_retry_writer(script, api, env)
                self.assertEqual(len(self.runtime_metadata_calls), 1)
                self.assertNotIn("PUBLIC_METADATA_RETRY:", self.script_output)
                self.assert_no_release_writes(api)

    def test_each_writer_stops_after_six_transient_failures(self):
        for name, script, api, env in self.retry_writer_cases():
            with self.subTest(writer=name), mock.patch.object(time, "sleep") as sleep:
                self.public_http_failures = [(503, {})] * 6
                with self.assertRaisesRegex(SystemExit, "OPENCODE_NPM_HTTP_503"):
                    self.run_retry_writer(script, api, env)
                self.assertEqual(len(self.runtime_metadata_calls), 6)
                self.assertEqual(sleep.call_count, 5)
                self.assert_no_release_writes(api)

    def test_each_writer_rejects_out_of_budget_retry_after_without_sleep_or_write(self):
        headers = {"X-RateLimit-Remaining": "0", "Retry-After": "91"}
        for name, script, api, env in self.retry_writer_cases():
            with self.subTest(writer=name), mock.patch.object(time, "sleep") as sleep:
                self.public_http_failures = [(403, headers)]
                with self.assertRaisesRegex(SystemExit, "OPENCODE_NPM_HTTP_403"):
                    self.run_retry_writer(script, api, env)
                self.assertEqual(len(self.runtime_metadata_calls), 1)
                self.assertIn(
                    "PUBLIC_METADATA_RETRY_LIMIT: OPENCODE_NPM deadline",
                    self.script_output,
                )
                self.assertNotIn("91", self.script_output)
                sleep.assert_not_called()
                self.assert_no_release_writes(api)

    def test_each_writer_stops_when_a_request_exhausts_the_90_second_budget(self):
        for name, script, api, env in self.retry_writer_cases():
            self.public_clock["now"] = 0.0
            with (
                self.subTest(writer=name),
                mock.patch.object(
                    time, "monotonic", side_effect=lambda: self.public_clock["now"]
                ),
                mock.patch.object(time, "sleep") as sleep,
            ):
                self.public_http_failures = [(503, {})]
                self.public_elapsed = 91.0
                with self.assertRaisesRegex(SystemExit, "OPENCODE_NPM_HTTP_503"):
                    self.run_retry_writer(script, api, env)
                self.assertEqual(len(self.runtime_metadata_calls), 1)
                self.assertEqual(self.runtime_timeouts, [30.0])
                sleep.assert_not_called()
                self.assert_no_release_writes(api)

    def test_each_writer_interrupts_slow_success_body_before_protected_write(self):
        for name, script, api, env in self.retry_writer_cases():
            with (
                self.subTest(writer=name),
                mock.patch.object(
                    time, "monotonic", side_effect=lambda: self.public_clock["now"]
                ),
                mock.patch.object(time, "sleep") as sleep,
            ):
                self.public_clock["now"] = 0.0
                self.runtime_slow_body = True
                with self.assertRaisesRegex(SystemExit, "OPENCODE_NPM_UNAVAILABLE"):
                    self.run_retry_writer(script, api, env)
                response = self.slow_body_response
                self.assertIsNotNone(response)
                self.assertTrue(response.interrupted_while_reading)
                self.assertFalse(response.read_completed)
                self.assertEqual(len(self.runtime_metadata_calls), 1)
                self.assertIn(
                    "PUBLIC_METADATA_RETRY_LIMIT: OPENCODE_NPM deadline",
                    self.script_output,
                )
                self.assert_no_release_writes(api)
                sleep.assert_not_called()
                self.assertEqual(self.signal_timer.timer, (0.0, 0.0))
                self.assertIs(self.signal_timer.handler, self.signal_timer.initial_handler)

    def test_transient_mutation_failure_is_not_retried(self):
        api = FakeDraftApi(self.version, self.sha, self.body, self.contents)
        api.fail_next_mutation = ("POST", "/releases")
        with self.assertRaises(Exception) as raised:
            self.run_retry_writer(
                self.draft_script, api, self.env(mode="create")
            )
        self.assertEqual(getattr(raised.exception, "status", None), 503)
        self.assertEqual(
            sum(
                method == "POST" and route == "/releases"
                for method, _, route, _, _ in api.calls
            ),
            1,
        )

    def test_wrong_canonical_fast_id_blocks_each_release_writer(self):
        assets = [
            {
                "name": name,
                "digest": f"sha256:{item['sha256']}",
                "size": item["size"],
            }
            for name, item in self.expected.items()
        ]
        writers = (
            ("tag", self.tag_script, None, False),
            ("draft", self.draft_script, None, True),
            (
                "publish",
                self.publish_script,
                self.make_draft(assets=assets),
                True,
            ),
        )
        metadata_path = (
            f"/repos/{release.REPOSITORY}/actions/workflows/fast.yml"
        )
        for name, script, existing_release, tag_present in writers:
            with self.subTest(writer=name):
                self.fast_workflow_metadata = {
                    "id": 987655,
                    "path": release.FAST_WORKFLOW_PATH,
                }
                api = FakeDraftApi(
                    self.version,
                    self.sha,
                    self.body,
                    self.contents,
                    existing_release=existing_release,
                    tag_present=tag_present,
                )
                with self.assertRaisesRegex(
                    SystemExit, "FAST_PROOF_WORKFLOW_ID_MISMATCH"
                ):
                    self.run_script(
                        script,
                        api,
                        self.env(mode="create" if name != "publish" else "provisional"),
                    )
                self.assert_no_release_writes(api)
                self.assertIn(metadata_path, self.public_calls)
                self.assertNotIn(
                    f"/repos/{release.REPOSITORY}/actions/runs",
                    self.public_calls,
                )
                if name == "publish":
                    self.assertTrue(api.release["draft"])

    def test_tag_and_draft_metadata_failures_have_source_specific_guidance(self):
        for native, reason, guidance, suffix in (
            (True, "NATIVE_PROOF_RUN_HTTP_403", "Native V2 proof", "/actions/runs/12345"),
            (False, "FAST_WORKFLOW_METADATA_HTTP_503", "FAST proof", "/actions/workflows/fast.yml"),
        ):
            for name, script, api, env in self.retry_writer_cases()[:2]:
                with self.subTest(writer=name, reason=reason):
                    self.native_proof_run_forbidden = native
                    self.fast_workflow_metadata_unavailable = not native
                    with self.assertRaisesRegex(
                        SystemExit,
                        reason + ": verify " + guidance + " metadata in this repository's GitHub Actions API",
                    ) as raised:
                        self.run_retry_writer(script, api, env)
                    self.assertNotIn("npm metadata", str(raised.exception))
                    self.assert_no_release_writes(api)
                    self.assertEqual(
                        self.public_calls.count(f"/repos/{release.REPOSITORY}" + suffix), 1,
                    )
                    self.assertNotIn("PUBLIC_METADATA_RETRY:", self.script_output)

    def test_unavailable_fast_workflow_metadata_blocks_publication_before_patch(self):
        assets = [
            {
                "name": name,
                "digest": f"sha256:{item['sha256']}",
                "size": item["size"],
            }
            for name, item in self.expected.items()
        ]
        self.fast_workflow_metadata_unavailable = True
        api = FakeDraftApi(
            self.version,
            self.sha,
            self.body,
            self.contents,
            existing_release=self.make_draft(assets=assets),
        )
        with self.assertRaisesRegex(
            SystemExit, "FAST_WORKFLOW_METADATA_HTTP_503"
        ):
            self.run_script(self.publish_script, api, self.env())
        self.assert_no_release_writes(api)
        self.assertTrue(api.release["draft"])
        metadata_path = (
            f"/repos/{release.REPOSITORY}/actions/workflows/fast.yml"
        )
        self.assertEqual(self.public_calls.count(metadata_path), 1)
        self.assertNotIn("PUBLIC_METADATA_RETRY:", self.script_output)
        self.assertEqual(self.signal_timer.timer, (0.0, 0.0))
        self.assertIs(self.signal_timer.handler, self.signal_timer.initial_handler)

    def test_first_run_hands_off_numeric_id_and_publishes_by_id(self):
        api = FakeDraftApi(self.version, self.sha, self.body, self.contents)
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "github-output"
            self.run_script(self.draft_script, api, self.env(output, mode="create"))
            self.assertEqual(output.read_text(encoding="utf-8"), "release_id=456\n")
            self.assertEqual(api.release["target_commitish"], self.sha)
            self.assertEqual(
                {(asset["name"], asset["size"], asset["digest"]) for asset in api.release["assets"]},
                {
                    (name, item["size"], f"sha256:{item['sha256']}")
                    for name, item in self.expected.items()
                },
            )
            self.assertEqual(
                [route for method, _, route, _, _ in api.calls if method == "POST"],
                ["/releases", "/releases/456/assets", "/releases/456/assets"],
            )
            before_publish = len(api.calls)
            self.run_script(
                self.publish_script,
                api,
                self.env(release_id=output.read_text(encoding="utf-8").split("=", 1)[1].strip()),
            )
            publish_calls = api.calls[before_publish:]
            self.assertEqual(api.patch_ids, [456])
            self.assertFalse(
                any(route.startswith("/releases/tags/") for _, _, route, _, _ in publish_calls)
            )
            self.assertEqual(api.release["draft"], False)
            self.assertEqual(api.release["immutable"], True)
            self.assertEqual(api.release["id"], 456)

    def test_same_sha_resume_finds_hidden_draft_and_reuses_its_id(self):
        first_asset = {
            "name": "install-olympus.ps1",
            "digest": f"sha256:{self.expected['install-olympus.ps1']['sha256']}",
            "size": self.expected["install-olympus.ps1"]["size"],
        }
        api = FakeDraftApi(
            self.version,
            self.sha,
            self.body,
            self.contents,
            existing_release=self.make_draft(assets=[first_asset]),
        )
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "github-output"
            self.run_script(self.draft_script, api, self.env(output, mode="provisional"))
            self.assertEqual(output.read_text(encoding="utf-8"), "release_id=456\n")
            self.assertFalse(any(method == "POST" and route == "/releases" for method, _, route, _, _ in api.calls))
            self.assertEqual(
                [route for method, _, route, _, _ in api.calls if method == "POST"],
                ["/releases/456/assets"],
            )
            by_tag_reads = len([
                call for call in api.calls if call[0] == "GET" and call[2].startswith("/releases/tags/")
            ])
            before_publish = len(api.calls)
            self.run_script(
                self.publish_script,
                api,
                self.env(release_id=output.read_text(encoding="utf-8").split("=", 1)[1].strip()),
            )
            publish_calls = api.calls[before_publish:]
            self.assertEqual(api.patch_ids, [456])
            self.assertFalse(
                any(route.startswith("/releases/tags/") for _, _, route, _, _ in publish_calls)
            )
            self.assertEqual(
                len([
                    call for call in api.calls if call[0] == "GET" and call[2].startswith("/releases/tags/")
                ]),
                by_tag_reads,
            )

    def test_stale_runtime_blocks_new_draft_before_create(self):
        api = FakeDraftApi(self.version, self.sha, self.body, self.contents)
        self.runtime_versions = ["2.4.5"]

        with self.assertRaisesRegex(SystemExit, "OPENCODE_RELEASE_TARGET_STALE"):
            self.run_script(self.draft_script, api, self.env(mode="create"))

        self.assertIsNone(api.release)
        self.assert_no_release_writes(api)

    def test_bad_runtime_metadata_blocks_draft_with_actionable_diagnostic(self):
        api = FakeDraftApi(self.version, self.sha, self.body, self.contents)
        self.runtime_npm_manifest = npm_opencode_manifest("2.4.4")
        self.runtime_npm_manifest["_id"] = "@opencode/cli@2.4.3"

        with self.assertRaisesRegex(
            SystemExit,
            "OPENCODE_NPM_MISMATCH.*verify current stable OpenCode V2 npm metadata",
        ):
            self.run_script(self.draft_script, api, self.env(mode="create"))

        self.assertIsNone(api.release)
        self.assert_no_release_writes(api)

    def test_stale_runtime_blocks_draft_asset_resume_without_changing_existing_draft(self):
        first_asset = {
            "name": "install-olympus.ps1",
            "digest": f"sha256:{self.expected['install-olympus.ps1']['sha256']}",
            "size": self.expected["install-olympus.ps1"]["size"],
        }
        api = FakeDraftApi(
            self.version,
            self.sha,
            self.body,
            self.contents,
            existing_release=self.make_draft(assets=[first_asset]),
        )
        existing_draft = json.loads(json.dumps(api.release))
        self.runtime_versions = ["2.4.5"]

        with self.assertRaisesRegex(SystemExit, "OPENCODE_RELEASE_TARGET_STALE"):
            self.run_script(self.draft_script, api, self.env(mode="provisional"))

        self.assertEqual(api.release, existing_draft)
        self.assert_no_release_writes(api)

    def test_new_stable_runtime_target_blocks_publication_without_destroying_draft(self):
        assets = [
            {
                "name": name,
                "digest": f"sha256:{item['sha256']}",
                "size": item["size"],
            }
            for name, item in self.expected.items()
        ]
        api = FakeDraftApi(
            self.version,
            self.sha,
            self.body,
            self.contents,
            existing_release=self.make_draft(assets=assets),
        )
        self.runtime_tag = "v2.4.5"
        self.runtime_version = "2.4.5"

        with self.assertRaisesRegex(
            SystemExit, "OPENCODE_RELEASE_TARGET_STALE"
        ):
            self.run_script(self.publish_script, api, self.env())

        self.assertEqual(api.patch_ids, [])
        self.assertTrue(api.release["draft"])
        self.assert_no_release_writes(api)

    def test_publisher_rechecks_the_exact_master_push_run_before_publication(self):
        assets = [
            {
                "name": name,
                "digest": f"sha256:{item['sha256']}",
                "size": item["size"],
            }
            for name, item in self.expected.items()
        ]
        api = FakeDraftApi(
            self.version, self.sha, self.body, self.contents,
            existing_release=self.make_draft(assets=assets),
        )
        self.run_script(self.publish_script, api, self.env())
        self.assertEqual(api.patch_ids, [456])
        self.assertTrue(api.release["immutable"])

        for changes in (
            {"id": 999},
            {"run_attempt": 3},
            {"workflow_id": 7},
            {"path": ".github/workflows/other.yml"},
            {"name": "Other workflow"},
            {"event": "workflow_dispatch"},
            {"head_branch": "develop"},
            {"head_sha": "f" * 40},
            {"status": "in_progress"},
            {"conclusion": "failure"},
            {"repository": {"full_name": "fork/repo"}},
            {"head_repository": {"full_name": "fork/repo"}},
        ):
            with self.subTest(changes=changes):
                self.proof_run_overrides = changes
                api = FakeDraftApi(
                    self.version, self.sha, self.body, self.contents,
                    existing_release=self.make_draft(assets=assets),
                )
                with self.assertRaisesRegex(SystemExit, "NATIVE_PROOF_RUN_INVALID"):
                    self.run_script(self.publish_script, api, self.env())
                self.assert_no_release_writes(api)
                self.assertTrue(api.release["draft"])

    def test_publisher_rejects_source_and_runtime_marker_mismatches_before_patch(self):
        assets = [
            {
                "name": name,
                "digest": f"sha256:{item['sha256']}",
                "size": item["size"],
            }
            for name, item in self.expected.items()
        ]
        api = FakeDraftApi(
            self.version, self.sha, self.body, self.contents,
            existing_release=self.make_draft(assets=assets),
        )
        self.proof_source_sha = "f" * 40
        with self.assertRaisesRegex(SystemExit, "NATIVE_PROOF_SOURCE_MISMATCH"):
            self.run_script(self.publish_script, api, self.env())
        self.assert_no_release_writes(api)
        self.assertTrue(api.release["draft"])

        self.proof_source_sha = self.sha
        self.proof_source_tree = "f" * 40
        api = FakeDraftApi(
            self.version, self.sha, self.body, self.contents,
            existing_release=self.make_draft(assets=assets),
        )
        with self.assertRaisesRegex(SystemExit, "NATIVE_PROOF_SOURCE_MISMATCH"):
            self.run_script(self.publish_script, api, self.env())
        self.assert_no_release_writes(api)
        self.assertTrue(api.release["draft"])

        self.proof_source_tree = self.remote_source_tree
        self.proof_workflow_blob = "f" * 40
        api = FakeDraftApi(
            self.version, self.sha, self.body, self.contents,
            existing_release=self.make_draft(assets=assets),
        )
        with self.assertRaisesRegex(
            SystemExit, "NATIVE_PROOF_WORKFLOW_SOURCE_MISMATCH"
        ):
            self.run_script(self.publish_script, api, self.env())
        self.assert_no_release_writes(api)
        self.assertTrue(api.release["draft"])

        self.proof_workflow_blob = self.remote_workflow_blob
        _, proof_jobs, _ = native_proof_fixture(
            source_sha=self.proof_source_sha,
            source_tree=self.proof_source_tree,
            workflow_blob=self.proof_workflow_blob,
            runtime_version=self.proof_runtime_version,
            runtime_tag=self.proof_runtime_tag,
            runtime_integrity=self.proof_runtime_integrity,
            run_id=12345,
            attempt=2,
            event="push",
            branch="master",
        )
        steps = [dict(step) for step in proof_jobs[0]["steps"]]
        steps[-1]["name"] = steps[-1]["name"].replace(
            "|runtime=2.4.4|tag=v2.4.4|",
            "|runtime=2.4.5|tag=v2.4.5|",
        )
        self.proof_jobs_override = [*proof_jobs[:-1], {**proof_jobs[-1], "steps": steps}]
        api = FakeDraftApi(
            self.version, self.sha, self.body, self.contents,
            existing_release=self.make_draft(assets=assets),
        )
        with self.assertRaisesRegex(SystemExit, "OPENCODE_RELEASE_TARGET_STALE"):
            self.run_script(self.publish_script, api, self.env())
        self.assertEqual(api.patch_ids, [])
        self.assert_no_release_writes(api)
        self.assertTrue(api.release["draft"])

    def test_publisher_rejects_ambiguous_or_failed_native_jobs_before_patch(self):
        assets = [
            {
                "name": name,
                "digest": f"sha256:{item['sha256']}",
                "size": item["size"],
            }
            for name, item in self.expected.items()
        ]
        _, proof_jobs, _ = native_proof_fixture(
            source_sha=self.proof_source_sha,
            source_tree=self.proof_source_tree,
            workflow_blob=self.proof_workflow_blob,
            runtime_version=self.proof_runtime_version,
            runtime_tag=self.proof_runtime_tag,
            runtime_integrity=self.proof_runtime_integrity,
            run_id=12345,
            attempt=2,
            event="push",
            branch="master",
        )
        self.proof_jobs_override = [*proof_jobs[:-1], dict(proof_jobs[0])]
        api = FakeDraftApi(
            self.version, self.sha, self.body, self.contents,
            existing_release=self.make_draft(assets=assets),
        )
        with self.assertRaisesRegex(SystemExit, "NATIVE_PROOF_JOB_INVALID"):
            self.run_script(self.publish_script, api, self.env())
        self.assertEqual(api.patch_ids, [])
        self.assert_no_release_writes(api)
        self.assertTrue(api.release["draft"])

        steps = [dict(step) for step in proof_jobs[0]["steps"]]
        steps[0]["conclusion"] = "failure"
        self.proof_jobs_override = [*proof_jobs[:-1], {**proof_jobs[-1], "steps": steps}]
        api = FakeDraftApi(
            self.version, self.sha, self.body, self.contents,
            existing_release=self.make_draft(assets=assets),
        )
        with self.assertRaisesRegex(SystemExit, "NATIVE_PROOF_STEP_INCOMPLETE"):
            self.run_script(self.publish_script, api, self.env())
        self.assertEqual(api.patch_ids, [])
        self.assert_no_release_writes(api)
        self.assertTrue(api.release["draft"])

    def test_publisher_reuses_candidate_github_release_proof_and_rechecks_npm(self):
        assets = [
            {
                "name": name,
                "digest": f"sha256:{item['sha256']}",
                "size": item["size"],
            }
            for name, item in self.expected.items()
        ]
        api = FakeDraftApi(
            self.version, self.sha, self.body, self.contents,
            existing_release=self.make_draft(assets=assets),
        )
        self.run_script(self.publish_script, api, self.env())
        self.assertEqual(api.patch_ids, [456])
        self.assertTrue(api.release["immutable"])
        self.assertEqual(self.runtime_metadata_calls, ["/%40opencode%2fcli/latest"] * 2)
        self.assertFalse(any(
            path.startswith("/repos/anomalyco/opencode/releases")
            for path in self.public_calls
        ))

    def test_publisher_rejects_same_version_with_changed_npm_integrity(self):
        assets = [
            {
                "name": name,
                "digest": f"sha256:{item['sha256']}",
                "size": item["size"],
            }
            for name, item in self.expected.items()
        ]
        manifest = npm_opencode_manifest("2.4.4")
        manifest["dist"]["integrity"] = "sha512-" + base64.b64encode(
            b"y" * 64
        ).decode("ascii")
        self.runtime_npm_manifest = manifest
        api = FakeDraftApi(
            self.version, self.sha, self.body, self.contents,
            existing_release=self.make_draft(assets=assets),
        )
        with self.assertRaisesRegex(SystemExit, "OPENCODE_RELEASE_TARGET_STALE"):
            self.run_script(self.publish_script, api, self.env())
        self.assertEqual(api.patch_ids, [])
        self.assert_no_release_writes(api)
        self.assertTrue(api.release["draft"])

    def test_publish_rechecks_runtime_after_exact_native_proof_before_patch(self):
        assets = [
            {
                "name": name,
                "digest": f"sha256:{item['sha256']}",
                "size": item["size"],
            }
            for name, item in self.expected.items()
        ]
        api = FakeDraftApi(
            self.version,
            self.sha,
            self.body,
            self.contents,
            existing_release=self.make_draft(assets=assets),
        )
        self.runtime_versions = ["2.4.4", "2.4.5"]

        with self.assertRaisesRegex(SystemExit, "OPENCODE_RELEASE_TARGET_STALE"):
            self.run_script(self.publish_script, api, self.env())

        self.assertEqual(api.patch_ids, [])
        self.assertTrue(api.release["draft"])
        self.assert_no_release_writes(api)
        workflow_proof = self.public_calls.index(
            "/repos/Edulynch/OpenCode-OlympusAgents/contents/.github/workflows/native-permission-api.yml"
        )
        final_runtime = max(
            index for index, path in enumerate(self.public_calls)
            if path == "/%40opencode%2fcli/latest"
        )
        self.assertGreater(final_runtime, workflow_proof)
        self.assertEqual(self.public_calls[-1], "/%40opencode%2fcli/latest")

    def test_missing_or_ambiguous_draft_fails_before_any_write(self):
        no_draft = FakeDraftApi(self.version, self.sha, self.body, self.contents)
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(SystemExit, "ORPHAN_TAG_CONFLICT"):
                self.run_script(
                    self.draft_script,
                    no_draft,
                    self.env(Path(temp) / "out", mode="provisional"),
                )
        self.assert_no_release_writes(no_draft)

        first = self.make_draft()
        fillers = [
            {"id": 1000 + index, "tag_name": f"v9.{index}.0", "draft": True}
            for index in range(99)
        ]
        second = self.make_draft(release_id=457)
        duplicate_pages = {1: fillers + [first], 2: [second]}
        duplicate = FakeDraftApi(
            self.version,
            self.sha,
            self.body,
            self.contents,
            existing_release=first,
            list_pages=duplicate_pages,
        )
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(SystemExit, "DRAFT_RELEASE_AMBIGUOUS"):
                self.run_script(
                    self.draft_script,
                    duplicate,
                    self.env(Path(temp) / "out", mode="provisional"),
                )
        pages = [query["page"][0] for method, _, route, query, _ in duplicate.calls if method == "GET" and route == "/releases"]
        self.assertEqual(pages, ["1", "2"])
        self.assert_no_release_writes(duplicate)

    def test_unusable_bounded_pagination_fails_closed(self):
        full_pages = {
            page: [
                {"id": page * 100 + index, "tag_name": f"v9.{page}.{index}", "draft": True}
                for index in range(100)
            ]
            for page in range(1, 11)
        }
        api = FakeDraftApi(
            self.version,
            self.sha,
            self.body,
            self.contents,
            list_pages=full_pages,
        )
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(SystemExit, "RELEASE_LIST_INCOMPLETE"):
                self.run_script(
                    self.draft_script,
                    api,
                    self.env(Path(temp) / "out", mode="provisional"),
                )
        pages = [query["page"][0] for method, _, route, query, _ in api.calls if method == "GET" and route == "/releases"]
        self.assertEqual(pages, [str(page) for page in range(1, 11)])
        self.assert_no_release_writes(api)

    def test_wrong_id_body_or_asset_fails_before_draft_writes(self):
        cases = (
            (
                self.make_draft(release_id=457),
                [{"id": 456, "tag_name": self.version, "draft": True}],
                "DRAFT_RELEASE_IDENTITY_INVALID",
            ),
            (
                {**self.make_draft(), "body": "different notes"},
                None,
                "DRAFT_RELEASE_CONFLICT",
            ),
            (
                self.make_draft(assets=[{
                    "name": "install-olympus.ps1",
                    "digest": "sha256:" + "0" * 64,
                    "size": self.expected["install-olympus.ps1"]["size"],
                }]),
                None,
                "DRAFT_ASSET_CONFLICT",
            ),
        )
        for draft, list_page, expected_error in cases:
            with self.subTest(expected_error=expected_error):
                pages = None if list_page is None else {1: list_page}
                api = FakeDraftApi(
                    self.version,
                    self.sha,
                    self.body,
                    self.contents,
                    existing_release=draft,
                    list_pages=pages,
                )
                with tempfile.TemporaryDirectory() as temp:
                    with self.assertRaisesRegex(SystemExit, expected_error):
                        self.run_script(
                            self.draft_script,
                            api,
                            self.env(Path(temp) / "out", mode="provisional"),
                        )
                self.assert_no_release_writes(api)

        wrong_tag = FakeDraftApi(
            self.version,
            self.sha,
            self.body,
            self.contents,
            existing_release=self.make_draft(),
        )
        wrong_tag.tag_target_sha = "d" * 40
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(SystemExit, "TAG_CONFLICT"):
                self.run_script(
                    self.draft_script,
                    wrong_tag,
                    self.env(Path(temp) / "out", mode="provisional"),
                )
        self.assert_no_release_writes(wrong_tag)

    def test_publisher_rejects_bad_id_or_asset_without_patch(self):
        api = FakeDraftApi(
            self.version,
            self.sha,
            self.body,
            self.contents,
            existing_release=self.make_draft(assets=[
                {
                    "name": name,
                    "digest": f"sha256:{item['sha256']}",
                    "size": item["size"],
                }
                for name, item in self.expected.items()
            ]),
        )
        with self.assertRaisesRegex(SystemExit, "DRAFT_RELEASE_ID_INVALID"):
            self.run_script(self.publish_script, api, self.env(release_id="0"))
        self.assertEqual(api.calls, [])

        api.release["assets"][0]["size"] += 1
        with self.assertRaisesRegex(SystemExit, "DRAFT_ASSET_CONFLICT"):
            self.run_script(self.publish_script, api, self.env(release_id="456"))
        self.assertEqual(api.patch_ids, [])
        self.assert_no_release_writes(api)


class TagDraftDiscoveryTests(unittest.TestCase):
    def test_create_does_not_write_tag_when_authenticated_list_has_hidden_draft(self):
        version = "v1.2.3"
        sha = "a" * 40
        calls = []
        root = f"/repos/{release.REPOSITORY}"

        def fake_urlopen(request, timeout):
            parsed = urllib.parse.urlparse(request.full_url)
            route = parsed.path.removeprefix(root)
            method = request.get_method()
            calls.append((method, route))
            if (method, route) == ("GET", "/immutable-releases"):
                return FakeResponse({"enabled": True})
            if (method, route) == ("GET", "/git/ref/heads/master"):
                return FakeResponse({"object": {"sha": sha}})
            if (method, route) in (
                ("GET", f"/git/ref/tags/{version}"),
                ("GET", f"/releases/tags/{version}"),
            ):
                raise urllib.error.HTTPError(request.full_url, 404, "Not Found", None, None)
            if method == "GET" and route == "/releases":
                return FakeResponse([{"tag_name": version, "draft": True}])
            raise AssertionError(f"unexpected API operation: {method} {route}")

        env = {
            "REPOSITORY": release.REPOSITORY,
            "GITHUB_TOKEN": "offline-test-token",
            "RELEASE_VERSION": version,
            "RELEASE_SHA": sha,
            "RELEASE_MODE": "create",
            "OPENCODE_RUNTIME_VERSION": "2.4.4",
            "OPENCODE_RUNTIME_TAG": "v2.4.4",
            "OPENCODE_RUNTIME_NPM_INTEGRITY": npm_opencode_manifest("2.4.4")["dist"]["integrity"],
            "NATIVE_PROOF_RUN_ID": "12345",
            "NATIVE_PROOF_ATTEMPT": "2",
            "NATIVE_PROOF_SOURCE_SHA": sha,
            "NATIVE_PROOF_SOURCE_TREE": "b" * 40,
            "NATIVE_PROOF_WORKFLOW_BLOB": "c" * 40,
            "FAST_PROOF_RUN_ID": "54321",
            "FAST_PROOF_ATTEMPT": "3",
            "FAST_PROOF_WORKFLOW_ID": "987654",
            "FAST_PROOF_SOURCE_SHA": sha,
            "OLYMPUS_RELEASE_IMMUTABILITY_CONFIRMED": "true",
        }
        with (
            mock.patch.dict(os.environ, env, clear=True),
            mock.patch("urllib.request.urlopen", side_effect=fake_urlopen),
            mock.patch("urllib.request.build_opener", return_value=mock.Mock(open=fake_urlopen)),
            redirect_stdout(io.StringIO()),
        ):
            with self.assertRaisesRegex(SystemExit, "RELEASE_STATE_CONFLICT"):
                exec(compile(extract_tag_guard_script(), "release.yml:tag-guard", "exec"), {})

        self.assertTrue(calls)
        self.assertTrue(all(method == "GET" for method, _ in calls))


class PublicAssetVerificationTests(unittest.TestCase):
    def setUp(self):
        self.version = "v1.2.3"
        self.contents = {
            "install-olympus.ps1": b"windows installer",
            "install-olympus.sh": b"linux installer",
        }
        self.expected = {name: release.sha256(content) for name, content in self.contents.items()}
        self.assets = [
            {
                "name": name,
                "digest": f"sha256:{self.expected[name]}",
                "browser_download_url": (
                    f"https://github.com/{release.REPOSITORY}/releases/download/"
                    f"{self.version}/{name}"
                ),
            }
            for name in self.contents
        ]

    def test_exact_canonical_asset_urls_and_bytes_are_required(self):
        with mock.patch.object(
            release, "_download_public_asset", side_effect=lambda url: self.contents[url.rsplit("/", 1)[-1]]
        ) as download:
            release._verify_release_assets(
                {"assets": self.assets}, self.expected, public=True, version=self.version
            )
        self.assertEqual(download.call_count, 2)

        wrong_url_assets = [dict(asset) for asset in self.assets]
        wrong_url_assets[0]["browser_download_url"] = (
            "https://example.invalid/" + wrong_url_assets[0]["name"]
        )
        with mock.patch.object(release, "_download_public_asset") as download:
            assert_reason(
                self,
                "PUBLIC_ASSET_URL_INVALID",
                lambda: release._verify_release_assets(
                    {"assets": wrong_url_assets}, self.expected, public=True, version=self.version
                ),
            )
            download.assert_not_called()

        with mock.patch.object(release, "_download_public_asset", return_value=b"modified bytes"):
            assert_reason(
                self,
                "PUBLIC_ASSET_BYTES_MISMATCH",
                lambda: release._verify_release_assets(
                    {"assets": self.assets}, self.expected, public=True, version=self.version
                ),
            )


class PromotionGuardEventPathTests(unittest.TestCase):
    def test_runner_event_path_is_read_and_workflow_ref_is_logged_without_api_use(self):
        with tempfile.TemporaryDirectory() as temp:
            event_path = Path(temp) / "event.json"
            event_path.write_text(
                json.dumps({"pull_request": {"head": {"sha": "invalid"}}}),
                encoding="utf-8",
            )
            output = io.StringIO()
            env = {
                "GITHUB_EVENT_PATH": str(event_path),
                "GITHUB_WORKFLOW_REF": (
                    "Edulynch/OpenCode-OlympusAgents/"
                    ".github/workflows/promotion-guard.yml@refs/heads/master"
                ),
            }
            with (
                mock.patch.dict(os.environ, env, clear=True),
                mock.patch("urllib.request.build_opener") as urlopen,
                redirect_stdout(output),
            ):
                with self.assertRaisesRegex(SystemExit, "PROMOTION_HEAD_SHA_INVALID"):
                    exec(compile(extract_promotion_guard_script(), "promotion-guard.yml", "exec"), {})

            self.assertIn("PROMOTION_WORKFLOW_REF: " + env["GITHUB_WORKFLOW_REF"], output.getvalue())
            urlopen.assert_not_called()

    def test_missing_or_unreadable_runner_event_path_fails_closed_without_api_use(self):
        with tempfile.TemporaryDirectory() as temp:
            missing_file = str(Path(temp) / "missing-event.json")
            for env, reason in (
                ({"GITHUB_WORKFLOW_REF": "workflow-ref"}, "PROMOTION_EVENT_PATH_MISSING"),
                (
                    {
                        "GITHUB_EVENT_PATH": missing_file,
                        "GITHUB_WORKFLOW_REF": "workflow-ref",
                    },
                    "PROMOTION_EVENT_PATH_UNREADABLE",
                ),
            ):
                with (
                    self.subTest(reason=reason),
                    mock.patch.dict(os.environ, env, clear=True),
                    mock.patch("urllib.request.build_opener") as urlopen,
                    redirect_stdout(io.StringIO()),
                ):
                    with self.assertRaisesRegex(SystemExit, reason):
                        exec(compile(extract_promotion_guard_script(), "promotion-guard.yml", "exec"), {})
                    urlopen.assert_not_called()

    def test_superseded_head_cannot_post_a_status(self) -> None:
        script = extract_promotion_guard_script()
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "event.json"
            path.write_text(json.dumps({
                "number": 7, "pull_request": {"head": {"sha": "a" * 40}},
            }), encoding="utf-8")
            env = {"GITHUB_EVENT_PATH": str(path), "GITHUB_TOKEN": "offline-test-token"}
            current = {"number": 7, "head": {"sha": "b" * 40}}
            with mock.patch.dict(os.environ, env, clear=True), mock.patch("urllib.request.build_opener") as opener:
                send = opener.return_value.open
                send.side_effect = [io.BytesIO(json.dumps(current).encode())]
                with self.assertRaises(SystemExit) as stopped:
                    exec(script, {})
                self.assertEqual(stopped.exception.code, 0)
                send.assert_called_once()
                self.assertEqual(send.call_args.args[0].get_method(), "GET")

    def test_guard_accepts_valid_same_repository_nonmaster_refs(self):
        script = extract_promotion_guard_script()
        for head_ref, draft, expected_state in (
            ("develop", True, "pending"),
            ("develop", False, "success"),
            ("develop", True, "pending"),
            ("master", True, "failure"),
            ("develop", None, "failure"),
            ("feature/release-admission", False, "success"),
            ("fix/release-guard", False, "success"),
            ("release/v1.2.3", False, "success"),
            ("develop/topic", False, "success"),
            ("topic/without-prefix-policy", False, "success"),
            ("Develop", False, "success"),
            ("master", False, "failure"),
            ("", False, "failure"),
            (None, False, "failure"),
            ("feature/", False, "failure"),
            ("fix/ ", False, "failure"),
            ("release//candidate", False, "failure"),
            ("bad..name", False, "failure"),
            ("refs/heads/topic", False, "success"),
        ):
            with self.subTest(head_ref=head_ref, draft=draft):
                with tempfile.TemporaryDirectory() as temp:
                    event_path = Path(temp) / "event.json"
                    sha = "a" * 40
                    event_path.write_text(
                        json.dumps({
                            "number": 10,
                            "repository": {"full_name": release.REPOSITORY},
                            "pull_request": {
                                "number": 10,
                                "state": "open",
                                "draft": draft,
                                "base": {
                                    "ref": "master",
                                    "repo": {"full_name": release.REPOSITORY},
                                },
                                "head": {
                                    "ref": head_ref,
                                    "sha": sha,
                                    "repo": {"full_name": release.REPOSITORY},
                                },
                            },
                        }),
                        encoding="utf-8",
                    )
                    env = {
                        "GITHUB_EVENT_PATH": str(event_path),
                        "GITHUB_WORKFLOW_REF": "workflow-ref",
                        "REPOSITORY": release.REPOSITORY,
                        "RUN_ID": "123",
                        "GITHUB_TOKEN": "offline-test-token",
                    }
                    posted = []

                    def fake_urlopen(request, timeout):
                        parsed = urllib.parse.urlparse(request.full_url)
                        if request.get_method() == "GET":
                            self.assertEqual(parsed.path, f"/repos/{release.REPOSITORY}/pulls/10")
                            live = json.loads(event_path.read_text(encoding="utf-8"))["pull_request"]
                            return io.BytesIO(json.dumps(live).encode())
                        payload = json.loads(request.data)
                        posted.append((parsed.path, payload))
                        self.assertEqual(
                            parsed.path,
                            f"/repos/{release.REPOSITORY}/statuses/{sha}",
                        )
                        response = FakeResponse({})
                        response.status = 201
                        return response

                    with (
                        mock.patch.dict(os.environ, env, clear=True),
                        mock.patch("urllib.request.build_opener", return_value=mock.Mock(open=fake_urlopen)),
                        redirect_stdout(io.StringIO()),
                    ):
                        if expected_state in ("success", "pending"):
                            exec(compile(script, "promotion-guard.yml", "exec"), {})
                        else:
                            with self.assertRaisesRegex(SystemExit, "PROMOTION_SOURCE_INVALID"):
                                exec(compile(script, "promotion-guard.yml", "exec"), {})
                    self.assertEqual(posted[0][1]["state"], expected_state)
                    self.assertEqual(posted[0][1]["context"], "Promotion source")


class WorkflowBoundaryTests(unittest.TestCase):
    def test_contributor_workflows_cover_both_bases_without_losing_master_pushes(self):
        workflows = {
            name: (ROOT / ".github/workflows" / name).read_text(encoding="utf-8")
            for name in ("fast.yml", "secrets.yml", "native-permission-api.yml")
        }
        for name, text in workflows.items():
            self.assertRegex(text, r"pull_request:\s*\n\s+branches:\s+\[develop, master\]", name)
        self.assertRegex(workflows["fast.yml"], r"push:\s*\n\s+branches:\s+\[master\]")
        self.assertRegex(workflows["secrets.yml"], r"push:\s*\n\s+branches:\s+\[master\]")
        self.assertIn("name: FAST / Windows", workflows["fast.yml"])
        self.assertIn("test_release_workflow.py", workflows["fast.yml"])

    def test_premerge_release_qualification_is_required_by_fast(self):
        workflow = (ROOT / ".github/workflows/fast.yml").read_text(encoding="utf-8")
        aggregate = re.search(r"(?ms)^  fast:\n(?P<body>.*?)(?=^  release-qualification-windows:\n)", workflow)
        lane = re.search(r"(?ms)^  release-qualification-windows:\n(?P<body>.*?)(?=^  global-cli-windows:\n)", workflow)
        self.assertIsNotNone(aggregate)
        self.assertIsNotNone(lane)
        aggregate_body = aggregate.group("body")
        lane_body = lane.group("body")
        selector = "${{ github.event_name == 'pull_request' && (github.base_ref == 'master' || startsWith(github.head_ref, 'release/')) }}"
        self.assertIn("      - release-qualification-windows\n", aggregate_body)
        self.assertIn("if: ${{ always() }}", aggregate_body)
        self.assertIn(f"RELEASE_QUALIFICATION_REQUIRED: {selector}", aggregate_body)
        self.assertIn("RELEASE_QUALIFICATION_RESULT: ${{ needs.release-qualification-windows.result }}", aggregate_body)
        self.assertIn('if [[ "$RELEASE_QUALIFICATION_RESULT" != success ]]', aggregate_body)
        self.assertIn('elif [[ "$RELEASE_QUALIFICATION_REQUIRED" != false || "$RELEASE_QUALIFICATION_RESULT" != skipped ]]', aggregate_body)
        self.assertIn('exit "$failed"', aggregate_body)
        self.assertIn(f"if: {selector}", lane_body)
        self.assertIn("ref: ${{ github.sha }}", lane_body)
        self.assertIn("fetch-depth: 0", lane_body)
        self.assertIn("persist-credentials: false", lane_body)
        self.assertIn("release.extract_release_notes", lane_body)
        self.assertIn("tests/release/qualify.ps1 -MockOpenCode -ExpectedVersion $version", lane_body)
        self.assertNotIn("continue-on-error:", lane_body)
        self.assertNotIn("contents: write", lane_body)
        self.assertNotIn("secrets.", lane_body)
        facade = (ROOT / "scripts/qualify.ps1").read_text(encoding="utf-8")
        self.assertRegex(facade, r"(?s)if \(\$Profile -eq 'FAST'\) \{\s+Invoke-PwshCheck 'Tag transition stability' 'tests/release/tag-transition-stability\.ps1'")
        self.assertIn("'tests/release/qualify.ps1' @('-MockOpenCode')", facade)

    def test_release_preparation_uses_existing_fast_and_native_lanes(self):
        fast = (ROOT / ".github/workflows/fast.yml").read_text(encoding="utf-8")
        native = (ROOT / ".github/workflows/native-permission-api.yml").read_text(encoding="utf-8")
        step = fast.split("      - name: Require current native OpenCode proof for release preparation\n", 1)[1].split("      - name:", 1)[0]
        self.assertIn("github.base_ref == 'develop'", step)
        self.assertIn("startsWith(github.head_ref, 'release/')", step)
        self.assertIn("github.event.pull_request.head.repo.full_name == github.repository", step)
        self.assertIn("verify-opencode-preparation-pr --event", step)
        self.assertNotIn("GITHUB_TOKEN:", step)
        self.assertIn("startsWith(github.head_ref, 'release/')", native)
        self.assertIn("steps.prepare_native_proof.outputs.marker", native)
        self.assertNotIn("actions: read", fast)
        self.assertNotIn("actions: read", native)

    def test_canonical_master_pr_compatibility_uses_existing_fast_and_native_lanes(self):
        workflow = (ROOT / ".github/workflows/fast.yml").read_text(encoding="utf-8")
        lane = re.search(
            r"(?ms)^  release-qualification-windows:\n(?P<body>.*?)(?=^  global-cli-windows:\n)",
            workflow,
        )
        self.assertIsNotNone(lane)
        lane_body = lane.group("body")
        step = re.search(
            r"(?ms)^      - name: Require current native OpenCode proof for canonical master PR\n"
            r"(?P<body>.*?)(?=^      - name:|\Z)",
            lane_body,
        )
        self.assertIsNotNone(step)
        step_body = step.group("body")
        selector = (
            "github.event_name == 'pull_request' && "
            "github.repository == 'Edulynch/OpenCode-OlympusAgents' && "
            "github.base_ref == 'master' && github.head_ref != 'master' && "
            "github.event.pull_request.base.repo.full_name == github.repository && "
            "github.event.pull_request.head.repo.full_name == github.repository"
        )
        self.assertIn(f"if: ${{{{ {selector} }}}}", step_body)
        self.assertIn(
            "python -B .github/release.py verify-opencode-promotion --event",
            step_body,
        )
        self.assertIn("$env:GITHUB_EVENT_PATH", step_body)
        self.assertNotIn("GITHUB_TOKEN:", step_body)
        self.assertNotIn("  opencode-promotion:", workflow)
        self.assertRegex(workflow, r"permissions:\s*\n\s+contents: read")
        self.assertNotIn("actions: read", workflow)
        native = (ROOT / ".github/workflows/native-permission-api.yml").read_text(encoding="utf-8")
        self.assertIn("github.base_ref == 'master' && github.head_ref != 'master'", native)
        self.assertIn("$env:GITHUB_BASE_REF -ceq 'master' -and $env:GITHUB_HEAD_REF -cne 'master'", native)

    def test_pull_request_target_guard_is_metadata_only_and_sets_exact_head_status(self):
        text = (ROOT / ".github/workflows/promotion-guard.yml").read_text(encoding="utf-8")
        self.assertIn("pull_request_target:", text)
        self.assertIn("branches: [master]", text)
        self.assertRegex(text, r"permissions:\s*\{\}")
        self.assertIn("statuses: write", text)
        self.assertNotIn("contents:", text)
        self.assertIn("pull-requests: read", text)
        self.assertIn("group: promotion-source-${{ github.event.number }}", text)
        self.assertIn('"context": "Promotion source"', text)
        self.assertIn('event_path = os.environ.get("GITHUB_EVENT_PATH")', text)
        self.assertNotIn("github.event_path", text)
        self.assertIn("PROMOTION_WORKFLOW_REF:", text)
        self.assertNotIn("actions/checkout", text)
        self.assertNotRegex(text, r"\$\{\{\s*github\.event\.pull_request\.(?:head|base)")

    def test_release_workflow_is_automatic_serial_exact_master_and_token_isolated(self):
        text = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
        self.assertRegex(
            text,
            r"workflow_run:\s*\n\s+workflows:\s+\[\"Native V2 / Permission API\", \"CI / FAST\"\]"
            r"\s*\n\s+types:\s+\[completed\]\s*\n\s+branches:\s+\[master\]",
        )
        self.assertNotIn("workflow_dispatch:", text)
        self.assertIn("github.event.workflow_run.event == 'push'", text)
        self.assertIn("github.event.workflow_run.head_branch == 'master'", text)
        self.assertIn("github.repository == 'Edulynch/OpenCode-OlympusAgents'", text)
        self.assertIn("github.event.workflow_run.conclusion == 'success'", text)
        self.assertIn("github.event.workflow_run.repository.full_name == github.repository", text)
        self.assertNotIn("OLYMPUS_RELEASE_ENABLED", text)
        self.assertIn("permissions: {}", text)
        candidate = re.search(
            r"(?ms)^  candidate:\n(?P<body>.*?)(?=^  [a-z][a-z-]*:\n|\Z)",
            text,
        )
        self.assertIsNotNone(candidate)
        candidate_body = candidate.group("body")
        self.assertIn(
            "github.event.workflow_run.name == 'Native V2 / Permission API'",
            candidate_body,
        )
        self.assertIn("github.event.workflow_run.name == 'CI / FAST'", candidate_body)
        self.assertRegex(
            candidate.group("body"),
            r"permissions:\s*\n\s+contents: read\s*\n\s+pull-requests: read",
        )
        self.assertNotIn("actions: read", candidate_body)
        self.assertEqual(text.count("actions: read"), 3)
        self.assertIn("group: olympus-release-master", text)
        self.assertIn("cancel-in-progress: false", text)
        self.assertIn("ref: ${{ github.event.workflow_run.head_sha }}", text)
        self.assertIn("pull-requests: read", text)
        self.assertIn("contents: write", text)
        self.assertIn("release_id: ${{ steps.attach.outputs.release_id }}", text)
        self.assertIn("RELEASE_ID: ${{ needs.draft.outputs.release_id }}", text)
        self.assertIn("ps1_size: ${{ steps.plan.outputs.ps1_size }}", text)
        for writer in ("tag", "draft", "publish"):
            self.assertNotIn("/repos/anomalyco/opencode/releases", extract_release_job_script(writer))
        for job in ("tag", "draft", "publish"):
            block = re.search(rf"(?ms)^  {job}:\n(?P<body>.*?)(?=^  [a-z][a-z-]*:\n|\Z)", text)
            self.assertIsNotNone(block, job)
            body = block.group("body")
            self.assertRegex(body, r"permissions:\s*\n\s+contents: write\s*\n\s+actions: read\s*\n")
            self.assertNotIn("mode == 'waiting'", body)
            self.assertNotIn("mode == 'published'", body)
            self.assertIn("needs.candidate.result == 'success'", body)
            for mode in ("create", "resume", "provisional"):
                self.assertIn(f"needs.candidate.outputs.mode == '{mode}'", body)
            self.assertNotIn("actions/checkout", body)
            self.assertNotIn("qualify.ps1", body)
            self.assertNotIn("release.py", body)
        # Both read-only release qualification jobs need uv before invoking
        # the current package lifecycle; a green FAST runner is separate.
        for job, qualifier in (
            ("candidate", "pwsh -NoProfile -File ./tests/release/qualify.ps1"),
            ("tagged-qualification", "pwsh -NoProfile -File ./tests/release/verify-public-install.ps1"),
        ):
            with self.subTest(job=job):
                block = re.search(
                    rf"(?ms)^  {re.escape(job)}:\n(?P<body>.*?)(?=^  [a-z][a-z-]*:\n|\Z)",
                    text,
                )
                self.assertIsNotNone(block, job)
                body = block.group("body")
                self.assertIn("contents: read", body)
                self.assertNotIn("contents: write", body)
                self.assertLess(
                    body.index("uses: actions/setup-python@"),
                    body.index("python -m pip install --disable-pip-version-check uv"),
                )
                self.assertLess(
                    body.index("python -m pip install --disable-pip-version-check uv"),
                    body.index("uv --version"),
                )
                self.assertLess(body.index("uv --version"), body.index(qualifier))
        self.assertIn("verify-public-install.ps1", text)
        self.assertIn("PUBLIC_INSTALL_LIFECYCLE: PENDING", (ROOT / ".github/release.py").read_text(encoding="utf-8"))

    def test_native_workflow_steps_match_candidate_and_every_writer(self):
        native = (ROOT / ".github/workflows/native-permission-api.yml").read_text(encoding="utf-8")
        steps = tuple(re.findall(r"^      - name: (?!\$)(.+)$", native, re.MULTILINE))
        self.assertEqual(steps, release.NATIVE_REQUIRED_STEPS)
        for writer in ("tag", "draft", "publish"):
            with self.subTest(writer=writer):
                tree = ast.parse(extract_release_job_script(writer))
                contracts = [
                    ast.literal_eval(node.value) for node in ast.walk(tree)
                    if isinstance(node, ast.Assign) and isinstance(node.value, ast.Tuple)
                    and any(isinstance(t, ast.Name) and t.id == "required" for t in node.targets)
                ]
                self.assertEqual(contracts, [steps])
                names = [
                    ast.literal_eval(node.value) for node in ast.walk(tree)
                    if isinstance(node, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == "native_names" for t in node.targets)
                ]
                self.assertEqual(names, [release.NATIVE_JOB_NAMES])

    def test_native_probes_proof_requires_every_isolated_mode(self):
        workflow = (ROOT / ".github/workflows/native-permission-api.yml").read_text(encoding="utf-8")
        step = workflow.split("        id: native_probes\n", 1)[1].split("      - name:", 1)[0]
        script = textwrap.dedent(step.split("        run: |\n", 1)[1])
        self.assertIn("NATIVE_LANE: ${{ matrix.lane }}", step)
        lanes = tuple(re.findall(r"^          - (.+)$", workflow, re.MULTILINE))
        self.assertEqual(lanes, release.NATIVE_JOB_NAMES)
        smoke = ["pwsh", "-NoProfile", "-File", "./tests/global-installer/native-permission-api-smoke.ps1",
                 "-ExpectedRuntimeVersion", "2.5.1"]
        commands = [
            [["node", "tests/external-work-ownership/test-native-deadline-prototype.mjs"],
             [*smoke, "-NativeToolRead"], [*smoke, "-NativeDeadline"]],
            [["node", "tests/external-work-ownership/test-shell-deadline.mjs"], [*smoke, "-NativeDeadlineC4"]],
            [[*smoke, "-NativeCancellationC5"]],
        ]
        for lane, expected in zip(lanes, commands, strict=True):
            with self.subTest(lane=lane), mock.patch.dict(os.environ, NATIVE_LANE=lane, OPENCODE_RUNTIME_VERSION="2.5.1"):
                with mock.patch("subprocess.run") as run:
                    exec(script, {})
                    self.assertEqual(run.call_args_list, [mock.call(args, check=True) for args in expected])
                for index in range(len(expected)):
                    with mock.patch("subprocess.run", side_effect=[None] * index + [RuntimeError("failed")]):
                        with self.assertRaisesRegex(RuntimeError, "failed"):
                            exec(script, {})

    def test_native_proof_marker_and_release_consumers_are_exact_and_nonprivileged(self):
        native = (ROOT / ".github/workflows/native-permission-api.yml").read_text(encoding="utf-8")
        release_workflow = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
        qualification = (ROOT / ".github/workflows/release-qualification.yml").read_text(encoding="utf-8")
        self.assertIn("name: ${{ steps.prepare_native_proof.outputs.marker }}", native)
        self.assertIn("github.event_name == 'workflow_dispatch'", native)
        self.assertIn("github.ref == 'refs/heads/develop'", native)
        self.assertIn("GITHUB_WORKFLOW_REF -cne $expectedWorkflowRef", native)
        self.assertIn("steps.native_probes.conclusion", native)
        self.assertIn("steps.verify_clean.conclusion", native)
        self.assertIn("workflow=$workflowBlob", native)
        for output in (
            "opencode_runtime_version",
            "opencode_runtime_tag",
            "opencode_runtime_npm_integrity",
            "native_proof_run_id",
            "native_proof_attempt",
            "native_proof_source_sha",
            "native_proof_source_tree",
            "native_proof_workflow_blob",
            "fast_proof_run_id",
            "fast_proof_attempt",
            "fast_proof_workflow_id",
            "fast_proof_source_sha",
        ):
            self.assertIn(f"{output}: ${{{{ steps.plan.outputs.{output} }}}}", release_workflow)
        publisher = extract_release_job_script("publish")
        compile(publisher, "release-publish.yml", "exec")
        self.assertIn("def recheck_native_proof():", publisher)
        self.assertIn("def recheck_fast_proof():", publisher)
        self.assertIn("FAST / Windows", publisher)
        self.assertIn("def current_npm_runtime():", publisher)
        self.assertIn("OPENCODE_RELEASE_TARGET_STALE", publisher)
        self.assertIn("NATIVE_PROOF_SOURCE_MISMATCH", publisher)
        public_request = publisher.split("def public_json(", 1)[1].split("def validate_marker", 1)[0]
        self.assertIn("authorize_proof_metadata(request, host, path, query, purpose)", public_request)
        for name in ("tag", "draft", "publish"):
            script = extract_release_job_script(name)
            compile(script, f"release-{name}.yml", "exec")
            self.assertIn("def recheck_fast_proof():", script)
            self.assertIn('os.environ["FAST_PROOF_RUN_ID"]', script)
            self.assertIn('os.environ["FAST_PROOF_ATTEMPT"]', script)
            self.assertIn('os.environ["FAST_PROOF_WORKFLOW_ID"]', script)
            self.assertIn('os.environ["FAST_PROOF_SOURCE_SHA"]', script)
        self.assertIn(
            "verify-opencode-release-compatibility",
            qualification,
        )
        self.assertNotIn("actions: read", qualification)
        self.assertNotIn("contents: write", qualification)
        self.assertIn("NATIVE_WORKFLOW_ID = 413329232", (ROOT / ".github/release.py").read_text(encoding="utf-8"))

    def test_authenticated_clients_and_writers_never_follow_redirects(self):
        repo = release.REPOSITORY
        root = f"https://api.github.com/repos/{repo}"
        token = "offline-test-token"
        clients = {
            "candidate": lambda: release.GitHub(token, repo).get("/releases/latest"),
            "qualification": lambda: release.ReadOnlyGitHub(token).get("/releases/latest"),
        }
        for name in ("tag", "draft", "publish"):
            tree = ast.parse(extract_release_job_script(name))
            helpers = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                       and node.name in ("open_authenticated", "open_api")]
            scope = {"repo": repo, "urllib": urllib, "os": os, "re": re}
            exec(compile(ast.Module(body=helpers, type_ignores=[]), "writer", "exec"), scope)
            url = root + "/releases"
            if name == "draft":
                url = f"https://uploads.github.com/repos/{repo}/releases/42/assets?name=install-olympus.sh"
            clients[name] = lambda api=scope["open_api"], url=url: api(
                urllib.request.Request(url, data=b"fixture", method="POST"), 10
            )
            with self.assertRaisesRegex(SystemExit, "GITHUB_API_ROUTE_INVALID"):
                scope["open_api"](urllib.request.Request("https://example.invalid/repos/" + repo + "/"), 10)

        tree = ast.parse(extract_promotion_guard_script())
        helpers = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))]
        guard = {"urllib": urllib, "os": os}
        exec(compile(ast.Module(body=helpers, type_ignores=[]), "promotion", "exec"), guard)
        clients["promotion"] = lambda: guard["open_api"](urllib.request.Request(root + "/pulls/1"))

        for name, call in clients.items():
            for location in (root + "/other", "https://example.invalid/redirect"):
                with self.subTest(client=name, location=location), mock.patch.dict(
                    os.environ, GITHUB_TOKEN=token
                ), mock.patch("urllib.request.HTTPSHandler.https_open") as send:
                    response = urllib.response.addinfourl(
                        io.BytesIO(b""), {"location": location}, root, 302
                    )
                    response.msg = "Found"
                    send.return_value = response
                    with self.assertRaisesRegex((release.ReleaseError, SystemExit), "(GITHUB|PROMOTION)_API_REDIRECT"):
                        call()
                    send.assert_called_once()
                    request = send.call_args.args[0]
                    self.assertEqual(request.get_header("Authorization"), "Bearer " + token)
                    self.assertNotIn("Authorization", request.headers)

    def test_windows_lifecycle_uses_current_release_and_scoped_token(self):
        workflow = (ROOT / ".github/workflows/public-windows-lifecycle.yml").read_text(encoding="utf-8")
        script = (ROOT / "tests/release/verify-windows-public-lifecycle.ps1").read_text(encoding="utf-8")
        self.assertIn("contents: read", workflow)
        self.assertNotIn(": write", workflow)
        self.assertIn("OLYMPUS_LIFECYCLE_TOKEN: ${{ github.token }}", workflow)
        self.assertNotRegex(script, r"v\d+\.\d+\.\d+")
        self.assertIn("$Version = [string]$latest.tag_name", script)
        self.assertIn("$ExpectedCommit = [string]$latest.target_commitish", script)
        self.assertIn("$tag.object.sha -cne $ExpectedCommit", script)
        self.assertIn("Get-GitBlobSha1 $assetBytes", script)
        self.assertIn("-Headers $Headers -MaximumRedirection 0", script)
        self.assertIn('StartsWith("$ApiRoot/", [StringComparison]::Ordinal)', script)
        self.assertLess(script.index("Remove-Item Env:OLYMPUS_LIFECYCLE_TOKEN"),
                        script.index("Invoke-ChildPwsh $latestInstallerPath"))
        self.assertNotIn("$RawHeaders.Authorization", script)
        self.assertIn("PUBLIC_UV_VERSION_MISMATCH", script)
        self.assertIn("PUBLIC_UV_UNINSTALL_INCOMPLETE", script)

    def test_writer_proof_token_is_repository_bound_and_not_redirected(self):
        for name in ("tag", "draft", "publish"):
            with self.subTest(writer=name):
                tree = ast.parse(extract_release_job_script(name))
                guard = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                             and node.name == "authorize_proof_metadata")
                namespace = {"repo": release.REPOSITORY, "urllib": urllib, "os": os, "re": re}
                exec(compile(ast.Module(body=[guard], type_ignores=[]), "proof-route", "exec"), namespace)
                authorize = namespace["authorize_proof_metadata"]
                path = f"/repos/{release.REPOSITORY}/actions/runs/12345"
                url = "https://api.github.com" + path
                with mock.patch.dict(os.environ, {"GITHUB_TOKEN": "offline-test-token"}):
                    request = urllib.request.Request(url)
                    authorize(request, "api.github.com", path, {}, "NATIVE_PROOF_RUN")
                    self.assertEqual(request.get_header("Authorization"), "Bearer offline-test-token")
                    redirected = urllib.request.HTTPRedirectHandler().redirect_request(
                        request, None, 302, "Found", {}, "https://example.invalid/redirect"
                    )
                    self.assertFalse(redirected.has_header("Authorization"))
                    npm = urllib.request.Request("https://registry.npmjs.org/%40opencode%2fcli/latest")
                    authorize(npm, "registry.npmjs.org", "/@opencode/cli/latest", {}, "OPENCODE_NPM")
                    self.assertFalse(npm.has_header("Authorization"))
                    for invalid_url, invalid_path in (
                        (url.replace("api.github.com", "example.invalid"), path),
                        (url.replace("api.github.com", "api.github.com.example.invalid"), path),
                        (url + "?unexpected=1", path),
                        ("https://api.github.com/repos/other/repo/actions/runs/12345",
                         "/repos/other/repo/actions/runs/12345"),
                        (f"https://api.github.com/repos/{release.REPOSITORY}/releases/latest",
                         f"/repos/{release.REPOSITORY}/releases/latest"),
                    ):
                        rejected = urllib.request.Request(invalid_url)
                        with self.assertRaisesRegex(SystemExit, "NATIVE_PROOF_RUN_ROUTE_INVALID"):
                            authorize(rejected, "api.github.com", invalid_path, {}, "NATIVE_PROOF_RUN")
                        self.assertFalse(rejected.has_header("Authorization"))

    def test_hosted_qualification_is_separate_and_read_only(self):
        text = (ROOT / ".github/workflows/release-qualification.yml").read_text(encoding="utf-8")
        self.assertRegex(text, r"on:\s*\n\s+workflow_dispatch:")
        self.assertIn("permissions: {}", text)
        self.assertIn("contents: read", text)
        self.assertIn("pull-requests: read", text)
        self.assertNotIn("contents: write", text)
        self.assertNotIn("secrets.", text)
        self.assertIn("vars.OLYMPUS_RELEASE_ENABLED == 'false'", text)
        self.assertIn("github.ref == 'refs/heads/develop'", text)
        self.assertIn("persist-credentials: false", text)
        self.assertIn("GITHUB_TOKEN: ${{ github.token }}", text)
        self.assertIn("qualify-hosted-readonly", text)

    def test_release_helper_does_not_publish_and_checks_public_bytes(self):
        helper = (ROOT / ".github/release.py").read_text(encoding="utf-8")
        self.assertIn('"/releases/latest"', helper)
        self.assertIn("PUBLIC_ASSET_BYTES_MISMATCH", helper)
        self.assertIn("immutable", helper)
        self.assertIn("contents", (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
