import ntfy_pathway.dash_new  # noqa: F401  (registers the routes)
from ntfy_pathway.jobqueue import list_jobs
from tests.helpers import DashCase

FORM = dict(name="gpu-4070", description="Used 4070 cards", subreddits="r/hardwareswap, homelabsales",
            query="title:4070 NOT title:ti", priority="4", tags="rotating_light")
PREVIEW = ("https://www.reddit.com/r/hardwareswap+homelabsales/search/"
           "?q=title%3A4070+NOT+title%3Ati&amp;restrict_sr=1&amp;sort=new&amp;t=week")


class NewSearchPagesTest(DashCase):
    def created(self):
        return (self.tmp / "state" / "pathways" / "gpu-4070.toml").exists()

    def test_form(self):
        r = self.get("/new")
        self.assertEqual(r.status, 200)
        for part in ['name="name"', 'name="subreddits"', 'name="query"', 'name="priority"', 'name="csrf"']:
            self.assertIn(part, r.body)

    def test_step1_shows_reddit_preview_and_asks_for_count(self):
        r = self.post("/new", **FORM)
        self.assertEqual(r.status, 200)
        for part in [PREVIEW, 'name="weekly_matches"', '<input type="hidden" name="step" value="count">',
                     '<input type="hidden" name="name" value="gpu-4070">']:
            self.assertIn(part, r.body)
        self.assertFalse(self.created())

    def test_step2_shows_credits_and_asks_to_confirm(self):
        r = self.post("/new", step="count", weekly_matches="10", **FORM)
        self.assertEqual(r.status, 200)
        for part in ["1505", "ift-gpu-4070", '<input type="hidden" name="confirm" value="yes">',
                     '<input type="hidden" name="weekly_matches" value="10">']:
            self.assertIn(part, r.body)
        self.assertNotIn("over your monthly budget", r.body)
        self.assertFalse(self.created())

    def test_step3_creates_and_queues(self):
        r = self.post("/new", confirm="yes", weekly_matches="10", **FORM)
        self.assertEqual(r.status, 200)
        self.assertTrue(self.created())
        job = list_jobs(self.app.queue_path, "pending")[0]
        self.assertEqual((job["kind"], job["pathway"]), ("ifttt_create", "gpu-4070"))
        self.assertIn("ift-gpu-4070", r.body)
        self.assertIn(job["id"], r.body)
        self.assertEqual(self.runner.calls, [])

    def test_bad_input_is_400(self):
        self.assertEqual(self.post("/new", **{**FORM, "name": "GPU 4070"}).status, 400)
        self.assertEqual(self.post("/new", **{**FORM, "query": ""}).status, 400)
        self.assertEqual(self.post("/new", step="count", weekly_matches="", **FORM).status, 400)
        self.assertEqual(self.post("/new", confirm="yes", weekly_matches="x", **FORM).status, 400)
        self.assertFalse(self.created())

    def test_duplicate_name_is_400(self):
        self.assertEqual(self.post("/new", **{**FORM, "name": "gpu-3060"}).status, 400)


class BudgetTest(DashCase):
    env = {"IFTTT_MONTHLY_BUDGET": "1000"}

    def test_over_budget_warning(self):
        r = self.post("/new", step="count", weekly_matches="10", **FORM)
        self.assertIn("over your monthly budget", r.body)