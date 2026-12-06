# -*- coding: utf-8 -*-
"""Git/SQLite orchestration primitives for SIFO Super Chat.

Git stores durable, reviewable source files and SQLite snapshots. SQLite is the
runtime index. External Git remotes are intentionally never pulled/pushed
implicitly: remote synchronization must be an explicit operator action.
"""
from __future__ import annotations

import json
import hashlib
import os
import subprocess
import tempfile
from pathlib import Path
from datetime import datetime, timezone


class OrchestrationError(RuntimeError):
    pass


def run_git(repo: str | Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    repo = str(repo)
    result = subprocess.run(
        ["git", "-C", repo, *map(str, args)],
        text=True, capture_output=True, timeout=120,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )
    if check and result.returncode:
        detail = (result.stderr or result.stdout or "unknown git error").strip()
        raise OrchestrationError(f"git {' '.join(args)} gagal: {detail}")
    return result


def ensure_repo(repo: str | Path) -> Path:
    path = Path(repo).resolve()
    path.mkdir(parents=True, exist_ok=True)
    if not (path / ".git").exists():
        run_git(path, "init")
    # Automated local commits use an explicit bot identity, not a fabricated
    # human identity. Existing repository identity is always preserved.
    name = run_git(path, "config", "--get", "user.name", check=False)
    email = run_git(path, "config", "--get", "user.email", check=False)
    if name.returncode != 0:
        run_git(path, "config", "user.name", os.environ.get("SIFO_GIT_AUTHOR_NAME", "SIFO Super Chat"))
    if email.returncode != 0:
        run_git(path, "config", "user.email", os.environ.get("SIFO_GIT_AUTHOR_EMAIL", "sifo@localhost"))
    return path


def atomic_write(path: str | Path, content: str, encoding: str = "utf-8") -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding=encoding, newline="") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp_name, target)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise



def atomic_write_bytes(path: str | Path, content: bytes) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", dir=str(target.parent))
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp_name, target)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise

def commit_repo(repo: str | Path, message: str) -> bool:
    path = ensure_repo(repo)
    run_git(path, "add", "-A")
    status = run_git(path, "status", "--porcelain").stdout.strip()
    if not status:
        return False
    # Respect the configured repository/global identity; ensure_repo supplies
    # a clearly labeled local bot identity only when no identity exists.
    run_git(path, "commit", "-m", message[:200])
    return True


def _seven_zip_binary() -> str:
    import shutil
    binary = shutil.which("7zz") or shutil.which("7z")
    if not binary:
        raise OrchestrationError(
            "7-Zip wajib tersedia untuk snapshot Git/SQLite. Pasang: sudo apt install 7zip"
        )
    return binary


def _sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_sqlite_snapshot(connection, destination: str | Path) -> dict:
    """Create a consistent SQLite online snapshot, compress and verify it as 7z.

    Git stores the compressed snapshot as the canonical recovery object; the
    uncompressed SQLite file is intentionally not left in the vault.
    """
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    seven_zip = _seven_zip_binary()
    archive = target.with_name(target.name + ".7z")
    with tempfile.TemporaryDirectory(prefix="sifo-sqlite-snapshot-") as work_dir:
        work = Path(work_dir)
        sqlite_file = work / target.name
        archive_fd, archive_tmp_name = tempfile.mkstemp(
            prefix=f".{archive.name}.", suffix=".tmp.7z", dir=str(target.parent)
        )
        os.close(archive_fd)
        os.unlink(archive_tmp_name)
        archive_tmp = Path(archive_tmp_name)
        try:
            import sqlite3
            with sqlite3.connect(str(sqlite_file)) as snapshot:
                try:
                    import sqlite_vec
                    snapshot.enable_load_extension(True)
                    sqlite_vec.load(snapshot)
                    snapshot.enable_load_extension(False)
                except ImportError:
                    pass
                connection.backup(snapshot)
                check = snapshot.execute("PRAGMA integrity_check").fetchone()[0]
                if check != "ok":
                    raise OrchestrationError(f"Snapshot SQLite tidak valid: {check}")
            sqlite_hash = _sha256_file(sqlite_file)
            created = subprocess.run(
                [seven_zip, "a", "-t7z", "-mx=5", "-md=16m", "-mmt=1",
                 "-ms=off", str(archive_tmp), target.name],
                cwd=str(work), text=True, capture_output=True, timeout=600,
            )
            if created.returncode:
                detail = (created.stderr or created.stdout or "unknown 7-Zip error").strip()
                raise OrchestrationError(f"Kompresi snapshot SQLite gagal: {detail}")
            tested = subprocess.run(
                [seven_zip, "t", str(archive_tmp)],
                text=True, capture_output=True, timeout=600,
            )
            if tested.returncode:
                detail = (tested.stderr or tested.stdout or "archive test failed").strip()
                raise OrchestrationError(f"Verifikasi arsip SQLite gagal: {detail}")
            archive_hash = _sha256_file(archive_tmp)
            archive_size = archive_tmp.stat().st_size
            os.replace(archive_tmp, archive)
            # Retire a legacy uncompressed snapshot only after the archive passed
            # both the 7z test and its SQLite integrity check.
            try:
                target.unlink()
            except FileNotFoundError:
                pass
        except Exception:
            try:
                archive_tmp.unlink()
            except OSError:
                pass
            raise
    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "format": "7z+sqlite-online-backup",
        "file": archive.name,
        "size_bytes": archive_size,
        "sha256": archive_hash,
        "sqlite_sha256": sqlite_hash,
        "compression": {"method": "LZMA2", "level": 5, "dictionary": "16m", "threads": 1, "solid": False},
    }

def write_manifest(repo: str | Path, metadata: dict) -> None:
    atomic_write(Path(repo) / "snapshot-manifest.json", json.dumps(metadata, ensure_ascii=False, indent=2) + "\n")
