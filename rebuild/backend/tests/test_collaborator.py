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
            return f"answer from {model}"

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
        self.assertEqual(len(result["transcript"]), 4)
        self.assertEqual(len(self.calls), 4)
        self.assertIn("answer from ollama::one", result["synthesis"])

    def test_owner_isolation(self):
        sid = self.service.start("alice", "Test issue", [
            {"provider": "ollama", "model": "one"},
            {"provider": "custom", "model": "two"},
        ], rounds=1)
        with self.assertRaises(LookupError):
            self.service.get("bob", sid)
        self.wait("alice", sid)

    def test_rejects_duplicate_participants(self):
        with self.assertRaises(ValueError):
            self.service.start("alice", "Test issue", [
                {"provider": "ollama", "model": "same"},
                {"provider": "ollama", "model": "same"},
            ])


if __name__ == "__main__":
    unittest.main()
