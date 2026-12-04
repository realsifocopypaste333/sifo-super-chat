# 🦉 SIFO Super Chat

> **Panduan pengguna:** lihat [HELP.md](HELP.md), [UI/UX guide](docs/UI-UX-GUIDE.md), [Provider configuration](docs/PROVIDER-CONFIGURATION.md) dan [Release checklist](docs/RELEASE-CHECKLIST.md). **LAN multi-user:** Installer kini mendukung Gunicorn, login per akun, pengelolaan akun melalui Django Admin, dan pembatasan operasi administrator. Baca [LAN-MULTIUSER.md](LAN-MULTIUSER.md) dan [SECURITY.md](SECURITY.md) sebelum membuka akses jaringan. Data pengetahuan dan berkas saat ini masih berupa ruang kerja bersama, belum terisolasi per pengguna.

## Git + SQLite Unified Orchestrator (perbaikan)

Dokumentasi operasional lengkap ada di [`ORCHESTRATOR.md`](ORCHESTRATOR.md). Setelah instalasi dan Ollama embedding siap, jalankan:

```bash
python manage.py sifo_orchestrator check
python manage.py sifo_orchestrator sync
python manage.py sifo_orchestrator status
```

Snapshot database lengkap disimpan di `vaults/core-brain/brain.sqlite3` dan dicatat ke Git lokal. Untuk membangun ulang indeks FTS5/vector setelah sinkronisasi:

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

Catatan: hentikan web worker sebelum restore agar tidak ada request yang menulis ke database selama pemulihan.  Git lokal bukan backup off-site. Backup seluruh direktori `vaults/` atau push repository vault ke remote privat secara terpisah. Instalasi manual harus mengisi `LITELLM_API_KEY` di `.env`; installer otomatis membuat key privat dan mengonfigurasi `sifo-litellm.service`.


**Self-Improving Local-First Super Chat** — a local AI platform: multi-AI debates, karaoke TTS subtitles, offline STT, agent skills with Git+SQLite orchestration, a GNU/Linux terminal, file management, a self-evolving mind map, and a responsive dark/light web UI with Indonesian/English voice input and speech output.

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
10. [Multi-AI debate / Debat multi-AI](#10-multi-ai-debate--debat-multi-ai)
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

---

# PART A — ENGLISH

## 1. What is SIFO Super Chat? / Apa itu SIFO Super Chat?

SIFO Super Chat is a **local-first AI platform** that runs on your own GNU/Linux machine. It combines:

- an **Ollama**-powered chat assistant with long-term memory (SQLite + sqlite-vec) and web search,
- **multi-AI debates** where several models argue a topic and the conclusions are saved as new knowledge,
- **offline-capable voice** (when local models are installed): speech-to-text (faster-whisper) and text-to-speech (Piper) in **Indonesian and English**, with a **karaoke-style subtitle player**,
- an **agent-style skill engine** stored in Git and SQLite with pipeline orchestration,
- a **GNU/Linux terminal** inside the web UI,
- versioned **file management**, and a **self-evolving mind map** of everything it learns.

Knowledge updates are committed to **Git repositories** (`vaults/`) and indexed in **SQLite**. This does not mean every chat transcript is retained: chat history currently lives in browser memory for the active page session.

## 2. Features / Fitur

| Area | Capabilities |
|------|--------------|
| 💬 Chat | Multi-provider (Ollama, LiteLLM proxy, OpenAI, Anthropic, Gemini, Groq, DeepSeek, OpenRouter, Mistral, Together, one custom OpenAI-compatible endpoint), in-page multi-turn context, automatic web search tool, self-learning to SQLite+Git |
| 🤝 Debat AI | 2–N models debate in rounds, live progress, transcript → Git, synthesis → memory + Mind Map |
| 🎧 Voice | Offline STT (mic button), offline TTS with **karaoke subtitles** (play/pause/stop, per-segment highlighting) |
| 🧩 Skills | 4 skill types (shell/python/prompt/pipeline), Git-versioned JSON files, run history in SQLite, example skills |
| ⌨️ Terminal | Real GNU/Linux commands from the browser, restricted single-command allowlist |
| 📁 Files | File picker upload, text preview and download, up to 200 MB default, auto Git commit |
| 🗺️ Mind Map | Knowledge concepts and relation data; current page renders a concept list and relation count (spatial graph UI is pending) |
| 🎨 UI | Responsive sidebar workspace, **dark/light theme**, accent colors, compact/comfortable density, sidebar layout and reduced-motion preferences; UI copy is primarily Indonesian |
| ⚙️ Ops | One-command installer for all major distros, systemd services, Ollama override tuned for low-RAM iGPU machines |

## 3. Architecture / Arsitektur

```
Browser (Indonesian UI, dark/light, responsive layout)
   │  http://127.0.0.1:7779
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

- **GNU/Linux** (Debian/Ubuntu, Fedora/RHEL, Arch, openSUSE, Alpine — installer auto-detects)
- **Python 3.10+**, **Git**, **curl** (installer installs these)
- **Ollama** (installer installs it) — for local LLMs and the `nomic-embed-text` embedding model
- RAM: ≥ 4 GB works with the recommended 1–2 GB models; disk: ~3 GB for voice models + DB, plus your LLMs
- **Optional**: a GPU/iGPU (Ollama override enables Vulkan) — CPU-only works fine
- **Optional API keys** for cloud brains (OpenAI/Anthropic/Gemini/Groq/DeepSeek/OpenRouter/Mistral/Together) — the system is fully usable with Ollama only
- A modern browser (Chrome/Firefox/Edge). Mic access requires `localhost` or HTTPS — `127.0.0.1` is fine.

## 5. Quick install (automatic) / Instalasi cepat (otomatis)

```bash
git clone --branch ultimate-foundation --single-branch https://github.com/realsifocopypaste333/sifo-super-chat.git sifo-super-chat
cd sifo-super-chat
sudo bash install.sh
```

This repository branch is an active development branch; validate the release checklist before production use. The installer: detects your package manager → installs python3/git/curl → installs Ollama if missing → writes the **Ollama systemd override** (VULKAN, flash-attention, 256k context, memory guards) → creates the venv + Python deps → pulls the recommended Ollama models → downloads offline voice models (Piper ID/EN + Whisper small) → installs LiteLLM → creates and starts **`sifo-super-chat.service` (port 7779)** and **`sifo-litellm.service` (port 4000)** → runs migrations and seeds example skills.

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
| `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `DEEPSEEK_API_KEY`, `OPENROUTER_API_KEY`, `MISTRAL_API_KEY`, `TOGETHER_API_KEY` | Cloud brains; at least one only if you don't use Ollama |
| `LITELLM_URL` | LiteLLM proxy base URL (default `http://127.0.0.1:4000/v1`) |
| `CLI_MODE` | `off` \| `restricted` (default; allowlist perintah baca yang aman) \| `open` |
| `CLI_TIMEOUT` | Terminal command timeout seconds (default 60) |
| `MAX_UPLOAD_MB` | Upload size limit (default 200) |
| `DJANGO_SECRET_KEY` | Persistent Django secret; set a long random value for deployments |
| `DJANGO_DEBUG` | `0` by default; set `1` only for local development |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated host allowlist (default localhost) |
| `SIFO_HTTPS_COOKIES` | Set `1` behind HTTPS to mark session and CSRF cookies Secure |
| `SIFO_TRUST_PROXY_HTTPS` | Set `1` only behind a trusted proxy that overwrites `X-Forwarded-Proto` |
| `OLLAMA_URL`, `EMBED_MODEL` | Ollama address / embedding model |

**In-UI settings**: the model dropdown switches the globally active provider/model; the top language selector chooses the language used for voice dictation and karaoke TTS (it does not translate the interface); the theme button switches dark/light. Theme, accent, density, sidebar and motion preferences persist in the current browser. The interface copy is primarily Indonesian; a complete EN/ID interface translation is not implemented.

## 8. Usage guide / Panduan penggunaan

The current workspace has ten destinations in the sidebar:

1. **Chat AI** — send text or one file with a request; conversation context is held in browser memory for the current page session. It is not a saved per-user conversation archive yet. Voice dictation uses the browser microphone and the configured STT service; answer playback can use karaoke TTS.
2. **Overview** — shows knowledge counters, active provider and recent Git activity.
3. **Mind Map** — currently presents a list of returned concepts and relation counts; a spatial interactive graph is not yet implemented in this page.
4. **Debat Multi-AI** — choose at least two available models, set rounds, watch progress and open archived transcripts.
5. **Agent Skills** — list and run available skills. Skill editing/authoring is not yet exposed as a complete visual editor.
6. **Knowledge & Files** — list, upload, preview and download shared files.
7. **Terminal** — staff-only command surface, governed by \`CLI_MODE\`; keep it restricted.
8. **Ollama Model Center** — inspect, pull, choose and delete local Ollama models (privileged actions are staff-only).
9. **Voice Studio** — check voice service status and generate/play TTS audio.

The top bar language control selects **voice/dictation language (ID/EN)**, not interface translation. Use the UI Customizer for dark/light theme, accent color, density, sidebar width and reduced motion. Preferences are stored in the current browser, not in the user account.
## 9. Voice: STT, TTS, Karaoke / Suara

- **STT (offline)** — click 🎤, speak, stop; the recording is transcribed by faster-whisper (Indonesian/English) and sent as your message. Works fully offline.
- **TTS (offline)** — click 🔊 on any AI answer. The text is split into karaoke segments, synthesized per segment with Piper, merged into one WAV, and played with a **subtitle box**: the active segment glows, finished ones turn white, auto-scroll follows the audio, with **▶ play / ⏸ pause / ⏹ stop** controls.
- **Models** live in `models/` (gitignored). Remove them and the voice endpoints answer with clear "model missing" messages instead of crashing.

## 10. Multi-AI debate / Debat multi-AI

**EN**: Open 🤝 Debat AI → write a topic → select 2+ brains → set rounds (1–3) → 🚀. Each brain sees the full transcript and must respond to the others by name. Progress streams live. When finished: the full transcript is committed to `vaults/debat/` (Git), the final synthesis is learned into SQLite + Mind Map, and the debate is archived in the `debat` table.

**ID**: Buka 🤝 Debat AI → tulis topik → pilih 2+ otak → atur ronde (1–3) → 🚀. Setiap otak melihat seluruh transkrip dan wajib menanggapi otak lain dengan menyebut nama. Progres mengalir langsung. Saat selesai: transkrip penuh di-commit ke `vaults/debat/` (Git), sintesis akhir dipelajari ke SQLite + Mind Map, dan debat diarsipkan di tabel `debat`.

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

## 12. CLI terminal / Terminal

**EN** — real commands, output is shown when the command finishes, every invocation logged. Default `CLI_MODE=restricted` allows only a small read-oriented command allowlist; shell expansion, redirection, arbitrary commands and Python skills are blocked. `CLI_MODE=open` enables arbitrary executable/Python execution without the allowlist (still without shell operators); it is dangerous. Use `off` to disable the terminal.
**ID** — perintah sungguhan, output ditampilkan setelah perintah selesai, setiap eksekusi dicatat. Default `CLI_MODE=restricted` hanya mengizinkan daftar kecil perintah baca; ekspansi shell, redirection, perintah arbitrer, dan skill Python diblokir. `CLI_MODE=open` mengaktifkan perintah arbitrer/Python tanpa allowlist (operator shell tetap diblokir) dan berbahaya; gunakan `off` untuk mematikan terminal.

## 13. Files / Berkas

**EN** — choose a file to upload up to `MAX_UPLOAD_MB` (200 MB default). The current UI lists, text-previews and downloads shared files stored under `vaults/berkas/` with automatic Git commits; drag-and-drop and delete controls are not currently exposed in this page.
**ID** — seret-letakkan (atau klik) untuk mengunggah berkas apa pun hingga `MAX_UPLOAD_MB` (default 200 MB). Berkas disimpan di repo Git `vaults/berkas/` dengan commit otomatis, diindeks SQLite, bisa dipratinjau (teks), diunduh, dan dihapus.

## 14. Ollama & LiteLLM services / Layanan

The installer writes exactly this Ollama override (tuned for 4 GB-class iGPU machines):
`OLLAMA_HOST=127.0.0.1:11434`, `OLLAMA_VULKAN=1`, `OLLAMA_IGPU_ENABLE=1`, `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q4_0`, `OLLAMA_CONTEXT_LENGTH=262144`, `OLLAMA_MAX_LOADED_MODELS=1`, `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_KEEP_ALIVE=-1`, `OLLAMA_LOAD_TIMEOUT=5m`, plus kernel memory guards (`MemoryHigh=3300M`, `MemoryMax=6500M`, `MemorySwapMax=6144M`, `OOMScoreAdjust=500`) — file: `/etc/systemd/system/ollama.service.d/override.conf`.

`deploy/litellm_config.yaml` defines the aliases `lfm3-agent`, `lfm3-code`, `lfm3-fast`, `lfm3-nothink`, `granite-agent`, `qwen-agent`, `ministral-agent` with a **full sequential failover chain** between them.

## 15. Troubleshooting / Pemecahan masalah

| Symptom | Fix / Solusi |
|---------|--------------|
| "Ollama offline" / chat fails | `systemctl status ollama`; `ollama list`; ensure at least one model is pulled |
| TTS says model missing | re-run the voice-model download (section 6 step 4) |
| STT says model missing | `models/faster-whisper-small/model.bin` missing — re-download |
| Mic not working | allow microphone for `127.0.0.1` in browser settings; use a Chromium/Firefox recent build |
| CLI blocked | expected in `restricted` mode — see section 12 |
| Port 7779 busy | `sudo ss -ltnp \| grep 7779`; change `PORT_WEB` in `install.sh` |
| Skills missing after DB reset | click "Sync dari Git" — the repo is the source of truth |
| Import error `sqlite_vec` | ensure venv is active: `source venv/bin/activate` |

## 16. Security & privacy / Keamanan & privasi

The Django web UI requires login. The installer binds Gunicorn to `0.0.0.0:7779` for LAN access; Ollama and LiteLLM must remain on loopback. Knowledge data, uploads and provider/model selection are shared by all accounts; chat transcripts are not stored as private per-user archives. Use a trusted network only, keep `CLI_MODE=restricted`, and place an HTTPS reverse proxy in front before using untrusted Wi-Fi or internet access. Set `SIFO_HTTPS_COOKIES=1` and `SIFO_TRUST_PROXY_HTTPS=1` only when a trusted proxy overwrites `X-Forwarded-Proto`; see [Nginx example](docs/nginx-https-example.conf). Cloud providers receive the text sent to them. Voice is offline-capable only when required models and dependencies are installed locally.

## 17. License / Lisensi

**EN** — Documentation, comments, and UI texts: **CC BY-SA 4.0** ([LICENSE.md](LICENSE.md)). Every bundled third-party component keeps its own license — full list in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md). Note especially: **piper-tts = GPL-3.0-or-later** and **PyAV = LGPL-2.1-or-later**.
**ID** — Dokumentasi, komentar, dan teks UI: **CC BY-SA 4.0** ([LICENSE.md](LICENSE.md)). Setiap komponen pihak ketiga mempertahankan lisensinya masing-masing — daftar lengkap di [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md). Perhatikan khususnya: **piper-tts = GPL-3.0-or-later** dan **PyAV = LGPL-2.1-or-later**.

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
| `sifo-laptop-4gb` | 4 GB RAM laptop with VULKAN iGPU: VULKAN=1, flash-attention, context 262144, systemd memory guards (MemoryHigh 3300M / MemoryMax 6500M / SwapMax 6144M / OOM 500), 7 LiteLLM models + full failover chain. / Laptop RAM 4 GB dengan iGPU VULKAN: VULKAN=1, flash-attention, context 262144, guard memori systemd, 7 model LiteLLM + rantai failover penuh. |
| `sifo-default` | Generic GPU or CPU-only: no VULKAN/memory guards, context 32768, same LiteLLM models. / GPU umum atau hanya CPU: tanpa VULKAN/guard memori, context 32768, model LiteLLM sama. |

**EN** — `install.sh` uses the same tool: it first checks your existing configuration, asks `SAFE` (default) vs `PROFILE`, and always backs up before writing. Backups live in `backup/<timestamp>/` with a `manifest.json` (paths + SHA-256), so you can verify and restore exactly.
**ID** — `install.sh` memakai alat yang sama: dia cek dulu konfigurasi yang sudah ada, menanyakan `AMAN` (default) vs `PROFIL`, dan selalu backup sebelum menulis. Backup tersimpan di `backup/<timestamp>/` lengkap dengan `manifest.json` (jalur + SHA-256), jadi kamu bisa memverifikasi dan mengembalikannya persis.

## 19. Service lifecycle, desktop shortcuts & uninstaller / Siklus layanan, shortcut desktop & uninstaller

**EN** — Version 7 adds full service lifecycle control, all bilingual (ID/EN) with animated spinners and progress bars:

- **Animated bilingual installer** — `bash install.sh` starts by asking your language (`[1] Bahasa Indonesia` / `[2] English`, or force it with `SIFO_LANG=en bash install.sh`), then shows an ASCII banner, spinners, and a `[####----]` progress bar while detailed output goes to `install.log`.
- **`sifo-ctl.sh` service control** — `start | stop | restart | status | foreground | open`. Golden rule: `stop` only stops services **launched by SIFO itself** (flagged in `run/*.kita`); an Ollama owned by systemd or started by you is **never touched**.
- **"Close web = everything stops"** — three ways:
  1. `bash sifo-ctl.sh foreground` — web runs in front; the moment it exits (Ctrl+C), LiteLLM and SIFO-launched Ollama stop with it;
  2. the **⏻ button** in the web UI header calls `POST /api/shutdown/`, which runs `sifo-ctl.sh stop` and then kills the web server (the endpoint only works when `SIFO_ALLOW_SHUTDOWN=1`, set by `sifo-ctl.sh` and the systemd units — safe by default);
  3. the systemd web unit uses `--noreload` + `ExecStop=sifo-ctl.sh stop-deps` so stopping the web service takes the other services down with it.
- **Desktop shortcuts** — `bash sifo-desktop.sh` installs a freedesktop-standard menu entry (`~/.local/share/applications/sifo-super-chat.desktop`) plus a gradient SVG icon and PNGs 16–256 px. Works on **KDE Plasma, GNOME, MATE, Cinnamon, XFCE, LXQt, Budgie**. Includes desktop actions **Stop All Services** and **Service Status**. Remove with `--remove`, check with `--status`.
- **Safe uninstaller** — `bash uninstaller.sh` (or `--ya` for non-interactive) removes **only SIFO**: the two `sifo-*.service` units, the desktop shortcut + icons, and (last step, with confirmation) the project folder. **Ollama and LiteLLM are never uninstalled** — the script only prints manual removal hints without running them.

```bash
bash install.sh                    # bilingual, animated, logs to install.log
bash sifo-ctl.sh start|stop|restart|status|foreground|open
bash sifo-desktop.sh               # install shortcut (--remove / --status)
bash uninstaller.sh [--ya]         # remove SIFO only, keep Ollama & LiteLLM
```

**ID** — Versi 7 menambahkan kendali siklus layanan penuh, semuanya dua bahasa (ID/EN) dengan spinner dan progress bar beranimasi:

- **Installer dua bahasa beranimasi** — `bash install.sh` di awal menanyakan bahasamu (`[1] Bahasa Indonesia` / `[2] English`, atau paksa dengan `SIFO_LANG=en bash install.sh`), lalu menampilkan banner ASCII, spinner, dan progress bar `[####----]`, sementara output detail masuk ke `install.log`.
- **Kendali layanan `sifo-ctl.sh`** — `start | stop | restart | status | foreground | open`. Aturan emas: `stop` hanya menghentikan layanan yang **diluncurkan SIFO sendiri** (ditandai `run/*.kita`); Ollama milik systemd atau yang kamu nyalakan sendiri **tidak pernah disentuh**.
- **"Web ditutup = semua mati"** — tiga cara:
  1. `bash sifo-ctl.sh foreground` — web jalan di depan; begitu keluar (Ctrl+C), LiteLLM dan Ollama milik SIFO ikut mati;
  2. **tombol ⏻** di header web UI memanggil `POST /api/shutdown/`, yang menjalankan `sifo-ctl.sh stop` lalu mematikan server web (endpoint hanya aktif saat `SIFO_ALLOW_SHUTDOWN=1`, di-set oleh `sifo-ctl.sh` dan unit systemd — aman secara default);
  3. unit systemd web memakai `--noreload` + `ExecStop=sifo-ctl.sh stop-deps`, jadi menghentikan layanan web ikut menghentikan layanan lain.
- **Shortcut desktop** — `bash sifo-desktop.sh` memasang entri menu standar freedesktop (`~/.local/share/applications/sifo-super-chat.desktop`) plus ikon SVG gradien dan PNG 16–256 px. Jalan di **KDE Plasma, GNOME, MATE, Cinnamon, XFCE, LXQt, Budgie**. Termasuk aksi desktop **Matikan Semua Layanan** dan **Status Layanan**. Hapus dengan `--remove`, cek dengan `--status`.
- **Uninstaller aman** — `bash uninstaller.sh` (atau `--ya` untuk non-interaktif) menghapus **hanya SIFO**: dua unit `sifo-*.service`, shortcut desktop + ikon, dan (langkah terakhir, dengan konfirmasi) folder proyek. **Ollama dan LiteLLM tidak pernah dicopot** — skrip hanya mencetak petunjuk penghapusan manual tanpa menjalankannya.

---

# PART B — BAHASA INDONESIA

## 1. Apa itu SIFO Super Chat?

SIFO Super Chat adalah **platform AI yang berjalan sepenuhnya di mesin lokal (lokal-first)** milikmu sendiri di GNU/Linux. Gabungan dari:

- asisten chat berbasis **Ollama** dengan memori jangka panjang (SQLite + sqlite-vec) dan pencarian web,
- **debat multi-AI** — beberapa model berdebat satu topik, kesimpulannya disimpan sebagai pengetahuan baru,
- **suara yang dapat berjalan offline jika model lokal tersedia**: speech-to-text (faster-whisper) dan text-to-speech (Piper) dalam **bahasa Indonesia dan Inggris**, lengkap dengan **pemutar subtitle gaya karaoke**,
- **mesin skill bergaya agen** yang tersimpan di Git dan SQLite dengan orkestrasi pipeline,
- **terminal GNU/Linux** di dalam web UI,
- **manajemen berkas** berversi, dan **peta pikiran (mind map) yang berkembang sendiri** dari semua yang dipelajari.

Semua yang dipelajari di-commit ke **repositori Git** (`vaults/`) dan diindeks di **SQLite** — sistem benar-benar makin pintar seiring waktu, dan setiap perubahan bisa dilacak.

## 2. Fitur

| Area | Kemampuan |
|------|-----------|
| 💬 Chat | Multi-provider (Ollama, proxy LiteLLM, OpenAI, Anthropic, Gemini, Groq, DeepSeek, OpenRouter, Mistral, Together, satu endpoint OpenAI-compatible custom), konteks multi-giliran selama sesi halaman, alat pencarian web otomatis, self-learning ke SQLite+Git |
| 🤝 Debat AI | 2–N model berdebat per ronde, progres langsung, transkrip → Git, sintesis → memori + Mind Map |
| 🎧 Suara | STT offline (tombol mikrofon), TTS offline dengan **subtitle karaoke** (play/pause/stop, sorot per segmen) |
| 🧩 Skill | 4 tipe skill (shell/python/prompt/pipeline), file JSON berversi Git, riwayat eksekusi di SQLite, skill contoh |
| ⌨️ Terminal | Perintah GNU/Linux sungguhan dari browser, pengaman perintah destruktif (mode restricted) |
| 📁 Berkas | Pilih berkas untuk unggah, pratinjau teks dan unduh; default hingga 200 MB, commit Git otomatis |
| 🗺️ Mind Map | Data konsep dan relasi pengetahuan; halaman saat ini menampilkan daftar konsep dan jumlah relasi (graf spasial interaktif masih direncanakan) |
| 🎨 UI | Workspace sidebar responsif, **tema gelap/terang**, warna aksen, kepadatan, tata letak sidebar, dan pengurangan animasi; teks UI terutama berbahasa Indonesia |
| ⚙️ Operasional | Installer satu perintah untuk semua distro utama, layanan systemd, override Ollama untuk mesin iGPU RAM kecil |

## 3. Arsitektur

(Sama seperti bagian EN — diagram di atas berlaku untuk kedua bahasa.)
File inti: `services.py` (chat + memori + belajar), `providers.py` (router LLM), `debat.py` (orkestrator debat), `skills.py` (mesin skill + CLI), `media.py` (TTS/STT/berkas), `views.py` (REST API).

## 4. Kebutuhan

- **GNU/Linux** (Debian/Ubuntu, Fedora/RHEL, Arch, openSUSE, Alpine — terdeteksi otomatis)
- **Python 3.10+**, **Git**, **curl** (dipasang oleh installer)
- **Ollama** (dipasang installer) — untuk LLM lokal dan model embedding `nomic-embed-text`
- RAM: ≥ 4 GB cukup untuk model 1–2 GB yang direkomendasikan; disk: ~3 GB untuk model suara + DB, ditambah LLM-mu
- **Opsional**: GPU/iGPU (override Ollama mengaktifkan Vulkan) — tanpa GPU pun jalan mulus di CPU
- **Opsional API key** untuk otak cloud — sistem tetap bisa dipakai penuh hanya dengan Ollama
- Browser modern. Akses mikrofon butuh `localhost` atau HTTPS — `127.0.0.1` sudah cukup.

## 5. Instalasi cepat (otomatis)

```bash
git clone --branch ultimate-foundation --single-branch https://github.com/realsifocopypaste333/sifo-super-chat.git sifo-super-chat
cd sifo-super-chat
sudo bash install.sh
```

Branch ini masih jalur pengembangan; selesaikan checklist verifikasi sebelum penggunaan produksi. Installer akan: mendeteksi manajer paket → pasang python3/git/curl → pasang Ollama bila belum ada → menulis **override systemd Ollama** (VULKAN, flash-attention, konteks 256k, pengaman memori) → membuat venv + pustaka Python → menarik model Ollama rekomendasi → mengunduh model suara offline (Piper ID/EN + Whisper small) → memasang LiteLLM → membuat dan menyalakan **`sifo-super-chat.service` (port 7779)** dan **`sifo-litellm.service` (port 4000)** → migrasi database + skill contoh.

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
| `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `DEEPSEEK_API_KEY`, `OPENROUTER_API_KEY`, `MISTRAL_API_KEY`, `TOGETHER_API_KEY` | Otak cloud; isi minimal satu hanya jika tidak pakai Ollama |
| `LITELLM_URL` | Alamat proxy LiteLLM (default `http://127.0.0.1:4000/v1`) |
| `CLI_MODE` | `off` \| `restricted` (default; hanya allowlist perintah baca yang aman) \| `open` |
| `CLI_TIMEOUT` | Batas waktu perintah terminal detik (default 60) |
| `MAX_UPLOAD_MB` | Batas ukuran unggahan (default 200) |
| `DJANGO_SECRET_KEY` | Secret Django permanen; isi nilai acak panjang untuk deployment |
| `DJANGO_DEBUG` | Default `0`; aktifkan `1` hanya untuk pengembangan lokal |
| `DJANGO_ALLOWED_HOSTS` | Daftar host dipisahkan koma (default localhost) |
| `OLLAMA_URL`, `EMBED_MODEL` | Alamat Ollama / model embedding |

**Pengaturan di UI**: dropdown model mengubah provider/model aktif secara global; dropdown bahasa atas memilih bahasa dikte dan TTS karaoke (bukan bahasa antarmuka); tombol tema mengubah mode gelap/terang. Tema, aksen, kepadatan, sidebar, dan preferensi motion tersimpan di browser ini. Antarmuka saat ini terutama berbahasa Indonesia; terjemahan EN/ID penuh belum tersedia.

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

Pemilih ID/EN pada top bar mengatur **bahasa suara/dikte**, bukan terjemahan UI. UI Customizer mengatur tema gelap/terang, warna aksen, kepadatan, lebar sidebar, dan reduced motion. Preferensi tersimpan di browser saat ini, bukan di akun pengguna.

## 9. Suara: STT, TTS, Karaoke

- **STT (offline-capable)** — klik 🎤, bicara, berhenti; rekaman ditranskripsi faster-whisper (Indonesia/Inggris) dan dikirim sebagai pesanmu. Memerlukan model lokal dan dependensi terpasang.
- **TTS (offline-capable)** — klik 🔊 pada jawaban AI; memerlukan model lokal dan dependensi terpasang. Teks dipecah jadi segmen karaoke, disintesis per segmen dengan Piper, digabung jadi satu WAV, lalu diputar dengan **kotak subtitle**: segmen aktif menyala, yang selesai memutih, auto-scroll mengikuti audio, dengan tombol **▶ play / ⏸ pause / ⏹ stop**.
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

Profil terpilih menulis override Ollama ke `/etc/systemd/system/ollama.service.d/override.conf`. Kedua profil mengikat Ollama ke `127.0.0.1:11434`; `sifo-default` mematikan Vulkan dan memakai context 32768, sedangkan `sifo-laptop-4gb` mengaktifkan Vulkan, context 262144, serta pengaman memori systemd. Periksa JSON profil sebelum menerapkannya.

`deploy/litellm_config.yaml` mendefinisikan alias `lfm3-agent`, `lfm3-code`, `lfm3-fast`, `lfm3-nothink`, `granite-agent`, `qwen-agent`, `ministral-agent` dengan **rantai failover berurutan penuh** di antara mereka.

## 15. Pemecahan masalah

| Gejala | Solusi |
|--------|--------|
| "Ollama offline" / chat gagal | `systemctl status ollama`; `ollama list`; pastikan minimal satu model sudah ditarik |
| TTS bilang model belum ada | jalankan ulang unduhan model suara (bagian 6 langkah 4) |
| STT bilang model belum ada | `models/faster-whisper-small/model.bin` hilang — unduh ulang |
| Mikrofon tidak jalan | izinkan mikrofon untuk `127.0.0.1` di pengaturan browser; pakai versi terbaru |
| CLI diblokir | wajar di mode `restricted` — lihat bagian 12 |
| Port 7779 terpakai | `sudo ss -ltnp \| grep 7779`; ubah `PORT_WEB` di `install.sh` |
| Skill hilang setelah DB direset | klik "Sync dari Git" — repo adalah sumber kebenaran |
| Error `sqlite_vec` | pastikan venv aktif: `source venv/bin/activate` |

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
- `sifo-laptop-4gb` — laptop RAM 4 GB + iGPU VULKAN: VULKAN=1, flash-attention, context 262144, guard memori systemd (MemoryHigh 3300M / MemoryMax 6500M / SwapMax 6144M / OOM 500), 7 model LiteLLM + rantai failover penuh.
- `sifo-default` — GPU umum atau hanya CPU: tanpa VULKAN/guard memori, context 32768, model LiteLLM sama.

`install.sh` memakai alat yang sama: dia cek dulu konfigurasi yang sudah ada, menanyakan `AMAN` (default) vs `PROFIL`, dan selalu backup sebelum menulis. Backup tersimpan di `backup/<timestamp>/` lengkap dengan `manifest.json` (jalur + SHA-256) — verifikasi dan restore persis kapan saja.

## 19. Siklus layanan, shortcut desktop & uninstaller

Lihat **bagian 19 di PART A (English)** di atas — isinya sama persis, dan semua skrip v7 (`install.sh`, `sifo-ctl.sh`, `sifo-desktop.sh`, `uninstaller.sh`) otomatis dua bahasa: ikuti bahasa yang kamu pilih di awal installer, atau paksa dengan `SIFO_LANG=id` / `SIFO_LANG=en`.

Ringkasan cepat:

```bash
bash install.sh                    # pilih bahasa di awal, penuh animasi, log ke install.log
bash sifo-ctl.sh start|stop|restart|status|foreground|open
bash sifo-ctl.sh foreground        # web ditutup (Ctrl+C) -> SEMUA layanan ikut mati
bash sifo-desktop.sh               # pasang shortcut menu aplikasi (--remove / --status)
bash uninstaller.sh [--ya]         # copot HANYA SIFO — Ollama & LiteLLM tetap aman
```

- Tombol **⏻** di header web UI mematikan semua layanan SIFO (hanya aktif saat web diluncurkan `sifo-ctl.sh`/systemd).
- `sifo-ctl.sh stop` **tidak pernah** menghentikan Ollama milik systemd/kamu — hanya yang diluncurkan SIFO sendiri.
- Shortcut "SIFO Super Chat" muncul di menu aplikasi KDE Plasma, GNOME, MATE, Cinnamon, XFCE, LXQt, dan Budgie, lengkap dengan aksi **Matikan Semua Layanan** dan **Status Layanan**.
- `uninstaller.sh` menghapus unit `sifo-super-chat.service` & `sifo-litellm.service`, shortcut + ikon, lalu (setelah konfirmasi) folder proyek. Ollama & LiteLLM tidak disentuh sama sekali.


## 20. Menambahkan AI API lain dari Web UI

Buka **Pengaturan → Hubungkan AI API lain** (khusus administrator). Hanya **satu endpoint custom aktif** yang dapat dikonfigurasi saat ini; katalog multi-endpoint, pengeditan/hapus banyak koneksi, dan fallback lintas custom provider belum tersedia. SIFO mendukung endpoint **OpenAI Chat Completions-compatible**, sehingga dapat dipakai dengan layanan seperti vLLM, LM Studio, llama.cpp server, LocalAI, gateway internal, dan layanan hosted yang menyediakan format API tersebut.

1. Isi nama layanan untuk label di UI.
2. Masukkan Base URL, misalnya `https://api.example.com/v1` atau `http://127.0.0.1:1234/v1`.
3. Masukkan Model ID persis seperti yang dikenali server.
4. Masukkan API key jika diperlukan. Kosongkan untuk mempertahankan key yang sudah tersimpan atau untuk server lokal tanpa autentikasi.
5. Klik **Simpan & aktifkan API**, lalu **Tes koneksi**. Tes mengirim satu prompt sangat singkat ke model yang dipilih.

API key disimpan di file `.env` dengan izin `0600`; endpoint GET tidak pernah mengembalikan key. Gunakan HTTPS untuk endpoint publik. HTTP hanya diizinkan untuk localhost atau alamat IP private/loopback. Endpoint harus mendukung `POST /chat/completions`; protokol native yang tidak kompatibel dengan OpenAI tidak otomatis didukung oleh konfigurasi custom ini. Provider bawaan Anthropic dan Gemini tetap menggunakan adapter native masing-masing.
