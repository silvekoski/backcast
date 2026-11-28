"""Deep cases (spec section 9): load cases/<case_id>.yaml, check quotes against the raw cache, golden expectations.

Each event quote is exact text from a page that connectors/http.py fetched. `raw_text` rebuilds the
page text from the cached raw file, so the golden test can prove that every verified quote is real.
Events with source "hf" are checked against the provided dataset copy (data/raw/hf) instead.
"""
from __future__ import annotations

import hashlib
import html
import re
from datetime import date
from functools import lru_cache
from pathlib import Path

import yaml

from backcast.config import path
from backcast.models import Case, CaseEvent

CASE_IDS = ("noodi", "fintims", "turku-microscope", "fi-roadmap")
_TED_DETAIL = re.compile(r"^https://ted\.europa\.eu/[a-z]{2}/notice/-/detail/(\d+-\d{4})$")


def load_case(case_id: str) -> Case:
    return Case.model_validate(yaml.safe_load((path("cases") / f"{case_id}.yaml").read_text()))


def load_cases() -> list[Case]:
    return [load_case(p.stem) for p in sorted(path("cases").glob("*.yaml"))]


def fetch_url(url: str) -> str:
    """The URL that was actually fetched for an event URL. TED detail pages render in JS, so we fetch the notice XML."""
    m = _TED_DETAIL.match(url)
    return f"https://ted.europa.eu/en/notice/{m.group(1)}/xml" if m else url


def raw_path(source: str, url: str) -> Path:
    """Same cache key as connectors/http.fetch for a plain GET."""
    u = fetch_url(url)
    key = hashlib.sha256(repr(("GET", u, None, [])).encode()).hexdigest()[:24]
    return path("raw") / source / key


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def page_text(raw: bytes) -> str:
    """Readable text of a cached page: PDF text layer, HTML text, or the raw XML/JSON."""
    if raw[:4] == b"%PDF":
        import pymupdf
        with pymupdf.open(stream=raw, filetype="pdf") as doc:
            return norm("\n".join(p.get_text() for p in doc))
    t = raw.decode("utf-8", "replace")
    head = t[:2000].lower()
    if "<html" in head or "<!doctype html" in head:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(t, "lxml")
        for x in soup(["script", "style", "noscript"]):
            x.decompose()
        return norm(soup.get_text(" "))
    return norm(t)


@lru_cache(maxsize=256)
def raw_text(source: str, url: str) -> str | None:
    p = raw_path(source, url)
    return page_text(p.read_bytes()) if p.exists() else None


def hf_text(notice_ref: str) -> str:
    """Notice title, description and document text of one dataset notice."""
    from backcast.db.store import connect
    con = connect()
    rows = con.execute("SELECT coalesce(title, '') || ' ' || coalesce(description, '') FROM hf_notices "
                       "WHERE notice_ref = ?", [notice_ref]).fetchall()
    rows += con.execute("SELECT text FROM hf_documents WHERE notice_ref = ?", [notice_ref]).fetchall()
    return " ".join(norm(r[0] or "") for r in rows)


def quote_found(ev: CaseEvent) -> bool:
    if not ev.quote:
        return False
    text = hf_text(ev.notice_ref) if ev.source == "hf" else raw_text(ev.source, ev.url)
    return text is not None and norm(ev.quote) in text


def golden_expectations(case_id: str) -> list[tuple[date, str, str]]:
    """(date, kind, notice_ref or url) for every verified event: what the engine must find."""
    return [(e.date, e.kind, e.notice_ref or e.url) for e in load_case(case_id).events if e.verified]


def refetch() -> int:
    """Fill the raw cache for every case event (polite, cached). Returns the number of failed fetches."""
    from backcast.connectors.http import fetch
    urls = {(e.source, fetch_url(e.url)) for c in load_cases() for e in c.events if e.source != "hf"}
    return sum(fetch(src, u) is None for src, u in sorted(urls))


if __name__ == "__main__":
    print("failed fetches:", refetch())
