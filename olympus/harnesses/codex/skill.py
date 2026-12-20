"""Opt-in, project-local Kael skill. Existing instructions never become managed files."""

import os
from pathlib import Path
import re
import tomllib

from .diagnostics import read_local


GUIDE = ".agents/skills/kael/SKILL.md"
POLICY = ".agents/skills/kael/agents/openai.yaml"
DIRS = (".agents", ".agents/skills", ".agents/skills/kael", ".agents/skills/kael/agents")
FORMAT = "olympus-codex-skill-v1"
HEADER = """---
name: kael
description: "Explicitly request Kael coordination with the experimental Olympus team in this project."
---

Use this skill only when explicitly requested at the project root. Keep the project's instructions
and host restrictions in force. Stop on conflicts. This skill grants no execution permission.

"""


def render(desired):
    guide = desired.pop("AGENTS.md")
    desired[GUIDE] = HEADER.encode() + guide
    desired[POLICY] = b"policy:\n  allow_implicit_invocation: false\n"


class Conflict(ValueError):
    """Safe, fixed diagnostics only. Do not expose project contents or paths."""


def _read(root, path, renderer):
    return read_local(root, path, renderer) or b""


def check_config(root, renderer, limit, size):
    data = tomllib.loads(_read(root, root / ".codex/config.toml", renderer).decode("utf-8"))
    # Only settings whose impact on discovery can be bounded offline.
    allowed = {"model", "model_reasoning_effort", "personality", "project_doc_max_bytes",
               "sandbox_mode", "approval_policy", "agents"}
    agents = data.get("agents", {})
    if (data.keys() - allowed or not isinstance(agents, dict)
            or agents.keys() - {"enabled", "max_depth", "max_threads", "max_concurrent_threads_per_session"}
            or agents.get("enabled", True) is not True
            or any(type(v) is not int or v < 1 for k, v in agents.items() if k != "enabled")
            or data.get("sandbox_mode", "read-only") not in ("read-only", "workspace-write")
            or data.get("approval_policy", "on-request") not in ("on-request", "untrusted", "on-failure")
            or any(not isinstance(data[k], str) or not data[k].strip()
                   for k in ("model", "model_reasoning_effort", "personality") if k in data)):
        raise Conflict("ambiguous configuration")
    budget = data.get("project_doc_max_bytes", limit)
    if type(budget) is not int or size > min(budget, limit):
        raise Conflict("Kael exceeds the project instruction budget")
    for name in ("AGENTS.override.md", "AGENTS.md", "CODEX.md"):
        raw = _read(root, root / name, renderer)
        if len(raw) > min(budget, limit):
            raise Conflict("project guide may be truncated")


def check_agents(root, renderer, managed, *, directory=".codex/agents"):
    agents = root / directory
    renderer._validate_output_path(agents, directory=True, boundary=root)
    reserved = {*renderer.EXPERIMENTAL_EFFORTS, "kael"}
    if agents.exists():
        for count, path in enumerate(agents.iterdir(), 1):
            if count > 4096:
                raise Conflict("cannot bound agent discovery")
            if path.suffix.casefold() != ".toml" or path.relative_to(root).as_posix() in managed:
                continue
            data = tomllib.loads(_read(root, path, renderer).decode("utf-8"))
            name = data.get("name")
            if (not isinstance(name, str) or not name.strip() or path.stem.casefold() in reserved
                    or name.strip().casefold() in reserved):
                raise Conflict("agent collision")


def _skills(root, renderer, installed):
    directory = root / ".agents/skills"
    renderer._validate_output_path(directory, directory=True, boundary=root)
    if not installed and os.path.lexists(directory / "kael"):
        raise Conflict("unowned skill directory")
    if not directory.exists():
        return
    # Check sibling skills by declared name as well as path. Reject opaque
    # metadata instead of silently choosing one of two possible Kael skills.
    pending = [directory]
    visited = 0
    while pending:
        for path in pending.pop().iterdir():
            visited += 1
            if visited > 4096:
                raise Conflict("cannot bound skill discovery")
            if path.parent == directory and path.name.casefold() == "kael" and path.name != "kael":
                raise Conflict("skill path collision")
            if renderer._is_link(path.lstat()):
                raise Conflict("redirected skill")
            if path.is_dir():
                pending.append(path)
            elif path.name.casefold() == "skill.md" and path.relative_to(root).as_posix() != GUIDE:
                raw = _read(root, path, renderer).decode("utf-8-sig")
                parts = raw.splitlines()
                if not parts or parts[0].strip() != "---" or "---" not in parts[1:]:
                    raise Conflict("unknown skill metadata")
                header = parts[1:parts.index("---", 1)]
                names = [line for line in header if re.match(r"""^["']?name["']?\s*:""", line)]
                if len(names) != 1 or any(line.startswith(("<<", "?", "'", '"')) for line in header):
                    raise Conflict("ambiguous skill metadata")
                match = re.fullmatch(r"""name\s*:\s*(["']?)([a-zA-Z0-9_-]+)\1\s*""", names[0])
                if not match or match[2].casefold() == "kael":
                    raise Conflict("skill name collision")


def check(root, renderer, managed, installed, limit, guide):
    check_config(root, renderer, limit, len(guide))
    check_agents(root, renderer, managed)
    _skills(root, renderer, installed)
