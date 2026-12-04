#!/bin/bash
# SIFO Super Chat - SMART INTERACTIVE INSTALLER (Fixed Language Logic)
set -e

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

echo "============================================================"
echo "   🦉 SIFO SUPER CHAT - SMART WIZARD (Anti-Timpa)"
echo "============================================================"

# --- 1. PILIH BAHASA (Dikonversi ke id/en untuk sistem_tool) ---
echo ""
echo "[STEP 1] Pilih Bahasa / Choose Language:"
echo "  [1] Bahasa Indonesia"
echo "  [2] English"
while true; do
    read -p "Ketik 1 atau 2: " LANG_NUM
    if [ "$LANG_NUM" = "1" ] || [ "$LANG_NUM" = "2" ]; then break; fi
    echo "❌ Input salah."
done

if [ "$LANG_NUM" = "1" ]; then
    LANG_CODE="id"
else
    LANG_CODE="en"
fi

# --- 2. CEK KOMPONEN SISTEM ---
echo ""
echo "[STEP 2] Memindai sistem Anda..."
if command -v ollama &> /dev/null; then SKIP_OLLAMA="y"; else SKIP_OLLAMA="n"; fi
if [ -d "venv" ]; then SKIP_VENV="y"; else SKIP_VENV="n"; fi

read -p "Install Penuh (y) atau Lanjutkan yang kurang saja (n)? [y/n]: " FULL_INSTALL
FULL_INSTALL=${FULL_INSTALL:-n}
if [ "$FULL_INSTALL" = "y" ]; then SKIP_OLLAMA="n"; SKIP_VENV="n"; fi

# --- 3. EKSEKUSI INSTALASI ---
echo ""
echo "[STEP 3] Dependency Sistem (FFmpeg, dll)..."
sudo apt update
sudo apt install -y python3-venv python3-pip git curl ca-certificates \
    libavcodec-dev libavformat-dev libavutil-dev libswscale-dev \
    libswresample-dev libavfilter-dev libavdevice-dev pkg-config \
    build-essential python3-dev

if [ "$SKIP_OLLAMA" = "n" ]; then
    echo "🔄 Menginstal Ollama..."
    curl -fsSL https://ollama.com/install.sh | sh
else
    echo "⏭️ Ollama sudah ada, dilewati."
fi

echo ""
echo "[STEP 4] Konfigurasi AMAN (Data lama tidak ditimpa)..."
# PERBAIKAN: Menggunakan LANG_CODE (id/en) bukan LANG_NUM (1/2)
python3 sistem_tool.py terapkan --profil sifo-laptop-4gb --mode aman -b $LANG_CODE

if [ "$SKIP_VENV" = "n" ]; then
    echo "🔄 Membuat Virtual Environment..."
    rm -rf venv; python3 -m venv venv
else
    echo "⏭️ Venv sudah ada."
fi

source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# --- 4. DOWNLOAD MODEL SUARA ---
echo ""
echo "[STEP 5] Model Suara (TTS/STT)"
if [ ! -f "models/faster-whisper-small/model.bin" ]; then
    read -p "Download model suara sekarang? (y/n): " DL_VOICE
    if [ "$DL_VOICE" = "y" ]; then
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

# --- 5. FINALISASI ---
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

# --- 6. PESAN SIAP DIGUNAKAN & PETUNJUK ---
clear
echo "=========================================================================="
echo "  🎉 SELAMAT! SIFO SUPER CHAT TELAH SIAP DIGUNAKAN 🎉"
echo "=========================================================================="
echo ""
echo "📍 AKSES APLIKASI:"
echo "   Buka browser Anda dan kunjungi: http://127.0.0.1:7779"
echo "   Atau cari ikon 'SIFO Super Chat' di menu aplikasi Linux Anda."
echo ""
echo "📘 PETUNJUK PENGGUNAAN LENGKAP:"
echo ""
echo "1. 💬 TAB CHAT (Utama)"
echo "   - Ketik pertanyaan untuk berinteraksi dengan AI lokal."
echo "   - Klik ikon 📎 untuk mengunggah dokumen, video, atau audio."
echo "   - AI akan membaca isi file tersebut dan menjawabnya."
echo ""
echo "2. 🔊 FITUR SUARA (TTS & STT)"
echo "   - Klik tombol 🎤 di chat untuk berbicara (Speech-to-Text)."
echo "   - Klik tombol 🔊 pada jawaban AI untuk mendengarkan (Text-to-Speech)."
echo "   - Fitur Karaoke: Teks akan menyala sesuai dengan ucapan AI."
echo ""
echo "3. 🤝 DEBAT AI"
echo "   - Masuk ke tab Debat, pilih 2 model AI atau lebih."
echo "   - Mereka akan berdiskusi satu sama lain tentang topik yang Anda beri."
echo ""
echo "4. 🧩 SKILLS & TERMINAL"
echo "   - Buat skill otomatisasi di tab Skills (Python/Shell/Prompt)."
echo "   - Gunakan Terminal untuk menjalankan perintah Linux langsung dari web."
echo ""
echo "5. ⚙️ JALANKAN MANUAL (Jika diperlukan)"
echo "   cd ~/sifo-super-chat"
echo "   source venv/bin/activate"
echo "   python3 manage.py runserver 127.0.0.1:7779"
echo ""
echo "=========================================================================="
