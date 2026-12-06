"""Local-first workbench services: knowledge, files, skills, system and voice status."""
from __future__ import annotations

import json
import mimetypes
import os
import platform
import shutil
import sqlite3
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any

from .storage import Store


class Workbench:
    def __init__(self, database: str | Path, data_dir: str | Path):
        self.store = Store(database)
        self.data_dir = Path(data_dir).expanduser().resolve()
        self.files_dir = self.data_dir / "files"
        self.skills_dir = self.data_dir / "skills"
        self.files_dir.mkdir(parents=True, exist_ok=True)
        self.skills_dir.mkdir(parents=True, exist_ok=True)
        with self.store.connection() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS knowledge (
                    id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, title TEXT NOT NULL,
                    content TEXT NOT NULL, tags TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE INDEX IF NOT EXISTS idx_knowledge_owner ON knowledge(owner_id,updated_at DESC);
            """)
            try:
                db.executescript("""
                    CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts
                    USING fts5(id UNINDEXED, owner_id UNINDEXED, title, content, tags, tokenize='unicode61');
                    CREATE TRIGGER IF NOT EXISTS knowledge_fts_ai AFTER INSERT ON knowledge BEGIN
                        INSERT INTO knowledge_fts(rowid,id,owner_id,title,content,tags)
                        VALUES(new.rowid,new.id,new.owner_id,new.title,new.content,new.tags);
                    END;
                    CREATE TRIGGER IF NOT EXISTS knowledge_fts_ad AFTER DELETE ON knowledge BEGIN
                        DELETE FROM knowledge_fts WHERE rowid=old.rowid;
                    END;
                    CREATE TRIGGER IF NOT EXISTS knowledge_fts_au AFTER UPDATE ON knowledge BEGIN
                        DELETE FROM knowledge_fts WHERE rowid=old.rowid;
                        INSERT INTO knowledge_fts(rowid,id,owner_id,title,content,tags)
                        VALUES(new.rowid,new.id,new.owner_id,new.title,new.content,new.tags);
                    END;
                    INSERT INTO knowledge_fts(rowid,id,owner_id,title,content,tags)
                    SELECT k.rowid,k.id,k.owner_id,k.title,k.content,k.tags FROM knowledge k
                    WHERE NOT EXISTS (SELECT 1 FROM knowledge_fts f WHERE f.rowid=k.rowid);
                """)
            except sqlite3.OperationalError:
                # SQLite builds without FTS5 keep the tested LIKE-search fallback.
                pass

    def add_knowledge(self, owner: str, title: str, content: str, tags: list[str] | None = None):
        if not isinstance(title, str) or not title.strip() or not isinstance(content, str) or not content.strip():
            raise ValueError("Judul dan isi pengetahuan wajib diisi.")
        if len(title) > 200 or len(content) > 200000:
            raise ValueError("Judul maksimal 200 karakter dan isi maksimal 200.000 karakter.")
        if tags is None:
            tags = []
        if not isinstance(tags, list):
            raise ValueError("Tags harus berupa daftar.")
        clean_tags = [str(t)[:40] for t in tags[:20]]
        item_id = uuid.uuid4().hex
        with self.store.connection() as db:
            db.execute("INSERT INTO knowledge(id,owner_id,title,content,tags) VALUES(?,?,?,?,?)",
                       (item_id, str(owner), title.strip(), content, json.dumps(clean_tags)))
        return item_id

    def list_knowledge(self, owner: str):
        with self.store.connection() as db:
            rows = db.execute(
                "SELECT id,title,substr(content,1,260) AS excerpt,tags,created_at,updated_at "
                "FROM knowledge WHERE owner_id=? ORDER BY updated_at DESC", (str(owner),)
            ).fetchall()
            return [{**dict(r), "tags": json.loads(r["tags"])} for r in rows]

    def search_knowledge(self, owner: str, query: str, limit: int = 10):
        if not isinstance(query, str):
            return []
        terms = [x for x in query.strip().split() if len(x) > 1][:8]
        if not terms:
            return []
        try:
            bounded_limit = max(1, min(int(limit), 30))
        except (TypeError, ValueError):
            bounded_limit = 10
        fts_query = " AND ".join('"' + term.replace('"', '""') + '"' for term in terms)
        with self.store.connection() as db:
            try:
                rows = db.execute(
                    "SELECT id,title,substr(content,1,1200) AS content FROM knowledge_fts "
                    "WHERE knowledge_fts MATCH ? AND owner_id=? ORDER BY rank LIMIT ?",
                    (fts_query, str(owner), bounded_limit),
                ).fetchall()
                return [dict(r) for r in rows]
            except sqlite3.OperationalError:
                where = " AND ".join(["(title LIKE ? OR content LIKE ? OR tags LIKE ?)"] * len(terms))
                args = []
                for term in terms:
                    pattern = "%" + term.replace("%", "").replace("_", "") + "%"
                    args.extend([pattern, pattern, pattern])
                args.extend([str(owner), bounded_limit])
                rows = db.execute(
                    f"SELECT id,title,substr(content,1,1200) AS content FROM knowledge WHERE {where} AND owner_id=? ORDER BY updated_at DESC LIMIT ?",
                    args,
                ).fetchall()
                return [dict(r) for r in rows]

    def delete_knowledge(self, owner: str, item_id: str):
        with self.store.connection() as db:
            cur = db.execute("DELETE FROM knowledge WHERE id=? AND owner_id=?", (item_id, str(owner)))
            return cur.rowcount == 1

    @staticmethod
    def _owner_dir(root: Path, owner: str) -> Path:
        safe = "".join(ch if ch.isalnum() or ch in "_.-" else "_" for ch in str(owner))
        if safe in {"", ".", ".."}:
            raise ValueError("Identitas pemilik tidak valid.")
        target = root / safe
        if target.is_symlink():
            raise ValueError("Direktori vault tidak boleh berupa symlink.")
        target.mkdir(parents=True, exist_ok=True)
        if target.is_symlink():
            raise ValueError("Direktori vault tidak boleh berupa symlink.")
        return target.resolve()

    def list_files(self, owner: str):
        root = self._owner_dir(self.files_dir, owner)
        items = []
        for path in sorted(root.iterdir()):
            if path.is_file() and not path.is_symlink():
                stat = path.stat()
                items.append({"name": path.name, "size": stat.st_size,
                              "modified": int(stat.st_mtime),
                              "is_text": path.suffix.lower() in {
                                  ".txt", ".md", ".rst", ".json", ".yaml", ".yml",
                                  ".py", ".js", ".mjs", ".html", ".css", ".sh",
                                  ".conf", ".ini", ".csv", ".log", ".toml", ".xml",
                              },
                              "content_type": mimetypes.guess_type(path.name)[0] or "application/octet-stream"})
        return items

    def write_file(self, owner: str, name: str, content: str):
        if not isinstance(name, str) or name in {"", ".", ".."} or Path(name).name != name or chr(92) in name or len(name) > 120:
            raise ValueError("Nama file tidak valid.")
        if not isinstance(content, str) or len(content.encode("utf-8")) > 2_000_000:
            raise ValueError("Isi file maksimal 2 MB.")
        root = self._owner_dir(self.files_dir, owner)
        candidate = root / name
        if candidate.is_symlink():
            raise ValueError("File symlink tidak diizinkan.")
        target = candidate.resolve()
        if target.parent != root:
            raise ValueError("Path file di luar vault tidak diizinkan.")
        temp = root / ("." + name + "." + uuid.uuid4().hex + ".tmp")
        try:
            with temp.open("x", encoding="utf-8") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, target)
        finally:
            try:
                temp.unlink()
            except FileNotFoundError:
                pass
        return {"name": target.name, "size": target.stat().st_size}

    def save_upload(self, owner: str, upload, max_bytes: int = 20_000_000):
        name = getattr(upload, "name", "")
        if (not isinstance(name, str) or name in {"", ".", ".."} or
                Path(name).name != name or "/" in name or chr(92) in name or len(name) > 180):
            raise ValueError("Nama file upload tidak valid.")
        if int(getattr(upload, "size", 0) or 0) <= 0 or int(upload.size) > max_bytes:
            raise ValueError("Ukuran file harus antara 1 byte dan 20 MB.")
        root = self._owner_dir(self.files_dir, owner)
        target = root / name
        if target.exists() or target.is_symlink():
            raise FileExistsError("Nama file sudah ada di vault.")
        temp = root / ("." + uuid.uuid4().hex + ".upload")
        total = 0
        try:
            with temp.open("xb") as stream:
                for chunk in upload.chunks():
                    total += len(chunk)
                    if total > max_bytes:
                        raise ValueError("Ukuran upload melebihi 20 MB.")
                    stream.write(chunk)
                stream.flush()
                os.fsync(stream.fileno())
            if total <= 0:
                raise ValueError("File upload kosong.")
            os.link(temp, target)
            temp.unlink()
        finally:
            try:
                temp.unlink()
            except FileNotFoundError:
                pass
        return {"name": name, "size": total,
                "content_type": mimetypes.guess_type(name)[0] or "application/octet-stream"}

    def download_file(self, owner: str, name: str) -> Path:
        if not isinstance(name, str) or Path(name).name != name or "/" in name or chr(92) in name:
            raise ValueError("Nama file tidak valid.")
        root = self._owner_dir(self.files_dir, owner)
        candidate = root / name
        if candidate.is_symlink():
            raise LookupError("File tidak ditemukan.")
        target = candidate.resolve()
        if target.parent != root or not target.is_file():
            raise LookupError("File tidak ditemukan.")
        return target

    def read_file(self, owner: str, name: str):
        if not isinstance(name, str) or Path(name).name != name or chr(92) in name:
            raise ValueError("Nama file tidak valid.")
        root = self._owner_dir(self.files_dir, owner)
        candidate = root / name
        if candidate.is_symlink():
            raise LookupError("File tidak ditemukan.")
        target = candidate.resolve()
        if target.parent != root or not target.is_file():
            raise LookupError("File tidak ditemukan.")
        if target.stat().st_size > 2_000_000:
            raise ValueError("File terlalu besar untuk ditampilkan.")
        return target.read_text(encoding="utf-8")

    def delete_file(self, owner: str, name: str):
        if not isinstance(name, str) or Path(name).name != name:
            raise ValueError("Nama file tidak valid.")
        root = self._owner_dir(self.files_dir, owner)
        candidate = root / name
        if candidate.is_symlink():
            raise LookupError("File tidak ditemukan.")
        target = candidate.resolve()
        if target.parent != root or not target.is_file():
            raise LookupError("File tidak ditemukan.")
        target.unlink()
        return True

    def _skill_dir(self, owner: str) -> Path:
        target = self.skills_root / self._safe_owner(owner)
        if target.is_symlink():
            raise ValueError("Direktori skill tidak boleh berupa symlink.")
        target.mkdir(parents=True, exist_ok=True)
        return target.resolve()

    def list_skills(self, owner: str):
        items = []
        for path in sorted(self._skill_dir(owner).glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(data, dict) and isinstance(data.get("name"), str):
                    items.append(data)
            except (OSError, json.JSONDecodeError):
                continue
        return items

    def save_skill(self, owner: str, name: str, description: str, prompt: str):
        if not isinstance(name, str) or not name.strip() or len(name) > 80:
            raise ValueError("Nama skill wajib diisi (maksimal 80 karakter).")
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 20000:
            raise ValueError("Prompt skill wajib diisi (maksimal 20.000 karakter).")
        slug = "".join(ch.lower() if ch.isalnum() else "-" for ch in name).strip("-")
        if not slug:
            raise ValueError("Nama skill tidak valid.")
        payload = {"name": name.strip(), "description": str(description)[:500],
                   "prompt": prompt, "updated_at": int(time.time())}
        path = self._skill_dir(owner) / (slug + ".json")
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, path)
        return payload

    def get_skill(self, owner: str, name: str) -> dict:
        slug = "".join(ch.lower() if ch.isalnum() else "-" for ch in str(name)).strip("-")
        path = self._skill_dir(owner) / (slug + ".json")
        if not path.is_file() or path.is_symlink():
            raise LookupError("Skill tidak ditemukan.")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raise LookupError("Skill tidak dapat dibaca.") from None
        if not isinstance(data, dict) or not isinstance(data.get("prompt"), str):
            raise LookupError("Definisi skill tidak valid.")
        return data

    def delete_skill(self, owner: str, name: str):
        slug = "".join(ch.lower() if ch.isalnum() else "-" for ch in str(name)).strip("-")
        path = self._skill_dir(owner) / (slug + ".json")
        if not path.is_file():
            raise LookupError("Skill tidak ditemukan.")
        path.unlink()
        return True

    def system_status(self):
        return {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "cpu_count": os.cpu_count(),
            "memory": self._memory_status(),
            "disk": shutil.disk_usage(self.data_dir)._asdict(),
            "tools": {name: shutil.which(name) for name in ("ollama", "piper", "whisper", "ffmpeg", "vulkaninfo")},
            "data_dir": str(self.data_dir),
        }

    @staticmethod
    def _memory_status():
        try:
            for line in Path("/proc/meminfo").read_text().splitlines():
                if line.startswith(("MemTotal:", "MemAvailable:")):
                    key, value = line.split(":", 1)
                    if key == "MemTotal":
                        total = int(value.split()[0]) * 1024
                    else:
                        available = int(value.split()[0]) * 1024
            return {"total": total, "available": available}
        except (OSError, ValueError, UnboundLocalError):
            return None

    def voice_status(self):
        piper = shutil.which("piper")
        whisper = shutil.which("whisper") or shutil.which("whisper-cli")
        return {
            "tts": {"available": bool(piper), "engine": "Piper" if piper else None,
                    "executable": piper, "configured_model": bool(os.getenv("SIFO_PIPER_MODEL"))},
            "stt": {"available": bool(whisper), "engine": "Whisper" if whisper else None,
                    "executable": whisper, "configured_model": bool(os.getenv("SIFO_WHISPER_MODEL"))},
            "note": "Status menunjukkan executable dan konfigurasi lokal; belum membuktikan model dapat melakukan inferensi.",
        }
