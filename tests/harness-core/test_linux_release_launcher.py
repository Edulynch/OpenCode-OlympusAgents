"""Offline trust-boundary tests for the Linux immutable-release coordinator."""

from __future__ import annotations

import base64
from contextlib import redirect_stderr, redirect_stdout
import importlib.util
import io
import json
import os
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
SPEC = importlib.util.spec_from_file_location(
    "olympus_linux_release_launcher", ROOT / "scripts/launch-latest.py",
)
LAUNCHER = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = LAUNCHER
SPEC.loader.exec_module(LAUNCHER)


class FakeTransport:
    def __init__(self, documents=None, blobs=None):
        self.documents = documents or {}
        self.blobs = blobs or {}
        self.urls = []

    def get(self, url: str, *, limit: int):
        self.urls.append(url)
        if url in self.documents:
            raw = self.documents[url]
        elif url in self.blobs:
            raw = self.blobs[url]
        else:
            raise AssertionError(f"Unexpected release request: {url}")
        if len(raw) > limit:
            raise AssertionError("Test fixture unexpectedly exceeds transport bound.")
        return url, raw


class LinuxReleaseLauncher(unittest.TestCase):
    def setUp(self):
        self.version = "v1.2.3"
        self.commit = "a" * 40
        self.tree_sha = "b" * 40
        self.release = LAUNCHER.Release(
            self.version, self.commit, self.tree_sha, "2020-01-01T00:00:00Z",
        )
        self.files = {}
        for path in LAUNCHER._RELEASE_FILES:
            if path == "install.ps1":
                content = (
                    f"[string]$Version = '{self.version}'\n"
                    f"$ReleaseVersion = '{self.version}'\n"
                ).encode()
            else:
                content = ("fixture payload: " + path + "\n").encode()
            self.files[path] = content
        self.hashes = {
            path: LAUNCHER._git_blob_sha(raw) for path, raw in self.files.items()
        }

    def _documents(self, *, release_changes=None, commit=None, tag=None):
        version = tag or self.version
        release_value = {
            "immutable": True, "draft": False, "prerelease": False,
            "tag_name": version, "published_at": "2020-01-01T00:00:00Z",
        }
        release_value.update(release_changes or {})
        version = release_value["tag_name"]
        commit_value = {
            "sha": commit or self.commit,
            "commit": {"tree": {"sha": self.tree_sha}},
        }
        return {
            f"{LAUNCHER._API}/releases/{'tags/' + tag if tag else 'latest'}":
                json.dumps(release_value).encode(),
            f"{LAUNCHER._API}/commits/{version}": json.dumps(commit_value).encode(),
        }

    def _tree_document(self):
        entries = [
            {"path": path, "type": "blob", "mode": "100644", "sha": digest}
            for path, digest in sorted(self.hashes.items())
        ]
        entries.append({
            "path": "tests/fixture.md", "type": "blob", "mode": "100644", "sha": "c" * 40,
        })
        return json.dumps({
            "sha": self.tree_sha, "truncated": False, "tree": entries,
        }).encode()

    def _archive(self, *, extra=None, changes=None):
        root_name = f"{LAUNCHER._OWNER}-{LAUNCHER._REPOSITORY}-{self.commit[:7]}"
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode="w:gz", format=tarfile.USTAR_FORMAT) as archive:
            root = tarfile.TarInfo(root_name + "/")
            root.type = tarfile.DIRTYPE
            root.mode = 0o755
            archive.addfile(root)
            directories = set()
            for name in self.files:
                parts = name.split("/")[:-1]
                for index in range(1, len(parts) + 1):
                    directories.add("/".join(parts[:index]))
            for name in sorted(directories):
                entry = tarfile.TarInfo(root_name + "/" + name + "/")
                entry.type = tarfile.DIRTYPE
                entry.mode = 0o755
                archive.addfile(entry)
            contents = dict(self.files)
            contents.update(changes or {})
            for name, raw in sorted(contents.items()):
                entry = tarfile.TarInfo(root_name + "/" + name)
                entry.size = len(raw)
                entry.mode = 0o644
                archive.addfile(entry, io.BytesIO(raw))
            if extra is not None:
                archive.addfile(extra)
        return stream.getvalue()

    def _source_release_files(self):
        from olympus.cli import load_renderer

        # Render generated release members in memory; checked-in .opencode outputs may lag.
        generated = {
            path.relative_to(ROOT).as_posix(): content
            for path, content in load_renderer(ROOT).outputs_for(ROOT, "opencode").items()
        }
        return {
            path: (
                generated[path].encode("utf-8")
                if path in generated else (ROOT / Path(path)).read_bytes()
            )
            for path in LAUNCHER._RELEASE_FILES
        }

    def _bootstrap_transport(self, *, include_tree=False, archive=False, tag=None):
        self.files["scripts/launch-latest.py"] = (
            ROOT / "scripts" / "launch-latest.py"
        ).read_bytes()
        self.hashes = {
            path: LAUNCHER._git_blob_sha(raw) for path, raw in self.files.items()
        }
        documents = self._documents(tag=tag)
        launcher = self.files["scripts/launch-latest.py"]
        blob_sha = LAUNCHER._git_blob_sha(launcher)
        documents[f"{LAUNCHER._API}/contents/scripts/launch-latest.py?ref={self.commit}"] = json.dumps({
            "type": "file", "path": "scripts/launch-latest.py", "encoding": "base64",
            "size": len(launcher), "sha": blob_sha, "content": base64.b64encode(launcher).decode(),
            "html_url": (
                f"https://github.com/{LAUNCHER._OWNER}/{LAUNCHER._REPOSITORY}"
                f"/blob/{self.commit}/scripts/launch-latest.py"
            ),
        }).encode()
        blobs = {}
        if include_tree:
            documents[f"{LAUNCHER._API}/git/trees/{self.tree_sha}?recursive=1"] = self._tree_document()
        if archive:
            _, archive_url = LAUNCHER._archive_root_name(self.commit)
            blobs[archive_url] = self._archive()
        return FakeTransport(documents, blobs), (self.version, self.commit, blob_sha)

    def _public_script_path(self, temporary: Path) -> Path:
        path = temporary / "launch-latest.py"
        path.write_bytes((ROOT / "scripts" / "launch-latest.py").read_bytes())
        return path

    def test_release_selection_requires_immutable_published_stable_identity(self):
        transport = FakeTransport(self._documents())
        self.assertEqual(self.release, LAUNCHER._select_latest(transport))
        self.assertEqual([
            f"{LAUNCHER._API}/releases/latest",
            f"{LAUNCHER._API}/commits/{self.version}",
        ], transport.urls)

        for changes in (
            {"immutable": False},
            {"draft": True},
            {"prerelease": True},
            {"tag_name": "v1.2.3-rc.1"},
            {"tag_name": "v01.2.3"},
            {"published_at": "2099-01-01T00:00:00Z"},
        ):
            with self.subTest(changes=changes):
                transport = FakeTransport(self._documents(release_changes=changes))
                with self.assertRaises(LAUNCHER.ReleaseError):
                    LAUNCHER._select_latest(transport)
                self.assertEqual(1, len(transport.urls), "invalid release must not resolve or fetch source")

        transport = FakeTransport(self._documents(commit="not-a-commit"))
        with self.assertRaisesRegex(LAUNCHER.ReleaseError, "full commit SHA"):
            LAUNCHER._select_latest(transport)

    def test_v015_tag_uses_current_identity_and_exact_release_inventory(self):
        version = "v0.15.0"
        documents = {
            f"{LAUNCHER._API}/releases/latest": json.dumps({
                "immutable": True, "draft": False, "prerelease": False,
                "tag_name": version, "published_at": "2020-01-01T00:00:00Z",
            }).encode(),
            f"{LAUNCHER._API}/commits/{version}": json.dumps({
                "sha": self.commit, "commit": {"tree": {"sha": self.tree_sha}},
            }).encode(),
        }
        transport = FakeTransport(documents)
        release = LAUNCHER._select_latest(transport)
        self.assertEqual(
            LAUNCHER.Release(version, self.commit, self.tree_sha, "2020-01-01T00:00:00Z"),
            release,
        )

        tree_url = f"{LAUNCHER._API}/git/trees/{self.tree_sha}?recursive=1"
        current_entries = [
            {"path": path, "type": "blob", "mode": "100644", "sha": self.hashes[path]}
            for path in sorted(LAUNCHER._RELEASE_FILES)
        ]
        transport.documents[tree_url] = json.dumps({
            "sha": self.tree_sha, "truncated": False, "tree": current_entries,
        }).encode()
        self.assertEqual(
            LAUNCHER._RELEASE_FILES,
            frozenset(LAUNCHER._fetch_tree(transport, release)),
        )

        transport.documents[tree_url] = json.dumps({
            "sha": self.tree_sha,
            "truncated": False,
            "tree": [entry for entry in current_entries if entry["path"] != ".project-version"],
        }).encode()
        with self.assertRaisesRegex(LAUNCHER.ReleaseError, r"missing required payload files: \.project-version"):
            LAUNCHER._fetch_tree(transport, release)

        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary)
            (source / "install.ps1").write_text(
                "[string]$Version = 'v0.15.0'\n$ReleaseVersion = 'v0.15.0'\n",
                encoding="utf-8",
            )
            from olympus import global_install
            from olympus.cli import release_version

            with mock.patch.object(global_install, "_candidate") as candidate:
                with self.assertRaisesRegex(
                    LAUNCHER.ReleaseError, "Canonical release source failed package validation",
                ):
                    LAUNCHER._validate_source(
                        source,
                        (global_install, None, SimpleNamespace(release_version=release_version)),
                        release,
                        {path: self.hashes[path] for path in LAUNCHER._RELEASE_FILES},
                    )
            candidate.assert_not_called()

    def test_package_resource_resolution_fails_closed_without_wheel_payload(self):
        from olympus import package_resources

        with (
            mock.patch.object(package_resources, "_is_checkout", return_value=False),
            mock.patch.object(package_resources, "_has_bundled_resources", return_value=False),
        ):
            with self.assertRaisesRegex(
                package_resources.PackageResourceError, "missing its bundled source resources",
            ):
                package_resources.source_root()

    def test_missing_package_resource_helper_does_not_fall_back_to_package_parent(self):
        from olympus import cli

        missing = ModuleNotFoundError("missing helper")
        missing.name = f"{cli.__package__}.package_resources"
        with mock.patch.object(cli.importlib, "import_module", side_effect=missing):
            with self.assertRaisesRegex(cli.CLIError, "missing its required source-resource helper"):
                cli._package_resources()

    def test_tag_selection_requires_exact_immutable_published_stable_identity(self):
        endpoint = f"{LAUNCHER._API}/releases/tags/{self.version}"
        transport = FakeTransport(self._documents(tag=self.version))
        self.assertEqual(self.release, LAUNCHER._select_tag(transport, self.version))
        self.assertEqual([endpoint, f"{LAUNCHER._API}/commits/{self.version}"], transport.urls)

        for changes in (
            {"immutable": False},
            {"draft": True},
            {"prerelease": True},
            {"tag_name": "v1.2.3-rc.1"},
            {"tag_name": "v1.2.4"},
            {"tag_name": "v01.2.3"},
            {"published_at": "2099-01-01T00:00:00Z"},
        ):
            with self.subTest(changes=changes):
                transport = FakeTransport(self._documents(
                    tag=self.version, release_changes=changes,
                ))
                with self.assertRaises(LAUNCHER.ReleaseError):
                    LAUNCHER._select_tag(transport, self.version)
                self.assertEqual([endpoint], transport.urls,
                                 "invalid tag metadata must not resolve a commit or fetch source")

        transport = FakeTransport()
        with self.assertRaisesRegex(LAUNCHER.ReleaseError, "stable Olympus version"):
            LAUNCHER._select_tag(transport, "v01.2.3")
        self.assertEqual([], transport.urls, "malformed tags must fail before transport")

    def test_embedded_shell_selection_uses_exact_tag_url_and_requires_tag_match(self):
        installer = (ROOT / "install-olympus.sh").read_text(encoding="utf-8")
        marker = "exec python3 -I -S -B - \"$@\" <<'PY'\n"
        body = installer.split(marker, 1)[1].rsplit("\nPY", 1)[0]
        body, entry, _ = body.rpartition("\nraise SystemExit(main())")
        self.assertTrue(entry, "expected the shell's embedded Python entry point")
        namespace = {"__name__": "linux_installer_fixture"}
        exec(compile(body, "install-olympus.sh", "exec"), namespace)

        raw = b"offline launcher fixture\nprefix # Olympus pinned-install protocol: 1 suffix\n"
        blob_sha = LAUNCHER._git_blob_sha(raw)
        urls = (
            f"{namespace['API']}/releases/latest",
            f"{namespace['API']}/commits/{self.version}",
            f"{namespace['API']}/contents/scripts/launch-latest.py?ref={self.commit}",
        )
        documents = {
            urls[0]: {
                "immutable": True, "draft": False, "prerelease": False,
                "tag_name": self.version, "published_at": "2020-01-01T00:00:00Z",
            },
            urls[1]: {"sha": self.commit},
            urls[2]: {
                "type": "file", "path": "scripts/launch-latest.py", "encoding": "base64",
                "size": len(raw), "sha": blob_sha, "content": base64.b64encode(raw).decode(),
                "html_url": (
                    f"https://github.com/{LAUNCHER._OWNER}/{LAUNCHER._REPOSITORY}"
                    f"/blob/{self.commit}/scripts/launch-latest.py"
                ),
            },
        }
        for requested, release_url in (
            (None, urls[0]),
            (self.version, f"{namespace['API']}/releases/tags/{self.version}"),
        ):
            with self.subTest(requested=requested):
                selected_documents = dict(documents)
                selected_documents[release_url] = selected_documents.pop(urls[0])

                def get_document(url, limit=4 * 1024 * 1024):
                    self.assertLessEqual(len(json.dumps(selected_documents[url]).encode()), limit)
                    return selected_documents[url]

                get_json = mock.Mock(side_effect=get_document)
                with mock.patch.dict(namespace, {"json_object": get_json}):
                    selected = namespace["selected_release"](requested)
                self.assertEqual((self.version, self.commit, blob_sha, raw), selected)
                self.assertEqual([release_url, urls[1], urls[2]],
                                 [call.args[0] for call in get_json.call_args_list])
                get_json.reset_mock()
                completed = SimpleNamespace(
                    stdout=json.dumps({
                        "schema_version": 1, "operation": "install", "result": "ok",
                        "context": {}, "data": {}, "issues": [],
                    }),
                    stderr="", returncode=0,
                )
                dispatch = mock.Mock(return_value=completed)
                original_tempdir = namespace["tempfile"].TemporaryDirectory
                output = io.StringIO()
                with (
                    mock.patch.dict(namespace, {"json_object": get_json}),
                    mock.patch.object(namespace["sys"], "argv", [
                        "-", requested or "install", "--json",
                    ]),
                    mock.patch.object(namespace["subprocess"], "run", dispatch),
                    mock.patch.object(
                        namespace["tempfile"], "TemporaryDirectory",
                        wraps=original_tempdir,
                    ) as tempdir,
                    redirect_stdout(output),
                ):
                    code = namespace["main"]()
                if requested is None:
                    self.assertEqual(0, code)
                    dispatch.assert_called_once()
                    tempdir.assert_called_once()
                else:
                    self.assertEqual(3, code)
                    dispatch.assert_not_called()
                    tempdir.assert_not_called()
                    self.assertIn(
                        "pinned-install-not-supported",
                        json.loads(output.getvalue())["issues"][0]["message"],
                    )
                self.assertEqual(
                    [release_url, urls[1], urls[2]],
                    [call.args[0] for call in get_json.call_args_list],
                    "pin rejection must not fall back to latest or make another request",
                )

        marked_raw = (ROOT / "scripts" / "launch-latest.py").read_bytes()
        marked_contents = {
            **documents[urls[2]],
            "size": len(marked_raw),
            "sha": LAUNCHER._git_blob_sha(marked_raw),
            "content": base64.b64encode(marked_raw).decode(),
        }
        selected_documents = dict(documents)
        tag_url = f"{namespace['API']}/releases/tags/{self.version}"
        selected_documents[tag_url] = selected_documents.pop(urls[0])
        selected_documents[urls[2]] = marked_contents
        get_json = mock.Mock(side_effect=get_document)
        dispatch = mock.Mock(return_value=completed)
        with (
            mock.patch.dict(namespace, {"json_object": get_json}),
            mock.patch.object(namespace["sys"], "argv", ["-", self.version, "--json"]),
            mock.patch.object(namespace["subprocess"], "run", dispatch),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(0, namespace["main"]())
        self.assertIn("--_pinned", dispatch.call_args.args[0])
        self.assertEqual(
            [tag_url, urls[1], urls[2]],
            [call.args[0] for call in get_json.call_args_list],
        )

        mismatched = dict(documents)
        mismatched[urls[0]] = {
            **documents[urls[0]], "tag_name": "v1.2.4",
        }
        tag_url = f"{namespace['API']}/releases/tags/{self.version}"
        mismatched[tag_url] = mismatched.pop(urls[0])
        get_json = mock.Mock(
            side_effect=lambda url, limit=4 * 1024 * 1024: mismatched[url],
        )
        with mock.patch.dict(namespace, {"json_object": get_json}):
            with self.assertRaisesRegex(ValueError, "does not match"):
                namespace["selected_release"](self.version)
        self.assertEqual([tag_url], [call.args[0] for call in get_json.call_args_list])

    def test_embedded_shell_passes_pin_only_for_explicit_tag(self):
        installer = (ROOT / "install-olympus.sh").read_text(encoding="utf-8")
        marker = "exec python3 -I -S -B - \"$@\" <<'PY'\n"
        body = installer.split(marker, 1)[1].rsplit("\nPY", 1)[0]
        body, entry, _ = body.rpartition("\nraise SystemExit(main())")
        self.assertTrue(entry, "expected the shell's embedded Python entry point")
        namespace = {"__name__": "linux_installer_fixture"}
        exec(compile(body, "install-olympus.sh", "exec"), namespace)
        for target, requested, action in (
            (self.version, self.version, "install"),
            ("install", None, "install"),
            ("uninstall", None, "uninstall"),
        ):
            with self.subTest(target=target):
                payload = {
                    "schema_version": 1, "operation": action, "result": "preview",
                    "context": {}, "data": {}, "issues": [],
                }
                completed = SimpleNamespace(
                    stdout=json.dumps(payload), stderr="", returncode=0,
                )
                launcher = (
                    (ROOT / "scripts" / "launch-latest.py").read_bytes()
                    if requested is not None else b"legacy coordinator fixture\n"
                )
                selected = mock.Mock(
                    return_value=(self.version, self.commit, "d" * 40, launcher),
                )
                with (
                    mock.patch.object(namespace["sys"], "argv", ["-", target, "--dry-run", "--json"]),
                    mock.patch.object(
                        namespace["subprocess"], "run", return_value=completed,
                    ) as run,
                    mock.patch.dict(namespace, {"selected_release": selected}),
                    redirect_stdout(io.StringIO()),
                ):
                    self.assertEqual(0, namespace["main"]())
                selected.assert_called_once_with(requested)
                command = run.call_args.args[0]
                self.assertEqual(action, command[5])
                bootstrap_index = command.index("--_bootstrap")
                self.assertEqual(
                    [self.version, self.commit, "d" * 40],
                    command[bootstrap_index + 1:bootstrap_index + 4],
                )
                self.assertEqual(requested is not None, "--_pinned" in command)
                self.assertIn("--dry-run", command)

        selected_release = mock.Mock()
        with (
            mock.patch.object(namespace["sys"], "argv", ["-", "v1.2.3-beta"]),
            mock.patch.dict(namespace, {"selected_release": selected_release}),
            redirect_stderr(io.StringIO()),
        ):
            with self.assertRaises(SystemExit):
                namespace["main"]()
        selected_release.assert_not_called()

    def test_embedded_shell_force_uses_latest_update_and_requires_supported_launcher(self):
        installer = (ROOT / "install-olympus.sh").read_text(encoding="utf-8")
        marker = "exec python3 -I -S -B - \"$@\" <<'PY'\n"
        body = installer.split(marker, 1)[1].rsplit("\nPY", 1)[0]
        body, entry, _ = body.rpartition("\nraise SystemExit(main())")
        self.assertTrue(entry, "expected the shell's embedded Python entry point")
        namespace = {"__name__": "linux_installer_fixture"}
        exec(compile(body, "install-olympus.sh", "exec"), namespace)
        launcher = (ROOT / "scripts" / "launch-latest.py").read_bytes()
        payload = {
            "schema_version": 1, "operation": "update", "result": "ok",
            "context": {}, "data": {}, "issues": [],
        }
        selected = mock.Mock(
            return_value=(self.version, self.commit, "d" * 40, launcher),
        )
        dispatch = mock.Mock(return_value=SimpleNamespace(
            stdout=json.dumps(payload), stderr="", returncode=0,
        ))
        with (
            mock.patch.object(namespace["sys"], "argv", ["-", "--force", "--json"]),
            mock.patch.object(namespace["subprocess"], "run", dispatch),
            mock.patch.dict(namespace, {"selected_release": selected}),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(0, namespace["main"]())
        selected.assert_called_once_with(None)
        command = dispatch.call_args.args[0]
        self.assertEqual("update", command[5])
        self.assertIn("--force", command)
        self.assertNotIn("--_pinned", command)
        self.assertNotIn("--dry-run", command)

        for arguments in (
            ["-", self.version, "--force"],
            ["-", "uninstall", "--force"],
            ["-", "--force", "--dry-run"],
        ):
            selected.reset_mock()
            with (
                mock.patch.object(namespace["sys"], "argv", arguments),
                mock.patch.dict(namespace, {"selected_release": selected}),
                redirect_stderr(io.StringIO()),
            ):
                with self.assertRaises(SystemExit):
                    namespace["main"]()
            selected.assert_not_called()

        selected.reset_mock(return_value=True)
        dispatch.reset_mock()
        with (
            mock.patch.object(namespace["sys"], "argv", ["-", "--force", "--json"]),
            mock.patch.object(namespace["subprocess"], "run", dispatch),
            mock.patch.dict(namespace, {
                "selected_release": mock.Mock(return_value=(
                    self.version, self.commit, "d" * 40, b"unsupported old launcher\n",
                )),
            }),
            redirect_stdout(io.StringIO()) as output,
        ):
            self.assertEqual(3, namespace["main"]())
        self.assertIn(
            "force-update-not-supported",
            json.loads(output.getvalue())["issues"][0]["message"],
        )
        dispatch.assert_not_called()

    def test_pinned_coordinator_option_is_bound_to_bootstrap_install(self):
        blob_sha = "d" * 40
        response = LAUNCHER._response("install", False, None)
        with mock.patch.object(LAUNCHER, "run_action", return_value=(response, 0)) as route:
            with redirect_stdout(io.StringIO()):
                self.assertEqual(0, LAUNCHER.main([
                    "install", "--_response", "--_bootstrap",
                    self.version, self.commit, blob_sha, "--_pinned",
                ]))
        route.assert_called_once_with(
            "install", dry_run=False,
            bootstrap=(self.version, self.commit, blob_sha),
            pinned_bootstrap=True,
        )
        with redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                LAUNCHER.main(["install", "--_pinned"])
        response = LAUNCHER._response("update", False, None)
        with mock.patch.object(LAUNCHER, "run_action", return_value=(response, 0)) as route:
            with redirect_stdout(io.StringIO()):
                self.assertEqual(0, LAUNCHER.main([
                    "update", "--force", "--_response",
                ]))
        route.assert_called_once_with(
            "update", dry_run=False, bootstrap=None, pinned_bootstrap=False, force=True,
        )

        transport = FakeTransport()
        with self.assertRaisesRegex(LAUNCHER.ReleaseError, "stable bootstrap install identity"):
            LAUNCHER.run_action(
                "install", bootstrap=("v01.2.3", self.commit, blob_sha),
                pinned_bootstrap=True, transport=transport,
            )
        self.assertEqual([], transport.urls)

    def test_launcher_contents_are_bound_to_official_path_commit_and_git_blob(self):
        raw = b"official launcher fixture\n"
        blob_sha = LAUNCHER._git_blob_sha(raw)
        response = {
            "type": "file", "path": "scripts/launch-latest.py", "encoding": "base64",
            "size": len(raw), "sha": blob_sha, "content": base64.b64encode(raw).decode(),
            "html_url": (
                f"https://github.com/{LAUNCHER._OWNER}/{LAUNCHER._REPOSITORY}"
                f"/blob/{self.commit}/scripts/launch-latest.py"
            ),
        }
        url = f"{LAUNCHER._API}/contents/scripts/launch-latest.py?ref={self.commit}"
        transport = FakeTransport({url: json.dumps(response).encode()})
        self.assertEqual((raw, blob_sha), LAUNCHER._fetch_launcher(transport, self.release))

        response["path"] = "scripts/side-loaded.py"
        transport = FakeTransport({url: json.dumps(response).encode()})
        with self.assertRaisesRegex(LAUNCHER.ReleaseError, "expected launcher file"):
            LAUNCHER._fetch_launcher(transport, self.release)

    def test_bootstrap_transfer_rechecks_release_tuple_and_executing_blob(self):
        raw = b"isolated official launcher bytes\n"
        blob_sha = LAUNCHER._git_blob_sha(raw)
        url = f"{LAUNCHER._API}/contents/scripts/launch-latest.py?ref={self.commit}"
        metadata = {
            "type": "file", "path": "scripts/launch-latest.py", "encoding": "base64",
            "size": len(raw), "sha": blob_sha, "content": base64.b64encode(raw).decode(),
            "html_url": (
                f"https://github.com/{LAUNCHER._OWNER}/{LAUNCHER._REPOSITORY}"
                f"/blob/{self.commit}/scripts/launch-latest.py"
            ),
        }
        with tempfile.TemporaryDirectory() as temporary:
            script = Path(temporary) / "launch-latest.py"
            script.write_bytes(raw)
            transport = FakeTransport({url: json.dumps(metadata).encode()})
            LAUNCHER._verify_bootstrap(
                transport, self.release,
                (self.version, self.commit, blob_sha), script,
            )
            with self.assertRaisesRegex(LAUNCHER.ReleaseError, "changed after"):
                LAUNCHER._verify_bootstrap(
                    transport, self.release,
                    ("v9.9.9", self.commit, blob_sha), script,
                )
        self.assertEqual([url], transport.urls)

    def test_archive_stages_only_tree_verified_allowlisted_files(self):
        tree_url = f"{LAUNCHER._API}/git/trees/{self.tree_sha}?recursive=1"
        archive_url = (
            f"https://codeload.github.com/{LAUNCHER._OWNER}/{LAUNCHER._REPOSITORY}"
            f"/legacy.tar.gz/{self.commit}"
        )
        transport = FakeTransport(
            {tree_url: self._tree_document()},
            {archive_url: self._archive()},
        )
        tree = LAUNCHER._fetch_tree(transport, self.release)
        with tempfile.TemporaryDirectory() as temporary:
            source = LAUNCHER._download_source(
                transport, self.release, tree, Path(temporary),
            )
            files = {
                path.relative_to(source).as_posix()
                for path in source.rglob("*") if path.is_file()
            }
            self.assertEqual(LAUNCHER._RELEASE_FILES, files)
            self.assertEqual(self.files["install.ps1"], (source / "install.ps1").read_bytes())
            self.assertFalse((source / "tests/fixture.md").exists())

    def test_archive_rejects_escape_links_and_git_tree_byte_mismatch(self):
        tree = dict(self.hashes)
        with tempfile.TemporaryDirectory() as temporary:
            for name, member in (
                ("escape", tarfile.TarInfo("../escape")),
                ("link", tarfile.TarInfo(
                    f"{LAUNCHER._OWNER}-{LAUNCHER._REPOSITORY}-{self.commit[:7]}/foreign-link"
                )),
            ):
                with self.subTest(member=name):
                    if name == "link":
                        member.type = tarfile.SYMTYPE
                        member.linkname = "outside"
                    else:
                        member.name = (
                            f"{LAUNCHER._OWNER}-{LAUNCHER._REPOSITORY}-{self.commit[:7]}/../escape"
                        )
                    raw = self._archive(extra=member)
                    with self.assertRaises(LAUNCHER.ReleaseError):
                        LAUNCHER._extract_archive(
                            raw, self.release, tree, Path(temporary) / name,
                        )

            changed = dict(self.files)
            changed["olympus/cli.py"] = b"tampered but parseable\n"
            with self.assertRaisesRegex(LAUNCHER.ReleaseError, "immutable Git tree"):
                LAUNCHER._extract_archive(
                    self._archive(changes=changed), self.release, tree,
                    Path(temporary) / "mismatch",
                )

    def test_release_inventory_matches_uv_source_allowlist_and_renderer_outputs(self):
        from olympus.cli import load_renderer

        expected_roles = {
            "kael", "atlas", "veyra", "kovan", "nox", "vera", "helios", "talos", "thales",
        }
        self.assertEqual(expected_roles, set(LAUNCHER._ROLE_NAMES))
        expected_commands = {
            "olympus.ultra", "olympus.performance", "olympus.performance-ultra",
        }
        self.assertEqual(
            expected_roles,
            {Path(path).stem for path in LAUNCHER._PACKAGE_FILES
             if path.startswith("olympus/roles/")},
        )
        generated = {
            path.relative_to(ROOT).as_posix(): content
            for path, content in load_renderer(ROOT).outputs_for(ROOT, "opencode").items()
        }
        self.assertEqual(LAUNCHER._GENERATED_FILES, set(generated))
        self.assertEqual(
            {f".opencode/commands/{name}.md" for name in expected_commands},
            {path for path in LAUNCHER._GENERATED_FILES if path.startswith(".opencode/commands/")},
        )
        self.assertEqual(
            {f"olympus/harnesses/opencode/commands/{name}.md" for name in expected_commands},
            {path for path in LAUNCHER._PACKAGE_FILES
             if path.startswith("olympus/harnesses/opencode/commands/")},
        )
        self.assertEqual(LAUNCHER._PACKAGE_FILES | LAUNCHER._GENERATED_FILES,
                         LAUNCHER._RELEASE_FILES)
        self.assertTrue(all((ROOT / path).is_file() for path in LAUNCHER._PACKAGE_FILES))
        self.assertTrue(all(path.startswith(".opencode/") or path == "opencode.jsonc"
                            for path in LAUNCHER._GENERATED_FILES))

    def test_uv_tool_list_requires_one_canonical_version(self):
        for stdout, expected in (
            ("olympusagents 1.2.3\n", "v1.2.3"),
            ("other-tool 1.0.0\n", None),
        ):
            with self.subTest(stdout=stdout):
                with mock.patch.object(
                    LAUNCHER.subprocess, "run",
                    return_value=SimpleNamespace(returncode=0, stdout=stdout, stderr=""),
                ):
                    self.assertEqual(expected, LAUNCHER._uv_tool_version("uv"))

        for stdout in (
            "olympusagents 1.2.3\nolympusagents 1.2.4\n",
            "olympusagents unknown\n",
        ):
            with self.subTest(stdout=stdout):
                with mock.patch.object(
                    LAUNCHER.subprocess, "run",
                    return_value=SimpleNamespace(returncode=0, stdout=stdout, stderr=""),
                ):
                    with self.assertRaises(LAUNCHER.ReleaseError):
                        LAUNCHER._uv_tool_version("uv")

    def test_uv_update_rejects_missing_or_newer_tool_without_repairing_it(self):
        from olympus import global_install

        with mock.patch.object(LAUNCHER, "_uv_tool_version", return_value=None):
            with self.assertRaisesRegex(LAUNCHER.ReleaseError, "requires an existing uv-managed"):
                LAUNCHER._check_uv_install("uv", global_install, self.release, "update")

        newer = LAUNCHER.Release("v1.2.4", self.commit, self.tree_sha, self.release.published_at)
        with mock.patch.object(LAUNCHER, "_uv_tool_version", return_value=newer.version):
            with self.assertRaisesRegex(LAUNCHER.ReleaseError, "Refusing to replace"):
                LAUNCHER._check_uv_install("uv", global_install, self.release, "update")

    def test_uv_tool_install_and_uninstall_require_verified_postconditions(self):
        source = Path("verified-source")
        with (
            mock.patch.object(LAUNCHER, "_uv_command", return_value=("install output", "")) as command,
            mock.patch.object(LAUNCHER, "_uv_tool_version", return_value=self.version),
        ):
            stdout, stderr = LAUNCHER._install_uv_tool("uv", source, self.release)
        command.assert_called_once_with("uv", ["tool", "install", str(source)])
        self.assertIn("INSTALLED by uv", stdout)
        self.assertEqual("", stderr)

        with (
            mock.patch.object(LAUNCHER, "_uv_command", return_value=("", "")),
            mock.patch.object(LAUNCHER, "_uv_tool_version", return_value="v1.2.4"),
        ):
            with self.assertRaisesRegex(LAUNCHER.ReleaseError, "state is unconfirmed"):
                LAUNCHER._install_uv_tool("uv", source, self.release)

        with (
            mock.patch.object(LAUNCHER, "_uv_command", return_value=("uninstall output", "")) as command,
            mock.patch.object(LAUNCHER, "_uv_tool_version", return_value=None),
        ):
            stdout, stderr = LAUNCHER._uninstall_uv_tool("uv", self.version)
        command.assert_called_once_with("uv", ["tool", "uninstall", "olympusagents"])
        self.assertIn("UNINSTALLED by uv", stdout)
        self.assertEqual("", stderr)

        with (
            mock.patch.object(LAUNCHER, "_uv_command", return_value=("", "")),
            mock.patch.object(LAUNCHER, "_uv_tool_version", return_value=self.version),
        ):
            with self.assertRaisesRegex(LAUNCHER.ReleaseError, "state is unconfirmed"):
                LAUNCHER._uninstall_uv_tool("uv", self.version)

    def test_verified_release_installs_cli_and_global_resources_as_separate_effects(self):
        transport, _ = self._bootstrap_transport(include_tree=True, archive=True)
        events = []
        outcome = SimpleNamespace(
            operation="install", result="committed", version=self.version, commit=self.commit,
            changed_paths=("agents/kael.md",), detail="installed", root="/fixture/global",
        )

        def install_resources(*args, **kwargs):
            events.append("global-resources")
            return outcome

        global_install = SimpleNamespace(install=mock.Mock(side_effect=install_resources))

        def install_tool(uv, source, release):
            events.append("uv-tool")
            return "uv install output\n", ""

        with tempfile.TemporaryDirectory() as temporary:
            temporary_path = Path(temporary)
            with (
                mock.patch.object(
                    LAUNCHER, "_load_lifecycle", return_value=(global_install, None, None),
                ),
                mock.patch.object(LAUNCHER, "_validate_source"),
                mock.patch.object(LAUNCHER, "_uv_executable", return_value="uv"),
                mock.patch.object(LAUNCHER, "_uv_tool_version", return_value=None),
                mock.patch.object(LAUNCHER, "_install_uv_tool", side_effect=install_tool) as install_cli,
            ):
                response, code = LAUNCHER.run_action(
                    "install", source_root=ROOT, transport=transport,
                    temp_parent=temporary_path,
                )

        self.assertEqual((0, "ok"), (code, response["result"]))
        self.assertEqual(["uv-tool", "global-resources"], events)
        staged_source = install_cli.call_args.args[1]
        self.assertEqual("source", staged_source.name)
        global_install.install.assert_called_once_with(
            staged_source, version=self.version, commit=self.commit,
        )
        self.assertEqual("installed", response["data"]["cli_tool"]["state"])
        self.assertEqual(
            {"result": "committed", "changed_paths": ["agents/kael.md"]},
            response["data"]["resource_lifecycle"],
        )
        self.assertIn(LAUNCHER._archive_root_name(self.commit)[1], transport.urls)

    def test_installed_cli_install_only_manages_resources(self):
        transport, bootstrap = self._bootstrap_transport(include_tree=True, archive=True)
        outcome = SimpleNamespace(
            operation="install", result="committed", version=self.version, commit=self.commit,
            changed_paths=("agents/kael.md",), detail="installed", root="/fixture/global",
        )
        global_install = SimpleNamespace(install=mock.Mock(return_value=outcome))

        with tempfile.TemporaryDirectory() as temporary:
            with (
                mock.patch.object(
                    LAUNCHER, "_load_lifecycle", return_value=(global_install, None, None),
                ),
                mock.patch.object(LAUNCHER, "_validate_source"),
                mock.patch.object(
                    LAUNCHER, "_uv_executable",
                    side_effect=AssertionError("installed CLI install must not invoke uv"),
                ) as uv_executable,
                mock.patch.object(LAUNCHER, "_uv_tool_version") as uv_version,
                mock.patch.object(LAUNCHER, "_install_uv_tool") as install_cli,
            ):
                response, code = LAUNCHER.run_action(
                    "install", resources_only=True, source_root=ROOT,
                    transport=transport, temp_parent=Path(temporary),
                )

        self.assertEqual((0, "ok"), (code, response["result"]))
        self.assertNotIn("cli_tool", response["data"])
        self.assertEqual(
            {"result": "committed", "changed_paths": ["agents/kael.md"]},
            response["data"]["resource_lifecycle"],
        )
        self.assertIn("package unchanged", response["data"]["native_stdout"])
        global_install.install.assert_called_once()
        uv_executable.assert_not_called()
        uv_version.assert_not_called()
        install_cli.assert_not_called()
        self.assertIn(f"{LAUNCHER._API}/git/trees/{self.tree_sha}?recursive=1", transport.urls)
        self.assertIn(LAUNCHER._archive_root_name(self.commit)[1], transport.urls)

        with self.assertRaisesRegex(LAUNCHER.ReleaseError, "only for installed CLI"):
            LAUNCHER.run_action(
                "install", resources_only=True, bootstrap=bootstrap, transport=transport,
            )

    def test_force_update_repairs_resources_without_changing_uv_manager_policy(self):
        from olympus import global_install as resource_install

        transport, _ = self._bootstrap_transport(include_tree=True, archive=True)
        outcome = SimpleNamespace(
            operation="update", result="committed", version=self.version, commit=self.commit,
            changed_paths=("agents/kael.md",), detail="repaired", root="/fixture/global",
        )
        global_install = SimpleNamespace(
            _version_compare=resource_install._version_compare,
            update=mock.Mock(return_value=outcome),
        )

        with tempfile.TemporaryDirectory() as temporary:
            temporary_path = Path(temporary)
            with (
                mock.patch.object(
                    LAUNCHER, "_load_lifecycle", return_value=(global_install, None, None),
                ),
                mock.patch.object(LAUNCHER, "_validate_source"),
                mock.patch.object(LAUNCHER, "_uv_executable", return_value="uv"),
                mock.patch.object(LAUNCHER, "_uv_tool_version", return_value=self.version),
                mock.patch.object(LAUNCHER, "_install_uv_tool", return_value=("uv output\n", "")) as install_cli,
            ):
                response, code = LAUNCHER.run_action(
                    "update", force=True, source_root=ROOT, transport=transport,
                    temp_parent=temporary_path,
                )

        self.assertEqual((0, "ok"), (code, response["result"]))
        self.assertIn(LAUNCHER._archive_root_name(self.commit)[1], transport.urls)
        staged_source = install_cli.call_args.args[1]
        self.assertEqual(3, len(install_cli.call_args.args), "force is not forwarded to uv")
        global_install.update.assert_called_once_with(
            staged_source, version=self.version, commit=self.commit, force=True,
        )
        self.assertEqual("installed", response["data"]["cli_tool"]["state"])
        self.assertEqual("committed", response["data"]["resource_lifecycle"]["result"])

    def test_public_bootstrap_install_clean_absence_keeps_staged_dry_run_and_rechecks_route(self):
        self.commit = "d" * 40
        self.files = self._source_release_files()
        self.hashes = {
            path: LAUNCHER._git_blob_sha(raw) for path, raw in self.files.items()
        }
        for pinned in (False, True):
            with self.subTest(pinned=pinned):
                tag = self.version if pinned else None
                transport, bootstrap = self._bootstrap_transport(
                    include_tree=True, archive=True, tag=tag,
                )
                with tempfile.TemporaryDirectory() as temporary:
                    temporary_path = Path(temporary)
                    home = temporary_path / "home"
                    home.mkdir()
                    uv_root = home / "uv"
                    uv_tool_dir = uv_root / "tools"
                    uv_tool_bin_dir = uv_root / "bin"
                    uv_cache_dir = uv_root / "cache"
                    for path in (uv_tool_dir, uv_tool_bin_dir, uv_cache_dir):
                        path.mkdir(parents=True)
                    launcher_path = self._public_script_path(temporary_path)
                    with (
                        mock.patch.object(Path, "home", return_value=home),
                        mock.patch.dict(os.environ, {
                            "XDG_DATA_HOME": str(home / "data"),
                            "OPENCODE_CONFIG_DIR": str(home / "config"),
                            "UV_TOOL_DIR": str(uv_tool_dir),
                            "UV_TOOL_BIN_DIR": str(uv_tool_bin_dir),
                            "UV_CACHE_DIR": str(uv_cache_dir),
                            "UV_NO_CONFIG": "1",
                        }),
                        mock.patch.object(LAUNCHER, "__file__", str(launcher_path)),
                        mock.patch.object(LAUNCHER, "_change_plan", return_value=[]),
                        mock.patch.object(LAUNCHER, "_validate_source"),
                    ):
                        response, code = LAUNCHER.run_action(
                            "install", dry_run=True, bootstrap=bootstrap, transport=transport,
                            temp_parent=Path(temporary), pinned_bootstrap=pinned,
                        )
                self.assertEqual(0, code, response["data"]["native_stderr"])
                self.assertEqual("preview", response["result"])
                self.assertIsNone(response["data"]["cli_tool"]["installed_version"])
                self.assertIn("no files or PATH entries changed", response["data"]["native_stdout"])
                self.assertIn(f"{LAUNCHER._API}/git/trees/{self.tree_sha}?recursive=1", transport.urls)
                self.assertIn(LAUNCHER._archive_root_name(self.commit)[1], transport.urls)
                selected_url = (
                    f"{LAUNCHER._API}/releases/tags/{self.version}"
                    if pinned else f"{LAUNCHER._API}/releases/latest"
                )
                other_url = (
                    f"{LAUNCHER._API}/releases/latest"
                    if pinned else f"{LAUNCHER._API}/releases/tags/{self.version}"
                )
                self.assertEqual(2, transport.urls.count(selected_url))
                self.assertNotIn(other_url, transport.urls)

    def test_pinned_bootstrap_blocks_release_identity_drift_on_exact_recheck_route(self):
        self.commit = "d" * 40
        self.files = self._source_release_files()
        self.hashes = {
            path: LAUNCHER._git_blob_sha(raw) for path, raw in self.files.items()
        }
        endpoint = f"{LAUNCHER._API}/releases/tags/{self.version}"
        transport, bootstrap = self._bootstrap_transport(
            include_tree=True, archive=True, tag=self.version,
        )

        class ChangedTagTransport(FakeTransport):
            def __init__(self, documents, blobs):
                super().__init__(documents, blobs)
                self.tag_reads = 0

            def get(self, url: str, *, limit: int):
                if url == endpoint:
                    self.tag_reads += 1
                    if self.tag_reads == 2:
                        changed = json.loads(self.documents[url])
                        changed["published_at"] = "2020-01-02T00:00:00Z"
                        self.documents[url] = json.dumps(changed).encode()
                return super().get(url, limit=limit)

        transport = ChangedTagTransport(transport.documents, transport.blobs)
        with tempfile.TemporaryDirectory() as temporary:
            temporary_path = Path(temporary)
            home = temporary_path / "home"
            home.mkdir()
            launcher_path = self._public_script_path(temporary_path)
            with (
                mock.patch.object(Path, "home", return_value=home),
                mock.patch.dict(os.environ, {
                    "XDG_DATA_HOME": str(home / "data"),
                    "OPENCODE_CONFIG_DIR": str(home / "config"),
                }),
                mock.patch.object(LAUNCHER, "__file__", str(launcher_path)),
                mock.patch.object(LAUNCHER, "_change_plan") as change_plan,
                mock.patch.object(LAUNCHER, "_validate_source"),
            ):
                response, code = LAUNCHER.run_action(
                    "install", dry_run=True, bootstrap=bootstrap, transport=transport,
                    temp_parent=temporary_path, pinned_bootstrap=True,
                )
            self.assertEqual(3, code)
            self.assertEqual("blocked", response["result"])
            self.assertIn("changed during acquisition", response["data"]["native_stderr"])
            self.assertEqual(2, transport.urls.count(endpoint))
            self.assertNotIn(f"{LAUNCHER._API}/releases/latest", transport.urls)
            change_plan.assert_not_called()
            self.assertEqual({"home", "launch-latest.py"},
                             {path.name for path in temporary_path.iterdir()})


if __name__ == "__main__":
    unittest.main()
