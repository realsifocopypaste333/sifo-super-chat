#!/bin/bash
set -e
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"
echo "🦉 SIFO Auto-Installer Ultimate..."

# Fix Permission & Deps
sudo chown -R $USER:$USER . 2>/dev/null || true
sudo apt update && sudo apt install -y python3-venv python3-pip git curl ca-certificates \
    libavcodec-dev libavformat-dev libavutil-dev libswscale-dev \
    libswresample-dev libavfilter-dev libavdevice-dev pkg-config \
    build-essential python3-dev

# Venv & Libs
if [ ! -d "venv" ]; then python3 -m venv venv; fi
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# Ollama
if ! command -v ollama &> /dev/null; then curl -fsSL https://ollama.com/install.sh | sh; fi
ollama pull nomic-embed-text

# Download Models (Stable Retry)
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
    print("✅ Models Ready.")
except Exception as e: print(f"⚠️ {e}")
PYDL

# Finalize
python3 manage.py migrate
python3 manage.py shell -c "from brain_app.skills import buat_skill_contoh; buat_skill_contoh()"

# Shortcut
sudo tee /usr/share/applications/sifo-super-chat.desktop > /dev/null <<EOF
[Desktop Entry]
Type=Application
Name=SIFO Super Chat
Exec=bash -c 'cd $DIR && source venv/bin/activate && python3 manage.py runserver 127.0.0.1:7779'
Icon=utilities-terminal
Terminal=true
Categories=Utility;
EOF
echo "🎉 SELESAI!"
