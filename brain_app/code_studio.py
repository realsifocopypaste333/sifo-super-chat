# -*- coding: utf-8 -*-
"""Safe local Code Studio workspace operations.

File edits are explicit user actions, optimistic-concurrency checked, bounded,
and recorded in the existing working SQLite store before and after replacement.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

from django.conf import settings

from . import workspace_native
from .git_orchestration import (
    add_coding_note, finish_work, record_file_change, start_work, sync_outboxes,
)

ROOT = Path(settings.BASE_DIR).resolve()
MAX_EDITOR_BYTES = 512 * 1024


class CodeStudioError(ValueError):
    pass


def _git_status():
    try:
        result = subprocess.run(
            ["git", "-C", str(ROOT), "status", "--short", "--branch"],
            capture_output=True, text=True, timeout=8, check=False,
        )
        return {
            "branch_status": result.stdout.strip()[:12_000],
            "error": result.stderr.strip()[:1_000] if result.returncode else "",
            "returncode": result.returncode,
        }
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"branch_status": "", "error": exc.__class__.__name__, "returncode": -1}


def list_files():
    try:
        listing = json.loads(workspace_native.workspace_list_files(max_results=200))
    except (TypeError, json.JSONDecodeError):
        listing = {"files": [], "count": 0}
    files = listing.get("files", []) if isinstance(listing, dict) else []
    return {
        "root": str(ROOT),
        "files": files,
        "count": len(files),
        "git": _git_status(),
        "policy": "Source files only; secrets, databases, dependencies, vaults and symlinks are excluded.",
    }


def read_file(relative_path: str):
    path, relative = workspace_native._resolve_file(relative_path)
    with path.open("rb") as stream:
        raw = stream.read(MAX_EDITOR_BYTES + 1)
    if len(raw) > MAX_EDITOR_BYTES:
        raise CodeStudioError(f"File editor dibatasi {MAX_EDITOR_BYTES} byte.")
    try:
        content = raw.decode("utf-8")
    except UnicodeError as exc:
        raise CodeStudioError("File bukan teks UTF-8 yang dapat dibaca dengan aman.") from exc
    return {
        "path": relative,
        "content": content,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw),
        "language": path.suffix.lstrip(".").lower() or "text",
    }


def save_file(relative_path: str, content: str, expected_sha256: str, session_id: str):
    if not isinstance(content, str):
        raise CodeStudioError("Konten editor harus berupa teks.")
    encoded = content.encode("utf-8")
    if len(encoded) > MAX_EDITOR_BYTES:
        raise CodeStudioError(f"File editor dibatasi {MAX_EDITOR_BYTES} byte.")
    if not isinstance(expected_sha256, str) or len(expected_sha256) != 64:
        raise CodeStudioError("SHA file awal tidak valid. Muat ulang file sebelum menyimpan.")
    if not isinstance(session_id, str) or not session_id.strip():
        raise CodeStudioError("Mulai sesi coding terlebih dahulu.")
    path, relative = workspace_native._resolve_file(relative_path)
    with path.open("rb") as stream:
        current = stream.read(MAX_EDITOR_BYTES + 1)
    if len(current) > MAX_EDITOR_BYTES:
        raise CodeStudioError(f"File editor dibatasi {MAX_EDITOR_BYTES} byte.")
    current_sha = hashlib.sha256(current).hexdigest()
    if current_sha != expected_sha256:
        raise CodeStudioError("File berubah di disk sejak dibuka. Muat ulang atau bandingkan sebelum menyimpan.")
    # Preserve the pre-edit bytes in the working store before replacing anything.
    record_file_change(session_id, relative, operation="modified", sync=False)
    mode = path.stat().st_mode & 0o777
    fd, temporary = tempfile.mkstemp(prefix=".sifo-code-", dir=str(path.parent))
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        # Re-resolve immediately before replace to reject changed symlink/path state.
        current_path, _ = workspace_native._resolve_file(relative)
        with path.open("rb") as stream:
            latest = stream.read(MAX_EDITOR_BYTES + 1)
        if current_path != path or len(latest) > MAX_EDITOR_BYTES or hashlib.sha256(latest).hexdigest() != expected_sha256:
            raise CodeStudioError("File berubah selama proses simpan. Tidak ada perubahan yang diterapkan.")
        os.replace(temporary, path)
        try:
            directory_fd = os.open(str(path.parent), os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        except OSError:
            pass
    finally:
        try:
            if os.path.exists(temporary):
                os.unlink(temporary)
        except OSError:
            pass
    # Record the new version as a second recovery point in the same work session.
    record_file_change(session_id, relative, operation="modified", sync=False)
    sync_outboxes()
    return read_file(relative)


def start_session(goal: str):
    return start_work(str(ROOT), goal)


def close_session(session_id: str):
    return finish_work(session_id, status="completed")


def save_note(title: str, body: str):
    return add_coding_note("sifo-super-chat", title, body)
