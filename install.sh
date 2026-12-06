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
  # Render a shaded 3D ASCII scene before every numbered installer stage.
  if [[ -n "${DIR:-}" && -f "$DIR/sifo-ascii-fx.py" ]] && command -v python3 >/dev/null 2>&1; then
    python3 "$DIR/sifo-ascii-fx.py" "STEP $number | $title" || true
  fi
  printf '\n%b[ STEP %s / 06 ]%b %s\n' "$C_BLUE$C_BOLD" "$number" "$C_RESET" "$title"
}
prompt() {
  if [ "$LC" = "id" ]; then printf '%b' "$C_PURPLE$1$C_RESET"; else printf '%b' "$C_PURPLE$2$C_RESET"; fi
}
animate_intro() {
  if [[ -f "$DIR/sifo-ascii-fx.py" ]] && command -v python3 >/dev/null 2>&1; then
    python3 "$DIR/sifo-ascii-fx.py" "BOOTING SIFO AI WORKSPACE" || true
  else
    say "Menyiapkan ruang kerja AI lokal..." "Preparing your local AI workspace..."
  fi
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
    say "Penggunaan: sudo bash install.sh [--lang=id|--lang=en] [--skip-voice] [--skip-ollama-install] [--reinstall-ollama] [--reinstall-all] [--keep-existing]" "Usage: sudo bash install.sh [--lang=id|--lang=en] [--skip-voice] [--skip-ollama-install] [--reinstall-ollama] [--reinstall-all] [--keep-existing]"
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
      printf '%s\n' "Usage: sudo bash install.sh [--lang=id|--lang=en] [--skip-voice] [--skip-ollama-install] [--reinstall-ollama] [--reinstall-all] [--keep-existing]"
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
# Stop every known SIFO/companion systemd unit immediately after language selection.
# Ollama is stopped here too, then restarted by the normal runtime setup below.
RUN_UID="$(id -u "$RUN_USER")"
USER_RUNTIME="/run/user/$RUN_UID"
run_user_systemctl() {
  if [ "$(id -u)" -eq 0 ]; then
    runuser -u "$RUN_USER" -- env HOME="$(getent passwd "$RUN_USER" | cut -d: -f6)" XDG_RUNTIME_DIR="$USER_RUNTIME" DBUS_SESSION_BUS_ADDRESS="unix:path=$USER_RUNTIME/bus" systemctl --user "$@"
  else
    env XDG_RUNTIME_DIR="$USER_RUNTIME" DBUS_SESSION_BUS_ADDRESS="unix:path=$USER_RUNTIME/bus" systemctl --user "$@"
  fi
}
# Retire the obsolete standalone backup timer from the previous release.
# Keep any existing archives untouched; only remove SIFO-owned timer units.
APP_HOME="$(getent passwd "$RUN_USER" | cut -d: -f6)"
if [ -S "$USER_RUNTIME/bus" ]; then
  run_user_systemctl disable --now sifo-backup.timer >/dev/null 2>&1 || true
fi
runuser -u "$RUN_USER" -- rm -f \
  "$APP_HOME/.config/systemd/user/sifo-backup.timer" \
  "$APP_HOME/.config/systemd/user/sifo-backup.service"
if [ -S "$USER_RUNTIME/bus" ]; then
  run_user_systemctl daemon-reload >/dev/null 2>&1 || true
fi

stop_if_active() {
  local unit="$1" scope="$2"
  if [ "$scope" = "system" ]; then
    $SUDO systemctl cat "$unit" >/dev/null 2>&1 || return 0
    if $SUDO systemctl is-active --quiet "$unit" 2>/dev/null; then
      info "Menghentikan layanan systemd: %s" "Stopping systemd service: %s" "$unit"
      $SUDO systemctl stop "$unit"
      if $SUDO systemctl is-active --quiet "$unit" 2>/dev/null; then
        error "Layanan %s masih aktif; instalasi dibatalkan demi keamanan." "Service %s is still active; installation is aborted for safety." "$unit"
        exit 1
      fi
    fi
  else
    [ -S "$USER_RUNTIME/bus" ] || return 0
    run_user_systemctl cat "$unit" >/dev/null 2>&1 || return 0
    if run_user_systemctl is-active --quiet "$unit" 2>/dev/null; then
      info "Menghentikan layanan user systemd: %s" "Stopping user systemd service: %s" "$unit"
      run_user_systemctl stop "$unit"
      if run_user_systemctl is-active --quiet "$unit" 2>/dev/null; then
        error "Layanan user %s masih aktif; instalasi dibatalkan." "User service %s is still active; installation is aborted." "$unit"
        exit 1
      fi
    fi
  fi
}
PREVIOUSLY_ACTIVE_SYSTEM_UNITS=()
PREVIOUSLY_ACTIVE_USER_UNITS=()
PREVIOUSLY_ACTIVE_SYSTEM_LITELLM=0
PREVIOUSLY_ACTIVE_USER_LITELLM=0
remember_active_optional_units() {
  local unit
  for unit in hermes-gateway.service hermes-webui.service; do
    if $SUDO systemctl is-active --quiet "$unit" 2>/dev/null; then
      PREVIOUSLY_ACTIVE_SYSTEM_UNITS+=("$unit")
    fi
  done
  if [ -S "$USER_RUNTIME/bus" ]; then
    for unit in hermes-gateway.service hermes-webui.service; do
      if run_user_systemctl is-active --quiet "$unit" 2>/dev/null; then
        PREVIOUSLY_ACTIVE_USER_UNITS+=("$unit")
      fi
    done
  fi
  # LiteLLM active-before-install flags are used only to choose one runtime;
  # do not also restore both scopes after the selected service has started.
  if $SUDO systemctl is-active --quiet litellm.service 2>/dev/null; then
    PREVIOUSLY_ACTIVE_SYSTEM_LITELLM=1
  fi
  if [ -S "$USER_RUNTIME/bus" ] && run_user_systemctl is-active --quiet litellm.service 2>/dev/null; then
    PREVIOUSLY_ACTIVE_USER_LITELLM=1
  fi
}
restore_previously_active_optional_units() {
  local unit
  for unit in "${PREVIOUSLY_ACTIVE_SYSTEM_UNITS[@]}"; do
    if $SUDO systemctl cat "$unit" >/dev/null 2>&1 && ! $SUDO systemctl is-active --quiet "$unit" 2>/dev/null; then
      $SUDO systemctl start "$unit" || warning "Layanan existing %s sebelumnya aktif tetapi gagal dipulihkan." "Previously active service %s could not be restored." "$unit"
    fi
  done
  if [ -S "$USER_RUNTIME/bus" ]; then
    for unit in "${PREVIOUSLY_ACTIVE_USER_UNITS[@]}"; do
      if run_user_systemctl cat "$unit" >/dev/null 2>&1 && ! run_user_systemctl is-active --quiet "$unit" 2>/dev/null; then
        run_user_systemctl start "$unit" || warning "Layanan user existing %s sebelumnya aktif tetapi gagal dipulihkan." "Previously active user service %s could not be restored." "$unit"
      fi
    done
  fi
}
if command -v systemctl >/dev/null 2>&1; then
  remember_active_optional_units
  info "Menonaktifkan sementara seluruh layanan SIFO dan runtime pendamping sebelum instalasi." "Stopping all SIFO and companion runtime services before installation."
  for unit in sifo-super-chat.service sifo-litellm.service litellm.service hermes-gateway.service hermes-webui.service; do
    stop_if_active "$unit" system
  done
  if [ -S "$USER_RUNTIME/bus" ]; then
    for unit in litellm.service hermes-gateway.service hermes-webui.service; do
      stop_if_active "$unit" user
    done
  else
    info "Bus systemd user belum tersedia; tidak ada unit user yang dapat diperiksa." "The user systemd bus is unavailable; user units cannot be inspected."
  fi
  success "Semua unit SIFO/pendamping yang ditemukan sudah berhenti sebelum proses instalasi." "All discovered SIFO/companion units are stopped before installation."
fi
# The intro animation runs only after services have been stopped.
# Choose the companion-install strategy before processing optional applications.
animate_intro
# Choose companion-app behavior explicitly. Manual is the safe default:
# only components approved in their individual prompts may be installed/repaired.
if [ "$REINSTALL_ALL_SET" -eq 1 ] && [ "$REINSTALL_ALL" -eq 1 ]; then
  INSTALL_SELECTION_MODE="all"
  success "Flag --reinstall-all memilih INSTALL ALL dan memperbarui komponen existing." "--reinstall-all selects INSTALL ALL and updates existing components."
else
  printf '\n%bPERTANYAAN 1 — MODE INSTALASI KOMPONEN PENDAMPING%b\n' "$C_CYAN$C_BOLD" "$C_RESET"
  say "  1. INSTALL ALL — pasang otomatis semua komponen pendamping yang belum ada." "  1. INSTALL ALL — automatically install every missing companion component."
  say "  2. MANUAL — tanyakan setiap komponen satu per satu; hanya pilihan YA yang diproses." "  2. MANUAL — ask about each component separately; process only approved choices."
  prompt "Pilihan [1/2] (default 2): " "Choice [1/2] (default 2): "
  read -r INSTALL_MODE_ANSWER || INSTALL_MODE_ANSWER="2"
  case "$INSTALL_MODE_ANSWER" in
    1) INSTALL_SELECTION_MODE="all"; success "Mode INSTALL ALL dipilih." "INSTALL ALL mode selected." ;;
    2|"") INSTALL_SELECTION_MODE="manual"; success "Mode MANUAL dipilih; setiap komponen akan ditanyakan terpisah." "MANUAL mode selected; each component will be asked separately." ;;
    *) INSTALL_SELECTION_MODE="manual"; warning "Jawaban tidak valid; mode MANUAL dipilih demi keamanan." "Invalid choice; MANUAL mode selected for safety." ;;
  esac
fi

# Reinstalling all existing companion applications is relevant only in INSTALL ALL.
# In MANUAL mode, the per-component prompts provide the explicit approval instead.
if [ "$INSTALL_SELECTION_MODE" = "all" ]; then
  if [ "$REINSTALL_ALL_SET" -eq 1 ]; then
    if [ "$REINSTALL_ALL" -eq 1 ]; then
      success "Pembaruan semua komponen existing diaktifkan oleh flag." "Updating all existing components was enabled by the command-line flag."
    else
      success "Komponen existing dipertahankan; hanya komponen yang belum ada akan dipasang." "Existing components will be kept; only missing components will be installed."
    fi
  else
    printf '\n%bPERTANYAAN 2 — MAU INSTALL ULANG KOMPONEN EXISTING?%b\n' "$C_CYAN$C_BOLD" "$C_RESET"
    say "  1. YA  — pasang ulang/perbarui semua komponen pendamping yang sudah ada." "  1. YES — reinstall/update all existing companion components."
    say "  2. TIDAK — pertahankan semua komponen existing." "  2. NO — keep all existing components."
    prompt "Pilihan [1/2] (default 2): " "Choice [1/2] (default 2): "
    read -r REINSTALL_ALL_ANSWER || REINSTALL_ALL_ANSWER="2"
    case "$REINSTALL_ALL_ANSWER" in
      1) REINSTALL_ALL=1; success "Pembaruan semua komponen existing dipilih." "Updating all existing components selected." ;;
      2|"") REINSTALL_ALL=0; success "Komponen existing akan dipertahankan." "Existing components will be kept." ;;
      *) REINSTALL_ALL=0; warning "Jawaban tidak valid; komponen existing dipertahankan." "Invalid answer; existing components will be kept." ;;
    esac
  fi
else
  REINSTALL_ALL=0
fi


# All related system and user units were stopped immediately after language selection above.

# Existing Ollama is reused automatically; only an explicit --reinstall-ollama replaces its runtime.
# "Install latest Vulkan-only" downloads the generic Linux archive directly.
# Use the dedicated Vulkan-only archive path; never install ROCm/CUDA runtimes.
OLLAMA_ACTION="install-vulkan"
if command -v ollama >/dev/null 2>&1 || $SUDO systemctl cat ollama.service >/dev/null 2>&1; then
  if [ "$REINSTALL_OLLAMA" -eq 1 ] && [ "$SKIP_OLLAMA_INSTALL" -eq 0 ]; then
    OLLAMA_ACTION="install-vulkan"
    warning "Pembaruan Ollama Vulkan-only dipilih secara eksplisit. Paket ROCm/CUDA tidak akan diunduh." "Latest Vulkan-only Ollama update explicitly selected. ROCm/CUDA packages will not be downloaded."
  else
    OLLAMA_ACTION="keep"
    success "Binary dan model Ollama existing dipertahankan; hanya drop-in SIFO untuk Vulkan yang dipastikan aktif, tanpa unduhan ulang." "The existing Ollama runtime is preserved without changes or downloads."
  fi
elif [ "$SKIP_OLLAMA_INSTALL" -eq 1 ]; then
  error "Ollama belum terpasang dan --skip-ollama-install aktif." "Ollama is not installed while --skip-ollama-install is enabled."
  exit 2
else
  if [ "$SKIP_OLLAMA_INSTALL" -eq 1 ]; then
    OLLAMA_ACTION="skip"
  else
    OLLAMA_ACTION="install-vulkan"
    info "Ollama belum ditemukan; pemasangan otomatis memakai arsip Vulkan-only SIFO (tanpa ROCm/CUDA)." "Ollama is missing; automatic installation will use SIFO's Vulkan-only archive (no ROCm/CUDA)."
  fi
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

# Smart Detection
echo ""
step "01" "Pemindaian sistem dan deteksi komponen" "System scan and component detection"
# --reinstall-all applies only to SIFO. Ollama is reused unless --reinstall-ollama is explicit.
case "$OLLAMA_ACTION" in
  keep) success "Runtime Ollama existing dipakai; profil Vulkan SIFO akan diverifikasi dan diterapkan." "Existing Ollama runtime will be reused; the SIFO Vulkan profile will be verified and enforced." ;;
  install-vulkan) info "Hanya arsip Ollama Linux generik terbaru (Vulkan-capable) yang akan dipasang; ROCm/CUDA tidak diunduh." "Only the latest generic Vulkan-capable Ollama Linux archive will be installed; ROCm/CUDA will not be downloaded." ;;
  skip) info "Pemasangan runtime Ollama dilewati." "Ollama runtime installation skipped." ;;
  *) error "Pilihan runtime Ollama tidak valid." "Invalid Ollama runtime action."; exit 2 ;;
esac

# Execution
echo ""
step "02" "$M_DEPS" "$M_DEPS"
$SUDO apt update && $SUDO apt install -y sudo iproute2 procps ca-certificates nodejs npm python3-venv python3-pip git curl wget espeak-ng mesa-vulkan-drivers vulkan-tools libavcodec-dev libavformat-dev libavutil-dev libswscale-dev libswresample-dev libavfilter-dev libavdevice-dev pkg-config build-essential python3-dev libcap2-bin zstd 7zip

echo ""
step "03" "Runtime Ollama" "Ollama runtime"
case "$OLLAMA_ACTION" in
  keep) info "Binary dan model Ollama existing tidak diinstal ulang; profil Vulkan SIFO tetap diverifikasi." "Existing Ollama binaries and models are not reinstalled; the SIFO Vulkan profile is still verified." ;;
  install-vulkan)
    ARCH="$(dpkg --print-architecture)"
    if [ "$ARCH" != "amd64" ]; then
      error "Pemasang Vulkan-only ini saat ini menargetkan Debian/Ubuntu amd64; arsitektur terdeteksi: %s." "This Vulkan-only installer currently targets Debian/Ubuntu amd64; detected architecture: %s." "$ARCH"
      exit 1
    fi
    $SUDO systemctl stop ollama 2>/dev/null || true
    OLLAMA_CACHE_DIR="/var/cache/sifo/ollama"
    OLLAMA_ARCHIVE="$OLLAMA_CACHE_DIR/ollama-linux-amd64.tar.zst"
    OLLAMA_TMP="$(mktemp -d)"
    trap 'rm -rf "$OLLAMA_TMP"' EXIT
    $SUDO install -d -m 0755 "$OLLAMA_CACHE_DIR"
    info "Mengunduh arsip resmi generik Ollama terbaru. Arsip ROCm/CUDA tidak diminta." "Downloading the official latest generic Ollama archive. No ROCm/CUDA archive is requested."
    if ! command -v wget >/dev/null 2>&1; then
      error "GNU Wget tidak tersedia. Pasang paket wget lalu jalankan installer kembali." "GNU Wget is unavailable. Install the wget package and run the installer again."
      exit 1
    fi
    # Keep the archive outside the temporary workspace so an interrupted
    # download survives installer exit and can be resumed on the next run.
    # GNU Wget retries transient failures and -c resumes using HTTP Range.
    if ! $SUDO wget --continue --tries=0 --timeout=30 --read-timeout=60 --waitretry=5 --progress=bar:force:noscroll --directory-prefix="$OLLAMA_CACHE_DIR" https://github.com/ollama/ollama/releases/latest/download/ollama-linux-amd64.tar.zst; then
      error "Unduhan arsip Ollama gagal. Berkas parsial dipertahankan di %s; jalankan installer lagi untuk melanjutkan." "Ollama archive download failed. The partial file is preserved at %s; run the installer again to resume." "$OLLAMA_ARCHIVE"
      exit 1
    fi
    # No checksum sidecar is required; validate the downloaded archive directly with tar.
    if ! tar --zstd -tf "$OLLAMA_ARCHIVE" >/dev/null; then
      error "Arsip Ollama tidak valid atau zstd tidak dapat membacanya. Cache parsial/rusak dihapus agar unduhan berikutnya dimulai dengan aman." "The Ollama archive is invalid or cannot be read by zstd. The invalid cache is removed so the next download can restart safely."
      $SUDO rm -f "$OLLAMA_ARCHIVE"
      exit 1
    fi
    # Install the official standard Linux AMD64 archive as published.
    # The archive may include CPU runner files; they are not selected because
    # the exact user-approved Vulkan profile is written in the systemd drop-in below.
    # Keep the upstream filename unchanged and never fetch ROCm or MLX archives.
    $SUDO tar --zstd -tf "$OLLAMA_ARCHIVE" > "$OLLAMA_TMP/archive.list"
    if ! grep -Eq '(^|/)bin/ollama$' "$OLLAMA_TMP/archive.list"; then
      error "Binary bin/ollama tidak ditemukan di arsip resmi." "The official archive does not contain bin/ollama."
      exit 1
    fi
    if ! grep -Eq '(^|/)lib/ollama/llama-server$' "$OLLAMA_TMP/archive.list"; then
      error "Runner llama-server tidak ditemukan di arsip resmi." "The official archive does not contain llama-server."
      exit 1
    fi
    if ! grep -Eq '(^|/)lib/ollama/vulkan/libggml-vulkan\.so([.0-9]*)?$' "$OLLAMA_TMP/archive.list"; then
      error "Arsip resmi tidak menyediakan runner Vulkan di lib/ollama/vulkan." "The official archive does not contain the Vulkan runner under lib/ollama/vulkan."
      exit 1
    fi
    info "Memasang arsip resmi ke /usr. Runner CPU bawaan tidak dipilih; library Vulkan dipaksa." "Installing the official archive into /usr. Bundled CPU runners are not selected; the Vulkan library is forced."
    $SUDO tar --zstd -xf "$OLLAMA_ARCHIVE" -C /usr --no-same-owner
    if [ ! -x /usr/bin/ollama ] || [ ! -x /usr/lib/ollama/llama-server ] || [ ! -f /usr/lib/ollama/vulkan/libggml-vulkan.so ]; then
      error "Ekstraksi tidak lengkap: binary Ollama, llama-server, atau runner Vulkan tidak ditemukan." "Extraction incomplete: Ollama binary, llama-server, or Vulkan runner was not found."
      exit 1
    fi
    $SUDO chmod 0755 /usr/bin/ollama /usr/lib/ollama/llama-server
    # Install the exact runtime layout already proven on the target machine.
    if $SUDO test -e /usr/local/bin/ollama && ! $SUDO test -L /usr/local/bin/ollama; then
      $SUDO cp -a /usr/local/bin/ollama "/usr/local/bin/ollama.backup.$(date +%Y%m%d-%H%M%S)"
    fi
    $SUDO ln -sfn /usr/bin/ollama /usr/local/bin/ollama
    if ! $SUDO test -x /usr/local/lib/ollama/llama-server || ! $SUDO test -f /usr/local/lib/ollama/vulkan/libggml-vulkan.so; then
      if $SUDO test -e /usr/local/lib/ollama || $SUDO test -L /usr/local/lib/ollama; then
        $SUDO mv /usr/local/lib/ollama "/usr/local/lib/ollama.backup.$(date +%Y%m%d-%H%M%S)"
      fi
      $SUDO ln -s /usr/lib/ollama /usr/local/lib/ollama
    fi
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

if [ "$OLLAMA_ACTION" = "install-vulkan" ]; then
  OLLAMA_BIN="/usr/local/bin/ollama"
else
  OLLAMA_BIN="$(command -v ollama 2>/dev/null || true)"
  [ -x /usr/local/bin/ollama ] && OLLAMA_BIN="/usr/local/bin/ollama"
  [ -n "$OLLAMA_BIN" ] || OLLAMA_BIN="$(command -v ollama 2>/dev/null || true)"
fi
# Every installed service uses this single canonical executable path. If an
# existing install only provides /usr/bin/ollama, add a safe local symlink.
if [ ! -x /usr/local/bin/ollama ] && [ -x /usr/bin/ollama ]; then
  if $SUDO test -e /usr/local/bin/ollama || $SUDO test -L /usr/local/bin/ollama; then
    $SUDO mv /usr/local/bin/ollama "/usr/local/bin/ollama.backup.$(date +%Y%m%d-%H%M%S)"
  fi
  $SUDO ln -s /usr/bin/ollama /usr/local/bin/ollama
fi
if [ -x /usr/local/bin/ollama ]; then OLLAMA_BIN="/usr/local/bin/ollama"; fi
if [ -z "$OLLAMA_BIN" ] || [ ! -x "$OLLAMA_BIN" ]; then
  error "Binary Ollama tidak ditemukan setelah pemilihan runtime." "Ollama binary was not found after runtime selection."
  exit 1
fi

echo ""
step "04" "Deteksi akselerasi perangkat keras" "Hardware acceleration detection"
BACKEND_INFO="$(python3 "$DIR/sifo-vulkan-detect.py" --format shell)"
printf '%s\n' "$BACKEND_INFO"
if ! printf '%s\n' "$BACKEND_INFO" | grep -qx 'SIFO_BACKEND=vulkan'; then
  error "GPU Vulkan fisik tidak terdeteksi. Mode CPU dilarang; installer dihentikan tanpa fallback." "No physical Vulkan GPU was detected. CPU mode is forbidden; the installer stops without fallback."
  exit 1
fi
success "Hardware Vulkan terdeteksi. Backend Vulkan Ollama diaktifkan melalui OLLAMA_VULKAN=1." "Hardware Vulkan detected. Ollama's Vulkan backend is enabled through OLLAMA_VULKAN=1."
info "Konfigurasi lama dipertahankan; drop-in prioritas terakhir memaksa OLLAMA_VULKAN=1." "Existing configuration is preserved; the final-priority drop-in enforces OLLAMA_VULKAN=1."
# Verify the exact runner location used by the proven /usr/local/bin/ollama path.
if [ ! -x /usr/local/lib/ollama/llama-server ] || [ ! -f /usr/local/lib/ollama/vulkan/libggml-vulkan.so ]; then
  if [ -x /usr/lib/ollama/llama-server ] && [ -f /usr/lib/ollama/vulkan/libggml-vulkan.so ]; then
    if $SUDO test -e /usr/local/lib/ollama || $SUDO test -L /usr/local/lib/ollama; then
      $SUDO mv /usr/local/lib/ollama "/usr/local/lib/ollama.backup.$(date +%Y%m%d-%H%M%S)"
    fi
    $SUDO install -d -m 0755 /usr/local/lib
    $SUDO ln -s /usr/lib/ollama /usr/local/lib/ollama
  fi
fi
if [ ! -x /usr/local/lib/ollama/llama-server ] || [ ! -f /usr/local/lib/ollama/vulkan/libggml-vulkan.so ]; then
  error "Runner llama-server atau libggml-vulkan.so tidak ditemukan pada jalur /usr/local/lib/ollama. CPU fallback dilarang." "llama-server or libggml-vulkan.so is missing from /usr/local/lib/ollama. CPU fallback is forbidden."
  exit 1
fi

if command -v setcap >/dev/null 2>&1; then
  $SUDO setcap cap_perfmon+ep "$OLLAMA_BIN" || warning "Capability pembacaan VRAM tidak dapat diterapkan; status GPU mungkin memakai estimasi." "Could not set VRAM accounting capability; GPU scheduling may use estimates."
fi
# Apply only SIFO's backend selection in a dedicated drop-in. Preserve other
# Ollama overrides and back them up before replacing this SIFO-owned file.
if command -v systemctl >/dev/null 2>&1 && systemctl list-unit-files ollama.service >/dev/null 2>&1; then
  OLLAMA_DROPIN_DIR="/etc/systemd/system/ollama.service.d"
  OLLAMA_BACKEND_DROPIN="$OLLAMA_DROPIN_DIR/zzzzzzzz-sifo-vulkan.conf"
  OLLAMA_LEGACY_DROPIN="$OLLAMA_DROPIN_DIR/90-sifo-backend.conf"
  OLLAMA_PREVIOUS_DROPIN="$OLLAMA_DROPIN_DIR/zz-sifo-vulkan.conf"
  $SUDO install -d -m 0755 "$OLLAMA_DROPIN_DIR"
  # Final-order Vulkan guard wins over older override.conf/vendor settings.
  if $SUDO test -f "$OLLAMA_BACKEND_DROPIN" && ! $SUDO grep -q '^# Managed by SIFO:' "$OLLAMA_BACKEND_DROPIN"; then
    $SUDO cp -a "$OLLAMA_BACKEND_DROPIN" "$OLLAMA_BACKEND_DROPIN.backup.$(date +%Y%m%d-%H%M%S)"
  fi
  # Migrate the previous SIFO-owned drop-in: preserve it as a backup, but
  # remove its stale non-Vulkan settings so they cannot affect the service.
  for OLD_OLLAMA_DROPIN in "$OLLAMA_LEGACY_DROPIN" "$OLLAMA_PREVIOUS_DROPIN" "$OLLAMA_DROPIN_DIR/zzzzz-sifo-vulkan.conf" "$OLLAMA_DROPIN_DIR/zzzzzz-sifo-vulkan.conf" "$OLLAMA_DROPIN_DIR/zzzzzzz-sifo-vulkan.conf"; do
    if $SUDO test -f "$OLD_OLLAMA_DROPIN" && $SUDO grep -q '^# Managed by SIFO:' "$OLD_OLLAMA_DROPIN"; then
      $SUDO cp -a "$OLD_OLLAMA_DROPIN" "$OLD_OLLAMA_DROPIN.backup.$(date +%Y%m%d-%H%M%S)"
      $SUDO rm -f "$OLD_OLLAMA_DROPIN"
    fi
  done
  # Apply the exact Ollama Vulkan systemd profile supplied by the user.
  printf '%s\n' \
    '[Service]' \
    'Environment="OLLAMA_HOST=0.0.0.0:11434"' \
    'Environment="OLLAMA_ORIGINS=*"' \
    'Environment="OLLAMA_VULKAN=1"' \
    'Environment="OLLAMA_IGPU_ENABLE=1"' \
    'Environment="OLLAMA_FLASH_ATTENTION=1"' \
    'Environment="OLLAMA_KV_CACHE_TYPE=q4_0"' \
    'Environment="OLLAMA_CONTEXT_LENGTH=262144"' \
    'Environment="OLLAMA_MAX_LOADED_MODELS=1"' \
    'Environment="OLLAMA_NUM_PARALLEL=1"' \
    'Environment="OLLAMA_GPU_OVERHEAD=0"' \
    'Environment="OLLAMA_KEEP_ALIVE=-1"' \
    'Environment="OLLAMA_LOAD_TIMEOUT=5m"' \
    '' \
    '# Optimasi batas memori kernel (mencegah hard-freeze & memaksa paging mmap/zram halus)' \
    'MemoryHigh=3300M' \
    'MemoryMax=6500M' \
    'MemorySwapMax=6144M' \
    'OOMScoreAdjust=500' \
    | $SUDO tee "$OLLAMA_BACKEND_DROPIN" >/dev/null
  $SUDO chmod 0644 "$OLLAMA_BACKEND_DROPIN"
  $SUDO systemctl daemon-reload
  $SUDO systemctl restart ollama
  for required in "OLLAMA_HOST=0.0.0.0:11434" "OLLAMA_ORIGINS=*" "OLLAMA_VULKAN=1" "OLLAMA_IGPU_ENABLE=1" "OLLAMA_FLASH_ATTENTION=1" "OLLAMA_KV_CACHE_TYPE=q4_0" "OLLAMA_CONTEXT_LENGTH=262144" "OLLAMA_MAX_LOADED_MODELS=1" "OLLAMA_NUM_PARALLEL=1" "OLLAMA_GPU_OVERHEAD=0" "OLLAMA_KEEP_ALIVE=-1" "OLLAMA_LOAD_TIMEOUT=5m"; do
    if ! $SUDO systemctl show ollama.service -p Environment --value | grep -Fq -- "$required"; then
      error "Konfigurasi Ollama tidak sesuai profil Vulkan SIFO: %s" "Ollama configuration does not match the SIFO Vulkan profile: %s" "$required"
      exit 1
    fi
  done
  for required in "MemoryHigh=3300M" "MemoryMax=6500M" "MemorySwapMax=6144M" "OOMScoreAdjust=500"; do
    if ! $SUDO grep -Fqx "$required" "$OLLAMA_BACKEND_DROPIN"; then
      error "Batas memori systemd tidak sesuai profil Vulkan SIFO: %s" "Systemd memory limit does not match the SIFO Vulkan profile: %s" "$required"
      exit 1
    fi
  done
  success "Ollama memakai /usr/local/bin/ollama, llama-server, dan Vulkan dipaksa." "Ollama uses /usr/local/bin/ollama, llama-server, and forced Vulkan."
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
if [ ! -x "venv/bin/python3" ]; then
  python3 -m venv venv
else
  # Keep the existing virtualenv even in INSTALL ALL mode. This preserves an
  # already-installed LiteLLM runtime and avoids reinstalling healthy packages.
  info "Virtualenv yang sudah ada dipertahankan; hanya dependensi yang hilang/kedaluwarsa yang diproses." "Existing virtual environment is preserved; only missing/outdated dependencies are processed."
  python3 -m venv --upgrade venv
fi
source venv/bin/activate
pip install --upgrade pip
# pip checks installed distributions and skips packages that already satisfy requirements.
# Do not force-reinstall LiteLLM (or other healthy dependencies) in INSTALL ALL mode.
# Missing or outdated dependencies are still installed/updated by pip normally.
pip install -r requirements.txt

# Node.js powers the React + PlayCanvas interface. Build output is served by the
# same SIFO service; Django remains the authenticated API/data backend.
if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
  error "Node.js/npm tidak tersedia setelah pemasangan paket sistem." "Node.js/npm is unavailable after installing system packages."
  exit 1
fi
NODE_MAJOR="$(node -p 'Number(process.versions.node.split(".")[0])')"
if [ "$NODE_MAJOR" -lt 18 ]; then
  error "Node.js versi 18 atau lebih baru diperlukan (terdeteksi %s)." "Node.js 18 or newer is required (detected %s)." "$(node --version)"
  exit 1
fi
info "Memasang dependensi React, PlayCanvas, Express, dan Vite..." "Installing React, PlayCanvas, Express, and Vite dependencies..."
run_as_app_user npm install --prefix "$DIR/frontend" --no-audit --no-fund
info "Membangun frontend cyberpunk 3D..." "Building the cyberpunk 3D frontend..."
run_as_app_user npm run build --prefix "$DIR/frontend"
if [ ! -s "$DIR/brain_app/static/brain_app/frontend/app.js" ] || [ ! -s "$DIR/brain_app/static/brain_app/frontend/index.html" ] || [ ! -s "$DIR/brain_app/static/brain_app/frontend/scene3d.js" ]; then
  error "Build frontend Node.js gagal atau artefak tidak lengkap." "Node.js frontend build failed or its artifacts are incomplete."
  exit 1
fi
success "Frontend Node.js + React + PlayCanvas berhasil dibangun." "Node.js + React + PlayCanvas frontend built successfully."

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

# Detect a pre-existing per-user LiteLLM service before creating SIFO's system proxy.
# Prefer the user's service to avoid two processes competing for TCP/4000.
EXTERNAL_LITELLM_USER_UNIT=0
EXTERNAL_LITELLM_SYSTEM_UNIT=0
HAS_USER_LITELLM_UNIT=0
HAS_SYSTEM_LITELLM_UNIT=0
if [ -S "$USER_RUNTIME/bus" ] && run_user_systemctl cat litellm.service >/dev/null 2>&1; then
  HAS_USER_LITELLM_UNIT=1
fi
if $SUDO systemctl cat litellm.service >/dev/null 2>&1; then
  SYSTEM_LITELLM_EXEC="$($SUDO systemctl show litellm.service -p ExecStart --value 2>/dev/null || true)"
  if printf '%s' "$SYSTEM_LITELLM_EXEC" | grep -qi litellm; then
    HAS_SYSTEM_LITELLM_UNIT=1
  else
    warning "litellm.service system ditemukan tetapi ExecStart tidak mengidentifikasi LiteLLM; unit pihak ketiga tidak akan diambil alih." "A system litellm.service exists but ExecStart does not identify LiteLLM; the third-party unit will not be adopted."
  fi
fi
# Prefer the already-active instance if both system and user units exist.
# If neither was active, prefer the user's unit. Never launch SIFO's proxy in
# parallel with an existing LiteLLM service that owns the configured port.
if [ "$HAS_USER_LITELLM_UNIT" -eq 1 ] && [ "$PREVIOUSLY_ACTIVE_USER_LITELLM" -eq 1 ]; then
  EXTERNAL_LITELLM_USER_UNIT=1
elif [ "$HAS_SYSTEM_LITELLM_UNIT" -eq 1 ] && [ "$PREVIOUSLY_ACTIVE_SYSTEM_LITELLM" -eq 1 ]; then
  EXTERNAL_LITELLM_SYSTEM_UNIT=1
elif [ "$HAS_USER_LITELLM_UNIT" -eq 1 ]; then
  EXTERNAL_LITELLM_USER_UNIT=1
elif [ "$HAS_SYSTEM_LITELLM_UNIT" -eq 1 ]; then
  EXTERNAL_LITELLM_SYSTEM_UNIT=1
fi
if [ "$EXTERNAL_LITELLM_USER_UNIT" -eq 1 ]; then
  info "LiteLLM user existing dipakai; unit SIFO tidak akan dinyalakan pada port 4000." "The existing user LiteLLM unit will be reused; SIFO's proxy will not be started on port 4000."
elif [ "$EXTERNAL_LITELLM_SYSTEM_UNIT" -eq 1 ]; then
  info "LiteLLM system existing dipakai; unit proxy SIFO tidak akan dinyalakan pada port 4000." "The existing system LiteLLM unit will be reused; SIFO's proxy will not be started on port 4000."
else
  info "Tidak ada LiteLLM external unit yang terdeteksi; proxy SIFO akan mengelola port 4000." "No external LiteLLM unit was detected; SIFO's proxy will manage port 4000."
fi

# Systemd dependencies are attached only when an Ollama system unit exists.
# If Ollama is a manually managed daemon, SIFO must not add a missing Requires=
# dependency that would prevent its web service from starting.
OLLAMA_SYSTEMD_WANTS=""
OLLAMA_SYSTEMD_AFTER=""
if $SUDO systemctl cat ollama.service >/dev/null 2>&1; then
  OLLAMA_SYSTEMD_WANTS=" ollama.service"
  OLLAMA_SYSTEMD_AFTER=" ollama.service"
fi

# Create Clean Services
$SUDO tee /etc/systemd/system/sifo-litellm.service > /dev/null <<SEOF
[Unit]
Description=SIFO LiteLLM Proxy
Wants=network-online.target$OLLAMA_SYSTEMD_WANTS
After=network-online.target$OLLAMA_SYSTEMD_AFTER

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
Wants=network-online.target$OLLAMA_SYSTEMD_WANTS
After=network-online.target$OLLAMA_SYSTEMD_AFTER

[Service]
Type=simple
User=$RUN_USER
Group=$RUN_GROUP
WorkingDirectory=$DIR
EnvironmentFile=-$DIR/.env
Environment=SIFO_ALLOW_SHUTDOWN=1
Environment=NODE_ENV=production
Environment=WEB_BIND_HOST=$WEB_BIND_HOST
Environment=WEB_PORT=7779
Environment=SIFO_DJANGO_PORT=7780
ExecStartPre=$DIR/venv/bin/python3 $DIR/manage.py sifo_orchestrator recover
ExecStart=/usr/bin/node $DIR/frontend/server.mjs
Restart=on-failure
RestartSec=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
SEOF

$SUDO systemctl daemon-reload
if command -v systemd-analyze >/dev/null 2>&1; then
  if ! $SUDO systemd-analyze verify /etc/systemd/system/sifo-litellm.service /etc/systemd/system/sifo-super-chat.service; then
    error "Validasi unit systemd SIFO gagal. Perbaiki pesan systemd-analyze sebelum layanan dinyalakan." "SIFO systemd unit validation failed. Fix the systemd-analyze diagnostics before starting services."
    exit 1
  fi
  success "Sintaks kedua unit systemd SIFO lolos systemd-analyze verify." "Both SIFO systemd unit files passed systemd-analyze verify."
fi
if $SUDO systemctl cat ollama.service >/dev/null 2>&1; then
  $SUDO systemctl enable ollama
else
  warning "Ollama binary/daemon tidak memiliki unit systemd. Ollama tidak di-enable; SIFO tetap memakai endpoint lokal jika tersedia." "Ollama binary/daemon has no systemd unit. Ollama will not be enabled; SIFO will use the local endpoint when available."
fi
$SUDO systemctl enable sifo-super-chat
if [ "$EXTERNAL_LITELLM_USER_UNIT" -eq 1 ]; then
  # Reuse the existing user unit without editing its file or enablement state.
  $SUDO systemctl disable --now sifo-litellm.service 2>/dev/null || true
  run_user_systemctl start litellm.service
elif [ "$EXTERNAL_LITELLM_SYSTEM_UNIT" -eq 1 ]; then
  # Reuse the external system unit without editing its file or enablement state.
  $SUDO systemctl disable --now sifo-litellm.service 2>/dev/null || true
  $SUDO systemctl start litellm.service
else
  $SUDO systemctl enable --now sifo-litellm.service
fi
if $SUDO systemctl cat ollama.service >/dev/null 2>&1; then
  if ! $SUDO systemctl is-active --quiet ollama.service; then
    $SUDO systemctl start ollama.service
  fi
elif curl -fsS --max-time 2 http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  info "Ollama berjalan tanpa unit systemd; daemon existing dibiarkan tanpa perubahan." "Ollama is running without a systemd unit; the existing daemon is left untouched."
else
  warning "Ollama service unit tidak ada dan endpoint 11434 belum merespons. Installer tidak membuat service Ollama kedua secara otomatis." "No Ollama systemd unit exists and endpoint 11434 is not responding. The installer will not create a second Ollama service automatically."
fi
sleep 3
# Required local Ollama model set mirrors deploy/litellm_config.yaml exactly.
# Check the live Ollama server inventory (not the install user's HOME) so
# models already stored by the Ollama service are recognized and never pulled again.
OLLAMA_REQUIRED_MODELS=(
  "lfm3:latest"
  "hf.co/ReStranger/LFM3-1.7B-Claude-Code-Abliterated-GGUF:Q4_K_M"
  "lfm3-fast:latest"
  "lfm3-nothink:latest"
  "hf.co/unsloth/granite-4.0-micro-GGUF:Q3_K_S"
  "hf.co/unsloth/Qwen3-4B-Instruct-2507-GGUF:Q3_K_S"
  "hf.co/unsloth/Ministral-3-3B-Instruct-2512-GGUF:UD-IQ3_XXS"
  "nomic-embed-text:latest"
)
MISSING_OLLAMA_MODELS=()
if OLLAMA_INVENTORY="$(run_as_app_user ollama list 2>/dev/null)"; then
  for required_model in "${OLLAMA_REQUIRED_MODELS[@]}"; do
    if ! printf '%s\n' "$OLLAMA_INVENTORY" | awk 'NR > 1 {print $1}' | grep -Fqx -- "$required_model"; then
      MISSING_OLLAMA_MODELS+=("$required_model")
    fi
  done
  if [ "${#MISSING_OLLAMA_MODELS[@]}" -eq 0 ]; then
    success "Semua 8 model Ollama yang diwajibkan sudah tersedia. Tidak ada model yang diunduh ulang." "All 8 required Ollama models are present. No models will be downloaded again."
  else
    warning "Model Ollama berikut belum terpasang:" "The following required Ollama models are missing:"
    printf '  - %s\n' "${MISSING_OLLAMA_MODELS[@]}"
    prompt "Unduh hanya model yang belum ada sekarang? [y/N]: " "Download only the missing models now? [y/N]: "
    read -r DOWNLOAD_MISSING_MODELS || DOWNLOAD_MISSING_MODELS="n"
    if [[ "$DOWNLOAD_MISSING_MODELS" =~ ^[Yy]([Ee][Ss])?$ ]]; then
      for required_model in "${MISSING_OLLAMA_MODELS[@]}"; do
        info "Mengunduh model yang belum ada: %s" "Downloading missing model: %s" "$required_model"
        if run_as_app_user ollama pull "$required_model"; then
          success "Model %s berhasil tersedia." "Model %s is now available." "$required_model"
        else
          warning "Model %s gagal diunduh; instalasi SIFO tetap dilanjutkan." "Model %s could not be downloaded; SIFO installation will continue." "$required_model"
        fi
      done
    else
      warning "Unduhan model dilewati sesuai pilihan. Instalasi SIFO tetap dilanjutkan; alias LiteLLM tetap dikonfigurasi." "Model downloads were skipped as requested. SIFO installation will continue; LiteLLM aliases remain configured."
    fi
  fi
else
  warning "Daftar model Ollama tidak dapat dibaca. Tidak ada model yang dihapus atau diunduh otomatis; instalasi SIFO tetap dilanjutkan." "Could not read the Ollama model inventory. No models will be deleted or downloaded automatically; SIFO installation will continue."
fi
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

# Recover a missing/damaged operational SQLite database from its verified Git/7-Zip snapshot before Django migrations.
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_orchestrator recover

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

if [ "$EXTERNAL_LITELLM_USER_UNIT" -eq 1 ]; then
  run_user_systemctl restart litellm.service
elif [ "$EXTERNAL_LITELLM_SYSTEM_UNIT" -eq 1 ]; then
  $SUDO systemctl restart litellm.service
else
  $SUDO systemctl restart sifo-litellm.service
fi
$SUDO systemctl restart sifo-super-chat.service

# Optional companions are started only by their explicit install/repair action.
# Existing units are restored to their exact prior state below. Inactive or
# failed external units are never blindly enabled or restarted.
if [ "$INSTALL_SELECTION_MODE" = "all" ]; then
  if $SUDO systemctl cat hermes-lan-bridge.service >/dev/null 2>&1; then
    info "Hermes LAN Bridge external terdeteksi; tidak di-enable/start otomatis. Unit akan diaudit tanpa mengubah konfigurasi." "External Hermes LAN Bridge detected; it will not be enabled/started automatically. Its unit will be audited without changing its configuration."
  else
    info "Hermes LAN Bridge tidak terpasang; dilewati." "Hermes LAN Bridge is not installed; skipped."
  fi
else
  info "Mode manual: hanya layanan pendamping yang dipilih secara eksplisit yang akan dijalankan." "Manual mode: only explicitly selected companion services will be started."
fi
HTTP_STATUS="$(curl -sS -o /dev/null -w '%{http_code}' http://127.0.0.1:7779/ || true)"
if [ "$HTTP_STATUS" != "200" ] && [ "$HTTP_STATUS" != "302" ]; then
  error "Web UI belum merespons. Periksa log dengan: %s" "The web interface is not responding. Inspect logs with: %s" "$SUDO journalctl -u sifo-super-chat -n 100 --no-pager"
else
  success "SIFO Web UI merespons (HTTP %s)." "SIFO Web UI is responding (HTTP %s)." "$HTTP_STATUS"
info "Akses LAN: http://<IP-SERVER-LAN>:7779 (wajib login)." "LAN access: http://<SERVER-LAN-IP>:7779 (authentication required)."
info "Buat akun pengguna tambahan melalui /admin/ setelah login sebagai administrator." "Create additional user accounts at /admin/ after signing in as administrator."
fi

# Install service dashboards/managers, then automatically detect/start/install companion AI components.
if [ -f "$DIR/sifo-control-center.sh" ]; then
  $SUDO install -o root -g root -m 0755 "$DIR/sifo-control-center.sh" /usr/local/bin/sifo-control-center
  success "Dashboard terpasang: sifo-control-center." "Dashboard installed: sifo-control-center."
else
  warning "sifo-control-center.sh tidak ditemukan; dashboard dilewati." "sifo-control-center.sh not found; dashboard skipped."
fi
if [ -f "$DIR/sifo-ecosystem.sh" ]; then
  $SUDO install -o root -g root -m 0755 "$DIR/sifo-ecosystem.sh" /usr/local/bin/sifo-ecosystem
  success "Manager ekosistem terpasang: sifo-ecosystem." "Ecosystem manager installed: sifo-ecosystem."
else
  warning "sifo-ecosystem.sh tidak ditemukan; manager ekosistem dilewati." "sifo-ecosystem.sh not found; ecosystem manager skipped."
fi
if [ -x /usr/local/bin/sifo-ecosystem ]; then
  echo ""
  if [ "$INSTALL_SELECTION_MODE" = "all" ]; then
    info "Tahap INSTALL ALL: memasang otomatis semua aplikasi pendamping yang belum tersedia." "INSTALL ALL phase: automatically installing every missing companion app."
    if $SUDO env SIFO_ROOT="$DIR" SIFO_AUTO_INSTALL=1 SIFO_AUTO_INSTALL_ALL=1 SIFO_AUTO_REINSTALL_EXISTING="$REINSTALL_ALL" SIFO_AUTO_INSTALL_MODE=all /usr/local/bin/sifo-ecosystem auto; then
      success "Tahap INSTALL ALL selesai." "INSTALL ALL phase completed."
    else
      warning "Sebagian aplikasi pendamping gagal diproses. SIFO utama tetap terpasang." "Some companion apps could not be processed. SIFO core remains installed."
    fi
  else
    info "Tahap MANUAL: setiap aplikasi pendamping akan ditanyakan satu per satu." "MANUAL phase: each companion app will be offered one at a time."
    if $SUDO env SIFO_ROOT="$DIR" SIFO_AUTO_INSTALL=1 SIFO_AUTO_INSTALL_ALL=0 SIFO_AUTO_INSTALL_MODE=manual /usr/local/bin/sifo-ecosystem auto; then
      success "Pilihan manual selesai." "Manual choices completed."
    else
      warning "Sebagian pilihan manual gagal diproses. Pilihan komponen berikutnya tetap dapat dijalankan." "Some manual choices could not be processed. Other component choices remain available."
    fi
  fi
fi
# Restore the exact prior state of optional external units in either install
# mode. A unit that was failed/inactive before installation is not started just
# because its unit file exists; a previously active one is restored.
restore_previously_active_optional_units

report_systemd_unit() {
  local unit="$1" state enabled fragment
  $SUDO systemctl cat "$unit" >/dev/null 2>&1 || return 0
  state="$($SUDO systemctl is-active "$unit" 2>/dev/null || true)"
  enabled="$($SUDO systemctl is-enabled "$unit" 2>/dev/null || true)"
  fragment="$($SUDO systemctl show "$unit" -p FragmentPath --value 2>/dev/null || true)"
  info "systemd system: %s | state=%s | enabled=%s | file=%s" "systemd system: %s | state=%s | enabled=%s | file=%s" "$unit" "${state:-unknown}" "${enabled:-unknown}" "${fragment:-unknown}"
  if [ "$state" = "failed" ]; then
    warning "Unit %s berstatus FAILED. Tidak di-reset agar penyebabnya tidak tertutup." "Unit %s is FAILED. It was not reset so the cause remains visible." "$unit"
    info "Diagnosis: sudo systemctl status %s --no-pager" "Diagnosis: sudo systemctl status %s --no-pager" "$unit"
    info "Log: sudo journalctl -u %s -b -n 100 --no-pager" "Log: sudo journalctl -u %s -b -n 100 --no-pager" "$unit"
    $SUDO systemctl show "$unit" -p Result -p ExecMainCode -p ExecMainStatus -p ExecStart 2>/dev/null || true
  fi
  if command -v systemd-analyze >/dev/null 2>&1; then
    if ! $SUDO systemd-analyze verify "$unit" >/dev/null 2>&1; then
      warning "Validasi systemd-analyze mendeteksi masalah pada unit %s." "systemd-analyze detected an issue in unit %s." "$unit"
      $SUDO systemd-analyze verify "$unit" 2>&1 | tail -n 30 || true
    fi
  fi
}
report_user_systemd_unit() {
  local unit="$1" state enabled
  [ -S "$USER_RUNTIME/bus" ] || return 0
  run_user_systemctl cat "$unit" >/dev/null 2>&1 || return 0
  state="$(run_user_systemctl is-active "$unit" 2>/dev/null || true)"
  enabled="$(run_user_systemctl is-enabled "$unit" 2>/dev/null || true)"
  info "systemd user: %s | state=%s | enabled=%s" "systemd user: %s | state=%s | enabled=%s" "$unit" "${state:-unknown}" "${enabled:-unknown}"
  if [ "$state" = "failed" ]; then
    warning "Unit user %s berstatus FAILED; konfigurasi tidak diubah." "User unit %s is FAILED; its configuration was not changed." "$unit"
    info "Diagnosis: systemctl --user status %s --no-pager" "Diagnosis: systemctl --user status %s --no-pager" "$unit"
    info "Log: journalctl --user -u %s -b -n 100 --no-pager" "Log: journalctl --user -u %s -b -n 100 --no-pager" "$unit"
  fi
}
for audited_unit in ollama.service sifo-super-chat.service sifo-litellm.service litellm.service hermes-gateway.service hermes-webui.service hermes-lan-bridge.service; do
  report_systemd_unit "$audited_unit"
done
for audited_user_unit in litellm.service hermes-gateway.service hermes-webui.service; do
  report_user_systemd_unit "$audited_user_unit"
done

# Remove the obsolete system-wide launcher created by older SIFO installers.
LEGACY_DESKTOP="/usr/share/applications/sifo-super-chat.desktop"
if $SUDO test -f "$LEGACY_DESKTOP"; then
  $SUDO cp -a "$LEGACY_DESKTOP" "$LEGACY_DESKTOP.backup.$(date +%Y%m%d-%H%M%S)"
  $SUDO rm -f "$LEGACY_DESKTOP"
fi
# Install two freedesktop menu launchers for the actual desktop user.
if [ -f "$DIR/sifo-desktop.sh" ]; then
  APP_HOME="$(getent passwd "$RUN_USER" | cut -d: -f6)"
  APP_HOME="${APP_HOME:-$HOME}"
  run_as_app_user env HOME="$APP_HOME" SIFO_LANG="$LC" bash "$DIR/sifo-desktop.sh" install
else
  warning "sifo-desktop.sh tidak ditemukan; shortcut menu dilewati." "sifo-desktop.sh was not found; desktop launchers were skipped."
fi

printf '%b\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
success "$M_DONE" "$M_DONE"
info "Akses lokal: http://127.0.0.1:7779" "Local access: http://127.0.0.1:7779"
info "Akses LAN: http://<IP-SERVER-LAN>:7779" "LAN access: http://<SERVER-LAN-IP>:7779"
info "Kelola pengguna: http://<IP-SERVER-LAN>:7779/admin/" "Manage users: http://<SERVER-LAN-IP>:7779/admin/"
info "Untuk menghentikan SIFO dengan aman: %s" "To stop SIFO safely: %s" "bash sifo-ctl.sh stop-all"
printf '%b\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
