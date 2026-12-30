"""Experimental Windows backend. Host paths and private state are never tool arguments."""

import json
import os
import subprocess
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path

from . import work_client
from .kovan import Blocked, directory, require


def _supervise(exe, project, env, cmd, limit, stop):
    import win32api as wa
    import win32event as we
    import win32job as j
    import win32process as wp

    job = j.CreateJobObject(None, "olympus-" + os.urandom(16).hex())
    info = j.QueryInformationJobObject(job, j.JobObjectExtendedLimitInformation)
    info["BasicLimitInformation"]["LimitFlags"] = j.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    j.SetInformationJobObject(job, j.JobObjectExtendedLimitInformation, info)

    def count():
        return j.QueryInformationJobObject(job, j.JobObjectBasicAccountingInformation)[
            "ActiveProcesses"
        ]

    p, t, _pid, _tid = wp.CreateProcess(
        exe,
        subprocess.list2cmdline([exe, "sandbox", "-P", "writer", "--", *map(str, cmd)]),
        None,
        None,
        False,
        wp.CREATE_SUSPENDED | 0x08000000,
        env,
        str(project),
        wp.STARTUPINFO(),
    )
    try:
        try:
            j.AssignProcessToJobObject(job, p)
        except Exception:
            wa.TerminateProcess(p, 121)
            raise
        if stop(0):
            j.TerminateJobObject(job, 123)
            require(we.WaitForSingleObject(p, 3000) == 0 and count() == 0)
            return False, 1, 123
        wp.ResumeThread(t)
        deadline = time.monotonic() + limit / 1000
        expired = False
        cancelled = False
        while we.WaitForSingleObject(p, 25) == 258:
            if time.monotonic() >= deadline:
                expired = True
                break
            if stop and stop(count()):
                cancelled = True
                break
        active = count()
        if active and not cancelled and not expired:
            for _ in range(10):
                time.sleep(0.01)
                active = count()
                if not active:
                    break
        if active:
            j.TerminateJobObject(job, 123 if cancelled else 122)
        for _ in range(150):
            if not count():
                break
            time.sleep(0.02)
        require(count() == 0)
        rc = wp.GetExitCodeProcess(p)
        return expired, active, rc
    finally:
        t.Close()
        p.Close()
        job.Close()


# The isolated interpreter gets only fixed code, file identity, two digests and one boolean offset.
_WORKER = """
import ctypes as c,hashlib,msvcrt,os,sys
k=c.WinDLL('kernel32',use_last_error=True)
create=k.CreateFileW
create.restype=c.c_void_p
h=create('policy.json',0xc0000000,0,None,3,0x00200000,None)
if h==c.c_void_p(-1).value:raise SystemExit(41)
fd=msvcrt.open_osfhandle(h,os.O_BINARY|os.O_RDWR)
try:
 s=os.fstat(fd)
 original=os.read(fd,4097)
 if (s.st_nlink!=1 or s.st_size>4096 or (s.st_dev,s.st_ino)!=(int(sys.argv[1]),int(sys.argv[2]))
     or hashlib.sha256(original).hexdigest()!=sys.argv[3]):raise SystemExit(42)
 pos=int(sys.argv[5])
 if original.startswith(b'true',pos):data=original[:pos]+b'false'+original[pos+4:]
 elif original.startswith(b'false',pos):data=original[:pos]+b'true'+original[pos+5:]
 else:raise SystemExit(42)
 if hashlib.sha256(data).hexdigest()!=sys.argv[4]:raise SystemExit(42)
 os.lseek(fd,0,0)
 if os.write(fd,data)!=len(data):raise SystemExit(43)
 os.ftruncate(fd,len(data))
 os.fsync(fd)
finally:os.close(fd)
"""


def _profile(python, paths=None):
    if paths is None:
        paths = {"policy.json": "write"}
    return (
        'default_permissions = "writer"\napproval_policy = "never"\nweb_search = "disabled"\n'
        'check_for_update_on_startup = false\n[analytics]\nenabled = false\n[windows]\nsandbox = "mxc"\n'
        '[permissions.writer.filesystem]\n":minimal" = "read"\n'
        + json.dumps(str(python.parent))
        + ' = "read"\n[permissions.writer.filesystem.":workspace_roots"]\n'
        + "".join(f"{json.dumps(name)} = {json.dumps(mode)}\n" for name, mode in paths.items())
    )


def _verify_profile(client, root, python, paths=None):
    if paths is None:
        paths = {"policy.json": "write"}
    config = client.rpc("config/read", cwd=str(root), includeLayers=False)["config"]
    writer = config["permissions"]["writer"]
    files = {k: v for k, v in writer["filesystem"].items() if v is not None}
    require(
        config["windows"]["sandbox"] == "mxc"
        and config["default_permissions"] == "writer"
        and config["approval_policy"] == "never"
        and config["web_search"] == "disabled"
        and all(writer.get(k) is None for k in ("network", "credentials", "extends", "workspace_roots"))
        and files == {":minimal": "read", str(python.parent): "read",
                      ":workspace_roots": paths}
    )


def _run(root, state, codex, python, paths, program, arguments, deadline, lost, recheck):
    """Run an adapter-owned Python entry point with exactly the named MXC permissions."""
    import win32con
    import win32file

    require(deadline > time.monotonic() and not lost(0))
    recheck()
    for binary in (codex, python):
        require(
            binary.is_absolute()
            and binary.resolve(strict=True) == binary
            and binary.is_file()
            and not binary.is_relative_to(root)
            and not root.is_relative_to(binary.parent)
        )
    try:
        work_client.verify_binary(codex)
    except work_client.WorkError as exc:
        raise Blocked("Unverified Codex editor") from exc
    require(not os.path.lexists(root / ".codex/config.toml"))
    with ExitStack() as stack:
        # Deny renaming path components for the lifetime of the child.
        for path in (*reversed(root.parents), root):
            handle = win32file.CreateFile(
                str(path),
                0,
                win32con.FILE_SHARE_READ | win32con.FILE_SHARE_WRITE,
                None,
                win32con.OPEN_EXISTING,
                0x02200000,
                None,
            )
            stack.callback(handle.Close)
        directory(root)
        home = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=state)))
        config = _profile(python, paths)
        (home / "config.toml").write_text(config, encoding="utf8")
        env = {
            k: v
            for k, v in os.environ.items()
            if k.upper()
            in (
                "SYSTEMROOT",
                "WINDIR",
                "COMSPEC",
                "SYSTEMDRIVE",
                "PROGRAMFILES",
                "PROGRAMFILES(X86)",
                "PROGRAMDATA",
                "PROCESSOR_ARCHITECTURE",
                "NUMBER_OF_PROCESSORS",
            )
        }
        env.update(
            {
                k: str(home)
                for k in (
                    "HOME",
                    "USERPROFILE",
                    "LOCALAPPDATA",
                    "APPDATA",
                    "TEMP",
                    "TMP",
                    "CODEX_HOME",
                )
            }
        )
        env["PATH"] = str(Path(env["SYSTEMROOT"]) / "System32")

        require(not lost(0))
        try:
            # initialize() checks the active MXC backend, hook inventory and MCP surface.
            with work_client.connect(codex, home, root, env, {}) as client:
                _verify_profile(client, root, python, paths)
        except work_client.WorkError as exc:
            raise Blocked("Cannot confirm the isolated editor environment") from exc
        require(not lost(0) and (home / "config.toml").read_text(encoding="utf8") == config)
        require(not os.path.lexists(root / ".codex/config.toml"))
        recheck()
        cmd = [python, "-I", "-B", "-S", "-c", program, *arguments]
        limit = min(8000, int((deadline - time.monotonic()) * 1000))
        require(limit > 0)
        expired, active, rc = _supervise(str(codex), root, env, cmd, limit, lost)
        require(not expired and not active and not lost(0))
        return rc


def apply(gate, *, codex: Path, python: Path, stop):
    """Run one already reserved edit with host-approved external tools and MXC."""
    def lost(active):
        return stop(active) or gate.status != "RUNNING" or time.monotonic() >= gate.grant.deadline

    args = [*gate.file_id, gate.grant.base, gate.grant.result, gate.offset]
    return _run(gate.root, gate.state, codex, python, None, _WORKER, args,
                gate.grant.deadline, lost, gate.require_reservation) == 0


def dispatch(gate, connection, params, *, read, authorize, verify, codex, python, stop):
    """Host entry point for an item/tool/call, after observing its item/started."""
    return gate.handle(
        connection,
        params,
        read=read,
        authorize=authorize,
        verify=verify,
        editor=lambda registered: apply(
            registered, codex=codex, python=python, stop=stop
        ),
    )
