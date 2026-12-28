"""Explicit uv CLI + global OpenCode update. Never replace a live Windows launcher in place."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib

from . import global_readonly, package_resources, source_edit, user_config
from .project_version import read_project_version

_REPO = "https://github.com/Edulynch/OpenCode-OlympusAgents.git"


class UpdateError(RuntimeError):
    def __init__(self, message, state="blocked"):
        self.state = state
        super().__init__(message)


def _run(*args, env=None, cwd=None):
    try:
        result = subprocess.run(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                timeout=180 if "fetch" in args else None,
                                capture_output=True, encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired as error:
        raise UpdateError("Release fetch timed out.") from error
    if result.returncode:
        hint = " Check the offline uv build cache or UV_FIND_LINKS." if args[1] == "build" else ""
        raise UpdateError(f"{Path(args[0]).name} {args[1]} failed (exit {result.returncode}).{hint}")
    return result.stdout.strip()


def _fetch(folder, version, env):
    # A branch with the same name must not be accepted in place of the release tag.
    git = shutil.which("git")
    if not git:
        raise UpdateError("Git is required to fetch the official release.")
    _run(git, "init", "--quiet", folder, env=env)
    _run(git, "-c", "http.followRedirects=false", "fetch", "--quiet", "--depth=1",
         "--no-tags", _REPO, f"refs/tags/{version}", cwd=folder, env=env)
    _run(git, "checkout", "--quiet", "--detach", "FETCH_HEAD", cwd=folder, env=env)


def _stage(uv, folder, version, env):
    source = folder / "source"
    _fetch(source, version, env)
    if read_project_version(source) != version:
        raise UpdateError("The release source does not match the selected version.")
    _run(uv, "build", "--wheel", "--offline", "--no-config", "--out-dir", folder, source,
         env=env, cwd=folder)
    wheel = folder / f"olympusagents-{version[1:]}-py3-none-any.whl"
    if not wheel.is_file():
        raise UpdateError("The release did not produce the expected OlympusAgents wheel.")
    return wheel


def _layout(uv, local):
    tool = Path(_run(uv, "tool", "dir", "--no-config")) / "olympusagents"
    launcher = Path(_run(uv, "tool", "dir", "--bin", "--no-config")) / (
        "olympus.exe" if os.name == "nt" else "olympus")
    if (not tool.is_absolute() or not launcher.is_absolute() or tool.resolve() != tool
            or tool != Path(sys.prefix) or not Path(__file__).resolve().is_relative_to(tool)
            or package_resources.installed_version() != local or not launcher.is_file()
            or launcher.parent.resolve() != launcher.parent or launcher.is_relative_to(tool)
            or launcher.stat().st_dev != tool.parent.parent.stat().st_dev
            or launcher.read_bytes() != (tool / ("Scripts" if os.name == "nt" else "bin") / launcher.name).read_bytes()
            or (launcher.is_symlink() and not launcher.resolve().is_relative_to(tool))
            or not os.path.samefile(shutil.which("olympus") or sys.executable, launcher)):
        raise UpdateError("Run the installed uv-managed olympus from PATH.")
    receipt = tomllib.loads((tool / "uv-receipt.toml").read_text(encoding="utf-8")).get("tool")
    requirements = receipt.get("requirements") if isinstance(receipt, dict) else None
    if (not isinstance(requirements, list) or len(requirements) != 1
            or not isinstance(requirements[0], dict) or requirements[0].get("name") != "olympusagents"
            or requirements[0].get("editable")):
        raise UpdateError("Only a standalone, non-editable uv installation can be updated.")
    if receipt.get("entrypoints") != [
        {"name": "olympus", "from": "olympusagents", "install-path": launcher.as_posix()}
    ]:
        raise UpdateError("Cannot confirm the uv launcher receipt.")
    return tool, launcher


def _check(exe, version, env, cwd):
    if _run(exe, "version", env=env, cwd=cwd) != f"olympus {version}":
        raise UpdateError("The installed CLI version does not match the release.")


def _snapshot(root, version):
    manifest = global_readonly.verified_profile(root)
    if json.loads(manifest)["installed_version"] != version:
        raise UpdateError("CLI and managed resources differ. Run olympus doctor --scope global.")
    return manifest


def _preferences():
    config = user_config.config_path()
    return tuple(user_config._read_atomic_target(path)[0]
                 for path in (config, config.with_name("profiles.json")))


def _windows_processes():
    """Snapshot parent IDs and accessible executable paths without a shell or WMI."""
    import ctypes
    from ctypes import wintypes as w

    class Entry(ctypes.Structure):  # PROCESSENTRY32W
        _fields_ = [
            ("size", w.DWORD), ("usage", w.DWORD), ("pid", w.DWORD),
            ("heap", ctypes.c_size_t), ("module", w.DWORD), ("threads", w.DWORD),
            ("parent", w.DWORD), ("priority", w.LONG), ("flags", w.DWORD),
            ("name", w.WCHAR * w.MAX_PATH),
        ]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateToolhelp32Snapshot.argtypes = (w.DWORD, w.DWORD)
    kernel.CreateToolhelp32Snapshot.restype = w.HANDLE
    kernel.Process32FirstW.argtypes = kernel.Process32NextW.argtypes = (w.HANDLE, ctypes.POINTER(Entry))
    kernel.OpenProcess.argtypes = (w.DWORD, w.BOOL, w.DWORD)
    kernel.OpenProcess.restype = w.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes = (w.HANDLE, w.DWORD, w.LPWSTR, w.LPDWORD)
    kernel.CloseHandle.argtypes = (w.HANDLE,)
    snapshot = kernel.CreateToolhelp32Snapshot(0x2, 0)  # TH32CS_SNAPPROCESS
    if snapshot == w.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        entry = Entry(ctypes.sizeof(Entry))
        path = ctypes.create_unicode_buffer(32768)
        more = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
        while more:
            handle = kernel.OpenProcess(0x1000, False, entry.pid)  # PROCESS_QUERY_LIMITED_INFORMATION
            if handle:
                try:
                    size = w.DWORD(len(path))
                    if kernel.QueryFullProcessImageNameW(handle, 0, path, ctypes.byref(size)):
                        yield entry.pid, entry.parent, Path(path.value)
                finally:
                    kernel.CloseHandle(handle)
            more = kernel.Process32NextW(snapshot, ctypes.byref(entry))
        if ctypes.get_last_error() != 18:  # ERROR_NO_MORE_FILES
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        kernel.CloseHandle(snapshot)


def _other_users(tool, launcher, processes):
    parent = None
    matches = {}
    for pid, ppid, path in processes:
        if pid == os.getpid():
            parent = ppid
        elif path == launcher or path.is_relative_to(tool):
            matches[pid] = (ppid, path)
    if parent is None:
        raise UpdateError("Cannot identify the Windows updater process.")
    # Only this invocation's venv redirector and uv launcher are exempt.
    if parent in matches and matches[parent][1] == tool / "Scripts/python.exe":
        parent, _ = matches.pop(parent)
    if parent in matches and matches[parent][1] == launcher:
        del matches[parent]
    return [f"PID {pid} ({path.name})" for pid, (_, path) in sorted(matches.items())]


def _windows_users(tool, launcher):
    if os.name != "nt":
        return []
    try:
        return _other_users(tool, launcher, _windows_processes())
    except OSError as error:
        raise UpdateError("Cannot check Windows processes using this installation.") from error


def _wait_for_users(tool, launcher, wait, notify=None):
    """Spend only the remaining wait budget, before any launcher is moved."""
    try:
        users = _windows_users(tool, launcher)
        if not users:
            return wait
        deadline = time.monotonic() + wait
        previous = None
        while users:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise UpdateError("Installation in use by " + ", ".join(users) +
                                  ". Finish that work or retry olympus update --execute --wait 60.")
            if notify and users != previous:
                notify("Waiting for processes using this installation: " + ", ".join(users))
                previous = users
            time.sleep(min(1, remaining))
            users = _windows_users(tool, launcher)
        return max(0, deadline - time.monotonic())
    except KeyboardInterrupt as error:
        raise UpdateError("Update interrupted before activation.") from error


def _activate(uv, tool, launcher, wheel, root, before, preferences, local, version, env):
    # Move the running interpreter and launcher aside together. uv cannot unlink
    # a running executable on Windows. Preserve both original paths for recovery.
    backup = wheel.parent
    moved = []
    refreshing = False
    try:
        for path in (launcher, tool):
            path.rename(backup / path.name)
            moved.append(path)
        _run(uv, "tool", "install", "--offline", "--no-index", "--no-config",
             "--python", sys._base_executable, wheel, cwd=backup, env=env)
        _check(launcher, version, env, backup)
        _run(launcher, "install", "--dry-run", env=env, cwd=backup)
        if _snapshot(root, local) != before or _preferences() != preferences:
            raise UpdateError("OpenCode settings changed during preparation.")
        refreshing = True
        _run(launcher, "install", "--execute", env=env, cwd=backup)
        _snapshot(root, version)
        _run(launcher, "doctor", "--scope", "global", env=env, cwd=backup)
        if _preferences() != preferences:
            raise UpdateError("Personal settings changed during the update.")
    except (Exception, KeyboardInterrupt) as exc:
        try:
            # A late failure can leave a committed new receipt. Never downgrade
            # or overwrite another writer's changes, even on interruption.
            if refreshing and (isinstance(exc, KeyboardInterrupt) or _snapshot(root, local) != before):
                raise UpdateError("Managed state changed.")
            for path in reversed(moved):
                if os.path.lexists(path):
                    path.rename(backup / ("failed-" + path.name))
                (backup / path.name).rename(path)
            _check(launcher, local, env, backup)
            _run(launcher, "doctor", "--scope", "global", env=env, cwd=backup)
        except (Exception, KeyboardInterrupt) as recovery:
            raise UpdateError(f"Update unconfirmed. Inspect {backup} and run olympus doctor --scope global "
                              "before retrying.", "unconfirmed") from recovery
        raise UpdateError(f"Update failed ({exc}). Restored and verified {local}.", "rolled_back") from exc


def _activate_live(uv, tool, launcher, wheel, root, before, preferences, local, version, env):
    from . import live_update

    work = wheel.parent
    folder = live_update.stage(uv, tool, wheel, version, env, _run)
    candidate = live_update.command(folder)
    _run(*candidate, "install", "--dry-run", env=env, cwd=work)
    if _snapshot(root, local) != before or _preferences() != preferences:
        raise UpdateError("OpenCode settings changed during preparation.")
    try:
        _run(*candidate, "install", "--execute", env=env, cwd=work)
        _snapshot(root, version)
        _check(launcher, version, env, work)
        _run(launcher, "doctor", "--scope", "global", env=env, cwd=work)
        if _preferences() != preferences:
            raise UpdateError("Personal settings changed during the update.")
    except (Exception, KeyboardInterrupt) as error:
        # Never overwrite a committed or partially modified profile on a late failure.
        try:
            if _snapshot(root, local) != before or _preferences() != preferences:
                raise UpdateError("Managed state changed.")
            _check(launcher, local, env, work)
            _run(launcher, "doctor", "--scope", "global", env=env, cwd=work)
        except (Exception, KeyboardInterrupt) as recovery:
            raise UpdateError(f"Inspect {root} and {folder} before retrying.", "unconfirmed") from recovery
        raise UpdateError(f"Update failed ({error}). Verified {local} remains active.", "rolled_back") from error


def execute(local, version, *, wait=0, notify=None):
    from .cli import _RELEASE_VERSION, _version_parts

    uv = shutil.which("uv")
    if not uv or not _RELEASE_VERSION.fullmatch(version) or _version_parts(version) <= _version_parts(local):
        raise UpdateError("A newer stable release and uv are required.")
    tool, launcher = _layout(uv, local)
    root = global_readonly._opencode_root()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "PYTHONPATH", "PYTHONHOME"))}
    env.update(GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               UV_PYTHON_DOWNLOADS="never", OLYMPUS_DISABLE_MODELS_FETCH="1")
    lock = source_edit._acquire_path_lock(tool.parent.parent / ".olympus-update.lock", create=True)
    try:
        before = _snapshot(root, local)
        preferences = _preferences()
        live = sys.platform == "win32"
        remaining = _wait_for_users(tool, launcher, wait, notify) if wait or not live else wait
        if remaining != wait and (_layout(uv, local) != (tool, launcher) or
                                  _snapshot(root, local) != before or _preferences() != preferences):
            raise UpdateError("Installation changed while waiting.")
        with tempfile.TemporaryDirectory(prefix="olympus-release-") as tmp:
            work = Path(tmp)
            _check(launcher, local, env, work)
            _run(launcher, "doctor", "--scope", "global", env=env, cwd=work)
            built = _stage(uv, work, version, env)
            if wait or not live:
                _wait_for_users(tool, launcher, remaining, notify)
            if (_layout(uv, local) != (tool, launcher) or _snapshot(root, local) != before
                    or _preferences() != preferences):
                raise UpdateError("Installation changed during preparation.")
            if live:
                _activate_live(uv, tool, launcher, built, root, before, preferences, local, version, env)
                return str(Path(__file__).resolve().parent.parent)
            backup = Path(tempfile.mkdtemp(prefix=f".olympus-{local}-", dir=tool.parent.parent))
            wheel = Path(shutil.copyfile(built, backup / built.name))
        _activate(uv, tool, launcher, wheel, root, before, preferences, local, version, env)
        return str(backup)
    finally:
        source_edit._release_lock(lock)
