import ntfy_pathway.dash_static  # noqa: F401  (registers the routes)
from tests.helpers import DashCase


class StaticTest(DashCase):
    def test_help_page(self):
        r = self.get("/help")
        self.assertEqual(r.status, 200)
        self.assertEqual(r.body.count('<pre class="mermaid">'), 3)
        for part in ['<script type="module" src="/static/help.js"></script>', "flowchart LR",
                     "stateDiagram-v2", "What Deactivate does"]:
            self.assertIn(part, r.body)

    def test_static_js(self):
        r = self.get("/static/help.js")
        self.assertEqual((r.status, r.content_type), (200, "text/javascript; charset=utf-8"))
        self.assertIn("mermaid", r.body)

    def test_static_refuses_other_files(self):
        for path in ["/static/nope.js", "/static/help.html", "/static/..", "/static/dash_static.py"]:
            self.assertEqual(self.get(path).status, 404, path)

    def test_static_needs_login(self):
        self.assertEqual(self.request("GET", "/static/help.js").status, 303)
