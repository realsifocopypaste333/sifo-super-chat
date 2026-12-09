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

SYSTEM_UNITS=(
  sifo-super-chat.service
  sifo-git-orchestrator.service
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
USER_MANAGER_AVAILABLE=0
USER_SCOPE_INCOMPLETE=0
FAILED=0
if [[ -n "$TARGET_USER" && "$TARGET_USER" != root ]]; then
  TARGET_HOME="$(getent passwd "$TARGET_USER" | cut -d: -f6)"
  TARGET_UID="$(id -u "$TARGET_USER" 2>/dev/null || true)"
  [[ -n "$TARGET_UID" ]] && TARGET_RUNTIME="/run/user/$TARGET_UID"
fi

userctl() {
  [[ -n "$TARGET_USER" && -n "$TARGET_HOME" && -S "$TARGET_RUNTIME/bus" ]] || return 1
  runuser -u "$TARGET_USER" -- env \
    HOME="$TARGET_HOME" \
    XDG_RUNTIME_DIR="$TARGET_RUNTIME" \
    DBUS_SESSION_BUS_ADDRESS="unix:path=$TARGET_RUNTIME/bus" \
    systemctl --user "$@"
}

unit_property() {
  local scope="$1" unit="$2" property="$3" value=""
  if [[ "$scope" == system ]]; then
    value="$(systemctl show "$unit" "-p$property" --value 2>/dev/null || true)"
  else
    value="$(userctl show "$unit" "-p$property" --value 2>/dev/null || true)"
  fi
  printf '%s' "$value"
}

unit_active_state() { unit_property "$1" "$2" ActiveState; }
unit_load_state() { unit_property "$1" "$2" LoadState; }
unit_execstart() { unit_property "$1" "$2" ExecStart; }
unit_description() { unit_property "$1" "$2" Description; }

# Treat transitions such as activating/deactivating as still running. A stop
# is complete only after systemd reports inactive, failed, or not-found.
unit_needs_stop() {
  local state
  state="$(unit_active_state "$1" "$2")"
  case "$state" in
    ""|inactive|failed) return 1 ;;
    *) return 0 ;;
  esac
}

unit_exists() {
  local load
  load="$(unit_load_state "$1" "$2")"
  [[ -n "$load" && "$load" != not-found ]]
}

managed_unit() {
  local scope="$1" unit="$2" execstart description
  execstart="$(unit_execstart "$scope" "$unit")"
  description="$(unit_description "$scope" "$unit")"
  case "$unit" in
    sifo-super-chat.service)
      [[ "$description" == "SIFO Super Chat AI" || "$execstart" == *"/frontend/server.mjs"* ]] ;;
    sifo-git-orchestrator.service)
      [[ "$description" == *"SIFO"* && ( "$execstart" == *"sifo_orchestrator"* || "$execstart" == *"manage.py"* ) ]] ;;
    sifo-litellm.service)
      [[ "$description" == "SIFO LiteLLM Proxy" || ( "$execstart" == *"litellm"* && "$execstart" == *"litellm_config.yaml"* ) ]] ;;
    ollama.service)
      [[ "$execstart" == *"ollama"* || "$description" == *"Ollama"* ]] ;;
    litellm.service)
      [[ "$execstart" == *"litellm"* && "$execstart" == *"litellm_config.yaml"* ]] ;;
    hermes-gateway.service)
      [[ "$execstart" == *"hermes"* && "$execstart" == *"gateway"* ]] ;;
    hermes-webui.service)
      [[ "$execstart" == *"hermes-webui"* || "$execstart" == *"/ctl.sh"* ]] ;;
    hermes-lan-bridge.service)
      [[ "$execstart" == *"socat"* && "$execstart" == *"TCP-LISTEN:8888"* \
        && ( "$execstart" == *"TCP:127.0.0.1:8787"* || "$execstart" == *"TCP:127.0.0.1:8987"* ) ]] ;;
    opencode-web.service)
      [[ "$scope" == user && "$description" == "OpenCode Web (SIFO managed)" \
        && "$execstart" == *"opencode"* && "$execstart" == *"serve"* ]] ;;
    sifo-backup.timer|sifo-backup.service)
      [[ "$description" == *"SIFO"* || "$execstart" == *"sifo-backup"* ]] ;;
    *)
      return 1 ;;
  esac
}

stop_unit() {
  local scope="$1" unit="$2" active="" load="" ctl_status=0
  if ! unit_exists "$scope" "$unit"; then
    log "[NOT INSTALLED] $scope $unit"
    return 0
  fi
  if ! managed_unit "$scope" "$unit"; then
    log "[PRESERVED] $scope $unit is not positively identified as SIFO-managed."
    return 0
  fi
  active="$(unit_active_state "$scope" "$unit")"
  load="$(unit_load_state "$scope" "$unit")"
  if ! unit_needs_stop "$scope" "$unit"; then
    log "[ALREADY STOPPED] $scope $unit (ActiveState=${active:-unknown}, LoadState=${load:-unknown})"
    return 0
  fi

  log "[STOP REQUESTED] $scope $unit (ActiveState=$active)"
  if [[ "$scope" == system ]]; then
    systemctl stop --no-block "$unit" || ctl_status=$?
  else
    userctl stop --no-block "$unit" || ctl_status=$?
  fi
  if [[ "$ctl_status" -ne 0 ]]; then
    log "[ERROR] $scope stop request failed for $unit (exit=$ctl_status)"
    FAILED=1
  fi
}

kill_stuck_unit() {
  local scope="$1" unit="$2"
  log "[TIMEOUT] Sending SIGKILL only to verified SIFO unit $scope $unit"
  if [[ "$scope" == system ]]; then
    systemctl kill --kill-who=all --signal=SIGKILL "$unit" || FAILED=1
    systemctl stop --no-block "$unit" || FAILED=1
  else
    userctl kill --kill-who=all --signal=SIGKILL "$unit" || FAILED=1
    userctl stop --no-block "$unit" || FAILED=1
  fi
}

verify_scope() {
  local scope="$1" unit state load
  shift
  for unit in "$@"; do
    if ! unit_exists "$scope" "$unit"; then
      log "[VERIFIED MISSING] $scope $unit"
      continue
    fi
    if ! managed_unit "$scope" "$unit"; then
      log "[PRESERVED] $scope $unit is not a recognized SIFO unit."
      continue
    fi
    state="$(unit_active_state "$scope" "$unit")"
    load="$(unit_load_state "$scope" "$unit")"
    if unit_needs_stop "$scope" "$unit"; then
      log "[ERROR] still active/transitioning: $scope $unit (ActiveState=$state, LoadState=$load)"
      FAILED=1
    else
      log "[VERIFIED STOPPED] $scope $unit (ActiveState=${state:-unknown}, LoadState=${load:-unknown})"
    fi
  done
}

# Let the HTTP response/API caller return before stopping SIFO itself.
sleep 2

for unit in "${SYSTEM_UNITS[@]}"; do stop_unit system "$unit"; done

if [[ -n "$TARGET_USER" && -n "$TARGET_HOME" && -S "$TARGET_RUNTIME/bus" ]]; then
  USER_MANAGER_AVAILABLE=1
  for unit in "${USER_UNITS[@]}"; do stop_unit user "$unit"; done
elif [[ -n "$TARGET_USER" ]]; then
  log "[USER SCOPE UNVERIFIED] $TARGET_USER has no reachable systemd user bus at $TARGET_RUNTIME/bus."
  USER_SCOPE_INCOMPLETE=1
else
  log "[USER SCOPE UNVERIFIED] SUDO_USER is unavailable; cannot safely identify a desktop user's systemd services."
  USER_SCOPE_INCOMPLETE=1
fi

# Wait for all verified SIFO units. Deactivating/activating states are not
# treated as stopped, even if systemctl is-active reports a non-zero status.
for ((second=0; second<25; second++)); do
  active=0
  for unit in "${SYSTEM_UNITS[@]}"; do
    if unit_exists system "$unit" && managed_unit system "$unit" && unit_needs_stop system "$unit"; then
      active=$((active+1))
    fi
  done
  if [[ "$USER_MANAGER_AVAILABLE" -eq 1 ]]; then
    for unit in "${USER_UNITS[@]}"; do
      if unit_exists user "$unit" && managed_unit user "$unit" && unit_needs_stop user "$unit"; then
        active=$((active+1))
      fi
    done
  fi
  [[ "$active" -eq 0 ]] && break
  sleep 1
done

# Escalate only positively identified units that remain active.
for unit in "${SYSTEM_UNITS[@]}"; do
  if unit_exists system "$unit" && managed_unit system "$unit" && unit_needs_stop system "$unit"; then
    kill_stuck_unit system "$unit"
  fi
done
if [[ "$USER_MANAGER_AVAILABLE" -eq 1 ]]; then
  for unit in "${USER_UNITS[@]}"; do
    if unit_exists user "$unit" && managed_unit user "$unit" && unit_needs_stop user "$unit"; then
      kill_stuck_unit user "$unit"
    fi
  done
fi

# Allow SIGKILL/stop jobs to settle, then verify ActiveState itself.
for ((second=0; second<8; second++)); do
  active=0
  for unit in "${SYSTEM_UNITS[@]}"; do
    if unit_exists system "$unit" && managed_unit system "$unit" && unit_needs_stop system "$unit"; then
      active=$((active+1))
    fi
  done
  if [[ "$USER_MANAGER_AVAILABLE" -eq 1 ]]; then
    for unit in "${USER_UNITS[@]}"; do
      if unit_exists user "$unit" && managed_unit user "$unit" && unit_needs_stop user "$unit"; then
        active=$((active+1))
      fi
    done
  fi
  [[ "$active" -eq 0 ]] && break
  sleep 1
done

verify_scope system "${SYSTEM_UNITS[@]}"
if [[ "$USER_MANAGER_AVAILABLE" -eq 1 ]]; then
  verify_scope user "${USER_UNITS[@]}"
fi

[[ "$USER_SCOPE_INCOMPLETE" -eq 0 ]] || FAILED=1
if [[ "$FAILED" -eq 0 ]]; then
  log "STOP ALL VERIFIED: every installed, recognized SIFO system/user unit is inactive."
else
  log "STOP ALL INCOMPLETE: inspect [ERROR] and [USER SCOPE UNVERIFIED] messages above."
fi
exit "$FAILED"
