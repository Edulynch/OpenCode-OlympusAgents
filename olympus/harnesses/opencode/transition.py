"""Authenticated loopback admission for OpenCode 2.6.7 agent switches."""

import base64
import json
import re
import secrets
import threading
from contextlib import contextmanager
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit


class Unverified(ValueError):
    pass


def blocker(read, target):
    """Check live owners, including archived children, without listing history."""
    owners = {target: True}

    def belongs(owner):
        trail = set()
        while owner not in owners:
            if not isinstance(owner, str) or not re.fullmatch(
                r"ses_[a-zA-Z0-9_-]+", owner
            ):
                raise Unverified()
            if owner in trail or len(trail) >= 32:
                raise Unverified()
            trail.add(owner)
            row = read("session/" + owner)
            if row["id"] != owner:
                raise Unverified()
            owner = row.get("parentID")
            if owner is None:
                break
        match = owners.get(owner, False)
        owners.update(dict.fromkeys(trail, match))
        return match

    active = read("session/active")
    pending = read("permission/request")
    shells = read("shell")
    if (
        not isinstance(active, dict)
        or not isinstance(pending, list)
        or not isinstance(shells, list)
    ):
        raise Unverified()
    if any(belongs(item["sessionID"]) for item in pending):
        return "Resolve pending permissions before selecting Atlas."
    for shell in shells:
        if shell["status"] in ("exited", "killed", "timeout"):
            continue
        owner = shell["metadata"].get("sessionID")
        if not owner or belongs(owner):
            return "Wait for the shell to exit before selecting Atlas."
    # Background completion can wake a worker during the other reads.
    latest = read("session/active")
    if not isinstance(latest, dict):
        raise Unverified()
    if any(belongs(owner) for owner in active.keys() | latest.keys()):
        return "Wait for active work to finish before selecting Atlas."
    return None


def authorization(env):
    pair = env["OPENCODE_SERVER_USERNAME"] + ":" + env["OPENCODE_SERVER_PASSWORD"]
    return "Basic " + base64.b64encode(pair.encode()).decode()


def read_data(port, auth, path):
    """Read one authenticated OpenCode response without a proxy or redirects."""
    conn = HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        conn.request("GET", "/api/" + path, headers={"Authorization": auth})
        with conn.getresponse() as response:
            if response.status != 200:
                raise Unverified()
            return json.load(response)["data"]
    finally:
        conn.close()


def response_headers(fields, skip):
    """Validate the whole header block before committing a response to the client."""
    result = []
    for key, value in fields:
        # Only forward single-line fields. Reject any change to the original
        # pair so a malformed name cannot turn into a different valid header.
        name = key.replace("\n", "").replace("\r", "").replace(":", "")
        content = value.replace("\n", "").replace("\r", "")
        if (
            (name, content) != (key, value)
            or not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", name)
            or not re.fullmatch(r"[\t\x20-\x7e\x80-\xff]*", content)
        ):
            raise HTTPException("Invalid OpenCode response header")
        if name.lower() not in skip:
            result.append((name, content))
    return result


# OpenCode exposes no veto hook for session.switchAgent. Keep the server
# password private and expose only the checked connection to the terminal.
@contextmanager
def guarded(url, upstream, client):
    port = urlsplit(url).port
    internal = authorization(upstream)
    external = authorization(client).encode()
    lock = threading.Lock()
    writes = 0
    switching = False

    def read(path):
        return read_data(port, internal, path)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def error(self, code, message):
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"message": message}).encode())

        def forward(self):
            nonlocal writes, switching
            if not secrets.compare_digest(
                self.headers.get("Authorization", "").encode(), external
            ):
                self.send_response(401)
                self.send_header("WWW-Authenticate", 'Basic realm="OpenCode"')
                self.end_headers()
                return
            try:
                path = unquote(urlsplit(self.path).path).rstrip("/")
                if (
                    not path.startswith("/")
                    or ".." in path.split("/")
                    or self.headers.get("Transfer-Encoding")
                ):
                    raise Unverified()
                length = int(self.headers.get("Content-Length", "0"))
                if length < 0:
                    raise Unverified()
                body = self.rfile.read(length) if length else None
                target = None
                if (
                    self.command == "POST"
                    and path.startswith("/api/session/")
                    and path.endswith("/agent")
                ):
                    match = re.fullmatch(
                        r"/api/session/(ses_[A-Za-z0-9_-]+)/agent", path
                    )
                    if not match or not body or self.headers.get("Content-Encoding"):
                        raise Unverified()
                    if json.loads(body)["agent"] == "atlas":
                        target = match[1]
            except (ValueError, KeyError, TypeError):
                return self.error(400, "Invalid OpenCode request.")
            mutate = self.command not in ("GET", "HEAD", "OPTIONS")
            if mutate:
                # Never hold the mutex across I/O. A permission reply must
                # still be able to settle another outstanding request.
                with lock:
                    conflict = switching or (target and writes)
                    if not conflict:
                        writes += 1
                        switching = bool(target)
                if conflict:
                    return self.error(
                        409, "Session update in progress. Retry after it finishes."
                    )
            try:
                if target:
                    try:
                        reason = blocker(read, target)
                    except (
                        OSError,
                        HTTPException,
                        ValueError,
                        KeyError,
                        TypeError,
                        AttributeError,
                    ):
                        return self.error(
                            503, "Cannot verify active work. Atlas was not selected."
                        )
                    if reason:
                        return self.error(409, reason)
                self.relay(body)
            finally:
                if mutate:
                    with lock:
                        writes -= 1
                        if target:
                            switching = False

        def relay(self, body):
            skip = {
                "host",
                "authorization",
                "connection",
                "transfer-encoding",
                "keep-alive",
                "proxy-authorization",
                "upgrade",
                "content-length",
            }
            headers = {k: v for k, v in self.headers.items() if k.lower() not in skip}
            headers["Authorization"] = internal
            conn = HTTPConnection("127.0.0.1", port)
            sent = False
            try:
                conn.request(self.command, self.path, body=body, headers=headers)
                with conn.getresponse() as response:
                    fields = response_headers(response.getheaders(), skip)
                    sent = True
                    self.send_response_only(response.status)
                    for key, value in fields:
                        self.send_header(key, value)
                    self.end_headers()
                    # HTTP/1.0 close framing. Forward event streams as they arrive.
                    while chunk := response.read1(65536):
                        self.wfile.write(chunk)
            except (OSError, HTTPException):
                if not sent:
                    self.error(502, "OpenCode server unavailable.")
            finally:
                conn.close()

        do_POST = do_PATCH = do_PUT = do_DELETE = forward
        do_GET = do_HEAD = do_OPTIONS = forward

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as proxy:
        thread = threading.Thread(target=proxy.serve_forever, args=(0.1,), daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{proxy.server_port}"
        finally:
            proxy.shutdown()
            thread.join()
