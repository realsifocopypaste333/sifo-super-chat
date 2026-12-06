#!/usr/bin/env bash
set -Eeuo pipefail
SOURCE_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="/opt/sifo-next"
STATE_DIR="/var/lib/sifo-next"
CONFIG_DIR="/etc/sifo-next"
SERVICE_NAME="sifo-next"
if [[ "${EUID}" -ne 0 ]]; then echo "Jalankan: sudo bash rebuild/install.sh" >&2; exit 1; fi
if [[ ! -r /etc/os-release ]] || ! grep -q '^ID=debian$' /etc/os-release; then echo "Installer ini ditujukan untuk Debian Testing." >&2; exit 1; fi
if ! command -v apt-get >/dev/null 2>&1; then echo "apt-get tidak ditemukan." >&2; exit 1; fi

echo "[1/8] Memasang runtime Debian (Node.js + Python; tanpa npm/CDN saat instalasi)…"
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y python3 python3-venv python3-django python3-cryptography gunicorn nodejs rsync curl ca-certificates vulkan-tools mesa-vulkan-drivers

echo "[2/8] Membuat akun layanan terpisah…"
if ! getent group sifo-next >/dev/null; then groupadd --system sifo-next; fi
if ! id sifo-next >/dev/null 2>&1; then
  useradd --system --gid sifo-next --home-dir /var/lib/sifo-next --no-create-home --shell /usr/sbin/nologin sifo-next
fi

echo "[3/8] Menyalin hanya direktori rebuild ke /opt/sifo-next…"
install -d -o root -g sifo-next -m 0750 "$APP_DIR"
rsync -a --delete --exclude='__pycache__/' --exclude='data/' --exclude='.env' "$SOURCE_DIR/" "$APP_DIR/"
chown -R root:sifo-next "$APP_DIR"
find "$APP_DIR" -type d -exec chmod 0750 {} +
find "$APP_DIR" -type f -exec chmod 0640 {} +
chmod 0750 "$APP_DIR/install.sh" 2>/dev/null || true

echo "[4/8] Menyiapkan direktori data terpisah…"
install -d -o sifo-next -g sifo-next -m 0750 "$STATE_DIR" "$STATE_DIR/data"
install -d -o root -g sifo-next -m 0750 "$CONFIG_DIR"
if command -v vulkaninfo >/dev/null 2>&1; then
  if bash "$SOURCE_DIR/tools/refresh-vulkan-snapshot.sh" "$STATE_DIR/vulkan-summary.txt"; then
    chown sifo-next:sifo-next "$STATE_DIR/vulkan-summary.txt"
    chmod 0640 "$STATE_DIR/vulkan-summary.txt"
  else
    echo "Peringatan: snapshot Vulkan host belum tersedia; Model Matrix akan menampilkan status tidak terverifikasi."
  fi
fi

echo "[5/8] Memverifikasi Node.js dan menyiapkan virtualenv Django/Gunicorn…"
node --version
node --check "$APP_DIR/node/server.mjs"
python3 -m venv --system-site-packages "$APP_DIR/.venv"
runuser -u sifo-next -- "$APP_DIR/.venv/bin/python" -c 'import django, gunicorn; print("Django", django.get_version(), "| Gunicorn", gunicorn.__version__)'
if [[ ! -e "$CONFIG_DIR/sifo-next.env" ]]; then
  cat > "$CONFIG_DIR/sifo-next.env" <<'ENV'
SIFO_NEXT_STATE_DIR=/var/lib/sifo-next
SIFO_NEXT_DB_PATH=/var/lib/sifo-next/sifo-next.sqlite3
SIFO_NEXT_DATA_DIR=/var/lib/sifo-next/data
SIFO_NEXT_PROVIDER=ollama
SIFO_NEXT_OLLAMA_URL=http://127.0.0.1:11434
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DJANGO_CSRF_TRUSTED_ORIGINS=
DJANGO_DEBUG=0
ENV
  chown root:sifo-next "$CONFIG_DIR/sifo-next.env"
  chmod 0640 "$CONFIG_DIR/sifo-next.env"
fi

echo "[6/8] Memverifikasi bundle frontend Babylon.js yang sudah dibangun di CI…"
test -s "$APP_DIR/frontend/dist/index.html"
test -d "$APP_DIR/frontend/dist/assets"
test -n "$(find "$APP_DIR/frontend/dist/assets" -type f -name "*.js" -print -quit)"
test -n "$(find "$APP_DIR/frontend/dist/assets" -type f -name "*.css" -print -quit)"

echo "[7/8] Menyiapkan database autentikasi Django yang BARU…"
runuser -u sifo-next -- env PYTHONPATH="$APP_DIR/backend" DJANGO_SETTINGS_MODULE=sifo_next_project.settings SIFO_NEXT_STATE_DIR="$STATE_DIR" "$APP_DIR/.venv/bin/python" "$APP_DIR/backend/manage.py" migrate --noinput

echo "[8/8] Mengaktifkan layanan SIFO Next terpisah…"
install -o root -g root -m 0644 "$APP_DIR/systemd/sifo-next.service" "/etc/systemd/system/${SERVICE_NAME}.service"
systemctl daemon-reload
systemctl enable --now "$SERVICE_NAME"
if systemctl is-active --quiet "$SERVICE_NAME"; then
  echo "SIFO Next aktif pada http://127.0.0.1:8777"
else
  systemctl --no-pager --full status "$SERVICE_NAME" || true
  exit 1
fi
cat <<'NEXT'
Langkah berikutnya:
1. Buat administrator:
   sudo runuser -u sifo-next -- env PYTHONPATH=/opt/sifo-next/backend DJANGO_SETTINGS_MODULE=sifo_next_project.settings SIFO_NEXT_STATE_DIR=/var/lib/sifo-next /opt/sifo-next/.venv/bin/python /opt/sifo-next/backend/manage.py createsuperuser
2. Edit provider dan host: sudoedit /etc/sifo-next/sifo-next.env
3. Restart: sudo systemctl restart sifo-next
4. Buka http://127.0.0.1:8777 atau pasang reverse proxy Nginx sesuai deploy/nginx-sifo-next.conf.

Database lama dan vault lama tidak disentuh atau dimigrasikan otomatis.
Gunakan tools/sifo_next_migrate.py untuk inventaris/backup non-destruktif.
NEXT
