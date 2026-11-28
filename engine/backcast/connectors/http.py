"""Shared polite HTTP for connectors: per-host rate limit, User-Agent, raw cache, fetch log."""
from __future__ import annotations

import hashlib
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx

from backcast.config import config, path
from backcast.db.store import log_fetch

_last: dict[str, float] = {}
_lock = threading.Lock()


def _wait(host: str) -> None:
    gap = config()["connectors"]["min_interval_s"]
    with _lock:
        now = time.monotonic()
        delay = _last.get(host, 0) + gap - now
        _last[host] = max(now, _last.get(host, 0) + gap)
    if delay > 0:
        time.sleep(delay)


def fetch(source: str, url: str, *, method: str = "GET", json: dict | None = None, params: dict | None = None,
          cache: bool = True, timeout: float = 60, suffix: str = "") -> bytes | None:
    """GET or POST with a disk cache under data/raw/<source>/. Returns None on failure (logged)."""
    key = hashlib.sha256(repr((method, url, json, sorted((params or {}).items()))).encode()).hexdigest()[:24]
    raw = path("raw") / source / f"{key}{suffix}"
    if cache and raw.exists():
        return raw.read_bytes()
    _wait(urlparse(url).netloc)
    headers = {"User-Agent": config()["connectors"]["user_agent"]}
    for attempt in range(3):
        try:
            r = httpx.request(method, url, json=json, params=params, headers=headers, timeout=timeout,
                              follow_redirects=True)
            if r.status_code in (429, 502, 503, 504) and attempt < 2:
                time.sleep(5 * (attempt + 1))
                continue
            if r.status_code >= 400:
                log_fetch(source, url, r.status_code, len(r.content), None, r.text[:300])
                return None
            raw.parent.mkdir(parents=True, exist_ok=True)
            raw.write_bytes(r.content)
            log_fetch(source, url, r.status_code, len(r.content), raw.as_posix())
            return r.content
        except httpx.HTTPError as e:
            if attempt == 2:
                log_fetch(source, url, None, 0, None, repr(e)[:300])
                return None
            time.sleep(3)
    return None
