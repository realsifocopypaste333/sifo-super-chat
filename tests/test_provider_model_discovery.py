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


    def test_cloudflare_model_names_are_human_readable_and_keep_provider(self):
        self.assertEqual(
            providers._cloudflare_model_display_name(
                "@cf/google/gemma-4-26b-a4b-it",
                {"name": "@cf/google/gemma-4-26b-a4b-it"},
            ),
            "Gemma 4 26B A4B IT (Google)",
        )
        self.assertEqual(
            providers._cloudflare_model_display_name("@cf/qwen/qwen3.8-27b", {}),
            "Qwen 3.8 27B (Qwen)",
        )
        self.assertEqual(
            providers._cloudflare_model_display_name("@cf/zai-org/glm-4.7-flash", {}),
            "GLM 4.7 Flash (Z.ai)",
        )
        self.assertEqual(
            providers._cloudflare_model_display_name(
                "@cf/google/gemma-4-26b-a4b-it",
                {"display_name": "Google Gemma 4"},
            ),
            "Google Gemma 4",
        )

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

    def test_cloudflare_account_token_uses_account_scoped_verify_endpoint(self):
        account_id = "0123456789abcdef0123456789abcdef"
        verify = Mock(status_code=200)
        verify.json.return_value = {"success": True, "result": {"status": "active"}}
        catalogue = Mock(status_code=200)
        catalogue.json.return_value = {"success": True, "result": [{
            "id": "@cf/google/gemma-4-26b-a4b-it",
            "name": "Gemma 4 26B A4B IT",
            "task": "Text Generation",
        }]}
        with patch.object(providers.requests, "get", side_effect=[verify, catalogue]) as get:
            models = providers.discover_cloudflare_model_catalog(
                "cfat_" + "d" * 48, account_id
            )
        self.assertEqual(models[0]["id"], "@cf/google/gemma-4-26b-a4b-it")
        self.assertEqual(
            get.call_args_list[0].args[0],
            f"https://api.cloudflare.com/client/v4/accounts/{account_id}/tokens/verify",
        )
        self.assertEqual(
            get.call_args_list[1].args[0],
            f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/models/search",
        )

    def test_cloudflare_legacy_token_tries_account_then_user_verify(self):
        account_id = "0123456789abcdef0123456789abcdef"
        account_verify = Mock(status_code=404)
        account_verify.json.return_value = {
            "success": False, "errors": [{"code": 7003, "message": "No route for the URI"}],
        }
        user_verify = Mock(status_code=200)
        user_verify.json.return_value = {"success": True, "result": {"status": "active"}}
        catalogue = Mock(status_code=200)
        catalogue.json.return_value = {"success": True, "result": [{
            "id": "@cf/google/gemma-4-26b-a4b-it",
            "name": "Gemma 4 26B A4B IT",
            "task": "Text Generation",
        }]}
        with patch.object(
            providers.requests, "get",
            side_effect=[account_verify, user_verify, catalogue],
        ) as get:
            models = providers.discover_cloudflare_model_catalog("A" * 40, account_id)
        self.assertEqual(len(models), 1)
        self.assertTrue(get.call_args_list[0].args[0].endswith(f"/accounts/{account_id}/tokens/verify"))
        self.assertEqual(
            get.call_args_list[1].args[0],
            "https://api.cloudflare.com/client/v4/user/tokens/verify",
        )

    def test_cloudflare_manual_selection_accepts_legacy_token_and_global_key_is_explained(self):
        account_id = "0123456789abcdef0123456789abcdef"
        provider, label, base_url = providers.detect_custom_provider(
            "A" * 40, provider_hint="cloudflare", account_id=account_id
        )
        self.assertEqual(provider, "cloudflare_workers_ai")
        self.assertEqual(label, "Cloudflare Workers AI")
        self.assertIn(account_id, base_url)
        with self.assertRaisesRegex(ValueError, "Global API Key"):
            providers.detect_custom_provider("cfk_" + "e" * 48, account_id=account_id)

    def test_cloudflare_api_token_environment_assignment_is_normalized(self):
        token = "cfut_" + "f" * 48
        self.assertEqual(
            providers.normalize_provider_api_key("CLOUDFLARE_API_TOKEN=" + token),
            token,
        )

    def test_cloudflare_chat_completions_uses_documented_account_endpoint(self):
        account_id = "0123456789abcdef0123456789abcdef"
        base_url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1"
        response = Mock(status_code=200)
        response.json.return_value = {
            "choices": [{"message": {"content": "Cloudflare works"}}],
        }
        with patch.object(providers.requests, "post", return_value=response) as post:
            result = providers._chat_openai_endpoint(
                base_url, "cfut_test-token", "@cf/google/gemma-4-26b-a4b-it",
                [{"role": "user", "content": "hello"}], [], max_tokens=16,
            )
        self.assertEqual(result["content"], "Cloudflare works")
        self.assertEqual(
            post.call_args.args[0],
            base_url + "/chat/completions",
        )
        self.assertEqual(post.call_args.kwargs["headers"]["Authorization"], "Bearer cfut_test-token")
        self.assertEqual(post.call_args.kwargs["json"]["model"], "@cf/google/gemma-4-26b-a4b-it")

    def test_cloudflare_chat_403_preserves_official_error_code_and_reason(self):
        account_id = "0123456789abcdef0123456789abcdef"
        base_url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1"
        response = Mock(status_code=403)
        response.headers = {}
        response.json.return_value = {
            "success": False,
            "errors": [{"code": 5035, "message": "This model requires the Workers Paid plan"}],
        }
        with patch.object(providers.requests, "post", return_value=response):
            with self.assertRaises(providers.AccountTierMismatch) as raised:
                providers._chat_openai_endpoint(
                    base_url, "cfut_test-token", "@cf/moonshotai/kimi-k2.6",
                    [{"role": "user", "content": "hello"}], [],
                )
        self.assertIn("5035", str(raised.exception))
        self.assertIn("Workers Paid", str(raised.exception))

    @patch.object(providers.requests, "get")
    def test_cloudflare_catalog_verifies_bearer_token_and_lists_text_models(self, get):
        verify = Mock()
        verify.status_code = 200
        verify.json.return_value = {"success": True, "result": {"status": "active"}}
        catalogue = Mock()
        catalogue.status_code = 200
        catalogue.json.return_value = {"success": True, "result": [
            {
                "id": "@cf/google/gemma-4-26b-a4b-it",
                "name": "Gemma 4 26B A4B IT",
                "description": "Current text generation model eligible for Workers Free",
                "task": "Text Generation",
            },
            {
                "id": "@cf/qwen/qwen3.8-27b",
                "name": "Qwen 3.8 27B",
                "description": "Current text generation model eligible for Workers Free",
                "task": "Text Generation",
            },
            {
                "id": "@cf/moonshotai/kimi-k2.6",
                "name": "Kimi K2.6",
                "description": "Requires paid billing",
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
            [
                "@cf/google/gemma-4-26b-a4b-it",
                "@cf/qwen/qwen3.8-27b",
                "@cf/moonshotai/kimi-k2.6",
            ],
        )
        self.assertEqual(models[0]["tier_class"], "free")
        self.assertEqual(models[1]["tier_class"], "free")
        self.assertEqual(models[2]["tier_class"], "paid")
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

    def test_cloudflare_auto_tier_allows_current_free_models_and_blocks_paid_only_models(self):
        tier, message = providers._resolve_profile_account_tier(
            "cloudflare_workers_ai", "auto", "cfut-test-token"
        )
        self.assertEqual(tier, "free_unconfirmed")
        self.assertIn("10,000 Neurons/day", message)
        catalog = [
            {"id": "@cf/google/gemma-4-26b-a4b-it", "tier_class": "free"},
            {"id": "@cf/qwen/qwen3.8-27b", "tier_class": "free"},
            {"id": "@cf/moonshotai/kimi-k2.6", "tier_class": "paid"},
        ]
        allowed = providers._models_allowed_for_tier(
            "cloudflare_workers_ai", catalog, tier
        )
        self.assertEqual(
            [item["id"] for item in allowed],
            ["@cf/google/gemma-4-26b-a4b-it", "@cf/qwen/qwen3.8-27b"],
        )

    def test_cloudflare_auto_configure_selects_a_current_free_model(self):
        account_id = "0123456789abcdef0123456789abcdef"
        catalog = [
            {"id": "@cf/google/gemma-4-26b-a4b-it", "tier_class": "free", "name": "Gemma 4"},
            {"id": "@cf/qwen/qwen3.8-27b", "tier_class": "free", "name": "Qwen 3.8"},
            {"id": "@cf/moonshotai/kimi-k2.6", "tier_class": "paid", "name": "Kimi K2.6"},
        ]
        with (
            patch.object(
                providers,
                "detect_custom_provider",
                return_value=(
                    "cloudflare_workers_ai",
                    "Cloudflare Workers AI",
                    f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1",
                ),
            ),
            patch.object(
                providers, "_resolve_profile_account_tier",
                return_value=("free_unconfirmed", "Workers Free candidate filter"),
            ),
            patch.object(providers, "discover_profile_model_catalog", return_value=catalog),
            patch.object(providers, "_persist_verified_custom_profile", return_value={"id": "cloudflare-test"}),
            patch.object(providers, "aktifkan_custom_profile"),
            patch.object(providers, "simpan_konfig"),
        ):
            result = providers.auto_configure_custom_provider(
                "cfut_" + "c" * 48, account_tier="auto", account_id=account_id
            )

        self.assertEqual(result["model"], "@cf/google/gemma-4-26b-a4b-it")
        self.assertEqual(
            result["models"],
            ["@cf/google/gemma-4-26b-a4b-it", "@cf/qwen/qwen3.8-27b"],
        )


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

