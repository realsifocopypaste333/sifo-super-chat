# -*- coding: utf-8 -*-
# SIFO Super Chat (proyek: ai_otak_lokal) - uji_sistem.py
# Lisensi kode teks & komentar / License for text & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen pihak ketiga mempertahankan lisensinya sendiri / Third-party components keep
# their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
import os
import django
import json
import unittest
from unittest import mock

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core_project.settings")
django.setup()

from django.test import Client
from django.test.utils import setup_test_environment

setup_test_environment()


class R:
    def __init__(self, data):
        self.data = data
    def raise_for_status(self):
        pass
    def json(self):
        return self.data


def emb_data(prompt):
    seed = sum(prompt.encode())
    return {"embedding": [((seed + i * 7) % 100) / 100.0 for i in range(768)]}


TAGS = {"models": [{"name": "qwen2.5:3b"}, {"name": "llama3.2:1b"}, {"name": "nomic-embed-text"}]}


def buat_router(mode):
    """Satu router untuk SEMUA panggilan requests.post berdasarkan URL."""

    def router(url, **kw):
        payload = kw.get("json", {})

        if url.endswith("/api/tags"):
            return R(TAGS)

        if "/api/embeddings" in url:
            return R(emb_data(payload.get("prompt", "")))

        if url.endswith("/api/chat"):
            ada_hasil_tool = any(m.get("role") == "tool" for m in payload.get("messages", []))
            if ada_hasil_tool:
                return R({"message": {"role": "assistant", "content": "RAG adalah teknik retrieval + generasi."}})
            return R({"message": {"role": "assistant", "tool_calls": [{
                "function": {"name": "cari_pengetahuan_lokal", "arguments": {"query": "RAG"}},
            }]}})

        if url.endswith("/api/generate"):
            simpan = False
            data = {"simpan": simpan}
            if simpan:
                data.update({
                    "repo": "catatan-pribadi", "judul": f"RAG via {mode}",
                    "ringkasan_fakta": f"RAG dipelajari via {mode}.",
                    "mind_map": [{"induk": "AI", "hubungan": "memiliki", "cabang": "RAG"}],
                })
            return R({"response": json.dumps(data)})

        if "/chat/completions" in url:
            if "tools" not in payload:
                simpan = mode == "groq"
                data = {"simpan": simpan}
                if simpan:
                    data.update({"repo": "catatan-pribadi", "judul": "RAG via groq",
                                 "ringkasan_fakta": "RAG dipelajari via groq.", "mind_map": []})
                return R({"choices": [{"message": {"role": "assistant", "content": json.dumps(data)}}]})
            ada_hasil_tool = any(m.get("role") == "tool" for m in payload.get("messages", []))
            if ada_hasil_tool:
                return R({"choices": [{"message": {"role": "assistant", "content": "RAG adalah teknik retrieval + generasi."}}]})
            return R({"choices": [{"message": {"role": "assistant", "tool_calls": [{
                "id": "call_1", "type": "function",
                "function": {"name": "cari_pengetahuan_lokal", "arguments": json.dumps({"query": "RAG"})},
            }]}}]})

        if url.endswith("/v1/messages"):
            ada_hasil_tool = any(
                isinstance(m.get("content"), list) and any(b.get("type") == "tool_result" for b in m["content"])
                for m in payload.get("messages", [])
            )
            if ada_hasil_tool:
                return R({"content": [{"type": "text", "text": "RAG adalah teknik retrieval + generasi."}]})
            return R({"content": [
                {"type": "text", "text": "Cek memori dulu."},
                {"type": "tool_use", "id": "toolu_1", "name": "cari_di_internet", "input": {"query": "RAG"}},
            ]})

        if "generativelanguage.googleapis.com" in url:
            if payload.get("generationConfig"):
                data = {"simpan": mode == "gemini-save"}
                if data["simpan"]:
                    data.update({"repo": "catatan-pribadi", "judul": "RAG via gemini",
                                 "ringkasan_fakta": "RAG dipelajari via gemini.", "mind_map": []})
                return R({"candidates": [{"content": {"parts": [{"text": json.dumps(data)}]}}]})
            ada_hasil_tool = any("functionResponse" in p for c in payload.get("contents", []) for p in c.get("parts", []))
            if ada_hasil_tool:
                return R({"candidates": [{"content": {"parts": [{"text": "RAG adalah teknik retrieval + generasi."}]}}]})
            return R({"candidates": [{"content": {"parts": [
                {"functionCall": {"name": "cari_di_internet", "args": {"query": "RAG"}}}
            ]}}]})

        raise AssertionError(f"URL tak terduga: {url}")

    return router


class UjiSistem(unittest.TestCase):
    def setUp(self):
        self.c = Client()
        import brain_app.providers as providers
        providers.simpan_konfig("ollama", "qwen2.5:3b")
        for k in ("GROQ_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY"):
            os.environ.pop(k, None)

    def pilih(self, provider, model):
        import brain_app.providers as providers
        if provider != "ollama":
            os.environ[providers.PROVIDERS[provider]["env"]] = "kunci-uji"
        providers.simpan_konfig(provider, model)

    def lepas(self, provider):
        import brain_app.providers as providers
        if provider != "ollama":
            os.environ.pop(providers.PROVIDERS[provider]["env"], None)

    def jalankan_chat(self, pesan="Apa itu RAG?"):
        with mock.patch("requests.post", side_effect=buat_router(self.mode)):
            r = self.c.post("/api/chat/", data=json.dumps({"message": pesan}),
                            content_type="application/json")
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()

    # ---------------- UJI PER PROVIDER ----------------
    def uji_otak(self, provider, model, mode):
        import brain_app.providers as providers
        self.mode = mode
        self.pilih(provider, model)
        try:
            data = self.jalankan_chat()
            self.assertIn("RAG", data["jawaban"], data)
            self.assertEqual(data["otak"], f"{provider}:{model}")
            self.assertTrue(any("cari_pengetahuan_lokal" in j or "cari_di_internet" in j for j in data["jejak"]), data["jejak"])
            return data
        finally:
            self.lepas(provider)

    def test_01_ollama(self):
        data = self.uji_otak("ollama", "qwen2.5:3b", "ollama")
        self.assertFalse(data["belajar"]["ok"])

    def test_02_groq_openai_style(self):
        data = self.uji_otak("groq", "llama-3.3-70b-versatile", "groq")
        self.assertTrue(data["belajar"]["ok"], data["belajar"])
        self.assertEqual(data["belajar"]["judul"], "RAG via groq")

    def test_03_openai(self):
        self.uji_otak("openai", "gpt-4o-mini", "openai")

    def test_04_anthropic(self):
        self.uji_otak("anthropic", "claude-3-5-haiku-latest", "anthropic")

    def test_05_gemini(self):
        self.uji_otak("gemini", "gemini-2.0-flash", "gemini")

    def test_06_deepseek_openrouter_mistral_together(self):
        for p, m in [("deepseek", "deepseek-chat"), ("openrouter", "meta-llama/llama-3.3-70b-instruct"),
                     ("mistral", "mistral-small-latest"), ("together", "Qwen/Qwen2.5-7B-Instruct-Turbo")]:
            self.uji_otak(p, m, "openai")

    # ---------------- API KONFIG ----------------
    def test_07_api_konfig(self):
        with mock.patch("requests.get", side_effect=lambda url, **kw: R(TAGS)):
            r = self.c.get("/api/konfig/")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        ids = {p["id"] for p in data["providers"]}
        self.assertTrue({"ollama", "groq", "openai", "anthropic", "gemini"} <= ids)
        self.assertTrue(next(p for p in data["providers"] if p["id"] == "ollama")["key_ada"])
        self.assertFalse(next(p for p in data["providers"] if p["id"] == "groq")["key_ada"])
        self.assertEqual(data["aktif"]["provider"], "ollama")

        r = self.c.post("/api/konfig/", data=json.dumps({"provider": "tidak-ada", "model": "x"}),
                        content_type="application/json")
        self.assertEqual(r.status_code, 400)

    # ---------------- KEY HILANG ----------------
    def test_08_key_hilang_pesan_jelas(self):
        import brain_app.providers as providers
        providers.simpan_konfig("groq", "llama-3.3-70b-versatile")
        r = self.c.post("/api/chat/", data=json.dumps({"message": "hai"}), content_type="application/json")
        self.assertEqual(r.status_code, 200)
        self.assertIn("GROQ_API_KEY", r.json()["jawaban"])
        providers.simpan_konfig("ollama", "qwen2.5:3b")

    # ---------------- PROTEKSI & VALIDASI ----------------
    def test_09_proteksi_dan_validasi(self):
        def emb_router(url, **kw):
            if "/api/embeddings" in url:
                return R(emb_data(kw.get("json", {}).get("prompt", "")))
            raise AssertionError(url)

        with mock.patch("requests.post", side_effect=emb_router):
            r = self.c.post("/api/tambah/", data=json.dumps({
                "repo": "../../etc", "judul": "Jahil", "isi": "coba path traversal"
            }), content_type="application/json")
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json()["repo"], "catatan-pribadi")

            r = self.c.post("/api/tambah/", data=json.dumps({"repo": "x", "judul": "", "isi": ""}),
                            content_type="application/json")
            self.assertEqual(r.status_code, 400)

        r = self.c.post("/api/chat/", data="bukan-json", content_type="application/json")
        self.assertEqual(r.status_code, 400)
        r = self.c.get("/api/chat/")
        self.assertEqual(r.status_code, 405)

    # ---------------- GIT, MINDMAP, STATS, CATATAN ----------------
    def test_10_git_mindmap_stats(self):
        def emb_router(url, **kw):
            if "/api/embeddings" in url:
                return R(emb_data(kw.get("json", {}).get("prompt", "")))
            raise AssertionError(url)

        with mock.patch("requests.post", side_effect=emb_router):
            r = self.c.post("/api/tambah/", data=json.dumps({
                "repo": "kerja", "judul": "Proyek Alpha", "isi": "Catatan #alpha [[RAG]]"
            }), content_type="application/json")
            self.assertEqual(r.status_code, 200, r.content)
            self.assertEqual(r.json()["total"], 1)

            r = self.c.post("/api/sync/", content_type="application/json")
            self.assertEqual(r.status_code, 200)
            self.assertGreaterEqual(r.json()["total"] + r.json()["dilewati"], 1)

        r = self.c.get("/api/peta/")
        self.assertEqual(r.status_code, 200)
        labels = {n["label"] for n in r.json()["nodes"]}
        self.assertIn("alpha", labels)
        self.assertIn("RAG", labels)

        r = self.c.get("/api/git-log/")
        self.assertFalse(any("Belum ada commit" in l for l in r.json()["logs"]))

        r = self.c.get("/api/stats/")
        self.assertGreaterEqual(r.json()["catatan"], 1)

        r = self.c.get("/api/catatan/?judul=Proyek%20Alpha")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertIn("alpha", r.json()["teks"])

        r = self.c.get("/api/catatan/?judul=proyek-alpha")
        self.assertEqual(r.status_code, 200)

        self.assertTrue(os.path.exists("vaults/core-brain/knowledge_dump.sql"))
        self.assertTrue(os.path.exists("vaults/core-brain/MINDMAP.md"))
        self.assertTrue(os.path.exists("vaults/kerja/proyek-alpha.md"))

        r = self.c.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Mind Map", r.content)


if __name__ == "__main__":
    unittest.main(verbosity=2)
