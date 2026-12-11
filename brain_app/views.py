# -*- coding: utf-8 -*-
# SIFO Super Chat (proyek: ai_otak_lokal) - brain_app/views.py
# Lisensi kode teks & komentar / License for text & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen pihak ketiga mempertahankan lisensinya sendiri / Third-party components keep
# their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
import ipaddress
import json
import logging
import uuid
import os
import signal
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from functools import wraps
from urllib.parse import urlsplit

from django.shortcuts import render
from django.http import HttpResponse, HttpResponseRedirect, JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from django.views.decorators.clickjacking import xframe_options_exempt
from django.utils.http import content_disposition_header

from .services import (
    get_db, proses_chat_ai, sinkronkan_semua_repo_git,
    simpan_markdown_ke_repo, safe_repo_name, CORE_BRAIN_REPO,
)
from .providers import (daftar_provider, konfig_aktif, simpan_konfig, simpan_custom_provider, discover_custom_provider_models, discover_openrouter_models, _detect_openrouter_funding_tier, auto_configure_custom_provider, status_custom_provider, uji_custom_provider, uji_custom_provider_config, daftar_custom_profiles, tambah_custom_profile, aktifkan_custom_profile, hapus_custom_profile, verifikasi_custom_profile, verifikasi_semua_custom_profiles, uji_akses_model_custom_profile, set_custom_profile_tier, edit_custom_profile, force_ollama_vulkan, provider_uses_local_ollama, ollama_request_scope, cancel_ollama_request, OllamaRequestCancelled)
from .services import safe_filename, _public_biography_subject
from .article_pack import pack_article, unpack_article, pack_job_payload, unpack_job_payload
from .git_orchestration import store_article_pack, load_article_pack
from . import skills as skill_engine
from . import opencode_skills as opencode_skill_engine
from . import media as media_engine
from . import debat as debat_engine
from . import ollama_manager
from .model_discovery import search_models

logger = logging.getLogger(__name__)


def _is_local_sifo_client(request):
    """Allow passwordless access only through a loopback client using a loopback host."""
    raw_host = request.META.get("HTTP_HOST") or ""
    try:
        host = urlsplit("//" + raw_host).hostname
        peer = ipaddress.ip_address((request.META.get("REMOTE_ADDR") or "").split("%", 1)[0])
    except ValueError:
        return False
    if (host or "").lower().rstrip(".") not in {"localhost", "127.0.0.1", "::1"}:
        return False
    if not (getattr(peer, "ipv4_mapped", None) or peer).is_loopback:
        return False

    # frontend/server.mjs overwrites this header with the accepted TCP peer address.
    # Django trusts it only when its own upstream peer is loopback, so LAN clients
    # cannot forge it by connecting directly to the backend.
    proxy_client = request.META.get("HTTP_X_SIFO_CLIENT_ADDRESS")
    if proxy_client is None:
        return True
    try:
        client = ipaddress.ip_address(proxy_client.strip().split("%", 1)[0])
    except ValueError:
        return False
    return (getattr(client, "ipv4_mapped", None) or client).is_loopback


def _can_manage_provider_credentials(request):
    """Allow provider-key management to staff or a verified local SIFO client."""
    user = getattr(request, "user", None)
    return bool((user and user.is_authenticated and user.is_staff) or _is_local_sifo_client(request))


@ensure_csrf_cookie
def index(request):
    user = getattr(request, "user", None)
    if not _is_local_sifo_client(request) and not (user and user.is_authenticated):
        return HttpResponseRedirect("/accounts/login/?next=/")
    return render(request, "brain_app/index.html", {
        "is_staff": bool(user and user.is_authenticated and user.is_staff),
        "can_manage_provider_keys": _can_manage_provider_credentials(request),
    })


def _bad(pesan, status=400):
    return JsonResponse({"error": pesan}, status=status)


def _json_body(request):
    try:
        data = json.loads(request.body or b"{}")
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


def _authenticated_api_required(view):
    """Require login for remote clients; loopback SIFO access is intentionally passwordless."""
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        user = getattr(request, "user", None)
        if not (user and user.is_authenticated) and not _is_local_sifo_client(request):
            return _bad("Login diperlukan untuk menggunakan SIFO.", status=401)
        return view(request, *args, **kwargs)
    return wrapped




def _chat_owner_id(request):
    """Resolve chat ownership without hiding a single-account legacy archive.

    The local React/Django workspace permits passwordless loopback access. Older
    sessions may still belong to the one Django account used before local access
    was enabled. When there is exactly one non-local owner, reuse that owner for
    the local workspace and fold only reserved owner-0 sessions into it. Never
    merge or expose histories when multiple account owners exist.
    """
    user = getattr(request, "user", None)
    owner_id = (
        getattr(user, "pk", None) or getattr(user, "id", None)
        if user and getattr(user, "is_authenticated", False) else None
    )
    if owner_id is not None:
        return int(owner_id)
    if not _is_local_sifo_client(request):
        raise PermissionError("Login diperlukan untuk mengakses riwayat chat.")

    db = get_db()
    try:
        legacy_owners = [
            int(row[0]) for row in db.execute(
                "SELECT DISTINCT owner_id FROM chat_sessions WHERE owner_id<>0 ORDER BY owner_id"
            ).fetchall()
        ]
        if len(legacy_owners) == 1:
            # Owner 0 is reserved exclusively for anonymous local sessions created
            # by SIFO. Reassigning these records is safe only when one legacy
            # account exists; conversations owned by actual users are untouched.
            legacy_owner = legacy_owners[0]
            db.execute(
                "UPDATE chat_sessions SET owner_id=? WHERE owner_id=0",
                (legacy_owner,),
            )
            db.commit()
            return legacy_owner
        return 0
    finally:
        db.close()



# Long-form biography requests run as durable background jobs. The browser only
# polls a short status endpoint; a dropped HTTP connection does not stop inference.
_ARTICLE_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="sifo-article")
_ARTICLE_ACTIVE_JOBS = set()
_ARTICLE_ACTIVE_LOCK = threading.Lock()


def _run_article_generation_job(job_id, payload):
    owner_id = int(payload["owner_id"])
    request_id = payload["request_id"]
    try:
        db = get_db()
        try:
            db.execute(
                "UPDATE chat_generation_jobs SET status='running', error='', updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (job_id,),
            )
            db.commit()
        finally:
            db.close()

        with ollama_request_scope(owner_id, request_id):
            result = proses_chat_ai(
                payload["message"], payload.get("history", []),
                payload.get("summary_context", ""),
                int(payload.get("summary_through", 0)),
                response_language=payload.get("language", "id"),
            )
        gpu_error = _require_full_vulkan_gpu(result)
        if gpu_error is not None:
            detail = "Validasi GPU Vulkan tidak mengizinkan hasil artikel ini."
            try:
                detail = json.loads(gpu_error.content.decode("utf-8")).get("error", detail)
            except Exception:
                pass
            raise RuntimeError(detail)

        compression_state = result.pop("_compression_state", None)
        answer = result.get("jawaban") or result.get("response") or ""
        if not isinstance(answer, str):
            answer = str(answer)
        packed = pack_article(answer)
        stats = dict(result.get("compression") or {})
        stats["chat_model"] = result.get("otak")
        stats["chat_gpu"] = result.get("gpu")
        stats["article_pack"] = {
            "codec": packed["codec"],
            "raw_size": packed["raw_size"],
            "compressed_size": packed["compressed_size"],
            "chunk_count": packed["chunk_count"],
            "sha256": packed["sha256"],
        }
        saved_summary = compression_state["summary"] if compression_state else payload.get("summary_context", "")
        saved_through = compression_state["through_message_id"] if compression_state else payload.get("summary_through", 0)

        # Store packed chunks in the existing SQLite-Git orchestration vault.
        store_article_pack(job_id, packed, project="sifo-super-chat",
                           title=str(payload.get("message") or "Artikel")[:300])

        db = get_db()
        try:
            db.execute(
                "UPDATE chat_messages SET content=? WHERE id=? AND conversation_id=? AND role='assistant'",
                (answer, int(payload["assistant_message_id"]), payload["conversation_id"]),
            )
            db.execute(
                """INSERT INTO chat_context_state(
                       conversation_id, summary, through_message_id, last_stats_json
                   ) VALUES(?,?,?,?)
                   ON CONFLICT(conversation_id) DO UPDATE SET
                       summary=excluded.summary,
                       through_message_id=excluded.through_message_id,
                       last_stats_json=excluded.last_stats_json,
                       updated_at=CURRENT_TIMESTAMP""",
                (
                    payload["conversation_id"], saved_summary or "", saved_through or 0,
                    json.dumps(stats, ensure_ascii=False, separators=(",", ":")),
                ),
            )
            db.execute(
                "UPDATE chat_sessions SET updated_at=CURRENT_TIMESTAMP WHERE id=? AND owner_id=?",
                (payload["conversation_id"], owner_id),
            )
            db.execute(
                """UPDATE chat_generation_jobs SET status='completed', word_count=?,
                       section_count=?, article_sha256=?, stats_json=?, error='',
                       updated_at=CURRENT_TIMESTAMP WHERE id=? AND owner_id=?""",
                (
                    len(answer.split()), packed["chunk_count"], packed["sha256"],
                    json.dumps(stats, ensure_ascii=False, separators=(",", ":")),
                    job_id, owner_id,
                ),
            )
            db.commit()
        finally:
            db.close()
    except OllamaRequestCancelled:
        _finish_article_job_error(job_id, owner_id, "Generasi dihentikan.", cancelled=True)
    except Exception as exc:
        logger.exception("Long-form article job failed: %s", job_id)
        _finish_article_job_error(job_id, owner_id, str(exc))
    finally:
        with _ARTICLE_ACTIVE_LOCK:
            _ARTICLE_ACTIVE_JOBS.discard(job_id)


def _finish_article_job_error(job_id, owner_id, message, cancelled=False):
    db = get_db()
    try:
        row = db.execute(
            "SELECT assistant_message_id, conversation_id FROM chat_generation_jobs WHERE id=? AND owner_id=?",
            (job_id, owner_id),
        ).fetchone()
        if row:
            status_value = "cancelled" if cancelled else "failed"
            safe_message = str(message or "Generasi artikel gagal.")[:2000]
            db.execute(
                "UPDATE chat_generation_jobs SET status=?, error=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (status_value, safe_message, job_id),
            )
            db.execute(
                "UPDATE chat_messages SET content=? WHERE id=? AND conversation_id=?",
                ("Generasi artikel gagal: " + safe_message, row[0], row[1]),
            )
            db.commit()
    finally:
        db.close()


def _schedule_article_job(job_id, payload):
    with _ARTICLE_ACTIVE_LOCK:
        if job_id in _ARTICLE_ACTIVE_JOBS:
            return False
        _ARTICLE_ACTIVE_JOBS.add(job_id)
    claimed = False
    try:
        # The database claim is shared by all Gunicorn workers. The in-memory
        # lock alone is insufficient because each worker has its own process.
        db = get_db()
        try:
            cursor = db.execute(
                """UPDATE chat_generation_jobs
                   SET status='running', error='', updated_at=CURRENT_TIMESTAMP
                   WHERE id=? AND status='queued'""",
                (job_id,),
            )
            db.commit()
            claimed = cursor.rowcount == 1
        finally:
            db.close()
        if not claimed:
            with _ARTICLE_ACTIVE_LOCK:
                _ARTICLE_ACTIVE_JOBS.discard(job_id)
            return False
        _ARTICLE_EXECUTOR.submit(_run_article_generation_job, job_id, payload)
    except Exception:
        if claimed:
            db = get_db()
            try:
                db.execute(
                    """UPDATE chat_generation_jobs SET status='queued',
                           updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='running'""",
                    (job_id,),
                )
                db.commit()
            finally:
                db.close()
        with _ARTICLE_ACTIVE_LOCK:
            _ARTICLE_ACTIVE_JOBS.discard(job_id)
        raise
    return True


@require_GET
@_authenticated_api_required
def api_chat_job_lookup(request, request_id):
    owner_id = _chat_owner_id(request)
    db = get_db()
    try:
        row = db.execute(
            """SELECT id, status, conversation_id FROM chat_generation_jobs
               WHERE request_id=? AND owner_id=?""",
            (request_id, owner_id),
        ).fetchone()
    finally:
        db.close()
    if not row:
        return _bad("Pekerjaan artikel belum ditemukan.", status=404)
    return JsonResponse({
        "async_job": True, "job_id": row[0], "status": row[1],
        "conversation_id": row[2],
    })


@require_GET
@_authenticated_api_required
def api_chat_job_status(request, job_id):
    owner_id = _chat_owner_id(request)
    db = get_db()
    try:
        # Do not let every Gunicorn worker enqueue the same running job.
        # A stale running job is recoverable after a full day without heartbeat;
        # active long-form generation is never duplicated by ordinary polling.
        db.execute(
            """UPDATE chat_generation_jobs
               SET status='queued', updated_at=CURRENT_TIMESTAMP
               WHERE id=? AND owner_id=? AND status='running'
                 AND updated_at < datetime('now', '-24 hours')""",
            (job_id, owner_id),
        )
        row = db.execute(
            """SELECT status, payload, error, word_count, section_count,
                      article_sha256, stats_json, conversation_id
               FROM chat_generation_jobs WHERE id=? AND owner_id=?""",
            (job_id, owner_id),
        ).fetchone()
        if not row:
            return _bad("Pekerjaan artikel tidak ditemukan.", status=404)
        status_value, payload_blob, error, word_count, section_count, digest, stats_json, conversation_id = row
        if status_value in {"queued", "running"}:
            try:
                payload = unpack_job_payload(payload_blob)
            except Exception:
                return _bad("Data pemulihan pekerjaan artikel rusak.", status=500)
            if status_value == "queued":
                _schedule_article_job(job_id, payload)
            return JsonResponse({
                "status": status_value, "job_id": job_id,
                "conversation_id": conversation_id,
                "message": "AI sedang meneliti dan menyusun artikel lengkap.",
            })
        if status_value != "completed":
            return JsonResponse({
                "status": status_value, "job_id": job_id,
                "conversation_id": conversation_id,
                "error": error or "Generasi artikel tidak selesai.",
            }, status=409)
    finally:
        db.close()

    try:
        orchestration_pack = load_article_pack(job_id)
        packed_chunks = orchestration_pack["chunks"]
        answer = unpack_article(packed_chunks, digest or orchestration_pack["sha256"])
    except Exception as orchestration_exc:
        # Backward compatibility: read packs created before the SQLite-Git
        # integration from the legacy application database without deleting them.
        legacy_db = get_db()
        try:
            legacy_chunks = legacy_db.execute(
                """SELECT sequence, heading, codec, raw_size, compressed, sha256
                   FROM article_pack_chunks WHERE job_id=? ORDER BY sequence""",
                (job_id,),
            ).fetchall()
        finally:
            legacy_db.close()
        if not legacy_chunks:
            logger.exception("Article pack unavailable in orchestration and legacy stores: %s", job_id)
            return _bad("Paket artikel tidak ditemukan di SQLite-Git maupun penyimpanan lama: "
                        + str(orchestration_exc), status=500)
        packed_chunks = [{
            "sequence": item[0], "heading": item[1], "codec": item[2],
            "raw_size": item[3], "compressed": item[4], "sha256": item[5],
        } for item in legacy_chunks]
        try:
            answer = unpack_article(packed_chunks, digest)
        except Exception as exc:
            logger.exception("Legacy article pack integrity check failed: %s", job_id)
            return _bad("Paket artikel lama gagal diverifikasi: " + str(exc), status=500)
    try:
        stats = json.loads(stats_json or "{}")
    except (TypeError, ValueError):
        stats = {}
    return JsonResponse({
        "status": "completed", "job_id": job_id,
        "conversation_id": conversation_id,
        "jawaban": answer,
        "word_count": word_count, "section_count": section_count,
        "compression": stats,
    })

def _staff_api_required(view):
    """Require a logged-in Django staff account for privileged API actions."""
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        user = getattr(request, "user", None)
        if not (user and user.is_authenticated):
            return _bad("Login diperlukan.", status=401)
        if not user.is_staff:
            return _bad("Fitur ini khusus administrator SIFO.", status=403)
        return view(request, *args, **kwargs)
    return wrapped

def _provider_management_api_required(view):
    """Allow staff remotely and the already-validated loopback SIFO session locally."""
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not _can_manage_provider_credentials(request):
            user = getattr(request, "user", None)
            if user and user.is_authenticated:
                return _bad("Pengelolaan API key hanya untuk administrator SIFO.", status=403)
            return _bad("Login diperlukan untuk mengelola API key dari klien jarak jauh.", status=401)
        return view(request, *args, **kwargs)
    return wrapped


@require_GET
@_authenticated_api_required
def api_chat_history(request):
    """Daftar percakapan untuk akun login atau pemilik sesi lokal loopback."""
    owner_id = _chat_owner_id(request)
    db = get_db()
    try:
        rows = db.execute(
            """SELECT s.id, s.title, s.created_at, s.updated_at,
                      (SELECT content FROM chat_messages m
                       WHERE m.conversation_id=s.id ORDER BY m.id DESC LIMIT 1) AS preview,
                      (SELECT COUNT(*) FROM chat_messages m
                       WHERE m.conversation_id=s.id) AS message_count
               FROM chat_sessions s WHERE s.owner_id=?
               ORDER BY s.updated_at DESC, s.created_at DESC""",
            (owner_id,),
        ).fetchall()
    finally:
        db.close()
    return JsonResponse({"conversations": [
        {"id": r[0], "title": r[1], "created_at": r[2], "updated_at": r[3],
         "preview": r[4] or "", "message_count": r[5]} for r in rows
    ]})


@require_GET
@_authenticated_api_required
def api_chat_conversation_detail(request, conversation_id):
    owner_id = _chat_owner_id(request)
    db = get_db()
    try:
        session = db.execute(
            "SELECT id, title FROM chat_sessions WHERE id=? AND owner_id=?",
            (conversation_id, owner_id),
        ).fetchone()
        if not session:
            return _bad("Percakapan tidak ditemukan.", status=404)
        rows = db.execute(
            """SELECT role, content, attachment_name, created_at
               FROM chat_messages WHERE conversation_id=? ORDER BY id""",
            (conversation_id,),
        ).fetchall()
        state = db.execute(
            "SELECT last_stats_json FROM chat_context_state WHERE conversation_id=?",
            (conversation_id,),
        ).fetchone()
    finally:
        db.close()
    try:
        compression_stats = json.loads(state[0] or "{}") if state else None
        if not isinstance(compression_stats, dict):
            compression_stats = None
    except (TypeError, ValueError, json.JSONDecodeError):
        compression_stats = None
    return JsonResponse({
        "id": session[0], "title": session[1],
        "messages": [{"role": r[0], "content": r[1],
                      "attachment_name": r[2], "created_at": r[3]} for r in rows],
        "compression": compression_stats,
    })


@require_http_methods(["DELETE"])
@_authenticated_api_required
def api_chat_conversation_delete(request, conversation_id):
    """Hapus hanya sesi dan pesan chat; tabel Knowledge Base tidak disentuh."""
    owner_id = _chat_owner_id(request)
    db = get_db()
    try:
        cur = db.execute(
            "DELETE FROM chat_sessions WHERE id=? AND owner_id=?",
            (conversation_id, owner_id),
        )
        if cur.rowcount == 0:
            db.rollback()
            return _bad("Percakapan tidak ditemukan.", status=404)
        db.execute("DELETE FROM chat_messages WHERE conversation_id=?", (conversation_id,))
        db.commit()
    finally:
        db.close()
    return JsonResponse({"status": "ok", "deleted": conversation_id,
                         "knowledge_base_untouched": True})


def _require_full_vulkan_gpu(result):
    # Only local Ollama inference is subject to local Vulkan/VRAM verification.
    # Cloud and custom providers stay available and are not falsely reported as CPU.
    provider, _model = konfig_aktif()
    if not force_ollama_vulkan() or not provider_uses_local_ollama(provider):
        return None
    # The service checks the active chat model immediately after inference,
    # before self-learning can load a different Ollama model.
    gpu = result.get("gpu")
    if not isinstance(gpu, dict) or not gpu.get("full_gpu"):
        percent = gpu.get("gpu_percent", 0) if isinstance(gpu, dict) else 0
        return _bad(
            "Mode Vulkan wajib aktif, tetapi model chat tidak terbukti 100% di VRAM "
            f"(GPU {percent}%). Chat diblokir agar tidak diam-diam berjalan di CPU. "
            "Gunakan model/kuantisasi lebih kecil atau sediakan VRAM yang cukup.",
            status=503,
        )
    return None


@require_POST
@_authenticated_api_required
def api_chat(request):
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    pesan = data.get("message")
    if not isinstance(pesan, str) or not pesan.strip():
        return _bad("Pesan tidak boleh kosong.")
    pesan = pesan.strip()
    if len(pesan) > 20000:
        return _bad("Pesan terlalu panjang (maksimum 20.000 karakter).", status=413)
    riwayat = data.get("riwayat", [])
    if not isinstance(riwayat, list):
        return _bad("Riwayat chat harus berupa array.")
    riwayat = [m for m in riwayat[-6:] if isinstance(m, dict)
               and m.get("role") in {"user", "assistant"}
               and isinstance(m.get("content"), str) and m.get("content")][:6]
    try:
        hasil = proses_chat_ai(pesan, riwayat, response_language=data.get("language", "id"))
    except Exception as exc:
        return _bad(f"Chat gagal diproses: {exc}", status=502)
    gpu_error = _require_full_vulkan_gpu(hasil)
    if gpu_error is not None:
        return gpu_error
    hasil.pop("_compression_state", None)
    return JsonResponse(hasil)


@require_GET
@_authenticated_api_required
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


@_staff_api_required
@_authenticated_api_required
@require_POST
def api_sync(request):
    try:
        hasil = sinkronkan_semua_repo_git()
        hasil["skills_synced"] = skill_engine.sinkronkan_skills_dari_git()
        hasil["files_synced"] = media_engine.sinkronkan_berkas_dari_git()
        from .services import commit_sqlite_dan_mindmap_ke_git
        hasil["final_snapshot_committed"] = commit_sqlite_dan_mindmap_ke_git(
            "Reconcile all Git vaults into SQLite"
        )
    except Exception as e:
        return _bad(f"Sync gagal: {e}", status=500)
    return JsonResponse(hasil)


@_staff_api_required
@_authenticated_api_required
@require_POST
def api_tambah(request):
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    judul = data.get("judul")
    isi = data.get("isi")
    if not isinstance(judul, str) or not isinstance(isi, str) or not judul.strip() or not isi.strip():
        return _bad("Judul dan isi wajib diisi.")
    judul, isi = judul.strip(), isi.strip()
    if len(judul) > 120 or len(isi) > 100000:
        return _bad("Judul maksimal 120 karakter dan isi maksimal 100.000 karakter.", status=413)
    repo = safe_repo_name(data.get("repo"))
    try:
        simpan_markdown_ke_repo(repo, judul, isi)
        hasil = sinkronkan_semua_repo_git()
    except Exception as e:
        return _bad(f"Gagal menyimpan: {e}", status=500)
    return JsonResponse({"status": "ok", "repo": repo, **hasil})


@require_GET
@_authenticated_api_required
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
@_authenticated_api_required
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


@require_http_methods(["GET", "POST"])
@_authenticated_api_required
def api_konfig(request):
    if request.method == "POST":
        if not request.user.is_staff:
            return _bad("Mengubah konfigurasi provider hanya untuk administrator.", status=403)
        data = _json_body(request)
        if data is None:
            return _bad("Body JSON tidak valid.")
        try:
            if data.get("provider") == "custom_openai":
                hasil = simpan_custom_provider(
                    data.get("label", ""), data.get("base_url", ""),
                    data.get("model", ""), data.get("api_key"),
                    models=data.get("models") if isinstance(data.get("models"), list) else None,
                )
                # Saving an endpoint must not switch away from the default local Ollama/LiteLLM route.
            else:
                hasil = simpan_konfig(data.get("provider", ""), data.get("model", ""))
        except ValueError as e:
            return _bad(str(e))
        except RuntimeError as e:
            return _bad(str(e), status=503)
        return JsonResponse({"status": "ok", **hasil})

    provider, model = konfig_aktif()
    return JsonResponse({"aktif": {"provider": provider, "model": model}, "providers": daftar_provider(), "custom": status_custom_provider()})


@_authenticated_api_required
@require_http_methods(["GET", "POST"])
def api_provider_profiles(request):
    """List saved profiles for signed-in users; credential management remains admin-only."""
    if request.method == "GET":
        return JsonResponse({"profiles": daftar_custom_profiles()})
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    action = data.get("action", "add")
    # Activating an existing, verified profile is a chat action. Adding,
    # verifying, changing tiers, and deleting credentials remain staff-only.
    if action != "activate" and not _can_manage_provider_credentials(request):
        return _bad("Pengelolaan API key hanya tersedia untuk administrator atau sesi lokal SIFO yang tervalidasi.", status=403)
    try:
        if action == "add":
            result = tambah_custom_profile(
                data.get("label", ""), data.get("base_url", ""), data.get("api_key", ""),
                data.get("model", ""), data.get("models") if isinstance(data.get("models"), list) else [],
                account_tier=data.get("account_tier", "auto"),
            )
        elif action == "activate":
            result = aktifkan_custom_profile(
                str(data.get("profile_id", "")),
                model=str(data.get("model", "")).strip() or None,
            )
        elif action == "verify":
            result = verifikasi_custom_profile(str(data.get("profile_id", "")))
        elif action == "probe_model":
            result = uji_akses_model_custom_profile(
                str(data.get("profile_id", "")), str(data.get("model", "")).strip()
            )
        elif action == "verify_all":
            result = verifikasi_semua_custom_profiles()
        elif action == "set_tier":
            result = set_custom_profile_tier(
                str(data.get("profile_id", "")), data.get("account_tier", "auto")
            )
        elif action == "edit":
            result = edit_custom_profile(
                str(data.get("profile_id", "")),
                label=data.get("label"),
                base_url=data.get("base_url"),
                api_key=data.get("api_key"),
                model=data.get("model"),
                account_tier=data.get("account_tier"),
            )
        elif action == "delete":
            result = hapus_custom_profile(str(data.get("profile_id", "")))
        else:
            return _bad("Aksi manager tidak dikenal.")
    except ValueError as exc:
        return _bad(str(exc))
    except RuntimeError as exc:
        return _bad(str(exc), status=503)
    return JsonResponse({"status": "ok", **result, "profiles": daftar_custom_profiles()})


@_provider_management_api_required
@require_POST
def api_provider_auto_configure(request):
    """Connect an API key, discover models, save and activate a usable model."""
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    try:
        result = auto_configure_custom_provider(
            data.get("api_key", ""), data.get("provider", ""),
            account_tier=data.get("account_tier", "auto"),
        )
    except ValueError as exc:
        return _bad(str(exc))
    except RuntimeError as exc:
        return _bad(str(exc), status=502)
    return JsonResponse({"status": "ok", **result})


@_provider_management_api_required
@require_POST
def api_provider_openrouter_models(request):
    """Return all OpenRouter models with free/paid metadata; API key is never returned."""
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    try:
        # /models is intentionally public on OpenRouter unless account-level
        # catalogue filtering is enabled. Verify this exact key first so a bad
        # key cannot be reported as successfully detected from public data.
        detected_tier, key_diagnostics = _detect_openrouter_funding_tier(data.get("api_key", ""))
        models = discover_openrouter_models(data.get("api_key", ""))
    except ValueError as exc:
        return _bad(str(exc))
    except RuntimeError as exc:
        return _bad(str(exc), status=502)
    return JsonResponse({
        "status": "ok",
        "authenticated": True,
        "account_tier": detected_tier,
        "key_diagnostics": key_diagnostics,
        "models": models,
        "total": len(models),
        "free_total": sum(1 for model in models if model.get("price_class") == "free"),
        "paid_total": sum(1 for model in models if model.get("price_class") == "paid"),
        "zero_price_total": sum(1 for model in models if model.get("price_class") == "zero_price_credit_may_be_required"),
        "unknown_price_total": sum(1 for model in models if model.get("price_class") == "unknown"),
        "source": "OpenRouter /api/v1/models",
    })


@_provider_management_api_required
@require_POST
def api_provider_discover(request):
    """Discover available models using an endpoint/key supplied by an administrator."""
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    try:
        models = discover_custom_provider_models(data.get("base_url", ""), data.get("api_key", ""))
    except ValueError as exc:
        return _bad(str(exc))
    except RuntimeError as exc:
        return _bad(str(exc), status=502)
    return JsonResponse({"status": "ok", "models": models, "total": len(models)})


@_provider_management_api_required
@require_POST
def api_provider_test(request):
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    try:
        if any(key in data for key in ("base_url", "model", "api_key")):
            result = uji_custom_provider_config(
                data.get("base_url", ""), data.get("model", ""), data.get("api_key", "")
            )
        else:
            # Backward compatibility for callers testing the saved legacy endpoint.
            result = uji_custom_provider()
        return JsonResponse(result)
    except ValueError as exc:
        return _bad(str(exc))
    except RuntimeError as exc:
        return _bad(str(exc), status=502)


@require_GET
@_authenticated_api_required
def api_models(request):
    """Daftar provider/model untuk dropdown UI."""
    provider, model = konfig_aktif()
    active = {"provider": provider, "model": model}
    if provider == "custom_openai":
        active_profile = next((item for item in daftar_custom_profiles() if item.get("active")), None)
        if active_profile:
            active["profile_id"] = active_profile["id"]
    return JsonResponse({
        "active": active,
        "providers": daftar_provider(),
    })


@require_POST
@_authenticated_api_required
def api_set_model(request):
    """Allow authenticated chat users to select an available AI model."""
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    provider = str(data.get("provider", "")).strip()
    model = str(data.get("model", "")).strip()
    if not provider or not model:
        return _bad("Provider dan model wajib diisi.")
    try:
        active = simpan_konfig(provider, model)
    except ValueError as exc:
        return _bad(str(exc))
    except RuntimeError as exc:
        return _bad(str(exc), status=503)
    return JsonResponse({"status": "ok", "active": active})


# ===================== SKILLS & ORKESTRASI =====================

@require_GET
@_authenticated_api_required
def api_skill(request):
    return JsonResponse({
        "skills": skill_engine.daftar_skill(),
        "opencode_skills": opencode_skill_engine.daftar_opencode_skills(include_hidden=True),
        "tipe": list(skill_engine.SKILL_TYPES),
        "cli_mode": skill_engine.CLI_MODE,
    })


@_staff_api_required
@_authenticated_api_required
@require_POST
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


@_staff_api_required
@_authenticated_api_required
@require_POST
def api_skill_hapus(request):
    data = _json_body(request)
    if data is None or not isinstance(data.get("nama"), str) or not data["nama"].strip():
        return _bad("Nama skill wajib diisi.")
    try:
        skill_engine.hapus_skill(data["nama"])
    except ValueError as exc:
        return _bad(str(exc))
    return JsonResponse({"status": "ok"})


@_staff_api_required
@_authenticated_api_required
@require_POST
def api_skill_run(request):
    data = _json_body(request)
    if data is None or not isinstance(data.get("nama"), str) or not data["nama"].strip():
        return _bad("Nama skill wajib diisi.")
    skill_input = data.get("input", "")
    if not isinstance(skill_input, str):
        return _bad("Input skill harus berupa teks.")
    if len(skill_input) > 20000:
        return _bad("Input skill maksimal 20.000 karakter.", status=413)
    hasil = skill_engine.jalankan_skill(data["nama"], skill_input)
    return JsonResponse(hasil)


@_staff_api_required
@_authenticated_api_required
@require_POST
def api_skill_sync(request):
    total = skill_engine.sinkronkan_skills_dari_git()
    from .services import commit_sqlite_dan_mindmap_ke_git
    snapshot = commit_sqlite_dan_mindmap_ke_git("Snapshot setelah sinkronisasi skills")
    return JsonResponse({"status": "ok", "total": total, "snapshot_committed": snapshot})


@require_GET
@_authenticated_api_required
def api_skill_log(request):
    return JsonResponse({"runs": skill_engine.riwayat_run(request.GET.get("nama"))})


@_staff_api_required
@_authenticated_api_required
@require_POST
def api_skill_contoh(request):
    total = skill_engine.buat_skill_contoh()
    return JsonResponse({"status": "ok", "total": total})


# ===================== DEBAT MULTI-AI =====================

@require_GET
@_authenticated_api_required
def api_debat_otak(request):
    from .providers import daftar_custom_profiles
    models = debat_engine.daftar_otak_tersedia()
    labels = {}
    try:
        profiles = {item["id"]: item for item in daftar_custom_profiles()}
    except Exception:
        profiles = {}
    for value in models:
        provider, model = value.split("::", 1)
        if provider.startswith("custom_profile_"):
            profile = profiles.get(provider.removeprefix("custom_profile_"), {})
            labels[value] = f"{profile.get('label', 'Custom AI')} · {model}"
        else:
            labels[value] = f"{provider} · {model}"
    return JsonResponse({"otak": models, "labels": labels})


@require_POST
@_authenticated_api_required
def api_debat_mulai(request):
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    peserta = data.get("peserta")
    if not isinstance(peserta, list):
        return _bad("'peserta' harus berupa array 'provider::model'.")
    try:
        debat_id = debat_engine.mulai_debat(
            data.get("topik", ""), peserta, data.get("ronde", 2), owner_id=request.user.id
        )
    except ValueError as e:
        return _bad(str(e))
    return JsonResponse({"status": "mulai", "id": debat_id})


@require_POST
@_authenticated_api_required
def api_debat_jeda(request):
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    result = debat_engine.jeda_debat(data.get("id", ""), owner_id=request.user.id)
    if not result.get("ok"):
        return _bad(result.get("error", "Tidak dapat menjeda sesi."), status=409)
    return JsonResponse(result)


@require_POST
@_authenticated_api_required
def api_debat_lanjutkan(request):
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    result = debat_engine.lanjutkan_debat(data.get("id", ""), owner_id=request.user.id)
    if not result.get("ok"):
        return _bad(result.get("error", "Tidak dapat melanjutkan sesi."), status=409)
    return JsonResponse(result)


@require_POST
@_authenticated_api_required
def api_debat_hentikan(request):
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    result = debat_engine.hentikan_debat(data.get("id", ""), owner_id=request.user.id)
    if not result.get("ok"):
        return _bad(result.get("error", "Tidak dapat menghentikan debat."), status=409)
    return JsonResponse(result)


@require_GET
@_authenticated_api_required
def api_debat_status(request):
    return JsonResponse(debat_engine.status_debat(
        request.GET.get("id", ""), owner_id=request.user.id
    ))


@require_GET
@_authenticated_api_required
def api_debat_riwayat(request):
    return JsonResponse({"debat": debat_engine.riwayat_debat(owner_id=request.user.id)})

 
@require_POST
@_authenticated_api_required
def api_debat_riwayat_hapus(request, debat_id):
    result = debat_engine.sembunyikan_riwayat_debat(debat_id, owner_id=request.user.id)
    if not result.get("ok"):
        return _bad(result.get("error", "Riwayat debat tidak ditemukan."), status=404)
    return JsonResponse({**result, "database_preserved": True, "knowledge_preserved": True})


@require_POST
@_authenticated_api_required
def api_debat_riwayat_hapus_semua(request):
    result = debat_engine.sembunyikan_semua_riwayat_debat(owner_id=request.user.id)
    return JsonResponse({**result, "database_preserved": True, "knowledge_preserved": True})


@_authenticated_api_required
@require_GET
def api_model_search(request):
    """Search public model catalogs; results are metadata only until user pulls."""
    source = (request.GET.get("source") or "").strip().lower()
    query = (request.GET.get("q") or "").strip()
    if len(query) < 2:
        return _bad("Masukkan minimal 2 karakter untuk pencarian.")
    try:
        results = search_models(source, query)
    except ValueError as exc:
        return _bad(str(exc))
    except Exception as exc:
        logger.warning("Model catalog search failed (%s): %s", source, exc)
        return _bad("Pencarian katalog gagal. Periksa koneksi internet atau coba lagi.", status=502)
    return JsonResponse({"source": source, "query": query, "results": results})


# ===================== OLLAMA MODEL MANAGER =====================

@_authenticated_api_required
@require_GET
def api_ollama_manager(request):
    return JsonResponse(ollama_manager.model_summary())

@_staff_api_required
@_authenticated_api_required
@require_POST
def api_ollama_pull(request):
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    try:
        result = ollama_manager.start_pull(data.get("model"))
    except ValueError as exc:
        return _bad(str(exc))
    except RuntimeError as exc:
        return _bad(str(exc), status=409)
    except Exception as exc:
        return _bad(f"Gagal memulai unduhan model: {exc}", status=502)
    return JsonResponse(result, status=202)

@_authenticated_api_required
@require_GET
def api_ollama_pull_status(request):
    return JsonResponse(ollama_manager.pull_status())

@_staff_api_required
@_authenticated_api_required
@require_POST
def api_ollama_delete(request):
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    try:
        result = ollama_manager.delete_model(data.get("model"))
    except ValueError as exc:
        return _bad(str(exc))
    except Exception as exc:
        return _bad(f"Gagal menghapus model: {exc}", status=502)
    return JsonResponse({"status": "ok", **result})

@_authenticated_api_required
@require_POST
def api_ollama_show(request):
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    try:
        result = ollama_manager.show_model(data.get("model"))
    except ValueError as exc:
        return _bad(str(exc))
    except Exception as exc:
        return _bad(f"Gagal membaca detail model: {exc}", status=502)
    return JsonResponse(result)

# ===================== VOICE PROFILE MANAGEMENT =====================

@require_GET
@_authenticated_api_required
def api_suara_voices(request):
    return JsonResponse({"voices": media_engine.daftar_voice(), "status": media_engine.status_suara()})


@require_GET
@_authenticated_api_required
def api_suara_voice_catalog(request):
    query = request.GET.get("q", "")
    language = request.GET.get("language", "")
    try:
        return JsonResponse(media_engine.katalog_voice_piper(query, language))
    except Exception as exc:
        logger.warning("Piper catalog unavailable: %s", exc.__class__.__name__)
        return _bad("Katalog Piper tidak dapat dimuat. Periksa koneksi internet server.", status=503)


@_staff_api_required
@_authenticated_api_required
@require_POST
def api_suara_voice_download(request):
    data = _json_body(request)
    if data is None or not isinstance(data.get("key"), str):
        return _bad("ID voice katalog wajib diisi.")
    try:
        voice = media_engine.unduh_voice_piper(data["key"])
    except ValueError as exc:
        return _bad(str(exc))
    except Exception as exc:
        logger.exception("Piper voice download failed")
        return _bad(f"Gagal mengunduh voice: {exc}", status=502)
    return JsonResponse({"status": "ok", "voice": voice})


@_staff_api_required
@_authenticated_api_required
@require_POST
def api_suara_voice_save(request):
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    try:
        voice = media_engine.simpan_voice_profile(data.get("label"), data.get("language"), data.get("path"))
    except ValueError as exc:
        return _bad(str(exc))
    except RuntimeError as exc:
        return _bad(str(exc), status=409)
    return JsonResponse({"status": "ok", "voice": voice})


@_staff_api_required
@_authenticated_api_required
@require_POST
def api_suara_voice_delete(request):
    data = _json_body(request)
    if data is None or not isinstance(data.get("voice_id"), str):
        return _bad("ID voice wajib diisi.")
    try:
        deleted = media_engine.hapus_voice_profile(data["voice_id"])
    except ValueError as exc:
        return _bad(str(exc))
    return JsonResponse({"status": "ok" if deleted else "not_found"})


# ===================== KARAOKE TTS =====================

@require_POST
@_authenticated_api_required
def api_suara_karaoke(request):
    data = _json_body(request)
    if data is None or not isinstance(data.get("teks"), str) or not data["teks"].strip():
        return _bad("Teks wajib diisi.")
    if len(data["teks"]) > 12000:
        return _bad("Teks karaoke maksimal 12.000 karakter.", status=413)

    engine = str(data.get("engine") or "piper").strip().lower()
    if engine not in {"piper", "espeak-ng"}:
        return _bad("Engine TTS tidak dikenal. Pilih Piper Neural atau eSpeak NG.")

    language = data.get("bahasa", "id")
    voice_id = data.get("voice_id")
    if not isinstance(voice_id, str) or not voice_id.strip():
        return _bad("Pilih model/voice TTS terlebih dahulu.")
    voice_id = voice_id.strip()
    if not media_engine.bahasa_voice_valid(language):
        return _bad("Kode bahasa TTS tidak valid.")

    if engine == "piper":
        selected = next(
            (item for item in media_engine.daftar_voice() if item["id"] == voice_id),
            None,
        )
        if selected is None or not selected["available"]:
            return _bad("Model Piper yang dipilih tidak terpasang atau sudah tidak tersedia.")
        if selected["language"] != language:
            return _bad("Bahasa tidak sesuai dengan model Piper yang dipilih.")
    else:
        selected = next(
            (item for item in media_engine.daftar_voice_espeak_ng() if item["id"] == voice_id),
            None,
        )
        if selected is None:
            return _bad("Model/voice eSpeak NG yang dipilih tidak terpasang atau sudah tidak tersedia.")
        if media_engine._normalize_tts_language(selected["language"]).lower() != media_engine._normalize_tts_language(language).lower():
            return _bad("Bahasa tidak sesuai dengan voice eSpeak NG yang dipilih.")

    try:
        wav, timeline = media_engine.karaoke_wav(
            data["teks"],
            language,
            voice_id,
            engine=engine,
        )
    except RuntimeError as e:
        return _bad(str(e), status=503)
    except ValueError as e:
        return _bad(str(e))
    except Exception as e:
        logger.exception("%s karaoke synthesis failed", engine)
        return _bad(f"Gagal membuat audio karaoke dengan {engine}: {e}", status=503)

    import base64
    return JsonResponse({
        "audio_b64": base64.b64encode(wav).decode(),
        "timeline": timeline,
        "durasi": timeline[-1]["selesai"] if timeline else 0,
        "engine": engine,
        "voice_id": voice_id,
        "bahasa": language,
    })

# ===================== TERMINAL CLI =====================

@_staff_api_required
@_authenticated_api_required
@require_POST
def api_cli(request):
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    command = data.get("perintah", "")
    if not isinstance(command, str):
        return _bad("Perintah harus berupa teks.")
    if len(command) > 1000:
        return _bad("Perintah terlalu panjang.", status=413)
    return JsonResponse(skill_engine.jalankan_cli(command))


# ===================== BERKAS =====================

@require_GET
@_authenticated_api_required
def api_file(request):
    return JsonResponse({"files": media_engine.daftar_file()})


@_authenticated_api_required
@require_POST
def api_file_upload(request):
    berkas = request.FILES.get("file")
    if not berkas:
        return _bad("Tidak ada berkas yang diunggah (field 'file').")
    if berkas.size > media_engine.MAX_UPLOAD:
        return _bad(f"Berkas melebihi batas {media_engine.MAX_UPLOAD // (1024 * 1024)} MB.", status=413)
    try:
        hasil = media_engine.simpan_file(berkas.name, berkas.read(media_engine.MAX_UPLOAD + 1))
    except ValueError as e:
        return _bad(str(e))
    return JsonResponse({"status": "ok", **hasil})


@require_GET
@_authenticated_api_required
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
    resp["Content-Disposition"] = content_disposition_header(True, nama)
    return resp


@require_GET
@_authenticated_api_required
def api_file_preview(request):
    try:
        id_berkas = int(request.GET.get("id", "0"))
    except ValueError:
        return _bad("ID tidak valid.")
    hasil = media_engine.baca_file_sebagai_teks(id_berkas)
    if not hasil:
        return _bad("Berkas tidak ditemukan.", status=404)
    return JsonResponse({"nama": hasil[0], "teks": hasil[1]})


@_staff_api_required
@_authenticated_api_required
@require_POST
def api_file_hapus(request):
    data = _json_body(request)
    if data is None or not str(data.get("id", "")).strip().isdigit():
        return _bad("ID berkas wajib diisi.")
    ok = media_engine.hapus_file(int(data["id"]))
    return JsonResponse({"status": "ok" if ok else "tidak-ada"})


# ===================== SUARA (STT/TTS OFFLINE) =====================

@require_GET
@_authenticated_api_required
def api_suara_status(request):
    return JsonResponse(media_engine.status_suara())


@require_POST
@_authenticated_api_required
def api_suara_tts(request):
    data = _json_body(request)
    if data is None or not isinstance(data.get("teks"), str) or not data["teks"].strip():
        return _bad("Teks wajib diisi.")
    if len(data["teks"]) > 12000:
        return _bad("Teks TTS maksimal 12.000 karakter.", status=413)
    language = data.get("bahasa", "id")
    allowed_languages = {item["language"] for item in media_engine.daftar_voice()}
    if not media_engine.bahasa_voice_valid(language) or language not in allowed_languages:
        return _bad("Bahasa harus sesuai dengan profil voice yang terdaftar.")
    try:
        wav = media_engine.tts_ke_wav(data["teks"], data.get("bahasa", "id"), data.get("voice_id"))
    except RuntimeError as e:
        return _bad(str(e), status=503)
    except ValueError as e:
        return _bad(str(e))
    except Exception as e:
        logger.exception("Piper TTS synthesis failed")
        return _bad(f"Gagal membuat audio TTS: {e}", status=503)
    resp = HttpResponse(wav, content_type="audio/wav")
    resp["Content-Disposition"] = 'inline; filename="tts.wav"'
    return resp


@require_POST
@_authenticated_api_required
def api_suara_stt(request):
    audio = request.FILES.get("audio")
    if not audio:
        return _bad("Tidak ada audio yang diunggah (field 'audio').")
    if audio.size > 50 * 1024 * 1024:
        return _bad("Audio melebihi batas 50 MB.", status=413)
    try:
        hasil = media_engine.stt_dari_audio(audio.read(50 * 1024 * 1024 + 1), request.POST.get("bahasa", "id"))
    except RuntimeError as e:
        return _bad(str(e), status=503)
    except ValueError as e:
        return _bad(str(e))
    return JsonResponse(hasil)


@_staff_api_required
@_authenticated_api_required
@require_POST
def api_shutdown(request):
    """Queue a privileged, allow-listed systemd shutdown helper.

    The helper is installed root-owned with a sudoers rule for this exact
    executable only. It stops SIFO web/LiteLLM, standalone LiteLLM and Ollama;
    it escalates a stuck unit and verifies each unit is inactive.
    """
    helper = "/usr/local/sbin/sifo-system-stop"
    if not os.path.isfile(helper) or not os.access(helper, os.X_OK):
        return _bad(
            "Helper systemd belum terpasang. Jalankan ulang installer SIFO sebagai root.",
            status=503,
        )
    try:
        subprocess.Popen(
            ["sudo", "-n", helper],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
        )
    except Exception as exc:
        return _bad(f"Gagal menjadwalkan shutdown systemd: {exc}", status=500)
    return JsonResponse({
        "ok": True,
        "detail": (
            "Perintah shutdown dikirim. Helper akan menghentikan SIFO, "
            "LiteLLM, dan Ollama; layanan yang macet akan dipaksa berhenti."
        ),
    })


@require_GET
@_authenticated_api_required
def api_stats(request):
    db = get_db()
    try:
        catatan = db.execute("SELECT COUNT(*) FROM catatan").fetchone()[0]
        relasi = db.execute("SELECT COUNT(*) FROM mind_map").fetchone()[0]
        repos = [r[0] for r in db.execute("SELECT DISTINCT repo FROM catatan")]
    finally:
        db.close()
    return JsonResponse({"catatan": catatan, "relasi": relasi, "repos": repos})

@require_POST
@_authenticated_api_required
def api_chat_stop(request):
    owner_id = _chat_owner_id(request)
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    request_id = data.get("request_id")
    if not isinstance(request_id, str) or not request_id or len(request_id) > 80:
        return _bad("ID permintaan chat tidak valid.")
    stopped = cancel_ollama_request(owner_id, request_id)
    return JsonResponse({
        "status": "stopping" if stopped else "not-running",
        "cancelled": stopped,
    })


@require_POST
@_authenticated_api_required
def api_chat_upload(request):
    """Proses pesan chat dan simpan transkrip secara terpisah dari Knowledge Base."""
    owner_id = _chat_owner_id(request)
    pesan = (request.POST.get("message") or "").strip()
    original_message = pesan
    conversation_id = (request.POST.get("conversation_id") or "").strip()
    is_retry = request.POST.get("retry") == "1"
    is_new_conversation = not bool(conversation_id)
    berkas = request.FILES.get("file")
    if is_retry and (is_new_conversation or berkas):
        return _bad("Retry membutuhkan percakapan tersimpan dan tidak dapat mengulang lampiran.")
    if not is_retry and not pesan and not berkas:
        return _bad("Pesan atau berkas wajib diisi.")
    if len(pesan) > 20000:
        return _bad("Pesan terlalu panjang (maksimum 20.000 karakter).", status=413)

    if conversation_id:
        db = get_db()
        try:
            owned = db.execute(
                "SELECT id FROM chat_sessions WHERE id=? AND owner_id=?",
                (conversation_id, owner_id),
            ).fetchone()
            if not owned:
                return _bad("Percakapan tidak ditemukan.", status=404)
        finally:
            db.close()
    else:
        conversation_id = uuid.uuid4().hex

    if berkas:
        if berkas.size > media_engine.MAX_UPLOAD:
            return _bad(f"Berkas melebihi batas {media_engine.MAX_UPLOAD // (1024 * 1024)} MB.", status=413)
        try:
            hasil_upload = media_engine.simpan_file(berkas.name, berkas.read(media_engine.MAX_UPLOAD + 1))
            konteks = media_engine.konteks_file_untuk_chat(hasil_upload["nama"])
            pesan = f"{pesan}\n\n{konteks}".strip()
        except (ValueError, OSError) as exc:
            return _bad(f"Upload gagal: {exc}")

    # The server-side SQLite transcript is authoritative. The browser no longer
    # resends the whole conversation on every turn.
    riwayat = []
    summary_context = ""
    summary_through = 0
    if not is_new_conversation:
        db = get_db()
        try:
            rows = db.execute(
                """SELECT id, role, content, attachment_name FROM chat_messages
                   WHERE conversation_id=? ORDER BY id""",
                (conversation_id,),
            ).fetchall()
            state = db.execute(
                """SELECT summary, through_message_id, last_stats_json FROM chat_context_state
                   WHERE conversation_id=?""",
                (conversation_id,),
            ).fetchone()
        finally:
            db.close()
        retry_assistant_id = None
        if is_retry:
            if len(rows) < 2 or rows[-2][1] != "user" or rows[-1][1] != "assistant":
                return _bad("Tidak ada jawaban terakhir yang dapat diulang.", status=409)
            if rows[-2][3]:
                return _bad("Retry otomatis untuk pesan dengan lampiran belum didukung. Kirim ulang pesan beserta lampirannya.")
            pesan = rows[-2][2]
            original_message = pesan
            retry_assistant_id = rows[-1][0]
            history_rows = rows[:-2]
        else:
            history_rows = rows
        riwayat = [
            {"id": row[0], "role": row[1], "content": row[2]}
            for row in history_rows
        ]
        if state:
            summary_context = state[0] or ""
            summary_through = state[1] or 0

    request_id = (request.POST.get("request_id") or uuid.uuid4().hex).strip()
    if not request_id or len(request_id) > 80 or not all(ch.isalnum() or ch in "-_" for ch in request_id):
        return _bad("ID permintaan chat tidak valid.")

    # Public biographies are long-running, so enqueue them and return immediately.
    # Ordinary chat and retries retain the existing synchronous path unchanged.
    if not berkas and _public_biography_subject(pesan):
        job_id = uuid.uuid4().hex
        stored_user_message = original_message
        db = get_db()
        try:
            if is_new_conversation:
                db.execute(
                    "INSERT INTO chat_sessions(id, owner_id, title) VALUES(?,?,?)",
                    (conversation_id, owner_id, "Percakapan baru"),
                )
            if is_retry:
                assistant_message_id = retry_assistant_id
                db.execute(
                    "UPDATE chat_messages SET content=? WHERE id=? AND conversation_id=? AND role='assistant'",
                    ("Artikel sedang diteliti dan ditulis ulang oleh SIFO…", assistant_message_id, conversation_id),
                )
            else:
                db.execute(
                    """INSERT INTO chat_messages(conversation_id, role, content, attachment_name)
                       VALUES(?, 'user', ?, NULL)""",
                    (conversation_id, stored_user_message),
                )
                assistant_cursor = db.execute(
                    "INSERT INTO chat_messages(conversation_id, role, content) VALUES(?, 'assistant', ?)",
                    (conversation_id, "Artikel sedang diteliti dan ditulis oleh SIFO…"),
                )
                assistant_message_id = assistant_cursor.lastrowid
            title_row = db.execute(
                "SELECT title FROM chat_sessions WHERE id=? AND owner_id=?",
                (conversation_id, owner_id),
            ).fetchone()
            if title_row and title_row[0] == "Percakapan baru":
                title = stored_user_message.replace("\n", " ").strip()[:72] or "Biografi"
                db.execute(
                    "UPDATE chat_sessions SET title=?, updated_at=CURRENT_TIMESTAMP WHERE id=? AND owner_id=?",
                    (title, conversation_id, owner_id),
                )
            payload = {
                "owner_id": owner_id,
                "request_id": request_id,
                "conversation_id": conversation_id,
                "assistant_message_id": assistant_message_id,
                "message": pesan,
                "history": riwayat,
                "summary_context": summary_context,
                "summary_through": summary_through,
                "language": request.POST.get("language", "id"),
            }
            db.execute(
                """INSERT INTO chat_generation_jobs(
                       id, owner_id, conversation_id, assistant_message_id,
                       request_id, status, payload
                   ) VALUES(?,?,?,?,?,'queued',?)""",
                (
                    job_id, owner_id, conversation_id, assistant_message_id,
                    request_id, pack_job_payload(payload),
                ),
            )
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()
        try:
            _schedule_article_job(job_id, payload)
        except Exception as exc:
            logger.exception("Could not schedule article job: %s", job_id)
            _finish_article_job_error(job_id, owner_id, str(exc))
            return _bad("Pekerjaan artikel tidak dapat dimulai.", status=503)
        return JsonResponse({
            "async_job": True, "job_id": job_id,
            "conversation_id": conversation_id, "status": "queued",
            "message": "Penelitian dan penulisan artikel berjalan di latar belakang.",
        }, status=202)

    try:
        with ollama_request_scope(owner_id, request_id):
            hasil = proses_chat_ai(
                pesan, riwayat, summary_context, summary_through,
                response_language=request.POST.get("language", "id"),
            )
    except OllamaRequestCancelled:
        return JsonResponse({"cancelled": True, "error": "Generasi dihentikan."}, status=409)
    except Exception as exc:
        return _bad(f"Chat gagal diproses: {exc}", status=502)

    gpu_error = _require_full_vulkan_gpu(hasil)
    if gpu_error is not None:
        return gpu_error

    compression_state = hasil.pop("_compression_state", None)
    answer = hasil.get("jawaban") or hasil.get("response") or ""
    if not isinstance(answer, str):
        answer = str(answer)
    stored_user_message = original_message or (f"Lampiran: {berkas.name}" if berkas else "")
    db = get_db()
    try:
        if is_new_conversation:
            db.execute(
                "INSERT INTO chat_sessions(id, owner_id, title) VALUES(?,?,?)",
                (conversation_id, owner_id, "Percakapan baru"),
            )
        if is_retry:
            updated = db.execute(
                """UPDATE chat_messages SET content=?
                   WHERE id=? AND conversation_id=? AND role='assistant'""",
                (answer, retry_assistant_id, conversation_id),
            )
            if updated.rowcount != 1:
                return _bad("Jawaban terakhir berubah sebelum retry selesai. Muat ulang percakapan.", status=409)
        else:
            db.execute(
                """INSERT INTO chat_messages(conversation_id, role, content, attachment_name)
                   VALUES(?, 'user', ?, ?)""",
                (conversation_id, stored_user_message, berkas.name if berkas else None),
            )
            db.execute(
                "INSERT INTO chat_messages(conversation_id, role, content) VALUES(?, 'assistant', ?)",
                (conversation_id, answer),
            )
        compression_stats = dict(hasil.get("compression") or {})
        compression_stats["chat_model"] = hasil.get("otak")
        compression_stats["chat_gpu"] = hasil.get("gpu")
        saved_summary = compression_state["summary"] if compression_state else summary_context
        saved_through = compression_state["through_message_id"] if compression_state else summary_through
        db.execute(
            """INSERT INTO chat_context_state(
                   conversation_id, summary, through_message_id, last_stats_json
               ) VALUES(?,?,?,?)
               ON CONFLICT(conversation_id) DO UPDATE SET
                   summary=excluded.summary,
                   through_message_id=excluded.through_message_id,
                   last_stats_json=excluded.last_stats_json,
                   updated_at=CURRENT_TIMESTAMP""",
            (
                conversation_id,
                saved_summary or "",
                saved_through or 0,
                json.dumps(compression_stats, ensure_ascii=False, separators=(",", ":")),
            ),
        )
        title_row = db.execute(
            "SELECT title FROM chat_sessions WHERE id=? AND owner_id=?",
            (conversation_id, owner_id),
        ).fetchone()
        if title_row and title_row[0] == "Percakapan baru":
            title = (stored_user_message or "Percakapan dengan lampiran").replace("\n", " ").strip()[:72]
            db.execute(
                "UPDATE chat_sessions SET title=?, updated_at=CURRENT_TIMESTAMP WHERE id=? AND owner_id=?",
                (title or "Percakapan baru", conversation_id, owner_id),
            )
        else:
            db.execute(
                "UPDATE chat_sessions SET updated_at=CURRENT_TIMESTAMP WHERE id=? AND owner_id=?",
                (conversation_id, owner_id),
            )
        db.commit()
    finally:
        db.close()
    hasil["conversation_id"] = conversation_id
    return JsonResponse(hasil)




# ===================== CODE STUDIO =====================

@ensure_csrf_cookie
@require_GET
@_authenticated_api_required
def code_studio_page(request):
    return render(request, "brain_app/code_studio.html")


@require_POST
@_authenticated_api_required
def api_code_deterministic(request):
    """Plan/execute deterministic commands or an explicitly supplied neutral JSON spec."""
    from .deterministic_engine import EngineError, SpecificationError, make_plan, make_spec_plan, execute_plan
    from .deterministic_engine.wizard import start_wizard, answer_wizard
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    try:
        action = data.get("action", "plan")
        if action == "plan":
            plan = make_plan(data.get("command", ""))
            return JsonResponse({"status": "planned", "plan": plan, "ai_calls": 0})
        if action == "wizard_start":
            return JsonResponse(start_wizard())
        if action == "wizard_answer":
            return JsonResponse(answer_wizard(
                data.get("step", ""), data.get("spec", {}), data.get("answer", "")
            ))
        if action == "plan_spec":
            plan = make_spec_plan(data.get("spec"))
            return JsonResponse({"status": "planned", "plan": plan, "ai_calls": 0})
        if action == "execute":
            if data.get("plan_kind") == "spec":
                canonical_plan = make_spec_plan(data.get("spec"))
            else:
                canonical_plan = make_plan(data.get("command", ""))
            if data.get("plan") != canonical_plan:
                return _bad("Plan berubah atau tidak cocok dengan spesifikasi/perintah. Buat ulang dan tinjau plan.")
            result = execute_plan(
                canonical_plan, data.get("session_id", ""),
                confirmed=data.get("confirmed") is True,
            )
            return JsonResponse(result)
        return _bad("Aksi deterministic engine tidak dikenal.")
    except (EngineError, SpecificationError) as exc:
        return _bad(str(exc), status=400)
    except Exception as exc:
        logger.exception("Deterministic coding engine failed")
        return _bad(f"Deterministic engine gagal ({exc.__class__.__name__}).", status=500)


@require_GET
@_authenticated_api_required
def api_code_workspace(request):
    from . import code_studio
    try:
        return JsonResponse(code_studio.list_files())
    except Exception as exc:
        logger.exception("Code Studio workspace listing failed")
        return _bad(f"Workspace tidak dapat dimuat ({exc.__class__.__name__}).", status=500)


@require_GET
@_authenticated_api_required
def api_code_file_read(request):
    from . import code_studio
    try:
        result = code_studio.read_file(request.GET.get("path", ""))
        return JsonResponse(result)
    except (ValueError, OSError) as exc:
        return _bad(str(exc), status=400)


@require_POST
@_authenticated_api_required
def api_code_file_save(request):
    from . import code_studio
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    try:
        result = code_studio.save_file(
            data.get("path", ""), data.get("content", ""),
            data.get("expected_sha256", ""), data.get("session_id", ""),
        )
        return JsonResponse({"status": "saved", **result})
    except (ValueError, OSError) as exc:
        return _bad(str(exc), status=409 if "berubah" in str(exc).lower() else 400)
    except Exception as exc:
        logger.exception("Code Studio save failed")
        return _bad(f"Gagal menyimpan file ({exc.__class__.__name__}).", status=500)


@require_POST
@_authenticated_api_required
def api_code_session_start(request):
    from . import code_studio
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    try:
        return JsonResponse({"status": "started", **code_studio.start_session(data.get("goal", ""))})
    except (ValueError, OSError) as exc:
        return _bad(str(exc))


@require_POST
@_authenticated_api_required
def api_code_session_finish(request):
    from . import code_studio
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    try:
        return JsonResponse({"status": "completed", **code_studio.close_session(data.get("session_id", ""))})
    except (ValueError, OSError) as exc:
        return _bad(str(exc), status=409)


@require_POST
@_authenticated_api_required
def api_code_note_save(request):
    from . import code_studio
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    try:
        result = code_studio.save_note(data.get("title", ""), data.get("body", ""))
        return JsonResponse({"status": "saved", **result})
    except (ValueError, OSError) as exc:
        return _bad(str(exc))



@require_GET
@_authenticated_api_required
def api_code_lsp_status(request):
    from . import lsp_native
    try:
        return JsonResponse(json.loads(lsp_native.tool_lsp_status()))
    except Exception as exc:
        logger.exception("Code Studio LSP status failed")
        return _bad(f"LSP status unavailable ({exc.__class__.__name__}).", status=500)


@require_GET
@_authenticated_api_required
def api_code_lsp_diagnostics(request):
    from . import lsp_native, code_studio
    file_path = request.GET.get("path", "")
    if not file_path:
        return _bad("Pilih file sumber terlebih dahulu.")
    try:
        result = json.loads(lsp_native.tool_lsp_diagnostics(file_path))
        session_id = request.GET.get("session_id", "")
        if session_id:
            result["orchestration_sync_pending"] = code_studio._record_verification(session_id, "LSP " + file_path, {
                "status": "completed" if not result.get("error") else "failed",
                "returncode": 0 if not result.get("error") else 1,
                "duration_seconds": None,
                "output": json.dumps(result, ensure_ascii=False),
            })
        return JsonResponse(result)
    except ValueError as exc:
        return _bad(str(exc), status=409)
    except Exception as exc:
        logger.exception("Code Studio LSP diagnostics failed")
        return _bad(f"LSP diagnostics unavailable ({exc.__class__.__name__}).", status=500)



@require_GET
@_authenticated_api_required
def api_code_search(request):
    from . import code_studio
    try:
        return JsonResponse(code_studio.search_source(
            request.GET.get("q", ""), request.GET.get("glob", "")
        ))
    except ValueError as exc:
        return _bad(str(exc))


@require_GET
@_authenticated_api_required
def api_code_git_diff(request):
    from . import code_studio
    try:
        staged = request.GET.get("staged", "0") == "1"
        return JsonResponse(code_studio.git_diff(
            request.GET.get("path", ""), staged=staged
        ))
    except ValueError as exc:
        return _bad(str(exc))
    except Exception as exc:
        logger.exception("Code Studio Git diff failed")
        return _bad(f"Git diff unavailable ({exc.__class__.__name__}).", status=500)


@require_GET
@_authenticated_api_required
def api_code_tasks(request):
    from . import code_studio
    return JsonResponse({"tasks": code_studio.task_catalog()})


@require_POST
@_authenticated_api_required
def api_code_task_run(request):
    from . import code_studio
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    try:
        result = code_studio.run_task(data.get("task", ""), data.get("session_id", ""))
        return JsonResponse(result)
    except ValueError as exc:
        return _bad(str(exc))
    except Exception as exc:
        logger.exception("Code Studio task failed")
        return _bad(f"Task gagal dijalankan ({exc.__class__.__name__}).", status=500)

@require_GET
@_authenticated_api_required
def api_code_session_status(request):
    from .git_orchestration import work_session_status
    return JsonResponse(work_session_status(request.GET.get("session_id", "")))



@require_POST
@_authenticated_api_required
def api_code_file_create(request):
    from . import code_studio
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    try:
        result = code_studio.create_file(
            data.get("path", ""), data.get("content", ""),
            data.get("session_id", ""),
        )
        return JsonResponse({"status": "created", **result}, status=201)
    except ValueError as exc:
        return _bad(str(exc), status=409 if "sudah ada" in str(exc).lower() else 400)
    except Exception as exc:
        logger.exception("Code Studio file creation failed")
        return _bad(f"Gagal membuat file ({exc.__class__.__name__}).", status=500)



@require_POST
@_authenticated_api_required
def api_code_patch_validate(request):
    from . import code_studio
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    try:
        return JsonResponse(code_studio.validate_patch(data.get("patch", "")))
    except ValueError as exc:
        return _bad(str(exc), status=409)


@require_POST
@_authenticated_api_required
def api_code_patch_apply(request):
    from . import code_studio
    data = _json_body(request)
    if data is None:
        return _bad("Body JSON tidak valid.")
    try:
        result = code_studio.apply_patch(
            data.get("patch", ""), data.get("session_id", "")
        )
        return JsonResponse(result)
    except ValueError as exc:
        return _bad(str(exc), status=409)
    except Exception as exc:
        logger.exception("Code Studio patch apply failed")
        return _bad(f"Patch application failed ({exc.__class__.__name__}).", status=500)
