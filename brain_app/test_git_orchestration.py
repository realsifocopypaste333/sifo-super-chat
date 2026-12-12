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
            patch.object(orchestration, "WEB_RESEARCH_GIT", base / "vaults" / "web-research"),
            patch.object(orchestration, "MAIN_GIT", base / "vaults" / "main-orchestration"),
            patch.object(orchestration, "CODING_DB_GIT", base / "vaults" / "coding-orchestration"),
            patch.object(orchestration, "WORKING_GIT", base / "vaults" / "working-coding"),
            patch.object(orchestration, "_BOOTSTRAP_RECOVERY_CHECKED", False),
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

    def test_web_research_article_and_7z_archive_are_saved_to_sqlite_git(self):
        archive_bytes = bytes.fromhex("377abcaf271c") + b"verified-archive-payload"
        sources = [
            {
                "title": "Listyo Sigit Prabowo — English Wikipedia",
                "url": "https://en.wikipedia.org/wiki/Listyo_Sigit_Prabowo",
                "source_class": "English Wikipedia — secondary reference",
                "downloaded": True,
            },
            {
                "title": "Listyo Sigit Prabowo — Official Police Profile",
                "url": "https://polri.go.id/profile",
                "source_class": "Official government source",
                "downloaded": True,
            },
        ]
        article = (
            "# Listyo Sigit Prabowo\n\n"
            "A source-cited article with a complete References section.\n\n"
            "## References\n"
            "[English Wikipedia](https://en.wikipedia.org/wiki/Listyo_Sigit_Prabowo)"
        )
        result = orchestration.record_web_research(
            title="Listyo Sigit Prabowo",
            body=article,
            archive_bytes=archive_bytes,
            sources=sources,
        )

        self.assertEqual(result["stored_in"], "sqlite-git-orchestration")
        self.assertEqual(result["archive_format"], "7z")
        self.assertEqual(result["source_count"], 2)
        self.assertEqual(result["downloaded_count"], 2)
        self.assertEqual(len(result["archive_sha256"]), 64)
        archive_path = orchestration.WEB_RESEARCH_GIT / result["research_id"] / "sources.7z"
        article_path = orchestration.WEB_RESEARCH_GIT / result["research_id"] / "article.md"
        self.assertEqual(archive_path.read_bytes(), archive_bytes)
        self.assertTrue(article_path.is_file())
        self.assertIn("sources.7z", result["article"])

        with orchestration._database(orchestration.CODING_DB) as db:
            note = db.execute(
                "SELECT project,title,body,source_path FROM notes WHERE note_id=?",
                (result["research_id"],),
            ).fetchone()
        self.assertEqual(note["project"], "web-research")
        self.assertEqual(note["title"], "Listyo Sigit Prabowo")
        self.assertIn("References", note["body"])
        self.assertIn("sources.7z", note["body"])
        self.assertIn("vaults/web-research", note["source_path"])

        with orchestration._database(orchestration.MAIN_DB) as db:
            event = db.execute(
                "SELECT event_type,payload_json FROM events WHERE entity_id=?",
                (result["research_id"],),
            ).fetchone()
        self.assertEqual(event["event_type"], "web_research.completed")
        self.assertIn("archive_sha256", event["payload_json"])
        self.assertEqual(
            orchestration.search_context("Listyo Sigit Prabowo", limit=5)["results"][0]["title"],
            "Listyo Sigit Prabowo",
        )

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
        source.write_text("stable = True\n", encoding="utf-8")
        first = orchestration.capture_workspace(session["session_id"])
        second = orchestration.capture_workspace(session["session_id"])
        self.assertEqual(first["captured"], 1)
        self.assertEqual(second["captured"], 0)
        with orchestration._database(orchestration.WORKING_DB) as db:
            count = db.execute("SELECT COUNT(*) FROM file_changes").fetchone()[0]
        self.assertEqual(count, 1)

    def test_primary_snapshot_has_a_defined_dedicated_git_repository(self):
        with patch("brain_app.orchestrator.create_sqlite_snapshot",
                   return_value={"file": "main.sqlite3.7z", "sha256": "abc"}), \
             patch("brain_app.orchestrator.write_manifest") as write_manifest, \
             patch("brain_app.orchestrator.ensure_repo") as ensure_repo, \
             patch("brain_app.orchestrator.commit_repo", return_value=True):
            result = orchestration.snapshot_primary()
        self.assertEqual(Path(result["git_repository"]), orchestration.MAIN_GIT)
        ensure_repo.assert_called_once_with(orchestration.MAIN_GIT)
        write_manifest.assert_called_once()


    def test_snapshot_all_stores_uses_real_sqlite_git_and_7zip(self):
        import shutil
        from brain_app.orchestration_recovery import CHECKPOINT_NAME

        seven_zip = shutil.which("7zz") or shutil.which("7z")
        if not seven_zip:
            self.skipTest("7-Zip tidak tersedia pada lingkungan tes.")

        orchestration.initialize()
        with orchestration._database(orchestration.CODING_DB) as db:
            db.execute(
                "INSERT INTO notes(note_id,project,title,body,source_path,content_sha256,created_at,updated_at) "
                "VALUES(?,?,?,?,?,?,?,?)",
                ("restore-note", "sifo", "Catatan asli", "Isi data sebelum snapshot",
                 "sifo/restore-note.md", "hash-asli", "2026-12-12", "2026-12-12"),
            )
        with orchestration._database(orchestration.WORKING_DB) as db:
            db.execute(
                "INSERT INTO work_sessions(session_id,project_root,goal,status,started_at) "
                "VALUES(?,?,?,?,?)",
                ("restore-session", str(self.project), "uji pemulihan asli", "completed", "2026-12-12"),
            )

        before = orchestration.status()
        result = orchestration.snapshot_all_stores()
        self.assertEqual(set(result["stores"]), {"main", "coding", "working"})
        self.assertTrue(result["snapshot_id"])
        self.assertTrue(result["checkpoint_commit"])
        for name, item in result["stores"].items():
            self.assertEqual(len(item["commit"]), 40)
            self.assertEqual(len(item["archive_sha256"]), 64)
            self.assertEqual(item["archive"], f"{name}.sqlite3.7z")
            self.assertTrue((Path(item["git_repository"]) / item["archive"]).exists())

        main_database = orchestration.MAIN_DB
        main_database.unlink()
        self.assertFalse(main_database.exists())

        initialized = orchestration.initialize()
        self.assertTrue(initialized["recovery"]["restored"])
        restored = orchestration.status()
        self.assertEqual(restored["coding"]["tables"]["notes"], before["coding"]["tables"]["notes"])
        self.assertEqual(restored["working"]["tables"]["work_sessions"],
                         before["working"]["tables"]["work_sessions"])
        with orchestration._database(orchestration.CODING_DB) as db:
            note = db.execute(
                "SELECT project,title,body FROM notes WHERE note_id='restore-note'"
            ).fetchone()
        self.assertEqual(tuple(note), ("sifo", "Catatan asli", "Isi data sebelum snapshot"))
        health = orchestration.check()
        self.assertTrue(health["healthy"], health)
        self.assertTrue((Path(initialized["recovery"]["backup_directory"])).is_dir())
        self.assertTrue((orchestration.MAIN_GIT / CHECKPOINT_NAME).is_file())

        # A complete loss of all runtime DB files must still restore from the
        # persistent initialization marker, not create three empty DBs.
        for database in (
            orchestration.MAIN_DB, orchestration.CODING_DB, orchestration.WORKING_DB
        ):
            database.unlink()
        second_recovery = orchestration.initialize()
        self.assertTrue(second_recovery["recovery"]["restored"])
        recovered_again = orchestration.status()
        self.assertEqual(recovered_again["coding"]["tables"]["notes"],
                         before["coding"]["tables"]["notes"])
        self.assertEqual(recovered_again["working"]["tables"]["work_sessions"],
                         before["working"]["tables"]["work_sessions"])
        self.assertTrue(orchestration.check()["healthy"])

    def test_initialize_refuses_to_create_missing_store_without_checkpoint(self):
        orchestration.initialize()
        orchestration.CODING_DB.unlink()
        with self.assertRaises(orchestration.OrchestrationError):
            orchestration.initialize()
        self.assertFalse(orchestration.CODING_DB.exists())

    def test_github_cache_preserves_commits_when_origin_is_offline(self):
        import subprocess
        from django.conf import settings
        from brain_app import orchestration_recovery as recovery

        app_repo = Path(self.temp.name) / "app-repository"
        remote_repo = Path(self.temp.name) / "remote.git"
        app_repo.mkdir()
        subprocess.run(["git", "init", str(app_repo)], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(app_repo), "config", "user.name", "SIFO Test"],
                       check=True)
        subprocess.run(["git", "-C", str(app_repo), "config", "user.email", "sifo-test@example.invalid"],
                       check=True)
        (app_repo / "offline-note.md").write_text("cached commit data\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(app_repo), "add", "offline-note.md"], check=True)
        subprocess.run(["git", "-C", str(app_repo), "commit", "-m", "Add offline note"],
                       check=True, capture_output=True)
        subprocess.run(["git", "init", "--bare", str(remote_repo)], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(app_repo), "remote", "add", "origin", str(remote_repo)],
                       check=True)
        subprocess.run(["git", "-C", str(app_repo), "push", "origin", "HEAD:main"],
                       check=True, capture_output=True)

        with patch.object(settings, "BASE_DIR", app_repo):
            first = recovery.sync_github_cache()
            self.assertTrue(first["available"], first)
            self.assertTrue(first["synchronized"], first)
            cache = app_repo / "vaults" / "github-cache" / "sifo-super-chat.git"
            cached_commit = subprocess.run(
                ["git", "--git-dir", str(cache), "rev-parse", "refs/heads/main"],
                check=True, text=True, capture_output=True,
            ).stdout.strip()

            offline_remote = Path(self.temp.name) / "unreachable.git"
            subprocess.run(["git", "-C", str(app_repo), "remote", "set-url",
                            "origin", str(offline_remote)], check=True)
            offline = recovery.sync_github_cache()
            self.assertTrue(offline["available"], offline)
            self.assertFalse(offline["synchronized"])
            after = subprocess.run(
                ["git", "--git-dir", str(cache), "rev-parse", "refs/heads/main"],
                check=True, text=True, capture_output=True,
            ).stdout.strip()
            self.assertEqual(after, cached_commit)

            content = subprocess.run(
                ["git", "--git-dir", str(cache), "show", "refs/heads/main:offline-note.md"],
                check=True, text=True, capture_output=True,
            ).stdout
            self.assertEqual(content, "cached commit data\n")

    def test_check_does_not_recreate_a_missing_database(self):
        orchestration.initialize()
        orchestration.CODING_DB.unlink()
        result = orchestration.check()
        self.assertFalse(result["healthy"])
        self.assertFalse(orchestration.CODING_DB.exists())
