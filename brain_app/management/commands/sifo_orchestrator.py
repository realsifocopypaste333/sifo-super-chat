# -*- coding: utf-8 -*-
"""Operational commands for SIFO's Git + SQLite memory orchestrator."""
import json

from django.core.management.base import BaseCommand, CommandError

from brain_app import media, skills
from brain_app.services import (
    CORE_BRAIN_REPO,
    DB_PATH,
    commit_sqlite_dan_mindmap_ke_git,
    get_db,
    pulihkan_sqlite_dari_git_snapshot,
    rebuild_search_indexes,
    rebuild_vector_dimension,
    sinkronkan_semua_repo_git,
)
from brain_app.orchestrator import run_git, ensure_repo
from pathlib import Path
import os


class Command(BaseCommand):
    help = "Audit, sync, snapshot, restore, and rebuild SIFO Git/SQLite memory."

    def add_arguments(self, parser):
        parser.add_argument(
            "action",
            choices=("check", "recover", "status", "sync", "snapshot", "restore", "rebuild-index", "rebuild-vector-dimension"),
        )
        parser.add_argument("--yes", action="store_true", help="Confirm destructive restore operation.")

    def handle(self, *args, **opts):
        action = opts["action"]
        if action == "check":
            self.check_system()
        elif action == "recover":
            self.recover_database()
        elif action == "status":
            self.show_status()
        elif action == "sync":
            result = sinkronkan_semua_repo_git()
            result["skills_synced"] = skills.sinkronkan_skills_dari_git()
            result["files_synced"] = media.sinkronkan_berkas_dari_git()
            result["final_snapshot_committed"] = commit_sqlite_dan_mindmap_ke_git(
                "Reconcile Git vaults into SQLite"
            )
            self.stdout.write(json.dumps(result, ensure_ascii=False, indent=2))
        elif action == "snapshot":
            changed = commit_sqlite_dan_mindmap_ke_git("Manual SIFO snapshot")
            self.stdout.write(self.style.SUCCESS("Snapshot Git dibuat.") if changed else "Snapshot tidak berubah.")
        elif action == "restore":
            if not opts["yes"]:
                raise CommandError("Restore menimpa database aktif. Hentikan layanan SIFO dahulu, lalu ulangi dengan --yes; snapshot Git/7-Zip akan diverifikasi dan database lama dipertahankan otomatis.")
            result = pulihkan_sqlite_dari_git_snapshot()
            self.stdout.write(self.style.SUCCESS(json.dumps(result, ensure_ascii=False)))
        elif action == "rebuild-index":
            result = rebuild_search_indexes(rebuild_vectors=True)
            self.stdout.write(json.dumps(result, ensure_ascii=False, indent=2))
        elif action == "rebuild-vector-dimension":
            result = rebuild_vector_dimension()
            self.stdout.write(json.dumps(result, ensure_ascii=False, indent=2))

    def recover_database(self):
        """Run before the web worker starts; repair a missing/damaged SQLite DB."""
        archive = Path(CORE_BRAIN_REPO) / "brain.sqlite3.7z"
        legacy = Path(CORE_BRAIN_REPO) / "brain.sqlite3"
        database = Path(DB_PATH)
        snapshot_available = archive.is_file() or legacy.is_file()

        if not database.is_file():
            if not snapshot_available:
                self.stdout.write("Database belum ada dan belum ada snapshot Git; instalasi baru dilanjutkan.")
                return
            restored = pulihkan_sqlite_dari_git_snapshot()
            self.stdout.write(self.style.SUCCESS(
                "Database SQLite yang hilang dipulihkan otomatis dari Git/7-Zip: "
                + json.dumps(restored, ensure_ascii=False)
            ))
            return

        db = None
        corruption = None
        try:
            db = get_db()
            integrity = db.execute("PRAGMA integrity_check").fetchone()[0]
            if integrity != "ok":
                corruption = f"integrity_check: {integrity}"
            else:
                db.execute("SELECT rowid FROM fts_catatan LIMIT 1").fetchall()
                db.execute("SELECT rowid FROM memori LIMIT 1").fetchall()
        except Exception as exc:
            detail = str(exc)
            lowered = detail.lower()
            if any(marker in lowered for marker in (
                "database disk image is malformed", "file is not a database",
                "database corruption", "malformed database", "sqlite_corrupt",
                "no such table: catatan", "no such table: mind_map",
                "no such table: fts_catatan", "no such table: memori",
            )):
                corruption = detail
            else:
                raise CommandError(f"Pemeriksaan SQLite gagal tanpa indikasi kerusakan database: {detail}") from exc
        finally:
            if db:
                db.close()

        if not corruption:
            self.stdout.write(self.style.SUCCESS("SQLite sehat; recovery otomatis tidak diperlukan."))
            return
        if not snapshot_available:
            raise CommandError(
                f"SQLite rusak ({corruption}), tetapi snapshot Git/7-Zip belum tersedia."
            )

        restored = pulihkan_sqlite_dari_git_snapshot()
        db = get_db()
        try:
            integrity = db.execute("PRAGMA integrity_check").fetchone()[0]
            if integrity != "ok":
                raise CommandError(f"SQLite tetap tidak valid setelah recovery: {integrity}")
            db.execute("SELECT rowid FROM fts_catatan LIMIT 1").fetchall()
            db.execute("SELECT rowid FROM memori LIMIT 1").fetchall()
        finally:
            db.close()
        self.stdout.write(self.style.SUCCESS(
            "SQLite rusak dipulihkan otomatis dari Git/7-Zip: "
            + json.dumps(restored, ensure_ascii=False)
        ))

    def check_system(self):
        errors = []
        db = None
        sqlite_corrupt = not Path(DB_PATH).is_file()
        sqlite_error = "database file is missing" if sqlite_corrupt else None
        try:
            db = get_db()
            integrity = db.execute("PRAGMA integrity_check").fetchone()[0]
            if integrity != "ok":
                sqlite_corrupt = True
                sqlite_error = f"integrity_check: {integrity}"
            else:
                db.execute("SELECT rowid FROM fts_catatan LIMIT 1").fetchall()
                db.execute("SELECT rowid FROM memori LIMIT 1").fetchall()
        except Exception as exc:
            sqlite_error = str(exc)
            lowered = sqlite_error.lower()
            sqlite_corrupt = sqlite_corrupt or any(marker in lowered for marker in (
                "database disk image is malformed", "file is not a database",
                "database corruption", "malformed database", "sqlite_corrupt",
                "no such table: catatan", "no such table: mind_map",
                "no such table: fts_catatan", "no such table: memori",
            ))
        finally:
            if db:
                db.close()

        if sqlite_corrupt:
            # A known-bad runtime database is recovered from the last verified
            # 7z snapshot committed in core-brain. Restore itself validates both
            # archive and SQLite hashes and preserves the previous DB file.
            try:
                restored = pulihkan_sqlite_dari_git_snapshot()
                db = get_db()
                try:
                    integrity = db.execute("PRAGMA integrity_check").fetchone()[0]
                    if integrity != "ok":
                        raise RuntimeError(f"integrity_check setelah restore: {integrity}")
                    db.execute("SELECT rowid FROM fts_catatan LIMIT 1").fetchall()
                    db.execute("SELECT rowid FROM memori LIMIT 1").fetchall()
                finally:
                    db.close()
                self.stdout.write(self.style.WARNING(
                    "SQLite rusak terdeteksi; pemulihan otomatis dari Git/7-Zip berhasil: "
                    + json.dumps(restored, ensure_ascii=False)
                ))
            except Exception as exc:
                errors.append(f"SQLite rusak ({sqlite_error}); pemulihan otomatis gagal: {exc}")
        elif sqlite_error:
            errors.append(f"SQLite/FTS5/sqlite-vec: {sqlite_error}")
        try:
            ensure_repo(CORE_BRAIN_REPO)
            vault_root = Path(CORE_BRAIN_REPO).parent
            for child in vault_root.iterdir():
                if child.is_dir() and (child / ".git").exists():
                    run_git(child, "fsck", "--full", "--no-reflogs")
        except Exception as exc:
            errors.append(f"Git vault integrity: {exc}")
        if errors:
            raise CommandError("\n".join(errors))
        self.stdout.write(self.style.SUCCESS("SQLite integrity, FTS5, sqlite-vec, dan Git core-brain: OK"))

    def show_status(self):
        db = get_db()
        try:
            result = {}
            for table in ("catatan", "mind_map", "skills", "skill_runs", "berkas", "debat"):
                result[table] = db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            result["sqlite_integrity"] = db.execute("PRAGMA integrity_check").fetchone()[0]
            result["fts_rows"] = db.execute("SELECT COUNT(*) FROM fts_catatan").fetchone()[0]
            result["vector_rows"] = db.execute("SELECT COUNT(*) FROM memori").fetchone()[0]
        finally:
            db.close()
        git = run_git(CORE_BRAIN_REPO, "log", "-1", "--format=%h %s", check=False)
        result["last_core_brain_commit"] = git.stdout.strip() if git.returncode == 0 else "belum ada commit"
        self.stdout.write(json.dumps(result, ensure_ascii=False, indent=2))
