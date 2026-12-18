from ntfy_pathway.admin import AdminError, provision
from ntfy_pathway.config import read_token, write_token
from tests.helpers import FakeRunner, TmpCase

TOKEN = "tk_" + "A" * 29
LISTED = "user bot1 (role: user, tier: none)\n"
PHONE = "user phone (role: user, tier: none)\n"


def remote(runner):
    return [cmd[2] for cmd, _ in runner.calls]


class ProvisionTest(TmpCase):
    def test_provision_writer_new_user(self):
        r = FakeRunner({"user list": PHONE,
                        "token add": f"token {TOKEN} created for user bot1, never expires\n"})
        res = provision(self.s, "bot1", "bot1", runner=r)
        self.assertEqual([c.split("ntfy ntfy ", 1)[1] for c in remote(r)],
                         ["user list", "user add --role=user bot1",
                          "access bot1 'bot1-*' write-only", "token add bot1"])
        password = r.calls[1][1]
        self.assertTrue(password.endswith("\n"))
        self.assertNotIn(password.strip(), " ".join(r.calls[1][0]))
        self.assertEqual(read_token(self.s, "bot1"), TOKEN)
        self.assertEqual((res.created, res.permission, res.pattern, res.password),
                         (True, "write-only", "bot1-*", None))

    def test_provision_is_idempotent(self):
        write_token(self.s, "bot1", TOKEN)
        r = FakeRunner({"user list": LISTED})
        res = provision(self.s, "bot1", "bot1", runner=r)
        self.assertEqual(len(r.calls), 2)
        self.assertFalse(res.created)
        self.assertEqual(read_token(self.s, "bot1"), TOKEN)

    def test_provision_rotate_replaces_token(self):
        write_token(self.s, "bot1", TOKEN)
        new = "tk_" + "B" * 29
        r = FakeRunner({"user list": LISTED, "token add": f"token {new} created"})
        provision(self.s, "bot1", "bot1", rotate=True, runner=r)
        self.assertIn(f"token remove bot1 {TOKEN}", remote(r)[2])
        self.assertEqual(read_token(self.s, "bot1"), new)

    def test_provision_reader_new_user_returns_password_once(self):
        r = FakeRunner({"user list": ""})
        res = provision(self.s, "phone", "ift", read=True, runner=r)
        self.assertGreaterEqual(len(res.password), 20)
        self.assertIn("access phone 'ift-*' read-only", remote(r)[2])
        self.assertFalse(any("token" in c for c in remote(r)))
        self.assertIsNone(res.token_path)

    def test_reader_existing_keeps_password_unless_rotate(self):
        self.assertIsNone(provision(self.s, "phone", "ift", read=True,
                                    runner=FakeRunner({"user list": PHONE})).password)
        rot = FakeRunner({"user list": PHONE})
        self.assertIsNotNone(provision(self.s, "phone", "ift", read=True, rotate=True,
                                       runner=rot).password)
        self.assertTrue(any("user change-pass phone" in c for c in remote(rot)))

    def test_provision_rejects_unsafe_names(self):
        r = FakeRunner()
        for user, prefix in [("bot;rm -rf /", "ift"), ("bot1", "IFT X"), ("bot1", "ift*"), ("", "ift")]:
            with self.assertRaises(ValueError):
                provision(self.s, user, prefix, runner=r)
        self.assertEqual(r.calls, [])

    def test_remote_failure_raises_admin_error(self):
        with self.assertRaisesRegex(AdminError, "something broke"):
            provision(self.s, "bot1", "bot1",
                      runner=FakeRunner(returncode=1, stderr="error: something broke"))

    def test_provision_rejects_newline_and_option_like_names(self):
        r = FakeRunner()
        for user, prefix in [("bot1\n", "ift"), ("bot1", "ift\n"), ("--reset", "ift"),
                             ("-r", "ift"), ("bot1", "-x"), ("bot1", "--reset")]:
            with self.assertRaises(ValueError):
                provision(self.s, user, prefix, runner=r)
        self.assertEqual(r.calls, [])

    def test_provision_accepts_inner_dash_and_underscore(self):
        r = FakeRunner({"user list": ""})
        res = provision(self.s, "bot-1_a", "ift_x-y", read=True, runner=r)
        self.assertEqual(res.pattern, "ift_x-y-*")
        self.assertIn("access bot-1_a 'ift_x-y-*' read-only", remote(r)[2])

    def test_remote_failure_message_is_one_line(self):
        cases = [("Warning: Permanently added 'ntfy-host' to the list of known hosts.\r\n"
                  "error: user bot1 already exists\r\n", "error: user bot1 already exists"),
                 ("", "remote command failed (exit 255)")]
        for stderr, expected in cases:
            with self.assertRaises(AdminError) as cm:
                provision(self.s, "bot1", "bot1",
                          runner=FakeRunner(returncode=255, stderr=stderr))
            self.assertEqual(str(cm.exception), expected)
