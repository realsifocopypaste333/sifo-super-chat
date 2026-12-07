# -*- coding: utf-8 -*-
"""Tests for isolated, verifiable Custom AI API-key profiles."""
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.test import SimpleTestCase

from . import providers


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

    def test_profiles_can_be_added_listed_and_deleted_without_exposing_keys(self):
        models = [
            "meta-llama/llama-3.3-70b-instruct:free",
            "qwen/qwen3-4b:free",
        ]
        key = "sk-test-secret-not-for-output"
        with patch.object(providers, "discover_custom_provider_models", return_value=models) as discover:
            created = providers.tambah_custom_profile(
                "OpenRouter Personal", "https://openrouter.ai/api/v1",
                key, models[0], models,
            )
        discover.assert_called_once_with("https://openrouter.ai/api/v1", key)
        profiles = providers.daftar_custom_profiles()
        self.assertEqual(len(profiles), 1)
        self.assertEqual(profiles[0]["id"], created["id"])
        self.assertEqual(profiles[0]["model_total"], 2)
        self.assertEqual(profiles[0]["provider_id"], "openrouter")
        self.assertEqual(profiles[0]["provider_label"], "OpenRouter")
        self.assertEqual(profiles[0]["verification_status"], "valid")
        self.assertTrue(profiles[0]["key_ada"])
        self.assertNotIn("api_key", profiles[0])
        self.assertNotIn(key, repr(profiles))
        deleted = providers.hapus_custom_profile(created["id"])
        self.assertTrue(deleted["deleted"])
        self.assertEqual(providers.daftar_custom_profiles(), [])

    def test_saved_custom_profile_is_not_marked_active_when_local_ai_is_selected(self):
        profile = {
            "id": "saved-profile",
            "label": "Saved OpenRouter",
            "base_url": "https://openrouter.ai/api/v1",
            "api_key": "sk-saved-profile",
            "model": "openrouter/model",
            "models": ["openrouter/model"],
            "provider_id": "openrouter",
            "verification_status": "valid",
        }
        providers._write_custom_profiles({
            "active_id": "saved-profile",
            "profiles": [profile],
        })
        with patch.dict("os.environ", {}, clear=True), patch.object(
            providers, "konfig_aktif", return_value=("ollama", "local-model")
        ):
            profiles = providers.daftar_custom_profiles()
        self.assertEqual(len(profiles), 1)
        self.assertFalse(profiles[0]["active"])

    def test_existing_custom_provider_key_is_imported_automatically(self):
        env = {
            "SIFO_CUSTOM_API_LABEL": "Existing OpenRouter",
            "SIFO_CUSTOM_API_BASE_URL": "https://openrouter.ai/api/v1",
            "SIFO_CUSTOM_API_MODEL": "meta-llama/llama-3.3-70b-instruct:free",
            "SIFO_CUSTOM_API_MODELS": '["meta-llama/llama-3.3-70b-instruct:free"]',
            "SIFO_CUSTOM_API_KEY": "sk-existing-secret",
        }
        with patch.dict("os.environ", env), patch.object(
            providers, "konfig_aktif",
            return_value=("custom_openai", "meta-llama/llama-3.3-70b-instruct:free"),
        ):
            profiles = providers.daftar_custom_profiles()
        self.assertEqual(len(profiles), 1)
        self.assertEqual(profiles[0]["label"], "Existing OpenRouter")
        self.assertTrue(profiles[0]["active"])
        self.assertEqual(profiles[0]["source"], "legacy_custom_provider")
        self.assertEqual(profiles[0]["provider_id"], "openrouter")
        self.assertEqual(profiles[0]["verification_status"], "unchecked")
        self.assertTrue(profiles[0]["key_ada"])
        self.assertNotIn("api_key", profiles[0])
        self.assertNotIn("sk-existing-secret", repr(profiles))

    def test_stale_legacy_env_does_not_override_an_existing_active_profile(self):
        chosen = {
            "id": "chosen-profile",
            "label": "Chosen Requesty profile",
            "base_url": "https://router.requesty.ai/v1",
            "api_key": "sk-chosen-key",
            "model": "requesty/model",
            "models": ["requesty/model"],
            "provider_id": "requesty",
            "verification_status": "valid",
        }
        providers._write_custom_profiles({
            "active_id": "chosen-profile",
            "profiles": [chosen],
        })
        stale_env = {
            "SIFO_CUSTOM_API_LABEL": "Old OpenRouter profile",
            "SIFO_CUSTOM_API_BASE_URL": "https://openrouter.ai/api/v1",
            "SIFO_CUSTOM_API_MODEL": "openrouter/old-model",
            "SIFO_CUSTOM_API_MODELS": '["openrouter/old-model"]',
            "SIFO_CUSTOM_API_KEY": "sk-old-openrouter-key",
        }
        with patch.dict("os.environ", stale_env), patch.object(
            providers, "konfig_aktif", return_value=("custom_openai", "openrouter/old-model")
        ):
            profiles = providers.daftar_custom_profiles()

        active = [item for item in profiles if item["active"]]
        self.assertEqual(len(active), 1)
        self.assertEqual(active[0]["id"], "chosen-profile")
        self.assertEqual(
            {item["id"] for item in profiles},
            {"chosen-profile", next(item["id"] for item in profiles if item["label"] == "Old OpenRouter profile")},
        )

    def test_invalid_profile_credentials_are_rejected_before_network_access(self):
        with patch.object(providers, "discover_custom_provider_models") as discover:
            with self.assertRaises(ValueError):
                providers.tambah_custom_profile(
                    "No key", "https://openrouter.ai/api/v1", "",
                    "model-id", ["model-id"],
                )
        discover.assert_not_called()

    def test_two_keys_for_same_endpoint_are_kept_as_separate_profiles(self):
        model = "meta-llama/llama-3.3-70b-instruct:free"
        with patch.object(providers, "discover_custom_provider_models", return_value=[model]):
            first = providers.tambah_custom_profile(
                "Personal", "https://openrouter.ai/api/v1", "sk-first-key", model
            )
            second = providers.tambah_custom_profile(
                "Work", "https://openrouter.ai/api/v1", "sk-second-key", model
            )
        profiles = providers.daftar_custom_profiles()
        self.assertEqual(len(profiles), 2)
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual({item["label"] for item in profiles}, {"Personal", "Work"})
        self.assertNotIn("sk-first-key", repr(profiles))
        self.assertNotIn("sk-second-key", repr(profiles))

    def test_saved_profile_verification_uses_its_own_key_and_base_url(self):
        model = "meta-llama/llama-3.3-70b-instruct:free"
        url = "https://openrouter.ai/api/v1"
        with patch.object(providers, "discover_custom_provider_models", return_value=[model]):
            profile = providers.tambah_custom_profile("My key", url, "sk-correct-key", model)

        def check_exact_pair(base_url, api_key):
            self.assertEqual(base_url, url)
            self.assertEqual(api_key, "sk-correct-key")
            return [model]

        with patch.object(providers, "discover_custom_provider_models", side_effect=check_exact_pair) as check:
            result = providers.verifikasi_custom_profile(profile["id"])
        check.assert_called_once_with(url, "sk-correct-key")
        self.assertTrue(result["valid"])
        self.assertEqual(result["verification_status"], "valid")
        self.assertNotIn("api_key", result)
        self.assertNotIn("sk-correct-key", repr(result))

    def test_provider_catalog_keeps_local_services_and_each_api_profile_separate(self):
        profiles = [
            {
                "id": "profile-openrouter", "label": "Personal",
                "provider_id": "openrouter", "provider_label": "OpenRouter",
                "base_url": "https://openrouter.ai/api/v1",
                "model": "openrouter/model-a", "models": ["openrouter/model-a"],
                "key_ada": True, "verification_status": "valid",
            },
            {
                "id": "profile-requesty", "label": "Work",
                "provider_id": "requesty", "provider_label": "Requesty",
                "base_url": "https://router.requesty.ai/v1",
                "model": "requesty/model-b", "models": ["requesty/model-b"],
                "key_ada": True, "verification_status": "unchecked",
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
        self.assertEqual(
            [item["group"] for item in custom],
            ["OpenRouter · Personal", "Requesty · Work"],
        )
        self.assertEqual(
            [item["models"] for item in custom],
            [["openrouter/model-a"], ["requesty/model-b"]],
        )
        self.assertNotIn("api_key", repr(catalog))

    def test_active_custom_openai_routes_to_the_exact_saved_profile_credentials(self):
        model = "openrouter/test-model"
        profile = {
            "id": "active-profile",
            "label": "OpenRouter Personal",
            "base_url": "https://openrouter.ai/api/v1",
            "api_key": "sk-profile-key",
            "model": model,
            "models": [model],
            "verification_status": "valid",
        }
        data = {"active_id": "active-profile", "profiles": [profile]}
        with patch.object(providers, "_read_custom_profiles", return_value=data), \
             patch.object(providers, "_import_legacy_custom_profile", return_value=(data, False)), \
             patch.object(providers, "_chat_openai_endpoint", return_value={"content": "ok", "tool_calls": []}) as send:
            result = providers._chat_openai(
                "custom_openai", model, [{"role": "user", "content": "hello"}], []
            )
        self.assertEqual(result["content"], "ok")
        send.assert_called_once()
        self.assertEqual(
            send.call_args.args[:3],
            ("https://openrouter.ai/api/v1", "sk-profile-key", model),
        )

    def test_first_chat_automatically_verifies_an_unchecked_saved_key(self):
        model = "requesty/test-model"
        profile = {
            "id": "unchecked-profile",
            "label": "Requesty Personal",
            "base_url": "https://router.requesty.ai/v1",
            "api_key": "sk-requesty-key",
            "model": model,
            "models": [model],
            "verification_status": "unchecked",
        }
        data = {"active_id": "unchecked-profile", "profiles": [profile]}
        with patch.object(providers, "_read_custom_profiles", return_value=data), \
             patch.object(providers, "_import_legacy_custom_profile", return_value=(data, False)), \
             patch.object(providers, "discover_custom_provider_models", return_value=[model]) as discover, \
             patch.object(providers, "_write_custom_profiles"), \
             patch.object(providers, "_chat_openai_endpoint", return_value={"content": "ok", "tool_calls": []}) as send:
            providers._chat_openai(
                "custom_openai", model, [{"role": "user", "content": "hello"}], []
            )
        discover.assert_called_once_with("https://router.requesty.ai/v1", "sk-requesty-key")
        send.assert_called_once_with(
            "https://router.requesty.ai/v1", "sk-requesty-key", model,
            [{"role": "user", "content": "hello"}], [],
        )
        self.assertEqual(profile["verification_status"], "valid")

    def test_direct_profile_chat_route_verifies_saved_key_before_sending(self):
        model = "openrouter/selected-model"
        profile = {
            "id": "direct-profile",
            "label": "Direct OpenRouter",
            "base_url": "https://openrouter.ai/api/v1",
            "api_key": "sk-direct-profile-key",
            "model": model,
            "models": [model],
            "verification_status": "unchecked",
        }
        data = {"active_id": "", "profiles": [profile]}
        messages = [{"role": "user", "content": "hello"}]
        with patch.object(providers, "_read_custom_profiles", return_value=data), \
             patch.object(providers, "discover_custom_provider_models", return_value=[model]) as discover, \
             patch.object(providers, "_write_custom_profiles"), \
             patch.object(providers, "_chat_openai_endpoint", return_value={"content": "ok", "tool_calls": []}) as send:
            result = providers._chat_custom_profile("direct-profile", model, messages, [])
        discover.assert_called_once_with("https://openrouter.ai/api/v1", "sk-direct-profile-key")
        send.assert_called_once_with(
            "https://openrouter.ai/api/v1", "sk-direct-profile-key", model, messages, []
        )
        self.assertEqual(profile["verification_status"], "valid")
        self.assertEqual(result["content"], "ok")

    def test_activation_rejects_a_model_missing_from_the_live_catalog(self):
        model_saved = "old-model"
        model_live = "new-model"
        with patch.object(providers, "discover_custom_provider_models", return_value=[model_saved]):
            profile = providers.tambah_custom_profile(
                "Changing catalog", "https://openrouter.ai/api/v1", "sk-profile-key", model_saved
            )
        with patch.object(providers, "discover_custom_provider_models", return_value=[model_live]):
            with self.assertRaisesRegex(RuntimeError, "tidak ada pada katalog"):
                providers.aktifkan_custom_profile(profile["id"], model=model_saved)
        stored = providers._read_custom_profiles()
        self.assertNotEqual(stored.get("active_id"), profile["id"])
        self.assertEqual(stored["profiles"][0]["verification_status"], "model_missing")

