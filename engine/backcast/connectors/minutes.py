"""Minutes connector (family `minutes`). Minimal by design: K1 says minutes alone are no edge, K2 says a
contract termination in minutes is a top signal.

Connected source: Pirkanmaan hyvinvointialue (Pirha, the Tays hospital buyer) public minutes on CloudNC
(https://pirha.cloudnc.fi, open HTML, robots allow it). Bodies: regional board, premises sub-committee,
regional council. Steps: list meetings, list items, keyword prefilter on item titles, fetch only the
shortlisted items, a second keyword check on the text, cheap tier on the rest.

Not connected: Helsinki Ahjo (paatokset.hel.fi). Its open API now needs a key, and the public site has no
listing with titles (only a 160k-URL sitemap and a per-case JSON route). `AHJO_STATUS` records this.

public_date is the meeting date with date_confidence "medium": the agenda is public about a week before
the meeting and the checked minutes about a week after.

uv run python -m backcast.connectors.minutes [--dry-run] [--no-llm]
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date, datetime
from html import unescape

from bs4 import BeautifulSoup
from pydantic import BaseModel

from backcast.config import value_tier
from backcast.connectors import http
from backcast.desk.profiles import product_classes
from backcast.extract.buyer_match import buyer_index
from backcast.llm.client import complete_many, estimate_usd, load_prompt, render
from backcast.models import Signal
from backcast.prefilter.filters import match_any

SOURCE = "minutes"
PROMPT = "extract_minutes.v1"
AHJO_STATUS = "not connected: Ahjo open API needs a key; public site has no titled listing (2026-11-29)"
CLOUDNC = [
    {"org": "Pirkanmaan hyvinvointialue", "base": "https://pirha.cloudnc.fi", "reg_id": "3221308-6",
     "bodies": ["Aluehallitus", "Konserni_ja_toimitilajaosto", "Aluevaltuusto"]},
]
TITLE_LISTS = ["purchase_decision", "contract_termination", "construction_project", "lab_construction",
               "medical_devices", "instruments", "lab_equipment"]
TITLE_RX = re.compile(r"hankin|investoin|irtisano|purka|purkami|sopimuksen p|hankesuunnitel|rakennushank|"
                      r"laitehank|uudisrak|peruskorj|laajennu|toteutussuunnitel|tilahank", re.I)
SKIP_RX = re.compile(r"oikaisuvaatimus|vahingonkorvaus|salassa pidettävä|valitus|nimeäminen|valinta|"
                     r"osavuosikatsaus|talouden toteum|pöytäkirjantarkast|laillisuus", re.I)
SINCE = "2022-01-01"


class MinutesExtract(BaseModel):
    kind: str
    expected_purchase: str
    product_classes: list[str]
    cpv_guess: list[str]
    value_eur: float | None
    org_unit: str
    quote_en: str


def _get(url: str) -> str | None:
    raw = http.fetch(SOURCE, url, suffix=".html")
    return raw.decode("utf-8", "replace") if raw else None


def fetch(errors: list[str]) -> list[dict]:
    """Every agenda item (title, url, meeting date) of the configured bodies since SINCE."""
    items = []
    for src in CLOUDNC:
        for body in src["bodies"]:
            page = _get(f"{src['base']}/fi-FI/Toimielimet/{body}")
            if page is None:
                errors.append(f"{src['org']}/{body}: body page failed")
                continue
            for path, d in set(re.findall(rf'href="(/fi-FI/Toimielimet/{body}/Kokous_\d+)">Kokous ([\d.]+)', page)):
                dd, mm, yy = d.split(".")
                mdate = date(int(yy), int(mm), int(dd))
                if mdate.isoformat() < SINCE:
                    continue
                mp = _get(src["base"] + path)
                if mp is None:
                    errors.append(f"{src['org']}/{body}: meeting {d} failed")
                    continue
                for href, title in re.findall(r'href="(/fi-FI/content/\d+/\d+)">([^<]+)<', mp):
                    items.append({"org": src["org"], "reg_id": src["reg_id"], "body": body.replace("_", " "),
                                  "meeting_date": mdate, "meeting_url": src["base"] + path,
                                  "url": src["base"] + href, "title": unescape(title).strip()})
    return items


def title_prefilter(items: list[dict]) -> list[dict]:
    out = []
    for it in items:
        t = it["title"]
        if SKIP_RX.search(t):
            continue
        hits = match_any(t, TITLE_LISTS, ["fi", "sv"])
        if hits or TITLE_RX.search(t):
            out.append({**it, "title_hits": hits})
    return out


def parse(html: str, title: str) -> str:
    """Item text from the 'Perustelut'/'Esittelijä' block to the appeal instructions."""
    s = BeautifulSoup(html, "lxml")
    for t in s(["script", "style", "nav", "header", "footer"]):
        t.decompose()
    txt = s.get_text("\n", strip=True)
    start = txt.find("Pöytäkirja on tarkastettu")
    start = start if start >= 0 else max(txt.rfind(title), 0)
    body = txt[start:]
    for stop in ("Muutoksenhaku", "Oikaisuvaatimusohje", "Valitusosoitus", "Tiedoksi\n"):
        i = body.find(stop)
        if i > 0:
            body = body[:i]
    return re.sub(r"[ \t]+", " ", body).strip()


def _sentences(text: str) -> list[str]:
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+|\n", text) if len(x.strip()) > 25]


TERM_RX = re.compile(r"irtisano|sopimuksen purk|purkaa sopimu|keskeyt|ennenaikai|päättää sopimu|sopimuksen päättämi", re.I)
DECIDE_RX = re.compile(r"(päättää|päätti|hyväksyy|hyväksyi|esittää).{0,120}(hankin|investoin|hankesuunnitel|käynnist)", re.I)


def pick_quote(text: str, title: str = "") -> tuple[str, dict]:
    """The decision sentence, or the termination sentence first when the title is about a termination.
    Exact source text."""
    sents = _sentences(text)
    order = [(TERM_RX, "contract_termination"), (DECIDE_RX, "decision")]
    for rx, tag in (order if TERM_RX.search(title) else order[::-1]):
        for s in sents:
            if rx.search(s):
                return s, {tag: [rx.search(s).group(0)]}
    for lists in (["contract_termination"], ["purchase_decision"], ["construction_project", "medical_devices",
                                                                        "instruments", "lab_construction"]):
        for s in sents:
            h = match_any(s, lists, ["fi", "sv"])
            if h:
                return s, h
    return (sents[0] if sents else ""), {}


def text_prefilter(items: list[dict]) -> list[dict]:
    out = []
    for it in items:
        html = _get(it["url"])
        if html is None:
            continue
        text = parse(html, it["title"])
        hits = match_any(text, TITLE_LISTS, ["fi", "sv"])
        if hits.keys() & {"purchase_decision", "contract_termination"} or \
                (hits.keys() & {"construction_project", "medical_devices", "instruments"} and re.search(r"\d+[,.]?\d*\s*(milj|M€|€|euro)", text)):
            q, qh = pick_quote(text, it["title"])
            out.append({**it, "text": text, "text_hits": hits, "quote": q, "quote_hits": qh})
    return out


def prompts(items: list[dict]) -> list[str]:
    tmpl, _ = load_prompt(PROMPT)
    return [render(tmpl, body=it["body"], org=it["org"], title=it["title"], date=it["meeting_date"].isoformat(),
                   text=it["text"][:5000], classes=", ".join(sorted(product_classes())), quote=it["quote"])
            for it in items]


def to_signals(items: list[dict], extracts: list, retrieved_at: datetime, extractor: str) -> list[Signal]:
    idx = buyer_index()
    vocab = product_classes()
    out = []
    for it, ex in zip(items, extracts):
        if ex is None or ex.kind not in ("purchase_decision", "investment_decision", "contract_termination"):
            continue
        bid, method, _ = idx.resolve(it["org"], "FI", it["reg_id"])
        details = {"body": it["body"], "meeting_date": it["meeting_date"].isoformat(), "meeting_url": it["meeting_url"],
                   "date_basis": "meeting_date", "value_eur": ex.value_eur, "keyword_hits": it["text_hits"],
                   "buyer_match": method, "needs_translation": False}
        out.append(Signal(
            signal_id="min:" + it["url"].split("/content/")[1].replace("/", ":"), family="minutes", source=SOURCE,
            url=it["url"], public_date=it["meeting_date"], date_confidence="medium", retrieved_at=retrieved_at,
            language="fi", title=f"{it['body']}: {it['title']}"[:200], quote=it["quote"],
            quote_en=ex.quote_en.strip() or it["quote"], buyer_id=bid, buyer_name=it["org"],
            org_unit=ex.org_unit or None, location=None, country="FI", kind=ex.kind,
            expected_purchase=ex.expected_purchase or None,
            cpv_guess=[c for c in (re.sub(r"\D", "", x)[:8] for x in ex.cpv_guess) if len(c) == 8][:3],
            product_classes=sorted({c for c in ex.product_classes if c in vocab}),
            value_tier=value_tier(ex.value_eur), extractor=extractor,
            details_json=json.dumps(details, ensure_ascii=False, default=str),
        ))
    return out


def run(dry_run: bool = False, use_llm: bool = True) -> dict:
    from backcast.db.store import write_table

    errors: list[str] = []
    items = fetch(errors)
    short1 = title_prefilter(items)
    short2 = text_prefilter(short1)
    ps = prompts(short2)
    report = {"sources": {"pirha_cloudnc": "connected", "helsinki_ahjo": AHJO_STATUS}, "candidates": len(items),
              "title_shortlist": len(short1), "llm_items": len(short2) if use_llm else 0,
              "llm_share": round(len(short2) / max(len(items), 1), 4) if use_llm else 0.0, "errors": errors,
              "est_usd": round(sum(estimate_usd("cheap", len(p), 300) for p in ps), 4) if use_llm else 0.0}
    if dry_run or not use_llm:
        return report
    _, version = load_prompt(PROMPT)
    res = complete_many([dict(tier="cheap", prompt=p, prompt_version=version, workstream="ws2", step="minutes_extract",
                              schema=MinutesExtract, max_tokens=700) for p in ps])
    sigs = to_signals(short2, res, datetime.now().replace(microsecond=0), f"connectors.minutes+{PROMPT}")
    report["signals"] = write_table("signals", sigs, part=SOURCE)
    return report


if __name__ == "__main__":
    print(json.dumps(run(dry_run="--dry-run" in sys.argv, use_llm="--no-llm" not in sys.argv), indent=1, default=str))
