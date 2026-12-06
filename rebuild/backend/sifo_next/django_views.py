"""Authenticated Django adapter for the isolated SIFO Next services.

Import this URL module only after installing Django in the host application.
Legacy SIFO routes and database are not modified by this adapter.
"""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST

from .collaborator import Collaborator
from .providers import ProviderConfig, ProviderRouter
from .storage import Store

_lock = threading.RLock()
_store = None
_collaborator = None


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


def _get_router() -> ProviderRouter:
    raw = os.getenv("SIFO_NEXT_PROVIDERS_JSON", "").strip()
    if raw:
        try:
            items = json.loads(raw)
        except json.JSONDecodeError:
            raise ValueError("SIFO_NEXT_PROVIDERS_JSON bukan JSON valid.") from None
        if not isinstance(items, list) or not items:
            raise ValueError("SIFO_NEXT_PROVIDERS_JSON harus berupa array provider.")
        configs = []
        for item in items:
            if not isinstance(item, dict):
                raise ValueError("Konfigurasi provider harus berupa objek.")
            configs.append(ProviderConfig(
                provider_id=str(item.get("id", "")).strip(),
                base_url=str(item.get("base_url", "")).rstrip("/"),
                api_key=str(item.get("api_key", "")),
                timeout=float(item.get("timeout", 90)),
            ))
        return ProviderRouter(configs)
    return ProviderRouter([ProviderConfig.from_environment()])


def _get_collaborator() -> Collaborator:
    global _collaborator
    with _lock:
        store = _get_store()
        if _collaborator is None or _collaborator.database != store.database:
            _collaborator = Collaborator(store.database, lambda model, messages: _get_router().chat(model, messages))
        return _collaborator


def _error(message: str, status: int = 400):
    return JsonResponse({"ok": False, "error": message}, status=status)


def _body(request):
    try:
        data = json.loads(request.body or b"{}")
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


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
def conversations(request):
    return JsonResponse({"conversations": _get_store().list_conversations(str(request.user.pk))})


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
