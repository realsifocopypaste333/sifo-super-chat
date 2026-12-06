import sqlite3
import tempfile
import unittest
from pathlib import Path

from sifo_next.provider_vault import ProviderVault


class ProviderVaultTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.database = root / "sifo-next.sqlite3"
        self.key_file = root / "private" / "provider-vault.key"
        self.vault = ProviderVault(self.database, self.key_file)

    def test_api_key_is_encrypted_and_never_returned_publicly(self):
        profile = self.vault.save(
            "my-gateway", "My Gateway", "openai",
            "http://127.0.0.1:1234/v1", "super-secret-api-key", 45, True,
        )
        self.assertTrue(profile["has_api_key"])
        self.assertNotIn("api_key", profile)
        with sqlite3.connect(self.database) as db:
            encrypted = db.execute(
                "SELECT api_key_encrypted FROM provider_profiles WHERE provider_id=?",
                ("my-gateway",),
            ).fetchone()[0]
        self.assertNotIn(b"super-secret-api-key", encrypted)
        self.assertEqual(self.vault.get_config("my-gateway").api_key, "super-secret-api-key")
        self.assertEqual(self.key_file.stat().st_mode & 0o777, 0o600)

    def test_blank_key_on_update_preserves_existing_secret(self):
        self.vault.save("custom", "Custom", "openai", "https://example.invalid/v1", "stored-key")
        self.vault.save("custom", "Custom Updated", "openai", "https://example.invalid/v1", "")
        self.assertEqual(self.vault.get_config("custom").api_key, "stored-key")
        self.assertEqual(self.vault.get_public("custom")["label"], "Custom Updated")

    def test_disabled_profiles_are_not_added_to_live_router_configs(self):
        self.vault.save("disabled", "Disabled", "openai", "https://example.invalid/v1",
                        "key", enabled=False)
        self.assertEqual(self.vault.configs(), [])

    def test_rejects_invalid_provider_id_protocol_and_base_url(self):
        with self.assertRaises(ValueError):
            self.vault.save("../escape", "Bad", "openai", "https://example.invalid/v1")
        with self.assertRaises(ValueError):
            self.vault.save("valid", "Bad", "unknown", "https://example.invalid/v1")
        with self.assertRaises(ValueError):
            self.vault.save("valid", "Bad", "openai", "file:///etc/passwd")

    def test_missing_encryption_key_does_not_silently_replace_existing_key(self):
        self.vault.save("encrypted", "Encrypted", "openai",
                        "https://example.invalid/v1", "secret")
        self.key_file.unlink()
        with self.assertRaises(RuntimeError):
            ProviderVault(self.database, self.key_file)

    def test_delete_removes_profile(self):
        self.vault.save("delete-me", "Delete me", "ollama", "http://127.0.0.1:11434")
        self.assertTrue(self.vault.delete("delete-me"))
        self.assertFalse(self.vault.delete("delete-me"))
        self.assertEqual(self.vault.list_public(), [])


if __name__ == "__main__":
    unittest.main()
