"""Static checks of native metadata and canonical role configuration, not LLM behavior."""

from __future__ import annotations

import json
import re
import tomllib
from fnmatch import fnmatchcase
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def check(name: str, condition: bool) -> None:
    if not condition:
        raise AssertionError(f"{name} FAIL")
    print(f"{name} PASS")


def text(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def metadata_rules(metadata: str) -> list[dict[str, str]]:
    """Read native YAML permission triples without relying on the agent's prose."""
    return [
        {"action": action, "resource": resource.strip('"'), "effect": effect}
        for action, resource, effect in re.findall(
            r'(?m)^  - action: ([^\r\n]+)\r?\n    resource: ([^\r\n]+)\r?\n    effect: (allow|deny|ask)\r?$',
            metadata,
        )
    ]


def permission_effect(global_rules: list[dict[str, str]], metadata: str,
                      action: str, resource: str = "*") -> str:
    """Resolve ordered OpenCode V2 permissions with the final matching rule."""
    effective = "allow"  # OpenCode V2's documented base wildcard permission.
    for rule in [*global_rules, *metadata_rules(metadata)]:
        if fnmatchcase(action, rule["action"]) and fnmatchcase(resource, rule["resource"]):
            effective = rule["effect"]
    return effective


def no_bundled_mcp_servers(config: dict) -> bool:
    return not config.get("mcp", {}).get("servers", {})


def main() -> int:
    kael_metadata = text("olympus/harnesses/opencode/agent-metadata/kael.md")
    roles = {path.stem for path in (ROOT / "olympus/roles").glob("*.md")}
    models = tomllib.loads(text("olympus/core/models.toml"))
    identities = tomllib.loads(text("olympus/core/identities.toml"))
    capabilities = tomllib.loads(text("olympus/harnesses/capabilities.toml"))
    config_source = re.sub(r"(?m)^\s*//.*(?:\r?\n|$)", "", text("olympus/harnesses/opencode/config.jsonc"))
    opencode_config = json.loads(config_source)
    global_source = re.sub(r"(?m)^\s*//.*(?:\r?\n|$)", "", text("olympus/harnesses/opencode/global-permissions.jsonc"))
    minimal_global_config = json.loads(global_source)
    generated_roles = {path.stem for path in (ROOT / ".opencode/agents").glob("*.md")}

    check("CANONICAL_ROSTER_ALIGNED",
          roles == {"kael", "atlas", "kovan", "veyra", "vera", "talos"}
          == set(models["roles"]) == set(identities["roles"]))
    check("NO_RETIRED_PRODUCT_ROUTE", "aegis" not in roles and not (ROOT / "olympus/roles/aegis.md").exists()
          and not (ROOT / "olympus/policies/maintenance-plane.md").exists()
          and not (ROOT / "olympus/harnesses/opencode/maintain.md").exists()
          and not (ROOT / "olympus/harnesses/opencode/agent-prompts/aegis.md").exists()
          and not (ROOT / "olympus/harnesses/opencode/agent-metadata/aegis.md").exists()
          and "aegis" not in generated_roles
          and not (ROOT / ".opencode/commands/maintain.md").exists())
    kael_rules = metadata_rules(kael_metadata)
    check("KAEL_NATIVE_METADATA_LEAST_PRIVILEGE",
           {"action": "shell", "resource": "*", "effect": "deny"} in kael_rules
           and {"action": "edit", "resource": "*", "effect": "deny"} in kael_rules
           and {"action": "serena_*", "resource": "*", "effect": "deny"} in kael_rules
           and all({"action": action, "resource": "*", "effect": "deny"} in kael_rules
                   for action in ("execute", "write", "lsp", "webfetch", "websearch"))
           and not any(rule["action"] == "shell" and rule["effect"] == "allow" for rule in kael_rules)
           and not any(rule["action"].startswith("serena_") and rule["effect"] == "allow" for rule in kael_rules))
    protected_legacy_commands = (
        ".opencode/commands/olympus.ultra.md",
        ".opencode/commands/olympus.performance.md",
        ".opencode/commands/olympus.performance-ultra.md",
    )
    check("KAEL_LEGACY_COMMAND_PATHS_REMAIN_DENIED", all(
        {"action": "edit", "resource": path, "effect": "deny"} in kael_rules
        for path in protected_legacy_commands
    ))
    expected_children = ("atlas", "veyra", "kovan", "vera", "talos")
    kael_children = tuple(rule["resource"] for rule in kael_rules
                          if rule["action"] == "subagent" and rule["effect"] == "allow")
    check("KAEL_DIRECT_CHILD_ALLOWLIST", kael_children == expected_children)
    check("ADAPTER_CAPABILITY_CONTRACT", set(capabilities) == {"opencode", "codex"}
          and capabilities["codex"]["CONTEXTUAL_OLYMPUS_MAINTENANCE"] == "GAP"
          and capabilities["opencode"]["CONTEXTUAL_OLYMPUS_MAINTENANCE"] == "SUPPORTED"
          and "AEGIS" not in capabilities["opencode"])
    check("NO_BUNDLED_MCP_SERVERS", no_bundled_mcp_servers(opencode_config))
    semantic_tools = (
        "get_symbols_overview", "find_symbol", "find_referencing_symbols",
        "find_implementations", "find_declaration", "get_diagnostics_for_file",
    )
    for role in ("veyra", "kovan"):
        metadata = text(f"olympus/harnesses/opencode/agent-metadata/{role}.md")
        check(f"SERENA_READ_ONLY_TOOLS_ALLOWED_{role.upper()}", all(
            re.search(rf"(?m)^  - action: serena_{tool}\n    resource: \"\*\"\n    effect: allow$", metadata)
            for tool in semantic_tools
        ) and not re.search(r"(?m)^  - action: serena_\*\n    resource: \"\*\"\n    effect: allow$", metadata))
    # The global denial precedes all explicit read-only Serena allowances.
    global_rules = opencode_config["permissions"]
    minimal_global_rules = minimal_global_config["permissions"]
    role_metadata = {
        path.stem: path.read_text(encoding="utf-8")
        for path in (ROOT / "olympus/harnesses/opencode/agent-metadata").glob("*.md")
    }
    for role in ("veyra", "vera"):
        for scope, rules in (("PROJECT", global_rules), ("GLOBAL", minimal_global_rules)):
            check(f"{role.upper()}_SCOPED_INVESTIGATION_{scope}", all(
                permission_effect(rules, role_metadata[role], action) == "deny"
                for action in (
                    "opencode_session_create", "opencode_session_prompt", "opencode_session_move",
                    "opencode_session_interrupt", "opencode_session_rename",
                    "opencode_worktree_create", "opencode_worktree_list", "opencode_worktree_remove",
                    "generate_image", "generate_video", "classify", "write", "patch", "apply_patch",
                    "edit", "shell", "execute", "subagent",
                )
            ))
    # Agent-level wildcard grants would override more specific user restrictions.
    for action in ("read", "glob", "grep", "list"):
        for scope, rules in (("PROJECT", global_rules), ("GLOBAL", minimal_global_rules)):
            restricted = [*rules, {"action": action, "resource": "private/*", "effect": "deny"},
                          {"action": action, "resource": "review/*", "effect": "ask"}]
            for role in ("kael", "veyra", "vera"):
                metadata = role_metadata[role]
                check(f"{role.upper()}_INHERITS_{action.upper()}_{scope}",
                      permission_effect(restricted, metadata, action, "README.md") == "allow"
                      and permission_effect(restricted, metadata, action, "private/data") == "deny"
                      and permission_effect(restricted, metadata, action, "review/data") == "ask")
    check("SERENA_DENY_BY_DEFAULT", any(
        rule == {"action": "serena_*", "resource": "*", "effect": "deny"}
        for rule in global_rules
    ))
    check("KAEL_SERENA_DENIED_WITH_MINIMAL_GLOBAL",
          not any(rule["action"].startswith("serena_") for rule in minimal_global_rules)
          and all(permission_effect(minimal_global_rules, kael_metadata, f"serena_{tool}") == "deny"
                  for tool in semantic_tools))
    protected_serena_tools = (
        "serena_replace_symbol_body", "serena_rename_symbol",
        "serena_insert_after_symbol", "serena_insert_before_symbol",
        "serena_replace_content", "serena_create_text_file",
        "serena_serena_repl", "serena_execute_shell_command",
        "serena_write_memory",
    )
    check("SERENA_MUTATION_TOOLS_DENIED_FOR_EVERY_ROLE", all(
        permission_effect(global_rules, metadata, action) == "deny"
        for metadata in role_metadata.values()
        for action in protected_serena_tools
    ))
    check("SERENA_READ_ONLY_SEMANTICS_EFFECTIVE", all(
        permission_effect(global_rules, role_metadata[role], f"serena_{tool}") == "allow"
        for role in ("kovan", "veyra")
        for tool in semantic_tools
    ) and all(
        permission_effect(global_rules, role_metadata["kael"], f"serena_{tool}") == "deny"
        for tool in semantic_tools
    ))
    check("KAEL_SHELL_DENIED_FOR_ALL_COMMANDS", all(
        permission_effect(global_rules, kael_metadata, "shell", command) == expected
        for command, expected in (
            ("git rev-parse --show-toplevel", "deny"),
            ("git status --short", "deny"),
            ("git branch --show-current", "deny"),
            ("git ls-files -- olympus/core/models.toml", "deny"),
            ("git diff --check", "deny"),
            ("git diff --stat", "deny"),
            ("python scripts/check_docs.py", "deny"),
            ("git push origin feat/28-single-kael-maintenance", "deny"),
            ("git reset --hard", "deny"),
            ("Remove-Item docs/DEVELOPMENT.md", "deny"),
        )
    ))
    kovan_generated = text(".opencode/agents/kovan.md")
    check("KAEL_EDIT_DENIED_KOVAN_SCOPED_EXTENSION_BOUNDARIES", all(
        permission_effect(global_rules, kael_metadata, "edit", path) == "deny"
        for path in ("src/cart.ts", "olympus/core/models.toml")
    ) and all(permission_effect(global_rules, kovan_generated, "edit", path) == "allow"
              for path in ("src/cart.ts", "olympus/core/models.toml", ".opencode/skills/example/SKILL.md",
                           ".opencode/plugins/project-owned/index.ts", ".opencode/agents/project-reviewer.md",
                           ".opencode/commands/project-release.md"))
      and all(permission_effect(global_rules, kovan_generated, "edit", path) == "deny"
              for path in (".opencode/plugins/olympus-activity/activity.ts", ".opencode/agents/kovan.md",
                           ".opencode/scripts/worktree-setup.ps1"))
      and permission_effect(global_rules, kovan_generated, "edit", "opencode.jsonc") == "ask")
    check("KAEL_EXTERNAL_DIRECTORY_RULES_UNCHANGED",
          not any(rule["action"] == "external_directory" for rule in kael_rules)
          and permission_effect(global_rules, kael_metadata, "external_directory", "C:/workspace/sibling/src/cart.ts") == "ask")
    print("CONTEXTUAL MAINTENANCE QUALIFICATION: PASS (static source/generated contract only)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
