import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from sifo_next.migration import create_backup, inventory


class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "brain.db"
        with sqlite3.connect(self.source) as db:
            db.execute("CREATE TABLE catatan(id INTEGER PRIMARY KEY, judul TEXT)")
            db.execute("INSERT INTO catatan(judul) VALUES('preserve me')")
        self.vault = self.root / "vaults"
        (self.vault / "core-brain").mkdir(parents=True)
        (self.vault / "core-brain" / "MINDMAP.md").write_text("# Preserve", encoding="utf-8")

    def test_inventory_is_read_only(self):
        before = self.source.read_bytes()
        report = inventory(self.source, self.vault)
        self.assertTrue(report["read_only"])
        self.assertEqual(report["tables"]["catatan"], 1)
        self.assertEqual(self.source.read_bytes(), before)

    def test_backup_has_verified_database_and_vault_archive(self):
        destination = self.root / "backup"
        before = self.source.read_bytes()
        result = create_backup(self.source, self.vault, destination)
        self.assertEqual(result["backup_database_quick_check"], "ok")
        with sqlite3.connect(destination / "legacy.sqlite3") as db:
            self.assertEqual(db.execute("SELECT judul FROM catatan").fetchone()[0], "preserve me")
        with ZipFile(destination / "legacy-vault.zip") as archive:
            self.assertIn("core-brain/MINDMAP.md", archive.namelist())
        self.assertEqual(self.source.read_bytes(), before)
        self.assertFalse(result["migration_applied"])

    def test_backup_keeps_provider_key_separate_and_private(self):
        key_file = self.root / "provider-vault.key"
        key_file.write_bytes(b"test-fernet-key-material")
        destination = self.root / "secure-backup"
        result = create_backup(self.source, self.vault, destination, key_file)
        copied = destination / "provider-vault.key"
        self.assertEqual(copied.read_bytes(), key_file.read_bytes())
        self.assertEqual(copied.stat().st_mode & 0o777, 0o600)
        self.assertEqual(destination.stat().st_mode & 0o777, 0o700)
        self.assertEqual(result["provider_vault_key"]["sha256"], hashlib.sha256(key_file.read_bytes()).hexdigest())
        with ZipFile(destination / "legacy-vault.zip") as archive:
            self.assertNotIn("provider-vault.key", archive.namelist())

    def test_backup_requires_provider_key_when_database_has_encrypted_profiles(self):
        with sqlite3.connect(self.source) as db:
            db.execute("CREATE TABLE provider_profiles(provider_id TEXT, api_key_encrypted BLOB)")
            db.execute("INSERT INTO provider_profiles VALUES('private',?)", (b"encrypted-secret",))
        destination = self.root / "incomplete-backup"
        with self.assertRaises(ValueError):
            create_backup(self.source, self.vault, destination, self.root / "missing-provider.key")
        self.assertFalse(destination.exists())

    def test_backup_refuses_overwrite(self):
        destination = self.root / "backup"
        create_backup(self.source, self.vault, destination)
        with self.assertRaises(FileExistsError):
            create_backup(self.source, self.vault, destination)


if __name__ == "__main__":
    unittest.main()
