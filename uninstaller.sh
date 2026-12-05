#!/usr/bin/env bash
# SIFO Super Chat safe uninstaller — preserve data by default.
# Third-party software (Ollama, system-wide Python, databases outside this tree) is never removed.
set -Eeuo pipefail

DIR="$(cd "$(dirname "\${BASH_SOURCE[0]}")" && pwd -P)"
LANG="\${SIFO_LANG:-id}"
ASSUME_YES=0
PURGE=0
for arg in "$@"; do
  case "$arg" in
    --yes|-y|--ya) ASSUME_YES=1 ;;
    --purge) PURGE=1 ;;
    --keep-data) PURGE=0 ;;
    --lang=id) LANG=id ;;
    --lang=en) LANG=en ;;
    --help|-h)
      echo "Usage: bash uninstaller.sh [--yes] [--purge|--keep-data] [--lang=id|--lang=en]"
      echo "--yes       Remove SIFO services without prompts; data is kept by default."
      echo "--purge     Back up selected user data, then remove the project directory."
      echo "--keep-data Remove services and shortcuts only (default)."
      exit 0 ;;
    *) echo "Unknown option: $arg" >&2; exit 2 ;;
  esac
done

if [ "$(id -u)" -eq 0 ]; then SUDO=""; else
  command -v sudo >/dev/null 2>&1 || { echo "sudo diperlukan untuk menghapus unit systemd." >&2; exit 2; }
  SUDO="sudo"
fi
APP_USER="${SUDO_USER:-$(id -un)}"
APP_HOME="$(getent passwd "$APP_USER" | cut -d: -f6)"
[ -n "$APP_HOME" ] || APP_HOME="$HOME"
if [ "$PURGE" -eq 1 ] && [ "$ASSUME_YES" -eq 0 ] && [ ! -t 0 ]; then
  echo "--purge membutuhkan terminal interaktif atau --yes." >&2
  exit 2
fi

say() { if [ "$LANG" = "en" ]; then printf '%s\n' "$2"; else printf '%s\n' "$1"; fi; }
ok() { printf '[OK] %s\n' "$*"; }
info() { printf '[SIFO] %s\n' "$*"; }
fail() { printf '[ERROR] %s\n' "$*" >&2; exit 1; }

cat <<'BANNER'
   ____  ___ ___________   ___  _   _ ____
  / ___|/ _ \__  / ____| |_ _|| \ | |  _ \
  \___ \ (_) |/ /|  _|    | ||  \| | | | |
   ___) \__, / / | |___   | || |\  | |_| |
  |____/  /_//_/ |_____| | ||_| \_|____/
BANNER
say "Pencopotan aman SIFO — data dipertahankan secara default." "Safe SIFO removal — data is preserved by default."
echo
say "Yang dihapus: layanan systemd SIFO dan shortcut desktop SIFO." "Will remove: SIFO systemd services and SIFO desktop shortcut."
say "Yang dipertahankan: Ollama, model AI, .env, database, vaults, model suara, dan folder proyek." "Will preserve: Ollama, AI models, .env, databases, vaults, voice models and project directory."
if [ "$PURGE" -eq 1 ]; then
  say "PERINGATAN: --purge akan menghapus seluruh folder proyek setelah backup data." "WARNING: --purge deletes the entire project directory after backing up data."
fi
echo

if [ "$ASSUME_YES" -eq 0 ]; then
  [ -t 0 ] || fail "Terminal interaktif diperlukan. Untuk layanan saja gunakan --yes."
  read -r -p "$(if [ "$LANG" = en ]; then echo 'Continue removing SIFO services? [y/N] '; else echo 'Lanjut menghapus layanan SIFO? [y/N] '; fi)" answer
  case "$answer" in y|Y|ya|YA|yes|YES) ;; *) say "Dibatalkan; tidak ada perubahan." "Cancelled; no changes made."; exit 0 ;; esac
  if [ "$PURGE" -eq 0 ]; then
    read -r -p "$(if [ "$LANG" = en ]; then echo 'Also permanently remove the project folder? Type PURGE to confirm: '; else echo 'Hapus permanen folder proyek juga? Ketik PURGE untuk konfirmasi: '; fi)" confirm
    [ "$confirm" = "PURGE" ] && PURGE=1
  fi
fi

if [ "$PURGE" -eq 1 ]; then
  [ -d "$DIR" ] || fail "Project directory does not exist: $DIR"
  [ "$DIR" != "/" ] && [ "$DIR" != "/home" ] && [ "$DIR" != "/root" ] || fail "Refusing to purge an unsafe directory path."
  BACKUP_ROOT="\${SIFO_BACKUP_DIR:-$HOME/sifo-backups}"
  mkdir -p "$BACKUP_ROOT"
  chmod 700 "$BACKUP_ROOT"
  STAMP="$(date +%Y%m%d-%H%M%S)"
  ARCHIVE="$BACKUP_ROOT/sifo-data-$STAMP-$$.tar.gz"
  backup_items=()
  for item in .env brain_config.json db.sqlite3 brain.db brain.db-wal brain.db-shm vaults models backup; do
    [ -e "$DIR/$item" ] && backup_items+=("$item")
  done
  [ "\${#backup_items[@]}" -gt 0 ] || fail "Tidak ada data proyek yang ditemukan untuk dicadangkan."
  tar -czf "$ARCHIVE" -C "$DIR" "\${backup_items[@]}" || {
    rm -f "$ARCHIVE"
    fail "Backup gagal. Folder proyek tidak dihapus."
  }
  chmod 600 "$ARCHIVE"
  ok "Backup dibuat: $ARCHIVE"
fi

# Remove only the dedicated shutdown privilege and helper installed by SIFO.
$SUDO rm -f /etc/sudoers.d/sifo-system-stop /usr/local/sbin/sifo-system-stop
for unit in sifo-super-chat.service sifo-litellm.service; do
  if $SUDO test -f "/etc/systemd/system/$unit"; then
    $SUDO systemctl disable --now "$unit" >/dev/null 2>&1 || true
    $SUDO rm -f "/etc/systemd/system/$unit"
    ok "Removed $unit"
  else
    info "Not installed: $unit"
  fi
done
# Remove only SIFO-owned Ollama Vulkan drop-ins. Restore the latest
# timestamped backups when present; never remove Ollama or its model store.
OLLAMA_DROPIN_DIR="/etc/systemd/system/ollama.service.d"
for OLLAMA_DROPIN_NAME in "zzzzzz-sifo-vulkan.conf" "override.conf" "zz-sifo-vulkan.conf" "90-sifo-backend.conf"; do
  OLLAMA_DROPIN="$OLLAMA_DROPIN_DIR/$OLLAMA_DROPIN_NAME"
  backups=()
  while IFS= read -r -d '' item; do backups+=("$item"); done < <($SUDO find "$OLLAMA_DROPIN_DIR" -maxdepth 1 -type f -name "$OLLAMA_DROPIN_NAME.backup.*" -print0 2>/dev/null || true)
  if $SUDO test -f "$OLLAMA_DROPIN" && ! $SUDO grep -q '^# Managed by SIFO:' "$OLLAMA_DROPIN"; then
    info "Preserved non-SIFO Ollama drop-in: $OLLAMA_DROPIN_NAME"
    continue
  fi
  if [ "${#backups[@]}" -gt 0 ]; then
    latest="$(printf '%s\\n' "${backups[@]}" | sort | tail -n 1)"
    $SUDO cp -a "$latest" "$OLLAMA_DROPIN"
    ok "Restored previous Ollama drop-in: $OLLAMA_DROPIN_NAME"
    OLLAMA_DROPIN_CHANGED=1
  elif $SUDO test -f "$OLLAMA_DROPIN"; then
    $SUDO rm -f "$OLLAMA_DROPIN"
    info "Removed SIFO-owned Ollama drop-in: $OLLAMA_DROPIN_NAME"
    OLLAMA_DROPIN_CHANGED=1
  fi
done
if [ "${OLLAMA_DROPIN_CHANGED:-0}" = "1" ]; then
  $SUDO systemctl daemon-reload
  info "Ollama will read the restored settings on its next restart; it was not stopped."
fi

if [ -f "$DIR/sifo-desktop.sh" ]; then
  if [ "$(id -un)" = "$APP_USER" ]; then
    HOME="$APP_HOME" SIFO_LANG="$LANG" bash "$DIR/sifo-desktop.sh" --remove || info "Desktop shortcut cleanup reported a warning."
  else
    $SUDO -u "$APP_USER" env HOME="$APP_HOME" SIFO_LANG="$LANG" bash "$DIR/sifo-desktop.sh" --remove || info "Desktop shortcut cleanup reported a warning."
  fi
fi
if [ -f /usr/share/applications/sifo-super-chat.desktop ]; then
  $SUDO rm -f /usr/share/applications/sifo-super-chat.desktop
fi

if [ "$PURGE" -eq 1 ]; then
  cd /
  rm -rf -- "$DIR"
  ok "Project directory removed after backup."
else
  say "Folder proyek dan semua data dipertahankan: $DIR" "Project folder and all data preserved: $DIR"
fi

say "SIFO berhasil dicopot. Ollama dan modelnya tidak disentuh." "SIFO services removed. Ollama and its models were not touched."
