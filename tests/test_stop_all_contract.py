from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]


class StopAllContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctl = (ROOT / "sifo-ctl.sh").read_text(encoding="utf-8")
        cls.ecosystem = (ROOT / "sifo-ecosystem.sh").read_text(encoding="utf-8")
        cls.helper = (ROOT / "sifo-system-stop.sh").read_text(encoding="utf-8")

    def test_all_stop_scripts_have_valid_bash_syntax(self):
        for name in ("sifo-ctl.sh", "sifo-ecosystem.sh", "sifo-system-stop.sh"):
            with self.subTest(script=name):
                subprocess.run(
                    ["bash", "-n", str(ROOT / name)],
                    check=True,
                    capture_output=True,
                    text=True,
                )

    def test_plain_stop_and_stop_all_share_the_same_complete_path(self):
        self.assertIn("stop)       cmd_stop ;;", self.ctl)
        self.assertIn("stop-all)   cmd_stop_all ;;", self.ctl)
        self.assertIn("cmd_stop() {\n  cmd_stop_all\n}", self.ctl)

    def test_stop_falls_back_when_installed_root_helper_is_missing_or_stale(self):
        self.assertIn('cmp -s "$helper" "$DIR/sifo-system-stop.sh"', self.ctl)
        self.assertIn("cmd_stop_core || result=1", self.ctl)
        self.assertIn('bash "$DIR/sifo-ecosystem.sh" stop', self.ctl)

    def test_core_stop_includes_ollama_and_does_not_bulk_delete_pid_records(self):
        core_start = self.ctl.index("cmd_stop_core() {")
        core_end = self.ctl.index("\n}\n", core_start) + 3
        core = self.ctl[core_start:core_end]
        self.assertIn('hentikan_unit ollama.service "Ollama" "ollama"', core)
        self.assertNotIn('rm -f "$RUN"/*.kita "$RUN"/*.pid', self.ctl)

    def test_foreground_ai_runtimes_bind_to_loopback_only(self):
        self.assertIn('OLLAMA_HOST="127.0.0.1:${PORT_OLLAMA}"', self.ctl)
        self.assertNotIn('OLLAMA_ORIGINS="*"', self.ctl)
        self.assertNotIn('OLLAMA_HOST="0.0.0.0:11434"', self.ctl)
        self.assertIn('--host 127.0.0.1 --port "$PORT_LITELLM"', self.ctl)
        self.assertNotIn('--host 0.0.0.0 --port "$PORT_LITELLM"', self.ctl)

    def test_manual_process_kill_is_bound_to_tracked_pid_and_command_identity(self):
        start = self.ctl.index("stop_tracked_process() {")
        end = self.ctl.index("\n}\n", start) + 3
        function = self.ctl[start:end]
        self.assertIn('[[ ! -f "$pid_file" || ! -f "$flag_file" ]]', function)
        self.assertIn('web) [[ "$command_line" == *"$DIR/frontend/server.mjs"* ]]', function)
        self.assertIn('ollama) [[ "$command_line" == *"ollama serve"* ]]', function)
        self.assertIn('kill -9 "$pid"', function)
        self.assertIn("proses PID $pid masih hidup setelah SIGKILL", function)

    def test_root_helper_waits_for_systemd_state_not_only_is_active(self):
        self.assertIn("unit_active_state()", self.helper)
        self.assertIn('inactive|failed) return 1 ;;', self.helper)
        self.assertIn('[[ -n "$load" && "$load" != not-found ]]',
                      self.helper)
        self.assertNotIn('""|inactive|failed) return 1 ;;', self.helper)
        self.assertIn("activating/deactivating", self.helper)
        self.assertIn("verify_scope system", self.helper)
        self.assertIn("verify_scope user", self.helper)

    def test_generic_companion_units_are_checked_before_stopping(self):
        self.assertIn("managed_unit()", self.helper)
        for fragment in (
            'litellm.service)',
            'hermes-gateway.service)',
            'hermes-webui.service)',
            'hermes-lan-bridge.service)',
            'opencode-web.service)',
        ):
            with self.subTest(unit=fragment):
                self.assertIn(fragment, self.helper)
        self.assertIn("managed_companion_unit()", self.ecosystem)
        self.assertIn("stop_companion_unit()", self.ecosystem)

    def test_stop_all_verifies_known_ports_without_killing_by_port(self):
        self.assertIn("verify_sifo_ports_stopped()", self.ctl)
        self.assertIn("port_listening()", self.ctl)
        self.assertIn("ss -H -ltn", self.ctl)
        self.assertIn("Listener tidak dibunuh otomatis", self.ctl)
        self.assertNotIn("fuser -k", self.ctl)
        self.assertNotIn("kill $(lsof", self.ctl)

    def test_companion_stop_propagates_failures(self):
        start = self.ecosystem.index("cmd_stop() {")
        end = self.ecosystem.index("\n}\n", start) + 3
        function = self.ecosystem[start:end]
        self.assertIn("local failures=0", function)
        self.assertIn('return "$failures"', function)
        self.assertIn("STOP INCOMPLETE", function)


if __name__ == "__main__":
    unittest.main()
