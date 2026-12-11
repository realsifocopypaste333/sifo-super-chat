# -*- coding: utf-8 -*-
"""Verified restore checkpoints and an offline GitHub repository mirror."""
from __future__ import annotations

import hashlib
from contextlib import closing
import json
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

from django.conf import settings

from . import git_orchestration as stores
from .orchestrator import (
    OrchestrationError,
    _seven_zip_binary,
    _sha256_file,
    atomic_write,
    create_sqlite_snapshot,
    ensure_repo,
    run_git,
    write_manifest,
)

CHECKPOINT_NAME = "three-store-checkpoint.json"
CHECKPOINT_FORMAT = "sifo-three-store-checkpoint"
CHECKPOINT_VERSION = 1
EXPECTED_TABLES = {
    "main": {"events", "entities"},
    "coding": {"notes", "outbox"},
    "working": {"work_sessions", "file_changes", "file_snapshots", "outbox"},
}
STORE_LAYOUT = {
    "main": ("MAIN_DB", "MAIN_GIT", "main.sqlite3"),
    "coding": ("CODING_DB", "CODING_DB_GIT", "coding.sqlite3"),
    "working": ("WORKING_DB", "WORKING_GIT", "working.sqlite3"),
}
_SHA_RE = re.compile(r"^[0-9a-f]{40,64}$")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _store_paths():
    return {
        name: (
            getattr(stores, db_attr),
            getattr(stores, repo_attr),
            filename,
        )
        for name, (db_attr, repo_attr, filename) in STORE_LAYOUT.items()
    }


def _git_bytes(repo: Path, *args: str, timeout: int = 300) -> bytes:
    result = subprocess.run(
        ["git", "-C", str(repo), *map(str, args)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
        check=False,
    )
    if result.returncode:
        detail = result.stderr.decode("utf-8", "replace").strip()
        raise OrchestrationError("Git membaca snapshot gagal: " + (detail or "unknown error"))
    return result.stdout


def _git_show_to_file(repo: Path, revision: str, relative_path: str, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("wb") as output:
        process = subprocess.Popen(
            ["git", "-C", str(repo), "show", f"{revision}:{relative_path}"],
            stdout=output,
            stderr=subprocess.PIPE,
        )
        try:
            _, error = process.communicate(timeout=600)
        except subprocess.TimeoutExpired:
            process.kill()
            _, error = process.communicate()
            raise OrchestrationError("Git mengekspor snapshot melewati batas waktu.")
        if process.returncode:
            detail = (error or b"").decode("utf-8", "replace").strip()
            raise OrchestrationError("Git tidak dapat mengambil arsip snapshot: " + (detail or "unknown error"))
        output.flush()
        os.fsync(output.fileno())


def _commit_paths(repo: Path, message: str, paths: list[str]) -> str:
    ensure_repo(repo)
    run_git(repo, "add", "--", *paths)
    staged = run_git(repo, "diff", "--cached", "--name-only", "--", *paths).stdout.strip()
    if staged:
        # --only keeps unrelated staged files in the user's vault out of this commit.
        run_git(repo, "commit", "-m", message[:200], "--only", "--", *paths)
    revision = run_git(repo, "rev-parse", "HEAD").stdout.strip()
    if not _SHA_RE.fullmatch(revision):
        raise OrchestrationError(f"Git menghasilkan revision tidak valid untuk {repo.name}.")
    return revision


def _database_metadata(connection, name: str) -> dict:
    integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
    if integrity != "ok":
        raise OrchestrationError(f"Database {name} tidak sehat saat snapshot: {integrity}")
    foreign_keys = connection.execute("PRAGMA foreign_key_check").fetchall()
    if foreign_keys:
        raise OrchestrationError(
            f"Database {name} memiliki {len(foreign_keys)} pelanggaran foreign key."
        )
    tables = [
        row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
    ]
    missing = EXPECTED_TABLES[name] - set(tables)
    if missing:
        raise OrchestrationError(
            f"Database {name} tidak memiliki tabel wajib: {', '.join(sorted(missing))}"
        )
    counts = {}
    for table in tables:
        counts[table] = connection.execute(
            'SELECT COUNT(*) FROM "' + table.replace('"', '""') + '"'
        ).fetchone()[0]
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    return {
        "schema_version": int(version),
        "row_counts": counts,
        "integrity": integrity,
        "foreign_key_errors": 0,
    }


def _revision_token_locked() -> str:
    """Read the change token while the caller holds the exclusive store lock."""
    with stores._database(stores.MAIN_DB, lock=False) as db:
        main = db.execute(
            "SELECT COUNT(*),COALESCE(MAX(received_at),'') FROM events"
        ).fetchone()
    with stores._database(stores.CODING_DB, lock=False) as db:
        coding = db.execute(
            "SELECT (SELECT COUNT(*) FROM notes),"
            "(SELECT COALESCE(MAX(updated_at),'') FROM notes),"
            "(SELECT COUNT(*) FROM outbox WHERE delivered_at IS NULL)"
        ).fetchone()
    with stores._database(stores.WORKING_DB, lock=False) as db:
        working = db.execute(
            "SELECT (SELECT COUNT(*) FROM work_sessions),"
            "(SELECT COALESCE(MAX(COALESCE(finished_at,started_at)),'') FROM work_sessions),"
            "(SELECT COUNT(*) FROM file_changes),"
            "(SELECT COALESCE(MAX(recorded_at),'') FROM file_changes),"
            "(SELECT COUNT(*) FROM outbox WHERE delivered_at IS NULL)"
        ).fetchone()
    payload = json.dumps([tuple(main), tuple(coding), tuple(working)], ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def snapshot_all_stores() -> dict:
    """Create one coordinated, verifiable checkpoint across all SQLite stores."""
    stores.initialize()
    stores.sync_outboxes()
    snapshot_id = str(uuid.uuid4())
    created_at = _now()
    layout = _store_paths()
    snapshots = {}

    # Every normal store connection holds a shared lock. The exclusive lock
    # freezes all three databases together for the full backup-and-commit window.
    with stores._operation_lock(exclusive=True):
        for name in ("main", "coding", "working"):
            database_path, repository, filename = layout[name]
            ensure_repo(repository)
            with stores._database(database_path, lock=False) as connection:
                table_data = _database_metadata(connection, name)
                archive_data = create_sqlite_snapshot(
                    connection, repository / filename
                )
            metadata = {
                **archive_data,
                **table_data,
                "snapshot_id": snapshot_id,
                "store": name,
                "database": filename,
                "checkpoint_created_at": created_at,
            }
            write_manifest(repository, metadata)
            revision = _commit_paths(
                repository,
                f"SIFO {name} SQLite snapshot {snapshot_id}",
                [archive_data["file"], "snapshot-manifest.json"],
            )
            with tempfile.TemporaryDirectory(
                prefix="sifo-git-verify-", dir=str(stores.ROOT)
            ) as verify_dir:
                archived_path = Path(verify_dir) / archive_data["file"]
                _git_show_to_file(repository, revision, archive_data["file"], archived_path)
                if _sha256_file(archived_path) != archive_data["sha256"]:
                    raise OrchestrationError(
                        f"Verifikasi Git gagal untuk arsip database {name}."
                    )
            snapshots[name] = {
                "commit": revision,
                "snapshot_id": snapshot_id,
                "archive": archive_data["file"],
                "archive_sha256": archive_data["sha256"],
                "sqlite_sha256": archive_data["sqlite_sha256"],
                "schema_version": table_data["schema_version"],
                "row_counts": table_data["row_counts"],
            }

        checkpoint = {
            "format": CHECKPOINT_FORMAT,
            "version": CHECKPOINT_VERSION,
            "snapshot_id": snapshot_id,
            "created_at": created_at,
            "stores": snapshots,
        }
        main_repo = layout["main"][1]
        atomic_write(
            main_repo / CHECKPOINT_NAME,
            json.dumps(checkpoint, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        )
        checkpoint_revision = _commit_paths(
            main_repo,
            f"Publish complete SIFO three-store checkpoint {snapshot_id}",
            [CHECKPOINT_NAME],
        )
        stored_checkpoint = _git_bytes(
            main_repo, "show", f"{checkpoint_revision}:{CHECKPOINT_NAME}"
        )
        if json.loads(stored_checkpoint.decode("utf-8")) != checkpoint:
            raise OrchestrationError("Verifikasi checkpoint Git gagal.")
        revision = _revision_token_locked()

    return {
        "snapshot_id": snapshot_id,
        "checkpoint_commit": checkpoint_revision,
        "stores": {
            name: {
                "git_repository": str(layout[name][1]),
                **snapshots[name],
            }
            for name in snapshots
        },
        "revision": revision,
    }


def _read_latest_checkpoint(layout: dict) -> tuple[dict, str]:
    main_repo = layout["main"][1]
    if not (main_repo / ".git").exists():
        raise OrchestrationError("Git vault utama belum tersedia; tidak ada checkpoint untuk dipulihkan.")
    commit = run_git(
        main_repo, "log", "-1", "--format=%H", "--", CHECKPOINT_NAME, check=False
    ).stdout.strip()
    if not _SHA_RE.fullmatch(commit):
        raise OrchestrationError("Checkpoint tiga database belum pernah tersimpan di Git.")
    try:
        data = json.loads(_git_bytes(main_repo, "show", f"{commit}:{CHECKPOINT_NAME}").decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise OrchestrationError(f"Manifest checkpoint Git rusak: {exc}") from exc
    if not isinstance(data, dict):
        raise OrchestrationError("Checkpoint Git bukan objek JSON.")
    if data.get("format") != CHECKPOINT_FORMAT or data.get("version") != CHECKPOINT_VERSION:
        raise OrchestrationError("Format atau versi checkpoint Git tidak didukung.")
    if not isinstance(data.get("snapshot_id"), str):
        raise OrchestrationError("ID checkpoint tidak valid.")
    try:
        if str(uuid.UUID(data["snapshot_id"])) != data["snapshot_id"]:
            raise ValueError("non-canonical UUID")
    except (ValueError, AttributeError) as exc:
        raise OrchestrationError("ID checkpoint bukan UUID yang valid.") from exc
    if not isinstance(data.get("stores"), dict) or set(data["stores"]) != set(STORE_LAYOUT):
        raise OrchestrationError("Checkpoint tidak berisi tepat tiga database SIFO.")
    if any(not isinstance(item, dict) for item in data["stores"].values()):
        raise OrchestrationError("Isi checkpoint untuk salah satu database tidak valid.")
    return data, commit


def _open_readonly(path: Path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def _validate_sqlite(path: Path, name: str, expected: dict | None = None) -> dict:
    if not path.is_file() or path.stat().st_size == 0:
        raise OrchestrationError(f"Database hasil restore {name} kosong atau tidak ditemukan.")
    try:
        with closing(_open_readonly(path)) as connection:
            integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
            if integrity != "ok":
                raise OrchestrationError(f"integrity_check {name}: {integrity}")
            fk = connection.execute("PRAGMA foreign_key_check").fetchall()
            if fk:
                raise OrchestrationError(f"foreign_key_check {name}: {len(fk)} pelanggaran.")
            tables = {
                row[0] for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                )
            }
            missing = EXPECTED_TABLES[name] - tables
            if missing:
                raise OrchestrationError(
                    f"Database {name} kehilangan tabel wajib: {', '.join(sorted(missing))}"
                )
            counts = {}
            for table in sorted(tables):
                counts[table] = connection.execute(
                    'SELECT COUNT(*) FROM "' + table.replace('"', '""') + '"'
                ).fetchone()[0]
            version = int(connection.execute("PRAGMA user_version").fetchone()[0])
            if version > stores.SCHEMA_VERSION:
                raise OrchestrationError(
                    f"Schema {name} ({version}) lebih baru daripada aplikasi ({stores.SCHEMA_VERSION})."
                )
    except sqlite3.DatabaseError as exc:
        raise OrchestrationError(f"SQLite {name} tidak dapat dibaca: {exc}") from exc
    if expected:
        if int(expected.get("schema_version", -1)) != version:
            raise OrchestrationError(f"Versi schema database {name} tidak cocok dengan checkpoint.")
        if expected.get("row_counts") != counts:
            raise OrchestrationError(f"Jumlah baris database {name} tidak cocok dengan checkpoint.")
    return {
        "integrity": integrity,
        "foreign_key_errors": len(fk),
        "schema_version": version,
        "row_counts": counts,
        "size_bytes": path.stat().st_size,
    }


def _runtime_health() -> dict:
    result = {}
    for name, (database_path, _, _) in _store_paths().items():
        if not database_path.is_file():
            result[name] = {"exists": False, "healthy": False, "error": "database hilang"}
            continue
        try:
            details = _validate_sqlite(database_path, name)
            result[name] = {"exists": True, "healthy": True, **details}
        except Exception as exc:
            result[name] = {"exists": True, "healthy": False, "error": str(exc)}
    return result


def mark_initialized() -> None:
    """Persist evidence that this installation has already created its stores."""
    marker = stores.ROOT / ".three-store-initialized"
    if marker.exists():
        return
    atomic_write(
        marker,
        json.dumps({"version": CHECKPOINT_VERSION, "created_at": _now()}, indent=2) + "\n",
    )


def recover_if_needed(full_check: bool = True) -> dict:
    """Restore a missing/corrupt store set instead of silently creating empty DBs."""
    layout = _store_paths()
    existing = [path.exists() for path, _, _ in layout.values()]
    if not any(existing):
        marker = stores.ROOT / ".three-store-initialized"
        has_store_git = any((repo / ".git").exists() for _, repo, _ in layout.values())
        if marker.exists() or has_store_git:
            return restore_stores(force=False)
        return {"restored": False, "reason": "fresh installation; no prior store marker or Git vaults"}
    if not all(existing):
        return restore_stores(force=False)
    if not full_check:
        return {"restored": False, "reason": "ketiga file database tersedia"}
    return restore_stores(force=False)


def _extract_and_verify(
    name: str, item: dict, repository: Path, work_dir: Path, checkpoint_id: str
) -> tuple[Path, dict]:
    archive_name = item.get("archive")
    if archive_name != f"{name}.sqlite3.7z":
        raise OrchestrationError(f"Nama arsip checkpoint untuk {name} tidak valid.")
    commit = item.get("commit")
    archive_hash = item.get("archive_sha256")
    sqlite_hash = item.get("sqlite_sha256")
    if not _SHA_RE.fullmatch(str(commit or "")):
        raise OrchestrationError(f"Git commit checkpoint untuk {name} tidak valid.")
    if not re.fullmatch(r"^[0-9a-f]{64}$", str(archive_hash or "")):
        raise OrchestrationError(f"Hash arsip checkpoint untuk {name} tidak valid.")
    if not re.fullmatch(r"^[0-9a-f]{64}$", str(sqlite_hash or "")):
        raise OrchestrationError(f"Hash SQLite checkpoint untuk {name} tidak valid.")

    manifest_raw = _git_bytes(repository, "show", f"{commit}:snapshot-manifest.json")
    try:
        manifest = json.loads(manifest_raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise OrchestrationError(f"Manifest {name} hilang atau rusak: {exc}") from exc
    for key, expected in (
        ("file", archive_name),
        ("sha256", archive_hash),
        ("sqlite_sha256", sqlite_hash),
        ("row_counts", item.get("row_counts")),
        ("schema_version", item.get("schema_version")),
        ("snapshot_id", checkpoint_id),
    ):
        if manifest.get(key) != expected:
            raise OrchestrationError(f"Manifest {name} tidak cocok dengan checkpoint ({key}).")

    archive = work_dir / archive_name
    _git_show_to_file(repository, commit, archive_name, archive)
    if _sha256_file(archive) != archive_hash:
        raise OrchestrationError(f"Hash arsip Git untuk database {name} tidak cocok.")

    seven_zip = _seven_zip_binary()
    listing = subprocess.run(
        [seven_zip, "l", "-slt", str(archive)],
        text=True, capture_output=True, timeout=300,
    )
    if listing.returncode:
        raise OrchestrationError(f"7-Zip tidak dapat membaca arsip {name}.")
    sections = listing.stdout.split("----------")
    paths = re.findall(r"(?m)^Path = (.+)$", sections[-1] if sections else listing.stdout)
    if paths != [f"{name}.sqlite3"]:
        raise OrchestrationError(
            f"Arsip {name} berisi path yang tidak diharapkan; restore dibatalkan."
        )
    extracted_dir = work_dir / (name + "-extracted")
    extracted_dir.mkdir()
    extraction = subprocess.run(
        [seven_zip, "x", "-y", f"-o{extracted_dir}", str(archive), f"{name}.sqlite3"],
        text=True, capture_output=True, timeout=600,
    )
    if extraction.returncode:
        raise OrchestrationError(f"Ekstraksi arsip database {name} gagal.")
    extracted = extracted_dir / f"{name}.sqlite3"
    if not extracted.is_file() or _sha256_file(extracted) != sqlite_hash:
        raise OrchestrationError(f"Hash SQLite hasil ekstraksi {name} tidak cocok.")
    details = _validate_sqlite(extracted, name, item)
    return extracted, details


def restore_stores(force: bool = True) -> dict:
    """Validate every archive first, then atomically replace all three databases."""
    layout = _store_paths()
    stores.ROOT.mkdir(parents=True, exist_ok=True)
    with stores._operation_lock(exclusive=True):
        health = _runtime_health()
        if not force and all(item["healthy"] for item in health.values()):
            return {"restored": False, "reason": "ketiga database masih sehat", "health": health}

        checkpoint, checkpoint_commit = _read_latest_checkpoint(layout)
        restore_id = checkpoint["snapshot_id"]
        staged_sources = {}
        validated = {}
        backup_root = stores.ROOT / "recovery-backups" / (
            datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + "-" + restore_id
        )

        with tempfile.TemporaryDirectory(
            prefix="sifo-three-store-restore-", dir=str(stores.ROOT)
        ) as temporary:
            work_dir = Path(temporary)
            for name in ("main", "coding", "working"):
                item = checkpoint["stores"][name]
                repository = layout[name][1]
                extracted, details = _extract_and_verify(
                    name, item, repository, work_dir, restore_id
                )
                validated[name] = {
                    "source": extracted,
                    "details": details,
                    "commit": item["commit"],
                    "archive": item["archive"],
                    "archive_sha256": item["archive_sha256"],
                    "sqlite_sha256": item["sqlite_sha256"],
                }

            # Stage all files on the same filesystem as their destinations.
            for name, (database_path, _, _) in layout.items():
                staged = database_path.with_name(
                    f".{database_path.name}.restore-{uuid.uuid4().hex}"
                )
                shutil.copy2(validated[name]["source"], staged)
                with staged.open("rb") as stream:
                    os.fsync(stream.fileno())
                staged_sources[name] = staged

            backup_root.mkdir(parents=True, exist_ok=False)
            backups = {}
            replaced = []
            try:
                for name, (database_path, _, _) in layout.items():
                    backups[name] = {}
                    for suffix in ("", "-wal", "-shm"):
                        current = Path(str(database_path) + suffix)
                        if current.exists():
                            backup = backup_root / f"{name}{suffix}"
                            shutil.copy2(current, backup)
                            backups[name][suffix] = backup

                for name, (database_path, _, _) in layout.items():
                    # Include the current store in rollback before touching WAL/SHM.
                    replaced.append(name)
                    for suffix in ("-wal", "-shm"):
                        Path(str(database_path) + suffix).unlink(missing_ok=True)
                    os.replace(staged_sources[name], database_path)

                for name, (database_path, _, _) in layout.items():
                    _validate_sqlite(database_path, name, checkpoint["stores"][name])
            except Exception:
                for name in reversed(replaced):
                    database_path = layout[name][0]
                    prior = backups.get(name, {})
                    if "" in prior:
                        rollback = database_path.with_name(
                            f".{database_path.name}.rollback-{uuid.uuid4().hex}"
                        )
                        shutil.copy2(prior[""], rollback)
                        os.replace(rollback, database_path)
                    else:
                        database_path.unlink(missing_ok=True)
                    for suffix in ("-wal", "-shm"):
                        current = Path(str(database_path) + suffix)
                        current.unlink(missing_ok=True)
                        if suffix in prior:
                            rollback_sidecar = current.with_name(
                                f".{current.name}.rollback-{uuid.uuid4().hex}"
                            )
                            shutil.copy2(prior[suffix], rollback_sidecar)
                            os.replace(rollback_sidecar, current)
                raise
            finally:
                for staged in staged_sources.values():
                    staged.unlink(missing_ok=True)

        return {
            "restored": True,
            "snapshot_id": restore_id,
            "checkpoint_commit": checkpoint_commit,
            "backup_directory": str(backup_root),
            "stores": {
                name: {
                    "restored_from_commit": validated[name]["commit"],
                    "archive": validated[name]["archive"],
                    "archive_sha256": validated[name]["archive_sha256"],
                    **validated[name]["details"],
                }
                for name in ("main", "coding", "working")
            },
        }


def cache_status() -> dict:
    app_repo = Path(settings.BASE_DIR).resolve()
    cache = app_repo / "vaults" / "github-cache" / "sifo-super-chat.git"
    if not cache.is_dir():
        return {"available": False, "path": str(cache), "branches": [], "commits": 0}
    try:
        branches = run_git(cache, "for-each-ref", "--format=%(refname:short)", "refs/heads").stdout.splitlines()
        count = int(run_git(cache, "rev-list", "--all", "--count").stdout.strip() or "0")
        head = run_git(cache, "rev-parse", "--verify", "HEAD", check=False)
        return {
            "available": count > 0,
            "path": str(cache),
            "branches": branches,
            "commits": count,
            "head": head.stdout.strip() if head.returncode == 0 else None,
            "last_successful_sync": _read_cache_metadata(cache).get("last_successful_sync"),
        }
    except Exception as exc:
        return {"available": False, "path": str(cache), "error": str(exc)}


def _read_cache_metadata(cache: Path) -> dict:
    path = cache / "sifo-cache-status.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def sync_github_cache() -> dict:
    """Keep a local mirror of the installed repository; failed fetches never erase cache refs."""
    app_repo = Path(settings.BASE_DIR).resolve()
    if not (app_repo / ".git").exists():
        raise OrchestrationError("Folder aplikasi bukan Git working tree; cache GitHub tidak dapat dibuat.")

    remote_result = run_git(app_repo, "remote", "get-url", "origin", check=False)
    remote_url = remote_result.stdout.strip() if remote_result.returncode == 0 else ""
    cache = app_repo / "vaults" / "github-cache" / "sifo-super-chat.git"
    cache.parent.mkdir(parents=True, exist_ok=True)

    if not cache.is_dir():
        cloned = subprocess.run(
            ["git", "clone", "--mirror", "--no-hardlinks", str(app_repo), str(cache)],
            text=True, capture_output=True, timeout=600,
        )
        if cloned.returncode:
            raise OrchestrationError("Pembuatan mirror lokal dari repository aplikasi gagal.")
    if remote_url:
        run_git(cache, "remote", "set-url", "origin", remote_url, check=False)
        fetched = subprocess.run(
            ["git", "--git-dir", str(cache), "fetch", "origin", "--no-tags"],
            text=True, capture_output=True, timeout=600,
        )
        if fetched.returncode:
            # Keep every previously cached ref and object intact while offline.
            status = cache_status()
            return {
                "available": bool(status.get("available")),
                "synchronized": False,
                "cache_preserved": bool(status.get("available")),
                "reason": "GitHub belum dapat dijangkau; cache lokal lama tetap dipertahankan.",
                "cache": status,
            }
    else:
        fetched = None

    metadata = {
        "last_successful_sync": _now() if remote_url and fetched and fetched.returncode == 0 else _read_cache_metadata(cache).get("last_successful_sync"),
        "source": "origin" if remote_url else "local-repository",
    }
    atomic_write(cache / "sifo-cache-status.json", json.dumps(metadata, ensure_ascii=False, indent=2) + "\n")
    result = cache_status()
    return {
        **result,
        "synchronized": bool(remote_url and fetched and fetched.returncode == 0),
        "source": metadata["source"],
    }
