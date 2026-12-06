# -*- coding: utf-8 -*-
"""Tests for the multi-profile Custom AI credential manager."""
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
        created = providers.tambah_custom_profile(
            "OpenRouter Personal", "https://openrouter.ai/api/v1",
            "sk-test-secret-not-for-output", "meta-llama/llama-3.3-70b-instruct:free",
            ["meta-llama/llama-3.3-70b-instruct:free", "qwen/qwen3-4b:free"],
        )
        profiles = providers.daftar_custom_profiles()
        self.assertEqual(len(profiles), 1)
        self.assertEqual(profiles[0]["id"], created["id"])
        self.assertEqual(profiles[0]["model_total"], 2)
        self.assertTrue(profiles[0]["key_ada"])
        self.assertNotIn("api_key", profiles[0])
        self.assertNotIn("sk-test-secret-not-for-output", repr(profiles))
        deleted = providers.hapus_custom_profile(created["id"])
        self.assertTrue(deleted["deleted"])
        self.assertEqual(providers.daftar_custom_profiles(), [])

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
        self.assertTrue(profiles[0]["key_ada"])
        self.assertNotIn("api_key", profiles[0])
        self.assertNotIn("sk-existing-secret", repr(profiles))

    def test_invalid_profile_credentials_are_rejected(self):
        with self.assertRaises(ValueError):
            providers.tambah_custom_profile(
                "No key", "https://openrouter.ai/api/v1", "",
                "model-id", ["model-id"],
            )
