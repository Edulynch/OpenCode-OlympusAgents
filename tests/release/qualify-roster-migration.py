"""Qualify the supported v0.12.10 transition with exact Git archives and offline transport."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from olympus.project_version import parse_project_version

REPO = "Edulynch/OpenCode-OlympusAgents"
OLD_VERSION = "v0.12.10"
OLD_COMMIT = "c8a4eb442b274dcf6dd6ce674d1986d7c28f3c74"
MANIFEST = "olympus/orchestrator-install.json"
RETIRED = {"agents/argus.md", "agents/orin.md"}
COMMAND = "commands/olympus.performance-ultra.md"
WINDOWS = os.name == "nt"
PWSH = shutil.which("pwsh") if WINDOWS else None


def git(*args: str, cwd=ROOT, input=None) -> bytes:
    return subprocess.check_output([
        "git", "-c", "core.autocrlf=false", "-c", "core.eol=lf", "-C", str(cwd), *args,
    ], input=input)


def archive_source(bundle, name, sha, tag, cwd):
    (bundle / (name + ".zip")).write_bytes(git(
        "archive", "--format=zip", f"--prefix=OpenCode-OlympusAgents-{tag}/", sha, cwd=cwd,
    ))
    (bundle / (name + ".tar")).write_bytes(git(
        "archive", "--format=tar", f"--prefix=Edulynch-OpenCode-OlympusAgents-{sha[:7]}/", sha, cwd=cwd,
    ))


def archive_candidate(bundle: Path, commit: str, cwd=ROOT) -> str:
    bundle.mkdir()
    version = parse_project_version(git("show", f"{commit}:.project-version", cwd=cwd))
    tree = git("rev-parse", f"{commit}^{{tree}}", cwd=cwd).strip().decode()
    entries = []
    for raw in git("ls-tree", "-rz", commit, cwd=cwd).split(b"\0"):
        if raw:
            info, path = raw.decode().split("\t", 1)
            mode, kind, sha = info.split()
            entries.append(dict(mode=mode, type=kind, sha=sha, path=path))
    assert {".project-version", "olympus/project_version.py"} <= {entry["path"] for entry in entries}
    archive_source(bundle, "candidate", commit, version, cwd)
    (bundle / "candidate.json").write_text(json.dumps(dict(version=version, commit=commit, tree=tree, entries=entries)))
    return version


def build_bundle(bundle: Path, candidate: str) -> None:
    tag_ref = os.environ.get("OLYMPUS_MIGRATION_TAG_REF", f"refs/tags/{OLD_VERSION}")
    assert git("cat-file", "-t", tag_ref).strip() == b"tag"
    assert f"tag {OLD_VERSION}".encode() in git("cat-file", "-p", tag_ref).splitlines()[:4]
    assert git("rev-parse", f"{tag_ref}^{{commit}}").strip().decode() == OLD_COMMIT
    commit = git("rev-parse", f"{candidate}^{{commit}}").strip().decode()
    version = archive_candidate(bundle, commit)
    archive_source(bundle, "old", OLD_COMMIT, OLD_VERSION, ROOT)

    # The follow-up changes only the release identity. Its Git objects and archives
    # exist in disposable fixtures, with no tag, ref update, or release publication.
    with tempfile.TemporaryDirectory(prefix="oa239-followup-") as repository:
        git("clone", "--quiet", "--shared", "--no-checkout", str(ROOT), repository)
        identity = git("show", f"{commit}:.project-version")
        assert parse_project_version(identity) == version
        prefix, patch = version.rsplit(".", 1)
        next_version = f"{prefix}.{int(patch) + 1}".encode()
        line_ending = b"\r\n" if identity.endswith(b"\r\n") else b"\n" if identity.endswith(b"\n") else b""
        followup_identity = next_version + line_ending
        assert parse_project_version(followup_identity) == next_version.decode()
        blob = git("hash-object", "-w", "--stdin", cwd=repository, input=followup_identity).strip().decode()
        git("read-tree", commit, cwd=repository)
        git("update-index", "--cacheinfo", f"100644,{blob},.project-version", cwd=repository)
        tree = git("write-tree", cwd=repository).strip().decode()
        followup = git("-c", "user.name=Olympus Fixture", "-c", "user.email=fixture@example.invalid",
                       "commit-tree", tree, "-p", commit, "-m", "Disposable follow-up release", cwd=repository)
        archive_candidate(bundle / "followup", followup.strip().decode(), repository)


def run(command, env, *, cwd=None, code=0, contains=None):
    result = subprocess.run(command, env=env, cwd=cwd, text=True, encoding="utf-8", errors="replace",
                            capture_output=True, timeout=180)
    output = result.stdout + result.stderr
    assert (result.returncode != 0 if code is None else result.returncode == code), (command, result.returncode, output)
    assert contains is None or contains in output, output
    return output


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(*roots):
    return {
        str(path): (digest(path), stat.S_IMODE(path.stat().st_mode))
        for root in roots for path in root.rglob("*") if path.is_file()
    }


LINUX_TRANSPORT = r"""
import base64, hashlib, io, json, os, pathlib, runpy, sys, tarfile, urllib.request
from unittest.mock import patch

bundle = pathlib.Path(os.environ["OA239_BUNDLE"])
candidate = json.loads((bundle / "candidate.json").read_text())
api = "https://api.github.com/repos/Edulynch/OpenCode-OlympusAgents"
archive_path = bundle / "candidate.tar"
archive_root = "Edulynch-OpenCode-OlympusAgents-" + candidate["commit"][:7]
with tarfile.open(archive_path) as archive:
    launcher = archive.extractfile(archive_root + "/scripts/launch-latest.py").read()
tag = candidate["version"]
release = dict(tag_name=tag, immutable=True, draft=False, prerelease=False, published_at="2020-01-01T00:00:00Z")
commit = candidate["commit"]
tree = candidate["tree"]
blob = hashlib.sha1(b"blob " + str(len(launcher)).encode() + b"\0" + launcher).hexdigest()
documents = {
    f"{api}/releases/latest": release,
    f"{api}/releases/tags/{tag}": release,
    f"{api}/commits/{tag}": {"sha": commit, "commit": {"tree": {"sha": tree}}},
    f"{api}/git/trees/{tree}?recursive=1": {"sha": tree, "truncated": False, "tree": candidate["entries"]},
    f"{api}/contents/scripts/launch-latest.py?ref={commit}": {
        "type": "file", "path": "scripts/launch-latest.py", "encoding": "base64",
        "size": len(launcher), "sha": blob, "content": base64.b64encode(launcher).decode(),
        "html_url": f"https://github.com/Edulynch/OpenCode-OlympusAgents/blob/{commit}/scripts/launch-latest.py",
    },
}

def response(self, request, *args, **kwargs):
    url = request.full_url
    with open(os.environ["OA239_REQUESTS"], "a") as out:
        print(url, file=out)
    if url == f"https://codeload.github.com/Edulynch/OpenCode-OlympusAgents/legacy.tar.gz/{commit}":
        import gzip
        data = gzip.compress(archive_path.read_bytes())
    else:
        data = json.dumps(documents[url]).encode()
    result = io.BytesIO(data)
    result.geturl = lambda: url
    return result

original_unlink = os.unlink
def interrupt(path, *args, **kwargs):
    result = original_unlink(path, *args, **kwargs)
    if pathlib.Path(path) == pathlib.Path(os.environ["OPENCODE_CONFIG_DIR"]) / "agents/argus.md":
        os._exit(91)
    return result

args = sys.argv[1:]
if args[:3] == ["-I", "-S", "-B"]:
    args = args[3:]
elif args[:1] == ["-B"]:
    args = args[1:]
sys.argv = args
sys.executable = os.environ["OA239_SHIM"]
with patch.object(urllib.request.OpenerDirector, "open", response):
    if os.environ.get("OA239_INTERRUPT"):
        os.unlink = interrupt
    if args[0] == "-":
        exec(compile(sys.stdin.buffer.read(), "install-olympus.sh", "exec"), {"__name__": "__main__"})
    else:
        runpy.run_path(args[0], run_name="__main__")
"""


WINDOWS_HOOK = r"""
import os, pathlib, subprocess
run = subprocess.run

def invoke(command, *args, **kwargs):
    if isinstance(command, (tuple, list)) and "-File" in command:
        index = command.index("-File")
        launcher = command[index + 1]
        if pathlib.Path(launcher).name == "launch-latest.ps1":
            command = [command[0], "-NoProfile", "-File", os.environ["OA239_WRAPPER"],
                       launcher, *command[index + 2:]]
    return run(command, *args, **kwargs)

subprocess.run = invoke
"""

WINDOWS_TRANSPORT = r"""
$launcher, $forward = $args[0], $args[1..($args.Count - 1)]
$meta = Get-Content -Raw "$env:OA239_BUNDLE/candidate.json" | ConvertFrom-Json
function global:Invoke-RestMethod {
    [CmdletBinding()] param([string]$Uri, [hashtable]$Headers)
    if ($Uri -cne 'https://api.github.com/repos/Edulynch/OpenCode-OlympusAgents/releases/latest') {
        throw "Unexpected release metadata request: $Uri"
    }
    Add-Content -LiteralPath $env:OA239_REQUESTS $Uri
    return @{ tag_name=$meta.version; immutable=$true; draft=$false; prerelease=$false; published_at='2020-01-01T00:00:00Z' }
}
function global:Invoke-WebRequest {
    [CmdletBinding()] param([string]$Uri, [string]$OutFile, [hashtable]$Headers)
    if ($Uri -cne "https://raw.githubusercontent.com/Edulynch/OpenCode-OlympusAgents/$($meta.version)/install.ps1") {
        throw "Unexpected release installer request: $Uri"
    }
    Add-Content -LiteralPath $env:OA239_REQUESTS $Uri
    [IO.File]::Copy($env:OA239_INSTALLER, $OutFile)
}
& $launcher @forward
exit $LASTEXITCODE
"""

WINDOWS_ARCHIVE_TRANSPORT = r"""
function global:Invoke-WebRequest {
    [CmdletBinding()] param([string]$Uri, [string]$OutFile)
    if ($Uri -cne "https://github.com/Edulynch/OpenCode-OlympusAgents/archive/refs/tags/$Version.zip") {
        throw "Unexpected release archive request: $Uri"
    }
    Add-Content -LiteralPath $env:OA239_REQUESTS $Uri
    [IO.File]::Copy("$env:OA239_BUNDLE/candidate.zip", $OutFile)
}
$CliPathStorePath = $env:OA239_PATH_STORE
"""


def extract(source: Path, bundle: Path, name: str):
    if WINDOWS:
        with zipfile.ZipFile(bundle / (name + ".zip")) as archive:
            archive.extractall(source)
    else:
        with tarfile.open(bundle / (name + ".tar")) as archive:
            archive.extractall(source, filter="data")
    return next(source.iterdir())


def windows_installer(source, path):
    text = (source / "install.ps1").read_text()
    anchor = "try {\n    if ([Environment]::OSVersion.Platform"
    assert text.count(anchor) == 1
    path.write_text(text.replace(anchor, WINDOWS_ARCHIVE_TRANSPORT + "\n" + anchor))
    return str(path)


def interrupt_windows_update(source, version, driver, env, *, anchor):
    script = source / "scripts/global-install.ps1"
    line, = (index + 1 for index, text in enumerate(script.read_text().splitlines())
             if text.strip().startswith(anchor))
    driver.write_text(
        f"Set-PSBreakpoint -Script $args[0] -Line {line} -Action {{ [Environment]::Exit(91) }} | Out-Null\n"
        "& $args[0] -SourceVersion $args[1] -Update\n"
    )
    run([PWSH, "-NoProfile", "-File", str(driver), str(script), version], env, code=91)


def qualify_case(base: Path, bundle: Path, old: Path, candidate_source: Path, *, owns_guard: bool):
    candidate = json.loads((bundle / "candidate.json").read_text())
    version, commit = candidate["version"], candidate["commit"]
    home, profile, data, temp, config, project, binary = (
        base / name for name in ("home", "opencode", "data", "temp", "config", "project", "bin")
    )
    for directory in (home, profile, data, temp, config, project, binary):
        directory.mkdir(parents=True, mode=0o700)
    requests = base / "requests"
    prefs = config / "models.json"
    env = os.environ.copy()
    env.pop("PYTHONHOME", None)
    env.pop("PYTHONPATH", None)
    env.update(
        HOME=str(home), USERPROFILE=str(home), APPDATA=str(home / "AppData/Roaming"),
        LOCALAPPDATA=str(home / "AppData/Local"), TMP=str(temp), TEMP=str(temp), TMPDIR=str(temp),
        XDG_CONFIG_HOME=str(config), XDG_DATA_HOME=str(data), XDG_BIN_HOME=str(binary),
        OPENCODE_CONFIG_DIR=str(profile), OLYMPUS_CONFIG_FILE=str(prefs), PYTHONDONTWRITEBYTECODE="1",
        PYTHONUTF8="1", OA239_BUNDLE=str(bundle), OA239_REQUESTS=str(requests),
    )
    config_path = profile / "opencode.jsonc"
    if not owns_guard:
        config_path.write_bytes(b'{ // user configuration\n "default_agent": "build", "permission": {"bash": "ask"},'
                                b' "permissions": [{"action":"external_directory","resource":"*","effect":"ask"}] }\n')
    prefs.write_text(json.dumps({
        "schema_version": 1,
        "overrides": {"argus": {"effort": "high"}, "orin": {"effort": "max"},
                      "kael": {"model": "openai/gpt-6.2-sol", "effort": "high"}},
        "orchestration": {"max_children": 6},
    }, indent=2) + "\n")
    foreign = {
        profile / "agents/user-agent.md": b"user agent\n",
        profile / "commands/user-command.md": b"user command\n",
        data / "opencode/auth.json": b'{"fixture":"opaque test credential"}\n',
        data / "opencode/history": b"retained history\n",
        project / ".opencode/agents/orin.md": b"project override\n",
        project / ".opencode/olympus-config.json": b'{"schema_version":1,"overrides":{"orin":{"effort":"max"}}}\n',
    }
    for file, raw in foreign.items():
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_bytes(raw)

    if WINDOWS:
        cli_root = home / "AppData/Local/Programs/Olympus"
        path_store = cli_root / "fixture-path"
        env["OA239_PATH_STORE"] = str(path_store)
        run([PWSH, "-NoProfile", "-File", str(old / "install.ps1"), "-Version", OLD_VERSION,
             "-SourceArchive", str(bundle / "old.zip"), "-CliPathStorePath", str(path_store)], env)
        wrapper = base / "transport.ps1"
        wrapper.write_text(WINDOWS_TRANSPORT, encoding="utf-8")
        installer = windows_installer(candidate_source, base / "transport-installer.ps1")
        (base / "sitecustomize.py").write_text(WINDOWS_HOOK)
        env.update(OA239_WRAPPER=str(wrapper), OA239_INSTALLER=installer, PYTHONPATH=str(base))
        cli = [str(cli_root / "bin/olympus.cmd")]
        update = [*cli, "update"]
        backend_update = [PWSH, "-NoProfile", "-File", str(candidate_source / "scripts/global-install.ps1"),
                          "-SourceVersion", version, "-Update"]
        roots = (profile, cli_root, config, project, data)
        old_identity = "unknown"
    else:
        run([sys.executable, "-B", "-c",
             "from olympus import global_cli; from pathlib import Path; import sys;"
             "global_cli.install(Path.cwd(), version=sys.argv[1], commit=sys.argv[2])", OLD_VERSION, OLD_COMMIT],
            env, cwd=old)
        driver = base / "transport.py"
        driver.write_text(LINUX_TRANSPORT)
        shim = binary / "python3"
        import shlex
        executable = shlex.quote(sys.executable)
        shim.write_text("#!/bin/sh\n"
                        f'if [ "${{1-}}" = -c ] || [ "${{4-}}" = -c ]; then exec {executable} "$@"; fi\n'
                        f'exec {executable} -I -S -B {shlex.quote(str(driver))} "$@"\n')
        shim.chmod(0o700)
        env.update(OA239_SHIM=str(shim), OLYMPUS_PYTHON=str(shim), PATH=str(binary) + os.pathsep + env["PATH"])
        cli = [str(home / ".local/bin/olympus")]
        update = ["sh", str(candidate_source / "install-olympus.sh"), "update"]
        backend_update = update
        roots = (profile, data, home, binary, config, project)
        old_identity = OLD_COMMIT

    manifest_path = profile / MANIFEST
    original_manifest = manifest_path.read_bytes()
    original = json.loads(original_manifest)
    assert original["installed_version"] == OLD_VERSION and original["installed_from_commit"] == old_identity
    original_entries = {entry["path"]: entry["sha256"] for entry in original["managed_files"]}
    assert len(original_entries) == 15 + owns_guard and RETIRED <= original_entries.keys()
    assert all(digest(profile / path) == value for path, value in original_entries.items())
    run([*cli, "doctor"], env, contains="doctor: ok")
    keep = set(foreign) | {prefs, config_path}
    if WINDOWS:
        keep.add(path_store)
    baseline_bytes = {path: path.read_bytes() for path in keep}
    original_modes = {path: stat.S_IMODE((profile / path).stat().st_mode) for path in original_entries}

    if not WINDOWS:
        requests.write_text("")
        before = snapshot(*roots)
        run([*cli, "update"], env, code=3, contains="Immutable release tree is missing required payload files")
        assert len(requests.read_text().splitlines()) == 3 and snapshot(*roots) == before
        preview = run([*update, version, "--dry-run", "--json"], env)
        report = json.loads(preview)
        assert report["data"]["release_commit"] == commit
        plan = {entry["path"]: entry["action"] for entry in report["data"]["plan"]}
        assert all(plan[path] == "remove" for path in RETIRED) and plan[COMMAND] == "create"
        assert snapshot(*roots) == before

    if owns_guard:
        collision = profile / COMMAND
        collision.write_bytes(b"foreign command")
        before = snapshot(*roots)
        run(backend_update, env, code=None, contains=COMMAND)
        assert snapshot(*roots) == before
        collision.unlink()
        retired = profile / "agents/argus.md"
        raw = retired.read_bytes()
        retired.write_bytes(raw + b"\nforeign edit\n")
        before = snapshot(*roots)
        run(backend_update, env, code=None, contains="agents/argus.md")
        force = [*update, "--force"] if WINDOWS else ["sh", update[1], "--force"]
        run(force, env, code=None, contains="agents/argus.md")
        assert snapshot(*roots) == before
        retired.write_bytes(raw)
        for defect in ("incomplete", "incorrect hash", "unsafe path", "historical identity", "unknown inventory"):
            bad = json.loads(original_manifest)
            if defect == "incomplete":
                bad["managed_files"].pop(0)
            elif defect == "incorrect hash":
                bad["managed_files"][0]["sha256"] = "0" * 64
            elif defect == "unsafe path":
                bad["managed_files"][0]["path"] = "agents/../argus.md"
            elif defect == "historical identity":
                bad["installed_from_commit"] = "f" * 40
            else:
                bad["managed_files"][0]["path"] = "agents/not-olympus.md"
            manifest_path.write_text(json.dumps(bad))
            before = snapshot(*roots)
            run(backend_update, env, code=None)
            assert snapshot(*roots) == before, defect
        manifest_path.write_bytes(original_manifest)
        link = profile / "agents/foreign-linked-file.md"
        os.replace(retired, link)
        os.link(link, retired)
        before = snapshot(*roots)
        run(backend_update, env, code=None)
        assert snapshot(*roots) == before
        retired.unlink()
        os.replace(link, retired)
        if WINDOWS:
            retired.chmod(stat.S_IREAD)
            before = snapshot(*roots)
            try:
                run(backend_update, env, code=None, contains="read-only file")
                assert snapshot(*roots) == before
            finally:
                retired.chmod(stat.S_IREAD | stat.S_IWRITE)

        for role, override in (("unknown-role", {"effort": "high"}), ("argus", {"effort": "?"})):
            invalid = json.loads(baseline_bytes[prefs])
            invalid["overrides"][role] = override
            prefs.write_text(json.dumps(invalid))
            before = snapshot(*roots)
            run(backend_update, env, code=None)
            assert snapshot(*roots) == before
        prefs.write_bytes(baseline_bytes[prefs])
        lock = profile / ".olympus-cli-edit.lock"
        saved_lock = base / "saved-target-lock"
        os.replace(lock, saved_lock)
        before = snapshot(*roots)
        run(backend_update, env, code=None, contains="lock")
        assert snapshot(*roots) == before
        os.replace(saved_lock, lock)

        if WINDOWS:
            interrupt_windows_update(
                candidate_source, version, base / "interrupt.ps1", env,
                anchor="Write-GlobalAtomicFile $manifestPath ($Utf8NoBom.GetBytes($targetText))",
            )
            assert (profile / "olympus/roster-migration-pending.json").is_file()
        else:
            run(update, {**env, "OA239_INTERRUPT": "1"}, code=None)
            assert (profile / ".olympus-cli-config-apply").is_dir()
        assert not (profile / "agents/argus.md").exists()
        assert manifest_path.read_bytes() == original_manifest
        retired.write_bytes(b"foreign file appeared while migration was pending\n")
        before = snapshot(*roots)
        run(backend_update, env, code=None)
        assert snapshot(*roots) == before
        retired.unlink()

    if WINDOWS and owns_guard:
        interrupt_windows_update(
            candidate_source, version, base / "interrupt.ps1", env,
            anchor="Complete-RosterMigration $RecordPath $Record",
        )
        assert json.loads(manifest_path.read_bytes())["installed_version"] == version
        assert (cli_root / "current.txt").read_text().strip() == OLD_VERSION
        assert (profile / "olympus/roster-migration-pending.json").is_file()
        before = snapshot(*roots)
        run(update, env, code=None)
        assert snapshot(*roots) == before
        update = [*update, "--force"]  # Existing Windows split-version recovery.

    output = run(update, env, contains="Retained inactive Olympus preferences for argus, orin.")
    assert output.count("Retained inactive Olympus preferences") == 1
    installed = json.loads(manifest_path.read_bytes())
    entries = {entry["path"]: entry["sha256"] for entry in installed["managed_files"]}
    assert entries.keys() == (original_entries.keys() - RETIRED) | {COMMAND}
    assert installed["installed_version"] == version
    assert installed["installed_from_commit"] == ("unknown" if WINDOWS else commit)
    assert installed["default_agent_receipt"] == original["default_agent_receipt"]
    for path, value in entries.items():
        assert digest(profile / path) == value
        if path in original_modes:
            assert stat.S_IMODE((profile / path).stat().st_mode) == original_modes[path]
    assert all(not (profile / relative).exists() for relative in RETIRED)
    assert {path: path.read_bytes() for path in keep} == baseline_bytes
    assert not (profile / "olympus/roster-migration-pending.json").exists()
    assert not (profile / ".olympus-cli-config-apply").exists()
    run([*cli, "doctor"], env, contains="doctor: ok")
    run([*cli, "config", "list", "--scope", "global"], env, contains="Global prompt ceiling: 6 children")
    listing = json.loads(run([*cli, "agents", "list", "--scope", "global", "--json"], env))
    roles = {row["role"]: row for row in listing["data"]["roles"]}
    assert len(roles) == 9 and not {"argus", "orin"} & roles.keys()
    assert (roles["kael"]["model"], roles["kael"]["effort"]) == ("openai/gpt-6.2-sol", "high")
    package = (cli_root if WINDOWS else data / "olympus") / "versions" / version
    run([sys.executable, "-B", "-c",
         "from olympus import user_config; from pathlib import Path; import sys; "
         "assert user_config.read_config(Path.cwd().resolve(), 'project', Path(sys.argv[1]))['overrides']['orin']['effort'] == 'max'",
         str(project)], env, cwd=package)
    requests.write_text("")
    after = snapshot(*roots)
    run([*cli, "update"], env, contains="Already up to date")
    assert snapshot(*roots) == after
    assert all("/archive/" not in url and "codeload.github.com" not in url for url in requests.read_text().splitlines())
    if not owns_guard:
        followup_bundle = bundle / "followup"
        followup = json.loads((followup_bundle / "candidate.json").read_text())
        upgrade_env = {**env, "OA239_BUNDLE": str(followup_bundle)}
        if WINDOWS:
            followup_source = extract(base / "followup-source", followup_bundle, "candidate")
            upgrade_env["OA239_INSTALLER"] = windows_installer(followup_source, base / "transport-followup.ps1")
        run([*cli, "update"], upgrade_env)
        later_manifest = json.loads(manifest_path.read_bytes())
        assert later_manifest["installed_version"] == followup["version"]
        assert later_manifest["installed_from_commit"] == ("unknown" if WINDOWS else followup["commit"])
        assert {path: path.read_bytes() for path in keep} == baseline_bytes
        run([*cli, "doctor"], upgrade_env, contains="doctor: ok")
        print(f"OA239 {sys.platform}: ordinary CLI updated to controlled {followup['version']} {followup['commit']}", flush=True)
    case = "owned guard, rejection and interrupted update recovery" if owns_guard else "user config"
    print(f"OA239 {sys.platform}: {case}; {len(original_entries)} -> {len(entries)}, hashes, preservation, doctor, ordinary update PASS", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", default="HEAD")
    parser.add_argument("--export", type=Path)
    parser.add_argument("--bundle", type=Path)
    args = parser.parse_args()
    if args.export:
        build_bundle(args.export.resolve(), args.candidate)
        return
    with tempfile.TemporaryDirectory(prefix="oa239-") as temporary:
        root = Path(temporary).resolve()
        bundle = args.bundle.resolve() if args.bundle else root / "bundle"
        if not args.bundle:
            build_bundle(bundle, args.candidate)
        identity = json.loads((bundle / "candidate.json").read_text())
        print(f"OA239 authentic {OLD_VERSION} {OLD_COMMIT}; candidate {identity['version']} {identity['commit']}", flush=True)
        old = extract(root / "old-source", bundle, "old")
        candidate_source = extract(root / "candidate-source", bundle, "candidate")
        for folder, owns_guard in (("user", False), ("guard", True)):
            qualify_case(root / folder, bundle, old, candidate_source, owns_guard=owns_guard)


if __name__ == "__main__":
    main()
