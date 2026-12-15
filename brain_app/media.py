# -*- coding: utf-8 -*-
# SIFO Super Chat (proyek: ai_otak_lokal) - brain_app/media.py
# Lisensi kode teks & komentar / License for text & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen pihak ketiga mempertahankan lisensinya sendiri / Third-party components keep
# their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import wave
import hashlib
import inspect
import requests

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
    """Accept BCP-47-like language tags used by installed Piper and eSpeak NG voices."""
    return isinstance(language, str) and re.fullmatch(
        r"[a-z]{2,3}(?:[-_][a-z0-9]{2,8})*",
        language,
        flags=re.IGNORECASE,
    ) is not None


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



# Official Piper voice catalog. Metadata is cached in memory; model binaries are
# downloaded only after an explicit administrator action from Voice Studio.
PIPER_VOICES_INDEX = "https://huggingface.co/rhasspy/piper-voices/resolve/main/voices.json"
_piper_catalog_cache = {"loaded_at": 0.0, "items": []}
_piper_catalog_lock = threading.RLock()
PIPER_MAX_MODEL_BYTES = 512 * 1024 * 1024


def katalog_voice_piper(query="", language="", limit=160):
    """Search the official multilingual Piper catalog without downloading models."""
    import time
    query = str(query or "").strip().casefold()[:100]
    language = str(language or "").strip()
    with _piper_catalog_lock:
        if time.time() - _piper_catalog_cache["loaded_at"] > 3600 or not _piper_catalog_cache["items"]:
            response = requests.get(PIPER_VOICES_INDEX, timeout=(8, 35))
            response.raise_for_status()
            raw = response.json()
            items = []
            for key, entry in raw.items():
                if not isinstance(entry, dict):
                    continue
                files = entry.get("files") or {}
                onnx_path = next((p for p in files if isinstance(p, str) and p.endswith(".onnx")), None)
                if not onnx_path or onnx_path + ".json" not in files or onnx_path.startswith("/") or any(part in {".", ".."} for part in onnx_path.split("/")):
                    continue
                lang = entry.get("language") or {}
                code = str(lang.get("code") or "")
                if not bahasa_voice_valid(code):
                    continue
                size = int((files.get(onnx_path) or {}).get("size_bytes") or 0)
                items.append({
                    "key": str(key), "label": f'{lang.get("name_english") or code} · {entry.get("name") or key} · {entry.get("quality") or "?"}',
                    "language": code, "language_name": str(lang.get("name_english") or code),
                    "native_name": str(lang.get("name_native") or code),
                    "quality": str(entry.get("quality") or "unknown"),
                    "speakers": int(entry.get("num_speakers") or 1),
                    "path": onnx_path, "json_path": onnx_path + ".json",
                    "size_bytes": size,
                    "md5": str((files.get(onnx_path) or {}).get("md5_digest") or ""),
                    "json_md5": str((files.get(onnx_path + ".json") or {}).get("md5_digest") or ""),
                })
            _piper_catalog_cache.update({"loaded_at": time.time(), "items": items})
        catalog = list(_piper_catalog_cache["items"])
    if language:
        catalog = [v for v in catalog if v["language"] == language]
    if query:
        catalog = [v for v in catalog if query in " ".join((v["key"], v["label"], v["language"], v["native_name"])).casefold()]
    installed = {v.get("catalog_key") for v in daftar_voice() if v.get("catalog_key")}
    for item in catalog:
        item["installed"] = item["key"] in installed
        item["size_mb"] = round(item["size_bytes"] / (1024 * 1024), 1)
        item.pop("md5", None)
        item.pop("json_md5", None)
    return {"voices": catalog[:max(1, min(int(limit), 300))],
            "languages": sorted({(v["language"], v["language_name"], v["native_name"]) for v in _piper_catalog_cache["items"]}),
            "total": len(catalog), "source": "rhasspy/piper-voices"}


def unduh_voice_piper(voice_key):
    """Download a catalogued ONNX voice and its JSON metadata atomically."""
    if not isinstance(voice_key, str) or not voice_key or len(voice_key) > 120:
        raise ValueError("ID voice katalog tidak valid.")
    # Resolve only from the official index; never accept arbitrary download URLs.
    with _piper_catalog_lock:
        if not _piper_catalog_cache["items"]:
            katalog_voice_piper()
        item = next((v for v in _piper_catalog_cache["items"] if v["key"] == voice_key), None)
    if item is None:
        raise ValueError("Voice tidak ditemukan dalam katalog resmi. Muat ulang katalog.")
    target_dir = Path(MODELS_DIR) / "piper" / item["language"]
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = Path(item["path"]).name
    target = target_dir / filename
    target_json = Path(str(target) + ".json")
    relative = str(target.relative_to(Path(MODELS_DIR)))
    if target.is_file() and target_json.is_file():
        return simpan_voice_profile(item["label"], item["language"], relative, catalog_key=item["key"])
    base = "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
    downloads = ((item["path"], target, item["md5"], PIPER_MAX_MODEL_BYTES),
                 (item["json_path"], target_json, item["json_md5"], 2 * 1024 * 1024))
    written = []
    preexisting = {path for _remote, path, _md5, _limit in downloads if path.exists()}
    try:
        for remote_path, destination, expected_md5, max_bytes in downloads:
            if destination.exists():
                continue
            response = requests.get(base + remote_path, stream=True, timeout=(10, 90))
            response.raise_for_status()
            length = int(response.headers.get("content-length") or 0)
            if length > max_bytes:
                raise RuntimeError("Ukuran file voice melebihi batas aman.")
            temp = destination.with_name(destination.name + ".part")
            digest = hashlib.md5()
            total = 0
            try:
                with open(temp, "wb") as stream:
                    for chunk in response.iter_content(1024 * 1024):
                        if not chunk:
                            continue
                        total += len(chunk)
                        if total > max_bytes:
                            raise RuntimeError("Unduhan voice melewati batas ukuran aman.")
                        digest.update(chunk)
                        stream.write(chunk)
                    stream.flush()
                    os.fsync(stream.fileno())
                if expected_md5 and digest.hexdigest().lower() != expected_md5.lower():
                    raise RuntimeError("Checksum file voice tidak cocok; unduhan dibatalkan.")
                os.replace(temp, destination)
                written.append(destination)
            finally:
                if temp.exists():
                    temp.unlink()
                response.close()
        return simpan_voice_profile(item["label"], item["language"], relative, catalog_key=item["key"])
    except Exception:
        # Keep pre-existing valid files; remove only files created by this attempt.
        for path in written:
            if path in preexisting:
                continue
            try:
                path.unlink()
            except OSError:
                pass
        raise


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
                "catalog_key": value.get("catalog_key"),
            }
    for value in profiles.values():
        if "available" not in value:
            try:
                _voice_path(value["path"])
                value["available"] = True
            except ValueError:
                value["available"] = False
    return list(profiles.values())


def simpan_voice_profile(label, language, relative_path, catalog_key=None):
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
        raw[voice_id] = {"label": label, "language": language, "path": str(path.relative_to(Path(MODELS_DIR).resolve())), **({"catalog_key": catalog_key} if catalog_key else {})}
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
    """Resolve one installed voice and never silently cross language/profile."""
    profiles = daftar_voice()
    if not bahasa_voice_valid(language):
        raise ValueError("Kode bahasa TTS tidak valid.")

    if voice_id:
        item = next((v for v in profiles if v["id"] == voice_id), None)
        if item is None:
            raise ValueError("Profil voice tidak dikenal. Muat ulang katalog suara.")
        if item["language"] != language:
            raise ValueError(
                f"Voice '{item['label']}' menggunakan bahasa {item['language']}, "
                f"bukan {language}. Pilih voice yang sesuai dengan bahasa TTS."
            )
    else:
        item = next(
            (v for v in profiles if v["id"] == language and v["language"] == language and v["available"]),
            None,
        )
        if item is None:
            item = next((v for v in profiles if v["language"] == language and v["available"]), None)
        if item is None:
            raise RuntimeError(
                f"Belum ada model Piper yang tersedia untuk bahasa '{language}'. "
                "Pasang model .onnx beserta file .onnx.json di folder models/."
            )

    if not item["available"]:
        raise RuntimeError(
            f"Model voice '{item['label']}' belum tersedia. "
            "Periksa file .onnx dan .onnx.json di folder models/."
        )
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
def _normalize_tts_language(language):
    parts = str(language or "").strip().replace("_", "-").split("-", 1)
    if len(parts) == 2:
        return parts[0].lower() + "-" + parts[1].upper()
    return parts[0].lower()


def daftar_voice_espeak_ng():
    """Enumerate all installed eSpeak NG voices; each entry is selectable by its exact voice-file ID."""
    executable = shutil.which("espeak-ng")
    if not executable:
        return []
    try:
        result = subprocess.run(
            [executable, "--voices=all"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=12,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    if result.returncode != 0:
        return []

    voices = []
    seen = set()
    for line in result.stdout.decode("utf-8", errors="replace").splitlines():
        parts = line.split()
        if len(parts) < 5 or not parts[0].isdigit():
            continue
        try:
            priority = int(parts[0])
        except ValueError:
            continue
        language = _normalize_tts_language(parts[1])
        if not bahasa_voice_valid(language):
            continue
        # eSpeak NG's File column is the exact identifier accepted by -v.
        model_id = parts[4].replace("\\", "/").strip("/")
        if not model_id or model_id in seen:
            continue
        seen.add(model_id)
        name = parts[3].replace("_", " ").strip()
        needs_mbrola = model_id.lower().startswith(("mb/", "mb\\"))
        mbrola_available = bool(shutil.which("mbrola")) if needs_mbrola else True
        voices.append({
            "id": model_id,
            "label": name or model_id,
            "language": language,
            "available": mbrola_available,
            "priority": priority,
            "description": (
                f"eSpeak NG voice · {language}"
                if mbrola_available
                else f"MBROLA voice · {language} · dependency mbrola belum terpasang"
            ),
            "model": model_id,
        })
    voices.sort(key=lambda item: (item["language"], item["priority"], item["label"].casefold()))
    return voices


def daftar_tts_engines(profiles=None, espeak_models=None):
    """Report each runtime engine plus every registered/installed selectable voice model."""
    if profiles is None:
        profiles = daftar_voice()
    if espeak_models is None:
        espeak_models = daftar_voice_espeak_ng()
    try:
        import importlib.util
        piper_module = any(
            importlib.util.find_spec(module_name) is not None
            for module_name in ("piper", "piper_tts")
        )
    except (ImportError, ModuleNotFoundError, ValueError):
        piper_module = False

    piper_models = [
        {
            "id": item["id"],
            "label": item["label"],
            "language": item["language"],
            "available": bool(item.get("available")),
            "model": item.get("path", ""),
            "description": f"Piper ONNX voice · {item['language']}",
        }
        for item in profiles
    ]
    piper_available = bool(piper_module and any(item["available"] for item in piper_models))
    return [
        {
            "id": "piper",
            "label": "Piper Neural",
            "available": piper_available,
            "description": "Neural TTS offline · semua profil suara ONNX",
            "hint": "Pasang dependensi Piper dan minimal satu profil suara ONNX.",
            "models": piper_models,
        },
        {
            "id": "espeak-ng",
            "label": "eSpeak NG",
            "available": any(bool(item.get("available")) for item in espeak_models),
            "description": "TTS offline ringan · semua voice sistem yang terpasang",
            "hint": "Pasang paket sistem espeak-ng untuk mengaktifkan engine ini.",
            "models": espeak_models,
        },
    ]


def status_suara():
    profiles = daftar_voice()
    return {
        "voices": profiles,
        "tts": {item["id"]: item["available"] for item in profiles},
        "tts_engines": daftar_tts_engines(profiles),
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
                try:
                    from piper import PiperVoice
                except ImportError:
                    from piper_tts import PiperVoice
            except ImportError as exc:
                raise RuntimeError(
                    "Piper TTS belum terpasang pada environment Python layanan SIFO. "
                    "Jalankan ulang installer agar requirements.txt dipasang."
                ) from exc
            _voice_cache[cache_key] = PiperVoice.load(path)
    return _voice_cache[cache_key]


KARAOKE_WORD_PAUSE_SECONDS = 0.0
KARAOKE_SENTENCE_PAUSE_SECONDS = 0.18
KARAOKE_COMMA_PAUSE_SECONDS = 0.08
KARAOKE_PARAGRAPH_PAUSE_SECONDS = 0.32


def _karaoke_pause_after(previous_text, gap_after=""):
    """Return a natural pause only for punctuation or a real paragraph boundary.

    The bounded synthesis chunk limit is an implementation detail and must
    not create an audible pause in the middle of a continuing sentence.
    """
    gap = str(gap_after or "")
    boundary = (str(previous_text or "") + gap).rstrip()
    if re.search(r"\r?\n\s*\r?\n", gap):
        return KARAOKE_PARAGRAPH_PAUSE_SECONDS
    if re.search(r"[.!?。！？…][\"'”’)\]}]*$", boundary):
        return KARAOKE_SENTENCE_PAUSE_SECONDS
    if re.search(r"[,;:，；：][\"'”’)\]}]*$", boundary):
        return KARAOKE_COMMA_PAUSE_SECONDS
    if re.search(r"\r?\n", gap):
        return KARAOKE_COMMA_PAUSE_SECONDS
    return KARAOKE_WORD_PAUSE_SECONDS


def _karaoke_token_ends_sentence(token):
    """Avoid treating common abbreviations and numbered-list labels as sentence ends."""
    value = re.sub(r"""["'”’\\)\\]\\}]+$""", "", str(token or "")).casefold()
    if not value:
        return False
    if re.fullmatch(r"\\d+[.)]", value):
        return False
    if value in {
        "dr.", "mr.", "mrs.", "ms.", "prof.", "sr.", "jr.", "st.",
        "vs.", "etc.", "e.g.", "i.e.",
    }:
        return False
    return value.endswith((".", "!", "?", "。", "！", "？", "…"))


def _pecah_segment_dengan_offset(teks, maks_kata=32):
    """Group karaoke into short speech phrases while preserving exact source offsets.

    Each phrase is synthesized in one engine call; the player interpolates word
    progress within the phrase. This reduces per-word process overhead on long text.
    """
    tokens = list(re.finditer(r"\S+", teks))
    if not tokens:
        return []
    try:
        max_words = max(1, int(maks_kata or 32))
    except (TypeError, ValueError):
        max_words = 32

    segments = []
    first_token_index = 0
    for index, token in enumerate(tokens):
        next_token = tokens[index + 1] if index + 1 < len(tokens) else None
        word_count = index - first_token_index + 1
        gap = teks[token.end():next_token.start()] if next_token else ""
        sentence_end = _karaoke_token_ends_sentence(token.group())
        paragraph_end = "\n\n" in gap or "\r\n\r\n" in gap
        if word_count >= max_words or sentence_end or paragraph_end or next_token is None:
            first_token = tokens[first_token_index]
            segments.append((
                teks[first_token.start():token.end()],
                first_token.start(),
                token.end(),
            ))
            first_token_index = index + 1
    return segments


def _sintesis_piper(voice, teks):
    """Create a valid Piper WAV even when input phonemizes to no audio chunks.

    Initialize the mono/16-bit WAV format from the loaded voice config before
    synthesis. Some Piper versions only set the format after the first chunk.
    """
    sample_rate = getattr(getattr(voice, "config", None), "sample_rate", None)
    if not sample_rate:
        raise RuntimeError("Konfigurasi sample rate model Piper tidak tersedia.")

    synthesize_wav = voice.synthesize_wav
    try:
        supports_set_wav_format = "set_wav_format" in inspect.signature(synthesize_wav).parameters
    except (TypeError, ValueError):
        supports_set_wav_format = False

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(int(sample_rate))
        wav_file.setcomptype("NONE", "not compressed")
        if supports_set_wav_format:
            synthesize_wav(teks, wav_file, set_wav_format=False)
        else:
            # Backward compatibility with Piper versions without this keyword.
            synthesize_wav(teks, wav_file)
    return buf.getvalue()


def _resolve_espeak_ng(language, model_id=None):
    """Resolve an installed eSpeak NG model by exact voice-file ID."""
    if not bahasa_voice_valid(language):
        raise ValueError("Kode bahasa TTS tidak valid.")
    models = daftar_voice_espeak_ng()
    if not models:
        raise RuntimeError(
            "Tidak ada voice eSpeak NG yang terdeteksi. Pasang paket sistem: sudo apt install espeak-ng"
        )

    normalized_language = _normalize_tts_language(language)
    if model_id:
        selected = next((item for item in models if item["id"] == model_id), None)
        if selected is None:
            raise ValueError("Model/voice eSpeak NG tidak ditemukan atau sudah tidak terpasang. Muat ulang daftar model.")
        if selected["language"].lower() != normalized_language.lower():
            raise ValueError(
                f"Model eSpeak NG '{selected['label']}' memakai bahasa {selected['language']}, "
                f"bukan {normalized_language}."
            )
        return shutil.which("espeak-ng"), selected["id"]

    candidates = [
        item for item in models
        if item["language"].lower() == normalized_language.lower()
    ]
    if not candidates:
        base_language = normalized_language.split("-", 1)[0]
        candidates = [item for item in models if item["language"].lower() == base_language]
    if not candidates:
        raise ValueError(f"Tidak ada model/voice eSpeak NG untuk bahasa '{normalized_language}'.")
    return shutil.which("espeak-ng"), candidates[0]["id"]


def _sintesis_espeak_ng(executable, voice_name, teks):
    """Synthesize one karaoke phrase to a complete PCM WAV without invoking a shell."""
    try:
        with tempfile.TemporaryDirectory(prefix="sifo-espeak-") as temp_dir:
            output_path = os.path.join(temp_dir, "phrase.wav")
            result = subprocess.run(
                [executable, "-v", voice_name, "--stdin", "-w", output_path],
                input=teks.encode("utf-8"),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                timeout=90,
                check=False,
            )
            if result.returncode != 0:
                detail = result.stderr.decode("utf-8", errors="replace").strip()[-500:]
                raise RuntimeError(
                    "eSpeak NG gagal menghasilkan WAV."
                    + (f" Detail: {detail}" if detail else "")
                )
            try:
                audio = Path(output_path).read_bytes()
            except OSError as exc:
                raise RuntimeError("eSpeak NG tidak membuat berkas WAV keluaran.") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Sintesis eSpeak NG melewati batas waktu 90 detik.") from exc
    except OSError as exc:
        raise RuntimeError(f"Gagal menjalankan eSpeak NG: {exc}") from exc

    if not audio.startswith(b"RIFF"):
        raise RuntimeError("eSpeak NG menghasilkan berkas WAV yang tidak valid.")
    return audio


def _fade_pcm_edges(raw_frames, params, fade_in=False, fade_out=False, fade_ms=8):
    """Apply short PCM edge fades to avoid clicks around sentence silence."""
    channels, sample_width, sample_rate, _compression = params
    if sample_width not in {1, 2, 3, 4} or not raw_frames:
        return raw_frames
    frame_width = channels * sample_width
    frame_count = len(raw_frames) // frame_width
    fade_frames = min(frame_count, max(1, int(sample_rate * fade_ms / 1000)))
    if not fade_frames or not (fade_in or fade_out):
        return raw_frames
    data = bytearray(raw_frames)
    for frame_index in range(frame_count):
        if fade_in and frame_index < fade_frames:
            factor = (frame_index + 1) / fade_frames
        elif fade_out and frame_index >= frame_count - fade_frames:
            factor = (frame_count - frame_index - 1) / fade_frames
        else:
            continue
        base = frame_index * frame_width
        for channel in range(channels):
            offset = base + channel * sample_width
            sample_bytes = data[offset:offset + sample_width]
            if sample_width == 1:
                sample = int.from_bytes(sample_bytes, "little", signed=False) - 128
                adjusted = max(-128, min(127, round(sample * factor))) + 128
                data[offset:offset + sample_width] = int(adjusted).to_bytes(1, "little")
            else:
                sample = int.from_bytes(sample_bytes, "little", signed=True)
                adjusted = round(sample * factor)
                data[offset:offset + sample_width] = int(adjusted).to_bytes(sample_width, "little", signed=True)
    return bytes(data)


def karaoke_wav(teks, bahasa="id", voice_id=None, engine="piper"):
    """Create offline karaoke audio plus source offsets using the selected TTS engine."""
    if not isinstance(teks, str) or not teks.strip():
        raise ValueError("Teks karaoke kosong.")
    teks = teks.strip()
    if not bahasa_voice_valid(bahasa):
        raise ValueError("Kode bahasa TTS tidak valid.")

    engine = str(engine or "piper").strip().lower()
    voice = None
    espeak_executable = None
    espeak_voice = None
    if engine == "piper":
        voice = _muat_voice(voice_id, bahasa)
    elif engine == "espeak-ng":
        espeak_executable, espeak_voice = _resolve_espeak_ng(bahasa, voice_id)
    else:
        raise ValueError("Engine TTS tidak dikenal. Pilih Piper Neural atau eSpeak NG.")

    frames = []
    params = None
    timeline = []
    offset = 0.0

    segments = _pecah_segment_dengan_offset(teks)
    silence_cache = {}
    audible_segment_count = 0
    last_audible_text = ""
    last_audible_end = 0
    for segment_index, (segment, char_start, char_end) in enumerate(segments):
        if engine == "piper":
            audio = _sintesis_piper(voice, segment)
        else:
            audio = _sintesis_espeak_ng(espeak_executable, espeak_voice, segment)

        try:
            with wave.open(io.BytesIO(audio), "rb") as wav_file:
                current_params = (
                    wav_file.getnchannels(),
                    wav_file.getsampwidth(),
                    wav_file.getframerate(),
                    wav_file.getcomptype(),
                )
                if params is None:
                    params = current_params
                elif current_params != params:
                    raise RuntimeError("Format audio antarsegmen TTS tidak konsisten.")
                if current_params[3] != "NONE":
                    raise RuntimeError("Format audio TTS harus PCM tanpa kompresi.")
                frame_count = wav_file.getnframes()
                raw_frames = wav_file.readframes(frame_count)
                duration = frame_count / float(wav_file.getframerate())
        except (wave.Error, EOFError) as exc:
            raise RuntimeError(f"Engine {engine} menghasilkan WAV yang tidak valid: {exc}") from exc

        # A valid zero-frame WAV is possible when Piper receives punctuation-only
        # text or a fragment with no phonemes. Skip that fragment and keep going.
        if not raw_frames or duration <= 0:
            continue

        pause_before = 0.0
        if audible_segment_count:
            gap_after_previous = teks[last_audible_end:char_start]
            pause_before = _karaoke_pause_after(last_audible_text, gap_after_previous)
            if pause_before > 0:
                frame_width = params[0] * params[1]
                pause_frame_count = int(round(params[2] * pause_before))
                if pause_frame_count > 0:
                    silence_frames = silence_cache.get(pause_frame_count)
                    if silence_frames is None:
                        silence_sample = b"\x80" if params[1] == 1 else b"\x00"
                        silence_frames = silence_sample * frame_width * pause_frame_count
                        silence_cache[pause_frame_count] = silence_frames
                    frames.append(silence_frames)
                    pause_before = pause_frame_count / float(params[2])
                    offset += pause_before
                else:
                    pause_before = 0.0

        raw_frames = _fade_pcm_edges(
            raw_frames, params,
            fade_in=audible_segment_count > 0,
            fade_out=segment_index < len(segments) - 1,
        )
        frames.append(raw_frames)
        timeline.append({
            "teks": segment,
            "mulai": round(offset, 3),
            "selesai": round(offset + duration, 3),
            "indeks_mulai": char_start,
            "indeks_selesai": char_end,
            "jeda_sebelum": round(pause_before, 3),
        })
        offset += duration
        audible_segment_count += 1
        last_audible_text = segment
        last_audible_end = char_end

    if not params or not frames or not timeline:
        raise RuntimeError(
            f"Engine {engine} tidak menghasilkan audio yang bisa dibacakan. "
            "Periksa teks, model suara, dan dukungan bahasa voice yang dipilih."
        )

    output = io.BytesIO()
    with wave.open(output, "wb") as wav_file:
        wav_file.setnchannels(params[0])
        wav_file.setsampwidth(params[1])
        wav_file.setframerate(params[2])
        wav_file.setcomptype(params[3], "not compressed")
        wav_file.writeframes(b"".join(frames))
    return output.getvalue(), timeline

def tts_ke_wav(teks, bahasa="id", voice_id=None):
    """Synthesize the complete supplied text without an application-level length cap."""
    if not isinstance(teks, str) or not teks.strip():
        raise ValueError("Teks TTS kosong.")
    teks = teks.strip()
    voice = _muat_voice(voice_id, bahasa)
    audio = _sintesis_piper(voice, teks)
    with wave.open(io.BytesIO(audio), "rb") as wav_file:
        if wav_file.getnframes() <= 0 or wav_file.getframerate() <= 0:
            raise RuntimeError("Mesin Piper menghasilkan file WAV kosong atau tidak valid.")
    return audio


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
