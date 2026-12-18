import io
import subprocess
import unittest

from ntfy_pathway.secret_scan import blocked_values, find_leaks, main
from tests.helpers import TmpCase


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


TOK = "tk_" + "Z" * 29


class SecretScanMainTest(TmpCase):
    def setUp(self):
        super().setUp()
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=self.repo, check=True)
        self.buf = io.StringIO()
        self.plain_dir = self.tmp / "plain"
        self.plain_dir.mkdir()

    def test_main_blocks_token_in_non_ascii_name(self):
        # write "café.md" containing TOK, git add it
        (self.repo / "café.md").write_text(f"hello {TOK}\n", encoding="utf-8")
        subprocess.run(["git", "add", "café.md"], cwd=self.repo, check=True)
        rc = main([], cwd=self.repo, out=self.buf)
        self.assertEqual(rc, 1)
        self.assertIn("café.md: ntfy token", self.buf.getvalue())
        self.assertNotIn(TOK, self.buf.getvalue())

    def test_main_blocks_token_in_name_with_leading_space(self):
        # write " lead.md" (leading space) containing TOK, git add it
        (self.repo / " lead.md").write_text(f"hello {TOK}\n", encoding="utf-8")
        subprocess.run(["git", "add", " lead.md"], cwd=self.repo, check=True)
        self.assertEqual(main([], cwd=self.repo, out=self.buf), 1)
        self.assertIn(" lead.md: ntfy token", self.buf.getvalue())

    def test_main_blocks_token_in_renamed_file(self):
        # commit a clean "a.md" ("hello\n"), then `git mv a.md b.md`, append TOK to b.md, git add b.md
        (self.repo / "a.md").write_text("hello\n", encoding="utf-8")
        subprocess.run(["git", "add", "a.md"], cwd=self.repo, check=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
                        "commit", "-qm", "x"], cwd=self.repo, check=True)
        subprocess.run(["git", "mv", "a.md", "b.md"], cwd=self.repo, check=True)
        (self.repo / "b.md").write_text(f"hello {TOK}\n", encoding="utf-8")
        subprocess.run(["git", "add", "b.md"], cwd=self.repo, check=True)
        self.assertEqual(main([], cwd=self.repo, out=self.buf), 1)
        self.assertIn("b.md: ntfy token", self.buf.getvalue())

    def test_main_all_scans_non_ascii_names(self):
        # commit "café.md" containing TOK with: git -c core.hooksPath=/dev/null -c user.name=t -c user.email=t@example.com commit -qm x
        (self.repo / "café.md").write_text(f"hello {TOK}\n", encoding="utf-8")
        subprocess.run(["git", "add", "café.md"], cwd=self.repo, check=True)
        subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "user.name=t",
                        "-c", "user.email=t@example.com", "commit", "-qm", "x"],
                       cwd=self.repo, check=True)
        self.assertEqual(main(["--all"], cwd=self.repo, out=self.buf), 1)
        self.assertIn("café.md: ntfy token", self.buf.getvalue())

    def test_main_outside_repo_returns_1_without_traceback(self):
        # cwd = a temp dir that is NOT a git repo
        self.assertEqual(main([], cwd=self.plain_dir, out=self.buf), 1)
        self.assertIn("secret scan: git failed", self.buf.getvalue())
        self.assertNotIn("Traceback", self.buf.getvalue())
