#!/bin/bash
set -Eeuo pipefail
SIFO_LANG="${SIFO_LANG-}"
LC="${SIFO_LANG:-id}"
NO_COLOR="${NO_COLOR:-}"
# Accessible terminal theme. Respect redirected output and NO_COLOR.
if [ -t 1 ] && [ -z "$NO_COLOR" ]; then
  C_RESET=$'\033[0m'; C_BOLD=$'\033[1m'; C_DIM=$'\033[2m'
  C_CYAN=$'\033[1;36m'; C_BLUE=$'\033[1;34m'; C_PURPLE=$'\033[1;35m'
  C_GREEN=$'\033[1;32m'; C_YELLOW=$'\033[1;33m'; C_RED=$'\033[1;31m'
else
  C_RESET=''; C_BOLD=''; C_DIM=''; C_CYAN=''; C_BLUE=''; C_PURPLE=''
  C_GREEN=''; C_YELLOW=''; C_RED=''
fi
say() {
  local id_text="$1" en_text="$2"; shift 2
  if [ "$LC" = "id" ]; then printf "$id_text\n" "$@"; else printf "$en_text\n" "$@"; fi
}
emit() {
  local color="$1" label="$2" id_text="$3" en_text="$4"; shift 4
  printf '%b[%s]%b ' "$color$C_BOLD" "$label" "$C_RESET"
  if [ "$LC" = "id" ]; then printf "$id_text\n" "$@"; else printf "$en_text\n" "$@"; fi
}
info()    { emit "$C_CYAN" INFO "$@"; }
success() { emit "$C_GREEN" "  OK  " "$@"; }
warning() { emit "$C_YELLOW" WARN "$@"; }
error()   { emit "$C_RED" ERROR "$@" >&2; }
step() {
  local number="$1" id_text="$2" en_text="$3" title
  if [ "$LC" = "id" ]; then title="$id_text"; else title="$en_text"; fi
  printf '\n%b[ STEP %s / 06 ]%b %s\n' "$C_BLUE$C_BOLD" "$number" "$C_RESET" "$title"
}
prompt() {
  if [ "$LC" = "id" ]; then printf '%b' "$C_PURPLE$1$C_RESET"; else printf '%b' "$C_PURPLE$2$C_RESET"; fi
}
animate_intro() {
  local frame label
  if [ ! -t 1 ]; then say "Menyiapkan ruang kerja AI lokal..." "Preparing your local AI workspace..."; return; fi
  if [ "$LC" = "id" ]; then label="Menyiapkan ruang kerja AI lokal"; else label="Preparing your local AI workspace"; fi
  for frame in '◐' '◓' '◑' '◒'; do
    printf '\r%b%s%b  %s...' "$C_CYAN$C_BOLD" "$frame" "$C_RESET" "$label"
    sleep 0.10
  done
  printf '\r%b✓%b  %s.                              \n' "$C_GREEN$C_BOLD" "$C_RESET" "$label"
}
trap 'code=$?; error "Installer berhenti pada baris %s (kode keluar %s). Periksa pesan di atas. Konfigurasi dan data lama tidak sengaja dihapus." "Installation stopped at line %s (exit code %s). Review the output above. Existing configuration and data have not been intentionally removed." "$LINENO" "$code"; exit "$code"' ERR
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUN_USER="${SUDO_USER:-${USER:-$(id -un)}}"
RUN_GROUP="$(id -gn "$RUN_USER" 2>/dev/null || id -gn)"
SUDO=""
[ "$(id -u)" -eq 0 ] || SUDO="sudo"
run_as_app_user() {
  if [ "$(id -un)" = "$RUN_USER" ]; then "$@"; else sudo -u "$RUN_USER" -- "$@"; fi
}
cd "$DIR"
# Honor an explicit language flag even for early validation errors.
for arg in "$@"; do case "$arg" in --lang=id) LC="id" ;; --lang=en) LC="en" ;; esac; done

for arg in "$@"; do
  if [ "$arg" = "--help" ] || [ "$arg" = "-h" ]; then
    say "Penggunaan: sudo bash install.sh [--lang=id|--lang=en] [--skip-voice] [--skip-ollama-install] [--reinstall-ollama] [--reinstall-all]" "Usage: sudo bash install.sh [--lang=id|--lang=en] [--skip-voice] [--skip-ollama-install] [--reinstall-ollama] [--reinstall-all]"
    say "Pemasangan interaktif untuk Debian/Ubuntu. .env, virtualenv, dan data pengguna yang sudah ada akan dipertahankan." "Interactive setup for Debian/Ubuntu. Existing .env, virtualenv, and user data are preserved."
    exit 0
  fi
done

# Installer requires an interactive terminal because it configures LAN access and
# creates the first administrator account. Fail clearly instead of hanging in CI.
if [ ! -t 0 ]; then
  error "Installer membutuhkan terminal interaktif. Jalankan: sudo bash install.sh" "An interactive terminal is required. Run: sudo bash install.sh"
  exit 2
fi
if [ "$(id -u)" -ne 0 ] && ! command -v sudo >/dev/null 2>&1; then
  error "Jalankan sebagai root atau pasang sudo terlebih dahulu." "Run as root or install sudo first."
  exit 2
fi
# Repair only the SIFO-owned sudoers fragment left by older broken installers.
# Keep a timestamped copy for diagnosis; never touch unrelated sudoers files.
SUDOERS_FILE="/etc/sudoers.d/sifo-system-stop"
if $SUDO test -f "$SUDOERS_FILE"; then
  if ! $SUDO visudo -cf "$SUDOERS_FILE" >/dev/null 2>&1; then
    $SUDO cp -a "$SUDOERS_FILE" "$SUDOERS_FILE.invalid-backup.$(date +%Y%m%d-%H%M%S)"
    $SUDO rm -f "$SUDOERS_FILE"
    warning "Fragmen sudoers SIFO sebelumnya tidak valid dan sudah dicadangkan. Pengganti akan dibuat dan divalidasi." "The previous SIFO sudoers fragment was invalid and has been backed up. A validated replacement will be created."
  fi
fi
if ! command -v apt-get >/dev/null 2>&1; then
  error "Installer ini mendukung Debian dan Ubuntu yang menggunakan APT." "This installer supports Debian and Ubuntu systems using APT."
  exit 2
fi

LC="$SIFO_LANG"
# Apply an explicit language flag before any further installer diagnostics.
for arg in "$@"; do case "$arg" in --lang=id) LC="id" ;; --lang=en) LC="en" ;; esac; done
SKIP_VOICE_DOWNLOAD=0
SKIP_OLLAMA_INSTALL=0
REINSTALL_OLLAMA=0
REINSTALL_OLLAMA_SET=0
REINSTALL_ALL=0
REINSTALL_ALL_SET=0
for arg in "$@"; do
  case "$arg" in
    --lang=id) LC="id" ;;
    --lang=en) LC="en" ;;
    --skip-voice) SKIP_VOICE_DOWNLOAD=1 ;;
    --skip-ollama-install) SKIP_OLLAMA_INSTALL=1 ;;
    --reinstall-ollama) REINSTALL_OLLAMA=1; REINSTALL_OLLAMA_SET=1 ;;
    --reinstall-all) REINSTALL_ALL=1; REINSTALL_ALL_SET=1 ;;
    --keep-existing) REINSTALL_ALL=0; REINSTALL_ALL_SET=1 ;;
    --help|-h)
      printf '%s\n' "Usage: sudo bash install.sh [--lang=id|--lang=en] [--skip-voice] [--skip-ollama-install] [--reinstall-ollama] [--reinstall-all]"
      printf '%s\n' "Choose Bahasa Indonesia or English. All installer messages follow your selection."
      exit 0 ;;
    *) error "Opsi tidak dikenal: %s" "Unknown option: %s" "$arg"; exit 2 ;;
  esac
done
if [ "$LC" != "id" ] && [ "$LC" != "en" ]; then
  printf '%b\n' "$C_CYAN$C_BOLD  SELECT LANGUAGE / PILIH BAHASA$C_RESET"
  printf '  %b1%b  Bahasa Indonesia\n' "$C_GREEN" "$C_RESET"
  printf '  %b2%b  English\n' "$C_BLUE" "$C_RESET"
  prompt "Pilihan [1/2] (default 1): " "Choice [1/2] (default 2): "
  read -r LNUM
  [ -n "$LNUM" ] || LNUM=1
  if [ "$LNUM" = "2" ]; then LC="en"; else LC="id"; fi
fi
if [ "$REINSTALL_ALL_SET" -eq 0 ]; then
  printf '%b\n' "$C_CYAN$C_BOLD  INSTALL MODE / MODE INSTALASI$C_RESET"
  say "  Ya  = instal ulang seluruh komponen aplikasi SIFO dan buat ulang virtualenv/dependensi Python." "  Yes = reinstall all SIFO application components and recreate the Python virtualenv/dependencies."
  say "  Tidak = pertahankan virtualenv yang ada dan perbarui dependensi seperlunya." "  No  = keep the existing virtualenv and update dependencies as needed."
  say "  Data .env, vaults, models, akun/database, serta Ollama yang sudah terpasang tidak disentuh." "  .env, vaults, models, accounts/database, and an existing Ollama installation are left untouched."
  prompt "Install ulang semua komponen aplikasi SIFO? [y/N]: " "Reinstall all SIFO application components? [y/N]: "
  read -r REINSTALL_ANSWER || REINSTALL_ANSWER="n"
  [[ "$REINSTALL_ANSWER" =~ ^[Yy]([Ee][Ss])?$ ]] && REINSTALL_ALL=1 || REINSTALL_ALL=0
fi
if [ "$REINSTALL_ALL" -eq 1 ]; then
  success "Mode instal ulang penuh SIFO dipilih. Data pengguna dan Ollama tetap dipertahankan." "Full SIFO application reinstall selected. User data and Ollama will be preserved."
else
  info "Mode pemeliharaan dipilih. Virtualenv dan data yang ada akan dipertahankan." "Maintenance mode selected. Existing virtualenv and data will be preserved."
fi

# Ollama runtime has its own explicit consent gate, independent of SIFO reinstall.
# "Install latest Vulkan-only" downloads the generic Linux archive directly.
# Never invoke ollama.com/install.sh: it auto-detects AMD and downloads ROCm.
OLLAMA_ACTION="install-vulkan"
if command -v ollama >/dev/null 2>&1; then
  if [ "$REINSTALL_OLLAMA_SET" -eq 0 ] && [ "$SKIP_OLLAMA_INSTALL" -eq 0 ]; then
    prompt "Ollama sudah terpasang. Perbarui ke Ollama terbaru (Vulkan saja, tanpa ROCm/CUDA)? [y/N]: " "Ollama is already installed. Update to the latest Ollama (Vulkan-only, no ROCm/CUDA)? [y/N]: "
    read -r OLLAMA_REINSTALL_ANSWER || OLLAMA_REINSTALL_ANSWER="n"
    [[ "$OLLAMA_REINSTALL_ANSWER" =~ ^[Yy]([Ee][Ss])?$ ]] && REINSTALL_OLLAMA=1 || REINSTALL_OLLAMA=0
  fi
  if [ "$REINSTALL_OLLAMA" -eq 1 ] && [ "$SKIP_OLLAMA_INSTALL" -eq 0 ]; then
    OLLAMA_ACTION="install-vulkan"
    warning "Pembaruan Ollama Vulkan-only dipilih secara eksplisit. Paket ROCm/CUDA tidak akan diunduh." "Latest Vulkan-only Ollama update explicitly selected. ROCm/CUDA packages will not be downloaded."
  else
    OLLAMA_ACTION="keep"
    success "Runtime Ollama yang ada dipertahankan tanpa perubahan atau unduhan." "The existing Ollama runtime is preserved without changes or downloads."
  fi
elif [ "$SKIP_OLLAMA_INSTALL" -eq 1 ]; then
  error "Ollama belum terpasang dan --skip-ollama-install aktif." "Ollama is not installed while --skip-ollama-install is enabled."
  exit 2
else
  if [ "$REINSTALL_OLLAMA_SET" -eq 0 ]; then
    prompt "Ollama belum terpasang. Pasang versi terbaru Vulkan-only (tanpa ROCm/CUDA)? [Y/n]: " "Ollama is not installed. Install the latest Vulkan-only build (no ROCm/CUDA)? [Y/n]: "
    read -r OLLAMA_INSTALL_ANSWER || OLLAMA_INSTALL_ANSWER="y"
    [[ "$OLLAMA_INSTALL_ANSWER" =~ ^[Nn]([Oo])?$ ]] && SKIP_OLLAMA_INSTALL=1
  fi
  if [ "$SKIP_OLLAMA_INSTALL" -eq 1 ]; then OLLAMA_ACTION="skip"; else OLLAMA_ACTION="install-vulkan"; fi
fi

if [ "$LC" = "id" ]; then
  M_DEPS="Memasang dependensi sistem..."; M_DONE="INSTALASI SELESAI!"
  TAGLINE="RUANG KERJA AI LOKAL  •  INSTALASI AMAN"
else
  M_DEPS="Installing system dependencies..."; M_DONE="INSTALLATION COMPLETE!"
  TAGLINE="LOCAL AI WORKSPACE  •  SAFE INSTALLER"
fi
printf '%b\n' "$C_CYAN$C_BOLD   🦉 SIFO SUPER CHAT$C_RESET" "$C_DIM  $TAGLINE$C_RESET"
printf '%b\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
export SIFO_LANG="$LC"
animate_intro

# Smart Detection
echo ""
step "01" "Pemindaian sistem dan deteksi komponen" "System scan and component detection"
# --reinstall-all applies only to SIFO. Ollama has a separate consent gate above.
case "$OLLAMA_ACTION" in
  keep) success "Runtime Ollama yang sudah ada dipakai tanpa perubahan." "Existing Ollama runtime will be reused unchanged." ;;
  install-vulkan) info "Hanya arsip Ollama Linux generik terbaru (Vulkan-capable) yang akan dipasang; ROCm/CUDA tidak diunduh." "Only the latest generic Vulkan-capable Ollama Linux archive will be installed; ROCm/CUDA will not be downloaded." ;;
  skip) info "Pemasangan runtime Ollama dilewati." "Ollama runtime installation skipped." ;;
  *) error "Pilihan runtime Ollama tidak valid." "Invalid Ollama runtime action."; exit 2 ;;
esac

# Execution
echo ""
step "02" "$M_DEPS" "$M_DEPS"
$SUDO apt update && $SUDO apt install -y python3-venv python3-pip git curl mesa-vulkan-drivers vulkan-tools libavcodec-dev libavformat-dev libavutil-dev libswscale-dev libswresample-dev libavfilter-dev libavdevice-dev pkg-config build-essential python3-dev libcap2-bin zstd

echo ""
step "03" "Runtime Ollama" "Ollama runtime"
case "$OLLAMA_ACTION" in
  keep) info "Runtime Ollama yang ada tidak disentuh." "Existing Ollama runtime is untouched." ;;
  install-vulkan)
    ARCH="$(dpkg --print-architecture)"
    if [ "$ARCH" != "amd64" ]; then
      error "Pemasang Vulkan-only ini saat ini menargetkan Debian/Ubuntu amd64; arsitektur terdeteksi: %s." "This Vulkan-only installer currently targets Debian/Ubuntu amd64; detected architecture: %s." "$ARCH"
      exit 1
    fi
    OLLAMA_WAS_RUNNING=0
    if systemctl is-active --quiet ollama 2>/dev/null; then OLLAMA_WAS_RUNNING=1; fi
    $SUDO systemctl stop ollama 2>/dev/null || true
    OLLAMA_TMP="$(mktemp -d)"
    trap 'rm -rf "$OLLAMA_TMP"' EXIT
    info "Mengunduh arsip resmi generik Ollama terbaru. Arsip ROCm/CUDA tidak diminta." "Downloading the official latest generic Ollama archive. No ROCm/CUDA archive is requested."
    if ! curl -fL --retry 3 --retry-delay 2 https://ollama.com/download/ollama-linux-amd64.tar.zst -o "$OLLAMA_TMP/ollama-linux-amd64.tar.zst"; then
      error "Unduhan arsip Ollama Vulkan-capable gagal." "Could not download the Vulkan-capable Ollama archive."
      exit 1
    fi
    if ! tar --zstd -tf "$OLLAMA_TMP/ollama-linux-amd64.tar.zst" >/dev/null; then
      error "Arsip Ollama tidak valid atau zstd tidak dapat membacanya." "The Ollama archive is invalid or cannot be read by zstd."
      exit 1
    fi
    # Install the generic Ollama userspace while extracting ONLY Vulkan and
    # CPU-independent shared assets. Explicitly exclude NVIDIA/CUDA, ROCm/HIP,
    # and MLX payloads even if a future upstream archive starts bundling them.
    # The model store (~/.ollama or OLLAMA_MODELS) is never inside this prefix.
    $SUDO tar --zstd -tf "$OLLAMA_TMP/ollama-linux-amd64.tar.zst" > "$OLLAMA_TMP/archive.list"
    if ! grep -Eq '(^|/)libggml-vulkan\.so([.0-9]*)? >/dev/null 2>&1; then $SUDO groupadd --system ollama; fi
    if ! id ollama >/dev/null 2>&1; then
      $SUDO useradd --system --create-home --home-dir /usr/share/ollama --shell /usr/sbin/nologin --gid ollama ollama
    fi
    $SUDO install -d -o ollama -g ollama -m 0750 /usr/share/ollama
    for GPU_GROUP in render video; do
      if getent group "$GPU_GROUP" >/dev/null 2>&1; then $SUDO usermod -a -G "$GPU_GROUP" ollama; fi
    done
    if ! systemctl cat ollama.service >/dev/null 2>&1; then
      $SUDO tee /etc/systemd/system/ollama.service >/dev/null <<'OLLSVC'
[Unit]
Description=Ollama Service (Vulkan-only managed by SIFO)
After=network-online.target
Wants=network-online.target

[Service]
ExecStart=/usr/bin/ollama serve
User=ollama
Group=ollama
Restart=always
RestartSec=3
Environment="HOME=/usr/share/ollama"
Environment="PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

[Install]
WantedBy=default.target
OLLSVC
    fi
    $SUDO systemctl daemon-reload
    $SUDO systemctl enable ollama
    success "Arsip Ollama generik terbaru terpasang. Tidak ada paket ROCm/CUDA yang diunduh; model tetap di lokasi semula." "Latest generic Ollama archive installed. No ROCm/CUDA package was downloaded; models remain in their existing location."
    ;;
  skip)
    error "Ollama tidak tersedia. Pilih pemasangan runtime pada setup untuk melanjutkan." "Ollama is unavailable. Select runtime installation in setup to continue."
    exit 1
    ;;
esac

echo ""
step "04" "Deteksi akselerasi perangkat keras" "Hardware acceleration detection"
BACKEND_INFO="$(python3 "$DIR/sifo-vulkan-detect.py" --format shell)"
printf '%s\n' "$BACKEND_INFO"
if ! printf '%s\n' "$BACKEND_INFO" | grep -qx 'SIFO_BACKEND=vulkan'; then
  error "GPU Vulkan fisik tidak terdeteksi. Mode CPU dilarang; installer dihentikan tanpa fallback." "No physical Vulkan GPU was detected. CPU mode is forbidden; the installer stops without fallback."
  exit 1
fi
success "Hardware Vulkan terdeteksi. SIFO hanya akan mengizinkan backend Vulkan." "Hardware Vulkan detected. SIFO will allow only the Vulkan backend."
info "Konfigurasi lama dipertahankan; drop-in prioritas terakhir memaksa OLLAMA_VULKAN=1." "Existing configuration is preserved; the final-priority drop-in enforces OLLAMA_VULKAN=1."
OLLAMA_BIN="$(readlink -f "$(command -v ollama 2>/dev/null || true)" 2>/dev/null || true)"
if [ -z "$OLLAMA_BIN" ]; then
  error "Binary Ollama tidak ditemukan. Instalasi lama tidak akan ditimpa." "Ollama binary was not found. An existing installation will not be overwritten."
  exit 1
fi
VULKAN_RUNNER="$(find /usr/lib/ollama /usr/local/lib/ollama /usr/lib64/ollama /usr/local/lib64/ollama \( -type f -o -type l \) -name 'libggml-vulkan.so*' -print -quit 2>/dev/null || true)"
if [ -z "$VULKAN_RUNNER" ]; then
  error "Runner libggml-vulkan.so tidak ditemukan. Ollama tidak boleh berjalan dengan CPU fallback." "The libggml-vulkan.so runner is missing. Ollama is not allowed to fall back to CPU."
  exit 1
fi
CPU_RUNNER="$(find /usr/lib/ollama /usr/local/lib/ollama /usr/lib64/ollama /usr/local/lib64/ollama \( -type f -o -type l \) -name 'libggml-cpu*.so*' -print -quit 2>/dev/null || true)"
if [ -n "$CPU_RUNNER" ]; then
  error "Runner CPU masih ditemukan: %s. Mode Vulkan-only ditolak." "A CPU runner is still present: %s. Vulkan-only mode is rejected." "$CPU_RUNNER"
  exit 1
fi
if command -v setcap >/dev/null 2>&1; then
  $SUDO setcap cap_perfmon+ep "$OLLAMA_BIN" || warning "Capability pembacaan VRAM tidak dapat diterapkan; status GPU mungkin memakai estimasi." "Could not set VRAM accounting capability; GPU scheduling may use estimates."
fi
# Apply only SIFO's backend selection in a dedicated drop-in. Preserve other
# Ollama overrides and back them up before replacing this SIFO-owned file.
if command -v systemctl >/dev/null 2>&1 && systemctl list-unit-files ollama.service >/dev/null 2>&1; then
  OLLAMA_DROPIN_DIR="/etc/systemd/system/ollama.service.d"
  OLLAMA_BACKEND_DROPIN="$OLLAMA_DROPIN_DIR/zzzzzz-sifo-vulkan.conf"
  OLLAMA_LEGACY_DROPIN="$OLLAMA_DROPIN_DIR/90-sifo-backend.conf"
  OLLAMA_PREVIOUS_DROPIN="$OLLAMA_DROPIN_DIR/zz-sifo-vulkan.conf"
  $SUDO install -d -m 0755 "$OLLAMA_DROPIN_DIR"
  # Final-order Vulkan guard wins over older override.conf/vendor settings.
  if $SUDO test -f "$OLLAMA_BACKEND_DROPIN" && ! $SUDO grep -q '^# Managed by SIFO:' "$OLLAMA_BACKEND_DROPIN"; then
    $SUDO cp -a "$OLLAMA_BACKEND_DROPIN" "$OLLAMA_BACKEND_DROPIN.backup.$(date +%Y%m%d-%H%M%S)"
  fi
  # Migrate the previous SIFO-owned drop-in: preserve it as a backup, but
  # remove its stale non-Vulkan settings so they cannot affect the service.
  for OLD_OLLAMA_DROPIN in "$OLLAMA_LEGACY_DROPIN" "$OLLAMA_PREVIOUS_DROPIN"; do
    if $SUDO test -f "$OLD_OLLAMA_DROPIN" && $SUDO grep -q '^# Managed by SIFO:' "$OLD_OLLAMA_DROPIN"; then
      $SUDO cp -a "$OLD_OLLAMA_DROPIN" "$OLD_OLLAMA_DROPIN.backup.$(date +%Y%m%d-%H%M%S)"
      $SUDO rm -f "$OLD_OLLAMA_DROPIN"
    fi
  done
  # Use the complete, explicit SIFO Vulkan service profile.
  # SupplementaryGroups grants access to DRM devices without mutating the account.
  GPU_GROUPS=""
  for GPU_GROUP in render video; do
    if getent group "$GPU_GROUP" >/dev/null 2>&1; then
      GPU_GROUPS="${GPU_GROUPS:+$GPU_GROUPS }$GPU_GROUP"
    fi
  done
  GPU_GROUP_DIRECTIVE=""
  if [ -n "$GPU_GROUPS" ]; then
    GPU_GROUP_DIRECTIVE="SupplementaryGroups=$GPU_GROUPS"
  fi
  printf '%s\n' \
    '# Managed by SIFO: strict Vulkan Ollama service configuration' \
    '[Service]' \
    "$GPU_GROUP_DIRECTIVE" \
    'Environment="OLLAMA_HOST=0.0.0.0:11434"' \
    'Environment="OLLAMA_ORIGINS=*"' \
    'Environment="OLLAMA_VULKAN=1"' \
    'UnsetEnvironment=OLLAMA_LLM_LIBRARY CUDA_VISIBLE_DEVICES ROCR_VISIBLE_DEVICES HIP_VISIBLE_DEVICES' \
    'Environment="OLLAMA_IGPU_ENABLE=1"' \
    'Environment="GGML_VK_VISIBLE_DEVICES="' \
    'Environment="CUDA_VISIBLE_DEVICES="' \
    'Environment="ROCR_VISIBLE_DEVICES=-1"' \
    'Environment="HIP_VISIBLE_DEVICES=-1"' \
    'Environment="OLLAMA_FLASH_ATTENTION=1"' \
    'Environment="OLLAMA_KV_CACHE_TYPE=q4_0"' \
    'Environment="OLLAMA_CONTEXT_LENGTH=262144"' \
    'Environment="OLLAMA_MAX_LOADED_MODELS=1"' \
    'Environment="OLLAMA_NUM_PARALLEL=1"' \
    'Environment="OLLAMA_GPU_OVERHEAD=0"' \
    'Environment="OLLAMA_KEEP_ALIVE=-1"' \
    'Environment="OLLAMA_LOAD_TIMEOUT=5m"' \
    'MemoryHigh=3300M' \
    'MemoryMax=6500M' \
    'MemorySwapMax=6144M' \
    'OOMScoreAdjust=500' \
    | $SUDO tee "$OLLAMA_BACKEND_DROPIN" >/dev/null
  $SUDO chmod 0644 "$OLLAMA_BACKEND_DROPIN"
  $SUDO systemctl daemon-reload
  $SUDO systemctl restart ollama
  success "Pengaturan backend Ollama SIFO diterapkan. Override systemd lainnya tetap dipertahankan." "SIFO Ollama backend settings applied. Other systemd overrides were preserved."
else
  error "Layanan systemd Ollama tidak ditemukan. Mode Vulkan ketat tidak dapat diterapkan." "The Ollama systemd service was not detected. Strict Vulkan mode cannot be applied."
  exit 1
fi

# Keep private runtime configuration outside Git. Never overwrite an existing .env.
if [ ! -f .env ]; then
  cp .env.example .env
  chmod 600 .env
else
  cp -a .env ".env.backup.$(date +%Y%m%d-%H%M%S)"
  success "Cadangan bertanggal dari berkas .env yang sudah ada telah dibuat." "A timestamped backup of the existing .env file was created."
fi
if [ "$(id -un)" != "$RUN_USER" ]; then chown "$RUN_USER:$RUN_GROUP" .env; fi
chmod 600 .env

# DHCP-safe LAN mode: listen on all interfaces and let Django's
# LanHostValidationMiddleware accept only localhost/private LAN hosts.
echo ""
info "Akses LAN akan tersedia pada semua antarmuka jaringan melalui port 7779." "LAN access will listen on all network interfaces on port 7779."
info "IP server statis tidak diperlukan. Perangkat lain dapat memakai alamat LAN server yang sedang aktif." "No static server IP is required. Other devices can connect using the server's current LAN address."
SIFO_LANG="$LC" python3 - <<'PYLAN'
import os
import secrets
from pathlib import Path

env_path = Path(".env")
lines = env_path.read_text(encoding="utf-8").splitlines()
managed = {
    "DJANGO_ALLOWED_HOSTS", "DJANGO_CSRF_TRUSTED_ORIGINS",
    "DJANGO_DEBUG", "DJANGO_SECRET_KEY", "SIFO_FORCE_OLLAMA_VULKAN",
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
    "SIFO_FORCE_OLLAMA_VULKAN=1",
])
env_path.write_text("\n".join(kept) + "\n", encoding="utf-8")
print("Mode LAN aman untuk DHCP telah dikonfigurasi; tidak memerlukan IP/hostname tetap." if os.environ.get("SIFO_LANG") == "id" else "DHCP-safe LAN mode configured; no fixed IP/hostname required.")
PYLAN
chmod 600 .env

WEB_BIND_HOST="0.0.0.0"

prompt "Subnet LAN untuk membatasi firewall (contoh 192.168.1.0/24; kosongkan untuk melewati): " "Optional LAN subnet for firewall access (for example 192.168.1.0/24; leave blank to skip): "
read -r LAN_CIDR
if [ -n "$LAN_CIDR" ]; then
  SIFO_LAN_CIDR="$LAN_CIDR" python3 - <<'PYCIDR'
import ipaddress, os
ipaddress.ip_network(os.environ["SIFO_LAN_CIDR"], strict=False)
PYCIDR
  if command -v ufw >/dev/null 2>&1 && $SUDO ufw status | grep -q "Status: active"; then
    $SUDO ufw allow from "$LAN_CIDR" to any port 7779 proto tcp
    success "Firewall UFW: port 7779 hanya diizinkan dari %s." "UFW firewall: port 7779 is allowed only from %s." "$LAN_CIDR"
  else
    warning "UFW tidak aktif. Jika diperlukan, terapkan aturan ini secara manual: ufw allow from %s to any port 7779 proto tcp" "UFW is not active. If needed, apply this rule manually: ufw allow from %s to any port 7779 proto tcp" "$LAN_CIDR"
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
step "05" "Lingkungan Python dan dependensi aplikasi" "Python environment and application dependencies"
if [ "$REINSTALL_ALL" -eq 1 ]; then
  if [ -d "venv" ]; then
    VENV_BACKUP="venv.backup.$(date +%Y%m%d-%H%M%S)"
    mv -- venv "$VENV_BACKUP"
    success "Virtualenv lama dicadangkan ke %s." "Previous virtualenv backed up to %s." "$VENV_BACKUP"
  fi
  python3 -m venv venv
else
  if [ ! -x "venv/bin/python3" ]; then
    python3 -m venv venv
  else
    info "Virtualenv yang sudah ada dipertahankan; dependensinya akan diperbarui." "Existing virtual environment found. It will be preserved and its dependencies updated."
    python3 -m venv --upgrade venv
  fi
fi
source venv/bin/activate
pip install --upgrade pip
if [ "$REINSTALL_ALL" -eq 1 ]; then
  pip install --force-reinstall --no-cache-dir -r requirements.txt
else
  pip install -r requirements.txt
fi

# Optional offline voice assets; Whisper small is a large download.
DL_VOICE="n"
if [ "$SKIP_VOICE_DOWNLOAD" = "0" ]; then
  prompt "Unduh model suara Piper Indonesia/Inggris dan Whisper Small (sekitar 500 MB)? [y/N]: " "Download Piper Indonesian/English voice models plus Whisper Small (approximately 500 MB)? [y/N]: "
read -r DL_VOICE || DL_VOICE="n"
fi
if [[ "$DL_VOICE" =~ ^[Yy]$ ]]; then
  run_as_app_user "$DIR/venv/bin/python3" - <<'PYVOICE' || warning "Unduhan model suara gagal. Aset TTS/STT dapat dipasang nanti." "Voice model download failed. TTS/STT assets can be installed later."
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
step "06" "Menyiapkan layanan sistem dan konfigurasi awal" "Preparing system services and first-run setup"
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
  error "visudo tidak tersedia; aturan sudoers tidak dapat divalidasi dengan aman." "visudo is unavailable; the sudoers rule cannot be validated safely."
  exit 1
fi
SUDOERS_TMP="$(mktemp)"
trap 'rm -f "$SUDOERS_TMP"' EXIT
printf '%s ALL=(root) NOPASSWD: /usr/local/sbin/sifo-system-stop\n' "$RUN_USER" > "$SUDOERS_TMP"
chmod 0440 "$SUDOERS_TMP"
# Validate the candidate before replacing any working sudoers configuration.
if ! $SUDO visudo -cf "$SUDOERS_TMP" >/dev/null; then
  error "Aturan sudoers SIFO yang diajukan tidak valid. Konfigurasi sebelumnya tetap dipertahankan." "The proposed SIFO sudoers rule is invalid. The existing configuration has been preserved."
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
# A direct stop/restart of the SIFO web unit propagates to every AI runtime.
PropagatesStopTo=sifo-litellm.service litellm.service ollama.service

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
run_as_app_user ollama pull nomic-embed-text || { warning "Gagal mengunduh nomic-embed-text. Memori vektor belum siap." "Could not download nomic-embed-text. Semantic vector memory is not ready yet."; }
# Pull the currently selected local model if configured; failure does not block web startup.
ACTIVE_PROVIDER="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("provider", "ollama"))' 2>/dev/null || echo ollama)"
SELECTED_MODEL="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("model", ""))' 2>/dev/null || true)"
if [ "$ACTIVE_PROVIDER" = "ollama" ] && [ -n "$SELECTED_MODEL" ]; then
  info "Provider aktif Ollama. Memeriksa model lokal: %s" "Ollama is the active provider. Checking local model: %s" "$SELECTED_MODEL"
  if ! run_as_app_user ollama show "$SELECTED_MODEL" >/dev/null 2>&1; then
    run_as_app_user ollama pull "$SELECTED_MODEL" || warning "Model Ollama '%s' gagal diunduh. Periksa nama/tag model dan koneksi registry." "Ollama model '%s' could not be downloaded. Check the model name/tag and registry connection." "$SELECTED_MODEL"
  else
    success "Model yang dipilih sudah tersedia secara lokal." "The selected model is already available locally."
  fi
elif [ "$ACTIVE_PROVIDER" = "litellm" ]; then
  info "LiteLLM aktif. Alias '%s' tidak diunduh langsung melalui Ollama." "LiteLLM is active. The '%s' alias is not pulled directly by Ollama." "$SELECTED_MODEL"
else
  info "Provider '%s' aktif. Langkah unduh model Ollama dilewati." "Provider '%s' is active. The Ollama model download step is skipped." "$ACTIVE_PROVIDER"
fi

# Initialize Django and SIFO's raw SQLite/Git storage as the service account.
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" migrate --noinput
HAS_STAFF="$(run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from django.contrib.auth import get_user_model; print('yes' if get_user_model().objects.filter(is_staff=True).exists() else 'no')" | tail -n 1)"
if [ "$HAS_STAFF" != "yes" ]; then
  info "Buat akun administrator SIFO. Akun ini dapat mengelola akun pengguna LAN lainnya." "Create the SIFO administrator account. This account can manage additional LAN users."
  run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" createsuperuser
fi
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from brain_app.skills import buat_skill_contoh; print(('Contoh skill: ' if '$LC' == 'id' else 'Sample skill: ') + str(buat_skill_contoh()))"
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_orchestrator check
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_orchestrator sync

$SUDO systemctl restart sifo-litellm
$SUDO systemctl restart sifo-super-chat
sleep 3
HTTP_STATUS="$(curl -sS -o /dev/null -w '%{http_code}' http://127.0.0.1:7779/ || true)"
if [ "$HTTP_STATUS" != "200" ] && [ "$HTTP_STATUS" != "302" ]; then
  error "Web UI belum merespons. Periksa log dengan: %s" "The web interface is not responding. Inspect logs with: %s" "$SUDO journalctl -u sifo-super-chat -n 100 --no-pager"
else
  success "SIFO Web UI merespons (HTTP %s)." "SIFO Web UI is responding (HTTP %s)." "$HTTP_STATUS"
info "Akses LAN: http://<IP-SERVER-LAN>:7779 (wajib login)." "LAN access: http://<SERVER-LAN-IP>:7779 (authentication required)."
info "Buat akun pengguna tambahan melalui /admin/ setelah login sebagai administrator." "Create additional user accounts at /admin/ after signing in as administrator."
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

printf '%b\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
success "$M_DONE" "$M_DONE"
info "Akses lokal: http://127.0.0.1:7779" "Local access: http://127.0.0.1:7779"
info "Akses LAN: http://<IP-SERVER-LAN>:7779" "LAN access: http://<SERVER-LAN-IP>:7779"
info "Kelola pengguna: http://<IP-SERVER-LAN>:7779/admin/" "Manage users: http://<SERVER-LAN-IP>:7779/admin/"
info "Untuk menghentikan SIFO dengan aman: %s" "To stop SIFO safely: %s" "$SUDO systemctl stop sifo-super-chat"
printf '%b\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
 "$OLLAMA_TMP/archive.list"; then
      error "Arsip terbaru tidak memuat runner Vulkan. Instalasi dibatalkan tanpa fallback." "The latest archive does not contain the Vulkan runner. Installation aborted without fallback."
      exit 1
    fi
    $SUDO tar --zstd -xf "$OLLAMA_TMP/ollama-linux-amd64.tar.zst" -C /usr \
      --exclude='lib/ollama/cuda*' \
      --exclude='lib/ollama/rocm*' \
      --exclude='lib/ollama/mlx*' \
      --exclude='lib/ollama/libggml-cuda*' \
      --exclude='lib/ollama/libggml-hip*' \
      --exclude='lib/ollama/libggml-rocm*' \
      --exclude='lib/ollama/libggml-mlx*' \
      --exclude='lib/ollama/cpu*' \\
      --exclude='lib/ollama/libggml-cpu*' \
      --exclude='lib/ollama/libcublas*' \
      --exclude='lib/ollama/libcudart*' \
      --exclude='lib/ollama/libnvrtc*' \
      --exclude='lib/ollama/libnvJitLink*' \
      --exclude='lib/ollama/libnvidia*' \
      --exclude='lib/ollama/libamdhip64*' \
      --exclude='lib/ollama/libhsa-runtime64*' \
      --exclude='lib/ollama/libroc*' \
      --exclude='lib/ollama/libhip*'
    rm -rf "$OLLAMA_TMP"
    trap - EXIT
    # Purge legacy accelerator payloads from the Ollama runtime prefix only.
    # Never remove model data, configuration, or the Vulkan runner.
    for BACKEND_DIR in /usr/lib/ollama /usr/local/lib/ollama /usr/lib64/ollama /usr/local/lib64/ollama; do
      if [ -d "$BACKEND_DIR" ]; then
        while IFS= read -r -d '' BACKEND_FILE; do
          case "$(basename "$BACKEND_FILE")" in
            cuda*|rocm*|mlx*|cpu*|libggml-cuda*|libggml-hip*|libggml-rocm*|libggml-mlx*|libggml-cpu*|libcublas*|libcudart*|libnvrtc*|libnvJitLink*|libnvidia*|libamdhip64*|libhsa-runtime64*|libroc*|libhip*)
              $SUDO rm -rf -- "$BACKEND_FILE" ;;
          esac
        done < <(find "$BACKEND_DIR" -mindepth 1 -print0)
      fi
    done
    # Ensure the service account can access DRM and Vulkan.
    if ! getent group ollama >/dev/null 2>&1; then $SUDO groupadd --system ollama; fi
    if ! id ollama >/dev/null 2>&1; then
      $SUDO useradd --system --create-home --home-dir /usr/share/ollama --shell /usr/sbin/nologin --gid ollama ollama
    fi
    $SUDO install -d -o ollama -g ollama -m 0750 /usr/share/ollama
    for GPU_GROUP in render video; do
      if getent group "$GPU_GROUP" >/dev/null 2>&1; then $SUDO usermod -a -G "$GPU_GROUP" ollama; fi
    done
    if ! systemctl cat ollama.service >/dev/null 2>&1; then
      $SUDO tee /etc/systemd/system/ollama.service >/dev/null <<'OLLSVC'
[Unit]
Description=Ollama Service (Vulkan-only managed by SIFO)
After=network-online.target
Wants=network-online.target

[Service]
ExecStart=/usr/bin/ollama serve
User=ollama
Group=ollama
Restart=always
RestartSec=3
Environment="HOME=/usr/share/ollama"
Environment="PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

[Install]
WantedBy=default.target
OLLSVC
    fi
    $SUDO systemctl daemon-reload
    $SUDO systemctl enable ollama
    success "Arsip Ollama generik terbaru terpasang. Tidak ada paket ROCm/CUDA yang diunduh; model tetap di lokasi semula." "Latest generic Ollama archive installed. No ROCm/CUDA package was downloaded; models remain in their existing location."
    ;;
  skip)
    error "Ollama tidak tersedia. Pilih pemasangan runtime pada setup untuk melanjutkan." "Ollama is unavailable. Select runtime installation in setup to continue."
    exit 1
    ;;
esac

echo ""
step "04" "Deteksi akselerasi perangkat keras" "Hardware acceleration detection"
BACKEND_INFO="$(python3 "$DIR/sifo-vulkan-detect.py" --format shell)"
printf '%s\n' "$BACKEND_INFO"
if ! printf '%s\n' "$BACKEND_INFO" | grep -qx 'SIFO_BACKEND=vulkan'; then
  error "GPU Vulkan fisik tidak terdeteksi. Mode CPU dilarang; installer dihentikan tanpa fallback." "No physical Vulkan GPU was detected. CPU mode is forbidden; the installer stops without fallback."
  exit 1
fi
success "Hardware Vulkan terdeteksi. SIFO hanya akan mengizinkan backend Vulkan." "Hardware Vulkan detected. SIFO will allow only the Vulkan backend."
info "Konfigurasi lama dipertahankan; drop-in prioritas terakhir memaksa OLLAMA_VULKAN=1." "Existing configuration is preserved; the final-priority drop-in enforces OLLAMA_VULKAN=1."
OLLAMA_BIN="$(readlink -f "$(command -v ollama 2>/dev/null || true)" 2>/dev/null || true)"
if [ -z "$OLLAMA_BIN" ]; then
  error "Binary Ollama tidak ditemukan. Instalasi lama tidak akan ditimpa." "Ollama binary was not found. An existing installation will not be overwritten."
  exit 1
fi
VULKAN_RUNNER="$(find /usr/lib/ollama /usr/local/lib/ollama /usr/lib64/ollama /usr/local/lib64/ollama \( -type f -o -type l \) -name 'libggml-vulkan.so*' -print -quit 2>/dev/null || true)"
if [ -z "$VULKAN_RUNNER" ]; then
  error "Runner libggml-vulkan.so tidak ditemukan. Ollama tidak boleh berjalan dengan CPU fallback." "The libggml-vulkan.so runner is missing. Ollama is not allowed to fall back to CPU."
  exit 1
fi
if command -v setcap >/dev/null 2>&1; then
  $SUDO setcap cap_perfmon+ep "$OLLAMA_BIN" || warning "Capability pembacaan VRAM tidak dapat diterapkan; status GPU mungkin memakai estimasi." "Could not set VRAM accounting capability; GPU scheduling may use estimates."
fi
# Apply only SIFO's backend selection in a dedicated drop-in. Preserve other
# Ollama overrides and back them up before replacing this SIFO-owned file.
if command -v systemctl >/dev/null 2>&1 && systemctl list-unit-files ollama.service >/dev/null 2>&1; then
  OLLAMA_DROPIN_DIR="/etc/systemd/system/ollama.service.d"
  OLLAMA_BACKEND_DROPIN="$OLLAMA_DROPIN_DIR/zzzzzz-sifo-vulkan.conf"
  OLLAMA_LEGACY_DROPIN="$OLLAMA_DROPIN_DIR/90-sifo-backend.conf"
  OLLAMA_PREVIOUS_DROPIN="$OLLAMA_DROPIN_DIR/zz-sifo-vulkan.conf"
  $SUDO install -d -m 0755 "$OLLAMA_DROPIN_DIR"
  # Final-order Vulkan guard wins over older override.conf/vendor settings.
  if $SUDO test -f "$OLLAMA_BACKEND_DROPIN" && ! $SUDO grep -q '^# Managed by SIFO:' "$OLLAMA_BACKEND_DROPIN"; then
    $SUDO cp -a "$OLLAMA_BACKEND_DROPIN" "$OLLAMA_BACKEND_DROPIN.backup.$(date +%Y%m%d-%H%M%S)"
  fi
  # Migrate the previous SIFO-owned drop-in: preserve it as a backup, but
  # remove its stale non-Vulkan settings so they cannot affect the service.
  for OLD_OLLAMA_DROPIN in "$OLLAMA_LEGACY_DROPIN" "$OLLAMA_PREVIOUS_DROPIN"; do
    if $SUDO test -f "$OLD_OLLAMA_DROPIN" && $SUDO grep -q '^# Managed by SIFO:' "$OLD_OLLAMA_DROPIN"; then
      $SUDO cp -a "$OLD_OLLAMA_DROPIN" "$OLD_OLLAMA_DROPIN.backup.$(date +%Y%m%d-%H%M%S)"
      $SUDO rm -f "$OLD_OLLAMA_DROPIN"
    fi
  done
  # Use the complete, explicit SIFO Vulkan service profile.
  # SupplementaryGroups grants access to DRM devices without mutating the account.
  GPU_GROUPS=""
  for GPU_GROUP in render video; do
    if getent group "$GPU_GROUP" >/dev/null 2>&1; then
      GPU_GROUPS="${GPU_GROUPS:+$GPU_GROUPS }$GPU_GROUP"
    fi
  done
  GPU_GROUP_DIRECTIVE=""
  if [ -n "$GPU_GROUPS" ]; then
    GPU_GROUP_DIRECTIVE="SupplementaryGroups=$GPU_GROUPS"
  fi
  printf '%s\n' \
    '# Managed by SIFO: strict Vulkan Ollama service configuration' \
    '[Service]' \
    "$GPU_GROUP_DIRECTIVE" \
    'Environment="OLLAMA_HOST=0.0.0.0:11434"' \
    'Environment="OLLAMA_ORIGINS=*"' \
    'Environment="OLLAMA_VULKAN=1"' \
    'UnsetEnvironment=OLLAMA_LLM_LIBRARY' \
    'Environment="OLLAMA_IGPU_ENABLE=1"' \
    'Environment="GGML_VK_VISIBLE_DEVICES="' \
    'Environment="OLLAMA_FLASH_ATTENTION=1"' \
    'Environment="OLLAMA_KV_CACHE_TYPE=q4_0"' \
    'Environment="OLLAMA_CONTEXT_LENGTH=262144"' \
    'Environment="OLLAMA_MAX_LOADED_MODELS=1"' \
    'Environment="OLLAMA_NUM_PARALLEL=1"' \
    'Environment="OLLAMA_GPU_OVERHEAD=0"' \
    'Environment="OLLAMA_KEEP_ALIVE=-1"' \
    'Environment="OLLAMA_LOAD_TIMEOUT=5m"' \
    'MemoryHigh=3300M' \
    'MemoryMax=6500M' \
    'MemorySwapMax=6144M' \
    'OOMScoreAdjust=500' \
    | $SUDO tee "$OLLAMA_BACKEND_DROPIN" >/dev/null
  $SUDO chmod 0644 "$OLLAMA_BACKEND_DROPIN"
  $SUDO systemctl daemon-reload
  $SUDO systemctl restart ollama
  success "Pengaturan backend Ollama SIFO diterapkan. Override systemd lainnya tetap dipertahankan." "SIFO Ollama backend settings applied. Other systemd overrides were preserved."
else
  error "Layanan systemd Ollama tidak ditemukan. Mode Vulkan ketat tidak dapat diterapkan." "The Ollama systemd service was not detected. Strict Vulkan mode cannot be applied."
  exit 1
fi

# Keep private runtime configuration outside Git. Never overwrite an existing .env.
if [ ! -f .env ]; then
  cp .env.example .env
  chmod 600 .env
else
  cp -a .env ".env.backup.$(date +%Y%m%d-%H%M%S)"
  success "Cadangan bertanggal dari berkas .env yang sudah ada telah dibuat." "A timestamped backup of the existing .env file was created."
fi
if [ "$(id -un)" != "$RUN_USER" ]; then chown "$RUN_USER:$RUN_GROUP" .env; fi
chmod 600 .env

# DHCP-safe LAN mode: listen on all interfaces and let Django's
# LanHostValidationMiddleware accept only localhost/private LAN hosts.
echo ""
info "Akses LAN akan tersedia pada semua antarmuka jaringan melalui port 7779." "LAN access will listen on all network interfaces on port 7779."
info "IP server statis tidak diperlukan. Perangkat lain dapat memakai alamat LAN server yang sedang aktif." "No static server IP is required. Other devices can connect using the server's current LAN address."
SIFO_LANG="$LC" python3 - <<'PYLAN'
import os
import secrets
from pathlib import Path

env_path = Path(".env")
lines = env_path.read_text(encoding="utf-8").splitlines()
managed = {
    "DJANGO_ALLOWED_HOSTS", "DJANGO_CSRF_TRUSTED_ORIGINS",
    "DJANGO_DEBUG", "DJANGO_SECRET_KEY", "SIFO_FORCE_OLLAMA_VULKAN",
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
    "SIFO_FORCE_OLLAMA_VULKAN=1",
])
env_path.write_text("\n".join(kept) + "\n", encoding="utf-8")
print("Mode LAN aman untuk DHCP telah dikonfigurasi; tidak memerlukan IP/hostname tetap." if os.environ.get("SIFO_LANG") == "id" else "DHCP-safe LAN mode configured; no fixed IP/hostname required.")
PYLAN
chmod 600 .env

WEB_BIND_HOST="0.0.0.0"

prompt "Subnet LAN untuk membatasi firewall (contoh 192.168.1.0/24; kosongkan untuk melewati): " "Optional LAN subnet for firewall access (for example 192.168.1.0/24; leave blank to skip): "
read -r LAN_CIDR
if [ -n "$LAN_CIDR" ]; then
  SIFO_LAN_CIDR="$LAN_CIDR" python3 - <<'PYCIDR'
import ipaddress, os
ipaddress.ip_network(os.environ["SIFO_LAN_CIDR"], strict=False)
PYCIDR
  if command -v ufw >/dev/null 2>&1 && $SUDO ufw status | grep -q "Status: active"; then
    $SUDO ufw allow from "$LAN_CIDR" to any port 7779 proto tcp
    success "Firewall UFW: port 7779 hanya diizinkan dari %s." "UFW firewall: port 7779 is allowed only from %s." "$LAN_CIDR"
  else
    warning "UFW tidak aktif. Jika diperlukan, terapkan aturan ini secara manual: ufw allow from %s to any port 7779 proto tcp" "UFW is not active. If needed, apply this rule manually: ufw allow from %s to any port 7779 proto tcp" "$LAN_CIDR"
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
step "05" "Lingkungan Python dan dependensi aplikasi" "Python environment and application dependencies"
if [ "$REINSTALL_ALL" -eq 1 ]; then
  if [ -d "venv" ]; then
    VENV_BACKUP="venv.backup.$(date +%Y%m%d-%H%M%S)"
    mv -- venv "$VENV_BACKUP"
    success "Virtualenv lama dicadangkan ke %s." "Previous virtualenv backed up to %s." "$VENV_BACKUP"
  fi
  python3 -m venv venv
else
  if [ ! -x "venv/bin/python3" ]; then
    python3 -m venv venv
  else
    info "Virtualenv yang sudah ada dipertahankan; dependensinya akan diperbarui." "Existing virtual environment found. It will be preserved and its dependencies updated."
    python3 -m venv --upgrade venv
  fi
fi
source venv/bin/activate
pip install --upgrade pip
if [ "$REINSTALL_ALL" -eq 1 ]; then
  pip install --force-reinstall --no-cache-dir -r requirements.txt
else
  pip install -r requirements.txt
fi

# Optional offline voice assets; Whisper small is a large download.
DL_VOICE="n"
if [ "$SKIP_VOICE_DOWNLOAD" = "0" ]; then
  prompt "Unduh model suara Piper Indonesia/Inggris dan Whisper Small (sekitar 500 MB)? [y/N]: " "Download Piper Indonesian/English voice models plus Whisper Small (approximately 500 MB)? [y/N]: "
read -r DL_VOICE || DL_VOICE="n"
fi
if [[ "$DL_VOICE" =~ ^[Yy]$ ]]; then
  run_as_app_user "$DIR/venv/bin/python3" - <<'PYVOICE' || warning "Unduhan model suara gagal. Aset TTS/STT dapat dipasang nanti." "Voice model download failed. TTS/STT assets can be installed later."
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
step "06" "Menyiapkan layanan sistem dan konfigurasi awal" "Preparing system services and first-run setup"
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
  error "visudo tidak tersedia; aturan sudoers tidak dapat divalidasi dengan aman." "visudo is unavailable; the sudoers rule cannot be validated safely."
  exit 1
fi
SUDOERS_TMP="$(mktemp)"
trap 'rm -f "$SUDOERS_TMP"' EXIT
printf '%s ALL=(root) NOPASSWD: /usr/local/sbin/sifo-system-stop\n' "$RUN_USER" > "$SUDOERS_TMP"
chmod 0440 "$SUDOERS_TMP"
# Validate the candidate before replacing any working sudoers configuration.
if ! $SUDO visudo -cf "$SUDOERS_TMP" >/dev/null; then
  error "Aturan sudoers SIFO yang diajukan tidak valid. Konfigurasi sebelumnya tetap dipertahankan." "The proposed SIFO sudoers rule is invalid. The existing configuration has been preserved."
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
# A direct stop/restart of the SIFO web unit propagates to every AI runtime.
PropagatesStopTo=sifo-litellm.service litellm.service ollama.service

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
run_as_app_user ollama pull nomic-embed-text || { warning "Gagal mengunduh nomic-embed-text. Memori vektor belum siap." "Could not download nomic-embed-text. Semantic vector memory is not ready yet."; }
# Pull the currently selected local model if configured; failure does not block web startup.
ACTIVE_PROVIDER="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("provider", "ollama"))' 2>/dev/null || echo ollama)"
SELECTED_MODEL="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("model", ""))' 2>/dev/null || true)"
if [ "$ACTIVE_PROVIDER" = "ollama" ] && [ -n "$SELECTED_MODEL" ]; then
  info "Provider aktif Ollama. Memeriksa model lokal: %s" "Ollama is the active provider. Checking local model: %s" "$SELECTED_MODEL"
  if ! run_as_app_user ollama show "$SELECTED_MODEL" >/dev/null 2>&1; then
    run_as_app_user ollama pull "$SELECTED_MODEL" || warning "Model Ollama '%s' gagal diunduh. Periksa nama/tag model dan koneksi registry." "Ollama model '%s' could not be downloaded. Check the model name/tag and registry connection." "$SELECTED_MODEL"
  else
    success "Model yang dipilih sudah tersedia secara lokal." "The selected model is already available locally."
  fi
elif [ "$ACTIVE_PROVIDER" = "litellm" ]; then
  info "LiteLLM aktif. Alias '%s' tidak diunduh langsung melalui Ollama." "LiteLLM is active. The '%s' alias is not pulled directly by Ollama." "$SELECTED_MODEL"
else
  info "Provider '%s' aktif. Langkah unduh model Ollama dilewati." "Provider '%s' is active. The Ollama model download step is skipped." "$ACTIVE_PROVIDER"
fi

# Initialize Django and SIFO's raw SQLite/Git storage as the service account.
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" migrate --noinput
HAS_STAFF="$(run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from django.contrib.auth import get_user_model; print('yes' if get_user_model().objects.filter(is_staff=True).exists() else 'no')" | tail -n 1)"
if [ "$HAS_STAFF" != "yes" ]; then
  info "Buat akun administrator SIFO. Akun ini dapat mengelola akun pengguna LAN lainnya." "Create the SIFO administrator account. This account can manage additional LAN users."
  run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" createsuperuser
fi
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from brain_app.skills import buat_skill_contoh; print(('Contoh skill: ' if '$LC' == 'id' else 'Sample skill: ') + str(buat_skill_contoh()))"
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_orchestrator check
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_orchestrator sync

$SUDO systemctl restart sifo-litellm
$SUDO systemctl restart sifo-super-chat
sleep 3
HTTP_STATUS="$(curl -sS -o /dev/null -w '%{http_code}' http://127.0.0.1:7779/ || true)"
if [ "$HTTP_STATUS" != "200" ] && [ "$HTTP_STATUS" != "302" ]; then
  error "Web UI belum merespons. Periksa log dengan: %s" "The web interface is not responding. Inspect logs with: %s" "$SUDO journalctl -u sifo-super-chat -n 100 --no-pager"
else
  success "SIFO Web UI merespons (HTTP %s)." "SIFO Web UI is responding (HTTP %s)." "$HTTP_STATUS"
info "Akses LAN: http://<IP-SERVER-LAN>:7779 (wajib login)." "LAN access: http://<SERVER-LAN-IP>:7779 (authentication required)."
info "Buat akun pengguna tambahan melalui /admin/ setelah login sebagai administrator." "Create additional user accounts at /admin/ after signing in as administrator."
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

printf '%b\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
success "$M_DONE" "$M_DONE"
info "Akses lokal: http://127.0.0.1:7779" "Local access: http://127.0.0.1:7779"
info "Akses LAN: http://<IP-SERVER-LAN>:7779" "LAN access: http://<SERVER-LAN-IP>:7779"
info "Kelola pengguna: http://<IP-SERVER-LAN>:7779/admin/" "Manage users: http://<SERVER-LAN-IP>:7779/admin/"
info "Untuk menghentikan SIFO dengan aman: %s" "To stop SIFO safely: %s" "$SUDO systemctl stop sifo-super-chat"
printf '%b\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
 "$OLLAMA_TMP/archive.list"; then
      error "Arsip terbaru tidak memuat runner Vulkan. Instalasi dibatalkan tanpa fallback." "The latest archive does not contain the Vulkan runner. Installation aborted without fallback."
      exit 1
    fi
    $SUDO tar --zstd -xf "$OLLAMA_TMP/ollama-linux-amd64.tar.zst" -C /usr \
      --exclude='lib/ollama/cuda*' \
      --exclude='lib/ollama/rocm*' \
      --exclude='lib/ollama/mlx*' \
      --exclude='lib/ollama/libggml-cuda*' \
      --exclude='lib/ollama/libggml-hip*' \
      --exclude='lib/ollama/libggml-rocm*' \
      --exclude='lib/ollama/libggml-mlx*' \
      --exclude='lib/ollama/cpu*' \
      --exclude='lib/ollama/libggml-cpu*' \
      --exclude='lib/ollama/libcublas*' \
      --exclude='lib/ollama/libcudart*' \
      --exclude='lib/ollama/libnvrtc*' \
      --exclude='lib/ollama/libnvJitLink*' \
      --exclude='lib/ollama/libnvidia*' \
      --exclude='lib/ollama/libamdhip64*' \
      --exclude='lib/ollama/libhsa-runtime64*' \
      --exclude='lib/ollama/libroc*' \
      --exclude='lib/ollama/libhip*'
    rm -rf "$OLLAMA_TMP"
    trap - EXIT
    # Purge legacy accelerator payloads from the Ollama runtime prefix only.
    # Never remove model data, configuration, or the Vulkan runner.
    for BACKEND_DIR in /usr/lib/ollama /usr/local/lib/ollama; do
      if [ -d "$BACKEND_DIR" ]; then
        while IFS= read -r -d '' BACKEND_FILE; do
          case "$(basename "$BACKEND_FILE")" in
            cuda*|rocm*|mlx*|cpu*|libggml-cuda*|libggml-hip*|libggml-rocm*|libggml-mlx*|libggml-cpu*|libcublas*|libcudart*|libnvrtc*|libnvJitLink*|libnvidia*|libamdhip64*|libhsa-runtime64*|libroc*|libhip*)
              $SUDO rm -rf -- "$BACKEND_FILE" ;;
          esac
        done < <(find "$BACKEND_DIR" -mindepth 1 -print0)
      fi
    done
    # Ensure the service account can access DRM and Vulkan.
    if ! getent group ollama >/dev/null 2>&1; then $SUDO groupadd --system ollama; fi
    if ! id ollama >/dev/null 2>&1; then
      $SUDO useradd --system --create-home --home-dir /usr/share/ollama --shell /usr/sbin/nologin --gid ollama ollama
    fi
    $SUDO install -d -o ollama -g ollama -m 0750 /usr/share/ollama
    for GPU_GROUP in render video; do
      if getent group "$GPU_GROUP" >/dev/null 2>&1; then $SUDO usermod -a -G "$GPU_GROUP" ollama; fi
    done
    if ! systemctl cat ollama.service >/dev/null 2>&1; then
      $SUDO tee /etc/systemd/system/ollama.service >/dev/null <<'OLLSVC'
[Unit]
Description=Ollama Service (Vulkan-only managed by SIFO)
After=network-online.target
Wants=network-online.target

[Service]
ExecStart=/usr/bin/ollama serve
User=ollama
Group=ollama
Restart=always
RestartSec=3
Environment="HOME=/usr/share/ollama"
Environment="PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

[Install]
WantedBy=default.target
OLLSVC
    fi
    $SUDO systemctl daemon-reload
    $SUDO systemctl enable ollama
    success "Arsip Ollama generik terbaru terpasang. Tidak ada paket ROCm/CUDA yang diunduh; model tetap di lokasi semula." "Latest generic Ollama archive installed. No ROCm/CUDA package was downloaded; models remain in their existing location."
    ;;
  skip)
    error "Ollama tidak tersedia. Pilih pemasangan runtime pada setup untuk melanjutkan." "Ollama is unavailable. Select runtime installation in setup to continue."
    exit 1
    ;;
esac

echo ""
step "04" "Deteksi akselerasi perangkat keras" "Hardware acceleration detection"
BACKEND_INFO="$(python3 "$DIR/sifo-vulkan-detect.py" --format shell)"
printf '%s\n' "$BACKEND_INFO"
if ! printf '%s\n' "$BACKEND_INFO" | grep -qx 'SIFO_BACKEND=vulkan'; then
  error "GPU Vulkan fisik tidak terdeteksi. Mode CPU dilarang; installer dihentikan tanpa fallback." "No physical Vulkan GPU was detected. CPU mode is forbidden; the installer stops without fallback."
  exit 1
fi
success "Hardware Vulkan terdeteksi. SIFO hanya akan mengizinkan backend Vulkan." "Hardware Vulkan detected. SIFO will allow only the Vulkan backend."
info "Konfigurasi lama dipertahankan; drop-in prioritas terakhir memaksa OLLAMA_VULKAN=1." "Existing configuration is preserved; the final-priority drop-in enforces OLLAMA_VULKAN=1."
OLLAMA_BIN="$(readlink -f "$(command -v ollama 2>/dev/null || true)" 2>/dev/null || true)"
if [ -z "$OLLAMA_BIN" ]; then
  error "Binary Ollama tidak ditemukan. Instalasi lama tidak akan ditimpa." "Ollama binary was not found. An existing installation will not be overwritten."
  exit 1
fi
VULKAN_RUNNER="$(find /usr/lib/ollama /usr/local/lib/ollama /usr/lib64/ollama /usr/local/lib64/ollama \( -type f -o -type l \) -name 'libggml-vulkan.so*' -print -quit 2>/dev/null || true)"
if [ -z "$VULKAN_RUNNER" ]; then
  error "Runner libggml-vulkan.so tidak ditemukan. Ollama tidak boleh berjalan dengan CPU fallback." "The libggml-vulkan.so runner is missing. Ollama is not allowed to fall back to CPU."
  exit 1
fi
if command -v setcap >/dev/null 2>&1; then
  $SUDO setcap cap_perfmon+ep "$OLLAMA_BIN" || warning "Capability pembacaan VRAM tidak dapat diterapkan; status GPU mungkin memakai estimasi." "Could not set VRAM accounting capability; GPU scheduling may use estimates."
fi
# Apply only SIFO's backend selection in a dedicated drop-in. Preserve other
# Ollama overrides and back them up before replacing this SIFO-owned file.
if command -v systemctl >/dev/null 2>&1 && systemctl list-unit-files ollama.service >/dev/null 2>&1; then
  OLLAMA_DROPIN_DIR="/etc/systemd/system/ollama.service.d"
  OLLAMA_BACKEND_DROPIN="$OLLAMA_DROPIN_DIR/zzzzzz-sifo-vulkan.conf"
  OLLAMA_LEGACY_DROPIN="$OLLAMA_DROPIN_DIR/90-sifo-backend.conf"
  OLLAMA_PREVIOUS_DROPIN="$OLLAMA_DROPIN_DIR/zz-sifo-vulkan.conf"
  $SUDO install -d -m 0755 "$OLLAMA_DROPIN_DIR"
  # Final-order Vulkan guard wins over older override.conf/vendor settings.
  if $SUDO test -f "$OLLAMA_BACKEND_DROPIN" && ! $SUDO grep -q '^# Managed by SIFO:' "$OLLAMA_BACKEND_DROPIN"; then
    $SUDO cp -a "$OLLAMA_BACKEND_DROPIN" "$OLLAMA_BACKEND_DROPIN.backup.$(date +%Y%m%d-%H%M%S)"
  fi
  # Migrate the previous SIFO-owned drop-in: preserve it as a backup, but
  # remove its stale non-Vulkan settings so they cannot affect the service.
  for OLD_OLLAMA_DROPIN in "$OLLAMA_LEGACY_DROPIN" "$OLLAMA_PREVIOUS_DROPIN"; do
    if $SUDO test -f "$OLD_OLLAMA_DROPIN" && $SUDO grep -q '^# Managed by SIFO:' "$OLD_OLLAMA_DROPIN"; then
      $SUDO cp -a "$OLD_OLLAMA_DROPIN" "$OLD_OLLAMA_DROPIN.backup.$(date +%Y%m%d-%H%M%S)"
      $SUDO rm -f "$OLD_OLLAMA_DROPIN"
    fi
  done
  # Use the complete, explicit SIFO Vulkan service profile.
  # SupplementaryGroups grants access to DRM devices without mutating the account.
  GPU_GROUPS=""
  for GPU_GROUP in render video; do
    if getent group "$GPU_GROUP" >/dev/null 2>&1; then
      GPU_GROUPS="${GPU_GROUPS:+$GPU_GROUPS }$GPU_GROUP"
    fi
  done
  GPU_GROUP_DIRECTIVE=""
  if [ -n "$GPU_GROUPS" ]; then
    GPU_GROUP_DIRECTIVE="SupplementaryGroups=$GPU_GROUPS"
  fi
  printf '%s\n' \
    '# Managed by SIFO: strict Vulkan Ollama service configuration' \
    '[Service]' \
    "$GPU_GROUP_DIRECTIVE" \
    'Environment="OLLAMA_HOST=0.0.0.0:11434"' \
    'Environment="OLLAMA_ORIGINS=*"' \
    'Environment="OLLAMA_VULKAN=1"' \
    'UnsetEnvironment=OLLAMA_LLM_LIBRARY CUDA_VISIBLE_DEVICES ROCR_VISIBLE_DEVICES HIP_VISIBLE_DEVICES' \
    'Environment="OLLAMA_IGPU_ENABLE=1"' \
    'Environment="GGML_VK_VISIBLE_DEVICES="' \
    'Environment="CUDA_VISIBLE_DEVICES="' \
    'Environment="ROCR_VISIBLE_DEVICES=-1"' \
    'Environment="HIP_VISIBLE_DEVICES=-1"' \
    'Environment="OLLAMA_FLASH_ATTENTION=1"' \
    'Environment="OLLAMA_KV_CACHE_TYPE=q4_0"' \
    'Environment="OLLAMA_CONTEXT_LENGTH=262144"' \
    'Environment="OLLAMA_MAX_LOADED_MODELS=1"' \
    'Environment="OLLAMA_NUM_PARALLEL=1"' \
    'Environment="OLLAMA_GPU_OVERHEAD=0"' \
    'Environment="OLLAMA_KEEP_ALIVE=-1"' \
    'Environment="OLLAMA_LOAD_TIMEOUT=5m"' \
    'MemoryHigh=3300M' \
    'MemoryMax=6500M' \
    'MemorySwapMax=6144M' \
    'OOMScoreAdjust=500' \
    | $SUDO tee "$OLLAMA_BACKEND_DROPIN" >/dev/null
  $SUDO chmod 0644 "$OLLAMA_BACKEND_DROPIN"
  $SUDO systemctl daemon-reload
  $SUDO systemctl restart ollama
  success "Pengaturan backend Ollama SIFO diterapkan. Override systemd lainnya tetap dipertahankan." "SIFO Ollama backend settings applied. Other systemd overrides were preserved."
else
  error "Layanan systemd Ollama tidak ditemukan. Mode Vulkan ketat tidak dapat diterapkan." "The Ollama systemd service was not detected. Strict Vulkan mode cannot be applied."
  exit 1
fi

# Keep private runtime configuration outside Git. Never overwrite an existing .env.
if [ ! -f .env ]; then
  cp .env.example .env
  chmod 600 .env
else
  cp -a .env ".env.backup.$(date +%Y%m%d-%H%M%S)"
  success "Cadangan bertanggal dari berkas .env yang sudah ada telah dibuat." "A timestamped backup of the existing .env file was created."
fi
if [ "$(id -un)" != "$RUN_USER" ]; then chown "$RUN_USER:$RUN_GROUP" .env; fi
chmod 600 .env

# DHCP-safe LAN mode: listen on all interfaces and let Django's
# LanHostValidationMiddleware accept only localhost/private LAN hosts.
echo ""
info "Akses LAN akan tersedia pada semua antarmuka jaringan melalui port 7779." "LAN access will listen on all network interfaces on port 7779."
info "IP server statis tidak diperlukan. Perangkat lain dapat memakai alamat LAN server yang sedang aktif." "No static server IP is required. Other devices can connect using the server's current LAN address."
SIFO_LANG="$LC" python3 - <<'PYLAN'
import os
import secrets
from pathlib import Path

env_path = Path(".env")
lines = env_path.read_text(encoding="utf-8").splitlines()
managed = {
    "DJANGO_ALLOWED_HOSTS", "DJANGO_CSRF_TRUSTED_ORIGINS",
    "DJANGO_DEBUG", "DJANGO_SECRET_KEY", "SIFO_FORCE_OLLAMA_VULKAN",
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
    "SIFO_FORCE_OLLAMA_VULKAN=1",
])
env_path.write_text("\n".join(kept) + "\n", encoding="utf-8")
print("Mode LAN aman untuk DHCP telah dikonfigurasi; tidak memerlukan IP/hostname tetap." if os.environ.get("SIFO_LANG") == "id" else "DHCP-safe LAN mode configured; no fixed IP/hostname required.")
PYLAN
chmod 600 .env

WEB_BIND_HOST="0.0.0.0"

prompt "Subnet LAN untuk membatasi firewall (contoh 192.168.1.0/24; kosongkan untuk melewati): " "Optional LAN subnet for firewall access (for example 192.168.1.0/24; leave blank to skip): "
read -r LAN_CIDR
if [ -n "$LAN_CIDR" ]; then
  SIFO_LAN_CIDR="$LAN_CIDR" python3 - <<'PYCIDR'
import ipaddress, os
ipaddress.ip_network(os.environ["SIFO_LAN_CIDR"], strict=False)
PYCIDR
  if command -v ufw >/dev/null 2>&1 && $SUDO ufw status | grep -q "Status: active"; then
    $SUDO ufw allow from "$LAN_CIDR" to any port 7779 proto tcp
    success "Firewall UFW: port 7779 hanya diizinkan dari %s." "UFW firewall: port 7779 is allowed only from %s." "$LAN_CIDR"
  else
    warning "UFW tidak aktif. Jika diperlukan, terapkan aturan ini secara manual: ufw allow from %s to any port 7779 proto tcp" "UFW is not active. If needed, apply this rule manually: ufw allow from %s to any port 7779 proto tcp" "$LAN_CIDR"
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
step "05" "Lingkungan Python dan dependensi aplikasi" "Python environment and application dependencies"
if [ "$REINSTALL_ALL" -eq 1 ]; then
  if [ -d "venv" ]; then
    VENV_BACKUP="venv.backup.$(date +%Y%m%d-%H%M%S)"
    mv -- venv "$VENV_BACKUP"
    success "Virtualenv lama dicadangkan ke %s." "Previous virtualenv backed up to %s." "$VENV_BACKUP"
  fi
  python3 -m venv venv
else
  if [ ! -x "venv/bin/python3" ]; then
    python3 -m venv venv
  else
    info "Virtualenv yang sudah ada dipertahankan; dependensinya akan diperbarui." "Existing virtual environment found. It will be preserved and its dependencies updated."
    python3 -m venv --upgrade venv
  fi
fi
source venv/bin/activate
pip install --upgrade pip
if [ "$REINSTALL_ALL" -eq 1 ]; then
  pip install --force-reinstall --no-cache-dir -r requirements.txt
else
  pip install -r requirements.txt
fi

# Optional offline voice assets; Whisper small is a large download.
DL_VOICE="n"
if [ "$SKIP_VOICE_DOWNLOAD" = "0" ]; then
  prompt "Unduh model suara Piper Indonesia/Inggris dan Whisper Small (sekitar 500 MB)? [y/N]: " "Download Piper Indonesian/English voice models plus Whisper Small (approximately 500 MB)? [y/N]: "
read -r DL_VOICE || DL_VOICE="n"
fi
if [[ "$DL_VOICE" =~ ^[Yy]$ ]]; then
  run_as_app_user "$DIR/venv/bin/python3" - <<'PYVOICE' || warning "Unduhan model suara gagal. Aset TTS/STT dapat dipasang nanti." "Voice model download failed. TTS/STT assets can be installed later."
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
step "06" "Menyiapkan layanan sistem dan konfigurasi awal" "Preparing system services and first-run setup"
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
  error "visudo tidak tersedia; aturan sudoers tidak dapat divalidasi dengan aman." "visudo is unavailable; the sudoers rule cannot be validated safely."
  exit 1
fi
SUDOERS_TMP="$(mktemp)"
trap 'rm -f "$SUDOERS_TMP"' EXIT
printf '%s ALL=(root) NOPASSWD: /usr/local/sbin/sifo-system-stop\n' "$RUN_USER" > "$SUDOERS_TMP"
chmod 0440 "$SUDOERS_TMP"
# Validate the candidate before replacing any working sudoers configuration.
if ! $SUDO visudo -cf "$SUDOERS_TMP" >/dev/null; then
  error "Aturan sudoers SIFO yang diajukan tidak valid. Konfigurasi sebelumnya tetap dipertahankan." "The proposed SIFO sudoers rule is invalid. The existing configuration has been preserved."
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
# A direct stop/restart of the SIFO web unit propagates to every AI runtime.
PropagatesStopTo=sifo-litellm.service litellm.service ollama.service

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
run_as_app_user ollama pull nomic-embed-text || { warning "Gagal mengunduh nomic-embed-text. Memori vektor belum siap." "Could not download nomic-embed-text. Semantic vector memory is not ready yet."; }
# Pull the currently selected local model if configured; failure does not block web startup.
ACTIVE_PROVIDER="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("provider", "ollama"))' 2>/dev/null || echo ollama)"
SELECTED_MODEL="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("model", ""))' 2>/dev/null || true)"
if [ "$ACTIVE_PROVIDER" = "ollama" ] && [ -n "$SELECTED_MODEL" ]; then
  info "Provider aktif Ollama. Memeriksa model lokal: %s" "Ollama is the active provider. Checking local model: %s" "$SELECTED_MODEL"
  if ! run_as_app_user ollama show "$SELECTED_MODEL" >/dev/null 2>&1; then
    run_as_app_user ollama pull "$SELECTED_MODEL" || warning "Model Ollama '%s' gagal diunduh. Periksa nama/tag model dan koneksi registry." "Ollama model '%s' could not be downloaded. Check the model name/tag and registry connection." "$SELECTED_MODEL"
  else
    success "Model yang dipilih sudah tersedia secara lokal." "The selected model is already available locally."
  fi
elif [ "$ACTIVE_PROVIDER" = "litellm" ]; then
  info "LiteLLM aktif. Alias '%s' tidak diunduh langsung melalui Ollama." "LiteLLM is active. The '%s' alias is not pulled directly by Ollama." "$SELECTED_MODEL"
else
  info "Provider '%s' aktif. Langkah unduh model Ollama dilewati." "Provider '%s' is active. The Ollama model download step is skipped." "$ACTIVE_PROVIDER"
fi

# Initialize Django and SIFO's raw SQLite/Git storage as the service account.
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" migrate --noinput
HAS_STAFF="$(run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from django.contrib.auth import get_user_model; print('yes' if get_user_model().objects.filter(is_staff=True).exists() else 'no')" | tail -n 1)"
if [ "$HAS_STAFF" != "yes" ]; then
  info "Buat akun administrator SIFO. Akun ini dapat mengelola akun pengguna LAN lainnya." "Create the SIFO administrator account. This account can manage additional LAN users."
  run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" createsuperuser
fi
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from brain_app.skills import buat_skill_contoh; print(('Contoh skill: ' if '$LC' == 'id' else 'Sample skill: ') + str(buat_skill_contoh()))"
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_orchestrator check
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_orchestrator sync

$SUDO systemctl restart sifo-litellm
$SUDO systemctl restart sifo-super-chat
sleep 3
HTTP_STATUS="$(curl -sS -o /dev/null -w '%{http_code}' http://127.0.0.1:7779/ || true)"
if [ "$HTTP_STATUS" != "200" ] && [ "$HTTP_STATUS" != "302" ]; then
  error "Web UI belum merespons. Periksa log dengan: %s" "The web interface is not responding. Inspect logs with: %s" "$SUDO journalctl -u sifo-super-chat -n 100 --no-pager"
else
  success "SIFO Web UI merespons (HTTP %s)." "SIFO Web UI is responding (HTTP %s)." "$HTTP_STATUS"
info "Akses LAN: http://<IP-SERVER-LAN>:7779 (wajib login)." "LAN access: http://<SERVER-LAN-IP>:7779 (authentication required)."
info "Buat akun pengguna tambahan melalui /admin/ setelah login sebagai administrator." "Create additional user accounts at /admin/ after signing in as administrator."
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

printf '%b\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
success "$M_DONE" "$M_DONE"
info "Akses lokal: http://127.0.0.1:7779" "Local access: http://127.0.0.1:7779"
info "Akses LAN: http://<IP-SERVER-LAN>:7779" "LAN access: http://<SERVER-LAN-IP>:7779"
info "Kelola pengguna: http://<IP-SERVER-LAN>:7779/admin/" "Manage users: http://<SERVER-LAN-IP>:7779/admin/"
info "Untuk menghentikan SIFO dengan aman: %s" "To stop SIFO safely: %s" "$SUDO systemctl stop sifo-super-chat"
printf '%b\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
 "$OLLAMA_TMP/archive.list"; then
      error "Arsip terbaru tidak memuat runner Vulkan. Instalasi dibatalkan tanpa fallback." "The latest archive does not contain the Vulkan runner. Installation aborted without fallback."
      exit 1
    fi
    $SUDO tar --zstd -xf "$OLLAMA_TMP/ollama-linux-amd64.tar.zst" -C /usr \
      --exclude='lib/ollama/cuda*' \
      --exclude='lib/ollama/rocm*' \
      --exclude='lib/ollama/mlx*' \
      --exclude='lib/ollama/libggml-cuda*' \
      --exclude='lib/ollama/libggml-hip*' \
      --exclude='lib/ollama/libggml-rocm*' \
      --exclude='lib/ollama/libggml-mlx*' \
      --exclude='lib/ollama/cpu*' \\
      --exclude='lib/ollama/libggml-cpu*' \
      --exclude='lib/ollama/libcublas*' \
      --exclude='lib/ollama/libcudart*' \
      --exclude='lib/ollama/libnvrtc*' \
      --exclude='lib/ollama/libnvJitLink*' \
      --exclude='lib/ollama/libnvidia*' \
      --exclude='lib/ollama/libamdhip64*' \
      --exclude='lib/ollama/libhsa-runtime64*' \
      --exclude='lib/ollama/libroc*' \
      --exclude='lib/ollama/libhip*'
    rm -rf "$OLLAMA_TMP"
    trap - EXIT
    # Purge legacy accelerator payloads from the Ollama runtime prefix only.
    # Never remove model data, configuration, or the Vulkan runner.
    for BACKEND_DIR in /usr/lib/ollama /usr/local/lib/ollama; do
      if [ -d "$BACKEND_DIR" ]; then
        while IFS= read -r -d '' BACKEND_FILE; do
          case "$(basename "$BACKEND_FILE")" in
            cuda*|rocm*|mlx*|cpu*|libggml-cuda*|libggml-hip*|libggml-rocm*|libggml-mlx*|libggml-cpu*|libcublas*|libcudart*|libnvrtc*|libnvJitLink*|libnvidia*|libamdhip64*|libhsa-runtime64*|libroc*|libhip*)
              $SUDO rm -rf -- "$BACKEND_FILE" ;;
          esac
        done < <(find "$BACKEND_DIR" -mindepth 1 -print0)
      fi
    done
    # Ensure the service account can access DRM and Vulkan.
    if ! getent group ollama >/dev/null 2>&1; then $SUDO groupadd --system ollama; fi
    if ! id ollama >/dev/null 2>&1; then
      $SUDO useradd --system --create-home --home-dir /usr/share/ollama --shell /usr/sbin/nologin --gid ollama ollama
    fi
    $SUDO install -d -o ollama -g ollama -m 0750 /usr/share/ollama
    for GPU_GROUP in render video; do
      if getent group "$GPU_GROUP" >/dev/null 2>&1; then $SUDO usermod -a -G "$GPU_GROUP" ollama; fi
    done
    if ! systemctl cat ollama.service >/dev/null 2>&1; then
      $SUDO tee /etc/systemd/system/ollama.service >/dev/null <<'OLLSVC'
[Unit]
Description=Ollama Service (Vulkan-only managed by SIFO)
After=network-online.target
Wants=network-online.target

[Service]
ExecStart=/usr/bin/ollama serve
User=ollama
Group=ollama
Restart=always
RestartSec=3
Environment="HOME=/usr/share/ollama"
Environment="PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

[Install]
WantedBy=default.target
OLLSVC
    fi
    $SUDO systemctl daemon-reload
    $SUDO systemctl enable ollama
    success "Arsip Ollama generik terbaru terpasang. Tidak ada paket ROCm/CUDA yang diunduh; model tetap di lokasi semula." "Latest generic Ollama archive installed. No ROCm/CUDA package was downloaded; models remain in their existing location."
    ;;
  skip)
    error "Ollama tidak tersedia. Pilih pemasangan runtime pada setup untuk melanjutkan." "Ollama is unavailable. Select runtime installation in setup to continue."
    exit 1
    ;;
esac

echo ""
step "04" "Deteksi akselerasi perangkat keras" "Hardware acceleration detection"
BACKEND_INFO="$(python3 "$DIR/sifo-vulkan-detect.py" --format shell)"
printf '%s\n' "$BACKEND_INFO"
if ! printf '%s\n' "$BACKEND_INFO" | grep -qx 'SIFO_BACKEND=vulkan'; then
  error "GPU Vulkan fisik tidak terdeteksi. Mode CPU dilarang; installer dihentikan tanpa fallback." "No physical Vulkan GPU was detected. CPU mode is forbidden; the installer stops without fallback."
  exit 1
fi
success "Hardware Vulkan terdeteksi. SIFO hanya akan mengizinkan backend Vulkan." "Hardware Vulkan detected. SIFO will allow only the Vulkan backend."
info "Konfigurasi lama dipertahankan; drop-in prioritas terakhir memaksa OLLAMA_VULKAN=1." "Existing configuration is preserved; the final-priority drop-in enforces OLLAMA_VULKAN=1."
OLLAMA_BIN="$(readlink -f "$(command -v ollama 2>/dev/null || true)" 2>/dev/null || true)"
if [ -z "$OLLAMA_BIN" ]; then
  error "Binary Ollama tidak ditemukan. Instalasi lama tidak akan ditimpa." "Ollama binary was not found. An existing installation will not be overwritten."
  exit 1
fi
VULKAN_RUNNER="$(find /usr/lib/ollama /usr/local/lib/ollama /usr/lib64/ollama /usr/local/lib64/ollama \( -type f -o -type l \) -name 'libggml-vulkan.so*' -print -quit 2>/dev/null || true)"
if [ -z "$VULKAN_RUNNER" ]; then
  error "Runner libggml-vulkan.so tidak ditemukan. Ollama tidak boleh berjalan dengan CPU fallback." "The libggml-vulkan.so runner is missing. Ollama is not allowed to fall back to CPU."
  exit 1
fi
if command -v setcap >/dev/null 2>&1; then
  $SUDO setcap cap_perfmon+ep "$OLLAMA_BIN" || warning "Capability pembacaan VRAM tidak dapat diterapkan; status GPU mungkin memakai estimasi." "Could not set VRAM accounting capability; GPU scheduling may use estimates."
fi
# Apply only SIFO's backend selection in a dedicated drop-in. Preserve other
# Ollama overrides and back them up before replacing this SIFO-owned file.
if command -v systemctl >/dev/null 2>&1 && systemctl list-unit-files ollama.service >/dev/null 2>&1; then
  OLLAMA_DROPIN_DIR="/etc/systemd/system/ollama.service.d"
  OLLAMA_BACKEND_DROPIN="$OLLAMA_DROPIN_DIR/zzzzzz-sifo-vulkan.conf"
  OLLAMA_LEGACY_DROPIN="$OLLAMA_DROPIN_DIR/90-sifo-backend.conf"
  OLLAMA_PREVIOUS_DROPIN="$OLLAMA_DROPIN_DIR/zz-sifo-vulkan.conf"
  $SUDO install -d -m 0755 "$OLLAMA_DROPIN_DIR"
  # Final-order Vulkan guard wins over older override.conf/vendor settings.
  if $SUDO test -f "$OLLAMA_BACKEND_DROPIN" && ! $SUDO grep -q '^# Managed by SIFO:' "$OLLAMA_BACKEND_DROPIN"; then
    $SUDO cp -a "$OLLAMA_BACKEND_DROPIN" "$OLLAMA_BACKEND_DROPIN.backup.$(date +%Y%m%d-%H%M%S)"
  fi
  # Migrate the previous SIFO-owned drop-in: preserve it as a backup, but
  # remove its stale non-Vulkan settings so they cannot affect the service.
  for OLD_OLLAMA_DROPIN in "$OLLAMA_LEGACY_DROPIN" "$OLLAMA_PREVIOUS_DROPIN"; do
    if $SUDO test -f "$OLD_OLLAMA_DROPIN" && $SUDO grep -q '^# Managed by SIFO:' "$OLD_OLLAMA_DROPIN"; then
      $SUDO cp -a "$OLD_OLLAMA_DROPIN" "$OLD_OLLAMA_DROPIN.backup.$(date +%Y%m%d-%H%M%S)"
      $SUDO rm -f "$OLD_OLLAMA_DROPIN"
    fi
  done
  # Use the complete, explicit SIFO Vulkan service profile.
  # SupplementaryGroups grants access to DRM devices without mutating the account.
  GPU_GROUPS=""
  for GPU_GROUP in render video; do
    if getent group "$GPU_GROUP" >/dev/null 2>&1; then
      GPU_GROUPS="${GPU_GROUPS:+$GPU_GROUPS }$GPU_GROUP"
    fi
  done
  GPU_GROUP_DIRECTIVE=""
  if [ -n "$GPU_GROUPS" ]; then
    GPU_GROUP_DIRECTIVE="SupplementaryGroups=$GPU_GROUPS"
  fi
  printf '%s\n' \
    '# Managed by SIFO: strict Vulkan Ollama service configuration' \
    '[Service]' \
    "$GPU_GROUP_DIRECTIVE" \
    'Environment="OLLAMA_HOST=0.0.0.0:11434"' \
    'Environment="OLLAMA_ORIGINS=*"' \
    'Environment="OLLAMA_VULKAN=1"' \
    'UnsetEnvironment=OLLAMA_LLM_LIBRARY' \
    'Environment="OLLAMA_IGPU_ENABLE=1"' \
    'Environment="GGML_VK_VISIBLE_DEVICES="' \
    'Environment="OLLAMA_FLASH_ATTENTION=1"' \
    'Environment="OLLAMA_KV_CACHE_TYPE=q4_0"' \
    'Environment="OLLAMA_CONTEXT_LENGTH=262144"' \
    'Environment="OLLAMA_MAX_LOADED_MODELS=1"' \
    'Environment="OLLAMA_NUM_PARALLEL=1"' \
    'Environment="OLLAMA_GPU_OVERHEAD=0"' \
    'Environment="OLLAMA_KEEP_ALIVE=-1"' \
    'Environment="OLLAMA_LOAD_TIMEOUT=5m"' \
    'MemoryHigh=3300M' \
    'MemoryMax=6500M' \
    'MemorySwapMax=6144M' \
    'OOMScoreAdjust=500' \
    | $SUDO tee "$OLLAMA_BACKEND_DROPIN" >/dev/null
  $SUDO chmod 0644 "$OLLAMA_BACKEND_DROPIN"
  $SUDO systemctl daemon-reload
  $SUDO systemctl restart ollama
  success "Pengaturan backend Ollama SIFO diterapkan. Override systemd lainnya tetap dipertahankan." "SIFO Ollama backend settings applied. Other systemd overrides were preserved."
else
  error "Layanan systemd Ollama tidak ditemukan. Mode Vulkan ketat tidak dapat diterapkan." "The Ollama systemd service was not detected. Strict Vulkan mode cannot be applied."
  exit 1
fi

# Keep private runtime configuration outside Git. Never overwrite an existing .env.
if [ ! -f .env ]; then
  cp .env.example .env
  chmod 600 .env
else
  cp -a .env ".env.backup.$(date +%Y%m%d-%H%M%S)"
  success "Cadangan bertanggal dari berkas .env yang sudah ada telah dibuat." "A timestamped backup of the existing .env file was created."
fi
if [ "$(id -un)" != "$RUN_USER" ]; then chown "$RUN_USER:$RUN_GROUP" .env; fi
chmod 600 .env

# DHCP-safe LAN mode: listen on all interfaces and let Django's
# LanHostValidationMiddleware accept only localhost/private LAN hosts.
echo ""
info "Akses LAN akan tersedia pada semua antarmuka jaringan melalui port 7779." "LAN access will listen on all network interfaces on port 7779."
info "IP server statis tidak diperlukan. Perangkat lain dapat memakai alamat LAN server yang sedang aktif." "No static server IP is required. Other devices can connect using the server's current LAN address."
SIFO_LANG="$LC" python3 - <<'PYLAN'
import os
import secrets
from pathlib import Path

env_path = Path(".env")
lines = env_path.read_text(encoding="utf-8").splitlines()
managed = {
    "DJANGO_ALLOWED_HOSTS", "DJANGO_CSRF_TRUSTED_ORIGINS",
    "DJANGO_DEBUG", "DJANGO_SECRET_KEY", "SIFO_FORCE_OLLAMA_VULKAN",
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
    "SIFO_FORCE_OLLAMA_VULKAN=1",
])
env_path.write_text("\n".join(kept) + "\n", encoding="utf-8")
print("Mode LAN aman untuk DHCP telah dikonfigurasi; tidak memerlukan IP/hostname tetap." if os.environ.get("SIFO_LANG") == "id" else "DHCP-safe LAN mode configured; no fixed IP/hostname required.")
PYLAN
chmod 600 .env

WEB_BIND_HOST="0.0.0.0"

prompt "Subnet LAN untuk membatasi firewall (contoh 192.168.1.0/24; kosongkan untuk melewati): " "Optional LAN subnet for firewall access (for example 192.168.1.0/24; leave blank to skip): "
read -r LAN_CIDR
if [ -n "$LAN_CIDR" ]; then
  SIFO_LAN_CIDR="$LAN_CIDR" python3 - <<'PYCIDR'
import ipaddress, os
ipaddress.ip_network(os.environ["SIFO_LAN_CIDR"], strict=False)
PYCIDR
  if command -v ufw >/dev/null 2>&1 && $SUDO ufw status | grep -q "Status: active"; then
    $SUDO ufw allow from "$LAN_CIDR" to any port 7779 proto tcp
    success "Firewall UFW: port 7779 hanya diizinkan dari %s." "UFW firewall: port 7779 is allowed only from %s." "$LAN_CIDR"
  else
    warning "UFW tidak aktif. Jika diperlukan, terapkan aturan ini secara manual: ufw allow from %s to any port 7779 proto tcp" "UFW is not active. If needed, apply this rule manually: ufw allow from %s to any port 7779 proto tcp" "$LAN_CIDR"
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
step "05" "Lingkungan Python dan dependensi aplikasi" "Python environment and application dependencies"
if [ "$REINSTALL_ALL" -eq 1 ]; then
  if [ -d "venv" ]; then
    VENV_BACKUP="venv.backup.$(date +%Y%m%d-%H%M%S)"
    mv -- venv "$VENV_BACKUP"
    success "Virtualenv lama dicadangkan ke %s." "Previous virtualenv backed up to %s." "$VENV_BACKUP"
  fi
  python3 -m venv venv
else
  if [ ! -x "venv/bin/python3" ]; then
    python3 -m venv venv
  else
    info "Virtualenv yang sudah ada dipertahankan; dependensinya akan diperbarui." "Existing virtual environment found. It will be preserved and its dependencies updated."
    python3 -m venv --upgrade venv
  fi
fi
source venv/bin/activate
pip install --upgrade pip
if [ "$REINSTALL_ALL" -eq 1 ]; then
  pip install --force-reinstall --no-cache-dir -r requirements.txt
else
  pip install -r requirements.txt
fi

# Optional offline voice assets; Whisper small is a large download.
DL_VOICE="n"
if [ "$SKIP_VOICE_DOWNLOAD" = "0" ]; then
  prompt "Unduh model suara Piper Indonesia/Inggris dan Whisper Small (sekitar 500 MB)? [y/N]: " "Download Piper Indonesian/English voice models plus Whisper Small (approximately 500 MB)? [y/N]: "
read -r DL_VOICE || DL_VOICE="n"
fi
if [[ "$DL_VOICE" =~ ^[Yy]$ ]]; then
  run_as_app_user "$DIR/venv/bin/python3" - <<'PYVOICE' || warning "Unduhan model suara gagal. Aset TTS/STT dapat dipasang nanti." "Voice model download failed. TTS/STT assets can be installed later."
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
step "06" "Menyiapkan layanan sistem dan konfigurasi awal" "Preparing system services and first-run setup"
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
  error "visudo tidak tersedia; aturan sudoers tidak dapat divalidasi dengan aman." "visudo is unavailable; the sudoers rule cannot be validated safely."
  exit 1
fi
SUDOERS_TMP="$(mktemp)"
trap 'rm -f "$SUDOERS_TMP"' EXIT
printf '%s ALL=(root) NOPASSWD: /usr/local/sbin/sifo-system-stop\n' "$RUN_USER" > "$SUDOERS_TMP"
chmod 0440 "$SUDOERS_TMP"
# Validate the candidate before replacing any working sudoers configuration.
if ! $SUDO visudo -cf "$SUDOERS_TMP" >/dev/null; then
  error "Aturan sudoers SIFO yang diajukan tidak valid. Konfigurasi sebelumnya tetap dipertahankan." "The proposed SIFO sudoers rule is invalid. The existing configuration has been preserved."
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
# A direct stop/restart of the SIFO web unit propagates to every AI runtime.
PropagatesStopTo=sifo-litellm.service litellm.service ollama.service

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
run_as_app_user ollama pull nomic-embed-text || { warning "Gagal mengunduh nomic-embed-text. Memori vektor belum siap." "Could not download nomic-embed-text. Semantic vector memory is not ready yet."; }
# Pull the currently selected local model if configured; failure does not block web startup.
ACTIVE_PROVIDER="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("provider", "ollama"))' 2>/dev/null || echo ollama)"
SELECTED_MODEL="$(python3 -c 'import json; print(json.load(open("brain_config.json")).get("model", ""))' 2>/dev/null || true)"
if [ "$ACTIVE_PROVIDER" = "ollama" ] && [ -n "$SELECTED_MODEL" ]; then
  info "Provider aktif Ollama. Memeriksa model lokal: %s" "Ollama is the active provider. Checking local model: %s" "$SELECTED_MODEL"
  if ! run_as_app_user ollama show "$SELECTED_MODEL" >/dev/null 2>&1; then
    run_as_app_user ollama pull "$SELECTED_MODEL" || warning "Model Ollama '%s' gagal diunduh. Periksa nama/tag model dan koneksi registry." "Ollama model '%s' could not be downloaded. Check the model name/tag and registry connection." "$SELECTED_MODEL"
  else
    success "Model yang dipilih sudah tersedia secara lokal." "The selected model is already available locally."
  fi
elif [ "$ACTIVE_PROVIDER" = "litellm" ]; then
  info "LiteLLM aktif. Alias '%s' tidak diunduh langsung melalui Ollama." "LiteLLM is active. The '%s' alias is not pulled directly by Ollama." "$SELECTED_MODEL"
else
  info "Provider '%s' aktif. Langkah unduh model Ollama dilewati." "Provider '%s' is active. The Ollama model download step is skipped." "$ACTIVE_PROVIDER"
fi

# Initialize Django and SIFO's raw SQLite/Git storage as the service account.
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" migrate --noinput
HAS_STAFF="$(run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from django.contrib.auth import get_user_model; print('yes' if get_user_model().objects.filter(is_staff=True).exists() else 'no')" | tail -n 1)"
if [ "$HAS_STAFF" != "yes" ]; then
  info "Buat akun administrator SIFO. Akun ini dapat mengelola akun pengguna LAN lainnya." "Create the SIFO administrator account. This account can manage additional LAN users."
  run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" createsuperuser
fi
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" shell -c "from brain_app.skills import buat_skill_contoh; print(('Contoh skill: ' if '$LC' == 'id' else 'Sample skill: ') + str(buat_skill_contoh()))"
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_orchestrator check
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_orchestrator sync

$SUDO systemctl restart sifo-litellm
$SUDO systemctl restart sifo-super-chat
sleep 3
HTTP_STATUS="$(curl -sS -o /dev/null -w '%{http_code}' http://127.0.0.1:7779/ || true)"
if [ "$HTTP_STATUS" != "200" ] && [ "$HTTP_STATUS" != "302" ]; then
  error "Web UI belum merespons. Periksa log dengan: %s" "The web interface is not responding. Inspect logs with: %s" "$SUDO journalctl -u sifo-super-chat -n 100 --no-pager"
else
  success "SIFO Web UI merespons (HTTP %s)." "SIFO Web UI is responding (HTTP %s)." "$HTTP_STATUS"
info "Akses LAN: http://<IP-SERVER-LAN>:7779 (wajib login)." "LAN access: http://<SERVER-LAN-IP>:7779 (authentication required)."
info "Buat akun pengguna tambahan melalui /admin/ setelah login sebagai administrator." "Create additional user accounts at /admin/ after signing in as administrator."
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

printf '%b\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
success "$M_DONE" "$M_DONE"
info "Akses lokal: http://127.0.0.1:7779" "Local access: http://127.0.0.1:7779"
info "Akses LAN: http://<IP-SERVER-LAN>:7779" "LAN access: http://<SERVER-LAN-IP>:7779"
info "Kelola pengguna: http://<IP-SERVER-LAN>:7779/admin/" "Manage users: http://<SERVER-LAN-IP>:7779/admin/"
info "Untuk menghentikan SIFO dengan aman: %s" "To stop SIFO safely: %s" "$SUDO systemctl stop sifo-super-chat"
printf '%b\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
