import stat
import unittest

from ntfy_pathway.dash_auth import (SESSION_TTL, Sessions, bearer_ok, cookie_sid, csrf_ok,
                                    session_cookie)
from tests.helpers import DASH_TOKEN, TOKEN, TmpCase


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
        self.assertEqual(session_cookie("abc"), "sid=abc; HttpOnly; SameSite=Strict; Path=/; Max-Age=31536000")

    def test_session_cookie_persists(self):
        cookie = session_cookie("x")
        self.assertIn("Max-Age=31536000", cookie)
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)


class SessionStoreTest(TmpCase):
    def setUp(self):
        super().setUp()
        self.store = self.tmp / "state" / "sessions.json"

    def test_sessions_survive_restart(self):
        s = Sessions(TOKEN, store=self.store).login(TOKEN)
        self.assertEqual(Sessions(TOKEN, store=self.store).get(s.sid).csrf, s.csrf)

    def test_store_has_no_raw_sid_and_is_private(self):
        s = Sessions(TOKEN, store=self.store).login(TOKEN)
        self.assertNotIn(s.sid, self.store.read_text(encoding="utf-8"))
        self.assertEqual(stat.S_IMODE(self.store.stat().st_mode), 0o600)

    def test_new_token_logs_everyone_out(self):
        s = Sessions(TOKEN, store=self.store).login(TOKEN)
        self.assertIsNone(Sessions(DASH_TOKEN, store=self.store).get(s.sid))

    def test_logout_is_saved(self):
        sessions = Sessions(TOKEN, store=self.store)
        s = sessions.login(TOKEN)
        sessions.logout(s.sid)
        self.assertIsNone(Sessions(TOKEN, store=self.store).get(s.sid))

    def test_corrupt_store_starts_empty(self):
        self.store.parent.mkdir()
        self.store.write_text("not json", encoding="utf-8")
        self.assertIsNotNone(Sessions(TOKEN, store=self.store).login(TOKEN))


if __name__ == "__main__":
    unittest.main()
