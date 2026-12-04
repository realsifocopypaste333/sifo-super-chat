#!/usr/bin/env bash
# SIFO Super Chat (proyek: ai_otak_lokal) - uninstaller.sh
# Lisensi skrip & komentar / License for script & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen yang dikendalikan mempertahankan lisensinya masing-masing / Controlled components
# keep their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
# ============================================================
#  SIFO Uninstaller (bilingual ID/EN) — HANYA mencopot SIFO.
#  Removes ONLY SIFO itself. NEVER touches:
#    - Ollama  (binary, systemd service, model, /usr/share/ollama)
#    - LiteLLM konfigurasi sistem di luar proyek / system-wide
#      LiteLLM configuration outside this project
#
#  Yang dihapus / What IS removed:
#    - unit systemd: sifo-super-chat.service & sifo-litellm.service
#      (catatan: sifo-litellm.service adalah proxy milik proyek
#       ini yang berjalan dari venv proyek — bukan LiteLLM sistem)
#    - shortcut desktop + ikon (sifo-desktop.sh --remove)
#    - folder proyek (termasuk venv) — pilihan terakhir
#
#  Pemakaian / Usage:
#    bash uninstaller.sh          (interaktif / interactive)
#    bash uninstaller.sh --ya     (non-interaktif / non-interactive)
# ============================================================
set -u

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
B="${SIFO_LANG:-id}"
NONINTERAKTIF="tidak"
UNIT1="sifo-super-chat.service"
UNIT2="sifo-litellm.service"

for arg in "$@"; do
  case "$arg" in
    --ya|--yes|-y) NONINTERAKTIF="ya" ;;
    *) ;;
  esac
done

SUDO=""
if [ "$(id -u)" -ne 0 ]; then
  command -v sudo >/dev/null 2>&1 && SUDO="sudo"
fi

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

banner() {
  printf '%s' "$MERAH"
  cat <<'BANNER'
   ____  ___ ___________   ___  _   _ ____   _   _ ___ ____
  / ___|/ _ \__  / ____| |_ _|| \ | |  _ \ | | | |_ _/ ___|
  \___ \ (_) |/ /|  _|    | ||  \| | | | || | | || |\___ \
   ___) \__, / / | |___   | || |\  | |_| || |_| || |___) |
  |____/  /_//_/ |_____| |___|_| \_|____/  \___/|___|____/
BANNER
  printf '%s        Uninstaller — SIFO only / hanya SIFO%s\n\n' "$MUDA" "$NOL"
}

# ------------------------------------------------------------
#  RINGKASAN / SUMMARY
# ------------------------------------------------------------
tampilkan_rencana() {
  echo
  info "$(m id "YANG AKAN DIHAPUS / WHAT WILL BE REMOVED:" && m en "WHAT WILL BE REMOVED:")"
  echo "  - $UNIT1  $(m id "(layanan web SIFO)" && m en "(SIFO web service)")"
  echo "  - $UNIT2  $(m id "(proxy litellm milik proyek SIFO, dari venv proyek)" && m en "(SIFO project's own litellm proxy, from project venv)")"
  echo "  - $(m id "shortcut desktop + ikon menu aplikasi" && m en "desktop shortcut + application menu icons")"
  echo "  - $DIR  $(m id "(folder proyek, termasuk venv & run/)" && m en "(project folder, including venv & run/)")"
  echo
  ok "$(m id "YANG TIDAK AKAN DISENTUH / WHAT IS NEVER TOUCHED:" && m en "WHAT IS NEVER TOUCHED:")"
  echo "  - Ollama: $(m id "program, service systemd, semua model" && m en "program, systemd service, all models")"
  echo "  - LiteLLM: $(m id "instalasi/konfigurasi di luar folder proyek ini" && m en "installation/configuration outside this project folder")"
  echo
  info "$(m id "Catatan: catatan & memori AI ada di dalam folder proyek (vaults/, brain.db)." && m en "Note: AI notes & memory live inside the project folder (vaults/, brain.db).")"
  info "$(m id "Backup dulu bila perlu: python3 sistem_tool.py backup" && m en "Back up first if needed: python3 sistem_tool.py backup")"
  echo
}

# ------------------------------------------------------------
#  LANGKAH PEMBERSIHAN / CLEANUP STEPS
# ------------------------------------------------------------
copot_unit() {
  local unit="$1"
  if [ -f "/etc/systemd/system/$unit" ]; then
    mulai_spin "$(m id "menghentikan & menghapus $unit..." && m en "stopping & removing $unit...")"
    "$SUDO" systemctl stop "$unit" >/dev/null 2>&1 || true
    "$SUDO" systemctl disable "$unit" >/dev/null 2>&1 || true
    "$SUDO" rm -f "/etc/systemd/system/$unit" || true
    "$SUDO" systemctl daemon-reload >/dev/null 2>&1 || true
    "$SUDO" systemctl reset-failed >/dev/null 2>&1 || true
    henti_spin
    ok "$(m id "$unit dihapus" && m en "$unit removed")"
  else
    ok "$(m id "$unit tidak ada (lewati)" && m en "$unit not present (skipping)")"
  fi
}

cmd_uninstall() {
  banner
  tampilkan_rencana

  if [ "$NONINTERAKTIF" != "ya" ]; then
    if [ ! -t 0 ]; then
      gal "$(m id "Bukan TTY dan --ya tidak diberikan — batal. Gunakan: bash uninstaller.sh --ya" && m en "Not a TTY and --ya not given — aborting. Use: bash uninstaller.sh --ya")"
      exit 1
    fi
    printf '%s' "$KUNING"
    m id "  Lanjut uninstall? / Proceed with uninstall? [y/N]: "
    m en "  Proceed with uninstall? [y/N]: "
    printf '%s' "$NOL"
    read -r jawab
    case "$jawab" in
      y|Y|ya|yes|Yes|YES) ;;
      *) info "$(m id "Dibatalkan. / Cancelled." && m en "Cancelled.")"; exit 0 ;;
    esac
  fi

  echo
  info "$(m id "1/4  Menghentikan layanan SIFO yang berjalan..." && m en "1/4  Stopping running SIFO services...")"
  [ -f "$DIR/sifo-ctl.sh" ] && bash "$DIR/sifo-ctl.sh" stop >/dev/null 2>&1 || true

  info "$(m id "2/4  Mencopot unit systemd SIFO..." && m en "2/4  Removing SIFO systemd units...")"
  copot_unit "$UNIT1"
  copot_unit "$UNIT2"

  info "$(m id "3/4  Menghapus shortcut desktop & ikon..." && m en "3/4  Removing desktop shortcut & icons...")"
  if [ -f "$DIR/sifo-desktop.sh" ]; then
    SIFO_LANG="$B" bash "$DIR/sifo-desktop.sh" --remove || true
  else
    ok "$(m id "(sifo-desktop.sh tidak ada — lewati)" && m en "(sifo-desktop.sh missing — skipping)")"
  fi

  info "$(m id "4/4  Folder proyek..." && m en "4/4  Project folder...")"
  if [ "$NONINTERAKTIF" = "ya" ]; then
    HAPUS_FOLDER="ya"
  else
    m id "  Hapus folder proyek beserta semua data (vaults/, brain.db, venv)?"
    m en "  Delete the project folder with all data (vaults/, brain.db, venv)?"
    m id "  [1] Ya, hapus semuanya (default)  [2] Tidak, biarkan foldernya"
    m en "  [1] Yes, delete everything (default)  [2] No, keep the folder"
    printf '%s' "$KUNING"; printf '  Pilihan / Choice [1/2, default 1]: '; printf '%s' "$NOL"
    read -r jawab_folder
    case "$jawab_folder" in
      2) HAPUS_FOLDER="tidak" ;;
      *) HAPUS_FOLDER="ya" ;;
    esac
  fi

  if [ "$HAPUS_FOLDER" = "ya" ]; then
    mulai_spin "$(m id "menghapus $DIR ..." && m en "removing $DIR ...")"
    cd / || true
    rm -rf "$DIR"
    henti_spin
    ok "$(m id "Folder proyek dihapus." && m en "Project folder removed.")"
  else
    ok "$(m id "Folder proyek dibiarkan: $DIR" && m en "Project folder kept: $DIR")"
  fi

  echo
  ok "$(m id "SIFO Super Chat selesai dicopot." && m en "SIFO Super Chat has been uninstalled.")"
  echo
  info "$(m id "Ollama & LiteLLM TIDAK dicopot. Kalau suatu saat mau dihapus manual" && m en "Ollama & LiteLLM were NOT removed. If you ever want to remove them manually")"
  info "$(m id "(TIDAK dijalankan oleh skrip ini, contoh saja / example only, NOT run by this script):" && m en "(this script does NOT run it, example only):")"
  echo "    systemctl disable --now ollama.service && rm -f /etc/systemd/system/ollama.service"
  echo "    which ollama && rm -f \"\$(which ollama)\" && rm -rf /usr/share/ollama ~/.ollama"
  echo "    # LiteLLM (jika dipasang global / if installed globally): pip uninstall litellm"
  echo
  ok "$(m id "Terima kasih sudah memakai SIFO Super Chat! 🦉" && m en "Thanks for using SIFO Super Chat! 🦉")"
}

cmd_uninstall
