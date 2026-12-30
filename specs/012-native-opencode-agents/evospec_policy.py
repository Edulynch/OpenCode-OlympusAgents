"""Native OpenCode + EvoSpec, deterministic local tool calls, no live inference."""

import json
import tempfile
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

from children import MODEL
from evospec_delegation import call, seed
from evospec_session import CLI, HISTORY, LOCATOR, cli
from execution import results
from isolated_analysis import handoff
from probe import executable, require
from specialists import Replay
from worker_permissions import dispatch, native_fixture, server


class VerdictReplay(Replay):
    """Synthetic answer for the isolated Vera turn, never a production decision."""

    def respond(self, delta, finish):
        if finish == "stop" and getattr(self.server.reply, "verdict", None):
            delta["content"] = self.server.reply.verdict
        super().respond(delta, finish)


def exercise(api, sink, work, env, author, fid, advisor):
    parent = "session/" + api("session", {"title": "Review policy fixture"})["id"]
    api(parent + "/agent", {"agent": "kael"})
    api(parent + "/model", {"model": MODEL})
    child = None
    sink.trace = []
    sink.marker = "previous-session-sentinel"
    sink.reply = threading.local()
    sink.proposal = None
    leaked = False

    def observe(primary, messages):
        nonlocal leaked
        leaked |= bool(LOCATOR.search(str(messages)))
        sink.reply.verdict = None
        if not primary and sink.proposal and "EVOSPEC_REVIEW" in str(messages[-1]):
            text = str(messages[-1])
            sink.received = (sink.proposal in text and "Native EvoSpec preview" in text
                             and "advisor_request" in text and "statement" in text
                             and "olympus_binding" not in text)
            sink.reply.verdict = "EVOSPEC FAVORABLE " + sink.proposal

    sink.observe = observe

    def step(command):
        nonlocal child
        before = len(results(api, child, limit=HISTORY)) if child else 0
        child = dispatch(api, sink, parent, f"Policy step {before}", child,
                         calls=[("shell", {"command": command})])
        history = results(api, child, limit=HISTORY)
        require(len(history) == before + 1, "Missing CLI call")
        require(not leaked and not LOCATOR.search(str(history)), "Locator exposed")
        result = history[-1]
        require(result["status"] == "completed", "Rejected CLI command")
        text = result["content"][0]["text"].strip()
        if result["metadata"]["exit"] != 0:
            raise RuntimeError(json.loads(text)["error"]["code"])
        if command == CLI + " session olympus":
            require(text == "OLYMPUS_SESSION", "Private open")
            return
        return json.loads(text)["continuity"]

    prefix = CLI + " --session OLYMPUS_SESSION "
    step(CLI + " session olympus")
    mode = "INDEPENDENT_ADVISOR" if advisor else "INDEPENDENT_SESSION"
    for revision, action in enumerate(("review", "accept", "close"), 9):
        grant = step(prefix + "delegation --json")["delegation"]
        require(grant["state"] == "ACTIVE" and grant["review_policy"] == mode, mode)
        data = dict(phase="preview", action=action, feature_id=fid, assessment="FAVORABLE",
                    reason="Verified the header, numeric ID, quoted comma and one CSV record.")
        if action == "review":
            data["evidence_refs"] = "all"
        if advisor:
            data["advisor"] = True

        def request():
            if not advisor or grant.get("decision_transport") == "inline-json-v1":
                return step(f"{prefix}delegation --revision {revision} --data '{json.dumps(data)}' --json")
            return step(f"'{json.dumps(data)}' | {prefix}delegation --revision {revision} --data - --json")

        preview = request()
        require(("advisor_request" in preview) == advisor, "Wrong preview route")
        if advisor:
            require(call(work, env, author, "delegation")["revision"] == revision, "Preview wrote history")
            require(preview["advisor_request"].get("opencode_sibling") == "olympus-v1"
                    and preview.get("olympus_binding"), "Private proof unavailable")
            sink.proposal = preview["proposal_id"]
            sink.received = False
            task = "ANALYSIS_ONLY\nEVOSPEC_REVIEW\n" + json.dumps({
                "proposal_id": sink.proposal,
                "file": (work / "README.md").read_text(encoding="utf8"),
            })
            path = handoff(api, sink, parent, "vera", task)
            require("EVOSPEC FAVORABLE " + sink.proposal in str(api(path + "/message")), "Verdict")
            require(not leaked, "Locator reached advisor")
            sink.proposal = None
        step(prefix + "delegation --json")
        data.update(phase="apply", proposal_id=preview["proposal_id"])
        receipt = request()["receipt"]
        require(receipt["source"] == "DELEGATED", action)
        if advisor:
            proof = receipt["statement"]["advisor"]
            require(proof["child"] == path.split("/")[-1] and proof["role"] == "vera"
                    and proof["parent"] == parent.split("/")[-1] and proof["executor"] == child.split("/")[-1]
                    and proof["proposal_id"] == preview["proposal_id"], "Wrong advisor proof")
        else:
            require(receipt["id"] == preview["proposal_id"], "Wrong session proposal")
        require(receipt["statement"]["reviewer"] not in receipt["statement"]["actor"], "Self-review")
    fresh = call(work, env, author, "review", fid)
    require(fresh["revision"] == 12 and fresh["review_feature"]["status"] == "CLOSED", "Closure")
    print(mode, "CLOSED", fresh["revision"])


if __name__ == "__main__":
    for advisor in (False, True):
        with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1", 0), VerdictReplay) as sink:
            env, work = native_fixture(Path(tmp), sink)
            # Share a disposable home between Core and OpenCode, never the real profile.
            env["HOME"] = env["USERPROFILE"]
            env["XDG_DATA_HOME"] = str(Path(env["USERPROFILE"]) / ".local/share/olympus")
            env["OPENCODE_DB"] = str(Path(env["XDG_DATA_HOME"]) / "opencode/opencode.db")
            author, fid = seed(work, env)
            if advisor:
                cli(work, env, "integrate", "--reviewer", "inherit")
            threading.Thread(target=sink.serve_forever, daemon=True).start()
            try:
                with server(executable(), env, work) as api:
                    exercise(api, sink, work, env, author, fid, advisor)
            finally:
                sink.shutdown()
