from dataclasses import replace
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from ntfy_pathway.config import ConfigError
from ntfy_pathway.pathway import HOSTILE_SAMPLE, fill, load_pathway, render
from tests.helpers import TmpCase, make_settings

P = Path("pathways/gpu-3060.toml")
URL = ("https://ntfy.example.com/ift-gpu-3060?title=<<<{{Title}}>>>&click=<<<{{PostURL}}>>>"
       "&priority=5&tags=rotating_light&actions=view%2C%20Open%20post%2C%20<<<{{PostURL}}>>>"
       "%3B%20view%2C%20Message%20seller%2C%20https%3A%2F%2Fwww.reddit.com%2Fmessage%2Fcompose"
       "%2F%3Fto%3D<<<{{Author}}>>>")


class RenderTest(TmpCase):
    def fields(self, pathway=None, settings=None):
        return render(pathway or load_pathway(P), settings or self.s, "tk_TEST")["action"]["fields"]

    def test_render_trigger(self):
        r = render(load_pathway(P), self.s, "tk_TEST")
        self.assertEqual(r["trigger"], {"service_slug": "reddit", "slug": "new_post_in_subreddit",
                                        "fields": {"subreddit": "hardwareswap+homelabsales",
                                                   "query": "title:(3060 OR rtx3060) NOT title:ti",
                                                   "nsfw": "include", "media_type": "any"}})
        self.assertEqual(r["name"], "Reddit gpu-3060 → ntfy ift-gpu-3060")
        self.assertEqual(r["description"], "Used RTX 3060 12GB listings on swap subreddits")

    def test_render_nsfw_include_by_default(self):
        r = render(load_pathway(P), self.s, "tk_TEST")
        self.assertEqual(r["trigger"]["fields"]["nsfw"], "include")

    def test_render_nsfw_options(self):
        path = self.tmp / "search.toml"
        for value, expected in [("include", "include"), ("exclude", "exclude"), ("any", "include")]:
            with self.subTest(value=value):
                path.write_text(P.read_text(encoding="utf-8") + f'\nnsfw = "{value}"\n', encoding="utf-8")
                r = render(load_pathway(path), self.s, "tk_TEST")
                self.assertEqual(r["trigger"]["fields"]["nsfw"], expected)

    def test_render_rejects_bad_nsfw(self):
        path = self.tmp / "search.toml"
        path.write_text(P.read_text(encoding="utf-8") + '\nnsfw = "maybe"\n', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "nsfw"):
            load_pathway(path)

    def test_render_action(self):
        self.assertEqual(self.fields(), {
            "url": URL, "method": "POST", "content_type": "text/plain",
            "additional_headers": "Authorization: Bearer tk_TEST",
            "body": "u/{{Author}} · r/{{Subreddit}}"})

    def test_render_email_header(self):
        p = replace(load_pathway(P), email=True)
        f = self.fields(p, make_settings(self.tmp, alert_email="you@example.com"))
        self.assertEqual(f["additional_headers"],
                         "Authorization: Bearer tk_TEST\nEmail: you@example.com")
        with self.assertRaisesRegex(ConfigError, "ALERT_EMAIL"):
            self.fields(p)

    def test_render_title_header_fallback(self):
        f = self.fields(replace(load_pathway(P), title_in="header"))
        self.assertNotIn("title=", f["url"])
        self.assertTrue(f["url"].startswith("https://ntfy.example.com/ift-gpu-3060?click="))
        self.assertEqual(f["additional_headers"], "Authorization: Bearer tk_TEST\nTitle: {{Title}}")

    def test_fill_hostile_title_roundtrips(self):
        f = self.fields()
        url, body = fill(f["url"], HOSTILE_SAMPLE), fill(f["body"], HOSTILE_SAMPLE)
        q = parse_qs(urlsplit(url).query)
        self.assertEqual(q["title"], [HOSTILE_SAMPLE["Title"]])
        self.assertEqual(q["click"], [HOSTILE_SAMPLE["PostURL"]])
        self.assertEqual(q["actions"], [
            "view, Open post, https://www.reddit.com/r/hardwareswap/comments/abc123/selftest/; "
            "view, Message seller, https://www.reddit.com/message/compose/?to=Some_Seller-42"])
        self.assertEqual(body, "u/Some_Seller-42 · r/hardwareswap")
        self.assertNotIn("{{", url + body)
