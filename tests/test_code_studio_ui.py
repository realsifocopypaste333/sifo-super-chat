from html.parser import HTMLParser
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "brain_app" / "templates" / "brain_app" / "code_studio.html"
SCRIPT = ROOT / "brain_app" / "static" / "brain_app" / "code_studio.js"


class CodeStudioAutonomyUiTests(unittest.TestCase):
    def test_autonomous_coding_is_disabled_by_default(self):
        class InputParser(HTMLParser):
            def __init__(self):
                super().__init__()
                self.target = None

            def handle_starttag(self, tag, attrs):
                attributes = dict(attrs)
                if tag == "input" and attributes.get("id") == "auto-code-enabled":
                    self.target = attributes

        parser = InputParser()
        parser.feed(TEMPLATE.read_text(encoding="utf-8"))

        self.assertIsNotNone(parser.target, "Autonomous coding control must remain available.")
        self.assertEqual(parser.target.get("type"), "checkbox")
        self.assertNotIn(
            "checked",
            parser.target,
            "Autonomous coding must require an explicit opt-in on every fresh page load.",
        )

    def test_page_initialization_resets_restored_autonomous_checkbox_state(self):
        script = SCRIPT.read_text(encoding="utf-8")
        self.assertIn('const autoCodeToggle = $("auto-code-enabled");', script)
        self.assertIn("if (autoCodeToggle) autoCodeToggle.checked = false;", script)


    def test_architecture_adr_records_distinct_extension_hosts_and_license_gate(self):
        adr = ROOT / "docs" / "CODE-STUDIO-ARCHITECTURE-ADR.md"
        content = adr.read_text(encoding="utf-8")
        self.assertIn("Remote Node host", content)
        self.assertIn("Web host", content)
        self.assertIn("Browser WebWorker", content)
        self.assertIn("Project software-license release blocker", content)
        self.assertIn("no declared software license", content)

    def test_architecture_adr_separates_openvscode_mit_source_from_microsoft_product_terms(self):
        adr = ROOT / "docs" / "CODE-STUDIO-ARCHITECTURE-ADR.md"
        content = adr.read_text(encoding="utf-8")
        self.assertIn("OpenVSCode Server licensing and gallery boundary", content)
        self.assertIn("MIT-licensed VS Code source", content)
        self.assertIn("Microsoft's Visual Studio Marketplace", content)
        self.assertIn("Open VSX", content)

    def test_ui_explains_autonomous_mode_is_opt_in(self):
        html = TEMPLATE.read_text(encoding="utf-8")
        self.assertIn("Off by default.", html)
        self.assertIn("Opsi otonom nonaktif secara default.", html)
        self.assertIn("terapkan setiap patch secara manual", html)


if __name__ == "__main__":
    unittest.main()
