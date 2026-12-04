#!/bin/bash
set -Eeuo pipefail
trap 'code=$?; error "Installation stopped at line $LINENO (exit code $code). Review the output above. Existing configuration and data have not been intentionally removed."; exit "$code"' ERR
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Accessible terminal palette. Colors are disabled for redirected output and NO_COLOR.
if [ -t 1 ] && [ -z "${NO_COLOR:-}" ]; then
  C_RESET="${SUDO_USER:-${USER:-$(id -un)}}"
RUN_GROUP="$(id -gn "$RUN_USER" 2>/dev/null || id -gn)"
SUDO=""
[ "$(id -u)" -eq 0 ] || SUDO="sudo"
run_as_app_user() {
  if [ "$(id -un)" = "$RUN_USER" ]; then "$@"; else sudo -u "$RUN_USER" -- "$@"; fi
}
cd "$DIR"

for arg in "$@"; do
  if [ "$arg" = "--help" ] || [ "$arg" = "-h" ]; then
    printf '%s\\n' "Usage: sudo bash install.sh [--skip-voice] [--skip-ollama-install]"
    printf '%s\\n' "Interactive setup for Debian/Ubuntu. Existing .env, virtualenv, and user data are preserved."
    exit 0
  fi
done

# Installer requires an interactive terminal because it configures LAN access and
# creates the first administrator account. Fail clearly instead of hanging in CI.
if [ ! -t 0 ]; then
  error "An interactive terminal is required. Run: sudo bash install.sh" >&2
  exit 2
fi
if [ "$(id -u)" -ne 0 ] && ! command -v sudo >/dev/null 2>&1; then
  error "Run as root or install sudo first." >&2
  exit 2
fi
# Repair only the SIFO-owned sudoers fragment left by older broken installers.
# Keep a timestamped copy for diagnosis; never touch unrelated sudoers files.
SUDOERS_FILE="/etc/sudoers.d/sifo-system-stop"
if $SUDO test -f "$SUDOERS_FILE"; then
  if ! $SUDO visudo -cf "$SUDOERS_FILE" >/dev/null 2>&1; then
    $SUDO cp -a "$SUDOERS_FILE" "$SUDOERS_FILE.invalid-backup.$(date +%Y%m%d-%H%M%S)"
    $SUDO rm -f "$SUDOERS_FILE"
    warning "The previous SIFO sudoers fragment was invalid and has been backed up. A validated replacement will be created."
  fi
fi
if ! command -v apt-get >/dev/null 2>&1; then
  error "This installer supports Debian and Ubuntu systems using APT." >&2
  exit 2
fi

printf '%b\\n' "$C_CYAN$C_BOLD   🦉 SIFO SUPER CHAT$C_RESET" "$C_DIM  LOCAL AI WORKSPACE  •  SAFE INSTALLATION$C_RESET"
printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"

# The installer interface is intentionally English-only.
# Legacy --lang flags are accepted for command-line compatibility.
LC="en"
SKIP_VOICE_DOWNLOAD=0
SKIP_OLLAMA_INSTALL=0
for arg in "$@"; do
  case "$arg" in
    --lang=id|--lang=en) LC="en" ;;
    --skip-voice) SKIP_VOICE_DOWNLOAD=1 ;;
    --skip-ollama-install) SKIP_OLLAMA_INSTALL=1 ;;
    --help|-h)
      printf '%s\\n' "Usage: sudo bash install.sh [--skip-voice] [--skip-ollama-install]"
      printf '%s\\n' "English-only interactive setup. Existing .env, virtualenv, and user data are preserved."
      exit 0 ;;
    *) error "Unknown option: $arg"; exit 2 ;;
  esac
done
M_DEPS="Installing system dependencies..."
M_DONE="INSTALLATION COMPLETE!"

# Smart Detection
echo ""
step "01/06" "System scan and component detection"
SKIP_OLLAMA="n"
command -v ollama >/dev/null 2>&1 && SKIP_OLLAMA="y"
if [ "$SKIP_OLLAMA_INSTALL" = "1" ]; then
  command -v ollama >/dev/null 2>&1 || { error "Ollama was not found. Remove --skip-ollama-install or install Ollama before continuing." >&2; exit 2; }
  SKIP_OLLAMA="y"
fi
if [ "$LC" = "id" ]; then
  printf '%b' "$C_PURPLE Ollama is already installed. Reinstall it? [y/N]: $C_RESET"; read -r FULL
else
  printf '%b' "$C_PURPLE Ollama is already installed. Reinstall it? [y/N]: $C_RESET"; read -r FULL
fi
[[ "\${FULL:-n}" =~ ^[Yy]$ ]] && SKIP_OLLAMA="n"

# Execution
echo ""
step "02/06" "$M_DEPS"
$SUDO apt update && $SUDO apt install -y python3-venv python3-pip git curl mesa-vulkan-drivers vulkan-tools libavcodec-dev libavformat-dev libavutil-dev libswscale-dev libswresample-dev libavfilter-dev libavdevice-dev pkg-config build-essential python3-dev

echo ""
step "03/06" "Ollama runtime"
if [ "$SKIP_OLLAMA" = "n" ]; then curl -fsSL https://ollama.com/install.sh | sh; fi

echo ""
step "04/06" "Hardware acceleration detection"
BACKEND_INFO="$(python3 "$DIR/sifo-vulkan-detect.py" --format shell)"
printf '%s\n' "$BACKEND_INFO"
if printf '%s\n' "$BACKEND_INFO" | grep -qx 'SIFO_BACKEND=vulkan'; then
  SIFO_PROFILE="sifo-laptop-4gb"
  success "Mesa Vulkan detected. The Vulkan GPU backend will be preferred."
else
  SIFO_PROFILE="sifo-default"
  info "Mesa Vulkan was not detected. CPU mode will be used; CUDA and ROCm are not enabled."
fi
python3 sistem_tool.py terapkan --profil "$SIFO_PROFILE" --mode aman -b en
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
  success "SIFO Ollama backend settings applied. Other systemd overrides were preserved."
else
  warning "The Ollama systemd service was not detected. Backend settings may require manual configuration."
fi

# Keep private runtime configuration outside Git. Never overwrite an existing .env.
if [ ! -f .env ]; then
  cp .env.example .env
  chmod 600 .env
else
  cp -a .env ".env.backup.$(date +%Y%m%d-%H%M%S)"
  success "A timestamped backup of the existing .env file was created."
fi
if [ "$(id -un)" != "$RUN_USER" ]; then chown "$RUN_USER:$RUN_GROUP" .env; fi
chmod 600 .env

# DHCP-safe LAN mode: listen on all interfaces and let Django's
# LanHostValidationMiddleware accept only localhost/private LAN hosts.
echo ""
info "LAN access will listen on all network interfaces on port 7779."
info "No static server IP is required. Other devices can connect using the server's current LAN address."
python3 - <<'PYLAN'
import secrets
from pathlib import Path

env_path = Path(".env")
lines = env_path.read_text(encoding="utf-8").splitlines()
managed = {
    "DJANGO_ALLOWED_HOSTS", "DJANGO_CSRF_TRUSTED_ORIGINS",
    "DJANGO_DEBUG", "DJANGO_SECRET_KEY",
}
kept = [
    line for line in lines
    if not ( "=" in line and not line.lstrip().startswith("#")
             and line.split("=", 1)[0].strip() in managed )
]
values = {}
for line in lines:
    if "=" in line and not line.lstrip().startswith("#"):
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
kept.extend([
    "DJANGO_ALLOWED_HOSTS=*",
    "DJANGO_CSRF_TRUSTED_ORIGINS=",
    "DJANGO_DEBUG=0",
    "DJANGO_SECRET_KEY=" + (values.get("DJANGO_SECRET_KEY") or secrets.token_urlsafe(64)),
])
env_path.write_text("\n".join(kept) + "\n", encoding="utf-8")
print("DHCP-safe LAN access configured. No fixed IP address or hostname is required.")
PYLAN
chmod 600 .env

WEB_BIND_HOST="0.0.0.0"

printf '%b' "$C_PURPLE Optional LAN subnet for firewall access (for example, 192.168.1.0/24; leave blank to skip): $C_RESET"; read -r LAN_CIDR
if [ -n "$LAN_CIDR" ]; then
  SIFO_LAN_CIDR="$LAN_CIDR" python3 - <<'PYCIDR'
import ipaddress, os
ipaddress.ip_network(os.environ["SIFO_LAN_CIDR"], strict=False)
PYCIDR
  if command -v ufw >/dev/null 2>&1 && $SUDO ufw status | grep -q "Status: active"; then
    $SUDO ufw allow from "$LAN_CIDR" to any port 7779 proto tcp
    success "UFW firewall: port 7779 is allowed only from $LAN_CIDR."
  else
    warning "UFW is not active. If needed, apply this rule manually: ufw allow from $LAN_CIDR to any port 7779 proto tcp"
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
step "05/06" "Python environment and application dependencies"
if [ ! -x "venv/bin/python3" ]; then
  python3 -m venv venv
else
  info "Existing virtual environment found. It will be preserved and its dependencies updated."
  python3 -m venv --upgrade venv
fi
source venv/bin/activate
pip install --upgrade pip && pip install -r requirements.txt

# Optional offline voice assets; Whisper small is a large download.
DL_VOICE="n"
if [ "$SKIP_VOICE_DOWNLOAD" = "0" ]; then
  printf '%b' "$C_PURPLE Download Piper voice models (Indonesian and English) plus Whisper Small (approximately 500 MB)? [y/N]: $C_RESET"; read -r DL_VOICE || DL_VOICE="n"
fi
if [[ "$DL_VOICE" =~ ^[Yy]$ ]]; then
  run_as_app_user "$DIR/venv/bin/python3" - <<'PYVOICE' || warning "Voice model download failed. TTS/STT assets can be installed later."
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
step "06/06" "System services and first-run setup"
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
  error "visudo is unavailable; the sudoers rule cannot be validated safely."
  exit 1
fi
SUDOERS_TMP="$(mktemp)"
trap 'rm -f "$SUDOERS_TMP"' EXIT
printf '%s ALL=(root) NOPASSWD: /usr/local/sbin/sifo-system-stop\n' "$RUN_USER" > "$SUDOERS_TMP"
chmod 0440 "$SUDOERS_TMP"
# Validate the candidate before replacing any working sudoers configuration.
if ! $SUDO visudo -cf "$SUDOERS_TMP" >/dev/null; then
  error "The proposed SIFO sudoers rule is invalid. The existing configuration has been preserved."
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
run_as_app_user ollama pull nomic-embed-text || { warning "Could not download nomic-embed-text. Semantic vector memory is not ready yet."; }
# Pull the currently selected local model if configured; failure does not block web startup.
ACTIVE_PROVIDER="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("provider", "ollama"))' 2>/dev/null || echo ollama)"
SELECTED_MODEL="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("model", ""))' 2>/dev/null || true)"
if [ "$ACTIVE_PROVIDER" = "ollama" ] && [ -n "$SELECTED_MODEL" ]; then
  info "Ollama is the active provider. Checking local model: $SELECTED_MODEL"
  if ! run_as_app_user ollama show "$SELECTED_MODEL" >/dev/null 2>&1; then
    run_as_app_user ollama pull "$SELECTED_MODEL" || warning "Ollama model '$SELECTED_MODEL' could not be downloaded. Check the model name/tag and registry connection."
  else
    success "The selected model is already available locally."
  fi
elif [ "$ACTIVE_PROVIDER" = "litellm" ]; then
  info "LiteLLM is active. The '$SELECTED_MODEL' alias is not pulled directly by Ollama."
else
  info "Provider '$ACTIVE_PROVIDER' is active. The Ollama model download step is skipped."
fi

# Initialize Django and SIFO's raw SQLite/Git storage as the service account.
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" migrate --noinput
HAS_STAFF="$(run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from django.contrib.auth import get_user_model; print('yes' if get_user_model().objects.filter(is_staff=True).exists() else 'no')" | tail -n 1)"
if [ "$HAS_STAFF" != "yes" ]; then
  info "Create the SIFO administrator account. This account can manage additional LAN users."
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
  error "The web interface is not responding. Inspect logs with: $SUDO journalctl -u sifo-super-chat -n 100 --no-pager"
else
  success "SIFO Web UI is responding (HTTP $HTTP_STATUS)."
info "LAN access: http://<SERVER-LAN-IP>:7779 (authentication required)."
info "Create additional user accounts at /admin/ after signing in as administrator."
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

printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
printf '%b\\n' "$C_GREEN$C_BOLD  ✓ $M_DONE$C_RESET"
printf '%b\\n' "$C_WHITE  Local access:  http://127.0.0.1:7779$C_RESET"
printf '%b\\n' "$C_CYAN  LAN access:    http://<SERVER-LAN-IP>:7779$C_RESET"
printf '%b\\n' "$C_CYAN  User admin:    http://<SERVER-LAN-IP>:7779/admin/$C_RESET"
printf '%b\\n' "$C_DIM  To stop SIFO:   $SUDO systemctl stop sifo-super-chat$C_RESET"
printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
\\033[0m'; C_BOLD="${SUDO_USER:-${USER:-$(id -un)}}"
RUN_GROUP="$(id -gn "$RUN_USER" 2>/dev/null || id -gn)"
SUDO=""
[ "$(id -u)" -eq 0 ] || SUDO="sudo"
run_as_app_user() {
  if [ "$(id -un)" = "$RUN_USER" ]; then "$@"; else sudo -u "$RUN_USER" -- "$@"; fi
}
cd "$DIR"

for arg in "$@"; do
  if [ "$arg" = "--help" ] || [ "$arg" = "-h" ]; then
    printf '%s\\n' "Usage: sudo bash install.sh [--skip-voice] [--skip-ollama-install]"
    printf '%s\\n' "Interactive setup for Debian/Ubuntu. Existing .env, virtualenv, and user data are preserved."
    exit 0
  fi
done

# Installer requires an interactive terminal because it configures LAN access and
# creates the first administrator account. Fail clearly instead of hanging in CI.
if [ ! -t 0 ]; then
  error "An interactive terminal is required. Run: sudo bash install.sh" >&2
  exit 2
fi
if [ "$(id -u)" -ne 0 ] && ! command -v sudo >/dev/null 2>&1; then
  error "Run as root or install sudo first." >&2
  exit 2
fi
# Repair only the SIFO-owned sudoers fragment left by older broken installers.
# Keep a timestamped copy for diagnosis; never touch unrelated sudoers files.
SUDOERS_FILE="/etc/sudoers.d/sifo-system-stop"
if $SUDO test -f "$SUDOERS_FILE"; then
  if ! $SUDO visudo -cf "$SUDOERS_FILE" >/dev/null 2>&1; then
    $SUDO cp -a "$SUDOERS_FILE" "$SUDOERS_FILE.invalid-backup.$(date +%Y%m%d-%H%M%S)"
    $SUDO rm -f "$SUDOERS_FILE"
    warning "The previous SIFO sudoers fragment was invalid and has been backed up. A validated replacement will be created."
  fi
fi
if ! command -v apt-get >/dev/null 2>&1; then
  error "This installer supports Debian and Ubuntu systems using APT." >&2
  exit 2
fi

printf '%b\\n' "$C_CYAN$C_BOLD   🦉 SIFO SUPER CHAT$C_RESET" "$C_DIM  LOCAL AI WORKSPACE  •  SAFE INSTALLATION$C_RESET"
printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"

# The installer interface is intentionally English-only.
# Legacy --lang flags are accepted for command-line compatibility.
LC="en"
SKIP_VOICE_DOWNLOAD=0
SKIP_OLLAMA_INSTALL=0
for arg in "$@"; do
  case "$arg" in
    --lang=id|--lang=en) LC="en" ;;
    --skip-voice) SKIP_VOICE_DOWNLOAD=1 ;;
    --skip-ollama-install) SKIP_OLLAMA_INSTALL=1 ;;
    --help|-h)
      printf '%s\\n' "Usage: sudo bash install.sh [--skip-voice] [--skip-ollama-install]"
      printf '%s\\n' "English-only interactive setup. Existing .env, virtualenv, and user data are preserved."
      exit 0 ;;
    *) error "Unknown option: $arg"; exit 2 ;;
  esac
done
M_DEPS="Installing system dependencies..."
M_DONE="INSTALLATION COMPLETE!"

# Smart Detection
echo ""
step "01/06" "System scan and component detection"
SKIP_OLLAMA="n"
command -v ollama >/dev/null 2>&1 && SKIP_OLLAMA="y"
if [ "$SKIP_OLLAMA_INSTALL" = "1" ]; then
  command -v ollama >/dev/null 2>&1 || { error "Ollama was not found. Remove --skip-ollama-install or install Ollama before continuing." >&2; exit 2; }
  SKIP_OLLAMA="y"
fi
if [ "$LC" = "id" ]; then
  printf '%b' "$C_PURPLE Ollama is already installed. Reinstall it? [y/N]: $C_RESET"; read -r FULL
else
  printf '%b' "$C_PURPLE Ollama is already installed. Reinstall it? [y/N]: $C_RESET"; read -r FULL
fi
[[ "\${FULL:-n}" =~ ^[Yy]$ ]] && SKIP_OLLAMA="n"

# Execution
echo ""
step "02/06" "$M_DEPS"
$SUDO apt update && $SUDO apt install -y python3-venv python3-pip git curl mesa-vulkan-drivers vulkan-tools libavcodec-dev libavformat-dev libavutil-dev libswscale-dev libswresample-dev libavfilter-dev libavdevice-dev pkg-config build-essential python3-dev

echo ""
step "03/06" "Ollama runtime"
if [ "$SKIP_OLLAMA" = "n" ]; then curl -fsSL https://ollama.com/install.sh | sh; fi

echo ""
step "04/06" "Hardware acceleration detection"
BACKEND_INFO="$(python3 "$DIR/sifo-vulkan-detect.py" --format shell)"
printf '%s\n' "$BACKEND_INFO"
if printf '%s\n' "$BACKEND_INFO" | grep -qx 'SIFO_BACKEND=vulkan'; then
  SIFO_PROFILE="sifo-laptop-4gb"
  success "Mesa Vulkan detected. The Vulkan GPU backend will be preferred."
else
  SIFO_PROFILE="sifo-default"
  info "Mesa Vulkan was not detected. CPU mode will be used; CUDA and ROCm are not enabled."
fi
python3 sistem_tool.py terapkan --profil "$SIFO_PROFILE" --mode aman -b en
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
  success "SIFO Ollama backend settings applied. Other systemd overrides were preserved."
else
  warning "The Ollama systemd service was not detected. Backend settings may require manual configuration."
fi

# Keep private runtime configuration outside Git. Never overwrite an existing .env.
if [ ! -f .env ]; then
  cp .env.example .env
  chmod 600 .env
else
  cp -a .env ".env.backup.$(date +%Y%m%d-%H%M%S)"
  success "A timestamped backup of the existing .env file was created."
fi
if [ "$(id -un)" != "$RUN_USER" ]; then chown "$RUN_USER:$RUN_GROUP" .env; fi
chmod 600 .env

# DHCP-safe LAN mode: listen on all interfaces and let Django's
# LanHostValidationMiddleware accept only localhost/private LAN hosts.
echo ""
info "LAN access will listen on all network interfaces on port 7779."
info "No static server IP is required. Other devices can connect using the server's current LAN address."
python3 - <<'PYLAN'
import secrets
from pathlib import Path

env_path = Path(".env")
lines = env_path.read_text(encoding="utf-8").splitlines()
managed = {
    "DJANGO_ALLOWED_HOSTS", "DJANGO_CSRF_TRUSTED_ORIGINS",
    "DJANGO_DEBUG", "DJANGO_SECRET_KEY",
}
kept = [
    line for line in lines
    if not ( "=" in line and not line.lstrip().startswith("#")
             and line.split("=", 1)[0].strip() in managed )
]
values = {}
for line in lines:
    if "=" in line and not line.lstrip().startswith("#"):
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
kept.extend([
    "DJANGO_ALLOWED_HOSTS=*",
    "DJANGO_CSRF_TRUSTED_ORIGINS=",
    "DJANGO_DEBUG=0",
    "DJANGO_SECRET_KEY=" + (values.get("DJANGO_SECRET_KEY") or secrets.token_urlsafe(64)),
])
env_path.write_text("\n".join(kept) + "\n", encoding="utf-8")
print("DHCP-safe LAN access configured. No fixed IP address or hostname is required.")
PYLAN
chmod 600 .env

WEB_BIND_HOST="0.0.0.0"

printf '%b' "$C_PURPLE Optional LAN subnet for firewall access (for example, 192.168.1.0/24; leave blank to skip): $C_RESET"; read -r LAN_CIDR
if [ -n "$LAN_CIDR" ]; then
  SIFO_LAN_CIDR="$LAN_CIDR" python3 - <<'PYCIDR'
import ipaddress, os
ipaddress.ip_network(os.environ["SIFO_LAN_CIDR"], strict=False)
PYCIDR
  if command -v ufw >/dev/null 2>&1 && $SUDO ufw status | grep -q "Status: active"; then
    $SUDO ufw allow from "$LAN_CIDR" to any port 7779 proto tcp
    success "UFW firewall: port 7779 is allowed only from $LAN_CIDR."
  else
    warning "UFW is not active. If needed, apply this rule manually: ufw allow from $LAN_CIDR to any port 7779 proto tcp"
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
step "05/06" "Python environment and application dependencies"
if [ ! -x "venv/bin/python3" ]; then
  python3 -m venv venv
else
  info "Existing virtual environment found. It will be preserved and its dependencies updated."
  python3 -m venv --upgrade venv
fi
source venv/bin/activate
pip install --upgrade pip && pip install -r requirements.txt

# Optional offline voice assets; Whisper small is a large download.
DL_VOICE="n"
if [ "$SKIP_VOICE_DOWNLOAD" = "0" ]; then
  printf '%b' "$C_PURPLE Download Piper voice models (Indonesian and English) plus Whisper Small (approximately 500 MB)? [y/N]: $C_RESET"; read -r DL_VOICE || DL_VOICE="n"
fi
if [[ "$DL_VOICE" =~ ^[Yy]$ ]]; then
  run_as_app_user "$DIR/venv/bin/python3" - <<'PYVOICE' || warning "Voice model download failed. TTS/STT assets can be installed later."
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
step "06/06" "System services and first-run setup"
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
  error "visudo is unavailable; the sudoers rule cannot be validated safely."
  exit 1
fi
SUDOERS_TMP="$(mktemp)"
trap 'rm -f "$SUDOERS_TMP"' EXIT
printf '%s ALL=(root) NOPASSWD: /usr/local/sbin/sifo-system-stop\n' "$RUN_USER" > "$SUDOERS_TMP"
chmod 0440 "$SUDOERS_TMP"
# Validate the candidate before replacing any working sudoers configuration.
if ! $SUDO visudo -cf "$SUDOERS_TMP" >/dev/null; then
  error "The proposed SIFO sudoers rule is invalid. The existing configuration has been preserved."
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
run_as_app_user ollama pull nomic-embed-text || { warning "Could not download nomic-embed-text. Semantic vector memory is not ready yet."; }
# Pull the currently selected local model if configured; failure does not block web startup.
ACTIVE_PROVIDER="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("provider", "ollama"))' 2>/dev/null || echo ollama)"
SELECTED_MODEL="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("model", ""))' 2>/dev/null || true)"
if [ "$ACTIVE_PROVIDER" = "ollama" ] && [ -n "$SELECTED_MODEL" ]; then
  info "Ollama is the active provider. Checking local model: $SELECTED_MODEL"
  if ! run_as_app_user ollama show "$SELECTED_MODEL" >/dev/null 2>&1; then
    run_as_app_user ollama pull "$SELECTED_MODEL" || warning "Ollama model '$SELECTED_MODEL' could not be downloaded. Check the model name/tag and registry connection."
  else
    success "The selected model is already available locally."
  fi
elif [ "$ACTIVE_PROVIDER" = "litellm" ]; then
  info "LiteLLM is active. The '$SELECTED_MODEL' alias is not pulled directly by Ollama."
else
  info "Provider '$ACTIVE_PROVIDER' is active. The Ollama model download step is skipped."
fi

# Initialize Django and SIFO's raw SQLite/Git storage as the service account.
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" migrate --noinput
HAS_STAFF="$(run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from django.contrib.auth import get_user_model; print('yes' if get_user_model().objects.filter(is_staff=True).exists() else 'no')" | tail -n 1)"
if [ "$HAS_STAFF" != "yes" ]; then
  info "Create the SIFO administrator account. This account can manage additional LAN users."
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
  error "The web interface is not responding. Inspect logs with: $SUDO journalctl -u sifo-super-chat -n 100 --no-pager"
else
  success "SIFO Web UI is responding (HTTP $HTTP_STATUS)."
info "LAN access: http://<SERVER-LAN-IP>:7779 (authentication required)."
info "Create additional user accounts at /admin/ after signing in as administrator."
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

printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
printf '%b\\n' "$C_GREEN$C_BOLD  ✓ $M_DONE$C_RESET"
printf '%b\\n' "$C_WHITE  Local access:  http://127.0.0.1:7779$C_RESET"
printf '%b\\n' "$C_CYAN  LAN access:    http://<SERVER-LAN-IP>:7779$C_RESET"
printf '%b\\n' "$C_CYAN  User admin:    http://<SERVER-LAN-IP>:7779/admin/$C_RESET"
printf '%b\\n' "$C_DIM  To stop SIFO:   $SUDO systemctl stop sifo-super-chat$C_RESET"
printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
\\033[1m'; C_DIM="${SUDO_USER:-${USER:-$(id -un)}}"
RUN_GROUP="$(id -gn "$RUN_USER" 2>/dev/null || id -gn)"
SUDO=""
[ "$(id -u)" -eq 0 ] || SUDO="sudo"
run_as_app_user() {
  if [ "$(id -un)" = "$RUN_USER" ]; then "$@"; else sudo -u "$RUN_USER" -- "$@"; fi
}
cd "$DIR"

for arg in "$@"; do
  if [ "$arg" = "--help" ] || [ "$arg" = "-h" ]; then
    printf '%s\\n' "Usage: sudo bash install.sh [--skip-voice] [--skip-ollama-install]"
    printf '%s\\n' "Interactive setup for Debian/Ubuntu. Existing .env, virtualenv, and user data are preserved."
    exit 0
  fi
done

# Installer requires an interactive terminal because it configures LAN access and
# creates the first administrator account. Fail clearly instead of hanging in CI.
if [ ! -t 0 ]; then
  error "An interactive terminal is required. Run: sudo bash install.sh" >&2
  exit 2
fi
if [ "$(id -u)" -ne 0 ] && ! command -v sudo >/dev/null 2>&1; then
  error "Run as root or install sudo first." >&2
  exit 2
fi
# Repair only the SIFO-owned sudoers fragment left by older broken installers.
# Keep a timestamped copy for diagnosis; never touch unrelated sudoers files.
SUDOERS_FILE="/etc/sudoers.d/sifo-system-stop"
if $SUDO test -f "$SUDOERS_FILE"; then
  if ! $SUDO visudo -cf "$SUDOERS_FILE" >/dev/null 2>&1; then
    $SUDO cp -a "$SUDOERS_FILE" "$SUDOERS_FILE.invalid-backup.$(date +%Y%m%d-%H%M%S)"
    $SUDO rm -f "$SUDOERS_FILE"
    warning "The previous SIFO sudoers fragment was invalid and has been backed up. A validated replacement will be created."
  fi
fi
if ! command -v apt-get >/dev/null 2>&1; then
  error "This installer supports Debian and Ubuntu systems using APT." >&2
  exit 2
fi

printf '%b\\n' "$C_CYAN$C_BOLD   🦉 SIFO SUPER CHAT$C_RESET" "$C_DIM  LOCAL AI WORKSPACE  •  SAFE INSTALLATION$C_RESET"
printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"

# The installer interface is intentionally English-only.
# Legacy --lang flags are accepted for command-line compatibility.
LC="en"
SKIP_VOICE_DOWNLOAD=0
SKIP_OLLAMA_INSTALL=0
for arg in "$@"; do
  case "$arg" in
    --lang=id|--lang=en) LC="en" ;;
    --skip-voice) SKIP_VOICE_DOWNLOAD=1 ;;
    --skip-ollama-install) SKIP_OLLAMA_INSTALL=1 ;;
    --help|-h)
      printf '%s\\n' "Usage: sudo bash install.sh [--skip-voice] [--skip-ollama-install]"
      printf '%s\\n' "English-only interactive setup. Existing .env, virtualenv, and user data are preserved."
      exit 0 ;;
    *) error "Unknown option: $arg"; exit 2 ;;
  esac
done
M_DEPS="Installing system dependencies..."
M_DONE="INSTALLATION COMPLETE!"

# Smart Detection
echo ""
step "01/06" "System scan and component detection"
SKIP_OLLAMA="n"
command -v ollama >/dev/null 2>&1 && SKIP_OLLAMA="y"
if [ "$SKIP_OLLAMA_INSTALL" = "1" ]; then
  command -v ollama >/dev/null 2>&1 || { error "Ollama was not found. Remove --skip-ollama-install or install Ollama before continuing." >&2; exit 2; }
  SKIP_OLLAMA="y"
fi
if [ "$LC" = "id" ]; then
  printf '%b' "$C_PURPLE Ollama is already installed. Reinstall it? [y/N]: $C_RESET"; read -r FULL
else
  printf '%b' "$C_PURPLE Ollama is already installed. Reinstall it? [y/N]: $C_RESET"; read -r FULL
fi
[[ "\${FULL:-n}" =~ ^[Yy]$ ]] && SKIP_OLLAMA="n"

# Execution
echo ""
step "02/06" "$M_DEPS"
$SUDO apt update && $SUDO apt install -y python3-venv python3-pip git curl mesa-vulkan-drivers vulkan-tools libavcodec-dev libavformat-dev libavutil-dev libswscale-dev libswresample-dev libavfilter-dev libavdevice-dev pkg-config build-essential python3-dev

echo ""
step "03/06" "Ollama runtime"
if [ "$SKIP_OLLAMA" = "n" ]; then curl -fsSL https://ollama.com/install.sh | sh; fi

echo ""
step "04/06" "Hardware acceleration detection"
BACKEND_INFO="$(python3 "$DIR/sifo-vulkan-detect.py" --format shell)"
printf '%s\n' "$BACKEND_INFO"
if printf '%s\n' "$BACKEND_INFO" | grep -qx 'SIFO_BACKEND=vulkan'; then
  SIFO_PROFILE="sifo-laptop-4gb"
  success "Mesa Vulkan detected. The Vulkan GPU backend will be preferred."
else
  SIFO_PROFILE="sifo-default"
  info "Mesa Vulkan was not detected. CPU mode will be used; CUDA and ROCm are not enabled."
fi
python3 sistem_tool.py terapkan --profil "$SIFO_PROFILE" --mode aman -b en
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
  success "SIFO Ollama backend settings applied. Other systemd overrides were preserved."
else
  warning "The Ollama systemd service was not detected. Backend settings may require manual configuration."
fi

# Keep private runtime configuration outside Git. Never overwrite an existing .env.
if [ ! -f .env ]; then
  cp .env.example .env
  chmod 600 .env
else
  cp -a .env ".env.backup.$(date +%Y%m%d-%H%M%S)"
  success "A timestamped backup of the existing .env file was created."
fi
if [ "$(id -un)" != "$RUN_USER" ]; then chown "$RUN_USER:$RUN_GROUP" .env; fi
chmod 600 .env

# DHCP-safe LAN mode: listen on all interfaces and let Django's
# LanHostValidationMiddleware accept only localhost/private LAN hosts.
echo ""
info "LAN access will listen on all network interfaces on port 7779."
info "No static server IP is required. Other devices can connect using the server's current LAN address."
python3 - <<'PYLAN'
import secrets
from pathlib import Path

env_path = Path(".env")
lines = env_path.read_text(encoding="utf-8").splitlines()
managed = {
    "DJANGO_ALLOWED_HOSTS", "DJANGO_CSRF_TRUSTED_ORIGINS",
    "DJANGO_DEBUG", "DJANGO_SECRET_KEY",
}
kept = [
    line for line in lines
    if not ( "=" in line and not line.lstrip().startswith("#")
             and line.split("=", 1)[0].strip() in managed )
]
values = {}
for line in lines:
    if "=" in line and not line.lstrip().startswith("#"):
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
kept.extend([
    "DJANGO_ALLOWED_HOSTS=*",
    "DJANGO_CSRF_TRUSTED_ORIGINS=",
    "DJANGO_DEBUG=0",
    "DJANGO_SECRET_KEY=" + (values.get("DJANGO_SECRET_KEY") or secrets.token_urlsafe(64)),
])
env_path.write_text("\n".join(kept) + "\n", encoding="utf-8")
print("DHCP-safe LAN access configured. No fixed IP address or hostname is required.")
PYLAN
chmod 600 .env

WEB_BIND_HOST="0.0.0.0"

printf '%b' "$C_PURPLE Optional LAN subnet for firewall access (for example, 192.168.1.0/24; leave blank to skip): $C_RESET"; read -r LAN_CIDR
if [ -n "$LAN_CIDR" ]; then
  SIFO_LAN_CIDR="$LAN_CIDR" python3 - <<'PYCIDR'
import ipaddress, os
ipaddress.ip_network(os.environ["SIFO_LAN_CIDR"], strict=False)
PYCIDR
  if command -v ufw >/dev/null 2>&1 && $SUDO ufw status | grep -q "Status: active"; then
    $SUDO ufw allow from "$LAN_CIDR" to any port 7779 proto tcp
    success "UFW firewall: port 7779 is allowed only from $LAN_CIDR."
  else
    warning "UFW is not active. If needed, apply this rule manually: ufw allow from $LAN_CIDR to any port 7779 proto tcp"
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
step "05/06" "Python environment and application dependencies"
if [ ! -x "venv/bin/python3" ]; then
  python3 -m venv venv
else
  info "Existing virtual environment found. It will be preserved and its dependencies updated."
  python3 -m venv --upgrade venv
fi
source venv/bin/activate
pip install --upgrade pip && pip install -r requirements.txt

# Optional offline voice assets; Whisper small is a large download.
DL_VOICE="n"
if [ "$SKIP_VOICE_DOWNLOAD" = "0" ]; then
  printf '%b' "$C_PURPLE Download Piper voice models (Indonesian and English) plus Whisper Small (approximately 500 MB)? [y/N]: $C_RESET"; read -r DL_VOICE || DL_VOICE="n"
fi
if [[ "$DL_VOICE" =~ ^[Yy]$ ]]; then
  run_as_app_user "$DIR/venv/bin/python3" - <<'PYVOICE' || warning "Voice model download failed. TTS/STT assets can be installed later."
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
step "06/06" "System services and first-run setup"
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
  error "visudo is unavailable; the sudoers rule cannot be validated safely."
  exit 1
fi
SUDOERS_TMP="$(mktemp)"
trap 'rm -f "$SUDOERS_TMP"' EXIT
printf '%s ALL=(root) NOPASSWD: /usr/local/sbin/sifo-system-stop\n' "$RUN_USER" > "$SUDOERS_TMP"
chmod 0440 "$SUDOERS_TMP"
# Validate the candidate before replacing any working sudoers configuration.
if ! $SUDO visudo -cf "$SUDOERS_TMP" >/dev/null; then
  error "The proposed SIFO sudoers rule is invalid. The existing configuration has been preserved."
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
run_as_app_user ollama pull nomic-embed-text || { warning "Could not download nomic-embed-text. Semantic vector memory is not ready yet."; }
# Pull the currently selected local model if configured; failure does not block web startup.
ACTIVE_PROVIDER="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("provider", "ollama"))' 2>/dev/null || echo ollama)"
SELECTED_MODEL="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("model", ""))' 2>/dev/null || true)"
if [ "$ACTIVE_PROVIDER" = "ollama" ] && [ -n "$SELECTED_MODEL" ]; then
  info "Ollama is the active provider. Checking local model: $SELECTED_MODEL"
  if ! run_as_app_user ollama show "$SELECTED_MODEL" >/dev/null 2>&1; then
    run_as_app_user ollama pull "$SELECTED_MODEL" || warning "Ollama model '$SELECTED_MODEL' could not be downloaded. Check the model name/tag and registry connection."
  else
    success "The selected model is already available locally."
  fi
elif [ "$ACTIVE_PROVIDER" = "litellm" ]; then
  info "LiteLLM is active. The '$SELECTED_MODEL' alias is not pulled directly by Ollama."
else
  info "Provider '$ACTIVE_PROVIDER' is active. The Ollama model download step is skipped."
fi

# Initialize Django and SIFO's raw SQLite/Git storage as the service account.
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" migrate --noinput
HAS_STAFF="$(run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from django.contrib.auth import get_user_model; print('yes' if get_user_model().objects.filter(is_staff=True).exists() else 'no')" | tail -n 1)"
if [ "$HAS_STAFF" != "yes" ]; then
  info "Create the SIFO administrator account. This account can manage additional LAN users."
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
  error "The web interface is not responding. Inspect logs with: $SUDO journalctl -u sifo-super-chat -n 100 --no-pager"
else
  success "SIFO Web UI is responding (HTTP $HTTP_STATUS)."
info "LAN access: http://<SERVER-LAN-IP>:7779 (authentication required)."
info "Create additional user accounts at /admin/ after signing in as administrator."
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

printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
printf '%b\\n' "$C_GREEN$C_BOLD  ✓ $M_DONE$C_RESET"
printf '%b\\n' "$C_WHITE  Local access:  http://127.0.0.1:7779$C_RESET"
printf '%b\\n' "$C_CYAN  LAN access:    http://<SERVER-LAN-IP>:7779$C_RESET"
printf '%b\\n' "$C_CYAN  User admin:    http://<SERVER-LAN-IP>:7779/admin/$C_RESET"
printf '%b\\n' "$C_DIM  To stop SIFO:   $SUDO systemctl stop sifo-super-chat$C_RESET"
printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
\\033[2m'
  C_CYAN="${SUDO_USER:-${USER:-$(id -un)}}"
RUN_GROUP="$(id -gn "$RUN_USER" 2>/dev/null || id -gn)"
SUDO=""
[ "$(id -u)" -eq 0 ] || SUDO="sudo"
run_as_app_user() {
  if [ "$(id -un)" = "$RUN_USER" ]; then "$@"; else sudo -u "$RUN_USER" -- "$@"; fi
}
cd "$DIR"

for arg in "$@"; do
  if [ "$arg" = "--help" ] || [ "$arg" = "-h" ]; then
    printf '%s\\n' "Usage: sudo bash install.sh [--skip-voice] [--skip-ollama-install]"
    printf '%s\\n' "Interactive setup for Debian/Ubuntu. Existing .env, virtualenv, and user data are preserved."
    exit 0
  fi
done

# Installer requires an interactive terminal because it configures LAN access and
# creates the first administrator account. Fail clearly instead of hanging in CI.
if [ ! -t 0 ]; then
  error "An interactive terminal is required. Run: sudo bash install.sh" >&2
  exit 2
fi
if [ "$(id -u)" -ne 0 ] && ! command -v sudo >/dev/null 2>&1; then
  error "Run as root or install sudo first." >&2
  exit 2
fi
# Repair only the SIFO-owned sudoers fragment left by older broken installers.
# Keep a timestamped copy for diagnosis; never touch unrelated sudoers files.
SUDOERS_FILE="/etc/sudoers.d/sifo-system-stop"
if $SUDO test -f "$SUDOERS_FILE"; then
  if ! $SUDO visudo -cf "$SUDOERS_FILE" >/dev/null 2>&1; then
    $SUDO cp -a "$SUDOERS_FILE" "$SUDOERS_FILE.invalid-backup.$(date +%Y%m%d-%H%M%S)"
    $SUDO rm -f "$SUDOERS_FILE"
    warning "The previous SIFO sudoers fragment was invalid and has been backed up. A validated replacement will be created."
  fi
fi
if ! command -v apt-get >/dev/null 2>&1; then
  error "This installer supports Debian and Ubuntu systems using APT." >&2
  exit 2
fi

printf '%b\\n' "$C_CYAN$C_BOLD   🦉 SIFO SUPER CHAT$C_RESET" "$C_DIM  LOCAL AI WORKSPACE  •  SAFE INSTALLATION$C_RESET"
printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"

# The installer interface is intentionally English-only.
# Legacy --lang flags are accepted for command-line compatibility.
LC="en"
SKIP_VOICE_DOWNLOAD=0
SKIP_OLLAMA_INSTALL=0
for arg in "$@"; do
  case "$arg" in
    --lang=id|--lang=en) LC="en" ;;
    --skip-voice) SKIP_VOICE_DOWNLOAD=1 ;;
    --skip-ollama-install) SKIP_OLLAMA_INSTALL=1 ;;
    --help|-h)
      printf '%s\\n' "Usage: sudo bash install.sh [--skip-voice] [--skip-ollama-install]"
      printf '%s\\n' "English-only interactive setup. Existing .env, virtualenv, and user data are preserved."
      exit 0 ;;
    *) error "Unknown option: $arg"; exit 2 ;;
  esac
done
M_DEPS="Installing system dependencies..."
M_DONE="INSTALLATION COMPLETE!"

# Smart Detection
echo ""
step "01/06" "System scan and component detection"
SKIP_OLLAMA="n"
command -v ollama >/dev/null 2>&1 && SKIP_OLLAMA="y"
if [ "$SKIP_OLLAMA_INSTALL" = "1" ]; then
  command -v ollama >/dev/null 2>&1 || { error "Ollama was not found. Remove --skip-ollama-install or install Ollama before continuing." >&2; exit 2; }
  SKIP_OLLAMA="y"
fi
if [ "$LC" = "id" ]; then
  printf '%b' "$C_PURPLE Ollama is already installed. Reinstall it? [y/N]: $C_RESET"; read -r FULL
else
  printf '%b' "$C_PURPLE Ollama is already installed. Reinstall it? [y/N]: $C_RESET"; read -r FULL
fi
[[ "\${FULL:-n}" =~ ^[Yy]$ ]] && SKIP_OLLAMA="n"

# Execution
echo ""
step "02/06" "$M_DEPS"
$SUDO apt update && $SUDO apt install -y python3-venv python3-pip git curl mesa-vulkan-drivers vulkan-tools libavcodec-dev libavformat-dev libavutil-dev libswscale-dev libswresample-dev libavfilter-dev libavdevice-dev pkg-config build-essential python3-dev

echo ""
step "03/06" "Ollama runtime"
if [ "$SKIP_OLLAMA" = "n" ]; then curl -fsSL https://ollama.com/install.sh | sh; fi

echo ""
step "04/06" "Hardware acceleration detection"
BACKEND_INFO="$(python3 "$DIR/sifo-vulkan-detect.py" --format shell)"
printf '%s\n' "$BACKEND_INFO"
if printf '%s\n' "$BACKEND_INFO" | grep -qx 'SIFO_BACKEND=vulkan'; then
  SIFO_PROFILE="sifo-laptop-4gb"
  success "Mesa Vulkan detected. The Vulkan GPU backend will be preferred."
else
  SIFO_PROFILE="sifo-default"
  info "Mesa Vulkan was not detected. CPU mode will be used; CUDA and ROCm are not enabled."
fi
python3 sistem_tool.py terapkan --profil "$SIFO_PROFILE" --mode aman -b en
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
  success "SIFO Ollama backend settings applied. Other systemd overrides were preserved."
else
  warning "The Ollama systemd service was not detected. Backend settings may require manual configuration."
fi

# Keep private runtime configuration outside Git. Never overwrite an existing .env.
if [ ! -f .env ]; then
  cp .env.example .env
  chmod 600 .env
else
  cp -a .env ".env.backup.$(date +%Y%m%d-%H%M%S)"
  success "A timestamped backup of the existing .env file was created."
fi
if [ "$(id -un)" != "$RUN_USER" ]; then chown "$RUN_USER:$RUN_GROUP" .env; fi
chmod 600 .env

# DHCP-safe LAN mode: listen on all interfaces and let Django's
# LanHostValidationMiddleware accept only localhost/private LAN hosts.
echo ""
info "LAN access will listen on all network interfaces on port 7779."
info "No static server IP is required. Other devices can connect using the server's current LAN address."
python3 - <<'PYLAN'
import secrets
from pathlib import Path

env_path = Path(".env")
lines = env_path.read_text(encoding="utf-8").splitlines()
managed = {
    "DJANGO_ALLOWED_HOSTS", "DJANGO_CSRF_TRUSTED_ORIGINS",
    "DJANGO_DEBUG", "DJANGO_SECRET_KEY",
}
kept = [
    line for line in lines
    if not ( "=" in line and not line.lstrip().startswith("#")
             and line.split("=", 1)[0].strip() in managed )
]
values = {}
for line in lines:
    if "=" in line and not line.lstrip().startswith("#"):
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
kept.extend([
    "DJANGO_ALLOWED_HOSTS=*",
    "DJANGO_CSRF_TRUSTED_ORIGINS=",
    "DJANGO_DEBUG=0",
    "DJANGO_SECRET_KEY=" + (values.get("DJANGO_SECRET_KEY") or secrets.token_urlsafe(64)),
])
env_path.write_text("\n".join(kept) + "\n", encoding="utf-8")
print("DHCP-safe LAN access configured. No fixed IP address or hostname is required.")
PYLAN
chmod 600 .env

WEB_BIND_HOST="0.0.0.0"

printf '%b' "$C_PURPLE Optional LAN subnet for firewall access (for example, 192.168.1.0/24; leave blank to skip): $C_RESET"; read -r LAN_CIDR
if [ -n "$LAN_CIDR" ]; then
  SIFO_LAN_CIDR="$LAN_CIDR" python3 - <<'PYCIDR'
import ipaddress, os
ipaddress.ip_network(os.environ["SIFO_LAN_CIDR"], strict=False)
PYCIDR
  if command -v ufw >/dev/null 2>&1 && $SUDO ufw status | grep -q "Status: active"; then
    $SUDO ufw allow from "$LAN_CIDR" to any port 7779 proto tcp
    success "UFW firewall: port 7779 is allowed only from $LAN_CIDR."
  else
    warning "UFW is not active. If needed, apply this rule manually: ufw allow from $LAN_CIDR to any port 7779 proto tcp"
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
step "05/06" "Python environment and application dependencies"
if [ ! -x "venv/bin/python3" ]; then
  python3 -m venv venv
else
  info "Existing virtual environment found. It will be preserved and its dependencies updated."
  python3 -m venv --upgrade venv
fi
source venv/bin/activate
pip install --upgrade pip && pip install -r requirements.txt

# Optional offline voice assets; Whisper small is a large download.
DL_VOICE="n"
if [ "$SKIP_VOICE_DOWNLOAD" = "0" ]; then
  printf '%b' "$C_PURPLE Download Piper voice models (Indonesian and English) plus Whisper Small (approximately 500 MB)? [y/N]: $C_RESET"; read -r DL_VOICE || DL_VOICE="n"
fi
if [[ "$DL_VOICE" =~ ^[Yy]$ ]]; then
  run_as_app_user "$DIR/venv/bin/python3" - <<'PYVOICE' || warning "Voice model download failed. TTS/STT assets can be installed later."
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
step "06/06" "System services and first-run setup"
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
  error "visudo is unavailable; the sudoers rule cannot be validated safely."
  exit 1
fi
SUDOERS_TMP="$(mktemp)"
trap 'rm -f "$SUDOERS_TMP"' EXIT
printf '%s ALL=(root) NOPASSWD: /usr/local/sbin/sifo-system-stop\n' "$RUN_USER" > "$SUDOERS_TMP"
chmod 0440 "$SUDOERS_TMP"
# Validate the candidate before replacing any working sudoers configuration.
if ! $SUDO visudo -cf "$SUDOERS_TMP" >/dev/null; then
  error "The proposed SIFO sudoers rule is invalid. The existing configuration has been preserved."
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
run_as_app_user ollama pull nomic-embed-text || { warning "Could not download nomic-embed-text. Semantic vector memory is not ready yet."; }
# Pull the currently selected local model if configured; failure does not block web startup.
ACTIVE_PROVIDER="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("provider", "ollama"))' 2>/dev/null || echo ollama)"
SELECTED_MODEL="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("model", ""))' 2>/dev/null || true)"
if [ "$ACTIVE_PROVIDER" = "ollama" ] && [ -n "$SELECTED_MODEL" ]; then
  info "Ollama is the active provider. Checking local model: $SELECTED_MODEL"
  if ! run_as_app_user ollama show "$SELECTED_MODEL" >/dev/null 2>&1; then
    run_as_app_user ollama pull "$SELECTED_MODEL" || warning "Ollama model '$SELECTED_MODEL' could not be downloaded. Check the model name/tag and registry connection."
  else
    success "The selected model is already available locally."
  fi
elif [ "$ACTIVE_PROVIDER" = "litellm" ]; then
  info "LiteLLM is active. The '$SELECTED_MODEL' alias is not pulled directly by Ollama."
else
  info "Provider '$ACTIVE_PROVIDER' is active. The Ollama model download step is skipped."
fi

# Initialize Django and SIFO's raw SQLite/Git storage as the service account.
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" migrate --noinput
HAS_STAFF="$(run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from django.contrib.auth import get_user_model; print('yes' if get_user_model().objects.filter(is_staff=True).exists() else 'no')" | tail -n 1)"
if [ "$HAS_STAFF" != "yes" ]; then
  info "Create the SIFO administrator account. This account can manage additional LAN users."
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
  error "The web interface is not responding. Inspect logs with: $SUDO journalctl -u sifo-super-chat -n 100 --no-pager"
else
  success "SIFO Web UI is responding (HTTP $HTTP_STATUS)."
info "LAN access: http://<SERVER-LAN-IP>:7779 (authentication required)."
info "Create additional user accounts at /admin/ after signing in as administrator."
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

printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
printf '%b\\n' "$C_GREEN$C_BOLD  ✓ $M_DONE$C_RESET"
printf '%b\\n' "$C_WHITE  Local access:  http://127.0.0.1:7779$C_RESET"
printf '%b\\n' "$C_CYAN  LAN access:    http://<SERVER-LAN-IP>:7779$C_RESET"
printf '%b\\n' "$C_CYAN  User admin:    http://<SERVER-LAN-IP>:7779/admin/$C_RESET"
printf '%b\\n' "$C_DIM  To stop SIFO:   $SUDO systemctl stop sifo-super-chat$C_RESET"
printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
\\033[1;36m'; C_BLUE="${SUDO_USER:-${USER:-$(id -un)}}"
RUN_GROUP="$(id -gn "$RUN_USER" 2>/dev/null || id -gn)"
SUDO=""
[ "$(id -u)" -eq 0 ] || SUDO="sudo"
run_as_app_user() {
  if [ "$(id -un)" = "$RUN_USER" ]; then "$@"; else sudo -u "$RUN_USER" -- "$@"; fi
}
cd "$DIR"

for arg in "$@"; do
  if [ "$arg" = "--help" ] || [ "$arg" = "-h" ]; then
    printf '%s\\n' "Usage: sudo bash install.sh [--skip-voice] [--skip-ollama-install]"
    printf '%s\\n' "Interactive setup for Debian/Ubuntu. Existing .env, virtualenv, and user data are preserved."
    exit 0
  fi
done

# Installer requires an interactive terminal because it configures LAN access and
# creates the first administrator account. Fail clearly instead of hanging in CI.
if [ ! -t 0 ]; then
  error "An interactive terminal is required. Run: sudo bash install.sh" >&2
  exit 2
fi
if [ "$(id -u)" -ne 0 ] && ! command -v sudo >/dev/null 2>&1; then
  error "Run as root or install sudo first." >&2
  exit 2
fi
# Repair only the SIFO-owned sudoers fragment left by older broken installers.
# Keep a timestamped copy for diagnosis; never touch unrelated sudoers files.
SUDOERS_FILE="/etc/sudoers.d/sifo-system-stop"
if $SUDO test -f "$SUDOERS_FILE"; then
  if ! $SUDO visudo -cf "$SUDOERS_FILE" >/dev/null 2>&1; then
    $SUDO cp -a "$SUDOERS_FILE" "$SUDOERS_FILE.invalid-backup.$(date +%Y%m%d-%H%M%S)"
    $SUDO rm -f "$SUDOERS_FILE"
    warning "The previous SIFO sudoers fragment was invalid and has been backed up. A validated replacement will be created."
  fi
fi
if ! command -v apt-get >/dev/null 2>&1; then
  error "This installer supports Debian and Ubuntu systems using APT." >&2
  exit 2
fi

printf '%b\\n' "$C_CYAN$C_BOLD   🦉 SIFO SUPER CHAT$C_RESET" "$C_DIM  LOCAL AI WORKSPACE  •  SAFE INSTALLATION$C_RESET"
printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"

# The installer interface is intentionally English-only.
# Legacy --lang flags are accepted for command-line compatibility.
LC="en"
SKIP_VOICE_DOWNLOAD=0
SKIP_OLLAMA_INSTALL=0
for arg in "$@"; do
  case "$arg" in
    --lang=id|--lang=en) LC="en" ;;
    --skip-voice) SKIP_VOICE_DOWNLOAD=1 ;;
    --skip-ollama-install) SKIP_OLLAMA_INSTALL=1 ;;
    --help|-h)
      printf '%s\\n' "Usage: sudo bash install.sh [--skip-voice] [--skip-ollama-install]"
      printf '%s\\n' "English-only interactive setup. Existing .env, virtualenv, and user data are preserved."
      exit 0 ;;
    *) error "Unknown option: $arg"; exit 2 ;;
  esac
done
M_DEPS="Installing system dependencies..."
M_DONE="INSTALLATION COMPLETE!"

# Smart Detection
echo ""
step "01/06" "System scan and component detection"
SKIP_OLLAMA="n"
command -v ollama >/dev/null 2>&1 && SKIP_OLLAMA="y"
if [ "$SKIP_OLLAMA_INSTALL" = "1" ]; then
  command -v ollama >/dev/null 2>&1 || { error "Ollama was not found. Remove --skip-ollama-install or install Ollama before continuing." >&2; exit 2; }
  SKIP_OLLAMA="y"
fi
if [ "$LC" = "id" ]; then
  printf '%b' "$C_PURPLE Ollama is already installed. Reinstall it? [y/N]: $C_RESET"; read -r FULL
else
  printf '%b' "$C_PURPLE Ollama is already installed. Reinstall it? [y/N]: $C_RESET"; read -r FULL
fi
[[ "\${FULL:-n}" =~ ^[Yy]$ ]] && SKIP_OLLAMA="n"

# Execution
echo ""
step "02/06" "$M_DEPS"
$SUDO apt update && $SUDO apt install -y python3-venv python3-pip git curl mesa-vulkan-drivers vulkan-tools libavcodec-dev libavformat-dev libavutil-dev libswscale-dev libswresample-dev libavfilter-dev libavdevice-dev pkg-config build-essential python3-dev

echo ""
step "03/06" "Ollama runtime"
if [ "$SKIP_OLLAMA" = "n" ]; then curl -fsSL https://ollama.com/install.sh | sh; fi

echo ""
step "04/06" "Hardware acceleration detection"
BACKEND_INFO="$(python3 "$DIR/sifo-vulkan-detect.py" --format shell)"
printf '%s\n' "$BACKEND_INFO"
if printf '%s\n' "$BACKEND_INFO" | grep -qx 'SIFO_BACKEND=vulkan'; then
  SIFO_PROFILE="sifo-laptop-4gb"
  success "Mesa Vulkan detected. The Vulkan GPU backend will be preferred."
else
  SIFO_PROFILE="sifo-default"
  info "Mesa Vulkan was not detected. CPU mode will be used; CUDA and ROCm are not enabled."
fi
python3 sistem_tool.py terapkan --profil "$SIFO_PROFILE" --mode aman -b en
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
  success "SIFO Ollama backend settings applied. Other systemd overrides were preserved."
else
  warning "The Ollama systemd service was not detected. Backend settings may require manual configuration."
fi

# Keep private runtime configuration outside Git. Never overwrite an existing .env.
if [ ! -f .env ]; then
  cp .env.example .env
  chmod 600 .env
else
  cp -a .env ".env.backup.$(date +%Y%m%d-%H%M%S)"
  success "A timestamped backup of the existing .env file was created."
fi
if [ "$(id -un)" != "$RUN_USER" ]; then chown "$RUN_USER:$RUN_GROUP" .env; fi
chmod 600 .env

# DHCP-safe LAN mode: listen on all interfaces and let Django's
# LanHostValidationMiddleware accept only localhost/private LAN hosts.
echo ""
info "LAN access will listen on all network interfaces on port 7779."
info "No static server IP is required. Other devices can connect using the server's current LAN address."
python3 - <<'PYLAN'
import secrets
from pathlib import Path

env_path = Path(".env")
lines = env_path.read_text(encoding="utf-8").splitlines()
managed = {
    "DJANGO_ALLOWED_HOSTS", "DJANGO_CSRF_TRUSTED_ORIGINS",
    "DJANGO_DEBUG", "DJANGO_SECRET_KEY",
}
kept = [
    line for line in lines
    if not ( "=" in line and not line.lstrip().startswith("#")
             and line.split("=", 1)[0].strip() in managed )
]
values = {}
for line in lines:
    if "=" in line and not line.lstrip().startswith("#"):
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
kept.extend([
    "DJANGO_ALLOWED_HOSTS=*",
    "DJANGO_CSRF_TRUSTED_ORIGINS=",
    "DJANGO_DEBUG=0",
    "DJANGO_SECRET_KEY=" + (values.get("DJANGO_SECRET_KEY") or secrets.token_urlsafe(64)),
])
env_path.write_text("\n".join(kept) + "\n", encoding="utf-8")
print("DHCP-safe LAN access configured. No fixed IP address or hostname is required.")
PYLAN
chmod 600 .env

WEB_BIND_HOST="0.0.0.0"

printf '%b' "$C_PURPLE Optional LAN subnet for firewall access (for example, 192.168.1.0/24; leave blank to skip): $C_RESET"; read -r LAN_CIDR
if [ -n "$LAN_CIDR" ]; then
  SIFO_LAN_CIDR="$LAN_CIDR" python3 - <<'PYCIDR'
import ipaddress, os
ipaddress.ip_network(os.environ["SIFO_LAN_CIDR"], strict=False)
PYCIDR
  if command -v ufw >/dev/null 2>&1 && $SUDO ufw status | grep -q "Status: active"; then
    $SUDO ufw allow from "$LAN_CIDR" to any port 7779 proto tcp
    success "UFW firewall: port 7779 is allowed only from $LAN_CIDR."
  else
    warning "UFW is not active. If needed, apply this rule manually: ufw allow from $LAN_CIDR to any port 7779 proto tcp"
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
step "05/06" "Python environment and application dependencies"
if [ ! -x "venv/bin/python3" ]; then
  python3 -m venv venv
else
  info "Existing virtual environment found. It will be preserved and its dependencies updated."
  python3 -m venv --upgrade venv
fi
source venv/bin/activate
pip install --upgrade pip && pip install -r requirements.txt

# Optional offline voice assets; Whisper small is a large download.
DL_VOICE="n"
if [ "$SKIP_VOICE_DOWNLOAD" = "0" ]; then
  printf '%b' "$C_PURPLE Download Piper voice models (Indonesian and English) plus Whisper Small (approximately 500 MB)? [y/N]: $C_RESET"; read -r DL_VOICE || DL_VOICE="n"
fi
if [[ "$DL_VOICE" =~ ^[Yy]$ ]]; then
  run_as_app_user "$DIR/venv/bin/python3" - <<'PYVOICE' || warning "Voice model download failed. TTS/STT assets can be installed later."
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
step "06/06" "System services and first-run setup"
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
  error "visudo is unavailable; the sudoers rule cannot be validated safely."
  exit 1
fi
SUDOERS_TMP="$(mktemp)"
trap 'rm -f "$SUDOERS_TMP"' EXIT
printf '%s ALL=(root) NOPASSWD: /usr/local/sbin/sifo-system-stop\n' "$RUN_USER" > "$SUDOERS_TMP"
chmod 0440 "$SUDOERS_TMP"
# Validate the candidate before replacing any working sudoers configuration.
if ! $SUDO visudo -cf "$SUDOERS_TMP" >/dev/null; then
  error "The proposed SIFO sudoers rule is invalid. The existing configuration has been preserved."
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
run_as_app_user ollama pull nomic-embed-text || { warning "Could not download nomic-embed-text. Semantic vector memory is not ready yet."; }
# Pull the currently selected local model if configured; failure does not block web startup.
ACTIVE_PROVIDER="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("provider", "ollama"))' 2>/dev/null || echo ollama)"
SELECTED_MODEL="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("model", ""))' 2>/dev/null || true)"
if [ "$ACTIVE_PROVIDER" = "ollama" ] && [ -n "$SELECTED_MODEL" ]; then
  info "Ollama is the active provider. Checking local model: $SELECTED_MODEL"
  if ! run_as_app_user ollama show "$SELECTED_MODEL" >/dev/null 2>&1; then
    run_as_app_user ollama pull "$SELECTED_MODEL" || warning "Ollama model '$SELECTED_MODEL' could not be downloaded. Check the model name/tag and registry connection."
  else
    success "The selected model is already available locally."
  fi
elif [ "$ACTIVE_PROVIDER" = "litellm" ]; then
  info "LiteLLM is active. The '$SELECTED_MODEL' alias is not pulled directly by Ollama."
else
  info "Provider '$ACTIVE_PROVIDER' is active. The Ollama model download step is skipped."
fi

# Initialize Django and SIFO's raw SQLite/Git storage as the service account.
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" migrate --noinput
HAS_STAFF="$(run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from django.contrib.auth import get_user_model; print('yes' if get_user_model().objects.filter(is_staff=True).exists() else 'no')" | tail -n 1)"
if [ "$HAS_STAFF" != "yes" ]; then
  info "Create the SIFO administrator account. This account can manage additional LAN users."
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
  error "The web interface is not responding. Inspect logs with: $SUDO journalctl -u sifo-super-chat -n 100 --no-pager"
else
  success "SIFO Web UI is responding (HTTP $HTTP_STATUS)."
info "LAN access: http://<SERVER-LAN-IP>:7779 (authentication required)."
info "Create additional user accounts at /admin/ after signing in as administrator."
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

printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
printf '%b\\n' "$C_GREEN$C_BOLD  ✓ $M_DONE$C_RESET"
printf '%b\\n' "$C_WHITE  Local access:  http://127.0.0.1:7779$C_RESET"
printf '%b\\n' "$C_CYAN  LAN access:    http://<SERVER-LAN-IP>:7779$C_RESET"
printf '%b\\n' "$C_CYAN  User admin:    http://<SERVER-LAN-IP>:7779/admin/$C_RESET"
printf '%b\\n' "$C_DIM  To stop SIFO:   $SUDO systemctl stop sifo-super-chat$C_RESET"
printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
\\033[1;34m'; C_PURPLE="${SUDO_USER:-${USER:-$(id -un)}}"
RUN_GROUP="$(id -gn "$RUN_USER" 2>/dev/null || id -gn)"
SUDO=""
[ "$(id -u)" -eq 0 ] || SUDO="sudo"
run_as_app_user() {
  if [ "$(id -un)" = "$RUN_USER" ]; then "$@"; else sudo -u "$RUN_USER" -- "$@"; fi
}
cd "$DIR"

for arg in "$@"; do
  if [ "$arg" = "--help" ] || [ "$arg" = "-h" ]; then
    printf '%s\\n' "Usage: sudo bash install.sh [--skip-voice] [--skip-ollama-install]"
    printf '%s\\n' "Interactive setup for Debian/Ubuntu. Existing .env, virtualenv, and user data are preserved."
    exit 0
  fi
done

# Installer requires an interactive terminal because it configures LAN access and
# creates the first administrator account. Fail clearly instead of hanging in CI.
if [ ! -t 0 ]; then
  error "An interactive terminal is required. Run: sudo bash install.sh" >&2
  exit 2
fi
if [ "$(id -u)" -ne 0 ] && ! command -v sudo >/dev/null 2>&1; then
  error "Run as root or install sudo first." >&2
  exit 2
fi
# Repair only the SIFO-owned sudoers fragment left by older broken installers.
# Keep a timestamped copy for diagnosis; never touch unrelated sudoers files.
SUDOERS_FILE="/etc/sudoers.d/sifo-system-stop"
if $SUDO test -f "$SUDOERS_FILE"; then
  if ! $SUDO visudo -cf "$SUDOERS_FILE" >/dev/null 2>&1; then
    $SUDO cp -a "$SUDOERS_FILE" "$SUDOERS_FILE.invalid-backup.$(date +%Y%m%d-%H%M%S)"
    $SUDO rm -f "$SUDOERS_FILE"
    warning "The previous SIFO sudoers fragment was invalid and has been backed up. A validated replacement will be created."
  fi
fi
if ! command -v apt-get >/dev/null 2>&1; then
  error "This installer supports Debian and Ubuntu systems using APT." >&2
  exit 2
fi

printf '%b\\n' "$C_CYAN$C_BOLD   🦉 SIFO SUPER CHAT$C_RESET" "$C_DIM  LOCAL AI WORKSPACE  •  SAFE INSTALLATION$C_RESET"
printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"

# The installer interface is intentionally English-only.
# Legacy --lang flags are accepted for command-line compatibility.
LC="en"
SKIP_VOICE_DOWNLOAD=0
SKIP_OLLAMA_INSTALL=0
for arg in "$@"; do
  case "$arg" in
    --lang=id|--lang=en) LC="en" ;;
    --skip-voice) SKIP_VOICE_DOWNLOAD=1 ;;
    --skip-ollama-install) SKIP_OLLAMA_INSTALL=1 ;;
    --help|-h)
      printf '%s\\n' "Usage: sudo bash install.sh [--skip-voice] [--skip-ollama-install]"
      printf '%s\\n' "English-only interactive setup. Existing .env, virtualenv, and user data are preserved."
      exit 0 ;;
    *) error "Unknown option: $arg"; exit 2 ;;
  esac
done
M_DEPS="Installing system dependencies..."
M_DONE="INSTALLATION COMPLETE!"

# Smart Detection
echo ""
step "01/06" "System scan and component detection"
SKIP_OLLAMA="n"
command -v ollama >/dev/null 2>&1 && SKIP_OLLAMA="y"
if [ "$SKIP_OLLAMA_INSTALL" = "1" ]; then
  command -v ollama >/dev/null 2>&1 || { error "Ollama was not found. Remove --skip-ollama-install or install Ollama before continuing." >&2; exit 2; }
  SKIP_OLLAMA="y"
fi
if [ "$LC" = "id" ]; then
  printf '%b' "$C_PURPLE Ollama is already installed. Reinstall it? [y/N]: $C_RESET"; read -r FULL
else
  printf '%b' "$C_PURPLE Ollama is already installed. Reinstall it? [y/N]: $C_RESET"; read -r FULL
fi
[[ "\${FULL:-n}" =~ ^[Yy]$ ]] && SKIP_OLLAMA="n"

# Execution
echo ""
step "02/06" "$M_DEPS"
$SUDO apt update && $SUDO apt install -y python3-venv python3-pip git curl mesa-vulkan-drivers vulkan-tools libavcodec-dev libavformat-dev libavutil-dev libswscale-dev libswresample-dev libavfilter-dev libavdevice-dev pkg-config build-essential python3-dev

echo ""
step "03/06" "Ollama runtime"
if [ "$SKIP_OLLAMA" = "n" ]; then curl -fsSL https://ollama.com/install.sh | sh; fi

echo ""
step "04/06" "Hardware acceleration detection"
BACKEND_INFO="$(python3 "$DIR/sifo-vulkan-detect.py" --format shell)"
printf '%s\n' "$BACKEND_INFO"
if printf '%s\n' "$BACKEND_INFO" | grep -qx 'SIFO_BACKEND=vulkan'; then
  SIFO_PROFILE="sifo-laptop-4gb"
  success "Mesa Vulkan detected. The Vulkan GPU backend will be preferred."
else
  SIFO_PROFILE="sifo-default"
  info "Mesa Vulkan was not detected. CPU mode will be used; CUDA and ROCm are not enabled."
fi
python3 sistem_tool.py terapkan --profil "$SIFO_PROFILE" --mode aman -b en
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
  success "SIFO Ollama backend settings applied. Other systemd overrides were preserved."
else
  warning "The Ollama systemd service was not detected. Backend settings may require manual configuration."
fi

# Keep private runtime configuration outside Git. Never overwrite an existing .env.
if [ ! -f .env ]; then
  cp .env.example .env
  chmod 600 .env
else
  cp -a .env ".env.backup.$(date +%Y%m%d-%H%M%S)"
  success "A timestamped backup of the existing .env file was created."
fi
if [ "$(id -un)" != "$RUN_USER" ]; then chown "$RUN_USER:$RUN_GROUP" .env; fi
chmod 600 .env

# DHCP-safe LAN mode: listen on all interfaces and let Django's
# LanHostValidationMiddleware accept only localhost/private LAN hosts.
echo ""
info "LAN access will listen on all network interfaces on port 7779."
info "No static server IP is required. Other devices can connect using the server's current LAN address."
python3 - <<'PYLAN'
import secrets
from pathlib import Path

env_path = Path(".env")
lines = env_path.read_text(encoding="utf-8").splitlines()
managed = {
    "DJANGO_ALLOWED_HOSTS", "DJANGO_CSRF_TRUSTED_ORIGINS",
    "DJANGO_DEBUG", "DJANGO_SECRET_KEY",
}
kept = [
    line for line in lines
    if not ( "=" in line and not line.lstrip().startswith("#")
             and line.split("=", 1)[0].strip() in managed )
]
values = {}
for line in lines:
    if "=" in line and not line.lstrip().startswith("#"):
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
kept.extend([
    "DJANGO_ALLOWED_HOSTS=*",
    "DJANGO_CSRF_TRUSTED_ORIGINS=",
    "DJANGO_DEBUG=0",
    "DJANGO_SECRET_KEY=" + (values.get("DJANGO_SECRET_KEY") or secrets.token_urlsafe(64)),
])
env_path.write_text("\n".join(kept) + "\n", encoding="utf-8")
print("DHCP-safe LAN access configured. No fixed IP address or hostname is required.")
PYLAN
chmod 600 .env

WEB_BIND_HOST="0.0.0.0"

printf '%b' "$C_PURPLE Optional LAN subnet for firewall access (for example, 192.168.1.0/24; leave blank to skip): $C_RESET"; read -r LAN_CIDR
if [ -n "$LAN_CIDR" ]; then
  SIFO_LAN_CIDR="$LAN_CIDR" python3 - <<'PYCIDR'
import ipaddress, os
ipaddress.ip_network(os.environ["SIFO_LAN_CIDR"], strict=False)
PYCIDR
  if command -v ufw >/dev/null 2>&1 && $SUDO ufw status | grep -q "Status: active"; then
    $SUDO ufw allow from "$LAN_CIDR" to any port 7779 proto tcp
    success "UFW firewall: port 7779 is allowed only from $LAN_CIDR."
  else
    warning "UFW is not active. If needed, apply this rule manually: ufw allow from $LAN_CIDR to any port 7779 proto tcp"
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
step "05/06" "Python environment and application dependencies"
if [ ! -x "venv/bin/python3" ]; then
  python3 -m venv venv
else
  info "Existing virtual environment found. It will be preserved and its dependencies updated."
  python3 -m venv --upgrade venv
fi
source venv/bin/activate
pip install --upgrade pip && pip install -r requirements.txt

# Optional offline voice assets; Whisper small is a large download.
DL_VOICE="n"
if [ "$SKIP_VOICE_DOWNLOAD" = "0" ]; then
  printf '%b' "$C_PURPLE Download Piper voice models (Indonesian and English) plus Whisper Small (approximately 500 MB)? [y/N]: $C_RESET"; read -r DL_VOICE || DL_VOICE="n"
fi
if [[ "$DL_VOICE" =~ ^[Yy]$ ]]; then
  run_as_app_user "$DIR/venv/bin/python3" - <<'PYVOICE' || warning "Voice model download failed. TTS/STT assets can be installed later."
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
step "06/06" "System services and first-run setup"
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
  error "visudo is unavailable; the sudoers rule cannot be validated safely."
  exit 1
fi
SUDOERS_TMP="$(mktemp)"
trap 'rm -f "$SUDOERS_TMP"' EXIT
printf '%s ALL=(root) NOPASSWD: /usr/local/sbin/sifo-system-stop\n' "$RUN_USER" > "$SUDOERS_TMP"
chmod 0440 "$SUDOERS_TMP"
# Validate the candidate before replacing any working sudoers configuration.
if ! $SUDO visudo -cf "$SUDOERS_TMP" >/dev/null; then
  error "The proposed SIFO sudoers rule is invalid. The existing configuration has been preserved."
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
run_as_app_user ollama pull nomic-embed-text || { warning "Could not download nomic-embed-text. Semantic vector memory is not ready yet."; }
# Pull the currently selected local model if configured; failure does not block web startup.
ACTIVE_PROVIDER="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("provider", "ollama"))' 2>/dev/null || echo ollama)"
SELECTED_MODEL="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("model", ""))' 2>/dev/null || true)"
if [ "$ACTIVE_PROVIDER" = "ollama" ] && [ -n "$SELECTED_MODEL" ]; then
  info "Ollama is the active provider. Checking local model: $SELECTED_MODEL"
  if ! run_as_app_user ollama show "$SELECTED_MODEL" >/dev/null 2>&1; then
    run_as_app_user ollama pull "$SELECTED_MODEL" || warning "Ollama model '$SELECTED_MODEL' could not be downloaded. Check the model name/tag and registry connection."
  else
    success "The selected model is already available locally."
  fi
elif [ "$ACTIVE_PROVIDER" = "litellm" ]; then
  info "LiteLLM is active. The '$SELECTED_MODEL' alias is not pulled directly by Ollama."
else
  info "Provider '$ACTIVE_PROVIDER' is active. The Ollama model download step is skipped."
fi

# Initialize Django and SIFO's raw SQLite/Git storage as the service account.
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" migrate --noinput
HAS_STAFF="$(run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from django.contrib.auth import get_user_model; print('yes' if get_user_model().objects.filter(is_staff=True).exists() else 'no')" | tail -n 1)"
if [ "$HAS_STAFF" != "yes" ]; then
  info "Create the SIFO administrator account. This account can manage additional LAN users."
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
  error "The web interface is not responding. Inspect logs with: $SUDO journalctl -u sifo-super-chat -n 100 --no-pager"
else
  success "SIFO Web UI is responding (HTTP $HTTP_STATUS)."
info "LAN access: http://<SERVER-LAN-IP>:7779 (authentication required)."
info "Create additional user accounts at /admin/ after signing in as administrator."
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

printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
printf '%b\\n' "$C_GREEN$C_BOLD  ✓ $M_DONE$C_RESET"
printf '%b\\n' "$C_WHITE  Local access:  http://127.0.0.1:7779$C_RESET"
printf '%b\\n' "$C_CYAN  LAN access:    http://<SERVER-LAN-IP>:7779$C_RESET"
printf '%b\\n' "$C_CYAN  User admin:    http://<SERVER-LAN-IP>:7779/admin/$C_RESET"
printf '%b\\n' "$C_DIM  To stop SIFO:   $SUDO systemctl stop sifo-super-chat$C_RESET"
printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
\\033[1;35m'
  C_GREEN="${SUDO_USER:-${USER:-$(id -un)}}"
RUN_GROUP="$(id -gn "$RUN_USER" 2>/dev/null || id -gn)"
SUDO=""
[ "$(id -u)" -eq 0 ] || SUDO="sudo"
run_as_app_user() {
  if [ "$(id -un)" = "$RUN_USER" ]; then "$@"; else sudo -u "$RUN_USER" -- "$@"; fi
}
cd "$DIR"

for arg in "$@"; do
  if [ "$arg" = "--help" ] || [ "$arg" = "-h" ]; then
    printf '%s\\n' "Usage: sudo bash install.sh [--skip-voice] [--skip-ollama-install]"
    printf '%s\\n' "Interactive setup for Debian/Ubuntu. Existing .env, virtualenv, and user data are preserved."
    exit 0
  fi
done

# Installer requires an interactive terminal because it configures LAN access and
# creates the first administrator account. Fail clearly instead of hanging in CI.
if [ ! -t 0 ]; then
  error "An interactive terminal is required. Run: sudo bash install.sh" >&2
  exit 2
fi
if [ "$(id -u)" -ne 0 ] && ! command -v sudo >/dev/null 2>&1; then
  error "Run as root or install sudo first." >&2
  exit 2
fi
# Repair only the SIFO-owned sudoers fragment left by older broken installers.
# Keep a timestamped copy for diagnosis; never touch unrelated sudoers files.
SUDOERS_FILE="/etc/sudoers.d/sifo-system-stop"
if $SUDO test -f "$SUDOERS_FILE"; then
  if ! $SUDO visudo -cf "$SUDOERS_FILE" >/dev/null 2>&1; then
    $SUDO cp -a "$SUDOERS_FILE" "$SUDOERS_FILE.invalid-backup.$(date +%Y%m%d-%H%M%S)"
    $SUDO rm -f "$SUDOERS_FILE"
    warning "The previous SIFO sudoers fragment was invalid and has been backed up. A validated replacement will be created."
  fi
fi
if ! command -v apt-get >/dev/null 2>&1; then
  error "This installer supports Debian and Ubuntu systems using APT." >&2
  exit 2
fi

printf '%b\\n' "$C_CYAN$C_BOLD   🦉 SIFO SUPER CHAT$C_RESET" "$C_DIM  LOCAL AI WORKSPACE  •  SAFE INSTALLATION$C_RESET"
printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"

# The installer interface is intentionally English-only.
# Legacy --lang flags are accepted for command-line compatibility.
LC="en"
SKIP_VOICE_DOWNLOAD=0
SKIP_OLLAMA_INSTALL=0
for arg in "$@"; do
  case "$arg" in
    --lang=id|--lang=en) LC="en" ;;
    --skip-voice) SKIP_VOICE_DOWNLOAD=1 ;;
    --skip-ollama-install) SKIP_OLLAMA_INSTALL=1 ;;
    --help|-h)
      printf '%s\\n' "Usage: sudo bash install.sh [--skip-voice] [--skip-ollama-install]"
      printf '%s\\n' "English-only interactive setup. Existing .env, virtualenv, and user data are preserved."
      exit 0 ;;
    *) error "Unknown option: $arg"; exit 2 ;;
  esac
done
M_DEPS="Installing system dependencies..."
M_DONE="INSTALLATION COMPLETE!"

# Smart Detection
echo ""
step "01/06" "System scan and component detection"
SKIP_OLLAMA="n"
command -v ollama >/dev/null 2>&1 && SKIP_OLLAMA="y"
if [ "$SKIP_OLLAMA_INSTALL" = "1" ]; then
  command -v ollama >/dev/null 2>&1 || { error "Ollama was not found. Remove --skip-ollama-install or install Ollama before continuing." >&2; exit 2; }
  SKIP_OLLAMA="y"
fi
if [ "$LC" = "id" ]; then
  printf '%b' "$C_PURPLE Ollama is already installed. Reinstall it? [y/N]: $C_RESET"; read -r FULL
else
  printf '%b' "$C_PURPLE Ollama is already installed. Reinstall it? [y/N]: $C_RESET"; read -r FULL
fi
[[ "\${FULL:-n}" =~ ^[Yy]$ ]] && SKIP_OLLAMA="n"

# Execution
echo ""
step "02/06" "$M_DEPS"
$SUDO apt update && $SUDO apt install -y python3-venv python3-pip git curl mesa-vulkan-drivers vulkan-tools libavcodec-dev libavformat-dev libavutil-dev libswscale-dev libswresample-dev libavfilter-dev libavdevice-dev pkg-config build-essential python3-dev

echo ""
step "03/06" "Ollama runtime"
if [ "$SKIP_OLLAMA" = "n" ]; then curl -fsSL https://ollama.com/install.sh | sh; fi

echo ""
step "04/06" "Hardware acceleration detection"
BACKEND_INFO="$(python3 "$DIR/sifo-vulkan-detect.py" --format shell)"
printf '%s\n' "$BACKEND_INFO"
if printf '%s\n' "$BACKEND_INFO" | grep -qx 'SIFO_BACKEND=vulkan'; then
  SIFO_PROFILE="sifo-laptop-4gb"
  success "Mesa Vulkan detected. The Vulkan GPU backend will be preferred."
else
  SIFO_PROFILE="sifo-default"
  info "Mesa Vulkan was not detected. CPU mode will be used; CUDA and ROCm are not enabled."
fi
python3 sistem_tool.py terapkan --profil "$SIFO_PROFILE" --mode aman -b en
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
  success "SIFO Ollama backend settings applied. Other systemd overrides were preserved."
else
  warning "The Ollama systemd service was not detected. Backend settings may require manual configuration."
fi

# Keep private runtime configuration outside Git. Never overwrite an existing .env.
if [ ! -f .env ]; then
  cp .env.example .env
  chmod 600 .env
else
  cp -a .env ".env.backup.$(date +%Y%m%d-%H%M%S)"
  success "A timestamped backup of the existing .env file was created."
fi
if [ "$(id -un)" != "$RUN_USER" ]; then chown "$RUN_USER:$RUN_GROUP" .env; fi
chmod 600 .env

# DHCP-safe LAN mode: listen on all interfaces and let Django's
# LanHostValidationMiddleware accept only localhost/private LAN hosts.
echo ""
info "LAN access will listen on all network interfaces on port 7779."
info "No static server IP is required. Other devices can connect using the server's current LAN address."
python3 - <<'PYLAN'
import secrets
from pathlib import Path

env_path = Path(".env")
lines = env_path.read_text(encoding="utf-8").splitlines()
managed = {
    "DJANGO_ALLOWED_HOSTS", "DJANGO_CSRF_TRUSTED_ORIGINS",
    "DJANGO_DEBUG", "DJANGO_SECRET_KEY",
}
kept = [
    line for line in lines
    if not ( "=" in line and not line.lstrip().startswith("#")
             and line.split("=", 1)[0].strip() in managed )
]
values = {}
for line in lines:
    if "=" in line and not line.lstrip().startswith("#"):
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
kept.extend([
    "DJANGO_ALLOWED_HOSTS=*",
    "DJANGO_CSRF_TRUSTED_ORIGINS=",
    "DJANGO_DEBUG=0",
    "DJANGO_SECRET_KEY=" + (values.get("DJANGO_SECRET_KEY") or secrets.token_urlsafe(64)),
])
env_path.write_text("\n".join(kept) + "\n", encoding="utf-8")
print("DHCP-safe LAN access configured. No fixed IP address or hostname is required.")
PYLAN
chmod 600 .env

WEB_BIND_HOST="0.0.0.0"

printf '%b' "$C_PURPLE Optional LAN subnet for firewall access (for example, 192.168.1.0/24; leave blank to skip): $C_RESET"; read -r LAN_CIDR
if [ -n "$LAN_CIDR" ]; then
  SIFO_LAN_CIDR="$LAN_CIDR" python3 - <<'PYCIDR'
import ipaddress, os
ipaddress.ip_network(os.environ["SIFO_LAN_CIDR"], strict=False)
PYCIDR
  if command -v ufw >/dev/null 2>&1 && $SUDO ufw status | grep -q "Status: active"; then
    $SUDO ufw allow from "$LAN_CIDR" to any port 7779 proto tcp
    success "UFW firewall: port 7779 is allowed only from $LAN_CIDR."
  else
    warning "UFW is not active. If needed, apply this rule manually: ufw allow from $LAN_CIDR to any port 7779 proto tcp"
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
step "05/06" "Python environment and application dependencies"
if [ ! -x "venv/bin/python3" ]; then
  python3 -m venv venv
else
  info "Existing virtual environment found. It will be preserved and its dependencies updated."
  python3 -m venv --upgrade venv
fi
source venv/bin/activate
pip install --upgrade pip && pip install -r requirements.txt

# Optional offline voice assets; Whisper small is a large download.
DL_VOICE="n"
if [ "$SKIP_VOICE_DOWNLOAD" = "0" ]; then
  printf '%b' "$C_PURPLE Download Piper voice models (Indonesian and English) plus Whisper Small (approximately 500 MB)? [y/N]: $C_RESET"; read -r DL_VOICE || DL_VOICE="n"
fi
if [[ "$DL_VOICE" =~ ^[Yy]$ ]]; then
  run_as_app_user "$DIR/venv/bin/python3" - <<'PYVOICE' || warning "Voice model download failed. TTS/STT assets can be installed later."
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
step "06/06" "System services and first-run setup"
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
  error "visudo is unavailable; the sudoers rule cannot be validated safely."
  exit 1
fi
SUDOERS_TMP="$(mktemp)"
trap 'rm -f "$SUDOERS_TMP"' EXIT
printf '%s ALL=(root) NOPASSWD: /usr/local/sbin/sifo-system-stop\n' "$RUN_USER" > "$SUDOERS_TMP"
chmod 0440 "$SUDOERS_TMP"
# Validate the candidate before replacing any working sudoers configuration.
if ! $SUDO visudo -cf "$SUDOERS_TMP" >/dev/null; then
  error "The proposed SIFO sudoers rule is invalid. The existing configuration has been preserved."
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
run_as_app_user ollama pull nomic-embed-text || { warning "Could not download nomic-embed-text. Semantic vector memory is not ready yet."; }
# Pull the currently selected local model if configured; failure does not block web startup.
ACTIVE_PROVIDER="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("provider", "ollama"))' 2>/dev/null || echo ollama)"
SELECTED_MODEL="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("model", ""))' 2>/dev/null || true)"
if [ "$ACTIVE_PROVIDER" = "ollama" ] && [ -n "$SELECTED_MODEL" ]; then
  info "Ollama is the active provider. Checking local model: $SELECTED_MODEL"
  if ! run_as_app_user ollama show "$SELECTED_MODEL" >/dev/null 2>&1; then
    run_as_app_user ollama pull "$SELECTED_MODEL" || warning "Ollama model '$SELECTED_MODEL' could not be downloaded. Check the model name/tag and registry connection."
  else
    success "The selected model is already available locally."
  fi
elif [ "$ACTIVE_PROVIDER" = "litellm" ]; then
  info "LiteLLM is active. The '$SELECTED_MODEL' alias is not pulled directly by Ollama."
else
  info "Provider '$ACTIVE_PROVIDER' is active. The Ollama model download step is skipped."
fi

# Initialize Django and SIFO's raw SQLite/Git storage as the service account.
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" migrate --noinput
HAS_STAFF="$(run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from django.contrib.auth import get_user_model; print('yes' if get_user_model().objects.filter(is_staff=True).exists() else 'no')" | tail -n 1)"
if [ "$HAS_STAFF" != "yes" ]; then
  info "Create the SIFO administrator account. This account can manage additional LAN users."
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
  error "The web interface is not responding. Inspect logs with: $SUDO journalctl -u sifo-super-chat -n 100 --no-pager"
else
  success "SIFO Web UI is responding (HTTP $HTTP_STATUS)."
info "LAN access: http://<SERVER-LAN-IP>:7779 (authentication required)."
info "Create additional user accounts at /admin/ after signing in as administrator."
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

printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
printf '%b\\n' "$C_GREEN$C_BOLD  ✓ $M_DONE$C_RESET"
printf '%b\\n' "$C_WHITE  Local access:  http://127.0.0.1:7779$C_RESET"
printf '%b\\n' "$C_CYAN  LAN access:    http://<SERVER-LAN-IP>:7779$C_RESET"
printf '%b\\n' "$C_CYAN  User admin:    http://<SERVER-LAN-IP>:7779/admin/$C_RESET"
printf '%b\\n' "$C_DIM  To stop SIFO:   $SUDO systemctl stop sifo-super-chat$C_RESET"
printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
\\033[1;32m'; C_YELLOW="${SUDO_USER:-${USER:-$(id -un)}}"
RUN_GROUP="$(id -gn "$RUN_USER" 2>/dev/null || id -gn)"
SUDO=""
[ "$(id -u)" -eq 0 ] || SUDO="sudo"
run_as_app_user() {
  if [ "$(id -un)" = "$RUN_USER" ]; then "$@"; else sudo -u "$RUN_USER" -- "$@"; fi
}
cd "$DIR"

for arg in "$@"; do
  if [ "$arg" = "--help" ] || [ "$arg" = "-h" ]; then
    printf '%s\\n' "Usage: sudo bash install.sh [--skip-voice] [--skip-ollama-install]"
    printf '%s\\n' "Interactive setup for Debian/Ubuntu. Existing .env, virtualenv, and user data are preserved."
    exit 0
  fi
done

# Installer requires an interactive terminal because it configures LAN access and
# creates the first administrator account. Fail clearly instead of hanging in CI.
if [ ! -t 0 ]; then
  error "An interactive terminal is required. Run: sudo bash install.sh" >&2
  exit 2
fi
if [ "$(id -u)" -ne 0 ] && ! command -v sudo >/dev/null 2>&1; then
  error "Run as root or install sudo first." >&2
  exit 2
fi
# Repair only the SIFO-owned sudoers fragment left by older broken installers.
# Keep a timestamped copy for diagnosis; never touch unrelated sudoers files.
SUDOERS_FILE="/etc/sudoers.d/sifo-system-stop"
if $SUDO test -f "$SUDOERS_FILE"; then
  if ! $SUDO visudo -cf "$SUDOERS_FILE" >/dev/null 2>&1; then
    $SUDO cp -a "$SUDOERS_FILE" "$SUDOERS_FILE.invalid-backup.$(date +%Y%m%d-%H%M%S)"
    $SUDO rm -f "$SUDOERS_FILE"
    warning "The previous SIFO sudoers fragment was invalid and has been backed up. A validated replacement will be created."
  fi
fi
if ! command -v apt-get >/dev/null 2>&1; then
  error "This installer supports Debian and Ubuntu systems using APT." >&2
  exit 2
fi

printf '%b\\n' "$C_CYAN$C_BOLD   🦉 SIFO SUPER CHAT$C_RESET" "$C_DIM  LOCAL AI WORKSPACE  •  SAFE INSTALLATION$C_RESET"
printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"

# The installer interface is intentionally English-only.
# Legacy --lang flags are accepted for command-line compatibility.
LC="en"
SKIP_VOICE_DOWNLOAD=0
SKIP_OLLAMA_INSTALL=0
for arg in "$@"; do
  case "$arg" in
    --lang=id|--lang=en) LC="en" ;;
    --skip-voice) SKIP_VOICE_DOWNLOAD=1 ;;
    --skip-ollama-install) SKIP_OLLAMA_INSTALL=1 ;;
    --help|-h)
      printf '%s\\n' "Usage: sudo bash install.sh [--skip-voice] [--skip-ollama-install]"
      printf '%s\\n' "English-only interactive setup. Existing .env, virtualenv, and user data are preserved."
      exit 0 ;;
    *) error "Unknown option: $arg"; exit 2 ;;
  esac
done
M_DEPS="Installing system dependencies..."
M_DONE="INSTALLATION COMPLETE!"

# Smart Detection
echo ""
step "01/06" "System scan and component detection"
SKIP_OLLAMA="n"
command -v ollama >/dev/null 2>&1 && SKIP_OLLAMA="y"
if [ "$SKIP_OLLAMA_INSTALL" = "1" ]; then
  command -v ollama >/dev/null 2>&1 || { error "Ollama was not found. Remove --skip-ollama-install or install Ollama before continuing." >&2; exit 2; }
  SKIP_OLLAMA="y"
fi
if [ "$LC" = "id" ]; then
  printf '%b' "$C_PURPLE Ollama is already installed. Reinstall it? [y/N]: $C_RESET"; read -r FULL
else
  printf '%b' "$C_PURPLE Ollama is already installed. Reinstall it? [y/N]: $C_RESET"; read -r FULL
fi
[[ "\${FULL:-n}" =~ ^[Yy]$ ]] && SKIP_OLLAMA="n"

# Execution
echo ""
step "02/06" "$M_DEPS"
$SUDO apt update && $SUDO apt install -y python3-venv python3-pip git curl mesa-vulkan-drivers vulkan-tools libavcodec-dev libavformat-dev libavutil-dev libswscale-dev libswresample-dev libavfilter-dev libavdevice-dev pkg-config build-essential python3-dev

echo ""
step "03/06" "Ollama runtime"
if [ "$SKIP_OLLAMA" = "n" ]; then curl -fsSL https://ollama.com/install.sh | sh; fi

echo ""
step "04/06" "Hardware acceleration detection"
BACKEND_INFO="$(python3 "$DIR/sifo-vulkan-detect.py" --format shell)"
printf '%s\n' "$BACKEND_INFO"
if printf '%s\n' "$BACKEND_INFO" | grep -qx 'SIFO_BACKEND=vulkan'; then
  SIFO_PROFILE="sifo-laptop-4gb"
  success "Mesa Vulkan detected. The Vulkan GPU backend will be preferred."
else
  SIFO_PROFILE="sifo-default"
  info "Mesa Vulkan was not detected. CPU mode will be used; CUDA and ROCm are not enabled."
fi
python3 sistem_tool.py terapkan --profil "$SIFO_PROFILE" --mode aman -b en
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
  success "SIFO Ollama backend settings applied. Other systemd overrides were preserved."
else
  warning "The Ollama systemd service was not detected. Backend settings may require manual configuration."
fi

# Keep private runtime configuration outside Git. Never overwrite an existing .env.
if [ ! -f .env ]; then
  cp .env.example .env
  chmod 600 .env
else
  cp -a .env ".env.backup.$(date +%Y%m%d-%H%M%S)"
  success "A timestamped backup of the existing .env file was created."
fi
if [ "$(id -un)" != "$RUN_USER" ]; then chown "$RUN_USER:$RUN_GROUP" .env; fi
chmod 600 .env

# DHCP-safe LAN mode: listen on all interfaces and let Django's
# LanHostValidationMiddleware accept only localhost/private LAN hosts.
echo ""
info "LAN access will listen on all network interfaces on port 7779."
info "No static server IP is required. Other devices can connect using the server's current LAN address."
python3 - <<'PYLAN'
import secrets
from pathlib import Path

env_path = Path(".env")
lines = env_path.read_text(encoding="utf-8").splitlines()
managed = {
    "DJANGO_ALLOWED_HOSTS", "DJANGO_CSRF_TRUSTED_ORIGINS",
    "DJANGO_DEBUG", "DJANGO_SECRET_KEY",
}
kept = [
    line for line in lines
    if not ( "=" in line and not line.lstrip().startswith("#")
             and line.split("=", 1)[0].strip() in managed )
]
values = {}
for line in lines:
    if "=" in line and not line.lstrip().startswith("#"):
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
kept.extend([
    "DJANGO_ALLOWED_HOSTS=*",
    "DJANGO_CSRF_TRUSTED_ORIGINS=",
    "DJANGO_DEBUG=0",
    "DJANGO_SECRET_KEY=" + (values.get("DJANGO_SECRET_KEY") or secrets.token_urlsafe(64)),
])
env_path.write_text("\n".join(kept) + "\n", encoding="utf-8")
print("DHCP-safe LAN access configured. No fixed IP address or hostname is required.")
PYLAN
chmod 600 .env

WEB_BIND_HOST="0.0.0.0"

printf '%b' "$C_PURPLE Optional LAN subnet for firewall access (for example, 192.168.1.0/24; leave blank to skip): $C_RESET"; read -r LAN_CIDR
if [ -n "$LAN_CIDR" ]; then
  SIFO_LAN_CIDR="$LAN_CIDR" python3 - <<'PYCIDR'
import ipaddress, os
ipaddress.ip_network(os.environ["SIFO_LAN_CIDR"], strict=False)
PYCIDR
  if command -v ufw >/dev/null 2>&1 && $SUDO ufw status | grep -q "Status: active"; then
    $SUDO ufw allow from "$LAN_CIDR" to any port 7779 proto tcp
    success "UFW firewall: port 7779 is allowed only from $LAN_CIDR."
  else
    warning "UFW is not active. If needed, apply this rule manually: ufw allow from $LAN_CIDR to any port 7779 proto tcp"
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
step "05/06" "Python environment and application dependencies"
if [ ! -x "venv/bin/python3" ]; then
  python3 -m venv venv
else
  info "Existing virtual environment found. It will be preserved and its dependencies updated."
  python3 -m venv --upgrade venv
fi
source venv/bin/activate
pip install --upgrade pip && pip install -r requirements.txt

# Optional offline voice assets; Whisper small is a large download.
DL_VOICE="n"
if [ "$SKIP_VOICE_DOWNLOAD" = "0" ]; then
  printf '%b' "$C_PURPLE Download Piper voice models (Indonesian and English) plus Whisper Small (approximately 500 MB)? [y/N]: $C_RESET"; read -r DL_VOICE || DL_VOICE="n"
fi
if [[ "$DL_VOICE" =~ ^[Yy]$ ]]; then
  run_as_app_user "$DIR/venv/bin/python3" - <<'PYVOICE' || warning "Voice model download failed. TTS/STT assets can be installed later."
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
step "06/06" "System services and first-run setup"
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
  error "visudo is unavailable; the sudoers rule cannot be validated safely."
  exit 1
fi
SUDOERS_TMP="$(mktemp)"
trap 'rm -f "$SUDOERS_TMP"' EXIT
printf '%s ALL=(root) NOPASSWD: /usr/local/sbin/sifo-system-stop\n' "$RUN_USER" > "$SUDOERS_TMP"
chmod 0440 "$SUDOERS_TMP"
# Validate the candidate before replacing any working sudoers configuration.
if ! $SUDO visudo -cf "$SUDOERS_TMP" >/dev/null; then
  error "The proposed SIFO sudoers rule is invalid. The existing configuration has been preserved."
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
run_as_app_user ollama pull nomic-embed-text || { warning "Could not download nomic-embed-text. Semantic vector memory is not ready yet."; }
# Pull the currently selected local model if configured; failure does not block web startup.
ACTIVE_PROVIDER="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("provider", "ollama"))' 2>/dev/null || echo ollama)"
SELECTED_MODEL="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("model", ""))' 2>/dev/null || true)"
if [ "$ACTIVE_PROVIDER" = "ollama" ] && [ -n "$SELECTED_MODEL" ]; then
  info "Ollama is the active provider. Checking local model: $SELECTED_MODEL"
  if ! run_as_app_user ollama show "$SELECTED_MODEL" >/dev/null 2>&1; then
    run_as_app_user ollama pull "$SELECTED_MODEL" || warning "Ollama model '$SELECTED_MODEL' could not be downloaded. Check the model name/tag and registry connection."
  else
    success "The selected model is already available locally."
  fi
elif [ "$ACTIVE_PROVIDER" = "litellm" ]; then
  info "LiteLLM is active. The '$SELECTED_MODEL' alias is not pulled directly by Ollama."
else
  info "Provider '$ACTIVE_PROVIDER' is active. The Ollama model download step is skipped."
fi

# Initialize Django and SIFO's raw SQLite/Git storage as the service account.
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" migrate --noinput
HAS_STAFF="$(run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from django.contrib.auth import get_user_model; print('yes' if get_user_model().objects.filter(is_staff=True).exists() else 'no')" | tail -n 1)"
if [ "$HAS_STAFF" != "yes" ]; then
  info "Create the SIFO administrator account. This account can manage additional LAN users."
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
  error "The web interface is not responding. Inspect logs with: $SUDO journalctl -u sifo-super-chat -n 100 --no-pager"
else
  success "SIFO Web UI is responding (HTTP $HTTP_STATUS)."
info "LAN access: http://<SERVER-LAN-IP>:7779 (authentication required)."
info "Create additional user accounts at /admin/ after signing in as administrator."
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

printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
printf '%b\\n' "$C_GREEN$C_BOLD  ✓ $M_DONE$C_RESET"
printf '%b\\n' "$C_WHITE  Local access:  http://127.0.0.1:7779$C_RESET"
printf '%b\\n' "$C_CYAN  LAN access:    http://<SERVER-LAN-IP>:7779$C_RESET"
printf '%b\\n' "$C_CYAN  User admin:    http://<SERVER-LAN-IP>:7779/admin/$C_RESET"
printf '%b\\n' "$C_DIM  To stop SIFO:   $SUDO systemctl stop sifo-super-chat$C_RESET"
printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
\\033[1;33m'; C_RED="${SUDO_USER:-${USER:-$(id -un)}}"
RUN_GROUP="$(id -gn "$RUN_USER" 2>/dev/null || id -gn)"
SUDO=""
[ "$(id -u)" -eq 0 ] || SUDO="sudo"
run_as_app_user() {
  if [ "$(id -un)" = "$RUN_USER" ]; then "$@"; else sudo -u "$RUN_USER" -- "$@"; fi
}
cd "$DIR"

for arg in "$@"; do
  if [ "$arg" = "--help" ] || [ "$arg" = "-h" ]; then
    printf '%s\\n' "Usage: sudo bash install.sh [--skip-voice] [--skip-ollama-install]"
    printf '%s\\n' "Interactive setup for Debian/Ubuntu. Existing .env, virtualenv, and user data are preserved."
    exit 0
  fi
done

# Installer requires an interactive terminal because it configures LAN access and
# creates the first administrator account. Fail clearly instead of hanging in CI.
if [ ! -t 0 ]; then
  error "An interactive terminal is required. Run: sudo bash install.sh" >&2
  exit 2
fi
if [ "$(id -u)" -ne 0 ] && ! command -v sudo >/dev/null 2>&1; then
  error "Run as root or install sudo first." >&2
  exit 2
fi
# Repair only the SIFO-owned sudoers fragment left by older broken installers.
# Keep a timestamped copy for diagnosis; never touch unrelated sudoers files.
SUDOERS_FILE="/etc/sudoers.d/sifo-system-stop"
if $SUDO test -f "$SUDOERS_FILE"; then
  if ! $SUDO visudo -cf "$SUDOERS_FILE" >/dev/null 2>&1; then
    $SUDO cp -a "$SUDOERS_FILE" "$SUDOERS_FILE.invalid-backup.$(date +%Y%m%d-%H%M%S)"
    $SUDO rm -f "$SUDOERS_FILE"
    warning "The previous SIFO sudoers fragment was invalid and has been backed up. A validated replacement will be created."
  fi
fi
if ! command -v apt-get >/dev/null 2>&1; then
  error "This installer supports Debian and Ubuntu systems using APT." >&2
  exit 2
fi

printf '%b\\n' "$C_CYAN$C_BOLD   🦉 SIFO SUPER CHAT$C_RESET" "$C_DIM  LOCAL AI WORKSPACE  •  SAFE INSTALLATION$C_RESET"
printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"

# The installer interface is intentionally English-only.
# Legacy --lang flags are accepted for command-line compatibility.
LC="en"
SKIP_VOICE_DOWNLOAD=0
SKIP_OLLAMA_INSTALL=0
for arg in "$@"; do
  case "$arg" in
    --lang=id|--lang=en) LC="en" ;;
    --skip-voice) SKIP_VOICE_DOWNLOAD=1 ;;
    --skip-ollama-install) SKIP_OLLAMA_INSTALL=1 ;;
    --help|-h)
      printf '%s\\n' "Usage: sudo bash install.sh [--skip-voice] [--skip-ollama-install]"
      printf '%s\\n' "English-only interactive setup. Existing .env, virtualenv, and user data are preserved."
      exit 0 ;;
    *) error "Unknown option: $arg"; exit 2 ;;
  esac
done
M_DEPS="Installing system dependencies..."
M_DONE="INSTALLATION COMPLETE!"

# Smart Detection
echo ""
step "01/06" "System scan and component detection"
SKIP_OLLAMA="n"
command -v ollama >/dev/null 2>&1 && SKIP_OLLAMA="y"
if [ "$SKIP_OLLAMA_INSTALL" = "1" ]; then
  command -v ollama >/dev/null 2>&1 || { error "Ollama was not found. Remove --skip-ollama-install or install Ollama before continuing." >&2; exit 2; }
  SKIP_OLLAMA="y"
fi
if [ "$LC" = "id" ]; then
  printf '%b' "$C_PURPLE Ollama is already installed. Reinstall it? [y/N]: $C_RESET"; read -r FULL
else
  printf '%b' "$C_PURPLE Ollama is already installed. Reinstall it? [y/N]: $C_RESET"; read -r FULL
fi
[[ "\${FULL:-n}" =~ ^[Yy]$ ]] && SKIP_OLLAMA="n"

# Execution
echo ""
step "02/06" "$M_DEPS"
$SUDO apt update && $SUDO apt install -y python3-venv python3-pip git curl mesa-vulkan-drivers vulkan-tools libavcodec-dev libavformat-dev libavutil-dev libswscale-dev libswresample-dev libavfilter-dev libavdevice-dev pkg-config build-essential python3-dev

echo ""
step "03/06" "Ollama runtime"
if [ "$SKIP_OLLAMA" = "n" ]; then curl -fsSL https://ollama.com/install.sh | sh; fi

echo ""
step "04/06" "Hardware acceleration detection"
BACKEND_INFO="$(python3 "$DIR/sifo-vulkan-detect.py" --format shell)"
printf '%s\n' "$BACKEND_INFO"
if printf '%s\n' "$BACKEND_INFO" | grep -qx 'SIFO_BACKEND=vulkan'; then
  SIFO_PROFILE="sifo-laptop-4gb"
  success "Mesa Vulkan detected. The Vulkan GPU backend will be preferred."
else
  SIFO_PROFILE="sifo-default"
  info "Mesa Vulkan was not detected. CPU mode will be used; CUDA and ROCm are not enabled."
fi
python3 sistem_tool.py terapkan --profil "$SIFO_PROFILE" --mode aman -b en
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
  success "SIFO Ollama backend settings applied. Other systemd overrides were preserved."
else
  warning "The Ollama systemd service was not detected. Backend settings may require manual configuration."
fi

# Keep private runtime configuration outside Git. Never overwrite an existing .env.
if [ ! -f .env ]; then
  cp .env.example .env
  chmod 600 .env
else
  cp -a .env ".env.backup.$(date +%Y%m%d-%H%M%S)"
  success "A timestamped backup of the existing .env file was created."
fi
if [ "$(id -un)" != "$RUN_USER" ]; then chown "$RUN_USER:$RUN_GROUP" .env; fi
chmod 600 .env

# DHCP-safe LAN mode: listen on all interfaces and let Django's
# LanHostValidationMiddleware accept only localhost/private LAN hosts.
echo ""
info "LAN access will listen on all network interfaces on port 7779."
info "No static server IP is required. Other devices can connect using the server's current LAN address."
python3 - <<'PYLAN'
import secrets
from pathlib import Path

env_path = Path(".env")
lines = env_path.read_text(encoding="utf-8").splitlines()
managed = {
    "DJANGO_ALLOWED_HOSTS", "DJANGO_CSRF_TRUSTED_ORIGINS",
    "DJANGO_DEBUG", "DJANGO_SECRET_KEY",
}
kept = [
    line for line in lines
    if not ( "=" in line and not line.lstrip().startswith("#")
             and line.split("=", 1)[0].strip() in managed )
]
values = {}
for line in lines:
    if "=" in line and not line.lstrip().startswith("#"):
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
kept.extend([
    "DJANGO_ALLOWED_HOSTS=*",
    "DJANGO_CSRF_TRUSTED_ORIGINS=",
    "DJANGO_DEBUG=0",
    "DJANGO_SECRET_KEY=" + (values.get("DJANGO_SECRET_KEY") or secrets.token_urlsafe(64)),
])
env_path.write_text("\n".join(kept) + "\n", encoding="utf-8")
print("DHCP-safe LAN access configured. No fixed IP address or hostname is required.")
PYLAN
chmod 600 .env

WEB_BIND_HOST="0.0.0.0"

printf '%b' "$C_PURPLE Optional LAN subnet for firewall access (for example, 192.168.1.0/24; leave blank to skip): $C_RESET"; read -r LAN_CIDR
if [ -n "$LAN_CIDR" ]; then
  SIFO_LAN_CIDR="$LAN_CIDR" python3 - <<'PYCIDR'
import ipaddress, os
ipaddress.ip_network(os.environ["SIFO_LAN_CIDR"], strict=False)
PYCIDR
  if command -v ufw >/dev/null 2>&1 && $SUDO ufw status | grep -q "Status: active"; then
    $SUDO ufw allow from "$LAN_CIDR" to any port 7779 proto tcp
    success "UFW firewall: port 7779 is allowed only from $LAN_CIDR."
  else
    warning "UFW is not active. If needed, apply this rule manually: ufw allow from $LAN_CIDR to any port 7779 proto tcp"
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
step "05/06" "Python environment and application dependencies"
if [ ! -x "venv/bin/python3" ]; then
  python3 -m venv venv
else
  info "Existing virtual environment found. It will be preserved and its dependencies updated."
  python3 -m venv --upgrade venv
fi
source venv/bin/activate
pip install --upgrade pip && pip install -r requirements.txt

# Optional offline voice assets; Whisper small is a large download.
DL_VOICE="n"
if [ "$SKIP_VOICE_DOWNLOAD" = "0" ]; then
  printf '%b' "$C_PURPLE Download Piper voice models (Indonesian and English) plus Whisper Small (approximately 500 MB)? [y/N]: $C_RESET"; read -r DL_VOICE || DL_VOICE="n"
fi
if [[ "$DL_VOICE" =~ ^[Yy]$ ]]; then
  run_as_app_user "$DIR/venv/bin/python3" - <<'PYVOICE' || warning "Voice model download failed. TTS/STT assets can be installed later."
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
step "06/06" "System services and first-run setup"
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
  error "visudo is unavailable; the sudoers rule cannot be validated safely."
  exit 1
fi
SUDOERS_TMP="$(mktemp)"
trap 'rm -f "$SUDOERS_TMP"' EXIT
printf '%s ALL=(root) NOPASSWD: /usr/local/sbin/sifo-system-stop\n' "$RUN_USER" > "$SUDOERS_TMP"
chmod 0440 "$SUDOERS_TMP"
# Validate the candidate before replacing any working sudoers configuration.
if ! $SUDO visudo -cf "$SUDOERS_TMP" >/dev/null; then
  error "The proposed SIFO sudoers rule is invalid. The existing configuration has been preserved."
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
run_as_app_user ollama pull nomic-embed-text || { warning "Could not download nomic-embed-text. Semantic vector memory is not ready yet."; }
# Pull the currently selected local model if configured; failure does not block web startup.
ACTIVE_PROVIDER="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("provider", "ollama"))' 2>/dev/null || echo ollama)"
SELECTED_MODEL="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("model", ""))' 2>/dev/null || true)"
if [ "$ACTIVE_PROVIDER" = "ollama" ] && [ -n "$SELECTED_MODEL" ]; then
  info "Ollama is the active provider. Checking local model: $SELECTED_MODEL"
  if ! run_as_app_user ollama show "$SELECTED_MODEL" >/dev/null 2>&1; then
    run_as_app_user ollama pull "$SELECTED_MODEL" || warning "Ollama model '$SELECTED_MODEL' could not be downloaded. Check the model name/tag and registry connection."
  else
    success "The selected model is already available locally."
  fi
elif [ "$ACTIVE_PROVIDER" = "litellm" ]; then
  info "LiteLLM is active. The '$SELECTED_MODEL' alias is not pulled directly by Ollama."
else
  info "Provider '$ACTIVE_PROVIDER' is active. The Ollama model download step is skipped."
fi

# Initialize Django and SIFO's raw SQLite/Git storage as the service account.
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" migrate --noinput
HAS_STAFF="$(run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from django.contrib.auth import get_user_model; print('yes' if get_user_model().objects.filter(is_staff=True).exists() else 'no')" | tail -n 1)"
if [ "$HAS_STAFF" != "yes" ]; then
  info "Create the SIFO administrator account. This account can manage additional LAN users."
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
  error "The web interface is not responding. Inspect logs with: $SUDO journalctl -u sifo-super-chat -n 100 --no-pager"
else
  success "SIFO Web UI is responding (HTTP $HTTP_STATUS)."
info "LAN access: http://<SERVER-LAN-IP>:7779 (authentication required)."
info "Create additional user accounts at /admin/ after signing in as administrator."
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

printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
printf '%b\\n' "$C_GREEN$C_BOLD  ✓ $M_DONE$C_RESET"
printf '%b\\n' "$C_WHITE  Local access:  http://127.0.0.1:7779$C_RESET"
printf '%b\\n' "$C_CYAN  LAN access:    http://<SERVER-LAN-IP>:7779$C_RESET"
printf '%b\\n' "$C_CYAN  User admin:    http://<SERVER-LAN-IP>:7779/admin/$C_RESET"
printf '%b\\n' "$C_DIM  To stop SIFO:   $SUDO systemctl stop sifo-super-chat$C_RESET"
printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
\\033[1;31m'; C_WHITE="${SUDO_USER:-${USER:-$(id -un)}}"
RUN_GROUP="$(id -gn "$RUN_USER" 2>/dev/null || id -gn)"
SUDO=""
[ "$(id -u)" -eq 0 ] || SUDO="sudo"
run_as_app_user() {
  if [ "$(id -un)" = "$RUN_USER" ]; then "$@"; else sudo -u "$RUN_USER" -- "$@"; fi
}
cd "$DIR"

for arg in "$@"; do
  if [ "$arg" = "--help" ] || [ "$arg" = "-h" ]; then
    printf '%s\\n' "Usage: sudo bash install.sh [--skip-voice] [--skip-ollama-install]"
    printf '%s\\n' "Interactive setup for Debian/Ubuntu. Existing .env, virtualenv, and user data are preserved."
    exit 0
  fi
done

# Installer requires an interactive terminal because it configures LAN access and
# creates the first administrator account. Fail clearly instead of hanging in CI.
if [ ! -t 0 ]; then
  error "An interactive terminal is required. Run: sudo bash install.sh" >&2
  exit 2
fi
if [ "$(id -u)" -ne 0 ] && ! command -v sudo >/dev/null 2>&1; then
  error "Run as root or install sudo first." >&2
  exit 2
fi
# Repair only the SIFO-owned sudoers fragment left by older broken installers.
# Keep a timestamped copy for diagnosis; never touch unrelated sudoers files.
SUDOERS_FILE="/etc/sudoers.d/sifo-system-stop"
if $SUDO test -f "$SUDOERS_FILE"; then
  if ! $SUDO visudo -cf "$SUDOERS_FILE" >/dev/null 2>&1; then
    $SUDO cp -a "$SUDOERS_FILE" "$SUDOERS_FILE.invalid-backup.$(date +%Y%m%d-%H%M%S)"
    $SUDO rm -f "$SUDOERS_FILE"
    warning "The previous SIFO sudoers fragment was invalid and has been backed up. A validated replacement will be created."
  fi
fi
if ! command -v apt-get >/dev/null 2>&1; then
  error "This installer supports Debian and Ubuntu systems using APT." >&2
  exit 2
fi

printf '%b\\n' "$C_CYAN$C_BOLD   🦉 SIFO SUPER CHAT$C_RESET" "$C_DIM  LOCAL AI WORKSPACE  •  SAFE INSTALLATION$C_RESET"
printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"

# The installer interface is intentionally English-only.
# Legacy --lang flags are accepted for command-line compatibility.
LC="en"
SKIP_VOICE_DOWNLOAD=0
SKIP_OLLAMA_INSTALL=0
for arg in "$@"; do
  case "$arg" in
    --lang=id|--lang=en) LC="en" ;;
    --skip-voice) SKIP_VOICE_DOWNLOAD=1 ;;
    --skip-ollama-install) SKIP_OLLAMA_INSTALL=1 ;;
    --help|-h)
      printf '%s\\n' "Usage: sudo bash install.sh [--skip-voice] [--skip-ollama-install]"
      printf '%s\\n' "English-only interactive setup. Existing .env, virtualenv, and user data are preserved."
      exit 0 ;;
    *) error "Unknown option: $arg"; exit 2 ;;
  esac
done
M_DEPS="Installing system dependencies..."
M_DONE="INSTALLATION COMPLETE!"

# Smart Detection
echo ""
step "01/06" "System scan and component detection"
SKIP_OLLAMA="n"
command -v ollama >/dev/null 2>&1 && SKIP_OLLAMA="y"
if [ "$SKIP_OLLAMA_INSTALL" = "1" ]; then
  command -v ollama >/dev/null 2>&1 || { error "Ollama was not found. Remove --skip-ollama-install or install Ollama before continuing." >&2; exit 2; }
  SKIP_OLLAMA="y"
fi
if [ "$LC" = "id" ]; then
  printf '%b' "$C_PURPLE Ollama is already installed. Reinstall it? [y/N]: $C_RESET"; read -r FULL
else
  printf '%b' "$C_PURPLE Ollama is already installed. Reinstall it? [y/N]: $C_RESET"; read -r FULL
fi
[[ "\${FULL:-n}" =~ ^[Yy]$ ]] && SKIP_OLLAMA="n"

# Execution
echo ""
step "02/06" "$M_DEPS"
$SUDO apt update && $SUDO apt install -y python3-venv python3-pip git curl mesa-vulkan-drivers vulkan-tools libavcodec-dev libavformat-dev libavutil-dev libswscale-dev libswresample-dev libavfilter-dev libavdevice-dev pkg-config build-essential python3-dev

echo ""
step "03/06" "Ollama runtime"
if [ "$SKIP_OLLAMA" = "n" ]; then curl -fsSL https://ollama.com/install.sh | sh; fi

echo ""
step "04/06" "Hardware acceleration detection"
BACKEND_INFO="$(python3 "$DIR/sifo-vulkan-detect.py" --format shell)"
printf '%s\n' "$BACKEND_INFO"
if printf '%s\n' "$BACKEND_INFO" | grep -qx 'SIFO_BACKEND=vulkan'; then
  SIFO_PROFILE="sifo-laptop-4gb"
  success "Mesa Vulkan detected. The Vulkan GPU backend will be preferred."
else
  SIFO_PROFILE="sifo-default"
  info "Mesa Vulkan was not detected. CPU mode will be used; CUDA and ROCm are not enabled."
fi
python3 sistem_tool.py terapkan --profil "$SIFO_PROFILE" --mode aman -b en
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
  success "SIFO Ollama backend settings applied. Other systemd overrides were preserved."
else
  warning "The Ollama systemd service was not detected. Backend settings may require manual configuration."
fi

# Keep private runtime configuration outside Git. Never overwrite an existing .env.
if [ ! -f .env ]; then
  cp .env.example .env
  chmod 600 .env
else
  cp -a .env ".env.backup.$(date +%Y%m%d-%H%M%S)"
  success "A timestamped backup of the existing .env file was created."
fi
if [ "$(id -un)" != "$RUN_USER" ]; then chown "$RUN_USER:$RUN_GROUP" .env; fi
chmod 600 .env

# DHCP-safe LAN mode: listen on all interfaces and let Django's
# LanHostValidationMiddleware accept only localhost/private LAN hosts.
echo ""
info "LAN access will listen on all network interfaces on port 7779."
info "No static server IP is required. Other devices can connect using the server's current LAN address."
python3 - <<'PYLAN'
import secrets
from pathlib import Path

env_path = Path(".env")
lines = env_path.read_text(encoding="utf-8").splitlines()
managed = {
    "DJANGO_ALLOWED_HOSTS", "DJANGO_CSRF_TRUSTED_ORIGINS",
    "DJANGO_DEBUG", "DJANGO_SECRET_KEY",
}
kept = [
    line for line in lines
    if not ( "=" in line and not line.lstrip().startswith("#")
             and line.split("=", 1)[0].strip() in managed )
]
values = {}
for line in lines:
    if "=" in line and not line.lstrip().startswith("#"):
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
kept.extend([
    "DJANGO_ALLOWED_HOSTS=*",
    "DJANGO_CSRF_TRUSTED_ORIGINS=",
    "DJANGO_DEBUG=0",
    "DJANGO_SECRET_KEY=" + (values.get("DJANGO_SECRET_KEY") or secrets.token_urlsafe(64)),
])
env_path.write_text("\n".join(kept) + "\n", encoding="utf-8")
print("DHCP-safe LAN access configured. No fixed IP address or hostname is required.")
PYLAN
chmod 600 .env

WEB_BIND_HOST="0.0.0.0"

printf '%b' "$C_PURPLE Optional LAN subnet for firewall access (for example, 192.168.1.0/24; leave blank to skip): $C_RESET"; read -r LAN_CIDR
if [ -n "$LAN_CIDR" ]; then
  SIFO_LAN_CIDR="$LAN_CIDR" python3 - <<'PYCIDR'
import ipaddress, os
ipaddress.ip_network(os.environ["SIFO_LAN_CIDR"], strict=False)
PYCIDR
  if command -v ufw >/dev/null 2>&1 && $SUDO ufw status | grep -q "Status: active"; then
    $SUDO ufw allow from "$LAN_CIDR" to any port 7779 proto tcp
    success "UFW firewall: port 7779 is allowed only from $LAN_CIDR."
  else
    warning "UFW is not active. If needed, apply this rule manually: ufw allow from $LAN_CIDR to any port 7779 proto tcp"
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
step "05/06" "Python environment and application dependencies"
if [ ! -x "venv/bin/python3" ]; then
  python3 -m venv venv
else
  info "Existing virtual environment found. It will be preserved and its dependencies updated."
  python3 -m venv --upgrade venv
fi
source venv/bin/activate
pip install --upgrade pip && pip install -r requirements.txt

# Optional offline voice assets; Whisper small is a large download.
DL_VOICE="n"
if [ "$SKIP_VOICE_DOWNLOAD" = "0" ]; then
  printf '%b' "$C_PURPLE Download Piper voice models (Indonesian and English) plus Whisper Small (approximately 500 MB)? [y/N]: $C_RESET"; read -r DL_VOICE || DL_VOICE="n"
fi
if [[ "$DL_VOICE" =~ ^[Yy]$ ]]; then
  run_as_app_user "$DIR/venv/bin/python3" - <<'PYVOICE' || warning "Voice model download failed. TTS/STT assets can be installed later."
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
step "06/06" "System services and first-run setup"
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
  error "visudo is unavailable; the sudoers rule cannot be validated safely."
  exit 1
fi
SUDOERS_TMP="$(mktemp)"
trap 'rm -f "$SUDOERS_TMP"' EXIT
printf '%s ALL=(root) NOPASSWD: /usr/local/sbin/sifo-system-stop\n' "$RUN_USER" > "$SUDOERS_TMP"
chmod 0440 "$SUDOERS_TMP"
# Validate the candidate before replacing any working sudoers configuration.
if ! $SUDO visudo -cf "$SUDOERS_TMP" >/dev/null; then
  error "The proposed SIFO sudoers rule is invalid. The existing configuration has been preserved."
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
run_as_app_user ollama pull nomic-embed-text || { warning "Could not download nomic-embed-text. Semantic vector memory is not ready yet."; }
# Pull the currently selected local model if configured; failure does not block web startup.
ACTIVE_PROVIDER="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("provider", "ollama"))' 2>/dev/null || echo ollama)"
SELECTED_MODEL="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("model", ""))' 2>/dev/null || true)"
if [ "$ACTIVE_PROVIDER" = "ollama" ] && [ -n "$SELECTED_MODEL" ]; then
  info "Ollama is the active provider. Checking local model: $SELECTED_MODEL"
  if ! run_as_app_user ollama show "$SELECTED_MODEL" >/dev/null 2>&1; then
    run_as_app_user ollama pull "$SELECTED_MODEL" || warning "Ollama model '$SELECTED_MODEL' could not be downloaded. Check the model name/tag and registry connection."
  else
    success "The selected model is already available locally."
  fi
elif [ "$ACTIVE_PROVIDER" = "litellm" ]; then
  info "LiteLLM is active. The '$SELECTED_MODEL' alias is not pulled directly by Ollama."
else
  info "Provider '$ACTIVE_PROVIDER' is active. The Ollama model download step is skipped."
fi

# Initialize Django and SIFO's raw SQLite/Git storage as the service account.
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" migrate --noinput
HAS_STAFF="$(run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from django.contrib.auth import get_user_model; print('yes' if get_user_model().objects.filter(is_staff=True).exists() else 'no')" | tail -n 1)"
if [ "$HAS_STAFF" != "yes" ]; then
  info "Create the SIFO administrator account. This account can manage additional LAN users."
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
  error "The web interface is not responding. Inspect logs with: $SUDO journalctl -u sifo-super-chat -n 100 --no-pager"
else
  success "SIFO Web UI is responding (HTTP $HTTP_STATUS)."
info "LAN access: http://<SERVER-LAN-IP>:7779 (authentication required)."
info "Create additional user accounts at /admin/ after signing in as administrator."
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

printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
printf '%b\\n' "$C_GREEN$C_BOLD  ✓ $M_DONE$C_RESET"
printf '%b\\n' "$C_WHITE  Local access:  http://127.0.0.1:7779$C_RESET"
printf '%b\\n' "$C_CYAN  LAN access:    http://<SERVER-LAN-IP>:7779$C_RESET"
printf '%b\\n' "$C_CYAN  User admin:    http://<SERVER-LAN-IP>:7779/admin/$C_RESET"
printf '%b\\n' "$C_DIM  To stop SIFO:   $SUDO systemctl stop sifo-super-chat$C_RESET"
printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
\\033[1;37m'
else
  C_RESET=''; C_BOLD=''; C_DIM=''; C_CYAN=''; C_BLUE=''; C_PURPLE=''
  C_GREEN=''; C_YELLOW=''; C_RED=''; C_WHITE=''
fi
step()    { printf '\\n%b[ STEP %s ]%b %s\\n' "$C_BLUE$C_BOLD" "$1" "$C_RESET" "$2"; }
info()    { printf '%b[INFO]%b %s\\n' "$C_CYAN" "$C_RESET" "$*"; }
success() { printf '%b[ OK ]%b %s\\n' "$C_GREEN$C_BOLD" "$C_RESET" "$*"; }
warning() { printf '%b[WARN]%b %s\\n' "$C_YELLOW$C_BOLD" "$C_RESET" "$*"; }
error()   { printf '%b[ERROR]%b %s\\n' "$C_RED$C_BOLD" "$C_RESET" "$*" >&2; }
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
    printf '%s\\n' "Usage: sudo bash install.sh [--skip-voice] [--skip-ollama-install]"
    printf '%s\\n' "Interactive setup for Debian/Ubuntu. Existing .env, virtualenv, and user data are preserved."
    exit 0
  fi
done

# Installer requires an interactive terminal because it configures LAN access and
# creates the first administrator account. Fail clearly instead of hanging in CI.
if [ ! -t 0 ]; then
  error "An interactive terminal is required. Run: sudo bash install.sh" >&2
  exit 2
fi
if [ "$(id -u)" -ne 0 ] && ! command -v sudo >/dev/null 2>&1; then
  error "Run as root or install sudo first." >&2
  exit 2
fi
# Repair only the SIFO-owned sudoers fragment left by older broken installers.
# Keep a timestamped copy for diagnosis; never touch unrelated sudoers files.
SUDOERS_FILE="/etc/sudoers.d/sifo-system-stop"
if $SUDO test -f "$SUDOERS_FILE"; then
  if ! $SUDO visudo -cf "$SUDOERS_FILE" >/dev/null 2>&1; then
    $SUDO cp -a "$SUDOERS_FILE" "$SUDOERS_FILE.invalid-backup.$(date +%Y%m%d-%H%M%S)"
    $SUDO rm -f "$SUDOERS_FILE"
    warning "The previous SIFO sudoers fragment was invalid and has been backed up. A validated replacement will be created."
  fi
fi
if ! command -v apt-get >/dev/null 2>&1; then
  error "This installer supports Debian and Ubuntu systems using APT." >&2
  exit 2
fi

printf '%b\\n' "$C_CYAN$C_BOLD   🦉 SIFO SUPER CHAT$C_RESET" "$C_DIM  LOCAL AI WORKSPACE  •  SAFE INSTALLATION$C_RESET"
printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"

# The installer interface is intentionally English-only.
# Legacy --lang flags are accepted for command-line compatibility.
LC="en"
SKIP_VOICE_DOWNLOAD=0
SKIP_OLLAMA_INSTALL=0
for arg in "$@"; do
  case "$arg" in
    --lang=id|--lang=en) LC="en" ;;
    --skip-voice) SKIP_VOICE_DOWNLOAD=1 ;;
    --skip-ollama-install) SKIP_OLLAMA_INSTALL=1 ;;
    --help|-h)
      printf '%s\\n' "Usage: sudo bash install.sh [--skip-voice] [--skip-ollama-install]"
      printf '%s\\n' "English-only interactive setup. Existing .env, virtualenv, and user data are preserved."
      exit 0 ;;
    *) error "Unknown option: $arg"; exit 2 ;;
  esac
done
M_DEPS="Installing system dependencies..."
M_DONE="INSTALLATION COMPLETE!"

# Smart Detection
echo ""
step "01/06" "System scan and component detection"
SKIP_OLLAMA="n"
command -v ollama >/dev/null 2>&1 && SKIP_OLLAMA="y"
if [ "$SKIP_OLLAMA_INSTALL" = "1" ]; then
  command -v ollama >/dev/null 2>&1 || { error "Ollama was not found. Remove --skip-ollama-install or install Ollama before continuing." >&2; exit 2; }
  SKIP_OLLAMA="y"
fi
if [ "$LC" = "id" ]; then
  printf '%b' "$C_PURPLE Ollama is already installed. Reinstall it? [y/N]: $C_RESET"; read -r FULL
else
  printf '%b' "$C_PURPLE Ollama is already installed. Reinstall it? [y/N]: $C_RESET"; read -r FULL
fi
[[ "\${FULL:-n}" =~ ^[Yy]$ ]] && SKIP_OLLAMA="n"

# Execution
echo ""
step "02/06" "$M_DEPS"
$SUDO apt update && $SUDO apt install -y python3-venv python3-pip git curl mesa-vulkan-drivers vulkan-tools libavcodec-dev libavformat-dev libavutil-dev libswscale-dev libswresample-dev libavfilter-dev libavdevice-dev pkg-config build-essential python3-dev

echo ""
step "03/06" "Ollama runtime"
if [ "$SKIP_OLLAMA" = "n" ]; then curl -fsSL https://ollama.com/install.sh | sh; fi

echo ""
step "04/06" "Hardware acceleration detection"
BACKEND_INFO="$(python3 "$DIR/sifo-vulkan-detect.py" --format shell)"
printf '%s\n' "$BACKEND_INFO"
if printf '%s\n' "$BACKEND_INFO" | grep -qx 'SIFO_BACKEND=vulkan'; then
  SIFO_PROFILE="sifo-laptop-4gb"
  success "Mesa Vulkan detected. The Vulkan GPU backend will be preferred."
else
  SIFO_PROFILE="sifo-default"
  info "Mesa Vulkan was not detected. CPU mode will be used; CUDA and ROCm are not enabled."
fi
python3 sistem_tool.py terapkan --profil "$SIFO_PROFILE" --mode aman -b en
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
  success "SIFO Ollama backend settings applied. Other systemd overrides were preserved."
else
  warning "The Ollama systemd service was not detected. Backend settings may require manual configuration."
fi

# Keep private runtime configuration outside Git. Never overwrite an existing .env.
if [ ! -f .env ]; then
  cp .env.example .env
  chmod 600 .env
else
  cp -a .env ".env.backup.$(date +%Y%m%d-%H%M%S)"
  success "A timestamped backup of the existing .env file was created."
fi
if [ "$(id -un)" != "$RUN_USER" ]; then chown "$RUN_USER:$RUN_GROUP" .env; fi
chmod 600 .env

# DHCP-safe LAN mode: listen on all interfaces and let Django's
# LanHostValidationMiddleware accept only localhost/private LAN hosts.
echo ""
info "LAN access will listen on all network interfaces on port 7779."
info "No static server IP is required. Other devices can connect using the server's current LAN address."
python3 - <<'PYLAN'
import secrets
from pathlib import Path

env_path = Path(".env")
lines = env_path.read_text(encoding="utf-8").splitlines()
managed = {
    "DJANGO_ALLOWED_HOSTS", "DJANGO_CSRF_TRUSTED_ORIGINS",
    "DJANGO_DEBUG", "DJANGO_SECRET_KEY",
}
kept = [
    line for line in lines
    if not ( "=" in line and not line.lstrip().startswith("#")
             and line.split("=", 1)[0].strip() in managed )
]
values = {}
for line in lines:
    if "=" in line and not line.lstrip().startswith("#"):
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
kept.extend([
    "DJANGO_ALLOWED_HOSTS=*",
    "DJANGO_CSRF_TRUSTED_ORIGINS=",
    "DJANGO_DEBUG=0",
    "DJANGO_SECRET_KEY=" + (values.get("DJANGO_SECRET_KEY") or secrets.token_urlsafe(64)),
])
env_path.write_text("\n".join(kept) + "\n", encoding="utf-8")
print("DHCP-safe LAN access configured. No fixed IP address or hostname is required.")
PYLAN
chmod 600 .env

WEB_BIND_HOST="0.0.0.0"

printf '%b' "$C_PURPLE Optional LAN subnet for firewall access (for example, 192.168.1.0/24; leave blank to skip): $C_RESET"; read -r LAN_CIDR
if [ -n "$LAN_CIDR" ]; then
  SIFO_LAN_CIDR="$LAN_CIDR" python3 - <<'PYCIDR'
import ipaddress, os
ipaddress.ip_network(os.environ["SIFO_LAN_CIDR"], strict=False)
PYCIDR
  if command -v ufw >/dev/null 2>&1 && $SUDO ufw status | grep -q "Status: active"; then
    $SUDO ufw allow from "$LAN_CIDR" to any port 7779 proto tcp
    success "UFW firewall: port 7779 is allowed only from $LAN_CIDR."
  else
    warning "UFW is not active. If needed, apply this rule manually: ufw allow from $LAN_CIDR to any port 7779 proto tcp"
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
step "05/06" "Python environment and application dependencies"
if [ ! -x "venv/bin/python3" ]; then
  python3 -m venv venv
else
  info "Existing virtual environment found. It will be preserved and its dependencies updated."
  python3 -m venv --upgrade venv
fi
source venv/bin/activate
pip install --upgrade pip && pip install -r requirements.txt

# Optional offline voice assets; Whisper small is a large download.
DL_VOICE="n"
if [ "$SKIP_VOICE_DOWNLOAD" = "0" ]; then
  printf '%b' "$C_PURPLE Download Piper voice models (Indonesian and English) plus Whisper Small (approximately 500 MB)? [y/N]: $C_RESET"; read -r DL_VOICE || DL_VOICE="n"
fi
if [[ "$DL_VOICE" =~ ^[Yy]$ ]]; then
  run_as_app_user "$DIR/venv/bin/python3" - <<'PYVOICE' || warning "Voice model download failed. TTS/STT assets can be installed later."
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
step "06/06" "System services and first-run setup"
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
  error "visudo is unavailable; the sudoers rule cannot be validated safely."
  exit 1
fi
SUDOERS_TMP="$(mktemp)"
trap 'rm -f "$SUDOERS_TMP"' EXIT
printf '%s ALL=(root) NOPASSWD: /usr/local/sbin/sifo-system-stop\n' "$RUN_USER" > "$SUDOERS_TMP"
chmod 0440 "$SUDOERS_TMP"
# Validate the candidate before replacing any working sudoers configuration.
if ! $SUDO visudo -cf "$SUDOERS_TMP" >/dev/null; then
  error "The proposed SIFO sudoers rule is invalid. The existing configuration has been preserved."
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
run_as_app_user ollama pull nomic-embed-text || { warning "Could not download nomic-embed-text. Semantic vector memory is not ready yet."; }
# Pull the currently selected local model if configured; failure does not block web startup.
ACTIVE_PROVIDER="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("provider", "ollama"))' 2>/dev/null || echo ollama)"
SELECTED_MODEL="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("model", ""))' 2>/dev/null || true)"
if [ "$ACTIVE_PROVIDER" = "ollama" ] && [ -n "$SELECTED_MODEL" ]; then
  info "Ollama is the active provider. Checking local model: $SELECTED_MODEL"
  if ! run_as_app_user ollama show "$SELECTED_MODEL" >/dev/null 2>&1; then
    run_as_app_user ollama pull "$SELECTED_MODEL" || warning "Ollama model '$SELECTED_MODEL' could not be downloaded. Check the model name/tag and registry connection."
  else
    success "The selected model is already available locally."
  fi
elif [ "$ACTIVE_PROVIDER" = "litellm" ]; then
  info "LiteLLM is active. The '$SELECTED_MODEL' alias is not pulled directly by Ollama."
else
  info "Provider '$ACTIVE_PROVIDER' is active. The Ollama model download step is skipped."
fi

# Initialize Django and SIFO's raw SQLite/Git storage as the service account.
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" migrate --noinput
HAS_STAFF="$(run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from django.contrib.auth import get_user_model; print('yes' if get_user_model().objects.filter(is_staff=True).exists() else 'no')" | tail -n 1)"
if [ "$HAS_STAFF" != "yes" ]; then
  info "Create the SIFO administrator account. This account can manage additional LAN users."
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
  error "The web interface is not responding. Inspect logs with: $SUDO journalctl -u sifo-super-chat -n 100 --no-pager"
else
  success "SIFO Web UI is responding (HTTP $HTTP_STATUS)."
info "LAN access: http://<SERVER-LAN-IP>:7779 (authentication required)."
info "Create additional user accounts at /admin/ after signing in as administrator."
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

printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
printf '%b\\n' "$C_GREEN$C_BOLD  ✓ $M_DONE$C_RESET"
printf '%b\\n' "$C_WHITE  Local access:  http://127.0.0.1:7779$C_RESET"
printf '%b\\n' "$C_CYAN  LAN access:    http://<SERVER-LAN-IP>:7779$C_RESET"
printf '%b\\n' "$C_CYAN  User admin:    http://<SERVER-LAN-IP>:7779/admin/$C_RESET"
printf '%b\\n' "$C_DIM  To stop SIFO:   $SUDO systemctl stop sifo-super-chat$C_RESET"
printf '%b\\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
