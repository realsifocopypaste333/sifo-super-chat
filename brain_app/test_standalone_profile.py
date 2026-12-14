import os
from unittest.mock import patch

from django.test import SimpleTestCase

from brain_app import providers, services


class StandaloneSifoProviderTests(SimpleTestCase):
    @patch.dict(os.environ, {"SIFO_STANDALONE": "1"}, clear=False)
    @patch.object(providers, "_baca_konfig", return_value={
        "provider": "ollama", "model": "qwen-test:latest"
    })
    def test_legacy_ollama_configuration_falls_back_to_direct_api(self, _config):
        self.assertEqual(providers.konfig_aktif(), ("openai", "gpt-4o-mini"))

    @patch.dict(os.environ, {"SIFO_STANDALONE": "1"}, clear=False)
    @patch.object(providers, "_baca_konfig", return_value={
        "provider": "litellm", "model": "lfm3-nothink"
    })
    def test_legacy_litellm_configuration_falls_back_to_direct_api(self, _config):
        self.assertEqual(providers.konfig_aktif(), ("openai", "gpt-4o-mini"))

    @patch.dict(os.environ, {"SIFO_STANDALONE": "1"}, clear=False)
    def test_local_ollama_and_litellm_routes_are_not_selected(self):
        self.assertFalse(providers.provider_uses_local_ollama("ollama"))
        self.assertFalse(providers.provider_uses_local_ollama("litellm"))

    @patch.dict(os.environ, {"SIFO_STANDALONE": "1"}, clear=False)
    @patch.object(providers, "daftar_custom_profiles", return_value=[])
    @patch.object(providers, "ollama_models", side_effect=AssertionError("Ollama must not be queried"))
    def test_provider_picker_does_not_query_or_advertise_local_runtimes(self, ollama_models, _profiles):
        result = providers.daftar_provider()
        ollama_models.assert_not_called()
        self.assertFalse(any(item.get("id") in {"ollama", "litellm"} for item in result))

    @patch.dict(os.environ, {"SIFO_STANDALONE": "1"}, clear=False)
    def test_saving_ollama_or_litellm_provider_is_rejected(self):
        for provider, model in (("ollama", "qwen-test:latest"), ("litellm", "lfm3-nothink")):
            with self.subTest(provider=provider):
                with self.assertRaisesRegex(ValueError, "Profil SIFO mandiri"):
                    providers.simpan_konfig(provider, model)


class StandaloneSifoMemoryTests(SimpleTestCase):
    @patch.dict(os.environ, {"SIFO_EMBEDDINGS": "off"}, clear=False)
    def test_embeddings_are_disabled_without_reaching_ollama(self):
        self.assertFalse(services.embeddings_enabled())
        with patch.object(services, "_ollama_post_json") as post:
            with self.assertRaisesRegex(RuntimeError, "Semantic embeddings are disabled"):
                services.get_embedding("test query")
            post.assert_not_called()

    @patch.dict(os.environ, {"SIFO_STANDALONE": "1"}, clear=False)
    def test_offline_chat_fallback_does_not_probe_ollama(self):
        with patch.object(services.requests, "get") as get:
            self.assertIsNone(services._try_offline_local_chat(
                [{"role": "user", "content": "hello"}], "openai", "gpt-4o-mini"
            ))
            get.assert_not_called()

    @patch.dict(os.environ, {"SIFO_STANDALONE": "1"}, clear=False)
    def test_biography_candidates_do_not_scan_ollama(self):
        with patch.object(services.requests, "get") as get:
            self.assertEqual(
                services._biography_model_candidates("openai", "gpt-4o-mini"),
                [("openai", "gpt-4o-mini")],
            )
            get.assert_not_called()


if __name__ == "__main__":
    import unittest
    unittest.main()
