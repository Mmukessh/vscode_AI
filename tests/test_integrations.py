import json
import os
import unittest
from io import BytesIO
from urllib.error import HTTPError
from unittest.mock import patch

from tools.check_integrations import (
    IntegrationError,
    check_groq,
    get_json,
    select_groq_model,
)


class GroqHandshakeTests(unittest.TestCase):
    def test_automatically_uses_an_available_model(self):
        config = {"GROQ_API_KEY": "test-key"}
        with patch.dict(os.environ, config, clear=True), patch(
            "tools.check_integrations.list_groq_model_ids",
            return_value=["available-model"],
        ), patch(
            "tools.check_integrations.get_json",
            return_value={"choices": [{"message": {"content": "OK"}}]},
        ) as request:
            check_groq()

        url, headers, body = request.call_args.args
        self.assertTrue(url.endswith("/chat/completions"))
        self.assertEqual(headers["Authorization"], "Bearer test-key")
        self.assertEqual(json.loads(body)["model"], "available-model")
        self.assertEqual(json.loads(body)["max_completion_tokens"], 1)

    def test_rejects_empty_completion_response(self):
        config = {"GROQ_API_KEY": "test-key"}
        with patch.dict(os.environ, config, clear=True), patch(
            "tools.check_integrations.list_groq_model_ids",
            return_value=["available-model"],
        ), patch("tools.check_integrations.get_json", return_value={"choices": []}):
            with self.assertRaises(IntegrationError):
                check_groq()

    def test_model_auto_selection_requires_available_options(self):
        self.assertEqual(select_groq_model(["b-model", "a-model"]), "b-model")
        with self.assertRaises(IntegrationError):
            select_groq_model([])

    def test_reports_sanitized_provider_block_detail(self):
        error_body = json.dumps(
            {
                "error_code": 1010,
                "error_name": "browser_signature_banned",
                "title": "Access denied",
                "detail": "The user-agent test-secret is blocked.",
                "what_you_should_do": "Do not retry.",
            }
        ).encode()
        http_error = HTTPError(
            "https://api.groq.com/openai/v1/chat/completions",
            403,
            "Forbidden",
            {},
            BytesIO(error_body),
        )
        with patch.dict(os.environ, {"GROQ_API_KEY": "test-secret"}, clear=True), patch(
            "tools.check_integrations.urlopen",
            side_effect=http_error,
        ):
            with self.assertRaises(IntegrationError) as raised:
                get_json("https://api.groq.com/openai/v1/chat/completions", {})

        message = str(raised.exception)
        self.assertIn("1010", message)
        self.assertIn("browser_signature_banned", message)
        self.assertIn("Do not retry", message)
        self.assertNotIn("test-secret", message)


if __name__ == "__main__":
    unittest.main()
