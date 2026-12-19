"""Isolated D effect arbitration. No editor, model or authentication access."""
import json
import time


def claim(base, owner):
    """The only arbitration point, shared by the status and proposal hook processes."""
    try:
        with (base / "effect-owner").open("x") as out:
            out.write(owner)
        return True
    except FileExistsError:
        return False


def owns(base, owner):
    try:
        return (base / "effect-owner").read_text() == owner
    except FileNotFoundError:
        return False


def release_read(base, call):
    if not owns(base, "read-" + call):
        raise ValueError("status ownership mismatch")
    (base / "effect-owner").unlink()


def writer_ready(base, call):
    return (bool(call) and owns(base, "write-" + call)
            and (base / "status-open").is_file()
            and not any((base / f).exists() for f in ("closed-kovan", "done", "halt"))
            and (base / "status-used").exists() == (base / "status-checked").exists()
            and (base / "recovery-request").exists() == (base / "recovery-ok").exists())


def admit_writer(base, call, require, wait):
    """Wait in the hook, leaving the native event pump available for verification."""
    require(bool(call), "identity")
    try:
        (base / "proposal-once").touch(exist_ok=False)
    except FileExistsError:
        require(False, "proposal_repeat")
    deadline = min(time.monotonic() + 8, float((base / "effect-deadline").read_text()))

    def acquire():
        require(time.monotonic() < deadline, "status_timeout")
        require((base / "status-open").exists() and not (base / "halt").exists(), "status_closed")
        if claim(base, "write-" + call):
            return True
        (base / "proposal-waited").touch()
        return False

    wait(acquire)
    require(writer_ready(base, call), "status_closed")
    # Never reopen the status window. The editor still verifies the real grant,
    # thread, exact Boolean, inventory and ownership independently.


def review(base, run, *, guard, limits, session, parent, turn, started, inventory_ok, gate_ok):
    """A single rejected read may be acknowledged. No exceptions for other denials."""
    def check(condition):
        if not condition:
            raise ValueError("unverified status denial")

    check(run["eventName"] == "preToolUse" and run["status"] == "blocked"
          and run["entries"] == [{"kind": "feedback", "text": "pilot-denial-410"}])
    check(started.count((parent, turn, run["id"])) == 1)
    path, = base.glob("deny-*.json")
    row = json.loads(path.read_text())
    call = (base / "recovery-request").read_text()
    check(row["reason"] == "status_arguments" and row["tool"] == "collaboration.list_agents"
          and row["tool_shape"] == "joined" and row["call"] == call and row["parent_call"] is None)
    matches = [guard.correlate(row, session=session, thread=parent, turn=turn, call=run["id"][i+1:],
                               role="kael", root=parent) for i, ch in enumerate(run["id"]) if ch == ":"]
    check(matches.count("kael") == 1)
    check(owns(base, "read-" + call) and inventory_ok and gate_ok and (base / "status-open").is_file())
    check(not any((base / f).exists() for f in ("halt", "done", "status-used", "status-checked",
              "closed-kovan", "recovery-ok", "journal/writer.lock")) and not any((base / "journal").iterdir()))
    check(float((base / "effect-deadline").read_text()) - time.monotonic() >= 30)
    admitted = [line.split() for line in (base / "admitted").read_text().splitlines()]
    meter = [json.loads(line) for line in (base / "meter").read_text().splitlines()]
    check(admitted == [[r[0], r[-1]] for r in meter])
    check([r[0] for r in meter] in (["kael", "kael"], ["kael", "kael", "kovan"]))
    # Reserve two parent calls plus every child call not yet accounted for.
    needed = 4 - sum(r[0] == "kovan" for r in meter)
    check(limits[0] - len(admitted) >= needed and limits[1] - sum(r[1] for r in meter) >= 8000 * needed
          and limits[2] - sum(r[3] for r in meter) >= 500 * needed)
    with (base / "recovery-ok").open("x") as out:
        out.write(call)
    release_read(base, call)
    return row
