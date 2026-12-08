# 📦 Cara Upload ke GitLab / How to Upload to GitLab

Lisensi berkas ini / License for this file: CC BY-SA 4.0 (lihat / see [LICENSE.md](LICENSE.md))

---

## 🇮🇩 Bahasa Indonesia

1. **Buat repo kosong** di GitLab (misal `sifo-super-chat`) — jangan centang "Initialize repository with README" agar tidak konflik.
2. **Ekstrak ZIP ini**, masuk ke foldernya, lalu:
   ```bash
   cd sifo-super-chat
   git init
   git add .
   git commit -m "SIFO Super Chat — initial upload"
   git remote add origin git@gitlab.com:USERNAME/sifo-super-chat.git
   git push -u origin main
   ```
   (atau `https://gitlab.com/USERNAME/sifo-super-chat.git`; gunakan `master` bila GitLab-mu memakai cabang itu)
3. **Cara web (tanpa git)**: GitLab → repo → **+ → Upload file** hanya untuk beberapa berkas; untuk proyek penuh sangat disarankan lewat `git push` seperti di atas.
4. **Setelah di-clone di mesin tujuan**, jalankan:
   ```bash
   bash install.sh          # deteksi otomatis, tanya AMAN/PROFIL, backup sebelum menulis
   ```
5. Yang sengaja **tidak** ikut dalam ZIP (dibuat saat instalasi): `venv/`, `models/` (model suara), `.env`, `.secret_key`, `db.sqlite3`, `brain.db`, `backup/`, runtime data in `vaults/` (if intentionally excluded), and `__pycache__/`. Review `.gitignore` before pushing.

---

## 🇬🇧 English

1. **Create an empty repo** on GitLab (e.g. `sifo-super-chat`) — do not tick "Initialize repository with README" to avoid conflicts.
2. **Extract this ZIP**, enter the folder, then:
   ```bash
   cd sifo-super-chat
   git init
   git add .
   git commit -m "SIFO Super Chat — initial upload"
   git remote add origin git@gitlab.com:USERNAME/sifo-super-chat.git
   git push -u origin main
   ```
   (or `https://gitlab.com/USERNAME/sifo-super-chat.git`; use `master` if your GitLab uses that branch)
3. **Web-only way (no git)**: GitLab → repo → **+ → Upload file** works for a few files; for a full project use `git push` as above.
4. **After cloning on the target machine**, run:
   ```bash
   bash install.sh          # auto-detect, asks SAFE/PROFILE, backs up before writing
   ```
5. Intentionally **not** included in the ZIP (created during installation): `venv/`, `models/` (voice models), `.env`, `.secret_key`, `db.sqlite3`, `brain.db`, `backup/`, runtime data in `vaults/` (if intentionally excluded), and `__pycache__/`. Review `.gitignore` before pushing.
