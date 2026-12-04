#!/usr/bin/env bash
# Compatibility entry point for users expecting uninstall.sh.
set -Eeuo pipefail
DIR="$(cd "$(dirname "\${BASH_SOURCE[0]}")" && pwd)"
exec bash "$DIR/uninstaller.sh" "$@"
