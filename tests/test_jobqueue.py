from ntfy_pathway.jobqueue import cancel_pending, clean_text, enqueue, finish, get_job, list_jobs
from tests.helpers import TmpCase


class QueueTest(TmpCase):
    def setUp(self):
        super().setUp()
        self.q = self.tmp / "state" / "queue.jsonl"

    def test_enqueue_and_list(self):
        j = enqueue(self.q, "prompt", text="hello", now="2026-01-02T03:04:05Z", new_id="aaaa1111")
        self.assertEqual(j, {"id": "aaaa1111", "created": "2026-01-02T03:04:05Z", "kind": "prompt",
                             "pathway": "", "text": "hello", "payload": {}, "status": "pending",
                             "done_at": "", "result": ""})
        enqueue(self.q, "ifttt_disable", pathway="gpu-3060", new_id="bbbb2222")
        self.assertEqual([x["id"] for x in list_jobs(self.q)], ["aaaa1111", "bbbb2222"])
        self.assertEqual(len(self.q.read_text(encoding="utf-8").splitlines()), 2)
        self.assertEqual(get_job(self.q, "bbbb2222")["pathway"], "gpu-3060")

    def test_default_id_and_time(self):
        j = enqueue(self.q, "prompt", text="x")
        self.assertRegex(j["id"], r"^[0-9a-f]{8}$")
        self.assertRegex(j["created"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")

    def test_rejects_unknown_kind(self):
        with self.assertRaises(ValueError):
            enqueue(self.q, "run_shell", text="x")
        self.assertEqual(list_jobs(self.q), [])

    def test_finish(self):
        enqueue(self.q, "prompt", text="x", new_id="aaaa1111")
        j = finish(self.q, "aaaa1111", "done", result="ok", now="2026-01-02T04:00:00Z")
        self.assertEqual((j["status"], j["result"], j["done_at"]), ("done", "ok", "2026-01-02T04:00:00Z"))
        self.assertEqual(list_jobs(self.q, "pending"), [])
        self.assertEqual(len(list_jobs(self.q, "done")), 1)
        with self.assertRaises(ValueError):
            finish(self.q, "aaaa1111", "done")
        with self.assertRaises(KeyError):
            finish(self.q, "nope0000", "done")

    def test_finish_rejects_bad_status(self):
        enqueue(self.q, "prompt", text="x", new_id="aaaa1111")
        with self.assertRaises(ValueError):
            finish(self.q, "aaaa1111", "pending")
        self.assertEqual(get_job(self.q, "aaaa1111")["status"], "pending")

    def test_cancel_pending(self):
        enqueue(self.q, "ifttt_disable", pathway="gpu-3060", new_id="a1")
        enqueue(self.q, "ifttt_disable", pathway="other", new_id="a2")
        self.assertEqual(cancel_pending(self.q, "ifttt_disable", "gpu-3060"), 1)
        self.assertEqual([(x["id"], x["status"]) for x in list_jobs(self.q)],
                         [("a1", "cancelled"), ("a2", "pending")])

    def test_clean_text(self):
        self.assertEqual(clean_text("  add a 4070 search\x00\x07\r\nplease  "), "add a 4070 search\nplease")
        for bad in ["", "   ", "x" * 2001]:
            with self.assertRaises(ValueError):
                clean_text(bad)
