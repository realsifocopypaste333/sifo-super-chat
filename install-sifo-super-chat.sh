#!/usr/bin/env bash
set -Eeuo pipefail
DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
LANG_CODE="${SIFO_LANG:-}"
SKIP_VOICE=0
NO_DESKTOP=0
for arg in "$@"; do
  case "$arg" in
    --lang=id) LANG_CODE=id ;;
    --lang=en) LANG_CODE=en ;;
    --skip-voice) SKIP_VOICE=1 ;;
    --no-desktop) NO_DESKTOP=1 ;;
    --help|-h)
      if [[ "$LANG_CODE" == en ]]; then
        cat <<'HELP'
Usage: sudo bash install-sifo-super-chat.sh [--lang=id|--lang=en] [--skip-voice] [--no-desktop]

SIFO-only installer: installs SIFO and its internal Git/SQLite Orchestrator.
It does not install, start, stop, remove, disable or configure Ollama, LiteLLM,
Hermes, OpenCode or LAN Bridge. Existing applications and services are left untouched.
Use any provider already configured in SIFO, including existing Ollama and LiteLLM integrations; direct API keys are optional.

Main-installer route: run "sudo bash install.sh", choose a language, select 3,
then select 1 in the SIFO standalone submenu. Main-menu default is 4; submenu
default is 2 (Back). This script can also be run directly.
HELP
      else
        cat <<'HELP'
Penggunaan: sudo bash install-sifo-super-chat.sh [--lang=id|--lang=en] [--skip-voice] [--no-desktop]

Installer SIFO saja: memasang SIFO dan Git/SQLite Orchestrator internalnya.
Installer ini tidak memasang, menjalankan, menghentikan, menghapus, menonaktifkan,
atau mengonfigurasi Ollama, LiteLLM, Hermes, OpenCode, atau LAN Bridge. Aplikasi
dan layanan yang sudah ada dibiarkan tidak tersentuh. Gunakan provider yang sudah dikonfigurasi,
termasuk integrasi Ollama dan LiteLLM; API key langsung hanya diperlukan untuk provider API.

Jalur melalui installer utama: jalankan "sudo bash install.sh", pilih bahasa,
pilih 3, lalu pilih 1 pada submenu SIFO mandiri. Default menu utama 4; default
submenu 2 (Kembali). Skrip ini juga dapat dijalankan langsung.
HELP
      fi
      exit 0 ;;
    *) printf '[ERROR] Unknown option: %s\n' "$arg" >&2; exit 2 ;;
  esac
done
say() { if [[ "$LANG_CODE" == en ]]; then printf '%s\n' "$2"; else printf '%s\n' "$1"; fi; }
info() { printf '[INFO] %s\n' "$1"; }
ok() { printf '[OK] %s\n' "$1"; }
warn() { printf '[WARN] %s\n' "$1" >&2; }
die() { printf '[ERROR] %s\n' "$1" >&2; exit 1; }

[[ -f "$DIR/manage.py" ]] || die "manage.py not found."
[[ -f "$DIR/frontend/package.json" ]] || die "SIFO frontend not found."
[[ -f "$DIR/requirements-sifo-only.txt" ]] || die "requirements-sifo-only.txt not found."
[[ -f "$DIR/.env.example" ]] || die ".env.example not found."
[[ -t 0 ]] || die "Run this installer from an interactive terminal."
if [[ -z "$LANG_CODE" ]]; then
  printf '\nPILIH BAHASA / SELECT LANGUAGE\n  1. Bahasa Indonesia\n  2. English\n'
  read -r -p 'Pilihan [1/2] (default 1): ' answer || answer=1
  [[ "$answer" == 2 ]] && LANG_CODE=en || LANG_CODE=id
fi

RUN_USER="${SUDO_USER:-${USER:-$(id -un)}}"
APP_HOME="$(getent passwd "$RUN_USER" | cut -d: -f6)"
APP_HOME="${APP_HOME:-$HOME}"
RUN_GROUP="$(id -gn "$RUN_USER" 2>/dev/null || id -gn)"
[[ "$(id -u)" -eq 0 ]] || command -v sudo >/dev/null 2>&1 || die "Run as root or install sudo first."
command -v apt-get >/dev/null 2>&1 || die "This installer supports Debian/Ubuntu with APT."
command -v systemctl >/dev/null 2>&1 || die "systemd is required."
as_root() { if [[ "$(id -u)" -eq 0 ]]; then "$@"; else sudo "$@"; fi; }
as_user() {
  if [[ "$(id -un)" == "$RUN_USER" ]]; then
    env HOME="$APP_HOME" USER="$RUN_USER" LOGNAME="$RUN_USER" "$@"
  else
    runuser -u "$RUN_USER" -- env HOME="$APP_HOME" USER="$RUN_USER" LOGNAME="$RUN_USER" "$@"
  fi
}

printf '\n'
say 'SIFO SUPER CHAT — INSTALLER MANDIRI' 'SIFO SUPER CHAT — STANDALONE INSTALLER'
say 'Hanya SIFO dan layanan internalnya yang dipasang.' 'Only SIFO and its own internal services will be installed.'
say 'Aplikasi dan layanan lain, termasuk yang sudah ada, tidak disentuh.' 'Other applications/services, including existing ones, will be left untouched.'
printf '\n'

# Install SIFO application/media dependencies only. No external AI engine, proxy, agent, or bridge.
info "Installing SIFO system dependencies..."
as_root apt-get update
PACKAGES=(
  ca-certificates curl wget git python3-venv python3-pip python3-dev
  build-essential pkg-config nodejs npm ffmpeg espeak-ng
  libavcodec-dev libavformat-dev libavutil-dev libswscale-dev
  libswresample-dev libavfilter-dev libavdevice-dev zstd
)
as_root apt-get install -y "${PACKAGES[@]}"
if ! command -v 7z >/dev/null 2>&1; then
  if ! as_root apt-get install -y 7zip; then as_root apt-get install -y p7zip-full; fi
fi
NODE_MAJOR="$(node -p 'Number(process.versions.node.split(".")[0])' 2>/dev/null || echo 0)"
[[ "$NODE_MAJOR" -ge 18 ]] || die "Node.js 18+ is required; detected $(node --version 2>/dev/null || echo unavailable)."

# Deno is used by yt-dlp to support current YouTube extraction.
DENO_VERSION=""
if [[ -x /usr/local/bin/deno ]]; then
  DENO_VERSION="$(/usr/local/bin/deno --version 2>/dev/null | awk '$1 == "deno" {print $2; exit}')"
fi
if [[ ! -x /usr/local/bin/deno ]] || ! dpkg --compare-versions "${DENO_VERSION:-0}" ge 2.3.0; then
  DENO_INSTALLER="$(mktemp)"
  trap 'rm -f -- "${DENO_INSTALLER:-}"' EXIT
  curl -fsSL https://deno.land/install.sh -o "$DENO_INSTALLER" || die "Could not download Deno installer."
  as_root env DENO_INSTALL=/usr/local sh "$DENO_INSTALLER" || die "Deno installation failed."
  rm -f -- "$DENO_INSTALLER"
  trap - EXIT
fi
[[ -x /usr/local/bin/deno ]] || die "Deno is unavailable after installation."
ok "System dependencies are ready."

# Only create/own directories used directly by SIFO.
as_user mkdir -p "$DIR/vaults" "$DIR/models" "$DIR/run" "$DIR/brain_app/static/brain_app/frontend"
as_root chown "$RUN_USER:$RUN_GROUP" "$DIR/vaults" "$DIR/models" "$DIR/run" "$DIR/brain_app/static/brain_app/frontend"

# Preserve API keys and unrelated settings in an existing .env.
if [[ ! -e "$DIR/.env" ]]; then as_user cp "$DIR/.env.example" "$DIR/.env"; fi
as_user python3 - "$DIR/.env" <<'PYENV'
import os, pathlib, secrets, sys, tempfile
path = pathlib.Path(sys.argv[1])
lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
values = {}
for line in lines:
    s = line.strip()
    if s and not s.startswith("#") and "=" in s:
        k, v = s.split("=", 1)
        values[k.strip()] = v.strip().strip('"').strip("'")
managed = {
    "DJANGO_ALLOWED_HOSTS": "*",
    "DJANGO_DEBUG": "0",
    "DJANGO_SECRET_KEY": values.get("DJANGO_SECRET_KEY") or secrets.token_urlsafe(64),
    "SIFO_DJANGO_BIND_HOST": "127.0.0.1",
}
# These flags were forced by older standalone installers and hid existing
# local Ollama/LiteLLM integrations. Remove only those installer-owned values.
lines = [
    line for line in lines
    if not (
        "=" in line and not line.lstrip().startswith("#")
        and line.split("=", 1)[0].strip() in {
            "SIFO_STANDALONE", "SIFO_EMBEDDINGS", "SIFO_PROMPT_COMPRESSION"
        }
    )
]
kept = [line for line in lines if not (
    "=" in line and not line.lstrip().startswith("#")
    and line.split("=", 1)[0].strip() in managed
)]
kept.extend(f"{k}={v}" for k, v in managed.items())
fd, tmp = tempfile.mkstemp(prefix=".env.", suffix=".tmp", dir=str(path.parent))
try:
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("\n".join(kept) + "\n"); f.flush(); os.fsync(f.fileno())
    os.chmod(tmp, 0o600); os.replace(tmp, path)
except Exception:
    try: os.unlink(tmp)
    except FileNotFoundError: pass
    raise
PYENV
as_root chown "$RUN_USER:$RUN_GROUP" "$DIR/.env"
as_root chmod 0600 "$DIR/.env"

# Preserve the user's current AI provider and every provider-specific setting.
# Older standalone releases forced Ollama/LiteLLM to OpenAI. Restore the exact
# prior local-provider file only when that specific legacy migration is detected.
as_user python3 - "$DIR/brain_config.json" <<'PYCONFIG'
import json
import os
import pathlib
import stat
import sys
import tempfile

path = pathlib.Path(sys.argv[1])
if path.is_symlink():
    print("Provider config is a symlink; leaving it untouched.")
elif not path.is_file():
    print("Provider config does not exist yet; leaving application defaults untouched.")
else:
    try:
        current = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        current = None

    provider = str(current.get("provider") or "").strip().lower() if isinstance(current, dict) else ""
    model = str(current.get("model") or "").strip().lower() if isinstance(current, dict) else ""
    restored = False

    if provider in {"openai", "custom_openai"} and model == "gpt-4o-mini":
        backups = sorted(
            path.parent.glob(path.name + ".before-standalone-*"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )
        for backup in backups:
            try:
                previous = json.loads(backup.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(previous, dict):
                continue
            previous_provider = str(previous.get("provider") or "").strip().lower()
            if previous_provider not in {"ollama", "litellm"}:
                continue

            metadata = path.stat()
            fd, temporary = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    json.dump(previous, handle, ensure_ascii=False, indent=2)
                    handle.write("\n")
                    handle.flush()
                    os.fsync(handle.fileno())
                os.chmod(temporary, stat.S_IMODE(metadata.st_mode))
                os.chown(temporary, metadata.st_uid, metadata.st_gid)
                os.replace(temporary, path)
            except Exception:
                try:
                    os.unlink(temporary)
                except FileNotFoundError:
                    pass
                raise
            print(f"Restored existing {previous_provider} provider configuration from {backup.name}.")
            restored = True
            break

    if not restored:
        print("Existing provider configuration preserved; no provider changes made.")
PYCONFIG
as_root chown "$RUN_USER:$RUN_GROUP" "$DIR/brain_config.json"

# Do not write an isolated profile marker for SIFO-only installation.
# Older "standalone" and "core" markers hid selected external integrations from
# SIFO Control. Back up and remove only those known restrictive markers. Keep
# start-components intact so the user's saved manual/all selection is retained.
PROFILE_DIR="$APP_HOME/.config/sifo"
PROFILE_FILE="$PROFILE_DIR/install-profile"
START_COMPONENTS="$PROFILE_DIR/start-components"
as_user mkdir -p "$PROFILE_DIR"
[[ ! -L "$PROFILE_DIR" && ! -L "$PROFILE_FILE" && ! -L "$START_COMPONENTS" ]] || die "SIFO profile path is a symlink; refusing to change an unverified target."
if [[ -f "$PROFILE_FILE" ]] && grep -Eq '^(standalone|core)$' "$PROFILE_FILE"; then
  PROFILE_BACKUP="$PROFILE_FILE.before-normal-profile-$(date +%Y%m%d-%H%M%S)"
  as_user cp -a "$PROFILE_FILE" "$PROFILE_BACKUP"
  as_user rm -f "$PROFILE_FILE"
  say "Penanda pembatas lama dicadangkan dan dilepas; layanan pendamping kembali terlihat." "The old restrictive profile marker was backed up and removed; companion services are visible again."
fi
# Never overwrite a previously saved manual/all selection.

if [[ -e "$DIR/venv" && ! -x "$DIR/venv/bin/python3" ]]; then
  die "Existing venv is invalid; it was not removed. Inspect $DIR/venv."
fi
if [[ ! -x "$DIR/venv/bin/python3" ]]; then
  as_user python3 -m venv "$DIR/venv"
else
  as_root chown -R "$RUN_USER:$RUN_GROUP" "$DIR/venv"
  as_user python3 -m venv --upgrade "$DIR/venv"
fi
if ! as_user "$DIR/venv/bin/python3" -m pip --version >/dev/null 2>&1; then
  as_user "$DIR/venv/bin/python3" -m ensurepip --upgrade
fi
info "Installing SIFO Python libraries without LiteLLM..."
as_user "$DIR/venv/bin/python3" -m pip install --disable-pip-version-check -r "$DIR/requirements-sifo-only.txt"
as_user "$DIR/venv/bin/python3" -c 'from readability import Document; import django, requests' || die "Core Python dependency check failed."

info "Installing/building React and PlayCanvas frontend..."
if [[ -d "$DIR/frontend/node_modules" ]]; then as_root chown -R "$RUN_USER:$RUN_GROUP" "$DIR/frontend/node_modules"; fi
as_user npm install --prefix "$DIR/frontend" --no-audit --no-fund
as_user npm run build --prefix "$DIR/frontend"
for file in "$DIR/brain_app/static/brain_app/frontend/app.js" "$DIR/brain_app/static/brain_app/frontend/index.html" "$DIR/brain_app/static/brain_app/frontend/scene3d.js"; do
  [[ -s "$file" ]] || die "Frontend build artifact missing: $file"
done
ok "SIFO frontend built."

# Optional speech assets belong to SIFO, not a separate AI server/agent.
if [[ "$SKIP_VOICE" -eq 0 ]]; then
  if [[ "$LANG_CODE" == id ]]; then
    read -r -p "Unduh Piper ID/EN dan Whisper Small (sekitar 500 MB)? [y/N]: " voice_answer || voice_answer=n
  else
    read -r -p "Download Piper ID/EN and Whisper Small (about 500 MB)? [y/N]: " voice_answer || voice_answer=n
  fi
  if [[ "$voice_answer" =~ ^[Yy]$ ]]; then
    as_user "$DIR/venv/bin/python3" - <<'PYVOICE' || warn "Voice download failed; install voice assets later in Voice Studio."
import os, shutil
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
        shutil.copy2(hf_hub_download(repo_id=repo, filename=filename), destination)
whisper = os.path.join(root, "faster-whisper-small")
if not os.path.exists(os.path.join(whisper, "model.bin")):
    snapshot_download(repo_id="Systran/faster-whisper-small", local_dir=whisper)
print("SIFO voice assets ready")
PYVOICE
  fi
fi

# Initialize SIFO's own databases and Git/SQLite orchestration.
info "Initializing SIFO database and internal Git/SQLite Orchestrator..."
cd "$DIR"
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_orchestrator recover
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" migrate --noinput
HAS_STAFF="$(as_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from django.contrib.auth import get_user_model; print('yes' if get_user_model().objects.filter(is_staff=True).exists() else 'no')" | tail -n 1)"
if [[ "$HAS_STAFF" != yes ]]; then
  say "Buat akun administrator SIFO pertama." "Create the first SIFO administrator account."
  as_user "$DIR/venv/bin/python3" "$DIR/manage.py" createsuperuser
fi
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from brain_app.skills import buat_skill_contoh; print(buat_skill_contoh())"
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_orchestrator check
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_orchestrator sync
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_git_orchestrator init
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_git_orchestrator check
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" check

# Replace only SIFO-owned systemd units. Never operate on external service units.
for unit in sifo-super-chat.service sifo-git-orchestrator.service; do
  unit_path="/etc/systemd/system/$unit"
  if as_root test -f "$unit_path"; then as_root cp -a "$unit_path" "$unit_path.backup.$(date +%Y%m%d-%H%M%S)"; fi
done
as_root tee /etc/systemd/system/sifo-git-orchestrator.service >/dev/null <<UNIT_ORCH
[Unit]
Description=SIFO Git and SQLite Orchestrator
After=local-fs.target
Before=sifo-super-chat.service
PartOf=sifo-super-chat.service

[Service]
Type=simple
User=$RUN_USER
Group=$RUN_GROUP
WorkingDirectory=$DIR
EnvironmentFile=-$DIR/.env
ExecStart=$DIR/venv/bin/python3 $DIR/manage.py sifo_git_orchestrator daemon --interval 15 --snapshot-interval 900
Restart=always
RestartSec=5
TimeoutStopSec=20
KillSignal=SIGTERM
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
UNIT_ORCH
as_root tee /etc/systemd/system/sifo-super-chat.service >/dev/null <<UNIT_WEB
[Unit]
Description=SIFO Super Chat
Wants=network-online.target
After=network-online.target sifo-git-orchestrator.service
Requires=sifo-git-orchestrator.service
PropagatesStopTo=sifo-git-orchestrator.service

[Service]
Type=simple
User=$RUN_USER
Group=$RUN_GROUP
WorkingDirectory=$DIR
EnvironmentFile=-$DIR/.env
Environment=NODE_ENV=production
Environment=WEB_BIND_HOST=0.0.0.0
Environment=WEB_PORT=7779
Environment=SIFO_DJANGO_PORT=7780
Environment=SIFO_DJANGO_BIND_HOST=127.0.0.1
ExecStartPre=$DIR/venv/bin/python3 $DIR/manage.py sifo_orchestrator recover
ExecStart=/usr/bin/node $DIR/frontend/server.mjs
Restart=on-failure
RestartSec=5
TimeoutStopSec=20
KillSignal=SIGTERM
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
UNIT_WEB
as_root systemctl daemon-reload
as_root systemctl enable sifo-git-orchestrator.service sifo-super-chat.service
if ! as_root systemctl is-active --quiet sifo-git-orchestrator.service; then as_root systemctl start sifo-git-orchestrator.service; fi
as_root systemctl restart sifo-super-chat.service

REQUIRES="$(as_root systemctl show sifo-super-chat.service -p Requires --value)"
case " $REQUIRES " in
  *" sifo-git-orchestrator.service "*) ;;
  *) die "SIFO is not linked to its internal Git/SQLite Orchestrator." ;;
esac
case " $REQUIRES " in
  *" ollama.service "*|*" sifo-litellm.service "*|*" litellm.service "*|*" hermes-gateway.service "*|*" hermes-webui.service "*|*" opencode-web.service "*)
    die "SIFO main unit still declares a forbidden external dependency." ;;
esac
as_root systemctl is-active --quiet sifo-git-orchestrator.service || die "SIFO Git/SQLite Orchestrator is not active."
as_root systemctl is-active --quiet sifo-super-chat.service || die "SIFO Super Chat service is not active."

HEALTHY=0
for _ in $(seq 1 40); do
  if curl -fsS --max-time 2 http://127.0.0.1:7779/healthz >/dev/null 2>&1; then HEALTHY=1; break; fi
  sleep 1
done
[[ "$HEALTHY" -eq 1 ]] || die "SIFO did not respond on port 7779. Inspect: sudo journalctl -u sifo-super-chat -n 100 --no-pager"

if [[ "$NO_DESKTOP" -eq 0 && -f "$DIR/sifo-desktop.sh" ]]; then
  as_user env HOME="$APP_HOME" SIFO_LANG="$LANG_CODE" bash "$DIR/sifo-desktop.sh" install || warn "Desktop shortcuts were not created; SIFO is still running."
fi
printf '\n'
ok "SIFO Super Chat installed and responding at http://127.0.0.1:7779"
say "Git/SQLite internal aktif; tidak ada layanan AI/agent eksternal yang dipasang atau disentuh." "Internal Git/SQLite is active; no external AI/agent service was installed or modified."
say "Untuk chat AI, gunakan provider yang sudah dikonfigurasi, termasuk Ollama/LiteLLM; API key hanya diperlukan untuk provider API langsung." "For AI chat, use an already configured provider, including Ollama/LiteLLM; an API key is needed only for direct API providers."
say "Perintah layanan: bash sifo-ctl.sh start | stop | restart | status" "Service commands: bash sifo-ctl.sh start | stop | restart | status"
say "Alamat LAN (bila firewall mengizinkan): http://IP-SERVER:7779" "LAN address (when allowed by your firewall): http://SERVER-IP:7779"
printf '\n'
 "$PROFILE_FILE"; then
  PROFILE_BACKUP="$PROFILE_FILE.before-normal-profile-$(date +%Y%m%d-%H%M%S)"
  as_user cp -a "$PROFILE_FILE" "$PROFILE_BACKUP"
  as_user rm -f "$PROFILE_FILE"
  say "Penanda pembatas lama dicadangkan dan dilepas; layanan pendamping kembali terlihat." "The old restrictive profile marker was backed up and removed; companion services are visible again."
fi
# Never overwrite a previously saved manual/all selection.


# Reuse a valid SIFO virtualenv; never delete an existing one.
if [[ -e "$DIR/venv" && ! -x "$DIR/venv/bin/python3" ]]; then
  die "Existing venv is invalid; it was not removed. Inspect $DIR/venv."
fi
if [[ ! -x "$DIR/venv/bin/python3" ]]; then
  as_user python3 -m venv "$DIR/venv"
else
  as_root chown -R "$RUN_USER:$RUN_GROUP" "$DIR/venv"
  as_user python3 -m venv --upgrade "$DIR/venv"
fi
if ! as_user "$DIR/venv/bin/python3" -m pip --version >/dev/null 2>&1; then
  as_user "$DIR/venv/bin/python3" -m ensurepip --upgrade
fi
info "Installing SIFO Python libraries without LiteLLM..."
as_user "$DIR/venv/bin/python3" -m pip install --disable-pip-version-check -r "$DIR/requirements-sifo-only.txt"
as_user "$DIR/venv/bin/python3" -c 'from readability import Document; import django, requests' || die "Core Python dependency check failed."

info "Installing/building React and PlayCanvas frontend..."
if [[ -d "$DIR/frontend/node_modules" ]]; then as_root chown -R "$RUN_USER:$RUN_GROUP" "$DIR/frontend/node_modules"; fi
as_user npm install --prefix "$DIR/frontend" --no-audit --no-fund
as_user npm run build --prefix "$DIR/frontend"
for file in "$DIR/brain_app/static/brain_app/frontend/app.js" "$DIR/brain_app/static/brain_app/frontend/index.html" "$DIR/brain_app/static/brain_app/frontend/scene3d.js"; do
  [[ -s "$file" ]] || die "Frontend build artifact missing: $file"
done
ok "SIFO frontend built."

# Optional speech assets belong to SIFO, not a separate AI server/agent.
if [[ "$SKIP_VOICE" -eq 0 ]]; then
  if [[ "$LANG_CODE" == id ]]; then
    read -r -p "Unduh Piper ID/EN dan Whisper Small (sekitar 500 MB)? [y/N]: " voice_answer || voice_answer=n
  else
    read -r -p "Download Piper ID/EN and Whisper Small (about 500 MB)? [y/N]: " voice_answer || voice_answer=n
  fi
  if [[ "$voice_answer" =~ ^[Yy]$ ]]; then
    as_user "$DIR/venv/bin/python3" - <<'PYVOICE' || warn "Voice download failed; install voice assets later in Voice Studio."
import os, shutil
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
        shutil.copy2(hf_hub_download(repo_id=repo, filename=filename), destination)
whisper = os.path.join(root, "faster-whisper-small")
if not os.path.exists(os.path.join(whisper, "model.bin")):
    snapshot_download(repo_id="Systran/faster-whisper-small", local_dir=whisper)
print("SIFO voice assets ready")
PYVOICE
  fi
fi

# Initialize SIFO's own databases and Git/SQLite orchestration.
info "Initializing SIFO database and internal Git/SQLite Orchestrator..."
cd "$DIR"
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_orchestrator recover
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" migrate --noinput
HAS_STAFF="$(as_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from django.contrib.auth import get_user_model; print('yes' if get_user_model().objects.filter(is_staff=True).exists() else 'no')" | tail -n 1)"
if [[ "$HAS_STAFF" != yes ]]; then
  say "Buat akun administrator SIFO pertama." "Create the first SIFO administrator account."
  as_user "$DIR/venv/bin/python3" "$DIR/manage.py" createsuperuser
fi
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from brain_app.skills import buat_skill_contoh; print(buat_skill_contoh())"
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_orchestrator check
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_orchestrator sync
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_git_orchestrator init
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_git_orchestrator check
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" check

# Replace only SIFO-owned systemd units. Never operate on external service units.
for unit in sifo-super-chat.service sifo-git-orchestrator.service; do
  unit_path="/etc/systemd/system/$unit"
  if as_root test -f "$unit_path"; then as_root cp -a "$unit_path" "$unit_path.backup.$(date +%Y%m%d-%H%M%S)"; fi
done
as_root tee /etc/systemd/system/sifo-git-orchestrator.service >/dev/null <<UNIT_ORCH
[Unit]
Description=SIFO Git and SQLite Orchestrator
After=local-fs.target
Before=sifo-super-chat.service
PartOf=sifo-super-chat.service

[Service]
Type=simple
User=$RUN_USER
Group=$RUN_GROUP
WorkingDirectory=$DIR
EnvironmentFile=-$DIR/.env
ExecStart=$DIR/venv/bin/python3 $DIR/manage.py sifo_git_orchestrator daemon --interval 15 --snapshot-interval 900
Restart=always
RestartSec=5
TimeoutStopSec=20
KillSignal=SIGTERM
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
UNIT_ORCH
as_root tee /etc/systemd/system/sifo-super-chat.service >/dev/null <<UNIT_WEB
[Unit]
Description=SIFO Super Chat
Wants=network-online.target
After=network-online.target sifo-git-orchestrator.service
Requires=sifo-git-orchestrator.service
PropagatesStopTo=sifo-git-orchestrator.service

[Service]
Type=simple
User=$RUN_USER
Group=$RUN_GROUP
WorkingDirectory=$DIR
EnvironmentFile=-$DIR/.env
Environment=NODE_ENV=production
Environment=WEB_BIND_HOST=0.0.0.0
Environment=WEB_PORT=7779
Environment=SIFO_DJANGO_PORT=7780
Environment=SIFO_DJANGO_BIND_HOST=127.0.0.1
ExecStartPre=$DIR/venv/bin/python3 $DIR/manage.py sifo_orchestrator recover
ExecStart=/usr/bin/node $DIR/frontend/server.mjs
Restart=on-failure
RestartSec=5
TimeoutStopSec=20
KillSignal=SIGTERM
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
UNIT_WEB
as_root systemctl daemon-reload
as_root systemctl enable sifo-git-orchestrator.service sifo-super-chat.service
if ! as_root systemctl is-active --quiet sifo-git-orchestrator.service; then as_root systemctl start sifo-git-orchestrator.service; fi
as_root systemctl restart sifo-super-chat.service

REQUIRES="$(as_root systemctl show sifo-super-chat.service -p Requires --value)"
case " $REQUIRES " in
  *" sifo-git-orchestrator.service "*) ;;
  *) die "SIFO is not linked to its internal Git/SQLite Orchestrator." ;;
esac
case " $REQUIRES " in
  *" ollama.service "*|*" sifo-litellm.service "*|*" litellm.service "*|*" hermes-gateway.service "*|*" hermes-webui.service "*|*" opencode-web.service "*)
    die "SIFO main unit still declares a forbidden external dependency." ;;
esac
as_root systemctl is-active --quiet sifo-git-orchestrator.service || die "SIFO Git/SQLite Orchestrator is not active."
as_root systemctl is-active --quiet sifo-super-chat.service || die "SIFO Super Chat service is not active."

HEALTHY=0
for _ in $(seq 1 40); do
  if curl -fsS --max-time 2 http://127.0.0.1:7779/healthz >/dev/null 2>&1; then HEALTHY=1; break; fi
  sleep 1
done
[[ "$HEALTHY" -eq 1 ]] || die "SIFO did not respond on port 7779. Inspect: sudo journalctl -u sifo-super-chat -n 100 --no-pager"

if [[ "$NO_DESKTOP" -eq 0 && -f "$DIR/sifo-desktop.sh" ]]; then
  as_user env HOME="$APP_HOME" SIFO_LANG="$LANG_CODE" bash "$DIR/sifo-desktop.sh" install || warn "Desktop shortcuts were not created; SIFO is still running."
fi
printf '\n'
ok "SIFO Super Chat installed and responding at http://127.0.0.1:7779"
say "Git/SQLite internal aktif; tidak ada layanan AI/agent eksternal yang dipasang atau disentuh." "Internal Git/SQLite is active; no external AI/agent service was installed or modified."
say "Untuk chat AI, gunakan provider yang sudah dikonfigurasi, termasuk Ollama/LiteLLM; API key hanya diperlukan untuk provider API langsung." "For AI chat, use an already configured provider, including Ollama/LiteLLM; an API key is needed only for direct API providers."
say "Perintah layanan: bash sifo-ctl.sh start | stop | restart | status" "Service commands: bash sifo-ctl.sh start | stop | restart | status"
say "Alamat LAN (bila firewall mengizinkan): http://IP-SERVER:7779" "LAN address (when allowed by your firewall): http://SERVER-IP:7779"
printf '\n'
 "$PROFILE_FILE"; then
  PROFILE_BACKUP="$PROFILE_FILE.before-normal-profile-$(date +%Y%m%d-%H%M%S)"
  as_user cp -a "$PROFILE_FILE" "$PROFILE_BACKUP"
  as_user rm -f "$PROFILE_FILE"
  say "Penanda pembatas lama dicadangkan dan dilepas; layanan pendamping kembali terlihat." "The old restrictive profile marker was backed up and removed; companion services are visible again."
fi
# Never overwrite a previously saved manual/all selection.

# Reuse a valid SIFO virtualenv; never delete an existing one.
if [[ -e "$DIR/venv" && ! -x "$DIR/venv/bin/python3" ]]; then
  die "Existing venv is invalid; it was not removed. Inspect $DIR/venv."
fi
if [[ ! -x "$DIR/venv/bin/python3" ]]; then
  as_user python3 -m venv "$DIR/venv"
else
  as_root chown -R "$RUN_USER:$RUN_GROUP" "$DIR/venv"
  as_user python3 -m venv --upgrade "$DIR/venv"
fi
if ! as_user "$DIR/venv/bin/python3" -m pip --version >/dev/null 2>&1; then
  as_user "$DIR/venv/bin/python3" -m ensurepip --upgrade
fi
info "Installing SIFO Python libraries without LiteLLM..."
as_user "$DIR/venv/bin/python3" -m pip install --disable-pip-version-check -r "$DIR/requirements-sifo-only.txt"
as_user "$DIR/venv/bin/python3" -c 'from readability import Document; import django, requests' || die "Core Python dependency check failed."

info "Installing/building React and PlayCanvas frontend..."
if [[ -d "$DIR/frontend/node_modules" ]]; then as_root chown -R "$RUN_USER:$RUN_GROUP" "$DIR/frontend/node_modules"; fi
as_user npm install --prefix "$DIR/frontend" --no-audit --no-fund
as_user npm run build --prefix "$DIR/frontend"
for file in "$DIR/brain_app/static/brain_app/frontend/app.js" "$DIR/brain_app/static/brain_app/frontend/index.html" "$DIR/brain_app/static/brain_app/frontend/scene3d.js"; do
  [[ -s "$file" ]] || die "Frontend build artifact missing: $file"
done
ok "SIFO frontend built."

# Optional speech assets belong to SIFO, not a separate AI server/agent.
if [[ "$SKIP_VOICE" -eq 0 ]]; then
  if [[ "$LANG_CODE" == id ]]; then
    read -r -p "Unduh Piper ID/EN dan Whisper Small (sekitar 500 MB)? [y/N]: " voice_answer || voice_answer=n
  else
    read -r -p "Download Piper ID/EN and Whisper Small (about 500 MB)? [y/N]: " voice_answer || voice_answer=n
  fi
  if [[ "$voice_answer" =~ ^[Yy]$ ]]; then
    as_user "$DIR/venv/bin/python3" - <<'PYVOICE' || warn "Voice download failed; install voice assets later in Voice Studio."
import os, shutil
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
        shutil.copy2(hf_hub_download(repo_id=repo, filename=filename), destination)
whisper = os.path.join(root, "faster-whisper-small")
if not os.path.exists(os.path.join(whisper, "model.bin")):
    snapshot_download(repo_id="Systran/faster-whisper-small", local_dir=whisper)
print("SIFO voice assets ready")
PYVOICE
  fi
fi

# Initialize SIFO's own databases and Git/SQLite orchestration.
info "Initializing SIFO database and internal Git/SQLite Orchestrator..."
cd "$DIR"
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_orchestrator recover
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" migrate --noinput
HAS_STAFF="$(as_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from django.contrib.auth import get_user_model; print('yes' if get_user_model().objects.filter(is_staff=True).exists() else 'no')" | tail -n 1)"
if [[ "$HAS_STAFF" != yes ]]; then
  say "Buat akun administrator SIFO pertama." "Create the first SIFO administrator account."
  as_user "$DIR/venv/bin/python3" "$DIR/manage.py" createsuperuser
fi
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from brain_app.skills import buat_skill_contoh; print(buat_skill_contoh())"
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_orchestrator check
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_orchestrator sync
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_git_orchestrator init
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_git_orchestrator check
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" check

# Replace only SIFO-owned systemd units. Never operate on external service units.
for unit in sifo-super-chat.service sifo-git-orchestrator.service; do
  unit_path="/etc/systemd/system/$unit"
  if as_root test -f "$unit_path"; then as_root cp -a "$unit_path" "$unit_path.backup.$(date +%Y%m%d-%H%M%S)"; fi
done
as_root tee /etc/systemd/system/sifo-git-orchestrator.service >/dev/null <<UNIT_ORCH
[Unit]
Description=SIFO Git and SQLite Orchestrator
After=local-fs.target
Before=sifo-super-chat.service
PartOf=sifo-super-chat.service

[Service]
Type=simple
User=$RUN_USER
Group=$RUN_GROUP
WorkingDirectory=$DIR
EnvironmentFile=-$DIR/.env
ExecStart=$DIR/venv/bin/python3 $DIR/manage.py sifo_git_orchestrator daemon --interval 15 --snapshot-interval 900
Restart=always
RestartSec=5
TimeoutStopSec=20
KillSignal=SIGTERM
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
UNIT_ORCH
as_root tee /etc/systemd/system/sifo-super-chat.service >/dev/null <<UNIT_WEB
[Unit]
Description=SIFO Super Chat
Wants=network-online.target
After=network-online.target sifo-git-orchestrator.service
Requires=sifo-git-orchestrator.service
PropagatesStopTo=sifo-git-orchestrator.service

[Service]
Type=simple
User=$RUN_USER
Group=$RUN_GROUP
WorkingDirectory=$DIR
EnvironmentFile=-$DIR/.env
Environment=NODE_ENV=production
Environment=WEB_BIND_HOST=0.0.0.0
Environment=WEB_PORT=7779
Environment=SIFO_DJANGO_PORT=7780
Environment=SIFO_DJANGO_BIND_HOST=127.0.0.1
ExecStartPre=$DIR/venv/bin/python3 $DIR/manage.py sifo_orchestrator recover
ExecStart=/usr/bin/node $DIR/frontend/server.mjs
Restart=on-failure
RestartSec=5
TimeoutStopSec=20
KillSignal=SIGTERM
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
UNIT_WEB
as_root systemctl daemon-reload
as_root systemctl enable sifo-git-orchestrator.service sifo-super-chat.service
if ! as_root systemctl is-active --quiet sifo-git-orchestrator.service; then as_root systemctl start sifo-git-orchestrator.service; fi
as_root systemctl restart sifo-super-chat.service

REQUIRES="$(as_root systemctl show sifo-super-chat.service -p Requires --value)"
case " $REQUIRES " in
  *" sifo-git-orchestrator.service "*) ;;
  *) die "SIFO is not linked to its internal Git/SQLite Orchestrator." ;;
esac
case " $REQUIRES " in
  *" ollama.service "*|*" sifo-litellm.service "*|*" litellm.service "*|*" hermes-gateway.service "*|*" hermes-webui.service "*|*" opencode-web.service "*)
    die "SIFO main unit still declares a forbidden external dependency." ;;
esac
as_root systemctl is-active --quiet sifo-git-orchestrator.service || die "SIFO Git/SQLite Orchestrator is not active."
as_root systemctl is-active --quiet sifo-super-chat.service || die "SIFO Super Chat service is not active."

HEALTHY=0
for _ in $(seq 1 40); do
  if curl -fsS --max-time 2 http://127.0.0.1:7779/healthz >/dev/null 2>&1; then HEALTHY=1; break; fi
  sleep 1
done
[[ "$HEALTHY" -eq 1 ]] || die "SIFO did not respond on port 7779. Inspect: sudo journalctl -u sifo-super-chat -n 100 --no-pager"

if [[ "$NO_DESKTOP" -eq 0 && -f "$DIR/sifo-desktop.sh" ]]; then
  as_user env HOME="$APP_HOME" SIFO_LANG="$LANG_CODE" bash "$DIR/sifo-desktop.sh" install || warn "Desktop shortcuts were not created; SIFO is still running."
fi
printf '\n'
ok "SIFO Super Chat installed and responding at http://127.0.0.1:7779"
say "Git/SQLite internal aktif; tidak ada layanan AI/agent eksternal yang dipasang atau disentuh." "Internal Git/SQLite is active; no external AI/agent service was installed or modified."
say "Untuk chat AI, gunakan provider yang sudah dikonfigurasi, termasuk Ollama/LiteLLM; API key hanya diperlukan untuk provider API langsung." "For AI chat, use an already configured provider, including Ollama/LiteLLM; an API key is needed only for direct API providers."
say "Perintah layanan: bash sifo-ctl.sh start | stop | restart | status" "Service commands: bash sifo-ctl.sh start | stop | restart | status"
say "Alamat LAN (bila firewall mengizinkan): http://IP-SERVER:7779" "LAN address (when allowed by your firewall): http://SERVER-IP:7779"
printf '\n'
 "$PROFILE_FILE"; then
  PROFILE_BACKUP="$PROFILE_FILE.before-normal-profile-$(date +%Y%m%d-%H%M%S)"
  as_user cp -a "$PROFILE_FILE" "$PROFILE_BACKUP"
  as_user rm -f "$PROFILE_FILE"
  say "Penanda pembatas lama dicadangkan dan dilepas; layanan pendamping kembali terlihat." "The old restrictive profile marker was backed up and removed; companion services are visible again."
fi
# Never overwrite a previously saved manual/all selection.


# Reuse a valid SIFO virtualenv; never delete an existing one.
if [[ -e "$DIR/venv" && ! -x "$DIR/venv/bin/python3" ]]; then
  die "Existing venv is invalid; it was not removed. Inspect $DIR/venv."
fi
if [[ ! -x "$DIR/venv/bin/python3" ]]; then
  as_user python3 -m venv "$DIR/venv"
else
  as_root chown -R "$RUN_USER:$RUN_GROUP" "$DIR/venv"
  as_user python3 -m venv --upgrade "$DIR/venv"
fi
if ! as_user "$DIR/venv/bin/python3" -m pip --version >/dev/null 2>&1; then
  as_user "$DIR/venv/bin/python3" -m ensurepip --upgrade
fi
info "Installing SIFO Python libraries without LiteLLM..."
as_user "$DIR/venv/bin/python3" -m pip install --disable-pip-version-check -r "$DIR/requirements-sifo-only.txt"
as_user "$DIR/venv/bin/python3" -c 'from readability import Document; import django, requests' || die "Core Python dependency check failed."

info "Installing/building React and PlayCanvas frontend..."
if [[ -d "$DIR/frontend/node_modules" ]]; then as_root chown -R "$RUN_USER:$RUN_GROUP" "$DIR/frontend/node_modules"; fi
as_user npm install --prefix "$DIR/frontend" --no-audit --no-fund
as_user npm run build --prefix "$DIR/frontend"
for file in "$DIR/brain_app/static/brain_app/frontend/app.js" "$DIR/brain_app/static/brain_app/frontend/index.html" "$DIR/brain_app/static/brain_app/frontend/scene3d.js"; do
  [[ -s "$file" ]] || die "Frontend build artifact missing: $file"
done
ok "SIFO frontend built."

# Optional speech assets belong to SIFO, not a separate AI server/agent.
if [[ "$SKIP_VOICE" -eq 0 ]]; then
  if [[ "$LANG_CODE" == id ]]; then
    read -r -p "Unduh Piper ID/EN dan Whisper Small (sekitar 500 MB)? [y/N]: " voice_answer || voice_answer=n
  else
    read -r -p "Download Piper ID/EN and Whisper Small (about 500 MB)? [y/N]: " voice_answer || voice_answer=n
  fi
  if [[ "$voice_answer" =~ ^[Yy]$ ]]; then
    as_user "$DIR/venv/bin/python3" - <<'PYVOICE' || warn "Voice download failed; install voice assets later in Voice Studio."
import os, shutil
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
        shutil.copy2(hf_hub_download(repo_id=repo, filename=filename), destination)
whisper = os.path.join(root, "faster-whisper-small")
if not os.path.exists(os.path.join(whisper, "model.bin")):
    snapshot_download(repo_id="Systran/faster-whisper-small", local_dir=whisper)
print("SIFO voice assets ready")
PYVOICE
  fi
fi

# Initialize SIFO's own databases and Git/SQLite orchestration.
info "Initializing SIFO database and internal Git/SQLite Orchestrator..."
cd "$DIR"
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_orchestrator recover
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" migrate --noinput
HAS_STAFF="$(as_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from django.contrib.auth import get_user_model; print('yes' if get_user_model().objects.filter(is_staff=True).exists() else 'no')" | tail -n 1)"
if [[ "$HAS_STAFF" != yes ]]; then
  say "Buat akun administrator SIFO pertama." "Create the first SIFO administrator account."
  as_user "$DIR/venv/bin/python3" "$DIR/manage.py" createsuperuser
fi
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from brain_app.skills import buat_skill_contoh; print(buat_skill_contoh())"
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_orchestrator check
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_orchestrator sync
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_git_orchestrator init
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_git_orchestrator check
as_user "$DIR/venv/bin/python3" "$DIR/manage.py" check

# Replace only SIFO-owned systemd units. Never operate on external service units.
for unit in sifo-super-chat.service sifo-git-orchestrator.service; do
  unit_path="/etc/systemd/system/$unit"
  if as_root test -f "$unit_path"; then as_root cp -a "$unit_path" "$unit_path.backup.$(date +%Y%m%d-%H%M%S)"; fi
done
as_root tee /etc/systemd/system/sifo-git-orchestrator.service >/dev/null <<UNIT_ORCH
[Unit]
Description=SIFO Git and SQLite Orchestrator
After=local-fs.target
Before=sifo-super-chat.service
PartOf=sifo-super-chat.service

[Service]
Type=simple
User=$RUN_USER
Group=$RUN_GROUP
WorkingDirectory=$DIR
EnvironmentFile=-$DIR/.env
ExecStart=$DIR/venv/bin/python3 $DIR/manage.py sifo_git_orchestrator daemon --interval 15 --snapshot-interval 900
Restart=always
RestartSec=5
TimeoutStopSec=20
KillSignal=SIGTERM
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
UNIT_ORCH
as_root tee /etc/systemd/system/sifo-super-chat.service >/dev/null <<UNIT_WEB
[Unit]
Description=SIFO Super Chat
Wants=network-online.target
After=network-online.target sifo-git-orchestrator.service
Requires=sifo-git-orchestrator.service
PropagatesStopTo=sifo-git-orchestrator.service

[Service]
Type=simple
User=$RUN_USER
Group=$RUN_GROUP
WorkingDirectory=$DIR
EnvironmentFile=-$DIR/.env
Environment=NODE_ENV=production
Environment=WEB_BIND_HOST=0.0.0.0
Environment=WEB_PORT=7779
Environment=SIFO_DJANGO_PORT=7780
Environment=SIFO_DJANGO_BIND_HOST=127.0.0.1
ExecStartPre=$DIR/venv/bin/python3 $DIR/manage.py sifo_orchestrator recover
ExecStart=/usr/bin/node $DIR/frontend/server.mjs
Restart=on-failure
RestartSec=5
TimeoutStopSec=20
KillSignal=SIGTERM
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
UNIT_WEB
as_root systemctl daemon-reload
as_root systemctl enable sifo-git-orchestrator.service sifo-super-chat.service
if ! as_root systemctl is-active --quiet sifo-git-orchestrator.service; then as_root systemctl start sifo-git-orchestrator.service; fi
as_root systemctl restart sifo-super-chat.service

REQUIRES="$(as_root systemctl show sifo-super-chat.service -p Requires --value)"
case " $REQUIRES " in
  *" sifo-git-orchestrator.service "*) ;;
  *) die "SIFO is not linked to its internal Git/SQLite Orchestrator." ;;
esac
case " $REQUIRES " in
  *" ollama.service "*|*" sifo-litellm.service "*|*" litellm.service "*|*" hermes-gateway.service "*|*" hermes-webui.service "*|*" opencode-web.service "*)
    die "SIFO main unit still declares a forbidden external dependency." ;;
esac
as_root systemctl is-active --quiet sifo-git-orchestrator.service || die "SIFO Git/SQLite Orchestrator is not active."
as_root systemctl is-active --quiet sifo-super-chat.service || die "SIFO Super Chat service is not active."

HEALTHY=0
for _ in $(seq 1 40); do
  if curl -fsS --max-time 2 http://127.0.0.1:7779/healthz >/dev/null 2>&1; then HEALTHY=1; break; fi
  sleep 1
done
[[ "$HEALTHY" -eq 1 ]] || die "SIFO did not respond on port 7779. Inspect: sudo journalctl -u sifo-super-chat -n 100 --no-pager"

if [[ "$NO_DESKTOP" -eq 0 && -f "$DIR/sifo-desktop.sh" ]]; then
  as_user env HOME="$APP_HOME" SIFO_LANG="$LANG_CODE" bash "$DIR/sifo-desktop.sh" install || warn "Desktop shortcuts were not created; SIFO is still running."
fi
printf '\n'
ok "SIFO Super Chat installed and responding at http://127.0.0.1:7779"
say "Git/SQLite internal aktif; tidak ada layanan AI/agent eksternal yang dipasang atau disentuh." "Internal Git/SQLite is active; no external AI/agent service was installed or modified."
say "Untuk chat AI, gunakan provider yang sudah dikonfigurasi, termasuk Ollama/LiteLLM; API key hanya diperlukan untuk provider API langsung." "For AI chat, use an already configured provider, including Ollama/LiteLLM; an API key is needed only for direct API providers."
say "Perintah layanan: bash sifo-ctl.sh start | stop | restart | status" "Service commands: bash sifo-ctl.sh start | stop | restart | status"
say "Alamat LAN (bila firewall mengizinkan): http://IP-SERVER:7779" "LAN address (when allowed by your firewall): http://SERVER-IP:7779"
printf '\n'
