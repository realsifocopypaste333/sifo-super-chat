#!/usr/bin/env bash
set -Eeuo pipefail
if [[ "${EUID}" -ne 0 ]]; then echo "Jalankan dengan sudo." >&2; exit 1; fi
DROPIN="/etc/systemd/system/ollama.service.d/90-sifo-next-vulkan.conf"
if [[ ! -f "$DROPIN" ]]; then echo "Override SIFO Next tidak ditemukan; tidak ada yang dihapus."; exit 0; fi
rm -f "$DROPIN"
systemctl daemon-reload
systemctl restart ollama.service
echo "Override SIFO Next dihapus. Konfigurasi drop-in lain tidak diubah."
