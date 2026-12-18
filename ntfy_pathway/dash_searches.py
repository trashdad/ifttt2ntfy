"""Dashboard routes for the searches list: overview table, deactivate, reactivate, test alert."""
from __future__ import annotations

from ntfy_pathway.catalog import find_pathway, list_pathways
from ntfy_pathway.config import read_token
from ntfy_pathway.dash_app import App, Request, Response, notify_admin, route
from ntfy_pathway.dash_html import confirm_page, esc, page, post_button, table
from ntfy_pathway.jobqueue import list_jobs
from ntfy_pathway.newsearch import monthly_credits, reddit_preview_url
from ntfy_pathway.publish import send
from ntfy_pathway.state import get_entry, load_state, status_label
from ntfy_pathway.toggle import deactivate, reactivate

APPLET_DEFAULT_URL = "https://ifttt.com/my_applets"
BUDGET_DEFAULT = 8000


@route("GET", "/")
def _list(app: App, req: Request, sess) -> Response:
    """Searches overview: one row per pathway, plus budget, queue and add-search summary."""
    csrf = sess.csrf
    state = load_state(app.state_path)
    rows = []
    total_credits = 0
    for pathway in list_pathways(app.root):
        entry = get_entry(state, pathway.name)
        code, text = status_label(entry)
        credits = monthly_credits(entry["weekly_matches"])
        total_credits += credits

        applet_url = entry["applet_url"] or APPLET_DEFAULT_URL

        if entry["ntfy"] == "on":
            toggle = post_button(f"/searches/{pathway.name}/deactivate", "Deactivate", csrf, danger=True)
        else:
            toggle = post_button(f"/searches/{pathway.name}/reactivate", "Reactivate", csrf)

        cells = [
            esc(pathway.name) + "<br>" + esc(pathway.description),
            esc(", ".join(pathway.subreddits)),
            esc(pathway.query),
            esc(pathway.topic),
            f'<span class="badge {esc(code)}">{esc(text)}</span>',
            str(credits),
            f'<a href="{esc(reddit_preview_url(pathway.subreddits, pathway.query))}">Preview on Reddit</a>',
            f'<a href="{esc(applet_url)}">Open applet</a>',
            toggle,
            post_button(f"/searches/{pathway.name}/test", "Send test alert (free)", csrf),
        ]
        rows.append(cells)

    budget_env = app.env.get("IFTTT_MONTHLY_BUDGET") or str(BUDGET_DEFAULT)
    try:
        budget = int(budget_env)
    except ValueError:
        budget = BUDGET_DEFAULT

    pending_count = len(list_jobs(app.queue_path, "pending"))

    summary = "".join([
        "<p>Estimated monthly credits: ",
        str(total_credits),
        " / ",
        str(budget),
        "</p>",
        "<p>",
        str(pending_count),
        " pending jobs. ",
        '<a href="/queue">View queue</a>',
        "</p>",
        "<p>",
        '<a href="/new">Add a search</a>',
        "</p>",
    ])

    body = "".join([
        "<h1>Searches</h1>",
        table(["Name", "Subreddits", "Query", "Topic", "Status", "Credits/month", "Links", "Actions"], rows),
        summary,
    ])
    return Response(body=page("Searches", body, csrf=csrf))


def _result_page(title: str, lines, csrf: str) -> Response:
    """Build a result page with the given lines (already-safe HTML) and a link back to /."""
    items = "".join("<li>{0}</li>".format(line) for line in lines)
    body = "".join([
        "<h1>{0}</h1>".format(esc(title)),
        "<ul>" + items + "</ul>",
        '<a href="/">Back to searches</a>',
    ])
    return Response(body=page(title, body, csrf=csrf, nav=False))


@route("POST", r"/searches/([a-z0-9-]+)/deactivate")
def _deactivate(app: App, req: Request, sess, name: str) -> Response:
    """Deactivate a search: deny the topic and queue an IFTTT disable job."""
    csrf = sess.csrf
    pathway = find_pathway(app.root, name)

    if req.form().get("confirm") != "yes":
        entry = get_entry(load_state(app.state_path), pathway.name)
        applet_url = entry["applet_url"] or APPLET_DEFAULT_URL
        lines = [
            f"The ntfy server will refuse alerts for topic {pathway.topic} at once.",
            "A job is queued to switch the IFTTT applet off, and until it is done "
            "IFTTT still spends credits on matching posts.",
            f"You can switch the applet off yourself at {applet_url}.",
        ]
        return Response(body=confirm_page(
            f"Deactivate {pathway.name}?",
            lines,
            f"/searches/{pathway.name}/deactivate",
            csrf,
            confirm_label="Deactivate",
            cancel_href="/",
        ))

    result = deactivate(
        app.settings, pathway,
        state_path=app.state_path,
        queue_path=app.queue_path,
        runner=app.runner,
    )

    if result.job_id:
        notify_admin(app, f"Deactivation queued for {pathway.name}: job {result.job_id}")

    lines = []
    if result.ntfy_ok:
        lines.append("The ntfy step succeeded.")
    else:
        lines.append(f"Could not reach the ntfy server: {esc(result.ntfy_error)}")
        lines.append("Press Deactivate again to retry.")

    if result.job_id:
        lines.append(f"Job id: {esc(result.job_id)}")

    lines.append("IFTTT still spends credits until the applet is switched off")
    entry = get_entry(load_state(app.state_path), pathway.name)
    applet_url = entry["applet_url"] or APPLET_DEFAULT_URL
    lines.append(f'<a href="{esc(applet_url)}">Open applet</a>')
    lines.append(f'<a href="/queue">View queue</a>')

    return _result_page(f"Deactivate {pathway.name}", lines, csrf)


@route("POST", r"/searches/([a-z0-9-]+)/reactivate")
def _reactivate(app: App, req: Request, sess, name: str) -> Response:
    """Reactivate a search: reset the access rule and queue an IFTTT enable job."""
    csrf = sess.csrf
    pathway = find_pathway(app.root, name)

    if req.form().get("confirm") != "yes":
        lines = [
            f"The ntfy server will accept alerts for {pathway.topic} again.",
            "If the applet was switched off, a job is queued to switch it on, "
            "and credits are spent again from then.",
            "A pending switch-off job is cancelled.",
        ]
        return Response(body=confirm_page(
            f"Reactivate {pathway.name}?",
            lines,
            f"/searches/{pathway.name}/reactivate",
            csrf,
            confirm_label="Reactivate",
            cancel_href="/",
        ))

    result = reactivate(
        app.settings, pathway,
        state_path=app.state_path,
        queue_path=app.queue_path,
        runner=app.runner,
    )

    if result.job_id:
        notify_admin(app, f"Reactivation queued for {pathway.name}: job {result.job_id}")

    lines = []
    if result.ntfy_ok:
        lines.append("The ntfy step succeeded.")
    else:
        lines.append(f"Could not reach the ntfy server: {esc(result.ntfy_error)}")
        lines.append("Press Reactivate again to retry.")

    if result.job_id:
        lines.append(f"Job id: {esc(result.job_id)}")

    lines.append("IFTTT still spends credits until the applet is switched on")
    entry = get_entry(load_state(app.state_path), pathway.name)
    applet_url = entry["applet_url"] or APPLET_DEFAULT_URL
    lines.append(f'<a href="{esc(applet_url)}">Open applet</a>')
    lines.append(f'<a href="/queue">View queue</a>')

    return _result_page(f"Reactivate {pathway.name}", lines, csrf)


@route("POST", r"/searches/([a-z0-9-]+)/test")
def _test_alert(app: App, req: Request, sess, name: str) -> Response:
    """Send a test alert to the search's topic; no IFTTT credits are used."""
    csrf = sess.csrf
    pathway = find_pathway(app.root, name)
    token = read_token(app.settings, app.settings.ifttt_user)

    send(app.settings, pathway.topic, "Test alert from the dashboard. No IFTTT credits used.",
         token=token, title=f"Dashboard test: {name}", priority=pathway.priority, opener=app.opener)

    lines = ["The alert was sent.", "No IFTTT credits were used."]
    return _result_page(f"Test alert for {pathway.name}", lines, csrf)
