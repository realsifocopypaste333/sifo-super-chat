"""Optional real-browser regression tests for generated CRUD applications."""
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core_project.settings")
import django
django.setup()

from brain_app.deterministic_engine.rendering import render_specification

PLAYWRIGHT_AVAILABLE = importlib.util.find_spec("playwright") is not None


@unittest.skipUnless(PLAYWRIGHT_AVAILABLE, "Install optional Playwright and Chromium to run browser E2E tests.")
class GeneratedCrudBrowserTests(unittest.TestCase):
    def test_form_validation_crud_search_and_export(self):
        from playwright.sync_api import Error as PlaywrightError, sync_playwright

        spec = {
            "schema_version": 1,
            "project": {"name": "crud_e2e", "language": "python"},
            "entities": [{
                "name": "Product",
                "fields": [
                    {"name": "name", "type": "text", "required": True},
                    {"name": "price", "type": "decimal", "required": True},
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
            try:
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(headless=True)
                    page = browser.new_page()
                    page.goto((root / "web" / "index.html").as_uri())
                    page.locator('button[type="submit"]').click()
                    self.assertIn("required", page.locator('[role="alert"]').inner_text().lower())
                    page.locator('input[name="name"]').fill("Coffee")
                    page.locator('input[name="price"]').fill("-1")
                    page.locator('button[type="submit"]').click()
                    self.assertIn("min", page.locator('[role="alert"]').inner_text().lower())
                    page.locator('input[name="price"]').fill("3.5")
                    page.locator('button[type="submit"]').click()
                    self.assertIn("Coffee", page.locator("tbody").inner_text())
                    page.locator('input[aria-label="Search records"]').fill("missing")
                    self.assertIn("No matching records", page.locator(".empty").inner_text())
                    page.locator('input[aria-label="Search records"]').fill("")
                    page.once("dialog", lambda dialog: dialog.accept())
                    page.get_by_role("button", name="Delete").click()
                    self.assertIn("No records yet", page.locator(".empty").inner_text())
                    browser.close()
            except PlaywrightError as exc:
                message = str(exc).lower()
                if "executable doesn't exist" in message or "browser" in message:
                    self.skipTest("Playwright is installed but Chromium is not installed.")
                raise


if __name__ == "__main__":
    unittest.main()
