#!/usr/bin/env bash
set -Eeuo pipefail
if ! command -v vulkaninfo >/dev/null 2>&1; then
  echo "vulkaninfo tidak ditemukan. Pasang paket vulkan-tools di host." >&2
  exit 1
fi
DEST="${1:-/var/lib/sifo-next/vulkan-summary.txt}"
DIR="$(dirname -- "$DEST")"
mkdir -p "$DIR"
TMP="$DEST.tmp.$$"
trap 'rm -f "$TMP"' EXIT
if ! vulkaninfo --summary > "$TMP"; then
  echo "vulkaninfo gagal; snapshot lama tidak diubah." >&2
  exit 1
fi
chmod 0644 "$TMP"
mv -f "$TMP" "$DEST"
trap - EXIT
echo "Vulkan host snapshot diperbarui: $DEST"
echo "Periksa perangkat dan driver: grep -E 'GPU[0-9]+:|deviceName|driverName|driverInfo' '$DEST'"
echo "Snapshot hanya membuktikan loader/device host terlihat, bukan backend Ollama yang dipakai."
