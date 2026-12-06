# SIFO Next integration and safe rollout

## Mount API

In a dedicated test deployment of the Django project, add:

```python
from django.urls import include, path

urlpatterns = [
    # Keep existing routes unchanged during parallel development.
    path("api/next/", include("sifo_next.urls")),
]
```

Set `PYTHONPATH` to include `rebuild/backend`. Serve the Vite build from `rebuild/frontend/dist` using the Django static deployment or the existing Nginx reverse proxy. Keep API requests same-origin so Django session authentication and CSRF protection remain active.

## Isolated data paths

- `SIFO_NEXT_DB_PATH=/var/lib/sifo-next/sifo-next.sqlite3`
- `SIFO_NEXT_DATA_DIR=/var/lib/sifo-next/data` (reserved for deployment configuration; default currently uses a sibling directory next to the DB)

Never point these values at the legacy SQLite file or legacy vault directory during testing.

## Provider configuration

Use `SIFO_NEXT_PROVIDERS_JSON` in the protected systemd environment / secret store. Example with placeholder credential:

```json
[
  {"id":"ollama","base_url":"http://127.0.0.1:11434"},
  {"id":"custom_gateway","base_url":"https://gateway.example/v1","api_key":"INJECT_SECRET_AT_RUNTIME"}
]
```

The browser receives provider IDs and model catalogs, never API keys. Use one provider entry per endpoint; duplicate IDs are rejected.

## Feature state and limitations

- Chat persists messages and can add relevant owner-scoped Knowledge Base snippets to the model context.
- Collaborator runs sequentially across selected models. Pause/stop are cooperative between provider calls; there is no forced cancellation of an in-flight request.
- Model Matrix uses Ollama's HTTP API. VRAM percentages are derived from `size_vram/size` in `/api/ps`; this is not by itself proof that Vulkan was selected. A separate runner/driver verification gate is still required.
- Knowledge Base is owner-scoped and searchable with SQLite LIKE matching (not a semantic vector index yet).
- Data Vault stores text files only, max 2 MB, with path traversal and symlink checks.
- Agent Skills store prompt definitions only; arbitrary shell/python execution is intentionally not enabled.
- Voice Studio reports local Piper/Whisper executable/model configuration. End-to-end audio generation and transcription are not implemented yet.
- System Center exposes read-only host diagnostics. It does not execute arbitrary terminal commands.
- Provider secrets are environment-only; no in-browser secret editor is exposed.

## Data migration policy

Migration remains read-only until all new application acceptance gates pass. Build a source inventory, backup, dry-run importer, checksum report, and rollback procedure before importing. Never delete or rewrite legacy records as part of a test deployment.
