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
WHISPER_DIR = os.path.abspath(os.environ.get("SIFO_WHISPER_MODEL_DIR", os.path.join(MODELS_DIR, "faster-whisper-small")))
WHISPER_DEVICE = os.environ.get("SIFO_WHISPER_DEVICE", "cpu").strip().lower()
if WHISPER_DEVICE not in {"cpu", "cuda", "auto"}:
    WHISPER_DEVICE = "cpu"
WHISPER_COMPUTE_TYPE = os.environ.get("SIFO_WHISPER_COMPUTE_TYPE", "int8").strip().lower()
if WHISPER_COMPUTE_TYPE not in {"int8", "float16", "float32", "int8_float16", "int8_float32"}:
    WHISPER_COMPUTE_TYPE = "int8"
try:
    WHISPER_BEAM_SIZE = max(1, min(int(os.environ.get("SIFO_WHISPER_BEAM_SIZE", "5")), 10))
except ValueError:
    WHISPER_BEAM_SIZE = 5


VOICE_CONFIG = os.path.join(MODELS_DIR, "voice_profiles.json")
_voice_config_lock = threading.RLock()
_BUILTIN_VOICES = {
    "id": {"id": "id", "label": "Bahasa Indonesia · Piper", "language": "id", "path": "id_ID-news_tts-medium.onnx", "builtin": True},
    "en": {"id": "en", "label": "English · Piper", "language": "en", "path": "en_US-lessac-medium.onnx", "builtin": True},
}


def bahasa_voice_valid(language):
    import re
    return isinstance(language, str) and re.fullmatch(r"[a-z]{2,3}(?:-[A-Z]{2})?", language) is not None


def _voice_path(relative_path):
    if not isinstance(relative_path, str) or not relative_path.strip():
        raise ValueError("Path model suara wajib diisi.")
    root = Path(MODELS_DIR).resolve()
    candidate = (root / relative_path).resolve()
    if candidate == root or root not in candidate.parents or candidate.suffix.lower() != ".onnx":
        raise ValueError("Model harus berupa file .onnx di dalam folder models/.")
    if not candidate.is_file() or not Path(str(candidate) + ".json").is_file():
        raise ValueError("File model .onnx dan konfigurasi .onnx.json harus tersedia.")
    return candidate


def daftar_voice():
    profiles = {key: dict(value) for key, value in _BUILTIN_VOICES.items()}
    try:
        raw = json.loads(Path(VOICE_CONFIG).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raw = {}
    except (OSError, json.JSONDecodeError):
        raw = {}
    if isinstance(raw, dict):
        for key, value in raw.items():
            if not isinstance(key, str) or not key.startswith("custom-") or not isinstance(value, dict):
                continue
            raw_path = str(value.get("path") or "")[:240]
            try:
                path = _voice_path(raw_path)
                safe_path = str(path.relative_to(Path(MODELS_DIR).resolve()))
                available = True
            except (ValueError, OSError):
                safe_path = raw_path
                available = False
            profiles[key] = {
                "id": key, "label": str(value.get("label") or key)[:60],
                "language": value.get("language") if bahasa_voice_valid(value.get("language")) else "id",
                "path": safe_path, "builtin": False, "available": available,
            }
    for value in profiles.values():
        if "available" not in value:
            try:
                _voice_path(value["path"])
                value["available"] = True
            except ValueError:
                value["available"] = False
    return list(profiles.values())


def simpan_voice_profile(label, language, relative_path):
    label = str(label or "").strip()
    language = str(language or "").strip()
    if not label or len(label) > 60 or any(ord(ch) < 32 for ch in label):
        raise ValueError("Nama voice wajib diisi (maksimal 60 karakter).")
    if not bahasa_voice_valid(language):
        raise ValueError("Kode bahasa tidak valid. Gunakan kode seperti id, en, ja atau en-US.")
    path = _voice_path(relative_path)
    import re
    slug = re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")[:36]
    if not slug:
        raise ValueError("Nama voice tidak menghasilkan ID yang valid.")
    voice_id = "custom-" + slug
    with _voice_config_lock:
        try:
            raw = json.loads(Path(VOICE_CONFIG).read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raw = {}
        except FileNotFoundError:
            raw = {}
        except (OSError, json.JSONDecodeError):
            raise RuntimeError("voice_profiles.json rusak; cadangkan dan perbaiki sebelum mengubah voice.")
        raw[voice_id] = {"label": label, "language": language, "path": str(path.relative_to(Path(MODELS_DIR).resolve()))}
        os.makedirs(MODELS_DIR, exist_ok=True)
        tmp = VOICE_CONFIG + ".tmp"
        Path(tmp).write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.chmod(tmp, 0o600)
        os.replace(tmp, VOICE_CONFIG)
    with _lock:
        _voice_cache.pop(voice_id, None)
    return next(item for item in daftar_voice() if item["id"] == voice_id)

def hapus_voice_profile(voice_id):
    if not isinstance(voice_id, str) or not voice_id.startswith("custom-"):
        raise ValueError("Voice bawaan tidak dapat dihapus.")
    with _voice_config_lock:
        try:
            raw = json.loads(Path(VOICE_CONFIG).read_text(encoding="utf-8"))
        except FileNotFoundError:
            return False
        if not isinstance(raw, dict) or voice_id not in raw:
            return False
        raw.pop(voice_id)
        tmp = VOICE_CONFIG + ".tmp"
        Path(tmp).write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.chmod(tmp, 0o600)
        os.replace(tmp, VOICE_CONFIG)
    with _lock:
        _voice_cache.pop(voice_id, None)
    return True

def _voice_profile(voice_id=None, language="id"):
    profiles = daftar_voice()
    item = next((v for v in profiles if v["id"] == voice_id), None) if voice_id else None
    if item is None and not voice_id:
        item = next((v for v in profiles if v["id"] == language), None)
        if item is None:
            item = next((v for v in profiles if v["language"] == language and v["available"]), None)
    if item is None:
        raise ValueError("Voice tidak dikenal. Muat ulang daftar voice.")
    if not item["available"]:
        raise RuntimeError("File model voice belum tersedia di folder models/.")
    return item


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
    profiles = daftar_voice()
    return {
        "voices": profiles,
        "tts": {item["id"]: item["available"] for item in profiles},
        "stt": os.path.isdir(WHISPER_DIR) and os.path.exists(os.path.join(WHISPER_DIR, "model.bin")),
        "stt_model": os.path.basename(WHISPER_DIR),
        "stt_device": WHISPER_DEVICE,
        "stt_compute_type": WHISPER_COMPUTE_TYPE,
        "stt_beam_size": WHISPER_BEAM_SIZE,
        "mode": "offline",
    }


def _muat_voice(voice_id=None, bahasa="id"):
    profile = _voice_profile(voice_id, bahasa)
    path = str(_voice_path(profile["path"]))
    cache_key = profile["id"]
    with _lock:
        if cache_key not in _voice_cache:
            try:
                from piper_tts import PiperVoice
            except ImportError:
                from piper import PiperVoice
            _voice_cache[cache_key] = PiperVoice.load(path)
    return _voice_cache[cache_key]


def karaoke_wav(teks, bahasa="id", voice_id=None):
    """Sintesis per segmen + gabung jadi 1 WAV + timeline karaoke."""
    segmen = _pecah_segment(teks)
    voice = _muat_voice(voice_id, bahasa)
    semua_frame, params, timeline, offset = b"", None, [], 0.0
    char_cursor = 0
    for seg in segmen:
        char_start = teks.find(seg, char_cursor)
        if char_start < 0:
            char_start = char_cursor
        char_end = char_start + len(seg)
        char_cursor = char_end
        buf = io.BytesIO()
        with wave.Wave_write(buf) as w:
            voice.synthesize_wav(seg, w)
        buf.seek(0)
        with wave.open(buf) as r:
            if params is None:
                params = (r.getnchannels(), r.getsampwidth(), r.getframerate())
            data = r.readframes(r.getnframes())
            durasi = r.getnframes() / float(r.getframerate())
        timeline.append({"teks": seg, "mulai": round(offset, 2), "selesai": round(offset + durasi, 2), "indeks_mulai": char_start, "indeks_selesai": char_end})
        offset += durasi
        semua_frame += data
    out = io.BytesIO()
    with wave.Wave_write(out) as w:
        w.setnchannels(params[0])
        w.setsampwidth(params[1])
        w.setframerate(params[2])
        w.writeframes(semua_frame)
    return out.getvalue(), timeline


def tts_ke_wav(teks, bahasa="id", voice_id=None):
    teks = (teks or "").strip()[:1000]
    if not teks:
        raise ValueError("Teks kosong.")
    voice = _muat_voice(voice_id, bahasa)
    buf = io.BytesIO()
    with wave.Wave_write(buf) as w:
        voice.synthesize_wav(teks, w)
    return buf.getvalue()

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
            _whisper = WhisperModel(
                WHISPER_DIR, device=WHISPER_DEVICE, compute_type=WHISPER_COMPUTE_TYPE
            )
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

    segmen, info = model.transcribe(
        audio, language=bahasa if bahasa in ("id", "en") else None,
        beam_size=WHISPER_BEAM_SIZE,
    )
    teks = " ".join(s.text for s in segmen).strip()
    return {"teks": teks, "bahasa_terdeteksi": info.language, "durasi": round(info.duration, 2)}
