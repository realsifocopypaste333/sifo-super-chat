#!/usr/bin/env bash
# SIFO Super Chat conservative uninstaller.
# Removes SIFO-owned integration only. External AI runtimes and user data are preserved.
set -Eeuo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
LANG_CODE="${SIFO_LANG:-id}"
ASSUME_YES=0
PURGE=0
for arg in "$@"; do
  case "$arg" in
    --yes|-y|--ya) ASSUME_YES=1 ;;
    --purge) PURGE=1 ;;
    --keep-data) PURGE=0 ;;
    --lang=id) LANG_CODE=id ;;
    --lang=en) LANG_CODE=en ;;
    --help|-h)
      cat <<'HELP'
Usage: sudo bash uninstall.sh [--yes] [--purge|--keep-data] [--lang=id|--lang=en]
  --yes        Non-interactive removal of SIFO integration; preserve project/data.
  --keep-data  Keep project folder, .env, databases, vaults, models and backups (default).
  --purge      After stopping services and creating a protected full project archive,
               remove the project directory. Use only when you really want this.
  --lang=id|en Select output language.
External Ollama/Hermes installations and their model/state directories are not deleted.
SIFO-created service integration is removed; external companion units are stopped but
their unit files are preserved unless they are positively identified as SIFO-created.
HELP
      exit 0 ;;
    *) echo "Unknown option: $arg" >&2; exit 2 ;;
  esac
done

if [ "$(id -u)" -eq 0 ]; then SUDO=; else
  command -v sudo >/dev/null 2>&1 || { echo "sudo is required." >&2; exit 2; }
  SUDO=sudo
fi
APP_USER="${SUDO_USER:-$(id -un)}"
APP_HOME="$(getent passwd "$APP_USER" | cut -d: -f6)"
[ -n "$APP_HOME" ] || APP_HOME="$HOME"
APP_UID="$(id -u "$APP_USER")"
APP_GROUP="$(id -gn "$APP_USER")"
USER_RUNTIME="/run/user/$APP_UID"
USER_BUS="$USER_RUNTIME/bus"
STAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP_ROOT="${SIFO_BACKUP_DIR:-$APP_HOME/sifo-backups}"

say() { if [ "$LANG_CODE" = en ]; then printf '%s\n' "$2"; else printf '%s\n' "$1"; fi; }
ok() { printf '[OK] %s\n' "$*"; }
info() { printf '[SIFO] %s\n' "$*"; }
warn() { printf '[WARN] %s\n' "$*" >&2; }
fail() { printf '[ERROR] %s\n' "$*" >&2; exit 1; }
as_app_user() {
  if [ "$(id -un)" = "$APP_USER" ]; then "$@"
  elif [ "$(id -u)" -eq 0 ]; then runuser -u "$APP_USER" -- "$@"
  else sudo -u "$APP_USER" -- "$@"
  fi
}
userctl() {
  [ -S "$USER_BUS" ] || return 1
  if [ "$(id -un)" = "$APP_USER" ]; then
    env XDG_RUNTIME_DIR="$USER_RUNTIME" DBUS_SESSION_BUS_ADDRESS="unix:path=$USER_BUS" systemctl --user "$@"
  elif [ "$(id -u)" -eq 0 ]; then
    runuser -u "$APP_USER" -- env HOME="$APP_HOME" XDG_RUNTIME_DIR="$USER_RUNTIME" DBUS_SESSION_BUS_ADDRESS="unix:path=$USER_BUS" systemctl --user "$@"
  else
    sudo -u "$APP_USER" env HOME="$APP_HOME" XDG_RUNTIME_DIR="$USER_RUNTIME" DBUS_SESSION_BUS_ADDRESS="unix:path=$USER_BUS" systemctl --user "$@"
  fi
}

[ -d "$DIR" ] || fail "Project directory not found: $DIR"
case "$DIR" in /|/home|/root|/usr|/etc|/var|/opt) fail "Refusing unsafe project path: $DIR" ;; esac
if [ "$PURGE" -eq 1 ] && [ "$ASSUME_YES" -eq 0 ] && [ ! -t 0 ]; then
  fail "--purge needs an interactive terminal or explicit --yes."
fi

cat <<'BANNER'
   ____  ___ ___________   ___  _   _ ____
  / ___|/ _ \__  / ____| |_ _|| \ | |  _ \
  \___ \ (_) |/ /|  _|    | ||  \| | | | |
   ___) \__, / / | |___   | || |\  | |_| |
  |____/  /_//_/ |_____| | ||_| \_|____/
BANNER
say "Pencopotan SIFO yang hati-hati." "Careful SIFO removal."
say "Akan dihentikan: layanan SIFO, Ollama, dan unit pendamping yang dikenal." "Will stop: SIFO services, Ollama, and known companion units."
say "Akan dihapus: integrasi systemd/shortcut/helper yang dibuat SIFO." "Will remove: SIFO-created systemd/desktop/helper integration."
say "Dipertahankan: runtime Ollama/Hermes, model AI, ~/.hermes, .env, database, vault, model suara dan data proyek." "Preserved: Ollama/Hermes runtimes, AI models, ~/.hermes, .env, databases, vaults, voice models and project data."
if [ "$PURGE" -eq 1 ]; then
  say "PERINGATAN: --purge mengarsipkan seluruh folder proyek (tanpa cache/venv/.git), lalu menghapus folder proyek." "WARNING: --purge archives the whole project (excluding caches/venv/.git), then removes the project directory."
else
  say "Folder proyek akan tetap utuh. Gunakan --purge hanya jika memang ingin menghapus folder proyek." "The project folder will remain intact. Use --purge only if you really want it removed."
fi
echo

if [ "$ASSUME_YES" -eq 0 ]; then
  [ -t 0 ] || fail "Interactive terminal required. Use --yes to remove integration while keeping data."
  read -r -p "$(if [ "$LANG_CODE" = en ]; then echo 'Continue? [y/N] '; else echo 'Lanjutkan? [y/N] '; fi)" answer
  case "$answer" in y|Y|ya|YA|yes|YES) ;; *) say "Dibatalkan; tidak ada perubahan." "Cancelled; no changes made."; exit 0 ;; esac
  if [ "$PURGE" -eq 0 ]; then
    read -r -p "$(if [ "$LANG_CODE" = en ]; then echo 'Also remove the project directory after backup? Type PURGE: '; else echo 'Hapus folder proyek juga setelah backup? Ketik PURGE: '; fi)" confirm
    [ "$confirm" = PURGE ] && PURGE=1
  fi
fi

# Stop all known runtime units first so SQLite and application files are quiescent.
SYSTEM_UNITS=(sifo-super-chat.service sifo-litellm.service litellm.service hermes-gateway.service hermes-webui.service hermes-lan-bridge.service ollama.service)
if command -v systemctl >/dev/null 2>&1; then
  for unit in "${SYSTEM_UNITS[@]}"; do
    if $SUDO systemctl cat "$unit" >/dev/null 2>&1 && $SUDO systemctl is-active --quiet "$unit"; then
      info "Stopping system unit: $unit"
      $SUDO systemctl stop "$unit" || warn "Could not stop $unit"
    fi
  done
  $SUDO systemctl daemon-reload || true
fi
if [ -S "$USER_BUS" ]; then
  for unit in litellm.service hermes-gateway.service hermes-webui.service; do
    if userctl cat "$unit" >/dev/null 2>&1 && userctl is-active --quiet "$unit"; then
      info "Stopping user unit: $unit"
      userctl stop "$unit" || warn "Could not stop user unit $unit"
    fi
  done
else
  info "User systemd bus unavailable; user units cannot be stopped now."
fi

# Full project archive before purge. Keep the backup outside the project tree.
if [ "$PURGE" -eq 1 ]; then
  as_app_user mkdir -p "$BACKUP_ROOT"
  as_app_user chmod 700 "$BACKUP_ROOT"
  BACKUP_ROOT="$(realpath -m "$BACKUP_ROOT")"
  case "$BACKUP_ROOT/" in "$DIR/"*) fail "Backup directory must be outside the project folder." ;; esac
  ARCHIVE="$BACKUP_ROOT/sifo-project-$STAMP-$.tar.gz"
  if ! tar -czf "$ARCHIVE" --exclude='./.git' --exclude='./venv' --exclude='./.venv' \
      --exclude='./node_modules' --exclude='./__pycache__' --exclude='./.pytest_cache' \
      --exclude='./.mypy_cache' --exclude='./.ruff_cache' -C "$DIR" .; then
    rm -f "$ARCHIVE"
    fail "Project backup failed. Nothing was purged."
  fi
  gzip -t "$ARCHIVE" || { rm -f "$ARCHIVE"; fail "Backup archive verification failed. Nothing was purged."; }
  chmod 600 "$ARCHIVE"
  chown "$APP_USER:$APP_GROUP" "$ARCHIVE"
  ok "Verified project backup: $ARCHIVE"
fi

# Remove SIFO-owned system units only. Preserve any unexpected unit with a different owner.
remove_system_unit() {
  local unit="$1" path="/etc/systemd/system/$1"
  if ! $SUDO test -f "$path"; then info "System unit absent: $unit"; return 0; fi
  if ! $SUDO grep -Fq 'Description=SIFO' "$path" && \
     ! $SUDO grep -Fq "WorkingDirectory=$DIR" "$path" && \
     ! $SUDO grep -Fq "ExecStart=$DIR/" "$path"; then
    warn "Preserving non-SIFO system unit: $path"
    return 0
  fi
  $SUDO systemctl disable "$unit" >/dev/null 2>&1 || true
  $SUDO rm -f "$path"
  ok "Removed SIFO system unit: $unit"
}
remove_system_unit sifo-super-chat.service
remove_system_unit sifo-litellm.service

# Remove only the LiteLLM user unit that the SIFO ecosystem installer creates.
USER_UNIT_DIR="$APP_HOME/.config/systemd/user"
USER_LITELLM="$USER_UNIT_DIR/litellm.service"
if [ -f "$USER_LITELLM" ] && grep -Fq 'Description=LiteLLM Proxy (SIFO existing config)' "$USER_LITELLM" && grep -Fq "$DIR/venv/bin/litellm" "$USER_LITELLM"; then
  userctl disable litellm.service >/dev/null 2>&1 || true
  WANTS_LINK="$USER_UNIT_DIR/default.target.wants/litellm.service"
  if [ -L "$WANTS_LINK" ] && [ "$(readlink -f "$WANTS_LINK")" = "$(readlink -f "$USER_LITELLM")" ]; then
    rm -f "$WANTS_LINK"
  fi
  rm -f "$USER_LITELLM"
  ok "Removed SIFO-created user LiteLLM unit and its matching enable symlink."
elif [ -f "$USER_LITELLM" ]; then
  info "Preserved user LiteLLM unit because it is not positively identified as SIFO-created."
fi
userctl daemon-reload >/dev/null 2>&1 || true

# Remove the SIFO Vulkan drop-in and restore the newest backup, without touching
# Ollama itself or any drop-in that cannot be identified as SIFO-managed.
OLLAMA_DROPIN_DIR="/etc/systemd/system/ollama.service.d"
OLLAMA_DROPIN_CHANGED=0
for name in zzzzzzzz-sifo-vulkan.conf zzzzzz-sifo-vulkan.conf override.conf zz-sifo-vulkan.conf 90-sifo-backend.conf; do
  current="$OLLAMA_DROPIN_DIR/$name"
  [ -f "$current" ] || continue
  if ! $SUDO grep -q '^# Managed by SIFO:' "$current"; then
    info "Preserved non-SIFO Ollama drop-in: $name"
    continue
  fi
  backups=()
  while IFS= read -r -d '' item; do backups+=("$item"); done < <($SUDO find "$OLLAMA_DROPIN_DIR" -maxdepth 1 -type f -name "$name.backup.*" -print0 2>/dev/null || true)
  if [ "${#backups[@]}" -gt 0 ]; then
    latest="$(printf '%s\n' "${backups[@]}" | sort | tail -n 1)"
    $SUDO cp -a "$latest" "$current"
    ok "Restored previous Ollama drop-in from $latest"
  else
    $SUDO rm -f "$current"
    ok "Removed SIFO Ollama drop-in: $name"
  fi
  OLLAMA_DROPIN_CHANGED=1
done
if [ "$OLLAMA_DROPIN_CHANGED" -eq 1 ]; then
  $SUDO systemctl daemon-reload
  info "Ollama binary, service and models were preserved; restored settings apply on its next restart."
fi

# Remove only SIFO-installed global utilities after verifying their identifying content.
if $SUDO test -f /usr/local/bin/sifo-ecosystem && $SUDO grep -q 'SIFO' /usr/local/bin/sifo-ecosystem; then
  $SUDO rm -f /usr/local/bin/sifo-ecosystem
fi
if $SUDO test -f /usr/local/bin/sifo-control-center && $SUDO grep -q 'SIFO' /usr/local/bin/sifo-control-center; then
  $SUDO rm -f /usr/local/bin/sifo-control-center
fi
if $SUDO test -f /usr/local/sbin/sifo-system-stop && $SUDO grep -q 'SIFO' /usr/local/sbin/sifo-system-stop; then
  $SUDO rm -f /usr/local/sbin/sifo-system-stop
fi
SUDOERS_FILE="/etc/sudoers.d/sifo-system-stop"
if $SUDO test -f "$SUDOERS_FILE" && $SUDO grep -q '/usr/local/sbin/sifo-system-stop' "$SUDOERS_FILE"; then
  $SUDO rm -f "$SUDOERS_FILE"
fi

# Remove launchers/icons for the application account and the obsolete system-wide entry.
if [ -f "$DIR/sifo-desktop.sh" ]; then
  as_app_user env HOME="$APP_HOME" SIFO_LANG="$LANG_CODE" bash "$DIR/sifo-desktop.sh" --remove || warn "Desktop menu cleanup reported a warning."
fi
$SUDO rm -f /usr/share/applications/sifo-super-chat.desktop
$SUDO systemctl daemon-reload || true

if [ "$PURGE" -eq 1 ]; then
  cd /
  rm -rf --one-file-system -- "$DIR"
  ok "Project directory removed after verified backup."
else
  say "Folder proyek dan seluruh data dipertahankan: $DIR" "Project directory and all data preserved: $DIR"
fi

say "SIFO berhasil dicopot. Runtime Ollama/Hermes eksternal dan model AI tidak dihapus." "SIFO integration removed. External Ollama/Hermes runtimes and AI models were not deleted."
