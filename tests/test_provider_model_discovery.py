import os
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core_project.settings")

import django
django.setup()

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
        response.status_code = 200
        response.json.return_value = {"models": [
            {"name": "models/gemini-2.5-flash", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/embedding-only", "supportedGenerationMethods": ["embedContent"]},
        ]}
        response.raise_for_status.return_value = None
        get.return_value = response
        self.assertEqual(providers.discover_provider_models("gemini"), ["gemini-2.5-flash"])

    @patch.object(providers, "_api_key", return_value="test-token")
    @patch.object(providers.requests, "get", side_effect=providers.requests.RequestException("offline"))
    def test_catalog_fallback_when_model_listing_is_unavailable(self, _get, _key):
        self.assertEqual(providers.discover_provider_models("openai"), providers.PROVIDERS["openai"]["models"])


    def test_cloudflare_user_token_requires_account_id_and_builds_workers_ai_url(self):
        token = "cfut_" + "a" * 48
        with self.assertRaisesRegex(ValueError, "Account ID"):
            providers.detect_custom_provider(token)

        account_id = "0123456789abcdef0123456789abcdef"
        provider, label, base_url = providers.detect_custom_provider(token, account_id=account_id)
        self.assertEqual(provider, "cloudflare_workers_ai")
        self.assertEqual(label, "Cloudflare Workers AI")
        self.assertEqual(
            base_url,
            f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1",
        )
        self.assertEqual(providers._custom_provider_identity(base_url), ("cloudflare_workers_ai", "Cloudflare Workers AI"))

    @patch.object(providers.requests, "get")
    def test_cloudflare_catalog_verifies_bearer_token_and_lists_text_models(self, get):
        verify = Mock()
        verify.status_code = 200
        verify.json.return_value = {"success": True, "result": {"status": "active"}}
        catalogue = Mock()
        catalogue.status_code = 200
        catalogue.json.return_value = {"success": True, "result": [
            {
                "id": "@cf/meta/llama-3.1-8b-instruct",
                "name": "Llama 3.1 8B Instruct",
                "description": "Standard text generation model",
                "task": "Text Generation",
            },
            {
                "id": "@cf/meta/other-chat-model",
                "name": "Other chat model",
                "description": "Another text generation model",
                "task": "Text Generation",
            },
            {
                "name": "@cf/baai/bge-large-en-v1.5",
                "description": "Embedding model",
                "task": "Text Embeddings",
            },
        ]}
        get.side_effect = [verify, catalogue]

        models = providers.discover_cloudflare_model_catalog(
            "cfut_" + "b" * 48,
            "0123456789abcdef0123456789abcdef",
        )

        self.assertEqual(
            [item["id"] for item in models],
            ["@cf/meta/llama-3.1-8b-instruct", "@cf/meta/other-chat-model"],
        )
        self.assertEqual(models[0]["tier_class"], "free")
        self.assertEqual(models[1]["tier_class"], "unknown")
        self.assertEqual(
            get.call_args_list[0].args[0],
            "https://api.cloudflare.com/client/v4/user/tokens/verify",
        )
        self.assertEqual(
            get.call_args_list[0].kwargs["headers"]["Authorization"],
            "Bearer " + "cfut_" + "b" * 48,
        )
        self.assertEqual(
            get.call_args_list[1].args[0],
            "https://api.cloudflare.com/client/v4/accounts/0123456789abcdef0123456789abcdef/ai/models/search",
        )
        self.assertEqual(
            get.call_args_list[1].kwargs["params"]["task"],
            "Text Generation",
        )

    def test_cloudflare_auto_tier_only_exposes_the_maintained_default_model(self):
        tier, message = providers._resolve_profile_account_tier(
            "cloudflare_workers_ai", "auto", "cfut-test-token"
        )
        self.assertEqual(tier, "free_unconfirmed")
        self.assertIn("does not reveal account billing", message)
        catalog = [
            {"id": "@cf/meta/llama-3.1-8b-instruct", "tier_class": "free"},
            {"id": "@cf/meta/other-chat-model", "tier_class": "unknown"},
        ]
        allowed = providers._models_allowed_for_tier(
            "cloudflare_workers_ai", catalog, tier
        )
        self.assertEqual([item["id"] for item in allowed], ["@cf/meta/llama-3.1-8b-instruct"])


class FastModelMenuTests(SimpleTestCase):
    @patch.object(providers, "ollama_models", return_value=["llama3:latest"])
    @patch.object(providers, "discover_provider_models", side_effect=AssertionError("remote provider probe must not run"))
    def test_model_menu_only_lists_ollama_litellm_and_custom(self, discover, ollama):
        with patch.object(providers, "daftar_custom_profiles", return_value=[{
            "id": "profile-test", "label": "My local endpoint",
            "provider_label": "Custom", "provider_id": "custom",
            "base_url": "http://127.0.0.1:1234/v1", "model": "qwen-local",
            "models": ["qwen-local"], "model_catalog": [{"id": "qwen-local"}],
            "key_ada": True, "verification_status": "valid", "resolved_tier": "free",
        }]):
            items = providers.daftar_provider()
        self.assertEqual([item["id"] for item in items[:2]], ["ollama", "litellm"])
        self.assertEqual(items[2]["id"], "custom_profile_profile-test")
        self.assertEqual(items[0]["models"], ["llama3:latest"])
        self.assertIn("lfm3-nothink", items[1]["models"])
        self.assertEqual(items[2]["models"], ["qwen-local"])
        discover.assert_not_called()
        ollama.assert_called_once()

    @patch.object(providers.requests, "get", side_effect=AssertionError("LiteLLM model listing is optional"))
    def test_litellm_model_catalog_uses_configured_aliases_without_network(self, get):
        models = providers.discover_provider_models("litellm")
        self.assertEqual(models, providers.PROVIDERS["litellm"]["models"])
        get.assert_not_called()

class LiteLLMVulkanRoutingTests(SimpleTestCase):
    def test_every_local_ollama_alias_requests_full_gpu_offload(self):
        from pathlib import Path
        import yaml

        config_path = Path(__file__).resolve().parents[1] / "deploy" / "litellm_config.yaml"
        config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
        local_models = [
            item for item in config["model_list"]
            if item.get("litellm_params", {}).get("model", "").startswith("ollama_chat/")
        ]
        self.assertEqual(len(local_models), 7)
        for item in local_models:
            with self.subTest(model=item["model_name"]):
                self.assertEqual(item["litellm_params"].get("num_gpu"), 999)

