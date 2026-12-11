from django.test import SimpleTestCase

from brain_app.article_pack import pack_article, unpack_article, pack_job_payload, unpack_job_payload


class ArticlePackTests(SimpleTestCase):
    def test_article_round_trip_preserves_markdown_exactly(self):
        article = (
            "# Biografi Lengkap\n\n"
            + ("Paragraf dengan tanda baca, emoji 🧠, dan fakta yang harus utuh.\n\n" * 900)
            + "## Bab Penutup\n\nSelesai.\n"
        )
        packed = pack_article(article, max_chars=1800)
        restored = unpack_article(packed["chunks"], packed["sha256"])
        self.assertEqual(restored, article)
        self.assertEqual(packed["chunk_count"], len(packed["chunks"]))
        self.assertGreater(packed["raw_size"], 0)
        self.assertGreater(packed["compressed_size"], 0)

    def test_empty_article_round_trip(self):
        packed = pack_article("")
        self.assertEqual(packed["chunks"], [])
        self.assertEqual(unpack_article(packed["chunks"], packed["sha256"]), "")

    def test_chunk_order_and_integrity_are_enforced(self):
        article = "## Bab 1\n\n" + ("Isi.\n" * 400)
        packed = pack_article(article, max_chars=300)
        damaged = list(reversed(packed["chunks"]))
        self.assertEqual(unpack_article(damaged, packed["sha256"]), article)
        damaged[0] = dict(damaged[0], sha256="0" * 64)
        with self.assertRaises(ValueError):
            unpack_article(damaged)

    def test_job_payload_round_trip(self):
        payload = {"message": "Siapa tokoh ini?", "history": [{"role": "user", "content": "Hai"}]}
        self.assertEqual(unpack_job_payload(pack_job_payload(payload)), payload)

    def test_sqlite_git_orchestration_round_trip_and_idempotent_event(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from brain_app import git_orchestration as orchestration

        article = "# Artikel\n\n" + ("Isi utuh. 🧠\n\n" * 400)
        packed = pack_article(article, max_chars=900)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            patches = [
                patch.object(orchestration, "ROOT", root / "orchestration"),
                patch.object(orchestration, "MAIN_DB", root / "orchestration" / "main.sqlite3"),
                patch.object(orchestration, "CODING_DB", root / "orchestration" / "coding.sqlite3"),
                patch.object(orchestration, "WORKING_DB", root / "orchestration" / "working.sqlite3"),
                patch.object(orchestration, "CODING_GIT", root / "coding-notes"),
                patch.object(orchestration, "MAIN_GIT", root / "main-git"),
                patch.object(orchestration, "CODING_DB_GIT", root / "coding-db-git"),
                patch.object(orchestration, "WORKING_GIT", root / "working-git"),
            ]
            for item in patches:
                item.start()
            try:
                first = orchestration.store_article_pack("job_test_1", packed)
                stored = orchestration.load_article_pack("job_test_1")
                self.assertEqual(unpack_article(stored["chunks"], packed["sha256"]), article)
                self.assertTrue(orchestration.verify_article_pack("job_test_1")["valid"])
                second = orchestration.store_article_pack("job_test_1", packed)
                self.assertTrue(second["idempotent_retry"])
                with orchestration._database(orchestration.MAIN_DB) as db:
                    count = db.execute(
                        "SELECT COUNT(*) FROM events WHERE event_type='article_pack.stored' AND entity_id=?",
                        ("job_test_1",),
                    ).fetchone()[0]
                self.assertEqual(count, 1)
                self.assertEqual(first["sha256"], second["sha256"])
            finally:
                for item in reversed(patches):
                    item.stop()

    def test_sqlite_git_orchestration_rejects_corrupt_chunk_before_persisting(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from brain_app import git_orchestration as orchestration

        packed = pack_article("# Aman\n\nIsi valid.", max_chars=256)
        packed["chunks"][0]["sha256"] = "0" * 64
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            patches = [
                patch.object(orchestration, "ROOT", root / "orchestration"),
                patch.object(orchestration, "MAIN_DB", root / "orchestration" / "main.sqlite3"),
                patch.object(orchestration, "CODING_DB", root / "orchestration" / "coding.sqlite3"),
                patch.object(orchestration, "WORKING_DB", root / "orchestration" / "working.sqlite3"),
                patch.object(orchestration, "CODING_GIT", root / "coding-notes"),
            ]
            for item in patches:
                item.start()
            try:
                with self.assertRaises(orchestration.OrchestrationError):
                    orchestration.store_article_pack("job_corrupt", packed)
                with orchestration._database(orchestration.CODING_DB) as db:
                    count = db.execute(
                        "SELECT COUNT(*) FROM article_packs WHERE pack_id='job_corrupt'"
                    ).fetchone()[0]
                self.assertEqual(count, 0)
            finally:
                for item in reversed(patches):
                    item.stop()

    def test_article_job_claim_is_atomic_across_worker_processes(self):
        import sqlite3
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from brain_app import views

        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "jobs.sqlite3"
            with sqlite3.connect(database_path) as db:
                db.execute(
                    "CREATE TABLE chat_generation_jobs (id TEXT PRIMARY KEY, status TEXT NOT NULL, "
                    "error TEXT NOT NULL DEFAULT '', updated_at TEXT DEFAULT CURRENT_TIMESTAMP)"
                )
                db.execute(
                    "INSERT INTO chat_generation_jobs(id,status) VALUES('job_claim_test','queued')"
                )

            def connect():
                return sqlite3.connect(database_path, timeout=5)

            views._ARTICLE_ACTIVE_JOBS.discard("job_claim_test")
            submit = __import__("unittest.mock", fromlist=["Mock"]).Mock()
            with patch("brain_app.views.get_db", side_effect=connect):
                with patch.object(views._ARTICLE_EXECUTOR, "submit", submit):
                    self.assertTrue(views._schedule_article_job("job_claim_test", {"owner_id": 0}))
                    # Simulate a second Gunicorn worker: it has no shared in-memory lock.
                    views._ARTICLE_ACTIVE_JOBS.discard("job_claim_test")
                    self.assertFalse(views._schedule_article_job("job_claim_test", {"owner_id": 0}))
            self.assertEqual(submit.call_count, 1)
            with sqlite3.connect(database_path) as db:
                status = db.execute(
                    "SELECT status FROM chat_generation_jobs WHERE id='job_claim_test'"
                ).fetchone()[0]
            self.assertEqual(status, "running")
            views._ARTICLE_ACTIVE_JOBS.discard("job_claim_test")

