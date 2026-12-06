"""Small, explicit provider layer for SIFO Next.

No provider credentials are read from Git-tracked files. Configure through environment
variables or pass a ProviderConfig object from a protected runtime configuration store.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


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

    @classmethod
    def from_environment(cls) -> "ProviderConfig":
        provider = os.getenv("SIFO_NEXT_PROVIDER", "ollama").strip().lower()
        if provider == "ollama":
            return cls("ollama", os.getenv("SIFO_NEXT_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/"))
        if provider in {"openai", "custom_openai"}:
            base = os.getenv("SIFO_NEXT_OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
            key = os.getenv("SIFO_NEXT_OPENAI_API_KEY", "")
            return cls(provider, base, key)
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
        with urllib.request.urlopen(req, timeout=timeout) as response:
            raw = response.read()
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


class ProviderRegistry:
    def __init__(self, config: ProviderConfig | None = None):
        self.config = config or ProviderConfig.from_environment()
        if self.config.timeout <= 0:
            raise ValueError("Provider timeout must be positive.")
        if self.config.provider_id == "ollama":
            self.adapter = OllamaAdapter(self.config)
        elif self.config.provider_id in {"openai", "custom_openai"}:
            self.adapter = OpenAICompatibleAdapter(self.config)
        else:
            raise ValueError(f"Unsupported provider: {self.config.provider_id}")

    def list_models(self) -> list[dict[str, Any]]:
        return self.adapter.list_models()

    def chat(self, model: str, messages: list[dict[str, str]]) -> str:
        if not isinstance(messages, list) or not messages:
            raise ValueError("Minimal satu pesan diperlukan.")
        return self.adapter.chat(model, messages)
