"""Isolated D effect arbitration. No editor, model or authentication access."""
import json
import time


class AdmissionStopped(ValueError):
    """Release the reservation before the hook waits for supervisor shutdown."""


def check_open(base):
    if (base / "closing").exists():
        raise AdmissionStopped("closing")
    if (base / "halt").exists() or (base / "done").exists():
        raise AdmissionStopped("stop")


def reserve(base, actor, ref=None):
    """Publish a fully initialized, unique owner without replacing a contender."""
    import os
    from uuid import uuid4
    check_open(base)
    if (base / "active").exists():
        raise FileExistsError("admission busy")
    owner = [actor, ref, uuid4().hex]
    staged = base / ("reservation-" + owner[-1])
    with staged.open("x") as out:
        json.dump(owner, out)
    try:
        check_open(base)
        os.link(staged, base / "active")
    finally:
        staged.unlink()
    return owner


def release(base, owner):
    lock = base / "active"
    if json.loads(lock.read_text()) != owner:
        raise AdmissionStopped("unpaired")
    lock.unlink()


def paired_owner(base, role, ref):
    owner = json.loads((base / "active").read_text())
    lines = (base / "admitted").read_text().splitlines()
    if (not isinstance(owner, list) or len(owner) != 3 or owner[:2] != [role, ref]
            or not lines or lines[-1].split() != [role, ref]):
        raise AdmissionStopped("unpaired")
    return owner


def admit(base, role, ref, limit):
    """A false result yields the lock to a competing hook or host review."""
    if not ref:
        raise AdmissionStopped("unpaired")
    try:
        owner = reserve(base, role, ref)
    except FileExistsError:
        return False
    committed = final = False
    try:
        check_open(base)
        if (base / "recovery-request").exists() and not (base / "recovery-ok").exists():
            return False
        path = base / "admitted"
        rows = path.read_text().splitlines() if path.exists() else []
        if len(rows) >= limit:
            raise AdmissionStopped("request_limit")
        if any(row.split()[-1:] == [ref] for row in rows):
            raise AdmissionStopped("unpaired")
        if len(rows) == limit - 1:
            if role != "kael":
                raise AdmissionStopped("reserved_for_kael")
            if not (base / "closed-kovan").is_file():
                (base / "awaiting-closure").touch()
                return False
            (base / "final-slot").touch(exist_ok=False)
            final = True
        previous_size = path.stat().st_size if path.exists() else 0
        try:
            with path.open("a") as out:
                check_open(base)
                committed = True
                out.write(f"{role} {ref}\n")
        except OSError:
            # Inspect only after close. Keep ownership if a partial append
            # or failed size check makes the result uncertain.
            if committed and path.stat().st_size == previous_size:
                committed = False
            raise
        return True
    finally:
        if not committed:
            if final:
                (base / "final-slot").unlink()
            release(base, owner)


def capture_effect(gate, audit):
    """Observe a spent reservation after shutdown. Never reconcile or reopen it."""
    if not gate or not gate.spent:
        return
    audit["effect"] = dict(retry=False, receipt=False, verified=False)
    try:
        valid = (gate.receipt.read_bytes() == gate.record and
                 (gate.status == "RECONCILED" or gate.owner.read_bytes() == gate.record))
        if valid:
            audit["effect"].update(receipt=True, verified=audit.get("editor_verified") is True,
                                   fingerprint=gate.record.decode("ascii"))
    except (AttributeError, OSError, UnicodeError):
        pass


def classify_failure(audit):
    """Keep a failed session separate from a verified editor effect."""
    proof = audit.get("effect")
    if not proof:
        return
    confirmed = (proof["verified"] and proof["receipt"] and audit.get("inventory")
                 and audit.get("sentinel"))
    audit["completed"] = False
    audit["root"]["outcome"] = "failed_after_delivery" if confirmed else "effect_unconfirmed"
    audit["blocked"] = ["D: spent grant, no replay"]


def hold_excessive_wait(base, args, call):
    """Hold the editor before denying a known, valid long wait."""
    if not isinstance(args, dict) or set(args) != {"timeout_ms"}:
        return False
    ms = args["timeout_ms"]
    if type(ms) is not int or not 10000 < ms <= 3600000:
        return False
    remaining = float((base / "effect-deadline").read_text()) - time.monotonic()
    if (remaining < 30 or ms / 1000 + 6 <= remaining
            or not (base / "status-open").is_file() or not (base / "spawn-kovan").is_file()
            or any((base / key).exists() for key in ("recovery-request", "status-used", "done",
                                                      "closed-kovan", "halt", "journal/writer.lock"))
            or not claim(base, "read-" + call)):
        return False
    for name in ("wait-denied", "recovery-request"):
        with (base / name).open("x") as out:
            out.write(call)
    return True


def admit_wait(base, args, require, wait):
    """Only a bounded parent wait. Never hold the event pump during review."""
    require(isinstance(args, dict) and set(args) <= {"timeout_ms"}, "wait_shape")
    ms = args.get("timeout_ms", 30000)
    require(type(ms) is int and 10000 <= ms <= 3600000, "wait_shape")
    require((base / "spawn-kovan").is_file(), "wait_state")
    deadline = float((base / "effect-deadline").read_text())

    def room():
        require(not any((base / f).exists() for f in ("done", "halt")), "wait_state")
        require(time.monotonic() + ms / 1000 + 6 <= deadline, "wait_budget")

    room()
    if (base / "recovery-request").exists():
        end = time.monotonic() + 8

        def acknowledged():
            room()
            require(time.monotonic() < end, "wait_review")
            if not (base / "recovery-ok").exists():
                (base / "wait-pending").touch()
                return False
            require((base / "recovery-ok").read_text() == (base / "recovery-request").read_text()
                    and bool((base / "recovery-ok").read_text()), "wait_review")
            return True

        wait(acknowledged)
    room()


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
            and not any((base / f).exists() for f in ("closed-kovan", "done", "halt", "closing"))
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
    """Review at most one denied status filter or excessive wait in supervised D."""
    def check(condition):
        if not condition:
            raise ValueError("unverified denial")

    check(run["eventName"] == "preToolUse" and run["status"] == "blocked"
          and run["entries"] == [{"kind": "feedback", "text": "pilot-denial-410"}])
    check(started.count((parent, turn, run["id"])) == 1)
    path, = base.glob("deny-*.json")
    row = json.loads(path.read_text())
    call = (base / "recovery-request").read_text()
    expected = ("status_arguments", "collaboration.list_agents")
    if (base / "wait-denied").exists():
        check((base / "wait-denied").read_text() == call and (base / "spawn-kovan").is_file())
        expected = ("wait_budget", "collaboration.wait_agent")
    check((row["reason"], row["tool"]) == expected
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
    proof = base / "recovery-proof"
    with proof.open("x") as out:
        out.write(call)
    proof.rename(base / "recovery-ok")
    release_read(base, call)
    return row
