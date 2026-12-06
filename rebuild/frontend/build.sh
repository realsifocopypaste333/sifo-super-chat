#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$ROOT"
if [ ! -x node_modules/.bin/vite ]; then
  npm install --no-audit --no-fund
fi
npm run build
test -s "$ROOT/dist/index.html"
test -d "$ROOT/dist/assets"
grep -q '/assets/' "$ROOT/dist/index.html"
printf '%s\n' "SIFO Next frontend built with local Babylon.js bundle: $ROOT/dist"
