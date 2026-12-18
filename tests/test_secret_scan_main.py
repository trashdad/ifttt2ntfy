import io
import subprocess

from ntfy_pathway.secret_scan import main
from tests.helpers import TmpCase


class MainTest(TmpCase):
    def setUp(self):
        super().setUp()
        self.git("init", "-q")
        self.buf = io.StringIO()

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.tmp, check=True, capture_output=True)

    def stage(self, name, text):
        (self.tmp / name).write_text(text, encoding="utf-8")
        self.git("add", name)

    def test_main_blocks_staged_token_without_echo(self):
        tok = "tk_" + "Z" * 29
        self.stage("leak.txt", "token is " + tok + "\n")
        self.assertEqual(main([], cwd=self.tmp, out=self.buf), 1)
        self.assertIn("leak.txt: ntfy token", self.buf.getvalue())
        self.assertIn("secret scan: 1 problem(s); commit blocked", self.buf.getvalue())
        self.assertNotIn(tok, self.buf.getvalue())

    def test_main_reads_env_file(self):
        (self.tmp / ".env").write_text("SECRET_SCAN_EXTRA=adminname\n", encoding="utf-8")
        self.stage("notes.md", "ask adminname about it\n")
        self.assertEqual(main([], cwd=self.tmp, out=self.buf), 1)
        self.assertIn("notes.md: SECRET_SCAN_EXTRA[0]", self.buf.getvalue())
        self.assertNotIn("adminname", self.buf.getvalue())

    def test_main_clean_returns_0(self):
        self.stage("ok.txt", "hello\n")
        self.assertEqual(main([], cwd=self.tmp, out=self.buf), 0)
        self.assertEqual(self.buf.getvalue(), "")

    def test_all_scans_tracked_files(self):
        self.stage("leak.txt", "tk_" + "Q" * 29)
        self.assertEqual(main(["--all"], cwd=self.tmp, out=self.buf), 1)
