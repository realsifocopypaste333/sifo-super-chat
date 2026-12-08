#!/usr/bin/env bash
# Root-owned, fixed-scope shutdown helper for SIFO and its declared companions.
# Never accepts arbitrary unit names or systemctl arguments.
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

log() {
  if command -v logger >/dev/null 2>&1; then logger -t sifo-system-stop -- "$*"; fi
  printf '%s\n' "$*"
}

# The installer owns this exact allowlist. Check every listed unit in both
# system and desktop-user scopes. Missing units are reported, never treated as
# errors and never fabricated.
SYSTEM_UNITS=(
  sifo-super-chat.service
  sifo-litellm.service
  litellm.service
  ollama.service
  hermes-gateway.service
  hermes-webui.service
  hermes-lan-bridge.service
)
USER_UNITS=(
  litellm.service
  hermes-gateway.service
  hermes-webui.service
  opencode-web.service
  sifo-backup.timer
  sifo-backup.service
)

TARGET_USER="${SUDO_USER:-}"
TARGET_HOME=""
TARGET_RUNTIME=""
CORE_PROFILE=0
if [[ -n "$TARGET_USER" && "$TARGET_USER" != root ]]; then
  TARGET_HOME="$(getent passwd "$TARGET_USER" | cut -d: -f6)"
  if [[ -n "$TARGET_HOME" && -r "$TARGET_HOME/.config/sifo/install-profile" ]] \
    && grep -qx 'core' "$TARGET_HOME/.config/sifo/install-profile"; then
    CORE_PROFILE=1
  fi
  TARGET_UID="$(id -u "$TARGET_USER" 2>/dev/null || true)"
  [[ -n "$TARGET_UID" ]] && TARGET_RUNTIME="/run/user/$TARGET_UID"
fi

if [[ "$CORE_PROFILE" -eq 1 ]]; then
  # SIFO-only no longer owns Hermes/OpenCode/WebUI/Bridge. Keep same-named
  # services from unrelated installations out of this profile's Stop All.
  SYSTEM_UNITS=(sifo-super-chat.service sifo-litellm.service litellm.service ollama.service)
  USER_UNITS=(litellm.service sifo-backup.timer sifo-backup.service)
fi

userctl() {
  [[ -n "$TARGET_USER" && -S "$TARGET_RUNTIME/bus" ]] || return 1
  runuser -u "$TARGET_USER" -- env \
    HOME="$TARGET_HOME" \
    XDG_RUNTIME_DIR="$TARGET_RUNTIME" \
    DBUS_SESSION_BUS_ADDRESS="unix:path=$TARGET_RUNTIME/bus" \
    systemctl --user "$@"
}

unit_load_state() {
  local scope="$1" unit="$2" state=""
  if [[ "$scope" == system ]]; then
    state="$(systemctl show "$unit" -p LoadState --value 2>/dev/null || true)"
  else
    state="$(userctl show "$unit" -p LoadState --value 2>/dev/null || true)"
  fi
  printf '%s' "${state:-not-found}"
}

unit_active() {
  local scope="$1" unit="$2"
  if [[ "$scope" == system ]]; then
    systemctl is-active --quiet "$unit" 2>/dev/null
  else
    userctl is-active --quiet "$unit" 2>/dev/null
  fi
}

stop_unit() {
  local scope="$1" unit="$2" state="" description="" execstart=""
  # This unit name is generic; stop it only when it is the exact unit created
  # by SIFO. Never stop an unrelated user-owned OpenCode service by name.
  if [[ "$scope" == user && "$unit" == opencode-web.service ]]; then
    description="$(userctl show "$unit" -p Description --value 2>/dev/null || true)"
    execstart="$(userctl show "$unit" -p ExecStart --value 2>/dev/null || true)"
    if [[ "$description" != "OpenCode Web (SIFO managed)" || "$execstart" != *opencode* || "$execstart" != *serve* ]]; then
      log "[PRESERVED] user $unit is not the SIFO-managed OpenCode Web unit."
      return 0
    fi
  fi
  state="$(unit_load_state "$scope" "$unit")"
  if [[ "$state" == not-found || -z "$state" ]]; then
    log "[NOT INSTALLED] $scope $unit"
    return 0
  fi
  if ! unit_active "$scope" "$unit"; then
    log "[ALREADY INACTIVE] $scope $unit (LoadState=$state)"
    return 0
  fi
  log "[STOP REQUESTED] $scope $unit"
  if [[ "$scope" == system ]]; then
    systemctl stop --no-block "$unit" || log "[WARN] system stop request failed: $unit"
  else
    userctl stop --no-block "$unit" || log "[WARN] user stop request failed: $unit"
  fi
}

# Let the web response leave Gunicorn before stopping its own unit.
sleep 2

for unit in "${SYSTEM_UNITS[@]}"; do stop_unit system "$unit"; done

USER_MANAGER_AVAILABLE=0
USER_SCOPE_INCOMPLETE=0
if [[ -n "$TARGET_USER" && -S "$TARGET_RUNTIME/bus" ]]; then
  USER_MANAGER_AVAILABLE=1
  for unit in "${USER_UNITS[@]}"; do stop_unit user "$unit"; done
elif [[ -n "$TARGET_USER" ]]; then
  log "[USER MANAGER UNAVAILABLE] $TARGET_USER ($TARGET_RUNTIME/bus); no user-scope service can be queried from this session."
  USER_SCOPE_INCOMPLETE=1
else
  log "[USER SCOPE NOT REQUESTED] Run Stop All through the desktop user's sudo session to include that user's systemd services."
  USER_SCOPE_INCOMPLETE=1
fi

# Give all requested services time to shut down gracefully.
for ((second=0; second<20; second++)); do
  active=0
  for unit in "${SYSTEM_UNITS[@]}"; do
    unit_active system "$unit" && active=$((active+1)) || true
  done
  if [[ "$USER_MANAGER_AVAILABLE" -eq 1 ]]; then
    for unit in "${USER_UNITS[@]}"; do
      unit_active user "$unit" && active=$((active+1)) || true
    done
  fi
  [[ "$active" -eq 0 ]] && break
  sleep 1
done

# Escalate only allowlisted units that remain active after graceful shutdown.
for unit in "${SYSTEM_UNITS[@]}"; do
  if unit_active system "$unit"; then
    log "[TIMEOUT] Sending SIGKILL to system $unit"
    systemctl kill --kill-who=all --signal=SIGKILL "$unit" || true
    systemctl stop --no-block "$unit" || true
  fi
done
if [[ "$USER_MANAGER_AVAILABLE" -eq 1 ]]; then
  for unit in "${USER_UNITS[@]}"; do
    if unit_active user "$unit"; then
      log "[TIMEOUT] Sending SIGKILL to user $unit"
      userctl kill --kill-who=all --signal=SIGKILL "$unit" || true
      userctl stop --no-block "$unit" || true
    fi
  done
fi

# Verify every allowlisted unit, including units that were absent/inactive.
failed="$USER_SCOPE_INCOMPLETE"
for unit in "${SYSTEM_UNITS[@]}"; do
  state="$(unit_load_state system "$unit")"
  if unit_active system "$unit"; then
    log "[ERROR] still active: system $unit (LoadState=$state)"
    failed=1
  elif [[ "$state" == not-found || -z "$state" ]]; then
    log "[VERIFIED MISSING] system $unit"
  else
    log "[VERIFIED STOPPED] system $unit (LoadState=$state)"
  fi
done
if [[ "$USER_MANAGER_AVAILABLE" -eq 1 ]]; then
  for unit in "${USER_UNITS[@]}"; do
    state="$(unit_load_state user "$unit")"
    if unit_active user "$unit"; then
      log "[ERROR] still active: user $unit (LoadState=$state)"
      failed=1
    elif [[ "$state" == not-found || -z "$state" ]]; then
      log "[VERIFIED MISSING] user $unit"
    else
      log "[VERIFIED STOPPED] user $unit (LoadState=$state)"
    fi
  done
fi

exit "$failed"
