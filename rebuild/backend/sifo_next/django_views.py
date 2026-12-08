"""Authenticated Django adapter for the isolated SIFO Next services.

Import this URL module only after installing Django in the host application.
Legacy SIFO routes and database are not modified by this adapter.
"""
from __future__ import annotations

import json
import os
import threading
from functools import wraps
from pathlib import Path

from django.contrib.auth.decorators import login_required
from django.http import FileResponse, JsonResponse
from django.views.decorators.http import require_GET, require_POST

from .collaborator import Collaborator
from .providers import ProviderConfig, ProviderRouter
from .provider_vault import ProviderVault
from .storage import Store
from .workbench import Workbench
from .voice import VoiceService, VoiceError
from . import model_matrix

_lock = threading.RLock()
_store = None
_collaborator = None
_provider_vault = None


def _database_path() -> Path:
    configured = os.getenv("SIFO_NEXT_DB_PATH", "").strip()
    if configured:
        return Path(configured).expanduser()
    from django.conf import settings
    return Path(settings.BASE_DIR) / "var" / "sifo-next.sqlite3"


def _get_store() -> Store:
    global _store
    with _lock:
        path = _database_path()
        if _store is None or _store.database != str(path):
            _store = Store(path)
        return _store


def _get_provider_vault() -> ProviderVault:
    global _provider_vault
    with _lock:
        database = _database_path()
        key_path = Path(os.getenv("SIFO_NEXT_PROVIDER_VAULT_KEY_PATH", "")).expanduser() if os.getenv("SIFO_NEXT_PROVIDER_VAULT_KEY_PATH") else database.parent / "provider-vault.key"
        if _provider_vault is None or _provider_vault.database != str(database) or _provider_vault.key_file != key_path:
            _provider_vault = ProviderVault(database, key_path)
        return _provider_vault


def _get_router() -> ProviderRouter:
    configs = []
    raw = os.getenv("SIFO_NEXT_PROVIDERS_JSON", "").strip()
    environment_error = None
    if raw:
        try:
            items = json.loads(raw)
        except json.JSONDecodeError:
            raise ValueError("SIFO_NEXT_PROVIDERS_JSON bukan JSON valid.") from None
        if not isinstance(items, list) or not items:
            raise ValueError("SIFO_NEXT_PROVIDERS_JSON harus berupa array provider.")
        for item in items:
            if not isinstance(item, dict):
                raise ValueError("Konfigurasi provider harus berupa objek.")
            configs.append(ProviderConfig(
                provider_id=str(item.get("id", "")).strip(),
                base_url=str(item.get("base_url", "")).rstrip("/"),
                api_key=str(item.get("api_key", "")),
                timeout=float(item.get("timeout", 90)),
                protocol=str(item.get("protocol", "auto")).strip().lower(),
            ))
    else:
        try:
            configs.append(ProviderConfig.from_environment())
        except ValueError as exc:
            environment_error = exc
    stored = _get_provider_vault().configs()
    stored_ids = {item.provider_id for item in stored}
    configs = [item for item in configs if item.provider_id not in stored_ids]
    configs.extend(stored)
    if not configs:
        raise environment_error or ValueError("Belum ada provider. Tambahkan profil atau konfigurasi environment.")
    return ProviderRouter(configs)


def _get_collaborator() -> Collaborator:
    global _collaborator
    with _lock:
        store = _get_store()
        if _collaborator is None or _collaborator.database != store.database:
            _collaborator = Collaborator(store.database, lambda model, messages: _get_router().chat(model, messages))
        return _collaborator


def _data_directory() -> Path:
    configured = os.getenv("SIFO_NEXT_DATA_DIR", "").strip()
    return Path(configured).expanduser() if configured else _database_path().parent / "sifo-next-data"


def _get_workbench() -> Workbench:
    store = _get_store()
    return Workbench(store.database, _data_directory())


def _get_voice() -> VoiceService:
    return VoiceService(_data_directory())


@login_required(login_url="/accounts/login/")
@require_GET
def model_matrix_summary(request):
    return JsonResponse(model_matrix.summary())


@login_required(login_url="/accounts/login/")
@require_POST
def model_matrix_pull(request):
    data = _body(request)
    if data is None:
        return _error("Body JSON tidak valid.")
    try:
        return JsonResponse({"ok": True, "pull": model_matrix.pull(data.get("model"))}, status=202)
    except (ValueError, RuntimeError) as exc:
        return _error(str(exc), 409)


@login_required(login_url="/accounts/login/")
@require_POST
def model_matrix_delete(request):
    data = _body(request)
    if data is None:
        return _error("Body JSON tidak valid.")
    try:
        return JsonResponse({"ok": True, **model_matrix.delete(data.get("model"))})
    except (ValueError, RuntimeError) as exc:
        return _error(str(exc), 502)


@login_required(login_url="/accounts/login/")
@require_POST
def model_matrix_show(request):
    data = _body(request)
    if data is None:
        return _error("Body JSON tidak valid.")
    try:
        return JsonResponse(model_matrix.show(data.get("model")))
    except (ValueError, RuntimeError) as exc:
        return _error(str(exc), 502)


@login_required(login_url="/accounts/login/")
@require_GET
def knowledge_list(request):
    return JsonResponse({"items": _get_workbench().list_knowledge(str(request.user.pk))})


@login_required(login_url="/accounts/login/")
@require_POST
def knowledge_add(request):
    data = _body(request)
    if data is None:
        return _error("Body JSON tidak valid.")
    try:
        item_id = _get_workbench().add_knowledge(str(request.user.pk), data.get("title"),
                                                 data.get("content"), data.get("tags", []))
        return JsonResponse({"ok": True, "id": item_id}, status=201)
    except (ValueError, TypeError) as exc:
        return _error(str(exc))


@login_required(login_url="/accounts/login/")
@require_POST
def knowledge_search(request):
    data = _body(request)
    if data is None:
        return _error("Body JSON tidak valid.")
    return JsonResponse({"results": _get_workbench().search_knowledge(
        str(request.user.pk), str(data.get("query", "")), data.get("limit", 10))})


@login_required(login_url="/accounts/login/")
@require_POST
def knowledge_delete(request, item_id):
    if not _get_workbench().delete_knowledge(str(request.user.pk), item_id):
        return _error("Pengetahuan tidak ditemukan.", 404)
    return JsonResponse({"ok": True})


@login_required(login_url="/accounts/login/")
@require_GET
def files_list(request):
    return JsonResponse({"files": _get_workbench().list_files(str(request.user.pk))})


@login_required(login_url="/accounts/login/")
@require_POST
def files_write(request):
    data = _body(request)
    if data is None:
        return _error("Body JSON tidak valid.")
    try:
        result = _get_workbench().write_file(str(request.user.pk), data.get("name"), data.get("content"))
        return JsonResponse({"ok": True, **result}, status=201)
    except ValueError as exc:
        return _error(str(exc))


@login_required(login_url="/accounts/login/")
@require_POST
def files_upload(request):
    upload = request.FILES.get("file")
    if upload is None:
        return _error("Pilih file yang akan diunggah.")
    if upload.size <= 0 or upload.size > 20_000_000:
        return _error("Ukuran file harus antara 1 byte dan 20 MB.")
    try:
        result = _get_workbench().save_upload(str(request.user.pk), upload)
        return JsonResponse({"ok": True, **result}, status=201)
    except FileExistsError as exc:
        return _error(str(exc), 409)
    except ValueError as exc:
        return _error(str(exc))


@login_required(login_url="/accounts/login/")
@require_GET
def files_download(request, name):
    try:
        path = _get_workbench().download_file(str(request.user.pk), name)
        import mimetypes
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        return FileResponse(path.open("rb"), content_type=content_type,
                            filename=path.name, as_attachment=True)
    except (ValueError, LookupError) as exc:
        return _error(str(exc), 404)


@login_required(login_url="/accounts/login/")
@require_POST
def files_read(request):
    data = _body(request)
    if data is None:
        return _error("Body JSON tidak valid.")
    try:
        return JsonResponse({"name": data.get("name"),
                             "content": _get_workbench().read_file(str(request.user.pk), data.get("name"))})
    except (ValueError, LookupError) as exc:
        return _error(str(exc), 404)


@login_required(login_url="/accounts/login/")
@require_POST
def files_delete(request):
    data = _body(request)
    if data is None:
        return _error("Body JSON tidak valid.")
    try:
        _get_workbench().delete_file(str(request.user.pk), data.get("name"))
        return JsonResponse({"ok": True})
    except (ValueError, LookupError) as exc:
        return _error(str(exc), 404)


@login_required(login_url="/accounts/login/")
@require_GET
def skills_list(request):
    return JsonResponse({"skills": _get_workbench().list_skills(str(request.user.pk))})


@login_required(login_url="/accounts/login/")
@require_POST
def skills_save(request):
    data = _body(request)
    if data is None:
        return _error("Body JSON tidak valid.")
    try:
        return JsonResponse({"ok": True, "skill": _get_workbench().save_skill(
            str(request.user.pk), data.get("name"), data.get("description", ""), data.get("prompt"))}, status=201)
    except ValueError as exc:
        return _error(str(exc))


@login_required(login_url="/accounts/login/")
@require_POST
def skills_delete(request):
    data = _body(request)
    if data is None:
        return _error("Body JSON tidak valid.")
    try:
        _get_workbench().delete_skill(str(request.user.pk), data.get("name"))
        return JsonResponse({"ok": True})
    except LookupError as exc:
        return _error(str(exc), 404)


@login_required(login_url="/accounts/login/")
@require_GET
def system_status(request):
    return JsonResponse(_get_workbench().system_status())


@login_required(login_url="/accounts/login/")
@require_GET
def voice_status(request):
    return JsonResponse(_get_voice().status())


@login_required(login_url="/accounts/login/")
@require_POST
def voice_tts(request):
    data = _body(request)
    if data is None:
        return _error("Body JSON tidak valid.")
    try:
        result = _get_voice().synthesize(str(request.user.pk), data.get("text"))
        result["url"] = f"/api/next/voice/audio/{result['audio_id']}/"
        return JsonResponse({"ok": True, **result}, status=201)
    except ValueError as exc:
        return _error(str(exc))
    except VoiceError as exc:
        return _error(str(exc), 503)


@login_required(login_url="/accounts/login/")
@require_GET
def voice_audio(request, audio_id):
    try:
        path = _get_voice().audio_path(str(request.user.pk), audio_id)
        return FileResponse(path.open("rb"), content_type="audio/wav",
                            filename=path.name, as_attachment=False)
    except (ValueError, LookupError) as exc:
        return _error(str(exc), 404)


@login_required(login_url="/accounts/login/")
@require_POST
def voice_stt(request):
    upload = request.FILES.get("audio")
    if upload is None:
        return _error("Pilih file audio terlebih dahulu.")
    if upload.size <= 0 or upload.size > 25_000_000:
        return _error("Ukuran audio harus antara 1 byte dan 25 MB.")
    content_type = getattr(upload, "content_type", "") or ""
    if not (content_type.startswith("audio/") or content_type == "application/octet-stream"):
        return _error("Format upload harus berupa audio.", 415)
    try:
        return JsonResponse({"ok": True, **_get_voice().transcribe(str(request.user.pk), upload)})
    except VoiceError as exc:
        return _error(str(exc), 503)


def _error(message: str, status: int = 400):
    return JsonResponse({"ok": False, "error": message}, status=status)


def _body(request):
    try:
        data = json.loads(request.body or b"{}")
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _staff_required(view):
    @wraps(view)
    @login_required(login_url="/accounts/login/")
    def wrapped(request, *args, **kwargs):
        if not (request.user.is_staff or request.user.is_superuser):
            return _error("Pengelolaan provider hanya tersedia untuk administrator.", 403)
        return view(request, *args, **kwargs)
    return wrapped


@login_required(login_url="/accounts/login/")
@require_GET
def provider_profiles(request):
    return JsonResponse({
        "profiles": _get_provider_vault().list_public(),
        "can_manage": bool(request.user.is_staff or request.user.is_superuser),
    })


@_staff_required
@require_POST
def provider_profile_save(request):
    data = _body(request)
    if data is None:
        return _error("Body JSON tidak valid.")
    try:
        profile = _get_provider_vault().save(
            data.get("provider_id"), data.get("label", ""), data.get("protocol", "auto"),
            data.get("base_url"), data.get("api_key", ""), data.get("timeout", 30),
            data.get("enabled", True),
        )
        return JsonResponse({"ok": True, "profile": profile}, status=201)
    except (ValueError, TypeError) as exc:
        return _error(str(exc))


@_staff_required
@require_POST
def provider_profile_test(request, provider_id):
    try:
        config = _get_provider_vault().get_config(provider_id)
        models = ProviderRouter([config]).list_models(provider_id)
        return JsonResponse({"ok": True, "provider_id": provider_id, "models": models,
                             "model_count": len(models)})
    except LookupError as exc:
        return _error(str(exc), 404)
    except (ValueError, RuntimeError) as exc:
        return _error(str(exc), 502)


@_staff_required
@require_POST
def provider_profile_delete(request, provider_id):
    if not _get_provider_vault().delete(provider_id):
        return _error("Provider profile tidak ditemukan.", 404)
    return JsonResponse({"ok": True, "deleted": provider_id})


@login_required(login_url="/accounts/login/")
@require_GET
def session_status(request):
    return JsonResponse({"authenticated": True})


@login_required(login_url="/accounts/login/")
@require_GET
def providers(request):
    try:
        router = _get_router()
        result = []
        for provider_id in router.providers():
            try:
                models = router.list_models(provider_id)
                result.append({"id": provider_id, "available": True, "models": models})
            except Exception as exc:
                result.append({"id": provider_id, "available": False,
                               "error": str(exc), "models": []})
        return JsonResponse({"providers": result})
    except (ValueError, OSError) as exc:
        return _error(str(exc), 503)


@login_required(login_url="/accounts/login/")
@require_POST
def chat(request):
    data = _body(request)
    if data is None:
        return _error("Body JSON tidak valid.")
    message = data.get("message")
    provider_model = data.get("provider_model")
    conversation_id = data.get("conversation_id")
    if not isinstance(message, str) or not message.strip() or len(message) > 20000:
        return _error("Pesan wajib diisi dan maksimal 20.000 karakter.")
    if not isinstance(provider_model, str) or "::" not in provider_model:
        return _error("Pilih model dengan format provider::model.")
    store = _get_store()
    owner = str(request.user.pk)
    try:
        if conversation_id:
            history = store.history(owner, str(conversation_id))
        else:
            conversation_id = store.create_conversation(owner, message[:80])
            history = []
        store.add_message(owner, str(conversation_id), "user", message.strip())
        prompt = [{"role": item["role"], "content": item["content"]}
                  for item in history[-30:] if item["role"] in {"user", "assistant"}]
        workbench = _get_workbench()
        skill_name = data.get("skill_name")
        if skill_name:
            skill = workbench.get_skill(owner, str(skill_name))
            prompt.append({"role": "system", "content":
                           "Active SIFO Skill: " + skill["name"] + "\n" + skill["prompt"]})
        knowledge = workbench.search_knowledge(owner, message.strip(), limit=5)
        if knowledge:
            context = "\n\n".join(
                f"Catatan: {item['title']}\n{item['content']}" for item in knowledge
            )
            prompt.append({"role": "system", "content":
                           "Konteks Knowledge Base privat pengguna (gunakan hanya bila relevan; jangan mengarang):\n" + context})
        prompt.append({"role": "user", "content": message.strip()})
        answer = _get_router().chat(provider_model, prompt)
        store.add_message(owner, str(conversation_id), "assistant", answer)
        return JsonResponse({"ok": True, "conversation_id": conversation_id,
                             "provider_model": provider_model, "response": answer})
    except LookupError as exc:
        return _error(str(exc), 404)
    except (ValueError, RuntimeError) as exc:
        return _error(str(exc), 502)
    except Exception as exc:
        # Do not serialize raw exception text from unknown provider implementations.
        return _error(f"Chat gagal ({type(exc).__name__}).", 502)


@login_required(login_url="/accounts/login/")
@require_GET
def conversation_history(request, conversation_id):
    try:
        return JsonResponse({"messages": _get_store().history(str(request.user.pk), conversation_id)})
    except LookupError as exc:
        return _error(str(exc), 404)


@login_required(login_url="/accounts/login/")
@require_POST
def conversation_delete(request, conversation_id):
    if not _get_store().delete_conversation(str(request.user.pk), conversation_id):
        return _error("Percakapan tidak ditemukan.", 404)
    return JsonResponse({"ok": True})


@login_required(login_url="/accounts/login/")
@require_GET
def conversations(request):
    return JsonResponse({"conversations": _get_store().list_conversations(str(request.user.pk))})


@login_required(login_url="/accounts/login/")
@require_GET
def collaborator_sessions(request):
    return JsonResponse({"sessions": _get_collaborator().list_sessions(str(request.user.pk))})


@login_required(login_url="/accounts/login/")
@require_GET
def conversation_detail(request, conversation_id):
    try:
        messages = _get_store().history(str(request.user.pk), conversation_id)
        return JsonResponse({"conversation_id": conversation_id, "messages": messages})
    except LookupError as exc:
        return _error(str(exc), 404)


@login_required(login_url="/accounts/login/")
@require_POST
def conversation_delete(request, conversation_id):
    deleted = _get_store().delete_conversation(str(request.user.pk), conversation_id)
    if not deleted:
        return _error("Percakapan tidak ditemukan.", 404)
    return JsonResponse({"ok": True, "deleted": True})


@login_required(login_url="/accounts/login/")
@require_POST
def collaborator_start(request):
    data = _body(request)
    if data is None:
        return _error("Body JSON tidak valid.")
    try:
        session_id = _get_collaborator().start(
            str(request.user.pk), data.get("topic", ""), data.get("participants", []),
            data.get("rounds", 2),
        )
        return JsonResponse({"ok": True, "session_id": session_id}, status=202)
    except (TypeError, ValueError) as exc:
        return _error(str(exc))


@login_required(login_url="/accounts/login/")
@require_GET
def collaborator_status(request, session_id):
    try:
        return JsonResponse(_get_collaborator().get(str(request.user.pk), session_id))
    except LookupError as exc:
        return _error(str(exc), 404)


def _collaborator_control(action):
    @login_required(login_url="/accounts/login/")
    @require_POST
    def endpoint(request, session_id):
        try:
            result = getattr(_get_collaborator(), action)(str(request.user.pk), session_id)
            return JsonResponse({"ok": True, "session": result})
        except LookupError as exc:
            return _error(str(exc), 404)
        except ValueError as exc:
            return _error(str(exc), 409)
    return endpoint


collaborator_pause = _collaborator_control("pause")
collaborator_resume = _collaborator_control("resume")
collaborator_stop = _collaborator_control("stop")
