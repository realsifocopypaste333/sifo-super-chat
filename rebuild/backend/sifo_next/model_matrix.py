"""Ollama model lifecycle API. GPU residency is read from Ollama /api/ps, never guessed."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}$")
_URL = os.getenv("SIFO_NEXT_OLLAMA_URL", os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")).rstrip("/")
_LOCK = threading.RLock()
_PULL = {"running": False, "model": None, "status": "idle", "completed": 0,
         "total": 0, "error": None, "updated_at": None}


def _base_url():
    raw = os.getenv("SIFO_NEXT_PROVIDERS_JSON", "").strip()
    if raw:
        try:
            items = json.loads(raw)
        except json.JSONDecodeError:
            items = []
        if isinstance(items, list):
            for item in items:
                if isinstance(item, dict) and (
                    item.get("id") == "ollama" or item.get("protocol") == "ollama"
                ):
                    candidate = item.get("base_url")
                    if isinstance(candidate, str) and candidate.startswith(("http://", "https://")):
                        return candidate.rstrip("/")
    return _URL


def _model(value):
    if not isinstance(value, str) or not MODEL_RE.fullmatch(value):
        raise ValueError("Nama model tidak valid.")
    return value


def _json(path: str, payload: dict | None = None, method: str | None = None,
          timeout: float = 20) -> dict[str, Any]:
    body = json.dumps(payload).encode() if payload is not None else None
    headers = {"Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(_base_url() + path, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            value = json.loads(res.read().decode())
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Ollama HTTP {exc.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise RuntimeError("Ollama tidak dapat dihubungi.") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RuntimeError("Respons Ollama bukan JSON valid.") from None
    if not isinstance(value, dict):
        raise RuntimeError("Respons Ollama memiliki format tidak valid.")
    return value


def _parse_vulkan_summary(text: str, source: str, captured_at=None):
    text = text[:200000]
    blocks = re.split(r"(?m)^\s*GPU\d+:\s*$", text)
    if len(blocks) == 1 and "deviceName" in text:
        blocks = [text]
    keys = ("deviceName", "deviceType", "driverName", "driverInfo", "apiVersion")
    devices = []
    for block in blocks[1:] if len(blocks) > 1 else blocks:
        item = {}
        for key in keys:
            match = re.search(r"(?m)^\s*" + key + r"\s*=\s*(.+?)\s*$", block)
            if match:
                item[key] = match.group(1).strip().strip('"')
        if item.get("deviceName"):
            devices.append(item)
    return {
        "available": bool(devices), "loader_verified": bool(devices),
        "devices": devices, "source": source, "captured_at": captured_at,
        "note": "Vulkan loader/device terlihat. Ini tidak membuktikan Ollama sedang memakai backend Vulkan.",
    }


def vulkan_probe():
    snapshot = Path(os.getenv("SIFO_NEXT_VULKAN_SUMMARY_FILE", "/var/lib/sifo-next/vulkan-summary.txt"))
    try:
        if snapshot.is_file():
            stat = snapshot.stat()
            return _parse_vulkan_summary(
                snapshot.read_text(encoding="utf-8", errors="replace"),
                "host-snapshot", int(stat.st_mtime),
            )
    except OSError:
        pass
    executable = shutil.which("vulkaninfo")
    if not executable:
        return {"available": False, "loader_verified": False, "reason": "vulkaninfo dan host snapshot tidak ditemukan", "devices": []}
    try:
        result = subprocess.run([executable, "--summary"], capture_output=True, text=True,
                                timeout=8, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"available": False, "loader_verified": False, "reason": type(exc).__name__, "devices": []}
    if result.returncode != 0:
        return {"available": False, "loader_verified": False, "reason": "vulkaninfo gagal", "devices": []}
    return _parse_vulkan_summary(result.stdout, "local-execution")

def summary():
    try:
        version = _json("/api/version", timeout=4).get("version")
        models = _json("/api/tags").get("models", [])
        running = _json("/api/ps").get("models", [])
        if not isinstance(models, list) or not isinstance(running, list):
            raise RuntimeError("Katalog model Ollama tidak valid.")
        residency = []
        for item in running:
            size, vram = int(item.get("size") or 0), int(item.get("size_vram") or 0)
            residency.append({
                "name": item.get("name") or item.get("model"),
                "size": size, "size_vram": vram,
                "gpu_percent": round(vram * 100 / size) if size else None,
                "full_gpu": bool(size and vram >= size),
            })
        health = {"online": True, "version": version}
    except Exception as exc:
        health, models, running, residency = {"online": False, "error": str(exc)}, [], [], []
    with _LOCK:
        pull = dict(_PULL)
    return {"ollama": health, "models": models, "running": running,
            "gpu_residency": residency, "pull": pull,
            "vulkan": vulkan_probe(),
            "gpu_note": "GPU residency berasal dari size_vram pada /api/ps. Vulkan probe hanya memeriksa loader/device; bukan bukti backend Ollama."}


def _pull_worker(model):
    try:
        req = urllib.request.Request(
            _base_url() + "/api/pull",
            data=json.dumps({"model": model, "stream": True}).encode(),
            headers={"Content-Type": "application/json"}, method="POST",
        )
        with urllib.request.urlopen(req, timeout=3600) as response:
            for raw in response:
                if not raw.strip():
                    continue
                event = json.loads(raw.decode())
                with _LOCK:
                    _PULL["status"] = str(event.get("status", "downloading"))
                    _PULL["completed"] = int(event.get("completed") or _PULL["completed"])
                    _PULL["total"] = int(event.get("total") or _PULL["total"])
                    _PULL["updated_at"] = time.time()
                if event.get("error"):
                    raise RuntimeError("Ollama melaporkan kegagalan download.")
        with _LOCK:
            _PULL.update(running=False, status="success", updated_at=time.time())
    except Exception as exc:
        with _LOCK:
            _PULL.update(running=False, status="error", error=str(exc), updated_at=time.time())


def pull(model):
    model = _model(model)
    with _LOCK:
        if _PULL["running"]:
            raise RuntimeError("Download model lain sedang berjalan.")
        _PULL.update(running=True, model=model, status="starting", completed=0,
                     total=0, error=None, updated_at=time.time())
    threading.Thread(target=_pull_worker, args=(model,), daemon=True,
                     name="sifo-next-model-pull").start()
    with _LOCK:
        return dict(_PULL)


def delete(model):
    model = _model(model)
    _json("/api/delete", {"model": model}, method="DELETE", timeout=60)
    return {"deleted": model}


def show(model):
    return _json("/api/show", {"model": _model(model)}, method="POST", timeout=30)
