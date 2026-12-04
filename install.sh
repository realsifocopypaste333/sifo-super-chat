#!/bin/bash
set -Eeuo pipefail
trap 'code=$?; echo "[ERROR] Installer berhenti pada baris $LINENO (exit $code). Periksa pesan di atas; konfigurasi/data lama tidak sengaja dihapus." >&2; exit "$code"' ERR
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUN_USER="${SUDO_USER:-${USER:-$(id -un)}}"
RUN_GROUP="$(id -gn "$RUN_USER" 2>/dev/null || id -gn)"
SUDO=""
[ "$(id -u)" -eq 0 ] || SUDO="sudo"
run_as_app_user() {
  if [ "$(id -un)" = "$RUN_USER" ]; then "$@"; else sudo -u "$RUN_USER" -- "$@"; fi
}
cd "$DIR"

for arg in "$@"; do
  if [ "$arg" = "--help" ] || [ "$arg" = "-h" ]; then
    echo "Usage: sudo bash install.sh [--lang=id|--lang=en] [--skip-voice] [--skip-ollama-install]"
    echo "Interactive setup for Debian/Ubuntu. Existing .env and virtualenv are preserved."
    exit 0
  fi
done

# Installer requires an interactive terminal because it configures LAN access and
# creates the first administrator account. Fail clearly instead of hanging in CI.
if [ ! -t 0 ]; then
  echo "Installer membutuhkan terminal interaktif. Jalankan: sudo bash install.sh" >&2
  exit 2
fi
if [ "$(id -u)" -ne 0 ] && ! command -v sudo >/dev/null 2>&1; then
  echo "Jalankan sebagai root atau pasang sudo terlebih dahulu." >&2
  exit 2
fi
# Repair only the SIFO-owned sudoers fragment left by older broken installers.
# Keep a timestamped copy for diagnosis; never touch unrelated sudoers files.
SUDOERS_FILE="/etc/sudoers.d/sifo-system-stop"
if $SUDO test -f "$SUDOERS_FILE"; then
  if ! $SUDO visudo -cf "$SUDOERS_FILE" >/dev/null 2>&1; then
    $SUDO cp -a "$SUDOERS_FILE" "$SUDOERS_FILE.invalid-backup.$(date +%Y%m%d-%H%M%S)"
    $SUDO rm -f "$SUDOERS_FILE"
    echo "Aturan sudoers SIFO lama rusak dipindahkan ke backup; akan dibuat ulang dengan validasi."
  fi
fi
if ! command -v apt-get >/dev/null 2>&1; then
  echo "Installer ini ditujukan untuk Debian/Ubuntu berbasis APT." >&2
  exit 2
fi

echo "🦉 SIFO SUPER CHAT — SAFE INTERACTIVE INSTALLER"
echo "=========================================================="

LC="\${SIFO_LANG:-}"
SKIP_VOICE_DOWNLOAD=0
SKIP_OLLAMA_INSTALL=0
for arg in "$@"; do
  case "$arg" in
    --lang=id) LC=id ;;
    --lang=en) LC=en ;;
    --skip-voice) SKIP_VOICE_DOWNLOAD=1 ;;
    --skip-ollama-install) SKIP_OLLAMA_INSTALL=1 ;;
    --help|-h)
      echo "Usage: sudo bash install.sh [--lang=id|--lang=en] [--skip-voice] [--skip-ollama-install]"
      echo "Interactive setup; existing .env and virtualenv are preserved."
      exit 0 ;;
    *) echo "Opsi tidak dikenal: $arg" >&2; exit 2 ;;
  esac
done
if [ "$LC" != "id" ] && [ "$LC" != "en" ]; then
  echo "[1] Pilih bahasa / Select language:"
  echo "    1. Bahasa Indonesia"
  echo "    2. English"
  read -r -p "Pilihan / Choice [1/2]: " LNUM
  if [ "\${LNUM:-1}" = "2" ]; then LC=en; else LC=id; fi
fi
if [ "$LC" = "id" ]; then M_DEPS="Menginstal dependency..."; M_DONE="SELESAI!"; else M_DEPS="Installing dependencies..."; M_DONE="COMPLETE!"; fi

# Smart Detection
echo ""
echo "[STEP 1] System Scan..."
SKIP_OLLAMA="n"
command -v ollama >/dev/null 2>&1 && SKIP_OLLAMA="y"
if [ "$SKIP_OLLAMA_INSTALL" = "1" ]; then
  command -v ollama >/dev/null 2>&1 || { echo "Ollama tidak ditemukan; hapus --skip-ollama-install atau pasang Ollama terlebih dahulu." >&2; exit 2; }
  SKIP_OLLAMA="y"
fi
if [ "$LC" = "id" ]; then
  read -r -p "Ollama terdeteksi. Instal ulang Ollama? [y/N]: " FULL
else
  read -r -p "Ollama detected. Reinstall Ollama? [y/N]: " FULL
fi
[[ "\${FULL:-n}" =~ ^[Yy]$ ]] && SKIP_OLLAMA="n"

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
    printf '[Service]\nEnvironment="OLLAMA_VULKAN=1"\nEnvironment="GGML_VK_VISIBLE_DEVICES="\n' | $SUDO tee "$OLLAMA_BACKEND_DROPIN" >/dev/null
  else
    printf '[Service]\nEnvironment="OLLAMA_VULKAN=0"\nEnvironment="GGML_VK_VISIBLE_DEVICES=-1"\n' | $SUDO tee "$OLLAMA_BACKEND_DROPIN" >/dev/null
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
else
  cp -a .env ".env.backup.$(date +%Y%m%d-%H%M%S)"
  echo "Backup .env lama dibuat sebelum konfigurasi diperbarui."
fi
if [ "$(id -un)" != "$RUN_USER" ]; then chown "$RUN_USER:$RUN_GROUP" .env; fi
chmod 600 .env

# LAN hostnames/IPs are optional. Empty input keeps the secure local defaults.
echo ""
echo "[LAN] Akses lokal otomatis aktif: http://127.0.0.1:7779"
echo "Opsional: isi IP/hostname LAN hanya jika aplikasi akan diakses dari perangkat lain."
read -r -p "IP/hostname LAN (contoh 192.168.1.10 atau sifo.home, kosong = lokal saja): " LAN_HOSTS
SIFO_LAN_HOSTS="$LAN_HOSTS" python3 - <<'PYLAN'
import os, re, secrets
from pathlib import Path
env_path = Path(".env")
raw_hosts = os.environ.get("SIFO_LAN_HOSTS", "").strip()
hosts = [item.strip() for item in raw_hosts.split(",") if item.strip()]
if any(not re.fullmatch(r"[A-Za-z0-9.-]+", host) for host in hosts):
    raise SystemExit("Host tidak valid. Gunakan IP IPv4 atau hostname tanpa skema/port.")
values = {}
for line in env_path.read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.lstrip().startswith("#"):
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
allowed = [x.strip() for x in values.get("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",") if x.strip()]
trusted = [x.strip() for x in values.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if x.strip()]
for host in hosts:
    if host not in allowed: allowed.append(host)
    origin = f"http://{host}:7779"
    if origin not in trusted: trusted.append(origin)
values["DJANGO_ALLOWED_HOSTS"] = ",".join(allowed or ["127.0.0.1", "localhost"])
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
env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("Localhost defaults configured; optional LAN hosts added." if hosts else "Local-only mode configured; no LAN IP required.")
PYLAN
chmod 600 .env

# Bind loopback by default; expose on LAN only when an optional LAN host was supplied.
WEB_BIND_HOST="127.0.0.1"
if [ -n "${LAN_HOSTS//[[:space:]]/}" ]; then WEB_BIND_HOST="0.0.0.0"; fi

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
if [ ! -x "venv/bin/python3" ]; then
  python3 -m venv venv
else
  echo "Virtualenv ditemukan; dipertahankan dan dependency akan diperbarui."
  python3 -m venv --upgrade venv
fi
source venv/bin/activate
pip install --upgrade pip && pip install -r requirements.txt

# Optional offline voice assets; Whisper small is a large download.
DL_VOICE="n"
if [ "$SKIP_VOICE_DOWNLOAD" = "0" ]; then
  read -r -p "Unduh model Piper ID/EN + Whisper small (sekitar 500 MB)? [y/N] " DL_VOICE || DL_VOICE="n"
fi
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

# Voice assets are handled by the single optional download step above.
# The app remains usable without TTS/STT models; install additional voices later
# by placing Piper ONNX + ONNX JSON pairs under models/ and registering them in Voice Studio.

# Finalize safely: stop only SIFO-owned units. Never kill an unknown process
# bound to port 7779 and never stop Ollama just to install the web application.
echo ""
echo "[FINAL] Preparing SIFO services..."
$SUDO systemctl stop sifo-super-chat.service sifo-litellm.service 2>/dev/null || true
sleep 1

# Back up existing SIFO-owned unit files before replacing them.
for unit in sifo-litellm.service sifo-super-chat.service; do
  if $SUDO test -f "/etc/systemd/system/$unit"; then
    $SUDO cp -a "/etc/systemd/system/$unit" "/etc/systemd/system/$unit.backup.$(date +%Y%m%d-%H%M%S)"
  fi
done

# Install a narrowly-scoped root helper for the administrator's
# "stop all services" button. The web service account may execute this
# one fixed helper only; no arbitrary systemctl command is granted.
$SUDO install -o root -g root -m 0755 "$DIR/sifo-system-stop.sh" /usr/local/sbin/sifo-system-stop
SUDOERS_FILE="/etc/sudoers.d/sifo-system-stop"
if ! command -v visudo >/dev/null 2>&1; then
  echo "visudo tidak tersedia; tidak dapat memvalidasi aturan sudoers." >&2
  exit 1
fi
SUDOERS_TMP="$(mktemp)"
trap 'rm -f "$SUDOERS_TMP"' EXIT
printf '%s ALL=(root) NOPASSWD: /usr/local/sbin/sifo-system-stop\n' "$RUN_USER" > "$SUDOERS_TMP"
chmod 0440 "$SUDOERS_TMP"
# Validate the candidate before replacing any working sudoers configuration.
if ! $SUDO visudo -cf "$SUDOERS_TMP" >/dev/null; then
  echo "Aturan sudoers SIFO tidak valid; konfigurasi sebelumnya dipertahankan." >&2
  exit 1
fi
$SUDO install -o root -g root -m 0440 "$SUDOERS_TMP" "$SUDOERS_FILE"
rm -f "$SUDOERS_TMP"
trap - EXIT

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
ExecStart=$DIR/venv/bin/gunicorn --workers 1 --worker-class gthread --threads 8 --timeout 180 --bind "$WEB_BIND_HOST:7779" --access-logfile - --error-logfile - core_project.wsgi:application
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
$SUDO test ! -f /usr/share/applications/sifo-super-chat.desktop || $SUDO cp -a /usr/share/applications/sifo-super-chat.desktop "/usr/share/applications/sifo-super-chat.desktop.backup.$(date +%Y%m%d-%H%M%S)"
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
