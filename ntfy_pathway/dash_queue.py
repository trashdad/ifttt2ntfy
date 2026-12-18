"""Dashboard routes for the queue page: prompt box, job table, queue API."""
from __future__ import annotations

from ntfy_pathway.dash_app import App, Request, Response, json_response, notify_admin, redirect, route
from ntfy_pathway.dash_html import esc, hidden, page, post_button, table
from ntfy_pathway.jobdone import complete_job
from ntfy_pathway.jobqueue import clean_text, enqueue, list_jobs

STATUS_DONE = "done"
STATUS_FAILED = "failed"
MAX_TEXT = 2000
PREVIEW = 200
NOTICE = 80


def _job_rows(jobs, csrf: str) -> list[list[str]]:
    """Return one row per job: created, kind, search, text preview, status, result and actions."""
    rows = []
    for job in reversed(jobs):
        text = job.get("text", "")
        if job["status"] == "pending":
            actions = "".join([
                post_button(f"/queue/{job['id']}/done", "Mark done", csrf),
                post_button(f"/queue/{job['id']}/cancel", "Cancel", csrf, danger=True),
            ])
        else:
            actions = ""
        rows.append([
            esc(job["created"]),
            esc(job["kind"]),
            esc(job.get("pathway", "")),
            esc(text[:PREVIEW]),
            esc(job["status"]),
            esc(job.get("result", "")),
            actions,
        ])
    return rows


@route("GET", "/queue")
def _queue_page(app: App, req: Request, sess) -> Response:
    """GET /queue: prompt box plus a table of all jobs, newest first."""
    csrf = sess.csrf
    jobs = list_jobs(app.queue_path)

    box = "".join([
        "<h1>Queue</h1>",
        '<form method="post" action="/queue">',
        hidden("csrf", csrf),
        f'<textarea name="text" maxlength="{MAX_TEXT}"></textarea>',
        '<button type="submit">Queue this request</button>',
        "</form>",
        '<p class="warn">This is stored for the orchestrator to read. Nothing is run from this box.</p>',
    ])
    body = "".join([
        box,
        table(["Created", "Kind", "Search", "Text", "Status", "Result", "Actions"],
              _job_rows(jobs, csrf)),
    ])
    return Response(body=page("Queue", body, csrf=csrf))


@route("POST", "/queue")
def _queue_prompt(app: App, req: Request, sess) -> Response:
    """POST /queue: store a prompt request and notify the admin topic."""
    text = clean_text(req.form().get("text", ""))
    enqueue(app.queue_path, "prompt", text=text)
    notify_admin(app, "New request queued: " + text[:NOTICE])
    return redirect("/queue")


@route("POST", r"/queue/([0-9a-f]{8})/done")
def _queue_done(app: App, req: Request, sess, job_id: str) -> Response:
    """POST /queue/<id>/done: mark a job done by hand; applies the job's state effect."""
    complete_job(app.state_path, app.queue_path, job_id, STATUS_DONE, result="done by hand")
    return redirect("/queue")


@route("POST", r"/queue/([0-9a-f]{8})/cancel")
def _queue_cancel(app: App, req: Request, sess, job_id: str) -> Response:
    """POST /queue/<id>/cancel: cancel a pending job."""
    complete_job(app.state_path, app.queue_path, job_id, "cancelled",
                 result="cancelled in the dashboard")
    return redirect("/queue")


@route("GET", "/api/queue")
def _api_list(app: App, req: Request, sess) -> Response:
    """GET /api/queue: list pending jobs, or every job with status=all."""
    status = req.query.get("status") or "pending"
    return json_response({"jobs": list_jobs(app.queue_path, None if status == "all" else status)})


@route("POST", r"/api/queue/([0-9a-f]{8})/done")
def _api_done(app: App, req: Request, sess, job_id: str) -> Response:
    """POST /api/queue/<id>/done: finish a job with a JSON body and return the job."""
    body = req.json()
    status = body.get("status", "")
    if status not in (STATUS_DONE, STATUS_FAILED):
        raise ValueError(f"status must be {STATUS_DONE} or {STATUS_FAILED}, got {status!r}")
    job = complete_job(app.state_path, app.queue_path, job_id, status,
                       result=body.get("result", ""),
                       applet_id=body.get("applet_id", ""),
                       applet_url=body.get("applet_url", ""))
    return json_response(job)
