#!/usr/bin/env bash
# SIFO Local AI + LAN Bridge Control Center
# Optional Hermes/LiteLLM units are discovered dynamically; missing units are skipped.
E=$'\033'
N="${E}[0m"; D="${E}[2m"; B="${E}[1m"
PAL=(196 202 208 214 220 190 154 82 48 51 39 33 99 129 201 207 213 219)
NP=${#PAL[@]}
rb(){ local s="$1" i; for ((i=0;i<${#s};i++)); do printf '%s' "${E}[1;38;5;${PAL[$(((i+${2:-0})%NP))]}m${s:i:1}"; done; printf '%s' "$N"; }
fc(){ printf '%s' "${E}[1;38;5;$1m"; }
line(){ local s="" i; for ((i=0;i<${1:-66};i++)); do s+="━"; done; echo " $(rb "$s" "${2:-0}")"; }
HM=hermes
SP=(🌑 🌒 🌓 🌔 🌕 🌖 🌗 🌘)
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
RUN_USER="${SUDO_USER:-${USER:-$(id -un)}}"
RUN_UID="$(id -u "$RUN_USER" 2>/dev/null || id -u)"
RUN_HOME="$(getent passwd "$RUN_USER" | cut -d: -f6)"
RUN_HOME="${RUN_HOME:-$HOME}"
SIFO_PROJECT_DIR="${SIFO_ROOT:-}"
for candidate in "$SCRIPT_DIR" "$SIFO_PROJECT_DIR" "$RUN_HOME/project/sifo-super-chat" "$RUN_HOME/sifo-super-chat" "$RUN_HOME/src/sifo-super-chat"; do
  if [[ -n "$candidate" && -f "$candidate/sifo-ctl.sh" && -f "$candidate/manage.py" ]]; then
    SIFO_PROJECT_DIR="$(cd -- "$candidate" && pwd -P)"
    break
  fi
done
USER_RUNTIME="/run/user/$RUN_UID"
CORE_PROFILE_FILE="$RUN_HOME/.config/sifo/install-profile"
CORE_PROFILE=0
if [[ -r "$CORE_PROFILE_FILE" ]] && grep -qx 'core' "$CORE_PROFILE_FILE"; then
  CORE_PROFILE=1
fi

stop_all_services() {
  local result=0 helper="/usr/local/sbin/sifo-system-stop" manager="/usr/local/bin/sifo-ecosystem"
  printf '\\n=== STOP ALL: SYSTEM + USER SYSTEMD ===\\n'
  # When launched from the checkout (including the desktop shortcut), reuse the
  # full SIFO controller so PID-tracked core processes are stopped as well.
  if [ -n "$SIFO_PROJECT_DIR" ] && [ -x "$SIFO_PROJECT_DIR/sifo-ctl.sh" ]; then
    bash "$SIFO_PROJECT_DIR/sifo-ctl.sh" stop-all
    return $?
  fi
  if [ -x "$helper" ]; then
    if [ "$(id -u)" -eq 0 ]; then
      "$helper" || result=1
    elif command -v sudo >/dev/null 2>&1; then
      sudo -n "$helper" || result=1
    else
      printf '[ERROR] sudo/helper shutdown tidak tersedia.\\n' >&2
      result=1
    fi
  else
    printf '[ERROR] Helper systemd SIFO tidak ditemukan: %s\\n' "$helper" >&2
    result=1
  fi

  if [ -x "$manager" ]; then
    if [ "$result" -eq 0 ]; then
      SIFO_SYSTEMD_ALREADY_STOPPED=1 "$manager" stop || result=1
    else
      "$manager" stop || result=1
    fi
  elif [ -x "$SCRIPT_DIR/sifo-ecosystem.sh" ]; then
    if [ "$result" -eq 0 ]; then
      SIFO_SYSTEMD_ALREADY_STOPPED=1 bash "$SCRIPT_DIR/sifo-ecosystem.sh" stop || result=1
    else
      bash "$SCRIPT_DIR/sifo-ecosystem.sh" stop || result=1
    fi
  else
    printf '[ERROR] Manager ekosistem tidak ditemukan; proses WebUI/OpenCode tidak dapat diverifikasi.\\n' >&2
    result=1
  fi

  if [ "$result" -eq 0 ]; then
    printf '[OK] Seluruh unit systemd SIFO/pendamping yang dikenali dan proses terkelola sudah dihentikan.\\n'
  else
    printf '[WARN] Ada layanan yang belum dapat diverifikasi berhenti; periksa status dan pesan di atas.\\n' >&2
  fi
  return "$result"
}

case "${1:-}" in
  stop-all|--stop-all)
    stop_all_services
    exit $?
    ;;
  restart-all|--restart-all)
    if [ -n "$SIFO_PROJECT_DIR" ] && [ -x "$SIFO_PROJECT_DIR/sifo-ctl.sh" ]; then
      exec bash "$SIFO_PROJECT_DIR/sifo-ctl.sh" restart-all
    fi
    printf '[ERROR] sifo-ctl.sh tidak ditemukan; restart-all tidak dapat dijalankan dengan aman.\\n' >&2
    exit 69
    ;;
  ""|start|--start)
    ;;
  help|--help|-h)
    printf 'Usage: sifo-control-center [start|stop-all|restart-all]\\n'
    exit 0
    ;;
  *)
    printf 'Unknown action: %s\\nUsage: sifo-control-center [start|stop-all|restart-all]\\n' "$1" >&2
    exit 64
    ;;
esac

userctl(){
  if [ -S "$USER_RUNTIME/bus" ]; then
    if [ "$(id -un)" = "$RUN_USER" ]; then
      XDG_RUNTIME_DIR="$USER_RUNTIME" DBUS_SESSION_BUS_ADDRESS="unix:path=$USER_RUNTIME/bus" systemctl --user "$@"
    else
      sudo -u "$RUN_USER" env XDG_RUNTIME_DIR="$USER_RUNTIME" DBUS_SESSION_BUS_ADDRESS="unix:path=$USER_RUNTIME/bus" systemctl --user "$@"
    fi
  else
    return 1
  fi
}
sysctl(){ if [ "$(id -u)" -eq 0 ]; then systemctl "$@"; else sudo systemctl "$@"; fi; }
sys_exists(){ sysctl cat "$1" >/dev/null 2>&1; }
usr_exists(){ userctl cat "$1" >/dev/null 2>&1; }

step(){
  local ic="$1" msg="$2" mode="$3" pid rc i=0
  shift 3
  "$@" >/dev/null 2>&1 & pid=$!
  while kill -0 "$pid" 2>/dev/null; do
    printf "\r %s %s %s\033[K" "${SP[i%8]}" "$ic" "$(rb "$msg" "$i")"
    i=$((i+1)); sleep 0.09
  done
  wait "$pid"; rc=$?
  if [ "$rc" -eq 0 ]; then
    printf "\r ✅ %s %s ${E}[1;38;5;46mberhasil${N} 🎉\033[K
" "$ic" "$(rb "$msg" 3)"
  elif [ "$mode" = c ]; then
    printf "\r 💤 %s %s ${D}tidak ada yang perlu dibersihkan${N} 😴\033[K
" "$ic" "$(rb "$msg" 3)"
  else
    printf "\r ❌ %s %s ${E}[1;38;5;196mgagal${N} 🆘\033[K
" "$ic" "$(rb "$msg" 3)"
  fi
  return 0
}
start_sys_optional(){
  local unit="$1" label="$2"
  if sys_exists "$unit"; then step "▶️" "$label" r sysctl start "$unit"
  else printf " 💤 %s tidak ditemukan — dilewati
" "$label"; fi
}
start_usr_optional(){
  local unit="$1" label="$2"
  if usr_exists "$unit"; then step "▶️" "$label" r userctl start "$unit"
  else printf " 💤 %s tidak ditemukan / user bus tidak tersedia — dilewati
" "$label"; fi
}
chk_sys(){ sysctl is-active --quiet "$1" 2>/dev/null && echo AKTIF || echo MATI; }
chk_usr(){ userctl is-active --quiet "$1" 2>/dev/null && echo AKTIF || echo MATI; }
chk_port(){ ss -H -ltn 2>/dev/null | grep -Eq ":$1([[:space:]]|$)" && echo OPEN || echo CLOSED; }

# The checkout controller is the single source of truth for Start All,
# Stop All and Restart All. Keep the legacy dashboard only as a fallback.
if [[ -n "$SIFO_PROJECT_DIR" && -x "$SIFO_PROJECT_DIR/sifo-ctl.sh" ]]; then
  exec bash "$SIFO_PROJECT_DIR/sifo-ctl.sh" start
fi

H=$((10#$(date +%H)))
if [ "$H" -lt 11 ]; then GR="🌅 Selamat pagi"; elif [ "$H" -lt 15 ]; then GR="🌞 Selamat siang"; elif [ "$H" -lt 18 ]; then GR="🌇 Selamat sore"; else GR="🌙 Selamat malam"; fi
clear 2>/dev/null || true
echo
line 66 0
if [ "$CORE_PROFILE" -eq 1 ]; then
  echo "   🌈🚀✨💎  $(rb "DASHBOARD SIFO SUPER CHAT" 0)  💎✨🚀🌈"
else
  echo "   🌈🚀✨💎  $(rb "DASHBOARD EKOSISTEM AI LOKAL & LAN BRIDGE" 0)  💎✨🚀🌈"
fi
echo "   🔥🤖🧠⚡  $(rb "ULTIMATE CONTROL CENTER  •  PRO EDITION" 6)  ⚡🧠🤖🔥"
line 66 9
echo "   $GR, ${B}$(whoami)${N} 👋😎  ${D}$(hostname)${N} 🖥️"
echo
echo " 🔄🔥 $(rb "TAHAP 1 : NYALAKAN LAYANAN" 2) 🔥🔄"
echo
step "🔃" "Reload systemd system" r sysctl daemon-reload
if userctl daemon-reload >/dev/null 2>&1; then
  printf " ✅ Reload systemd user berhasil
"
else
  printf " 💤 systemd user bus tidak tersedia — dilewati
"
fi

if sys_exists ollama.service; then
  step "🧠" "Start Ollama Engine (existing Vulkan config)" r sysctl start ollama.service
else
  printf " ❌ ollama.service tidak ditemukan
"
fi
if usr_exists "litellm.service"; then
  start_usr_optional "litellm.service" "Start LiteLLM Proxy"
else
  start_sys_optional "sifo-litellm.service" "Start SIFO LiteLLM Proxy"
fi
if [ "$CORE_PROFILE" -eq 1 ]; then
  printf " 🛡️ Profil SIFO-only aktif — Hermes, kedua WebUI, OpenCode, dan LAN Bridge bukan layanan dalam profil ini.\\n"
else
  # Start only companion units that are actually installed. The modified
  # WebUI and Bridge stay coupled to their known systemd units and health check.
  if usr_exists "$HM-gateway.service"; then
    start_usr_optional "$HM-gateway.service" "Start Hermes Gateway"
  elif sys_exists "$HM-gateway.service"; then
    start_sys_optional "$HM-gateway.service" "Start Hermes Gateway"
  else
    printf " 💤 Hermes Gateway tidak ditemukan — dilewati\\n"
  fi
  if usr_exists "$HM-webui.service"; then
    start_usr_optional "$HM-webui.service" "Start SIFO WebUI modifan"
  elif sys_exists "$HM-webui.service"; then
    start_sys_optional "$HM-webui.service" "Start SIFO WebUI modifan"
  else
    printf " 💤 Unit SIFO WebUI modifan tidak ditemukan — dilewati\\n"
  fi
  if sys_exists "$HM-lan-bridge.service"; then
    if curl -fsS --max-time 2 -o /dev/null http://127.0.0.1:8787/health 2>/dev/null; then
      start_sys_optional "$HM-lan-bridge.service" "Start LAN Bridge"
    else
      printf " 💤 LAN Bridge menunggu WebUI modifan sehat di port 8787\\n"
    fi
  else
    printf " 💤 LAN Bridge tidak ditemukan — dilewati\\n"
  fi
  if usr_exists "$HM-gateway.service"; then
    optional_row_usr "$HM-gateway.service" "🤖" "Hermes Webapp asli" user "$(chk_usr "$HM-gateway.service")" ":8000" 8000 120
  elif sys_exists "$HM-gateway.service"; then
    optional_row_sys "$HM-gateway.service" "🤖" "Hermes Webapp asli" system "$(chk_sys "$HM-gateway.service")" ":8000" 8000 120
  else
    if curl -fsS --max-time 2 -o /dev/null http://127.0.0.1:8000/ 2>/dev/null; then
      row "🤖" "Hermes Webapp asli" process "AKTIF" ":8000" 8000 120
    else
      printf " 💤 Hermes Gateway tidak ditemukan/aktif (port 8000)\\n"
    fi
  fi
  if usr_exists "$HM-webui.service"; then
    optional_row_usr "$HM-webui.service" "🌐" "SIFO WebUI modifan" user "$(chk_usr "$HM-webui.service")" ":8787" 8787 51
  elif sys_exists "$HM-webui.service"; then
    optional_row_sys "$HM-webui.service" "🌐" "SIFO WebUI modifan" system "$(chk_sys "$HM-webui.service")" ":8787" 8787 51
  else
    if curl -fsS --max-time 2 -o /dev/null http://127.0.0.1:8787/health 2>/dev/null; then
      row "🌐" "SIFO WebUI modifan" process "AKTIF" ":8787" 8787 51
    else
      printf " 💤 SIFO WebUI modifan tidak ditemukan/aktif (port 8787)\\n"
    fi
  fi
  optional_row_sys "$HM-lan-bridge.service" "📡" "LAN Bridge (socat)" system "$(chk_sys "$HM-lan-bridge.service")" ":8888>8787" 8888 207
fi
line 66 14

echo
echo "   🖥️ $(rb "INFO SISTEM" 7) 🖥️"
echo "   ⏱️ ${E}[1;38;5;117mUptime  :${N} $UP"
echo "   🔥 ${E}[1;38;5;209mCPU Load :${N} $LOAD"
echo "   🧮 ${E}[1;38;5;156mRAM      :${N} $MEM"
echo "   💾 ${E}[1;38;5;222mDisk /   :${N} $DSK"
echo "   📦 ${E}[1;38;5;183mModel AI :${N} $MODELS model di Ollama 🦙"
echo "   📅 ${E}[1;38;5;159mWaktu    :${N} $(date '+%A, %d %B %Y  🕒 %H:%M:%S')"

if [ "$TOTAL" -gt 0 ] && [ "$OK" -eq "$TOTAL" ]; then SC=46; MSG="🎆🎇✨ SEMUA SISTEM MELUNCUR MULUS ✨🎇🎆"; EM="🏆😎"
elif [ "$OK" -gt 0 ]; then SC=220; MSG="🚨⚠️ ADA LAYANAN YANG BERMASALAH ⚠️🚨"; EM="🛠️🤔"
else SC=196; MSG="💥☠️ LAYANAN TIDAK AKTIF / TIDAK TERSEDIA ☠️💥"; EM="🆘😱"; fi
PCT=0; [ "$TOTAL" -gt 0 ] && PCT=$((OK*100/TOTAL))
echo
line 66 2
echo "   $HEARTS  $(fc "$SC")${OK}/${TOTAL} sehat${N}  $EM"
echo "   $BAR  $(fc "$SC")${PCT}%${N}"
echo "   $(rb "$MSG" 0)"
line 66 12
echo
if [ "$CORE_PROFILE" -eq 1 ]; then
  echo " 🧠 ${D}Profil SIFO-only: hanya SIFO Super Chat di http://127.0.0.1:7779 (LAN memakai IP server dan port 7779). ${N}"
else
  echo " 🏠 $(rb "Modif :" 4) ${E}[1;4;38;5;226mhttp://127.0.0.1:8787${N} 🔗"
  echo " 📱 $(rb "LAN   :" 8) ${E}[1;4;38;5;51mhttp://${LAN_IP}:8888${N} 📶"
  echo " 🤖 $(rb "Asli  :" 12) ${E}[1;4;38;5;213mhttp://127.0.0.1:8000${N} 🔗"
  echo " 🔐 ${D}Sesi Webapp asli: sifo-ecosystem native-webui-open | Diagnosis: native-webui-diagnose${N}"
fi
echo " 💡 ${D}Unit opsional yang tidak terpasang otomatis dilewati; tidak dibuat palsu.${N}"
echo " 💡 ${D}Manager lengkap: bash sifo-ecosystem.sh status|start|stop|install-menu${N}"
echo
Q=("🌟 Code hard, restart harder." "🚀 It works on my machine!" "🧠 Local AI > cloud AI." "☕ sudo make me a coffee." "🐧 Linux never sleeps." "🔥 Keep calm and build with Vulkan.")
echo " 💬 ${E}[3;38;5;219m${Q[$((RANDOM % ${#Q[@]}))]}${N}"
echo
printf '\a'
