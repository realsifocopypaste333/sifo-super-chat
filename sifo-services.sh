#!/usr/bin/env bash
# SIFO Super Chat (proyek: ai_otak_lokal) - sifo-services.sh
# Lisensi skrip & komentar / License for script & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# ============================================================
#  Pengelola layanan SIFO / SIFO services manager
#    ./sifo-services.sh start   -> nyalakan web + litellm + ollama
#    ./sifo-services.sh stop    -> matikan litellm + ollama (web dibiarkan jalan)
#    ./sifo-services.sh stop-all-> matikan web + litellm + ollama
#    ./sifo-services.sh status  -> status semua layanan
#
#  Dipakai juga otomatis oleh systemd (ExecStopPost) dan oleh
#  web saat ditutup (SIFO_STOP_SERVICES_ON_EXIT=1): ketika web
#  dimatikan, LiteLLM dan Ollama ikut dimatikan.
#
#  Service manager / also used automatically by systemd
#  (ExecStopPost) and by the web app on exit
#  (SIFO_STOP_SERVICES_ON_EXIT=1): shutting the web app down
#  also stops LiteLLM and Ollama.
# ============================================================
set -uo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WEB_UNIT="sifo-super-chat.service"
LITELLM_UNIT="sifo-litellm.service"
OLLAMA_UNIT="ollama.service"

log()  { echo -e "\033[1;36m[SIFO]\033[0m $*"; }
warn() { echo -e "\033[1;33m[SIFO]\033[0m $*"; }

SUDO=""
if [ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null 2>&1; then
  SUDO="sudo -n"
fi

sysctl_ok() { command -v systemctl >/dev/null 2>&1 && [ -d /run/systemd/system ]; }

stop_unit() {
  local unit="$1"
  if sysctl_ok && systemctl list-unit-files "$unit" >/dev/null 2>&1; then
    if $SUDO systemctl stop "$unit" >/dev/null 2>&1; then
      log "  berhenti / stopped: $unit"
      return 0
    fi
  fi
  return 1
}

stop_proc() {
  local pattern="$1"
  if pkill -f "$pattern" >/dev/null 2>&1; then
    log "  berhenti / stopped (pkill): $pattern"
  fi
}

start_unit() {
  local unit="$1"
  if sysctl_ok && systemctl list-unit-files "$unit" >/dev/null 2>&1; then
    $SUDO systemctl start "$unit" >/dev/null 2>&1 && { log "  jalan / running: $unit"; return 0; }
  fi
  return 1
}

do_stop() {
  log "Menghentikan layanan SIFO / Stopping SIFO services..."
  stop_unit "$LITELLM_UNIT"   || stop_proc "[l]itellm"
  stop_unit "$OLLAMA_UNIT"    || stop_proc "[o]llama serve"
}

do_stop_all() {
  do_stop
  stop_unit "$WEB_UNIT" || stop_proc "[m]anage.py runserver.*7779"
}

do_start() {
  log "Menjalankan layanan SIFO / Starting SIFO services..."
  start_unit "$OLLAMA_UNIT"    || warn "  Ollama tidak jalan via systemd (coba manual: ollama serve)"
  start_unit "$LITELLM_UNIT"   || warn "  LiteLLM tidak jalan via systemd (opsional)"
  start_unit "$WEB_UNIT"       || warn "  Web tidak jalan via systemd (coba: $DIR/manage.py runserver)"
  log "Web UI: http://127.0.0.1:${PORT_WEB:-7779}"
}

do_status() {
  for u in "$WEB_UNIT" "$LITELLM_UNIT" "$OLLAMA_UNIT"; do
    if sysctl_ok && systemctl list-unit-files "$u" >/dev/null 2>&1; then
      st="$(systemctl is-active "$u" 2>/dev/null || echo unknown)"
      case "$st" in
        active)  log "  $u : aktif / active" ;;
        *)       warn "  $u : $st" ;;
      esac
    else
      warn "  $u : tidak terpasang / not installed"
    fi
  done
}

case "${1:-}" in
  start)    do_start ;;
  stop)     do_stop ;;
  stop-all) do_stop_all ;;
  status)   do_status ;;
  *)
    echo "Pemakaian / Usage: $0 {start|stop|stop-all|status}"
    exit 1
    ;;
esac
