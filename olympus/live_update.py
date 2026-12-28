"""Windows uv bootstrap. The committed global receipt selects a complete package."""
from __future__ import annotations

from contextlib import contextmanager
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from . import global_readonly as storage, package_resources, source_edit


def releases(tool):
    return tool / "olympus-releases"


def selected(root):
    raw = storage._read(root, storage._MANIFEST)
    if raw is None:
        return None
    manifest = json.loads(raw)
    version = manifest.get("installed_version") if isinstance(manifest, dict) else None
    if not isinstance(version, str) or not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("Invalid Olympus installation version.")
    return version


def command(folder):
    # Ignore the working directory and PYTHONPATH, including for nested updates.
    return (sys.executable, "-I", "-B", "-c",
            "import sys; sys.path.insert(0,sys.argv.pop(1));"
            "from olympus.cli import main; raise SystemExit(main(sys.argv[1:]))", str(folder))


def dispatch():
    tool = Path(sys.prefix)
    versions = releases(tool)
    if not versions.exists() or not Path(__file__).is_relative_to(tool):
        return None
    storage._root(versions)
    version = selected(storage._opencode_root())
    if not version or version == package_resources.installed_version():
        return None
    folder = storage._root(versions / version)
    marker = storage._read(folder, "olympus/source/.project-version")
    if marker is None or marker.strip() != version.encode():
        raise ValueError("Missing active Olympus package. Inspect the uv installation.")
    return subprocess.call([*command(folder), *sys.argv[1:]])


@contextmanager
def studio_write():
    """Serialize Studio writes with activation and reject a stale open tab."""
    tool = Path(sys.prefix)
    if (sys.platform != "win32" or not Path(__file__).is_relative_to(tool)
            or not (tool / "uv-receipt.toml").is_file()):
        yield True
        return
    lock = source_edit._acquire_path_lock(tool.parent.parent / ".olympus-update.lock", create=True)
    try:
        yield selected(storage._opencode_root()) == package_resources.installed_version()
    finally:
        source_edit._release_lock(lock)


def stage(uv, tool, wheel, version, env, run):
    """Publish code before the installer commits the matching resource receipt."""
    parent = storage._root(releases(tool))
    parent.mkdir(exist_ok=True)
    folder = storage._root(parent / version)
    with tempfile.TemporaryDirectory(dir=parent, prefix="stage-") as tmp:
        installed = Path(tmp) / "installed"
        run(uv, "pip", "install", "--no-config", "--offline", "--no-index", "--no-deps",
            "--link-mode", "copy", "--target", installed, "--python", sys.executable, wheel, env=env, cwd=tmp)
        target = Path(tmp) / "payload"
        target.mkdir()
        package = target / "olympus"
        (installed / "olympus").rename(package)
        if run(*command(target), "version", env=env, cwd=tmp) != f"olympus {version}":
            raise ValueError("Unexpected staged version.")
        if folder.exists():
            # Retry after an interrupted refresh only with identical package bytes.
            for path in package.rglob("*"):
                if path.is_file() and storage._read(folder, path.relative_to(target).as_posix()) != path.read_bytes():
                    raise ValueError("Existing release differs from the staged package.")
            if {p.relative_to(folder) for p in folder.rglob("*")} != {p.relative_to(target) for p in target.rglob("*")}:
                raise ValueError("Existing release inventory differs.")
        else:
            target.rename(folder)
    return folder
