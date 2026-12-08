#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$ROOT"
if [ ! -x node_modules/.bin/vite ]; then npm ci --no-audit --no-fund; fi
npm run build
test -s "$ROOT/dist/index.html"
test -d "$ROOT/dist/assets"
grep -q '/assets/' "$ROOT/dist/index.html"
if grep -R -Eqi 'babylonjs|babylon\\.js' "$ROOT/dist/assets"; then
  echo "ERROR: stale Babylon.js assets remain in the generated frontend." >&2
  exit 1
fi
grep -R -qi 'playcanvas' "$ROOT/dist/assets"
echo "SIFO Next frontend built with local PlayCanvas Engine bundle: $ROOT/dist"
