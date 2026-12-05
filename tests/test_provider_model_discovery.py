from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from brain_app import providers


class DynamicProviderModelDiscoveryTests(SimpleTestCase):
    @patch.object(providers, "_api_key", return_value="test-token")
    @patch.object(providers.requests, "get")
    def test_openai_compatible_provider_uses_live_models(self, get, _key):
        response = Mock()
        response.json.return_value = {"data": [{"id": "model-new"}, {"id": "model-legacy"}]}
        response.raise_for_status.return_value = None
        get.return_value = response
        self.assertEqual(providers.discover_provider_models("openai"), ["model-legacy", "model-new"])
        self.assertTrue(get.call_args.args[0].endswith("/models"))
        self.assertEqual(get.call_args.kwargs["headers"]["Authorization"], "Bearer test-token")

    @patch.object(providers, "_api_key", return_value="test-token")
    @patch.object(providers.requests, "get")
    def test_anthropic_uses_native_model_catalog(self, get, _key):
        response = Mock()
        response.json.return_value = {"data": [{"id": "claude-new"}]}
        response.raise_for_status.return_value = None
        get.return_value = response
        self.assertEqual(providers.discover_provider_models("anthropic"), ["claude-new"])
        self.assertEqual(get.call_args.args[0], "https://api.anthropic.com/v1/models")

    @patch.object(providers, "_api_key", return_value="test-token")
    @patch.object(providers.requests, "get")
    def test_gemini_filters_for_generate_content_models(self, get, _key):
        response = Mock()
        response.json.return_value = {"models": [
            {"name": "models/gemini-live", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/embedding-only", "supportedGenerationMethods": ["embedContent"]},
        ]}
        response.raise_for_status.return_value = None
        get.return_value = response
        self.assertEqual(providers.discover_provider_models("gemini"), ["gemini-live"])

    @patch.object(providers, "_api_key", return_value="test-token")
    @patch.object(providers.requests, "get", side_effect=providers.requests.RequestException("offline"))
    def test_catalog_fallback_when_model_listing_is_unavailable(self, _get, _key):
        self.assertEqual(providers.discover_provider_models("openai"), providers.PROVIDERS["openai"]["models"])
