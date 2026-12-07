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
- Message content is displayed as text. A full Markdown renderer/code highlighter is not shipped in this UI yet.

## 4. Model Center and AI providers

The model selector changes the global active provider/model. Ollama models are discovered from the local Ollama service. Built-in cloud model names are currently a static catalog and require the corresponding API key on the server.

To configure one additional compatible endpoint, open **Pengaturan → Hubungkan AI API lain** as an administrator:

1. Set a display label.
2. Enter the Base URL, e.g. `https://gateway.example/v1`.
3. Enter the exact model ID.
4. Enter an API key if required.
5. Save and activate, then use **Tes koneksi**.

Up to 100 named Custom AI endpoint profiles can be saved; one profile is active at a time. Profiles can be added, activated and deleted. Each endpoint must support OpenAI Chat Completions at `POST /chat/completions`. Public endpoints require HTTPS; HTTP is allowed only for localhost/private IPs. The API key is stored server-side in `.env` with permission `0600`; it is not encrypted at rest and is never returned by the configuration GET endpoint. See [Provider Configuration](docs/PROVIDER-CONFIGURATION.md).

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
| Model list empty | Check `systemctl status ollama`, `ollama list`, and API keys in server `.env` |
| Provider test fails | Verify Base URL, exact model ID, key, outbound network and OpenAI-compatible response |
| Chat returns provider error | Check SIFO, Ollama/LiteLLM and provider logs |
| Microphone unavailable | Grant browser microphone permission; use localhost or HTTPS |
| TTS/STT unavailable | Check Voice Studio status and installed model assets |
| File upload rejected | Check `MAX_UPLOAD_MB`, Django request limits and Nginx `client_max_body_size` |
| Terminal says blocked | Expected in `CLI_MODE=restricted`; only allowlisted commands are accepted |

## 12. Developer/API notes

API endpoints require an authenticated session and POST requests require CSRF protection. Use the current route list in [core_project/urls.py](core_project/urls.py) as the source of truth; do not assume older prototype endpoints or UI controls still exist.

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
bash sifo-ctl.sh restart
bash sifo-ctl.sh status
bash sifo-ctl.sh foreground
bash sifo-ctl.sh open
```

- `stop` stops SIFO-launched processes and does not stop a system-managed Ollama service.
- `stop-all` stops the fixed allowlist of SIFO, Ollama, LiteLLM, Hermes Gateway/WebUI and LAN Bridge system units, plus user LiteLLM/Hermes and legacy SIFO backup units when the target user's systemd bus is reachable. The manager also stops the SIFO-tracked OpenCode Web process. In the SIFO-only profile it deliberately excludes unrelated Hermes/OpenCode integrations. It does not uninstall external software or delete models/configuration.
- **OpenCode Web:** SIFO starts the installed CLI on `0.0.0.0:49374` and stores server output in `~/.local/state/sifo/opencode-web.log` with permission `0600`. Authentication details depend on the installed OpenCode version; inspect the log and verify authentication before allowing LAN access. Use a firewall/VPN and never expose the port directly to the public internet.
- During installation, after language selection, choose one of five profiles before the installer changes services or system configuration:
  1. **Install ulang semua:** update/reinstall SIFO and all supported companion integrations, including Hermes Agent/Gateway, native and modified Hermes WebUI, OpenCode and LAN Bridge; user data is retained.
  2. **Hanya SIFO Super Chat:** install/update SIFO core and its required dependencies. Recognized Hermes services and WebUI/Bridge integrations are removed; the official Hermes uninstaller is used without deleting `~/.hermes` data. Only a verified SIFO-managed OpenCode Web process/user-local CLI is removed; OpenCode data and package-managed/global binaries are preserved.
  3. **Manual satu per satu:** ask before each optional component; only approved components are installed/updated; all companion services remain stopped until manually started.
  4. **Sudah ada semua (skip):** keep installed companions without reinstalling them and install missing companions; update SIFO core. All companion services remain stopped/disabled after installation.
  5. **Batal:** exit before stopping services or changing the system.
- During installation, only SIFO and its required backend dependencies are started automatically. Hermes Gateway, native/modified Hermes WebUI, LAN Bridge and OpenCode Web are left stopped/disabled; users can start them explicitly after installation. User-scope systemd operations require the installing desktop user's bus.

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
- Pesan ditampilkan sebagai teks. Renderer Markdown penuh dan penyorot sintaks kode belum disertakan pada UI ini.

## 4. Model Center dan provider AI

Pemilih model mengganti provider/model aktif secara global. Model Ollama ditemukan melalui layanan Ollama lokal. Nama model cloud bawaan merupakan katalog statis dan memerlukan API key provider terkait di server.

Untuk menambahkan satu endpoint kompatibel, buka Pengaturan → Hubungkan AI API lain sebagai administrator:

1. Isi label layanan.
2. Masukkan Base URL, misalnya https://gateway.example/v1.
3. Masukkan Model ID persis seperti yang dikenali server.
4. Masukkan API key jika diperlukan.
5. Simpan dan aktifkan, lalu gunakan Tes koneksi.

Saat ini hanya satu endpoint kustom yang dapat disimpan. Endpoint harus mendukung OpenAI Chat Completions pada POST /chat/completions. Endpoint publik wajib menggunakan HTTPS; HTTP hanya diizinkan untuk localhost/IP privat. API key disimpan di sisi server dalam file .env dengan izin 0600; key tidak dienkripsi saat tersimpan dan tidak dikembalikan oleh endpoint GET konfigurasi. Lihat dokumentasi Provider Configuration.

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
| Ollama offline atau chat gagal | Jalankan systemctl status ollama dan ollama list; pastikan model tersedia |
| Model TTS tidak ditemukan | Unduh atau pasang ulang model suara yang dipilih |
| Model STT tidak ditemukan | Periksa direktori model faster-whisper dan unduh ulang jika perlu |
| Mikrofon tidak berfungsi | Izinkan akses mikrofon untuk localhost/HTTPS pada browser |
| Perintah terminal ditolak | Periksa CLI_MODE; mode restricted memang membatasi perintah |
| Port web sudah digunakan | Periksa proses pemilik port dengan sudo ss -ltnp dan ubah konfigurasi secara terencana |
| Skill tidak muncul setelah reset DB | Gunakan Sync dari Git jika tersedia |
| Modul SQLite tidak ditemukan | Aktifkan virtualenv proyek dan pasang dependensi dari requirements |

## 12. Catatan developer dan API

Backend menyediakan API yang digunakan workspace frontend. Konfigurasi provider kustom hanya menerima endpoint OpenAI Chat Completions-compatible pada POST /chat/completions; protokol native yang tidak kompatibel tidak otomatis didukung. Lindungi endpoint dan API key, jangan menaruh secret di frontend, dan gunakan HTTPS untuk endpoint publik. Untuk detail endpoint, lihat dokumentasi developer di direktori docs.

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

Setelah memilih bahasa, installer menampilkan lima profil: (1) Install ulang semua komponen SIFO dan pendamping; (2) hanya SIFO Super Chat, dengan integrasi Hermes/OpenCode yang dikenali dibersihkan secara terbatas; (3) instalasi manual satu per satu sesuai persetujuan; (4) pertahankan komponen existing dan pasang yang belum ada sambil memperbarui SIFO; atau (5) batal tanpa perubahan sistem. Profil SIFO-only mempertahankan data `~/.hermes`, data OpenCode, dan binary global/package-managed yang tidak terbukti dikelola SIFO. Profil Batal keluar sebelum service dihentikan.

Perintah `stop-all` memeriksa daftar unit systemd yang diizinkan pada system scope dan user scope. Jalankan dari sesi desktop pengguna agar user manager dapat diperiksa. Jika user systemd bus tidak tersedia, perintah melaporkan pemeriksaan tidak lengkap, bukan mengklaim semua unit sudah dihentikan.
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
