# 🦉 SIFO Super Chat

**Your AI workspace. Your tools. Your way.**  
**Ruang kerja AI milik Anda. Pilih alatnya. Atur cara kerjanya.**

SIFO Super Chat brings AI chat, research, voice, coding assistance, and knowledge organization into one self-hosted workspace for GNU/Linux. Use a supported AI model on your own computer, connect an online AI service, or combine the tools that fit your work.

SIFO Super Chat menyatukan chat AI, pencarian informasi, fitur suara, bantuan pemrograman, dan pengelolaan pengetahuan dalam satu ruang kerja yang dapat Anda kelola sendiri di GNU/Linux. Gunakan model AI lokal di komputer sendiri, hubungkan layanan AI online, atau gabungkan alat yang sesuai dengan kebutuhan.

---

## 🇬🇧 English

### What is SIFO Super Chat?

SIFO is a **self-hosted, local-first AI workspace**. It is not a single AI model. Think of it as a home for the AI tools you use: one place to ask questions, explore ideas, create content, work on code, use your voice, and keep useful work organized.

You choose the AI behind it. SIFO can work with supported local models through **Ollama**, or with supported online providers when you configure them. The available experience depends on the model, provider, hardware, and optional components you install.

### What can you do with it?

- **Ask, learn, and research** — chat with AI and use web research when enabled.
- **Work with AI together** — use the AI Collaborator and multi-model discussions to explore a problem from different angles.
- **Build and improve software** — use Code Studio, coding assistance, and reusable skills.
- **Speak and listen** — use speech recognition and text-to-speech when the required local voice models are installed.
- **Keep work organized** — access chat history, manage files, and organize selected knowledge and work records with SQLite and Git.

### Why use SIFO?

- **Choice:** use local AI, supported online services, or a mix of both.
- **Control:** run the workspace on infrastructure you manage and choose which optional services to enable.
- **Continuity:** keep useful conversations and work information organized instead of scattering everything across separate tools.
- **One workspace:** bring everyday AI tasks, research, voice, and coding workflows together.

### A useful thing to know

SIFO is the workspace that connects the tools; the AI model is supplied by Ollama or another configured provider. When you use an online provider or web search, the relevant prompts or search queries may leave your machine and be processed by that service. **Local-first does not automatically mean every feature works offline.** Review the privacy and security guides before enabling network access.

### Get started

The main installer targets Debian/Ubuntu systems that use APT. Its fixed **SIFO Core** route installs **SIFO Super Chat + Ollama Vulkan + LiteLLM**:

```bash
sudo bash install.sh
```

If Ollama is already installed, its binary and local models are reused. Existing model tags are preserved, a matching SIFO LiteLLM unit is kept, and healthy services are not restarted when their managed configuration is already correct. The main installer does not install, stop, disable or configure Hermes, OpenCode or LAN Bridge.

For a separate SIFO-only installation **without adding Ollama or LiteLLM**, use:

```bash
sudo bash install-sifo-super-chat.sh
```

Configure and activate the AI provider you intend to use in SIFO before starting chat.

Start with the user guide for prerequisites and setup:

- [User guide and getting started](HELP.md)
- [Detailed technical reference](TECHNICAL-REFERENCE.md)

For release readiness, review the [Release & Verification Checklist](docs/RELEASE-CHECKLIST.md). The project is actively developed; automated checks alone do not replace testing on your own machine.

---

## 🇮🇩 Bahasa Indonesia

### Apa itu SIFO Super Chat?

SIFO adalah **ruang kerja AI yang dikelola sendiri dan mengutamakan penggunaan lokal** (*self-hosted, local-first*). SIFO bukan satu model AI. Bayangkan SIFO sebagai tempat untuk mengumpulkan berbagai alat AI yang Anda gunakan: bertanya, mencari informasi, mengembangkan ide, membuat konten, mengerjakan kode, menggunakan suara, dan menyimpan hasil pekerjaan agar lebih tertata.

Anda dapat memilih AI yang menjalankannya. SIFO mendukung model lokal melalui **Ollama**, serta berbagai layanan AI online yang dikonfigurasi. Kemampuan yang tersedia bergantung pada model, penyedia layanan, perangkat keras, dan komponen tambahan yang dipasang.

### Apa yang bisa dilakukan?

- **Bertanya, belajar, dan mencari informasi** — berdiskusi dengan AI dan menggunakan pencarian web ketika diaktifkan.
- **Bekerja bersama AI** — menggunakan AI Collaborator dan diskusi beberapa model untuk melihat persoalan dari berbagai sudut.
- **Membuat dan mengembangkan perangkat lunak** — menggunakan Code Studio, bantuan pemrograman, dan kumpulan skill yang dapat digunakan kembali.
- **Berbicara dan mendengarkan** — menggunakan pengenalan ucapan dan pembacaan teks ketika model suara lokal yang diperlukan sudah dipasang.
- **Menata pekerjaan** — membuka riwayat chat, mengelola berkas, serta merapikan pengetahuan dan catatan pekerjaan tertentu dengan SQLite dan Git.

### Apa manfaatnya?

- **Bebas memilih:** gunakan AI lokal, layanan online yang didukung, atau kombinasi keduanya.
- **Lebih terkendali:** jalankan ruang kerja pada perangkat atau server yang Anda kelola dan pilih sendiri layanan tambahan yang ingin diaktifkan.
- **Pekerjaan lebih tertata:** simpan percakapan dan informasi penting agar tidak tercecer di banyak aplikasi.
- **Satu tempat untuk banyak kebutuhan:** gabungkan chat, riset, suara, dan alur kerja pemrograman dalam satu ruang kerja.

### Hal penting yang perlu diketahui

SIFO adalah ruang kerja yang menghubungkan berbagai alat; model AI disediakan oleh Ollama atau layanan lain yang Anda konfigurasi. Ketika memakai penyedia AI online atau pencarian web, prompt atau kata pencarian terkait dapat dikirim ke layanan tersebut. **Mengutamakan penggunaan lokal bukan berarti seluruh fitur otomatis dapat berjalan tanpa internet.** Baca panduan privasi dan keamanan sebelum membuka akses jaringan.

### Mulai menggunakan SIFO

Installer utama mendukung Debian/Ubuntu berbasis APT. Jalur **SIFO Core** utamanya memasang **SIFO Super Chat + Ollama Vulkan + LiteLLM**:

```bash
sudo bash install.sh
```

Jika Ollama sudah terpasang, binary dan model lokalnya digunakan kembali. Tag model yang sudah ada tidak dihapus atau diganti, unit LiteLLM SIFO yang sudah sesuai dipertahankan, dan layanan sehat tidak direstart bila konfigurasi terkelolanya sudah cocok. Installer utama tidak memasang, menghentikan, menonaktifkan atau mengubah Hermes, OpenCode, maupun LAN Bridge.

Untuk instalasi SIFO saja **tanpa menambahkan Ollama atau LiteLLM**, gunakan installer terpisah:

```bash
sudo bash install-sifo-super-chat.sh
```

Konfigurasikan provider AI yang ingin digunakan melalui pengaturan SIFO sebelum mengirim chat.

Mulailah dari panduan pengguna untuk melihat persyaratan dan langkah pemasangan:

- [Panduan pengguna dan cara memulai](HELP.md)
- [Referensi teknis lengkap](TECHNICAL-REFERENCE.md)

Sebelum digunakan untuk lingkungan produksi, periksa [Checklist Rilis dan Verifikasi](docs/RELEASE-CHECKLIST.md). Proyek ini masih aktif dikembangkan; pemeriksaan otomatis tetap perlu dilengkapi pengujian pada perangkat yang akan digunakan.

---

## Documentation / Dokumentasi

| Guide | What it covers / Isi |
|---|---|
| [User Guide — HELP.md](HELP.md) | First login, navigation, and everyday use / Login pertama, navigasi, dan penggunaan sehari-hari |
| [SIFO-only Installer](docs/INSTALL-SIFO-ONLY.md) | Standalone installation without companion AI runtimes / Instalasi mandiri tanpa runtime AI pendamping |
| [Technical Reference](TECHNICAL-REFERENCE.md) | The full detailed guide retained from the previous README / Panduan rinci dari README versi sebelumnya |
| [Provider Configuration](docs/PROVIDER-CONFIGURATION.md) | Local and online AI providers / Penyedia AI lokal dan online |
| [Code Studio](docs/CODE-STUDIO.md) | Coding workspace and its safety limits / Ruang kerja pemrograman dan batas keamanannya |
| [Voice Studio](docs/VOICE-STUDIO.md) | Voice models and speech features / Model suara dan fitur ucapan |
| [Web Research & Media Search](docs/WEB-RESEARCH-AND-MEDIA.md) | Wikipedia and source-page research, YouTube-first video search, multi-platform audio, image downloads and 7z archives / Riset Wikipedia dan halaman sumber, video YouTube, audio multi-platform, unduhan gambar dan arsip 7z |
| [UI/UX Guide](docs/UI-UX-GUIDE.md) | Interface, layout, and preferences / Antarmuka, tata letak, dan preferensi |
| [Git + SQLite Orchestrator](ORCHESTRATOR.md) | Knowledge storage, versioning, and recovery / Penyimpanan pengetahuan, versi, dan pemulihan |
| [Three-store Orchestrator](docs/THREE-STORE-ORCHESTRATOR.md) | Technical design for work tracking / Rancangan teknis pencatatan pekerjaan |
| [Security Policy](SECURITY.md) | Security boundaries and account protection / Batas keamanan dan perlindungan akun |
| [LAN Multi-user Setup](LAN-MULTIUSER.md) | Access from trusted local networks / Akses melalui jaringan lokal tepercaya |
| [Release Checklist](docs/RELEASE-CHECKLIST.md) | Checks before deployment / Pemeriksaan sebelum penerapan |
| [License](LICENSE.md) · [Third-party notices](THIRD-PARTY-NOTICES.md) | Documentation and component licensing / Lisensi dokumentasi dan komponen |

---

**Project:** [SIFO Super Chat on GitHub](https://github.com/realsifocopypaste333/sifo-super-chat)

