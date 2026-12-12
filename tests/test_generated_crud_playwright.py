"""Browser regression tests for generated local-first CRUD applications."""
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core_project.settings")
import django
django.setup()

from brain_app.deterministic_engine.rendering import render_specification

def _browser_engine_name():
    """Resolve a configured, optional browser engine without implicit fallback."""
    requested = os.environ.get("SIFO_BROWSER_ENGINE", "playwright").strip().lower()
    aliases = {
        "playwright": "playwright",
        "patchright": "patchright",
        "invisible": "invisible",
        "invisible-playwright": "invisible",
    }
    if requested not in aliases:
        raise RuntimeError(
            "SIFO_BROWSER_ENGINE must be playwright, patchright, or invisible."
        )
    return aliases[requested]


BROWSER_ENGINE = _browser_engine_name()
ENGINE_IMPORTS = {
    "playwright": ("playwright.sync_api", "sync_playwright"),
    "patchright": ("patchright.sync_api", "sync_playwright"),
    "invisible": ("invisible_playwright", "InvisiblePlaywright"),
}
BROWSER_ENGINE_AVAILABLE = importlib.util.find_spec(
    ENGINE_IMPORTS[BROWSER_ENGINE][0]
) is not None


@unittest.skipUnless(
    BROWSER_ENGINE_AVAILABLE,
    "Selected browser engine is not installed; install its optional test extra.",
)
class GeneratedCrudBrowserTests(unittest.TestCase):
    def _browser_context(self):
        if BROWSER_ENGINE == "invisible":
            from invisible_playwright import InvisiblePlaywright
            return InvisiblePlaywright()
        if BROWSER_ENGINE == "patchright":
            from patchright.sync_api import sync_playwright
            return sync_playwright()
        from playwright.sync_api import sync_playwright
        return sync_playwright()

    def test_selected_browser_engine_supports_the_same_crud_contract(self):
        spec = {
            "schema_version": 1,
            "project": {"name": "crud_e2e", "language": "python"},
            "entities": [{
                "name": "Product",
                "fields": [
                    {"name": "name", "type": "text", "required": True},
                    {"name": "price", "type": "decimal", "required": True},
                    {"name": "active", "type": "boolean", "required": True},
                ],
            }],
            "pages": [{"name": "home", "title": "Products"}],
            "cli_commands": [],
            "validation_rules": [
                {"entity": "Product", "field": "name", "rule": "unique"},
                {"entity": "Product", "field": "price", "rule": "min", "value": 0},
            ],
            "generation": {"auto_run": False, "safe_auto_fix": False, "max_retries": 0},
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for relative, rendered in render_specification(spec).items():
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(rendered, encoding="utf-8")

            with self._browser_context() as runtime:
                browser = None
                if BROWSER_ENGINE == "invisible":
                    page = runtime.new_page()
                else:
                    browser = runtime.chromium.launch(headless=True)
                    page = browser.new_page()
                try:
                    page.goto((root / "web" / "index.html").as_uri())
                    page.locator('button[type="submit"]').click()
                    self.assertIn("required", page.locator('[role="alert"]').inner_text().lower())

                    page.locator('input[name="name"]').fill("Coffee")
                    page.locator('input[name="price"]').fill("-1")
                    page.locator('button[type="submit"]').click()
                    self.assertIn("min", page.locator('[role="alert"]').inner_text().lower())

                    page.locator('input[name="price"]').fill("3.5")
                    page.locator('input[name="active"]').uncheck()
                    page.locator('button[type="submit"]').click()
                    self.assertIn("Coffee", page.locator("tbody").inner_text())
                    self.assertIn("No", page.locator("tbody").inner_text())

                    page.locator('input[name="name"]').fill("Coffee")
                    page.locator('input[name="price"]').fill("4")
                    page.locator('button[type="submit"]').click()
                    self.assertIn("unique", page.locator('[role="alert"]').inner_text().lower())

                    page.get_by_role("button", name="Edit").click()
                    page.locator('input[name="price"]').fill("4.25")
                    page.locator('button[type="submit"]').click()
                    self.assertIn("4.25", page.locator("tbody").inner_text())

                    page.locator('input[aria-label="Search records"]').fill("missing")
                    self.assertIn("No matching records", page.locator(".empty").inner_text())
                    page.locator('input[aria-label="Search records"]').fill("")

                    with page.expect_download() as download_info:
                        page.get_by_role("button", name="Export JSON").click()
                    exported = download_info.value
                    exported_path = exported.path()
                    self.assertTrue(exported_path)
                    exported_data = json.loads(Path(exported_path).read_text(encoding="utf-8"))
                    self.assertEqual(exported_data["data"]["Product"][0]["price"], 4.25)

                    imported = {
                        "schema_version": 1,
                        "project": spec["project"],
                        "data": {"Product": [{"id": "import-1", "name": "Tea", "price": 2.0, "active": False}]},
                    }
                    page.locator("#import-file").set_input_files({
                        "name": "restore.json",
                        "mimeType": "application/json",
                        "buffer": json.dumps(imported).encode("utf-8"),
                    })
                    page.wait_for_function("() => document.querySelector('tbody')?.innerText.includes('Tea')")
                    self.assertIn("Tea", page.locator("tbody").inner_text())
                    invalid_import = {
                        "schema_version": 1, "project": spec["project"],
                        "data": {"Product": [{"id": "bad-1", "name": "Tea", "price": -3, "active": False}]},
                    }
                    with page.expect_event("dialog") as dialog_info:
                        page.locator("#import-file").set_input_files({
                            "name": "invalid.json", "mimeType": "application/json",
                            "buffer": json.dumps(invalid_import).encode("utf-8"),
                        })
                    dialog_info.value.accept()
                    self.assertIn("Tea", page.locator("tbody").inner_text())
                    page.reload()
                    self.assertIn("Tea", page.locator("tbody").inner_text())

                    page.once("dialog", lambda dialog: dialog.accept())
                    page.get_by_role("button", name="Delete").click()
                    self.assertIn("No records yet", page.locator(".empty").inner_text())
                finally:
                    if browser is not None:
                        browser.close()


if __name__ == "__main__":
    unittest.main()
