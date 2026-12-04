#!/bin/bash
set -e
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

# Language Setup
echo "=========================================================="
echo "   🦉 SIFO SUPER CHAT - SMART INSTALLER"
echo "=========================================================="
echo "[1] Select Language:"
echo "    1. Bahasa Indonesia"
echo "    2. English"
read -p "Choice [1/2]: " LNUM
if [ "$LNUM" = "1" ]; then 
    LC="id"; 
    M_DEPS="Menginstal dependency sistem..."; 
    M_OLLAMA="Memeriksa Ollama..."; 
    M_VENV="Menyiapkan Python Environment..."; 
    M_MODEL="Download Model Suara..."; 
    M_DONE="INSTALASI SELESAI!";
else 
    LC="en"; 
    M_DEPS="Installing system dependencies..."; 
    M_OLLAMA="Checking Ollama..."; 
    M_VENV="Setting up Python Environment..."; 
    M_MODEL="Downloading Voice Models..."; 
    M_DONE="INSTALLATION COMPLETE!";
fi

# Smart Detection
echo ""
echo "[STEP 1] System Scan..."
SKIP_OLLAMA="n"; SKIP_VENV="n"
command -v ollama &>/dev/null && SKIP_OLLAMA="y"
[ -d "venv" ] && SKIP_VENV="y"

if [ "$LC" = "id" ]; then
    read -p "Ada komponen terdeteksi. Install ulang semua (y) atau lanjutkan yang kurang saja (n)? [y/n]: " FULL
else
    read -p "Components detected. Reinstall all (y) or skip existing (n)? [y/n]: " FULL
fi
[ "$FULL" = "y" ] && SKIP_OLLAMA="n" && SKIP_VENV="n"

# Execution
echo ""
echo "[STEP 2] $M_DEPS"
sudo apt update && sudo apt install -y python3-venv python3-pip git curl libavcodec-dev libavformat-dev libavutil-dev libswscale-dev libswresample-dev libavfilter-dev libavdevice-dev pkg-config build-essential python3-dev

echo ""
echo "[STEP 3] $M_OLLAMA"
if [ "$SKIP_OLLAMA" = "n" ]; then
    curl -fsSL https://ollama.com/install.sh | sh
else
    echo "✅ Ollama skipped (already installed)."
fi

echo ""
echo "[STEP 4] Configuration (Safe Mode)..."
python3 sistem_tool.py terapkan --profil sifo-laptop-4gb --mode aman -b $LC

echo ""
echo "[STEP 5] $M_VENV"
if [ "$SKIP_VENV" = "n" ]; then rm -rf venv; python3 -m venv venv; fi
source venv/bin/activate
pip install --upgrade pip && pip install -r requirements.txt

echo ""
echo "[STEP 6] $M_MODEL"
if [ ! -f "models/faster-whisper-small/model.bin" ]; then
    if [ "$LC" = "id" ]; then read -p "Download model suara sekarang? (y/n): " DL; else read -p "Download voice models now? (y/n): " DL; fi
    if [ "$DL" = "y" ]; then
        python3 -c "
import os, time
from huggingface_hub import hf_hub_download, snapshot_download
os.makedirs('models', exist_ok=True)
def robust(func, *a, **k):
    for i in range(5):
        try: return func(*a, **k)
        except: time.sleep(5)
try:
    if not os.path.exists('models/id_ID-news_tts-medium.onnx'):
        robust(hf_hub_download, 'rhasspy/piper-voices', 'id/id_ID/news_tts/medium/id_ID-news_tts-medium.onnx', local_dir='models')
        robust(hf_hub_download, 'rhasspy/piper-voices', 'id/id_ID/news_tts/medium/id_ID-news_tts-medium.onnx.json', local_dir='models')
    if not os.path.exists('models/faster-whisper-small/model.bin'):
        robust(snapshot_download, 'Systran/faster-whisper-small', local_dir='models/faster-whisper-small')
    print('✅ Models Ready!')
except Exception as e: print(f'⚠️ {e}')
"
    fi
else
    echo "✅ Voice models already complete."
fi

# Finalize & Auto-Kill Old Process
echo ""
echo "[FINAL] Cleaning up & Starting Services..."
sudo fuser -k 7779/tcp 2>/dev/null || true # Kill old process
python3 manage.py migrate
python3 manage.py shell -c "from brain_app.skills import buat_skill_contoh; buat_skill_contoh()"

sudo tee /etc/systemd/system/sifo-super-chat.service > /dev/null <<SEOF
[Unit]
Description=SIFO Super Chat AI
After=network.target ollama.service sifo-litellm.service
Requires=ollama.service sifo-litellm.service

[Service]
Type=simple
User=$USER
WorkingDirectory=$DIR
ExecStart=$DIR/venv/bin/python3 manage.py runserver 127.0.0.1:7779
Restart=on-failure

[Install]
WantedBy=multi-user.target
SEOF

sudo systemctl daemon-reload
sudo systemctl enable --now sifo-super-chat

sudo tee /usr/share/applications/sifo-super-chat.desktop > /dev/null <<DEOF
[Desktop Entry]
Type=Application
Name=SIFO Super Chat
Exec=xdg-open http://127.0.0.1:7779
Icon=utilities-terminal
Terminal=false
Categories=Utility;
DEOF

echo "=========================================================="
echo "🎉 $M_DONE"
echo "Access: http://127.0.0.1:7779"
echo "=========================================================="
