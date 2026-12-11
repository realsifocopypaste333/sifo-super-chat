from django.test import SimpleTestCase

from brain_app.article_pack import pack_article, unpack_article, pack_job_payload, unpack_job_payload


class ArticlePackTests(SimpleTestCase):
    def test_article_round_trip_preserves_markdown_exactly(self):
        article = (
            "# Biografi Lengkap\\n\\n"
            + ("Paragraf dengan tanda baca, emoji 🧠, dan fakta yang harus utuh.\\n\\n" * 900)
            + "## Bab Penutup\\n\\nSelesai.\\n"
        )
        packed = pack_article(article, max_chars=1800)
        restored = unpack_article(packed["chunks"], packed["sha256"])
        self.assertEqual(restored, article)
        self.assertEqual(packed["chunk_count"], len(packed["chunks"]))
        self.assertGreater(packed["raw_size"], 0)
        self.assertGreater(packed["compressed_size"], 0)

    def test_empty_article_round_trip(self):
        packed = pack_article("")
        self.assertEqual(packed["chunks"], [])
        self.assertEqual(unpack_article(packed["chunks"], packed["sha256"]), "")

    def test_chunk_order_and_integrity_are_enforced(self):
        packed = pack_article("## Bab 1\\n\\n" + ("Isi.\\n" * 400), max_chars=120)
        damaged = list(reversed(packed["chunks"]))
        self.assertEqual(unpack_article(damaged, packed["sha256"]), "## Bab 1\\n\\n" + ("Isi.\\n" * 400))
        damaged[0] = dict(damaged[0], sha256="0" * 64)
        with self.assertRaises(ValueError):
            unpack_article(damaged)

    def test_job_payload_round_trip(self):
        payload = {"message": "Siapa tokoh ini?", "history": [{"role": "user", "content": "Hai"}]}
        self.assertEqual(unpack_job_payload(pack_job_payload(payload)), payload)
