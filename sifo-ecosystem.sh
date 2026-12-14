#!/usr/bin/env bash
# SIFO ecosystem manager — Debian/GNU/Linux, user-scoped and non-destructive.
# Existing services/configuration are reused; missing components require per-component confirmation.
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
USER_NAME="${SUDO_USER:-${USER:-$(id -un)}}"
USER_HOME="$(getent passwd "$USER_NAME" | cut -d: -f6)"
USER_HOME="${USER_HOME:-$HOME}"
HERMES_HOME="${HERMES_HOME:-$USER_HOME/.hermes}"
WEBUI_DIR="${SIFO_HERMES_WEBUI_DIR:-$USER_HOME/hermes-webui}"
OPENCODE_PORT="${SIFO_OPENCODE_PORT:-49374}"
WEBUI_PORT="${SIFO_MODIFIED_WEBUI_PORT:-8787}"
RUNTIME="/run/user/$(id -u "$USER_NAME" 2>/dev/null || id -u)"

user_systemctl() {
  if [[ "$(id -un)" == "$USER_NAME" ]]; then
    XDG_RUNTIME_DIR="$RUNTIME" DBUS_SESSION_BUS_ADDRESS="unix:path=$RUNTIME/bus" systemctl --user "$@"
  elif [[ -S "$RUNTIME/bus" ]]; then
    sudo -u "$USER_NAME" env XDG_RUNTIME_DIR="$RUNTIME" DBUS_SESSION_BUS_ADDRESS="unix:path=$RUNTIME/bus" systemctl --user "$@"
  else
    return 1
  fi
}
run_as_user() {
  if [[ "$(id -un)" == "$USER_NAME" ]]; then
    HOME="$USER_HOME" "$@"
  else
    sudo -u "$USER_NAME" env HOME="$USER_HOME" XDG_RUNTIME_DIR="$RUNTIME" DBUS_SESSION_BUS_ADDRESS="unix:path=$RUNTIME/bus" "$@"
  fi
}
user_bin_path() {
  local login_path=""
  login_path="$(run_as_user bash -lc 'printf "%s" "$PATH"' 2>/dev/null || true)"
  printf '%s' "$USER_HOME/.local/bin:$USER_HOME/.hermes/bin:$USER_HOME/.opencode/bin:$USER_HOME/.local/share/uv/tools/hermes-agent/bin:$USER_HOME/.local/pipx/venvs/hermes-agent/bin:$USER_HOME/.cargo/bin:$USER_HOME/.npm-global/bin:$login_path:/usr/local/bin:/usr/bin:/bin"
}
gateway_unit_for_scope() {
  local scope="$1" files="" loaded="" listing="" found=""
  if [[ "$scope" == user ]]; then
    files="$(user_systemctl list-unit-files --no-legend --no-pager 'hermes-gateway*.service' 2>/dev/null || true)"
    loaded="$(user_systemctl list-units --all --no-legend --no-pager 'hermes-gateway*.service' 2>/dev/null || true)"
  else
    files="$(systemctl_root list-unit-files --no-legend --no-pager 'hermes-gateway*.service' 2>/dev/null || true)"
    loaded="$(systemctl_root list-units --all --no-legend --no-pager 'hermes-gateway*.service' 2>/dev/null || true)"
  fi
  listing="\${files}"$'\n'"\${loaded}"
  found="$(printf '%s\n' "$listing" | awk '$1 ~ /^hermes-gateway.*\.service$/ {print $1}' | sort -u | awk 'NR==1 {first=$0} $0=="hermes-gateway.service" {exact=$0} END {if (exact != "") print exact; else if (first != "") print first}')"
  if [[ -n "$found" ]]; then
    printf '%s' "$found"
  elif [[ "$scope" == user ]] && user_systemctl cat hermes-gateway.service >/dev/null 2>&1; then
    printf '%s' "hermes-gateway.service"
  elif [[ "$scope" == system ]] && systemctl_root cat hermes-gateway.service >/dev/null 2>&1; then
    printf '%s' "hermes-gateway.service"
  elif [[ "$scope" == user ]] && user_systemctl cat hermes.service >/dev/null 2>&1; then
    # Older Hermes Agent releases used hermes.service. Recognize it without
    # renaming, migrating, deleting, or regenerating the user's unit.
    printf '%s' "hermes.service"
  elif [[ "$scope" == system ]] && systemctl_root cat hermes.service >/dev/null 2>&1; then
    printf '%s' "hermes.service"
  fi
}
user_has_command() {
  run_as_user env PATH="$(user_bin_path)" bash -c 'command -v "$1" >/dev/null 2>&1' _ "$1"
}
user_command_path() {
  run_as_user env PATH="$(user_bin_path)" bash -c 'command -v "$1"' _ "$1"
}
agent_unit_for_scope() {
  local scope="$1"
  if [[ "$scope" == user ]] && user_systemctl cat hermes-agent.service >/dev/null 2>&1; then
    printf '%s' "hermes-agent.service"
  elif [[ "$scope" == system ]] && systemctl_root cat hermes-agent.service >/dev/null 2>&1; then
    printf '%s' "hermes-agent.service"
  fi
}
systemd_unit_is_active() {
  local scope="$1" unit="$2"
  if [[ "$scope" == user ]]; then
    user_systemctl is-active --quiet "$unit"
  else
    systemctl_root is-active --quiet "$unit"
  fi
}
show_unit_diagnostics() {
  local scope="$1" unit="$2"
  say "=== DIAGNOSTIK SYSTEMD: $unit ($scope) ==="
  if [[ "$scope" == user ]]; then
    user_systemctl --no-pager --full status "$unit" 2>&1 || true
    run_as_user journalctl --user -u "$unit" -n 45 --no-pager 2>&1 || true
  else
    systemctl_root --no-pager --full status "$unit" 2>&1 || true
    if (( EUID == 0 )); then
      journalctl -u "$unit" -n 45 --no-pager 2>&1 || true
    else
      sudo journalctl -u "$unit" -n 45 --no-pager 2>&1 || true
    fi
  fi
}
systemctl_root() { if (( EUID == 0 )); then systemctl "$@"; else sudo systemctl "$@"; fi; }
has_sys_unit() { systemctl_root cat "$1" >/dev/null 2>&1; }
has_user_unit() { user_systemctl cat "$1" >/dev/null 2>&1; }
port_open() { ss -H -ltn 2>/dev/null | grep -Eq ":${1}([[:space:]]|$)"; }
webui_healthy() {
  command -v curl >/dev/null 2>&1 || return 1
  curl -fsS --max-time 3 -o /dev/null "http://127.0.0.1:${WEBUI_PORT}/health"
}
webui_report_readiness() {
  local payload
  payload="$(curl -fsS --max-time 5 "http://127.0.0.1:${WEBUI_PORT}/api/onboarding/status" 2>/dev/null)" || {
    say "WEBUI API: /api/onboarding/status tidak tersedia; periksa log WebUI."
    return 1
  }
  printf '%s' "$payload" | python3 -c '
import json, sys
try:
    d = json.load(sys.stdin)
    system = d.get("system", {}) or {}
    fields = ("hermes_found", "imports_ok", "provider_configured", "provider_ready", "chat_ready")
    for key in fields:
        value = system.get(key, "unknown")
        print(f"  {key}: {value}")
    ready = system.get("chat_ready") is True
    raise SystemExit(0 if ready else 1)
except (ValueError, TypeError, AttributeError):
    print("  onboarding payload tidak valid")
    raise SystemExit(2)
'
}
wait_for_webui_health() {
  local attempt
  for ((attempt=0; attempt<40; attempt++)); do
    webui_healthy && return 0
    sleep 0.5
  done
  return 1
}
say() { printf '%s\n' "$*"; }
core_profile_active() {
  [[ -f "$USER_HOME/.config/sifo/install-profile" ]] &&
    grep -qx 'core' "$USER_HOME/.config/sifo/install-profile"
}

animate_component() {
  local label="$1"
  # Reuse the same dependency-free 3D renderer for every optional component.
  if [[ -f "$ROOT/sifo-ascii-fx.py" ]] && command -v python3 >/dev/null 2>&1; then
    python3 "$ROOT/sifo-ascii-fx.py" "SIFO COMPONENT | $label" || true
  fi
}

webui_dir() {
  for d in "$WEBUI_DIR" "$USER_HOME/src/hermes-webui" "$USER_HOME/project/hermes-webui" "$HERMES_HOME/hermes-webui" "$ROOT/hermes-webui"; do
    [[ -x "$d/ctl.sh" ]] && { printf '%s' "$d"; return 0; }
  done
  return 1
}
opencode_pid() {
  local pfile="$USER_HOME/.local/state/sifo/opencode-web.pid" p="" command_line=""
  [[ -r "$pfile" ]] && p="$(cat "$pfile" 2>/dev/null || true)"
  [[ "$p" =~ ^[0-9]+$ ]] || return 1
  kill -0 "$p" 2>/dev/null || return 1
  command_line="$(ps -p "$p" -o args= 2>/dev/null || true)"
  [[ "$command_line" == *opencode* && ( "$command_line" == *serve* || "$command_line" == *web* ) ]]
}

remove_sifo_webui_lan_override() {
  local scope="$1" target=""
  if [[ "$scope" == user ]]; then
    target="$USER_HOME/.config/systemd/user/hermes-webui.service.d/90-sifo-lan.conf"
    if run_as_user test -f "$target" && run_as_user grep -qF 'Environment=HERMES_WEBUI_HOST=0.0.0.0' "$target"; then
      run_as_user rm -f "$target"
      run_as_user rmdir --ignore-fail-on-non-empty "$(dirname "$target")" 2>/dev/null || true
    fi
    user_systemctl daemon-reload
  else
    target="/etc/systemd/system/hermes-webui.service.d/90-sifo-lan.conf"
    if [[ -f "$target" ]] && grep -qF 'Environment=HERMES_WEBUI_HOST=0.0.0.0' "$target"; then
      if (( EUID == 0 )); then rm -f "$target"; else sudo rm -f "$target"; fi
      if (( EUID == 0 )); then rmdir --ignore-fail-on-non-empty "$(dirname "$target")" 2>/dev/null || true; else sudo rmdir --ignore-fail-on-non-empty "$(dirname "$target")" 2>/dev/null || true; fi
    fi
    systemctl_root daemon-reload
  fi
}

start_existing_webui_unit() {
  local scope="$1" unit_state=""
  # Only start/restart the existing unit. Do not rewrite bind settings or
  # systemd drop-ins during a service-state repair.
  if [[ "$scope" == user ]]; then
    unit_state="$(user_systemctl is-active hermes-webui.service 2>/dev/null || true)"
    if [[ "$unit_state" == active || "$unit_state" == activating ]]; then
      user_systemctl restart hermes-webui.service
    else
      [[ "$unit_state" != failed ]] || user_systemctl reset-failed hermes-webui.service 2>/dev/null || true
      user_systemctl start hermes-webui.service
    fi
  else
    unit_state="$(systemctl_root is-active hermes-webui.service 2>/dev/null || true)"
    if [[ "$unit_state" == active || "$unit_state" == activating ]]; then
      systemctl_root restart hermes-webui.service
    else
      [[ "$unit_state" != failed ]] || systemctl_root reset-failed hermes-webui.service 2>/dev/null || true
      systemctl_root start hermes-webui.service
    fi
  fi
}

start_opencode_web() {
  local binary unit_file unit_exec
  if ! user_has_command opencode; then
    say "SKIP: OpenCode CLI belum terpasang."
    return 0
  fi
  binary="$(user_command_path opencode)"
  unit_file="$USER_HOME/.config/systemd/user/opencode-web.service"

  # Migrate only the legacy OpenCode process tracked by this manager. Unknown
  # listeners on the configured port are never killed or adopted.
  if ! has_user_unit opencode-web.service && port_open "$OPENCODE_PORT"; then
    if opencode_pid; then
      local legacy_pid legacy_command legacy_wait=0
      legacy_pid="$(run_as_user cat "$USER_HOME/.local/state/sifo/opencode-web.pid" 2>/dev/null || true)"
      legacy_command="$(run_as_user ps -p "$legacy_pid" -o args= 2>/dev/null || true)"
      if [[ "$legacy_pid" =~ ^[0-9]+$ && "$legacy_command" == *opencode* && ( "$legacy_command" == *serve* || "$legacy_command" == *web* ) ]]; then
        say "MIGRATE: menghentikan OpenCode Web PID lama yang dikelola SIFO sebelum memindahkannya ke systemd."
        run_as_user kill "$legacy_pid" 2>/dev/null || true
        while run_as_user kill -0 "$legacy_pid" 2>/dev/null && [[ "$legacy_wait" -lt 30 ]]; do
          sleep 0.2
          legacy_wait=$((legacy_wait+1))
        done
        if run_as_user kill -0 "$legacy_pid" 2>/dev/null; then
          legacy_command="$(run_as_user ps -p "$legacy_pid" -o args= 2>/dev/null || true)"
          if [[ "$legacy_command" == *opencode* && ( "$legacy_command" == *serve* || "$legacy_command" == *web* ) ]]; then
            run_as_user kill -9 "$legacy_pid" 2>/dev/null || true
          fi
        fi
        run_as_user rm -f "$USER_HOME/.local/state/sifo/opencode-web.pid" 2>/dev/null || true
      else
        say "SKIP: port OpenCode dipakai proses yang tidak cocok dengan PID terkelola; tidak disentuh."
        return 1
      fi
    else
      say "KEEP: port OpenCode $OPENCODE_PORT sudah dipakai proses lain; tidak membuat unit kedua."
      return 0
    fi
  fi

  if has_user_unit opencode-web.service; then
    unit_exec="$(user_systemctl show opencode-web.service -p ExecStart --value 2>/dev/null || true)"
    if [[ "$unit_exec" != *opencode* || "$unit_exec" != *serve* ]]; then
      say "SKIP: opencode-web.service sudah ada tetapi bukan unit OpenCode Web yang dikenali; tidak diubah."
      return 1
    fi
  else
    run_as_user mkdir -p "$(dirname "$unit_file")"
    run_as_user tee "$unit_file" >/dev/null <<EOF
[Unit]
Description=OpenCode Web (SIFO managed)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
ExecStart=$binary serve --hostname 0.0.0.0 --port $OPENCODE_PORT
Restart=on-failure
RestartSec=3

[Install]
WantedBy=default.target
EOF
    user_systemctl daemon-reload || { say "ERROR: user systemd daemon-reload gagal untuk OpenCode."; return 1; }
  fi

  user_systemctl start opencode-web.service || {
    say "ERROR: OpenCode Web gagal start melalui systemd user."
    run_as_user journalctl --user -u opencode-web.service -n 25 --no-pager 2>/dev/null || true
    return 1
  }
  if user_systemctl is-active --quiet opencode-web.service && port_open "$OPENCODE_PORT"; then
    say "OK: OpenCode Web aktif melalui opencode-web.service pada port $OPENCODE_PORT (password authentication tetap aktif)."
    return 0
  fi
  say "ERROR: opencode-web.service belum sehat/listen pada port $OPENCODE_PORT."
  return 1
}
sifo_root() {
  for d in "${SIFO_ROOT:-}" "$ROOT" "$USER_HOME/project/sifo-super-chat" "$USER_HOME/sifo-super-chat" "$USER_HOME/src/sifo-super-chat"; do
    [[ -f "$d/deploy/litellm_config.yaml" ]] && { printf '%s' "$d"; return 0; }
  done
  return 1
}

status_one() {
  local label="$1" unit_kind="$2" unit="$3" port="$4" extra="${5:-}"
  local state="TIDAK ADA" unit_state=""; 
  if [[ "$unit_kind" == system ]] && has_sys_unit "$unit"; then
    unit_state="$(systemctl_root is-active "$unit" 2>/dev/null || true)"
    state="TERPASANG / ${unit_state:-mati}"
  elif [[ "$unit_kind" == user ]] && has_user_unit "$unit"; then
    unit_state="$(user_systemctl is-active "$unit" 2>/dev/null || true)"
    state="TERPASANG / ${unit_state:-mati}"
  elif [[ -n "$extra" ]] && eval "$extra"; then
    state="TERSEDIA"
  fi
  if [[ -n "$port" ]] && port_open "$port"; then state="$state; port $port AKTIF"; fi
  printf '  %-22s %s\n' "$label" "$state"
}

bridge_diagnose() {
  local unit="hermes-lan-bridge.service" state fragment execstart userstate target_port="8787"
  say "=== DIAGNOSTIK SOCAT LAN BRIDGE SIFO (SYSTEM) ==="
  if ! has_sys_unit "$unit"; then
    say "UNIT: TIDAK DITEMUKAN di system scope."
    return 1
  fi
  state="$(systemctl_root show "$unit" --no-pager -p LoadState -p ActiveState -p SubState -p Result -p ExecMainCode -p ExecMainStatus --value 2>&1 | paste -sd '/' -)"
  fragment="$(systemctl_root show "$unit" -p FragmentPath --value 2>/dev/null)"
  execstart="$(systemctl_root show "$unit" -p ExecStart --value 2>/dev/null)"
  printf 'STATUS AKTUAL : %s\nUNIT FILE     : %s\nEXECSTART     : %s\n' "$state" "${fragment:-unknown}" "${execstart:-unknown}"
  if command -v socat >/dev/null 2>&1; then
    printf 'SOCAT         : %s\n' "$(command -v socat)"
  else
    printf 'SOCAT         : TIDAK TERPASANG\n'
  fi
  if command -v ss >/dev/null 2>&1; then
    printf 'PORT 8888     : '
    ss -ltnp 2>/dev/null | awk '$4 ~ /:8888$/ {print; found=1} END {if (!found) print "CLOSED"}'
    printf 'PORT 8787     : '
    ss -ltnp 2>/dev/null | awk '$4 ~ /:8787$/ {print; found=1} END {if (!found) print "CLOSED"}'
  fi
  printf 'WEBUI HEALTH  : '
  if webui_healthy; then printf 'OK (/health HTTP 200)\n'; else printf 'FAILED / not responding\n'; fi
  printf '\n--- UNIT CONTENT ---\n'
  systemctl_root cat "$unit" --no-pager 2>&1 || true
  printf '\n--- JOURNAL TERAKHIR (60 BARIS) ---\n'
  if (( EUID == 0 )); then journalctl -u "$unit" -n 60 --no-pager 2>&1 || true
  else sudo journalctl -u "$unit" -n 60 --no-pager 2>&1 || true
  fi
  printf '\n--- TARGET WEBUI LOOPBACK ---\n'
  if command -v curl >/dev/null 2>&1; then
    curl -sS --max-time 3 -o /dev/null -w '127.0.0.1:8787 HTTP %{http_code}\n' http://127.0.0.1:8787/ 2>&1 || true
  fi
  case "$state" in
    *failed*) say "HASIL: systemd mencatat unit FAILED. Penyebab pastinya ada pada journal di atas; tidak menebak atau mengubah unit." ;;
    *) say "HASIL: Bridge hanya meneruskan LAN TCP/8888 ke SIFO WebUI modifan TCP/8787; periksa status target dan journal di atas." ;;
  esac
}

cmd_status() {
  say "=== SIFO ECOSYSTEM STATUS ==="
  status_one "SIFO Super Chat Web UI" system sifo-super-chat.service 7779
  status_one "SIFO Git/SQLite Orchestrator" system sifo-git-orchestrator.service 0
  status_one "Ollama (Vulkan existing)" system ollama.service 11434
  if has_user_unit litellm.service && user_systemctl is-active --quiet litellm.service 2>/dev/null; then
    status_one "LiteLLM existing" user litellm.service 4000
  elif has_sys_unit litellm.service && systemctl_root is-active --quiet litellm.service 2>/dev/null; then
    status_one "LiteLLM existing" system litellm.service 4000
  elif has_user_unit litellm.service; then
    status_one "LiteLLM existing" user litellm.service 4000
  elif has_sys_unit litellm.service; then
    status_one "LiteLLM existing" system litellm.service 4000
  else
    status_one "LiteLLM SIFO unit" system sifo-litellm.service 4000
  fi
  local gateway_user_unit gateway_system_unit gateway_scope gateway_unit
  local agent_user_unit agent_system_unit
  gateway_user_unit="$(gateway_unit_for_scope user || true)"
  gateway_system_unit="$(gateway_unit_for_scope system || true)"
  gateway_scope="" gateway_unit=""
  if [[ -n "$gateway_user_unit" ]] && user_systemctl is-active --quiet "$gateway_user_unit" 2>/dev/null; then
    gateway_scope=user; gateway_unit="$gateway_user_unit"
  elif [[ -n "$gateway_system_unit" ]] && systemctl_root is-active --quiet "$gateway_system_unit" 2>/dev/null; then
    gateway_scope=system; gateway_unit="$gateway_system_unit"
  elif [[ -n "$gateway_user_unit" ]]; then
    gateway_scope=user; gateway_unit="$gateway_user_unit"
  elif [[ -n "$gateway_system_unit" ]]; then
    gateway_scope=system; gateway_unit="$gateway_system_unit"
  fi
  if [[ -n "$gateway_unit" ]]; then
    status_one "Hermes Gateway ($gateway_unit)" "$gateway_scope" "$gateway_unit" 8000
    if [[ -n "$gateway_user_unit" && -n "$gateway_system_unit" ]]; then
      say "  WARNING: Hermes Gateway user + system units sama-sama terpasang; unit aktif diprioritaskan, keduanya tidak dihapus."
    fi
  else
    status_one "Hermes Gateway existing" user hermes-gateway.service 8000
  fi
  if has_user_unit hermes-webui.service; then
    status_one "SIFO WebUI modifan" user hermes-webui.service "$WEBUI_PORT"
  elif d="$(webui_dir 2>/dev/null)"; then
    "$d/ctl.sh" status 2>/dev/null || true
  else
    status_one "SIFO WebUI modifan" user hermes-webui.service "$WEBUI_PORT"
  fi
  if user_has_command hermes; then
    say "  Hermes Agent CLI        TERPASANG ($(user_command_path hermes))"
  else
    say "  Hermes Agent CLI        TIDAK TERDETEKSI DI PATH (tidak otomatis dipasang)"
  fi
  agent_user_unit="$(agent_unit_for_scope user || true)"
  agent_system_unit="$(agent_unit_for_scope system || true)"
  if [[ -n "$agent_user_unit" ]]; then
    status_one "Hermes Agent systemd" user "$agent_user_unit" 0
  elif [[ -n "$agent_system_unit" ]]; then
    status_one "Hermes Agent systemd" system "$agent_system_unit" 0
  else
    say "  Hermes Agent systemd    Tidak ada unit hermes-agent.service terdaftar."
  fi
  status_one "Hermes LAN Bridge" system hermes-lan-bridge.service 8888
  status_one "OpenCode Web" user opencode-web.service "$OPENCODE_PORT"
  # LAN Bridge is optional. Its absence must not make the whole ecosystem
  # status command return failure or hide the Hermes/OpenCode results.
  bridge_diagnose || true
  if user_has_command opencode; then
    say "  OpenCode CLI             TERPASANG ($(user_command_path opencode))"
  else
    say "  OpenCode CLI             TIDAK ADA"
  fi
}

start_unit_if_present() {
  local kind="$1" unit="$2"
  if [[ "$kind" == system ]] && has_sys_unit "$unit"; then
    systemctl_root start "$unit"
    say "OK: $unit (system)"
  elif [[ "$kind" == user ]] && has_user_unit "$unit"; then
    user_systemctl start "$unit"
    say "OK: $unit (user)"
  else
    say "SKIP: $unit belum terpasang; tidak memasang otomatis."
  fi
}

# Start scope is persisted by install.sh / manual component choices.
# "all" means INSTALL ALL and INSTALL SKIP; manual contains explicit selections.
start_component_selected() {
  local wanted="$1" profile="$USER_HOME/.config/sifo/start-components"
  [[ -r "$profile" ]] || return 1
  grep -qx 'all' "$profile" && return 0
  grep -qxF "$wanted" "$profile"
}
record_start_component() {
  local component="$1" profile="$USER_HOME/.config/sifo/start-components"
  mkdir -p "$(dirname "$profile")"
  [[ -f "$profile" ]] || : > "$profile"
  [[ "$(cat "$profile")" == all ]] && return 0
  grep -qxF "$component" "$profile" || printf '%s\n' "$component" >> "$profile"
}

cmd_start() {
  local failures=0
  # SIFO core dependencies are always started in every installation profile.
  if has_sys_unit ollama.service; then
    systemctl_root start ollama.service || { say "ERROR: Ollama gagal start."; failures=1; }
  elif port_open 11434; then say "OK: Ollama sudah berjalan pada port 11434."
  else say "SKIP: Ollama belum terpasang."; fi
  if has_user_unit litellm.service; then
    user_systemctl start litellm.service || { say "ERROR: LiteLLM user service gagal start."; failures=1; }
  elif has_sys_unit litellm.service; then
    systemctl_root start litellm.service || { say "ERROR: LiteLLM system service gagal start."; failures=1; }
  elif has_sys_unit sifo-litellm.service; then
    systemctl_root start sifo-litellm.service || { say "ERROR: SIFO LiteLLM gagal start."; failures=1; }
  elif port_open 4000; then say "OK: LiteLLM sudah berjalan."
  else say "SKIP: LiteLLM belum terpasang."; fi

  if core_profile_active; then
    say "Profil SIFO-only: tidak ada Hermes/OpenCode/Bridge yang dijalankan."
    return "$failures"
  fi

  # Gateway is a dependency of either selected Hermes WebUI. Detect both
  # the default unit and profile-specific unit names generated by Hermes.
  if start_component_selected gateway || start_component_selected webui; then
    local gateway_user_unit gateway_system_unit
    gateway_user_unit="$(gateway_unit_for_scope user || true)"
    gateway_system_unit="$(gateway_unit_for_scope system || true)"
    if [[ -n "$gateway_user_unit" ]] && user_systemctl is-active --quiet "$gateway_user_unit" 2>/dev/null; then
      say "KEEP: Hermes Gateway user $gateway_user_unit sudah active; tidak menyalakan unit system kedua."
    elif [[ -n "$gateway_system_unit" ]] && systemctl_root is-active --quiet "$gateway_system_unit" 2>/dev/null; then
      say "KEEP: Hermes Gateway system $gateway_system_unit sudah active; tidak menyalakan unit user kedua."
    elif [[ -n "$gateway_user_unit" ]]; then
      user_systemctl start "$gateway_user_unit" || { say "ERROR: Hermes Gateway user service $gateway_user_unit gagal start."; failures=1; }
    elif [[ -n "$gateway_system_unit" ]]; then
      systemctl_root start "$gateway_system_unit" || { say "ERROR: Hermes Gateway system service $gateway_system_unit gagal start."; failures=1; }
    elif user_has_command hermes; then
      run_as_user env HOME="$USER_HOME" HERMES_HOME="$HERMES_HOME" PATH="$(user_bin_path)" bash -c 'hermes gateway start' || { say "ERROR: Hermes Gateway gagal start."; failures=1; }
    else say "SKIP: Hermes Gateway/unit existing tidak terdeteksi; tidak install otomatis."; fi
    if user_has_command hermes; then native_webui_prepare_local || { say "ERROR: Hermes native Webapp belum siap."; failures=1; }; fi
  else say "SKIP: Hermes Gateway/native Webapp tidak dipilih pada profil manual."; fi

  if start_component_selected webui; then
    if has_user_unit hermes-webui.service || has_sys_unit hermes-webui.service || webui_dir >/dev/null 2>&1; then
      cmd_webui_restart || { say "ERROR: modified Hermes WebUI belum sehat; LAN Bridge tidak dinyalakan."; failures=1; }
    else say "SKIP: modified Hermes WebUI belum terpasang."; fi
  else say "SKIP: modified Hermes WebUI tidak dipilih pada profil manual."; fi

  if start_component_selected opencode; then start_opencode_web || failures=1
  else say "SKIP: OpenCode Web tidak dipilih pada profil manual."; fi
  say "START selesai: hanya komponen terpilih dan dependensinya yang diproses."
  return "$failures"
}
unit_active_state() {
  local scope="$1" unit="$2"
  if [[ "$scope" == system ]]; then
    systemctl_root show "$unit" -p ActiveState --value 2>/dev/null || printf '%s' "unknown"
  else
    user_systemctl show "$unit" -p ActiveState --value 2>/dev/null || printf '%s' "unknown"
  fi
}

unit_is_stopped() {
  case "$1" in
    inactive|failed|not-found) return 0 ;;
    *) return 1 ;;
  esac
}

managed_companion_unit() {
  local scope="$1" unit="$2" execstart="" description=""
  if [[ "$scope" == system ]]; then
    execstart="$(systemctl_root show "$unit" -p ExecStart --value 2>/dev/null || true)"
    description="$(systemctl_root show "$unit" -p Description --value 2>/dev/null || true)"
  else
    execstart="$(user_systemctl show "$unit" -p ExecStart --value 2>/dev/null || true)"
    description="$(user_systemctl show "$unit" -p Description --value 2>/dev/null || true)"
  fi
  case "$unit" in
    litellm.service)
      [[ "$execstart" == *"litellm"* && "$execstart" == *"litellm_config.yaml"* ]] ;;
    hermes-gateway.service)
      [[ "$execstart" == *"hermes"* && "$execstart" == *"gateway"* ]] ;;
    hermes-webui.service)
      [[ "$execstart" == *"hermes-webui"* || "$execstart" == *"/ctl.sh"* ]] ;;
    hermes-lan-bridge.service)
      [[ "$scope" == system && "$execstart" == *"socat"* \
        && "$execstart" == *"TCP-LISTEN:8888"* \
        && ( "$execstart" == *"TCP:127.0.0.1:8787"* || "$execstart" == *"TCP:127.0.0.1:8987"* ) ]] ;;
    opencode-web.service)
      [[ "$scope" == user && "$description" == "OpenCode Web (SIFO managed)" \
        && "$execstart" == *"opencode"* && "$execstart" == *"serve"* ]] ;;
    sifo-backup.timer|sifo-backup.service)
      [[ "$scope" == user && ( "$description" == *"SIFO"* || "$execstart" == *"sifo-backup"* ) ]] ;;
    *) return 1 ;;
  esac
}

stop_companion_unit() {
  local scope="$1" unit="$2" active="" n=0
  if [[ "$scope" == system ]]; then
    has_sys_unit "$unit" || { say "SKIP: $scope $unit belum terpasang."; return 0; }
  else
    has_user_unit "$unit" || { say "SKIP: $scope $unit belum terpasang atau user manager tidak tersedia."; return 0; }
  fi

  if ! managed_companion_unit "$scope" "$unit"; then
    say "PRESERVED: $scope $unit tidak cocok dengan definisi komponen SIFO; tidak disentuh."
    return 0
  fi

  active="$(unit_active_state "$scope" "$unit")"
  if unit_is_stopped "$active"; then
    say "OK: $scope $unit sudah berhenti (ActiveState=$active)."
    return 0
  fi

  say "STOP: $scope $unit (ActiveState=$active)."
  if [[ "$scope" == system ]]; then
    systemctl_root stop --no-block "$unit" || true
  else
    user_systemctl stop --no-block "$unit" || true
  fi

  while [[ "$n" -lt 25 ]]; do
    active="$(unit_active_state "$scope" "$unit")"
    unit_is_stopped "$active" && break
    sleep 1
    n=$((n+1))
  done

  if ! unit_is_stopped "$active"; then
    say "TIMEOUT: $scope $unit masih $active; SIGKILL hanya ke unit SIFO yang sudah diverifikasi."
    if [[ "$scope" == system ]]; then
      systemctl_root kill --kill-who=all --signal=SIGKILL "$unit" || true
      systemctl_root stop --no-block "$unit" || true
    else
      user_systemctl kill --kill-who=all --signal=SIGKILL "$unit" || true
      user_systemctl stop --no-block "$unit" || true
    fi
    n=0
    while [[ "$n" -lt 8 ]]; do
      active="$(unit_active_state "$scope" "$unit")"
      unit_is_stopped "$active" && break
      sleep 1
      n=$((n+1))
    done
  fi

  if unit_is_stopped "$active"; then
    say "VERIFIED: $scope $unit berhenti (ActiveState=$active)."
    return 0
  fi
  say "ERROR: $scope $unit masih aktif/transisi (ActiveState=$active)."
  return 1
}

cmd_stop() {
  local systemd_done="${SIFO_SYSTEMD_ALREADY_STOPPED:-0}"
  local failures=0 gateway_found=0 webui_found=0 pfile="$USER_HOME/.local/state/sifo/opencode-web.pid"
  local pid="" command_line="" state="" n=0

  # When the helper already stopped systemd units, still discover their
  # identities so the checkout's manual-process cleanup does not confuse a
  # stopped service unit with an absent component.
  if [[ "$systemd_done" == "1" ]]; then
    for scope in system user; do
      if [[ "$scope" == system ]]; then
        if has_sys_unit hermes-gateway.service && managed_companion_unit system hermes-gateway.service; then gateway_found=1; fi
        if has_sys_unit hermes-webui.service && managed_companion_unit system hermes-webui.service; then webui_found=1; fi
      elif [[ -S "$RUNTIME/bus" ]]; then
        if has_user_unit hermes-gateway.service && managed_companion_unit user hermes-gateway.service; then gateway_found=1; fi
        if has_user_unit hermes-webui.service && managed_companion_unit user hermes-webui.service; then webui_found=1; fi
      fi
    done
  fi

  # If the root helper has already verified the fixed system/user allowlist,
  # this function handles only manual CLI-launched processes and checkout tools.
  if [[ "$systemd_done" != "1" ]]; then
    # Stop only positively identified companion units. Generic unit names such
    # as litellm.service and hermes-webui.service are checked by ExecStart first.
    stop_companion_unit system hermes-lan-bridge.service || failures=1
    stop_companion_unit system litellm.service || failures=1
    stop_companion_unit system hermes-gateway.service || failures=1
    if has_sys_unit hermes-gateway.service && managed_companion_unit system hermes-gateway.service; then
      gateway_found=1
    fi
    stop_companion_unit system hermes-webui.service || failures=1
    if has_sys_unit hermes-webui.service && managed_companion_unit system hermes-webui.service; then
      webui_found=1
    fi

    if [[ -S "$RUNTIME/bus" ]]; then
      stop_companion_unit user litellm.service || failures=1
      stop_companion_unit user hermes-gateway.service || failures=1
      stop_companion_unit user hermes-webui.service || failures=1
      stop_companion_unit user opencode-web.service || failures=1
      stop_companion_unit user sifo-backup.timer || failures=1
      stop_companion_unit user sifo-backup.service || failures=1
      if has_user_unit hermes-gateway.service && managed_companion_unit user hermes-gateway.service; then
        gateway_found=1
      fi
      if has_user_unit hermes-webui.service && managed_companion_unit user hermes-webui.service; then
        webui_found=1
      fi
    else
      local user_units_found=0 unit
      for unit in litellm.service hermes-gateway.service hermes-webui.service opencode-web.service sifo-backup.timer sifo-backup.service; do
        if [[ -e "$USER_HOME/.config/systemd/user/$unit" || -L "$USER_HOME/.config/systemd/user/$unit" ]]; then
          user_units_found=1
        fi
      done
      if [[ "$user_units_found" -eq 1 ]]; then
        say "ERROR: user systemd unit file ditemukan tetapi bus $RUNTIME/bus tidak tersedia; user services tidak dapat diverifikasi."
        failures=1
      else
        say "INFO: user systemd manager tidak tersedia dan tidak ada unit SIFO di ~/.config/systemd/user."
      fi
    fi
  fi

  # If a Gateway endpoint remains, ask Hermes to stop its own CLI-launched
  # server. This never kills an unknown process by port or guessed PID.
  if port_open 8000 && user_has_command hermes; then
    if run_as_user env HOME="$USER_HOME" HERMES_HOME="$HERMES_HOME" bash -lc 'hermes gateway stop'; then
      say "STOPPED: Hermes Gateway through its own CLI."
      if port_open 8000; then
        say "ERROR: port 8000 masih terbuka setelah perintah Hermes Gateway stop."
        failures=1
      fi
    else
      say "ERROR: Hermes CLI gagal menghentikan Gateway yang masih mendengarkan port 8000."
      failures=1
    fi
  fi

  # Always ask the checked-out WebUI's own controller to clean up its manually
  # launched process, even if a systemd unit was also installed. The CLI uses
  # its own PID tracking; the final health check catches a process left behind.
  if d="$(webui_dir 2>/dev/null)"; then
    if ! run_as_user bash -c 'cd "$1" && ./ctl.sh stop' _ "$d"; then
      if webui_healthy; then
        say "ERROR: modified Hermes WebUI ctl.sh stop gagal dan endpoint masih sehat."
        failures=1
      else
        say "INFO: ctl.sh tidak menemukan proses manual yang perlu dihentikan."
      fi
    fi
    if webui_healthy; then
      say "ERROR: Hermes WebUI masih sehat pada port $WEBUI_PORT setelah Stop All."
      failures=1
    else
      say "VERIFIED: modified Hermes WebUI tidak lagi merespons health check."
    fi
  fi

  # Stop only the OpenCode PID recorded by this manager and verify its command.
  if [[ -r "$pfile" ]]; then
    pid="$(run_as_user cat "$pfile" 2>/dev/null || true)"
    if [[ "$pid" =~ ^[0-9]+$ ]] && run_as_user kill -0 "$pid" 2>/dev/null; then
      command_line="$(run_as_user ps -p "$pid" -o args= 2>/dev/null || true)"
      if [[ "$command_line" == *opencode* && ( "$command_line" == *serve* || "$command_line" == *web* ) ]]; then
        run_as_user kill "$pid" 2>/dev/null || true
        n=0
        while run_as_user kill -0 "$pid" 2>/dev/null && [[ "$n" -lt 30 ]]; do
          state="$(run_as_user ps -p "$pid" -o stat= 2>/dev/null | tr -d ' ' || true)"
          [[ "$state" == Z* ]] && break
          sleep 0.2
          n=$((n+1))
        done
        if run_as_user kill -0 "$pid" 2>/dev/null; then
          state="$(run_as_user ps -p "$pid" -o stat= 2>/dev/null | tr -d ' ' || true)"
          if [[ "$state" != Z* ]]; then
            command_line="$(run_as_user ps -p "$pid" -o args= 2>/dev/null || true)"
            if [[ "$command_line" == *opencode* && ( "$command_line" == *serve* || "$command_line" == *web* ) ]]; then
              run_as_user kill -9 "$pid" 2>/dev/null || true
              sleep 0.2
            fi
          fi
        fi
        if run_as_user kill -0 "$pid" 2>/dev/null && [[ "$(run_as_user ps -p "$pid" -o stat= 2>/dev/null | tr -d ' ' || true)" != Z* ]]; then
          say "ERROR: OpenCode Web PID $pid masih hidup setelah SIGKILL."
          failures=1
        else
          say "STOPPED: manager-tracked OpenCode Web (PID $pid); CLI/config/data tetap terpasang."
          run_as_user rm -f "$pfile" 2>/dev/null || true
        fi
      else
        say "PRESERVED: PID file OpenCode tidak cocok; proses tidak disentuh."
        run_as_user rm -f "$pfile" 2>/dev/null || true
      fi
    else
      run_as_user rm -f "$pfile" 2>/dev/null || true
      say "OK: tidak ada proses OpenCode manual yang aktif."
    fi
  fi

  if [[ "$failures" -eq 0 ]]; then
    say "Selesai: proses pendamping yang dikelola SIFO sudah berhenti atau tidak terpasang."
  else
    say "STOP INCOMPLETE: satu atau lebih proses pendamping belum dapat diverifikasi berhenti."
  fi
  return "$failures"
}

install_one() {
  local component="$1"
  if core_profile_active && [[ "$component" != "litellm" ]]; then
    say "BLOCKED: profil HANYA SIFO SUPER CHAT aktif; komponen pendamping tidak dapat dipasang. Jalankan install.sh dan pilih INSTALL ULANG SEMUA atau INSTALL MANUAL untuk mengaktifkannya kembali."
    return 1
  fi
  case "$component" in
    agent|hermes-agent)
      if user_has_command hermes; then
        say "Hermes Agent sudah terpasang: $(user_command_path hermes); tidak install ulang."
        return 0
      fi
      command -v curl >/dev/null || { say "curl tidak ditemukan."; return 1; }
      say "Memasang Hermes Agent CLI yang belum tersedia dari installer resmi Nous Research untuk pengguna $USER_NAME."
      run_as_user env PATH="$(user_bin_path)" bash -c 'curl -fsSL https://hermesagent.com/install.sh | bash'
      if user_has_command hermes; then
        say "Hermes Agent berhasil dipasang: $(user_command_path hermes)"
      else
        say "Installer selesai tetapi perintah hermes belum terdeteksi. Periksa log di ~/.hermes/logs/install.log dan PATH pengguna."
        return 1
      fi
      ;;
    webui)
      if has_user_unit hermes-webui.service || has_sys_unit hermes-webui.service || port_open "$WEBUI_PORT"; then
        say "Hermes WebUI/service atau port $WEBUI_PORT sudah ditemukan; tidak clone atau install ulang."
        return 0
      fi
      if d="$(webui_dir 2>/dev/null)"; then say "Hermes WebUI sudah ada di $d; tidak di-clone ulang."; return 0; fi
      if ! user_has_command hermes; then
        say "Hermes WebUI dipisah dari Hermes Agent. Pasang Hermes Agent terlebih dahulu: $0 install agent"
        return 1
      fi
      command -v git >/dev/null && command -v python3 >/dev/null || { say "Butuh git dan python3."; return 1; }
      [[ ! -e "$WEBUI_DIR" ]] || { say "Path sudah ada tetapi bukan checkout WebUI: $WEBUI_DIR"; return 1; }
      run_as_user git clone https://github.com/nesquena/hermes-webui.git "$WEBUI_DIR"
      say "Hermes WebUI berhasil di-clone. Tidak menjalankan ctl.sh start; WebUI tetap berhenti sampai pengguna memilih start secara manual."
      ;;
    opencode)
      if user_has_command opencode; then say "OpenCode sudah terpasang: $(user_command_path opencode)"; return 0; fi
      command -v curl >/dev/null || { say "curl tidak ditemukan."; return 1; }
      say "Memasang OpenCode CLI melalui installer upstream sebagai pengguna $USER_NAME."
      run_as_user bash -c 'curl -fsSL https://opencode.ai/install | bash'
      ;;
    ollama)
      if command -v ollama >/dev/null 2>&1 || has_sys_unit ollama.service || port_open 11434; then
        say "Ollama sudah ditemukan. Tidak reinstall atau mengubah konfigurasi Vulkan."; return 0
      fi
      say "Ollama dikelola install.sh dengan arsip Vulkan-only. Jalankan sudo bash install.sh agar instalasi baru memakai profil Vulkan ketat SIFO."
      return 1
      ;;
    gateway)
      if ! user_has_command hermes; then
        say "Hermes Agent CLI belum ada. Jalankan: $0 install agent"
        return 1
      fi
      if [[ -n "$(gateway_unit_for_scope user || true)" || -n "$(gateway_unit_for_scope system || true)" ]]; then
        say "Hermes Gateway service existing sudah ada; tidak install ulang."
        return 0
      fi
      say "Memasang Hermes Gateway melalui CLI resmi Hermes sebagai pengguna $USER_NAME."
      run_as_user bash -lc "hermes gateway install"
      if [[ "${SIFO_INSTALLER_NO_COMPANION_AUTOSTART:-0}" == "1" ]]; then
        say "Gateway terpasang tetapi tetap berhenti sesuai kebijakan installer; start manual tersedia melalui sifo-ecosystem start."
      else
        run_as_user bash -lc "hermes gateway start"
        native_webui_prepare_local || say "WARN: Gateway aktif tetapi persiapan Webapp lokal gagal."
      fi
      ;;
    litellm)
      if has_user_unit litellm.service || has_sys_unit sifo-litellm.service || port_open 4000; then
        say "LiteLLM/unit/port 4000 sudah ditemukan; tidak membuat proxy kedua."
        return 0
      fi
      local project_dir unit_dir unit_file
      project_dir="$(sifo_root)" || { say "Repo SIFO atau deploy/litellm_config.yaml tidak ditemukan. Jalankan dari clone atau atur SIFO_ROOT."; return 1; }
      [[ -f "$project_dir/deploy/litellm_config.yaml" ]] || return 1
      say "Memasang LiteLLM ke venv SIFO dan membuat user service litellm.service memakai config existing."
      say "deploy/litellm_config.yaml tidak akan diubah."
      if [[ ! -x "$project_dir/venv/bin/python" ]]; then
        run_as_user python3 -m venv "$project_dir/venv"
      fi
      if [[ ! -x "$project_dir/venv/bin/litellm" ]]; then
        run_as_user "$project_dir/venv/bin/python" -m pip install 'litellm[proxy]'
      fi
      unit_dir="$USER_HOME/.config/systemd/user"
      unit_file="$unit_dir/litellm.service"
      run_as_user mkdir -p "$unit_dir"
      run_as_user tee "$unit_file" >/dev/null <<EOF
[Unit]
Description=LiteLLM Proxy (SIFO existing config)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=$project_dir
ExecStart=$project_dir/venv/bin/litellm --config $project_dir/deploy/litellm_config.yaml --host 0.0.0.0 --port 4000
Restart=on-failure
RestartSec=3

[Install]
WantedBy=default.target
EOF
      user_systemctl daemon-reload
      user_systemctl enable --now litellm.service
      ;;
    bridge)
      say "LAN Bridge tidak dibuat otomatis karena akan mengekspos Hermes WebUI ke jaringan lokal."
      say "Gunakan unit hermes-lan-bridge.service yang sudah dikonfigurasi dan pastikan autentikasi WebUI aktif."
      ;;
    *)
      say "Komponen tidak dikenal: $component"
      say "Pilihan: agent | webui | gateway | opencode"
      return 2
      ;;
  esac
}

component_exists() {
  case "$1" in
    agent|hermes-agent) user_has_command hermes ;;
    webui) has_user_unit hermes-webui.service || has_sys_unit hermes-webui.service || port_open "$WEBUI_PORT" || webui_dir >/dev/null 2>&1 ;;
    gateway) [[ -n "$(gateway_unit_for_scope user || true)" || -n "$(gateway_unit_for_scope system || true)" ]] || port_open 8000 ;;
    opencode) user_has_command opencode ;;
    litellm) has_user_unit litellm.service || has_sys_unit sifo-litellm.service || port_open 4000 ;;

    *) return 1 ;;
  esac
}
component_label() {
  case "$1" in
    agent|hermes-agent) printf 'Hermes Agent CLI' ;;
    webui) printf 'SIFO WebUI modifan' ;;
    gateway) printf 'Hermes Gateway' ;;
    opencode) printf 'OpenCode CLI (Web manual)' ;;
    litellm) printf 'LiteLLM Proxy' ;;
    *) printf '%s' "$1" ;;
  esac
}
manage_existing() {
  local component="$1" d=""
  case "$component" in
    agent)
      say "Memperbarui/repair Hermes Agent melalui installer upstream; ~/.hermes dan konfigurasi pengguna tidak dihapus."
      run_as_user bash -lc 'curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash'
      user_has_command hermes || { say "GAGAL: perintah hermes tidak ditemukan setelah proses repair."; return 1; }
      say "OK: Hermes Agent siap: $(user_command_path hermes)"
      ;;
    webui)
      local webui_user_active=0 webui_system_active=0 webui_process_active=0
      if has_user_unit hermes-webui.service && user_systemctl is-active --quiet hermes-webui.service 2>/dev/null; then
        webui_user_active=1
      elif has_sys_unit hermes-webui.service && systemctl_root is-active --quiet hermes-webui.service 2>/dev/null; then
        webui_system_active=1
      elif port_open "$WEBUI_PORT"; then
        webui_process_active=1
      fi
      if d="$(webui_dir 2>/dev/null)"; then
        user_has_command hermes || { say "Hermes Agent CLI belum tersedia; WebUI tidak dapat diperbarui."; return 1; }
        say "Memperbarui checkout Hermes WebUI dari repository upstream (tanpa menghapus data pengguna)."
        run_as_user git -C "$d" pull --ff-only
        if [[ "${SIFO_INSTALLER_NO_COMPANION_AUTOSTART:-0}" == "1" ]]; then
          say "Checkout diperbarui; Hermes WebUI tetap berhenti sesuai kebijakan installer."
        elif [[ "$webui_user_active" == "1" ]]; then
          user_systemctl restart hermes-webui.service || { say "GAGAL: user Hermes WebUI gagal direstart setelah update."; return 1; }
          say "Checkout diperbarui dan user Hermes WebUI yang sebelumnya aktif direstart."
        elif [[ "$webui_system_active" == "1" ]]; then
          systemctl_root restart hermes-webui.service || { say "GAGAL: system Hermes WebUI gagal direstart setelah update."; return 1; }
          say "Checkout diperbarui dan system Hermes WebUI yang sebelumnya aktif direstart."
        elif [[ "$webui_process_active" == "1" ]]; then
          say "Checkout diperbarui; proses WebUI non-systemd dibiarkan berjalan hingga cleanup installer."
        else
          say "Checkout diperbarui; WebUI tetap berhenti seperti kondisi sebelumnya."
        fi
      elif has_user_unit hermes-webui.service || has_sys_unit hermes-webui.service; then
        say "Unit Hermes WebUI ditemukan tanpa checkout lokal; konfigurasi dan status service dipertahankan."
      else
        say "Checkout Hermes WebUI tidak ditemukan; tidak ada yang dapat diperbarui."
        return 1
      fi
      ;;
    gateway)
      user_has_command hermes || { say "Hermes Agent CLI belum tersedia; pasang Agent dahulu."; return 1; }
      run_as_user bash -lc 'hermes gateway install'
      if [[ "${SIFO_INSTALLER_NO_COMPANION_AUTOSTART:-0}" == "1" ]]; then
        say "OK: Hermes Gateway diperbarui dan tetap berhenti sesuai kebijakan installer."
      else
        run_as_user bash -lc 'hermes gateway start'
        native_webui_prepare_local || say "WARN: Gateway aktif tetapi persiapan Webapp lokal gagal."
        say "OK: Hermes Gateway dipasang ulang/diaktifkan atas pilihan pengguna."
      fi
      ;;
    opencode)
      say "Memperbarui OpenCode CLI melalui installer upstream. OpenCode Web TIDAK dijalankan."
      run_as_user bash -c 'curl -fsSL https://opencode.ai/install | bash'
      user_has_command opencode || { say "GAGAL: OpenCode CLI tidak terdeteksi setelah update."; return 1; }
      say "OK: OpenCode CLI siap: $(user_command_path opencode)"
      ;;
    litellm)
      if has_user_unit litellm.service; then
        user_systemctl start litellm.service
        say "START dipilih: user litellm.service; file konfigurasi tidak diubah."
      elif has_sys_unit sifo-litellm.service; then
        systemctl_root start sifo-litellm.service
        say "START dipilih: sifo-litellm.service; file konfigurasi tidak diubah."
      elif port_open 4000; then
        say "LiteLLM sudah memakai port 4000 tanpa unit yang dikelola SIFO; tidak disentuh."
      else
        say "Unit LiteLLM tidak ditemukan; pilih instalasi baru."
        return 1
      fi
      ;;
  esac
}
offer_install() {
  local component="$1" answer="" label=""
  label="$(component_label "$component")"
  animate_component "$label"
  if component_exists "$component"; then
    printf '\n%s sudah terpasang. Pilih tindakan:\n' "$label"
    say "  1) INSTALL ULANG: pasang ulang/perbaiki komponen ini sekarang."
    say "  2) LEWATI: jangan mengubah, memasang, atau menyalakan komponen ini."
    printf 'Pilihan [1/2] (default 2): '
    if ! read -r answer; then answer="2"; fi
    case "$answer" in
      1)
        if manage_existing "$component"; then
          record_start_component "$component"
          if [[ "$component" == "webui" ]]; then SIFO_MANUAL_WEBUI_SELECTED=1; fi
        else
          say "ERROR: instalasi ulang $component gagal; komponen berikutnya tetap bisa dipilih."
        fi
        ;;
      ""|2) say "SKIP: $label dilewati tanpa perubahan." ;;
      *) say "Pilihan tidak valid; $label dilewati tanpa perubahan." ;;
    esac
    return 0
  fi
  printf '\n%s belum terpasang. Pilih tindakan:\n' "$label"
  say "  1) INSTALL: pasang komponen ini sekarang."
  say "  2) LEWATI: jangan memasang komponen ini."
  printf 'Pilihan [1/2] (default 2): '
  if ! read -r answer; then answer="2"; fi
  if [[ "$answer" == "1" ]]; then
    if install_one "$component"; then
      record_start_component "$component"
      if [[ "$component" == "webui" ]]; then SIFO_MANUAL_WEBUI_SELECTED=1; fi
    else
      say "ERROR: instalasi $component gagal atau dependensinya belum tersedia; komponen berikutnya tetap bisa dipilih."
    fi
  else
    say "SKIP: $component dilewati sesuai pilihan."
  fi
  return 0
}
cmd_auto() {
  if core_profile_active; then
    say "SIFO-only profile aktif: tidak ada komponen Hermes/OpenCode/WebUI/Bridge yang akan dipasang atau dijalankan."
    cmd_start
    return 0
  fi
  say "=== DETEKSI SIFO ECOSYSTEM ==="
  if [[ "${SIFO_AUTO_INSTALL_ALL:-0}" == "1" ]]; then
    mkdir -p "$USER_HOME/.config/sifo"
    printf '%s\n' all > "$USER_HOME/.config/sifo/start-components"
    if [[ "${SIFO_AUTO_REINSTALL_EXISTING:-0}" == "1" ]]; then say "MODE INSTALL ULANG SEMUA: komponen existing diperbarui/dipasang ulang; konfigurasi dan data pengguna dipertahankan."; else say "MODE INSTALL ALL: komponen existing dipertahankan; semua komponen yang belum ada dipasang."; fi
  else
    say "MODE MANUAL: setiap komponen ditampilkan satu per satu. Untuk yang sudah ada, kamu bisa mempertahankan, memperbaiki/memperbarui/menjalankannya, atau melewati."
  fi
  if command -v ollama >/dev/null 2>&1 || has_sys_unit ollama.service || port_open 11434; then
    say "KEEP: Ollama ditemukan; runtime dan model tidak diinstal ulang."
  else
    say "Ollama belum ada. Instalasi runtime Vulkan-only ditangani install.sh utama."
  fi
  if [[ "${SIFO_AUTO_INSTALL_ALL:-0}" == "1" ]]; then
    for component in agent webui gateway opencode; do
      animate_component "$(component_label "$component")"
      if component_exists "$component"; then
        if [[ "${SIFO_AUTO_REINSTALL_EXISTING:-0}" == "1" ]]; then
          say "REINSTALL: $(component_label "$component")"
          if ! manage_existing "$component"; then
            say "ERROR: pembaruan $(component_label "$component") gagal. Komponen berikutnya tetap diproses."
          fi
        else
          say "KEEP: $(component_label "$component") sudah ada; dipertahankan sesuai jawaban pertanyaan 1."
        fi
      else
        say "INSTALL: $(component_label "$component")"
        if ! install_one "$component"; then
          say "ERROR: $(component_label "$component") gagal dipasang. Komponen berikutnya tetap diproses."
        fi
      fi
    done
  else
    # Manual mode starts only components explicitly selected below.
    mkdir -p "$USER_HOME/.config/sifo"
    : > "$USER_HOME/.config/sifo/start-components"
    SIFO_MANUAL_WEBUI_SELECTED=0
    for component in agent webui gateway opencode; do
      offer_install "$component"
    done
    # Starting the modified WebUI is an explicit consequence of choosing its
    # INSTALL/REPAIR action, never a side effect of skipping it.
    if [[ "$SIFO_MANUAL_WEBUI_SELECTED" == "1" ]]; then
      if [[ "${SIFO_INSTALLER_NO_COMPANION_AUTOSTART:-0}" == "1" ]]; then
        say "POLICY: WebUI installation/repair completed; startup is suppressed for this installer run."
      elif webui_healthy; then
        say "KEEP: SIFO WebUI modifan sudah sehat; tidak perlu restart."
      else
        cmd_webui_restart || say "WARN: WebUI dipilih untuk dipasang/diperbaiki tetapi belum berhasil aktif."
      fi
    fi
  fi
  if [[ "${SIFO_INSTALLER_NO_COMPANION_AUTOSTART:-0}" == "1" ]]; then
    say "INSTALLER POLICY: Hermes Gateway, companion WebUIs, LAN Bridge and OpenCode Web remain stopped. Only SIFO Super Chat is auto-launched."
  elif [[ "${SIFO_AUTO_SKIP_EXISTING:-0}" == "1" ]]; then
    # The skip profile does not reinstall existing components, but it must leave
    # every installed companion runtime available. Repair/start the modified
    # WebUI only if its health endpoint is down; then bring up Gateway, LiteLLM,
    # LAN Bridge (when its target is healthy), and OpenCode through the manager.
    if component_exists webui && ! webui_healthy; then
      cmd_webui_restart || say "WARN: WebUI terpasang tetapi belum sehat setelah pemeriksaan skip."
    elif webui_healthy; then
      say "KEEP: SIFO WebUI modifan sudah sehat; tidak direstart."
    else
      say "SKIP: WebUI modifan belum terpasang; tidak membuat service WebUI palsu."
    fi
    cmd_start
  elif [[ "${SIFO_AUTO_INSTALL_ALL:-0}" == "1" ]]; then
    if has_sys_unit hermes-lan-bridge.service; then
      if webui_healthy; then
        systemctl_root start hermes-lan-bridge.service
        say "START: Hermes LAN Bridge existing; target WebUI tersedia."
      else
        say "SKIP: Hermes LAN Bridge tidak dinyalakan karena SIFO WebUI modifan port $WEBUI_PORT belum aktif."
      fi
    else
      say "SKIP: LAN Bridge tidak dibuat otomatis; perlu konfigurasi autentikasi dan jaringan terlebih dahulu."
    fi
    # Automatic service startup is intentionally exclusive to INSTALL ALL.
    # This includes OpenCode Web; selecting OpenCode manually installs its CLI only.
    cmd_start
  else
    say "MODE MANUAL selesai: hanya komponen yang kamu pilih untuk dipasang/diperbaiki/dijalankan yang diproses."
    say "Tidak ada layanan opsional yang dinyalakan otomatis tanpa pilihan. OpenCode Web tidak pernah dibuka dari menu manual."
  fi
  cmd_status
}
cmd_webui_restart() {
  if core_profile_active; then say "BLOCKED: profil SIFO-only aktif; WebUI modifan tidak dapat dijalankan."; return 1; fi
  local webui_chat_ready=0
  say "=== START / REPAIR SIFO MODIFIED HERMES WEBUI ==="
  # The modified WebUI executes the Hermes agent on this host. Start only
  # the already-installed default or profile-specific Gateway unit.
  local gateway_user_unit gateway_system_unit
  gateway_user_unit="$(gateway_unit_for_scope user || true)"
  gateway_system_unit="$(gateway_unit_for_scope system || true)"
  if [[ -n "$gateway_user_unit" ]] && user_systemctl is-active --quiet "$gateway_user_unit" 2>/dev/null; then
    say "KEEP: Gateway user $gateway_user_unit sudah active."
  elif [[ -n "$gateway_system_unit" ]] && systemctl_root is-active --quiet "$gateway_system_unit" 2>/dev/null; then
    say "KEEP: Gateway system $gateway_system_unit sudah active."
  elif [[ -n "$gateway_user_unit" ]]; then
    user_systemctl start "$gateway_user_unit" || say "WARN: Hermes Gateway user service $gateway_user_unit gagal start."
  elif [[ -n "$gateway_system_unit" ]]; then
    systemctl_root start "$gateway_system_unit" || say "WARN: Hermes Gateway system service $gateway_system_unit gagal start."
  fi
  if has_user_unit hermes-webui.service; then
    start_existing_webui_unit user || say "WARN: user hermes-webui.service gagal start/restart."
    user_systemctl status hermes-webui.service --no-pager || true
  elif has_sys_unit hermes-webui.service; then
    start_existing_webui_unit system || say "WARN: system hermes-webui.service gagal start/restart."
    systemctl_root status hermes-webui.service --no-pager || true
  elif d="$(webui_dir 2>/dev/null)"; then
    user_has_command hermes || { say "Hermes Agent CLI tidak ditemukan; WebUI tidak diubah."; return 1; }
    run_as_user env HERMES_HOME="$HERMES_HOME" HERMES_WEBUI_PORT="$WEBUI_PORT" HERMES_WEBUI_HOST=127.0.0.1 HERMES_WEBUI_STATE_DIR="$HERMES_HOME/webui" bash -c 'cd "$1" && ./ctl.sh restart && ./ctl.sh status' _ "$d" || say "WARN: ctl.sh gagal; proses tetap diperiksa melalui health endpoint dan log."
  else
    say "SIFO WebUI modifan unit/checkout tidak ditemukan. Tidak ada layanan lain yang disentuh."
    return 1
  fi
  if wait_for_webui_health; then
    say "OK: Hermes WebUI modifan menjawab /health di http://127.0.0.1:$WEBUI_PORT/."
    say "STATUS AGENT / PROVIDER:"
    if webui_report_readiness; then
      webui_chat_ready=1
      say "OK: chat_ready=true; agent/provider siap."
    else
      say "WARN: WebUI hidup tetapi agent/provider belum siap. Koneksi chat dapat menampilkan 'Connection lost'."
    fi

    # Start the LAN Bridge only when Install All/Skip or the manual profile
    # explicitly selected it. The WebUI itself remains independent.
    if start_component_selected bridge; then
      # Repair a recognized legacy 8888->8987 Bridge, or start exact 8888->8787.
      if has_sys_unit hermes-lan-bridge.service; then
        local bridge_exec
        bridge_exec="$(systemctl_root show hermes-lan-bridge.service -p ExecStart --value 2>/dev/null || true)"
        if [[ "$bridge_exec" == *"/usr/bin/socat"* && "$bridge_exec" == *"TCP-LISTEN:8888"* && "$bridge_exec" == *"TCP:127.0.0.1:8787"* ]]; then
          systemctl_root start hermes-lan-bridge.service || say "WARN: socat Bridge gagal start; jalankan sudo sifo-ecosystem bridge-fix."
        elif [[ "$bridge_exec" == *"/usr/bin/socat"* && "$bridge_exec" == *"TCP-LISTEN:8888"* && "$bridge_exec" == *"TCP:127.0.0.1:8987"* ]]; then
          say "Bridge lama 8888->8987 terdeteksi; migrasi ke 8787."
          if (( EUID == 0 )); then bridge_fix || say "WARN: migrasi Bridge gagal."
          elif command -v sudo >/dev/null 2>&1; then sudo "$0" bridge-fix || say "WARN: migrasi Bridge gagal."
          else say "WARN: jalankan sudo sifo-ecosystem bridge-fix."; fi
        else
          say "WARN: Bridge unit bukan konfigurasi socat SIFO yang dikenali; tidak diubah."
        fi
      else
        say "SKIP: unit LAN Bridge belum terpasang."
      fi
    else
      say "SKIP: LAN Bridge tidak dipilih pada profil manual."
    fi
    if [ "$webui_chat_ready" -eq 1 ]; then return 0; fi
    say "ERROR: WebUI hidup, tetapi agent/provider belum siap (chat_ready=false). Lihat status dan log di bawah."
  else
    say "ERROR: port $WEBUI_PORT belum memberi health HTTP 200. Diagnosis service:"
  fi
  if has_user_unit hermes-webui.service; then
    run_as_user journalctl --user -u hermes-webui.service -n 35 --no-pager 2>/dev/null || true
  elif has_sys_unit hermes-webui.service; then
    if (( EUID == 0 )); then journalctl -u hermes-webui.service -n 35 --no-pager 2>/dev/null || true
    else sudo journalctl -u hermes-webui.service -n 35 --no-pager 2>/dev/null || true; fi
  elif d="$(webui_dir 2>/dev/null)"; then
    run_as_user env HERMES_HOME="$HERMES_HOME" HERMES_WEBUI_PORT="$WEBUI_PORT" bash -c 'cd "$1" && ./ctl.sh logs --lines 35' _ "$d" 2>/dev/null || true
  fi
  return 1
}


cmd_repair_existing() {
  local failures=0 unit_state="" gateway_user_unit="" gateway_system_unit=""
  local gateway_scope="" gateway_unit="" agent_user_unit="" agent_system_unit=""
  say "=== SYSTEMD REPAIR: EXISTING UNITS ONLY ==="

  # Hermes Agent itself is a CLI, not a separate systemd daemon. Detect its
  # executable for status only; never install/reinstall it from this command.
  if user_has_command hermes; then
    say "KEEP: Hermes Agent CLI tersedia: $(user_command_path hermes)"
  else
    say "INFO: Perintah Hermes tidak terlihat pada PATH login pengguna; tidak ada instalasi/unduhan yang dijalankan."
  fi

  # Some native Hermes Agent installs expose the dashboard as
  # hermes-agent.service. This is distinct from the Gateway unit above.
  agent_user_unit="$(agent_unit_for_scope user || true)"
  agent_system_unit="$(agent_unit_for_scope system || true)"
  if [[ -n "$agent_user_unit" ]]; then
    unit_state="$(user_systemctl is-active "$agent_user_unit" 2>/dev/null || true)"
    if [[ "$unit_state" == active ]]; then
      say "KEEP: $agent_user_unit sudah active."
    elif [[ "$unit_state" == inactive ]]; then
      say "KEEP: $agent_user_unit inactive; kemungkinan memang dihentikan manual, tidak dinyalakan otomatis."
    elif [[ "$unit_state" == activating ]]; then
      say "REPAIR: $agent_user_unit macet activating; restart unit existing."
      user_systemctl restart "$agent_user_unit" || failures=1
    else
      say "REPAIR: $agent_user_unit status $unit_state; reset-failed lalu start unit existing."
      user_systemctl reset-failed "$agent_user_unit" 2>/dev/null || true
      user_systemctl start "$agent_user_unit" || failures=1
    fi
    if [[ "$unit_state" != inactive ]] && ! user_systemctl is-active --quiet "$agent_user_unit" 2>/dev/null; then
      say "ERROR: $agent_user_unit belum active setelah perbaikan."
      show_unit_diagnostics user "$agent_user_unit"
      failures=1
    fi
  elif [[ -n "$agent_system_unit" ]]; then
    unit_state="$(systemctl_root is-active "$agent_system_unit" 2>/dev/null || true)"
    if [[ "$unit_state" == active ]]; then
      say "KEEP: $agent_system_unit sudah active."
    elif [[ "$unit_state" == inactive ]]; then
      say "KEEP: $agent_system_unit inactive; kemungkinan memang dihentikan manual, tidak dinyalakan otomatis."
    elif [[ "$unit_state" == activating ]]; then
      say "REPAIR: $agent_system_unit macet activating; restart unit existing."
      systemctl_root restart "$agent_system_unit" || failures=1
    else
      say "REPAIR: $agent_system_unit status $unit_state; reset-failed lalu start unit existing."
      systemctl_root reset-failed "$agent_system_unit" 2>/dev/null || true
      systemctl_root start "$agent_system_unit" || failures=1
    fi
    if [[ "$unit_state" != inactive ]] && ! systemctl_root is-active --quiet "$agent_system_unit" 2>/dev/null; then
      say "ERROR: $agent_system_unit belum active setelah perbaikan."
      show_unit_diagnostics system "$agent_system_unit"
      failures=1
    fi
  fi

  gateway_user_unit="$(gateway_unit_for_scope user || true)"
  gateway_system_unit="$(gateway_unit_for_scope system || true)"
  if [[ -n "$gateway_user_unit" ]] && user_systemctl is-active --quiet "$gateway_user_unit" 2>/dev/null; then
    gateway_scope=user; gateway_unit="$gateway_user_unit"
  elif [[ -n "$gateway_system_unit" ]] && systemctl_root is-active --quiet "$gateway_system_unit" 2>/dev/null; then
    gateway_scope=system; gateway_unit="$gateway_system_unit"
  elif [[ -n "$gateway_user_unit" ]]; then
    gateway_scope=user; gateway_unit="$gateway_user_unit"
  elif [[ -n "$gateway_system_unit" ]]; then
    gateway_scope=system; gateway_unit="$gateway_system_unit"
  fi
  if [[ -n "$gateway_unit" ]]; then
    if [[ "$gateway_scope" == user ]]; then
      unit_state="$(user_systemctl is-active "$gateway_unit" 2>/dev/null || true)"
    else
      unit_state="$(systemctl_root is-active "$gateway_unit" 2>/dev/null || true)"
    fi
    if [[ "$unit_state" == active ]]; then
      say "KEEP: $gateway_unit sudah active."
    elif [[ "$unit_state" == activating ]]; then
      say "REPAIR: $gateway_unit macet activating; restart unit existing."
      if [[ "$gateway_scope" == user ]]; then user_systemctl restart "$gateway_unit" || failures=1
      else systemctl_root restart "$gateway_unit" || failures=1; fi
    else
      say "REPAIR: $gateway_unit status $unit_state; reset-failed lalu start unit existing."
      if [[ "$gateway_scope" == user ]]; then
        user_systemctl reset-failed "$gateway_unit" 2>/dev/null || true
        user_systemctl start "$gateway_unit" || failures=1
      else
        systemctl_root reset-failed "$gateway_unit" 2>/dev/null || true
        systemctl_root start "$gateway_unit" || failures=1
      fi
    fi
    if systemd_unit_is_active "$gateway_scope" "$gateway_unit"; then
      say "OK: $gateway_unit terverifikasi active."
    else
      say "ERROR: $gateway_unit belum active setelah perbaikan."
      show_unit_diagnostics "$gateway_scope" "$gateway_unit"
      failures=1
    fi
  else
    say "INFO: Tidak ada Hermes Gateway unit yang terdaftar pada user/system scope; tidak membuat unit baru."
  fi

  # Repair Hermes WebUI only when its existing systemd unit is broken.
  if has_user_unit hermes-webui.service; then
    unit_state="$(user_systemctl is-active hermes-webui.service 2>/dev/null || true)"
    if [[ "$unit_state" == active ]] && webui_healthy; then
      say "KEEP: hermes-webui.service user aktif dan health check lulus."
    elif [[ "$unit_state" == activating || "$unit_state" == active ]]; then
      say "REPAIR: hermes-webui.service user belum sehat ($unit_state); restart unit existing."
      start_existing_webui_unit user || failures=1
    else
      say "REPAIR: hermes-webui.service user status $unit_state; start unit existing."
      start_existing_webui_unit user || failures=1
    fi
  elif has_sys_unit hermes-webui.service; then
    unit_state="$(systemctl_root is-active hermes-webui.service 2>/dev/null || true)"
    if [[ "$unit_state" == active ]] && webui_healthy; then
      say "KEEP: hermes-webui.service system aktif dan health check lulus."
    elif [[ "$unit_state" == activating || "$unit_state" == active ]]; then
      say "REPAIR: hermes-webui.service system belum sehat ($unit_state); restart unit existing."
      start_existing_webui_unit system || failures=1
    else
      say "REPAIR: hermes-webui.service system status $unit_state; start unit existing."
      start_existing_webui_unit system || failures=1
    fi
  else
    say "INFO: Hermes WebUI unit systemd tidak ditemukan; tidak membuat unit baru."
  fi
  if has_user_unit hermes-webui.service; then
    if ! user_systemctl is-active --quiet hermes-webui.service 2>/dev/null || ! webui_healthy; then
      say "ERROR: Hermes WebUI user unit belum sehat setelah perbaikan."
      show_unit_diagnostics user hermes-webui.service
      failures=1
    else
      say "OK: Hermes WebUI user unit active dan /health merespons."
    fi
  elif has_sys_unit hermes-webui.service; then
    if ! systemctl_root is-active --quiet hermes-webui.service 2>/dev/null || ! webui_healthy; then
      say "ERROR: Hermes WebUI system unit belum sehat setelah perbaikan."
      show_unit_diagnostics system hermes-webui.service
      failures=1
    else
      say "OK: Hermes WebUI system unit active dan /health merespons."
    fi
  fi

  # OpenCode Web: operate its existing user unit directly. No CLI install,
  # no new unit file, and no changes when the service is already healthy.
  if has_user_unit opencode-web.service; then
    unit_state="$(user_systemctl is-active opencode-web.service 2>/dev/null || true)"
    if [[ "$unit_state" == active ]] && port_open "$OPENCODE_PORT"; then
      say "KEEP: opencode-web.service aktif dan port $OPENCODE_PORT listen."
    elif [[ "$unit_state" == inactive ]]; then
      say "KEEP: OpenCode Web inactive; tidak dinyalakan karena status ini bisa disengaja."
    elif [[ "$unit_state" == activating || "$unit_state" == active ]]; then
      say "REPAIR: opencode-web.service belum sehat ($unit_state); restart unit existing."
      user_systemctl restart opencode-web.service || failures=1
    else
      say "REPAIR: opencode-web.service status $unit_state; reset-failed lalu start."
      user_systemctl reset-failed opencode-web.service 2>/dev/null || true
      user_systemctl start opencode-web.service || failures=1
    fi
  else
    say "INFO: opencode-web.service tidak terpasang; dilewati."
  fi
  if has_user_unit opencode-web.service; then
    unit_state="$(user_systemctl is-active opencode-web.service 2>/dev/null || true)"
    if [[ "$unit_state" == inactive ]]; then
      say "KEEP: OpenCode Web tetap inactive sesuai pilihan/status sebelumnya."
    elif [[ "$unit_state" == active ]] && port_open "$OPENCODE_PORT"; then
      say "OK: OpenCode Web active dan port $OPENCODE_PORT listen."
    else
      say "ERROR: OpenCode Web belum active/listen setelah perbaikan."
      show_unit_diagnostics user opencode-web.service
      failures=1
    fi
  fi

  # Explicitly leave Ollama, LiteLLM, SIFO, LAN Bridge and every already-active
  # unrelated unit untouched.
  cmd_status
  return "$failures"
}

webui_diagnose() {
  say "=== DIAGNOSTIK SIFO MODIFIED WEBUI :$WEBUI_PORT ==="
  printf '[HEALTH] '
  if webui_healthy; then say "OK"; else say "FAILED"; fi
  say "[ONBOARDING / AGENT READINESS]"
  webui_report_readiness || true
  say "[LISTENER]"
  ss -ltnp 2>/dev/null | grep -E '[:.]8787[[:space:]]' || say "PORT 8787 CLOSED"
  say "[LOG WEBUI]"
  if has_user_unit hermes-webui.service; then
    run_as_user journalctl --user -u hermes-webui.service -n 60 --no-pager 2>/dev/null || true
  elif has_sys_unit hermes-webui.service; then
    if (( EUID == 0 )); then journalctl -u hermes-webui.service -n 60 --no-pager 2>/dev/null || true
    else sudo journalctl -u hermes-webui.service -n 60 --no-pager 2>/dev/null || true; fi
  elif d="$(webui_dir 2>/dev/null)"; then
    run_as_user tail -n 60 "$HERMES_HOME/webui.log" 2>/dev/null || true
    run_as_user tail -n 60 "$HERMES_HOME/webui/bootstrap-8787.log" 2>/dev/null || true
    say "Checkout: $d"
  else
    say "Checkout Hermes WebUI tidak ditemukan."
  fi
}


bridge_fix() {
  if core_profile_active; then say "BLOCKED: profil SIFO-only aktif; LAN Bridge tidak dapat diperbaiki/dijalankan."; return 1; fi
  local unit="hermes-lan-bridge.service" unit_file execstart backup
  if (( EUID != 0 )); then
    say "Jalankan perintah ini dengan sudo agar hanya unit Bridge yang diperbaiki."
    return 1
  fi
  if ! systemctl cat "$unit" >/dev/null 2>&1; then
    say "GAGAL: $unit tidak ditemukan."
    return 1
  fi
  unit_file="$(systemctl show "$unit" -p FragmentPath --value)"
  execstart="$(systemctl show "$unit" -p ExecStart --value)"
  if [[ -z "$unit_file" || ! -f "$unit_file" || "$execstart" != *"/usr/bin/socat"* || "$execstart" != *"TCP-LISTEN:8888"* || ( "$execstart" != *"TCP:127.0.0.1:8787"* && "$execstart" != *"TCP:127.0.0.1:8987"* ) ]]; then
    say "GAGAL: ExecStart bukan konfigurasi socat SIFO 8888->8787/legacy 8987 yang dikenali. Unit tidak diubah."
    return 1
  fi

  backup="${unit_file}.sifo-backup"
  if [[ ! -e "$backup" ]]; then cp -a -- "$unit_file" "$backup"; fi

  python3 - "$unit_file" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1])
lines = p.read_text().splitlines()
out = []
in_service = False
service_found = False
success_line = None
for line in lines:
    stripped = line.strip()
    if stripped.startswith("[") and stripped.endswith("]"):
        in_service = stripped == "[Service]"
        service_found = service_found or in_service
    if in_service and stripped.startswith("ExecStart="):
        line = line.replace("TCP:127.0.0.1:8987", "TCP:127.0.0.1:8787")
        stripped = line.strip()
    if in_service and stripped.startswith("SuccessExitStatus="):
        success_line = len(out)
        values = stripped.split("=", 1)[1].split()
        if "143" not in values:
            values.append("143")
        line = "SuccessExitStatus=" + " ".join(values)
    out.append(line)
if not service_found:
    raise SystemExit("Unit tidak memiliki section [Service]; tidak diubah.")
if success_line is None:
    service_index = next(i for i, line in enumerate(out) if line.strip() == "[Service]")
    insert_at = service_index + 1
    while insert_at < len(out) and not (out[insert_at].strip().startswith("[") and out[insert_at].strip().endswith("]")):
        insert_at += 1
    out.insert(insert_at, "SuccessExitStatus=143")
p.write_text("\n".join(out) + "\n")
PY
  systemctl daemon-reload
  systemctl reset-failed "$unit" || true
  if ! webui_healthy; then
    say "GAGAL: SIFO WebUI modifan pada 127.0.0.1:$WEBUI_PORT belum sehat (/health). socat Bridge tidak dijalankan sebelum target tersedia."
    return 1
  fi
  if ! systemctl restart "$unit"; then
    say "GAGAL: Bridge tidak berhasil direstart. Periksa: journalctl -u $unit -n 40 --no-pager"
    return 1
  fi
  say "OK: unit Bridge diperbaiki; exit status 143 saat SIGTERM kini dianggap penghentian normal."
  systemctl status "$unit" --no-pager
  say "PORT 8888:"
  ss -lntp | grep -E '[:.]8888[[:space:]]' || say "BELUM LISTEN"
  say "TES HTTP:"
  curl -I --max-time 5 http://127.0.0.1:8888/ || true
}

native_webui_prepare_local() {
  if ! user_has_command hermes; then
    say "GAGAL: Hermes CLI tidak ditemukan untuk pengguna $USER_NAME."
    return 1
  fi
  if ! run_as_user env HOME="$USER_HOME" HERMES_HOME="$HERMES_HOME" bash -lc 'hermes webapp --help >/dev/null 2>&1'; then
    say "GAGAL: versi Hermes Agent yang terpasang belum menyediakan perintah hermes webapp. Perbarui Hermes Agent melalui: sifo-ecosystem auto, lalu pilih UPDATE/INSTALL ULANG Hermes Agent"
    return 1
  fi

  # Repair only ~/.hermes and the specific files used by the local Webapp.
  # Never recursively chown credentials, conversation history, or user data.
  if [[ -d "$HERMES_HOME" ]]; then
    local owner
    owner="$(stat -c '%U' "$HERMES_HOME" 2>/dev/null || true)"
    if [[ "$owner" != "$USER_NAME" ]]; then
      if (( EUID == 0 )); then
        chown "$USER_NAME:$(id -gn "$USER_NAME")" "$HERMES_HOME" || return 1
      elif command -v sudo >/dev/null 2>&1; then
        sudo chown "$USER_NAME:$(id -gn "$USER_NAME")" "$HERMES_HOME" || return 1
      else
        say "GAGAL: $HERMES_HOME dimiliki $owner; jalankan sudo sifo-ecosystem native-webui-open."
        return 1
      fi
    fi
    for config_file in "$HERMES_HOME/config.yaml" "$HERMES_HOME/.env"; do
      if [[ -f "$config_file" && ! -L "$config_file" ]]; then
        owner="$(stat -c '%U' "$config_file" 2>/dev/null || true)"
        if [[ "$owner" != "$USER_NAME" ]]; then
          if (( EUID == 0 )); then
            chown "$USER_NAME:$(id -gn "$USER_NAME")" "$config_file" || return 1
          elif command -v sudo >/dev/null 2>&1; then
            sudo chown "$USER_NAME:$(id -gn "$USER_NAME")" "$config_file" || return 1
          else
            say "GAGAL: $config_file bukan milik $USER_NAME; jalankan sudo sifo-ecosystem native-webui-open."
            return 1
          fi
        fi
      fi
    done
    run_as_user chmod 700 "$HERMES_HOME" || return 1
    if run_as_user test -f "$HERMES_HOME/.env"; then run_as_user chmod 600 "$HERMES_HOME/.env" || return 1; fi
  else
    run_as_user mkdir -p "$HERMES_HOME" || return 1
  fi

  # Gateway serves the Webapp, but loopback access must use Hermes' official
  # one-time sign-in handoff. A bare visit to :8000 is not an authenticated session.
  local configure_result="" gateway_status_before="" gateway_status="" attempt=0
  if ! configure_result="$(run_as_user env HOME="$USER_HOME" HERMES_HOME="$HERMES_HOME" bash -lc '
    set -Eeuo pipefail
    changed=0

    current="$(hermes config get webapp.enabled --raw 2>/dev/null || true)"
    if [[ "$current" != "true" ]]; then
      hermes config set webapp.enabled true
      changed=1
    fi

    current="$(hermes config get webapp.host --raw 2>/dev/null || true)"
    if [[ "$current" != "127.0.0.1" ]]; then
      hermes config set webapp.host 127.0.0.1
      changed=1
    fi

    current="$(hermes config get webapp.port --raw 2>/dev/null || true)"
    if [[ "$current" != "8000" ]]; then
      hermes config set webapp.port 8000
      changed=1
    fi

    public_url="$(hermes config get webapp.public_url --raw 2>/dev/null || true)"
    if [[ -n "$public_url" && "$public_url" != "null" && "$public_url" != "None" ]]; then
      hermes config unset webapp.public_url
      changed=1
    fi

    mkdir -p "$HERMES_HOME/webapp"
    printf "SIFO_NATIVE_WEBAPP_CONFIG_CHANGED=%s\n" "$changed"
  ')"; then
    say "GAGAL: pengaturan Webapp loopback gagal ditulis ke $HERMES_HOME/config.yaml."
    return 1
  fi
  printf '%s\n' "$configure_result" | sed '/^SIFO_NATIVE_WEBAPP_CONFIG_CHANGED=/d'

  # Build the upstream desktop-Webapp assets before checking Gateway readiness.
  # Without this, a fresh Hermes install can have a healthy Gateway but no
  # servable Webapp bundle; the later status check would fail before the CLI
  # gets a chance to build it. This is build-only and never opens a browser.
  local webapp_build_log=""
  if ! webapp_build_log="$(run_as_user env HOME="$USER_HOME" HERMES_HOME="$HERMES_HOME" bash -lc 'hermes webapp --build-only' 2>&1)"; then
    say "GAGAL: Hermes Webapp bundle gagal dibangun oleh perintah resmi hermes webapp --build-only."
    printf '%s\n' "$webapp_build_log" | tail -n 30
    return 1
  fi
  printf '%s\n' "$webapp_build_log" | tail -n 12

  # Keep the existing session-token intact; repair only ownership and mode.
  if (( EUID == 0 )); then
    chown "$USER_NAME:$(id -gn "$USER_NAME")" "$HERMES_HOME/webapp" 2>/dev/null || true
    chmod 700 "$HERMES_HOME/webapp" 2>/dev/null || true
    if [[ -f "$HERMES_HOME/webapp/session-token" && ! -L "$HERMES_HOME/webapp/session-token" ]]; then
      chown "$USER_NAME:$(id -gn "$USER_NAME")" "$HERMES_HOME/webapp/session-token" 2>/dev/null || true
      chmod 600 "$HERMES_HOME/webapp/session-token" 2>/dev/null || true
    fi
  else
    run_as_user chmod 700 "$HERMES_HOME/webapp" || return 1
    if run_as_user test -f "$HERMES_HOME/webapp/session-token" && ! run_as_user test -L "$HERMES_HOME/webapp/session-token"; then
      run_as_user chmod 600 "$HERMES_HOME/webapp/session-token" || return 1
    fi
  fi

  gateway_status_before="$(run_as_user env HOME="$USER_HOME" HERMES_HOME="$HERMES_HOME" bash -lc 'hermes webapp --status' 2>&1 || true)"

  # Ensure an actual Gateway service exists. The installer intentionally leaves
  # companion services stopped, so previously there may be no active listener.
  if ! has_user_unit hermes-gateway.service && ! has_sys_unit hermes-gateway.service; then
    say "Gateway systemd belum ditemukan; memasang service resmi sebagai pengguna $USER_NAME."
    run_as_user env HOME="$USER_HOME" HERMES_HOME="$HERMES_HOME" bash -lc 'hermes gateway install' || {
      say "GAGAL: Hermes Gateway service tidak berhasil dipasang."
      return 1
    }
  fi

  if has_user_unit hermes-gateway.service; then
    user_systemctl daemon-reload || return 1
    if [[ "$configure_result" == *"SIFO_NATIVE_WEBAPP_CONFIG_CHANGED=1"* ]] ||
      ! grep -Fq "Serving at http://127.0.0.1:8000" <<<"$gateway_status_before"; then
      user_systemctl enable hermes-gateway.service || return 1
      user_systemctl restart hermes-gateway.service || {
        say "GAGAL: Hermes Gateway user service tidak bisa direstart untuk menerapkan Webapp."
        return 1
      }
    else
      user_systemctl enable --now hermes-gateway.service || return 1
    fi
  elif has_sys_unit hermes-gateway.service; then
    systemctl_root daemon-reload || return 1
    if [[ "$configure_result" == *"SIFO_NATIVE_WEBAPP_CONFIG_CHANGED=1"* ]] ||
      ! grep -Fq "Serving at http://127.0.0.1:8000" <<<"$gateway_status_before"; then
      systemctl_root enable hermes-gateway.service || return 1
      systemctl_root restart hermes-gateway.service || {
        say "GAGAL: Hermes Gateway system service tidak bisa direstart untuk menerapkan Webapp."
        return 1
      }
    else
      systemctl_root enable --now hermes-gateway.service || return 1
    fi
  else
    say "GAGAL: hermes-gateway.service belum terbentuk setelah installer Gateway dijalankan."
    return 1
  fi

  # A successful systemd restart is not enough: confirm the Gateway actually
  # serves the configured Webapp address before declaring repair successful.
  for ((attempt=0; attempt<30; attempt++)); do
    gateway_status="$(run_as_user env HOME="$USER_HOME" HERMES_HOME="$HERMES_HOME" bash -lc 'hermes webapp --status' 2>&1 || true)"
    if grep -Fq "Serving at http://127.0.0.1:8000" <<<"$gateway_status"; then
      say "OK: Hermes Webapp benar-benar dilayani Gateway pada 127.0.0.1:8000."
      printf '%s\n' "$gateway_status"
      return 0
    fi
    sleep 1
  done

  say "GAGAL: Gateway service ada, tetapi Hermes Webapp belum melayani 127.0.0.1:8000."
  say "Status resmi Hermes:"
  printf '%s\n' "$gateway_status" | sed -E 's/((token|api[_-]?key|password|secret)[=: ]+)[^ ,;]+/\1[REDACTED]/Ig; s/Bearer [A-Za-z0-9._~+\/-]+/Bearer [REDACTED]/g; s/sk-[A-Za-z0-9_-]{10,}/[REDACTED]/g'
  say "Log Gateway terakhir:"
  if has_user_unit hermes-gateway.service; then
    run_as_user journalctl --user -u hermes-gateway.service -n 50 --no-pager 2>/dev/null |
      grep -Ei 'error|fail|traceback|exception|address already|permission|refused|not found|invalid|denied|bind|session|token|auth|webapp' |
      tail -n 12 || true
  elif has_sys_unit hermes-gateway.service; then
    if (( EUID == 0 )); then
      journalctl -u hermes-gateway.service -n 50 --no-pager 2>/dev/null
    else
      sudo journalctl -u hermes-gateway.service -n 50 --no-pager 2>/dev/null
    fi |
      grep -Ei 'error|fail|traceback|exception|address already|permission|refused|not found|invalid|denied|bind|session|token|auth|webapp' |
      tail -n 12 || true
  fi
  return 1
}
cmd_native_webui_diagnose() {
  say "=== HERMES BAWAAN :8000 (RINGKAS) ==="

  say "[PORT]"
  ss -ltnp 'sport = :8000' 2>/dev/null | tail -n 1 || true
  if command -v sudo >/dev/null 2>&1; then
    sudo -n ss -ltnp 'sport = :8000' 2>/dev/null | tail -n 1 || true
  fi

  say "[HTTP]"
  curl -sS --max-time 3 -o /dev/null -w '127.0.0.1:8000 -> HTTP %{http_code}\n' http://127.0.0.1:8000/ 2>&1 || true

  say "[HERMES CLI]"
  if user_has_command hermes; then
    run_as_user env HOME="$USER_HOME" HERMES_HOME="$HERMES_HOME" bash -lc '
      echo -n "Gateway: "
      timeout 6 hermes gateway status 2>&1 | tail -n 2
      echo -n "Legacy dashboard: "
      timeout 6 hermes dashboard --help 2>&1 | head -n 1
      echo "Webapp status:"
      timeout 10 hermes webapp --status 2>&1
      echo -n "webapp.enabled: "
      timeout 5 hermes config get webapp.enabled --raw 2>&1 | tail -n 1
      echo -n "webapp.host: "
      timeout 5 hermes config get webapp.host --raw 2>&1 | tail -n 1
      echo -n "webapp.port: "
      timeout 5 hermes config get webapp.port --raw 2>&1 | tail -n 1
      public_url="$(timeout 5 hermes config get webapp.public_url --raw 2>/dev/null || true)"
      if [ -n "$public_url" ] && [ "$public_url" != "null" ] && [ "$public_url" != "None" ]; then
        echo "webapp.public_url: CONFIGURED (value hidden; this turns on sign-in)"
      else
        echo "webapp.public_url: unset"
      fi
      token_file="${HERMES_HOME:-$HOME}/webapp/session-token"
      if [ -f "$token_file" ] && [ ! -L "$token_file" ]; then
        echo -n "webapp/session-token: "
        stat -c "%U:%G mode=%a size=%s bytes" "$token_file" 2>/dev/null || true
      else
        echo "webapp/session-token: MISSING (Hermes creates it when Gateway serves the Webapp)"
      fi
    '
  else
    say "Perintah hermes tidak ditemukan."
  fi

  say "[SERVICE]"
  if has_user_unit hermes-gateway.service; then
    user_systemctl show hermes-gateway.service -p ActiveState -p SubState -p Result -p ExecMainStatus --value 2>&1 | paste -sd '/' -
  elif has_sys_unit hermes-gateway.service; then
    systemctl_root show hermes-gateway.service -p ActiveState -p SubState -p Result -p ExecMainStatus --value 2>&1 | paste -sd '/' -
  else
    say "hermes-gateway.service tidak ditemukan."
  fi

  say "[ERROR LOG - MAKSIMAL 8 BARIS]"
  if has_user_unit hermes-gateway.service; then
    run_as_user journalctl --user -u hermes-gateway.service -n 60 --no-pager 2>/dev/null
  elif has_sys_unit hermes-gateway.service; then
    if (( EUID == 0 )); then
      journalctl -u hermes-gateway.service -n 60 --no-pager 2>/dev/null
    else
      sudo journalctl -u hermes-gateway.service -n 60 --no-pager 2>/dev/null
    fi
  else
    say "Log service tidak tersedia."
    return 0
  fi | grep -Ei 'error|fail|traceback|exception|address already|permission|refused|not found|invalid|denied|bind|session|token|auth' | tail -n 8 |
      sed -E 's/((token|api[_-]?key|password|secret)[=: ]+)[^ ,;]+/\1[REDACTED]/Ig; s/Bearer [A-Za-z0-9._~+\/-]+/Bearer [REDACTED]/g; s/sk-[A-Za-z0-9_-]{10,}/[REDACTED]/g' || say "Tidak ada pesan error yang cocok di 60 baris terakhir."

  local auth_env="$HERMES_HOME/.env"
  printf '[SEPARATE DASHBOARD BASIC AUTH SECRET; NOT USED BY LOCAL WEBAPP] '
  if run_as_user grep -Eq '^HERMES_DASHBOARD_BASIC_AUTH_SECRET=[^[:space:]]{32,}$' "$auth_env" 2>/dev/null; then
    say "STABIL (nilai dirahasiakan)"
  else
    say "belum terdeteksi di ~/.hermes/.env"
  fi
  say "[WEBAPP BROWSER SESSION]"
  say "Mode loopback: tidak meminta username/password jaringan."
  say "URL mentah/tab baru memang menampilkan petunjuk handoff satu-kali. Gunakan sifo-ecosystem native-webui-open untuk membuka tab yang sudah disahkan."
  say "Selesai. Tidak ada service atau konfigurasi yang diubah."
}

cmd_native_webui_open() {
  if core_profile_active; then say "BLOCKED: profil SIFO-only aktif; Hermes Webapp tidak tersedia."; return 1; fi
  say "=== OPEN BUILT-IN HERMES WEBAPP :8000 WITH OFFICIAL ONE-TIME SIGN-IN ==="
  native_webui_prepare_local || return 1
  # The official CLI mints a private one-use link for this OS user (valid for
  # 60 seconds), opens it in that user's graphical desktop and preserves the
  # browser tab session. Do not replace this with xdg-open of the raw URL.
  # Forward only desktop variables needed by the browser; never open a raw URL.
  local -a browser_env=()
  if [[ -n "${DISPLAY:-}" ]]; then browser_env+=("DISPLAY=$DISPLAY"); fi
  if [[ -n "${WAYLAND_DISPLAY:-}" ]]; then browser_env+=("WAYLAND_DISPLAY=$WAYLAND_DISPLAY"); fi
  if [[ -n "${XAUTHORITY:-}" ]]; then browser_env+=("XAUTHORITY=$XAUTHORITY"); fi
  if [[ -n "${XDG_CURRENT_DESKTOP:-}" ]]; then browser_env+=("XDG_CURRENT_DESKTOP=$XDG_CURRENT_DESKTOP"); fi
  if [[ -n "${DESKTOP_SESSION:-}" ]]; then browser_env+=("DESKTOP_SESSION=$DESKTOP_SESSION"); fi
  run_as_user env HOME="$USER_HOME" HERMES_HOME="$HERMES_HOME" "${browser_env[@]}" bash -lc 'hermes webapp'
}


cmd_companion_ui_stop() {
  if core_profile_active; then
    say "SIFO-only profile: companion runtimes are already excluded."
    return 0
  fi

  local execstart pid command_line wait_count
  local gateway_unit_found=0 webui_user_unit=0 webui_system_unit=0

  if has_user_unit hermes-gateway.service; then
    execstart="$(user_systemctl show hermes-gateway.service -p ExecStart --value 2>/dev/null || true)"
    if [[ "$execstart" == *"hermes"* && "$execstart" == *"gateway"* ]]; then
      gateway_unit_found=1
      if user_systemctl disable --now hermes-gateway.service; then
        say "STOPPED: recognized user Hermes Gateway (disabled from automatic startup)."
      else
        say "WARN: user Hermes Gateway could not be stopped/disabled."
      fi
    else
      say "KEEP: user hermes-gateway.service does not match the Hermes Gateway command; left untouched."
    fi
  fi
  if has_sys_unit hermes-gateway.service; then
    execstart="$(systemctl_root show hermes-gateway.service -p ExecStart --value 2>/dev/null || true)"
    if [[ "$execstart" == *"hermes"* && "$execstart" == *"gateway"* ]]; then
      gateway_unit_found=1
      if systemctl_root disable --now hermes-gateway.service; then
        say "STOPPED: recognized system Hermes Gateway (disabled from automatic startup)."
      else
        say "WARN: system Hermes Gateway could not be stopped/disabled."
      fi
    else
      say "KEEP: system hermes-gateway.service does not match the Hermes Gateway command; left untouched."
    fi
  fi

  if has_user_unit hermes-webui.service; then
    execstart="$(user_systemctl show hermes-webui.service -p ExecStart --value 2>/dev/null || true)"
    if [[ "$execstart" == *"hermes-webui"* || "$execstart" == *"/ctl.sh"* ]]; then
      webui_user_unit=1
      if user_systemctl disable --now hermes-webui.service; then
        say "STOPPED: recognized user Hermes WebUI (disabled from automatic startup)."
      else
        say "WARN: user Hermes WebUI could not be stopped/disabled."
      fi
    else
      say "KEEP: user hermes-webui.service does not match the Hermes WebUI command; left untouched."
    fi
  fi
  if has_sys_unit hermes-webui.service; then
    execstart="$(systemctl_root show hermes-webui.service -p ExecStart --value 2>/dev/null || true)"
    if [[ "$execstart" == *"hermes-webui"* || "$execstart" == *"/ctl.sh"* ]]; then
      webui_system_unit=1
      if systemctl_root disable --now hermes-webui.service; then
        say "STOPPED: recognized system Hermes WebUI (disabled from automatic startup)."
      else
        say "WARN: system Hermes WebUI could not be stopped/disabled."
      fi
    else
      say "KEEP: system hermes-webui.service does not match the Hermes WebUI command; left untouched."
    fi
  fi

  if [[ "$gateway_unit_found" == "0" ]] && port_open 8000 && user_has_command hermes; then
    if run_as_user env HOME="$USER_HOME" HERMES_HOME="$HERMES_HOME" bash -lc 'hermes gateway stop'; then
      say "STOPPED: Hermes Gateway through its own CLI."
    else
      say "INFO: Hermes CLI could not stop a non-systemd Gateway; inspect its diagnostics."
    fi
  fi

  if [[ "$webui_user_unit" == "0" && "$webui_system_unit" == "0" ]] && d="$(webui_dir 2>/dev/null)"; then
    if run_as_user bash -c 'cd "$1" && ./ctl.sh stop' _ "$d"; then
      say "STOPPED: modified Hermes WebUI via its own ctl.sh."
    else
      say "INFO: modified Hermes WebUI checkout was found but ctl.sh stop did not confirm a stop."
    fi
  fi

  if has_sys_unit hermes-lan-bridge.service; then
    execstart="$(systemctl_root show hermes-lan-bridge.service -p ExecStart --value 2>/dev/null || true)"
    if [[ "$execstart" == *"/usr/bin/socat"* && "$execstart" == *"TCP-LISTEN:8888"* && "$execstart" == *"TCP:127.0.0.1:8787"* ]]; then
      if systemctl_root disable --now hermes-lan-bridge.service; then
        say "STOPPED: verified SIFO LAN Bridge (disabled from automatic startup)."
      else
        say "WARN: verified SIFO LAN Bridge could not be stopped/disabled."
      fi
    else
      say "KEEP: hermes-lan-bridge.service is not the recognized SIFO 8888-to-8787 bridge; left untouched."
    fi
  fi

  if opencode_pid; then
    pid="$(cat "$USER_HOME/.local/state/sifo/opencode-web.pid" 2>/dev/null || true)"
    command_line="$(run_as_user ps -p "$pid" -o args= 2>/dev/null || true)"
    if [[ "$pid" =~ ^[0-9]+$ && "$command_line" == *"opencode"* && ( "$command_line" == *"serve"* || "$command_line" == *"web"* ) ]]; then
      run_as_user kill "$pid" 2>/dev/null || true
      wait_count=0
      while run_as_user kill -0 "$pid" 2>/dev/null && [[ "$wait_count" -lt 30 ]]; do
        sleep 0.2
        wait_count=$((wait_count+1))
      done
      if run_as_user kill -0 "$pid" 2>/dev/null; then
        command_line="$(run_as_user ps -p "$pid" -o args= 2>/dev/null || true)"
        if [[ "$command_line" == *"opencode"* && ( "$command_line" == *"serve"* || "$command_line" == *"web"* ) ]]; then
          run_as_user kill -9 "$pid" 2>/dev/null || true
        fi
      fi
      run_as_user rm -f "$USER_HOME/.local/state/sifo/opencode-web.pid" 2>/dev/null || true
      say "STOPPED: manager-tracked OpenCode Web; CLI, config and data remain installed."
    fi
  fi

  say "Companion WebUIs are stopped; Hermes configuration, credentials, session token and user data are preserved."
}


repair_systemd_one() {
  local component="$1" execstart=""
  case "$component" in
    ollama)
      has_sys_unit ollama.service || { say "SKIP: ollama.service tidak ditemukan."; return 1; }
      systemctl_root daemon-reload && systemctl_root enable ollama.service && systemctl_root restart ollama.service && systemctl_root is-active --quiet ollama.service || return 1
      say "OK: ollama.service aktif (port 11434)." ;;
    agent)
      if user_has_command hermes; then say "OK: Hermes Agent CLI tersedia. Tidak ada unit mandiri; daemon-nya Hermes Gateway."; else say "SKIP: Hermes Agent belum terpasang."; return 1; fi ;;
    gateway)
      local gu gs
      gu="$(gateway_unit_for_scope user || true)"
      gs="$(gateway_unit_for_scope system || true)"
      if [[ -n "$gu" ]] && user_systemctl is-active --quiet "$gu" 2>/dev/null; then
        say "OK: Hermes Gateway user unit $gu aktif."
      elif [[ -n "$gs" ]] && systemctl_root is-active --quiet "$gs" 2>/dev/null; then
        say "OK: Hermes Gateway system unit $gs aktif."
      else
        say "ERROR: Hermes Gateway unit existing belum aktif atau tidak ditemukan."
        return 1
      fi
      ;;
    opencode)
      user_has_command opencode || { say "SKIP: OpenCode CLI belum terpasang."; return 1; }
      start_opencode_web || return 1
      user_systemctl daemon-reload && user_systemctl enable opencode-web.service && user_systemctl is-active --quiet opencode-web.service || return 1
      say "OK: opencode-web.service aktif (port $OPENCODE_PORT)." ;;
    litellm)
      if has_sys_unit sifo-litellm.service; then systemctl_root daemon-reload && systemctl_root enable sifo-litellm.service && systemctl_root restart sifo-litellm.service && systemctl_root is-active --quiet sifo-litellm.service || return 1
      elif has_user_unit litellm.service; then user_systemctl daemon-reload && user_systemctl enable litellm.service && user_systemctl restart litellm.service && user_systemctl is-active --quiet litellm.service || return 1
      else say "SKIP: unit LiteLLM tidak ditemukan; tidak membuat proxy kedua."; return 1; fi
      say "OK: LiteLLM aktif (port 4000)." ;;
    webui)
      if has_user_unit hermes-webui.service; then user_systemctl daemon-reload && user_systemctl enable hermes-webui.service && user_systemctl restart hermes-webui.service && user_systemctl is-active --quiet hermes-webui.service || return 1
      elif has_sys_unit hermes-webui.service; then systemctl_root daemon-reload && systemctl_root enable hermes-webui.service && systemctl_root restart hermes-webui.service && systemctl_root is-active --quiet hermes-webui.service || return 1
      elif d="$(webui_dir 2>/dev/null)"; then say "Checkout $d ada tetapi tidak ada unit systemd. Gunakan ctl.sh; tidak membuat unit spekulatif."; return 1
      else say "SKIP: Hermes WebUI modifan/unit tidak ditemukan."; return 1; fi
      say "OK: Hermes WebUI modifan aktif (port $WEBUI_PORT)." ;;
    bridge)
      has_sys_unit hermes-lan-bridge.service || { say "SKIP: hermes-lan-bridge.service tidak ditemukan."; return 1; }
      execstart="$(systemctl_root show hermes-lan-bridge.service -p ExecStart --value 2>/dev/null || true)"
      if [[ "$execstart" != *"/usr/bin/socat"* || "$execstart" != *"TCP-LISTEN:8888"* || "$execstart" != *"TCP:127.0.0.1:8787"* ]]; then say "ERROR: unit bukan SIFO LAN Bridge 8888 -> 8787; tidak ditimpa."; return 1; fi
      systemctl_root daemon-reload && systemctl_root enable hermes-lan-bridge.service && systemctl_root restart hermes-lan-bridge.service && systemctl_root is-active --quiet hermes-lan-bridge.service || return 1
      say "OK: LAN Bridge aktif (8888 -> 8787)." ;;
    sifo)
      systemctl_root daemon-reload && systemctl_root enable sifo-git-orchestrator.service sifo-litellm.service sifo-super-chat.service && systemctl_root restart sifo-super-chat.service || return 1
      for unit in sifo-git-orchestrator.service sifo-litellm.service sifo-super-chat.service; do systemctl_root is-active --quiet "$unit" || return 1; done
      say "OK: SIFO, Git Orchestrator, LiteLLM aktif (7779 + internal + 4000)." ;;
    *) return 2 ;;
  esac
}
cmd_systemd_repair_menu() {
  local component answer
  local -a components=(ollama agent gateway opencode litellm webui bridge sifo)
  local -a labels=("Ollama" "Hermes Agent CLI" "Hermes Gateway/native WebUI" "OpenCode Web" "LiteLLM Proxy" "Hermes WebUI modifan" "Hermes LAN Bridge" "SIFO + Git Orchestrator")
  local -a purposes=("Local inference runtime" "Agent CLI dependency; no standalone systemd unit" "Agent gateway dan official browser handoff" "Coding agent web server" "AI provider proxy" "Modified Hermes browser interface" "LAN forwarder ke WebUI modifan" "Main web app dan orchestration")
  local -a ports=("11434" "Tidak ada" "8000" "$OPENCODE_PORT" "4000" "$WEBUI_PORT" "8888 -> 8787" "7779 + internal")
  say ""
  say "=== REPAIR SYSTEMD SATU PER SATU ==="
  say "Y = repair unit; N = tidak mengubah komponen."
  for i in "${!components[@]}"; do
    component="${components[$i]}"
    say ""
    say "[$((i+1))/${#components[@]}] ${labels[$i]}"
    say "  Fungsi: ${purposes[$i]}"
    say "  Port: ${ports[$i]}"
    printf '  Repair unit ini? [y/N]: '
    read -r answer || answer="n"
    case "$answer" in
      y|Y|yes|YES|ya|YA) if repair_systemd_one "$component"; then say "  HASIL: BERHASIL"; else say "  HASIL: GAGAL/DILEWATI; lanjut ke komponen berikutnya."; fi ;;
      *) say "  HASIL: DILEWATI; tidak ada perubahan." ;;
    esac
  done
  say "Menu repair systemd selesai."
}

usage() {
  cat <<'EOF'
SIFO Ecosystem Manager
  ./sifo-ecosystem.sh status
  ./sifo-ecosystem.sh repair-existing
  ./sifo-ecosystem.sh start
  ./sifo-ecosystem.sh stop
  ./sifo-ecosystem.sh webui-restart
  ./sifo-ecosystem.sh webui-diagnose
  ./sifo-ecosystem.sh native-webui-diagnose
  ./sifo-ecosystem.sh native-webui-open
  ./sifo-ecosystem.sh companion-ui-stop
  sudo ./sifo-ecosystem.sh bridge-fix
  ./sifo-ecosystem.sh install <agent|webui|gateway|opencode|litellm>
  ./sifo-ecosystem.sh install-menu
  ./sifo-ecosystem.sh repair-systemd-menu
  ./sifo-ecosystem.sh auto

Perintah auto mendeteksi komponen existing dan menawarkan instalasi komponen yang hilang satu per satu.
Ollama Vulkan dikelola installer utama SIFO. OpenCode Web bind 0.0.0.0 dan menggunakan autentikasi password bawaan OpenCode.
EOF
}
case "${1:-status}" in
  status) cmd_status ;;
  repair-existing) cmd_repair_existing ;;
  start) cmd_start ;;
  stop) cmd_stop ;;
  webui-restart) cmd_webui_restart ;;
  webui-diagnose) webui_diagnose ;;
  native-webui-diagnose) cmd_native_webui_diagnose ;;
  native-webui-open) cmd_native_webui_open ;;
  companion-ui-stop) cmd_companion_ui_stop ;;
  bridge-fix) bridge_fix ;;
  install) [[ $# -eq 2 ]] || { usage; exit 2; }; install_one "$2" ;;
  repair-systemd-menu) cmd_systemd_repair_menu ;;
  install-menu)
    say "=== PILIH INSTALASI KOMPONEN ==="
    say "Mau install komponen satu per satu?"
    say "  1) YA"
    say "  2) TIDAK"
    printf 'Pilihan [1/2] (default 2): '
    read -r menu_answer || menu_answer="2"
    if [[ "$menu_answer" == "1" ]]; then
      for c in agent webui gateway opencode; do offer_install "$c"; done
    else
      say "SKIP: seluruh komponen pendamping dilewati."
    fi
    ;;
  auto) cmd_auto ;;
  -h|--help|help) usage ;;
  *) usage; exit 2 ;;
esac
