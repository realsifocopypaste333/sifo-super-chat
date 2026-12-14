# -*- coding: utf-8 -*-
# SIFO Super Chat (proyek: ai_otak_lokal) - brain_app/views.py
# Lisensi kode teks & komentar / License for text & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen pihak ketiga mempertahankan lisensinya sendiri / Third-party components keep
# their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
import ipaddress
import re
import html
import socket
import requests
from bs4 import BeautifulSoup
import json
import logging
import uuid
import hashlib
import time
import os
import signal
import subprocess
import threading
from datetime import datetime, timezone
from functools import wraps
from urllib.parse import urlsplit, urljoin, parse_qs

from django.shortcuts import render
from django.http import FileResponse, HttpResponse, HttpResponseRedirect, JsonResponse, StreamingHttpResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from django.views.decorators.clickjacking import xframe_options_exempt
from django.utils.http import content_disposition_header

from .services import (
    get_db, proses_chat_ai, sinkronkan_semua_repo_git,
    simpan_markdown_ke_repo, safe_repo_name, CORE_BRAIN_REPO,
    get_cached_web_research_source, resolve_media_search_archive,
    resolve_media_search_image, detect_direct_media_search_request,
    tool_image_search, tool_video_search, tool_audio_search,
)
from .providers import (daftar_provider, konfig_aktif, simpan_konfig, simpan_custom_provider, discover_custom_provider_models, discover_openrouter_models, _detect_openrouter_funding_tier, auto_configure_custom_provider, status_custom_provider, uji_custom_provider, uji_custom_provider_config, daftar_custom_profiles, tambah_custom_profile, aktifkan_custom_profile, hapus_custom_profile, verifikasi_custom_profile, verifikasi_semua_custom_profiles, uji_akses_model_custom_profile, set_custom_profile_tier, edit_custom_profile, force_ollama_vulkan, provider_uses_local_ollama, ollama_request_scope, cancel_ollama_request, OllamaRequestCancelled)
from .services import safe_filename
from . import skills as skill_engine
from . import opencode_skills as opencode_skill_engine
from . import media as media_engine
from . import debat as debat_engine
from . import ollama_manager
from .model_discovery import search_models

logger = logging.getLogger(__name__)

# Short-lived metadata cache for progressive YouTube streams. Only public
# video IDs are accepted; stream URLs are extracted server-side and proxied
# with byte-range support so the browser can seek without third-party embeds.
_YOUTUBE_STREAM_CACHE = {}
_YOUTUBE_STREAM_CACHE_LOCK = threading.RLock()
_YOUTUBE_STREAM_CACHE_TTL = 90.0
_YOUTUBE_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


def _youtube_stream_cache_get(video_id, media_kind):
    key = (video_id, media_kind)
    now = time.monotonic()
    with _YOUTUBE_STREAM_CACHE_LOCK:
        item = _YOUTUBE_STREAM_CACHE.get(key)
        if item and item.get("expires_at", 0) > now:
            return dict(item["stream"])
        _YOUTUBE_STREAM_CACHE.pop(key, None)
    return None


def _youtube_stream_cache_set(video_id, media_kind, stream, ttl):
    key = (video_id, media_kind)
    now = time.monotonic()
    with _YOUTUBE_STREAM_CACHE_LOCK:
        for expired_key, item in list(_YOUTUBE_STREAM_CACHE.items()):
            if item.get("expires_at", 0) <= now:
                _YOUTUBE_STREAM_CACHE.pop(expired_key, None)
        while len(_YOUTUBE_STREAM_CACHE) >= 128:
            oldest_key = min(
                _YOUTUBE_STREAM_CACHE,
                key=lambda cache_key: _YOUTUBE_STREAM_CACHE[cache_key].get("expires_at", 0),
            )
            _YOUTUBE_STREAM_CACHE.pop(oldest_key, None)
        _YOUTUBE_STREAM_CACHE[key] = {
            "stream": dict(stream),
            "expires_at": now + max(5.0, min(float(ttl), _YOUTUBE_STREAM_CACHE_TTL)),
        }


def _youtube_stream_cache_clear(video_id, media_kind):
    with _YOUTUBE_STREAM_CACHE_LOCK:
        _YOUTUBE_STREAM_CACHE.pop((video_id, media_kind), None)


def _youtube_googlevideo_url(value):
    try:
        parsed = urlsplit(str(value or ""))
        host = (parsed.hostname or "").lower().rstrip(".")
        return (
            parsed.scheme == "https"
            and not parsed.username
            and not parsed.password
            and parsed.port in (None, 443)
            and (host == "googlevideo.com" or host.endswith(".googlevideo.com"))
        )
    except (TypeError, ValueError):
        return False


def _get_youtube_stream_format(video_id, media_kind="video"):
    """Resolve one browser-playable progressive/audio stream without downloading it."""
    if not _YOUTUBE_VIDEO_ID_RE.fullmatch(str(video_id or "")):
        raise ValueError("ID video YouTube tidak valid.")
    if media_kind not in {"video", "audio"}:
        raise ValueError("Jenis media tidak valid.")

    cached = _youtube_stream_cache_get(video_id, media_kind)
    if cached:
        return cached

    import yt_dlp

    format_selector = (
        "best[ext=mp4][vcodec!=none][acodec!=none]/"
        "best[vcodec!=none][acodec!=none]"
        if media_kind == "video"
        else "bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio"
    )
    options = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
        "format": format_selector,
        "socket_timeout": 12,
        "retries": 2,
        "extractor_retries": 2,
        "js_runtimes": {"deno": {}, "node": {}},
        # yt-dlp's Python API expects CLI-style extractor arguments as a list.
        # Explicit clients avoid server-dependent automatic client selection.
        "extractor_args": {
            "youtube": [
                "player_client=android,ios,web_safari,tv,override",
            ],
        },
        "js_runtimes": {"node": {}},
    }
    watch_url = "https://www.youtube.com/watch?v=" + video_id
    info = None
    last_error = None
    client_profiles = (
        "android,ios,web_safari,tv",
        "android",
        "ios",
        "web_safari",
    )
    for player_clients in client_profiles:
        options["extractor_args"]["youtube"] = [
            f"player_client={player_clients},override",
        ]
        try:
            with yt_dlp.YoutubeDL(options) as extractor:
                candidate_info = extractor.extract_info(watch_url, download=False)
        except Exception as exc:
            last_error = exc
            logger.info(
                "yt-dlp stream resolution with %s failed: %s",
                player_clients, exc.__class__.__name__,
            )
            continue

        if not isinstance(candidate_info, dict):
            continue
        info = candidate_info
        direct_url = candidate_info.get("url")
        if _youtube_googlevideo_url(direct_url):
            break

        formats = candidate_info.get("formats")
        if isinstance(formats, list):
            has_supported_format = any(
                isinstance(item, dict)
                and _youtube_googlevideo_url(item.get("url"))
                and (
                    item.get("acodec") not in (None, "", "none")
                    if media_kind == "audio"
                    else item.get("acodec") not in (None, "", "none")
                    and item.get("vcodec") not in (None, "", "none")
                )
                and (
                    media_kind == "audio"
                    or item.get("ext") in {"mp4", "webm"}
                )
                for item in formats
            )
            if has_supported_format:
                break

    if not isinstance(info, dict):
        if last_error:
            raise RuntimeError(
                "yt-dlp gagal mengambil metadata video YouTube dengan klien alternatif."
            ) from last_error
        raise RuntimeError("yt-dlp tidak mengembalikan metadata video YouTube.")

    selected = info
    stream_url = selected.get("url")
    if not isinstance(stream_url, str) or not _youtube_googlevideo_url(stream_url):
        formats = selected.get("formats") if isinstance(selected.get("formats"), list) else []
        candidates = []
        for item in formats:
            if not isinstance(item, dict):
                continue
            candidate_url = item.get("url")
            if not _youtube_googlevideo_url(candidate_url):
                continue
            has_audio = item.get("acodec") not in (None, "", "none")
            has_video = item.get("vcodec") not in (None, "", "none")
            if media_kind == "video" and not (has_audio and has_video):
                continue
            if media_kind == "audio" and not has_audio:
                continue
            if media_kind == "video" and item.get("ext") not in {"mp4", "webm"}:
                continue
            candidates.append(item)
        if candidates:
            candidates.sort(
                key=lambda item: (
                    1 if (item.get("ext") == ("mp4" if media_kind == "video" else "m4a")) else 0,
                    int(item.get("height") or 0),
                    float(item.get("abr") or 0),
                    float(item.get("tbr") or 0),
                ),
                reverse=True,
            )
            selected = candidates[0]
            stream_url = selected.get("url")

    if not isinstance(stream_url, str) or not _youtube_googlevideo_url(stream_url):
        raise RuntimeError(
            "YouTube tidak menyediakan stream progresif yang cocok untuk browser ini."
        )

    extension = str(selected.get("ext") or ("mp4" if media_kind == "video" else "m4a")).lower()
    mime_type = {
        "mp4": "video/mp4" if media_kind == "video" else "audio/mp4",
        "m4a": "audio/mp4",
        "webm": "video/webm" if media_kind == "video" else "audio/webm",
        "mp3": "audio/mpeg",
        "opus": "audio/ogg",
    }.get(extension, "video/mp4" if media_kind == "video" else "audio/mp4")
    headers = selected.get("http_headers") or info.get("http_headers") or {}
    if not isinstance(headers, dict):
        headers = {}
    headers = {str(key): str(value) for key, value in headers.items()}
    headers.setdefault("Referer", "https://www.youtube.com/")
    headers["Accept-Encoding"] = "identity"

    try:
        expires_at = int(parse_qs(urlsplit(stream_url).query).get("expire", ["0"])[0])
        ttl = max(5, min(_YOUTUBE_STREAM_CACHE_TTL, expires_at - int(time.time()) - 10))
    except (TypeError, ValueError, IndexError):
        ttl = _YOUTUBE_STREAM_CACHE_TTL
    stream = {"url": stream_url, "headers": headers, "mime_type": mime_type}
    _youtube_stream_cache_set(video_id, media_kind, stream, ttl)
    return stream



CHAT_PENDING_EN = "SIFO is processing this answer. If the connection drops, use Retry after the request finishes."
CHAT_PENDING_ID = "SIFO sedang memproses jawaban ini. Jika koneksi terputus, gunakan Retry setelah proses selesai."
CHAT_RETRY_EN = "SIFO could not complete this answer. Select Retry to try again."
CHAT_RETRY_ID = "SIFO belum berhasil menyelesaikan jawaban ini. Tekan Retry untuk mencoba lagi."
CHAT_CANCELLED_EN = "Generation was stopped. Select Retry to try again."
CHAT_CANCELLED_ID = "Generasi dihentikan. Tekan Retry untuk mencoba lagi."

_CHAT_UPLOAD_LOCK = threading.Lock()
_ACTIVE_CHAT_UPLOADS = set()

# Short-lived, bounded karaoke cache: a retry after a dropped HTTP connection can
# reuse the completed synthesis instead of running Piper/eSpeak a second time.
_TTS_CACHE_LOCK = threading.RLock()
_TTS_RESULT_CACHE = {}
_TTS_IN_FLIGHT = {}
_TTS_CACHE_TTL_SECONDS = 180.0
_TTS_CACHE_MAX_ITEMS = 4
_TTS_CACHE_MAX_BYTES = 32 * 1024 * 1024
_TTS_CACHE_TOTAL_BYTES = 48 * 1024 * 1024
_TTS_IN_FLIGHT_WAIT_SECONDS = 600.0
_TTS_CACHE_BYTES = 0


def _karaoke_request_key(text, language, voice_id, engine):
    payload = json.dumps(
        [str(engine), str(language), str(voice_id), str(text)],
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _prune_karaoke_cache(now=None):
    global _TTS_CACHE_BYTES
    now = time.monotonic() if now is None else now
    for key, item in list(_TTS_RESULT_CACHE.items()):
        if item["expires_at"] <= now:
            _TTS_CACHE_BYTES -= item["size"]
            _TTS_RESULT_CACHE.pop(key, None)
    while (
        len(_TTS_RESULT_CACHE) > _TTS_CACHE_MAX_ITEMS
        or _TTS_CACHE_BYTES > _TTS_CACHE_TOTAL_BYTES
    ):
        oldest_key = next(iter(_TTS_RESULT_CACHE), None)
        if oldest_key is None:
            break
        oldest = _TTS_RESULT_CACHE.pop(oldest_key)
        _TTS_CACHE_BYTES -= oldest["size"]


def _get_karaoke_cache(key):
    with _TTS_CACHE_LOCK:
        _prune_karaoke_cache()
        item = _TTS_RESULT_CACHE.get(key)
        if item is None:
            return None
        return item["wav"], item["timeline"]


def _store_karaoke_cache(key, wav, timeline):
    global _TTS_CACHE_BYTES
    size = len(wav)
    if size <= 0 or size > _TTS_CACHE_MAX_BYTES:
        return
    with _TTS_CACHE_LOCK:
        _prune_karaoke_cache()
        previous = _TTS_RESULT_CACHE.pop(key, None)
        if previous is not None:
            _TTS_CACHE_BYTES -= previous["size"]
        _TTS_RESULT_CACHE[key] = {
            "wav": wav,
            "timeline": timeline,
            "size": size,
            "expires_at": time.monotonic() + _TTS_CACHE_TTL_SECONDS,
        }
        _TTS_CACHE_BYTES += size
        _prune_karaoke_cache()


def _reserve_karaoke_request(key):
    with _TTS_CACHE_LOCK:
        _prune_karaoke_cache()
        cached = _TTS_RESULT_CACHE.get(key)
        if cached is not None:
            return "cached", (cached["wav"], cached["timeline"]), None
        active = _TTS_IN_FLIGHT.get(key)
        if active is not None:
            return "waiting", None, active
        active = {"event": threading.Event(), "result": None}
        _TTS_IN_FLIGHT[key] = active
        return "owner", None, active


def _finish_karaoke_request(key, active, result):
    with _TTS_CACHE_LOCK:
        active["result"] = result
        if _TTS_IN_FLIGHT.get(key) is active:
            _TTS_IN_FLIGHT.pop(key, None)
        active["event"].set()


def _karaoke_json_response(wav, timeline, engine, voice_id, language, cache_status):
    import base64
    response = JsonResponse({
        "audio_b64": base64.b64encode(wav).decode(),
        "timeline": timeline,
        "durasi": timeline[-1]["selesai"] if timeline else 0,
        "engine": engine,
        "voice_id": voice_id,
        "bahasa": language,
    })
    response["X-SIFO-TTS-Cache"] = cache_status
    return response


def _claim_chat_upload(owner_id, conversation_id):
    key = (int(owner_id), str(conversation_id))
    with _CHAT_UPLOAD_LOCK:
        if key in _ACTIVE_CHAT_UPLOADS:
            return None
        _ACTIVE_CHAT_UPLOADS.add(key)
    return key


def _release_chat_upload(key):
    if key is None:
        return
    with _CHAT_UPLOAD_LOCK:
        _ACTIVE_CHAT_UPLOADS.discard(key)


def _chat_upload_is_active(owner_id, conversation_id):
    key = (int(owner_id), str(conversation_id))
    with _CHAT_UPLOAD_LOCK:
        return key in _ACTIVE_CHAT_UPLOADS


def _set_chat_generation_metadata(db, conversation_id, request_id, status):
    """Persist the request ID/status beside the transcript for safe reconnect recovery."""
    row = db.execute(
        """SELECT summary, through_message_id, last_stats_json
           FROM chat_context_state WHERE conversation_id=?""",
        (conversation_id,),
    ).fetchone()
    summary = row[0] if row else ""
    through = row[1] if row else 0
    try:
        stats = json.loads(row[2] or "{}") if row else {}
        if not isinstance(stats, dict):
            stats = {}
    except (TypeError, ValueError, json.JSONDecodeError):
        stats = {}
    stats["sifo_request_id"] = request_id
    stats["sifo_generation_status"] = status
    if status == "processing":
        now = datetime.now(timezone.utc).isoformat()
        stats["sifo_progress"] = {
            "stage": "routing",
            "detail": "",
            "started_at": now,
            "updated_at": now,
            "events": [],
        }
    db.execute(
        """INSERT INTO chat_context_state(
               conversation_id, summary, through_message_id, last_stats_json
           ) VALUES(?,?,?,?)
           ON CONFLICT(conversation_id) DO UPDATE SET
               last_stats_json=excluded.last_stats_json,
               updated_at=CURRENT_TIMESTAMP""",
        (
            conversation_id, summary or "", through or 0,
            json.dumps(stats, ensure_ascii=False, separators=(",", ":")),
        ),
    )


def _set_chat_progress(owner_id, conversation_id, request_id, stage, detail=""):
    """Persist the live, request-scoped progress without touching transcript rows."""
    db = get_db()
    try:
        row = db.execute(
            "SELECT summary, through_message_id, last_stats_json FROM chat_context_state WHERE conversation_id=?",
            (conversation_id,),
        ).fetchone()
        summary = row[0] if row else ""
        through = row[1] if row else 0
        try:
            stats = json.loads(row[2] or "{}") if row else {}
            if not isinstance(stats, dict):
                stats = {}
        except (TypeError, ValueError, json.JSONDecodeError):
            stats = {}
        now = datetime.now(timezone.utc).isoformat()
        previous_progress = stats.get("sifo_progress") or {}
        if stats.get("sifo_request_id") != request_id or not isinstance(previous_progress, dict):
            previous_progress = {}
        clean_stage = str(stage or "processing")[:48]
        clean_detail = str(detail or "")[:240]
        events = list(previous_progress.get("events") or [])
        event = {"stage": clean_stage, "detail": clean_detail, "at": now}
        if not events or events[-1].get("stage") != clean_stage or events[-1].get("detail") != clean_detail:
            events.append(event)
        events = events[-8:]
        started_at = previous_progress.get("started_at") or now
        stats["sifo_request_id"] = request_id
        stats["sifo_generation_status"] = "processing"
        stats["sifo_progress"] = {
            "stage": clean_stage,
            "detail": clean_detail,
            "started_at": started_at,
            "updated_at": now,
            "events": events,
        }
        db.execute(
            """INSERT INTO chat_context_state(conversation_id, summary, through_message_id, last_stats_json)
               VALUES(?,?,?,?)
               ON CONFLICT(conversation_id) DO UPDATE SET
                 last_stats_json=excluded.last_stats_json, updated_at=CURRENT_TIMESTAMP""",
            (conversation_id, summary or "", through or 0,
             json.dumps(stats, ensure_ascii=False, separators=(",", ":"))),
        )
        db.commit()
    finally:
        db.close()


def _persist_chat_assistant_status(
    conversation_id, assistant_message_id, content, request_id, generation_status="retryable"
):
    """Keep an explicit retryable transcript when generation fails or is interrupted."""
    db = get_db()
    try:
        db.execute(
            """UPDATE chat_messages SET content=?
               WHERE id=? AND conversation_id=? AND role='assistant'""",
            (content, assistant_message_id, conversation_id),
        )
        _set_chat_generation_metadata(db, conversation_id, request_id, generation_status)
        db.commit()
    finally:
        db.close()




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
    """Resolve the authenticated account or the legacy passwordless local owner.

    Owner 0 is the original local-workspace namespace. Keep those rows untouched:
    local loopback requests can read that namespace alongside their own account,
    while remote users are strictly limited to their authenticated owner ID.
    """
    user = getattr(request, "user", None)
    owner_id = None
    if user and getattr(user, "is_authenticated", False):
        # Django exposes both pk and id; test/client wrappers may expose only id.
        owner_id = getattr(user, "pk", None)
        if owner_id is None:
            owner_id = getattr(user, "id", None)
    if owner_id is not None:
        try:
            owner_id = int(owner_id)
        except (TypeError, ValueError, OverflowError) as exc:
            raise PermissionError("ID pemilik riwayat chat tidak valid.") from exc
        if owner_id < 1:
            raise PermissionError("ID pemilik riwayat chat tidak valid.")
        return owner_id

    if not _is_local_sifo_client(request):
        raise PermissionError("Login diperlukan untuk mengakses riwayat chat.")

    db = get_db()
    try:
        legacy_owners = [
            int(row[0]) for row in db.execute(
                "SELECT DISTINCT owner_id FROM chat_sessions "
                "WHERE owner_id<>0 ORDER BY owner_id"
            ).fetchall()
        ]
        # Preserve the original single-account fallback for passwordless local use.
        # More than one account is ambiguous, so never select another account.
        return legacy_owners[0] if len(legacy_owners) == 1 else 0
    finally:
        db.close()


def _chat_owner_filter(request, column="owner_id"):
    """Return an SQL owner predicate; owner 0 is visible only on loopback clients."""
    if _is_local_sifo_client(request):
        return f"{column} IN (?, 0)"
    return f"{column}=?"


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
    owner_filter = _chat_owner_filter(request, "s.owner_id")
    db = get_db()
    try:
        rows = db.execute(
            f"""SELECT s.id, s.title, s.created_at, s.updated_at,
                       (SELECT content FROM chat_messages m
                        WHERE m.conversation_id=s.id ORDER BY m.id DESC LIMIT 1) AS preview,
                       (SELECT COUNT(*) FROM chat_messages m
                        WHERE m.conversation_id=s.id) AS message_count
                FROM chat_sessions s WHERE {owner_filter} AND s.archived_at IS NULL
                ORDER BY s.updated_at DESC, s.created_at DESC""",
            (owner_id,),
        ).fetchall()
    finally:
        db.close()
    return JsonResponse({"conversations": [
        {"id": r[0], "title": r[1], "created_at": r[2], "updated_at": r[3],
         "preview": r[4] or "", "message_count": r[5]} for r in rows
    ]})


def _normalize_compression_diagnostics(stats):
    """Give legacy or intentionally skipped compression paths an explicit, truthful status."""
    normalized = dict(stats) if isinstance(stats, dict) else {}
    if isinstance(normalized.get("reason"), str) and normalized["reason"].strip():
        return normalized

    # These fields identify metadata written by chat recovery, not compressor diagnostics.
    recovery_fields = {
        "chat_model", "chat_gpu", "sifo_request_id",
        "sifo_generation_status", "sifo_progress",
    }
    payload_fields = set(normalized) - recovery_fields
    if payload_fields:
        # Older rows may contain token-usage metrics or partial compressor fields, but
        # no reason code. Do not misreport those records as a compressor failure.
        normalized["reason"] = "compression_diagnostics_not_recorded"
    else:
        # Empty compressor payloads are normal for direct media/source-reader paths.
        normalized.setdefault("mode", "not_run")
        normalized["reason"] = "compression_not_run"
        normalized.setdefault("estimated_tokens_saved", 0)
        normalized.setdefault("messages_compressed", 0)
        normalized.setdefault("summary_updated", False)
    return normalized


@require_GET
@_authenticated_api_required
def api_chat_conversation_detail(request, conversation_id):
    owner_id = _chat_owner_id(request)
    db = get_db()
    try:
        owner_filter = _chat_owner_filter(request)
        session = db.execute(
            f"SELECT id, title, owner_id FROM chat_sessions "
            f"WHERE id=? AND {owner_filter} AND archived_at IS NULL",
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
        elif compression_stats is not None:
            compression_stats = _normalize_compression_diagnostics(compression_stats)
    except (TypeError, ValueError, json.JSONDecodeError):
        compression_stats = None

    last_role = rows[-1][0] if rows else None
    last_content = rows[-1][1] if rows else ""
    last_is_pending = last_role == "assistant" and last_content in {CHAT_PENDING_EN, CHAT_PENDING_ID}
    last_is_failed = last_role == "assistant" and last_content in {
        CHAT_RETRY_EN, CHAT_RETRY_ID, CHAT_CANCELLED_EN, CHAT_CANCELLED_ID,
    }
    request_is_active = _chat_upload_is_active(int(session[2]), conversation_id)
    stored_generation_status = (
        compression_stats.get("sifo_generation_status")
        if isinstance(compression_stats, dict) else None
    )
    last_request_id = (
        str(compression_stats.get("sifo_request_id") or "")
        if isinstance(compression_stats, dict) else ""
    )
    if stored_generation_status == "processing" and request_is_active:
        generation_status = "processing"
        generation_retryable = False
    elif stored_generation_status == "retryable" or last_is_failed or (
        last_is_pending and not request_is_active
    ):
        # A pending marker with no live in-process request means the previous
        # Gunicorn worker stopped before completing the turn. It is safe to retry.
        generation_status = "retryable"
        generation_retryable = True
    elif last_is_pending and request_is_active:
        generation_status = "processing"
        generation_retryable = False
    else:
        generation_status = "complete"
        generation_retryable = False

    return JsonResponse({
        "id": session[0], "title": session[1],
        "messages": [{"role": r[0], "content": r[1],
                      "attachment_name": r[2], "created_at": r[3]} for r in rows],
        "compression": compression_stats,
        "generation_status": generation_status,
        "generation_retryable": generation_retryable,
        "last_request_id": last_request_id,
    })


@require_http_methods(["DELETE"])
@_authenticated_api_required
def api_chat_conversation_delete(request, conversation_id):
    """Hide a chat from the normal history list without deleting any stored data."""
    owner_id = _chat_owner_id(request)
    db = get_db()
    try:
        owner_filter = _chat_owner_filter(request)
        cur = db.execute(
            f"""UPDATE chat_sessions
                SET archived_at=COALESCE(archived_at,CURRENT_TIMESTAMP),
                    updated_at=CURRENT_TIMESTAMP
                WHERE id=? AND {owner_filter}""",
            (conversation_id, owner_id),
        )
        if cur.rowcount == 0:
            db.rollback()
            return _bad("Percakapan tidak ditemukan.", status=404)
        db.commit()
    finally:
        db.close()
    return JsonResponse({
        "status": "ok",
        "archived": conversation_id,
        "data_preserved": True,
        "knowledge_base_untouched": True,
    })


@require_GET
@_authenticated_api_required
def api_chat_archived_history(request):
    """List archived chats; their transcript and local-memory index stay intact."""
    owner_id = _chat_owner_id(request)
    owner_filter = _chat_owner_filter(request, "s.owner_id")
    db = get_db()
    try:
        rows = db.execute(
            f"""SELECT s.id, s.title, s.created_at, s.updated_at,
                       (SELECT content FROM chat_messages m
                        WHERE m.conversation_id=s.id ORDER BY m.id DESC LIMIT 1) AS preview,
                       (SELECT COUNT(*) FROM chat_messages m
                        WHERE m.conversation_id=s.id) AS message_count
                FROM chat_sessions s
                WHERE {owner_filter} AND s.archived_at IS NOT NULL
                ORDER BY s.archived_at DESC, s.updated_at DESC""",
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
def api_chat_shared_knowledge(request):
    """Search/list the safe answer-only knowledge layer shared by all users."""
    query = (request.GET.get("q") or "").strip()
    if len(query) > 6000:
        return _bad("Kata pencarian terlalu panjang.", status=413)
    try:
        limit = int(request.GET.get("limit") or 20)
    except (TypeError, ValueError):
        return _bad("Parameter limit tidak valid.")
    limit = max(1, min(limit, 50))

    from . import chat_memory
    db = get_db()
    try:
        if query:
            results = chat_memory.search_shared_text(db, query, limit=limit)
            items = [{
                "topic": item["question"],
                "answer": item["answer"],
                "answered_at": item.get("answered_at"),
            } for item in results]
        else:
            rows = db.execute(
                """SELECT topic, answer, answered_at
                   FROM chat_shared_answer_memory
                   WHERE eligible=1
                   ORDER BY id DESC LIMIT ?""",
                (limit,),
            ).fetchall()
            items = [
                {"topic": row[0], "answer": row[1], "answered_at": row[2]}
                for row in rows
            ]
    finally:
        db.close()
    return JsonResponse({
        "scope": "all_users",
        "knowledge": items,
        "total": len(items),
        "full_transcripts_exposed": False,
    })


@require_POST
@_authenticated_api_required
def api_chat_conversation_restore(request, conversation_id):
    """Restore an archived chat without rebuilding or deleting its memory index."""
    owner_id = _chat_owner_id(request)
    db = get_db()
    try:
        owner_filter = _chat_owner_filter(request)
        cur = db.execute(
            f"""UPDATE chat_sessions
                SET archived_at=NULL, updated_at=CURRENT_TIMESTAMP
                WHERE id=? AND {owner_filter} AND archived_at IS NOT NULL""",
            (conversation_id, owner_id),
        )
        if cur.rowcount == 0:
            db.rollback()
            return _bad("Percakapan arsip tidak ditemukan.", status=404)
        db.commit()
    finally:
        db.close()
    return JsonResponse({
        "status": "ok",
        "restored": conversation_id,
        "data_preserved": True,
    })


def _require_vulkan_gpu_acceleration(result):
    # Reusing a saved answer performs no inference and must remain available
    # even when the local GPU/Ollama service is unavailable.
    if (result.get("offline_cached") or result.get("source_fallback")
            or result.get("source_display_only")):
        # A source digest or an honest no-source notice does not invoke a model;
        # local Vulkan residency must not block displaying retrieved references.
        return None
    # The service layer is authoritative: it verifies the actual Ollama model
    # immediately after inference and marks only those results. Do not mistake
    # an absent metric on a deterministic/no-inference response for CPU fallback.
    if not result.get("_gpu_verification_required"):
        return None
    # Only local Ollama inference is subject to local Vulkan/VRAM verification.
    # Cloud and custom providers stay available and are not falsely reported as CPU.
    provider, _model = konfig_aktif()
    if not force_ollama_vulkan() or not provider_uses_local_ollama(provider):
        return None
    # The service checks the active chat model immediately after inference,
    # before self-learning can load a different Ollama model.
    gpu = result.get("gpu")
    if not ollama_manager.gpu_acceleration_active(gpu):
        percent = gpu.get("gpu_percent", 0) if isinstance(gpu, dict) else 0
        return _bad(
            "Ollama Vulkan wajib memakai GPU, tetapi alokasi VRAM untuk model chat "
            f"tidak terdeteksi (GPU {percent}%). Chat diblokir agar tidak diam-diam berjalan di CPU. "
            "Periksa OLLAMA_VULKAN=1, runner Vulkan, dan log layanan Ollama.",
            status=503,
        )
    return None


# Backward-compatible name for integrations importing the old guard.
_require_full_vulkan_gpu = _require_vulkan_gpu_acceleration


_CHAT_VIDEO_CARD_RE = re.compile(r"!\[video:[^\]]+\]\([^)]+\)", re.IGNORECASE)


def _limit_video_cards_for_chat(answer, remaining, language="id"):
    """Enforce the 50-card conversation budget on direct and AI-generated answers."""
    text = str(answer or "")
    try:
        limit = max(0, min(int(remaining), 50))
    except (TypeError, ValueError):
        limit = 0
    kept = 0
    removed = 0

    def keep_or_drop(match):
        nonlocal kept, removed
        if kept < limit:
            kept += 1
            return match.group(0)
        removed += 1
        return ""

    limited = _CHAT_VIDEO_CARD_RE.sub(keep_or_drop, text)
    if removed:
        notice = (
            f"\n\nBatas 50 video per percakapan tercapai. {removed} kartu video tambahan tidak ditampilkan."
            if not str(language or "id").lower().startswith("en")
            else f"\n\nThe 50-video limit for this chat has been reached. {removed} additional video cards were omitted."
        )
        limited = limited.rstrip() + notice
    return limited

def _build_direct_media_result(
    media_request,
    image_target=201,
    language="id",
    video_page=1,
    video_limit=50,
    video_used_count=0,
):
    """Execute a classified media lookup without entering the AI/model pipeline."""
    kind = media_request["kind"]
    query = media_request["query"]
    try:
        video_page = max(1, min(int(video_page), 2))
    except (TypeError, ValueError):
        video_page = 1
    try:
        video_limit = max(0, min(int(video_limit), 50))
        video_used_count = max(0, min(int(video_used_count), 50))
    except (TypeError, ValueError):
        video_limit, video_used_count = 0, 0

    media_has_next_page = False
    media_remaining = 0
    if kind == "image":
        media_answer = tool_image_search(query, max_results=image_target)
        media_count = media_answer.count("/images/photo-")
        media_target_count = image_target
        fallback_id = "Tidak ada foto yang berhasil ditemukan dan diunduh dari web."
        fallback_en = "No photos could be found and downloaded from the web."
    elif kind == "audio":
        media_answer = tool_audio_search(query, max_results=12)
        media_count = media_answer.count("![audio:")
        media_target_count = 0
        fallback_id = "Tidak ada hasil audio yang bisa diputar dari sumber yang didukung."
        fallback_en = "No playable audio results were found on supported sources."
    else:
        media_target_count = 50
        if video_limit <= 0:
            media_answer = (
                "Batas 50 video untuk percakapan ini sudah tercapai. Mulai percakapan baru untuk mencari video lagi."
                if not str(language or "id").lower().startswith("en")
                else "This chat has reached its 50-video limit. Start a new chat to search for more videos."
            )
        else:
            media_answer = tool_video_search(
                query,
                max_results=video_limit,
                page=video_page,
            )
        media_count = media_answer.count("![video:")
        media_remaining = max(0, 50 - video_used_count - media_count)
        media_has_next_page = (
            video_page == 1 and media_count >= 30 and media_remaining > 0
        )
        fallback_id = "Tidak ada video YouTube yang tersedia saat ini, dan tidak ada hasil cadangan yang bisa diputar."
        fallback_en = "No YouTube videos are available right now, and no playable fallback results were found."
    if not media_answer:
        media_answer = fallback_en if str(language or "id").lower().startswith("en") else fallback_id
    return {
        "jawaban": media_answer,
        "otak": "SIFO Direct Web Media · tanpa AI",
        "gpu": None,
        "compression": {},
        "media_only": True,
        "media_kind": kind,
        "media_count": media_count,
        "media_target": media_target_count,
        "media_archive": "/archive/" in media_answer,
        "media_query": query if kind == "video" else "",
        "media_page": int(video_page) if kind == "video" else 1,
        "media_video_total_limit": 50 if kind == "video" else 0,
        "media_video_chat_count": min(50, video_used_count + media_count) if kind == "video" else 0,
        "media_video_remaining": media_remaining,
        "media_has_next_page": media_has_next_page,
    }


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
        media_request = detect_direct_media_search_request(pesan)
        if media_request:
            hasil = _build_direct_media_result(
                media_request, image_target=201, language=data.get("language", "id"),
                video_page=data.get("media_page", 1),
            )
        else:
            try:
                memory_owner_id = _chat_owner_id(request)
            except PermissionError:
                memory_owner_id = None
            hasil = proses_chat_ai(
                pesan, riwayat,
                response_language=data.get("language", "id"),
                chat_owner_id=memory_owner_id,
            )
    except Exception as exc:
        return _bad(f"Chat gagal diproses: {exc}", status=502)
    gpu_error = None if hasil.get("media_only") else _require_full_vulkan_gpu(hasil)
    if gpu_error is not None:
        return gpu_error
    hasil.pop("_compression_state", None)
    hasil.pop("_gpu_verification_required", None)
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

    cache_key = _karaoke_request_key(data["teks"], language, voice_id, engine)
    mode, cached_result, active = _reserve_karaoke_request(cache_key)
    if mode == "cached":
        wav, timeline = cached_result
        return _karaoke_json_response(wav, timeline, engine, voice_id, language, "HIT")

    if mode == "waiting":
        if not active["event"].wait(_TTS_IN_FLIGHT_WAIT_SECONDS):
            return _bad(
                "Sintesis TTS yang sama masih berjalan di server. Sambungkan kembali lalu tekan Dengarkan lagi.",
                status=503,
            )
        completed = active.get("result")
        if completed is None:
            return _bad(
                "Sintesis TTS sebelumnya gagal sebelum selesai. Tekan Dengarkan lagi untuk mencoba ulang.",
                status=503,
            )
        wav, timeline = completed
        return _karaoke_json_response(wav, timeline, engine, voice_id, language, "SHARED")

    completed_result = None
    try:
        wav, timeline = media_engine.karaoke_wav(
            data["teks"],
            language,
            voice_id,
            engine=engine,
        )
        completed_result = (wav, timeline)
        _store_karaoke_cache(cache_key, wav, timeline)
        return _karaoke_json_response(wav, timeline, engine, voice_id, language, "MISS")
    except RuntimeError as e:
        return _bad(str(e), status=503)
    except ValueError as e:
        return _bad(str(e))
    except Exception as e:
        logger.exception("%s karaoke synthesis failed", engine)
        return _bad(f"Gagal membuat audio karaoke dengan {engine}: {e}", status=503)
    finally:
        _finish_karaoke_request(cache_key, active, completed_result)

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
def api_media_search_image(request, asset_id, filename):
    resolved = resolve_media_search_image(asset_id, filename)
    if not resolved:
        return _bad("Foto tidak ditemukan atau sudah kedaluwarsa.", status=404)
    path, content_type = resolved
    download = request.GET.get("download") == "1"
    if download:
        response = FileResponse(
            path.open("rb"),
            content_type=content_type,
            as_attachment=True,
            filename=path.name,
        )
    else:
        response = FileResponse(path.open("rb"), content_type=content_type)
        response["Content-Disposition"] = "inline"
    response["Cache-Control"] = "private, max-age=3600"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@require_GET
@_authenticated_api_required
def api_youtube_media_stream(request, video_id):
    """Stream a public YouTube video through SIFO with native HTML5 range seeking."""
    if not _YOUTUBE_VIDEO_ID_RE.fullmatch(str(video_id or "")):
        return _bad("ID video YouTube tidak valid.")
    media_kind = (request.GET.get("kind") or "video").strip().lower()
    if media_kind not in {"video", "audio"}:
        return _bad("Jenis media tidak valid.")

    range_header = request.headers.get("Range", "").strip()
    if range_header and not re.fullmatch(r"bytes=\d*-\d*", range_header):
        return _bad("Range video tidak valid.")

    try:
        stream = _get_youtube_stream_format(video_id, media_kind)
        request_headers = dict(stream.get("headers") or {})
        if range_header:
            request_headers["Range"] = range_header
        upstream = requests.get(
            stream["url"],
            headers=request_headers,
            stream=True,
            timeout=(10, 30),
        )
        if upstream.status_code == 403:
            upstream.close()
            _youtube_stream_cache_clear(video_id, media_kind)
            stream = _get_youtube_stream_format(video_id, media_kind)
            request_headers = dict(stream.get("headers") or {})
            if range_header:
                request_headers["Range"] = range_header
            upstream = requests.get(
                stream["url"],
                headers=request_headers,
                stream=True,
                timeout=(10, 30),
            )
        if upstream.status_code not in {200, 206, 416}:
            status = upstream.status_code
            upstream.close()
            return _bad(
                "Sumber video menolak stream (HTTP {}).".format(status),
                status=502,
            )
        if upstream.status_code == 416:
            response = HttpResponse(status=416)
            content_range = upstream.headers.get("Content-Range")
            if content_range:
                response["Content-Range"] = content_range
            upstream.close()
        else:
            def stream_chunks():
                try:
                    for chunk in upstream.iter_content(chunk_size=64 * 1024):
                        if chunk:
                            yield chunk
                finally:
                    upstream.close()

            response = StreamingHttpResponse(
                stream_chunks(),
                status=upstream.status_code,
                content_type=upstream.headers.get("Content-Type") or stream["mime_type"],
            )
            for header in (
                "Content-Length", "Content-Range", "Accept-Ranges",
                "ETag", "Last-Modified",
            ):
                value = upstream.headers.get(header)
                if value:
                    response[header] = value
            response["Accept-Ranges"] = response.get("Accept-Ranges", "bytes")
        response["Content-Disposition"] = "inline"
        response["Cache-Control"] = "private, no-store"
        response["Vary"] = "Cookie, Range"
        response["X-Content-Type-Options"] = "nosniff"
        response["X-Accel-Buffering"] = "no"
        return response
    except ValueError as exc:
        return _bad(str(exc))
    except Exception as exc:
        logger.warning(
            "YouTube stream proxy failed for %s: %s",
            video_id,
            exc.__class__.__name__,
        )
        return _bad(
            "Stream YouTube gagal diambil. Video mungkin tidak publik, dibatasi, "
            "atau sementara tidak tersedia.",
            status=503,
        )


@require_GET
@_authenticated_api_required
def api_media_search_archive(request, asset_id):
    path = resolve_media_search_archive(asset_id)
    if not path:
        return _bad("Arsip foto 7z tidak ditemukan atau sudah kedaluwarsa.", status=404)
    archive_suffix = path.suffix.lower()
    archive_type = (
        "application/x-7z-compressed"
        if archive_suffix == ".7z"
        else "application/zip"
    )
    response = FileResponse(
        path.open("rb"),
        content_type=archive_type,
        as_attachment=True,
        filename=f"foto-{asset_id[:8]}{archive_suffix}",
    )
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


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

@require_GET
@_authenticated_api_required
def api_chat_progress(request):
    """Return live progress only to the owner of the active conversation."""
    owner_id = _chat_owner_id(request)
    conversation_id = (request.GET.get("conversation_id") or "").strip()
    request_id = (request.GET.get("request_id") or "").strip()
    try:
        conversation_id = uuid.UUID(conversation_id).hex
    except (ValueError, AttributeError, TypeError):
        return _bad("ID percakapan tidak valid.")
    if not request_id or len(request_id) > 80:
        return _bad("ID permintaan chat tidak valid.")
    db = get_db()
    try:
        owner_filter = _chat_owner_filter(request)
        owned = db.execute(
            f"SELECT owner_id FROM chat_sessions WHERE id=? AND {owner_filter}",
            (conversation_id, owner_id),
        ).fetchone()
        if not owned:
            return _bad("Percakapan tidak ditemukan.", status=404)
        session_owner_id = int(owned[0])
        row = db.execute(
            "SELECT last_stats_json FROM chat_context_state WHERE conversation_id=?",
            (conversation_id,),
        ).fetchone()
        try:
            stats = json.loads(row[0] or "{}") if row else {}
        except (TypeError, ValueError, json.JSONDecodeError):
            stats = {}
        if not isinstance(stats, dict) or stats.get("sifo_request_id") != request_id:
            return JsonResponse({"active": False, "stage": "unknown", "detail": ""})
        progress = stats.get("sifo_progress") or {}
        active = stats.get("sifo_generation_status") == "processing" and _chat_upload_is_active(session_owner_id, conversation_id)
        return JsonResponse({
            "active": active,
            "stage": str(progress.get("stage") or ("processing" if active else "complete")),
            "detail": str(progress.get("detail") or ""),
            "started_at": progress.get("started_at"),
            "updated_at": progress.get("updated_at"),
            "events": progress.get("events") if isinstance(progress.get("events"), list) else [],
        })
    finally:
        db.close()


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
    """Run one chat turn while persisting its identity and pending transcript first."""
    owner_id = _chat_owner_id(request)
    pesan = (request.POST.get("message") or "").strip()
    original_message = pesan
    raw_conversation_id = (request.POST.get("conversation_id") or "").strip()
    is_retry = request.POST.get("retry") == "1"
    retry_of_request_id = (request.POST.get("retry_of_request_id") or "").strip()
    berkas = request.FILES.get("file")

    if retry_of_request_id and (len(retry_of_request_id) > 80 or not all(ch.isalnum() or ch in "-_" for ch in retry_of_request_id)):
        return _bad("ID permintaan asal untuk retry tidak valid.")
    if is_retry and not raw_conversation_id:
        return _bad("Retry membutuhkan ID percakapan yang tersimpan.")
    if is_retry and berkas:
        return _bad("Retry otomatis untuk pesan dengan lampiran belum didukung. Kirim ulang pesan beserta lampirannya.")
    if not is_retry and not pesan and not berkas:
        return _bad("Pesan atau berkas wajib diisi.")
    if len(pesan) > 20000:
        return _bad("Pesan terlalu panjang (maksimum 20.000 karakter).", status=413)

    try:
        conversation_id = uuid.UUID(raw_conversation_id).hex if raw_conversation_id else uuid.uuid4().hex
    except (ValueError, AttributeError, TypeError):
        return _bad("ID percakapan tidak valid.")

    request_id = (request.POST.get("request_id") or uuid.uuid4().hex).strip()
    if not request_id or len(request_id) > 80 or not all(ch.isalnum() or ch in "-_" for ch in request_id):
        return _bad("ID permintaan chat tidak valid.")

    if berkas:
        if berkas.size > media_engine.MAX_UPLOAD:
            return _bad(f"Berkas melebihi batas {media_engine.MAX_UPLOAD // (1024 * 1024)} MB.", status=413)
        try:
            hasil_upload = media_engine.simpan_file(berkas.name, berkas.read(media_engine.MAX_UPLOAD + 1))
            konteks = media_engine.konteks_file_untuk_chat(hasil_upload["nama"])
            pesan = f"{pesan}\n\n{konteks}".strip()
        except (ValueError, OSError) as exc:
            return _bad(f"Upload gagal: {exc}")

    slot = _claim_chat_upload(owner_id, conversation_id)
    if slot is None:
        return JsonResponse({
            "error": "Permintaan untuk percakapan ini masih berjalan. Muat ulang riwayat sebelum mencoba lagi.",
            "conversation_id": conversation_id,
            "retryable": False,
        }, status=409)

    language = (request.POST.get("language", "id") or "id").strip().lower()
    english = language.startswith("en")
    pending_text = CHAT_PENDING_EN if english else CHAT_PENDING_ID
    retry_text = CHAT_RETRY_EN if english else CHAT_RETRY_ID
    cancelled_text = CHAT_CANCELLED_EN if english else CHAT_CANCELLED_ID
    stored_user_message = original_message or (f"Lampiran: {berkas.name}" if berkas else "")

    try:
        # The browser may choose a UUID before sending. Create the session now,
        # so a lost HTTP response never hides the conversation from its owner.
        db = get_db()
        try:
            session = db.execute(
                "SELECT owner_id, archived_at FROM chat_sessions WHERE id=?",
                (conversation_id,),
            ).fetchone()
            create_session = session is None
            if session:
                session_owner_id = int(session[0])
                local_legacy_session = _is_local_sifo_client(request) and session_owner_id == 0
                if (session_owner_id != int(owner_id) and not local_legacy_session) or session[1] is not None:
                    return _bad("Percakapan tidak ditemukan.", status=404)
                if local_legacy_session and int(owner_id) != 0:
                    # Claim only the selected local legacy conversation when the
                    # local user continues it; never bulk-migrate owner-0 history.
                    db.execute(
                        "UPDATE chat_sessions SET owner_id=? WHERE id=? AND owner_id=0",
                        (int(owner_id), conversation_id),
                    )
                    db.commit()
            else:
                # A retry can reach SIFO even when the original POST never arrived.
                # In that case this is a new persisted turn, not a retry of missing rows.
                if is_retry:
                    is_retry = False
            is_new_conversation = create_session
        finally:
            db.close()

        # The server-side SQLite transcript is authoritative. Load it before
        # generation, but never wait for the model while holding a DB connection.
        riwayat = []
        summary_context = ""
        summary_through = 0
        retry_assistant_id = None
        if not is_new_conversation:
            db = get_db()
            try:
                rows = db.execute(
                    """SELECT id, role, content, attachment_name FROM chat_messages
                       WHERE conversation_id=? ORDER BY id""",
                    (conversation_id,),
                ).fetchall()
                state = db.execute(
                    """SELECT summary, through_message_id, last_stats_json
                       FROM chat_context_state WHERE conversation_id=?""",
                    (conversation_id,),
                ).fetchone()
            finally:
                db.close()

            saved_request_id = ""
            if state:
                try:
                    saved_stats = json.loads(state[2] or "{}")
                    if isinstance(saved_stats, dict):
                        saved_request_id = str(saved_stats.get("sifo_request_id") or "")
                except (TypeError, ValueError, json.JSONDecodeError):
                    saved_request_id = ""

            if is_retry and retry_of_request_id and saved_request_id and retry_of_request_id != saved_request_id:
                # The browser's original POST never reached this turn, or this
                # conversation has since advanced. Treat it as a new message.
                is_retry = False

            if is_retry:
                if not rows:
                    is_retry = False
                    is_new_conversation = True
                    history_rows = []
                elif (
                    len(rows) >= 2
                    and rows[-2][1] == "user"
                    and rows[-1][1] == "assistant"
                    and rows[-2][2] == original_message
                ):
                    if rows[-2][3]:
                        return _bad(
                            "Retry otomatis untuk pesan dengan lampiran belum didukung. Kirim ulang pesan beserta lampirannya."
                        )
                    retry_assistant_id = int(rows[-1][0])
                    stored_user_message = rows[-2][2]
                    original_message = stored_user_message
                    history_rows = rows[:-2]
                else:
                    # The original request may have failed before reaching SIFO.
                    # Do not accidentally retry the previous completed assistant turn.
                    is_retry = False
                    history_rows = rows
            else:
                history_rows = rows

            riwayat = [
                {"id": row[0], "role": row[1], "content": row[2]}
                for row in history_rows
            ]
            if state:
                summary_context = state[0] or ""
                summary_through = state[1] or 0

        # Persist user input and a retryable assistant placeholder BEFORE any
        # research/provider call. A browser disconnect can now recover by ID.
        db = get_db()
        try:
            if create_session:
                initial_title = (
                    str(stored_user_message or "Percakapan dengan lampiran")
                    .replace("\n", " ").strip()[:72] or "Percakapan baru"
                )
                db.execute(
                    "INSERT INTO chat_sessions(id, owner_id, title) VALUES(?,?,?)",
                    (conversation_id, owner_id, initial_title),
                )
            if is_retry:
                updated = db.execute(
                    """UPDATE chat_messages SET content=?
                       WHERE id=? AND conversation_id=? AND role='assistant'""",
                    (pending_text, retry_assistant_id, conversation_id),
                )
                if updated.rowcount != 1:
                    return _bad("Jawaban terakhir berubah sebelum retry dimulai. Muat ulang percakapan.", status=409)
                assistant_message_id = retry_assistant_id
            else:
                db.execute(
                    """INSERT INTO chat_messages(conversation_id, role, content, attachment_name)
                       VALUES(?, 'user', ?, ?)""",
                    (conversation_id, stored_user_message, berkas.name if berkas else None),
                )
                assistant_cursor = db.execute(
                    "INSERT INTO chat_messages(conversation_id, role, content) VALUES(?, 'assistant', ?)",
                    (conversation_id, pending_text),
                )
                assistant_message_id = int(assistant_cursor.lastrowid)
            _set_chat_generation_metadata(
                db, conversation_id, request_id, "processing"
            )
            db.commit()
        finally:
            db.close()

        def report_progress(stage, detail=""):
            try:
                _set_chat_progress(owner_id, conversation_id, request_id, stage, detail)
            except Exception:
                logger.exception("Could not persist chat progress stage %s", stage)

        report_progress(
            "routing",
            "Checking the request type and selecting a processing workflow."
            if str(language or "id").lower().startswith("en")
            else "Memeriksa jenis permintaan dan memilih alur pemrosesan.",
        )
        try:
            # A URL-only chat turn uses the browser-style HTML reader, not AI research.
            direct_page = re.fullmatch(
                r"\s*(?:(?:buka|tampilkan|lihat|kunjungi|open|show|visit)\s+)?"
                r"(https?://[^\s<>\"]+)\s*",
                original_message,
                flags=re.IGNORECASE,
            ) if not berkas and not is_retry else None
            media_request = detect_direct_media_search_request(original_message) if not berkas else None
            video_used_count = sum(
                str(item.get("content") or "").count("![video:")
                for item in riwayat
                if item.get("role") == "assistant"
            )
            video_remaining = max(0, 50 - video_used_count)
            if direct_page:
                page_url = direct_page.group(1).rstrip(".,;)")
                hasil = {
                    "jawaban": f"[[SIFO_WEB_PAGE_URL:{page_url}]]",
                    "otak": "SIFO HTML Reader · tanpa AI",
                    "gpu": None,
                    "compression": {},
                    "web_viewer": True,
                }
            elif media_request:
                kind = media_request["kind"]
                report_progress(
                    "media_search",
                    (
                        "Searching web audio and preparing inline players without AI inference."
                        if kind == "audio" and language.startswith("en")
                        else "Searching web videos and preparing inline players without AI inference."
                        if kind == "video" and language.startswith("en")
                        else "Searching and downloading photos directly from the web without AI inference."
                        if kind == "image" and language.startswith("en")
                        else "Mencari audio di web dan menyiapkan pemutar langsung tanpa AI."
                        if kind == "audio"
                        else "Mencari video di web dan menyiapkan pemutar langsung tanpa AI."
                        if kind == "video"
                        else "Mencari dan mengunduh foto langsung dari web tanpa pemanggilan AI."
                    )
                )
                hasil = _build_direct_media_result(
                    media_request,
                    image_target=201,
                    language=language,
                    video_page=request.POST.get("media_page", "1"),
                    video_limit=video_remaining,
                    video_used_count=video_used_count,
                )
                report_progress(
                    "media_playback" if kind in {"video", "audio"} else "media_download",
                    (
                        f"{hasil['media_count']} playable media results collected."
                        if language.startswith("en") and kind in {"video", "audio"}
                        else f"{hasil['media_count']} pemutar media siap ditampilkan di chat."
                        if kind in {"video", "audio"}
                        else f"{hasil['media_count']} foto berhasil diunduh dan divalidasi."
                    )
                )
            else:
                with ollama_request_scope(owner_id, request_id):
                    hasil = proses_chat_ai(
                        pesan, riwayat, summary_context, summary_through,
                        response_language=language,
                        chat_owner_id=owner_id,
                        chat_conversation_id=conversation_id,
                        progress_callback=report_progress,
                        progress_language=language,
                    )
        except OllamaRequestCancelled:
            try:
                _persist_chat_assistant_status(conversation_id, assistant_message_id, cancelled_text, request_id, "retryable")
            except Exception:
                logger.exception("Could not persist cancelled chat status for %s", conversation_id)
            return JsonResponse({
                "cancelled": True,
                "error": cancelled_text,
                "conversation_id": conversation_id,
                "retryable": True,
            }, status=409)
        except Exception as exc:
            logger.exception("Chat generation failed for conversation %s", conversation_id)
            try:
                _persist_chat_assistant_status(conversation_id, assistant_message_id, retry_text, request_id, "retryable")
            except Exception:
                logger.exception("Could not persist failed chat status for %s", conversation_id)
            return JsonResponse({
                "error": f"Chat gagal diproses: {exc}",
                "conversation_id": conversation_id,
                "retryable": True,
            }, status=502)

        gpu_error = None if hasil.get("web_viewer") or hasil.get("media_only") else _require_full_vulkan_gpu(hasil)
        if gpu_error is not None:
            try:
                _persist_chat_assistant_status(conversation_id, assistant_message_id, retry_text, request_id, "retryable")
            except Exception:
                logger.exception("Could not persist Vulkan failure status for %s", conversation_id)
            return gpu_error

        report_progress("finalizing", "Menyimpan jawaban dan memperbarui indeks pengetahuan.")
        compression_state = hasil.pop("_compression_state", None)
        answer = hasil.get("jawaban") or hasil.get("response") or ""
        if not isinstance(answer, str):
            answer = str(answer)
        answer = _limit_video_cards_for_chat(
            answer,
            max(0, 50 - video_used_count),
            language=language,
        )

        db = get_db()
        try:
            updated = db.execute(
                """UPDATE chat_messages SET content=?
                   WHERE id=? AND conversation_id=? AND role='assistant'""",
                (answer, assistant_message_id, conversation_id),
            )
            if updated.rowcount != 1:
                raise RuntimeError("Pesan jawaban sementara tidak ditemukan; transkrip tidak dapat diselesaikan.")
            compression_stats = _normalize_compression_diagnostics(hasil.get("compression"))
            compression_stats["chat_model"] = hasil.get("otak")
            compression_stats["chat_gpu"] = hasil.get("gpu")
            compression_stats["sifo_request_id"] = request_id
            compression_stats["sifo_generation_status"] = "complete"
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

            # Commit the private transcript first. If shared indexing fails, the
            # original chat answer remains safely saved and usable by its owner.
            db.commit()
            shared_knowledge_indexed = False
            if not hasil.get("media_only"):
                try:
                    from . import chat_memory
                    shared_knowledge_indexed = chat_memory.sync_shared_answer_for_assistant(
                        db, assistant_message_id
                    )
                    db.commit()
                except Exception:
                    db.rollback()
                    logger.exception("Could not update the shared chat-knowledge index")
        finally:
            db.close()

        hasil["compression"] = compression_stats
        hasil["conversation_id"] = conversation_id
        hasil["memori_bersama"] = {
            "diindeks": bool(shared_knowledge_indexed),
            "cakupan": "semua pengguna" if shared_knowledge_indexed else "privat atau belum layak dibagikan",
        }
        return JsonResponse(hasil)
    finally:
        _release_chat_upload(slot)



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


@require_GET
@xframe_options_exempt
@_authenticated_api_required
def api_web_reader(request):
    """Return the archived original page HTML for safe inline rendering inside its AI chat message."""
    source_token = (request.GET.get("source_id") or "").strip()
    if source_token:
        try:
            owner_id = _chat_owner_id(request)
        except PermissionError:
            return _bad("Login diperlukan untuk membuka sumber riset.", status=401)
        source = get_cached_web_research_source(source_token, owner_id)
        if not source:
            return _bad(
                "Salinan sementara tidak ditemukan, sudah kedaluwarsa, atau bukan milik akun ini. Buka situs sumber aslinya.",
                status=404,
            )
        raw_html = bytes(source.get("html_bytes") or b"")
        if not raw_html:
            return _bad("Salinan HTML asli kosong.", status=404)
        content_type = str(source.get("content_type") or "text/html; charset=utf-8")
        content_type = re.sub(r"[\r\n].*$", "", content_type).strip()
        media_type = content_type.split(";", 1)[0].strip().lower()
        if media_type not in {"text/html", "application/xhtml+xml", "text/plain"}:
            return _bad("Jenis konten sumber tidak dapat ditampilkan dalam pembaca web.", status=415)

        # Send the exact archived bytes. The inline chat renderer resolves relative
        # assets against the source URL without modifying the saved HTML response.
        response = HttpResponse(raw_html, content_type=content_type)
        response["Content-Security-Policy"] = (
            "sandbox allow-same-origin; default-src 'none'; img-src https: http: data: blob:; "
            "style-src https: http: 'unsafe-inline'; font-src https: http: data:; "
            "media-src https: http: data:; script-src 'none'; object-src 'none'; "
            "frame-src 'none'; connect-src 'none'; form-action 'none'; "
            "frame-ancestors 'self'; base-uri https: http:"
        )
        response["X-Frame-Options"] = "SAMEORIGIN"
        response["X-Content-Type-Options"] = "nosniff"
        response["Referrer-Policy"] = "no-referrer"
        response["Cache-Control"] = "private, no-store"
        response["Content-Disposition"] = "inline"
        return response

    """Fetch a public page and return its sanitized original HTML for native rendering."""
    raw_url = (request.GET.get("url") or "").strip()
    try:
        parsed = urlsplit(raw_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
            return _bad("URL halaman harus berupa alamat HTTP/HTTPS publik.", status=400)
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (X11; Linux x86_64; rv:128.0) "
                "Gecko/20100101 Firefox/128.0"
            ),
            "Accept": "text/html,application/xhtml+xml",
        }
        final_url = raw_url
        response = None
        for _redirect in range(6):
            parsed_hop = urlsplit(final_url)
            host = (parsed_hop.hostname or "").rstrip(".").lower()
            if (
                parsed_hop.scheme not in {"http", "https"}
                or not host
                or host in {"localhost", "localhost.localdomain"}
                or host.endswith((".localhost", ".local", ".internal"))
            ):
                return _bad("Web Reader hanya dapat membuka alamat web publik.", status=400)
            try:
                addresses = {
                    item[4][0]
                    for item in socket.getaddrinfo(
                        host,
                        parsed_hop.port or (443 if parsed_hop.scheme == "https" else 80),
                        type=socket.SOCK_STREAM,
                    )
                }
                if not addresses or any(
                    not ipaddress.ip_address(addr).is_global for addr in addresses
                ):
                    return _bad("Web Reader hanya dapat membuka alamat IP publik.", status=400)
            except (OSError, ValueError):
                return _bad("Nama host tidak dapat ditemukan.", status=400)
            response = requests.get(
                final_url,
                headers=headers,
                timeout=(8, 25),
                allow_redirects=False,
                stream=True,
            )
            if response.status_code in {301, 302, 303, 307, 308}:
                location = response.headers.get("Location")
                response.close()
                if not location:
                    return _bad("Pengalihan halaman tidak memiliki tujuan.", status=502)
                final_url = urljoin(final_url, location)
                continue
            break
        else:
            return _bad("Terlalu banyak pengalihan halaman web.", status=502)

        try:
            response.raise_for_status()
            chunks = []
            total = 0
            for chunk in response.iter_content(64 * 1024):
                if not chunk:
                    continue
                total += len(chunk)
                if total > 15 * 1024 * 1024:
                    return _bad("Halaman terlalu besar untuk dibaca langsung (maksimum 15 MB).", status=413)
                chunks.append(chunk)
            source_html = b"".join(chunks).decode(response.encoding or "utf-8", errors="replace")
        finally:
            response.close()

        # Preserve the source site's original DOM, stylesheets, layout, images,
        # captions, tables, and typography. The iframe is sandboxed without
        # script permission, so executable page code is deliberately removed.
        soup = BeautifulSoup(source_html, "html.parser")
        for node in soup.find_all([
            "script", "iframe", "object", "embed", "form", "input", "button",
        ]):
            node.decompose()
        for node in soup.find_all("meta"):
            if str(node.get("http-equiv") or "").casefold() in {
                "refresh", "content-security-policy",
            }:
                node.decompose()
        for node in soup.find_all("base"):
            node.decompose()

        for node in soup.find_all(True):
            if node.name in {"img", "source"}:
                # Promote common lazy-load attributes before resolving URLs.
                # Some sites put a transparent placeholder in src and the
                # actual media URL in data-src/data-original/data-srcset.
                lazy_src = (
                    node.get("data-src")
                    or node.get("data-original")
                    or node.get("data-lazy-src")
                )
                lazy_srcset = node.get("data-srcset")
                if lazy_src:
                    node["src"] = lazy_src
                if lazy_srcset:
                    node["srcset"] = lazy_srcset
                for attr in ("data-src", "data-original", "data-lazy-src", "data-srcset"):
                    node.attrs.pop(attr, None)

            for attr in list(node.attrs):
                lowered = attr.lower()
                if lowered.startswith("on") or lowered in {
                    "srcdoc", "formaction", "action",
                }:
                    del node.attrs[attr]

            for attr in ("src", "href", "poster", "xlink:href"):
                value = node.get(attr)
                if value:
                    absolute = urljoin(final_url, str(value))
                    scheme = urlsplit(absolute).scheme.casefold()
                    allowed = {"http", "https", "mailto", "tel"} if attr == "href" else {"http", "https"}
                    if attr == "src" and node.name in {"img", "source"} and str(value).startswith("data:image/"):
                        allowed.add("data")
                    if scheme in allowed:
                        node[attr] = absolute
                    else:
                        del node.attrs[attr]

            if node.name == "img":
                if not node.get("src"):
                    first_candidate = str(node.get("srcset") or "").split(",", 1)[0].strip()
                    fallback_src = first_candidate.split(" ", 1)[0] if first_candidate else ""
                    if fallback_src and urlsplit(urljoin(final_url, fallback_src)).scheme in {"http", "https"}:
                        node["src"] = urljoin(final_url, fallback_src)
                node["loading"] = "lazy"

        if soup.html is None:
            wrapper = soup.new_tag("html")
            for child in list(soup.contents):
                wrapper.append(child.extract())
            soup.append(wrapper)
        if soup.head is None:
            soup.html.insert(0, soup.new_tag("head"))
        title = soup.title.get_text(" ", strip=True) if soup.title else (parsed.hostname or "Halaman web")
        if soup.title is None:
            title_tag = soup.new_tag("title")
            title_tag.string = title
            soup.head.insert(0, title_tag)
        base_tag = soup.new_tag("base", href=final_url)
        soup.head.insert(0, base_tag)
        if not soup.find("meta", attrs={"charset": True}):
            soup.head.insert(1, soup.new_tag("meta", charset="utf-8"))
        if not soup.find("meta", attrs={"name": "viewport"}):
            soup.head.insert(2, soup.new_tag(
                "meta",
                attrs={"name": "viewport", "content": "width=device-width, initial-scale=1"},
            ))
        # Keep source stylesheets intact; only add safety rails for overflowing media.
        reader_style = soup.new_tag("style", attrs={"data-sifo-reader": "true"})
        reader_style.string = (
            "img,video{max-width:100%;height:auto}"
            "pre,table{max-width:100%;overflow:auto}"
        )
        soup.head.append(reader_style)

        reader_html = "<!doctype html>" + str(soup)
        return JsonResponse({
            "url": final_url,
            "title": title,
            "html": reader_html,
            "reader": "Sanitized original HTML",
        })
    except requests.RequestException as exc:
        return _bad(f"Halaman web gagal diambil: {exc.__class__.__name__}", status=502)
    except Exception as exc:
        logger.exception("Web Reader failed for %s", raw_url)
        return _bad(f"HTML halaman tidak dapat dibaca: {exc.__class__.__name__}", status=502)
