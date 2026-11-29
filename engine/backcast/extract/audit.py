"""Truthfulness audit of the ws2 signal parts (research_fi, cordis, minutes, press).

For a random sample per source: every quote line is exact text of the cached raw source (whitespace made
uniform), the url opens (a cached copy, else a polite GET through connectors/http.py), and public_date
follows the public date rule of each connector. The language of quote and quote_en is checked too.

uv run python -m backcast.extract.audit [--n 40] [--seed 7] [--no-net]
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import random
import re
import sys
import zipfile
from functools import lru_cache

import duckdb
from bs4 import BeautifulSoup

from backcast.config import path
from backcast.connectors import http
from backcast.extract.lang import guess

SOURCES = ["research_fi", "cordis", "minutes", "press"]


def norm(s: str | None) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def cache_file(source: str, url: str, suffix: str):
    key = hashlib.sha256(repr(("GET", url, None, [])).encode()).hexdigest()[:24]
    return path("raw") / source / f"{key}{suffix}"


@lru_cache
def _rfi() -> dict[int, dict]:
    from backcast.connectors import research_fi
    return {h["_source"]["projectId"]: h["_source"] for h in research_fi.fetch()[0]}


@lru_cache
def _cordis() -> dict[str, dict]:
    from backcast.connectors import cordis
    out = {}
    for raw in cordis.fetch()[0].values():
        z = zipfile.ZipFile(io.BytesIO(raw))
        for p in cordis._rows(z, "project.csv"):
            out[p["id"]] = p
    return out


def _strings(v) -> list[str]:
    if isinstance(v, str):
        return [v]
    if isinstance(v, dict):
        return [s for x in v.values() for s in _strings(x)]
    if isinstance(v, list):
        return [s for x in v for s in _strings(x)]
    return []


def raw_text(sig: dict) -> tuple[str | None, dict]:
    """(normalized source text, raw record) of a signal, from the raw cache only."""
    src, d = sig["source"], json.loads(sig["details_json"] or "{}")
    if src == "research_fi":
        rec = _rfi().get(int(sig["signal_id"].split(":")[1]))
        return (None, {}) if rec is None else (" ‖ ".join(norm(s) for s in _strings(rec)), rec)
    if src == "cordis":
        rec = _cordis().get(sig["signal_id"].split(":")[1])
        return (None, {}) if rec is None else (" ‖ ".join(norm(rec.get(k)) for k in ("title", "objective")), rec)
    f = cache_file(src, sig["url"], ".html")
    if not f.exists():
        return None, {}
    s = BeautifulSoup(f.read_bytes(), "lxml")
    return norm(s.get_text(" ")), {"html": True}


def date_ok(sig: dict, rec: dict, text: str) -> tuple[bool, str]:
    src, pub, d = sig["source"], sig["public_date"].isoformat(), json.loads(sig["details_json"] or "{}")
    if pub > sig["retrieved_at"].date().isoformat():
        return False, "public_date after retrieval"
    if src == "research_fi":
        want = (rec.get("fundingApprovalDate") or "").strip()[:10]
        return (pub == want and sig["date_confidence"] == "high") or (not want and sig["date_confidence"] == "low"), \
            f"approval {want}"
    if src == "cordis":
        want = (rec.get("ecSignatureDate") or "")[:10]
        if want:
            return pub == want and sig["date_confidence"] == "medium", f"signature {want}"
        return sig["date_confidence"] == "low", "no signature date"
    if src == "minutes":
        y, m, dd = pub.split("-")
        return f"kokous {int(dd)}.{int(m)}.{y}" in text.lower() and d.get("meeting_date") == pub, "meeting date"
    y, m, dd = pub.split("-")
    return bool(re.search(rf"(Published on|Julkaistu) {int(dd)}\.{int(m)}\.{y}", text)), "published-on line"


def url_ok(sig: dict, net: bool) -> str:
    if cache_file(sig["source"], sig["url"], ".html").exists():
        return "cached"
    if not net:
        return "unchecked"
    return "200" if http.fetch(sig["source"], sig["url"], suffix=".html") is not None else "failed"


def audit_signal(sig: dict, net: bool = True) -> dict:
    text, rec = raw_text(sig)
    lines = [norm(x) for x in sig["quote"].split("\n") if norm(x)]
    problems = []
    if text is None:
        problems.append("no_raw_source")
    elif not lines or not all(x in text for x in lines):
        problems.append("quote_not_in_source")
    ok, why = date_ok(sig, rec, text or "") if text is not None else (False, "no source")
    if not ok:
        problems.append(f"public_date ({why})")
    u = url_ok(sig, net)
    if u in ("failed",):
        problems.append("url_failed")
    if any((g := guess(x)) and g != sig["language"] for x in lines):
        problems.append("quote_language")
    if any((g := guess(x)) and g != "en" for x in sig["quote_en"].split("\n")):
        problems.append("quote_en_not_english")
    return {"signal_id": sig["signal_id"], "url": u, "problems": problems}


def run(n: int = 40, seed: int = 7, net: bool = True, parts_dir: str | None = None) -> dict:
    out = {}
    for src in SOURCES:
        f = f"{parts_dir or path('tables') / 'signals'}/{src}.parquet"
        cur = duckdb.connect().execute(f"SELECT * FROM '{f}' ORDER BY signal_id")
        cols = [c[0] for c in cur.description]
        rows = [dict(zip(cols, r)) for r in cur.fetchall()]
        sample = random.Random(seed).sample(rows, min(n, len(rows)))
        res = [audit_signal(s, net) for s in sample]
        bad = [r for r in res if r["problems"]]
        counts: dict[str, int] = {}
        for r in bad:
            for p in r["problems"]:
                counts[p.split(" (")[0]] = counts.get(p.split(" (")[0], 0) + 1
        out[src] = {"rows": len(rows), "sampled": len(sample), "with_problems": len(bad), "problems": counts,
                    "urls": {k: sum(r["url"] == k for r in res) for k in {r["url"] for r in res}},
                    "examples": bad[:5]}
    return out


if __name__ == "__main__":
    a = sys.argv
    n = int(a[a.index("--n") + 1]) if "--n" in a else 40
    seed = int(a[a.index("--seed") + 1]) if "--seed" in a else 7
    parts = a[a.index("--parts") + 1] if "--parts" in a else None
    print(json.dumps(run(n, seed, "--no-net" not in a, parts), indent=1, default=str))
