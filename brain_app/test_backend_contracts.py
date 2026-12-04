import os
import stat
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.test import SimpleTestCase

from brain_app import providers, debat


class ProviderConfigurationTests(SimpleTestCase):
    def test_rejects_unknown_provider(self):
        with self.assertRaises(ValueError):
            providers.simpan_konfig("not-a-provider", "model")

    def test_rejects_empty_model(self):
        with self.assertRaises(ValueError):
            providers.simpan_konfig("ollama", "")

    @patch.object(providers, "ollama_models", return_value=[])
    def test_ollama_must_be_online_and_have_models(self, _models):
        with self.assertRaises(RuntimeError):
            providers.simpan_konfig("ollama", "qwen2.5:3b")

    @patch.dict("os.environ", {}, clear=True)
    def test_cloud_provider_requires_api_key(self):
        with self.assertRaises(RuntimeError):
            providers.simpan_konfig("openai", "gpt-4o-mini")

    @patch.dict("os.environ", {"OPENAI_API_KEY": "test-only"})
    def test_cloud_provider_rejects_unknown_model(self):
        with self.assertRaises(ValueError):
            providers.simpan_konfig("openai", "made-up-model")


class CustomProviderTests(SimpleTestCase):
    def test_rejects_plain_http_public_endpoint(self):
        with self.assertRaises(ValueError):
            providers._valid_custom_base_url("http://api.example.com/v1")

    def test_accepts_https_and_local_http_endpoint(self):
        self.assertEqual(providers._valid_custom_base_url("https://api.example.com/v1"), "https://api.example.com/v1")
        self.assertEqual(providers._valid_custom_base_url("http://127.0.0.1:1234/v1"), "http://127.0.0.1:1234/v1")

    def test_rejects_url_with_embedded_credentials(self):
        with self.assertRaises(ValueError):
            providers._valid_custom_base_url("https://user:secret@example.com/v1")

    def test_saves_custom_provider_secret_with_restricted_permissions(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(providers.settings, "BASE_DIR", Path(temp)), patch.dict(os.environ, {}, clear=True), patch.dict(providers.PROVIDERS["custom_openai"]):
            result = providers.simpan_custom_provider(
                "Test Gateway", "https://api.example.com/v1", "model-x", "test-secret"
            )
            env_file = Path(temp) / ".env"
            self.assertEqual(result["provider"], "custom_openai")
            self.assertEqual(stat.S_IMODE(env_file.stat().st_mode), 0o600)
            saved = env_file.read_text()
            self.assertIn("SIFO_CUSTOM_API_KEY=test-secret\\n", saved)
            self.assertTrue(saved.endswith("\\n"))
            self.assertNotIn("\\\\nSIFO_CUSTOM_API", saved)
            self.assertNotIn("test-secret", str(providers.status_custom_provider()))

    def test_custom_provider_is_available_for_model_selection_without_api_key(self):
        with patch.dict(os.environ, {
            "SIFO_CUSTOM_API_BASE_URL": "http://127.0.0.1:1234/v1",
            "SIFO_CUSTOM_API_MODEL": "local-model",
        }, clear=True):
            with patch.dict(providers.PROVIDERS["custom_openai"], {"models": ["local-model"], "base_url": "http://127.0.0.1:1234/v1"}):
                self.assertEqual(providers._api_key("custom_openai"), "")

    @patch("brain_app.providers.requests.post")
    def test_connection_probe_uses_saved_openai_compatible_endpoint(self, post):
        response = post.return_value
        response.status_code = 200
        response.json.return_value = {"choices": [{"message": {"content": "OK"}}]}
        with patch.dict(os.environ, {
            "SIFO_CUSTOM_API_LABEL": "Local API",
            "SIFO_CUSTOM_API_BASE_URL": "http://127.0.0.1:1234/v1",
            "SIFO_CUSTOM_API_MODEL": "local-model",
        }, clear=True), patch.dict(providers.PROVIDERS["custom_openai"], {"base_url": "http://127.0.0.1:1234/v1"}):
            result = providers.uji_custom_provider()
        self.assertTrue(result["ok"])
        self.assertEqual(post.call_args.args[0], "http://127.0.0.1:1234/v1/chat/completions")
        self.assertNotIn("Authorization", post.call_args.kwargs["headers"])


class DebateValidationTests(SimpleTestCase):
    @patch.object(debat, "daftar_otak_tersedia", return_value=["ollama::one", "ollama::two"])
    def test_rejects_unknown_participant_instead_of_starting_partial_debate(self, _available):
        with self.assertRaises(ValueError):
            debat.mulai_debat("Topik", ["ollama::one", "unknown::model"])

    def test_rejects_non_string_topic(self):
        with self.assertRaises(ValueError):
            debat.mulai_debat(123, ["ollama::one", "ollama::two"])

    @patch.object(debat, "daftar_otak_tersedia", return_value=["ollama::one", "ollama::two"])
    @patch.object(debat.threading, "Thread")
    def test_starts_valid_debate_with_two_available_models(self, thread, _available):
        thread.return_value.start.return_value = None
        debate_id = debat.mulai_debat("Topik valid", ["ollama::one", "ollama::two"], 2)
        self.assertTrue(debate_id)
        thread.assert_called_once()
        thread.return_value.start.assert_called_once()
