# -*- coding: utf-8 -*-
# SIFO Super Chat (proyek: ai_otak_lokal) - brain_app/skills.py
# Lisensi kode teks & komentar / License for text & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen pihak ketiga mempertahankan lisensinya sendiri / Third-party components keep
# their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
import io
import json
import os
import re
import shlex
import subprocess
import time
import contextlib

from .providers import generate_llm
from .services import get_db, VAULTS_DIR, safe_filename, commit_sqlite_dan_mindmap_ke_git
from .orchestrator import ensure_repo, commit_repo, atomic_write

SKILLS_DIR = os.path.join(VAULTS_DIR, "skills")
SKILL_TYPES = ("shell", "python", "prompt", "pipeline")

CLI_MODE = os.environ.get("CLI_MODE", "restricted").strip().lower()
try:
    CLI_TIMEOUT = max(1, min(int(os.environ.get("CLI_TIMEOUT", "60")), 300))
except ValueError:
    CLI_TIMEOUT = 60
CLI_BLOCKLIST = [
    r"rm\s+(-[a-z]*r[a-z]*f|-[a-z]*f[a-z]*r)\s+/(\s|$)",
    r"rm\s+-[a-z]*r[a-z]*\s+/\s*$",
    r"mkfs(\.\w+)?\s",
    r"dd\s+if=",
    r":\(\)\s*\{.*\}\s*;\s*:",
    r"\b(shutdown|reboot|halt|poweroff|init\s+0)\b",
    r">\s*/dev/(sd|nvme|hd)",
    r"chmod\s+-R\s+777\s+/\s*$",
    r"\b(fdisk|parted|wipefs)\b",
    r"curl[^|]*\|\s*(ba|z)?sh",
    r"wget[^|]*\|\s*(ba|z)?sh",
]


def _git(repo_path, *args):
    from .orchestrator import run_git
    return run_git(repo_path, *args, check=False)


def pastikan_repo_skills():
    return ensure_repo(SKILLS_DIR)


def _slug(nama):
    return safe_filename(nama)


# ==========================================
# CRUD SKILL (SQLITE + FILE JSON DI GIT)
# ==========================================
def simpan_skill(nama, tipe, deskripsi, definisi, sumber="ui"):
    nama = (nama or "").strip()
    tipe = (tipe or "").strip()
    if not nama or tipe not in SKILL_TYPES:
        raise ValueError(f"Tipe skill harus salah satu dari: {', '.join(SKILL_TYPES)}")
    if not (definisi or "").strip():
        raise ValueError("Definisi skill tidak boleh kosong.")

    slug = _slug(nama)
    pastikan_repo_skills()
    path = os.path.join(SKILLS_DIR, f"{slug}.json")
    previous = open(path, "rb").read() if os.path.isfile(path) else None
    atomic_write(path, json.dumps({
        "nama": slug, "tipe": tipe, "deskripsi": deskripsi or "", "definisi": definisi,
    }, ensure_ascii=False, indent=2) + "\n")
    # Git is the durable source. Roll back the working-tree file if commit fails.
    try:
        commit_repo(SKILLS_DIR, f"Skill {sumber}: {slug} ({tipe})")
    except Exception:
        if previous is None:
            try: os.remove(path)
            except OSError: pass
        else:
            with open(path, "wb") as stream: stream.write(previous)
        raise

    db = get_db()
    try:
        db.execute("""INSERT INTO skills (nama,tipe,deskripsi,definisi,updated_at)
            VALUES (?,?,?,?,CURRENT_TIMESTAMP)
            ON CONFLICT(nama) DO UPDATE SET tipe=excluded.tipe,
            deskripsi=excluded.deskripsi,definisi=excluded.definisi,
            updated_at=CURRENT_TIMESTAMP""", (slug, tipe, deskripsi or "", definisi))
        db.commit()
    finally:
        db.close()
    commit_sqlite_dan_mindmap_ke_git(f"Snapshot setelah simpan skill: {slug}")
    return slug


def hapus_skill(nama):
    slug = _slug(nama)
    pastikan_repo_skills()
    path = os.path.join(SKILLS_DIR, f"{slug}.json")
    previous = open(path, "rb").read() if os.path.isfile(path) else None
    if previous is not None:
        os.remove(path)
    try:
        commit_repo(SKILLS_DIR, f"Hapus skill: {slug}")
    except Exception:
        if previous is not None:
            with open(path, "wb") as stream: stream.write(previous)
        raise
    db = get_db()
    try:
        db.execute("DELETE FROM skills WHERE nama = ?", (slug,))
        db.commit()
    finally:
        db.close()
    commit_sqlite_dan_mindmap_ke_git(f"Snapshot setelah hapus skill: {slug}")
    return True


def sinkronkan_skills_dari_git():
    """Reconcile Git JSON skills into SQLite, including deleted JSON files."""
    pastikan_repo_skills()
    commit_repo(SKILLS_DIR, "SIFO skill vault synchronization")
    db = get_db()
    total = 0
    seen = set()
    try:
        db.execute("BEGIN IMMEDIATE")
        for fname in sorted(os.listdir(SKILLS_DIR)):
            if not fname.endswith(".json"):
                continue
            try:
                with open(os.path.join(SKILLS_DIR, fname), "r", encoding="utf-8") as stream:
                    data = json.load(stream)
                if not isinstance(data, dict):
                    continue
                slug = _slug(data.get("nama") or fname[:-5])
                tipe = data.get("tipe")
                definisi = data.get("definisi")
                if tipe not in SKILL_TYPES or not isinstance(definisi, str) or not definisi.strip():
                    continue
            except (OSError, json.JSONDecodeError, TypeError):
                continue
            db.execute("""INSERT INTO skills(nama,tipe,deskripsi,definisi,updated_at)
                VALUES(?,?,?,?,CURRENT_TIMESTAMP)
                ON CONFLICT(nama) DO UPDATE SET tipe=excluded.tipe,
                deskripsi=excluded.deskripsi,definisi=excluded.definisi,
                updated_at=CURRENT_TIMESTAMP""",
                (slug, tipe, str(data.get("deskripsi", "")), definisi))
            seen.add(slug)
            total += 1
        if seen:
            placeholders = ",".join("?" for _ in seen)
            db.execute(f"DELETE FROM skills WHERE nama NOT IN ({placeholders})", tuple(sorted(seen)))
        else:
            db.execute("DELETE FROM skills")
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    return total


def daftar_skill():
    db = get_db()
    rows = db.execute("""
        SELECT s.nama, s.tipe, s.deskripsi, s.aktif, s.updated_at,
               (SELECT COUNT(*) FROM skill_runs r WHERE r.skill_nama = s.nama) AS total_run
        FROM skills s ORDER BY s.updated_at DESC
    """).fetchall()
    db.close()
    return [{
        "nama": n, "tipe": t, "deskripsi": d, "aktif": bool(a),
        "updated_at": u, "total_run": tr,
    } for n, t, d, a, u, tr in rows]


def riwayat_run(nama=None, limit=20):
    db = get_db()
    if nama:
        rows = db.execute(
            "SELECT skill_nama, input, output, status, durasi_ms, created_at FROM skill_runs "
            "WHERE skill_nama = ? ORDER BY id DESC LIMIT ?", (_slug(nama), limit)
        ).fetchall()
    else:
        rows = db.execute(
            "SELECT skill_nama, input, output, status, durasi_ms, created_at FROM skill_runs "
            "ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    db.close()
    return [{"skill": r[0], "input": r[1], "output": r[2], "status": r[3],
             "durasi_ms": r[4], "created_at": r[5]} for r in rows]


# ==========================================
# KEAMANAN CLI
# ==========================================
def perintah_izinkan(perintah):
    """Validate one command without shell operators or shell expansion."""
    if CLI_MODE == "off":
        return False, "Mode CLI sedang OFF."
    if any(token in perintah for token in (";", "&", "|", ">", "<", "$", "`", "\n", "\r", "(", ")")):
        return False, "Operator/ekspansi shell tidak diizinkan. Jalankan satu perintah per permintaan."
    try:
        args = shlex.split(perintah)
    except ValueError:
        return False, "Format kutip perintah tidak valid."
    if not args:
        return False, "Perintah kosong."
    if CLI_MODE == "open":
        return True, ""
    allowed = {
        "date", "echo", "printf", "uptime", "free", "vmstat", "df", "du",
        "uname", "hostname", "whoami", "id", "pwd", "ls", "ps", "nproc", "lscpu",
    }
    executable = args[0]
    if "/" in executable or executable not in allowed:
        return False, f"Perintah '{executable}' tidak diizinkan dalam mode restricted."
    return True, ""


# ==========================================
# EKSEKUSI SKILL & ORKESTRASI
# ==========================================
def _isi_template(teks, input_str, prev):
    return (teks or "").replace("{{input}}", input_str or "").replace("{{prev}}", prev or "")


def _jalankan_shell(perintah, timeout=CLI_TIMEOUT):
    izin, alasan = perintah_izinkan(perintah)
    if not izin:
        return "blocked", alasan
    try:
        args = shlex.split(perintah)
        res = subprocess.run(args, shell=False, capture_output=True, text=True, timeout=timeout,
                             stdin=subprocess.DEVNULL, close_fds=True)
        out = (res.stdout or "") + (("\n[stderr] " + res.stderr) if res.stderr else "")
        status = "ok" if res.returncode == 0 else f"gagal(kode {res.returncode})"
        return status, out.strip()[:10000] or "(tanpa output)"
    except subprocess.TimeoutExpired:
        return "gagal", f"Timeout setelah {timeout} detik."
    except Exception as e:
        return "gagal", f"Error: {e}"


def _jalankan_python(kode, input_str, prev):
    buf = io.StringIO()
    namespace = {"__builtins__": __builtins__, "input": input_str, "prev": prev}
    try:
        with contextlib.redirect_stdout(buf):
            exec(compile(kode, "<skill>", "exec"), namespace)
        return "ok", buf.getvalue().strip()[:10000] or "(tanpa output)"
    except Exception as e:
        return "gagal", f"Error: {e}"


def _jalankan_prompt(template, input_str, prev):
    try:
        hasil = generate_llm(_isi_template(template, input_str, prev))
        return "ok", str(hasil).strip()[:10000]
    except Exception as e:
        return "gagal", f"Error LLM: {e}"


def _jalankan_pipeline(langkah_json, input_str):
    try:
        langkah = json.loads(langkah_json)
        if not isinstance(langkah, list) or not langkah:
            raise ValueError("Pipeline harus array JSON berisi langkah.")
    except (json.JSONDecodeError, ValueError) as e:
        return "gagal", f"Definisi pipeline tidak valid: {e}"

    jejak, hasil_prev, status_akhir = [], "", "ok"
    for i, l in enumerate(langkah, 1):
        if not isinstance(l, dict):
            status_akhir, hasil_prev = "gagal", f"Langkah {i}: format langkah harus objek JSON."
            jejak.append(f"{i}. ❌ {hasil_prev}")
            break
        nama_step = str(l.get("skill") or "").strip()
        input_step = _isi_template(str(l.get("input") or "{{prev}}"), input_str, hasil_prev)
        if not nama_step:
            status_akhir, out = "gagal", f"Langkah {i}: nama skill kosong."
            jejak.append(f"{i}. ❌ {out}")
            break
        status, out = _eksekusi_definisi(nama_step, input_step, hasil_prev)
        jejak.append(f"{i}. {nama_step} [{status}] → {out[:200]}")
        if status == "blocked":
            status_akhir, hasil_prev = "blocked", out
            break
        if status.startswith("gagal"):
            status_akhir, hasil_prev = status, out
            break
        hasil_prev = out
    return status_akhir, "\n".join(jejak) + f"\n\nHASIL AKHIR:\n{hasil_prev}"


def _eksekusi_definisi(nama, input_str, prev=""):
    db = get_db()
    row = db.execute("SELECT tipe, definisi, aktif FROM skills WHERE nama = ?", (nama,)).fetchone()
    db.close()
    if not row:
        return "gagal", f"Skill '{nama}' tidak ditemukan."
    tipe, definisi, aktif = row
    if not aktif:
        return "blocked", f"Skill '{nama}' sedang dinonaktifkan."

    if tipe == "shell":
        return _jalankan_shell(_isi_template(definisi, input_str, prev))
    if tipe == "python":
        if CLI_MODE != "open":
            return "blocked", "Eksekusi skill Python hanya tersedia saat CLI_MODE=open karena kode Python berjalan dengan hak proses aplikasi."
        return _jalankan_python(definisi, input_str, prev)
    if tipe == "prompt":
        return _jalankan_prompt(definisi, input_str, prev)
    if tipe == "pipeline":
        return _jalankan_pipeline(definisi, input_str)
    return "gagal", f"Tipe tidak dikenal: {tipe}"


def jalankan_skill(nama, input_str="", prev=""):
    mulai = time.time()
    try:
        status, output = _eksekusi_definisi(_slug(nama), input_str, prev)
    except Exception as e:
        status, output = "gagal", f"Error tak terduga: {e}"
    durasi_ms = int((time.time() - mulai) * 1000)

    db = get_db()
    db.execute(
        "INSERT INTO skill_runs (skill_nama, input, output, status, durasi_ms) VALUES (?, ?, ?, ?, ?)",
        (_slug(nama), str(input_str or "")[:2000], str(output or "")[:20000], status, durasi_ms),
    )
    db.commit()
    db.close()
    return {"status": status, "output": output, "durasi_ms": durasi_ms}


def jalankan_cli(perintah):
    perintah = (perintah or "").strip()
    if not perintah:
        return {"status": "gagal", "output": "Perintah kosong."}
    izin, alasan = perintah_izinkan(perintah)
    if not izin:
        return {"status": "blocked", "output": alasan}
    status, output = _jalankan_shell(perintah)
    db = get_db()
    db.execute(
        "INSERT INTO skill_runs (skill_nama, input, output, status, durasi_ms) VALUES ('__cli__', ?, ?, ?, 0)",
        (perintah[:2000], output[:20000], status),
    )
    db.commit()
    db.close()
    return {"status": status, "output": output}


def buat_skill_contoh():
    contoh = [
        ("waktu-server", "shell", "Tampilkan tanggal & waktu server",
         "date '+%A, %d %B %Y %H:%M:%S %Z'"),
        ("info-sistem", "shell", "Ringkasan sistem: uptime, memori, disk",
         "echo '=== UPTIME ==='; uptime; echo '=== MEMORI ==='; free -h || vmstat; echo '=== DISK ==='; df -h /"),
        ("ringkas-teks", "prompt", "Ringkas teks panjang menjadi poin-poin",
         "Ringkas teks berikut menjadi maksimal 5 poin penting dalam bahasa Indonesia:\n\n{{input}}"),
        ("riset-lengkap", "pipeline", "Orkestrasi: ringkas input lalu buat rekomendasi",
         json.dumps([
             {"skill": "ringkas-teks", "input": "{{input}}"},
             {"skill": "rekomendasi", "input": "Berdasarkan ringkasan ini, berikan 3 rekomendasi tindakan lanjutan:\n\n{{prev}}"},
         ])),
        ("rekomendasi", "prompt", "Buat rekomendasi dari sebuah ringkasan",
         "{{input}}"),
    ]
    for nama, tipe, desk, definisi in contoh:
        db = get_db()
        ada = db.execute("SELECT 1 FROM skills WHERE nama = ?", (nama,)).fetchone()
        db.close()
        if not ada:
            simpan_skill(nama, tipe, desk, definisi, sumber="contoh")
    return len(contoh)
