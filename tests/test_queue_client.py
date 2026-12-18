import io
import json
import unittest
import urllib.error

from ntfy_pathway.config import ConfigError
from ntfy_pathway.queue_client import DashboardError, api, format_job
from tests.helpers import DASH_TOKEN, FakeOpener

ENV = {"DASHBOARD_URL": "http://127.0.0.1:7777/", "DASHBOARD_TOKEN": DASH_TOKEN}


class QueueClientTest(unittest.TestCase):
    def test_get(self):
        fake = FakeOpener({"jobs": []})
        self.assertEqual(api(ENV, "GET", "/api/queue?status=pending", opener=fake), {"jobs": []})
        self.assertEqual(fake.request.full_url, "http://127.0.0.1:7777/api/queue?status=pending")
        self.assertEqual(fake.request.get_method(), "GET")
        self.assertEqual(fake.request.get_header("Authorization"), "Bearer " + DASH_TOKEN)
        self.assertIsNone(fake.request.data)

    def test_post_json(self):
        fake = FakeOpener({"status": "done"})
        api(ENV, "POST", "/api/queue/aaaa1111/done", {"status": "done"}, opener=fake)
        self.assertEqual(fake.request.get_method(), "POST")
        self.assertEqual(json.loads(fake.request.data), {"status": "done"})
        self.assertEqual(fake.request.get_header("Content-type"), "application/json")

    def test_requires_config(self):
        for env in [{}, {"DASHBOARD_URL": "http://127.0.0.1:7777"}, {"DASHBOARD_TOKEN": DASH_TOKEN}]:
            with self.assertRaises(ConfigError):
                api(env, "GET", "/api/queue", opener=FakeOpener())

    def test_http_error(self):
        def refused(req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {},
                                         io.BytesIO(b'{"error": "unauthorized"}'))
        with self.assertRaisesRegex(DashboardError, "401"):
            api(ENV, "GET", "/api/queue", opener=refused)

    def test_unreachable(self):
        def down(req, timeout=None):
            raise urllib.error.URLError("no route")
        with self.assertRaisesRegex(DashboardError, "unreachable"):
            api(ENV, "GET", "/api/queue", opener=down)

    def test_format_job(self):
        self.assertEqual(format_job({"id": "aaaa1111", "kind": "ifttt_disable", "pathway": "gpu-3060",
                                     "text": ""}), "aaaa1111  ifttt_disable  gpu-3060")
        self.assertEqual(format_job({"id": "bbbb2222", "kind": "prompt", "pathway": "",
                                     "text": "please add\na 4070 search"}),
                         "bbbb2222  prompt  -  please add a 4070 search")
