#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
OUT="$ROOT/dist"
mkdir -p "$OUT/assets"
cp "$ROOT/index.html" "$OUT/index.html"
cp "$ROOT/src/main.js" "$OUT/assets/main.js"
cp "$ROOT/src/style.css" "$OUT/assets/style.css"
grep -q './assets/main.js' "$OUT/index.html"
grep -q './assets/style.css' "$OUT/index.html"
test -s "$OUT/assets/main.js"
test -s "$OUT/assets/style.css"
printf '%s\n' "SIFO Next offline frontend built at $OUT"
