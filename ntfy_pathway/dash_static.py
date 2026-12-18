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


@route("GET", r"/guides/([0-9]{2}-[a-z0-9-]+\.md|README\.md)")
def _guide(app: App, req: Request, sess, name: str) -> Response:
    """Serve the README or a numbered guide as plain Markdown source."""
    directory = app.root if name == "README.md" else app.root / "docs" / "guide"
    path = directory / name
    try:
        if path.is_symlink() or not path.is_file():
            raise KeyError(name)
        content = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise KeyError(name) from exc
    return Response(body=content, content_type="text/plain; charset=utf-8")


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
