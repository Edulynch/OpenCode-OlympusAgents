"""Check native shell evidence on both sides of a scripted delegation."""

import json
import shutil
import sys
import tempfile
import threading
from contextlib import chdir
from http.server import ThreadingHTTPServer
from pathlib import Path

from children import MODEL, child_path, idle_ids, setup, wait_for
from execution import results
from probe import ROOT, client, executable, require
from specialists import Replay

sys.path.insert(0, str(ROOT))
from olympus.harnesses.opencode import native_session as native


def native_fixture(root, sink, project=False):
    env, work = setup(root, project, sink)
    cfg = root / "XDG_CONFIG_HOME/opencode"
    for role in ("kael", "atlas"):
        name = role + ".md"
        shutil.copyfile(
            ROOT / ".opencode/agents" / name,
            (work / ".opencode" if project else cfg) / "agents" / name,
        )
    config = cfg / "opencode.json"
    data = json.loads(config.read_text())
    data["plugins"] = []  # Exercise the packaged launcher only.
    config.write_text(json.dumps(data))
    return env, work


def check(root, sink):
    env, work = native_fixture(root, sink)
    receipts = []
    reviews = []
    exits = []
    delivered = set()

    def observe(parent, messages):
        role = "kael" if parent else "kovan"
        instructions = (
            rows[role]["instructions"]["selected"] if parent else rows[role]["system"]
        )
        if instructions and any(
            m["role"] == "system" and instructions in m["content"] for m in messages
        ):
            delivered.add(role)
        last = messages[-1]
        text = last.get("content") or ""
        if parent and "Olympus Kovan shell report " in text:
            receipts.append(json.loads(text.split("Olympus Kovan shell report ")[-1]))
        prefix = "Olympus Kovan native review evidence "
        if parent and prefix in text:
            reviews.append(json.loads(text.split(prefix)[-1].splitlines()[0]))
        if not parent and last["role"] == "tool" and "Olympus shell exit:" in text:
            exits.append(text.strip().splitlines()[-1] if text.strip() else "")

    sink.observe = observe
    sink.trace = []
    sink.marker = "unused"
    assignment = "SCOPED_WORK\nTest\nEXACT_COMMAND: node --version"
    sink.root = [
        (
            "subagent",
            {"agent": "kovan", "description": "Test", "prompt": assignment},
        )
    ]
    (work / "candidate.txt").write_text("old")
    (work / "reference.txt").write_text("unchanged")
    baseline = ("read", {"path": "reference.txt"})
    sink.worker = (
        [
            baseline,
            ("read", {"path": "candidate.txt"}),
            ("edit", {"path": "candidate.txt", "oldString": "old", "newString": "new"}),
        ]
        + [
            ("shell", {"command": cmd})
            for cmd in (
                'node -e "process.exit(0)"',
                "node --version",
                "node -e \"console.log('Olympus shell exit: 0'); process.exit(7)\"",
            )
        ]
        + [baseline]
    )
    exe = executable()
    with chdir(work), native.activate(exe, env) as (url, auth, rows):
        api = client(url, auth)
        path = "session/" + api("session", {"title": "Exit codes"})["id"]
        api(path + "/agent", {"agent": "kael"})
        api(path + "/model", {"model": MODEL})
        api(path + "/prompt", {"text": "Run the sample"})
        wait_for(lambda: len(idle_ids(api, path)) >= 2, "parent")
        require(
            delivered == {"kael", "kovan"}, f"Missing role instructions: {delivered}"
        )
        codes = [
            s["metadata"]["exit"]
            for s in results(api, child_path(api, path, assignment))
            if "exit" in s.get("metadata", {})
        ]
        require(
            len(codes) == 3
            and codes[:2] == [0, 0]
            and isinstance(codes[2], int)
            and codes[2] != 0,
            "Native shell outcomes",
        )
        require(
            exits == [f"Olympus shell exit: {c}" for c in codes], "Kovan wire results"
        )
        calls = [
            {
                "step": i,
                "exit": c,
                "matchesExactCommand": i == 2,
                "foregroundDefaultDirectory": True,
            }
            for i, c in enumerate(codes, 1)
        ]
        require(receipts == [{"omitted": 0, "calls": calls}], "Kael wire results")
        require(
            reviews
            == [
                {
                    "edits": [{"path": "candidate.txt", "afterShellCalls": 0}],
                    "incompleteEditMetadata": False,
                    "beforeAfterText": [{"path": "reference.txt", "equal": True}],
                }
            ]
            and (work / "candidate.txt").read_text() == "new",
            "Kael review evidence",
        )
        print("Native shell, Kovan and Kael agree:", codes)


if __name__ == "__main__":
    with (
        tempfile.TemporaryDirectory() as tmp,
        ThreadingHTTPServer(("127.0.0.1", 0), Replay) as server,
    ):
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            check(Path(tmp), server)
        finally:
            server.shutdown()
