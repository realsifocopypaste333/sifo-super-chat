import tempfile
import unittest
from pathlib import Path

from sifo_next.storage import Store


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name) / "next.sqlite3")

    def test_conversation_round_trip_and_owner_isolation(self):
        cid = self.store.create_conversation("alice", "  Hello  ")
        self.store.add_message("alice", cid, "user", "Question")
        self.store.add_message("alice", cid, "assistant", "Answer")
        self.assertEqual([m["content"] for m in self.store.history("alice", cid)],
                         ["Question", "Answer"])
        self.assertEqual(self.store.list_conversations("alice")[0]["message_count"], 2)
        with self.assertRaises(LookupError):
            self.store.history("bob", cid)
        self.assertFalse(self.store.delete_conversation("bob", cid))
        self.assertTrue(self.store.delete_conversation("alice", cid))
        self.assertEqual(self.store.list_conversations("alice"), [])

    def test_rejects_invalid_message(self):
        cid = self.store.create_conversation("alice", "Hello")
        with self.assertRaises(ValueError):
            self.store.add_message("alice", cid, "root", "bad role")


if __name__ == "__main__":
    unittest.main()
