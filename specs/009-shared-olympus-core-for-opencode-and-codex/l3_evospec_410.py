"""Host-side EvoSpec admission for #410. Never starts a model or reads credentials."""
from pathlib import Path

SESSION = "codex-olympus-404"
FEATURE = "F-e397fc10ccc24e36a94f8c68fa33b29c"
TASK = "T-adfcaa57378f44538c27dba7c2882c15"


def state(execute, root, revision, number):
    status = execute(root, "status", None, SESSION)
    feature = status["selected_feature"]
    task, = [t for t in feature["tasks"] if t["id"] == TASK]
    if not (status["revision"] == revision and status["execution"] is None
            and feature["id"] == FEATURE and feature["code"] == "009"
            and feature["mandate"]["mode"] == "PARTIAL"
            and type(number) is int and number > 12 and task["attempts"] == number - 1):
        raise ValueError("stale or busy T006")
    return feature, task


def renew(execute, root, revision, number, *, include_integrations=False):
    """Explicit operator step after approval only. No attempt or sampling here."""
    feature, task = state(execute, root, revision, number)
    mandate = feature["mandate"]
    if task["eligible"] or task["status"] != "BLOCKED":
        raise ValueError("T006 is not awaiting a fresh mandate")
    # Limit the new mandate to T006 and its actual prerequisite closure.
    ids = {TASK}
    if include_integrations:
        # Only for an explicitly requested review of #409 isolation as part of the scope.
        integration, = [t for t in feature["tasks"] if t["title"].startswith("#409 ")]
        ids.add(integration["id"])
    for _ in feature["tasks"]:
        for row in feature["tasks"]:
            if row["id"] in ids:
                ids.update(row["depends_on"])
    selected = [row["id"] for row in feature["tasks"] if row["id"] in ids]
    if selected == mandate["task_ids"]:
        raise ValueError("Explicit renewed scope required")
    status = execute(root, "implement", revision, SESSION, dict(
        phase="start", mode="PARTIAL", feature_id=FEATURE, task_ids=selected,
        replace_mandate_id=mandate["id"]))
    _, current = state(execute, root, status["revision"], number)
    if not current["eligible"]:
        raise ValueError("T006 ineligible")
    return status["revision"]


def begin(execute, root, grant, report):
    feature, task = state(execute, root, grant["revision"], grant["attempt"])
    if not task["eligible"] or not report.startswith(f"L3 live-{grant['attempt']}-{grant['scope']} "):
        raise ValueError("scope or eligibility mismatch")
    return execute(root, "implement", grant["revision"], SESSION, dict(
        phase="begin", feature_id=FEATURE, task_id=TASK, mandate_id=feature["mandate"]["id"],
        report=report))


def checkpoint(python, grant):
    """Build a one-use host callback. The isolated EvoSpec process returns the complete receipt."""
    import json
    import subprocess

    used = False

    def record(report):
        nonlocal used
        if used:
            raise RuntimeError("no automatic retry")
        used = True
        data = subprocess.check_output(
            [str(python), "-I", "-B", "-X", "utf8", str(Path(__file__).resolve()), "begin"],
            input=json.dumps([grant, report]).encode(), timeout=15)
        return json.loads(data)
    return record


if __name__ == "__main__":
    import json
    import sys
    from evospec.continuity import execute

    if not __debug__ or sys.argv[1:] != ["begin"]:
        raise SystemExit("Only the approved host may supply a begin record")
    print(json.dumps(begin(execute, Path.cwd(), *json.load(sys.stdin)), ensure_ascii=True))
