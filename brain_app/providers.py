# -*- coding: utf-8 -*-
# SIFO Super Chat (proyek: ai_otak_lokal) - brain_app/providers.py
# Lisensi kode teks & komentar / License for text & comments: CC BY-SA 4.0 (lihat / see LICENSE.md)
# Komponen pihak ketiga mempertahankan lisensinya sendiri / Third-party components keep
# their own licenses: lihat / see THIRD-PARTY-NOTICES.md.
import json
import os
import ipaddress
import tempfile
import contextvars
import threading
import uuid
from datetime import datetime, timezone
from contextlib import contextmanager
from urllib.parse import urlsplit

import requests
from django.conf import settings

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
CONFIG_PATH = os.path.join(settings.BASE_DIR, "brain_config.json")

_ACTIVE_OLLAMA_REQUEST = contextvars.ContextVar("sifo_active_ollama_request", default=None)
_OLLAMA_REQUESTS = {}
_OLLAMA_REQUESTS_LOCK = threading.RLock()


class OllamaRequestCancelled(RuntimeError):
    """Raised when the user explicitly stops an in-flight Ollama generation."""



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
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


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
        "models": ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.1-flash-lite", "gemini-2.5-flash"],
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


def discover_custom_provider_models(base_url, api_key=""):
    """Discover model IDs from an OpenAI-compatible endpoint without saving credentials."""
    base_url = _valid_custom_base_url(base_url)
    if not isinstance(api_key, str) or len(api_key) > 4096 or any(ord(ch) < 32 or ord(ch) == 127 for ch in api_key):
        raise ValueError("API key tidak valid.")
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    try:
        response = requests.get(f"{base_url}/models", headers=headers, timeout=(5, 15))
        if response.status_code >= 400:
            raise RuntimeError(f"Endpoint /models menolak permintaan (HTTP {response.status_code}). Pastikan Base URL dan API key benar.")
        payload = response.json()
        entries = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(entries, list):
            raise RuntimeError("Respons /models bukan format OpenAI-compatible (data harus berupa array).")
        models = sorted({item.get("id", "").strip() for item in entries
                         if isinstance(item, dict) and isinstance(item.get("id"), str)
                         and item.get("id", "").strip() and len(item["id"].strip()) <= 200})
        if not models:
            raise RuntimeError("Endpoint terhubung, tetapi tidak mengembalikan model yang dapat dipilih.")
        return models[:500]
    except requests.RequestException as exc:
        raise RuntimeError(f"Tidak dapat menghubungi endpoint: {exc.__class__.__name__}. Periksa Base URL dan jaringan.") from exc
    except (ValueError, TypeError) as exc:
        raise RuntimeError("Respons endpoint tidak valid atau bukan JSON model OpenAI-compatible.") from exc


def discover_openrouter_models(api_key=""):
    """Fetch the complete public OpenRouter catalogue and annotate free/paid pricing."""
    if not isinstance(api_key, str) or len(api_key) > 4096 or any(ord(ch) < 32 or ord(ch) == 127 for ch in api_key):
        raise ValueError("API key OpenRouter tidak valid.")
    headers = {"Accept": "application/json"}
    if api_key.strip():
        headers["Authorization"] = f"Bearer {api_key.strip()}"
    try:
        response = requests.get("https://openrouter.ai/api/v1/models", headers=headers, timeout=(8, 30))
        if response.status_code >= 400:
            raise RuntimeError(f"OpenRouter /models menolak permintaan (HTTP {response.status_code}). Periksa API key dan jaringan.")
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


def detect_custom_provider(api_key, provider_hint=""):
    """Resolve common API-key formats to an OpenAI-compatible provider endpoint."""
    # Registry for providers exposing the OpenAI Chat Completions + /models API.
    # Native-only APIs (AWS Bedrock, Azure deployments, Cohere native, etc.) are
    # intentionally not mislabeled as compatible; they need dedicated adapters.
    presets = {
        "openrouter": ("OpenRouter", "https://openrouter.ai/api/v1"),
        "requesty": ("Requesty", "https://router.requesty.ai/v1"),
        "google": ("Google AI Studio / Gemini", "https://generativelanguage.googleapis.com/v1beta/openai"),
        "openai": ("OpenAI API", "https://api.openai.com/v1"),
        "deepseek": ("DeepSeek", "https://api.deepseek.com/v1"),
        "groq": ("Groq", "https://api.groq.com/openai/v1"),
        "mistral": ("Mistral AI", "https://api.mistral.ai/v1"),
        "together": ("Together AI", "https://api.together.xyz/v1"),
        "fireworks": ("Fireworks AI", "https://api.fireworks.ai/inference/v1"),
        "cerebras": ("Cerebras", "https://api.cerebras.ai/v1"),
        "xai": ("xAI", "https://api.x.ai/v1"),
        "perplexity": ("Perplexity", "https://api.perplexity.ai"),
        "nvidia": ("NVIDIA NIM", "https://integrate.api.nvidia.com/v1"),
        "novita": ("Novita AI", "https://api.novita.ai/v3/openai"),
        "sambanova": ("SambaNova", "https://api.sambanova.ai/v1"),
        "deepinfra": ("DeepInfra", "https://api.deepinfra.com/v1/openai"),
        "siliconflow": ("SiliconFlow", "https://api.siliconflow.com/v1"),
        "hyperbolic": ("Hyperbolic", "https://api.hyperbolic.xyz/v1"),
        "nebius": ("Nebius AI Studio", "https://api.studio.nebius.ai/v1"),
        "lambda": ("Lambda AI", "https://api.lambdalabs.com/v1"),
        "venice": ("Venice AI", "https://api.venice.ai/api/v1"),
        "friendli": ("Friendli AI", "https://api.friendli.ai/serverless/v1"),
        "inference_net": ("Inference.net", "https://api.inference.net/v1"),
        "01ai": ("01.AI", "https://api.01.ai/v1"),
    }
    if not isinstance(api_key, str) or not api_key.strip() or len(api_key) > 4096:
        raise ValueError("Tempel API key terlebih dahulu.")
    key = api_key.strip()
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in key):
        raise ValueError("Format API key tidak valid.")
    provider = str(provider_hint or "").strip().lower()
    if not provider:
        if key.startswith("sk-or-v1-"):
            provider = "openrouter"
        elif key.startswith("gsk_"):
            provider = "groq"
        elif key.startswith("AIza"):
            provider = "google"
        elif key.startswith(("xai-", "xai_")):
            provider = "xai"
        elif key.startswith(("csk-", "csk_")):
            provider = "cerebras"
        elif key.startswith("fw_"):
            provider = "fireworks"
        elif key.startswith("pplx-"):
            provider = "perplexity"
        elif key.startswith("nvapi-"):
            raise ValueError("Key nvapi- digunakan lebih dari satu layanan. Pilih NVIDIA NIM atau Novita pada opsi provider.")
        elif key.startswith("sk-proj-") or key.startswith("sk-svcacct-"):
            provider = "openai"
        elif key.startswith("sk-"):
            # Requesty keys also commonly use the sk- prefix. Probe only the
            # explicitly documented Requesty model-list endpoint before asking
            # the user to choose among ambiguous sk- providers.
            try:
                probe = requests.get(
                    "https://router.requesty.ai/v1/models",
                    headers={"Authorization": f"Bearer {key}"},
                    timeout=(3, 6),
                )
                probe_payload = probe.json() if probe.ok else {}
                if isinstance(probe_payload, dict) and isinstance(probe_payload.get("data"), list):
                    provider = "requesty"
                else:
                    raise ValueError("API key berawalan sk- dipakai beberapa layanan. Pilih Requesty atau provider asal key pada opsi deteksi.")
            except requests.RequestException as exc:
                raise ValueError("Key sk- tidak dapat diidentifikasi otomatis karena Requesty tidak dapat diuji. Pilih provider pada opsi deteksi.") from exc
        else:
            raise ValueError("Provider tidak dapat dikenali dari format key. Pilih provider pada opsi deteksi.")
    if provider not in presets:
        raise ValueError("Provider belum didukung untuk deteksi otomatis.")
    label, base_url = presets[provider]
    return provider, label, base_url


def auto_configure_custom_provider(api_key, provider_hint=""):
    """Detect provider, verify the exact API key/endpoint pair, then save a profile."""
    provider, label, base_url = detect_custom_provider(api_key, provider_hint)
    openrouter_catalogue = discover_openrouter_models(api_key) if provider == "openrouter" else None
    models = (
        [item["id"] for item in openrouter_catalogue]
        if openrouter_catalogue is not None
        else discover_custom_provider_models(base_url, api_key)
    )
    preferred = {
        # OpenRouter uses one key for free and paid models. Default to a guaranteed
        # :free variant to avoid silently selecting a billable model on first connect.
        "openrouter": (),
        "requesty": (),
        "google": ("gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.1-flash-lite", "gemini-2.5-flash"),
        "openai": ("gpt-4o-mini", "gpt-4.1-mini"),
        "deepseek": ("deepseek-chat", "deepseek-reasoner"),
        "groq": ("llama-3.3-70b-versatile", "llama-3.1-8b-instant"),
        "mistral": ("mistral-small-latest",),
        "together": ("meta-llama/Llama-3.3-70B-Instruct-Turbo",),
        "fireworks": ("accounts/fireworks/models/llama-v3p3-70b-instruct",),
        "cerebras": ("llama3.3-70b",),
        "xai": ("grok-3-mini", "grok-3"),
        "perplexity": ("sonar", "sonar-pro"),
        "nvidia": ("meta/llama-3.1-70b-instruct",),
    }.get(provider, ())
    if provider == "openrouter":
        model = next(
            (item["id"] for item in openrouter_catalogue if item.get("price_class") == "free"),
            None,
        )
        if not model:
            raise RuntimeError(
                "OpenRouter berhasil terhubung, tetapi tidak ada varian :free pada katalog saat ini. "
                "Pilih model secara manual; SIFO tidak akan otomatis memilih model yang mungkin berbayar."
            )
    elif provider == "google":
        # Gemini API keys do not reveal a project's billing tier. Auto-connect
        # therefore chooses only a model documented as available on Free Tier;
        # paid-only models remain a deliberate manual selection.
        model = next((candidate for candidate in preferred if candidate in models), None)
        if not model:
            raise RuntimeError(
                "Google Gemini key and model endpoint are reachable, but no currently documented "
                "Free Tier model was found in this project's model list. SIFO will not guess a "
                "paid model. Confirm the project's billing tier in Google AI Studio before selecting one manually."
            )
    else:
        model = next((candidate for candidate in preferred if candidate in models), models[0])
    profile = _persist_verified_custom_profile(
        label, base_url, api_key, model, models, provider_id=provider
    )
    aktifkan_custom_profile(profile["id"], model=model)
    simpan_konfig("custom_openai", model)
    return {
        "profile_id": profile["id"],
        "provider": provider,
        "detected_provider": provider,
        "provider_label": label,
        "label": label,
        "base_url": base_url,
        "model": model,
        "models": models,
        "total": len(models),
        "active": True,
        "verification_status": "valid",
        "account_tier": "unknown" if provider == "google" else None,
        "model_pricing": (
            {key: item.get(key) for key in ("price_class", "prompt_price", "completion_price")}
            if provider == "openrouter"
            for item in openrouter_catalogue if item["id"] == model
        ).__next__() if provider == "openrouter" and any(item["id"] == model for item in openrouter_catalogue) else None,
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
    "deepseek": ("DeepSeek", "api.deepseek.com", "/v1"),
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
}


def _custom_provider_identity(base_url):
    """Identify a known API only when both its hostname and API path match."""
    try:
        parsed = urlsplit(_valid_custom_base_url(base_url))
    except ValueError:
        return "custom", "Custom Endpoint"
    host = (parsed.hostname or "").lower().rstrip(".")
    path = (parsed.path or "").rstrip("/")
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
    models = raw_models if isinstance(raw_models, list) else []
    models = [item for item in models if isinstance(item, str) and item.strip()]
    return {
        "id": profile.get("id", ""),
        "label": str(profile.get("label") or "Custom AI")[:80],
        "provider_id": provider_id,
        "provider_label": provider_label,
        "base_url": profile.get("base_url", ""),
        "model": profile.get("model", ""),
        "models": models,
        "model_total": len(models),
        "key_ada": bool(profile.get("api_key")),
        "verification_status": profile.get("verification_status", "unchecked"),
        "verification_message": profile.get("verification_message", ""),
        "verified_at": profile.get("verified_at", ""),
        "active": False,
        "source": profile.get("source", "manual"),
    }


def _persist_verified_custom_profile(label, base_url, api_key, model, models, provider_id=None):
    """Persist a profile only after its exact endpoint/key pair returned the model list."""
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
    clean_models = sorted({
        item.strip() for item in (models or [])
        if isinstance(item, str) and item.strip() and len(item.strip()) <= 200
    })
    if model not in clean_models:
        raise ValueError(
            "Model ID yang dipilih tidak ditemukan pada katalog dari pasangan Base URL dan API key ini."
        )
    detected_id, detected_label = _custom_provider_identity(base_url)
    if provider_id:
        provider_id = str(provider_id).strip().lower()
        if provider_id not in _CUSTOM_PROVIDER_ENDPOINTS or detected_id != provider_id:
            raise ValueError(
                "Provider tidak cocok dengan hostname/path Base URL. Periksa provider atau gunakan Custom Endpoint."
            )
    else:
        provider_id = detected_id
    provider_label = _CUSTOM_PROVIDER_ENDPOINTS.get(provider_id, (detected_label, "", ""))[0]
    data = _read_custom_profiles()
    profiles = data.setdefault("profiles", [])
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
    verification_message = "API key, Base URL, dan Model ID cocok dengan katalog endpoint."
    if provider_id == "google":
        verification_message = (
            "API key, Base URL, and model endpoint verified. Google Gemini does not expose "
            "the project billing tier through the API key or model-list response; account tier remains unknown."
        )
    profile.update({
        "label": label,
        "base_url": base_url,
        "api_key": api_key,
        "model": model,
        "models": clean_models[:1000],
        "provider_id": provider_id,
        "verification_status": "valid",
        "verification_message": verification_message,
        "verified_at": _utc_now_iso(),
    })
    _write_custom_profiles(data)
    return _safe_profile_summary(profile)


def verifikasi_custom_profile(profile_id, model=None, raise_on_error=False):
    """Verify one saved API key against its own endpoint and the selected model."""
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
    message = ""
    models = []
    status = "invalid"
    model_pricing = None
    try:
        if not api_key:
            raise RuntimeError("API key pada profil ini kosong.")
        provider_id, _ = _custom_provider_identity(base_url)
        if provider_id == "openrouter":
            catalogue = discover_openrouter_models(api_key)
            models = [item["id"] for item in catalogue]
            model_pricing = next((item for item in catalogue if item["id"] == selected_model), None)
        else:
            models = discover_custom_provider_models(base_url, api_key)
        if not selected_model:
            raise RuntimeError("Profil belum memiliki Model ID.")
        if selected_model not in models:
            status = "model_missing"
            message = (
                "API key cocok dengan endpoint, tetapi Model ID tersimpan tidak ada pada katalog endpoint ini."
            )
        else:
            status = "valid"
            if provider_id == "openrouter":
                category = (model_pricing or {}).get("price_class", "unknown")
                message = (
                    "API key and model verified. OpenRouter account keys can use both free and paid models; "
                    f"selected model pricing class: {category}."
                )
            elif provider_id == "google":
                message = (
                    "API key, Base URL, and model endpoint verified. Google Gemini does not expose the "
                    "project billing tier through the API key or model-list response; account tier remains unknown."
                )
            else:
                message = "API key, Base URL, dan Model ID terverifikasi."
    except (ValueError, RuntimeError) as exc:
        message = str(exc)[:300]
    except Exception as exc:
        message = "Validasi endpoint gagal (" + exc.__class__.__name__ + ")."
    profile["verification_status"] = status
    profile["verification_message"] = message
    profile["verified_at"] = _utc_now_iso()
    if models:
        profile["models"] = models[:1000]
        provider_id, _ = _custom_provider_identity(base_url)
        if provider_id != "custom":
            profile["provider_id"] = provider_id
    if status == "valid":
        profile["model"] = selected_model
    _write_custom_profiles(data)
    result = _safe_profile_summary(profile)
    result.update({
        "valid": status == "valid",
        "models": models,
        "message": message,
        "model_pricing": (
            {key: model_pricing.get(key) for key in ("price_class", "free", "zero_price", "prompt_price", "completion_price")}
            if isinstance(model_pricing, dict) else None
        ),
        "account_tier": "unknown" if _custom_provider_identity(base_url)[0] == "google" else None,
    })
    if raise_on_error and status != "valid":
        raise RuntimeError(message or "Profil Custom AI tidak lolos pemeriksaan.")
    return result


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


def tambah_custom_profile(label, base_url, api_key, model, models=None, provider_id=None):
    """Validate the exact endpoint/key pair before storing a credential profile."""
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
    discovered = discover_custom_provider_models(base_url, api_key)
    if model not in discovered:
        raise ValueError(
            "Model ID yang dimasukkan tidak tersedia pada katalog dari endpoint dan API key ini."
        )
    return _persist_verified_custom_profile(
        label, base_url, api_key, model, discovered, provider_id=provider_id
    )

def aktifkan_custom_profile(profile_id, model=None):
    """Re-check a saved key against its own Base URL before switching the active provider."""
    checked = verifikasi_custom_profile(profile_id, model=model, raise_on_error=True)
    data = _read_custom_profiles()
    profile = next((item for item in data.get("profiles", []) if item.get("id") == profile_id), None)
    if profile is None:
        raise ValueError("Profil Custom AI tidak ditemukan.")
    selected_model = str(model if model is not None else profile.get("model", "")).strip()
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
    for key in keys:
        os.environ.pop(key, None)
    PROVIDERS["custom_openai"]["base_url"] = ""
    PROVIDERS["custom_openai"]["models"] = []


def hapus_custom_profile(profile_id):
    data = _read_custom_profiles()
    profiles = data.get("profiles", [])
    target = next((item for item in profiles if item.get("id") == profile_id), None)
    if target is None:
        raise ValueError("Profil Custom AI tidak ditemukan.")
    was_active = data.get("active_id") == profile_id
    data["profiles"] = [item for item in profiles if item.get("id") != profile_id]
    if was_active:
        data["active_id"] = ""
        _clear_custom_provider_env()
        simpan_konfig("litellm", "lfm3-nothink")
    _write_custom_profiles(data)
    return {"deleted": True, "was_active": was_active}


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
    if provider not in PROVIDERS:
        provider = "ollama"
    model = data.get("model") or ("lfm3-nothink" if provider == "litellm" else (PROVIDERS[provider]["models"][0] if PROVIDERS[provider]["models"] else "qwen2.5:3b"))
    # Vulkan is enforced by the Ollama service itself. Keep every configured
    # provider available; remote providers remain remote and do not use local GPU.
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
            response = requests.get(
                "https://generativelanguage.googleapis.com/v1beta/models",
                params={"key": key}, timeout=(4, 8),
            )
            response.raise_for_status()
            models = sorted({entry["name"].removeprefix("models/") for entry in response.json().get("models", [])
                             if isinstance(entry, dict) and isinstance(entry.get("name"), str)
                             and "generateContent" in entry.get("supportedGenerationMethods", [])})
            return models or fallback
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return fallback
    return fallback


def daftar_provider():
    """Return independent model groups for local services and each verified API profile."""
    providers = [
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
    ]
    profiles = daftar_custom_profiles()
    for profile in profiles:
        profile_id = str(profile.get("id") or "")
        models = profile.get("models") or ([profile.get("model")] if profile.get("model") else [])
        if not profile_id or not models:
            continue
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
            "key_ada": bool(profile.get("key_ada")),
            "verification_status": profile.get("verification_status", "unchecked"),
            "models": models,
            "base_url": profile.get("base_url", ""),
        })

    # Read-only compatibility fallback for an older one-profile installation.
    if not profiles:
        custom = status_custom_provider()
        if custom.get("base_url"):
            provider_id, provider_label = _custom_provider_identity(custom["base_url"])
            providers.append({
                "id": "custom_openai",
                "label": custom["label"],
                "provider_label": provider_label,
                "provider_id": provider_id,
                "group": f"{provider_label} · {custom['label']}",
                "type": "openai-compatible",
                "key_ada": custom["key_ada"],
                "verification_status": "unchecked",
                "models": custom.get("models") or ([custom["model"]] if custom.get("model") else []),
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
    if profile.get("verification_status") != "valid" or profile.get("model") != model or model not in available:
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
    env = PROVIDERS[provider].get("env", "")
    key = os.environ.get(env, "")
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
def chat_llm(messages, tools=None, otak=None):
    provider, model = otak if otak else konfig_aktif()
    if provider.startswith("custom_profile_"):
        return _chat_custom_profile(provider.removeprefix("custom_profile_"), model, messages, tools)
    tipe = PROVIDERS[provider]["type"]
    if tipe == "ollama":
        return _chat_ollama(model, messages, tools)
    if tipe == "openai":
        return _chat_openai(provider, model, messages, tools)
    if tipe == "anthropic":
        return _chat_anthropic(model, messages, tools)
    if tipe == "gemini":
        return _chat_gemini(model, messages, tools)
    raise RuntimeError(f"Tipe provider tidak dikenal: {tipe}")


def generate_llm(prompt, json_mode=False):
    provider, model = konfig_aktif()
    tipe = PROVIDERS[provider]["type"]

    if tipe == "ollama":
        payload = {"model": model, "prompt": prompt, "stream": False}
        if force_ollama_vulkan():
            payload["options"] = {"num_gpu": 999, "num_ctx": 8192}
        if json_mode:
            payload["format"] = "json"
        data = _ollama_post_json("/api/generate", payload)
        return data.get("response", "")

    if tipe == "openai":
        if provider == "custom_openai":
            profile = _active_custom_profile_for_model(model)
        else:
            profile = None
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
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        res = requests.post(url, json=payload, timeout=180)
        res.raise_for_status()
        parts = res.json()["candidates"][0].get("content", {}).get("parts", [])
        return "".join(p.get("text", "") for p in parts)

    raise RuntimeError(f"Tipe provider tidak dikenal: {tipe}")


# ==========================================
# ADAPTER PER PROVIDER (CHAT + TOOL CALLING)
# ==========================================
def _ollama_post_json(path, payload, timeout=180):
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
    """Identify Ollama 400s caused by a model chat template rejecting tool schemas."""
    response = getattr(exc, "response", None)
    if response is None or getattr(response, "status_code", None) != 400:
        return False
    try:
        body = response.text or ""
    except Exception:
        body = str(exc)
    normalized = body.casefold()
    return any(marker in normalized for marker in (
        "can't find closing", "cannot find closing", "looks like object",
        "tool call", "tool_calls", "template",
    )) and ("}" in normalized or "object" in normalized or "tool" in normalized)


def _chat_ollama(model, messages, tools):
    payload = {"model": model, "messages": _to_openai_messages(messages), "stream": False}
    if force_ollama_vulkan():
        # Request every transformer layer on Vulkan and cap context to a
        # realistic size so a huge KV cache does not push weights into RAM.
        payload["options"] = {"num_gpu": 999, "num_ctx": 8192}
    if tools:
        payload["tools"] = tools
    try:
        data = _ollama_post_json("/api/chat", payload)
    except requests.HTTPError as exc:
        # Some Ollama model templates (including certain LFM builds) reject
        # otherwise-valid OpenAI-style tool schemas before inference starts.
        # Retry only this recognizable template/parser failure without tools;
        # ordinary HTTP errors must remain visible to the caller.
        if not tools or not _ollama_tool_template_error(exc):
            raise
        fallback = dict(payload)
        fallback.pop("tools", None)
        fallback_messages = [dict(message) for message in payload["messages"]]
        fallback_notice = (
            "The selected model's Ollama chat template rejected tool calling. "
            "Answer the user's request directly using only the supplied conversation "
            "context and your existing knowledge. Do not claim to have searched the web, "
            "opened URLs, or queried local memory. Clearly say when current web research "
            "or local-memory retrieval could not be performed."
        )
        system_message = next((m for m in fallback_messages if m.get("role") == "system"), None)
        if system_message is not None:
            system_message["content"] = (system_message.get("content") or "") + "\n\n" + fallback_notice
        else:
            fallback_messages.insert(0, {"role": "system", "content": fallback_notice})
        fallback["messages"] = fallback_messages
        data = _ollama_post_json("/api/chat", fallback)
    msg = data.get("message", {})
    tool_calls = [{
        "id": f"call_{i}", "name": tc["function"]["name"],
        "arguments": tc["function"].get("arguments") or {},
    } for i, tc in enumerate(msg.get("tool_calls") or [])]
    return {"content": msg.get("content", ""), "tool_calls": tool_calls}


def _chat_openai_endpoint(base_url, key, model, messages, tools):
    payload = {"model": model, "messages": _to_openai_messages(messages)}
    if tools:
        payload["tools"] = tools
    res = requests.post(
        f"{base_url.rstrip('/')}/chat/completions", json=payload,
        headers=({"Authorization": f"Bearer {key}"} if key else {}), timeout=180,
    )
    res.raise_for_status()
    msg = res.json()["choices"][0]["message"]
    tool_calls = []
    for tc in msg.get("tool_calls") or []:
        args = tc["function"].get("arguments")
        if isinstance(args, str):
            try:
                args = json.loads(args or "{}")
            except json.JSONDecodeError:
                args = {}
        tool_calls.append({
            "id": tc.get("id") or f"call_{len(tool_calls)}",
            "name": tc["function"]["name"], "arguments": args or {},
        })
    return {"content": msg.get("content") or "", "tool_calls": tool_calls}


def _chat_openai(provider, model, messages, tools):
    if provider == "custom_openai":
        profile = _active_custom_profile_for_model(model)
        if profile:
            return _chat_openai_endpoint(
                profile["base_url"], profile["api_key"], model, messages, tools
            )
    return _chat_openai_endpoint(
        PROVIDERS[provider]["base_url"], _api_key(provider), model, messages, tools
    )


def _chat_custom_profile(profile_id, model, messages, tools):
    data = _read_custom_profiles()
    profile = next((
        item for item in data.get("profiles", [])
        if isinstance(item, dict) and item.get("id") == profile_id
    ), None)
    if not profile or not profile.get("base_url") or not profile.get("api_key"):
        raise RuntimeError("Profil Custom AI tidak ditemukan atau kredensialnya belum lengkap.")
    available = profile.get("models") if isinstance(profile.get("models"), list) else []
    if profile.get("verification_status") != "valid" or profile.get("model") != model or model not in available:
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
    return _chat_openai_endpoint(
        profile["base_url"], profile["api_key"], model, messages, tools
    )


def _chat_anthropic(model, messages, tools):
    key = _api_key("anthropic")
    system, wire = _to_anthropic(messages)
    payload = {"model": model, "max_tokens": 2048, "messages": wire}
    if system:
        payload["system"] = system
    if tools:
        payload["tools"] = [{
            "name": t["function"]["name"],
            "description": t["function"]["description"],
            "input_schema": t["function"]["parameters"],
        } for t in tools]
    res = requests.post(
        "https://api.anthropic.com/v1/messages", json=payload,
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


def _chat_gemini(model, messages, tools):
    key = _api_key("gemini")
    system, contents = _to_gemini(messages)
    payload = {"contents": contents}
    if system:
        payload["systemInstruction"] = {"parts": [{"text": system}]}
    if tools:
        payload["tools"] = [{"functionDeclarations": [{
            "name": t["function"]["name"],
            "description": t["function"]["description"],
            "parameters": t["function"]["parameters"],
        } for t in tools]}]
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    res = requests.post(url, json=payload, timeout=180)
    res.raise_for_status()
    parts = res.json()["candidates"][0].get("content", {}).get("parts", [])
    content, tool_calls = "", []
    for part in parts:
        if "text" in part:
            content += part["text"]
        elif "functionCall" in part:
            fc = part["functionCall"]
            tool_calls.append({"id": f"call_{len(tool_calls)}", "name": fc["name"], "arguments": fc.get("args") or {}})
    return {"content": content, "tool_calls": tool_calls}
