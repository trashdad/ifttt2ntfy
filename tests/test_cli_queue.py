import io
import json
import urllib.error
from pathlib import Path

from ntfy_pathway.state import get_entry, load_state
from tests.helpers import DASH_TOKEN, CliCase, FakeOpener

TOML = ('name = "gpu-4070"\ntopic = "ift-gpu-4070"\nsubreddits = ["hardwareswap"]\n'
        'query = "title:4070"\npriority = 4\n')
JOBS = [{"id": "aaaa1111", "kind": "ifttt_disable", "pathway": "gpu-3060", "text": "", "status": "pending",
         "payload": {"applet_id": "abc", "applet_url": "https://ifttt.com/applets/abc"}},
        {"id": "bbbb2222", "kind": "ifttt_create", "pathway": "gpu-4070", "text": "", "status": "pending",
         "payload": {"toml": TOML, "topic": "ift-gpu-4070"}}]


def dashboard(req):
    if req.get_method() == "GET":
        return {"jobs": JOBS}
    return {"id": "aaaa1111", "status": json.loads(req.data)["status"]}


class CliQueueTest(CliCase):
    def setUp(self):
        super().setUp()
        with Path(self.env).open("a", encoding="utf-8") as f:
            f.write("DASHBOARD_URL=http://127.0.0.1:7777\nDASHBOARD_TOKEN=" + DASH_TOKEN + "\n")
        self.fake = FakeOpener(dashboard)

    def test_queue_list(self):
        self.assertEqual(self.run_cli("queue", "list", opener=self.fake), 0)
        self.assertEqual(self.out.getvalue(),
                         "aaaa1111  ifttt_disable  gpu-3060\nbbbb2222  ifttt_create  gpu-4070\n")
        self.assertEqual(self.fake.request.full_url, "http://127.0.0.1:7777/api/queue?status=pending")

    def test_queue_list_empty(self):
        self.assertEqual(self.run_cli("queue", "list", "--all", opener=FakeOpener({"jobs": []})), 0)
        self.assertEqual(self.out.getvalue(), "queue is empty\n")

    def test_queue_show(self):
        self.assertEqual(self.run_cli("queue", "show", "aaaa1111", opener=self.fake), 0)
        self.assertEqual(json.loads(self.out.getvalue())["payload"]["applet_id"], "abc")
        self.assertEqual(self.fake.request.full_url, "http://127.0.0.1:7777/api/queue?status=all")

    def test_queue_show_unknown_exit_2(self):
        self.assertEqual(self.run_cli("queue", "show", "cccc3333", opener=self.fake), 2)

    def test_queue_save_pathway(self):
        self.assertEqual(self.run_cli("queue", "save-pathway", "bbbb2222", opener=self.fake), 0)
        saved = self.tmp / "state" / "pathways" / "gpu-4070.toml"
        self.assertEqual(saved.read_text(encoding="utf-8"), TOML)
        self.assertIn("gpu-4070.toml", self.out.getvalue())
        self.assertEqual(self.run_cli("queue", "save-pathway", "aaaa1111", opener=self.fake), 2)

    def test_queue_done(self):
        rc = self.run_cli("queue", "done", "aaaa1111", "--result", "disabled", opener=self.fake)
        self.assertEqual(rc, 0)
        self.assertEqual(self.fake.request.full_url, "http://127.0.0.1:7777/api/queue/aaaa1111/done")
        self.assertEqual(json.loads(self.fake.request.data),
                         {"status": "done", "result": "disabled", "applet_id": "", "applet_url": ""})
        self.assertEqual(self.out.getvalue(), "aaaa1111 done\n")

    def test_queue_done_failed(self):
        self.run_cli("queue", "done", "aaaa1111", "--failed", "--result", "applet not found", opener=self.fake)
        self.assertEqual(json.loads(self.fake.request.data)["status"], "failed")
        self.assertEqual(self.out.getvalue(), "aaaa1111 failed\n")

    def test_dashboard_error_exit_1(self):
        def refused(req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, io.BytesIO(b"{}"))
        self.assertEqual(self.run_cli("queue", "list", opener=refused), 1)
        self.assertIn("401", self.err.getvalue())

    def test_state_set_and_show(self):
        rc = self.run_cli("state", "set", "gpu-3060", "--applet-id", "abc", "--ifttt", "on", "--weekly", "12")
        self.assertEqual(rc, 0)
        e = get_entry(load_state(self.tmp / "state" / "pathways.json"), "gpu-3060")
        self.assertEqual((e["applet_id"], e["ifttt"], e["weekly_matches"], e["ntfy"]), ("abc", "on", 12, "on"))
        self.assertEqual(self.run_cli("state", "show"), 0)
        self.assertIn('"ifttt": "on"', self.out.getvalue())
        self.assertEqual(self.run_cli("state", "set", "gpu-3060", "--ifttt", "maybe"), 2)