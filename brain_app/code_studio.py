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
import sys
import shutil
import time
import signal
from pathlib import Path

from django.conf import settings

from . import workspace_native
from .git_orchestration import (
    add_coding_note, finish_work, record_file_change, start_work, sync_outboxes, work_session_status,
)

ROOT = Path(settings.BASE_DIR).resolve()
MAX_EDITOR_BYTES = min(512 * 1024, workspace_native.MAX_FILE_BYTES)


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


def _atomic_replace(path: Path, payload: bytes, mode: int):
    descriptor, temporary = tempfile.mkstemp(prefix=".sifo-code-", dir=str(path.parent))
    try:
        os.fchmod(descriptor, mode)
        with os.fdopen(descriptor, "wb") as stream:
            descriptor = None
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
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
        if descriptor is not None:
            os.close(descriptor)
        try:
            if os.path.exists(temporary):
                os.unlink(temporary)
        except OSError:
            pass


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
    # Re-resolve immediately before replace to reject changed symlink/path state.
    current_path, _ = workspace_native._resolve_file(relative)
    with path.open("rb") as stream:
        latest = stream.read(MAX_EDITOR_BYTES + 1)
    if current_path != path or len(latest) > MAX_EDITOR_BYTES or hashlib.sha256(latest).hexdigest() != expected_sha256:
        try:
            sync_outboxes()
        except Exception:
            pass
        raise CodeStudioError("File berubah selama proses simpan. Tidak ada perubahan yang diterapkan.")
    try:
        _atomic_replace(path, encoded, mode)
    except Exception:
        try:
            sync_outboxes()
        except Exception:
            pass
        raise
    # If the post-edit snapshot cannot be stored, restore the original bytes.
    try:
        record_file_change(session_id, relative, operation="modified", sync=False)
    except Exception as exc:
        try:
            _atomic_replace(path, current, mode)
        except Exception as rollback_exc:
            raise CodeStudioError(
                "Snapshot setelah simpan gagal dan pemulihan otomatis juga gagal. "
                "Snapshot sebelum perubahan tetap tersimpan di Working SQLite."
            ) from rollback_exc
        try:
            sync_outboxes()
        except Exception:
            pass
        raise CodeStudioError(
            "Perubahan dibatalkan karena snapshot sesudah simpan gagal; file telah dipulihkan."
        ) from exc
    sync_pending = False
    try:
        sync_outboxes()
    except Exception:
        sync_pending = True
    result = read_file(relative)
    result["orchestration_sync_pending"] = sync_pending
    return result


def create_file(relative_path: str, content: str, session_id: str):
    if not isinstance(content, str):
        raise CodeStudioError("Konten file harus berupa teks.")
    encoded = content.encode("utf-8")
    if len(encoded) > MAX_EDITOR_BYTES:
        raise CodeStudioError(f"File baru dibatasi {MAX_EDITOR_BYTES} byte.")
    if not isinstance(session_id, str) or not work_session_status(session_id).get("active"):
        raise CodeStudioError("Coding session tidak aktif. Mulai sesi sebelum membuat file.")
    try:
        relative = workspace_native._relative_path(relative_path)
    except ValueError as exc:
        raise CodeStudioError(str(exc)) from exc
    filename = relative.name
    if relative.suffix.lower() not in workspace_native._TEXT_EXTENSIONS and filename not in {
        "Dockerfile", "Makefile", "Containerfile", "Jenkinsfile", ".gitignore",
        ".gitattributes", ".editorconfig", "Procfile",
    }:
        raise CodeStudioError("Tipe file baru tidak termasuk source/text yang didukung.")
    target = ROOT.joinpath(*relative.parts)
    parent = target.parent
    current = ROOT
    for part in relative.parts[:-1]:
        current = current / part
        if current.is_symlink():
            raise CodeStudioError("Folder yang mengandung symbolic link tidak diizinkan.")
    try:
        parent_resolved = parent.resolve(strict=True)
        parent_resolved.relative_to(ROOT)
    except (OSError, ValueError, RuntimeError) as exc:
        raise CodeStudioError("Folder tujuan tidak ada atau berada di luar workspace.") from exc
    if target.exists() or target.is_symlink():
        raise CodeStudioError("File sudah ada. Buka file tersebut dari Explorer.")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    descriptor = None
    try:
        descriptor = os.open(str(target), flags, 0o644)
        with os.fdopen(descriptor, "wb") as stream:
            descriptor = None
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        if descriptor is not None:
            os.close(descriptor)
        try:
            target.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    try:
        record_file_change(session_id, relative.as_posix(), operation="created", sync=False)
    except Exception:
        try:
            target.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    sync_pending = False
    try:
        sync_outboxes()
    except Exception:
        sync_pending = True
    result = read_file(relative.as_posix())
    result["orchestration_sync_pending"] = sync_pending
    return result


def start_session(goal: str):
    return start_work(str(ROOT), goal)


def close_session(session_id: str):
    return finish_work(session_id, status="completed")


def save_note(title: str, body: str):
    return add_coding_note("sifo-super-chat", title, body)



TASKS = {
    "django-check": {
        "label": "Django system check",
        "command": [sys.executable, "manage.py", "check"],
        "timeout": 90,
    },
    "code-studio-tests": {
        "label": "Code Studio unit tests",
        "command": [sys.executable, "manage.py", "test", "brain_app.test_code_studio", "--verbosity=2"],
        "timeout": 150,
    },
    "python-compile": {
        "label": "Compile Python source",
        "command": [sys.executable, "-m", "compileall", "-q", "brain_app"],
        "timeout": 90,
    },
    "frontend-build": {
        "label": "Frontend production build",
        "command": ["npm", "run", "build", "--prefix", "frontend"],
        "timeout": 180,
        "requires": "npm",
    },
    "git-diff-check": {
        "label": "Git whitespace/conflict check",
        "command": ["git", "diff", "--check"],
        "timeout": 45,
    },
}


def task_catalog():
    output = []
    for task_id, task in TASKS.items():
        available = not task.get("requires") or bool(shutil.which(task["requires"]))
        output.append({
            "id": task_id,
            "label": task["label"],
            "available": available,
            "timeout": task["timeout"],
        })
    return output


def _record_verification(session_id: str, label: str, result: dict):
    if not session_id:
        return False
    if not work_session_status(session_id).get("active"):
        raise CodeStudioError("Coding session tidak aktif; hasil verifikasi tidak dapat dicatat.")
    summary = json.dumps({
        "label": label,
        "status": result.get("status"),
        "returncode": result.get("returncode"),
        "duration_seconds": result.get("duration_seconds"),
        "output_tail": str(result.get("output", ""))[-3_000:],
    }, ensure_ascii=False)
    record_file_change(
        session_id, ".sifo-code-studio/" + label.replace(" ", "-"),
        operation="tested", test_result=summary, sync=False,
    )
    try:
        sync_outboxes()
        return False
    except Exception:
        return True


def run_task(task_id: str, session_id: str = ""):
    if not isinstance(task_id, str) or task_id not in TASKS:
        raise CodeStudioError("Task tidak dikenal. Pilih task dari daftar yang disediakan SIFO.")
    if not isinstance(session_id, str) or not session_id.strip() or not work_session_status(session_id).get("active"):
        raise CodeStudioError("Coding session tidak aktif. Mulai sesi baru sebelum menjalankan task.")
    task = TASKS[task_id]
    if task.get("requires") and not shutil.which(task["requires"]):
        raise CodeStudioError(f"Program {task['requires']} belum terpasang atau tidak ada di PATH.")
    started = time.monotonic()
    with tempfile.TemporaryFile() as stdout_file, tempfile.TemporaryFile() as stderr_file:
        try:
            process = subprocess.Popen(
                task["command"],
                cwd=str(ROOT),
                stdin=subprocess.DEVNULL,
                stdout=stdout_file,
                stderr=stderr_file,
                shell=False,
                start_new_session=True,
            )
        except OSError as exc:
            raise CodeStudioError(f"Task tidak dapat dijalankan ({exc.__class__.__name__}).") from exc
        timed_out = False
        try:
            returncode = process.wait(timeout=task["timeout"])
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                pass
            # Kill any child process left behind even if the task's parent exited.
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            returncode = None

        def read_tail(stream):
            stream.flush()
            stream.seek(0, os.SEEK_END)
            size = stream.tell()
            stream.seek(max(0, size - 20_000))
            return stream.read(20_000).decode("utf-8", "replace")

        output = read_tail(stdout_file)
        errors = read_tail(stderr_file)
    if errors:
        output += ("\n" if output else "") + errors
    if timed_out:
        output += "\n[Task timed out and its process group was stopped.]"
    duration = round(time.monotonic() - started, 2)
    result = {
        "task": task_id,
        "label": task["label"],
        "status": "timeout" if timed_out else "passed" if returncode == 0 else "failed",
        "returncode": returncode,
        "duration_seconds": duration,
        "output": output[-20_000:] or ("Task selesai tanpa output." if returncode == 0 else "Task gagal tanpa output."),
    }
    result["orchestration_sync_pending"] = _record_verification(session_id, task["label"], result)
    return result


def search_source(query: str, file_glob: str = ""):
    if not isinstance(query, str) or not query.strip() or len(query) > 500:
        raise CodeStudioError("Masukkan kata atau teks pencarian (maksimal 500 karakter).")
    if not isinstance(file_glob, str) or len(file_glob) > 200:
        raise CodeStudioError("Pola file tidak valid.")
    try:
        result = json.loads(workspace_native.workspace_search(
            query, file_glob=file_glob, max_results=30, context_lines=2,
        ))
    except (TypeError, json.JSONDecodeError) as exc:
        raise CodeStudioError("Hasil pencarian source tidak dapat dibaca.") from exc
    if not isinstance(result, dict):
        raise CodeStudioError("Pencarian source gagal.")
    return result


def git_diff(relative_path: str = "", staged: bool = False):
    args = ["git", "-C", str(ROOT), "diff", "--no-ext-diff", "--unified=3"]
    if staged:
        args.append("--cached")
    if relative_path:
        _path, relative = workspace_native._resolve_file(relative_path)
        args.extend(["--", relative])
    else:
        args.append("--")
    try:
        result = subprocess.run(
            args, capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=12, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise CodeStudioError(f"Git diff tidak tersedia ({exc.__class__.__name__}).") from exc
    if result.returncode:
        raise CodeStudioError("Git diff gagal dijalankan.")
    return {
        "diff": (result.stdout or "")[-24_000:],
        "truncated": len(result.stdout or "") > 24_000,
        "staged": bool(staged),
        "path": relative_path or None,
    }
