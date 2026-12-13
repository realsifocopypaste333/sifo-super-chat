import json
import sqlite3
import tempfile
from pathlib import Path
from urllib.parse import urlencode
from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory, SimpleTestCase

from brain_app import views


class LocalAnonymousChatHistoryTests(SimpleTestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.db_path = Path(self.temp_dir.name) / "chat.sqlite3"
        self.factory = RequestFactory()
        with self._connect() as db:
            db.executescript(
                """
                CREATE TABLE chat_sessions (
                    id TEXT PRIMARY KEY,
                    owner_id INTEGER NOT NULL,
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
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE chat_context_state (
                    conversation_id TEXT PRIMARY KEY,
                    summary TEXT NOT NULL DEFAULT '',
                    through_message_id INTEGER NOT NULL DEFAULT 0,
                    last_stats_json TEXT NOT NULL DEFAULT '{}',
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                """
            )

    def _connect(self):
        return sqlite3.connect(self.db_path, timeout=5)

    def _local_request(self, path, data=None):
        request = self.factory.post(
            path,
            urlencode(data or {}, doseq=True),
            content_type="application/x-www-form-urlencoded",
            HTTP_HOST="127.0.0.1:7779",
            REMOTE_ADDR="127.0.0.1",
        )
        request.user = AnonymousUser()
        return request

    def test_passwordless_loopback_chat_is_saved_and_retrievable(self):
        request = self._local_request(
            "/api/chat/upload/",
            {
                "message": "Siapa Ayumi Hamasaki?",
                "language": "id",
                "request_id": "local-anonymous-chat-1",
            },
        )
        self.assertEqual(request.POST.get("message"), "Siapa Ayumi Hamasaki?")
        model_result = {
            "jawaban": "Ayumi Hamasaki adalah penyanyi J-pop asal Jepang.",
            "otak": "custom_openai:test-model",
            "compression": {},
            "gpu": None,
            "_compression_state": None,
        }
        with patch("brain_app.views.get_db", side_effect=self._connect), \
             patch("brain_app.views.proses_chat_ai", return_value=model_result), \
             patch("brain_app.views._require_full_vulkan_gpu", return_value=None), \
             patch("brain_app.views.ollama_request_scope") as request_scope:
            response = views.api_chat_upload(request)

        self.assertEqual(response.status_code, 200, response.content.decode("utf-8"))
        payload = json.loads(response.content)
        self.assertEqual(payload.get("otak"), "custom_openai:test-model", payload)
        request_scope.assert_called_once_with(0, "local-anonymous-chat-1")
        self.assertIn("conversation_id", payload)

        with self._connect() as db:
            session = db.execute(
                "SELECT owner_id, title FROM chat_sessions WHERE id=?",
                (payload["conversation_id"],),
            ).fetchone()
            messages = db.execute(
                "SELECT role, content FROM chat_messages WHERE conversation_id=? ORDER BY id",
                (payload["conversation_id"],),
            ).fetchall()

        self.assertEqual(session[0], 0)
        self.assertEqual(session[1], "Siapa Ayumi Hamasaki?")
        self.assertEqual(
            [row[0] for row in messages],
            ["user", "assistant"],
        )
        self.assertEqual(messages[-1][1], model_result["jawaban"])

        history_request = self.factory.get(
            "/api/chat/history/",
            HTTP_HOST="127.0.0.1:7779",
            REMOTE_ADDR="127.0.0.1",
        )
        history_request.user = AnonymousUser()
        with patch("brain_app.views.get_db", side_effect=self._connect):
            history_response = views.api_chat_history(history_request)

        self.assertEqual(history_response.status_code, 200)
        history = json.loads(history_response.content)["conversations"]
        self.assertEqual([item["id"] for item in history], [payload["conversation_id"]])

    def test_local_history_reads_the_only_legacy_account_owner_without_migrating_local_rows(self):
        with self._connect() as db:
            db.execute(
                "INSERT INTO chat_sessions(id, owner_id, title) VALUES(?,?,?)",
                ("legacy-session", 42, "Riwayat lama"),
            )
            db.execute(
                "INSERT INTO chat_sessions(id, owner_id, title) VALUES(?,?,?)",
                ("local-session", 0, "Chat lokal baru"),
            )
            db.execute(
                "INSERT INTO chat_messages(conversation_id, role, content) VALUES(?,?,?)",
                ("legacy-session", "user", "Pesan lama"),
            )
            db.execute(
                "INSERT INTO chat_messages(conversation_id, role, content) VALUES(?,?,?)",
                ("legacy-session", "assistant", "Jawaban lama"),
            )

        request = self.factory.get(
            "/api/chat/history/",
            HTTP_HOST="127.0.0.1:7779",
            REMOTE_ADDR="127.0.0.1",
        )
        request.user = AnonymousUser()

        with patch("brain_app.views.get_db", side_effect=self._connect):
            response = views.api_chat_history(request)

        self.assertEqual(response.status_code, 200, response.content.decode("utf-8"))
        conversations = json.loads(response.content)["conversations"]
        self.assertEqual(
            {item["id"] for item in conversations},
            {"legacy-session", "local-session"},
        )
        with self._connect() as db:
            owners = db.execute(
                "SELECT DISTINCT owner_id FROM chat_sessions ORDER BY owner_id"
            ).fetchall()
        # Legacy account sessions remain under their original owner, while
        # owner-0 local sessions remain intact and visible to loopback requests.
        self.assertEqual(owners, [(0,), (42,)])

        detail_request = self.factory.get(
            "/api/chat/history/legacy-session/",
            HTTP_HOST="127.0.0.1:7779",
            REMOTE_ADDR="127.0.0.1",
        )
        detail_request.user = AnonymousUser()
        with patch("brain_app.views.get_db", side_effect=self._connect):
            detail_response = views.api_chat_conversation_detail(
                detail_request, "legacy-session"
            )
        self.assertEqual(detail_response.status_code, 200)
        detail = json.loads(detail_response.content)
        self.assertEqual(
            [message["content"] for message in detail["messages"]],
            ["Pesan lama", "Jawaban lama"],
        )

    def test_multiple_legacy_accounts_are_never_merged_for_anonymous_local_access(self):
        with self._connect() as db:
            db.executemany(
                "INSERT INTO chat_sessions(id, owner_id, title) VALUES(?,?,?)",
                [
                    ("account-a", 42, "A"),
                    ("account-b", 84, "B"),
                    ("local-only", 0, "Local"),
                ],
            )

        request = self._local_request("/api/chat/history/")
        with patch("brain_app.views.get_db", side_effect=self._connect):
            owner_id = views._chat_owner_id(request)

        self.assertEqual(owner_id, 0)
        with self._connect() as db:
            owners = db.execute(
                "SELECT id, owner_id FROM chat_sessions ORDER BY id"
            ).fetchall()
        self.assertEqual(
            owners,
            [("account-a", 42), ("account-b", 84), ("local-only", 0)],
        )

    def test_remote_anonymous_chat_still_requires_login(self):
        request = self.factory.post(
            "/api/chat/upload/",
            {"message": "Hello", "request_id": "remote-anonymous"},
            content_type="application/x-www-form-urlencoded",
            HTTP_HOST="sifo.example",
            REMOTE_ADDR="198.51.100.10",
        )
        request.user = AnonymousUser()

        response = views.api_chat_upload(request)

        self.assertEqual(response.status_code, 401)

    def test_authenticated_user_keeps_separate_chat_owner(self):
        request = self.factory.get(
            "/api/chat/history/",
            HTTP_HOST="sifo.example",
            REMOTE_ADDR="198.51.100.10",
        )
        request.user = type(
            "AuthenticatedUser",
            (),
            {"is_authenticated": True, "pk": 42},
        )()

        self.assertEqual(views._chat_owner_id(request), 42)
