# SIFO Next — isolated parallel rebuild

SIFO Next is being rebuilt in this directory on `rebuild/sifo-next-foundation`. The legacy application on `master`, its installer, `brain.db`, and `vaults/` are not modified by this work.

## Implemented foundation

- Framework-neutral provider layer: Ollama, OpenAI-compatible endpoints, Anthropic, and Gemini.
- Multi-provider routing using `provider::model`; credentials stay in protected server environment configuration.
- Separate SQLite chat and workbench database with owner-scoped conversations and Knowledge Base.
- AI Collaborator with 2–8 models, sequential rounds, explicit `VERDICT: AGREE/DISAGREE`, unanimous consensus detection, moderator synthesis, pause/resume/stop, persistent transcripts, session history, and interrupted-session recovery.
- Ollama Model Matrix endpoints for list, pull, show, delete, live download progress, and `/api/ps` VRAM reporting.
- Vulkan loader/device probe via `vulkaninfo --summary`; it does not falsely claim that Ollama selected Vulkan.
- Owner-scoped text Data Vault (2 MB) and binary uploads/downloads (20 MB), prompt-based Skills, read-only System Center, and optional local Piper TTS/Faster-Whisper STT.
- Standalone authenticated Django API, Node.js gateway, login page, and a Babylon.js 8 frontend bundled for offline use.
- Read-only legacy data inventory and verified SQLite/vault backup tools.
- Separate Debian installer and systemd unit. No legacy service or data path is overwritten.

## Node.js + Babylon.js offline frontend

The workspace is served by a small dependency-free Node.js gateway. The visual layer uses Babylon.js 8.0.0 as a real 3D scene engine. Babylon and all UI assets are bundled into local files; the running application does not load a CDN, remote fonts, or third-party scripts.

- Node.js serves the frontend and proxies authenticated API/session requests to Django.
- Babylon.js draws the animated reactor, orbital objects, grid arena, and procedural starfield.
- The scene reduces geometry and glow on smaller/mobile devices and respects reduced-motion preferences.
- GitHub Actions builds the Vite bundle and commits the generated `frontend/dist/` assets to this branch.
- The Debian installer installs Node.js but does not run npm or download frontend packages. It consumes the already bundled files.

To rebuild frontend source during development (Node.js + npm required):

```sh
sh rebuild/frontend/build.sh
```

The generated `rebuild/frontend/dist/` directory is committed for offline installation.

## Tests

```sh
python3 -m pip install -r rebuild/requirements-next.txt
PYTHONPATH=rebuild/backend python3 -m unittest discover -s rebuild/backend/tests -v
bash -n rebuild/install.sh
bash -n rebuild/tools/enable-ollama-vulkan.sh
bash -n rebuild/tools/disable-ollama-vulkan.sh
```

GitHub Actions runs backend/API contract tests, validates the Node.js gateway and Podman YAML, builds the offline Babylon bundle, and smoke-tests login, session-gated assets, API proxy, and logout. The installer itself consumes committed assets without npm.

## Debian Testing isolated installation

From the repository root:

```sh
sudo bash rebuild/install.sh
```

The installer copies only `rebuild/` to `/opt/sifo-next`, creates the dedicated `sifo-next` service account, installs Debian Node.js/Django/Gunicorn packages, and stores new state under `/var/lib/sifo-next`. Node.js serves the offline Babylon frontend on `127.0.0.1:8777` and proxies to Gunicorn on `127.0.0.1:8778`. No npm install or CDN request is needed on the target machine. Create an administrator after installation using the command printed by the installer.

Edit `/etc/sifo-next/sifo-next.env` for provider endpoints and allowed host names. API keys belong only in this protected server-side environment.

## Rootful Podman deployment

The isolated rebuild also includes a Podman Compose deployment. It uses host networking so the SIFO container can reach host Ollama at `127.0.0.1:11434`; Gunicorn binds to loopback by default.

```sh
cd rebuild
cp .env.example .env
sudo install -d -o 10001 -g 10001 -m 0750 data
sudo bash tools/refresh-vulkan-snapshot.sh data/vulkan-summary.txt
sudo chown 10001:10001 data/vulkan-summary.txt
sudo podman-compose -f podman-compose.yml up -d --build
sudo podman logs -f sifo-next
```

Open `http://127.0.0.1:8777`. Stop it with:

```sh
sudo podman-compose -f podman-compose.yml down
```

The container image contains the prebuilt offline Babylon frontend plus Debian Node.js/Django/Gunicorn packages. Node.js serves the static workspace and starts/proxies the isolated Django backend. Persistent SQLite and Data Vault files are stored only in `rebuild/data/`, which is git-ignored. The container runs as UID/GID 10001, drops Linux capabilities, uses a read-only root filesystem, and does not mount GPU devices: inference remains on the host Ollama service. Vulkan device details are read from a host-captured snapshot; refresh it after driver changes with the helper above. The snapshot confirms host loader/device visibility only, not the Ollama runner backend.

## Legacy data preservation

The old database and vault remain untouched. Before any import, inventory and make a verified backup:

```sh
PYTHONPATH=rebuild/backend python3 rebuild/tools/sifo_next_migrate.py inventory \
  --source-db ./brain.db --vault-dir ./vaults

PYTHONPATH=rebuild/backend python3 rebuild/tools/sifo_next_migrate.py backup \
  --source-db ./brain.db --vault-dir ./vaults \
  --destination-dir /secure/backup/sifo-legacy-$(date +%Y%m%d-%H%M%S)
```

No legacy data is imported automatically. Import mapping, duplicate reconciliation, user ownership decisions, and rollback still require explicit acceptance testing.

## Honest feature boundaries

- Knowledge retrieval uses owner-scoped SQLite FTS5 full-text indexing when available, with LIKE fallback; vector/semantic embeddings are not implemented.
- Data Vault supports owner-scoped text files up to 2 MB and binary uploads/downloads up to 20 MB with path and symlink checks; large media streaming/preview is not implemented.
- Skills store prompt workflows only; arbitrary shell/Python skill execution is intentionally disabled.
- Voice Studio can generate WAV audio with a configured local Piper executable/model and transcribe uploads with Faster-Whisper plus a configured local model directory. Neither engine downloads models automatically; target-machine audio tests remain required.
- System Center exposes read-only diagnostics, not an interactive arbitrary shell.
- Model Matrix's Vulkan probe and VRAM residency are separate evidence. Actual Ollama Vulkan runner verification on target hardware remains unfinished.
- The standalone frontend has a successful production build gate, but browser end-to-end and clean Debian installation tests remain pending.

See [architecture](ARCHITECTURE.md), [integration](INTEGRATION.md), [Vulkan verification](VULKAN.md), and [acceptance checklist](ACCEPTANCE.md).

For HTTPS behind the supplied Nginx reverse proxy, set `SIFO_NEXT_SECURE_COOKIES=1` in the protected environment file. Keep it `0` for direct local HTTP.
