import io
import json
import subprocess
import sys
import urllib.error
from pathlib import Path

from tests.helpers import TOKEN, CliCase, FakeOpener


class CliTest(CliCase):
    def test_render_prints_json_and_warns(self):
        self.assertEqual(self.run_cli("render", "pathways/gpu-3060.toml"), 0)
        self.assertEqual(json.loads(self.out.getvalue())["action"]["fields"]["additional_headers"],
                         "Authorization: Bearer " + TOKEN)
        self.assertIn("do not commit", self.err.getvalue())

    def test_render_out_writes_utf8_file(self):
        target = self.tmp / "out.json"
        self.assertEqual(self.run_cli("render", "pathways/gpu-3060.toml", "--out", str(target)), 0)
        self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["name"],
                         "Reddit gpu-3060 → ntfy ift-gpu-3060")
        self.assertEqual(self.out.getvalue(), "")

    def test_missing_base_url_exit_2(self):
        Path(self.env).write_text("NTFY_SSH_TARGET=root@ntfy-host\n", encoding="utf-8")
        self.assertEqual(self.run_cli("render", "pathways/gpu-3060.toml"), 2)
        self.assertIn("NTFY_BASE_URL", self.err.getvalue())
        self.assertNotIn("Traceback", self.err.getvalue())

    def test_missing_pathway_file_exit_2(self):
        self.assertEqual(self.run_cli("render", "pathways/nope.toml"), 2)

    def test_send_uses_stored_token(self):
        fake = FakeOpener()
        self.assertEqual(self.run_cli("send", "ift-test", "hello", "--priority", "5", opener=fake), 0)
        self.assertIn("sent abc123", self.out.getvalue())
        self.assertEqual(fake.request.get_header("Authorization"), "Bearer " + TOKEN)
        self.assertEqual(fake.request.full_url, "https://ntfy.example.com/ift-test?priority=5")

    def test_publish_error_exit_1(self):
        def unauthorized(req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {},
                                         io.BytesIO(b'{"error":"unauthorized"}'))
        self.assertEqual(self.run_cli("send", "ift-test", "x", opener=unauthorized), 1)
        self.assertIn("401", self.err.getvalue())
        self.assertNotIn("Traceback", self.err.getvalue())

    def test_module_prints_utf8_when_piped(self):
        r = subprocess.run([sys.executable, "-m", "ntfy_pathway", "--env", self.env,
                            "render", "pathways/gpu-3060.toml"], capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("→".encode("utf-8"), r.stdout)
