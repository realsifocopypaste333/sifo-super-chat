#!/usr/bin/env bash
set -Eeuo pipefail

SOURCE_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="/opt/sifo-next"
STATE_DIR="/var/lib/sifo-next"
CONFIG_DIR="/etc/sifo-next"
SERVICE_NAME="sifo-next"
SERVICE_USER="sifo-next"
NODE_BIN=""
PYTHON_BIN=""

fail() { echo "ERROR: $*" >&2; exit 1; }
info() { printf '\n[%s] %s\n' "$1" "$2"; }

[[ "${EUID}" -eq 0 ]] || fail "Jalankan dengan hak root: sudo bash rebuild/install.sh"
[[ -r /etc/os-release ]] || fail "/etc/os-release tidak ditemukan; distribusi Linux tidak dapat dikenali."
command -v bash >/dev/null || fail "bash diperlukan."

. /etc/os-release
DISTRO_ID="${ID:-unknown}"
DISTRO_LIKE="${ID_LIKE:-}"
echo "Distribusi terdeteksi: ${PRETTY_NAME:-$DISTRO_ID} (ID=$DISTRO_ID, ID_LIKE=${DISTRO_LIKE:-none})"

install_packages() {
  local family="$1"
  case "$family" in
    apt)
      export DEBIAN_FRONTEND=noninteractive
      apt-get update
      apt-get install -y python3 python3-venv python3-pip python3-dev build-essential libssl-dev pkg-config nodejs rsync curl ca-certificates util-linux
      ;;
    dnf)
      dnf install -y python3 python3-pip python3-devel gcc gcc-c++ make openssl-devel pkgconf-pkg-config nodejs rsync curl ca-certificates util-linux
      ;;
    yum)
      yum install -y python3 python3-pip python3-devel gcc gcc-c++ make openssl-devel pkgconfig nodejs rsync curl ca-certificates util-linux
      ;;
    zypper)
      zypper --non-interactive refresh
      zypper --non-interactive install --no-recommends python3 python3-pip python3-devel gcc gcc-c++ make libopenssl-devel pkg-config nodejs rsync curl ca-certificates util-linux
      ;;
    pacman)
      pacman -Sy --needed --noconfirm python python-pip base-devel openssl nodejs rsync curl ca-certificates util-linux
      ;;
    apk)
      apk add --no-cache python3 py3-pip python3-dev build-base openssl-dev pkgconf nodejs rsync curl ca-certificates util-linux shadow
      ;;
    xbps)
      xbps-install -Syu -y
      xbps-install -y python3 python3-pip python3-devel base-devel openssl-devel nodejs rsync curl ca-certificates util-linux
      ;;
    emerge)
      emerge --ask=n dev-lang/python dev-python/pip dev-lang/nodejs dev-libs/openssl net-misc/rsync net-misc/curl app-misc/ca-certificates sys-apps/util-linux
      ;;
    eopkg)
      eopkg upgrade -y
      eopkg install -y python3 python3-pip python3-devel nodejs rsync curl ca-certs util-linux system.devel
      ;;
    *)
      return 1
      ;;
  esac
}

PM=""
if command -v apt-get >/dev/null 2>&1; then PM=apt
elif command -v dnf >/dev/null 2>&1; then PM=dnf
elif command -v yum >/dev/null 2>&1; then PM=yum
elif command -v zypper >/dev/null 2>&1; then PM=zypper
elif command -v pacman >/dev/null 2>&1; then PM=pacman
elif command -v apk >/dev/null 2>&1; then PM=apk
elif command -v xbps-install >/dev/null 2>&1; then PM=xbps
elif command -v emerge >/dev/null 2>&1; then PM=emerge
elif command -v eopkg >/dev/null 2>&1; then PM=eopkg
else fail "Package manager tidak didukung. Didukung: apt, dnf, yum, zypper, pacman, apk, xbps, emerge, eopkg."
fi

info "1/9" "Memasang runtime Linux melalui package manager: $PM"
install_packages "$PM" || fail "Gagal memasang dependensi menggunakan $PM."
command -v rsync >/dev/null 2>&1 || fail "rsync tidak berhasil dipasang."

command -v python3 >/dev/null 2>&1 && PYTHON_BIN="$(command -v python3)" || command -v python >/dev/null 2>&1 && PYTHON_BIN="$(command -v python)" || fail "Python 3 tidak ditemukan."
command -v node >/dev/null 2>&1 || fail "Node.js tidak ditemukan setelah instalasi."
NODE_BIN="$(command -v node)"
command -v runuser >/dev/null 2>&1 || fail "Perintah runuser dari util-linux tidak ditemukan."
command -v useradd >/dev/null 2>&1 || fail "useradd tidak ditemukan; pasang utilitas manajemen akun sistem."

NODE_MAJOR="$("$NODE_BIN" -p 'Number(process.versions.node.split(".")[0])')"
(( NODE_MAJOR >= 18 )) || fail "SIFO Next memerlukan Node.js >=18; versi terdeteksi: $("$NODE_BIN" --version)"
"$NODE_BIN" --version
"$PYTHON_BIN" --version

info "2/9" "Membuat akun layanan terpisah"
if ! getent group "$SERVICE_USER" >/dev/null 2>&1; then groupadd --system "$SERVICE_USER"; fi
if ! id "$SERVICE_USER" >/dev/null 2>&1; then
  NOLOGIN="$(command -v nologin || printf '%s' /usr/sbin/nologin)"
  useradd --system --gid "$SERVICE_USER" --home-dir "$STATE_DIR" --no-create-home --shell "$NOLOGIN" "$SERVICE_USER"
fi

info "3/9" "Menyalin hanya rebuild ke $APP_DIR (data aplikasi lama tidak disentuh)"
install -d -o root -g "$SERVICE_USER" -m 0750 "$APP_DIR"
rsync -a --delete --exclude='__pycache__/' --exclude='data/' --exclude='.env' "$SOURCE_DIR/" "$APP_DIR/"
chown -R root:"$SERVICE_USER" "$APP_DIR"
find "$APP_DIR" -type d -exec chmod 0750 {} +
find "$APP_DIR" -type f -exec chmod 0640 {} +
chmod 0750 "$APP_DIR/container-entrypoint.sh" 2>/dev/null || true

info "4/9" "Menyiapkan direktori data dan konfigurasi privat"
install -d -o "$SERVICE_USER" -g "$SERVICE_USER" -m 0750 "$STATE_DIR" "$STATE_DIR/data"
install -d -o root -g "$SERVICE_USER" -m 0750 "$CONFIG_DIR"
if command -v vulkaninfo >/dev/null 2>&1; then
  if bash "$SOURCE_DIR/tools/refresh-vulkan-snapshot.sh" "$STATE_DIR/vulkan-summary.txt"; then
    chown "$SERVICE_USER:$SERVICE_USER" "$STATE_DIR/vulkan-summary.txt"
    chmod 0640 "$STATE_DIR/vulkan-summary.txt"
  else
    echo "Peringatan: snapshot Vulkan belum tersedia; deteksi GPU akan ditandai belum terverifikasi."
  fi
else
  echo "Info: vulkaninfo tidak tersedia. Instal vulkan-tools secara terpisah untuk diagnostik Vulkan."
fi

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
  chown root:"$SERVICE_USER" "$CONFIG_DIR/sifo-next.env"
  chmod 0640 "$CONFIG_DIR/sifo-next.env"
fi

info "5/9" "Menyiapkan virtualenv Python terisolasi"
if [[ ! -x "$APP_DIR/.venv/bin/python" ]]; then
  "$PYTHON_BIN" -m venv "$APP_DIR/.venv"
fi
"$APP_DIR/.venv/bin/python" -m pip install --disable-pip-version-check --no-input -r "$APP_DIR/requirements-next.txt"
chown -R root:"$SERVICE_USER" "$APP_DIR/.venv"
find "$APP_DIR/.venv" -type d -exec chmod 0750 {} +
find "$APP_DIR/.venv" -type f -exec chmod 0640 {} +
chmod 0750 "$APP_DIR/.venv/bin/gunicorn" 2>/dev/null || true
runuser -u "$SERVICE_USER" -- "$APP_DIR/.venv/bin/python" -c 'import django, gunicorn, cryptography; print("Django", django.get_version(), "| Gunicorn", gunicorn.__version__, "| cryptography", cryptography.__version__)'
"$NODE_BIN" --check "$APP_DIR/node/server.mjs"

info "6/9" "Memverifikasi bundle frontend Babylon.js offline"
test -s "$APP_DIR/frontend/dist/index.html"
test -d "$APP_DIR/frontend/dist/assets"
test -n "$(find "$APP_DIR/frontend/dist/assets" -type f -name '*.js' -print -quit)"
test -n "$(find "$APP_DIR/frontend/dist/assets" -type f -name '*.css' -print -quit)"

info "7/9" "Menyiapkan database autentikasi Django baru"
runuser -u "$SERVICE_USER" -- env PYTHONPATH="$APP_DIR/backend" DJANGO_SETTINGS_MODULE=sifo_next_project.settings SIFO_NEXT_STATE_DIR="$STATE_DIR" "$APP_DIR/.venv/bin/python" "$APP_DIR/backend/manage.py" migrate --noinput

info "8/9" "Membuat kontrol layanan lintas-init"
CONTROL="/usr/local/sbin/sifo-next"
cat > "$CONTROL" <<'CONTROL_SCRIPT'
#!/usr/bin/env bash
set -Eeuo pipefail
APP_DIR=/opt/sifo-next
STATE_DIR=/var/lib/sifo-next
CONFIG_DIR=/etc/sifo-next
SERVICE_USER=sifo-next
NODE_BIN="__NODE_BIN__"
PID_FILE="$STATE_DIR/sifo-next.pid"
LOG_FILE="$STATE_DIR/sifo-next.log"
ACTION="${1:-status}"

load_env() {
  if [[ -r "$CONFIG_DIR/sifo-next.env" ]]; then
    set -a
    # This file is root-owned and mode 0640; use shell KEY=value syntax only.
    . "$CONFIG_DIR/sifo-next.env"
    set +a
  fi
}
is_running() {
  [[ -s "$PID_FILE" ]] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null
}
start_app() {
  if is_running; then echo "SIFO Next sudah berjalan (PID $(cat "$PID_FILE"))."; return 0; fi
  rm -f "$PID_FILE"
  load_env
  runuser -u "$SERVICE_USER" -- /bin/bash -c '
    set -a
    . "$1"
    set +a
    exec env PYTHONPATH="$2/backend" DJANGO_SETTINGS_MODULE=sifo_next_project.settings SIFO_NEXT_STATE_DIR="$3" "$4" "$2/node/server.mjs"
  ' _ "$CONFIG_DIR/sifo-next.env" "$APP_DIR" "$STATE_DIR" "$NODE_BIN" >>"$LOG_FILE" 2>&1 &
  echo $! > "$PID_FILE"
  sleep 2
  if is_running; then echo "SIFO Next aktif pada http://127.0.0.1:8777 (PID $(cat "$PID_FILE"))."
  else rm -f "$PID_FILE"; echo "SIFO Next gagal start. Log: $LOG_FILE" >&2; tail -n 60 "$LOG_FILE" 2>/dev/null || true; return 1; fi
}
stop_app() {
  if ! is_running; then rm -f "$PID_FILE"; echo "SIFO Next tidak berjalan."; return 0; fi
  kill -TERM "$(cat "$PID_FILE")"
  for _ in $(seq 1 20); do is_running || break; sleep 0.5; done
  if is_running; then kill -KILL "$(cat "$PID_FILE")" || true; fi
  rm -f "$PID_FILE"
  echo "SIFO Next dihentikan."
}
case "$ACTION" in
  start) start_app ;;
  stop) stop_app ;;
  restart) stop_app; start_app ;;
  status) if is_running; then echo "SIFO Next aktif (PID $(cat "$PID_FILE"))."; else echo "SIFO Next tidak berjalan."; exit 3; fi ;;
  logs) tail -n 100 -f "$LOG_FILE" ;;
  *) echo "Pemakaian: sudo sifo-next {start|stop|restart|status|logs}" >&2; exit 2 ;;
esac
CONTROL_SCRIPT
sed -i "s|__NODE_BIN__|$NODE_BIN|g" "$CONTROL"
chmod 0750 "$CONTROL"
chown root:root "$CONTROL"

if command -v systemctl >/dev/null 2>&1 && [[ -d /run/systemd/system ]]; then
  install -o root -g root -m 0644 "$APP_DIR/systemd/sifo-next.service" "/etc/systemd/system/$SERVICE_NAME.service"
  sed -i "s|/usr/bin/node|$NODE_BIN|g" "/etc/systemd/system/$SERVICE_NAME.service"
  systemctl daemon-reload
  systemctl enable --now "$SERVICE_NAME"
  systemctl is-active --quiet "$SERVICE_NAME" || { systemctl --no-pager --full status "$SERVICE_NAME" || true; exit 1; }
  SERVICE_MANAGER="systemd"
elif command -v rc-update >/dev/null 2>&1 && [[ -d /run/openrc ]]; then
  cat > /etc/init.d/sifo-next <<'OPENRC'
#!/sbin/openrc-run
description="SIFO Next isolated Node.js/Django service"
command="/usr/local/sbin/sifo-next"
command_args="start"
command_background="no"
depend() { need net; }
start() { ebegin "Starting SIFO Next"; $command $command_args; eend $?; }
stop() { ebegin "Stopping SIFO Next"; $command stop; eend $?; }
OPENRC
  chmod 0755 /etc/init.d/sifo-next
  rc-update add sifo-next default
  /etc/init.d/sifo-next start
  SERVICE_MANAGER="OpenRC"
else
  /usr/local/sbin/sifo-next start
  SERVICE_MANAGER="manual (non-systemd)"
fi

info "9/9" "Instalasi selesai"
echo "SIFO Next aktif pada http://127.0.0.1:8777"
echo "Service manager: $SERVICE_MANAGER"
cat <<'NEXT'
Buat administrator:
  sudo runuser -u sifo-next -- env PYTHONPATH=/opt/sifo-next/backend DJANGO_SETTINGS_MODULE=sifo_next_project.settings SIFO_NEXT_STATE_DIR=/var/lib/sifo-next /opt/sifo-next/.venv/bin/python /opt/sifo-next/backend/manage.py createsuperuser

Konfigurasi provider:
  sudoedit /etc/sifo-next/sifo-next.env

Kontrol layanan:
  systemd: sudo systemctl status/restart sifo-next
  OpenRC/portable: sudo sifo-next {start|stop|restart|status|logs}

Data lama (brain.db dan vaults) tidak disentuh dan tidak dimigrasikan otomatis.
NEXT
