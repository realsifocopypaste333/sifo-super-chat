# SIFO Super Chat — Help / Panduan Pengguna

> Documentation and UI text: CC BY-SA 4.0. Third-party components keep their own licenses; see [LICENSE.md](LICENSE.md) and [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

This guide covers the current React workspace shell and the Django-backed legacy feature workspace/API. Some controls remain in the embedded legacy page; descriptions identify current behavior and do not imply that planned features are already implemented.

## 1. First login

1. Open `http://127.0.0.1:7779` on the server, or `http://SERVER-LAN-IP:7779` from an allowed LAN client.
2. Sign in with the Django account created during installation.
3. Use the top model selector to choose an available provider/model. The active provider/model is global for this SIFO installation.
4. Use the top voice-language selector to choose dictation and karaoke TTS language. Available languages are populated from installed Piper profiles. It does **not** translate the interface.
5. Use the theme button or UI Customizer for visual preferences.

User and staff roles are different. Staff-only controls are hidden or disabled for ordinary users. See [LAN-MULTIUSER.md](LAN-MULTIUSER.md) and [SECURITY.md](SECURITY.md).

## 2. Navigation overview

| Page | What is available now |
|---|---|
| Chat AI | Text prompt, one file attachment, current-page in-memory context, model selector, microphone dictation and karaoke playback |
| Overview | Knowledge counters, active provider and recent Git activity |
| Mind Map | Concept list and relation count; this page is not yet a spatial graph canvas |
| Debat Multi-AI | Choose 2–5 available models, choose 1–3 rounds or Unlimited, stop a live session, watch progress, reopen archived transcripts |
| Agent Skills | Browse and run skills; no complete visual create/edit editor yet |
| Knowledge & Files | List shared files, upload via file picker, text preview and download |
| Terminal | Staff-only terminal surface governed by server-side `CLI_MODE`; keep `restricted` |
| Ollama Model Center | Ollama health/model list, model details, pull, select and delete; privileged actions require staff |
| Voice Studio | Voice-service status and standalone TTS generation/playback |
| Pengaturan | UI preferences, multiple named Custom AI profiles (one active at a time) and Django Admin link |

## 3. Chat

- Type a message and press **Enter** to send.
- Press **Shift+Enter** to add a newline.
- Use the attachment button to select one file to send with a prompt.
- Use the microphone button to start/stop recording; browser microphone permission and a secure context (localhost or HTTPS) are required.
- Use **Dengarkan** on an AI response to generate karaoke-style TTS.
- Chat conversations are saved in the project SQLite database and listed in the chat-history drawer. The history API scopes conversations to the signed-in account; one user cannot open or delete another user's conversation. Knowledge & Files and provider/model settings remain shared workspace resources, not private per-user storage.
- Message content is displayed as text. The source and media renderer handles SIFO's dedicated source/video/audio/image markers; a general-purpose Markdown editor and code highlighter are not shipped in this UI.

### Web research, Wikipedia and source pages

To request direct source retrieval, include both an action and a source term. For example:

- `Search Ayumi Hamasaki on Wikipedia, Fandom/Wikia, and the official website. Show the source pages.`
- `Cari informasi tentang [topik] di Wikipedia, Fandom, dan situs resmi.`
- `Research [topic] on the web; check references and publication dates.`

SIFO runs five complementary searches in parallel (exact subject, English Wikipedia, Fandom/Wikia, Grokipedia, and official sources), then deduplicates and selects up to ten relevant pages. It fetches the selected pages and displays separate source panels. When possible, a temporary 7z archive backs the source previews. A pasted public HTTPS URL can also be used to open a specific page.

**Wikipedia fidelity:** SIFO first tries to retrieve the public article page. If that fails for an English or Indonesian Wikipedia article, it can use the official MediaWiki `action=parse` API as a fallback. That fallback preserves the parsed article structure but is API-rendered HTML, not byte-for-byte original page HTML or the complete Wikipedia site chrome. Other sites may provide only an excerpt or may block retrieval.

This direct route displays source material; it is not an AI-written summary or a guarantee that the sources are correct. Read the linked page, verify the publication/event dates and follow its references. After the source panels appear, ask AI to compare sources, identify disagreements, or summarise the evidence. See [Web Research & Media Search](docs/WEB-RESEARCH-AND-MEDIA.md) for detailed behavior and examples.

### Video, audio and image search

Use explicit natural-language requests in the chat:

- **Video:** `Cari video [subject] [year/event]`. SIFO searches YouTube first and displays official YouTube players. Results are shown in batches of 50, up to a conversation cap of 2,000 cards; use **Previous 50 videos** and **Next 50 videos** to request another page. Invidious/Piped are discovery fallbacks for YouTube IDs only, not replacement players. If the embed is blocked, use **Watch on YouTube** below the player.
- **Audio:** `Cari audio [artist/title]` or `Cari podcast [topic]`. Up to 12 results may be shown from YouTube, Odysee, Bilibili, Vimeo, Dailymotion and PeerTube, depending on availability and supported embeds.
- **Images:** `Cari gambar [subject]` or `Cari foto [subject] [year/event]`. The current chat flow targets 201 validated, unique downloaded images and a verified 7z archive. If fewer than 201 valid images are found, it does not publish a partial collage. Individual images and the archive are temporary server-side copies, cleaned up after about 24 hours.

Use exact names, titles, years, editions and event details to improve relevance. Search results do not prove image reuse rights; check the original owner and license before republishing. These searches require outbound internet access from the SIFO server. Query text and requested URLs are sent to the relevant external search service or website, so do not submit secrets or private information.

## 4. Model Center and AI providers

The model selector changes the globally active provider/model. Ollama models are discovered from the local Ollama service. Cloud providers require a server-side key or a saved Custom AI profile. The Custom AI manager supports up to 100 named profiles, with one profile active globally at a time; profiles can be added, verified, activated and deleted.

### Connect a recognized API key automatically

Open **Pengaturan → Hubungkan Custom AI otomatis** as an administrator, paste the API key, and leave the provider selector on automatic detection when the key format is recognized. SIFO currently recognizes:

- Google AI Studio / Gemini: current keys beginning with `AQ.` and legacy keys beginning with `AIza`.
- Groq: keys beginning with `gsk_`.

SIFO does not trust the prefix alone. It checks the key against that provider's authenticated model catalogue before saving the profile. For other or ambiguous key formats, choose the provider explicitly or use the manual endpoint form.

**Gemini:** SIFO reads `GET /v1beta/models`, checks model metadata and uses Google's native `generateContent` API with `x-goog-api-key` for chat from a saved Gemini profile. The first verification is read-only; it does not send a billable completion. Auto enables only the Gemini models in SIFO's maintained Free Tier allowlist. The API key cannot reveal whether the Google AI Studio project has billing enabled. See Google's [Models API](https://ai.google.dev/api/models) and [pricing](https://ai.google.dev/gemini-api/docs/pricing).

**Groq:** SIFO checks the key using `GET https://api.groq.com/openai/v1/models` with Bearer authentication, then sends chat to Groq's OpenAI-compatible `/chat/completions` endpoint. Auto enables only SIFO's current Free Plan chat allowlist (`openai/gpt-oss-120b`, `openai/gpt-oss-20b`, and `qwen/qwen3.8-27b`). The key cannot reveal the Groq organization's billing plan; Free Plan limits are shared at organization level. See Groq's [API reference](https://console.groq.com/docs/api-reference) and [rate limits](https://console.groq.com/docs/rate-limits).

Choosing **Free** or **Paid** in the tier selector is an explicit administrator confirmation, not automatic billing detection. Confirm the actual project/organization billing status in Google AI Studio or Groq Console before assuming usage is free. Paid usage can incur charges.

### Add a manual OpenAI-compatible endpoint

To configure a generic compatible endpoint, open **Pengaturan → Hubungkan AI API lain** as an administrator:

1. Set a display label.
2. Enter the Base URL, e.g. `https://gateway.example/v1`.
3. Enter the exact model ID expected by the server.
4. Enter an API key if required.
5. Save, verify and activate the profile.

Manual generic endpoints must implement OpenAI Chat Completions at `POST /chat/completions`. Public endpoints require HTTPS; HTTP is allowed only for localhost/private IPs. Gemini auto-detection is a documented exception using Google's native API. Groq uses the OpenAI-compatible chat protocol plus its own authenticated model-list check. The API key is stored server-side in `.env` with permission `0600`; it is not encrypted at rest and is never returned by configuration GET endpoints. See [Provider Configuration](docs/PROVIDER-CONFIGURATION.md).

## 5. Debat Multi-AI

1. Enter any topic or question. The models may branch into related subtopics and should explain how each branch relates to the main topic.
2. Select 2–5 available provider/model participants.
3. Choose **1 ronde**, **2 ronde**, **3 ronde**, or **Unlimited**.
4. Press **Mulai debat**. Each round gives every selected model one speaking turn; each participant receives the previous debate context.
5. Live progress, round number, model responses and learning count appear below the controls.
6. In Unlimited mode, press **Berhenti debat** to request a graceful stop. The current provider or learning request is allowed to finish; after the stop is observed, no new participant, learning or synthesis model request is started. The session is archived with a stop summary. Completed rounds already learned remain in the knowledge base; an incomplete round is retained in the transcript but not sent for learning.
7. Open a session in Riwayat debat to inspect the saved transcript.

**Storage and learning**
- The transcript is written to SQLite after each model response, not only at the end. A server restart therefore does not erase completed turns.
- At the end of each completed round, SIFO sends that round to its self-learning pipeline. Successful extraction/embedding updates the knowledge notes, FTS/vector index and Mind Map. A normally completed debate also offers its final synthesis to learning.
- The Git archive is written under `vaults/debat/`; the core-brain SQLite snapshot is committed after archival.
- Learning is best-effort: if the LLM extraction or embedding service is unavailable, the transcript remains saved but that round may not increase the searchable knowledge base.
- One model failure is recorded and the other models continue. If every model fails in a round, the session ends as failed instead of spinning forever.
- Maximum 3 active sessions and 2–5 participants per session. Unlimited has no automatic round cap; monitor API usage, tokens and local resource consumption.

**Important stop behavior:** Stop is cooperative, not a hard process kill. A model/provider request already in progress cannot be cancelled by this debate control; the stop request is honored as soon as that response returns. The stop API is authenticated and checks session ownership.

## 6. Agent Skills

The page lists installed skills and lets staff run a selected skill with input. The engine supports `shell`, `python`, `prompt` and `pipeline` definitions. The full visual skill authoring/editing interface is not currently implemented, so use the documented Git/SQLite workflow and review [ORCHESTRATOR.md](ORCHESTRATOR.md).

Python skills and `CLI_MODE=open` execute with the operating-system permissions of the SIFO service account; they are not a sandbox. Keep the terminal restricted and only run trusted skill definitions.

### OpenCode Agent Skills

SIFO also discovers OpenCode-compatible `SKILL.md` files for regular chat and AI Collaborator. Supported locations include project `.opencode/skills/<id>/SKILL.md`, `.claude/skills/<id>/SKILL.md`, `.agents/skills/<id>/SKILL.md`, and their global equivalents under the user's home directory. Root-level `<id>.md` files, configured local skill roots, and public HTTP(S) skill catalogues declared in `opencode.json[c]` are also supported. Skill IDs are path-derived and case-sensitive; `name` is only the display label. Relevant skills are loaded on demand, and supporting reference files can be read by the agent. Write `@skill-id` in the latest message to explicitly request a hidden skill or satisfy a configured `ask` rule. OpenCode `deny` rules are respected.

The integration treats skill files as task instructions and reference text. It does not execute scripts bundled with a skill or grant arbitrary shell/Python access. This is separate from the legacy SIFO JSON skill runner described above.

## 7. Knowledge & Files

- Use **Unggah berkas** to select a file.
- The page lists shared files and provides text preview and download actions.
- File content is stored under the Git vault and indexed by the knowledge service.
- The current page does not expose drag-and-drop or a delete button. Destructive file actions remain privileged backend operations.

Files and knowledge are shared across authenticated accounts in this release; they are not private per-user storage.

## 8. Voice

- The top-bar voice-language selector is populated from available Piper profiles and chooses speech language for dictation and karaoke.
- **Voice Studio** reports the voice service status and can generate/play TTS.
- Offline STT/TTS requires the relevant model assets and dependencies to be installed locally.
- Staff users can search the official Piper voice catalog in Voice Studio by name or language and select **Unduh** to download and register the matching ONNX model and `.onnx.json` metadata. This first catalog search/download needs server internet access; installed voices work offline. Trusted local voices can also be registered manually with their matching `.onnx` and `.onnx.json` files. Saving an existing label updates its profile; deleting a profile never deletes model files.
- Built-in Indonesian and English voices cannot be deleted. STT currently has one faster-whisper model; its path, CPU/CUDA device, precision and beam size can be tuned in the server .env using SIFO_WHISPER_MODEL_DIR, SIFO_WHISPER_DEVICE, SIFO_WHISPER_COMPUTE_TYPE and SIFO_WHISPER_BEAM_SIZE. Multiple STT model profiles are not supported yet. Microphone access requires localhost or HTTPS.
- If a voice model is missing, download the optional assets using the installer or follow the setup steps in [README.md](README.md).

## 9. UI Customizer and accessibility

The Customizer supports:

- Dark / Light theme.
- Violet, Blue, Emerald, Rose and Amber accents.
- Comfortable / Compact density.
- Expanded / Collapsed desktop sidebar.
- System motion / Reduced motion.

Preferences are stored in the current browser profile, not in the Django account. The drawer supports Escape to close, focus return and keyboard focus containment. This is an accessibility baseline, not a formal WCAG certification.

## 10. Security and multi-user boundaries

- All web pages and API routes require an authenticated Django session.
- Staff-only operations include provider/model configuration, model pull/delete, skill execution/management, sync, terminal and shutdown.
- The knowledge database, uploaded files, provider/model setting and service resources are shared between accounts.
- The built-in LAN listener uses HTTP. Use only a trusted isolated LAN, or put SIFO behind a trusted HTTPS reverse proxy and firewall direct access to port 7779.
- Keep `DJANGO_DEBUG=0`, `.env` permission `0600`, `CLI_MODE=restricted`, and Ollama/LiteLLM on loopback.

See [SECURITY.md](SECURITY.md), [LAN-MULTIUSER.md](LAN-MULTIUSER.md) and [docs/RELEASE-CHECKLIST.md](docs/RELEASE-CHECKLIST.md).

## 11. Troubleshooting

| Symptom | What to check |
|---|---|
| Login page or HTTP 400 | Check `DJANGO_ALLOWED_HOSTS`, host header and CSRF trusted origins |
| Model list empty | Check `systemctl status ollama`, `ollama list`, and server-side provider keys; for a saved profile, run **Verify** to refresh its authenticated catalogue |
| Provider test fails | Verify Base URL, exact model ID, key, outbound network and the provider's documented API format |
| Gemini key not detected | Current AI Studio keys begin with `AQ.`; legacy keys begin with `AIza`. Keep Provider on Auto or choose Google Gemini explicitly |
| Gemini chat returns HTTP 400 | Read the Google status/message surfaced by SIFO. Check that the exact model ID is present in the key's catalogue, the project/API restrictions permit it, and the model supports the requested feature. HTTP 400 does not automatically mean the key is invalid |
| Gemini returns 401 / 403 | Check the key, Google AI Studio project, Gemini API access, API-key restrictions and project permissions |
| Gemini returns 429 | Check the project's quota/rate limits and retry window. A quota/rate-limit response is not proof that the key is invalid |
| Groq key not detected | Current Groq keys begin with `gsk_`; select Groq explicitly for a non-standard or legacy key format |
| Groq returns 401 / 403 | 401 means Groq rejected the key; 403 usually indicates project, organization-role, permission or model-access restrictions |
| Groq returns 429 | Check the model-specific, organization-level Free/Developer rate limits in Groq Console; a 429 is not an invalid-key verdict |
| Groq Auto shows no selectable chat model | Verify the saved profile and refresh its `/models` catalogue; Auto only selects models in SIFO's current Free Plan chat allowlist |
| Auto shows billing tier unknown | Expected for Gemini project keys and Groq inference keys: neither exposes project/organization billing tier through the key. Confirm it in the provider console |
| A key is recognized but no models appear | Check network access, API restrictions and authenticated model-list permissions; refresh/verify the saved profile |
| Chat returns provider error | Check SIFO, Ollama/LiteLLM and provider logs; use the provider's returned status/message to distinguish invalid key, access denied, model mismatch and rate limiting |
| Direct research does not show source panels | Include a search action (search/check/research/read) and a source term (Wikipedia, web, Fandom, official source, references) |
| Wikipedia is shown as an excerpt | Check the source URL; if page retrieval fails, the MediaWiki API fallback only covers English and Indonesian Wikipedia article URLs |
| YouTube player is unavailable | Use **Watch on YouTube** below the player; the owner or YouTube may restrict embedding or playback |
| Video Previous/Next controls are missing | Previous is hidden on page 1; Next is hidden when fewer than 50 results remain or the conversation limit is reached |
| Audio search returns few results | Try a shorter title/artist query; supported platform indexes and embed permissions vary |
| Image collection does not publish | The chat flow requires 201 validated unique images and a verified 7z; check internet, disk space, 7z, and query specificity. Partial collections are not published |
| Image archive link expired | Search again; temporary media collections are cleaned up after about 24 hours |
| Microphone unavailable | Grant browser microphone permission; use localhost or HTTPS |
| TTS/STT unavailable | Check Voice Studio status and installed model assets |
| File upload rejected | Check `MAX_UPLOAD_MB`, Django request limits and Nginx `client_max_body_size` |
| Terminal says blocked | Expected in `CLI_MODE=restricted`; only allowlisted commands are accepted |

## 12. Developer/API notes

API endpoints require an authenticated session and POST requests require CSRF protection. Use the current route list in [core_project/urls.py](core_project/urls.py) as the source of truth; do not assume older prototype endpoints or UI controls still exist.

Manual generic Custom AI profiles require an OpenAI Chat Completions-compatible endpoint at `POST /chat/completions`. Automatically detected Gemini profiles use Google's native `generateContent` transport; Groq uses OpenAI-compatible chat plus authenticated `GET /models` discovery. Never place provider secrets in browser JavaScript or public source files. See [Provider Configuration](docs/PROVIDER-CONFIGURATION.md).

## 13. Service controls, desktop menu and uninstall

### Desktop menu

The installer adds two application-menu entries for the installing desktop user:

- `super-sifo-chat`: starts SIFO and opens the web dashboard.
- `super-sifo-chat-stop`: stops the allow-listed SIFO and companion systemd units.

Check or remove only the menu entries and icons:

```bash
bash sifo-desktop.sh --status
bash sifo-desktop.sh --remove
```

### Service commands

```bash
bash sifo-ctl.sh start
bash sifo-ctl.sh stop
bash sifo-ctl.sh stop-all
bash sifo-ctl.sh restart-all
bash sifo-ctl.sh status
bash sifo-ctl.sh foreground
bash sifo-ctl.sh open
```

- In the normal/legacy profile, `stop` stops SIFO-launched processes without stopping an independently system-managed Ollama service. In the standalone profile, service controls are scoped to SIFO and its internal Git/SQLite Orchestrator.
- In the normal/legacy profile, `restart-all` runs the complete `stop-all` and verification flow first, then starts the configured local runtime and the SIFO React + PlayCanvas UI. If shutdown is incomplete, restart is aborted. In the standalone profile, it restarts only SIFO and its internal Git/SQLite service; it does not start or stop external runtimes.
- Optional Hermes/WebUI/Bridge/OpenCode services remain manual by installer policy; the isolated `sifo-next.service` rebuild is managed separately. No external software, models or configuration are removed by the standalone lifecycle controls.
- **OpenCode Web:** SIFO starts the installed CLI on `0.0.0.0:49374` and stores server output in `~/.local/state/sifo/opencode-web.log` with permission `0600`. Authentication details depend on the installed OpenCode version; inspect the log and verify authentication before allowing LAN access. Use a firewall/VPN and never expose the port directly to the public internet.
- During installation, after choosing the language, the main menu offers six choices before the main installer changes services or system configuration:
  1. **Install ulang semua / Reinstall all:** install or update SIFO and all supported companion integrations, including Hermes Agent/Gateway, native and modified Hermes WebUI, OpenCode and LAN Bridge.
  2. **Legacy SIFO Core (Ollama + LiteLLM):** the traditional local-runtime profile. This is not the SIFO-only standalone installation; it retains the legacy Ollama/LiteLLM path and its recognized companion-integration cleanup behavior.
  3. **Pilih Instalasi Khusus SIFO Super Chat / SIFO Super Chat Standalone:** opens a submenu. Choose **1. Hanya SIFO Super Chat (Mandiri) / SIFO Super Chat Only (Standalone)** to hand off to `install-sifo-super-chat.sh`, or **2. Kembali / Back** to return to the main menu. The standalone installer runs before the main installer performs host changes. It installs SIFO and its internal Git/SQLite Orchestrator only; it does not install, start, stop, remove, disable or configure existing Ollama, LiteLLM, Hermes, OpenCode or LAN Bridge services.
  4. **Install manual satu per satu / Manual one by one:** ask before each optional companion component; only approved components are installed or updated.
  5. **Sudah ada semua (skip) / Already installed (skip):** keep detected companions without reinstalling and offer/install missing components while updating SIFO core.
  6. **Batal / Cancel:** exit before stopping services or changing the system.
- The main-menu default is **4 (Manual)**. The standalone submenu default is **2 (Back)**, so an explicit selection of **1** is required to launch the SIFO-only installer. The language choice and `--skip-voice` flag are passed to the dedicated installer.
- All main-installer profiles leave companion services stopped by default according to installer policy. The standalone profile is stricter: its installer does not manage those external services at all. User-scope systemd operations in the main installer require the installing desktop user's bus.


### Safe uninstall

Run from the SIFO project directory:

```bash
sudo bash uninstall.sh                 # interactive; keep project and data
sudo bash uninstall.sh --yes           # non-interactive; keep project and data
sudo bash uninstall.sh --help
sudo bash uninstall.sh --purge         # interactive; verified backup, then remove project
sudo bash uninstall.sh --yes --purge   # explicit non-interactive purge
```

`uninstall.sh` is a compatibility wrapper for `uninstaller.sh`.

The default uninstall removes SIFO-owned system services, the SIFO-created LiteLLM user unit when its ownership markers match, SIFO helper binaries and its dedicated sudoers rule, the two desktop menu entries/icons, and SIFO-managed Ollama Vulkan drop-ins (restoring the newest backup when available). It keeps the project folder, `.env`, databases, vaults, voice models, backup files, Ollama/Hermes installations, AI model stores, and unrelated user/system services.

Known companion services may be stopped during removal, but third-party unit files and external software are not deleted merely because their names resemble SIFO dependencies. This avoids destroying a user's independently installed Hermes or Ollama setup.

`--purge` creates a protected archive outside the project folder (default `~/sifo-backups`, override with `SIFO_BACKUP_DIR`), verifies it, and only then removes the project directory. The archive **includes the main `.git` repository and nested vault Git history**. It excludes rebuildable dependency environments, caches, generated frontend/build output and runtime artifacts. Keep a separate copy of anything that must be preserved before using purge.


## 14. React workspace language and header

The React workspace top bar includes an **ID / EN** selector. Choose **ID** for Bahasa Indonesia or **EN** for English. The language dictionary covers the React shell and embedded legacy workspace, including navigation, labels, mixed-language headings, placeholders, tooltips, document titles and accessibility attributes on dynamically rendered controls. Chat/model responses, user-authored text, filenames and external provider content are intentionally not translated. The selector does not change spoken voice or speech-recognition language; configure those separately in Voice Studio.

The header action group is aligned to the right side of the top bar. It contains:

- **ID / EN:** switch the workspace UI language.
- **Local AI Core:** local workspace status label.
- **Chat history:** open or close the chat-history area.
- **Preferences (gear):** open settings and the UI Customizer.
- **Sign out:** end the current authenticated session.

On narrow screens, the center status text may be hidden so the language and action controls remain accessible.

## 15. UI Customizer / Advanced UI

Open **Preferences** from the gear icon, then open **ADVANCED UI / Customizer**. Available appearance controls include:

- Dark or Light theme and preset color themes.
- Cyberpunk color palette and primary/secondary accent colors.
- Compact layout and sidebar width.
- Navigation module visibility and ordering controls.
- 3D scene, particle density, glow and perspective grid settings.
- Glass transparency, scanline intensity and animation/reduced-motion preferences.
- **Global workspace typography:** choose the body/workspace font from the 100-family font catalog or system fonts; choose separate heading and code/terminal monospace fonts; adjust body and heading weight, normal/italic style, workspace and code size, line height, letter spacing and paragraph spacing; preview changes live.
- **Karaoke/TTS typography:** configure its font family, size, weight, line height, letter spacing, panel height, text color and alignment independently from the workspace.
- The prebuild step stores available WOFF2 files in generated frontend assets and serves them from `/static/brain_app/frontend/fonts/tts/`, matching the configured Vite base path. Fonts not cached during an offline build fall back to system fonts; the catalog lists families but does not guarantee that every WOFF2 asset is bundled.

Use **Apply Changes** to apply the selected appearance. **Reset Defaults** returns appearance controls to their default values. Preferences are stored in the current browser profile; they are not shared across browsers or synchronized to the Django account.

**Language is separate from voice:** the top-bar ID / EN selector changes interface copy and UI accessibility labels/tooltips in both the React shell and embedded workspace. It does not translate conversations or change Piper voice profiles or dictation/STT language; those are configured independently in Voice Studio.

After installation, only the primary SIFO Super Chat Web UI at `http://127.0.0.1:7779/` is opened automatically. INSTALL ALL and SKIP leave Hermes Gateway, native Hermes Webapp (`8000`), modified Hermes WebUI (`8787`), LAN Bridge and OpenCode Web stopped and disabled for automatic startup while preserving their configuration and data. To use native Hermes manually, run `sifo-ecosystem native-webui-open` from the desktop; this prepares loopback access and uses the official one-use `hermes webapp` browser handoff. MANUAL still offers per-component install/update choices, but companion services remain stopped until the user starts them explicitly with `sifo-ecosystem`.


## 16. Lisensi setiap bagian proyek dan aset

SIFO tidak memakai satu lisensi untuk semua komponen. Batas lisensi yang berlaku saat ini:

- **README, HELP, panduan tertulis, komentar kode asli, dan teks/string UI:** CC BY-SA 4.0 sesuai cakupan `LICENSE.md`.
- **Kode program backend Python, frontend React/JSX/CSS, Express, installer, shell script, dan pengelola layanan:** lisensi proyek untuk kode yang dapat dieksekusi belum dinyatakan secara eksplisit. Jangan menganggap kode tersebut otomatis CC BY-SA 4.0 atau MIT. Pengelola proyek perlu menetapkan lisensi perangkat lunak secara terpisah.
- **Paket Python dan Node.js:** masing-masing mempertahankan lisensi upstream. Contohnya Django, sqlite-vec, requests, ddgs, BeautifulSoup, Piper, faster-whisper, PyAV, Hugging Face Hub, LiteLLM, pypdf, Gunicorn, React, React DOM, Three.js, Express, http-proxy-middleware, dan Vite. Rincian lisensi serta versi/range yang tertera di repo ada di `THIRD-PARTY-NOTICES.md`.
- **Font TTS:** `tts-fonts.json` berisi nama keluarga font. Script prebuild mengambil file WOFF2 dari Google Fonts. Setiap file font tetap mengikuti lisensi keluarga font upstream masing-masing; tidak semua font boleh diasumsikan memakai lisensi yang sama.
- **Model AI, model Whisper, dan suara Piper:** setiap bobot model/voice memiliki ketentuan tersendiri dari penerbit atau pemiliknya. Periksa model card dan revisi yang tepat sebelum menyalin atau mendistribusikannya.
- **Ikon launcher desktop:** artwork turunan Tabler Icons berlisensi MIT; pertahankan atribusi dan teks lisensinya.
- **Paket Debian/GNU/Linux dan layanan eksternal:** tetap mengikuti lisensi/ketentuan masing-masing.

Sebelum membagikan installer, image, atau paket gabungan, baca `LICENSE.md` dan `THIRD-PARTY-NOTICES.md`, sertakan seluruh notice yang diwajibkan, dan periksa kewajiban GPL/LGPL. Daftar saat ini adalah inventaris dependensi langsung dan komponen yang diketahui, bukan SBOM lengkap: versi Python masih berupa rentang dan seluruh dependensi transitif belum dicatat satu per satu.

Lihat [LICENSE.md](LICENSE.md) dan [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) untuk detail dan checklist redistribusi.


---

# BAGIAN B — PANDUAN BAHASA INDONESIA

Bagian ini merupakan padanan Bahasa Indonesia dari panduan pengguna pada Bagian A. Nama menu dan tombol tetap ditulis sesuai label aplikasi agar mudah ditemukan.

## 1. Login pertama

Buka alamat SIFO yang diberikan administrator. Masuk menggunakan akun Django yang telah dibuat. Jika belum memiliki akun, minta administrator membuatkannya. Jangan membagikan kata sandi atau token sesi. Setelah login, workspace menampilkan navigasi dan fitur yang diizinkan untuk akun Anda.

## 2. Ringkasan navigasi

| Area | Fungsi |
|---|---|
| Chat | Percakapan dengan provider/model AI aktif |
| Debat Multi-AI | Diskusi terstruktur dengan beberapa model |
| Riwayat debat | Membuka transkrip sesi debat tersimpan |
| Agent Skills | Menjelajah dan menjalankan skill yang tersedia |
| Knowledge & Files | Mengelola berkas bersama, unggah, pratinjau, dan unduh |
| Terminal | Terminal khusus staf yang dikendalikan CLI_MODE; pertahankan mode restricted |
| Ollama Model Center | Memeriksa Ollama, melihat, menarik, memilih, dan menghapus model sesuai hak akses |
| Voice Studio | Memeriksa layanan suara serta membuat dan memutar TTS |
| Preferences | Preferensi UI, endpoint OpenAI-compatible tambahan, dan tautan Django Admin |

## 3. Chat

- Ketik pesan lalu tekan Enter untuk mengirim.
- Tekan Shift+Enter untuk membuat baris baru.
- Gunakan tombol lampiran untuk memilih satu berkas bersama prompt.
- Gunakan tombol mikrofon untuk mulai atau menghentikan rekaman. Izin mikrofon browser dan konteks aman (localhost atau HTTPS) diperlukan.
- Gunakan Dengarkan pada jawaban AI untuk membuat TTS bergaya karaoke.
- Riwayat chat yang terlihat disimpan dalam memori browser selama sesi halaman aktif. Memuat ulang halaman menghapus percakapan yang terlihat; arsip permanen per pengguna belum tersedia.
- Renderer sumber dan media menangani penanda khusus SIFO untuk halaman sumber, video, audio, dan gambar; renderer Markdown umum penuh dan penyorot sintaks kode belum disertakan pada UI ini.

### Riset web, Wikipedia dan halaman sumber

Untuk meminta pengambilan sumber langsung, sertakan kata kerja tindakan dan istilah sumber sekaligus. Contoh:

- `Cari Ayumi Hamasaki di Wikipedia, Fandom/Wikia, dan situs resmi. Tampilkan halaman sumbernya.`
- `Cari informasi tentang [topik] di Wikipedia, Fandom, dan sumber resmi.`
- `Riset [topik] di web; periksa referensi dan tanggal publikasi.`

SIFO menjalankan lima pencarian yang saling melengkapi secara paralel (subjek persis, Wikipedia bahasa Inggris, Fandom/Wikia, Grokipedia, dan sumber resmi), lalu membuang duplikasi dan memilih maksimal sepuluh halaman yang relevan. Halaman terpilih diambil dan ditampilkan dalam panel sumber terpisah. Jika memungkinkan, pratinjau sumber menggunakan arsip 7z sementara. URL HTTPS publik juga dapat ditempel untuk membuka satu halaman tertentu.

**Ketepatan tampilan Wikipedia:** SIFO terlebih dahulu mencoba mengambil halaman artikel publik. Jika cara tersebut gagal untuk artikel Wikipedia bahasa Inggris atau Indonesia, SIFO dapat memakai fallback resmi MediaWiki API `action=parse`. Fallback ini mempertahankan struktur artikel hasil parse, tetapi HTML-nya dirender oleh API; bukan HTML halaman asli byte-for-byte atau seluruh tampilan situs Wikipedia. Situs lain mungkin hanya memberikan cuplikan atau memblokir pengambilan.

Jalur langsung ini menampilkan materi sumber, bukan ringkasan yang ditulis AI dan bukan jaminan bahwa semua sumber benar. Baca halaman tertaut, periksa tanggal publikasi/tanggal kejadian, dan ikuti referensinya. Setelah panel sumber tampil, minta AI membandingkan sumber, menemukan perbedaan, atau merangkum bukti. Lihat [Panduan Riset Web & Pencarian Media](docs/WEB-RESEARCH-AND-MEDIA.md) untuk detail dan contoh.

### Pencarian video, audio dan gambar

Gunakan permintaan bahasa alami yang eksplisit di chat:

- **Video:** `Cari video [subjek] [tahun/acara]`. SIFO mengutamakan pencarian YouTube dan menampilkan pemutar resmi YouTube. Hasil dikirim per 50 video, dengan batas percakapan 2.000 kartu; gunakan **50 Video Sebelumnya** dan **50 Video Berikutnya** untuk meminta halaman lain. Invidious/Piped hanya membantu menemukan ID YouTube, bukan menjadi pemutar pengganti. Jika embed diblokir, gunakan **Tonton di YouTube** di bawah pemutar.
- **Audio:** `Cari audio [artis/judul]` atau `Cari podcast [topik]`. Hingga 12 hasil dapat ditampilkan dari YouTube, Odysee, Bilibili, Vimeo, Dailymotion, dan PeerTube, bergantung pada ketersediaan dan embed yang didukung.
- **Gambar:** `Cari gambar [subjek]` atau `Cari foto [subjek] [tahun/acara]`. Alur chat saat ini menargetkan 201 gambar valid dan unik yang diunduh serta arsip 7z terverifikasi. Jika gambar valid kurang dari 201, collage parsial tidak diterbitkan. Gambar individual dan arsip adalah salinan sementara di server dan dibersihkan setelah sekitar 24 jam.

Gunakan nama, judul, tahun, edisi, dan detail acara yang tepat agar hasil lebih relevan. Hasil pencarian tidak membuktikan hak untuk menggunakan ulang gambar; periksa pemilik asli dan lisensinya sebelum menerbitkan ulang. Pencarian ini membutuhkan akses internet keluar dari server SIFO. Teks kata pencarian dan URL yang diminta dikirim ke layanan pencarian atau situs eksternal terkait; jangan kirim rahasia atau informasi privat.

## 4. Model Center dan provider AI

Pemilih model mengganti provider/model aktif secara global. Model Ollama ditemukan melalui layanan Ollama lokal. Provider cloud memerlukan API key di sisi server atau profil Custom AI yang tersimpan. Manager Custom AI mendukung hingga 100 profil bernama dan satu profil aktif secara global; profil dapat ditambahkan, diverifikasi, diaktifkan, dan dihapus.

### Hubungkan API key yang dikenali secara otomatis

Buka **Pengaturan → Hubungkan Custom AI otomatis** sebagai administrator, tempel API key, lalu biarkan pilihan provider pada deteksi otomatis jika format key dikenali. SIFO saat ini mengenali:

- Google AI Studio / Gemini: key terbaru yang diawali `AQ.` dan key lama yang diawali `AIza`.
- Groq: key yang diawali `gsk_`.

SIFO tidak hanya mempercayai prefix. Key diuji melalui katalog model provider yang memerlukan autentikasi sebelum profil disimpan. Untuk format key lain atau ambigu, pilih provider secara eksplisit atau gunakan formulir endpoint manual.

**Gemini:** SIFO membaca `GET /v1beta/models`, memeriksa metadata model, lalu menggunakan API native Google `generateContent` dengan header `x-goog-api-key` untuk chat dari profil Gemini tersimpan. Verifikasi awal bersifat read-only dan tidak mengirim completion yang dapat ditagih. Mode Auto hanya mengaktifkan model Gemini dalam allowlist Free Tier yang dipelihara SIFO. API key tidak dapat mengungkap apakah billing project Google AI Studio aktif. Lihat [Models API Google](https://ai.google.dev/api/models) dan [harga Gemini API](https://ai.google.dev/gemini-api/docs/pricing).

**Groq:** SIFO menguji key melalui `GET https://api.groq.com/openai/v1/models` dengan autentikasi Bearer, lalu mengirim chat ke endpoint Groq OpenAI-compatible `/chat/completions`. Mode Auto hanya mengaktifkan allowlist chat Free Plan SIFO saat ini (`openai/gpt-oss-120b`, `openai/gpt-oss-20b`, dan `qwen/qwen3.8-27b`). Key tidak mengungkap billing organisasi Groq; batas Free Plan berlaku bersama pada tingkat organisasi. Lihat [API reference Groq](https://console.groq.com/docs/api-reference) dan [batas rate Groq](https://console.groq.com/docs/rate-limits).

Pilihan tier **Free** atau **Paid** adalah konfirmasi administrator, bukan deteksi billing otomatis. Pastikan status billing project/organisasi langsung di Google AI Studio atau Groq Console sebelum menganggap pemakaian gratis. Penggunaan Paid dapat dikenai biaya.

### Tambahkan endpoint OpenAI-compatible secara manual

Untuk mengatur endpoint kompatibel generik, buka **Pengaturan → Hubungkan AI API lain** sebagai administrator:

1. Isi label layanan.
2. Masukkan Base URL, misalnya `https://gateway.example/v1`.
3. Masukkan Model ID persis seperti yang dikenali server.
4. Masukkan API key jika diperlukan.
5. Simpan, verifikasi, lalu aktifkan profil.

Endpoint generik yang dimasukkan manual harus mendukung OpenAI Chat Completions pada `POST /chat/completions`. Endpoint publik wajib menggunakan HTTPS; HTTP hanya diizinkan untuk localhost/IP privat. Deteksi otomatis Gemini merupakan pengecualian yang memakai API native Google. Groq memakai protokol chat OpenAI-compatible sekaligus pemeriksaan katalog `/models` terautentikasi. API key disimpan di sisi server dalam `.env` dengan izin `0600`; key tidak dienkripsi saat tersimpan dan tidak dikembalikan oleh endpoint GET konfigurasi. Lihat dokumentasi [Provider Configuration](docs/PROVIDER-CONFIGURATION.md).

## 5. Debat Multi-AI

1. Masukkan topik atau pertanyaan. Model dapat mengembangkan subtopik dan perlu menjelaskan hubungannya dengan topik utama.
2. Pilih 2–5 peserta provider/model yang tersedia.
3. Pilih 1 ronde, 2 ronde, 3 ronde, atau Unlimited.
4. Tekan Mulai debat. Setiap ronde memberi setiap model satu giliran bicara; peserta menerima konteks debat sebelumnya.
5. Pantau progres, nomor ronde, jawaban model, dan jumlah pembelajaran.
6. Dalam mode Unlimited, tekan Berhenti debat untuk meminta penghentian tertib. Permintaan provider atau pembelajaran yang sedang berjalan dibiarkan selesai. Setelah permintaan berhenti diproses, tidak ada permintaan peserta, pembelajaran, atau sintesis baru yang dimulai. Sesi diarsipkan dengan ringkasan penghentian. Ronde lengkap yang sudah dipelajari tetap berada di basis pengetahuan; ronde yang belum selesai disimpan di transkrip tetapi tidak dikirim untuk pembelajaran.
7. Buka sesi melalui Riwayat debat untuk memeriksa transkrip.

Transkrip ditulis ke SQLite setelah setiap jawaban model, bukan hanya di akhir sesi. Restart server tidak menghapus jawaban yang sudah tersimpan. Hanya ronde lengkap yang dikirim ke proses pembelajaran.

## 6. Agent Skills

Gunakan Agent Skills untuk menjelajah dan menjalankan skill. Skill dapat berupa perintah shell, kode Python, prompt, atau pipeline sesuai konfigurasi. Jalankan hanya skill yang sumber dan dampaknya dipahami. Skill yang menjalankan shell/Python dapat memengaruhi sistem sesuai hak proses server.

### OpenCode Agent Skills

SIFO juga menemukan file `SKILL.md` yang kompatibel dengan OpenCode untuk chat biasa dan AI Collaborator. Lokasinya mencakup `.opencode/skills/<id>/SKILL.md`, `.claude/skills/<id>/SKILL.md`, `.agents/skills/<id>/SKILL.md`, dan lokasi global yang sesuai di home pengguna. File datar `<id>.md`, folder skill tambahan, serta katalog skill HTTP(S) dari `opencode.json[c]` juga didukung. ID berasal dari path dan peka huruf besar/kecil; `name` hanya nama tampilan. Skill yang relevan dimuat sesuai kebutuhan; referensi pendukung dapat dibaca oleh agen. Tulis `@skill-id` pada pesan terbaru untuk meminta skill tersembunyi atau memenuhi aturan `ask`. Aturan `deny` OpenCode tetap dihormati.

Integrasi ini memperlakukan isi skill sebagai instruksi tugas dan referensi teks. Script yang disertakan dalam skill tidak dieksekusi dan integrasi ini tidak memberikan akses shell/Python arbitrer. Fitur ini terpisah dari runner skill JSON SIFO lama di atas.

## 7. Knowledge & Files

Area ini menampilkan berkas bersama yang diizinkan, menyediakan unggah melalui pemilih berkas, pratinjau teks, dan unduh. Batas unggah mengikuti MAX_UPLOAD_MB. Berkas bersama bukan ruang privat per pengguna; jangan unggah data rahasia tanpa persetujuan administrator.

## 8. Voice Studio

TTS mengubah teks menjadi suara; STT mengubah ucapan menjadi teks. Piper merupakan mesin TTS lokal dan faster-whisper merupakan mesin STT lokal jika model serta dependensinya tersedia.

- Pastikan model suara yang dipilih sudah terpasang.
- Pilih profil bahasa/suara yang sesuai.
- Browser harus mendapat izin mikrofon untuk perekaman.
- TTS/STT lokal membutuhkan model yang telah diunduh; penggunaan cloud mengikuti kebijakan provider.
- Pemilih ID / EN pada top bar hanya mengubah bahasa UI, bukan suara Piper atau bahasa STT.

## 9. UI Customizer dan aksesibilitas

Buka Preferences melalui ikon gear, lalu ADVANCED UI / Customizer. Pengaturan dapat mencakup tema gelap/terang, palet warna, kepadatan layout, lebar sidebar, visibilitas modul, efek 3D/partikel, glow, transparansi, scanline, gerakan, dan tipografi.

Pengaturan tipografi global mencakup keluarga font workspace/body dari katalog 100 keluarga atau font sistem, font judul terpisah, serta font monospace untuk kode/terminal. Ukuran teks dan kode, ketebalan teks dan judul, gaya normal/miring, tinggi baris, jarak huruf, dan jarak paragraf dapat diatur serta dilihat langsung pada pratinjau. Karaoke/TTS mempunyai pengaturan terpisah untuk keluarga font, ukuran, ketebalan, tinggi baris, jarak huruf, tinggi panel, warna, dan perataan. Saat build, berkas WOFF2 yang berhasil diambil disimpan dan disajikan melalui `/static/brain_app/frontend/fonts/tts/`; keluarga yang tidak tersedia saat build offline akan memakai fallback font sistem. Gunakan Apply Changes untuk menerapkan dan Reset Defaults untuk mengembalikan nilai awal. Preferensi disimpan pada profil browser saat ini, bukan disinkronkan ke semua perangkat.

Ukuran font workspace, ketebalan, gaya, tinggi baris, dan jarak huruf diterapkan ke teks konten pada React shell maupun workspace Django yang tertanam; jarak paragraf diterapkan pada paragraf. Font judul dan monospace tetap memiliki keluarga terpisah, sedangkan ukuran kode dan tipografi Karaoke/TTS tetap independen. Perubahan langsung terlihat pada pratinjau dan disimpan otomatis di profil browser.

Bahasa ID/EN juga mencakup tooltip, placeholder, judul dokumen, dan label aksesibilitas. Isi percakapan, teks pengguna, nama berkas, serta respons provider tidak diubah.

Aktifkan reduced motion atau kurangi efek visual jika animasi mengganggu atau perangkat memiliki keterbatasan performa. Ketersediaan kontrol dapat berbeda menurut versi workspace.

## 10. Keamanan dan batas antar-pengguna

Akses web dilindungi login Django. Namun, beberapa sumber daya dan konfigurasi masih digunakan bersama oleh seluruh akun, termasuk knowledge base, berkas, provider/model aktif, dan proses layanan. Jangan menganggap semua data otomatis terisolasi per pengguna.

Gunakan hanya pada jaringan tepercaya. Sebelum mengekspos aplikasi ke internet atau Wi-Fi tidak tepercaya, pasang reverse proxy HTTPS dan konfigurasi cookie/proxy tepercaya sesuai dokumentasi deployment. Provider cloud menerima teks yang dikirim ke layanan mereka. Terminal memiliki risiko tinggi; pertahankan CLI_MODE=restricted kecuali ada alasan operasional kuat dan kontrol tambahan.

## 11. Pemecahan masalah

| Masalah | Pemeriksaan / solusi |
|---|---|
| Login atau HTTP 400 | Periksa `DJANGO_ALLOWED_HOSTS`, host header, dan CSRF trusted origins |
| Daftar model kosong | Periksa `systemctl status ollama`, `ollama list`, dan API key server; untuk profil tersimpan, jalankan **Periksa** agar katalog terautentikasi diperbarui |
| Tes provider gagal | Verifikasi Base URL, Model ID persis, key, jaringan keluar, dan format API yang didukung provider |
| Key Gemini tidak terdeteksi | Key AI Studio terbaru diawali `AQ.`; key lama diawali `AIza`. Biarkan Provider pada Auto atau pilih Google Gemini secara eksplisit |
| Chat Gemini mengembalikan HTTP 400 | Baca kode/status dan pesan Google yang ditampilkan SIFO. Pastikan Model ID persis ada pada katalog key, project/API restriction mengizinkannya, dan model mendukung fitur yang diminta. HTTP 400 tidak otomatis berarti key salah |
| Gemini mengembalikan 401 / 403 | Periksa key, project Google AI Studio, akses Gemini API, pembatasan API key, dan izin project |
| Gemini mengembalikan 429 | Periksa kuota/batas request project dan waktu tunggu untuk mencoba lagi. Respons kuota/rate limit bukan bukti key invalid |
| Key Groq tidak terdeteksi | Key Groq saat ini diawali `gsk_`; pilih Groq secara eksplisit jika format key tidak standar atau lama |
| Groq mengembalikan 401 / 403 | 401 berarti key ditolak Groq; 403 biasanya terkait project, role organisasi, izin, atau akses model |
| Groq mengembalikan 429 | Periksa batas rate model dan organisasi Free/Developer di Groq Console; 429 bukan kesimpulan bahwa key invalid |
| Groq Auto tidak menampilkan model chat yang bisa dipilih | Periksa profil dan segarkan katalog `/models`; Auto hanya memilih model dalam allowlist chat Free Plan SIFO saat ini |
| Auto menampilkan billing tier belum diketahui | Normal untuk key project Gemini dan key inference Groq: keduanya tidak membuka status billing project/organisasi melalui key. Periksa langsung di console provider |
| Key dikenali tetapi model tidak muncul | Periksa jaringan, API restriction dan izin katalog model terautentikasi; segarkan/verifikasi profil tersimpan |
| Chat mengembalikan error provider | Periksa log SIFO, Ollama/LiteLLM, dan provider; gunakan status/pesan provider untuk membedakan key invalid, akses ditolak, model tidak cocok, dan rate limit |
| Riset langsung tidak menampilkan panel sumber | Sertakan kata kerja pencarian (cari/cek/riset/baca) dan istilah sumber (Wikipedia, web, Fandom, sumber resmi, referensi) |
| Wikipedia hanya tampil sebagai cuplikan | Periksa URL sumber; jika pengambilan halaman gagal, fallback MediaWiki API hanya mencakup URL artikel Wikipedia bahasa Inggris dan Indonesia |
| Pemutar YouTube tidak tersedia | Gunakan **Tonton di YouTube** di bawah pemutar; pemilik atau YouTube dapat membatasi embed/pemutaran |
| Kontrol Sebelumnya/Berikutnya tidak tampil | Sebelumnya tersembunyi di halaman 1; Berikutnya tersembunyi jika sisa hasil kurang dari 50 atau batas percakapan tercapai |
| Pencarian audio menghasilkan sedikit hasil | Coba kata pencarian judul/artis yang lebih pendek; indeks dan izin embed tiap platform berbeda |
| Pengumpulan gambar tidak diterbitkan | Alur chat membutuhkan 201 gambar unik yang tervalidasi dan 7z terverifikasi; periksa internet, ruang disk, 7z, dan ketepatan kata pencarian. Koleksi parsial tidak diterbitkan |
| Tautan arsip gambar kedaluwarsa | Lakukan pencarian ulang; koleksi media sementara dibersihkan setelah sekitar 24 jam |
| Mikrofon tidak tersedia | Berikan izin mikrofon browser; gunakan localhost atau HTTPS |
| TTS/STT tidak tersedia | Periksa status Voice Studio dan aset model yang terpasang |
| Unggahan file ditolak | Periksa `MAX_UPLOAD_MB`, batas request Django, dan `client_max_body_size` Nginx |
| Terminal mengatakan diblokir | Wajar pada `CLI_MODE=restricted`; hanya perintah dalam allowlist yang diterima |

## 12. Catatan developer dan API

Backend menyediakan API yang digunakan workspace frontend. Endpoint Custom AI generik yang dimasukkan manual harus kompatibel dengan OpenAI Chat Completions pada `POST /chat/completions`. Profil Gemini yang dideteksi otomatis memakai transport native Google `generateContent`; Groq memakai chat OpenAI-compatible beserta discovery `GET /models` terautentikasi. Jangan menaruh secret provider di JavaScript browser atau berkas sumber publik. Untuk daftar rute API, gunakan [core_project/urls.py](core_project/urls.py); untuk konfigurasi provider, lihat [Provider Configuration](docs/PROVIDER-CONFIGURATION.md).

## 13. Kontrol layanan, menu desktop, dan uninstall

Gunakan skrip kontrol layanan dari folder clone proyek:

```bash
bash sifo-ctl.sh start
bash sifo-ctl.sh stop
bash sifo-ctl.sh stop-all
bash sifo-ctl.sh restart
bash sifo-ctl.sh status
bash sifo-ctl.sh foreground
bash sifo-ctl.sh open
```

Menu desktop Linux menyediakan super-sifo-chat untuk membuka dashboard dan super-sifo-chat-stop untuk menghentikan unit yang masuk daftar izin. Keduanya dapat dihapus tanpa menghapus data menggunakan bash sifo-desktop.sh --remove.

Setelah memilih bahasa, menu utama installer menampilkan enam pilihan:
1. **Install ulang semua** — memasang/memperbarui SIFO dan seluruh integrasi pendamping yang didukung, termasuk Hermes Agent/Gateway, Hermes WebUI bawaan dan modifan, OpenCode, serta LAN Bridge.
2. **SIFO Core Tradisional (Ollama + LiteLLM)** — jalur core lama yang tetap menggunakan runtime lokal Ollama dan LiteLLM beserta perilaku cleanup integrasi pendamping yang dikenali. Ini **bukan** instalasi SIFO mandiri.
3. **Pilih Instalasi Khusus SIFO Super Chat** — membuka submenu. Pilih **1. Hanya SIFO Super Chat (Mandiri)** untuk meneruskan ke `install-sifo-super-chat.sh`, atau **2. Kembali** untuk kembali ke menu utama. Installer mandiri dijalankan sebelum installer utama mengubah service atau konfigurasi host. Mode ini hanya memasang SIFO dan Git/SQLite Orchestrator internal; layanan Ollama, LiteLLM, Hermes, OpenCode, dan LAN Bridge yang sudah ada tidak dipasang, dihentikan, dihapus, dinonaktifkan, atau dikonfigurasi oleh installer mandiri.
4. **Install manual satu per satu** — meminta persetujuan sebelum memasang atau memperbarui setiap komponen pendamping opsional.
5. **Sudah ada semua (skip)** — mempertahankan komponen pendamping yang terdeteksi tanpa reinstall dan menawarkan/memasang komponen yang belum ada sambil memperbarui SIFO.
6. **Batal** — keluar sebelum service dihentikan atau sistem diubah.

Default menu utama adalah **4 (Manual)**. Default submenu SIFO mandiri adalah **2 (Kembali)**, sehingga Anda harus memilih **1** secara eksplisit untuk menjalankan installer SIFO saja. Pilihan bahasa dan flag `--skip-voice` diteruskan ke installer khusus. Profil installer utama tetap menghentikan service pendamping sesuai kebijakan masing-masing; installer mandiri memiliki batas lebih ketat dan tidak mengelola service eksternal sama sekali.


Perintah `restart-all` menjalankan `stop-all`, memverifikasi penghentian, lalu memulai kembali Ollama, LiteLLM, dan SIFO React + PlayCanvas. Jika pemeriksaan shutdown gagal, startup dibatalkan. Jalankan dari sesi desktop pengguna agar user manager dapat diperiksa. Hermes/WebUI/Bridge/OpenCode opsional tetap manual; SIFO Next merupakan layanan rebuild terpisah.
OpenCode Web berjalan pada `0.0.0.0:49374`. Output proses disimpan di `~/.local/state/sifo/opencode-web.log` dengan permission `0600`; autentikasi bergantung pada versi OpenCode yang terpasang, jadi periksa log sebelum mengizinkan akses LAN. Batasi port dengan firewall/VPN dan jangan ekspos ke internet publik.

Uninstall default mempertahankan folder proyek dan data. Mode --purge membuat serta memverifikasi arsip backup di luar folder proyek sebelum menghapus folder proyek. Periksa isi dan kemampuan pemulihan arsip sebelum menggunakan opsi purge. Layanan atau perangkat lunak pihak ketiga yang tidak terbukti dimiliki SIFO tidak dihapus.

## 14. Bahasa workspace dan kontrol header

Pemilih ID / EN pada top bar mengganti bahasa antarmuka workspace React dan legacy, termasuk label, tooltip, placeholder, serta nama aksesibilitas. Pemilih ini tidak mengganti bahasa TTS Piper atau STT dan tidak menerjemahkan jawaban model. Pengaturan suara tetap berada di Voice Studio.

Setelah instalasi, hanya SIFO Super Chat Web UI utama di `http://127.0.0.1:7779/` yang dibuka otomatis. Profil INSTALL ALL dan SKIP membiarkan Hermes Gateway, Hermes Webapp bawaan (`8000`), Hermes WebUI modifan (`8787`), LAN Bridge, dan OpenCode Web berhenti serta menonaktifkan startup otomatis sambil mempertahankan konfigurasi dan data. Untuk memakai Hermes bawaan secara manual, jalankan `sifo-ecosystem native-webui-open` dari desktop; perintah ini menyiapkan akses loopback dan menggunakan handoff browser satu kali resmi `hermes webapp`. Profil MANUAL tetap menawarkan pilihan pemasangan/pembaruan satu per satu, tetapi layanan pendamping tetap berhenti sampai pengguna menjalankannya secara manual melalui `sifo-ecosystem`.

Kelompok kontrol di sisi kanan top bar mencakup pemilih bahasa, status Local AI Core, riwayat chat, Preferences/Customizer, dan sign-out. Pada layar kecil, teks status bagian tengah dapat disembunyikan agar tombol tetap terlihat.

## 15. Lisensi setiap bagian proyek dan aset

SIFO memiliki batas lisensi yang berbeda untuk setiap bagian. Jangan menganggap seluruh proyek memakai satu lisensi:

- README, HELP, panduan tertulis, komentar kode asli, dan teks/string UI: CC BY-SA 4.0 sesuai cakupan LICENSE.md.
- Kode backend Python, frontend React/JSX/CSS, installer, skrip shell, dan alat layanan: lisensi proyek untuk kode yang dapat dieksekusi belum dinyatakan secara eksplisit. Jangan menganggap kode tersebut otomatis CC BY-SA 4.0 atau MIT.
- Paket Python dan Node.js: mengikuti lisensi upstream masing-masing. Lihat inventaris THIRD-PARTY-NOTICES.md.
- Font TTS: setiap keluarga font memiliki lisensi upstream sendiri. Script prebuild mengunduh WOFF2 dari Google Fonts; verifikasi lisensi tiap file sebelum redistribusi.
- Model AI, model Whisper, dan suara Piper: mengikuti lisensi penerbit/pemilik aset masing-masing. Periksa model card, versi, dan revisi yang tepat.
- Ikon launcher desktop: artwork turunan Tabler Icons mengikuti MIT; pertahankan atribusi dan teks lisensi.
- Paket Debian/GNU/Linux dan layanan eksternal: mengikuti lisensi atau ketentuan masing-masing.

Sebelum membagikan installer, image, atau paket gabungan, baca LICENSE.md dan THIRD-PARTY-NOTICES.md, sertakan notice yang diwajibkan, dan periksa kewajiban GPL/LGPL. Inventaris saat ini belum merupakan SBOM lengkap karena seluruh dependensi transitif dan versi terpasang belum dicatat.


### English — License scope quick reference (Section 16)

SIFO has separate license boundaries. Do not assume that one license covers every project file:

- **README, HELP, written guides, original source comments and UI strings:** CC BY-SA 4.0 within the scope described in LICENSE.md.
- **Executable backend Python, React/JSX/CSS frontend, installers, shell scripts and service tools:** no explicit project-wide software license has been declared for these program files. Do not assume they are automatically CC BY-SA 4.0 or MIT.
- **Python and Node.js packages:** each package retains its own upstream license. See THIRD-PARTY-NOTICES.md.
- **TTS fonts:** each font family has its own upstream license. The prebuild script downloads WOFF2 files from Google Fonts; verify each file before redistribution.
- **AI models, Whisper weights and Piper voices:** each follows the license set by its publisher/asset owner. Check the exact model card, version and revision.
- **Desktop launcher icon:** Tabler-derived artwork is under MIT; preserve the attribution and license notice.
- **Debian/GNU/Linux packages and external services:** each follows its own license or terms.

Before distributing an installer, image or combined package, read LICENSE.md and THIRD-PARTY-NOTICES.md, include required notices, and review GPL/LGPL obligations. The current inventory is not a complete SBOM because all transitive dependencies and exact installed versions have not yet been recorded.
