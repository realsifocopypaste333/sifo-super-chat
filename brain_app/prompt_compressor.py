# -*- coding: utf-8 -*-
"""Vulkan-only, extractive compression for historical SIFO chat context.

The model is used only to choose sentence IDs. The returned context is rebuilt
from byte-for-byte original sentences; the compressor never paraphrases.
If Ollama cannot prove full GPU residency, the original messages are kept.
"""
import json
import math
import os
import re

from . import ollama_manager
from .providers import (
    OllamaRequestCancelled,
    _ollama_post_json,
    force_ollama_vulkan,
    konfig_aktif,
    ollama_model_target,
    provider_uses_local_ollama,
)

_MODE_OFF = {"0", "off", "false", "disabled", "none"}
_EMBED_ONLY = ("embed", "embedding", "bge-", "nomic-embed", "jina-embeddings")
_MODEL_PREFERENCE = (
    "lfm3-fast:latest",
    "lfm3-nothink:latest",
    "lfm3:latest",
)


def _model_is_text_generator(name):
    lowered = str(name or "").lower()
    return bool(lowered) and not any(marker in lowered for marker in _EMBED_ONLY)


def _choose_vulkan_model():
    """Prefer the selected local chat model; otherwise use an installed local LLM."""
    provider, selected_model = konfig_aktif()
    if provider_uses_local_ollama(provider):
        target = ollama_model_target(provider, selected_model)
        if target and _model_is_text_generator(target):
            return target

    try:
        installed = [
            item.get("name") or item.get("model") or ""
            for item in ollama_manager.list_models()
        ]
    except Exception:
        return None

    available = set(installed)
    for preferred in _MODEL_PREFERENCE:
        if preferred in available:
            return preferred
    return next((name for name in installed if _model_is_text_generator(name)), None)


def _is_plain_prose(text):
    """Only compress plain prose; code, numbers, paths, URLs and structured text stay intact."""
    if not isinstance(text, str) or len(text) < 900:
        return False
    if chr(96) in text or any(marker in text for marker in ("http://", "https://", "[", "]", "{", "}", "<", ">")):
        return False
    if re.search(r"\d", text):
        return False
    if re.search(r"(?i)\b(?:sk-[A-Za-z0-9_-]{8,}|AIza[A-Za-z0-9_-]{16,}|Bearer\s+\S+)\b", text):
        return False
    if re.search(r"(?i)\b[\w./-]+\.(?:py|js|jsx|ts|tsx|json|ya?ml|toml|sh|md|sql|sqlite3?|conf)\b", text):
        return False
    if re.search(r"(?m)^\s*(?:#{1,6}\s|[-*+]\s|>\s|\d+[.)]\s)", text):
        return False
    if re.search(r"(?m)^\s*[A-Za-z_][A-Za-z0-9_]*\s*[:=]\s*\S+", text):
        return False
    if re.search(r"(?i)\b(?:traceback|exception|errno|http\s*4\d\d|http\s*5\d\d|segfault|stack trace)\b", text):
        return False
    return True


def _split_prose(text):
    """Return paragraph-preserving exact sentence strings, or None if ambiguous."""
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text.strip()) if part.strip()]
    if not paragraphs:
        return None
    result = []
    for paragraph_index, paragraph in enumerate(paragraphs):
        parts = [piece.strip() for piece in re.split(r"(?<=[.!?])\s+", paragraph) if piece.strip()]
        if len(parts) < 2:
            return None
        # Abbreviations and fragments make extraction ambiguous; protect the whole message.
        if any(len(piece) < 28 for piece in parts):
            return None
        result.extend((paragraph_index, sentence) for sentence in parts)
    return result if len(result) >= 6 else None


def _unchanged(messages, mode, reason, model=None, gpu=None):
    copied = [dict(message) for message in messages]
    return copied, {
        "enabled": mode != "off",
        "mode": mode,
        "engine": "ollama_vulkan_extractive",
        "backend": "Vulkan",
        "messages_compressed": 0,
        "estimated_tokens_before": 0,
        "estimated_tokens_after": 0,
        "estimated_tokens_saved": 0,
        "reason": reason,
        "model": model,
        "gpu_percent": (gpu or {}).get("gpu_percent", 0),
    }


def compress_chat_messages(messages, query=None):
    """Compress only old assistant prose using a fully-Vulkan-resident Ollama model."""
    raw_mode = os.environ.get("SIFO_PROMPT_COMPRESSION", "ollama_vulkan").strip().lower()
    if raw_mode in _MODE_OFF:
        return _unchanged(messages, "off", "disabled_by_configuration")

    mode = "ollama_vulkan"
    copied = [dict(message) for message in messages]
    newest_user = next(
        (index for index in range(len(copied) - 1, -1, -1)
         if copied[index].get("role") == "user"),
        -1,
    )

    candidates = {}
    entries = []
    for message_index, message in enumerate(copied):
        if message.get("role") != "assistant" or message.get("tool_calls"):
            continue
        content = message.get("content")
        if not _is_plain_prose(content):
            continue
        pieces = _split_prose(content)
        if not pieces:
            continue

        sentence_records = []
        forced = set()
        by_paragraph = {}
        for paragraph_index, sentence in pieces:
            entry_id = len(entries)
            entries.append({
                "id": entry_id,
                "message": message_index,
                "paragraph": paragraph_index,
                "sentence": sentence,
            })
            sentence_records.append(entry_id)
            by_paragraph.setdefault(paragraph_index, []).append(entry_id)

        # Preserve the start and end of every paragraph to protect framing and conclusions.
        for paragraph_ids in by_paragraph.values():
            forced.add(paragraph_ids[0])
            forced.add(paragraph_ids[-1])

        count = len(sentence_records)
        minimum = max(len(forced), math.ceil(count * 0.60))
        maximum = math.floor(count * 0.80)
        if minimum > maximum or minimum >= count:
            entries = [entry for entry in entries if entry["message"] != message_index]
            continue
        candidates[message_index] = {
            "ids": sentence_records,
            "minimum": minimum,
            "maximum": maximum,
            "forced": forced,
            "paragraphs": by_paragraph,
            "original": content,
        }

    if not candidates:
        return _unchanged(messages, mode, "no_safe_prose_candidates")

    if not force_ollama_vulkan():
        return _unchanged(messages, mode, "vulkan_requirement_not_enabled")

    model = _choose_vulkan_model()
    if not model:
        return _unchanged(messages, mode, "no_local_ollama_chat_model_available")

    selection_prompt = (
        "You are a selection-only context compressor. You MUST NOT summarize, rewrite, "
        "paraphrase, translate, infer, or invent anything. Every sentence has an integer ID. "
        "Return only a JSON object with one key named keep, whose value is an array of integer "
        "IDs copied from the input. Select about 60-80 percent of sentences FOR EACH message. "
        "Keep sentences that preserve user goals, decisions, constraints, causal links, "
        "important explanations, caveats, and conclusions. Do not keep redundant repetition. "
        "The application will rebuild the context exclusively from the exact original sentences. "
        "Do not output any text outside the JSON object.\n\n"
        "CURRENT USER REQUEST (relevance only):\n"
        + str(query or "")[:1200]
        + "\n\nSENTENCES:\n"
        + json.dumps(entries, ensure_ascii=False, separators=(",", ":"))
    )

    try:
        response = _ollama_post_json("/api/generate", {
            "model": model,
            "prompt": selection_prompt,
            "stream": False,
            "format": "json",
            "keep_alive": "10m",
            "options": {
                "temperature": 0,
                "num_predict": 256,
            },
        })
    except OllamaRequestCancelled:
        raise
    except Exception:
        return _unchanged(messages, mode, "vulkan_compressor_request_failed", model=model)

    gpu_status = ollama_manager.vulkan_status(model)
    gpu = gpu_status.get("selected") or {}
    if not gpu_status.get("full_gpu") or not gpu.get("full_gpu"):
        return _unchanged(
            messages, mode, "compressor_model_not_fully_resident_on_vulkan_gpu",
            model=model, gpu=gpu,
        )

    try:
        payload = json.loads(response.get("response") or "")
        raw_keep = payload.get("keep") if isinstance(payload, dict) else None
        if not isinstance(raw_keep, list):
            raise ValueError("missing keep array")
        if any(isinstance(value, bool) or not isinstance(value, int) for value in raw_keep):
            raise ValueError("non-integer sentence ID")
        if any(value < 0 or value >= len(entries) for value in raw_keep):
            raise ValueError("out-of-range sentence ID")
        keep = set(raw_keep)
    except (TypeError, ValueError, json.JSONDecodeError):
        return _unchanged(messages, mode, "invalid_selection_response", model=model, gpu=gpu)

    compressed_count = 0
    before_tokens = 0
    after_tokens = 0
    for message_index, spec in candidates.items():
        selected = keep.intersection(spec["ids"]) | spec["forced"]
        if not (spec["minimum"] <= len(selected) <= spec["maximum"]):
            return _unchanged(messages, mode, "selection_outside_safe_retention_range", model=model, gpu=gpu)

        kept_by_paragraph = {}
        for entry in entries:
            if entry["id"] in selected and entry["message"] == message_index:
                kept_by_paragraph.setdefault(entry["paragraph"], []).append(entry["sentence"])
        compressed_text = "\n\n".join(
            " ".join(kept_by_paragraph[index])
            for index in sorted(kept_by_paragraph)
        ).strip()

        original_length = len(spec["original"])
        ratio = len(compressed_text) / max(1, original_length)
        if not 0.60 <= ratio <= 0.85 or compressed_text == spec["original"]:
            return _unchanged(messages, mode, "content_retention_guard_rejected_result", model=model, gpu=gpu)

        before_tokens += math.ceil(original_length / 4)
        after_tokens += math.ceil(len(compressed_text) / 4)
        copied[message_index]["content"] = compressed_text
        compressed_count += 1

    if not compressed_count or after_tokens >= before_tokens:
        return _unchanged(messages, mode, "no_net_token_savings", model=model, gpu=gpu)

    return copied, {
        "enabled": True,
        "mode": mode,
        "engine": "ollama_vulkan_extractive",
        "backend": "Vulkan",
        "model": model,
        "gpu_percent": gpu.get("gpu_percent", 0),
        "messages_compressed": compressed_count,
        "estimated_tokens_before": before_tokens,
        "estimated_tokens_after": after_tokens,
        "estimated_tokens_saved": max(0, before_tokens - after_tokens),
        "retention_policy": "60-80% exact original sentences; paragraph starts and endings protected",
        "reason": "compressed",
    }
