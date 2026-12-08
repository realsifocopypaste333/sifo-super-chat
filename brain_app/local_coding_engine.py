"""Deterministic, offline-first source checks for SIFO Code Studio.

This module never calls an AI provider, installs dependencies, executes project
code, or modifies source files. It performs bounded syntax/format diagnostics.
Run with: python -m brain_app.local_coding_engine
"""
from __future__ import annotations

import ast
import json
import os
import yaml
import sys
try:
    import tomllib
except ImportError:  # Python 3.10 and older
    try:
        import tomli as tomllib
    except ImportError:
        tomllib = None
from pathlib import Path

from django.conf import settings

MAX_FILES = 800
MAX_FILE_BYTES = 512_000
MAX_TOTAL_BYTES = 32 * 1024 * 1024
BLOCKED_DIRS = {
    ".git", ".hg", ".svn", ".venv", "venv", "__pycache__", "node_modules",
    "vaults", "models", "uploads", "media", "dist", "build", "coverage",
    ".tox", ".mypy_cache", ".pytest_cache", ".next", ".cache",
}
BLOCKED_FILES = {
    ".env", ".secret_key", "brain.db", "brain.db-wal", "brain.db-shm",
    "db.sqlite3", "db.sqlite3-wal", "db.sqlite3-shm",
}
TEXT_EXTENSIONS = {
    ".py", ".pyi", ".json", ".toml", ".xml", ".js", ".jsx", ".mjs",
    ".cjs", ".ts", ".tsx", ".html", ".htm", ".css", ".scss", ".md",
    ".yaml", ".yml", ".sh", ".bash", ".sql",
}


def _files(root: Path):
    count = total = 0
    for current, dirs, names in os.walk(root, topdown=True, followlinks=False):
        base = Path(current)
        dirs[:] = sorted(
            name for name in dirs
            if name not in BLOCKED_DIRS and not (base / name).is_symlink()
        )
        for name in sorted(names):
            path = base / name
            if path.is_symlink() or name in BLOCKED_FILES or (name.startswith(".env.") and name != ".env.example"):
                continue
            if path.suffix.lower() not in TEXT_EXTENSIONS:
                continue
            try:
                size = path.stat().st_size
                if size > MAX_FILE_BYTES:
                    continue
            except OSError:
                continue
            count += 1
            total += size
            if count > MAX_FILES or total > MAX_TOTAL_BYTES:
                return
            yield path


def analyze_workspace(root: Path | None = None) -> dict:
    """Run bounded, deterministic checks; no network, AI, shell, or writes."""
    root = Path(root or settings.BASE_DIR).resolve()
    findings = []
    scanned = 0
    skipped = 0

    def add(path: Path, line: int, severity: str, code: str, message: str):
        try:
            relative = path.relative_to(root).as_posix()
        except ValueError:
            return
        findings.append({
            "path": relative, "line": line, "severity": severity,
            "code": code, "message": message,
        })

    for path in _files(root):
        scanned += 1
        try:
            raw = path.read_bytes()
            source = raw.decode("utf-8")
        except (OSError, UnicodeError):
            skipped += 1
            continue

        lines = source.splitlines()
        for number, line in enumerate(lines, 1):
            if line.rstrip(" \\t") != line:
                add(path, number, "warning", "trailing-whitespace", "Baris memiliki spasi/tab di akhir.")

        if raw and not raw.endswith(b"\n"):
            add(path, max(1, len(lines)), "warning", "missing-final-newline", "File belum diakhiri newline.")

        suffix = path.suffix.lower()
        try:
            if suffix in {".py", ".pyi"}:
                ast.parse(source, filename=str(path))
            elif suffix == ".json":
                json.loads(source)
            elif suffix == ".toml":
                if tomllib is None:
                    add(
                        path, 1, "warning", "toml-parser-unavailable",
                        "Validasi TOML dilewati: gunakan Python 3.11+ atau pasang paket tomli.",
                    )
                else:
                    tomllib.loads(source)
            elif suffix in {".yaml", ".yml"}:
                yaml.safe_load(source)
            elif suffix == ".xml":
                import xml.etree.ElementTree as ET
                ET.fromstring(source)
        except (SyntaxError, ValueError, TypeError, yaml.YAMLError) as exc:
            line = getattr(exc, "lineno", None) or 1
            message = getattr(exc, "msg", None) or str(exc)
            add(path, line, "error", "syntax-error", str(message)[:500])

    findings.sort(key=lambda item: (item["severity"] != "error", item["path"], item["line"], item["code"]))
    errors = sum(item["severity"] == "error" for item in findings)
    warnings = sum(item["severity"] == "warning" for item in findings)
    return {
        "engine": "SIFO Local Coding Engine",
        "mode": "offline-deterministic",
        "ai_calls": 0,
        "files_scanned": scanned,
        "files_skipped": skipped,
        "errors": errors,
        "warnings": warnings,
        "status": "failed" if errors else "passed",
        "findings": findings[:2000],
        "truncated": len(findings) > 2000,
        "safe_to_autofix": [],
        "note": "Analisis hanya membaca source. Tidak ada file yang diubah atau kode proyek yang dieksekusi.",
    }


def main() -> int:
    result = analyze_workspace()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
