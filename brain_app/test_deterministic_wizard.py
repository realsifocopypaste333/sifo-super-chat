from unittest import TestCase
from brain_app.deterministic_engine.wizard import start_wizard,answer_wizard
from brain_app.deterministic_engine.specification import SpecificationError


class GuidedWizardTests(TestCase):
    def test_full_q_and_a_builds_a_valid_cpp_spec(self):
        state=start_wizard()
        answers=[
            ("inventory", "language"),
            ("cpp", "entities"),
            ("Product(title:text!,price:decimal)", "pages"),
            ("home:Home,products:Products:Product", "cli_commands"),
            ("run:Run the app", "validation_rules"),
            ("Product.price:min=0", "generation"),
            ("auto_run=true;safe_auto_fix=true;max_retries=1", None),
        ]
        for answer,next_step in answers:
            result=answer_wizard(state["step"],state["spec"],answer)
            if next_step is None:
                self.assertTrue(result["done"])
                self.assertEqual(result["spec"]["project"]["language"],"cpp")
                self.assertTrue(result["spec"]["entities"][0]["fields"][0]["required"])
                self.assertEqual(result["spec"]["validation_rules"][0]["value"],0)
                self.assertEqual(result["spec"]["pages"][1]["entities"], ["Product"])
            else:
                self.assertEqual(result["step"],next_step)
                state=result

    def test_invalid_language_is_rejected(self):
        state=start_wizard()
        state=answer_wizard(state["step"],state["spec"],"demo")
        with self.assertRaises(SpecificationError):
            answer_wizard(state["step"],state["spec"],"javascript")

    def test_unsafe_page_text_is_rejected_at_completion(self):
        state=start_wizard()
        for answer in ("demo","python","skip"):
            state=answer_wizard(state["step"],state["spec"],answer)
        state=answer_wizard(state["step"],state["spec"],'home:"bad"')
        state=answer_wizard(state["step"],state["spec"],"skip")
        state=answer_wizard(state["step"],state["spec"],"skip")
        with self.assertRaises(SpecificationError):
            answer_wizard(state["step"],state["spec"],"auto_run=true;safe_auto_fix=true;max_retries=1")
