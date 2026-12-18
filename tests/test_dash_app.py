import json
import urllib.error

from ntfy_pathway.dash_app import Request, Response, notify_admin, route
from tests.helpers import DASH_TOKEN, DashCase


@route("GET", r"/t/item/([a-z]+)")
def _item(app, req, sess, name):
    return Response(body="item " + name)


@route("POST", r"/t/boom")
def _boom(app, req, sess):
    raise ValueError("bad <input>")


@route("POST", r"/api/t/boom")
def _api_boom(app, req, sess):
    raise ValueError("bad <input>")


@route("GET", r"/api/t/missing")
def _api_missing(app, req, sess):
    raise KeyError("nope")


@route("GET", r"/t/crash")
def _crash(app, req, sess):
    raise RuntimeError("secret detail")


@route("GET", r"/t/whoami")
def _whoami(app, req, sess):
    return Response(body="no session" if sess is None else "session")


@route("GET", r"/api/t/whoami")
def _api_whoami(app, req, sess):
    return Response(body="no session" if sess is None else "session")


class AppTest(DashCase):
    def test_health_is_public(self):
        r = self.request("GET", "/api/health")
        self.assertEqual((r.status, json.loads(r.body)), (200, {"ok": True}))

    def test_pages_need_login(self):
        for method, path in [("GET", "/t/item/abc"), ("GET", "/"), ("POST", "/t/boom"), ("GET", "/nope")]:
            r = self.request(method, path)
            self.assertEqual((r.status, dict(r.headers)["Location"]), (303, "/login"), path)

    def test_api_needs_bearer(self):
        self.assertEqual(self.request("GET", "/api/t/missing").status, 401)
        self.assertEqual(self.request("POST", "/api/t/boom", headers={"authorization": "Bearer wrong"}).status, 401)

    def test_bearer_does_not_open_pages(self):
        self.assertEqual(self.api("GET", "/t/item/abc").status, 303)

    def test_login_page_shows_token_hint(self):
        self.app.token_hint = 'ssh someone@somehost "grep DASHBOARD_TOKEN /x/.env"'
        body = self.request("GET", "/login").body
        self.assertIn("Forgot the token?", body)
        self.assertIn('class="copy"', body)
        self.assertIn("ssh someone@somehost &quot;grep DASHBOARD_TOKEN /x/.env&quot;", body)

    def test_login_page_without_hint(self):
        self.assertNotIn("Forgot the token?", self.request("GET", "/login").body)

    def test_login_flow(self):
        self.assertEqual(self.request("GET", "/login").status, 200)
        self.assertEqual(self.request("POST", "/login", b"token=wrong").status, 401)
        ok = self.request("POST", "/login", ("token=" + DASH_TOKEN).encode())
        self.assertEqual(ok.status, 303)
        self.assertIn("sid=", dict(ok.headers)["Set-Cookie"])
        self.assertIn("HttpOnly", dict(ok.headers)["Set-Cookie"])

    def test_routing_and_groups(self):
        self.assertEqual(self.get("/t/item/abc").body, "item abc")
        self.assertEqual(self.get("/t/item/abc/extra").status, 404)
        self.assertEqual(self.get("/t/nope").status, 404)

    def test_post_needs_csrf(self):
        self.assertEqual(self.post("/t/boom", csrf="wrong").status, 403)
        self.assertEqual(self.post("/t/boom", csrf="").status, 403)

    def test_value_error_is_400_and_escaped(self):
        r = self.post("/t/boom")
        self.assertEqual(r.status, 400)
        self.assertIn("bad &lt;input&gt;", r.body)

    def test_bearer_post_skips_csrf_and_gets_json_errors(self):
        r = self.api("POST", "/api/t/boom")
        self.assertEqual((r.status, json.loads(r.body)), (400, {"error": "bad <input>"}))
        self.assertEqual(self.api("GET", "/api/t/missing").status, 404)

    def test_unexpected_error_is_500_without_detail(self):
        r = self.get("/t/crash")
        self.assertEqual(r.status, 500)
        self.assertNotIn("secret detail", r.body)

    def test_security_headers(self):
        h = dict(self.get("/t/item/abc").headers)
        self.assertEqual((h["X-Frame-Options"], h["Cache-Control"], h["X-Content-Type-Options"]),
                         ("DENY", "no-store", "nosniff"))
        self.assertIn("default-src 'self'", h["Content-Security-Policy"])

    def test_csp_allows_only_the_pinned_mermaid_file(self):
        csp = dict(self.get("/t/item/abc").headers)["Content-Security-Policy"]
        self.assertIn("script-src 'self' https://cdn.jsdelivr.net/npm/mermaid@11.17.2/dist/mermaid.min.js;", csp)
        self.assertNotIn("https://cdn.jsdelivr.net;", csp)

    def test_errors_before_routing_get_security_headers(self):
        for r in [self.post("/t/boom", csrf="wrong"), self.get("/t/nope")]:
            h = dict(r.headers)
            self.assertEqual((h["X-Frame-Options"], h["Cache-Control"]), ("DENY", "no-store"))

    def test_page_with_cookie_and_bearer_keeps_the_session(self):
        r = self.request("GET", "/t/whoami", headers={"cookie": "sid=" + self.sess.sid,
                                                      "authorization": "Bearer " + DASH_TOKEN})
        self.assertEqual((r.status, r.body), (200, "session"))
        self.assertEqual(self.api("GET", "/api/t/whoami").body, "no session")

    def test_logout(self):
        self.assertEqual(self.post("/logout").status, 303)
        self.assertEqual(self.get("/t/item/abc").status, 303)

    def test_request_form_and_json(self):
        self.assertEqual(Request("POST", "/x", {}, {}, b"a=1&b=x+y%26&c=").form(), {"a": "1", "b": "x y&", "c": ""})
        self.assertEqual(Request("POST", "/x", {}, {}, b'{"a": 1}').json(), {"a": 1})
        self.assertEqual(Request("POST", "/x", {}, {}, b"").json(), {})
        with self.assertRaises(ValueError):
            Request("POST", "/x", {}, {}, b"[1]").json()

    def test_notify_admin(self):
        self.assertFalse(notify_admin(self.app, "x"))
        self.assertIsNone(self.opener.request)
        self.app.env = {"NTFY_ADMIN_TOPIC": "ift-admin"}
        self.assertTrue(notify_admin(self.app, "1 job queued"))
        self.assertTrue(self.opener.request.full_url.startswith("https://ntfy.example.com/ift-admin?title="))
        self.assertEqual(self.opener.request.data, b"1 job queued")

    def test_notify_admin_never_raises(self):
        def down(req, timeout=None):
            raise urllib.error.URLError("no route")
        self.app.env = {"NTFY_ADMIN_TOPIC": "ift-admin"}
        self.app.opener = down
        self.assertFalse(notify_admin(self.app, "x"))
