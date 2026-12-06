# SIFO Next integration and safe rollout

## Standalone runtime

SIFO Next now includes its own isolated Django project under `backend/sifo_next_project`. On Debian Testing, use:

```sh
sudo bash rebuild/install.sh
```

The installer mounts the API at `/api/next/`, serves the static frontend at `/`, creates a separate login/authentication database, and binds Gunicorn to `127.0.0.1:8777`. Create the first administrator with the command printed by the installer.

For a manual integration into another Django host, include:

```python
from django.urls import include, path

urlpatterns = [
    path("api/next/", include("sifo_next.urls")),
]
```

Set `PYTHONPATH` to include `rebuild/backend`. The frontend is built without npm or Node:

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

## Data migration policy

Legacy inventory and backup are read-only/non-destructive. Run the inventory and create a verified backup before any import. There is no automatic importer and no old record is deleted or rewritten. Record ownership mapping, idempotent import, checksums, and rollback rehearsal must be approved and tested before enabling migration.
