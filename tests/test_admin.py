import subprocess

from ntfy_pathway.admin import AdminError, remote_command, run_ntfy
from ntfy_pathway.config import ConfigError
from tests.helpers import FakeRunner, TmpCase, make_settings


class RunNtfyTest(TmpCase):
    def test_remote_command_shapes(self):
        self.assertEqual(remote_command(self.s, ["access", "bot1", "ift-*", "write-only"]),
                         ["ssh", "root@ntfy-host", "docker exec ntfy ntfy access bot1 'ift-*' write-only"])
        self.assertEqual(
            remote_command(self.s, ["user", "add", "--role=user", "bot1"], with_password=True),
            ["ssh", "root@ntfy-host",
             "read -r NTFY_PASSWORD && export NTFY_PASSWORD && "
             "docker exec -e NTFY_PASSWORD ntfy ntfy user add --role=user bot1"])

    def test_returns_stdout_and_stderr(self):
        r = FakeRunner({"user list": "out\n"}, stderr="err\n")
        self.assertEqual(run_ntfy(self.s, ["user", "list"], runner=r), "out\nerr\n")
        self.assertEqual(r.calls, [(["ssh", "root@ntfy-host", "docker exec ntfy ntfy user list"], None)])

    def test_password_goes_on_stdin_only(self):
        r = FakeRunner()
        run_ntfy(self.s, ["user", "add", "--role=user", "bot1"], password="pw-123456", runner=r)
        cmd, stdin = r.calls[0]
        self.assertEqual(stdin, "pw-123456\n")
        self.assertNotIn("pw-123456", " ".join(cmd))
        self.assertIn("docker exec -e NTFY_PASSWORD", cmd[2])

    def test_remote_failure_raises_admin_error(self):
        with self.assertRaisesRegex(AdminError, "something broke"):
            run_ntfy(self.s, ["user", "list"],
                     runner=FakeRunner(returncode=1, stderr="error: something broke"))

    def test_timeout_becomes_admin_error(self):
        def slow(cmd, **kwargs):
            raise subprocess.TimeoutExpired(cmd, 30)
        with self.assertRaisesRegex(AdminError, "timed out"):
            run_ntfy(self.s, ["user", "list"], runner=slow)

    def test_requires_ssh_target(self):
        r = FakeRunner()
        with self.assertRaisesRegex(ConfigError, "NTFY_SSH_TARGET"):
            run_ntfy(make_settings(self.tmp, ssh_target=None), ["user", "list"], runner=r)
        self.assertEqual(r.calls, [])
