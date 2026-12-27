"""Loopback-only Studio preview. One foreground CLI process owns one session."""
from __future__ import annotations

from argparse import Namespace
import json
import os
import secrets
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

from . import cli, profiles, studio_bridge as bridge, user_config
from .project_version import read_project_version

ACTIONS = frozenset({"load", "catalog", "check", "validate", "save", "delete", "apply"})
MIME = {".js": "text/javascript", ".css": "text/css", ".png": "image/png", ".svg": "image/svg+xml"}
LIMIT = 256 * 1024


def build_ui(source: Path, work: Path) -> Path:
    """Build only the React client. Never serve a checkout or reuse a stale dist."""
    node = shutil.which("node")
    if not node:
        raise cli.CLIError("Web Preview requires Node.js 24+ and npm on PATH.", 1)
    root = source if (source / "studio/index.html").is_file() else Path(__file__).parent / "source"
    app = root / "studio"
    vite = Path("node_modules/vite/bin/vite.js")
    if not (app / vite).is_file():
        npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
        if not npm:
            raise cli.CLIError("Web Preview requires npm to prepare the React client.", 1)
        # Install in a private directory, never in site-packages or the user's project.
        for name in ("studio/package.json", "studio/package-lock.json", "studio/index.html",
                     "studio/logo.svg", "studio/tsconfig.json", "studio/src/api.ts",
                     "studio/src/i18n.ts", "studio/src/main.tsx", "studio/src/style.css", "docs/assets/olympus-cover.png"):
            target = work / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / name, target)
        app = work / "studio"
        print("Preparing Studio web dependencies with npm…", flush=True)
        subprocess.run([npm, "ci", "--prefer-offline", "--ignore-scripts", "--no-audit", "--no-fund", "--include=dev"],
                       cwd=app, check=True, timeout=240, stdout=subprocess.DEVNULL)
    dist = work / "web"
    subprocess.run([node, str(vite), "build", "--outDir", str(dist), "--logLevel", "error"],
                   cwd=app, timeout=90, check=True)
    return dist


class Sandbox:
    """Use real validation and library edits, but simulate the active six assignments."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.current = None
        self.previous = None

    def __call__(self, source, request):
        with user_config.preview_home(self.folder):
            return self.dispatch(source, request)

    def dispatch(self, source, request):
        action = request["action"]
        if action == "catalog":
            return bridge.offline_catalog(source)
        if action == "check":
            return {"installed": read_project_version(source), "status": "offline"}
        if action == "validate":
            return profiles.validate(source, request["team"])
        library = profiles.Library(source)
        if self.current is None:
            self.current = profiles.current(source)
        if action != "load":
            bridge.edit_library(library, request)
        templates = profiles.templates(source, library.saved)
        if action == "apply":
            if self.current != request["previous"]:
                raise ValueError("El equipo cambió. Recarga los perfiles.")
            profiles.validate(source, request["team"])
            if self.current != request["team"]:
                self.previous, self.current = self.current, request["team"]
        return {"templates": templates, "saved": library.saved, "current": self.current,
                "previous": self.previous,
                "revision": bridge.revision(library), "extensions": [], "limit": 6,
                "installed": read_project_version(source)}


class CodexSession:
    """One operator-selected project. The browser cannot provide paths, teams or commands."""

    def __init__(self, sandbox, options):
        self.pending = None
        if sandbox is not None:
            if options:
                raise ValueError("Sandbox cannot use real project settings")
            target = sandbox.folder / "codex-project"
            target.mkdir()
            host = sandbox.folder / "codex-host.toml"
            host.write_text('trusted_root = true\ndiscovery = true\nlaunch_dir = "."\n'
                            'project_doc_max_bytes = 32768\n[models]\ngpt-6-luna = ["low","medium","high"]\n',
                            encoding="utf-8")
            options = (target, host, None, None, None)
        self.options = options
        self.sandbox = sandbox is not None

    def dispatch(self, source, request):
        from .harnesses.codex import project
        from .harnesses.codex.integrations import EvidenceError

        previous, self.pending = self.pending, None
        op = request["action"]
        required = {"action", "platform"}
        if op == "preview":
            required.add("operation")
        elif op == "commit":
            required.add("ticket")
        elif op == "cancel" and set(request) == required:
            return True
        elif op != "load":
            raise ValueError("Unknown Codex action")
        if set(request) != required:
            raise ValueError("Invalid Codex request")
        renderer = cli.load_renderer(source)
        result = {"model": "gpt-6-luna", "efforts": renderer.EXPERIMENTAL_EFFORTS,
                  "target": None, "installed": False, "rollback": False, "integrations": {}}
        if not self.options:
            if op != "load":
                raise ValueError("No project selected")
            return result
        target, host, prior, evidence, candidate = self.options
        result["target"] = target.name if self.sandbox else str(target)
        if not self.sandbox:
            config = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config")
            for protected in (user_config.config_path().parent, config / "opencode",
                              Path(os.getenv("OLYMPUS_OPENCODE_CONFIG_DIR") or config / "olympus" / "opencode"),
                              Path(os.getenv("OPENCODE_CONFIG_DIR") or config / "opencode")):
                if renderer._paths_overlap(target.resolve(), protected.resolve()):
                    raise ValueError("Overlapping OpenCode configuration")
        args = Namespace(target=target, host=host, evidence=evidence, candidate=candidate, read=None)
        try:
            info = {}
            args.action = "integrations"
            project.plan(args, source, renderer, info)
            result.update(installed=bool(info["owned"]), rollback=bool(prior and info["rollback_available"]),
                          integrations=info["integrations"], needsPrevious=bool(not prior and info["rollback_available"]))
            if op == "load":
                args.action = "update" if result["installed"] else "install"
                status = {}
                try:
                    project.plan(args, source, renderer, status)
                    result["compatible"] = True
                    result["matches"] = status["matches_source"]
                except (project.Blocked, renderer.RenderError, OSError, ValueError):
                    result["compatible"] = False
                return result
            if op == "commit":
                if not previous or request["ticket"] != previous[0]:
                    raise ValueError("Expired preview")
                operation = previous[1]
            else:
                operation = request["operation"]
            if operation == "rollback" and result["rollback"]:
                source = cli.source_root(prior)
                renderer = cli.load_renderer(source)
            elif operation not in (("update", "uninstall") if result["installed"] else ("install",)):
                raise ValueError("Unsupported Codex operation")
            args.action = operation
            report = {}
            prepared = project.plan(args, source, renderer, report)
            if op == "commit":
                if prepared != previous[2]:
                    raise ValueError("Stale Codex preview")
                project.commit(target, prepared, renderer)
                return True
            ticket = secrets.token_urlsafe(24)
            self.pending = (ticket, operation, prepared)
            return {"ticket": ticket, "changes": report["changes"], "target": result["target"]}
        except (project.Blocked, EvidenceError, renderer.RenderError, OSError, AttributeError) as error:
            raise ValueError("Codex preflight or publication failed") from error


class Preview(ThreadingHTTPServer):
    # Wait for in-flight edits before deleting session files.
    daemon_threads = False
    allow_reuse_address = False

    def __init__(self, source: Path, dist: Path, sandbox: Sandbox | None, codex=None):
        self.token = secrets.token_urlsafe(32)
        self.lock = threading.Lock()
        self.progress = None
        self.last_use = time.monotonic()
        self.closed = threading.Event()
        self.source = source
        self.codex = CodexSession(sandbox, codex)
        self.platform = "codex" if codex else "opencode"
        self.sandbox = sandbox is not None
        self.dispatch = sandbox if self.sandbox else bridge.dispatch
        mode = "sandbox" if sandbox else "global"
        index = (dist / "index.html").read_text(encoding="utf-8")
        index = index.replace("<html ", f'<html data-preview="{mode}" ', 1)
        if codex:
            index = index.replace("<html ", '<html data-platform="codex" ', 1)
        self.files = {"/": ("text/html; charset=utf-8", index.encode())}
        for path in (dist / "assets").iterdir():
            if path.suffix in MIME and path.is_file() and not path.is_symlink():
                self.files["/assets/" + path.name] = (MIME[path.suffix], path.read_bytes())
        super().__init__(("127.0.0.1", 0), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = "http://" + self.host
        self.timeout = 0.5


def _apply(server, request, received):
    # Keep timing outside the journal. Only fixed stage names and elapsed ms
    # are observable. A disconnected client never causes a second dispatch.
    events = [("queued", received)]
    key = request.get("progress")
    if key is not None and (not isinstance(key, str) or not 1 <= len(key) <= 64):
        raise ValueError("Invalid progress ID")

    def mark(stage):
        events.append((stage, time.monotonic()))
        server.progress = (key, stage)

    mark("checkingTeam")
    token = user_config.settings_progress.set(mark)
    try:
        with cli.renderer_scope():
            return server.dispatch(server.source, request)
    finally:
        user_config.settings_progress.reset(token)
        server.progress = None
        end = time.monotonic()
        durations = [f"{stage}={round((until - start) * 1000)}"
                     for (stage, start), (_, until) in zip(events, events[1:] + [("", end)])]
        try:
            print("Studio apply (ms)", *durations, f"total={round((end - events[0][1]) * 1000)}",
                  file=sys.stderr, flush=True)
        except (OSError, ValueError):
            pass  # Logging cannot change the outcome of a committed edit.


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except ConnectionError:
            # The browser left during socket I/O. Never retry a response or a completed action.
            self.close_connection = True

    def log_message(self, *args):
        pass  # Never record URLs, credentials, or profile data.

    def reply(self, status, data=b"", mime="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; "
                         "style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.headers.get_all("Host") != [self.server.host]:
            return self.reply(403)
        asset = self.server.files.get(self.path)
        if not asset:
            return self.reply(404)
        self.reply(200, asset[1], asset[0])

    def do_POST(self):
        server = self.server
        auth = self.headers.get_all("Authorization", [])
        if (self.path != "/api" or self.headers.get_all("Host") != [server.host]
                or self.headers.get_all("Origin") != [server.origin] or len(auth) != 1
                or not auth[0].isascii() or not secrets.compare_digest(auth[0], "Bearer " + server.token)):
            return self.reply(403)
        lengths = self.headers.get_all("Content-Length", [])
        if (self.headers.get_all("Content-Type") != ["application/json"] or "Transfer-Encoding" in self.headers
                or len(lengths) != 1 or len(lengths[0]) > 8 or not lengths[0].isascii()
                or not lengths[0].isdigit() or not 0 < int(lengths[0]) <= LIMIT):
            return self.reply(400)
        try:
            raw = self.rfile.read(int(lengths[0]))
            if len(raw) != int(lengths[0]):
                return self.reply(400)
            request = json.loads(raw)
        except (ValueError, RecursionError):
            return self.reply(400)
        self.reply(*self._api_response(request))

    def _api_response(self, request) -> tuple[int, bytes]:
        # Map application errors before writing any bytes to the client.
        server = self.server
        try:
            if not isinstance(request, dict):
                return 400, b""
            # Authenticated read of one immutable snapshot. Never wait behind
            # the writer lock or expose a different tab's operation.
            if request.get("action") == "progress" and request.get("platform") == "opencode":
                if server.closed.is_set():
                    return 410, b""
                current = server.progress
                stage = current[1] if current and current[0] and current[0] == request.get("progress") else None
                return 200, json.dumps({"data": stage}).encode()
            received = time.monotonic()
            with server.lock:
                if server.closed.is_set():
                    return 410, b""
                if request == {"action": "close"}:
                    server.closed.set()
                    return 200, b'{"data":true}'
                server.last_use = time.monotonic()
                platform = request.get("platform", "opencode")
                if request.get("action") == "load" and platform in ("opencode", "codex"):
                    server.platform = platform
                    server.codex.pending = None
                if request == {"action": "resume", "platform": "opencode"}:
                    server.platform = "opencode"
                    server.codex.pending = None
                    data = True
                elif platform != server.platform:
                    return 422, b""
                elif platform == "codex":
                    data = server.codex.dispatch(server.source, request)
                elif platform == "opencode" and request.get("action") in ACTIONS:
                    if request["action"] == "apply" and not server.sandbox:
                        data = _apply(server, request, received)
                    else:
                        data = server.dispatch(server.source, request)
                else:
                    return 400, b""
            return 200, json.dumps({"data": data}).encode()
        except (KeyError, TypeError, AttributeError, RecursionError):
            return 400, b""
        except (ValueError, cli.CLIError):
            # The client localizes the status and action without exposing exception details.
            return 422, b""
        except (OSError, subprocess.SubprocessError, RuntimeError):
            return 500, b""


def launch(source: Path, *, sandbox: bool, browser: bool, codex=None) -> int:
    try:
        with TemporaryDirectory(prefix="olympus-web-") as tmp:
            work = Path(tmp).resolve()
            dist = build_ui(source, work)
            with Preview(source, dist, Sandbox(work) if sandbox else None, codex) as server:
                url = server.origin + "/#" + server.token
                mode = "Sandbox" if sandbox else "Codex project" if codex else "OpenCode global"
                print(f"Studio Web Preview · {mode} · "
                      "Ctrl+C to stop · 30 min idle timeout", flush=True)
                if not browser or not webbrowser.open(url):
                    print(url, flush=True)
                while not server.closed.is_set() and time.monotonic() - server.last_use < 1800:
                    server.handle_request()
    except KeyboardInterrupt:
        pass
    except subprocess.SubprocessError as error:
        raise cli.CLIError("Could not prepare Studio. Check Node.js, npm and access to the npm registry.", 1) from error
    return 0
