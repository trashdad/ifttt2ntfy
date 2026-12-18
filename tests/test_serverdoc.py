from ntfy_pathway.admin import AdminError
from ntfy_pathway.serverdoc import fetch_container_env, inspect_command, server_rows, smtp_findings
from tests.helpers import FakeRunner, TmpCase

GOOD = {"NTFY_BASE_URL": "https://ntfy.example.com", "NTFY_SMTP_SENDER_ADDR": "smtp.example.com:587",
        "NTFY_SMTP_SENDER_USER": "you@example.com", "NTFY_SMTP_SENDER_PASS": "hunter2hunter2",
        "NTFY_SMTP_SENDER_FROM": "you@example.com"}


class ServerDocTest(TmpCase):
    def test_inspect_command(self):
        self.assertEqual(inspect_command(self.s), [
            "ssh", "root@ntfy-host",
            "docker inspect ntfy --format '{{range .Config.Env}}{{println .}}{{end}}'"])

    def test_fetch_parses_lines(self):
        r = FakeRunner({"docker inspect": "PATH=/usr/bin\nNTFY_BASE_URL=https://ntfy.example.com\n"
                                          "NTFY_AUTH_DEFAULT_ACCESS=deny-all\nA=b=c\n\nnoequals\n"})
        self.assertEqual(fetch_container_env(self.s, runner=r),
                         {"PATH": "/usr/bin", "NTFY_BASE_URL": "https://ntfy.example.com",
                          "NTFY_AUTH_DEFAULT_ACCESS": "deny-all", "A": "b=c"})

    def test_fetch_failure_raises_admin_error(self):
        with self.assertRaisesRegex(AdminError, "No such object"):
            fetch_container_env(self.s, runner=FakeRunner(returncode=1, stderr="Error: No such object: ntfy"))

    def test_smtp_good_config_has_no_findings(self):
        self.assertEqual(smtp_findings(GOOD), [])

    def test_smtp_bare_host_needs_port(self):
        self.assertEqual(smtp_findings({**GOOD, "NTFY_SMTP_SENDER_ADDR": "smtp.example.com"}),
                         ["NTFY_SMTP_SENDER_ADDR has no port; it must be host:port, for example ending in :587"])

    def test_smtp_port_465_warns(self):
        self.assertEqual(smtp_findings({**GOOD, "NTFY_SMTP_SENDER_ADDR": "smtp.example.com:465"}),
                         ["NTFY_SMTP_SENDER_ADDR uses port 465; ntfy needs a STARTTLS port, normally 587"])

    def test_smtp_missing_everything(self):
        self.assertEqual(smtp_findings({}), [
            "NTFY_BASE_URL is not set", "NTFY_SMTP_SENDER_ADDR is not set",
            "NTFY_SMTP_SENDER_USER is not set", "NTFY_SMTP_SENDER_PASS is not set",
            "NTFY_SMTP_SENDER_FROM is not set"])

    def test_server_rows_mask_values(self):
        got = server_rows({**GOOD, "NTFY_AUTH_DEFAULT_ACCESS": "deny-all"})
        rows = {r["name"]: r for r in got}
        self.assertEqual(len(got), 9)
        self.assertEqual(rows["NTFY_SMTP_SENDER_PASS"]["shown"], "set (14 chars)")
        self.assertEqual(rows["NTFY_AUTH_DEFAULT_ACCESS"]["shown"], "deny-all")
        self.assertEqual((rows["NTFY_UPSTREAM_BASE_URL"]["shown"], rows["NTFY_UPSTREAM_BASE_URL"]["status"]),
                         ("(not set)", "missing"))
        for value in ("hunter2hunter2", "smtp.example.com", "you@example.com"):
            self.assertNotIn(value, repr(got))
