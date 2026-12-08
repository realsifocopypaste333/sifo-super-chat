import hashlib
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.test import SimpleTestCase

from . import code_studio


class CodeStudioFileTests(SimpleTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "sample.py"
        self.path.write_bytes(b"print('hello')\r\n")
        self.relative = "sample.py"

    def _resolve(self, value):
        self.assertEqual(value, self.relative)
        return self.path, self.relative

    def test_read_preserves_exact_newlines_and_hashes_disk_bytes(self):
        with patch.object(code_studio.workspace_native, "_resolve_file", side_effect=self._resolve):
            result = code_studio.read_file(self.relative)
        self.assertEqual(result["content"], "print('hello')\r\n")
        self.assertEqual(result["sha256"], hashlib.sha256(self.path.read_bytes()).hexdigest())

    def test_save_rejects_stale_editor_version(self):
        original = self.path.read_bytes()
        with patch.object(code_studio.workspace_native, "_resolve_file", side_effect=self._resolve), \
             patch.object(code_studio, "record_file_change") as record:
            with self.assertRaisesRegex(code_studio.CodeStudioError, "berubah di disk"):
                code_studio.save_file(self.relative, "print('new')\n", "0" * 64, "session")
        self.assertEqual(self.path.read_bytes(), original)
        record.assert_not_called()

    def test_save_rolls_back_if_post_edit_snapshot_fails(self):
        original = self.path.read_bytes()
        original_sha = hashlib.sha256(original).hexdigest()
        with patch.object(code_studio.workspace_native, "_resolve_file", side_effect=self._resolve), \
             patch.object(code_studio, "record_file_change", side_effect=[None, RuntimeError("snapshot quota")]), \
             patch.object(code_studio, "sync_outboxes"):
            with self.assertRaisesRegex(code_studio.CodeStudioError, "file telah dipulihkan"):
                code_studio.save_file(self.relative, "print('new')\n", original_sha, "session")
        self.assertEqual(self.path.read_bytes(), original)

    def test_save_records_pre_and_post_edit_snapshots(self):
        original_sha = hashlib.sha256(self.path.read_bytes()).hexdigest()
        with patch.object(code_studio.workspace_native, "_resolve_file", side_effect=self._resolve), \
             patch.object(code_studio, "record_file_change") as record, \
             patch.object(code_studio, "sync_outboxes"):
            result = code_studio.save_file(
                self.relative, "print('updated')\n", original_sha, "session"
            )
        self.assertEqual(self.path.read_text(), "print('updated')\n")
        self.assertEqual(result["sha256"], hashlib.sha256(self.path.read_bytes()).hexdigest())
        self.assertEqual(record.call_count, 2)
        self.assertEqual(record.call_args_list[0].args, ("session", self.relative))
        self.assertEqual(record.call_args_list[1].args, ("session", self.relative))



class CodeStudioToolsTests(SimpleTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def test_task_catalog_contains_only_fixed_tasks(self):
        catalog = code_studio.task_catalog()
        identifiers = {item["id"] for item in catalog}
        self.assertEqual(identifiers, set(code_studio.TASKS))
        self.assertTrue(all(item["timeout"] <= 180 for item in catalog))

    @patch.object(code_studio, "work_session_status", return_value={"active": True})
    @patch.object(code_studio.shutil, "which", side_effect=lambda name: "/usr/bin/node" if name == "node" else None)
    @patch.object(code_studio, "run_task")
    def test_local_workflow_runs_fixed_tasks_without_ai(self, run_task, which, session_status):
        run_task.side_effect = [
            {"task": task_id, "label": task_id, "status": "passed", "returncode": 0}
            for task_id in (
                "local-static-analysis", "django-check", "python-compile",
                "javascript-compile", "code-studio-tests", "django-tests",
                "git-diff-check",
            )
        ]
        result = code_studio.run_local_workflow("session-id")
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["ai_calls"], 0)
        self.assertEqual(result["passed"], 7)
        self.assertEqual(result["skipped"], 6)
        self.assertEqual(run_task.call_count, 7)
        self.assertEqual(run_task.call_args_list[0].args, ("local-static-analysis", "session-id"))

    @patch.object(code_studio, "work_session_status", return_value={"active": True})
    @patch.object(code_studio.shutil, "which", side_effect=lambda name: "/usr/bin/node" if name == "node" else None)
    @patch.object(code_studio, "run_task")
    def test_local_workflow_stops_after_first_failed_check(self, run_task, which, session_status):
        run_task.side_effect = [
            {"task": "local-static-analysis", "label": "analysis", "status": "passed", "returncode": 0},
            {"task": "django-check", "label": "Django check", "status": "failed", "returncode": 1},
        ]
        result = code_studio.run_local_workflow("session-id")
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["ai_calls"], 0)
        self.assertEqual(len(result["results"]), 2)
        self.assertEqual(run_task.call_count, 2)

    @patch.object(code_studio, "work_session_status", return_value={"active": True})
    @patch.object(code_studio, "run_safe_autofix", return_value={
        "status": "passed", "returncode": 0, "ai_calls": 0,
        "files_changed": 1, "output": "AI calls: 0",
    })
    @patch.object(code_studio, "_record_verification")
    @patch.object(code_studio.subprocess, "Popen")
    def test_local_safe_autofix_is_builtin_and_never_spawns_ai_or_shell(self, popen, record, repair, session_status):
        result = code_studio.run_task("local-safe-autofix", "session-id")
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["ai_calls"], 0)
        self.assertEqual(result["files_changed"], 1)
        repair.assert_called_once_with("session-id")
        popen.assert_not_called()
        record.assert_called_once()

    @patch.object(code_studio, "work_session_status", return_value={"active": True})
    @patch.object(code_studio, "read_file", return_value={"content": "x = 1  \n", "sha256": "a" * 64})
    @patch.object(code_studio, "save_file", return_value={"sha256": "b" * 64})
    def test_safe_autofix_only_removes_trailing_whitespace_and_uses_audited_save(self, save, read, session_status):
        from . import local_coding_engine
        findings = {"findings": [
            {"path": "sample.py", "code": "trailing-whitespace"},
            {"path": "sample.py", "code": "missing-final-newline"},
        ], "errors": 0, "warnings": 2}
        clean = {"findings": [], "errors": 0, "warnings": 0}
        with patch.object(local_coding_engine, "analyze_workspace", side_effect=[findings, clean]):
            result = code_studio.run_safe_autofix("session-id")
        self.assertEqual(result["ai_calls"], 0)
        self.assertEqual(result["files_changed"], 1)
        self.assertEqual(save.call_args.args[1], "x = 1\n")
        self.assertEqual(save.call_args.args[2], "a" * 64)
        self.assertEqual(save.call_args.args[3], "session-id")

    def test_task_runner_rejects_arbitrary_commands(self):
        with self.assertRaises(code_studio.CodeStudioError):
            code_studio.run_task("python -c 'import os; os.remove(\"important\")'")

    @patch.object(code_studio, "work_session_status", return_value={"active": True})
    @patch.object(code_studio.subprocess, "Popen")
    @patch.object(code_studio, "_record_verification")
    def test_task_runner_uses_fixed_argument_array_without_shell(self, record, popen, session_status):
        from unittest.mock import Mock
        process = Mock()
        process.pid = 12345
        process.wait.return_value = 0
        popen.return_value = process
        result = code_studio.run_task("django-check", "session-id")
        self.assertEqual(result["status"], "passed")
        args, kwargs = popen.call_args
        self.assertEqual(args[0], code_studio.TASKS["django-check"]["command"])
        self.assertFalse(kwargs["shell"])
        self.assertEqual(kwargs["cwd"], str(code_studio.ROOT))
        record.assert_called_once()

    @patch.object(code_studio, "work_session_status", return_value={"active": True})
    @patch.object(code_studio, "_record_verification")
    @patch.object(code_studio.os, "killpg")
    @patch.object(code_studio.subprocess, "Popen")
    def test_task_timeout_stops_process_group(self, popen, killpg, record, session_status):
        import subprocess
        from unittest.mock import Mock
        process = Mock()
        process.pid = 12345
        process.wait.side_effect = [subprocess.TimeoutExpired("fixed-task", 1), -15, -9]
        popen.return_value = process
        result = code_studio.run_task("django-check", "session-id")
        self.assertEqual(result["status"], "timeout")
        self.assertIsNone(result["returncode"])
        self.assertEqual(killpg.call_count, 2)
        record.assert_called_once()

    @patch.object(code_studio.workspace_native, "workspace_search")
    def test_source_search_returns_bounded_workspace_results(self, search):
        search.return_value = '{"query":"def save","matches":["brain_app/x.py:3"],"count":1}'
        result = code_studio.search_source("def save", "*.py")
        self.assertEqual(result["count"], 1)
        search.assert_called_once_with("def save", file_glob="*.py", max_results=30, context_lines=2)

    def test_source_search_rejects_empty_query(self):
        with self.assertRaises(code_studio.CodeStudioError):
            code_studio.search_source(" ")

    @patch.object(code_studio.subprocess, "Popen")
    @patch.object(code_studio.workspace_native, "_resolve_file")
    def test_git_diff_uses_path_separator_and_no_shell(self, resolve, popen):
        from unittest.mock import Mock
        resolve.return_value = (code_studio.ROOT / "sample.py", "sample.py")
        def fake_popen(args, **kwargs):
            kwargs["stdout"].write(b"diff --git a/sample.py b/sample.py\n")
            process = Mock()
            process.pid = 12345
            process.wait.return_value = 0
            return process
        popen.side_effect = fake_popen
        result = code_studio.git_diff("sample.py")
        args, kwargs = popen.call_args
        self.assertIn("--", args[0])
        self.assertEqual(args[0][-1], "sample.py")
        self.assertFalse(kwargs["shell"])
        self.assertIn("--no-textconv", args[0])
        self.assertIn("diff --git", result["diff"])



    @patch.object(code_studio, "work_session_status", return_value={"active": True})
    @patch.object(code_studio, "record_file_change")
    @patch.object(code_studio, "sync_outboxes")
    def test_create_file_is_exclusive_and_records_created_snapshot(self, sync, record, session_status):
        created = Path(self.temp.name) / "new_module.py"
        def resolve_created(value):
            self.assertEqual(value, "new_module.py")
            return created, value
        with patch.object(code_studio, "ROOT", Path(self.temp.name)), \
             patch.object(code_studio.workspace_native, "_resolve_file", side_effect=resolve_created):
            result = code_studio.create_file("new_module.py", "print('new')\n", "session-id")
        self.assertEqual(result["path"], "new_module.py")
        self.assertEqual(created.read_text(), "print('new')\n")
        record.assert_called_once_with("session-id", "new_module.py", operation="created", sync=False)
        sync.assert_called_once()

    @patch.object(code_studio, "work_session_status", return_value={"active": True})
    def test_create_file_rejects_parent_traversal(self, session_status):
        with self.assertRaises(code_studio.CodeStudioError):
            code_studio.create_file("../outside.py", "", "session-id")



class CodeStudioPatchTests(SimpleTestCase):
    PATCH = (
        "diff --git a/sample.py b/sample.py\n"
        "--- a/sample.py\n"
        "+++ b/sample.py\n"
        "@@ -1 +1 @@\n"
        "-print('hello')\n"
        "+print('updated')\n"
    )

    def test_new_file_patch_allows_only_non_executable_source_file(self):
        new_patch = (
            "diff --git a/new_module.py b/new_module.py\n"
            "new file mode 100644\n"
            "index 0000000..1234567\n"
            "--- /dev/null\n"
            "+++ b/new_module.py\n"
            "@@ -0,0 +1 @@\n"
            "+print('created')\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(code_studio, "ROOT", root):
                result = code_studio._patch_target(new_patch)
                self.assertEqual(result, ("new_module.py", "created"))
                executable_patch = new_patch.replace("100644", "100755")
                with self.assertRaises(code_studio.CodeStudioError):
                    code_studio._patch_target(executable_patch)

    @patch.object(code_studio, "_run_git_apply")
    @patch.object(code_studio.workspace_native, "_resolve_file")
    def test_validate_patch_checks_one_existing_source_file(self, resolve, run_apply):
        from types import SimpleNamespace
        resolve.return_value = (code_studio.ROOT / "sample.py", "sample.py")
        run_apply.return_value = SimpleNamespace(returncode=0, stdout="", stderr="")
        result = code_studio.validate_patch(self.PATCH)
        self.assertEqual(result, {"path": "sample.py", "operation": "modified", "valid": True})
        run_apply.assert_called_once_with(self.PATCH, check_only=True)

    def test_patch_rejects_multiple_files_and_path_traversal(self):
        multi = self.PATCH + self.PATCH.replace("sample.py", "other.py")
        with self.assertRaises(code_studio.CodeStudioError):
            code_studio._patch_target(multi)
        traversal = self.PATCH.replace("sample.py", "../outside.py")
        with self.assertRaises(code_studio.CodeStudioError):
            code_studio._patch_target(traversal)

    @patch.object(code_studio, "work_session_status", return_value={"active": True})
    @patch.object(code_studio, "record_file_change")
    @patch.object(code_studio, "sync_outboxes")
    @patch.object(code_studio, "read_file", return_value={"path": "sample.py", "content": "print('updated')\n"})
    @patch.object(code_studio, "_run_git_apply")
    @patch.object(code_studio.workspace_native, "_resolve_file")
    def test_apply_patch_requires_validation_and_records_two_snapshots(
        self, resolve, run_apply, read_file, sync, record, session_status
    ):
        from types import SimpleNamespace
        resolve.return_value = (code_studio.ROOT / "sample.py", "sample.py")
        run_apply.side_effect = [
            SimpleNamespace(returncode=0, stdout="", stderr=""),
            SimpleNamespace(returncode=0, stdout="", stderr=""),
        ]
        result = code_studio.apply_patch(self.PATCH, "active-session")
        self.assertEqual(result["status"], "applied")
        self.assertEqual(result["operation"], "modified")
        self.assertEqual(record.call_count, 2)
        self.assertEqual(run_apply.call_count, 2)
        sync.assert_called_once()

    @patch.object(code_studio, "work_session_status", return_value={"active": True})
    @patch.object(code_studio, "record_file_change", side_effect=[None, RuntimeError("snapshot quota")])
    @patch.object(code_studio, "sync_outboxes")
    @patch.object(code_studio, "read_file", return_value={"path": "sample.py"})
    @patch.object(code_studio, "_run_git_apply")
    @patch.object(code_studio.workspace_native, "_resolve_file")
    def test_apply_patch_rolls_back_when_post_snapshot_fails(
        self, resolve, run_apply, read_file, sync, record, session_status
    ):
        from types import SimpleNamespace
        resolve.return_value = (code_studio.ROOT / "sample.py", "sample.py")
        run_apply.side_effect = [
            SimpleNamespace(returncode=0, stdout="", stderr=""),
            SimpleNamespace(returncode=0, stdout="", stderr=""),
            SimpleNamespace(returncode=0, stdout="", stderr=""),
        ]
        with self.assertRaisesRegex(code_studio.CodeStudioError, "file dipulihkan"):
            code_studio.apply_patch(self.PATCH, "active-session")
        self.assertEqual(run_apply.call_count, 3)
        sync.assert_called_once()
