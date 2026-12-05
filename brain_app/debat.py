# -*- coding: utf-8 -*-
# SIFO Super Chat - persistent multi-model debate engine.
import copy
import json
import os
import threading
import uuid

from .providers import chat_llm, PROVIDERS
from .services import get_db, simpan_markdown_ke_repo, belajar_dari_interaksi, commit_sqlite_dan_mindmap_ke_git

DEBAT = {}
DEBAT_LOCK = threading.RLock()
MAX_ACTIVE_DEBATES = 3
MAX_DEBATE_PARTICIPANTS = 5
MAX_DEBATE_TOPIC_LENGTH = 4000
MAX_CONTEXT_MESSAGES = 26


def _ensure_schema(db):
    """Apply additive migrations once, without taking a write lock on every status poll."""
    additions = {
        "owner_id": "INTEGER",
        "worker_pid": "INTEGER",
        "rounds": "TEXT NOT NULL DEFAULT '2'",
        "status": "TEXT NOT NULL DEFAULT 'selesai'",
        "progres": "TEXT NOT NULL DEFAULT ''",
        "stop_requested": "INTEGER NOT NULL DEFAULT 0",
        "error": "TEXT NOT NULL DEFAULT ''",
        "knowledge_count": "INTEGER NOT NULL DEFAULT 0",
        "updated_at": "TIMESTAMP",
        "hidden": "INTEGER NOT NULL DEFAULT 0",
    }
    columns = {row[1] for row in db.execute("PRAGMA table_info(debat)").fetchall()}
    index_exists = db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='index' AND name='idx_debat_status'"
    ).fetchone()
    if set(additions).issubset(columns) and index_exists:
        return

    # Recheck under an immediate transaction so concurrent workers cannot race ALTER TABLE.
    db.execute("BEGIN IMMEDIATE")
    try:
        columns = {row[1] for row in db.execute("PRAGMA table_info(debat)").fetchall()}
        for name, definition in additions.items():
            if name not in columns:
                db.execute(f"ALTER TABLE debat ADD COLUMN {name} {definition}")
        db.execute("CREATE INDEX IF NOT EXISTS idx_debat_status ON debat(status, created_at)")
        db.commit()
    except Exception:
        db.rollback()
        raise


def _pid_alive(pid):
    if not pid:
        return False
    try:
        os.kill(int(pid), 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except (TypeError, ValueError, OSError):
        return False


def _recover_orphaned_sessions(db):
    """Release sessions left 'running' by a worker process that no longer exists."""
    rows = db.execute("SELECT id,worker_pid FROM debat WHERE status='jalan'").fetchall()
    for debate_id, worker_pid in rows:
        if not _pid_alive(worker_pid):
            db.execute(
                """UPDATE debat SET status='gagal', error='Worker debat sebelumnya berhenti atau server dimulai ulang.',
                   progres='Sesi terputus. Transkrip yang sudah tersimpan tetap dapat dibuka.',
                   updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='jalan'""",
                (debate_id,),
            )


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
            try:
                models = ollama_models()
            except Exception:
                # An offline local Ollama must not hide configured remote providers.
                continue
            for model in models:
                hasil.append(f"{pid}::{model}")
        else:
            from .providers import _api_key
            try:
                _api_key(pid)
                for model in info["models"]:
                    hasil.append(f"{pid}::{model}")
            except RuntimeError:
                continue
    return hasil


def _persist(debat_id, **changes):
    db = get_db()
    try:
        _ensure_schema(db)
        with DEBAT_LOCK:
            sesi = DEBAT.get(debat_id)
            if sesi is not None:
                sesi.update(changes)
                snapshot = copy.deepcopy(sesi)
            else:
                snapshot = None
        if snapshot is None:
            return
        db.execute(
            """UPDATE debat SET transkrip=?, sintesis=?, status=?, progres=?,
               stop_requested=MAX(stop_requested,?), error=?, knowledge_count=?, updated_at=CURRENT_TIMESTAMP
               WHERE id=?""",
            (
                json.dumps(snapshot.get("transkrip", []), ensure_ascii=False),
                snapshot.get("sintesis", ""),
                snapshot.get("status", "jalan"),
                snapshot.get("progres", ""),
                int(bool(snapshot.get("stop_requested"))),
                snapshot.get("error", ""),
                int(snapshot.get("knowledge_count", 0)),
                debat_id,
            ),
        )
        db.commit()
    finally:
        db.close()


def _read_row(row):
    try:
        transcript = json.loads(row[2] or "[]")
        if not isinstance(transcript, list):
            transcript = []
    except (TypeError, json.JSONDecodeError):
        transcript = []
    try:
        participants = json.loads(row[3] or "[]")
        if not isinstance(participants, list):
            participants = []
    except (TypeError, json.JSONDecodeError):
        participants = []
    try:
        round_no = max((int(item.get("ronde", 0)) for item in transcript if isinstance(item, dict)), default=0)
    except (TypeError, ValueError):
        round_no = 0
    return {
        "id": row[0], "topik": row[1], "peserta": participants,
        "transkrip": transcript, "sintesis": row[4] or "", "status": row[5] or "selesai",
        "progres": row[6] or "", "stop_requested": bool(row[7]),
        "error": row[8] or "", "ronde": round_no, "ronde_target": row[9] or "2",
        "knowledge_count": row[10] or 0, "created_at": row[11],
    }


def mulai_debat(topik, peserta, ronde=2, owner_id=None):
    if not isinstance(topik, str) or not topik.strip():
        raise ValueError("Topik debat wajib diisi.")
    topik = topik.strip()
    if len(topik) > MAX_DEBATE_TOPIC_LENGTH:
        raise ValueError(f"Topik debat maksimal {MAX_DEBATE_TOPIC_LENGTH} karakter.")
    if not isinstance(peserta, list) or not all(isinstance(p, str) for p in peserta):
        raise ValueError("Peserta harus berupa daftar provider::model.")
    peserta = list(dict.fromkeys(p.strip() for p in peserta))
    if not 2 <= len(peserta) <= MAX_DEBATE_PARTICIPANTS:
        raise ValueError(f"Pilih 2 sampai {MAX_DEBATE_PARTICIPANTS} model AI.")
    if any(not p or "::" not in p for p in peserta):
        raise ValueError("Format peserta harus provider::model.")
    tersedia = set(daftar_otak_tersedia())
    tidak_tersedia = [p for p in peserta if p not in tersedia]
    if tidak_tersedia:
        raise ValueError("Model tidak tersedia atau provider belum dikonfigurasi: " + ", ".join(tidak_tersedia))

    if isinstance(ronde, str) and ronde.strip().lower() in {"unlimited", "tak terbatas", "tanpa batas"}:
        target = "unlimited"
    else:
        try:
            jumlah = int(ronde)
        except (TypeError, ValueError) as exc:
            raise ValueError("Pilih 1, 2, 3 ronde atau Unlimited.") from exc
        if jumlah not in (1, 2, 3):
            raise ValueError("Jumlah ronde yang didukung adalah 1, 2, 3 atau Unlimited.")
        target = str(jumlah)

    debat_id = uuid.uuid4().hex
    sesi = {
        "id": debat_id, "topik": topik, "peserta": peserta, "status": "jalan",
        "progres": "Menyiapkan debat...", "transkrip": [], "sintesis": "",
        "stop_requested": False, "error": "", "ronde": 0,
        "ronde_target": target, "knowledge_count": 0,
    }
    db = get_db()
    try:
        _ensure_schema(db)
        db.execute("BEGIN IMMEDIATE")
        _recover_orphaned_sessions(db)
        active = db.execute("SELECT COUNT(*) FROM debat WHERE status='jalan'").fetchone()[0]
        if active >= MAX_ACTIVE_DEBATES:
            db.rollback()
            raise ValueError(f"Batas {MAX_ACTIVE_DEBATES} sesi debat aktif tercapai. Hentikan atau tunggu sesi lain.")
        db.execute(
            """INSERT INTO debat
               (id,topik,peserta,transkrip,sintesis,owner_id,worker_pid,rounds,status,progres,stop_requested,error,knowledge_count,updated_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,0,'',0,CURRENT_TIMESTAMP)""",
            (debat_id, topik, json.dumps(peserta, ensure_ascii=False), "[]", "", owner_id,
             os.getpid(), target, "jalan", sesi["progres"]),
        )
        db.commit()
    finally:
        db.close()

    with DEBAT_LOCK:
        DEBAT[debat_id] = sesi
    try:
        worker = threading.Thread(
            target=_jalankan, args=(debat_id,), daemon=True, name=f"sifo-debate-{debat_id[:12]}"
        )
        worker.start()
    except Exception:
        _persist(debat_id, status="gagal", error="Worker debat gagal dimulai.", progres="Gagal memulai worker.")
        raise
    return debat_id


def _ambil_sesi_db(debat_id, owner_id=None):
    db = get_db()
    try:
        _ensure_schema(db)
        _recover_orphaned_sessions(db)
        db.commit()
        query = """SELECT id,topik,transkrip,peserta,sintesis,status,progres,stop_requested,
                   error, rounds, knowledge_count, created_at
                   FROM debat WHERE id=?"""
        params = [debat_id]
        if owner_id is not None:
            query += " AND (owner_id=? OR owner_id IS NULL)"
            params.append(owner_id)
        row = db.execute(query, params).fetchone()
        return _read_row(row) if row else None
    finally:
        db.close()


def status_debat(debat_id, owner_id=None):
    if not isinstance(debat_id, str) or not debat_id:
        return {"status": "tidak-ada"}
    row = _ambil_sesi_db(debat_id, owner_id)
    if row is None:
        return {"status": "tidak-ada"}
    return row


def hentikan_debat(debat_id, owner_id=None):
    if not isinstance(debat_id, str) or not debat_id:
        return {"ok": False, "error": "ID debat tidak valid."}
    db = get_db()
    try:
        _ensure_schema(db)
        _recover_orphaned_sessions(db)
        db.commit()
        query = "SELECT status FROM debat WHERE id=?"
        params = [debat_id]
        if owner_id is not None:
            query += " AND (owner_id=? OR owner_id IS NULL)"
            params.append(owner_id)
        row = db.execute(query, params).fetchone()
        if not row:
            return {"ok": False, "error": "Sesi debat tidak ditemukan."}
        if row[0] != "jalan":
            return {"ok": False, "error": "Debat sudah tidak berjalan."}
        db.execute(
            "UPDATE debat SET stop_requested=1, progres='Permintaan berhenti diterima; menunggu model yang sedang menjawab...', updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (debat_id,),
        )
        db.commit()
    finally:
        db.close()
    with DEBAT_LOCK:
        sesi = DEBAT.get(debat_id)
        if sesi:
            sesi["stop_requested"] = True
            sesi["progres"] = "Permintaan berhenti diterima; menunggu model yang sedang menjawab..."
    return {"ok": True, "status": "menghentikan", "detail": "Permintaan berhenti diterima. Respons model yang sedang berlangsung akan diselesaikan dahulu."}


def _stop_diminta(debat_id):
    db = get_db()
    try:
        row = db.execute("SELECT stop_requested FROM debat WHERE id=?", (debat_id,)).fetchone()
        return not row or bool(row[0])
    finally:
        db.close()


def _ubah_sesi(debat_id, **changes):
    _persist(debat_id, **changes)


def _tambah_transkrip(debat_id, item):
    with DEBAT_LOCK:
        sesi = DEBAT.get(debat_id)
        if sesi is None:
            return
        sesi["transkrip"].append(item)
        snapshot = copy.deepcopy(sesi)
    db = get_db()
    try:
        _ensure_schema(db)
        db.execute(
            """UPDATE debat SET transkrip=?, updated_at=CURRENT_TIMESTAMP WHERE id=?""",
            (json.dumps(snapshot["transkrip"], ensure_ascii=False), debat_id),
        )
        db.commit()
    finally:
        db.close()


def _pesan_konteks(pesan):
    if len(pesan) <= MAX_CONTEXT_MESSAGES + 2:
        return copy.deepcopy(pesan)
    return [pesan[0], pesan[1]] + copy.deepcopy(pesan[-MAX_CONTEXT_MESSAGES:])


def _arsipkan(debat_id, status):
    with DEBAT_LOCK:
        sesi = copy.deepcopy(DEBAT[debat_id])
    topik = sesi["topik"]
    garis = [
        f"# Debat Multi-AI: {topik}", "",
        f"- ID: {debat_id}", f"- Status: {status}",
        f"- Target ronde: {sesi['ronde_target']}", "",
    ]
    for item in sesi["transkrip"]:
        garis.extend([
            f"## {item.get('nama', 'AI')} — ronde {item.get('ronde', '?')}",
            item.get("teks", ""), "",
        ])
    garis.extend(["## SINTESIS AKHIR", sesi.get("sintesis") or "Debat dihentikan sebelum sintesis akhir.", ""])
    simpan_markdown_ke_repo("debat", f"Debat {debat_id} {topik[:45]}", "\n".join(garis))
    commit_sqlite_dan_mindmap_ke_git(f"Arsip debat {debat_id}")


def _jalankan(debat_id):
    with DEBAT_LOCK:
        initial = copy.deepcopy(DEBAT[debat_id])
    topik, peserta, target = initial["topik"], initial["peserta"], initial["ronde_target"]
    pesan = [
        {"role": "system", "content": (
            "Kamu adalah peserta debat panel multi-AI. Berbahasa Indonesia, argumentatif, "
            "jelas, berbasis alasan dan bukti yang dapat diverifikasi. Tanggapi argumen "
            "peserta sebelumnya dengan menyebut namanya. Jangan sekadar mengulang. "
            "Tema boleh dikembangkan ke subtema yang berkaitan langsung; jelaskan hubungan "
            "subtema itu dengan topik utama. Bedakan fakta, asumsi, dan opini. Jika tidak "
            "yakin, nyatakan keterbatasan. Berikan satu argumen utama, sanggahan, dan "
            "pertanyaan/titik yang perlu diuji pada giliran berikutnya."
        )},
        {"role": "user", "content": f"Topik utama debat: {topik}\nMulai debat dengan posisi dan argumen awal yang kuat."},
    ]
    round_no = 0
    failures = 0
    final_status = "selesai"
    archive_attempted = False
    try:
        while target == "unlimited" or round_no < int(target):
            if _stop_diminta(debat_id):
                final_status = "dihentikan"
                break
            round_no += 1
            _ubah_sesi(debat_id, ronde=round_no, progres=f"Ronde {round_no}" + ("/∞" if target == "unlimited" else f"/{target}") + " dimulai...")
            round_success = 0
            for participant_index, participant in enumerate(peserta):
                if _stop_diminta(debat_id):
                    final_status = "dihentikan"
                    break
                nama = _nama_otak(participant)
                _ubah_sesi(debat_id, progres=f"Ronde {round_no}" + ("/∞" if target == "unlimited" else f"/{target}") + f" · {nama} sedang menyusun argumen...")
                prompt_messages = _pesan_konteks(pesan)
                prompt_messages.append({"role": "user", "content": (
                    f"Giliran kamu pada ronde {round_no}. Peserta lain sudah menyampaikan argumen "
                    f"di transkrip. Tanggapi secara spesifik, lanjutkan debat, dan jangan menutup "
                    f"diskusi terlalu dini. Topik utama: {topik}"
                )})
                try:
                    response = chat_llm(prompt_messages, otak=_pesan_otak(participant))
                    text = str((response or {}).get("content") or (response or {}).get("response") or "").strip()
                    if not text:
                        raise RuntimeError("Model mengembalikan jawaban kosong.")
                    _tambah_transkrip(debat_id, {
                        "nama": nama, "provider_model": participant, "ronde": round_no,
                        "teks": text, "status": "ok",
                    })
                    pesan.append({"role": "assistant", "content": f"[{nama}, ronde {round_no}]: {text}"})
                    round_success += 1
                except Exception as exc:
                    failures += 1
                    error_text = f"Model gagal pada ronde {round_no}: {exc}"
                    _tambah_transkrip(debat_id, {
                        "nama": nama, "provider_model": participant, "ronde": round_no,
                        "teks": error_text, "status": "gagal",
                    })
                    pesan.append({"role": "assistant", "content": f"[{nama}, ronde {round_no}]: Model ini gagal merespons; peserta lain lanjutkan."})
            if round_success == 0 and final_status != "dihentikan":
                raise RuntimeError("Semua model gagal pada ronde ini. Debat dihentikan agar tidak berulang tanpa hasil.")
            if round_success and final_status != "dihentikan":
                _ubah_sesi(debat_id, progres=f"Ronde {round_no} selesai · menyimpan pengetahuan ke basis data...")
                with DEBAT_LOCK:
                    transcript = copy.deepcopy(DEBAT[debat_id]["transkrip"])
                round_items = [item for item in transcript if item.get("ronde") == round_no and item.get("status") == "ok"]
                round_summary = "\n\n".join(f"{item['nama']}: {item['teks']}" for item in round_items)
                try:
                    learned = belajar_dari_interaksi(
                        f"Debat: {topik} (ronde {round_no})",
                        round_summary,
                        f"Debat multi-AI. Topik utama: {topik}. Ronde: {round_no}. Argumen peserta:\n{round_summary}",
                    )
                    if learned and learned.get("ok"):
                        with DEBAT_LOCK:
                            DEBAT[debat_id]["knowledge_count"] += 1
                        _persist(debat_id)
                except Exception:
                    # Knowledge extraction is best-effort; the debate transcript remains durable.
                    pass
            if final_status == "dihentikan":
                break

        if _stop_diminta(debat_id):
            final_status = "dihentikan"
        _ubah_sesi(debat_id, progres="Menyusun sintesis akhir...")
        with DEBAT_LOCK:
            transcript = copy.deepcopy(DEBAT[debat_id]["transkrip"])
        successful = [x for x in transcript if x.get("status") == "ok"]
        if successful and final_status == "dihentikan":
            synthesis = (
                "Debat dihentikan atas permintaan pengguna. Sintesis otomatis tidak dijalankan "
                "agar tidak memulai permintaan model baru setelah tombol berhenti ditekan. "
                "Seluruh argumen yang sudah selesai tersimpan pada transkrip."
            )
        elif successful:
            synthesis_prompt = [
                {"role": "system", "content": "Kamu moderator independen. Buat sintesis bahasa Indonesia yang adil, tidak mengarang fakta, menyebut kesepakatan, perbedaan, argumen terkuat, hal yang belum terbukti, dan pertanyaan lanjutan."},
                {"role": "user", "content": f"Topik: {topik}\nTranskrip:\n" + "\n\n".join(
                    f"[{x['nama']} ronde {x['ronde']}] {x['teks']}" for x in successful[-30:]
                ) + "\n\nBuat sintesis akhir yang terstruktur."},
            ]
            try:
                result = chat_llm(synthesis_prompt, otak=_pesan_otak(peserta[0]))
                synthesis = str((result or {}).get("content") or "").strip()
            except Exception as exc:
                synthesis = f"Sintesis otomatis gagal ({exc}). Kesimpulan dapat ditinjau dari transkrip lengkap."
        else:
            synthesis = "Tidak ada argumen model yang berhasil diselesaikan."
        if _stop_diminta(debat_id):
            final_status = "dihentikan"
        _ubah_sesi(debat_id, sintesis=synthesis)
        if synthesis and successful and final_status != "dihentikan":
            try:
                learned = belajar_dari_interaksi(
                    f"Kesimpulan debat: {topik}", synthesis,
                    "\n".join(x["teks"] for x in successful[-30:])[:6000],
                )
                if learned and learned.get("ok"):
                    with DEBAT_LOCK:
                        DEBAT[debat_id]["knowledge_count"] += 1
                    _persist(debat_id)
            except Exception:
                pass
        if _stop_diminta(debat_id):
            final_status = "dihentikan"
        _ubah_sesi(
            debat_id, status=final_status,
            progres=("Debat dihentikan oleh pengguna." if final_status == "dihentikan"
                     else f"Debat selesai setelah {round_no} ronde."),
            stop_requested=(final_status == "dihentikan"),
        )
        archive_attempted = True
        _arsipkan(debat_id, final_status)
    except Exception as exc:
        _ubah_sesi(
            debat_id, status="gagal", error=str(exc),
            progres="Debat gagal. Transkrip yang sudah tersimpan tetap tersedia.",
        )
        if not archive_attempted:
            archive_attempted = True
            try:
                _arsipkan(debat_id, "gagal")
            except Exception:
                pass


def riwayat_debat(limit=20, owner_id=None):
    db = get_db()
    try:
        _ensure_schema(db)
        _recover_orphaned_sessions(db)
        db.commit()
        query = """SELECT id,topik,created_at,status,rounds,knowledge_count,transkrip
                   FROM debat WHERE COALESCE(hidden,0)=0"""
        params = []
        if owner_id is not None:
            query += " AND (owner_id=? OR owner_id IS NULL)"
            params.append(owner_id)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(max(1, min(int(limit), 100)))
        rows = db.execute(query, params).fetchall()
        history = []
        for row in rows:
            try:
                transcript = json.loads(row[6] or "[]")
                round_no = max((int(item.get("ronde", 0)) for item in transcript if isinstance(item, dict)), default=0)
            except (TypeError, ValueError, json.JSONDecodeError):
                round_no = 0
            history.append({
                "id": row[0], "topik": row[1], "created_at": row[2],
                "status": row[3], "ronde_target": row[4],
                "knowledge_count": row[5], "ronde": round_no,
            })
        return history
    finally:
        db.close()

 
def sembunyikan_riwayat_debat(debat_id, owner_id=None):
    """Hide one history entry without deleting its transcript or learned knowledge."""
    if not isinstance(debat_id, str) or not debat_id.strip():
        return {"ok": False, "error": "ID debat tidak valid."}
    db = get_db()
    try:
        _ensure_schema(db)
        query = "UPDATE debat SET hidden=1, updated_at=CURRENT_TIMESTAMP WHERE id=? AND COALESCE(hidden,0)=0"
        params = [debat_id.strip()]
        if owner_id is not None:
            query += " AND (owner_id=? OR owner_id IS NULL)"
            params.append(owner_id)
        cur = db.execute(query, params)
        db.commit()
        if cur.rowcount == 0:
            return {"ok": False, "error": "Riwayat debat tidak ditemukan."}
        return {"ok": True, "hidden": debat_id}
    finally:
        db.close()


def sembunyikan_semua_riwayat_debat(owner_id=None):
    """Hide history rows only; preserve debate rows, transcripts, and knowledge tables."""
    db = get_db()
    try:
        _ensure_schema(db)
        query = "UPDATE debat SET hidden=1, updated_at=CURRENT_TIMESTAMP WHERE COALESCE(hidden,0)=0"
        params = []
        if owner_id is not None:
            query += " AND (owner_id=? OR owner_id IS NULL)"
            params.append(owner_id)
        cur = db.execute(query, params)
        db.commit()
        return {"ok": True, "hidden_count": cur.rowcount}
    finally:
        db.close()
