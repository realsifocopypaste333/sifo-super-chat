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

    def test_system_shutdown_helper_is_allowlisted_and_escalates_stuck_units(self):
        source = (ROOT / "sifo-system-stop.sh").read_text(encoding="utf-8")
        for unit in ("sifo-super-chat.service", "sifo-litellm.service",
                     "litellm.service", "ollama.service"):
            self.assertIn(unit, source)
        self.assertIn("--no-block", source)
        self.assertIn("--signal=SIGKILL", source)
        self.assertIn("is-active", source)
        self.assertNotIn('systemctl "$@"', source)

    def test_installer_and_uninstaller_manage_narrow_shutdown_privilege(self):
        installer = (ROOT / "install.sh").read_text(encoding="utf-8")
        uninstaller = (ROOT / "uninstaller.sh").read_text(encoding="utf-8")
        self.assertIn("/usr/local/sbin/sifo-system-stop", installer)
        self.assertIn("visudo -cf", installer)
        self.assertIn("SUDOERS_TMP=\\"$(mktemp)\\"", installer)
        self.assertIn('install -o root -g root -m 0440 "$SUDOERS_TMP" "$SUDOERS_FILE"', installer)
        self.assertIn('if ! $SUDO visudo -cf "$SUDOERS_TMP"', installer)
        self.assertIn("NOPASSWD: /usr/local/sbin/sifo-system-stop\\n", installer)
        self.assertIn("/etc/sudoers.d/sifo-system-stop", uninstaller)

    def test_installer_generates_real_newlines_for_sudoers_and_systemd_dropin(self):
        source = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertIn("NOPASSWD: /usr/local/sbin/sifo-system-stop\\n", source)
        self.assertIn("printf '[Service]\\nEnvironment=", source)
        self.assertNotIn("NOPASSWD: /usr/local/sbin/sifo-system-stop\\\\n", source)
        self.assertIn("invalid-backup.", source)

    def test_lan_ip_is_optional_and_localhost_is_default(self):
        source = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertIn("kosong = lokal saja", source)
        self.assertIn('WEB_BIND_HOST="127.0.0.1"', source)
        self.assertIn('if [ -n "${LAN_HOSTS//[[:space:]]/}" ]; then WEB_BIND_HOST="0.0.0.0"; fi', source)
        self.assertIn('--bind "$WEB_BIND_HOST:7779"', source)
        self.assertNotIn("IP/hostname LAN wajib diisi", source)

    def test_compatibility_uninstall_entrypoint_delegates(self):
        source = (ROOT / "uninstall.sh").read_text(encoding="utf-8")
        self.assertIn('exec bash "$DIR/uninstaller.sh" "$@"', source)


if __name__ == "__main__":
    unittest.main()
