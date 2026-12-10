import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.config import load_env_file, save_nonsecret_settings, settings_status


class SettingsStatusTests(unittest.TestCase):
    def test_reports_readiness_without_exposing_credentials_or_enabling_generation(self):
        config = {
            "JIRA_BASE_URL": "https://jira.example.test",
            "JIRA_EMAIL": "qa@example.test",
            "JIRA_API_TOKEN": "jira-secret",
            "GROQ_API_KEY": "groq-secret",
            "JIRA_BASE_URL": "https://jira.example.test",
            "JIRA_EMAIL": "qa@example.test",
            "GROQ_BASE_URL": "",
        }
        with patch.dict(os.environ, config, clear=True), patch("tools.config.load_env_file"):
            status = settings_status()

        self.assertTrue(status["jira_configured"])
        self.assertTrue(status["groq_configured"])
        self.assertEqual(status["jira_base_url"], "https://jira.example.test")
        self.assertEqual(status["jira_email"], "qa@example.test")
        self.assertEqual(status["groq_base_url"], "")
        self.assertFalse(status["phase2_verified"])
        self.assertFalse(status["generation_enabled"])
        self.assertNotIn("JIRA_API_TOKEN", status)
        self.assertNotIn("GROQ_API_KEY", status)
        self.assertNotIn("jira-secret", repr(status))
        self.assertNotIn("groq-secret", repr(status))

    def test_lists_missing_settings_without_fabricating_readiness(self):
        with patch.dict(os.environ, {}, clear=True), patch("tools.config.load_env_file"):
            status = settings_status()

        self.assertFalse(status["jira_configured"])
        self.assertFalse(status["groq_configured"])
        self.assertEqual(
            status["jira_missing"],
            ["JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_API_TOKEN"],
        )
        self.assertEqual(status["groq_missing"], ["GROQ_API_KEY"])
        self.assertFalse(status["generation_enabled"])

    def test_normalizes_existing_jira_email_key_alias(self):
        with tempfile.TemporaryDirectory() as directory:
            env_file = Path(directory) / ".env"
            env_file.write_text("JIRA_emailID=qa@example.test\n", encoding="utf-8")
            with patch.dict(os.environ, {}, clear=True):
                load_env_file(env_file)
                self.assertEqual(os.environ["JIRA_EMAIL"], "qa@example.test")

    def test_saves_only_public_settings_preserving_secrets_and_legacy_alias(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            env_file = root / ".env"
            env_file.write_text(
                'GROQ_API_KEY="groq-secret"\n'
                'JIRA_API_TOKEN="jira-secret"\n'
                'JIRA_emailID="old@example.test"\n'
                'JIRA_BASE_URL="https://old.example.test"\n'
                'UNRELATED_SETTING="keep-me"\n',
                encoding="utf-8",
            )
            with (
                patch("tools.config.ROOT", root),
                patch("tools.config.default_env_file", return_value=env_file),
                patch.dict(os.environ, {}, clear=True),
            ):
                status = save_nonsecret_settings(
                    {
                        "JIRA_BASE_URL": "https://new.example.test/",
                        "JIRA_EMAIL": "new@example.test",
                        "GROQ_BASE_URL": "https://groq-proxy.example.test/v1",
                    }
                )

            contents = env_file.read_text(encoding="utf-8")
            self.assertIn('GROQ_API_KEY="groq-secret"', contents)
            self.assertIn('JIRA_API_TOKEN="jira-secret"', contents)
            self.assertIn('UNRELATED_SETTING="keep-me"', contents)
            self.assertIn('JIRA_EMAIL="new@example.test"', contents)
            self.assertNotIn("JIRA_emailID", contents)
            self.assertEqual(status["jira_email"], "new@example.test")
            self.assertNotIn("groq-secret", repr(status))
            self.assertEqual(list((root / ".tmp").iterdir()), [])

    def test_rejects_credentials_embedded_in_editable_url(self):
        with self.assertRaisesRegex(ValueError, "without credentials"):
            save_nonsecret_settings(
                {"JIRA_BASE_URL": "https://user:password@example.test"}
            )


if __name__ == "__main__":
    unittest.main()
