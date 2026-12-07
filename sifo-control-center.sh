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
USER_RUNTIME="/run/user/$RUN_UID"
CORE_PROFILE_FILE="$RUN_HOME/.config/sifo/install-profile"
CORE_PROFILE=0
if [[ -r "$CORE_PROFILE_FILE" ]] && grep -qx 'core' "$CORE_PROFILE_FILE"; then
  CORE_PROFILE=1
fi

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

H=$((10#$(date +%H)))
if [ "$H" -lt 11 ]; then GR="🌅 Selamat pagi"; elif [ "$H" -lt 15 ]; then GR="🌞 Selamat siang"; elif [ "$H" -lt 18 ]; then GR="🌇 Selamat sore"; else GR="🌙 Selamat malam"; fi
clear 2>/dev/null || true
echo
line 66 0
echo "   🌈🚀✨💎  $(rb "DASHBOARD EKOSISTEM AI LOKAL & LAN BRIDGE" 0)  💎✨🚀🌈"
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
  printf " 🛡️ Profil SIFO-only aktif — Hermes Gateway tidak dinyalakan\n"
elif usr_exists "$HM-gateway.service"; then
  start_usr_optional "$HM-gateway.service" "Start Hermes Gateway"
elif sys_exists "$HM-gateway.service"; then
  start_sys_optional "$HM-gateway.service" "Start Hermes Gateway"
else
  printf " 💤 Hermes Gateway tidak ditemukan — dilewati\n"
fi

# The modified nesquena WebUI is separate from the original Hermes Webapp.
# Use the scope-aware manager; when there is no unit it runs ctl.sh as RUN_USER.
if [ "$CORE_PROFILE" -eq 1 ]; then
  printf " 🛡️ Profil SIFO-only aktif — WebUI modifan tidak dinyalakan\n"
elif [ -x /usr/local/bin/sifo-ecosystem ]; then
  /usr/local/bin/sifo-ecosystem webui-restart || true
elif [ -x "$SCRIPT_DIR/sifo-ecosystem.sh" ]; then
  bash "$SCRIPT_DIR/sifo-ecosystem.sh" webui-restart || true
else
  printf " ❌ sifo-ecosystem manager tidak ditemukan; WebUI tidak diubah.\n"

fi

# Start the LAN Bridge only after the modified WebUI /health endpoint answers.
WEBUI_READY=0
if [ "$CORE_PROFILE" -eq 0 ]; then
  for _ in $(seq 1 40); do
    if curl -fsS --max-time 2 -o /dev/null http://127.0.0.1:8787/health 2>/dev/null; then
      WEBUI_READY=1
      break
    fi
    sleep 0.5
  done
fi
if [ "$CORE_PROFILE" -eq 1 ]; then
  printf " 🛡️ Profil SIFO-only aktif — LAN Bridge tidak diubah oleh Control Center\n"
elif [ "$WEBUI_READY" -eq 1 ]; then
  printf " ✅ WebUI sehat; status socat Bridge sudah ditangani manager SIFO.\n"
else
  if sys_exists "$HM-lan-bridge.service" && sysctl is-active --quiet "$HM-lan-bridge.service" 2>/dev/null; then
    step "⏸️" "Stop Bridge because modified WebUI is offline" r sysctl stop "$HM-lan-bridge.service"
  fi
  printf " 💤 SIFO WebUI modifan belum sehat di 127.0.0.1:8787; Bridge 8888 tidak dijalankan.\n"

fi

echo
echo " 🧩 $(rb "Tidak ada proses pengguna yang dihentikan secara paksa" 6)"
echo " 🧩 $(rb "OpenCode dikelola terpisah oleh sifo-ecosystem.sh" 6)"
echo
echo " ⏳ $(rb "Memeriksa layanan..." 3) 🧘"
sleep 1

OK=0; TOTAL=0; HEARTS=""; BAR=""
row(){
  local ic="$1" nm="$2" lv="$3" st="$4" pt="$5" pn="$6" col="$7"
  local po si pi sc pc le lc
  po="$(chk_port "$pn")"; TOTAL=$((TOTAL+1))
  if [ "$st" = AKTIF ]; then si="🟢"; sc=46; else si="🔴"; sc=196; fi
  if [ "$po" = OPEN ]; then pi="✅"; pc=51; else pi="❌"; pc=203; fi
  if [ "$st" = AKTIF ] && [ "$po" = OPEN ]; then OK=$((OK+1)); HEARTS+="💚"; BAR+="🟩"; else HEARTS+="💔"; BAR+="🟥"; fi
  if [ "$lv" = system ]; then le="👑"; lc=208; else le="👤"; lc=39; fi
  printf " %s %s %s%-22s${N} %s %s%-6s${N} 🔌 %s%-11s${N} %s %s%-5s${N} %s %s%-6s${N}
" "$si" "$ic" "$(fc "$col")" "$nm" "$le" "$(fc "$lc")" "$lv" "$(fc "$col")" "$pt" "$si" "$(fc "$sc")" "$st" "$pi" "$(fc "$pc")" "$po"
}
optional_row_sys(){
  local unit="$1"; shift
  if sys_exists "$unit"; then row "$@"
  else printf " 💤 %-22s  system unit tidak ditemukan — dilewati
" "$2"; fi
}
optional_row_usr(){
  local unit="$1"; shift
  if usr_exists "$unit"; then row "$@"
  else printf " 💤 %-22s  user unit tidak ditemukan — dilewati
" "$2"; fi
}

LAN_IP="$(hostname -I 2>/dev/null | awk '{print $1}')"; LAN_IP=${LAN_IP:-"(tidak terhubung)"}
UP="$(uptime -p 2>/dev/null | sed 's/up //')"
LOAD="$(cut -d' ' -f1-3 /proc/loadavg 2>/dev/null)"
MEM="$(free -m 2>/dev/null | awk '/Mem:/{printf "%d/%d MB", $3, $2}')"
DSK="$(df -h / 2>/dev/null | awk 'NR==2{print $3"/"$2" ("$5")"}')"
MODELS="$(curl -fsS -m 2 http://127.0.0.1:11434/api/tags 2>/dev/null | python3 -c 'import json,sys; print(len(json.load(sys.stdin).get("models",[])))' 2>/dev/null || echo 0)"

echo
line 66 4
echo "   📊🔮 $(rb "STATUS LAYANAN REAL-TIME" 5) 🔮📊"
line 66 10
if sys_exists ollama.service; then row "🧠" "Ollama Engine (Vulkan)" system "$(chk_sys ollama.service)" ":11434" 11434 213
else printf " ❌ Ollama Engine (Vulkan)  system unit tidak ditemukan
"; fi
if usr_exists "litellm.service"; then
  optional_row_usr "litellm.service" "⚡" "LiteLLM Proxy Router" user "$(chk_usr litellm.service)" ":4000" 4000 226
else
  optional_row_sys "sifo-litellm.service" "⚡" "LiteLLM Proxy Router" system "$(chk_sys sifo-litellm.service)" ":4000" 4000 226
fi
if usr_exists "$HM-gateway.service"; then
  optional_row_usr "$HM-gateway.service" "🤖" "Hermes Web UI bawaan" user "$(chk_usr "$HM-gateway.service")" ":8000" 8000 120
elif sys_exists "$HM-gateway.service"; then
  optional_row_sys "$HM-gateway.service" "🤖" "Hermes Web UI bawaan" system "$(chk_sys "$HM-gateway.service")" ":8000" 8000 120
else
  if curl -fsS --max-time 2 -o /dev/null http://127.0.0.1:8000/ 2>/dev/null; then
    row "🤖" "Hermes Web UI bawaan" process "AKTIF" ":8000" 8000 120
  else
    printf " 💤 Hermes Gateway tidak aktif (port 8000)\n"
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
    printf " 💤 SIFO WebUI modifan tidak aktif (port 8787)\n"
  fi
fi
optional_row_sys "$HM-lan-bridge.service" "📡" "LAN Bridge (socat)" system "$(chk_sys "$HM-lan-bridge.service")" ":8888>8787" 8888 207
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
echo " 🏠 $(rb "Modif :" 4) ${E}[1;4;38;5;226mhttp://127.0.0.1:8787${N} 🔗"
echo " 📱 $(rb "LAN   :" 8) ${E}[1;4;38;5;51mhttp://${LAN_IP}:8888${N} 📶"
echo " 🤖 $(rb "Asli  :" 12) ${E}[1;4;38;5;213mhttp://127.0.0.1:8000${N} 🔗"
echo " 🔐 ${D}Sesi Webapp asli: sifo-ecosystem native-webui-open | Diagnosis: native-webui-diagnose${N}"
echo " 💡 ${D}Unit opsional yang tidak terpasang otomatis dilewati; tidak dibuat palsu.${N}"
echo " 💡 ${D}Manager lengkap: bash sifo-ecosystem.sh status|start|stop|install-menu${N}"
echo
Q=("🌟 Code hard, restart harder." "🚀 It works on my machine!" "🧠 Local AI > cloud AI." "☕ sudo make me a coffee." "🐧 Linux never sleeps." "🔥 Keep calm and build with Vulkan.")
echo " 💬 ${E}[3;38;5;219m${Q[$((RANDOM % ${#Q[@]}))]}${N}"
echo
printf '\a'
