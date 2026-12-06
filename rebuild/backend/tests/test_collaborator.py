import json
import os
import threading
import socket
import tempfile
import time
import unittest
from pathlib import Path

from sifo_next.collaborator import Collaborator


class CollaboratorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.calls = []

        def chat(model, messages):
            self.calls.append(model)
            return f"analysis from {model}\nVERDICT: AGREE"

        self.service = Collaborator(Path(self.tmp.name) / "collab.sqlite3", chat)

    def wait(self, owner, sid, timeout=4):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            result = self.service.get(owner, sid)
            if result["status"] in {"completed", "failed", "stopped"}:
                return result
            time.sleep(0.02)
        self.fail("collaborator worker timed out")

    def test_two_models_complete_and_persist_transcript(self):
        sid = self.service.start("alice", "Test issue", [
            {"provider": "ollama", "model": "one"},
            {"provider": "custom", "model": "two"},
        ], rounds=2)
        result = self.wait("alice", sid)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(len(result["transcript"]), 2)
        self.assertEqual(len(self.calls), 3)  # two panel turns plus moderator synthesis
        self.assertTrue(result["consensus"])
        self.assertEqual(result["synthesis_mode"], "moderator")
        self.assertIn("analysis from ollama::one", result["synthesis"])

    def test_owner_isolation(self):
        sid = self.service.start("alice", "Test issue", [
            {"provider": "ollama", "model": "one"},
            {"provider": "custom", "model": "two"},
        ], rounds=1)
        with self.assertRaises(LookupError):
            self.service.get("bob", sid)
        self.wait("alice", sid)

    def test_disagreement_never_claims_consensus(self):
        service = Collaborator(Path(self.tmp.name) / "disagree.sqlite3",
                               lambda model, messages: f"proposal from {model}\nVERDICT: DISAGREE")
        sid = service.start("alice", "Open question", [
            {"provider": "ollama", "model": "one"},
            {"provider": "custom", "model": "two"},
        ], rounds=2)
        result = self.wait_with_service(service, "alice", sid)
        self.assertEqual(result["status"], "completed")
        self.assertFalse(result["consensus"])
        self.assertEqual(len(result["transcript"]), 4)

    @staticmethod
    def wait_with_service(service, owner, sid, timeout=4):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            result = service.get(owner, sid)
            if result["status"] in {"completed", "failed", "stopped"}:
                return result
            time.sleep(0.02)
        raise AssertionError("collaborator worker timed out")

    def test_interrupted_session_resumes_from_saved_transcript(self):
        database = Path(self.tmp.name) / "recover.sqlite3"
        initial = Collaborator(database, lambda model, messages: "unused")
        session_id = "recover-me"
        transcript = [{
            "provider": "ollama", "model": "one", "round": 1,
            "content": "Initial proposal.\\nVERDICT: DISAGREE", "status": "ok",
        }]
        with initial.store.connection() as db:
            db.execute(
                """INSERT INTO collaborator_sessions
                   (id,owner_id,topic,participants,rounds,status,transcript,worker_pid,worker_host)
                   VALUES(?,?,?,?,?,'running',?,?,?)""",
                (session_id, "alice", "Recover topic",
                 json.dumps([{"provider":"ollama","model":"one"},{"provider":"custom","model":"two"}]),
                 2, json.dumps(transcript), 99999999, socket.gethostname()),
            )
        calls = []
        recovered = Collaborator(database, lambda model, messages: calls.append(model) or "Follow-up proposal.\\nVERDICT: DISAGREE")
        self.assertEqual(recovered.get("alice", session_id)["status"], "interrupted")
        recovered.resume("alice", session_id)
        result = self.wait_with_service(recovered, "alice", session_id)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(len(result["transcript"]), 4)
        self.assertEqual(calls.count("custom::two"), 2)
        self.assertIn(session_id, [x["id"] for x in recovered.list_sessions("alice")])

    def test_pause_then_resume_waits_for_inflight_call(self):
        entered, release = threading.Event(), threading.Event()
        calls = []
        def slow_chat(model, messages):
            calls.append(model)
            if len(calls) == 1:
                entered.set()
                release.wait(3)
            return f"proposal from {model}\\nVERDICT: DISAGREE"
        service = Collaborator(Path(self.tmp.name) / "pause.sqlite3", slow_chat)
        sid = service.start("alice", "Pause test", [
            {"provider": "ollama", "model": "one"},
            {"provider": "custom", "model": "two"},
        ], rounds=1)
        self.assertTrue(entered.wait(2))
        service.pause("alice", sid)
        release.set()
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline and service.get("alice", sid)["status"] != "paused":
            time.sleep(0.02)
        self.assertEqual(service.get("alice", sid)["status"], "paused")
        service.resume("alice", sid)
        result = self.wait_with_service(service, "alice", sid)
        self.assertEqual(result["status"], "completed")
        self.assertIn("custom::two", calls)

    def test_stop_waits_for_inflight_call_then_marks_stopped(self):
        entered, release = threading.Event(), threading.Event()
        def slow_chat(model, messages):
            entered.set()
            release.wait(3)
            return "partial response"
        service = Collaborator(Path(self.tmp.name) / "stop.sqlite3", slow_chat)
        sid = service.start("alice", "Stop test", [
            {"provider": "ollama", "model": "one"},
            {"provider": "custom", "model": "two"},
        ], rounds=1)
        self.assertTrue(entered.wait(2))
        service.stop("alice", sid)
        release.set()
        result = self.wait_with_service(service, "alice", sid)
        self.assertEqual(result["status"], "stopped")
        self.assertEqual(len(result["transcript"]), 1)

    def test_rejects_duplicate_participants(self):
        with self.assertRaises(ValueError):
            self.service.start("alice", "Test issue", [
                {"provider": "ollama", "model": "same"},
                {"provider": "ollama", "model": "same"},
            ])


if __name__ == "__main__":
    unittest.main()
