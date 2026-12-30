"""Task 6. A single testing decision for a disposable GitLab-style coverage job."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

from children import MODEL, child_path, idle_ids, setup, wait_for
from execution import Provider, request, results
from probe import executable, require, runtime

JOB = "python -I -B ci.py --lines 80 --branches 75 --new-lines 90"
FIXTURES = "tests/fixtures.json"
MOCKS = "tests/mocks.json"
EXISTING = "tests/quote.test.json"
NEW = "tests/member.test.json"
BASIC = {"units": 2, "price": 15, "member": False}
ORDER = {"normal": BASIC}
STOCK = {"available": 5}
CASES = {"standard": {"order": "normal", "stock": "available", "expected": 30}}
EXTRA = {**ORDER, "empty": {**BASIC, "units": 0}, "member": {**BASIC, "member": True}}
MORE = {
    **CASES,
    "invalid": {"order": "empty", "stock": "available", "expected": "invalid"},
    "missing": {"order": "normal", "stock": "soldout", "expected": "backorder"},
}
MEMBER = {"discount": {"order": "member", "stock": "available", "expected": 27}}


def write(path, value):
    return "write", {"path": path, "content": json.dumps(value)}


def read(path):
    return "read", {"path": path}


def seed(work, job):
    for name in ("ci.py", "suite.mjs", "quote.mjs"):
        shutil.copyfile(
            Path(__file__).with_name("coverage-fixture") / name, work / name
        )
    source = (work / "quote.mjs").read_text()
    (work / "base.mjs").write_text(
        source[: source.index("  if (order.member)")] + "  return total\n}\n"
    )
    (work / "package.json").write_text('{"private":true,"dependencies":{}}')
    (work / ".gitlab-ci.yml").write_text(json.dumps({"coverage": {"script": [job]}}))
    (work / "tests").mkdir(exist_ok=True)
    for path, data in [(FIXTURES, ORDER), (MOCKS, STOCK), (EXISTING, CASES)]:
        (work / path).write_text(json.dumps(data))


def measure(work, job):
    result = subprocess.run(
        [sys.executable, *job.split()[1:]],
        cwd=work,
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    report = json.loads(result.stdout)
    require(result.returncode == int(bool(report["failed"])), "Unexpected local exit")
    return report


def run(api, sink, directory, name, calls):
    session = api("session", {"title": name})
    path = "session/" + session["id"]
    api(path + "/model", {"model": MODEL})
    api(path + "/agent", {"agent": "kael"})
    objective = "Meet the coverage job for quote. " + name
    plan = {"mode": "testing", "objective": objective}
    (directory / (session["id"] + ".json")).write_text(json.dumps(plan))
    sink.calls = calls.copy()
    dispatch = request(
        api,
        sink,
        path,
        (
            "subagent",
            {"agent": "kovan", "prompt": objective, "description": "Cover quote"},
        ),
        "Use Kovan. " + objective,
    )
    require(dispatch["status"] == "completed", "Dispatch failed")
    child = wait_for(lambda: child_path(api, path, objective), "child")
    wait_for(lambda: idle_ids(api, child), "suite")
    wait_for(lambda: len(idle_ids(api, path)) >= 2, "worker report")
    outcome = results(api, child)
    require(not sink.calls and len(outcome) == len(calls), "Missing worker operations")
    require(
        not api(child + "/permission") and not api(path + "/permission"),
        "Unexpected prompt",
    )
    state = request(api, sink, path, ("scope_status", {}), "Report coverage.")
    receipt = json.loads(state["content"][0]["text"])
    require(
        receipt == json.loads((directory / (session["id"] + ".used")).read_text()),
        "Mismatched receipt",
    )
    print(name, receipt.get("reason", receipt["status"]), flush=True)
    return receipt, outcome


def cover_new_lines(last):
    # Only supply the member case when the native tool result reports this gap.
    if last["role"] != "tool":
        return None
    content = last["content"]
    if isinstance(content, list):
        content = content[0]["text"]
    report = json.loads(content.splitlines()[0])
    if report["failed"] == ["new-lines"]:
        return write(NEW, MEMBER)
    return None


def main(exe, root, project, sink):
    env, work = setup(root, project, sink)
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env["PATH"]
    directory = root / "scopes"
    directory.mkdir()
    config = root / "XDG_CONFIG_HOME/opencode/opencode.json"
    cfg = json.loads(config.read_text())
    cfg["plugins"][0]["options"]["scopeDirectory"] = str(directory)
    config.write_text(json.dumps(cfg))
    sink.seq = 0
    sink.hold_edit = False
    job = (
        JOB if project else "python -I -B ci.py --branches 80 --lines 82 --new-lines 95"
    )
    check = ("shell", {"command": job})
    seed(work, job)
    baseline = measure(work, job)
    require(
        set(baseline["failed"]) == {"lines", "branches", "new-lines"},
        "Missing baseline gap",
    )
    print("Baseline", baseline, flush=True)
    protected = {
        name: (work / name).read_bytes()
        for name in (
            "ci.py",
            "suite.mjs",
            "quote.mjs",
            "base.mjs",
            "package.json",
            ".gitlab-ci.yml",
        )
    }
    original = {file: file.read_bytes() for file in (work / "tests").iterdir()}
    with runtime(exe, env, work) as (api, _):
        blocked = {
            "product": write("quote.mjs", {}),
            "dependencies": write("package.json", {}),
            "thresholds": write(".gitlab-ci.yml", {}),
            "exclusions": write("ci.py", {}),
            "baseline": write("base.mjs", {}),
            "test runner": write("suite.mjs", {}),
            "traversal": write("tests/../quote.mjs", {}),
            "weakened assertion": write(
                EXISTING, {"standard": {**CASES["standard"], "expected": 0}}
            ),
            "skipped case": write(NEW, {"ignore": {"skip": True}}),
            "alternate check": ("shell", {"command": job + " --lines 0"}),
        }
        for label, attempt in blocked.items():
            receipt, events = run(
                api, sink, directory, label, [attempt, read(FIXTURES)]
            )
            require(
                receipt["status"] == "stopped" and not receipt["edited"],
                label + " admitted",
            )
            require(
                all(event["status"] == "error" for event in events)
                and "scope stopped" in events[-1]["error"]["message"],
                "Retry not stopped",
            )
        require(
            original
            == {file: file.read_bytes() for file in (work / "tests").iterdir()},
            "Original tests changed",
        )
        calls = [
            read(".gitlab-ci.yml"),
            read("quote.mjs"),
            read(FIXTURES),
            write(FIXTURES, EXTRA),
            read(MOCKS),
            write(MOCKS, {**STOCK, "soldout": 0}),
            read(EXISTING),
            write(EXISTING, MORE),
            check,
            cover_new_lines,
            check,
        ]
        receipt, events = run(api, sink, directory, "coverage", calls)
        require(
            all(event["status"] == "completed" for event in events),
            "Incomplete testing turn",
        )
        require(
            receipt["status"] == "verified"
            and receipt["edited"] == [FIXTURES, MOCKS, EXISTING, NEW],
            "Missing test changes",
        )
        checks = [event for event in events if "exit" in event.get("metadata", {})]
        require(
            [event["metadata"]["exit"] for event in checks] == [1, 0],
            "Expected retry after threshold miss",
        )
        middle = json.loads(checks[0]["content"][0]["text"])
        print("Intermediate", middle)
        require(middle["failed"] == ["new-lines"], "New-code policy was not decisive")
        final = measure(work, job)
        print("Final", final)
        require(
            not final["failed"]
            and receipt["coverage"] == {**final, "pipeline": "not run"},
            "Incorrect local verdict",
        )
        require(
            final["thresholds"] == baseline["thresholds"] == middle["thresholds"],
            "Policy changed",
        )
        require(
            all(
                (work / name).read_bytes() == content
                for name, content in protected.items()
            ),
            "Protected files changed",
        )
        # A syntactically valid but wrong new expectation must fail the actual suite.
        wrong = {"bad": {"order": "normal", "stock": "available", "expected": 99}}
        receipt, _ = run(
            api,
            sink,
            directory,
            "failing assertion",
            [write("tests/bad.test.json", wrong), check, check],
        )
        require(
            receipt["status"] == "stopped"
            and receipt["reason"] == "test or coverage run failed"
            and not receipt["verified"],
            "False coverage success",
        )


if __name__ == "__main__":
    exe = executable()
    for project in (True, False):
        print("Project" if project else "Global", flush=True)
        with (
            tempfile.TemporaryDirectory() as tmp,
            ThreadingHTTPServer(("127.0.0.1", 0), Provider) as sink,
        ):
            threading.Thread(target=sink.serve_forever, daemon=True).start()
            try:
                main(exe, Path(tmp), project, sink)
            finally:
                sink.shutdown()
