# -*- coding: utf-8 -*-
# SIFO Super Chat (proyek: ai_otak_lokal) - brain_app/debat.py
# Lisensi kode teks & komentar / License for text & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen pihak ketiga mempertahankan lisensinya sendiri / Third-party components keep
# their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
import copy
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


MAX_ACTIVE_DEBATES = 3
MAX_DEBATE_PARTICIPANTS = 5
MAX_DEBATE_TOPIC_LENGTH = 4000


def mulai_debat(topik, peserta, ronde=2):
    if not isinstance(topik, str) or not topik.strip():
        raise ValueError("Topik debat wajib diisi.")
    topik = topik.strip()
    if len(topik) > MAX_DEBATE_TOPIC_LENGTH:
        raise ValueError(f"Topik debat maksimal {MAX_DEBATE_TOPIC_LENGTH} karakter.")
    if not isinstance(peserta, list) or not all(isinstance(p, str) for p in peserta):
        raise ValueError("Peserta harus berupa daftar provider::model.")
    peserta = list(dict.fromkeys(peserta))
    if not 2 <= len(peserta) <= MAX_DEBATE_PARTICIPANTS:
        raise ValueError(f"Pilih 2 sampai {MAX_DEBATE_PARTICIPANTS} model AI.")
    tersedia = set(daftar_otak_tersedia())
    tidak_tersedia = [p for p in peserta if p not in tersedia]
    if tidak_tersedia:
        raise ValueError("Model tidak tersedia atau provider belum dikonfigurasi: " +
                         ", ".join(tidak_tersedia))
    try:
        ronde = int(ronde)
    except (TypeError, ValueError) as exc:
        raise ValueError("Jumlah ronde harus berupa angka.") from exc
    if not 1 <= ronde <= 5:
        raise ValueError("Jumlah ronde harus antara 1 sampai 5.")

    debat_id = uuid.uuid4().hex[:12]
    with DEBAT_LOCK:
        aktif = sum(1 for item in DEBAT.values() if item.get("status") == "jalan")
        if aktif >= MAX_ACTIVE_DEBATES:
            raise ValueError("Batas 3 sesi debat aktif tercapai. Tunggu sesi selesai.")
        DEBAT[debat_id] = {
            "id": debat_id, "topik": topik, "status": "jalan",
            "progres": "Memulai diskusi...", "transkrip": [], "sintesis": "",
        }
    threading.Thread(target=_jalankan, args=(debat_id, topik, peserta, ronde),
                     daemon=True, name=f"sifo-debate-{debat_id}").start()
    return debat_id


def status_debat(debat_id):
    if not isinstance(debat_id, str) or not debat_id:
        return {"status": "tidak-ada"}
    with DEBAT_LOCK:
        data = DEBAT.get(debat_id)
        if data:
            return copy.deepcopy(data)
    db = get_db()
    try:
        row = db.execute(
            "SELECT topik, peserta, transkrip, sintesis FROM debat WHERE id = ?", (debat_id,)
        ).fetchone()
    finally:
        db.close()
    if not row:
        return {"status": "tidak-ada"}
    try:
        transcript = json.loads(row[2] or "[]")
    except (TypeError, json.JSONDecodeError):
        transcript = []
    return {"status": "selesai", "topik": row[0], "transkrip": transcript,
            "sintesis": row[3] or "", "progres": "Selesai (dari arsip)."}


def _ubah_sesi(debat_id, **changes):
    with DEBAT_LOCK:
        sesi = DEBAT.get(debat_id)
        if sesi is not None:
            sesi.update(changes)
            return copy.deepcopy(sesi)
        return None


def _tambah_transkrip(debat_id, item):
    with DEBAT_LOCK:
        sesi = DEBAT.get(debat_id)
        if sesi is not None:
            sesi["transkrip"].append(item)
            return copy.deepcopy(sesi["transkrip"])
        return []


def _jalankan(debat_id, topik, peserta, ronde):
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
                _ubah_sesi(debat_id, progres=f"Ronde {ronde_i}/{ronde}: {nama} sedang berpikir...")
                resp = chat_llm(pesan, otak=_pesan_otak(p))
                teks = (resp.get("content") or "(tanpa jawaban)").strip()
                transcript = _tambah_transkrip(
                    debat_id, {"nama": nama, "ronde": ronde_i, "teks": teks}
                )
                pesan.append({"role": "assistant", "content": f"[{nama}, ronde {ronde_i}]: {teks}"})

        _ubah_sesi(debat_id, progres="Menyusun sintesis akhir...")
        pesan.append({"role": "user", "content": (
            "Rangkum keseluruhan diskusi di atas menjadi kesimpulan bersama "
            "(maksimal 150 kata): titik persetujuan, perbedaan pandangan, dan rekomendasi."
        )})
        resp = chat_llm(pesan, otak=_pesan_otak(peserta[0]))
        sintesis = (resp.get("content") or "").strip()
        transcript = status_debat(debat_id).get("transkrip", [])

        garis = [f"# Debat Multi-AI: {topik}", ""]
        for item in transcript:
            garis.extend([f"## [{item['nama']} — ronde {item['ronde']}]", item["teks"], ""])
        garis.extend(["## SINTESIS AKHIR", sintesis])

        simpan_markdown_ke_repo("debat", f"Debat: {topik[:60]}", "\n".join(garis))
        belajar_dari_interaksi(topik, sintesis, "\n".join(t["teks"] for t in transcript)[:2000])

        db = get_db()
        try:
            db.execute(
                "INSERT OR REPLACE INTO debat (id, topik, peserta, transkrip, sintesis) VALUES (?, ?, ?, ?, ?)",
                (debat_id, topik, json.dumps(peserta), json.dumps(transcript), sintesis),
            )
            db.commit()
        finally:
            db.close()
        commit_sqlite_dan_mindmap_ke_git(f"Simpan arsip debat: {debat_id}")
        _ubah_sesi(
            debat_id,
            sintesis=sintesis,
            progres="Selesai. Transkrip → Git, pembelajaran → SQLite + Mind Map.",
            status="selesai",
        )
    except Exception as exc:
        _ubah_sesi(debat_id, status="gagal", error=str(exc), progres="Debat gagal.")


def riwayat_debat(limit=10):
    db = get_db()
    rows = db.execute(
        "SELECT id, topik, created_at, LENGTH(sintesis) FROM debat ORDER BY created_at DESC LIMIT ?",
        (limit,),
    ).fetchall()
    db.close()
    return [{"id": r[0], "topik": r[1], "created_at": r[2]} for r in rows]
