#!/bin/bash
# SIFO Super Chat - FULL INTERACTIVE INSTALLER (Anti-Error Edition)
set -e

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

echo "============================================================"
echo "   🦉 SIFO SUPER CHAT - WIZARD INSTALASI INTERAKTIF"
echo "============================================================"

# --- LANGKAH 1: PILIH BAHASA (WAJIB INPUT) ---
echo ""
echo "[STEP 1] Pilih Bahasa / Choose Language:"
echo "  1. Bahasa Indonesia"
echo "  2. English"
while true; do
    read -p "Ketik 1 atau 2: " LANG_CHOICE
    if [ "$LANG_CHOICE" = "1" ] || [ "$LANG_CHOICE" = "2" ]; then break; fi
    echo "❌ Input salah! Coba lagi."
done

# --- LANGKAH 2: DEPENDENCY SISTEM (FIX AV & FFMPEG) ---
echo ""
echo "[STEP 2] Menginstal dependency sistem (FFmpeg, Python Dev, dll)..."
sudo apt update
sudo apt install -y python3-venv python3-pip git curl ca-certificates \
    libavcodec-dev libavformat-dev libavutil-dev libswscale-dev \
    libswresample-dev libavfilter-dev libavdevice-dev pkg-config \
    build-essential python3-dev

# --- LANGKAH 3: OLLAMA CHECK ---
echo ""
echo "[STEP 3] Memeriksa Ollama..."
if ! command -v ollama &> /dev/null; then
    echo "Ollama belum terinstall. Mengunduh..."
    curl -fsSL https://ollama.com/install.sh | sh
else
    echo "Ollama sudah terpasang."
fi

# --- LANGKAH 4: KONFIGURASI INTERAKTIF ---
echo ""
echo "[STEP 4] Mode Konfigurasi:"
echo "  1. AMAN (Safe): Pertahankan setting lama, tambahkan yang kurang."
echo "  2. PROFIL (Profile): Timpa semua dengan profil 'sifo-laptop-4gb'."
while true; do
    read -p "Pilih 1 atau 2: " CONF_CHOICE
    if [ "$CONF_CHOICE" = "1" ] || [ "$CONF_CHOICE" = "2" ]; then break; fi
    echo "❌ Input salah!"
done

if [ "$CONF_CHOICE" = "1" ]; then
    python3 sistem_tool.py terapkan --profil sifo-laptop-4gb --mode aman -b $LANG_CHOICE
else
    python3 sistem_tool.py terapkan --profil sifo-laptop-4gb --mode pakai-profil -b $LANG_CHOICE
fi

# --- LANGKAH 5: PYTHON ENVIRONMENT ---
echo ""
echo "[STEP 5] Menyiapkan Virtual Environment..."
if [ ! -d "venv" ]; then python3 -m venv venv; fi
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# --- LANGKAH 6: DOWNLOAD MODEL SUARA (STABIL DENGAN RETRY) ---
echo ""
echo "[STEP 6] Download Model Suara (TTS/STT)..."
read -p "Lanjutkan download model? (y/n): " DL_CONFIRM
if [ "$DL_CONFIRM" = "y" ] || [ "$DL_CONFIRM" = "Y" ]; then
    python3 << 'PYDL'
import os, time
from huggingface_hub import hf_hub_download, snapshot_download
os.makedirs("models", exist_ok=True)
def robust(func, *args, **kwargs):
    for i in range(5):
        try: return func(*args, **kwargs)
        except: time.sleep(5)
try:
    if not os.path.exists("models/id_ID-news_tts-medium.onnx"):
        robust(hf_hub_download, "rhasspy/piper-voices", "id/id_ID/news_tts/medium/id_ID-news_tts-medium.onnx", local_dir="models")
        robust(hf_hub_download, "rhasspy/piper-voices", "id/id_ID/news_tts/medium/id_ID-news_tts-medium.onnx.json", local_dir="models")
    if not os.path.exists("models/faster-whisper-small/model.bin"):
        robust(snapshot_download, "Systran/faster-whisper-small", local_dir="models/faster-whisper-small")
    print("✅ Model selesai!")
except Exception as e: print(f"⚠️ {e}")
PYDL
fi

# --- FINALISASI ---
echo ""
echo "[FINAL] Membuat Shortcut & Migrasi Database..."
python3 manage.py migrate
python3 manage.py shell -c "from brain_app.skills import buat_skill_contoh; buat_skill_contoh()"

sudo tee /usr/share/applications/sifo-super-chat.desktop > /dev/null <<DEOF
[Desktop Entry]
Type=Application
Name=SIFO Super Chat
Exec=bash -c 'cd $DIR && source venv/bin/activate && python3 manage.py runserver 127.0.0.1:7779'
Icon=utilities-terminal
Terminal=true
Categories=Utility;
DEOF

echo "============================================================"
echo "🎉 INSTALASI SELESAI! Buka http://127.0.0.1:7779"
echo "============================================================"
