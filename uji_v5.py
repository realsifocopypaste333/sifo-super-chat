# -*- coding: utf-8 -*-
# SIFO Super Chat (proyek: ai_otak_lokal) - uji_v5.py
# Lisensi kode teks & komentar / License for text & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen pihak ketiga mempertahankan lisensinya sendiri / Third-party components keep
# their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
import os
import io
import json
import time
import wave
import django
import unittest
from unittest import mock

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core_project.settings")
django.setup()

from django.test import Client
from django.test.utils import setup_test_environment

setup_test_environment()

import brain_app.providers as providers
import brain_app.debat as debat_engine
import brain_app.media as media_engine

services = __import__("brain_app.services", fromlist=["services"])


class R:
    def __init__(self, data):
        self.data = data
    def raise_for_status(self):
        pass
    def json(self):
        return self.data


def buat_router_debat(mode_debat="multi"):
    """Router LLM untuk debat: jawaban berbeda per model tujuan."""

    def router(url, **kw):
        payload = kw.get("json", {})
        if url.endswith("/api/tags"):
            return R({"models": [{"name": "lfm3:latest"}, {"name": "granite-x:Q3_K_S"},
                                 {"name": "nomic-embed-text"}]})
        if "/api/embeddings" in url:
            seed = sum(payload.get("prompt", "").encode())
            return R({"embedding": [((seed + i * 7) % 100) / 100.0 for i in range(768)]})
        if url.endswith("/api/chat") or "/chat/completions" in url:
            isi = payload.get("prompt") or ""
            messages = payload.get("messages", [])
            terakhir = ""
            for m in messages[::-1]:
                if m.get("role") == "user":
                    terakhir = m.get("content", "")
                    break
            # pesan sintesis ditandai "Rangkum keseluruhan"
            if "Rangkum keseluruhan" in terakhir:
                return jawab("SINTESIS: semua AI sepakat kolaborasi itu penting.")
            for m in messages[::-1]:
                if m.get("role") == "assistant" and m.get("tool_calls"):
                    return jawab("Hasil alat diterima.")
            if messages and messages[0].get("role") == "system":
                return jawab(f"Pendapat saya tentang '{terakhir[:40]}' jelas dan tegas.")
            return jawab("Jawaban generik.")
        if url.endswith("/api/generate"):
            return R({"response": json.dumps({"simpan": mode_debat == "belajar-ya",
                                              "judul": "Hasil Debat",
                                              "ringkasan_fakta": "Debat menghasilkan kesepakatan.",
                                              "mind_map": [{"induk": "Debat", "hubungan": "menghasilkan", "cabang": "Kesepakatan"}]
                                              if mode_debat == "belajar-ya" else {}})})
        raise AssertionError(f"URL tak terduga: {url}")

    def jawab(teks):
        if mode_debat == "openai-shape":
            return R({"choices": [{"message": {"role": "assistant", "content": teks}}]})
        return R({"message": {"role": "assistant", "content": teks}})

    return router


class UjiV5(unittest.TestCase):
    def setUp(self):
        self.c = Client()
        providers.simpan_konfig("ollama", "lfm3:latest")

    # ---------------- KARAOKE (PIPER SUNGGUHAN) ----------------
    def test_01_karaoke_timeline_dan_wav(self):
        teks = ("SIFO Super Chat adalah sistem AI lokal yang hebat. "
                "Ia bisa berdebat dengan dirinya sendiri. "
                "Semua hasilnya tersimpan di Git dan SQLite. "
                "Selamat mencoba!")
        wav, timeline = media_engine.karaoke_wav(teks, "id")
        self.assertGreaterEqual(len(timeline), 3)
        for a, b in zip(timeline, timeline[1:]):
            self.assertAlmostEqual(a["selesai"], b["mulai"], places=1)
            self.assertLess(a["mulai"], a["selesai"])
            self.assertTrue(a["teks"])
        buf = io.BytesIO(wav)
        with wave.open(buf) as w:
            durasi_wav = w.getnframes() / w.getframerate()
            self.assertEqual(w.getnchannels(), 1)
        self.assertAlmostEqual(durasi_wav, timeline[-1]["selesai"], delta=0.2)
        print(f"\n   karaoke: {len(timeline)} segmen, {durasi_wav:.1f}s audio")

    def test_02_karaoke_endpoint_http(self):
        r = self.c.post("/api/suara/karaoke/",
                        data=json.dumps({"teks": "Halo dunia. Ini uji karaoke TTS offline.", "bahasa": "id"}),
                        content_type="application/json")
        self.assertEqual(r.status_code, 200, r.content)
        data = r.json()
        self.assertIn("audio_b64", data)
        self.assertGreaterEqual(len(data["timeline"]), 2)
        self.assertGreater(data["durasi"], 1)
        raw = __import__("base64").b64decode(data["audio_b64"])
        with wave.open(io.BytesIO(raw)) as w:
            self.assertGreater(w.getnframes(), 16000)

        r = self.c.post("/api/suara/karaoke/", data=json.dumps({"teks": ""}), content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_03_pecah_segment(self):
        seg = media_engine._pecah_segment("Kalimat satu. Kalimat dua! Kalimat tiga?")
        self.assertEqual(len(seg), 3)
        seg = media_engine._pecah_segment("kata " * 30)
        self.assertGreaterEqual(len(seg), 4)
        self.assertTrue(all(len(s.split()) <= 7 for s in seg))

    # ---------------- DEBAT MULTI-AI (OLLAMA MOCK) ----------------
    def uji_debat(self, mode, peserta):
        with mock.patch("requests.post", side_effect=buat_router_debat(mode)):
            debat_id = debat_engine.mulai_debat("Apakah AI lokal lebih baik?", peserta, ronde=2)
            for _ in range(100):
                st = debat_engine.status_debat(debat_id)
                if st["status"] != "jalan":
                    break
                time.sleep(0.05)
        self.assertEqual(st["status"], "selesai", st.get("error"))
        self.assertEqual(len(st["transkrip"]), len(peserta) * 2)
        urutan = [(t["nama"], t["ronde"]) for t in st["transkrip"]]
        self.assertEqual(urutan, sorted(urutan, key=lambda x: (x[1], urutan.index(x))))
        self.assertIn("SINTESIS", st["sintesis"])
        self.assertTrue(os.path.exists("vaults/debat"))
        log = debat_engine._git if hasattr(debat_engine, "_git") else None
        from brain_app.services import VAULTS_DIR
        files = os.listdir(os.path.join(VAULTS_DIR, "debat"))
        self.assertTrue(any(f.endswith(".md") for f in files))
        db = services.get_db()
        row = db.execute("SELECT topik, sintesis FROM debat WHERE id = ?", (debat_id,)).fetchone()
        db.close()
        self.assertIsNotNone(row)
        self.assertIn("SINTESIS", row[1])
        return st

    def test_04_debat_dua_otak_ollama(self):
        st = self.uji_debat("ollama-shape", ["ollama::lfm3:latest", "ollama::granite-x:Q3_K_S"])
        self.assertIn("ollama:lfm3:latest", [t["nama"] for t in st["transkrip"]])

    def test_05_debat_campur_litellm_ollama(self):
        providers.PROVIDERS["litellm"]["base_url"] = "http://127.0.0.1:4000/v1"
        st = self.uji_debat("openai-shape", ["litellm::granite-agent", "ollama::lfm3:latest"])
        nama = {t["nama"] for t in st["transkrip"]}
        self.assertIn("litellm:granite-agent", nama)
        self.assertIn("ollama:lfm3:latest", nama)

    def test_06_debat_validasi(self):
        with self.assertRaises(ValueError):
            debat_engine.mulai_debat("", ["a::b", "c::d"])
        with self.assertRaises(ValueError):
            debat_engine.mulai_debat("Topik", ["satu-saja"])
        r = self.c.post("/api/debat/mulai/", data=json.dumps({"topik": "x", "peserta": ["a::b"]}),
                        content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_07_daftar_otak_dan_litellm_provider(self):
        with mock.patch("requests.get", side_effect=lambda url, **kw:
                        R({"models": [{"name": "lfm3:latest"}, {"name": "lfm3-fast:latest"}]})):
            otak = debat_engine.daftar_otak_tersedia()
        self.assertIn("ollama::lfm3:latest", otak)
        self.assertIn("litellm::granite-agent", otak)
        self.assertIn("openai::gpt-4o-mini", otak) if os.environ.get("OPENAI_API_KEY") else self.assertNotIn(
            "openai::gpt-4o-mini", otak)

        r = self.c.get("/api/debat/otak/")
        self.assertEqual(r.status_code, 200)

    def test_08_litellm_sebagai_otak_aktif(self):
        def router(url, **kw):
            if "/chat/completions" in url:
                return R({"choices": [{"message": {"role": "assistant", "content": "Dari LiteLLM proxy!"}}]})
            raise AssertionError(url)

        with mock.patch("requests.post", side_effect=router):
            resp = providers.chat_llm([{"role": "user", "content": "hai"}], otak=("litellm", "lfm3-agent"))
        self.assertEqual(resp["content"], "Dari LiteLLM proxy!")

    # ---------------- UI & REGRESI ENDPOINT ----------------
    def test_09_ui_rebrand_dan_tab_baru(self):
        r = self.c.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"SIFO Super Chat", r.content)
        self.assertIn(b"Debat AI", r.content)
        self.assertIn(b"karaoke", r.content)
        self.assertIn(b"kar-play", r.content)
        self.assertIn(b"kar-pause", r.content)
        self.assertIn(b"kar-stop", r.content)

    def test_09b_ui_i18n_tema_dan_help(self):
        r = self.c.get("/")
        self.assertEqual(r.status_code, 200)
        html = r.content
        self.assertIn(b"data-theme=\"dark\"", html)
        self.assertIn(b"btn-bahasa", html)
        self.assertIn(b"btn-tema", html)
        self.assertIn(b"tab-help", html)
        self.assertIn(b"SIFO_I18N", html)
        self.assertIn(b"data-i18n=", html)
        self.assertIn(b"data-i18n-ph=", html)
        self.assertIn(b"toggleBahasa", html)
        self.assertIn(b"toggleTema", html)
        self.assertIn(b"terapkanBahasa", html)
        self.assertIn(b"sifo_lang", html)
        self.assertIn(b"sifo_theme", html)
        self.assertIn(b"html[data-theme=\"light\"]", html)
        self.assertIn(b"Quick Guide", html)

    def test_10_endpoint_semua_tab(self):
        for url in ["/api/peta/", "/api/skill/", "/api/file/", "/api/suara/status/",
                    "/api/konfig/", "/api/debat/otak/", "/api/debat/riwayat/", "/api/stats/"]:
            r = self.c.get(url)
            self.assertEqual(r.status_code, 200, url)


if __name__ == "__main__":
    unittest.main(verbosity=2)
