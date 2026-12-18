from ntfy_pathway.state import get_entry, load_state, status_label, update_entry
from tests.helpers import TmpCase


class StateTest(TmpCase):
    def setUp(self):
        super().setUp()
        self.p = self.tmp / "state" / "pathways.json"

    def test_missing_file_gives_defaults(self):
        self.assertEqual(load_state(self.p), {})
        self.assertEqual(get_entry({}, "gpu-3060"), {"applet_id": "", "applet_url": "", "ntfy": "on",
                                                     "ifttt": "none", "weekly_matches": 0})

    def test_update_creates_file_and_merges(self):
        update_entry(self.p, "gpu-3060", ifttt="on", applet_id="abc")
        e = update_entry(self.p, "gpu-3060", ntfy="off")
        self.assertEqual((e["ifttt"], e["applet_id"], e["ntfy"]), ("on", "abc", "off"))
        self.assertEqual(get_entry(load_state(self.p), "gpu-3060"), e)
        self.assertFalse(self.p.with_suffix(".tmp").exists())

    def test_update_rejects_bad_values(self):
        for bad in [{"ntfy": "maybe"}, {"ifttt": "yes"}, {"colour": "red"}, {"weekly_matches": -1}]:
            with self.assertRaises(ValueError):
                update_entry(self.p, "gpu-3060", **bad)
        self.assertFalse(self.p.exists())

    def test_status_label_codes(self):
        cases = {("on", "on"): "active", ("on", "none"): "waiting", ("on", "off"): "starting",
                 ("on", "pending_on"): "starting", ("off", "on"): "stopping",
                 ("off", "pending_off"): "stopping", ("off", "off"): "off", ("off", "none"): "off"}
        for (ntfy, ifttt), code in cases.items():
            self.assertEqual(status_label({"ntfy": ntfy, "ifttt": ifttt})[0], code)
        self.assertEqual(status_label({"ntfy": "on", "ifttt": "on"}), ("active", "Active"))
