"""Read a single native OpenCode agent listing. No client, plugin or model startup."""

import json
import re
import sys

from ... import readiness


# Protocol shapes observed in the offline Windows V2 fixture. Not a support matrix.
OBSERVED_VERSIONS = {"2.6.4"}
MAX_BYTES = 4 * 1024 * 1024


def _unique(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("ambiguous field")
    return fields


def read_agents(stream):
    raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("oversized inventory")
    rows = json.loads(raw, object_pairs_hook=_unique)
    if not isinstance(rows, list) or any(
        not isinstance(row, dict) or not isinstance(row.get("id"), str) for row in rows
    ):
        raise ValueError("invalid agent listing")
    return rows


def discover(rows, role):
    """A permission row naming a child is never evidence of its registration."""
    matches = [row for row in rows if row["id"].casefold() == role]
    if not matches:
        return None, "role_missing"
    if len(matches) != 1 or matches[0]["id"] != role:
        return None, "role_ambiguous"
    row = matches[0]
    model = row.get("model")
    if not isinstance(model, dict) or not all(
        isinstance(model.get(key), str) and re.fullmatch(r"[\w./:+-]{1,128}", model[key])
        for key in ("providerID", "id", "variant")
    ):
        return None, "model_unverified"
    if row.get("mode") not in ("primary", "subagent", "all"):
        return None, "mode_unverified"
    return row, None


def assess(rows, version, role, effect, recipient=None):
    """Return only evidence about this operation. Never interpret a wildcard as tool discovery."""
    if ((effect == "delegate" and (role != "kael" or not recipient or recipient == "kael"))
            or (effect in ("write", "shell") and role != "kovan")
            or (effect == "test" and role not in ("kovan", "nox"))):
        return "role_denied"
    if "nox" in (role, recipient):
        return "nox_unqualified"
    actor, issue = discover(rows, role)
    if issue:
        return issue
    if effect == "delegate":
        child, issue = discover(rows, recipient)
        if issue:
            return issue
        if actor["mode"] not in ("primary", "all") or child["mode"] not in ("subagent", "all"):
            return "mode_unverified"
    if version not in OBSERVED_VERSIONS:
        return "unknown_version"
    if effect == "discover":
        return "role_discovered"
    rules = actor.get("permissions")
    if not isinstance(rules, list) or any(not isinstance(item, dict) for item in rules):
        return "permissions_unknown"
    action = {"delegate": "subagent", "write": "edit"}.get(effect, effect)
    resource = recipient if effect == "delegate" else "*"
    # Do not reimplement the host's path or glob matcher. A concrete tool
    # and target rule can explain a restriction, but never grant access.
    relevant = [r for r in rules if r.get("action") == action and r.get("resource") in ("*", resource)]
    if not relevant:
        return "permissions_unknown"
    rule = relevant[-1]
    if rule.get("effect") == "deny":
        return "native_deny"
    if rule.get("effect") == "ask":
        return "native_consent_required"
    if rule.get("effect") != "allow" or rule.get("resource") != resource:
        return "permissions_unknown"
    return "configured_only"


_REFRESH = "Check the selected profile and inspect a fresh listing from the same client."
_NATIVE = "Check the exact operation and its native permissions in the active session."
_FINDINGS = {
    "role_discovered": ("READY", "The requested role has one entry in this listing.",
                        "Check the requested effect separately before dispatch."),
    "configured_only": ("LIMITED", "Only the configured rule is visible.", _NATIVE),
    "role_missing": ("BLOCKED", "The required role is missing.", _REFRESH),
    "role_ambiguous": ("BLOCKED", "The role has conflicting identities.", _REFRESH),
    "role_denied": ("BLOCKED", "This operation lies outside the role.", "Keep this operation stopped."),
    "nox_unqualified": ("BLOCKED", "Nox has no qualified test-only route.", "Keep optional QA disabled."),
    "native_deny": ("BLOCKED", "The listing denies this route.", "Stop without retry or fallback."),
    "native_consent_required": ("BLOCKED", "The listing requires native consent.", _NATIVE),
    "invalid_inventory": ("UNVERIFIED", "The agent listing is missing or malformed.", _REFRESH),
    "model_unverified": ("UNVERIFIED", "Model or effort metadata is incomplete.", _REFRESH),
    "mode_unverified": ("UNVERIFIED", "Agent mode does not confirm this route.", _REFRESH),
    "permissions_unknown": ("UNVERIFIED", "No exact rule establishes this operation.", _NATIVE),
    "unknown_version": ("UNVERIFIED", "The listing format is unverified for this version.",
                        "Check the client version and qualify its listing before relying on it."),
}


def run(args):
    version = re.fullmatch(r"(?:opencode )?v?(\d{1,5}\.\d{1,5}\.\d{1,5})", (args.client_version or "").strip())
    version = version[1] if version else None
    model = {}
    try:
        if sys.stdin.isatty():
            raise ValueError("missing agent listing")
        rows = read_agents(getattr(sys.stdin, "buffer", sys.stdin))
        code = assess(rows, version, args.role, args.effect, args.to)
        actor, _ = discover(rows, args.role)
        if actor:
            model = actor["model"]
    except (OSError, ValueError, RecursionError):
        code = "invalid_inventory"
    state, reason, recovery = _FINDINGS[code]
    info = readiness.describe(
        "opencode", "agent_inventory", args.role, args.effect, state, reason, recovery,
        version=version, evidence="supplied listing", scope="single snapshot, freshness unknown",
        target=args.to, model=f'{model["providerID"]}/{model["id"]}' if model else None,
        effort=model.get("variant"))
    info["code"] = code
    if args.json:
        print(json.dumps(info, sort_keys=True))
    else:
        readiness.show(info)
    return int(state != "READY")
