"""Load and apply bundled declarative OpenCode permission extensions."""

from __future__ import annotations

import json
import re
import stat
import tomllib
from pathlib import Path


_ID = re.compile(r"[a-z][a-z0-9_-]{0,63}\Z")
_ACTION = re.compile(r"[A-Za-z0-9_.-]+\Z")
_EXTENSIONS = Path("olympus/harnesses/opencode/extensions")


class ExtensionError(ValueError):
    """An extension declaration is missing, unsupported, or conflicts with its target."""


def _definition(source: Path, extension_id: str, roles: set[str]) -> dict[str, tuple[str, ...]]:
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
    if (not isinstance(value, dict) or set(value) != {"schema_version", "id", "denials"}
            or type(value["schema_version"]) is not int or value["schema_version"] != 1
            or value["id"] != extension_id or not isinstance(value["denials"], dict)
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


def denial_rules(source: Path, enabled: list[str], roles: set[str]) -> dict[str, tuple[str, ...]]:
    if (not isinstance(enabled, list)
            or any(not isinstance(item, str) or _ID.fullmatch(item) is None for item in enabled)
            or len(set(enabled)) != len(enabled)):
        raise ExtensionError("Global extensions must be an array of unique extension IDs.")
    combined: dict[str, list[str]] = {}
    owners: dict[tuple[str, str], str] = {}
    for extension_id in enabled:
        for role, actions in _definition(source, extension_id, roles).items():
            for action in actions:
                key = (role, action)
                if key in owners:
                    raise ExtensionError(
                        f"Extensions '{owners[key]}' and '{extension_id}' both deny "
                        f"{role} action '{action}'."
                    )
                owners[key] = extension_id
                combined.setdefault(role, []).append(action)
    return {role: tuple(actions) for role, actions in combined.items()}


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
