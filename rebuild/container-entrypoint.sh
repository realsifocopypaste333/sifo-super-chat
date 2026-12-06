#!/bin/sh
set -eu
mkdir -p "${SIFO_NEXT_STATE_DIR:-/var/lib/sifo-next}" "${SIFO_NEXT_DATA_DIR:-/var/lib/sifo-next/data}"
python3 /opt/sifo-next/backend/manage.py migrate --noinput
exec node /opt/sifo-next/node/server.mjs
