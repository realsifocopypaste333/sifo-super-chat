import sqlite3
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django.test import RequestFactory, SimpleTestCase

from brain_app import views


class ChatHistoryDeletionTests(SimpleTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db_path = Path(self.temp.name) / "chat-test.sqlite3"
        with self.connect() as db:
            db.executescript("""
                PRAGMA foreign_keys=ON;
                CREATE TABLE chat_sessions (
                    id TEXT PRIMARY KEY, owner_id INTEGER NOT NULL,
                    title TEXT NOT NULL DEFAULT 'Percakapan baru',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    archived_at TIMESTAMP
                );
                CREATE TABLE chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('user','assistant')),
                    content TEXT NOT NULL DEFAULT '',
                    attachment_name TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(conversation_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
                );
                CREATE TABLE catatan (id INTEGER PRIMARY KEY, judul TEXT, teks TEXT);
                CREATE TABLE mind_map (id INTEGER PRIMARY KEY, induk TEXT, cabang TEXT);
                INSERT INTO chat_sessions(id,owner_id,title) VALUES('owned-chat',7,'Diskusi');
                INSERT INTO chat_messages(conversation_id,role,content)
                    VALUES('owned-chat','user','Pertanyaan');
                INSERT INTO catatan(id,judul,teks) VALUES(1,'Pengetahuan penting','Tetap ada');
                INSERT INTO mind_map(id,induk,cabang) VALUES(1,'Konsep A','Konsep B');
            """)

    def connect(self):
        db = sqlite3.connect(self.db_path)
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def request(self, user_id):
        request = RequestFactory().delete("/api/chat/history/owned-chat/delete/")
        request.user = SimpleNamespace(pk=user_id, is_authenticated=True)
        return request

    def test_archiving_chat_hides_it_but_preserves_transcript_and_knowledge(self):
        with self.connect() as db:
            db.execute(
                "INSERT INTO chat_messages(conversation_id,role,content) VALUES(?,?,?)",
                ("owned-chat", "assistant", "Jawaban harus tetap tersimpan."),
            )
        with patch("brain_app.views.get_db", side_effect=self.connect):
            response = views.api_chat_conversation_delete(self.request(7), "owned-chat")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(__import__("json").loads(response.content)["data_preserved"])
        with self.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM chat_sessions").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM chat_messages").fetchone()[0], 2)
            self.assertIsNotNone(db.execute(
                "SELECT archived_at FROM chat_sessions WHERE id='owned-chat'"
            ).fetchone()[0])
            self.assertEqual(db.execute("SELECT teks FROM catatan WHERE id=1").fetchone()[0], "Tetap ada")
            self.assertEqual(db.execute("SELECT cabang FROM mind_map WHERE id=1").fetchone()[0], "Konsep B")

        history_request = RequestFactory().get("/api/chat/history/")
        history_request.user = SimpleNamespace(pk=7, is_authenticated=True)
        with patch("brain_app.views.get_db", side_effect=self.connect):
            history = views.api_chat_history(history_request)
        self.assertEqual(__import__("json").loads(history.content)["conversations"], [])

        archived_request = RequestFactory().get("/api/chat/history/archived/")
        archived_request.user = SimpleNamespace(pk=7, is_authenticated=True)
        with patch("brain_app.views.get_db", side_effect=self.connect):
            archived = views.api_chat_archived_history(archived_request)
        self.assertEqual(len(__import__("json").loads(archived.content)["conversations"]), 1)

    def test_shared_knowledge_endpoint_exposes_only_answer_records_to_any_user(self):
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE chat_shared_answer_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_memory_id INTEGER NOT NULL UNIQUE,
                    topic TEXT NOT NULL DEFAULT '',
                    answer TEXT NOT NULL DEFAULT '',
                    answered_at TEXT,
                    embedded_at TEXT,
                    eligible INTEGER NOT NULL DEFAULT 1
                );
                CREATE VIRTUAL TABLE chat_shared_answer_fts USING fts5(
                    topic, answer,
                    content='chat_shared_answer_memory',
                    content_rowid='id'
                );
                INSERT INTO chat_shared_answer_memory(
                    source_memory_id,topic,answer,answered_at,eligible
                ) VALUES(
                    55,'Apa itu SQLite?','SQLite adalah basis data embedded.','2026-12-12',1
                );
                INSERT INTO chat_shared_answer_fts(rowid,topic,answer)
                SELECT id,topic,answer FROM chat_shared_answer_memory;
            """)

        request = RequestFactory().get("/api/chat/knowledge/shared/?q=SQLite")
        request.user = SimpleNamespace(pk=999, is_authenticated=True)
        with patch("brain_app.views.get_db", side_effect=self.connect):
            response = views.api_chat_shared_knowledge(request)

        self.assertEqual(response.status_code, 200)
        payload = __import__("json").loads(response.content)
        self.assertEqual(payload["scope"], "all_users")
        self.assertFalse(payload["full_transcripts_exposed"])
        self.assertEqual(len(payload["knowledge"]), 1)
        self.assertEqual(payload["knowledge"][0]["topic"], "Apa itu SQLite?")
        self.assertNotIn("conversation_id", payload["knowledge"][0])
        self.assertNotIn("owner_id", payload["knowledge"][0])

    def test_archived_chat_can_be_restored_without_losing_messages(self):
        with patch("brain_app.views.get_db", side_effect=self.connect):
            views.api_chat_conversation_delete(self.request(7), "owned-chat")
            request = RequestFactory().post("/api/chat/history/owned-chat/restore/")
            request.user = SimpleNamespace(pk=7, is_authenticated=True)
            response = views.api_chat_conversation_restore(request, "owned-chat")
        self.assertEqual(response.status_code, 200)
        with self.connect() as db:
            self.assertIsNone(db.execute(
                "SELECT archived_at FROM chat_sessions WHERE id='owned-chat'"
            ).fetchone()[0])
            self.assertEqual(db.execute("SELECT COUNT(*) FROM chat_messages").fetchone()[0], 1)

    def test_user_cannot_archive_another_users_chat(self):
        with patch("brain_app.views.get_db", side_effect=self.connect):
            response = views.api_chat_conversation_delete(self.request(8), "owned-chat")
        self.assertEqual(response.status_code, 404)
        with self.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM chat_sessions").fetchone()[0], 1)
            self.assertIsNone(db.execute(
                "SELECT archived_at FROM chat_sessions WHERE id='owned-chat'"
            ).fetchone()[0])
            self.assertEqual(db.execute("SELECT COUNT(*) FROM chat_messages").fetchone()[0], 1)
