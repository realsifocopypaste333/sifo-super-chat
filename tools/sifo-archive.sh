#!/usr/bin/env bash
# Create and verify high-ratio 7z archives without deleting source files.
set -Eeuo pipefail
usage() {
  printf '%s\n' 'Usage:' \
    '  bash tools/sifo-archive.sh create ARCHIVE.7z PATH [PATH ...]' \
    '  bash tools/sifo-archive.sh test ARCHIVE.7z' \
    '  bash tools/sifo-archive.sh list ARCHIVE.7z' \
    '' 'Optional: SIFO_7Z_DICT=64m SIFO_7Z_THREADS=2 SIFO_7Z_SOLID=on' \
    'Debian Testing: sudo apt install 7zip'
}
die() { printf 'ERROR: %s\n' "$*" >&2; exit 2; }
SEVENZIP=""
if command -v 7zz >/dev/null 2>&1; then SEVENZIP=7zz
elif command -v 7z >/dev/null 2>&1; then SEVENZIP=7z
fi
[[ -n "$SEVENZIP" ]] || die "7-Zip tidak ditemukan. Jalankan: sudo apt install 7zip"
ACTION="\${1:-}"
[[ -n "$ACTION" ]] || { usage; exit 2; }
shift || true
case "$ACTION" in
  create)
    [[ $# -ge 2 ]] || { usage; exit 2; }
    ARCHIVE="$1"; shift
    [[ "$ARCHIVE" == *.7z ]] || die "Nama arsip harus berakhiran .7z"
    for path in "$@"; do [[ -e "$path" ]] || die "Sumber tidak ditemukan: $path"; done
    mkdir -p "$(dirname "$ARCHIVE")"
    DICT="\${SIFO_7Z_DICT:-64m}"
    THREADS="\${SIFO_7Z_THREADS:-2}"
    SOLID="\${SIFO_7Z_SOLID:-on}"
    [[ "$DICT" =~ ^[0-9]+[kKmMgG]?$ ]] || die "SIFO_7Z_DICT tidak valid"
    [[ "$THREADS" =~ ^[1-9][0-9]?$ ]] || die "SIFO_7Z_THREADS harus 1-99"
    [[ "$SOLID" == on || "$SOLID" == off ]] || die "SIFO_7Z_SOLID harus on/off"
    "$SEVENZIP" a -t7z -m0=lzma2 -mx=9 "-md=$DICT" -mfb=273 \
      "-ms=$SOLID" "-mmt=$THREADS" -- "$ARCHIVE" "$@"
    "$SEVENZIP" t -- "$ARCHIVE"
    printf '\nArchive verified: %s\n' "$ARCHIVE"
    ;;
  test)
    [[ $# -eq 1 && -f "$1" ]] || { usage; exit 2; }
    "$SEVENZIP" t -- "$1"
    ;;
  list)
    [[ $# -eq 1 && -f "$1" ]] || { usage; exit 2; }
    "$SEVENZIP" l -- "$1"
    ;;
  *) usage; exit 2 ;;
esac
