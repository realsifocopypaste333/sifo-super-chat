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
| 12 | **av (PyAV)** | 12.3.0 | LGPL-2.1-or-later ⚠️ | Audio decode for Whisper |
| 13 | **huggingface_hub** | ≥ 0.23 | Apache-2.0 | Model download |
| 14 | **litellm** | latest | MIT | Multi-provider LLM proxy (separate service) |
| 15 | **vis-network** (CDN) | 9.x | **Apache-2.0 OR MIT** | Mind map visualization (browser-side JS) |
| 16 | **Model: `id_ID-news_tts-medium`** (Piper voice) | — | MIT (per rhasspy/piper-voices) | Indonesian TTS voice |
| 17 | **Model: `en_US-lessac-medium`** (Piper voice) | — | MIT (per rhasspy/piper-voices) | English TTS voice |
| 18 | **Model: `Systran/faster-whisper-small`** | — | MIT (OpenAI Whisper weights, MIT) | Multilingual STT model |
| 19 | **Linux distro packages** (curl, ca-certificates, …) | — | their distro licenses | System utilities via `install.sh` |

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
| 12 | **av (PyAV)** | 12.3.0 | LGPL-2.1-or-later ⚠️ | Dekode audio untuk Whisper |
| 13 | **huggingface_hub** | ≥ 0.23 | Apache-2.0 | Unduh model |
| 14 | **litellm** | terbaru | MIT | Proxy LLM multi-provider (layanan terpisah) |
| 15 | **vis-network** (CDN) | 9.x | **Apache-2.0 ATAU MIT** | Visualisasi mind map (JS sisi browser) |
| 16 | **Model: `id_ID-news_tts-medium`** (suara Piper) | — | MIT (per rhasspy/piper-voices) | Suara TTS Indonesia |
| 17 | **Model: `en_US-lessac-medium`** (suara Piper) | — | MIT (per rhasspy/piper-voices) | Suara TTS Inggris |
| 18 | **Model: `Systran/faster-whisper-small`** | — | MIT (bobot Whisper OpenAI, MIT) | Model STT multibahasa |
| 19 | **Paket distro Linux** (curl, ca-certificates, …) | — | lisensi distro masing-masing | Utilitas sistem via `install.sh` |

### ⚠️ Catatan dampak lisensi

**ID —** Dua komponen berlisensi *copyleft/weak-copyleft*:

- **piper-tts (GPL-3.0-or-later)**: dipakai sebagai pustaka Python. Jika Anda **mendistribusikan** proyek ini *beserta* piper-tts (misalnya installer terpaket, image Docker, atau appliance), distribusi gabungan harus mematuhi GPL-3.0 untuk komponen tersebut — penerima berhak mendapatkan kode sumber dan hak GPL untuk piper-tts. Menjalankannya secara pribadi di mesin sendiri tidak menimbulkan kewajiban apa pun. Dokumentasi dan teks UI proyek ini tetap CC BY-SA 4.0 apa pun yang terjadi.
- **PyAV (LGPL-2.1-or-later)**: ditautkan secara dinamis; jaga agar tetap dapat diganti dan sertakan teks lisensinya saat redistribusi.

**Berkas model Ollama** yang Anda tarik (LFM3, Granite, Qwen, Ministral, dsb.) membawa lisensi yang ditetapkan masing-masing penerbit model di Hugging Face / Ollama — **periksa kartu model masing-masing sebelum mendistribusikan ulang bobot model**. Proyek ini tidak menyertakan bobot model apa pun.

## Tabler Icons (MIT) — SIFO desktop launcher icon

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
