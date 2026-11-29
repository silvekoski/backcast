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


SIGNAL_KINDS = ("signal", "construction", "prior_info", "grant", "paper", "press")  # every kind but tender and award


def lead_span(case: Case) -> tuple[CaseEvent, CaseEvent] | None:
    """(earliest verified signal event, first verified tender after it), or None when the case has no such pair."""
    ev = sorted((e for e in case.events if e.verified), key=lambda e: e.date)
    first = next((e for e in ev if e.kind in SIGNAL_KINDS), None)
    tender = next((e for e in ev if first and e.kind == "tender" and e.date >= first.date), None)
    return (first, tender) if tender else None


def load_case(case_id: str) -> Case:
    case = Case.model_validate(yaml.safe_load((path("cases") / f"{case_id}.yaml").read_text()))
    span = lead_span(case)
    if case.lead_days is None and span:
        case.lead_days = (span[1].date - span[0].date).days
    return case


def load_cases() -> list[Case]:
    return [load_case(p.stem) for p in sorted(path("cases").glob("*.yaml"))]


def case_playbooks(case: Case) -> list[str]:
    """Live playbooks whose trigger accepts a signal of the case: the signals behind its events (signal id or the
    same URL) and the accepted signals of the detective chains to its tenders. Needs the tables."""
    import json

    from backcast.backtest import harness as H
    from backcast.db.store import connect
    from backcast.factory import runtime as R
    con = connect()
    urls = sorted({_bare(e.url) for e in case.events if e.kind in SIGNAL_KINDS})
    refs = sorted({e.notice_ref for e in case.events if e.notice_ref})
    ids = {e.signal_id for e in case.events if e.signal_id}
    for (lj,) in con.execute("SELECT links_json FROM chains WHERE tender_ref IN (SELECT unnest(?))", [refs]).fetchall():
        ids |= {lk["signal_id"] for lk in json.loads(lj or "[]") if lk["accepted"]}
    cols = [x[0] for x in con.execute("SELECT * FROM signals LIMIT 0").description]
    sigs = [dict(zip(cols, r)) for r in con.execute(
        "SELECT * FROM signals WHERE signal_id IN (SELECT unnest(?)) OR "
        "rtrim(replace(url, '://www.', '://'), '/') IN (SELECT unnest(?))", [sorted(ids), urls]).fetchall()]
    if not sigs:
        return []
    d = H.data()
    return sorted(pb.id for pb in map(R.load, R.playbook_files(("live",)))
                  if any(R.trigger_passes(pb, d.context(s)) for s in sigs))


def cases_export() -> list[Case]:
    """cases.json: the case files with lead_days, and playbook_ids from the live playbooks when a file sets none."""
    return [c.model_copy(update={"playbook_ids": c.playbook_ids or case_playbooks(c)}) for c in load_cases()]


def _bare(url: str) -> str:
    return url.replace("://www.", "://").rstrip("/")


def fetch_url(url: str) -> str:
    """The URL that was actually fetched for an event URL. TED detail pages render in JS, so we fetch the notice XML."""
    m = _TED_DETAIL.match(url)
    return f"https://ted.europa.eu/en/notice/{m.group(1)}/xml" if m else url


def raw_path(source: str, url: str) -> Path:
    """Same cache key as connectors/http.fetch for a plain GET."""
    u = fetch_url(url)
    key = hashlib.sha256(repr(("GET", u, None, [])).encode()).hexdigest()[:24]
    p = path("raw") / source / key
    return p if p.exists() else next(p.parent.glob(key + ".*"), p)  # fetch(..., suffix=".pdf") adds a suffix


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


def hf_text(notice_ref: str) -> str | None:
    """Notice title, description, raw dataset record (for example the winner names of an award) and document text
    of one dataset notice. None when the dataset is not downloaded."""
    from backcast.db.store import connect
    if not path("hf_notices").exists():
        return None
    con = connect()
    rows = con.execute("SELECT coalesce(title, '') || ' ' || coalesce(description, '') || ' ' || coalesce(raw, '') "
                       "FROM hf_notices WHERE notice_ref = ?", [notice_ref]).fetchall()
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
