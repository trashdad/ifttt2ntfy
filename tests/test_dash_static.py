import ntfy_pathway.dash_static  # noqa: F401  (registers the routes)
from tests.helpers import DashCase


class StaticTest(DashCase):
    def test_help_page(self):
        r = self.get("/help")
        self.assertEqual(r.status, 200)
        self.assertEqual(r.body.count('<pre class="mermaid">'), 3)
        for part in ['<script src="/static/help.js"></script>', "flowchart LR",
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

    def test_help_loads_one_pinned_mermaid_file_with_sri(self):
        r = self.get("/help")
        self.assertIn('<script src="https://cdn.jsdelivr.net/npm/mermaid@11.17.2/dist/mermaid.min.js" '
                      'integrity="sha384-EOXBFmc3gx5mb+vn0vPvvGqACToJD24hhacX5Yx+8NUUQrHIle/Qi5Bg9o3zKwW2" '
                      'crossorigin="anonymous"></script><script src="/static/help.js"></script>', r.body)
        js = self.get("/static/help.js").body
        self.assertNotIn("import", js)
        self.assertNotIn("https://", js)


class GuideTest(DashCase):
    def setUp(self):
        super().setUp()
        guides = self.tmp / "docs" / "guide"
        guides.mkdir(parents=True)
        (guides / "03-phone.md").write_text("# Phone\n", encoding="utf-8")
        (self.tmp / "README.md").write_text("# Readme\n", encoding="utf-8")

    def test_guide_served_as_text(self):
        r = self.get("/guides/03-phone.md")
        self.assertEqual(r.status, 200)
        self.assertTrue(r.content_type.startswith("text/plain"))
        self.assertEqual(r.body, "# Phone\n")

    def test_readme_served(self):
        r = self.get("/guides/README.md")
        self.assertEqual(r.status, 200)
        self.assertEqual(r.body, "# Readme\n")

    def test_guide_rejects_bad_names(self):
        guides = self.tmp / "docs" / "guide"
        for name in ["03-phone.txt", ".env"]:
            (guides / name).write_text("private", encoding="utf-8")
        for path in ["/guides/..%2fREADME.md", "/guides/../README.md", "/guides/03-phone.txt",
                     "/guides/99-missing.md", "/guides/.env"]:
            self.assertEqual(self.get(path).status, 404, path)

    def test_guide_needs_login(self):
        r = self.request("GET", "/guides/03-phone.md")
        self.assertEqual(r.status, 303)
        self.assertIn(("Location", "/login"), r.headers)

    def test_help_links_guides(self):
        self.assertIn('href="/guides/', self.get("/help").body)
