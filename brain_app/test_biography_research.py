from unittest.mock import patch

from django.test import SimpleTestCase

from brain_app import services


class PublicBiographyResearchTests(SimpleTestCase):
    def test_detects_clear_english_and_indonesian_biography_questions(self):
        self.assertEqual(
            services._public_biography_subject("Who is Ayumi Hamasaki?"),
            "Ayumi Hamasaki",
        )
        self.assertEqual(
            services._public_biography_subject("Siapa Ayumi Hamasaki?"),
            "Ayumi Hamasaki",
        )
        self.assertIsNone(services._public_biography_subject("Hello, how are you?"))

    @patch("brain_app.services.tool_baca_url")
    @patch("brain_app.services.tool_web_search")
    def test_biography_research_fetches_pages_and_returns_citable_sources(
        self, search, read_page
    ):
        search.return_value = (
            "Judul: Official artist profile\\n"
            "URL: https://artist.example/profile\\n"
            "Ringkasan: Japanese singer\\n\\n"
            "Judul: Music encyclopedia\\n"
            "URL: https://music.example/artist\\n"
            "Ringkasan: Career overview"
        )
        read_page.side_effect = [
            "Judul: Official artist profile\\nURL sumber: https://artist.example/profile\\nBorn in Japan.",
            "Judul: Music encyclopedia\\nURL sumber: https://music.example/artist\\nDebut album details.",
        ]

        evidence = services._research_public_biography("Who is Ayumi Hamasaki?")

        search.assert_called_once_with(
            '"Ayumi Hamasaki" official biography career discography'
        )
        self.assertEqual(read_page.call_count, 2)
        self.assertIn("https://artist.example/profile", evidence)
        self.assertIn("https://music.example/artist", evidence)
        self.assertIn("do not invent dates", evidence)
        self.assertIn("Markdown links", evidence)

    def test_biography_prompt_rejects_identity_mixups_and_unsupported_claims(self):
        prompt = services._chat_system_prompt("en")
        self.assertIn("never mistake a related person's name", prompt)
        self.assertIn("omit unsupported claims", prompt)
        self.assertIn("neutral encyclopedic structure", prompt)
