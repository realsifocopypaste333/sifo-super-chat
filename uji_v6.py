# -*- coding: utf-8 -*-
# SIFO Super Chat (proyek: ai_otak_lokal) - uji_v6.py
# Lisensi kode teks & komentar / License for text & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen pihak ketiga mempertahankan lisensinya sendiri / Third-party components keep
# their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
"""
Uji v6: sistem_tool.py (deteksi, backup, restore, profil, bilingual).
Semua uji berjalan di direktori sementara — TIDAK menyentuh konfigurasi asli.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

BASE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(BASE, "sistem_tool.py")

OVERRIDE_LAMA = '[Service]\nEnvironment="OLLAMA_HOST=0.0.0.0:11434"\nEnvironment="OLLAMA_VULKAN=1"\n'


class UjiSistemTool(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="sifo-uji-")
        self.env = dict(os.environ,
                        SIFO_OVERRIDE_PATH=os.path.join(self.tmp, "override.conf"),
                        SIFO_LITELLM_PATH=os.path.join(self.tmp, "litellm.yaml"),
                        SIFO_ENV_PATH=os.path.join(self.tmp, ".env"),
                        SIFO_BACKUP_DIR=os.path.join(self.tmp, "backup"),
                        SIFO_UNIT_DIR=os.path.join(self.tmp, "units"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def jalankan(self, *args, stdin=None):
        r = subprocess.run([sys.executable, TOOL, *args], capture_output=True,
                           text=True, input=stdin, env=self.env, cwd=BASE)
        return r.returncode, r.stdout + r.stderr

    # ---------------- PROFIL ----------------
    def test_01_profil_valid_dan_lengkap(self):
        for nama in ("sifo-laptop-4gb", "sifo-default"):
            p = json.load(open(os.path.join(BASE, "profiles", nama + ".json"), encoding="utf-8"))
            for kunci in ("nama", "deskripsi", "systemd_override", "ollama_models",
                          "litellm_models", "env"):
                self.assertIn(kunci, p, (nama, kunci))
            self.assertIn("id", p["deskripsi"])
            self.assertIn("en", p["deskripsi"])
        ref = json.load(open(os.path.join(BASE, "profiles", "sifo-laptop-4gb.json"), encoding="utf-8"))
        self.assertEqual(len(ref["litellm_models"]), 7)
        self.assertIn("OLLAMA_VULKAN=1", "\n".join(ref["systemd_override"]))
        self.assertIn("MemoryMax=6500M", "\n".join(ref["systemd_override"]))
        self.assertIn("OLLAMA_CONTEXT_LENGTH=262144", "\n".join(ref["systemd_override"]))

    def test_02_daftar_profil(self):
        rc, out = self.jalankan("-b", "id", "daftar-profil")
        self.assertEqual(rc, 0)
        self.assertIn("sifo-laptop-4gb", out)
        self.assertIn("sifo-default", out)

    # ---------------- STATUS ----------------
    def test_03_status_bahasa_inggris_dan_indonesia(self):
        rc, out = self.jalankan("-b", "en", "status", "--profil", "sifo-laptop-4gb")
        self.assertIn("SIFO System Tool", out)
        self.assertIn("[MISSING]", out)
        rc, out = self.jalankan("-b", "id", "status", "--profil", "sifo-laptop-4gb")
        self.assertIn("[TIDAK ADA]", out)
        self.assertIn("Ollama", out)

    def test_04_status_deteksi_beda(self):
        with open(self.env["SIFO_OVERRIDE_PATH"], "w", encoding="utf-8") as f:
            f.write(OVERRIDE_LAMA)
        rc, out = self.jalankan("-b", "en", "status", "--profil", "sifo-laptop-4gb")
        self.assertIn("[DIFFERENT] Ollama systemd override", out)
        self.assertIn("OLLAMA_FLASH_ATTENTION", out)
        rc, out = self.jalankan("-b", "id", "status", "--profil", "sifo-laptop-4gb", "--ringkas")
        self.assertIn("[BEDA] Override systemd Ollama", out)

    # ---------------- BACKUP & RESTORE ----------------
    def test_05_backup_tanpa_berkas(self):
        rc, out = self.jalankan("-b", "id", "backup")
        self.assertEqual(rc, 1)
        self.assertIn("Tidak ada yang perlu dibackup", out)

    def test_06_backup_restore_roundtrip(self):
        jalur = self.env["SIFO_OVERRIDE_PATH"]
        with open(jalur, "w", encoding="utf-8") as f:
            f.write(OVERRIDE_LAMA)
        rc, out = self.jalankan("-b", "id", "backup")
        self.assertEqual(rc, 0)
        self.assertIn("Backup tersimpan", out)

        with open(jalur, "w", encoding="utf-8") as f:
            f.write('[Service]\nEnvironment="RUSAK=1"\n')
        rc, out = self.jalankan("-b", "en", "restore")
        self.assertEqual(rc, 0)
        with open(jalur, encoding="utf-8") as f:
            self.assertEqual(f.read(), OVERRIDE_LAMA)

    def test_07_manifest_backup_berisi_sha256(self):
        with open(self.env["SIFO_OVERRIDE_PATH"], "w", encoding="utf-8") as f:
            f.write(OVERRIDE_LAMA)
        self.jalankan("-b", "id", "backup")
        backup_dir = self.env["SIFO_BACKUP_DIR"]
        nama = sorted(os.listdir(backup_dir))[-1]
        manifest = json.load(open(os.path.join(backup_dir, nama, "manifest.json"), encoding="utf-8"))
        self.assertEqual(len(manifest["berkas"]), 1)
        self.assertEqual(len(manifest["berkas"][0]["sha256"]), 64)
        self.assertEqual(manifest["berkas"][0]["asal"], self.env["SIFO_OVERRIDE_PATH"])

    # ---------------- TERAPKAN ----------------
    def test_08_mode_aman_tidak_merusak(self):
        jalur = self.env["SIFO_OVERRIDE_PATH"]
        with open(jalur, "w", encoding="utf-8") as f:
            f.write(OVERRIDE_LAMA)
        rc, out = self.jalankan("-b", "id", "terapkan", "--profil", "sifo-laptop-4gb", "--mode", "aman")
        self.assertEqual(rc, 0)
        with open(jalur, encoding="utf-8") as f:
            self.assertEqual(f.read(), OVERRIDE_LAMA)
        self.assertIn("dibiarkan", out)
        self.assertTrue(os.path.isfile(self.env["SIFO_ENV_PATH"]))

    def test_09_mode_pakai_profil_dengan_backup_otomatis(self):
        jalur = self.env["SIFO_OVERRIDE_PATH"]
        with open(jalur, "w", encoding="utf-8") as f:
            f.write(OVERRIDE_LAMA)
        profil = json.load(open(os.path.join(BASE, "profiles", "sifo-laptop-4gb.json"), encoding="utf-8"))
        n0 = len(os.listdir(self.env["SIFO_BACKUP_DIR"])) if os.path.isdir(self.env["SIFO_BACKUP_DIR"]) else 0
        rc, out = self.jalankan("-b", "en", "terapkan", "--profil", "sifo-laptop-4gb", "--mode", "pakai-profil")
        self.assertEqual(rc, 0)
        with open(jalur, encoding="utf-8") as f:
            self.assertEqual(f.read(), "\n".join(profil["systemd_override"]) + "\n")
        n1 = len(os.listdir(self.env["SIFO_BACKUP_DIR"]))
        self.assertEqual(n1, n0 + 1)

    def test_10_mode_interaktif_pilihan_per_komponen(self):
        jalur = self.env["SIFO_OVERRIDE_PATH"]
        with open(jalur, "w", encoding="utf-8") as f:
            f.write(OVERRIDE_LAMA)
        rc, out = self.jalankan("-b", "id", "terapkan", "--profil", "sifo-laptop-4gb",
                                "--mode", "interaktif", stdin="2\n")
        self.assertEqual(rc, 0)
        self.assertIn("[2] samakan dengan profil", out)
        self.assertIn("disamakan dengan profil", out)
        profil = json.load(open(os.path.join(BASE, "profiles", "sifo-laptop-4gb.json"), encoding="utf-8"))
        with open(jalur, encoding="utf-8") as f:
            self.assertEqual(f.read(), "\n".join(profil["systemd_override"]) + "\n")

    def test_11_interaktif_jawab_1_biarkan(self):
        jalur = self.env["SIFO_OVERRIDE_PATH"]
        with open(jalur, "w", encoding="utf-8") as f:
            f.write(OVERRIDE_LAMA)
        rc, out = self.jalankan("-b", "id", "terapkan", "--profil", "sifo-laptop-4gb",
                                "--mode", "interaktif", stdin="1\n")
        self.assertEqual(rc, 0)
        with open(jalur, encoding="utf-8") as f:
            self.assertEqual(f.read(), OVERRIDE_LAMA)
        self.assertIn("dibiarkan", out)

    # ---------------- SUGESTI MODEL ----------------
    def test_12_saran_pull_model(self):
        rc, out = self.jalankan("-b", "id", "terapkan", "--profil", "sifo-laptop-4gb", "--mode", "aman")
        self.assertIn("ollama pull lfm3:latest", out)
        self.assertIn("ollama pull nomic-embed-text", out)

    def test_13_status_litellm_tampil(self):
        rc, out = self.jalankan("-b", "id", "status", "--profil", "sifo-laptop-4gb")
        self.assertIn("Konfig LiteLLM", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
