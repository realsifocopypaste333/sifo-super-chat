from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from brain_app import git_orchestration as orchestration


class ThreeStoreOrchestratorTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(prefix="sifo-three-store-test-")
        base = Path(self.temp.name)
        self.patches = [
            patch.object(orchestration, "ROOT", base / "vaults" / "orchestration"),
            patch.object(orchestration, "MAIN_DB", base / "vaults" / "orchestration" / "main.sqlite3"),
            patch.object(orchestration, "CODING_DB", base / "vaults" / "orchestration" / "coding.sqlite3"),
            patch.object(orchestration, "WORKING_DB", base / "vaults" / "orchestration" / "working.sqlite3"),
            patch.object(orchestration, "CODING_GIT", base / "vaults" / "coding-notes"),
            patch.object(orchestration, "MAIN_GIT", base / "vaults" / "main-orchestration"),
        ]
        for item in self.patches:
            item.start()
        self.project = base / "project"
        self.project.mkdir()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    def test_initialization_is_idempotent_and_all_stores_are_healthy(self):
        orchestration.initialize()
        orchestration.initialize()
        result = orchestration.check()
        self.assertTrue(result["healthy"])
        self.assertEqual(set(result["databases"]), {"main", "coding", "working"})

    def test_working_events_reach_primary_once(self):
        session = orchestration.start_work(str(self.project), "Test a real local change")
        source = self.project / "example.py"
        source.write_text("value = 1\n", encoding="utf-8")
        change = orchestration.record_file_change(
            session["session_id"], "example.py", "created"
        )
        self.assertEqual(len(change["sha256"]), 64)
        with orchestration._database(orchestration.WORKING_DB) as db:
            snapshot = db.execute(
                "SELECT content FROM file_snapshots WHERE change_id=?",
                (change["change_id"],),
            ).fetchone()
        self.assertEqual(bytes(snapshot["content"]), b"value = 1\n")
        orchestration.sync_outboxes()
        with orchestration._database(orchestration.MAIN_DB) as db:
            before = db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        orchestration.sync_outboxes()
        with orchestration._database(orchestration.MAIN_DB) as db:
            after = db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        self.assertEqual(before, after)
        self.assertGreaterEqual(after, 2)

    def test_path_escape_is_rejected(self):
        session = orchestration.start_work(str(self.project), "Reject path traversal")
        with self.assertRaises(orchestration.OrchestrationError):
            orchestration.record_file_change(
                session["session_id"], "../outside.py", "modified"
            )


    def test_finish_work_automatically_captures_git_changes(self):
        import subprocess
        subprocess.run(["git", "init", str(self.project)], check=True,
                       capture_output=True)
        session = orchestration.start_work(str(self.project), "Auto capture test")
        source = self.project / "new_module.py"
        source.write_text("answer = 42\n", encoding="utf-8")
        result = orchestration.finish_work(session["session_id"])
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["auto_capture"]["captured"], 1)
        with orchestration._database(orchestration.WORKING_DB) as db:
            row = db.execute(
                "SELECT content FROM file_snapshots"
            ).fetchone()
        self.assertEqual(bytes(row["content"]), b"answer = 42\n")


    def test_context_search_ranks_matching_coding_notes(self):
        orchestration.initialize()
        with orchestration._database(orchestration.CODING_DB) as db:
            db.execute(
                "INSERT INTO notes(note_id,project,title,body,source_path,content_sha256,created_at,updated_at) "
                "VALUES(?,?,?,?,?,?,?,?)",
                ("note-1", "sifo", "SQLite transaction safety",
                 "Use WAL and idempotent outbox for coding orchestration.",
                 "sifo/note.md", "abc", "2026-01-01", "2026-01-01"),
            )
        result = orchestration.search_context("SQLite outbox coding")
        self.assertEqual(result["results"][0]["id"], "note-1")
        session = orchestration.start_work(str(self.project), "SQLite outbox coding")
        self.assertEqual(session["related_context"]["results"][0]["id"], "note-1")


    def test_deferred_file_change_sync_waits_for_explicit_batch(self):
        session = orchestration.start_work(str(self.project), "Test deferred outbox sync")
        source = self.project / "deferred.py"
        source.write_text("value = 7\n", encoding="utf-8")
        with orchestration._database(orchestration.MAIN_DB) as db:
            before = db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        change = orchestration.record_file_change(
            session["session_id"], "deferred.py", "created", sync=False
        )
        with orchestration._database(orchestration.MAIN_DB) as db:
            after_deferred = db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        self.assertEqual(before, after_deferred)
        status = orchestration.work_session_status(session["session_id"])
        self.assertTrue(status["active"])
        orchestration.sync_outboxes()
        with orchestration._database(orchestration.MAIN_DB) as db:
            after_sync = db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        self.assertGreater(after_sync, after_deferred)
        self.assertEqual(len(change["sha256"]), 64)


    def test_coding_prompt_reuses_one_active_workspace_session(self):
        first = orchestration.ensure_active_work(str(self.project), "Fix SQLite orchestration")
        second = orchestration.ensure_active_work(str(self.project), "Continue SQLite orchestration")
        self.assertFalse(first["reused"])
        self.assertTrue(second["reused"])
        self.assertEqual(first["session_id"], second["session_id"])

    def test_automatic_capture_does_not_duplicate_unchanged_files(self):
        import subprocess
        subprocess.run(["git", "init", str(self.project)], check=True, capture_output=True)
        session = orchestration.start_work(str(self.project), "Deduplicate automatic snapshots")
        source = self.project / "stable.py"
        source.write_text("stable = True\\n", encoding="utf-8")
        first = orchestration.capture_workspace(session["session_id"])
        second = orchestration.capture_workspace(session["session_id"])
        self.assertEqual(first["captured"], 1)
        self.assertEqual(second["captured"], 0)
        with orchestration._database(orchestration.WORKING_DB) as db:
            count = db.execute("SELECT COUNT(*) FROM file_changes").fetchone()[0]
        self.assertEqual(count, 1)

    def test_primary_snapshot_has_a_defined_dedicated_git_repository(self):
        with patch("brain_app.orchestrator.create_sqlite_snapshot",
                   return_value={"file": "main.sqlite3.7z", "sha256": "abc"}), \\
             patch("brain_app.orchestrator.write_manifest") as write_manifest, \\
             patch("brain_app.orchestrator.ensure_repo") as ensure_repo, \\
             patch("brain_app.orchestrator.commit_repo", return_value=True):
            result = orchestration.snapshot_primary()
        self.assertEqual(Path(result["git_repository"]), orchestration.MAIN_GIT)
        ensure_repo.assert_called_once_with(orchestration.MAIN_GIT)
        write_manifest.assert_called_once()


    def test_snapshot_all_stores_writes_three_distinct_git_vaults(self):
        with patch("brain_app.orchestrator.create_sqlite_snapshot",
                   side_effect=lambda db, dest: {"file": Path(dest).name + ".7z", "sha256": "abc"}), \\
             patch("brain_app.orchestrator.write_manifest") as write_manifest, \\
             patch("brain_app.orchestrator.ensure_repo") as ensure_repo, \\
             patch("brain_app.orchestrator.commit_repo", return_value=True):
            result = orchestration.snapshot_all_stores()
        self.assertEqual(set(result["stores"]), {"main", "coding", "working"})
        repos = {Path(item["git_repository"]) for item in result["stores"].values()}
        self.assertEqual(repos, {
            orchestration.MAIN_GIT,
            orchestration.CODING_DB_GIT,
            orchestration.WORKING_GIT,
        })
        self.assertEqual(ensure_repo.call_count, 3)
        self.assertEqual(write_manifest.call_count, 3)
