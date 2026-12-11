#!/usr/bin/env bash
set -Eeuo pipefail

DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
APP_USER="${SUDO_USER:-${USER:-$(id -un)}}"
APP_HOME="$(getent passwd "$APP_USER" | cut -d: -f6)"
APP_HOME="${APP_HOME:-$HOME}"

say() { printf '%s\n' "$*"; }
die() { printf '[ERROR] %s\n' "$*" >&2; exit 1; }

if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
  cat <<'HELP'
Penggunaan:
  sudo bash install-sifo-super-chat.sh [opsi install.sh]

Installer khusus SIFO Super Chat dengan satu model saja:
  Ollama langsung : lfm3:latest
  LiteLLM         : lfm3-agent -> ollama_chat/lfm3:latest

Opsi tambahan diteruskan ke install.sh, misalnya --lang=en atau --skip-voice.
HELP
  exit 0
fi

[[ -f "$DIR/install.sh" ]] || die "install.sh tidak ditemukan di $DIR"
[[ -s "$DIR/deploy/litellm_config_liquidai.yaml" ]] || die "Konfigurasi LiteLLM LiquidAI tidak ditemukan."
[[ -f "$DIR/brain_config.json" ]] || die "brain_config.json tidak ditemukan."
[[ -t 0 ]] || die "Jalankan installer dari terminal interaktif."

printf '\nSIFO SUPER CHAT — LIQUID AI LFM3 ONLY\n'
printf '%s\n' 'Model Ollama tunggal: lfm3:latest'
printf '%s\n' 'LiteLLM hanya mengekspos satu model: lfm3-agent'
printf '\n'
printf '  1. Ollama langsung (lfm3:latest)\n'
printf '  2. LiteLLM (lfm3-agent -> lfm3:latest)\n'
printf '  0. Batal\n'
read -r -p 'Pilih backend [1/2/0] (default 1): ' BACKEND
BACKEND="${BACKEND:-1}"

case "$BACKEND" in
  1) PROVIDER="ollama"; MODEL="lfm3:latest"; say '[OK] Backend Ollama langsung dipilih.' ;;
  2) PROVIDER="litellm"; MODEL="lfm3-agent"; say '[OK] Backend LiteLLM dipilih.' ;;
  0) say 'Instalasi dibatalkan tanpa perubahan.'; exit 0 ;;
  *) die "Pilihan tidak valid." ;;
esac

# Update only provider/model in the existing runtime config; preserve all
# other keys and write atomically as the actual project owner.
write_runtime_config() {
  python3 - "$DIR/brain_config.json" "$PROVIDER" "$MODEL" <<'PY'
import json
import os
import pathlib
import sys
import tempfile

path = pathlib.Path(sys.argv[1])
provider, model = sys.argv[2], sys.argv[3]
data = json.loads(path.read_text(encoding="utf-8"))
data["provider"] = provider
data["model"] = model
fd, temporary = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
try:
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)
except Exception:
    try:
        os.unlink(temporary)
    except FileNotFoundError:
        pass
    raise
print(f"Provider aktif: {provider}; model: {model}")
PY
}

if [[ "$(id -u)" -eq 0 && -n "${SUDO_USER:-}" && "$SUDO_USER" != "root" ]]; then
  runuser -u "$APP_USER" -- env HOME="$APP_HOME" bash -c 'cd "$1" && shift && exec python3 - "$@"' _ "$DIR" "$DIR/brain_config.json" "$PROVIDER" "$MODEL" <<'PY'
import json
import os
import pathlib
import sys
import tempfile
path = pathlib.Path(sys.argv[1])
provider, model = sys.argv[2], sys.argv[3]
data = json.loads(path.read_text(encoding="utf-8"))
data["provider"], data["model"] = provider, model
fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
try:
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
except Exception:
    try: os.unlink(tmp)
    except FileNotFoundError: pass
    raise
print(f"Provider aktif: {provider}; model: {model}")
PY
else
  write_runtime_config
fi

say ''
say 'Profil LiquidAI aktif: hanya lfm3:latest yang akan diunduh oleh Ollama.'
say 'Model lain dalam instalasi standar tidak akan diunduh atau dibuat sebagai alias.'
say 'LiteLLM akan memakai konfigurasi terpisah deploy/litellm_config_liquidai.yaml.'
say ''
export SIFO_LIQUIDAI_ONLY=1
export SIFO_LITELLM_CONFIG="$DIR/deploy/litellm_config_liquidai.yaml"
exec bash "$DIR/install.sh" "$@"
