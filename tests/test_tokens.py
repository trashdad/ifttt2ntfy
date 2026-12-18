from ntfy_pathway.config import ConfigError, read_token, token_path, write_token
from tests.helpers import TmpCase


class TokenFileTest(TmpCase):
    def test_write_then_read(self):
        tok = "tk_" + "a" * 29
        self.assertEqual(write_token(self.s, "bot1", tok), self.tmp / "secrets" / "bot1.env")
        self.assertEqual(token_path(self.s, "bot1"), self.tmp / "secrets" / "bot1.env")
        self.assertEqual(read_token(self.s, "bot1"), tok)
        self.assertEqual((self.tmp / "secrets" / "bot1.env").read_text(encoding="utf-8"),
                         "NTFY_TOKEN=" + tok + "\n")

    def test_read_missing_raises(self):
        with self.assertRaisesRegex(ConfigError, "provision"):
            read_token(self.s, "nobody")

    def test_missing_token_hint_says_python3(self):
        with self.assertRaisesRegex(ConfigError, r"run: python3 -m ntfy_pathway provision nobody --prefix <prefix>$"):
            read_token(self.s, "nobody")
