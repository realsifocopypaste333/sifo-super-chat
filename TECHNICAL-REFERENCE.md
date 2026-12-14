# 🦉 SIFO Super Chat — Technical Reference / Referensi Teknis

> **EN:** This document preserves the detailed setup, configuration, architecture, operations, and feature notes from the previous long README. For a friendly introduction, start with [README.md](README.md). For focused instructions, use the topic-specific guides linked there. SIFO is actively developed; check the release checklist before production deployment.
>
> **ID:** Dokumen ini menyimpan panduan rinci instalasi, konfigurasi, arsitektur, operasional, dan catatan fitur dari README versi panjang sebelumnya. Untuk pengenalan sederhana, mulai dari [README.md](README.md). Untuk petunjuk yang lebih terarah, gunakan dokumentasi per topik yang ditautkan di sana. SIFO masih aktif dikembangkan; periksa checklist rilis sebelum digunakan di lingkungan produksi.

---

> **Panduan pengguna:** lihat [HELP.md](HELP.md), [Web Research & Media Search](docs/WEB-RESEARCH-AND-MEDIA.md), [UI/UX guide](docs/UI-UX-GUIDE.md), [Provider configuration](docs/PROVIDER-CONFIGURATION.md) dan [Release checklist](docs/RELEASE-CHECKLIST.md). **LAN multi-user:** Installer kini mendukung Gunicorn, login per akun, pengelolaan akun melalui Django Admin, dan pembatasan operasi administrator. Baca [LAN-MULTIUSER.md](LAN-MULTIUSER.md) dan [SECURITY.md](SECURITY.md) sebelum membuka akses jaringan. Data pengetahuan dan berkas saat ini masih berupa ruang kerja bersama, belum terisolasi per pengguna.

## SIFO Neural Frontend (Node.js + React + Three.js)

SIFO includes a Node.js-powered cyberpunk workspace. React drives the interface, Three.js renders the optional real-time 3D environment, and Express serves the built frontend while reverse-proxying authenticated Django routes. Django remains the source of truth for login, API endpoints, AI providers, SQLite, debate history, files, voice and learning data.

The interface includes draggable/reorderable navigation, module visibility controls, theme presets, custom neon colors, glass/scanline intensity, 3D particle density, perspective grid, motion preferences, compact layout, sidebar width and typography controls. Preferences are stored locally in the browser. The complete existing feature workspace is retained at `/legacy/` and embedded in the new shell, so existing API workflows are not discarded during the frontend transition.

## Collaborative Code Studio

Open **Code Studio** from the SIFO navigation for a VSCodium-inspired local source workspace with Explorer, multi-file tabs, lightweight offline syntax coloring, LSP diagnostics, Git status, and a sequential 2–8 model AI coding team. It reuses the existing AI Collaborator, OpenCode Skills, LSP bridge, and all three Git/SQLite orchestration stores. It includes hierarchical Explorer, source search, multi-file tabs, find/replace, line navigation, safe file creation, Git diff, LSP diagnostics, and a fixed-command project task runner whose results are recorded in Working SQLite. File saves are explicit and SHA-256 conflict-checked; AI agents propose changes rather than silently editing files. It also supports validated, explicit single-file AI patch application with pre/post Working SQLite snapshots and rollback on snapshot failure. It is a lightweight browser IDE, not a full Monaco/VSCodium distribution or unrestricted shell. See [Code Studio documentation](docs/CODE-STUDIO.md) for its safety model and current scope.

For a manual frontend build:

```bash
cd frontend
npm install
npm run build
```

The normal `install.sh` flow targets Debian/Ubuntu with APT, installs Node.js/npm, builds the React/Three.js frontend, and launches the Node server on port 7779. The build attempts to cache the 100-font catalog from Google Fonts; a first-time build without internet uses system-font fallbacks unless the WOFF2 assets are already cached. Node starts the Django/Gunicorn backend privately on 127.0.0.1:7780; users continue to access SIFO at the same URL and port. Restart using `sudo systemctl restart sifo-super-chat`.

## Local AI Service Control Center

Setelah menjalankan installer, buka dashboard layanan dengan:

```bash
sifo-control-center
```

Jika menjalankan langsung dari clone repository:

```bash
bash sifo-control-center.sh
```

Dashboard memakai konfigurasi Ollama Vulkan yang sama dengan installer dan menyalakan unit yang benar-benar terpasang. Profil **Legacy SIFO Core (Ollama + LiteLLM)** menjalankan jalur runtime lokal dan tidak memulai companion WebUI secara otomatis. Profil **SIFO Super Chat Standalone** mengelola hanya SIFO dan Git/SQLite Orchestrator internal. Di profil lengkap, Hermes Webapp asli (`127.0.0.1:8000`), WebUI modifan (`8787`), dan LAN Bridge (`8888`) ditampilkan terpisah; Bridge hanya dinyalakan jika health endpoint WebUI modifan sehat. Gunakan `bash sifo-control-center.sh stop-all` atau `sifo-ctl.sh stop-all` untuk Stop All. Untuk mematikan lalu menyalakan kembali stack inti dalam satu operasi, gunakan `bash sifo-ctl.sh restart-all`.

## SIFO Ecosystem Manager (Ollama, LiteLLM, Hermes, OpenCode)

Manager layanan pendamping mengikuti profil installer yang dipilih. Profil **Install ulang semua**, **manual**, dan **skip existing** memproses komponen pendamping sesuai pilihan dan kebijakan masing-masing. Profil **Legacy SIFO Core (Ollama + LiteLLM)** mempertahankan jalur runtime lokal lama dan menjalankan cleanup terbatas atas integrasi pendamping yang dikenali. Profil **SIFO Super Chat Standalone** memakai installer terpisah dan tidak mengelola aplikasi atau layanan pendamping yang sudah ada. Profil **batal** keluar sebelum perubahan host. Perintah `auto` juga dapat dipakai langsung untuk mendeteksi dan memilih komponen.

```bash
# Otomatis dipanggil pada akhir install.sh:
sudo bash install.sh

# Perintah manual jika diperlukan:
bash sifo-ecosystem.sh status
bash sifo-ecosystem.sh start
bash sifo-ecosystem.sh auto
bash sifo-ecosystem.sh install-menu

# Pasang komponen satu per satu:
bash sifo-ecosystem.sh install agent
bash sifo-ecosystem.sh install webui
bash sifo-ecosystem.sh install gateway
bash sifo-ecosystem.sh install opencode
bash sifo-ecosystem.sh install litellm
```

Menu `install-menu` menanyakan setiap komponen secara terpisah (`y/N`). Menjawab `y` hanya memasang komponen itu; menjawab `N` melewati komponen tersebut. Tidak perlu memasang WebUI untuk memperoleh Hermes Agent CLI.

Komponen yang dikenali:
- **Ollama**: memakai `ollama.service` atau daemon yang sudah berjalan. Perintah `sifo-ecosystem auto` memakai Ollama yang sudah ada tanpa reinstall. Jika runtime belum ada, installer menawarkan pemasangan runtime Vulkan. Drop-in SIFO mengaktifkan Vulkan serta iGPU, menghapus override library CPU/vendor yang diwariskan, dan membiarkan semua adapter Vulkan terlihat; model dan data pengguna dipertahankan.
- **LiteLLM**: memakai `litellm.service` user atau `sifo-litellm.service` system yang sudah ada. Jika keduanya tidak ada, `install litellm` dapat memasang paket ke `venv` SIFO dan membuat user unit dengan `deploy/litellm_config.yaml` yang sudah ada (tanpa menimpa config).
- **Hermes Agent CLI**: komponen mandiri dari installer resmi Nous Research: `https://hermes-agent.nousresearch.com/install.sh`. Perintah `install agent` memasang CLI saja; jika sudah terpasang, tidak diinstal ulang.
- **Hermes Agent Gateway**: komponen terpisah dari CLI. Memakai `hermes-gateway.service` user/system jika tersedia; `install gateway` memasang service resmi melalui `hermes gateway install` setelah CLI tersedia.
- **Hermes WebUI**: komponen terpisah dari CLI dan Gateway, upstream [nesquena/hermes-webui](https://github.com/nesquena/hermes-webui), memakai `ctl.sh` upstream dan state Hermes pengguna. WebUI memiliki manajemen sesi/chat termasuk hapus sesi.
- **Hermes LAN Bridge**: memakai `hermes-lan-bridge.service` system jika sudah tersedia.
- **OpenCode Web**: memakai CLI OpenCode yang sudah terpasang dan bind ke `0.0.0.0:49374` agar dapat diakses dari LAN. SIFO menyimpan output server di `~/.local/state/sifo/opencode-web.log` dengan permission `0600`; verifikasi mekanisme autentikasi yang digunakan versi CLI terpasang dari log tersebut sebelum membuka akses jaringan. Batasi dengan firewall/VPN dan jangan ekspos ke internet atau Wi-Fi tidak tepercaya. Port yang sedang dipakai proses lain tidak akan diganggu.
- **Hermes Webapp asli**: Webapp bawaan Hermes terpisah dari WebUI modifan dan menggunakan loopback `127.0.0.1:8000`. Jalankan `sifo-ecosystem native-webui-open` untuk handoff sesi browser satu kali, atau `sifo-ecosystem native-webui-diagnose` untuk diagnosis. Token sesi yang sudah ada dipertahankan.

LAN Bridge yang tidak memiliki unit lokal tidak dibuat otomatis karena akan mengekspos Hermes WebUI ke jaringan dan membutuhkan konfigurasi keamanan jaringan. Manager menampilkan kondisi tersebut dan tidak membuat bridge terbuka tanpa autentikasi. Mode `auto` mendeteksi komponen existing, lalu menawarkan Hermes Agent CLI, WebUI, Gateway, OpenCode, dan LiteLLM satu per satu. Setiap pilihan dapat diterima atau dilewati tanpa menghentikan pilihan komponen berikutnya. `start` hanya menyalakan unit yang ditemukan; tidak membuat unit palsu. `stop` menghentikan unit pendamping yang dikenal dan PID OpenCode yang dicatat manager, tetapi sengaja membiarkan Ollama berjalan serta tidak memakai `pkill`. Akses LAN ke Hermes WebUI sebaiknya melalui bridge/VPN dan autentikasi; jangan mengekspos UI tanpa perlindungan.

Setelah memperbarui clone lokal dari branch master:
```bash
git pull --ff-only origin master
bash sifo-ecosystem.sh status
```

## Git + SQLite Unified Orchestrator (perbaikan)

Dokumentasi operasional lengkap ada di [`ORCHESTRATOR.md`](ORCHESTRATOR.md). Setelah instalasi dan Ollama embedding siap, jalankan:

```bash
python manage.py sifo_orchestrator check
python manage.py sifo_orchestrator sync
python manage.py sifo_orchestrator status
```

Snapshot database lengkap disimpan sebagai `vaults/core-brain/brain.sqlite3.7z` di Git lokal (arsip berisi SQLite utuh, dikompresi LZMA2 level 5 dan diuji otomatis). Manifest mencatat SHA-256 arsip serta database hasil ekstraksi. Sebelum web worker dimulai, systemd menjalankan recovery otomatis untuk memulihkan database yang hilang/rusak dari snapshot 7-Zip terverifikasi; perintah `check` juga dapat melakukan pemeriksaan dan recovery saat layanan berhenti. Untuk membangun ulang indeks FTS5/vector setelah sinkronisasi:

```bash
python manage.py sifo_orchestrator rebuild-index
```

Jika mengganti model embedding ke dimensi berbeda, hentikan web workers, atur `EMBEDDING_DIM`, lalu jalankan `python manage.py sifo_orchestrator rebuild-vector-dimension`.

Pemulihan database menimpa database aktif dan karena itu membutuhkan konfirmasi eksplisit:

```bash
sudo systemctl stop sifo-super-chat
python manage.py sifo_orchestrator restore --yes
sudo systemctl start sifo-super-chat
```

Catatan: hentikan web worker sebelum restore/check otomatis agar tidak ada request yang menulis ke database selama pemulihan. Git lokal bukan backup off-site. Backup seluruh direktori `vaults/` atau push repository vault ke remote privat secara terpisah. Instalasi manual harus mengisi `LITELLM_API_KEY` di `.env`; installer otomatis membuat key privat dan mengonfigurasi `sifo-litellm.service`.


**Self-Improving Local-First Super Chat** — a local AI platform: multi-agent AI Collaborator, Piper TTS with configurable voice profiles, faster-whisper STT, agent skills with Git+SQLite orchestration, a GNU/Linux terminal, file management, a growing knowledge map, and a responsive dark/light web UI.

> 📄 Documentation license: **CC BY-SA 4.0** (see [LICENSE.md](LICENSE.md)). Third-party components keep their own licenses ([THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)).

---

# 📖 TABLE OF CONTENTS / DAFTAR ISI
1. [What is SIFO Super Chat? / Apa itu SIFO Super Chat?](#1-what-is-sifo-super-chat--apa-itu-sifo-super-chat)
2. [Features / Fitur](#2-features--fitur)
3. [Architecture / Arsitektur](#3-architecture--arsitektur)
4. [Requirements / Kebutuhan](#4-requirements--kebutuhan)
5. [Quick install (automatic) / Instalasi cepat (otomatis)](#5-quick-install-automatic--instalasi-cepat-otomatis)
6. [Manual install (GNU/Linux) / Instalasi manual](#6-manual-install-gnulinux--instalasi-manual)
7. [Configuration / Konfigurasi](#7-configuration--konfigurasi)
8. [Usage guide / Panduan penggunaan](#8-usage-guide--panduan-penggunaan)
9. [Voice: STT, TTS, Karaoke / Suara](#9-voice-stt-tts-karaoke--suara)
10. [AI Collaborator / Kolaborator AI](#10-ai-collaborator--kolaborator-ai)
11. [Skills & orchestration / Skill & orkestrasi](#11-skills--orchestration--skill--orkestrasi)
12. [CLI terminal / Terminal](#12-cli-terminal--terminal)
13. [Files / Berkas](#13-files--berkas)
14. [Ollama & LiteLLM services / Layanan](#14-ollama--litellm-services--layanan)
15. [Troubleshooting / Pemecahan masalah](#15-troubleshooting--pemecahan-masalah)
16. [Security & privacy / Keamanan & privasi](#16-security--privacy--keamanan--privasi)
17. [License / Lisensi](#17-license--lisensi)
18. [Auto-detect, profiles, backup & restore / Deteksi otomatis, profil, backup & restore](#18-auto-detect-profiles-backup--restore--deteksi-otomatis-profil-backup--restore)
19. [Service lifecycle, desktop shortcuts & uninstaller / Siklus layanan, shortcut desktop & uninstaller](#19-service-lifecycle-desktop-shortcuts--uninstaller--siklus-layanan-shortcut-desktop--uninstaller)
20. [LAN multi-user deployment / Akses LAN multi-pengguna](LAN-MULTIUSER.md)
21. [UI/UX guide / Panduan UI/UX](docs/UI-UX-GUIDE.md)
22. [Release verification checklist / Checklist verifikasi rilis](docs/RELEASE-CHECKLIST.md)
23. [Contoh Nginx HTTPS](docs/nginx-https-example.conf)
24. [Provider configuration / Konfigurasi provider](docs/PROVIDER-CONFIGURATION.md)
25. [Voice Studio / Pengelolaan suara](docs/VOICE-STUDIO.md)

---

# PART A — ENGLISH

## 1. What is SIFO Super Chat? / Apa itu SIFO Super Chat?

SIFO Super Chat is a **local-first AI platform** that runs on your own GNU/Linux machine. It combines:

- an **Ollama**-powered chat assistant with long-term memory (SQLite + sqlite-vec) and web search,
- **multi-AI debates** where several models argue a topic and the conclusions are saved as new knowledge,
- **offline-capable voice** (when local models are installed): Piper TTS with multiple configurable voice profiles and faster-whisper STT; additional Piper language codes can be registered,
- an **agent-style skill engine** stored in Git and SQLite with pipeline orchestration,
- a **GNU/Linux terminal** inside the web UI,
- versioned **file management**, and a **self-evolving mind map** of everything it learns.

Knowledge updates are committed to **Git repositories** (`vaults/`) and indexed in **SQLite**. Chat history is persisted in SQLite per authenticated user; deleting a conversation removes only its chat session and messages, not Knowledge Base records, embeddings, mind maps, files or Git vault data.

## 2. Features / Fitur

| Area | Capabilities |
|------|--------------|
| 💬 Chat | Multi-provider (Ollama, LiteLLM proxy, OpenAI, Anthropic, Gemini, Groq, DeepSeek, OpenRouter, Mistral, Together, multiple named Custom AI profiles (one active at a time)), in-page multi-turn context, automatic web search tool, self-learning to SQLite+Git |
| 🤝 Debat AI | 2–N models debate in rounds, live progress, transcript → Git, synthesis → memory + Mind Map |
| 🎧 Voice | Offline-capable STT/TTS when local model assets are installed; karaoke speech highlighting |
| 🧩 Skills | 4 skill types (shell/python/prompt/pipeline), Git-versioned JSON files, run history in SQLite, example skills |
| ⌨️ Terminal | Real GNU/Linux commands from the browser, restricted single-command allowlist |
| 📁 Files | File picker upload, text preview and download, up to 200 MB default, auto Git commit |
| 🗺️ Mind Map | Knowledge concepts and relation data; current page renders a concept list and relation count (spatial graph UI is pending) |
| 🎨 UI | Responsive sidebar workspace, **dark/light theme**, accent colors, compact/comfortable density, sidebar layout and reduced-motion preferences; UI copy is primarily Indonesian |
| ⚙️ Ops | Interactive APT-based installer for Debian/Ubuntu, systemd services, and strict Vulkan/iGPU configuration |

## Legacy standalone prototype

The repository-root `index.html` is an older standalone demonstration, not the production UI served by `install.sh`. It loads Tailwind from a CDN and calls external provider APIs directly, so it is not suitable for offline deployment. The production application uses the React/Vite build under `frontend/` and the authenticated Django API.

## 3. Architecture / Arsitektur

```
Browser (Node.js + React + Three.js cyberpunk workspace)
   │  http://127.0.0.1:7779
   ▼
Node.js Express (frontend + same-origin reverse proxy)
   │  http://127.0.0.1:7780 (private)
   ▼
Django "SIFO Super Chat" (brain_app)
 ├── services.py   → chat loop, tools, self-learning, sqlite-vec, FTS5, git dumps
 ├── providers.py  → unified LLM router (Ollama / LiteLLM / OpenAI / Anthropic / Gemini / …)
 ├── debat.py      → multi-AI debate orchestrator (threads + transcripts)
 ├── skills.py     → skill engine + pipeline orchestration + CLI guard
 ├── media.py      → Piper TTS (+karaoke timeline), faster-whisper STT, file manager
 └── views.py/urls.py → REST API (/api/…)
        │
        ├── brain.db (SQLite: catatan, memori vektor, FTS5, mind_map, skills, skill_runs, berkas, debat)
        ├── vaults/core-brain   (git: knowledge_dump.sql + MINDMAP.md)
        ├── vaults/debat        (git: debate transcripts)
        ├── vaults/skills       (git: skill definitions)
        ├── vaults/berkas       (git: uploaded files)
        ├── vaults/<other repos> (git: your notes, synced by "Sync Multi-Git")
        └── models/             (Piper voices + faster-whisper, offline)
                    │
     ┌──────────────┴───────────────┐
     ▼                              ▼
Ollama :11434                LiteLLM :4000 (optional)
(local models, /api/tags)    (aliases + failover chain)
```

## 4. Requirements / Kebutuhan

- **GNU/Linux Debian/Ubuntu** dengan manajer paket APT (target installer saat ini)
- **Python 3.10+**, **Git**, **curl** (installer installs these)
- **Ollama** (installer installs it) — for local LLMs and the `nomic-embed-text` embedding model
- RAM: ≥ 4 GB works with the recommended 1–2 GB models; disk: ~3 GB for voice models + DB, plus your LLMs
- **Required for the strict installer**: a physical Vulkan-capable GPU/iGPU with working Mesa/Vulkan drivers; CPU-only mode is deliberately rejected by the installer and chat inference guard
- **Optional API keys** for cloud brains (OpenAI/Anthropic/Gemini/Groq/DeepSeek/OpenRouter/Mistral/Together) — the system is fully usable with Ollama only
- A modern browser (Chrome/Firefox/Edge). Mic access requires `localhost` or HTTPS — `127.0.0.1` is fine.

## 5. Quick install (automatic) / Instalasi cepat (otomatis)

```bash
git clone --branch master --single-branch https://github.com/realsifocopypaste333/sifo-super-chat.git sifo-super-chat
cd sifo-super-chat
sudo bash install.sh
```

This branch is under active development; complete the release checklist before production use. The installer targets Debian/Ubuntu with APT, checks prerequisites, optionally installs Ollama and voice assets, preserves an existing .env and virtualenv, configures the LAN allowlist, creates SIFO systemd units, runs migrations and checks the web endpoint. It does not kill unknown processes bound to port 7779. Run sudo bash install.sh --help for options.

After language selection, `install.sh` offers six main-menu choices:

1. **Install ulang semua** — installs or updates SIFO and the supported companion integrations (Hermes Agent/Gateway, native and modified Hermes WebUI, OpenCode and LAN Bridge).
2. **Legacy SIFO Core (Ollama + LiteLLM)** — retains the traditional local Ollama/LiteLLM runtime path and its limited cleanup behavior for positively identified companion integrations. This is not the SIFO-only standalone mode.
3. **Pilih Instalasi Khusus SIFO Super Chat** — opens a submenu: choose **1. Hanya SIFO Super Chat (Mandiri)** to hand off to `install-sifo-super-chat.sh`, or **2. Kembali** to return to the main menu. The submenu defaults to 2 (Back); choose 1 explicitly. The handoff happens before the main installer performs host-changing steps.
4. **Install manual satu per satu** — asks before each optional companion component is installed or updated and separately asks whether to install the LAN Bridge.
5. **Sudah ada semua (skip)** — checks companion components, keeps detected existing ones without reinstalling, and installs missing components while updating SIFO core.
6. **Batal** — exits before stopping services or changing system configuration.

The dedicated standalone installer installs SIFO and its internal Git/SQLite Orchestrator only. It does not install, start, stop, disable, remove or configure existing Ollama, LiteLLM, Hermes, OpenCode or LAN Bridge applications/services. It replaces only the SIFO-owned systemd units and leaves unrelated companion configuration and data untouched. Main-menu default is 4 (Manual); standalone submenu default is 2 (Back). You can also launch the dedicated installer directly with `sudo bash install-sifo-super-chat.sh`.

Then open: **http://127.0.0.1:7779**

Useful service commands:
```bash
systemctl status sifo-super-chat sifo-litellm
journalctl -u sifo-super-chat -f
sudo systemctl restart sifo-super-chat
```

## 6. Manual install (GNU/Linux) / Instalasi manual

```bash
# 1) System packages (adjust for your distro)
sudo apt install python3 python3-venv python3-pip git curl   # Debian/Ubuntu

# 2) Project + venv
cd sifo-super-chat
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 3) Ollama
curl -fsSL https://ollama.com/install.sh | sh
sudo systemctl enable --now ollama
ollama pull nomic-embed-text
ollama pull lfm3:latest            # or any small model you like

# 4) Offline voice models (~560 MB, one-time)
python3 - <<'PY'
from huggingface_hub import hf_hub_download, snapshot_download
import os
def piper(f, out):
    if not os.path.exists(out):
        import shutil; shutil.copy(hf_hub_download("rhasspy/piper-voices", f), out)
os.makedirs("models", exist_ok=True)
piper("id/id_ID/news_tts/medium/id_ID-news_tts-medium.onnx", "models/id_ID-news_tts-medium.onnx")
piper("id/id_ID/news_tts/medium/id_ID-news_tts-medium.onnx.json", "models/id_ID-news_tts-medium.onnx.json")
piper("en/en_US/lessac/medium/en_US-lessac-medium.onnx", "models/en_US-lessac-medium.onnx")
piper("en/en_US/lessac/medium/en_US-lessac-medium.onnx.json", "models/en_US-lessac-medium.onnx.json")
snapshot_download("Systran/faster-whisper-small", local_dir="models/faster-whisper-small")
PY

# 5) Database + example skills
python3 manage.py migrate
python3 manage.py shell -c "from brain_app.skills import buat_skill_contoh; buat_skill_contoh()"

# 6) Run (dev) — or use systemd as in section 5
python3 manage.py runserver 127.0.0.1:7779
```

Optional LiteLLM proxy (model aliases + automatic failover):
```bash
pip install "litellm[proxy]"
litellm --config deploy/litellm_config.yaml --host 127.0.0.1 --port 4000
```

## 7. Configuration / Konfigurasi

`.env` (copy from `.env.example`) — all optional:

| Variable | Meaning |
|----------|---------|
| `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `DEEPSEEK_API_KEY`, `OPENROUTER_API_KEY`, `MISTRAL_API_KEY`, `TOGETHER_API_KEY` | Server-side credentials for the built-in cloud providers; at least one is needed only when you do not use Ollama |
| `LITELLM_URL` | LiteLLM proxy base URL (default `http://127.0.0.1:4000/v1`) |
| `CLI_MODE` | `off` \| `restricted` (default; safe read-oriented command allowlist) \| `open` |
| `CLI_TIMEOUT` | Terminal command timeout seconds (default 60) |
| `MAX_UPLOAD_MB` | Upload size limit (default 200) |
| `DJANGO_SECRET_KEY` | Persistent Django secret; set a long random value for deployments |
| `DJANGO_DEBUG` | `0` by default; set `1` only for local development |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated host allowlist (default localhost) |
| `SIFO_HTTPS_COOKIES` | Set `1` behind HTTPS to mark session and CSRF cookies Secure |
| `SIFO_TRUST_PROXY_HTTPS` | Set `1` only behind a trusted proxy that overwrites `X-Forwarded-Proto` |
| `OLLAMA_URL`, `EMBED_MODEL` | Ollama address / embedding model |

### Cloud API keys and automatic profile detection

The server-side built-in provider credentials above are separate from the named Custom AI profiles managed in **Pengaturan → Custom AI API Key Manager**. For quick connection, open **Hubungkan Custom AI otomatis**, paste the provider key, and leave the provider selector on automatic detection. SIFO currently recognizes Google AI Studio Gemini keys beginning with `AQ.` (current format) or `AIza` (legacy format), and Groq keys beginning with `gsk_`. For an ambiguous or unsupported key format, choose the provider explicitly instead of guessing.

Automatic detection is followed by a provider-specific authenticated catalogue check; a matching prefix alone does not make a key valid:

- **Gemini:** SIFO lists models through Google's `GET /v1beta/models` API and checks the selected model's metadata. A saved auto-detected Gemini profile uses Google's native `generateContent` API with `x-goog-api-key`; it is not sent through the generic Custom OpenAI chat adapter. The initial catalogue/metadata check is read-only and does not send a model completion. See Google's [Models API](https://ai.google.dev/api/models) and [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing).
- **Groq:** SIFO verifies the key with `GET https://api.groq.com/openai/v1/models` using Bearer authentication, then uses Groq's OpenAI-compatible `/chat/completions` API for chat. Model discovery is read-only and does not send a billable test completion. See Groq's [API reference](https://console.groq.com/docs/api-reference) and [rate limits](https://console.groq.com/docs/rate-limits).

**Auto does not prove the billing plan.** A Gemini key cannot reveal whether its Google AI Studio project has billing enabled. Auto therefore permits only models in SIFO's Gemini Free Tier allowlist, but a project with billing enabled can still be charged. A Groq key cannot reveal the organization's plan either. Groq Auto permits only SIFO's maintained Free Plan chat-model allowlist (`openai/gpt-oss-120b`, `openai/gpt-oss-20b`, and `qwen/qwen3.8-27b`); the official Free Plan limits apply at organization level and can change. In both cases, `Free` and `Paid` selections are explicit user confirmations, not billing-tier facts discovered from the key. Check the actual project or organization billing status in the provider console before assuming usage is free.

**In-UI settings**: the model dropdown switches the globally active provider/model. The ID / EN selector in the top bar switches the React workspace interface language between Indonesian and English; it is separate from the voice/dictation language configured in Voice Studio. The top bar also contains the local-core status label, chat-history access, Preferences/Customizer access, and sign-out. The Customizer controls theme, accent palette, layout density, sidebar width, module visibility, motion/3D effects, typography, and karaoke/TTS text appearance. Preferences are saved in the current browser profile.

## 8. Usage guide / Panduan penggunaan

The current workspace has ten destinations in the sidebar:

1. **Chat AI** — send text or one file with a request; the current page keeps recent turn context in browser memory, while conversation sessions and messages are also persisted in SQLite per authenticated user. Voice dictation uses the browser microphone and the configured STT service; answer playback can use karaoke TTS.
2. **Overview** — shows knowledge counters, active provider and recent Git activity.
3. **Mind Map** — currently presents a list of returned concepts and relation counts; a spatial interactive graph is not yet implemented in this page.
4. **Debat Multi-AI** — choose at least two available models, set rounds, watch progress and open archived transcripts.
5. **Agent Skills** — list and run available skills. Skill editing/authoring is not yet exposed as a complete visual editor.
6. **Knowledge & Files** — list, upload, preview and download shared files.
7. **Terminal** — staff-only command surface, governed by CLI_MODE; keep it restricted.
8. **Ollama Model Center** — inspect, pull, choose and delete local Ollama models (privileged actions are staff-only).
9. **Voice Studio** — check voice service status and generate/play TTS audio.
10. **Pengaturan** — UI Customizer, multiple saved Custom AI API profiles (staff only; one active provider at a time) and Django Admin link.

The top bar language control switches the **interface language (ID/EN)** using the UI translation dictionary. TTS voice language and STT recognition language remain separate settings. Use the UI Customizer for dark/light theme, accent color, density, sidebar layout and reduced motion. **Advanced Layout & Visibility** lets you hide/show individual buttons, input fields, panels, cards and navigation items, with search and a show-all action. **Layout Studio** adds drag-and-drop reordering of panels, corner resizing, per-page layout persistence, named layout presets (save/apply/delete), and page reset. Layouts and presets are stored locally in the current browser, not in the user account. Enable **Edit layout** in the UI Customizer to move panels; drag a panel's lower-right corner to resize it.

The main chat also includes a collapsible full-width workspace, new-chat action, estimated prompt/output token meter, editable subtitle/caption text and audio transport controls for start, pause, stop, volume, voice speed and subtitle speed. Token figures are estimates based on text length, not exact provider billing/tokenizer usage.
## 9. Voice: STT, TTS, Karaoke / Suara

- **STT (offline-capable)** — click 🎤, speak, stop; the recording is transcribed by faster-whisper (Indonesian/English) and sent as your message. Local model assets and dependencies must be installed.
- **TTS (offline-capable)** — click **Dengarkan** on an AI answer. The text is synthesized with Piper and played; the currently spoken phrase is highlighted inside the chat response. The main chat now provides a separate transport panel with start/pause/stop, volume, voice speed, subtitle speed and editable subtitle text.
- **Voice Studio** — administrators can add, update or remove named Piper voice profiles without editing Python. Copy a Piper .onnx file and its .onnx.json companion into models/, then register its relative path in Voice Studio. Removing a profile does not delete model files. Built-in Indonesian/English profiles cannot be deleted.
- **STT** currently uses one faster-whisper model at models/faster-whisper-small; managing multiple STT model profiles is not implemented yet.
- Missing voice assets are reported in Voice Studio; they are not silently downloaded on each request.

## 9.1 Voice Studio: custom Piper profiles / Profil suara Piper kustom

Administrators can register multiple Piper ONNX voices in Voice Studio. Copy the ONNX model and its .onnx.json companion into models/, then enter its relative path, display label and language. Save the same label again to update its profile. Removing a profile does not delete the model files. Built-in ID/EN profiles are protected. STT still uses one faster-whisper model; multiple STT model selection is not available yet.

Admin API: GET /api/suara/voices/, POST /api/suara/voices/save/ and POST /api/suara/voices/delete/. Write actions require staff access and CSRF.

## 10. AI Collaborator / Kolaborator AI

**EN**: Open **AI Collaborator** directly below Neural Chat. Describe a problem, select 2–8 participants, and start a multi-agent mission. Participants can be local Ollama models, configured online providers, LiteLLM aliases, or any model in a saved Custom AI API profile. Each saved custom profile is called independently with its own endpoint and credential; the active global provider is not switched during a collaboration. The default **Automatic consensus** strategy lets agents take turns analyzing assumptions, challenging proposed solutions, checking risks and proposing concrete revisions. Every agent must finish with an explicit VOTE: AGREE, VOTE: REVISE, or VOTE: DISAGREE. Unanimous agreement among the remaining healthy agents ends the mission early. Automatic consensus is capped at eight rounds; if unanimity is not reached, the moderator labels the result as the best provisional recommendation rather than pretending consensus. **Unlimited** continues until unanimous agreement or manual stop. Fixed 1–3 round modes are also available.

**Pause** takes effect between model turns; an in-flight provider request is allowed to finish before the next agent waits. **Resume** continues the same mission. **Stop** prevents new participant turns and uses the last successful answer as a provisional conclusion without starting another model request. **Reset** clears the current workspace/form and requests stop for a running mission; it does not erase the saved transcript or history. A provider/model error eliminates that participant for the remainder of the mission while the other agents continue. If all remaining agents fail after at least one successful response, the final conclusion falls back to the latest successful answer. If no model ever responds, SIFO reports that no conclusion can be produced rather than inventing one.

Every completed round is offered to the self-learning pipeline and its transcript is persisted incrementally in SQLite. The final transcript is archived under vaults/debat/; successful learning updates SQLite/FTS/vector memory and Mind Map, then the SQLite snapshot is committed to the core-brain Git repository. A moderator attempts synthesis using the surviving successful providers; if all moderators fail, the last successful participant answer is preserved as the fallback.

**ID**: Buka **AI Kolaborator** tepat di bawah Neural Chat. Jelaskan masalah, pilih 2–8 peserta, lalu mulai misi multi-agent. Peserta dapat berupa model Ollama lokal, provider online yang sudah dikonfigurasi, alias LiteLLM, atau model apa pun di profil Custom AI API yang tersimpan. Setiap profil Custom API dipanggil secara mandiri memakai endpoint dan kredensialnya sendiri; konfigurasi provider aktif global tidak diubah saat kolaborasi berjalan. Strategi default **Konsensus otomatis** membuat para agen bergiliran menganalisis asumsi, menguji solusi, mengkritik risiko, dan mengusulkan perbaikan konkret. Setiap agen wajib mengakhiri jawaban dengan VOTE: AGREE, VOTE: REVISE, atau VOTE: DISAGREE. Persetujuan bulat dari agen yang masih sehat mengakhiri misi lebih awal. Mode konsensus otomatis dibatasi maksimal delapan putaran; jika belum bulat, moderator menandai hasil sebagai rekomendasi terbaik sementara, bukan berpura-pura semua AI setuju. Mode **Unlimited** berlanjut sampai sepakat atau dihentikan manual. Tersedia juga mode tetap 1–3 putaran.

**Jeda** berlaku di antara giliran model; permintaan provider yang sedang berlangsung dibiarkan selesai sebelum agen berikutnya menunggu. **Lanjutkan** meneruskan misi yang sama. **Stop** mencegah giliran peserta baru dan memakai jawaban terakhir yang berhasil sebagai kesimpulan sementara tanpa memulai permintaan model baru. **Reset** membersihkan form/workspace saat ini dan meminta penghentian jika misi masih berjalan; reset tidak menghapus transkrip atau riwayat yang tersimpan. Jika provider/model error, agen tersebut gugur untuk sisa misi dan agen lain melanjutkan. Jika semua agen yang tersisa gagal setelah ada jawaban valid, kesimpulan akhir memakai jawaban terakhir yang berhasil. Jika tidak ada model yang pernah menjawab, SIFO menyatakan tidak ada kesimpulan yang dapat dibuat dan tidak mengarang jawaban.

Setiap putaran lengkap ditawarkan ke pipeline pembelajaran dan transkrip langsung disimpan bertahap di SQLite. Transkrip akhir diarsipkan ke vaults/debat/; pembelajaran yang berhasil memperbarui SQLite/FTS/vector memory dan Mind Map, lalu snapshot SQLite di-commit ke Git core-brain. Moderator mencoba menyusun sintesis menggunakan provider yang masih berhasil; jika semua moderator gagal, jawaban terakhir yang valid tetap dipertahankan sebagai fallback.

API AI Collaborator:
- GET /api/debat/otak/ — daftar model yang tersedia beserta label tampilan.
- POST /api/debat/mulai/ — body JSON berisi topik, peserta (format provider::model), dan ronde. Ronde menerima consensus, 1, 2, 3, atau unlimited.
- GET /api/debat/status/?id=<id> — status, putaran, voting, transkrip, sintesis, dan jumlah pembelajaran.
- POST /api/debat/jeda/ dan POST /api/debat/lanjutkan/ — body JSON berisi id sesi; hanya pemilik sesi.
- POST /api/debat/hentikan/ — body JSON berisi id sesi; hanya pemilik sesi.
- GET /api/debat/riwayat/ — riwayat sesi milik akun.

Catatan operasional: maksimal 3 sesi aktif bersamaan dan 8 model per sesi. Mode Unlimited tidak memiliki batas putaran otomatis; pantau konsumsi token/biaya provider. Pembelajaran tiap putaran membutuhkan layanan LLM dan model embedding yang berfungsi. Jika ekstraksi/embedding gagal, transkrip tetap tersimpan tetapi putaran itu mungkin tidak menambah indeks pengetahuan. Persetujuan AI adalah penilaian model, bukan jaminan kebenaran; periksa bukti dan jalankan pengujian sebelum menerapkan solusi berisiko.

## 11. Skills & orchestration / Skill & orkestrasi

Four skill types — placeholders `{{input}}` and `{{prev}}` are substituted at runtime:

| Type | Definition | Example |
|------|-----------|---------|
| `shell` | a shell command | `echo 'HASIL: {{input}}'` |
| `python` | Python code with `input`/`prev` variables | `print('panjang:', len(input))` |
| `prompt` | an LLM prompt | `Ringkas jadi 5 poin: {{input}}` |
| `pipeline` | JSON array of steps | `[{"skill":"ringkas-teks","input":"{{input}}"},{"skill":"rekomendasi"}]` |

**EN** — every save writes a JSON file to the Git repo `vaults/skills/` and commits; SQLite indexes them for fast lookup; every run is logged to `skill_runs` (input, output, status, duration). "Sync dari Git" re-imports everything from the repo — you can edit skills in any editor and sync.
**ID** — setiap penyimpanan menulis file JSON ke repo Git `vaults/skills/` dan commit; SQLite mengindeksnya; setiap eksekusi dicatat di `skill_runs` (input, output, status, durasi). "Sync dari Git" mengimpor ulang semuanya — kamu bisa mengedit skill di editor mana pun lalu sync.

### OpenCode Agent Skills (SKILL.md)

**EN** — SIFO also discovers OpenCode-compatible Agent Skills for both regular chat and AI Collaborator. Put a directory skill at `.opencode/skills/<skill-id>/SKILL.md`, `.claude/skills/<skill-id>/SKILL.md`, or `.agents/skills/<skill-id>/SKILL.md`; global locations include `~/.config/opencode/skills`, `~/.claude/skills`, and `~/.agents/skills`. Flat root-level `<skill-id>.md` files are supported too. Each skill may use YAML frontmatter with `name` and `description`; the path determines the exact, case-sensitive ID. Additional local folders and HTTP(S) skill catalogues can be configured in `opencode.json` or `opencode.jsonc` using the `skills` array. Relevant skills are loaded on demand, including supporting reference files when needed. Write `@skill-id` in the latest request to explicitly invoke a hidden/manual skill or approve a configured `ask` rule. OpenCode `deny` rules are respected.

**ID** — SIFO juga menemukan Agent Skills yang kompatibel dengan OpenCode untuk chat biasa dan AI Collaborator. Simpan skill berbentuk folder di `.opencode/skills/<skill-id>/SKILL.md`, `.claude/skills/<skill-id>/SKILL.md`, atau `.agents/skills/<skill-id>/SKILL.md`; lokasi global mencakup `~/.config/opencode/skills`, `~/.claude/skills`, dan `~/.agents/skills`. File datar `<skill-id>.md` di direktori skills juga didukung. Skill dapat memakai YAML frontmatter `name` dan `description`; ID yang dipakai adalah nama berdasarkan path dan peka huruf besar/kecil. Folder tambahan dan katalog skill HTTP(S) dapat dikonfigurasi melalui array `skills` di `opencode.json` atau `opencode.jsonc`. Skill yang relevan dimuat sesuai kebutuhan, termasuk berkas referensi pendukung. Tulis `@skill-id` pada pesan terbaru untuk meminta skill manual/tersembunyi secara eksplisit atau menyetujui aturan `ask`. Aturan `deny` OpenCode tetap dihormati.

**Security boundary / Batas keamanan:** OpenCode skill files are treated as task instructions and supporting reference text. SIFO does not execute scripts bundled with a skill or grant arbitrary shell/Python access through this integration. Use the existing SIFO terminal and legacy JSON skill controls separately, with their own permissions and safety rules. / Berkas skill OpenCode diperlakukan sebagai instruksi tugas dan referensi teks. Integrasi ini tidak mengeksekusi script bawaan skill dan tidak memberi akses shell/Python arbitrer. Terminal SIFO dan skill JSON lama tetap terpisah dengan izin serta aturan keamanannya sendiri.

## 12. CLI terminal / Terminal

**EN** — real commands, output is shown when the command finishes, every invocation logged. Default `CLI_MODE=restricted` allows only a small read-oriented command allowlist; shell expansion, redirection, arbitrary commands and Python skills are blocked. `CLI_MODE=open` enables arbitrary executable/Python execution without the allowlist (still without shell operators); it is dangerous. Use `off` to disable the terminal.
**ID** — perintah sungguhan, output ditampilkan setelah perintah selesai, setiap eksekusi dicatat. Default `CLI_MODE=restricted` hanya mengizinkan daftar kecil perintah baca; ekspansi shell, redirection, perintah arbitrer, dan skill Python diblokir. `CLI_MODE=open` mengaktifkan perintah arbitrer/Python tanpa allowlist (operator shell tetap diblokir) dan berbahaya; gunakan `off` untuk mematikan terminal.

## 13. Files / Berkas

**EN** — choose a file to upload up to `MAX_UPLOAD_MB` (200 MB default). The current UI lists, text-previews and downloads shared files stored under `vaults/berkas/` with automatic Git commits; drag-and-drop and delete controls are not currently exposed in this page.
**ID** — pilih berkas untuk mengunggah hingga `MAX_UPLOAD_MB` (default 200 MB). UI saat ini menampilkan daftar, preview teks, dan unduh; drag-and-drop serta tombol hapus belum tersedia pada halaman ini. Berkas disimpan di repo Git `vaults/berkas/` dengan commit otomatis dan diindeks SQLite.

## 14. Ollama & LiteLLM services / Layanan

All shipped Ollama profiles (`sifo-default` and `sifo-laptop-4gb`) require Vulkan. The installer writes the complete configuration to `/etc/systemd/system/ollama.service.d/zzzzzzzz-sifo-vulkan.conf`, a final-priority drop-in intended to override earlier systemd settings that disable Vulkan. It binds the Ollama API to `127.0.0.1:11434`, clears inherited wildcard CORS with `UnsetEnvironment=OLLAMA_ORIGINS`, sets `OLLAMA_VULKAN=1` and `OLLAMA_IGPU_ENABLE=1`, removes any forced `OLLAMA_LLM_LIBRARY` CPU/vendor override, leaves `GGML_VK_VISIBLE_DEVICES` empty so all Vulkan adapters are visible, and applies the profile-specific runtime and memory settings. The system tool also uses this final-priority file and automatically replaces it if it would disable Vulkan. Existing Ollama runtime is never downloaded, updated, or reinstalled unless the setup prompt is explicitly answered yes (or `--reinstall-ollama` is supplied). `--reinstall-all` applies only to SIFO and does not reinstall Ollama. Previous configuration is backed up.

`deploy/litellm_config.yaml` defines the aliases `lfm3-agent`, `lfm3-code`, `lfm3-fast`, `lfm3-nothink`, `granite-agent`, `qwen-agent`, `ministral-agent` with a **full sequential failover chain** between them.

## 15. Troubleshooting / Pemecahan masalah

| Symptom | Fix / Solusi |
|---------|--------------|
| 'Ollama offline' / chat fails | `systemctl status ollama`; `ollama list`; ensure at least one model is pulled |
| TTS says model missing | re-run the voice-model download (section 6 step 4) |
| STT says model missing | `models/faster-whisper-small/model.bin` missing — re-download |
| Mic not working | allow microphone for `127.0.0.1` in browser settings; use a recent Chromium/Firefox build |
| CLI blocked | expected in `restricted` mode — see section 12 |
| Port 7779 busy | `sudo ss -ltnp \| grep 7779`; change `PORT_WEB` in `install.sh` |
| Skills missing after DB reset | click 'Sync dari Git' — the repo is the source of truth |
| Import error `sqlite_vec` | ensure venv is active: `source venv/bin/activate` |
| Gemini key not detected | current Google AI Studio keys use `AQ.`; older keys use `AIza`. Keep provider on Auto or select Google Gemini explicitly, then check the server can reach Google's API |
| Gemini returns HTTP 400 | read the Google error status/message shown by SIFO; verify the exact model ID is present in that key's model catalogue, the project/API restrictions allow it, and the request/model supports the feature being used. A 400 is not automatically an invalid-key error |
| Gemini returns 401 / 403 | check the key, Google AI Studio project, Gemini API enablement, API-key restrictions and project access |
| Gemini returns 429 | check the project's quota/rate limits and retry window; rate limiting does not by itself prove the key is invalid |
| Groq key not detected | current Groq keys use the `gsk_` prefix. Select Groq explicitly if the key has a custom/legacy format |
| Groq returns 401 / 403 | 401 means Groq rejected the key; 403 points to project, organization role, permission or model-access restrictions |
| Groq returns 429 | check organization-level Free/Developer rate limits and the exact model limits in Groq Console; a 429 is not a key-format failure |
| Groq Auto has no selectable model | refresh/verify the profile and check that the authenticated `/models` catalogue includes one of SIFO's currently allowlisted Free Plan chat models |
| Auto says billing tier unknown | expected for Gemini project keys and Groq inference keys: neither provider exposes project/organization billing tier through that key. Confirm billing directly in Google AI Studio or Groq Console |
| API key is recognized but no models appear | verify the exact key against the provider's authenticated model-list API, check network/API restrictions and refresh the profile catalogue |
| Provider/model mismatch in an existing profile | open the saved profile, run **Verify**, then select a model that is still present and allowed by that profile's chosen tier |

## 16. Security & privacy / Keamanan & privasi

The Django web UI requires login. The installer binds Gunicorn to `0.0.0.0:7779` for LAN access; Ollama and LiteLLM must remain on loopback. Knowledge data, uploads and provider/model selection are shared by all accounts; chat transcripts are not stored as private per-user archives. Use a trusted network only, keep `CLI_MODE=restricted`, and place an HTTPS reverse proxy in front before using untrusted Wi-Fi or internet access. Set `SIFO_HTTPS_COOKIES=1` and `SIFO_TRUST_PROXY_HTTPS=1` only when a trusted proxy overwrites `X-Forwarded-Proto`; see [Nginx example](docs/nginx-https-example.conf). Cloud providers receive the text sent to them. Voice is offline-capable only when required models and dependencies are installed locally.

## 17. License / Lisensi

**EN** — Documentation, original written material, source comments and UI strings: **CC BY-SA 4.0** ([LICENSE.md](LICENSE.md)). Third-party Python/Node packages, launcher artwork, fonts, voice assets, model weights and OS packages retain their own licenses. The executable SIFO application source code currently has **no explicit project license declaration**; do not infer one. The component-by-component inventory, asset boundaries and redistribution checklist are in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md). Important notices include **piper-tts = GPL-3.0-or-later** and **PyAV = LGPL-2.1-or-later**.
**ID** — Dokumentasi, materi tulisan asli, komentar kode sumber, dan string UI: **CC BY-SA 4.0** ([LICENSE.md](LICENSE.md)). Paket Python/Node pihak ketiga, artwork ikon launcher, font, aset suara, bobot model, dan paket OS mempertahankan lisensi masing-masing. Kode sumber aplikasi SIFO yang dapat dieksekusi saat ini **belum memiliki deklarasi lisensi proyek yang eksplisit**; jangan mengasumsikan lisensinya. Inventaris per komponen, batas aset, dan checklist redistribusi ada di [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md). Perhatian khusus: **piper-tts = GPL-3.0-or-later** dan **PyAV = LGPL-2.1-or-later**.

## 18. Auto-detect, profiles, backup & restore / Deteksi otomatis, profil, backup & restore

**EN** — SIFO never overwrites your existing setup blindly. `sistem_tool.py` (standard-library only) detects what is already on your machine — Ollama, your Ollama models, the Ollama systemd override, the LiteLLM config, `.env`, the SIFO systemd units, offline voice models — and reports each component as `[SAME]`, `[DIFFERENT]`, or `[MISSING]`. If everything already matches, it just runs. If something differs, **you choose**: keep what you have, or align it with a profile (an automatic backup is taken first, so everything is restorable).

**ID** — SIFO tidak pernah menimpa pengaturan yang sudah ada secara membabi buta. `sistem_tool.py` (hanya pustaka bawaan Python) mendeteksi apa yang sudah ada di mesinmu — Ollama, model Ollama, override systemd Ollama, konfig LiteLLM, `.env`, unit systemd SIFO, model suara offline — lalu melaporkan tiap komponen sebagai `[SAMA]`, `[BEDA]`, atau `[TIDAK ADA]`. Kalau semuanya sudah sama, tinggal jalan. Kalau ada yang beda, **kamu yang memilih**: pertahankan punyamu sendiri, atau samakan dengan profil (backup otomatis dibuat lebih dulu, jadi semuanya bisa di-restore).

```bash
# Check status (bilingual: -b id / -b en) — cek status
python3 sistem_tool.py status -b id

# Back up current config / backup konfigurasi sekarang
python3 sistem_tool.py backup

# Restore (pick from list; latest by default) / restore (pilih dari daftar; terbaru default)
python3 sistem_tool.py restore

# List available profiles / daftar profil tersedia
python3 sistem_tool.py daftar-profil

# Apply a profile:
#   --mode aman          (default) keep existing, create missing — safe
#   --mode pakai-profil  overwrite differing files with the profile (backup first)
#   --mode interaktif    ask per component: [1] keep / [2] align
#   --mode aman          (default) pertahankan yang ada, buat yang hilang — aman
#   --mode pakai-profil  timpa yang beda dengan profil (backup dulu)
#   --mode interaktif    tanya per komponen: [1] pertahankan / [2] samakan
python3 sistem_tool.py terapkan --profil sifo-laptop-4gb --mode interaktif -b id
```

**Profiles / Profil:**

| Profile / Profil | Who is it for / Untuk siapa |
|---|---|
| `sifo-laptop-4gb` | 4 GB RAM laptop: Vulkan + iGPU enabled, 4096 context, 5-minute model keep-alive, MemoryHigh 2800M / MemoryMax 3500M / SwapMax 4096M. / Laptop RAM 4 GB: Vulkan + iGPU aktif, context 4096, model keep-alive 5 menit, batas memori konservatif. |
| `sifo-default` | General Vulkan profile: all visible Vulkan adapters including iGPU, context 262144, Flash Attention, q4_0 KV cache and MemoryHigh 3300M / MemoryMax 6500M / SwapMax 6144M. / Profil Vulkan umum: semua perangkat Vulkan yang terlihat termasuk iGPU, context 262144, Flash Attention, KV cache q4_0 dan batas memori systemd. |

**EN** — `install.sh` uses the same tool: it first checks your existing configuration, asks `SAFE` (default) vs `PROFILE`, and always backs up before writing. Backups live in `backup/<timestamp>/` with a `manifest.json` (paths + SHA-256), so you can verify and restore exactly.
**ID** — `install.sh` memakai alat yang sama: dia cek dulu konfigurasi yang sudah ada, menanyakan `AMAN` (default) vs `PROFIL`, dan selalu backup sebelum menulis. Backup tersimpan di `backup/<timestamp>/` lengkap dengan `manifest.json` (jalur + SHA-256), jadi kamu bisa memverifikasi dan mengembalikannya persis.

## 19. Service lifecycle, desktop shortcuts & uninstaller / Siklus layanan, shortcut desktop & uninstaller

**EN** — Installer and removal scripts use explicit, conservative behavior:

- **Installer** — `sudo bash install.sh` asks for language and offers six main-menu choices. Choose main-menu **3**, then submenu **1**, for the dedicated SIFO-only standalone installer; main-menu **2** is the legacy Ollama + LiteLLM core. The standalone installer leaves existing companion services untouched. Existing Ollama runtime and models in the legacy path are preserved unless the explicit reinstall prompt is accepted or `--reinstall-ollama` is supplied. `--reinstall-all` enables reinstalling existing SIFO ecosystem components in the all profile; `--keep-existing` overrides that behavior. The installer never kills an unknown listener on port 7779. Options: `--help`, `--lang=id|en`, `--skip-voice`, `--skip-ollama-install`, `--reinstall-ollama`, `--reinstall-all`, `--keep-existing`. Direct standalone command: `sudo bash install-sifo-super-chat.sh`.
- **Service control** — `sifo-ctl.sh start|stop|stop-all|restart-all|restart|status|foreground|open`. `restart-all` menjalankan Stop All, memverifikasi penghentian, lalu menyalakan kembali stack inti dan memeriksa health endpoint UI. Companion opsional tetap manual sesuai kebijakan; SIFO Next adalah rebuild terpisah.
- **Desktop launchers** — sifo-desktop.sh installs two freedesktop menu entries, `super-sifo-chat` and `super-sifo-chat-stop`, with custom scalable SVG icons for the current user. Use `--remove` or `--status`.
- **Safe uninstaller** — uninstaller.sh removes only SIFO-owned systemd units and shortcuts. Project files, .env, databases, vaults and voice models are preserved by default. --yes is non-interactive and still keeps data. --purge explicitly requests removal of the project folder after creating a protected backup archive. uninstall.sh is a compatibility alias. Ollama and its model store are never removed.

```bash
sudo bash install.sh [--lang=id|--lang=en] [--skip-voice] [--skip-ollama-install] [--reinstall-ollama]
bash sifo-ctl.sh start|stop|stop-all|restart-all|restart|status|foreground|open
bash sifo-desktop.sh [--remove|--status]
bash uninstaller.sh                 # interactive, keep data by default
bash uninstaller.sh --yes           # remove services, keep data
bash uninstaller.sh --yes --purge   # back up then remove project folder
```
**ID** — Skrip instalasi dan pencopotan memakai perilaku konservatif:

- **Installer** — `sudo bash install.sh` menanyakan bahasa lalu menampilkan enam pilihan menu utama. Untuk instalasi mandiri SIFO saja, pilih menu utama **3**, lalu submenu **1**; pilihan utama **2** adalah core lama Ollama + LiteLLM. Installer mandiri membiarkan layanan pendamping yang sudah ada tetap tidak tersentuh. Runtime dan model Ollama pada jalur legacy dipertahankan kecuali prompt persetujuan reinstall Ollama dijawab Ya atau `--reinstall-ollama` diberikan. `--reinstall-all` mengaktifkan reinstall komponen ekosistem existing pada profil semua; `--keep-existing` menjadi override untuk mempertahankannya. Installer tidak membunuh proses asing di port 7779. Opsi: `--help`, `--lang=id|en`, `--skip-voice`, `--skip-ollama-install`, `--reinstall-ollama`, `--reinstall-all`, `--keep-existing`. Perintah langsung SIFO saja: `sudo bash install-sifo-super-chat.sh`.
- **Kendali layanan** — `sifo-ctl.sh start|stop|stop-all|restart-all|restart|status|foreground|open`. `restart-all` menghentikan seluruh unit dan proses terkelola yang diizinkan, memverifikasi shutdown, lalu menyalakan Ollama, LiteLLM, dan UI SIFO serta memeriksa health endpoint.
- **Shortcut desktop** — sifo-desktop.sh memasang dua menu freedesktop, `super-sifo-chat` dan `super-sifo-chat-stop`, dengan ikon SVG khusus yang dapat diskalakan untuk pengguna saat ini. Gunakan `--remove` atau `--status`.
- **Uninstaller aman** — uninstaller.sh hanya menghapus unit systemd dan shortcut milik SIFO. Folder proyek, .env, database, vaults dan model suara dipertahankan secara default. --yes tanpa prompt tetap mempertahankan data. --purge meminta penghapusan folder proyek setelah membuat arsip backup terlindungi. uninstall.sh adalah alias kompatibilitas. Ollama dan modelnya tidak pernah dihapus.

---

# PART B — BAHASA INDONESIA


### Stop all systemd services from the administrator UI

The staff-only `POST /api/shutdown/` endpoint schedules the root-owned helper at `/usr/local/sbin/sifo-system-stop`; its sudoers rule permits that exact helper only, not arbitrary `systemctl` commands. The helper checks the fixed system-unit allowlist (SIFO, Ollama, LiteLLM, Hermes Gateway/WebUI and LAN Bridge) and the user-unit allowlist (LiteLLM, Hermes Gateway/WebUI and legacy SIFO backup units). It requests graceful stops, waits up to 20 seconds, escalates still-active allowlisted units with SIGKILL, and verifies system-scope units. User-scope checks require the target user's systemd bus; otherwise the helper logs `[USER MANAGER UNAVAILABLE]` or `[USER SCOPE NOT REQUESTED]` and returns an incomplete status. Because the web endpoint runs as the SIFO service account, use the desktop **Stop All SIFO** shortcut or run `bash sifo-control-center.sh stop-all` from the desktop user's session when you need that desktop user's systemd scope included. The helper never removes external software, models or configuration. The normal `bash sifo-ctl.sh stop` command intentionally retains its legacy behavior and does not stop system-managed Ollama.

## 1. Apa itu SIFO Super Chat?

SIFO Super Chat adalah **platform AI yang berjalan sepenuhnya di mesin lokal (lokal-first)** milikmu sendiri di GNU/Linux. Gabungan dari:

- asisten chat berbasis **Ollama** dengan memori jangka panjang (SQLite + sqlite-vec) dan pencarian web,
- **debat multi-AI** — beberapa model berdebat satu topik, kesimpulannya disimpan sebagai pengetahuan baru,
- **suara offline-capable** jika model lokal tersedia: Piper TTS dengan beberapa profil suara yang dapat dikustomisasi dan faster-whisper STT; kode bahasa Piper tambahan dapat didaftarkan,
- **mesin skill bergaya agen** yang tersimpan di Git dan SQLite dengan orkestrasi pipeline,
- **terminal GNU/Linux** di dalam web UI,
- **manajemen berkas** berversi, dan **peta pikiran (mind map) yang berkembang sendiri** dari semua yang dipelajari.

Semua yang dipelajari di-commit ke **repositori Git** (`vaults/`) dan diindeks di **SQLite** — sistem benar-benar makin pintar seiring waktu, dan setiap perubahan bisa dilacak.

## 2. Fitur

| Area | Kemampuan |
|------|-----------|
| 💬 Chat | Multi-provider (Ollama, proxy LiteLLM, OpenAI, Anthropic, Gemini, Groq, DeepSeek, OpenRouter, Mistral, Together, multiple Custom AI profiles), percakapan disimpan di SQLite per akun dan tersedia di drawer riwayat, alat pencarian web otomatis, self-learning ke SQLite+Git |
| 🤝 Debat AI | 2–N model berdebat per ronde, progres langsung, transkrip → Git, sintesis → memori + Mind Map |
| 🎧 Suara | Piper TTS dengan katalog profil kustom, preview dan sorotan karaoke; faster-whisper STT dengan pengaturan model/device/precision melalui .env |
| 🧩 Skill | 4 tipe skill (shell/python/prompt/pipeline), file JSON berversi Git, riwayat eksekusi di SQLite, skill contoh |
| ⌨️ Terminal | Perintah GNU/Linux sungguhan dari browser, pengaman perintah destruktif (mode restricted) |
| 📁 Berkas | Pilih berkas untuk unggah, pratinjau teks dan unduh; default hingga 200 MB, commit Git otomatis |
| 🗺️ Mind Map | Data konsep dan relasi pengetahuan; halaman saat ini menampilkan daftar konsep dan jumlah relasi (graf spasial interaktif masih direncanakan) |
| 🎨 UI | Workspace sidebar responsif, **tema gelap/terang**, warna aksen, kepadatan, tata letak sidebar, dan pengurangan animasi; teks UI terutama berbahasa Indonesia |
| ⚙️ Operasional | Installer APT untuk Debian/Ubuntu, layanan systemd, dan konfigurasi Vulkan/iGPU yang diwajibkan |

## 3. Arsitektur

(Sama seperti bagian EN — diagram di atas berlaku untuk kedua bahasa.)
File inti: `services.py` (chat + memori + belajar), `providers.py` (router LLM), `debat.py` (orkestrator debat), `skills.py` (mesin skill + CLI), `media.py` (TTS/STT/berkas), `views.py` (REST API).

## 4. Kebutuhan

- **GNU/Linux Debian/Ubuntu** dengan manajer paket APT (target installer saat ini)
- **Python 3.10+**, **Git**, **curl** (dipasang oleh installer)
- **Ollama** (dipasang installer) — untuk LLM lokal dan model embedding `nomic-embed-text`
- RAM: ≥ 4 GB cukup untuk model 1–2 GB yang direkomendasikan; disk: ~3 GB untuk model suara + DB, ditambah LLM-mu
- **Wajib untuk installer ketat**: GPU/iGPU fisik yang mendukung Vulkan dengan driver Mesa/Vulkan berfungsi; mode CPU-only sengaja ditolak installer dan guard inferensi chat
- **Opsional API key** untuk otak cloud — sistem tetap bisa dipakai penuh hanya dengan Ollama
- Browser modern. Akses mikrofon butuh `localhost` atau HTTPS — `127.0.0.1` sudah cukup.

## 5. Instalasi cepat (otomatis)

```bash
git clone --branch master --single-branch https://github.com/realsifocopypaste333/sifo-super-chat.git sifo-super-chat
cd sifo-super-chat
sudo bash install.sh
```

Branch ini masih jalur pengembangan; selesaikan checklist verifikasi sebelum penggunaan produksi. Installer akan: mendeteksi manajer paket → memasang dependensi sistem → memasang Ollama hanya jika binary belum ada → mempertahankan binary, service, dan model Ollama yang sudah ada → menambahkan drop-in systemd terpisah yang hanya mengaktifkan Vulkan dan akses grup DRM → membuat venv + pustaka Python → menarik model aplikasi bila memang belum tersedia dan dipilih → mengunduh model suara offline (Piper ID/EN + Whisper small) → memasang LiteLLM → membuat dan menyalakan **`sifo-super-chat.service` (port 7779)** dan **`sifo-litellm.service` (port 4000)** → migrasi database + skill contoh.

Lalu buka: **http://127.0.0.1:7779**

Perintah layanan yang berguna:
```bash
systemctl status sifo-super-chat sifo-litellm
journalctl -u sifo-super-chat -f
sudo systemctl restart sifo-super-chat
```

## 6. Instalasi manual (GNU/Linux)

```bash
# 1) Paket sistem (sesuaikan distro)
sudo apt install python3 python3-venv python3-pip git curl   # Debian/Ubuntu

# 2) Proyek + venv
cd sifo-super-chat
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 3) Ollama
curl -fsSL https://ollama.com/install.sh | sh
sudo systemctl enable --now ollama
ollama pull nomic-embed-text
ollama pull lfm3:latest            # atau model kecil lain pilihanmu

# 4) Model suara offline (~560 MB, sekali saja)
python3 - <<'PY'
from huggingface_hub import hf_hub_download, snapshot_download
import os
def piper(f, out):
    if not os.path.exists(out):
        import shutil; shutil.copy(hf_hub_download("rhasspy/piper-voices", f), out)
os.makedirs("models", exist_ok=True)
piper("id/id_ID/news_tts/medium/id_ID-news_tts-medium.onnx", "models/id_ID-news_tts-medium.onnx")
piper("id/id_ID/news_tts/medium/id_ID-news_tts-medium.onnx.json", "models/id_ID-news_tts-medium.onnx.json")
piper("en/en_US/lessac/medium/en_US-lessac-medium.onnx", "models/en_US-lessac-medium.onnx")
piper("en/en_US/lessac/medium/en_US-lessac-medium.onnx.json", "models/en_US-lessac-medium.onnx.json")
snapshot_download("Systran/faster-whisper-small", local_dir="models/faster-whisper-small")
PY

# 5) Database + skill contoh
python3 manage.py migrate
python3 manage.py shell -c "from brain_app.skills import buat_skill_contoh; buat_skill_contoh()"

# 6) Jalankan (mode dev) — atau pakai systemd seperti bagian 5
python3 manage.py runserver 127.0.0.1:7779
```

LiteLLM proxy opsional (alias model + failover otomatis):
```bash
pip install "litellm[proxy]"
litellm --config deploy/litellm_config.yaml --host 127.0.0.1 --port 4000
```

## 7. Konfigurasi

`.env` (salin dari `.env.example`) — semuanya opsional:

| Variabel | Arti |
|----------|------|
| `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `DEEPSEEK_API_KEY`, `OPENROUTER_API_KEY`, `MISTRAL_API_KEY`, `TOGETHER_API_KEY` | Kredensial server untuk provider cloud bawaan; minimal satu hanya diperlukan jika tidak memakai Ollama |
| `LITELLM_URL` | Alamat proxy LiteLLM (default `http://127.0.0.1:4000/v1`) |
| `CLI_MODE` | `off` \| `restricted` (default; hanya allowlist perintah baca yang aman) \| `open` |
| `CLI_TIMEOUT` | Batas waktu perintah terminal dalam detik (default 60) |
| `MAX_UPLOAD_MB` | Batas ukuran unggahan (default 200) |
| `DJANGO_SECRET_KEY` | Secret Django permanen; isi nilai acak panjang untuk deployment |
| `DJANGO_DEBUG` | Default `0`; aktifkan `1` hanya untuk pengembangan lokal |
| `DJANGO_ALLOWED_HOSTS` | Daftar host dipisahkan koma (default localhost) |
| `OLLAMA_URL`, `EMBED_MODEL` | Alamat Ollama / model embedding |

### API key cloud dan deteksi profil otomatis

Kredensial provider bawaan pada tabel `.env` berbeda dari profil Custom AI bernama yang dikelola melalui **Pengaturan → Custom AI API Key Manager**. Untuk koneksi cepat, buka **Hubungkan Custom AI otomatis**, tempel API key, lalu biarkan pilihan provider pada deteksi otomatis. Saat ini SIFO mengenali key Google AI Studio Gemini yang diawali `AQ.` (format terbaru) atau `AIza` (format lama), serta key Groq yang diawali `gsk_`. Untuk format key yang ambigu atau belum didukung, pilih provider secara eksplisit; jangan menebak dari prefix yang tidak dikenal.

Setelah prefix dikenali, SIFO tetap menguji key melalui katalog model terautentikasi provider; kecocokan prefix saja bukan bukti key valid:

- **Gemini:** SIFO mengambil daftar model melalui `GET /v1beta/models` milik Google dan memeriksa metadata model terpilih. Profil Gemini yang tersimpan dari deteksi otomatis memakai API native Google `generateContent` dengan header `x-goog-api-key`, bukan adapter Custom OpenAI generik. Jika Google menolak request, SIFO menampilkan kode dan pesan error dari Google. Lihat [Models API Google](https://ai.google.dev/api/models) dan [harga Gemini API](https://ai.google.dev/gemini-api/docs/pricing).
- **Groq:** SIFO memverifikasi key melalui `GET https://api.groq.com/openai/v1/models` dengan autentikasi Bearer. Chat menggunakan endpoint Groq OpenAI-compatible `/chat/completions`. Pemeriksaan katalog bersifat read-only dan tidak mengirim tes completion yang dapat ditagih. Lihat [API reference Groq](https://console.groq.com/docs/api-reference) dan [rate limits Groq](https://console.groq.com/docs/rate-limits).

**Mode Auto tidak membuktikan status billing.** API key Gemini tidak mengungkap apakah project Google AI Studio mengaktifkan billing. Karena itu Auto hanya mengizinkan model dalam allowlist Gemini Free Tier milik SIFO, tetapi project yang billing-nya aktif tetap dapat dikenai biaya. API key Groq juga tidak mengungkap plan organisasi. Auto Groq hanya mengizinkan allowlist model chat Free Plan yang dipelihara SIFO (`openai/gpt-oss-120b`, `openai/gpt-oss-20b`, dan `qwen/qwen3.8-27b`); batas Free Plan resmi berlaku pada tingkat organisasi dan dapat berubah. Untuk keduanya, pilihan `Free` dan `Paid` merupakan konfirmasi pengguna, bukan tier billing yang ditemukan otomatis dari key. Periksa status billing project/organisasi secara langsung di Google AI Studio atau Groq Console sebelum menganggap pemakaian gratis.

**Pengaturan di UI**: dropdown model mengubah provider/model aktif secara global. Pemilih ID / EN pada top bar mengganti bahasa antarmuka workspace React antara Bahasa Indonesia dan English; pengaturan ini terpisah dari bahasa suara/dikte yang diatur melalui Voice Studio. Top bar juga menyediakan status Local AI Core, akses riwayat chat, akses Preferences/Customizer, dan tombol keluar. Customizer mengatur tema, palet aksen, kepadatan layout, lebar sidebar, visibilitas modul, efek gerak/3D, tipografi, serta tampilan teks karaoke/TTS. Preferensi tersimpan pada profil browser saat ini.

## 8. Panduan penggunaan

Sepuluh tujuan navigasi saat ini:

1. **Chat AI** — pesan teks atau satu berkas; konteks percakapan berada di memori browser selama sesi halaman dan belum menjadi arsip privat per pengguna. Dikte memakai mikrofon browser; jawaban dapat diputar dengan TTS karaoke.
2. **Overview** — ringkasan counter pengetahuan, provider aktif, dan aktivitas Git.
3. **Mind Map** — saat ini menampilkan daftar konsep dan jumlah relasi; visualisasi graf spasial interaktif belum diterapkan.
4. **Debat Multi-AI** — pilih minimal dua model, jumlah ronde, pantau progres, dan buka transkrip arsip.
5. **Agent Skills** — lihat dan jalankan skill; editor visual lengkap untuk membuat/mengubah skill belum tersedia.
6. **Knowledge & Files** — daftar, unggah, preview teks, dan unduh berkas bersama.
7. **Terminal** — fasilitas khusus administrator, dibatasi `CLI_MODE`; pertahankan mode restricted.
8. **Ollama Model Center** — lihat, tarik, pilih, detail, dan hapus model Ollama lokal; tindakan istimewa hanya untuk administrator.
9. **Voice Studio** — cek status mesin suara dan buat/putar TTS.
10. **Pengaturan** — Customizer, pengaturan satu Custom AI API, dan tautan Django Admin.

Pemilih ID/EN pada top bar mengubah **bahasa antarmuka workspace**. Pengaturan suara/dikte Piper dan STT tetap terpisah di Voice Studio dan tidak berubah saat bahasa UI diganti. UI Customizer mengatur tema gelap/terang, warna aksen, kepadatan, lebar sidebar, reduced motion, serta tipografi. Preferensi tersimpan di browser saat ini, bukan di akun pengguna.

## 9. Suara: STT, TTS, Karaoke

- **STT (offline-capable)** — klik 🎤, bicara, berhenti; rekaman ditranskripsi faster-whisper (Indonesia/Inggris) dan dikirim sebagai pesanmu. Memerlukan model lokal dan dependensi terpasang.
- **TTS (offline-capable)** — klik **Dengarkan** pada jawaban AI; memerlukan model lokal dan dependensi terpasang. Teks disintesis dengan Piper dan diputar; frasa yang sedang dibacakan disorot di dalam jawaban chat. Halaman ini belum menyediakan panel kontrol karaoke terpisah dengan tombol play/pause/stop.
- **Model** ada di `models/` (di-gitignore). Kalau dihapus, endpoint suara menjawab pesan "model belum ada" yang jelas, bukan crash.

## 10. Debat multi-AI

Buka 🤝 Debat AI → tulis topik → pilih minimal 2 otak → atur ronde (1–3) → 🚀. Setiap otak melihat seluruh transkrip dan wajib menanggapi otak lain dengan nama. Progres mengalir langsung. Saat selesai: transkrip penuh di-commit ke `vaults/debat/` (Git), sintesis akhir dipelajari ke SQLite + Mind Map, debat diarsipkan di tabel `debat`.

## 11. Skill & orkestrasi

Empat tipe skill — placeholder `{{input}}` dan `{{prev}}` diganti saat runtime:

| Tipe | Definisi | Contoh |
|------|----------|--------|
| `shell` | perintah shell | `echo 'HASIL: {{input}}'` |
| `python` | kode Python dengan variabel `input`/`prev` | `print('panjang:', len(input))` |
| `prompt` | prompt untuk LLM | `Ringkas jadi 5 poin: {{input}}` |
| `pipeline` | array JSON langkah-langkah | `[{"skill":"ringkas-teks","input":"{{input}}"},{"skill":"rekomendasi"}]` |

Setiap penyimpanan menulis file JSON ke repo Git `vaults/skills/` + commit; SQLite mengindeks; setiap eksekusi dicatat di `skill_runs`. Tombol "Sync dari Git" mengimpor ulang semuanya — edit skill di editor mana pun, lalu sync.

## 12. Terminal CLI

Perintah sungguhan, output ditampilkan setelah perintah selesai, semua eksekusi dicatat. Default `CLI_MODE=restricted` hanya mengizinkan daftar kecil perintah baca; ekspansi shell, redirection, perintah arbitrer, dan skill Python diblokir. `CLI_MODE=open` mengaktifkan eksekusi shell/Python tanpa pembatasan dan berbahaya; `off` mematikan terminal.

## 13. Berkas

Pilih berkas untuk mengunggah hingga `MAX_UPLOAD_MB` (default 200 MB). UI saat ini menampilkan daftar, preview teks, dan unduh; drag-and-drop serta tombol hapus belum tersedia pada halaman ini. Berkas disimpan di repo Git `vaults/berkas/` dengan commit otomatis dan diindeks SQLite.

## 14. Layanan Ollama & LiteLLM

Perintah `sistem_tool.py terapkan` menggunakan `/etc/systemd/system/ollama.service.d/zzzzzzzz-sifo-vulkan.conf` sebagai drop-in prioritas terakhir. Jika file tersebut berisi `OLLAMA_VULKAN` selain `1`, tool otomatis mencadangkan lalu memperbaikinya. Installer juga menulis drop-in yang sama agar pengaturan systemd lama tidak mematikan Vulkan.

`deploy/litellm_config.yaml` mendefinisikan alias `lfm3-agent`, `lfm3-code`, `lfm3-fast`, `lfm3-nothink`, `granite-agent`, `qwen-agent`, `ministral-agent` dengan **rantai failover berurutan penuh** di antara mereka.

## 15. Pemecahan masalah

| Gejala | Solusi |
|--------|--------|
| 'Ollama offline' / chat gagal | `systemctl status ollama`; `ollama list`; pastikan minimal satu model sudah ditarik |
| TTS bilang model belum ada | jalankan ulang unduhan model suara (bagian 6 langkah 4) |
| STT bilang model belum ada | `models/faster-whisper-small/model.bin` hilang — unduh ulang |
| Mikrofon tidak jalan | izinkan mikrofon untuk `127.0.0.1` di pengaturan browser; gunakan browser versi terbaru |
| CLI diblokir | wajar di mode `restricted` — lihat bagian 12 |
| Port 7779 terpakai | `sudo ss -ltnp \| grep 7779`; ubah `PORT_WEB` di `install.sh` |
| Skill hilang setelah DB direset | klik 'Sync dari Git' — repo adalah sumber kebenaran |
| Error `sqlite_vec` | pastikan venv aktif: `source venv/bin/activate` |
| Key Gemini tidak terdeteksi | key Google AI Studio terbaru memakai awalan `AQ.`; key lama memakai `AIza`. Biarkan provider pada Auto atau pilih Google Gemini secara eksplisit, lalu periksa koneksi server ke API Google |
| Gemini mengembalikan HTTP 400 | baca kode/status dan pesan asli Google dari SIFO; pastikan Model ID persis ada pada katalog key tersebut, project/API restriction mengizinkannya, dan model mendukung fitur yang dipakai. HTTP 400 tidak otomatis berarti API key salah |
| Gemini mengembalikan 401 / 403 | periksa key, project Google AI Studio, aktivasi Gemini API, pembatasan API key, dan hak akses project |
| Gemini mengembalikan 429 | periksa kuota/batas request project dan waktu tunggu untuk mencoba lagi; rate limit bukan bukti bahwa key invalid |
| Key Groq tidak terdeteksi | key Groq saat ini memakai awalan `gsk_`. Pilih Groq secara manual jika format key khusus/lama |
| Groq mengembalikan 401 / 403 | 401 berarti key ditolak Groq; 403 mengarah ke pembatasan project, role organisasi, izin, atau akses model |
| Groq mengembalikan 429 | periksa rate limit organisasi Free/Developer dan batas model di Groq Console; 429 bukan masalah format key |
| Groq Auto tidak menampilkan model yang dapat dipilih | segarkan/verifikasi profil dan pastikan katalog `/models` yang terautentikasi memuat salah satu model chat Free Plan yang saat ini diizinkan SIFO |
| Auto menyatakan billing tier belum diketahui | ini normal untuk key project Gemini dan key inference Groq: kedua provider tidak membuka billing project/organisasi melalui key tersebut. Pastikan langsung di Google AI Studio atau Groq Console |
| Key dikenali tetapi daftar model kosong | verifikasi key terhadap API katalog terautentikasi provider, periksa jaringan/pembatasan API, lalu segarkan katalog profil |
| Model tidak cocok dengan profil yang sudah tersimpan | buka profil tersimpan, jalankan **Periksa**, lalu pilih model yang masih ada dan diizinkan oleh tier profil tersebut |

## 16. Keamanan & privasi

Akses web dilindungi login Django. Gunakan hanya pada jaringan tepercaya; sebelum memakai Wi-Fi tak tepercaya atau internet, pasang reverse proxy HTTPS dan aktifkan `SIFO_HTTPS_COOKIES=1` serta `SIFO_TRUST_PROXY_HTTPS=1` hanya bila proxy tepercaya menimpa `X-Forwarded-Proto` (lihat contoh Nginx). Knowledge base, berkas, provider/model aktif, dan proses layanan masih dipakai bersama oleh semua akun. Provider cloud menerima teks yang dikirim ke layanan mereka; voice hanya offline bila model lokal tersedia. Terminal adalah permukaan berisiko tinggi: biarkan `CLI_MODE=restricted`.

## 17. Lisensi

Dokumentasi, komentar, dan teks UI: **CC BY-SA 4.0** ([LICENSE.md](LICENSE.md)). Setiap komponen pihak ketiga mempertahankan lisensinya masing-masing — daftar lengkap di [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md). Perhatikan: **piper-tts = GPL-3.0-or-later**, **PyAV = LGPL-2.1-or-later**.

## 18. Deteksi otomatis, profil, backup & restore

SIFO tidak pernah menimpa pengaturan yang sudah ada secara membabi buta. `sistem_tool.py` (hanya pustaka bawaan Python) mendeteksi apa yang sudah ada di mesinmu — Ollama, model Ollama, override systemd Ollama, konfig LiteLLM, `.env`, unit systemd SIFO, model suara offline — lalu melaporkan tiap komponen sebagai `[SAMA]`, `[BEDA]`, atau `[TIDAK ADA]`. Kalau semuanya sudah sama, tinggal jalan. Kalau ada yang beda, **kamu yang memilih**: pertahankan punyamu sendiri, atau samakan dengan profil (backup otomatis dibuat lebih dulu, jadi semuanya bisa di-restore).

```bash
python3 sistem_tool.py status -b id          # cek semua komponen (dua bahasa: -b id / -b en)
python3 sistem_tool.py backup                # backup konfigurasi sekarang
python3 sistem_tool.py restore               # pulihkan dari backup (pilih dari daftar)
python3 sistem_tool.py daftar-profil         # daftar profil tersedia
python3 sistem_tool.py terapkan --profil sifo-laptop-4gb --mode interaktif -b id
```

Mode terapkan / apply:
- `aman` (default) — yang sudah ada **tidak disentuh**, yang hilang dibuat. Paling aman.
- `pakai-profil` — yang BEDA ditimpa isi profil, **backup otomatis dulu**.
- `interaktif` — ditanya per komponen: `[1] pertahankan yang ada` / `[2] samakan dengan profil`.

Profil:
- `sifo-laptop-4gb` — laptop RAM 4 GB + iGPU Vulkan: `OLLAMA_VULKAN=1`, iGPU diaktifkan, semua perangkat Vulkan terlihat, context 4096, keep-alive 5 menit, q4_0 KV cache, `MemoryHigh=2800M`, `MemoryMax=3500M`, dan `MemorySwapMax=4096M`.
- `sifo-default` — profil Vulkan umum untuk sistem dengan memori lebih besar: context 262144, Flash Attention, q4_0 KV cache, `MemoryHigh=3300M`, `MemoryMax=6500M`, dan `MemorySwapMax=6144M`. Kedua profil wajib Vulkan; tidak ada profil CPU-only.

`sistem_tool.py` tetap tersedia untuk pemeriksaan, backup, restore, dan penerapan profil secara manual. Semua jalur penerapan profil memakai drop-in Vulkan prioritas terakhir; mode aman tidak boleh mempertahankan nilai `OLLAMA_VULKAN=0`.

## 19. Siklus layanan, shortcut desktop & uninstaller

Installer, service controller, desktop menu, dan uninstaller memakai daftar layanan yang eksplisit. Tidak ada perintah yang membunuh proses asing berdasarkan nama atau port.

### Instalasi dan penghentian sebelum instalasi

```bash
sudo bash install.sh
sudo bash install.sh --lang=id
sudo bash install.sh --lang=en
sudo bash install.sh --help
```

Setelah bahasa dipilih, installer menghentikan unit systemd SIFO dan runtime pendamping yang dikenal sebelum mengubah aplikasi: `sifo-super-chat.service`, `sifo-litellm.service`, `litellm.service`, `hermes-gateway.service`, `hermes-webui.service`, `hermes-lan-bridge.service`, dan `ollama.service`. Unit user yang dapat dijangkau melalui user systemd bus juga diperiksa. Ini adalah penghentian sementara; layanan yang dibutuhkan akan dinyalakan kembali sesuai konfigurasi instalasi. Installer tidak menghapus model Ollama atau data pengguna.

### Kendali layanan

```bash
bash sifo-ctl.sh start       # mulai SIFO
bash sifo-ctl.sh stop        # hentikan proses yang diluncurkan SIFO; Ollama systemd dibiarkan
bash sifo-ctl.sh stop-all    # hentikan unit SIFO + runtime pendamping yang diizinkan
bash sifo-ctl.sh restart-all # matikan semua layanan terkelola, verifikasi, lalu nyalakan stack inti
bash sifo-ctl.sh status      # status ringkas
bash sifo-ctl.sh foreground  # jalankan web di terminal; Ctrl+C menghentikan proses foreground
bash sifo-ctl.sh open        # mulai layanan dan buka browser
```

`stop-all` memeriksa daftar unit system/user yang dikelola installer. `restart-all` menjalankan pemeriksaan Stop All yang sama; jika penghentian belum terverifikasi, restart dibatalkan. Setelah berhasil, perintah menyalakan Ollama, LiteLLM, dan SIFO React + PlayCanvas serta memverifikasi `/healthz`. Companion opsional (Hermes Gateway/WebUI, LAN Bridge, OpenCode) tetap manual sesuai kebijakan installer; layanan rebuild `sifo-next.service` dikelola terpisah. Perintah ini tidak menghapus paket, model, atau konfigurasi.

Control Center juga menyediakan jalur yang sama:

```bash
bash sifo-control-center.sh stop-all
sifo-control-center stop-all
```

Shortcut desktop **Stop All SIFO** menjalankan jalur Control Center ini; dari checkout lokal, ia meneruskan ke `sifo-ctl.sh stop-all` agar PID proses SIFO yang dikelola juga dibersihkan. Untuk restart satu-perintah dari checkout, gunakan `bash sifo-ctl.sh restart-all`.

### Menu desktop Linux

Installer memasang dua menu freedesktop untuk akun pengguna yang menjalankan installer:

- **super-sifo-chat** — mulai layanan SIFO dan buka dashboard.
- **super-sifo-chat-stop** — hentikan seluruh unit systemd SIFO dan pendamping yang masuk daftar izin.

Keduanya memakai ikon SVG khusus yang dapat diskalakan. Menu dapat digunakan pada desktop Linux yang mendukung berkas freedesktop `.desktop`, termasuk KDE Plasma, GNOME, Cinnamon, MATE, XFCE, LXQt, dan Budgie.

```bash
bash sifo-desktop.sh --status   # periksa kedua menu dan ikon
bash sifo-desktop.sh --remove   # hapus menu/ikon saja; layanan dan data tidak disentuh
```

### Uninstall yang aman

Jalankan dari folder clone SIFO:

```bash
sudo bash uninstall.sh                # interaktif; data proyek dipertahankan
sudo bash uninstall.sh --yes          # non-interaktif; data proyek dipertahankan
sudo bash uninstall.sh --help         # lihat semua opsi
sudo bash uninstall.sh --purge        # interaktif; backup penuh lalu hapus folder proyek
sudo bash uninstall.sh --yes --purge  # non-interaktif; backup penuh lalu hapus folder proyek
```

`uninstall.sh` adalah entry point kompatibilitas yang meneruskan ke `uninstaller.sh`.

**Yang dibersihkan pada mode default:**

- Integrasi systemd SIFO, unit LiteLLM user yang terbukti dibuat SIFO, dan unit Ollama hanya bila memiliki penanda unit khusus SIFO.
- Helper sifo-system-stop, sifo-ecosystem, sifo-control-center, aturan sudoers milik helper, menu desktop dan ikon SIFO.
- Drop-in Vulkan SIFO. Jika ada backup konfigurasi sebelumnya, versi backup terbaru dipulihkan.
- Virtualenv venv/.venv, node_modules, cache Python, cache/build Vite, hasil build frontend, staticfiles, cache font offline Karaoke, folder runtime run/ (log/PID), dan arsip unduhan installer Ollama di /var/cache/sifo/ollama.
- Cache khusus SIFO di ~/.cache/sifo* dan penanda PID OpenCode Web yang dikelola SIFO.

**Yang dipertahankan pada mode default:** source dan riwayat Git proyek, .env, database, vaults, model suara, data pengguna, runtime/binary Ollama dan Hermes, model AI Ollama, state ~/.hermes, unit pihak ketiga yang tidak terbukti dibuat SIFO, serta cache global bersama seperti pip, npm, dan Hugging Face. Paket APT sistem juga tidak dihapus otomatis karena bisa dipakai aplikasi lain atau sudah terpasang sebelum SIFO.

--purge membuat arsip sifo-project-*.tar.gz di ~/sifo-backups (atau SIFO_BACKUP_DIR) yang berisi source, riwayat Git, konfigurasi, database, vaults, dan model/data proyek. Arsip mengecualikan dependency/cache/build yang dapat dibuat ulang. Arsip diuji dengan gzip -t dan tar -tzf, diberi checksum SHA-256, disimpan di luar folder proyek, lalu seluruh folder proyek dihapus. Jangan gunakan --purge sebelum memastikan arsip dan data penting dapat dipulihkan.

**EN:** The uninstaller removes positively identified SIFO-owned integration and all project-local rebuildable environments/caches/build artifacts. Default removal preserves source, Git history, .env, databases, vaults, voice/AI models, external Ollama/Hermes runtimes, shared package caches, and unrelated services. It does not purge shared APT packages. --purge creates a protected source/Git/data archive, excludes only rebuildable dependency/cache/build output, verifies the archive and SHA-256 checksum, then removes the project directory.

---
## 20. Adding AI APIs from the Web UI / Menambahkan AI API dari Web UI

Open **Pengaturan → Custom AI API Key Manager** as an administrator. SIFO can keep up to 100 named API profiles; one Custom AI profile is active globally at a time. Profiles can be added, verified, activated and deleted. Inline editing and automatic failover between saved profiles are not currently provided.

### Automatic provider detection

1. Open **Hubungkan Custom AI otomatis** and paste the API key into the password field.
2. Leave the provider selector on **Deteksi otomatis dari API key** when using a recognized key. You can select a provider explicitly when a key format is ambiguous or unsupported.
3. Choose the account tier mode before connecting. **Auto** is the safe model filter, not a billing lookup. **Free** or **Paid** requires you to confirm the actual project/organization plan.
4. Select **Hubungkan & aktifkan otomatis**. SIFO authenticates the key against the provider's model catalogue, applies the selected tier policy, saves a named profile and activates its recommended model when one is eligible.

Recognized formats and checks:

- **Google AI Studio / Gemini:** current `AQ.` keys and legacy `AIza` keys are recognized. SIFO queries Google's `GET https://generativelanguage.googleapis.com/v1beta/models` endpoint and checks model metadata. A stored auto-detected Gemini profile calls Google's native `generateContent` endpoint with `x-goog-api-key`; it does not rely on the generic OpenAI-compatible chat adapter. The initial catalogue/metadata check is read-only and does not send a model completion.
- **Groq:** `gsk_` keys are recognized. SIFO authenticates the key using `GET https://api.groq.com/openai/v1/models` with `Authorization: Bearer`. Chat calls use `https://api.groq.com/openai/v1/chat/completions`.

### Gemini and Groq Free/Paid behaviour

- **Gemini Auto** lists only models in SIFO's maintained official Free Tier allowlist that are also returned by the key's current model catalogue. Gemini API keys do not reveal whether Google AI Studio billing is enabled. A model's Free Tier availability is not proof that the project itself is on Free; a project with billing enabled may still incur charges.
- **Groq Auto** lists only SIFO's maintained Free Plan chat-model allowlist: `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, and `qwen/qwen3.8-27b`. Other active Groq models may be available on Developer or Enterprise plans, but are not silently treated as Free. Groq inference keys do not reveal the organization billing plan. Free Plan rate limits are organization-level and model-specific.
- Choosing **Free** or **Paid** is an explicit confirmation by the administrator; it is not a billing-tier signal discovered from the API key. Verify the actual Google project or Groq organization plan in the provider console. Paid model usage can incur charges.

### Manual OpenAI-compatible endpoint

For a service that is not recognized by automatic detection, use the manual Custom AI endpoint form:

1. Enter a display label.
2. Enter the Base URL, for example `https://api.example.com/v1` or `http://127.0.0.1:1234/v1`.
3. Enter the exact model ID returned/expected by that server.
4. Enter the API key if required. Leaving the field empty preserves the saved key or supports a local server without authentication.
5. Save the profile, verify it, then activate it.

Manual generic Custom AI endpoints must support OpenAI Chat Completions at `POST /chat/completions`. Public endpoints require HTTPS; HTTP is allowed only for localhost/private/loopback addresses. The auto-detected Gemini profile is a deliberate exception and uses Google's native API transport; Groq remains OpenAI-compatible but has its own authenticated `/models` discovery and Free Plan filtering.

API credentials are stored server-side and are not returned by configuration GET endpoints. The `.env` file is written with permission `0600`; credentials are not encrypted at rest, so protect the project directory and backups. Never put API keys in browser JavaScript, screenshots, chat logs, issues or Git commits.

See [Provider Configuration](docs/PROVIDER-CONFIGURATION.md) for provider-specific details and [HELP.md](HELP.md) for user troubleshooting.

## 26. React Workspace: language, header and appearance / Workspace React: bahasa, header, dan tampilan

### English

The React workspace provides an ID / EN selector in the top bar. Choose ID for Bahasa Indonesia or EN for English. The language pack is applied to the React shell and embedded legacy workspace, including navigation, labels, mixed-language headings, placeholders, tooltips, document titles and accessibility attributes on dynamically rendered controls. Chat/model responses, user-authored text, filenames and external provider content are intentionally left unchanged. The selector does not change Piper's spoken language or speech-recognition language; configure voice and dictation languages separately in Voice Studio.

The header action group contains the language selector, local-core status, chat-history access, Preferences/Customizer access and sign-out. It is aligned to the right edge. On narrow screens, the center status label may be hidden to keep controls accessible.

Open Preferences (gear icon), then ADVANCED UI / Customizer, to configure:
- Theme and colors: dark/light appearance, preset themes and available accent palettes.
- Layout: compact density, sidebar width, and navigation module visibility/order where supported.
- Visual effects: 3D scene/particles, glow, perspective grid, glass transparency, scanlines and motion preferences.
- Typography: workspace/body font family from the 100-font local catalog, separate heading and monospace families, font size, body/heading weight, normal/italic style, line height, letter spacing, paragraph spacing, and a live preview; Karaoke/TTS has independent font family, size, weight, line height, letter spacing, panel height, color and alignment.
- Language: use the top-bar ID / EN selector.

Use Apply Changes to apply settings. Reset Defaults restores default appearance values. Workspace, heading and monospace choices are applied independently. Locally cached WOFF2 files are served from `/static/brain_app/frontend/fonts/tts/`; families unavailable during an offline build use system-font fallbacks. UI preferences are stored in the current browser profile and are not synchronized between browsers or accounts.

After installation, only the primary SIFO Super Chat Web UI at `http://127.0.0.1:7779/` is opened automatically. In the INSTALL ALL and SKIP profiles, Hermes Gateway, native Hermes Webapp (`8000`), modified Hermes WebUI (`8787`), LAN Bridge and OpenCode Web are left stopped and disabled for automatic startup; their configuration and data are preserved. To use native Hermes manually, run `sifo-ecosystem native-webui-open` from the desktop. It prepares loopback access and invokes the official one-use `hermes webapp` browser handoff. The MANUAL profile still offers per-component install/update choices, but companion services remain stopped until the user starts them explicitly with `sifo-ecosystem`.

| Header control | Purpose |
|---|---|
| ID / EN | Switch workspace interface language |
| Local AI Core / status | Show local workspace status |
| Chat-history icon | Open or close chat history |
| Gear / Preferences | Open settings and Customizer |
| Sign-out icon | End the authenticated session |

Important: UI language, TTS voice language and STT recognition language are separate settings. The language selector does not automatically translate model responses.

### Bahasa Indonesia

Workspace React menyediakan pemilih ID / EN pada top bar. Pilih ID untuk Bahasa Indonesia atau EN untuk English. Paket bahasa diterapkan pada shell React dan workspace legacy yang disematkan, termasuk navigasi, label, judul bagian, placeholder, tooltip, judul dokumen, dan atribut aksesibilitas pada kontrol yang dibuat secara dinamis. Jawaban chat/model, teks buatan pengguna, nama berkas, dan konten provider eksternal sengaja tidak diterjemahkan. Pemilih ini tidak mengubah bahasa suara Piper atau bahasa pengenalan ucapan; atur bahasa suara dan dikte secara terpisah di Voice Studio.

Kelompok tombol header berisi pemilih bahasa, status Local AI Core, akses riwayat chat, akses Preferences/Customizer, dan tombol keluar. Kelompok tombol ditempatkan di sisi kanan. Pada layar kecil, label status bagian tengah dapat disembunyikan agar tombol tetap mudah diakses.

Buka Preferences (ikon roda gigi), lalu ADVANCED UI / Customizer, untuk mengatur:
- Tema dan warna: tampilan gelap/terang, tema preset, dan palet aksen yang tersedia.
- Layout: kepadatan ringkas, lebar sidebar, serta visibilitas/urutan modul navigasi jika didukung.
- Efek visual: adegan/partikel 3D, glow, grid perspektif, transparansi kaca, scanline, dan preferensi gerakan.
- Tipografi: keluarga font workspace dari katalog lokal 100 font, font judul dan monospace terpisah, ukuran, ketebalan teks/judul, gaya normal/miring, tinggi baris, jarak huruf, jarak paragraf, serta pratinjau langsung; Karaoke/TTS memiliki pengaturan terpisah untuk keluarga, ukuran, ketebalan, tinggi baris, jarak huruf, tinggi panel, warna, dan perataan.
- Bahasa: gunakan pemilih ID / EN pada top bar.

Gunakan Apply Changes untuk menerapkan pengaturan. Reset Defaults mengembalikan nilai tampilan awal. Pilihan font workspace, heading, dan monospace diterapkan secara terpisah. Berkas font lokal disajikan melalui jalur static frontend `/static/brain_app/frontend/fonts/tts/`; keluarga font yang tidak tersedia saat build offline akan memakai fallback font sistem. Preferensi UI disimpan pada profil browser saat ini dan tidak disinkronkan antar-browser atau akun.

Setelah instalasi, hanya SIFO Super Chat Web UI utama di `http://127.0.0.1:7779/` yang dibuka otomatis. Pada profil INSTALL ALL dan SKIP, Hermes Gateway, Hermes Webapp bawaan (`8000`), Hermes WebUI modifan (`8787`), LAN Bridge, dan OpenCode Web dibiarkan berhenti serta dinonaktifkan dari startup otomatis; konfigurasi dan datanya tetap dipertahankan. Untuk memakai Hermes bawaan secara manual, jalankan `sifo-ecosystem native-webui-open` dari desktop. Perintah ini menyiapkan akses loopback dan menggunakan handoff browser satu kali resmi `hermes webapp`. Profil MANUAL tetap menawarkan pilihan pemasangan/pembaruan satu per satu, tetapi layanan pendamping tetap berhenti sampai pengguna menjalankannya secara manual melalui `sifo-ecosystem`.

| Kontrol header | Fungsi |
|---|---|
| ID / EN | Mengganti bahasa antarmuka workspace |
| Local AI Core / status | Menampilkan status workspace lokal |
| Ikon riwayat chat | Membuka atau menutup riwayat chat |
| Gear / Preferences | Membuka pengaturan dan Customizer |
| Ikon sign-out | Mengakhiri sesi login |

Penting: bahasa UI, bahasa suara TTS, dan bahasa pengenalan STT adalah pengaturan berbeda. Pemilih bahasa UI tidak menerjemahkan jawaban model secara otomatis.


## 27. License map by project area / Peta lisensi setiap bagian proyek

The repository has separate license boundaries; one license must not be applied to every file automatically. Read [LICENSE.md](LICENSE.md) for the exact scope and [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) for the per-component inventory.

| Project area / Bagian proyek | License / status / Lisensi / status | Notes / Keterangan |
|---|---|---|
| README, HELP and written guides / Dokumentasi dan panduan | CC BY-SA 4.0 | Attribution and ShareAlike apply / Berlaku atribusi dan ShareAlike |
| Original source comments and UI strings / Komentar kode dan teks UI asli | CC BY-SA 4.0 | Does not license executable source / Tidak melisensikan kode program |
| Backend Python application / Aplikasi backend Python | Not explicitly declared / Belum dinyatakan | Maintainer decision required / Perlu keputusan pengelola |
| React/JSX/CSS frontend and Express server / Frontend React dan server Express | Not explicitly declared / Belum dinyatakan | Dependencies keep upstream MIT licenses / Dependensi mengikuti lisensi MIT masing-masing |
| Installer, shell scripts and service tools / Installer, skrip shell, alat layanan | Not explicitly declared / Belum dinyatakan | Do not infer from documentation / Jangan menyimpulkan dari lisensi dokumentasi |
| Python dependencies / Dependensi Python | Individual upstream licenses / Lisensi upstream masing-masing | Includes Django, Piper, PyAV, etc. / Termasuk Django, Piper, PyAV, dll. |
| Downloaded fonts / Font yang diunduh | Per font-family upstream license / Lisensi upstream setiap keluarga font | Catalog contains names only / Katalog hanya berisi nama font |
| Piper voice models and Whisper/Ollama model weights / Model suara Piper dan bobot Whisper/Ollama | Per model/voice card / Sesuai kartu model/suara | Verify exact revision / Verifikasi revisi yang tepat |
| Desktop launcher icon artwork / Artwork ikon launcher | MIT (Tabler-derived / Turunan Tabler) | Preserve attribution / Pertahankan atribusi |
| Debian/system packages and external services / Paket Debian dan layanan eksternal | Their own licenses/terms / Lisensi dan ketentuan masing-masing | Integration does not relicense / Integrasi tidak mengubah lisensi |

**EN — Important:** this dependency table is not yet a complete SBOM because Python dependency versions are ranges and a complete dependency lock/inventory is not present. See the verification checklist in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).\n\n**ID — Penting:** tabel dependensi ini belum merupakan SBOM lengkap karena versi dependensi Python masih berupa rentang dan inventaris/lockfile seluruh dependensi belum tersedia. Lihat checklist verifikasi pada [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).


## 28. Prompt Compressor & 7-Zip Ultra

SIFO includes an offline-first prompt compressor that only processes older plain-text
conversation turns. System instructions, the newest user message, tool results,
tool schemas/calls, and structured messages remain intact. The default \`safe\` mode
removes exact duplicate paragraphs only. If the optional compressor fails or its
output looks unsafe, the safe/original text is used.

Modes (set in the SIFO service environment):
- \`SIFO_PROMPT_COMPRESSION=safe\` (default): lossless exact-paragraph deduplication.
- \`SIFO_PROMPT_COMPRESSION=off\`: disable compression.
- \`SIFO_PROMPT_COMPRESSION=llmlingua2\`: optionally use LLMLingua-2 only when
  dependencies and model weights are already cached locally. The application
  forces offline model loading and never downloads weights during chat. If the
  model is missing or fails, safe mode is used. This backend runs on CPU and can
  require substantial RAM.

Optional dependencies are deliberately separate from the normal installer:
\`pip install -r requirements-prompt-compression.txt\`. Prepare/cache
\`microsoft/llmlingua-2-bert-base-multilingual-cased-meetingbank\` deliberately
while online. PyTorch/Transformers can be large and are not installed by default,
so the standard installer does not unexpectedly download gigabytes or alter the
Ollama/Vulkan runtime. Validate quality on your own Indonesian and English prompts.
Token counts reported by the compressor are estimates, not provider billing counts.

### 7-Zip Standard (hemat sumber daya)

Debian Testing: `sudo apt install 7zip`. Helper `tools/sifo-archive.sh`
membuat arsip `.7z` dengan kompresi standar LZMA2 (level 5), kamus 16 MiB,
satu thread, dan solid mode nonaktif. Pengaturan ini sengaja mengutamakan
beban laptop yang ringan daripada ukuran arsip sekecil mungkin.

```bash
bash tools/sifo-archive.sh create ~/sifo-backups/project.7z ~/project/sifo-super-chat
bash tools/sifo-archive.sh test ~/sifo-backups/project.7z
```

Jika laptop masih terasa berat, gunakan kamus 8 MiB; jika ingin sedikit lebih
kecil dan laptop mampu, gunakan 32 MiB. Contoh:
`SIFO_7Z_DICT=8m bash tools/sifo-archive.sh create ...`.
Default satu thread menghindari pemakaian semua core CPU. Solid mode nonaktif
agar proses arsip lebih ringan dan file dapat diperbarui tanpa memproses ulang
seluruh blok solid. Arsip tetap diuji setelah dibuat. 7-Zip mengompres ukuran
berkas penyimpanan; tidak mengurangi token LLM.

To prepare the optional model intentionally, run
\`bash tools/prepare-prompt-compressor.sh\`. After the model has been cached,
set \`Environment=SIFO_PROMPT_COMPRESSION=llmlingua2\` in
\`sudo systemctl edit sifo-super-chat\`, then run
\`sudo systemctl daemon-reload && sudo systemctl restart sifo-super-chat\`.
Remove that Environment override or set it to \`safe\` to return to the lightweight
offline mode. The compressor is server-side and is applied before each provider
adapter, so it covers Ollama, LiteLLM, OpenAI-compatible, Anthropic, and Gemini
message flows without changing provider payload formats.



## Three-store Git + SQLite coding orchestration

The existing `sifo_orchestrator` remains the legacy knowledge/memory workflow. A separate additive command provides three isolated stores for coordination, coding notes, and actual local work tracking:

```bash
python manage.py sifo_git_orchestrator init
python manage.py sifo_git_orchestrator check
python manage.py sifo_git_orchestrator status
python manage.py sifo_git_orchestrator sync
python manage.py sifo_git_orchestrator snapshot-primary
python manage.py sifo_git_orchestrator search-context --query "SQLite outbox coding"
```

Work sessions automatically retrieve relevant prior coding notes for their goal. The normal chat and AI Collaborator also receive a small, read-only coding-history context when the request is clearly about code. Completing a work session automatically scans Git's working tree and captures real changed files (bounded snapshots); no permanent watcher or unbounded background worker is created.

- `main.sqlite3`: primary idempotent event ledger and latest entity pointers.
- `coding.sqlite3`: coding notes and a transactional outbox; Markdown notes are committed to the local `vaults/coding-notes` Git repository.
- `working.sqlite3`: actual local work sessions, changed-file fingerprints and test outcomes. Source code stays in the real project working tree.

The three runtime databases are ignored by Git. Outbox delivery is replay-safe; connections are short-lived and closed after each operation. See [the full architecture and commands](docs/THREE-STORE-ORCHESTRATOR.md).
