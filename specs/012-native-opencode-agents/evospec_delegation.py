"""Offline #495 protocol probe. Requires EvoSpec 0.23.0. No model or real project."""

import json
import tempfile
from pathlib import Path

from evospec_session import cli
from probe import isolated, require

HOST = ("--client", "opencode")


def session(work, env):
    result = json.loads(cli(work, env, *HOST, "session", "open", "--json"))
    return (*HOST, "--session", result["session"]["handle"])


def call(work, env, host, *args, data=None, error=None):
    raw = cli(work, env, *host, *args, "--json", data=data, error=error)
    if not error:
        return json.loads(raw)["continuity"]


def seed(work, env, permissions="review,accept,close"):
    """Prepare synthetic chat authority and independent implementation via the CLI."""
    cli(work, env, "init", "--agent", "opencode")
    author = session(work, env)

    def write(operation, revision, **data):
        return call(
            work,
            env,
            author,
            operation,
            "--revision",
            str(revision),
            "--data",
            "-",
            data=data,
        )["feature"]

    feature = write(
        "specify",
        0,
        title="CSV",
        outcome="Explain CSV format",
        plan="Document the format",
        criteria=[
            {
                "description": "Document the id,name CSV header and a quoted name containing a comma.",
                "check_kind": "review",
                "check_target": "README.md",
            }
        ],
        tasks=[{"title": "Document CSV", "criteria": [0]}],
    )
    fid = feature["id"]
    args = ("delegation", "--propose", permissions)
    preview = call(work, env, author, *args)
    grant = call(
        work, env, author, *args, "--revision", "1", "--relay", preview["proposal_id"]
    )
    require(grant["receipt"]["source"] == "AGENT_RELAYED", "fixture grant")
    start = write("implement", 2, feature_id=fid, phase="start", mode="ALL")
    scope = {
        "feature_id": fid,
        "mandate_id": start["mandate"]["id"],
        "task_id": feature["tasks"][0]["id"],
    }
    write("implement", 3, **scope, phase="begin")
    (work / "README.md").write_text(
        'CSV example:\nid,name\n1,"Doe, Jane"\n', encoding="utf8"
    )
    write(
        "implement",
        4,
        **scope,
        phase="report",
        result="SUCCEEDED",
        report="Documented CSV.",
    )
    write(
        "verify",
        5,
        **scope,
        criterion_id=feature["criteria"][0]["id"],
        report="README.md shows id,name and a quoted name containing a comma.",
    )
    return author, fid


def exercise(work, env, limited):
    author, fid = seed(work, env, "review" if limited else "review,accept,close")
    require('1,"Doe, Jane"' in (work / "README.md").read_text(), "CSV evidence")
    reviewer = session(work, env)
    ids = set()
    for revision, action in enumerate(("review", "accept", "close"), 6):
        state = call(work, env, reviewer, "delegation")
        require(
            state["revision"] == revision
            and state["delegation"]["state"] == "ACTIVE"
            and action in state["delegation"]["permissions"],
            "authority",
        )
        args = ("delegation", "--revision", str(revision), "--data", "-")
        data = {
            "phase": "preview",
            "action": action,
            "feature_id": fid,
            "assessment": "FAVORABLE",
            "reason": "Verified id,name and the quoted comma in README.md.",
        }
        if action == "review" and limited:
            call(
                work,
                env,
                reviewer,
                *args,
                data={**data, "action": "accept"},
                error="DELEGATION_FORBIDDEN",
            )
        if action == "review":
            data["evidence_refs"] = "all"
        preview = call(work, env, reviewer, *args, data=data)
        proposal = preview["proposal_id"]
        apply = dict(data, phase="apply", proposal_id=proposal)
        if action == "review":
            call(work, env, author, *args, data=apply, error="SELF_REVIEW")
            call(
                work,
                env,
                reviewer,
                "delegation",
                "--revision",
                str(revision - 1),
                "--data",
                "-",
                data=apply,
                error="STALE_REVISION",
            )
        result = call(work, env, reviewer, *args, data=apply)
        receipt = result["receipt"]
        require(
            receipt["source"] == "DELEGATED"
            and receipt["id"] == proposal
            and proposal not in ids,
            action,
        )
        ids.add(proposal)
        require(
            call(work, env, author, "delegation")["event"] == receipt, "fresh receipt"
        )
        print(action, "DELEGATED", result["revision"])
        if limited:
            break
    # General status may omit a closed Feature. Read it by code in the same
    # reviewer session and compare with an independent canonical-ID lookup.
    fresh = call(work, env, reviewer, "review", "001")
    status = call(work, env, author, "review", fid)
    view = status["review_feature"]
    require(
        fresh["revision"] == status["revision"] == result["revision"]
        and fresh["review_feature"] == view
        and view["status"] == ("OPEN" if limited else "CLOSED")
        and not view["pending_review_decisions"],
        "fresh state",
    )
    print(view["status"], "zero pending")


if __name__ == "__main__":
    for restricted in (True, False):
        with tempfile.TemporaryDirectory(prefix="oa-495-") as directory:
            environment, project, _ = isolated(Path(directory))
            exercise(project, environment, restricted)
