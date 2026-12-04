# -*- coding: utf-8 -*-
# SIFO Super Chat (proyek: ai_otak_lokal) - brain_app/services.py
# Lisensi kode teks & komentar / License for text & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen pihak ketiga mempertahankan lisensinya sendiri / Third-party components keep
# their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
import os
import re
import glob
import json
import struct
import sqlite3
import hashlib
import subprocess

import requests
import sqlite_vec
from bs4 import BeautifulSoup
from ddgs import DDGS
from django.conf import settings

from .providers import chat_llm, generate_llm, konfig_aktif, OLLAMA_URL

DB_PATH = os.path.join(settings.BASE_DIR, "brain.db")
VAULTS_DIR = os.path.join(settings.BASE_DIR, "vaults")
CORE_BRAIN_REPO = os.path.join(VAULTS_DIR, "core-brain")

EMBED_MODEL = os.environ.get("EMBED_MODEL", "nomic-embed-text")

DEFAULT_REPO = "catatan-pribadi"
REPO_NAME_RE = re.compile(r"^[\w][\w\- ]{0,60}$")
MAX_TOOL_ROUNDS = 5


# ==========================================
# 0. DATABASE (SQLITE + SQLITE-VEC + FTS5)
# ==========================================
def get_db():
    db = sqlite3.connect(DB_PATH)
    db.enable_load_extension(True)
    sqlite_vec.load(db)
    db.enable_load_extension(False)
    db.execute("PRAGMA journal_mode=WAL")

    db.executescript("""
        CREATE TABLE IF NOT EXISTS catatan (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            repo TEXT,
            judul TEXT UNIQUE,
            teks TEXT,
            hash TEXT,
            skor_akses INTEGER DEFAULT 1,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS memori USING vec0(embedding float[768]);
        CREATE VIRTUAL TABLE IF NOT EXISTS fts_catatan USING fts5(judul, teks);

        CREATE TABLE IF NOT EXISTS mind_map (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            induk TEXT,
            hubungan TEXT,
            cabang TEXT,
            repo TEXT,
            bobot INTEGER DEFAULT 1,
            UNIQUE(induk, hubungan, cabang)
        );

        CREATE TABLE IF NOT EXISTS skills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nama TEXT UNIQUE,
            tipe TEXT,
            deskripsi TEXT DEFAULT '',
            definisi TEXT,
            aktif INTEGER DEFAULT 1,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS skill_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            skill_nama TEXT,
            input TEXT,
            output TEXT,
            status TEXT,
            durasi_ms INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS berkas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nama TEXT,
            path TEXT UNIQUE,
            ukuran INTEGER,
            tipe TEXT,
            uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS debat (
            id TEXT PRIMARY KEY,
            topik TEXT,
            peserta TEXT,
            transkrip TEXT,
            sintesis TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    return db


def get_embedding(teks, retries=2):
    last_err = None
    for _ in range(retries):
        try:
            res = requests.post(f"{OLLAMA_URL}/api/embeddings", json={
                "model": EMBED_MODEL,
                "prompt": teks[:6000],
            }, timeout=60)
            res.raise_for_status()
            return res.json()["embedding"]
        except Exception as e:
            last_err = e
    raise RuntimeError(f"Embedding gagal: {last_err}")


def serialize_f32(vector):
    return struct.pack(f"{len(vector)}f", *vector)


def safe_repo_name(repo):
    """Anti path-traversal: hanya huruf, angka, spasi, strip, underscore."""
    repo = (repo or DEFAULT_REPO).strip()
    if REPO_NAME_RE.match(repo):
        return repo
    return DEFAULT_REPO


def safe_filename(judul):
    judul = re.sub(r"[^\w\-]+", "-", judul.lower()).strip("-")
    return judul[:80] or "tanpa-judul"


def content_hash(teks):
    return hashlib.sha256(teks.encode("utf-8")).hexdigest()


# ==========================================
# 1. GIT: AUTO-DUMP SQLITE, MINDMAP & CATATAN
# ==========================================
def _git(repo_path, *args, check=False):
    return subprocess.run(
        ["git", "-C", repo_path, *args],
        capture_output=True, text=True, check=check,
    )


def pastikan_repo_git(repo_path):
    if not os.path.isdir(os.path.join(repo_path, ".git")):
        os.makedirs(repo_path, exist_ok=True)
        _git(repo_path, "init")


def commit_sqlite_dan_mindmap_ke_git(pesan_commit="Update memori & mind map AI"):
    pastikan_repo_git(CORE_BRAIN_REPO)
    db = get_db()

    dump_path = os.path.join(CORE_BRAIN_REPO, "knowledge_dump.sql")
    with open(dump_path, "w", encoding="utf-8") as f:
        f.write("BEGIN TRANSACTION;\n")
        f.write("""CREATE TABLE IF NOT EXISTS catatan (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    repo TEXT, judul TEXT UNIQUE, teks TEXT, hash TEXT,
    skor_akses INTEGER DEFAULT 1,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);\n""")
        f.write("""CREATE TABLE IF NOT EXISTS mind_map (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    induk TEXT, hubungan TEXT, cabang TEXT, repo TEXT,
    bobot INTEGER DEFAULT 1,
    UNIQUE(induk, hubungan, cabang)
);\n""")
        for repo, judul, teks, h, skor, updated in db.execute(
            "SELECT repo, judul, teks, hash, skor_akses, updated_at FROM catatan"
        ):
            f.write("INSERT INTO catatan (repo, judul, teks, hash, skor_akses, updated_at) VALUES ({});\n".format(
                ", ".join(_sql_lit(v) for v in (repo, judul, teks, h, skor, updated))
            ))
        for induk, hub, cabang, repo, bobot in db.execute(
            "SELECT induk, hubungan, cabang, repo, bobot FROM mind_map"
        ):
            f.write("INSERT INTO mind_map (induk, hubungan, cabang, repo, bobot) VALUES ({});\n".format(
                ", ".join(_sql_lit(v) for v in (induk, hub, cabang, repo, bobot))
            ))
        f.write("COMMIT;\n")

    mindmap_path = os.path.join(CORE_BRAIN_REPO, "MINDMAP.md")
    rows = db.execute(
        "SELECT induk, hubungan, cabang, bobot FROM mind_map ORDER BY bobot DESC"
    ).fetchall()
    with open(mindmap_path, "w", encoding="utf-8") as f:
        f.write("# Peta Pikiran Otomatis AI (Self-Evolving Mind Map)\n\n")
        f.write("```mermaid\nmindmap\n  root((Otak AI))\n")
        for induk, hub, cabang, bobot in rows:
            f.write(f"    {induk}\n      {hub} :: {cabang} [skor:{bobot}]\n")
        f.write("```\n")
    db.close()

    _git(CORE_BRAIN_REPO, "add", "-A")
    status = _git(CORE_BRAIN_REPO, "status", "--porcelain")
    if status.stdout.strip():
        _git(CORE_BRAIN_REPO, "commit", "-m", pesan_commit)
        return True
    return False


def _sql_lit(v):
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


def simpan_markdown_ke_repo(repo_name, judul, isi):
    repo_name = safe_repo_name(repo_name)
    repo_path = os.path.join(VAULTS_DIR, repo_name)
    pastikan_repo_git(repo_path)

    file_path = os.path.join(repo_path, f"{safe_filename(judul)}.md")
    with open(file_path, "a", encoding="utf-8") as f:
        f.write(f"\n\n### {judul}\n{isi}")

    _git(repo_path, "add", "-A")
    if _git(repo_path, "status", "--porcelain").stdout.strip():
        _git(repo_path, "commit", "-m", f"Catatan: {safe_filename(judul)}")


def sinkronkan_semua_repo_git():
    """Pindai semua repo Git di vaults/ (kecuali core-brain), masukkan ke SQLite
    hanya jika file berubah (cek hash), lalu commit dump ke Git."""
    db = get_db()
    cur = db.cursor()
    total, gagal, dilewati = 0, 0, 0

    for repo_name in os.listdir(VAULTS_DIR):
        repo_path = os.path.join(VAULTS_DIR, repo_name)
        if repo_name == "core-brain" or repo_name.startswith("."):
            continue
        if not os.path.isdir(os.path.join(repo_path, ".git")):
            continue

        for md_file in glob.glob(f"{repo_path}/**/*.md", recursive=True):
            if os.sep + ".git" + os.sep in md_file:
                continue
            try:
                with open(md_file, "r", encoding="utf-8") as f:
                    isi = f.read()
            except (OSError, UnicodeDecodeError):
                gagal += 1
                continue

            judul = os.path.splitext(os.path.basename(md_file))[0]
            baru = content_hash(isi)

            existing = cur.execute(
                "SELECT id, hash FROM catatan WHERE judul = ?", (judul,)
            ).fetchone()

            if existing and existing[1] == baru:
                dilewati += 1
                continue

            try:
                emb = get_embedding(f"{judul}: {isi}")
            except RuntimeError:
                gagal += 1
                continue

            if existing:
                cur.execute(
                    "UPDATE catatan SET teks=?, repo=?, hash=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                    (isi, repo_name, baru, existing[0]),
                )
                cur.execute("DELETE FROM memori WHERE rowid = ?", (existing[0],))
                cur.execute("DELETE FROM fts_catatan WHERE rowid = ?", (existing[0],))
                row_id = existing[0]
            else:
                cur.execute(
                    "INSERT INTO catatan (repo, judul, teks, hash) VALUES (?, ?, ?, ?)",
                    (repo_name, judul, isi, baru),
                )
                row_id = cur.lastrowid

            cur.execute(
                "INSERT INTO memori (rowid, embedding) VALUES (?, ?)",
                (row_id, serialize_f32(emb)),
            )
            cur.execute(
                "INSERT INTO fts_catatan (rowid, judul, teks) VALUES (?, ?, ?)",
                (row_id, judul, isi),
            )

            for target in set(re.findall(r"\[\[(.*?)\]\]", isi) + re.findall(r"#(\w+)", isi)):
                cur.execute("""
                    INSERT INTO mind_map (induk, hubungan, cabang, repo, bobot)
                    VALUES (?, 'terkait', ?, ?, 1)
                    ON CONFLICT(induk, hubungan, cabang) DO UPDATE SET bobot = bobot + 1
                """, (judul, target.strip(), repo_name))
            total += 1

    db.commit()
    db.close()
    if total:
        commit_sqlite_dan_mindmap_ke_git(f"Sync Multi-Git ({total} file baru/berubah)")
    return {"total": total, "dilewati": dilewati, "gagal": gagal}


# ==========================================
# 2. SELF-LEARNING ENGINE
# ==========================================
LEARN_PROMPT = """Analisis percakapan berikut. Jika ada fakta baru, pengetahuan penting, atau informasi hasil pencarian internet yang layak diingat jangka panjang, ekstrak menjadi JSON. Jika hanya sapaan/basa-basi atau tidak ada fakta baru, balas {{"simpan": false}}.

Pertanyaan: {q}
Data Tambahan: {ctx}
Jawaban AI: {a}

Balas HANYA JSON dengan format persis:
{{
  "simpan": true,
  "repo": "catatan-pribadi",
  "judul": "Judul Singkat Topik",
  "ringkasan_fakta": "Inti pengetahuan yang dipelajari secara padat",
  "mind_map": [
    {{"induk": "Konsep Utama", "hubungan": "adalah", "cabang": "Sub Konsep"}}
  ]
}}
"""


def _parse_llm_json(teks):
    teks = teks.strip()
    teks = re.sub(r"^```(json)?|```$", "", teks, flags=re.MULTILINE).strip()
    awal, akhir = teks.find("{"), teks.rfind("}")
    if awal == -1 or akhir == -1:
        raise ValueError("JSON tidak ditemukan")
    return json.loads(teks[awal:akhir + 1])


def belajar_dari_interaksi(pertanyaan, jawaban_ai, konteks_baru=""):
    prompt = LEARN_PROMPT.format(q=pertanyaan, ctx=konteks_baru[:1500], a=jawaban_ai[:2000])
    try:
        data = _parse_llm_json(generate_llm(prompt, json_mode=True))
    except Exception as e:
        return {"ok": False, "alasan": f"Ekstraksi gagal ({e})"}

    if not data.get("simpan"):
        return {"ok": False, "alasan": "Tidak ada fakta baru yang layak disimpan"}

    try:
        db = get_db()
        cur = db.cursor()
        judul = (data.get("judul") or "pengetahuan-baru").strip()[:120]
        fakta = (data.get("ringkasan_fakta") or "").strip()
        repo = safe_repo_name(data.get("repo"))

        if not fakta:
            db.close()
            return {"ok": False, "alasan": "Ringkasan kosong"}

        existing = cur.execute("SELECT id, teks FROM catatan WHERE judul = ?", (judul,)).fetchone()
        if existing:
            teks_baru = f"{existing[1]}\n- {fakta}"
            cur.execute(
                "UPDATE catatan SET teks=?, skor_akses=skor_akses+1, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (teks_baru, existing[0]),
            )
            cur.execute("DELETE FROM memori WHERE rowid = ?", (existing[0],))
            cur.execute("DELETE FROM fts_catatan WHERE rowid = ?", (existing[0],))
            row_id, teks_final = existing[0], teks_baru
        else:
            cur.execute("INSERT INTO catatan (repo, judul, teks) VALUES (?, ?, ?)", (repo, judul, fakta))
            row_id, teks_final = cur.lastrowid, fakta

        emb = get_embedding(f"{judul}: {teks_final}")
        cur.execute("INSERT INTO memori (rowid, embedding) VALUES (?, ?)", (row_id, serialize_f32(emb)))
        cur.execute("INSERT INTO fts_catatan (rowid, judul, teks) VALUES (?, ?, ?)", (row_id, judul, teks_final))

        for node in data.get("mind_map", []):
            induk = (node.get("induk") or "").strip()[:80]
            hub = (node.get("hubungan") or "terkait").strip()[:40]
            cabang = (node.get("cabang") or "").strip()[:80]
            if induk and cabang:
                cur.execute("""
                    INSERT INTO mind_map (induk, hubungan, cabang, repo, bobot)
                    VALUES (?, ?, ?, ?, 1)
                    ON CONFLICT(induk, hubungan, cabang) DO UPDATE SET bobot = bobot + 1
                """, (induk, hub, cabang, repo))

        db.commit()
        db.close()
    except Exception as e:
        return {"ok": False, "alasan": f"Gagal menyimpan: {e}"}

    try:
        simpan_markdown_ke_repo(repo, judul, fakta)
        commit_sqlite_dan_mindmap_ke_git(f"Self-Learn: {judul}")
    except Exception:
        pass

    return {"ok": True, "judul": judul, "repo": repo}


# ==========================================
# 3. TOOLS: HYBRID SEARCH LOKAL + WEB
# ==========================================
def tool_cari_lokal(query: str) -> str:
    db = get_db()
    hasil_vektor, hasil_fts, peta = [], [], []

    try:
        q_emb = get_embedding(query)
        hasil_vektor = db.execute("""
            SELECT catatan.id, catatan.repo, catatan.judul, catatan.teks
            FROM memori JOIN catatan ON memori.rowid = catatan.id
            WHERE embedding MATCH ? AND k = 3
        """, (serialize_f32(q_emb),)).fetchall()
    except Exception:
        pass

    try:
        hasil_fts = db.execute("""
            SELECT id FROM fts_catatan WHERE fts_catatan MATCH ?
            ORDER BY rank LIMIT 3
        """, (query.replace('"', '""'),)).fetchall()
    except Exception:
        pass

    for (row_id,) in hasil_fts:
        db.execute("UPDATE catatan SET skor_akses = skor_akses + 1 WHERE id = ?", (row_id,))
    for row_id, _, _, _ in hasil_vektor:
        db.execute("UPDATE catatan SET skor_akses = skor_akses + 1 WHERE id = ?", (row_id,))

    peta = db.execute("""
        SELECT induk, hubungan, cabang FROM mind_map
        WHERE induk LIKE ? OR cabang LIKE ? ORDER BY bobot DESC LIMIT 5
    """, (f"%{query}%", f"%{query}%")).fetchall()
    db.commit()
    db.close()

    gabungan, terlihat = [], set()
    for row_id, repo, judul, teks in hasil_vektor:
        if judul not in terlihat:
            gabungan.append(f"[Repo: {repo} | Topik: {judul}]\n{teks[:1200]}")
            terlihat.add(judul)
    for (row_id,) in hasil_fts:
        row = db_fetch_catatan_by_id(row_id)
        if row and row[1] not in terlihat:
            gabungan.append(f"[Repo: {row[0]} | Topik: {row[1]}]\n{row[2][:1200]}")
            terlihat.add(row[1])

    info_peta = "\n".join(f"- {i} --({h})--> {c}" for i, h, c in peta)
    info_catatan = "\n\n".join(gabungan)
    return (f"MIND MAP TERKAIT:\n{info_peta or '-'}\n\n"
            f"CATATAN LOKAL:\n{info_catatan or 'Belum ada di memori lokal.'}")


def db_fetch_catatan_by_id(row_id):
    db = get_db()
    row = db.execute(
        "SELECT repo, judul, teks FROM catatan WHERE id = ?", (row_id,)
    ).fetchone()
    db.close()
    return row


def tool_web_search(query: str) -> str:
    try:
        results = DDGS().text(query, max_results=4)
        if not results:
            return "Tidak ada hasil di internet."
        return "\n\n".join(
            f"Judul: {r.get('title', '')}\nURL: {r.get('href', '')}\nRingkasan: {r.get('body', '')}"
            for r in results
        )
    except Exception as e:
        return f"Gagal mencari di internet: {e}"


def tool_baca_url(url: str) -> str:
    try:
        res = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
        res.raise_for_status()
        soup = BeautifulSoup(res.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer"]):
            tag.decompose()
        return " ".join(soup.get_text().split())[:2500]
    except Exception as e:
        return f"Gagal membaca halaman: {e}"


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "cari_pengetahuan_lokal",
            "description": "Cari ingatan & mind map di database SQLite lokal (selalu dipanggil dulu).",
            "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "cari_di_internet",
            "description": "Cari informasi terbaru di internet.",
            "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "baca_halaman_web",
            "description": "Baca isi teks lengkap dari sebuah URL.",
            "parameters": {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]},
        },
    },
]

TOOL_DISPATCH = {
    "cari_pengetahuan_lokal": tool_cari_lokal,
    "cari_di_internet": tool_web_search,
    "baca_halaman_web": tool_baca_url,
}


def proses_chat_ai(pertanyaan, riwayat=None):
    provider, model = konfig_aktif()
    label_otak = f"{provider}:{model}"
    messages = [
        {
            "role": "system",
            "content": (
                "Kamu adalah asisten AI cerdas dengan memori jangka panjang (SQLite + Git) dan akses internet. "
                "Selalu cek `cari_pengetahuan_lokal` dulu. Jika tidak ada atau butuh berita/data terbaru, "
                "gunakan `cari_di_internet`, lalu jika perlu detail, `baca_halaman_web`. "
                "Jawab dalam bahasa Indonesia dengan jelas dan terstruktur."
            ),
        },
    ]
    for m in (riwayat or [])[-6:]:
        if m.get("role") in ("user", "assistant") and m.get("content"):
            messages.append({"role": m["role"], "content": str(m["content"])[:3000]})
    messages.append({"role": "user", "content": pertanyaan})

    jejak_proses = []
    konteks_terkumpul = ""

    for _ in range(MAX_TOOL_ROUNDS):
        try:
            resp = chat_llm(messages, tools=TOOLS)
        except Exception as e:
            return {
                "jawaban": f"⚠️ Gagal memanggil otak AI ({label_otak}): {e}",
                "jejak": jejak_proses or [f"❌ {label_otak} tidak merespons"],
                "belajar": {"ok": False, "alasan": "LLM tidak merespons"},
            }

        pesan_asisten = {"role": "assistant", "content": resp.get("content") or ""}
        tool_calls = resp.get("tool_calls") or []
        if tool_calls:
            pesan_asisten["tool_calls"] = tool_calls
        messages.append(pesan_asisten)

        if tool_calls:
            for tc in tool_calls:
                fname = tc.get("name", "")
                args = tc.get("arguments") or {}
                jejak_proses.append(f"🛠️ {fname}: {next(iter(args.values()), '') if args else ''}")

                fungsi = TOOL_DISPATCH.get(fname)
                hasil = fungsi(**args) if fungsi else "Alat tidak dikenal."
                konteks_terkumpul += f"\n{hasil}"
                messages.append({
                    "role": "tool", "tool_call_id": tc.get("id"),
                    "name": fname, "content": str(hasil),
                })
            continue

        jawaban = resp.get("content") or "(Jawaban kosong dari model)"
        hasil_belajar = belajar_dari_interaksi(pertanyaan, jawaban, konteks_terkumpul)
        if hasil_belajar.get("ok"):
            jejak_proses.append(f"🧠 Memori baru: '{hasil_belajar['judul']}' + Git commit!")
        return {
            "jawaban": jawaban,
            "otak": label_otak,
            "jejak": jejak_proses or ["💡 Dijawab dari pengetahuan dasar"],
            "belajar": hasil_belajar,
        }

    return {
        "jawaban": "Maaf, proses penalaran terlalu panjang. Coba pertanyaan yang lebih sederhana.",
        "otak": label_otak,
        "jejak": jejak_proses,
        "belajar": {"ok": False, "alasan": "Loop tool melebihi batas"},
    }
