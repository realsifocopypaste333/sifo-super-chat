# -*- coding: utf-8 -*-
# SIFO Super Chat (proyek: ai_otak_lokal) - brain_app/media.py
# Lisensi kode teks & komentar / License for text & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen pihak ketiga mempertahankan lisensinya sendiri / Third-party components keep
# their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
import io
import json
import os
import subprocess
import threading
import wave

from .services import get_db, VAULTS_DIR, safe_filename

BERKAS_DIR = os.path.join(VAULTS_DIR, "berkas")
MODELS_DIR = os.path.join(os.path.dirname(VAULTS_DIR), "models")
MAX_UPLOAD = int(os.environ.get("MAX_UPLOAD_MB", "200")) * 1024 * 1024

TTS_VOICES = {
    "id": os.path.join(MODELS_DIR, "id_ID-news_tts-medium.onnx"),
    "en": os.path.join(MODELS_DIR, "en_US-lessac-medium.onnx"),
}
WHISPER_DIR = os.path.join(MODELS_DIR, "faster-whisper-small")

_lock = threading.Lock()
_voice_cache = {}
_whisper = None


def _git(repo_path, *args):
    return subprocess.run(["git", "-C", repo_path, *args], capture_output=True, text=True)


def pastikan_repo_berkas():
    if not os.path.isdir(os.path.join(BERKAS_DIR, ".git")):
        os.makedirs(BERKAS_DIR, exist_ok=True)
        _git(BERKAS_DIR, "init")


# ==========================================
# MANAJEMEN BERKAS (UPLOAD/DOWNLOAD + GIT)
# ==========================================
def simpan_file(nama, konten: bytes):
    nama = os.path.basename(nama or "berkas")
    if not nama:
        raise ValueError("Nama berkas tidak valid.")
    if len(konten) > MAX_UPLOAD:
        raise ValueError(f"Berkas melebihi batas {MAX_UPLOAD // (1024 * 1024)} MB.")

    pastikan_repo_berkas()
    path = os.path.join(BERKAS_DIR, nama)
    with open(path, "wb") as f:
        f.write(konten)

    db = get_db()
    db.execute("""
        INSERT INTO berkas (nama, path, ukuran, tipe)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(path) DO UPDATE SET ukuran=excluded.ukuran, uploaded_at=CURRENT_TIMESTAMP
    """, (nama, path, len(konten), os.path.splitext(nama)[1].lower() or "bin"))
    db.commit()
    db.close()

    _git(BERKAS_DIR, "add", "-A")
    if _git(BERKAS_DIR, "status", "--porcelain").stdout.strip():
        _git(BERKAS_DIR, "commit", "-m", f"Upload: {nama}")
    return {"nama": nama, "ukuran": len(konten)}


def daftar_file():
    db = get_db()
    rows = db.execute(
        "SELECT id, nama, ukuran, tipe, uploaded_at FROM berkas ORDER BY id DESC"
    ).fetchall()
    db.close()
    return [{"id": r[0], "nama": r[1], "ukuran": r[2], "tipe": r[3], "uploaded_at": r[4]} for r in rows]


def baca_file(id_berkas):
    db = get_db()
    row = db.execute("SELECT nama, path FROM berkas WHERE id = ?", (id_berkas,)).fetchone()
    db.close()
    if not row or not os.path.exists(row[1]):
        return None
    with open(row[1], "rb") as f:
        return row[0], f.read()


def baca_file_sebagai_teks(id_berkas):
    hasil = baca_file(id_berkas)
    if not hasil:
        return None
    nama, konten = hasil
    try:
        return nama, konten.decode("utf-8")[:20000]
    except UnicodeDecodeError:
        return nama, f"(Berkas biner, {len(konten)} byte — pratinjau teks tidak tersedia)"


def hapus_file(id_berkas):
    db = get_db()
    row = db.execute("SELECT nama, path FROM berkas WHERE id = ?", (id_berkas,)).fetchone()
    if not row:
        db.close()
        return False
    db.execute("DELETE FROM berkas WHERE id = ?", (id_berkas,))
    db.commit()
    db.close()
    if os.path.exists(row[1]):
        os.remove(row[1])
        _git(BERKAS_DIR, "add", "-A")
        if _git(BERKAS_DIR, "status", "--porcelain").stdout.strip():
            _git(BERKAS_DIR, "commit", "-m", f"Hapus: {row[0]}")
    return True


# ==========================================
# TTS (PIPER, OFFLINE)
# ==========================================
def status_suara():
    return {
        "tts": {lang: os.path.exists(p) for lang, p in TTS_VOICES.items()},
        "stt": os.path.isdir(WHISPER_DIR) and os.path.exists(os.path.join(WHISPER_DIR, "model.bin")),
        "mode": "offline",
    }


def _muat_voice(bahasa):
    path = TTS_VOICES.get(bahasa, TTS_VOICES["id"])
    if not os.path.exists(path):
        raise RuntimeError(
            f"Model suara '{bahasa}' belum ada. Unduh voice Piper ke {MODELS_DIR} "
            "(lihat README bagian Voice)."
        )
    with _lock:
        if bahasa not in _voice_cache:
            try:
                from piper_tts import PiperVoice
            except ImportError:
                from piper import PiperVoice
            _voice_cache[bahasa] = PiperVoice.load(path)
    return _voice_cache[bahasa]


def _pecah_segment(teks, maks_kata=7):
    """Pecah teks jadi segmen karaoke: per kalimat, potong per maks_kata kata."""
    import re as _re
    bagian = _re.split(r"(?<=[.!?])\s+", (teks or "").strip())
    hasil = []
    for b in bagian:
        kata = b.split()
        if not kata:
            continue
        for i in range(0, len(kata), maks_kata):
            potongan = " ".join(kata[i:i + maks_kata])
            if potongan:
                hasil.append(potongan)
    return hasil or [teks.strip()]


def karaoke_wav(teks, bahasa="id"):
    """Sintesis per segmen + gabung jadi 1 WAV + timeline [{teks, mulai, selesai}]."""
    segmen = _pecah_segment(teks)
    voice = _muat_voice(bahasa)

    semua_frame, params, timeline, offset = b"", None, [], 0.0
    for seg in segmen:
        buf = io.BytesIO()
        with wave.Wave_write(buf) as w:
            voice.synthesize_wav(seg, w)
        buf.seek(0)
        with wave.open(buf) as r:
            if params is None:
                params = (r.getnchannels(), r.getsampwidth(), r.getframerate())
            data = r.readframes(r.getnframes())
            durasi = r.getnframes() / float(r.getframerate())
        timeline.append({
            "teks": seg,
            "mulai": round(offset, 2),
            "selesai": round(offset + durasi, 2),
        })
        offset += durasi
        semua_frame += data

    out = io.BytesIO()
    with wave.Wave_write(out) as w:
        w.setnchannels(params[0])
        w.setsampwidth(params[1])
        w.setframerate(params[2])
        w.writeframes(semua_frame)
    return out.getvalue(), timeline


def tts_ke_wav(teks, bahasa="id"):
    teks = (teks or "").strip()[:1000]
    if not teks:
        raise ValueError("Teks kosong.")
    voice = _muat_voice(bahasa)
    buf = io.BytesIO()
    with wave.Wave_write(buf) as w:
        voice.synthesize_wav(teks, w)
    return buf.getvalue()


# ==========================================
# STT (FASTER-WHISPER, OFFLINE)
# ==========================================
def _muat_whisper():
    global _whisper
    with _lock:
        if _whisper is None:
            if not os.path.exists(os.path.join(WHISPER_DIR, "model.bin")):
                raise RuntimeError(
                    f"Model Whisper belum ada di {WHISPER_DIR}. "
                    "Jalankan: python -c \"from huggingface_hub import snapshot_download; "
                    "snapshot_download('Systran/faster-whisper-small', local_dir='models/faster-whisper-small')\""
                )
            from faster_whisper import WhisperModel
            _whisper = WhisperModel(WHISPER_DIR, device="cpu", compute_type="int8")
    return _whisper


def stt_dari_audio(konten: bytes, bahasa="id"):
    if not konten:
        raise ValueError("Audio kosong.")
    model = _muat_whisper()

    from faster_whisper.audio import decode_audio
    audio = decode_audio(io.BytesIO(konten), sampling_rate=16000)

    import numpy as np
    jeda = np.zeros(int(16000 * 0.25), dtype=audio.dtype)
    audio = np.concatenate([jeda, audio, jeda])

    segmen, info = model.transcribe(audio, language=bahasa if bahasa in ("id", "en") else None)
    teks = " ".join(s.text for s in segmen).strip()
    return {"teks": teks, "bahasa_terdeteksi": info.language, "durasi": round(info.duration, 2)}
