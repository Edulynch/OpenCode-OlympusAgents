"""Optional Windows integration probe for #486. Requires EvoSpec 0.23.0 on PATH.

Uses the real OpenCode launcher and EvoSpec CLI with a scripted loopback provider.
All decisions are synthetic fixture inputs. This verifies transport and Core
guards, not model compliance, user authentication or live chat acceptance.
"""

import json
import re
import subprocess
import tempfile
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

from children import MODEL, RULES, decision
from execution import results
from probe import executable, require
from specialists import Replay
from worker_permissions import dispatch, native_fixture, server

LOCATOR = re.compile(r"oc1\.[0-9a-f]{32}\.[0-9a-f]{64}")
CLI = "evospec --client opencode"
# The 13-step replay exceeds OpenCode's default 50-message page.
HISTORY = 100


class PreviewReplay(Replay):
    """Return the proposal ID from the worker's actual CLI output."""

    def respond(self, delta, finish):
        if finish == "stop" and self.server.reply.preview:
            delta["content"] = "Proposal " + self.server.reply.preview
        super().respond(delta, finish)


def cli(work, env, *args, data=None, error=None):
    result = subprocess.run(
        ["evospec", *args],
        cwd=work,
        env=env,
        capture_output=True,
        check=False,
        input=json.dumps(data).encode() if data else None,
        timeout=20,
    )
    if error:
        require(
            result.returncode != 0
            and json.loads(result.stdout)["error"]["code"] == error,
            error,
        )
    else:
        require(result.returncode == 0, "Fixture CLI failed")
    return result.stdout


def seed(work, env):
    """Create one disposable Feature with two pending reports via public CLI."""

    cli(work, env, "init", "--agent", "opencode")
    # Separate local fixture writer. Its handle never enters OpenCode.
    local = json.loads(cli(work, env, "session", "open", "--json"))["session"]["handle"]

    def write(operation, revision, **data):
        raw = cli(
            work,
            env,
            "--session",
            local,
            operation,
            "--revision",
            str(revision),
            "--data",
            "-",
            "--json",
            data=data,
        )
        return json.loads(raw)["continuity"]["feature"]

    feature = write(
        "specify",
        0,
        title="CSV fixture",
        outcome="Inspect two synthetic reports.",
        criteria=[
            {
                "description": f"Report {i}",
                "check_kind": "review",
                "check_target": f"view{i}",
            }
            for i in range(2)
        ],
        tasks=[{"title": "CSV", "criteria": [0, 1]}],
    )
    fid = feature["id"]
    mandate = write(
        "implement", 1, feature_id=fid, phase="start", mode="ALL", close_feature=False
    )["mandate"]
    scope = {
        "feature_id": fid,
        "task_id": feature["tasks"][0]["id"],
        "mandate_id": mandate["id"],
    }
    write("implement", 2, **scope, phase="begin")
    write(
        "implement",
        3,
        **scope,
        phase="report",
        result="SUCCEEDED",
        report="Test export.",
    )
    for index, criterion in enumerate(feature["criteria"]):
        write(
            "verify",
            4 + index,
            **scope,
            criterion_id=criterion["id"],
            report="Fixture evidence.",
        )


def exercise(api, sink, work, env):
    parent = "session/" + api("session", {"title": "Synthetic review"})["id"]
    api(parent + "/agent", {"agent": "kael"})
    api(parent + "/model", {"model": MODEL})
    for action in ("shell", "execute"):
        require(decision(api, parent, "kael", action, "*") == "deny", action)
    child = None
    sink.reply = threading.local()
    sink.trace = []
    sink.marker = "unused"
    ledger = work / ".evospec/continuity.json"

    def step(label, suffix=None, error=None, *, diagnostic=False):
        nonlocal child
        sent = leaked = False
        delivered = set()
        notices = set()

        def observe(primary, messages):
            nonlocal sent, leaked
            sink.reply.preview = None
            leaked |= bool(LOCATOR.search(str(messages)))
            for message in messages:
                if message["role"] == "system":
                    notices.add(str(message["content"]))
            if primary:
                delivered.update(re.findall(r"Proposal ([a-f0-9]{64})", str(messages)))
            elif sent and messages[-1]["role"] == "tool":
                match = re.search(
                    r'"proposal_id":\s*"([a-f0-9]{64})"', messages[-1]["content"]
                )
                if match:
                    sink.reply.preview = match[1]
            elif not sent:
                command = CLI + " session open"
                if diagnostic:
                    command = "evospec doctor"
                elif suffix is not None:
                    require(
                        "OLYMPUS_SESSION" in str(messages), "Missing session marker"
                    )
                    command = f"{CLI} --session OLYMPUS_SESSION {suffix} --json"
                sink.worker.append(("shell", {"command": command}))
                sent = True

        sink.observe = observe
        previous = len(results(api, child, limit=HISTORY)) if child else 0
        child = dispatch(api, sink, parent, label, child)
        calls = results(api, child, limit=HISTORY)
        expected = "available" if suffix is None and not diagnostic else "bound"
        require(any("EvoSpec private launcher active" in n for n in notices), "Missing launcher notice")
        require(any("Private EvoSpec binding: " + expected in n for n in notices), "Missing binding notice")
        require(sent and len(calls) == previous + 1, "Missing or repeated CLI call")
        require(
            not leaked
            and not LOCATOR.search(str(api(parent + f"/message?limit={HISTORY}")))
            and not LOCATOR.search(str(api(child + f"/message?limit={HISTORY}"))),
            "Locator reached history or provider",
        )
        call = calls[-1]
        require(call["status"] == "completed", "Shell call failed")
        output = call["content"][0]["text"]
        if diagnostic:
            require(
                call["metadata"]["exit"] == 0 and "OpenCode actions readiness: READY" in output,
                "Standalone readiness diagnostic failed",
            )
            return
        if suffix is None:
            require(
                call["metadata"]["exit"] == 0 and output.strip() == "OLYMPUS_SESSION",
                "Missing private binding",
            )
            return
        response = json.loads(output)
        if error:
            require(response.get("error", {}).get("code") == error, error)
            return
        require(call["metadata"]["exit"] == 0, label)
        body = response["continuity"]
        if "proposal" in body:
            require(
                body["proposal"]["proposal_id"] in delivered, "Missing preview at Kael"
            )
        return body

    step("Open once")
    initial = ledger.read_bytes()
    step("Check installation readiness", diagnostic=True)
    require(ledger.read_bytes() == initial, "Diagnostic changed workflow state")
    step("Read delegation with a standalone workflow command", "delegation")
    require(ledger.read_bytes() == initial, "Delegation read changed workflow state")
    step("Check status", "status")
    view = step("Inspect pending reports", "review 001")["review_feature"]
    require(
        view["status"] == "OPEN" and len(view["pending_review_decisions"]) == 2,
        "Wrong starting state",
    )
    for revision, scope, action, expected in (
        (6, "all", "review_decision", "OPEN"),
        (7, "close", "complete", "CLOSED"),
    ):
        preview = f"review 001 --propose {scope}"
        proposal = step(f"Preview {action}", preview)["proposal"]
        require(
            proposal["revision"] == revision
            and proposal["action"] == action
            and proposal["feature"]["cycle"] == 1,
            "Wrong preview",
        )
        if scope == "all":
            require(
                proposal["selected_count"] == proposal["pending_count"] == 2,
                "Wrong report selection",
            )
        require(ledger.read_bytes() == initial, "Preview mutated history")
        pid = proposal["proposal_id"]
        require(re.fullmatch("[a-f0-9]{64}", pid), "Invalid proposal ID")
        confirm = f"{preview} --revision {revision} --relay {pid}"
        if scope == "all":
            # Exercise Core refusal outside the child. No transfer of Kovan's handle.
            client = ("--client", "opencode")
            other = json.loads(cli(work, env, *client, "session", "open", "--json"))[
                "session"
            ]["handle"]
            attempt = [*confirm.split(), "--json"]
            cli(work, env, *client, *attempt, error="INVALID_SESSION")
            cli(
                work, env, *client, "--session", other, *attempt, error="STALE_PROPOSAL"
            )
            require(ledger.read_bytes() == initial, "Rejected input changed history")
        receipt = step(
            f"Synthetic confirmation of {action} at {revision} for {pid}", confirm
        )
        require(receipt["revision"] == revision + 1, "Unexpected revision")
        require(
            receipt["receipt"]
            == {
                "source": "AGENT_RELAYED",
                "client": "opencode",
                "action": action,
                "proposal_id": pid,
            },
            "Wrong receipt",
        )
        view = step(f"Verify {expected}", "review 001")["review_feature"]
        require(
            view["status"] == expected and not view["pending_review_decisions"],
            "Wrong state after relay",
        )
        initial = ledger.read_bytes()
        # Negative fixture deliberately submits stale input to Core.
        step(f"Reject stale {action}", confirm, "STALE_REVISION")
        require(ledger.read_bytes() == initial, "Duplicate decision changed history")
    count = len(results(api, child, limit=HISTORY))
    api(parent, {"permissions": RULES}, "PATCH")
    dispatch(api, sink, parent, "Changed permissions", child, blocked=True)
    require(
        len(results(api, child, limit=HISTORY)) == count and ledger.read_bytes() == initial,
        "Stale worker performed more work",
    )
    require(
        len(api("session?parentID=" + parent.split("/")[-1])) == 1, "Unexpected worker"
    )
    require(
        not any(
            LOCATOR.search(str(p.read_bytes())) for p in work.rglob("*") if p.is_file()
        ),
        "Project contains locator",
    )


if __name__ == "__main__":
    with (
        tempfile.TemporaryDirectory() as tmp,
        ThreadingHTTPServer(("127.0.0.1", 0), PreviewReplay) as sink,
    ):
        env, work = native_fixture(Path(tmp), sink)
        seed(work, env)
        threading.Thread(target=sink.serve_forever, daemon=True).start()
        try:
            with server(executable(), env, work) as api:
                exercise(api, sink, work, env)
        finally:
            sink.shutdown()
    print(
        "PASS: one Kovan, private in-memory binding, separate approval and closure, stale replay rejected"
    )
