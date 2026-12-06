import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from sifo_next.voice import VoiceService


class FakeUpload:
    name = "sample.wav"

    def chunks(self):
        yield b"RIFF" + b"audio-data"


class VoiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.service = VoiceService(self.root / "data")

    def test_piper_tts_creates_owner_scoped_wav(self):
        model = self.root / "voice.onnx"
        model.write_bytes(b"model")
        executable = self.root / "piper-test"
        executable.write_text("#!/bin/sh\\nexit 0\\n", encoding="utf-8")
        executable.chmod(0o755)
        def fake_run(args, **kwargs):
            output = Path(args[args.index("--output_file") + 1])
            output.write_bytes(b"RIFF" + b"\x00" * 80)
            return SimpleNamespace(returncode=0)
        with patch.dict(os.environ, {
            "SIFO_PIPER_EXECUTABLE": str(executable),
            "SIFO_PIPER_MODEL": str(model),
        }), patch("sifo_next.voice.subprocess.run", side_effect=fake_run):
            result = self.service.synthesize("alice", "Halo dunia")
        self.assertGreater(result["size"], 44)
        self.assertTrue(self.service.audio_path("alice", result["audio_id"]).is_file())
        with self.assertRaises(LookupError):
            self.service.audio_path("bob", result["audio_id"])

    def test_faster_whisper_transcribes_using_local_model_path(self):
        model_dir = self.root / "whisper-model"
        model_dir.mkdir()
        fake_module = types.ModuleType("faster_whisper")
        class FakeWhisperModel:
            def __init__(self, model, device, compute_type, local_files_only=True):
                self.model = model
            def transcribe(self, audio, vad_filter=True):
                segments = [SimpleNamespace(text=" Halo "), SimpleNamespace(text=" dunia ")]
                return iter(segments), SimpleNamespace(language="id", duration=1.5)
        fake_module.WhisperModel = FakeWhisperModel
        with patch.dict(sys.modules, {"faster_whisper": fake_module}), patch.dict(os.environ, {
            "SIFO_WHISPER_MODEL": str(model_dir),
            "SIFO_WHISPER_DEVICE": "cpu",
        }):
            result = self.service.transcribe("alice", FakeUpload())
        self.assertEqual(result["text"], "Halo dunia")
        self.assertEqual(result["language"], "id")
        self.assertEqual(list((self.root / "data" / "voice" / "alice").glob("stt-*")), [])

    def test_voice_status_requires_real_local_model_path(self):
        with patch.dict(os.environ, {"SIFO_PIPER_MODEL": "", "SIFO_WHISPER_MODEL": ""}):
            status = self.service.status()
        self.assertFalse(status["tts"]["available"])
        self.assertFalse(status["stt"]["available"])


if __name__ == "__main__":
    unittest.main()
