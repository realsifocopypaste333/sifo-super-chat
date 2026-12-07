#!/usr/bin/env bash
# Root-owned, fixed-scope systemd shutdown helper for SIFO Super Chat.
# No user-supplied unit names or arbitrary systemctl arguments are accepted.
set -Eeuo pipefail
if [ "$#" -ne 0 ]; then
  echo "This helper accepts no arguments." >&2
  exit 64
fi
if [ "$(id -u)" -ne 0 ]; then
  echo "This helper must run as root." >&2
  exit 77
fi
command -v systemctl >/dev/null 2>&1 || { echo "systemctl not found" >&2; exit 69; }
# Let the HTTP response leave Gunicorn before stopping its own unit.
sleep 2
UNITS=(sifo-super-chat.service sifo-litellm.service litellm.service hermes-gateway.service hermes-webui.service hermes-lan-bridge.service ollama.service)
# The helper may be invoked through sudo by the desktop user. In the SIFO-only
# profile, do not stop same-named Hermes units belonging to another installation.
PROFILE_USER="${SUDO_USER:-}"
if [[ -n "$PROFILE_USER" && "$PROFILE_USER" != "root" ]]; then
  PROFILE_HOME="$(getent passwd "$PROFILE_USER" | cut -d: -f6)"
  if [[ -n "$PROFILE_HOME" && -r "$PROFILE_HOME/.config/sifo/install-profile" ]] \
    && grep -qx 'core' "$PROFILE_HOME/.config/sifo/install-profile"; then
    UNITS=(sifo-super-chat.service sifo-litellm.service litellm.service ollama.service)
  fi
fi
log() { if command -v logger >/dev/null 2>&1; then logger -t sifo-system-stop -- "$*"; fi; printf '%s\n' "$*"; }

# Request all stops without serially waiting on a possibly wedged LiteLLM.
for unit in "${UNITS[@]}"; do
  if systemctl is-active --quiet "$unit" 2>/dev/null; then
    log "Requesting stop: $unit"
    systemctl stop --no-block "$unit" || true
  fi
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

# Escalate only the explicitly allow-listed SIFO/companion units that remain active.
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
