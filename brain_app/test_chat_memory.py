import sqlite3
import struct
import unittest

import sqlite_vec

from brain_app import chat_memory


class SavedChatMemoryTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.enable_load_extension(True)
        sqlite_vec.load(self.db)
        self.db.enable_load_extension(False)
        self.db.executescript("""
            CREATE TABLE chat_sessions (
                id TEXT PRIMARY KEY,
                owner_id INTEGER NOT NULL,
                title TEXT NOT NULL DEFAULT 'Percakapan baru'
            );
            CREATE TABLE chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('user','assistant')),
                content TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(conversation_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
            );
            CREATE INDEX idx_chat_messages_conversation
                ON chat_messages(conversation_id,id);
        """)
        self.addCleanup(self.db.close)

    def _ensure(self):
        chat_memory.ensure_schema(self.db, 4)

    def test_backfills_existing_conversations_and_finds_answer(self):
        self.db.execute(
            "INSERT INTO chat_sessions(id,owner_id,title) VALUES('old-chat',7,'Diskusi Jepang')"
        )
        self.db.executemany(
            "INSERT INTO chat_messages(conversation_id,role,content) VALUES('old-chat',?,?)",
            [
                ("user", "Siapa Ayumi Hamasaki?"),
                ("assistant", "Ayumi Hamasaki adalah penyanyi dan penulis lagu Jepang."),
                ("user", "Apa album terkenalnya?"),
                ("assistant", "Salah satu album terkenalnya adalah A Best."),
            ],
        )
        self._ensure()
        results = chat_memory.search_text(self.db, "Ayumi Hamasaki", 7)
        self.assertEqual(len(results), 1)
        self.assertIn("penyanyi", results[0]["answer"])
        self.assertEqual(results[0]["conversation_title"], "Diskusi Jepang")
        self.assertTrue(results[0]["exact"])

    def test_new_question_answer_pair_is_indexed_by_sqlite_trigger(self):
        self._ensure()
        self.db.execute(
            "INSERT INTO chat_sessions(id,owner_id,title) VALUES('new-chat',9,'Chat Baru')"
        )
        self.db.execute(
            "INSERT INTO chat_messages(conversation_id,role,content) VALUES('new-chat','user','Apa itu SQLite-Git?')"
        )
        self.db.execute(
            "INSERT INTO chat_messages(conversation_id,role,content) VALUES('new-chat','assistant','SQLite-Git menyimpan snapshot database dalam Git.')"
        )
        results = chat_memory.search_text(self.db, "snapshot database Git", 9)
        self.assertEqual(len(results), 1)
        self.assertIn("snapshot database", results[0]["answer"])

    def test_retry_updates_the_indexed_answer(self):
        self._ensure()
        self.db.execute(
            "INSERT INTO chat_sessions(id,owner_id,title) VALUES('retry-chat',5,'Retry')"
        )
        self.db.execute(
            "INSERT INTO chat_messages(conversation_id,role,content) VALUES('retry-chat','user','Jelaskan WAL')"
        )
        cursor = self.db.execute(
            "INSERT INTO chat_messages(conversation_id,role,content) VALUES('retry-chat','assistant','Jawaban versi lama')"
        )
        answer_id = cursor.lastrowid
        self.db.execute(
            "UPDATE chat_messages SET content='Write-Ahead Logging menyimpan perubahan sebelum checkpoint' WHERE id=?",
            (answer_id,),
        )
        results = chat_memory.search_text(self.db, "Write-Ahead Logging checkpoint", 5)
        self.assertEqual(len(results), 1)
        self.assertIn("checkpoint", results[0]["answer"])

    def test_search_never_returns_another_users_conversation(self):
        self._ensure()
        for conversation, owner in (("user-a", 100), ("user-b", 200)):
            self.db.execute(
                "INSERT INTO chat_sessions(id,owner_id,title) VALUES(?,?,?)",
                (conversation, owner, conversation),
            )
            self.db.execute(
                "INSERT INTO chat_messages(conversation_id,role,content) VALUES(?,'user','Apa itu PostgreSQL?')",
                (conversation,),
            )
            self.db.execute(
                "INSERT INTO chat_messages(conversation_id,role,content) VALUES(?,'assistant','Database PostgreSQL untuk aplikasi.')",
                (conversation,),
            )
        results = chat_memory.search_text(self.db, "PostgreSQL database", 100)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["conversation_title"], "user-a")

    def test_vector_search_uses_the_owner_filter(self):
        self._ensure()
        self.db.execute(
            "INSERT INTO chat_sessions(id,owner_id,title) VALUES('vector-chat',42,'Vector')"
        )
        self.db.execute(
            "INSERT INTO chat_messages(conversation_id,role,content) VALUES('vector-chat','user','Apa itu embeddings?')"
        )
        self.db.execute(
            "INSERT INTO chat_messages(conversation_id,role,content) VALUES('vector-chat','assistant','Embeddings adalah representasi vektor dari teks.')"
        )
        row = self.db.execute("SELECT id FROM chat_answer_memory").fetchone()
        self.db.execute(
            "INSERT INTO chat_answer_memory_vec(rowid,embedding) VALUES(?,?)",
            (row[0], struct.pack("4f", 1.0, 0.0, 0.0, 0.0)),
        )
        results = chat_memory.search_vector(
            self.db, struct.pack("4f", 1.0, 0.0, 0.0, 0.0), 42
        )
        self.assertEqual(len(results), 1)
        self.assertIn("Embeddings", results[0]["answer"])
        self.assertEqual(
            chat_memory.search_vector(
                self.db, struct.pack("4f", 1.0, 0.0, 0.0, 0.0), 999
            ),
            [],
        )

    def test_deleted_conversation_is_removed_from_search_index(self):
        self._ensure()
        self.db.execute(
            "INSERT INTO chat_sessions(id,owner_id,title) VALUES('delete-chat',3,'Delete')"
        )
        self.db.execute(
            "INSERT INTO chat_messages(conversation_id,role,content) VALUES('delete-chat','user','Apa itu NATS messaging?')"
        )
        self.db.execute(
            "INSERT INTO chat_messages(conversation_id,role,content) VALUES('delete-chat','assistant','NATS adalah sistem messaging.')"
        )
        self.db.execute("DELETE FROM chat_sessions WHERE id='delete-chat'")
        self.assertEqual(
            chat_memory.search_text(self.db, "NATS messaging", 3),
            [],
        )

    def test_direct_reuse_is_conservative_and_avoids_time_sensitive_questions(self):
        self._ensure()
        self.assertTrue(chat_memory.has_confident_reuse(
            [{"exact": True, "coverage": 1.0, "jaccard": 1.0}], "Siapa Ayumi Hamasaki?"
        ))
        self.assertFalse(chat_memory.has_confident_reuse(
            [{"exact": False, "coverage": 0.2, "jaccard": 0.1}], "Siapa Ayumi Hamasaki?"
        ))
        self.assertTrue(chat_memory.is_time_sensitive("siapa presiden saat ini"))
        self.assertTrue(chat_memory.is_time_sensitive("latest Ollama release"))
        self.assertFalse(chat_memory.is_time_sensitive("Apa itu SQLite?"))


if __name__ == "__main__":
    unittest.main()
