"""Press connector (family `permits_construction`, kind `building_announcement`). Small by design.

University and hospital news pages that announce new buildings, renovations and new labs by dataset
buyers. Seed URLs come from a manual web search (2026-11-29) and are listed in SEEDS with the buyer
registration id. shortcut: no listing crawl (tuni.fi answers 406 to the news listing for our client),
add a per-site listing parser when more buyers are needed.

Deterministic: the "Published on D.M.YYYY" line gives public_date (high), the quote is the first
sentence with a construction or lab keyword. No LLM calls.

uv run python -m backcast.connectors.press [--dry-run]
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date, datetime

from bs4 import BeautifulSoup

from backcast.connectors import http
from backcast.extract.buyer_match import buyer_index
from backcast.models import Signal
from backcast.prefilter.filters import match_any

SOURCE = "press"
LISTS = ["lab_construction", "construction_project", "instruments", "research_infrastructure"]
SEEDS = [  # (url, organisation, country, registration id)
    ("https://www.tuni.fi/en/news/construction-set-begin-new-experimental-research-hub-hervanta-campus-tampere-university",
     "Tampere University Foundation sr", "FI", "2844561-8"),
    ("https://www.tuni.fi/en/news/construction-noodi-within-sahkotalo-building-reaches-roof-level-one-finlands-largest",
     "Tampere University Foundation sr", "FI", "2844561-8"),
    ("https://tuni.fi/en/news/universitys-facilities-programme-progressing-three-campuses",
     "Tampere University Foundation sr", "FI", "2844561-8"),
    ("https://www.tuni.fi/en/tau/news-and-events/construction-sipfab-pilot-line-chip-packaging-tampere-university-begin-may-2026",
     "Tampere University Foundation sr", "FI", "2844561-8"),
]
PUBLISHED_RX = re.compile(r"(?:Published on|Julkaistu)\s+(\d{1,2})\.(\d{1,2})\.(\d{4})")


def fetch(errors: list[str]) -> list[tuple[tuple, bytes]]:
    out = []
    for seed in SEEDS:
        raw = http.fetch(SOURCE, seed[0], suffix=".html")
        if raw is None:
            errors.append(f"fetch failed: {seed[0]}")
        else:
            out.append((seed, raw))
    return out


def parse(raw: bytes) -> dict | None:
    s = BeautifulSoup(raw, "lxml")
    for t in s(["script", "style", "nav", "header", "footer"]):
        t.decompose()
    title = (s.find("h1") or s.title).get_text(" ", strip=True) if (s.find("h1") or s.title) else ""
    main = s.find("article") or s.find("main") or s
    text = main.get_text("\n", strip=True)
    m = PUBLISHED_RX.search(text)
    if not m:
        return None
    pub = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    body = text[m.end():]
    body = body[:body.find("Read more")] if "Read more" in body else body
    sents = [x.strip() for x in re.split(r"(?<=[.!?])\s+|\n", body) if len(x.strip()) > 40]
    quote, hits = next(((x, h) for x in sents if (h := match_any(x, LISTS, ["en", "fi"]))), (None, {}))
    return {"title": title.split(" | ")[0], "public_date": pub, "quote": quote, "hits": hits,
            "all_hits": match_any(body, LISTS, ["en", "fi"])}


def to_signals(items: list[tuple[tuple, dict]], retrieved_at: datetime) -> list[Signal]:
    idx = buyer_index()
    out = []
    for (url, org, country, reg), p in items:
        if not p or not p["quote"]:
            continue
        bid, method, _ = idx.resolve(org, country, reg)
        slug = url.rstrip("/").rsplit("/", 1)[-1][:80]
        out.append(Signal(
            signal_id=f"press:{slug}", family="permits_construction", source=SOURCE, url=url,
            public_date=p["public_date"], date_confidence="high", retrieved_at=retrieved_at, language="en",
            title=p["title"][:200], quote=p["quote"], quote_en=p["quote"], buyer_id=bid, buyer_name=org,
            country=country, kind="building_announcement", cpv_guess=["45214400"],
            product_classes=["construction_works"], value_tier="unknown", extractor="connectors.press.v1",
            details_json=json.dumps({"keyword_hits": p["all_hits"], "buyer_match": method,
                                     "date_basis": "published_on_line"}, ensure_ascii=False),
        ))
    return out


def run(dry_run: bool = False) -> dict:
    from backcast.db.store import write_table

    errors: list[str] = []
    pages = fetch(errors)
    parsed = [(seed, parse(raw)) for seed, raw in pages]
    report = {"candidates": len(SEEDS), "fetched": len(pages), "llm_items": 0, "est_usd": 0.0, "errors": errors}
    if dry_run:
        return report
    sigs = to_signals(parsed, datetime.now().replace(microsecond=0))
    report["signals"] = write_table("signals", sigs, part=SOURCE)
    return report


if __name__ == "__main__":
    print(json.dumps(run(dry_run="--dry-run" in sys.argv), indent=1))
