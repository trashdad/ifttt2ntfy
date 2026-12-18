import unittest

from ntfy_pathway.dash_auth import (SESSION_TTL, Sessions, bearer_ok, cookie_sid, csrf_ok,
                                    session_cookie)
from tests.helpers import DASH_TOKEN


class AuthTest(unittest.TestCase):
    def setUp(self):
        self.now = [1000.0]
        self.sessions = Sessions(DASH_TOKEN, clock=lambda: self.now[0])

    def test_short_token_refused(self):
        with self.assertRaises(ValueError):
            Sessions("short")

    def test_login_and_get(self):
        self.assertIsNone(self.sessions.login("wrong"))
        self.assertIsNone(self.sessions.login("wröng"))
        sess = self.sessions.login(DASH_TOKEN)
        self.assertEqual(self.sessions.get(sess.sid), sess)
        self.assertGreaterEqual(len(sess.sid), 32)
        self.assertNotEqual(sess.sid, sess.csrf)
        self.assertEqual(sess.expires, 1000.0 + SESSION_TTL)
        self.assertIsNone(self.sessions.get(""))
        self.assertIsNone(self.sessions.get("nope"))

    def test_session_expires(self):
        sess = self.sessions.login(DASH_TOKEN)
        self.now[0] += SESSION_TTL + 1
        self.assertIsNone(self.sessions.get(sess.sid))

    def test_logout(self):
        sess = self.sessions.login(DASH_TOKEN)
        self.sessions.logout(sess.sid)
        self.assertIsNone(self.sessions.get(sess.sid))

    def test_bearer_ok(self):
        self.assertTrue(bearer_ok(self.sessions, {"authorization": "Bearer " + DASH_TOKEN}))
        for headers in [{"authorization": "Bearer nope"}, {"authorization": DASH_TOKEN}, {}]:
            self.assertFalse(bearer_ok(self.sessions, headers))

    def test_cookie_sid(self):
        self.assertEqual(cookie_sid({"cookie": "theme=dark; sid=abc123; x=1"}), "abc123")
        self.assertEqual(cookie_sid({"cookie": "theme=dark"}), "")
        self.assertEqual(cookie_sid({}), "")

    def test_csrf_ok(self):
        sess = self.sessions.login(DASH_TOKEN)
        self.assertTrue(csrf_ok(sess, sess.csrf))
        self.assertFalse(csrf_ok(sess, ""))
        self.assertFalse(csrf_ok(sess, sess.sid))
        self.assertFalse(csrf_ok(None, "x"))

    def test_session_cookie(self):
        self.assertEqual(session_cookie("abc"), "sid=abc; HttpOnly; SameSite=Strict; Path=/; Max-Age=43200")


if __name__ == "__main__":
    unittest.main()
