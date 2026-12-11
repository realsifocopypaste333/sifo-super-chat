# -*- coding: utf-8 -*-
"""Lossless, chapter-aware article packing for long SIFO chat responses.

LZMA/XZ is used as a storage codec (similar in spirit to 7-Zip). Chunks are
independent so a damaged or missing chunk does not make the whole article
unreadable. The original Markdown is reconstructed byte-for-byte after UTF-8
decoding; this codec does not summarize or discard text.
"""
import hashlib
import json
import lzma
import re

_CODEC = "xz-lzma2"
_DEFAULT_CHUNK_CHARS = 24000
_HEADING_RE = re.compile(r"(?m)^#{1,6}\s+(.+?)\s*$")


def _split_losslessly(text, max_chars=_DEFAULT_CHUNK_CHARS):
    """Split on paragraph boundaries where possible without changing a byte."""
    text = str(text or "")
    if not text:
        return []
    if not isinstance(max_chars, int) or max_chars < 256:
        raise ValueError("Batas chunk artikel minimal 256 karakter.")
    chunks = []
    start = 0
    length = len(text)
    while start < length:
        end = min(length, start + max_chars)
        if end < length:
            boundary = text.rfind("\n\n", start + max_chars // 2, end)
            if boundary > start:
                end = boundary + 2
            else:
                newline = text.rfind("\n", start + max_chars // 2, end)
                if newline > start:
                    end = newline + 1
        if end <= start:
            end = min(length, start + max_chars)
        chunks.append(text[start:end])
        start = end
    return chunks


def pack_article(text, max_chars=_DEFAULT_CHUNK_CHARS, preset=3):
    """Return ordered independently compressed chunks and integrity metadata."""
    source = str(text or "")
    chunks = []
    current_heading = "Artikel"
    for index, part in enumerate(_split_losslessly(source, max_chars)):
        headings = _HEADING_RE.findall(part)
        if headings:
            current_heading = headings[-1].strip()[:240] or current_heading
        raw = part.encode("utf-8")
        compressed = lzma.compress(raw, format=lzma.FORMAT_XZ, preset=preset)
        chunks.append({
            "sequence": index,
            "heading": current_heading,
            "codec": _CODEC,
            "raw_size": len(raw),
            "compressed": compressed,
            "sha256": hashlib.sha256(raw).hexdigest(),
        })
    raw_source = source.encode("utf-8")
    return {
        "codec": _CODEC,
        "raw_size": len(raw_source),
        "compressed_size": sum(len(item["compressed"]) for item in chunks),
        "sha256": hashlib.sha256(raw_source).hexdigest(),
        "chunk_count": len(chunks),
        "chunks": chunks,
    }


def unpack_article(chunks, expected_sha256=None):
    """Reconstruct and verify an article from ordered packed chunks."""
    ordered = sorted(chunks, key=lambda item: int(item["sequence"]))
    parts = []
    for expected_sequence, item in enumerate(ordered):
        if int(item["sequence"]) != expected_sequence:
            raise ValueError("Urutan chunk artikel tidak lengkap.")
        if item.get("codec") != _CODEC:
            raise ValueError("Codec artikel tidak didukung.")
        raw = lzma.decompress(item["compressed"], format=lzma.FORMAT_XZ)
        if len(raw) != int(item["raw_size"]):
            raise ValueError("Ukuran chunk artikel tidak cocok.")
        if hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError("Integritas chunk artikel gagal diverifikasi.")
        parts.append(raw)
    result = b"".join(parts)
    if expected_sha256 and hashlib.sha256(result).hexdigest() != expected_sha256:
        raise ValueError("Integritas artikel gagal diverifikasi.")
    return result.decode("utf-8")


def pack_job_payload(payload):
    """Compact JSON job state for durable background-job recovery."""
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return lzma.compress(raw, format=lzma.FORMAT_XZ, preset=1)


def unpack_job_payload(blob):
    raw = lzma.decompress(blob, format=lzma.FORMAT_XZ)
    value = json.loads(raw.decode("utf-8"))
    if not isinstance(value, dict):
        raise ValueError("Payload pekerjaan artikel tidak valid.")
    return value
