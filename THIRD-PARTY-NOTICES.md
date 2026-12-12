# THIRD-PARTY COMPONENT LICENSES / LISENSI KOMPONEN PIHAK KETIGA

## English

This project **only** documents and orchestrates the components below. **Each component keeps its own license** — nothing here relicenses them. Licenses were verified against PyPI/npm/Hugging Face metadata at build time; re-verify before redistribution.

| # | Component | Version used | License | How it is used |
|---|-----------|--------------|---------|----------------|
| 1 | **Python** | 3.10+ | PSF-2.0 | Runtime language |
| 2 | **Git** | any modern | GPL-2.0-only | Memory/versioning backend (invoked as a separate binary) |
| 3 | **Ollama** | latest | MIT | Local LLM runtime (separate service) |
| 4 | **Django** | ≥ 4.2 | BSD-3-Clause | Web framework |
| 5 | **sqlite-vec** | ≥ 0.1.6 | MIT **or** Apache-2.0 | Vector search in SQLite |
| 6 | **requests** | ≥ 2.31 | Apache-2.0 | HTTP client |
| 7 | **ddgs** | ≥ 9.0 | MIT | DuckDuckGo web search |
| 8 | **beautifulsoup4** | ≥ 4.12 | MIT | HTML parsing for web reader |
| 9 | **piper-tts** | ≥ 1.3 | **GPL-3.0-or-later** ⚠️ | Offline TTS engine |
| 10 | **faster-whisper** | ≥ 1.0 | MIT | Offline STT engine |
| 11 | **CTranslate2** (dep of #10) | — | MIT | Inference backend |
| 12 | **av (PyAV)** | `av>=14.0.0` (requirements.txt) | LGPL-2.1-or-later ⚠️ | Audio decode for Whisper |
| 13 | **huggingface_hub** | ≥ 0.23 | Apache-2.0 | Model download |
| 14 | **litellm** | latest | MIT | Multi-provider LLM proxy (separate service) |
| 15 | **vis-network** (CDN) | 9.x | **Apache-2.0 OR MIT** | Mind map visualization (browser-side JS) |
| 16 | **Model: `id_ID-news_tts-medium`** (Piper voice) | — | MIT (per rhasspy/piper-voices) | Indonesian TTS voice |
| 17 | **Model: `en_US-lessac-medium`** (Piper voice) | — | MIT (per rhasspy/piper-voices) | English TTS voice |
| 18 | **Model: `Systran/faster-whisper-small`** | — | MIT (OpenAI Whisper weights, MIT) | Multilingual STT model |
| 19 | **Linux distro packages** (curl, ca-certificates, …) | distro-managed | each package's own license | System utilities via `install.sh` |
| 20 | **pypdf** | `pypdf>=5.0` | BSD-3-Clause | PDF text extraction/reading |
| 21 | **Gunicorn** | `gunicorn>=22.0` | MIT | Django WSGI application server |
| 22 | **Express** | 5.1.0 | MIT | React frontend static server and proxy |
| 23 | **http-proxy-middleware** | 3.0.5 | MIT | Proxy from frontend server to Django backend |
| 24 | **React** | 19.1.0 | MIT | Frontend UI runtime |
| 25 | **React DOM** | 19.1.0 | MIT | React browser renderer |
| 26 | **Three.js** | 0.177.0 | MIT | Optional 3D scene and visual effects |
| 27 | **Vite** | 6.3.5 | MIT | Frontend build and development tool |
| 28 | **Google Fonts font binaries** (WOFF2, downloaded by the prebuild script) | current upstream releases | per-family upstream license; commonly OFL-1.1, but verify each family | Local/offline TTS font assets |
| 29 | **Tabler Icons** | upstream-derived launcher artwork | MIT | SIFO desktop launcher icon; notice and permission text are reproduced below |

### ⚠️ License-impact notes (bilingual, see below)

**EN —** Two components have *copyleft/weak-copyleft* licenses:

- **piper-tts (GPL-3.0-or-later)**: it is imported as a Python library. If you **distribute** this project *including* piper-tts (e.g., a bundled installer, Docker image, or appliance), the combined distribution must comply with GPL-3.0 for that component — recipients must get the corresponding source and GPL rights for piper-tts. Running it privately on your own machine imposes no obligations. The documentation and UI texts of this project remain CC BY-SA 4.0 regardless.
- **PyAV (LGPL-2.1-or-later)**: dynamically linked; keep it replaceable and provide its license text when redistributing.

The **Ollama model files** you pull (LFM3, Granite, Qwen, Ministral, etc.) carry the licenses set by each model's publisher on Hugging Face / Ollama — **check each model card before redistributing model weights**. This project ships no model weights.

---

## Bahasa Indonesia

Proyek ini **hanya** mendokumentasikan dan mengorkestrasikan komponen-komponen di bawah ini. **Setiap komponen mempertahankan lisensinya sendiri** — tidak ada pelisensian ulang di sini. Lisensi diverifikasi dari metadata PyPI/npm/Hugging Face saat pembuatan; verifikasi ulang sebelum redistribusi.

| # | Komponen | Versi | Lisensi | Pemakaian |
|---|----------|-------|---------|-----------|
| 1 | **Python** | 3.10+ | PSF-2.0 | Bahasa runtime |
| 2 | **Git** | modern apa pun | GPL-2.0-only | Backend memori/versi (dipanggil sebagai biner terpisah) |
| 3 | **Ollama** | terbaru | MIT | Runtime LLM lokal (layanan terpisah) |
| 4 | **Django** | ≥ 4.2 | BSD-3-Clause | Framework web |
| 5 | **sqlite-vec** | ≥ 0.1.6 | MIT **atau** Apache-2.0 | Pencarian vektor di SQLite |
| 6 | **requests** | ≥ 2.31 | Apache-2.0 | Klien HTTP |
| 7 | **ddgs** | ≥ 9.0 | MIT | Pencarian web DuckDuckGo |
| 8 | **beautifulsoup4** | ≥ 4.12 | MIT | Parsing HTML untuk pembaca web |
| 9 | **piper-tts** | ≥ 1.3 | **GPL-3.0-or-later** ⚠️ | Mesin TTS offline |
| 10 | **faster-whisper** | ≥ 1.0 | MIT | Mesin STT offline |
| 11 | **CTranslate2** (ketergantungan #10) | — | MIT | Backend inferensi |
| 12 | **av (PyAV)** | av>=14.0.0 (requirements.txt) | LGPL-2.1-or-later ⚠️ | Dekode audio untuk Whisper |
| 13 | **huggingface_hub** | ≥ 0.23 | Apache-2.0 | Unduh model |
| 14 | **litellm** | terbaru | MIT | Proxy LLM multi-provider (layanan terpisah) |
| 15 | **vis-network** (CDN) | 9.x | **Apache-2.0 ATAU MIT** | Visualisasi mind map (JS sisi browser) |
| 16 | **Model: `id_ID-news_tts-medium`** (suara Piper) | — | MIT (per rhasspy/piper-voices) | Suara TTS Indonesia |
| 17 | **Model: `en_US-lessac-medium`** (suara Piper) | — | MIT (per rhasspy/piper-voices) | Suara TTS Inggris |
| 18 | **Model: `Systran/faster-whisper-small`** | — | MIT (bobot Whisper OpenAI, MIT) | Model STT multibahasa |
| 19 | **Paket distro Linux** (curl, ca-certificates, …) | — | lisensi distro masing-masing | Utilitas sistem via `install.sh` |
| 20 | **pypdf** | `pypdf>=5.0` | BSD-3-Clause | Ekstraksi dan pembacaan teks PDF |
| 21 | **Gunicorn** | `gunicorn>=22.0` | MIT | Server aplikasi WSGI untuk Django |
| 22 | **Express** | 5.1.0 | MIT | Server statis frontend React dan proxy |
| 23 | **http-proxy-middleware** | 3.0.5 | MIT | Proxy dari server frontend ke backend Django |
| 24 | **React** | 19.1.0 | MIT | Runtime UI frontend |
| 25 | **React DOM** | 19.1.0 | MIT | Renderer React untuk browser |
| 26 | **Three.js** | 0.177.0 | MIT | Adegan 3D dan efek visual opsional |
| 27 | **Vite** | 6.3.5 | MIT | Tool build dan pengembangan frontend |
| 28 | **Berkas font Google Fonts** (WOFF2) | rilis upstream saat ini | Lisensi upstream setiap keluarga font; sering OFL-1.1, tetap wajib diverifikasi | Aset font TTS lokal/offline |
| 29 | **Tabler Icons** | Artwork launcher turunan upstream | MIT | Ikon launcher desktop SIFO; notice dan teks izin dicantumkan di bawah |

### ⚠️ Catatan dampak lisensi

**ID —** Dua komponen berlisensi *copyleft/weak-copyleft*:

- **piper-tts (GPL-3.0-or-later)**: dipakai sebagai pustaka Python. Jika Anda **mendistribusikan** proyek ini *beserta* piper-tts (misalnya installer terpaket, image Docker, atau appliance), distribusi gabungan harus mematuhi GPL-3.0 untuk komponen tersebut — penerima berhak mendapatkan kode sumber dan hak GPL untuk piper-tts. Menjalankannya secara pribadi di mesin sendiri tidak menimbulkan kewajiban apa pun. Dokumentasi dan teks UI proyek ini tetap CC BY-SA 4.0 apa pun yang terjadi.
- **PyAV (LGPL-2.1-or-later)**: ditautkan secara dinamis; jaga agar tetap dapat diganti dan sertakan teks lisensinya saat redistribusi.

**Berkas model Ollama** yang Anda tarik (LFM3, Granite, Qwen, Ministral, dsb.) membawa lisensi yang ditetapkan masing-masing penerbit model di Hugging Face / Ollama — **periksa kartu model masing-masing sebelum mendistribusikan ulang bobot model**. Proyek ini tidak menyertakan bobot model apa pun.

## Tabler Icons (MIT) — SIFO desktop launcher icon / Ikon launcher desktop SIFO

The brain-circuit motif in the SIFO Super Chat desktop launcher is derived from
Tabler Icons: https://github.com/tabler/tabler-icons

Copyright (c) 2020-2026 Paweł Kuna

MIT License

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.


## Component boundaries, assets and completeness / Batas komponen, aset, dan kelengkapan

### Project-owned areas / Bagian milik proyek

| Area | What it contains | License status in this repository |
|---|---|---|
| Backend application | Django app, API views, provider integration, debate engine, knowledge/SQLite orchestration, file and voice endpoints | **No explicit source-code license declaration found**; do not assume CC BY-SA or another license for executable code |
| Frontend application | React workspace, JSX, CSS, Vite configuration, Express proxy/server | **No explicit source-code license declaration found** |
| Install and operations | Shell installers, service managers, desktop launcher scripts, uninstaller, system profiles | **No explicit source-code license declaration found** |
| Documentation | README, HELP, guides, written explanations | CC BY-SA 4.0 as stated in LICENSE.md |
| Source comments and UI strings | Original comments and user-facing strings | CC BY-SA 4.0 as stated in LICENSE.md |
| Desktop launcher icon artwork | Tabler-derived brain/circuit artwork | MIT; preserve the copyright and permission notice above |

**Important:** CC BY-SA 4.0 is currently stated for documentation, comments and UI text. It is not a substitute for an explicit license covering the executable application source code. A maintainer must select and add a source-code license before claiming that the whole SIFO codebase is open source under a particular license.

### Runtime and frontend packages / Paket runtime dan frontend

The direct dependencies listed above are read from the current `requirements.txt` and `frontend/package.json`. Version ranges such as `>=` are not exact locked versions. The repository currently does not provide a complete reproducible lockfile for the Python dependency graph, and the frontend lockfile was not present at the inspected path. Therefore this table is a maintained direct-dependency inventory plus selected known transitive dependencies, **not a complete Software Bill of Materials (SBOM)**. Transitive packages installed by pip/npm and distro packages must retain their own license files/notices.

### Fonts / Lisensi font

The font catalog in `frontend/src/tts-fonts.json` contains family names, not the font binaries or their license grants. `frontend/scripts/prepare-offline-fonts.mjs` fetches WOFF2 files from Google Fonts during the frontend prebuild and stores them locally under `frontend/public/fonts/tts/`. Once downloaded and redistributed, each actual font file remains governed by its own upstream family license and copyright notice. Do not describe all 100 family names as having one universal license. Verify the license for each font family and include the corresponding OFL, Apache, Ubuntu Font Licence or other upstream license text where applicable. If a font cannot be verified, do not redistribute that font binary.

### AI models and voice assets / Model AI dan aset suara

- Ollama is a runtime, not a blanket license for models downloaded through it. Each model publisher sets the license for its model weights, tokenizer and related assets. Record the exact model name/revision and license from the publisher's model card before redistribution.
- Piper is the TTS engine; an individual Piper voice model is a separate asset with its own upstream model card/license. Do not infer that every voice in the remote Piper catalog is MIT. Check the selected voice's exact upstream metadata.
- faster-whisper is the inference software. The downloaded Whisper model weights are a separate artifact; verify the exact model repository and revision license.
- The project does not claim ownership or relicense model weights, voice files, tokenizer files or downloaded font binaries.

### External services and OS packages / Layanan eksternal dan paket OS

Ollama, LiteLLM, Hermes, OpenCode, cloud AI providers, Google Fonts and Hugging Face are independently installed, downloaded or accessed services. Their licenses/terms apply to their own software, hosted services, APIs and assets. Debian/GNU/Linux packages installed by the installer retain the license of each distribution package. A reference or integration in SIFO does not transfer ownership or license those services.

### Verification and redistribution checklist / Checklist verifikasi

Before publishing a release, update this inventory against the actual installed versions and generated assets:

1. Record exact Python and npm dependency versions from the installed environment and generate a complete SBOM (including transitive packages).
2. Check every font binary in `frontend/public/fonts/tts/` against its upstream family license; include required notices.
3. Record each downloaded Piper voice and Whisper/Ollama model by exact repository, revision and license.
4. Include license texts/notices for all redistributed binaries and assets.
5. Re-check GPL/LGPL obligations for packages included in a combined installer or image; distribution method matters.
6. Do not label the whole source tree as MIT, GPL, CC BY-SA or another license until the maintainers explicitly license the executable source code.


## Bahasa Indonesia — Batas komponen, aset, dan kelengkapan

### Bagian yang dimiliki proyek

| Bagian | Isi | Status lisensi dalam repositori |
|---|---|---|
| Aplikasi backend | Aplikasi Django, API, integrasi provider, mesin debat, orkestrasi knowledge/SQLite, endpoint berkas dan suara | Belum ditemukan deklarasi lisensi kode sumber yang eksplisit |
| Aplikasi frontend | Workspace React, JSX, CSS, konfigurasi Vite, proxy/server Express | Belum ditemukan deklarasi lisensi kode sumber yang eksplisit |
| Instalasi dan operasional | Installer shell, pengelola layanan, skrip launcher desktop, uninstaller, profil sistem | Belum ditemukan deklarasi lisensi kode sumber yang eksplisit |
| Dokumentasi | README, HELP, panduan dan penjelasan tertulis | CC BY-SA 4.0 sesuai LICENSE.md |
| Komentar kode dan teks UI | Komentar asli dan teks yang ditampilkan kepada pengguna | CC BY-SA 4.0 sesuai LICENSE.md |
| Artwork ikon launcher desktop | Artwork sirkuit otak turunan Tabler | MIT; pertahankan pemberitahuan hak cipta dan izin |

**Penting:** CC BY-SA 4.0 saat ini dinyatakan berlaku untuk dokumentasi, komentar, dan teks UI. Lisensi tersebut bukan pengganti lisensi perangkat lunak eksplisit untuk kode aplikasi yang dapat dieksekusi. Pengelola harus memilih lisensi kode sumber sebelum menyatakan seluruh kode SIFO sebagai perangkat lunak open source di bawah lisensi tertentu.

### Paket runtime dan frontend

Dependensi langsung diambil dari requirements.txt dan frontend/package.json. Rentang versi seperti >= bukan versi terkunci yang presisi. Repositori belum menyediakan lockfile Python lengkap yang dapat mereproduksi seluruh dependency graph, dan lockfile frontend tidak ditemukan pada lokasi yang diperiksa. Karena itu tabel ini adalah inventaris dependensi langsung dan beberapa dependensi transitif yang diketahui, bukan SBOM lengkap. Paket transitif pip/npm dan paket distro tetap harus mempertahankan berkas lisensi/noticenya masing-masing.

### Font

Katalog font pada frontend/src/tts-fonts.json berisi nama keluarga font, bukan berkas font atau pemberian lisensinya. Script frontend/scripts/prepare-offline-fonts.mjs mengambil WOFF2 dari Google Fonts saat prebuild frontend dan menyimpannya di frontend/public/fonts/tts/. Setiap berkas font tetap mengikuti lisensi dan pemberitahuan hak cipta keluarga font upstream masing-masing. Jangan menganggap seluruh nama font memiliki satu lisensi yang sama. Verifikasi setiap keluarga font dan sertakan teks lisensi OFL, Apache, Ubuntu Font Licence, atau lisensi lain yang sesuai. Jangan distribusikan font yang lisensinya belum dapat diverifikasi.

### Model AI dan aset suara

- Ollama adalah runtime, bukan lisensi umum untuk semua model yang diunduh melalui Ollama. Setiap penerbit menetapkan lisensi bobot model, tokenizer, dan aset terkait. Catat nama model/revisi serta lisensi dari model card sebelum redistribusi.
- Piper adalah mesin TTS; setiap model suara Piper merupakan aset terpisah dengan model card/lisensi upstream sendiri. Jangan menganggap semua suara otomatis berlisensi MIT.
- faster-whisper adalah perangkat lunak inferensi. Bobot model Whisper yang diunduh merupakan artefak terpisah; verifikasi lisensi repositori dan revisi model yang tepat.
- Proyek tidak mengklaim kepemilikan atau melisensikan ulang bobot model, berkas suara, tokenizer, maupun font yang diunduh.

### Layanan eksternal dan paket OS

Ollama, LiteLLM, Hermes, OpenCode, provider AI cloud, Google Fonts, dan Hugging Face merupakan perangkat lunak/layanan yang dipasang, diunduh, atau diakses secara terpisah. Lisensi/ketentuan masing-masing berlaku untuk perangkat lunak, layanan hosted, API, dan asetnya. Paket Debian/GNU/Linux yang dipasang installer tetap mengikuti lisensi setiap paket distribusi. Integrasi SIFO tidak memindahkan kepemilikan maupun lisensi layanan tersebut.

### Checklist verifikasi dan redistribusi

Sebelum menerbitkan rilis, perbarui inventaris berdasarkan versi yang benar-benar terpasang dan aset hasil build:

1. Catat versi Python dan npm yang presisi, lalu buat SBOM lengkap termasuk dependensi transitif.
2. Periksa setiap berkas font di frontend/public/fonts/tts/ berdasarkan lisensi upstream dan sertakan notice yang diwajibkan.
3. Catat setiap suara Piper serta model Whisper/Ollama berdasarkan repositori, revisi, dan lisensi yang tepat.
4. Sertakan teks lisensi/notice untuk semua binary dan aset yang didistribusikan.
5. Periksa ulang kewajiban GPL/LGPL untuk paket yang disertakan dalam installer atau image gabungan; metode distribusi berpengaruh.
6. Jangan menyebut seluruh source tree berlisensi MIT, GPL, CC BY-SA, atau lisensi lain sampai pengelola menetapkan lisensi kode aplikasi secara eksplisit.

Teks lisensi resmi MIT Tabler dipertahankan dalam bahasa aslinya agar pemberitahuan hukum upstream tidak diubah. Penjelasan dan panduan tersedia dalam Bahasa Indonesia dan English.


## Browser automation engines / Mesin otomatisasi browser

These are optional test/browser integrations. They are not bundled into the SIFO installer and are not imported by the core chat runtime.

- **Patchright** — Chromium-only patched Playwright driver. The driver and its Python package are Apache-2.0; preserve upstream notices when redistributing. This optional adapter is selected with `SIFO_BROWSER_ENGINE=patchright`. Upstream: https://github.com/Kaliiiiiiiiii-Vinyzu/patchright and https://github.com/Kaliiiiiiiiii-Vinyzu/patchright-python.
- **Invisible Playwright** — patched Firefox wrapper. Current upstream package `invisible_playwright==0.63.1` requires Python >=3.11 and depends on `invisible_core==73.87.0`; it downloads a patched Firefox binary separately (upstream documents approximately 262 MB download / 550 MB unpacked on Linux x86_64). Its current wrapper/core code is PolyForm Noncommercial 1.0.0 with an additional case-specific commercial permission; a production/commercial rollout must satisfy that permission before use. The vendored Playwright client retains Apache-2.0 and other retained MIT components keep their own notices. This backend is opt-in only via `SIFO_BROWSER_ENGINE=invisible` and is not automatically installed. Upstream: https://github.com/oss-invisible/playwright and https://github.com/oss-invisible/core.
- **Playwright** — remains the default open test API and the existing Chromium E2E baseline. Do not interpret engine-selection tests as a production web-content bypass or as a guarantee of avoiding CAPTCHA/anti-bot decisions.

Each engine is loaded explicitly. If the selected optional package or browser binary is missing, the test should fail/skip with an actionable message; it must not silently substitute another engine.
