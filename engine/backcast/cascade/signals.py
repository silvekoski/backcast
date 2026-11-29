"""Construction signals (family permits_construction, part "construction").

- construction_project: works (CPV 45) and design (CPV 710 and 712 to 715) notices of universities, research institutes and
  hospitals, from table `notices` and from the Finnish TED history. Plus the public pages of the chosen project.
- fitout_left_to_user: construction tender documents that say equipment or furniture is bought later by the user.
  Keyword prefilter in SQL, cheap tier only on the shortlist, exact quotes checked against the source text.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime
from pathlib import Path

import yaml
from bs4 import BeautifulSoup
from pydantic import BaseModel

from backcast.cascade import history
from backcast.cascade import sources as S
from backcast.config import value_tier
from backcast.connectors.http import fetch
from backcast.db.store import connect, table_path
from backcast.llm.client import complete_many, load_prompt
from backcast.models import Signal

HERE = Path(__file__).parent
RESEARCH_TYPES = ("university", "research_institute", "hospital")
TED_TYPE = [("yliopistokiinteist", "university"), ("yliopisto", "university"), ("university", "university"),
            ("korkeakoulu", "university"), ("sairaanhoitopiiri", "hospital"), ("sairaala", "hospital"),
            ("hus", "hospital"), ("hyvinvointialue", "hospital"), ("tutkimuskeskus", "research_institute"),
            ("luonnonvarakeskus", "research_institute"), ("ilmatieteen", "research_institute"),
            ("terveyden ja hyvinvoinnin", "research_institute")]
LAB_RE = re.compile(r"(?i)laborator|labra|\blab\b|tutkimus|research|puhdastila|cleanroom|sairaala|hospital|leikkaus|klinik")
NEW_RE = re.compile(r"(?i)uudisraken|laajennus|new build|extension|nybygg|tilbygg|neubau|erweiterung|uusi |nuevo|nouveau")
NOW = datetime.now().replace(microsecond=0)


def _sid(*parts: str) -> str:
    return "constr-" + hashlib.sha1("|".join(parts).encode()).hexdigest()[:16]


# CPV 71 is mostly design (architecture, engineering, planning), but 716 to 719 are testing, monitoring and
# laboratory services. A lab-analytics contract is not a construction project.
DESIGN_CPV = ("710", "712", "713", "714", "715")


def is_construction(cpv: list[str]) -> bool:
    """A construction project needs a works contract (CPV 45) or a design contract (DESIGN_CPV)."""
    return any(c.startswith("45") or c.startswith(DESIGN_CPV) for c in cpv or [])


def ted_buyer_type(name: str | None) -> str | None:
    low = (name or "").lower()
    return next((t for k, t in TED_TYPE if k in low), None)


# --------------------------------------------------------------------------- construction_project

def project_signals_from_notices() -> list[Signal]:
    """One signal per tender: its earliest works or design notice by a research buyer (table `notices`)."""
    con = connect()
    # notices/ted_api_test (the ws4 backtest universe) stays out, as when this part was first built.
    files = [table_path("notices", p).as_posix() for p in ("main", "ted_api")]
    rows = con.execute("""
        SELECT n.*, b.buyer_type, b.name AS bname FROM read_parquet(?) n JOIN buyers b USING (buyer_id)
        WHERE b.buyer_type IN ('university','research_institute','hospital')
          AND (list_has_any(list_transform(n.cpv_codes, lambda x: left(x, 2)), ['45'])
              OR list_has_any(list_transform(n.cpv_codes, lambda x: left(x, 3)), ?))
        QUALIFY row_number() OVER (PARTITION BY n.tender_id ORDER BY n.published_at, n.notice_ref) = 1
    """, [files, list(DESIGN_CPV)]).fetchall()
    cols = [c[0] for c in con.description]
    out = []
    for r in rows:
        n = dict(zip(cols, r))
        text = n["title"] + " " + (n["description"] or "")
        quote = (n["title"] + (". " + n["description"][:400] if n["description"] else "")).strip()
        out.append(_project_signal(
            source=n["source"], url=n["url"] or "", public=n["published_at"], language=n["language"] or "und",
            title=n["title"], quote=quote, buyer_id=n["buyer_id"], buyer_name=n["buyer_name"] or n["bname"],
            country=n["country"], cpv=n["cpv_codes"], value=n["value_eur"],
            details={"notice_ref": n["notice_ref"], "tender_id": n["tender_id"], "notice_type": n["notice_type"],
                     "buyer_type": n["buyer_type"], "origin": "dataset", "is_lab": bool(LAB_RE.search(text)),
                     "is_new_build": bool(NEW_RE.search(text)), "documents_url": n["documents_url"]}))
    return out


def project_signals_from_ted() -> list[Signal]:
    out = []
    for n in history.pull("works"):
        btype = ted_buyer_type(n["buyer_name"])
        if not btype or not n["title"] or not is_construction(n["cpv_codes"]):
            continue
        out.append(_project_signal(
            source="ted_api", url=n["url"], public=date.fromisoformat(n["published_at"]), language="fi",
            title=n["title"], quote=n["title"], buyer_id=None, buyer_name=n["buyer_name"], country="FI",
            cpv=n["cpv_codes"], value=None,
            details={"notice_ref": n["notice_ref"], "notice_type": n["notice_type"], "buyer_type": btype,
                     "origin": "ted_api", "is_lab": bool(LAB_RE.search(n["title"])),
                     "is_new_build": bool(NEW_RE.search(n["title"]))}))
    return out


def _project_signal(*, source, url, public, language, title, quote, buyer_id, buyer_name, country, cpv, value,
                    details, kind="construction_project", confidence="high", extractor="cascade.signals.v1") -> Signal:
    works = any(c.startswith("45") for c in cpv)
    return Signal(
        signal_id=_sid(kind, url or details.get("notice_ref", ""), title), family="permits_construction",
        source=source, url=url, public_date=public, date_confidence=confidence, retrieved_at=NOW,
        language=language, title=title[:200], quote=quote, quote_en=quote if language == "en" else quote,
        buyer_id=buyer_id, buyer_name=buyer_name, country=country, kind=kind,
        expected_purchase="fit-out after construction: lab equipment, furniture, AV" if works else
        "construction works, then fit-out", cpv_guess=["39", "38", "33", "32"],
        product_classes=["construction_works"], value_tier=value_tier(value), extractor=extractor,
        details_json=json.dumps({**details, "works": works, "design": any(c.startswith(DESIGN_CPV) for c in cpv),
                                 "cpv_codes": cpv}, ensure_ascii=False, default=str))


PAGE_QUOTES = [
    # (url, public date as printed on the page, exact quote, english)
    (S.PROJECT_PAGES[1], date(2024, 5, 7),
     "Tampere University is embarking on a major renovation and expansion of the Sähkötalo building on the Hervanta campus. "
     "The multi-phased construction project will begin in June 2024 and continue until 2027, marking the largest undertaking "
     "in the University’s ongoing Facilities Programme."),
    (S.PROJECT_PAGES[0], date(2025, 10, 28),
     "The construction of Noodi, a state-of-the-art research infrastructure and new hub for experimental research, is "
     "progressing on the Hervanta campus of Tampere University. The building has now reached roof height, with completion "
     "scheduled for the summer of 2026."),
]
ZONING_2023 = ("https://www.tampere.fi/sites/default/files/2023-06/3_asemakaavahdotuksen_selostus_ehdotus_8757.pdf",
               date(2023, 6, 30), "Uudisosaan tullaan siis keskittämään laboratoriotoimintoja",
               "Laboratory activities will therefore be concentrated in the new part")


def project_page_signals() -> list[Signal]:
    """The chosen project's public pages. Each quote must appear in the fetched text, else it is dropped."""
    out = []
    for url, public, quote in PAGE_QUOTES:
        raw = fetch("cascade_web", url, suffix=".html")
        text = " ".join(BeautifulSoup(raw or b"", "lxml").get_text(" ").split())
        if quote not in text:
            continue
        printed = public.strftime("%-d.%-m.%Y")
        out.append(_project_signal(
            source="tuni_news", url=url, public=public, language="en", title=quote.split(". ")[0][:200], quote=quote,
            buyer_id=None, buyer_name="Tampere University", country="FI", cpv=[], value=100_000_001,
            details={"building_id": S.BUILDING_ID, "published_on_page": printed, "origin": "web",
                     "is_lab": True, "is_new_build": True}))
    import pymupdf
    url, public, quote, quote_en = ZONING_2023
    raw = fetch("cascade_plans", url, suffix=".pdf")
    if raw:
        doc = pymupdf.open(stream=raw, filetype="pdf")
        page = next((i + 1 for i, p in enumerate(doc) if quote in " ".join(p.get_text().split())), None)
        if page:
            s = _project_signal(
                source="tampere_zoning", url=url, public=public, language="fi",
                title="Zoning plan 8757 proposal: Sähkötalo new part will hold laboratories", quote=quote,
                buyer_id=None, buyer_name="Tampereen kaupunki (zoning plan 8757)", country="FI", cpv=[], value=None,
                details={"building_id": S.BUILDING_ID, "page": page, "origin": "web", "is_lab": True,
                         "is_new_build": True, "date_note": "document dated 5.6.2023, file stored under /2023-06/; "
                         "end of that month used as a conservative public date"},
                kind="zoning_plan", confidence="medium")
            s.quote_en = quote_en
            out.append(s)
    return out


# --------------------------------------------------------------------------- fitout_left_to_user

ITEM_CLASSES = ["lab_furniture", "lab_bench", "fume_hood", "biosafety_cabinet", "office_furniture", "av_system",
                "it_equipment", "hospital_beds", "lab_diagnostics", "imaging_xray", "imaging_ct", "imaging_mri",
                "operating_table", "patient_monitor", "autoclave", "ult_freezer", "incubator", "centrifuge", "other"]


ITEM_WORDS = re.compile(r"(?i)kalust|laitte|furniture|equipment|inventar|utrustning|utstyr|ausstattung|möbl|mobilier|av-")


class FitoutItem(BaseModel):
    item_class: str
    rooms: list[str]
    quote: str
    page: int | None


class FitoutExtract(BaseModel):
    left_to_user: bool
    items: list[FitoutItem]
    quote_en: str


def keywords() -> list[str]:
    """ws2 keyword lists when they exist (a list named fitout_left_to_user), else the cascade list."""
    ws2 = HERE.parent / "prefilter" / "keywords"
    terms = []
    for f in sorted(ws2.glob("*.yaml")):
        data = yaml.safe_load(f.read_text()) or {}
        if isinstance(data, dict) and isinstance(data.get("fitout_left_to_user"), list):
            terms += data["fitout_left_to_user"]
    if not terms:
        terms = [k for v in yaml.safe_load((HERE / "fitout_keywords.yaml").read_text()).values() for k in v]
    return sorted({t.lower() for t in terms})


def page_of(text: str, pos: int) -> int | None:
    marks = list(re.finditer(r"--- page (\d+) ---", text[:pos]))
    return int(marks[-1].group(1)) if marks else None


def fitout_candidates(limit_docs: int = 60) -> list[dict]:
    """SQL prefilter: documents of construction tenders that contain a fit-out phrase. One pass over the text."""
    kws = keywords()
    pattern = "|".join(re.escape(k) for k in kws)
    con = connect()
    rows = con.execute(f"""
        WITH w AS (SELECT tender_id, any_value(notice_ref) AS nref, any_value(url) AS url,
                          any_value(documents_url) AS durl, min(published_at) AS pub, any_value(buyer_name) AS buyer,
                          any_value(country) AS country, any_value(title) AS title
                   FROM hf_notices
                   WHERE list_has_any(list_transform(cpv_codes, lambda x: left(x, 2)), ['45','71'])
                   GROUP BY tender_id)
        SELECT d.tender_id, d.notice_ref, d.filename, d.text, w.url, w.durl, w.pub, w.buyer, w.country, w.title
        FROM hf_documents d JOIN w USING (tender_id)
        WHERE regexp_matches(lower(d.text), ?)
    """, [pattern]).fetchall()
    cands = []
    for tid, nref, fn, text, url, durl, pub, buyer, country, title in rows:
        low = text.lower()
        hits = [(m.start(), m.group(0)) for m in re.finditer(pattern, low)]
        snippets, last = [], -10_000
        for pos, kw in hits:
            if pos - last < 600:
                continue
            last = pos
            a, b = max(0, pos - 350), min(len(text), pos + 450)
            snippets.append({"page": page_of(text, pos), "keyword": kw, "text": text[a:b]})
            if len(snippets) == 3:
                break
        cands.append({"tender_id": str(tid), "notice_ref": nref, "filename": fn, "url": url, "documents_url": durl,
                      "published_at": pub, "buyer_name": buyer, "country": country, "title": title,
                      "n_hits": len(hits), "keywords": sorted({k for _, k in hits}), "snippets": snippets})
    # shortlist: phrases that name equipment or furniture first, then the number of hits; one document per tender
    item_re = re.compile(r"(?i)kalust|laite|laitteet|furniture|equipment|inventar|utrustning|utstyr|ausstattung|möbl|mobilier|av-|audio")
    cands.sort(key=lambda c: (-sum(bool(item_re.search(s["text"])) for s in c["snippets"]), -c["n_hits"]))
    seen, short = set(), []
    for c in cands:
        if c["tender_id"] in seen:
            continue
        seen.add(c["tender_id"])
        short.append(c)
    return short[:limit_docs]


def _norm(s: str) -> str:
    return " ".join(s.split()).lower()


def fitout_signals(cands: list[dict], dry_run: bool = False) -> tuple[list[Signal], dict]:
    text, version = load_prompt("cascade_fitout.v1")
    jobs = []
    for c in cands:
        snip = "\n\n".join(f"[page {s['page']}]\n{s['text']}" for s in c["snippets"])
        prompt = (text.replace("{{classes}}", ", ".join(ITEM_CLASSES)).replace("{{title}}", c["title"] or "")
                  .replace("{{snippets}}", snip))
        jobs.append(dict(tier="cheap", prompt=prompt, prompt_version=version, workstream="ws5", step="fitout_extract",
                         schema=FitoutExtract, max_tokens=900))
    stats = {"candidates": len(cands), "input_chars": sum(len(j["prompt"]) for j in jobs)}
    if dry_run:
        from backcast.llm.client import estimate_usd
        stats["estimate_usd"] = round(sum(estimate_usd("cheap", len(j["prompt"]), 400) for j in jobs), 4)
        return [], stats
    results = complete_many(jobs)
    out = []
    for c, res in zip(cands, results):
        if not res or not res.left_to_user:
            continue
        source_text = _norm(" ".join(s["text"] for s in c["snippets"]))
        items = [i for i in res.items if i.quote and _norm(i.quote) in source_text and i.item_class in ITEM_CLASSES]
        if not any(i.item_class != "other" or ITEM_WORDS.search(i.quote) for i in items):
            continue
        quote = items[0].quote.strip()
        url = c["url"] or c["documents_url"] or ""
        out.append(Signal(
            signal_id=_sid("fitout", c["notice_ref"], c["filename"]), family="permits_construction",
            source="hf_documents", url=url, public_date=c["published_at"].date() if hasattr(c["published_at"], "date") else c["published_at"],
            date_confidence="high", retrieved_at=NOW, language="und", title=f"Fit-out left to the user: {c['title'][:150]}",
            quote=quote, quote_en=res.quote_en or quote, buyer_name=c["buyer_name"], country=c["country"],
            kind="fitout_left_to_user", expected_purchase=", ".join(sorted({i.item_class for i in items})),
            product_classes=sorted({i.item_class for i in items}), cpv_guess=["39", "38", "33", "32"],
            extractor=f"cascade.signals/{version}",
            details_json=json.dumps({"notice_ref": c["notice_ref"], "tender_id": c["tender_id"], "filename": c["filename"],
                                     "documents_url": c["documents_url"], "keywords": c["keywords"],
                                     "items": [i.model_dump() for i in items]}, ensure_ascii=False, default=str)))
    stats["signals"] = len(out)
    return out, stats
