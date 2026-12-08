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

    def test_save_records_pre_and_post_edit_snapshots(self):
        original_sha = hashlib.sha256(self.path.read_bytes()).hexdigest()
        with patch.object(code_studio.workspace_native, "_resolve_file", side_effect=self._resolve), \
             patch.object(code_studio, "record_file_change") as record, \\
             patch.object(code_studio, "sync_outboxes"):
            result = code_studio.save_file(
                self.relative, "print('updated')\n", original_sha, "session"
            )
        self.assertEqual(self.path.read_text(), "print('updated')\n")
        self.assertEqual(result["sha256"], hashlib.sha256(self.path.read_bytes()).hexdigest())
        self.assertEqual(record.call_count, 2)
        self.assertEqual(record.call_args_list[0].args, ("session", self.relative))
        self.assertEqual(record.call_args_list[1].args, ("session", self.relative))
