#!/bin/sh
set -eu
mkdir -p "${SIFO_NEXT_STATE_DIR:-/var/lib/sifo-next}" "${SIFO_NEXT_DATA_DIR:-/var/lib/sifo-next/data}"
python3 /opt/sifo-next/backend/manage.py migrate --noinput
exec python3 -m gunicorn --workers 1 --threads 8 --timeout 180 --bind "${SIFO_NEXT_BIND:-127.0.0.1:8777}" sifo_next_project.wsgi:application
