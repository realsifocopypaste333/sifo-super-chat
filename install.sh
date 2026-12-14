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

# Keep one EXIT handler for every temporary artifact created during setup.
OLLAMA_TMP=""
SUDOERS_TMP=""
cleanup_installer_tmp_files() {
  if [ -n "${OLLAMA_TMP:-}" ]; then rm -rf -- "$OLLAMA_TMP" 2>/dev/null || true; fi
  if [ -n "${SUDOERS_TMP:-}" ]; then rm -f -- "$SUDOERS_TMP" 2>/dev/null || true; fi
}
trap cleanup_installer_tmp_files EXIT

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUN_USER="${SUDO_USER:-${USER:-$(id -un)}}"
RUN_GROUP="$(id -gn "$RUN_USER" 2>/dev/null || id -gn)"
INSTALL_DESKTOP_DISPLAY="${DISPLAY:-}"
INSTALL_DESKTOP_WAYLAND_DISPLAY="${WAYLAND_DISPLAY:-}"
INSTALL_DESKTOP_XAUTHORITY="${XAUTHORITY:-}"
SUDO=""
[ "$(id -u)" -eq 0 ] || SUDO="sudo"
run_as_app_user() {
  if [ "$(id -un)" = "$RUN_USER" ]; then "$@"; else sudo -u "$RUN_USER" -- "$@"; fi
}
# Open only the primary SIFO React workspace. Companion WebUIs remain manual.
open_primary_sifo_web_ui() {
  local url="http://127.0.0.1:7779/"
  local -a desktop_env=()
  if [[ -z "$INSTALL_DESKTOP_DISPLAY$INSTALL_DESKTOP_WAYLAND_DISPLAY" ]]; then
    info "Sesi desktop grafis tidak ditemukan; buka SIFO Web UI secara manual: %s" "No graphical desktop session was found; open the SIFO Web UI manually: %s" "$url"
    return 0
  fi
  if ! command -v xdg-open >/dev/null 2>&1; then
    info "xdg-open tidak tersedia; buka SIFO Web UI secara manual: %s" "xdg-open is unavailable; open the SIFO Web UI manually: %s" "$url"
    return 0
  fi
  if ! curl -fsS --max-time 5 -o /dev/null "$url"; then
    warning "SIFO Web UI belum merespons; browser tidak dibuka otomatis." "SIFO Web UI is not responding; the browser was not launched automatically."
    return 0
  fi
  desktop_env+=("HOME=$APP_HOME")
  if [ -n "$INSTALL_DESKTOP_DISPLAY" ]; then desktop_env+=("DISPLAY=$INSTALL_DESKTOP_DISPLAY"); fi
  if [ -n "$INSTALL_DESKTOP_WAYLAND_DISPLAY" ]; then desktop_env+=("WAYLAND_DISPLAY=$INSTALL_DESKTOP_WAYLAND_DISPLAY"); fi
  if [ -n "$INSTALL_DESKTOP_XAUTHORITY" ]; then desktop_env+=("XAUTHORITY=$INSTALL_DESKTOP_XAUTHORITY"); fi
  if [ -d "$USER_RUNTIME" ]; then desktop_env+=("XDG_RUNTIME_DIR=$USER_RUNTIME"); fi
  if [ -S "$USER_RUNTIME/bus" ]; then desktop_env+=("DBUS_SESSION_BUS_ADDRESS=unix:path=$USER_RUNTIME/bus"); fi
  run_as_app_user env "${desktop_env[@]}" xdg-open "$url" >/dev/null 2>&1 </dev/null &
  info "Browser diarahkan hanya ke SIFO Super Chat Web UI: %s" "The browser is directed only to the SIFO Super Chat Web UI: %s" "$url"
}

cd "$DIR"
# Honor an explicit language flag even for early validation errors.
for arg in "$@"; do case "$arg" in --lang=id) LC="id" ;; --lang=en) LC="en" ;; esac; done

for arg in "$@"; do
  if [ "$arg" = "--help" ] || [ "$arg" = "-h" ]; then
    say "Penggunaan: sudo bash install.sh [--lang=id|--lang=en] [--skip-voice] [--skip-ollama-install] [--reinstall-ollama] [--reinstall-all] [--keep-existing]" "Usage: sudo bash install.sh [--lang=id|--lang=en] [--skip-voice] [--skip-ollama-install] [--reinstall-ollama] [--reinstall-all] [--keep-existing]"
    say "Pemasangan interaktif untuk Debian/Ubuntu. .env, virtualenv, dan data pengguna yang sudah ada akan dipertahankan." "Interactive setup for Debian/Ubuntu. Existing .env, virtualenv, and user data are preserved."
    say "Untuk SIFO saja: pilih bahasa, menu utama 3, lalu submenu 1 (Hanya SIFO Super Chat). Default menu utama 4; default submenu 2 (Kembali)." "For SIFO only: choose a language, select main-menu 3, then submenu 1 (SIFO Super Chat Only). Main-menu default is 4; submenu default is 2 (Back)."
    say "Alternatif langsung: sudo bash install-sifo-super-chat.sh. Mode mandiri tidak mengelola layanan Ollama, LiteLLM, Hermes, OpenCode, atau LAN Bridge yang sudah ada." "Direct alternative: sudo bash install-sifo-super-chat.sh. Standalone mode does not manage existing Ollama, LiteLLM, Hermes, OpenCode, or LAN Bridge services."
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
      printf '%s\n' "SIFO only: main-menu option 3, then submenu option 1. Main default: 4; submenu default: 2 (Back)."
      printf '%s\n' "Direct alternative: sudo bash install-sifo-super-chat.sh"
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
# Select the installation profile before stopping services or changing the host.
# Option 3 opens a dedicated submenu; the standalone path exits this installer
# immediately and delegates before any host changes.
while true; do
  printf '\n%bINSTALLATION PROFILE / PROFIL INSTALASI%b\n' "$C_CYAN$C_BOLD" "$C_RESET"
  say "  1. INSTALL ULANG SEMUA — jalankan seluruh komponen dalam installer ini: SIFO, Hermes Agent/Gateway, Hermes WebUI bawaan, Hermes WebUI modifan, OpenCode, dan LAN Bridge. Komponen existing diproses sesuai alur installer; data pengguna dipertahankan." "  1. REINSTALL ALL — run every component in this installer: SIFO, Hermes Agent/Gateway, native Hermes WebUI, modified Hermes WebUI, OpenCode, and LAN Bridge. Existing components follow the installer's flow; user data is preserved."
  say "  2. SIFO CORE TRADISIONAL (OLLAMA + LITELLM) — tetap memasang/mengelola dependensi lokal Ollama dan LiteLLM serta memakai alur cleanup pendamping lama." "  2. LEGACY SIFO CORE (OLLAMA + LITELLM) — still installs/manages local Ollama and LiteLLM dependencies and uses the legacy companion-cleanup flow."
  say "  3. PILIH INSTALASI KHUSUS SIFO SUPER CHAT — buka menu baru untuk memilih installer SIFO mandiri tanpa Ollama, LiteLLM, Hermes, OpenCode, atau LAN Bridge." "  3. SIFO SUPER CHAT STANDALONE — open a new menu to choose the standalone SIFO installer without Ollama, LiteLLM, Hermes, OpenCode, or LAN Bridge."
  say "  4. INSTALL MANUAL SATU PER SATU — gunakan alur manual saat ini; setiap komponen opsional ditawarkan terpisah dan hanya diproses jika disetujui." "  4. MANUAL ONE BY ONE — use the existing manual flow; each optional component is offered separately and processed only when approved."
  say "  5. HANYA YANG BELUM ADA — Ollama, LiteLLM, Hermes, OpenCode, Bridge, konfigurasi, model, dan service existing dipertahankan; hanya komponen yang belum ada dipasang." "  5. INSTALL MISSING ONLY — preserve existing Ollama, LiteLLM, Hermes, OpenCode, Bridge, configurations, models, and services; install only missing components."
  say "  6. BATAL — keluar sekarang tanpa menghentikan service atau mengubah sistem." "  6. CANCEL — exit now without stopping services or changing the system."
  prompt "Pilihan [1/2/3/4/5/6] (default 5): " "Choice [1/2/3/4/5/6] (default 5): "
  read -r PROFILE_ANSWER || PROFILE_ANSWER="5"
  case "$PROFILE_ANSWER" in
    1)
      INSTALL_SELECTION_MODE="all"
      success "Profil INSTALL ULANG SEMUA dipilih." "REINSTALL ALL profile selected."
      break
      ;;
    2)
      INSTALL_SELECTION_MODE="core"
      success "Profil CORE LAMA dipilih (Ollama dan LiteLLM tetap digunakan)." "LEGACY CORE profile selected (Ollama and LiteLLM remain in use)."
      break
      ;;
    3)
      printf '\n%bSIFO SUPER CHAT — PILIH MODE INSTALASI%b\n' "$C_CYAN$C_BOLD" "$C_RESET"
      say "  1. HANYA SIFO SUPER CHAT (MANDIRI) — installer khusus; tidak memasang atau mengelola Ollama, LiteLLM, Hermes, OpenCode, maupun LAN Bridge." "  1. SIFO SUPER CHAT ONLY (STANDALONE) — dedicated installer; does not install or manage Ollama, LiteLLM, Hermes, OpenCode, or LAN Bridge."
      say "  2. KEMBALI — kembali ke menu instalasi sebelumnya." "  2. BACK — return to the previous installation menu."
      prompt "Pilihan [1/2] (default 2): " "Choice [1/2] (default 2): "
      read -r STANDALONE_ANSWER || STANDALONE_ANSWER="2"
      case "$STANDALONE_ANSWER" in
        1)
          if [[ ! -f "$DIR/install-sifo-super-chat.sh" ]]; then
            error "Installer mandiri tidak ditemukan: %s. Tidak ada perubahan yang dilakukan." "Standalone installer not found: %s. No changes were made." "$DIR/install-sifo-super-chat.sh"
            exit 1
          fi
          success "Installer mandiri SIFO Super Chat dipilih. Melanjutkan ke installer khusus..." "Standalone SIFO Super Chat installer selected. Handing off to the dedicated installer..."
          standalone_args=("--lang=$LC")
          if [[ "$SKIP_VOICE_DOWNLOAD" -eq 1 ]]; then standalone_args+=("--skip-voice"); fi
          if [[ "$(id -u)" -eq 0 ]]; then
            exec bash "$DIR/install-sifo-super-chat.sh" "${standalone_args[@]}"
          else
            exec sudo bash "$DIR/install-sifo-super-chat.sh" "${standalone_args[@]}"
          fi
          ;;
        2|"")
          info "Kembali ke menu profil instalasi." "Returning to the installation profile menu."
          continue
          ;;
        *)
          warning "Pilihan submenu tidak valid; kembali ke menu profil tanpa mengubah sistem." "Invalid submenu choice; returning to the profile menu without changing the system."
          continue
          ;;
      esac
      ;;
    4|"")
      INSTALL_SELECTION_MODE="manual"
      success "Profil INSTALL MANUAL dipilih." "MANUAL INSTALL profile selected."
      break
      ;;
    5)
      INSTALL_SELECTION_MODE="skip"
      success "Profil CEK DAN SKIP KOMPONEN EXISTING dipilih." "CHECK AND SKIP EXISTING COMPONENTS profile selected."
      break
      ;;
    6)
      say "Instalasi dibatalkan. Tidak ada service yang dihentikan dan tidak ada perubahan sistem." "Installation cancelled. No services were stopped and no system changes were made."
      exit 0
      ;;
    *)
      error "Pilihan tidak valid. Instalasi dibatalkan tanpa perubahan." "Invalid choice. Installation cancelled without changes."
      exit 2
      ;;
  esac
done

# Existing companion services remain untouched during SIFO installation/update.
SIFO_INSTALLER_NO_COMPANION_AUTOSTART=0
export SIFO_INSTALLER_NO_COMPANION_AUTOSTART

# Only after a non-cancelled profile is selected may the installer repair
# its own invalid sudoers fragment. Unrelated sudoers files are never touched.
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

# Stop every known SIFO/companion systemd unit after profile selection.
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
APP_HOME="${APP_HOME:-$HOME}"
HERMES_CLI_PRESENT_BEFORE=0
if run_as_app_user env HOME="$APP_HOME" bash -lc 'command -v hermes >/dev/null 2>&1'; then
  HERMES_CLI_PRESENT_BEFORE=1
fi
SIFO_PROFILE_FILE="$APP_HOME/.config/sifo/install-profile"
run_as_app_user mkdir -p "$(dirname "$SIFO_PROFILE_FILE")"
if [ "$INSTALL_SELECTION_MODE" = "core" ]; then
  printf '%s\n' core | run_as_app_user tee "$SIFO_PROFILE_FILE" >/dev/null
  run_as_app_user rm -f "$APP_HOME/.config/sifo/start-components"
else
  run_as_app_user rm -f "$SIFO_PROFILE_FILE"
  run_as_app_user rm -f "$APP_HOME/.config/sifo/start-components"
fi
if [ -S "$USER_RUNTIME/bus" ]; then
  run_user_systemctl disable --now sifo-backup.timer >/dev/null 2>&1 || true
fi
run_as_app_user rm -f \
  "$APP_HOME/.config/systemd/user/sifo-backup.timer" \
  "$APP_HOME/.config/systemd/user/sifo-backup.service"
if [ -S "$USER_RUNTIME/bus" ]; then
  run_user_systemctl daemon-reload >/dev/null 2>&1 || true
fi


# Normalize only the known Hermes LAN Bridge unit before stopping services.
# socat exits with 143 when systemd sends SIGTERM; classify that as a clean stop.
fix_existing_hermes_bridge_unit() {
  local unit="hermes-lan-bridge.service" unit_file execstart backup
  if ! $SUDO systemctl cat "$unit" >/dev/null 2>&1; then
    return 0
  fi
  unit_file="$($SUDO systemctl show "$unit" -p FragmentPath --value 2>/dev/null || true)"
  execstart="$($SUDO systemctl show "$unit" -p ExecStart --value 2>/dev/null || true)"
  if [[ -z "$unit_file" || ! "$unit_file" = /etc/systemd/system/* || "$execstart" != *"/usr/bin/socat"* || "$execstart" != *"TCP-LISTEN:8888"* || ( "$execstart" != *"TCP:127.0.0.1:8787"* && "$execstart" != *"TCP:127.0.0.1:8987"* ) ]]; then
    info "LAN Bridge bukan unit socat SIFO 8888->8787/legacy 8987 yang dikenali; tidak diubah." "LAN Bridge is not the recognized SIFO socat 8888->8787/legacy 8987 unit; leaving it unchanged."
    return 0
  fi

  backup="${unit_file}.sifo-backup"
  if ! $SUDO test -e "$backup"; then
    $SUDO cp -a -- "$unit_file" "$backup"
  fi
  if ! $SUDO python3 - "$unit_file" <<'PY'
import pathlib
import sys

path = pathlib.Path(sys.argv[1])
lines = path.read_text().splitlines()
out = []
in_service = False
service_found = False
success_found = False

for line in lines:
    stripped = line.strip()
    if stripped.startswith("[") and stripped.endswith("]"):
        in_service = stripped == "[Service]"
        service_found = service_found or in_service
    if in_service and stripped.startswith("ExecStart="):
        line = line.replace("TCP:127.0.0.1:8987", "TCP:127.0.0.1:8787")
        stripped = line.strip()
    if in_service and stripped.startswith("SuccessExitStatus="):
        values = stripped.split("=", 1)[1].split()
        if "143" not in values:
            values.append("143")
        line = "SuccessExitStatus=" + " ".join(values)
        success_found = True
    out.append(line)

if not service_found:
    raise SystemExit("Unit tidak memiliki section [Service]; file tidak diubah.")

if not success_found:
    service_index = next(i for i, line in enumerate(out) if line.strip() == "[Service]")
    insert_at = service_index + 1
    while insert_at < len(out) and not (out[insert_at].strip().startswith("[") and out[insert_at].strip().endswith("]")):
        insert_at += 1
    out.insert(insert_at, "SuccessExitStatus=143")

path.write_text("\n".join(out) + "\n")
PY
  then
    warning "Hermes LAN Bridge gagal diperbarui; unit asli tetap dicadangkan." "Hermes LAN Bridge could not be updated; the original unit remains backed up."
    return 0
  fi
  $SUDO systemctl daemon-reload
  $SUDO systemctl reset-failed "$unit" >/dev/null 2>&1 || true
  info "Hermes LAN Bridge: SIGTERM exit 143 dikenali sebagai penghentian normal." "Hermes LAN Bridge: SIGTERM exit 143 is recognized as a normal stop."
}

# Record and stop only SIFO plus its declared companion runtimes.
# Do NOT stop unrelated operating-system services (networking, DBus, SSH, etc.).
# Print real systemd LoadState/ActiveState/SubState before and after each action.
PREVIOUSLY_ACTIVE_SYSTEM_UNITS=()
PREVIOUSLY_ACTIVE_USER_UNITS=()
PREVIOUSLY_ACTIVE_MODIFIED_WEBUI=0
PREVIOUSLY_ACTIVE_MODIFIED_WEBUI_SYSTEM=0
PREVIOUSLY_ACTIVE_MODIFIED_WEBUI_USER=0
PREVIOUSLY_ACTIVE_MODIFIED_WEBUI_PORT_ONLY=0
# Only SIFO-owned application units may be stopped for an update.
# External runtimes (Ollama, LiteLLM, Hermes, OpenCode and Bridge) are never stopped.
SYSTEMD_SYSTEM_UNITS=(
  sifo-super-chat.service
  sifo-git-orchestrator.service
  sifo-litellm.service
)
SYSTEMD_USER_UNITS=()
system_unit_state() {
  local unit="$1" state
  state="$($SUDO systemctl show "$unit" --no-pager \
    -p LoadState -p ActiveState -p SubState --value 2>/dev/null | paste -sd '/' -)"
  [ -n "$state" ] || state="not-found"
  printf '%s' "$state"
}
user_unit_state() {
  local unit="$1" state
  state="$(run_user_systemctl show "$unit" --no-pager \
    -p LoadState -p ActiveState -p SubState --value 2>/dev/null | paste -sd '/' -)"
  [ -n "$state" ] || state="not-found"
  printf '%s' "$state"
}
stop_system_unit() {
  local unit="$1" before after
  before="$(system_unit_state "$unit")"
  if [[ "$before" == not-found || "$before" == not-found/* ]]; then
    printf '  [NOT INSTALLED] system %s (%s)\n' "$unit" "$before"
    return 0
  fi
  if [[ "$before" == *"/active/"* || "$before" == active/* ]]; then
    printf '  [STOPPING]      system %s (before: %s)\n' "$unit" "$before"
    if ! $SUDO systemctl stop "$unit"; then
      after="$(system_unit_state "$unit")"
      error "Gagal menghentikan %s; status aktual: %s" "Failed to stop %s; actual state: %s" "$unit" "$after"
      return 1
    fi
  else
    printf '  [NOT ACTIVE]    system %s (before: %s)\n' "$unit" "$before"
  fi
  if [ "$unit" = "hermes-webui.service" ]; then
    printf '  [AUTOSTART PRESERVED] system %s (status enablement tidak diubah)\n' "$unit"
  fi
  after="$(system_unit_state "$unit")"
  printf '  [AFTER]         system %s (%s)\n' "$unit" "$after"
  if [[ "$after" == *"/active/"* || "$after" == active/* ]]; then
    error "Layanan %s masih aktif setelah perintah stop (status: %s)." "Service %s is still active after stop (state: %s)." "$unit" "$after"
    return 1
  fi
}
stop_user_unit() {
  local unit="$1" before after description="" execstart=""
  # opencode-web.service is a generic name: only manage the exact SIFO unit.
  if [[ "$unit" == opencode-web.service ]]; then
    description="$(run_user_systemctl show "$unit" -p Description --value 2>/dev/null || true)"
    execstart="$(run_user_systemctl show "$unit" -p ExecStart --value 2>/dev/null || true)"
    if [[ "$description" != "OpenCode Web (SIFO managed)" || "$execstart" != *opencode* || "$execstart" != *serve* ]]; then
      printf '  [PRESERVED] user %s is not the SIFO-managed OpenCode Web unit.\n' "$unit"
      return 0
    fi
  fi
  before="$(user_unit_state "$unit")"
  if [[ "$before" == not-found || "$before" == not-found/* ]]; then
    printf '  [NOT INSTALLED] user %s (%s)\n' "$unit" "$before"
    return 0
  fi
  if [[ "$before" == *"/active/"* || "$before" == active/* ]]; then
    printf '  [STOPPING]      user %s (before: %s)\n' "$unit" "$before"
    if ! run_user_systemctl stop "$unit"; then
      after="$(user_unit_state "$unit")"
      error "Gagal menghentikan user service %s; status aktual: %s" "Failed to stop user service %s; actual state: %s" "$unit" "$after"
      return 1
    fi
  else
    printf '  [NOT ACTIVE]    user %s (before: %s)\n' "$unit" "$before"
  fi
  if [ "$unit" = "hermes-webui.service" ]; then
    printf '  [AUTOSTART PRESERVED] user %s (status enablement tidak diubah)\n' "$unit"
  fi
  after="$(user_unit_state "$unit")"
  printf '  [AFTER]         user %s (%s)\n' "$unit" "$after"
  if [[ "$after" == *"/active/"* || "$after" == active/* ]]; then
    error "User service %s masih aktif setelah perintah stop (status: %s)." "User service %s is still active after stop (state: %s)." "$unit" "$after"
    return 1
  fi
}
sifo_modified_webui_healthy() {
  command -v curl >/dev/null 2>&1 || return 1
  curl -fsS --max-time 3 -o /dev/null http://127.0.0.1:8787/health
}

wait_for_sifo_modified_webui_port() {
  local attempt
  # A listening TCP socket is not enough; require the WebUI health endpoint.
  for ((attempt=0; attempt<40; attempt++)); do
    if $SUDO ss -H -ltn 2>/dev/null | grep -Eq '127\.0\.0\.1:8787[[:space:]]|0\.0\.0\.0:8787[[:space:]]|\[::1\]:8787[[:space:]]|\[::\]:8787[[:space:]]|\*:8787[[:space:]]' \
      && sifo_modified_webui_healthy; then
      return 0
    fi
    sleep 0.5
  done
  return 1
}

restore_previously_active_optional_units() {
  local unit
  for unit in "${PREVIOUSLY_ACTIVE_SYSTEM_UNITS[@]}"; do
    case "$unit" in
      hermes-gateway.service)
        if $SUDO systemctl cat "$unit" >/dev/null 2>&1 && ! $SUDO systemctl is-active --quiet "$unit" 2>/dev/null; then
          $SUDO systemctl start "$unit" || warning "Layanan existing %s sebelumnya aktif tetapi gagal dipulihkan." "Previously active service %s could not be restored." "$unit"
        fi ;;
    esac
  done
  if [ -S "$USER_RUNTIME/bus" ]; then
    for unit in "${PREVIOUSLY_ACTIVE_USER_UNITS[@]}"; do
      case "$unit" in
        hermes-gateway.service)
          if run_user_systemctl cat "$unit" >/dev/null 2>&1 && ! run_user_systemctl is-active --quiet "$unit" 2>/dev/null; then
            run_user_systemctl start "$unit" || warning "Layanan user existing %s sebelumnya aktif tetapi gagal dipulihkan." "Previously active user service %s could not be restored." "$unit"
          fi ;;
      esac
    done
  fi
}

if command -v systemctl >/dev/null 2>&1; then
  printf '\n=== STATUS SYSTEMD SEBELUM INSTALASI ===\n'
  printf 'Target hanya layanan SIFO dan runtime pendamping yang dipakai installer.\n'
  for unit in "${SYSTEMD_SYSTEM_UNITS[@]}"; do
    state="$(system_unit_state "$unit")"
    printf '  [BEFORE] system %-28s %s\n' "$unit" "$state"
    if [[ "$state" != not-found && "$state" != not-found/* && "$state" == *"/active/"* ]]; then
      PREVIOUSLY_ACTIVE_SYSTEM_UNITS+=("$unit")
    fi
  done
  if [ -S "$USER_RUNTIME/bus" ]; then
    for unit in "${SYSTEMD_USER_UNITS[@]}"; do
      state="$(user_unit_state "$unit")"
      printf '  [BEFORE] user   %-28s %s\n' "$unit" "$state"
      if [[ "$state" != not-found && "$state" != not-found/* && "$state" == *"/active/"* ]]; then
        PREVIOUSLY_ACTIVE_USER_UNITS+=("$unit")
      fi
    done
  else
    printf '  [SKIPPED] user services: bus %s tidak tersedia; tidak diklaim sudah diperiksa.\n' "$USER_RUNTIME/bus"
  fi

  # Remember whether the SIFO-modified WebUI (the target of the socat LAN
  # forwarder on 127.0.0.1:8787) was running before companion units are stopped.
  # Restore only that WebUI when previously active; never enable boot autostart.
  if command -v ss >/dev/null 2>&1 && ss -H -ltn 2>/dev/null | grep -Eq '[:.]8787[[:space:]]'; then
    PREVIOUSLY_ACTIVE_MODIFIED_WEBUI=1
  fi
  for unit in "${PREVIOUSLY_ACTIVE_SYSTEM_UNITS[@]}"; do
    if [ "$unit" = "hermes-webui.service" ]; then
      PREVIOUSLY_ACTIVE_MODIFIED_WEBUI=1
      PREVIOUSLY_ACTIVE_MODIFIED_WEBUI_SYSTEM=1
    fi
  done
  for unit in "${PREVIOUSLY_ACTIVE_USER_UNITS[@]}"; do
    if [ "$unit" = "hermes-webui.service" ]; then
      PREVIOUSLY_ACTIVE_MODIFIED_WEBUI=1
      PREVIOUSLY_ACTIVE_MODIFIED_WEBUI_USER=1
    fi
  done
  if [ "$PREVIOUSLY_ACTIVE_MODIFIED_WEBUI" -eq 1 ] \
    && [ "$PREVIOUSLY_ACTIVE_MODIFIED_WEBUI_SYSTEM" -eq 0 ] \
    && [ "$PREVIOUSLY_ACTIVE_MODIFIED_WEBUI_USER" -eq 0 ]; then
    PREVIOUSLY_ACTIVE_MODIFIED_WEBUI_PORT_ONLY=1
  fi

  printf '\n=== MENGHENTIKAN LAYANAN TERKAIT SIFO ===\n'
  # Stop every discovered unit in both scopes; unknown OS services are untouched.
  # Reinstall-all/core may stop companion services. Manual and skip profiles
  # must not interrupt components the user may choose to leave untouched.
  if [ "$INSTALL_SELECTION_MODE" = "all" ]; then fix_existing_hermes_bridge_unit; fi
  for unit in "${SYSTEMD_SYSTEM_UNITS[@]}"; do
    case "$INSTALL_SELECTION_MODE:$unit" in
      manual:hermes-gateway.service|manual:hermes-webui.service|manual:hermes-lan-bridge.service|skip:hermes-gateway.service|skip:hermes-webui.service|skip:hermes-lan-bridge.service) continue ;;
    esac
    stop_system_unit "$unit" || exit 1
  done
  if [ -S "$USER_RUNTIME/bus" ]; then
    for unit in "${SYSTEMD_USER_UNITS[@]}"; do
      case "$INSTALL_SELECTION_MODE:$unit" in
        manual:hermes-webui.service|manual:hermes-gateway.service|skip:hermes-webui.service|skip:hermes-gateway.service) continue ;;
      esac
      stop_user_unit "$unit" || exit 1
    done
  fi
  printf '\n=== STATUS SYSTEMD SETELAH STOP ===\n'
  for unit in "${SYSTEMD_SYSTEM_UNITS[@]}"; do
    printf '  [FINAL] system %-28s %s\n' "$unit" "$(system_unit_state "$unit")"
  done
  if [ -S "$USER_RUNTIME/bus" ]; then
    for unit in "${SYSTEMD_USER_UNITS[@]}"; do
      printf '  [FINAL] user   %-28s %s\n' "$unit" "$(user_unit_state "$unit")"
    done
  fi
  success "Pemeriksaan status systemd selesai. Status di atas berasal langsung dari systemctl show." "Systemd status checks completed. The states above are read directly from systemctl show."
fi
# SIFO-only cleanup: disable/remove only positively identified companion units.
# Keep ~/.hermes, Hermes credentials, model data, and unrelated global binaries intact.
cleanup_companion_integrations_for_core() {
  [ "$INSTALL_SELECTION_MODE" = "core" ] || return 0
  info "Komponen pendamping existing dipertahankan; tidak ada Hermes/OpenCode/Bridge yang dihapus atau dinonaktifkan." "Existing companion components are preserved; Hermes/OpenCode/Bridge are not removed or disabled."
  return 0
  local unit fragment execstart opid opcmd opid_file
  info "Membersihkan integrasi service pendamping yang dikenali; data pribadi dan binary global tidak dihapus." "Removing recognized companion service integrations; personal data and global binaries are preserved."
  # Use Hermes' own supported uninstaller: it removes the agent installation
  # while preserving ~/.hermes data/config (never pass --full or --data).
  if run_as_app_user env HOME="$APP_HOME" bash -lc 'command -v hermes >/dev/null 2>&1'; then
    if run_as_app_user env HOME="$APP_HOME" bash -lc 'hermes uninstall --yes'; then
      success "Hermes Agent dihapus dengan uninstaller resmi; data ~/.hermes dipertahankan." "Hermes Agent removed with its official uninstaller; ~/.hermes data is preserved."
    else
      warning "Uninstaller Hermes gagal atau instalasi dikelola package manager; binary tidak dihapus paksa." "Hermes uninstaller failed or the install is package-managed; the binary is not force-removed."
    fi
  fi

  # Remove only a clean checkout of the exact upstream modified-WebUI project.
  # Preserve local edits, forks, and directories whose remote cannot be verified.
  local candidate remote dirty
  for candidate in "$APP_HOME/hermes-webui" "$APP_HOME/src/hermes-webui" "$APP_HOME/project/hermes-webui" "$APP_HOME/.hermes/hermes-webui" "$DIR/hermes-webui"; do
    [ -d "$candidate/.git" ] || continue
    remote="$(git -C "$candidate" remote get-url origin 2>/dev/null || true)"
    case "$remote" in
      https://github.com/nesquena/hermes-webui.git|git@github.com:nesquena/hermes-webui.git) ;;
      *) continue ;;
    esac
    dirty="$(git -C "$candidate" status --porcelain --untracked-files=normal 2>/dev/null || true)"
    if [ -z "$dirty" ]; then
      run_as_app_user rm -rf -- "$candidate"
      success "Checkout Hermes WebUI upstream yang bersih dihapus: %s" "Removed clean upstream Hermes WebUI checkout: %s" "$candidate"
    else
      warning "Checkout Hermes WebUI memiliki perubahan lokal; dipertahankan: %s" "Hermes WebUI checkout has local changes; preserving: %s" "$candidate"
    fi
  done
  for unit in hermes-lan-bridge.service hermes-webui.service hermes-gateway.service; do
    if $SUDO systemctl cat "$unit" >/dev/null 2>&1; then
      fragment="$($SUDO systemctl show "$unit" -p FragmentPath --value 2>/dev/null || true)"
      execstart="$($SUDO systemctl show "$unit" -p ExecStart --value 2>/dev/null || true)"
      case "$unit" in
        hermes-lan-bridge.service) [[ "$execstart" == *"/usr/bin/socat"* && "$execstart" == *"TCP-LISTEN:8888"* && "$execstart" == *"TCP:127.0.0.1:8787"* ]] || continue ;;
        hermes-webui.service) [[ "$execstart" == *"hermes-webui"* || "$execstart" == *"/ctl.sh"* ]] || continue ;;
        hermes-gateway.service) [[ "$execstart" == *"hermes"* && "$execstart" == *"gateway"* ]] || continue ;;
      esac
      $SUDO systemctl disable --now "$unit" >/dev/null 2>&1 || true
      if [[ "$fragment" == /etc/systemd/system/* ]]; then
        $SUDO rm -f -- "$fragment"
        success "Integrasi system service dilepas: %s" "Removed system service integration: %s" "$unit"
      else
        warning "Unit %s berada di luar /etc/systemd/system; hanya dinonaktifkan." "Unit %s is outside /etc/systemd/system; it was only disabled." "$unit"
      fi
    fi
  done
  if [ -S "$USER_RUNTIME/bus" ]; then
    for unit in hermes-webui.service hermes-gateway.service; do
      if run_user_systemctl cat "$unit" >/dev/null 2>&1; then
        fragment="$(run_user_systemctl show "$unit" -p FragmentPath --value 2>/dev/null || true)"
        execstart="$(run_user_systemctl show "$unit" -p ExecStart --value 2>/dev/null || true)"
        case "$unit" in
          hermes-webui.service) [[ "$execstart" == *"hermes-webui"* || "$execstart" == *"/ctl.sh"* ]] || continue ;;
          hermes-gateway.service) [[ "$execstart" == *"hermes"* && "$execstart" == *"gateway"* ]] || continue ;;
        esac
        run_user_systemctl disable --now "$unit" >/dev/null 2>&1 || true
        if [[ "$fragment" == "$APP_HOME/.config/systemd/user/"* ]]; then
          rm -f -- "$fragment"
          success "Integrasi user service dilepas: %s" "Removed user service integration: %s" "$unit"
        else
          warning "User unit %s berada di luar direktori unit pengguna; hanya dinonaktifkan." "User unit %s is outside the user's unit directory; it was only disabled." "$unit"
        fi
      fi
    done
    run_user_systemctl daemon-reload >/dev/null 2>&1 || true
  else
    # No user bus is available (for example, a headless install). Still remove
    # only positively identified SIFO-created unit files in this user's own
    # systemd directory, so they cannot reappear at the next login.
    local offline_unit offline_fragment offline_exec offline_wants
    for offline_unit in hermes-webui.service hermes-gateway.service; do
      offline_fragment="$APP_HOME/.config/systemd/user/$offline_unit"
      [ -f "$offline_fragment" ] && [ ! -L "$offline_fragment" ] || continue
      offline_exec="$(grep -E '^ExecStart=' "$offline_fragment" 2>/dev/null | head -n 1 || true)"
      case "$offline_unit" in
        hermes-webui.service) [[ "$offline_exec" == *"hermes-webui"* || "$offline_exec" == *"/ctl.sh"* ]] || continue ;;
        hermes-gateway.service) [[ "$offline_exec" == *"hermes"* && "$offline_exec" == *"gateway"* ]] || continue ;;
      esac
      offline_wants="$APP_HOME/.config/systemd/user/default.target.wants/$offline_unit"
      run_as_app_user rm -f -- "$offline_wants" "$offline_fragment"
      success "File unit user SIFO yang terverifikasi dihapus saat user bus tidak tersedia: %s" "Verified SIFO user unit file removed while the user bus was unavailable: %s" "$offline_unit"
    done
    info "User systemd bus tidak tersedia; file unit SIFO yang dikenali dibersihkan, tetapi status runtime user tidak dapat diperiksa." "User systemd bus is unavailable; recognized SIFO unit files were cleaned, but the user's runtime state could not be checked."
  fi
  # Remove a user-local OpenCode CLI installed in the standard SIFO-supported
  # locations. Preserve package-managed/global binaries and all OpenCode data.
  local opencode_bin opencode_real
  opencode_bin="$(run_as_app_user bash -lc 'command -v opencode 2>/dev/null || true' 2>/dev/null || true)"
  if [[ "$opencode_bin" == "$APP_HOME/.opencode/bin/opencode" || "$opencode_bin" == "$APP_HOME/.local/bin/opencode" ]]; then
    opencode_real="$(readlink -f -- "$opencode_bin" 2>/dev/null || true)"
    case "$opencode_real" in
      "$APP_HOME/.opencode/bin/opencode")
        run_as_app_user rm -f -- "$opencode_real" "$opencode_bin"
        success "OpenCode CLI user-local dihapus; konfigurasi dan data OpenCode dipertahankan." "User-local OpenCode CLI removed; OpenCode configuration and data are preserved." ;;
      *)
        # A user-local launcher is removed without touching its package-owned target.
        if [[ "$opencode_bin" == "$APP_HOME/.local/bin/opencode" && -L "$opencode_bin" ]]; then
          run_as_app_user rm -f -- "$opencode_bin"
          success "Shortcut OpenCode user-local dilepas; binary package/global dipertahankan." "User-local OpenCode launcher removed; package/global binary preserved."
        elif [[ "$opencode_bin" == "$APP_HOME/.local/bin/opencode" && -f "$opencode_bin" ]]; then
          run_as_app_user rm -f -- "$opencode_bin"
          success "Binary OpenCode user-local dihapus; data OpenCode dipertahankan." "User-local OpenCode binary removed; OpenCode data is preserved."
        else
          warning "OpenCode CLI tidak dapat diverifikasi sebagai instalasi user-local; binary dipertahankan." "OpenCode CLI could not be verified as a user-local install; preserving the binary."
        fi ;;
    esac
  fi

  # Stop only the OpenCode Web process recorded by SIFO's own manager.
  opid_file="$APP_HOME/.local/state/sifo/opencode-web.pid"
  if [ -r "$opid_file" ]; then
    opid="$(cat "$opid_file" 2>/dev/null || true)"
    if [[ "$opid" =~ ^[0-9]+$ ]] && kill -0 "$opid" 2>/dev/null; then
      opcmd="$(ps -p "$opid" -o args= 2>/dev/null || true)"
      if [[ "$opcmd" == *opencode* && ( "$opcmd" == *serve* || "$opcmd" == *web* ) ]]; then kill "$opid" 2>/dev/null || true; fi
    fi
    rm -f -- "$opid_file"
  fi
  $SUDO systemctl daemon-reload >/dev/null 2>&1 || true
  success "Profil SIFO-only aktif: Hermes/OpenCode/Bridge tidak dijalankan; data pengguna dipertahankan." "SIFO-only profile active: Hermes/OpenCode/Bridge are not run; user data is preserved."
}
cleanup_companion_integrations_for_core

# The intro animation runs only after services have been stopped.
# Choose the companion-install strategy before processing optional applications.
animate_intro
# Profile was selected immediately after the language prompt.
# Reinstalling all existing companion applications is relevant only in INSTALL ALL.
# In MANUAL mode, the per-component prompts provide the explicit approval instead.
if [ "$INSTALL_SELECTION_MODE" = "all" ]; then
  # Option 1 means exactly that: refresh every installed companion component.
  # --keep-existing remains an explicit command-line override.
  if [ "$REINSTALL_ALL_SET" -eq 0 ]; then REINSTALL_ALL=1; fi
  success "Semua komponen existing akan dipasang ulang/diperbarui." "All existing components will be reinstalled/updated."
elif [ "$INSTALL_SELECTION_MODE" = "skip" ]; then
  REINSTALL_ALL=0
  success "Komponen pendamping yang sudah ada akan dilewati; hanya yang belum ada dipasang." "Existing companion components will be skipped; only missing ones will be installed."
else
  REINSTALL_ALL=0
fi
if [ "$INSTALL_SELECTION_MODE" = "core" ]; then REINSTALL_ALL=0; fi
INSTALL_LAN_BRIDGE=0
if [ "$INSTALL_SELECTION_MODE" = "manual" ]; then
  printf '\\n%bKOMPONEN OPSIONAL: LAN BRIDGE%b\\n' "$C_CYAN$C_BOLD" "$C_RESET"
  say "LAN Bridge meneruskan port 8888 ke WebUI modifan pada 8787 untuk akses LAN. Pilih YA hanya jika WebUI modifan dipasang dan kamu memang memerlukan akses LAN." "LAN Bridge forwards port 8888 to the modified WebUI on 8787 for LAN access. Choose YES only if the modified WebUI is installed and LAN access is required."
  prompt "Pasang/aktifkan LAN Bridge? [y/N]: " "Install/enable LAN Bridge? [y/N]: "
  read -r BRIDGE_ANSWER || BRIDGE_ANSWER="n"
  [[ "$BRIDGE_ANSWER" =~ ^[Yy]$ ]] && INSTALL_LAN_BRIDGE=1
fi

# All related system and user units were stopped after the profile selection above.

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
$SUDO apt update && $SUDO apt install -y sudo iproute2 procps ca-certificates nodejs npm python3-venv python3-pip git curl wget espeak-ng mesa-vulkan-drivers vulkan-tools libavcodec-dev libavformat-dev libavutil-dev libswscale-dev libswresample-dev libavfilter-dev libavdevice-dev pkg-config build-essential python3-dev libcap2-bin zstd 7zip socat

# yt-dlp's current YouTube extractor needs an external JavaScript runtime.
# Deno is the recommended runtime and is installed system-wide so the
# systemd SIFO service can find it (not only an interactive user's shell).
DENO_VERSION=""
if [ -x /usr/local/bin/deno ]; then
  DENO_VERSION="$(/usr/local/bin/deno --version 2>/dev/null | awk '$1 == "deno" { print $2; exit }')"
fi
if [ ! -x /usr/local/bin/deno ] || ! dpkg --compare-versions "${DENO_VERSION:-0}" ge 2.3.0; then
  DENO_INSTALLER="$(mktemp)"
  if ! curl -fsSL https://deno.land/install.sh -o "$DENO_INSTALLER"; then
    rm -f "$DENO_INSTALLER"
    error "Unduhan installer Deno gagal; runtime JavaScript yang diperlukan yt-dlp tidak tersedia." "Could not download the Deno installer; the JavaScript runtime required by yt-dlp is unavailable."
    exit 1
  fi
  if ! $SUDO env DENO_INSTALL=/usr/local sh "$DENO_INSTALLER"; then
    rm -f "$DENO_INSTALLER"
    error "Pemasangan Deno gagal; yt-dlp tidak dapat memakai runtime JavaScript yang diperlukan YouTube." "Deno installation failed; yt-dlp cannot use the JavaScript runtime required by YouTube."
    exit 1
  fi
  rm -f "$DENO_INSTALLER"
fi
if [ ! -x /usr/local/bin/deno ]; then
  error "Deno tidak ditemukan di PATH systemd setelah instalasi." "Deno was not found in systemd's PATH after installation."
  exit 1
fi
info "Runtime Deno tersedia untuk yt-dlp dan dukungan tantangan JavaScript YouTube." "Deno runtime is available for yt-dlp and YouTube JavaScript challenge support."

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
# Do not create/replace symlinks for an existing Ollama installation.
if [ -z "$OLLAMA_BIN" ] || [ ! -x "$OLLAMA_BIN" ]; then
  error "Binary Ollama tidak ditemukan setelah pemilihan runtime." "Ollama binary was not found after runtime selection."
  exit 1
fi

if [ "$OLLAMA_ACTION" = "install-vulkan" ]; then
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
if [ "$OLLAMA_ACTION" = "install-vulkan" ] && command -v systemctl >/dev/null 2>&1 && systemctl list-unit-files ollama.service >/dev/null 2>&1; then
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
    "SIFO_DJANGO_BIND_HOST",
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
    "SIFO_DJANGO_BIND_HOST=0.0.0.0",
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
    LAN_TCP_PORTS=(7779 7780 11434 4000 8787 8888 49374)
    for lan_port in "${LAN_TCP_PORTS[@]}"; do
      $SUDO ufw allow from "$LAN_CIDR" to any port "$lan_port" proto tcp
    done
    success "Firewall UFW: semua port layanan SIFO diizinkan hanya dari %s." "UFW firewall: all SIFO service ports are allowed only from %s." "$LAN_CIDR"
  else
    warning "UFW tidak aktif. Binding tetap 0.0.0.0; periksa firewall untuk TCP 7779, 7780, 11434, 4000, 8787, 8888, dan 49374." "UFW is not active. Services still bind to 0.0.0.0; check firewall for TCP ports 7779, 7780, 11434, 4000, 8787, 8888, and 49374."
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
# Use exactly one Python environment for SIFO and its bundled LiteLLM proxy.
# Create it only when missing; otherwise upgrade its interpreter metadata in place.
# Run every venv/pip operation as the application user so packages remain writable
# by the same account that owns and runs the systemd services.
if ! run_as_app_user test -x "$DIR/venv/bin/python3"; then
  if [ -e "$DIR/venv" ]; then
    error "Direktori venv sudah ada tetapi Python-nya tidak valid. Tidak akan membuat environment kedua atau menghapus data: %s" "The venv directory exists but its Python executable is invalid. Refusing to create a second environment or delete data: %s" "$DIR/venv"
    exit 1
  fi
  run_as_app_user python3 -m venv "$DIR/venv"
else
  info "Memakai virtualenv SIFO yang sudah ada; tidak membuat environment baru." "Reusing the existing SIFO virtual environment; no new environment will be created."
  # Earlier installer versions ran pip as root. Repair ownership only inside
  # this SIFO-owned venv so the application account can safely maintain it.
  if [ "$(id -u)" -eq 0 ] && [ -d "$DIR/venv" ] && [ ! -L "$DIR/venv" ]; then
    chown -R "$RUN_USER:$RUN_GROUP" "$DIR/venv"
  fi
  run_as_app_user python3 -m venv --upgrade "$DIR/venv"
fi
# Do not upgrade/reinstall pip on every installer run. Bootstrap it only if missing.
if ! run_as_app_user "$DIR/venv/bin/python3" -m pip --version >/dev/null 2>&1; then
  run_as_app_user "$DIR/venv/bin/python3" -m ensurepip --upgrade
fi
# pip keeps every installed distribution that already satisfies requirements.
run_as_app_user "$DIR/venv/bin/python3" -m pip install -r "$DIR/requirements.txt"

# Guard critical runtime imports explicitly. The HTML reader is imported while
# Django loads brain_app.views, so a missing readability-lxml package prevents
# the entire SIFO Web UI service from starting. Repair it in the same venv used
# by systemd, then fail installation clearly if the import still is unavailable.
if ! run_as_app_user "$DIR/venv/bin/python3" -c "from readability import Document" >/dev/null 2>&1; then
  warning "Modul readability belum tersedia; memasang ulang paket readability-lxml pada virtualenv SIFO." "The readability module is missing; reinstalling readability-lxml into the SIFO virtual environment."
  run_as_app_user "$DIR/venv/bin/python3" -m pip install --upgrade "readability-lxml>=0.8.1"
fi
if ! run_as_app_user "$DIR/venv/bin/python3" -c "from readability import Document" >/dev/null 2>&1; then
  error "Modul readability tetap tidak dapat diimpor. Instalasi dihentikan sebelum service SIFO direstart; periksa koneksi dan log pip." "The readability module still cannot be imported. Installation is stopping before restarting SIFO; inspect connectivity and pip logs."
  exit 1
fi
if ! run_as_app_user test -x "$DIR/venv/bin/litellm"; then
  error "LiteLLM tidak ditemukan di virtualenv utama SIFO setelah instalasi dependensi." "LiteLLM is missing from the primary SIFO virtual environment after dependency installation."
  exit 1
fi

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
$SUDO systemctl stop sifo-super-chat.service sifo-git-orchestrator.service sifo-litellm.service 2>/dev/null || true
sleep 1

# Back up existing SIFO-owned unit files before replacing them.
for unit in sifo-litellm.service sifo-super-chat.service sifo-git-orchestrator.service; do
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
printf '%s ALL=(root) NOPASSWD: /usr/local/sbin/sifo-system-stop\n' "$RUN_USER" > "$SUDOERS_TMP"
chmod 0440 "$SUDOERS_TMP"
# Validate the candidate before replacing any working sudoers configuration.
if ! $SUDO visudo -cf "$SUDOERS_TMP" >/dev/null; then
  error "Aturan sudoers SIFO yang diajukan tidak valid. Konfigurasi sebelumnya tetap dipertahankan." "The proposed SIFO sudoers rule is invalid. The existing configuration has been preserved."
  exit 1
fi
$SUDO install -o root -g root -m 0440 "$SUDOERS_TMP" "$SUDOERS_FILE"
rm -f "$SUDOERS_TMP"
SUDOERS_TMP=""

# Preserve any existing system/user LiteLLM service and its configuration.
LEGACY_SYSTEM_LITELLM_EXECSTART="$($SUDO systemctl show litellm.service -p ExecStart --value 2>/dev/null || true)"
EXISTING_LITELLM=0
LITELLM_SYSTEM_DEPENDENCY="sifo-litellm.service"
if $SUDO systemctl cat litellm.service >/dev/null 2>&1 && [[ "$LEGACY_SYSTEM_LITELLM_EXECSTART" == *litellm* ]]; then
  EXISTING_LITELLM=1
  LITELLM_SYSTEM_DEPENDENCY="litellm.service"
fi
LEGACY_USER_LITELLM_FILE="$APP_HOME/.config/systemd/user/litellm.service"
if [ -e "$LEGACY_USER_LITELLM_FILE" ] || [ -L "$LEGACY_USER_LITELLM_FILE" ]; then
  EXISTING_LITELLM=1
  LITELLM_SYSTEM_DEPENDENCY=""
fi
if [ "$EXISTING_LITELLM" -eq 1 ]; then
  info "LiteLLM existing dipertahankan; tidak dihentikan, dinonaktifkan, atau ditimpa." "Existing LiteLLM is preserved; it is not stopped, disabled, or overwritten."
fi

# Create Clean Services
LITELLM_CONFIG_PATH="${SIFO_LITELLM_CONFIG:-$DIR/deploy/litellm_config.yaml}"
if [ ! -s "$LITELLM_CONFIG_PATH" ]; then
  error "Konfigurasi LiteLLM tidak ditemukan: %s" "LiteLLM config was not found: %s" "$LITELLM_CONFIG_PATH"
  exit 1
fi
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
ExecStart=$DIR/venv/bin/litellm --config $LITELLM_CONFIG_PATH --host 0.0.0.0 --port 4000
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
SEOF

$SUDO tee /etc/systemd/system/sifo-super-chat.service > /dev/null <<SEOF
[Unit]
Description=SIFO Super Chat AI
After=network.target $LITELLM_SYSTEM_DEPENDENCY sifo-git-orchestrator.service
Requires=$LITELLM_SYSTEM_DEPENDENCY sifo-git-orchestrator.service
PropagatesStopTo=sifo-git-orchestrator.service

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
Environment=SIFO_DJANGO_BIND_HOST=0.0.0.0
ExecStartPre=$DIR/venv/bin/python3 $DIR/manage.py sifo_orchestrator recover
ExecStart=/usr/bin/node $DIR/frontend/server.mjs
Restart=on-failure
RestartSec=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
SEOF

$SUDO tee /etc/systemd/system/sifo-git-orchestrator.service > /dev/null <<SEOF
[Unit]
Description=SIFO Three-Store Git and SQLite Orchestrator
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
SEOF

$SUDO systemctl daemon-reload
$SUDO systemctl enable sifo-git-orchestrator sifo-super-chat
# Existing Ollama is never enabled, started, stopped, or restarted by an app update.
if [ "$EXISTING_LITELLM" -eq 0 ]; then
  $SUDO systemctl enable --now sifo-litellm.service
else
  $SUDO systemctl disable --now sifo-litellm.service >/dev/null 2>&1 || true
fi
sleep 3
# Required runtime models for deploy/litellm_config.yaml and SIFO embeddings.
# Download unique model payloads only. The two LFM3 variants are local Ollama tags
# created with "ollama cp" from lfm3:latest, so clean installs download LFM3 once.
if [[ "${SIFO_LIQUIDAI_ONLY:-0}" == "1" ]]; then
  # Dedicated lightweight installer: exactly one Ollama payload, no aliases.
  OLLAMA_REQUIRED_PULL_MODELS=("lfm3:latest")
  OLLAMA_REQUIRED_ALIASES=()
else
  OLLAMA_REQUIRED_PULL_MODELS=(
    "lfm3:latest"
    "hf.co/ReStranger/LFM3-1.7B-Claude-Code-Abliterated-GGUF:Q4_K_M"
    "hf.co/unsloth/granite-4.0-micro-GGUF:Q3_K_S"
    "hf.co/unsloth/Qwen3-4B-Instruct-2507-GGUF:Q3_K_S"
    "hf.co/unsloth/Ministral-3-3B-Instruct-2512-GGUF:UD-IQ3_XXS"
    "nomic-embed-text:latest"
  )
  OLLAMA_REQUIRED_ALIASES=(
    "lfm3-fast:latest"
    "lfm3-nothink:latest"
  )
fi
OLLAMA_MODEL_FAILURES=()

ollama_model_exists() {
  run_as_app_user ollama show "$1" >/dev/null 2>&1
}

for required_model in "${OLLAMA_REQUIRED_PULL_MODELS[@]}"; do
  if ollama_model_exists "$required_model"; then
    success "Model sudah tersedia; dilewati: %s" "Model already exists; skipping: %s" "$required_model"
    continue
  fi

  info "Mengunduh model wajib melalui Ollama: %s" "Pulling required model through Ollama: %s" "$required_model"
  if run_as_app_user ollama pull "$required_model"; then
    success "Model berhasil dipasang: %s" "Model installed: %s" "$required_model"
  else
    warning "Model wajib gagal diunduh: %s" "Required model pull failed: %s" "$required_model"
    OLLAMA_MODEL_FAILURES+=("$required_model")
  fi
done

# Ensure both LFM3 variant names are true aliases of the single lfm3:latest payload.
# Compare Ollama model IDs (manifest digests): identical IDs mean the tag already
# points to the same model and must be skipped. Replace only mismatched alias tags.
ollama_model_id() {
  local requested_model="$1"
  local inventory
  inventory="$(run_as_app_user ollama list 2>/dev/null)" || return 0
  printf '%s\n' "$inventory" |
    awk -v requested_model="$requested_model" 'NR > 1 && $1 == requested_model { print $2; exit }'
}

OLLAMA_BASE_MODEL_ID="$(ollama_model_id "lfm3:latest")"
if [ -z "$OLLAMA_BASE_MODEL_ID" ]; then
  OLLAMA_MODEL_FAILURES+=("lfm3:latest (could not verify local model ID)")
else
  for alias_model in "${OLLAMA_REQUIRED_ALIASES[@]}"; do
    ALIAS_MODEL_ID="$(ollama_model_id "$alias_model")"

    if [ "$ALIAS_MODEL_ID" = "$OLLAMA_BASE_MODEL_ID" ]; then
      success "Alias sudah mengarah ke bobot lfm3:latest; dilewati: %s" "Alias already points to lfm3:latest weights; skipping: %s" "$alias_model"
      continue
    fi

    # Do not overwrite an existing tag if Ollama's inventory could not verify it.
    if [ -z "$ALIAS_MODEL_ID" ] && ollama_model_exists "$alias_model"; then
      warning "ID alias %s tidak dapat diverifikasi; tag existing dipertahankan." "Could not verify alias ID for %s; preserving the existing tag." "$alias_model"
      OLLAMA_MODEL_FAILURES+=("$alias_model (could not verify existing alias)")
      continue
    fi

    if [ -n "$ALIAS_MODEL_ID" ]; then
      info "Mengganti model terpisah %s menjadi alias dari lfm3:latest." "Replacing separate model %s with an alias of lfm3:latest." "$alias_model"
      if ! run_as_app_user ollama rm "$alias_model"; then
        warning "Tag lama %s gagal dihapus; alias tidak ditimpa." "Could not remove old tag %s; alias was not overwritten." "$alias_model"
        OLLAMA_MODEL_FAILURES+=("$alias_model (could not replace old tag)")
        continue
      fi
    else
      info "Membuat alias lokal %s dari lfm3:latest." "Creating local alias %s from lfm3:latest." "$alias_model"
    fi

    if run_as_app_user ollama cp "lfm3:latest" "$alias_model"; then
      VERIFIED_ALIAS_ID="$(ollama_model_id "$alias_model")"
      if [ "$VERIFIED_ALIAS_ID" = "$OLLAMA_BASE_MODEL_ID" ]; then
        success "Alias LFM3 siap dan memakai bobot yang sama: %s" "LFM3 alias is ready and uses the same weights: %s" "$alias_model"
      else
        warning "Alias %s dibuat tetapi ID modelnya tidak sama dengan lfm3:latest." "Alias %s was created but its model ID does not match lfm3:latest." "$alias_model"
        OLLAMA_MODEL_FAILURES+=("$alias_model (alias ID verification failed)")
      fi
    else
      warning "Alias LFM3 gagal dibuat: %s" "Could not create LFM3 alias: %s" "$alias_model"
      OLLAMA_MODEL_FAILURES+=("$alias_model (ollama cp)")
    fi
  done
fi

if [ "${#OLLAMA_MODEL_FAILURES[@]}" -gt 0 ]; then
  error "Model wajib LiteLLM/Ollama belum lengkap. Installer dihentikan; payload sumber yang berhasil diunduh tetap tersedia." "Required LiteLLM/Ollama models are incomplete. Installer is stopping; successfully downloaded source payloads remain available."
  printf '  - %s\n' "${OLLAMA_MODEL_FAILURES[@]}" >&2
  error "Perbaiki koneksi Ollama/Registry lalu jalankan installer lagi; model yang sudah berhasil terpasang akan otomatis dilewati." "Fix Ollama/registry connectivity and rerun the installer; successfully installed models will be skipped."
  exit 1
fi
if [[ "${SIFO_LIQUIDAI_ONLY:-0}" == "1" ]]; then
  success "Satu model LiquidAI LFM3 siap: lfm3:latest." "The single LiquidAI LFM3 model is ready: lfm3:latest."
else
  success "Semua 8 entri model wajib siap: 6 payload unik + 2 alias LFM3." "All 8 required model entries are ready: 6 unique payloads + 2 LFM3 aliases."
fi

# Pull the currently selected local model if configured; failure does not block web startup.
# Recover local AI settings changed by older standalone installers.
python3 - <<'PYRECOVER'
import json, pathlib, tempfile, os
path = pathlib.Path("brain_config.json")
if path.exists():
    try:
        current = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        current = {}
    if isinstance(current, dict) and str(current.get("provider") or "").lower() in {"openai", "custom_openai"} and str(current.get("model") or "").lower() == "gpt-4o-mini":
        backups = sorted(path.parent.glob(path.name + ".before-standalone-*"), key=lambda p: p.stat().st_mtime, reverse=True)
        for backup in backups:
            try:
                previous = json.loads(backup.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(previous, dict) and str(previous.get("provider") or "").lower() in {"ollama", "litellm"}:
                fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
                try:
                    with os.fdopen(fd, "w", encoding="utf-8") as stream:
                        json.dump(previous, stream, ensure_ascii=False, indent=2)
                        stream.write("\\n")
                        stream.flush()
                        os.fsync(stream.fileno())
                    os.chmod(tmp, 0o600)
                    pathlib.Path(tmp).replace(path)
                except Exception:
                    try: pathlib.Path(tmp).unlink()
                    except FileNotFoundError: pass
                    raise
                print("Restored the previous Ollama/LiteLLM provider settings.")
                break
# Remove only standalone-installer flags that disable the normal local integrations.
env_path = pathlib.Path(".env")
if env_path.exists():
    lines = env_path.read_text(encoding="utf-8").splitlines()
    filtered = [line for line in lines if not (
        "=" in line and not line.lstrip().startswith("#")
        and line.split("=", 1)[0].strip() in {"SIFO_STANDALONE", "SIFO_EMBEDDINGS", "SIFO_PROMPT_COMPRESSION"}
    )]
    if filtered != lines:
        env_path.write_text("\\n".join(filtered) + "\\n", encoding="utf-8")
PYRECOVER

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
# Initialize and verify the three dedicated Git/SQLite orchestration stores.
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_git_orchestrator init
run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" sifo_git_orchestrator check

# Run Django's startup checks before touching the running web service.
# This catches URL/view import failures during installation instead of leaving
# systemd with a broken SIFO Web UI after an apparently successful install.
if ! run_as_app_user "$DIR/venv/bin/python3" "$DIR/manage.py" check; then
  error "Pemeriksaan Django gagal. Service SIFO yang sedang berjalan tidak direstart; perbaiki error di atas terlebih dahulu." "Django preflight checks failed. The running SIFO service will not be restarted; fix the error above first."
  exit 1
fi

$SUDO systemctl restart sifo-litellm.service
$SUDO systemctl restart sifo-super-chat.service

# Verify the unified lifecycle rather than merely trusting successful unit writes.
MAIN_REQUIRES="$($SUDO systemctl show sifo-super-chat.service -p Requires --value)"
MAIN_AFTER="$($SUDO systemctl show sifo-super-chat.service -p After --value)"
MAIN_PROPAGATES="$($SUDO systemctl show sifo-super-chat.service -p PropagatesStopTo --value)"
ORCH_PARTOF="$($SUDO systemctl show sifo-git-orchestrator.service -p PartOf --value)"
case " $MAIN_REQUIRES " in *" sifo-git-orchestrator.service "*) ;; *)
  error "Unit utama SIFO belum mewajibkan Git Orchestrator." "The main SIFO unit does not require the Git Orchestrator."
  exit 1 ;;
esac
case " $MAIN_REQUIRES " in *" sifo-litellm.service "*) ;; *)
  error "Unit utama SIFO belum mewajibkan LiteLLM." "The main SIFO unit does not require LiteLLM."
  exit 1 ;;
esac
case " $MAIN_AFTER " in *" sifo-git-orchestrator.service "*) ;; *)
  error "Urutan startup Git Orchestrator belum benar." "The Git Orchestrator startup ordering is incorrect."
  exit 1 ;;
esac
case " $MAIN_AFTER " in *" sifo-litellm.service "*) ;; *)
  error "Urutan startup LiteLLM belum benar." "The LiteLLM startup ordering is incorrect."
  exit 1 ;;
esac
case " $MAIN_PROPAGATES " in *" sifo-git-orchestrator.service "*) ;; *)
  error "STOP/RESTART SIFO belum diteruskan ke Git Orchestrator." "SIFO STOP/RESTART is not propagated to the Git Orchestrator."
  exit 1 ;;
esac
case " $MAIN_PROPAGATES " in *" sifo-litellm.service "*) ;; *)
  error "STOP/RESTART SIFO belum diteruskan ke LiteLLM." "SIFO STOP/RESTART is not propagated to LiteLLM."
  exit 1 ;;
esac
case " $ORCH_PARTOF " in *" sifo-super-chat.service "*) ;; *)
  error "Git Orchestrator belum terikat pada lifecycle SIFO." "The Git Orchestrator is not attached to the SIFO lifecycle."
  exit 1 ;;
esac
if ! $SUDO systemctl is-active --quiet sifo-git-orchestrator.service; then
  error "Git Orchestrator tidak aktif setelah startup SIFO." "Git Orchestrator is not active after SIFO startup."
  exit 1
fi
if ! $SUDO systemctl is-active --quiet sifo-litellm.service; then
  error "LiteLLM tidak aktif setelah startup SIFO." "LiteLLM is not active after SIFO startup."
  exit 1
fi
success "Lifecycle systemd SIFO, Git Orchestrator, dan LiteLLM terhubung dan aktif." "SIFO, Git Orchestrator, and LiteLLM systemd lifecycles are linked and active."

# LiteLLM is a required SIFO core dependency and is managed only by
# sifo-litellm.service. Do not auto-start the retired user-level litellm.service.
# Only genuinely optional companion services are auto-enabled in INSTALL ALL mode.
# In manual mode, only optional components explicitly selected by the user may start.
if [ "$INSTALL_SELECTION_MODE" = "all" ]; then
  if $SUDO systemctl cat hermes-lan-bridge.service >/dev/null 2>&1; then
    info "socat LAN Bridge ditemukan; startup ditunda sampai SIFO WebUI port 8787 siap." "socat LAN Bridge found; startup is deferred until SIFO WebUI port 8787 is ready."
  else
    info "socat LAN Bridge tidak ditemukan; tidak membuat unit baru." "socat LAN Bridge not found; no new unit will be created."
  fi
  if [ -S "$USER_RUNTIME/bus" ]; then
    info "LiteLLM tidak dijalankan sebagai user service; satu-satunya proxy inti adalah sifo-litellm.service." "LiteLLM is not run as a user service; sifo-litellm.service is the only core proxy."
    # Hermes WebUI is manual-start only. Never enable/start it as part of INSTALL ALL.
  else
    info "User systemd bus belum tersedia; layanan user opsional dilewati." "User systemd bus is unavailable; optional user services are skipped."
  fi
else
  info "Mode manual: layanan baru yang tidak dipilih tidak dinyalakan otomatis." "Manual mode: new optional services you did not select will not be started."
fi
sleep 3
HTTP_STATUS="$(curl -sS -o /dev/null -w '%{http_code}' http://127.0.0.1:7779/ || true)"
if [ "$HTTP_STATUS" != "200" ] && [ "$HTTP_STATUS" != "302" ]; then
  error "Web UI belum merespons. Periksa log dengan: %s" "The web interface is not responding. Inspect logs with: %s" "$SUDO journalctl -u sifo-super-chat -n 100 --no-pager"
else
  success "SIFO Web UI merespons (HTTP %s)." "SIFO Web UI is responding (HTTP %s)." "$HTTP_STATUS"
info "Akses LAN: http://<IP-SERVER-LAN>:7779 (wajib login)." "LAN access: http://<SERVER-LAN-IP>:7779 (authentication required)."
info "Buat akun pengguna tambahan melalui /admin/ setelah login sebagai administrator." "Create additional user accounts at /admin/ after signing in as administrator."
fi

# Install SIFO service tools. Companion auto-install is skipped in SIFO-only mode.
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
if [ "$INSTALL_SELECTION_MODE" != "core" ] && [ -x /usr/local/bin/sifo-ecosystem ]; then
  echo ""
  if [ "$INSTALL_SELECTION_MODE" = "all" ] || [ "$INSTALL_SELECTION_MODE" = "skip" ]; then
    info "Tahap otomatis: memproses semua komponen pendamping sesuai profil (reinstall atau skip existing)." "Automatic phase: process all companion components according to the selected profile (reinstall or skip existing)."
    if $SUDO env SIFO_ROOT="$DIR" SIFO_INSTALLER_NO_COMPANION_AUTOSTART=0 SIFO_AUTO_INSTALL=1 SIFO_AUTO_INSTALL_ALL=1 SIFO_AUTO_REINSTALL_EXISTING="$REINSTALL_ALL" SIFO_AUTO_SKIP_EXISTING="$([[ "$INSTALL_SELECTION_MODE" = "skip" ]] && printf 1 || printf 0)" SIFO_AUTO_INSTALL_MODE=all /usr/local/bin/sifo-ecosystem auto; then
      success "Tahap INSTALL ALL selesai." "INSTALL ALL phase completed."
    else
      warning "Sebagian aplikasi pendamping gagal diproses. SIFO utama tetap terpasang." "Some companion apps could not be processed. SIFO core remains installed."
    fi
  else
    info "Tahap MANUAL: setiap aplikasi pendamping akan ditanyakan satu per satu." "MANUAL phase: each companion app will be offered one at a time."
    if $SUDO env SIFO_ROOT="$DIR" SIFO_INSTALLER_NO_COMPANION_AUTOSTART=0 SIFO_AUTO_INSTALL=1 SIFO_AUTO_INSTALL_ALL=0 SIFO_AUTO_INSTALL_MODE=manual /usr/local/bin/sifo-ecosystem auto; then
      success "Pilihan manual selesai." "Manual choices completed."
    else
      warning "Sebagian pilihan manual gagal diproses. Pilihan komponen berikutnya tetap dapat dijalankan." "Some manual choices could not be processed. Other component choices remain available."
    fi
  fi
fi

# Persist the startup scope after companion installation has completed.
# INSTALL ALL and SKIP both mean every installed companion is included in Start All.
# Manual mode keeps the explicit component selections written by the ecosystem manager.
write_start_all_profile() {
  local profile_dir="$APP_HOME/.config/sifo"
  local profile_file="$profile_dir/start-components"
  local profile_tmp

  # A previous sudo run may leave this profile or its directory root-owned.
  # Install the file with the intended desktop user's ownership; do not
  # recursively chown or otherwise rewrite the existing SIFO configuration.
  if [[ -L "$profile_dir" || -L "$profile_file" ]]; then
    error "Path profil Start All adalah symlink; menolak mengubah target yang tidak diverifikasi." "Start All profile path is a symlink; refusing to modify an unverified target."
    return 1
  fi

  profile_tmp="$(mktemp)"
  printf '%s\n' all > "$profile_tmp"
  if ! run_as_app_user mkdir -p "$profile_dir" 2>/dev/null; then
    $SUDO install -d "$profile_dir"
  fi
  $SUDO install -o "$RUN_USER" -g "$RUN_GROUP" -m 0644 "$profile_tmp" "$profile_file"
  rm -f -- "$profile_tmp"
}

case "$INSTALL_SELECTION_MODE" in
  all|skip)
    write_start_all_profile
    success "Profil Start All disimpan: semua komponen SIFO dan pendamping yang terpasang." "Start All profile saved: every installed SIFO and companion component."
    ;;
  core)
    run_as_app_user rm -f "$APP_HOME/.config/sifo/start-components"
    ;;
  manual)
    info "Profil Start dipertahankan sesuai komponen yang dipilih pada instalasi manual." "Start profile remains limited to components selected during manual installation."
    ;;
esac

# Existing personal Hermes credentials, configuration, session token and ~/.hermes data are preserved.
# Native Hermes configuration is not changed during automatic installation.
# Manual access is handled by sifo-ecosystem native-webui-open.

# Every non-core installer profile leaves companion WebUIs/Gateway stopped.
# Components can be installed/updated manually, then started later with sifo-ecosystem.

# Install the dedicated socat unit from install.sh as well. Preserve any
# existing non-SIFO unit; only create this known unit when it is absent.
BRIDGE_CREATED=0
if [ "$INSTALL_LAN_BRIDGE" -eq 1 ] && ! $SUDO systemctl cat hermes-lan-bridge.service >/dev/null 2>&1; then
  if command -v socat >/dev/null 2>&1; then
    $SUDO tee /etc/systemd/system/hermes-lan-bridge.service >/dev/null <<'SIFOBRIDGE'
[Unit]
Description=SIFO Modified WebUI LAN Bridge (TCP 8888 to 8787)
After=network.target

[Service]
Type=simple
ExecStart=/usr/bin/socat TCP-LISTEN:8888,bind=0.0.0.0,reuseaddr,fork TCP:127.0.0.1:8787
Restart=on-failure
RestartSec=2
SuccessExitStatus=143

[Install]
WantedBy=multi-user.target
SIFOBRIDGE
    $SUDO systemctl daemon-reload
    if [ "${SIFO_INSTALLER_NO_COMPANION_AUTOSTART:-0}" != "1" ]; then
      $SUDO systemctl enable hermes-lan-bridge.service
    fi
    BRIDGE_CREATED=1
    info "Unit socat LAN Bridge dibuat dan diaktifkan untuk port 8888 -> 8787." "socat LAN Bridge unit created and enabled for port 8888 -> 8787."
  else
    warning "socat belum terpasang; LAN Bridge tidak dapat dibuat." "socat is not installed; the LAN Bridge cannot be created."
  fi
fi

# Persist the manual Bridge choice for the later desktop Start shortcut.
# Install All and Skip use the "all" profile marker and need no per-unit entry.
if [ "$INSTALL_SELECTION_MODE" = "manual" ] && [ "$INSTALL_LAN_BRIDGE" -eq 1 ] \
  && $SUDO systemctl cat hermes-lan-bridge.service >/dev/null 2>&1; then
  printf '%s\n' bridge | run_as_app_user tee -a "$APP_HOME/.config/sifo/start-components" >/dev/null
fi

# socat is exclusively the LAN forwarder for the modified SIFO WebUI:
# LAN TCP/8888 -> 127.0.0.1:8787. Start it whenever that target is ready,
# in MANUAL and INSTALL ALL alike. It is never coupled to Gateway/native Webapp.
if [ "$INSTALL_LAN_BRIDGE" -eq 1 ] && [ "${SIFO_INSTALLER_NO_COMPANION_AUTOSTART:-0}" != "1" ] && $SUDO systemctl cat hermes-lan-bridge.service >/dev/null 2>&1; then
  if [ "$INSTALL_SELECTION_MODE" != "skip" ] || [ "$BRIDGE_CREATED" -eq 1 ]; then
  BRIDGE_EXECSTART="$($SUDO systemctl show hermes-lan-bridge.service -p ExecStart --value 2>/dev/null || true)"
  if [[ "$BRIDGE_EXECSTART" != *"/usr/bin/socat"* || "$BRIDGE_EXECSTART" != *"TCP-LISTEN:8888"* || "$BRIDGE_EXECSTART" != *"TCP:127.0.0.1:8787"* ]]; then
    warning "Unit hermes-lan-bridge.service bukan konfigurasi SIFO 8888->8787; tidak dijalankan atau ditimpa." "hermes-lan-bridge.service is not the SIFO 8888->8787 configuration; it will not be started or overwritten."
  elif sifo_modified_webui_healthy; then
    if ! $SUDO systemctl is-active --quiet hermes-lan-bridge.service 2>/dev/null; then
      $SUDO systemctl start hermes-lan-bridge.service \
        || warning "socat LAN Bridge gagal dijalankan untuk SIFO WebUI modifan." "The socat LAN Bridge could not start for the modified SIFO WebUI."
    else
      info "socat LAN Bridge sudah aktif untuk SIFO WebUI modifan (8888 -> 8787)." "The socat LAN Bridge is already active for the modified SIFO WebUI (8888 -> 8787)."
    fi
  elif [[ " ${PREVIOUSLY_ACTIVE_SYSTEM_UNITS[*]} ${PREVIOUSLY_ACTIVE_USER_UNITS[*]} " == *" hermes-lan-bridge.service "* ]]; then
    warning "SIFO WebUI modifan belum listening di 127.0.0.1:8787; socat Bridge tetap menunggu target." "Modified SIFO WebUI is not listening on 127.0.0.1:8787; the socat Bridge remains stopped until its target is ready."
  fi
  fi
fi

# Preserve Hermes native Webapp configuration and authentication on port 8000.
# The installer must not toggle webapp.enabled or reset the user's existing login/session setup.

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

# Existing companion runtimes are not stopped at the end of installation/update.

# Open only the primary SIFO React workspace automatically.
# The built-in Hermes Webapp stays stopped after installation and is manual-start
# only. Keep its official one-time sign-in flow available; do not open :8000
# directly, disable authentication, or alter the user's Hermes credentials.
open_primary_sifo_web_ui

# Offer the same unified service controller used after installation.
# Default to NO to preserve the installer's existing behavior: companion
# services remain stopped unless the user explicitly requests START ALL.
if [ -x "$DIR/sifo-ctl.sh" ]; then
  printf '\n%bSERVICE CONTROL / KONTROL LAYANAN%b\n' "$C_CYAN$C_BOLD" "$C_RESET"
  prompt "Jalankan START ALL sekarang (SIFO + semua komponen pendamping terpasang)? [y/N]: " "Run START ALL now (SIFO + every installed companion component)? [y/N]: "
  read -r START_ALL_AFTER_INSTALL || START_ALL_AFTER_INSTALL="n"
  case "$START_ALL_AFTER_INSTALL" in
    y|Y|yes|YES|ya|YA)
      APP_HOME="$(getent passwd "$RUN_USER" | cut -d: -f6)"
      APP_HOME="${APP_HOME:-$HOME}"
      local_start_all_env=("HOME=$APP_HOME" "SUDO_USER=$RUN_USER" "SIFO_LANG=$LC")
      if [ -n "$INSTALL_DESKTOP_DISPLAY" ]; then local_start_all_env+=("DISPLAY=$INSTALL_DESKTOP_DISPLAY"); fi
      if [ -n "$INSTALL_DESKTOP_WAYLAND_DISPLAY" ]; then local_start_all_env+=("WAYLAND_DISPLAY=$INSTALL_DESKTOP_WAYLAND_DISPLAY"); fi
      if [ -n "$INSTALL_DESKTOP_XAUTHORITY" ]; then local_start_all_env+=("XAUTHORITY=$INSTALL_DESKTOP_XAUTHORITY"); fi
      info "Menjalankan satu pengelola terpadu: START ALL." "Running the unified service controller: START ALL."
      if run_as_app_user env "${local_start_all_env[@]}" bash "$DIR/sifo-ctl.sh" start-all; then
        success "START ALL berhasil diproses." "START ALL completed successfully."
      else
        warning "START ALL selesai dengan sebagian layanan gagal. Periksa: bash \"$DIR/sifo-ctl.sh\" status" "START ALL finished with some service errors. Inspect: bash \"$DIR/sifo-ctl.sh\" status"
      fi
      ;;
    *)
      info "START ALL dilewati. Layanan pendamping tetap mengikuti status aman setelah instalasi." "START ALL skipped. Companion services remain in the safe post-install state."
      ;;
  esac
else
  warning "sifo-ctl.sh tidak ditemukan; kontrol START ALL/STOP ALL terpadu tidak tersedia." "sifo-ctl.sh was not found; unified START ALL/STOP ALL controls are unavailable."
fi

if [ "$INSTALL_SELECTION_MODE" != "core" ]; then
  if [ -x /usr/local/bin/sifo-ecosystem ]; then
    info "Hermes Web UI bawaan tidak dibuka otomatis. Untuk menjalankan dan login secara manual: sifo-ecosystem native-webui-open" "The built-in Hermes Web UI is not opened automatically. To start it and sign in manually: sifo-ecosystem native-webui-open"
  else
    info "Hermes Web UI bawaan tidak dibuka otomatis. Setelah manager terpasang, jalankan: sifo-ecosystem native-webui-open" "The built-in Hermes Web UI is not opened automatically. After the manager is installed, run: sifo-ecosystem native-webui-open"
  fi
else
  info "Profil SIFO-only dipilih; Hermes tidak dipasang atau dibuka." "The SIFO-only profile was selected; Hermes is not installed or opened."
fi

printf '%b\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
# Optional final menu: repair/reinstall each systemd component separately.
if [ -x /usr/local/bin/sifo-ecosystem ]; then
  printf '\n%bSYSTEMD REPAIR / PERBAIKAN SYSTEMD%b\n' "$C_CYAN$C_BOLD" "$C_RESET"
  prompt "Tampilkan menu khusus repair/reinstall unit systemd satu per satu? [y/N]: " "Open the dedicated systemd repair/reinstall menu, one component at a time? [y/N]: "
  read -r OPEN_SYSTEMD_REPAIR_MENU || OPEN_SYSTEMD_REPAIR_MENU="n"
  case "$OPEN_SYSTEMD_REPAIR_MENU" in
    y|Y|yes|YES|ya|YA)
      $SUDO env SUDO_USER="$RUN_USER" SIFO_ROOT="$DIR" /usr/local/bin/sifo-ecosystem repair-systemd-menu
      ;;
    *)
      info "Menu repair systemd dilewati; tidak ada unit tambahan yang diubah." "Systemd repair menu skipped; no additional units were changed."
      ;;
  esac
else
  warning "sifo-ecosystem belum terpasang; menu repair systemd dilewati." "sifo-ecosystem is not installed; systemd repair menu skipped."
fi

# A bare loopback address is not a login URL. Offer Hermes' official one-time
# browser handoff, which also prepares/starts the Gateway and verifies the port.
if [ "$INSTALL_SELECTION_MODE" != "core" ] &&
  run_as_app_user env HOME="$APP_HOME" bash -lc 'command -v hermes >/dev/null 2>&1'; then
  printf '\n%bHERMES WEBAPP ASLI / BUILT-IN HERMES WEBAPP%b\n' "$C_CYAN$C_BOLD" "$C_RESET"
  info "Alamat mentah http://127.0.0.1:8000/ bukan link login. Hermes membuat link login satu-kali melalui perintah resmi hermes webapp." "The raw http://127.0.0.1:8000/ address is not a login link. Hermes creates a one-time login link through its official hermes webapp command."
  prompt "Siapkan Gateway, verifikasi Webapp, dan buka link login Hermes sekarang? [y/N]: " "Prepare Gateway, verify the Webapp, and open the Hermes sign-in link now? [y/N]: "
  read -r OPEN_NATIVE_HERMES_WEBAPP || OPEN_NATIVE_HERMES_WEBAPP="n"
  case "$OPEN_NATIVE_HERMES_WEBAPP" in
    y|Y|yes|YES|ya|YA)
      native_hermes_env=("SUDO_USER=$RUN_USER" "HOME=$APP_HOME" "HERMES_HOME=${HERMES_HOME:-$APP_HOME/.hermes}")
      if [ -n "$INSTALL_DESKTOP_DISPLAY" ]; then native_hermes_env+=("DISPLAY=$INSTALL_DESKTOP_DISPLAY"); fi
      if [ -n "$INSTALL_DESKTOP_WAYLAND_DISPLAY" ]; then native_hermes_env+=("WAYLAND_DISPLAY=$INSTALL_DESKTOP_WAYLAND_DISPLAY"); fi
      if [ -n "$INSTALL_DESKTOP_XAUTHORITY" ]; then native_hermes_env+=("XAUTHORITY=$INSTALL_DESKTOP_XAUTHORITY"); fi
      if $SUDO env "${native_hermes_env[@]}" /usr/local/bin/sifo-ecosystem native-webui-open; then
        success "Hermes Webapp disiapkan; gunakan tab yang dibuka dari link login satu-kali." "Hermes Webapp is ready; use the browser tab opened from its one-time sign-in link."
      else
        warning "Hermes Webapp belum siap. Jalankan sifo-ecosystem native-webui-diagnose untuk melihat alasan dan log." "Hermes Webapp is not ready. Run sifo-ecosystem native-webui-diagnose to inspect the reason and logs."
      fi
      ;;
    *)
      info "Hermes Webapp tidak dijalankan. Nanti gunakan: sifo-ecosystem native-webui-open (jangan membuka alamat mentah :8000 untuk login)." "Hermes Webapp was not started. Later run: sifo-ecosystem native-webui-open (do not use the bare :8000 address to sign in)."
      ;;
  esac
elif [ "$INSTALL_SELECTION_MODE" != "core" ]; then
  info "Hermes Agent belum terpasang; Webapp asli dilewati." "Hermes Agent is not installed; the built-in Webapp is skipped."
fi

success "$M_DONE" "$M_DONE"
info "Akses lokal: http://127.0.0.1:7779" "Local access: http://127.0.0.1:7779"
info "Akses LAN: http://<IP-SERVER-LAN>:7779" "LAN access: http://<SERVER-LAN-IP>:7779"
info "Kelola pengguna: http://<IP-SERVER-LAN>:7779/admin/" "Manage users: http://<SERVER-LAN-IP>:7779/admin/"
info "START ALL (semua komponen terpasang): %s" "START ALL (all installed components): %s" "bash \"$DIR/sifo-ctl.sh\" start-all"
info "STOP ALL (semua layanan SIFO dan pendamping): %s" "STOP ALL (all SIFO and companion services): %s" "bash \"$DIR/sifo-ctl.sh\" stop-all"
info "Untuk restart seluruh layanan SIFO terkelola dalam satu perintah: %s" "To restart all managed SIFO services with one command: %s" "bash \"$DIR/sifo-ctl.sh\" restart-all"
printf '%b\n' "$C_CYAN━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$C_RESET"
