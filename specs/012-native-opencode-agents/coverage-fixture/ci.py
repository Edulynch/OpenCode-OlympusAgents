"""Local entrypoint of the disposable coverage job. Thresholds come from the job."""

import argparse
import difflib
import json
import subprocess
from pathlib import Path


def measure():
    result = subprocess.run(
        [
            "node",
            "--test",
            "--experimental-test-coverage",
            "--test-coverage-include=quote.mjs",
            "--test-reporter=lcov",
            "suite.mjs",
        ],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    if result.returncode:
        raise RuntimeError("Test suite failed")
    rows = result.stdout.splitlines()
    if [row for row in rows if row.startswith("SF:")] != ["SF:quote.mjs"]:
        raise RuntimeError("Unexpected coverage sources")
    lines = {}
    for row in rows:
        if row.startswith("DA:"):
            line, hits = row[3:].split(",")
            lines[int(line)] = int(hits) > 0
    branches = {
        key: int(value)
        for key, value in (
            row.split(":") for row in rows if row.startswith(("BRF:", "BRH:"))
        )
    }
    old = Path("base.mjs").read_text().splitlines()
    new = Path("quote.mjs").read_text().splitlines()
    changed = {
        i + 1
        for op, _, _, start, end in difflib.SequenceMatcher(
            None, old, new, autojunk=False
        ).get_opcodes()
        if op in ("insert", "replace")
        for i in range(start, end)
    }
    eligible = changed.intersection(lines)
    return {
        "lines": [sum(lines.values()), len(lines)],
        "branches": [branches["BRH"], branches["BRF"]],
        "new-lines": [sum(lines[i] for i in eligible), len(eligible)],
    }


if __name__ == "__main__":
    Path("coverage-result.json").unlink(missing_ok=True)
    parser = argparse.ArgumentParser()
    for key in ("lines", "branches", "new-lines"):
        parser.add_argument("--" + key, type=int, dest=key)
    thresholds = {k: v for k, v in vars(parser.parse_args()).items() if v is not None}
    totals = measure()
    if not thresholds or any(
        not 0 <= v <= 100 or not totals[k][1] for k, v in thresholds.items()
    ):
        raise RuntimeError("Missing coverage policy or denominator")
    failed = [
        k
        for k, minimum in thresholds.items()
        if totals[k][0] * 100 < minimum * totals[k][1]
    ]
    report = json.dumps({"thresholds": thresholds, "totals": totals, "failed": failed})
    Path("coverage-result.json").write_text(report)
    print(report)
    raise SystemExit(1 if failed else 0)
