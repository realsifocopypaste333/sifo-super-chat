#!/bin/bash
set -e
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

echo "🦉 SIFO SUPER CHAT - SMART INTERACTIVE INSTALLER"
echo "================================================="

# 1. Language Selection
echo "[1] Pilih Bahasa:"
echo "  1. Indonesia | 2. English"
read -p "Pilihan: " LNUM
if [ "$LNUM" = "1" ]; then LC="id"; else LC="en"; fi

# 2. Smart Detection
echo "[2] Memindai sistem..."
SKIP_OLLAMA="n"; SKIP_VENV="n"
command -v ollama &>/dev/null && SKIP_OLLAMA="y"
[ -d "venv" ] && SKIP_VENV="y"

read -p "Install Penuh (y) atau Lanjutkan yg kurang (n)? [y/n]: " FULL
[ "$FULL" = "y" ] && SKIP_OLLAMA="n" && SKIP_VENV="n"

# 3. System Deps
echo "[3] Dependency Sistem..."
sudo apt update && sudo apt install -y python3-venv python3-pip git curl libavcodec-dev libavformat-dev libavutil-dev libswscale-dev libswresample-dev libavfilter-dev libavdevice-dev pkg-config build-essential python3-dev

# 4. Ollama
[ "$SKIP_OLLAMA" = "n" ] && curl -fsSL https://ollama.com/install.sh | sh

# 5. Config Aman
echo "[4] Konfigurasi Aman..."
python3 sistem_tool.py terapkan --profil sifo-laptop-4gb --mode aman -b $LC

# 6. Venv & Libs
if [ "$SKIP_VENV" = "n" ]; then rm -rf venv; python3 -m venv venv; fi
source venv/bin/activate
pip install --upgrade pip && pip install -r requirements.txt

# 7. Models (Stable Retry)
echo "[5] Model Suara..."
if [ ! -f "models/faster-whisper-small/model.bin" ]; then
    read -p "Download model suara? (y/n): " DL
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
    print('✅ Model Selesai!')
except Exception as e: print(f'⚠️ {e}')
"
    fi
fi

# 8. Finalize
# Auto-Kill Process Lama di Port 7779
echo "[CHECK] Membersihkan process lama di port 7779..."
sudo fuser -k 7779/tcp 2>/dev/null || true
python3 manage.py migrate
python3 manage.py shell -c "from brain_app.skills import buat_skill_contoh; buat_skill_contoh()"

# 9. Create Services with KILL-SWITCH (DependsOn)
echo "[6] Membuat Service Systemd (Auto-Mati jika Ollama/LiteLLM mati)..."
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

# 10. Shortcut
sudo tee /usr/share/applications/sifo-super-chat.desktop > /dev/null <<DEOF
[Desktop Entry]
Type=Application
Name=SIFO Super Chat
Exec=xdg-open http://127.0.0.1:7779
Icon=utilities-terminal
Terminal=false
Categories=Utility;
DEOF

echo "🎉 SELESAI! Buka http://127.0.0.1:7779"
