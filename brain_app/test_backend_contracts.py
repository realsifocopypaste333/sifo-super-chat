import tempfile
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
