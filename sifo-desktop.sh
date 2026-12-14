#!/usr/bin/env bash
# SIFO Super Chat desktop launchers — freedesktop.org compliant.
# The brain-circuit motif is based on Tabler Icons (MIT):
# https://github.com/tabler/tabler-icons
set -Eeuo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
LANG_CODE="${SIFO_LANG:-id}"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
APP_DIR="$DATA_HOME/applications"
ICON_DIR="$DATA_HOME/icons/hicolor/scalable/apps"
MAIN_ID="start-sifo-super-chat"
STOP_ID="stop-sifo-super-chat"
LEGACY_MAIN_ID="super-sifo-chat"
LEGACY_STOP_ID="super-sifo-chat-stop"

say() {
  if [ "$LANG_CODE" = "en" ]; then printf '%s\n' "$2"; else printf '%s\n' "$1"; fi
}
ok() { printf '[OK] %s\n' "$*"; }
fail() { printf '[ERROR] %s\n' "$*" >&2; exit 1; }

refresh_cache() {
  command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APP_DIR" >/dev/null 2>&1 || true
  command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -tf "$DATA_HOME/icons/hicolor" >/dev/null 2>&1 || true
  command -v kbuildsycoca6 >/dev/null 2>&1 && kbuildsycoca6 >/dev/null 2>&1 || true
  command -v kbuildsycoca5 >/dev/null 2>&1 && kbuildsycoca5 >/dev/null 2>&1 || true
}

install_icons() {
  mkdir -p "$ICON_DIR"
  cat > "$ICON_DIR/$MAIN_ID.svg" <<'SVGMAIN'
<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256">
 <defs>
  <linearGradient id="bg" x1="18" y1="12" x2="236" y2="246" gradientUnits="userSpaceOnUse"><stop stop-color="#06B6D4"/><stop offset=".48" stop-color="#2563EB"/><stop offset="1" stop-color="#7C3AED"/></linearGradient>
  <radialGradient id="glow" cx="0" cy="0" r="1" gradientTransform="matrix(0 176 -176 0 92 54)" gradientUnits="userSpaceOnUse"><stop stop-color="#fff" stop-opacity=".42"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
  <filter id="shadow" x="28" y="26" width="204" height="210" color-interpolation-filters="sRGB" filterUnits="userSpaceOnUse"><feGaussianBlur stdDeviation="7"/></filter>
 </defs>
 <rect x="8" y="8" width="240" height="240" rx="58" fill="#07152F"/>
 <rect x="8" y="8" width="240" height="240" rx="58" fill="url(#bg)"/>
 <rect x="8" y="8" width="240" height="240" rx="58" fill="url(#glow)"/>
 <path d="M53 66c0-13 10-23 23-23h104c13 0 23 10 23 23v88c0 13-10 23-23 23h-53l-40 31v-31H76c-13 0-23-10-23-23V66Z" fill="#07152F" fill-opacity=".32" filter="url(#shadow)"/>
 <path d="M48 61c0-13 10-23 23-23h114c13 0 23 10 23 23v91c0 13-10 23-23 23h-48l-39 31v-31H71c-13 0-23-10-23-23V61Z" fill="#0B1738" fill-opacity=".88" stroke="#fff" stroke-opacity=".88" stroke-width="5" stroke-linejoin="round"/>
 <g transform="translate(68 66) scale(5)" fill="none" stroke="#fff" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
  <!-- Tabler brain-circuit icon, MIT licensed -->
  <path d="M8.5 13a3.5 3.5 0 0 1 3.5 3.5v1a3.5 3.5 0 0 1-7 0v-1.8"/>
  <path d="M6.5 16a3.5 3.5 0 0 1 0-7h.5"/>
  <path d="M5 9.3V6.5a3.5 3.5 0 0 1 7 0v10"/>
  <path d="M12 8h4l1.586-1.586M12 12h5M12 16h4l1.586 1.586"/>
  <circle cx="19" cy="5" r="2"/><circle cx="19" cy="12" r="2"/><circle cx="19" cy="19" r="2"/>
 </g>
 <circle cx="208" cy="202" r="17" fill="#22D3EE" stroke="#fff" stroke-width="4"/>
 <path d="m200 202 6 6 11-13" fill="none" stroke="#082F49" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
SVGMAIN

  cat > "$ICON_DIR/$STOP_ID.svg" <<'SVGSTOP'
<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256">
 <defs>
  <linearGradient id="bg" x1="18" y1="12" x2="238" y2="246" gradientUnits="userSpaceOnUse"><stop stop-color="#FB7185"/><stop offset=".48" stop-color="#DC2626"/><stop offset="1" stop-color="#7F1D1D"/></linearGradient>
  <radialGradient id="shine" cx="0" cy="0" r="1" gradientTransform="matrix(0 160 -160 0 90 52)" gradientUnits="userSpaceOnUse"><stop stop-color="#fff" stop-opacity=".38"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
 </defs>
 <rect x="8" y="8" width="240" height="240" rx="58" fill="#2B0B16"/>
 <rect x="8" y="8" width="240" height="240" rx="58" fill="url(#bg)"/>
 <rect x="8" y="8" width="240" height="240" rx="58" fill="url(#shine)"/>
 <circle cx="128" cy="128" r="78" fill="#450A0A" fill-opacity=".28" stroke="#fff" stroke-opacity=".9" stroke-width="7"/>
 <path d="M128 66v66" stroke="#fff" stroke-width="16" stroke-linecap="round"/>
 <path d="M82 91a60 60 0 1 0 92 0" fill="none" stroke="#fff" stroke-width="16" stroke-linecap="round"/>
 <path d="M94 184h68" stroke="#FEE2E2" stroke-width="7" stroke-linecap="round" opacity=".9"/>
</svg>
SVGSTOP
}

install_launchers() {
  local main_comment_en main_comment_id stop_comment_en stop_comment_id
  mkdir -p "$APP_DIR"
  install_icons
  if [ -r "$HOME/.config/sifo/install-profile" ] && grep -qx 'standalone' "$HOME/.config/sifo/install-profile"; then
    main_comment_en="Start SIFO Super Chat only"
    main_comment_id="Mulai SIFO Super Chat saja"
    stop_comment_en="Stop only SIFO and its internal Git/SQLite service"
    stop_comment_id="Hentikan hanya SIFO dan layanan internal Git/SQLite"
  elif [ -r "$HOME/.config/sifo/install-profile" ] && grep -qx 'core' "$HOME/.config/sifo/install-profile"; then
    main_comment_en="Start only services selected by the installation profile"
    main_comment_id="Mulai hanya layanan yang dipilih sesuai profil instalasi"
    stop_comment_en="Stop and verify every recognized SIFO and companion systemd service"
    stop_comment_id="Hentikan dan verifikasi semua systemd SIFO dan layanan pendamping yang dikenali"
  else
    main_comment_en="Start services selected by the installation profile (all installed services for Install All/Skip)"
    main_comment_id="Mulai layanan sesuai profil instalasi (semua layanan terpasang untuk Install All/Skip)"
    stop_comment_en="Stop SIFO, Ollama, LiteLLM, Hermes, OpenCode Web and managed companion services"
    stop_comment_id="Matikan SIFO, Ollama, LiteLLM, Hermes, OpenCode Web, dan seluruh layanan pendamping terkelola"
  fi
  cat > "$APP_DIR/$MAIN_ID.desktop" <<DESKTOPMAIN
[Desktop Entry]
Type=Application
Version=1.0
Name=start-sifo-super-chat
Name[id]=start-sifo-super-chat
Name[en]=start-sifo-super-chat
GenericName=Local AI Applications and Servers
GenericName[id]=Semua Aplikasi dan Server AI Lokal
Comment=$main_comment_en
Comment[id]=$main_comment_id
Exec="/bin/bash" "$DIR/sifo-ctl.sh" open
TryExec=/bin/bash
Icon=$MAIN_ID
Terminal=true
StartupNotify=true
StartupWMClass=sifo-super-chat
Categories=Network;Chat;Development;Science;Utility;
Keywords=SIFO;AI;Chat;Ollama;LiteLLM;Local AI;
DESKTOPMAIN

  cat > "$APP_DIR/$STOP_ID.desktop" <<DESKTOPSTOP
[Desktop Entry]
Type=Application
Version=1.0
Name=stop-sifo-super-chat
Name[id]=stop-sifo-super-chat
Name[en]=stop-sifo-super-chat
GenericName=Stop All AI Applications and Servers
GenericName[id]=Matikan Semua Aplikasi dan Server AI
Comment=$stop_comment_en
Comment[id]=$stop_comment_id
Exec="/bin/bash" "$DIR/sifo-ctl.sh" stop-all
TryExec=/bin/bash
Icon=$STOP_ID
Terminal=true
Categories=System;Utility;
Keywords=SIFO;AI;Stop;Shutdown;Services;
DESKTOPSTOP
  chmod 0644 "$APP_DIR/$MAIN_ID.desktop" "$APP_DIR/$STOP_ID.desktop"
  # Remove launchers/icons from the previous naming scheme after creating the new entries.
  rm -f "$APP_DIR/$LEGACY_MAIN_ID.desktop" "$APP_DIR/$LEGACY_STOP_ID.desktop" "$APP_DIR/sifo-super-chat.desktop"
  rm -f "$ICON_DIR/$LEGACY_MAIN_ID.svg" "$ICON_DIR/$LEGACY_STOP_ID.svg" "$ICON_DIR/sifo-super-chat.svg"
  refresh_cache
  ok "$(say "Menu terpasang: $MAIN_ID dan $STOP_ID" "Menu entries installed: $MAIN_ID and $STOP_ID")"
  ok "$(say "Ikon SVG resolusi-vektor tersedia untuk semua skala layar." "Scalable SVG icons are installed for all display sizes.")"
}

remove_launchers() {
  rm -f "$APP_DIR/$MAIN_ID.desktop" "$APP_DIR/$STOP_ID.desktop"
  rm -f "$APP_DIR/$LEGACY_MAIN_ID.desktop" "$APP_DIR/$LEGACY_STOP_ID.desktop" "$APP_DIR/sifo-super-chat.desktop"
  rm -f "$ICON_DIR/$MAIN_ID.svg" "$ICON_DIR/$STOP_ID.svg"
  rm -f "$ICON_DIR/$LEGACY_MAIN_ID.svg" "$ICON_DIR/$LEGACY_STOP_ID.svg" "$ICON_DIR/sifo-super-chat.svg"
  for size in 16 32 48 64 128 256; do
    rm -f "$DATA_HOME/icons/hicolor/${size}x${size}/apps/sifo-super-chat.png"
  done
  refresh_cache
  ok "$(say "Dua menu dan ikon SIFO dihapus; layanan dan data tidak disentuh." "Both SIFO menu entries and icons removed; services and data untouched.")"
}

status_launchers() {
  for id in "$MAIN_ID" "$STOP_ID"; do
    [ -f "$APP_DIR/$id.desktop" ] && ok "$id: installed" || printf '[MISSING] %s\n' "$id"
    [ -f "$ICON_DIR/$id.svg" ] && ok "$id icon: installed" || printf '[MISSING] %s icon\n' "$id"
  done
}

case "${1:-install}" in
  install) install_launchers ;;
  --remove|remove) remove_launchers ;;
  --status|status) status_launchers ;;
  *) echo "Usage: bash sifo-desktop.sh {install|--remove|--status}" >&2; exit 2 ;;
esac
