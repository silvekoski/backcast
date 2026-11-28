"""TED search API v3 (https://api.ted.europa.eu, no key). Expert query syntax, cached on disk."""
from __future__ import annotations

import json
from typing import Iterator

from backcast.connectors.http import fetch

SEARCH_URL = "https://api.ted.europa.eu/v3/notices/search"
DEFAULT_FIELDS = [
    "publication-number", "publication-date", "notice-type", "notice-title", "buyer-name", "buyer-country",
    "classification-cpv", "links",
]


def search(query: str, fields: list[str] | None = None, limit: int = 100, page: int = 1) -> dict:
    body = {"query": query, "fields": fields or DEFAULT_FIELDS, "limit": limit, "page": page,
            "scope": "ALL", "paginationMode": "PAGE_NUMBER"}
    raw = fetch("ted_api", SEARCH_URL, method="POST", json=body, suffix=".json")
    return json.loads(raw) if raw else {"notices": [], "totalNoticeCount": 0}


def search_all(query: str, fields: list[str] | None = None, max_items: int = 1000) -> Iterator[dict]:
    page = 1
    seen = 0
    while seen < max_items:
        res = search(query, fields, limit=min(100, max_items - seen), page=page)
        items = res.get("notices", [])
        if not items:
            return
        yield from items
        seen += len(items)
        if seen >= res.get("totalNoticeCount", 0):
            return
        page += 1


def notice_url(publication_number: str) -> str:
    return f"https://ted.europa.eu/en/notice/-/detail/{publication_number}"
