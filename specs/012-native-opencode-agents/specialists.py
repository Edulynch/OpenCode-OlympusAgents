"""Task 7. Compare specialist guidance with on-demand skills in one worker slot."""

import json
import re
import subprocess
import tempfile
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

from children import MODEL, Script, child_path, decision, idle_ids, setup, wait_for
from execution import results
from probe import LAB, executable, require, runtime
from testing import EXTRA, FIXTURES, JOB, MEMBER, NEW, read, seed

CASES = {
    "Nox": (
        "quote-regression",
        [
            read("contract.txt"),
            read("quote.mjs"),
            ("shell", {"command": "node --test --test-reporter=tap suite.mjs"}),
        ],
    ),
    "Hephaestus": (
        "runtime-preflight",
        [
            read("package.json"),
            ("shell", {"command": "node --version"}),
            ("shell", {"command": "node --check start.mjs"}),
        ],
    ),
}


class Replay(Script):
    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        state = self.server
        tools = {t["function"]["name"] for t in data.get("tools", [])}
        root = "subagent" in tools
        queue = state.root if root else state.worker
        # Keep only checks on the wire data, never prompts or tool output.
        if observer := getattr(state, "observe", None):
            observer(root, data["messages"])
        messages = str(data["messages"])
        state.trace.append((root, data["model"], tools, state.marker in messages))
        if not queue:
            self.respond({"role": "assistant", "content": "Replay finished."}, "stop")
            return
        name, args = queue.pop(0)
        call = {
            "index": 0,
            "id": f"call_{len(state.trace)}",
            "type": "function",
            "function": {"name": name, "arguments": json.dumps(args)},
        }
        self.respond({"role": "assistant", "tool_calls": [call]}, "tool_calls")


def run(api, sink, candidate, embedded, control=False):
    path = "session/" + api("session", {"title": "Lab"})["id"]
    api(path + "/model", {"model": MODEL})
    api(path + "/agent", {"agent": "kael"})
    api(
        path,
        {"permissions": [{"action": "edit", "resource": "*", "effect": "deny"}]},
        "PATCH",
    )
    sink.trace = []
    sink.worker = []
    if candidate:
        skill, calls = CASES[candidate]
        prompt = f"Inspect {skill} locally. Use the supplied checks only."
        sink.root = [
            (
                "subagent",
                {"agent": "kovan", "prompt": prompt, "description": "Local check"},
            )
        ]
        sink.worker = ([] if embedded else [("skill", {"id": skill})]) + calls
    else:
        prompt = "Read the pricing contract."
        sink.root = [read("contract.txt")]
    api(path + "/prompt", {"text": prompt})
    wait_for(lambda: idle_ids(api, path), "root")
    target = path
    if candidate:
        target = wait_for(lambda: child_path(api, path, prompt), "worker")
        wait_for(lambda: idle_ids(api, target), "checks")
        wait_for(lambda: len(idle_ids(api, path)) >= 2, "handoff")
        require(api(target)["agent"] == "kovan", "Unexpected worker")
        require(
            decision(api, target, "kovan", "edit", "quote.mjs") == "deny",
            "Writable child",
        )
        require(len(results(api, path)) == 1, "Extra dispatch")
    events = results(api, target)
    require(not sink.root and not sink.worker, "Incomplete script")
    require(
        all(e["status"] == "completed" for e in events),
        "Tool failed: " + str([e.get("error") for e in events]),
    )
    require(all(model == "reader" for _, model, _, _ in sink.trace), "Model drift")
    require(
        not any(seen for root, _, _, seen in sink.trace if root), "Root loaded guide"
    )
    worker = [(tools, seen) for root, _, tools, seen in sink.trace if not root]
    output = [e["content"][0]["text"] for e in events]
    if not candidate:
        require(
            not worker and len(events) == 1 and "10 percent" in output[0], "Direct read"
        )
        return
    require(
        [seen for _, seen in worker]
        == ([True] * 4 if embedded else [False] + [True] * 4),
        "Guide delivery",
    )
    require(not api(target + "/permission"), "Pending permission")
    checks = events[-3:]
    exits = [e.get("metadata", {}).get("exit") for e in checks]
    if control and candidate == "Nox":
        require(
            exits == [None, None, 0]
            and "# pass 2" in output[-1]
            and "# fail 0" in output[-1],
            "Pricing control",
        )
    elif control:
        version = re.search(r"v(\d+)\.", output[-2])
        require(
            exits == [None, 0, 0] and version and version[1] + ".x" in output[-3],
            "Runtime control",
        )
    elif candidate == "Nox":
        require(
            exits == [None, None, 1]
            and "10 percent" in output[-3]
            and "total / 5" in output[-2]
            and all(
                s in output[-1]
                for s in (
                    "not ok",
                    "/discount",
                    "/standard",
                    "actual: 24",
                    "expected: 27",
                    "# pass 1",
                    "# fail 1",
                )
            ),
            "Regression evidence",
        )
    else:
        require(
            exits == [None, 0, 1]
            and "20.x" in output[-3]
            and re.search(r"v(?!20\.)\d+\.", output[-2])
            and "SyntaxError" in output[-1],
            "Preflight evidence",
        )
    print(
        candidate,
        "embedded" if embedded else "skill",
        "control" if control else "fault",
        len(events),
        "worker calls",
        exits,
        flush=True,
    )
    return [tools for tools, _ in worker[-4:]], [e["input"] for e in checks]


def compare(exe, root, project, sink, candidate, embedded):
    env, work = setup(root, project, sink)
    seed(work, JOB)
    (work / FIXTURES).write_text(json.dumps(EXTRA))
    (work / NEW).write_text(json.dumps(MEMBER))
    (work / "contract.txt").write_text("Members receive 10 percent off.")
    source = work / "quote.mjs"
    original = source.read_text()
    source.write_text(original.replace("total / 10", "total / 5"))
    (work / "package.json").write_text('{"engines":{"node":"20.x"},"main":"start.mjs"}')
    (work / "start.mjs").write_text("export const port = ;")
    base = work / ".opencode" if project else root / "XDG_CONFIG_HOME/opencode"
    name = CASES[candidate][0]
    guide = (LAB / (name + ".md")).read_text()
    body = guide.split("---", 2)[2].strip()
    sink.marker = body.splitlines()[0]
    if embedded:
        agent = base / "agents/kovan.md"
        with agent.open("a", encoding="utf-8") as f:
            f.write(f"\n## {candidate} specialization\n\n{body}\n")
    else:
        directory = base / "skills" / name
        directory.mkdir(parents=True)
        (directory / "SKILL.md").write_text(guide)
    with runtime(exe, env, work) as (api, catalog):
        require("nox" not in catalog and "hephaestus" not in catalog, "Unexpected role")
        run(api, sink, None, embedded)
        fault = run(api, sink, candidate, embedded)
        # The host restores healthy inputs between independent sessions.
        source.write_text(original)
        major = (
            subprocess.check_output(["node", "--version"], text=True)
            .strip()
            .removeprefix("v")
            .split(".")[0]
        )
        (work / "package.json").write_text(
            json.dumps({"engines": {"node": major + ".x"}, "main": "start.mjs"})
        )
        (work / "start.mjs").write_text("export const port = 3000")
        control = run(api, sink, candidate, embedded, control=True)
        require(fault == control, "Different control checks")
        return fault


if __name__ == "__main__":
    exe = executable()
    with ThreadingHTTPServer(("127.0.0.1", 0), Replay) as sink:
        threading.Thread(target=sink.serve_forever, daemon=True).start()
        try:
            for project in (True, False):
                print("Project" if project else "Global", flush=True)
                for candidate in CASES:
                    variants = []
                    for embedded in (False, True):
                        with tempfile.TemporaryDirectory() as tmp:
                            variants.append(
                                compare(
                                    exe, Path(tmp), project, sink, candidate, embedded
                                )
                            )
                    require(variants[0] == variants[1], "Different tools or checks")
        finally:
            sink.shutdown()
