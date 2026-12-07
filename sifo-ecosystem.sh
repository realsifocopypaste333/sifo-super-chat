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
WEBUI_PORT="${HERMES_WEBUI_PORT:-8787}"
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
user_has_command() {
  run_as_user bash -lc 'command -v "$1" >/dev/null 2>&1' _ "$1"
}
user_command_path() {
  run_as_user bash -lc 'command -v "$1"' _ "$1"
}
systemctl_root() { if (( EUID == 0 )); then systemctl "$@"; else sudo systemctl "$@"; fi; }
has_sys_unit() { systemctl_root cat "$1" >/dev/null 2>&1; }
has_user_unit() { user_systemctl cat "$1" >/dev/null 2>&1; }
port_open() { ss -H -ltn 2>/dev/null | grep -Eq ":${1}([[:space:]]|$)"; }
say() { printf '%s\n' "$*"; }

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
  local pfile="$USER_HOME/.local/state/sifo/opencode-web.pid" p=""
  [[ -r "$pfile" ]] && p="$(cat "$pfile" 2>/dev/null || true)"
  [[ -n "$p" ]] && kill -0 "$p" 2>/dev/null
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

cmd_status() {
  say "=== SIFO ECOSYSTEM STATUS ==="
  status_one "Ollama (Vulkan existing)" system ollama.service 11434
  if has_user_unit litellm.service; then
    status_one "LiteLLM existing" user litellm.service 4000
  else
    status_one "LiteLLM SIFO unit" system sifo-litellm.service 4000
  fi
  if has_user_unit hermes-gateway.service; then
    status_one "Hermes Gateway existing" user hermes-gateway.service 8000
  else
    status_one "Hermes Gateway existing" system hermes-gateway.service 8000
  fi
  if has_user_unit hermes-webui.service; then
    status_one "Hermes WebUI" user hermes-webui.service "$WEBUI_PORT"
  elif d="$(webui_dir 2>/dev/null)"; then
    "$d/ctl.sh" status 2>/dev/null || true
  else
    status_one "Hermes WebUI" user hermes-webui.service "$WEBUI_PORT"
  fi
  if user_has_command hermes; then
    say "  Hermes Agent CLI        TERPASANG ($(user_command_path hermes))"
  else
    say "  Hermes Agent CLI        TIDAK ADA"
  fi
  status_one "Hermes LAN Bridge" system hermes-lan-bridge.service 8888
  if (user_has_command opencode); then
    if opencode_pid; then say "  OpenCode Web            RUNNING (PID terkelola SIFO)"; elif port_open "$OPENCODE_PORT"; then say "  OpenCode Web            port $OPENCODE_PORT dipakai (tidak disentuh)"; else say "  OpenCode CLI             TERPASANG / Web belum berjalan"; fi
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

cmd_start() {
  # Ollama is deliberately not reconfigured or relaunched: reuse the user's running daemon/unit.
  if has_sys_unit ollama.service; then
    systemctl_root start ollama.service
    say "OK: Ollama existing systemd unit (Vulkan environment/config tetap milik pengguna)."
  elif port_open 11434; then
    say "OK: Ollama sudah berjalan pada port 11434; tidak disentuh."
  else
    say "SKIP: Ollama belum tersedia. Jalankan sudo bash install.sh agar runtime dipasang dengan profil Vulkan-only SIFO."
  fi

  if has_user_unit litellm.service; then
    user_systemctl start litellm.service
    say "OK: litellm.service (user; konfigurasi existing)."
  elif has_sys_unit sifo-litellm.service; then
    systemctl_root start sifo-litellm.service
    say "OK: sifo-litellm.service (system; konfigurasi existing)."
  elif port_open 4000; then
    say "OK: LiteLLM sudah merespons pada port 4000; tidak disentuh."
  else
    say "SKIP: LiteLLM belum ditemukan. Tidak membuat konfigurasi proxy baru."
  fi
  if has_user_unit hermes-gateway.service; then
    user_systemctl start hermes-gateway.service
    say "OK: Hermes Gateway (user systemd)."
  elif has_sys_unit hermes-gateway.service; then
    systemctl_root start hermes-gateway.service
    say "OK: Hermes Gateway (systemd system)."
  else
    say "SKIP: Hermes Gateway belum terpasang. Gunakan: $0 install gateway"
  fi

  if has_user_unit hermes-webui.service; then
    user_systemctl start hermes-webui.service
  elif d="$(webui_dir 2>/dev/null)"; then
    if user_has_command hermes; then
      run_as_user bash -c 'cd "$1" && ./ctl.sh start' _ "$d"
    else
      say "SKIP: Hermes WebUI checkout ada, tetapi Hermes Agent CLI belum terpasang. Pilih install agent dahulu."
    fi
  elif port_open "$WEBUI_PORT"; then
    say "OK: port Hermes WebUI $WEBUI_PORT sudah aktif; tidak menjalankan instance kedua."
  else
    say "SKIP: Hermes WebUI belum terpasang. Gunakan: $0 install webui"
  fi

  start_unit_if_present system hermes-lan-bridge.service
  # OpenCode is optional; general ecosystem startup must not launch it.
  say "SKIP: OpenCode Web tidak dijalankan otomatis. Gunakan perintah khusus jika ingin menjalankannya."
}

cmd_stop() {
  # Stop only named systemd units and the exact OpenCode PID recorded by this manager.
  for unit in hermes-lan-bridge.service; do
    has_sys_unit "$unit" && systemctl_root stop "$unit" || true
  done
  for unit in litellm.service hermes-webui.service; do
    has_user_unit "$unit" && user_systemctl stop "$unit" || true
  done
  if has_user_unit hermes-gateway.service; then user_systemctl stop hermes-gateway.service || true
  elif has_sys_unit hermes-gateway.service; then systemctl_root stop hermes-gateway.service || true
  fi
  has_sys_unit sifo-litellm.service && systemctl_root stop sifo-litellm.service || true
  if d="$(webui_dir 2>/dev/null)" && ! has_user_unit hermes-webui.service; then run_as_user bash -c 'cd "$1" && ./ctl.sh stop' _ "$d" || true; fi
  local pfile="$USER_HOME/.local/state/sifo/opencode-web.pid" p=""
  if [[ -r "$pfile" ]]; then
    p="$(cat "$pfile" 2>/dev/null || true)"
    if [[ "$p" =~ ^[0-9]+$ ]] && kill -0 "$p" 2>/dev/null; then kill "$p"; fi
    rm -f "$pfile"
  fi
  say "Selesai. Ollama sengaja dibiarkan berjalan; proses lain di luar unit/PID terkelola tidak disentuh."
}

install_one() {
  local component="$1"
  case "$component" in
    agent|hermes-agent)
      if user_has_command hermes; then
        say "Hermes Agent sudah terpasang: $(user_command_path hermes); tidak install ulang."
        return 0
      fi
      command -v curl >/dev/null || { say "curl tidak ditemukan."; return 1; }
      say "Memasang Hermes Agent CLI dari installer resmi Nous Research untuk pengguna $USER_NAME."
      run_as_user bash -lc 'curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash'
      if user_has_command hermes; then
        say "Hermes Agent berhasil dipasang: $(user_command_path hermes)"
      else
        say "Installer selesai tetapi perintah hermes belum terdeteksi. Periksa log di ~/.hermes/logs/install.log dan PATH pengguna."
        return 1
      fi
      ;;
    webui)
      if has_user_unit hermes-webui.service || port_open "$WEBUI_PORT"; then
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
      say "Menjalankan lifecycle resmi Hermes WebUI (ctl.sh start). Bootstrap dapat memasang Hermes Agent jika memang belum ada."
      run_as_user bash -c 'cd "$1" && ./ctl.sh start' _ "$WEBUI_DIR"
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
      if has_user_unit hermes-gateway.service || has_sys_unit hermes-gateway.service; then
        say "Hermes Gateway service sudah ada; tidak install ulang."
        return 0
      fi
      say "Memasang Hermes Gateway melalui CLI resmi Hermes sebagai pengguna $USER_NAME."
      run_as_user bash -lc "hermes gateway install"
      run_as_user bash -lc "hermes gateway start"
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
ExecStart=$project_dir/venv/bin/litellm --config $project_dir/deploy/litellm_config.yaml --host 127.0.0.1 --port 4000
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
    webui) has_user_unit hermes-webui.service || port_open "$WEBUI_PORT" || webui_dir >/dev/null 2>&1 ;;
    gateway) has_user_unit hermes-gateway.service || has_sys_unit hermes-gateway.service ;;
    opencode) user_has_command opencode ;;
    litellm) has_user_unit litellm.service || has_sys_unit sifo-litellm.service || port_open 4000 ;;

    *) return 1 ;;
  esac
}
component_label() {
  case "$1" in
    agent|hermes-agent) printf 'Hermes Agent CLI' ;;
    webui) printf 'Hermes WebUI (nesquena)' ;;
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
      if d="$(webui_dir 2>/dev/null)"; then
        user_has_command hermes || { say "Hermes Agent CLI belum tersedia; WebUI tidak dapat diperbarui."; return 1; }
        say "Memperbarui checkout Hermes WebUI dari repository upstream (tanpa menghapus data pengguna)."
        run_as_user git -C "$d" pull --ff-only
        run_as_user bash -c 'cd "$1" && ./ctl.sh start' _ "$d"
      elif has_user_unit hermes-webui.service; then
        say "Checkout WebUI tidak ditemukan; hanya mengaktifkan unit existing tanpa menghapus konfigurasi."
        user_systemctl start hermes-webui.service
      else
        say "Checkout Hermes WebUI tidak ditemukan; tidak ada yang dapat diperbarui."
        return 1
      fi
      ;;
    gateway)
      user_has_command hermes || { say "Hermes Agent CLI belum tersedia; pasang Agent dahulu."; return 1; }
      run_as_user bash -lc 'hermes gateway install'
      run_as_user bash -lc 'hermes gateway start'
      say "OK: Hermes Gateway dipasang ulang/diaktifkan atas pilihan pengguna."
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
        if ! manage_existing "$component"; then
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
    if ! install_one "$component"; then
      say "ERROR: instalasi $component gagal atau dependensinya belum tersedia; komponen berikutnya tetap bisa dipilih."
    fi
  else
    say "SKIP: $component dilewati sesuai pilihan."
  fi
  return 0
}
cmd_auto() {
  say "=== DETEKSI SIFO ECOSYSTEM ==="
  if [[ "${SIFO_AUTO_INSTALL_ALL:-0}" == "1" ]]; then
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
    # Manual mode was explicitly selected in install.sh. Do not ask a second
    # redundant YES/NO question; offer each optional component individually.
    for component in agent webui gateway opencode; do
      offer_install "$component"
    done
  fi
  if [[ "${SIFO_AUTO_INSTALL_ALL:-0}" == "1" ]]; then
    if has_sys_unit hermes-lan-bridge.service; then
      systemctl_root enable --now hermes-lan-bridge.service
      say "START: Hermes LAN Bridge existing (mode install semua)."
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
# Native Hermes Webapp (the built-in Gateway web client on 127.0.0.1:8000).
# It is separate from the modified SIFO WebUI (8787) and socat LAN Bridge (8888).
native_webui_prepare_local() {
  if ! user_has_command hermes; then
    say "GAGAL: Hermes CLI tidak ditemukan untuk pengguna $USER_NAME."
    return 1
  fi

  # Repair only the Hermes home/config ownership left by older root-run commands.
  # Never recursively chown unrelated Hermes data and never replace the session token.
  if [[ -d "$HERMES_HOME" ]]; then
    local owner config_file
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
  fi

  local configure_result
  if ! configure_result="$(run_as_user env HOME="$USER_HOME" HERMES_HOME="$HERMES_HOME" bash -lc '
    set -Eeuo pipefail
    changed=0
    current="$(hermes config get webapp.enabled --raw 2>/dev/null || true)"
    if [[ "$current" != "true" ]]; then hermes config set webapp.enabled true; changed=1; fi
    current="$(hermes config get webapp.host --raw 2>/dev/null || true)"
    if [[ "$current" != "127.0.0.1" ]]; then hermes config set webapp.host 127.0.0.1; changed=1; fi
    current="$(hermes config get webapp.port --raw 2>/dev/null || true)"
    if [[ "$current" != "8000" ]]; then hermes config set webapp.port 8000; changed=1; fi
    public_url="$(hermes config get webapp.public_url --raw 2>/dev/null || true)"
    if [[ -n "$public_url" && "$public_url" != "null" && "$public_url" != "None" ]]; then
      hermes config unset webapp.public_url
      changed=1
    fi
    mkdir -p "$HERMES_HOME/webapp"
    printf "SIFO_NATIVE_WEBAPP_CONFIG_CHANGED=%s\\n" "$changed"
  ')"; then
    say "GAGAL: pengaturan Hermes Webapp lokal tidak dapat ditulis; sesi lama tetap dipertahankan."
    return 1
  fi

  if (( EUID == 0 )); then
    chown "$USER_NAME:$(id -gn "$USER_NAME")" "$HERMES_HOME/webapp" || return 1
    chmod 700 "$HERMES_HOME/webapp" || return 1
    if [[ -f "$HERMES_HOME/webapp/session-token" && ! -L "$HERMES_HOME/webapp/session-token" ]]; then
      chown "$USER_NAME:$(id -gn "$USER_NAME")" "$HERMES_HOME/webapp/session-token" || return 1
      chmod 600 "$HERMES_HOME/webapp/session-token" || return 1
    fi
  else
    run_as_user chmod 700 "$HERMES_HOME/webapp" || return 1
    if run_as_user test -f "$HERMES_HOME/webapp/session-token" && ! run_as_user test -L "$HERMES_HOME/webapp/session-token"; then
      run_as_user chmod 600 "$HERMES_HOME/webapp/session-token" || return 1
    fi
  fi

  if [[ "$configure_result" == *"SIFO_NATIVE_WEBAPP_CONFIG_CHANGED=1"* ]]; then
    if has_user_unit hermes-gateway.service && user_systemctl is-active --quiet hermes-gateway.service 2>/dev/null; then
      user_systemctl restart hermes-gateway.service || say "PERINGATAN: Hermes Gateway user gagal direstart setelah konfigurasi Webapp berubah."
    elif has_sys_unit hermes-gateway.service && systemctl_root is-active --quiet hermes-gateway.service 2>/dev/null; then
      systemctl_root restart hermes-gateway.service || say "PERINGATAN: Hermes Gateway system gagal direstart setelah konfigurasi Webapp berubah."
    fi
  fi
  say "OK: Hermes Webapp asli diarahkan ke 127.0.0.1:8000; public_url dilepas, sesi browser lama dipertahankan."
}

cmd_native_webui_diagnose() {
  say "=== DIAGNOSIS HERMES WEBAPP ASLI :8000 ==="
  say "[PORT]"
  ss -ltnp 'sport = :8000' 2>/dev/null | tail -n 2 || true
  say "[HTTP]"
  curl -sS --max-time 3 -o /dev/null -w '127.0.0.1:8000 -> HTTP %{http_code}\\n' http://127.0.0.1:8000/ 2>&1 || true
  say "[HERMES]"
  if user_has_command hermes; then
    run_as_user env HOME="$USER_HOME" HERMES_HOME="$HERMES_HOME" bash -lc '
      hermes webapp --status 2>&1 || true
      printf "webapp.enabled: "; hermes config get webapp.enabled --raw 2>/dev/null || true
      printf "webapp.host: "; hermes config get webapp.host --raw 2>/dev/null || true
      printf "webapp.port: "; hermes config get webapp.port --raw 2>/dev/null || true
      public_url="$(hermes config get webapp.public_url --raw 2>/dev/null || true)"
      if [[ -n "$public_url" && "$public_url" != "null" && "$public_url" != "None" ]]; then
        echo "webapp.public_url: CONFIGURED (value hidden; remote sign-in gate is enabled)"
      else
        echo "webapp.public_url: unset"
      fi
      token_file="$HERMES_HOME/webapp/session-token"
      if [[ -f "$token_file" && ! -L "$token_file" ]]; then
        printf "webapp/session-token: "
        stat -c "%U:%G mode=%a size=%s bytes" "$token_file" 2>/dev/null || true
      else
        echo "webapp/session-token: not created yet"
      fi
    '
  else
    say "Perintah hermes tidak ditemukan untuk pengguna ini."
  fi
  say "[GATEWAY SERVICE]"
  if has_user_unit hermes-gateway.service; then
    user_systemctl show hermes-gateway.service -p ActiveState -p SubState -p Result --value 2>&1 | paste -sd '/' - || true
  elif has_sys_unit hermes-gateway.service; then
    systemctl_root show hermes-gateway.service -p ActiveState -p SubState -p Result --value 2>&1 | paste -sd '/' - || true
  else
    say "hermes-gateway.service tidak ditemukan."
  fi
  say "Mode loopback tidak meminta username/password jaringan."
  say "Tab baru/URL mentah tetap memerlukan handoff satu-kali; gunakan native-webui-open."
}

cmd_native_webui_open() {
  say "=== BUKA HERMES WEBAPP ASLI :8000 ==="
  native_webui_prepare_local || return 1
  # The official CLI opens a private one-use sign-in link for this desktop user.
  # Use the same tab afterward; a fresh tab must repeat this handoff.
  run_as_user env HOME="$USER_HOME" HERMES_HOME="$HERMES_HOME" bash -lc 'hermes webapp'
}

usage() {
  cat <<'EOF'
SIFO Ecosystem Manager
  ./sifo-ecosystem.sh status
  ./sifo-ecosystem.sh start
  ./sifo-ecosystem.sh stop
  ./sifo-ecosystem.sh native-webui-open
  ./sifo-ecosystem.sh native-webui-diagnose
  ./sifo-ecosystem.sh install <agent|webui|gateway|opencode|litellm>
  ./sifo-ecosystem.sh install-menu
  ./sifo-ecosystem.sh auto

Perintah auto mendeteksi komponen existing dan menawarkan instalasi komponen yang hilang satu per satu.
Ollama Vulkan dikelola installer utama SIFO. OpenCode Web bind localhost.
EOF
}
case "${1:-status}" in
  status) cmd_status ;;
  start) cmd_start ;;
  stop) cmd_stop ;;
  native-webui-open) cmd_native_webui_open ;;
  native-webui-diagnose) cmd_native_webui_diagnose ;;
  install) [[ $# -eq 2 ]] || { usage; exit 2; }; install_one "$2" ;;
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
