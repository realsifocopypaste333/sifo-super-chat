# SIFO Super Chat — Audit & Fix Notes

Audit date: 2026-12-04

## Changes applied

- Added the missing `api_models` and `api_set_model` endpoints required by the model selector.
- Removed duplicate `api_chat_upload` and `api_suara_karaoke` definitions and duplicate URL registrations.
- Reworked chat upload to validate message/file presence, parse conversation history as JSON, return explicit upload/chat errors, and pass history to the chat service.
- Rebuilt the Django chat UI for responsive desktop/mobile layout, model selection, persisted light/dark theme and Indonesian/English labels.
- Replaced dynamic `innerHTML` message rendering with DOM nodes and `textContent` in both web interfaces.
- Added microphone recording with `MediaRecorder` and connected it to the existing offline STT endpoint.
- Added safe karaoke highlighting using DOM text nodes.
- Enabled Django CSRF protection for POST views; the Django UI now sends the CSRF token on its POST requests.
- Replaced the committed hard-coded Django secret and `DEBUG=True` with environment-based settings; defaults are `DEBUG=False` and localhost-only hosts.
- Changed the standalone demo's API-key storage from persistent `localStorage` to per-session `sessionStorage`.
- Hardened `CLI_MODE=restricted` to a single-command allowlist and changed execution to `subprocess.run(..., shell=False)`; blocks shell operators/expansion and arbitrary file-reading commands. Python skill execution remains available only in explicitly dangerous `CLI_MODE=open`.
- Added the Git/SQLite unified orchestrator: stable `(repo, relative_path)` note identity, migration from legacy `judul UNIQUE`, repository-scoped mind-map uniqueness, FTS5 reconciliation, vector dimension checks, and deletion/rename reconciliation.
- Replaced the partial two-table SQL dump with a full SQLite online-backup snapshot (`vaults/core-brain/brain.sqlite3`) plus a manifest and readable `MINDMAP.md`.
- Added safe, explicit maintenance commands for `check`, `status`, `sync`, `snapshot`, `restore --yes`, `rebuild-index`, and `rebuild-vector-dimension`.
- Fixed the installer to create both `sifo-super-chat.service` and `sifo-litellm.service`, run Django/SIFO initialization as the service account, pull the required embedding model, seed skills, and perform a post-install health check.
- Secured the local LiteLLM proxy with a generated `LITELLM_API_KEY` shared through a private `.env`; removed the weak/unset-master-key configuration and loaded `.env` in manual service-control mode.
- Added Git source vault synchronization for Markdown, skill JSON and uploaded files; uploaded file metadata now stores relative paths so it can be restored on another installation.
- Added compensation for failed Git commits on Markdown, skill and upload file writes/deletes; Git commit failures are surfaced instead of silently treated as success.
- Added online SQLite pre-restore backup before database restore, and rebuild support for FTS5/vector indexes.
- Added Ollama's current `/api/embed` endpoint with legacy `/api/embeddings` fallback and strict embedding-dimension validation.
- Restricted URL reading to public HTTP(S) hosts, disabled redirects, and limited response size to reduce SSRF and resource-exhaustion risks.
- Added upload size checks before reading request bodies, safe download Content-Disposition headers, and bounded UTF-8/PDF text extraction into chat context.
- Persisted generated Django secret keys in a mode-0600 `.secret_key` file; default `DEBUG=False`, localhost-only hosts, and Indonesian/Jakarta defaults remain.
- Added Django tests for model endpoints and CSRF enforcement.

## Checks performed in this environment

- Python source compilation (`compileall`): PASS.
- JavaScript syntax checks (`node --check`) for both UIs: PASS.
- URL-to-view reference consistency: PASS.
- Duplicate view definitions and duplicate URL names: none found.
- Dynamic `innerHTML` use in both UIs: none found.
- Restricted CLI regression tests added for shell operators, a safe diagnostic command, and arbitrary file reads; the Django test runner could not be executed in this lab.
- Git helper integration check: PASS (temporary repository init, commit, clean status, SQLite online backup and integrity check).
- Bash syntax checks: PASS.
- YAML parsing checks: PASS.
- Django runtime check and Django test suite: NOT RUN because Django is not installed in the provided execution environment (`ModuleNotFoundError: django`). `sqlite-vec` and `ddgs` are also absent, and package installation could not reach the package index from this lab. Install `requirements.txt` on GNU/Linux and run the commands below.

## Remaining deployment/security work

- Django login and staff/user API guards are now present, and the installer supports authenticated LAN access. This is still a shared workspace: notes, files, provider/model settings and service resources are not isolated per account. Do not treat it as a private multi-tenant service.
- `CLI_MODE=open` intentionally allows arbitrary executable commands and Python execution as the service account. Keep it disabled unless every administrator and skill definition is trusted.
- Python skill execution is blocked in `restricted` mode; enable `open` only when you fully trust all skill definitions.
- The project uses SQLite + sqlite-vec and external AI providers. End-to-end chat, vector search, Ollama, Piper, and Whisper behavior must be tested on a host with the dependencies/models installed.
- For deployments, set a long random `DJANGO_SECRET_KEY` in `.env`; if omitted, SIFO creates and persists `.secret_key` locally with restrictive permissions.
- Git vaults are local version history, not off-site disaster recovery. Back up the whole `vaults/` directory or explicitly push the vault repositories to private remotes.
- Git remote pull/push is deliberately not automatic; it requires a separate explicit operator workflow to avoid unexpected overwrites/conflicts.

## GNU/Linux verification commands

```bash
python3 -m venv venv
. venv/bin/activate
python -m pip install -r requirements.txt
python manage.py check
python manage.py test
python -m compileall -q .
python manage.py sifo_orchestrator check
python manage.py sifo_orchestrator sync
python manage.py sifo_orchestrator status
```


## Follow-up deep audit — 2026-12-05

- Fixed the mixed Mesa/vendor Vulkan test fixture: it now supplies two actual output lines instead of a single string containing literal backslash-n characters.
- Restricted `api_konfig` to GET and POST and return HTTP 503 when the selected provider is unavailable or not configured.
- Hardened skill, CLI and TTS/Karaoke API inputs against non-string values and oversized requests.
- Changed provider failures in the chat engine to propagate to the HTTP boundary, so the UI receives an error status instead of displaying a provider failure as a successful assistant answer.
- Added live debate progress polling and transcript rendering in the UI; archived debates can be opened from the history list.
- Corrected customizer restoration for reduced-motion preference and improved drawer accessibility (dialog semantics, inert state, focus return, Escape close).
- Kept model/skills read-only pages visible to regular users while disabling staff-only actions; the terminal navigation is hidden for regular users.
- Rechecked template JavaScript syntax after Django placeholder substitution: PASS.
- GitHub Actions previously reported 30 Django tests passing; the Vulkan test stage failed due to the malformed mixed-driver test fixture. A rerun is pending/in progress for the follow-up changes; do not mark CI green until the current head completes.
- Browser-level visual testing, real Ollama/provider integration, Debian Testing runtime checks and multi-user load tests remain outstanding.


## Custom AI API and provider UI — 2026-12-05

- Added a staff-only Settings panel for arbitrary OpenAI Chat Completions-compatible endpoints: display name, Base URL, exact model ID, optional API key, save-and-activate, and explicit connection probe.
- Custom endpoint supports OpenAI-compatible services such as vLLM, LM Studio, llama.cpp server, LocalAI, and hosted gateways. This does not automatically add support for non-OpenAI native protocols.
- Public endpoints require HTTPS; plain HTTP is restricted to localhost or private/loopback IP addresses. URLs with embedded credentials, query strings, fragments, invalid ports, or whitespace are rejected.
- API keys are never returned by GET configuration responses. They are persisted in `.env` using atomic replacement and file mode `0600`; keys are not encrypted at rest.
- Local custom endpoints may omit API authentication; empty Authorization headers are not sent.
- Provider selector disables built-in cloud models whose API key is not configured. Custom endpoint and local LiteLLM may be used without a key where the server is configured that way.
- Added tests for endpoint validation, key file permissions, non-disclosure, local no-key configuration, and the connection-probe request contract.
- Audited all 39 URL routes against view definitions and scanned literal UI API calls; no missing view registrations were found. Two URL matches contain query-string suffixes and correctly map to the registered base routes.
- JavaScript syntax check after substituting Django's staff placeholder: PASS.
- Full CI for the latest code is still running; browser end-to-end tests and real provider connectivity tests require a deployed SIFO instance and valid endpoint credentials.


## Documentation, UX and deployment consistency — 2026-12-05

- Rewrote `HELP.md` to describe the actual Django workspace, current navigation and current control behavior rather than prototype-only controls.
- Added `docs/UI-UX-GUIDE.md` with the current design system, navigation, keyboard behavior, accessibility baseline and explicitly unfinished UX milestones.
- Added `docs/PROVIDER-CONFIGURATION.md`, `docs/RELEASE-CHECKLIST.md` and an Nginx HTTPS example.
- Corrected README claims: the ID/EN selector translates the interface, while voice/dictation language is configured separately; chat history is persisted per authenticated user in SQLite; the current Mind Map page is a concept list rather than a spatial graph; skills page is browse/run, not a full visual editor; file page does not expose drag-and-drop or delete controls; multiple named Custom AI profiles can be saved, with one active at a time.
- Fixed custom provider `.env` serialization to write actual newline-separated entries and strengthened the regression test to reject literal backslash-n serialization.
- Added optional secure session/CSRF cookie settings for a trusted HTTPS reverse proxy. The proxy must overwrite `X-Forwarded-Proto`; documented `SIFO_HTTPS_COOKIES`, `SIFO_TRUST_PROXY_HTTPS`, CSRF origin configuration and Nginx sample.
- Changed both shipped Ollama profiles to bind `127.0.0.1:11434` and removed wildcard `OLLAMA_ORIGINS=*`. Changed the client default to explicit IPv4 loopback. Added profile regression tests.
- Corrected LAN worker documentation to match installer: one Gunicorn worker with eight request threads.
- Improved UI accessibility: navigation control semantics, current-page announcement, Escape close for mobile navigation, and keyboard focus containment in the customizer.
- Static audit on the current UI: 88 unique HTML IDs with no duplicates; 76 static JavaScript ID references with no missing targets; JavaScript syntax PASS after Django placeholder substitution; 39 URL patterns resolve to defined views; 27 literal UI API paths match registered routes.
- README relative-link check: PASS. These static checks do not replace browser end-to-end, screen-reader, Debian host, provider and security tests.


## Comprehensive repository audit — 2026-12-06

### Remediations in the audit branch

- Corrected standalone unit-test initialization and replaced obsolete installer assertions with checks for the current installer contract.
- Added regression coverage for Django secret-key persistence, explicit host allowlists, systemd override repair, and tracked SQLite runtime artifacts.
- Made Django honor `DJANGO_ALLOWED_HOSTS`; wildcard DHCP mode is still bounded by `LanHostValidationMiddleware`.
- Added a persistent `.secret_key` fallback for manual development installs, stored with mode `0600`.
- Aligned installer, shipped profiles, system tool and uninstaller on the same final-priority Ollama drop-in path.
- Bound Ollama to loopback, removed inherited wildcard origins, enabled Vulkan and iGPU selection, and left the Vulkan device filter empty so Ollama can see all available Vulkan adapters.
- Tuned the 4 GB laptop profile to 4096 context, five-minute model keep-alive and conservative systemd memory/swap limits.
- Added stop propagation from the SIFO web service to its AI runtime units.
- Removed tracked transient SQLite WAL/SHM files and added source-repository ignore rules for future runtime database and full-backup artifacts.
- Expanded frontend production-build CI to run on all branch pushes and pull requests.
- Reconciled README, Help, Security, UI/UX, provider, release and orchestrator documentation with current behavior.

### Verified source-level scope

- Repository tree and tracked runtime-artifact scan.
- All Markdown relative links (no broken relative links found).
- API route/view references and frontend DOM/API static checks.
- GitHub Actions is configured to run shell syntax, Python compilation, Django checks/tests, standalone unit tests and the production frontend build. The baseline exposed 11 failed tests and 2 errors; the corrected final-head CI run must pass before merge.
- Ollama Vulkan configuration cross-checked across the installer, shipped profiles, system tool, manual service control and regression tests.

### Release checks that still require a real target machine or maintainer decision

- Physical Ollama inference on the target Debian Testing machine with its actual Vulkan ICDs, iGPU/dGPU ordering, VRAM and models. CI cannot prove real GPU residency.
- Browser end-to-end, keyboard/screen-reader, responsive layout and audio hardware testing.
- A verified full `brain.sqlite3.7z` recovery snapshot in the user's local core-brain vault. The GitHub source tree does not ship a live database or full recovery archive; the tracked `knowledge_dump.sql` is a legacy partial export and is not a supported full restore source.
- Reproducible dependency locking is not complete: Python requirements are version ranges and the frontend package-lock is not yet committed. The ignore rule was removed so a lockfile can be added.
- The executable application source still has no explicit source-code license. `LICENSE.md` covers documentation/UI text; the maintainer must choose a source-code license before describing the entire repository as FLOSS.
- The repository-root `index.html` remains a legacy standalone demo using Tailwind CDN; it is not used by the production installer. First-time local font caching also attempts Google Fonts; runtime font assets are offline only after successfully cached.
- The LAN deployment remains a trusted shared workspace, not a tenant-isolated service. Files, knowledge and provider/model configuration are shared across authenticated users.
- No complete SBOM, pinned transitive dependency lock, automated dependency vulnerability gate or browser E2E suite is currently committed.

Do not merge this audit branch until the final-head CI matrix is green. Do not mark the release production-ready until the target-host checks, backup verification, dependency/license decisions and final commit-specific CI are complete.
