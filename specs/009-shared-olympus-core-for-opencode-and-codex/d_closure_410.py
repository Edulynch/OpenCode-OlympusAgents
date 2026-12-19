"""D-only, read-only observations during teardown. No model or editor entry points."""
import json
import queue
import time


def snapshot(base, limit):
    """Keep ordinal and actor, never the raw request or response."""
    def lines(name):
        path = base / name
        return path.read_text().splitlines() if path.is_file() else []

    admissions = [row.split() for row in lines("admitted")]
    meter = []
    invalid = False
    for row in lines("meter"):
        try:
            values = json.loads(row)
            if not (isinstance(values, list) and len(values) == 6
                    and values[0] in ("kael", "kovan") and isinstance(values[-1], str)
                    and all(type(n) is int and n >= 0 for n in values[1:5])
                    and values[1] > 0 and values[2] <= values[1] and values[4] <= values[3]):
                raise ValueError
        except ValueError:
            invalid = True
            break
        meter.append(values)
    seen, slots = set(), []
    for index, entry in enumerate(admissions):
        valid = len(entry) == 2 and entry[0] in ("kael", "kovan") and entry[1] not in seen
        state = "pending"
        if not valid:
            state = "invalid"
        else:
            seen.add(entry[1])
            if index < len(meter):
                state = "metered" if entry == [meter[index][0], meter[index][-1]] else "mismatch"
            elif invalid:
                state = "invalid"
        slots.append(dict(slot=index + 1, actor=entry[0] if valid else "unknown", state=state))
    busy = (base / "active").exists()
    matched = (not busy and not invalid and 0 < len(slots) == len(meter) <= limit
               and all(row["state"] == "metered" for row in slots))
    return dict(slots=slots, active_lock=busy, accounted=matched, admitted=len(slots), meter=meter)


def drain(base, inbox, observe, child_pending, audit, limit, *, clock=time.monotonic):
    """Do not dispatch or initiate work. Bound late evidence by the original deadline."""
    end = min(clock() + 3, float((base / "effect-deadline").read_text()))
    audit["child_pending_at_root"] = bool(child_pending())
    while True:
        state = snapshot(base, limit)
        if not child_pending() and state["accounted"]:
            audit["drain"] = "complete"
            return
        left = end - clock()
        if left <= 0:
            audit["drain"] = "timeout"
            raise TimeoutError("D closure evidence incomplete")
        try:
            message = inbox.get(timeout=min(.03, left))
        except queue.Empty:
            continue
        if not isinstance(message, dict) or "id" in message or "error" in message:
            audit["drain"] = "interrupted"
            raise RuntimeError("unexpected request or disconnect during D closure")
        method = message.get("method")
        if method == "item/completed":
            kind = message.get("params", {}).get("item", {}).get("type")
            if kind not in ("agentMessage", "dynamicToolCall"):
                continue
        if method in ("turn/completed", "item/completed", "thread/tokenUsage/updated", "error"):
            try:
                observe(message)
            except Exception:
                audit["drain"] = "invalid_event"
                raise
