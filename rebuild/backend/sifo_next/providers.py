"""Small, explicit provider layer for SIFO Next.

No provider credentials are read from Git-tracked files. Configure through environment
variables or pass a ProviderConfig object from a protected runtime configuration store.
"""
from __future__ import annotations

import json
import math
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote, urlsplit


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_PROVIDER_OPENER = urllib.request.build_opener(_NoRedirect)


class ProviderError(RuntimeError):
    """Safe provider failure; never includes request headers or credential-bearing URLs."""

    def __init__(self, provider: str, operation: str, message: str, status: int | None = None):
        self.provider = provider
        self.operation = operation
        self.status = status
        suffix = f" (HTTP {status})" if status is not None else ""
        super().__init__(f"{provider} {operation} failed{suffix}: {message}")


@dataclass(frozen=True)
class ProviderConfig:
    provider_id: str
    base_url: str
    api_key: str = ""
    timeout: float = 90.0
    protocol: str = "auto"

    def __post_init__(self):
        if not isinstance(self.provider_id, str) or not self.provider_id or len(self.provider_id) > 80:
            raise ValueError("Provider ID tidak valid.")
        if any(not (ch.isalnum() or ch in "_.-") for ch in self.provider_id):
            raise ValueError("Provider ID hanya boleh berisi huruf, angka, titik, garis bawah, dan tanda hubung.")
        if not isinstance(self.base_url, str) or len(self.base_url) > 1000:
            raise ValueError("Base URL provider tidak valid.")
        parsed = urlsplit(self.base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Base URL provider harus berupa URL HTTP(S) yang valid.")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("Base URL tidak boleh memuat kredensial, query, atau fragment.")
        try:
            parsed.port
        except ValueError:
            raise ValueError("Port pada Base URL provider tidak valid.") from None
        if not isinstance(self.timeout, (int, float)) or not math.isfinite(self.timeout) or self.timeout <= 0 or self.timeout > 3600:
            raise ValueError("Timeout provider harus antara 0 dan 3600 detik.")
        if not isinstance(self.api_key, str) or len(self.api_key) > 10000:
            raise ValueError("API key provider tidak valid.")
        if self.protocol not in {"auto", "ollama", "openai", "anthropic", "gemini"}:
            raise ValueError("Protocol provider harus auto, ollama, openai, anthropic, atau gemini.")

    @classmethod
    def from_environment(cls) -> "ProviderConfig":
        provider = os.getenv("SIFO_NEXT_PROVIDER", "ollama").strip().lower()
        if provider == "ollama":
            return cls("ollama", os.getenv("SIFO_NEXT_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/"))
        if provider in {"openai", "custom_openai"}:
            base = os.getenv("SIFO_NEXT_OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
            key = os.getenv("SIFO_NEXT_OPENAI_API_KEY", "")
            return cls(provider, base, key)
        if provider == "anthropic":
            return cls(provider, os.getenv("SIFO_NEXT_ANTHROPIC_BASE_URL", "https://api.anthropic.com/v1").rstrip("/"),
                       os.getenv("SIFO_NEXT_ANTHROPIC_API_KEY", ""))
        if provider == "gemini":
            return cls(provider, os.getenv("SIFO_NEXT_GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta").rstrip("/"),
                       os.getenv("SIFO_NEXT_GEMINI_API_KEY", ""))
        raise ValueError(f"Unsupported SIFO_NEXT_PROVIDER: {provider}")


def _request_json(url: str, payload: dict[str, Any] | None = None, *,
                  headers: dict[str, str] | None = None, timeout: float = 90.0,
                  method: str | None = None, provider: str, operation: str) -> dict[str, Any]:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    request_headers = {"Accept": "application/json", **(headers or {})}
    if body is not None:
        request_headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=request_headers, method=method)
    try:
        with _PROVIDER_OPENER.open(req, timeout=timeout) as response:
            raw = response.read(20_000_001)
            if len(raw) > 20_000_000:
                raise ProviderError(provider, operation, "provider response exceeded 20 MB")
    except urllib.error.HTTPError as exc:
        # Do not echo provider response bodies: they can contain sensitive request details.
        raise ProviderError(provider, operation, "provider rejected the request", exc.code) from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", None)
        safe_reason = type(reason).__name__ if reason is not None else type(exc).__name__
        raise ProviderError(provider, operation, f"connection error ({safe_reason})") from None
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ProviderError(provider, operation, "provider returned invalid JSON") from None
    if not isinstance(data, dict):
        raise ProviderError(provider, operation, "provider returned an unexpected JSON shape")
    return data


class OllamaAdapter:
    def __init__(self, config: ProviderConfig):
        self.config = config

    def health(self) -> dict[str, Any]:
        data = _request_json(self.config.base_url + "/api/version", provider="ollama",
                             operation="health", timeout=self.config.timeout)
        return {"online": True, "version": data.get("version")}

    def list_models(self) -> list[dict[str, Any]]:
        data = _request_json(self.config.base_url + "/api/tags", provider="ollama",
                             operation="list models", timeout=self.config.timeout)
        models = data.get("models", [])
        if not isinstance(models, list):
            raise ProviderError("ollama", "list models", "invalid model catalogue")
        return [m for m in models if isinstance(m, dict) and isinstance(m.get("name"), str)]

    def chat(self, model: str, messages: list[dict[str, str]]) -> str:
        if not model.strip():
            raise ValueError("Model wajib dipilih.")
        data = _request_json(
            self.config.base_url + "/api/chat",
            {"model": model, "messages": messages, "stream": False},
            provider="ollama", operation="chat", timeout=self.config.timeout,
        )
        content = data.get("message", {}).get("content") if isinstance(data.get("message"), dict) else None
        if not isinstance(content, str) or not content.strip():
            raise ProviderError("ollama", "chat", "model returned an empty response")
        return content


class OpenAICompatibleAdapter:
    def __init__(self, config: ProviderConfig):
        self.config = config

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.config.api_key}"} if self.config.api_key else {}

    def list_models(self) -> list[dict[str, Any]]:
        data = _request_json(self.config.base_url + "/models", headers=self._headers(),
                             provider=self.config.provider_id, operation="list models",
                             timeout=self.config.timeout)
        models = data.get("data", [])
        if not isinstance(models, list):
            raise ProviderError(self.config.provider_id, "list models", "invalid model catalogue")
        return [m for m in models if isinstance(m, dict) and isinstance(m.get("id"), str)]

    def chat(self, model: str, messages: list[dict[str, str]]) -> str:
        if not model.strip():
            raise ValueError("Model wajib dipilih.")
        data = _request_json(
            self.config.base_url + "/chat/completions",
            {"model": model, "messages": messages},
            headers=self._headers(), provider=self.config.provider_id,
            operation="chat", timeout=self.config.timeout,
        )
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            content = None
        if not isinstance(content, str) or not content.strip():
            raise ProviderError(self.config.provider_id, "chat", "model returned an empty response")
        return content


class AnthropicAdapter:
    def __init__(self, config: ProviderConfig):
        self.config = config
        self.base_url = config.base_url.rstrip("/")

    def _headers(self):
        return {"x-api-key": self.config.api_key, "anthropic-version": "2023-06-01"}

    def list_models(self):
        data = _request_json(self.base_url + "/models", headers=self._headers(),
                             provider="anthropic", operation="list models",
                             timeout=self.config.timeout)
        models = data.get("data", [])
        if not isinstance(models, list):
            raise ProviderError("anthropic", "list models", "invalid model catalogue")
        return [{"id": item.get("id"), "name": item.get("display_name") or item.get("id")}
                for item in models if isinstance(item, dict) and isinstance(item.get("id"), str)]

    def chat(self, model, messages):
        system = "\n".join(x["content"] for x in messages if x.get("role") == "system")
        conversation = [{"role": x["role"], "content": x["content"]}
                        for x in messages if x.get("role") in {"user", "assistant"}]
        data = _request_json(self.base_url + "/messages", {
            "model": model, "max_tokens": 4096, "messages": conversation,
            **({"system": system} if system else {}),
        }, headers=self._headers(), provider="anthropic", operation="chat",
           timeout=self.config.timeout)
        blocks = data.get("content", [])
        answer = "\n".join(x.get("text", "") for x in blocks
                            if isinstance(x, dict) and x.get("type") == "text")
        if not answer.strip():
            raise ProviderError("anthropic", "chat", "model returned an empty response")
        return answer


class GeminiAdapter:
    def __init__(self, config: ProviderConfig):
        self.config = config
        self.base_url = config.base_url.rstrip("/")

    def _headers(self):
        return {"x-goog-api-key": self.config.api_key}

    def list_models(self):
        data = _request_json(self.base_url + "/models", headers=self._headers(),
                             provider="gemini", operation="list models",
                             timeout=self.config.timeout)
        models = data.get("models", [])
        if not isinstance(models, list):
            raise ProviderError("gemini", "list models", "invalid model catalogue")
        return [{"id": item.get("name", "").removeprefix("models/"),
                 "name": item.get("displayName") or item.get("name")}
                for item in models if isinstance(item, dict)
                and isinstance(item.get("name"), str)
                and "generateContent" in item.get("supportedGenerationMethods", [])]

    def chat(self, model, messages):
        system = "\n".join(x["content"] for x in messages if x.get("role") == "system")
        contents = []
        for item in messages:
            role = item.get("role")
            if role not in {"user", "assistant"}:
                continue
            contents.append({"role": "model" if role == "assistant" else "user",
                             "parts": [{"text": item.get("content", "")}]})
        payload = {"contents": contents}
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}
        data = _request_json(self.base_url + "/models/" + quote(model, safe="") + ":generateContent",
                             payload, headers=self._headers(), provider="gemini",
                             operation="chat", timeout=self.config.timeout)
        try:
            answer = "\n".join(x.get("text", "") for x in
                                 data["candidates"][0]["content"]["parts"])
        except (KeyError, IndexError, TypeError):
            answer = ""
        if not answer.strip():
            raise ProviderError("gemini", "chat", "model returned an empty response")
        return answer


class ProviderRegistry:
    def __init__(self, config: ProviderConfig | None = None):
        self.config = config or ProviderConfig.from_environment()
        if self.config.timeout <= 0:
            raise ValueError("Provider timeout must be positive.")
        if self.config.provider_id == "ollama" or self.config.protocol == "ollama":
            self.adapter = OllamaAdapter(self.config)
        elif self.config.provider_id == "anthropic" or self.config.protocol == "anthropic":
            self.adapter = AnthropicAdapter(self.config)
        elif self.config.provider_id == "gemini" or self.config.protocol == "gemini":
            self.adapter = GeminiAdapter(self.config)
        else:
            self.adapter = OpenAICompatibleAdapter(self.config)

    def list_models(self) -> list[dict[str, Any]]:
        return self.adapter.list_models()

    def chat(self, model: str, messages: list[dict[str, str]]) -> str:
        if not isinstance(messages, list) or not messages:
            raise ValueError("Minimal satu pesan diperlukan.")
        return self.adapter.chat(model, messages)


class ProviderRouter:
    """Routes explicit provider::model identifiers across independent adapters."""

    def __init__(self, configs: list[ProviderConfig]):
        self._adapters: dict[str, Any] = {}
        for config in configs:
            if config.provider_id in self._adapters:
                raise ValueError(f"Duplicate provider id: {config.provider_id}")
            if config.timeout <= 0:
                raise ValueError("Provider timeout must be positive.")
            if config.provider_id == "ollama" or config.protocol == "ollama":
                adapter = OllamaAdapter(config)
            elif config.provider_id == "anthropic" or config.protocol == "anthropic":
                adapter = AnthropicAdapter(config)
            elif config.provider_id == "gemini" or config.protocol == "gemini":
                adapter = GeminiAdapter(config)
            else:
                # Any explicitly configured ID can represent a local or remote
                # OpenAI-compatible server (LM Studio, vLLM, llama.cpp, LiteLLM, etc.).
                adapter = OpenAICompatibleAdapter(config)
            self._adapters[config.provider_id] = adapter

    def providers(self) -> list[str]:
        return sorted(self._adapters)

    def list_models(self, provider_id: str) -> list[dict[str, Any]]:
        try:
            return self._adapters[provider_id].list_models()
        except KeyError:
            raise LookupError(f"Provider tidak dikonfigurasi: {provider_id}") from None

    def chat(self, provider_model: str, messages: list[dict[str, str]]) -> str:
        if not isinstance(provider_model, str) or "::" not in provider_model:
            raise ValueError("Model harus menggunakan format provider::model.")
        provider_id, model = provider_model.split("::", 1)
        if not model.strip():
            raise ValueError("Nama model kosong.")
        try:
            adapter = self._adapters[provider_id]
        except KeyError:
            raise LookupError(f"Provider tidak dikonfigurasi: {provider_id}") from None
        if not isinstance(messages, list) or not messages:
            raise ValueError("Minimal satu pesan diperlukan.")
        return adapter.chat(model, messages)
