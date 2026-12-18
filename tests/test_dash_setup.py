import ntfy_pathway.dash_setup  # noqa: F401  (registers the routes)
from tests.helpers import DASH_TOKEN, DashCase, make_settings

INSPECT = ("NTFY_BASE_URL=https://ntfy.example.com\nNTFY_SMTP_SENDER_ADDR=smtp.example.com\n"
           "NTFY_SMTP_SENDER_USER=you@example.com\nNTFY_SMTP_SENDER_PASS=hunter2hunter2\n"
           "NTFY_SMTP_SENDER_FROM=you@example.com\n")


class SetupTest(DashCase):
    env = {"NTFY_BASE_URL": "https://ntfy.example.com", "DASHBOARD_TOKEN": DASH_TOKEN,
           "ALERT_EMAIL": "you@example.com", "SECRET_SCAN_EXTRA": "adminname"}

    def test_setup_page_masks_values(self):
        r = self.get("/setup")
        self.assertEqual(r.status, 200)
        for part in ["DASHBOARD_TOKEN", "set (27 chars)", "NTFY_SSH_TARGET", "https://ifttt.com/my_applets",
                     'action="/setup/check-server"', 'action="/email/test"']:
            self.assertIn(part, r.body)
        for secret in [DASH_TOKEN, "you@example.com", "adminname"]:
            self.assertNotIn(secret, r.body)

    def test_check_server_reports_smtp_problem(self):
        self.runner.outputs = {"docker inspect": INSPECT}
        r = self.post("/setup/check-server")
        self.assertEqual(r.status, 200)
        self.assertIn("NTFY_SMTP_SENDER_ADDR has no port", r.body)
        for secret in ["hunter2hunter2", "smtp.example.com", "you@example.com"]:
            self.assertNotIn(secret, r.body)

    def test_check_server_ssh_failure_is_502(self):
        self.runner.returncode, self.runner.stderr = 255, "ssh: no route to host"
        self.assertEqual(self.post("/setup/check-server").status, 502)

    def test_email_test_sends_with_email_parameter(self):
        self.app.settings = make_settings(self.tmp, alert_email="you@example.com")
        r = self.post("/email/test")
        self.assertEqual(r.status, 200)
        self.assertEqual(self.opener.request.full_url, "https://ntfy.example.com/ift-admin"
                         "?title=ifttt2ntfy%20test%20email&email=you%40example.com")
        self.assertNotIn("you@example.com", r.body)

    def test_email_test_needs_address(self):
        self.assertEqual(self.post("/email/test").status, 400)
        self.assertIsNone(self.opener.request)
