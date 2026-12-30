"""Load and apply bundled declarative OpenCode extensions."""

from __future__ import annotations

import json
import re
import stat
import tomllib
from dataclasses import dataclass
from pathlib import Path


_ID = re.compile(r"[a-z][a-z0-9_-]{0,63}\Z")
_ACTION = re.compile(r"[A-Za-z0-9_.-]+\Z")
_EXTENSIONS = Path("olympus/harnesses/opencode/extensions")


class ExtensionError(ValueError):
    """An extension declaration is missing, unsupported, or conflicts with its target."""


@dataclass(frozen=True)
class _TurnRule:
    parent: str
    child: str
    flag: str


def _definition(source: Path, extension_id: str, roles: set[str]) -> dict[str, tuple[str, ...]] | _TurnRule:
    if not isinstance(extension_id, str) or _ID.fullmatch(extension_id) is None:
        raise ExtensionError(f"Invalid Olympus extension ID: {extension_id!r}.")
    directory = source / _EXTENSIONS
    try:
        directory_mode = directory.lstat().st_mode
    except OSError as error:
        raise ExtensionError(f"Cannot read Olympus extension '{extension_id}': {error}") from error
    if not stat.S_ISDIR(directory_mode):
        raise ExtensionError("The Olympus extension declaration directory is not a plain directory.")
    path = directory / f"{extension_id}.toml"
    try:
        metadata = path.lstat()
        if not stat.S_ISREG(metadata.st_mode):
            raise ExtensionError(f"Olympus extension '{extension_id}' is not a plain file.")
        with path.open("rb") as stream:
            value = tomllib.load(stream)
    except ExtensionError:
        raise
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise ExtensionError(f"Cannot read Olympus extension '{extension_id}': {error}") from error
    if (not isinstance(value, dict) or set(value) not in (
            {"schema_version", "id", "denials"}, {"schema_version", "id", "workflow_free"})
            or type(value["schema_version"]) is not int or value["schema_version"] != 1
            or value["id"] != extension_id):
        raise ExtensionError(f"Olympus extension '{extension_id}' has an unsupported declaration.")
    if "workflow_free" in value:
        rule = value["workflow_free"]
        if (not isinstance(rule, dict) or set(rule) != {"parent", "child", "flag"}
                or any(not isinstance(item, str) for item in rule.values())
                or rule["parent"] not in roles or rule["child"] not in roles
                or rule["parent"] == rule["child"]
                or not re.fullmatch(r"[a-z][a-z0-9_]{0,54}_required", rule["flag"])):
            raise ExtensionError(f"Olympus extension '{extension_id}' has an invalid turn rule.")
        return _TurnRule(**rule)
    if (not isinstance(value["denials"], dict)
            or not value["denials"]):
        raise ExtensionError(f"Olympus extension '{extension_id}' has an unsupported declaration.")
    denials: dict[str, tuple[str, ...]] = {}
    for role, actions in value["denials"].items():
        if role not in roles or not isinstance(actions, list) or not actions:
            raise ExtensionError(f"Olympus extension '{extension_id}' has an invalid role contribution.")
        if (any(not isinstance(action, str) or _ACTION.fullmatch(action) is None for action in actions)
                or len(set(actions)) != len(actions)):
            raise ExtensionError(
                f"Olympus extension '{extension_id}' must contribute unique exact action names."
            )
        denials[role] = tuple(actions)
    return denials


def _rules(source: Path, enabled: list[str], roles: set[str]):
    if (not isinstance(enabled, list)
            or any(not isinstance(item, str) or _ID.fullmatch(item) is None for item in enabled)
            or len(set(enabled)) != len(enabled)):
        raise ExtensionError("Global extensions must be an array of unique extension IDs.")
    combined: dict[str, list[str]] = {}
    owners: dict[tuple[str, str], str] = {}
    turns: dict[_TurnRule, str] = {}
    for extension_id in enabled:
        definition = _definition(source, extension_id, roles)
        if isinstance(definition, _TurnRule):
            if definition in turns:
                raise ExtensionError(
                    f"Extensions '{turns[definition]}' and '{extension_id}' both set '{definition.flag}'."
                )
            turns[definition] = extension_id
            continue
        for role, actions in definition.items():
            for action in actions:
                key = (role, action)
                if key in owners:
                    raise ExtensionError(
                        f"Extensions '{owners[key]}' and '{extension_id}' both deny "
                        f"{role} action '{action}'."
                    )
                owners[key] = extension_id
                combined.setdefault(role, []).append(action)
    return {role: tuple(actions) for role, actions in combined.items()}, tuple(turns)


def denial_rules(source: Path, enabled: list[str], roles: set[str]) -> dict[str, tuple[str, ...]]:
    return _rules(source, enabled, roles)[0]


def child_prompt(parent: dict, child: dict, text: str, *, workflow_required: bool | None = None) -> dict:
    """Build a fresh plain-text OpenCode prompt for an existing child session.

    Pass session records from the host and a trusted per-assignment decision.
    Commands and prompts with other metadata should use their normal path.
    """
    from . import package_resources, user_config

    body = {"text": text}
    if workflow_required is not False or not isinstance(text, str) or not text.strip():
        return body
    if (not isinstance(parent, dict) or not isinstance(child, dict)
            or any(not isinstance(s.get("id"), str) or not s["id"].strip() for s in (parent, child))
            or child["id"] == parent["id"] or child.get("parentID") != parent["id"]):
        return body
    source = package_resources.source_root()
    enabled = user_config.read_config(source).get("extensions", [])
    if not enabled:
        return body
    roles = {row["role"] for row in user_config._canonical_rows(source)}
    _, rules = _rules(source, enabled, roles)
    flags = {rule.flag: False for rule in rules
             if (rule.parent, rule.child) == (parent.get("agent"), child.get("agent"))}
    return {**body, "metadata": flags} if flags else body


def affected_roles(source: Path, enabled: list[str], roles: set[str]) -> tuple[str, ...]:
    return tuple(sorted(denial_rules(source, enabled, roles)))


def _yaml_scalar(value: str) -> str:
    value = value.strip()
    if value.startswith('"'):
        try:
            parsed = json.loads(value)
        except ValueError as error:
            raise ExtensionError("Managed OpenCode agent has an invalid quoted action rule.") from error
        if not isinstance(parsed, str):
            raise ExtensionError("Managed OpenCode agent has an invalid action rule.")
        return parsed
    if value.startswith("'") and value.endswith("'"):
        return value[1:-1].replace("''", "'")
    return value


def _matches(pattern: str, action: str) -> bool:
    expression = re.escape(pattern).replace(r"\*", ".*").replace(r"\?", ".")
    return re.fullmatch(expression, action) is not None


def _permission_rules(header: str) -> list[tuple[str, str | None]]:
    rules: list[tuple[str, str | None]] = []
    action: str | None = None
    effect: str | None = None
    for line in header.splitlines():
        match = re.match(r"^  - action:\s*(.*?)\s*$", line)
        if match:
            if action is not None:
                rules.append((action, effect))
            action, effect = _yaml_scalar(match.group(1)), None
        elif action is not None:
            match = re.match(r"^    effect:\s*(.*?)\s*$", line)
            if match:
                effect = _yaml_scalar(match.group(1))
    if action is not None:
        rules.append((action, effect))
    return rules


def apply_denials(source: Path, expected: dict[str, bytes], enabled: list[str], roles: set[str]) -> None:
    contributions = denial_rules(source, enabled, roles)
    for role, actions in contributions.items():
        relative = f"agents/{role}.md"
        raw = expected.get(relative)
        if raw is None:
            raise ExtensionError(f"The OpenCode renderer does not manage extension target {role}.")
        try:
            text = raw.decode("utf-8")
        except UnicodeError as error:
            raise ExtensionError(f"Managed OpenCode agent {role} is not UTF-8 text.") from error
        opening = re.match(r"\A---[ \t]*\r?\n", text)
        closing = re.search(r"(?m)^---[ \t]*\r?$", text[opening.end():]) if opening else None
        if opening is None or closing is None:
            raise ExtensionError(f"Managed OpenCode agent {role} has invalid YAML frontmatter.")
        header_end = opening.end() + closing.start()
        header = text[opening.end():header_end]
        if re.search(r"(?m)^permissions:\s*$", header) is None:
            raise ExtensionError(f"Managed OpenCode agent {role} has no supported permissions list.")
        rules = _permission_rules(header)
        additions = []
        for action in actions:
            matches = [(pattern, effect) for pattern, effect in rules if _matches(pattern, action)]
            if matches:
                if any(effect != "deny" for _, effect in matches):
                    raise ExtensionError(
                        f"Extension denial for {role} action '{action}' conflicts with an existing permission rule."
                    )
                continue
            additions.append(action)
        newline = "\r\n" if "\r\n" in text else "\n"
        rendered = "".join(
            f"  - action: {json.dumps(action)}{newline}"
            f'    resource: "*"{newline}'
            f"    effect: deny{newline}"
            for action in additions
        )
        expected[relative] = (text[:header_end] + rendered + text[header_end:]).encode("utf-8")


if __name__ == "__main__":
    # Both Windows installers pass the same snapshot they parsed, not a second file read.
    import base64
    import sys

    source = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(source))
    from olympus import user_config

    mode, path = sys.argv[1:]
    raw = base64.b64decode(sys.stdin.buffer.read().strip(), validate=True)
    config = user_config._decode_config(source, "global", Path(path), raw)
    if mode == "render":
        outputs = user_config._global_preference_outputs(source, config)
        print(json.dumps({name: data.decode("utf-8") for name, data in outputs.items()
                          if name.startswith("agents/")}))
    elif mode != "validate":
        raise SystemExit("Expected render or validate.")
