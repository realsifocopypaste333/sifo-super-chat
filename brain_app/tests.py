from unittest.mock import MagicMock, Mock, patch
import io
import wave
import requests
import json
import sqlite3
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, SimpleTestCase
from django.urls import reverse

from brain_app.skills import perintah_izinkan
from brain_app.orchestrator import ensure_repo, atomic_write, commit_repo, create_sqlite_snapshot, run_git
from brain_app import media as media_engine
from brain_app import providers as provider_engine





class TtsKaraokeEngineTests(SimpleTestCase):
    @staticmethod
    def _wav_bytes():
        output = io.BytesIO()
        with wave.open(output, "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(22050)
            wav_file.writeframes(b"\x00\x00" * 220)
        return output.getvalue()

    def test_engine_status_marks_only_installed_engines_available(self):
        profiles = [{"id": "id", "label": "Bahasa Indonesia · Piper", "language": "id", "path": "id_ID-news_tts-medium.onnx", "available": True}]
        with patch("importlib.util.find_spec", return_value=object()), \
             patch("brain_app.media.daftar_voice_espeak_ng", return_value=[{"id": "id", "label": "Indonesian", "language": "id", "available": True}]), \
             patch("brain_app.media.shutil.which", side_effect=lambda name: "/usr/bin/espeak-ng" if name == "espeak-ng" else None):
            engines = media_engine.daftar_tts_engines(profiles)

        self.assertEqual([item["id"] for item in engines], ["piper", "espeak-ng"])
        self.assertTrue(engines[0]["available"])
        self.assertTrue(engines[1]["available"])
        self.assertEqual([item["id"] for item in engines[0]["models"]], ["id"])
        self.assertEqual([item["id"] for item in engines[1]["models"]], ["id"])

    def test_engine_status_disables_espeak_when_system_binary_is_missing(self):
        profiles = [{"id": "id", "label": "Bahasa Indonesia · Piper", "language": "id", "path": "id_ID-news_tts-medium.onnx", "available": True}]
        with patch("importlib.util.find_spec", return_value=object()), \
             patch("brain_app.media.shutil.which", return_value=None):
            engines = media_engine.daftar_tts_engines(profiles)

        self.assertTrue(engines[0]["available"])
        self.assertFalse(engines[1]["available"])
        self.assertIn("espeak-ng", engines[1]["hint"])

    def test_karaoke_routes_to_espeak_and_keeps_source_offsets(self):
        audio = self._wav_bytes()
        with patch("brain_app.media._resolve_espeak_ng", return_value=("/usr/bin/espeak-ng", "id")) as resolve, \
             patch("brain_app.media._sintesis_espeak_ng", return_value=audio) as synth:
            wav, timeline = media_engine.karaoke_wav(
                "Halo dunia.", bahasa="id", engine="espeak-ng"
            )

        self.assertTrue(wav.startswith(b"RIFF"))
        self.assertEqual([item["teks"] for item in timeline], ["Halo dunia."])
        self.assertEqual(timeline[0]["indeks_mulai"], 0)
        self.assertEqual(timeline[0]["indeks_selesai"], len("Halo dunia."))
        self.assertEqual(timeline[0]["jeda_sebelum"], 0.0)
        resolve.assert_called_once_with("id", None)
        synth.assert_called_once_with("/usr/bin/espeak-ng", "id", "Halo dunia.")
    def test_karaoke_splitter_groups_natural_phrases_and_preserves_offsets(self):
        text = "Dr. Smith datang. Ini contoh kedua!"
        chunks = media_engine._pecah_segment_dengan_offset(text)
        self.assertEqual([item[0] for item in chunks], [
            "Dr. Smith datang.", "Ini contoh kedua!"
        ])
        for segment, start, end in chunks:
            self.assertEqual(text[start:end], segment)
        long_sentence = " ".join(f"kata{index}" for index in range(30))
        self.assertEqual(len(media_engine._pecah_segment_dengan_offset(long_sentence)), 1)
        self.assertEqual(len(media_engine._pecah_segment_dengan_offset(long_sentence, maks_kata=3)), 10)
        paragraphs = media_engine._pecah_segment_dengan_offset("Baris pertama\n\nBaris kedua")
        self.assertEqual([item[0] for item in paragraphs], [
            "Baris pertama", "Baris kedua"
        ])
        numbered = media_engine._pecah_segment_dengan_offset("1. Langkah pertama. 2. Langkah kedua.")
        self.assertEqual([item[0] for item in numbered], [
            "1. Langkah pertama.", "2. Langkah kedua."
        ])
    def test_karaoke_inserts_natural_sentence_pause_between_phrases(self):
        audio = self._wav_bytes()
        with patch("brain_app.media._muat_voice", return_value=object()), \
             patch("brain_app.media._sintesis_piper", return_value=audio) as synth:
            wav, timeline = media_engine.karaoke_wav(
                "Halo dunia. Apa kabar?", bahasa="id"
            )

        self.assertEqual([item["teks"] for item in timeline], [
            "Halo dunia.", "Apa kabar?"
        ])
        self.assertEqual(timeline[0]["jeda_sebelum"], 0.0)
        self.assertEqual(timeline[1]["jeda_sebelum"], media_engine.KARAOKE_SENTENCE_PAUSE_SECONDS)
        self.assertAlmostEqual(
            timeline[1]["mulai"] - timeline[0]["selesai"],
            media_engine.KARAOKE_SENTENCE_PAUSE_SECONDS,
            places=3,
        )
        self.assertEqual(synth.call_count, 2)
        self.assertEqual(
            [call.args[1] for call in synth.call_args_list],
            ["Halo dunia.", "Apa kabar?"],
        )
        silence_frames = int(round(22050 * media_engine.KARAOKE_SENTENCE_PAUSE_SECONDS))
        with wave.open(io.BytesIO(wav), "rb") as result:
            self.assertEqual(result.getframerate(), 22050)
            self.assertEqual(result.getnframes(), 2 * 220 + silence_frames)
            frames = result.readframes(result.getnframes())
        silence_start = 220 * 2
        silence_end = silence_start + silence_frames * 2
        self.assertEqual(frames[silence_start:silence_end], b"\x00" * (silence_frames * 2))
    def test_karaoke_keeps_piper_as_default_engine(self):
        audio = self._wav_bytes()
        voice = object()
        with patch("brain_app.media._muat_voice", return_value=voice) as load_voice, \
             patch("brain_app.media._sintesis_piper", return_value=audio) as synth:
            wav, timeline = media_engine.karaoke_wav("Halo dunia.", bahasa="id")

        self.assertTrue(wav.startswith(b"RIFF"))
        self.assertEqual([item["teks"] for item in timeline], ["Halo dunia."])
        load_voice.assert_called_once_with(None, "id")
        synth.assert_called_once_with(voice, "Halo dunia.")
    def test_karaoke_rejects_unknown_engine(self):
        with self.assertRaisesRegex(ValueError, "Engine TTS tidak dikenal"):
            media_engine.karaoke_wav("Halo dunia.", bahasa="id", engine="unknown")


    def test_espeak_model_catalog_enumerates_installed_voice_file_ids(self):
        output = (
            "Pty Language Age/Gender VoiceName File Other Languages\n"
            " 5 en --/M English en\n"
            " 5 en-us --/M English_America en-us\n"
            " 5 af --/M Afrikaans gmw/af\n"
        ).encode()
        with patch("brain_app.media.shutil.which", return_value="/usr/bin/espeak-ng"), \
             patch("brain_app.media.subprocess.run", return_value=Mock(returncode=0, stdout=output)):
            models = media_engine.daftar_voice_espeak_ng()

        by_id = {item["id"]: item for item in models}
        self.assertEqual(set(by_id), {"en", "en-us", "gmw/af"})
        self.assertEqual(by_id["gmw/af"]["language"], "af")
        self.assertEqual(by_id["gmw/af"]["label"], "Afrikaans")
        self.assertTrue(all(item["available"] for item in models))

    def test_language_validator_accepts_espeak_locale_and_variant_tags(self):
        self.assertTrue(media_engine.bahasa_voice_valid("en-sc"))
        self.assertTrue(media_engine.bahasa_voice_valid("zh-yue"))
        self.assertTrue(media_engine.bahasa_voice_valid("pt-br"))
        self.assertFalse(media_engine.bahasa_voice_valid("../etc/passwd"))

    def test_espeak_resolver_uses_the_exact_selected_model_id(self):
        output = (
            "Pty Language Age/Gender VoiceName File Other Languages\n"
            " 5 af --/M Afrikaans gmw/af\n"
            " 5 en --/M English en\n"
        ).encode()
        with patch("brain_app.media.shutil.which", return_value="/usr/bin/espeak-ng"), \
             patch("brain_app.media.subprocess.run", return_value=Mock(returncode=0, stdout=output)):
            executable, voice = media_engine._resolve_espeak_ng("af", "gmw/af")

        self.assertEqual(executable, "/usr/bin/espeak-ng")
        self.assertEqual(voice, "gmw/af")

    def test_espeak_resolver_checks_installed_language_voice(self):
        voice_list = Mock(returncode=0, stdout=b"Pty Language Age/Gender VoiceName File\n 5 id --/M Indonesian id\n")
        with patch("brain_app.media.shutil.which", return_value="/usr/bin/espeak-ng"), \
             patch("brain_app.media.subprocess.run", return_value=voice_list) as run:
            executable, voice = media_engine._resolve_espeak_ng("id")

        self.assertEqual(executable, "/usr/bin/espeak-ng")
        self.assertEqual(voice, "id")
        self.assertEqual(run.call_args.args[0], ["/usr/bin/espeak-ng", "--voices=all"])

    def test_espeak_synthesis_reads_complete_temp_wav(self):
        expected_audio = self._wav_bytes()

        def fake_run(args, **kwargs):
            Path(args[-1]).write_bytes(expected_audio)
            return Mock(returncode=0, stderr=b"")

        with patch("brain_app.media.subprocess.run", side_effect=fake_run) as run:
            actual_audio = media_engine._sintesis_espeak_ng(
                "/usr/bin/espeak-ng", "id", "Halo dunia."
            )

        self.assertEqual(actual_audio, expected_audio)
        self.assertEqual(run.call_args.args[0][:4], [
            "/usr/bin/espeak-ng", "-v", "id", "--stdin"
        ])
        self.assertEqual(run.call_args.args[0][-2], "-w")





class OllamaToolCompatibilityTests(SimpleTestCase):
    def test_retries_without_tools_when_model_template_rejects_tool_schema(self):
        from brain_app import providers

        error_response = Mock(status_code=400)
        error_response.text = '{"error":"Value looks like object, but can\'t find closing \'}\' symbol"}'
        http_error = requests.HTTPError("Ollama HTTP 400", response=error_response)
        success = {"message": {"content": "Jawaban langsung", "tool_calls": []}}

        with patch("brain_app.providers.force_ollama_vulkan", return_value=False), \
             patch("brain_app.providers._ollama_post_json", side_effect=[http_error, success]) as post:
            result = providers._chat_ollama(
                "lfm3-nothink:latest",
                [{"role": "system", "content": "Aturan SIFO"}, {"role": "user", "content": "Halo"}],
                [{"type": "function", "function": {"name": "cari_di_internet", "parameters": {"type": "object"}}}],
            )

        self.assertEqual(result["content"], "Jawaban langsung")
        self.assertEqual(result["tool_calls"], [])
        self.assertEqual(post.call_count, 2)
        first_payload = post.call_args_list[0].args[1]
        retry_payload = post.call_args_list[1].args[1]
        self.assertIn("tools", first_payload)
        self.assertNotIn("tools", retry_payload)
        self.assertIn("Do not claim to have searched the web", retry_payload["messages"][0]["content"])

    def test_does_not_retry_unrelated_ollama_http_400(self):
        from brain_app import providers

        error_response = Mock(status_code=400)
        error_response.text = '{"error":"model not found"}'
        http_error = requests.HTTPError("Ollama HTTP 400", response=error_response)
        with patch("brain_app.providers.force_ollama_vulkan", return_value=False), \
             patch("brain_app.providers._ollama_post_json", side_effect=http_error) as post:
            with self.assertRaises(requests.HTTPError):
                providers._chat_ollama("model", [{"role": "user", "content": "Halo"}], [{"type": "function"}])
        post.assert_called_once()


class CustomProfileChatTests(SimpleTestCase):
    def test_chat_llm_uses_selected_saved_profile_without_switching_global_provider(self):
        from brain_app import providers
        profile = {
            "id": "profile123", "base_url": "https://custom.example/v1",
            "api_key": "profile-secret", "models": ["model-a"],
        }
        with patch("brain_app.providers._read_custom_profiles", return_value={"profiles": [profile]}), \
             patch("brain_app.providers._profile_verification_is_recent", return_value=True):
            with patch("brain_app.providers._chat_openai_endpoint", return_value={"content": "profile response", "tool_calls": []}) as send:
                result = providers.chat_llm(
                    [{"role": "user", "content": "test"}],
                    otak=("custom_profile_profile123", "model-a"),
                )
        self.assertEqual(result["content"], "profile response")
        send.assert_called_once()
        self.assertEqual(send.call_args.args[:3], ("https://custom.example/v1", "profile-secret", "model-a"))


class ModelApiTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username="api-admin", password="test-password-strong", is_staff=True
        )
        self.client.defaults["HTTP_HOST"] = "localhost"
        self.client.force_login(user)



    @patch("brain_app.views.media_engine.karaoke_wav", return_value=(b"RIFFfake", [{
        "teks": "Hello world.", "mulai": 0, "selesai": 1.0,
        "indeks_mulai": 0, "indeks_selesai": 12,
    }]))
    @patch("brain_app.views.media_engine.daftar_voice_espeak_ng", return_value=[{
        "id": "en-us", "label": "English America", "language": "en-US", "available": True,
    }])
    def test_karaoke_api_routes_the_exact_selected_espeak_model(self, _models, synth):
        response = self.client.post(
            reverse("api_suara_karaoke"),
            data=json.dumps({
                "teks": "Hello world.", "engine": "espeak-ng",
                "bahasa": "en-US", "voice_id": "en-us",
            }),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["engine"], "espeak-ng")
        self.assertEqual(response.json()["voice_id"], "en-us")
        synth.assert_called_once_with("Hello world.", "en-US", "en-us", engine="espeak-ng")

    @patch("brain_app.views.media_engine.karaoke_wav", return_value=(b"RIFFfake", [{
        "teks": "Halo dunia.", "mulai": 0, "selesai": 1.0,
        "indeks_mulai": 0, "indeks_selesai": 11,
    }]))
    @patch("brain_app.views.media_engine.daftar_voice", return_value=[{
        "id": "custom-indonesia", "label": "Indonesian Custom",
        "language": "id", "available": True,
    }])
    def test_karaoke_api_routes_the_exact_selected_piper_profile(self, _profiles, synth):
        response = self.client.post(
            reverse("api_suara_karaoke"),
            data=json.dumps({
                "teks": "Halo dunia.", "engine": "piper",
                "bahasa": "id", "voice_id": "custom-indonesia",
            }),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["voice_id"], "custom-indonesia")
        synth.assert_called_once_with("Halo dunia.", "id", "custom-indonesia", engine="piper")

    @patch("brain_app.views.media_engine.daftar_voice_espeak_ng", return_value=[{
        "id": "en-us", "label": "English America", "language": "en-US", "available": True,
    }])
    def test_karaoke_api_rejects_an_uninstalled_espeak_model(self, _models):
        response = self.client.post(
            reverse("api_suara_karaoke"),
            data=json.dumps({
                "teks": "Hello world.", "engine": "espeak-ng",
                "bahasa": "en-US", "voice_id": "not-installed",
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("tidak terpasang", response.json()["error"].lower())


    @patch("brain_app.views.konfig_aktif", return_value=("ollama", "qwen2.5:3b"))
    @patch("brain_app.views.daftar_provider", return_value=[{"id": "ollama", "label": "Ollama", "models": ["qwen2.5:3b"]}])
    def test_models_endpoint(self, _providers, _active):
        response = self.client.get(reverse("api_models"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["active"]["provider"], "ollama")
        self.assertEqual(response.json()["providers"][0]["models"], ["qwen2.5:3b"])

    @patch.dict("os.environ", {"SIFO_FORCE_OLLAMA_VULKAN": "1"})
    @patch("brain_app.views.konfig_aktif", return_value=("ollama", "qwen3:latest"))
    @patch("brain_app.views.daftar_provider", return_value=[
        {"id": "ollama", "label": "Ollama", "models": ["qwen3:latest"]},
        {"id": "openrouter", "label": "OpenRouter", "models": ["any-model"]},
        {"id": "litellm", "label": "LiteLLM", "models": ["custom-model"]},
    ])
    def test_vulkan_mode_keeps_all_provider_choices(self, _providers, _active):
        response = self.client.get(reverse("api_models"))
        self.assertEqual(response.status_code, 200)
        ids = [item["id"] for item in response.json()["providers"]]
        self.assertEqual(ids, ["ollama", "openrouter", "litellm"])

    @patch.dict("os.environ", {"SIFO_FORCE_OLLAMA_VULKAN": "1"})
    @patch("brain_app.views.simpan_konfig", return_value={"provider": "openrouter", "model": "any-model"})
    def test_vulkan_mode_does_not_block_remote_provider_selection(self, save_config):
        response = self.client.post(
            reverse("api_set_model"),
            data='{"provider":"openrouter","model":"any-model"}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        save_config.assert_called_once_with("openrouter", "any-model")

    @patch.dict("os.environ", {"SIFO_FORCE_OLLAMA_VULKAN": "1"})
    @patch("brain_app.views.konfig_aktif", return_value=("openrouter", "any-model"))
    def test_remote_provider_is_not_subject_to_local_vram_gate(self, _active):
        from brain_app.views import _require_full_vulkan_gpu
        self.assertIsNone(_require_full_vulkan_gpu({"jawaban": "remote response"}))

    def test_set_model_rejects_invalid_json(self):
        response = self.client.post(
            reverse("api_set_model"), data="{invalid", content_type="application/json"
        )
        self.assertEqual(response.status_code, 400)

    @patch("brain_app.views.daftar_provider", return_value=[])
    @patch("brain_app.views.konfig_aktif", return_value=("ollama", "qwen2.5:3b"))
    def test_provider_config_rejects_unsupported_http_method(self, _active, _providers):
        response = self.client.put(reverse("api_konfig"), data="{}", content_type="application/json")
        self.assertEqual(response.status_code, 405)

    @patch("brain_app.views.simpan_konfig", return_value={"provider": "ollama", "model": "qwen2.5:3b"})
    def test_set_model_saves_selection(self, save_config):
        response = self.client.post(
            reverse("api_set_model"),
            data='{"provider":"ollama","model":"qwen2.5:3b"}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        save_config.assert_called_once_with("ollama", "qwen2.5:3b")

    @patch("brain_app.views.simpan_konfig", return_value={"provider": "ollama", "model": "qwen2.5:3b"})
    def test_set_model_requires_csrf(self, save_config):
        client = Client(enforce_csrf_checks=True)
        client.defaults["HTTP_HOST"] = "localhost"
        client.force_login(get_user_model().objects.get(username="api-admin"))
        client.get(reverse("index"))
        response = client.post(
            reverse("api_set_model"),
            data='{"provider":"ollama","model":"qwen2.5:3b"}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
        token = client.cookies["csrftoken"].value
        response = client.post(
            reverse("api_set_model"),
            data='{"provider":"ollama","model":"qwen2.5:3b"}',
            content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, 200)
        save_config.assert_called_once_with("ollama", "qwen2.5:3b")


class DebateEngineTests(SimpleTestCase):
    def setUp(self):
        self.knowledge_patch = patch("brain_app.debat.tool_cari_lokal", return_value="Konteks lokal uji")
        self.knowledge_patch.start()
        self.addCleanup(self.knowledge_patch.stop)
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tempdir.name) / "debate-tests.sqlite3"
        db = sqlite3.connect(self.db_path)
        db.execute("""CREATE TABLE debat (
            id TEXT PRIMARY KEY, topik TEXT, peserta TEXT, transkrip TEXT, sintesis TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""")
        db.commit()
        db.close()

    def tearDown(self):
        self.tempdir.cleanup()

    def _fake_db(self):
        return sqlite3.connect(self.db_path, timeout=30)

    @patch("brain_app.debat.get_db")
    @patch("brain_app.debat.daftar_otak_tersedia", return_value=["ollama::model-a", "ollama::model-b"])
    @patch("brain_app.debat.threading.Thread.start")
    def test_debate_accepts_supported_round_modes(self, _start, _models, get_db_mock):
        from brain_app import debat
        get_db_mock.side_effect = self._fake_db
        for rounds in (1, 2, 3, "unlimited", "consensus"):
            debate_id = debat.mulai_debat("Tema utama dan subtema terkait", ["ollama::model-a", "ollama::model-b"], rounds, owner_id=17)
            db = self._fake_db()
            row = db.execute("SELECT rounds,status,owner_id FROM debat WHERE id=?", (debate_id,)).fetchone()
            db.execute("UPDATE debat SET status='selesai' WHERE id=?", (debate_id,))
            db.commit()
            db.close()
            self.assertEqual(row, (str(rounds), "jalan", 17))

    @patch("brain_app.debat.get_db")
    @patch("brain_app.debat.daftar_otak_tersedia", return_value=["ollama::model-a", "ollama::model-b"])
    def test_debate_rejects_unsupported_rounds(self, _models, get_db_mock):
        from brain_app import debat
        get_db_mock.side_effect = self._fake_db
        for rounds in (0, 4, "forever", None):
            with self.assertRaises(ValueError):
                debat.mulai_debat("Topik", ["ollama::model-a", "ollama::model-b"], rounds, owner_id=17)

    @patch("brain_app.debat.get_db")
    @patch("brain_app.debat.daftar_otak_tersedia", return_value=["ollama::model-a", "ollama::model-b"])
    @patch("brain_app.debat.threading.Thread.start")
    def test_stop_request_is_persisted_for_owner(self, _start, _models, get_db_mock):
        from brain_app import debat
        get_db_mock.side_effect = self._fake_db
        debate_id = debat.mulai_debat("Topik stop", ["ollama::model-a", "ollama::model-b"], "unlimited", owner_id=23)
        result = debat.hentikan_debat(debate_id, owner_id=23)
        self.assertTrue(result["ok"])
        db = self._fake_db()
        stop_requested = db.execute("SELECT stop_requested FROM debat WHERE id=?", (debate_id,)).fetchone()[0]
        db.close()
        self.assertEqual(stop_requested, 1)
        self.assertFalse(debat.hentikan_debat(debate_id, owner_id=99)["ok"])

    @patch("brain_app.debat.get_db")
    @patch("brain_app.debat.daftar_otak_tersedia", return_value=["ollama::model-a", "ollama::model-b"])
    @patch("brain_app.debat.threading.Thread.start")
    def test_transcript_is_saved_incrementally(self, _start, _models, get_db_mock):
        from brain_app import debat
        get_db_mock.side_effect = self._fake_db
        debate_id = debat.mulai_debat("Topik transkrip", ["ollama::model-a", "ollama::model-b"], 1, owner_id=31)
        debat._tambah_transkrip(debate_id, {"nama": "ollama:model-a", "ronde": 1, "teks": "Argumen uji", "status": "ok"})
        db = self._fake_db()
        transcript = json.loads(db.execute("SELECT transkrip FROM debat WHERE id=?", (debate_id,)).fetchone()[0])
        db.close()
        self.assertEqual(len(transcript), 1)
        self.assertEqual(transcript[0]["teks"], "Argumen uji")


    def test_consensus_vote_parser_accepts_indonesian_and_english(self):
        from brain_app.debat import _vote_from_text
        self.assertEqual(_vote_from_text("Analisis selesai.\nVOTE: AGREE"), "agree")
        self.assertEqual(_vote_from_text("Keputusan final\nVOTE: SETUJU"), "agree")
        self.assertEqual(_vote_from_text("Masih ada celah.\nVOTE: REVISE"), "revise")
        self.assertEqual(_vote_from_text("VOTE: DISAGREE"), "disagree")
        self.assertEqual(_vote_from_text("Jawaban biasa tanpa voting"), "unknown")

    def test_saved_custom_api_profiles_are_independent_collaborators(self):
        from brain_app import debat
        with patch("brain_app.debat.daftar_custom_profiles", return_value=[{
            "id": "profile123", "label": "Custom Research", "base_url": "https://api.example/v1",
            "key_ada": True, "models": ["research-model", "coder-model"],
        }]), patch("brain_app.providers.ollama_models", return_value=[]):
            available = debat.daftar_otak_tersedia()
        self.assertIn("custom_profile_profile123::research-model", available)
        self.assertIn("custom_profile_profile123::coder-model", available)

    def test_pause_and_resume_are_persisted_for_session_owner(self):
        from brain_app import debat
        debate_id = self._create_debate("unlimited")
        with patch("brain_app.debat.get_db", side_effect=self._fake_db):
            paused = debat.jeda_debat(debate_id, owner_id=41)
            db = self._fake_db()
            paused_status = db.execute("SELECT status FROM debat WHERE id=?", (debate_id,)).fetchone()[0]
            db.close()
            resumed = debat.lanjutkan_debat(debate_id, owner_id=41)
            db = self._fake_db()
            resumed_status = db.execute("SELECT status FROM debat WHERE id=?", (debate_id,)).fetchone()[0]
            db.close()
            wrong_owner = debat.jeda_debat(debate_id, owner_id=999)
        self.assertTrue(paused["ok"])
        self.assertEqual(paused_status, "jeda")
        self.assertTrue(resumed["ok"])
        self.assertEqual(resumed_status, "jalan")
        self.assertFalse(wrong_owner["ok"])

    def test_unanimous_votes_end_consensus_mode(self):
        from brain_app import debat
        debate_id = self._create_debate("consensus")
        with patch("brain_app.debat.get_db", side_effect=self._fake_db):
            with patch("brain_app.debat.chat_llm", side_effect=[
                {"content": "Solusi sudah aman.\nVOTE: AGREE"},
                {"content": "Saya setuju setelah menguji risiko.\nVOTE: SETUJU"},
                {"content": "Konsensus valid."},
            ]) as chat:
                with patch("brain_app.debat.belajar_dari_interaksi", return_value={"ok": False}):
                    with patch("brain_app.debat._arsipkan"):
                        debat._jalankan(debate_id)
                        status = debat.status_debat(debate_id, owner_id=41)
        self.assertEqual(status["status"], "konsensus")
        self.assertEqual(status["ronde"], 1)
        self.assertIn("Konsensus valid", status["sintesis"])
        self.assertEqual(chat.call_count, 3)

    def test_all_remaining_agents_failing_keeps_last_successful_answer(self):
        from brain_app import debat
        debate_id = self._create_debate(2)
        with patch("brain_app.debat.get_db", side_effect=self._fake_db):
            with patch("brain_app.debat.chat_llm", side_effect=[
                {"content": "Solusi awal dari model A"},
                {"content": "Jawaban terakhir yang valid dari model B"},
                RuntimeError("A offline"), RuntimeError("B offline"),
                RuntimeError("moderator B offline"), RuntimeError("moderator A offline"),
            ]):
                with patch("brain_app.debat.belajar_dari_interaksi", return_value={"ok": False}):
                    with patch("brain_app.debat._arsipkan"):
                        debat._jalankan(debate_id)
                        status = debat.status_debat(debate_id, owner_id=41)
        self.assertEqual(status["status"], "parsial")
        self.assertIn("Jawaban terakhir yang valid dari model B", status["sintesis"])
        self.assertIn("Semua agen", status["error"])

    def test_one_surviving_agent_cannot_claim_multi_ai_consensus(self):
        from brain_app import debat
        debate_id = self._create_debate("consensus")
        with patch("brain_app.debat.get_db", side_effect=self._fake_db):
            with patch("brain_app.debat.chat_llm", side_effect=[
                RuntimeError("model A offline"),
                {"content": "Solusi tampak benar.\nVOTE: AGREE"},
                {"content": "Rekomendasi sementara."},
            ]):
                with patch("brain_app.debat.belajar_dari_interaksi", return_value={"ok": False}):
                    with patch("brain_app.debat._arsipkan"):
                        debat._jalankan(debate_id)
                        status = debat.status_debat(debate_id, owner_id=41)
        self.assertEqual(status["status"], "parsial")
        self.assertNotIn("Konsensus tercapai", status["progres"])
        self.assertIn("dua agen sehat", status["error"])

    def _create_debate(self, rounds):
        from brain_app import debat
        with patch("brain_app.debat.get_db", side_effect=self._fake_db), \
             patch("brain_app.debat.daftar_otak_tersedia", return_value=["ollama::model-a", "ollama::model-b"]), \
             patch("brain_app.debat.threading.Thread.start"):
            return debat.mulai_debat(
                "Topik integrasi debat", ["ollama::model-a", "ollama::model-b"], rounds, owner_id=41
            )

    def test_finite_debate_runs_every_model_and_saves_synthesis(self):
        from brain_app import debat
        debate_id = self._create_debate(1)
        with patch("brain_app.debat.get_db", side_effect=self._fake_db), \
             patch("brain_app.debat.chat_llm", side_effect=[
                 {"content": "Argumen model A"}, {"content": "Sanggahan model B"},
                 {"content": "Kesimpulan bersama"},
             ]), \
             patch("brain_app.debat.belajar_dari_interaksi", return_value={"ok": False}), \
             patch("brain_app.debat._arsipkan"):
            debat._jalankan(debate_id)
            status = debat.status_debat(debate_id, owner_id=41)
        self.assertEqual(status["status"], "selesai")
        self.assertEqual(len(status["transkrip"]), 2)
        self.assertEqual(status["sintesis"], "Kesimpulan bersama")

    def test_unlimited_debate_stops_after_stop_request(self):
        from brain_app import debat
        debate_id = self._create_debate("unlimited")
        with patch("brain_app.debat.get_db", side_effect=self._fake_db), \
             patch("brain_app.debat._stop_diminta", side_effect=[False, False, True, True, True, True]), \
             patch("brain_app.debat.chat_llm", return_value={"content": "Argumen pertama"}) as chat, \
             patch("brain_app.debat.belajar_dari_interaksi", return_value={"ok": True}) as learn, \
             patch("brain_app.debat._arsipkan"):
            debat._jalankan(debate_id)
            status = debat.status_debat(debate_id, owner_id=41)
        self.assertEqual(status["status"], "dihentikan")
        self.assertEqual(status["ronde"], 1)
        self.assertEqual(len(status["transkrip"]), 1)
        self.assertEqual(status["knowledge_count"], 0)
        learn.assert_not_called()
        chat.assert_called_once()

    def test_one_model_failure_does_not_stop_other_participant(self):
        from brain_app import debat
        debate_id = self._create_debate(1)
        with patch("brain_app.debat.get_db", side_effect=self._fake_db), \
             patch("brain_app.debat.chat_llm", side_effect=[
                 RuntimeError("provider offline"), {"content": "Model B tetap menjawab"},
                 {"content": "Sintesis dengan satu model"},
             ]), \
             patch("brain_app.debat.belajar_dari_interaksi", return_value={"ok": False}), \
             patch("brain_app.debat._arsipkan"):
            debat._jalankan(debate_id)
            status = debat.status_debat(debate_id, owner_id=41)
        self.assertEqual(status["status"], "parsial")
        self.assertEqual([x["status"] for x in status["transkrip"]], ["gagal", "ok"])
        self.assertIn("dua agen sehat", status["error"])


    def test_hiding_one_debate_keeps_transcript_and_knowledge_data(self):
        from brain_app import debat
        debate_id = self._create_debate(1)
        db = self._fake_db()
        transcript = json.dumps([{"nama": "AI A", "ronde": 1, "teks": "argumen tetap ada", "status": "ok"}])
        db.execute("UPDATE debat SET transkrip=? WHERE id=?", (transcript, debate_id))
        db.execute("CREATE TABLE IF NOT EXISTS catatan (judul TEXT)")
        db.execute("INSERT INTO catatan(judul) VALUES ('hasil-belajar')")
        db.commit()
        db.close()
        with patch("brain_app.debat.get_db", side_effect=self._fake_db):
            result = debat.sembunyikan_riwayat_debat(debate_id, owner_id=41)
            history = debat.riwayat_debat(owner_id=41)
        db = self._fake_db()
        row = db.execute("SELECT hidden,transkrip FROM debat WHERE id=?", (debate_id,)).fetchone()
        knowledge = db.execute("SELECT judul FROM catatan").fetchone()[0]
        db.close()
        self.assertTrue(result["ok"])
        self.assertEqual(history, [])
        self.assertEqual(row[0], 1)
        self.assertEqual(json.loads(row[1])[0]["teks"], "argumen tetap ada")
        self.assertEqual(knowledge, "hasil-belajar")

    def test_hiding_all_debates_keeps_all_database_rows(self):
        from brain_app import debat
        self._create_debate(1)
        self._create_debate(2)
        with patch("brain_app.debat.get_db", side_effect=self._fake_db):
            result = debat.sembunyikan_semua_riwayat_debat(owner_id=41)
            history = debat.riwayat_debat(owner_id=41)
        db = self._fake_db()
        rows = db.execute("SELECT COUNT(*),SUM(hidden) FROM debat").fetchone()
        db.close()
        self.assertTrue(result["ok"])
        self.assertEqual(result["hidden_count"], 2)
        self.assertEqual(history, [])
        self.assertEqual(rows, (2, 2))

    def test_orphaned_worker_session_is_marked_failed(self):
        from brain_app import debat
        debate_id = self._create_debate(1)
        db = self._fake_db()
        db.execute("UPDATE debat SET worker_pid=-99999 WHERE id=?", (debate_id,))
        db.commit()
        db.close()
        with patch("brain_app.debat.get_db", side_effect=self._fake_db):
            status = debat.status_debat(debate_id, owner_id=41)
        self.assertEqual(status["status"], "gagal")
        self.assertIn("terputus", status["progres"].lower())


class RestrictedCliTests(SimpleTestCase):
    def test_blocks_shell_operators(self):
        with patch("brain_app.skills.CLI_MODE", "restricted"):
            for command in ("ls; id", "echo hi && id", "echo $HOME", "ls | cat", "echo hi > file"):
                allowed, _ = perintah_izinkan(command)
                self.assertFalse(allowed, command)

    def test_allows_single_read_only_command(self):
        with patch("brain_app.skills.CLI_MODE", "restricted"):
            allowed, reason = perintah_izinkan("uname -a")
            self.assertTrue(allowed, reason)

    def test_blocks_arbitrary_file_read(self):
        with patch("brain_app.skills.CLI_MODE", "restricted"):
            allowed, _ = perintah_izinkan("cat /etc/passwd")
            self.assertFalse(allowed)


class GitSqliteOrchestratorTests(SimpleTestCase):
    def test_git_commit_and_clean_worktree(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = ensure_repo(Path(temp) / "vault")
            atomic_write(repo / "note.md", "# note\n")
            self.assertTrue(commit_repo(repo, "test note"))
            self.assertEqual(run_git(repo, "status", "--porcelain").stdout.strip(), "")
            self.assertFalse(commit_repo(repo, "nothing changed"))

    def test_sqlite_online_snapshot_integrity(self):
        import subprocess
        from brain_app.orchestrator import _seven_zip_binary

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            db = sqlite3.connect(root / "source.sqlite3")
            db.execute("CREATE TABLE sample(id INTEGER PRIMARY KEY, value TEXT)")
            db.execute("INSERT INTO sample(value) VALUES ('snapshot-ok')")
            db.commit()
            metadata = create_sqlite_snapshot(db, root / "snapshot.sqlite3")
            archive = root / "snapshot.sqlite3.7z"
            self.assertGreater(metadata["size_bytes"], 0)
            self.assertTrue(archive.is_file())
            with tempfile.TemporaryDirectory() as extracted:
                subprocess.run(
                    [_seven_zip_binary(), "x", str(archive), f"-o{extracted}", "-y"],
                    check=True, capture_output=True, text=True, timeout=120,
                )
                snapshot = sqlite3.connect(Path(extracted) / "snapshot.sqlite3")
                self.assertEqual(snapshot.execute("SELECT value FROM sample").fetchone()[0], "snapshot-ok")
                self.assertEqual(snapshot.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                snapshot.close()
            db.close()



class RequestyProviderIsolationTests(SimpleTestCase):
    @patch("brain_app.providers.requests.get")
    def test_requesty_catalog_uses_requesty_price_fields_and_official_free_list(self, mock_get):
        response = Mock()
        response.status_code = 200
        response.json.return_value = {"object": "list", "data": [
            {"id": "nvidia/nemotron-3-super-120b-a12b", "api": "chat",
             "input_price": 0, "output_price": 0, "context_window": 131072},
            {"id": "openai/gpt-6-luna", "api": "chat",
             "input_price": 0.000002, "output_price": 0.00001},
            {"id": "vendor/unknown", "api": "chat"},
            {"id": "vendor/partial-price", "api": "chat", "input_price": 0},
            {"id": "nvidia/nemotron-3-ultra-550b-a55b", "api": "chat",
             "input_price": 0.000001, "output_price": 0.000001},
            {"id": "vendor/image-model", "api": "image",
             "input_price": 0, "output_price": 0},
        ]}
        mock_get.return_value = response

        catalog = provider_engine.discover_requesty_model_catalog("sk-requesty-test")
        by_id = {item["id"]: item for item in catalog}
        self.assertEqual(by_id["nvidia/nemotron-3-super-120b-a12b"]["tier_class"], "free")
        self.assertEqual(by_id["openai/gpt-6-luna"]["tier_class"], "paid")
        self.assertEqual(by_id["vendor/unknown"]["tier_class"], "unknown")
        self.assertEqual(by_id["vendor/partial-price"]["tier_class"], "unknown")
        self.assertEqual(by_id["nvidia/nemotron-3-ultra-550b-a55b"]["tier_class"], "paid")
        self.assertNotIn("vendor/image-model", by_id)
        self.assertEqual(mock_get.call_args.args[0], "https://router.requesty.ai/v1/models")

    def test_requesty_auto_tier_only_allows_verified_free_models(self):
        catalog = [
            {"id": "model-free", "tier_class": "free"},
            {"id": "model-paid", "tier_class": "paid"},
            {"id": "model-unknown", "tier_class": "unknown"},
        ]
        self.assertEqual(
            [item["id"] for item in provider_engine._models_allowed_for_tier("requesty", catalog, "free")],
            ["model-free"],
        )
        self.assertEqual(
            [item["id"] for item in provider_engine._models_allowed_for_tier("requesty", catalog, "paid")],
            ["model-free", "model-paid"],
        )

    @patch("brain_app.providers.ollama_models", return_value=[])
    @patch("brain_app.providers.konfig_aktif", return_value=("litellm", "local-model"))
    @patch("brain_app.providers.daftar_custom_profiles")
    def test_requesty_auto_key_catalogue_is_selectable_in_chat_picker(
        self, profiles, _active, _local_models
    ):
        profiles.return_value = [{
            "id": "requesty123456",
            "provider_id": "requesty",
            "provider_label": "Requesty",
            "label": "Requesty API key",
            "verification_status": "valid",
            "resolved_tier": "all",
            "key_ada": True,
            "account_tier": "auto",
            "models": ["free-model", "paid-model", "unknown-model"],
            "catalog_models": ["free-model", "paid-model", "unknown-model"],
            "model_catalog": [
                {"id": "free-model", "tier_class": "free"},
                {"id": "paid-model", "tier_class": "paid"},
                {"id": "unknown-model", "tier_class": "unknown"},
            ],
            "full_model_catalog": [],
            "base_url": "https://router.requesty.ai/v1",
        }]

        choices = provider_engine.daftar_provider()
        requesty = next(item for item in choices if item.get("provider_id") == "requesty")

        self.assertEqual(
            requesty["models"], ["free-model", "paid-model", "unknown-model"]
        )
        self.assertTrue(requesty["can_select"])


    @patch("brain_app.providers.requests.get")
    def test_ambiguous_sk_key_is_not_guessed_as_requesty_when_openai_rejects_it(self, mock_get):
        response = Mock()
        response.status_code = 401
        mock_get.side_effect = [response, response, response, response]
        with self.assertRaisesRegex(ValueError, "Key sk- belum terverifikasi"):
            provider_engine.detect_custom_provider("sk-generic-test")

    def test_all_documented_unique_provider_key_prefixes_are_detected(self):
        cases = (
            ("sk-or-v1-test", "openrouter", "https://openrouter.ai/api/v1"),
            ("rqsty-test", "requesty", "https://router.requesty.ai/v1"),
            ("gsk_test", "groq", "https://api.groq.com/openai/v1"),
            ("AQ.test", "google", "https://generativelanguage.googleapis.com/v1beta/openai"),
            ("AIza-test", "google", "https://generativelanguage.googleapis.com/v1beta/openai"),
            ("xai-test", "xai", "https://api.x.ai/v1"),
            ("xai_test", "xai", "https://api.x.ai/v1"),
            ("csk-test", "cerebras", "https://api.cerebras.ai/v1"),
            ("csk_test", "cerebras", "https://api.cerebras.ai/v1"),
            ("fw_test", "fireworks", "https://api.fireworks.ai/inference/v1"),
            ("pplx-test", "perplexity", "https://api.perplexity.ai"),
            ("sk-proj-test", "openai", "https://api.openai.com/v1"),
            ("sk-svcacct-test", "openai", "https://api.openai.com/v1"),
        )
        for key, expected_provider, expected_url in cases:
            with self.subTest(key_prefix=key.split("test")[0]):
                provider, _label, base_url = provider_engine.detect_custom_provider(key)
                self.assertEqual(provider, expected_provider)
                self.assertEqual(base_url, expected_url)

    @patch("brain_app.providers.requests.get")
    def test_legacy_openai_sk_key_is_detected_only_after_openai_authenticates(self, mock_get):
        response = Mock()
        response.status_code = 200
        response.json.return_value = {"data": [{"id": "gpt-4.1-mini"}]}
        rejected = Mock(status_code=401)
        mock_get.side_effect = [response, rejected, rejected, rejected]
        provider, label, base_url = provider_engine.detect_custom_provider("sk-legacy-test")
        self.assertEqual(provider, "openai")
        self.assertEqual(base_url, "https://api.openai.com/v1")

    @patch("brain_app.providers.requests.get")
    def test_legacy_sk_key_detects_requesty_only_after_authenticated_catalogue(self, mock_get):
        openai_response = Mock(status_code=401)
        requesty_response = Mock(status_code=200)
        requesty_response.json.return_value = {"data": [{"id": "vendor/model"}]}
        rejected = Mock(status_code=401)
        mock_get.side_effect = [openai_response, requesty_response, rejected, rejected]

        provider, label, base_url = provider_engine.detect_custom_provider("sk-legacy-requesty")

        self.assertEqual(provider, "requesty")
        self.assertEqual(base_url, "https://router.requesty.ai/v1")
        self.assertEqual(mock_get.call_count, 4)
        self.assertTrue(all(call.kwargs["headers"]["Authorization"] == "Bearer sk-legacy-requesty"
                            for call in mock_get.call_args_list))

    @patch("brain_app.providers.requests.get")
    def test_legacy_sk_key_detects_deepseek_after_other_providers_reject(self, mock_get):
        rejected = Mock(status_code=401)
        deepseek = Mock(status_code=200)
        deepseek.json.return_value = {"data": [{"id": "deepseek-chat"}]}
        mock_get.side_effect = [rejected, rejected, deepseek, rejected]

        provider, label, base_url = provider_engine.detect_custom_provider("sk-deepseek-test")

        self.assertEqual(provider, "deepseek")
        self.assertEqual(base_url, "https://api.deepseek.com")
        self.assertEqual(mock_get.call_count, 4)
        self.assertEqual(mock_get.call_args_list[2].args[0], "https://api.deepseek.com/models")

    @patch("brain_app.providers.requests.get")
    def test_legacy_sk_key_detects_siliconflow_after_other_providers_reject(self, mock_get):
        rejected = Mock(status_code=401)
        siliconflow = Mock(status_code=200)
        siliconflow.json.return_value = {"data": [{"id": "Qwen/Qwen2.5-7B-Instruct"}]}
        mock_get.side_effect = [rejected, rejected, rejected, siliconflow]

        provider, label, base_url = provider_engine.detect_custom_provider("sk-siliconflow-test")

        self.assertEqual(provider, "siliconflow")
        self.assertEqual(base_url, "https://api.siliconflow.com/v1")
        self.assertEqual(mock_get.call_count, 4)

    @patch("brain_app.providers.requests.get")
    def test_nvapi_key_selects_only_endpoint_that_authenticates(self, mock_get):
        nvidia_response = Mock(status_code=401)
        novita_response = Mock(status_code=200)
        novita_response.json.return_value = {"data": [{"id": "vendor/model"}]}
        mock_get.side_effect = [nvidia_response, novita_response]

        provider, label, base_url = provider_engine.detect_custom_provider("nvapi-test-key")

        self.assertEqual(provider, "novita")
        self.assertEqual(base_url, "https://api.novita.ai/v3/openai")
        self.assertEqual(mock_get.call_count, 2)

    def test_explicit_provider_selection_resolves_generic_key_format(self):
        provider, label, base_url = provider_engine.detect_custom_provider(
            "provider-specific-secret", "mistral"
        )
        self.assertEqual(provider, "mistral")
        self.assertEqual(base_url, "https://api.mistral.ai/v1")

    @patch("brain_app.providers.requests.post")
    def test_requesty_key_verification_is_read_only_and_uses_authenticated_catalog(self, mock_post):
        catalog = [{"id": "model-free", "tier_class": "free"}]
        result = provider_engine.verify_requesty_api_key(
            "rqsty-test-key", catalog, model="model-free"
        )
        self.assertEqual(result, "model-free")
        # Authentication is established by GET /v1/models; do not send a
        # billable test completion during model selection.
        mock_post.assert_not_called()

        with self.assertRaisesRegex(ValueError, "API key Requesty tidak valid"):
            provider_engine.verify_requesty_api_key("", catalog, model="model-free")
        with self.assertRaisesRegex(provider_engine.ModelUnavailable, "tidak ada pada katalog"):
            provider_engine.verify_requesty_api_key(
                "rqsty-test-key", catalog, model="model-not-approved"
            )


class OpenRouterPricingClassificationTests(SimpleTestCase):
    @patch("brain_app.providers.requests.get")
    def test_only_free_variant_is_guaranteed_free(self, mock_get):
        response = Mock()
        response.status_code = 200
        response.json.return_value = {"data": [
            {"id": "vendor/model-free:free", "name": "Free variant",
             "pricing": {"prompt": "0", "completion": "0"}},
            {"id": "vendor/model-zero", "name": "Zero token price",
             "pricing": {"prompt": "0", "completion": "0"}},
            {"id": "vendor/model-paid", "name": "Paid",
             "pricing": {"prompt": "0.000001", "completion": "0.000002"}},
            {"id": "vendor/conflicting-free:free", "name": "Unexpected priced free suffix",
             "pricing": {"prompt": "0.000001", "completion": "0.000002"}},
        ]}
        mock_get.return_value = response

        models = provider_engine.discover_openrouter_models("sk-or-test")
        by_id = {item["id"]: item for item in models}

        self.assertTrue(by_id["vendor/model-free:free"]["free"])
        self.assertEqual(by_id["vendor/model-free:free"]["price_class"], "free")
        self.assertFalse(by_id["vendor/model-zero"]["free"])
        self.assertEqual(
            by_id["vendor/model-zero"]["price_class"],
            "zero_price_credit_may_be_required",
        )
        self.assertEqual(by_id["vendor/model-paid"]["price_class"], "paid")
        self.assertFalse(by_id["vendor/conflicting-free:free"]["free"])
        self.assertEqual(by_id["vendor/conflicting-free:free"]["price_class"], "paid")

    @patch("brain_app.providers.simpan_konfig")
    @patch("brain_app.providers.aktifkan_custom_profile")
    @patch("brain_app.providers._persist_verified_custom_profile")
    @patch("brain_app.providers.discover_openrouter_models")
    @patch("brain_app.providers.detect_custom_provider")
    @patch("brain_app.providers._detect_openrouter_funding_tier")
    def test_openrouter_auto_connect_never_defaults_to_paid_model(
        self, mock_detect_tier, mock_detect, mock_discover, mock_persist, mock_activate, mock_save
    ):
        mock_detect_tier.return_value = ("free", "test Free key")
        mock_detect.return_value = (
            "openrouter", "OpenRouter", "https://openrouter.ai/api/v1"
        )
        mock_discover.return_value = [
            {"id": "vendor/model-paid", "price_class": "paid"},
            {"id": "vendor/model-free:free", "price_class": "free"},
        ]
        mock_persist.return_value = {"id": "profile123"}

        result = provider_engine.auto_configure_custom_provider(
            "sk-or-test", "openrouter"
        )

        self.assertEqual(result["model"], "vendor/model-free:free")
        mock_persist.assert_called_once()
        self.assertEqual(mock_persist.call_args.args[3], "vendor/model-free:free")


    @patch("brain_app.providers.simpan_konfig")
    @patch("brain_app.providers.aktifkan_custom_profile")
    @patch("brain_app.providers._persist_verified_custom_profile")
    @patch("brain_app.providers.discover_profile_model_catalog")
    @patch("brain_app.providers.detect_custom_provider")
    def test_gemini_auto_connect_prefers_documented_free_tier_model(
        self, mock_detect, mock_discover, mock_persist, mock_activate, mock_save
    ):
        mock_detect.return_value = (
            "google", "Google AI Studio / Gemini",
            "https://generativelanguage.googleapis.com/v1beta/openai",
        )
        mock_discover.return_value = [
            {"id": "gemini-4-carbon", "tier_class": "paid"},
            {"id": "gemini-3.8-flash", "tier_class": "free"},
            {"id": "gemini-3.1-pro-preview", "tier_class": "paid"},
        ]
        mock_persist.return_value = {"id": "gemini-profile"}

        with patch.object(provider_engine, "_probe_gemini_model_access", return_value=True):
            result = provider_engine.auto_configure_custom_provider("AIza-test", "google")

        self.assertEqual(result["model"], "gemini-3.8-flash")
        mock_persist.assert_called_once()

    @patch("brain_app.providers._persist_verified_custom_profile")
    @patch("brain_app.providers.discover_profile_model_catalog")
    @patch("brain_app.providers.detect_custom_provider")
    def test_gemini_auto_connect_does_not_guess_paid_only_model(
        self, mock_detect, mock_discover, mock_persist
    ):
        mock_detect.return_value = (
            "google", "Google AI Studio / Gemini",
            "https://generativelanguage.googleapis.com/v1beta/openai",
        )
        mock_discover.return_value = [
            {"id": "gemini-4-carbon", "tier_class": "paid"},
            {"id": "gemini-3.1-pro-preview", "tier_class": "paid"},
        ]

        with self.assertRaisesRegex(
            RuntimeError,
            "Tidak ada model yang terbukti cocok untuk Account tier FREE_UNCONFIRMED",
        ):
            provider_engine.auto_configure_custom_provider("AIza-test", "google")

        mock_persist.assert_not_called()


class YoutubeYtDlpSearchTests(SimpleTestCase):
    def test_yt_dlp_uses_explicit_supported_clients_and_keeps_search_results(self):
        import sys
        from brain_app import services as services_engine

        extractor = MagicMock()
        extractor.__enter__.return_value = extractor
        extractor.extract_info.return_value = {
            "entries": [
                {
                    "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                    "title": "Ayumi Hamasaki live",
                    "availability": "needs_auth",
                    "thumbnail": "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
                },
                {"id": "dQw4w9WgXcQ", "title": "Duplicate"},
                {"id": "not-a-video-id", "title": "Invalid"},
            ]
        }
        yt_dlp_module = MagicMock()
        yt_dlp_module.YoutubeDL.return_value = extractor

        with patch.dict(sys.modules, {"yt_dlp": yt_dlp_module}):
            results = services_engine._youtube_search_candidates("Ayumi Hamasaki", 20)

        self.assertEqual(len(results), 1)
        self.assertEqual(
            results[0]["href"],
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        )
        self.assertEqual(results[0]["title"], "Ayumi Hamasaki live")
        self.assertTrue(results[0]["_sifo_trusted_youtube_search"])

        options = yt_dlp_module.YoutubeDL.call_args.args[0]
        self.assertEqual(
            options["extractor_args"]["youtube"]["player_client"],
            ["tv", "web_safari", "ios", "android"],
        )
        self.assertEqual(
            extractor.extract_info.call_args.args[0],
            "ytsearch20:Ayumi Hamasaki",
        )

    def test_yt_dlp_retries_android_and_date_sorted_search_after_empty_primary(self):
        import sys
        from brain_app import services as services_engine

        extractor = MagicMock()
        extractor.__enter__.return_value = extractor
        extractor.extract_info.side_effect = [
            {"entries": []},
            {"entries": [{"id": "dQw4w9WgXcQ", "title": "Fallback result"}]},
        ]
        yt_dlp_module = MagicMock()
        yt_dlp_module.YoutubeDL.return_value = extractor

        with patch.dict(sys.modules, {"yt_dlp": yt_dlp_module}):
            results = services_engine._youtube_search_candidates("live concert", 8)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "Fallback result")
        self.assertEqual(extractor.extract_info.call_count, 2)
        self.assertEqual(
            yt_dlp_module.YoutubeDL.call_args_list[0].args[0]["extractor_args"]["youtube"]["player_client"],
            ["tv", "web_safari", "ios", "android"],
        )
        self.assertEqual(
            yt_dlp_module.YoutubeDL.call_args_list[1].args[0]["extractor_args"]["youtube"]["player_client"],
            ["tv"],
        )

    def test_yt_dlp_results_are_rendered_as_youtube_cards_before_other_platforms(self):
        from brain_app import services as services_engine

        youtube_result = {
            "title": "Localized music upload",
            "href": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "description": "Official performance",
            "_sifo_trusted_youtube_search": True,
        }
        with patch.object(
            services_engine, "_youtube_search_candidates",
            return_value=[youtube_result],
        ), patch.object(
            services_engine, "_invidious_search_candidates", return_value=[]
        ), patch.object(
            services_engine, "_piped_search_candidates", return_value=[]
        ), patch.object(
            services_engine, "_odysee_search_candidates", return_value=[]
        ), patch.object(
            services_engine, "_bilibili_search_candidates", return_value=[]
        ), patch.object(
            services_engine, "_peertube_search_candidates", return_value=[]
        ), patch.object(services_engine, "DDGS") as mock_ddgs:
            search_client = Mock()
            search_client.videos.return_value = []
            search_client.text.return_value = []
            mock_ddgs.return_value = search_client

            result = services_engine._tool_platform_media_search(
                "Ayumi Hamasaki", 50, "video"
            )

        self.assertIn(
            "![video: YouTube | Localized music upload",
            result,
        )
        self.assertIn(
            "https://www.youtube.com/embed/dQw4w9WgXcQ",
            result,
        )
