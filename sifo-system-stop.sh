#!/usr/bin/env bash
# Root-owned, fixed-scope systemd shutdown helper for SIFO Super Chat.
# The only optional mode is a fixed dependency-only shutdown used by
# sifo-super-chat.service ExecStopPost. No unit names are user-selectable.
set -Eeuo pipefail
MODE="${1:-all}"
if [ "$#" -gt 1 ] || { [ "$MODE" != "all" ] && [ "$MODE" != "--dependencies-only" ]; }; then
  echo "Usage: sifo-system-stop [--dependencies-only]" >&2
  exit 64
fi
if [ "$(id -u)" -ne 0 ]; then
  echo "This helper must run as root." >&2
  exit 77
fi
command -v systemctl >/dev/null 2>&1 || { echo "systemctl not found" >&2; exit 69; }
# Let the HTTP response leave Gunicorn before stopping its own unit when the
# helper is launched by the web API. ExecStopPost uses dependency-only mode.
if [ "$MODE" = "all" ]; then
  sleep 2
  UNITS=(sifo-super-chat.service sifo-litellm.service litellm.service ollama.service)
else
  UNITS=(sifo-litellm.service litellm.service ollama.service)
fi
log() { if command -v logger >/dev/null 2>&1; then logger -t sifo-system-stop -- "$*"; fi; printf '%s\n' "$*"; }

# Request all stops without serially waiting on a possibly wedged LiteLLM.
# Stop is deliberately requested even for a unit already deactivating: systemd
# coalesces the job and this also covers dependency units outside Requires=.
for unit in "${UNITS[@]}"; do
  log "Requesting stop: $unit"
  systemctl stop --no-block "$unit" || true
done

# Give normal graceful shutdown up to 20 seconds.
for ((second=0; second<20; second++)); do
  active=0
  for unit in "${UNITS[@]}"; do
    systemctl is-active --quiet "$unit" 2>/dev/null && active=$((active+1)) || true
  done
  [ "$active" -eq 0 ] && break
  sleep 1
done

# Escalate only the four explicitly allow-listed units that remain active.
for unit in "${UNITS[@]}"; do
  if systemctl is-active --quiet "$unit" 2>/dev/null; then
    log "Graceful stop timed out; sending SIGKILL to $unit"
    systemctl kill --kill-who=all --signal=SIGKILL "$unit" || true
    systemctl stop --no-block "$unit" || true
  fi
done

# Verify final state; report any unit systemd still considers active.
failed=0
for unit in "${UNITS[@]}"; do
  if systemctl is-active --quiet "$unit" 2>/dev/null; then
    log "ERROR: unit remains active: $unit"
    failed=1
  else
    log "Stopped/inactive: $unit"
  fi
done
exit "$failed"
