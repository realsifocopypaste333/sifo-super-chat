import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ProfileNetworkSecurityTests(unittest.TestCase):
    def test_security_docs_match_actual_wildcard_backend_bindings(self):
        security = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
        checklist = (ROOT / "docs" / "RELEASE-CHECKLIST.md").read_text(encoding="utf-8")
        install = (ROOT / "install.sh").read_text(encoding="utf-8")
        for fragment in (
            "OLLAMA_HOST=0.0.0.0:11434",
            "OLLAMA_ORIGINS=*",
            "0.0.0.0:4000",
            "public internet",
            "guest Wi-Fi",
            "firewall",
        ):
            with self.subTest(fragment=fragment):
                self.assertIn(fragment, security)
        self.assertIn("current installer binds ports 7779, 7780, 11434 and 4000 to all interfaces", checklist)
        self.assertIn("reachable only from the intended trusted LAN CIDR", checklist)
        self.assertNotIn("Verify Ollama/LiteLLM are not exposed to LAN clients.", checklist)
        self.assertIn('Environment="OLLAMA_HOST=0.0.0.0:11434"', install)
        self.assertIn("--host 0.0.0.0 --port 4000", install)

    def test_shipped_profiles_preserve_user_lan_and_vulkan_configuration(self):
        for name in ("sifo-default.json", "sifo-laptop-4gb.json"):
            with self.subTest(profile=name):
                profile = json.loads((ROOT / "profiles" / name).read_text(encoding="utf-8"))
                override = profile["systemd_override"]
                self.assertIn('Environment="OLLAMA_HOST=0.0.0.0:11434"', override)
                self.assertIn('Environment="OLLAMA_ORIGINS=*"', override)
                self.assertIn('Environment="OLLAMA_VULKAN=1"', override)
                self.assertIn('Environment="OLLAMA_IGPU_ENABLE=1"', override)
                self.assertIn('Environment="OLLAMA_CONTEXT_LENGTH=262144"', override)
                self.assertIn("MemoryHigh=3300M", override)
                self.assertIn("MemoryMax=6500M", override)
                self.assertIn("MemorySwapMax=6144M", override)
                self.assertIn("OOMScoreAdjust=500", override)
