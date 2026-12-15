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
#  - "stop" and "stop-all" share one verified shutdown path for recognized
#    SIFO/companion units in both system and user scopes, including Hermes
#    and OpenCode Web. Units outside the fixed allowlist are never touched.
#  - mode "foreground": web berjalan di depan; begitu web
#    ditutup (Ctrl+C / tab / shutdown), SEMUA layanan ikut mati.
#    "foreground" mode: web runs in front; the moment the web
#    app is closed, ALL services stop with it.
#
#  Pemakaian / Usage:
#    bash sifo-ctl.sh {start|start-all|stop|stop-all|stop-deps|restart|restart-all|status|foreground|open|--help}
# ============================================================
set -u

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"
SUDO=""
if [ "$(id -u)" -ne 0 ]; then
  command -v sudo >/dev/null 2>&1 || { echo "sudo diperlukan untuk mengelola layanan systemd sistem." >&2; exit 77; }
  SUDO="sudo"
fi
systemctl_root() {
  if [ "$(id -u)" -eq 0 ]; then systemctl "$@"; else sudo systemctl "$@"; fi
}
# Load private settings as data. Never execute .env as shell code.
if [ -f "$DIR/sifo-env.sh" ]; then
  # shellcheck disable=SC1091
  . "$DIR/sifo-env.sh"
  sifo_load_env "$DIR/.env"
elif [ -f "$DIR/.env" ]; then
  echo "[WARN] Safe .env loader is missing; private settings were not evaluated." >&2
fi
PORT_WEB="${PORT_WEB:-7779}"
PORT_LITELLM="${PORT_LITELLM:-4000}"
PORT_OLLAMA="${PORT_OLLAMA:-11434}"
B="${SIFO_LANG:-id}"
PROFILE_USER="${SUDO_USER:-$(id -un)}"
PROFILE_HOME="$(getent passwd "$PROFILE_USER" | cut -d: -f6)"
PROFILE_HOME="${PROFILE_HOME:-$HOME}"
SIFO_STANDALONE=0
if [[ -r "$PROFILE_HOME/.config/sifo/install-profile" ]] && grep -qx standalone "$PROFILE_HOME/.config/sifo/install-profile"; then SIFO_STANDALONE=1; fi
RUN="$DIR/run"
mkdir -p "$RUN"

if [ -t 1 ]; then
  CYAN=$'\033[1;36m'; BLUE=$'\033[1;34m'; VIOLET=$'\033[1;35m'
  HIJAU=$'\033[1;32m'; MERAH=$'\033[1;31m'; KUNING=$'\033[1;33m'
  MUDA=$'\033[2m'; TEBAL=$'\033[1m'; NOL=$'\033[0m'
else
  CYAN=""; BLUE=""; VIOLET=""; HIJAU=""; MERAH=""; KUNING=""; MUDA=""; TEBAL=""; NOL=""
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
# Recognize vendor units in /lib and /usr/lib as well as /etc overrides.
unit_ada()     { systemctl_root cat "$1" >/dev/null 2>&1; }
tunggu_port()  { local p="$1" n=0; while [ $n -lt 100 ]; do port_aktif "$p" && return 0; sleep 0.2; n=$((n+1)); done; return 1; }

# The installed product UI is the React + PlayCanvas shell served by Node.
# Never treat the legacy Django runserver response as a successful SIFO launch.
frontend_node_ready() {
  command -v curl >/dev/null 2>&1 || return 1
  local response
  response="$(curl -fsS --max-time 3 "http://127.0.0.1:$PORT_WEB/healthz" 2>/dev/null || true)"
  [[ "$response" == *'"frontend":"node-react-playcanvas"'* && "$response" == *'"ok":true'* ]]
}
tunggu_frontend_node() {
  local n=0
  while [ "$n" -lt 60 ]; do
    frontend_node_ready && return 0
    sleep 0.5
    n=$((n+1))
  done
  return 1
}
run_ecosystem() {
  if [ -f "$DIR/sifo-ecosystem.sh" ]; then
    bash "$DIR/sifo-ecosystem.sh" "$1"
  elif command -v sifo-ecosystem >/dev/null 2>&1; then
    sifo-ecosystem "$1"
  else
    gal "$(m id "Manager layanan pendamping tidak ditemukan; hanya layanan inti yang diproses." && m en "Companion service manager not found; only core services were handled.")"
    return 1
  fi
}
 
companion_selected() {
  local wanted="$1" profile="$HOME/.config/sifo/start-components"
  [[ -r "$profile" ]] || return 1
  grep -qx 'all' "$profile" && return 0
  grep -qxF "$wanted" "$profile"
}


banner() {
  printf '%s' "$CYAN"
  printf '  ╭──────────────────────────────────────────────────────────────╮\n'
  printf '  │  %s✦%s  %sSIFO%s %sSUPER CHAT%s                                      │\n' "$VIOLET" "$NOL" "$CYAN" "$NOL" "$BLUE" "$NOL"
  printf '  │      %sLOCAL AI WORKSPACE  •  UNIFIED SERVICE CONTROL%s         │\n' "$MUDA" "$NOL"
  printf '  ╰──────────────────────────────────────────────────────────────╯\n'
  printf '%s     Ollama :%s   LiteLLM :%s   Web :%s%s\n\n' "$MUDA" "$PORT_OLLAMA" "$PORT_LITELLM" "$PORT_WEB" "$NOL"
}

banner_action() {
  local action="$1" color="$2"
  banner
  printf '%s  ╭──────────────────────────────────────────────────────────────╮\n' "$color"
  printf '  │%s                    %s                    %s│\n' "$NOL" "$action" "$color"
  printf '  ╰──────────────────────────────────────────────────────────────╯%s\n\n' "$NOL"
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
    if systemctl_root start ollama.service 2>/dev/null; then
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
  if [ -x "$DIR/venv/bin/litellm" ] && [ -f "$DIR/deploy/litellm_config.yaml" ]; then
    mulai_spin "$(m id "memulai litellm proxy..." && m en "starting litellm proxy...")"
    nohup "$DIR/venv/bin/litellm" --config "$DIR/deploy/litellm_config.yaml" \
      --host 0.0.0.0 --port "$PORT_LITELLM" >"$RUN/litellm.log" 2>&1 &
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
  local refresh="${1:-0}"

  # A normal start is idempotent. Explicit start-all passes refresh=1 so an
  # already healthy Node/Gunicorn process is restarted and loads newly pulled code.
  if frontend_node_ready && [[ "$refresh" != "1" ]]; then
    ok "$(m id "web: React + PlayCanvas aktif di http://127.0.0.1:$PORT_WEB" && m en "web: React + PlayCanvas is active at http://127.0.0.1:$PORT_WEB")"
    return 0
  fi

  # Prefer the systemd-owned Node + Gunicorn process. Restart only this SIFO
  # unit when refresh was explicitly requested; do not restart Ollama, LiteLLM,
  # or unrelated services directly from this function.
  if unit_ada sifo-super-chat.service; then
    local action="start"
    if [[ "$refresh" == "1" ]] && unit_aktif sifo-super-chat.service; then
      action="restart"
      mulai_spin "$(m id "memuat ulang SIFO Node + Gunicorn melalui systemd..." && m en "restarting SIFO Node + Gunicorn through systemd...")"
    else
      mulai_spin "$(m id "memulai UI Node React + PlayCanvas melalui systemd..." && m en "starting the Node React + PlayCanvas UI through systemd...")"
    fi
    if ! systemctl_root "$action" sifo-super-chat.service 2>/dev/null; then
      henti_spin
      gal "$(m id "Gagal $action sifo-super-chat.service. Periksa: sudo journalctl -u sifo-super-chat.service -b -n 100" && m en "Could not $action sifo-super-chat.service. Inspect: sudo journalctl -u sifo-super-chat.service -b -n 100")"
      return 1
    fi
    if tunggu_frontend_node; then
      henti_spin
      ok "$(m id "UI terbaru Node React + PlayCanvas aktif setelah $action di http://127.0.0.1:$PORT_WEB" && m en "Latest Node React + PlayCanvas UI is healthy after $action at http://127.0.0.1:$PORT_WEB")"
      return 0
    fi
    henti_spin
    gal "$(m id "Service berjalan tetapi health check UI React gagal. Periksa: sudo journalctl -u sifo-super-chat.service -b -n 100" && m en "The service started but the React UI health check failed. Inspect: sudo journalctl -u sifo-super-chat.service -b -n 100")"
    return 1
  fi

  # Development/checkouts without a system unit use the same production Node
  # server. On explicit refresh, stop only a process previously tracked by this
  # checkout; refuse to kill an untracked or unrelated listener.
  if frontend_node_ready && [[ "$refresh" == "1" ]]; then
    if ! stop_tracked_process web "SIFO Web"; then
      gal "$(m id "Proses web manual tidak dapat diverifikasi; tidak akan dihentikan." && m en "The manual web process could not be verified; it will not be stopped.")"
      return 1
    fi
  fi

  # An unrelated/legacy server on the same port must never be mistaken for
  # the new UI and must never be killed by this launcher.
  if port_aktif "$PORT_WEB"; then
    gal "$(m id "Port $PORT_WEB sudah dipakai server lain atau proses yang tidak dikelola SIFO. Tidak akan menimpa proses tersebut. Periksa: sudo ss -ltnp | grep :$PORT_WEB" && m en "Port $PORT_WEB is used by another server or an untracked process. It will not be overwritten. Check: sudo ss -ltnp | grep :$PORT_WEB")"
    return 1
  fi

  # Development/checkouts without a system unit still use the production
  # Node server and generated Vite assets. Never fall back to manage.py runserver.
  if ! command -v node >/dev/null 2>&1 || \
     [ ! -s "$DIR/frontend/server.mjs" ] || \
     [ ! -s "$DIR/brain_app/static/brain_app/frontend/app.js" ] || \
     [ ! -s "$DIR/brain_app/static/brain_app/frontend/index.html" ] || \
     [ ! -x "$DIR/venv/bin/gunicorn" ]; then
    gal "$(m id "Build UI Node atau Gunicorn tidak lengkap. Jalankan sudo bash install.sh untuk membangun UI terbaru." && m en "Node UI build or Gunicorn is incomplete. Run sudo bash install.sh to build the latest UI.")"
    return 1
  fi
  mulai_spin "$(m id "memulai frontend Node React + PlayCanvas..." && m en "starting the Node React + PlayCanvas frontend...")"
  WEB_BIND_HOST=0.0.0.0 WEB_PORT="$PORT_WEB" \
    SIFO_DJANGO_BIND_HOST=0.0.0.0 SIFO_DJANGO_PORT="${SIFO_DJANGO_PORT:-7780}" NODE_ENV=production \
    nohup node "$DIR/frontend/server.mjs" >"$RUN/web.log" 2>&1 &
  echo $! > "$RUN/web.pid"
  touch "$RUN/web.kita"
  if tunggu_frontend_node; then
    henti_spin
    ok "$(m id "UI Node React + PlayCanvas aktif di http://127.0.0.1:$PORT_WEB (pid $(cat "$RUN/web.pid"))" && m en "Node React + PlayCanvas UI is active at http://127.0.0.1:$PORT_WEB (pid $(cat "$RUN/web.pid"))")"
    return 0
  fi
  henti_spin
  gal "$(m id "Frontend Node gagal start. Periksa run/web.log." && m en "Node frontend failed to start. Inspect run/web.log.")"
  return 1
}

cmd_start() {
  banner_action "✦  START ALL  ✦" "$HIJAU"
  info "$(m id "Menyalakan seluruh layanan SIFO, Hermes, OpenCode, dan dependensinya..." && m en "Starting all SIFO, Hermes, OpenCode, and dependency services...")"
  local result=0
  # Start the deterministic three-store memory worker before the chat stack.
  # The main systemd unit also Requires it on installations updated by the installer.
  if unit_ada sifo-git-orchestrator.service; then
    if ! systemctl_root start sifo-git-orchestrator.service 2>/dev/null; then
      gal "$(m id "Git/SQLite orchestrator gagal dimulai; periksa journal sifo-git-orchestrator.service." && m en "Git/SQLite orchestrator failed to start; inspect sifo-git-orchestrator.service journal.")"
      result=1
    fi
  else
    info "$(m id "Git/SQLite orchestrator belum dipasang; jalankan tools/enable-git-orchestrator.sh sekali." && m en "Git/SQLite orchestrator is not installed; run tools/enable-git-orchestrator.sh once.")"
  fi
  # Always start already-installed core AI runtimes (Ollama + LiteLLM).
  # The ecosystem manager itself respects the core profile and skips only
  # optional Hermes/OpenCode/Bridge companions when those are not selected.
  if [[ "$SIFO_STANDALONE" -eq 1 ]]; then
    info "$(m id "Profil SIFO mandiri: Ollama dan LiteLLM tetap dinyalakan; hanya Hermes/OpenCode/Bridge opsional yang dilewati." && m en "SIFO core profile: Ollama and LiteLLM are still started; only optional Hermes/OpenCode/Bridge companions are skipped.")"
  fi
  if ! run_ecosystem start; then
    gal "$(m id "Sebagian service gagal start; periksa status dan journal masing-masing." && m en "Some services failed to start; inspect their status and journals.")"
    result=1
  fi
  # start-all explicitly refreshes the primary SIFO process so Django/Gunicorn
  # reloads code pulled from Git. Plain "start" remains idempotent.
  local refresh_main="${1:-0}"
  if [[ "$refresh_main" == "1" ]]; then
    info "$(m id "Memuat ulang service utama SIFO agar kode terbaru dari Git aktif..." && m en "Refreshing the primary SIFO service so the latest Git code is loaded...")"
  fi
  if ! mulai_web "$refresh_main"; then result=1; fi
  if ! frontend_node_ready; then
    gal "$(m id "SIFO Web UI belum siap; periksa journal sifo-super-chat.service." && m en "SIFO Web UI is not ready; inspect the sifo-super-chat.service journal.")"
    result=1
  else
    info "$(m id "UI terbaru: http://127.0.0.1:$PORT_WEB" && m en "Latest UI: http://127.0.0.1:$PORT_WEB")"
  fi
  # Start All must also establish the official native Hermes browser session.
  # Opening http://127.0.0.1:8000 directly is not a sign-in link: the official
  # CLI creates a short-lived one-time URL and opens the authenticated session.
  # Do this only from a graphical user session; headless starts keep services up.
  if companion_selected gateway || companion_selected webui; then
    if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
      if run_ecosystem native-webui-open; then
        info "$(m id "Hermes Web UI resmi :8000 dibuka melalui sesi resmi satu-kali; jangan buka URL mentah." && m en "Official Hermes Web UI :8000 opened through its one-time session; do not open the raw URL.")"
      else
        gal "$(m id "Hermes Gateway tetap berjalan, tetapi sesi browser resmi gagal dibuat. Jalankan: sifo-ecosystem native-webui-open" && m en "Hermes Gateway remains running, but the official browser session could not be created. Run: sifo-ecosystem native-webui-open")"
      fi
    else
      info "$(m id "Hermes Web UI :8000 aktif; untuk autentikasi browser jalankan sifo-ecosystem native-webui-open dari desktop." && m en "Hermes Web UI :8000 is active; run sifo-ecosystem native-webui-open from the desktop to establish browser authentication.")"
    fi
  fi
  ok "$(m id "START ALL selesai diproses." && m en "START ALL has finished processing.")"
  info "$(m id "Untuk mematikan semuanya: bash sifo-ctl.sh stop-all" && m en "To stop everything: bash sifo-ctl.sh stop-all")"
  info "$(m id "Shortcut STOP ALL: stop-sifo-super-chat" && m en "STOP ALL shortcut: super-sifo-chat-stop")"
  return "$result"
}
# ------------------------------------------------------------
#  STOP — hanya yang diluncurkan SIFO / only SIFO-launched ones
# ------------------------------------------------------------
unit_active_state() {
  systemctl_root show "$1" -p ActiveState --value 2>/dev/null || printf '%s' "unknown"
}

unit_state_stopped() {
  case "$1" in
    inactive|failed|not-found) return 0 ;;
    *) return 1 ;;
  esac
}

hentikan_unit() {
  local unit="$1" nama="$2" key="${3:-}" state="" n=0 result=0
  if unit_ada "$unit"; then
    state="$(unit_active_state "$unit")"
    if ! unit_state_stopped "$state"; then
      mulai_spin "$(m id "menghentikan $nama (systemd)..." && m en "stopping $nama (systemd)...")"
      if ! systemctl_root stop "$unit"; then
        gal "$(m id "Permintaan stop $unit gagal; memeriksa status aktual..." && m en "Stop request for $unit failed; checking actual state...")"
        result=1
      fi
      while [[ "$n" -lt 30 ]]; do
        state="$(unit_active_state "$unit")"
        unit_state_stopped "$state" && break
        sleep 0.2
        n=$((n+1))
      done
      if ! unit_state_stopped "$state"; then
        gal "$(m id "$nama masih aktif (ActiveState=$state); mengirim SIGKILL hanya ke unit $unit..." && m en "$nama is still active (ActiveState=$state); sending SIGKILL only to unit $unit...")"
        systemctl_root kill --kill-who=all --signal=SIGKILL "$unit" 2>/dev/null || true
        systemctl_root stop "$unit" 2>/dev/null || true
        n=0
        while [[ "$n" -lt 10 ]]; do
          state="$(unit_active_state "$unit")"
          unit_state_stopped "$state" && break
          sleep 0.2
          n=$((n+1))
        done
      fi
      henti_spin
      if unit_state_stopped "$state"; then
        ok "$(m id "$nama: berhenti (ActiveState=$state)" && m en "$nama: stopped (ActiveState=$state)")"
      else
        gal "$(m id "$nama masih berjalan (ActiveState=$state)." && m en "$nama is still running (ActiveState=$state).")"
        result=1
      fi
    else
      ok "$(m id "$nama: sudah tidak aktif (ActiveState=$state)" && m en "$nama: already inactive (ActiveState=$state)")"
    fi
  else
    ok "$(m id "$nama: unit systemd tidak terpasang" && m en "$nama: systemd unit is not installed")"
  fi

  # A manually launched process is separate from a systemd unit. Stop it only
  # when this checkout's own PID + ownership marker and command line agree.
  if [[ -n "$key" && -f "$RUN/$key.kita" && -f "$RUN/$key.pid" ]]; then
    stop_tracked_process "$key" "$nama" || result=1
  fi
  return "$result"
}

stop_tracked_process() {
  local key="$1" label="$2" pid_file="$RUN/$1.pid" flag_file="$RUN/$1.kita"
  local pid command_line="" state="" n=0
  if [[ ! -f "$pid_file" || ! -f "$flag_file" ]]; then
    ok "$(m id "$label: tidak ada PID manual terkelola" && m en "$label: no tracked manual PID")"
    return 0
  fi
  pid="$(cat "$pid_file" 2>/dev/null || true)"
  if [[ ! "$pid" =~ ^[0-9]+$ ]] || ! kill -0 "$pid" 2>/dev/null; then
    ok "$(m id "$label: PID sudah tidak berjalan" && m en "$label: PID is no longer running")"
    rm -f "$pid_file" "$flag_file"
    return 0
  fi
  command_line="$(ps -p "$pid" -o args= 2>/dev/null || true)"
  case "$key" in
    web) [[ "$command_line" == *"$DIR/frontend/server.mjs"* ]] ;;
    litellm) [[ "$command_line" == *"$DIR/venv/bin/litellm"* || "$command_line" == *"$DIR/deploy/litellm_config.yaml"* ]] ;;
    ollama) [[ "$command_line" == *"ollama serve"* ]] ;;
    *) return 64 ;;
  esac || {
    gal "$(m id "$label: PID tidak cocok dengan command SIFO; proses tidak disentuh." && m en "$label: PID does not match the SIFO command; process left untouched.")"
    rm -f "$pid_file" "$flag_file"
    return 1
  }

  kill "$pid" 2>/dev/null || true
  while kill -0 "$pid" 2>/dev/null && [[ "$n" -lt 30 ]]; do
    state="$(ps -p "$pid" -o stat= 2>/dev/null | tr -d ' ' || true)"
    [[ "$state" == Z* ]] && break
    sleep 0.2
    n=$((n+1))
  done
  if kill -0 "$pid" 2>/dev/null; then
    state="$(ps -p "$pid" -o stat= 2>/dev/null | tr -d ' ' || true)"
    if [[ "$state" != Z* ]]; then
      command_line="$(ps -p "$pid" -o args= 2>/dev/null || true)"
      case "$key" in
        web) [[ "$command_line" == *"$DIR/frontend/server.mjs"* ]] && kill -9 "$pid" 2>/dev/null || true ;;
        litellm) [[ "$command_line" == *"$DIR/venv/bin/litellm"* || "$command_line" == *"$DIR/deploy/litellm_config.yaml"* ]] && kill -9 "$pid" 2>/dev/null || true ;;
        ollama) [[ "$command_line" == *"ollama serve"* ]] && kill -9 "$pid" 2>/dev/null || true ;;
      esac
      sleep 0.2
    fi
  fi

  if kill -0 "$pid" 2>/dev/null && [[ "$(ps -p "$pid" -o stat= 2>/dev/null | tr -d ' ' || true)" != Z* ]]; then
    gal "$(m id "$label: proses PID $pid masih hidup setelah SIGKILL." && m en "$label: PID $pid is still alive after SIGKILL.")"
    return 1
  fi
  rm -f "$pid_file" "$flag_file"
  ok "$(m id "$label: proses manual terkelola dihentikan dan diverifikasi (PID $pid)." && m en "$label: tracked manual process stopped and verified (PID $pid).")"
}

cmd_stop_core() {
  banner
  local result=0
  if [[ "${SIFO_SYSTEMD_ALREADY_STOPPED:-0}" == "1" ]]; then
    info "$(m id "Unit systemd SIFO sudah diverifikasi berhenti; memeriksa PID manual yang tercatat..." && m en "SIFO systemd units were verified stopped; checking tracked manual PIDs...")"
    stop_tracked_process web "SIFO Web" || result=1
    if [[ "$SIFO_STANDALONE" -ne 1 ]]; then
      stop_tracked_process litellm "LiteLLM" || result=1
      stop_tracked_process ollama "Ollama" || result=1
    fi
  else
    info "$(m id "Menghentikan dan memverifikasi layanan inti SIFO, termasuk Ollama..." && m en "Stopping and verifying the SIFO core services, including Ollama...")"
    hentikan_unit sifo-super-chat.service "SIFO Web" "web" || result=1
    hentikan_unit sifo-git-orchestrator.service "Git/SQLite orchestrator" "orchestrator" || result=1
    if [[ "$SIFO_STANDALONE" -ne 1 ]]; then
      hentikan_unit sifo-litellm.service "SIFO LiteLLM" "litellm" || result=1
      hentikan_unit ollama.service "Ollama" "ollama" || result=1
    fi
  fi
  echo
  if [[ "$result" -eq 0 ]]; then
    ok "$(m id "Semua layanan inti SIFO dan PID manual terkelola sudah berhenti." && m en "All SIFO core services and tracked manual PIDs are stopped.")"
  else
    gal "$(m id "Sebagian layanan inti belum terverifikasi berhenti." && m en "Some core services could not be verified stopped.")"
  fi
  return "$result"
}

cmd_stop_deps() {
  if [[ "$SIFO_STANDALONE" -eq 1 ]]; then
    info "$(m id "Profil mandiri: tidak ada dependensi LiteLLM untuk dihentikan." && m en "Standalone profile: no LiteLLM dependency to stop.")"
    return 0
  fi
  hentikan_unit sifo-litellm.service "litellm" "litellm" >/dev/null 2>&1 || true
  return 0
}

port_listening() {
  local port="$1"
  if command -v ss >/dev/null 2>&1; then
    ss -H -ltn "sport = :$port" 2>/dev/null | grep -q .
  else
    port_aktif "$port"
  fi
}

verify_sifo_ports_stopped() {
  local port result=0
  local ports
  if [[ "$SIFO_STANDALONE" -eq 1 ]]; then
    ports=("$PORT_WEB" "${SIFO_DJANGO_PORT:-7780}")
  else
    ports=(
      "$PORT_WEB"
      "${SIFO_DJANGO_PORT:-7780}"
      "$PORT_LITELLM"
      "$PORT_OLLAMA"
      "8000"
      "${SIFO_MODIFIED_WEBUI_PORT:-8787}"
      "${SIFO_LAN_BRIDGE_PORT:-8888}"
      "${SIFO_OPENCODE_PORT:-49374}"
    )
  fi
  local checked=" "
  for port in "${ports[@]}"; do
    [[ "$port" =~ ^[0-9]{1,5}$ ]] || continue
    [[ " $checked " == *" $port "* ]] && continue
    checked+="$port "
    if port_listening "$port"; then
      gal "$(m id "Port $port masih LISTEN setelah STOP ALL. Listener tidak dibunuh otomatis; periksa: sudo ss -ltnp 'sport = :$port'" && m en "Port $port is still LISTEN after STOP ALL. The listener was not killed automatically; inspect: sudo ss -ltnp 'sport = :$port'")"
      result=1
    else
      ok "$(m id "Port layanan $port sudah tertutup." && m en "Service port $port is closed.")"
    fi
  done
  return "$result"
}

cmd_stop_all() {
  banner_action "✦  STOP ALL  ✦" "$MERAH"
  info "$(m id "Menghentikan dan memverifikasi seluruh layanan SIFO, Hermes, OpenCode, dan pendamping yang dikenali..." && m en "Stopping and verifying all recognized SIFO, Hermes, OpenCode, and companion services...")"
  if [[ "$SIFO_STANDALONE" -eq 1 ]]; then
    info "$(m id "Profil mandiri: hanya SIFO dan Git/SQLite internal yang dihentikan." && m en "Standalone profile: stopping only SIFO and its internal Git/SQLite service.")"
    local standalone_result=0
    cmd_stop_core || standalone_result=1
    verify_sifo_ports_stopped || standalone_result=1
    return "$standalone_result"
  fi
  local helper="/usr/local/sbin/sifo-system-stop"
  local result=0 systemd_stopped=0

  # When invoked directly as root, there is no trustworthy desktop-account
  # identity unless sudo supplied SUDO_USER. Never report user-scope success
  # when the target account cannot be determined.
  if [[ "$(id -u)" -eq 0 && -z "${SUDO_USER:-}" ]]; then
    gal "$(m id "SUDO_USER tidak tersedia; layanan user-systemd desktop tidak dapat diidentifikasi. Shutdown sistem tetap diproses, tetapi status total tidak dapat dinyatakan lengkap." && m en "SUDO_USER is unavailable; the desktop user's systemd services cannot be identified. System services will still be stopped, but total shutdown cannot be reported as complete.")"
    result=1
  fi

  # The root helper is intentionally installed as a root-owned copy. Use it
  # only when it matches this checkout; after a Git pull, an older installed
  # helper must not silently bypass the newer, safer stop logic. The direct
  # fallback below uses the same fixed allowlist via systemctl_root/sudo.
  if [[ -x "$helper" ]] && cmp -s "$helper" "$DIR/sifo-system-stop.sh"; then
    if [[ "$(id -u)" -eq 0 ]]; then
      if "$helper"; then systemd_stopped=1; else
        info "$(m id "Helper menjalankan sebagian shutdown; melanjutkan jalur stop dan verifikasi langsung." && m en "The helper completed a partial shutdown; continuing with direct stop and verification.")"
      fi
    elif command -v sudo >/dev/null 2>&1; then
      if sudo -n "$helper"; then systemd_stopped=1; else
        info "$(m id "Helper root tidak dapat menyelesaikan seluruh scope; melanjutkan dengan sudo/systemd dan manager user." && m en "The root helper could not complete every scope; continuing through sudo/systemd and the user manager.")"
      fi
    else
      gal "$(m id "sudo tidak tersedia; unit systemd sistem tidak dapat dihentikan." && m en "sudo is unavailable; system systemd units cannot be stopped.")"
      result=1
    fi
  else
    if [[ -x "$helper" ]]; then
      info "$(m id "Helper root terpasang tetapi versinya berbeda dari repo; memakai fallback terverifikasi agar tidak memakai kode lama." && m en "The installed root helper differs from the repository; using the verified fallback rather than stale code.")"
    else
      info "$(m id "Helper root tidak tersedia; memakai fallback systemd dengan allowlist tetap." && m en "Root helper is unavailable; using the fixed-allowlist systemd fallback.")"
    fi
  fi

  if [[ "$systemd_stopped" -eq 1 ]]; then
    # Root helper has already stopped and verified allowlisted systemd units.
    SIFO_SYSTEMD_ALREADY_STOPPED=1 bash "$DIR/sifo-ecosystem.sh" stop || {
      gal "$(m id "Sebagian proses pendamping non-systemd gagal dihentikan." && m en "Some non-systemd companion processes failed to stop.")"
      result=1
    }
    SIFO_SYSTEMD_ALREADY_STOPPED=1 cmd_stop_core || result=1
  else
    # Fallback order: stop SIFO's web/core dependencies first, then companion
    # user/system units and manager-tracked CLI processes. No broad pkill/port kill.
    cmd_stop_core || result=1
    bash "$DIR/sifo-ecosystem.sh" stop || {
      gal "$(m id "Sebagian layanan pendamping gagal dihentikan atau tidak dapat diverifikasi." && m en "Some companion services failed to stop or could not be verified.")"
      result=1
    }
  fi

  # Detect orphan/manual listeners after unit and PID cleanup. This is a
  # verification-only pass: never kill an unknown process just because it
  # owns one of SIFO's conventional ports.
  verify_sifo_ports_stopped || result=1

  if [[ "$result" -eq 0 ]]; then
    ok "$(m id "STOP ALL BERHASIL: seluruh unit SIFO yang dikenali dan proses manual terkelola sudah diverifikasi berhenti." && m en "STOP ALL SUCCESS: all recognized SIFO units and tracked manual processes are verified stopped.")"
  else
    gal "$(m id "STOP ALL BELUM TERVERIFIKASI LENGKAP. Periksa peringatan dan status systemd di atas." && m en "STOP ALL IS NOT FULLY VERIFIED. Check the warnings and systemd states above.")"
  fi
  return "$result"
}


# Both public stop commands use the same complete system/user systemd shutdown.
cmd_stop() {
  cmd_stop_all
}

# ------------------------------------------------------------
#  RESTART ALL — one operation: verified stop, then managed startup
# ------------------------------------------------------------
cmd_restart_all() {
  banner_action "✦  RESTART ALL  ✦" "$VIOLET"
  info "$(m id "Menghentikan seluruh layanan, lalu menyalakan kembali semuanya..." && m en "Stopping all services, then starting the complete stack...")"

  # Stop All uses the installer's fixed system/user allowlist and also cleans
  # tracked non-systemd processes. Never start again after an incomplete stop.
  if ! cmd_stop_all; then
    gal "$(m id "Restart dibatalkan karena penghentian semua layanan belum berhasil diverifikasi." && m en "Restart aborted because the complete service shutdown could not be verified.")"
    return 1
  fi

  sleep 1
  if ! cmd_start; then
    gal "$(m id "Startup layanan inti gagal." && m en "Core service startup failed.")"
    return 1
  fi

  if ! frontend_node_ready; then
    gal "$(m id "Restart selesai tetapi SIFO React + PlayCanvas belum sehat. Periksa journal sifo-super-chat.service." && m en "Restart finished but SIFO React + PlayCanvas is not healthy. Inspect the sifo-super-chat.service journal.")"
    return 1
  fi

  ok "$(m id "RESTART ALL berhasil: layanan SIFO dan pendamping sudah diproses; health check UI lulus." && m en "RESTART ALL succeeded: SIFO and companion services were processed; the UI health check passed.")"
  info "$(m id "Semua companion yang terpasang ikut dikelola; SIFO Next tetap merupakan layanan rebuild terpisah." && m en "All installed companions are managed together; SIFO Next remains a separate rebuild service.")"
  return 0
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
  if [[ "$SIFO_STANDALONE" -eq 1 ]]; then
    m id "Status layanan profil mandiri SIFO:"
    m en "SIFO standalone service status:"
    baris_status sifo-git-orchestrator.service 0
    baris_status sifo-super-chat.service "$PORT_WEB"
    return 0
  fi
  m id "Status lengkap seluruh layanan SIFO dan komponen pendamping:"
  m en "Complete status of all SIFO and companion services:"
  if ! run_ecosystem status; then
    gal "$(m id "Manager ekosistem tidak tersedia; menampilkan status layanan inti." && m en "Ecosystem manager unavailable; showing core service status.")"
    baris_status ollama "$PORT_OLLAMA"
    baris_status litellm "$PORT_LITELLM"
    baris_status web "$PORT_WEB"
  fi
  echo
  m id "PERINTAH UTAMA: START ALL | STOP ALL | RESTART ALL"
  m en "MAIN COMMANDS: START ALL | STOP ALL | RESTART ALL"
  m id "Alias: start | stop | stop-all | restart-all | restart | status | foreground | open"
  m en "Aliases: start | stop | stop-all | restart-all | restart | status | foreground | open"
}
# ------------------------------------------------------------
#  FOREGROUND — web tutup => semua mati / web closed => all stop
# ------------------------------------------------------------
cmd_foreground() {
  banner
  m id "Mode FOREGROUND: begitu web ditutup (Ctrl+C), SEMUA layanan ikut mati."
  m en "FOREGROUND mode: as soon as the web app is closed (Ctrl+C), ALL services stop."
  if [[ "$SIFO_STANDALONE" -eq 1 ]]; then
    info "$(m id "Profil mandiri: tidak menyalakan runtime AI eksternal." && m en "Standalone profile: no external AI runtime will be started.")"
    SIFO_ALLOW_SHUTDOWN=1 "$DIR/venv/bin/python3" "$DIR/manage.py" runserver "127.0.0.1:$PORT_WEB" --noreload
    return $?
  fi
  mulai_ollama
  mulai_litellm
  echo
  info "$(m id "Menjalankan web di depan... Ctrl+C = matikan semuanya." && m en "Running web in foreground... Ctrl+C stops everything.")"
  trap 'hentikan_unit sifo-litellm.service "litellm" "litellm"; [ -f "$RUN/ollama.kita" ] && hentikan_unit ollama.service ollama ollama; rm -f "$RUN/ollama.kita" "$RUN/ollama.pid" "$RUN/litellm.kita" "$RUN/litellm.pid" 2>/dev/null; ok "$(m id "Semua layanan dimatikan. / All services stopped.")"' EXIT INT TERM
  SIFO_ALLOW_SHUTDOWN=1 "$DIR/venv/bin/python" "$DIR/manage.py" runserver "127.0.0.1:$PORT_WEB" --noreload
}

cmd_open() {
  cmd_start
  if frontend_node_ready; then
    if command -v xdg-open >/dev/null 2>&1; then
      xdg-open "http://127.0.0.1:$PORT_WEB" >/dev/null 2>&1 || true
    fi
  else
    gal "$(m id "Browser tidak dibuka karena UI Node terbaru belum siap." && m en "The browser was not opened because the latest Node UI is not ready.")"
    return 1
  fi

  # Native Hermes browser session is established by cmd_start for Start All.
}

case "${1:-status}" in
  start)      cmd_start ;;
  start-all)  cmd_start 1 ;;
  stop)       cmd_stop ;;
  stop-all)   cmd_stop_all ;;
  stop-deps)  cmd_stop_deps ;;
  restart-all) cmd_restart_all ;;
  restart)    cmd_restart_all ;;
  status)     cmd_status ;;
  foreground) cmd_foreground ;;
  open)       cmd_open ;;
  -h|--help|help)
    banner
    m id "Pemakaian: bash sifo-ctl.sh {start|start-all|stop|stop-all|stop-deps|restart|restart-all|status|foreground|open}"
    m en "Usage: bash sifo-ctl.sh {start|start-all|stop|stop-all|stop-deps|restart|restart-all|status|foreground|open}"
    if [[ "$SIFO_STANDALONE" -eq 1 ]]; then
      m id "Profil mandiri aktif: perintah layanan hanya mengelola SIFO dan Git/SQLite Orchestrator internal."
      m en "Standalone profile is active: service commands manage only SIFO and its internal Git/SQLite Orchestrator."
    fi
    exit 0
    ;;
  *)
    banner
    m id "Argumen tidak dikenal. Jalankan: bash sifo-ctl.sh --help"
    m en "Unknown argument. Run: bash sifo-ctl.sh --help"
    exit 2
    ;;
esac
