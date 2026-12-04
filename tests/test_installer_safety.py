from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class InstallerSafetyTests(unittest.TestCase):
    def test_installer_does_not_kill_unknown_listener_or_stop_ollama(self):
        source = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertNotIn("fuser -k 7779", source)
        self.assertNotIn("systemctl stop sifo-super-chat sifo-litellm ollama", source)
        self.assertIn("stop sifo-super-chat.service sifo-litellm.service", source)

    def test_installer_preserves_existing_env_and_virtualenv(self):
        source = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertIn(".env.backup.", source)
        self.assertNotIn("rm -rf venv", source)
        self.assertIn("python3 -m venv --upgrade venv", source)

    def test_voice_download_is_single_optional_step(self):
        source = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertIn("--skip-voice", source)
        self.assertEqual(source.count("Unduh model Piper ID/EN + Whisper small"), 1)

    def test_uninstaller_preserves_data_by_default_and_backs_up_before_purge(self):
        source = (ROOT / "uninstaller.sh").read_text(encoding="utf-8")
        self.assertIn("PURGE=0", source)
        self.assertIn("--keep-data", source)
        self.assertIn("tar -czf", source)
        self.assertIn("90-sifo-backend.conf", source)
        self.assertLess(source.index("tar -czf"), source.index('rm -rf -- "$DIR"'))

    def test_compatibility_uninstall_entrypoint_delegates(self):
        source = (ROOT / "uninstall.sh").read_text(encoding="utf-8")
        self.assertIn('exec bash "$DIR/uninstaller.sh" "$@"', source)


if __name__ == "__main__":
    unittest.main()
