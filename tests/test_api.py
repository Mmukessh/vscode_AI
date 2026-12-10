import unittest
from unittest.mock import patch

from pydantic import ValidationError

from tools.api import (
    EditableSettings,
    _extract_attachment_text,
    update_settings,
)


class EditableSettingsApiTests(unittest.TestCase):
    def test_saves_only_nonsecret_editable_settings(self):
        payload = EditableSettings(
            jira_base_url="https://jira.example.test",
            jira_email="qa@example.test",
            groq_base_url="https://groq.example.test/v1",
        )
        with patch("tools.api.save_nonsecret_settings", return_value={"saved": True}) as save:
            result = update_settings(payload)

        self.assertEqual(result, {"saved": True})
        save.assert_called_once_with(
            {
                "JIRA_BASE_URL": "https://jira.example.test",
                "JIRA_EMAIL": "qa@example.test",
                "GROQ_BASE_URL": "https://groq.example.test/v1",
            }
        )

    def test_rejects_secret_fields_in_settings_payload(self):
        with self.assertRaises(ValidationError):
            EditableSettings.model_validate(
                {"jira_base_url": "https://jira.example.test", "jira_api_token": "must-not-be-accepted"}
            )


class AttachmentExtractionTests(unittest.TestCase):
    def test_extracts_plain_text_attachment(self):
        text = _extract_attachment_text(
            "requirements.md",
            b"# Checkout\nPayment must require confirmation.",
        )
        self.assertIn("Checkout", text)
        self.assertIn("Payment must require confirmation", text)

    def test_returns_no_text_for_binary_image_attachment(self):
        self.assertEqual(_extract_attachment_text("screen.png", b"\x89PNG"), "")


if __name__ == "__main__":
    unittest.main()
