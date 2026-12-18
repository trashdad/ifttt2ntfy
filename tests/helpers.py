import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlencode

TOKEN = "tk_" + "C" * 29
DASH_TOKEN = "dash-token-0123456789abcdef"


def make_settings(tmp, **overrides):
    from ntfy_pathway.config import Settings
    values = dict(base_url="https://ntfy.example.com", ssh_target="root@ntfy-host",
                  container="ntfy", ifttt_user="ifttt", phone_user="phone",
                  alert_email=None, secrets_dir=Path(tmp) / "secrets")
    values.update(overrides)
    return Settings(**values)


class FakeRunner:
    """Stands in for subprocess.run. Records (cmd, input); never runs anything."""

    def __init__(self, outputs=None, returncode=0, stderr=""):
        self.outputs = outputs or {}
        self.returncode = returncode
        self.stderr = stderr
        self.calls = []

    def __call__(self, cmd, input=None, **kwargs):
        self.calls.append((cmd, input))
        out = next((v for k, v in self.outputs.items() if k in cmd[-1]), "")
        return subprocess.CompletedProcess(cmd, self.returncode, out, self.stderr)


class FakeOpener:
    """Stands in for urllib.request.urlopen. reply is a dict or a function(request) -> dict."""

    def __init__(self, reply=None):
        self.reply = {"id": "abc123"} if reply is None else reply
        self.request = None
        self.requests = []

    def __call__(self, req, timeout=None):
        self.request = req
        self.requests.append(req)
        reply = self.reply(req) if callable(self.reply) else self.reply
        return io.BytesIO(json.dumps(reply).encode("utf-8"))


class TmpCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.s = make_settings(self.tmp)


class CliCase(TmpCase):
    def setUp(self):
        super().setUp()
        from ntfy_pathway.config import write_token
        self.env = str(self.tmp / ".env")
        Path(self.env).write_text(
            "NTFY_BASE_URL=https://ntfy.example.com\nNTFY_SSH_TARGET=root@ntfy-host\n"
            f"SECRETS_DIR={self.tmp / 'secrets'}\n", encoding="utf-8")
        write_token(self.s, "ifttt", TOKEN)
        self.out, self.err = io.StringIO(), io.StringIO()

    def run_cli(self, *args, **kw):
        from ntfy_pathway.cli import main
        return main(["--env", self.env, "--root", str(self.tmp), *args],
                    stdout=self.out, stderr=self.err, environ={}, **kw)


class DashCase(TmpCase):
    env = {}

    def setUp(self):
        super().setUp()
        from ntfy_pathway.config import write_token
        from ntfy_pathway.dash_app import App
        from ntfy_pathway.dash_auth import Sessions
        write_token(self.s, "ifttt", TOKEN)
        (self.tmp / "pathways").mkdir()
        shutil.copy("pathways/gpu-3060.toml", self.tmp / "pathways" / "gpu-3060.toml")
        self.runner, self.opener = FakeRunner(), FakeOpener()
        self.app = App(settings=self.s, env={"NTFY_ADMIN_TOPIC": "", **self.env}, root=self.tmp,
                       sessions=Sessions(DASH_TOKEN), runner=self.runner, opener=self.opener)
        self.sess = self.app.sessions.login(DASH_TOKEN)

    def request(self, method, path, body=b"", headers=None, query=None):
        from ntfy_pathway.dash_app import Request, handle
        return handle(self.app, Request(method, path, query or {}, headers or {}, body))

    def get(self, path, **query):
        return self.request("GET", path, headers={"cookie": "sid=" + self.sess.sid}, query=query)

    def post(self, path, **form):
        form.setdefault("csrf", self.sess.csrf)
        return self.request("POST", path, urlencode(form).encode("utf-8"),
                            {"cookie": "sid=" + self.sess.sid,
                             "content-type": "application/x-www-form-urlencoded"})

    def api(self, method, path, obj=None, **query):
        body = b"" if obj is None else json.dumps(obj).encode("utf-8")
        return self.request(method, path, body,
                            {"authorization": "Bearer " + DASH_TOKEN,
                             "content-type": "application/json"}, query)
