"""Exercise actual global resources in a disposable OpenCode installation."""

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import chdir, closing
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from children import decision, wait_for
from probe import ROOT, client, executable, isolated, require, runtime

sys.path.insert(0, str(ROOT))
from olympus.harnesses.opencode import native_session as native

RULES = [
    {"action": "external_directory", "resource": "*", "effect": "ask"},
    {"action": "read", "resource": "private.txt", "effect": "deny"},
    {"action": "edit", "resource": "protected.txt", "effect": "deny"},
    {"action": "webfetch", "resource": "*", "effect": "deny"},
]


def separated(exe, work, env):
    """Two live servers, the same checkout, two independent local histories."""
    with chdir(work), patch.dict(os.environ, env, clear=True):
        os.environ["OPENCODE_PASSWORD"] = "ambient-fixture"
        os.environ["OPENCODE_DB"] = str(Path(env["XDG_DATA_HOME"]) / "opencode/opencode.db")
        profile = native.profile_environment()
        require("OPENCODE_PASSWORD" not in profile, "Inherited server password")
        require(os.environ["OPENCODE_CONFIG_DIR"] == env["OPENCODE_CONFIG_DIR"], "Leaked environment")
        with native.server(exe, env) as plain, native.activate(exe, profile) as (url, auth, rows):
            original = client(plain, env)
            olympus = client(url, auth)
            ids = wait_for(lambda: {row["id"] for row in original("agent")}, "plain agents")
            require({"build", "plan"} <= ids and not ids.intersection(native.OLYMPUS), f"Plain roster {sorted(ids)}")
            require({"build", "plan", *native.OLYMPUS} <= rows.keys(), "Olympus roster")
            a = original("session", {"title": "ordinary"})["id"]
            b = olympus("session", {"title": "isolated"})["id"]
            for own, local, foreign in ((original, a, b), (olympus, b, a)):
                require(own("session/" + local)["id"] == local, "Lost own session")
                try:
                    own("session/" + foreign)
                except HTTPError as error:
                    require(error.code == 404, "Unexpected cross-profile response")
                else:
                    raise AssertionError("Cross-profile session visible")
            for role in ("build", "plan"):
                for child in ("general", "explore"):
                    require(
                        decision(original, "session/" + a, role, "subagent", child)
                        == decision(olympus, "session/" + b, role, "subagent", child),
                        f"Lost native {role} -> {child} rule",
                    )
        with native.activate(exe, profile) as (url, auth, _):
            require(client(url, auth)("session/" + b)["id"] == b, "Lost session on restart")
    # Only synthetic auth.json markers were placed in these disposable data roots.
    for base, label in (("opencode", "ordinary"), ("olympus/opencode", "isolated")):
        database = Path(env["XDG_DATA_HOME"]) / base / "opencode.db"
        with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as connection:
            ids = connection.execute("SELECT integration_id FROM credential").fetchall()
            require(ids == [(label,)], "OpenCode crossed credential stores")
    print("Separate sessions, credentials, native routes and restart passed", flush=True)


def main(exe, root):
    env, work, ordinary = isolated(root)
    for directory, label in (("opencode", "ordinary"), ("olympus/opencode", "isolated")):
        data = Path(env["XDG_DATA_HOME"]) / directory
        data.mkdir(parents=True)
        (data / "auth.json").write_text(json.dumps({label: {"type": "api", "key": "fixture"}}))
    paths = subprocess.check_output(
        [exe, "debug", "paths"], env=env, cwd=work, text=True
    )
    for key in ("config", "data"):
        matches = [
            Path(row.split(None, 1)[1])
            for row in paths.splitlines()
            if row.split()[:1] == [key]
        ]
        require(
            matches == [root / ("XDG_" + key.upper() + "_HOME") / "opencode"],
            "Wrong native " + key,
        )
    env.update(OPENCODE_CONFIG_DIR=str(ordinary), OLYMPUS_DISABLE_MODELS_FETCH="1")
    ordinary_config = ordinary / "opencode.jsonc"
    baseline = {"default_agent": "plan", "permissions": RULES}
    ordinary_config.write_text(json.dumps(baseline))
    config = ordinary.parent / "olympus/opencode"
    config.mkdir(parents=True)
    guard = config / "opencode.jsonc"
    guard.write_text(json.dumps({"default_agent": "build", "permissions": RULES}))
    extra = config / "user-note.txt"
    extra.write_text("unmanaged")
    version = (ROOT / ".project-version").read_text().strip()
    manifest = config / "olympus/orchestrator-install.json"

    def install(*flags, failure=False):
        result = subprocess.run(
            [
                "pwsh",
                "-NoProfile",
                "-NonInteractive",
                "-File",
                ROOT / "scripts/global-install.ps1",
                "-ProjectTarget",
                work,
                "-SourceVersion",
                version,
                *flags,
            ],
            env=env,
            cwd=work,
            text=True,
            capture_output=True,
            check=False,
            timeout=60,
        )
        require(
            bool(result.returncode) == failure,
            result.stdout[-400:] + result.stderr[-400:],
        )
        print(flags, result.returncode, flush=True)
        require(
            json.loads(guard.read_text())["permissions"] == RULES, "User rules changed"
        )
        if failure:
            require(
                "GLOBAL_MANAGED_FILE_DRIFT" in result.stderr + result.stdout,
                "Wrong failure",
            )
        require(extra.read_text() == "unmanaged", "Unmanaged file changed")

    def verify():
        install("-VerifyOnly")
        require(
            json.loads(guard.read_text())["default_agent"] == "kael",
            "Wrong installed default",
        )
        with patch.dict(os.environ, env, clear=True):
            profile = native.profile_environment()
        require(Path(profile["OPENCODE_CONFIG_DIR"]) == config, "Wrong profile")
        with runtime(exe, {**profile, "OPENCODE_SERVER_PASSWORD": env["OPENCODE_SERVER_PASSWORD"]}, work) as (api, catalog):
            path = "session/" + api("session", {"title": "Installed resources"})["id"]
            for role in ("atlas", "kael", "kovan", "veyra", "vera", "talos"):
                require(role in catalog, "Missing " + role)
                checks = [
                    ("read", "private.txt", "deny"),
                    ("read", "sample.txt", "deny" if role == "talos" else "allow"),
                    ("webfetch", "*", "deny"),
                ]
                if role in ("atlas", "kael"):
                    checks.extend(
                        (a, "sample.txt", "deny")
                        for a in (
                            "edit",
                            "patch",
                            "shell",
                            "execute",
                            "opencode_worktree_create",
                            "opencode_session_create",
                        )
                    )
                    checks.append(
                        ("subagent", "kovan", "allow" if role == "kael" else "deny")
                    )
                for action, resource, expected in checks:
                    require(
                        decision(api, path, role, action, resource) == expected,
                        f"{role} {action} {resource}",
                    )
            # Session restrictions are distinct from earlier global rules.
            api(path, {"permissions": [RULES[2]]}, "PATCH")
            require(
                decision(api, path, "kovan", "edit", "protected.txt") == "deny",
                "Lost session edit restriction",
            )
        subprocess.run(
            [sys.executable, "-B", "-m", "olympus", "--check"],
            cwd=work,
            env={**env, "PYTHONPATH": str(ROOT)},
            check=True,
            timeout=90,
        )
        print("Installed permission matrix and native activation passed", flush=True)

    # A previous install in the ordinary root is retired only by explicit migration.
    cli = [sys.executable, "-B", "-m", "olympus", "install"]
    cli_env = {**env, "PYTHONPATH": str(ROOT)}
    subprocess.run(
        cli, cwd=work, env={**cli_env, "OLYMPUS_OPENCODE_CONFIG_DIR": str(ordinary)},
        check=True, capture_output=True, timeout=90,
    )
    previous = ordinary / "olympus/orchestrator-install.json"
    for mode in ("--dry-run", "--execute"):
        result = subprocess.run(
            [*cli, "--migrate-from", ordinary, mode, "--json"],
            cwd=work, env=cli_env, capture_output=True, timeout=120,
        )
        require(result.returncode == 0, result.stdout[-400:] + result.stderr[-400:])
        report = json.loads(result.stdout)
        preview = mode == "--dry-run"
        require(report["result"] == ("preview" if preview else "ok"), "Migration result")
        require(previous.exists() == preview and manifest.exists() != preview, "Wrong migration state")
    require(json.loads(ordinary_config.read_text()) == baseline, "Lost previous default or rules")
    print("Migration preview, installation and receipt-based cleanup passed", flush=True)
    files = [
        config / entry["path"]
        for entry in json.loads(manifest.read_text())["managed_files"]
    ]
    require(len(files) == 8 and guard not in files, "Unexpected ownership")
    verify()
    separated(exe, work, env)
    install("-Update")
    verify()
    atlas = config / "agents/atlas.md"
    original = atlas.read_bytes()
    atlas.write_bytes(original + b"\nfixture drift")
    install("-VerifyOnly", failure=True)
    require(
        atlas.read_bytes() == original + b"\nfixture drift",
        "Verification repaired drift",
    )
    install("-Force")
    require(atlas.read_bytes() == original, "Repair mismatch")
    verify()
    install("-Uninstall")
    require(
        not manifest.exists() and not any(file.exists() for file in files),
        "Incomplete removal",
    )
    require(
        json.loads(guard.read_text())["default_agent"] == "build",
        "Default not restored",
    )
    require(json.loads(ordinary_config.read_text()) == baseline, "Changed ordinary config")
    require(not list((ordinary / "agents").glob("*.md")), "Leaked ordinary agents")
    require((root / "XDG_DATA_HOME/olympus/opencode/opencode.db").is_file(), "Lost profile DB")
    print("Global installation lifecycle passed")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        main(executable(), Path(tmp))
