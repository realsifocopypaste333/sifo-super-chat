#!/bin/sh
set -eu
STATE_DIR="${SIFO_NEXT_STATE_DIR:-/var/lib/sifo-next}"
DATA_DIR="${SIFO_NEXT_DATA_DIR:-/var/lib/sifo-next/data}"
mkdir -p "$STATE_DIR" "$DATA_DIR"
chmod 0700 "$STATE_DIR" "$DATA_DIR"
python3 /opt/sifo-next/backend/manage.py migrate --noinput
exec node /opt/sifo-next/node/server.mjs
