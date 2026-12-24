"""Exercise actual global resources in a disposable OpenCode installation."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from children import decision
from probe import ROOT, executable, isolated, require, runtime

RULES = [
    {"action": "external_directory", "resource": "*", "effect": "ask"},
    {"action": "read", "resource": "private.txt", "effect": "deny"},
    {"action": "edit", "resource": "protected.txt", "effect": "deny"},
    {"action": "webfetch", "resource": "*", "effect": "deny"},
]


def main(exe, root):
    env, work, config = isolated(root)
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
            env={**env, "OPENCODE_CONFIG_DIR": str(config)},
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
        with runtime(exe, env, work) as (api, catalog):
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
            [sys.executable, "-B", "-m", "olympus", "opencode", "native", "--check"],
            cwd=work,
            env={**env, "PYTHONPATH": str(ROOT)},
            check=True,
            timeout=90,
        )
        print("Installed permission matrix and native activation passed", flush=True)

    install()
    files = [
        config / entry["path"]
        for entry in json.loads(manifest.read_text())["managed_files"]
    ]
    require(len(files) == 8 and guard not in files, "Unexpected ownership")
    verify()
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
    print("Global installation lifecycle passed")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        main(executable(), Path(tmp))
