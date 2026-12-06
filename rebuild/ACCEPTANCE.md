# SIFO Next acceptance checklist

Status definitions:
- `TESTED`: isolated automated tests passed for the stated contract.
- `IN PROGRESS`: some implementation/tests exist, but integration or target-host proof is missing.
- `NOT STARTED`: no implementation evidence yet.
- `BLOCKED`: a required dependency or decision is unavailable.

| Area | Current evidence | Status |
|---|---|---|
| Core configuration | provider URL/ID validation and environment parsing tests | TESTED |
| Provider adapters | mock HTTP tests for Ollama, OpenAI-compatible, Anthropic, Gemini, redirect rejection, secret-safe errors and finite timeout validation | TESTED |
| Provider Hub UI | encrypted server vault, admin-only create/edit/test/delete, redacted profile listing and API tests; browser role/CRUD E2E and external provider checks pending | IN PROGRESS |
| UI language and fonts | Indonesian/English selector and offline font catalogue/preferences remain to be implemented | NOT STARTED |
| Chat persistence | SQLite round-trip, owner isolation, delete, API contract tests | TESTED |
| AI Collaborator | sequential rounds, unanimous vote, moderator fallback, interrupted-session recovery tests; explicit pause/resume/stop race tests and real provider integration still needed | IN PROGRESS |
| Django/API adapter | authenticated view contract tests for chat, providers, and Knowledge Base; full browser/session integration pending | IN PROGRESS |
| Node.js + Babylon frontend | Node gateway, local Babylon 8 bundle, responsive fallback, offline CI build, authenticated gateway smoke test and syntax checks; browser E2E and GPU performance on target hardware pending | IN PROGRESS |
| Model Matrix | mock-server tests for list, pull progress, show, delete, identifier validation and VRAM probe; real local Ollama lifecycle test pending | IN PROGRESS |
| Vulkan | host loader/device probe and truthful VRAM reporting; real RADV/ANV/NVIDIA runner proof pending | IN PROGRESS |
| Knowledge Base | owner-scoped CRUD and FTS5/LIKE search tests; semantic/vector retrieval pending | IN PROGRESS |
| Skills | prompt CRUD and selected-skill chat injection tests; arbitrary code execution intentionally disabled | IN PROGRESS |
| Files | text CRUD, binary upload/download, owner isolation, traversal and symlink rejection tests; media streaming/preview pending | IN PROGRESS |
| Voice | Piper WAV and Faster-Whisper STT workflows with local-only model paths; mocked service tests pass, real audio/model/target-host tests pending | IN PROGRESS |
| System Center | read-only host diagnostics implementation; API/browser integration pending | IN PROGRESS |
| Migration | read-only inventory, SQLite backup, vault archive and checksum tests; record importer and rollback rehearsal pending | IN PROGRESS |
| Node.js gateway | authenticated static asset delivery, same-origin API proxy, health endpoint and CI login/session/CSRF logout smoke test; reverse-proxy/browser tests pending | IN PROGRESS |
| Linux installer | package-manager detection for apt/dnf/yum/zypper/pacman/apk/xbps/emerge/eopkg, isolated Python venv, systemd/OpenRC/portable service controller; clean host installs on each distro pending | IN PROGRESS |
| Data preservation | legacy DB/vault paths untouched; inventory/backup tooling added; import not enabled | IN PROGRESS |

No overall release is considered complete until all required rows have target-host and end-to-end evidence. A successful Python test suite or static frontend build is not a release sign-off.
