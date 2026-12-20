"""Automatic Kael guidance. Only the delimited bytes belong to Olympus."""

import os
from pathlib import Path
import tomllib

from . import skill
from .diagnostics import read_local


PROJECT = "olympus-codex-default-project-v1"
GLOBAL = "olympus-codex-default-global-v1"
GUIDE = "AGENTS.md"
MARKER = b"<!-- olympus:kael:"
BEGIN = MARKER + b"begin -->\n"
END = MARKER + b"end -->\n"


def validate_home(root, source, renderer):
    """Only the existing, explicitly selected Codex home can receive global files."""
    home = Path.home()
    if (os.environ.get("CODEX_HOME") == "" or root != Path(os.environ.get("CODEX_HOME") or home / ".codex")
            or not root.is_absolute() or ".." in root.parts or root.parent == root
            or renderer._is_within(home, root) or renderer._paths_overlap(root, source)
            or any(part.casefold() in {".opencode", ".git", ".agents"} for part in root.parts)):
        raise skill.Conflict("unsafe Codex home")
    renderer._validate_output_path(root, directory=True)
    if (not root.is_dir() or os.path.lexists(root / ".git")
            or (root.name.casefold() == ".codex" and os.path.lexists(root.parent / ".git"))):
        raise skill.Conflict("use an existing Codex home outside project configuration")


def split(raw, state):
    """Return the exact prefix, owned block and suffix. Never adopt existing markers."""
    text = raw or b""
    if not state:
        if MARKER in text:
            raise skill.Conflict("unowned Kael marker")
        return text, None, b""
    start = BEGIN if state["guide_created"] else b"\n\n" + BEGIN
    prefix, first, rest = text.partition(start)
    body, last, suffix = rest.partition(END)
    if not first or not last or text.count(MARKER) != 2:
        raise skill.Conflict("missing, modified or duplicate Kael block")
    return prefix, first + body + last, suffix


def block(content, created):
    return (b"" if created else b"\n\n") + BEGIN + content.rstrip(b"\n") + b"\n" + END


def check_other_scope(root, global_scope, state, lock):
    """Do not read other profiles. Detect a managed entrypoint in the other layer."""
    other = Path.cwd() if global_scope else Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    if root != other and any(os.path.lexists(other / name) for name in (state, lock)):
        raise skill.Conflict("another Olympus Codex profile overlaps this project; choose one scope")


def check(root, renderer, managed, limit, guide, global_scope):
    """Check the chosen discovery layer without changing user configuration."""
    if os.path.lexists(root / "AGENTS.override.md"):
        raise skill.Conflict("AGENTS.override.md shadows default Kael")
    try:
        guide.decode("utf-8")
    except UnicodeDecodeError:
        raise skill.Conflict("AGENTS.md must be UTF-8") from None
    if b"\0" in guide or guide.count(MARKER) != 2 or len(guide) > min(limit, renderer.SKILL_BYTE_LIMIT):
        raise skill.Conflict("invalid or oversized combined instructions")
    if global_scope:
        config = tomllib.loads((read_local(root, "config.toml", renderer) or b"").decode("utf-8"))
        agents = config.get("agents", {})
        features = config.get("features", {})
        budget = config.get("project_doc_max_bytes", limit)
        limits = ("max_depth", "max_threads", "max_concurrent_threads_per_session")
        if (not isinstance(agents, dict) or agents.get("enabled", True) is not True
                or not isinstance(features, dict) or features.get("multi_agent", True) is not True
                or any(type(agents[k]) is not int or agents[k] < 1 for k in limits if k in agents)
                or any(k.casefold() in {*renderer.EXPERIMENTAL_EFFORTS, "kael"} for k in agents)
                or type(budget) is not int or len(guide) > budget):
            raise skill.Conflict("check global agent settings and instruction budget")
        skill.check_agents(root, renderer, managed, directory="agents")
    else:
        if not (root / GUIDE).exists() and os.path.lexists(root / "CODEX.md"):
            raise skill.Conflict("default Kael could hide an existing fallback guide")
        skill.check(root, renderer, managed, False, limit, guide)


def direct_project(root, renderer):
    """A global profile never stores project data or uses its home as a Direct root."""
    project = Path.cwd()
    renderer._validate_output_path(project, directory=True)
    if renderer._is_within(project, root):
        raise skill.Conflict("run global Direct diagnostics outside the Codex home")
    if not renderer._is_within(root, project):
        skill.check_agents(project, renderer, ())
        skill.check_config(project, renderer, renderer.SKILL_BYTE_LIMIT, 0)
    return project
