# Django integration (parallel-only)

The new adapter is not mounted into the legacy application yet. To enable it in a disposable test deployment after installing the rebuild dependencies, add this include to the new Django project's URL configuration:

```python
from django.urls import include, path

urlpatterns = [
    # ...
    path("api/next/", include("sifo_next.urls")),
]
```

Ensure `rebuild/backend` is on `PYTHONPATH`. Configure at least one provider using environment variables:

### Single provider

For Ollama:
- `SIFO_NEXT_PROVIDER=ollama`
- `SIFO_NEXT_OLLAMA_URL=http://127.0.0.1:11434`

For OpenAI-compatible:
- `SIFO_NEXT_PROVIDER=openai`
- `SIFO_NEXT_OPENAI_BASE_URL=https://api.openai.com/v1`
- `SIFO_NEXT_OPENAI_API_KEY` (keep in the protected service environment; never commit it)

### Multiple providers / collaborator

Set `SIFO_NEXT_PROVIDERS_JSON` to a JSON array of provider objects with `id`, `base_url`, optional `api_key`, and optional `timeout`. The value belongs in the protected runtime environment, not a tracked file. Example with dummy credentials:

```json
[
  {"id":"ollama","base_url":"http://127.0.0.1:11434"},
  {"id":"custom_gateway","base_url":"https://gateway.example/v1","api_key":"INJECT_FROM_SECRET_STORE"}
]
```

Set `SIFO_NEXT_DB_PATH` to a new writable database path. If omitted, Django uses `BASE_DIR/var/sifo-next.sqlite3`. This path is deliberately separate from the legacy SIFO database.

The endpoints require a logged-in Django user and Django CSRF protection. This adapter does not yet implement the full Model Matrix, Vulkan verification, streaming chat, file/voice/skills/knowledge modules, or migration tooling. Those remain explicit acceptance gates.
