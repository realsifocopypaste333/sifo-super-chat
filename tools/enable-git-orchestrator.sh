#!/usr/bin/env bash
set -Eeuo pipefail

if [[ ${EUID:-$(id -u)} -ne 0 ]]; then
  echo "Jalankan: sudo bash tools/enable-git-orchestrator.sh" >&2
  exit 77
fi

APP_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
APP_USER="${SUDO_USER:-$(stat -c '%U' "$APP_DIR")}"
APP_GROUP="$(id -gn "$APP_USER")"
PYTHON="$APP_DIR/venv/bin/python3"
MAIN_UNIT="/etc/systemd/system/sifo-super-chat.service"
ORCH_UNIT="/etc/systemd/system/sifo-git-orchestrator.service"

[[ -f "$APP_DIR/manage.py" ]] || { echo "manage.py tidak ditemukan di $APP_DIR" >&2; exit 1; }
[[ -x "$PYTHON" ]] || { echo "Virtualenv Python tidak ditemukan: $PYTHON" >&2; exit 1; }
id "$APP_USER" >/dev/null 2>&1 || { echo "User aplikasi tidak ditemukan: $APP_USER" >&2; exit 1; }

run_app() {
  runuser -u "$APP_USER" -- env HOME="$(getent passwd "$APP_USER" | cut -d: -f6)" \
    "$PYTHON" "$APP_DIR/manage.py" "$@"
}

echo "[1/4] Inisialisasi dan validasi tiga database SQLite..."
run_app sifo_git_orchestrator init
run_app sifo_git_orchestrator check

echo "[2/4] Memasang unit systemd khusus..."
if [[ -f "$ORCH_UNIT" ]]; then
  cp -a "$ORCH_UNIT" "$ORCH_UNIT.backup.$(date +%Y%m%d-%H%M%S)"
fi
tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT
cat >"$tmp" <<UNIT
[Unit]
Description=SIFO Three-Store Git and SQLite Orchestrator
After=local-fs.target
Before=sifo-super-chat.service
PartOf=sifo-super-chat.service

[Service]
Type=simple
User=$APP_USER
Group=$APP_GROUP
WorkingDirectory=$APP_DIR
EnvironmentFile=-$APP_DIR/.env
ExecStart=$PYTHON $APP_DIR/manage.py sifo_git_orchestrator daemon --interval 15 --snapshot-interval 900
Restart=always
RestartSec=5
TimeoutStopSec=20
KillSignal=SIGTERM
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
UNIT
install -o root -g root -m 0644 "$tmp" "$ORCH_UNIT"

echo "[3/4] Menghubungkan lifecycle ke unit utama SIFO..."
if [[ -f "$MAIN_UNIT" ]] && grep -Fq "Description=SIFO Super Chat AI" "$MAIN_UNIT" \
   && grep -Fq "$APP_DIR/frontend/server.mjs" "$MAIN_UNIT"; then
  cp -a "$MAIN_UNIT" "$MAIN_UNIT.backup.$(date +%Y%m%d-%H%M%S)"
  APP_DIR="$APP_DIR" python3 - "$MAIN_UNIT" <<'PY'
import os
import sys
from pathlib import Path

path = Path(sys.argv[1])
lines = path.read_text(encoding="utf-8").splitlines()
if not any(line.strip() == "[Unit]" for line in lines):
    raise SystemExit("Unit SIFO tidak memiliki section [Unit]; tidak diubah.")
start = next(i for i, line in enumerate(lines) if line.strip() == "[Unit]")
end = next((i for i in range(start + 1, len(lines))
            if lines[i].strip().startswith("[") and lines[i].strip().endswith("]")),
           len(lines))
required = {
    "After": "sifo-git-orchestrator.service",
    "Requires": "sifo-git-orchestrator.service",
    "PropagatesStopTo": "sifo-git-orchestrator.service",
}
for key, value in required.items():
    found = False
    for i in range(start + 1, end):
        stripped = lines[i].strip()
        if stripped.startswith(key + "="):
            found = True
            current = stripped.split("=", 1)[1].split()
            if value not in current:
                lines[i] = lines[i].rstrip() + " " + value
            break
    if not found:
        lines.insert(end, f"{key}={value}")
        end += 1
path.write_text("\n".join(lines) + "\n", encoding="utf-8")
PY
else
  echo "Peringatan: unit utama SIFO tidak ditemukan/tidak cocok; daemon tetap dipasang, tetapi dependency unit utama dilewati." >&2
fi

echo "[4/4] Mengaktifkan daemon..."
systemctl daemon-reload
systemctl enable --now sifo-git-orchestrator.service
systemctl --no-pager --full status sifo-git-orchestrator.service || true

MAIN_REQUIRES="$(systemctl show sifo-super-chat.service -p Requires --value 2>/dev/null || true)"
MAIN_AFTER="$(systemctl show sifo-super-chat.service -p After --value 2>/dev/null || true)"
MAIN_PROPAGATES="$(systemctl show sifo-super-chat.service -p PropagatesStopTo --value 2>/dev/null || true)"
ORCH_PARTOF="$(systemctl show sifo-git-orchestrator.service -p PartOf --value 2>/dev/null || true)"
[[ " $MAIN_REQUIRES " == *" sifo-git-orchestrator.service "* ]] || { echo "Unit utama belum Requires Git Orchestrator." >&2; exit 1; }
[[ " $MAIN_AFTER " == *" sifo-git-orchestrator.service "* ]] || { echo "Urutan After Git Orchestrator belum benar." >&2; exit 1; }
[[ " $MAIN_PROPAGATES " == *" sifo-git-orchestrator.service "* ]] || { echo "PropagatesStopTo Git Orchestrator belum benar." >&2; exit 1; }
[[ " $ORCH_PARTOF " == *" sifo-super-chat.service "* ]] || { echo "PartOf SIFO belum terpasang pada Git Orchestrator." >&2; exit 1; }
systemctl is-active --quiet sifo-git-orchestrator.service || { echo "Git Orchestrator tidak aktif." >&2; exit 1; }

echo
echo "Selesai. Lifecycle systemd SIFO dan Git Orchestrator sudah terhubung."
echo "Jalankan: sudo bash sifo-ctl.sh restart-all"
