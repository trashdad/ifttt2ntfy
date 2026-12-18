import shutil
from dataclasses import replace
from pathlib import Path

from ntfy_pathway.catalog import find_pathway, list_pathways, pathway_to_toml, private_dir, save_private
from ntfy_pathway.pathway import load_pathway
from tests.helpers import TmpCase

P = Path("pathways/gpu-3060.toml")


class CatalogTest(TmpCase):
    def setUp(self):
        super().setUp()
        (self.tmp / "pathways").mkdir()
        shutil.copy(P, self.tmp / "pathways" / "gpu-3060.toml")
        self.other = replace(load_pathway(P), name="gpu-4070", topic="ift-gpu-4070",
                             description='Say "hi" · ok')

    def test_toml_round_trip(self):
        for p in [load_pathway(P), self.other, replace(self.other, publisher="bot1", email=True, tags=())]:
            f = self.tmp / "x.toml"
            f.write_text(pathway_to_toml(p), encoding="utf-8")
            self.assertEqual(load_pathway(f), p)

    def test_save_private_and_list_sorted(self):
        path = save_private(self.tmp, self.other)
        self.assertEqual(path, private_dir(self.tmp) / "gpu-4070.toml")
        self.assertEqual(path, self.tmp / "state" / "pathways" / "gpu-4070.toml")
        self.assertEqual([p.name for p in list_pathways(self.tmp)], ["gpu-3060", "gpu-4070"])
        self.assertEqual(find_pathway(self.tmp, "gpu-4070"), self.other)

    def test_save_refuses_existing_name(self):
        with self.assertRaisesRegex(ValueError, "already exists"):
            save_private(self.tmp, load_pathway(P))
        self.assertFalse(private_dir(self.tmp).exists())

    def test_committed_wins_on_same_name(self):
        private_dir(self.tmp).mkdir(parents=True)
        (private_dir(self.tmp) / "gpu-3060.toml").write_text(
            pathway_to_toml(replace(load_pathway(P), description="private copy")), encoding="utf-8")
        found = list_pathways(self.tmp)
        self.assertEqual([p.description for p in found], ["Used RTX 3060 12GB listings on swap subreddits"])

    def test_invalid_file_is_skipped(self):
        private_dir(self.tmp).mkdir(parents=True)
        (private_dir(self.tmp) / "bad.toml").write_text("name = \n", encoding="utf-8")
        (private_dir(self.tmp) / "empty.toml").write_text("", encoding="utf-8")
        self.assertEqual([p.name for p in list_pathways(self.tmp)], ["gpu-3060"])

    def test_find_unknown_raises_key_error(self):
        with self.assertRaises(KeyError):
            find_pathway(self.tmp, "nope")
