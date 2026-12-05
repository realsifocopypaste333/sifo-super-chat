# -*- coding: utf-8 -*-
"""Search official Ollama Library and Hugging Face GGUF repositories."""
import re
from html.parser import HTMLParser
from urllib.parse import quote

import requests

_TIMEOUT = (5, 12)


class _OllamaSearchParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items = {}
        self._href = None
        self._text = []

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        href = dict(attrs).get("href", "")
        match = re.fullmatch(r"/library/([A-Za-z0-9][A-Za-z0-9._-]*)", href)
        if not match:
            match = re.fullmatch(r"/([A-Za-z0-9][A-Za-z0-9._-]*)/([A-Za-z0-9][A-Za-z0-9._-]*)", href)
        if match:
            self._href = "/".join(match.groups())
            self._text = []

    def handle_data(self, data):
        if self._href:
            self._text.append(data.strip())

    def handle_endtag(self, tag):
        if tag == "a" and self._href:
            name = self._href
            self.items[name] = {"name": name, "tag": name + ":latest",
                                "source": "ollama", "url": "https://ollama.com/library/" + name}
            self._href = None
            self._text = []


def search_ollama(query, limit=24):
    query = str(query or "").strip()[:100]
    if len(query) < 2:
        return []
    response = requests.get("https://ollama.com/search", params={"q": query},
                            headers={"User-Agent": "SIFO-Super-Chat/1.0"},
                            timeout=_TIMEOUT)
    response.raise_for_status()
    parser = _OllamaSearchParser()
    parser.feed(response.text)
    return list(parser.items.values())[:limit]


def search_huggingface(query, limit=24):
    query = str(query or "").strip()[:100]
    if len(query) < 2:
        return []
    response = requests.get(
        "https://huggingface.co/api/models",
        params={"search": query, "filter": "gguf", "sort": "downloads",
                "direction": "-1", "limit": min(max(int(limit), 1), 30), "expand[]": "siblings"},
        headers={"User-Agent": "SIFO-Super-Chat/1.0"},
        timeout=_TIMEOUT,
    )
    response.raise_for_status()
    results = []
    for item in response.json():
        repo_id = item.get("id")
        if not isinstance(repo_id, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo_id):
            continue
        siblings = item.get("siblings") or []
        gguf_files = [x.get("rfilename", "") for x in siblings
                      if isinstance(x, dict) and str(x.get("rfilename", "")).lower().endswith(".gguf")]
        quantizations = sorted({q for filename in gguf_files
                                for q in re.findall(r"(?:^|[-_.])(Q[2-8]_K_[MS]|Q[2-8]_[0-9]|IQ[1-4]_[A-Z0-9_]+|F16|BF16)(?=[-_.]|$)", filename, re.I)})
        results.append({
            "name": repo_id, "tag": "hf.co/" + repo_id,
            "source": "huggingface", "url": "https://huggingface.co/" + repo_id,
            "downloads": int(item.get("downloads") or 0),
            "gguf_files": gguf_files[:40], "quantizations": quantizations,
        })
    return results


def search_models(source, query, limit=24):
    if source == "ollama":
        return search_ollama(query, limit)
    if source in {"huggingface", "hf"}:
        return search_huggingface(query, limit)
    raise ValueError("Sumber model tidak dikenal.")
