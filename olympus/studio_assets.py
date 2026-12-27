"""Build Studio in isolation and reuse one installed client's static assets."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

from . import cli, global_readonly, user_config

MIME = {".js": "text/javascript", ".css": "text/css", ".png": "image/png", ".svg": "image/svg+xml"}
INPUTS = (
    "studio/package.json", "studio/package-lock.json", "studio/index.html",
    "studio/logo.svg", "studio/tsconfig.json", "studio/src/api.ts",
    "studio/src/i18n.ts", "studio/src/main.tsx", "studio/src/style.css", "docs/assets/olympus-cover.png",
)


def read_dist(dist: Path) -> dict[str, bytes]:
    """Only the production entry point and direct, public Vite assets."""
    assets = global_readonly._root(dist / "assets")
    index = dist / "index.html"
    if index.is_symlink():
        raise ValueError("Unexpected Studio entry point.")
    files = {"index.html": index.read_bytes()}
    for path in assets.iterdir():
        if path.suffix in MIME and path.is_file() and not path.is_symlink():
            files["assets/" + path.name] = path.read_bytes()
    return files


def _cache_file():
    home = os.environ.get("LOCALAPPDATA" if os.name == "nt" else "XDG_CACHE_HOME")
    root = (Path(home) if home else Path.home() / ".cache") / "olympus" / "studio"
    global_readonly._root(root)
    directory, identity = user_config._ensure_global_root(root)
    return directory / "client.cache", identity


def _fingerprint(inputs: dict[str, bytes]) -> bytes:
    # Bump the recipe when changing build options. Include the lockfile, source,
    # HTML and images even when the installed release number has not changed.
    digest = hashlib.sha256(b"studio-vite-build-v1")
    for name, content in inputs.items():
        digest.update(name.encode() + b"\0" + hashlib.sha256(content).digest())
    return digest.digest()


def _cached(raw: bytes | None, key: bytes) -> dict[str, bytes] | None:
    if not raw or raw[:32] != hashlib.sha256(key + raw[32:]).digest():
        return None
    files = json.loads(raw[32:])
    if not isinstance(files, dict) or not files.get("index.html"):
        return None
    for name in files:
        if name != "index.html" and not (
            name.startswith("assets/") and name.count("/") == 1 and "\\" not in name and Path(name).suffix in MIME
        ):
            return None
    result = {name: base64.b64decode(data, validate=True) for name, data in files.items()}
    result["index.html"].decode("utf8")
    return result


def build_ui(source: Path, work: Path, *, cache: bool) -> dict[str, bytes]:
    checkout = (source / "studio/index.html").is_file()
    root = source if checkout else Path(__file__).parent / "source"
    app = root / "studio"
    vite = Path("node_modules/vite/bin/vite.js")
    target = None
    if not checkout or not (app / vite).is_file():
        # Use the same byte snapshot for the key and the build. Never execute
        # dependencies from a wheel or write into site-packages or a project.
        inputs = {name: (root / name).read_bytes() for name in INPUTS}
        if cache and not checkout:
            key = _fingerprint(inputs)
            try:
                target, identity = _cache_file()
                old, meta = user_config._read_atomic_target(target, identity)
                if meta and os.name != "nt" and (meta.st_uid != os.geteuid() or meta.st_mode & 0o022):
                    raise PermissionError("Studio cache is not private.")
                hit = _cached(old, key)
                if hit is not None:
                    return hit
            except (OSError, ValueError, TypeError):
                target = None
        npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
        if not npm:
            raise cli.CLIError("Web Preview requires npm to prepare the React client.", 1)
        for name, content in inputs.items():
            path = work / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        app = work / "studio"
        print("Preparing Studio web dependencies with npm…", flush=True)
        subprocess.run([npm, "ci", "--prefer-offline", "--ignore-scripts", "--no-audit", "--no-fund", "--include=dev"],
                       cwd=app, check=True, timeout=240, stdout=subprocess.DEVNULL)
    node = shutil.which("node")
    if not node:
        raise cli.CLIError("Web Preview requires Node.js 24+ and npm on PATH.", 1)
    dist = work / "web"
    subprocess.run([node, str(vite), "build", "--outDir", str(dist), "--logLevel", "error"],
                   cwd=app, timeout=90, check=True)
    files = read_dist(dist)
    if target is not None:
        payload = json.dumps({name: base64.b64encode(data).decode("ascii") for name, data in files.items()}).encode()
        raw = hashlib.sha256(key + payload).digest() + payload
        try:
            if len(raw) <= user_config._CONFIG_LIMIT:
                user_config._write_atomic(target, raw, expected_old=old, parent_identity=identity)
        except OSError:
            # A concurrent launch or read-only cache cannot invalidate this private build.
            pass
    return files
