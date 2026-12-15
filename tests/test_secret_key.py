import os
import stat
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core_project.settings")
import django
django.setup()

from core_project.settings import _persistent_secret_key


class PersistentSecretKeyTests(unittest.TestCase):
    def test_generated_key_is_stable_and_private(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {"DJANGO_SECRET_KEY": ""}):
                first = _persistent_secret_key(directory)
                second = _persistent_secret_key(directory)
            key_file = os.path.join(directory, ".secret_key")
            self.assertEqual(first, second)
            self.assertGreaterEqual(len(first), 32)
            self.assertEqual(stat.S_IMODE(os.stat(key_file).st_mode), 0o600)
            with open(key_file, encoding="utf-8") as stored_key_file:
                self.assertEqual(stored_key_file.read().strip(), first)

    def test_explicit_environment_key_takes_precedence(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {"DJANGO_SECRET_KEY": "explicit-test-secret-key"}):
                self.assertEqual(_persistent_secret_key(directory), "explicit-test-secret-key")
            self.assertFalse(os.path.exists(os.path.join(directory, ".secret_key")))


if __name__ == "__main__":
    unittest.main()
