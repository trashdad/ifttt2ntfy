from pathlib import Path

from ntfy_pathway.config import ConfigError, KNOWN_KEYS, load_settings, merged_env, parse_env_file
from tests.helpers import TmpCase


class ParseEnvTest(TmpCase):
    def test_parses_comments_quotes_crlf(self):
        p = self.tmp / "a.env"
        p.write_bytes(b'# c\r\nNTFY_BASE_URL="https://ntfy.example.com/"\r\n\r\n'
                      b'ALERT_EMAIL=you@example.com\r\nEMPTY=\r\n')
        self.assertEqual(parse_env_file(p), {
            "NTFY_BASE_URL": "https://ntfy.example.com/",
            "ALERT_EMAIL": "you@example.com", "EMPTY": ""})

    def test_missing_file_is_empty(self):
        self.assertEqual(parse_env_file(self.tmp / "nope.env"), {})

    def test_env_example_lists_every_known_key(self):
        self.assertEqual(tuple(parse_env_file(Path(".env.example"))), KNOWN_KEYS)
        self.assertEqual(len(KNOWN_KEYS), 15)

    def test_parse_env_file_with_bom(self):
        p = self.tmp / "bom.env"
        p.write_bytes(b"\xef\xbb\xbfNTFY_BASE_URL=https://ntfy.example.com\n")
        self.assertEqual(parse_env_file(p), {"NTFY_BASE_URL": "https://ntfy.example.com"})


class LoadSettingsTest(TmpCase):
    def test_defaults_and_trailing_slash(self):
        s = load_settings(self.tmp / "nope.env", {"NTFY_BASE_URL": "https://ntfy.example.com/"})
        self.assertEqual(s.base_url, "https://ntfy.example.com")
        self.assertEqual((s.container, s.ifttt_user, s.phone_user), ("ntfy", "ifttt", "phone"))
        self.assertIsNone(s.ssh_target)
        self.assertIsNone(s.alert_email)
        self.assertEqual(s.secrets_dir, Path("secrets"))

    def test_environ_overrides_file(self):
        p = self.tmp / ".env"
        p.write_text("NTFY_BASE_URL=https://a.example.com\n", encoding="utf-8")
        self.assertEqual(load_settings(p, {"NTFY_BASE_URL": "https://b.example.com"}).base_url,
                         "https://b.example.com")

    def test_empty_values_are_none(self):
        s = load_settings(self.tmp / "nope.env", {"NTFY_BASE_URL": "https://ntfy.example.com",
                                                  "ALERT_EMAIL": "", "NTFY_SSH_TARGET": ""})
        self.assertIsNone(s.alert_email)
        self.assertIsNone(s.ssh_target)

    def test_missing_base_url_raises(self):
        with self.assertRaisesRegex(ConfigError, "NTFY_BASE_URL"):
            load_settings(self.tmp / "nope.env", {})

    def test_merged_env_takes_only_known_keys_from_environ(self):
        p = self.tmp / ".env"
        p.write_text("DASHBOARD_PORT=7777\nNTFY_BASE_URL=https://a.example.com\n", encoding="utf-8")
        self.assertEqual(merged_env(p, {"NTFY_BASE_URL": "https://b.example.com", "PATH": "/usr/bin"}),
                         {"DASHBOARD_PORT": "7777", "NTFY_BASE_URL": "https://b.example.com"})

    def test_blank_values_use_defaults(self):
        s = load_settings(self.tmp / "nope.env", {"NTFY_BASE_URL": "https://ntfy.example.com",
            "SECRETS_DIR": "", "NTFY_CONTAINER": "", "NTFY_IFTTT_USER": "", "NTFY_PHONE_USER": ""})
        self.assertEqual(s.secrets_dir, Path("secrets"))
        self.assertEqual((s.container, s.ifttt_user, s.phone_user), ("ntfy", "ifttt", "phone"))
