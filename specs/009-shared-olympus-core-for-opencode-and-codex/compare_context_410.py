"""Compare native full-catalog requests using only the #410 loopback fixture."""

import json
import os
import subprocess
import sys
from pathlib import Path


def measure(mode, split):
    lab = Path(__file__).with_name("native_identity_410.py")
    cmd = [sys.executable, "-B", str(lab), "--editor", "team", "--estimate"]
    if split:
        cmd.append("--split")
    result = subprocess.run(
        cmd, env=dict(os.environ, OLYMPUS_410_BASE_PROBE=mode),
        stdout=subprocess.PIPE, text=True, check=True,
    )
    row, = [line for line in result.stdout.splitlines() if line.startswith("context410 ")]
    return json.loads(row.split(" ", 1)[1])


def compare(split):
    control = measure("control", split)
    compact = measure("compact", split)
    assert control["byRole"].keys() == compact["byRole"].keys()
    savings = 0
    for role, original in control["byRole"].items():
        current = compact["byRole"][role]
        assert original["signature"] == current["signature"], role
        assert original["calls"] == current["calls"], role
        savings += (original["base"] - current["base"]) * current["calls"]
    assert control["carried"] == compact["carried"]
    estimate = control["baseline"] - savings
    print("split" if split else "joint", "matched tools and guides")
    for run in (control, compact):
        groups = run.pop("byRole")
        print("base", {role: g["base"] for role, g in groups.items()}, run)
    print("saved", savings, "estimate", estimate, "margin", 108000 - estimate,
          "longer results", estimate + 100 * compact["carried"],
          "75% savings", control["baseline"] - savings * 3 // 4)
    return estimate, compact["input"]


if __name__ == "__main__":
    if not __debug__ or os.name != "nt":
        raise SystemExit("Windows and assertions required")
    if sys.argv[1:] == ["--pilot-two"]:
        os.environ["OLYMPUS_410_REHEARSAL"] = "2"
    elif sys.argv[1:]:
        raise SystemExit("Only --pilot-two is supported")
    else:
        os.environ.pop("OLYMPUS_410_REHEARSAL", None)
    joint, joint_input = compare(False)
    split, split_input = compare(True)
    # Sensitivity only. A later wait can carry more history than the first one.
    print("one more equal-cost wait (extrapolated)", 2 * split - joint,
          "serialized input", 2 * split_input - joint_input)
