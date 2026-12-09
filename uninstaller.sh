#!/usr/bin/env bash
# SIFO Super Chat conservative uninstaller.
# Removes SIFO-owned integration only. External AI runtimes and user data are preserved.
set -Eeuo pipefail
umask 077

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
LANG_CODE="${SIFO_LANG:-id}"
ASSUME_YES=0
PURGE=0
UNINSTALL_MODE=""
DO_SERVICES=1
DO_OLLAMA=1
DO_TOOLS=1
DO_DESKTOP=1
DO_CACHE=1
for arg in "$@"; do
  case "$arg" in
    --yes|-y|--ya) ASSUME_YES=1 ;;
    --purge) PURGE=1 ;;
    --keep-data) PURGE=0 ;;
    --mode=all) UNINSTALL_MODE=all ;;
    --mode=manual) UNINSTALL_MODE=manual ;;
    --lang=id) LANG_CODE=id ;;
    --lang=en) LANG_CODE=en ;;
    --help|-h)
      cat <<'HELP'
Usage: sudo bash uninstaller.sh [--yes] [--mode=all|--mode=manual] [--purge|--keep-data] [--lang=id|--lang=en]
  --yes        Non-interactive uninstall (all SIFO-owned components).
  --mode=all   Remove all positively identified SIFO integrations (default).
  --mode=manual Ask separately about each cleanup group.
  --keep-data  Keep source, .env, databases, vaults, AI/TTS models and backups (default).
  --purge      Create and verify a protected project archive, then delete the project folder.
  --lang=id|en Select output language.
SIFO-owned integration, local virtualenvs, node_modules, build output, Python caches, runtime
logs/PIDs, generated font assets and SIFO download cache are removed in all mode.
Shared Ollama/Hermes runtimes, AI model stores and global package caches are preserved.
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
[ -f "$DIR/manage.py" ] && [ -d "$DIR/brain_app" ] && [ -f "$DIR/uninstaller.sh" ] || fail "The script is not inside a recognizable SIFO project directory: $DIR"
case "$DIR" in
  /|/home|/root|/usr|/etc|/var|/opt|"$APP_HOME")
    fail "Refusing unsafe project path: $DIR"
    ;;
esac
if [ -n "$UNINSTALL_MODE" ] && [ "$UNINSTALL_MODE" != all ] && [ "$UNINSTALL_MODE" != manual ]; then fail "Invalid uninstall mode: $UNINSTALL_MODE"; fi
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
say "Akan dihentikan: hanya service SIFO dan proses OpenCode yang tercatat dikelola SIFO." "Will stop: only SIFO services and the OpenCode process recorded as SIFO-managed."
say "Akan dihapus: integrasi systemd/shortcut/helper SIFO, cache lokal, virtualenv, node_modules, build output dan runtime sementara." "Will remove: SIFO systemd/desktop/helper integration, local caches, virtualenvs, node_modules, build output and temporary runtime files."
say "Dipertahankan pada mode default: source, .env, database, vault, model suara, model AI, runtime Ollama/Hermes dan cache global bersama." "Preserved by default: source, .env, databases, vaults, voice/AI models, Ollama/Hermes runtimes and shared global caches."
if [ "$PURGE" -eq 1 ]; then
  say "PERINGATAN: --purge membuat arsip source+Git+data (tanpa dependency/cache/build hasil generate), lalu menghapus seluruh folder proyek." "WARNING: --purge archives source+Git+data (excluding dependencies/caches/generated builds), then removes the entire project folder."
else
  say "Folder source dan data proyek tetap disimpan, tetapi cache lokal dan dependency hasil instalasi akan dibersihkan." "Project source and data remain, but local caches and installed dependencies will be removed."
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

# Select complete cleanup or review each SIFO-owned integration separately.
if [ -z "$UNINSTALL_MODE" ]; then
  if [ "$ASSUME_YES" -eq 1 ]; then
    UNINSTALL_MODE=all
  elif [ -t 0 ]; then
    printf '\n=== MODE UNINSTALL SIFO ===\n'
    printf '  1. HAPUS SEMUA — seluruh integrasi milik SIFO (default)\n'
    printf '  2. PILIH SATU PER SATU — tentukan bagian yang dibersihkan\n'
    printf '  3. BATAL\n'
    read -r -p 'Pilihan [1/2/3] (default 1): ' mode_answer || mode_answer=1
    case "$mode_answer" in
      1|"") UNINSTALL_MODE=all ;;
      2) UNINSTALL_MODE=manual ;;
      3) say "Dibatalkan; tidak ada perubahan." "Cancelled; no changes made."; exit 0 ;;
      *) fail "Pilihan tidak valid." ;;
    esac
  else
    fail "Pilih --mode=all atau --mode=manual untuk penggunaan non-interaktif."
  fi
fi
if [ "$UNINSTALL_MODE" = manual ]; then
  [ -t 0 ] || fail "--mode=manual membutuhkan terminal interaktif."
  ask_part() {
    local prompt_text="$1" answer=""
    read -r -p "$prompt_text [y/N]: " answer || answer=n
    [[ "$answer" =~ ^[Yy]([Ee][Ss])?$ ]]
  }
  printf '\n=== PILIH BAGIAN YANG AKAN DIBERSIHKAN ===\n'
  ask_part "Hapus service systemd utama SIFO dan unit LiteLLM yang dibuat SIFO?" && DO_SERVICES=1 || DO_SERVICES=0
  ask_part "Hapus profil Vulkan/drop-in dan unit Ollama yang dibuat SIFO (binary/model tetap aman)?" && DO_OLLAMA=1 || DO_OLLAMA=0
  ask_part "Hapus helper global, sudoers, dan manager SIFO?" && DO_TOOLS=1 || DO_TOOLS=0
  ask_part "Hapus menu desktop dan ikon SIFO?" && DO_DESKTOP=1 || DO_DESKTOP=0
  ask_part "Hapus virtualenv, node_modules, cache build, cache TTS dan runtime sementara?" && DO_CACHE=1 || DO_CACHE=0
fi

# Purging the project while retaining its service, manager, or desktop launchers
# would leave broken integrations pointing at a directory that no longer exists.
if [ "$PURGE" -eq 1 ] && { [ "$DO_SERVICES" -ne 1 ] || [ "$DO_TOOLS" -ne 1 ] || [ "$DO_DESKTOP" -ne 1 ]; }; then
  fail "--purge tidak bisa mempertahankan service/helper/shortcut yang menunjuk ke folder proyek. Pilih Ya untuk ketiganya, atau batalkan --purge. / --purge cannot keep services, helpers, or desktop launchers that point to the project folder. Select Yes for all three, or cancel --purge."
fi

# Stop only SIFO-owned runtime units; never stop existing Ollama/Hermes services by name.
# Stop all known runtime units first so SQLite and application files are quiescent.
SYSTEM_UNITS=()
if [ "$DO_SERVICES" -eq 1 ]; then SYSTEM_UNITS+=(sifo-super-chat.service sifo-git-orchestrator.service sifo-litellm.service); fi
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
  for unit in litellm.service; do
    if [ "$DO_SERVICES" -eq 1 ] && [ -f "$APP_HOME/.config/systemd/user/$unit" ] && grep -Fq 'Description=LiteLLM Proxy (SIFO existing config)' "$APP_HOME/.config/systemd/user/$unit" && userctl cat "$unit" >/dev/null 2>&1 && userctl is-active --quiet "$unit"; then
      info "Stopping user unit: $unit"
      userctl stop "$unit" || warn "Could not stop user unit $unit"
    fi
  done
else
  info "User systemd bus unavailable; user units cannot be stopped now."
fi

# Stop only the exact OpenCode Web unit created by SIFO; preserve unrelated
# user units with the same generic service name and keep the OpenCode CLI/data.
OPENCODE_UNIT="$APP_HOME/.config/systemd/user/opencode-web.service"
if [ "$DO_SERVICES" -eq 1 ] && [ -f "$OPENCODE_UNIT" ] && \
   grep -Fqx 'Description=OpenCode Web (SIFO managed)' "$OPENCODE_UNIT" && \
   grep -Eq '^ExecStart=.*opencode.* serve ' "$OPENCODE_UNIT"; then
  if userctl cat opencode-web.service >/dev/null 2>&1; then
    userctl stop opencode-web.service || warn "Could not stop SIFO-managed OpenCode Web."
  fi
fi

# Stop only the OpenCode Web PID recorded by SIFO's own ecosystem manager.
# Verify the process command line before signalling it; never use pkill by name.
OPENCODE_PID_FILE="$APP_HOME/.local/state/sifo/opencode-web.pid"
if [ "$DO_CACHE" -eq 1 ] && [ -r "$OPENCODE_PID_FILE" ]; then
  OPENCODE_PID="$(cat "$OPENCODE_PID_FILE" 2>/dev/null || true)"
  if [[ "$OPENCODE_PID" =~ ^[0-9]+$ ]] && kill -0 "$OPENCODE_PID" 2>/dev/null; then
    OPENCODE_CMD="$(ps -p "$OPENCODE_PID" -o args= 2>/dev/null || true)"
    if [[ "$OPENCODE_CMD" == *opencode* ]]; then
      info "Stopping SIFO-managed OpenCode Web PID: $OPENCODE_PID"
      kill "$OPENCODE_PID" 2>/dev/null || true
      sleep 1
      OPENCODE_CMD="$(ps -p "$OPENCODE_PID" -o args= 2>/dev/null || true)"
      if [[ "$OPENCODE_CMD" == *opencode* ]]; then
        warn "OpenCode Web PID $OPENCODE_PID is still running; it was not force-killed."
      fi
    else
      warn "Recorded OpenCode PID no longer matches an OpenCode process; it was not signalled."
    fi
  fi
fi

# Full source/data archive before purge. Keep the backup outside the project tree.
if [ "$PURGE" -eq 1 ]; then
  as_app_user mkdir -p "$BACKUP_ROOT"
  as_app_user chmod 700 "$BACKUP_ROOT"
  BACKUP_ROOT="$(realpath -m "$BACKUP_ROOT")"
  [ "$BACKUP_ROOT" != "/" ] || fail "Backup directory cannot be the filesystem root."
  case "$BACKUP_ROOT/" in "$DIR/"*) fail "Backup directory must be outside the project folder." ;; esac
  ARCHIVE="$BACKUP_ROOT/sifo-project-$STAMP-$APP_UID-$BASHPID.tar.gz"
  ARCHIVE_EXCLUDES=(
    --exclude='./venv' --exclude='./.venv' --exclude='*/venv' --exclude='*/.venv'
    --exclude='./node_modules' --exclude='*/node_modules'
    --exclude='./__pycache__' --exclude='*/__pycache__'
    --exclude='./.pytest_cache' --exclude='*/.pytest_cache'
    --exclude='./.mypy_cache' --exclude='*/.mypy_cache'
    --exclude='./.ruff_cache' --exclude='*/.ruff_cache'
    --exclude='./.tox' --exclude='*/.tox' --exclude='./.nox' --exclude='*/.nox'
    --exclude='./.cache' --exclude='*/.cache'
    --exclude='./.vite' --exclude='*/.vite'
    --exclude='./.parcel-cache' --exclude='*/.parcel-cache'
    --exclude='./.turbo' --exclude='*/.turbo'
    --exclude='./.next' --exclude='*/.next'
    --exclude='./frontend/dist'
    --exclude='./brain_app/static/brain_app/frontend'
    --exclude='./staticfiles' --exclude='./run'
    --exclude='./frontend/public/fonts/tts'
    --exclude='./frontend/src/generated-tts-fonts.css'
    --exclude='*.pyc' --exclude='*.pyo' --exclude='*.log'
  )
  # Keep the main .git repository and nested vault Git history in the archive.
  # Exclude only rebuildable environments, caches and generated build output.
  if ! tar -czf "$ARCHIVE" "${ARCHIVE_EXCLUDES[@]}" -C "$DIR" .; then
    rm -f "$ARCHIVE"
    fail "Project backup failed. Nothing was purged."
  fi
  if ! gzip -t "$ARCHIVE" || ! tar -tzf "$ARCHIVE" >/dev/null; then
    rm -f "$ARCHIVE"
    fail "Backup archive verification failed. Nothing was purged."
  fi
  chmod 600 "$ARCHIVE"
  if [ "$(id -u)" -eq 0 ]; then chown "$APP_USER:$APP_GROUP" "$ARCHIVE"; fi
  if ! sha256sum "$ARCHIVE" > "$ARCHIVE.sha256"; then
    rm -f "$ARCHIVE" "$ARCHIVE.sha256"
    fail "Could not write backup checksum. Nothing was purged."
  fi
  chmod 600 "$ARCHIVE.sha256"
  if [ "$(id -u)" -eq 0 ]; then chown "$APP_USER:$APP_GROUP" "$ARCHIVE.sha256"; fi
  ok "Verified source/data/Git backup: $ARCHIVE"
  ok "SHA-256 checksum: $ARCHIVE.sha256"
fi

if [ "$DO_SERVICES" -eq 1 ]; then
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
remove_system_unit sifo-git-orchestrator.service
remove_system_unit sifo-litellm.service

# Remove only the exact lifecycle drop-ins used for the SIFO Git orchestrator.
# Unknown/custom drop-ins are deliberately preserved.
remove_exact_sifo_dropin() {
  local path="$1" expected="$2" dir
  [ -f "$path" ] || return 0
  if diff -q "$path" <(printf '%b' "$expected") >/dev/null 2>&1; then
    $SUDO rm -f -- "$path"
    ok "Removed SIFO Git lifecycle drop-in: $path"
    dir="$(dirname "$path")"
    $SUDO rmdir "$dir" 2>/dev/null || true
  else
    warn "Preserving unrecognized systemd drop-in: $path"
  fi
}
remove_exact_sifo_dropin \
  /etc/systemd/system/sifo-super-chat.service.d/20-sifo-git-orchestrator.conf \
  '[Unit]\nRequires=sifo-git-orchestrator.service\nAfter=sifo-git-orchestrator.service\nPropagatesStopTo=sifo-git-orchestrator.service\n'
remove_exact_sifo_dropin \
  /etc/systemd/system/sifo-git-orchestrator.service.d/20-sifo-super-chat.conf \
  '[Unit]\nPartOf=sifo-super-chat.service\n'
$SUDO systemctl daemon-reload

# Remove timestamped copies of these exact SIFO unit files left by the installer.
for unit in sifo-super-chat.service sifo-git-orchestrator.service sifo-litellm.service; do
  base="/etc/systemd/system/$unit"
  for backup in "$base".backup.*; do
    [ -f "$backup" ] || continue
    if $SUDO grep -Fq "WorkingDirectory=$DIR" "$backup" || \
       $SUDO grep -Fq "ExecStart=$DIR/" "$backup" || \
       $SUDO grep -Fq 'Description=SIFO' "$backup"; then
      $SUDO rm -f "$backup"
      ok "Removed SIFO unit backup: $backup"
    fi
  done
done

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

# Remove only the exact OpenCode Web unit generated by sifo-ecosystem.sh.
OPENCODE_UNIT="$USER_UNIT_DIR/opencode-web.service"
if [ -f "$OPENCODE_UNIT" ] && \
   grep -Fqx 'Description=OpenCode Web (SIFO managed)' "$OPENCODE_UNIT" && \
   grep -Eq '^ExecStart=.*opencode.* serve ' "$OPENCODE_UNIT"; then
  userctl disable opencode-web.service >/dev/null 2>&1 || true
  OPENCODE_WANTS="$USER_UNIT_DIR/default.target.wants/opencode-web.service"
  if [ -L "$OPENCODE_WANTS" ] && [ "$(readlink -f "$OPENCODE_WANTS")" = "$(readlink -f "$OPENCODE_UNIT")" ]; then
    rm -f "$OPENCODE_WANTS"
  fi
  rm -f "$OPENCODE_UNIT"
  ok "Removed SIFO-managed OpenCode Web unit; OpenCode CLI, configuration and data were preserved."
elif [ -f "$OPENCODE_UNIT" ]; then
  info "Preserved user OpenCode unit because it is not positively identified as SIFO-created."
fi
userctl daemon-reload >/dev/null 2>&1 || true
fi

if [ "$DO_OLLAMA" -eq 1 ]; then
# Identify the current SIFO drop-in by its explicit marker when available, or
# by the full distinctive profile written by install.sh (older installer versions
# omitted the marker). Require several settings together to avoid deleting a
# user-owned Ollama override that merely enables Vulkan.
is_sifo_ollama_dropin() {
  local file="$1"
  if $SUDO grep -q '^# Managed by SIFO:' "$file"; then
    return 0
  fi
  $SUDO grep -Fqx 'Environment="OLLAMA_HOST=0.0.0.0:11434"' "$file" && \
  $SUDO grep -Fqx 'Environment="OLLAMA_VULKAN=1"' "$file" && \
  $SUDO grep -Fqx 'Environment="OLLAMA_KV_CACHE_TYPE=q4_0"' "$file" && \
  $SUDO grep -Fqx 'Environment="OLLAMA_CONTEXT_LENGTH=262144"' "$file" && \
  $SUDO grep -Fqx 'MemoryMax=6500M' "$file"
}
# Remove the SIFO Vulkan drop-in and restore the newest backup. Never delete an
# override that lacks both the explicit marker and the exact SIFO profile.
OLLAMA_DROPIN_DIR="/etc/systemd/system/ollama.service.d"
OLLAMA_DROPIN_CHANGED=0
for name in zzzzzzzz-sifo-vulkan.conf zzzzzzz-sifo-vulkan.conf zzzzzz-sifo-vulkan.conf zzzzz-sifo-vulkan.conf zz-sifo-vulkan.conf 90-sifo-backend.conf; do
  current="$OLLAMA_DROPIN_DIR/$name"
  [ -f "$current" ] || continue
  if ! is_sifo_ollama_dropin "$current"; then
    info "Preserved non-SIFO Ollama drop-in: $name"
    continue
  fi
  backups=()
  while IFS= read -r -d '' item; do backups+=("$item"); done < <($SUDO find "$OLLAMA_DROPIN_DIR" -maxdepth 1 -type f -name "$name.backup.*" -print0 2>/dev/null || true)
  latest=""
  if [ "${#backups[@]}" -gt 0 ]; then
    while IFS= read -r candidate; do
      [ -n "$candidate" ] || continue
      if ! is_sifo_ollama_dropin "$candidate"; then
        latest="$candidate"
        break
      fi
    done < <(printf '%s\n' "${backups[@]}" | sort -r)
  fi
  if [ -n "$latest" ]; then
    $SUDO cp -a "$latest" "$current"
    ok "Restored previous non-SIFO Ollama drop-in from $latest"
  else
    $SUDO rm -f "$current"
    ok "Removed SIFO Ollama drop-in: $name"
    if [ "${#backups[@]}" -gt 0 ]; then
      warn "Only SIFO-profile backups were found for $name; those backup files were kept inactive for manual inspection."
    fi
  fi
  OLLAMA_DROPIN_CHANGED=1
done
# The installer creates this unit only when no Ollama service existed beforehand.
# Remove it only when its exact SIFO ownership marker is still present. Keep
# /usr/bin/ollama, libraries, /usr/share/ollama and all model data untouched.
OLLAMA_SYSTEM_UNIT="/etc/systemd/system/ollama.service"
if $SUDO test -f "$OLLAMA_SYSTEM_UNIT" && \
   $SUDO grep -Fqx 'Description=Ollama Service (Vulkan-only managed by SIFO)' "$OLLAMA_SYSTEM_UNIT"; then
  $SUDO systemctl disable ollama.service >/dev/null 2>&1 || true
  $SUDO rm -f "$OLLAMA_SYSTEM_UNIT"
  ok "Removed the SIFO-created Ollama systemd unit; Ollama binary and model store were preserved."
fi

if [ "$OLLAMA_DROPIN_CHANGED" -eq 1 ] || \
   { $SUDO test ! -f "$OLLAMA_SYSTEM_UNIT" && $SUDO test -d "$OLLAMA_DROPIN_DIR"; }; then
  $SUDO systemctl daemon-reload || true
fi
if $SUDO test -d "$OLLAMA_DROPIN_DIR"; then
  $SUDO rmdir "$OLLAMA_DROPIN_DIR" 2>/dev/null || true
fi

# Remove the exact resumable Ollama installer archive cache created by SIFO.
if $SUDO test -d /var/cache/sifo/ollama; then
  $SUDO rm -f /var/cache/sifo/ollama/ollama-linux-amd64.tar.zst
  $SUDO rmdir /var/cache/sifo/ollama 2>/dev/null || true
  $SUDO rmdir /var/cache/sifo 2>/dev/null || true
  ok "Removed SIFO's cached Ollama installer archive."
fi

fi

if [ "$DO_TOOLS" -eq 1 ]; then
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

fi

if [ "$DO_DESKTOP" -eq 1 ]; then
# Remove launchers/icons for the application account and the obsolete system-wide entry.
if [ -f "$DIR/sifo-desktop.sh" ]; then
  as_app_user env HOME="$APP_HOME" SIFO_LANG="$LANG_CODE" bash "$DIR/sifo-desktop.sh" --remove || warn "Desktop menu cleanup reported a warning."
fi
$SUDO rm -f /usr/share/applications/sifo-super-chat.desktop
$SUDO systemctl daemon-reload || true
fi

if [ "$DO_CACHE" -eq 1 ]; then
# Remove SIFO-only user cache/state directories; shared pip/npm/Hugging Face caches
# are intentionally preserved because other applications may use them.
rm -rf -- "$APP_HOME/.cache/sifo-super-chat" "$APP_HOME/.cache/sifo" 2>/dev/null || true
rm -f "$OPENCODE_PID_FILE" 2>/dev/null || true
rmdir "$APP_HOME/.local/state/sifo" "$APP_HOME/.local/state" 2>/dev/null || true
rmdir "$APP_HOME/.cache" 2>/dev/null || true

clean_project_caches() {
  local target
  local known_paths=(
    "$DIR/venv" "$DIR/.venv" "$DIR/node_modules"
    "$DIR/frontend/node_modules" "$DIR/rebuild/node_modules"
    "$DIR/rebuild/frontend/node_modules"
    "$DIR/.pytest_cache" "$DIR/.mypy_cache" "$DIR/.ruff_cache"
    "$DIR/.tox" "$DIR/.nox" "$DIR/.cache" "$DIR/.coverage_cache"
    "$DIR/frontend/.vite" "$DIR/frontend/.cache"
    "$DIR/frontend/dist"
    "$DIR/brain_app/static/brain_app/frontend" "$DIR/staticfiles"
    "$DIR/frontend/public/fonts/tts"
    "$DIR/frontend/src/generated-tts-fonts.css"
    "$DIR/run" "$DIR/htmlcov" "$DIR/.coverage"
  )
  for target in "${known_paths[@]}"; do
    if [ -e "$target" ] || [ -L "$target" ]; then
      rm -rf -- "$target"
      ok "Removed generated SIFO path: ${target#"$DIR"/}"
    fi
  done

  # Sweep nested Python/Node/build caches from code directories, but never
  # descend into Git history or user-data directories (vaults/ and models/).
  find "$DIR" \
    -path "$DIR/.git" -prune -o \
    -path "$DIR/vaults" -prune -o \
    -path "$DIR/models" -prune -o \
    -type d \( -name node_modules -o -name venv -o -name .venv -o -name __pycache__ -o -name .pytest_cache \
      -o -name .mypy_cache -o -name .ruff_cache -o -name .tox -o -name .nox \
      -o -name .cache -o -name .vite -o -name .parcel-cache -o -name .turbo -o -name .next \) \
      -prune -exec rm -rf -- {} + 2>/dev/null || true
  find "$DIR" \
    -path "$DIR/.git" -prune -o \
    -path "$DIR/vaults" -prune -o \
    -path "$DIR/models" -prune -o \
    -type f \( -name '*.pyc' -o -name '*.pyo' -o -name '*.swp' -o -name '*.swo' \
      -o -name '.DS_Store' -o -name 'npm-debug.log*' -o -name '.eslintcache' \) \
      -delete 2>/dev/null || true

  # Remove only temporary logs/PIDs generated by SIFO's runtime controller.
  if [ -d "$DIR/run" ]; then
    find "$DIR/run" -maxdepth 1 -type f \( -name '*.log' -o -name '*.pid' -o -name '*.kita' -o -name '*.sock' \) -delete 2>/dev/null || true
    rmdir "$DIR/run" 2>/dev/null || true
  fi
  # Remove the generated static parent only when it is empty.
  rmdir "$DIR/brain_app/static/brain_app" "$DIR/brain_app/static" 2>/dev/null || true
  ok "Project-local virtualenvs, node_modules, Python caches, build output, TTS font cache and runtime files have been cleaned."
}

if [ "$PURGE" -eq 1 ]; then
  cd /
  $SUDO rm -rf --one-file-system -- "$DIR"
  ok "Project directory removed after verified backup."
elif [ "$DO_CACHE" -eq 1 ]; then
  clean_project_caches
  say "Source dan data pengguna dipertahankan; cache lokal dan dependency hasil instalasi sudah dibersihkan: $DIR" "Source and user data preserved; local caches and installed dependencies were removed: $DIR"
else
  say "Cache dan dependency proyek dipertahankan sesuai pilihan." "Project caches and dependencies were preserved as selected."
fi
fi

# --purge is independent from the optional cache-cleanup selection. In manual
# mode the user may keep home-directory caches while still purging the project.
if [ "$PURGE" -eq 1 ] && [ "$DO_CACHE" -eq 0 ]; then
  cd /
  $SUDO rm -rf --one-file-system -- "$DIR"
  ok "Project directory removed after verified backup."
fi

say "Pembersihan SIFO selesai sesuai pilihan. Runtime Ollama/Hermes eksternal dan model AI tidak dihapus." "SIFO cleanup completed as selected. External Ollama/Hermes runtimes and AI models were not deleted."
