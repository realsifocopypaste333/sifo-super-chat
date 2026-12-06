# SIFO Next integration and safe rollout

## Standalone runtime

SIFO Next includes an isolated Django project under `backend/sifo_next_project`, a Node.js gateway, and a locally bundled Babylon.js 8.0.0 frontend. On Debian Testing, use:

```sh
sudo bash rebuild/install.sh
```

The installer creates a separate login/authentication database. Node.js serves the frontend at `127.0.0.1:8777`, checks the Django session before serving private assets, and proxies API/login requests to Gunicorn at `127.0.0.1:8778`. Create the first administrator with the command printed by the installer.

For a manual integration into another Django host, include:

```python
from django.urls import include, path

urlpatterns = [
    path("api/next/", include("sifo_next.urls")),
]
```

Set `PYTHONPATH` to include `rebuild/backend`. The prebuilt frontend is bundled offline in Git. Rebuilding source during development requires Node.js/npm and runs:

```sh
sh rebuild/frontend/build.sh
```

Keep API requests same-origin so Django session authentication and CSRF protection remain active.

## Isolated data paths

- `SIFO_NEXT_STATE_DIR=/var/lib/sifo-next`
- `SIFO_NEXT_DB_PATH=/var/lib/sifo-next/sifo-next.sqlite3`
- `SIFO_NEXT_DATA_DIR=/var/lib/sifo-next/data`

Never point these values at the legacy SQLite file or legacy vault directory during testing. The Django authentication database is separately stored as `django-auth.sqlite3` under the state directory.

## Provider configuration

Use `SIFO_NEXT_PROVIDERS_JSON` in the protected systemd environment / secret store. Example with placeholder credentials:

```json
[
  {"id":"ollama","base_url":"http://127.0.0.1:11434"},
  {"id":"custom_gateway","base_url":"https://gateway.example/v1","api_key":"INJECT_SECRET_AT_RUNTIME"},
  {"id":"anthropic","base_url":"https://api.anthropic.com/v1","api_key":"INJECT_SECRET_AT_RUNTIME"},
  {"id":"gemini","base_url":"https://generativelanguage.googleapis.com/v1beta","api_key":"INJECT_SECRET_AT_RUNTIME"}
]
```

The browser receives provider IDs and model catalogs, never API keys. Provider IDs can be any unique identifier (for example `lmstudio`, `vllm`, `llamacpp`, `litellm`, or `custom_gateway`). The `protocol` field defaults to `auto` (OpenAI-compatible for unrecognized IDs); set it to `ollama`, `openai`, `anthropic`, or `gemini` when needed. Duplicate IDs and malformed base URLs are rejected.

## Feature state and limitations

- Chat persists messages and can add relevant owner-scoped Knowledge Base snippets to the model context.
- Collaborator runs sequentially across selected models, asks for explicit agree/disagree verdicts, detects unanimous agreement only when all selected models explicitly agree in the same round, and requests moderator synthesis. Pause/stop are cooperative between provider calls; interrupted sessions are persisted and can be resumed.
- Model Matrix uses Ollama's HTTP API for list, pull, show, delete, and progress. VRAM percentages derive from `size_vram/size` in `/api/ps`; this is not proof that Vulkan was selected.
- Knowledge Base is owner-scoped and searchable with SQLite FTS5 when available (LIKE fallback otherwise); vector/semantic embeddings are not yet implemented.
- Data Vault stores text files up to 2 MB and binary uploads/downloads up to 20 MB, owner-scoped with path traversal and symlink checks. Large media preview/streaming is not implemented.
- Agent Skills store prompt definitions only; arbitrary shell/Python execution is intentionally disabled.
- Voice Studio synthesizes WAV with a configured local Piper binary and transcribes audio with Faster-Whisper when a local model directory is configured. TTS/STT uploads are bounded; models are never downloaded automatically. Real model/audio integration tests on target hardware remain required.
- System Center exposes read-only host diagnostics. It does not execute arbitrary terminal commands.
- Provider secrets are environment-only; no in-browser secret editor is exposed.

## Offline voice configuration

Voice engines are optional and are not downloaded by SIFO Next.

- `SIFO_PIPER_EXECUTABLE`: optional absolute path to the Piper executable (or ensure `piper` is on PATH).
- `SIFO_PIPER_MODEL`: absolute path to a local Piper `.onnx` model; its adjacent configuration JSON must also be available to Piper.
- `SIFO_WHISPER_MODEL`: absolute path to a local Faster-Whisper model directory.
- `SIFO_WHISPER_DEVICE`: defaults to `cpu`; use another supported Faster-Whisper device only when its runtime is installed.
- `SIFO_WHISPER_COMPUTE_TYPE`: defaults to `int8` on CPU and `float16` otherwise.

The Faster-Whisper Python package must be installed in the application environment separately. The provided Debian installer installs the core web runtime only. In Podman, the package and model directory must be included in a separately built image or mounted read-only; the default image intentionally does not download large speech dependencies or model weights.

## Data migration policy

Legacy inventory and backup are read-only/non-destructive. Run the inventory and create a verified backup before any import. There is no automatic importer and no old record is deleted or rewritten. Record ownership mapping, idempotent import, checksums, and rollback rehearsal must be approved and tested before enabling migration.

For HTTPS behind the supplied Nginx reverse proxy, set `SIFO_NEXT_SECURE_COOKIES=1` in the protected environment file. Keep it `0` for direct local HTTP.
