from pathlib import Path
import json
import tempfile
import subprocess
import unittest
from unittest.mock import patch

import sistem_tool

ROOT = Path(__file__).resolve().parents[1]


import importlib.util
from types import SimpleNamespace

DETECTOR_PATH = ROOT / "sifo-vulkan-detect.py"
DETECTOR_SPEC = importlib.util.spec_from_file_location("sifo_vulkan_detect", DETECTOR_PATH)
detector = importlib.util.module_from_spec(DETECTOR_SPEC)
DETECTOR_SPEC.loader.exec_module(detector)
detect_vulkan = detector.detect_vulkan


class VulkanDetectionTests(unittest.TestCase):
    def run_detector(self, output):
        return detect_vulkan(
            vulkaninfo_path="vulkaninfo",
            runner=lambda *args, **kwargs: SimpleNamespace(
                returncode=0, stdout=output, stderr=""
            ),
        )

    def test_amd_radv_is_not_rejected_when_llvmpipe_is_also_enumerated(self):
        result = self.run_detector(
            "GPU0:\n    deviceName = AMD Radeon Graphics\n"
            "    driverName = radv\n"
            "GPU1:\n    deviceName = llvmpipe (LLVM 20.1.0)\n"
            "    driverName = llvmpipe\n"
        )
        self.assertEqual(result["backend"], "vulkan")
        self.assertEqual(result["reason"], "hardware-vulkan-driver-detected")
        self.assertEqual(result["driver"], "llvmpipe,radv")

    def test_software_vulkan_only_does_not_claim_hardware_acceleration(self):
        result = self.run_detector(
            "GPU0:\n    deviceName = llvmpipe (LLVM 20.1.0)\n"
            "    driverName = llvmpipe\n"
        )
        self.assertEqual(result["backend"], "cpu")
        self.assertEqual(result["reason"], "software-vulkan-driver-only")

    def test_amd_radv_alone_enables_vulkan(self):
        result = self.run_detector("driverName = radv\n")
        self.assertEqual(result["backend"], "vulkan")

    def test_intel_anv_alone_enables_vulkan(self):
        result = self.run_detector("driverName = anv\n")
        self.assertEqual(result["backend"], "vulkan")


class InstallerSafetyTests(unittest.TestCase):
    def test_installer_does_not_kill_unknown_listener_or_stop_ollama(self):
        source = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertNotIn("fuser -k 7779", source)
        self.assertIn(
            "systemctl stop sifo-super-chat.service sifo-git-orchestrator.service sifo-litellm.service",
            source,
        )
        self.assertNotIn(
            "systemctl stop sifo-super-chat.service sifo-litellm.service ollama",
            source,
        )

    def test_installer_exposes_standalone_submenu_and_cancel_precedes_host_changes(self):
        source = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertIn("INSTALLATION PROFILE / PROFIL INSTALASI", source)
        for option in ("INSTALL ULANG SEMUA", "HANYA SIFO SUPER CHAT",
                       "PILIH INSTALASI KHUSUS SIFO SUPER CHAT", "SIFO CORE TRADISIONAL",
                       "INSTALL MANUAL SATU PER SATU", "SUDAH ADA SEMUA (SKIP)", "BATAL",
                       "HANYA SIFO SUPER CHAT (MANDIRI)"):
            self.assertIn(option, source)
        host_changes = source.index('SUDOERS_FILE="/etc/sudoers.d/sifo-system-stop"')
        self.assertLess(source.index('    6)'), host_changes)
        standalone_menu = source.index('    3)')
        standalone_dispatch = source.index('exec bash "$DIR/install-sifo-super-chat.sh"', standalone_menu)
        self.assertLess(standalone_dispatch, host_changes)
        self.assertIn('exec sudo bash "$DIR/install-sifo-super-chat.sh"', source)
        self.assertIn('standalone_args=("--lang=$LC")', source)
        self.assertIn('standalone_args+=("--skip-voice")', source)
        self.assertIn('Pilihan [1/2/3/4/5/6] (default 4)', source)
        self.assertIn('Pilihan [1/2] (default 2)', source)
        self.assertIn('INSTALL_SELECTION_MODE="core"', source)
        self.assertIn('INSTALL_SELECTION_MODE="manual"', source)
        self.assertIn('INSTALL_SELECTION_MODE="skip"', source)
        self.assertIn('cleanup_companion_integrations_for_core', source)
        self.assertIn('INSTALL_SELECTION_MODE" != "core"', source)
        self.assertIn('manual:hermes-webui.service|manual:hermes-lan-bridge.service', source)
        self.assertIn('skip:hermes-webui.service|skip:hermes-lan-bridge.service', source)
        self.assertIn('hermes-gateway.service', source)
        self.assertIn('manual:hermes-gateway.service', source)
        self.assertIn('skip:hermes-gateway.service', source)
        self.assertIn('hermes-lan-bridge.service', source)
        self.assertIn('opencode-web.pid', source)
        self.assertIn('hermes uninstall --yes', source)
        self.assertIn('status --porcelain --untracked-files=normal', source)
        self.assertIn("# Stop only the OpenCode Web process recorded by SIFO's own manager.", source)
        self.assertIn(
            "User-local OpenCode CLI removed; OpenCode configuration and data are preserved.",
            source,
        )
        self.assertIn('OpenCode data is preserved', source)
        self.assertIn('$APP_HOME/.opencode/bin/opencode', source)
        self.assertIn('$APP_HOME/.local/bin/opencode', source)
        self.assertIn('REINSTALL_ALL=0', source)
        ecosystem = (ROOT / "sifo-ecosystem.sh").read_text(encoding="utf-8")
        self.assertIn('SIFO_PROFILE_FILE="$APP_HOME/.config/sifo/install-profile"', source)
        self.assertIn('core_profile_active()', ecosystem)
        self.assertIn('SIFO-only profile aktif', ecosystem)
        self.assertIn('cmd_webui_restart()', ecosystem)
        self.assertIn('bridge_fix()', ecosystem)
        self.assertIn('SIFO_AUTO_SKIP_EXISTING', ecosystem)
        self.assertIn('The skip profile does not reinstall existing components', ecosystem)
        self.assertIn('every installed companion runtime available', ecosystem)
        self.assertIn('cmd_start', ecosystem)
        self.assertIn('cmd_webui_restart', ecosystem)
        self.assertIn('SIFO_MANUAL_WEBUI_SELECTED=1', ecosystem)
        self.assertIn('has_sys_unit hermes-webui.service', ecosystem)
        self.assertIn('webui_user_active=1', ecosystem)
        self.assertIn('webui_system_active=1', ecosystem)
        self.assertIn('WebUI non-systemd dibiarkan berjalan', ecosystem)
        self.assertIn('INSTALL_LAN_BRIDGE=0', source)
        self.assertIn('Pasang/aktifkan LAN Bridge?', source)
        self.assertIn('INSTALL_LAN_BRIDGE=1', source)
        self.assertIn('personal Hermes', source)
        control_center = (ROOT / "sifo-control-center.sh").read_text(encoding="utf-8")
        self.assertIn('CORE_PROFILE_FILE="$RUN_HOME/.config/sifo/install-profile"', control_center)
        self.assertIn('Hermes, kedua WebUI, OpenCode, dan LAN Bridge bukan layanan dalam profil ini', control_center)
        self.assertIn('stop_all_services()', control_center)
        self.assertIn('exec bash "$SIFO_PROJECT_DIR/sifo-ctl.sh" start', control_center)
        self.assertIn('SIFO_PROJECT_DIR/sifo-ctl.sh" stop-all', control_center)
        self.assertIn('stop-all|--stop-all)', control_center)

    def test_native_hermes_webapp_forces_loopback_clears_public_url_and_restarts_gateway(self):
        ecosystem = (ROOT / "sifo-ecosystem.sh").read_text(encoding="utf-8")
        self.assertIn('hermes config set webapp.host 127.0.0.1', ecosystem)
        self.assertIn('hermes config set webapp.port 8000', ecosystem)
        self.assertIn('hermes config unset webapp.public_url', ecosystem)
        self.assertIn('SIFO_NATIVE_WEBAPP_CONFIG_CHANGED=1', ecosystem)
        self.assertIn('user_systemctl restart hermes-gateway.service', ecosystem)
        self.assertIn('systemctl_root restart hermes-gateway.service', ecosystem)
        self.assertIn("gateway_status_before", ecosystem)
        self.assertIn("Serving at http://127.0.0.1:8000", ecosystem)
        self.assertIn("hermes webapp --status", ecosystem)
        self.assertIn("hermes webapp --build-only", ecosystem)
        self.assertIn("build-only and never opens a browser", ecosystem)
        self.assertIn("bash -lc 'hermes webapp'", ecosystem)
        self.assertIn("hermes gateway install", ecosystem)
        self.assertIn("for ((attempt=0; attempt<30; attempt++))", ecosystem)
        self.assertIn("Hermes Webapp benar-benar dilayani Gateway", ecosystem)
        repair = ecosystem[ecosystem.index("repair_systemd_one() {"):]
        gateway_repair = repair[repair.index("    gateway)"):]
        gateway_repair = gateway_repair[:gateway_repair.index("    opencode)")]
        self.assertIn("native_webui_prepare_local || return 1", gateway_repair)
        self.assertIn("session-token", ecosystem)
        self.assertIn("# Keep the existing session-token intact; repair only ownership and mode.", ecosystem)

    def test_installer_opens_sifo_and_keeps_builtin_hermes_webapp_manual(self):
        source = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertIn("open_primary_sifo_web_ui()", source)
        self.assertIn('local url="http://127.0.0.1:7779/"', source)
        self.assertIn('xdg-open "$url"', source)
        self.assertIn('INSTALL_DESKTOP_DISPLAY="${DISPLAY:-}"', source)
        self.assertIn('INSTALL_DESKTOP_WAYLAND_DISPLAY="${WAYLAND_DISPLAY:-}"', source)
        self.assertIn('if ! command -v xdg-open', source)
        self.assertIn('if ! curl -fsS --max-time 5 -o /dev/null "$url"', source)
        self.assertIn("open_primary_sifo_web_ui\n", source)
        self.assertEqual(source.count('xdg-open "$url"'), 1)
        self.assertIn("sifo-ecosystem native-webui-open", source)
        self.assertIn("Hermes Agent dihapus dengan uninstaller resmi", source)
        self.assertIn('INSTALL_SELECTION_MODE" != "core"', source)
        self.assertIn("companion-ui-stop", source)
        self.assertIn("SIFO_INSTALLER_NO_COMPANION_AUTOSTART=1", source)
        self.assertIn("native-webui-open", source)
        self.assertNotIn('xdg-open "http://127.0.0.1:8000', source)
        self.assertNotIn('open_native_hermes_webapp', source)
        self.assertIn("OPEN_NATIVE_HERMES_WEBAPP", source)
        self.assertIn("Alamat mentah http://127.0.0.1:8000/ bukan link login", source)
        self.assertIn('/usr/local/bin/sifo-ecosystem native-webui-open', source)

    def test_sifo_desktop_open_opens_primary_ui_only(self):
        controller = (ROOT / "sifo-ctl.sh").read_text(encoding="utf-8")
        start = controller.index("cmd_open() {")
        end = controller.index("\n}\n", start) + 3
        body = controller[start:end]
        self.assertIn('xdg-open "http://127.0.0.1:$PORT_WEB"', body)
        self.assertNotIn("native-webui-open", body)
        self.assertNotIn("one-use link", body)
        self.assertNotIn('xdg-open "http://127.0.0.1:8000', body)
        self.assertIn("native-webui-open", controller)

    def test_automatic_profiles_leave_hermes_and_companion_webuis_stopped(self):
        installer = (ROOT / "install.sh").read_text(encoding="utf-8")
        ecosystem = (ROOT / "sifo-ecosystem.sh").read_text(encoding="utf-8")
        self.assertIn('LEGACY_USER_LITELLM_FILE=', installer)
        self.assertIn('run_user_systemctl disable --now litellm.service', installer)
        self.assertNotIn('run_user_systemctl start litellm.service', installer)
        self.assertIn('SIFO_INSTALLER_NO_COMPANION_AUTOSTART=1', installer)
        self.assertIn('export SIFO_INSTALLER_NO_COMPANION_AUTOSTART', installer)
        self.assertIn('SIFO_INSTALLER_NO_COMPANION_AUTOSTART=1 SIFO_AUTO_INSTALL=1 SIFO_AUTO_INSTALL_ALL=0 SIFO_AUTO_INSTALL_MODE=manual', installer)
        self.assertIn('if [ "$INSTALL_SELECTION_MODE" != "core" ]; then', installer)
        self.assertIn('/usr/local/bin/sifo-ecosystem companion-ui-stop', installer)
        self.assertIn('INSTALL_LAN_BRIDGE=0', installer)
        self.assertNotIn('open_native_hermes_webapp', installer)
        self.assertIn('cmd_companion_ui_stop()', ecosystem)
        self.assertNotIn("ensure_hermes_native_webapp_local", installer)
        self.assertNotIn("ensure_hermes_dashboard_session_secret", installer)
        self.assertIn('disable --now hermes-gateway.service', ecosystem)
        self.assertIn('disable --now hermes-webui.service', ecosystem)
        self.assertIn('disable --now hermes-lan-bridge.service', ecosystem)
        self.assertIn('SIFO_INSTALLER_NO_COMPANION_AUTOSTART', ecosystem)
        self.assertIn('Checkout diperbarui; Hermes WebUI tetap berhenti sesuai kebijakan installer.', ecosystem)
        self.assertIn('if [ "${SIFO_INSTALLER_NO_COMPANION_AUTOSTART:-0}" != "1" ]; then', installer)
        self.assertIn("hermes gateway stop", ecosystem)
        self.assertIn("ctl.sh stop", ecosystem)
        self.assertIn("native-webui-open) cmd_native_webui_open", ecosystem)

    def test_start_all_starts_every_installed_companion_in_dependency_order(self):
        ecosystem = (ROOT / "sifo-ecosystem.sh").read_text(encoding="utf-8")
        start_at = ecosystem.index("cmd_start() {")
        stop_at = ecosystem.index("\ncmd_stop() {", start_at)
        start_body = ecosystem[start_at:stop_at]
        self.assertIn("systemctl_root start litellm.service", start_body)
        self.assertIn("user_systemctl start hermes-gateway.service", start_body)
        self.assertIn("systemctl_root start hermes-gateway.service", start_body)
        self.assertIn("cmd_webui_restart", start_body)
        self.assertIn("start_opencode_web", start_body)
        self.assertIn("native_webui_prepare_local", start_body)
        self.assertLess(start_body.index("ollama.service"), start_body.index("hermes-gateway.service"))
        self.assertLess(start_body.index("hermes-gateway.service"), start_body.index("cmd_webui_restart"))
        self.assertLess(start_body.index("cmd_webui_restart"), start_body.index("start_opencode_web"))
        self.assertIn("opencode-web.service", ecosystem)
        self.assertIn("Description=OpenCode Web (SIFO managed)", ecosystem)
        self.assertIn("MIGRATE: menghentikan OpenCode Web PID lama", ecosystem)
        self.assertIn('status_one "OpenCode Web" user opencode-web.service', ecosystem)


    def test_installer_suppresses_manual_companion_webui_autostart(self):
        ecosystem = (ROOT / "sifo-ecosystem.sh").read_text(encoding="utf-8")
        self.assertIn('if [[ "${SIFO_INSTALLER_NO_COMPANION_AUTOSTART:-0}" == "1" ]]; then', ecosystem)
        self.assertIn("startup is suppressed for this installer run.", ecosystem)

    def test_installer_preserves_existing_env_and_virtualenv(self):
        source = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertIn(".env.backup.", source)
        self.assertNotIn("rm -rf venv", source)
        self.assertIn('run_as_app_user python3 -m venv --upgrade "$DIR/venv"', source)

    def test_voice_download_is_single_optional_step(self):
        source = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertIn("--skip-voice", source)
        self.assertEqual(source.count("Unduh model suara Piper Indonesia/Inggris dan Whisper Small"), 1)

    def test_uninstaller_preserves_data_by_default_and_backs_up_before_purge(self):
        source = (ROOT / "uninstaller.sh").read_text(encoding="utf-8")
        self.assertIn("PURGE=0", source)
        self.assertIn("--keep-data", source)
        self.assertIn("tar -czf", source)
        self.assertIn("90-sifo-backend.conf", source)
        self.assertIn("OpenCode Web (SIFO managed)", source)
        self.assertIn("Removed SIFO-managed OpenCode Web unit", source)
        self.assertIn("zz-sifo-vulkan.conf", source)
        self.assertIn("is_sifo_ollama_dropin()", source)
        self.assertIn('OLLAMA_DROPIN_DIR="/etc/systemd/system/ollama.service.d"', source)
        self.assertIn('Environment="OLLAMA_VULKAN=1"', source)
        self.assertIn("zzzzzzzz-sifo-vulkan.conf", source)
        self.assertLess(source.index("tar -czf"), source.index('rm -rf --one-file-system -- "$DIR"'))

    def test_system_shutdown_helper_is_allowlisted_and_escalates_stuck_units(self):
        source = (ROOT / "sifo-system-stop.sh").read_text(encoding="utf-8")
        for unit in ("sifo-super-chat.service", "sifo-litellm.service",
                     "litellm.service", "ollama.service"):
            self.assertIn(unit, source)
        self.assertIn("--no-block", source)
        self.assertIn("--signal=SIGKILL", source)
        self.assertIn("is-active", source)
        self.assertIn("SYSTEM_UNITS=(", source)
        self.assertIn("USER_UNITS=(", source)
        self.assertIn("hermes-gateway.service", source)
        self.assertIn("hermes-webui.service", source)
        self.assertIn("opencode-web.service", source)
        self.assertIn("sifo-backup.timer", source)
        self.assertIn("sifo-backup.service", source)
        self.assertIn("opencode-web.service", source)
        self.assertIn("OpenCode Web (SIFO managed)", source)
        self.assertIn("[PRESERVED]", source)
        self.assertIn("userctl stop --no-block", source)
        self.assertIn("[NOT INSTALLED]", source)
        self.assertIn("[VERIFIED STOPPED]", source)
        self.assertIn("TARGET_RUNTIME", source)
        self.assertNotIn('systemctl "$@"', source)

    def test_stop_all_and_control_center_cover_system_and_user_units(self):
        controller = (ROOT / "sifo-ctl.sh").read_text(encoding="utf-8")
        helper = (ROOT / "sifo-system-stop.sh").read_text(encoding="utf-8")
        ecosystem = (ROOT / "sifo-ecosystem.sh").read_text(encoding="utf-8")
        control_center = (ROOT / "sifo-control-center.sh").read_text(encoding="utf-8")
        desktop = (ROOT / "sifo-desktop.sh").read_text(encoding="utf-8")
        self.assertIn('sudo -n "$helper"', controller)
        self.assertIn('SIFO_SYSTEMD_ALREADY_STOPPED=1 bash "$DIR/sifo-ecosystem.sh" stop', controller)
        self.assertIn('SIFO_SYSTEMD_ALREADY_STOPPED=1 cmd_stop', controller)
        self.assertIn("SIFO_SYSTEMD_ALREADY_STOPPED=1 cmd_stop_core", controller)
        self.assertIn("cmd_stop() {\n  cmd_stop_all\n}", controller)
        self.assertIn("opencode-web.service", helper)
        self.assertIn('stop_tracked_process web', controller)
        self.assertIn('stop_tracked_process litellm', controller)
        self.assertIn('stop_tracked_process ollama', controller)
        self.assertIn('stop_all_services()', control_center)
        self.assertIn('stop-all|--stop-all)', control_center)
        self.assertIn('"$manager" stop', control_center)
        self.assertIn('systemctl stop --no-block', helper)
        self.assertIn('userctl stop --no-block', helper)
        self.assertIn('SIFO_SYSTEMD_ALREADY_STOPPED', ecosystem)
        self.assertIn('cmd_stop()', ecosystem)
        self.assertIn('opencode-web.pid', ecosystem)
        self.assertIn('Exec="/bin/bash" "$DIR/sifo-ctl.sh" stop-all', desktop)
        self.assertIn('main_comment_id="Mulai hanya layanan yang dipilih sesuai profil instalasi"', desktop)
        self.assertIn('Name=Start SIFO Profile', desktop)
        self.assertIn('Name=Stop All SIFO', desktop)
        self.assertIn("SYSTEM_UNITS=(", helper)
        self.assertIn("USER_UNITS=(", helper)
        self.assertIn('for unit in "${SYSTEM_UNITS[@]}"', helper)
        self.assertIn('for unit in "${USER_UNITS[@]}"', helper)
        self.assertIn('companion_selected gateway || companion_selected webui', controller)
        self.assertIn('start_component_selected bridge', ecosystem)
        installer = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertIn('INSTALL_SELECTION_MODE" = "manual"', installer)
        self.assertIn('start_component_selected()', ecosystem)
        self.assertIn('record_start_component "$component"', ecosystem)
        self.assertIn('start-components', installer)
        self.assertIn("printf '%s\\n' all > \"$USER_HOME/.config/sifo/start-components\"", ecosystem)
    
    def test_systemd_web_stop_propagates_to_all_ai_services(self):
        installer = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertIn(
            "PropagatesStopTo=sifo-litellm.service ollama.service sifo-git-orchestrator.service",
            installer,
        )
        self.assertNotIn("ExecStopPost=", installer)

    def test_installer_and_uninstaller_manage_narrow_shutdown_privilege(self):
        installer = (ROOT / "install.sh").read_text(encoding="utf-8")
        uninstaller = (ROOT / "uninstaller.sh").read_text(encoding="utf-8")
        self.assertIn("/usr/local/sbin/sifo-system-stop", installer)
        self.assertIn("visudo -cf", installer)
        self.assertIn('SUDOERS_TMP="$(mktemp)"', installer)
        self.assertIn('install -o root -g root -m 0440 "$SUDOERS_TMP" "$SUDOERS_FILE"', installer)
        self.assertIn('if ! $SUDO visudo -cf "$SUDOERS_TMP"', installer)
        self.assertIn("NOPASSWD: /usr/local/sbin/sifo-system-stop\\n", installer)
        self.assertIn("/etc/sudoers.d/sifo-system-stop", uninstaller)

    def test_installer_generates_real_newlines_for_sudoers_and_systemd_dropin(self):
        source = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertIn("NOPASSWD: /usr/local/sbin/sifo-system-stop\\n", source)
        self.assertIn("printf '%s\\n'", source)
        self.assertNotIn("NOPASSWD: /usr/local/sbin/sifo-system-stop\\\\n", source)
        self.assertIn("invalid-backup.", source)

    def test_lan_access_is_automatic_and_dhcp_ip_is_not_required(self):
        source = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertIn('WEB_BIND_HOST="0.0.0.0"', source)
        server = (ROOT / "frontend/server.mjs").read_text(encoding="utf-8")
        self.assertIn('const bindHost = process.env.WEB_BIND_HOST || "0.0.0.0"', server)
        self.assertIn("app.listen(publicPort, bindHost", server)
        self.assertIn("No static server IP is required", source)
        self.assertNotIn("read -r -p \"IP/hostname LAN", source)
        self.assertIn("DJANGO_ALLOWED_HOSTS=*", source)

    def test_django_restricts_wildcard_hosts_to_private_lan(self):
        settings = (ROOT / "core_project/settings.py").read_text(encoding="utf-8")
        middleware = (ROOT / "core_project/middleware.py").read_text(encoding="utf-8")
        self.assertIn('ALLOWED_HOSTS = _allowed_hosts or ["*"]', settings)
        self.assertIn('os.environ.get("DJANGO_ALLOWED_HOSTS", "*")', settings)
        self.assertIn("core_project.middleware.LanHostValidationMiddleware", settings)
        self.assertIn("address.is_loopback or address.is_private", middleware)
        self.assertIn('".local", ".lan", ".home", ".home.arpa"', middleware)

    def test_installer_only_pulls_selected_model_when_provider_is_ollama(self):
        source = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertIn('get("provider", "ollama")', source)
        self.assertIn('[ "$ACTIVE_PROVIDER" = "ollama" ]', source)
        self.assertIn('[ "$ACTIVE_PROVIDER" = "litellm" ]', source)
        self.assertIn("alias", source)
        self.assertIn('ollama show "$SELECTED_MODEL"', source)

    def test_ui_customizer_can_hide_and_restore_controls_and_panels(self):
        source = (ROOT / "brain_app/templates/brain_app/index.html").read_text(encoding="utf-8")
        self.assertIn("Advanced Layout & Visibility", source)
        self.assertIn(".app button,.app input:not([type=hidden]),.app select,.app textarea", source)
        self.assertIn("hiddenElements", source)
        self.assertIn("visibility-show-all", source)
        self.assertIn(".ui-hidden{display:none!important}", source)

    def test_chat_history_is_in_right_drawer_and_emergency_stop_is_wired(self):
        source = (ROOT / "brain_app/templates/brain_app/index.html").read_text(encoding="utf-8")
        self.assertIn('class="chat-history chat-history-panel" id="chat-history"', source)
        self.assertIn('id="history-panel-close"', source)
        self.assertIn('id="stop-btn"', source)
        self.assertIn("async function stopChat()", source)
        self.assertIn("data.append('request_id',requestId)", source)
        self.assertIn("json('/api/chat/stop/'", source)
        self.assertNotIn('<section class="chat-history" id="chat-history"', source)

    def test_layout_studio_supports_drag_resize_and_named_presets(self):
        source = (ROOT / "brain_app/templates/brain_app/index.html").read_text(encoding="utf-8")
        self.assertIn("Layout Studio", source)
        self.assertIn("layout-edit-toggle", source)
        self.assertIn("resize:both", source)
        self.assertIn("dragstart", source)
        self.assertIn("dragover", source)
        self.assertIn("layout-save-preset", source)
        self.assertIn("layout-apply-preset", source)
        self.assertIn("layout-delete-preset", source)
        self.assertIn("layoutPresets", source)
        self.assertIn("defaultLayoutOrder", source)

    def test_customizer_is_dockable_draggable_resizable_and_reorderable(self):
        source = (ROOT / "brain_app/templates/brain_app/index.html").read_text(encoding="utf-8")
        for feature in (
            "customizer-reopen", "customizer-position", "customizer-width",
            "customizer-floating", "customizer-left", "customizer-drag-handle",
            "customizer-section-grip", "customizerSectionOrder",
            "customizerCollapsed", "customizer-reset-position",
        ):
            self.assertIn(feature, source)
        self.assertIn("pointerdown", source)
        self.assertIn("pointermove", source)
        self.assertIn("pointerup", source)
        self.assertIn("dragstart", source)
        self.assertIn("dragover", source)
        self.assertIn("setCustomizerPosition", source)

    def test_compatibility_uninstall_entrypoint_delegates(self):
        source = (ROOT / "uninstall.sh").read_text(encoding="utf-8")
        self.assertIn('exec bash "$DIR/uninstaller.sh" "$@"', source)

    def test_installer_profiles_preserve_user_data_and_keep_ollama_reinstall_explicit(self):
        source = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertIn('INSTALL_SELECTION_MODE="all"', source)
        self.assertIn('INSTALL_SELECTION_MODE="core"', source)
        self.assertIn('INSTALL_SELECTION_MODE="manual"', source)
        self.assertIn('INSTALL_SELECTION_MODE="skip"', source)
        self.assertIn('if [ "$REINSTALL_ALL_SET" -eq 0 ]; then REINSTALL_ALL=1; fi', source)
        self.assertIn("--reinstall-all", source)
        self.assertIn("--keep-existing", source)
        self.assertIn('OLLAMA_ACTION="keep"', source)
        self.assertIn('OLLAMA_ACTION="install-vulkan"', source)
        self.assertIn("Existing Ollama is reused automatically", source)
        self.assertNotIn("ollama.com/install.sh", source)
        self.assertIn("OLLAMA_CACHE_DIR=\"/var/cache/sifo/ollama\"", source)
        self.assertIn("wget --continue", source)

    def test_existing_ollama_reinstall_requires_explicit_consent(self):
        source = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertIn('if command -v ollama >/dev/null 2>&1 || $SUDO systemctl cat ollama.service', source)
        self.assertIn("--reinstall-ollama", source)
        self.assertIn('OLLAMA_ACTION="keep"', source)
        self.assertIn('OLLAMA_ACTION="install-vulkan"', source)
        self.assertIn("wget --continue", source)
        self.assertNotIn("ollama.com/install.sh", source)
        self.assertNotIn('sistem_tool.py terapkan --profil', source)
        self.assertIn('OLLAMA_BACKEND_DROPIN="$OLLAMA_DROPIN_DIR/zzzzzzzz-sifo-vulkan.conf"', source)
        self.assertIn('Environment="OLLAMA_HOST=0.0.0.0:11434"', source)
        self.assertIn('Environment="OLLAMA_ORIGINS=*"', source)
        self.assertNotIn('usermod -aG "$GPU_GROUP"', source)

    def test_sifo_manual_ollama_start_forces_vulkan_and_unsets_cpu_library(self):
        source = (ROOT / "sifo-ctl.sh").read_text(encoding="utf-8")
        self.assertIn('OLLAMA_HOST="0.0.0.0:11434"', source)
        self.assertIn('OLLAMA_ORIGINS="*"', source)
        self.assertIn('OLLAMA_VULKAN=1', source)
        self.assertIn('OLLAMA_IGPU_ENABLE=1', source)
        self.assertIn('OLLAMA_CONTEXT_LENGTH=262144', source)

    def test_system_tool_uses_final_priority_vulkan_dropin_and_repairs_disabled_vulkan(self):
        source = (ROOT / "sistem_tool.py").read_text(encoding="utf-8")
        self.assertIn("zzzzzzzz-sifo-vulkan.conf", source)
        self.assertIn("vulkan_dinonaktifkan = any(", source)
        self.assertIn("_parse_env_lines", source)
        self.assertIn("_isi_override(profil)", source)

    def test_every_ollama_profile_enforces_the_same_vulkan_service_config(self):
        import json
        profiles = {}
        for path in sorted((ROOT / "profiles").glob("*.json")):
            profile = json.loads(path.read_text(encoding="utf-8"))
            override = profile["systemd_override"]
            profiles[profile["nama"]] = override
            with self.subTest(profile=profile.get("nama")):
                expected = [
                    "[Service]",
                    'Environment="OLLAMA_HOST=0.0.0.0:11434"',
                    'Environment="OLLAMA_ORIGINS=*"',
                    'Environment="OLLAMA_VULKAN=1"',
                    'Environment="OLLAMA_IGPU_ENABLE=1"',
                    'Environment="OLLAMA_FLASH_ATTENTION=1"',
                    'Environment="OLLAMA_KV_CACHE_TYPE=q4_0"',
                    'Environment="OLLAMA_CONTEXT_LENGTH=262144"',
                    'Environment="OLLAMA_MAX_LOADED_MODELS=1"',
                    'Environment="OLLAMA_NUM_PARALLEL=1"',
                    'Environment="OLLAMA_GPU_OVERHEAD=0"',
                    'Environment="OLLAMA_KEEP_ALIVE=-1"',
                    'Environment="OLLAMA_LOAD_TIMEOUT=5m"',
                    "",
                    "# Optimasi batas memori kernel (mencegah hard-freeze & memaksa paging mmap/zram halus)",
                    "MemoryHigh=3300M", "MemoryMax=6500M", "MemorySwapMax=6144M", "OOMScoreAdjust=500",
                ]
                self.assertEqual(override, expected)
        self.assertIn("sifo-default", profiles)
        self.assertIn("sifo-laptop-4gb", profiles)
        default = profiles["sifo-default"]
        laptop = profiles["sifo-laptop-4gb"]
        self.assertEqual(default, laptop)

    def test_installer_fails_closed_without_physical_vulkan_gpu(self):
        source = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertIn("CPU mode is forbidden", source)
        self.assertIn("No physical Vulkan GPU was detected", source)
        self.assertIn("libggml-vulkan.so", source)

    def test_installer_forces_vulkan_and_grants_drm_access(self):
        source = (ROOT / "install.sh").read_text(encoding="utf-8")
        required = [
            'Environment="OLLAMA_HOST=0.0.0.0:11434"',
            'Environment="OLLAMA_ORIGINS=*"',
            'Environment="OLLAMA_VULKAN=1"',
            'Environment="OLLAMA_IGPU_ENABLE=1"',
            'Environment="OLLAMA_FLASH_ATTENTION=1"',
            'Environment="OLLAMA_KV_CACHE_TYPE=q4_0"',
            'Environment="OLLAMA_CONTEXT_LENGTH=262144"',
            'Environment="OLLAMA_MAX_LOADED_MODELS=1"',
            'Environment="OLLAMA_NUM_PARALLEL=1"',
            'Environment="OLLAMA_GPU_OVERHEAD=0"',
            'Environment="OLLAMA_KEEP_ALIVE=-1"',
            'Environment="OLLAMA_LOAD_TIMEOUT=5m"',
            "MemoryHigh=3300M", "MemoryMax=6500M", "MemorySwapMax=6144M", "OOMScoreAdjust=500",
        ]
        for item in required:
            with self.subTest(item=item):
                self.assertIn(item, source)
        self.assertIn("SIFO_FORCE_OLLAMA_VULKAN=1", source)
        self.assertIn("libggml-vulkan.so", source)
        self.assertIn("CPU mode is forbidden", source)
        self.assertNotIn("ollama.com/install.sh", source)



    def test_installer_uses_one_exit_trap_for_both_temporary_paths(self):
        source = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertIn("cleanup_installer_tmp_files() {", source)
        self.assertIn("trap cleanup_installer_tmp_files EXIT", source)
        self.assertIn('if [ -n "${OLLAMA_TMP:-}" ]', source)
        self.assertIn('if [ -n "${SUDOERS_TMP:-}" ]', source)
        self.assertNotIn("trap - EXIT", source)
        self.assertNotIn('trap \'rm -rf "$OLLAMA_TMP"\' EXIT', source)
        self.assertNotIn('trap \'rm -f "$SUDOERS_TMP"\' EXIT', source)
        self.assertIn('SUDOERS_TMP=""', source)

    def test_installer_uses_app_user_helper_for_cleanup_and_real_inventory_newlines(self):
        source = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertIn('run_as_app_user rm -f', source)
        self.assertNotIn('runuser -u "$RUN_USER" -- rm -f', source)
        self.assertIn('printf \'%s\\n\' "$inventory" |', source)
        self.assertNotIn('printf \'%s\\\\n\' "$inventory" |', source)

    def test_uninstaller_purge_is_independent_of_cache_cleanup_choice(self):
        source = (ROOT / "uninstaller.sh").read_text(encoding="utf-8")
        self.assertIn('if [ "$PURGE" -eq 1 ] && [ "$DO_CACHE" -eq 0 ]; then', source)
        self.assertIn('$SUDO rm -rf --one-file-system -- "$DIR"', source)
        self.assertIn('if [ "$PURGE" -eq 1 ] && { [ "$DO_SERVICES" -ne 1 ] || [ "$DO_TOOLS" -ne 1 ] || [ "$DO_DESKTOP" -ne 1 ]; }; then', source)

    def test_transient_sqlite_wal_shm_files_are_not_tracked(self):
        result = subprocess.run(
            ["git", "ls-files"], cwd=ROOT, text=True, capture_output=True, check=True
        )
        tracked = result.stdout.splitlines()
        transient = [
            path for path in tracked
            if path.startswith("vaults/core-brain/.brain.sqlite3.")
            and path.endswith(("-wal", "-shm"))
        ]
        self.assertEqual(transient, [])
        ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("vaults/core-brain/.brain.sqlite3.*-wal", ignore)
        self.assertIn("vaults/core-brain/.brain.sqlite3.*-shm", ignore)
        self.assertIn("vaults/core-brain/brain.sqlite3.7z", ignore)


class SystemToolSecurityTests(unittest.TestCase):
    def test_override_repair_detects_any_difference_from_exact_user_profile(self):
        profile = json.loads((ROOT / "profiles" / "sifo-default.json").read_text(encoding="utf-8"))
        lines = [line for line in profile["systemd_override"] if line != 'Environment="OLLAMA_HOST=0.0.0.0:11434"']
        lines.append('Environment="OLLAMA_HOST=127.0.0.1:11434"')
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as stream:
            stream.write("\n".join(lines) + "\n")
            path = stream.name
        try:
            with patch.object(sistem_tool, "OVERRIDE_PATH", path):
                status, missing, _extra = sistem_tool.cek_override(profile)
            self.assertEqual(status, "beda")
            self.assertEqual(missing.get("OLLAMA_HOST"), "0.0.0.0:11434")
        finally:
            Path(path).unlink(missing_ok=True)


class InstallerDocumentationTests(unittest.TestCase):
    def test_installation_guides_match_the_current_six_choice_menu_and_standalone_submenu(self):
        root = ROOT
        installer = (root / "install.sh").read_text(encoding="utf-8")
        standalone = (root / "install-sifo-super-chat.sh").read_text(encoding="utf-8")
        help_doc = (root / "HELP.md").read_text(encoding="utf-8")
        technical = (root / "TECHNICAL-REFERENCE.md").read_text(encoding="utf-8")
        readme = (root / "README.md").read_text(encoding="utf-8")
        install_guide = (root / "docs/INSTALL-SIFO-ONLY.md").read_text(encoding="utf-8")
        checklist = (root / "docs/RELEASE-CHECKLIST.md").read_text(encoding="utf-8")
        testing = (root / "TESTING.md").read_text(encoding="utf-8")
        controller = (root / "sifo-ctl.sh").read_text(encoding="utf-8")

        self.assertIn("Pilihan [1/2/3/4/5/6] (default 4)", installer)
        self.assertIn("Pilihan [1/2] (default 2)", installer)
        self.assertIn("main-menu option 3, then submenu option 1", installer)
        self.assertIn("select 1 in the SIFO standalone submenu", standalone)
        self.assertIn("Custom AI Models page", standalone)
        self.assertIn("-h|--help|help)", controller)
        self.assertIn("stop-deps", controller)
        for document in (help_doc, technical, readme, install_guide):
            self.assertIn("sifo core", document.lower())
            self.assertIn("Standalone", document)
            self.assertIn("submenu", document.lower())
        self.assertIn("six main-menu choices", technical)
        self.assertIn("enam pilihan menu utama", technical)
        self.assertIn("six choices", help_doc)
        self.assertIn("enam pilihan", help_doc)
        self.assertIn("all six main installer menu choices", checklist)
        self.assertIn("Documentation/help regression tests", testing)
        self.assertIn("install-sifo-super-chat.sh --help", testing)
        self.assertIn("sifo-ctl.sh --help", testing)
        self.assertNotIn("offers five profiles", technical)
        self.assertNotIn("menampilkan lima profil", help_doc)
        self.assertNotIn("choose one of five profiles", help_doc)




class StandaloneInstallerPythonBlockTests(unittest.TestCase):
    def test_brain_config_atomic_write_imports_os(self):
        source = (ROOT / "install-sifo-super-chat.sh").read_text(encoding="utf-8")
        lines = source.splitlines()
        start = next(
            i for i, line in enumerate(lines)
            if line.strip() == 'as_user python3 - "$DIR/brain_config.json" <<\'PYCONFIG\''
        )
        end = next(i for i in range(start + 1, len(lines)) if lines[i].strip() == "PYCONFIG")
        block = "\n".join(lines[start + 1:end])
        self.assertRegex(block, r"(?m)^import\s+.*\bos\b")
        self.assertLess(block.index("import os"), block.index("os.fdopen"))
        self.assertIn("f.flush()", block)
        self.assertIn("os.fsync(f.fileno())", block)
        self.assertIn("pathlib.Path(tmp).replace(path)", block)


if __name__ == "__main__":
    unittest.main()
