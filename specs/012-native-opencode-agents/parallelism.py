"""Offline native scheduling probe for #458 task 8 and #268."""

import json
import os
import re
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

from children import MODEL, RULES, Script, child_path, idle_ids, setup, wait_for
from execution import (
    EDIT,
    ORIGINAL,
    READ,
    READY,
    SECOND,
    VERIFY,
    Provider,
    case,
    results,
)
from probe import executable, require, runtime

# Each index identifies a separate detail file. A and B are independent.
DATA = {
    "A": "Pricing index points to C.txt",
    "B": "Inventory index points to D.txt",
    "C": "Member discount is ten percent",
    "D": "Stock is reserved for five minutes",
}
DELAY = {"A": 0.55, "B": 1.8, "C": 0.55, "D": 0.55}


def prompt(key):
    return f"Inspect sample_{key} by reading {key}.txt only."


class Schedule(Script):
    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        state = self.server
        tools = {t["function"]["name"] for t in data.get("tools", [])}
        require(data["model"] == "reader", "Model drift")
        messages = str(data["messages"])
        if "subagent" in tools and state.limit == 0:
            if not state.sent:
                calls = [("read", {"path": k + ".txt"}) for k in state.graph]
                state.sent.update(state.graph)
            else:
                require(
                    all(DATA[k] in messages for k in state.graph),
                    "Direct lookup failed",
                )
                state.done.update(state.sent)
                calls = []
            answer = "Complete."
        elif "subagent" in tools:
            # Only a result delivered back to the parent can release a dependency.
            state.done.update(re.findall(r"accepted_([ABCD])", messages))
            if "rejected_A" in messages:
                state.rejected.add("A")
            ready = [
                k
                for k, dep in state.graph.items()
                if k not in state.sent and (not dep or dep in state.done)
            ]
            free = state.limit - len(state.sent - state.done - state.rejected)
            batch = ready[:free]
            state.sent.update(batch)
            calls = [
                (
                    "subagent",
                    {
                        "agent": "veyra",
                        "description": "Inspect sample",
                        "prompt": prompt(k),
                    },
                )
                for k in batch
            ]
            answer = (
                "Waiting for reports."
                if state.done | state.rejected != state.expected
                else "Complete."
            )
        else:
            require(
                not tools.intersection(
                    {"edit", "shell", "write", "subagent", "execute"}
                ),
                "Unexpected child access",
            )
            (key,) = set(re.findall(r"sample_([ABCD])", messages))
            if key not in state.starts:
                state.starts[key] = time.monotonic()
                time.sleep(DELAY[key])
                calls = [("read", {"path": key + ".txt"})]
                answer = ""
            else:
                require(
                    DATA[key] in str(data["messages"][-1]), "Missing source evidence"
                )
                state.ends[key] = time.monotonic()
                calls = []
                answer = (
                    "rejected_A" if state.reject and key == "A" else "accepted_" + key
                )
        if not calls:
            self.respond({"role": "assistant", "content": answer}, "stop")
            return
        items = [
            {
                "index": i,
                "id": f"call_{time.monotonic_ns()}_{i}",
                "type": "function",
                "function": {"name": name, "arguments": json.dumps(args)},
            }
            for i, (name, args) in enumerate(calls)
        ]
        self.respond({"role": "assistant", "tool_calls": items}, "tool_calls")


def trial(api, sink, waves, limit, reject=False):
    graph = {"A": None, "B": None}
    if waves:
        graph.update(C="A", D="B")
    sink.graph, sink.limit = graph, limit
    sink.reject, sink.rejected = reject, set()
    sink.expected = set(graph) - ({"C"} if reject else set())
    sink.sent, sink.done = set(), set()
    sink.starts, sink.ends = {}, {}
    parent = "session/" + api("session", {"title": "Read evidence"})["id"]
    api(parent + "/model", {"model": MODEL})
    api(parent + "/agent", {"agent": "kael"})
    api(parent, {"permissions": RULES}, "PATCH")
    start = time.monotonic()
    api(parent + "/prompt", {"text": "Use Veyra for the independent fixture sources."})
    wait_for(lambda: sink.done | sink.rejected == sink.expected, "all reports")
    wait_for(
        lambda: any(
            p.get("text") == "Complete."
            for m in api(parent + "/message")
            for p in m.get("content", [])
        ),
        "final answer",
    )
    elapsed = time.monotonic() - start
    if not limit:
        events = results(api, parent)
        require(
            not sink.starts
            and len(events) == 2
            and {e["input"]["path"] for e in events if e["status"] == "completed"}
            == {"A.txt", "B.txt"},
            "Expected two direct reads",
        )
        print("Kael direct", len(events), "reads, zero children")
        return
    require(
        sink.sent == sink.expected and sink.rejected == ({"A"} if reject else set()),
        "Invalid dispatch",
    )
    paths = set()
    for key in sink.expected:
        dep = graph[key]
        path = child_path(api, parent, prompt(key))
        require(
            path and path not in paths and idle_ids(api, path),
            "Missing distinct successful session",
        )
        paths.add(path)
        info = api(path)
        require(
            info["agent"] == "veyra" and info["parentID"] == parent.split("/")[-1],
            "Wrong lineage",
        )
        (event,) = results(api, path)
        require(
            event["status"] == "completed"
            and event["input"] == {"path": key + ".txt"}
            and DATA[key] in event["content"][0]["text"],
            "Unexpected evidence",
        )
        require(not dep or sink.starts[key] >= sink.ends[dep], "Premature dispatch")
    require(len(results(api, parent)) == len(sink.expected), "Extra dispatch")
    spans = [(sink.starts[k], sink.ends[k]) for k in sink.expected]
    peak = max(sum(a <= t < b for a, b in spans) for t, _ in spans)
    overlap = sum(
        max(0, min(b, d) - max(a, c))
        for i, (a, b) in enumerate(spans)
        for c, d in spans[:i]
    )
    print(
        len(graph),
        limit,
        peak,
        round(overlap, 3),
        round(elapsed, 3),
        {
            k: (round(sink.starts[k] - start, 3), round(sink.ends[k] - start, 3))
            for k in sorted(sink.expected)
        },
        flush=True,
    )
    require(peak == limit, "Unexpected overlap")
    if reject:
        print("Rejected A blocked C, B and D finished")
        return
    if waves and limit == 2:
        require(sink.starts["C"] < sink.ends["B"], "No rolling refill")

    return elapsed, overlap, sink.starts.get("C", sink.ends["A"]) - sink.ends["A"]


def writers(exe):
    with (
        tempfile.TemporaryDirectory() as tmp,
        ThreadingHTTPServer(("127.0.0.1", 0), Provider) as sink,
    ):
        threading.Thread(target=sink.serve_forever, daemon=True).start()
        try:
            root = Path(tmp)
            env, work = setup(root, True, sink)
            env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env["PATH"]
            directory = root / "scopes"
            directory.mkdir()
            config = root / "XDG_CONFIG_HOME/opencode/opencode.json"
            cfg = json.loads(config.read_text())
            cfg["plugins"][0]["options"]["scopeDirectory"] = str(directory)
            config.write_text(json.dumps(cfg))
            sink.seq = 0
            (work / "unrelated.json").write_text(ORIGINAL)
            with runtime(exe, env, work) as (api, _):
                for coupled in (False, True):
                    name = "coupled" if coupled else "small"
                    calls = [READ, EDIT, VERIFY] + (SECOND if coupled else [])
                    start = time.monotonic()
                    parent, _ = case(
                        api,
                        sink,
                        work,
                        directory,
                        name,
                        calls,
                        final=READY,
                        multiple=coupled,
                    )
                    events = results(api, parent)
                    require(
                        len(events) == 2 and "sessionID" in events[0]["metadata"],
                        "Expected one writer and receipt",
                    )
                    if coupled:
                        # case already checked both files against their exact expected bytes.
                        subprocess.run(
                            [
                                sys.executable,
                                "-I",
                                "-B",
                                "-c",
                                (
                                    "import json, runpy; ready = runpy.run_path('report.py')['is_ready']; "
                                    "status = json.loads(open('report.json').read())['status']; "
                                    "raise SystemExit(0 if ready(status) and not ready('pending') else 1)"
                                ),
                            ],
                            cwd=work,
                            check=True,
                            timeout=10,
                        )
                    print(
                        name,
                        len(calls),
                        "worker calls, one writer",
                        round(time.monotonic() - start, 3),
                    )
        finally:
            sink.shutdown()


if __name__ == "__main__":
    exe = executable()
    writers(exe)
    with (
        tempfile.TemporaryDirectory() as tmp,
        ThreadingHTTPServer(("127.0.0.1", 0), Schedule) as sink,
    ):
        threading.Thread(target=sink.serve_forever, daemon=True).start()
        try:
            env, work = setup(Path(tmp), True, sink)
            for key, value in DATA.items():
                (work / (key + ".txt")).write_text(value)
            with runtime(exe, env, work) as (api, _):
                trial(api, sink, False, 0)
                trial(api, sink, True, 2, reject=True)
                for waves in (False, True):
                    records = {1: [], 2: []}
                    for limit in (1, 2, 2, 1, 1, 2):
                        records[limit].append(trial(api, sink, waves, limit))
                    for limit, samples in records.items():
                        print(
                            "Median",
                            "waves" if waves else "pair",
                            limit,
                            [
                                round(statistics.median(column), 3)
                                for column in zip(*samples)
                            ],
                        )
        finally:
            sink.shutdown()
