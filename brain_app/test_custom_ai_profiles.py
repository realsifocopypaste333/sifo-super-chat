# -*- coding: utf-8 -*-
import json
"""Tests for provider-aware Free/Paid model eligibility and saved API profiles."""
import os
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

from django.test import RequestFactory, SimpleTestCase
from django.contrib.auth.models import AnonymousUser

from . import providers, views


FREE_MODEL = "meta-llama/llama-3.3-70b-instruct:free"
PAID_MODEL = "anthropic/claude-sonnet-4.5"
ZERO_PRICE_FUNDED_MODEL = "qwen/qwen3-4b"
REQUESTY_FREE_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"


def catalog_item(model_id, tier, prompt=None, completion=None):
    return {
        "id": model_id,
        "name": model_id,
        "tier_class": tier,
        "prompt_price": prompt,
        "completion_price": completion,
        "source": "unit test fixture",
    }


class CustomProviderRegistryTests(SimpleTestCase):
    """Regression tests for automatic and explicit Custom AI provider selection."""

    def test_new_official_openai_compatible_providers_have_matching_manual_endpoints(self):
        expected = {
            "moonshot": "https://api.moonshot.ai/v1",
            "zhipu": "https://open.bigmodel.cn/api/paas/v4",
            "dashscope": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
            "minimax": "https://api.minimax.io/v1",
            "modelscope": "https://api-inference.modelscope.cn/v1",
            "baidu_qianfan": "https://qianfan.baidubce.com/v2",
            "volcengine": "https://ark.cn-beijing.volces.com/api/v3",
        }
        for provider_id, endpoint in expected.items():
            with self.subTest(provider=provider_id):
                provider, label, detected_endpoint = providers.detect_custom_provider(
                    "manual-test-key", provider_hint=provider_id
                )
                self.assertEqual(provider, provider_id)
                self.assertTrue(label)
                self.assertEqual(detected_endpoint, endpoint)
                self.assertEqual(
                    providers._custom_provider_identity(endpoint)[0], provider_id
                )

    def test_all_registered_provider_ids_are_available_for_manual_selection(self):
        registry = providers._CUSTOM_PROVIDER_ENDPOINTS
        for provider_id, (label, host, path) in registry.items():
            with self.subTest(provider=provider_id):
                account_id = "0123456789abcdef0123456789abcdef"
                is_cloudflare = provider_id == "cloudflare_workers_ai"
                endpoint = (
                    f"https://{host}{path}/{account_id}/ai/v1"
                    if is_cloudflare else "https://" + host + path
                )
                detected_id, detected_label = providers._custom_provider_identity(endpoint)
                self.assertEqual(detected_id, provider_id)
                self.assertEqual(detected_label, label)
                credential = "cfut_ci-test-token" if is_cloudflare else "manual-test-key"
                resolved_id, resolved_label, resolved_endpoint = (
                    providers.detect_custom_provider(
                        credential,
                        provider_hint=provider_id,
                        account_id=account_id if is_cloudflare else "",
                    )
                )
                self.assertEqual(resolved_id, provider_id)
                self.assertEqual(resolved_label, label)
                self.assertEqual(resolved_endpoint, endpoint)

    def test_deepseek_detection_uses_current_official_root_base_url(self):
        provider, label, base_url = providers.detect_custom_provider(
            "sk-deepseek-test", provider_hint="deepseek"
        )
        self.assertEqual(provider, "deepseek")
        self.assertEqual(label, "DeepSeek")
        self.assertEqual(base_url, "https://api.deepseek.com")
        self.assertEqual(
            providers._custom_provider_identity("https://api.deepseek.com/v1")[0],
            "deepseek",
        )

    def test_deepseek_models_catalog_uses_documented_root_models_endpoint(self):
        response = Mock(status_code=200)
        response.json.return_value = {"object": "list", "data": [
            {"id": "deepseek-flash", "object": "model"},
            {"id": "deepseek-v4-pro", "object": "model"},
        ]}
        with patch.object(providers.requests, "get", return_value=response) as get:
            records = providers.discover_custom_provider_model_records(
                "https://api.deepseek.com", "deepseek-test-key"
            )
        self.assertEqual([item["id"] for item in records], ["deepseek-flash", "deepseek-v4-pro"])
        self.assertEqual(get.call_args.args[0], "https://api.deepseek.com/models")

    def test_modelscope_token_prefix_is_detected_automatically(self):
        provider, label, base_url = providers.detect_custom_provider("ms-test-modelscope-token")
        self.assertEqual(provider, "modelscope")
        self.assertEqual(label, "ModelScope Inference")
        self.assertEqual(base_url, "https://api-inference.modelscope.cn/v1")

    def test_huggingface_token_prefix_is_detected_automatically(self):
        provider, label, base_url = providers.detect_custom_provider("hf_test-inference-token")
        self.assertEqual(provider, "huggingface")
        self.assertEqual(label, "Hugging Face Inference Providers")
        self.assertEqual(base_url, "https://router.huggingface.co/v1")

    def test_baidu_qianfan_bce_v3_key_is_detected_automatically(self):
        provider, label, base_url = providers.detect_custom_provider(
            "bce-v3/ALTAK-example/secret"
        )
        self.assertEqual(provider, "baidu_qianfan")
        self.assertEqual(label, "Baidu Qianfan")
        self.assertEqual(base_url, "https://qianfan.baidubce.com/v2")

    def test_mistral_model_catalog_accepts_documented_top_level_array_and_filters_non_chat(self):
        response = Mock(status_code=200)
        response.json.return_value = [
            {"id": "mistral-small-latest", "capabilities": {"completion_chat": True}},
            {"id": "mistral-embed", "capabilities": {"completion_chat": False, "embedding": True}},
        ]
        with patch.object(providers.requests, "get", return_value=response) as get:
            records = providers.discover_custom_provider_model_records(
                "https://api.mistral.ai/v1", "mistral-test-key"
            )
        self.assertEqual([item["id"] for item in records], ["mistral-small-latest"])
        get.assert_called_once_with(
            "https://api.mistral.ai/v1/models",
            headers={"Authorization": "Bearer mistral-test-key", "Accept": "application/json"},
            timeout=(5, 20),
        )

    def test_generic_provider_401_reports_authentication_failure_without_echoing_key(self):
        response = Mock(status_code=401)
        response.json.return_value = {"error": {"message": "Invalid API key"}}
        secret = "mistral-test-secret"
        with patch.object(providers.requests, "get", return_value=response):
            with self.assertRaisesRegex(ValueError, "HTTP 401") as raised:
                providers.discover_custom_provider_model_records(
                    "https://api.mistral.ai/v1", secret
                )
        self.assertNotIn(secret, str(raised.exception))
        self.assertIn("Invalid API key", str(raised.exception))

    def test_generic_provider_403_is_reported_as_access_policy_not_bad_key(self):
        response = Mock(status_code=403)
        response.json.return_value = {"error": {"message": "Project policy denied"}}
        with patch.object(providers.requests, "get", return_value=response):
            with self.assertRaises(providers.AccountTierMismatch) as raised:
                providers.discover_custom_provider_model_records(
                    "https://api.mistral.ai/v1", "mistral-test-key"
                )
        self.assertIn("izin key", str(raised.exception))
        self.assertIn("Project policy denied", str(raised.exception))

    def test_anthropic_api_key_is_detected_automatically(self):
        provider, label, base_url = providers.detect_custom_provider("sk-ant-api03-test-key")
        self.assertEqual(provider, "anthropic")
        self.assertEqual(label, "Anthropic Claude")
        self.assertEqual(base_url, "https://api.anthropic.com/v1")

    def test_anthropic_model_catalog_uses_native_read_only_authentication(self):
        response = Mock(status_code=200)
        response.json.return_value = {
            "data": [
                {"id": "claude-sonnet-test", "display_name": "Claude Sonnet Test"},
                {"id": "claude-opus-test", "display_name": "Claude Opus Test"},
            ]
        }
        with patch.object(providers.requests, "get", return_value=response) as get:
            catalog = providers._anthropic_model_catalog(
                "https://api.anthropic.com/v1", "sk-ant-test-key"
            )
        get.assert_called_once_with(
            "https://api.anthropic.com/v1/models",
            headers={
                "x-api-key": "sk-ant-test-key",
                "anthropic-version": "2023-06-01",
                "Accept": "application/json",
            },
            params={"limit": 100},
            timeout=(5, 20),
        )
        self.assertEqual([item["id"] for item in catalog], ["claude-sonnet-test", "claude-opus-test"])
        self.assertTrue(all(item["tier_class"] == "paid" for item in catalog))

    def test_generic_model_discovery_dispatches_anthropic_to_native_catalogue(self):
        records = [{"id": "claude-sonnet-test", "tier_class": "paid"}]
        with patch.object(providers, "_anthropic_model_catalog", return_value=records) as discover:
            models = providers.discover_custom_provider_models(
                "https://api.anthropic.com/v1", "sk-ant-profile-key"
            )
        discover.assert_called_once_with(
            "https://api.anthropic.com/v1", "sk-ant-profile-key"
        )
        self.assertEqual(models, ["claude-sonnet-test"])

    def test_anthropic_auto_tier_defaults_to_paid_catalogue(self):
        tier, reason = providers._resolve_profile_account_tier(
            "anthropic", "auto", "sk-ant-test-key"
        )
        self.assertEqual(tier, "paid")
        self.assertIn("billed per token", reason)

    def test_anthropic_cannot_be_marked_as_free(self):
        with self.assertRaisesRegex(providers.AccountTierMismatch, "tidak menyediakan tier inference Free"):
            providers._resolve_profile_account_tier(
                "anthropic", "free", "sk-ant-test-key"
            )

    def test_anthropic_custom_transport_uses_native_messages_authentication(self):
        response = Mock(status_code=200)
        response.json.return_value = {
            "content": [{"type": "text", "text": "Anthropic test response"}]
        }
        with patch.object(providers.requests, "post", return_value=response) as post:
            result = providers._chat_anthropic(
                "claude-sonnet-test",
                [{"role": "user", "content": "Hello"}],
                [],
                api_key="sk-ant-profile-key",
                base_url="https://api.anthropic.com/v1",
            )
        self.assertEqual(result["content"], "Anthropic test response")
        self.assertEqual(post.call_args.args[0], "https://api.anthropic.com/v1/messages")
        self.assertEqual(post.call_args.kwargs["headers"]["x-api-key"], "sk-ant-profile-key")
        self.assertEqual(post.call_args.kwargs["headers"]["anthropic-version"], "2023-06-01")

    def test_auto_detection_and_profile_identity_share_the_same_registry(self):
        for provider_id, (label, host, path) in providers._CUSTOM_PROVIDER_ENDPOINTS.items():
            with self.subTest(provider=provider_id):
                account_id = "0123456789abcdef0123456789abcdef"
                is_cloudflare = provider_id == "cloudflare_workers_ai"
                expected = (
                    f"https://{host}{path}/{account_id}/ai/v1"
                    if is_cloudflare else "https://" + host + path
                )
                credential = "cfut_ci-test-token" if is_cloudflare else "manual-test-key"
                detected = providers.detect_custom_provider(
                    credential,
                    provider_hint=provider_id,
                    account_id=account_id if is_cloudflare else "",
                )
                self.assertEqual(detected, (provider_id, label, expected))

    def test_every_registered_provider_is_exposed_in_both_custom_ai_selectors_and_presets(self):
        template = (
            Path(__file__).resolve().parent
            / "templates" / "brain_app" / "index.html"
        ).read_text(encoding="utf-8")
        for provider_id in providers._CUSTOM_PROVIDER_ENDPOINTS:
            with self.subTest(provider=provider_id):
                option = f'<option value="{provider_id}">'
                # Every backend registry entry must be selectable in the visible
                # API-key detector; both Manual Setup selectors use this same registry.
                self.assertGreaterEqual(template.count(option), 1)
                detector = template.split('id="custom-provider-card"', 1)[1].split(
                    'id="custom-ai-catalog-card"', 1
                )[0]
                self.assertIn(option, detector)
                self.assertIn('id="manager-profile-provider"', template)
                self.assertIn('id="custom-provider-preset"', detector)
                self.assertIn("Object.entries(OLLAMA_PRESETS)", template)
                if provider_id == "cloudflare_workers_ai":
                    # Cloudflare uses a dynamic account-scoped native Run URL,
                    # not a static OpenAI-compatible preset in OLLAMA_PRESETS.
                    self.assertIn("Cloudflare Workers AI", template)
                else:
                    preset = (
                        f"'{provider_id}':{{label:"
                        if provider_id == "01ai"
                        else f"{provider_id}:{{label:"
                    )
                    self.assertIn(preset, template)

    def test_custom_ai_detector_exposes_full_visible_auto_and_manual_controls(self):
        template = (
            Path(__file__).resolve().parent
            / "templates" / "brain_app" / "index.html"
        ).read_text(encoding="utf-8")
        detector = template.split('id="custom-provider-card"', 1)[1].split(
            'id="custom-ai-catalog-card"', 1
        )[0]
        for control_id in (
            "custom-provider-auto-key", "custom-provider-provider-search",
            "custom-provider-auto-hint", "custom-provider-auto-tier",
            "custom-provider-key-analyze", "custom-provider-auto-connect",
            "custom-provider-preset-search", "custom-provider-preset",
            "custom-provider-label", "custom-provider-url", "custom-provider-model",
            "custom-provider-key", "custom-provider-refresh", "custom-provider-test",
            "custom-provider-save", "custom-provider-profile-add",
        ):
            with self.subTest(control=control_id):
                self.assertIn(f'id="{control_id}"', detector)
        visible_detector = detector.split('id="custom-ai-model-select"', 1)[0]
        self.assertNotIn('aria-hidden="true"', visible_detector)
        self.assertIn('id="custom-ai-model-select" hidden aria-hidden="true" tabindex="-1"', detector)
        self.assertNotIn("<div hidden", detector)
        self.assertIn("Object.entries(OLLAMA_PRESETS)", template)

    def test_pasting_api_key_requires_explicit_detect_action(self):
        template = (
            Path(__file__).resolve().parent
            / "templates" / "brain_app" / "index.html"
        ).read_text(encoding="utf-8")
        self.assertIn("custom-provider-auto-connect", template)
        self.assertIn("Masukkan API key lalu klik Deteksi.", template)
        self.assertIn("API key tidak dikirim sebelum tombol Deteksi AI ditekan.", template)
        self.assertIn("Pasting or typing a credential never triggers a network request", template)
        self.assertIn("customAiLastKeyForHint", template)
        self.assertIn("A provider hint selected for a previous credential", template)
        self.assertNotIn("scheduleCustomAiAutoDetect", template)
        self.assertNotIn("customAiAutoDetectTimer", template)

    def test_custom_ai_restores_simple_detect_flow_and_per_model_refinement(self):
        template = (
            Path(__file__).resolve().parent
            / "templates" / "brain_app" / "index.html"
        ).read_text(encoding="utf-8")
        self.assertIn('id="custom-provider-auto-key"', template)
        self.assertIn('id="custom-provider-auto-connect"', template)
        self.assertIn(">Deteksi</button>", template)
        self.assertIn("await json('/api/provider/auto-configure/'", template)
        self.assertIn("await loadCustomProfiles()", template)
        self.assertIn("populateCustomAiDetectedModels(d.profile_id,d.model)", template)
        self.assertIn('id="custom-provider-auto-model-choice"', template)
        self.assertIn('new Option(autoLabel,\'__auto__\')', template)
        self.assertIn('id="custom-provider-model-search"', template)
        self.assertIn('id="custom-provider-model-activate"', template)
        self.assertIn("action:'activate',profile_id:profileId,model", template)
        self.assertIn('id="custom-ai-profiles-card"', template)
        self.assertNotIn('id="custom-provider-paste"', template)
        self.assertEqual(template.count("navigator.clipboard.readText()"), 1)
        self.assertIn("$('paste-btn')?.addEventListener('click',async()=>", template)

    def test_new_universal_ai_detector_is_separate_and_links_verified_models_to_manager(self):
        template = (
            Path(__file__).resolve().parent
            / "templates" / "brain_app" / "index.html"
        ).read_text(encoding="utf-8")
        for control in (
            "custom-ai-universal-detector", "universal-ai-key",
            "universal-ai-scope", "universal-ai-detect",
            "universal-ai-results", "universal-ai-metadata",
            "universal-ai-model-results", "universal-ai-model-search",
        ):
            with self.subTest(control=control):
                self.assertIn(f'id="{control}"', template)
        self.assertIn('id="custom-provider-card"', template)
        self.assertIn('id="custom-ai-profiles-card"', template)
        panel_start = template.index('id="custom-ai-universal-detector"')
        panel_end = template.index('id="custom-provider-card"', panel_start)
        new_panel = template[panel_start:panel_end]
        self.assertIn('value="auto"', new_panel)
        self.assertIn('value="all"', new_panel)
        for provider_id in providers._CUSTOM_PROVIDER_ENDPOINTS:
            with self.subTest(provider=provider_id):
                self.assertIn(f'<option value="{provider_id}">', new_panel)
        self.assertIn(
            "const scope=['auto','all'].includes(selectedScope)?'':selectedScope;",
            template,
        )
        render_start = template.index("function renderUniversalAiResults(result,profile){")
        render_end = template.index("$('universal-ai-model-search')?.addEventListener", render_start)
        render_flow = template[render_start:render_end]
        self.assertIn("action:'activate'", render_flow)
        self.assertNotIn("probe_model", render_flow)
        self.assertIn("Aktifkan model", render_flow)
        self.assertIn("custom_profile_'+result.profile_id+'::'+model.id", render_flow)
        self.assertIn("await loadCustomProfiles()", render_flow)

    def test_unknown_manual_provider_is_rejected_without_network_requests(self):
        with patch.object(providers.requests, "get") as get:
            with self.assertRaisesRegex(ValueError, "Provider belum didukung"):
                providers.detect_custom_provider("manual-test-key", provider_hint="not-a-provider")
        get.assert_not_called()

    def test_shared_sk_prefix_is_not_guessed_when_no_provider_authenticates(self):
        failed = Mock(status_code=401)
        failed.json.return_value = {}
        with patch.object(providers.requests, "get", return_value=failed) as get:
            with self.assertRaisesRegex(ValueError, "Pilih provider asal key"):
                providers.detect_custom_provider("sk-shared-prefix-key")
        self.assertEqual(get.call_count, 4)


class CustomProviderFormProbeTests(SimpleTestCase):
    def test_manual_connection_test_checks_exact_unsaved_endpoint_without_saving(self):
        catalogue = [catalog_item("provider/model-a", "unknown")]
        with patch.object(providers, "_custom_provider_identity", return_value=("custom", "Custom Endpoint")), \
             patch.object(providers, "discover_profile_model_catalog", return_value=catalogue) as discover, \
             patch.object(providers, "simpan_custom_provider") as save:
            result = providers.uji_custom_provider_config(
                "https://api.example.test/v1", "provider/model-a", "manual-secret"
            )
        discover.assert_called_once_with("custom", "https://api.example.test/v1", "manual-secret")
        save.assert_not_called()
        self.assertTrue(result["ok"])
        self.assertTrue(result["model_available"])
        self.assertEqual(result["model_total"], 1)
        self.assertNotIn("manual-secret", repr(result))
        self.assertEqual(result["probe"], "read_only_model_catalogue")

    def test_manual_connection_test_reports_model_not_in_catalogue(self):
        catalogue = [catalog_item("provider/other-model", "unknown")]
        with patch.object(providers, "_custom_provider_identity", return_value=("custom", "Custom Endpoint")), \
             patch.object(providers, "discover_profile_model_catalog", return_value=catalogue):
            result = providers.uji_custom_provider_config(
                "https://api.example.test/v1", "provider/missing-model", "manual-secret"
            )
        self.assertTrue(result["ok"])
        self.assertFalse(result["model_available"])

    def test_manual_connection_test_rejects_invalid_model_before_network(self):
        with patch.object(providers, "discover_profile_model_catalog") as discover:
            with self.assertRaisesRegex(ValueError, "Model ID wajib"):
                providers.uji_custom_provider_config(
                    "https://api.example.test/v1", "model with spaces", "secret"
                )
        discover.assert_not_called()


class ModelPickerVisibilityTests(SimpleTestCase):
    def test_custom_ai_picker_is_revealed_for_saved_profiles_and_uses_one_column(self):
        template = (
            Path(__file__).resolve().parent
            / "templates" / "brain_app" / "index.html"
        ).read_text(encoding="utf-8")
        self.assertIn("customModelCard.hidden=customProviders.length===0", template)
        self.assertIn("grid-template-columns:minmax(0,1fr);gap:9px", template)
        self.assertNotIn("shown in two columns", template)
        self.assertNotIn("dalam dua kolom", template)

    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.path_patch = patch.object(
            providers, "CUSTOM_PROFILES_PATH",
            str(Path(self.tempdir.name) / "custom_ai_profiles.json"),
        )
        self.path_patch.start()
        self.addCleanup(self.path_patch.stop)
        # Isolate tests from legacy Custom AI settings inherited from the host.
        self.env_patch = patch.dict(os.environ, {
            "SIFO_CUSTOM_API_KEY": "",
            "SIFO_CUSTOM_API_BASE_URL": "",
            "SIFO_CUSTOM_API_MODEL": "",
            "SIFO_CUSTOM_API_LABEL": "",
            "SIFO_CUSTOM_API_MODELS": "",
        })
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)
        self.addCleanup(self.tempdir.cleanup)

    def test_edit_profile_preserves_identity_and_existing_key_when_key_field_is_blank(self):
        model = FREE_MODEL
        catalog = [catalog_item(model, "free", "0", "0")]
        with patch.object(providers, "_detect_openrouter_funding_tier", return_value=("paid", "test tier")), \
             patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
            created = providers.tambah_custom_profile(
                "Before edit", "https://openrouter.ai/api/v1", "sk-original-secret",
                model, account_tier="free",
            )
            edited = providers.edit_custom_profile(
                created["id"], label="After edit", api_key="", account_tier="free"
            )
        stored = providers._read_custom_profiles()["profiles"]
        self.assertEqual(len(stored), 1)
        self.assertEqual(stored[0]["id"], created["id"])
        self.assertEqual(stored[0]["label"], "After edit")
        self.assertEqual(stored[0]["api_key"], "sk-original-secret")
        self.assertNotIn("api_key", edited)
        self.assertNotIn("sk-original-secret", repr(edited))

    def test_edit_rejects_credentials_owned_by_another_profile_without_mutating_either(self):
        model = FREE_MODEL
        catalog = [catalog_item(model, "free", "0", "0")]
        with patch.object(providers, "_detect_openrouter_funding_tier", return_value=("paid", "test tier")), \
             patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
            first = providers.tambah_custom_profile(
                "Personal", "https://openrouter.ai/api/v1", "sk-first-secret",
                model, account_tier="free",
            )
            second = providers.tambah_custom_profile(
                "Work", "https://openrouter.ai/api/v1", "sk-second-secret",
                model, account_tier="free",
            )
            with self.assertRaisesRegex(ValueError, "sudah dipakai profil lain"):
                providers.edit_custom_profile(
                    first["id"], label="Personal renamed",
                    api_key="sk-second-secret", account_tier="free",
                )

        stored = providers._read_custom_profiles()["profiles"]
        self.assertEqual(len(stored), 2)
        by_id = {item["id"]: item for item in stored}
        self.assertEqual(by_id[first["id"]]["label"], "Personal")
        self.assertEqual(by_id[first["id"]]["api_key"], "sk-first-secret")
        self.assertEqual(by_id[second["id"]]["label"], "Work")
        self.assertEqual(by_id[second["id"]]["api_key"], "sk-second-secret")

    def test_edit_profile_works_when_manager_is_at_maximum_capacity(self):
        model = FREE_MODEL
        catalog = [catalog_item(model, "free", "0", "0")]
        with patch.object(providers, "_detect_openrouter_funding_tier", return_value=("paid", "test tier")), \
             patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
            created = providers.tambah_custom_profile(
                "At capacity", "https://openrouter.ai/api/v1", "sk-before-edit",
                model, account_tier="free",
            )
            data = providers._read_custom_profiles()
            for index in range(99):
                data["profiles"].append({
                    "id": f"reserved-{index:03d}", "label": f"Reserved {index}",
                    "base_url": f"https://reserved-{index}.example.test/v1",
                    "api_key": f"reserved-key-{index}", "model": "reserved/model",
                    "models": ["reserved/model"], "account_tier": "auto",
                })
            providers._write_custom_profiles(data)
            edited = providers.edit_custom_profile(
                created["id"], label="At capacity edited",
                api_key="sk-after-edit", account_tier="free",
            )

        stored = providers._read_custom_profiles()["profiles"]
        self.assertEqual(len(stored), 100)
        updated = next(item for item in stored if item["id"] == created["id"])
        self.assertEqual(updated["label"], "At capacity edited")
        self.assertEqual(updated["api_key"], "sk-after-edit")
        self.assertEqual(edited["id"], created["id"])
        self.assertNotIn("api_key", edited)

    def test_unresolved_api_key_profile_stays_visible_with_disabled_models(self):
        model = "gemini-3.8-flash"
        catalog = [catalog_item(model, "free")]
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog), \
             patch.object(providers, "_probe_gemini_model_access", return_value=True):
            created = providers.tambah_custom_profile(
                "Gemini Project", "https://generativelanguage.googleapis.com/v1beta/openai",
                "AIza-test-project-key", model, account_tier="auto",
            )

        with patch.object(providers, "ollama_models", return_value=[]):
            listing = providers.daftar_provider()

        group = next(item for item in listing if item["id"] == "custom_profile_" + created["id"])
        # Gemini keys cannot reveal project billing, but Auto safely enables
        # only a model with documented Free Tier pricing.
        self.assertEqual(group["verification_status"], "valid")
        self.assertEqual(group["resolved_tier"], "free_unconfirmed")
        self.assertEqual(group["catalog_models"], [model])
        self.assertEqual(group["models"], [model])
        self.assertTrue(group["can_select"])
        self.assertNotIn("AIza-test-project-key", repr(group))
        self.assertNotIn("api_key", group)

    def test_all_key_catalogue_models_are_visible_but_only_current_tier_models_selectable(self):
        paid_model = "anthropic/claude-sonnet-4.5"
        catalog = [
            catalog_item(FREE_MODEL, "free", "0", "0"),
            catalog_item(paid_model, "paid", "0.000003", "0.000015"),
        ]
        with patch.object(providers, "_detect_openrouter_funding_tier", return_value=("free", "test Free key")), \
             patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
            created = providers.tambah_custom_profile(
                "OpenRouter Free", "https://openrouter.ai/api/v1",
                "sk-or-v1-test-free-picker", FREE_MODEL, account_tier="auto",
            )

        with patch.object(providers, "ollama_models", return_value=[]):
            listing = providers.daftar_provider()

        group = next(item for item in listing if item["id"] == "custom_profile_" + created["id"])
        self.assertEqual(set(group["catalog_models"]), {FREE_MODEL, paid_model})
        self.assertEqual(group["models"], [FREE_MODEL])
        self.assertTrue(group["can_select"])
        self.assertNotIn("sk-or-v1-test-free-picker", repr(group))

    def test_saved_legacy_model_is_not_dropped_when_catalog_is_not_yet_verified(self):
        profile = {
            "id": "legacyprofile123",
            "label": "Legacy endpoint",
            "base_url": "https://api.example.com/v1",
            "api_key": "sk-legacy-secret",
            "model": "example/model-a",
            "models": ["example/model-a", "example/model-b"],
            "provider_id": "custom",
            "verification_status": "unchecked",
            "verification_message": "Needs re-check",
        }
        with patch.object(providers, "daftar_custom_profiles", return_value=[
            providers._safe_profile_summary(profile)
        ]), patch.object(providers, "ollama_models", return_value=[]):
            listing = providers.daftar_provider()

        group = next(item for item in listing if item["id"] == "custom_profile_legacyprofile123")
        self.assertEqual(group["catalog_models"], ["example/model-a", "example/model-b"])
        self.assertEqual(group["models"], [])
        self.assertFalse(group["can_select"])
        self.assertNotIn("sk-legacy-secret", repr(group))


class GeminiNativeAPITransportTests(SimpleTestCase):
    def test_native_gemini_chat_uses_x_goog_api_key_and_not_query_string(self):
        response = Mock(status_code=200)
        response.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "hello"}]}}],
        }
        with patch.object(providers, "_api_key", return_value="AQ.example-key"), \
             patch.object(providers, "_to_gemini", return_value=("", [{"role": "user", "parts": [{"text": "hi"}]}])), \
             patch.object(providers.requests, "post", return_value=response) as post:
            result = providers._chat_gemini("gemini-3.8-flash", [{"role": "user", "content": "hi"}], [])
        self.assertEqual(result["content"], "hello")
        self.assertEqual(
            post.call_args.kwargs["headers"],
            {"x-goog-api-key": "AQ.example-key"},
        )
        self.assertNotIn("key=", post.call_args.args[0])

    def test_generate_llm_gemini_uses_native_key_header(self):
        response = Mock(status_code=200)
        response.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "generated"}]}}],
        }
        with patch.object(providers, "konfig_aktif", return_value=("gemini", "gemini-3.8-flash")), \
             patch.object(providers, "_api_key", return_value="AQ.example-key"), \
             patch.object(providers.requests, "post", return_value=response) as post:
            result = providers.generate_llm("hello")
        self.assertEqual(result, "generated")
        self.assertEqual(
            post.call_args.kwargs["headers"],
            {"x-goog-api-key": "AQ.example-key"},
        )
        self.assertNotIn("key=", post.call_args.args[0])


class GeminiSavedProfileNativeRoutingTests(SimpleTestCase):
    def setUp(self):
        self.profile = {
            "id": "gemini-profile",
            "label": "Google AI Studio / Gemini",
            "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
            "api_key": "AQ.saved-gemini-key",
            "model": "gemini-3.5-flash-lite",
            "models": ["gemini-3.5-flash-lite"],
        }

    def test_active_gemini_custom_openai_profile_uses_native_chat_transport(self):
        messages = [{"role": "user", "content": "hello"}]
        expected = {"content": "native response", "tool_calls": []}
        with patch.object(providers, "_active_custom_profile_for_model", return_value=self.profile), \
             patch.object(providers, "_chat_gemini", return_value=expected) as native_chat, \
             patch.object(providers, "_chat_openai_endpoint") as generic_chat:
            result = providers._chat_openai(
                "custom_openai", "gemini-3.5-flash-lite", messages, []
            )
        self.assertEqual(result, expected)
        native_chat.assert_called_once_with(
            "gemini-3.5-flash-lite", messages, [], api_key="AQ.saved-gemini-key"
        )
        generic_chat.assert_not_called()

    def test_explicit_gemini_custom_profile_uses_native_chat_transport(self):
        messages = [{"role": "user", "content": "hello"}]
        expected = {"content": "native response", "tool_calls": []}
        with patch.object(providers, "_read_custom_profiles", return_value={"profiles": [self.profile]}), \
             patch.object(providers, "_profile_verification_is_recent", return_value=True), \
             patch.object(providers, "_chat_gemini", return_value=expected) as native_chat, \
             patch.object(providers, "_chat_openai_endpoint") as generic_chat:
            result = providers._chat_custom_profile(
                "gemini-profile", "gemini-3.5-flash-lite", messages, []
            )
        self.assertEqual(result, expected)
        native_chat.assert_called_once_with(
            "gemini-3.5-flash-lite", messages, [], api_key="AQ.saved-gemini-key"
        )
        generic_chat.assert_not_called()

    def test_internal_gemini_generation_uses_saved_profile_key_and_native_endpoint(self):
        response = Mock(status_code=200)
        response.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "native generated"}]}}],
        }
        with patch.object(providers, "konfig_aktif", return_value=("custom_openai", "gemini-3.5-flash-lite")), \
             patch.object(providers, "_active_custom_profile_for_model", return_value=self.profile), \
             patch.object(providers.requests, "post", return_value=response) as post:
            result = providers.generate_llm("hello", json_mode=True)
        self.assertEqual(result, "native generated")
        self.assertEqual(
            post.call_args.args[0],
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent",
        )
        self.assertEqual(
            post.call_args.kwargs["headers"],
            {"x-goog-api-key": "AQ.saved-gemini-key"},
        )
        self.assertEqual(
            post.call_args.kwargs["json"]["generationConfig"],
            {"responseMimeType": "application/json"},
        )

    def test_gemini_http_error_includes_google_message_and_status(self):
        response = Mock(status_code=400)
        response.json.return_value = {
            "error": {
                "code": 400,
                "status": "INVALID_ARGUMENT",
                "message": "The supplied request field is not supported.",
            },
        }
        with patch.object(providers, "_to_gemini", return_value=("", [
            {"role": "user", "parts": [{"text": "hello"}]}
        ])), patch.object(providers.requests, "post", return_value=response):
            with self.assertRaisesRegex(
                RuntimeError,
                "INVALID_ARGUMENT.*The supplied request field is not supported",
            ):
                providers._chat_gemini(
                    "gemini-3.5-flash-lite", [{"role": "user", "content": "hello"}],
                    [], api_key="AQ.saved-gemini-key",
                )


class GroqAutomaticDetectionTests(SimpleTestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.path_patch = patch.object(
            providers, "CUSTOM_PROFILES_PATH",
            str(Path(self.tempdir.name) / "custom_ai_profiles.json"),
        )
        self.path_patch.start()
        self.addCleanup(self.path_patch.stop)
        self.addCleanup(self.tempdir.cleanup)

    def test_gsk_api_key_is_detected_as_groq_with_official_openai_base_url(self):
        provider, label, base_url = providers.detect_custom_provider("gsk_test-groq-key")
        self.assertEqual(provider, "groq")
        self.assertEqual(label, "Groq")
        self.assertEqual(base_url, "https://api.groq.com/openai/v1")

    def test_groq_models_catalogue_uses_authenticated_models_endpoint(self):
        response = Mock(status_code=200)
        response.json.return_value = {
            "object": "list",
            "data": [
                {"id": "openai/gpt-oss-120b", "active": True},
                {"id": "openai/retired-model", "active": False},
                {"id": "whisper-large-v3", "active": True},
                {"id": "canopylabs/orpheus-v1-english", "active": True},
                {"id": "meta-llama/llama-prompt-guard-2-22m", "active": True},
                {"id": "openai/gpt-oss-20b", "active": True},
            ],
        }
        with patch.object(providers.requests, "get", return_value=response) as get:
            records = providers._groq_model_records(
                "https://api.groq.com/openai/v1", "gsk_test-groq-key"
            )
        get.assert_called_once_with(
            "https://api.groq.com/openai/v1/models",
            headers={
                "Authorization": "Bearer gsk_test-groq-key",
                "Accept": "application/json",
            },
            timeout=(5, 15),
        )
        self.assertEqual(
            [item["id"] for item in records],
            ["openai/gpt-oss-120b", "openai/gpt-oss-20b"],
        )

    def test_groq_auto_uses_only_official_free_plan_models_without_claiming_billing_tier(self):
        catalog = [
            catalog_item(model_id, "free")
            for model_id in sorted(providers._GROQ_FREE_PLAN_CHAT_MODEL_IDS)
        ] + [catalog_item("provider/new-developer-model", "unknown")]
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog), \
             patch.object(providers, "aktifkan_custom_profile") as activate, \
             patch.object(providers, "simpan_konfig"):
            result = providers.auto_configure_custom_provider(
                "gsk_test-groq-key", account_tier="auto"
            )

        self.assertEqual(result["provider"], "groq")
        self.assertEqual(result["resolved_tier"], "free_unconfirmed")
        self.assertEqual(result["model"], "openai/gpt-oss-120b")
        self.assertEqual(set(result["models"]), providers._GROQ_FREE_PLAN_CHAT_MODEL_IDS)
        self.assertIn("official Free Plan Limits", result["tier_detection"])
        self.assertTrue(result["active"])
        activate.assert_called_once()

        with patch.object(providers, "ollama_models", return_value=[]):
            listing = providers.daftar_provider()
        group = next(
            item for item in listing
            if item["id"] == "custom_profile_" + result["profile_id"]
        )
        self.assertEqual(group["resolved_tier"], "free_unconfirmed")
        self.assertEqual(set(group["models"]), providers._GROQ_FREE_PLAN_CHAT_MODEL_IDS)
        self.assertTrue(group["can_select"])

        stored = providers._read_custom_profiles()["profiles"][0]
        self.assertIn("billing tier", stored["verification_message"].lower())

    def test_groq_auto_tier_filter_never_admits_unknown_models_as_free(self):
        catalog = [
            catalog_item("openai/gpt-oss-120b", "free"),
            catalog_item("provider/unpriced-model", "unknown"),
            catalog_item("provider/paid-model", "paid", "0.1", "0.2"),
        ]
        tier, message = providers._resolve_profile_account_tier(
            "groq", "auto", "gsk_test-groq-key"
        )
        allowed = providers._models_allowed_for_tier("groq", catalog, tier)
        self.assertEqual(tier, "free_unconfirmed")
        self.assertIn("cannot reveal", message)
        self.assertEqual([item["id"] for item in allowed], ["openai/gpt-oss-120b"])

    def test_groq_paid_auto_uses_live_known_chat_model_when_org_tier_is_confirmed_paid(self):
        catalog = [
            catalog_item("openai/gpt-oss-120b", "free"),
            catalog_item("provider/new-developer-model", "unknown"),
        ]
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog), \
             patch.object(providers, "aktifkan_custom_profile"), \
             patch.object(providers, "simpan_konfig"):
            result = providers.auto_configure_custom_provider(
                "gsk_test-groq-key", account_tier="paid"
            )
        self.assertEqual(result["resolved_tier"], "paid")
        self.assertEqual(result["model"], "openai/gpt-oss-120b")
        self.assertEqual(result["model_pricing"]["account_cost_class"], "paid")


class CustomAIProfileManagerTests(SimpleTestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.path_patch = patch.object(
            providers, "CUSTOM_PROFILES_PATH",
            str(Path(self.tempdir.name) / "custom_ai_profiles.json"),
        )
        self.path_patch.start()
        self.env_patch = patch.dict(os.environ, {
            "SIFO_CUSTOM_API_KEY": "",
            "SIFO_CUSTOM_API_BASE_URL": "",
            "SIFO_CUSTOM_API_MODEL": "",
            "SIFO_CUSTOM_API_LABEL": "",
            "SIFO_CUSTOM_API_MODELS": "",
        })
        self.env_patch.start()

    def tearDown(self):
        self.env_patch.stop()
        self.path_patch.stop()
        self.tempdir.cleanup()

    def test_gemini_auto_connect_activates_free_model_without_any_generation_probe(self):
        free_model = "gemini-3.8-flash"
        paid_model = "gemini-4-neon"
        catalog = [
            catalog_item(paid_model, "paid"),
            catalog_item("gemini-future-preview", "unknown"),
            catalog_item(free_model, "free"),
        ]
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog), \
             patch.object(providers, "_probe_gemini_model_access", return_value=True) as metadata_check, \
             patch.object(providers, "simpan_custom_provider") as save_legacy, \
             patch.object(providers, "simpan_konfig"), \
             patch.object(providers.requests, "post") as generation_post:
            result = providers.auto_configure_custom_provider(
                "AQ.test-ai-studio-key", provider_hint="google", account_tier="auto"
            )

        self.assertEqual(result["provider"], "google")
        self.assertEqual(result["resolved_tier"], "free_unconfirmed")
        self.assertEqual(result["model"], free_model)
        self.assertEqual(result["models"], [free_model])
        metadata_check.assert_called_once_with("AQ.test-ai-studio-key", free_model)
        save_legacy.assert_called_once()
        generation_post.assert_not_called()
        stored = providers._read_custom_profiles()["profiles"][0]
        self.assertEqual(
            {item["id"] for item in stored["full_model_catalog"]},
            {free_model, paid_model, "gemini-future-preview"},
        )
        self.assertIn("billing tier is not exposed", stored["verification_message"])

    def test_openrouter_free_profile_only_admits_no_top_up_free_variants(self):
        catalog = [
            catalog_item(FREE_MODEL, "free", "0", "0"),
            catalog_item(ZERO_PRICE_FUNDED_MODEL, "zero_price_credit_may_be_required", "0", "0"),
            catalog_item(PAID_MODEL, "paid", "0.000003", "0.000015"),
            catalog_item("provider/model-without-pricing", "unknown"),
        ]
        free_ids = [x["id"] for x in providers._models_allowed_for_tier("openrouter", catalog, "free")]
        paid_ids = [x["id"] for x in providers._models_allowed_for_tier("openrouter", catalog, "paid")]
        self.assertEqual(free_ids, [FREE_MODEL])
        self.assertIn(ZERO_PRICE_FUNDED_MODEL, paid_ids)
        self.assertIn(PAID_MODEL, paid_ids)
        self.assertNotIn("provider/model-without-pricing", paid_ids)

    def test_openrouter_key_endpoint_detects_exact_key_tier_without_management_key(self):
        free_key = Mock(status_code=200)
        free_key.json.return_value = {"data": {
            "is_free_tier": True, "is_management_key": False,
            "free_model_daily_requests": {"limit": 50, "remaining": 38},
        }}
        with patch.object(providers.requests, "get", return_value=free_key) as get:
            tier, message = providers._detect_openrouter_funding_tier("sk-or-v1-free-key")
        self.assertEqual(tier, "free")
        self.assertIn("is_free_tier=true", message)
        self.assertEqual(get.call_args.args[0], "https://openrouter.ai/api/v1/key")
        self.assertEqual(get.call_args.kwargs["headers"]["Authorization"], "Bearer sk-or-v1-free-key")

        paid_key = Mock(status_code=200)
        paid_key.json.return_value = {"data": {
            "is_free_tier": False, "is_management_key": False,
            "limit": 100, "limit_remaining": 74.5,
        }}
        with patch.object(providers.requests, "get", return_value=paid_key):
            tier, message = providers._detect_openrouter_funding_tier("sk-or-v1-paid-key")
        self.assertEqual(tier, "paid")
        self.assertIn("is_free_tier=false", message)

        invalid = Mock(status_code=401)
        with patch.object(providers.requests, "get", return_value=invalid):
            with self.assertRaisesRegex(ValueError, "API key"):
                providers._detect_openrouter_funding_tier("sk-or-v1-invalid")

    def test_openrouter_management_key_is_not_accepted_as_inference_key(self):
        management_key = Mock(status_code=200)
        management_key.json.return_value = {"data": {
            "is_free_tier": False, "is_management_key": True,
            "limit": 100, "limit_remaining": 100,
        }}
        with patch.object(providers.requests, "get", return_value=management_key):
            with self.assertRaisesRegex(ValueError, "Management API Key"):
                providers._detect_openrouter_funding_tier("sk-or-v1-management-key")

    def test_openrouter_key_endpoint_reports_daily_usage_and_reset_metadata(self):
        response = Mock(status_code=200)
        response.json.return_value = {"data": {
            "is_free_tier": True, "is_management_key": False,
            "free_model_daily_requests": {"used": 12, "limit": 50, "remaining": 38},
            "limit_remaining": 4.5, "limit_reset": "weekly",
        }}
        with patch.object(providers.requests, "get", return_value=response):
            tier, message = providers._detect_openrouter_funding_tier("sk-or-v1-usage-key")
        self.assertEqual(tier, "free")
        self.assertIn("Used today: 12", message)
        self.assertIn("Key limit reset: weekly", message)
        self.assertIn("API-key limit remaining: $4.5", message)

    def test_openrouter_key_metadata_explains_credit_history_and_effective_budget(self):
        response = Mock(status_code=200)
        response.headers = {}
        response.json.return_value = {"data": {
            "is_free_tier": False, "is_management_key": False,
            "limit_remaining": 12.5, "limit_reset": "weekly",
            "effective_budget": {
                "remaining_usd": 8.25, "scope": "key_limit",
                "limit_usd": 20, "spend_usd": 11.75,
            },
            "free_model_daily_requests": {"used": 5, "limit": 100, "remaining": 95},
            "expires_at": "2099-01-01T00:00:00Z",
        }}
        with patch.object(providers.requests, "get", return_value=response):
            tier, message = providers._detect_openrouter_funding_tier("sk-or-v1-metadata")
        self.assertEqual(tier, "paid")
        self.assertIn("riwayat pembelian kredit", message)
        self.assertIn("Effective budget remaining: $8.25", message)
        self.assertIn("Free-model daily requests remaining: 95/100", message)
        self.assertIn("Key expires at: 2099-01-01", message)

    def test_openrouter_budget_403_is_not_misreported_as_invalid_key(self):
        response = Mock(status_code=403)
        response.headers = {}
        response.json.return_value = {"error": {
            "message": "Key budget exceeded",
            "metadata": {"limit_source": "openrouter_key_limit"},
        }}
        with patch.object(providers.requests, "get", return_value=response):
            with self.assertRaises(RuntimeError) as raised:
                providers._detect_openrouter_funding_tier("sk-or-v1-budget")
        self.assertIn("HTTP 403", str(raised.exception))
        self.assertIn("budget/guardrail", str(raised.exception))
        self.assertIn("openrouter_key_limit", str(raised.exception))
        self.assertNotIn("token salah", str(raised.exception).lower())

    def test_openrouter_expired_key_is_rejected_from_official_expiry_metadata(self):
        response = Mock(status_code=200)
        response.headers = {}
        response.json.return_value = {"data": {
            "is_free_tier": True, "is_management_key": False,
            "expires_at": "2000-01-01T00:00:00Z",
        }}
        with patch.object(providers.requests, "get", return_value=response):
            with self.assertRaisesRegex(ValueError, "kedaluwarsa"):
                providers._detect_openrouter_funding_tier("sk-or-v1-expired")

    def test_openrouter_free_key_cannot_be_promoted_to_paid_by_ui_selection(self):
        free_key = Mock(status_code=200)
        free_key.json.return_value = {"data": {"is_free_tier": True}}
        with patch.object(providers.requests, "get", return_value=free_key):
            tier, _ = providers._resolve_profile_account_tier(
                "openrouter", "auto", "sk-or-v1-free-key"
            )
        self.assertEqual(tier, "free")

        free_key = Mock(status_code=200)
        free_key.json.return_value = {"data": {"is_free_tier": True}}
        with patch.object(providers.requests, "get", return_value=free_key):
            with self.assertRaises(providers.AccountTierMismatch):
                providers._resolve_profile_account_tier(
                    "openrouter", "paid", "sk-or-v1-free-key"
                )

    def test_gemini_free_and_paid_are_project_tiers_not_key_prefixes(self):
        free_models = [catalog_item("gemini-3.8-flash", "free")]
        paid_only = [catalog_item("gemini-3.1-pro-preview", "paid")]
        unknown = [catalog_item("gemini-next-preview", "unknown")]
        catalog = free_models + paid_only + unknown
        self.assertEqual(
            [x["id"] for x in providers._models_allowed_for_tier("google", catalog, "free")],
            ["gemini-3.8-flash"],
        )
        paid_allowed = providers._models_allowed_for_tier("google", catalog, "paid")
        self.assertEqual(
            [x["id"] for x in paid_allowed],
            ["gemini-3.8-flash", "gemini-3.1-pro-preview", "gemini-next-preview"],
        )
        annotated = providers._annotate_catalog_for_account("google", paid_allowed, "paid")
        self.assertTrue(all(x["account_cost_class"] == "paid" for x in annotated))
        tier, reason = providers._resolve_profile_account_tier("google", "auto", "AIza-test-key")
        self.assertEqual(tier, "free_unconfirmed")
        self.assertIn("billing tier cannot be read", reason)
        self.assertEqual(
            [item["id"] for item in providers._models_allowed_for_tier("google", catalog, tier)],
            ["gemini-3.8-flash"],
        )
        self.assertEqual(
            [item["id"] for item in providers._models_allowed_for_tier("google", catalog, "free_unconfirmed")],
            ["gemini-3.8-flash"],
        )

    def test_gemini_auto_filters_to_official_free_models_without_claiming_project_billing(self):
        tier, reason = providers._resolve_profile_account_tier("google", "auto", "AIza-example")
        self.assertEqual(tier, "free_unconfirmed")
        self.assertIn("billing tier cannot be read", reason)
        catalog = [
            catalog_item("gemini-3.8-flash", "free"),
            catalog_item("gemini-4-neon", "paid"),
            catalog_item("gemini-future-preview", "unknown"),
        ]
        allowed = providers._models_allowed_for_tier("google", catalog, tier)
        self.assertEqual([item["id"] for item in allowed], ["gemini-3.8-flash"])

    def test_google_auto_profile_enables_only_free_models_and_saves_billing_caveat(self):
        model = "gemini-3.8-flash"
        catalog = [
            catalog_item(model, "free"),
            catalog_item("gemini-4-neon", "paid"),
            catalog_item("gemini-future-preview", "unknown"),
        ]
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog), \
             patch.object(providers, "_probe_gemini_model_access", return_value=True) as metadata_check:
            created = providers.tambah_custom_profile(
                "Gemini Project", "https://generativelanguage.googleapis.com/v1beta/openai",
                "AIza-test-project-key", model, account_tier="auto",
            )
        profile = providers._read_custom_profiles()["profiles"][0]
        self.assertEqual(created["verification_status"], "valid")
        self.assertEqual(profile["resolved_tier"], "free_unconfirmed")
        self.assertEqual(profile["models"], [model])
        self.assertEqual([item["id"] for item in profile["full_model_catalog"]], [
            model, "gemini-4-neon", "gemini-future-preview"
        ])
        self.assertIn("billing tier is not exposed", profile["verification_message"])
        metadata_check.assert_called_once_with("AIza-test-project-key", model)

        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog), \
             patch.object(providers, "_probe_gemini_model_access", return_value=True):
            checked = providers.set_custom_profile_tier(created["id"], "free")
        self.assertTrue(checked["valid"])
        self.assertEqual(checked["resolved_tier"], "free")
        self.assertEqual(checked["models"], [model])

    def test_google_403_blocks_profile_catalog_even_when_listmodels_shows_the_model(self):
        model = "gemini-3.8-flash"
        catalog = [catalog_item(model, "free")]
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog), \
             patch.object(providers, "_probe_gemini_model_access", return_value=True):
            created = providers.tambah_custom_profile(
                "Gemini Free Project", "https://generativelanguage.googleapis.com/v1beta/openai",
                "AIza-free-project-key", model, account_tier="free",
            )
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog), \
             patch.object(
                 providers, "_probe_gemini_model_access",
                 side_effect=providers.AccountTierMismatch("Free Tier is unavailable for this project (HTTP 403)."),
             ):
            checked = providers.verifikasi_custom_profile(created["id"])
        self.assertFalse(checked["valid"])
        self.assertEqual(checked["verification_status"], "access_denied")
        self.assertEqual(checked["models"], [])
        listed = providers.daftar_custom_profiles()[0]
        self.assertEqual(listed["verification_status"], "access_denied")

    def test_gemini_metadata_check_treats_rate_limit_as_uncertain_without_generation(self):
        response = Mock(status_code=429)
        response.json.return_value = {"error": {"message": "quota exceeded"}}
        with patch.object(providers.requests, "get", return_value=response) as get, \
             patch.object(providers.requests, "post") as post:
            with self.assertRaises(providers.ModelAccessUncertain):
                providers._probe_gemini_model_access("AQ.example-key", "gemini-3.8-flash")
        self.assertEqual(
            get.call_args.kwargs["headers"]["x-goog-api-key"],
            "AQ.example-key",
        )
        post.assert_not_called()

    def test_gemini_native_listmodels_uses_aq_header_base_model_id_and_official_tiers(self):
        response = Mock(status_code=200)
        response.json.return_value = {
            "models": [
                {"name": "models/gemini-3.8-flash-001", "baseModelId": "gemini-3.8-flash",
                 "displayName": "Gemini 3.8 Flash",
                 "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-3.6-flash-001", "baseModelId": "gemini-3.6-flash",
                 "displayName": "Gemini 3.6 Flash",
                 "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-3.5-flash-lite", "baseModelId": "gemini-3.5-flash-lite",
                 "displayName": "Gemini 3.5 Flash Lite",
                 "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-3.1-flash-lite", "baseModelId": "gemini-3.1-flash-lite",
                 "displayName": "Gemini 3.1 Flash Lite",
                 "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-4-neon", "baseModelId": "gemini-4-neon",
                 "displayName": "Gemini 4 Neon",
                 "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-2.5-flash", "baseModelId": "gemini-2.5-flash",
                 "displayName": "Gemini 2.5 Flash",
                 "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-future-preview", "baseModelId": "gemini-future-preview",
                 "displayName": "Future Preview",
                 "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-embedding", "supportedGenerationMethods": ["embedContent"]},
            ]
        }
        with patch.object(providers.requests, "get", return_value=response) as get:
            catalog = providers._gemini_model_catalog("AQ.test-key")
        get.assert_called_once_with(
            "https://generativelanguage.googleapis.com/v1beta/models",
            headers={"x-goog-api-key": "AQ.test-key", "Accept": "application/json"},
            params={"pageSize": 100},
            timeout=(5, 20),
        )
        self.assertEqual(
            {(x["id"], x["tier_class"]) for x in catalog},
            {
                ("gemini-3.8-flash", "free"),
                ("gemini-3.6-flash", "free"),
                ("gemini-3.5-flash-lite", "free"),
                ("gemini-3.1-flash-lite", "free"),
                ("gemini-4-neon", "paid"),
                ("gemini-2.5-flash", "unknown"),
                ("gemini-future-preview", "unknown"),
            },
        )

    def test_gemini_listmodels_paginates_and_does_not_drop_second_page(self):
        first = Mock(status_code=200)
        first.json.return_value = {
            "models": [{"name": "models/gemini-3.8-flash", "baseModelId": "gemini-3.8-flash",
                        "supportedGenerationMethods": ["generateContent"]}],
            "nextPageToken": "next-page",
        }
        second = Mock(status_code=200)
        second.json.return_value = {
            "models": [{"name": "models/gemini-3.6-flash", "baseModelId": "gemini-3.6-flash",
                        "supportedGenerationMethods": ["generateContent"]}],
        }
        with patch.object(providers.requests, "get", side_effect=[first, second]) as get:
            catalog = providers._gemini_model_catalog("AIza-test-key")
        self.assertEqual({item["id"] for item in catalog}, {"gemini-3.8-flash", "gemini-3.6-flash"})
        self.assertEqual(get.call_count, 2)
        self.assertEqual(get.call_args_list[1].kwargs["params"], {"pageSize": 100, "pageToken": "next-page"})

    def test_gemini_model_metadata_verification_is_read_only(self):
        response = Mock(status_code=200)
        response.json.return_value = {
            "name": "models/gemini-3.8-flash-001",
            "baseModelId": "gemini-3.8-flash",
            "supportedGenerationMethods": ["generateContent"],
        }
        with patch.object(providers.requests, "get", return_value=response) as get, \
             patch.object(providers.requests, "post") as post:
            self.assertTrue(providers._probe_gemini_model_access("AQ.test-key", "gemini-3.8-flash"))
        self.assertEqual(
            get.call_args.kwargs["headers"]["x-goog-api-key"],
            "AQ.test-key",
        )
        post.assert_not_called()

    def test_aq_authorization_key_is_detected_as_google_ai_studio(self):
        provider, label, base_url = providers.detect_custom_provider("AQ.test-ai-studio-key")
        self.assertEqual(provider, "google")
        self.assertEqual(label, "Google AI Studio / Gemini")
        self.assertEqual(
            base_url,
            "https://generativelanguage.googleapis.com/v1beta/openai",
        )

    def test_api_key_input_normalizes_bearer_and_environment_assignment_formats(self):
        cases = {
            'Bearer sk-or-v1-openrouter-test': 'sk-or-v1-openrouter-test',
            'OPENROUTER_API_KEY="sk-or-v1-openrouter-test"': 'sk-or-v1-openrouter-test',
            "export REQUESTY_API_KEY='sk-requesty-test'": 'sk-requesty-test',
            'REQUESTY_API_KEY=Bearer sk-requesty-test': 'sk-requesty-test',
        }
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(providers.normalize_provider_api_key(raw), expected)
        with self.assertRaisesRegex(ValueError, "satu API key"):
            providers.normalize_provider_api_key("sk-one\nsk-two")

    def test_requesty_current_documented_sk_key_can_be_selected_without_prefix_assumption(self):
        provider, label, base_url = providers.detect_custom_provider(
            'REQUESTY_API_KEY="sk-requesty-test"', provider_hint="requesty"
        )
        self.assertEqual(provider, "requesty")
        self.assertEqual(label, "Requesty")
        self.assertEqual(base_url, "https://router.requesty.ai/v1")

    def test_requesty_current_rqy_prefix_is_detected_automatically(self):
        provider, label, base_url = providers.detect_custom_provider("rqy_test-key")
        self.assertEqual(provider, "requesty")
        self.assertEqual(label, "Requesty")
        self.assertEqual(base_url, "https://router.requesty.ai/v1")

    def test_requesty_current_rqsty_key_prefix_is_detected_automatically(self):
        provider, label, base_url = providers.detect_custom_provider("rqsty-test-key")
        self.assertEqual(provider, "requesty")
        self.assertEqual(label, "Requesty")
        self.assertEqual(base_url, "https://router.requesty.ai/v1")

    def test_legacy_requesty_sk_key_uses_explicit_hint_without_openai_probe(self):
        with patch.object(providers.requests, "get") as get:
            provider, label, base_url = providers.detect_custom_provider(
                "sk-legacy-requesty-key", provider_hint="requesty"
            )
        self.assertEqual(provider, "requesty")
        self.assertEqual(label, "Requesty")
        self.assertEqual(base_url, "https://router.requesty.ai/v1")
        get.assert_not_called()

    def test_requesty_free_allowlist_matches_current_official_free_models_catalogue(self):
        expected = {
            "nvidia/nemotron-3-ultra-550b-a55b",
            "nvidia/nemotron-3-super-120b-a12b",
            "nvidia/nemotron-3-nano-30b-a3b",
            "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning",
            "poolside/laguna-xs.2",
            "poolside/laguna-m.1",
            "google/gemma-4-31b-it",
            "mistral/leanstral-1-5",
            "nvidia/nemotron-3.5-content-safety",
            "nvidia/nemotron-3.5-lightning-30b-a3b",
            "nvidia/muse-glimmer-30b",
            "novita/ling-3.1-flash",
            "novita/inclusionai/ling-3.0-tiny",
        }
        self.assertEqual(providers._REQUESTY_FREE_MODEL_IDS, expected)
        catalog = [
            catalog_item(model, "free" if model in expected else "paid")
            for model in expected | {"anthropic/claude-opus-4.7"}
        ]
        free_ids = {x["id"] for x in providers._models_allowed_for_tier("requesty", catalog, "free")}
        self.assertEqual(free_ids, expected)
        self.assertEqual(
            {x["id"] for x in providers._models_allowed_for_tier("requesty", catalog, "all")},
            {x["id"] for x in catalog},
        )
        self.assertEqual(
            {x["id"] for x in providers._models_allowed_for_tier("requesty", catalog, "paid")},
            {x["id"] for x in catalog},
        )

    def test_requesty_auto_is_model_pricing_not_an_account_billing_tier(self):
        tier, detail = providers._resolve_profile_account_tier("requesty", "auto", "sk-requesty-key")
        self.assertEqual(tier, "all")
        self.assertIn("model-based", detail)
        catalog = [
            catalog_item(REQUESTY_FREE_MODEL, "free", "0", "0"),
            catalog_item("anthropic/claude-opus-4.7", "paid", "0.00001", "0.00005"),
            catalog_item("provider/model-without-pricing", "unknown"),
        ]
        allowed = providers._models_allowed_for_tier("requesty", catalog, tier)
        self.assertEqual([item["id"] for item in allowed], [item["id"] for item in catalog])

    def test_requesty_catalog_uses_authenticated_key_scoped_models_and_live_prices(self):
        response = Mock(status_code=200)
        response.json.return_value = {"object": "list", "data": [
            {"api": "chat", "id": REQUESTY_FREE_MODEL, "name": "Nemotron Lightning",
             "input_price": 0, "output_price": 0, "pricing": [{"input_price": 0, "output_price": 0}]},
            {"api": "chat", "id": "anthropic/claude-opus-4.7", "input_price": 0.00001,
             "output_price": 0.00005, "pricing": [{"input_price": 0.00001, "output_price": 0.00005}]},
            {"api": "chat", "id": "provider/approved-model-no-pricing"},
            {"api": "embedding", "id": "openai/text-embedding-3-small",
             "input_price": 0.0000001, "output_price": 0},
        ]}
        with patch.object(providers.requests, "get", return_value=response) as get:
            catalog = providers.discover_requesty_model_catalog("sk-requesty-key")
        get.assert_called_once_with(
            "https://router.requesty.ai/v1/models",
            headers={
                "Authorization": "Bearer sk-requesty-key",
                "Accept": "application/json",
            },
            timeout=(5, 20),
        )
        self.assertEqual(
            [(item["id"], item["tier_class"]) for item in catalog],
            [
                (REQUESTY_FREE_MODEL, "free"),
                ("anthropic/claude-opus-4.7", "paid"),
                ("provider/approved-model-no-pricing", "unknown"),
            ],
        )

    def test_requesty_shared_sk_key_detection_accepts_authenticated_empty_model_list(self):
        empty = Mock(status_code=200)
        empty.json.return_value = {"object": "list", "data": []}
        rejected = Mock(status_code=401)
        rejected.json.return_value = {"error": {"message": "Unauthorized"}}
        with patch.object(providers.requests, "get", side_effect=[rejected, empty, rejected, rejected]):
            provider, label, base_url = providers.detect_custom_provider("sk-requesty-no-approved-models")
        self.assertEqual(provider, "requesty")
        self.assertEqual(label, "Requesty")
        self.assertEqual(base_url, "https://router.requesty.ai/v1")

    def test_requesty_catalog_accepts_chat_completions_metadata_and_pricing_object(self):
        response = Mock(status_code=200)
        response.json.return_value = {"object": "list", "data": [
            {"api": "chat.completions", "id": "openai/gpt-test",
             "pricing": {"input_price": 0.000001, "output_price": 0.000002}},
            {"api": "embeddings", "id": "openai/embed-test",
             "pricing": {"input_price": 0.000001, "output_price": 0}},
        ]}
        with patch.object(providers.requests, "get", return_value=response):
            catalog = providers.discover_requesty_model_catalog("Bearer sk-requesty-test")
        self.assertEqual([item["id"] for item in catalog], ["openai/gpt-test"])
        self.assertEqual(catalog[0]["tier_class"], "paid")
        self.assertEqual(catalog[0]["prompt_price"], 0.000001)
        self.assertEqual(catalog[0]["completion_price"], 0.000002)

    def test_requesty_invalid_key_is_rejected_by_authenticated_model_list(self):
        response = Mock(status_code=403)
        with patch.object(providers.requests, "get", return_value=response):
            with self.assertRaisesRegex(ValueError, "Requesty menolak API key"):
                providers.discover_requesty_model_catalog("sk-requesty-invalid")

    def test_requesty_key_verification_does_not_send_a_billable_chat_completion(self):
        catalog = [
            catalog_item(REQUESTY_FREE_MODEL, "free", "0", "0"),
            catalog_item("anthropic/claude-opus-4.7", "paid", "0.00001", "0.00005"),
        ]
        with patch.object(providers.requests, "post") as post:
            self.assertEqual(
                providers.verify_requesty_api_key("sk-requesty-key", catalog, "anthropic/claude-opus-4.7"),
                "anthropic/claude-opus-4.7",
            )
        post.assert_not_called()

    def test_requesty_auto_connect_activates_free_model_and_keeps_full_key_scoped_catalog(self):
        catalog = [
            catalog_item("anthropic/claude-opus-4.7", "paid", "0.00001", "0.00005"),
            catalog_item(REQUESTY_FREE_MODEL, "free", "0", "0"),
            catalog_item("provider/approved-model-no-pricing", "unknown"),
        ]
        with patch.object(providers, "detect_custom_provider", return_value=(
            "requesty", "Requesty", "https://router.requesty.ai/v1"
        )), patch.object(providers, "discover_profile_model_catalog", return_value=catalog), \
             patch.object(providers, "verify_requesty_api_key", return_value=REQUESTY_FREE_MODEL) as verify, \
             patch.object(providers, "simpan_konfig"):
            result = providers.auto_configure_custom_provider(
                "sk-requesty-key", provider_hint="requesty", account_tier="auto"
            )
        self.assertEqual(result["provider"], "requesty")
        self.assertEqual(result["resolved_tier"], "all")
        self.assertEqual(result["model"], REQUESTY_FREE_MODEL)
        self.assertEqual(set(result["models"]), {item["id"] for item in catalog})
        verify.assert_called_once_with("sk-requesty-key", catalog, model=REQUESTY_FREE_MODEL)

    def test_groq_free_plan_catalogue_is_separate_from_developer_billing_tier(self):
        free_models = [
            catalog_item(model, "free")
            for model in providers._GROQ_FREE_PLAN_CHAT_MODEL_IDS
        ]
        new_paid = catalog_item("groq/new-developer-model", "unknown")
        free_ids = {x["id"] for x in providers._models_allowed_for_tier("groq", free_models + [new_paid], "free")}
        paid_ids = {x["id"] for x in providers._models_allowed_for_tier("groq", free_models + [new_paid], "paid")}
        self.assertEqual(free_ids, providers._GROQ_FREE_PLAN_CHAT_MODEL_IDS)
        self.assertIn("groq/new-developer-model", paid_ids)
        self.assertEqual(
            providers._annotate_catalog_for_account("groq", free_models, "paid")[0]["account_cost_class"],
            "paid",
        )
        tier, reason = providers._resolve_profile_account_tier("groq", "auto", "gsk-example")
        self.assertEqual(tier, "free_unconfirmed")
        self.assertIn("free_plan_model_filter", reason)

    def test_auto_tier_never_marks_unknown_custom_models_as_free(self):
        catalog = [catalog_item("custom/unknown-model", "unknown")]
        self.assertEqual(providers._models_allowed_for_tier("custom", catalog, "free"), [])
        paid = providers._models_allowed_for_tier("custom", catalog, "paid")
        self.assertEqual([x["id"] for x in paid], ["custom/unknown-model"])
        self.assertEqual(
            providers._annotate_catalog_for_account("custom", paid, "paid")[0]["account_cost_class"],
            "unknown",
        )

    def test_profiles_can_be_added_listed_and_deleted_without_exposing_keys(self):
        models = [FREE_MODEL, "qwen/qwen3-4b:free"]
        key = "sk-test-secret-not-for-output"
        with patch.object(providers, "_detect_openrouter_funding_tier", return_value=("paid", "test key tier")), \
             patch.object(providers, "discover_profile_model_catalog", return_value=[
                 catalog_item(model, "free", "0", "0") for model in models
             ]):
            created = providers.tambah_custom_profile(
                "OpenRouter Personal", "https://openrouter.ai/api/v1",
                key, models[0], models, account_tier="free",
            )
        profiles = providers.daftar_custom_profiles()
        self.assertEqual(len(profiles), 1)
        self.assertEqual(profiles[0]["id"], created["id"])
        self.assertEqual(profiles[0]["model_total"], 2)
        self.assertEqual(profiles[0]["provider_id"], "openrouter")
        self.assertEqual(profiles[0]["verification_status"], "valid")
        self.assertEqual(profiles[0]["resolved_tier"], "free")
        self.assertTrue(profiles[0]["key_ada"])
        self.assertNotIn("api_key", profiles[0])
        self.assertNotIn(key, repr(profiles))
        deleted = providers.hapus_custom_profile(created["id"])
        self.assertTrue(deleted["deleted"])
        self.assertEqual(providers.daftar_custom_profiles(), [])

    def test_free_profile_rejects_a_paid_model_even_when_the_key_can_list_it(self):
        catalog = [
            catalog_item(FREE_MODEL, "free", "0", "0"),
            catalog_item(PAID_MODEL, "paid", "0.000003", "0.000015"),
        ]
        with patch.object(providers, "_detect_openrouter_funding_tier", return_value=("paid", "test key tier")), \
             patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
            with self.assertRaisesRegex(ValueError, "tidak cocok dengan Account tier FREE"):
                providers.tambah_custom_profile(
                    "OpenRouter Free", "https://openrouter.ai/api/v1",
                    "sk-free-key", PAID_MODEL, account_tier="free",
                )

    def test_paid_profile_can_select_a_paid_model_and_stores_price_evidence(self):
        catalog = [
            catalog_item(FREE_MODEL, "free", "0", "0"),
            catalog_item(PAID_MODEL, "paid", "0.000003", "0.000015"),
        ]
        with patch.object(providers, "_detect_openrouter_funding_tier", return_value=("paid", "test key tier")), \
             patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
            created = providers.tambah_custom_profile(
                "OpenRouter Paid", "https://openrouter.ai/api/v1",
                "sk-paid-key", PAID_MODEL, account_tier="paid",
            )
        profile = providers._read_custom_profiles()["profiles"][0]
        self.assertEqual(created["model"], PAID_MODEL)
        self.assertEqual(profile["account_tier"], "paid")
        self.assertEqual(profile["resolved_tier"], "paid")
        self.assertEqual(profile["models"], [FREE_MODEL, PAID_MODEL])
        self.assertEqual(len(profile["full_model_catalog"]), 2)

    def test_same_endpoint_can_keep_different_api_keys_as_distinct_profiles(self):
        model = FREE_MODEL
        catalog = [catalog_item(model, "free", "0", "0")]
        with patch.object(providers, "_detect_openrouter_funding_tier", return_value=("paid", "test key tier")), \
             patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
            first = providers.tambah_custom_profile(
                "Personal", "https://openrouter.ai/api/v1", "sk-first-key", model,
                account_tier="free",
            )
            second = providers.tambah_custom_profile(
                "Work", "https://openrouter.ai/api/v1", "sk-second-key", model,
                account_tier="free",
            )
        profiles = providers.daftar_custom_profiles()
        self.assertEqual(len(profiles), 2)
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual({item["label"] for item in profiles}, {"Personal", "Work"})
        self.assertNotIn("sk-first-key", repr(profiles))
        self.assertNotIn("sk-second-key", repr(profiles))

    def test_saved_profile_verification_uses_its_own_key_url_and_tier(self):
        url = "https://openrouter.ai/api/v1"
        catalog = [catalog_item(FREE_MODEL, "free", "0", "0")]
        with patch.object(providers, "_detect_openrouter_funding_tier", return_value=("paid", "test key tier")), \
             patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
            profile = providers.tambah_custom_profile(
                "My key", url, "sk-correct-key", FREE_MODEL, account_tier="free"
            )

        def check_exact_pair(provider_id, base_url, api_key):
            self.assertEqual(provider_id, "openrouter")
            self.assertEqual(base_url, url)
            self.assertEqual(api_key, "sk-correct-key")
            return catalog

        with patch.object(providers, "_detect_openrouter_funding_tier", return_value=("paid", "test key tier")), \
             patch.object(providers, "discover_profile_model_catalog", side_effect=check_exact_pair) as check:
            result = providers.verifikasi_custom_profile(profile["id"])
        check.assert_called_once_with("openrouter", url, "sk-correct-key")
        self.assertTrue(result["valid"])
        self.assertEqual(result["verification_status"], "valid")
        self.assertEqual(result["resolved_tier"], "free")
        self.assertNotIn("api_key", result)
        self.assertNotIn("sk-correct-key", repr(result))

    def test_changing_profile_to_free_flags_a_saved_paid_model_as_tier_mismatch(self):
        catalog = [catalog_item(PAID_MODEL, "paid", "0.000003", "0.000015")]
        with patch.object(providers, "_detect_openrouter_funding_tier", return_value=("paid", "test key tier")), \
             patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
            profile = providers.tambah_custom_profile(
                "Paid model", "https://openrouter.ai/api/v1", "sk-profile-key",
                PAID_MODEL, account_tier="paid",
            )
        with patch.object(providers, "_detect_openrouter_funding_tier", return_value=("paid", "test key tier")), \
             patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
            result = providers.set_custom_profile_tier(profile["id"], "free")
        self.assertFalse(result["valid"])
        self.assertEqual(result["verification_status"], "tier_mismatch")
        self.assertEqual(result["models"], [])
        stored = providers._read_custom_profiles()["profiles"][0]
        self.assertEqual(stored["account_tier"], "free")
        self.assertEqual(stored["verification_status"], "tier_mismatch")

    def test_legacy_saved_provider_key_is_imported_without_claiming_paid_tier(self):
        env = {
            "SIFO_CUSTOM_API_LABEL": "Existing OpenRouter",
            "SIFO_CUSTOM_API_BASE_URL": "https://openrouter.ai/api/v1",
            "SIFO_CUSTOM_API_MODEL": FREE_MODEL,
            "SIFO_CUSTOM_API_MODELS": '["' + FREE_MODEL + '"]',
            "SIFO_CUSTOM_API_KEY": "sk-existing-secret",
        }
        with patch.dict("os.environ", env), patch.object(
            providers, "konfig_aktif", return_value=("custom_openai", FREE_MODEL)
        ):
            profiles = providers.daftar_custom_profiles()
        self.assertEqual(len(profiles), 1)
        self.assertEqual(profiles[0]["provider_id"], "openrouter")
        self.assertEqual(profiles[0]["verification_status"], "unchecked")
        self.assertEqual(profiles[0]["account_tier"], "auto")
        self.assertNotIn("api_key", profiles[0])
        self.assertNotIn("sk-existing-secret", repr(profiles))

    def test_stale_legacy_env_does_not_override_existing_active_profile(self):
        chosen = {
            "id": "chosen-profile", "label": "Chosen Requesty profile",
            "base_url": "https://router.requesty.ai/v1", "api_key": "sk-chosen-key",
            "model": REQUESTY_FREE_MODEL, "models": [REQUESTY_FREE_MODEL],
            "provider_id": "requesty", "verification_status": "valid",
            "allowed_model_catalog": [catalog_item(REQUESTY_FREE_MODEL, "free")],
        }
        providers._write_custom_profiles({"active_id": "chosen-profile", "profiles": [chosen]})
        stale_env = {
            "SIFO_CUSTOM_API_LABEL": "Old OpenRouter profile",
            "SIFO_CUSTOM_API_BASE_URL": "https://openrouter.ai/api/v1",
            "SIFO_CUSTOM_API_MODEL": FREE_MODEL,
            "SIFO_CUSTOM_API_MODELS": '["' + FREE_MODEL + '"]',
            "SIFO_CUSTOM_API_KEY": "sk-old-openrouter-key",
        }
        with patch.dict("os.environ", stale_env), patch.object(
            providers, "konfig_aktif", return_value=("custom_openai", FREE_MODEL)
        ):
            profiles = providers.daftar_custom_profiles()
        active = [item for item in profiles if item["active"]]
        self.assertEqual([item["id"] for item in active], ["chosen-profile"])

    def test_active_custom_openai_routes_to_exact_saved_profile_credentials(self):
        profile = {
            "id": "active-profile", "label": "OpenRouter Personal",
            "base_url": "https://openrouter.ai/api/v1", "api_key": "sk-profile-key",
            "model": FREE_MODEL, "models": [FREE_MODEL],
            "verification_status": "valid",
            "allowed_model_catalog": [catalog_item(FREE_MODEL, "free")],
        }
        data = {"active_id": "active-profile", "profiles": [profile]}
        with patch.object(providers, "_read_custom_profiles", return_value=data), \
             patch.object(providers, "_import_legacy_custom_profile", return_value=(data, False)), \
             patch.object(providers, "_profile_verification_is_recent", return_value=True), \
             patch.object(providers, "_chat_openai_endpoint", return_value={"content": "ok", "tool_calls": []}) as send:
            result = providers._chat_openai(
                "custom_openai", FREE_MODEL, [{"role": "user", "content": "hello"}], []
            )
        self.assertEqual(result["content"], "ok")
        send.assert_called_once()
        self.assertEqual(
            send.call_args.args[:3],
            ("https://openrouter.ai/api/v1", "sk-profile-key", FREE_MODEL),
        )

    def test_first_chat_verifies_an_unchecked_saved_requesty_key_before_sending(self):
        catalog = [catalog_item(REQUESTY_FREE_MODEL, "free")]
        profile = {
            "id": "unchecked-profile", "label": "Requesty Personal",
            "base_url": "https://router.requesty.ai/v1", "api_key": "sk-requesty-key",
            "model": REQUESTY_FREE_MODEL, "models": [REQUESTY_FREE_MODEL],
            "account_tier": "auto", "verification_status": "unchecked",
        }
        data = {"active_id": "unchecked-profile", "profiles": [profile]}
        messages = [{"role": "user", "content": "hello"}]
        with patch.object(providers, "_read_custom_profiles", return_value=data), \
             patch.object(providers, "_import_legacy_custom_profile", return_value=(data, False)), \
             patch.object(providers, "discover_profile_model_catalog", return_value=catalog) as discover, \
             patch.object(providers, "verify_requesty_api_key", return_value=REQUESTY_FREE_MODEL) as key_check, \
             patch.object(providers, "_write_custom_profiles"), \
             patch.object(providers, "_chat_openai_endpoint", return_value={"content": "ok", "tool_calls": []}) as send:
            providers._chat_openai("custom_openai", REQUESTY_FREE_MODEL, messages, [])
        discover.assert_called_once_with("requesty", "https://router.requesty.ai/v1", "sk-requesty-key")
        send.assert_called_once_with(
            "https://router.requesty.ai/v1", "sk-requesty-key", REQUESTY_FREE_MODEL, messages, []
        )
        self.assertEqual(profile["verification_status"], "valid")
        self.assertEqual(profile["resolved_tier"], "all")

    def test_direct_profile_chat_verifies_saved_key_before_sending(self):
        catalog = [catalog_item(REQUESTY_FREE_MODEL, "free")]
        profile = {
            "id": "direct-profile", "label": "Direct Requesty",
            "base_url": "https://router.requesty.ai/v1", "api_key": "sk-direct-profile-key",
            "model": REQUESTY_FREE_MODEL, "models": [REQUESTY_FREE_MODEL],
            "account_tier": "auto", "verification_status": "unchecked",
        }
        data = {"active_id": "", "profiles": [profile]}
        messages = [{"role": "user", "content": "hello"}]
        with patch.object(providers, "_read_custom_profiles", return_value=data), \
             patch.object(providers, "discover_profile_model_catalog", return_value=catalog) as discover, \
             patch.object(providers, "verify_requesty_api_key", return_value=REQUESTY_FREE_MODEL) as key_check, \
             patch.object(providers, "_write_custom_profiles"), \
             patch.object(providers, "_chat_openai_endpoint", return_value={"content": "ok", "tool_calls": []}) as send:
            result = providers._chat_custom_profile("direct-profile", REQUESTY_FREE_MODEL, messages, [])
        discover.assert_called_once_with("requesty", "https://router.requesty.ai/v1", "sk-direct-profile-key")
        send.assert_called_once_with(
            "https://router.requesty.ai/v1", "sk-direct-profile-key",
            REQUESTY_FREE_MODEL, messages, []
        )
        self.assertTrue(result["content"] == "ok")
        self.assertEqual(profile["verification_status"], "valid")

    def test_saved_custom_profile_is_not_marked_active_when_local_ai_is_selected(self):
        profile = {
            "id": "saved-profile", "label": "Saved OpenRouter",
            "base_url": "https://openrouter.ai/api/v1", "api_key": "sk-saved-profile",
            "model": FREE_MODEL, "models": [FREE_MODEL],
            "allowed_model_catalog": [catalog_item(FREE_MODEL, "free")],
            "provider_id": "openrouter", "verification_status": "valid",
        }
        providers._write_custom_profiles({"active_id": "saved-profile", "profiles": [profile]})
        with patch.dict("os.environ", {}, clear=True), patch.object(
            providers, "konfig_aktif", return_value=("ollama", "local-model")
        ):
            profiles = providers.daftar_custom_profiles()
        self.assertEqual(len(profiles), 1)
        self.assertFalse(profiles[0]["active"])

    def test_provider_catalog_keeps_local_and_each_tier_filtered_profile_separate(self):
        profiles = [
            {
                "id": "profile-openrouter", "label": "Personal",
                "provider_id": "openrouter", "provider_label": "OpenRouter",
                "base_url": "https://openrouter.ai/api/v1", "model": FREE_MODEL,
                "models": [FREE_MODEL], "model_catalog": [catalog_item(FREE_MODEL, "free")],
                "key_ada": True, "verification_status": "valid",
                "account_tier": "free", "resolved_tier": "free",
            },
            {
                "id": "profile-requesty", "label": "Work",
                "provider_id": "requesty", "provider_label": "Requesty",
                "base_url": "https://router.requesty.ai/v1", "model": REQUESTY_FREE_MODEL,
                "models": [REQUESTY_FREE_MODEL], "model_catalog": [catalog_item(REQUESTY_FREE_MODEL, "free")],
                "key_ada": True, "verification_status": "valid",
                "account_tier": "auto", "resolved_tier": "free",
            },
        ]
        with patch.object(providers, "ollama_models", return_value=["local-model"]), \
             patch.object(providers, "daftar_custom_profiles", return_value=profiles):
            catalog = providers.daftar_provider()
        self.assertEqual([item["id"] for item in catalog[:2]], ["ollama", "litellm"])
        custom = catalog[2:]
        self.assertEqual(
            [item["id"] for item in custom],
            ["custom_profile_profile-openrouter", "custom_profile_profile-requesty"],
        )
        self.assertEqual([item["models"] for item in custom], [[FREE_MODEL], [REQUESTY_FREE_MODEL]])
        self.assertNotIn("api_key", repr(catalog))

    def test_stale_pre_tier_profile_catalog_is_hidden_until_reverified(self):
        profile = {
            "id": "old-profile", "label": "Legacy profile",
            "base_url": "https://openrouter.ai/api/v1", "api_key": "sk-old-key",
            "model": PAID_MODEL, "models": [FREE_MODEL, PAID_MODEL],
            "provider_id": "openrouter", "verification_status": "valid",
            # No allowed_model_catalog means this was verified before tier filtering existed.
        }
        with patch.object(providers, "ollama_models", return_value=[]), \
             patch.object(providers, "daftar_custom_profiles", return_value=[providers._safe_profile_summary(profile)]):
            catalog = providers.daftar_provider()
        self.assertEqual([item["id"] for item in catalog], ["ollama", "litellm"])

    def test_explicit_model_probe_uses_selected_model_and_one_output_token(self):
        profile = {
            "id": "probe-profile",
            "label": "OpenAI test",
            "base_url": "https://api.openai.com/v1",
            "api_key": "secret-test-key",
            "models": ["gpt-4.1-mini"],
        }
        response = Mock(status_code=200)
        response.json.return_value = {"choices": [{"message": {"content": "O"}}]}
        with patch.object(
            providers, "verifikasi_custom_profile",
            return_value={"verification_status": "valid"},
        ), patch.object(
            providers, "_read_custom_profiles",
            return_value={"profiles": [profile]},
        ), patch.object(
            providers.requests, "post", return_value=response,
        ) as post:
            result = providers.uji_akses_model_custom_profile(
                "probe-profile", "gpt-4.1-mini"
            )
        self.assertTrue(result["ok"])
        self.assertEqual(result["model"], "gpt-4.1-mini")
        self.assertTrue(result["may_be_billable"])
        self.assertEqual(post.call_args.args[0], "https://api.openai.com/v1/chat/completions")
        self.assertEqual(post.call_args.kwargs["json"]["model"], "gpt-4.1-mini")
        self.assertEqual(post.call_args.kwargs["json"]["max_tokens"], 1)

    def test_explicit_anthropic_model_probe_uses_native_messages_endpoint(self):
        profile = {
            "id": "anthropic-probe",
            "label": "Claude test",
            "base_url": "https://api.anthropic.com/v1",
            "api_key": "anthropic-secret",
            "models": ["claude-test-model"],
        }
        response = Mock(status_code=200)
        response.json.return_value = {"content": [{"type": "text", "text": "O"}]}
        with patch.object(
            providers, "verifikasi_custom_profile",
            return_value={"verification_status": "valid"},
        ), patch.object(
            providers, "_read_custom_profiles",
            return_value={"profiles": [profile]},
        ), patch.object(
            providers.requests, "post", return_value=response,
        ) as post:
            result = providers.uji_akses_model_custom_profile(
                "anthropic-probe", "claude-test-model"
            )
        self.assertTrue(result["ok"])
        self.assertEqual(post.call_args.args[0], "https://api.anthropic.com/v1/messages")
        self.assertEqual(post.call_args.kwargs["headers"]["x-api-key"], "anthropic-secret")
        self.assertEqual(post.call_args.kwargs["json"]["max_tokens"], 1)

class ProviderCredentialPermissionTests(SimpleTestCase):
    def test_local_loopback_client_can_delete_provider_profile_without_login(self):
        from django.contrib.auth.models import AnonymousUser
        from django.test import RequestFactory
        from . import views

        request = RequestFactory().post(
            "/api/provider/profiles/",
            data='{"action":"delete","profile_id":"profile-test"}',
            content_type="application/json",
            HTTP_HOST="127.0.0.1",
            REMOTE_ADDR="127.0.0.1",
        )
        request.user = AnonymousUser()
        self.assertTrue(views._can_manage_provider_credentials(request))
        with patch.object(views, "hapus_custom_profile", return_value={"deleted": True, "was_active": False}) as delete:
            with patch.object(views, "daftar_custom_profiles", return_value=[]):
                response = views.api_provider_profiles(request)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(json.loads(response.content.decode("utf-8"))["deleted"])
        delete.assert_called_once_with("profile-test")

    def test_remote_non_staff_user_cannot_delete_provider_profile(self):
        from django.contrib.auth.models import AnonymousUser
        from django.test import RequestFactory
        from . import views

        request = RequestFactory().post(
            "/api/provider/profiles/",
            data='{"action":"delete","profile_id":"profile-test"}',
            content_type="application/json",
            HTTP_HOST="sifo.example.com",
            REMOTE_ADDR="203.0.113.10",
        )
        request.user = Mock(is_authenticated=True, is_staff=False)
        self.assertFalse(views._can_manage_provider_credentials(request))
        response = views.api_provider_profiles(request)
        self.assertEqual(response.status_code, 403)


class ProviderProfileDeletionRegressionTests(SimpleTestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.profile_path = str(Path(self.tempdir.name) / "custom_ai_profiles.json")
        self.path_patch = patch.object(providers, "CUSTOM_PROFILES_PATH", self.profile_path)
        self.path_patch.start()
        self.addCleanup(self.path_patch.stop)
        self.addCleanup(self.tempdir.cleanup)

    def test_delete_inactive_profile_removes_secret_from_persisted_file(self):
        providers._write_custom_profiles({
            "active_id": "",
            "profiles": [{"id": "inactive-123", "api_key": "secret-to-remove"}],
        })
        result = providers.hapus_custom_profile("inactive-123")
        self.assertTrue(result["deleted"])
        self.assertFalse(result["was_active"])
        saved = providers._read_custom_profiles()
        self.assertEqual(saved["profiles"], [])
        self.assertNotIn("secret-to-remove", Path(self.profile_path).read_text(encoding="utf-8"))

    def test_delete_active_profile_persists_removal_and_resets_runtime(self):
        providers._write_custom_profiles({
            "active_id": "active-123",
            "profiles": [{"id": "active-123", "api_key": "active-secret"}],
        })
        with patch.object(providers, "_clear_custom_provider_env") as clear_env:
            with patch.object(providers, "simpan_konfig") as save_config:
                result = providers.hapus_custom_profile("active-123")
        self.assertTrue(result["deleted"])
        self.assertTrue(result["was_active"])
        self.assertEqual(providers._read_custom_profiles()["profiles"], [])
        self.assertEqual(providers._read_custom_profiles()["active_id"], "")
        clear_env.assert_called_once_with()
        save_config.assert_called_once_with("litellm", "lfm3-nothink")

    def test_delete_active_profile_succeeds_when_runtime_cleanup_fails(self):
        providers._write_custom_profiles({
            "active_id": "active-456",
            "profiles": [{"id": "active-456", "api_key": "active-secret"}],
        })
        with patch.object(providers, "_clear_custom_provider_env", side_effect=PermissionError("read only")):
            with patch.object(providers, "simpan_konfig", side_effect=OSError("read only")):
                result = providers.hapus_custom_profile("active-456")
        self.assertTrue(result["deleted"])
        self.assertTrue(result["cleanup_warning"])
        self.assertEqual(providers._read_custom_profiles()["profiles"], [])

    def test_deleted_legacy_profile_is_not_reimported_after_list_refresh(self):
        model = FREE_MODEL
        key = "legacy-key-that-must-stay-deleted"
        base_url = "https://openrouter.ai/api/v1"
        providers._write_custom_profiles({
            "active_id": "",
            "profiles": [{
                "id": "legacy-profile",
                "label": "Legacy OpenRouter",
                "base_url": base_url,
                "api_key": key,
                "model": model,
                "models": [model],
                "source": "legacy_custom_provider",
            }],
        })
        legacy_environment = {
            "SIFO_CUSTOM_API_KEY": key,
            "SIFO_CUSTOM_API_BASE_URL": base_url,
            "SIFO_CUSTOM_API_MODEL": model,
            "SIFO_CUSTOM_API_LABEL": "Legacy OpenRouter",
        }
        with patch.dict(os.environ, legacy_environment, clear=False):
            with patch.object(providers, "konfig_aktif", return_value=("custom_openai", model)):
                with patch.object(providers, "_custom_models", return_value=[model]):
                    # Simulate a read-only .env: deletion must remain deleted in
                    # the JSON manager and must not be re-imported on list refresh.
                    with patch.object(providers, "_clear_custom_provider_env", side_effect=PermissionError("read only")):
                        with patch.object(providers, "simpan_konfig") as save_config:
                            result = providers.hapus_custom_profile("legacy-profile")
                            self.assertTrue(result["deleted"])
                            self.assertTrue(result["cleanup_warning"])
                            refreshed = providers.daftar_custom_profiles()

        self.assertEqual(refreshed, [])
        save_config.assert_called_once_with("litellm", "lfm3-nothink")
        saved = json.loads(Path(self.profile_path).read_text(encoding="utf-8"))
        self.assertEqual(saved["profiles"], [])
        self.assertNotIn(key, json.dumps(saved))
        self.assertTrue(saved["legacy_deleted_fingerprints"])

    def test_delete_rejects_blank_or_missing_profile_id(self):
        with self.assertRaisesRegex(ValueError, "ID profil"):
            providers.hapus_custom_profile("")
        with self.assertRaisesRegex(ValueError, "ID profil"):
            providers.hapus_custom_profile(None)

    def test_delete_missing_profile_returns_clear_error(self):
        providers._write_custom_profiles({"active_id": "", "profiles": []})
        with self.assertRaisesRegex(ValueError, "tidak ditemukan"):
            providers.hapus_custom_profile("missing-profile")


class LocalProviderDetectorAuthenticationTests(SimpleTestCase):
    """Local SIFO provider detection must honor the passwordless loopback policy."""

    def setUp(self):
        self.factory = RequestFactory()

    def test_local_openrouter_auto_detector_does_not_require_django_login(self):
        request = self.factory.post(
            "/api/provider/auto-configure/",
            data=json.dumps({"api_key": "sk-or-v1-test-key", "provider": "openrouter"}),
            content_type="application/json",
            HTTP_HOST="localhost",
        )
        request.META["REMOTE_ADDR"] = "127.0.0.1"
        request.user = AnonymousUser()
        expected = {"profile_id": "profile-test", "provider": "openrouter"}
        with patch.object(views, "auto_configure_custom_provider", return_value=expected):
            response = views.api_provider_auto_configure(request)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.content)["profile_id"], "profile-test")

    def test_remote_openrouter_auto_detector_still_requires_login(self):
        request = self.factory.post(
            "/api/provider/auto-configure/",
            data=json.dumps({"api_key": "sk-or-v1-test-key", "provider": "openrouter"}),
            content_type="application/json",
            HTTP_HOST="sifo.example.test",
        )
        request.META["REMOTE_ADDR"] = "192.0.2.10"
        request.user = AnonymousUser()
        response = views.api_provider_auto_configure(request)
        self.assertEqual(response.status_code, 401)
        self.assertIn("Login diperlukan", json.loads(response.content)["error"])

