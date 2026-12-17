"""Loopback-only Studio preview. One foreground CLI process owns one session."""
from __future__ import annotations

import json
import os
import secrets
import shutil
import subprocess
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
                     "studio/src/main.tsx", "studio/src/style.css", "docs/assets/olympus-cover.png"):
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
        templates = profiles.templates(source)
        if self.current is None:
            self.current = templates[profiles.EFFICIENT]
        if action != "load":
            bridge.edit_library(library, request)
        if action == "apply":
            if self.current != request["previous"]:
                raise ValueError("El equipo cambió. Recarga los perfiles.")
            profiles.validate(source, request["team"])
            self.current = request["team"]
        return {"templates": templates, "saved": library.saved, "current": self.current,
                "revision": bridge.revision(library), "extensions": [], "limit": 6,
                "installed": read_project_version(source)}


class Preview(ThreadingHTTPServer):
    # Wait for in-flight edits before deleting session files.
    daemon_threads = False
    allow_reuse_address = False

    def __init__(self, source: Path, dist: Path, sandbox: Sandbox | None):
        self.token = secrets.token_urlsafe(32)
        self.lock = threading.Lock()
        self.last_use = time.monotonic()
        self.closed = threading.Event()
        self.source = source
        self.dispatch = sandbox if sandbox is not None else bridge.dispatch
        mode = "sandbox" if sandbox else "global"
        index = (dist / "index.html").read_text(encoding="utf-8")
        index = index.replace("<html ", f'<html data-preview="{mode}" ', 1)
        self.files = {"/": ("text/html; charset=utf-8", index.encode())}
        for path in (dist / "assets").iterdir():
            if path.suffix in MIME and path.is_file() and not path.is_symlink():
                self.files["/assets/" + path.name] = (MIME[path.suffix], path.read_bytes())
        super().__init__(("127.0.0.1", 0), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = "http://" + self.host
        self.timeout = 0.5


class Handler(BaseHTTPRequestHandler):
    timeout = 10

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
        try:
            if not isinstance(request, dict):
                return self.reply(400)
            with server.lock:
                if server.closed.is_set():
                    return self.reply(410)
                if request == {"action": "close"}:
                    server.closed.set()
                    return self.reply(200, b'{"data":true}')
                if request.get("action") not in ACTIONS:
                    return self.reply(400)
                server.last_use = time.monotonic()
                data = server.dispatch(server.source, request)
            self.reply(200, json.dumps({"data": data}).encode())
        except (KeyError, TypeError, AttributeError, RecursionError):
            self.reply(400)
        except (ValueError, cli.CLIError):
            messages = {
                "save": "Comprueba el nombre y los modelos. Si el perfil cambió, recarga antes de guardar.",
                "validate": "Revisa los modelos y los niveles de razonamiento de los seis agentes.",
                "apply": "No se pudo confirmar el cambio. Recarga el equipo antes de volver a intentarlo.",
            }
            message = messages.get(request["action"], "No se pudo completar la operación. Recarga los perfiles.")
            self.reply(422, json.dumps({"error": message}).encode())
        except (OSError, subprocess.SubprocessError, RuntimeError):
            self.reply(500, b'{"error":"Studio no pudo completar la solicitud."}')


def launch(source: Path, *, sandbox: bool, browser: bool) -> int:
    try:
        with TemporaryDirectory(prefix="olympus-web-") as tmp:
            work = Path(tmp).resolve()
            dist = build_ui(source, work)
            with Preview(source, dist, Sandbox(work) if sandbox else None) as server:
                url = server.origin + "/#" + server.token
                print(f"Studio Web Preview · {'Sandbox' if sandbox else 'Global'} · "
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
