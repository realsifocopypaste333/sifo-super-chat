#!/usr/bin/env bash
set -Eeuo pipefail

# Restore SIFO local-provider integration and the normal companion-service view.
# Never install, remove, disable, or reconfigure external runtimes. The final
# SIFO start-all only starts services already detected by the ecosystem manager.

DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
if [[ ! -f "$DIR/manage.py" ]]; then
  printf '[ERROR] Jalankan skrip ini dari clone SIFO yang berisi manage.py dan brain_config.json.\n' >&2
  exit 1
fi
if (( EUID != 0 )); then
  printf '[ERROR] Jalankan: sudo bash restore-local-ai-providers.sh\n' >&2
  exit 1
fi

RUN_USER="${SUDO_USER:-$(stat -c '%U' "$DIR")}"
APP_HOME="$(getent passwd "$RUN_USER" | cut -d: -f6)"
APP_HOME="${APP_HOME:-$(dirname "$DIR")}"
STAMP="$(date +%Y%m%d-%H%M%S)"
CHANGED=0

printf '=== RESTORE SIFO PROVIDERS + HERMES/OPENCODE ECOSYSTEM ===\n'

# 1) Restore the exact pre-standalone provider config. The old installer saved
# this file before changing Ollama/LiteLLM to OpenAI. Never guess a provider.
python3 - "$DIR/brain_config.json" "$RUN_USER" "$STAMP" <<'PY'
import json
import os
import pathlib
import pwd
import shutil
import stat
import sys
import tempfile

config = pathlib.Path(sys.argv[1])
run_user = sys.argv[2]
stamp = sys.argv[3]
current = {}
if config.is_symlink():
    print("[WARN] brain_config.json berupa symlink; konfigurasi provider dibiarkan aman.")
elif config.is_file():
    try:
        value = json.loads(config.read_text(encoding="utf-8"))
        if isinstance(value, dict):
            current = value
    except (OSError, json.JSONDecodeError):
        pass

provider = str(current.get("provider") or "").strip().lower()
model = str(current.get("model") or "").strip().lower()
backups = sorted(
    config.parent.glob(config.name + ".before-standalone-*"),
    key=lambda item: item.stat().st_mtime,
    reverse=True,
)
if provider in {"ollama", "litellm"}:
    print(f"[OK] brain_config.json sudah memakai provider {provider}; tidak diubah.")
elif provider in {"openai", "custom_openai"} and model == "gpt-4o-mini":
    restored = None
    for backup in backups:
        try:
            candidate = json.loads(backup.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if (
            isinstance(candidate, dict)
            and str(candidate.get("provider") or "").strip().lower() in {"ollama", "litellm"}
        ):
            restored = (backup, candidate)
            break
    if restored is None:
        print("[WARN] Backup provider sebelum standalone tidak ditemukan; brain_config.json dibiarkan aman.")
    else:
        backup, data = restored
        metadata = config.stat()
        saved = config.with_name(config.name + ".before-provider-restore-" + stamp)
        shutil.copy2(config, saved)
        fd, temporary = tempfile.mkstemp(prefix=config.name + ".", suffix=".tmp", dir=str(config.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(data, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(temporary, stat.S_IMODE(metadata.st_mode))
            os.chown(temporary, metadata.st_uid, metadata.st_gid)
            os.replace(temporary, config)
        except Exception:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass
            raise
        print(f"[OK] Konfigurasi provider dipulihkan dari {backup.name}.")
        print(f"[OK] Konfigurasi sebelumnya dicadangkan sebagai {saved.name}.")
else:
    print(f"[INFO] Provider saat ini '{provider or 'belum ditetapkan'}' tidak cocok dengan migrasi lama; konfigurasi tidak diubah.")
PY

# 2) Remove only the installer-owned flags from .env. Keep every other line,
# key, credential, provider setting, and comment untouched.
if [[ -f "$DIR/.env" && ! -L "$DIR/.env" ]]; then
  python3 - "$DIR/.env" "$STAMP" <<'PY'
import os
import pathlib
import shutil
import stat
import sys
import tempfile

path = pathlib.Path(sys.argv[1])
stamp = sys.argv[2]
text = path.read_text(encoding="utf-8")
lines = text.splitlines()
blocked = {"SIFO_STANDALONE", "SIFO_EMBEDDINGS", "SIFO_PROMPT_COMPRESSION"}
kept = [
    line for line in lines
    if not (
        "=" in line
        and not line.lstrip().startswith("#")
        and line.split("=", 1)[0].strip() in blocked
    )
]
if len(kept) == len(lines):
    print("[OK] .env tidak memiliki flag pembatas provider.")
else:
    metadata = path.stat()
    backup = path.with_name(path.name + ".before-provider-restore-" + stamp)
    shutil.copy2(path, backup)
    fd, temporary = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write("\n".join(kept) + "\n")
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
    print(f"[OK] Flag pembatas provider dihapus dari .env; backup: {backup.name}.")
PY
else
  printf '[INFO] .env tidak ditemukan atau berupa symlink; tidak disentuh.\n'
fi

# 3) Remove only the two environment overrides written by the old standalone
# installer from the SIFO service and its own drop-ins. Backup each changed file.
python3 - "$STAMP" <<'PY'
import glob
import os
import pathlib
import shutil
import sys
import tempfile

stamp = sys.argv[1]
paths = [pathlib.Path("/etc/systemd/system/sifo-super-chat.service")]
for pattern in (
    "/etc/systemd/system/sifo-super-chat.service.d/*.conf",
    "/etc/systemd/system/sifo-super-chat.service.d/*.service",
):
    paths.extend(pathlib.Path(item) for item in glob.glob(pattern))

blocked = {"SIFO_STANDALONE", "SIFO_EMBEDDINGS"}
changed = 0
for path in paths:
    if not path.is_file() or path.is_symlink():
        continue
    original = path.read_text(encoding="utf-8")
    output = []
    for line in original.splitlines():
        stripped = line.strip()
        remove = False
        if stripped.startswith("Environment="):
            assignment = stripped.split("=", 1)[1].strip().strip('"').strip("'")
            key = assignment.split("=", 1)[0].strip()
            remove = key in blocked and assignment in {
                "SIFO_STANDALONE=1", "SIFO_EMBEDDINGS=off"
            }
        if not remove:
            output.append(line)
    updated = "\n".join(output) + ("\n" if output else "")
    if updated == original:
        continue
    metadata = path.stat()
    backup = path.with_name(path.name + ".before-provider-restore-" + stamp)
    shutil.copy2(path, backup)
    fd, temporary = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(updated)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, metadata.st_mode & 0o7777)
        os.chown(temporary, metadata.st_uid, metadata.st_gid)
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise
    changed += 1
    print(f"[OK] Flag standalone dihapus dari {path}; backup: {backup.name}.")
if changed == 0:
    print("[OK] Tidak ada override standalone pada unit SIFO.")
PY

# 4) Restore the normal SIFO ecosystem view. The old standalone installer
# wrote this marker; sifo-ctl treated it as "hide all companion services".
# Back it up, then remove ONLY known restrictive profile markers.
PROFILE_DIR="$APP_HOME/.config/sifo"
PROFILE_FILE="$PROFILE_DIR/install-profile"
if [[ -L "$PROFILE_DIR" || -L "$PROFILE_FILE" ]]; then
  printf '[ERROR] Profil SIFO berupa symlink; pemulihan profil dibatalkan dengan aman.\n' >&2
  exit 1
fi
if [[ -f "$PROFILE_FILE" ]]; then
  PROFILE_VALUE="$(tr -d '\r\n' < "$PROFILE_FILE")"
  case "$PROFILE_VALUE" in
    standalone|core)
      PROFILE_BACKUP="$PROFILE_FILE.before-ecosystem-restore-$STAMP"
      cp -a -- "$PROFILE_FILE" "$PROFILE_BACKUP"
      rm -f -- "$PROFILE_FILE"
      printf '[OK] Pembatas profil "%s" dilepas; salinan disimpan: %s\n' "$PROFILE_VALUE" "$PROFILE_BACKUP"
      ;;
    *)
      printf '[INFO] Profil SIFO "%s" tidak termasuk penanda pembatas; dipertahankan.\n' "$PROFILE_VALUE"
      ;;
  esac
else
  printf '[OK] Tidak ada penanda profil mandiri yang membatasi ekosistem.\n'
fi

# Preserve a user's existing manual component selection. If no selection was
# ever saved, use "all": the manager will START only components it can detect;
# it will not install absent Hermes/OpenCode/Bridge packages or units.
START_COMPONENTS="$PROFILE_DIR/start-components"
if [[ -L "$START_COMPONENTS" ]]; then
  printf '[ERROR] start-components berupa symlink; tidak diubah.\n' >&2
  exit 1
elif [[ -s "$START_COMPONENTS" ]]; then
  printf '[OK] Pilihan komponen sebelumnya dipertahankan: %s\n' "$(tr '\n' ' ' < "$START_COMPONENTS")"
else
  install -d -o "$RUN_USER" -g "$(id -gn "$RUN_USER")" -m 0755 "$PROFILE_DIR"
  START_TMP="$(mktemp)"
  printf 'all\n' > "$START_TMP"
  install -o "$RUN_USER" -g "$(id -gn "$RUN_USER")" -m 0644 "$START_TMP" "$START_COMPONENTS"
  rm -f -- "$START_TMP"
  printf '[OK] Profil ekosistem default dibuat: semua komponen yang SUDAH TERPASANG boleh dijalankan; yang belum ada dilewati.\n'
fi

# 5) Reload/restart SIFO and ask its manager to start already-installed
# companions. Missing services are skipped; this script never installs them.
if command -v systemctl >/dev/null 2>&1 && systemctl cat sifo-super-chat.service >/dev/null 2>&1; then
  systemctl daemon-reload
fi
if [[ -x "$DIR/sifo-ctl.sh" ]]; then
  if SUDO_USER="${RUN_USER}" HOME="${APP_HOME}" SIFO_LANG="${SIFO_LANG:-id}" bash "$DIR/sifo-ctl.sh" start-all; then
    printf '[OK] SIFO dan komponen ekosistem yang tersedia sudah diminta berjalan.\n'
  else
    printf '[WARN] Sebagian komponen tidak berhasil berjalan; tidak ada instalasi/penghapusan/disable yang dilakukan. Periksa status SIFO.\n' >&2
  fi
elif command -v systemctl >/dev/null 2>&1 && systemctl cat sifo-super-chat.service >/dev/null 2>&1; then
  systemctl restart sifo-super-chat.service
  systemctl is-active --quiet sifo-super-chat.service
  printf '[OK] SIFO Super Chat direstart.\n'
else
  printf '[WARN] sifo-ctl.sh/unit SIFO tidak ditemukan; konfigurasi dipulihkan tetapi layanan tidak direstart otomatis.\n' >&2
fi

printf '\n[SELESAI] Tidak ada layanan eksternal yang diinstal, dihapus, dinonaktifkan, atau dikonfigurasi ulang.\n'
printf '[INFO] Komponen existing boleh dijalankan oleh manager SIFO; tidak ada yang diinstal ulang, dihapus, dinonaktifkan, atau dikonfigurasi ulang. Komponen yang tidak ada dilewati.\n'
