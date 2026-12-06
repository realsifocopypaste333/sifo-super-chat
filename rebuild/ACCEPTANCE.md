# SIFO Next acceptance checklist

Status legend: `NOT STARTED`, `IN PROGRESS`, `TESTED`, `BLOCKED`.

| Area | Required proof | Status |
|---|---|---|
| Core configuration | validation, missing/invalid config tests | IN PROGRESS |
| Provider adapters | mock-server tests, error redaction | IN PROGRESS |
| Chat persistence | create/read/list/delete, isolation, restart | IN PROGRESS |
| AI Collaborator | multiple models, turn failures, pause/resume/stop, restart recovery | IN PROGRESS |
| Django/API adapter | authenticated endpoint contract tests | NOT STARTED |
| Single frontend | offline build, every control wired to a tested endpoint | NOT STARTED |
| Model Matrix | list/pull/show/delete, progress and failure states | NOT STARTED |
| Vulkan | actual Ollama runner status and VRAM evidence; no guessed GPU status | NOT STARTED |
| Knowledge | indexed storage, retrieval quality and permissions | NOT STARTED |
| Skills | schema validation, safe execution policy, cancellation | NOT STARTED |
| Files | path traversal, size limits, upload/download/preview tests | NOT STARTED |
| Voice | offline TTS/STT integration tests and model lifecycle | NOT STARTED |
| Migration | read-only inventory, idempotent dry-run, backup/rollback | NOT STARTED |
| Debian/Podman installer | clean VM/container install and upgrade tests | NOT STARTED |

A green syntax check or frontend build does not mark a feature as tested. Only evidence from the relevant acceptance tests can change a status to `TESTED`.
