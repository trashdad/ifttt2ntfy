import unittest

from ntfy_pathway.secret_scan import blocked_values, find_leaks


class BlockedValuesTest(unittest.TestCase):
    def test_derives_hosts_and_extras(self):
        b = blocked_values({"NTFY_BASE_URL": "https://ntfy.secret-domain.test",
                            "NTFY_SSH_TARGET": "root@bighost", "ALERT_EMAIL": "me@mail.test",
                            "SECRET_SCAN_EXTRA": "adminname, otherbot", "NTFY_CONTAINER": "ntfy"})
        self.assertEqual(b, {
            "NTFY_BASE_URL": "https://ntfy.secret-domain.test",
            "NTFY_BASE_URL host": "ntfy.secret-domain.test",
            "NTFY_SSH_TARGET": "root@bighost", "NTFY_SSH_TARGET host": "bighost",
            "ALERT_EMAIL": "me@mail.test",
            "SECRET_SCAN_EXTRA[0]": "adminname", "SECRET_SCAN_EXTRA[1]": "otherbot"})

    def test_skips_values_shorter_than_4(self):
        self.assertEqual(blocked_values({"SECRET_SCAN_EXTRA": "ab,abcd"}),
                         {"SECRET_SCAN_EXTRA[1]": "abcd"})

    def test_skips_placeholders_and_loopback(self):
        self.assertEqual(blocked_values({
            "NTFY_BASE_URL": "https://ntfy.example.com", "NTFY_SSH_TARGET": "root@ntfy-host",
            "ALERT_EMAIL": "you@example.com", "DASHBOARD_BIND": "127.0.0.1",
            "DASHBOARD_URL": "http://127.0.0.1:7777"}), {})

    def test_dashboard_keys(self):
        self.assertEqual(blocked_values({"DASHBOARD_TOKEN": "s3cretTokenValue",
                                         "DASHBOARD_BIND": "192.0.2.9",
                                         "DASHBOARD_URL": "http://dash.secret.test:7777"}),
                         {"DASHBOARD_TOKEN": "s3cretTokenValue", "DASHBOARD_BIND": "192.0.2.9",
                          "DASHBOARD_URL": "http://dash.secret.test:7777",
                          "DASHBOARD_URL host": "dash.secret.test"})


class FindLeaksTest(unittest.TestCase):
    def test_token(self):
        self.assertEqual(find_leaks("x tk_" + "A1" * 14 + "b y", {}), ["ntfy token"])

    def test_blocked_value_case_insensitive(self):
        self.assertEqual(find_leaks("see NTFY.Secret-Domain.test",
                                    {"host": "ntfy.secret-domain.test"}), ["host"])

    def test_clean(self):
        self.assertEqual(find_leaks("https://ntfy.example.com",
                                    {"host": "ntfy.secret-domain.test"}), [])
