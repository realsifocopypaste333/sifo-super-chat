#!/usr/bin/env bash
# SIFO Super Chat (proyek: ai_otak_lokal) - install.sh
# Lisensi skrip & komentar / License for script & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen yang diinstal mempertahankan lisensinya masing-masing / Installed components keep
# their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
# ============================================================
#  SIFO Super Chat — Installer Otomatis Semua Distro Linux
#  Menyiapkan: Python, Git, Ollama + model, venv + pustaka,
#  model suara (Piper ID/EN + Whisper STT), LiteLLM proxy,
#  layanan systemd (web :7779 & litellm :4000).
#  Jalankan:  sudo bash install.sh   (atau: bash install.sh)
# ============================================================
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT_WEB="${PORT_WEB:-7779}"
PORT_LITELLM="${PORT_LITELLM:-4000}"
PROFIL="${PROFIL:-sifo-laptop-4gb}"
BAHASA="${SIFO_LANG:-id}"
JADI_ROOT="tidak"

log()  { echo -e "\033[1;36m[SIFO]\033[0m $*"; }
gagal(){ echo -e "\033[1;31m[SIFO ERROR]\033[0m $*"; exit 1; }

SUDO=""
if [ "$(id -u)" -ne 0 ]; then
  command -v sudo >/dev/null 2>&1 && SUDO="sudo" || gagal "Butuh root/sudo untuk instalasi sistem."
fi

# ------------------------------------------------------------
# 1. DETEKSI DISTRO & PAKET DASAR
# ------------------------------------------------------------
log "Mendeteksi distro..."
PKG=""
if   command -v apt-get >/dev/null 2>&1; then PKG="apt";
elif command -v dnf     >/dev/null 2>&1; then PKG="dnf";
elif command -v yum     >/dev/null 2>&1; then PKG="yum";
elif command -v pacman  >/dev/null 2>&1; then PKG="pacman";
elif command -v zypper  >/dev/null 2>&1; then PKG="zypper";
elif command -v apk     >/dev/null 2>&1; then PKG="apk";
else gagal "Distro tidak dikenali. Instal python3, git, curl manual lalu jalankan ulang."
fi
log "Manajer paket: $PKG"

pasang() {
  case "$PKG" in
    apt)    $SUDO apt-get update -y && $SUDO apt-get install -y "$@" ;;
    dnf)    $SUDO dnf install -y "$@" ;;
    yum)    $SUDO yum install -y "$@" ;;
    pacman) $SUDO pacman -Sy --noconfirm "$@" ;;
    zypper) $SUDO zypper install -y "$@" ;;
    apk)    $SUDO apk add --no-progress "$@" ;;
  esac
}

case "$PKG" in
  apt)    pasang python3 python3-venv python3-pip git curl ca-certificates ;;
  dnf|yum)pasang python3 python3-pip git curl ;;
  pacman) pasang python python-pip git curl ;;
  zypper) pasang python3 python3-pip git curl ;;
  apk)    pasang python3 py3-pip git curl ;;
esac

# ------------------------------------------------------------
# 2. OLLAMA (jika belum ada) + OVERRIDE SYSTEMD OPTIMAL
# ------------------------------------------------------------
if ! command -v ollama >/dev/null 2>&1; then
  log "Menginstal Ollama..."
  curl -fsSL https://ollama.com/install.sh | sh
else
  log "Ollama sudah terpasang: $(ollama --version 2>/dev/null || echo '?')"
fi

# ------------------------------------------------------------
# 2b. SESUAIKAN KONFIGURASI TANPA MERUSAK YANG SUDAH ADA
#     Deteksi dulu: kalau sudah sama -> tinggal jalan. Kalau beda
#     -> Anda memilih: pertahankan yang ada ATAU samakan dengan
#     profil. Backup otomatis SEBELUM mengubah apa pun, jadi
#     semuanya bisa di-restore.
#
#     ADAPT CONFIG WITHOUT BREAKING WHAT EXISTS
#     Detect first: if it already matches -> just run. If it
#     differs -> you choose: keep existing OR align with profile.
#     Automatic backup BEFORE any change, everything restorable.
# ------------------------------------------------------------
log "Memeriksa konfigurasi yang sudah ada... / Checking existing configuration..."
python3 "$DIR/sistem_tool.py" -b "$BAHASA" status --profil "$PROFIL" --ringkas || true

MODE_KONFIG="${MODE_KONFIG:-}"
if [ -z "$MODE_KONFIG" ]; then
  if [ -t 0 ]; then
    echo
    echo "  Konfigurasi berbeda/belum ada. Pilih / Config differs or missing. Choose:"
    echo "  [1] AMAN/SAFE   - yang sudah ada tidak diubah, yang hilang dibuat (default)"
    echo "                    keep existing untouched, create what is missing (default)"
    echo "  [2] PROFIL/PROFILE - samakan dengan profil '$PROFIL' (backup otomatis dulu)"
    echo "                    align with profile '$PROFIL' (automatic backup first)"
    read -r -p "  Pilihan / Choice [1/2, default 1]: " jawab_konfig
    case "$jawab_konfig" in 2) MODE_KONFIG="pakai-profil";; *) MODE_KONFIG="aman";; esac
  else
    MODE_KONFIG="aman"
    log "Non-interaktif: mode AMAN (yang sudah ada tidak diubah). / Non-interactive: SAFE mode (existing untouched)."
  fi
fi

log "Menerapkan konfigurasi (profil: $PROFIL, mode: $MODE_KONFIG)... / Applying configuration..."
SIFO_SUDO="$SUDO" SIFO_PROFIL="$PROFIL" python3 "$DIR/sistem_tool.py" -b "$BAHASA" \
  terapkan --profil "$PROFIL" --mode "$MODE_KONFIG" \
  || log "  Sesuaikan manual nanti / Adapt manually later: python3 sistem_tool.py status"

# ------------------------------------------------------------
# 3. VENV + PUSTAKA PYTHON
# ------------------------------------------------------------
log "Menyiapkan virtual environment..."
python3 -m venv "$DIR/venv"
# shellcheck disable=SC1091
source "$DIR/venv/bin/activate"
pip install --upgrade pip -q
pip install -r "$DIR/requirements.txt" -q

# ------------------------------------------------------------
# 4. PULL MODEL OLLAMA YANG DIPAKAI
# ------------------------------------------------------------
log "Menarik model Ollama (abaikan kegagalan per model jika nama tidak tersedia)..."
for M in "lfm3:latest" "lfm3-fast:latest" "lfm3-nothink:latest" \
         "hf.co/unsloth/granite-4.0-micro-GGUF:Q3_K_S" \
         "hf.co/ReStranger/LFM3-1.7B-Claude-Code-Abliterated-GGUF:Q4_K_M" \
         "hf.co/unsloth/Qwen3-4B-Instruct-2507-GGUF:Q3_K_S" \
         "hf.co/unsloth/Ministral-3-3B-Instruct-2512-GGUF:UD-IQ3_XXS" \
         "nomic-embed-text"; do
  ollama pull "$M" || log "  (lewati $M)"
done

# ------------------------------------------------------------
# 5. MODEL SUARA OFFLINE (PIPER + WHISPER)
# ------------------------------------------------------------
log "Mengunduh model suara offline (ID + EN + Whisper small)..."
python3 - <<'PYEOF'
import os, sys
BASE = os.path.dirname(os.path.abspath("__file__"))
os.chdir(os.environ.get("SIFO_DIR", "."))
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

# ------------------------------------------------------------
# 6. LITELLM PROXY (PIP + KONFIG)
# ------------------------------------------------------------
log "Menginstal LiteLLM proxy..."
pip install -q "litellm[proxy]" || log "  (LiteLLM gagal terpasang — web tetap jalan tanpa proxy)"

# ------------------------------------------------------------
# 7. LAYANAN SYSTEMD: WEB :7779 & LITELLM :4000
# ------------------------------------------------------------
log "Membuat layanan systemd sifo-super-chat (port $PORT_WEB)..."
$SUDO tee /etc/systemd/system/sifo-super-chat.service >/dev/null <<EOF
[Unit]
Description=SIFO Super Chat (Django + Ollama + SQLite-vec + Git)
After=network.target ollama.service
Wants=ollama.service

[Service]
Type=simple
WorkingDirectory=$DIR
ExecStart=$DIR/venv/bin/python $DIR/manage.py runserver 127.0.0.1:$PORT_WEB
Restart=always
RestartSec=3
User=$(whoami)

[Install]
WantedBy=multi-user.target
EOF

log "Membuat layanan systemd sifo-litellm (port $PORT_LITELLM)..."
$SUDO tee /etc/systemd/system/sifo-litellm.service >/dev/null <<EOF
[Unit]
Description=SIFO LiteLLM Proxy (failover multi-model Ollama)
After=network.target ollama.service
Wants=ollama.service

[Service]
Type=simple
WorkingDirectory=$DIR
ExecStart=$DIR/venv/bin/litellm --config $DIR/deploy/litellm_config.yaml --host 127.0.0.1 --port $PORT_LITELLM
Restart=always
RestartSec=3
User=$(whoami)

[Install]
WantedBy=multi-user.target
EOF

$SUDO systemctl daemon-reload
$SUDO systemctl enable sifo-litellm sifo-super-chat >/dev/null 2>&1 || true
$SUDO systemctl restart sifo-litellm sifo-super-chat || true

# ------------------------------------------------------------
# 8. PERSIAPAN APLIKASI + SELESAI
# ------------------------------------------------------------
log "Migrasi database & skill contoh..."
python3 manage.py migrate -v 0
python3 manage.py shell -c "
from brain_app.skills import buat_skill_contoh
print('skill contoh:', buat_skill_contoh())
" 2>/dev/null || true

echo
log "=============================================================="
log " SIFO SUPER CHAT SIAP! / SIFO SUPER CHAT IS READY!"
log "   Web UI   : http://127.0.0.1:$PORT_WEB"
log "   LiteLLM  : http://127.0.0.1:$PORT_LITELLM/v1"
log "   Cek status / Check status : systemctl status sifo-super-chat sifo-litellm"
log "   Log       : journalctl -u sifo-super-chat -f"
log "   Backup/restore konfig / config backup & restore:"
log "     python3 sistem_tool.py backup | restore | status"
log "     Profil lain / other profiles: python3 sistem_tool.py daftar-profil"
log "=============================================================="
