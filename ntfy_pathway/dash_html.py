"""HTML helpers for the dashboard.

Every function returns a ``str``; every argument is escaped with :func:`esc`
unless stated otherwise.
"""

from __future__ import annotations

import html
from collections.abc import Mapping, Sequence

STYLE = """
:root { color-scheme: light dark; }
body { font-family: system-ui, sans-serif; max-width: 60rem; margin: 0 auto; padding: 1rem; }
nav { display: flex; flex-wrap: wrap; gap: 0.5rem 1.25rem; align-items: center; }
.quick-links { display: flex; flex-wrap: wrap; gap: 0.75rem; }
a, button { display: inline-block; padding: 0.25rem 0.4rem; }
:is(p, li, td, form) > :is(a, button) + :is(a, button) { margin-inline-start: 0.75rem; }
td form + form, main > form + a { margin-top: 0.75rem; }
li:has(a) { line-height: 1.8; }
table { border-collapse: collapse; width: 100%; }
th, td { border: 1px solid #888; padding: 0.4rem 0.6rem; text-align: left; }
.badge { display: inline-block; padding: 0.1rem 0.5rem; border-radius: 0.5rem; font-size: 0.85rem; }
.badge.active { background: #1a7f37; color: #fff; }
.badge.waiting { background: #9a6700; color: #fff; }
.badge.starting { background: #0969da; color: #fff; }
.badge.stopping { background: #0969da; color: #fff; }
.badge.off { background: #6e7781; color: #fff; }
button.danger { background: #cf222e; color: #fff; border: 1px solid #82071e; }
.warn { border: 1px solid #9a6700; background: #fff8c5; color: #4d2d00;
        padding: 0.6rem 0.8rem; border-radius: 0.4rem; }
@media (prefers-color-scheme: dark) {
  body { background: #0d1117; color: #e6edf3; }
  th, td { border-color: #444c56; }
  .badge.active { background: #238636; }
  .badge.waiting { background: #9e6a03; }
  .badge.starting, .badge.stopping { background: #1f6feb; }
  .badge.off { background: #6e7681; }
  button.danger { background: #da3633; border-color: #b62324; }
  .warn { border-color: #9e6a03; background: #341a00; color: #f0e68c; }
}
"""


def esc(text) -> str:
    """Return ``text`` escaped for HTML, converted to ``str`` first."""
    return html.escape(str(text), quote=True)


def hidden(name: str, value: str) -> str:
    """Return a hidden input element."""
    return '<input type="hidden" name="{0}" value="{1}">'.format(esc(name), esc(value))


def post_button(action: str, label: str, csrf: str, *,
                fields: Mapping[str, str] | None = None,
                danger: bool = False) -> str:
    """Return a ``post`` form with a csrf hidden field, extra fields and a button."""
    parts = ['<form method="post" action="{0}">'.format(esc(action)), hidden("csrf", csrf)]
    for name, value in (fields or {}).items():
        parts.append(hidden(name, value))
    cls = ' class="danger"' if danger else ""
    parts.append('<button type="submit"{0}>{1}</button>'.format(cls, esc(label)))
    parts.append("</form>")
    return "".join(parts)


def _nav(csrf: str) -> str:
    """Return the navigation bar with a logout form."""
    return "".join([
        '<nav>',
        '<a href="/">Searches</a> ',
        '<a href="/new">Add search</a> ',
        '<a href="/queue">Queue</a> ',
        '<a href="/setup">Setup</a> ',
        '<a href="/help">Help</a> ',
        post_button("/logout", "Log out", csrf),
        '</nav>',
    ])


def page(title: str, body: str, *, csrf: str = "", nav: bool = True) -> str:
    """Return a full HTML page. ``body`` is inserted unescaped (already-safe HTML)."""
    head = "".join([
        "<!doctype html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>{0} · ifttt2ntfy</title>".format(esc(title)),
        "<style>" + STYLE + "</style>",
        "</head>",
        "<body>",
    ])
    nav_html = _nav(csrf) if nav else ""
    return "".join([
        head,
        nav_html,
        "<main>",
        body,
        "</main>",
        "</body>",
        "</html>",
    ])


def confirm_page(title: str, lines: Sequence[str], action: str, csrf: str, *,
                 confirm_label: str,
                 fields: Mapping[str, str] | None = None,
                 cancel_href: str = "/") -> str:
    """Return a confirmation page with a danger button and a cancel link."""
    items = "".join("<li>{0}</li>".format(esc(line)) for line in lines)
    confirm_fields = dict(fields or {})
    confirm_fields["confirm"] = "yes"
    body = "".join([
        "<h1>{0}</h1>".format(esc(title)),
        "<ul>" + items + "</ul>",
        post_button(action, confirm_label, csrf, fields=confirm_fields, danger=True),
        '<a href="{0}">Cancel</a>'.format(esc(cancel_href)),
    ])
    return page(title, body, csrf=csrf, nav=False)


def table(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    """Return an HTML table. Header cells are escaped; row cells are inserted unescaped."""
    head = "".join("<th>{0}</th>".format(esc(h)) for h in headers)
    body = "".join(
        "<tr>" + "".join("<td>{0}</td>".format(cell) for cell in row) + "</tr>"
        for row in rows
    )
    return "<table><thead><tr>" + head + "</tr></thead><tbody>" + body + "</tbody></table>"
