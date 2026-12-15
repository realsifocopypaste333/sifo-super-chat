from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SystemStopHelperTests(unittest.TestCase):
    def _run_helper(self, stuck_litellm=False, user_scope=False):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fakebin = root / "bin"
            fakebin.mkdir()
            state = root / "active-units"
            state.write_text("\n".join([
                "sifo-super-chat.service",
                "sifo-litellm.service",
                "litellm.service",
                "ollama.service",
            ]) + "\n", encoding="utf-8")
            log = root / "systemctl.log"
            (fakebin / "id").write_text(
                "#!/bin/sh\n"
                "if [ \"$1\" = \"-u\" ] && [ \"$2\" = \"sifo-test-user\" ]; then echo 987654; else echo 0; fi\n",
                encoding="utf-8",
            )
            fake_home = root / "home"
            fake_home.mkdir()
            (fakebin / "getent").write_text(
                "#!/bin/sh\n"
                "if [ \"$1\" = \"passwd\" ] && [ \"$2\" = \"sifo-test-user\" ]; then\n"
                "  printf 'sifo-test-user:x:987654:987654:Test User:%s:/bin/bash\\n' \"$FAKE_HOME\"\n"
                "  exit 0\n"
                "fi\n"
                "exit 2\n",
                encoding="utf-8",
            )
            (fakebin / "sleep").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            (fakebin / "logger").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            systemctl = """#!/bin/sh
echo "$*" >> "$FAKE_LOG"
action="$1"; shift
case "$action" in
  show)
    unit="$1"
    property="$2"
    case "$unit" in
      sifo-super-chat.service)
        description="SIFO Super Chat AI"
        execstart="/opt/sifo/frontend/server.mjs"
        ;;
      sifo-litellm.service)
        description="SIFO LiteLLM Proxy"
        execstart="/opt/sifo/venv/bin/litellm --config /opt/sifo/deploy/litellm_config.yaml"
        ;;
      litellm.service)
        description="LiteLLM Proxy (SIFO existing config)"
        execstart="/opt/sifo/venv/bin/litellm --config /opt/sifo/deploy/litellm_config.yaml"
        ;;
      ollama.service)
        description="Ollama Service"
        execstart="/usr/bin/ollama serve"
        ;;
      *)
        echo "not-found"
        exit 0
        ;;
    esac
    case "$property" in
      -pLoadState) echo "loaded" ;;
      -pActiveState)
        if grep -qx "$unit" "$FAKE_STATE"; then echo "active"; else echo "inactive"; fi
        ;;
      -pDescription) echo "$description" ;;
      -pExecStart) echo "$execstart" ;;
      *) echo "" ;;
    esac
    ;;
  is-active)
    [ "$1" = "--quiet" ] && shift
    grep -qx "$1" "$FAKE_STATE"
    ;;
  stop)
    [ "$1" = "--no-block" ] && shift
    unit="$1"
    if [ "$unit" != "litellm.service" ] || [ "$FAKE_STUCK" != "1" ]; then
      grep -vx "$unit" "$FAKE_STATE" > "$FAKE_STATE.tmp" || true
      mv "$FAKE_STATE.tmp" "$FAKE_STATE"
    fi
    ;;
  kill)
    unit="$3"
    grep -vx "$unit" "$FAKE_STATE" > "$FAKE_STATE.tmp" || true
    mv "$FAKE_STATE.tmp" "$FAKE_STATE"
    ;;
  *) exit 2 ;;
esac
"""
            (fakebin / "systemctl").write_text(systemctl, encoding="utf-8")
            for executable in fakebin.iterdir():
                executable.chmod(0o755)
            env = os.environ.copy()
            env.update({
                "PATH": str(fakebin) + os.pathsep + env.get("PATH", ""),
                "FAKE_STATE": str(state),
                "FAKE_LOG": str(log),
                "FAKE_HOME": str(fake_home),
                "FAKE_STUCK": "1" if stuck_litellm else "0",
                "SUDO_USER": "sifo-test-user" if user_scope else "",
            })
            result = subprocess.run(
                ["bash", str(ROOT / "sifo-system-stop.sh")],
                env=env, text=True, capture_output=True, timeout=10,
            )
            return result, state.read_text(encoding="utf-8"), log.read_text(encoding="utf-8")

    def test_stops_all_allowlisted_systemd_units(self):
        result, remaining, log = self._run_helper()
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        self.assertIn("[USER SCOPE UNVERIFIED]", result.stdout)
        self.assertEqual(remaining.strip(), "")
        for unit in ("sifo-super-chat.service", "sifo-litellm.service",
                     "litellm.service", "ollama.service"):
            self.assertIn(unit, log)

    def test_escalates_and_verifies_stuck_litellm_service(self):
        result, remaining, log = self._run_helper(stuck_litellm=True)
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        self.assertIn("[USER SCOPE UNVERIFIED]", result.stdout)
        self.assertEqual(remaining.strip(), "")
        self.assertIn("--signal=SIGKILL litellm.service", log)

    def test_reports_incomplete_when_known_user_systemd_bus_is_unavailable(self):
        result, remaining, log = self._run_helper(user_scope=True)
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        self.assertIn("[USER SCOPE UNVERIFIED]", result.stdout)
        # System-scope units must still be inspected even when the invoking
        # desktop user's bus is absent. The fake getent entry models a real
        # SUDO_USER account; no user bus socket is created for that account.
        self.assertIn("show sifo-super-chat.service", log)


if __name__ == "__main__":
    unittest.main()
