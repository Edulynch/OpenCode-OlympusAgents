"""Local file evidence only. Never import or start a project's EvoSpec runtime."""

from hashlib import sha256
import json
import os
from pathlib import Path
import re
import tomllib


def _unique(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate field")
    return fields


def read_local(root, name, renderer):
    """Read a bounded project file without following redirects or hard links."""
    path = root / name
    renderer._validate_output_path(path, directory=False, boundary=root)
    if not path.exists():
        return None
    if path.stat().st_size > 1024 * 1024:
        raise ValueError("oversized file")
    return path.read_bytes()


def _direct(root, renderer, observations):
    manifest = read_local(root, ".evospec/codex-resources.json", renderer)
    skill = read_local(root, ".agents/skills/evospec/SKILL.md", renderer)
    if manifest is None:
        return ("unmanaged" if skill is not None else "absent"), "unknown"
    record = json.loads(manifest.decode("utf-8"), object_pairs_hook=_unique)
    if not isinstance(record, dict) or record.get("integration") != "codex" or type(record.get("schema")) is not int:
        raise ValueError("invalid registration")

    def digest(key):
        value = record.get(key)
        return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)

    common = {"schema", "integration", "skill_sha256"}
    if (record["schema"] == 1 and set(record) == common | {"created_config", "block_sha256"}
            and type(record["created_config"]) is bool and digest("skill_sha256") and digest("block_sha256")):
        return "other_transport", "unknown"
    if (record["schema"] != 2 or record.get("transport") != "direct"
            or set(record) != common | {"transport", "binding_sha256"}
            or not digest("skill_sha256") or not digest("binding_sha256")):
        raise ValueError("invalid Direct manifest")
    if not skill or sha256(skill).hexdigest() != record["skill_sha256"]:
        return "drifted", "unknown"
    if "python" not in observations:
        return "files_match", "unknown"
    # Mirror EvoSpec schema 2 using supplied canonical paths as data only.
    info = root.lstat()
    paths = (root.resolve(strict=True), observations["python"], observations["package"])
    key = json.dumps([info.st_dev, info.st_ino, *(os.path.normcase(path) for path in paths)])
    match = sha256(key.encode()).hexdigest() == record["binding_sha256"]
    return "files_match", "matches_supplied_paths" if match else "stale"


def host_observations(host):
    """Accept optional offline observations without granting any capabilities."""
    data = host.pop("direct", {})
    paths = ("python", "package")
    if (not isinstance(data, dict) or set(data) - {*paths, "skill_discovered", "shell_enabled", "executed"}
            or ("python" in data) != ("package" in data)
            or any(type(value) is not bool for key, value in data.items() if key not in paths)
            or any(not isinstance(data[key], str) or not Path(data[key]).is_absolute()
                   or ".." in Path(data[key]).parts or not data[key].isprintable() for key in paths if key in data)):
        raise ValueError("invalid Direct observations")
    return data


def diagnose(root, renderer, observations, snapshot, kovan):
    try:
        files, binding = _direct(root, renderer, observations)
    except (OSError, RuntimeError, ValueError, renderer.RenderError):
        files, binding = "unverified", "unknown"

    def reported(key):
        if key not in observations:
            return "unknown"
        return "reported_yes" if observations[key] else "reported_no"

    shell = "unknown"
    if kovan:
        try:
            config = tomllib.loads(kovan.decode("utf-8"))
            if config.get("features", {}).get("shell_tool") is False:
                shell = "disabled"
        except (AttributeError, ValueError, RecursionError):
            pass
    return {
        "snapshot": snapshot,
        "installation": files, "runtime_binding": binding,
        "skill_discovery": reported("skill_discovered"), "effective_shell": reported("shell_enabled"),
        "execution": reported("executed"), "kovan_configured_shell": shell,
    }
