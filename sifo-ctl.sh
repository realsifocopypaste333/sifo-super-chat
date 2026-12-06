#!/usr/bin/env bash
# SIFO Super Chat (proyek: ai_otak_lokal) - sifo-ctl.sh
# Lisensi skrip & komentar / License for script & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen yang dikendalikan mempertahankan lisensinya masing-masing / Controlled components
# keep their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
# ============================================================
#  SIFO Service Control (bilingual ID/EN)
#  Mengatur semua layanan SIFO Super Chat:
#    ollama  :11434 | litellm :4000 | web :7779
#
#  PENTING / IMPORTANT:
#  - "stop" HANYA menghentikan layanan yang DILUNCURKAN oleh
#    SIFO sendiri (ditandai run/ollama.kita). Ollama yang sudah
#    berjalan milik systemd/Anda TIDAK disentuh.
#    "stop" only stops services LAUNCHED by SIFO itself (flag
#    run/ollama.kita). An already-running system Ollama is left
#    untouched.
#  - mode "foreground": web berjalan di depan; begitu web
#    ditutup (Ctrl+C / tab / shutdown), SEMUA layanan ikut mati.
#    "foreground" mode: web runs in front; the moment the web
#    app is closed, ALL services stop with it.
#
#  Pemakaian / Usage:
#    bash sifo-ctl.sh start|stop|stop-all|restart|status|foreground|open
# ============================================================
set -u

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_USER="${SUDO_USER:-$(id -un)}"
APP_HOME="$(getent passwd "$APP_USER" | cut -d: -f6)"
APP_HOME="${APP_HOME:-$HOME}"
APP_UID="$(id -u "$APP_USER")"
USER_RUNTIME="/run/user/$APP_UID"
USER_BUS="$USER_RUNTIME/bus"
cd "$DIR"

userctl() {
  [ -S "$USER_BUS" ] || return 1
  if [ "$(id -un)" = "$APP_USER" ]; then
    env HOME="$APP_HOME" XDG_RUNTIME_DIR="$USER_RUNTIME" DBUS_SESSION_BUS_ADDRESS="unix:path=$USER_BUS" systemctl --user "$@"
  elif [ "$(id -u)" -eq 0 ]; then
    runuser -u "$APP_USER" -- env HOME="$APP_HOME" XDG_RUNTIME_DIR="$USER_RUNTIME" DBUS_SESSION_BUS_ADDRESS="unix:path=$USER_BUS" systemctl --user "$@"
  else
    return 1
  fi
}
unit_user_ada() { userctl cat "$1" >/dev/null 2>&1; }
# Load private settings for manually launched LiteLLM and Django processes.
if [ -f "$DIR/.env" ]; then
  set -a
  # shellcheck disable=SC1091
  . "$DIR/.env"
  set +a
fi
PORT_WEB="${PORT_WEB:-7779}"
PORT_LITELLM="${PORT_LITELLM:-4000}"
PORT_OLLAMA="${PORT_OLLAMA:-11434}"
B="${SIFO_LANG:-id}"
RUN="$DIR/run"
mkdir -p "$RUN"

if [ -t 1 ]; then
  CYAN=$'\033[1;36m'; HIJAU=$'\033[1;32m'; MERAH=$'\033[1;31m'; KUNING=$'\033[1;33m'; MUDA=$'\033[2m'; TEBAL=$'\033[1m'; NOL=$'\033[0m'
else
  CYAN=""; HIJAU=""; MERAH=""; KUNING=""; MUDA=""; TEBAL=""; NOL=""
fi

m() { [ "$B" = "$1" ] && { shift; printf '%s\n' "$*"; }; return 0; }
ok()   { printf '%s[OK]%s %s\n' "$HIJAU" "$NOL" "$*"; }
gal()  { printf '%s[!!]%s %s\n' "$MERAH" "$NOL" "$*"; }
info() { printf '%s[SIFO]%s %s\n' "$CYAN" "$NOL" "$*"; }

SPIN_PID=""
mulai_spin() {
  [ -t 1 ] || return 0
  local teks="$1"
  (
    tput civis 2>/dev/null || true
    local i=0 frames='⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏'
    while :; do
      printf '\r%s%s %s%s' "$CYAN" "${frames:$((i % 10)):1}" "$teks" "$NOL"
      i=$((i + 1)); sleep 0.08
    done
  ) &
  SPIN_PID=$!
}
henti_spin() {
  if [ -n "$SPIN_PID" ]; then
    kill "$SPIN_PID" 2>/dev/null || true
    wait "$SPIN_PID" 2>/dev/null || true
    SPIN_PID=""
  fi
  [ -t 1 ] && printf '\r\033[K'
  return 0
}

port_aktif() {
  (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null || return 1
  exec 3>&- 3<&- 2>/dev/null || true
  return 0
}
unit_aktif()   { systemctl is-active --quiet "$1" 2>/dev/null; }
# systemd units may be shipped by Debian under /lib or /usr/lib, not only /etc.
unit_ada()     { systemctl cat "$1" >/dev/null 2>&1; }
tunggu_port()  { local p="$1" n=0; while [ $n -lt 100 ]; do port_aktif "$p" && return 0; sleep 0.2; n=$((n+1)); done; return 1; }

banner() {
  printf '%s' "$CYAN"
  cat <<'BANNER'
   ____  ___ ___________   ____  ____  __    ___  ____
  / ___|/ _ \__  / ____| |  _ \|  _ \/  \  / _ \/ ___|
  \___ \ (_) |/ /|  _|   | |_) | |_) / _ \ | | | \___ \
   ___) \__, / / | |___  |  _ <|  __/ ___ \| |_| |___) |
  |____/  /_//_/ |_____| |_| \_\_| /_/   \_\___/|____/
BANNER
  printf '%s        Service Control  •  ollama:%s  litellm:%s  web:%s%s\n\n' "$MUDA" "$PORT_OLLAMA" "$PORT_LITELLM" "$PORT_WEB" "$NOL"
}

# ------------------------------------------------------------
#  START
# ------------------------------------------------------------
mulai_ollama() {
  if unit_aktif ollama.service; then
    ok "$(m id "ollama: berjalan (systemd)" && m en "ollama: running (systemd)")"
    return 0
  fi
  if port_aktif "$PORT_OLLAMA"; then
    ok "$(m id "ollama: sudah berjalan (bukan milik SIFO — tidak akan disentuh)" && m en "ollama: already running (not SIFO-owned — will be left untouched)")"
    return 0
  fi
  if unit_ada ollama.service; then
    mulai_spin "$(m id "memulai ollama via systemd..." && m en "starting ollama via systemd...")"
    if "${SUDO:-}" systemctl start ollama.service 2>/dev/null; then
      tunggu_port "$PORT_OLLAMA" && { henti_spin; ok "$(m id "ollama: dimulai via systemd" && m en "ollama: started via systemd")"; return 0; }
    fi
    henti_spin
  fi
  if command -v ollama >/dev/null 2>&1; then
    mulai_spin "$(m id "memulai ollama (proses SIFO)..." && m en "starting ollama (SIFO-owned process)...")"
    env OLLAMA_HOST="0.0.0.0:11434" OLLAMA_ORIGINS="*" OLLAMA_VULKAN=1 OLLAMA_IGPU_ENABLE=1 OLLAMA_FLASH_ATTENTION=1 OLLAMA_KV_CACHE_TYPE=q4_0 OLLAMA_CONTEXT_LENGTH=262144 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_NUM_PARALLEL=1 OLLAMA_GPU_OVERHEAD=0 OLLAMA_KEEP_ALIVE=-1 OLLAMA_LOAD_TIMEOUT=5m nohup ollama serve >"$RUN/ollama.log" 2>&1 &
    echo $! > "$RUN/ollama.pid"
    touch "$RUN/ollama.kita"
    if tunggu_port "$PORT_OLLAMA"; then
      henti_spin; ok "$(m id "ollama: dimulai (pid $(cat "$RUN/ollama.pid"))" && m en "ollama: started (pid $(cat "$RUN/ollama.pid"))")"
    else
      henti_spin; gal "$(m id "ollama: belum merespons (lihat run/ollama.log)" && m en "ollama: not responding yet (see run/ollama.log)")"
    fi
  else
    gal "$(m id "ollama tidak ditemukan — lewati" && m en "ollama not found — skipping")"
  fi
  return 0
}

mulai_litellm() {
  if unit_aktif sifo-litellm.service; then
    ok "$(m id "litellm: berjalan (systemd)" && m en "litellm: running (systemd)")"
    return 0
  fi
  if port_aktif "$PORT_LITELLM"; then
    ok "$(m id "litellm: sudah berjalan di port $PORT_LITELLM" && m en "litellm: already running on port $PORT_LITELLM")"
    return 0
  fi
  # Prefer a discovered user-scoped unit before checking system-scoped units.
  # This avoids launching a second manual LiteLLM when the user unit is installed
  # but currently inactive.
  if unit_user_ada litellm.service; then
    mulai_spin "$(m id "memulai LiteLLM existing (user systemd)..." && m en "starting existing user LiteLLM systemd unit...")"
    if userctl start litellm.service 2>/dev/null && tunggu_port "$PORT_LITELLM"; then
      henti_spin
      ok "$(m id "litellm: dimulai melalui user systemd" && m en "litellm: started through user systemd")"
      return 0
    fi
    henti_spin
    gal "$(m id "litellm: user unit gagal start; periksa journalctl --user -u litellm.service" && m en "litellm: user unit failed to start; inspect journalctl --user -u litellm.service")"
    return 0
  fi
  # Reuse an existing system-scoped LiteLLM unit before attempting SIFO's
  # manually launched fallback. Do not create a second listener on port 4000.
  if unit_ada litellm.service; then
    mulai_spin "$(m id "memulai LiteLLM existing via systemd..." && m en "starting existing LiteLLM systemd unit...")"
    if systemctl start litellm.service 2>/dev/null && tunggu_port "$PORT_LITELLM"; then
      henti_spin
      ok "$(m id "litellm: dimulai via unit existing" && m en "litellm: started through existing unit")"
      return 0
    fi
    henti_spin
    gal "$(m id "litellm: unit existing gagal start; periksa journalctl -u litellm.service" && m en "litellm: existing unit failed to start; inspect journalctl -u litellm.service")"
    return 0
  fi
  # The SIFO-managed system unit is also preferred over running another copy
  # directly from the virtualenv.
  if unit_ada sifo-litellm.service; then
    mulai_spin "$(m id "memulai sifo-litellm.service..." && m en "starting sifo-litellm.service...")"
    if systemctl start sifo-litellm.service 2>/dev/null && tunggu_port "$PORT_LITELLM"; then
      henti_spin
      ok "$(m id "litellm: dimulai melalui unit SIFO" && m en "litellm: started through SIFO systemd unit")"
      return 0
    fi
    henti_spin
    gal "$(m id "litellm: sifo-litellm.service gagal start; periksa journalctl -u sifo-litellm.service" && m en "litellm: sifo-litellm.service failed; inspect journalctl -u sifo-litellm.service")"
    return 0
  fi
  if [ -x "$DIR/venv/bin/litellm" ] && [ -f "$DIR/deploy/litellm_config.yaml" ]; then
    mulai_spin "$(m id "memulai litellm proxy..." && m en "starting litellm proxy...")"
    nohup "$DIR/venv/bin/litellm" --config "$DIR/deploy/litellm_config.yaml" \
      --host 127.0.0.1 --port "$PORT_LITELLM" >"$RUN/litellm.log" 2>&1 &
    echo $! > "$RUN/litellm.pid"
    touch "$RUN/litellm.kita"
    if tunggu_port "$PORT_LITELLM"; then
      henti_spin; ok "$(m id "litellm: dimulai (pid $(cat "$RUN/litellm.pid"))" && m en "litellm: started (pid $(cat "$RUN/litellm.pid"))")"
    else
      henti_spin; gal "$(m id "litellm: belum merespons (lihat run/litellm.log)" && m en "litellm: not responding yet (see run/litellm.log)")"
    fi
  else
    gal "$(m id "litellm/venv tidak lengkap — web tetap jalan tanpa proxy" && m en "litellm/venv incomplete — web still runs without proxy")"
  fi
  return 0
}

mulai_web() {
  if unit_aktif sifo-super-chat.service; then
    ok "$(m id "web: berjalan (systemd) di http://127.0.0.1:$PORT_WEB" && m en "web: running (systemd) at http://127.0.0.1:$PORT_WEB")"
    return 0
  fi
  if port_aktif "$PORT_WEB"; then
    ok "$(m id "web: sudah berjalan di http://127.0.0.1:$PORT_WEB" && m en "web: already running at http://127.0.0.1:$PORT_WEB")"
    return 0
  fi
  mulai_spin "$(m id "memulai web SIFO Super Chat..." && m en "starting SIFO Super Chat web...")"
  SIFO_ALLOW_SHUTDOWN=1 nohup "$DIR/venv/bin/python" "$DIR/manage.py" runserver "127.0.0.1:$PORT_WEB" --noreload \
    >"$RUN/web.log" 2>&1 &
  echo $! > "$RUN/web.pid"
  touch "$RUN/web.kita"
  if tunggu_port "$PORT_WEB"; then
    henti_spin; ok "$(m id "web: http://127.0.0.1:$PORT_WEB (pid $(cat "$RUN/web.pid"))" && m en "web: http://127.0.0.1:$PORT_WEB (pid $(cat "$RUN/web.pid"))")"
  else
    henti_spin; gal "$(m id "web: gagal start (lihat run/web.log)" && m en "web: failed to start (see run/web.log)")"
  fi
  return 0
}

cmd_start() {
  banner
  info "$(m id "Memulai semua layanan SIFO..." && m en "Starting all SIFO services...")"
  mulai_ollama
  mulai_litellm
  mulai_web
  echo
  info "$(m id "Buka: http://127.0.0.1:$PORT_WEB" && m en "Open: http://127.0.0.1:$PORT_WEB")"
  info "$(m id "Status: bash sifo-ctl.sh status  |  Matikan: bash sifo-ctl.sh stop" && m en "Status: bash sifo-ctl.sh status  |  Stop: bash sifo-ctl.sh stop")"
}

# ------------------------------------------------------------
#  STOP — hanya yang diluncurkan SIFO / only SIFO-launched ones
# ------------------------------------------------------------
hentikan_unit() {
  local unit="$1" nama="$2"
  if unit_ada "$unit" && unit_aktif "$unit"; then
    mulai_spin "$(m id "menghentikan $nama (systemd)..." && m en "stopping $nama (systemd)...")"
    "${SUDO:-}" systemctl stop "$unit" 2>/dev/null
    henti_spin; ok "$(m id "$nama: dihentikan" && m en "$nama: stopped")"
  elif [ -f "$RUN/$3.kita" ] && [ -f "$RUN/$3.pid" ]; then
    local pid; pid="$(cat "$RUN/$3.pid" 2>/dev/null || true)"
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
      mulai_spin "$(m id "menghentikan $nama (pid $pid)..." && m en "stopping $nama (pid $pid)...")"
      kill "$pid" 2>/dev/null || true
      local n=0; while kill -0 "$pid" 2>/dev/null && [ $n -lt 25 ]; do sleep 0.2; n=$((n+1)); done
      kill -9 "$pid" 2>/dev/null || true
      henti_spin; ok "$(m id "$nama: dihentikan" && m en "$nama: stopped")"
    else
      ok "$(m id "$nama: tidak berjalan" && m en "$nama: not running")"
    fi
    rm -f "$RUN/$3.pid" "$RUN/$3.kita"
  else
    ok "$(m id "$nama: tidak berjalan" && m en "$nama: not running")"
  fi
}

cmd_stop() {
  banner
  info "$(m id "Menghentikan layanan SIFO (yang diluncurkan SIFO saja)..." && m en "Stopping SIFO services (only ones launched by SIFO)...")"
  hentikan_unit sifo-super-chat.service "web" "web"
  hentikan_unit sifo-litellm.service "litellm" "litellm"
  if [ -f "$RUN/ollama.kita" ] && [ -f "$RUN/ollama.pid" ]; then
    hentikan_unit ollama.service "ollama (diluncurkan SIFO / SIFO-launched)" "ollama"
  else
    ok "$(m id "ollama: dibiarkan berjalan (bukan milik SIFO / systemd)" && m en "ollama: left running (not SIFO-owned / systemd)")"
  fi
  rm -f "$RUN"/*.kita "$RUN"/*.pid 2>/dev/null || true
  echo
  ok "$(m id "Semua layanan SIFO sudah mati." && m en "All SIFO services stopped.")"
}

cmd_stop_deps() {
  hentikan_unit sifo-litellm.service "litellm" "litellm" >/dev/null 2>&1 || true
  return 0
}

cmd_stop_all() {
  banner
  info "$(m id "Menghentikan SELURUH layanan SIFO dan runtime pendamping..." && m en "Stopping ALL SIFO and companion runtime services...")"
  local helper="/usr/local/sbin/sifo-system-stop"
  local result=0
  if [ -x "$helper" ]; then
    if [ "$(id -u)" -eq 0 ]; then
      "$helper" || result=1
    elif command -v sudo >/dev/null 2>&1; then
      sudo -n "$helper" || { gal "$(m id "Gagal menjalankan helper systemd. Pastikan installer sudah memasang aturan sudoers SIFO." && m en "Could not run the systemd helper. Ensure the installer installed the SIFO sudoers rule.")"; result=1; }
    else
      gal "$(m id "sudo tidak tersedia; layanan systemd sistem tidak dapat dihentikan." && m en "sudo is unavailable; system systemd services cannot be stopped.")"
      result=1
    fi
  else
    gal "$(m id "Helper shutdown SIFO tidak ditemukan: $helper" && m en "SIFO shutdown helper not found: $helper")"
    result=1
  fi

  # Stop companion units owned by the current desktop user's systemd session.
  if systemctl --user show-environment >/dev/null 2>&1; then
    for unit in litellm.service hermes-gateway.service hermes-webui.service; do
      if systemctl --user cat "$unit" >/dev/null 2>&1; then
        systemctl --user stop "$unit" 2>/dev/null || true
        if systemctl --user is-active --quiet "$unit" 2>/dev/null; then
          gal "$(m id "Layanan user masih aktif: $unit" && m en "User service remains active: $unit")"
          result=1
        else
          ok "$(m id "Layanan user dihentikan: $unit" && m en "User service stopped: $unit")"
        fi
      fi
    done
  fi

  # Also clean up any manually launched SIFO processes tracked by this checkout.
  cmd_stop
  if [ "$result" -eq 0 ]; then
    ok "$(m id "Semua layanan systemd SIFO dan pendamping berhasil dihentikan." && m en "All SIFO and companion systemd services have been stopped.")"
  else
    gal "$(m id "Sebagian layanan perlu diperiksa; lihat status systemd." && m en "Some services need inspection; check systemd status.")"
  fi
  return "$result"
}


# ------------------------------------------------------------
#  STATUS
# ------------------------------------------------------------
baris_status() {
  local nama="$1" port="$2"
  if unit_aktif "$nama" || port_aktif "$port"; then
    printf '  %s●%-8s%s %s http://127.0.0.1:%s\n' "$HIJAU" "$NOL" "$(printf '%-8s' "$nama")" \
      "$(m id "JALAN" && m en "RUNNING")" "$port"
  else
    printf '  %s○%-8s%s %s\n' "$MERAH" "$NOL" "$(printf '%-8s' "$nama")" "$(m id "MATI" && m en "STOPPED")"
  fi
}
cmd_status() {
  banner
  m id "Status layanan SIFO / SIFO service status:"
  m en "SIFO service status:"
  baris_status ollama "$PORT_OLLAMA"
  baris_status litellm "$PORT_LITELLM"
  baris_status web "$PORT_WEB"
  echo
  m id "Perintah / Commands: start | stop | stop-all | restart | status | foreground | open"
  m en "Commands: start | stop | stop-all | restart | status | foreground | open"
}

# ------------------------------------------------------------
#  FOREGROUND — web tutup => semua mati / web closed => all stop
# ------------------------------------------------------------
cmd_foreground() {
  banner
  m id "Mode FOREGROUND: begitu web ditutup (Ctrl+C), SEMUA layanan ikut mati."
  m en "FOREGROUND mode: as soon as the web app is closed (Ctrl+C), ALL services stop."
  mulai_ollama
  mulai_litellm
  echo
  info "$(m id "Menjalankan web di depan... Ctrl+C = matikan semuanya." && m en "Running web in foreground... Ctrl+C stops everything.")"
  trap 'hentikan_unit sifo-litellm.service "litellm" "litellm"; [ -f "$RUN/ollama.kita" ] && hentikan_unit ollama.service ollama ollama; rm -f "$RUN"/*.kita "$RUN"/*.pid 2>/dev/null; ok "$(m id "Semua layanan dimatikan. / All services stopped.")"' EXIT INT TERM
  SIFO_ALLOW_SHUTDOWN=1 "$DIR/venv/bin/python" "$DIR/manage.py" runserver "127.0.0.1:$PORT_WEB" --noreload
}

cmd_open() {
  cmd_start
  if command -v xdg-open >/dev/null 2>&1; then
    xdg-open "http://127.0.0.1:$PORT_WEB" >/dev/null 2>&1 || true
  fi
}

case "${1:-status}" in
  start)      cmd_start ;;
  stop)       cmd_stop ;;
  stop-all)   cmd_stop_all ;;
  stop-deps)  cmd_stop_deps ;;
  restart)    cmd_stop; sleep 1; cmd_start ;;
  status)     cmd_status ;;
  foreground) cmd_foreground ;;
  open)       cmd_open ;;
  *)
    banner
    m id "Pemakaian: bash sifo-ctl.sh {start|stop|stop-all|restart|status|foreground|open}"
    m en "Usage: bash sifo-ctl.sh {start|stop|stop-all|restart|status|foreground|open}"
    exit 2
    ;;
esac
