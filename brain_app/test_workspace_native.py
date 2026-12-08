import json
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.test import SimpleTestCase

from brain_app import workspace_native


class WorkspaceNativeInspectionTests(SimpleTestCase):
    def setUp(self):
        super().setUp()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "brain_app").mkdir()
        (self.root / "vaults").mkdir()
        (self.root / "brain_app" / "sample.py").write_text(
            "def greet(name):\n    return f'hello {name}'\n\nclass Agent:\n    pass\n",
            encoding="utf-8",
        )
        (self.root / "brain_app" / "other.py").write_text(
            "def unrelated():\n    return 42\n",
            encoding="utf-8",
        )
        (self.root / ".env").write_text("API_KEY=do-not-read", encoding="utf-8")
        (self.root / "vaults" / "private.md").write_text("private user data", encoding="utf-8")
        self.root_patch = patch.object(workspace_native, "_root", return_value=self.root)
        self.root_patch.start()
        self.addCleanup(self.root_patch.stop)

    def test_lists_source_files_and_excludes_protected_folders(self):
        result = json.loads(workspace_native.workspace_list_files("*.py"))
        self.assertEqual(set(result["files"]), {"brain_app/sample.py", "brain_app/other.py"})
        self.assertNotIn("vaults/private.md", result["files"])
        self.assertNotIn(".env", result["files"])

    def test_search_returns_literal_matches_with_line_numbers(self):
        result = json.loads(workspace_native.workspace_search("def greet", "*.py", 5, 1))
        self.assertEqual(result["count"], 1)
        self.assertIn("brain_app/sample.py:1", result["matches"][0])
        self.assertIn("1: def greet(name):", result["matches"][0])

    def test_read_returns_bounded_source_excerpt(self):
        result = workspace_native.workspace_read("brain_app/sample.py", 2, 3)
        self.assertIn("[WORKSPACE SOURCE: brain_app/sample.py", result)
        self.assertIn("2:     return f'hello {name}'", result)
        self.assertNotIn("class Agent", result)

    def test_rejects_parent_paths_secrets_and_user_data(self):
        for path in ("../outside.py", ".env", "vaults/private.md", "db.sqlite3", "brain.db"):
            with self.subTest(path=path):
                result = workspace_native.workspace_read(path)
                self.assertIn("rejected", result.lower())
        self.assertNotIn("do-not-read", workspace_native.workspace_read(".env"))

    def test_rejects_symlink_escape(self):
        outside = self.root.parent / "outside-workspace.py"
        outside.write_text("secret = True", encoding="utf-8")
        link = self.root / "brain_app" / "outside.py"
        try:
            link.symlink_to(outside)
        except OSError as exc:
            self.skipTest(f"symlink creation is unavailable: {exc}")
        result = workspace_native.workspace_read("brain_app/outside.py")
        self.assertIn("rejected", result.lower())
        self.assertNotIn("secret = True", result)

    def test_search_limits_results_and_rejects_empty_queries(self):
        empty = workspace_native.workspace_search(" ")
        self.assertIn("harus diisi", empty)
        limited = json.loads(workspace_native.workspace_search("def", "*.py", 1, 0))
        self.assertEqual(limited["count"], 1)

    def test_dispatch_routes_the_three_read_only_tools(self):
        listed = json.loads(workspace_native.workspace_tool_dispatch(
            "workspace_list_files", {"file_glob": "*.py"}
        ))
        self.assertEqual(listed["count"], 2)
        searched = json.loads(workspace_native.workspace_tool_dispatch(
            "workspace_search", {"query": "unrelated", "file_glob": "*.py"}
        ))
        self.assertEqual(searched["count"], 1)
        read = workspace_native.workspace_tool_dispatch(
            "workspace_read", {"file_path": "brain_app/other.py"}
        )
        self.assertIn("def unrelated", read)
