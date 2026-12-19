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


def fifth_scenarios(row):
    """All scenarios count cache once. Extra calls and reasoning are sensitivity checks."""
    calls = row["calls"]
    inclusive = row["input"]
    visible = row["output"]
    return {
        "target_margin": 108000 - inclusive,
        "stop_margin": 120000 - inclusive,
        "one_more_wait": inclusive + row["lastWait"],
        "two_more_waits": inclusive + 2 * row["lastWait"],
        "longer_results": inclusive + row["carried"] * 100,
        "longer_and_wait": inclusive + row["carried"] * 100 + row["lastWait"] + 500,
        "output_277": visible + calls * 277,
        "output_500": visible + calls * 500,
        "reasoning_room_per_call": (6000 - visible) // calls,
    }


def compare_fifth():
    lab = Path(__file__).with_name("native_identity_410.py")
    env = {k: v for k, v in os.environ.items() if not k.startswith("OLYMPUS_410_")}
    for mode in ("grouped", "separate", "reword"):
        proc = subprocess.run(
            [sys.executable, "-B", str(lab), "--editor", "team"],
            env=dict(env, OLYMPUS_410_FIFTH=mode), check=True, text=True, stdout=subprocess.PIPE,
        )
        line, = [s for s in proc.stdout.splitlines() if s.startswith("fifth410 ")]
        row = json.loads(line.split(" ", 1)[1])
        assert row["fifth"] == mode
        for metric in ("input", "calls"):
            assert sum(x[metric] for x in row["totals"].values()) == row[metric]
        assert sum(x["replies"] for x in row["totals"].values()) == row["output"]
        print(json.dumps(dict(row, **fifth_scenarios(row))), flush=True)


if __name__ == "__main__":
    if not __debug__ or os.name != "nt":
        raise SystemExit("Windows and assertions required")
    if sys.argv[1:] == ["--pilot-five"]:
        compare_fifth()
        sys.exit(0)
    if sys.argv[1:] == ["--pilot-two"]:
        os.environ["OLYMPUS_410_REHEARSAL"] = "2"
    elif sys.argv[1:]:
        raise SystemExit("Expected --pilot-two or --pilot-five")
    else:
        os.environ.pop("OLYMPUS_410_REHEARSAL", None)
    joint, joint_input = compare(False)
    split, split_input = compare(True)
    # Sensitivity only. A later wait can carry more history than the first one.
    print("one more equal-cost wait (extrapolated)", 2 * split - joint,
          "serialized input", 2 * split_input - joint_input)
