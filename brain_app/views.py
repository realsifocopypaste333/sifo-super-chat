# -*- coding: utf-8 -*-
# SIFO Super Chat (proyek: ai_otak_lokal) - brain_app/views.py
# Lisensi kode teks & komentar / License for text & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen pihak ketiga mempertahankan lisensinya sendiri / Third-party components keep
# their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
import json
import os
import signal
import subprocess
import threading

from django.shortcuts import render
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .services import (
    get_db, proses_chat_ai, sinkronkan_semua_repo_git,
    simpan_markdown_ke_repo, safe_repo_name, CORE_BRAIN_REPO,
)
from .providers import daftar_provider, konfig_aktif, simpan_konfig
from .services import safe_filename
from . import skills as skill_engine
from . import media as media_engine
from . import debat as debat_engine


def index(request):
    return render(request, "brain_app/index.html")


def _bad(pesan, status=400):
    return JsonResponse({"error": pesan}, status=status)


def _json_body(request):
    try:
        data = json.loads(request.body or b"{}")
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


@require_POST
@csrf_exempt
def api_chat(request):
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    pesan = (data.get("message") or "").strip()
    if not pesan:
        return _bad("Pesan tidak boleh kosong.")
    riwayat = data.get("riwayat") if isinstance(data.get("riwayat"), list) else None
    hasil = proses_chat_ai(pesan, riwayat)
    return JsonResponse(hasil)


@require_GET
def api_peta(request):
    db = get_db()
    try:
        rows = db.execute(
            "SELECT induk, hubungan, cabang, bobot, repo FROM mind_map"
        ).fetchall()
    finally:
        db.close()

    nodes = {}
    edges = []
    for induk, hub, cabang, bobot, repo in rows:
        nodes.setdefault(induk, {
            "id": induk, "label": induk, "group": repo, "value": 12 + (bobot * 3)
        })
        nodes.setdefault(cabang, {
            "id": cabang, "label": cabang, "group": "sub", "value": 8 + (bobot * 2)
        })
        edges.append({
            "from": induk,
            "to": cabang,
            "label": hub,
            "width": min(1 + bobot, 6),
        })
    return JsonResponse({"nodes": list(nodes.values()), "edges": edges})


@require_POST
@csrf_exempt
def api_sync(request):
    try:
        hasil = sinkronkan_semua_repo_git()
    except Exception as e:
        return _bad(f"Sync gagal: {e}", status=500)
    return JsonResponse(hasil)


@require_POST
@csrf_exempt
def api_tambah(request):
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    judul = (data.get("judul") or "").strip()
    isi = (data.get("isi") or "").strip()
    if not judul or not isi:
        return _bad("Judul dan isi wajib diisi.")
    repo = safe_repo_name(data.get("repo"))
    try:
        simpan_markdown_ke_repo(repo, judul, isi)
        hasil = sinkronkan_semua_repo_git()
    except Exception as e:
        return _bad(f"Gagal menyimpan: {e}", status=500)
    return JsonResponse({"status": "ok", "repo": repo, **hasil})


@require_GET
def api_git_log(request):
    try:
        res = subprocess.run(
            ["git", "-C", CORE_BRAIN_REPO, "log", "-n", "10", "--pretty=format:%h | %ar | %s"],
            capture_output=True, text=True,
        )
        logs = res.stdout.splitlines() if res.returncode == 0 and res.stdout else ["Belum ada commit memori."]
    except Exception:
        logs = ["Git tidak tersedia."]
    return JsonResponse({"logs": logs})


@require_GET
def api_catatan(request):
    judul = (request.GET.get("judul") or "").strip()
    if not judul:
        return _bad("Parameter 'judul' wajib.")
    db = get_db()
    try:
        slug = safe_filename(judul)
        row = db.execute(
            """SELECT repo, judul, teks, skor_akses, updated_at FROM catatan
               WHERE judul = ? OR judul = ? OR judul LIKE ?
               ORDER BY (judul = ?) DESC, (judul = ?) DESC, LENGTH(judul)
               LIMIT 1""",
            (judul, slug, f"%{slug}%", judul, slug),
        ).fetchone()
    finally:
        db.close()
    if not row:
        return _bad("Catatan tidak ditemukan.", status=404)
    repo, judul_, teks, skor, updated = row
    return JsonResponse({
        "repo": repo, "judul": judul_, "teks": teks,
        "skor_akses": skor, "updated_at": updated,
    })


@csrf_exempt
def api_konfig(request):
    if request.method == "POST":
        data = _json_body(request)
        if data is None:
            return _bad("Body JSON tidak valid.")
        try:
            hasil = simpan_konfig(data.get("provider", ""), data.get("model", ""))
        except ValueError as e:
            return _bad(str(e))
        return JsonResponse({"status": "ok", **hasil})

    provider, model = konfig_aktif()
    return JsonResponse({"aktif": {"provider": provider, "model": model}, "providers": daftar_provider()})


# ===================== SKILLS & ORKESTRASI =====================

@require_GET
def api_skill(request):
    return JsonResponse({
        "skills": skill_engine.daftar_skill(),
        "tipe": list(skill_engine.SKILL_TYPES),
        "cli_mode": skill_engine.CLI_MODE,
    })


@require_POST
@csrf_exempt
def api_skill_simpan(request):
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    try:
        slug = skill_engine.simpan_skill(
            data.get("nama", ""), data.get("tipe", ""),
            data.get("deskripsi", ""), data.get("definisi", ""),
        )
    except ValueError as e:
        return _bad(str(e))
    return JsonResponse({"status": "ok", "nama": slug})


@require_POST
@csrf_exempt
def api_skill_hapus(request):
    data = _json_body(request)
    if data is None or not (data.get("nama") or "").strip():
        return _bad("Nama skill wajib diisi.")
    skill_engine.hapus_skill(data["nama"])
    return JsonResponse({"status": "ok"})


@require_POST
@csrf_exempt
def api_skill_run(request):
    data = _json_body(request)
    if data is None or not (data.get("nama") or "").strip():
        return _bad("Nama skill wajib diisi.")
    hasil = skill_engine.jalankan_skill(data["nama"], data.get("input", ""))
    return JsonResponse(hasil)


@require_POST
@csrf_exempt
def api_skill_sync(request):
    total = skill_engine.sinkronkan_skills_dari_git()
    return JsonResponse({"status": "ok", "total": total})


@require_GET
def api_skill_log(request):
    return JsonResponse({"runs": skill_engine.riwayat_run(request.GET.get("nama"))})


@require_POST
@csrf_exempt
def api_skill_contoh(request):
    total = skill_engine.buat_skill_contoh()
    return JsonResponse({"status": "ok", "total": total})


# ===================== DEBAT MULTI-AI =====================

@require_GET
def api_debat_otak(request):
    return JsonResponse({"otak": debat_engine.daftar_otak_tersedia()})


@require_POST
@csrf_exempt
def api_debat_mulai(request):
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    peserta = data.get("peserta")
    if not isinstance(peserta, list):
        return _bad("'peserta' harus berupa array 'provider::model'.")
    try:
        debat_id = debat_engine.mulai_debat(data.get("topik", ""), peserta, data.get("ronde", 2))
    except ValueError as e:
        return _bad(str(e))
    return JsonResponse({"status": "mulai", "id": debat_id})


@require_GET
def api_debat_status(request):
    return JsonResponse(debat_engine.status_debat(request.GET.get("id", "")))


@require_GET
def api_debat_riwayat(request):
    return JsonResponse({"debat": debat_engine.riwayat_debat()})


# ===================== KARAOKE TTS =====================

@require_POST
@csrf_exempt
def api_suara_karaoke(request):
    data = _json_body(request)
    if data is None or not (data.get("teks") or "").strip():
        return _bad("Teks wajib diisi.")
    try:
        wav, timeline = media_engine.karaoke_wav(data["teks"], data.get("bahasa", "id"))
    except RuntimeError as e:
        return _bad(str(e), status=503)
    except ValueError as e:
        return _bad(str(e))
    import base64
    return JsonResponse({
        "audio_b64": base64.b64encode(wav).decode(),
        "timeline": timeline,
        "durasi": timeline[-1]["selesai"] if timeline else 0,
    })


# ===================== TERMINAL CLI =====================

@require_POST
@csrf_exempt
def api_cli(request):
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    return JsonResponse(skill_engine.jalankan_cli(data.get("perintah", "")))


# ===================== BERKAS =====================

@require_GET
def api_file(request):
    return JsonResponse({"files": media_engine.daftar_file()})


@require_POST
@csrf_exempt
def api_file_upload(request):
    berkas = request.FILES.get("file")
    if not berkas:
        return _bad("Tidak ada berkas yang diunggah (field 'file').")
    try:
        hasil = media_engine.simpan_file(berkas.name, berkas.read())
    except ValueError as e:
        return _bad(str(e))
    return JsonResponse({"status": "ok", **hasil})


@require_GET
def api_file_download(request):
    try:
        id_berkas = int(request.GET.get("id", "0"))
    except ValueError:
        return _bad("ID tidak valid.")
    hasil = media_engine.baca_file(id_berkas)
    if not hasil:
        return _bad("Berkas tidak ditemukan.", status=404)
    nama, konten = hasil
    resp = HttpResponse(konten, content_type="application/octet-stream")
    resp["Content-Disposition"] = f'attachment; filename="{nama}"'
    return resp


@require_GET
def api_file_preview(request):
    try:
        id_berkas = int(request.GET.get("id", "0"))
    except ValueError:
        return _bad("ID tidak valid.")
    hasil = media_engine.baca_file_sebagai_teks(id_berkas)
    if not hasil:
        return _bad("Berkas tidak ditemukan.", status=404)
    return JsonResponse({"nama": hasil[0], "teks": hasil[1]})


@require_POST
@csrf_exempt
def api_file_hapus(request):
    data = _json_body(request)
    if data is None or not str(data.get("id", "")).strip().isdigit():
        return _bad("ID berkas wajib diisi.")
    ok = media_engine.hapus_file(int(data["id"]))
    return JsonResponse({"status": "ok" if ok else "tidak-ada"})


# ===================== SUARA (STT/TTS OFFLINE) =====================

@require_GET
def api_suara_status(request):
    return JsonResponse(media_engine.status_suara())


@require_POST
@csrf_exempt
def api_suara_tts(request):
    data = _json_body(request)
    if data is None or not (data.get("teks") or "").strip():
        return _bad("Teks wajib diisi.")
    try:
        wav = media_engine.tts_ke_wav(data["teks"], data.get("bahasa", "id"))
    except RuntimeError as e:
        return _bad(str(e), status=503)
    except ValueError as e:
        return _bad(str(e))
    resp = HttpResponse(wav, content_type="audio/wav")
    resp["Content-Disposition"] = 'inline; filename="tts.wav"'
    return resp


@require_POST
@csrf_exempt
def api_suara_stt(request):
    audio = request.FILES.get("audio")
    if not audio:
        return _bad("Tidak ada audio yang diunggah (field 'audio').")
    try:
        hasil = media_engine.stt_dari_audio(audio.read(), request.POST.get("bahasa", "id"))
    except RuntimeError as e:
        return _bad(str(e), status=503)
    except ValueError as e:
        return _bad(str(e))
    return JsonResponse(hasil)


@csrf_exempt
@require_POST
def api_shutdown(request):
    """(bilingual) Matikan semua layanan SIFO lewat sifo-ctl.sh stop.
    Hanya aktif jika env SIFO_ALLOW_SHUTDOWN=1 (di-set oleh sifo-ctl.sh
    dan unit systemd). / Shut down all SIFO services via sifo-ctl.sh stop.
    Only active when env SIFO_ALLOW_SHUTDOWN=1 (set by sifo-ctl.sh and
    the systemd unit)."""
    if os.environ.get("SIFO_ALLOW_SHUTDOWN") != "1":
        return JsonResponse(
            {
                "ok": False,
                "detail": "Dinonaktifkan. Matikan via: bash sifo-ctl.sh stop (atau systemd). / "
                          "Disabled. Stop via: bash sifo-ctl.sh stop (or systemd).",
            },
            status=403,
        )
    ctl = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sifo-ctl.sh"
    )
    try:
        subprocess.run(["bash", ctl, "stop"], capture_output=True, timeout=60)
    except Exception as exc:
        return JsonResponse(
            {
                "ok": False,
                "detail": "Gagal menjalankan sifo-ctl.sh stop: {} / "
                          "Failed to run sifo-ctl.sh stop: {}".format(exc),
            },
            status=500,
        )

    def _matikan():
        try:
            os.kill(os.getpid(), signal.SIGTERM)
        except Exception:
            os._exit(0)

    threading.Timer(1.0, _matikan).start()
    threading.Timer(3.0, os._exit, args=(0,)).start()
    return JsonResponse(
        {
            "ok": True,
            "detail": "Semua layanan SIFO dimatikan. Sampai jumpa! / "
                      "All SIFO services stopped. See you!",
        }
    )


@require_GET
def api_stats(request):
    db = get_db()
    try:
        catatan = db.execute("SELECT COUNT(*) FROM catatan").fetchone()[0]
        relasi = db.execute("SELECT COUNT(*) FROM mind_map").fetchone()[0]
        repos = [r[0] for r in db.execute("SELECT DISTINCT repo FROM catatan")]
    finally:
        db.close()
    return JsonResponse({"catatan": catatan, "relasi": relasi, "repos": repos})

import base64
from django.conf import settings

@require_POST
@csrf_exempt
def api_chat_upload(request):
    pesan = request.POST.get("message", "")
    berkas = request.FILES.get("file")
    if berkas:
        from .media import simpan_file
        try:
            hasil = simpan_file(berkas.name, berkas.read())
            pesan += f"\n[SYSTEM: File '{berkas.name}' berhasil diunggah ke vaults.]"
        except Exception as e:
            pesan += f"\n[SYSTEM: Gagal upload file: {e}]"
    
    riwayat = request.POST.get("riwayat")
    from .services import proses_chat_ai
    hasil = proses_chat_ai(pesan, riwayat)
    return JsonResponse(hasil)

@require_POST
@csrf_exempt
def api_suara_karaoke(request):
    data = _json_body(request)
    if not data or not (data.get("teks") or "").strip(): return _bad("Teks kosong.")
    try:
        wav_bytes, timeline = media_engine.karaoke_wav(data["teks"], data.get("bahasa", "id"))
        return JsonResponse({"audio_b64": base64.b64encode(wav_bytes).decode(), "timeline": timeline})
    except Exception as e: return _bad(str(e), status=503)

import base64, mimetypes
from django.conf import settings

@require_POST
@csrf_exempt
def api_chat_upload(request):
    pesan = request.POST.get("message", "")
    berkas = request.FILES.get("file")
    if berkas:
        from .media import simpan_file
        try:
            hasil = simpan_file(berkas.name, berkas.read())
            konteks = f"\n[SYSTEM: File '{berkas.name}' uploaded.]"
            pesan = f"{pesan} {konteks}" if pesan else konteks
        except: pass
    from .services import proses_chat_ai
    return JsonResponse(proses_chat_ai(pesan, request.POST.get("riwayat")))

@require_POST
@csrf_exempt
def api_suara_karaoke(request):
    data = _json_body(request)
    if not data: return _bad("Error")
    try:
        wav, timeline = media_engine.karaoke_wav(data["teks"], data.get("bahasa", "id"))
        return JsonResponse({"audio_b64": base64.b64encode(wav).decode(), "timeline": timeline})
    except: return _bad("TTS Error", 503)
