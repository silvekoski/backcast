"""CORDIS EU research projects (Horizon Europe and H2020 open data dumps) -> papers_grants signals.

Keeps projects with a participant that is a dataset buyer (university, research institute, hospital;
VAT number or name in the same country) and whose text passes the instruments or lab_construction
prefilter, or the research_infrastructure list for an INFRA funding scheme. The cheap tier reads only
that shortlist. One signal per matched participant with an EU contribution of EUR 100k or more.

public_date is the EC grant signature date (date_confidence "medium": CORDIS publishes the project
some weeks after signature, the exact first publication date is not in the dump). Without a signature
date, the project start date with "low".

uv run python -m backcast.connectors.cordis [--dry-run] [--no-llm]
"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
import zipfile
from collections import defaultdict
from datetime import date, datetime

from backcast.config import value_tier
from backcast.connectors import http
from backcast.extract.buyer_match import buyer_index
from backcast.models import Signal
from backcast.prefilter.filters import buyer_type_ok, match_any

SOURCE = "cordis"
DUMPS = {
    "HORIZON": "https://cordis.europa.eu/data/cordis-HORIZONprojects-csv.zip",
    "H2020": "https://cordis.europa.eu/data/cordis-h2020projects-csv.zip",
}
PROJECT_URL = "https://cordis.europa.eu/project/id/{}"
SINCE = "2018-01-01"          # signature or start on or after this date
MIN_EC_EUR = 100_000           # participant EU contribution for a signal
STRONG = ["instruments", "lab_construction"]
csv.field_size_limit(10**8)


def fetch() -> tuple[dict[str, bytes], list[str]]:
    out, errors = {}, []
    for fp, url in DUMPS.items():
        raw = http.fetch(SOURCE, url, timeout=600, suffix=".zip")
        if raw is None:
            errors.append(f"{fp}: download failed ({url})")
        else:
            out[fp] = raw
    return out, errors


def _rows(z: zipfile.ZipFile, name: str):
    f = next(i.filename for i in z.infolist() if i.filename.endswith(name))
    with z.open(f) as fh:
        yield from csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8"), delimiter=";")


def _num(s: str | None) -> float | None:
    try:
        return float((s or "").replace(",", "."))
    except ValueError:
        return None


def parse(dumps: dict[str, bytes]) -> tuple[list[dict], dict[str, list[dict]]]:
    """(projects in the window, participants by project id). Companies (PRC) are dropped."""
    projects, orgs = [], defaultdict(list)
    for fp, raw in dumps.items():
        z = zipfile.ZipFile(io.BytesIO(raw))
        for p in _rows(z, "project.csv"):
            d = p.get("ecSignatureDate") or p.get("startDate") or ""
            if d[:10] < SINCE:
                continue
            projects.append({
                "id": p["id"], "acronym": p.get("acronym"), "title": (p.get("title") or "").strip(),
                "objective": (p.get("objective") or "").strip(), "keywords": p.get("keywords") or "",
                "start": p.get("startDate") or None, "end": p.get("endDate") or None,
                "signature": (p.get("ecSignatureDate") or "")[:10] or None, "status": p.get("status"),
                "total_cost": _num(p.get("totalCost")), "ec_max": _num(p.get("ecMaxContribution")),
                "scheme": p.get("fundingScheme") or "", "topics": p.get("topics") or "",
                "call": p.get("masterCall") or "", "programme": fp, "legal_basis": p.get("legalBasis") or "",
            })
        keep = {p["id"] for p in projects}
        for o in _rows(z, "organization.csv"):
            if o["projectID"] in keep and o.get("activityType") != "PRC":
                orgs[o["projectID"]].append({
                    "name": o.get("name") or "", "short": o.get("shortName") or "", "vat": o.get("vatNumber") or "",
                    "country": o.get("country") or "", "nuts": o.get("nutsCode") or None, "role": o.get("role"),
                    "activity": o.get("activityType"), "ec": _num(o.get("netEcContribution")) or _num(o.get("ecContribution")),
                    "city": o.get("city"),
                })
    return projects, orgs


def _sentences(text: str) -> list[str]:
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+", text) if x.strip()]


def prefilter(projects: list[dict], orgs: dict[str, list[dict]]) -> list[dict]:
    idx, cache = buyer_index(), {}
    short = []
    for p in projects:
        text = " ".join([p["title"], p["objective"], p["keywords"]])
        hits = match_any(text, STRONG + ["research_infrastructure"], ["en"])
        infra = "INFRA" in (p["scheme"] + p["topics"] + p["legal_basis"]).upper()
        if not (set(hits) & set(STRONG) or (infra and hits)):
            continue
        matched = []
        for o in orgs.get(p["id"], []):
            k = (o["name"], o["country"], o["vat"])
            if k not in cache:
                cache[k] = idx.resolve(o["name"], o["country"], o["vat"] or None)
            bid, method, score = cache[k]
            if bid and buyer_type_ok(idx.info[bid]["buyer_type"], "papers_grants") and (o["ec"] or 0) >= MIN_EC_EUR:
                matched.append({**o, "buyer_id": bid, "method": method, "score": score, **{
                    "buyer_type": idx.info[bid]["buyer_type"], "buyer_name": idx.info[bid]["name"]}})
        if matched:
            short.append({**p, "hits": hits, "infra": infra, "matched": matched})
    return short


def quote(p: dict) -> str:
    sents = _sentences(p["objective"])
    best = next((s for s in sents if match_any(s, STRONG + ["research_infrastructure"], ["en"])), sents[0] if sents else "")
    return "\n".join(x for x in [p["title"], best] if x)


def grant_input(p: dict) -> dict:
    lead = max(p["matched"], key=lambda o: o["ec"] or 0)
    return {"id": p["id"], "source": "CORDIS (EU research projects)", "funder": f"European Commission ({p['programme']})",
            "funding_type_src": p["scheme"], "call": p["call"], "amount_eur": p["ec_max"], "org": lead["name"],
            "title": p["title"], "description": p["objective"], "quote": None}


def to_signals(short: list[dict], extracts: dict | None, retrieved_at: datetime, extractor: str) -> list[Signal]:
    extracts = extracts or {}
    out = []
    for p in short:
        ex = extracts.get(p["id"])
        if ex is not None and not ex.purchase_likely:
            continue
        if p["signature"]:
            pub, conf, basis = date.fromisoformat(p["signature"]), "medium", "ec_signature_date"
        else:
            pub, conf, basis = date.fromisoformat(p["start"][:10]), "low", "project_start"
        q = quote(p)
        ftype = ex.funding_type if ex is not None else ("research_infrastructure" if p["infra"] else "project")
        kind = "eu_project"
        for o in p["matched"]:
            details = {k: p[k] for k in ("id", "acronym", "programme", "scheme", "call", "topics", "start", "end",
                                         "signature", "total_cost", "ec_max", "status")}
            details.update(date_basis=basis, funding_type=ftype, participant=o["name"], participant_role=o["role"],
                           participant_ec_eur=o["ec"], participant_city=o["city"], buyer_match=o["method"],
                           buyer_match_score=o["score"], keyword_hits=p["hits"],
                           n_matched_participants=len(p["matched"]),
                           instruments_named=ex.instruments_named if ex else [])
            out.append(Signal(
                signal_id=f"cordis:{p['id']}:{o['buyer_id']}", family="papers_grants", source=SOURCE,
                url=PROJECT_URL.format(p["id"]), public_date=pub, date_confidence=conf, retrieved_at=retrieved_at,
                language="en", title=f"{p['acronym']}: {p['title']}"[:200], quote=q, quote_en=q,
                buyer_id=o["buyer_id"], buyer_name=o["name"], org_unit=(ex.org_unit or None) if ex else None,
                location=o["nuts"], country="EL" if o["country"] == "GR" else o["country"], kind=kind,
                expected_purchase=(ex.expected_purchase or None) if ex else None,
                cpv_guess=ex.cpv_guess if ex else [], product_classes=ex.product_classes if ex else [],
                value_tier=value_tier(o["ec"]), extractor=extractor,
                details_json=json.dumps(details, ensure_ascii=False, default=str),
            ))
    return out


def run(dry_run: bool = False, use_llm: bool = True) -> dict:
    from backcast.db.store import write_table
    from backcast.extract import grants

    dumps, errors = fetch()
    projects, orgs = parse(dumps)
    short = prefilter(projects, orgs)
    inputs = [grant_input(p) for p in short]
    report = {"candidates": len(projects), "shortlist": len(short), "llm_items": len(inputs) if use_llm else 0,
              "llm_share": round(len(inputs) / max(len(projects), 1), 4) if use_llm else 0.0, "errors": errors,
              "est_usd": round(grants.estimate(inputs, "extract_grant.v2"), 4) if use_llm else 0.0}
    if dry_run:
        return report
    extracts = grants.extract(inputs, "extract_grant.v2", step="cordis_extract") if use_llm else {}
    sigs = to_signals(short, extracts, datetime.now().replace(microsecond=0),
                      "connectors.cordis+extract_grant.v2" if use_llm else "connectors.cordis")
    report["signals"] = write_table("signals", sigs, part=SOURCE)
    return report


if __name__ == "__main__":
    print(json.dumps(run(dry_run="--dry-run" in sys.argv, use_llm="--no-llm" not in sys.argv), indent=1))
