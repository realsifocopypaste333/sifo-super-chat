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
def _browser_engine_available():
    """Treat the selected browser engine as an optional test extra."""
    module_name = ENGINE_IMPORTS[BROWSER_ENGINE][0].split(".", 1)[0]
    try:
        return importlib.util.find_spec(module_name) is not None
    except (ImportError, ModuleNotFoundError, ValueError):
        return False


BROWSER_ENGINE_AVAILABLE = _browser_engine_available()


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

    @unittest.skipIf(
        BROWSER_ENGINE == "invisible",
        "The article renderer regression is exercised in the Playwright/Patchright matrix.",
    )
    def test_chat_article_renderer_toc_tables_and_mobile_layout(self):
        root = Path(__file__).resolve().parents[1]
        template = root / "brain_app" / "templates" / "brain_app" / "index.html"
        html = template.read_text(encoding="utf-8")
        start = html.index("function safeWebUrl(raw)")
        end = html.index("function addMessage(text,role,fileName)", start)
        renderer = html[start:end]
        article = (
            "# Naruto Uzumaki\n\n"
            "Naruto Uzumaki is the subject of this source-grounded article.\n\n"
            "## At a glance\n\n"
            "| Field | Details |\n| --- | --- |\n"
            "| Subject | Naruto Uzumaki |\n"
            "| Type | Fictional character |\n"
            "| Creator | Masashi Kishimoto |\n"
            "| Original series | Naruto |\n"
            "| Role | Protagonist |\n"
            "| Reference class | Official and secondary sources |\n\n"
            "## Creation and publication\n"
            "Publication details are separated from character continuity.\n\n"
            "### First publication context\n"
            "Subsection details remain nested under the correct parent.\n\n"
            "## Role in the story\nThe narrative role is explained in context.\n\n"
            "### Character development\n"
            "Character development is presented as a distinct subsection.\n\n"
            "## Abilities and traits\nOnly supported details belong here.\n\n"
            "## Adaptations and continuity\nAdaptation differences are separated.\n\n"
            "## References\n"
            "[English Wikipedia](https://en.wikipedia.org/wiki/Naruto_Uzumaki)\n"
            "![Source portrait](https://upload.wikimedia.org/example.jpg)\n"
            "[Blocked link](javascript:alert)"
        )
        document = (
            "<!doctype html><html><head><meta charset='utf-8'>"
            "<style>"
            "body{margin:0;padding:12px;font:14px sans-serif}"
            ".article-body{width:300px;max-width:100%;line-height:1.6}"
            ".article-toc-list{display:grid;grid-template-columns:1fr}"
            ".article-toc-list[hidden]{display:none!important}"
            ".article-table-wrap{width:100%;max-width:100%;overflow-x:auto}"
            ".article-body table{min-width:560px;border-collapse:collapse}"
            ".article-body th,.article-body td{padding:8px;border:1px solid #999}"
            "</style></head><body>"
            "<main><div id='article-one'></div><div id='article-two'></div></main>"
            "</body></html>"
        )
        with self._browser_context() as runtime:
            browser = runtime.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                browser_errors = []
                console_errors = []
                page.on("pageerror", lambda error: browser_errors.append(str(error)))
                page.on("console", lambda message: console_errors.append(message.text) if message.type == "error" else None)
                page.set_content(document)
                page.evaluate(
                    "(source) => { const build = new Function('uiLanguage', source + \"\\nreturn renderMarkdownArticle;\"); window.__testRenderMarkdownArticle = build(() => \"en\"); }",
                    renderer,
                )
                self.assertEqual(browser_errors, [], "Renderer injection runtime errors: " + "; ".join(browser_errors))
                self.assertEqual(console_errors, [], "Renderer injection console errors: " + "; ".join(console_errors))
                self.assertEqual(page.evaluate("typeof window.__testRenderMarkdownArticle"), "function", "Renderer export missing from isolated test build.")
                page.evaluate(
                    "(article) => {"
                    "window.__testRenderMarkdownArticle(document.getElementById('article-one'), article);"
                    "window.__testRenderMarkdownArticle(document.getElementById('article-two'), article);"
                    "}",
                    article,
                )
                self.assertEqual(browser_errors, [], "Article renderer JavaScript errors: " + "; ".join(browser_errors))
                self.assertEqual(console_errors, [], "Article renderer console errors: " + "; ".join(console_errors))
                for selector in ("#article-one", "#article-two"):
                    section = page.locator(selector)
                    self.assertEqual(section.locator(".article-toc").count(), 1, "Rendered article DOM: " + section.inner_html())
                    self.assertEqual(section.locator("table").count(), 1)
                    self.assertTrue(section.locator("th").evaluate_all(
                        "(nodes) => nodes.every(node => node.scope === 'col')"
                    ))
                    self.assertEqual(section.locator(".article-table-wrap").get_attribute("role"), "region")
                    self.assertEqual(section.locator(".article-table-wrap").get_attribute("tabindex"), "0")
                    numbers = section.locator(".article-toc-list .toc-number").all_text_contents()
                    self.assertEqual(numbers[:4], ["1", "2", "2.1", "3"])
                    ids = section.locator("h3,h4").evaluate_all("(nodes) => nodes.map(node => node.id)")
                    links = section.locator(".article-toc-list a").evaluate_all(
                        "(nodes) => nodes.map(node => node.getAttribute('href').slice(1))"
                    )
                    self.assertEqual(len(ids), len(set(ids)))
                    self.assertEqual(ids, links)
                    self.assertEqual(section.locator("a[href^='javascript:']").count(), 0)
                    image = section.locator("img.article-image")
                    self.assertEqual(image.count(), 1)
                    self.assertEqual(image.get_attribute("alt"), "Source portrait")
                    self.assertEqual(image.get_attribute("src"), "https://upload.wikimedia.org/example.jpg")
                    self.assertEqual(image.get_attribute("loading"), "lazy")
                    toggle = section.locator(".article-toc-toggle")
                    self.assertEqual(toggle.get_attribute("aria-controls"),
                                     section.locator(".article-toc-list").get_attribute("id"))
                    toggle.click()
                    self.assertEqual(toggle.get_attribute("aria-expanded"), "false")
                    self.assertTrue(section.locator(".article-toc-list").is_hidden())
                    toggle.click()
                    self.assertEqual(toggle.get_attribute("aria-expanded"), "true")
                first_ids = page.locator("#article-one h3,#article-one h4").evaluate_all(
                    "(nodes) => nodes.map(node => node.id)"
                )
                second_ids = page.locator("#article-two h3,#article-two h4").evaluate_all(
                    "(nodes) => nodes.map(node => node.id)"
                )
                self.assertTrue(set(first_ids).isdisjoint(second_ids))
                overflow = page.locator("#article-one .article-table-wrap").evaluate(
                    "(node) => node.scrollWidth > node.clientWidth"
                )
                self.assertTrue(overflow, "Mobile-width article tables must scroll horizontally.")
            finally:
                browser.close()

    @unittest.skipIf(
        BROWSER_ENGINE == "invisible",
        "Research article rendering is verified by the Playwright/Patchright matrix.",
    )
    def test_multi_source_biography_article_renders_complete_references_and_toc(self):
        root = Path(__file__).resolve().parents[1]
        html = (root / "brain_app" / "templates" / "brain_app" / "index.html").read_text(
            encoding="utf-8"
        )
        start = html.index("function safeWebUrl(raw)")
        end = html.index("function addMessage(text,role,fileName)", start)
        renderer = html[start:end]
        article = (
            "# Listyo Sigit Prabowo\n\n"
            "Listyo Sigit Prabowo is the subject of this source-cited biographical article.\n\n"
            "## At a glance\n\n"
            "| Field | Details |\n| --- | --- |\n"
            "| Name | Listyo Sigit Prabowo |\n"
            "| Subject type | Public official |\n"
            "| Country | Indonesia |\n"
            "| Main office | Chief of the Indonesian National Police |\n"
            "| Source base | Wikipedia and official government sources |\n\n"
            "## Background and education\nSupported details with inline citations.\n\n"
            "## Police career\nCareer chronology with source links.\n\n"
            "## National Police leadership\nInstitutional role and verified chronology.\n\n"
            "## Policy and public record\nDocumented public initiatives and statements.\n\n"
            "## Public controversies and scrutiny\nA neutral account of documented reporting.\n\n"
            "## Current role and developments\nDate-sensitive claims are explicitly dated.\n\n"
            "## References\n"
            "[English Wikipedia](https://en.wikipedia.org/wiki/Listyo_Sigit_Prabowo)\n"
            "[Indonesian Wikipedia](https://id.wikipedia.org/wiki/Listyo_Sigit_Prabowo)\n"
            "[Official Police source](https://polri.go.id/)\n"
            "[Government source](https://setkab.go.id/)"
        )
        document = (
            "<!doctype html><html><head><meta charset='utf-8'>"
            "<style>body{font:14px sans-serif;padding:12px}.article-body{width:760px;max-width:100%}"
            ".article-toc-list{display:grid;grid-template-columns:1fr}"
            ".article-toc-list[hidden]{display:none!important}"
            ".article-table-wrap{max-width:100%;overflow-x:auto}"
            ".article-body table{min-width:560px}</style></head><body>"
            "<div id='result'></div></body></html>"
        )
        with self._browser_context() as runtime:
            browser = runtime.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                browser_errors = []
                console_errors = []
                page.on("pageerror", lambda error: browser_errors.append(str(error)))
                page.on("console", lambda message: console_errors.append(message.text) if message.type == "error" else None)
                page.set_content(document)
                page.evaluate(
                    "(source) => { const build = new Function('uiLanguage', source + \"\\nreturn renderMarkdownArticle;\"); window.__testRenderMarkdownArticle = build(() => \"en\"); }",
                    renderer,
                )
                self.assertEqual(browser_errors, [], "Renderer injection runtime errors: " + "; ".join(browser_errors))
                self.assertEqual(console_errors, [], "Renderer injection console errors: " + "; ".join(console_errors))
                self.assertEqual(page.evaluate("typeof window.__testRenderMarkdownArticle"), "function", "Renderer export missing from isolated test build.")
                page.evaluate(
                    "(article) => window.__testRenderMarkdownArticle(document.getElementById('result'), article)",
                    article,
                )
                self.assertEqual(browser_errors, [], "Article renderer JavaScript errors: " + "; ".join(browser_errors))
                self.assertEqual(console_errors, [], "Article renderer console errors: " + "; ".join(console_errors))
                result = page.locator("#result")
                self.assertEqual(result.locator(".article-toc").count(), 1, "Rendered article DOM: " + result.inner_html())
                self.assertEqual(result.locator("table").count(), 1)
                self.assertEqual(result.locator("thead th").count(), 2)
                self.assertEqual(result.locator(".article-toc-list a").count(), 8)
                self.assertEqual(result.locator("a[href^='https://']").count(), 4)
                rendered = result.inner_text()
                self.assertNotIn("Research brief", rendered)
                self.assertNotIn("EmptyAssistantResponseError", rendered)
                self.assertNotIn("selected chat model", rendered.lower())
                self.assertIn("Listyo Sigit Prabowo", rendered)
                self.assertIn("English Wikipedia", rendered)
                self.assertIn("Official Police source", rendered)
            finally:
                browser.close()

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
