"""Read-only legacy inventory and non-destructive backup for SIFO migration.

This module never edits the source database or vault. Importing records into the
new schema is deliberately a separate, later acceptance-gated operation.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inventory(source_db: str | Path, vault_dir: str | Path, provider_key_file: str | Path | None = None) -> dict:
    db_path = Path(source_db).expanduser().resolve()
    vault = Path(vault_dir).expanduser().resolve()
    if not db_path.is_file():
        raise FileNotFoundError(f"Legacy database tidak ditemukan: {db_path}")
    uri = "file:" + quote(str(db_path), safe="/") + "?mode=ro"
    connection = sqlite3.connect(uri, uri=True, timeout=15)
    try:
        quick_check = connection.execute("PRAGMA quick_check").fetchone()[0]
        tables = {}
        for (name,) in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ):
            count = connection.execute(f'SELECT COUNT(*) FROM "{name.replace(chr(34), chr(34)*2)}"').fetchone()[0]
            tables[name] = count
    finally:
        connection.close()
    files = []
    total_bytes = 0
    if vault.exists():
        for path in sorted(vault.rglob("*")):
            if path.is_symlink() or not path.is_file():
                continue
            stat = path.stat()
            rel = path.relative_to(vault).as_posix()
            files.append({"path": rel, "size": stat.st_size, "sha256": _sha256(path)})
            total_bytes += stat.st_size
    key_info = {"present": False}
    if provider_key_file:
        key_path = Path(provider_key_file).expanduser()
        if key_path.is_file() and not key_path.is_symlink():
            key_info = {"present": True, "size": key_path.stat().st_size,
                        "sha256": _sha256(key_path), "permissions": oct(key_path.stat().st_mode & 0o777)}
    return {
        "provider_vault_key": key_info,
        "source_database": str(db_path), "database_size": db_path.stat().st_size,
        "database_sha256": _sha256(db_path), "sqlite_quick_check": quick_check,
        "tables": tables, "vault_directory": str(vault),
        "vault_file_count": len(files), "vault_total_bytes": total_bytes,
        "vault_files": files,
        "source_modified_at": datetime.fromtimestamp(db_path.stat().st_mtime, timezone.utc).isoformat(),
        "read_only": True,
    }


def create_backup(source_db: str | Path, vault_dir: str | Path,
                  destination_dir: str | Path, provider_key_file: str | Path | None = None) -> dict:
    source = Path(source_db).expanduser().resolve()
    vault = Path(vault_dir).expanduser().resolve()
    destination = Path(destination_dir).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError("Legacy database tidak ditemukan.")
    if destination == source or source in destination.parents or destination in source.parents:
        raise ValueError("Direktori backup tidak boleh menimpa atau berada di dalam sumber.")
    if destination.exists():
        raise FileExistsError("Direktori backup sudah ada; pilih lokasi baru.")
    destination.mkdir(parents=True, mode=0o700)
    os.chmod(destination, 0o700)
    key_path = Path(provider_key_file).expanduser() if provider_key_file else None
    try:
        if key_path and key_path.exists():
            if key_path.is_symlink() or not key_path.is_file():
                raise ValueError("Provider vault key harus berupa file biasa, bukan symlink.")
            key_copy = destination / "provider-vault.key"
            key_copy.write_bytes(key_path.read_bytes())
            os.chmod(key_copy, 0o600)
        else:
            check = sqlite3.connect("file:" + quote(str(source), safe="/") + "?mode=ro", uri=True)
            try:
                has_table = check.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='provider_profiles'"
                ).fetchone()
                has_secret = bool(has_table and check.execute(
                    "SELECT 1 FROM provider_profiles WHERE length(api_key_encrypted)>0 LIMIT 1"
                ).fetchone())
            finally:
                check.close()
            if has_secret:
                raise ValueError("Provider vault key diperlukan untuk backup karena database berisi credential terenkripsi.")
        source_uri = "file:" + quote(str(source), safe="/") + "?mode=ro"
        src = sqlite3.connect(source_uri, uri=True, timeout=30)
        dst = sqlite3.connect(destination / "legacy.sqlite3")
        try:
            src.backup(dst)
            check = dst.execute("PRAGMA quick_check").fetchone()[0]
        finally:
            dst.close()
            src.close()
        archive_path = destination / "legacy-vault.zip"
        archived = []
        with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            if vault.exists():
                for path in sorted(vault.rglob("*")):
                    if path.is_symlink() or not path.is_file():
                        continue
                    rel = path.relative_to(vault).as_posix()
                    archive.write(path, rel)
                    archived.append({"path": rel, "size": path.stat().st_size,
                                     "sha256": _sha256(path)})
        manifest = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "source_database": str(source),
            "source_database_sha256": _sha256(source),
            "backup_database_sha256": _sha256(destination / "legacy.sqlite3"),
            "backup_database_quick_check": check,
            "source_vault": str(vault),
            "vault_archive": archive_path.name,
            "vault_archive_sha256": _sha256(archive_path),
            "vault_files": archived,
            "provider_vault_key": ({"file": "provider-vault.key",
                "sha256": _sha256(destination / "provider-vault.key"),
                "permissions": oct((destination / "provider-vault.key").stat().st_mode & 0o777)}
                if (destination / "provider-vault.key").is_file() else {"present": False}),
            "source_modified": False,
            "migration_applied": False,
        }
        (destination / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        return manifest
    except Exception:
        import shutil
        shutil.rmtree(destination, ignore_errors=True)
        raise
