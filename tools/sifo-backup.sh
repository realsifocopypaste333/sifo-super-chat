#!/usr/bin/env bash
# SIFO unified local backup: complete Git worktree + consistent SQLite snapshots + lightweight 7z.
set -Eeuo pipefail
umask 077

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd -P)"
ACTION="${1:-backup}"
[[ $# -eq 0 ]] || shift
BACKUP_DIR="${SIFO_BACKUP_DIR:-$HOME/Backups/SIFO}"
KEEP="${SIFO_BACKUP_KEEP:-7}"
LOCK_FILE=""

die(){ printf 'ERROR: %s\n' "$*" >&2; exit 2; }
log(){ printf '[SIFO BACKUP] %s\n' "$*"; }
need(){ command -v "$1" >/dev/null 2>&1 || die "Perintah '$1' belum tersedia. Pasang paket yang diperlukan terlebih dahulu."; }

case "$ACTION" in
  backup)
    [[ $# -eq 0 ]] || die "Penggunaan: bash tools/sifo-backup.sh [backup|install-timer|status]"
    need rsync
    need python3
    need flock
    [[ "$KEEP" =~ ^[1-9][0-9]?$ ]] || die "SIFO_BACKUP_KEEP harus 1-99."
    [[ "$BACKUP_DIR" != "$ROOT" && "$BACKUP_DIR" != "$ROOT/"* ]] || die "Folder backup harus berada di luar repository."
    mkdir -p "$BACKUP_DIR"
    chmod 700 "$BACKUP_DIR"
    LOCK_FILE="$BACKUP_DIR/.sifo-backup.lock"
    exec 9>"$LOCK_FILE"
    flock -n 9 || die "Backup lain sedang berjalan; proses baru dilewati."
    STAMP="$(date +%Y%m%d-%H%M%S)"
    ARCHIVE="$BACKUP_DIR/sifo-complete-$STAMP.7z"
    STAGE="$(mktemp -d "${TMPDIR:-/tmp}/sifo-backup.XXXXXXXX")"
    trap 'rm -rf -- "$STAGE"' EXIT

    log "Menyalin seluruh working tree dan riwayat Git..."
    rsync -a --safe-links \
      --exclude='node_modules/' --exclude='.venv/' --exclude='venv/' \
      --exclude='__pycache__/' --exclude='.pytest_cache/' --exclude='.mypy_cache/' \
      --exclude='.ruff_cache/' --exclude='.cache/' --exclude='models/' \
      --exclude='staticfiles/' --exclude='*.db' --exclude='*.db3' \
      --exclude='*.sqlite' --exclude='*.sqlite3' --exclude='*-wal' \
      --exclude='*-shm' --exclude='*-journal' \
      "$ROOT/" "$STAGE/repository/"

    log "Membuat snapshot konsisten semua database SQLite..."
    python3 - "$ROOT" "$STAGE/repository" "$STAMP" <<'PY'
import hashlib, json, os, sqlite3, sys
from pathlib import Path
source_root, stage_root, stamp = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
skip = {".git", "node_modules", ".venv", "venv", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".cache", "models", "staticfiles"}
suffixes = {".db", ".db3", ".sqlite", ".sqlite3"}
records = []
for base, dirs, files in os.walk(source_root, followlinks=False):
    dirs[:] = [d for d in dirs if d not in skip and not os.path.islink(os.path.join(base, d))]
    for name in files:
        src = Path(base) / name
        rel = src.relative_to(source_root)
        if any(part in skip for part in rel.parts) or name.endswith(("-wal", "-shm", "-journal")):
            continue
        try:
            with src.open("rb") as f:
                magic = f.read(16)
            if src.suffix.lower() not in suffixes and magic != b"SQLite format 3\x00":
                continue
            if magic != b"SQLite format 3\x00":
                continue
            dest = stage_root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            uri = src.resolve().as_uri() + "?mode=ro"
            with sqlite3.connect(uri, uri=True, timeout=30) as db_src:
                with sqlite3.connect(str(dest), timeout=30) as db_dst:
                    db_src.backup(db_dst, pages=256, sleep=0.05)
                    try:
                        check = db_dst.execute("PRAGMA integrity_check").fetchone()[0]
                        if check != "ok":
                            raise RuntimeError(f"integrity_check: {check}")
                    except sqlite3.DatabaseError as exc:
                        # vec0 virtual tables need sqlite-vec loaded; backup() itself
                        # remains online and consistent even when system Python lacks it.
                        if "no such module" not in str(exc).lower():
                            raise
            digest = hashlib.sha256()
            with dest.open("rb") as f:
                for chunk in iter(lambda: f.read(1024 * 1024), b""):
                    digest.update(chunk)
            records.append({"path": str(rel), "size_bytes": dest.stat().st_size, "sha256": digest.hexdigest()})
            print(f"  SQLite: {rel}")
        except Exception as exc:
            raise SystemExit(f"Snapshot SQLite gagal untuk {rel}: {exc}")
if not records:
    print("  Tidak ditemukan database SQLite; arsip tetap berisi Git dan working tree.")
manifest = {
    "format": "SIFO complete backup v1",
    "created_at": stamp,
    "source": str(source_root),
    "sqlite_databases": records,
    "contents": ["complete working tree", "Git metadata and local history", "online SQLite snapshots"],
    "excluded_caches": ["node_modules", ".venv", "venv", "__pycache__", ".cache", "models", "staticfiles"],
}
(stage_root / "SIFO-BACKUP-MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
PY

    GIT_BRANCH="$(git -C "$ROOT" branch --show-current 2>/dev/null || true)"
    GIT_HEAD="$(git -C "$ROOT" rev-parse HEAD 2>/dev/null || true)"
    GIT_STATUS="$(git -C "$ROOT" status --short 2>/dev/null || true)"
    {
      printf 'SIFO COMPLETE BACKUP\nCreated: %s\nBranch: %s\nHEAD: %s\n\n' "$STAMP" "${GIT_BRANCH:-unknown}" "${GIT_HEAD:-unknown}"
      printf 'Working tree status at backup time:\n%s\n' "${GIT_STATUS:-clean}"
      printf '\nContains the repository working tree, .git metadata, and consistent SQLite snapshots.\n'
      printf 'Restore: extract the archive, inspect SIFO-BACKUP-MANIFEST.json, then restore only while SIFO is stopped.\n'
    } > "$STAGE/repository/SIFO-BACKUP-INFO.txt"

    log "Mengemas dengan 7-Zip standar hemat sumber daya (1 thread, dictionary 16 MiB)..."
    bash "$SCRIPT_DIR/sifo-archive.sh" create "$ARCHIVE" "$STAGE/repository"
    chmod 600 "$ARCHIVE"
    log "Backup selesai dan arsip sudah diverifikasi: $ARCHIVE"

    # Rotate only archives created by this helper; never touch unrelated files.
    mapfile -t OLD < <(find "$BACKUP_DIR" -maxdepth 1 -type f -name 'sifo-complete-*.7z' -printf '%T@ %p\n' | sort -rn | awk -v keep="$KEEP" 'NR>keep {sub(/^[^ ]+ /,""); print}')
    if (("${#OLD[@]}" > 0)); then
      printf '%s\0' "${OLD[@]}" | xargs -0r rm -f --
      log "Rotasi selesai; maksimal $KEEP arsip terakhir dipertahankan."
    fi
    ;;
  install-timer)
    need systemctl
    mkdir -p "$HOME/.config/systemd/user"
    UNIT_DIR="$HOME/.config/systemd/user"
    cat > "$UNIT_DIR/sifo-backup.service" <<EOF
[Unit]
Description=SIFO unified Git and SQLite backup

[Service]
Type=oneshot
ExecStart=/usr/bin/bash "$SCRIPT_DIR/sifo-backup.sh" backup
EOF
    cat > "$UNIT_DIR/sifo-backup.timer" <<'EOF'
[Unit]
Description=Daily SIFO unified backup

[Timer]
OnCalendar=daily
RandomizedDelaySec=15m
Persistent=true
Unit=sifo-backup.service

[Install]
WantedBy=timers.target
EOF
    systemctl --user daemon-reload
    systemctl --user enable --now sifo-backup.timer
    log "Timer harian aktif. Backup berjalan otomatis sekali sehari dan mengejar jadwal yang terlewat saat user manager aktif kembali."
    log "Lihat status: systemctl --user status sifo-backup.timer"
    ;;
  status)
    printf 'Repository : %s\nBackup dir : %s\nRetention  : %s arsip\n' "$ROOT" "$BACKUP_DIR" "$KEEP"
    if command -v systemctl >/dev/null 2>&1; then systemctl --user status sifo-backup.timer --no-pager 2>/dev/null || true; fi
    if [[ -d "$BACKUP_DIR" ]]; then find "$BACKUP_DIR" -maxdepth 1 -type f -name 'sifo-complete-*.7z' -printf '%TY-%Tm-%Td %TH:%TM  %s bytes  %f\n' | sort -r; fi
    ;;
  *) die "Aksi tidak dikenal. Gunakan backup, install-timer, atau status." ;;
esac
