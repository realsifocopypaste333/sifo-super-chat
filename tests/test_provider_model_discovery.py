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
        self.assertEqual(post.call_args.kwargs["json"]["max_completion_tokens"], 16)
        self.assertNotIn("max_tokens", post.call_args.kwargs["json"])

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

    def test_cloudflare_tool_schema_rejection_retries_with_sanitized_tools(self):
        account_id = "0123456789abcdef0123456789abcdef"
        base_url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1"
        rejected = Mock(status_code=400)
        rejected.json.return_value = {
            "success": False,
            "errors": [{
                "code": 7003,
                "message": "Invalid tool JSON schema: unsupported schema annotations",
            }],
        }
        accepted = Mock(status_code=200)
        accepted.json.return_value = {
            "choices": [{"message": {"content": "Cloudflare chat works"}}],
        }
        tools = [{
            "type": "function",
            "function": {
                "name": "lookup",
                "strict": True,
                "description": "Lookup a local value.",
                "parameters": {
                    "$schema": "https://json-schema.org/draft/2020-12/schema",
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "default": "hello"},
                    },
                    "required": ["query"],
                },
            },
        }]
        with patch.object(
            providers.requests, "post", side_effect=[rejected, accepted]
        ) as post:
            result = providers._chat_openai_endpoint(
                base_url, "cfut_test-token", "@cf/google/gemma-4-26b-a4b-it",
                [{"role": "user", "content": "hello"}], tools, max_tokens=32,
            )
        self.assertEqual(result["content"], "Cloudflare chat works")
        self.assertEqual(post.call_count, 2)
        first_payload = post.call_args_list[0].kwargs["json"]
        retry_payload = post.call_args_list[1].kwargs["json"]
        self.assertIn("tools", first_payload)
        self.assertNotIn("$schema", retry_payload["tools"][0]["function"]["parameters"])
        self.assertNotIn("default", retry_payload["tools"][0]["function"]["parameters"]["properties"]["query"])
        self.assertNotIn("strict", retry_payload["tools"][0]["function"])
        self.assertEqual(retry_payload["max_completion_tokens"], 32)
        self.assertNotIn("max_tokens", retry_payload)

    def test_cloudflare_tool_schema_failure_falls_back_to_plain_chat_with_context(self):
        account_id = "0123456789abcdef0123456789abcdef"
        base_url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1"
        rejected1 = Mock(status_code=400)
        rejected1.json.return_value = {
            "errors": [{"code": 7003, "message": "Invalid function tool schema"}],
        }
        accepted = Mock(status_code=200)
        accepted.json.return_value = {
            "choices": [{"message": {"content": "I can still answer in plain chat."}}],
        }
        messages = [
            {"role": "system", "content": "You are SIFO."},
            {"role": "user", "content": "Continue our discussion."},
            {
                "role": "assistant", "content": None,
                "tool_calls": [{
                    "id": "call-1", "name": "cari_pengetahuan_lokal",
                    "arguments": {"query": "previous context"},
                }],
            },
            {"role": "tool", "tool_call_id": "call-1", "content": "Previous facts."},
            {"role": "user", "content": "What does that mean?"},
        ]
        tools = [{
            "type": "function",
            "function": {
                "name": "lookup", "description": "Lookup.",
                "parameters": {"type": "object", "properties": {"q": {"type": "string"}}},
            },
        }]
        with patch.object(
            providers.requests, "post", side_effect=[rejected1, accepted]
        ) as post:
            result = providers._chat_openai_endpoint(
                base_url, "cfut_test-token", "@cf/google/gemma-4-26b-a4b-it",
                messages, tools,
            )
        self.assertEqual(result["content"], "I can still answer in plain chat.")
        self.assertEqual(post.call_count, 2)
        plain_payload = post.call_args_list[1].kwargs["json"]
        self.assertNotIn("tools", plain_payload)
        self.assertFalse(any(message.get("role") == "tool" for message in plain_payload["messages"]))
        self.assertFalse(any(message.get("tool_calls") for message in plain_payload["messages"]))
        self.assertTrue(any(
            message.get("role") == "system" and "Tool calling is unavailable" in message.get("content", "")
            for message in plain_payload["messages"]
        ))
        self.assertTrue(any(
            message.get("role") == "user" and "Previous tool result" in message.get("content", "")
            for message in plain_payload["messages"]
        ))

    def test_cloudflare_does_not_hide_authentication_failure_with_plain_chat_retry(self):
        account_id = "0123456789abcdef0123456789abcdef"
        base_url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1"
        denied = Mock(status_code=401)
        denied.json.return_value = {
            "errors": [{"code": 10000, "message": "Invalid API token"}],
        }
        with patch.object(providers.requests, "post", return_value=denied) as post:
            with self.assertRaises(providers.ProviderAuthenticationError):
                providers._chat_openai_endpoint(
                    base_url, "cfut_bad-token", "@cf/google/gemma-4-26b-a4b-it",
                    [{"role": "user", "content": "hello"}],
                    [{"type": "function", "function": {"name": "lookup", "parameters": {"type": "object"}}}],
                )
        post.assert_called_once()

    def test_cloudflare_flattens_structured_text_parts_into_chat_content(self):
        account_id = "0123456789abcdef0123456789abcdef"
        base_url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1"
        response = Mock(status_code=200)
        response.json.return_value = {
            "choices": [{
                "message": {
                    "content": [
                        {"type": "text", "text": "Hello "},
                        {"type": "output_text", "text": "from Cloudflare"},
                        {"type": "image_url", "image_url": {"url": "https://example.invalid/image"}},
                    ],
                },
            }],
        }
        with patch.object(providers.requests, "post", return_value=response):
            result = providers._chat_openai_endpoint(
                base_url, "cfut_test-token", "@cf/google/gemma-4-26b-a4b-it",
                [{"role": "user", "content": "hello"}], [],
            )
        self.assertEqual(result["content"], "Hello from Cloudflare")

    def test_cloudflare_quota_and_capacity_codes_have_different_diagnostics(self):
        quota = Mock(status_code=429)
        quota.headers = {}
        quota.json.return_value = {
            "errors": [{"code": 3036, "message": "You have used up your daily free allocation"}],
        }
        with self.assertRaises(providers.ModelAccessUncertain) as quota_error:
            providers._cloudflare_chat_http_error(quota, "@cf/google/gemma-4-26b-a4b-it")
        self.assertIn("alokasi", str(quota_error.exception).lower())
        self.assertIn("3036", str(quota_error.exception))

        capacity = Mock(status_code=429)
        capacity.headers = {"Retry-After": "2"}
        capacity.json.return_value = {
            "errors": [{"code": 3040, "message": "Capacity temporarily exceeded"}],
        }
        with self.assertRaises(providers.ModelAccessUncertain) as capacity_error:
            providers._cloudflare_chat_http_error(capacity, "@cf/google/gemma-4-26b-a4b-it")
        self.assertIn("kapasitas", str(capacity_error.exception).lower())
        self.assertIn("bukan bukti kuota", str(capacity_error.exception).lower())

    def test_cloudflare_profile_chat_llm_uses_the_real_custom_profile_route(self):
        account_id = "0123456789abcdef0123456789abcdef"
        model = "@cf/google/gemma-4-26b-a4b-it"
        profile = {
            "id": "cloudflare-chat-profile",
            "label": "Cloudflare Workers AI",
            "base_url": f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1",
            "api_key": "cfut_test-token",
            "model": model,
            "models": [model],
            "verification_status": "valid",
            "allowed_model_catalog": [{"id": model, "tier_class": "free"}],
            "account_tier": "auto",
            "resolved_tier": "free_unconfirmed",
        }
        response = Mock(status_code=200)
        response.json.return_value = {
            "success": True,
            "result": {"response": "Real profile chat works", "tool_calls": []},
        }
        tool = {
            "type": "function",
            "function": {
                "name": "lookup",
                "description": "Lookup a value.",
                "parameters": {"type": "object", "properties": {"q": {"type": "string"}}},
            },
        }
        with patch.object(
            providers, "_read_custom_profiles",
            return_value={"active_id": "cloudflare-chat-profile", "profiles": [profile]},
        ), patch.object(
            providers, "_profile_verification_is_recent", return_value=True,
        ), patch.object(
            providers.requests, "post", return_value=response,
        ) as post:
            result = providers.chat_llm(
                [{"role": "user", "content": "hello"}],
                tools=[tool],
                otak=("custom_profile_cloudflare-chat-profile", model),
            )
        self.assertEqual(result["content"], "Real profile chat works")
        self.assertNotIn("_cloudflare_tool_mode", result)
        self.assertEqual(
            post.call_args.args[0],
            f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/@cf/google/gemma-4-26b-a4b-it",
        )
        self.assertEqual(
            post.call_args.kwargs["json"]["messages"],
            [{"role": "user", "content": "hello"}],
        )
        self.assertEqual(post.call_args.kwargs["json"]["max_tokens"], 2048)
        self.assertEqual(post.call_args.kwargs["json"]["tools"], [tool])

    def test_cloudflare_saved_profile_probe_uses_full_sifo_tool_schema(self):
        account_id = "0123456789abcdef0123456789abcdef"
        model = "@cf/google/gemma-4-26b-a4b-it"
        profile = {
            "id": "cloudflare-probe-profile",
            "label": "Cloudflare Workers AI",
            "base_url": f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1",
            "api_key": "cfut_test-token",
            "model": model,
            "models": [model],
        }
        tool = {
            "type": "function",
            "function": {
                "name": "sifo_search",
                "description": "Search SIFO data.",
                "parameters": {"type": "object", "properties": {"query": {"type": "string"}}},
            },
        }
        chat_result = {
            "content": "OK",
            "tool_calls": [],
            "_cloudflare_tool_mode": "plain_chat_fallback",
        }
        with patch.object(
            providers, "verifikasi_custom_profile",
            return_value={"verification_status": "valid"},
        ), patch.object(
            providers, "_read_custom_profiles",
            return_value={"profiles": [profile]},
        ), patch("brain_app.services.TOOLS", [tool]), patch.object(
            providers, "_cloudflare_native_run", return_value=chat_result,
        ) as chat:
            result = providers.uji_akses_model_custom_profile(
                "cloudflare-probe-profile", model
            )
        self.assertTrue(result["ok"])
        self.assertEqual(result["tool_support"], "plain_chat_fallback")
        self.assertEqual(chat.call_args.args[4], [tool])
        self.assertEqual(chat.call_args.kwargs["max_tokens"], 64)
        self.assertTrue(chat.call_args.kwargs["_include_cloudflare_tool_mode"])
        self.assertEqual(result["max_output_tokens"], 64)
        self.assertIn("menolak skema tools", result["message"])

    def test_cloudflare_native_run_parses_native_text_and_tool_calls(self):
        account_id = "0123456789abcdef0123456789abcdef"
        base_url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1"
        response = Mock(status_code=200)
        response.json.return_value = {
            "success": True,
            "result": {
                "response": "I will search that now.",
                "tool_calls": [{
                    "name": "cari_di_internet",
                    "arguments": {"query": "Cloudflare Workers AI"},
                }],
            },
        }
        tool = {
            "type": "function",
            "function": {
                "name": "cari_di_internet",
                "description": "Search the web.",
                "parameters": {
                    "type": "object",
                    "properties": {"query": {"type": "string"}},
                    "required": ["query"],
                },
            },
        }
        with patch.object(providers.requests, "post", return_value=response) as post:
            result = providers._cloudflare_native_run(
                base_url, "cfut_test-token", "@cf/google/gemma-4-26b-a4b-it",
                [{"role": "user", "content": "Search the web."}], [tool],
                max_tokens=96,
            )
        self.assertEqual(result["content"], "I will search that now.")
        self.assertEqual(result["tool_calls"], [{
            "id": "cloudflare_call_0",
            "name": "cari_di_internet",
            "arguments": {"query": "Cloudflare Workers AI"},
        }])
        self.assertEqual(
            post.call_args.args[0],
            "https://api.cloudflare.com/client/v4/accounts/"
            + account_id + "/ai/run/@cf/google/gemma-4-26b-a4b-it",
        )
        self.assertEqual(post.call_args.kwargs["json"]["max_tokens"], 96)
        self.assertNotIn("model", post.call_args.kwargs["json"])

    def test_cloudflare_native_run_maps_tool_history_to_documented_messages(self):
        account_id = "0123456789abcdef0123456789abcdef"
        base_url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1"
        response = Mock(status_code=200)
        response.json.return_value = {
            "success": True, "result": {"response": "Here is the result.", "tool_calls": []},
        }
        messages = [
            {"role": "system", "content": "You are SIFO."},
            {"role": "user", "content": "Find this."},
            {
                "role": "assistant", "content": "",
                "tool_calls": [{"id": "call_1", "name": "cari_di_internet", "arguments": {"query": "test"}}],
            },
            {"role": "tool", "tool_call_id": "call_1", "name": "cari_di_internet", "content": "Found page."},
            {"role": "user", "content": "Summarize it."},
        ]
        with patch.object(providers.requests, "post", return_value=response) as post:
            providers._cloudflare_native_run(
                base_url, "cfut_test-token", "@cf/google/gemma-4-26b-a4b-it",
                messages, tools=[],
            )
        wire = post.call_args.kwargs["json"]["messages"]
        self.assertEqual([item["role"] for item in wire], ["system", "user", "assistant", "tool", "user"])
        self.assertTrue(any("cari_di_internet" in item["content"] for item in wire if item["role"] == "assistant"))
        self.assertTrue(any("Found page." in item["content"] for item in wire if item["role"] == "tool"))
        self.assertTrue(all(set(item) == {"role", "content"} for item in wire))
        self.assertNotIn("tool_call_id", str(wire))
        self.assertNotIn('"tool_calls"', str(wire))

    def test_cloudflare_native_run_falls_back_to_plain_chat_only_for_tool_schema_error(self):
        account_id = "0123456789abcdef0123456789abcdef"
        base_url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1"
        rejected = Mock(status_code=400)
        rejected.json.return_value = {
            "errors": [{"code": 7003, "message": "Invalid tool JSON schema"}],
        }
        accepted = Mock(status_code=200)
        accepted.json.return_value = {
            "success": True, "result": {"response": "Plain answer", "tool_calls": []},
        }
        tool = {
            "type": "function",
            "function": {
                "name": "lookup",
                "description": "Lookup.",
                "parameters": {
                    "type": "object",
                    "properties": {"query": {"type": "string", "default": "x"}},
                },
            },
        }
        with patch.object(
            providers.requests, "post", side_effect=[rejected, rejected, accepted]
        ) as post:
            result = providers._cloudflare_native_run(
                base_url, "cfut_test-token", "@cf/google/gemma-4-26b-a4b-it",
                [{"role": "user", "content": "hello"}], [tool],
                _include_cloudflare_tool_mode=True,
            )
        self.assertEqual(result["content"], "Plain answer")
        self.assertEqual(result["_cloudflare_tool_mode"], "plain_chat_fallback")
        self.assertEqual(len(post.call_args_list), 3)
        self.assertIn("Do not claim to perform new searches", post.call_args.kwargs["json"]["messages"][0]["content"])

    def test_cloudflare_native_run_preserves_cloudflare_http_errors(self):
        account_id = "0123456789abcdef0123456789abcdef"
        base_url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1"
        rejected = Mock(status_code=401)
        rejected.headers = {}
        rejected.json.return_value = {
            "success": False,
            "errors": [{"code": 10000, "message": "Invalid API token"}],
        }
        with patch.object(providers.requests, "post", return_value=rejected) as post:
            with self.assertRaises(providers.ProviderAuthenticationError):
                providers._cloudflare_native_run(
                    base_url, "cfut_test-token", "@cf/google/gemma-4-26b-a4b-it",
                    [{"role": "user", "content": "hello"}], tools=[],
                )
        post.assert_called_once()

    def test_cloudflare_active_custom_openai_chat_uses_native_run_endpoint(self):
        account_id = "0123456789abcdef0123456789abcdef"
        model = "@cf/google/gemma-4-26b-a4b-it"
        profile = {
            "id": "cloudflare-active-profile",
            "label": "Cloudflare Workers AI",
            "base_url": f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1",
            "api_key": "cfut_test-token",
            "model": model,
            "models": [model],
        }
        response = Mock(status_code=200)
        response.json.return_value = {
            "success": True,
            "result": {
                "response": "Active Cloudflare profile replied.",
                "tool_calls": [],
            },
        }
        tool = {
            "type": "function",
            "function": {
                "name": "lookup",
                "description": "Lookup a value.",
                "parameters": {"type": "object", "properties": {"q": {"type": "string"}}},
            },
        }
        with patch.object(
            providers, "_active_custom_profile_for_model", return_value=profile,
        ), patch.object(
            providers.requests, "post", return_value=response,
        ) as post:
            result = providers.chat_llm(
                [{"role": "user", "content": "hello"}],
                tools=[tool],
                otak=("custom_openai", model),
            )
        self.assertEqual(result["content"], "Active Cloudflare profile replied.")
        self.assertEqual(
            post.call_args.args[0],
            f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model}",
        )
        self.assertEqual(post.call_args.kwargs["json"]["tools"], [tool])

    def test_cloudflare_custom_openai_json_generation_uses_native_run_api(self):
        model = "@cf/google/gemma-4-26b-a4b-it"
        profile = {
            "id": "cloudflare-json-profile",
            "base_url": "https://api.cloudflare.com/client/v4/accounts/0123456789abcdef0123456789abcdef/ai/v1",
            "api_key": "cfut_test-token",
        }
        with patch.object(
            providers, "konfig_aktif", return_value=("custom_openai", model),
        ), patch.object(
            providers, "_active_custom_profile_for_model", return_value=profile,
        ), patch.object(
            providers, "_cloudflare_native_run",
            return_value={"content": '{"simpan": false}', "tool_calls": []},
        ) as run:
            result = providers.generate_llm("extract facts", json_mode=True)
        self.assertEqual(result, '{"simpan": false}')
        self.assertEqual(run.call_args.args[3], [{"role": "user", "content": "extract facts"}])
        self.assertEqual(run.call_args.kwargs["tools"], [])
        self.assertEqual(run.call_args.kwargs["response_format"], {"type": "json_object"})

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

    def test_cloudflare_catalog_extracts_explicit_function_calling_capability(self):
        self.assertTrue(providers._cloudflare_model_function_calling({
            "properties": [{"property_id": "function_calling", "value": "true"}],
        }))
        self.assertFalse(providers._cloudflare_model_function_calling({
            "properties": [{"property_id": "function_calling", "value": "false"}],
        }))
        self.assertTrue(providers._cloudflare_model_function_calling({
            "function_calling": True,
        }))
        self.assertIsNone(providers._cloudflare_model_function_calling({
            "task": "Text Generation",
        }))

    def test_cloudflare_auto_uses_new_model_only_when_function_calling_is_explicit(self):
        account_id = "0123456789abcdef0123456789abcdef"
        unknown_text_model = {
            "id": "@cf/vendor/plain-chat-model",
            "tier_class": "free",
            "function_calling": False,
        }
        new_tool_model = {
            "id": "@cf/vendor/new-agent-model",
            "tier_class": "free",
            "function_calling": True,
        }
        with (
            patch.object(
                providers, "detect_custom_provider",
                return_value=(
                    "cloudflare_workers_ai", "Cloudflare Workers AI",
                    f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1",
                ),
            ),
            patch.object(
                providers, "_resolve_profile_account_tier",
                return_value=("free_unconfirmed", "Workers Free test"),
            ),
            patch.object(
                providers, "discover_profile_model_catalog",
                return_value=[unknown_text_model, new_tool_model],
            ),
            patch.object(
                providers, "_persist_verified_custom_profile",
                return_value={"id": "cloudflare-new-model"},
            ),
            patch.object(providers, "aktifkan_custom_profile"),
            patch.object(providers, "simpan_konfig"),
        ):
            result = providers.auto_configure_custom_provider(
                "cfut_" + "g" * 48, account_tier="auto", account_id=account_id
            )
        self.assertEqual(result["model"], "@cf/vendor/new-agent-model")

    def test_cloudflare_auto_refuses_to_guess_when_catalog_has_no_tool_capable_model(self):
        account_id = "0123456789abcdef0123456789abcdef"
        catalog = [{
            "id": "@cf/vendor/plain-chat-model",
            "tier_class": "free",
            "function_calling": False,
        }]
        with (
            patch.object(
                providers, "detect_custom_provider",
                return_value=(
                    "cloudflare_workers_ai", "Cloudflare Workers AI",
                    f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1",
                ),
            ),
            patch.object(
                providers, "_resolve_profile_account_tier",
                return_value=("free_unconfirmed", "Workers Free test"),
            ),
            patch.object(providers, "discover_profile_model_catalog", return_value=catalog),
        ):
            with self.assertRaisesRegex(RuntimeError, "function calling"):
                providers.auto_configure_custom_provider(
                    "cfut_" + "h" * 48, account_tier="auto", account_id=account_id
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

