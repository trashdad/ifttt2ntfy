from pathlib import Path

from ntfy_pathway.jobqueue import list_jobs
from ntfy_pathway.pathway import load_pathway
from ntfy_pathway.state import get_entry, load_state, update_entry
from ntfy_pathway.toggle import deactivate, deny_access, reactivate, reset_access
from tests.helpers import FakeRunner, TmpCase

APPLET = {"applet_id": "abc", "applet_url": "https://ifttt.com/applets/abc"}


class ToggleTest(TmpCase):
    def setUp(self):
        super().setUp()
        self.sp = self.tmp / "state" / "pathways.json"
        self.q = self.tmp / "state" / "queue.jsonl"
        self.p = load_pathway(Path("pathways/gpu-3060.toml"))
        self.r = FakeRunner()

    def go(self, fn, runner=None):
        return fn(self.s, self.p, state_path=self.sp, queue_path=self.q, runner=runner or self.r)

    def state(self):
        e = get_entry(load_state(self.sp), "gpu-3060")
        return e["ntfy"], e["ifttt"]

    def test_deactivate_denies_topic_and_queues_disable(self):
        update_entry(self.sp, "gpu-3060", ifttt="on", **APPLET)
        res = self.go(deactivate)
        self.assertEqual([cmd for cmd, _ in self.r.calls],
                         [["ssh", "root@ntfy-host", "docker exec ntfy ntfy access ifttt ift-gpu-3060 deny"]])
        job = list_jobs(self.q, "pending")[0]
        self.assertEqual((job["kind"], job["pathway"], job["payload"]), ("ifttt_disable", "gpu-3060", APPLET))
        self.assertEqual(self.state(), ("off", "pending_off"))
        self.assertEqual((res.ntfy_ok, res.ifttt, res.job_id), (True, "pending_off", job["id"]))

    def test_deactivate_twice_queues_once(self):
        update_entry(self.sp, "gpu-3060", ifttt="on", **APPLET)
        self.go(deactivate)
        self.go(deactivate)
        self.assertEqual(len(list_jobs(self.q)), 1)

    def test_deactivate_still_queues_when_ssh_fails(self):
        update_entry(self.sp, "gpu-3060", ifttt="on", **APPLET)
        res = self.go(deactivate, FakeRunner(returncode=255, stderr="ssh: connect failed"))
        self.assertFalse(res.ntfy_ok)
        self.assertIn("connect failed", res.ntfy_error)
        self.assertEqual(self.state(), ("on", "pending_off"))
        self.assertEqual(len(list_jobs(self.q, "pending")), 1)

    def test_reactivate_cancels_pending_disable(self):
        update_entry(self.sp, "gpu-3060", ifttt="on", **APPLET)
        self.go(deactivate)
        res = self.go(reactivate)
        self.assertEqual(self.r.calls[1][0],
                         ["ssh", "root@ntfy-host", "docker exec ntfy ntfy access --reset ifttt ift-gpu-3060"])
        self.assertEqual(self.state(), ("on", "on"))
        self.assertEqual(list_jobs(self.q, "pending"), [])
        self.assertEqual((res.cancelled, res.job_id), (1, ""))

    def test_reactivate_queues_enable_when_applet_is_off(self):
        update_entry(self.sp, "gpu-3060", ntfy="off", ifttt="off", **APPLET)
        res = self.go(reactivate)
        job = list_jobs(self.q, "pending")[0]
        self.assertEqual((job["kind"], job["payload"], res.job_id), ("ifttt_enable", APPLET, job["id"]))
        self.assertEqual(self.state(), ("on", "pending_on"))

    def test_deactivate_cancels_pending_enable(self):
        update_entry(self.sp, "gpu-3060", ntfy="off", ifttt="off", **APPLET)
        self.go(reactivate)
        self.go(deactivate)
        self.assertEqual(self.state(), ("off", "off"))
        self.assertEqual(list_jobs(self.q, "pending"), [])

    def test_no_applet_means_no_job(self):
        self.go(deactivate)
        self.assertEqual(self.state(), ("off", "none"))
        self.assertEqual(list_jobs(self.q), [])

    def test_reset_and_deny_refuse_unsafe_names(self):
        for user, topic in [("", "ift-gpu-3060"), ("ifttt", ""), ("ifttt", "ift-*"),
                            ("if ttt", "ift-gpu-3060"), ("ifttt", "a b")]:
            with self.assertRaises(ValueError):
                reset_access(self.s, user, topic, runner=self.r)
            with self.assertRaises(ValueError):
                deny_access(self.s, user, topic, runner=self.r)
        self.assertEqual(self.r.calls, [])

    def test_reset_and_deny_refuse_option_like_topics(self):
        for topic in ["--reset", "-r", "-", "ift-gpu-3060\n"]:
            with self.assertRaises(ValueError):
                reset_access(self.s, "ifttt", topic, runner=self.r)
            with self.assertRaises(ValueError):
                deny_access(self.s, "ifttt", topic, runner=self.r)
        self.assertEqual(self.r.calls, [])

    def test_deactivate_still_queues_when_ssh_cannot_start(self):
        def no_ssh(cmd, **kw):
            raise FileNotFoundError(2, "No such file or directory", "ssh")
        update_entry(self.sp, "gpu-3060", ifttt="on", **APPLET)
        res = self.go(deactivate, no_ssh)
        self.assertEqual((res.ntfy_ok, res.ntfy_error), (False, "could not run ssh: No such file or directory"))
        self.assertEqual(self.state(), ("on", "pending_off"))
        self.assertEqual(len(list_jobs(self.q, "pending")), 1)
