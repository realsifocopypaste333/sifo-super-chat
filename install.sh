#!/usr/bin/env bash
# SIFO Super Chat (proyek: ai_otak_lokal) - install.sh
# Lisensi skrip & komentar / License for script & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen yang diinstal mempertahankan lisensinya masing-masing / Installed components keep
# their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
# ============================================================
#  SIFO Super Chat — Installer Otomatis Semua Distro Linux
#  Bilingual (pilih bahasa di awal: Indonesia / English),
#  penuh animasi (banner, spinner, progress bar), log detail
#  ke install.log.
#
#  Menyiapkan: Python, Git, Ollama + model, venv + pustaka,
#  model suara (Piper ID/EN + Whisper STT), LiteLLM proxy,
#  layanan systemd (web :7779 & litellm :4000, web yang
#  ditutup ikut mematikan layanan lain), shortcut desktop
#  (KDE/GNOME/MATE/Cinnamon/XFCE/LXQt/Budgie).
#
#  Jalankan:  sudo bash install.sh   (atau: bash install.sh)
#  Bahasa:    SIFO_LANG=en bash install.sh   (paksa English)
# ============================================================
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT_WEB="${PORT_WEB:-7779}"
PORT_LITELLM="${PORT_LITELLM:-4000}"
PROFIL="${PROFIL:-sifo-laptop-4gb}"
BAHASA="${SIFO_LANG:-}"
LOG="$DIR/install.log"
: > "$LOG"

if [ -t 1 ]; then
  CYAN=$'\033[1;36m'; HIJAU=$'\033[1;32m'; MERAH=$'\033[1;31m'; KUNING=$'\033[1;33m'; MUDA=$'\033[2m'; TEBAL=$'\033[1m'; NOL=$'\033[0m'
else
  CYAN=""; HIJAU=""; MERAH=""; KUNING=""; MUDA=""; TEBAL=""; NOL=""
fi

m() { [ "${BAHASA:-id}" = "$1" ] && { shift; printf '%s\n' "$*"; }; return 0; }
log()   { printf '%s[SIFO]%s %s\n' "$CYAN" "$NOL" "$*"; printf '%s\n' "$*" >> "$LOG"; }
gagal() { printf '%s[SIFO ERROR]%s %s\n' "$MERAH" "$NOL" "$*" | tee -a "$LOG"; exit 1; }
ok()    { printf '%s[OK]%s %s\n' "$HIJAU" "$NOL" "$*"; printf '[OK] %s\n' "$*" >> "$LOG"; }
gal()   { printf '%s[!!]%s %s\n' "$MERAH" "$NOL" "$*"; printf '[!!] %s\n' "$*" >> "$LOG"; }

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
  printf '%s' "$CYAN"
  cat <<'BANNER'
   ____  ___ ___________   ____  ____  __    ___  ____
  / ___|/ _ \__  / ____| |  _ \|  _ \/  \  / _ \/ ___|
  \___ \ (_) |/ /|  _|   | |_) | |_) / _ \ | | | \___ \
   ___) \__, / / | |___  |  _ <|  __/ ___ \| |_| |___) |
  |____/  /_//_/ |_____| |_| \_\_| /_/   \_\___/|____/
BANNER
  printf '%s        Super Chat Lokal  •  Ollama + LiteLLM + SQLite-vec + Multi-Git%s\n\n' "$MUDA" "$NOL"
}

judul() {
  local no="$1" total="$2"; shift 2
  echo
  printf '%s%s[%s/%s]%s %s%s%s\n' "$TEBAL" "$CYAN" "$no" "$total" "$NOL" "$TEBAL" "$*" "$NOL"
  printf '[%s/%s] %s\n' "$no" "$total" "$*" >> "$LOG"
}

progres() {
  local n="$1" total="$2" lebar=24 terisi i
  terisi=$(( n * lebar / (total > 0 ? total : 1) ))
  printf '%s[' "$CYAN"
  for ((i=0; i<lebar; i++)); do [ "$i" -lt "$terisi" ] && printf '#' || printf '-'; done
  printf ']%s %s/%s\n' "$NOL" "$n" "$total"
}

# ------------------------------------------------------------
# 0. PILIH BAHASA / CHOOSE LANGUAGE
# ------------------------------------------------------------
if [ -z "$BAHASA" ]; then
  if [ -t 0 ]; then
    banner
    printf '%s  Pilih bahasa / Choose language:%s\n\n' "$TEBAL" "$NOL"
    echo "   [1] Bahasa Indonesia  (default)"
    echo "   [2] English"
    printf '   Pilih / Choose [1/2, default 1]: '
    read -r pilih_bahasa || pilih_bahasa="1"
    case "$pilih_bahasa" in
      2) BAHASA="en" ;;
      *) BAHASA="id" ;;
    esac
  else
    BAHASA="id"
  fi
fi
export SIFO_LANG="$BAHASA"
printf 'language: %s\n' "$BAHASA" >> "$LOG"

SUDO=""
if [ "$(id -u)" -ne 0 ]; then
  command -v sudo >/dev/null 2>&1 && SUDO="sudo" || gagal "$(m id "Butuh root/sudo untuk instalasi sistem." && m en "Root/sudo is required for system installation.")"
fi

# ------------------------------------------------------------
# 1. DETEKSI DISTRO & PAKET DASAR
# ------------------------------------------------------------
judul 1 9 "$(m id "Deteksi distro & paket dasar" && m en "Distro detection & base packages")"
PKG=""
if   command -v apt-get >/dev/null 2>&1; then PKG="apt";
elif command -v dnf     >/dev/null 2>&1; then PKG="dnf";
elif command -v yum     >/dev/null 2>&1; then PKG="yum";
elif command -v pacman  >/dev/null 2>&1; then PKG="pacman";
elif command -v zypper  >/dev/null 2>&1; then PKG="zypper";
elif command -v apk     >/dev/null 2>&1; then PKG="apk";
else gagal "$(m id "Distro tidak dikenali. Instal python3, git, curl manual lalu jalankan ulang." && m en "Unknown distro. Install python3, git, curl manually then re-run.")"
fi
log "$(m id "Manajer paket: $PKG" && m en "Package manager: $PKG")"

pasang() {
  case "$PKG" in
    apt)    $SUDO apt-get update -y >> "$LOG" 2>&1 && $SUDO apt-get install -y "$@" >> "$LOG" 2>&1 ;;
    dnf)    $SUDO dnf install -y "$@" >> "$LOG" 2>&1 ;;
    yum)    $SUDO yum install -y "$@" >> "$LOG" 2>&1 ;;
    pacman) $SUDO pacman -Sy --noconfirm "$@" >> "$LOG" 2>&1 ;;
    zypper) $SUDO zypper install -y "$@" >> "$LOG" 2>&1 ;;
    apk)    $SUDO apk add --no-progress "$@" >> "$LOG" 2>&1 ;;
  esac
}

mulai_spin "$(m id "memasang paket dasar (python3, git, curl)..." && m en "installing base packages (python3, git, curl)...")"
set +e
case "$PKG" in
  apt)     pasang python3 python3-venv python3-pip git curl \
    libavcodec-dev libavformat-dev libavutil-dev libswscale-dev \
    libswresample-dev libavfilter-dev libavdevice-dev pkg-config \
    build-essential python3-dev ca-certificates ;;
  dnf|yum) pasang python3 python3-pip git curl \
    libavcodec-dev libavformat-dev libavutil-dev libswscale-dev \
    libswresample-dev libavfilter-dev libavdevice-dev pkg-config \
    build-essential python3-dev ;;
  pacman)  pasang python python-pip git curl ;;
  zypper)  pasang python3 python3-pip git curl \
    libavcodec-dev libavformat-dev libavutil-dev libswscale-dev \
    libswresample-dev libavfilter-dev libavdevice-dev pkg-config \
    build-essential python3-dev ;;
  apk)     pasang python3 py3-pip git curl ;;
esac
rc_paket=$?
set -e
henti_spin
if [ "$rc_paket" -eq 0 ]; then
  ok "$(m id "paket dasar terpasang" && m en "base packages installed")"
else
  gal "$(m id "beberapa paket gagal (lanjut, lihat install.log)" && m en "some packages failed (continuing, see install.log)")"
fi

# ------------------------------------------------------------
# 2. OLLAMA (jika belum ada)
# ------------------------------------------------------------
judul 2 9 "$(m id "Ollama runtime" && m en "Ollama runtime")"
if ! command -v ollama >/dev/null 2>&1; then
  mulai_spin "$(m id "menginstal Ollama..." && m en "installing Ollama...")"
  if curl -fsSL https://ollama.com/install.sh | sh >> "$LOG" 2>&1; then
    henti_spin; ok "$(m id "Ollama terpasang" && m en "Ollama installed")"
  else
    henti_spin; gal "$(m id "Ollama gagal diinstal (lihat install.log) — instal manual lalu ulangi" && m en "Ollama install failed (see install.log) — install manually and re-run")"
  fi
else
  ok "$(m id "Ollama sudah terpasang: $(ollama --version 2>/dev/null || echo '?')" && m en "Ollama already installed: $(ollama --version 2>/dev/null || echo '?')")"
fi

# ------------------------------------------------------------
# 2b. SESUAIKAN KONFIGURASI TANPA MERUSAK YANG SUDAH ADA
#     ADAPT CONFIG WITHOUT BREAKING WHAT EXISTS
#     (status -> AMAN/PROFIL, backup otomatis, restore-able)
# ------------------------------------------------------------
judul 3 9 "$(m id "Cek & sesuaikan konfigurasi (aman, dengan backup)" && m en "Check & adapt configuration (safe, with backup)")"
python3 "$DIR/sistem_tool.py" -b "$BAHASA" status --profil "$PROFIL" --ringkas 2>&1 | tee -a "$LOG" || true

MODE_KONFIG="${MODE_KONFIG:-}"
if [ -z "$MODE_KONFIG" ]; then
  if [ -t 0 ]; then
    echo
    m id "  Konfigurasi berbeda/belum ada. Pilih:"
    m en "  Config differs or missing. Choose:"
    m id "  [1] AMAN     - yang sudah ada tidak diubah, yang hilang dibuat (default)"
    m en "  [1] SAFE     - keep existing untouched, create what is missing (default)"
    m id "  [2] PROFIL   - samakan dengan profil '$PROFIL' (backup otomatis dulu)"
    m en "  [2] PROFILE  - align with profile '$PROFIL' (automatic backup first)"
    printf '   Pilihan / Choice [1/2, default 1]: '
    read -r jawab_konfig || jawab_konfig="1"
    case "$jawab_konfig" in 2) MODE_KONFIG="pakai-profil";; *) MODE_KONFIG="aman";; esac
  else
    MODE_KONFIG="aman"
    log "$(m id "Non-interaktif: mode AMAN (yang sudah ada tidak diubah)." && m en "Non-interactive: SAFE mode (existing untouched).")"
  fi
fi

mulai_spin "$(m id "menerapkan konfigurasi (profil: $PROFIL, mode: $MODE_KONFIG)..." && m en "applying configuration (profile: $PROFIL, mode: $MODE_KONFIG)...")"
if SIFO_SUDO="$SUDO" SIFO_PROFIL="$PROFIL" python3 "$DIR/sistem_tool.py" -b "$BAHASA" \
    terapkan --profil "$PROFIL" --mode "$MODE_KONFIG" >> "$LOG" 2>&1; then
  henti_spin; ok "$(m id "konfigurasi diterapkan" && m en "configuration applied")"
else
  henti_spin; log "$(m id "  Sesuaikan manual nanti: python3 sistem_tool.py status" && m en "  Adapt manually later: python3 sistem_tool.py status")"
fi

# ------------------------------------------------------------
# 3. VENV + PUSTAKA PYTHON
# ------------------------------------------------------------
judul 4 9 "$(m id "Virtual environment & pustaka Python" && m en "Virtual environment & Python libraries")"
mulai_spin "$(m id "membuat venv & memasang pustaka..." && m en "creating venv & installing libraries...")"
if python3 -m venv "$DIR/venv" >> "$LOG" 2>&1; then
  # shellcheck disable=SC1091
  source "$DIR/venv/bin/activate"
  if pip install --upgrade pip -q >> "$LOG" 2>&1 && pip install -r "$DIR/requirements.txt" -q >> "$LOG" 2>&1; then
    henti_spin; ok "$(m id "venv + pustaka siap" && m en "venv + libraries ready")"
  else
    henti_spin; gal "$(m id "pip gagal (lihat install.log)" && m en "pip failed (see install.log)")"
  fi
else
  henti_spin; gal "$(m id "venv gagal dibuat (lihat install.log)" && m en "failed to create venv (see install.log)")"
fi

# ------------------------------------------------------------
# 4. PULL MODEL OLLAMA YANG DIPAKAI
# ------------------------------------------------------------
judul 5 9 "$(m id "Model Ollama (abaikan yang tidak tersedia)" && m en "Ollama models (unavailable ones are skipped)")"
DAFTAR_MODEL=("lfm3:latest" "lfm3-fast:latest" "lfm3-nothink:latest" \
  "hf.co/unsloth/granite-4.0-micro-GGUF:Q3_K_S" \
  "hf.co/ReStranger/LFM3-1.7B-Claude-Code-Abliterated-GGUF:Q4_K_M" \
  "hf.co/unsloth/Qwen3-4B-Instruct-2507-GGUF:Q3_K_S" \
  "hf.co/unsloth/Ministral-3-3B-Instruct-2512-GGUF:UD-IQ3_XXS" \
  "nomic-embed-text")
i=0
for M in "${DAFTAR_MODEL[@]}"; do
  i=$((i+1)); progres "$i" "${#DAFTAR_MODEL[@]}"
  if command -v ollama >/dev/null 2>&1; then
    mulai_spin "$(m id "ollama pull $M ..." && m en "ollama pull $M ...")"
    if ollama pull "$M" >> "$LOG" 2>&1; then
      henti_spin; ok "$M"
    else
      henti_spin; log "$(m id "  (lewati $M)" && m en "  (skipping $M)")"
    fi
  else
    log "$(m id "  (ollama tidak ada — lewati $M)" && m en "  (ollama missing — skipping $M)")"
  fi
done

# ------------------------------------------------------------
# 5. MODEL SUARA OFFLINE (PIPER + WHISPER)
# ------------------------------------------------------------
judul 6 9 "$(m id "Model suara offline (Piper ID/EN + Whisper STT)" && m en "Offline voice models (Piper ID/EN + Whisper STT)")"
mulai_spin "$(m id "mengunduh model suara (ID + EN + Whisper small)..." && m en "downloading voice models (ID + EN + Whisper small)...")"
if python3 - <<'PYEOF' >> "$LOG" 2>&1
import os
os.chdir(os.environ.get("SIFO_DIR", "."))

# Optimasi: Cek Model Suara Sebelum Download
VOICE_MODELS_OK=true
[ ! -f "models/id_ID-news_tts-medium.onnx" ] && VOICE_MODELS_OK=false
[ ! -f "models/faster-whisper-small/model.bin" ] && VOICE_MODELS_OK=false

from huggingface_hub import hf_hub_download, snapshot_download

def piper(repo, fname, out):
    if os.path.exists(out):
        print("  sudah ada:", out); return
    p = hf_hub_download(repo_id=repo, filename=fname)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    import shutil; shutil.copy(p, out); print("  OK:", out)

piper("rhasspy/piper-voices", "id/id_ID/news_tts/medium/id_ID-news_tts-medium.onnx",
      "models/id_ID-news_tts-medium.onnx")
piper("rhasspy/piper-voices", "id/id_ID/news_tts/medium/id_ID-news_tts-medium.onnx.json",
      "models/id_ID-news_tts-medium.onnx.json")
piper("rhasspy/piper-voices", "en/en_US/lessac/medium/en_US-lessac-medium.onnx",
      "models/en_US-lessac-medium.onnx")
piper("rhasspy/piper-voices", "en/en_US/lessac/medium/en_US-lessac-medium.onnx.json",
      "models/en_US-lessac-medium.onnx.json")

if not os.path.exists("models/faster-whisper-small/model.bin"):
    print("  mengunduh faster-whisper-small (~470 MB)...")
    snapshot_download("Systran/faster-whisper-small", local_dir="models/faster-whisper-small")
    print("  OK: models/faster-whisper-small")
PYEOF
then
  henti_spin; ok "$(m id "model suara siap (lihat models/)" && m en "voice models ready (see models/)")"
else
  henti_spin; gal "$(m id "unduhan model suara gagal sebagian (lihat install.log) — TTS/STT bisa diunduh ulang nanti" && m en "voice model download partially failed (see install.log) — TTS/STT can be re-downloaded later")"
fi

# ------------------------------------------------------------
# 6. LITELLM PROXY (PIP + KONFIG)
# ------------------------------------------------------------
judul 7 9 "$(m id "LiteLLM proxy (failover multi-model)" && m en "LiteLLM proxy (multi-model failover)")"
mulai_spin "$(m id "memasang litellm[proxy]..." && m en "installing litellm[proxy]...")"
if pip install -q "litellm[proxy]" >> "$LOG" 2>&1; then
  henti_spin; ok "$(m id "litellm terpasang" && m en "litellm installed")"
else
  henti_spin; gal "$(m id "litellm gagal terpasang — web tetap jalan tanpa proxy (lihat install.log)" && m en "litellm install failed — web still runs without proxy (see install.log)")"
fi

# ------------------------------------------------------------
# 7. LAYANAN SYSTEMD: WEB :7779 & LITELLM :4000
#    web ditutup -> layanan lain ikut mati:
#    SIFO_ALLOW_SHUTDOWN + --noreload + ExecStop stop-deps
# ------------------------------------------------------------
judul 8 9 "$(m id "Layanan systemd (web & litellm)" && m en "Systemd services (web & litellm)")"
log "$(m id "Membuat unit sifo-super-chat.service..." && m en "Creating sifo-super-chat.service...")"
$SUDO tee /etc/systemd/system/sifo-super-chat.service >/dev/null <<EOF
[Unit]
Description=SIFO Super Chat (Django + Ollama + SQLite-vec + Git)
After=network.target ollama.service sifo-litellm.service
Wants=ollama.service sifo-litellm.service

[Service]
Type=simple
WorkingDirectory=$DIR
Environment=SIFO_ALLOW_SHUTDOWN=1
ExecStart=$DIR/venv/bin/python $DIR/manage.py runserver 127.0.0.1:$PORT_WEB --noreload
ExecStop=$DIR/sifo-ctl.sh stop-deps
Restart=always
RestartSec=3
User=$(whoami)

[Install]
WantedBy=multi-user.target
EOF

log "$(m id "Membuat unit sifo-litellm.service..." && m en "Creating sifo-litellm.service...")"
$SUDO tee /etc/systemd/system/sifo-litellm.service >/dev/null <<EOF
[Unit]
Description=SIFO LiteLLM Proxy (failover multi-model Ollama)
After=network.target ollama.service
Wants=ollama.service

[Service]
Type=simple
WorkingDirectory=$DIR
ExecStart=$DIR/venv/bin/litellm --config $DIR/deploy/litellm_config.yaml --host 127.0.0.1 --port $PORT_LITELLM
ExecStop=$DIR/sifo-ctl.sh stop-deps
Restart=always
RestartSec=3
User=$(whoami)

[Install]
WantedBy=multi-user.target
EOF

$SUDO systemctl daemon-reload || true
$SUDO systemctl enable sifo-litellm sifo-super-chat >/dev/null 2>&1 || true
mulai_spin "$(m id "menyalakan layanan..." && m en "starting services...")"
$SUDO systemctl restart sifo-super-chat >> "$LOG" 2>&1 || true
$SUDO systemctl restart sifo-litellm >> "$LOG" 2>&1 || true
henti_spin
ok "$(m id "layanan systemd siap (sifo-super-chat & sifo-litellm)" && m en "systemd services ready (sifo-super-chat & sifo-litellm)")"

# ------------------------------------------------------------
# 8. PERSIAPAN APLIKASI + SHORTCUT DESKTOP + SELESAI
# ------------------------------------------------------------
judul 9 9 "$(m id "Migrasi DB, skill contoh, shortcut desktop" && m en "DB migration, sample skills, desktop shortcut")"
mulai_spin "$(m id "migrasi database & skill contoh..." && m en "migrating database & creating sample skills...")"
python3 manage.py migrate -v 0 >> "$LOG" 2>&1 || true
python3 manage.py shell -c "
from brain_app.skills import buat_skill_contoh
print('skill contoh:', buat_skill_contoh())
" >> "$LOG" 2>&1 || true
henti_spin
ok "$(m id "database dimigrasi & skill contoh dibuat" && m en "database migrated & sample skills created")"

chmod +x "$DIR/sifo-ctl.sh" "$DIR/sifo-desktop.sh" "$DIR/uninstaller.sh" 2>/dev/null || true
mulai_spin "$(m id "memasang shortcut desktop (KDE/GNOME/MATE/Cinnamon/XFCE...)..." && m en "installing desktop shortcut (KDE/GNOME/MATE/Cinnamon/XFCE...)...")"
if SIFO_LANG="$BAHASA" bash "$DIR/sifo-desktop.sh" >> "$LOG" 2>&1; then
  henti_spin; ok "$(m id "shortcut \"SIFO Super Chat\" ada di menu aplikasi Anda" && m en "\"SIFO Super Chat\" shortcut is in your application menu")"
else
  henti_spin; gal "$(m id "shortcut desktop gagal (lihat install.log) — jalankan manual: bash sifo-desktop.sh" && m en "desktop shortcut failed (see install.log) — run manually: bash sifo-desktop.sh")"
fi

# ------------------------------------------------------------
#  RINGKASAN AKHIR / FINAL SUMMARY
# ------------------------------------------------------------
echo
printf '%s' "$HIJAU"
log "=============================================================="
log "$(m id " SIFO SUPER CHAT SIAP! / SIFO SUPER CHAT IS READY!" && m en " SIFO SUPER CHAT IS READY! / SIFO SUPER CHAT SIAP!")"
printf '%s' "$NOL"
echo
m id "   Web UI            : http://127.0.0.1:$PORT_WEB"
m en "   Web UI            : http://127.0.0.1:$PORT_WEB"
m id "   LiteLLM (OpenAI)  : http://127.0.0.1:$PORT_LITELLM/v1"
m en "   LiteLLM (OpenAI)  : http://127.0.0.1:$PORT_LITELLM/v1"
echo
m id "   Kendali layanan (bilingual, animasi):"
m en "   Service control (bilingual, animated):"
echo "     bash sifo-ctl.sh start | stop | restart | status"
m id "   Mode foreground (web ditutup -> SEMUA layanan ikut mati):"
m en "   Foreground mode (web closed -> ALL services stop with it):"
echo "     bash sifo-ctl.sh foreground"
m id "   Atau pakai tombol ⏻ di pojok kanan atas web UI."
m en "   Or use the ⏻ button in the web UI header."
echo
m id "   Shortcut desktop  : menu aplikasi Anda (KDE/GNOME/MATE/Cinnamon/XFCE/LXQt/Budgie)"
m en "   Desktop shortcut  : your application menu (KDE/GNOME/MATE/Cinnamon/XFCE/LXQt/Budgie)"
m id "     kelola          : bash sifo-desktop.sh [--remove | --status]"
m en "     manage          : bash sifo-desktop.sh [--remove | --status]"
echo
m id "   Uninstall (hanya SIFO — Ollama & LiteLLM tetap):"
m en "   Uninstall (SIFO only — Ollama & LiteLLM are kept):"
echo "     bash uninstaller.sh"
echo
m id "   Log instalasi     : install.log"
m en "   Installation log  : install.log"
m id "   Backup/restore konfig: python3 sistem_tool.py backup | restore | status"
m en "   Config backup/restore: python3 sistem_tool.py backup | restore | status"
m id "   Profil lain: python3 sistem_tool.py daftar-profil"
m en "   Other profiles: python3 sistem_tool.py daftar-profil"
echo
printf '%s' "$HIJAU"
m id "   Selamat mencoba! Buka http://127.0.0.1:$PORT_WEB 🦉"
m en "   Enjoy! Open http://127.0.0.1:$PORT_WEB 🦉"
printf '%s' "$NOL"


# ------------------------------------------------------------
# FINAL: PEMBUATAN SHORTCUT DESKTOP
# ------------------------------------------------------------
log "Membuat shortcut aplikasi..."
DESKTOP_FILE="/usr/share/applications/sifo-super-chat.desktop"
INSTALL_DIR="$(cd "$(dirname "$0")" && pwd)"
CURRENT_USER=$(whoami)

cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Version=6.0
Type=Application
Name=SIFO Super Chat
GenericName=Local AI Assistant
Comment=Self-Improving Fully-Offline Super Chat
Exec=bash -c 'cd $INSTALL_DIR && source venv/bin/activate && python3 manage.py runserver 127.0.0.1:7779'
Icon=utilities-terminal
Terminal=true
Categories=Development;Utility;ArtificialIntelligence;
EOF
chmod +x "$DESKTOP_FILE"
log "Shortcut berhasil dibuat!"
