"""research.fi funding decisions -> papers_grants signals.

Source: the research.fi portal API (public Elasticsearch index behind https://research.fi, run by CSC).
Steps: fetch every funding decision approved since 2019 (EU funding excluded, CORDIS covers it),
resolve the funded organisation by business id against table `buyers`, run the deterministic
prefilter, send only the shortlist to the cheap tier (extract/grants.py), write signals/research_fi.

uv run python -m backcast.connectors.research_fi [--dry-run] [--no-llm]
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date, datetime

from backcast.config import value_tier
from backcast.connectors import http
from backcast.extract.buyer_match import buyer_index
from backcast.extract.lang import guess
from backcast.models import Signal
from backcast.prefilter.filters import buyer_type_ok, match_any

SOURCE = "research_fi"
API = "https://researchfi-api-production.2.rahtiapp.fi/portalapi/funding/_search"
RECORD_URL = "https://research.fi/en/results/funding/{}"
PAGE = 1000
FIELDS = [
    "projectId", "projectAcronym", "funderProjectNumber", "projectNameFi", "projectNameSv", "projectNameEn",
    "projectNameUnd", "projectDescriptionFi", "projectDescriptionSv", "projectDescriptionEn", "amount_in_EUR",
    "funderNameEn", "funderNameFi", "typeOfFundingNameEn", "typeOfFundingNameFi", "callProgrammeNameEn",
    "callProgrammeNameFi", "fundingApprovalDate", "fundingStartYear", "fundingEndDate", "fundingEndYear",
    "council", "fundingGroupPerson", "keywords",
]
LISTS = ["instruments", "lab_equipment", "lab_construction", "research_infrastructure"]
LANGS = ["fi", "sv", "en"]
INFRA_RX = re.compile(r"infrastru|firi\b|laitehank|equipment", re.I)


def fetch(since: str = "2019-01-01") -> tuple[list[dict], list[str]]:
    """All funding decisions approved on or after `since`. Returns (hits, errors). Cached on disk."""
    hits, errors, after = [], [], None
    while True:
        body = {"size": PAGE, "sort": [{"projectId": "asc"}], "_source": FIELDS, "query": {"bool": {
            "filter": [{"range": {"fundingApprovalDate": {"gte": since}}}],
            "must_not": [{"term": {"funderNameEn.keyword": "European Union"}}]}}}
        if after:
            body["search_after"] = after
        raw = http.fetch(SOURCE, API, method="POST", json=body, suffix=".json")
        if raw is None:
            errors.append(f"fetch failed after projectId {after}")
            break
        page = json.loads(raw)["hits"]["hits"]
        hits += page
        if len(page) < PAGE:
            break
        after = page[-1]["sort"]
    return hits, errors


def _txt(*vals: str | None) -> str:
    return next((v.strip() for v in vals if v and v.strip()), "")


def parse(hits: list[dict]) -> list[dict]:
    out = []
    for h in hits:
        s = h["_source"]
        pid = s["projectId"]
        own = [p for p in s.get("fundingGroupPerson") or [] if p.get("projectId") == pid] or \
              [p for p in s.get("fundingGroupPerson") or [] if p.get("fundedPerson") == 1]
        orgs, seen = [], set()
        for p in own:
            key = (p.get("consortiumOrganizationBusinessId"), p.get("consortiumOrganizationNameFi"))
            if key in seen or not any(key):
                continue
            seen.add(key)
            orgs.append({"business_id": key[0], "name": _txt(p.get("consortiumOrganizationNameFi"),
                         p.get("consortiumOrganizationNameEn")), "name_en": p.get("consortiumOrganizationNameEn"),
                         "role": p.get("roleInFundingGroup"), "share_eur": p.get("shareOfFundingInEur")})
        approval = (s.get("fundingApprovalDate") or "").strip()
        out.append({
            "project_id": pid, "acronym": (s.get("projectAcronym") or "").strip() or None,
            "funder_project_number": s.get("funderProjectNumber"),
            "title_fi": _txt(s.get("projectNameFi"), s.get("projectNameUnd")),
            "title_en": _txt(s.get("projectNameEn")), "title_sv": _txt(s.get("projectNameSv")),
            "desc_fi": _txt(s.get("projectDescriptionFi")), "desc_en": _txt(s.get("projectDescriptionEn")),
            "desc_sv": _txt(s.get("projectDescriptionSv")),
            "amount_eur": s.get("amount_in_EUR"), "funder": _txt(s.get("funderNameEn"), s.get("funderNameFi")),
            "funding_type_src": _txt(s.get("typeOfFundingNameEn"), s.get("typeOfFundingNameFi")),
            "call": _txt(s.get("callProgrammeNameEn"), s.get("callProgrammeNameFi")),
            "approval_date": approval if re.fullmatch(r"\d{4}-\d\d-\d\d", approval) else None,
            "start_year": s.get("fundingStartYear"), "end_date": (s.get("fundingEndDate") or "").strip() or None,
            "decision_maker": _txt(*(c.get("decisionMakerNameEn") for c in s.get("council") or [])),
            "orgs": orgs, "url": RECORD_URL.format(pid),
        })
    return out


def _sentences(text: str) -> list[str]:
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+", text) if x.strip()]


def best_sentence(text: str, langs: list[str]) -> str:
    """The first sentence with a prefilter hit, else the first sentence. Exact source text. A bare link is no sentence."""
    sents = [s for s in _sentences(text) if not re.fullmatch(r"https?://\S+", s)]
    for s in sents:
        if match_any(s, LISTS, langs):
            return s
    return sents[0] if sents else ""


def texts(r: dict) -> dict[str, dict[str, str]]:
    """{language: {"title": .., "desc": ..}} by the language of the text, not the field name.
    research.fi often puts English text in the Finnish fields (and the reverse)."""
    out: dict[str, dict[str, str]] = {}
    for part in ("title", "desc"):
        for field_lang in LANGS:
            t = r[f"{part}_{field_lang}"]
            if t and not re.fullmatch(r"https?://\S+", t):  # some records hold only a link
                out.setdefault(guess(t[:600]) or field_lang, {}).setdefault(part, t)
    return out


def quotes(r: dict) -> tuple[str, str, str, bool]:
    """(quote, language, quote_en, needs_translation). The quote is exact record text in one language:
    Finnish first, then Swedish, then English. quote_en is the record's own English text when it has some."""
    by = texts(r)
    lang = next((x for x in LANGS if x in by), "en")

    def q_of(x: str) -> str:
        d = by.get(x, {})
        return "\n".join(t for t in [d.get("title", ""), best_sentence(d.get("desc", ""), list(dict.fromkeys([x, "en"])))] if t)

    q = q_of(lang)
    if lang != "en" and "en" in by:
        return q, lang, q_of("en"), False
    return q, lang, q, lang != "en"


def title_en(r: dict) -> str:
    return texts(r).get("en", {}).get("title") or r["title_en"] or r["title_fi"] or r["title_sv"]


def prefilter(records: list[dict]) -> list[dict]:
    """Deterministic shortlist: a dataset buyer of a research type, and infrastructure funding or
    an instrument / lab keyword in the title or description. Adds `buyer`, `hits`, `infra`."""
    idx = buyer_index()
    short = []
    for r in records:
        buyer = None
        for o in r["orgs"]:
            bid, method, score = idx.resolve(o["name"], "FI", o["business_id"])
            if not bid and o.get("name_en"):
                bid, method, score = idx.resolve(o["name_en"], "FI")
            if bid:
                buyer = {"buyer_id": bid, "method": method, "score": score, "org": o, **idx.info[bid]}
                break
        if not buyer or not buyer_type_ok(buyer["buyer_type"], "papers_grants"):
            continue
        infra = bool(INFRA_RX.search(r["funding_type_src"] + " " + r["call"]))
        text = " ".join([r["title_fi"], r["title_en"], r["title_sv"], r["desc_fi"], r["desc_en"], r["desc_sv"]])
        hits = match_any(text, LISTS, LANGS)
        strong = {k: v for k, v in hits.items() if k in ("instruments", "lab_equipment", "lab_construction")}
        if infra or strong:
            short.append({**r, "buyer": buyer, "hits": hits, "infra": infra})
    return short


def to_signals(short: list[dict], extracts: dict[int, object] | None, retrieved_at: datetime,
               extractor: str) -> list[Signal]:
    extracts = extracts or {}
    out = []
    for r in short:
        ex = extracts.get(r["project_id"])
        if ex is not None and not ex.purchase_likely:
            continue  # the LLM read the text and found nothing to buy or build (e.g. a survey or data infrastructure)
        q, lang, qe, needs = quotes(r)
        qe_source = "record" if not needs else "none"
        if needs and ex is not None and ex.quote_en.strip():
            qe, needs, qe_source = ex.quote_en.strip(), False, "llm"
        if r["approval_date"]:
            pub, conf = date.fromisoformat(r["approval_date"]), "high"
        else:
            pub, conf = date(int(r["start_year"]), 1, 1), "low"
        ftype = ex.funding_type if ex is not None else ("research_infrastructure" if r["infra"] else "project")
        kind = "infrastructure_grant" if r["infra"] or ftype in ("research_infrastructure", "equipment") \
            else "research_grant"
        b = r["buyer"]
        details = {k: r[k] for k in ("project_id", "acronym", "funder_project_number", "funder", "funding_type_src",
                                     "call", "decision_maker", "approval_date", "start_year", "end_date",
                                     "amount_eur")}
        details.update(funding_type=ftype, lead_organisation=b["org"]["name"], org_role=b["org"]["role"],
                       org_share_eur=b["org"]["share_eur"], keyword_hits=r["hits"], buyer_match=b["method"],
                       buyer_match_score=b["score"], needs_translation=needs,
                       quote_en_source=qe_source if lang != "en" else "original",
                       instruments_named=ex.instruments_named if ex else [],
                       title_en=texts(r).get("en", {}).get("title"))
        title = title_en(r)
        out.append(Signal(
            signal_id=f"rfi:{r['project_id']}", family="papers_grants", source=SOURCE, url=r["url"],
            public_date=pub, date_confidence=conf, retrieved_at=retrieved_at, language=lang,
            title=(f"{r['acronym']}: " if r["acronym"] else "") + title[:180], quote=q, quote_en=qe,
            buyer_id=b["buyer_id"], buyer_name=b["org"]["name"], org_unit=(ex.org_unit or None) if ex else None,
            location=None, country="FI", kind=kind,
            expected_purchase=(ex.expected_purchase or None) if ex else None,
            cpv_guess=ex.cpv_guess if ex else [], product_classes=ex.product_classes if ex else [],
            value_tier=value_tier(r["amount_eur"]), extractor=extractor,
            details_json=json.dumps(details, ensure_ascii=False, default=str),
        ))
    return out


def grant_input(r: dict) -> dict:
    """Standard input for extract/grants.py."""
    q, _, _, needs = quotes(r)
    return {"id": r["project_id"], "funder": r["funder"], "funding_type_src": r["funding_type_src"],
            "call": r["call"], "amount_eur": r["amount_eur"], "org": r["buyer"]["org"]["name"],
            "title": title_en(r),
            "description": texts(r).get("en", {}).get("desc") or r["desc_en"] or r["desc_fi"] or r["desc_sv"],
            "quote": q if needs else None}


def run(dry_run: bool = False, use_llm: bool = True) -> dict:
    from backcast.db.store import write_table
    from backcast.extract import grants

    hits, errors = fetch()
    records = parse(hits)
    short = prefilter(records)
    llm_items = [grant_input(r) for r in short]
    report = {"candidates": len(records), "shortlist": len(short), "llm_items": len(llm_items) if use_llm else 0,
              "llm_share": round(len(llm_items) / max(len(records), 1), 4) if use_llm else 0.0,
              "errors": errors, "est_usd": round(grants.estimate(llm_items), 4) if use_llm else 0.0}
    if dry_run:
        return report
    extracts = grants.extract(llm_items) if use_llm else {}
    sigs = to_signals(short, extracts, datetime.now().replace(microsecond=0),
                      f"connectors.research_fi+{grants.PROMPT}" if use_llm else "connectors.research_fi")
    report["signals"] = write_table("signals", sigs, part=SOURCE)
    return report


if __name__ == "__main__":
    print(json.dumps(run(dry_run="--dry-run" in sys.argv, use_llm="--no-llm" not in sys.argv), indent=1))
