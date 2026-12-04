#!/bin/bash
# SIFO Super Chat - SMART INTERACTIVE INSTALLER (Non-Destructive)
set -e

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

echo "============================================================"
echo "   🦉 SIFO SUPER CHAT - SMART WIZARD (Anti-Timpa)"
echo "============================================================"

# --- 1. PILIH BAHASA ---
echo ""
echo "[STEP 1] Pilih Bahasa / Choose Language:"
echo "  [1] Bahasa Indonesia"
echo "  [2] English"
while true; do
    read -p "Ketik 1 atau 2: " LANG_CHOICE
    if [ "$LANG_CHOICE" = "1" ] || [ "$LANG_CHOICE" = "2" ]; then break; fi
    echo "❌ Input salah."
done

# --- 2. CEK KOMPONEN SISTEM (SMART DETECTION) ---
echo ""
echo "[STEP 2] Memindai sistem Anda..."

# Cek Ollama
if command -v ollama &> /dev/null; then
    echo "✅ Ollama: Sudah terpasang."
    SKIP_OLLAMA="y"
else
    echo "❌ Ollama: Belum terpasang."
    SKIP_OLLAMA="n"
fi

# Cek Venv
if [ -d "venv" ] && [ -f "venv/bin/activate" ]; then
    echo "✅ Python Venv: Sudah ada."
    SKIP_VENV="y"
else
    echo "❌ Python Venv: Belum ada."
    SKIP_VENV="n"
fi

# Tanya User: Install Ulang atau Lanjut?
echo ""
echo "Apakah Anda ingin menginstal ulang komponen yang sudah ada?"
echo "(Pilih 'n' untuk melewatkan yang sudah terpasang agar lebih cepat)"
read -p "Install Penuh (y) atau Lanjutkan yang kurang saja (n)? [y/n]: " FULL_INSTALL
FULL_INSTALL=${FULL_INSTALL:-n}

if [ "$FULL_INSTALL" = "y" ]; then
    SKIP_OLLAMA="n"
    SKIP_VENV="n"
fi

# --- 3. EKSEKUSI INSTALASI BERDASARKAN KEPUTUSAN ---

# A. Dependency Sistem (Selalu cek update)
echo ""
echo "[STEP 3] Memastikan dependency sistem (FFmpeg, dll)..."
sudo apt update
sudo apt install -y python3-venv python3-pip git curl ca-certificates \
    libavcodec-dev libavformat-dev libavutil-dev libswscale-dev \
    libswresample-dev libavfilter-dev libavdevice-dev pkg-config \
    build-essential python3-dev

# B. Ollama
if [ "$SKIP_OLLAMA" = "n" ]; then
    echo "🔄 Menginstal/Memperbarui Ollama..."
    curl -fsSL https://ollama.com/install.sh | sh
else
    echo "⏭️ Melewati instalasi Ollama (sudah ada)."
fi

# C. Konfigurasi Aman (Tidak Menimpa Data Lama)
echo ""
echo "[STEP 4] Menerapkan konfigurasi AMAN (Data lama aman)..."
python3 sistem_tool.py terapkan --profil sifo-laptop-4gb --mode aman -b $LANG_CHOICE

# D. Python Environment
if [ "$SKIP_VENV" = "n" ]; then
    echo "🔄 Membuat Virtual Environment baru..."
    rm -rf venv
    python3 -m venv venv
else
    echo "⏭️ Menggunakan Venv yang sudah ada."
fi

source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# E. Download Model Suara (Stabil & Opsional)
echo ""
echo "[STEP 5] Model Suara (TTS/STT)"
if [ ! -f "models/faster-whisper-small/model.bin" ]; then
    read -p "Model suara belum lengkap. Download sekarang? (y/n): " DL_VOICE
    if [ "$DL_VOICE" = "y" ] || [ "$DL_VOICE" = "Y" ]; then
        echo "📥 Downloading with Auto-Retry..."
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
else
    echo "✅ Model suara sudah lengkap."
fi

# --- 4. FINALISASI ---
echo ""
echo "[FINAL] Migrasi Database & Shortcut..."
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
echo "🎉 SELESAI! Aplikasi siap digunakan."
echo "Buka http://127.0.0.1:7779"
echo "============================================================"
