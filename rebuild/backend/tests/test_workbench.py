import os
import tempfile
import unittest
from pathlib import Path

from sifo_next.workbench import Workbench


class FakeUpload:
    def __init__(self, name, payload):
        self.name = name
        self.payload = payload
        self.size = len(payload)

    def chunks(self):
        yield self.payload


class WorkbenchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.work = Workbench(root / "next.sqlite3", root / "data")

    def test_knowledge_is_private_searchable_and_deletable(self):
        item = self.work.add_knowledge("alice", "Vulkan AMD", "RADV driver on Debian Testing", ["gpu"])
        self.assertEqual(len(self.work.search_knowledge("alice", "RADV")), 1)
        self.assertEqual(self.work.search_knowledge("bob", "RADV"), [])
        self.assertFalse(self.work.delete_knowledge("bob", item))
        self.assertTrue(self.work.delete_knowledge("alice", item))
        self.assertEqual(self.work.list_knowledge("alice"), [])

    def test_file_vault_is_owner_scoped_and_rejects_traversal(self):
        self.work.write_file("alice", "notes.md", "hello")
        self.assertEqual(self.work.read_file("alice", "notes.md"), "hello")
        self.assertEqual(self.work.list_files("bob"), [])
        with self.assertRaises(ValueError):
            self.work.write_file("alice", "../escape.txt", "bad")
        with self.assertRaises(LookupError):
            self.work.read_file("bob", "notes.md")

    def test_file_vault_rejects_symlinks(self):
        root = Path(self.tmp.name) / "data" / "files" / "alice"
        root.mkdir(parents=True, exist_ok=True)
        outside = Path(self.tmp.name) / "outside.txt"
        outside.write_text("do not touch", encoding="utf-8")
        link = root / "linked.txt"
        try:
            os.symlink(outside, link)
        except (OSError, NotImplementedError):
            self.skipTest("symlink creation unavailable")
        with self.assertRaises(LookupError):
            self.work.read_file("alice", "linked.txt")
        with self.assertRaises(ValueError):
            self.work.write_file("alice", "linked.txt", "overwrite attempt")
        self.assertEqual(outside.read_text(encoding="utf-8"), "do not touch")

    def test_binary_upload_download_and_collision_protection(self):
        payload = b"\\x00\\x01SIFO\\xff"
        result = self.work.save_upload("alice", FakeUpload("binary.bin", payload))
        self.assertEqual(result["size"], len(payload))
        path = self.work.download_file("alice", "binary.bin")
        self.assertEqual(path.read_bytes(), payload)
        with self.assertRaises(FileExistsError):
            self.work.save_upload("alice", FakeUpload("binary.bin", payload))
        with self.assertRaises(LookupError):
            self.work.download_file("bob", "binary.bin")
        with self.assertRaises(ValueError):
            self.work.save_upload("alice", FakeUpload("..\\\\secret.txt", payload))

    def test_skill_round_trip(self):
        self.work.save_skill("alice", "Review Code", "Review helper", "Inspect correctness and tests.")
        self.assertEqual(self.work.list_skills("alice")[0]["name"], "Review Code")
        self.assertEqual(self.work.list_skills("bob"), [])
        with self.assertRaises(LookupError):
            self.work.get_skill("bob", "Review Code")
        self.work.delete_skill("alice", "Review Code")
        self.assertEqual(self.work.list_skills("alice"), [])

    def test_system_and_voice_status_have_explicit_shapes(self):
        status = self.work.system_status()
        self.assertIn("cpu_count", status)
        voice = self.work.voice_status()
        self.assertIn("tts", voice)
        self.assertIn("stt", voice)


if __name__ == "__main__":
    unittest.main()
