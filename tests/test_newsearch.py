import shutil

from ntfy_pathway.jobqueue import list_jobs
from ntfy_pathway.newsearch import (build_pathway, create_search, monthly_credits, parse_subreddits,
                                    parse_weekly, reddit_preview_url)
from ntfy_pathway.pathway import load_pathway
from ntfy_pathway.state import get_entry, load_state
from tests.helpers import TmpCase

FORM = {"name": "gpu-4070", "description": "Used 4070 cards", "subreddits": "r/hardwareswap, homelabsales",
        "query": "title:4070 NOT title:ti", "priority": "4", "tags": "rotating_light", "weekly_matches": "10"}


class NewSearchTest(TmpCase):
    def setUp(self):
        super().setUp()
        self.sp = self.tmp / "state" / "pathways.json"
        self.q = self.tmp / "state" / "queue.jsonl"

    def create(self, **changes):
        return create_search(self.tmp, {**FORM, **changes}, state_path=self.sp, queue_path=self.q)

    def test_monthly_credits(self):
        self.assertEqual([monthly_credits(n) for n in (0, 3, 10, 53)], [0, 451, 1505, 7976])

    def test_reddit_preview_url(self):
        self.assertEqual(
            reddit_preview_url(("hardwareswap", "homelabsales"), "title:(3060 OR rtx3060) NOT title:ti"),
            "https://www.reddit.com/r/hardwareswap+homelabsales/search/"
            "?q=title%3A%283060+OR+rtx3060%29+NOT+title%3Ati&restrict_sr=1&sort=new&t=week")

    def test_parse_subreddits(self):
        self.assertEqual(parse_subreddits("r/hardwareswap, homelabsales+buildapcsales  /r/GameSale"),
                         ("hardwareswap", "homelabsales", "buildapcsales", "GameSale"))

    def test_parse_weekly(self):
        self.assertEqual(parse_weekly(" 10 "), 10)
        for bad in ["", "-1", "ten", "1.5"]:
            with self.assertRaises(ValueError):
                parse_weekly(bad)

    def test_build_pathway(self):
        p = build_pathway(FORM)
        self.assertEqual((p.name, p.topic, p.subreddits, p.priority, p.tags, p.email, p.title_in),
                         ("gpu-4070", "ift-gpu-4070", ("hardwareswap", "homelabsales"), 4,
                          ("rotating_light",), False, "url"))
        self.assertTrue(build_pathway({**FORM, "email": "on"}).email)

    def test_build_rejects_bad_input(self):
        for bad in [{"name": "GPU 4070"}, {"query": ""}, {"query": "  "}, {"subreddits": ""},
                    {"priority": "9"}, {"priority": "high"}, {"subreddits": "bad name!"}]:
            with self.assertRaises(ValueError, msg=str(bad)):
                build_pathway({**FORM, **bad})

    def test_create_search(self):
        p, job = self.create()
        f = self.tmp / "state" / "pathways" / "gpu-4070.toml"
        self.assertEqual(load_pathway(f), p)
        self.assertEqual((job["kind"], job["pathway"], job["status"]), ("ifttt_create", "gpu-4070", "pending"))
        self.assertEqual(job["payload"], {"toml": f.read_text(encoding="utf-8"), "topic": "ift-gpu-4070"})
        e = get_entry(load_state(self.sp), "gpu-4070")
        self.assertEqual((e["weekly_matches"], e["ifttt"], e["ntfy"]), (10, "none", "on"))

    def test_create_leaves_nothing_behind_on_error(self):
        (self.tmp / "pathways").mkdir()
        shutil.copy("pathways/gpu-3060.toml", self.tmp / "pathways" / "gpu-3060.toml")
        for bad in [{"name": "gpu-3060"}, {"weekly_matches": ""}, {"query": ""}]:
            with self.assertRaises(ValueError):
                self.create(**bad)
        self.assertEqual(list_jobs(self.q), [])
        self.assertFalse(self.sp.exists())
        self.assertFalse((self.tmp / "state" / "pathways" / "gpu-4070.toml").exists())
