import ntfy_pathway.dash_searches  # noqa: F401  (registers the routes)
from ntfy_pathway.jobqueue import list_jobs
from ntfy_pathway.state import get_entry, load_state, update_entry
from tests.helpers import DashCase

APPLET = "https://ifttt.com/applets/abc"


class SearchesTest(DashCase):
    def set(self, **changes):
        update_entry(self.app.state_path, "gpu-3060", **changes)

    def state(self):
        e = get_entry(load_state(self.app.state_path), "gpu-3060")
        return e["ntfy"], e["ifttt"]

    def remote(self):
        return [cmd[2] for cmd, _ in self.runner.calls]

    def test_list_shows_search_and_buttons(self):
        self.set(ifttt="on", weekly_matches=10, applet_url=APPLET)
        r = self.get("/")
        self.assertEqual(r.status, 200)
        for part in ["gpu-3060", "ift-gpu-3060", 'action="/searches/gpu-3060/deactivate"', APPLET, "1505",
                     'class="badge active"', 'action="/searches/gpu-3060/test"', 'href="/new"']:
            self.assertIn(part, r.body)
        self.assertNotIn('action="/searches/gpu-3060/reactivate"', r.body)

    def test_list_shows_reactivate_when_off(self):
        self.set(ntfy="off", ifttt="off")
        r = self.get("/")
        self.assertIn('action="/searches/gpu-3060/reactivate"', r.body)
        self.assertIn('class="badge off"', r.body)

    def test_deactivate_needs_confirmation(self):
        self.set(ifttt="on")
        r = self.post("/searches/gpu-3060/deactivate")
        self.assertEqual(r.status, 200)
        self.assertIn('<input type="hidden" name="confirm" value="yes">', r.body)
        self.assertEqual(self.runner.calls, [])
        self.assertEqual(list_jobs(self.app.queue_path), [])
        self.assertEqual(self.state(), ("on", "on"))

    def test_deactivate_confirmed(self):
        self.set(ifttt="on", applet_url=APPLET)
        r = self.post("/searches/gpu-3060/deactivate", confirm="yes")
        self.assertEqual(r.status, 200)
        self.assertEqual(self.remote(), ["docker exec ntfy ntfy access ifttt ift-gpu-3060 deny"])
        self.assertEqual(self.state(), ("off", "pending_off"))
        job = list_jobs(self.app.queue_path, "pending")[0]
        for part in [job["id"], "IFTTT still spends credits", APPLET]:
            self.assertIn(part, r.body)

    def test_deactivate_reports_ssh_failure(self):
        self.set(ifttt="on")
        self.runner.returncode, self.runner.stderr = 255, "ssh: connect failed"
        r = self.post("/searches/gpu-3060/deactivate", confirm="yes")
        self.assertEqual(r.status, 200)
        self.assertIn("Could not reach the ntfy server", r.body)
        self.assertIn("connect failed", r.body)
        self.assertEqual(self.state(), ("on", "pending_off"))

    def test_reactivate_confirmed(self):
        self.set(ntfy="off", ifttt="off")
        self.assertIn('name="confirm" value="yes"', self.post("/searches/gpu-3060/reactivate").body)
        self.assertEqual(self.runner.calls, [])
        self.assertEqual(self.post("/searches/gpu-3060/reactivate", confirm="yes").status, 200)
        self.assertEqual(self.remote(), ["docker exec ntfy ntfy access --reset ifttt ift-gpu-3060"])
        self.assertEqual(self.state(), ("on", "pending_on"))

    def test_reactivate_result_does_not_say_credits_are_still_spent(self):
        self.set(ntfy="off", ifttt="off")
        r = self.post("/searches/gpu-3060/reactivate", confirm="yes")
        self.assertIn("Credits are spent again once the IFTTT applet is switched on", r.body)
        self.assertNotIn("still spends credits", r.body)

    def test_unknown_search_is_404(self):
        self.assertEqual(self.post("/searches/nope/deactivate", confirm="yes").status, 404)
        self.assertEqual(self.runner.calls, [])

    def test_send_test_alert(self):
        r = self.post("/searches/gpu-3060/test")
        self.assertEqual(r.status, 200)
        self.assertEqual(self.opener.request.full_url, "https://ntfy.example.com/ift-gpu-3060"
                         "?title=Dashboard%20test%3A%20gpu-3060&priority=5")
