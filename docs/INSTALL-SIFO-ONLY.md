# SIFO Super Chat — Standalone Installation

## English

The standalone installer deploys **SIFO Super Chat only** plus the components that belong to SIFO itself (Django/Node application, its Python and frontend dependencies, SQLite, and the internal Git/SQLite Orchestrator).

There are two equivalent ways to start the standalone installation.

**Recommended: choose it from the main installer.** From the repository directory, run:

```bash
sudo bash install.sh
```

Choose a language, select **3. SIFO Super Chat Standalone**, then select **1. SIFO Super Chat Only (Standalone)** in the submenu. The submenu defaults to **2. Back** as a safety measure; choose 1 to continue. Main-menu option 2 is the separate legacy SIFO Core (Ollama + LiteLLM), not the standalone installer.

**Direct route:** run the dedicated installer without opening the main menu:

```bash
sudo bash install-sifo-super-chat.sh
```

Both routes hand off to the same SIFO-only installer before the main installer's host-changing steps.

Optional switches:

- `--lang=id` or `--lang=en`: select installer language.
- `--skip-voice`: skip the optional Piper/Whisper voice model download prompt.
- `--no-desktop`: do not create desktop shortcuts.
- `--help`: show usage.

### What it does not install or manage

The standalone path does not install, start, stop, disable, remove, or configure:

- Ollama or an Ollama model server.
- LiteLLM proxy.
- Hermes Agent, Gateway, ContextCompressor runtime, or Web UI.
- OpenCode server/CLI.
- LAN Bridge or other companion stacks.

When those components already exist on the machine, they are left running and their service units/configuration are not edited. The installer replaces only the two SIFO-owned systemd units: `sifo-super-chat.service` and `sifo-git-orchestrator.service`. It does not invoke the full `install.sh` or ecosystem manager.

### AI provider setup

Standalone mode hides and rejects the local Ollama and LiteLLM providers. If the existing SIFO model setting points to Ollama or LiteLLM, the installer backs up `brain_config.json` and selects OpenAI as a direct-API starting point. Existing remote/custom provider settings and API keys are preserved. Add and activate a direct API key from the **Custom AI Models** page before sending AI chat requests.

The optional Hermes-style prompt compressor and Ollama-based vector embeddings are disabled. SIFO keeps its SQLite/Git records and full-text search (FTS); vector/semantic indexing is skipped rather than blocking vault synchronization or self-learning. Existing vector data is not deleted.

Voice model downloads are optional. Web/media features continue to use SIFO's own dependencies such as FFmpeg, yt-dlp and Deno; these are not AI-agent services.

### Service lifecycle

The standalone profile makes `sifo-ctl.sh start`, `stop`, `restart`, and `status` manage only SIFO and its internal Git/SQLite Orchestrator. The desktop Stop shortcut uses the same SIFO-only path.

The web service listens on port **7779**. Allow that port through the firewall only for networks that should access the application.

## Bahasa Indonesia

Installer mandiri memasang **SIFO Super Chat saja** beserta komponen yang memang diperlukan oleh aplikasi SIFO (aplikasi Django/Node, dependensi Python dan frontend, SQLite, serta Git/SQLite Orchestrator internal).

Jalankan dari direktori repository:

```bash
sudo bash install-sifo-super-chat.sh
```

Opsi tambahan:

- `--lang=id` atau `--lang=en`: pilih bahasa installer.
- `--skip-voice`: lewati tawaran unduhan model suara Piper/Whisper.
- `--no-desktop`: jangan buat shortcut desktop.
- `--help`: tampilkan bantuan.

### Yang tidak dipasang atau dikelola

Jalur mandiri ini tidak memasang, menjalankan, menghentikan, menonaktifkan, menghapus, atau mengonfigurasi:

- Ollama atau server model Ollama.
- LiteLLM proxy.
- Hermes Agent, Gateway, runtime ContextCompressor, atau Web UI.
- OpenCode server/CLI.
- LAN Bridge maupun stack pendamping lainnya.

Jika komponen tersebut sudah terpasang, installer membiarkannya tetap berjalan dan tidak mengubah unit layanan maupun konfigurasinya. Installer hanya mengganti dua unit systemd milik SIFO: `sifo-super-chat.service` dan `sifo-git-orchestrator.service`. Installer tidak memanggil `install.sh` penuh atau pengelola ekosistem.

### Pengaturan provider AI

Mode mandiri menyembunyikan dan menolak provider lokal Ollama dan LiteLLM. Jika pengaturan model SIFO sebelumnya menunjuk ke Ollama atau LiteLLM, installer membuat cadangan `brain_config.json` lalu memilih OpenAI sebagai titik awal API langsung. Pengaturan provider remote/custom dan API key yang sudah ada tetap dipertahankan. Sebelum mengirim chat AI, pilih provider API langsung, lalu tambahkan dan aktifkan API key melalui halaman **Custom AI Models**.

Prompt compressor bergaya Hermes dan embedding vektor berbasis Ollama dinonaktifkan. SIFO tetap menyimpan data melalui SQLite/Git dan menyediakan pencarian teks penuh (FTS); pembuatan indeks vektor/semantik dilewati agar sinkronisasi vault dan self-learning tetap berjalan. Data vektor lama tidak dihapus.

Unduhan model suara bersifat opsional. Fitur web/media tetap memakai dependensi milik SIFO seperti FFmpeg, yt-dlp, dan Deno; semuanya bukan layanan AI-agent.

### Pengelolaan layanan

Pada profil mandiri, perintah `sifo-ctl.sh start`, `stop`, `restart`, dan `status` hanya mengelola SIFO serta Git/SQLite Orchestrator internalnya. Shortcut desktop Stop memakai jalur khusus SIFO yang sama.

Layanan web menggunakan port **7779**. Buka akses firewall hanya untuk jaringan yang memang diizinkan mengakses aplikasi.
