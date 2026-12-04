#!/usr/bin/env bash
# SIFO Super Chat (proyek: ai_otak_lokal) - install.sh
# Lisensi skrip & komentar / License for script & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen yang diinstal mempertahankan lisensinya masing-masing / Installed components keep
# their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
# ============================================================
#  SIFO Super Chat — Installer Otomatis Semua Distro Linux
#  All-in-one automatic installer for every Linux distro.
#  Menyiapkan: Python, Git, Ollama + model, venv + pustaka
#  (termasuk PyAV yang cocok untuk Python 3.14), model suara
#  (Piper ID/EN + Whisper STT), LiteLLM proxy, layanan systemd
#  (web :7779 & litellm :4000).
#  Fitur: pilihan bahasa ID/EN interaktif + progress bar
#  animasi persen / bilingual ID/EN + animated % progress bar.
#  Saat web dimatikan, LiteLLM & Ollama ikut berhenti /
#  stopping the web app also stops LiteLLM & Ollama.
#  Jalankan / Run:  sudo bash install.sh   (atau / or: bash install.sh)
# ============================================================
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT_WEB="${PORT_WEB:-7779}"
PORT_LITELLM="${PORT_LITELLM:-4000}"
PROFIL="${PROFIL:-sifo-laptop-4gb}"
LOGF="$(mktemp /tmp/sifo-install-log.XXXXXX)"
trap 'rm -f "$LOGF"' EXIT

# ------------------------------------------------------------
# 0. PILIH BAHASA / LANGUAGE SELECTION
# ------------------------------------------------------------
BAHASA="${SIFO_LANG:-}"
if [ -z "$BAHASA" ]; then
  if [ -t 0 ]; then
    echo
    echo "  \033[1;36m🦉 SIFO Super Chat Installer\033[0m"
    echo "  ───────────────────────────────────────────"
    echo "   [1] Bahasa Indonesia"
    echo "   [2] English"
    printf "  Pilih / Choose [1/2, default 1]: "
    read -r LANG_CHOICE
    case "$LANG_CHOICE" in 2) BAHASA="en";; *) BAHASA="id";; esac
  else
    BAHASA="id"
  fi
fi
export BAHASA

say() {  # say <id-text> <en-text>
  if [ "$BAHASA" = "en" ]; then echo -e "$2"; else echo -e "$1"; fi
}

# ------------------------------------------------------------
# ANIMASI PROGRESS / ANIMATED PROGRESS BAR
# ------------------------------------------------------------
STEP=0
STEPS=11
BARW=32

bar() {  # bar <persen> <label>
  local p="$1" label="$2" filled i out
  filled=$(( p * BARW / 100 )); [ "$filled" -gt "$BARW" ] && filled=$BARW
  out=""
  for ((i=0; i<filled; i++)); do out+="█"; done
  for ((i=filled; i<BARW; i++)); do out+="░"; done
  printf "\r  \033[1;36m[%s]\033[0m \033[1m%3d%%\033[0m %s" "$out" "$p" "$label"
}

step_label() {  # tampilkan label langkah / show step label
  local idl="$1" enl="$2"
  if [ "$BAHASA" = "en" ]; then printf "  \033[2m[%d/%d]\033[0m %s\n" "$((STEP+1))" "$STEPS" "$enl"
  else printf "  \033[2m[%d/%d]\033[0m %s\n" "$((STEP+1))" "$STEPS" "$idl"; fi
}

run_step() {  # run_step <id-label> <en-label> <cmd...>
  local idl="$1" enl="$2"; shift 2
  local label="$idl"; [ "$BAHASA" = "en" ] && label="$enl"
  STEP=$((STEP+1))
  local pstart=$(( (STEP-1)*100/STEPS )) pend=$(( STEP*100/STEPS ))
  step_label "$idl" "$enl"
  ( "$@" ) >"$LOGF" 2>&1 &
  local pid=$! q=$pstart
  while kill -0 "$pid" 2>/dev/null; do
    q=$(( q+2 )); [ "$q" -ge "$pend" ] && q=$(( pend-1 ))
    bar "$q" "$label"; sleep 0.12
  done
  if wait "$pid"; then
    bar "$pend" "$label"; echo
  else
    echo
    say "\033[1;31m[SIFO ERROR]\033[0m Langkah gagal: $idl" \
           "\033[1;31m[SIFO ERROR]\033[0m Step failed: $enl"
    say "Log 10 baris terakhir / last 10 log lines:" "Log 10 baris terakhir / last 10 log lines:"
    tail -n 10 "$LOGF" || true
    exit 1
  fi
}

log()  { say "\033[1;36m[SIFO]\033[0m $*" "\033[1;36m[SIFO]\033[0m $*"; }
gagal(){ say "\033[1;31m[SIFO ERROR]\033[0m $*" "\033[1;31m[SIFO ERROR]\033[0m $*"; exit 1; }

# ------------------------------------------------------------
# HAK AKSES / PRIVILEGES
# ------------------------------------------------------------
SUDO=""
if [ "$(id -u)" -ne 0 ]; then
  command -v sudo >/dev/null 2>&1 && SUDO="sudo" \
    || gagal "Butuh root/sudo. / Root/sudo required."
fi

# ------------------------------------------------------------
# 1. DETEKSI DISTRO & PAKET DASAR + DEPS BUILD PyAV
# ------------------------------------------------------------
say "🦉 \033[1mSIFO SUPER CHAT — Installer\033[0m" "🦉 \033[1mSIFO SUPER CHAT — Installer\033[0m"
log "$( [ "$BAHASA" = en ] && echo "Detecting distro..." || echo "Mendeteksi distro..." )"
PKG=""
if   command -v apt-get >/dev/null 2>&1; then PKG="apt";
elif command -v dnf     >/dev/null 2>&1; then PKG="dnf";
elif command -v yum     >/dev/null 2>&1; then PKG="yum";
elif command -v pacman  >/dev/null 2>&1; then PKG="pacman";
elif command -v zypper  >/dev/null 2>&1; then PKG="zypper";
elif command -v apk     >/dev/null 2>&1; then PKG="apk";
else gagal "Distro tidak dikenali. Instal python3, git, curl manual lalu jalankan ulang. / Unknown distro. Install python3, git, curl manually then re-run."
fi
log "$( [ "$BAHASA" = en ] && echo "Package manager: $PKG" || echo "Manajer paket: $PKG" )"

pasang() {
  case "$PKG" in
    apt)    $SUDO apt-get update -y && $SUDO DEBIAN_FRONTEND=noninteractive apt-get install -y "$@" ;;
    dnf)    $SUDO dnf install -y "$@" ;;
    yum)    $SUDO yum install -y "$@" ;;
    pacman) $SUDO pacman -Sy --noconfirm "$@" ;;
    zypper) $SUDO zypper install -y "$@" ;;
    apk)    $SUDO apk add --no-progress "$@" ;;
  esac
}

deps_dasar() {
  case "$PKG" in
    apt)    pasang python3 python3-venv python3-pip git curl ca-certificates pkg-config build-essential \
                 libavcodec-dev libavformat-dev libavutil-dev libswscale-dev \
                 libswresample-dev libavfilter-dev libavdevice-dev ;;
    dnf|yum)pasang python3 python3-pip git curl gcc make pkgconf-pkg-config \
                 ffmpeg-devel libavcodec-devel libavformat-devel libavutil-devel || true ;;
    pacman) pasang python python-pip git curl base-devel pkgconf ffmpeg || true ;;
    zypper) pasang python3 python3-pip git curl pkg-config patterns-devel-base-devel_kernel-devel || true \
            ; zypper -n install ffmpeg-7-generic-devel 2>/dev/null || true ;;
    apk)    pasang python3 py3-pip git curl build-base pkgconfig ffmpeg-dev || true ;;
  esac
}

run_step \
  "Paket sistem + deps build PyAV" \
  "System packages + PyAV build deps" \
  deps_dasar

# ------------------------------------------------------------
# 2. OLLAMA (jika belum ada) / OLLAMA (if missing)
# ------------------------------------------------------------
if command -v ollama >/dev/null 2>&1; then
  run_step \
    "Ollama sudah terpasang ($(ollama --version 2>/dev/null || echo '?'))" \
    "Ollama already installed ($(ollama --version 2>/dev/null || echo '?'))" \
    true
else
  run_step \
    "Menginstal Ollama" \
    "Installing Ollama" \
    bash -c 'curl -fsSL https://ollama.com/install.sh | sh'
fi

# ------------------------------------------------------------
# 2b. SESUAIKAN KONFIGURASI TANPA MERUSAK YANG SUDAH ADA
#     ADAPT CONFIG WITHOUT BREAKING WHAT EXISTS
#     Deteksi dulu; kalau beda -> pilih AMAN atau PROFIL.
#     Detect first; if it differs -> choose SAFE or PROFILE.
#     Backup otomatis SEBELUM mengubah apa pun / automatic
#     backup BEFORE any change, everything restorable.
# ------------------------------------------------------------
log "$( [ "$BAHASA" = en ] && echo "Checking existing configuration..." || echo "Memeriksa konfigurasi yang sudah ada..." )"
python3 "$DIR/sistem_tool.py" -b "$BAHASA" status --profil "$PROFIL" --ringkas || true

MODE_KONFIG="${MODE_KONFIG:-}"
if [ -z "$MODE_KONFIG" ]; then
  if [ -t 0 ]; then
    echo
    if [ "$BAHASA" = "en" ]; then
      echo "  Config differs or missing. Choose:"
      echo "  [1] SAFE    - keep existing untouched, create what is missing (default)"
      echo "  [2] PROFILE - align with profile '$PROFIL' (automatic backup first)"
      read -r -p "  Choice [1/2, default 1]: " jawab_konfig
    else
      echo "  Konfigurasi berbeda/belum ada. Pilih:"
      echo "  [1] AMAN    - yang sudah ada tidak diubah, yang hilang dibuat (default)"
      echo "  [2] PROFIL  - samakan dengan profil '$PROFIL' (backup otomatis dulu)"
      read -r -p "  Pilihan [1/2, default 1]: " jawab_konfig
    fi
    case "$jawab_konfig" in 2) MODE_KONFIG="pakai-profil";; *) MODE_KONFIG="aman";; esac
  else
    MODE_KONFIG="aman"
    log "Non-interaktif: mode AMAN. / Non-interactive: SAFE mode."
  fi
fi

STEP=$((STEP+1)); step_label \
  "Menerapkan konfigurasi (profil: $PROFIL, mode: $MODE_KONFIG)" \
  "Applying configuration (profile: $PROFIL, mode: $MODE_KONFIG)"
if SIFO_SUDO="$SUDO" SIFO_PROFIL="$PROFIL" python3 "$DIR/sistem_tool.py" -b "$BAHASA" \
     terapkan --profil "$PROFIL" --mode "$MODE_KONFIG"; then
  bar $(( STEP*100/STEPS )) "config"; echo
else
  log "  $( [ "$BAHASA" = en ] && echo "Adapt manually later: python3 sistem_tool.py status" || echo "Sesuaikan manual nanti: python3 sistem_tool.py status" )"
  bar $(( STEP*100/STEPS )) "config"; echo
fi

# ------------------------------------------------------------
# 3. VENV + PUSTAKA PYTHON (termasuk PyAV utk Python 3.14)
# ------------------------------------------------------------
pasang_pip() {
  python3 -m venv "$DIR/venv"
  # shellcheck disable=SC1091
  source "$DIR/venv/bin/activate"
  pip install --upgrade pip setuptools wheel -q
  if ! pip install -r "$DIR/requirements.txt" -q; then
    log "  $( [ "$BAHASA" = en ] && echo "Retrying with newest PyAV wheel..." || echo "Mencoba ulang dengan wheel PyAV terbaru..." )"
    pip install --upgrade --only-binary :all: av -q || pip install --upgrade av -q
    pip install -r "$DIR/requirements.txt" -q
  fi
  python3 -c "import av" 2>/dev/null || \
    pip install --upgrade av -q
  python3 -c "import av; print('PyAV OK:', av.__version__)"
}

run_step \
  "Virtual environment + pustaka Python" \
  "Virtual environment + Python libraries" \
  pasang_pip
# shellcheck disable=SC1091
source "$DIR/venv/bin/activate"

# ------------------------------------------------------------
# 4. PULL MODEL OLLAMA YANG DIPAKAI / PULL OLLAMA MODELS
# ------------------------------------------------------------
tarik_model() {
  local gagal_model=0
  for M in "lfm3:latest" "lfm3-fast:latest" "lfm3-nothink:latest" \
           "hf.co/unsloth/granite-4.0-micro-GGUF:Q3_K_S" \
           "hf.co/ReStranger/LFM3-1.7B-Claude-Code-Abliterated-GGUF:Q4_K_M" \
           "hf.co/unsloth/Qwen3-4B-Instruct-2507-GGUF:Q3_K_S" \
           "hf.co/unsloth/Ministral-3-3B-Instruct-2512-GGUF:UD-IQ3_XXS" \
           "nomic-embed-text"; do
    ollama pull "$M" || { echo "  (lewati / skip: $M)"; gagal_model=1; }
  done
  return 0
}

run_step \
  "Menarik model Ollama (bisa lama)" \
  "Pulling Ollama models (may take a while)" \
  tarik_model

# ------------------------------------------------------------
# 5. MODEL SUARA OFFLINE (PIPER + WHISPER) / OFFLINE VOICE MODELS
# ------------------------------------------------------------
unduh_suara() {
  cd "$DIR"
  python3 - <<'PYEOF'
import os
os.chdir(os.environ.get("SIFO_DIR", os.path.dirname(os.path.abspath("__file__"))))
from huggingface_hub import hf_hub_download, snapshot_download

def piper(repo, fname, out):
    if os.path.exists(out):
        print("  sudah ada / already exists:", out); return
    p = hf_hub_download(repo_id=repo, filename=fname)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    import shutil; shutil.copy(p, out); print("  OK:", out)

piper("rhasspy/piper-voices", "id/id_ID/news_tts/medium/id_ID-news_tts-medium.onnx",
      "models/id_ID-news_tts-medium.onnx")
piper("rhasspy/piper-voices", "id/id_ID/news_tts/medium/id_ID-news_tts-medium.onnx.json",
      "models/id_ID-news_tts-medium.onnx.json")
piper("rhasspy/piper-voices", "en/en_US/lessac/medium/en_US-lessac-medium.onnx",
      "models/en_US-lessac-medium.onnx")
piper("rhasspy/piper-voices", "en/en_US/lessac/medium/en_US-lessac-medium.onnx.json",
      "models/en_US-lessac-medium.onnx.json")

if not os.path.exists("models/faster-whisper-small/model.bin"):
    print("  mengunduh / downloading faster-whisper-small (~470 MB)...")
    snapshot_download("Systran/faster-whisper-small", local_dir="models/faster-whisper-small")
    print("  OK: models/faster-whisper-small")
PYEOF
}

run_step \
  "Model suara offline (Piper ID/EN + Whisper)" \
  "Offline voice models (Piper ID/EN + Whisper)" \
  unduh_suara

# ------------------------------------------------------------
# 6. LITELLM PROXY (PIP + KONFIG) / LITELLM PROXY
# ------------------------------------------------------------
run_step \
  "LiteLLM proxy" \
  "LiteLLM proxy" \
  bash -c 'pip install -q "litellm[proxy]" || echo "  (LiteLLM gagal terpasang — web tetap jalan tanpa proxy / install failed — web still works without proxy)"'

# ------------------------------------------------------------
# 7. LAYANAN SYSTEMD: WEB :7779 & LITELLM :4000
#    Web berhenti => LiteLLM & Ollama ikut berhenti /
#    Web stopped => LiteLLM & Ollama stop as well
#    (ExecStopPost + SIFO_STOP_SERVICES_ON_EXIT)
# ------------------------------------------------------------
buat_unit() {
  cat > /tmp/sifo-web.service <<EOF
[Unit]
Description=SIFO Super Chat (Django + Ollama + SQLite-vec + Git)
After=network.target ollama.service
Wants=ollama.service

[Service]
Type=simple
WorkingDirectory=$DIR
Environment=SIFO_STOP_SERVICES_ON_EXIT=1
Environment=PORT_WEB=$PORT_WEB
ExecStart=$DIR/venv/bin/python $DIR/manage.py runserver 127.0.0.1:$PORT_WEB
ExecStopPost=$DIR/sifo-services.sh stop
Restart=always
RestartSec=3
User=$(whoami)

[Install]
WantedBy=multi-user.target
EOF
  cat > /tmp/sifo-litellm.service <<EOF
[Unit]
Description=SIFO LiteLLM Proxy (failover multi-model Ollama)
After=network.target ollama.service
Wants=ollama.service

[Service]
Type=simple
WorkingDirectory=$DIR
ExecStart=$DIR/venv/bin/litellm --config $DIR/deploy/litellm_config.yaml --host 127.0.0.1 --port $PORT_LITELLM
Restart=always
RestartSec=3
User=$(whoami)

[Install]
WantedBy=multi-user.target
EOF
  $SUDO tee /etc/systemd/system/sifo-super-chat.service >/dev/null < /tmp/sifo-web.service
  $SUDO tee /etc/systemd/system/sifo-litellm.service  >/dev/null < /tmp/sifo-litellm.service
  rm -f /tmp/sifo-web.service /tmp/sifo-litellm.service
  $SUDO systemctl daemon-reload
  $SUDO systemctl enable sifo-litellm sifo-super-chat >/dev/null 2>&1 || true
  $SUDO systemctl restart sifo-litellm sifo-super-chat || true
}

chmod +x "$DIR/sifo-services.sh"
run_step \
  "Layanan systemd (web :$PORT_WEB & litellm :$PORT_LITELLM)" \
  "Systemd services (web :$PORT_WEB & litellm :$PORT_LITELLM)" \
  buat_unit

# ------------------------------------------------------------
# 8. MIGRASI DATABASE & SKILL CONTOH / DB MIGRATION & SAMPLE SKILL
# ------------------------------------------------------------
siapkan_app() {
  cd "$DIR"
  python3 manage.py migrate -v 0
  python3 manage.py shell -c "
from brain_app.skills import buat_skill_contoh
print('skill contoh / sample skill:', buat_skill_contoh())
" 2>/dev/null || true
}

run_step \
  "Migrasi database & skill contoh" \
  "Database migration & sample skill" \
  siapkan_app

# ------------------------------------------------------------
# SELESAI / DONE
# ------------------------------------------------------------
bar 100 "$( [ "$BAHASA" = en ] && echo "Selesai!" || echo "Selesai!" )"; echo
echo
log "=============================================================="
if [ "$BAHASA" = "en" ]; then
  log " SIFO SUPER CHAT IS READY!"
  log "   Web UI        : http://127.0.0.1:$PORT_WEB"
  log "   LiteLLM proxy : http://127.0.0.1:$PORT_LITELLM/v1"
  log "   Services      : ./sifo-services.sh {start|stop|stop-all|status}"
  log "   Stopping the web app also stops LiteLLM & Ollama."
  log "   Status        : systemctl status sifo-super-chat sifo-litellm"
  log "   Logs          : journalctl -u sifo-super-chat -f"
  log "   Uninstall     : bash uninstaller.sh  (keeps Ollama & LiteLLM)"
  log "   Config backup : python3 sistem_tool.py backup | restore | status"
else
  log " SIFO SUPER CHAT SIAP!"
  log "   Web UI        : http://127.0.0.1:$PORT_WEB"
  log "   LiteLLM proxy : http://127.0.0.1:$PORT_LITELLM/v1"
  log "   Layanan       : ./sifo-services.sh {start|stop|stop-all|status}"
  log "   Web dimatikan => LiteLLM & Ollama ikut berhenti."
  log "   Status        : systemctl status sifo-super-chat sifo-litellm"
  log "   Log           : journalctl -u sifo-super-chat -f"
  log "   Uninstall     : bash uninstaller.sh  (Ollama & LiteLLM dibiarkan)"
  log "   Backup konfig : python3 sistem_tool.py backup | restore | status"
fi
log "=============================================================="
