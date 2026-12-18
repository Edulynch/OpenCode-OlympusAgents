"""Fixed one-byte editor for the disposable #410 Windows labs only."""

import os
import subprocess
import time
from pathlib import Path

editor = r"""
import os,ctypes as c,msvcrt,hashlib
k=c.WinDLL('kernel32',use_last_error=True)
create=k.CreateFileW
create.restype=c.c_void_p
h=create('policy.json',0xc0000000,0,None,3,0x00200000,None)
if h==c.c_void_p(-1).value:raise SystemExit(41)
fd=msvcrt.open_osfhandle(h,os.O_BINARY|os.O_RDWR)
try:
 s=os.fstat(fd)
 if s.st_nlink!=1 or s.st_ino!=EXPECTED_ID or hashlib.sha256(os.read(fd,4096)).hexdigest()!=EXPECTED_HASH:raise SystemExit(42)
 os.lseek(fd,0,0)
 if os.write(fd,b'M')!=1:raise SystemExit(43)
 os.fsync(fd)
finally:os.close(fd)
"""


def prepare(exe, lab, project, env, locked, policy, baseline):
    assert (
        __debug__ and project == lab / "fixture" and policy == project / "policy.json"
    )
    env = env.copy()
    private = lab / "private"
    private.mkdir()
    locked += """
[permissions.writer.filesystem]
":minimal" = "read"
[permissions.writer.filesystem.":workspace_roots"]
"." = "read"
"policy.json" = "write"
"""

    import win32api as wa
    import win32event as we
    import win32job as j
    import win32process as wp

    env["CODEX_HOME"] = str(private)
    runtime = Path(os.environ["LOCALAPPDATA"]) / "Programs/Python/Python313/python.exe"
    (private / "config.toml").write_text(
        locked.replace(
            "[permissions.writer.filesystem]",
            f"[permissions.writer.filesystem]\n'{runtime.parent}' = \"read\"",
        ),
        encoding="utf8",
    )

    def supervise(cmd, limit, stop=None):
        job = j.CreateJobObject(None, "olympus-" + os.urandom(16).hex())
        info = j.QueryInformationJobObject(job, j.JobObjectExtendedLimitInformation)
        info["BasicLimitInformation"]["LimitFlags"] = (
            j.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        )
        j.SetInformationJobObject(job, j.JobObjectExtendedLimitInformation, info)

        def count():
            return j.QueryInformationJobObject(
                job, j.JobObjectBasicAccountingInformation
            )["ActiveProcesses"]

        p, t, _pid, _tid = wp.CreateProcess(
            exe,
            subprocess.list2cmdline(
                [exe, "sandbox", "-P", "writer", "--", *map(str, cmd)]
            ),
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
            except:
                wa.TerminateProcess(p, 121)
                raise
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
            if active:
                j.TerminateJobObject(job, 123 if cancelled else 122)
            for _ in range(150):
                if not count():
                    break
                time.sleep(0.02)
            assert count() == 0
            rc = wp.GetExitCodeProcess(p)
            print(
                "timeout",
                expired,
                "active before termination",
                active,
                "exit",
                rc,
                "remaining",
                count(),
            )
            return expired, active, rc
        finally:
            t.Close()
            p.Close()
            job.Close()

    def program():
        return editor.replace("EXPECTED_ID", str(policy.stat().st_ino)).replace(
            "EXPECTED_HASH", repr(baseline["policy.json"])
        )

    return runtime, supervise, program()
