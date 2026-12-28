"""Prepare an offline, reproducible OpenCode comparison. Never submit a prompt."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys


def configuration(value):
    match = re.fullmatch(r"([\w.:-]+)/([\w.:/-]+)#([\w-]+)", value, re.ASCII)
    if not match:
        raise argparse.ArgumentTypeError("expected provider/model#variant")
    _, model, variant = match.groups()
    if any(x in {"fast", "persistent"} for x in re.split(r"[-_./:]", model.lower())) or (
        variant.lower() in {"fast", "persistent"}
    ):
        raise argparse.ArgumentTypeError("Fast and Persistent are outside benchmark v1")
    return value


def main():
    raw = Path(__file__).with_name("roles-v1.json").read_bytes()
    suite = json.loads(raw)
    cases = suite["cases"]
    roles = sorted({case["role"] for case in cases.values()})
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("configs", nargs="*", type=configuration)
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from olympus.profiles import PRESETS

    teams = parser.add_mutually_exclusive_group()
    teams.add_argument("--profile", choices=PRESETS, type=str.capitalize)
    teams.add_argument("--premium", dest="profile", action="store_const", const="Premium")
    parser.add_argument("--role", choices=roles)
    parser.add_argument("--full", action="store_true", help="all three cases per role")
    parser.add_argument("--rounds", type=int, default=1)
    args = parser.parse_args()
    if bool(args.configs) == bool(args.profile):
        parser.error("choose a profile or explicit configurations")
    if args.profile:
        by_role = {role: configuration(f"{model}#{effort}")
                   for role, (model, effort) in PRESETS[args.profile].items()}
    if len(set(args.configs)) != len(args.configs) or args.rounds < 1:
        parser.error("use distinct configurations and at least one round")
    keys = list(cases) if args.full else suite["screen"]
    if args.role:
        keys = [k for k in keys if cases[k]["role"] == args.role]

    # Rotate each case's starting model and reverse order in paired rounds.
    size = 1 if args.profile else len(args.configs)
    stride = 3 if math.gcd(3, size) == 1 else 1
    digest = hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()
    for iteration in range(args.rounds):
        for slot in range(size):
            for index, key in enumerate(keys):
                position = size - 1 - slot if iteration % 2 else slot
                offset = (position + index * stride + iteration // 2) % size
                case = cases[key]
                print(json.dumps({
                    "suite": suite["version"], "sha256": digest,
                    "round": iteration + 1, "case": key, "role": case["role"],
                    "configuration": by_role[case["role"]] if args.profile else args.configs[offset],
                    "prompt": case["prompt"],
                }))
    print(f"{len(keys) * size * args.rounds} planned, 0 submitted", file=sys.stderr)


if __name__ == "__main__":
    main()
