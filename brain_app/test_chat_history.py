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
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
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
        request.user = SimpleNamespace(id=user_id, is_authenticated=True)
        return request

    def test_deleting_chat_keeps_knowledge_base_records(self):
        with patch("brain_app.views.get_db", side_effect=self.connect):
            response = views.api_chat_conversation_delete(self.request(7), "owned-chat")
        self.assertEqual(response.status_code, 200)
        with self.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM chat_sessions").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM chat_messages").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT teks FROM catatan WHERE id=1").fetchone()[0], "Tetap ada")
            self.assertEqual(db.execute("SELECT cabang FROM mind_map WHERE id=1").fetchone()[0], "Konsep B")

    def test_user_cannot_delete_another_users_chat(self):
        with patch("brain_app.views.get_db", side_effect=self.connect):
            response = views.api_chat_conversation_delete(self.request(8), "owned-chat")
        self.assertEqual(response.status_code, 404)
        with self.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM chat_sessions").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM chat_messages").fetchone()[0], 1)
