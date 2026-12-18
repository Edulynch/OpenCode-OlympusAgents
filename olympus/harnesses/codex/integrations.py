"""Inspect a caller-supplied snapshot. Never discover, connect to or configure servers."""

import re


class EvidenceError(Exception):
    """Fixed diagnostics only. Never echo an invalid snapshot."""


SOURCES = {"engram": {"reference", "summary"}, "evospec": {"feature", "revision", "status"}}
IDENTITY = {"project", "candidate", "inherited_mcp"}


def _validate(name, item, roles):
    if not isinstance(item, dict) or set(item) != SOURCES[name] | {"recipients"}:
        raise EvidenceError("invalid evidence fields")
    recipients = item["recipients"]
    if not isinstance(recipients, list) or not recipients or any(
            not isinstance(role, str) or role not in roles for role in recipients):
        raise EvidenceError("expected explicit evidence recipients")
    for key in SOURCES[name]:
        value = item[key]
        if key == "revision":
            if type(value) is not int or value < 0:
                raise EvidenceError("invalid workflow revision")
        elif (not isinstance(value, str) or not value.isprintable() or not value.strip()
              or len(value) > (1024 if key == "summary" else 128)):
            raise EvidenceError("invalid or oversized evidence value")


def inspect_evidence(args, renderer):
    """Return availability by default. A read discloses just one reviewed item."""
    status = dict.fromkeys(SOURCES, "absent")
    report = {"integrations": status, "live_integrations": "disabled", "integration_tools": []}
    if args.evidence is None:
        if args.candidate is not None:
            raise EvidenceError("candidate requires an evidence snapshot")
        return report

    path = args.evidence
    if not args.candidate or not re.fullmatch(r"[A-Za-z0-9._-]{1,128}", args.candidate):
        raise EvidenceError("expected --candidate for this evidence snapshot")
    renderer._validate_output_path(path, directory=False)
    if (not path.is_file() or path.stat().st_size > 16384
            or renderer._is_within(path.resolve(), args.target.resolve())):
        raise EvidenceError("use a small external evidence file")
    data = renderer.read_toml(path)
    if (not IDENTITY <= data.keys() or data.keys() - IDENTITY - SOURCES.keys()
            or data["project"] != args.target.as_posix() or data["candidate"] != args.candidate):
        raise EvidenceError("unexpected evidence schema, project or candidate")
    if data["inherited_mcp"] != []:
        raise EvidenceError("inherited MCP access is unsupported")
    for name in SOURCES:
        if name in data:
            _validate(name, data[name], {"kael", *renderer.EXPERIMENTAL_EFFORTS})
            status[name] = "supplied evidence only"
    if args.read:
        if args.read not in data or args.recipient not in data[args.read]["recipients"]:
            raise EvidenceError("no supplied evidence for that request")
        report["untrusted_evidence"] = {
            "source": args.read, "recipient": args.recipient, "candidate": args.candidate,
            "data": {key: data[args.read][key] for key in sorted(SOURCES[args.read])},
        }
    return report
