# SIFO Next — Rebuild from Zero

This directory is the isolated, parallel rebuild of SIFO Super Chat. The existing application, installer, database, vaults, and `master` branch are intentionally untouched.

## Principles

- Build and test each subsystem before wiring it into the new application.
- Keep legacy data read-only until an explicit, tested migration is ready.
- Never copy API keys or private runtime files into Git.
- Use one active frontend and one documented API contract in the finished application.
- Local UI assets must be bundled; the application must not require a CDN to render.
- Local Ollama inference must expose truthful Vulkan/VRAM status. A requested GPU offload is not proof of GPU execution.
- Remote providers must not be misreported as local CPU/GPU inference.

## Current phase

Phase 0 establishes an independent backend core with:
- environment-based provider configuration,
- Ollama and OpenAI-compatible HTTP adapters,
- SQLite chat persistence,
- a persisted multi-model collaborator worker with pause/resume/stop,
- unit tests and a dedicated CI workflow.

This is not yet the finished SIFO application. Frontend, Django/API integration, model matrix, voice, skills, files, migration, and installer integration remain planned work.

## Run the isolated backend tests

From the repository root:

```bash
PYTHONPATH=rebuild/backend python -m unittest discover -s rebuild/backend/tests -v
```

No existing SIFO database or service needs to be stopped to run these tests.
