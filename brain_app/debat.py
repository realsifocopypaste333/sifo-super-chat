# -*- coding: utf-8 -*-
# SIFO Super Chat (proyek: ai_otak_lokal) - brain_app/debat.py
# Lisensi kode teks & komentar / License for text & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen pihak ketiga mempertahankan lisensinya sendiri / Third-party components keep
# their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
import json
import os
import threading
import time
import uuid

from .providers import chat_llm, PROVIDERS
from .services import get_db, simpan_markdown_ke_repo, belajar_dari_interaksi, commit_sqlite_dan_mindmap_ke_git

DEBAT = {}
DEBAT_LOCK = threading.Lock()


def _nama_otak(p):
    provider, model = p.split("::", 1)
    return f"{provider}:{model.split('/')[-1]}"


def _pesan_otak(p):
    return tuple(p.split("::", 1))


def daftar_otak_tersedia():
    hasil = []
    for pid, info in PROVIDERS.items():
        if info["type"] == "ollama":
            from .providers import ollama_models
            for m in ollama_models():
                hasil.append(f"{pid}::{m}")
        else:
            from .providers import _api_key
            try:
                _api_key(pid)
                for m in info["models"]:
                    hasil.append(f"{pid}::{m}")
            except RuntimeError:
                continue
    return hasil


def mulai_debat(topik, peserta, ronde=2):
    topik = (topik or "").strip()
    if not topik:
        raise ValueError("Topik debat wajib diisi.")
    tersedia = daftar_otak_tersedia()
    tervalidasi = [p for p in peserta if p in tersedia]
    if len(tervalidasi) >= 2:
        peserta = tervalidasi
    if len(peserta) < 2:
        raise ValueError("Minimal 2 otak AI untuk berdebat.")
    ronde = max(1, min(int(ronde), 5))

    debat_id = uuid.uuid4().hex[:12]
    with DEBAT_LOCK:
        DEBAT[debat_id] = {
            "id": debat_id, "topik": topik, "status": "jalan",
            "progres": "Memulai diskusi...", "transkrip": [], "sintesis": "",
        }
    threading.Thread(target=_jalankan, args=(debat_id, topik, peserta, ronde), daemon=True).start()
    return debat_id


def status_debat(debat_id):
    with DEBAT_LOCK:
        data = DEBAT.get(debat_id)
    if not data:
        db = get_db()
        row = db.execute(
            "SELECT topik, peserta, transkrip, sintesis FROM debat WHERE id = ?", (debat_id,)
        ).fetchone()
        db.close()
        if not row:
            return {"status": "tidak-ada"}
        return {"status": "selesai", "topik": row[0], "transkrip": json.loads(row[2]),
                "sintesis": row[3], "progres": "Selesai (dari arsip)."}
    return data


def _jalankan(debat_id, topik, peserta, ronde):
    d = DEBAT[debat_id]
    try:
        pesan = [
            {"role": "system", "content": (
                "Kamu adalah satu dari beberapa AI dalam diskusi panel (multi-AI). "
                "Aturan: berbahasa Indonesia, profesional, ringkas (maksimal 120 kata), "
                "jangan mengulang argumen AI lain mentah-mentah, dan tanggapi langsung "
                "argumen AI lain dengan menyebut namanya (format [nama, ronde X]). "
                "Bawa sudut pandang unik: faktual, kritis, dan konstruktif."
            )},
            {"role": "user", "content": f"Topik diskusi: {topik}"},
        ]

        for ronde_i in range(1, ronde + 1):
            for p in peserta:
                nama = _nama_otak(p)
                d["progres"] = f"Ronde {ronde_i}/{ronde}: {nama} sedang berpikir..."
                resp = chat_llm(pesan, otak=_pesan_otak(p))
                teks = (resp.get("content") or "(tanpa jawaban)").strip()
                d["transkrip"].append({"nama": nama, "ronde": ronde_i, "teks": teks})
                pesan.append({"role": "assistant", "content": f"[{nama}, ronde {ronde_i}]: {teks}"})

        d["progres"] = "Menyusun sintesis akhir..."
        pesan.append({"role": "user", "content": (
            "Rangkum keseluruhan diskusi di atas menjadi kesimpulan bersama "
            "(maksimal 150 kata): titik persetujuan, perbedaan pandangan, dan rekomendasi."
        )})
        resp = chat_llm(pesan, otak=_pesan_otak(peserta[0]))
        d["sintesis"] = (resp.get("content") or "").strip()

        garis = [f"# Debat Multi-AI: {topik}", ""]
        for t in d["transkrip"]:
            garis.append(f"## [{t['nama']} — ronde {t['ronde']}]")
            garis.append(t["teks"])
            garis.append("")
        garis.append("## SINTESIS AKHIR")
        garis.append(d["sintesis"])

        simpan_markdown_ke_repo("debat", f"Debat: {topik[:60]}", "\n".join(garis))
        belajar_dari_interaksi(topik, d["sintesis"], "\n".join(t["teks"] for t in d["transkrip"])[:2000])

        db = get_db()
        db.execute(
            "INSERT OR REPLACE INTO debat (id, topik, peserta, transkrip, sintesis) VALUES (?, ?, ?, ?, ?)",
            (debat_id, topik, json.dumps(peserta), json.dumps(d["transkrip"]), d["sintesis"]),
        )
        db.commit()
        db.close()
        commit_sqlite_dan_mindmap_ke_git(f"Simpan arsip debat: {debat_id}")

        d["progres"] = "Selesai. Transkrip → Git, pembelajaran → SQLite + Mind Map."
        d["status"] = "selesai"
    except Exception as e:
        d["status"] = "gagal"
        d["error"] = str(e)


def riwayat_debat(limit=10):
    db = get_db()
    rows = db.execute(
        "SELECT id, topik, created_at, LENGTH(sintesis) FROM debat ORDER BY created_at DESC LIMIT ?",
        (limit,),
    ).fetchall()
    db.close()
    return [{"id": r[0], "topik": r[1], "created_at": r[2]} for r in rows]
