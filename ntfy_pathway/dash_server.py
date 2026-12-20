"""Dashboard HTTP server: serves the App over HTTP with proper request handling."""
from __future__ import annotations

import getpass
import ipaddress
import shlex
import socket
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable, Mapping

from ntfy_pathway.config import ConfigError, load_settings, merged_env
from ntfy_pathway.dash_app import App, Request, handle
from ntfy_pathway.dash_auth import Sessions

# Import route modules for their side effect
from ntfy_pathway import dash_searches, dash_new, dash_queue, dash_setup, dash_static  # noqa: F401

MAX_BODY = 65536


def body_length(header: str | None) -> int:
    """Parse Content-Length header; None → 0, ValueError for invalid or too large."""
    if header is None:
        return 0
    try:
        n = int(header)
    except ValueError as e:
        raise ValueError("Content-Length must be a whole number") from e
    if n < 0:
        raise ValueError("Content-Length cannot be negative")
    if n > MAX_BODY:
        raise ValueError(f"Content-Length {n} exceeds {MAX_BODY}")
    return n


def check_bind(bind: str, env: Mapping[str, str]) -> str:
    """Validate bind address; ConfigError for all-interfaces unless DASHBOARD_ALLOW_ALL_INTERFACES=1."""
    if env.get("DASHBOARD_ALLOW_ALL_INTERFACES") == "1":
        return bind
    message = "DASHBOARD_BIND must be one address of this server, not all interfaces"
    if bind.strip() in ("", "0.0.0.0", "::", "[::]"):
        raise ConfigError(message)
    try:
        infos = socket.getaddrinfo(bind, None, socket.AF_INET, socket.SOCK_STREAM)
    except (socket.gaierror, UnicodeError) as e:
        raise ConfigError(f"DASHBOARD_BIND {bind!r} is not an IPv4 address or host name of this server") from e
    if any(ipaddress.ip_address(info[4][0]).is_unspecified for info in infos):
        raise ConfigError(message)
    return bind


def build_app(env_path: Path, root: Path, environ: Mapping[str, str] | None = None) -> App:
    """Build an App from env file and environment."""
    env = merged_env(env_path, environ)
    settings = load_settings(env_path, environ)

    token = env.get("DASHBOARD_TOKEN", "")
    if len(token) < 24:
        raise ConfigError('DASHBOARD_TOKEN must be at least 24 characters; make one with: python3 -c "import secrets; print(secrets.token_urlsafe(24))"')

    sessions = Sessions(token, store=root / "state" / "sessions.json")
    command = f"grep DASHBOARD_TOKEN {shlex.quote(str(env_path))}"
    try:
        command = f"grep DASHBOARD_TOKEN {shlex.quote(str(env_path.resolve()))}"
        target = f"{getpass.getuser()}@{socket.gethostname()}"
        # The local shell parses double quotes before the remote shell sees the path.
        remote = command.translate(str.maketrans({c: "\\" + c for c in '\\"$`'}))
        token_hint = f'ssh {shlex.quote(target)} "{remote}"'
    except Exception:
        token_hint = command

    return App(settings=settings, env=env, root=root, sessions=sessions, token_hint=token_hint)


def make_handler(app: App) -> type[BaseHTTPRequestHandler]:
    """Create a request handler class for the given App."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self._handle_request("GET")

        def do_POST(self):
            self._handle_request("POST")

        def _handle_request(self, method: str):
            # Parse URL
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path
            query = urllib.parse.parse_qs(parsed.query)
            # Take first value per key
            query_dict = {k: v[0] for k, v in query.items()}

            # Read body
            content_length_header = self.headers.get("Content-Length")
            try:
                body_len = body_length(content_length_header)
            except ValueError as e:
                self.send_response(413)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.end_headers()
                self.wfile.write(str(e).encode("utf-8"))
                self.log_message("%s %s %s", method, path, 413)
                return

            body = self.rfile.read(body_len) if body_len > 0 else b""

            # Lower-case headers
            headers = {k.lower(): v for k, v in self.headers.items()}

            # Handle request
            req = Request(method, path, query_dict, headers, body)
            response = handle(app, req)

            # Send response
            self.send_response(response.status)
            self.send_header("Content-Type", response.content_type)
            body_bytes = response.body.encode("utf-8") if response.body else b""
            self.send_header("Content-Length", str(len(body_bytes)))
            for name, value in response.headers:
                self.send_header(name, value)
            self.end_headers()
            if body_bytes:
                self.wfile.write(body_bytes)

            self.log_message("%s %s %s", method, path, response.status)

        def log_request(self, code="-", size="-"):
            """Suppress the default request line, which includes the query."""
            pass

        def log_error(self, format, *args):
            """Suppress raw HTTP diagnostics that can contain request data."""
            pass

        def send_error(self, code, message=None, explain=None):
            super().send_error(code, message, explain)
            path = getattr(self, "path", "-").partition("?")[0]
            self.log_message("%s %s %s", self.command or "-", path, code)

        def log_message(self, format, *args):
            sys.stderr.write(format % args + "\n")

    return Handler


def serve(app: App, bind: str, port: int, *, ready: Callable[[], None] | None = None) -> None:
    """Open the listening socket, call ready() once it is open, then serve forever."""
    try:
        server = ThreadingHTTPServer((bind, port), make_handler(app))
    except OSError as e:
        raise ConfigError(f"cannot listen on {bind}:{port}: {e.strerror or e}") from e
    if ready is not None:
        ready()
    server.serve_forever()
