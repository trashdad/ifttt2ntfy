import unittest

from ntfy_pathway.dash_html import confirm_page, esc, hidden, page, post_button, table


class HtmlTest(unittest.TestCase):
    def test_esc(self):
        self.assertEqual(esc('<a href="x">&'), "&lt;a href=&quot;x&quot;&gt;&amp;")
        self.assertEqual(esc(5), "5")

    def test_page_shell(self):
        h = page("Searches", "<p>hi</p>", csrf="tok")
        self.assertTrue(h.startswith("<!doctype html>"))
        for part in ["<title>Searches · ifttt2ntfy</title>", "<p>hi</p>", 'href="/queue"', 'href="/new"',
                     'href="/setup"', 'href="/help"', 'action="/logout"', "<style>"]:
            self.assertIn(part, h)
        self.assertNotIn("<script", h)

    def test_page_without_nav(self):
        self.assertNotIn('href="/queue"', page("Log in", "x", nav=False))

    def test_page_escapes_title(self):
        self.assertIn("<title>&lt;b&gt; · ifttt2ntfy</title>", page("<b>", ""))

    def test_hidden(self):
        self.assertEqual(hidden("q", '"><script>'),
                         '<input type="hidden" name="q" value="&quot;&gt;&lt;script&gt;">')

    def test_post_button(self):
        h = post_button("/searches/gpu-3060/deactivate", "Deactivate", "tok", fields={"a": "1"}, danger=True)
        for part in ['<form method="post" action="/searches/gpu-3060/deactivate">',
                     '<input type="hidden" name="csrf" value="tok">',
                     '<input type="hidden" name="a" value="1">', 'class="danger"', "Deactivate</button>"]:
            self.assertIn(part, h)
        self.assertNotIn('class="danger"', post_button("/x", "Go", "tok"))

    def test_confirm_page(self):
        h = confirm_page("Deactivate gpu-3060?", ["Step one", "Step <two>"], "/searches/gpu-3060/deactivate",
                         "tok", confirm_label="Yes, deactivate", fields={"step": "count"})
        for part in ['<input type="hidden" name="confirm" value="yes">',
                     '<input type="hidden" name="step" value="count">', "Step &lt;two&gt;",
                     "Yes, deactivate</button>", '<a href="/">Cancel</a>', "<h1>Deactivate gpu-3060?</h1>"]:
            self.assertIn(part, h)

    def test_table(self):
        h = table(["A & B"], [["<b>x</b>"]])
        self.assertIn("<th>A &amp; B</th>", h)
        self.assertIn("<td><b>x</b></td>", h)
