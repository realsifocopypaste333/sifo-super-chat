from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from brain_app.deterministic_engine import engine


class InterpreterTests(TestCase):
    def test_indonesian_python_project(self):
        self.assertEqual(engine.interpret("buat proyek python kalkulator")["name"], "kalkulator")

    def test_english_rust_project(self):
        self.assertEqual(engine.interpret("create project rust hello_world")["language"], "rust")

    def test_cpp_aliases_normalize_to_cpp(self):
        self.assertEqual(engine.interpret("buat proyek cpp demo")["language"], "cpp")
        self.assertEqual(engine.interpret("buat proyek c++ demo")["language"], "cpp")

    def test_natural_project_phrases_support_indonesian_and_english(self):
        self.assertEqual(engine.interpret("buat aplikasi inventori dengan bahasa rust")["language"], "rust")
        self.assertEqual(engine.interpret("create app inventory using cpp")["language"], "cpp")
        self.assertEqual(engine.interpret("generate project demo")["language"], "python")

    def test_function_command(self):
        parsed = engine.interpret("tambah fungsi jumlah di app.py dengan param a, b")
        self.assertEqual(parsed["parameters"], ["a", "b"])

    def test_unknown_command_rejected(self):
        with self.assertRaises(engine.EngineError):
            engine.interpret("buat sistem operasi baru")

    def test_path_traversal_rejected(self):
        with self.assertRaises(engine.EngineError):
            engine.make_plan("tambah fungsi halo di ../outside.py")


class PlanTests(TestCase):
    def test_python_c_rust_scaffolds(self):
        self.assertEqual(len(engine.make_plan("buat proyek python demo")["operations"]), 8)
        self.assertIn("demo/CMakeLists.txt", [x["path"] for x in engine.make_plan("buat proyek c demo")["operations"]])
        self.assertIn("demo/Cargo.toml", [x["path"] for x in engine.make_plan("buat proyek rust demo")["operations"]])
        self.assertIn("demo/CMakeLists.txt", [x["path"] for x in engine.make_plan("buat proyek cpp demo")["operations"]])

    def test_generated_python_cli_commands_are_executable(self):
        from brain_app.deterministic_engine.rendering import render_specification
        from brain_app.deterministic_engine.specification import default_spec
        import subprocess
        with TemporaryDirectory() as temp:
            root = Path(temp)
            spec = default_spec("cli_demo", "python")
            spec["cli_commands"] = [{"name": "list", "description": "List all records"}]
            for relative, content in render_specification(spec).items():
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
            result = subprocess.run([__import__("sys").executable, "main.py", "list"], cwd=root, capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("List all records", result.stdout)

    def test_generated_python_cli_commands_are_executable(self):
        from brain_app.deterministic_engine.rendering import render_specification
        from brain_app.deterministic_engine.specification import default_spec
        import subprocess
        import sys
        with TemporaryDirectory() as temp:
            root = Path(temp)
            spec = default_spec("cli_demo", "python")
            spec["cli_commands"] = [{"name": "list", "description": "List all records"}]
            for relative, content in render_specification(spec).items():
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
            result = subprocess.run([sys.executable, "main.py", "list"], cwd=root, capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("List all records", result.stdout)

    def test_plan_validation_rejects_tampering_and_accepts_zero_argument_functions(self):
        plan = engine.make_plan("buat proyek python demo")
        plan["operations"][0]["content"] += "\nimport os\n"
        with self.assertRaises(engine.EngineError):
            engine._validate(plan)
        function_plan = engine.make_plan("tambah fungsi halo di app.py")
        engine._validate(function_plan)
        function_plan["operations"][0]["content"] += "\nimport os\n"
        with self.assertRaises(engine.EngineError):
            engine._validate(function_plan)

    def test_confirmation_required(self):
        plan = engine.make_plan("buat proyek python demo")
        self.assertTrue(plan["requires_confirmation"])
        self.assertFalse(plan["ai_required"])

    def test_language_neutral_spec_plan_has_all_four_languages(self):
        from brain_app.deterministic_engine import make_spec_plan
        from brain_app.deterministic_engine.specification import default_spec
        for language in ("python", "c", "cpp", "rust"):
            plan = make_spec_plan(default_spec("sample", language))
            self.assertEqual(plan["language"], language)
            self.assertEqual(plan["spec"]["schema_version"], 1)
            self.assertTrue(any(item["path"].endswith("sifo-spec.json") for item in plan["operations"]))


class ExecutionTests(TestCase):
    def test_requires_confirmation_and_active_session(self):
        plan = engine.make_plan("buat proyek python demo")
        with self.assertRaises(engine.EngineError):
            engine.execute_plan(plan, "s", confirmed=False)
        with patch.object(engine, "work_session_status", return_value={"active": False}):
            with self.assertRaises(engine.EngineError):
                engine.execute_plan(plan, "s", confirmed=True)

    def test_creates_project_and_records_snapshots(self):
        with TemporaryDirectory() as temp:
            with patch.object(engine, "_root", return_value=Path(temp)), \
                 patch.object(engine, "work_session_status", return_value={"active": True}), \
                 patch.object(engine, "record_file_change") as record, \
                 patch.object(engine, "sync_outboxes"):
                result = engine.execute_plan(engine.make_plan("buat proyek python demo"), "s", True)
            self.assertEqual(len(result["written"]), 8)
            self.assertTrue((Path(temp) / "demo/tests/test_main.py").exists())
            self.assertEqual(result["validation"]["status"], "passed")
            self.assertEqual(record.call_count, 8)

    def test_never_overwrites_existing_files(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "demo").mkdir()
            (root / "demo/main.py").write_text("safe = True\n", encoding="utf-8")
            with patch.object(engine, "_root", return_value=root), \
                 patch.object(engine, "work_session_status", return_value={"active": True}), \
                 patch.object(engine, "record_file_change"):
                with self.assertRaises(engine.EngineError):
                    engine.execute_plan(engine.make_plan("buat proyek python demo"), "s", True)
            self.assertEqual((root / "demo/main.py").read_text(), "safe = True\n")

    def test_python_function_is_ast_validated_and_snapshotted(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "app.py").write_text("BASE = 1\n", encoding="utf-8")
            with patch.object(engine, "_root", return_value=root), \
                 patch.object(engine, "work_session_status", return_value={"active": True}), \
                 patch.object(engine, "record_file_change") as record, \
                 patch.object(engine, "sync_outboxes"):
                engine.execute_plan(engine.make_plan("tambah fungsi jumlah di app.py dengan param a, b"), "s", True)
            compile((root / "app.py").read_text(), "app.py", "exec")
            self.assertEqual(record.call_count, 2)
