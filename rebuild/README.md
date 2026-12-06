# SIFO Next — isolated application

SIFO Next is installed from the `rebuild/` directory. It runs alongside the legacy application; it does not replace the old installer, `brain.db`, or `vaults/`.

## Implemented foundation

- Provider adapters: Ollama, OpenAI-compatible endpoints, Anthropic, and Gemini.
- Multi-provider routing using `provider::model`; credentials stay in protected server configuration.
- Separate SQLite chat and workbench database with owner-scoped conversations and Knowledge Base.
- AI Collaborator with 2–8 models, sequential rounds, explicit verdicts, consensus detection, moderator synthesis, pause/resume/stop, persistent transcripts, and interrupted-session recovery.
- Ollama Model Matrix endpoints for list, pull, show, delete, live download progress, and `/api/ps` VRAM reporting.
- Vulkan loader/device probe via `vulkaninfo --summary`; it does not claim Ollama selected Vulkan without evidence.
- Owner-scoped Data Vault, prompt-based Skills, read-only System Center, and optional local Piper TTS/Faster-Whisper STT.
- Authenticated Django API, Node.js gateway, and Babylon.js 8 frontend bundled for offline use.
- Read-only legacy data inventory and verified SQLite/vault backup tools.

## Linux support

The native installer detects common Linux package managers automatically:

- Debian, Ubuntu, Linux Mint and derivatives: `apt`
- Fedora, RHEL, Rocky, AlmaLinux and derivatives: `dnf` or `yum`
- openSUSE: `zypper`
- Arch Linux and derivatives: `pacman`
- Alpine Linux: `apk`
- Void Linux: `xbps-install`
- Gentoo: `emerge`
- Solus: `eopkg`

Requirements: Python 3, Node.js 18 or newer, rsync, util-linux (`runuser`), and one of the nine supported package managers. NixOS and distributions without these package managers need their runtime dependencies installed through their native declarative/package workflow before using the application service. This installer does not pretend that one shell script can safely mutate every immutable or declarative Linux system. The installer creates a private Python virtual environment and installs the Python requirements there; it does not depend on distro-specific Django/Gunicorn package names. On systemd systems it installs and enables a systemd unit. On OpenRC it registers an OpenRC service. Other init systems use the portable `sifo-next` service controller; enable it at boot using the mechanism provided by that distribution.

The installer copies only `rebuild/` to `/opt/sifo-next` and stores state under `/var/lib/sifo-next`. It does not alter the legacy application or data. Frontend and Babylon assets are local; first-time Python package installation requires access to the configured Python package index.

## Install on Linux

From the repository root:

```sh
sudo bash rebuild/install.sh
```

After installation, create an administrator:

```sh
sudo runuser -u sifo-next -- env \
  PYTHONPATH=/opt/sifo-next/backend \
  DJANGO_SETTINGS_MODULE=sifo_next_project.settings \
  SIFO_NEXT_STATE_DIR=/var/lib/sifo-next \
  /opt/sifo-next/.venv/bin/python \
  /opt/sifo-next/backend/manage.py createsuperuser
```

Open `http://127.0.0.1:8777`.

Edit provider endpoints and host names in `/etc/sifo-next/sifo-next.env`. Keep API keys only in this protected server-side file or in the encrypted Provider Hub.

### Service controls

On systemd:
```sh
sudo systemctl status sifo-next
sudo systemctl restart sifo-next
sudo journalctl -u sifo-next -f
```

On OpenRC or other init systems:
```sh
sudo sifo-next status
sudo sifo-next restart
sudo sifo-next logs
```

## Node.js + Babylon.js offline frontend

The frontend uses Babylon.js 8.0.0 as a real 3D scene engine. Babylon and UI assets are bundled locally; the running application does not load a CDN, remote fonts, or third-party scripts.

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

GitHub Actions validates backend/API contracts, Node.js gateway, Podman YAML, offline frontend build, and login/session/API/logout smoke tests.

## Rootful Podman deployment

The optional Podman deployment uses host networking so the SIFO container can reach host Ollama at `127.0.0.1:11434`.

```sh
cd rebuild
cp .env.example .env
sudo install -d -o 10001 -g 10001 -m 0750 data
sudo bash tools/refresh-vulkan-snapshot.sh data/vulkan-summary.txt
sudo chown 10001:10001 data/vulkan-summary.txt
sudo podman-compose -f podman-compose.yml up -d --build
sudo podman logs -f sifo-next
```

Open `http://127.0.0.1:8777`. Stop with `sudo podman-compose -f podman-compose.yml down`. The container runs as UID/GID 10001, drops capabilities, uses a read-only root filesystem, and does not mount GPU devices. Inference remains on host Ollama.

## Legacy data preservation

Inventory and back up old data before any migration:

```sh
PYTHONPATH=rebuild/backend python3 rebuild/tools/sifo_next_migrate.py inventory \
  --source-db ./brain.db --vault-dir ./vaults

PYTHONPATH=rebuild/backend python3 rebuild/tools/sifo_next_migrate.py backup \
  --source-db ./brain.db --vault-dir ./vaults \
  --destination-dir /secure/backup/sifo-legacy-$(date +%Y%m%d-%H%M%S)
```

No legacy data is imported automatically. Import mapping, duplicate reconciliation, ownership decisions, and rollback still require explicit acceptance testing.

## Honest feature boundaries

- Knowledge retrieval uses owner-scoped SQLite FTS5/LIKE; vector embeddings are not implemented.
- Large media streaming/preview is not implemented.
- Skills store prompt workflows only; arbitrary shell/Python execution is disabled.
- Voice engines require locally configured executables and model files; they do not download models automatically.
- System Center is read-only, not an arbitrary shell.
- Actual Ollama Vulkan runner verification on target hardware remains unfinished.
- Browser end-to-end, clean installs on every supported distribution, and live provider/Ollama tests remain required.
- The bilingual UI and offline 100-font catalogue are not yet implemented.

See `ARCHITECTURE.md`, `INTEGRATION.md`, `VULKAN.md`, and `ACCEPTANCE.md`.
