# -*- coding: utf-8 -*-
# SIFO Super Chat (proyek: ai_otak_lokal) - brain_app/providers.py
# Lisensi kode teks & komentar / License for text & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen pihak ketiga mempertahankan lisensinya sendiri / Third-party components keep
# their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
import hashlib
import json
import logging
import os
import re
import ipaddress
import tempfile
import contextvars
import threading
import uuid
from datetime import datetime, timezone
from contextlib import contextmanager
from urllib.parse import quote, urlsplit

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
CONFIG_PATH = os.path.join(settings.BASE_DIR, "brain_config.json")


def standalone_sifo_enabled():
    """True when this installation intentionally excludes external local runtimes."""
    return os.environ.get("SIFO_STANDALONE", "0").strip().lower() in {
        "1", "true", "yes", "on", "standalone",
    }

_ACTIVE_OLLAMA_REQUEST = contextvars.ContextVar("sifo_active_ollama_request", default=None)
_OLLAMA_REQUESTS = {}
_OLLAMA_REQUESTS_LOCK = threading.RLock()


class OllamaRequestCancelled(RuntimeError):
    """Raised when the user explicitly stops an in-flight Ollama generation."""


class OpenAICompatibleResponseError(RuntimeError):
    """The endpoint returned HTTP success but not a usable chat completion."""


class EmptyAssistantResponseError(OpenAICompatibleResponseError):
    """A provider completed a request without final text or tool calls."""



# LiteLLM aliases shipped with SIFO resolve to these exact local Ollama models.
_LITELLM_OLLAMA_ALIASES = {
    "lfm3-agent": "lfm3:latest",
    "lfm3-code": "hf.co/ReStranger/LFM3-1.7B-Claude-Code-Abliterated-GGUF:Q4_K_M",
    "lfm3-fast": "lfm3-fast:latest",
    "lfm3-nothink": "lfm3-nothink:latest",
    "granite-agent": "hf.co/unsloth/granite-4.0-micro-GGUF:Q3_K_S",
    "qwen-agent": "hf.co/unsloth/Qwen3-4B-Instruct-2507-GGUF:Q3_K_S",
    "ministral-agent": "hf.co/unsloth/Ministral-3-3B-Instruct-2512-GGUF:UD-IQ3_XXS",
}


def provider_uses_local_ollama(provider):
    """Whether a provider routes inference through this host's Ollama daemon."""
    if standalone_sifo_enabled():
        return False
    if provider == "ollama":
        return True
    if provider != "litellm":
        return False
    host = urlsplit(PROVIDERS["litellm"].get("base_url", "")).hostname
    if not host:
        return False
    if host == "localhost" or host.endswith(".localhost"):
        return True
    try:
        address = ipaddress.ip_address(host)
        return address.is_loopback or address.is_private
    except ValueError:
        return False


def ollama_model_target(provider, model):
    if provider == "ollama":
        return model
    if provider == "litellm":
        return _LITELLM_OLLAMA_ALIASES.get(model) or (model if ":" in model or model.startswith("hf.co/") else None)
    return None


def force_ollama_vulkan():
    return os.environ.get("SIFO_FORCE_OLLAMA_VULKAN", "1").strip().lower() in {"1", "true", "yes", "on"}


@contextmanager
def ollama_request_scope(user_id, request_id):
    key = (str(user_id), str(request_id))
    with _OLLAMA_REQUESTS_LOCK:
        if key in _OLLAMA_REQUESTS:
            raise RuntimeError("ID permintaan chat sedang digunakan.")
        _OLLAMA_REQUESTS[key] = {"response": None, "cancelled": False}
    token = _ACTIVE_OLLAMA_REQUEST.set(key)
    try:
        yield
    finally:
        with _OLLAMA_REQUESTS_LOCK:
            state = _OLLAMA_REQUESTS.pop(key, None)
        _ACTIVE_OLLAMA_REQUEST.reset(token)
        if state and state.get("response") is not None:
            state["response"].close()


def cancel_ollama_request(user_id, request_id):
    key = (str(user_id), str(request_id))
    with _OLLAMA_REQUESTS_LOCK:
        state = _OLLAMA_REQUESTS.get(key)
        if state is None:
            return False
        state["cancelled"] = True
        response = state.get("response")
    if response is not None:
        response.close()
    return True


def check_ollama_cancelled():
    key = _ACTIVE_OLLAMA_REQUEST.get()
    if key is None:
        return
    with _OLLAMA_REQUESTS_LOCK:
        state = _OLLAMA_REQUESTS.get(key)
        if state is None or state.get("cancelled"):
            raise OllamaRequestCancelled("Generasi dihentikan oleh pengguna.")


def load_env():
    env_path = os.path.join(settings.BASE_DIR, ".env")
    if not os.path.exists(env_path):
        return
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            key = k.strip()
            value = v.strip().strip('"').strip("'")
            # An exported-but-empty variable must not mask a real value in .env.
            if value and not os.environ.get(key, "").strip():
                os.environ[key] = value


load_env()


PROVIDERS = {
    "ollama": {"label": "Ollama (Lokal)", "type": "ollama", "models": []},
    "custom_openai": {"label": "Custom OpenAI-Compatible", "type": "openai", "env": "SIFO_CUSTOM_API_KEY", "base_url": os.environ.get("SIFO_CUSTOM_API_BASE_URL", ""), "models": []},
    "litellm": {
        "label": "LiteLLM Proxy (Failover)", "type": "openai", "env": "LITELLM_API_KEY",
        "base_url": os.environ.get("LITELLM_URL", "http://127.0.0.1:4000/v1"),
        "models": ["lfm3-agent", "lfm3-code", "lfm3-fast", "lfm3-nothink",
                   "granite-agent", "qwen-agent", "ministral-agent"],
    },
    "openai": {
        "label": "OpenAI", "type": "openai", "env": "OPENAI_API_KEY",
        "base_url": "https://api.openai.com/v1",
        "models": ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini", "o4-mini"],
    },
    "anthropic": {
        "label": "Anthropic Claude", "type": "anthropic", "env": "ANTHROPIC_API_KEY",
        "models": ["claude-3-5-haiku-latest", "claude-3-5-sonnet-latest"],
    },
    "gemini": {
        "label": "Google Gemini", "type": "gemini", "env": "GEMINI_API_KEY",
        "models": ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"],
    },
    "groq": {
        "label": "Groq (Cepat, Free Tier)", "type": "openai",
        "env": "GROQ_API_KEY", "base_url": "https://api.groq.com/openai/v1",
        "models": ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"],
    },
    "deepseek": {
        "label": "DeepSeek", "type": "openai", "env": "DEEPSEEK_API_KEY",
        "base_url": "https://api.deepseek.com/v1",
        "models": ["deepseek-chat", "deepseek-reasoner"],
    },
    "openrouter": {
        "label": "OpenRouter (Semua Model)", "type": "openai", "env": "OPENROUTER_API_KEY",
        "base_url": "https://openrouter.ai/api/v1",
        "models": ["meta-llama/llama-3.3-70b-instruct", "google/gemini-2.0-flash-001", "qwen/qwen-2.5-7b-instruct"],
    },
    "mistral": {
        "label": "Mistral AI", "type": "openai", "env": "MISTRAL_API_KEY",
        "base_url": "https://api.mistral.ai/v1",
        "models": ["mistral-small-latest", "magistral-small-latest"],
    },
    "together": {
        "label": "Together AI", "type": "openai", "env": "TOGETHER_API_KEY",
        "base_url": "https://api.together.xyz/v1",
        "models": ["meta-llama/Llama-3.3-70B-Instruct-Turbo", "Qwen/Qwen2.5-7B-Instruct-Turbo"],
    },
}


def _baca_konfig():
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def _custom_model():
    return os.environ.get("SIFO_CUSTOM_API_MODEL", "").strip()


def _custom_base_url():
    return os.environ.get("SIFO_CUSTOM_API_BASE_URL", "").strip().rstrip("/")


def _valid_custom_base_url(value):
    if not isinstance(value, str) or len(value) > 500 or value != value.strip() or any(ch.isspace() for ch in value):
        raise ValueError("Base URL harus berupa URL HTTP(S) yang valid tanpa spasi.")
    parsed = urlsplit(value.strip())
    if parsed.scheme not in {"https", "http"} or not parsed.hostname:
        raise ValueError("Base URL harus diawali https:// atau http://.")
    try:
        parsed.port
    except ValueError as exc:
        raise ValueError("Port pada Base URL tidak valid.") from exc
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Base URL tidak boleh berisi kredensial, query, atau fragment.")
    if parsed.scheme == "http":
        host = parsed.hostname.lower()
        local_http = host == "localhost" or host.endswith(".localhost")
        try:
            local_http = local_http or ipaddress.ip_address(host).is_private or ipaddress.ip_address(host).is_loopback
        except ValueError:
            pass
        if not local_http:
            raise ValueError("Gunakan HTTPS untuk endpoint publik. HTTP hanya diizinkan untuk host lokal/private.")
    return value.strip().rstrip("/")


def _cloudflare_response_detail(payload, api_key=""):
    """Extract Cloudflare's standard errors[] envelope without exposing secrets."""
    parts = []
    if isinstance(payload, dict):
        errors = payload.get("errors")
        if isinstance(errors, list):
            for item in errors[:4]:
                if not isinstance(item, dict):
                    continue
                code = item.get("code")
                message = item.get("message") or item.get("detail")
                if message:
                    prefix = f"[{code}] " if code is not None else ""
                    parts.append(prefix + str(message).strip())
        error = payload.get("error")
        if isinstance(error, dict):
            message = error.get("message") or error.get("detail")
            if message:
                parts.append(str(message).strip())
        elif isinstance(error, str) and error.strip():
            parts.append(error.strip())
        if not parts:
            message = payload.get("message") or payload.get("detail")
            if isinstance(message, str) and message.strip():
                parts.append(message.strip())
    detail = "; ".join(dict.fromkeys(part for part in parts if part))
    if api_key and detail:
        detail = detail.replace(api_key, "[redacted]")
    return detail[:700]


def _provider_models_http_error(response, provider_label, api_key=""):
    """Classify read-only model-catalogue failures without leaking credentials."""
    status = response.status_code
    detail = ""
    try:
        payload = response.json()
        error = payload.get("error") if isinstance(payload, dict) else None
        if isinstance(error, dict):
            message = error.get("message") or error.get("detail")
        elif isinstance(error, str):
            message = error
        else:
            message = payload.get("message") or payload.get("detail") if isinstance(payload, dict) else ""
        if isinstance(message, str) and message.strip():
            message = message.strip()[:500]
            if api_key:
                message = message.replace(api_key, "[redacted]")
            detail = " Detail provider: " + message
        elif str(provider_label).lower().startswith("cloudflare"):
            message = _cloudflare_response_detail(payload, api_key)
            if message:
                detail = " Detail Cloudflare: " + message
    except (ValueError, TypeError, AttributeError):
        pass
    if status == 401:
        raise ProviderAuthenticationError(
            f"{provider_label} menolak API key (HTTP 401). Key mungkin salah, dicabut, kedaluwarsa, atau memakai format autentikasi yang tidak sesuai."
            + detail
        )
    if status == 402:
        raise RuntimeError(
            f"{provider_label} menolak akses katalog (HTTP 402). Periksa saldo, kredit, atau billing akun."
            + detail
        )
    if status == 403:
        raise AccountTierMismatch(
            f"{provider_label} menolak akses (HTTP 403). Periksa izin key, organisasi/project, IP allowlist, dan kebijakan model; ini tidak otomatis berarti key salah."
            + detail
        )
    if status == 429:
        headers = getattr(response, "headers", {})
        retry = headers.get("Retry-After") if hasattr(headers, "get") else None
        retry_note = f" Retry-After: {retry}." if isinstance(retry, (str, int, float)) else ""
        raise ModelAccessUncertain(
            f"{provider_label} terkena rate limit (HTTP 429). Tunggu lalu coba lagi."
            + retry_note + detail
        )
    if status >= 500:
        raise ModelAccessUncertain(
            f"{provider_label} sedang mengalami gangguan server (HTTP {status}); coba lagi nanti."
            + detail
        )
    raise RuntimeError(
        f"{provider_label} gagal membaca katalog model (HTTP {status}). Periksa endpoint dan konfigurasi provider."
        + detail
    )


def discover_custom_provider_model_records(base_url, api_key=""):
    """Fetch provider model records through the registered native or compatible API."""
    base_url = _valid_custom_base_url(base_url)
    if not isinstance(api_key, str) or len(api_key) > 4096 or any(ord(ch) < 32 or ord(ch) == 127 for ch in api_key):
        raise ValueError("API key tidak valid.")
    provider_id, provider_label = _custom_provider_identity(base_url)
    if provider_id == "anthropic":
        return _anthropic_model_catalog(base_url, api_key)
    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json"} if api_key else {"Accept": "application/json"}
    try:
        response = requests.get(f"{base_url}/models", headers=headers, timeout=(5, 20))
        if response.status_code >= 400:
            _provider_models_http_error(response, provider_label, api_key)
        payload = response.json()
        # OpenAI-compatible APIs use {data:[...]}; Mistral's documented model
        # listing can also serialize a top-level array. Accept both documented
        # list envelopes while keeping strict validation of each model record.
        if isinstance(payload, list):
            entries = payload
        elif isinstance(payload, dict):
            entries = payload.get("data")
            if not isinstance(entries, list):
                entries = payload.get("models")
        else:
            entries = None
        if not isinstance(entries, list):
            raise RuntimeError("Respons /models tidak memuat daftar model (data/models harus berupa array).")
        records, seen = [], set()
        for item in entries:
            if not isinstance(item, dict) or not isinstance(item.get("id"), str):
                continue
            model_id = item["id"].strip()
            if not model_id or len(model_id) > 200 or model_id in seen:
                continue
            capabilities = item.get("capabilities")
            if isinstance(capabilities, dict) and capabilities.get("completion_chat") is False:
                continue
            if str(item.get("type") or "").lower() in {"embedding", "rerank", "moderation", "image", "audio"}:
                continue
            seen.add(model_id)
            records.append(item)
        if not records:
            raise RuntimeError(
                f"{provider_label} terhubung, tetapi katalog tidak mengembalikan model chat yang dapat dipilih."
            )
        return records[:1000]
    except (ProviderAuthenticationError, AccountTierMismatch, ModelAccessUncertain, RuntimeError):
        raise
    except requests.RequestException as exc:
        raise ModelAccessUncertain(
            f"Tidak dapat menghubungi {provider_label} Models API: {exc.__class__.__name__}. Periksa Base URL dan jaringan."
        ) from exc
    except (ValueError, TypeError) as exc:
        raise RuntimeError("Respons endpoint tidak valid atau bukan JSON katalog model.") from exc


def discover_custom_provider_models(base_url, api_key=""):
    """Compatibility helper returning model IDs only."""
    return [item["id"].strip() for item in discover_custom_provider_model_records(base_url, api_key)]


def _groq_model_records(base_url, api_key):
    """Authenticate a Groq key through its documented, read-only Models API."""
    base_url = _valid_custom_base_url(base_url)
    if not isinstance(api_key, str) or not api_key.strip() or len(api_key) > 4096:
        raise ValueError("API key Groq tidak valid.")
    key = api_key.strip()
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in key):
        raise ValueError("Format API key Groq tidak valid.")
    try:
        response = requests.get(
            f"{base_url}/models",
            headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
            timeout=(5, 15),
        )
    except requests.RequestException as exc:
        raise ModelAccessUncertain(
            f"Tidak dapat menghubungi Groq Models API ({exc.__class__.__name__})."
        ) from exc

    payload = {}
    if response.status_code >= 400:
        try:
            body = response.json()
            if isinstance(body, dict):
                payload = body
        except (ValueError, TypeError, AttributeError):
            pass
        error = payload.get("error") if isinstance(payload.get("error"), dict) else {}
        detail = str(error.get("message") or "").strip()
        if response.status_code == 401:
            raise ValueError(
                "Groq menolak API key (HTTP 401). Key tidak valid, dicabut, atau sudah kedaluwarsa."
                + (f" Detail Groq: {detail[:500]}" if detail else "")
            )
        if response.status_code == 403:
            raise AccountTierMismatch(
                "Groq menolak akses ke katalog model (HTTP 403). Periksa project, role organisasi, "
                "dan izin API key." + (f" Detail Groq: {detail[:500]}" if detail else "")
            )
        if response.status_code == 429 or response.status_code >= 500:
            raise ModelAccessUncertain(
                f"Groq Models API sementara tidak tersedia (HTTP {response.status_code})."
                + (f" Detail Groq: {detail[:500]}" if detail else "")
            )
        raise RuntimeError(
            f"Groq Models API menolak permintaan (HTTP {response.status_code})."
            + (f" Detail Groq: {detail[:500]}" if detail else "")
        )

    try:
        payload = response.json()
    except (ValueError, TypeError) as exc:
        raise RuntimeError("Groq Models API tidak mengembalikan JSON yang valid.") from exc
    entries = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(entries, list):
        raise RuntimeError("Groq Models API mengembalikan format tidak valid; data harus berupa array.")

    records, seen = [], set()
    non_chat_markers = (
        "whisper", "orpheus", "playai", "transcribe", "speech-to-text",
        "text-to-speech", "tts", "embedding", "prompt-guard", "safeguard",
    )
    for item in entries:
        if not isinstance(item, dict) or item.get("active") is False:
            continue
        model_id = item.get("id")
        if not isinstance(model_id, str):
            continue
        model_id = model_id.strip()
        if (
            not model_id or len(model_id) > 200 or model_id in seen
            or any(marker in model_id.casefold() for marker in non_chat_markers)
        ):
            continue
        seen.add(model_id)
        records.append(item)
    if not records:
        raise RuntimeError("API key Groq terhubung, tetapi tidak ada model aktif pada katalog /models.")
    return records[:1000]



def discover_openrouter_models(api_key=""):
    """Fetch the complete OpenRouter catalogue and annotate free/paid pricing."""
    headers = {"Accept": "application/json"}
    if api_key:
        api_key = normalize_provider_api_key(api_key)
        headers["Authorization"] = f"Bearer {api_key}"
    try:
        response = requests.get("https://openrouter.ai/api/v1/models", headers=headers, timeout=(8, 30))
        if response.status_code >= 400:
            _raise_openrouter_http_error(response, "/models", api_key)
        payload = response.json()
        entries = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(entries, list):
            raise RuntimeError("Katalog OpenRouter tidak mengembalikan array data yang valid.")
        models = []
        for item in entries:
            if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"].strip():
                continue
            pricing = item.get("pricing") if isinstance(item.get("pricing"), dict) else {}
            prompt = pricing.get("prompt")
            completion = pricing.get("completion")
            try:
                has_prices = prompt is not None and completion is not None
                prompt_value = float(prompt) if has_prices else None
                completion_value = float(completion) if has_prices else None
                is_zero_price = has_prices and prompt_value == 0 and completion_value == 0
                has_paid_price = has_prices and (prompt_value > 0 or completion_value > 0)
            except (TypeError, ValueError, OverflowError):
                has_prices = False
                is_zero_price = False
                has_paid_price = False
            model_id = item["id"].strip()
            # OpenRouter documents :free variants as usable without purchasing credits.
            # A different model with $0 token pricing can still require a funded account,
            # so never classify it as free solely because both prices happen to be zero.
            free_variant = model_id.endswith(":free") or model_id == "openrouter/free"
            free = free_variant and not has_paid_price
            price_class = (
                "free" if free else
                "zero_price_credit_may_be_required" if is_zero_price else
                "paid" if has_paid_price else
                "unknown"
            )
            models.append({
                "id": model_id,
                "name": str(item.get("name") or model_id)[:240],
                "description": str(item.get("description") or "")[:600],
                "context_length": item.get("context_length"),
                "prompt_price": str(prompt) if prompt is not None else None,
                "completion_price": str(completion) if completion is not None else None,
                "free": free,
                "zero_price": is_zero_price,
                "price_class": price_class,
                "architecture": item.get("architecture") if isinstance(item.get("architecture"), dict) else {},
                "supported_parameters": item.get("supported_parameters") if isinstance(item.get("supported_parameters"), list) else [],
            })
        models.sort(key=lambda m: (not m["free"], m["name"].casefold(), m["id"].casefold()))
        if not models:
            raise RuntimeError("OpenRouter terhubung, tetapi katalog tidak berisi model.")
        return models
    except requests.RequestException as exc:
        raise RuntimeError(f"Tidak dapat menghubungi OpenRouter: {exc.__class__.__name__}.") from exc
    except (ValueError, TypeError) as exc:
        raise RuntimeError("Respons katalog OpenRouter bukan JSON yang valid.") from exc


# Provider-published model entitlement catalogues, checked 2026-12-08.
_REQUESTY_FREE_MODEL_IDS = {
    # Requesty's live Free Models documentation (13 models; 2026-12-08).
    "nvidia/nemotron-3-ultra-550b-a55b",
    "nvidia/nemotron-3-super-120b-a12b",
    "nvidia/nemotron-3-nano-30b-a3b",
    "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning",
    "poolside/laguna-xs.2",
    "poolside/laguna-m.1",
    "google/gemma-4-31b-it",
    "mistral/leanstral-1-5",
    "nvidia/nemotron-3.5-content-safety",
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "nvidia/muse-glimmer-30b",
    "novita/ling-3.1-flash",
    "novita/inclusionai/ling-3.0-tiny",
}
_GEMINI_FREE_TIER_MODEL_IDS = {
    # Current Google AI Studio pricing catalogue: Free Tier is available.
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
}
_GEMINI_PAID_ONLY_MODEL_IDS = {
    # Current models explicitly marked as having no Free Tier.
    "gemini-4-carbon",
    "gemini-4-neon",
    "gemini-4-argon",
    "gemini-3.1-pro-preview",
    "gemini-3.1-pro-preview-customtools",
    "gemini-3-pro-image",
    "gemini-3.1-flash-image",
    "gemini-3.1-flash-lite-image",
}
_GROQ_FREE_PLAN_CHAT_MODEL_IDS = {
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
}

# Cloudflare's current pricing documentation identifies these models as
# requiring a paid billing method. Other current catalogue models are eligible
# for the shared Workers Free daily neuron allocation; usage is not unlimited.
_CLOUDFLARE_PAID_BILLING_MODEL_IDS = {
    "@cf/moonshotai/kimi-k2.6",
    "@cf/moonshotai/kimi-k2.7-code",
    "@cf/zai-org/glm-5.2",
    "@cf/zai-org/glm-5.3",
    "@cf/zai-org/glm-5.3-flash",
    "@cf/deepseek-ai/deepseek-v4-flash-0731",
    "@cf/deepseek-ai/deepseek-v4.1-flash-1017",
    "@cf/deepseek-ai/deepseek-v4-pro-0813",
    "@cf/thinkingmachines/inkling-2-small",
}
_CLOUDFLARE_AUTO_PREFERRED_MODEL_IDS = (
    "@cf/google/gemma-4-26b-a4b-it",
    "@cf/qwen/qwen3.8-27b",
    "@cf/zai-org/glm-4.7-flash",
)


def _number_or_none(value):
    try:
        number = float(value)
        return number if number >= 0 else None
    except (TypeError, ValueError, OverflowError):
        return None


def _catalog_record(model_id, tier_class, name=None, source="", prompt_price=None, completion_price=None):
    # Preserve the provider's numeric JSON values. Converting floats to strings
    # makes the API response inconsistent and breaks price sorting/formatting.
    return {
        "id": model_id,
        "name": str(name or model_id)[:240],
        "tier_class": tier_class,
        "source": source,
        "prompt_price": prompt_price,
        "completion_price": completion_price,
    }


def _gemini_model_catalog(api_key):
    """List current chat-capable Gemini models using either AI Studio key format.

    Native Gemini API requests use x-goog-api-key (supports legacy AIza and
    current AQ. keys). ListModels is read-only and paginated. baseModelId is
    preferred because Google documents it as the model ID to send to methods.
    """
    if not isinstance(api_key, str) or not api_key.strip() or len(api_key) > 4096:
        raise ValueError("API key Gemini tidak valid.")
    key = api_key.strip()
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in key):
        raise ValueError("Format API key Gemini tidak valid.")
    endpoint = "https://generativelanguage.googleapis.com/v1beta/models"
    headers = {"x-goog-api-key": key, "Accept": "application/json"}
    catalog, seen = [], set()
    page_token, seen_tokens = None, set()
    try:
        for _ in range(100):
            params = {"pageSize": 100}
            if page_token:
                params["pageToken"] = page_token
            response = requests.get(
                endpoint, headers=headers, params=params, timeout=(5, 20)
            )
            if response.status_code == 401:
                raise ValueError(
                    "Google Gemini menolak API key (HTTP 401). Periksa key AI Studio, "
                    "masa berlaku, dan pembatasan API key. Key AQ. dan AIza didukung."
                )
            if response.status_code == 403:
                raise AccountTierMismatch(
                    "Google menolak akses project/API (HTTP 403). Periksa Gemini API sudah aktif, "
                    "API restrictions pada key, project verification AI Studio, dan kelayakan Free Tier."
                )
            if response.status_code == 429 or response.status_code >= 500:
                raise ModelAccessUncertain(
                    f"Google Gemini ListModels sementara tidak tersedia (HTTP {response.status_code})."
                )
            if response.status_code >= 400:
                raise RuntimeError(
                    f"Google Gemini ListModels gagal (HTTP {response.status_code}). "
                    "Periksa API key, project, dan Gemini API restrictions."
                )
            payload = response.json()
            entries = payload.get("models") if isinstance(payload, dict) else None
            if not isinstance(entries, list):
                raise RuntimeError("Google Gemini ListModels mengembalikan format yang tidak valid.")
            for item in entries:
                if not isinstance(item, dict) or not isinstance(item.get("name"), str):
                    continue
                methods = item.get("supportedGenerationMethods")
                if not isinstance(methods, list) or "generateContent" not in methods:
                    continue
                resource_name = item["name"].removeprefix("models/").strip()
                model_id = str(item.get("baseModelId") or resource_name).strip()
                if not model_id or len(model_id) > 200 or model_id in seen:
                    continue
                lowered_id = model_id.casefold()
                if any(marker in lowered_id for marker in ("-image", "-tts", "-live", "embedding", "transcribe")):
                    continue
                seen.add(model_id)
                if model_id in _GEMINI_FREE_TIER_MODEL_IDS:
                    tier_class, source = "free", "Google official pricing: Free Tier available"
                elif model_id in _GEMINI_PAID_ONLY_MODEL_IDS:
                    tier_class, source = "paid", "Google official pricing: Free Tier not available"
                else:
                    tier_class, source = "unknown", "Google pricing tier not explicitly classified by SIFO"
                record = _catalog_record(
                    model_id, tier_class, item.get("displayName") or model_id, source
                )
                record["resource_name"] = resource_name
                record["version"] = item.get("version")
                catalog.append(record)
            next_token = payload.get("nextPageToken")
            if not isinstance(next_token, str) or not next_token.strip():
                break
            if next_token in seen_tokens:
                raise RuntimeError("Google Gemini ListModels mengulang pageToken; katalog tidak dapat dibaca lengkap.")
            seen_tokens.add(next_token)
            page_token = next_token
        else:
            raise ModelAccessUncertain(
                "Google Gemini ListModels melebihi batas halaman; katalog belum dapat dibaca lengkap."
            )
        if not catalog:
            raise RuntimeError(
                "Google Gemini tidak mengembalikan model chat generateContent. "
                "Periksa apakah project dan API key berasal dari Google AI Studio."
            )
        return sorted(catalog, key=lambda item: (
            {"free": 0, "paid": 1, "unknown": 2}[item["tier_class"]],
            item["name"].casefold(),
        ))
    except (ValueError, RuntimeError, AccountTierMismatch, ModelAccessUncertain):
        raise
    except requests.RequestException as exc:
        raise ModelAccessUncertain(
            f"Tidak dapat menghubungi Google Gemini: {exc.__class__.__name__}."
        ) from exc
    except (TypeError, AttributeError) as exc:
        raise RuntimeError("Respons Google Gemini ListModels bukan JSON yang valid.") from exc


def _probe_gemini_model_access(api_key, model):
    """Read model metadata without sending a billable generateContent test.

    This verifies that the key can inspect the requested model. It does NOT
    prove that the project is on Google's Free billing tier or that quota is
    currently available; those are project-level properties shown in AI Studio.
    """
    if not isinstance(api_key, str) or not api_key.strip() or len(api_key) > 4096:
        raise ValueError("API key Gemini tidak valid.")
    if not isinstance(model, str) or not model.strip() or len(model) > 200:
        raise ValueError("Model Gemini wajib dipilih.")
    if any(ch.isspace() for ch in model):
        raise ValueError("Model ID Gemini tidak valid.")
    url = "https://generativelanguage.googleapis.com/v1beta/models/" + quote(model.strip(), safe="")
    try:
        response = requests.get(
            url,
            headers={"x-goog-api-key": api_key.strip(), "Accept": "application/json"},
            timeout=(5, 15),
        )
        if response.status_code == 401:
            raise ValueError("Google Gemini menolak API key (HTTP 401). Periksa key, masa berlaku, dan API restrictions.")
        if response.status_code == 403:
            raise AccountTierMismatch(
                "Google menolak akses metadata model pada project ini (HTTP 403). "
                "Periksa Gemini API, API restrictions, dan verifikasi project AI Studio."
            )
        if response.status_code == 404:
            raise ModelUnavailable(
                f"Model Gemini '{model}' tidak tersedia pada project/API ini (HTTP 404)."
            )
        if response.status_code == 429 or response.status_code >= 500:
            raise ModelAccessUncertain(
                f"Pemeriksaan metadata Gemini sementara tidak tersedia (HTTP {response.status_code}); coba ulang."
            )
        if response.status_code >= 400:
            raise RuntimeError(
                f"Pemeriksaan metadata Gemini gagal (HTTP {response.status_code}); periksa key dan akses project."
            )
        payload = response.json()
        if not isinstance(payload, dict) or not isinstance(payload.get("name"), str):
            raise RuntimeError("Google Gemini tidak mengembalikan metadata model yang valid.")
        resource_model = payload["name"].removeprefix("models/").strip()
        base_model = str(payload.get("baseModelId") or resource_model).strip()
        if model.strip() not in {resource_model, base_model}:
            raise ModelUnavailable(
                f"Google mengembalikan metadata '{base_model}', bukan model '{model}'."
            )
        methods = payload.get("supportedGenerationMethods")
        if isinstance(methods, list) and "generateContent" not in methods:
            raise ModelUnavailable(
                f"Model Gemini '{model}' tidak mendukung generateContent."
            )
        return True
    except (ValueError, RuntimeError, AccountTierMismatch, ModelUnavailable, ModelAccessUncertain):
        raise
    except requests.RequestException as exc:
        raise ModelAccessUncertain(
            f"Tidak dapat memeriksa metadata Gemini: {exc.__class__.__name__}."
        ) from exc
    except (TypeError, AttributeError) as exc:
        raise RuntimeError("Respons metadata Gemini bukan JSON yang valid.") from exc



def _requesty_price_values(item):
    """Read Requesty's documented per-token prices, including threshold-based pricing."""
    values = []
    for key in ("input_price", "output_price"):
        if key in item:
            number = _number_or_none(item.get(key))
            if number is not None:
                values.append(number)
    tiers = item.get("pricing")
    if isinstance(tiers, dict):
        tiers = [tiers]
    if isinstance(tiers, list):
        for tier in tiers:
            if not isinstance(tier, dict):
                continue
            for key in ("input_price", "output_price"):
                if key in tier:
                    number = _number_or_none(tier.get(key))
                    if number is not None:
                        values.append(number)
    return values


def _requesty_has_complete_prices(item):
    if item.get("input_price") is not None and item.get("output_price") is not None:
        return True
    tiers = item.get("pricing")
    if isinstance(tiers, dict):
        return tiers.get("input_price") is not None and tiers.get("output_price") is not None
    rows = [row for row in tiers if isinstance(row, dict)] if isinstance(tiers, list) else []
    return bool(rows) and all(
        row.get("input_price") is not None and row.get("output_price") is not None
        for row in rows
    )


def normalize_provider_api_key(value):
    """Accept a raw key, Bearer value, or one KEY=VALUE environment assignment."""
    if not isinstance(value, str) or not value.strip() or len(value) > 8192:
        raise ValueError("Tempel API key terlebih dahulu.")
    key = value.strip()
    if "\n" in key or "\r" in key:
        raise ValueError("Masukkan satu API key saja, tanpa baris tambahan.")
    if key.lower().startswith("export "):
        key = key[7:].strip()
    if "=" in key:
        name, candidate = key.split("=", 1)
        env_name = name.strip()
        env_label = env_name.upper()
        is_api_credential = any(marker in env_label for marker in ("API_KEY", "API_TOKEN", "AUTH_TOKEN"))
        if env_name and all(ch.isalnum() or ch == "_" for ch in env_name) and is_api_credential:
            key = candidate.strip()
    if len(key) >= 2 and key[0] == key[-1] and key[0] in {"'", '"'}:
        key = key[1:-1].strip()
    if key.lower().startswith("bearer "):
        key = key[7:].strip()
    if len(key) >= 2 and key[0] == key[-1] and key[0] in {"'", '"'}:
        key = key[1:-1].strip()
    if not key or len(key) > 4096 or any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in key):
        raise ValueError("Format API key tidak valid. Tempel satu token tanpa spasi atau baris tambahan.")
    return key


def discover_requesty_model_catalog(api_key, base_url="https://router.requesty.ai/v1"):
    """Read the authenticated, key-scoped Requesty chat catalogue and its live model prices.

    Requesty's /v1/models response is already filtered to the models approved for
    the organization and the calling API key. A successful response validates
    the key; it is safer and more accurate than sending a test completion.
    """
    api_key = normalize_provider_api_key(api_key)
    base_url = _valid_custom_base_url(base_url)
    parsed = urlsplit(base_url)
    if (parsed.hostname or "").lower() not in {"router.requesty.ai", "router.eu.requesty.ai"}:
        raise ValueError("Base URL Requesty harus memakai router.requesty.ai atau router.eu.requesty.ai.")
    try:
        response = requests.get(
            f"{base_url.rstrip('/')}/models",
            headers={
                "Authorization": f"Bearer {api_key.strip()}",
                "Accept": "application/json",
            },
            timeout=(5, 20),
        )
        if response.status_code in (401, 403):
            detail = ""
            try:
                error_payload = response.json()
                error_obj = error_payload.get("error", {}) if isinstance(error_payload, dict) else {}
                message = error_obj.get("message") if isinstance(error_obj, dict) else ""
                if isinstance(message, str) and message.strip():
                    detail = " Detail Requesty: " + message.strip()[:400]
            except (ValueError, TypeError, AttributeError):
                pass
            raise ValueError(
                f"Requesty menolak API key atau akses jaringan (HTTP {response.status_code}). "
                "Periksa key di API Keys, status organisasi, allowed IPs, dan Access List."
                + detail
            )
        if response.status_code == 402:
            detail = ""
            try:
                error_payload = response.json()
                error_obj = error_payload.get("error", {}) if isinstance(error_payload, dict) else {}
                message = error_obj.get("message") if isinstance(error_obj, dict) else ""
                if isinstance(message, str) and message.strip():
                    detail = " " + message.strip()[:400]
            except (ValueError, TypeError, AttributeError):
                pass
            raise RuntimeError(
                "Requesty melaporkan saldo organisasi tidak mencukupi (HTTP 402). "
                "Isi saldo organisasi untuk memakai model berbayar." + detail
            )
        if response.status_code == 429 or response.status_code >= 500:
            raise ModelAccessUncertain(
                f"Requesty /v1/models sementara tidak tersedia (HTTP {response.status_code}); coba ulang."
            )
        if response.status_code >= 400:
            raise RuntimeError(f"Requesty /v1/models gagal (HTTP {response.status_code}).")
        payload = response.json()
        entries = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(entries, list):
            raise RuntimeError("Katalog Requesty tidak valid: data harus berupa array.")
        catalog, seen = [], set()
        for item in entries:
            if not isinstance(item, dict) or not isinstance(item.get("id"), str):
                continue
            # Metadata labels vary; exclude known non-chat APIs but accept chat
            # aliases and missing labels from OpenAI-compatible model listings.
            api_kind = str(item.get("api") or "").strip().lower()
            if api_kind and any(token in api_kind for token in (
                "embedding", "image", "audio", "speech", "transcription",
                "rerank", "video", "moderation",
            )):
                continue
            model_id = item["id"].strip()
            if not model_id or len(model_id) > 200 or model_id in seen:
                continue
            seen.add(model_id)
            prices = _requesty_price_values(item)
            complete_prices = _requesty_has_complete_prices(item)
            zero_priced = bool(prices) and all(value == 0 for value in prices) and complete_prices
            positive_priced = any(value > 0 for value in prices)
            if positive_priced:
                # Live pricing takes precedence if a published Free list is stale.
                tier_class = "paid"
            elif model_id in _REQUESTY_FREE_MODEL_IDS and (zero_priced or not prices):
                tier_class = "free"
            elif zero_priced:
                # A zero price alone does not prove the model is on Requesty's
                # documented no-cost Free Models list.
                tier_class = "unknown"
            else:
                tier_class = "unknown"
            input_price, output_price = item.get("input_price"), item.get("output_price")
            pricing_meta = item.get("pricing")
            if isinstance(pricing_meta, dict):
                if input_price is None:
                    input_price = pricing_meta.get("input_price")
                if output_price is None:
                    output_price = pricing_meta.get("output_price")
            elif isinstance(pricing_meta, list):
                rows = [row for row in pricing_meta if isinstance(row, dict)]
                if rows:
                    if input_price is None:
                        input_price = rows[0].get("input_price")
                    if output_price is None:
                        output_price = rows[0].get("output_price")
            record = _catalog_record(
                model_id, tier_class, item.get("name") or item.get("model_canonical_name") or model_id,
                "Authenticated Requesty /v1/models pricing + official Free Models catalogue",
                input_price, output_price,
            )
            record.update({
                "context_length": item.get("context_window"),
                "api": item.get("api", "chat"),
                "supports_tool_calling": item.get("supports_tool_calling"),
                "supports_vision": item.get("supports_vision"),
                "description": str(item.get("description") or "")[:600],
            })
            catalog.append(record)
        if not catalog:
            raise RuntimeError(
                "API key Requesty diterima, tetapi /v1/models tidak mengembalikan model chat yang disetujui. "
                "Periksa Organization Approved Models dan Access List pada API key."
            )
        catalog.sort(key=lambda item: ({"free": 0, "paid": 1, "unknown": 2}[item["tier_class"]], item["name"].casefold()))
        return catalog
    except (ValueError, RuntimeError, ModelAccessUncertain):
        raise
    except requests.RequestException as exc:
        raise ModelAccessUncertain(
            f"Tidak dapat menghubungi Requesty: {exc.__class__.__name__}."
        ) from exc
    except (TypeError, AttributeError) as exc:
        raise RuntimeError("Respons katalog Requesty bukan JSON model yang valid.") from exc

class RequestyVerificationUncertain(RuntimeError):
    """Catalogue is visible but key validity could not be proven safely."""


class AccountTierMismatch(ValueError):
    """Provider rejected the selected model for the configured billing tier."""


class ModelAccessUncertain(RuntimeError):
    """Provider could not decide access because the request was throttled or unavailable."""


class ModelUnavailable(RuntimeError):
    """Provider catalogue listed a model but inference returned model not found."""

class ProviderAuthenticationError(ValueError):
    """Provider rejected a credential on its authenticated model-list endpoint."""



def verify_requesty_api_key(api_key, catalog, model=None):
    """Verify selection against the authenticated Requesty /v1/models catalogue.

    Do not send a billable test completion here. discover_requesty_model_catalog()
    has already authenticated this exact key and returned only models that are
    approved for its organization and key access list.
    """
    if not isinstance(api_key, str) or not api_key.strip() or len(api_key) > 4096:
        raise ValueError("API key Requesty tidak valid.")
    if not isinstance(catalog, list) or not catalog:
        raise RequestyVerificationUncertain("Katalog Requesty kosong; key belum dapat diverifikasi.")
    model_ids = {
        item.get("id") for item in catalog
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }
    if model:
        if model not in model_ids:
            raise ModelUnavailable(
                f"Model Requesty '{model}' tidak ada pada katalog yang diizinkan untuk API key ini."
            )
        return model
    free_model = next((
        item["id"] for item in catalog
        if isinstance(item, dict) and item.get("tier_class") == "free"
    ), None)
    if free_model:
        return free_model
    raise RequestyVerificationUncertain(
        "Key Requesty valid, tetapi tidak ada model Free yang diizinkan untuk pemilihan otomatis. "
        "Pilih model berbayar secara manual setelah memeriksa harganya."
    )


def _anthropic_model_catalog(base_url, api_key):
    """Read Anthropic's native model catalogue without sending a billable message."""
    base_url = _valid_custom_base_url(base_url)
    key = str(api_key or "").strip()
    if not key or len(key) > 4096 or any(ord(ch) < 32 or ord(ch) == 127 for ch in key):
        raise ValueError("API key Anthropic tidak valid.")
    try:
        response = requests.get(
            f"{base_url}/models",
            headers={"x-api-key": key, "anthropic-version": "2023-06-01", "Accept": "application/json"},
            params={"limit": 100},
            timeout=(5, 20),
        )
    except requests.RequestException as exc:
        raise ModelAccessUncertain(
            f"Tidak dapat menghubungi Anthropic Models API ({exc.__class__.__name__})."
        ) from exc
    if response.status_code == 401:
        raise ValueError("Anthropic menolak API key (HTTP 401). Periksa key atau buat key baru.")
    if response.status_code == 403:
        raise AccountTierMismatch("Anthropic menolak akses katalog model (HTTP 403). Periksa izin workspace dan API key.")
    if response.status_code >= 400:
        raise RuntimeError(f"Anthropic Models API gagal (HTTP {response.status_code}).")
    try:
        payload = response.json()
    except (ValueError, TypeError) as exc:
        raise RuntimeError("Anthropic Models API tidak mengembalikan JSON valid.") from exc
    entries = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(entries, list):
        raise RuntimeError("Anthropic Models API tidak mengembalikan array data.")
    records, seen = [], set()
    for item in entries:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            continue
        model_id = item["id"].strip()
        if not model_id or model_id in seen or len(model_id) > 200:
            continue
        seen.add(model_id)
        records.append(_catalog_record(
            model_id, "paid", item.get("display_name") or model_id,
            "Anthropic authenticated native GET /v1/models",
        ))
    if not records:
        raise RuntimeError("Anthropic terhubung, tetapi tidak mengembalikan model yang dapat dipilih.")
    return records


def _cloudflare_account_id_from_base_url(base_url):
    try:
        parsed = urlsplit(_valid_custom_base_url(base_url))
    except ValueError:
        return ""
    match = re.fullmatch(
        r"/client/v4/accounts/([0-9a-fA-F]{32})/ai/v1",
        (parsed.path or "").rstrip("/"),
    )
    return match.group(1) if match else ""


def _cloudflare_model_function_calling(item):
    """Read Cloudflare's explicit function_calling model property when present."""
    if not isinstance(item, dict):
        return None
    direct = item.get("function_calling")
    if isinstance(direct, bool):
        return direct
    properties = item.get("properties")
    if isinstance(properties, dict):
        direct = properties.get("function_calling")
        if isinstance(direct, bool):
            return direct
        if isinstance(direct, str):
            normalized = direct.strip().lower()
            if normalized in {"true", "yes", "1", "enabled"}:
                return True
            if normalized in {"false", "no", "0", "disabled"}:
                return False
    if isinstance(properties, list):
        for prop in properties:
            if not isinstance(prop, dict):
                continue
            key = str(prop.get("property_id") or prop.get("id") or prop.get("name") or "").strip().lower()
            if key not in {"function_calling", "function-calling", "tools"}:
                continue
            value = prop.get("value")
            if isinstance(value, bool):
                return value
            if isinstance(value, str):
                normalized = value.strip().lower()
                if normalized in {"true", "yes", "1", "enabled"}:
                    return True
                if normalized in {"false", "no", "0", "disabled"}:
                    return False
    return None


def _cloudflare_model_display_name(model_id, item=None):
    """Build a readable model title from Cloudflare catalogue metadata and model ID."""
    item = item if isinstance(item, dict) else {}
    for field in ("display_name", "displayName", "title", "label", "name"):
        candidate = item.get(field)
        if not isinstance(candidate, str):
            continue
        candidate = candidate.strip()
        if candidate and candidate != model_id and not candidate.startswith("@cf/"):
            # Cloudflare may return another slug in name; prefer actual labels.
            if re.search(r"\s", candidate):
                return candidate[:180]

    publisher = ""
    slug = ""
    parts = str(model_id or "").removeprefix("@cf/").split("/", 1)
    if len(parts) == 2:
        publisher_slug, slug = parts
        publisher_names = {
            "google": "Google", "qwen": "Qwen", "zai-org": "Z.ai",
            "openai": "OpenAI", "meta": "Meta", "meta-llama": "Meta",
            "deepseek-ai": "DeepSeek", "moonshotai": "Moonshot AI",
            "mistralai": "Mistral AI", "nvidia": "NVIDIA",
            "microsoft": "Microsoft", "baai": "BAAI",
            "black-forest-labs": "Black Forest Labs", "stabilityai": "Stability AI",
            "deepgram": "Deepgram", "writer": "Writer", "tiiuae": "TII",
        }
        publisher = publisher_names.get(publisher_slug, publisher_slug.replace("-", " ").title())
    else:
        slug = str(model_id or "").rsplit("/", 1)[-1].removeprefix("@cf/")

    # Separate family names from embedded version numbers, then normalize
    # common model acronyms while retaining sizes and quantization suffixes.
    slug = re.sub(
        r"^(qwen|gemma|llama|glm|gpt|deepseek|mistral|nemotron|kimi|phi)(?=[0-9])",
        r"\1 ", slug, flags=re.IGNORECASE,
    )
    token_names = {
        "glm": "GLM", "gpt": "GPT", "oss": "OSS", "fp8": "FP8",
        "it": "IT", "a4b": "A4B", "a2b": "A2B", "a12b": "A12B",
        "moe": "MoE", "vl": "VL", "bge": "BGE", "llama": "Llama",
        "gemma": "Gemma", "qwen": "Qwen", "deepseek": "DeepSeek",
        "kimi": "Kimi", "mistral": "Mistral", "nemotron": "Nemotron",
        "flux": "FLUX", "whisper": "Whisper", "nova": "Nova",
        "aura": "Aura", "instruct": "Instruct", "chat": "Chat",
        "fast": "Fast", "embed": "Embed", "coder": "Coder",
    }
    words = []
    for token in re.split(r"[-_\s]+", slug):
        if not token:
            continue
        size = re.fullmatch(r"(\d+(?:\.\d+)?)(b|m|k)", token, flags=re.IGNORECASE)
        if size:
            words.append(size.group(1) + size.group(2).upper())
        else:
            words.append(token_names.get(token.lower(), token.upper() if token.isupper() else token[:1].upper() + token[1:]))
    title = " ".join(words).strip() or str(model_id)
    return f"{title} ({publisher})" if publisher else title


def _cloudflare_token_verify_urls(api_key, account_id):
    """Return the correct token-verification route for the credential format."""
    if api_key.startswith("cfut_"):
        return [
            "https://api.cloudflare.com/client/v4/user/tokens/verify"
        ]
    if api_key.startswith("cfat_"):
        return [
            f"https://api.cloudflare.com/client/v4/accounts/{account_id}/tokens/verify"
        ]
    if api_key.startswith("cfk_"):
        raise ValueError(
            "Cloudflare Global API Key (cfk_) bukan API Token Bearer. "
            "SIFO saat ini memerlukan User API Token (cfut_) atau Account API Token (cfat_). "
            "Buat token Workers AI dari Cloudflare Dashboard."
        )
    # Before the prefixed format, user and account API tokens were both
    # 40-character alphanumeric strings. Their verification endpoints differ,
    # so try the account-scoped route and then the user route.
    if re.fullmatch(r"[A-Za-z0-9]{40}", api_key):
        return [
            f"https://api.cloudflare.com/client/v4/accounts/{account_id}/tokens/verify",
            "https://api.cloudflare.com/client/v4/user/tokens/verify",
        ]
    raise ValueError(
        "Format Cloudflare API Token tidak dikenali. Gunakan cfut_ (User API Token) "
        "atau cfat_ (Account API Token). Token lama 40 karakter dapat dipakai "
        "dengan memilih Cloudflare Workers AI secara manual."
    )


def _cloudflare_verify_token(api_key, account_id):
    """Verify User and Account API Tokens through their distinct Cloudflare routes."""
    urls = _cloudflare_token_verify_urls(api_key, account_id)
    last_response = None
    last_payload = None
    for index, verify_url in enumerate(urls):
        try:
            response = requests.get(
                verify_url,
                headers={"Authorization": f"Bearer {api_key}", "Accept": "application/json"},
                timeout=(5, 20),
            )
        except requests.RequestException as exc:
            raise ModelAccessUncertain(
                "Tidak dapat menghubungi Cloudflare Token Verify API ("
                + exc.__class__.__name__ + "). Periksa koneksi HTTPS keluar."
            ) from exc
        last_response = response
        if response.status_code == 429 or response.status_code >= 500:
            _provider_models_http_error(response, "Cloudflare Token Verify", api_key)
        try:
            payload = response.json()
        except (ValueError, TypeError) as exc:
            if index + 1 < len(urls):
                continue
            raise RuntimeError("Cloudflare Token Verify mengembalikan JSON yang tidak valid.") from exc
        last_payload = payload
        result = payload.get("result") if isinstance(payload, dict) else None
        if (
            response.status_code < 400
            and isinstance(payload, dict)
            and payload.get("success") is True
            and isinstance(result, dict)
            and str(result.get("status", "")).lower() == "active"
        ):
            return result
        if index + 1 < len(urls):
            continue
        if response.status_code >= 400:
            _provider_models_http_error(response, "Cloudflare Token Verify", api_key)
        detail = _cloudflare_response_detail(payload, api_key)
        raise ProviderAuthenticationError(
            "Cloudflare Token Verify tidak mengonfirmasi token aktif."
            + (f" Detail Cloudflare: {detail}" if detail else "")
        )
    if last_response is not None and last_response.status_code >= 400:
        _provider_models_http_error(last_response, "Cloudflare Token Verify", api_key)
    detail = _cloudflare_response_detail(last_payload, api_key)
    raise ProviderAuthenticationError(
        "Cloudflare tidak dapat memverifikasi User/Account API Token."
        + (f" Detail Cloudflare: {detail}" if detail else "")
    )


def discover_cloudflare_model_catalog(api_key, account_id):
    """Verify a scoped Cloudflare token, then fetch its account's Workers AI text models.

    This is metadata-only: it does not invoke a model or consume inference neurons.
    Chat inference uses the account-scoped native Workers AI Run model endpoint.
    """
    api_key = normalize_provider_api_key(api_key)
    account_id = str(account_id or "").strip()
    if not re.fullmatch(r"[0-9a-fA-F]{32}", account_id):
        raise ValueError(
            "Cloudflare Account ID wajib diisi dengan 32 karakter heksadesimal. "
            "Ambil dari halaman Overview akun Cloudflare."
        )

    _cloudflare_verify_token(api_key, account_id)
    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json"}

    endpoint = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/models/search"
    records, seen = [], set()
    for page in range(1, 6):
        try:
            response = requests.get(
                endpoint,
                headers=headers,
                params={
                    "task": "Text Generation",
                    "per_page": 100,
                    "page": page,
                    "hide_experimental": "true",
                },
                timeout=(5, 25),
            )
        except requests.RequestException as exc:
            raise ModelAccessUncertain(
                "Tidak dapat membaca katalog model Cloudflare ("
                + exc.__class__.__name__ + ")."
            ) from exc
        if response.status_code >= 400:
            _provider_models_http_error(response, "Cloudflare Workers AI Models", api_key)
        try:
            payload = response.json()
        except (ValueError, TypeError) as exc:
            raise RuntimeError("Cloudflare Model Search mengembalikan JSON yang tidak valid.") from exc
        entries = payload.get("result") if isinstance(payload, dict) and payload.get("success") is True else None
        if not isinstance(entries, list):
            raise RuntimeError(
                "Cloudflare Model Search tidak mengembalikan katalog result[]. "
                "Pastikan token memiliki izin Workers AI Metadata Read atau Workers AI Read."
            )
        for item in entries:
            if not isinstance(item, dict):
                continue
            # Cloudflare's account model catalogue exposes the executable
            # model identifier as `id`; `name` is only a display label when
            # both fields are present.
            model_id = item.get("id") or item.get("model") or item.get("name")
            if not isinstance(model_id, str):
                continue
            model_id = model_id.strip()
            if not model_id or len(model_id) > 200 or model_id in seen:
                continue
            task = item.get("task")
            if isinstance(task, dict):
                task = task.get("name") or task.get("type") or ""
            if task and str(task).strip().lower().replace("-", " ") not in {
                "text generation", "text-generation"
            }:
                continue
            seen.add(model_id)
            requires_paid_billing = model_id in _CLOUDFLARE_PAID_BILLING_MODEL_IDS
            record = _catalog_record(
                model_id,
                "paid" if requires_paid_billing else "free",
                _cloudflare_model_display_name(model_id, item),
                (
                    "Cloudflare pricing documentation: this model requires a paid billing method."
                    if requires_paid_billing else
                    "Eligible for the shared Workers Free allocation of 10,000 Neurons/day; "
                    "over-limit behavior depends on the account's Workers plan."
                ),
            )
            description = item.get("description")
            if isinstance(description, str) and description.strip():
                record["description"] = description.strip()[:1200]
            function_calling = _cloudflare_model_function_calling(item)
            if function_calling is not None:
                record["function_calling"] = function_calling
            task_value = item.get("task")
            if isinstance(task_value, dict):
                task_value = task_value.get("name") or task_value.get("type")
            if isinstance(task_value, str) and task_value.strip():
                record["task"] = task_value.strip()[:100]
            author = item.get("author")
            if isinstance(author, str) and author.strip():
                record["author"] = author.strip()[:120]
            records.append(record)
        if len(entries) < 100:
            break

    if not records:
        raise RuntimeError(
            "Token Cloudflare aktif, tetapi katalog tidak memuat model Text Generation untuk Account ID ini. "
            "Periksa scope token, Account ID, dan akses Workers AI pada akun."
        )
    return records


def discover_profile_model_catalog(provider_id, base_url, api_key):
    """Classify models only from current provider catalogues or explicit price evidence."""
    provider_id = str(provider_id or "custom").strip().lower()
    if provider_id == "cloudflare_workers_ai":
        account_id = _cloudflare_account_id_from_base_url(base_url)
        if not account_id:
            raise ValueError("Base URL Cloudflare tidak memuat Account ID yang valid.")
        return discover_cloudflare_model_catalog(api_key, account_id)
    if provider_id == "openrouter":
        return [
            _catalog_record(
                item["id"], item.get("price_class", "unknown"),
                item.get("name") or item["id"],
                "OpenRouter authenticated /models pricing",
                item.get("prompt_price"), item.get("completion_price"),
            )
            for item in discover_openrouter_models(api_key)
        ]
    if provider_id == "requesty":
        return discover_requesty_model_catalog(api_key, base_url=base_url)
    if provider_id == "google":
        return _gemini_model_catalog(api_key)
    if provider_id == "anthropic":
        return _anthropic_model_catalog(base_url, api_key)
    if provider_id == "groq":
        records = _groq_model_records(base_url, api_key)
    else:
        records = discover_custom_provider_model_records(base_url, api_key)
    catalog = []
    for item in records:
        model_id = item["id"].strip()
        pricing = item.get("pricing") if isinstance(item.get("pricing"), dict) else {}
        prompt, completion = _number_or_none(pricing.get("prompt")), _number_or_none(pricing.get("completion"))
        both = prompt is not None and completion is not None
        zero = both and prompt == 0 and completion == 0
        paid_price = (prompt is not None and prompt > 0) or (completion is not None and completion > 0)
        if provider_id == "groq":
            tier_class = "free" if model_id in _GROQ_FREE_PLAN_CHAT_MODEL_IDS else ("paid" if paid_price else "unknown")
            source = "Groq official Free Plan Limits for chat-capable model IDs"
        elif zero:
            tier_class, source = "free", "Provider /models: prompt and completion prices both zero"
        elif paid_price:
            tier_class, source = "paid", "Provider /models: positive token price"
        elif provider_id in {"openai", "deepseek"}:
            tier_class, source = "paid", "Provider direct API is token-billed"
        else:
            tier_class, source = "unknown", "Provider /models did not publish verifiable pricing"
        catalog.append(_catalog_record(
            model_id, tier_class, item.get("name") or model_id, source,
            pricing.get("prompt"), pricing.get("completion"),
        ))
    return sorted(catalog, key=lambda item: (
        {"free": 0, "paid": 1, "zero_price_credit_may_be_required": 2, "unknown": 3}.get(item["tier_class"], 4),
        item["name"].casefold(),
    ))


def _openrouter_error_context(response, api_key=""):
    """Return safe, concise context from OpenRouter's documented error envelope."""
    message = ""
    metadata = {}
    try:
        payload = response.json()
        error = payload.get("error", {}) if isinstance(payload, dict) else {}
        if isinstance(error, dict):
            raw_message = error.get("message")
            if isinstance(raw_message, str):
                message = raw_message.strip()[:500]
            raw_metadata = error.get("metadata")
            if isinstance(raw_metadata, dict):
                metadata = raw_metadata
    except (ValueError, TypeError, AttributeError):
        pass
    if api_key and message:
        message = message.replace(api_key, "[redacted]")
    context = []
    for field in ("limit_source", "provider_code", "provider_name"):
        value = metadata.get(field)
        if isinstance(value, (str, int, float)) and str(value).strip():
            context.append(f"{field}={str(value)[:120]}")
    headers = getattr(response, "headers", {})
    retry_after = headers.get("Retry-After") if hasattr(headers, "get") else None
    if isinstance(retry_after, (str, int, float)) and str(retry_after).strip():
        context.append(f"Retry-After={str(retry_after)[:80]}")
    suffix = (" Detail: " + message) if message else ""
    if context:
        suffix += " (" + "; ".join(context) + ")"
    return suffix


def _raise_openrouter_http_error(response, endpoint, api_key=""):
    """Translate OpenRouter HTTP errors into actionable, non-secret diagnostics."""
    status = response.status_code
    detail = _openrouter_error_context(response, api_key)
    if status == 401:
        raise ValueError(
            f"OpenRouter {endpoint} menolak autentikasi (HTTP 401). "
            "API key tidak valid, sudah dicabut/kedaluwarsa, atau bukan inference key."
            + detail
        )
    if status == 402:
        raise RuntimeError(
            f"OpenRouter {endpoint} menolak permintaan (HTTP 402): saldo/kredit atau anggaran permintaan tidak mencukupi. "
            "Periksa balance, limit key, dan effective budget."
            + detail
        )
    if status == 403:
        raise RuntimeError(
            f"OpenRouter {endpoint} menolak akses (HTTP 403). Ini dapat berarti budget/guardrail key atau workspace habis, "
            "key dibatasi, atau izin endpoint tidak mencukupi; status 403 ini tidak otomatis menunjukkan autentikasi gagal."
            + detail
        )
    if status == 429:
        raise ModelAccessUncertain(
            f"OpenRouter {endpoint} terkena rate limit (HTTP 429). Tunggu sesuai Retry-After lalu coba lagi."
            + detail
        )
    if status >= 500:
        raise ModelAccessUncertain(
            f"OpenRouter {endpoint} sedang mengalami gangguan server (HTTP {status}); coba lagi nanti."
            + detail
        )
    raise RuntimeError(f"OpenRouter {endpoint} gagal (HTTP {status})." + detail)


def _detect_openrouter_funding_tier(api_key):
    """Authenticate an inference key and read its official usage/budget metadata."""
    api_key = normalize_provider_api_key(api_key)
    try:
        response = requests.get(
            "https://openrouter.ai/api/v1/key",
            headers={"Authorization": f"Bearer {api_key}", "Accept": "application/json"},
            timeout=(5, 15),
        )
        if response.status_code >= 400:
            _raise_openrouter_http_error(response, "/key", api_key)
        try:
            payload = response.json()
        except ValueError as exc:
            raise ModelAccessUncertain("OpenRouter /key mengembalikan JSON yang tidak valid.") from exc
        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, dict):
            raise ModelAccessUncertain(
                "OpenRouter /key tidak mengembalikan objek data metadata key yang valid."
            )
        if data.get("is_management_key") is True:
            raise ValueError(
                "Key OpenRouter ini adalah Management API Key, bukan inference API key. "
                "Buat key inference biasa dengan prefix sk-or-v1-."
            )
        if not isinstance(data.get("is_free_tier"), bool):
            raise ModelAccessUncertain(
                "OpenRouter /key tidak mengembalikan is_free_tier bertipe boolean; autentikasi belum dapat dipastikan."
            )

        # Official docs define is_free_tier as whether the user has purchased
        # credits before. It is not a live balance or a guarantee that a paid
        # request can currently be funded.
        tier = "free" if data["is_free_tier"] else "paid"
        detail = (
            "Authenticated with OpenRouter GET /api/v1/key; "
            "is_free_tier=" + str(data["is_free_tier"]).lower()
            + " (indikator riwayat pembelian kredit, bukan saldo saat ini)."
        )
        free_limits = data.get("free_model_daily_requests")
        if isinstance(free_limits, dict):
            remaining = free_limits.get("remaining")
            limit = free_limits.get("limit")
            used = free_limits.get("used")
            if isinstance(remaining, (int, float)) and isinstance(limit, (int, float)):
                detail += f" Free-model daily requests remaining: {remaining}/{limit}."
            if isinstance(used, (int, float)):
                detail += f" Used today: {used}."
        limit_remaining = _number_or_none(data.get("limit_remaining"))
        if limit_remaining is not None:
            detail += " API-key limit remaining: $" + format(limit_remaining, "g") + "."
        effective_budget = data.get("effective_budget")
        if isinstance(effective_budget, dict):
            budget_remaining = _number_or_none(effective_budget.get("remaining_usd"))
            if budget_remaining is not None:
                detail += " Effective budget remaining: $" + format(budget_remaining, "g") + "."
            budget_scope = effective_budget.get("scope")
            if isinstance(budget_scope, str) and budget_scope.strip():
                detail += " Effective budget scope: " + budget_scope.strip()[:80] + "."
        limit_reset = data.get("limit_reset")
        if isinstance(limit_reset, str) and limit_reset.strip():
            detail += " Key limit reset: " + limit_reset.strip() + "."
        expires_at = data.get("expires_at")
        if isinstance(expires_at, str) and expires_at.strip():
            try:
                expiry = datetime.fromisoformat(expires_at.strip().replace("Z", "+00:00"))
                if expiry.tzinfo is None:
                    expiry = expiry.replace(tzinfo=timezone.utc)
                if expiry <= datetime.now(timezone.utc):
                    raise ValueError("API key OpenRouter sudah kedaluwarsa menurut expires_at.")
                detail += " Key expires at: " + expires_at.strip() + "."
            except ValueError as exc:
                if "kedaluwarsa" in str(exc):
                    raise
                detail += " Key expiry metadata could not be parsed."
        return tier, detail
    except (ValueError, RuntimeError, AccountTierMismatch, ModelAccessUncertain):
        raise
    except requests.RequestException as exc:
        raise ModelAccessUncertain(
            f"Tidak dapat menghubungi OpenRouter /key ({exc.__class__.__name__})."
        ) from exc
    except (TypeError, AttributeError) as exc:
        raise ModelAccessUncertain("Respons OpenRouter /key tidak valid.") from exc


def _resolve_profile_account_tier(provider_id, requested_tier, api_key):
    requested = str(requested_tier or "auto").strip().lower()
    if requested not in {"auto", "free", "paid"}:
        raise ValueError("Account tier harus Auto, Free, atau Paid.")
    if provider_id == "cloudflare_workers_ai":
        # Cloudflare token verification does not disclose the account's Workers
        # plan. Auto allows models documented as Workers-Free eligible, while
        # excluding models that explicitly require paid billing.
        if requested == "paid":
            return "paid", "user_confirmed: Cloudflare Paid usage selected explicitly; check account billing and neuron consumption."
        if requested == "free":
            return "free", "user_selected: models eligible for Workers Free; 10,000 Neurons/day shared allocation applies."
        return "free_unconfirmed", (
            "free_model_filter: Auto excludes models documented as requiring paid billing. "
            "The token does not reveal the account's Workers plan. Workers AI includes a shared 10,000 Neurons/day "
            "free allocation; Workers Free requests stop above the limit, while Workers Paid bills overage."
        )
    if provider_id == "requesty":
        # Requesty billing is model-based, not a single Free/Paid key tier.
        # /v1/models is authenticated and already scopes the catalogue to the
        # organization and this API key's approved-model access list.
        if requested == "free":
            return "free", "user_filter: only models in Requesty's official Free Models catalogue."
        if requested == "paid":
            return "paid", "user_filter: paid/approved models; pricing is evaluated per model."
        return "all", "provider_detected: authenticated Requesty /v1/models key-scoped catalogue; Free/Paid is model-based."
    if provider_id == "anthropic":
        if requested == "free":
            raise AccountTierMismatch(
                "Anthropic direct API tidak menyediakan tier inference Free; penggunaan API ditagih berdasarkan token."
            )
        return "paid", "provider_pricing: Anthropic direct API usage is billed per token."
    if provider_id == "openrouter":
        # /key reports is_free_tier for this exact authenticated inference key.
        detected, message = _detect_openrouter_funding_tier(api_key)
        if requested == "paid" and detected == "free":
            raise AccountTierMismatch(
                "OpenRouter menandai API key ini sebagai Free tier. "
                "Model Paid tidak akan ditampilkan untuk key ini."
            )
        if requested == "free":
            return "free", "user_selected: Free models only. " + message
        if requested == "paid":
            return "paid", "user_selected: Paid models allowed by this OpenRouter key. " + message
        return detected, "provider_detected: " + message
    if requested in {"free", "paid"}:
        return requested, "user_confirmed: selected explicitly in SIFO."
    if provider_id in {"openai", "deepseek"}:
        return "paid", "provider_pricing: direct API usage is billed per token."
    if provider_id == "google":
        if requested == "auto":
            # API keys cannot reveal project billing tier. Auto therefore only
            # exposes models with a published Free Tier, while clearly retaining
            # the billing caveat instead of falsely claiming that the project is Free.
            return "free_unconfirmed", (
                "free_model_filter: only models with official Free Tier pricing are enabled. "
                "Google project billing tier cannot be read from an API key; confirm the project is Free in AI Studio."
            )
        return requested, "user_confirmed: Google project tier selected explicitly in SIFO."
    if provider_id == "groq":
        # Groq's authenticated inference key does not reveal the organization billing
        # plan. Auto therefore keeps only the official Free Plan model allowlist.
        return "free_unconfirmed", (
            "free_plan_model_filter: Auto enables only chat models listed in Groq's official Free Plan Limits. "
            "The API key cannot reveal the organization billing plan; confirm Free/Paid in the Groq console."
        )
    return "free", "safe_default: only provider-confirmed Free models are enabled in Auto."


def _models_allowed_for_tier(provider_id, catalog, resolved_tier):
    if provider_id in {"google", "groq", "cloudflare_workers_ai"} and resolved_tier == "free_unconfirmed":
        # Auto never enables models outside the provider's maintained Free-eligible catalogue.
        return [item for item in catalog if item.get("tier_class") == "free"]
    if provider_id == "requesty":
        if resolved_tier == "free":
            return [item for item in catalog if item.get("tier_class") == "free"]
        if resolved_tier == "all":
            # The authenticated catalogue may show unknown-priced models, but
            # they remain visibly unclassified and are never selected by Auto.
            return list(catalog)
        if resolved_tier == "paid":
            # Paid selection still requires explicit pricing evidence. An
            # approved model with unknown pricing must not be presented as Paid.
            return [
                item for item in catalog
                if item.get("tier_class") in {"free", "paid"}
            ]
        return []
    if resolved_tier == "free":
        return [item for item in catalog if item.get("tier_class") == "free"]
    if resolved_tier != "paid":
        return []
    if provider_id == "openrouter":
        # :free variants are guaranteed without a credit purchase. Other $0
        # models may require a funded account; Paid mode is the explicit choice.
        return [
            item for item in catalog
            if item.get("tier_class") in {"free", "zero_price_credit_may_be_required", "paid"}
        ]
    if provider_id == "google":
        # Paid projects may select current generateContent models returned by
        # ListModels. Unknown pricing is never labelled Free; metadata checks
        # are read-only and do not verify project billing or generation quota.
        return [item for item in catalog if item.get("tier_class") in {"free", "paid", "unknown"}]
    if provider_id == "requesty":
        return [item for item in catalog if item.get("tier_class") in {"free", "paid"}]
    if provider_id == "groq":
        return [item for item in catalog if item.get("tier_class") in {"free", "paid", "unknown"}]
    if provider_id in {"openai", "deepseek"}:
        return [item for item in catalog if item.get("tier_class") == "paid"]
    # An explicitly confirmed Paid tier may use unknown-priced endpoints, but SIFO
    # labels them "price not supplied" rather than falsely calling them Free.
    return [
        item for item in catalog
        if item.get("tier_class") in {"free", "paid", "zero_price_credit_may_be_required", "unknown"}
    ]


def _annotate_catalog_for_account(provider_id, catalog, resolved_tier):
    output = []
    for item in catalog:
        copy = dict(item)
        if (provider_id in {"google", "groq"} and resolved_tier == "paid"):
            copy["account_cost_class"] = "paid"
        elif copy.get("tier_class") == "unknown":
            copy["account_cost_class"] = "unknown"
        elif copy.get("tier_class") == "zero_price_credit_may_be_required":
            copy["account_cost_class"] = "zero_price_credit_may_be_required"
        else:
            copy["account_cost_class"] = copy.get("tier_class")
        output.append(copy)
    return output


def detect_custom_provider(api_key, provider_hint="", account_id=""):
    """Resolve known API-key formats to registered provider endpoints and transports."""
    # Providers use OpenAI-compatible endpoints unless a dedicated native adapter
    # is registered (currently Google Gemini and Anthropic). Native-only APIs such
    # as AWS Bedrock and Azure deployments are not mislabeled as compatible.
    # Keep auto-detection and the profile identity registry in sync. Only providers
    # listed here are treated as supported API endpoints; unknown keys can still
    # use an explicit provider hint or a custom OpenAI-compatible Base URL.
    presets = {
        provider_id: (label, f"https://{host}{path}")
        for provider_id, (label, host, path) in _CUSTOM_PROVIDER_ENDPOINTS.items()
    }
    key = normalize_provider_api_key(api_key)
    provider = str(provider_hint or "").strip().lower()
    if provider == "cloudflare":
        provider = "cloudflare_workers_ai"
    if not provider:
        if key.startswith(("cfut_", "cfat_", "cfk_")):
            provider = "cloudflare_workers_ai"
        elif key.startswith("sk-or-v1-"):
            provider = "openrouter"
        elif key.startswith(("rqsty-", "rqy_")):
            # Requesty keys may use these legacy prefixes; current official
            # Quickstart also documents sk- keys, verified against /v1/models.
            provider = "requesty"
        elif key.startswith("gsk_"):
            provider = "groq"
        elif key.startswith(("AQ.", "AIza")):
            # AI Studio current authorization-key format and legacy standard API keys.
            provider = "google"
        elif key.startswith(("xai-", "xai_")):
            provider = "xai"
        elif key.startswith(("csk-", "csk_")):
            provider = "cerebras"
        elif key.startswith("fw_"):
            provider = "fireworks"
        elif key.startswith("pplx-"):
            provider = "perplexity"
        elif key.startswith("ms-"):
            # ModelScope inference access tokens use the documented ms- prefix.
            provider = "modelscope"
        elif key.startswith("hf_"):
            # Hugging Face user access tokens use the hf_ prefix and the official
            # Inference Providers OpenAI-compatible router.
            provider = "huggingface"
        elif key.startswith("bce-v3/"):
            # Baidu Qianfan's documented API-key authorization token format.
            provider = "baidu_qianfan"
        elif key.startswith("sk-ant-"):
            # Anthropic API keys have a provider-specific sk-ant- prefix.
            provider = "anthropic"
        elif key.startswith("nvapi-"):
            # NVIDIA NIM and Novita may issue the same nvapi- prefix. Identify
            # the owner with read-only /models requests instead of stopping at
            # the prefix; never send a billable chat-completion probe.
            candidates = (
                ("nvidia", "https://integrate.api.nvidia.com/v1"),
                ("novita", "https://api.novita.ai/v3/openai"),
            )
            matches = []
            for candidate, endpoint in candidates:
                try:
                    probe = requests.get(
                        endpoint + "/models",
                        headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
                        timeout=(3, 6),
                    )
                    payload = probe.json() if probe.status_code == 200 else {}
                    if (probe.status_code == 200 and isinstance(payload, dict)
                            and isinstance(payload.get("data"), list)):
                        matches.append(candidate)
                except (requests.RequestException, ValueError, TypeError):
                    continue
            if len(matches) == 1:
                provider = matches[0]
            elif len(matches) > 1:
                raise ValueError("Key nvapi- diterima oleh lebih dari satu endpoint. Pilih NVIDIA NIM atau Novita secara manual.")
            else:
                raise ValueError("Key nvapi- belum dapat diverifikasi pada NVIDIA NIM maupun Novita. Periksa key atau pilih provider secara manual.")
        elif key.startswith("sk-proj-") or key.startswith("sk-svcacct-"):
            provider = "openai"
        elif key.startswith("sk-"):
            # Several compatible providers issue keys with the shared sk- prefix.
            # Verify only the providers known to use this prefix, using authenticated,
            # read-only GET /models calls. Never send a completion or spend model tokens.
            candidates = (
                ("openai", "https://api.openai.com/v1"),
                ("requesty", "https://router.requesty.ai/v1"),
                ("deepseek", "https://api.deepseek.com/v1"),
                ("siliconflow", "https://api.siliconflow.com/v1"),
            )
            matches, statuses = [], {}
            for candidate, endpoint in candidates:
                try:
                    probe = requests.get(
                        endpoint + "/models",
                        headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
                        timeout=(3, 8),
                    )
                    statuses[candidate] = probe.status_code
                    payload = probe.json() if probe.status_code == 200 else {}
                    entries = payload.get("data") if isinstance(payload, dict) else None
                    has_model_list = probe.status_code == 200 and isinstance(entries, list)
                    has_model_ids = has_model_list and any(
                        isinstance(item, dict) and isinstance(item.get("id"), str)
                        and item["id"].strip() for item in entries
                    )
                    # Requesty's official /v1/models endpoint is authenticated.
                    # An empty list can still prove which gateway answered; the
                    # catalogue stage then reports that no models are approved.
                    if has_model_list and (candidate == "requesty" or has_model_ids):
                        matches.append(candidate)
                except (requests.RequestException, ValueError, TypeError, AttributeError):
                    statuses[candidate] = "network_or_invalid_response"
            if len(matches) == 1:
                provider = matches[0]
            elif len(matches) > 1:
                raise ValueError(
                    "Key berformat sk- diterima oleh lebih dari satu provider "
                    f"({', '.join(matches)}). Pilih provider asal key secara manual."
                )
            elif statuses.get("requesty") in (402, 403):
                # Requesty officially issues sk- keys. Route this candidate to
                # its detailed auth/access diagnostic rather than guessing another vendor.
                provider = "requesty"
            else:
                raise ValueError(
                    "Key sk- belum terverifikasi. Status pemeriksaan read-only: "
                    + ", ".join(f"{name}={status}" for name, status in statuses.items())
                    + ". Pilih provider asal key secara manual bila key berasal dari Requesty, "
                    "OpenAI, DeepSeek, atau SiliconFlow."
                )
        else:
            raise ValueError("Provider tidak dapat dikenali dari format key. Pilih provider pada opsi deteksi.")
    if provider not in presets:
        raise ValueError("Provider belum didukung untuk deteksi otomatis.")
    if provider == "cloudflare_workers_ai":
        # Validate credential format before constructing the account-scoped endpoint.
        _cloudflare_token_verify_urls(key, "00000000000000000000000000000000")
        account_id = str(account_id or "").strip()
        if not re.fullmatch(r"[0-9a-fA-F]{32}", account_id):
            raise ValueError(
                "Cloudflare Account ID wajib diisi dengan 32 karakter heksadesimal."
            )
        label = _CUSTOM_PROVIDER_ENDPOINTS[provider][0]
        base_url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1"
        return provider, label, _valid_custom_base_url(base_url)
    label, base_url = presets[provider]
    return provider, label, base_url


def auto_configure_custom_provider(api_key, provider_hint="", account_tier="auto", account_id=""):
    """Detect provider and activate only a model verified for its selected account tier."""
    api_key = normalize_provider_api_key(api_key)
    provider, label, base_url = detect_custom_provider(api_key, provider_hint, account_id=account_id)
    # Authenticate and resolve OpenRouter key capabilities before fetching the
    # public model catalogue. /models can return public data even for an invalid key.
    resolved_tier, detection = _resolve_profile_account_tier(provider, account_tier, api_key)
    full_catalog = discover_profile_model_catalog(provider, base_url, api_key)
    allowed_catalog = _models_allowed_for_tier(provider, full_catalog, resolved_tier)
    models = [item["id"] for item in allowed_catalog]
    if resolved_tier == "unresolved":
        raise RuntimeError(
            f"Tier billing {label} tidak dapat dibaca dari API key biasa. "
            "Pilih Free hanya jika project/organization benar-benar memakai paket Free, "
            "atau Paid jika billing sudah aktif."
        )
    if not models:
        raise RuntimeError(
            f"Tidak ada model yang terbukti cocok untuk Account tier {resolved_tier.upper()} pada {label}. "
            "Auto hanya memilih model Free yang terverifikasi. Pilih Paid hanya jika billing provider aktif."
        )
    preferred = {
        "cloudflare_workers_ai": _CLOUDFLARE_AUTO_PREFERRED_MODEL_IDS,
        "requesty": (
            "nvidia/nemotron-3.5-lightning-30b-a3b",
            "google/gemma-4-31b-it",
            "nvidia/nemotron-3-ultra-550b-a55b",
        ),
        "google": (
            "gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite",
            "gemini-3.1-flash-lite",
        ),
        "groq": ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"),
        "openai": ("gpt-4.1-mini", "gpt-4o-mini"),
        "deepseek": ("deepseek-flash", "deepseek-v4-pro", "deepseek-chat"),
    }.get(provider, ())
    model = next((candidate for candidate in preferred if candidate in models), None)
    if provider == "cloudflare_workers_ai":
        # Prefer the three current, documented Workers AI tool-capable models.
        # If the catalogue adds a new model before SIFO's preference list is
        # updated, only use it when Cloudflare explicitly marks function_calling.
        # Text Generation alone does not prove that a model can handle SIFO tools.
        if not model:
            model = next((
                item["id"] for item in allowed_catalog
                if isinstance(item, dict)
                and item.get("tier_class") in {"free", "paid"}
                and item.get("function_calling") is True
            ), None)
        if not model:
            raise RuntimeError(
                "Cloudflare menemukan model Text Generation, tetapi tidak ada model yang "
                "terbukti mendukung function calling untuk chat SIFO. Auto tidak akan "
                "mengaktifkan model teks biasa yang mungkin gagal menerima tools. "
                "Pilih model yang pada katalog Cloudflare memiliki fitur Function calling."
            )
    if provider == "google":
        if resolved_tier in {"free", "free_unconfirmed"}:
            free_ids = [item["id"] for item in allowed_catalog if item.get("tier_class") == "free"]
            free_preferred = (
                "gemini-3.8-flash", "gemini-3.6-flash",
                "gemini-3.5-flash-lite", "gemini-3.1-flash-lite",
            )
            model = next((candidate for candidate in free_preferred if candidate in free_ids), None)
            if not model:
                raise RuntimeError(
                    "API key Gemini valid, tetapi katalog project ini tidak memuat model dengan harga Free Tier resmi. "
                    "Periksa project AI Studio atau pilih Paid hanya bila billing memang aktif."
                )
        else:
            paid_ids = [
                item["id"] for item in allowed_catalog
                if item.get("tier_class") == "paid"
            ]
            paid_preferred = (
                "gemini-4-neon", "gemini-4-carbon",
                "gemini-3.1-pro-preview", "gemini-3.1-pro-preview-customtools",
            )
            model = next((candidate for candidate in paid_preferred if candidate in paid_ids), None)
            if not model:
                raise RuntimeError(
                    "Project Gemini Paid dipilih, tetapi katalog tidak memuat model yang diketahui berbayar. "
                    "Pilih model dari daftar harga resmi setelah memeriksa billing project."
                )
    if provider == "groq" and resolved_tier == "paid":
        # Groq /models returns active model IDs, not billing prices. Paid is an
        # explicit user confirmation, so select a known chat model from that
        # authenticated live catalogue and label its account cost as Paid.
        model = next((candidate for candidate in preferred if candidate in models), None)
        if not model:
            raise RuntimeError(
                "API key Groq valid, tetapi tidak ada model chat default yang dikenal pada katalog /models. "
                "Pilih model chat yang tersedia secara manual setelah memeriksa harga dan aksesnya."
            )
    if provider == "requesty":
        if resolved_tier in {"all", "free"}:
            # Auto may expose every key-approved model, but activation must not
            # start a paid route unexpectedly. Prefer a documented Free model.
            free_ids = [item["id"] for item in allowed_catalog if item.get("tier_class") == "free"]
            model = next((candidate for candidate in preferred if candidate in free_ids), None) or (free_ids[0] if free_ids else None)
            if not model:
                raise RuntimeError(
                    "API key Requesty berhasil dibaca, tetapi tidak ada model Free yang disetujui untuk key ini. "
                    "Model berbayar tetap tersedia di katalog; pilih Paid hanya setelah memeriksa harga model."
                )
        else:
            paid_models = [item for item in allowed_catalog if item.get("tier_class") == "paid"]
            def requesty_price_sum(item):
                input_price = _number_or_none(item.get("prompt_price"))
                output_price = _number_or_none(item.get("completion_price"))
                return input_price + output_price if input_price is not None and output_price is not None else float("inf")
            paid_models.sort(key=requesty_price_sum)
            model = next((item["id"] for item in paid_models if requesty_price_sum(item) < float("inf")), None)
            if not model:
                raise RuntimeError("Tidak ada model Requesty berbayar dengan harga input dan output yang terverifikasi.")
    if provider == "openrouter":
        if resolved_tier == "free":
            model = next((item["id"] for item in allowed_catalog if item.get("tier_class") == "free"), None)
        else:
            paid = [
                item for item in allowed_catalog
                if item.get("tier_class") == "paid"
            ]
            def price_sum(item):
                prompt = _number_or_none(item.get("prompt_price"))
                completion = _number_or_none(item.get("completion_price"))
                return prompt + completion if prompt is not None and completion is not None else float("inf")
            paid.sort(key=price_sum)
            model = next((item["id"] for item in paid if price_sum(item) < float("inf")), model)
    if not model:
        model = models[0]
    if provider == "requesty":
        verify_requesty_api_key(api_key, full_catalog, model=model)
    if provider == "google":
        _probe_gemini_model_access(api_key, model)
    annotated = _annotate_catalog_for_account(provider, allowed_catalog, resolved_tier)
    # The persistence helper returns the safe profile summary (including its
    # stable ID). Re-reading the JSON file here is redundant and makes the
    # activation path fragile when storage is mocked or concurrently updated.
    profile = _persist_verified_custom_profile(
        label, base_url, api_key, model, [item["id"] for item in annotated],
        provider_id=provider, account_tier=account_tier, resolved_tier=resolved_tier,
        tier_detection=detection, full_model_catalog=full_catalog,
        allowed_model_catalog=annotated,
    )
    if not isinstance(profile, dict) or not profile.get("id"):
        raise RuntimeError("Profil API tidak dapat disimpan.")
    aktifkan_custom_profile(profile["id"], model=model)
    simpan_konfig("custom_openai", model)
    return {
        "profile_id": profile["id"], "provider": provider, "detected_provider": provider,
        "provider_label": label, "label": label, "base_url": base_url, "model": model,
        "models": [item["id"] for item in annotated], "total": len(annotated),
        "active": True, "verification_status": "valid",
        "account_tier": account_tier, "resolved_tier": resolved_tier,
        "tier_detection": detection,
        "model_pricing": next((item for item in annotated if item.get("id") == model), None),
    }


def simpan_custom_provider(label, base_url, model, api_key=None, models=None):
    """Save an OpenAI-compatible endpoint and its selectable model catalogue."""
    label = label.strip() if isinstance(label, str) else ""
    model = model.strip() if isinstance(model, str) else ""
    if not label or len(label) > 60 or "\n" in label or "\r" in label or any(ord(ch) < 32 or ord(ch) == 127 for ch in label):
        raise ValueError("Nama provider wajib diisi (maksimal 60 karakter, tanpa baris baru).")
    if not model or len(model) > 160 or any(ch.isspace() for ch in model):
        raise ValueError("Model ID wajib diisi tanpa spasi (maksimal 160 karakter).")
    base_url = _valid_custom_base_url(base_url)
    if api_key is not None and (not isinstance(api_key, str) or len(api_key) > 4096 or "\n" in api_key or "\r" in api_key or any(ord(ch) < 32 or ord(ch) == 127 for ch in api_key)):
        raise ValueError("API key tidak valid.")
    env_path = os.path.join(settings.BASE_DIR, ".env")
    existing = {}
    try:
        with open(env_path, "r", encoding="utf-8") as stream:
            for line in stream:
                if "=" in line and not line.lstrip().startswith("#"):
                    k, v = line.rstrip("\n").split("=", 1)
                    existing[k.strip()] = v
    except FileNotFoundError:
        pass
    existing["SIFO_CUSTOM_API_LABEL"] = label
    existing["SIFO_CUSTOM_API_BASE_URL"] = base_url
    existing["SIFO_CUSTOM_API_MODEL"] = model
    if models is not None:
        clean_models = sorted({item.strip() for item in models if isinstance(item, str) and item.strip() and len(item.strip()) <= 200})
        if model not in clean_models:
            clean_models.insert(0, model)
        existing["SIFO_CUSTOM_API_MODELS"] = json.dumps(clean_models[:1000], ensure_ascii=False)
    if api_key:
        existing["SIFO_CUSTOM_API_KEY"] = api_key
    # Empty key preserves an already saved secret; user can explicitly clear it.
    lines = []
    seen = set()
    try:
        with open(env_path, "r", encoding="utf-8") as stream:
            for line in stream:
                key = line.split("=", 1)[0].strip() if "=" in line and not line.lstrip().startswith("#") else ""
                if key in existing:
                    lines.append(f"{key}={existing[key]}\n")
                    seen.add(key)
                else:
                    lines.append(line if line.endswith("\n") else line + "\n")
    except FileNotFoundError:
        pass
    for key in ("SIFO_CUSTOM_API_LABEL", "SIFO_CUSTOM_API_BASE_URL", "SIFO_CUSTOM_API_MODEL", "SIFO_CUSTOM_API_MODELS", "SIFO_CUSTOM_API_KEY"):
        if key in existing and key not in seen:
            lines.append(f"{key}={existing[key]}\n")
    fd, temp_path = tempfile.mkstemp(prefix=".sifo-env-", dir=settings.BASE_DIR, text=True)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.writelines(lines)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_path, env_path)
        os.chmod(env_path, 0o600)
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)
    os.environ["SIFO_CUSTOM_API_LABEL"] = label
    os.environ["SIFO_CUSTOM_API_BASE_URL"] = base_url
    os.environ["SIFO_CUSTOM_API_MODEL"] = model
    if models is not None:
        os.environ["SIFO_CUSTOM_API_MODELS"] = existing["SIFO_CUSTOM_API_MODELS"]
    if api_key:
        os.environ["SIFO_CUSTOM_API_KEY"] = api_key
    PROVIDERS["custom_openai"]["label"] = label
    PROVIDERS["custom_openai"]["base_url"] = base_url
    saved_models = _custom_models()
    PROVIDERS["custom_openai"]["models"] = saved_models
    return {"provider": "custom_openai", "model": model, "models": saved_models, "label": label, "base_url": base_url,
            "key_ada": bool(os.environ.get("SIFO_CUSTOM_API_KEY"))}


def uji_custom_provider_config(base_url, model, api_key=""):
    """Verify the exact unsaved endpoint/key/model from the Custom AI form.

    This uses the provider's read-only model catalogue endpoint. It does not
    switch the active model, persist credentials, or send a billable completion.
    """
    base_url = _valid_custom_base_url(str(base_url or "").strip())
    model = str(model or "").strip()
    api_key = str(api_key or "").strip()
    if not model or len(model) > 200 or any(ch.isspace() for ch in model):
        raise ValueError("Model ID wajib diisi tanpa spasi (maksimal 200 karakter).")
    if len(api_key) > 4096 or any(ord(ch) < 32 or ord(ch) == 127 for ch in api_key):
        raise ValueError("Format API key tidak valid.")
    provider_id, provider_label = _custom_provider_identity(base_url)
    try:
        catalogue = discover_profile_model_catalog(provider_id, base_url, api_key)
    except (ValueError, RuntimeError):
        raise
    except Exception as exc:
        raise RuntimeError("Tes endpoint gagal (" + exc.__class__.__name__ + ").") from exc
    model_ids = {
        item.get("id") for item in catalogue
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }
    if not model_ids:
        raise RuntimeError("Endpoint dapat dijangkau, tetapi tidak mengembalikan katalog model yang dapat diverifikasi.")
    return {
        "ok": True,
        "provider_id": provider_id,
        "provider_label": provider_label,
        "model": model,
        "model_available": model in model_ids,
        "model_total": len(model_ids),
        "message": (
            "Endpoint terhubung dan Model ID ditemukan pada katalog. Tes ini tidak mengirim completion atau membuktikan hak penggunaan chat."
            if model in model_ids else
            "Endpoint terhubung, tetapi Model ID belum ditemukan pada katalog. Periksa Model ID atau muat katalog."
        ),
        "probe": "read_only_model_catalogue",
    }


def uji_custom_provider():
    """Make an explicit, low-token chat-completions probe using saved settings."""
    custom = status_custom_provider()
    if not custom["base_url"] or not custom["model"]:
        raise RuntimeError("Simpan Base URL dan Model ID terlebih dahulu.")
    key = _api_key("custom_openai")
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    try:
        response = requests.post(
            f"{custom['base_url']}/chat/completions",
            json={"model": custom["model"], "messages": [{"role": "user", "content": "Reply only OK."}], "max_tokens": 8, "stream": False},
            headers=headers, timeout=(5, 25),
        )
        if response.status_code >= 400:
            raise RuntimeError(f"Endpoint menolak permintaan (HTTP {response.status_code}). Periksa URL, model, dan API key.")
        data = response.json()
        if not isinstance(data, dict) or not isinstance(data.get("choices"), list) or not data["choices"]:
            raise RuntimeError("Endpoint merespons, tetapi formatnya bukan OpenAI Chat Completions.")
    except requests.RequestException as exc:
        raise RuntimeError(f"Tidak dapat terhubung ke endpoint: {exc.__class__.__name__}. Periksa alamat dan jaringan.") from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise RuntimeError("Respons endpoint tidak valid atau bukan format OpenAI-compatible.") from exc
    return {"ok": True, "model": custom["model"], "label": custom["label"], "http_status": response.status_code}

CUSTOM_PROFILES_PATH = os.path.join(settings.BASE_DIR, "custom_ai_profiles.json")
_CUSTOM_PROFILES_LOCK = threading.RLock()



_CUSTOM_PROVIDER_ENDPOINTS = {
    "openrouter": ("OpenRouter", "openrouter.ai", "/api/v1"),
    "requesty": ("Requesty", "router.requesty.ai", "/v1"),
    "google": ("Google AI Studio / Gemini", "generativelanguage.googleapis.com", "/v1beta/openai"),
    "openai": ("OpenAI", "api.openai.com", "/v1"),
    # DeepSeek's current official API reference uses https://api.deepseek.com
    # as the base URL (GET /models, POST /chat/completions), without /v1.
    "deepseek": ("DeepSeek", "api.deepseek.com", ""),
    "groq": ("Groq", "api.groq.com", "/openai/v1"),
    "mistral": ("Mistral AI", "api.mistral.ai", "/v1"),
    "together": ("Together AI", "api.together.xyz", "/v1"),
    "fireworks": ("Fireworks AI", "api.fireworks.ai", "/inference/v1"),
    "cerebras": ("Cerebras", "api.cerebras.ai", "/v1"),
    "xai": ("xAI", "api.x.ai", "/v1"),
    "perplexity": ("Perplexity", "api.perplexity.ai", ""),
    "nvidia": ("NVIDIA NIM", "integrate.api.nvidia.com", "/v1"),
    "novita": ("Novita AI", "api.novita.ai", "/v3/openai"),
    "sambanova": ("SambaNova", "api.sambanova.ai", "/v1"),
    "deepinfra": ("DeepInfra", "api.deepinfra.com", "/v1/openai"),
    "siliconflow": ("SiliconFlow", "api.siliconflow.com", "/v1"),
    "hyperbolic": ("Hyperbolic", "api.hyperbolic.xyz", "/v1"),
    "nebius": ("Nebius AI Studio", "api.studio.nebius.ai", "/v1"),
    "lambda": ("Lambda AI", "api.lambdalabs.com", "/v1"),
    "venice": ("Venice AI", "api.venice.ai", "/api/v1"),
    "friendli": ("Friendli AI", "api.friendli.ai", "/serverless/v1"),
    "inference_net": ("Inference.net", "api.inference.net", "/v1"),
    "01ai": ("01.AI", "api.01.ai", "/v1"),
    "moonshot": ("Moonshot AI / Kimi", "api.moonshot.ai", "/v1"),
    "zhipu": ("Zhipu AI / GLM", "open.bigmodel.cn", "/api/paas/v4"),
    "dashscope": ("Alibaba Cloud Model Studio / Qwen", "dashscope-intl.aliyuncs.com", "/compatible-mode/v1"),
    "minimax": ("MiniMax", "api.minimax.io", "/v1"),
    "modelscope": ("ModelScope Inference", "api-inference.modelscope.cn", "/v1"),
    "baidu_qianfan": ("Baidu Qianfan", "qianfan.baidubce.com", "/v2"),
    "volcengine": ("Volcengine Ark", "ark.cn-beijing.volces.com", "/api/v3"),
    "huggingface": ("Hugging Face Inference Providers", "router.huggingface.co", "/v1"),
    "anthropic": ("Anthropic Claude", "api.anthropic.com", "/v1"),
    # Cloudflare Workers AI uses a dynamic account-scoped OpenAI-compatible URL.
    "cloudflare_workers_ai": ("Cloudflare Workers AI", "api.cloudflare.com", "/client/v4/accounts"),
}


def _custom_provider_identity(base_url):
    """Identify a known API only when both its hostname and API path match."""
    try:
        parsed = urlsplit(_valid_custom_base_url(base_url))
    except ValueError:
        return "custom", "Custom Endpoint"
    host = (parsed.hostname or "").lower().rstrip(".")
    path = (parsed.path or "").rstrip("/")
    if host in {"router.requesty.ai", "router.eu.requesty.ai"} and path == "/v1":
        return "requesty", "Requesty"
    if host == "api.cloudflare.com" and re.fullmatch(
        r"/client/v4/accounts/[0-9a-fA-F]{32}/ai/v1", path
    ):
        return "cloudflare_workers_ai", "Cloudflare Workers AI"
    # Existing saved profiles may still carry the older /v1 suffix. Keep them
    # recognized, while newly detected keys use DeepSeek's current documented
    # root base URL.
    if host == "api.deepseek.com" and path in {"", "/v1"}:
        return "deepseek", "DeepSeek"
    for provider_id, (label, expected_host, expected_path) in _CUSTOM_PROVIDER_ENDPOINTS.items():
        if host == expected_host and path == expected_path:
            return provider_id, label
    return "custom", "Custom Endpoint"


def _utc_now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _safe_profile_summary(profile):
    provider_id, provider_label = _custom_provider_identity(profile.get("base_url", ""))
    if profile.get("provider_id") in _CUSTOM_PROVIDER_ENDPOINTS:
        provider_id = profile["provider_id"]
        provider_label = _CUSTOM_PROVIDER_ENDPOINTS[provider_id][0]
    raw_models = profile.get("models", [])
    models = list(dict.fromkeys(
        item.strip() for item in raw_models
        if isinstance(item, str) and item.strip()
    )) if isinstance(raw_models, list) else []

    # Return model IDs and public pricing metadata, never API-key material.
    full_model_catalog = []
    catalog_models = []
    raw_catalog = profile.get("full_model_catalog", [])
    if isinstance(raw_catalog, list):
        for item in raw_catalog:
            if not isinstance(item, dict):
                continue
            model_id = item.get("id")
            if not isinstance(model_id, str) or not model_id.strip():
                continue
            model_id = model_id.strip()
            if model_id not in catalog_models:
                catalog_models.append(model_id)
            full_model_catalog.append({
                key: item.get(key)
                for key in (
                    "id", "name", "description", "author", "task",
                    "tier_class", "source", "prompt_price", "completion_price",
                    "context_length", "api",
                )
                if item.get(key) is not None
            })
    for model_id in models + ([profile.get("model")] if isinstance(profile.get("model"), str) else []):
        if model_id and model_id not in catalog_models:
            catalog_models.append(model_id)

    allowed_catalog = profile.get("allowed_model_catalog", [])
    if not isinstance(allowed_catalog, list):
        allowed_catalog = []
    return {
        "id": profile.get("id", ""),
        "label": str(profile.get("label") or "Custom AI")[:80],
        "provider_id": provider_id,
        "provider_label": provider_label,
        "base_url": profile.get("base_url", ""),
        "model": profile.get("model", ""),
        "models": models,
        "catalog_models": catalog_models,
        "model_total": len(models),
        "catalog_model_total": len(catalog_models),
        "key_ada": bool(profile.get("api_key")),
        "verification_status": profile.get("verification_status", "unchecked"),
        "verification_message": str(profile.get("verification_message", ""))[:400],
        "verified_at": profile.get("verified_at", ""),
        "account_tier": profile.get("account_tier", "auto"),
        "resolved_tier": profile.get("resolved_tier", "unresolved"),
        "tier_detection": profile.get("tier_detection", "safe_default"),
        "model_catalog": allowed_catalog,
        "full_model_catalog": full_model_catalog,
        "active": False,
        "source": profile.get("source", "manual"),
    }


def _persist_verified_custom_profile(
    label, base_url, api_key, model, models, provider_id=None,
    account_tier="auto", resolved_tier="free", tier_detection="safe_default",
    full_model_catalog=None, allowed_model_catalog=None,
    verification_status="valid", verification_message=None,
    _replace_profile_id=None,
):
    """Persist only after provider, URL, key, model and billing-tier checks pass."""
    label = label.strip() if isinstance(label, str) else ""
    model = model.strip() if isinstance(model, str) else ""
    api_key = api_key.strip() if isinstance(api_key, str) else ""
    if not label or len(label) > 60 or any(ord(ch) < 32 or ord(ch) == 127 for ch in label):
        raise ValueError("Nama profil wajib diisi (maksimal 60 karakter).")
    if not api_key or len(api_key) > 4096 or any(ord(ch) < 32 or ord(ch) == 127 for ch in api_key):
        raise ValueError("API key wajib diisi dan harus valid.")
    if not model or len(model) > 200 or any(ch.isspace() for ch in model):
        raise ValueError("Model ID wajib diisi tanpa spasi (maksimal 200 karakter).")
    base_url = _valid_custom_base_url(base_url)
    # Preserve provider catalogue order (usually Free before Paid); sorting
    # alphabetically can place a paid model above a verified Free model.
    clean_models = list(dict.fromkeys(
        item.strip() for item in (models or [])
        if isinstance(item, str) and item.strip() and len(item.strip()) <= 200
    ))
    if model not in clean_models and resolved_tier != "unresolved":
        raise ValueError("Model tidak cocok dengan katalog dan Account tier profil ini.")
    detected_id, detected_label = _custom_provider_identity(base_url)
    if provider_id:
        provider_id = str(provider_id).strip().lower()
        if provider_id not in _CUSTOM_PROVIDER_ENDPOINTS or detected_id != provider_id:
            raise ValueError("Provider tidak cocok dengan hostname/path Base URL.")
    else:
        provider_id = detected_id
    data = _read_custom_profiles()
    profiles = data.setdefault("profiles", [])
    if _replace_profile_id is not None:
        profile = next((
            item for item in profiles
            if isinstance(item, dict) and item.get("id") == str(_replace_profile_id)
        ), None)
        if profile is None:
            raise ValueError("Profil Custom AI tidak ditemukan saat proses penyimpanan edit.")
    else:
        profile = next((
            item for item in profiles
            if isinstance(item, dict)
            and item.get("base_url", "").rstrip("/") == base_url
            and item.get("api_key") == api_key
        ), None)
    if profile is None:
        if len(profiles) >= 100:
            raise ValueError("Maksimal 100 profil API key.")
        profile = {"id": uuid.uuid4().hex[:16]}
        profiles.append(profile)
    profile.update({
        "label": label,
        "base_url": base_url,
        "api_key": api_key,
        "model": model,
        "models": clean_models[:1000],
        "provider_id": provider_id,
        "account_tier": account_tier,
        "resolved_tier": resolved_tier,
        "tier_detection": str(tier_detection or "")[:400],
        "full_model_catalog": [
            item for item in (full_model_catalog or [])
            if isinstance(item, dict) and isinstance(item.get("id"), str)
        ][:1000],
        "allowed_model_catalog": [
            item for item in (allowed_model_catalog or [])
            if isinstance(item, dict) and isinstance(item.get("id"), str)
        ][:1000],
        "verification_status": verification_status,
        "verification_message": (
            str(verification_message)[:400] if verification_message
            else (
                "API key and Gemini model metadata verified read-only. Auto enables only models with official Free Tier pricing; "
                "Google project billing tier is not exposed by the API key. Confirm the project is Free in AI Studio."
                if provider_id == "google" and resolved_tier == "free_unconfirmed"
                else (
                    "Groq API key authenticated through GET /models. Auto enables only models in Groq's official Free Plan Limits allowlist; "
                    "the API key does not expose organization billing tier. Confirm the organization is on Free in the Groq console."
                    if provider_id == "groq" and resolved_tier == "free_unconfirmed"
                    else f"API key, endpoint and model verified for {resolved_tier.upper()} tier."
                )
            )
        ),
        "verified_at": _utc_now_iso(),
    })
    _write_custom_profiles(data)
    return _safe_profile_summary(profile)


def verifikasi_custom_profile(profile_id, model=None, raise_on_error=False):
    """Re-check a saved API key, endpoint, selected model and account-tier eligibility."""
    data = _read_custom_profiles()
    profile = next((
        item for item in data.get("profiles", [])
        if isinstance(item, dict) and item.get("id") == str(profile_id)
    ), None)
    if profile is None:
        raise ValueError("Profil Custom AI tidak ditemukan.")
    base_url = profile.get("base_url", "")
    api_key = profile.get("api_key", "")
    selected_model = str(model if model is not None else profile.get("model", "")).strip()
    provider_id, _ = _custom_provider_identity(base_url)
    status = "invalid"
    message = ""
    full_catalog, allowed_catalog = [], []
    resolved_tier = profile.get("resolved_tier", "free")
    detection = profile.get("tier_detection", "unchecked")
    try:
        if not api_key:
            raise RuntimeError("API key pada profil ini kosong.")
        full_catalog = discover_profile_model_catalog(provider_id, base_url, api_key)
        resolved_tier, detection = _resolve_profile_account_tier(
            provider_id, profile.get("account_tier", "auto"), api_key
        )
        allowed_catalog = _models_allowed_for_tier(provider_id, full_catalog, resolved_tier)
        full_ids = {item["id"] for item in full_catalog}
        allowed_ids = {item["id"] for item in allowed_catalog}
        if resolved_tier == "unresolved":
            status = "tier_unresolved"
            message = (
                f"{provider_id.title()} cannot expose billing tier through an inference API key. "
                "Choose Free only if the project/organization is definitely on its Free plan, "
                "or choose Paid only if billing is active."
            )
        elif not selected_model:
            status, message = "model_missing", "Pilih Model ID untuk profil ini terlebih dahulu."
        elif selected_model not in full_ids:
            status, message = "model_missing", "Model ID tidak ditemukan pada katalog terbaru dari API key dan Base URL ini."
        elif selected_model not in allowed_ids:
            status = "tier_mismatch"
            message = (
                f"Model '{selected_model}' tidak cocok dengan Account tier {resolved_tier.upper()}. "
                "Pilih model dari daftar tier ini atau ubah tier hanya jika billing akun memang aktif."
            )
        else:
            # Google verification fetches model metadata only. It does not send
            # generateContent, consume model tokens, or establish project billing.
            if provider_id == "google":
                _probe_gemini_model_access(api_key, selected_model)
            if provider_id == "requesty":
                verify_requesty_api_key(api_key, full_catalog, model=selected_model)
            status = "valid"
            if provider_id == "requesty":
                message = (
                    "API key Requesty valid melalui GET /v1/models; model ini termasuk katalog yang disetujui "
                    "untuk organisasi dan access list key tersebut. Biaya ditentukan per model."
                )
            elif provider_id == "google" and resolved_tier == "free_unconfirmed":
                message = (
                    "API key dan metadata model Gemini berhasil diverifikasi tanpa mengirim generateContent. "
                    "Auto hanya mengizinkan model dengan harga Free Tier resmi; status billing project tidak dapat dibaca dari API key. "
                    "Pastikan project benar-benar Free di Google AI Studio agar penggunaan tidak dikenai tarif Paid."
                )
            elif provider_id == "google":
                message = (
                    f"API key dan metadata model Gemini terverifikasi. Account tier {resolved_tier.upper()} "
                    "dipilih pengguna; status billing project tidak dibaca dari API key."
                )
            elif provider_id == "groq" and resolved_tier == "free_unconfirmed":
                message = (
                    "API key Groq dan katalog model aktif berhasil diverifikasi melalui GET /models. "
                    "Auto hanya mengaktifkan model dalam daftar resmi Free Plan Limits. "
                    "API key tidak mengungkap billing organisasi; pastikan plan organisasi benar-benar Free di Groq Console."
                )
            elif provider_id == "groq":
                message = (
                    f"API key, endpoint, dan model Groq terverifikasi melalui GET /models. "
                    f"Account tier {resolved_tier.upper()} dipilih pengguna; penggunaan model pada Developer tier dapat ditagih."
                )
            else:
                message = f"API key, endpoint, dan model terverifikasi untuk Account tier {resolved_tier.upper()}."
    except RequestyVerificationUncertain as exc:
        status, message = "unverified", str(exc)[:400]
    except AccountTierMismatch as exc:
        # A 403 means this key/project has no verified entitlement.
        status, message = "access_denied", str(exc)[:400]
        allowed_catalog = []
    except ModelUnavailable as exc:
        status, message = "model_missing", str(exc)[:400]
        allowed_catalog = []
    except ModelAccessUncertain as exc:
        status, message = "unverified", str(exc)[:400]
    except (ValueError, RuntimeError) as exc:
        message = str(exc)[:400]
    except Exception as exc:
        message = "Pemeriksaan API gagal (" + exc.__class__.__name__ + ")."

    profile["provider_id"] = provider_id
    profile["resolved_tier"] = resolved_tier
    profile["tier_detection"] = str(detection or "")[:400]
    profile["verification_status"] = status
    profile["verification_message"] = message
    profile["verified_at"] = _utc_now_iso()
    if full_catalog:
        annotated = _annotate_catalog_for_account(provider_id, allowed_catalog, resolved_tier)
        profile["full_model_catalog"] = full_catalog[:1000]
        profile["allowed_model_catalog"] = annotated[:1000]
        profile["models"] = [item["id"] for item in annotated][:1000]
    if status == "valid":
        profile["model"] = selected_model
    _write_custom_profiles(data)
    result = _safe_profile_summary(profile)
    result.update({
        "valid": status == "valid",
        "models": profile.get("models", []),
        "model_catalog": profile.get("allowed_model_catalog", []),
        "account_tier": profile.get("account_tier", "auto"),
        "resolved_tier": resolved_tier,
        "tier_detection": detection,
        "message": message,
    })
    if raise_on_error and status != "valid":
        raise RuntimeError(message or "Profil Custom AI tidak cocok dengan katalog/tier.")
    return result



def uji_akses_model_custom_profile(profile_id, model):
    """Run an explicit, bounded inference probe against a saved provider profile.

    This is intentionally separate from read-only detection because inference probes
    may incur provider charges. The caller must explicitly request this action.
    """
    profile_id = str(profile_id or "").strip()
    model = str(model or "").strip()
    if not profile_id or not model or len(model) > 200 or any(ch.isspace() for ch in model):
        raise ValueError("Profil dan Model ID wajib dipilih untuk uji akses.")
    checked = verifikasi_custom_profile(profile_id, model=model, raise_on_error=True)
    data = _read_custom_profiles()
    profile = next((
        item for item in data.get("profiles", [])
        if isinstance(item, dict) and item.get("id") == profile_id
    ), None)
    if profile is None:
        raise ValueError("Profil Custom AI tidak ditemukan.")
    api_key = str(profile.get("api_key") or "").strip()
    base_url = _valid_custom_base_url(str(profile.get("base_url") or ""))
    provider_id, provider_label = _custom_provider_identity(base_url)
    if not api_key:
        raise RuntimeError("API key profil ini kosong.")
    if model not in (profile.get("models") or []):
        raise RuntimeError("Model tidak termasuk katalog yang diizinkan untuk API key dan tier ini.")

    if provider_id == "cloudflare_workers_ai":
        # A one-token text probe alone gave false confidence: normal SIFO turns
        # include the full search/workspace/LSP/skills tool schemas. Exercise that
        # exact request shape so "verified" means usable in the real chat pipeline.
        try:
            from .services import TOOLS as SIFO_CHAT_TOOLS
        except Exception as exc:
            raise RuntimeError(
                "Tidak dapat memuat skema tools chat SIFO untuk pengujian Cloudflare ("
                + exc.__class__.__name__ + ")."
            ) from exc
        try:
            chat_result = _cloudflare_native_run(
                base_url,
                api_key,
                model,
                [{"role": "user", "content": "Reply with exactly OK. Do not call any tools."}],
                SIFO_CHAT_TOOLS,
                # Use the same native Workers AI Run API and tool schema as a
                # real SIFO chat request. A short but usable output budget keeps
                # this explicit, potentially billable probe bounded.
                max_tokens=64,
                _include_cloudflare_tool_mode=True,
            )
        except requests.RequestException as exc:
            raise RuntimeError(
                f"Tidak dapat menjalankan probe chat Cloudflare untuk model {model} "
                f"({exc.__class__.__name__}). Periksa koneksi HTTPS, proxy, dan timeout."
            ) from exc
        tool_mode = chat_result.get("_cloudflare_tool_mode", "native")
        tool_support = {
            "native": "full_tools",
            "sanitized_tools": "sanitized_tools",
            "plain_chat_fallback": "plain_chat_fallback",
        }.get(tool_mode, "unknown")
        return {
            "ok": True,
            "profile_id": profile_id,
            "provider_id": provider_id,
            "provider_label": provider_label,
            "model": model,
            "http_status": 200,
            "max_output_tokens": 64,
            "may_be_billable": True,
            "tool_support": tool_support,
            "message": (
                "Model berhasil membalas probe chat SIFO dengan skema tools lengkap."
                if tool_support == "full_tools" else
                "Model berhasil membalas setelah skema tools SIFO dirapikan."
                if tool_support == "sanitized_tools" else
                "Model dapat chat teks, tetapi menolak skema tools SIFO; percakapan akan memakai fallback teks tanpa tools."
            ),
            "verification": checked.get("verification_status", "valid"),
        }

    if provider_id == "anthropic":
        url = base_url.rstrip("/") + "/messages"
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        payload = {
            "model": model,
            "max_tokens": 1,
            "messages": [{"role": "user", "content": "Reply with OK."}],
        }
    else:
        url = base_url.rstrip("/") + "/chat/completions"
        headers = {"Authorization": "Bearer " + api_key, "Content-Type": "application/json"}
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": "Reply with OK."}],
            ("max_completion_tokens" if provider_id == "cloudflare_workers_ai" else "max_tokens"): 1,
            "stream": False,
        }
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=(5, 25))
        if response.status_code >= 400:
            if provider_id == "cloudflare_workers_ai":
                _cloudflare_chat_http_error(response, model, api_key)
            detail = ""
            try:
                body = response.json()
                error = body.get("error", body) if isinstance(body, dict) else {}
                detail = str(error.get("message") or error.get("detail") or "") if isinstance(error, dict) else ""
            except (ValueError, TypeError):
                detail = ""
            suffix = (": " + detail[:240]) if detail else ""
            raise RuntimeError(
                f"{provider_label} menolak uji model {model} (HTTP {response.status_code}){suffix}"
            )
        body = response.json()
        if provider_id == "anthropic":
            usable = isinstance(body, dict) and isinstance(body.get("content"), list) and bool(body["content"])
        else:
            usable = isinstance(body, dict) and isinstance(body.get("choices"), list) and bool(body["choices"])
        if not usable:
            raise RuntimeError("Provider merespons, tetapi tidak mengembalikan hasil inferensi yang valid.")
    except requests.RequestException as exc:
        raise RuntimeError(
            f"Tidak dapat menguji model {model} ({exc.__class__.__name__})."
        ) from exc
    except (ValueError, TypeError) as exc:
        raise RuntimeError("Respons uji model tidak valid.") from exc

    return {
        "ok": True,
        "profile_id": profile_id,
        "provider_id": provider_id,
        "provider_label": provider_label,
        "model": model,
        "http_status": response.status_code,
        "max_output_tokens": 1,
        "may_be_billable": True,
        "message": "API key berhasil menjalankan model ini. Probe memakai maksimal 1 output token; provider masih dapat mengenakan biaya minimum atau biaya prompt.",
        "verification": checked.get("verification_status", "valid"),
    }


def verifikasi_semua_custom_profiles():
    """Check all saved profiles without returning stored API keys."""
    data = _read_custom_profiles()
    profile_ids = [
        item.get("id") for item in data.get("profiles", [])
        if isinstance(item, dict) and item.get("id")
    ]
    results = []
    for profile_id in profile_ids:
        try:
            results.append(verifikasi_custom_profile(profile_id))
        except (ValueError, RuntimeError) as exc:
            results.append({"id": profile_id, "valid": False, "message": str(exc)[:300]})
    return {
        "checked": len(results),
        "valid": sum(1 for item in results if item.get("valid")),
        "profiles": results,
    }

def _read_custom_profiles():
    with _CUSTOM_PROFILES_LOCK:
        try:
            with open(CUSTOM_PROFILES_PATH, "r", encoding="utf-8") as stream:
                data = json.load(stream)
        except FileNotFoundError:
            data = {"active_id": "", "profiles": []}
        except (OSError, ValueError, TypeError):
            raise RuntimeError("File manager Custom AI rusak atau tidak dapat dibaca.")
        if not isinstance(data, dict) or not isinstance(data.get("profiles", []), list):
            raise RuntimeError("Format manager Custom AI tidak valid.")
        return data


def _write_custom_profiles(data):
    with _CUSTOM_PROFILES_LOCK:
        os.makedirs(os.path.dirname(CUSTOM_PROFILES_PATH), exist_ok=True)
        fd, temp_path = tempfile.mkstemp(prefix=".custom-ai-profiles-", dir=os.path.dirname(CUSTOM_PROFILES_PATH), text=True)
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(data, stream, ensure_ascii=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_path, CUSTOM_PROFILES_PATH)
            os.chmod(CUSTOM_PROFILES_PATH, 0o600)
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)


def _legacy_profile_fingerprint(api_key, base_url):
    """Non-secret identity for a legacy key deliberately removed from the manager."""
    if not isinstance(api_key, str) or not api_key.strip():
        return ""
    try:
        normalized_base_url = _valid_custom_base_url(base_url)
    except ValueError:
        return ""
    payload = normalized_base_url + "\0" + api_key.strip()
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _import_legacy_custom_profile(data):
    """Import the already configured Custom OpenAI-compatible credential into the manager."""
    api_key = os.environ.get("SIFO_CUSTOM_API_KEY", "").strip()
    base_url = _custom_base_url()
    model = _custom_model()
    label = os.environ.get("SIFO_CUSTOM_API_LABEL", "Custom OpenAI-Compatible").strip() or "Custom OpenAI-Compatible"
    if not (api_key and base_url and model):
        return data, False
    try:
        base_url = _valid_custom_base_url(base_url)
    except ValueError:
        return data, False

    # A deleted legacy credential must not be resurrected by the automatic
    # migration that runs every time the saved-profile list is loaded.
    fingerprint = _legacy_profile_fingerprint(api_key, base_url)
    suppressed = data.get("legacy_deleted_fingerprints", [])
    if fingerprint and isinstance(suppressed, list) and fingerprint in suppressed:
        return data, False

    models = _custom_models()
    profiles = data.setdefault("profiles", [])
    # Match the exact credential pair. Two users may store different keys for the same host/model.
    existing = next((item for item in profiles if isinstance(item, dict)
                     and item.get("base_url", "").rstrip("/") == base_url
                     and item.get("api_key") == api_key), None)
    changed = False
    if existing:
        if existing.get("model") != model:
            existing["model"] = model
            changed = True
        if models and (not existing.get("models") or model not in existing.get("models", [])):
            existing["models"] = sorted(set(existing.get("models", []) + models))
            changed = True
        if not existing.get("label"):
            existing["label"] = label
            changed = True
        if not existing.get("provider_id"):
            existing["provider_id"] = _custom_provider_identity(base_url)[0]
            changed = True
        if not existing.get("verification_status"):
            existing["verification_status"] = "unchecked"
            existing["verification_message"] = "Profil lama belum diverifikasi."
            changed = True
        profile_id = existing.get("id", "")
    else:
        if len(profiles) >= 100:
            return data, False
        profile = {
            "id": uuid.uuid4().hex[:16], "label": label, "base_url": base_url,
            "api_key": api_key, "model": model, "models": models or [model],
            "source": "legacy_custom_provider",
            "provider_id": _custom_provider_identity(base_url)[0],
            "verification_status": "unchecked",
            "verification_message": "Profil lama diimpor; periksa API key sebelum digunakan.",
        }
        profiles.append(profile)
        profile_id = profile["id"]
        changed = True
    active_provider, _ = konfig_aktif()
    active_id = data.get("active_id", "")
    active_profile_exists = any(
        isinstance(item, dict) and item.get("id") == active_id
        for item in profiles
    )
    # An existing explicit profile selection always wins over stale legacy .env values.
    # Import may become the active profile only when no valid selection exists yet.
    if active_provider == "custom_openai" and not active_profile_exists and active_id != profile_id:
        data["active_id"] = profile_id
        changed = True
    return data, changed


def daftar_custom_profiles():
    data = _read_custom_profiles()
    data, migrated = _import_legacy_custom_profile(data)
    if migrated:
        _write_custom_profiles(data)
    active_provider, _ = konfig_aktif()
    active_id = data.get("active_id", "") if active_provider == "custom_openai" else ""
    output = []
    for item in data.get("profiles", []):
        if not isinstance(item, dict) or not item.get("id"):
            continue
        summary = _safe_profile_summary(item)
        summary["active"] = item["id"] == active_id
        summary["source"] = item.get("source", "manual")
        output.append(summary)
    return output


def set_custom_profile_tier(profile_id, account_tier):
    """Change a saved profile's billing tier selection and re-check its selected model."""
    tier = str(account_tier or "").strip().lower()
    if tier not in {"auto", "free", "paid"}:
        raise ValueError("Account tier harus Auto, Free, atau Paid.")
    data = _read_custom_profiles()
    profile = next((
        item for item in data.get("profiles", [])
        if isinstance(item, dict) and item.get("id") == str(profile_id)
    ), None)
    if profile is None:
        raise ValueError("Profil Custom AI tidak ditemukan.")
    profile["account_tier"] = tier
    profile["verification_status"] = "unchecked"
    profile["verification_message"] = "Account tier berubah; pemeriksaan ulang diperlukan."
    _write_custom_profiles(data)
    return verifikasi_custom_profile(profile_id)


def tambah_custom_profile(
    label, base_url, api_key, model, models=None, provider_id=None,
    account_tier="auto", _replace_profile_id=None,
):
    """Verify the exact endpoint/key pair and model eligibility before saving."""
    label = label.strip() if isinstance(label, str) else ""
    model = model.strip() if isinstance(model, str) else ""
    api_key = api_key.strip() if isinstance(api_key, str) else ""
    if not label or len(label) > 60 or any(ord(ch) < 32 or ord(ch) == 127 for ch in label):
        raise ValueError("Nama profil wajib diisi (maksimal 60 karakter).")
    if not api_key or len(api_key) > 4096 or any(ord(ch) < 32 or ord(ch) == 127 for ch in api_key):
        raise ValueError("API key wajib diisi dan harus valid.")
    if not model or len(model) > 200 or any(ch.isspace() for ch in model):
        raise ValueError("Model ID wajib diisi tanpa spasi (maksimal 200 karakter).")
    base_url = _valid_custom_base_url(base_url)
    detected_id, _ = _custom_provider_identity(base_url)
    if provider_id and str(provider_id).strip().lower() != detected_id:
        raise ValueError("Provider tidak cocok dengan hostname dan path Base URL.")
    provider_id = detected_id
    full_catalog = discover_profile_model_catalog(provider_id, base_url, api_key)
    resolved_tier, detection = _resolve_profile_account_tier(provider_id, account_tier, api_key)
    allowed_catalog = _models_allowed_for_tier(provider_id, full_catalog, resolved_tier)
    full_ids = {item["id"] for item in full_catalog}
    if model not in full_ids:
        raise ValueError("Model ID tidak ditemukan pada katalog endpoint dan API key ini.")
    if resolved_tier == "unresolved":
        return _persist_verified_custom_profile(
            label, base_url, api_key, model, [],
            provider_id=provider_id, account_tier=account_tier,
            resolved_tier=resolved_tier, tier_detection=detection,
            full_model_catalog=full_catalog, allowed_model_catalog=[],
            verification_status="tier_unresolved",
            verification_message=(
                f"{provider_id.title()} billing tier cannot be detected from this API key. "
                "Select Free or Paid explicitly before models are enabled."
            ),
            _replace_profile_id=_replace_profile_id,
        )
    allowed_ids = {item["id"] for item in allowed_catalog}
    if model not in allowed_ids:
        raise ValueError(
            f"Model '{model}' tidak cocok dengan Account tier {resolved_tier.upper()}. "
            "Pilih model yang sesuai atau ubah tier hanya jika billing provider memang aktif."
        )
    if provider_id == "google":
        _probe_gemini_model_access(api_key, model)
    if provider_id == "requesty":
        verify_requesty_api_key(api_key, full_catalog, model=model)
    annotated = _annotate_catalog_for_account(provider_id, allowed_catalog, resolved_tier)
    return _persist_verified_custom_profile(
        label, base_url, api_key, model, [item["id"] for item in annotated],
        provider_id=provider_id, account_tier=account_tier,
        resolved_tier=resolved_tier, tier_detection=detection,
        full_model_catalog=full_catalog, allowed_model_catalog=annotated,
        _replace_profile_id=_replace_profile_id,
    )



def edit_custom_profile(profile_id, label=None, base_url=None, api_key=None, model=None, account_tier=None):
    """Replace a saved profile's configuration while preserving its stable profile ID."""
    data = _read_custom_profiles()
    old = next((
        item for item in data.get("profiles", [])
        if isinstance(item, dict) and item.get("id") == str(profile_id)
    ), None)
    if old is None:
        raise ValueError("Profil Custom AI tidak ditemukan.")
    new_label = str(label if label is not None else old.get("label", "")).strip()
    new_url = str(base_url if base_url is not None else old.get("base_url", "")).strip()
    new_key = str(api_key or "").strip() or old.get("api_key", "")
    new_model = str(model if model is not None else old.get("model", "")).strip()
    new_tier = str(account_tier if account_tier is not None else old.get("account_tier", "auto")).strip().lower()
    if not new_key:
        raise ValueError("API key profil tidak tersedia; masukkan API key pengganti.")
    new_url = _valid_custom_base_url(new_url)
    # A credential pair already owned by another profile must not be reassigned
    # during an edit: that would merge two manager entries and overwrite the
    # other profile's label/model. Editing this profile's own pair is allowed.
    duplicate = next((
        item for item in data.get("profiles", [])
        if isinstance(item, dict)
        and item.get("id") != str(profile_id)
        and item.get("base_url", "").rstrip("/") == new_url.rstrip("/")
        and item.get("api_key") == new_key
    ), None)
    if duplicate is not None:
        raise ValueError(
            "API key dan Base URL tersebut sudah dipakai profil lain "
            f"'{str(duplicate.get('label') or 'profil lain')}'. "
            "Edit profil itu atau gunakan kredensial yang berbeda."
        )
    # Validate and verify the replacement before touching the existing profile.
    replacement = tambah_custom_profile(
        new_label, new_url, new_key, new_model,
        account_tier=new_tier, _replace_profile_id=str(profile_id),
    )
    fresh = _read_custom_profiles()
    created_id = replacement.get("id")
    if created_id != str(profile_id):
        raise RuntimeError("Edit profil tidak mempertahankan ID profil yang dipilih.")
    created = next((
        item for item in fresh.get("profiles", [])
        if isinstance(item, dict) and item.get("id") == str(profile_id)
    ), None)
    if created is None:
        raise RuntimeError("Profil hasil edit tidak ditemukan setelah verifikasi.")
    was_active = data.get("active_id") == str(profile_id)
    if was_active:
        # Keep the live custom provider configuration synchronized with the
        # edited credentials/model instead of leaving stale environment values.
        aktifkan_custom_profile(str(profile_id), model=new_model)
    return _safe_profile_summary(created)

def _profile_verification_is_recent(profile, model, max_age_seconds=300):
    """Whether this exact model/key/tier combination was successfully checked recently."""
    if not isinstance(profile, dict) or profile.get("verification_status") != "valid":
        return False
    if not isinstance(profile.get("allowed_model_catalog"), list) or not profile.get("allowed_model_catalog"):
        return False
    if profile.get("model") != model or model not in (profile.get("models") or []):
        return False
    try:
        verified_at = datetime.fromisoformat(str(profile.get("verified_at", "")).replace("Z", "+00:00"))
        if verified_at.tzinfo is None:
            verified_at = verified_at.replace(tzinfo=timezone.utc)
        age = (datetime.now(timezone.utc) - verified_at).total_seconds()
        return 0 <= age <= max_age_seconds
    except (TypeError, ValueError, OverflowError):
        return False


def aktifkan_custom_profile(profile_id, model=None):
    """Activate only a model with recent provider/key/tier verification."""
    data = _read_custom_profiles()
    profile = next((item for item in data.get("profiles", []) if item.get("id") == profile_id), None)
    if profile is None:
        raise ValueError("Profil Custom AI tidak ditemukan.")
    selected_model = str(model if model is not None else profile.get("model", "")).strip()
    if _profile_verification_is_recent(profile, selected_model):
        checked = _safe_profile_summary(profile)
    else:
        checked = verifikasi_custom_profile(profile_id, model=selected_model, raise_on_error=True)
        data = _read_custom_profiles()
        profile = next((item for item in data.get("profiles", []) if item.get("id") == profile_id), None)
        if profile is None:
            raise ValueError("Profil Custom AI tidak ditemukan setelah verifikasi.")
    if selected_model not in (profile.get("models") or []):
        raise RuntimeError("Model tidak terdaftar pada katalog endpoint profil yang telah diverifikasi.")
    simpan_custom_provider(
        profile["label"], profile["base_url"], selected_model,
        profile.get("api_key", ""), models=profile.get("models", [])
    )
    data["active_id"] = profile_id
    _write_custom_profiles(data)
    return {
        "id": profile_id, "label": profile["label"], "model": selected_model,
        "provider_id": checked.get("provider_id"),
        "provider_label": checked.get("provider_label"),
    }

def _clear_custom_provider_env():
    env_path = os.path.join(settings.BASE_DIR, ".env")
    keys = {"SIFO_CUSTOM_API_LABEL", "SIFO_CUSTOM_API_BASE_URL", "SIFO_CUSTOM_API_MODEL",
            "SIFO_CUSTOM_API_MODELS", "SIFO_CUSTOM_API_KEY"}
    try:
        try:
            with open(env_path, "r", encoding="utf-8") as stream:
                lines = [line for line in stream if line.split("=", 1)[0].strip() not in keys or "=" not in line or line.lstrip().startswith("#")]
            fd, temp_path = tempfile.mkstemp(prefix=".sifo-env-", dir=settings.BASE_DIR, text=True)
            try:
                os.fchmod(fd, 0o600)
                with os.fdopen(fd, "w", encoding="utf-8") as stream:
                    stream.writelines(lines)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temp_path, env_path)
                os.chmod(env_path, 0o600)
            finally:
                if os.path.exists(temp_path):
                    os.remove(temp_path)
        except FileNotFoundError:
            pass
    finally:
        # Stop using the credential in this worker even when the on-disk .env
        # cannot be rewritten. The persisted deletion marker prevents import
        # from bringing the same legacy key back into the manager.
        for key in keys:
            os.environ.pop(key, None)
        PROVIDERS["custom_openai"]["base_url"] = ""
        PROVIDERS["custom_openai"]["models"] = []


def hapus_custom_profile(profile_id):
    """Delete a saved credential first; cleanup of active runtime config must not block deletion."""
    if not isinstance(profile_id, str) or not profile_id.strip():
        raise ValueError("ID profil API key wajib diisi.")
    profile_id = profile_id.strip()

    with _CUSTOM_PROFILES_LOCK:
        data = _read_custom_profiles()
        profiles = data.get("profiles", [])
        if not isinstance(profiles, list):
            raise RuntimeError("Daftar profil API key tidak valid.")
        target = next((
            item for item in profiles
            if isinstance(item, dict) and str(item.get("id", "")) == profile_id
        ), None)
        if target is None:
            raise ValueError("Profil Custom AI tidak ditemukan atau sudah dihapus.")

        was_active = data.get("active_id") == profile_id
        target_fingerprint = _legacy_profile_fingerprint(
            target.get("api_key", ""), target.get("base_url", "")
        )
        legacy_env_fingerprint = _legacy_profile_fingerprint(
            os.environ.get("SIFO_CUSTOM_API_KEY", ""),
            _custom_base_url(),
        )
        legacy_env_matches = bool(
            target_fingerprint and target_fingerprint == legacy_env_fingerprint
        )

        data["profiles"] = [
            item for item in profiles
            if not (isinstance(item, dict) and str(item.get("id", "")) == profile_id)
        ]
        if was_active:
            data["active_id"] = ""

        # Keep a digest (never the secret itself) so the legacy migration cannot
        # recreate this profile on the immediate response or the next page load.
        if target_fingerprint:
            deleted_fingerprints = data.get("legacy_deleted_fingerprints", [])
            if not isinstance(deleted_fingerprints, list):
                deleted_fingerprints = []
            deleted_fingerprints = [
                value for value in deleted_fingerprints
                if isinstance(value, str) and len(value) == 64
            ]
            data["legacy_deleted_fingerprints"] = list(dict.fromkeys(
                deleted_fingerprints + [target_fingerprint]
            ))[-256:]

        # Persist the removal before touching the active provider environment.
        # A failure to reset the active model must never resurrect/retain the key.
        try:
            _write_custom_profiles(data)
        except OSError as exc:
            raise RuntimeError(
                "Gagal menyimpan penghapusan API key. Periksa izin tulis folder data SIFO."
            ) from exc

        cleanup_warning = ""
        # A profile imported from the legacy .env can be inactive in the JSON
        # manager while still being the credential used by custom_openai. Clear
        # that exact legacy pair as well as an explicitly active profile.
        if was_active or legacy_env_matches:
            try:
                _clear_custom_provider_env()
            except Exception:
                logger.exception("API profile deleted but legacy environment cleanup failed")
                cleanup_warning = (
                    "Profil sudah dihapus, tetapi pembersihan konfigurasi Custom AI lama gagal. "
                    "Periksa izin tulis file .env."
                )
            try:
                active_provider, _active_model = konfig_aktif()
                if was_active or active_provider == "custom_openai":
                    if standalone_sifo_enabled():
                        simpan_konfig("openai", "gpt-4o-mini")
                    else:
                        simpan_konfig("litellm", "lfm3-nothink")
            except Exception:
                logger.exception("API profile deleted but active model reset failed")
                reset_warning = (
                    "Profil sudah dihapus, tetapi model aktif belum berhasil dialihkan ke LiteLLM."
                )
                cleanup_warning = (cleanup_warning + " " + reset_warning).strip()

        return {
            "deleted": True,
            "was_active": was_active,
            "cleanup_warning": cleanup_warning,
        }


def _custom_models():
    raw = os.environ.get("SIFO_CUSTOM_API_MODELS", "")
    try:
        values = json.loads(raw) if raw else []
    except (TypeError, ValueError):
        values = []
    if not isinstance(values, list):
        values = []
    models = sorted({item.strip() for item in values if isinstance(item, str) and item.strip() and len(item.strip()) <= 200})
    current = _custom_model()
    if current and current not in models:
        models.insert(0, current)
    return models[:1000]


def status_custom_provider():
    return {"label": os.environ.get("SIFO_CUSTOM_API_LABEL", "Custom OpenAI-Compatible"),
            "base_url": _custom_base_url(), "model": _custom_model(), "models": _custom_models(),
            "key_ada": bool(os.environ.get("SIFO_CUSTOM_API_KEY"))}

def simpan_konfig(provider, model):
    """Persist a model only after it is confirmed to belong to its selected endpoint."""
    if not isinstance(provider, str) or provider not in PROVIDERS:
        raise ValueError("Provider tidak dikenal.")
    if standalone_sifo_enabled() and provider in {"ollama", "litellm"}:
        raise ValueError("Profil SIFO mandiri tidak mengaktifkan Ollama atau LiteLLM. Pilih provider API langsung.")
    if not isinstance(model, str) or not model.strip():
        raise ValueError("Nama model wajib diisi.")
    model = model.strip()
    info = PROVIDERS[provider]
    if provider == "custom_openai":
        profile_data = _read_custom_profiles()
        active_profile_id = profile_data.get("active_id", "")
        active_profile = next((
            item for item in profile_data.get("profiles", [])
            if isinstance(item, dict) and item.get("id") == active_profile_id
        ), None)
        if active_profile:
            if _profile_verification_is_recent(active_profile, model):
                checked = _safe_profile_summary(active_profile)
                checked["models"] = active_profile.get("models", [])
            else:
                checked = verifikasi_custom_profile(active_profile_id, model=model, raise_on_error=True)
            refreshed = _read_custom_profiles()
            active_profile = next((
                item for item in refreshed.get("profiles", [])
                if isinstance(item, dict) and item.get("id") == active_profile_id
            ), None)
            if not active_profile:
                raise RuntimeError("Profil API aktif tidak ditemukan setelah pemeriksaan.")
            simpan_custom_provider(
                active_profile["label"], active_profile["base_url"], model,
                active_profile.get("api_key", ""), models=checked["models"]
            )
            for item in refreshed.get("profiles", []):
                if isinstance(item, dict) and item.get("id") == active_profile_id:
                    item["model"] = model
                    item["models"] = checked["models"]
                    break
            _write_custom_profiles(refreshed)
            tersedia = checked["models"]
        else:
            custom = status_custom_provider()
            key = os.environ.get("SIFO_CUSTOM_API_KEY", "").strip()
            if not custom["base_url"] or not key:
                raise RuntimeError("Konfigurasi Custom API belum lengkap. Periksa Base URL dan API key.")
            tersedia = discover_custom_provider_models(custom["base_url"], key)
            if model not in tersedia:
                raise ValueError(
                    f"Model '{model}' tidak tersedia pada pasangan Base URL dan API key Custom AI tersimpan."
                )
            simpan_custom_provider(custom["label"], custom["base_url"], model, key, models=tersedia)
    elif provider == "litellm":
        # LiteLLM aliases are the configured local proxy names; its /models API is optional.
        tersedia = list(info.get("models", []))
        if not tersedia:
            raise RuntimeError("Belum ada alias model LiteLLM yang dikonfigurasi.")
    elif info["type"] == "ollama":
        tersedia = ollama_models()
        if not tersedia:
            raise RuntimeError("Ollama tidak tersedia atau belum memiliki model lokal.")
    else:
        if not os.environ.get(info.get("env", "")):
            raise RuntimeError(f"API key untuk provider {info['label']} belum dikonfigurasi.")
        tersedia = discover_provider_models(provider)

    if model not in tersedia:
        raise ValueError(f"Model '{model}' tidak tersedia untuk provider '{provider}'.")
    config = {"provider": provider, "model": model}
    os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
    temp_path = CONFIG_PATH + ".tmp"
    try:
        with open(temp_path, "w", encoding="utf-8") as stream:
            json.dump(config, stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_path, CONFIG_PATH)
    finally:
        try:
            if os.path.exists(temp_path):
                os.remove(temp_path)
        except OSError:
            pass
    return config


def konfig_aktif():
    data = _baca_konfig()
    provider = data.get("provider", "litellm")
    blocked_local = standalone_sifo_enabled() and provider in {"ollama", "litellm"}
    if provider not in PROVIDERS or blocked_local:
        provider = "openai" if standalone_sifo_enabled() else "ollama"
        model = PROVIDERS[provider]["models"][0] if PROVIDERS[provider]["models"] else "gpt-4o-mini"
    else:
        model = data.get("model") or (
            "lfm3-nothink" if provider == "litellm"
            else (PROVIDERS[provider]["models"][0] if PROVIDERS[provider]["models"] else "qwen2.5:3b")
        )
    return provider, model


def ollama_models():
    try:
        r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        r.raise_for_status()
        return [m["name"] for m in r.json().get("models", [])]
    except Exception:
        return []


def discover_provider_models(provider):
    """Return live model IDs when the provider exposes a listing API.

    Listing is best-effort: vendors and self-hosted gateways may disable it,
    so the bundled catalog remains a compatibility fallback.
    """
    if provider not in PROVIDERS:
        raise ValueError("Provider tidak dikenal.")
    info = PROVIDERS[provider]
    fallback = list(info.get("models", []))
    try:
        if provider == "ollama":
            return ollama_models()
        if provider == "litellm":
            # LiteLLM's /models endpoint is optional; the YAML aliases are canonical.
            return list(info.get("models", []))
        if provider == "custom_openai":
            custom = status_custom_provider()
            return custom["models"] if custom["base_url"] else []
        if info["type"] == "openai":
            base_url = info.get("base_url", "").rstrip("/")
            if not base_url:
                return fallback
            key = _api_key(provider)
            headers = {"Authorization": f"Bearer {key}"} if key else {}
            response = requests.get(f"{base_url}/models", headers=headers, timeout=(4, 8))
            response.raise_for_status()
            entries = response.json().get("data", [])
            models = sorted({entry["id"] for entry in entries
                             if isinstance(entry, dict) and isinstance(entry.get("id"), str)
                             and entry["id"].strip()})
            return models or fallback
        if info["type"] == "anthropic":
            key = _api_key(provider)
            response = requests.get(
                "https://api.anthropic.com/v1/models",
                headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
                timeout=(4, 8),
            )
            response.raise_for_status()
            models = sorted({entry["id"] for entry in response.json().get("data", [])
                             if isinstance(entry, dict) and isinstance(entry.get("id"), str)})
            return models or fallback
        if info["type"] == "gemini":
            key = _api_key(provider)
            return [item["id"] for item in _gemini_model_catalog(key)] or fallback
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return fallback
    return fallback


def daftar_provider():
    """Return every saved API profile; expose verified models as selectable and all others as disabled catalogue entries."""
    providers = []
    if not standalone_sifo_enabled():
        providers.extend([
            {
                "id": "ollama", "label": PROVIDERS["ollama"]["label"],
                "type": "ollama", "key_ada": True, "models": ollama_models(),
                "group": "Local AI",
            },
            {
                "id": "litellm", "label": PROVIDERS["litellm"]["label"],
                "type": "openai-compatible", "key_ada": True,
                "models": list(PROVIDERS["litellm"].get("models", [])),
                "group": "Local AI",
            },
        ])
    profiles = daftar_custom_profiles()
    selectable_statuses = {"valid", "tier_mismatch", "model_missing"}
    for profile in profiles:
        profile_id = str(profile.get("id") or "")
        if not profile_id:
            continue

        status = str(profile.get("verification_status") or "unchecked")
        # Legacy profiles marked "valid" before tier-aware verification do not
        # contain an allowed catalogue. Keep them in Profile Manager, but hide
        # them from the model picker until the owner re-verifies the key.
        if status == "valid" and not profile.get("model_catalog"):
            continue
        resolved_tier = str(profile.get("resolved_tier") or "unresolved")
        key_available = bool(profile.get("key_ada"))
        allowed_catalog = profile.get("model_catalog") or []
        allowed_ids = list(dict.fromkeys(
            item.get("id") for item in allowed_catalog
            if isinstance(item, dict) and isinstance(item.get("id"), str) and item.get("id").strip()
        )) if isinstance(allowed_catalog, list) else []
        saved_models = profile.get("models") or []
        if not isinstance(saved_models, list):
            saved_models = []

        # Do not drop a key profile from the model menu because its tier or
        # verification is unresolved. Only its selectable list is restricted.
        can_select = (
            key_available
            and status in selectable_statuses
            and resolved_tier in {"free", "paid", "free_unconfirmed", "all"}
            and bool(allowed_ids)
        )
        selectable_models = (
            [model for model in saved_models if isinstance(model, str) and model in allowed_ids]
            if can_select else []
        )
        if can_select and not selectable_models:
            selectable_models = allowed_ids

        catalog_models = profile.get("catalog_models") or []
        if not isinstance(catalog_models, list):
            catalog_models = []
        catalog_models = list(dict.fromkeys(
            [model for model in catalog_models if isinstance(model, str) and model.strip()]
            + [model for model in saved_models if isinstance(model, str) and model.strip()]
            + ([profile.get("model")] if isinstance(profile.get("model"), str) and profile.get("model").strip() else [])
        ))
        provider_label = profile.get("provider_label") or "Custom Endpoint"
        profile_label = str(profile.get("label") or "API Profile")[:80]
        providers.append({
            "id": f"custom_profile_{profile_id}",
            "profile_id": profile_id,
            "label": profile_label,
            "provider_label": provider_label,
            "provider_id": profile.get("provider_id") or "custom",
            "group": f"{provider_label} · {profile_label}",
            "type": "openai-compatible",
            "key_ada": key_available,
            "verification_status": status,
            "verification_message": profile.get("verification_message", ""),
            "models": selectable_models,
            "catalog_models": catalog_models,
            "model_catalog": allowed_catalog if isinstance(allowed_catalog, list) else [],
            "full_model_catalog": profile.get("full_model_catalog", []),
            "can_select": bool(selectable_models),
            "account_tier": profile.get("account_tier", "auto"),
            "resolved_tier": resolved_tier,
            "tier_detection": profile.get("tier_detection", ""),
            "base_url": profile.get("base_url", ""),
        })
    return providers

def _active_custom_profile_for_model(model):
    """Resolve the active Custom AI model to its own verified URL and API key."""
    data = _read_custom_profiles()
    data, migrated = _import_legacy_custom_profile(data)
    if migrated:
        _write_custom_profiles(data)
    profile_id = data.get("active_id", "")
    profile = next((
        item for item in data.get("profiles", [])
        if isinstance(item, dict) and item.get("id") == profile_id
    ), None)
    if profile is None:
        return None
    if not profile.get("api_key") or not profile.get("base_url"):
        raise RuntimeError("Profil Custom AI aktif tidak memiliki Base URL atau API key.")
    _valid_custom_base_url(profile["base_url"])
    available = profile.get("models") if isinstance(profile.get("models"), list) else []
    if not _profile_verification_is_recent(profile, model, max_age_seconds=24 * 60 * 60):
        verifikasi_custom_profile(profile_id, model=model, raise_on_error=True)
        refreshed = _read_custom_profiles()
        profile = next((
            item for item in refreshed.get("profiles", [])
            if isinstance(item, dict) and item.get("id") == profile_id
        ), None)
        if profile is None:
            raise RuntimeError("Profil Custom AI tidak ditemukan setelah verifikasi.")
    available = profile.get("models") if isinstance(profile.get("models"), list) else []
    if model not in available:
        raise RuntimeError("Model tidak tersedia pada katalog API key profil yang aktif.")
    return profile


def _api_key(provider):
    # Re-read the project .env at request time as well as import time. This lets
    # credentials added by the provider manager / installer become visible to
    # Code Studio without requiring a Python process restart.
    load_env()
    env = PROVIDERS[provider].get("env", "")
    key = os.environ.get(env, "").strip()
    if not key:
        if provider in {"litellm", "custom_openai"}:
            return ""  # LiteLLM lokal boleh tanpa key (master key opsional)
        raise RuntimeError(
            f"API key {env} belum diatur. Salin .env.example menjadi .env lalu isi key-nya."
        )
    return key


# ==========================================
# KONVERSI FORMAT PESAN (KANONIS -> WIRE)
# ==========================================
def _to_openai_messages(messages):
    wire = []
    for m in messages:
        if m["role"] == "tool":
            wire.append({"role": "tool", "tool_call_id": m.get("tool_call_id"), "content": m["content"]})
        elif m["role"] == "assistant" and m.get("tool_calls"):
            wire.append({
                "role": "assistant",
                "content": m.get("content") or None,
                "tool_calls": [{
                    "id": tc["id"], "type": "function",
                    "function": {"name": tc["name"], "arguments": json.dumps(tc["arguments"] or {})},
                } for tc in m["tool_calls"]],
            })
        else:
            wire.append({"role": m["role"], "content": m["content"]})
    return wire


def _to_anthropic(messages):
    system = "\n".join(m["content"] for m in messages if m["role"] == "system")
    wire = []
    for m in messages:
        if m["role"] == "system":
            continue
        if m["role"] == "tool":
            wire.append({"role": "user", "content": [{
                "type": "tool_result", "tool_use_id": m.get("tool_call_id"), "content": m["content"],
            }]})
        elif m["role"] == "assistant" and m.get("tool_calls"):
            blocks = []
            if m.get("content"):
                blocks.append({"type": "text", "text": m["content"]})
            for tc in m["tool_calls"]:
                blocks.append({"type": "tool_use", "id": tc["id"], "name": tc["name"], "input": tc["arguments"] or {}})
            wire.append({"role": "assistant", "content": blocks})
        else:
            wire.append({"role": m["role"], "content": m["content"]})
    return system, wire


def _to_gemini(messages):
    system = "\n".join(m["content"] for m in messages if m["role"] == "system")
    contents = []
    for m in messages:
        if m["role"] == "system":
            continue
        parts = []
        if m["role"] == "tool":
            parts.append({"functionResponse": {
                "name": m.get("name") or "tool",
                "response": {"result": m["content"]},
            }})
            role = "user"
        elif m["role"] == "assistant" and m.get("tool_calls"):
            if m.get("content"):
                parts.append({"text": m["content"]})
            for tc in m["tool_calls"]:
                parts.append({"functionCall": {"name": tc["name"], "args": tc["arguments"] or {}}})
            role = "model"
        else:
            parts.append({"text": m["content"]})
            role = "user" if m["role"] == "user" else "model"
        contents.append({"role": role, "parts": parts})
    return system, contents


# ==========================================
# ANTARMUKA TUNGGAL: chat_llm & generate_llm
# ==========================================
def _validate_chat_response(response, provider, model):
    """Enforce one response contract for Ollama, LiteLLM and every remote adapter."""
    label = f"{provider}:{model}"
    if not isinstance(response, dict):
        raise OpenAICompatibleResponseError(
            f"Provider {label} mengembalikan format respons chat yang tidak valid."
        )
    content = response.get("content")
    if content is None:
        content = ""
    if not isinstance(content, str):
        raise OpenAICompatibleResponseError(
            f"Provider {label} mengembalikan konten jawaban dengan tipe yang tidak didukung."
        )
    tool_calls = response.get("tool_calls") or []
    if not isinstance(tool_calls, list):
        raise OpenAICompatibleResponseError(
            f"Provider {label} mengembalikan daftar tool call yang tidak valid."
        )
    if not content.strip() and not tool_calls:
        raise EmptyAssistantResponseError(
            f"Provider {label} menyelesaikan permintaan tanpa teks jawaban atau tool call."
        )
    normalized = dict(response)
    normalized["content"] = content
    normalized["tool_calls"] = tool_calls
    return normalized


def chat_llm(messages, tools=None, otak=None, max_tokens=None):
    provider, model = otak if otak else konfig_aktif()
    if provider.startswith("custom_profile_"):
        response = _chat_custom_profile(
            provider.removeprefix("custom_profile_"), model, messages, tools,
            max_tokens=max_tokens,
        )
    else:
        tipe = PROVIDERS[provider]["type"]
        if tipe == "ollama":
            response = _chat_ollama(model, messages, tools, max_tokens=max_tokens)
        elif tipe == "openai":
            response = _chat_openai(provider, model, messages, tools, max_tokens=max_tokens)
        elif tipe == "anthropic":
            response = _chat_anthropic(model, messages, tools, max_tokens=max_tokens)
        elif tipe == "gemini":
            response = _chat_gemini(model, messages, tools, max_tokens=max_tokens)
        else:
            raise RuntimeError(f"Tipe provider tidak dikenal: {tipe}")
    return _validate_chat_response(response, provider, model)


def generate_llm(prompt, json_mode=False):
    provider, model = konfig_aktif()
    tipe = PROVIDERS[provider]["type"]

    if tipe == "ollama":
        payload = {"model": model, "prompt": prompt, "stream": False}
        if force_ollama_vulkan():
            payload["options"] = {"num_gpu": 999}
        if json_mode:
            payload["format"] = "json"
        data = _ollama_post_json("/api/generate", payload)
        return data.get("response", "")

    if tipe == "openai":
        if provider == "custom_openai":
            profile = _active_custom_profile_for_model(model)
        else:
            profile = None
        # A detected Gemini profile is stored alongside generic Custom AI profiles,
        # but must use Google's native API transport rather than the generic adapter.
        if profile and _custom_provider_identity(profile.get("base_url", ""))[0] == "google":
            return _generate_gemini(
                model, prompt, api_key=profile.get("api_key", ""), json_mode=json_mode
            )
        if profile and _custom_provider_identity(profile.get("base_url", ""))[0] == "cloudflare_workers_ai":
            result = _cloudflare_native_run(
                profile["base_url"], profile["api_key"], model,
                [{"role": "user", "content": prompt}],
                tools=[],
                response_format={"type": "json_object"} if json_mode else None,
            )
            return result.get("content") or ""
        base_url = profile["base_url"] if profile else PROVIDERS[provider]["base_url"]
        key = profile["api_key"] if profile else _api_key(provider)
        payload = {"model": model, "messages": [{"role": "user", "content": prompt}]}
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        res = requests.post(
            f"{base_url.rstrip('/')}/chat/completions", json=payload,
            headers=({"Authorization": f"Bearer {key}"} if key else {}), timeout=180,
        )
        res.raise_for_status()
        return res.json()["choices"][0]["message"]["content"] or ""

    if tipe == "anthropic":
        key = _api_key(provider)
        res = requests.post(
            "https://api.anthropic.com/v1/messages",
            json={"model": model, "max_tokens": 2048, "messages": [{"role": "user", "content": prompt}]},
            headers={"x-api-key": key, "anthropic-version": "2023-06-01"}, timeout=180,
        )
        res.raise_for_status()
        return "".join(b["text"] for b in res.json().get("content", []) if b.get("type") == "text")

    if tipe == "gemini":
        key = _api_key(provider)
        payload = {"contents": [{"role": "user", "parts": [{"text": prompt}]}]}
        if json_mode:
            payload["generationConfig"] = {"response_mime_type": "application/json"}
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        res = requests.post(
            url, json=payload, headers={"x-goog-api-key": key}, timeout=180
        )
        res.raise_for_status()
        parts = res.json()["candidates"][0].get("content", {}).get("parts", [])
        return "".join(p.get("text", "") for p in parts)

    raise RuntimeError(f"Tipe provider tidak dikenal: {tipe}")


# ==========================================
# ADAPTER PER PROVIDER (CHAT + TOOL CALLING)
# ==========================================
def _ollama_post_json(path, payload, timeout=600):
    """POST one Ollama JSON request and make it interruptible by the Stop endpoint."""
    check_ollama_cancelled()
    try:
        response = requests.post(
            f"{OLLAMA_URL}{path}", json=payload, timeout=timeout, stream=True
        )
    except Exception:
        check_ollama_cancelled()
        raise
    request_key = _ACTIVE_OLLAMA_REQUEST.get()
    if request_key is not None:
        with _OLLAMA_REQUESTS_LOCK:
            state = _OLLAMA_REQUESTS.get(request_key)
            if state is None or state.get("cancelled"):
                response.close()
                raise OllamaRequestCancelled("Generasi dihentikan oleh pengguna.")
            state["response"] = response
    try:
        response.raise_for_status()
        try:
            data = response.json()
        except Exception:
            check_ollama_cancelled()
            raise
        check_ollama_cancelled()
        return data
    finally:
        if request_key is not None:
            with _OLLAMA_REQUESTS_LOCK:
                state = _OLLAMA_REQUESTS.get(request_key)
                if state and state.get("response") is response:
                    state["response"] = None
        response.close()


def _ollama_tool_template_error(exc):
    """Recognize retryable Ollama template/tool/option errors, not missing models."""
    response = getattr(exc, "response", None)
    if response is None or getattr(response, "status_code", None) != 400:
        return False
    detail = _ollama_http_error_detail(exc).lower()
    if any(marker in detail for marker in ("model not found", "model does not exist", "pull model")):
        return False
    return any(marker in detail for marker in (
        "template", "tool", "function", "num_gpu", "num_ctx",
        "unsupported option", "unknown option", "invalid option",
        "does not support", "not supported", "value looks like object", "can’t find closing",
    ))


def _ollama_http_error_detail(exc):
    """Extract Ollama's actual error body instead of showing only '400 Client Error'."""
    response = getattr(exc, "response", None)
    if response is None:
        return str(exc)[:900]
    try:
        body = response.json()
    except (ValueError, TypeError, AttributeError):
        body = None
    if isinstance(body, dict):
        detail = body.get("error") or body.get("message")
        if isinstance(detail, dict):
            detail = detail.get("message") or json.dumps(detail, ensure_ascii=False)
        if detail:
            return str(detail).strip()[:900]
    try:
        detail = response.text
    except Exception:
        detail = ""
    return (str(detail).strip() or str(exc))[:900]


def _ollama_retry_without_optional_options(payload):
    """Retry a valid chat request without hardware-specific options rejected by some builds."""
    retry = dict(payload)
    retry.pop("options", None)
    retry["messages"] = [
        {"role": message.get("role", "user"), "content": str(message.get("content") or "")}
        for message in payload.get("messages", [])
        if isinstance(message, dict) and message.get("role") in {"system", "user", "assistant"}
    ]
    retry.pop("tools", None)
    return retry


def _ollama_messages_without_tools(messages):
    """Preserve useful conversation context when a model cannot use tools."""
    result = []
    for message in messages:
        role = message.get("role")
        if role == "assistant" and message.get("tool_calls"):
            content = message.get("content") or "I used an available tool earlier."
            result.append({"role": "assistant", "content": content})
        elif role == "tool":
            content = message.get("content") or ""
            result.append({
                "role": "user",
                "content": "Previous tool result (for context only):\\n" + str(content),
            })
        else:
            result.append({
                key: value for key, value in message.items()
                if key in {"role", "content", "name"}
            })
    return result


def _chat_ollama(model, messages, tools, max_tokens=None):
    payload = {"model": model, "messages": _to_openai_messages(messages), "stream": False}
    if force_ollama_vulkan():
        # Request every transformer layer on Vulkan and cap context to a
        # realistic size so a huge KV cache does not push weights into RAM.
        payload["options"] = {"num_gpu": 999}
    options = payload.setdefault("options", {})
    if max_tokens is None:
        # Match Ollama's unbounded-generation default explicitly. Research
        # synthesis omits max_tokens; only the model/context and device resources
        # remain natural constraints.
        options["num_predict"] = -1
    else:
        options["num_predict"] = max(1, int(max_tokens))
    if tools:
        payload["tools"] = tools

    try:
        data = _ollama_post_json("/api/chat", payload)
    except requests.HTTPError as exc:
        if not _ollama_tool_template_error(exc):
            raise

        fallback = dict(payload)
        if not tools:
            # With no tool protocol to remove, retry a rejected forced-hardware
            # options payload once using Ollama's plain-chat defaults.
            fallback = _ollama_retry_without_optional_options(fallback)
        if tools:
            # Some GGUF templates reject Ollama's tool-calling protocol.
            fallback.pop("tools", None)
            fallback_messages = _ollama_messages_without_tools(payload["messages"])
            fallback_notice = (
                "The selected model's Ollama chat template rejected tool calling. "
                "Answer directly using only the supplied conversation context and existing "
                "knowledge. Do not claim to have searched the web, opened URLs, or queried "
                "local memory. Clearly disclose when those capabilities were unavailable."
            )
            system_message = next((m for m in fallback_messages if m.get("role") == "system"), None)
            if system_message is not None:
                system_message["content"] = (system_message.get("content") or "") + "\n\n" + fallback_notice
            else:
                fallback_messages.insert(0, {"role": "system", "content": fallback_notice})
            fallback["messages"] = fallback_messages

        try:
            # Plain-chat HTTP 400s caused by forced Vulkan options should be
            # retried immediately without those optional settings.
            data = _ollama_post_json("/api/chat", fallback)
        except requests.HTTPError as fallback_exc:
            if not _ollama_tool_template_error(fallback_exc):
                raise
            minimal = _ollama_retry_without_optional_options(fallback)
            try:
                data = _ollama_post_json("/api/chat", minimal)
            except requests.HTTPError as final_exc:
                if not _ollama_tool_template_error(final_exc):
                    raise
                detail = _ollama_http_error_detail(final_exc)
                raise RuntimeError(
                    f"Ollama menolak chat untuk model '{model}' (HTTP 400): {detail}. "
                    "Periksa apakah model sudah tersedia dan template chat GGUF kompatibel "
                    "dengan /api/chat; coba perbarui Ollama atau gunakan tag model instruct/chat."
                ) from final_exc

    msg = data.get("message", {})
    tool_calls = [{
        "id": f"call_{i}", "name": tc["function"]["name"],
        "arguments": tc["function"].get("arguments") or {},
    } for i, tc in enumerate(msg.get("tool_calls") or [])]
    return {"content": msg.get("content", ""), "tool_calls": tool_calls}


def _cloudflare_chat_http_error(response, model, api_key=""):
    """Translate Workers AI HTTP failures into actionable, secret-safe diagnostics."""
    status = getattr(response, "status_code", 0)
    try:
        payload = response.json()
    except (ValueError, TypeError, AttributeError):
        payload = {}
    detail = _cloudflare_response_detail(payload, api_key)
    suffix = f" Detail Cloudflare: {detail}" if detail else ""
    error_codes = []
    if isinstance(payload, dict) and isinstance(payload.get("errors"), list):
        error_codes = [
            str(item.get("code"))
            for item in payload["errors"][:6]
            if isinstance(item, dict) and item.get("code") is not None
        ]
    code_set = set(error_codes)
    if status == 400 and ("5007" in code_set or "5028" in code_set):
        raise ModelUnavailable(
            f"Cloudflare tidak dapat menggunakan model '{model}' (HTTP 400). "
            "Model ID tidak dikenal, sudah deprecated, atau task tidak cocok." + suffix
        )
    if status == 410 or "5028" in code_set:
        raise ModelUnavailable(
            f"Model Cloudflare '{model}' sudah deprecated dan tidak dapat dipakai. "
            "Muat ulang katalog lalu pilih model pengganti." + suffix
        )
    if status == 408 or "3007" in code_set:
        raise ModelAccessUncertain(
            f"Cloudflare timeout saat menjalankan model '{model}'. Coba ulang dengan prompt lebih pendek." + suffix
        )
    if status == 413 or "3006" in code_set:
        raise RuntimeError(
            f"Permintaan ke Cloudflare terlalu besar untuk model '{model}'. "
            "Kurangi riwayat chat atau jumlah tool yang dikirim." + suffix
        )
    if status == 401:
        raise ProviderAuthenticationError(
            "Cloudflare Workers AI menolak token (HTTP 401). Periksa token aktif, jenis cfut_/cfat_, "
            "Account ID, serta permission token." + suffix
        )
    if status == 403:
        code_text = detail.casefold()
        if "5035" in code_text or "paid" in code_text or "billing" in code_text:
            raise AccountTierMismatch(
                f"Model Cloudflare '{model}' ditolak untuk plan/billing akun ini (HTTP 403). "
                "Model ini mungkin memerlukan Workers Paid atau kredit AI Gateway." + suffix
            )
        raise AccountTierMismatch(
            f"Cloudflare menolak akses ke model '{model}' (HTTP 403). Periksa permission Workers AI Read atau Workers AI Write, "
            "scope Account ID, batasan model, serta plan akun." + suffix
        )
    if status == 404:
        raise ModelUnavailable(
            f"Cloudflare tidak menemukan endpoint atau Model ID '{model}' (HTTP 404). "
            "Muat ulang katalog model dan pastikan ID memakai awalan @cf/." + suffix
        )
    if status == 429:
        headers = getattr(response, "headers", {})
        retry = headers.get("Retry-After") if hasattr(headers, "get") else None
        retry_note = f" Retry-After: {retry}." if isinstance(retry, (str, int, float)) else ""
        if "3036" in code_set:
            raise ModelAccessUncertain(
                "Alokasi Workers AI Free 10.000 Neurons harian akun ini sudah habis "
                "(Cloudflare 3036). Tunggu reset kuota atau aktifkan Workers Paid." + suffix
            )
        if "3040" in code_set:
            raise ModelAccessUncertain(
                f"Kapasitas model Cloudflare '{model}' sedang penuh (3040). "
                "Coba lagi; ini bukan bukti kuota harian Free habis." + retry_note + suffix
            )
        raise ModelAccessUncertain(
            f"Cloudflare membatasi permintaan untuk model '{model}' (HTTP 429). "
            "Periksa rate limit dan sisa alokasi Neurons harian." + retry_note + suffix
        )
    if status >= 500:
        raise ModelAccessUncertain(
            f"Cloudflare Workers AI sedang mengalami gangguan (HTTP {status}) untuk model '{model}'. "
            "Coba lagi setelah layanan pulih." + suffix
        )
    raise RuntimeError(
        f"Cloudflare gagal menjalankan model '{model}' (HTTP {status})." + suffix
    )


def _cloudflare_tool_schemas_for_retry(tools):
    """Remove nonessential JSON-Schema annotations rejected by some Workers AI models."""
    omitted = {
        "$schema", "$id", "$defs", "definitions", "examples", "example",
        "default", "title", "deprecated", "readOnly", "writeOnly",
    }

    def clean(value):
        if isinstance(value, list):
            return [clean(item) for item in value]
        if isinstance(value, dict):
            return {
                key: clean(item)
                for key, item in value.items()
                if key not in omitted
            }
        return value

    normalized = clean(tools)
    for item in normalized:
        function = item.get("function") if isinstance(item, dict) else None
        if isinstance(function, dict):
            function.pop("strict", None)
    return normalized


def _cloudflare_tool_schema_rejected(response, api_key=""):
    """Only retry without tools for errors that actually implicate tool schemas."""
    status = getattr(response, "status_code", 0)
    if status == 413:
        return True
    if status not in {400, 422}:
        return False
    try:
        response_payload = response.json() if callable(getattr(response, "json", None)) else {}
    except (ValueError, TypeError, AttributeError):
        response_payload = {}
    detail = _cloudflare_response_detail(response_payload, api_key).casefold()
    markers = (
        "tool", "function", "json schema", "schema", "function_call",
        "tool_choice", "parameters",
    )
    return any(marker in detail for marker in markers)


def _cloudflare_plain_chat_messages(messages):
    """Keep earlier tool results as context when a model rejects tool calling."""
    fallback_messages = _ollama_messages_without_tools(messages)
    notice = (
        "Tool calling is unavailable for this request because the selected Workers AI "
        "model rejected the supplied tool schemas. Answer directly from the conversation "
        "and any tool results already present. Do not claim to perform new searches, "
        "open URLs, or execute actions."
    )
    system_message = next(
        (item for item in fallback_messages if item.get("role") == "system"), None
    )
    if system_message is not None:
        system_message["content"] = (system_message.get("content") or "") + "\n\n" + notice
    else:
        fallback_messages.insert(0, {"role": "system", "content": notice})
    return fallback_messages


def _cloudflare_post_chat(url, headers, payload):
    return requests.post(url, json=payload, headers=headers, timeout=180)


def _cloudflare_native_run_messages(messages):
    """Map SIFO conversation history to the documented Workers AI Run Messages shape.

    The native REST schema accepts role/content messages, but not OpenAI's
    tool_call_id or assistant.tool_calls history fields. Preserve executed calls
    as assistant text and keep tool output as role=tool content.
    """
    wire = []
    for message in messages or []:
        if not isinstance(message, dict):
            continue
        role = message.get("role")
        if role not in {"system", "user", "assistant", "tool"}:
            continue
        content = message.get("content")
        if content is None:
            content = ""
        elif not isinstance(content, str):
            content = json.dumps(content, ensure_ascii=False)

        previous_calls = message.get("tool_calls") if role == "assistant" else None
        if isinstance(previous_calls, list) and previous_calls:
            summary = [
                {
                    "name": str(call.get("name") or ""),
                    "arguments": call.get("arguments") or {},
                }
                for call in previous_calls if isinstance(call, dict)
            ]
            call_context = "Previously requested tool calls (already handled by SIFO): " + json.dumps(
                summary, ensure_ascii=False
            )
            content = (content.strip() + "\n\n" + call_context).strip()

        if role == "tool":
            tool_name = str(message.get("name") or "tool").strip() or "tool"
            content = f"Tool result ({tool_name}):\n{content}"
        if not content.strip():
            continue
        wire.append({"role": role, "content": content})
    return wire


def _cloudflare_native_run(
    base_url, key, model, messages, tools=None, max_tokens=None,
    response_format=None, _include_cloudflare_tool_mode=False,
):
    """Run Workers AI through its documented native REST API, not the compat shim."""
    account_id = _cloudflare_account_id_from_base_url(base_url)
    if not account_id:
        raise ValueError("Cloudflare Workers AI Base URL tidak memuat Account ID yang valid.")
    model = str(model or "").strip()
    if not model or len(model) > 200 or any(ch.isspace() for ch in model):
        raise ValueError("Cloudflare Model ID tidak valid.")

    url = (
        "https://api.cloudflare.com/client/v4/accounts/"
        + account_id + "/ai/run/" + quote(model, safe="@/")
    )
    headers = {
        "Authorization": f"Bearer {key}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    payload = {"messages": _cloudflare_native_run_messages(messages)}
    if tools:
        payload["tools"] = tools
    if isinstance(response_format, dict) and response_format:
        payload["response_format"] = response_format
    # Workers AI's native Messages API defaults to only 256 output tokens.
    # Use a practical chat budget unless the caller (e.g. the 64-token explicit
    # access probe) supplies a smaller, intentional cap.
    payload["max_tokens"] = max(1, int(max_tokens)) if max_tokens is not None else 2048

    tool_mode = "native" if tools else "none"

    def send(request_payload):
        return requests.post(url, json=request_payload, headers=headers, timeout=180)

    response = send(payload)
    if getattr(response, "status_code", 0) >= 400 and tools:
        if _cloudflare_tool_schema_rejected(response, key):
            sanitized_tools = _cloudflare_tool_schemas_for_retry(tools)
            retry_payload = dict(payload)
            retry_payload["tools"] = sanitized_tools
            if sanitized_tools != tools:
                retry = send(retry_payload)
                if getattr(retry, "status_code", 0) < 400:
                    response, payload = retry, retry_payload
                    tool_mode = "sanitized_tools"
                else:
                    response = retry
            if getattr(response, "status_code", 0) >= 400 and _cloudflare_tool_schema_rejected(response, key):
                # Keep prior tool output as context but do not claim that new tools ran.
                retry_payload = {
                    name: value for name, value in payload.items() if name != "tools"
                }
                retry_payload["messages"] = _cloudflare_native_run_messages(
                    _cloudflare_plain_chat_messages(messages)
                )
                retry = send(retry_payload)
                if getattr(retry, "status_code", 0) < 400:
                    response, payload = retry, retry_payload
                    tool_mode = "plain_chat_fallback"
                else:
                    response = retry

    if getattr(response, "status_code", 0) >= 400:
        _cloudflare_chat_http_error(response, model, key)
    response.raise_for_status()
    try:
        envelope = response.json()
    except (ValueError, TypeError) as exc:
        raise OpenAICompatibleResponseError(
            f"Cloudflare Workers AI model '{model}' mengembalikan JSON yang tidak valid."
        ) from exc
    if not isinstance(envelope, dict):
        raise OpenAICompatibleResponseError(
            f"Cloudflare Workers AI model '{model}' mengembalikan envelope yang bukan objek JSON."
        )
    if envelope.get("success") is False:
        detail = _cloudflare_response_detail(envelope, key)
        raise OpenAICompatibleResponseError(
            f"Cloudflare Workers AI model '{model}' gagal pada REST Run API."
            + (f" Detail Cloudflare: {detail}" if detail else "")
        )
    result = envelope.get("result")
    if isinstance(result, str):
        content, raw_tool_calls = result, []
    elif isinstance(result, dict):
        content = result.get("response") or ""
        raw_tool_calls = result.get("tool_calls") or []
    else:
        raise OpenAICompatibleResponseError(
            f"Cloudflare Workers AI model '{model}' tidak mengembalikan result.response yang valid."
        )
    if not isinstance(content, str):
        raise OpenAICompatibleResponseError(
            f"Cloudflare Workers AI model '{model}' mengembalikan result.response dengan tipe yang tidak didukung."
        )
    if not isinstance(raw_tool_calls, list):
        raise OpenAICompatibleResponseError(
            f"Cloudflare Workers AI model '{model}' mengembalikan result.tool_calls yang tidak valid."
        )
    tool_calls = []
    for index, item in enumerate(raw_tool_calls):
        if not isinstance(item, dict):
            raise OpenAICompatibleResponseError(
                f"Cloudflare Workers AI model '{model}' mengembalikan tool call yang tidak valid."
            )
        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            raise OpenAICompatibleResponseError(
                f"Cloudflare Workers AI model '{model}' mengembalikan tool call tanpa nama fungsi."
            )
        arguments = item.get("arguments")
        if arguments is None or arguments == "":
            arguments = {}
        elif isinstance(arguments, str):
            try:
                arguments = json.loads(arguments)
            except json.JSONDecodeError as exc:
                raise OpenAICompatibleResponseError(
                    f"Cloudflare Workers AI model '{model}' mengembalikan argumen tool yang bukan JSON valid."
                ) from exc
        if not isinstance(arguments, dict):
            raise OpenAICompatibleResponseError(
                f"Cloudflare Workers AI model '{model}' mengembalikan argumen tool yang bukan objek JSON."
            )
        tool_calls.append({
            "id": f"cloudflare_call_{index}",
            "name": name.strip(),
            "arguments": arguments,
        })
    if not content.strip() and not tool_calls:
        raise EmptyAssistantResponseError(
            f"Cloudflare Workers AI model '{model}' menyelesaikan request tanpa teks atau tool call."
        )
    normalized = {"content": content, "tool_calls": tool_calls}
    if _include_cloudflare_tool_mode:
        normalized["_cloudflare_tool_mode"] = tool_mode
    return normalized


def _chat_openai_endpoint(
    base_url, key, model, messages, tools, max_tokens=None,
    _include_cloudflare_tool_mode=False,
):
    cloudflare = bool(_cloudflare_account_id_from_base_url(base_url))
    url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    payload = {"model": model, "messages": _to_openai_messages(messages)}
    if tools:
        payload["tools"] = tools
    if max_tokens is not None:
        token_field = "max_completion_tokens" if cloudflare else "max_tokens"
        payload[token_field] = max(1, int(max_tokens))
    res = _cloudflare_post_chat(url, headers, payload) if cloudflare else requests.post(
        url, json=payload, headers=headers, timeout=180,
    )
    cloudflare_tool_mode = "none"
    if cloudflare and tools:
        cloudflare_tool_mode = "native"
    if cloudflare and getattr(res, "status_code", 0) >= 400 and tools:
        if _cloudflare_tool_schema_rejected(res, key):
            sanitized_tools = _cloudflare_tool_schemas_for_retry(tools)
            retry_payload = dict(payload)
            retry_payload["tools"] = sanitized_tools
            if sanitized_tools != tools:
                retry = _cloudflare_post_chat(url, headers, retry_payload)
                if getattr(retry, "status_code", 0) < 400:
                    res, payload = retry, retry_payload
                    cloudflare_tool_mode = "sanitized_tools"
                else:
                    res = retry
            if getattr(res, "status_code", 0) >= 400 and _cloudflare_tool_schema_rejected(res, key):
                # Plain chat fallback is deliberately limited to schema/request-size
                # failures. Authentication, billing, quota, model-ID and capacity
                # errors are never hidden by silently switching request modes.
                retry_payload = {
                    key: value for key, value in payload.items() if key != "tools"
                }
                retry_payload["messages"] = _to_openai_messages(
                    _cloudflare_plain_chat_messages(messages)
                )
                retry = _cloudflare_post_chat(url, headers, retry_payload)
                if getattr(retry, "status_code", 0) < 400:
                    res, payload = retry, retry_payload
                    cloudflare_tool_mode = "plain_chat_fallback"
                else:
                    res = retry
    if cloudflare and getattr(res, "status_code", 0) >= 400:
        _cloudflare_chat_http_error(res, model, key)
    res.raise_for_status()
    try:
        body = res.json()
    except (ValueError, TypeError) as exc:
        raise OpenAICompatibleResponseError(
            f"Provider {model} mengembalikan JSON chat yang tidak valid."
        ) from exc
    if not isinstance(body, dict):
        raise OpenAICompatibleResponseError(
            f"Provider {model} mengembalikan respons chat yang bukan objek JSON."
        )
    choices = body.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise OpenAICompatibleResponseError(
            f"Provider {model} tidak mengembalikan choices chat yang valid."
        )
    msg = choices[0].get("message")
    if not isinstance(msg, dict):
        raise OpenAICompatibleResponseError(
            f"Provider {model} tidak mengembalikan message chat yang valid."
        )
    content = msg.get("content")
    if content is None:
        content = ""
    elif isinstance(content, list):
        text_parts = []
        for part in content:
            if isinstance(part, str):
                text_parts.append(part)
            elif isinstance(part, dict):
                if isinstance(part.get("text"), str):
                    text_parts.append(part["text"])
                elif isinstance(part.get("content"), str) and part.get("type") in {
                    "text", "output_text",
                }:
                    text_parts.append(part["content"])
        content = "".join(text_parts)
    if not isinstance(content, str):
        raise OpenAICompatibleResponseError(
            f"Provider {model} mengembalikan format message.content yang tidak didukung."
        )

    raw_tool_calls = msg.get("tool_calls") or []
    if not isinstance(raw_tool_calls, list):
        raise OpenAICompatibleResponseError(
            f"Provider {model} mengembalikan format tool_calls yang tidak valid."
        )
    tool_calls = []
    for index, tc in enumerate(raw_tool_calls):
        if not isinstance(tc, dict) or not isinstance(tc.get("function"), dict):
            raise OpenAICompatibleResponseError(
                f"Provider {model} mengembalikan struktur tool call yang tidak valid."
            )
        function = tc["function"]
        name = function.get("name")
        if not isinstance(name, str) or not name.strip():
            raise OpenAICompatibleResponseError(
                f"Provider {model} mengembalikan tool call tanpa nama fungsi."
            )
        args = function.get("arguments")
        if args is None or args == "":
            args = {}
        elif isinstance(args, str):
            try:
                args = json.loads(args)
            except json.JSONDecodeError as exc:
                raise OpenAICompatibleResponseError(
                    f"Provider {model} mengembalikan argumen tool yang bukan JSON valid."
                ) from exc
        if not isinstance(args, dict):
            raise OpenAICompatibleResponseError(
                f"Provider {model} mengembalikan argumen tool yang bukan objek JSON."
            )
        tool_calls.append({
            "id": tc.get("id") or f"call_{index}",
            "name": name.strip(),
            "arguments": args,
        })
    if not content.strip() and not tool_calls:
        raise EmptyAssistantResponseError(
            f"Provider {model} mengembalikan jawaban chat kosong."
        )
    normalized = {"content": content, "tool_calls": tool_calls}
    if cloudflare and _include_cloudflare_tool_mode:
        normalized["_cloudflare_tool_mode"] = cloudflare_tool_mode
    return normalized


def _litellm_retryable_error(error):
    """Retry only model/transport/protocol failures, not invalid requests or account limits."""
    if isinstance(error, OpenAICompatibleResponseError):
        return True
    if isinstance(error, (requests.Timeout, requests.ConnectionError)):
        return True
    response = getattr(error, "response", None)
    status = getattr(response, "status_code", None)
    if status is None:
        return isinstance(error, requests.RequestException)
    if status in {401, 403, 429}:
        return False
    if status in {404, 408, 425} or 500 <= status <= 599:
        return True
    if status == 400:
        detail = ""
        try:
            payload = response.json()
            if isinstance(payload, dict):
                item = payload.get("error") or payload.get("message") or payload
                if isinstance(item, dict):
                    detail = str(item.get("message") or item.get("detail") or item)
                else:
                    detail = str(item)
        except (ValueError, TypeError, AttributeError):
            detail = str(getattr(response, "text", "") or "")
        detail = detail.lower()
        return any(marker in detail for marker in (
            "model not found", "model does not exist", "unknown model",
            "invalid model", "model unavailable", "model is not available",
            "no deployments available for model", "deployment not found",
        ))
    return False


def _chat_litellm_with_alias_failover(model, messages, tools, max_tokens=None):
    """Retry a failed LiteLLM alias through other aliases actually exposed by /models.

    Some deployments intentionally expose only a subset of SIFO's bundled aliases
    (for example the single-model LiquidAI profile). Never guess that an alias exists:
    discover the live catalogue and fail over only to a listed model.
    """
    base_url = PROVIDERS["litellm"]["base_url"].rstrip("/")
    api_key = _api_key("litellm")
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    try:
        return _chat_openai_endpoint(
            base_url, api_key, model, messages, tools, max_tokens=max_tokens
        )
    except (requests.RequestException, OpenAICompatibleResponseError) as original_error:
        # Do not disguise malformed requests, credentials, permissions, or account
        # quotas as model availability problems.
        if not _litellm_retryable_error(original_error):
            raise
        try:
            catalogue_response = requests.get(
                f"{base_url}/models", headers=headers, timeout=(3, 8)
            )
            catalogue_response.raise_for_status()
            catalogue = catalogue_response.json()
            entries = catalogue.get("data", []) if isinstance(catalogue, dict) else []
            available = {
                str(item.get("id") or "").strip()
                for item in entries if isinstance(item, dict)
            }
        except (requests.RequestException, ValueError, TypeError, AttributeError):
            raise original_error

        priority = (
            "lfm3-agent", "lfm3-fast", "lfm3-code", "granite-agent",
            "qwen-agent", "ministral-agent", "lfm3-nothink",
        )
        candidates = [item for item in priority if item in available and item != model]
        last_error = original_error
        for fallback_model in candidates:
            logger.warning(
                "LiteLLM alias %s failed; trying live-catalogue alias %s",
                model, fallback_model,
            )
            try:
                return _chat_openai_endpoint(
                    base_url, api_key, fallback_model, messages, tools,
                    max_tokens=max_tokens,
                )
            except (requests.RequestException, OpenAICompatibleResponseError) as fallback_error:
                if not _litellm_retryable_error(fallback_error):
                    raise
                last_error = fallback_error
        raise last_error


def _chat_openai(provider, model, messages, tools, max_tokens=None):
    if provider == "custom_openai":
        profile = _active_custom_profile_for_model(model)
        if profile:
            token_args = {"max_tokens": max_tokens} if max_tokens is not None else {}
            profile_provider = _custom_provider_identity(profile.get("base_url", ""))[0]
            if profile_provider == "google":
                return _chat_gemini(
                    model, messages, tools, api_key=profile.get("api_key", ""), **token_args
                )
            if profile_provider == "anthropic":
                return _chat_anthropic(
                    model, messages, tools, api_key=profile.get("api_key", ""),
                    base_url=profile.get("base_url", ""), **token_args
                )
            if profile_provider == "cloudflare_workers_ai":
                # Activated custom profiles are selected in konfig_aktif() as
                # provider=custom_openai. Route this real chat path through the
                # Cloudflare-native adapter too, not only custom_profile_<id>.
                return _cloudflare_native_run(
                    profile["base_url"], profile["api_key"], model, messages, tools,
                    **token_args
                )
            return _chat_openai_endpoint(
                profile["base_url"], profile["api_key"], model, messages, tools, **token_args
            )
    if provider == "litellm":
        return _chat_litellm_with_alias_failover(
            model, messages, tools, max_tokens=max_tokens
        )
    return _chat_openai_endpoint(
        PROVIDERS[provider]["base_url"], _api_key(provider), model, messages, tools, max_tokens=max_tokens
    )


def _chat_custom_profile(profile_id, model, messages, tools, max_tokens=None):
    data = _read_custom_profiles()
    profile = next((
        item for item in data.get("profiles", [])
        if isinstance(item, dict) and item.get("id") == profile_id
    ), None)
    if not profile or not profile.get("base_url") or not profile.get("api_key"):
        raise RuntimeError("Profil Custom AI tidak ditemukan atau kredensialnya belum lengkap.")
    available = profile.get("models") if isinstance(profile.get("models"), list) else []
    if not _profile_verification_is_recent(profile, model, max_age_seconds=24 * 60 * 60):
        verifikasi_custom_profile(profile_id, model=model, raise_on_error=True)
        refreshed = _read_custom_profiles()
        profile = next((
            item for item in refreshed.get("profiles", [])
            if isinstance(item, dict) and item.get("id") == profile_id
        ), None)
        if profile is None:
            raise RuntimeError("Profil Custom AI tidak ditemukan setelah verifikasi.")
    available = profile.get("models") if isinstance(profile.get("models"), list) else []
    if model not in available:
        raise RuntimeError("Model tidak terdaftar pada katalog API key profil Custom AI yang dipilih.")
    token_args = {"max_tokens": max_tokens} if max_tokens is not None else {}
    profile_provider = _custom_provider_identity(profile.get("base_url", ""))[0]
    if profile_provider == "google":
        return _chat_gemini(
            model, messages, tools, api_key=profile.get("api_key", ""), **token_args
        )
    if profile_provider == "anthropic":
        return _chat_anthropic(
            model, messages, tools, api_key=profile.get("api_key", ""),
            base_url=profile.get("base_url", ""), **token_args
        )
    if profile_provider == "cloudflare_workers_ai":
        return _cloudflare_native_run(
            profile["base_url"], profile["api_key"], model, messages, tools, **token_args
        )
    return _chat_openai_endpoint(
        profile["base_url"], profile["api_key"], model, messages, tools, **token_args
    )


def _chat_anthropic(model, messages, tools, max_tokens=None, api_key=None, base_url=None):
    key = str(api_key if api_key is not None else _api_key("anthropic")).strip()
    endpoint = _valid_custom_base_url(base_url) if base_url else "https://api.anthropic.com/v1"
    system, wire = _to_anthropic(messages)
    payload = {"model": model, "max_tokens": max(1, int(max_tokens)) if max_tokens is not None else 2048, "messages": wire}
    if system:
        payload["system"] = system
    if tools:
        payload["tools"] = [{
            "name": t["function"]["name"],
            "description": t["function"]["description"],
            "input_schema": t["function"]["parameters"],
        } for t in tools]
    res = requests.post(
        f"{endpoint}/messages", json=payload,
        headers={"x-api-key": key, "anthropic-version": "2023-06-01"}, timeout=180,
    )
    res.raise_for_status()
    content, tool_calls = "", []
    for block in res.json().get("content", []):
        if block.get("type") == "text":
            content += block["text"]
        elif block.get("type") == "tool_use":
            tool_calls.append({"id": block["id"], "name": block["name"], "arguments": block.get("input") or {}})
    return {"content": content, "tool_calls": tool_calls}


def _gemini_raise_for_status(response, model, operation):
    """Preserve Google's actionable error message without exposing request credentials."""
    status_code = getattr(response, "status_code", 0)
    if status_code < 400:
        return
    error = {}
    try:
        body = response.json()
        if isinstance(body, dict) and isinstance(body.get("error"), dict):
            error = body["error"]
    except (ValueError, TypeError, AttributeError):
        pass
    detail = str(error.get("message") or "").strip()
    status = str(error.get("status") or "").strip()
    code = error.get("code")
    identifiers = []
    if code is not None:
        identifiers.append(str(code))
    if status:
        identifiers.append(status)
    label = " / ".join(identifiers)
    suffix = f" [{label}]" if label else ""
    if detail:
        detail = detail[:900]
        raise RuntimeError(
            f"Google Gemini {operation} untuk model '{model}' ditolak "
            f"(HTTP {status_code}{suffix}): {detail}"
        )
    raise RuntimeError(
        f"Google Gemini {operation} untuk model '{model}' gagal (HTTP {status_code}{suffix}). "
        "Respons Google tidak menyertakan pesan error yang dapat dibaca."
    )


def _generate_gemini(model, prompt, api_key=None, json_mode=False):
    """Generate a one-shot response through the native Gemini Developer API."""
    key = str(api_key if api_key is not None else (_api_key("gemini") or "")).strip()
    if not key:
        raise RuntimeError("API key Google Gemini untuk profil aktif tidak ditemukan.")
    payload = {"contents": [{"role": "user", "parts": [{"text": prompt}]}]}
    if json_mode:
        # Gemini REST uses Google's camelCase JSON field names.
        payload["generationConfig"] = {"responseMimeType": "application/json"}
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    res = requests.post(
        url, json=payload, headers={"x-goog-api-key": key}, timeout=180
    )
    _gemini_raise_for_status(res, model, "generateContent")
    candidates = res.json().get("candidates") or []
    if not candidates:
        raise RuntimeError(
            f"Google Gemini tidak mengembalikan kandidat jawaban untuk model '{model}'."
        )
    parts = candidates[0].get("content", {}).get("parts", [])
    return "".join(part.get("text", "") for part in parts if isinstance(part, dict))


def _chat_gemini(model, messages, tools, api_key=None, max_tokens=None):
    """Chat through the native Gemini API, including saved Gemini custom-profile keys."""
    key = str(api_key if api_key is not None else (_api_key("gemini") or "")).strip()
    if not key:
        raise RuntimeError("API key Google Gemini untuk profil aktif tidak ditemukan.")
    system, contents = _to_gemini(messages)
    payload = {"contents": contents}
    if max_tokens is not None:
        payload["generationConfig"] = {"maxOutputTokens": max(1, int(max_tokens))}
    if system:
        payload["systemInstruction"] = {"parts": [{"text": system}]}
    if tools:
        payload["tools"] = [{"functionDeclarations": [{
            "name": t["function"]["name"],
            "description": t["function"]["description"],
            "parameters": t["function"]["parameters"],
        } for t in tools]}]
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    res = requests.post(
        url, json=payload, headers={"x-goog-api-key": key}, timeout=180
    )
    _gemini_raise_for_status(res, model, "generateContent")
    candidates = res.json().get("candidates") or []
    if not candidates:
        raise RuntimeError(
            f"Google Gemini tidak mengembalikan kandidat jawaban untuk model '{model}'."
        )
    parts = candidates[0].get("content", {}).get("parts", [])
    content, tool_calls = "", []
    for part in parts:
        if not isinstance(part, dict):
            continue
        if "text" in part:
            content += part["text"]
        elif "functionCall" in part:
            fc = part["functionCall"]
            tool_calls.append({"id": f"call_{len(tool_calls)}", "name": fc["name"], "arguments": fc.get("args") or {}})
    return {"content": content, "tool_calls": tool_calls}
