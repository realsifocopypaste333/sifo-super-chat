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

from .services import get_db, VAULTS_DIR, safe_filename, commit_sqlite_dan_mindmap_ke_git
from .orchestrator import ensure_repo, commit_repo, atomic_write_bytes, run_git
from pathlib import Path

BERKAS_DIR = os.path.join(VAULTS_DIR, "berkas")
MODELS_DIR = os.path.join(os.path.dirname(VAULTS_DIR), "models")
try:
    MAX_UPLOAD = max(1, min(int(os.environ.get("MAX_UPLOAD_MB", "200")), 10240)) * 1024 * 1024
except ValueError:
    MAX_UPLOAD = 200 * 1024 * 1024

TTS_VOICES = {
    "id": os.path.join(MODELS_DIR, "id_ID-news_tts-medium.onnx"),
    "en": os.path.join(MODELS_DIR, "en_US-lessac-medium.onnx"),
}
WHISPER_DIR = os.path.join(MODELS_DIR, "faster-whisper-small")

_lock = threading.Lock()
_voice_cache = {}
_whisper = None


def _git(repo_path, *args):
    return run_git(repo_path, *args, check=False)


def pastikan_repo_berkas():
    return ensure_repo(BERKAS_DIR)


def _nama_aman(nama):
    nama = str(nama or "berkas").replace("\\", "/").split("/")[-1].strip()
    nama = "".join(ch for ch in nama if ch.isprintable() and ch not in "\x00")
    if nama in {"", ".", ".."} or nama.startswith(".") or nama.lower().startswith(".git"):
        raise ValueError("Nama berkas tidak valid atau menggunakan nama internal Git.")
    return nama[:180]


def simpan_file(nama, konten: bytes):
    nama = _nama_aman(nama)
    if not isinstance(konten, (bytes, bytearray)):
        raise ValueError("Konten berkas harus berupa bytes.")
    if len(konten) > MAX_UPLOAD:
        raise ValueError(f"Berkas melebihi batas {MAX_UPLOAD // (1024 * 1024)} MB.")
    repo = pastikan_repo_berkas()
    path = os.path.join(BERKAS_DIR, nama)
    previous = open(path, "rb").read() if os.path.isfile(path) else None
    atomic_write_bytes(path, bytes(konten))
    try:
        commit_repo(repo, f"Upload: {nama}")
    except Exception:
        if previous is None:
            try: os.remove(path)
            except OSError: pass
        else:
            atomic_write_bytes(path, previous)
        raise
    db = get_db()
    try:
        db.execute("""INSERT INTO berkas(nama,path,ukuran,tipe) VALUES(?,?,?,?)
            ON CONFLICT(path) DO UPDATE SET nama=excluded.nama,ukuran=excluded.ukuran,
            tipe=excluded.tipe,uploaded_at=CURRENT_TIMESTAMP""",
            (nama, nama, len(konten), os.path.splitext(nama)[1].lower() or "bin"))
        db.commit()
    finally:
        db.close()
    commit_sqlite_dan_mindmap_ke_git(f"Snapshot setelah upload: {nama}")
    return {"nama": nama, "ukuran": len(konten)}


def konteks_file_untuk_chat(nama, max_chars=16000):
    """Extract bounded text from supported uploads for the chat context."""
    filename = _nama_aman(nama)
    path = os.path.join(BERKAS_DIR, filename)
    if not os.path.isfile(path):
        return f"Berkas {filename} tersimpan, tetapi tidak ditemukan untuk dibaca."
    extension = os.path.splitext(filename)[1].lower()
    try:
        with open(path, "rb") as stream:
            content = stream.read(min(MAX_UPLOAD, 20 * 1024 * 1024) + 1)
        if len(content) > 20 * 1024 * 1024:
            return f"Berkas {filename} tersimpan, tetapi terlalu besar untuk diekstrak ke konteks chat."
        if extension in {".txt", ".md", ".csv", ".tsv", ".json", ".yaml", ".yml", ".xml", ".html", ".htm", ".py", ".js", ".css", ".log", ".ini", ".toml", ".sql"}:
            text = content.decode("utf-8-sig")
        elif extension == ".pdf":
            try:
                from pypdf import PdfReader
            except ImportError:
                return f"Berkas PDF {filename} tersimpan, tetapi pypdf belum terpasang untuk ekstraksi teks."
            reader = PdfReader(io.BytesIO(content))
            text = "\n\n".join((page.extract_text() or "") for page in reader.pages[:30])
        else:
            return f"Berkas {filename} tersimpan ({len(content)} byte), tetapi tipe ini belum didukung untuk ekstraksi teks."
        text = text.strip()
        if not text:
            return f"Berkas {filename} tersimpan, tetapi tidak memiliki teks yang dapat diekstrak."
        return f"KONTEN BERKAS: {filename}\n{text[:max_chars]}"
    except UnicodeDecodeError:
        return f"Berkas {filename} tersimpan, tetapi encoding teks tidak didukung (gunakan UTF-8)."
    except Exception as exc:
        return f"Berkas {filename} tersimpan, tetapi ekstraksi gagal: {exc}"


def daftar_file():
    db = get_db()
    try:
        rows = db.execute(
            "SELECT id,nama,ukuran,tipe,uploaded_at FROM berkas ORDER BY id DESC"
        ).fetchall()
    finally:
        db.close()
    return [{"id": r[0], "nama": r[1], "ukuran": r[2], "tipe": r[3], "uploaded_at": r[4]} for r in rows]


def baca_file(id_berkas):
    db = get_db()
    try:
        row = db.execute("SELECT nama,path FROM berkas WHERE id=?", (id_berkas,)).fetchone()
    finally:
        db.close()
    if not row:
        return None
    # New DB records store relative names; old absolute paths are normalized.
    filename = _nama_aman(row[1] or row[0])
    path = os.path.join(BERKAS_DIR, filename)
    if not os.path.isfile(path):
        return None
    with open(path, "rb") as stream:
        return row[0], stream.read()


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
    try:
        row = db.execute("SELECT nama,path FROM berkas WHERE id=?", (id_berkas,)).fetchone()
    finally:
        db.close()
    if not row:
        return False
    filename = _nama_aman(row[1] or row[0])
    path = os.path.join(BERKAS_DIR, filename)
    previous = open(path, "rb").read() if os.path.isfile(path) else None
    if previous is not None:
        os.remove(path)
        try:
            commit_repo(pastikan_repo_berkas(), f"Hapus: {row[0]}")
        except Exception:
            atomic_write_bytes(path, previous)
            raise
    db = get_db()
    try:
        db.execute("DELETE FROM berkas WHERE id=?", (id_berkas,))
        db.commit()
    finally:
        db.close()
    commit_sqlite_dan_mindmap_ke_git(f"Snapshot setelah hapus berkas: {row[0]}")
    return True


def sinkronkan_berkas_dari_git():
    """Rebuild upload metadata from the files stored in the Git vault."""
    pastikan_repo_berkas()
    commit_repo(BERKAS_DIR, "SIFO upload vault synchronization")
    db = get_db()
    seen = set()
    try:
        db.execute("BEGIN IMMEDIATE")
        for path in Path(BERKAS_DIR).iterdir():
            if not path.is_file() or path.is_symlink() or path.name.startswith("."):
                continue
            nama = _nama_aman(path.name)
            seen.add(nama)
            db.execute("""INSERT INTO berkas(nama,path,ukuran,tipe) VALUES(?,?,?,?)
                ON CONFLICT(path) DO UPDATE SET nama=excluded.nama,ukuran=excluded.ukuran,
                tipe=excluded.tipe""",
                (nama, nama, path.stat().st_size, os.path.splitext(nama)[1].lower() or "bin"))
        if seen:
            marks = ",".join("?" for _ in seen)
            db.execute(f"DELETE FROM berkas WHERE path NOT IN ({marks})", tuple(sorted(seen)))
        else:
            db.execute("DELETE FROM berkas")
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    return len(seen)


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
