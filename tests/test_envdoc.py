import unittest

from ntfy_pathway.config import KNOWN_KEYS
from ntfy_pathway.envdoc import ENV_VARS, env_rows, mask
from tests.helpers import DASH_TOKEN


class EnvDocTest(unittest.TestCase):
    def test_one_entry_per_known_key_in_order(self):
        self.assertEqual([v.name for v in ENV_VARS], list(KNOWN_KEYS))

    def test_kinds_and_text(self):
        kinds = {v.name: v.kind for v in ENV_VARS}
        self.assertEqual([kinds[k] for k in ("DASHBOARD_TOKEN", "SECRET_SCAN_EXTRA", "NTFY_BASE_URL",
                                             "NTFY_SSH_TARGET", "ALERT_EMAIL", "DASHBOARD_PORT")],
                         ["secret", "secret", "private", "private", "private", "public"])
        self.assertEqual([v.name for v in ENV_VARS if v.required],
                         ["NTFY_BASE_URL", "NTFY_SSH_TARGET", "DASHBOARD_TOKEN"])
        self.assertTrue(all(v.kind in ("public", "private", "secret") and v.what for v in ENV_VARS))

    def test_mask(self):
        self.assertEqual(mask("", "secret"), "(not set)")
        self.assertEqual(mask("", "public"), "(not set)")
        self.assertEqual(mask("abcdefghijklmnopqrstuvwxyz123456", "secret"), "set (32 chars)")
        self.assertEqual(mask("https://ntfy.example.com", "private"), "ht***om")
        self.assertEqual(mask("short", "private"), "***")
        self.assertEqual(mask("7777", "public"), "7777")

    def test_env_rows(self):
        rows = {r["name"]: r for r in env_rows({"NTFY_BASE_URL": "https://ntfy.example.com",
                                                "DASHBOARD_PORT": "7777"})}
        self.assertEqual(len(rows), 15)
        self.assertEqual((rows["NTFY_BASE_URL"]["shown"], rows["NTFY_BASE_URL"]["status"]), ("ht***om", "ok"))
        self.assertEqual((rows["DASHBOARD_TOKEN"]["shown"], rows["DASHBOARD_TOKEN"]["status"]),
                         ("(not set)", "missing"))
        self.assertEqual(rows["ALERT_EMAIL"]["status"], "optional")
        self.assertEqual(rows["DASHBOARD_PORT"]["shown"], "7777")
        self.assertEqual(sorted(rows["DASHBOARD_PORT"]), ["name", "shown", "status", "what"])

    def test_rows_never_contain_secret_or_private_values(self):
        text = repr(env_rows({"DASHBOARD_TOKEN": DASH_TOKEN, "ALERT_EMAIL": "you@example.com",
                              "SECRET_SCAN_EXTRA": "adminname,otherbot"}))
        for value in (DASH_TOKEN, "you@example.com", "adminname"):
            self.assertNotIn(value, text)