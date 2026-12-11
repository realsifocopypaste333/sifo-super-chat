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
        self.assertEqual(
            services._public_biography_subject(
                "Siapa Ayumi Hamasaki? cek Wikipedia English dan sumber lain"
            ),
            "Ayumi Hamasaki",
        )
        self.assertEqual(
            services._public_biography_subject(
                "Who is Ayumi Hamasaki? Check English Wikipedia and other sources."
            ),
            "Ayumi Hamasaki",
        )
        self.assertIsNone(services._public_biography_subject("Hello, how are you?"))

    def test_detects_common_typo_in_english_biography_question(self):
        self.assertEqual(
            services._public_biography_subject("whoi is richard stallman ?"),
            "richard stallman",
        )

    @patch("brain_app.services.tool_baca_url")
    @patch("brain_app.services.tool_web_search")
    def test_biography_research_uses_multiple_angles_and_citable_sources(
        self, search, read_page
    ):
        search.side_effect = [
            (
                "Judul: Official artist profile\n"
                "URL: https://artist.example/profile\n"
                "Ringkasan: Japanese singer\n\n"
                "Judul: Music encyclopedia\n"
                "URL: https://music.example/artist\n"
                "Ringkasan: Career overview"
            ),
            (
                "Judul: Official discography\n"
                "URL: https://artist.example/discography\n"
                "Ringkasan: Albums"
            ),
            (
                "Judul: Awards profile\n"
                "URL: https://awards.example/artist\n"
                "Ringkasan: Awards"
            ),
            (
                "Judul: Music analysis\n"
                "URL: https://analysis.example/artist\n"
                "Ringkasan: Musical style"
            ),
        ]
        read_page.side_effect = [
            f"Judul: Source {index}\nURL sumber: https://source{index}.example/page\nSupported facts."
            for index in range(5)
        ]

        evidence = services._research_public_biography("Who is Ayumi Hamasaki?")

        self.assertEqual(search.call_count, 4)
        self.assertIn("official biography profile early life career", search.call_args_list[0].args[0])
        self.assertIn("major works projects publications contributions", search.call_args_list[1].args[0])
        self.assertEqual(read_page.call_count, 5)
        self.assertIn("https://artist.example/profile", evidence)
        self.assertIn("https://music.example/artist", evidence)
        self.assertIn("https://artist.example/discography", evidence)
        self.assertIn("never invent dates", evidence)
        self.assertIn("6–9 meaningful sections", evidence)
        self.assertIn("scientist or software activist", evidence)
        self.assertIn("Markdown links", evidence)

    def test_biography_quality_gate_and_tool_artifact_cleanup(self):
        self.assertTrue(services._biography_answer_needs_expansion("A short paragraph."))
        self.assertFalse(services._biography_answer_needs_expansion(
            "# Biography\n\nLead paragraph.\n\n## Early life\nText.\n\n"
            "## Career\nText.\n\n## Works\nText.\n\n## Legacy\nText.\n"
            + ("Documented detail " * 500)
        ))
        self.assertEqual(
            services._clean_model_response_artifacts(
                "Answer text. </parameter> </function> </tool_call>"
            ),
            "Answer text.",
        )

    def test_rejects_heading_only_biography_repair(self):
        original = "Ayumi Hamasaki is a Japanese singer-songwriter."
        self.assertEqual(
            services._select_biography_repair(original, "## Ay"),
            original,
        )

    def test_accepts_only_complete_longer_biography_repair(self):
        original = "A short biography."
        complete = (
            "# Ayumi Hamasaki\n\nA researched lead.\n\n"
            "## Early life\nDetails.\n\n"
            "## Career\nDetails.\n\n"
            "## Music\nDetails.\n\n"
            "## Legacy\n" + ("Documented facts. " * 120)
        )
        cleaned_complete = services._clean_model_response_artifacts(complete)
        self.assertEqual(
            services._select_biography_repair(original, complete),
            cleaned_complete,
        )
        self.assertEqual(
            services._select_biography_repair(complete, original),
            cleaned_complete,
        )

    def test_biography_prompt_rejects_identity_mixups_and_unsupported_claims(self):
        prompt = services._chat_system_prompt("en")
        self.assertIn("never mistake a related person's name", prompt)
        self.assertIn("omit unsupported claims", prompt)
        self.assertIn("neutral encyclopedic structure", prompt)
