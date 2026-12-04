#!/bin/bash
set -e
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUN_USER="${SUDO_USER:-${USER:-$(id -un)}}"
RUN_GROUP="$(id -gn "$RUN_USER" 2>/dev/null || id -gn)"
SUDO=""
[ "$(id -u)" -eq 0 ] || SUDO="sudo"
run_as_app_user() {
  if [ "$(id -un)" = "$RUN_USER" ]; then "$@"; else sudo -u "$RUN_USER" -- "$@"; fi
}
cd "$DIR"

echo "🦉 SIFO SUPER CHAT - SMART INSTALLER (Anti-Zombie Edition)"
echo "=========================================================="

# Language Setup
echo "[1] Select Language:"
echo "    1. Bahasa Indonesia"
echo "    2. English"
read -p "Choice [1/2]: " LNUM
if [ "$LNUM" = "1" ]; then 
    LC="id"; M_DEPS="Menginstal dependency..."; M_DONE="SELESAI!";
else 
    LC="en"; M_DEPS="Installing dependencies..."; M_DONE="COMPLETE!";
fi

# Smart Detection
echo ""
echo "[STEP 1] System Scan..."
SKIP_OLLAMA="n"; SKIP_VENV="n"
command -v ollama &>/dev/null && SKIP_OLLAMA="y"
[ -d "venv" ] && SKIP_VENV="y"

if [ "$LC" = "id" ]; then
    read -p "Komponen terdeteksi. Install ulang semua (y) atau lanjutkan yang kurang (n)? [y/n]: " FULL
else
    read -p "Components detected. Reinstall all (y) or skip existing (n)? [y/n]: " FULL
fi
[ "$FULL" = "y" ] && SKIP_OLLAMA="n" && SKIP_VENV="n"

# Execution
echo ""
echo "[STEP 2] $M_DEPS"
$SUDO apt update && $SUDO apt install -y python3-venv python3-pip git curl mesa-vulkan-drivers vulkan-tools libavcodec-dev libavformat-dev libavutil-dev libswscale-dev libswresample-dev libavfilter-dev libavdevice-dev pkg-config build-essential python3-dev

echo ""
echo "[STEP 3] Ollama..."
if [ "$SKIP_OLLAMA" = "n" ]; then curl -fsSL https://ollama.com/install.sh | sh; fi

echo ""
echo "[STEP 4] Deteksi Mesa Vulkan / CPU..."
BACKEND_INFO="$(python3 "$DIR/sifo-vulkan-detect.py" --format shell)"
printf '%s\n' "$BACKEND_INFO"
if printf '%s\n' "$BACKEND_INFO" | grep -qx 'SIFO_BACKEND=vulkan'; then
  SIFO_PROFILE="sifo-laptop-4gb"
  echo "Mesa Vulkan terdeteksi; backend GPU Vulkan diprioritaskan."
else
  SIFO_PROFILE="sifo-default"
  echo "Mesa Vulkan tidak terdeteksi; memakai CPU. CUDA dan ROCm tidak digunakan."
fi
python3 sistem_tool.py terapkan --profil "$SIFO_PROFILE" --mode aman -b "$LC"
# Apply only SIFO's backend selection in a dedicated drop-in. Preserve other
# Ollama overrides and back them up before replacing this SIFO-owned file.
if command -v systemctl >/dev/null 2>&1 && systemctl list-unit-files ollama.service >/dev/null 2>&1; then
  OLLAMA_DROPIN_DIR="/etc/systemd/system/ollama.service.d"
  OLLAMA_BACKEND_DROPIN="$OLLAMA_DROPIN_DIR/90-sifo-backend.conf"
  $SUDO install -d -m 0755 "$OLLAMA_DROPIN_DIR"
  if $SUDO test -f "$OLLAMA_BACKEND_DROPIN"; then
    $SUDO cp -a "$OLLAMA_BACKEND_DROPIN" "$OLLAMA_BACKEND_DROPIN.backup.$(date +%Y%m%d-%H%M%S)"
  fi
  if [ "$SIFO_PROFILE" = "sifo-laptop-4gb" ]; then
    printf '[Service]\\nEnvironment="OLLAMA_VULKAN=1"\\nEnvironment="GGML_VK_VISIBLE_DEVICES="\\n' | $SUDO tee "$OLLAMA_BACKEND_DROPIN" >/dev/null
  else
    printf '[Service]\\nEnvironment="OLLAMA_VULKAN=0"\\nEnvironment="GGML_VK_VISIBLE_DEVICES=-1"\\n' | $SUDO tee "$OLLAMA_BACKEND_DROPIN" >/dev/null
  fi
  $SUDO chmod 0644 "$OLLAMA_BACKEND_DROPIN"
  $SUDO systemctl daemon-reload
  $SUDO systemctl restart ollama
  echo "Backend Ollama SIFO diterapkan; override lain tetap dipertahankan."
else
  echo "systemd/Ollama service tidak terdeteksi; backend perlu dikonfigurasi manual."
fi

# Keep private runtime configuration outside Git. Never overwrite an existing .env.
if [ ! -f .env ]; then
  cp .env.example .env
  chmod 600 .env
fi
if [ "$(id -un)" != "$RUN_USER" ]; then chown "$RUN_USER:$RUN_GROUP" .env; fi
chmod 600 .env

# Configure explicit LAN hostnames/IPs; never use ALLOWED_HOSTS="*" by default.
echo ""
echo "[LAN] Masukkan IP/hostname server yang akan dipakai klien di jaringan lokal."
read -r -p "Contoh 192.168.1.10 atau sifo.home (pisahkan koma): " LAN_HOSTS
if [ -z "${LAN_HOSTS//[[:space:]]/}" ]; then
  echo "IP/hostname LAN wajib diisi agar akses jaringan dapat dikonfigurasi."
  exit 1
fi
SIFO_LAN_HOSTS="$LAN_HOSTS" python3 - <<'PYLAN'
import os, re, secrets
from pathlib import Path
env_path = Path(".env")
hosts = [item.strip() for item in os.environ["SIFO_LAN_HOSTS"].split(",") if item.strip()]
if not hosts or any(not re.fullmatch(r"[A-Za-z0-9.-]+", host) for host in hosts):
    raise SystemExit("Host tidak valid. Gunakan IP IPv4 atau hostname tanpa skema/port.")
values = {}
for line in env_path.read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.lstrip().startswith("#"):
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
allowed = [x for x in values.get("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",") if x]
trusted = [x for x in values.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if x]
for host in hosts:
    if host not in allowed: allowed.append(host)
    origin = f"http://{host}:7779"
    if origin not in trusted: trusted.append(origin)
values["DJANGO_ALLOWED_HOSTS"] = ",".join(allowed)
values["DJANGO_CSRF_TRUSTED_ORIGINS"] = ",".join(trusted)
values["DJANGO_DEBUG"] = "0"
if not values.get("DJANGO_SECRET_KEY"):
    values["DJANGO_SECRET_KEY"] = secrets.token_urlsafe(64)
lines = [line for line in env_path.read_text(encoding="utf-8").splitlines()
         if not (line.split("=",1)[0].strip() in {
             "DJANGO_ALLOWED_HOSTS","DJANGO_CSRF_TRUSTED_ORIGINS","DJANGO_DEBUG","DJANGO_SECRET_KEY"
         } and "=" in line and not line.lstrip().startswith("#"))]
lines += [f"{key}={values[key]}" for key in (
    "DJANGO_ALLOWED_HOSTS","DJANGO_CSRF_TRUSTED_ORIGINS","DJANGO_DEBUG","DJANGO_SECRET_KEY"
)]
env_path.write_text("\\n".join(lines) + "\\n", encoding="utf-8")
print("LAN host allowlist and persistent Django secret configured.")
PYLAN
chmod 600 .env

read -r -p "Subnet LAN untuk membatasi firewall (mis. 192.168.1.0/24, kosong untuk lewati): " LAN_CIDR
if [ -n "$LAN_CIDR" ]; then
  SIFO_LAN_CIDR="$LAN_CIDR" python3 - <<'PYCIDR'
import ipaddress, os
ipaddress.ip_network(os.environ["SIFO_LAN_CIDR"], strict=False)
PYCIDR
  if command -v ufw >/dev/null 2>&1 && $SUDO ufw status | grep -q "Status: active"; then
    $SUDO ufw allow from "$LAN_CIDR" to any port 7779 proto tcp
    echo "Firewall UFW: port 7779 hanya dibuka untuk $LAN_CIDR."
  else
    echo "Firewall tidak dikelola UFW aktif. Terapkan aturan LAN: ufw allow from $LAN_CIDR to any port 7779 proto tcp"
  fi
fi

mkdir -p vaults models run
if [ "$(id -un)" != "$RUN_USER" ]; then
  chown "$RUN_USER:$RUN_GROUP" "$DIR"
  chown "$RUN_USER:$RUN_GROUP" .env brain_config.json
  chown -R "$RUN_USER:$RUN_GROUP" vaults models run
fi
# The local LiteLLM proxy must require a private key; use the same key in the
# Django provider and LiteLLM master-key configuration.
if ! grep -q '^LITELLM_API_KEY=.' .env; then
  LITELLM_KEY="sk-sifo-$(python3 -c 'import secrets; print(secrets.token_urlsafe(36))')"
  if grep -q '^LITELLM_API_KEY=' .env; then
    sed -i "s|^LITELLM_API_KEY=.*|LITELLM_API_KEY=$LITELLM_KEY|" .env
  else
    printf '\nLITELLM_API_KEY=%s\n' "$LITELLM_KEY" >> .env
  fi
  chmod 600 .env
fi

echo ""
echo "[STEP 5] Python Env..."
if [ "$SKIP_VENV" = "n" ]; then rm -rf venv; python3 -m venv venv; fi
source venv/bin/activate
pip install --upgrade pip && pip install -r requirements.txt

# Optional offline voice assets; Whisper small is a large download.
read -r -p "Unduh model suara offline Piper ID/EN + Whisper small (~500 MB)? [y/N] " DL_VOICE || DL_VOICE="n"
if [[ "$DL_VOICE" =~ ^[Yy]$ ]]; then
  run_as_app_user "$DIR/venv/bin/python3" - <<'PYVOICE' || echo "Unduhan voice gagal; TTS/STT dapat dipasang ulang nanti."
import os
from huggingface_hub import hf_hub_download, snapshot_download
root = os.path.join(os.getcwd(), "models")
os.makedirs(root, exist_ok=True)
assets = [
    ("rhasspy/piper-voices", "id/id_ID/news_tts/medium/id_ID-news_tts-medium.onnx", "id_ID-news_tts-medium.onnx"),
    ("rhasspy/piper-voices", "id/id_ID/news_tts/medium/id_ID-news_tts-medium.onnx.json", "id_ID-news_tts-medium.onnx.json"),
    ("rhasspy/piper-voices", "en/en_US/lessac/medium/en_US-lessac-medium.onnx", "en_US-lessac-medium.onnx"),
    ("rhasspy/piper-voices", "en/en_US/lessac/medium/en_US-lessac-medium.onnx.json", "en_US-lessac-medium.onnx.json"),
]
for repo, filename, target in assets:
    destination = os.path.join(root, target)
    if not os.path.exists(destination):
        cached = hf_hub_download(repo_id=repo, filename=filename)
        import shutil
        shutil.copy2(cached, destination)
whisper = os.path.join(root, "faster-whisper-small")
if not os.path.exists(os.path.join(whisper, "model.bin")):
    snapshot_download(repo_id="Systran/faster-whisper-small", local_dir=whisper)
print("Voice assets ready")
PYVOICE
fi

echo ""
echo "[STEP 6] Voice Models..."
if [ ! -f "models/faster-whisper-small/model.bin" ]; then
    if [ "$LC" = "id" ]; then read -p "Download model suara? (y/n): " DL; else read -p "Download voice models? (y/n): " DL; fi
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
fi

# Finalize & Anti-Zombie Logic
echo ""
echo "[FINAL] Cleaning Zombies & Starting Services..."
# Kill old processes brutally
$SUDO fuser -k 7779/tcp 2>/dev/null || true
$SUDO systemctl stop sifo-super-chat sifo-litellm ollama 2>/dev/null || true
sleep 2

# Create Clean Services
$SUDO tee /etc/systemd/system/sifo-litellm.service > /dev/null <<SEOF
[Unit]
Description=SIFO LiteLLM Proxy
After=network.target ollama.service
Wants=ollama.service

[Service]
Type=simple
User=$RUN_USER
Group=$RUN_GROUP
WorkingDirectory=$DIR
EnvironmentFile=-$DIR/.env
ExecStart=$DIR/venv/bin/litellm --config $DIR/deploy/litellm_config.yaml --host 127.0.0.1 --port 4000
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
SEOF

$SUDO tee /etc/systemd/system/sifo-super-chat.service > /dev/null <<SEOF
[Unit]
Description=SIFO Super Chat AI
After=network.target ollama.service sifo-litellm.service
Requires=ollama.service sifo-litellm.service

[Service]
Type=simple
User=$RUN_USER
Group=$RUN_GROUP
WorkingDirectory=$DIR
EnvironmentFile=-$DIR/.env
Environment=SIFO_ALLOW_SHUTDOWN=1
ExecStart=$DIR/venv/bin/gunicorn --workers 2 --worker-class gthread --threads 4 --timeout 180 --bind 0.0.0.0:7779 --access-logfile - --error-logfile - core_project.wsgi:application
Restart=on-failure
RestartSec=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
SEOF

$SUDO systemctl daemon-reload
$SUDO systemctl enable ollama sifo-litellm sifo-super-chat
$SUDO systemctl restart ollama
sleep 3
# Embedding model is mandatory for the Git/SQLite semantic memory pipeline.
run_as_app_user ollama pull nomic-embed-text || { echo "GAGAL mengunduh nomic-embed-text; vector memory belum siap."; }
# Pull the currently selected local model if configured; failure does not block web startup.
SELECTED_MODEL="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("model", ""))' 2>/dev/null || true)"
if [ -n "$SELECTED_MODEL" ]; then run_as_app_user ollama pull "$SELECTED_MODEL" || true; fi

# Initialize Django and SIFO's raw SQLite/Git storage as the service account.
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" migrate --noinput
HAS_STAFF="$(run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from django.contrib.auth import get_user_model; print('yes' if get_user_model().objects.filter(is_staff=True).exists() else 'no')" | tail -n 1)"
if [ "$HAS_STAFF" != "yes" ]; then
  echo "Buat akun administrator SIFO. Akun ini dapat membuat akun pengguna LAN lain."
  run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" createsuperuser
fi
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from brain_app.skills import buat_skill_contoh; print('skill contoh:', buat_skill_contoh())"
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_orchestrator check
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_orchestrator sync

$SUDO systemctl restart sifo-litellm
$SUDO systemctl restart sifo-super-chat
sleep 3
HTTP_STATUS="$(curl -sS -o /dev/null -w '%{http_code}' http://127.0.0.1:7779/ || true)"
if [ "$HTTP_STATUS" != "200" ] && [ "$HTTP_STATUS" != "302" ]; then
  echo "Web UI belum merespons. Periksa: $SUDO journalctl -u sifo-super-chat -n 100 --no-pager"
else
  echo "SIFO Web UI merespons (HTTP $HTTP_STATUS)."
echo "Akses LAN: http://<IP-SERVER-LAN>:7779 (login wajib)."
echo "Buat akun pengguna tambahan melalui /admin/ setelah login administrator."
fi

# Shortcut
$SUDO tee /usr/share/applications/sifo-super-chat.desktop > /dev/null <<DEOF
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
echo "Local access: http://127.0.0.1:7779"
echo "LAN access: http://<IP-SERVER-LAN>:7779"
echo "Create/manage users at: http://<IP-SERVER-LAN>:7779/admin/"
echo "To stop everything safely: $SUDO systemctl stop sifo-super-chat"
echo "=========================================================="
