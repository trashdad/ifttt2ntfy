import contextlib
import io
import json
import socket
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from ntfy_pathway.config import ConfigError
from ntfy_pathway.dash_server import body_length, build_app, check_bind, make_handler, serve
from tests.helpers import DASH_TOKEN, CliCase, DashCase


class ServerTest(DashCase):
    def test_log_message_writes_method_path_status_only(self):
        handler = object.__new__(make_handler(self.app))
        with contextlib.redirect_stderr(io.StringIO()) as stderr:
            handler.log_message("%s %s %s", "GET", "/api/health", 200)
        self.assertEqual(stderr.getvalue(), "GET /api/health 200\n")

    def test_request_log_omits_query_and_headers(self):
        for method, status in [("GET", 200), ("PUT", 501)]:
            with self.subTest(method=method):
                request = mock.Mock()
                request.makefile.return_value = io.BytesIO(
                    f"{method} /api/health?detail=1 HTTP/1.0\r\nX-Test: value\r\n\r\n".encode())
                with contextlib.redirect_stderr(io.StringIO()) as stderr:
                    make_handler(self.app)(request, (), None)
                self.assertEqual(stderr.getvalue(), f"{method} /api/health {status}\n")

    def start(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.app))
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{server.server_port}"

    def test_serves_health_over_http(self):
        with urllib.request.urlopen(self.start() + "/api/health", timeout=5) as r:
            self.assertEqual((r.status, json.loads(r.read())), (200, {"ok": True}))
            self.assertEqual(r.headers["X-Frame-Options"], "DENY")

    def test_home_redirects_to_login(self):
        with urllib.request.urlopen(self.start() + "/", timeout=5) as r:
            self.assertTrue(r.url.endswith("/login"))
            self.assertIn(b'name="token"', r.read())

    def test_api_over_http_with_bearer(self):
        req = urllib.request.Request(self.start() + "/api/queue?status=all",
                                     headers={"Authorization": "Bearer " + DASH_TOKEN})
        with urllib.request.urlopen(req, timeout=5) as r:
            self.assertEqual(json.loads(r.read()), {"jobs": []})

    def test_body_length(self):
        self.assertEqual((body_length(None), body_length("10"), body_length("65536")), (0, 10, 65536))
        for bad in ["65537", "-1", "abc"]:
            with self.assertRaises(ValueError):
                body_length(bad)

    def test_check_bind(self):
        self.assertEqual(check_bind("127.0.0.1", {}), "127.0.0.1")
        self.assertEqual(check_bind("192.0.2.9", {}), "192.0.2.9")
        for bad in ["", "0.0.0.0", "::", "[::]"]:
            with self.assertRaises(ConfigError):
                check_bind(bad, {})
        self.assertEqual(check_bind("0.0.0.0", {"DASHBOARD_ALLOW_ALL_INTERFACES": "1"}), "0.0.0.0")

    def test_build_app_requires_long_token(self):
        env = self.tmp / ".env"
        env.write_text("NTFY_BASE_URL=https://ntfy.example.com\nDASHBOARD_TOKEN=short\n", encoding="utf-8")
        with self.assertRaisesRegex(ConfigError, "DASHBOARD_TOKEN"):
            build_app(env, self.tmp, {})
        env.write_text("NTFY_BASE_URL=https://ntfy.example.com\nDASHBOARD_TOKEN=" + DASH_TOKEN + "\n",
                       encoding="utf-8")
        app = build_app(env, self.tmp, {})
        self.assertEqual((app.root, app.settings.base_url), (self.tmp, "https://ntfy.example.com"))
        self.assertIsNotNone(app.sessions.login(DASH_TOKEN))

    def test_build_app_persists_sessions_and_sets_hint(self):
        env = self.tmp / ".env"
        env.write_text("NTFY_BASE_URL=https://ntfy.example.com\nDASHBOARD_TOKEN=" + DASH_TOKEN + "\n",
                       encoding="utf-8")
        app = build_app(env, self.tmp, {})
        app.sessions.login(DASH_TOKEN)
        self.assertTrue((self.tmp / "state" / "sessions.json").exists())
        self.assertIn("grep DASHBOARD_TOKEN", app.token_hint)
        self.assertTrue(app.token_hint.endswith('.env"'))

    def test_check_bind_refuses_short_forms_of_all_interfaces(self):
        for bad in ["0", "0.0", "0x0", "000.0.0.0"]:
            with self.assertRaises(ConfigError, msg=bad):
                check_bind(bad, {})
        self.assertEqual(check_bind("0", {"DASHBOARD_ALLOW_ALL_INTERFACES": "1"}), "0")

    def test_serve_reports_bind_failure_in_one_line(self):
        with self.assertRaisesRegex(ConfigError, r"^cannot listen on 192\.0\.2\.9:7777: "):
            serve(self.app, "192.0.2.9", 7777)


class ServeCommandTest(CliCase):
    def test_serve_refuses_without_token(self):
        self.assertEqual(self.run_cli("serve"), 2)
        self.assertIn("DASHBOARD_TOKEN", self.err.getvalue())

    def test_serve_refuses_all_interfaces(self):
        with Path(self.env).open("a", encoding="utf-8") as f:
            f.write("DASHBOARD_TOKEN=" + DASH_TOKEN + "\nDASHBOARD_BIND=0.0.0.0\n")
        self.assertEqual(self.run_cli("serve"), 2)
        self.assertIn("DASHBOARD_BIND", self.err.getvalue())

    def test_serve_token_hint_says_python3(self):
        self.assertEqual(self.run_cli("serve"), 2)
        self.assertIn('make one with: python3 -c "import secrets; print(secrets.token_urlsafe(24))"',
                      self.err.getvalue())

    def test_serve_prints_listening_only_after_the_socket_opens(self):
        with Path(self.env).open("a", encoding="utf-8") as f:
            f.write("DASHBOARD_TOKEN=" + DASH_TOKEN + "\nDASHBOARD_BIND=127.0.0.1\nDASHBOARD_PORT=7777\n")
        seen = []

        def fake_serve(app, bind, port, *, ready):
            seen.append(self.out.getvalue())
            ready()
            seen.append(self.out.getvalue())

        with mock.patch("ntfy_pathway.cli.serve", fake_serve):
            self.assertEqual(self.run_cli("serve"), 0)
        self.assertEqual(seen, ["", "dashboard listening on http://127.0.0.1:7777\n"])

    def test_serve_on_a_busy_port_prints_no_listening_line(self):
        with socket.socket() as busy:
            busy.bind(("127.0.0.1", 0))
            busy.listen()
            port = busy.getsockname()[1]
            with Path(self.env).open("a", encoding="utf-8") as f:
                f.write(f"DASHBOARD_TOKEN={DASH_TOKEN}\nDASHBOARD_BIND=127.0.0.1\nDASHBOARD_PORT={port}\n")
            self.assertEqual(self.run_cli("serve"), 2)
        self.assertEqual(self.out.getvalue(), "")
        self.assertIn(f"cannot listen on 127.0.0.1:{port}: ", self.err.getvalue())
