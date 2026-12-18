from urllib.parse import parse_qs, urlsplit

from tests.helpers import CliCase, FakeOpener, FakeRunner


def echo(req):
    q = parse_qs(urlsplit(req.full_url).query)
    acts = [a.split(", ") for a in q["actions"][0].split("; ")]
    return {"id": "m1", "title": q["title"][0], "click": q["click"][0],
            "actions": [{"action": a[0], "label": a[1], "url": a[2]} for a in acts]}


def truncating(req):
    return {**echo(req), "title": "SELFTEST [USA-NY] [H] RTX 3060 12GB "}


class CliAdminTest(CliCase):
    def test_provision_reader_prints_password_once(self):
        rc = self.run_cli("provision", "phone", "--prefix", "ift", "--read",
                          runner=FakeRunner({"user list": ""}))
        self.assertEqual(rc, 0)
        self.assertIn("user phone: read-only on ift-*; password (shown once): ", self.out.getvalue())

    def test_provision_writer_reports_token_path(self):
        new = "tk_" + "D" * 29
        rc = self.run_cli("provision", "bot1", "--prefix", "bot1",
                          runner=FakeRunner({"user list": "", "token add": f"token {new} created"}))
        self.assertEqual(rc, 0)
        self.assertIn("user bot1: write-only on bot1-*; token saved to ", self.out.getvalue())
        self.assertNotIn(new, self.out.getvalue())

    def test_provision_failure_exit_1(self):
        rc = self.run_cli("provision", "bot1", "--prefix", "bot1",
                          runner=FakeRunner(returncode=1, stderr="error: boom"))
        self.assertEqual(rc, 1)
        self.assertIn("boom", self.err.getvalue())

    def test_provision_bad_name_exit_2(self):
        self.assertEqual(self.run_cli("provision", "bot;x", "--prefix", "ift", runner=FakeRunner()), 2)

    def test_selftest_reports_ok(self):
        self.assertEqual(self.run_cli("selftest", "pathways/gpu-3060.toml", opener=FakeOpener(echo)), 0)
        self.assertIn("OK: ntfy accepted the hostile title (message m1)", self.out.getvalue())

    def test_selftest_detects_mangled_title(self):
        rc = self.run_cli("selftest", "pathways/gpu-3060.toml", opener=FakeOpener(truncating))
        self.assertEqual(rc, 1)
        self.assertIn("MISMATCH: title", self.out.getvalue())
