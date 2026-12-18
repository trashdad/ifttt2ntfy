import json

import ntfy_pathway.dash_queue  # noqa: F401  (registers the routes)
from ntfy_pathway.jobqueue import enqueue, finish, get_job, list_jobs
from ntfy_pathway.state import get_entry, load_state, update_entry
from tests.helpers import DashCase

APPLET = "https://ifttt.com/applets/abc"


class QueueRoutesTest(DashCase):
    def add(self, kind="prompt", **kw):
        return enqueue(self.app.queue_path, kind, **kw)

    def test_prompt_is_only_queued(self):
        r = self.post("/queue", text="please add a 4070 search; rm -rf /")
        self.assertEqual((r.status, dict(r.headers)["Location"]), (303, "/queue"))
        self.assertEqual([(j["kind"], j["text"], j["status"]) for j in list_jobs(self.app.queue_path)],
                         [("prompt", "please add a 4070 search; rm -rf /", "pending")])
        self.assertEqual(self.runner.calls, [])
        self.assertIsNone(self.opener.request)

    def test_empty_prompt_is_400(self):
        self.assertEqual(self.post("/queue", text="   ").status, 400)
        self.assertEqual(list_jobs(self.app.queue_path), [])

    def test_queue_page_escapes_text(self):
        job = self.add(text="<script>alert(1)</script>")
        b = self.get("/queue").body
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", b)
        self.assertNotIn("<script", b)
        for part in ['name="text"', f'action="/queue/{job["id"]}/done"', f'action="/queue/{job["id"]}/cancel"']:
            self.assertIn(part, b)

    def test_mark_done_by_hand_applies_effect(self):
        update_entry(self.app.state_path, "gpu-3060", ntfy="off", ifttt="pending_off")
        job = self.add("ifttt_disable", pathway="gpu-3060")
        self.assertEqual(self.post(f"/queue/{job['id']}/done").status, 303)
        done = get_job(self.app.queue_path, job["id"])
        self.assertEqual((done["status"], done["result"]), ("done", "done by hand"))
        self.assertEqual(get_entry(load_state(self.app.state_path), "gpu-3060")["ifttt"], "off")

    def test_cancel(self):
        job = self.add(text="x")
        self.assertEqual(self.post(f"/queue/{job['id']}/cancel").status, 303)
        self.assertEqual(get_job(self.app.queue_path, job["id"])["status"], "cancelled")

    def test_api_lists_pending_by_default(self):
        first, second = self.add(text="one"), self.add(text="two")
        finish(self.app.queue_path, first["id"], "done")
        r = self.api("GET", "/api/queue")
        self.assertEqual(r.status, 200)
        self.assertEqual([j["id"] for j in json.loads(r.body)["jobs"]], [second["id"]])
        self.assertEqual(len(json.loads(self.api("GET", "/api/queue", status="all").body)["jobs"]), 2)

    def test_api_done_records_applet(self):
        job = self.add("ifttt_create", pathway="gpu-4070")
        r = self.api("POST", f"/api/queue/{job['id']}/done",
                     {"status": "done", "result": "created", "applet_id": "abc", "applet_url": APPLET})
        self.assertEqual((r.status, json.loads(r.body)["status"]), (200, "done"))
        e = get_entry(load_state(self.app.state_path), "gpu-4070")
        self.assertEqual((e["applet_id"], e["applet_url"], e["ifttt"]), ("abc", APPLET, "on"))

    def test_api_unknown_job_is_404(self):
        self.assertEqual(self.api("POST", "/api/queue/0000aaaa/done", {"status": "done"}).status, 404)

    def test_api_rejects_bad_status(self):
        job = self.add(text="x")
        self.assertEqual(self.api("POST", f"/api/queue/{job['id']}/done", {"status": "pending"}).status, 400)
        self.assertEqual(self.api("POST", f"/api/queue/{job['id']}/done", {}).status, 400)
        self.assertEqual(get_job(self.app.queue_path, job["id"])["status"], "pending")
