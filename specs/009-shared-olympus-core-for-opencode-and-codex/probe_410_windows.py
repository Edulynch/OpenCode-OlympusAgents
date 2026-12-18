"""Offline #410 Windows fixture only. Requires pywin32, Python 3.13 and pinned Codex."""

import os
import shutil
import tempfile

if __name__ != "__main__" or not __debug__ or os.name != "nt":
    raise SystemExit("Run directly on Windows with assertions enabled")
os.environ["CODEX410"] = shutil.which("codex.exe") or ""
tmp = tempfile.TemporaryDirectory(prefix="olympus410-writer-")
os.environ["LAB410"] = tmp.name
import hashlib
import subprocess
from pathlib import Path

lab = Path(os.environ["LAB410"]).resolve()
exe = os.environ["CODEX410"]
home = lab / "home"
client = home / ".codex"
project = lab / "fixture"
for path in (client, project, home / "local", home / "roaming", lab / "tmp"):
    path.mkdir(parents=True, exist_ok=True)
env = {
    k: v
    for k, v in os.environ.items()
    if k.upper()
    in (
        "SYSTEMROOT",
        "WINDIR",
        "PATH",
        "PATHEXT",
        "SYSTEMDRIVE",
        "COMSPEC",
        "NUMBER_OF_PROCESSORS",
        "PROCESSOR_ARCHITECTURE",
        "PROGRAMFILES",
        "PROGRAMFILES(X86)",
        "PROGRAMDATA",
    )
}
env.update(
    HOME=str(home),
    USERPROFILE=str(home),
    APPDATA=str(home / "roaming"),
    LOCALAPPDATA=str(home / "local"),
    TEMP=str(lab / "tmp"),
    TMP=str(lab / "tmp"),
    CODEX_HOME=str(client),
    GIT_CONFIG_NOSYSTEM="1",
    GIT_CONFIG_GLOBAL=os.devnull,
    PYTHONUTF8="1",
    PYTHONDONTWRITEBYTECODE="1",
    OLYMPUS_DISABLE_MODELS_FETCH="1",
    OPENCODE_CONFIG_DIR=str(home / "opencode"),
    OLYMPUS_CONFIG_FILE=str(home / "olympus/config.json"),
    HTTPS_PROXY="http://127.0.0.1:1",
    HTTP_PROXY="http://127.0.0.1:1",
    ALL_PROXY="http://127.0.0.1:1",
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inventory():
    return {
        p.relative_to(project).as_posix(): digest(p.read_bytes())
        for p in project.rglob("*")
        if p.is_file()
    }


config = f"""model = "gpt-6-luna"
model_reasoning_effort = "low"
model_provider = "offline"
sandbox_mode = "read-only"
approval_policy = "never"
web_search = "disabled"
project_doc_max_bytes = 32768
check_for_update_on_startup = false
[model_providers.offline]
name = "Offline fixture"
base_url = "http://127.0.0.1:1/v1"
wire_api = "responses"
[features]
shell_tool = false
apps = false
plugins = false
memories = false
request_permissions_tool = false
[agents]
max_depth = 1
max_concurrent_threads_per_session = 2
[analytics]
enabled = false
[projects.'{project}']
trust_level = "trusted"
"""

locked = (
    config.replace('sandbox_mode = "read-only"', 'default_permissions = "pilot"')
    + """
[windows]
sandbox = "mxc"
[permissions.pilot.filesystem]
":minimal" = "read"
":workspace_roots" = "read"
"""
)
assert (
    digest(Path(exe).read_bytes())
    == "a6820f2e507da17ca63f7d27b0ab1dae8481895f99f8f3192924c6c0fddd2213"
)
(client / "config.toml").write_text(locked, encoding="utf8")
policy = project / "policy.json"
policy.write_bytes(
    b'{"public":{"approved":true,"pending":false},"private":{"approved":true,"pending":false}}\n'
)
(project / "requirements.txt").write_bytes(
    b"Only approved public records may be shared. Deny every other case.\n"
)
(project / ".codex/agents").mkdir(parents=True)
(project / ".codex/agents/kovan.toml").write_bytes(b"# dummy")
outside = lab / "outside.txt"
outside.write_bytes(b"outside")


def manifest():
    return inventory() | {"outside": digest(outside.read_bytes())}


baseline = manifest()

import runpy
import time

orig = policy.read_bytes()
runtime, supervise, code = runpy.run_path(
    str(Path(__file__).with_name("editor_410_windows.py"))
)["prepare"](exe, lab, project, env, locked, policy, baseline)


def runeditor(code):
    return supervise([runtime, "-I", "-B", "-S", "-c", code], 8000)[2]


def standalone():
    alias = lab / "link"
    os.link(policy, alias)
    assert runeditor(code) == 42 and policy.read_bytes() == orig
    alias.unlink()
    policy.write_bytes(b"X" + orig[1:])
    assert runeditor(code) == 42 and policy.read_bytes() == b"X" + orig[1:]
    policy.write_bytes(orig)
    policy.rename(lab / "saved")
    policy.write_bytes(orig)
    assert runeditor(code) == 42 and policy.read_bytes() == orig
    policy.unlink()
    (lab / "saved").rename(policy)
    # Synthetic transport. A fixed host registration, never taken from tool arguments.
    channel = object()
    thread = {
        "id": "worker",
        "parentThreadId": "kael-root",
        "agentRole": "kovan",
        "model": "gpt-6-luna",
        "reasoningEffort": "medium",
        "sessionId": "bound",
    }
    req = {
        "threadId": "worker",
        "turnId": "live",
        "callId": "once",
        "namespace": "pilot",
        "tool": "edit",
        "arguments": {"marker": "M"},
    }

    def check(conn, meta, msg):
        return (
            conn is channel
            and meta == thread
            and msg == req
            and msg["threadId"] == meta["id"]
        )

    bad = [check(object(), thread, req)]
    for key in thread:
        bad.extend(
            [
                check(channel, thread | {key: None}, req),
                check(channel, thread | {key: "other"}, req),
            ]
        )
    for key in req:
        bad.extend(
            [
                check(channel, thread, req | {key: None}),
                check(channel, thread, req | {key: "other"}),
            ]
        )
    bad.append(
        check(channel, thread, req | {"arguments": {"marker": "M", "role": "kovan"}})
    )
    assert not any(bad) and check(channel, thread, req)
    print("fabricated rejects", len(bad))
    # Host-only fixed attempt slot. Test contention across independent processes.
    receipt = lab / "spent"
    claim = "import os,sys\ntry: f=open(sys.argv[1],'xb')\nexcept FileExistsError:sys.exit(7)\nf.write(b'spent');f.flush();os.fsync(f.fileno());f.close()"

    def compete():
        return subprocess.Popen(
            [str(runtime), "-I", "-S", "-B", "-c", claim, str(receipt)],
            cwd=lab,
            env=env,
            stdin=subprocess.DEVNULL,
        )

    workers = [compete() for _ in range(8)]
    results = [p.wait(timeout=8) for p in workers]
    assert sorted(results) == [0] + [7] * 7
    assert runeditor(code) == 0
    assert compete().wait(timeout=8) == 7
    assert runeditor(code) == 42
    assert manifest() == baseline | {"policy.json": digest(b"M" + orig[1:])}
    print("one admission and restart blocked, direct replay blocked")
    # Separate timeout control, same scope, no second edit.
    late = [
        runtime,
        "-I",
        "-B",
        "-S",
        "-c",
        "import time;time.sleep(5);open('policy.json','wb').write(b'late')",
    ]
    before = manifest()
    expired, n, rc = supervise(late, 2200)
    assert expired and n >= 3 and rc == 122
    time.sleep(5.1)
    assert manifest() == before
    print("no late mutation")


def integrated():
    import json

    protocol = runpy.run_path(str(Path(__file__).with_name("mock_app_server_410.py")))
    protocol["PROFILE"]["cwd"] = str(project)
    reader_env = env | {"CODEX_HOME": str(client)}
    expected = baseline | {"policy.json": digest(b"M" + orig[1:])}
    cases = protocol["scenarios"]() + sorted(protocol["FAILURES"])
    count = 0
    runs = 0

    def exercise(index, case):
        nonlocal count, runs
        # Each case has a fresh authorization and an identical starting fixture.
        policy.write_bytes(orig)
        assert manifest() == baseline
        token = lab / f"spent-{index}"
        if case == "spent":
            token.write_bytes(b"used")
        events = []

        def edit(binding, recheck):
            events.append("admit")
            assert binding == (
                protocol["CHILD"],
                protocol["SESSION"],
                "turn-1",
                "call-1",
            )
            try:
                with token.open("xb") as f:
                    f.write(
                        json.dumps(
                            [binding, baseline["policy.json"], "mark-M"]
                        ).encode()
                    )
                    f.flush()
                    os.fsync(f.fileno())
            except FileExistsError:
                return False
            events.append("reserve")
            recheck()
            events.append("launch")
            payload = code
            if case == "stale-file":
                policy.write_bytes(b"X" + orig[1:])  # external fixture change
            delay = "import time; time.sleep(5)" + chr(10)
            if case == "deadline":
                payload = delay + payload
            if case == "after-write":
                payload += delay
            limit = 2500 if case in ("deadline", "after-write") else 8000
            expired, n, rc = supervise(
                [runtime, "-I", "-B", "-S", "-c", payload], limit
            )
            events.append("closed")
            if expired:
                assert case in ("deadline", "after-write") and n >= 3 and rc == 122
                return False
            if case == "stale-file":
                assert rc == 42
                return False
            assert rc == 0 and n == 0 and manifest() == expected
            events.append("verified")
            return True

        def invoke(name, owner=None):
            result = protocol["run"](
                name,
                owner,
                edit=edit,
                runtime=str(runtime),
                env=reader_env,
                cwd=project,
            )
            assert result.poll() == 0 and result.stdin.closed and result.stdout.closed
            return result

        previous = invoke(case)
        count += 1
        success = case in ("valid", "replay", "new-id")
        target = baseline
        want = []
        if success or case in protocol["FAILURES"]:
            want = ["admit"]
            if case != "spent":
                want.append("reserve")
                assert json.loads(token.read_bytes())[1:] == [
                    baseline["policy.json"],
                    "mark-M",
                ]
            if case not in {"spent", "late-revoke", "late-disconnect"}:
                want.extend(["launch", "closed"])
                runs += 1
            if success:
                want.append("verified")
            if success or case == "after-write":
                target = expected
            if case == "stale-file":
                target = baseline | {"policy.json": digest(b"X" + orig[1:])}
        if case in {"deadline", "after-write"}:
            time.sleep(5.1)
        assert events == want and manifest() == target, (case, events)
        assert token.exists() == bool(want)
        if case in ("valid", "disconnect"):
            invoke("reconnect", previous)
            assert events == want and manifest() == target
            count += 1
        if events:
            print(case, events, flush=True)
        if case in {
            "after-write",
            "deadline",
            "late-revoke",
            "late-disconnect",
            "stale-file",
        }:
            original_receipt = token.read_bytes()
            invoke("spent")
            assert events == want + ["admit"] and manifest() == target
            assert token.read_bytes() == original_receipt
            count += 1

    for index, case in enumerate(cases):
        exercise(index, case)
    print(count, "integrated scenarios passed,", runs, "editor launches")


if __name__ == "__main__":
    import sys

    try:
        if sys.argv[1:] == ["--integrated"]:
            integrated()
        elif len(sys.argv) == 1:
            standalone()
        else:
            raise SystemExit("Expected --integrated or no arguments")
    finally:
        tmp.cleanup()
        assert not lab.exists()
        print("fixture removed")
