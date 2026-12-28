"""Portable, offline Olympus queries and explicit configuration previews/edits."""

from __future__ import annotations

import argparse
import datetime as dt
import http.client
import importlib
import importlib.util
import json
import os
import re
import sys
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .project_version import ProjectVersionError, read_project_version


class CLIError(Exception):
    def __init__(self, message: str, code: int = 1):
        super().__init__(message)
        self.code = code


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise CLIError(f"{message}. See olympus --help.", 2)


_ROLE_NAMES = ("kael", "veyra", "atlas", "kovan", "vera", "talos")
_LATEST_RELEASE_URL = "https://api.github.com/repos/Edulynch/OpenCode-OlympusAgents/releases/latest"
_RELEASE_VERSION = re.compile(r"v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\Z")
_MAX_RELEASE_VERSION_LENGTH = 128
_LATEST_RELEASE_MAX_BYTES = 1024 * 1024
_LATEST_RELEASE_TIMEOUT = 3


class RootParser(Parser):
    def format_usage(self) -> str:
        return "usage: olympus [options] [command] [args]\n"

    def format_help(self) -> str:
        return "Olympus global CLI  |  " + self.format_usage() + """
  olympus             Open the isolated OpenCode profile
  olympus ui          Open Studio in your browser (alias: studio)
  olympus profiles    list, restore, --saved NAME, lite, plus, pro, premium, ultra

  agents              list, set-model
  <role>              set-model, set-effort, reset-model, reset-effort
                      kael, atlas, kovan, veyra, vera, talos
  models              list, set-family
  model refresh       Refresh the model catalog
  config              list, check, apply, recover, reset, set-max-parallel,
                      enable-extension, disable-extension

  install, uninstall  Manage global OpenCode resources
  version, update     Show version or check updates (update --execute to apply)
  doctor, status      Diagnose installation or show metadata
  opencode assess     Inspect an agent listing offline
  completion          powershell, bash
  codex               Experimental commands

Options: --check (verify profile), --version [--json], --source CHECKOUT, --verbose
Help: olympus help [command]  |  olympus <command> --help  |  -h
"""


def _command_help(root: Parser, path: list[str]) -> str:
    current = root
    for name in path:
        commands = next((a.choices for a in current._actions
                         if isinstance(a, argparse._SubParsersAction)), {})
        if name not in commands:
            current.error(f"unknown command {name!r}")
        current = commands[name]
    return current.format_help()


def _set_help(parser: argparse.ArgumentParser, description: str, example: str) -> None:
    parser.description = description
    parser.epilog = f"Example: {example}"


def _add_reset_options(command: argparse.ArgumentParser) -> None:
    command.add_argument("--scope", choices=("global",), help="required explicit global scope")
    command.add_argument("--harness", choices=("opencode",), default="opencode",
                         help="supported harness (default: opencode)")


def parser() -> Parser:
    from .profiles import PRESETS

    root = RootParser(
        prog="olympus",
        allow_abbrev=False,
    )
    root.add_argument("--source", type=Path, metavar="CHECKOUT",
                      help="use an absolute trusted source checkout (before command)")
    root.add_argument("--check", action="store_true", help="verify the isolated OpenCode profile")
    root.add_argument("--version", action="store_true", help="show the source release version")
    root.add_argument("--json", action="store_true", help="emit version data as JSON (with --version)")
    root.add_argument("--verbose", action="store_true", help="show technical response details")
    commands = root.add_subparsers(dest="command", parser_class=Parser)
    opencode = commands.add_parser("opencode", allow_abbrev=False, help="Inspect OpenCode")
    _set_help(opencode, "Inspect an agent listing offline.", "olympus opencode assess --help")
    actions = opencode.add_subparsers(dest="action", required=True, parser_class=Parser)
    assess = actions.add_parser("assess", allow_abbrev=False, help="Inspect a listing from standard input")
    _set_help(assess, "Inspect a fresh OpenCode agent listing from standard input. Never starts a client.",
              'opencode debug agents --standalone | olympus opencode assess --client-version "$(opencode --version)"')
    assess.add_argument("--client-version", help="version from the same OpenCode executable")
    assess.add_argument("--role", choices=(*_ROLE_NAMES, "nox"), default="kael")
    assess.add_argument("--effect", choices=("discover", "read", "delegate", "write", "shell", "test"),
                        default="discover")
    assess.add_argument("--to", choices=(*_ROLE_NAMES, "nox"), help="required for delegation")
    assess.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    codex = commands.add_parser("codex", allow_abbrev=False, help="Experimental Codex CLI")
    _set_help(codex, "Start native sessions with codex. Manage offline Kael instructions here, "
              "assess native scope offline, or use work for isolated patch proposals. Only work --run starts a turn.",
              'olympus codex work --target . --file src/math.py --task "Fix rounding"')
    codex.add_argument("action", choices=("install", "update", "rollback", "uninstall", "doctor", "profiles",
                                          "integrations", "assess", "work", "login", "logout"))
    codex.add_argument("--target", type=Path, help="project path (defaults to current project root for Kael)")
    entry = codex.add_mutually_exclusive_group()
    entry.add_argument("--kael-skill", action="store_true", help="install Kael as an explicit project skill")
    entry.add_argument("--default", dest="kael_default", action="store_true",
                       help="install automatic Kael guidance in a reversible AGENTS.md block")
    codex.add_argument("--global", dest="global_scope", action="store_true",
                       help="manage default Kael in CODEX_HOME instead of a project")
    codex.add_argument("--task", help="work request in your language")
    codex.add_argument("--file", action="append", default=[], help="allow a proposal for this relative text file")
    codex.add_argument("--context", action="append", default=[], help="include this relative file for reading only")
    codex.add_argument("--new", action="append", default=[], help="allow a new relative file in the proposal")
    codex.add_argument("--budget", nargs=3, type=int, metavar=("REQUESTS", "INPUT", "OUTPUT"),
                       help="limit work to Kael and Kovan with shared request and token thresholds")
    codex.add_argument("--run", action="store_true", help="send work to Codex using the isolated ChatGPT profile")
    codex.add_argument("--host", type=Path, help="optional observations for Kael, required for classic guide or assessment")
    codex.add_argument("--evidence", type=Path, help="reviewed offline integration evidence TOML")
    codex.add_argument("--candidate", help="expected immutable candidate ID for the evidence")
    codex.add_argument("--read", choices=("engram", "evospec"), help="show one supplied evidence item")
    codex.add_argument("--recipient", choices=_ROLE_NAMES, help="intended recipient for --read")
    codex.add_argument("--execute", action="store_true", help="apply setup changes or perform isolated login/logout")
    codex.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    ui = commands.add_parser("ui", aliases=["studio"], allow_abbrev=False, help="open Olympus Studio")
    _set_help(ui, "Open Olympus Studio in your browser (Node.js 24+ and npm).", "olympus ui --sandbox")
    profiles = commands.add_parser(
        "profiles", help="choose a global OpenCode team or open Olympus Studio", allow_abbrev=False,
        description="List or preview model profiles for all six global OpenCode roles. "
                    "Without a name, open Studio in your browser (Node.js 24+ and npm).",
    )
    profiles.add_argument("profile", nargs="?", type=str.lower, choices=("list", "restore", *map(str.lower, PRESETS)),
                          help="list profiles, preview a preset or restore the previous team")
    profiles.add_argument("--saved", metavar="NAME", help="select a personal Studio profile by name")
    mode = profiles.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="preview a named preset (default)")
    mode.add_argument("--execute", action="store_true", help="apply the named preset to the global Olympus team")
    profiles.add_argument("--json", action="store_true", default=argparse.SUPPRESS,
                          help="print the list or named preset result as JSON")
    profiles.add_argument("--web", action="store_true", help="open Studio in your browser (default)")
    for web in (ui, profiles):
        web.add_argument("--sandbox", action="store_true", help="try temporary profiles without changing OpenCode")
        web.add_argument("--no-browser", action="store_true", help="print the private link without opening it")
    profiles.add_argument("--codex-target", type=Path, help="absolute disposable Codex project")
    profiles.add_argument("--codex-host", type=Path, help="offline Codex host observations")
    profiles.add_argument("--codex-previous", type=Path, help="trusted previous checkout for Codex rollback")
    profiles.add_argument("--codex-evidence", type=Path, help="reviewed external integration snapshot")
    profiles.add_argument("--codex-candidate", help="expected candidate ID for that snapshot")
    _set_help(profiles, profiles.description, "olympus profiles plus  (add --execute to apply)")
    help_command = commands.add_parser(
        "help", help="show the command map and examples", allow_abbrev=False,
        description="Show common commands and how to find detailed command help. No files are changed.",
    )
    help_command.add_argument("topic", nargs="*", metavar="COMMAND", help="command or subcommand path")
    _set_help(help_command, help_command.description, "olympus help config apply")
    version = commands.add_parser(
        "version", help="print the source release version", allow_abbrev=False,
        description="Print the local release version without contacting GitHub.",
    )
    version.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    _set_help(version, version.description, "olympus version")
    update = commands.add_parser(
        "update", help="check for a newer immutable stable CLI release",
        allow_abbrev=False,
        description="Check the official latest stable release and print the pinned uv install command if newer. "
                    "No files are changed by default. Add --execute to update the uv CLI and global OpenCode resources.",
    )
    update.add_argument("--execute", action="store_true", help="apply the newer release and verify it")
    update.add_argument("--wait", type=int, metavar="SECONDS",
                        help="with --execute on Windows, wait for other users of this installation (1 to 86400 seconds)")
    update.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    _set_help(update, update.description, "olympus update")
    completion = commands.add_parser("completion", help="print session-local shell completion registration",
                                     allow_abbrev=False,
                                     description="Print optional shell completion code; no profile or config is changed.")
    completion.add_argument("shell", choices=("powershell", "bash"))
    _set_help(completion, completion.description, "olympus completion powershell")
    model_catalog = commands.add_parser(
        "model", help="manage the local Models.dev catalog", allow_abbrev=False,
        description="Refresh model capability data independently of the Olympus release.",
    )
    _set_help(model_catalog, model_catalog.description, "olympus model refresh")
    catalog_commands = model_catalog.add_subparsers(dest="action", required=True, parser_class=Parser)
    refresh = catalog_commands.add_parser(
        "refresh", help="refresh the model catalog from Models.dev", allow_abbrev=False,
        description="Fetch and validate the official Models.dev catalog; update only the local cache.",
    )
    refresh.add_argument("--json", action="store_true")
    _set_help(refresh, refresh.description, "olympus model refresh")
    models = commands.add_parser(
        "models", help="query or explicitly edit canonical model assignments", allow_abbrev=False,
        description="Inspect canonical model assignments or explicitly edit source model intent.",
    )
    _set_help(models, models.description, "olympus models list --json")
    model_commands = models.add_subparsers(dest="action", required=True, parser_class=Parser)
    listing = model_commands.add_parser(
        "list", help="list all six OpenCode role assignments", allow_abbrev=False,
        description="Read the canonical OpenCode role assignments without writing files.",
    )
    listing.add_argument("--json", action="store_true")
    _set_help(listing, listing.description, "olympus models list --json")
    set_family = model_commands.add_parser(
        "set-family", help="explicitly edit an existing family", allow_abbrev=False,
        description="Edit canonical model intent in the selected source checkout. --dry-run previews; otherwise this writes.",
    )
    set_family.add_argument("family")
    set_family.add_argument("--opencode", required=True)
    set_family.add_argument("--dry-run", action="store_true")
    set_family.add_argument("--json", action="store_true", help="JSON preview; requires --dry-run")
    _set_help(set_family, set_family.description,
              "olympus models set-family sol --opencode openai/new-sol --dry-run")
    agents = commands.add_parser(
        "agents", help="list effective agents or edit canonical role model intent", allow_abbrev=False,
        description="List effective assignments or explicitly edit canonical role model intent.",
    )
    _set_help(agents, agents.description, "olympus agents list")
    agent_commands = agents.add_subparsers(dest="action", required=True, parser_class=Parser)
    agent_list = agent_commands.add_parser(
        "list", help="list effective models, efforts, and sources", allow_abbrev=False,
        description="Read effective values and their sources. Scope defaults to the effective project or global config.",
    )
    agent_list.add_argument("--json", action="store_true")
    agent_list.add_argument("--scope", choices=("project", "global"), help="select scope (default: effective scope)")
    agent_list.add_argument("--target", type=Path, help="absolute managed project worktree root; project scope only")
    _set_help(agent_list, agent_list.description, "olympus agents list --scope global")
    set_model = agent_commands.add_parser(
        "set-model", help="explicitly edit an existing role", allow_abbrev=False,
        description=(
            "Edit canonical role model intent in the selected source checkout; supply --family and/or --effort. "
            "--dry-run previews; otherwise this writes."
        ),
    )
    set_model.add_argument("role")
    set_model.add_argument("--family")
    set_model.add_argument("--effort")
    set_model.add_argument("--dry-run", action="store_true")
    set_model.add_argument("--json", action="store_true", help="JSON preview; requires --dry-run")
    _set_help(set_model, set_model.description,
              "olympus agents set-model veyra --effort high --dry-run")
    for role in _ROLE_NAMES:
        role_parser = commands.add_parser(
            role, help=f"configure the {role} model or effort override", allow_abbrev=False,
            description=(
                f"Set or reset a per-user {role} override. Setters can detect project scope. "
                "Resets require --scope global."
            ),
        )
        _set_help(role_parser, role_parser.description,
                  f"olympus {role} set-model openai/gpt-6-luna --scope global")
        role_commands = role_parser.add_subparsers(dest="role_action", required=True, parser_class=Parser)
        model = role_commands.add_parser(
            "set-model", help="set the exact provider/model-id", allow_abbrev=False,
            description=(
                f"Write the {role} model override to Olympus user configuration. "
                "Scope defaults to the effective project or global config; project scope needs --target. "
                "Known model IDs use the offline catalog; access is not verified."
            ),
        )
        model.add_argument("model_id", help="exact provider/model-id, for example openai/gpt-6-luna")
        effort = role_commands.add_parser("set-effort", help="set a reasoning effort or OpenCode variant", allow_abbrev=False,
                                          description=(
                                              f"Write the {role} effort override to Olympus user configuration. "
                                              "Scope defaults to the effective project or global config; "
                                              "project scope needs --target."
                                          ))
        effort.add_argument("effort", help="supported reasoning effort or OpenCode variant for this model")
        for scoped in (model, effort):
            scoped.add_argument("--scope", choices=("project", "global"), help="select scope (default: effective scope)")
            scoped.add_argument("--target", type=Path, help="absolute managed project worktree root; project scope only")
        _set_help(model, model.description,
                  f"olympus {role} set-model openai/gpt-6-luna --scope global")
        _set_help(effort, effort.description,
                  f"olympus {role} set-effort high --scope global")
        for field in ("model", "effort"):
            reset_role = role_commands.add_parser(
                f"reset-{field}", help=f"remove the explicit global {field} override", allow_abbrev=False,
                description=f"Restore {field} inheritance for {role}. Requires --scope global.",
            )
            _add_reset_options(reset_role)
            _set_help(reset_role, reset_role.description, f"olympus {role} reset-{field} --scope global")

    config = commands.add_parser("config", help="list effective configuration or check generated outputs", allow_abbrev=False,
                                 description=(
                                     "List effective configuration, check generated outputs, or explicitly apply/recover "
                                     "a matching configuration transaction."
                                 ))
    _set_help(config, config.description, "olympus config list --scope global")
    config_commands = config.add_subparsers(dest="action", required=True, parser_class=Parser)
    config_list = config_commands.add_parser(
        "list", help="list effective values, absolute source paths, and precedence", allow_abbrev=False,
        description="Read effective settings, their precedence, and absolute source paths. No files are changed.",
    )
    config_list.add_argument("--scope", choices=("project", "global"), help="select scope (default: effective scope)")
    config_list.add_argument("--target", type=Path, help="absolute managed project worktree root; project scope only")
    config_list.add_argument("--json", action="store_true")
    _set_help(config_list, config_list.description, "olympus config list --scope global")
    max_parallel = config_commands.add_parser(
        "set-max-parallel", help="set the global Kael child ceiling (default: 10; prompt policy only)",
        allow_abbrev=False,
        description=(
            "Write the global prompt-level child ceiling (1-20); update the installed global Kael prompt when present. "
            "This does not change the native scheduler or existing project installations."
        ),
    )
    max_parallel.add_argument("value", type=int, metavar="N", help="integer from 1 to 20")
    _set_help(max_parallel, max_parallel.description, "olympus config set-max-parallel 2")
    for action, enabled in (("enable-extension", True), ("disable-extension", False)):
        extension = config_commands.add_parser(
            action,
            help=("enable" if enabled else "disable") + " a built-in global OpenCode extension",
            allow_abbrev=False,
            description=(
                ("Enable" if enabled else "Disable")
                + " one bundled declarative OpenCode extension."
            ),
        )
        extension.add_argument("extension_id", metavar="ID", help="bundled extension ID (for example, engram)")
        _set_help(extension, extension.description, f"olympus config {action} engram")
    reset = config_commands.add_parser(
        "reset", help="restore inherited global preferences", allow_abbrev=False,
        description="Remove global model, effort, orchestration, and extension preferences. Requires --scope global.",
    )
    _add_reset_options(reset)
    reset.add_argument("--models", action="store_true",
                       help="remove only model and effort overrides, including inactive overrides")
    _set_help(reset, reset.description, "olympus config reset --models --scope global")
    check = config_commands.add_parser(
        "check", help="compare renderer outputs without writing", allow_abbrev=False,
        description="Read the selected source and compare generated OpenCode outputs. No writes or provider checks.",
    )
    check.add_argument("--harness", choices=("opencode",), default="opencode")
    check.add_argument("--json", action="store_true")
    _set_help(check, check.description, "olympus config check --json")
    apply = config_commands.add_parser(
        "apply", help="preview an existing project/global installation; execute explicitly", allow_abbrev=False,
        description=(
            "Select an existing managed OpenCode installation. --dry-run is read-only; --execute applies the plan. "
            "Project scope needs an absolute Git worktree --target; global scope forbids --target."
        ),
    )
    apply.add_argument("--scope", choices=("project", "global"), required=True)
    apply.add_argument("--target", type=Path, help="absolute existing Git worktree root; project scope only")
    apply.add_argument("--harness", choices=("opencode",), required=True)
    mode = apply.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="read-only preview; no target writes")
    mode.add_argument("--execute", action="store_true", help="explicitly apply project or OpenCode global configuration")
    apply.add_argument("--json", action="store_true", help="emit a single JSON result")
    _set_help(apply, apply.description,
              "olympus config apply --scope project --target <absolute-worktree-root> --harness opencode --dry-run")
    install = commands.add_parser(
        "install", help="install or refresh bundled global OpenCode resources", allow_abbrev=False,
        description=(
            "Install or refresh global OpenCode resources from the selected local source without installing or replacing the uv-managed CLI. "
            "Run olympus update to check for a newer CLI. No release is downloaded. "
            "--dry-run previews; otherwise the installer executes. "
            "Preview may leave temporary/cache effects."
        ),
    )
    install_mode = install.add_mutually_exclusive_group()
    install_mode.add_argument("--dry-run", action="store_true", help="preview through the official installer")
    install_mode.add_argument("--execute", action="store_true", help="execute the official installer")
    install.add_argument("--force", action="store_true", help="repair only manifest-owned resources; never downgrade")
    install.add_argument("--migrate-from", type=Path, metavar="DIRECTORY",
                         help="install in the isolated profile and retire an owned installation at this absolute path")
    install.add_argument("--json", action="store_true", help="emit one JSON result with captured native output")
    _set_help(install, install.description, "olympus install --dry-run")
    uninstall = commands.add_parser(
        "uninstall", help="remove global OpenCode resources", allow_abbrev=False,
        description=(
            "Remove unchanged manifest-owned global OpenCode resources without uninstalling the running CLI. "
            "To remove the uv-managed CLI, run `uv tool uninstall olympusagents` separately."
        ),
    )
    uninstall_mode = uninstall.add_mutually_exclusive_group()
    uninstall_mode.add_argument("--dry-run", action="store_true", help="preview when the native engine supports it")
    uninstall_mode.add_argument("--execute", action="store_true", help="execute the existing uninstall engine")
    uninstall.add_argument("--json", action="store_true", help="emit one JSON result with captured native output")
    _set_help(uninstall, uninstall.description, "olympus uninstall --dry-run")
    doctor = commands.add_parser(
        "doctor", help="check managed installation and refresh stale model data", allow_abbrev=False,
        description=(
            "Check configuration and managed installation without changing managed files. Scope defaults to effective config; "
            "project scope needs --target. "
            "Refresh stale local model data when needed. Doctor does not repair files or verify model-provider access."
        ),
    )
    doctor.add_argument("--scope", choices=("project", "global"), help="select scope (default: effective scope)")
    doctor.add_argument("--target", type=Path, help="absolute existing Git worktree root; project scope only")
    doctor.add_argument("--harness", choices=("opencode",), default="opencode")
    doctor.add_argument("--json", action="store_true")
    _set_help(doctor, doctor.description, "olympus doctor --scope global")
    recover = config_commands.add_parser(
        "recover", help="explicitly recover one pending source edit or config apply", allow_abbrev=False,
        description=(
            "Reconcile only the matching pending source edit or project/global apply; recovery may change files. "
            "Project recovery needs --scope project and --target; global recovery needs --scope global --harness opencode."
        ),
    )
    recover.add_argument("--scope", choices=("project", "global"), help="project selects a target apply journal")
    recover.add_argument("--target", type=Path, help="absolute project root for project-apply recovery")
    recover.add_argument("--harness", choices=("opencode",), help="global recovery requires opencode")
    _set_help(recover, recover.description,
              "olympus config recover --scope global --harness opencode")
    status = commands.add_parser(
        "status", help="read reported installation metadata; no integrity verification", allow_abbrev=False,
        description=(
            "Read reported install metadata without verifying file integrity. Defaults to project scope, which needs "
            "--target; use global scope without a target for global metadata."
        ),
    )
    status.add_argument("--scope", choices=("project", "global"), default="project")
    status.add_argument("--target", type=Path, help="absolute Git worktree root; required for project scope")
    status.add_argument("--harness", choices=("opencode",), default="opencode")
    status.add_argument("--json", action="store_true")
    _set_help(status, status.description, "olympus status --scope global")

    def configure_commands(current: argparse.ArgumentParser) -> None:
        for action in current._actions:
            if not isinstance(action, argparse._SubParsersAction):
                continue
            if current is not root:
                action.metavar = "COMMAND"
            for child in action.choices.values():
                if "--verbose" not in child._option_string_actions:
                    child.add_argument("--verbose", action="store_true", default=argparse.SUPPRESS,
                                       help="show technical response details")
                configure_commands(child)

    configure_commands(root)
    return root


def _completion_candidates(cli_parser: argparse.ArgumentParser, words: list[str], current: str) -> list[str]:
    """Return static argparse-derived candidates without parsing or resolving a source."""
    if len(words) > 128 or any(len(word) > 4096 for word in (*words, current)):
        return []
    active = cli_parser
    positionals = [action for action in active._actions if not action.option_strings]
    positional_index = 0
    pending = None
    pending_count = 0

    def nargs_count(action) -> int:
        nargs = action.nargs
        if nargs == 0 or isinstance(action, (argparse._StoreTrueAction, argparse._StoreFalseAction,
                                             argparse._StoreConstAction, argparse._CountAction,
                                             argparse._HelpAction, argparse._VersionAction)):
            return 0
        if nargs is None or nargs == "?":
            return 1
        if type(nargs) is int:
            return nargs
        return 0

    for word in words:
        if pending is not None:
            if word == "=":
                continue
            pending_count -= 1
            if pending_count <= 0:
                pending = None
            continue

        option, separator, attached = word.partition("=")
        option_action = active._option_string_actions.get(option) if word.startswith("-") else None
        if option_action is not None:
            count = nargs_count(option_action)
            if count and separator and not attached:
                pending, pending_count = option_action, count
            elif count and not separator:
                pending, pending_count = option_action, count
            continue
        if word.startswith("-") and word != "-":
            continue
        if positional_index >= len(positionals):
            continue

        action = positionals[positional_index]
        if isinstance(action, argparse._SubParsersAction):
            selected = action.choices.get(word)
            positional_index += 1
            if selected is not None:
                active = selected
                positionals = [item for item in active._actions if not item.option_strings]
                positional_index = 0
        elif action.nargs in ("*", "+"):
            continue
        else:
            positional_index += 1

    def choice_values(action) -> list[str]:
        if action is None or action.choices is None:
            return []
        values = action.choices.keys() if isinstance(action.choices, dict) else action.choices
        return [str(value) for value in values]

    def matching(values: list[str], prefix: str) -> list[str]:
        return [value for value in values if value.startswith(prefix)]

    if pending is not None:
        return matching(choice_values(pending), current)

    if current.startswith("--") and "=" in current:
        option, value_prefix = current.split("=", 1)
        action = active._option_string_actions.get(option)
        if action is not None and nargs_count(action):
            return matching([f"{option}={value}" for value in choice_values(action)],
                            f"{option}={value_prefix}")

    if current.startswith("-"):
        options = [option for action in active._actions for option in action.option_strings]
        return matching(options, current)

    if not current:
        candidates = []
        if positional_index < len(positionals):
            candidates.extend(choice_values(positionals[positional_index]))
        candidates.extend(option for action in active._actions for option in action.option_strings)
        return candidates

    if positional_index < len(positionals):
        action = positionals[positional_index]
        if isinstance(action, argparse._SubParsersAction):
            return matching(choice_values(action), current)
        return matching(choice_values(action), current)
    return []


_COMPLETION_POWERSHELL = r"""Register-ArgumentCompleter -Native -CommandName 'olympus','olympus.cmd' -ScriptBlock {
    param($wordToComplete, $commandAst, $cursorPosition)
    if ($null -eq $commandAst) { return }
    $words = [System.Collections.Generic.List[string]]::new()
    $elements = @($commandAst.CommandElements)
    for ($index = 1; $index -lt $elements.Count; $index++) {
        $element = $elements[$index]
        if ($element.Extent.StartOffset -ge $cursorPosition) { break }
        if ($element.Extent.EndOffset -ge $cursorPosition) { break }
        if ($element -is [System.Management.Automation.Language.StringConstantExpressionAst]) {
            $words.Add([string]$element.Value)
        } elseif ($element -is [System.Management.Automation.Language.ExpandableStringExpressionAst] -and
                  $element.NestedExpressions.Count -eq 0) {
            $words.Add([string]$element.Value)
        } elseif ($element -is [System.Management.Automation.Language.CommandParameterAst]) {
            $raw = [string]$element.Extent.Text
            if ($raw -match '^--[^=\s]+=[\s\S]*$') {
                $words.Add($raw)
                continue
            }
            if ($raw.StartsWith('-')) { $words.Add($raw) }
            else { $words.Add('--' + $element.ParameterName.TrimStart('-')) }
            if ($null -ne $element.Argument) {
                if ($element.Argument -is [System.Management.Automation.Language.StringConstantExpressionAst]) {
                    $words.Add([string]$element.Argument.Value)
                } elseif ($element.Argument -is [System.Management.Automation.Language.ExpandableStringExpressionAst] -and
                          $element.Argument.NestedExpressions.Count -eq 0) {
                    $words.Add([string]$element.Argument.Value)
                } else {
                    return
                }
            }
        } else {
            return
        }
    }
    $payload = [ordered]@{ words = $words.ToArray(); current = [string]$wordToComplete } |
        ConvertTo-Json -Compress
    $frame = "OLYMPUS-COMPLETE-PS-V1`n" + $payload
    try {
        $candidates = $frame | & olympus --_completion-query-v1 2>$null
        foreach ($candidate in $candidates) {
            $text = [string]$candidate
            if ($text.StartsWith([string]$wordToComplete, [StringComparison]::OrdinalIgnoreCase)) {
                [System.Management.Automation.CompletionResult]::new(
                    $text, $text, 'ParameterValue', $text
                )
            }
        }
    } catch { }
}"""

_COMPLETION_BASH = r"""_olympus_complete() {
    COMPREPLY=()
    local current
    local candidate
    local index word cursor=-1
    local -a words=()
    for ((index = 0; index < ${#COMP_WORDS[@]}; index++)); do
        word="${COMP_WORDS[index]}"
        if [[ $word == "=" && ${#words[@]} -gt 0 && ${words[${#words[@]}-1]} == --* ]]; then
            words[${#words[@]}-1]+="="
            [[ $index -eq $COMP_CWORD ]] && cursor=$((${#words[@]} - 1))
            continue
        fi
        [[ $index -eq $COMP_CWORD ]] && cursor=${#words[@]}
        words+=("$word")
    done
    (( cursor >= 1 && cursor < ${#words[@]} )) || return
    current="${words[cursor]}"
    while IFS= read -r candidate; do
        [[ $candidate == "$current"* ]] && COMPREPLY+=("$candidate")
    done < <(
        {
            printf '%s\0%s\0' 'OLYMPUS-COMPLETE-BASH-V1' "$cursor"
            printf '%s\0' "${words[@]}"
        } | olympus --_completion-query-v1 2>/dev/null
    )
}
complete -F _olympus_complete -o nosort olympus"""


def _completion_query(arguments: list[str]) -> int:
    if arguments:
        return 0
    try:
        raw = sys.stdin.buffer.read(32_769)
        if len(raw) > 32_768:
            return 0
        if raw.startswith(b"OLYMPUS-COMPLETE-PS-V1\n"):
            value = json.loads(raw[len(b"OLYMPUS-COMPLETE-PS-V1\n"):].decode("utf-8"))
            if (not isinstance(value, dict) or set(value) != {"words", "current"}
                    or not isinstance(value["words"], list) or not isinstance(value["current"], str)
                    or any(not isinstance(item, str) for item in value["words"])):
                return 0
            words, current = value["words"], value["current"]
        elif raw.startswith(b"OLYMPUS-COMPLETE-BASH-V1\0") and raw.endswith(b"\0"):
            fields = raw[len(b"OLYMPUS-COMPLETE-BASH-V1\0"):-1].split(b"\0")
            cursor = int(fields[0].decode("ascii"))
            shell_words = [item.decode("utf-8") for item in fields[1:]]
            if (len(shell_words) < 2 or cursor < 1 or cursor >= len(shell_words)
                    or shell_words[0].replace("\\", "/").rsplit("/", 1)[-1].casefold()
                    not in ("olympus", "olympus.cmd")):
                return 0
            words, current = shell_words[1:cursor], shell_words[cursor]
        else:
            return 0
        candidates = _completion_candidates(parser(), words, current)
    except (AttributeError, UnicodeError, ValueError, TypeError, json.JSONDecodeError):
        return 0
    for candidate in candidates:
        print(candidate)
    return 0


def _completion_registration(arguments: list[str]) -> str | None:
    for index, token in enumerate(arguments):
        if token != "completion" or arguments[index + 1:] not in (["powershell"], ["bash"]):
            continue
        prefix = arguments[:index]
        if not prefix or (len(prefix) == 2 and prefix[0] == "--source") or prefix == ["--version"]:
            return arguments[index + 1]
    return None


def _package_resources():
    try:
        return importlib.import_module(f"{__package__}.package_resources")
    except ModuleNotFoundError as error:
        if error.name != f"{__package__}.package_resources":
            raise
        raise CLIError(
            "Installed Olympus package is missing its required source-resource helper.",
            3,
        ) from error


def _default_source_root() -> Path:
    package_resources = _package_resources()
    try:
        return package_resources.source_root()
    except package_resources.PackageResourceError as error:
        raise CLIError(str(error), 3) from error


def source_root(requested: Path | None) -> Path:
    candidate = requested if requested is not None else _default_source_root()
    if not candidate.is_absolute():
        raise CLIError("--source must be an absolute trusted checkout path", 2)
    source = candidate.resolve()
    for relative in ("olympus/core/models.toml", "scripts/render_harnesses.py", "install.ps1"):
        if not (source / relative).is_file():
            raise CLIError(f"Invalid source: missing {source / relative}", 2)
        if not (source / relative).resolve().is_relative_to(source):
            raise CLIError(f"Source resource escapes checkout: {source / relative}", 3)
    return source


def recovery_source_root(requested: Path | None) -> Path:
    """Resolve recovery's source context without preflighting models or batch state."""
    candidate = requested if requested is not None else _default_source_root()
    if not candidate.is_absolute():
        raise CLIError("--source must be an absolute trusted checkout path", 2)
    try:
        source = candidate.resolve(strict=True)
    except (OSError, RuntimeError) as error:
        raise CLIError(f"Invalid recovery source: {candidate}", 2) from error
    if not source.is_dir():
        raise CLIError(f"Recovery source is not a directory: {source}", 2)
    return source


def release_version(source: Path) -> str:
    try:
        return read_project_version(source)
    except ProjectVersionError as error:
        raise CLIError(str(error)) from error


class _RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        return None


def _unique_json_pairs(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate JSON field")
        value[key] = item
    return value


def latest_published_version(*, opener=None) -> str | None:
    release = latest_release(opener=opener)
    return release["tag_name"] if release else None


def latest_release(*, opener=None) -> dict | None:
    """Read one bounded official latest-release response; failures are unavailable."""
    request = Request(
        _LATEST_RELEASE_URL,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "OlympusAgents-version-check",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    try:
        client = opener or build_opener(_RejectRedirects())
        with client.open(request, timeout=_LATEST_RELEASE_TIMEOUT) as response:
            final_url = urlsplit(response.geturl())
            if (final_url.scheme != "https" or final_url.netloc != "api.github.com"
                    or final_url.path != "/repos/Edulynch/OpenCode-OlympusAgents/releases/latest"
                    or final_url.query or final_url.fragment):
                return None
            if response.getcode() != 200:
                return None
            raw = response.read(_LATEST_RELEASE_MAX_BYTES + 1)
        if len(raw) > _LATEST_RELEASE_MAX_BYTES:
            return None
        metadata = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_json_pairs)
        if not isinstance(metadata, dict):
            return None
        version = metadata.get("tag_name")
        if (not isinstance(version, str) or len(version) > _MAX_RELEASE_VERSION_LENGTH
                or _RELEASE_VERSION.fullmatch(version) is None
                or metadata.get("html_url") !=
                f"https://github.com/Edulynch/OpenCode-OlympusAgents/releases/tag/{version}"
                or type(metadata.get("id")) is not int or metadata["id"] <= 0
                or metadata.get("immutable") is not True
                or metadata.get("draft") is not False
                or metadata.get("prerelease") is not False
                or not isinstance(metadata.get("published_at"), str)
                or not metadata["published_at"].strip()):
            return None
        published_at = metadata["published_at"]
        if not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})",
            published_at,
        ):
            return None
        published = dt.datetime.fromisoformat(published_at.replace("Z", "+00:00"))
        if (published.tzinfo is None or published.utcoffset() is None
                or published > dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=5)):
            return None
        return metadata
    except (HTTPError, URLError, TimeoutError, OSError, http.client.HTTPException,
            ValueError, TypeError, OverflowError, RecursionError):
        return None


def _version_parts(version: str) -> tuple[tuple[int, str], ...]:
    return tuple((len(part), part) for part in version[1:].split("."))


def _local_version(source: Path | None) -> tuple[str, str]:
    if source is None:
        package_resources = _package_resources()
        try:
            installed = package_resources.installed_version()
        except package_resources.PackageResourceError as error:
            raise CLIError(str(error), 3) from error
        if installed is not None:
            return installed, str(Path(package_resources.__file__).resolve().parent / "source")
        source = source_root(None)
    return release_version(source), str(source)


def _version_result(source: Path | None, as_json: bool) -> int:
    local, context = _local_version(source)
    if as_json:
        emit({
            "schema_version": 1, "operation": "version", "result": "ok",
            "context": {"source": context, "kind": "canonical_source"},
            "data": {"local_version": local}, "issues": [],
        }, True)
    else:
        print(f"olympus {local}")
    return 0


def _update_result(source: Path | None, as_json: bool, *, execute: bool = False, wait: int = 0) -> int:
    local, context = _local_version(source)
    latest = latest_published_version()
    state = (
        "unavailable" if latest is None else
        "update_available" if _version_parts(latest) > _version_parts(local) else
        "up_to_date" if latest == local else
        "local_newer"
    )
    command = (
        f"uv tool install git+https://github.com/Edulynch/OpenCode-OlympusAgents.git@{latest}"
        if state == "update_available" else None
    )
    response = {
        "schema_version": 1, "operation": "update",
        "result": "failed" if latest is None else "ok",
        "context": {"source": context, "kind": "canonical_source"},
        "data": {"local_version": local, "latest_published_version": latest,
                 "update_check": state, "install_command": command},
        "issues": ([{"code": "update_check_unavailable",
                     "message": "The official immutable stable release could not be verified."}]
                   if latest is None else []),
    }
    if execute and command:
        from . import updater

        try:
            notify = None if as_json else lambda message: print(message, file=sys.stderr, flush=True)
            backup = updater.execute(local, latest, wait=wait, notify=notify)
        except (RuntimeError, ValueError, OSError) as error:
            outcome = error.state if isinstance(error, updater.UpdateError) else "blocked"
            response["result"] = "unconfirmed" if outcome == "unconfirmed" else "failed"
            response["data"].update(execution=outcome, install_command=None)
            if outcome == "unconfirmed":
                response["data"].update(local_version=None, update_check="unconfirmed")
            response["issues"].append({"code": "update_" + outcome, "message": str(error)})
            if as_json:
                emit(response, True)
            else:
                print(f"Update {outcome}: {error}", file=sys.stderr)
            return 4 if outcome == "unconfirmed" else 1
        response["data"].update(execution="verified", local_version=latest, previous_version=local,
                                update_check="up_to_date", install_command=None, backup=backup)
        if as_json:
            emit(response, True)
        else:
            print(f"Updated OlympusAgents and global OpenCode resources: {local} → {latest}")
            label = "Retained previous package" if sys.platform == "win32" else "Previous CLI backup"
            print(f"{label}: {backup}")
        return 0
    if as_json:
        emit(response, True)
    elif command:
        print(f"olympus {local} (Update available: {latest})")
        print("Update the installed CLI and OpenCode resources: olympus update --execute")
        print("Manual alternative:")
        print(command)
        print("After upgrading the CLI manually, run: olympus install")
    elif state == "up_to_date":
        print(f"Already up to date ({local}).")
    elif state == "local_newer":
        print(f"olympus {local} (Newer than published release: {latest})")
    else:
        print(f"olympus {local} (Update check unavailable)")
    return 1 if latest is None else 0


_render_cache = ContextVar("render_cache", default=None)


@contextmanager
def renderer_scope():
    """Share only the renderer module within one operation, never target state."""
    token = _render_cache.set({})
    try:
        yield
    finally:
        _render_cache.reset(token)


def load_renderer(source: Path):
    path = source / "scripts" / "render_harnesses.py"
    if not path.resolve().is_relative_to(source):
        raise CLIError(f"Renderer escapes trusted source: {path}", 3)
    cache = _render_cache.get()
    if cache is not None:
        raw = path.read_bytes()
        if path in cache:
            original, renderer = cache[path]
            if raw != original:
                raise CLIError("Renderer changed during profile update.", 3)
            return renderer
    spec = importlib.util.spec_from_file_location("olympus_source_renderer", path)
    if spec is None or spec.loader is None:
        raise CLIError(f"Cannot load canonical renderer: {path}")
    renderer = importlib.util.module_from_spec(spec)
    if cache is None:
        spec.loader.exec_module(renderer)
    else:
        exec(compile(raw, str(path), "exec", dont_inherit=True), renderer.__dict__)
        cache[path] = raw, renderer
    return renderer


def model_assignments(renderer, source: Path, *, allow_historical_roster: bool = False) -> dict:
    # checked_sources uses tomllib and validates the single canonical registry.
    models, _, _, identities, roles = renderer.checked_sources(source)
    if (len(roles) != 6 and
            (not allow_historical_roster
             or not _is_pinned_historical_roster(renderer, source, models, identities, roles))):
        raise CLIError(f"Expected six canonical roles, found {len(roles)}")
    rows = []
    for role in sorted(roles):
        resolved = {}
        model, effort = renderer.role_model(models, role)
        if not isinstance(model, str) or not model.strip() or any(ord(c) < 32 or ord(c) == 127 for c in model):
            raise CLIError(f"Invalid OpenCode model identifier for {role}")
        if not isinstance(effort, str) or not effort.strip():
            raise CLIError(f"Invalid canonical effort for {role}")
        rows.append({"role": role, "identity": identities[role],
                     "family": models["roles"][role]["family"], "effort": effort,
                     "models": {"opencode": model},
                     "representation": {"opencode": "agent"}})
    return {"roles": rows}


# Exact settings identity of the pinned v0.15.5 roster, not a general legacy allowance.
_PINNED_HISTORICAL_ROSTER = {
    "atlas": ("Atlas — The Planner", "sol", "openai/gpt-6.2-sol", "high"),
    "helios": ("Helios — The Optimizer", "sol", "openai/gpt-6.2-sol", "high"),
    "kael": ("Kael — The Orchestrator", "sol", "openai/gpt-6.2-sol", "high"),
    "kovan": ("Kovan — The Coder", "luna", "openai/gpt-6-luna", "max"),
    "nox": ("Nox — The Tester", "luna", "openai/gpt-6-luna", "max"),
    "talos": ("Talos — The Sentinel", "sol", "openai/gpt-6.2-sol", "high"),
    "thales": ("Thales — The Sage", "sol", "openai/gpt-6.2-sol", "xhigh"),
    "vera": ("Vera — The Reviewer", "luna", "openai/gpt-6-luna", "max"),
    "veyra": ("Veyra — The Explorer", "luna", "openai/gpt-6-luna", "max"),
}


def _is_pinned_historical_roster(renderer, source: Path, models: dict,
                                identities: dict[str, str], roles: set[str]) -> bool:
    from . import global_readonly

    if (release_version(source) != global_readonly._HISTORICAL_DOCTOR_VERSION
            or roles != set(_PINNED_HISTORICAL_ROSTER)):
        return False
    try:
        assignments = {
            role: (
                identities[role], models["roles"][role]["family"],
                *renderer.role_model(models, role),
            )
            for role in roles
        }
    except (KeyError, TypeError, ValueError, AttributeError):
        return False
    return assignments == _PINNED_HISTORICAL_ROSTER


def source_query(source: Path, operation: str, harness: str, *,
                 allow_historical_roster: bool = False) -> tuple[dict, list[dict]]:
    renderer = load_renderer(source)
    try:
        assignments = model_assignments(
            renderer, source, allow_historical_roster=allow_historical_roster,
        )
        if operation == "models list":
            return assignments, []
        expected = renderer.outputs_for(source, harness)
        issues = []
        for path, content in sorted(expected.items(), key=lambda pair: pair[0].as_posix()):
            if not path.resolve().is_relative_to(source):
                raise CLIError(f"Generated output escapes source: {path}", 3)
            relative = path.relative_to(source).as_posix()
            if not path.is_file():
                issues.append({"code": "missing", "message": f"Missing generated output: {relative}", "path": relative})
            elif renderer.read_text(path) != content:
                issues.append({"code": "drift", "message": f"Generated output differs from renderer: {relative}", "path": relative})
        return {"harness": harness, "managed_outputs": len(expected),
                "coherent": not issues, "installation_verification": "not_performed",
                "model_availability": "unknown"}, issues
    except (renderer.RenderError, KeyError, TypeError, ValueError, AttributeError) as error:
        raise CLIError(f"Invalid canonical source or renderer input: {error}") from error


def _doctor_source_query(source: Path, operation: str, harness: str) -> tuple[dict, list[dict]]:
    from . import global_readonly

    allow_historical_roster = (
        release_version(source) == global_readonly._HISTORICAL_DOCTOR_VERSION
    )
    return source_query(
        source, operation, harness, allow_historical_roster=allow_historical_roster,
    )


def _verify_historical_list_installation(source: Path) -> Path | None:
    from . import global_readonly

    if release_version(source) != global_readonly._HISTORICAL_DOCTOR_VERSION:
        return None
    root = global_readonly.resolve_roots(("opencode",))["opencode"]
    renderer = load_renderer(source)
    # Validate the compatibility roster before consulting the installed receipt.
    model_assignments(renderer, source, allow_historical_roster=True)
    expected = global_readonly._historical_doctor_expected(source, renderer)["opencode"]
    state, detail, _, exit_code = global_readonly._native_verify(
        source, root, global_readonly._HISTORICAL_DOCTOR_VERSION,
        expected=expected, allow_historical_doctor=True,
    )
    if state != "verified":
        raise CLIError(
            f"Historical global listing requires a verified pinned installation: {detail}",
            exit_code or 3,
        )
    return root


def installation_status(source: Path, args, response: dict) -> int:
    from .install_manifest import ManifestError, manifest_paths, manifest_present, read_project_manifest

    response["context"].update({"kind": "installation_metadata", "scope": args.scope,
                                "harness": args.harness})
    response["data"] = {"installed_harnesses": [], "integrity": "unverified",
                        "ownership": "unverified", "assignments": "unknown",
                        "runtime_validation": "not_performed", "evidence": "none"}
    if args.scope == "global":
        from . import global_readonly

        return global_readonly.inspect(
            source, args, response, source_query=source_query,
            load_renderer=load_renderer, release_version=release_version,
            assignment_query=model_assignments, operation="status",
        )
    if args.target is None or not args.target.is_absolute():
        raise CLIError("Project status requires --target <absolute-worktree-root>", 2)
    target = args.target.resolve()
    if not target.is_dir() or not ((target / ".git").is_dir() or (target / ".git").is_file()):
        raise CLIError(f"Target must be a Git worktree root with a .git marker: {target}", 2)
    response["context"]["target"] = str(target)
    manifests = manifest_paths(target)
    present = [path for path in manifests if manifest_present(path)]
    if not present:
        response["result"] = "absent"
        response["data"]["installation_state"] = "absent"
        return 0
    response["data"]["manifests"] = [str(path) for path in present]
    if len(present) != 1:
        response["data"]["installation_state"] = "contradictory"
        raise CLIError("Both project manifest locations exist; reported ownership metadata is ambiguous", 3)
    response["data"]["installation_state"] = "invalid"
    try:
        record = read_project_manifest(target)
    except ManifestError as error:
        if error.code == "contradictory":
            response["data"]["installation_state"] = "contradictory"
        raise CLIError(str(error), 3 if error.blocked else 1) from error
    if record is None:
        response["result"] = "absent"
        response["data"]["installation_state"] = "absent"
        return 0
    installed = list(record.installed_harnesses)
    response["data"]["manifests"] = [str(record.path)]
    response["data"].update({"installation_state": "reported", "installed_harnesses": installed,
                             "recorded_version": record.installed_version,
                             "recorded_source_commit": record.installed_from_commit,
                             "evidence": "reported_manifest"})
    selected = (args.harness,)
    response["data"]["harnesses"] = {name: "reported" if name in installed else "absent" for name in selected}
    if not any(name in installed for name in selected):
        response["result"] = "absent"
    return 0


def _source_label(path: str) -> str:
    if path.replace("\\", "/").endswith("/olympus/core/models.toml"):
        return "canonical default"
    if path.replace("\\", "/").endswith("/.opencode/olympus-config.json"):
        return "project override"
    return "global override"


def _emit_issues(response: dict) -> None:
    for issue in response.get("issues", []):
        details = [issue.get("code", "issue"), issue.get("message", "")]
        for key in ("path", "harness"):
            if issue.get(key):
                details.append(f"{key}={issue[key]}")
        print(": ".join(value for value in details if value), file=sys.stderr)


def _emit_assignments(rows: list[dict]) -> None:
    if not rows:
        print("  (none)")
        return
    models = [row.get("model") or row["models"]["opencode"] for row in rows]
    width = max(len("MODEL"), *(len(model) for model in models))
    effort_width = max(len("EFFORT"), *(len(row["effort"]) for row in rows))
    print(f"  {'AGENT':<8}  {'MODEL':<{width}}  {'EFFORT':<{effort_width}}  SOURCE")
    for row, model in zip(rows, models):
        if "model_source" in row:
            source = _source_label(row["model_source"])
            effort_source = _source_label(row["effort_source"])
            if effort_source != source:
                source += f"; effort: {effort_source}"
        else:
            source = row.get("profile") or row["family"]
        print(f"  {row['role']:<8}  {model:<{width}}  {row['effort']:<{effort_width}}  {source}")


_DOCTOR_GUIDANCE = {
    "managed_file_drift": "Inspect the listed managed path and compare it with the trusted source; preserve local edits and reconcile ownership before any update or uninstall.",
    "global_managed_file_drift": "Inspect the listed global managed path and preserve local edits; reconcile ownership before any update or uninstall.",
    "source_drift": "Run `python scripts/render_harnesses.py check --harness opencode` in the displayed source; reconcile intentional source/output differences before applying anything.",
    "invalid_manifest": "Preserve the manifest and managed files; inspect and manually reconcile the manifest format and ownership before install, update, or uninstall.",
    "invalid_global_manifest": "Preserve the global manifest and resources; inspect and manually reconcile its format and ownership before install, update, or uninstall.",
    "ambiguous_manifest": "Preserve both manifest locations and all managed files; resolve which manifest owns this displayed project before taking action.",
    "unsafe_manifest": "Preserve the manifest and target files; inspect the unsafe path or file type before any operation that could change ownership.",
    "manifest_too_large": "Preserve the manifest; inspect it manually and do not treat this read-limit result as a valid ownership check.",
    "invalid_manifest_entry": "Preserve the manifest and managed files; inspect the malformed entry and reconcile ownership before any update or uninstall.",
    "invalid_manifest_hash": "Preserve the manifest and managed files; inspect the invalid hash entry without rewriting it to match current files.",
    "unsupported_manifest_inventory": "Preserve the manifest and managed files; compare its inventory with a trusted compatible source before taking action.",
    "unsupported_global_inventory": "Preserve the global manifest and files; compare its inventory with a trusted compatible source before taking action.",
    "version_mismatch": "Compare the recorded and source versions shown above, then choose the intended trusted release before any explicit update; no version change was made.",
    "unsupported_global_version": "Preserve the global installation and verify its recorded release against a trusted supported release before changing it.",
    "platform_unqualified": "Run doctor on a Windows system with PowerShell 7 (pwsh); this platform result did not verify the installation.",
    "verifier_missing": "Inspect the displayed trusted source checkout and restore its verifier only from that source; no installation verification ran.",
    "verifier_unavailable": "Run doctor on Windows with PowerShell 7 (pwsh) available; this result did not verify the installation.",
    "verifier_version_unsupported": "Use PowerShell 7 or later (`pwsh`) and rerun doctor; this result did not verify the installation.",
    "native_verify_unavailable": "Check the displayed platform, PowerShell 7 availability, and verifier diagnostic; no verification was established.",
    "verification_unavailable": "Review the verifier diagnostic above and rerun doctor only when the stated verification prerequisite is available.",
    "verification_failed": "Review the VerifyOnly diagnostic above and preserve the indicated files while reconciling the cause; doctor made no repair.",
    "invalid_user_configuration": "Inspect the configuration path named above and correct its JSON, schema, or declared model/effort values manually, then rerun doctor.",
    "harness_absent": "Confirm the selected harness and scope are intended; install it only after reviewing the displayed target and ownership.",
    "invalid_target": "Select the intended existing Git worktree root and keep the canonical source checkout separate from the project target.",
    "source_is_target": "Choose a separate existing project worktree; never use the canonical source checkout as its own installation target.",
    "git_unavailable": "Make Git available and verify the selected directory is the intended worktree root before rerunning doctor.",
    "target_unconfirmed": "Verify the displayed directory is the actual Git worktree root and that Git can inspect it; no target was changed.",
    "invalid_global_root": "Select the intended absolute global configuration root and verify it is not a filesystem root before retrying.",
    "global_path_unavailable": "Verify the OpenCode CLI or configured global path and inspect the selected global root before retrying; do not guess or move the root.",
    "unsafe_global_root": "Inspect the displayed global path components for links, reparse points, or non-directory entries; preserve them until ownership is clear.",
    "unsafe_global_resource": "Preserve the reported global resource and inspect its path/type manually before any operation that could change it.",
    "global_external_guard_unsafe": "Inspect the existing global OpenCode config and resolve ambiguous rules manually; establish an external_directory ASK or DENY fallback before applying configuration.",
    "global_install_conflict": "Preserve the user-owned conflicting resource and inspect the reported path; do not force an overwrite.",
    "global_apply_recovery_pending": "Preserve the pending journal and verify it belongs to the displayed global OpenCode root; use only the explicit recovery path named in the diagnostic.",
    "global_guard_recovery_pending": "Preserve the pending intent and global config; inspect the interrupted install and verify root ownership before choosing recovery.",
    "source_invalid": "Inspect the canonical source and renderer diagnostic above; resolve source errors before applying any generated output.",
    "source_inventory_unsupported": "Compare the displayed source inventory with the supported adapter inventory and use a compatible trusted source before applying anything.",
    "configuration_invalid": "Inspect the configuration diagnostic and displayed path, correct the input manually, and rerun doctor; no repair was attempted.",
    "read_failed": "Check that the displayed source or target resource is readable, preserve its contents, then rerun doctor.",
    "query_failed": "Review the query diagnostic and displayed source/target paths; verify them manually before retrying and do not repair managed files from this generic error.",
}


def _doctor_recommendation(code: str) -> str:
    return _DOCTOR_GUIDANCE.get(
        code, "Review this issue code and message before choosing a repair; no repair was attempted.",
    )


def _emit_native_output_summary(data: dict) -> None:
    counts = {}
    notices = []
    for raw_line in data.get("native_stdout", "").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        action, separator, _ = line.partition(":")
        if separator and action in ("CREATE", "UPDATE", "REMOVE"):
            action = action.lower()
            counts[action] = counts.get(action, 0) + 1
        elif line.startswith(("OLYMPUS_ENTRYPOINT:", "OLYMPUS_RELEASE_EXECUTING:",
                              "OLYMPUS_RELEASE_EXECUTED:")):
            continue
        elif line.startswith("OLYMPUS_RELEASE_SELECTED:"):
            match = re.search(r"\btag=([^\s]+)", line)
            notices.append(f"Selected release: {match.group(1)}" if match else f"Native output: {line}")
        elif line.startswith("OLYMPUS_GLOBAL_INSTALL:"):
            match = re.match(
                r"OLYMPUS_GLOBAL_INSTALL:\s+(\S+)\s+(\S+)\s+(\S+)\s+\((\d+) managed resources;",
                line,
            )
            notices.append(
                f"Native result: {match.group(1)} {match.group(2)} {match.group(3)} "
                f"({match.group(4)} managed resources)."
                if match else f"Native output: {line}"
            )
        elif line.startswith(("GLOBAL_INSTALL_DRY_RUN:", "GLOBAL_UNINSTALL_DRY_RUN:")):
            notices.append(f"Native preview: {line.partition(':')[2].strip()}")
        elif line.startswith("OLYMPUS_UPDATE:"):
            notices.append(f"Native update: {line.partition(':')[2].strip()}")
        else:
            # Unknown output may be a safety diagnostic; keep it visible in compact mode.
            notices.append(f"Native notice: {line}")
    if counts:
        print("Planned resources: " + ", ".join(f"{action} {count}" for action, count in counts.items()))
    for notice in notices:
        print(notice)


def _profile_result(source: Path, choice: str | None, execute: bool, saved: str | None = None) -> dict:
    from . import models_catalog, profiles, user_config

    teams = profiles.templates(source)
    previous = profiles.current(source)
    if choice == "list" or saved is not None:
        library = profiles.Library(source).saved
    if choice in ("list", "restore"):
        restore = user_config.read_config(source).get("previous_profile")
    if choice == "list":
        active = next((name for name, team in teams.items() if team == previous), None)
        personal = next((name for name, team in library.items() if team == previous), None)
        return {"scope": "global", "profiles": list(teams), "saved": list(library),
                "active": active or personal, "active_saved": not active and personal is not None,
                "can_restore": bool(restore and restore != previous)}
    if saved is not None:
        name = next((key for key in library if key.casefold() == saved.casefold()), None)
        if name is None:
            raise CLIError("Unknown personal profile. Run 'olympus profiles list'.", 2)
        team = library[name]
    elif choice == "restore":
        if not restore:
            raise CLIError("No previous global profile to restore.", 2)
        name, team = "Restore", restore
    else:
        name = next(name for name in teams if name.lower() == choice)
        team = teams[name]
    if execute:
        changed = profiles.apply(source, team, previous, warn_unverified=True)
    else:
        profiles.validate(source, team, warn_unverified=True)
        changed = False
    unknown = models_catalog.unknown_models().intersection(pair["model"] for pair in team.values())
    return {"scope": "global", "profile": name, "personal": saved is not None, "assignments": team,
            "changes": [role for role in team if previous[role] != team[role]],
            "preview_only": not execute, "changed": changed, "unverified_models": sorted(unknown)}


def _emit_human_summary(response: dict) -> None:
    operation, result = response.get("operation", "Olympus"), response.get("result", "unknown")
    context, data = response.get("context", {}), response.get("data", {})
    if operation == "profiles" and result == "ok":
        if "profiles" in data:
            print("OpenCode model presets: " + ", ".join(data["profiles"]))
            print("Personal profiles: " + (", ".join(data["saved"]) or "—"))
            print("Global team: " + (data["active"] or "Custom") + (" (personal)" if data["active_saved"] else ""))
            print("Studio: olympus ui    Profile options: olympus profiles --help")
            return
        name = data["profile"]
        state = "Preview" if data["preview_only"] else "Applied" if data["changed"] else "Already active"
        label = f"{name} (personal)" if data["personal"] else name
        print(f"{state} · {label} · Global OpenCode team")
        _emit_assignments([{"role": role, "profile": name, **pair}
                           for role, pair in data["assignments"].items()])
        if data["preview_only"] and data["changes"]:
            print("Changes: " + ", ".join(data["changes"]))
            if data["personal"]:
                print("Repeat the same --saved command with --execute to apply.")
            else:
                print(f"Apply with 'olympus profiles {name.lower()} --execute'.")
        elif data["preview_only"]:
            print("Already active. No changes needed.")
        elif data["changed"]:
            print("Start a new Olympus session to use these settings.")
        return
    if result == "ok" and "removed_preferences" in data:
        removed = data["removed_preferences"]
        if removed:
            print(f"Global OpenCode preferences reset. Restored inheritance for {', '.join(removed)}.")
        else:
            print("Global OpenCode preferences already inherit the requested defaults. No changes made.")
        return
    setter = operation == "config set-max-parallel" or operation.endswith(("set-model", "set-effort"))
    if setter and result == "ok":
        if "max_children" in data:
            message = f"Saved global prompt ceiling: {data['max_children']} children (prompt policy only)."
        else:
            field = "model" if "model" in data else "effort"
            message = f"Saved {data['role']} {field}: {data[field]} ({data.get('scope', 'global')})."
        if "installed_agent_updated" in data:
            message += " Installed agent: " + ("updated." if data["installed_agent_updated"] else "not updated (saved only).")
        if data.get("target"):
            message += f" Target: {data['target']}"
        print(message)
        _emit_issues(response)
        return
    if operation == "arguments" and result == "failed" and response.get("issues"):
        for issue in response["issues"]:
            message = issue["message"]
            if issue["code"] == "invalid_arguments":
                message = re.sub(r" \(choose from .*?\)(?=\. See olympus --help\.$)", "", message)
                message = message.replace("argument command: invalid choice:", "unknown command")
            print(f"Error: {message}", file=sys.stderr)
        return
    print(f"{operation}: {result}")
    if operation == "model refresh" and result == "ok":
        print(f"Updated {data['model_count']} models from Models.dev.")
        print(f"Catalog: {data['catalog_path']}")
        return
    scope = context.get("scope", data.get("scope"))
    if scope:
        print(f"Scope: {scope}")
    target = context.get("target", data.get("target"))
    if not target and operation == "config list" and scope == "project":
        project_config = next((item for item in data.get("sources", [])
                               if item.get("layer") == "project override"), None)
        if project_config:
            target = str(Path(project_config["path"]).parent.parent)
    harness_data = data.get("harnesses", {})
    if not target and isinstance(harness_data, dict):
        opencode = harness_data.get("opencode", {})
        if isinstance(opencode, dict):
            target = opencode.get("root")
    if target:
        print(f"Target: {target}")

    if operation in ("models list", "agents list"):
        print("Assignments:")
        _emit_assignments(data.get("roles", []))
    elif operation == "config list":
        parallel = data.get("max_parallel", {})
        if parallel:
            print(f"Global prompt ceiling: {parallel['max_children']} children (prompt policy; not an effective project setting)")
        extensions = data.get("global_extensions", [])
        print("Global OpenCode extensions: " + (", ".join(extensions) if extensions else "none"))
        precedence = data.get("precedence", [])
        if precedence:
            print(f"Precedence: {' > '.join(precedence)}")
        print(f"OpenCode root: {data.get('opencode_root_state', 'unknown')}")
        print("Effective assignments:")
        _emit_assignments(data.get("roles", []))
        sources = data.get("sources", [])
        if sources:
            print("Configuration sources:")
            for item in sources:
                state = "present" if item["exists"] else "not created"
                print(f"  {item['layer']}: {item['path']} ({state})")
        print("Next step: run 'olympus doctor' after manual edits.")
    elif operation == "config check":
        print(f"Renderer outputs: {'coherent' if data.get('coherent') else 'drift'} "
              f"({data.get('managed_outputs', 0)} checked)")
        print("Installation verification: not performed; model access: unknown")
    elif operation == "config apply":
        harnesses = data.get("selected_harnesses", [])
        if not harnesses:
            harnesses = [context["harness"]] if context.get("harness") else []
        if harnesses:
            print(f"Harness: {', '.join(harnesses)}")
        if "source_version" in data:
            print(f"Source version: {data['source_version']}")
        if "preview_state" in data:
            print(f"Preview: {data['preview_state']}")
        if "execution" in data:
            execution = data["execution"]
            print(f"Execution: {execution}")
        elif data.get("preview_only"):
            print("Execution: not run (preview only; no target writes)")
        assignments = data.get("assignments", {})
        if assignments.get("status") in ("verified", "partial", "unsupported"):
            print(f"Assignments: {assignments['status']}")
        changes = data.get("changes", [])
        manifest = data.get("manifest")
        if not isinstance(manifest, dict):
            opencode = data.get("harnesses", {}).get("opencode", {})
            manifest = opencode.get("manifest", {}) if isinstance(opencode, dict) else {}
        manifest_path = manifest.get("path") if isinstance(manifest, dict) else None
        manifest_planned = bool(changes) or bool(manifest.get("write_planned")) if isinstance(manifest, dict) else bool(changes)
        add_manifest = bool(manifest_path and manifest_planned
                            and manifest_path not in {item["path"] for item in changes})
        print(f"Resources to update ({len(changes) + int(add_manifest)}):")
        for item in changes:
            print(f"  {item['path']}")
        if add_manifest:
            print(f"  {manifest_path} (ownership manifest)")
        if not changes and not add_manifest:
            print("  (none)")
        unchanged = data.get("unchanged", [])
        if not changes and data.get("preview_state") == "no_changes":
            print(f"Resources already current: {len(unchanged)}")
        preserved = data.get("preserved", {})
        if preserved.get("harnesses"):
            print(f"Harnesses preserved: {', '.join(preserved['harnesses'])}")
        if data.get("preview_only") and (changes or add_manifest):
            print("Next step: rerun this command with --execute to apply the listed changes.")
        elif data.get("execution") in ("unconfirmed", "rollback_unconfirmed"):
            print("Next step: inspect the target and use the matching 'olympus config recover' command before retrying.")
        elif data.get("execution") == "rollback_confirmed":
            print("Next step: review the reported failure, then rerun the preview before deciding whether to retry.")
        elif response.get("issues") and data.get("preview_only"):
            print("Next step: resolve the listed blockers and rerun the preview; no target writes were made.")
        elif response.get("issues") and data.get("execution") == "not_started":
            print("Next step: resolve the listed blocker; execution did not start.")
        elif response.get("issues"):
            print("Next step: resolve the listed blocker and rerun the preview before applying.")
        elif result == "no_changes":
            print("Next step: none; the target is already current.")
    elif operation in ("doctor", "status"):
        state = data.get("installation_state")
        if state:
            print(f"Installation: {state}")
        integrity = data.get("integrity")
        if integrity:
            print(f"Integrity: {integrity}" + (" (metadata only; not verified)" if operation == "status" else ""))
        harnesses = data.get("harnesses", {})
        if isinstance(harnesses, dict):
            for name, item in harnesses.items():
                if isinstance(item, dict):
                    state = item.get("state", "unknown")
                    if operation == "status":
                        state += f"; integrity {item.get('integrity', 'unverified')}"
                    print(f"{name}: {state}")
                else:
                    print(f"{name}: {item}")
        verification = data.get("verification", {})
        if verification:
            print(f"Verification: {verification.get('state', 'unknown')}")
        user_configuration = data.get("user_configuration", {})
        if user_configuration:
            print(f"User configuration: {user_configuration.get('state', 'unknown')}")
        if data.get("recorded_version"):
            print(f"Recorded version: {data['recorded_version']}")
        if operation == "status":
            print("Next step: run 'olympus doctor' to verify installation integrity.")
        elif not response.get("issues"):
            print("Next step: none; no repair is needed." if result == "ok"
                  else "Next step: review the installation state before changing it.")
    elif setter:
        print("No setting change confirmed.")
    elif operation in ("install", "uninstall"):
        if data.get("engine"):
            print(f"Native engine: {data.get('state', data['engine'])}")
        if data.get("effects"):
            effects = {
                "none_confirmed": "No effects confirmed.",
                "unconfirmed_until_native_result": "Unconfirmed until the native engine returns.",
                "target_read_only_preview; temporary/cache effects may remain":
                    "Target was not changed; temporary/cache effects may remain.",
                "unconfirmed; descendant processes may continue":
                    "Effects are unconfirmed; descendant processes may continue.",
                "unconfirmed_after_native_failure": "Effects are unconfirmed after native failure.",
                "native_engine_confirmed_success": "Native engine confirmed success.",
                "global harness removed; CLI cleanup failed":
                    "Global resources were removed, but CLI PATH cleanup failed.",
            }.get(data["effects"], data["effects"])
            print(f"Effects: {effects}")
        if migration := data.get("migration"):
            print(f"Previous installation: {migration['source']} ({migration['state']})")
            print(f"Olympus profile: {migration['destination']}")
        if data.get("installation_state") and result != "preview":
            print(f"Installation: {data['installation_state']}")
        _emit_native_output_summary(data)
        if data.get("native_stderr"):
            print(data["native_stderr"].rstrip(), file=sys.stderr)
        if result == "preview":
            print("Next step: review the native plan, then rerun with --execute to apply it.")
        elif result == "ok" and operation == "install":
            print("Next step: run 'olympus doctor' to verify the installation.")
        elif result == "ok":
            print("Global resources removed; the uv-managed CLI is unchanged.")
        elif result == "blocked":
            print("Next step: resolve the listed blocker; no native engine was started.")
        elif result == "unconfirmed":
            print("Next step: inspect the selected installation and native output before retrying; effects are unconfirmed.")
        elif result == "failed":
            print("Next step: review the native diagnostic and resolve it before retrying.")
    elif operation == "config recover":
        recovery = data.get("recovery")
        if recovery:
            print(f"Recovery: {recovery}")
    else:
        for key, value in data.items():
            if value is None or isinstance(value, (str, int, float, bool)):
                print(f"{key}: {value}")

    _emit_issues(response)
    if operation == "doctor":
        for issue in response.get("issues", []):
            recommendation = _doctor_recommendation(issue.get("code"))
            scope = response.get("context", {}).get("scope")
            context = f" ({scope} scope)" if scope else ""
            print(f"Next step{context}: {recommendation}")
    elif operation == "config check" and response.get("issues"):
        print("Next step: reconcile source/output differences, then rerun 'olympus config check'.")


def emit(response: dict, as_json: bool, *, verbose: bool = False) -> None:
    if as_json:
        print(json.dumps(response, ensure_ascii=False))
        return
    if not verbose:
        _emit_human_summary(response)
        return
    print(f"{response['operation']}: {response['result']}")
    for key, value in response["context"].items():
        print(f"{key}: {value}")
    # Human presentation uses the same data objects as JSON, with no resolver.
    for key, value in response["data"].items():
        if key == "roles":
            for role in value:
                if "model" in role:
                    print(f"{role['role']} | {role['identity']} | model={role['model']} | effort={role['effort']} | "
                          f"model source={role['model_source']} | effort source={role['effort_source']}")
                else:
                    print(f"{role['role']} | {role['identity']} | family={role['family']} | effort={role['effort']} | "
                          f"opencode={role['models']['opencode']} ({role['representation']['opencode']})")
        elif key == "manual_edit_reminder" and response["operation"] == "config list":
            continue
        else:
            print(f"{key}: {json.dumps(value, ensure_ascii=False)}")
    if response["operation"] == "config list":
        print("Run 'olympus doctor' after manual edits.")
    _emit_issues(response)
    if response["operation"] == "doctor":
        for issue in response["issues"]:
            recommendation = _doctor_recommendation(issue.get("code"))
            scope = response.get("context", {}).get("scope")
            context = f" ({scope} scope)" if scope else ""
            print(f"next step{context}: {recommendation}")


def _model_edit_error_code(error) -> int:
    """Keep invalid requests distinct from source/dependency conflicts."""
    message = str(error)
    invalid_request_prefixes = (
        "Invalid proposed", "Invalid existing", "Unknown model family",
        "Unknown canonical role", "Family name must", "Role must",
        "At least one of family or effort", "Effort is not present",
        "Proposed family", "Proposed effort", "Model family has no canonical roles",
        "Unauthorized or missing TOML scalar path", "Only existing three-part",
    )
    return 2 if message.startswith(invalid_request_prefixes) else 3


def _batch_error_code(error, source_edit, *, recovery: bool = False) -> int:
    if isinstance(error, source_edit.BatchConflict):
        return 3
    if isinstance(error, source_edit.BatchBlocked):
        message = str(error).lower()
        if ("unconfirmed" in message or "could not be confirmed" in message
                or "committed but post-commit" in message
                or "cannot remove verified batch temporary" in message
                or "cannot remove nonempty or changed batch directory" in message
                or "cannot remove empty pending scratch" in message
                or "pending scratch gained unenumerated resources" in message):
            return 4
        if recovery:
            confirmed_blockers = (
                "recovery requires the existing stable lock", "pending scratch",
                "batch record", "unsupported batch", "batch read_set", "batch target",
                "batch backup/staged", "required batch backup/staged", "missing batch resource",
                "unsafe source-relative path", "unsafe", "cannot inspect", "cannot enumerate",
                "cannot validate canonical renderer", "different canonical source",
            )
            if not any(marker in message for marker in confirmed_blockers):
                # Recovery may have restored some targets or partially cleaned
                # a terminal batch before an operational error. Do not flatten
                # that outcome into a confirmed blocked/no-change result.
                return 4
        return 3
    if isinstance(error, source_edit.BatchError):
        return 1  # The transaction reports this only after a confirmed rollback.
    if isinstance(error, source_edit.LockIdentityError):
        return 4
    if isinstance(error, source_edit.LockError):
        return 3
    return 1


def _adopt_preview(response: dict, preview: dict) -> None:
    response.clear()
    response.update(preview)


def _run_model_edit(source: Path, args, response: dict) -> int:
    # Both modules are intentionally imported only after argparse and source
    # context validation. TOML Kit itself remains lazy inside model_edit.
    package_resources = _package_resources()
    if not args.dry_run and package_resources.is_materialized_source(source):
        raise CLIError(
            "Bundled wheel resources are read-only; pass --source with a canonical checkout to edit model intent.",
            3,
        )
    from . import model_edit, source_edit

    try:
        if args.command == "models":
            candidate = model_edit._build_set_family_candidate(
                source, args.family, args.opencode,
            )
        else:
            if args.family is None and args.effort is None:
                raise CLIError("agents set-model requires --family and/or --effort", 2)
            candidate = model_edit._build_set_role_candidate(
                source, args.role, family=args.family, effort=args.effort,
            )
    except model_edit.ModelEditError as error:
        raise CLIError(str(error), _model_edit_error_code(error)) from error

    preview = dict(candidate.preview)
    preview_context = dict(preview["context"])
    if (source / ".olympus-cli-edit").exists():
        preview_context["source_edit"] = "unconfirmed; explicit recovery required"
    preview["context"] = preview_context
    _adopt_preview(response, preview)

    if args.dry_run:
        if args.json:
            print(json.dumps(response, ensure_ascii=False))
        else:
            print(model_edit._format_preview_human(preview, verbose=args.verbose))
        return 0

    # Execution is the explicit command without --dry-run. Show the exact
    # candidate before staging or replacing any target; no extra prompt.
    print("Execution preview (not yet applied):")
    print(model_edit._format_preview_human(preview, verbose=args.verbose, executing=True))
    try:
        prepared = source_edit._prepare_batch(candidate)
        if prepared is None:
            response["result"] = "no_changes"
            print("execution: no_changes")
            return 0
        result = source_edit._commit_batch(prepared)
        if result != "committed":
            response["result"] = "unconfirmed"
            raise CLIError(f"Batch returned unexpected execution state: {result}", 4)
    except source_edit.BatchError as error:
        code = _batch_error_code(error, source_edit)
        response["result"] = {1: "failed", 3: "blocked", 4: "unconfirmed"}[code]
        raise CLIError(str(error), code) from error
    except source_edit.LockError as error:
        code = _batch_error_code(error, source_edit)
        response["result"] = "unconfirmed" if code == 4 else "blocked"
        raise CLIError(str(error), code) from error
    print("execution: committed")
    return 0


def _run_recovery(source: Path, response: dict) -> int:
    # Recovery is stdlib-only and acquires the existing stable lock before its
    # implementation inspects the record, backups, or targets.
    from . import source_edit

    try:
        result = source_edit._recover_batch(source)
    except source_edit.BatchError as error:
        code = _batch_error_code(error, source_edit, recovery=True)
        response["result"] = {1: "failed", 3: "blocked", 4: "unconfirmed"}[code]
        raise CLIError(str(error), code) from error
    except source_edit.LockError as error:
        code = _batch_error_code(error, source_edit, recovery=True)
        response["result"] = "unconfirmed" if code == 4 else "blocked"
        raise CLIError(str(error), code) from error
    response["operation"] = "config recover"
    response["result"] = "no_changes" if result == "no_changes" else "ok"
    response["data"] = {"recovery": result}
    print(f"config recover: {result}")
    print(f"source: {source}")
    return 0


def _run_project_recovery(source: Path, args, response: dict, *, verbose: bool = False) -> int:
    from . import config_apply, config_apply_transaction
    from . import source_edit

    response["operation"] = "config recover"
    response["context"] = {"source": str(source), "kind": "project_apply_recovery", "scope": "project"}
    if args.harness is not None:
        raise CLIError("--harness is available only with --scope global for config recovery.", 2)
    if args.scope == "global":
        raise CLIError("Global config recovery is unavailable.", 3)
    if args.scope != "project" or args.target is None or not args.target.is_absolute():
        raise CLIError("Project recovery requires --scope project --target <absolute-worktree-root>.", 2)
    target = config_apply._validate_target(source, args.target)
    response["context"]["target"] = str(target)
    try:
        result = config_apply_transaction.recover(target, source)
    except config_apply_transaction.TransactionError as error:
        response["result"] = {1: "failed", 3: "blocked", 4: "unconfirmed"}.get(error.code, "failed")
        response["issues"] = [{"code": response["result"], "message": str(error)}]
        emit(response, False, verbose=verbose)
        return error.code
    except (OSError, UnicodeError, source_edit.BatchError, source_edit.LockError) as error:
        response["result"] = "unconfirmed"
        response["issues"] = [{"code": "unconfirmed", "message": str(error)}]
        emit(response, False, verbose=verbose)
        return 4
    response["result"] = "no_changes" if result == "no_changes" else "ok"
    response["data"] = {"recovery": result}
    print(f"config recover: {result}")
    print(f"target: {target}")
    return 0


def _run_global_recovery(source: Path, args, response: dict) -> int:
    from . import global_apply

    args.harness = args.harness or "opencode"
    return global_apply.recover(source, args, response, load_renderer=load_renderer)


def main(argv: list[str] | None = None) -> int:
    if sys.platform == "win32" and argv is None:
        from . import live_update
        try:
            status = live_update.dispatch()
        except (OSError, RuntimeError, ValueError) as error:
            print(f"Cannot select Olympus release: {error}", file=sys.stderr)
            return 4
        if status is not None:
            return status
    from .models_catalog import warning_scope

    # Keep the notice scope local to this command, including its nested checks.
    with warning_scope():
        return _main(argv)


def _main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    if arguments == ["--_completion-query-v1"]:
        return _completion_query([])
    completion_shell = _completion_registration(arguments)
    if completion_shell is not None:
        print(_COMPLETION_POWERSHELL if completion_shell == "powershell" else _COMPLETION_BASH)
        return 0
    response = {"schema_version": 1, "operation": "arguments", "result": "ok",
                "context": {}, "data": {}, "issues": []}
    as_json = "--json" in arguments
    verbose = False

    def output(payload: dict, json_output: bool) -> None:
        emit(payload, json_output, verbose=verbose)
        if payload.get("operation") == "doctor" and not json_output:
            from .models_catalog import unknown_models

            if unknown_models():
                print("\nRefresh the model catalog manually from Models.dev:\n  olympus model refresh")

    try:
        cli_parser = parser()
        args = cli_parser.parse_args(arguments)
        if not arguments or args.check:
            if arguments and arguments != ["--check"]:
                raise CLIError("--check must be used on its own", 2)
            from .harnesses.opencode import native_session
            response["operation"] = "launch"
            return native_session.run(args.check)
        verbose = args.verbose
        if args.version and args.command:
            raise CLIError("--version cannot be combined with a command", 2)
        if not args.version and not args.command:
            cli_parser.error("a command is required")
        operation = "version" if args.version else " ".join(filter(None, (
            args.command, getattr(args, "role_action", None) if args.command in _ROLE_NAMES
            else getattr(args, "action", None),
        )))
        response["operation"] = operation
        reset = operation == "config reset" or getattr(args, "role_action", None) in ("reset-model", "reset-effort")
        if reset and args.scope is None:
            raise CLIError("Explicit global scope required. Add --scope global.", 2)
        if operation in ("models set-family", "agents set-model") and args.json and not args.dry_run:
            raise CLIError("--json for model edits requires --dry-run", 2)
        if operation == "config apply" and args.json and args.execute and args.scope != "global":
            raise CLIError("--json for config apply requires --dry-run", 2)
        if args.command == "agents" and args.action == "set-model" and args.family is None and args.effort is None:
            raise CLIError("agents set-model requires --family and/or --effort", 2)
        if args.command == "help" and args.source is None:
            print(_command_help(cli_parser, args.topic), end="")
            return 0
        if args.command == "opencode":
            from .harnesses.opencode import inventory
            if (args.effect == "delegate") != (args.to is not None):
                raise CLIError("Use --to with --effect delegate only. Name the intended specialist.", 2)
            return inventory.run(args)
        if args.command == "codex":
            from .harnesses.codex import project
            for flag in ("--target", "--source", "--host", "--evidence", "--candidate", "--read", "--recipient", "--task", "--budget"):
                if sum(item.split("=", 1)[0] == flag for item in arguments) > 1:
                    raise CLIError(f"Repeated {flag} is ambiguous.", 2)
            if (args.kael_skill or args.kael_default) and args.action != "install":
                raise CLIError("Use --kael-skill or --default with install only. Later actions use the manifest.", 2)
            if args.global_scope:
                if (args.action not in ("install", "doctor", "profiles", "update", "rollback", "uninstall")
                        or (args.action == "install" and not args.kael_default)
                        or any(v is not None for v in (args.target, args.host, args.evidence, args.candidate))):
                    raise CLIError("Use install --global --default or manage it with --global alone.", 2)
                args.target = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
            account = args.action in ("login", "logout")
            if args.target is None and (args.kael_skill or args.kael_default or args.action in (
                    "doctor", "profiles", "integrations", "update", "rollback", "uninstall")):
                here = Path.cwd()
                if not ((here / ".git").exists() or (here / project.STATE).is_file()
                        or (here / ".evospec/codex-resources.json").is_file()):
                    raise CLIError("Run at the project root or supply an absolute --target.", 2)
                args.target = here
            if not account and args.target is None:
                raise CLIError("--target is required for this Codex action.", 2)
            if args.budget is not None and args.action != "work":
                raise CLIError("--budget is only available for codex work.", 2)
            if args.action == "assess":
                from .harnesses.codex import scope
                if args.run or args.execute or args.evidence or args.read or args.recipient or args.candidate:
                    raise CLIError("Assessment is offline. Use --task, --host and one scoped file.", 2)
                return scope.run(args, load_renderer(source_root(args.source)))
            if args.action != "work" and (args.run or args.file or args.new or args.context or args.task is not None):
                raise CLIError("Task options are only available for codex work.", 2)
            if args.action == "work" or account:
                if any(x is not None for x in (args.host, args.evidence, args.candidate, args.read, args.recipient)):
                    raise CLIError("Don't mix project management and Codex task options.", 2)
                if account and (args.target is not None or (args.execute and args.json)):
                    raise CLIError("Use codex login or logout without a target or interactive JSON.", 2)
                if not account and args.execute:
                    raise CLIError("Use --run to start a Codex task. This consumes subscription quota.", 2)
                from .harnesses.codex import work
                source = source_root(args.source)
                return work.run(args, source, load_renderer(source))
            if args.execute and args.action in ("doctor", "profiles", "integrations"):
                raise CLIError("Doctor, profiles and integrations are read-only.", 2)
            if (args.evidence is not None or args.candidate is not None) and args.action not in ("doctor", "integrations"):
                raise CLIError("Evidence is only supported by codex doctor and integrations.", 2)
            if args.action == "integrations" and args.host is not None:
                raise CLIError("Use --evidence for integrations. Supply --host to doctor instead.", 2)
            if args.read or args.recipient:
                if args.action != "integrations" or not (args.read and args.recipient and args.evidence):
                    raise CLIError("Use codex integrations with --read, --recipient and --evidence.", 2)
            source = source_root(args.source)
            return project.run(args, source, load_renderer(source))
        if operation in ("version", "update"):
            selected = source_root(args.source) if args.source is not None else None
            if operation == "version":
                return _version_result(selected, bool(args.json))
            if args.execute and selected is not None:
                raise CLIError("Use the installed olympus update --execute without --source.", 2)
            if args.wait is not None:
                if not args.execute or os.name != "nt" or not 1 <= args.wait <= 86400:
                    raise CLIError("--wait requires update --execute on Windows and 1 to 86400 seconds.", 2)
            return _update_result(selected, bool(args.json), execute=args.execute, wait=args.wait or 0)
        from . import models_catalog

        if operation == "model refresh":
            try:
                path, catalog, captured = models_catalog.refresh_catalog()
            except models_catalog.CatalogError as error:
                response["result"] = "failed"
                response["issues"] = [{"code": "model_refresh_failed", "message": str(error)}]
                output(response, as_json)
                return 1
            response["data"] = {"catalog_path": str(path), "model_count": catalog["model_count"],
                                "captured_utc": captured.isoformat()}
            output(response, as_json)
            return 0
        if operation in ("doctor", "install") or getattr(args, "role_action", None) in ("set-model", "set-effort"):
            models_catalog.enable_lazy_refresh()
        if args.command == "install" and args.force and args.dry_run:
            raise CLIError("--force cannot be combined with --dry-run", 2)
        if args.command == "install" and args.migrate_from is not None:
            if args.force or not (args.dry_run or args.execute):
                raise CLIError("--migrate-from requires --dry-run or --execute and cannot be forced", 2)
        source = recovery_source_root(args.source) if operation == "config recover" else source_root(args.source)
        response["context"] = {"source": str(source), "kind": "canonical_source"}
        if operation != "config recover" and (source / ".olympus-cli-edit").exists():
            response["context"]["source_edit"] = "unconfirmed; not repaired"
        if args.command == "help":
            print(_command_help(cli_parser, args.topic), end="")
            return 0
        if args.command == "profiles":
            options = (args.codex_target, args.codex_host, args.codex_previous,
                       args.codex_evidence, args.codex_candidate)
            if args.saved is not None and args.profile:
                raise CLIError("Use --saved alone, without a preset, list or restore.", 2)
            if args.saved is None and (args.execute or args.dry_run) and args.profile in (None, "list"):
                raise CLIError("Use --execute or --dry-run with a named OpenCode preset.", 2)
            if args.profile or args.saved is not None:
                if args.web or args.no_browser or args.sandbox or any(value is not None for value in options):
                    raise CLIError("Studio options cannot be combined with a model preset or list.", 2)
                response["data"] = _profile_result(source, args.profile, args.execute, args.saved)
                output(response, args.json)
                return 0
        if args.command in ("ui", "studio", "profiles"):
            if args.json:
                raise CLIError("Studio does not support --json.", 2)
            if args.source is not None:
                raise CLIError("Studio manages the installed global team. Omit --source.", 2)
            from . import studio_web
            if args.command == "profiles" and any(value is not None for value in options):
                for flag in ("--codex-target", "--codex-host", "--codex-previous",
                             "--codex-evidence", "--codex-candidate"):
                    if sum(item.split("=", 1)[0] == flag for item in arguments) > 1:
                        raise CLIError(f"Repeated {flag} is ambiguous.", 2)
                if (args.sandbox or not args.codex_target or not args.codex_target.is_absolute()
                        or not args.codex_host or (args.codex_evidence is None) != (args.codex_candidate is None)):
                    raise CLIError("Use an absolute --codex-target with --codex-host outside sandbox. "
                                   "Evidence requires a candidate.", 2)
                return studio_web.launch(source, sandbox=False, browser=not args.no_browser, codex=options)
            return studio_web.launch(source, sandbox=args.sandbox, browser=not args.no_browser)
        if args.command == "completion":
            print(_COMPLETION_POWERSHELL if args.shell == "powershell" else _COMPLETION_BASH)
            return 0
        if args.command == "agents" and args.action == "list":
            from . import user_config

            scope, target = user_config.select_scope(source, args.scope, args.target)
            rows = user_config.effective_roles(source, scope, target)
            response["data"] = {"scope": scope, "target": str(target) if target else None, "roles": rows}
            response["result"] = "ok"
            output(response, args.json)
            return 0
        if args.command == "config" and args.action == "list":
            from . import user_config

            scope, target = user_config.select_scope(source, args.scope, args.target)
            historical_root = (
                _verify_historical_list_installation(source) if scope == "global" else None
            )
            listing = user_config.config_listing(source, scope, target)
            if historical_root is not None:
                expected_paths = {
                    row["role"]: str(
                        (historical_root / "agents" / f"{row['role']}.md").resolve()
                    )
                    for row in listing["roles"]
                }
                if listing["managed_agent_paths"] != expected_paths:
                    raise CLIError(
                        "Global installation root changed during historical list verification.", 3,
                    )
            response["data"] = listing
            response["result"] = "ok"
            output(response, as_json)
            return 0
        if args.command == "config" and args.action == "set-max-parallel":
            if not 1 <= args.value <= 20:
                raise CLIError("max-parallel must be an integer from 1 to 20.", 2)
            from . import user_config

            path, applied = user_config.set_max_children(source, args.value)
            response["data"] = {"max_children": args.value, "scope": "global",
                                "preference_scope": "global", "source": str(path),
                                "installed_agent_updated": applied}
            response["result"] = "ok"
            output(response, False)
            return 0
        if args.command == "config" and args.action in ("enable-extension", "disable-extension"):
            from . import user_config

            enabled = args.action == "enable-extension"
            path, installed, changed = user_config.set_extension(source, args.extension_id, enabled)
            response["data"] = {
                "extension": args.extension_id, "enabled": enabled, "changed": changed,
                "scope": "global", "preference_scope": "global", "source": str(path),
                "installed_agent_updated": installed,
            }
            response["result"] = "ok"
            output(response, as_json)
            return 0
        if reset:
            from . import user_config

            if operation == "config reset":
                mode, role = ("models" if args.models else "all"), None
            else:
                mode, role = args.role_action.removeprefix("reset-"), args.command
            response["context"].update({"scope": args.scope, "harness": args.harness})
            response["data"]["removed_preferences"] = user_config.reset_global(source, mode, role)
            output(response, False)
            return 0
        if args.command in _ROLE_NAMES and args.role_action in ("set-model", "set-effort"):
            from . import user_config

            field = "model" if args.role_action == "set-model" else "effort"
            value = args.model_id if field == "model" else args.effort
            scope, target = user_config.select_scope(source, args.scope, args.target)
            path, applied = user_config.set_override(source, args.command, field, value, scope, target)
            response["data"] = {"role": args.command, field: value, "scope": scope,
                                 "target": str(target) if target else None,
                                 "source": str(path), "installed_agent_updated": applied}
            response["result"] = "ok"
            output(response, False)
            return 0
        if response["operation"] in ("models list", "config check"):
            harness = getattr(args, "harness", "opencode")
            response["context"]["harness"] = harness
            response["data"], response["issues"] = source_query(source, response["operation"], harness)
            if response["issues"]:
                response["result"] = "failed"
            output(response, as_json)
            return 1 if response["issues"] else 0
        if response["operation"] in ("models set-family", "agents set-model"):
            return _run_model_edit(source, args, response)
        if response["operation"] == "config recover":
            if args.scope == "global":
                code = _run_global_recovery(source, args, response)
                output(response, as_json)
                return code
            if args.scope is not None or args.target is not None:
                return _run_project_recovery(source, args, response, verbose=verbose)
            if args.harness is not None:
                raise CLIError("--harness requires --scope global for config recovery.", 2)
            return _run_recovery(source, response)
        if response["operation"] == "config apply":
            from . import config_apply

            if args.scope == "global":
                if args.execute:
                    from . import global_apply

                    code = global_apply.execute(
                        source, args, response, source_query=source_query,
                        load_renderer=load_renderer, release_version=release_version,
                        assignment_query=model_assignments,
                    )
                else:
                    from . import global_readonly

                    code = global_readonly.inspect(
                        source, args, response, source_query=source_query,
                        load_renderer=load_renderer, release_version=release_version,
                        assignment_query=model_assignments, operation="config apply",
                    )
                output(response, as_json)
                return code

            if args.execute:
                return config_apply.execute(
                    source, args, response, source_query=source_query,
                    load_renderer=load_renderer, release_version=release_version,
                    assignment_query=model_assignments, verbose=verbose,
                )
            code = config_apply.preview(source, args, response, source_query=source_query,
                                        load_renderer=load_renderer, release_version=release_version,
                                        assignment_query=model_assignments)
            config_apply.emit_preview(response, as_json, verbose=verbose)
            return code
        if response["operation"] == "doctor":
            from . import doctor
            from . import user_config
            from .models_catalog import CatalogError

            if args.scope == "global" and args.target is not None:
                raise CLIError("--target is available only with project scope.", 2)
            if args.scope is None and args.target is None:
                try:
                    args.target = user_config._managed_project(source, for_diagnostics=True)
                except user_config.UserConfigError as error:
                    response["result"] = "failed"
                    response["issues"] = [{"code": "invalid_user_configuration", "message": str(error)}]
                    output(response, as_json)
                    return 1
                args.scope = "project" if args.target is not None else "global"
            check_user_configuration = args.scope == "global"
            if not check_user_configuration:
                args.scope = "project"
                if args.target is not None:
                    from . import config_apply

                    try:
                        target = config_apply._validate_target(source, args.target)
                        record, _, blockers = config_apply._manifest_record(target)
                        check_user_configuration = (
                            not blockers and record is not None and "opencode" in record.installed_harnesses
                        )
                        if check_user_configuration:
                            args.target = target
                    except (config_apply.PreviewFault, OSError, RuntimeError):
                        check_user_configuration = False

            try:
                user_configuration = (
                    user_config.diagnose(source, args.scope, args.target) if check_user_configuration else None
                )
            except (user_config.UserConfigError, CatalogError) as error:
                response["result"] = "failed"
                response["issues"] = [{"code": "invalid_user_configuration", "message": str(error)}]
                output(response, as_json)
                return 1

            if args.scope == "global":
                from . import global_readonly

                code = global_readonly.inspect(
                    source, args, response, source_query=_doctor_source_query,
                    load_renderer=load_renderer, release_version=release_version,
                    assignment_query=model_assignments, operation="doctor",
                )
                if user_configuration is not None:
                    response["data"]["user_configuration"] = user_configuration
                output(response, as_json)
                return code

            code = doctor.diagnose(source, args, response, source_version=release_version(source),
                                   source_query=_doctor_source_query)
            if user_configuration is not None:
                response["data"]["user_configuration"] = user_configuration
            output(response, as_json)
            return code
        if response["operation"] in ("install", "uninstall"):
            from . import install_routing

            if response["operation"] == "install":
                # Refresh before the offline native engine reads the same user cache.
                models_catalog.select_catalog(source)
                from . import user_config

                try:
                    config = user_config.read_config(source)
                except (user_config.UserConfigError, models_catalog.CatalogError):
                    # The installer remains authoritative for invalid preferences.
                    pass
                else:
                    for override in config["overrides"].values():
                        if "model" in override:
                            models_catalog.select_catalog(source, override["model"])
            return install_routing.run(source, args, response, emit=output, as_json=as_json)
        code = installation_status(source, args, response)
        output(response, as_json)
        return code
    except CLIError as error:
        if error.code == 3:
            response["result"] = "blocked"
        elif error.code == 4:
            response["result"] = "unconfirmed"
        else:
            response["result"] = "failed"
        response["issues"].append({
            "code": "invalid_arguments" if error.code == 2 else "query_failed",
            "message": str(error),
        })
        output(response, as_json)
        return error.code
    except ValueError as error:
        response["result"] = "failed"
        response["issues"].append({"code": "configuration_invalid", "message": str(error)})
        output(response, as_json)
        return 1
    except (OSError, UnicodeError) as error:
        response["result"] = "failed"
        response["issues"].append({"code": "read_failed", "message": str(error)})
        output(response, as_json)
        return 1
    except KeyboardInterrupt:
        code = 4
        response["result"] = "unconfirmed"
        message = "Operation interrupted; inspect/recover pending source-edit state explicitly."
        if response.get("operation") == "config apply":
            args = locals().get("args", None)
            if getattr(args, "scope", None) == "global":
                response["data"].update({"preview_only": False, "execution": "unconfirmed"})
                message = ("Global OpenCode config apply interrupted; inspect and explicitly recover the pending state "
                           "with config recover --scope global --harness opencode.")
            else:
                target = str(getattr(args, "target", "unknown"))
                message = ("Project config apply interrupted; inspect and explicitly recover the pending project state "
                           f"with config recover --scope project --target {target}.")
        elif locals().get("reset", False) or response.get("operation") == "profiles":
            message = ("Global OpenCode preference change interrupted. Inspect pending state with "
                       "olympus config recover --scope global --harness opencode.")
        elif response.get("operation") in ("install", "uninstall"):
            if response.get("data", {}).get("engine", "not_started") == "not_started":
                code = 3
                response["result"] = "blocked"
                response["data"].update({"state": "not_started", "effects": "none_confirmed"})
                message = "Install/uninstall preflight was interrupted; no native engine was started."
            else:
                response["data"].update({
                    "state": "unconfirmed",
                    "effects": "unconfirmed; descendant processes may continue",
                })
                message = "Native install/uninstall was interrupted; effects are unconfirmed. Inspect the selected installation before retrying."
        response["issues"].append({
            "code": "unconfirmed" if code == 4 else "preflight_interrupted",
            "message": message,
        })
        output(response, as_json)
        return code


if __name__ == "__main__":
    raise SystemExit(main())
