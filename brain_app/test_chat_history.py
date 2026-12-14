import sqlite3
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django.test import RequestFactory, SimpleTestCase

from brain_app import views



class ChatUploadNetworkRecoveryTests(SimpleTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db_path = Path(self.temp.name) / "chat-recovery.sqlite3"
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
                CREATE TABLE chat_context_state (
                    conversation_id TEXT PRIMARY KEY,
                    summary TEXT NOT NULL DEFAULT '',
                    through_message_id INTEGER NOT NULL DEFAULT 0,
                    last_stats_json TEXT NOT NULL DEFAULT '{}',
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(conversation_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
                );
            """)

    def connect(self):
        db = sqlite3.connect(self.db_path)
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def request(self, conversation_id, message, request_id, retry=False, retry_of_request_id=""):
        data = {
            "message": message,
            "language": "en",
            "request_id": request_id,
            "conversation_id": conversation_id,
        }
        if retry:
            data["retry"] = "1"
            data["retry_of_request_id"] = retry_of_request_id
        request = RequestFactory().post("/api/chat/upload/", data)
        request.user = SimpleNamespace(pk=7, is_authenticated=True)
        return request

    def successful_result(self, answer):
        return {
            "jawaban": answer,
            "otak": "ollama:test",
            "jejak": [],
            "belajar": {"ok": False},
            "gpu": None,
            "compression": {},
            "_compression_state": {"summary": "", "through_message_id": 0},
        }

    def messages(self, conversation_id):
        with self.connect() as db:
            return db.execute(
                "SELECT id, role, content FROM chat_messages WHERE conversation_id=? ORDER BY id",
                (conversation_id,),
            ).fetchall()

    def test_new_turn_is_persisted_before_model_generation_and_completed_in_place(self):
        conversation_id = "a" * 32
        request_id = "initial-request-001"

        def generate(*args, **kwargs):
            rows = self.messages(conversation_id)
            self.assertEqual([row[1] for row in rows], ["user", "assistant"])
            self.assertEqual(rows[0][2], "Who is HYDE?")
            self.assertEqual(rows[1][2], views.CHAT_PENDING_EN)
            return self.successful_result("HYDE is a Japanese rock vocalist.")

        with patch("brain_app.views.get_db", side_effect=self.connect), \
             patch("brain_app.views.proses_chat_ai", side_effect=generate), \
             patch("brain_app.views._require_full_vulkan_gpu", return_value=None), \
             patch("brain_app.chat_memory.sync_shared_answer_for_assistant", return_value=True):
            response = views.api_chat_upload(
                self.request(conversation_id, "Who is HYDE?", request_id)
            )

        self.assertEqual(response.status_code, 200)
        payload = __import__("json").loads(response.content)
        self.assertEqual(payload["conversation_id"], conversation_id)
        rows = self.messages(conversation_id)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[-1][2], "HYDE is a Japanese rock vocalist.")
        with self.connect() as db:
            self.assertEqual(
                db.execute("SELECT title FROM chat_sessions WHERE id=?", (conversation_id,)).fetchone()[0],
                "Who is HYDE?",
            )
            stats = __import__("json").loads(db.execute(
                "SELECT last_stats_json FROM chat_context_state WHERE conversation_id=?",
                (conversation_id,),
            ).fetchone()[0])
        self.assertEqual(stats["sifo_request_id"], request_id)
        self.assertEqual(stats["sifo_generation_status"], "complete")
        self.assertEqual(stats["reason"], "compression_not_run")
        payload_compression = __import__("json").loads(response.content)["compression"]
        self.assertEqual(payload_compression["reason"], "compression_not_run")
        self.assertFalse(views._chat_upload_is_active(7, conversation_id))

    def test_provider_failure_keeps_prompt_and_retry_reuses_same_assistant_row(self):
        conversation_id = "b" * 32
        original_request_id = "failed-request-001"
        retry_request_id = "retry-request-002"
        first_request = self.request(
            conversation_id, "Who is HYDE?", original_request_id
        )

        with patch("brain_app.views.get_db", side_effect=self.connect), \
             patch("brain_app.views.proses_chat_ai", side_effect=RuntimeError("Ollama offline")), \
             patch("brain_app.views._require_full_vulkan_gpu", return_value=None):
            failed = views.api_chat_upload(first_request)

        self.assertEqual(failed.status_code, 502)
        rows = self.messages(conversation_id)
        self.assertEqual([row[1] for row in rows], ["user", "assistant"])
        self.assertEqual(rows[0][2], "Who is HYDE?")
        self.assertEqual(rows[1][2], views.CHAT_RETRY_EN)
        with self.connect() as db:
            stats = __import__("json").loads(db.execute(
                "SELECT last_stats_json FROM chat_context_state WHERE conversation_id=?",
                (conversation_id,),
            ).fetchone()[0])
        self.assertEqual(stats["sifo_generation_status"], "retryable")
        self.assertEqual(stats["sifo_request_id"], original_request_id)

        with patch("brain_app.views.get_db", side_effect=self.connect), \
             patch("brain_app.views.proses_chat_ai", return_value=self.successful_result("Recovered HYDE answer.")), \
             patch("brain_app.views._require_full_vulkan_gpu", return_value=None), \
             patch("brain_app.chat_memory.sync_shared_answer_for_assistant", return_value=False):
            recovered = views.api_chat_upload(self.request(
                conversation_id, "Who is HYDE?", retry_request_id,
                retry=True, retry_of_request_id=original_request_id,
            ))

        self.assertEqual(recovered.status_code, 200)
        rows = self.messages(conversation_id)
        self.assertEqual(len(rows), 2, "Retry must update, not append, the failed assistant row.")
        self.assertEqual(rows[-1][2], "Recovered HYDE answer.")
        with self.connect() as db:
            stats = __import__("json").loads(db.execute(
                "SELECT last_stats_json FROM chat_context_state WHERE conversation_id=?",
                (conversation_id,),
            ).fetchone()[0])
        self.assertEqual(stats["sifo_request_id"], retry_request_id)
        self.assertEqual(stats["sifo_generation_status"], "complete")

    def test_stale_retry_cannot_overwrite_a_different_or_completed_turn(self):
        conversation_id = "c" * 32
        first_request_id = "first-turn-001"
        with patch("brain_app.views.get_db", side_effect=self.connect), \
             patch("brain_app.views.proses_chat_ai", return_value=self.successful_result("First answer.")), \
             patch("brain_app.views._require_full_vulkan_gpu", return_value=None), \
             patch("brain_app.chat_memory.sync_shared_answer_for_assistant", return_value=False):
            first = views.api_chat_upload(self.request(
                conversation_id, "First question", first_request_id
            ))
        self.assertEqual(first.status_code, 200)

        with patch("brain_app.views.get_db", side_effect=self.connect), \
             patch("brain_app.views.proses_chat_ai", return_value=self.successful_result("Second answer.")), \
             patch("brain_app.views._require_full_vulkan_gpu", return_value=None), \
             patch("brain_app.chat_memory.sync_shared_answer_for_assistant", return_value=False):
            second = views.api_chat_upload(self.request(
                conversation_id, "A different question", "second-turn-002",
                retry=True, retry_of_request_id=first_request_id,
            ))

        self.assertEqual(second.status_code, 200)
        rows = self.messages(conversation_id)
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[2][1:], ("user", "A different question"))
        self.assertEqual(rows[3][2], "Second answer.")

    def test_retry_keeps_existing_attachment_restriction(self):
        conversation_id = "8" * 32
        with self.connect() as db:
            db.execute(
                "INSERT INTO chat_sessions(id, owner_id) VALUES(?, 7)",
                (conversation_id,),
            )
            db.execute(
                """INSERT INTO chat_messages(
                       conversation_id, role, content, attachment_name
                   ) VALUES(?, 'user', ?, ?)""",
                (conversation_id, "Describe this file", "photo.png"),
            )
            db.execute(
                "INSERT INTO chat_messages(conversation_id, role, content) VALUES(?, 'assistant', ?)",
                (conversation_id, "Previous answer"),
            )
        with patch("brain_app.views.get_db", side_effect=self.connect), \
             patch("brain_app.views.proses_chat_ai") as generate:
            response = views.api_chat_upload(self.request(
                conversation_id, "Describe this file", "attachment-retry",
                retry=True,
            ))
        self.assertEqual(response.status_code, 400)
        self.assertIn(
            "lampiran belum didukung",
            __import__("json").loads(response.content)["error"].lower(),
        )
        generate.assert_not_called()


    def test_running_turn_rejects_concurrent_retry_for_same_conversation(self):
        conversation_id = "d" * 32
        slot = views._claim_chat_upload(7, conversation_id)
        self.assertIsNotNone(slot)
        try:
            with patch("brain_app.views.get_db", side_effect=self.connect), \
                 patch("brain_app.views.proses_chat_ai") as generate:
                response = views.api_chat_upload(self.request(
                    conversation_id, "Who is HYDE?", "parallel-request"
                ))
            self.assertEqual(response.status_code, 409)
            generate.assert_not_called()
        finally:
            views._release_chat_upload(slot)

    def test_history_normalizes_empty_compressor_stats_as_not_run(self):
        conversation_id = "1" * 32
        with self.connect() as db:
            db.execute(
                "INSERT INTO chat_sessions(id, owner_id) VALUES(?, 7)",
                (conversation_id,),
            )
            db.execute(
                "INSERT INTO chat_messages(conversation_id, role, content) VALUES(?, 'user', ?)",
                (conversation_id, "Find a video"),
            )
            db.execute(
                """INSERT INTO chat_context_state(
                       conversation_id, summary, through_message_id, last_stats_json
                   ) VALUES(?, '', 0, '{}')""",
                (conversation_id,),
            )

        request = RequestFactory().get(f"/api/chat/history/{conversation_id}/")
        request.user = SimpleNamespace(pk=7, is_authenticated=True)
        with patch("brain_app.views.get_db", side_effect=self.connect):
            response = views.api_chat_conversation_detail(request, conversation_id)

        payload = __import__("json").loads(response.content)
        self.assertEqual(payload["compression"]["reason"], "compression_not_run")
        self.assertEqual(payload["compression"]["mode"], "not_run")
        self.assertEqual(payload["generation_status"], "complete")

    def test_history_labels_legacy_token_usage_without_compressor_reason(self):
        conversation_id = "2" * 32
        legacy_stats = {"prompt_tokens": 120, "output_tokens": 35}
        with self.connect() as db:
            db.execute(
                "INSERT INTO chat_sessions(id, owner_id) VALUES(?, 7)",
                (conversation_id,),
            )
            db.execute(
                "INSERT INTO chat_messages(conversation_id, role, content) VALUES(?, 'user', ?)",
                (conversation_id, "Legacy conversation"),
            )
            db.execute(
                """INSERT INTO chat_context_state(
                       conversation_id, summary, through_message_id, last_stats_json
                   ) VALUES(?, '', 0, ?)""",
                (conversation_id, __import__("json").dumps(legacy_stats)),
            )

        request = RequestFactory().get(f"/api/chat/history/{conversation_id}/")
        request.user = SimpleNamespace(pk=7, is_authenticated=True)
        with patch("brain_app.views.get_db", side_effect=self.connect):
            response = views.api_chat_conversation_detail(request, conversation_id)

        payload = __import__("json").loads(response.content)
        self.assertEqual(
            payload["compression"]["reason"],
            "compression_diagnostics_not_recorded",
        )
        self.assertEqual(payload["compression"]["prompt_tokens"], 120)
        self.assertEqual(payload["compression"]["output_tokens"], 35)

    def test_history_reports_processing_only_while_request_slot_is_active(self):
        conversation_id = "f" * 32
        request_id = "live-request-001"
        with self.connect() as db:
            db.execute(
                "INSERT INTO chat_sessions(id, owner_id) VALUES(?, 7)",
                (conversation_id,),
            )
            db.execute(
                "INSERT INTO chat_messages(conversation_id, role, content) VALUES(?, 'user', ?)",
                (conversation_id, "Who is HYDE?"),
            )
            db.execute(
                "INSERT INTO chat_messages(conversation_id, role, content) VALUES(?, 'assistant', ?)",
                (conversation_id, views.CHAT_PENDING_EN),
            )
            db.execute(
                """INSERT INTO chat_context_state(
                       conversation_id, summary, through_message_id, last_stats_json
                   ) VALUES(?, '', 0, ?)""",
                (conversation_id, __import__("json").dumps({
                    "sifo_request_id": request_id,
                    "sifo_generation_status": "processing",
                })),
            )

        request = RequestFactory().get(f"/api/chat/history/{conversation_id}/")
        request.user = SimpleNamespace(pk=7, is_authenticated=True)
        slot = views._claim_chat_upload(7, conversation_id)
        try:
            with patch("brain_app.views.get_db", side_effect=self.connect):
                response = views.api_chat_conversation_detail(request, conversation_id)
            payload = __import__("json").loads(response.content)
            self.assertEqual(payload["generation_status"], "processing")
            self.assertFalse(payload["generation_retryable"])
            self.assertEqual(payload["last_request_id"], request_id)
        finally:
            views._release_chat_upload(slot)

        with patch("brain_app.views.get_db", side_effect=self.connect):
            response = views.api_chat_conversation_detail(request, conversation_id)
        payload = __import__("json").loads(response.content)
        self.assertEqual(payload["generation_status"], "retryable")
        self.assertTrue(payload["generation_retryable"])


    def test_history_marks_orphaned_pending_turn_as_retryable_after_worker_restart(self):
        conversation_id = "e" * 32
        with self.connect() as db:
            db.execute(
                "INSERT INTO chat_sessions(id, owner_id) VALUES(?, 7)",
                (conversation_id,),
            )
            db.execute(
                "INSERT INTO chat_messages(conversation_id, role, content) VALUES(?, 'user', ?)",
                (conversation_id, "Who is HYDE?"),
            )
            db.execute(
                "INSERT INTO chat_messages(conversation_id, role, content) VALUES(?, 'assistant', ?)",
                (conversation_id, views.CHAT_PENDING_EN),
            )
            db.execute(
                """INSERT INTO chat_context_state(
                       conversation_id, summary, through_message_id, last_stats_json
                   ) VALUES(?, '', 0, ?)""",
                (conversation_id, __import__("json").dumps({
                    "sifo_request_id": "orphaned-request",
                    "sifo_generation_status": "processing",
                })),
            )
        request = RequestFactory().get(f"/api/chat/history/{conversation_id}/")
        request.user = SimpleNamespace(pk=7, is_authenticated=True)
        with patch("brain_app.views.get_db", side_effect=self.connect):
            response = views.api_chat_conversation_detail(request, conversation_id)
        payload = __import__("json").loads(response.content)
        self.assertEqual(payload["generation_status"], "retryable")
        self.assertTrue(payload["generation_retryable"])
        self.assertEqual(payload["last_request_id"], "orphaned-request")


    def test_photo_search_bypasses_ai_and_gpu_and_stores_direct_media(self):
        conversation_id = "e" * 32
        media_markdown = (
            "![Ayumi portrait](/api/media-search/12345678-1234-5678-1234-567812345678/"
            "images/photo-01.jpg/)\n\n"
            "[Unduh arsip 7z · 1 foto](/api/media-search/12345678-1234-5678-1234-567812345678/archive/)"
        )
        with patch("brain_app.views.get_db", side_effect=self.connect), \
             patch("brain_app.views.tool_image_search", return_value=media_markdown) as image_search, \
             patch("brain_app.views.proses_chat_ai") as generate, \
             patch("brain_app.views._require_full_vulkan_gpu") as gpu_guard, \
             patch("brain_app.chat_memory.sync_shared_answer_for_assistant") as shared_memory:
            response = views.api_chat_upload(
                self.request(conversation_id, "Cari foto Ayumi Hamasaki dari semua sumber", "photo-search-001")
            )

        self.assertEqual(response.status_code, 200)
        payload = __import__("json").loads(response.content)
        self.assertTrue(payload["media_only"])
        self.assertEqual(payload["media_kind"], "image")
        self.assertEqual(payload["otak"], "SIFO Direct Web Media · tanpa AI")
        self.assertEqual(payload["jawaban"], media_markdown)
        self.assertEqual(payload["media_count"], 1)
        self.assertEqual(payload["media_target"], 201)
        self.assertTrue(payload["media_archive"])
        image_search.assert_called_once_with("Ayumi Hamasaki", max_results=201)
        generate.assert_not_called()
        gpu_guard.assert_not_called()
        shared_memory.assert_not_called()
        rows = self.messages(conversation_id)
        self.assertEqual([row[1] for row in rows], ["user", "assistant"])
        self.assertEqual(rows[0][2], "Cari foto Ayumi Hamasaki dari semua sumber")
        self.assertEqual(rows[1][2], media_markdown)
        self.assertFalse(views._chat_upload_is_active(7, conversation_id))

    def test_video_search_bypasses_ai_and_uses_direct_video_tool(self):
        conversation_id = "f" * 32
        video_markdown = "![video: YouTube | Ayumi live](https://www.youtube-nocookie.com/embed/AbCdEf12345)"
        with patch("brain_app.views.get_db", side_effect=self.connect), \
             patch("brain_app.views.tool_video_search", return_value=video_markdown) as video_search, \
             patch("brain_app.views.proses_chat_ai") as generate, \
             patch("brain_app.views._require_full_vulkan_gpu") as gpu_guard:
            response = views.api_chat_upload(
                self.request(conversation_id, "Find videos of Ayumi Hamasaki live on YouTube", "video-search-001")
            )

        self.assertEqual(response.status_code, 200)
        payload = __import__("json").loads(response.content)
        self.assertTrue(payload["media_only"])
        self.assertEqual(payload["media_kind"], "video")
        self.assertEqual(payload["jawaban"], video_markdown)
        video_search.assert_called_once_with("Ayumi Hamasaki live", max_results=50, page=1)
        generate.assert_not_called()
        gpu_guard.assert_not_called()
        self.assertEqual(self.messages(conversation_id)[-1][2], video_markdown)


    def test_video_search_continues_after_first_50_cards_in_same_conversation(self):
        conversation_id = "9" * 32
        previous_cards = "\n\n".join(
            f"![video: YouTube | Video {number}](https://www.youtube.com/embed/AbCdEf{number:05d})"
            for number in range(50)
        )
        with self.connect() as db:
            db.execute(
                "INSERT INTO chat_sessions(id, owner_id, title) VALUES(?, 7, ?)",
                (conversation_id, "Video archive"),
            )
            db.execute(
                "INSERT INTO chat_messages(conversation_id, role, content) VALUES(?, 'user', ?)",
                (conversation_id, "Find old videos"),
            )
            db.execute(
                "INSERT INTO chat_messages(conversation_id, role, content) VALUES(?, 'assistant', ?)",
                (conversation_id, previous_cards),
            )

        with patch("brain_app.views.get_db", side_effect=self.connect), \
             patch("brain_app.views.tool_video_search", return_value="") as video_search, \
             patch("brain_app.views.proses_chat_ai") as generate, \
             patch("brain_app.views._require_full_vulkan_gpu") as gpu_guard:
            response = views.api_chat_upload(
                self.request(
                    conversation_id,
                    "Find more videos of Ayumi Hamasaki",
                    "video-search-limit-001",
                )
            )

        self.assertEqual(response.status_code, 200)
        payload = __import__("json").loads(response.content)
        self.assertTrue(payload["media_only"])
        self.assertEqual(payload["media_kind"], "video")
        self.assertEqual(payload["media_count"], 0)
        self.assertEqual(payload["media_video_total_limit"], 2000)
        self.assertEqual(payload["media_video_chat_count"], 50)
        self.assertEqual(payload["media_video_remaining"], 1950)
        video_search.assert_called_once_with(
            "more Ayumi Hamasaki", max_results=50, page=1
        )
        generate.assert_not_called()
        gpu_guard.assert_not_called()


    def test_ai_generated_video_cards_are_limited_to_remaining_chat_budget(self):
        cards = "\n\n".join(
            f"![video: YouTube | Video {number}](https://www.youtube.com/embed/AbCdEf{number:05d})"
            for number in range(12)
        )
        limited = views._limit_video_cards_for_chat(cards, 7, language="en")
        self.assertEqual(limited.count("![video:"), 7)
        self.assertIn("2,000-video limit for this chat", limited)
        self.assertIn("5 additional video cards were omitted", limited)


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
                CREATE TABLE chat_context_state (
                    conversation_id TEXT PRIMARY KEY,
                    last_stats_json TEXT NOT NULL DEFAULT '{}'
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

    def test_chat_history_resolves_authenticated_user_pk_and_id_alias(self):
        for user_attribute in ("pk", "id"):
            request = RequestFactory().get("/api/chat/history/")
            request.user = SimpleNamespace(**{user_attribute: 7}, is_authenticated=True)
            with patch("brain_app.views.get_db", side_effect=self.connect):
                response = views.api_chat_history(request)
            self.assertEqual(response.status_code, 200)
            conversations = __import__("json").loads(response.content)["conversations"]
            self.assertEqual([item["id"] for item in conversations], ["owned-chat"])

    def test_authenticated_loopback_user_can_see_owner_zero_history_without_migrating_it(self):
        with self.connect() as db:
            db.execute("UPDATE chat_sessions SET owner_id=0 WHERE id='owned-chat'")

        request = RequestFactory().get("/api/chat/history/", HTTP_HOST="localhost")
        request.user = SimpleNamespace(pk=7, is_authenticated=True)
        with patch("brain_app.views.get_db", side_effect=self.connect):
            response = views.api_chat_history(request)

        self.assertEqual(response.status_code, 200)
        conversations = __import__("json").loads(response.content)["conversations"]
        self.assertEqual([item["id"] for item in conversations], ["owned-chat"])
        with self.connect() as db:
            # Reading local history must not reassign or rewrite the saved session.
            self.assertEqual(
                db.execute("SELECT owner_id FROM chat_sessions WHERE id='owned-chat'").fetchone()[0],
                0,
            )

    def test_authenticated_loopback_user_sees_owner_zero_but_not_other_accounts(self):
        with self.connect() as db:
            db.execute("UPDATE chat_sessions SET owner_id=0 WHERE id='owned-chat'")
            db.execute(
                "INSERT INTO chat_sessions(id,owner_id,title) VALUES('other-account-chat',8,'Private')"
            )

        request = RequestFactory().get("/api/chat/history/", HTTP_HOST="localhost")
        request.user = SimpleNamespace(pk=7, is_authenticated=True)
        with patch("brain_app.views.get_db", side_effect=self.connect):
            response = views.api_chat_history(request)

        self.assertEqual(response.status_code, 200)
        conversations = __import__("json").loads(response.content)["conversations"]
        self.assertEqual([item["id"] for item in conversations], ["owned-chat"])
        with self.connect() as db:
            self.assertEqual(
                db.execute("SELECT owner_id FROM chat_sessions WHERE id='owned-chat'").fetchone()[0],
                0,
            )

    def test_remote_authenticated_user_cannot_see_owner_zero_history(self):
        with self.connect() as db:
            db.execute("UPDATE chat_sessions SET owner_id=0 WHERE id='owned-chat'")
            db.execute(
                "INSERT INTO chat_sessions(id,owner_id,title) VALUES('account-chat',7,'Account')"
            )

        request = RequestFactory().get(
            "/api/chat/history/", HTTP_HOST="remote.example", REMOTE_ADDR="203.0.113.9"
        )
        request.user = SimpleNamespace(pk=7, is_authenticated=True)
        with patch("brain_app.views.get_db", side_effect=self.connect):
            response = views.api_chat_history(request)

        self.assertEqual(response.status_code, 200)
        conversations = __import__("json").loads(response.content)["conversations"]
        self.assertEqual([item["id"] for item in conversations], ["account-chat"])

    def test_local_user_can_open_archive_and_restore_owner_zero_history(self):
        with self.connect() as db:
            db.execute("UPDATE chat_sessions SET owner_id=0 WHERE id='owned-chat'")
            db.execute(
                "INSERT INTO chat_messages(conversation_id,role,content) VALUES(?,?,?)",
                ("owned-chat", "assistant", "Jawaban lokal lama."),
            )

        def local_request(method, path):
            request = getattr(RequestFactory(), method)(
                path, HTTP_HOST="localhost"
            )
            request.user = SimpleNamespace(pk=7, is_authenticated=True)
            return request

        with patch("brain_app.views.get_db", side_effect=self.connect):
            detail = views.api_chat_conversation_detail(
                local_request("get", "/api/chat/history/owned-chat/"), "owned-chat"
            )
            payload = __import__("json").loads(detail.content)
            self.assertEqual(detail.status_code, 200)
            self.assertEqual(
                [message["content"] for message in payload["messages"]],
                ["Pertanyaan", "Jawaban lokal lama."],
            )

            archived = views.api_chat_conversation_delete(
                local_request("delete", "/api/chat/history/owned-chat/delete/"), "owned-chat"
            )
            self.assertEqual(archived.status_code, 200)
            archived_list = views.api_chat_archived_history(
                local_request("get", "/api/chat/history/archived/")
            )
            self.assertEqual(
                [item["id"] for item in __import__("json").loads(archived_list.content)["conversations"]],
                ["owned-chat"],
            )
            restored = views.api_chat_conversation_restore(
                local_request("post", "/api/chat/history/owned-chat/restore/"), "owned-chat"
            )
            self.assertEqual(restored.status_code, 200)
            active_list = views.api_chat_history(
                local_request("get", "/api/chat/history/")
            )
            self.assertEqual(
                [item["id"] for item in __import__("json").loads(active_list.content)["conversations"]],
                ["owned-chat"],
            )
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

    def test_archived_chat_can_be_restored_and_opened_from_history(self):
        with self.connect() as db:
            db.execute(
                "INSERT INTO chat_messages(conversation_id,role,content) VALUES(?,?,?)",
                ("owned-chat", "assistant", "Jawaban lama tetap bisa dibuka."),
            )
        with patch("brain_app.views.get_db", side_effect=self.connect):
            archived = views.api_chat_conversation_delete(self.request(7), "owned-chat")
            self.assertEqual(archived.status_code, 200)

            archived_request = RequestFactory().get("/api/chat/history/archived/")
            archived_request.user = SimpleNamespace(pk=7, is_authenticated=True)
            archived_list = views.api_chat_archived_history(archived_request)
            archived_items = __import__("json").loads(archived_list.content)["conversations"]
            self.assertEqual([item["id"] for item in archived_items], ["owned-chat"])

            restore_request = RequestFactory().post("/api/chat/history/owned-chat/restore/")
            restore_request.user = SimpleNamespace(pk=7, is_authenticated=True)
            restored = views.api_chat_conversation_restore(restore_request, "owned-chat")
            self.assertEqual(restored.status_code, 200)

            active_request = RequestFactory().get("/api/chat/history/")
            active_request.user = SimpleNamespace(pk=7, is_authenticated=True)
            active_list = views.api_chat_history(active_request)
            self.assertEqual(
                [item["id"] for item in __import__("json").loads(active_list.content)["conversations"]],
                ["owned-chat"],
            )

            detail_request = RequestFactory().get("/api/chat/history/owned-chat/")
            detail_request.user = SimpleNamespace(pk=7, is_authenticated=True)
            detail = views.api_chat_conversation_detail(detail_request, "owned-chat")
            payload = __import__("json").loads(detail.content)
            self.assertEqual(detail.status_code, 200)
            self.assertEqual(
                [message["content"] for message in payload["messages"]],
                ["Pertanyaan", "Jawaban lama tetap bisa dibuka."],
            )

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
