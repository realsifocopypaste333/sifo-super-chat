# -*- coding: utf-8 -*-
"""Tests for provider-aware Free/Paid model eligibility and saved API profiles."""
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from . import providers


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


class CustomAIProfileManagerTests(SimpleTestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.path_patch = patch.object(
            providers, "CUSTOM_PROFILES_PATH",
            str(Path(self.tempdir.name) / "custom_ai_profiles.json"),
        )
        self.path_patch.start()

    def tearDown(self):
        self.path_patch.stop()
        self.tempdir.cleanup()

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
        self.assertIn("free_model_daily_requests", str(free_key.json.return_value))
        self.assertEqual(
            get.call_args.args[0],
            "https://openrouter.ai/api/v1/key",
        )
        self.assertEqual(
            get.call_args.kwargs["headers"]["Authorization"],
            "Bearer sk-or-v1-free-key",
        )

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
        self.assertEqual(tier, "unresolved")
        self.assertIn("manual_confirmation_required", reason)
        self.assertEqual(providers._models_allowed_for_tier("google", catalog, tier), [])

    def test_gemini_auto_does_not_guess_project_billing_tier(self):
        tier, reason = providers._resolve_profile_account_tier("google", "auto", "AIza-example")
        self.assertEqual(tier, "unresolved")
        self.assertIn("manual_confirmation_required", reason)
        self.assertEqual(
            providers._models_allowed_for_tier(
                "google", [catalog_item("gemini-3.8-flash", "free")], tier
            ),
            [],
        )

    def test_google_free_profile_is_saved_disabled_until_billing_tier_is_selected(self):
        model = "gemini-3.8-flash"
        catalog = [catalog_item(model, "free")]
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
            created = providers.tambah_custom_profile(
                "Gemini Project", "https://generativelanguage.googleapis.com/v1beta/openai",
                "AIza-test-project-key", model, account_tier="auto",
            )
        profile = providers._read_custom_profiles()["profiles"][0]
        self.assertEqual(created["verification_status"], "tier_unresolved")
        self.assertEqual(profile["resolved_tier"], "unresolved")
        self.assertEqual(profile["models"], [])
        self.assertEqual(profile["allowed_model_catalog"], [])
        self.assertEqual(profile["model"], model)

        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog), \
             patch.object(providers, "_probe_gemini_model_access", return_value=True) as probe:
            checked = providers.set_custom_profile_tier(created["id"], "free")
        probe.assert_called_once_with("AIza-test-project-key", model)
        self.assertTrue(checked["valid"])
        self.assertEqual(checked["resolved_tier"], "free")
        self.assertEqual(checked["models"], [model])

    def test_google_403_blocks_profile_catalog_even_when_listmodels_shows_the_model(self):
        model = "gemini-3.8-flash"
        catalog = [catalog_item(model, "free")]
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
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

    def test_gemini_probe_treats_rate_limit_as_uncertain_not_invalid_key(self):
        response = Mock(status_code=429)
        response.json.return_value = {"error": {"message": "quota exceeded"}}
        with patch.object(providers.requests, "post", return_value=response):
            with self.assertRaises(providers.ModelAccessUncertain):
                providers._probe_gemini_model_access("AIza-example", "gemini-3.8-flash")

    def test_gemini_native_listmodels_classifies_only_officially_known_tier_models(self):
        response = Mock(status_code=200)
        response.json.return_value = {
            "models": [
                {"name": "models/gemini-3.8-flash", "displayName": "Gemini 3.8 Flash",
                 "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-3.1-pro-preview", "displayName": "Gemini 3.1 Pro Preview",
                 "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-future-preview", "displayName": "Future Preview",
                 "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-embedding", "supportedGenerationMethods": ["embedContent"]},
            ]
        }
        with patch.object(providers.requests, "get", return_value=response) as get:
            catalog = providers._gemini_model_catalog("AIza-test-key")
        get.assert_called_once()
        self.assertEqual(
            [(x["id"], x["tier_class"]) for x in catalog],
            [
                ("gemini-3.8-flash", "free"),
                ("gemini-3.1-pro-preview", "paid"),
                ("gemini-future-preview", "unknown"),
            ],
        )

    def test_requesty_free_allowlist_matches_current_official_four_model_list(self):
        expected = {
            "nvidia/nemotron-3.5-lightning-30b-a3b",
            "nvidia/nemotron-3-ultra-550b-a55b",
            "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning",
            "google/gemma-4-31b-it",
        }
        self.assertEqual(providers._REQUESTY_FREE_MODEL_IDS, expected)
        catalog = [
            catalog_item(model, "free" if model in expected else "paid")
            for model in expected | {"anthropic/claude-opus-4.7"}
        ]
        free_ids = {x["id"] for x in providers._models_allowed_for_tier("requesty", catalog, "free")}
        self.assertEqual(free_ids, expected)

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
        self.assertEqual(tier, "unresolved")
        self.assertIn("manual_confirmation_required", reason)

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
# -*- coding: utf-8 -*-
"""Tests for provider-aware Free/Paid model eligibility and saved API profiles."""
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from . import providers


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


class CustomAIProfileManagerTests(SimpleTestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.path_patch = patch.object(
            providers, "CUSTOM_PROFILES_PATH",
            str(Path(self.tempdir.name) / "custom_ai_profiles.json"),
        )
        self.path_patch.start()

    def tearDown(self):
        self.path_patch.stop()
        self.tempdir.cleanup()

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
        self.assertIn("free_model_daily_requests", str(free_key.json.return_value))
        self.assertEqual(
            get.call_args.args[0],
            "https://openrouter.ai/api/v1/key",
        )
        self.assertEqual(
            get.call_args.kwargs["headers"]["Authorization"],
            "Bearer sk-or-v1-free-key",
        )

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
        self.assertEqual(tier, "unresolved")
        self.assertIn("manual_confirmation_required", reason)
        self.assertEqual(providers._models_allowed_for_tier("google", catalog, tier), [])

    def test_gemini_auto_does_not_guess_project_billing_tier(self):
        tier, reason = providers._resolve_profile_account_tier("google", "auto", "AIza-example")
        self.assertEqual(tier, "unresolved")
        self.assertIn("manual_confirmation_required", reason)
        self.assertEqual(
            providers._models_allowed_for_tier(
                "google", [catalog_item("gemini-3.8-flash", "free")], tier
            ),
            [],
        )

    def test_google_free_profile_is_saved_disabled_until_billing_tier_is_selected(self):
        model = "gemini-3.8-flash"
        catalog = [catalog_item(model, "free")]
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
            created = providers.tambah_custom_profile(
                "Gemini Project", "https://generativelanguage.googleapis.com/v1beta/openai",
                "AIza-test-project-key", model, account_tier="auto",
            )
        profile = providers._read_custom_profiles()["profiles"][0]
        self.assertEqual(created["verification_status"], "tier_unresolved")
        self.assertEqual(profile["resolved_tier"], "unresolved")
        self.assertEqual(profile["models"], [])
        self.assertEqual(profile["allowed_model_catalog"], [])
        self.assertEqual(profile["model"], model)

        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog), \
             patch.object(providers, "_probe_gemini_model_access", return_value=True) as probe:
            checked = providers.set_custom_profile_tier(created["id"], "free")
        probe.assert_called_once_with("AIza-test-project-key", model)
        self.assertTrue(checked["valid"])
        self.assertEqual(checked["resolved_tier"], "free")
        self.assertEqual(checked["models"], [model])

    def test_google_403_blocks_profile_catalog_even_when_listmodels_shows_the_model(self):
        model = "gemini-3.8-flash"
        catalog = [catalog_item(model, "free")]
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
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

    def test_gemini_probe_treats_rate_limit_as_uncertain_not_invalid_key(self):
        response = Mock(status_code=429)
        response.json.return_value = {"error": {"message": "quota exceeded"}}
        with patch.object(providers.requests, "post", return_value=response):
            with self.assertRaises(providers.ModelAccessUncertain):
                providers._probe_gemini_model_access("AIza-example", "gemini-3.8-flash")

    def test_gemini_native_listmodels_classifies_only_officially_known_tier_models(self):
        response = Mock(status_code=200)
        response.json.return_value = {
            "models": [
                {"name": "models/gemini-3.8-flash", "displayName": "Gemini 3.8 Flash",
                 "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-3.1-pro-preview", "displayName": "Gemini 3.1 Pro Preview",
                 "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-future-preview", "displayName": "Future Preview",
                 "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-embedding", "supportedGenerationMethods": ["embedContent"]},
            ]
        }
        with patch.object(providers.requests, "get", return_value=response) as get:
            catalog = providers._gemini_model_catalog("AIza-test-key")
        get.assert_called_once()
        self.assertEqual(
            [(x["id"], x["tier_class"]) for x in catalog],
            [
                ("gemini-3.8-flash", "free"),
                ("gemini-3.1-pro-preview", "paid"),
                ("gemini-future-preview", "unknown"),
            ],
        )

    def test_requesty_free_allowlist_matches_current_official_four_model_list(self):
        expected = {
            "nvidia/nemotron-3.5-lightning-30b-a3b",
            "nvidia/nemotron-3-ultra-550b-a55b",
            "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning",
            "google/gemma-4-31b-it",
        }
        self.assertEqual(providers._REQUESTY_FREE_MODEL_IDS, expected)
        catalog = [
            catalog_item(model, "free" if model in expected else "paid")
            for model in expected | {"anthropic/claude-opus-4.7"}
        ]
        free_ids = {x["id"] for x in providers._models_allowed_for_tier("requesty", catalog, "free")}
        self.assertEqual(free_ids, expected)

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
        self.assertEqual(tier, "unresolved")
        self.assertIn("manual_confirmation_required", reason)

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
        with patch.object(providers, "discover_profile_model_catalog", return_value=[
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
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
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
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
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
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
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
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
            profile = providers.tambah_custom_profile(
                "My key", url, "sk-correct-key", FREE_MODEL, account_tier="free"
            )

        def check_exact_pair(provider_id, base_url, api_key):
            self.assertEqual(provider_id, "openrouter")
            self.assertEqual(base_url, url)
            self.assertEqual(api_key, "sk-correct-key")
            return catalog

        with patch.object(providers, "discover_profile_model_catalog", side_effect=check_exact_pair) as check:
            result = providers.verifikasi_custom_profile(profile["id"])
        check.assert_called_once_with("openrouter", url, "sk-correct-key")
        self.assertTrue(result["valid"])
        self.assertEqual(result["verification_status"], "valid")
        self.assertEqual(result["resolved_tier"], "free")
        self.assertNotIn("api_key", result)
        self.assertNotIn("sk-correct-key", repr(result))

    def test_changing_profile_to_free_flags_a_saved_paid_model_as_tier_mismatch(self):
        catalog = [catalog_item(PAID_MODEL, "paid", "0.000003", "0.000015")]
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
            profile = providers.tambah_custom_profile(
                "Paid model", "https://openrouter.ai/api/v1", "sk-profile-key",
                PAID_MODEL, account_tier="paid",
            )
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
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

            providers._chat_openai("custom_openai", REQUESTY_FREE_MODEL, messages, [])
        discover.assert_called_once_with("requesty", "https://router.requesty.ai/v1", "sk-requesty-key")
        send.assert_called_once_with(
            "https://router.requesty.ai/v1", "sk-requesty-key", REQUESTY_FREE_MODEL, messages, []
        )
        self.assertEqual(profile["verification_status"], "valid")
        self.assertEqual(profile["resolved_tier"], "free")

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
# -*- coding: utf-8 -*-
"""Tests for provider-aware Free/Paid model eligibility and saved API profiles."""
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from . import providers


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


class CustomAIProfileManagerTests(SimpleTestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.path_patch = patch.object(
            providers, "CUSTOM_PROFILES_PATH",
            str(Path(self.tempdir.name) / "custom_ai_profiles.json"),
        )
        self.path_patch.start()

    def tearDown(self):
        self.path_patch.stop()
        self.tempdir.cleanup()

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
        self.assertIn("free_model_daily_requests", str(free_key.json.return_value))
        self.assertEqual(
            get.call_args.args[0],
            "https://openrouter.ai/api/v1/key",
        )
        self.assertEqual(
            get.call_args.kwargs["headers"]["Authorization"],
            "Bearer sk-or-v1-free-key",
        )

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
        self.assertEqual(tier, "unresolved")
        self.assertIn("manual_confirmation_required", reason)
        self.assertEqual(providers._models_allowed_for_tier("google", catalog, tier), [])

    def test_gemini_auto_does_not_guess_project_billing_tier(self):
        tier, reason = providers._resolve_profile_account_tier("google", "auto", "AIza-example")
        self.assertEqual(tier, "unresolved")
        self.assertIn("manual_confirmation_required", reason)
        self.assertEqual(
            providers._models_allowed_for_tier(
                "google", [catalog_item("gemini-3.8-flash", "free")], tier
            ),
            [],
        )

    def test_google_free_profile_is_saved_disabled_until_billing_tier_is_selected(self):
        model = "gemini-3.8-flash"
        catalog = [catalog_item(model, "free")]
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
            created = providers.tambah_custom_profile(
                "Gemini Project", "https://generativelanguage.googleapis.com/v1beta/openai",
                "AIza-test-project-key", model, account_tier="auto",
            )
        profile = providers._read_custom_profiles()["profiles"][0]
        self.assertEqual(created["verification_status"], "tier_unresolved")
        self.assertEqual(profile["resolved_tier"], "unresolved")
        self.assertEqual(profile["models"], [])
        self.assertEqual(profile["allowed_model_catalog"], [])
        self.assertEqual(profile["model"], model)

        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog), \
             patch.object(providers, "_probe_gemini_model_access", return_value=True) as probe:
            checked = providers.set_custom_profile_tier(created["id"], "free")
        probe.assert_called_once_with("AIza-test-project-key", model)
        self.assertTrue(checked["valid"])
        self.assertEqual(checked["resolved_tier"], "free")
        self.assertEqual(checked["models"], [model])

    def test_google_403_blocks_profile_catalog_even_when_listmodels_shows_the_model(self):
        model = "gemini-3.8-flash"
        catalog = [catalog_item(model, "free")]
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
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

    def test_gemini_probe_treats_rate_limit_as_uncertain_not_invalid_key(self):
        response = Mock(status_code=429)
        response.json.return_value = {"error": {"message": "quota exceeded"}}
        with patch.object(providers.requests, "post", return_value=response):
            with self.assertRaises(providers.ModelAccessUncertain):
                providers._probe_gemini_model_access("AIza-example", "gemini-3.8-flash")

    def test_gemini_native_listmodels_classifies_only_officially_known_tier_models(self):
        response = Mock(status_code=200)
        response.json.return_value = {
            "models": [
                {"name": "models/gemini-3.8-flash", "displayName": "Gemini 3.8 Flash",
                 "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-3.1-pro-preview", "displayName": "Gemini 3.1 Pro Preview",
                 "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-future-preview", "displayName": "Future Preview",
                 "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-embedding", "supportedGenerationMethods": ["embedContent"]},
            ]
        }
        with patch.object(providers.requests, "get", return_value=response) as get:
            catalog = providers._gemini_model_catalog("AIza-test-key")
        get.assert_called_once()
        self.assertEqual(
            [(x["id"], x["tier_class"]) for x in catalog],
            [
                ("gemini-3.8-flash", "free"),
                ("gemini-3.1-pro-preview", "paid"),
                ("gemini-future-preview", "unknown"),
            ],
        )

    def test_requesty_free_allowlist_matches_current_official_four_model_list(self):
        expected = {
            "nvidia/nemotron-3.5-lightning-30b-a3b",
            "nvidia/nemotron-3-ultra-550b-a55b",
            "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning",
            "google/gemma-4-31b-it",
        }
        self.assertEqual(providers._REQUESTY_FREE_MODEL_IDS, expected)
        catalog = [
            catalog_item(model, "free" if model in expected else "paid")
            for model in expected | {"anthropic/claude-opus-4.7"}
        ]
        free_ids = {x["id"] for x in providers._models_allowed_for_tier("requesty", catalog, "free")}
        self.assertEqual(free_ids, expected)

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
        self.assertEqual(tier, "unresolved")
        self.assertIn("manual_confirmation_required", reason)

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
        with patch.object(providers, "discover_profile_model_catalog", return_value=[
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
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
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
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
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
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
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
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
            profile = providers.tambah_custom_profile(
                "My key", url, "sk-correct-key", FREE_MODEL, account_tier="free"
            )

        def check_exact_pair(provider_id, base_url, api_key):
            self.assertEqual(provider_id, "openrouter")
            self.assertEqual(base_url, url)
            self.assertEqual(api_key, "sk-correct-key")
            return catalog

        with patch.object(providers, "discover_profile_model_catalog", side_effect=check_exact_pair) as check:
            result = providers.verifikasi_custom_profile(profile["id"])
        check.assert_called_once_with("openrouter", url, "sk-correct-key")
        self.assertTrue(result["valid"])
        self.assertEqual(result["verification_status"], "valid")
        self.assertEqual(result["resolved_tier"], "free")
        self.assertNotIn("api_key", result)
        self.assertNotIn("sk-correct-key", repr(result))

    def test_changing_profile_to_free_flags_a_saved_paid_model_as_tier_mismatch(self):
        catalog = [catalog_item(PAID_MODEL, "paid", "0.000003", "0.000015")]
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
            profile = providers.tambah_custom_profile(
                "Paid model", "https://openrouter.ai/api/v1", "sk-profile-key",
                PAID_MODEL, account_tier="paid",
            )
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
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
# -*- coding: utf-8 -*-
"""Tests for provider-aware Free/Paid model eligibility and saved API profiles."""
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from . import providers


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


class CustomAIProfileManagerTests(SimpleTestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.path_patch = patch.object(
            providers, "CUSTOM_PROFILES_PATH",
            str(Path(self.tempdir.name) / "custom_ai_profiles.json"),
        )
        self.path_patch.start()

    def tearDown(self):
        self.path_patch.stop()
        self.tempdir.cleanup()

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
        self.assertIn("free_model_daily_requests", str(free_key.json.return_value))
        self.assertEqual(
            get.call_args.args[0],
            "https://openrouter.ai/api/v1/key",
        )
        self.assertEqual(
            get.call_args.kwargs["headers"]["Authorization"],
            "Bearer sk-or-v1-free-key",
        )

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
        self.assertEqual(tier, "unresolved")
        self.assertIn("manual_confirmation_required", reason)
        self.assertEqual(providers._models_allowed_for_tier("google", catalog, tier), [])

    def test_gemini_auto_does_not_guess_project_billing_tier(self):
        tier, reason = providers._resolve_profile_account_tier("google", "auto", "AIza-example")
        self.assertEqual(tier, "unresolved")
        self.assertIn("manual_confirmation_required", reason)
        self.assertEqual(
            providers._models_allowed_for_tier(
                "google", [catalog_item("gemini-3.8-flash", "free")], tier
            ),
            [],
        )

    def test_google_free_profile_is_saved_disabled_until_billing_tier_is_selected(self):
        model = "gemini-3.8-flash"
        catalog = [catalog_item(model, "free")]
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
            created = providers.tambah_custom_profile(
                "Gemini Project", "https://generativelanguage.googleapis.com/v1beta/openai",
                "AIza-test-project-key", model, account_tier="auto",
            )
        profile = providers._read_custom_profiles()["profiles"][0]
        self.assertEqual(created["verification_status"], "tier_unresolved")
        self.assertEqual(profile["resolved_tier"], "unresolved")
        self.assertEqual(profile["models"], [])
        self.assertEqual(profile["allowed_model_catalog"], [])
        self.assertEqual(profile["model"], model)

        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog), \
             patch.object(providers, "_probe_gemini_model_access", return_value=True) as probe:
            checked = providers.set_custom_profile_tier(created["id"], "free")
        probe.assert_called_once_with("AIza-test-project-key", model)
        self.assertTrue(checked["valid"])
        self.assertEqual(checked["resolved_tier"], "free")
        self.assertEqual(checked["models"], [model])

    def test_google_403_blocks_profile_catalog_even_when_listmodels_shows_the_model(self):
        model = "gemini-3.8-flash"
        catalog = [catalog_item(model, "free")]
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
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

    def test_gemini_probe_treats_rate_limit_as_uncertain_not_invalid_key(self):
        response = Mock(status_code=429)
        response.json.return_value = {"error": {"message": "quota exceeded"}}
        with patch.object(providers.requests, "post", return_value=response):
            with self.assertRaises(providers.ModelAccessUncertain):
                providers._probe_gemini_model_access("AIza-example", "gemini-3.8-flash")

    def test_gemini_native_listmodels_classifies_only_officially_known_tier_models(self):
        response = Mock(status_code=200)
        response.json.return_value = {
            "models": [
                {"name": "models/gemini-3.8-flash", "displayName": "Gemini 3.8 Flash",
                 "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-3.1-pro-preview", "displayName": "Gemini 3.1 Pro Preview",
                 "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-future-preview", "displayName": "Future Preview",
                 "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-embedding", "supportedGenerationMethods": ["embedContent"]},
            ]
        }
        with patch.object(providers.requests, "get", return_value=response) as get:
            catalog = providers._gemini_model_catalog("AIza-test-key")
        get.assert_called_once()
        self.assertEqual(
            [(x["id"], x["tier_class"]) for x in catalog],
            [
                ("gemini-3.8-flash", "free"),
                ("gemini-3.1-pro-preview", "paid"),
                ("gemini-future-preview", "unknown"),
            ],
        )

    def test_requesty_free_allowlist_matches_current_official_four_model_list(self):
        expected = {
            "nvidia/nemotron-3.5-lightning-30b-a3b",
            "nvidia/nemotron-3-ultra-550b-a55b",
            "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning",
            "google/gemma-4-31b-it",
        }
        self.assertEqual(providers._REQUESTY_FREE_MODEL_IDS, expected)
        catalog = [
            catalog_item(model, "free" if model in expected else "paid")
            for model in expected | {"anthropic/claude-opus-4.7"}
        ]
        free_ids = {x["id"] for x in providers._models_allowed_for_tier("requesty", catalog, "free")}
        self.assertEqual(free_ids, expected)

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
        self.assertEqual(tier, "unresolved")
        self.assertIn("manual_confirmation_required", reason)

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
        with patch.object(providers, "discover_profile_model_catalog", return_value=[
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
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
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
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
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
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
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
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
            profile = providers.tambah_custom_profile(
                "My key", url, "sk-correct-key", FREE_MODEL, account_tier="free"
            )

        def check_exact_pair(provider_id, base_url, api_key):
            self.assertEqual(provider_id, "openrouter")
            self.assertEqual(base_url, url)
            self.assertEqual(api_key, "sk-correct-key")
            return catalog

        with patch.object(providers, "discover_profile_model_catalog", side_effect=check_exact_pair) as check:
            result = providers.verifikasi_custom_profile(profile["id"])
        check.assert_called_once_with("openrouter", url, "sk-correct-key")
        self.assertTrue(result["valid"])
        self.assertEqual(result["verification_status"], "valid")
        self.assertEqual(result["resolved_tier"], "free")
        self.assertNotIn("api_key", result)
        self.assertNotIn("sk-correct-key", repr(result))

    def test_changing_profile_to_free_flags_a_saved_paid_model_as_tier_mismatch(self):
        catalog = [catalog_item(PAID_MODEL, "paid", "0.000003", "0.000015")]
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
            profile = providers.tambah_custom_profile(
                "Paid model", "https://openrouter.ai/api/v1", "sk-profile-key",
                PAID_MODEL, account_tier="paid",
            )
        with patch.object(providers, "discover_profile_model_catalog", return_value=catalog):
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

            providers._chat_openai("custom_openai", REQUESTY_FREE_MODEL, messages, [])
        discover.assert_called_once_with("requesty", "https://router.requesty.ai/v1", "sk-requesty-key")
        send.assert_called_once_with(
            "https://router.requesty.ai/v1", "sk-requesty-key", REQUESTY_FREE_MODEL, messages, []
        )
        self.assertEqual(profile["verification_status"], "valid")
        self.assertEqual(profile["resolved_tier"], "free")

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

