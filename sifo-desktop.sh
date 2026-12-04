#!/usr/bin/env bash
# SIFO Super Chat (proyek: ai_otak_lokal) - sifo-desktop.sh
# Lisensi skrip & komentar / License for script & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen yang dikendalikan mempertahankan lisensinya masing-masing / Controlled components
# keep their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
# ============================================================
#  SIFO Desktop Shortcut (bilingual ID/EN)
#  Memasang shortcut menu aplikasi freedesktop standar:
#  bekerja di KDE Plasma, GNOME, MATE, Cinnamon, XFCE, LXQt,
#  Budgie, dan desktop lain yang patuh freedesktop.
#    - Ikon SVG + PNG (hicolor, semua ukuran bila ada konverter)
#    - Entri menu + Desktop Actions (Buka / Stop / Status)
#    - Refresh cache menu tiap DE (guarded, semua opsional)
#
#  Installs a freedesktop-standard application-menu shortcut:
#  works on KDE Plasma, GNOME, MATE, Cinnamon, XFCE, LXQt,
#  Budgie, and any freedesktop-compliant desktop.
#
#  Pemakaian / Usage:
#    bash sifo-desktop.sh            (pasang / install)
#    bash sifo-desktop.sh --remove   (hapus / remove)
#    bash sifo-desktop.sh --status   (cek / check)
# ============================================================
set -u

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
B="${SIFO_LANG:-id}"
NAMA="sifo-super-chat"
APP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICON_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor"

if [ -t 1 ]; then
  CYAN=$'\033[1;36m'; HIJAU=$'\033[1;32m'; MERAH=$'\033[1;31m'; KUNING=$'\033[1;33m'; MUDA=$'\033[2m'; TEBAL=$'\033[1m'; NOL=$'\033[0m'
else
  CYAN=""; HIJAU=""; MERAH=""; KUNING=""; MUDA=""; TEBAL=""; NOL=""
fi

m() { [ "$B" = "$1" ] && { shift; printf '%s\n' "$*"; }; return 0; }
ok()   { printf '%s[OK]%s %s\n' "$HIJAU" "$NOL" "$*"; }
gal()  { printf '%s[!!]%s %s\n' "$MERAH" "$NOL" "$*"; }
info() { printf '%s[SIFO]%s %s\n' "$CYAN" "$NOL" "$*"; }

SPIN_PID=""
mulai_spin() {
  [ -t 1 ] || return 0
  local teks="$1"
  (
    tput civis 2>/dev/null || true
    local i=0 frames='⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏'
    while :; do
      printf '\r%s%s %s%s' "$CYAN" "${frames:$((i % 10)):1}" "$teks" "$NOL"
      i=$((i + 1)); sleep 0.08
    done
  ) &
  SPIN_PID=$!
}
henti_spin() {
  if [ -n "$SPIN_PID" ]; then
    kill "$SPIN_PID" 2>/dev/null || true
    wait "$SPIN_PID" 2>/dev/null || true
    SPIN_PID=""
  fi
  [ -t 1 ] && printf '\r\033[K'
  return 0
}

banner() {
  printf '%s' "$CYAN"
  cat <<'BANNER'
   ____  ___ ___________   ____  ____  __    ___  ____
  / ___|/ _ \__  / ____| |  _ \|  _ \/  \  / _ \/ ___|
  \___ \ (_) |/ /|  _|   | |_) | |_) / _ \ | | | \___ \
   ___) \__, / / | |___  |  _ <|  __/ ___ \| |_| |___) |
  |____/  /_//_/ |_____| |_| \_\_| /_/   \_\___/|____/
BANNER
  printf '%s        Desktop Shortcut  •  %s%s\n\n' "$MUDA" "$APP_DIR/$NAMA.desktop" "$NOL"
}

# ------------------------------------------------------------
#  IKON: SVG (gradient + gelembung chat + node otak)
#  ICON: SVG (gradient + chat bubble + brain nodes)
# ------------------------------------------------------------
pasang_ikon_svg() {
  local svg_target="$ICON_DIR/scalable/apps/$NAMA.svg"
  mulai_spin "$(m id "menulis ikon SVG..." && m en "writing SVG icon...")"
  mkdir -p "$(dirname "$svg_target")"
  cat > "$svg_target" <<'SVGEOF'
<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256">
  <defs>
    <linearGradient id="sifo-bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#0ea5e9"/>
      <stop offset="0.5" stop-color="#2563eb"/>
      <stop offset="1" stop-color="#7c3aed"/>
    </linearGradient>
    <radialGradient id="sifo-glow" cx="0.5" cy="0.4" r="0.6">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0.55"/>
      <stop offset="1" stop-color="#ffffff" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <rect x="8" y="8" width="240" height="240" rx="56" ry="56" fill="url(#sifo-bg)"/>
  <rect x="8" y="8" width="240" height="240" rx="56" ry="56" fill="url(#sifo-glow)"/>
  <g stroke="#ffffff" stroke-opacity="0.85" stroke-width="5" fill="none">
    <path d="M128 84 L84 128 L128 172 L172 128 Z"/>
    <path d="M128 84 L128 48"/>
    <path d="M84 128 L48 128"/>
    <path d="M172 128 L208 128"/>
    <path d="M128 172 L128 208"/>
  </g>
  <g fill="#ffffff">
    <circle cx="128" cy="48" r="14"/>
    <circle cx="48" cy="128" r="14"/>
    <circle cx="208" cy="128" r="14"/>
    <circle cx="128" cy="208" r="14"/>
    <circle cx="128" cy="128" r="26" fill-opacity="0.95"/>
  </g>
  <g transform="translate(56,28)">
    <path d="M0 0 h96 a18 18 0 0 1 18 18 v52 a18 18 0 0 1 -18 18 h-58 l-24 22 v-22 h-14 a18 18 0 0 1 -18 -18 v-52 a18 18 0 0 1 18 -18 z"
          fill="#0f172a" fill-opacity="0.82" stroke="#ffffff" stroke-opacity="0.9" stroke-width="5" transform="translate(4,4) scale(0.98)"/>
    <g fill="#ffffff" transform="translate(28,30)">
      <circle cx="0" cy="14" r="9"/>
      <circle cx="30" cy="14" r="9"/>
      <circle cx="60" cy="14" r="9"/>
    </g>
  </g>
</svg>
SVGEOF
  henti_spin
  ok "$(m id "ikon SVG: $svg_target" && m en "SVG icon: $svg_target")"
}

pasang_ikon_png() {
  local svg_src="$ICON_DIR/scalable/apps/$NAMA.svg"
  command -v rsvg-convert >/dev/null 2>&1 || command -v inkscape >/dev/null 2>&1 || \
  command -v convert >/dev/null 2>&1 || command -v magick >/dev/null 2>&1 || return 0
  local ukuran p out
  for ukuran in 16 32 48 64 128 256; do
    out="$ICON_DIR/${ukuran}x${ukuran}/apps/$NAMA.png"
    mkdir -p "$(dirname "$out")"
    if command -v rsvg-convert >/dev/null 2>&1; then
      rsvg-convert -w "$ukuran" -h "$ukuran" "$svg_src" -o "$out" 2>/dev/null || true
    elif command -v inkscape >/dev/null 2>&1; then
      inkscape "$svg_src" --export-width="$ukuran" --export-height="$ukuran" --export-filename="$out" >/dev/null 2>&1 || true
    elif command -v magick >/dev/null 2>&1; then
      magick -background none "$svg_src" -resize "${ukuran}x${ukuran}" "$out" 2>/dev/null || true
    else
      convert -background none "$svg_src" -resize "${ukuran}x${ukuran}" "$out" 2>/dev/null || true
    fi
  done
  ok "$(m id "ikon PNG 16-256px dibuat (bila konverter tersedia)" && m en "PNG icons 16-256px generated (when a converter is available)")"
  p=""
}

refresh_cache() {
  mulai_spin "$(m id "menyegarkan cache menu/ikon..." && m en "refreshing menu/icon caches...")"
  command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APP_DIR" >/dev/null 2>&1
  command -v gtk-update-icon-cache   >/dev/null 2>&1 && gtk-update-icon-cache -tf "$ICON_DIR" >/dev/null 2>&1
  command -v kbuildsycoca5           >/dev/null 2>&1 && kbuildsycoca5 >/dev/null 2>&1
  command -v kbuildsycoca6           >/dev/null 2>&1 && kbuildsycoca6 >/dev/null 2>&1
  henti_spin
  ok "$(m id "cache menu & ikon disegarkan" && m en "menu & icon caches refreshed")"
}

# ------------------------------------------------------------
#  PASANG / INSTALL
# ------------------------------------------------------------
cmd_pasang() {
  banner
  info "$(m id "Memasang shortcut desktop SIFO Super Chat..." && m en "Installing SIFO Super Chat desktop shortcut...")"
  mkdir -p "$APP_DIR"
  pasang_ikon_svg
  pasang_ikon_png
  local desktop="$APP_DIR/$NAMA.desktop"
  mulai_spin "$(m id "menulis entri menu aplikasi..." && m en "writing application menu entry...")"
  cat > "$desktop" <<DESKTOPEOF
[Desktop Entry]
Type=Application
Version=1.0
Name=SIFO Super Chat
Name[id]=SIFO Super Chat
GenericName=Local AI Chat
GenericName[id]=Chat AI Lokal
Comment=Self-learning local AI: Ollama + LiteLLM + SQLite-vec + Multi-Git + Mind Map
Comment[id]=AI lokal yang belajar sendiri: Ollama + LiteLLM + SQLite-vec + Multi-Git + Mind Map
Exec=$DIR/sifo-ctl.sh open
Path=$DIR
TryExec=$DIR/sifo-ctl.sh
Icon=$NAMA
Terminal=false
StartupNotify=true
StartupWMClass=sifo-super-chat
Categories=Network;Chat;Development;Science;
Keywords=SIFO;AI;Chat;Ollama;LiteLLM;LLM;Mind Map;Offline;
Actions=stop;status;

[Desktop Action stop]
Name=Stop All Services
Name[id]=Matikan Semua Layanan
Icon=process-stop
Exec=$DIR/sifo-ctl.sh stop

[Desktop Action status]
Name=Service Status
Name[id]=Status Layanan
Icon=dialog-information
Exec=$DIR/sifo-ctl.sh status
Terminal=true
DESKTOPEOF
  chmod 644 "$desktop"
  henti_spin
  ok "$(m id "shortcut: $desktop" && m en "shortcut: $desktop")"
  refresh_cache
  echo
  ok "$(m id "Shortcut terpasang: cari \"SIFO Super Chat\" di menu aplikasi" && m en "Shortcut installed: find \"SIFO Super Chat\" in your application menu")"
  info "$(m id "(KDE/GNOME/MATE/Cinnamon/XFCE/LXQt/Budgie — freedesktop standar)" && m en "(KDE/GNOME/MATE/Cinnamon/XFCE/LXQt/Budgie — freedesktop standard)")"
}

# ------------------------------------------------------------
#  HAPUS / REMOVE
# ------------------------------------------------------------
cmd_hapus() {
  banner
  info "$(m id "Menghapus shortcut desktop SIFO..." && m en "Removing SIFO desktop shortcut...")"
  rm -f "$APP_DIR/$NAMA.desktop"
  rm -rf "$ICON_DIR/scalable/apps/$NAMA.svg"
  local u
  for u in 16 32 48 64 128 256; do
    rm -f "$ICON_DIR/${u}x${u}/apps/$NAMA.png"
  done
  refresh_cache
  ok "$(m id "Shortcut & ikon dihapus. Layanan & data TIDAK disentuh." && m en "Shortcut & icons removed. Services & data are NOT touched.")"
}

cmd_status() {
  banner
  if [ -f "$APP_DIR/$NAMA.desktop" ]; then
    ok "$(m id "shortcut terpasang: $APP_DIR/$NAMA.desktop" && m en "shortcut installed: $APP_DIR/$NAMA.desktop")"
  else
    gal "$(m id "shortcut belum terpasang" && m en "shortcut not installed")"
  fi
  [ -f "$ICON_DIR/scalable/apps/$NAMA.svg" ] && ok "$(m id "ikon SVG ada" && m en "SVG icon present")" || gal "$(m id "ikon SVG tidak ada" && m en "SVG icon missing")"
}

case "${1:-install}" in
  install)  cmd_pasang ;;
  --remove) cmd_hapus ;;
  remove)   cmd_hapus ;;
  --status) cmd_status ;;
  status)   cmd_status ;;
  *)
    m id "Pemakaian: bash sifo-desktop.sh {install|--remove|--status}"
    m en "Usage: bash sifo-desktop.sh {install|--remove|--status}"
    exit 2
    ;;
esac
