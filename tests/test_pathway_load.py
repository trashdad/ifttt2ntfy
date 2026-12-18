from pathlib import Path

from ntfy_pathway.pathway import Pathway, load_pathway
from tests.helpers import TmpCase

P = Path("pathways/gpu-3060.toml")


def write_variant(tmp, override):
    key = override.split("=")[0].strip()
    lines = [override if line.split("=")[0].strip() == key else line
             for line in P.read_text(encoding="utf-8").splitlines()]
    out = tmp / "variant.toml"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


class LoadPathwayTest(TmpCase):
    def test_load_gpu_pathway(self):
        p = load_pathway(P)
        self.assertEqual(p, Pathway(
            name="gpu-3060", description="Used RTX 3060 12GB listings on swap subreddits",
            topic="ift-gpu-3060", subreddits=("hardwareswap", "homelabsales"),
            query="title:(3060 OR rtx3060) NOT title:ti", priority=5,
            tags=("rotating_light",), email=False, title_in="url", publisher=None))

    def test_load_rejects_bad_values(self):
        for override in ['priority = 7', 'topic = "IFT GPU"', 'subreddits = []',
                         'subreddits = ["r/hardwareswap"]', 'query = ""', 'query = "   "',
                         'title_in = "body"', 'name = "Bad Name"']:
            with self.assertRaises(ValueError, msg=override):
                load_pathway(write_variant(self.tmp, override))

    def test_defaults(self):
        f = self.tmp / "min.toml"
        f.write_text('name = "min"\ntopic = "ift-min"\nsubreddits = ["test"]\n'
                     'query = "title:x"\npriority = 3\n', encoding="utf-8")
        p = load_pathway(f)
        self.assertEqual((p.description, p.tags, p.email, p.title_in, p.publisher),
                         ("", (), False, "url", None))

    def test_load_broken_files_raise_value_error(self):
        base = 'name = "min"\ntopic = "ift-min"\nsubreddits = ["test"]\nquery = "title:x"\npriority = 3\n'
        cases = {
            "missing.toml": (base.replace('name = "min"\n', ""), "name: missing"),
            "subs-int.toml": (base.replace('["test"]', "5"), "subreddits:"),
            "query-int.toml": (base.replace('"title:x"', "5"), "query:"),
            "tags-str.toml": (base + 'tags = "x"\n', "tags:"),
            "email-str.toml": (base + 'email = "yes"\n', "email:"),
        }
        for fname, (text, start) in cases.items():
            f = self.tmp / fname
            f.write_text(text, encoding="utf-8")
            with self.assertRaises(ValueError, msg=fname) as cm:
                load_pathway(f)
            self.assertTrue(str(cm.exception).startswith(start), f"{fname}: {cm.exception}")

    def test_load_directory_raises_value_error(self):
        with self.assertRaises(ValueError) as cm:
            load_pathway(self.tmp)
        self.assertIn(str(self.tmp), str(cm.exception))
