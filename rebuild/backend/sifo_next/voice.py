"""Offline Piper TTS and Faster-Whisper STT using explicitly configured local models only."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import threading
import uuid
from pathlib import Path
from typing import Any

_WHISPER_LOCK = threading.RLock()
_WHISPER_CACHE: dict[tuple[str, str, str], Any] = {}


class VoiceError(RuntimeError):
    pass


class VoiceService:
    def __init__(self, data_dir: str | Path):
        self.root = Path(data_dir).expanduser().resolve() / "voice"
        self.root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _owner(value: str) -> str:
        safe = "".join(ch if ch.isalnum() or ch in "_.-" else "_" for ch in str(value))
        if safe in {"", ".", ".."}:
            raise ValueError("Identitas pengguna tidak valid.")
        return safe

    def _owner_dir(self, owner: str) -> Path:
        path = self.root / self._owner(owner)
        if path.is_symlink():
            raise VoiceError("Direktori suara tidak boleh berupa symlink.")
        path.mkdir(parents=True, exist_ok=True)
        return path.resolve()

    def status(self) -> dict:
        configured_piper = os.getenv("SIFO_PIPER_EXECUTABLE", "").strip()
        piper = shutil.which(configured_piper) if configured_piper else shutil.which("piper")
        if not piper and configured_piper and Path(configured_piper).is_file():
            piper = str(Path(configured_piper).resolve())
        whisper_device = os.getenv("SIFO_WHISPER_DEVICE", "cpu")
        piper_model = Path(os.getenv("SIFO_PIPER_MODEL", "")).expanduser()
        whisper_model = Path(os.getenv("SIFO_WHISPER_MODEL", "")).expanduser()
        faster_whisper = False
        try:
            import faster_whisper  # noqa: F401
            faster_whisper = True
        except ImportError:
            pass
        return {
            "tts": {"available": bool(piper and piper_model.is_file()),
                    "executable": piper, "model_configured": bool(os.getenv("SIFO_PIPER_MODEL")),
                    "model_exists": piper_model.is_file()},
            "stt": {"available": bool(os.getenv("SIFO_WHISPER_MODEL") and faster_whisper and whisper_model.is_dir()),
                    "engine": "faster-whisper" if faster_whisper else None,
                    "model_configured": bool(os.getenv("SIFO_WHISPER_MODEL")),
                    "model_exists": bool(os.getenv("SIFO_WHISPER_MODEL") and whisper_model.is_dir()), "device": whisper_device},
            "offline_only": True,
            "note": "Inferensi hanya memakai executable dan model lokal yang sudah tersedia. Model tidak diunduh otomatis.",
        }

    def synthesize(self, owner: str, text: str) -> dict:
        if not isinstance(text, str) or not text.strip() or len(text) > 12000:
            raise ValueError("Teks TTS wajib diisi dan maksimal 12.000 karakter.")
        configured_piper = os.getenv("SIFO_PIPER_EXECUTABLE", "").strip()
        executable = shutil.which(configured_piper) if configured_piper else shutil.which("piper")
        if not executable and configured_piper and Path(configured_piper).is_file():
            executable = str(Path(configured_piper).resolve())
        model = Path(os.getenv("SIFO_PIPER_MODEL", "")).expanduser()
        if not executable:
            raise VoiceError("Piper executable tidak ditemukan.")
        if not model.is_file():
            raise VoiceError("SIFO_PIPER_MODEL harus menunjuk file model Piper lokal (.onnx).")
        root = self._owner_dir(owner)
        audio_id = uuid.uuid4().hex
        output = root / (audio_id + ".wav")
        try:
            result = subprocess.run(
                [executable, "--model", str(model), "--output_file", str(output)],
                input=text.strip(), text=True, capture_output=True,
                timeout=180, check=False,
            )
        except subprocess.TimeoutExpired:
            raise VoiceError("Piper melewati batas waktu 180 detik.") from None
        except OSError as exc:
            raise VoiceError(f"Piper tidak dapat dijalankan ({type(exc).__name__}).") from None
        if result.returncode != 0 or not output.is_file():
            try:
                output.unlink()
            except FileNotFoundError:
                pass
            raise VoiceError("Piper gagal menghasilkan audio. Periksa model dan log executable.")
        if output.stat().st_size < 44 or output.stat().st_size > 50_000_000:
            output.unlink(missing_ok=True)
            raise VoiceError("Ukuran audio hasil Piper tidak valid.")
        with output.open("rb") as stream:
            if stream.read(4) != b"RIFF":
                output.unlink(missing_ok=True)
                raise VoiceError("Output Piper bukan WAV yang valid.")
        return {"audio_id": audio_id, "filename": output.name, "size": output.stat().st_size}

    def audio_path(self, owner: str, audio_id: str) -> Path:
        if not isinstance(audio_id, str) or len(audio_id) != 32 or any(c not in "0123456789abcdef" for c in audio_id):
            raise ValueError("ID audio tidak valid.")
        root = self._owner_dir(owner)
        path = root / (audio_id + ".wav")
        if path.is_symlink() or not path.is_file():
            raise LookupError("Audio tidak ditemukan.")
        return path

    def transcribe(self, owner: str, upload) -> dict:
        model_path = Path(os.getenv("SIFO_WHISPER_MODEL", "")).expanduser()
        if not os.getenv("SIFO_WHISPER_MODEL") or not model_path.is_dir():
            raise VoiceError("SIFO_WHISPER_MODEL harus menunjuk direktori model Faster-Whisper lokal.")
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            raise VoiceError("Paket faster-whisper belum terpasang.") from None
        device = os.getenv("SIFO_WHISPER_DEVICE", "cpu")
        compute_type = os.getenv("SIFO_WHISPER_COMPUTE_TYPE", "int8" if device == "cpu" else "float16")
        key = (str(model_path.resolve()), device, compute_type)
        with _WHISPER_LOCK:
            model = _WHISPER_CACHE.get(key)
            if model is None:
                try:
                    model = WhisperModel(key[0], device=device, compute_type=compute_type,
                                         local_files_only=True)
                except TypeError:
                    # Older Faster-Whisper releases have no local_files_only flag;
                    # a local filesystem path is still passed, never a model hub ID.
                    model = WhisperModel(key[0], device=device, compute_type=compute_type)
                except Exception as exc:
                    raise VoiceError(f"Whisper model gagal dimuat ({type(exc).__name__}).") from None
                _WHISPER_CACHE[key] = model
        root = self._owner_dir(owner)
        suffix = Path(getattr(upload, "name", "audio.wav")).suffix.lower()
        if suffix not in {".wav", ".mp3", ".m4a", ".ogg", ".flac", ".webm"}:
            suffix = ".audio"
        fd, temp_name = tempfile.mkstemp(prefix="stt-", suffix=suffix, dir=root)
        os.close(fd)
        temp = Path(temp_name)
        try:
            with temp.open("wb") as stream:
                for chunk in upload.chunks():
                    stream.write(chunk)
            try:
                segments, info = model.transcribe(str(temp), vad_filter=True)
                text = " ".join(segment.text.strip() for segment in segments if segment.text.strip())
            except Exception as exc:
                raise VoiceError(f"Whisper gagal memproses audio ({type(exc).__name__}).") from None
            return {"text": text, "language": getattr(info, "language", None),
                    "duration": getattr(info, "duration", None)}
        finally:
            temp.unlink(missing_ok=True)
