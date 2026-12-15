from html.parser import HTMLParser
from pathlib import Path
import shutil
import subprocess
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


    def test_isolated_vscode_extension_manifest_declares_real_workbench_contributions(self):
        import json

        manifest_path = ROOT / "ide-prototype" / "sifo-vscode-extension" / "package.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["main"], "./src/extension.js")
        self.assertEqual(manifest["engines"]["vscode"], "^1.90.0")
        self.assertIn("onView:sifo-code-studio.chat", manifest["activationEvents"])
        self.assertEqual(
            manifest["contributes"]["viewsContainers"]["activitybar"][0]["id"],
            "sifo-code-studio",
        )
        self.assertEqual(
            manifest["contributes"]["views"]["sifo-code-studio"][0]["id"],
            "sifo-code-studio.chat",
        )

    def test_extension_host_prototype_webview_has_no_script_or_resource_access(self):
        source = (
            ROOT / "ide-prototype" / "sifo-vscode-extension" / "src" / "extension.js"
        ).read_text(encoding="utf-8")
        self.assertIn("enableScripts: false", source)
        self.assertIn("localResourceRoots: []", source)
        self.assertIn("default-src 'none'", source)
        self.assertIn("registerWebviewViewProvider", source)
        self.assertNotIn("fetch(", source)
        self.assertNotIn("child_process", source)


    def test_extension_manifest_declares_separate_browser_host_entrypoint(self):
        import json

        extension_root = ROOT / "ide-prototype" / "sifo-vscode-extension"
        manifest = json.loads((extension_root / "package.json").read_text(encoding="utf-8"))
        browser_entry = manifest.get("browser")
        self.assertEqual(browser_entry, "./src/web-extension.js")
        browser_source = (extension_root / "src" / "web-extension.js").read_text(encoding="utf-8")
        self.assertIn('const vscode = require("vscode");', browser_source)
        self.assertIn("globalThis.crypto.getRandomValues", browser_source)
        self.assertIn("registerWebviewViewProvider", browser_source)
        self.assertIn("enableScripts: false", browser_source)
        self.assertIn("localResourceRoots: []", browser_source)
        self.assertIn("default-src 'none'", browser_source)
        self.assertIn("exports.activate = activate;", browser_source)
        self.assertIn("exports.deactivate = deactivate;", browser_source)
        required_module_lines = [
            line.strip() for line in browser_source.splitlines() if "require(" in line
        ]
        self.assertEqual(required_module_lines, ['const vscode = require("vscode");'])
        self.assertNotIn("export function", browser_source)
        self.assertNotIn("export const", browser_source)
        self.assertNotIn("export class", browser_source)
        self.assertNotIn("child_process", browser_source)



    def test_extension_package_targets_existing_node_browser_and_icon_files(self):
        import json

        extension_root = ROOT / "ide-prototype" / "sifo-vscode-extension"
        manifest = json.loads((extension_root / "package.json").read_text(encoding="utf-8"))
        referenced_files = [
            manifest["main"],
            manifest["browser"],
            manifest["contributes"]["viewsContainers"]["activitybar"][0]["icon"],
        ]
        for relative_path in referenced_files:
            with self.subTest(path=relative_path):
                self.assertTrue(
                    (extension_root / relative_path).is_file(),
                    f"Manifest references a missing extension asset: {relative_path}",
                )

    def test_node_and_browser_extension_entrypoints_pass_node_syntax_checks(self):
        node = shutil.which("node")
        self.assertIsNotNone(node, "Node.js is required to validate extension-host entrypoints.")
        extension_root = ROOT / "ide-prototype" / "sifo-vscode-extension"
        node_entry = extension_root / "src" / "extension.js"
        browser_entry = extension_root / "src" / "web-extension.js"

        node_result = subprocess.run(
            [node, "--check", str(node_entry)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            node_result.returncode,
            0,
            f"Node extension entrypoint syntax error: {node_result.stderr}",
        )

        browser_result = subprocess.run(
            [node, "--check", str(browser_entry)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            browser_result.returncode,
            0,
            f"Browser extension entrypoint syntax error: {browser_result.stderr}",
        )



    def test_node_and_browser_extension_activation_with_mocked_vscode_api(self):
        node = shutil.which("node")
        self.assertIsNotNone(node, "Node.js is required to run extension activation smoke tests.")
        extension_root = ROOT / "ide-prototype" / "sifo-vscode-extension"
        smoke_script = ROOT / "tests" / "code_studio_extension_host_smoke.cjs"

        result = subprocess.run(
            [node, str(smoke_script), str(extension_root)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            result.returncode,
            0,
            f"Extension host activation smoke test failed: {result.stderr}",
        )
        self.assertIn("PASS node extension activation", result.stdout)
        self.assertIn("PASS browser extension activation", result.stdout)




if __name__ == "__main__":
    unittest.main()
