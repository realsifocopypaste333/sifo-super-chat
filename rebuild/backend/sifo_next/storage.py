"""SQLite persistence isolated from the legacy SIFO database."""
from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any


class Store:
    def __init__(self, database: str | Path):
        self.database = str(database)
        Path(self.database).parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.database, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA busy_timeout=15000")
        return db

    @contextmanager
    def connection(self):
        db = self.connect()
        try:
            with db:
                yield db
        finally:
            db.close()

    def initialize(self) -> None:
        with self.connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    owner_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
                    role TEXT NOT NULL CHECK(role IN ('system','user','assistant')),
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE INDEX IF NOT EXISTS idx_conversations_owner_updated
                    ON conversations(owner_id, updated_at DESC);
                CREATE INDEX IF NOT EXISTS idx_messages_conversation
                    ON messages(conversation_id, id);
            """)

    def create_conversation(self, owner_id: str, title: str) -> str:
        if not owner_id or not title.strip():
            raise ValueError("owner_id dan title wajib diisi.")
        conversation_id = uuid.uuid4().hex
        with self.connection() as db:
            db.execute("INSERT INTO conversations(id,owner_id,title) VALUES(?,?,?)",
                       (conversation_id, str(owner_id), title.strip()[:160]))
        return conversation_id

    def add_message(self, owner_id: str, conversation_id: str, role: str, content: str) -> int:
        if role not in {"system", "user", "assistant"} or not isinstance(content, str) or not content.strip():
            raise ValueError("Pesan atau role tidak valid.")
        with self.connection() as db:
            row = db.execute("SELECT id FROM conversations WHERE id=? AND owner_id=?",
                             (conversation_id, str(owner_id))).fetchone()
            if row is None:
                raise LookupError("Percakapan tidak ditemukan.")
            cur = db.execute("INSERT INTO messages(conversation_id,role,content) VALUES(?,?,?)",
                             (conversation_id, role, content))
            db.execute("UPDATE conversations SET updated_at=CURRENT_TIMESTAMP WHERE id=?",
                       (conversation_id,))
            return int(cur.lastrowid)

    def history(self, owner_id: str, conversation_id: str) -> list[dict[str, Any]]:
        with self.connection() as db:
            row = db.execute("SELECT id FROM conversations WHERE id=? AND owner_id=?",
                             (conversation_id, str(owner_id))).fetchone()
            if row is None:
                raise LookupError("Percakapan tidak ditemukan.")
            rows = db.execute(
                "SELECT role,content,created_at FROM messages WHERE conversation_id=? ORDER BY id",
                (conversation_id,),
            ).fetchall()
            return [dict(item) for item in rows]

    def list_conversations(self, owner_id: str) -> list[dict[str, Any]]:
        with self.connection() as db:
            rows = db.execute(
                """SELECT c.id,c.title,c.created_at,c.updated_at,
                          COUNT(m.id) AS message_count
                   FROM conversations c LEFT JOIN messages m ON m.conversation_id=c.id
                   WHERE c.owner_id=? GROUP BY c.id ORDER BY c.updated_at DESC""",
                (str(owner_id),),
            ).fetchall()
            return [dict(item) for item in rows]

    def delete_conversation(self, owner_id: str, conversation_id: str) -> bool:
        with self.connection() as db:
            cur = db.execute("DELETE FROM conversations WHERE id=? AND owner_id=?",
                             (conversation_id, str(owner_id)))
            return cur.rowcount == 1
