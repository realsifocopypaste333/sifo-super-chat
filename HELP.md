# ❓ SIFO Super Chat — Complete Help / Bantuan Lengkap

> 📄 Licensed under CC BY-SA 4.0 / Dilisensikan di bawah CC BY-SA 4.0 — see [LICENSE.md](LICENSE.md). Component licenses: [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

---

# 🇬🇧 ENGLISH

## A. First 5 minutes

1. **Open** `http://127.0.0.1:7779`.
2. **Pick a brain**: header dropdown → `Ollama — lfm3:latest` (or any installed model). Models without API keys are greyed out.
3. **Pick language** 🌐 (EN/ID) and **theme** 🌙/☀️ — both are remembered by your browser.
4. Type a question in 💬 Chat, press Enter.

## B. Chat tab (💬)

| You want to… | Do this |
|---|---|
| Ask something | Type in the box, Enter. The AI checks local memory first, then web search if needed. |
| Know what the AI did | Read the trace under the answer: `🧠 brain • 🛠️ tool: query • 💡/🧠 learning status`. |
| Speak instead of typing | Click 🎤, talk, click again to stop → your speech is transcribed offline and sent. |
| Listen to an answer | Click 🔊 Dengarkan → karaoke player appears at the bottom. |
| Add your own notes | Create a note in any repo under `vaults/` (a `.md` file), then click **🔄 Sync** — it enters memory + Mind Map. `[[Links]]` and `#tags` in notes become Mind Map relations. |

### Karaoke player controls
- **▶ Play** — resume playback.
- **⏸ Pause** — freeze audio + subtitle highlight.
- **⏹ Stop** — back to the beginning, subtitles reset.
- **✕ Close** — stop and hide the player.
- The glowing line = currently spoken segment; auto-scroll follows the voice.

## C. Mind Map tab (🗺️)

- **Node size** = relation weight (how often the concept appears/is used).
- **Click a node** → the underlying note opens below the graph.
- **🔄 Sync Multi-Git** — scans every Git repo inside `vaults/` (except `core-brain`), imports new/changed `.md` files (unchanged files are skipped via hash), rebuilds embeddings, and commits a fresh `knowledge_dump.sql` + `MINDMAP.md` into `vaults/core-brain`.

## D. Debat AI tab (🤝)

1. Write a **topic** (e.g., *"Is local AI better than cloud AI?"*).
2. **Select 2+ brains** from the chips (Ollama models appear automatically; LiteLLM aliases appear if the proxy runs).
3. Choose **rounds** (1–3) → **🚀 Mulai Debat**.
4. Watch live progress ("Ronde 1/2: ollama:lfm3:latest sedang berpikir…"). The transcript builds up as each brain answers.
5. When it ends: transcript → `vaults/debat/` (Git commit), final synthesis → learned into SQLite + Mind Map, debate archived (click **lihat** in Riwayat to reopen).

## E. Skills tab (🧩)

**Create a skill**: name (slug) → type → description → definition → **💾 Simpan**. It is committed to Git instantly.

| Type | Definition format | Runs as |
|---|---|---|
| `shell` | one shell command | `subprocess` (60 s timeout) |
| `python` | Python code | `exec` with `input`, `prev` variables and captured `print` |
| `prompt` | prompt text for the active LLM | LLM call, answer returned |
| `pipeline` | JSON array `[{"skill":"name","input":"…"}]` | sequential orchestration; each step gets `{{prev}}` = previous output |

- Placeholders: `{{input}}` = what you type when running; `{{prev}}` = output of the previous step.
- **▶** runs a skill with your input; results and duration are logged in the run history.
- **🔄 Sync dari Git** re-reads `vaults/skills/*.json` into SQLite — edit files in any editor, then sync.
- **✨ Tambah skill contoh** adds 5 ready examples, including a 2-step orchestration pipeline.

## F. Berkas tab (📁)

- **Upload**: drag files onto the dashed zone (or click). Any type, up to `MAX_UPLOAD_MB`.
- **👁** preview text files • **⬇** download • **🗑** delete.
- Everything is committed to `vaults/berkas/` (Git) and indexed in SQLite.

## G. Terminal tab (⌨️)

- Type any GNU/Linux command, Enter. `[ok]` / `[gagal]` / `[blocked]` status is shown per command.
- Default `restricted` mode permits only a small single-command allowlist; shell operators and arbitrary file reads are blocked. To change: edit `.env` → `CLI_MODE=open|off` → restart.
- Every command is stored in the run history (SQLite).

## H. API cheat sheet (for scripting)

```
GET  /api/stats/                  counts: notes, relations, repos
GET  /api/peta/                   mind map nodes/edges
POST /api/chat/                   {"message": "...", "riwayat": [...]}
POST /api/sync/                   rescan all vault repos
GET  /api/konfig/                 providers + active brain
POST /api/konfig/                 {"provider":"ollama","model":"lfm3:latest"}
POST /api/debat/mulai/            {"topik":"...","peserta":["ollama::lfm3:latest","litellm::granite-agent"],"ronde":2}
GET  /api/debat/status/?id=...    live debate progress
POST /api/suara/karaoke/          {"teks":"...","bahasa":"id"} → {audio_b64, timeline}
POST /api/suara/stt/              multipart field "audio" → {teks}
POST /api/skill/run/              {"nama":"...","input":"..."}
POST /api/cli/                    {"perintah":"uname -a"}
POST /api/file/upload/            multipart field "file"
GET  /api/file/download/?id=N
POST /api/shutdown/               stop all SIFO services (only when SIFO_ALLOW_SHUTDOWN=1)
```

## I. FAQ

**Q: Does anything leave my computer?**
A: Only what you send to cloud brains you explicitly selected. Ollama, embeddings, STT, TTS, skills, files — all local.

**Q: Can I add my own Ollama model?**
A: Just `ollama pull <model>` — it appears in every dropdown automatically.

**Q: The AI answered but nothing was learned. Why?**
A: The extractor decides the exchange contained no long-term-worthy fact (e.g., small talk). The reason is shown under the answer.

**Q: Where is "the brain" stored?**
A: `brain.db` (SQLite: notes, vectors, mind map, skills, runs, files, debates) + `vaults/` Git repos. Backup = copy both.

**Q: How do I reset the mind but keep skills?**
A: Delete `brain.db`, restart, click **🔄 Sync** (vaults) and **🔄 Sync dari Git** (skills).

---

# 🇮🇩 BAHASA INDONESIA

## A. 5 menit pertama

1. **Buka** `http://127.0.0.1:7779`.
2. **Pilih otak**: dropdown di header → `Ollama — lfm3:latest` (atau model apa pun yang terpasang). Model tanpa API key diabukan.
3. **Pilih bahasa** 🌐 (EN/ID) dan **tema** 🌙/☀️ — keduanya diingat oleh browser.
4. Ketik pertanyaan di 💬 Chat, tekan Enter.

## B. Tab Chat (💬)

| Kamu ingin… | Lakukan ini |
|---|---|
| Bertanya | Ketik di kotak, Enter. AI memeriksa memori lokal dulu, lalu web bila perlu. |
| Tahu apa yang AI lakukan | Baca jejak di bawah jawaban: `🧠 otak • 🛠️ alat: query • 💡/🧠 status belajar`. |
| Bicara daripada mengetik | Klik 🎤, bicara, klik lagi untuk berhenti → suaramu ditranskripsi offline dan dikirim. |
| Mendengarkan jawaban | Klik 🔊 Dengarkan → pemutar karaoke muncul di bawah. |
| Menambah catatan sendiri | Buat file `.md` di repo mana pun di bawah `vaults/`, lalu klik **🔄 Sync** — masuk ke memori + Mind Map. `[[Tautan]]` dan `#tag` di catatan menjadi relasi Mind Map. |

### Tombol pemutar karaoke
- **▶ Play** — lanjutkan pemutaran.
- **⏸ Pause** — bekukan audio + sorotan subtitle.
- **⏹ Stop** — kembali ke awal, subtitle direset.
- **✕ Tutup** — berhenti dan sembunyikan pemutar.
- Baris menyala = segmen yang sedang dibacakan; auto-scroll mengikuti suara.

## C. Tab Mind Map (🗺️)

- **Ukuran node** = bobot relasi (sering muncul/dipakai).
- **Klik node** → catatan asalnya terbuka di bawah grafik.
- **🔄 Sync Multi-Git** — memindai semua repo Git di `vaults/` (kecuali `core-brain`), mengimpor file `.md` baru/berubah (yang tak berubah dilewati via hash), membangun ulang embedding, dan commit `knowledge_dump.sql` + `MINDMAP.md` segar ke `vaults/core-brain`.

## D. Tab Debat AI (🤝)

1. Tulis **topik** (misal: *"Apakah AI lokal lebih baik daripada AI cloud?"*).
2. **Pilih 2+ otak** dari chip (model Ollama muncul otomatis; alias LiteLLM muncul bila proxy jalan).
3. Pilih **ronde** (1–3) → **🚀 Mulai Debat**.
4. Lihat progres langsung ("Ronde 1/2: ollama:lfm3:latest sedang berpikir…"). Transkrip terbangun saat tiap otak menjawab.
5. Saat selesai: transkrip → `vaults/debat/` (commit Git), sintesis akhir → dipelajari ke SQLite + Mind Map, debat diarsipkan (klik **lihat** di Riwayat untuk membuka lagi).

## E. Tab Skills (🧩)

**Buat skill**: nama (slug) → tipe → deskripsi → definisi → **💾 Simpan**. Langsung ter-commit ke Git.

| Tipe | Format definisi | Dijalankan sebagai |
|---|---|---|
| `shell` | satu perintah shell | `subprocess` (timeout 60 dtk) |
| `python` | kode Python | `exec` dengan variabel `input`, `prev` dan `print` yang ditangkap |
| `prompt` | teks prompt untuk LLM aktif | panggilan LLM, jawaban dikembalikan |
| `pipeline` | array JSON `[{"skill":"nama","input":"…"}]` | orkestrasi berurutan; tiap langkah dapat `{{prev}}` = output sebelumnya |

- Placeholder: `{{input}}` = yang kamu ketik saat menjalankan; `{{prev}}` = output langkah sebelumnya.
- **▶** menjalankan skill dengan inputmu; hasil dan durasi dicatat di riwayat.
- **🔄 Sync dari Git** membaca ulang `vaults/skills/*.json` ke SQLite — edit file di editor mana pun, lalu sync.
- **✨ Tambah skill contoh** menambah 5 contoh siap pakai, termasuk pipeline orkestrasi 2 langkah.

## F. Tab Berkas (📁)

- **Unggah**: seret berkas ke zona putus-putus (atau klik). Jenis apa pun, hingga `MAX_UPLOAD_MB`.
- **👁** pratinjau berkas teks • **⬇** unduh • **🗑** hapus.
- Semua ter-commit ke `vaults/berkas/` (Git) dan terindeks SQLite.

## G. Tab Terminal (⌨️)

- Ketik perintah GNU/Linux apa pun, Enter. Status `[ok]` / `[gagal]` / `[blocked]` tampil per perintah.
- Mode default `restricted` hanya mengizinkan daftar kecil perintah tunggal; operator shell dan pembacaan file arbitrer diblokir. Untuk mengubah: edit `.env` → `CLI_MODE=open|off` → restart.
- Setiap perintah tersimpan di riwayat eksekusi (SQLite).

## H. Lembar contekan API (untuk skrip)

```
GET  /api/stats/                  jumlah: catatan, relasi, repo
GET  /api/peta/                   node/relasi mind map
POST /api/chat/                   {"message": "...", "riwayat": [...]}
POST /api/sync/                   pindai ulang semua repo vault
GET  /api/konfig/                 provider + otak aktif
POST /api/konfig/                 {"provider":"ollama","model":"lfm3:latest"}
POST /api/debat/mulai/            {"topik":"...","peserta":["ollama::lfm3:latest","litellm::granite-agent"],"ronde":2}
GET  /api/debat/status/?id=...    progres debat langsung
POST /api/suara/karaoke/          {"teks":"...","bahasa":"id"} → {audio_b64, timeline}
POST /api/suara/stt/              multipart field "audio" → {teks}
POST /api/skill/run/              {"nama":"...","input":"..."}
POST /api/cli/                    {"perintah":"uname -a"}
POST /api/file/upload/            multipart field "file"
GET  /api/file/download/?id=N
POST /api/shutdown/               stop all SIFO services (only when SIFO_ALLOW_SHUTDOWN=1)
```

## I. FAQ

**T: Apakah ada data yang keluar dari komputerku?**
J: Hanya yang kamu kirim ke otak cloud yang kamu pilih sendiri. Ollama, embedding, STT, TTS, skill, berkas — semuanya lokal.

**T: Bisa menambah model Ollama sendiri?**
J: Tinggal `ollama pull <model>` — otomatis muncul di semua dropdown.

**T: AI menjawab tapi tidak ada yang dipelajari. Kenapa?**
J: Ekstraktor menilai percakapan tidak memuat fakta layak simpan jangka panjang (misal basa-basi). Alasannya tampil di bawah jawaban.

**T: "Otak" disimpan di mana?**
J: `brain.db` (SQLite: catatan, vektor, mind map, skill, riwayat, berkas, debat) + repo Git `vaults/`. Backup = salin keduanya.

**T: Bagaimana mereset pikiran tapi menyimpan skill?**
J: Hapus `brain.db`, restart, klik **🔄 Sync** (vault) dan **🔄 Sync dari Git** (skill).

---

## J. Auto-detect, profiles, backup & restore (sistem_tool)

**Q: Ollama/LiteLLM/my systemd override already exist — will SIFO break them?**
A: No. `python3 sistem_tool.py status` shows each component as `[SAME]` / `[DIFFERENT]` / `[MISSING]`. If all `[SAME]`, just run the app. If something `[DIFFERENT]`, you decide: keep it or align with a profile. `install.sh` runs the same check and defaults to **SAFE** (existing untouched). Before any write, an automatic backup is stored in `backup/<timestamp>/` with `manifest.json` (SHA-256) — restore with `python3 sistem_tool.py restore`. All output is bilingual: add `-b en` or `-b id`.

**Q: Can I skip re-configuring every time?**
A: Yes — profiles. `sifo-laptop-4gb` (reference: VULKAN, flash-attention, 262144 context, memory guards, 7-model LiteLLM failover) and `sifo-default` (generic GPU/CPU). Apply with `python3 sistem_tool.py terapkan --profil <name> --mode aman|pakai-profil|interaktif -b en`. Set `PROFIL=<name>` for `install.sh` too.

---

## K. Service lifecycle, desktop shortcut & uninstaller (v7)

- **`sifo-ctl.sh`** — `start | stop | restart | status | foreground | open`, bilingual + spinner. `stop` only stops what SIFO launched itself (flags `run/*.kita`); your own/systemd Ollama is never touched.
- **Close web → everything stops** — use `bash sifo-ctl.sh foreground`, or the **⏻** button in the web header (`POST /api/shutdown/`, active only when `SIFO_ALLOW_SHUTDOWN=1`, which `sifo-ctl.sh` and the systemd units set automatically).
- **Desktop shortcut** — `bash sifo-desktop.sh` installs the "SIFO Super Chat" menu entry + icon for KDE Plasma, GNOME, MATE, Cinnamon, XFCE, LXQt, Budgie, with actions *Stop All Services* and *Service Status*. Remove: `--remove`. Check: `--status`.
- **Uninstaller** — `bash uninstaller.sh` (or `--ya`) removes only SIFO: the two `sifo-*.service` units, shortcut + icons, then (after confirmation) the project folder. **Ollama & LiteLLM are kept.**
- **Installer** — `bash install.sh` asks your language first (or `SIFO_LANG=en`/`SIFO_LANG=id`), is fully animated, and logs details to `install.log`.

---

## J. Deteksi otomatis, profil, backup & restore (sistem_tool)

**T: Ollama/LiteLLM/override systemd saya sudah ada — apakah SIFO akan merusaknya?**
J: Tidak. `python3 sistem_tool.py status` menampilkan tiap komponen sebagai `[SAMA]` / `[BEDA]` / `[TIDAK ADA]`. Kalau semua `[SAMA]`, tinggal jalan. Kalau ada yang `[BEDA]`, kamu yang putuskan: pertahankan punyamu atau samakan dengan profil. `install.sh` menjalankan pemeriksaan yang sama dan default-nya **AMAN** (yang sudah ada tidak disentuh). Sebelum menulis apa pun, backup otomatis disimpan di `backup/<timestamp>/` dengan `manifest.json` (SHA-256) — pulihkan dengan `python3 sistem_tool.py restore`. Semua output dua bahasa: tambahkan `-b id` atau `-b en`.

**T: Biar tidak atur dari awal terus?**
J: Pakai profil. `sifo-laptop-4gb` (referensi: VULKAN, flash-attention, context 262144, guard memori, failover 7 model LiteLLM) dan `sifo-default` (GPU umum/CPU). Terapkan dengan `python3 sistem_tool.py terapkan --profil <nama> --mode aman|pakai-profil|interaktif -b id`. Untuk `install.sh`, set `PROFIL=<nama>`.

---

## K. Siklus layanan, shortcut desktop & uninstaller (v7)

- **`sifo-ctl.sh`** — `start | stop | restart | status | foreground | open`, dua bahasa + spinner. `stop` hanya menghentikan yang diluncurkan SIFO sendiri (tanda `run/*.kita`); Ollama milikmu/systemd tidak pernah disentuh.
- **Web ditutup → semua mati** — pakai `bash sifo-ctl.sh foreground`, atau tombol **⏻** di header web (`POST /api/shutdown/`, hanya aktif saat `SIFO_ALLOW_SHUTDOWN=1`, yang di-set otomatis oleh `sifo-ctl.sh` dan unit systemd).
- **Shortcut desktop** — `bash sifo-desktop.sh` memasang entri menu "SIFO Super Chat" + ikon untuk KDE Plasma, GNOME, MATE, Cinnamon, XFCE, LXQt, Budgie, lengkap dengan aksi *Matikan Semua Layanan* dan *Status Layanan*. Hapus: `--remove`. Cek: `--status`.
- **Uninstaller** — `bash uninstaller.sh` (atau `--ya`) menghapus hanya SIFO: dua unit `sifo-*.service`, shortcut + ikon, lalu (setelah konfirmasi) folder proyek. **Ollama & LiteLLM tetap aman.**
- **Installer** — `bash install.sh` menanyakan bahasa lebih dulu (atau `SIFO_LANG=id`/`SIFO_LANG=en`), penuh animasi, dan mencatat detail ke `install.log`.
