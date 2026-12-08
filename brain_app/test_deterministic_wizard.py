from unittest import TestCase

from brain_app.deterministic_engine.wizard import start_wizard, answer_wizard


class GuidedWizardTests(TestCase):
    def test_human_answers_build_a_valid_desktop_app_brief(self):
        state = start_wizard()
        answers = [
            "MPV GUI App",
            "Untuk memutar video dan musik di laptop",
            "Aplikasi desktop yang dibuka di laptop",
            "Debian Linux",
            "Buka video, playlist, subtitle, pilih audio, play, pause, stop",
            "Modern, gelap, sederhana, dan mudah digunakan",
        ]
        for answer in answers:
            result = answer_wizard(state["step"], state["spec"], answer)
            state = result
        self.assertTrue(result["done"])
        self.assertEqual(result["spec"]["project"]["name"], "mpv-gui-app")
        self.assertEqual(result["spec"]["project"]["language"], "python")
        self.assertEqual(result["spec"]["project"]["app_type"], "desktop")
        self.assertEqual(result["spec"]["project"]["platform"], "Debian Linux")
        self.assertIn("playlist", result["spec"]["project"]["features"])
        self.assertTrue(result["spec"]["generation"]["auto_run"])
        self.assertTrue(result["spec"]["generation"]["safe_auto_fix"])
        self.assertEqual(result["spec"]["generation"]["max_retries"], 1)

    def test_technical_details_are_inferred_and_not_asked(self):
        state = start_wizard()
        self.assertEqual(state["step"], "project_name")
        self.assertEqual(state["total_steps"], 6)
        self.assertNotIn("entities", state["question"].lower())
        self.assertNotIn("schema", state["question"].lower())
        self.assertNotIn("cli", state["question"].lower())
        self.assertNotIn("kebijakan", state["question"].lower())

    def test_blank_required_answer_is_rejected_in_plain_language(self):
        state = start_wizard()
        with self.assertRaises(ValueError):
            answer_wizard(state["step"], state["spec"], "   ")
