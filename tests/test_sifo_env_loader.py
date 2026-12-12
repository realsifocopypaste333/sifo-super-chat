import subprocess
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


class SafeSifoEnvLoaderTests(unittest.TestCase):
    def test_values_are_loaded_as_data_without_shell_execution(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            env_file = temp / ".env"
            marker = temp / "executed"
            env_file.write_text(
                "# ordinary comment\n"
                "SIFO_LANG=en\n"
                "PORT_WEB=7779\n"
                "OPENROUTER_MODEL=google/gemma-4-31b-it:free,\n"
                'MODEL_LIST=["google/gemma-4-31b-it:free", "qwen/qwen3"]\n'
                'CUSTOM_LABEL="SIFO local model"\n'
                "INJECTION=$(touch " + str(marker) + ")\n"
                "BAD-NAME=ignored\n",
                encoding="utf-8",
            )
            script = (
                'source "$1"; sifo_load_env "$2"; '
                'printf "%s\\n" "$SIFO_LANG|$PORT_WEB|$OPENROUTER_MODEL|'
                '$MODEL_LIST|$CUSTOM_LABEL|$INJECTION"'
            )
            result = subprocess.run(
                ["bash", "-c", script, "sifo-env-test",
                 str(REPO_ROOT / "sifo-env.sh"), str(env_file)],
                check=True, capture_output=True, text=True, timeout=5,
            )

            self.assertEqual(
                result.stdout.strip(),
                'en|7779|google/gemma-4-31b-it:free,|'
                '["google/gemma-4-31b-it:free", "qwen/qwen3"]|'
                'SIFO local model|$(touch ' + str(marker) + ')',
            )
            self.assertFalse(marker.exists(), "dotenv command substitution must never execute")

    def test_missing_file_is_a_no_op(self):
        script = 'source "$1"; sifo_load_env "$2"; printf "ok"'
        missing = Path(tempfile.gettempdir()) / "sifo-env-file-that-does-not-exist"
        result = subprocess.run(
            ["bash", "-c", script, "sifo-env-test",
             str(REPO_ROOT / "sifo-env.sh"), str(missing)],
            check=True, capture_output=True, text=True, timeout=5,
        )
        self.assertEqual(result.stdout, "ok")


if __name__ == "__main__":
    unittest.main()
