#!/usr/bin/env bash
# Explicitly prepare the optional LLMLingua-2 CPU model cache.
set -Eeuo pipefail
ROOT="$(cd "$(dirname "\${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="$ROOT/venv/bin/python"
[[ -x "$PYTHON" ]] || { echo "Virtualenv SIFO tidak ditemukan: $PYTHON" >&2; exit 2; }
echo "This downloads PyTorch/LLMLingua dependencies and the multilingual model."
echo "It can consume several GB of disk space and substantial RAM at runtime."
read -r -p "Continue with optional LLMLingua-2 preparation? [y/N] " answer
[[ "$answer" == y || "$answer" == Y || "$answer" == yes || "$answer" == YES ]] || exit 0
"$PYTHON" -m pip install -r "$ROOT/requirements-prompt-compression.txt"
"$PYTHON" -c 'from huggingface_hub import snapshot_download; snapshot_download(repo_id="microsoft/llmlingua-2-bert-base-multilingual-cased-meetingbank")'
echo
echo "Model cache prepared. Enable it for SIFO with:"
echo "  sudo systemctl edit sifo-super-chat"
echo "Add under [Service]:"
echo "  Environment=SIFO_PROMPT_COMPRESSION=llmlingua2"
echo "Then run: sudo systemctl daemon-reload && sudo systemctl restart sifo-super-chat"
