import tempfile
from pathlib import Path
from unittest.mock import patch

from django.test import SimpleTestCase

from . import local_coding_engine


class LocalCodingEngineTests(SimpleTestCase):
    def test_reports_python_and_json_syntax_errors_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bad_python = root / "broken.py"
            bad_json = root / "broken.json"
            bad_python.write_text("def broken(:\n    pass\n", encoding="utf-8")
            bad_json.write_text('{"broken": }\n', encoding="utf-8")
            before = (bad_python.read_bytes(), bad_json.read_bytes())

            result = local_coding_engine.analyze_workspace(root)

            self.assertEqual(result["ai_calls"], 0)
            self.assertEqual(result["status"], "failed")
            self.assertEqual(result["errors"], 2)
            self.assertEqual((bad_python.read_bytes(), bad_json.read_bytes()), before)

    def test_skips_secrets_dependencies_and_symlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".env").write_text("SECRET=value", encoding="utf-8")
            (root / "node_modules").mkdir()
            (root / "node_modules" / "bad.py").write_text("def broken(:", encoding="utf-8")
            (root / "valid.py").write_text("value = 1\n", encoding="utf-8")

            result = local_coding_engine.analyze_workspace(root)

            self.assertEqual(result["files_scanned"], 1)
            self.assertEqual(result["errors"], 0)

    def test_toml_without_compatible_parser_is_reported_as_skipped_not_crash(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "pyproject.toml").write_text("[project]\nname = 'sifo'\n", encoding="utf-8")
            with patch.object(local_coding_engine, "tomllib", None):
                result = local_coding_engine.analyze_workspace(root)
            self.assertEqual(result["ai_calls"], 0)
            self.assertEqual(result["status"], "passed")
            self.assertIn(
                "toml-parser-unavailable",
                {item["code"] for item in result["findings"]},
            )

    def test_reports_invalid_yaml_syntax_without_executing_or_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            invalid_yaml = root / "broken.yml"
            invalid_yaml.write_text("services:\\n  app: [unterminated\\n", encoding="utf-8")
            before = invalid_yaml.read_bytes()
            result = local_coding_engine.analyze_workspace(root)
            self.assertEqual(result["ai_calls"], 0)
            self.assertEqual(result["status"], "failed")
            self.assertEqual(result["errors"], 1)
            self.assertEqual(invalid_yaml.read_bytes(), before)
            self.assertIn("syntax-error", {item["code"] for item in result["findings"]})

    def test_reports_whitespace_and_missing_newline(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "sample.py").write_bytes(b"value = 1  ")
            result = local_coding_engine.analyze_workspace(root)
            codes = {item["code"] for item in result["findings"]}
            self.assertIn("trailing-whitespace", codes)
            self.assertIn("missing-final-newline", codes)
            self.assertEqual(result["safe_to_autofix"], [])
