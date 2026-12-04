#!/usr/bin/env bash
# SIFO Super Chat (proyek: ai_otak_lokal) - uninstaller.sh
# Lisensi skrip & komentar / License for script & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# ============================================================
#  UNINSTALLER SIFO SUPER CHAT — hanya menghapus aplikasi ini.
#  SIFO SUPER CHAT UNINSTALLER — removes ONLY this application.
#
#  Yang dihapus / What is removed:
#    - layanan systemd sifo-super-chat & sifo-litellm
#      (systemd services sifo-super-chat & sifo-litellm)
#    - virtualenv ./venv (berisi LiteLLM proxy milik SIFO)
#      (the ./venv with SIFO's bundled LiteLLM proxy)
#    - opsional: database, vaults, models, backup, .env
#      (optional: database, vaults, models, backup, .env)
#
#  Yang TIDAK dihapus / What is KEPT:
#    - Ollama (binary + model + service) tetap terpasang
#      (Ollama binary, models and service stay installed)
#    - LiteLLM yang terinstal di luar venv ini tidak disentuh
#      (LiteLLM installed outside this venv is untouched)
#  Jalankan / Run:  bash uninstaller.sh
# ============================================================
set -uo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WEB_UNIT="sifo-super-chat.service"
LITELLM_UNIT="sifo-litellm.service"
LOGF="$(mktemp /tmp/sifo-uninstall-log.XXXXXX)"
trap 'rm -f "$LOGF"' EXIT

# ------------------------------------------------------------
# PILIH BAHASA / LANGUAGE SELECTION
# ------------------------------------------------------------
BAHASA="${SIFO_LANG:-}"
if [ -z "$BAHASA" ]; then
  if [ -t 0 ]; then
    echo
    echo "  \033[1;35m🦉 SIFO Super Chat Uninstaller\033[0m"
    echo "  ───────────────────────────────────────────"
    echo "   [1] Bahasa Indonesia"
    echo "   [2] English"
    printf "  Pilih / Choose [1/2, default 1]: "
    read -r LANG_CHOICE
    case "$LANG_CHOICE" in 2) BAHASA="en";; *) BAHASA="id";; esac
  else
    BAHASA="id"
  fi
fi
export BAHASA

say() {
  if [ "$BAHASA" = "en" ]; then echo -e "$2"; else echo -e "$1"; fi
}
log()  { say "\033[1;36m[SIFO]\033[0m $*" "\033[1;36m[SIFO]\033[0m $*"; }
warn() { say "\033[1;33m[SIFO]\033[0m $*" "\033[1;33m[SIFO]\033[0m $*"; }
gagal(){ say "\033[1;31m[SIFO ERROR]\033[0m $*" "\033[1;31m[SIFO ERROR]\033[0m $*"; exit 1; }

# ------------------------------------------------------------
# ANIMASI PROGRESS / ANIMATED PROGRESS BAR
# ------------------------------------------------------------
STEP=0
STEPS=6
BARW=32

bar() {
  local p="$1" label="$2" filled i out
  filled=$(( p * BARW / 100 )); [ "$filled" -gt "$BARW" ] && filled=$BARW
  out=""
  for ((i=0; i<filled; i++)); do out+="█"; done
  for ((i=filled; i<BARW; i++)); do out+="░"; done
  printf "\r  \033[1;35m[%s]\033[0m \033[1m%3d%%\033[0m %s" "$out" "$p" "$label"
}

run_step() {
  local idl="$1" enl="$2"; shift 2
  local label="$idl"; [ "$BAHASA" = "en" ] && label="$enl"
  STEP=$((STEP+1))
  local pstart=$(( (STEP-1)*100/STEPS )) pend=$(( STEP*100/STEPS ))
  if [ "$BAHASA" = "en" ]; then printf "  \033[2m[%d/%d]\033[0m %s\n" "$STEP" "$STEPS" "$enl"
  else printf "  \033[2m[%d/%d]\033[0m %s\n" "$STEP" "$STEPS" "$idl"; fi
  ( "$@" ) >"$LOGF" 2>&1 &
  local pid=$! q=$pstart
  while kill -0 "$pid" 2>/dev/null; do
    q=$(( q+3 )); [ "$q" -ge "$pend" ] && q=$(( pend-1 ))
    bar "$q" "$label"; sleep 0.12
  done
  if wait "$pid"; then
    bar "$pend" "$label"; echo
  else
    echo
    gagal "$( [ "$BAHASA" = en ] && echo "Step failed: $enl" || echo "Langkah gagal: $idl" ) (log: $LOGF)"
  fi
}

SUDO=""
if [ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null 2>&1; then
  SUDO="sudo"
fi

sysctl_ok() { command -v systemctl >/dev/null 2>&1 && [ -d /run/systemd/system ]; }

# ------------------------------------------------------------
# KONFIRMASI / CONFIRMATION
# ------------------------------------------------------------
say "🦉 \033[1mSIFO SUPER CHAT — Uninstaller\033[0m" "🦉 \033[1mSIFO SUPER CHAT — Uninstaller\033[0m"
if [ "$BAHASA" = "en" ]; then
  echo "  This removes ONLY the SIFO app. Ollama & system LiteLLM stay."
  echo "  App directory: $DIR"
else
  echo "  Ini hanya menghapus aplikasi SIFO. Ollama & LiteLLM sistem dibiarkan."
  echo "  Direktori aplikasi: $DIR"
fi
if [ -t 0 ]; then
  if [ "$BAHASA" = "en" ]; then
    read -r -p "  Continue? [y/N]: " JAWAB
  else
    read -r -p "  Lanjutkan? [y/N]: " JAWAB
  fi
  case "$JAWAB" in y|Y|ya|yes|YES) ;; *) say "Batal. / Cancelled."; exit 0;; esac
else
  warn "$( [ "$BAHASA" = en ] && echo "Non-interactive: proceeding." || echo "Non-interaktif: lanjut." )"
fi

# ------------------------------------------------------------
# 1. HAPUS DATA / REMOVE DATA (opsional / optional)
# ------------------------------------------------------------
HAPUS_DATA="tidak"
if [ -t 0 ]; then
  echo
  if [ "$BAHASA" = "en" ]; then
    echo "  Delete user data too? (db.sqlite3, vaults/, models/, backup/, .env)"
    read -r -p "  [y/N, default N = keep data]: " JAWAB_DATA
  else
    echo "  Hapus juga data pengguna? (db.sqlite3, vaults/, models/, backup/, .env)"
    read -r -p "  [y/N, default N = data disimpan]: " JAWAB_DATA
  fi
  case "$JAWAB_DATA" in y|Y|ya|yes|YES) HAPUS_DATA="ya";; esac
fi

hapus_data() {
  if [ "$HAPUS_DATA" = "ya" ]; then
    rm -rf "$DIR/db.sqlite3" "$DIR/vaults" "$DIR/models" "$DIR/backup" "$DIR/.env"
  fi
  return 0
}

run_step \
  "Data pengguna (pilihan: $HAPUS_DATA)" \
  "User data (choice: $HAPUS_DATA)" \
  hapus_data

# ------------------------------------------------------------
# 2. HENTIKAN & MATIKAN LAYANAN SIFO / STOP & DISABLE SIFO SERVICES
# ------------------------------------------------------------
stop_services() {
  if sysctl_ok; then
    $SUDO systemctl stop "$WEB_UNIT" "$LITELLM_UNIT" >/dev/null 2>&1 || true
    $SUDO systemctl disable "$WEB_UNIT" "$LITELLM_UNIT" >/dev/null 2>&1 || true
  fi
  pkill -f "[m]anage.py runserver.*7779" >/dev/null 2>&1 || true
  pkill -f "[l]itellm" >/dev/null 2>&1 || true
  return 0
}

run_step \
  "Menghentikan layanan web & litellm (ollama dibiarkan jalan)" \
  "Stopping web & litellm services (ollama kept running)" \
  stop_services

# ------------------------------------------------------------
# 3. HAPUS FILE UNIT SYSTEMD / REMOVE SYSTEMD UNIT FILES
# ------------------------------------------------------------
hapus_unit() {
  if sysctl_ok; then
    $SUDO rm -f "/etc/systemd/system/$WEB_UNIT" "/etc/systemd/system/$LITELLM_UNIT"
    $SUDO systemctl daemon-reload
    $SUDO systemctl reset-failed 2>/dev/null || true
  fi
  return 0
}

run_step \
  "Menghapus unit systemd" \
  "Removing systemd units" \
  hapus_unit

# ------------------------------------------------------------
# 4. HAPUS VENV (LITELLM BUNDLING SIFO IKUT HILANG)
# ------------------------------------------------------------
hapus_venv() {
  rm -rf "$DIR/venv"
  return 0
}

run_step \
  "Menghapus virtualenv (LiteLLM proxy milik SIFO ikut terhapus)" \
  "Removing virtualenv (SIFO's bundled LiteLLM proxy removed with it)" \
  hapus_venv

# ------------------------------------------------------------
# 5. OPSIONAL: HAPUS OVERRIDE OLLAMA MILIK SIFO
#    OPTIONAL: REMOVE SIFO'S OLLAMA OVERRIDE
# ------------------------------------------------------------
HAPUS_OVERRIDE="tidak"
if sysctl_ok && [ -f /etc/systemd/system/ollama.service.d/override.conf ]; then
  if [ -t 0 ]; then
    echo
    if [ "$BAHASA" = "en" ]; then
      echo "  SIFO created an Ollama systemd override (tuning). Remove it too?"
      echo "  (Ollama itself stays installed, config returns to stock)"
      read -r -p "  [y/N, default N]: " JAWAB_OV
    else
      echo "  SIFO pernah membuat override systemd Ollama (tuning). Hapus juga?"
      echo "  (Ollama tetap terpasang, konfigurasi kembali bawaan)"
      read -r -p "  [y/N, default N]: " JAWAB_OV
    fi
    case "$JAWAB_OV" in y|Y|ya|yes|YES) HAPUS_OVERRIDE="ya";; esac
  fi
fi

hapus_override() {
  if [ "$HAPUS_OVERRIDE" = "ya" ] && sysctl_ok; then
    $SUDO rm -f /etc/systemd/system/ollama.service.d/override.conf
    rmdir /etc/systemd/system/ollama.service.d 2>/dev/null || true
    $SUDO systemctl daemon-reload
  fi
  return 0
}

run_step \
  "Override systemd Ollama (pilihan: $HAPUS_OVERRIDE)" \
  "Ollama systemd override (choice: $HAPUS_OVERRIDE)" \
  hapus_override

# ------------------------------------------------------------
# SELESAI / DONE
# ------------------------------------------------------------
bar 100 "$( [ "$BAHASA" = en ] && echo "Selesai!" || echo "Selesai!" )"; echo
echo
log "=============================================================="
if [ "$BAHASA" = "en" ]; then
  log " SIFO SUPER CHAT UNINSTALLED."
  log "   Kept  : Ollama (binary, models, service) & system LiteLLM."
  if [ "$HAPUS_DATA" = "ya" ]; then
    log "   Data  : deleted (db, vaults, models, backup, .env)."
  else
    log "   Data  : kept in $DIR (db, vaults, models, backup, .env)."
  fi
  log "   Ollama status : systemctl status ollama"
else
  log " SIFO SUPER CHAT SELESAI DI-UNINSTALL."
  log "   Dibiarkan : Ollama (binary, model, service) & LiteLLM sistem."
  if [ "$HAPUS_DATA" = "ya" ]; then
    log "   Data      : terhapus (db, vaults, models, backup, .env)."
  else
    log "   Data      : tetap di $DIR (db, vaults, models, backup, .env)."
  fi
  log "   Status Ollama : systemctl status ollama"
fi
log "=============================================================="
