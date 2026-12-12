# -*- coding: utf-8 -*-
"""Safe Ollama model management API helpers for SIFO.

Only talks to the configured Ollama HTTP endpoint. It never executes shell
commands and accepts only validated model identifiers.
"""
import json
import os
import re
import threading
import time

import requests

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}$")
_LOCK = threading.RLock()
_PULL = {"running": False, "model": None, "status": "idle", "completed": 0,
         "total": 0, "error": None, "started_at": None, "finished_at": None}


def _validate_model(model):
    if not isinstance(model, str) or not MODEL_RE.fullmatch(model):
        raise ValueError("Nama model tidak valid.")
    return model


def ollama_health():
    try:
        response = requests.get(f"{OLLAMA_URL}/api/version", timeout=4)
        response.raise_for_status()
        return {"online": True, "version": response.json().get("version")}
    except requests.RequestException as exc:
        return {"online": False, "error": str(exc)}


def list_models():
    response = requests.get(f"{OLLAMA_URL}/api/tags", timeout=10)
    response.raise_for_status()
    return response.json().get("models", [])


def running_models():
    response = requests.get(f"{OLLAMA_URL}/api/ps", timeout=8)
    response.raise_for_status()
    return response.json().get("models", [])


def _model_names_match(actual, expected):
    """Match Ollama's canonical model tag without confusing different revisions."""
    actual = str(actual or "").strip().casefold()
    expected = str(expected or "").strip().casefold()
    if not actual or not expected:
        return False
    if actual == expected:
        return True
    # Ollama may omit the implicit :latest tag in an API response.
    return actual.removesuffix(":latest") == expected.removesuffix(":latest")


def gpu_acceleration_active(status):
    """True only when Ollama reports this model has allocated non-zero GPU VRAM.

    A partial GPU/CPU layer split is valid acceleration; requiring every model
    byte to reside in VRAM incorrectly blocks systems with smaller GPUs.
    """
    if not isinstance(status, dict):
        return False
    selected = status.get("selected")
    if not isinstance(selected, dict):
        selected = status
    if selected.get("gpu_active") is not None:
        return bool(selected.get("gpu_active"))
    if selected.get("full_gpu"):
        return True
    try:
        return float(selected.get("gpu_percent") or 0) > 0
    except (TypeError, ValueError):
        return False


def vulkan_status(model=None):
    """Report real Ollama model residency, including partial GPU offload."""
    try:
        running = running_models()
    except requests.RequestException as exc:
        return {
            "online": False, "loaded": False, "gpu_active": False,
            "full_gpu": False, "partial_gpu": False,
            "error": str(exc), "models": [],
        }
    items = []
    for entry in running:
        name = entry.get("name") or entry.get("model") or ""
        size = int(entry.get("size") or 0)
        size_vram = int(entry.get("size_vram") or 0)
        percent = round((size_vram / size) * 100) if size > 0 else 0
        gpu_percent = min(100, max(0, percent))
        full_gpu = size > 0 and size_vram >= size
        gpu_active = size_vram > 0
        items.append({
            "name": name,
            "size": size,
            "size_vram": size_vram,
            "gpu_percent": gpu_percent,
            "gpu_active": gpu_active,
            "full_gpu": full_gpu,
            "partial_gpu": gpu_active and not full_gpu,
        })
    selected = next(
        (item for item in items if model and _model_names_match(item["name"], model)),
        None,
    )
    if selected is None and not model and items:
        selected = items[0]
    return {
        "online": True,
        "backend": "vulkan-required",
        "model": model,
        "loaded": selected is not None,
        "gpu_active": bool(selected and selected["gpu_active"]),
        "full_gpu": bool(selected and selected["full_gpu"]),
        "partial_gpu": bool(selected and selected["partial_gpu"]),
        "gpu_percent": selected["gpu_percent"] if selected else 0,
        "selected": selected,
        "models": items,
    }


def show_model(model):
    model = _validate_model(model)
    response = requests.post(f"{OLLAMA_URL}/api/show", json={"model": model}, timeout=15)
    response.raise_for_status()
    return response.json()


def pull_status():
    with _LOCK:
        return dict(_PULL)


def _pull_worker(model):
    global _PULL
    try:
        with requests.post(
            f"{OLLAMA_URL}/api/pull",
            json={"model": model, "stream": True},
            stream=True,
            timeout=(10, 3600),
        ) as response:
            response.raise_for_status()
            for raw in response.iter_lines(decode_unicode=True):
                if not raw:
                    continue
                event = json.loads(raw)
                with _LOCK:
                    _PULL["status"] = str(event.get("status", "downloading"))
                    _PULL["completed"] = int(event.get("completed") or _PULL["completed"])
                    _PULL["total"] = int(event.get("total") or _PULL["total"])
                if event.get("error"):
                    raise RuntimeError(str(event["error"]))
        with _LOCK:
            _PULL["running"] = False
            _PULL["status"] = "success"
            _PULL["finished_at"] = time.time()
    except Exception as exc:
        with _LOCK:
            _PULL["running"] = False
            _PULL["status"] = "error"
            _PULL["error"] = str(exc)
            _PULL["finished_at"] = time.time()


def start_pull(model):
    model = _validate_model(model)
    with _LOCK:
        if _PULL["running"]:
            raise RuntimeError("Unduhan model lain sedang berjalan.")
        _PULL.update({"running": True, "model": model, "status": "starting",
                      "completed": 0, "total": 0, "error": None,
                      "started_at": time.time(), "finished_at": None})
    thread = threading.Thread(target=_pull_worker, args=(model,), daemon=True,
                              name="sifo-ollama-pull")
    thread.start()
    return pull_status()


def delete_model(model):
    model = _validate_model(model)
    response = requests.request(
        "DELETE", f"{OLLAMA_URL}/api/delete", json={"model": model}, timeout=30
    )
    response.raise_for_status()
    return {"deleted": model}


def model_summary():
    health = ollama_health()
    if not health["online"]:
        return {"ollama": health, "models": [], "running": [], "pull": pull_status()}
    try:
        models = list_models()
        running = running_models()
    except requests.RequestException as exc:
        return {"ollama": {"online": False, "error": str(exc)},
                "models": [], "running": [], "pull": pull_status()}
    return {
        "ollama": health, "models": models, "running": running,
        "gpu": vulkan_status(), "pull": pull_status(),
    }
