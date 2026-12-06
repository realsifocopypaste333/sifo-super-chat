# -*- coding: utf-8 -*-
"""Safe, offline-first compression for historical chat context."""
import math
import os
import re
import threading

_LOCK = threading.RLock()
_LINGUA = None
_LINGUA_UNAVAILABLE = False
_MODEL_NAME = "microsoft/llmlingua-2-bert-base-multilingual-cased-meetingbank"


def _safe_deduplicate(text):
    """Remove exact duplicate paragraphs only; preserve order and unique text."""
    paragraphs = re.split(r"\\n\\s*\\n", text)
    seen = set()
    output = []
    for paragraph in paragraphs:
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        key = paragraph.casefold()
        if key not in seen:
            seen.add(key)
            output.append(paragraph)
    return "\\n\\n".join(output).strip()


def _get_local_llmlingua():
    """Load LLMLingua-2 only from an existing local Hugging Face cache."""
    global _LINGUA, _LINGUA_UNAVAILABLE
    with _LOCK:
        if _LINGUA is not None:
            return _LINGUA
        if _LINGUA_UNAVAILABLE:
            return None
        old_hf = os.environ.get("HF_HUB_OFFLINE")
        old_transformers = os.environ.get("TRANSFORMERS_OFFLINE")
        try:
            from huggingface_hub import try_to_load_from_cache
            cached = try_to_load_from_cache(_MODEL_NAME, "config.json")
            if not isinstance(cached, str) or not os.path.isfile(cached):
                _LINGUA_UNAVAILABLE = True
                return None
            os.environ["HF_HUB_OFFLINE"] = "1"
            os.environ["TRANSFORMERS_OFFLINE"] = "1"
            from llmlingua import PromptCompressor
            _LINGUA = PromptCompressor(
                model_name=_MODEL_NAME, use_llmlingua2=True, device_map="cpu"
            )
            return _LINGUA
        except Exception:
            _LINGUA_UNAVAILABLE = True
            return None
        finally:
            if old_hf is None:
                os.environ.pop("HF_HUB_OFFLINE", None)
            else:
                os.environ["HF_HUB_OFFLINE"] = old_hf
            if old_transformers is None:
                os.environ.pop("TRANSFORMERS_OFFLINE", None)
            else:
                os.environ["TRANSFORMERS_OFFLINE"] = old_transformers


def _compress_text(text, mode):
    if not isinstance(text, str) or len(text) < 500:
        return text, "skipped_short"
    code_fence = chr(96) * 3
    unsafe_for_model = (
        code_fence in text
        or re.search(r"https?://|(?:sk-[A-Za-z0-9_-]{12,}|AIza[A-Za-z0-9_-]{20,})", text)
        or (text.lstrip().startswith(("{", "[")) and text.rstrip().endswith(("}", "]")))
    )
    safe = _safe_deduplicate(text)
    if mode != "llmlingua2" or unsafe_for_model:
        return safe, "safe_dedup" if safe != text else "unchanged"
    compressor = _get_local_llmlingua()
    if compressor is None:
        return safe, "llmlingua_unavailable_safe_fallback"
    try:
        result = compressor.compress_prompt(text, rate=0.65, force_tokens=["\\n", code_fence])
        compressed = result.get("compressed_prompt") if isinstance(result, dict) else None
        if not isinstance(compressed, str) or not compressed.strip():
            return safe, "llmlingua_rejected_safe_fallback"
        if len(compressed) >= len(text) or len(compressed) < max(160, int(len(text) * 0.35)):
            return safe, "llmlingua_rejected_safe_fallback"
        return compressed.strip(), "llmlingua2"
    except Exception:
        return safe, "llmlingua_error_safe_fallback"


def compress_chat_messages(messages):
    """Compress only old plain-text turns; protect system/current/tool content."""
    mode = os.environ.get("SIFO_PROMPT_COMPRESSION", "safe").strip().lower()
    if mode in {"0", "off", "false", "disabled", "none"}:
        return [dict(m) for m in messages], {
            "enabled": False, "mode": "off", "messages_compressed": 0,
            "estimated_tokens_before": 0, "estimated_tokens_after": 0,
        }
    copied = [dict(m) for m in messages]
    newest_user = next(
        (i for i in range(len(copied) - 1, -1, -1) if copied[i].get("role") == "user"),
        -1,
    )
    before = after = changed = 0
    methods = set()
    for index, message in enumerate(copied):
        role, text = message.get("role"), message.get("content")
        protected = (
            role in {"system", "tool"} or index == newest_user
            or role not in {"user", "assistant"} or not isinstance(text, str)
            or bool(message.get("tool_calls"))
        )
        if protected:
            continue
        before += math.ceil(len(text) / 4)
        compressed, method = _compress_text(text, mode)
        after += math.ceil(len(compressed) / 4)
        methods.add(method)
        if compressed != text:
            message["content"] = compressed
            changed += 1
    return copied, {
        "enabled": True, "mode": mode, "messages_compressed": changed,
        "estimated_tokens_before": before, "estimated_tokens_after": after,
        "estimated_tokens_saved": max(0, before - after),
        "methods": sorted(methods),
    }
