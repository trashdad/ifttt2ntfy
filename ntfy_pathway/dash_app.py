"""Dashboard core: request/response objects, routing, auth gate and error handling."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import traceback
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping

from .admin import AdminError
from .config import ConfigError, Settings, read_token
from .dash_auth import Sessions, bearer_ok, cookie_sid, csrf_ok, session_cookie
from .dash_html import esc, page
from .publish import PublishError, send

# The help page loads exactly this one Mermaid file, checked by its SRI hash.
MERMAID_URL = "https://cdn.jsdelivr.net/npm/mermaid@11.17.2/dist/mermaid.min.js"
MERMAID_SRI = "sha384-EOXBFmc3gx5mb+vn0vPvvGqACToJD24hhacX5Yx+8NUUQrHIle/Qi5Bg9o3zKwW2"

SECURITY_HEADERS: tuple[tuple[str, str], ...] = (
    ("X-Content-Type-Options", "nosniff"),
    ("X-Frame-Options", "DENY"),
    ("Referrer-Policy", "no-referrer"),
    ("Cache-Control", "no-store"),
    ("Content-Security-Policy",
     f"default-src 'self'; script-src 'self' {MERMAID_URL}; "
     "style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'"),
)

ROUTES: list[tuple[str, re.Pattern, Callable]] = []


@dataclass(frozen=True)
class Request:
    method: str
    path: str
    query: Mapping[str, str]
    headers: Mapping[str, str]
    body: bytes = b""

    def form(self) -> dict[str, str]:
        """Return the URL-encoded body as a dict; first value per key, blank values kept."""
        out: dict[str, str] = {}
        for key, value in urllib.parse.parse_qsl(self.body.decode("utf-8", errors="replace"),
                                                 keep_blank_values=True):
            out.setdefault(key, value)
        return out

    def json(self) -> dict:
        """Return the body as a dict; {} for an empty body. ValueError for bad JSON or a non-object."""
        if not self.body.strip():
            return {}
        try:
            obj = json.loads(self.body.decode("utf-8", errors="strict"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise ValueError("body must be a JSON object") from e
        if not isinstance(obj, dict):
            raise ValueError("body must be a JSON object")
        return obj


@dataclass(frozen=True)
class Response:
    status: int = 200
    body: str = ""
    content_type: str = "text/html; charset=utf-8"
    headers: tuple[tuple[str, str], ...] = ()


@dataclass
class App:
    settings: Settings
    env: Mapping[str, str]
    root: Path
    sessions: Sessions
    token_hint: str = ""
    runner: Callable = subprocess.run
    opener: Callable = urllib.request.urlopen

    @property
    def state_path(self) -> Path:
        return self.root / "state" / "pathways.json"

    @property
    def queue_path(self) -> Path:
        return self.root / "state" / "queue.jsonl"


def redirect(location: str, *, cookie: str = "") -> Response:
    """Return a 303 response with a Location header (and Set-Cookie when given)."""
    headers = [("Location", location)]
    if cookie:
        headers.append(("Set-Cookie", cookie))
    return Response(status=303, headers=tuple(headers))


def json_response(obj, status: int = 200) -> Response:
    """Return a JSON response."""
    return Response(status=status, body=json.dumps(obj), content_type="application/json; charset=utf-8")


def route(method: str, pattern: str):
    """Decorator registering (method, compiled pattern, fn) in ROUTES; pattern must match the whole path."""
    compiled = re.compile(pattern)

    def decorator(fn):
        ROUTES.append((method, compiled, fn))
        return fn

    return decorator


def notify_admin(app: App, text: str) -> bool:
    """Send text to the admin topic. Returns True on success, False when the topic is empty or anything raises."""
    topic = app.env.get("NTFY_ADMIN_TOPIC") or ""
    if not topic:
        return False
    try:
        send(app.settings, topic, text,
             token=read_token(app.settings, app.settings.ifttt_user),
             title="ifttt2ntfy dashboard", priority=3, opener=app.opener)
    except (PublishError, ConfigError, ValueError):
        return False
    return True


def _login_page(app: App, message: str = "") -> Response:
    """Return the login page; message is shown when it is not empty."""
    warn = '<p class="warn">' + esc(message) + "</p>" if message else ""
    hint = ""
    if app.token_hint:
        hint = ('<p>Forgot the token? Run this on your computer to see it:</p>'
                f'<pre class="copy">{esc(app.token_hint)}</pre>')
    body = "".join([
        "<h1>Log in</h1>",
        warn,
        '<form method="post" action="/login">',
        '<label>Token <input type="password" name="token" autocomplete="off"></label> ',
        '<button type="submit">Log in</button>',
        "</form>",
        hint,
    ])
    html = page("Log in", body, nav=False)
    if hint:
        html = html.replace("</style>", ".copy { user-select: all; }</style>", 1)
    return Response(body=html)


def _error(app: App, req: Request, message: str, status: int) -> Response:
    """Return the error response for a failed route; JSON body for /api/ paths, a page otherwise."""
    if req.path.startswith("/api/"):
        return json_response({"error": message}, status)
    return Response(status=status, body=page("Error", "<p>" + esc(message) + "</p>"))


def _run_route(fn: Callable, app: App, req: Request, sess, groups) -> Response:
    """Call a route function and turn its exceptions into responses."""
    try:
        return fn(app, req, sess, *groups)
    except KeyError as e:
        return _error(app, req, str(e), 404)
    except ValueError as e:
        return _error(app, req, str(e), 400)
    except (AdminError, PublishError, ConfigError) as e:
        return _error(app, req, str(e), 502)
    except Exception:
        traceback.print_exc(file=sys.stderr)
        return _error(app, req, "internal error", 500)


def handle(app: App, req: Request) -> Response:
    """Run one request through the dashboard: public routes, auth gate, CSRF, then ROUTES."""
    response: Response | None = None

    # 1. Public: health, login pages.
    if req.method == "GET" and req.path == "/api/health":
        response = json_response({"ok": True})
    elif req.method == "GET" and req.path == "/login":
        response = _login_page(app)
    elif req.method == "POST" and req.path == "/login":
        token = req.form().get("token", "")
        sess = app.sessions.login(token)
        if sess is None:
            response = Response(status=401, body=_login_page(app, "Wrong token").body)
        else:
            response = redirect("/", cookie=session_cookie(sess.sid))

    # 2. Identity.
    if response is None:
        sess = app.sessions.get(cookie_sid(req.headers))
        bearer = bearer_ok(app.sessions, req.headers)
        api = req.path.startswith("/api/")
        if api:
            if sess is None and not bearer:
                response = json_response({"error": "unauthorized"}, 401)
        elif sess is None:
            response = redirect("/login")

    # 3. CSRF: a POST not authorised by bearer must carry the session's CSRF token.
    if response is None and req.method == "POST" and not bearer:
        supplied = req.form().get("csrf", "") or req.headers.get("x-csrf-token", "") or ""
        if not csrf_ok(sess, supplied):
            response = _error(app, req, "csrf token missing or wrong", 403)

    # 4. Logout.
    if response is None and req.method == "POST" and req.path == "/logout":
        app.sessions.logout(cookie_sid(req.headers))
        response = redirect("/login")

    # 5. Routing. The pattern must match the whole path.
    if response is None:
        for method, pattern, fn in ROUTES:
            if method != req.method:
                continue
            match = pattern.fullmatch(req.path)
            if match is None:
                continue
            response = _run_route(fn, app, req, None if (bearer and api) else sess, match.groups())
            break
        else:
            response = _error(app, req, "not found", 404)

    # 7. Security headers on every response.
    return Response(response.status, response.body, response.content_type,
                    response.headers + SECURITY_HEADERS)
