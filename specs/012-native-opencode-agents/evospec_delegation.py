"""Offline #495/#517/#520 protocol probe with four synthetic reports, no model."""

import json
import tempfile
from pathlib import Path

from evospec_session import cli
from probe import isolated, require

HOST = ("--client", "opencode")
CRITERIA = (
    "CSV header is id,name",
    "First record has numeric ID 1",
    "Quoted name contains a comma",
    "Example has one data record after the header",
)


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
    cli(work, env, "integrate", "--reviewer", "INDEPENDENT_SESSION")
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
            {"description": text, "check_kind": "review", "check_target": "README.md"}
            for text in CRITERIA
        ],
        tasks=[{"title": "Document CSV", "criteria": list(range(len(CRITERIA)))}],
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
    for revision, criterion in enumerate(feature["criteria"], 5):
        write(
            "verify",
            revision,
            **scope,
            criterion_id=criterion["id"],
            report="README.md: " + criterion["description"],
        )
    return author, fid


def check_grant_previews(inspect, propose):
    """Check what Kael can compare without relaying either proposed change."""
    before = inspect()
    current = before["delegation"]
    require(
        current["state"] == "ACTIVE"
        and set(current["permissions"]) == {"review", "accept", "close"}
        and current["features"] == "*" and current["expires_at"] is None,
        "current project grant",
    )
    ids = set()
    for scope in ("review", "revoke"):
        preview = propose(scope)
        change = preview["statement"]
        require(
            preview["revision"] == change["basis_revision"] == before["revision"]
            and change["project"] == current["project"]
            and change["previous"] == current["grant_id"]
            and preview["proposal_id"] and preview["proposal_id"] not in ids
            and preview["trust"] and "receipt" not in preview,
            "grant preview identity",
        )
        ids.add(preview["proposal_id"])
        if scope == "review":
            require(
                change["action"] == "grant" and change["permissions"] == ["review"]
                and change["features"] == "*" and change["expires_at"] is None
                and change["reviewer"] == "INDEPENDENT_SESSION",
                "replacement retains review only",
            )
        else:
            require(change["action"] == "revoke" and not change.get("permissions"), "revocation")
        require(inspect() == before, "preview changed delegation history")


def exercise(work, env, limited):
    author, fid = seed(work, env, "review" if limited else "review,accept,close")
    require(
        (work / "README.md").read_text().splitlines() == ["CSV example:", "id,name", '1,"Doe, Jane"'],
        "CSV evidence",
    )
    reviewer = session(work, env)
    if not limited:
        check_grant_previews(
            lambda: call(work, env, reviewer, "delegation"),
            lambda scope: call(work, env, reviewer, "delegation", "--propose", scope),
        )
    initial = call(work, env, reviewer, "review", fid)
    require(len(initial["review_feature"]["pending_review_decisions"]) == len(CRITERIA), "report count")
    ids = set()
    for revision, action in enumerate(("review", "accept", "close"), initial["revision"]):
        state = call(work, env, reviewer, "delegation")
        require(
            state["revision"] == revision
            and state["delegation"]["state"] == "ACTIVE"
            and state["delegation"]["review_policy"] == "INDEPENDENT_SESSION"
            and action in state["delegation"]["permissions"],
            "authority",
        )
        args = ("delegation", "--revision", str(revision), "--data", "-")
        data = {
            "phase": "preview",
            "action": action,
            "feature_id": fid,
            "assessment": "FAVORABLE",
            "reason": "Verified id,name and one record with ID 1 and a quoted comma in README.md.",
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
            call(work, env, author, *args, data=data, error="SELF_REVIEW")
        preview = call(work, env, reviewer, *args, data=data)
        statement = preview["statement"]
        require(
            statement["actor"] and statement["reviewer"] not in statement["actor"],
            "reviewer must be independent of implementation",
        )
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
            and receipt["statement"] == statement
            and receipt["statement"]["action"] == action
            and receipt["statement"]["feature_id"] == fid
            and len(set(receipt["statement"]["evidence_refs"])) == len(CRITERIA)
            and result["revision"] == revision + 1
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
