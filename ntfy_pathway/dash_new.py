"""Dashboard routes for the add-search pages: three-step form to create a new search."""
from __future__ import annotations

from ntfy_pathway.catalog import find_pathway, list_pathways
from ntfy_pathway.dash_app import App, Request, Response, notify_admin, route
from ntfy_pathway.dash_html import confirm_page, esc, hidden, page
from ntfy_pathway.newsearch import build_pathway, create_search, monthly_credits, parse_weekly, reddit_preview_url
from ntfy_pathway.state import get_entry, load_state

BUDGET_DEFAULT = 8000


def _form_page(csrf: str) -> Response:
    """Return the add-search form page (GET /new)."""
    csrf_input = hidden("csrf", csrf)
    body = "".join([
        "<h1>Add a search</h1>",
        '<form method="post" action="/new">',
        csrf_input,
        "<label>Name <input type=\"text\" name=\"name\" required></label>",
        "<p class=\"help\">Lower-case letters, digits and dashes; the topic becomes ift-&lt;name&gt;</p>",
        "<label>Description <input type=\"text\" name=\"description\"></label>",
        "<label>Subreddits <input type=\"text\" name=\"subreddits\" required></label>",
        "<p class=\"help\">Separate with spaces or commas</p>",
        "<label>Query <input type=\"text\" name=\"query\" required></label>",
        "<p class=\"help\">Reddit search words, required: only matching posts cost credits; examples: title:4070, title:(3060 OR rtx3060) NOT title:ti</p>",
        "<label>Priority <select name=\"priority\">",
        "".join(f'<option value="{p}"{" selected" if p == 4 else ""}>{p}</option>' for p in range(1, 6)),
        "</select></label>",
        "<label>Tags <input type=\"text\" name=\"tags\"></label>",
        "<label><input type=\"checkbox\" name=\"email\"> Email</label>",
        '<button type="submit">Continue</button>',
        "</form>",
    ])
    return Response(body=page("Add a search", body, csrf=csrf))


def _carried_hidden(form: dict) -> str:
    """Return hidden inputs for the form values that should be carried forward (excluding control fields)."""
    parts = []
    for key in ["name", "description", "subreddits", "query", "priority", "tags", "email"]:
        value = form.get(key, "")
        if value:
            parts.append(hidden(key, value))
    return "".join(parts)


def _step1_show_preview(form: dict, csrf: str, app: App) -> Response:
    """Step 1: show Reddit preview and ask for weekly match count."""
    pathway = build_pathway(form)

    # Check for duplicate name
    try:
        find_pathway(app.root, pathway.name)
    except KeyError:
        pass
    else:
        raise ValueError(f"name: a search called {pathway.name} already exists")

    preview_url = reddit_preview_url(pathway.subreddits, pathway.query)

    body = "".join([
        "<h1>Preview and count</h1>",
        f'<p><a href="{esc(preview_url)}">Open Reddit preview</a></p>',
        "<p>Count the posts from the last week and enter the number below.</p>",
        '<form method="post" action="/new">',
        hidden("csrf", csrf),
        hidden("step", "count"),
        _carried_hidden(form),
        '<label>Weekly matches <input type="text" name="weekly_matches" required></label>',
        '<button type="submit">Continue</button>',
        "</form>",
    ])
    return Response(body=page("Preview", body, csrf=csrf, nav=False))


def _step2_show_credits(form: dict, csrf: str, app: App) -> Response:
    """Step 2: show credit estimate and ask for confirmation."""
    pathway = build_pathway(form)
    weekly = parse_weekly(form.get("weekly_matches", ""))
    credits = monthly_credits(weekly)

    # Calculate existing credits
    state = load_state(app.state_path)
    total_existing = 0
    for p in list_pathways(app.root):
        entry = get_entry(state, p.name)
        total_existing += monthly_credits(entry["weekly_matches"])

    total_credits = total_existing + credits

    # Check budget
    budget_env = app.env.get("IFTTT_MONTHLY_BUDGET") or str(BUDGET_DEFAULT)
    try:
        budget = int(budget_env)
    except ValueError:
        budget = BUDGET_DEFAULT

    over_budget = total_credits > budget

    lines = [
        f"Topic: {pathway.topic}",
        f"Estimated credits: {credits} per month for this search.",
        f"Total with existing searches: {total_credits} out of {budget} monthly budget.",
    ]
    if over_budget:
        lines.append("This search would put you over your monthly budget.")

    lines.append("What happens next: the search is saved privately on this server; a job is queued for the orchestrator to create the IFTTT applet; no credits are spent until then.")

    fields = {
        "name": form.get("name", ""),
        "description": form.get("description", ""),
        "subreddits": form.get("subreddits", ""),
        "query": form.get("query", ""),
        "priority": form.get("priority", ""),
        "tags": form.get("tags", ""),
        "email": form.get("email", ""),
        "weekly_matches": form.get("weekly_matches", ""),
    }

    return Response(body=confirm_page(
        "Confirm new search",
        lines,
        "/new",
        csrf,
        confirm_label="Create search",
        fields=fields,
        cancel_href="/",
    ))


def _step3_create(form: dict, csrf: str, app: App) -> Response:
    """Step 3: create the search, queue a job, and show the result."""
    pathway, job = create_search(app.root, form, state_path=app.state_path, queue_path=app.queue_path)

    notify_admin(app, f"Search created: {pathway.name}, job {job['id']}")

    body = "".join([
        "<h1>Search created</h1>",
        f"<p>Job id: {esc(job['id'])}</p>",
        f"<p>Topic: {esc(pathway.topic)}</p>",
        "<h2>Subscribe on your phone</h2>",
        f"<p>Open the ntfy app, tap <strong>+</strong>, enter the topic name <strong>{esc(pathway.topic)}</strong>, then tap <strong>Subscribe</strong>.</p>",
        '<p><a href="/">Back to searches</a></p>',
    ])
    return Response(body=page("Created", body, csrf=csrf, nav=False))


@route("GET", "/new")
def _new_search_form(app: App, req: Request, sess) -> Response:
    """GET /new: show the add-search form."""
    csrf = sess.csrf
    return _form_page(csrf)


@route("POST", "/new")
def _new_search_submit(app: App, req: Request, sess) -> Response:
    """POST /new: handle the three-step form submission."""
    csrf = sess.csrf
    form = req.form()

    step = form.get("step", "")
    confirm = form.get("confirm", "")

    # Step 3: confirm=yes
    if confirm == "yes":
        return _step3_create(form, csrf, app)

    # Step 2: step=count
    if step == "count":
        return _step2_show_credits(form, csrf, app)

    # Step 1: no step, no confirm
    return _step1_show_preview(form, csrf, app)
