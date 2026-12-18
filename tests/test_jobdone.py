from ntfy_pathway.jobdone import complete_job
from ntfy_pathway.jobqueue import enqueue, list_jobs
from ntfy_pathway.state import get_entry, load_state, update_entry
from tests.helpers import TmpCase

APPLET = "https://ifttt.com/applets/abc"


class JobDoneTest(TmpCase):
    def setUp(self):
        super().setUp()
        self.sp = self.tmp / "state" / "pathways.json"
        self.q = self.tmp / "state" / "queue.jsonl"

    def entry(self, name="gpu-3060"):
        return get_entry(load_state(self.sp), name)

    def test_disable_done_marks_applet_off(self):
        update_entry(self.sp, "gpu-3060", ntfy="off", ifttt="pending_off")
        job = enqueue(self.q, "ifttt_disable", pathway="gpu-3060")
        done = complete_job(self.sp, self.q, job["id"], "done", result="disabled")
        self.assertEqual((done["status"], done["result"]), ("done", "disabled"))
        self.assertEqual(self.entry()["ifttt"], "off")

    def test_enable_done_marks_applet_on(self):
        update_entry(self.sp, "gpu-3060", ifttt="pending_on")
        job = enqueue(self.q, "ifttt_enable", pathway="gpu-3060")
        complete_job(self.sp, self.q, job["id"], "done")
        self.assertEqual(self.entry()["ifttt"], "on")

    def test_create_done_saves_applet(self):
        job = enqueue(self.q, "ifttt_create", pathway="gpu-4070")
        complete_job(self.sp, self.q, job["id"], "done", applet_id="abc", applet_url=APPLET)
        e = self.entry("gpu-4070")
        self.assertEqual((e["applet_id"], e["applet_url"], e["ifttt"]), ("abc", APPLET, "on"))
        self.assertEqual(list_jobs(self.q, "pending"), [])

    def test_create_done_while_deactivated_queues_disable(self):
        update_entry(self.sp, "gpu-4070", ntfy="off")
        job = enqueue(self.q, "ifttt_create", pathway="gpu-4070")
        complete_job(self.sp, self.q, job["id"], "done", applet_id="abc", applet_url=APPLET)
        pending = list_jobs(self.q, "pending")
        self.assertEqual([(j["kind"], j["pathway"], j["payload"]) for j in pending],
                         [("ifttt_disable", "gpu-4070", {"applet_id": "abc", "applet_url": APPLET})])
        self.assertEqual(self.entry("gpu-4070")["ifttt"], "pending_off")

    def test_failed_changes_no_state(self):
        update_entry(self.sp, "gpu-3060", ntfy="off", ifttt="pending_off")
        job = enqueue(self.q, "ifttt_disable", pathway="gpu-3060")
        complete_job(self.sp, self.q, job["id"], "failed", result="applet not found")
        self.assertEqual(self.entry()["ifttt"], "pending_off")
        self.assertEqual(len(list_jobs(self.q, "failed")), 1)

    def test_prompt_done_touches_no_state(self):
        job = enqueue(self.q, "prompt", text="x")
        complete_job(self.sp, self.q, job["id"], "done", result="answered")
        self.assertFalse(self.sp.exists())

    def test_unknown_job_raises_key_error(self):
        with self.assertRaises(KeyError):
            complete_job(self.sp, self.q, "nope0000", "done")