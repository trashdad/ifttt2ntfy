import io
import urllib.error

from ntfy_pathway.publish import PublishError, post_raw, send
from tests.helpers import FakeOpener, TmpCase


class PublishTest(TmpCase):
    def setUp(self):
        super().setUp()
        self.fake = FakeOpener()

    def test_send_builds_url_and_auth(self):
        send(self.s, "ift-test", "hello", token="tk_x", title='3060 "LN" & 🖥️', priority=5,
             tags=["a", "b"], opener=self.fake)
        req = self.fake.request
        self.assertEqual(req.full_url, "https://ntfy.example.com/ift-test"
                         "?title=3060%20%22LN%22%20%26%20%F0%9F%96%A5%EF%B8%8F&priority=5&tags=a%2Cb")
        self.assertEqual(req.get_method(), "POST")
        self.assertEqual(req.data, b"hello")
        self.assertEqual(req.get_header("Authorization"), "Bearer tk_x")

    def test_send_returns_json(self):
        self.assertEqual(send(self.s, "ift-test", "x", token="t", opener=self.fake), {"id": "abc123"})

    def test_send_email_option(self):
        send(self.s, "ift-test", "x", token="t", email="you@example.com", opener=self.fake)
        self.assertEqual(self.fake.request.full_url,
                         "https://ntfy.example.com/ift-test?email=you%40example.com")

    def test_send_rejects_bad_topic(self):
        for topic in ["a/b", "a b", "", "x" * 65]:
            with self.assertRaises(ValueError):
                send(self.s, topic, "x", token="t", opener=self.fake)
        self.assertIsNone(self.fake.request)

    def test_post_raw_encodes_non_ascii_headers(self):
        post_raw("https://ntfy.example.com/t", "x", {"Title": "🖥️ 3060"}, opener=self.fake)
        self.assertTrue(self.fake.request.get_header("Title").lower().startswith("=?utf-8?b?"))

    def test_http_error_becomes_publish_error(self):
        def boom(req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {},
                                         io.BytesIO(b'{"code":40301,"error":"forbidden"}'))
        with self.assertRaises(PublishError) as cm:
            send(self.s, "ift-test", "x", token="t", opener=boom)
        self.assertEqual(cm.exception.status, 403)
        self.assertIn("forbidden", str(cm.exception))

    def test_network_error_is_status_0(self):
        def down(req, timeout=None):
            raise urllib.error.URLError("no route")
        with self.assertRaises(PublishError) as cm:
            send(self.s, "ift-test", "x", token="t", opener=down)
        self.assertEqual(cm.exception.status, 0)

    def test_timeout_is_publish_error(self):
        def slow(req, timeout=None):
            raise TimeoutError("timed out")
        with self.assertRaises(PublishError) as cm:
            send(self.s, "ift-test", "x", token="t", opener=slow)
        self.assertEqual(cm.exception.status, 0)
        self.assertIn("timed out", str(cm.exception))

    def test_read_timeout_is_publish_error(self):
        class SlowBody:
            def read(self):
                raise TimeoutError("timed out")
        with self.assertRaises(PublishError) as cm:
            send(self.s, "ift-test", "x", token="t", opener=lambda req, timeout=None: SlowBody())
        self.assertEqual(cm.exception.status, 0)

    def test_non_json_reply_is_publish_error(self):
        def html(req, timeout=None):
            return io.BytesIO(b"<html>502 Bad Gateway</html>")
        with self.assertRaises(PublishError) as cm:
            send(self.s, "ift-test", "x", token="t", opener=html)
        self.assertIn("reply is not JSON", str(cm.exception))
