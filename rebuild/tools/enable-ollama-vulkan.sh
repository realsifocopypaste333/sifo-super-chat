#!/usr/bin/env bash
set -Eeuo pipefail
if [[ "${EUID}" -ne 0 ]]; then echo "Jalankan dengan sudo." >&2; exit 1; fi
UNIT="ollama.service"
DROPIN_DIR="/etc/systemd/system/ollama.service.d"
DROPIN="$DROPIN_DIR/90-sifo-next-vulkan.conf"
if ! systemctl cat "$UNIT" >/dev/null 2>&1; then
  echo "ollama.service tidak ditemukan. Konfigurasikan unit Ollama yang benar secara manual." >&2
  exit 1
fi
if [[ -e "$DROPIN" ]]; then
  echo "$DROPIN sudah ada; tidak ditimpa. Periksa konfigurasi yang ada." >&2
  exit 1
fi
install -d -m 0755 "$DROPIN_DIR"
cat > "$DROPIN" <<'UNIT'
[Service]
Environment="OLLAMA_VULKAN=1"
UNIT
chmod 0644 "$DROPIN"
systemctl daemon-reload
if ! systemctl restart "$UNIT"; then
  rm -f "$DROPIN"
  systemctl daemon-reload
  systemctl restart "$UNIT" || true
  echo "Restart Ollama dengan override Vulkan gagal; override baru dibatalkan." >&2
  exit 1
fi
EFFECTIVE="$(systemctl show "$UNIT" --property=Environment --value)"
if [[ "$EFFECTIVE" != *"OLLAMA_VULKAN=1"* ]]; then
  echo "PERINGATAN: OLLAMA_VULKAN=1 tidak tampak pada environment efektif. Periksa drop-in lain." >&2
  exit 2
fi
echo "OLLAMA_VULKAN=1 terpasang pada ollama.service."
echo "Verifikasi fisik Vulkan dan runner secara terpisah:"
echo "  vulkaninfo --summary"
echo "  ollama ps"
echo "  journalctl -u ollama -b --no-pager | grep -iE 'vulkan|runner|gpu'"
