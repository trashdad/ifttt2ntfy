"""Dashboard routes for the help page and the static files it loads."""
from __future__ import annotations

import os
from pathlib import Path

from ntfy_pathway.dash_app import MERMAID_SRI, MERMAID_URL, App, Request, Response, route
from ntfy_pathway.dash_html import page

STATIC_DIR = Path(__file__).parent / "static"
CONTENT_TYPES = {".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8"}


@route("GET", "/help")
def _help(app: App, req: Request, sess) -> Response:
    """Render the illustrated help page with its Mermaid script."""
    body = (STATIC_DIR / "help.html").read_text(encoding="utf-8")
    body += (f'<script src="{MERMAID_URL}" integrity="{MERMAID_SRI}" crossorigin="anonymous"></script>'
             '<script src="/static/help.js"></script>')
    return Response(body=page("Help", body, csrf=sess.csrf))


@route("GET", "/static/([A-Za-z0-9_.-]+)")
def _static(app: App, req: Request, sess, name: str) -> Response:
    """Serve one .js or .css file from the static directory; nothing else."""
    if name not in os.listdir(STATIC_DIR):
        raise KeyError(name)
    suffix = next((ext for ext in CONTENT_TYPES if name.endswith(ext)), "")
    if not suffix:
        raise KeyError(name)
    content = (STATIC_DIR / name).read_text(encoding="utf-8")
    return Response(body=content, content_type=CONTENT_TYPES[suffix])
