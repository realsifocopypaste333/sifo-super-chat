import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ProfileNetworkSecurityTests(unittest.TestCase):
    def test_shipped_profiles_bind_ollama_to_loopback(self):
        for name in ("sifo-default.json", "sifo-laptop-4gb.json"):
            with self.subTest(profile=name):
                profile = json.loads((ROOT / "profiles" / name).read_text(encoding="utf-8"))
                override = profile["systemd_override"]
                self.assertIn('Environment="OLLAMA_HOST=127.0.0.1:11434"', override)
                self.assertIn("UnsetEnvironment=OLLAMA_ORIGINS", override)
                self.assertFalse(any("OLLAMA_ORIGINS=*" in line for line in override))
