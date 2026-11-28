"""Installed base and paper signals from verified paper extractions (ws3).

installed_base/main: one row per organisation, instrument class, brand and model.
signals/openalex: instrument_seen, instrument_aging and new_method (family papers_grants).
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

import yaml

from backcast.config import ROOT, path
from backcast.db.store import write_table
from backcast.extract import papers as ex
from backcast.models import InstalledBase, Signal

OUT = path("data") / "papers"
LIFETIMES = ROOT / "config" / "lifetimes.yaml"
EXTRACTOR = f"backcast.papers.installed_base/{ex.PROMPT}"
CURRENT_YEAR = 2026
# coarse CPV guess per class. shortcut: prefixes only where the class maps cleanly, else 38000000
CPV = {"light_microscope": ["38510000"], "confocal_microscope": ["38510000"], "electron_microscope": ["38511000"],
       "mass_spectrometer": ["38433100"], "chromatography": ["38432200"], "spectrometer": ["38433000"],
       "nmr": ["38433000"], "imaging_mri": ["33113000"], "imaging_ct": ["33115000"], "imaging_xray": ["33111000"]}


def lifetimes() -> dict:
    return yaml.safe_load(LIFETIMES.read_text())


def _sid(*parts: str) -> str:
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:16]


def _attribute(s: dict, facility: str | None, by_inst: dict[str, dict]) -> dict | None:
    """The dataset buyer that holds the instrument: the queried institution when the corresponding
    (else last) author or the facility points to it, else another dataset buyer of a corresponding author."""
    cand = list(s["corresponding_institution_ids"])
    if not cand:
        cand = [i for a in s["authors"] if a["position"] == "last" for i, _ in a["institutions"]]
    queried = next((b for b in by_inst.values() if b["buyer_id"] == s["queried_buyer"]), None)
    if queried:
        names = [queried.get("city"), queried.get("openalex_name")]
        fac = (facility or "").lower()
        if queried["openalex_id"] in cand or any(n and n.lower() in fac for n in names):
            return queried
    return next((by_inst[i] for i in cand if i in by_inst), None)


def mentions(snippets: list[dict], extracts: dict[str, dict], by_inst: dict[str, dict]) -> tuple[list, list]:
    """Verified instrument mentions and new-method items, each tied to a buyer."""
    out, methods = [], []
    for s in snippets:
        e = extracts.get(s["id"])
        if not e:
            continue
        grant_ids = sorted({g["grant_number"] for g in e["grants"] if g.get("grant_number")}
                           | set(s.get("award_ids") or []) | {a["award_id"] for a in s["awards"] if a.get("award_id")})
        base = {"work": s, "grant_ids": grant_ids, "funders": sorted({g["funder"] for g in e["grants"]}
                                                                    | {a["funder"] for a in s["awards"] if a.get("funder")}),
                "lab_head": e.get("lab_head"), "topic": e.get("topic") or s.get("topic")}
        for ins in e["instruments"]:
            quote = ex.verify_quote(ins["quote"], s["methods_sents"])
            if not quote:
                continue
            buyer = _attribute(s, ins.get("facility"), by_inst)
            if not buyer:
                continue
            # the LLM brand wins; the quote can name a second brand (camera, light source)
            brand = ex.brand_of(ins.get("brand")) or (ins.get("brand") or "").strip() or ex.brand_of(quote)
            out.append({**base, "buyer": buyer, "quote": quote, "brand": brand or None,
                        "model": ex.clean_model(ins.get("model")),
                        "cls": ins["instrument_class"], "facility": ins.get("facility")})
        if e.get("new_method") and e.get("new_method_quote"):
            src = s["methods_sents"] + ex.sentences(s["abstract"])
            quote = ex.verify_quote(e["new_method_quote"], src)
            buyer = _attribute(s, None, by_inst)
            if quote and buyer:
                methods.append({**base, "buyer": buyer, "quote": quote, "method": e["new_method"],
                                "cls": e.get("new_method_class")})
    return out, methods


def _merge_models(keys: set[str]) -> dict[str, str]:
    """Group model keys of one brand and class.
    1. A variant goes to its shortest base model: a key with a digit that starts it ('ti2e' -> 'ti2').
    2. Else a short key goes to its only longer variant ('780' -> 'lsm780'). Ambiguous keys stay."""
    out = {}
    for k in keys:
        bases = [o for o in keys if o != k and re.search(r"\d", o) and k.startswith(o) and k[len(o)].isalpha()]
        if bases:
            out[k] = min(bases, key=len)
    for k in keys - set(out) - set(out.values()):
        longer = [o for o in keys if o != k and len(k) >= 2 and k in o]
        out[k] = out.get(longer[0], longer[0]) if len(longer) == 1 else k
    return {k: out.get(k, k) for k in keys}


def _groups(ms: list[dict]) -> tuple[dict[tuple, list], dict[tuple, int]]:
    """Mentions grouped by (buyer, class, brand, merged model key), and the fleet size per (buyer, class, brand)."""
    groups: dict[tuple, list] = defaultdict(list)
    keys_by_brand: dict[tuple, set] = defaultdict(set)
    for m in ms:
        keys_by_brand[(m["buyer"]["buyer_id"], m["cls"], m["brand"])].add(ex.model_key(m["model"]))
    merged = {k: _merge_models(v) for k, v in keys_by_brand.items()}
    for m in ms:
        bk = (m["buyer"]["buyer_id"], m["cls"], m["brand"])
        groups[bk + (merged[bk][ex.model_key(m["model"])],)].append(m)
    # K16 fleet rule: distinct known models of one brand in one class at one organisation
    # a generic key inside two longer ones ('lsm' in 'lsm780' and 'lsm880') is not a model of its own
    fleet = {bk: len({k for k in set(v.values()) if k and not any(k != o and k in o for o in v.values())})
             for bk, v in merged.items()}
    return groups, fleet


def installed_base(ms: list[dict], as_of: date | None = None) -> list[InstalledBase]:
    """Aggregate mentions published before `as_of` (all when None) into installed_base rows."""
    life = lifetimes()
    now = as_of.year if as_of else CURRENT_YEAR
    ms = [m for m in ms if not as_of or (m["work"]["publication_date"] or "9999") < as_of.isoformat()]
    groups, fleet = _groups(ms)
    rows = []
    for (buyer_id, cls, brand, mkey), g in groups.items():
        years = [m["work"]["year"] for m in g]
        papers = {m["work"]["id"]: m for m in sorted(g, key=lambda m: m["work"]["publication_date"] or "")}
        first = min(years)
        lifetime = life["classes"].get(cls, life["default"])
        fc = max(1, fleet[(buyer_id, cls, brand)]) if brand else 1
        model = Counter(m["model"] for m in g if m["model"]).most_common(1)
        lab = Counter(m["facility"] for m in g if m["facility"]).most_common(1)
        rows.append(InstalledBase(
            ib_id=_sid(buyer_id, cls, brand or "", mkey), buyer_id=buyer_id,
            org_name=g[0]["buyer"]["openalex_name"] or g[0]["buyer"]["name"], lab=lab[0][0] if lab else None,
            instrument_class=cls, brand=brand, model=model[0][0] if model else None,
            first_year=first, last_year=max(years), n_mentions=len(papers),
            fleet_count=fc, fleet_advantage=fc >= 2, likely_age_years=now - first,
            replacement_due_year=first + lifetime,
            evidence_json=json.dumps([{"url": m["work"]["fulltext_url"] or m["work"]["doi"], "doi": m["work"]["doi"],
                                       "year": m["work"]["year"], "date": m["work"]["publication_date"],
                                       "quote": m["quote"], "source": "openalex"} for m in papers.values()][:12],
                                     ensure_ascii=False)))
    return rows


def _signal(m: dict, kind: str, title: str, details: dict, cls: str | None, quote: str | None = None) -> Signal:
    w = m["work"]
    lang = w.get("language") or "en"
    q = quote or m["quote"]
    return Signal(
        signal_id=f"openalex:{kind}:{_sid(w['id'], kind, title)}", family="papers_grants", source="openalex",
        url=(w["fulltext_url"] if w.get("quote_source") == "methods" and w.get("fulltext_url") else None)
        or w["doi"] or f"https://openalex.org/{w['id']}",
        public_date=date.fromisoformat(w["publication_date"]),
        date_confidence="low" if w["publication_date"].endswith("-01-01") else "medium",  # 1 January is often year-only
        retrieved_at=datetime.now().replace(microsecond=0), language=lang, title=title[:160], quote=q, quote_en=q,
        buyer_id=m["buyer"]["buyer_id"], buyer_name=m["buyer"]["openalex_name"] or m["buyer"]["name"],
        org_unit=m.get("facility"), country=m["buyer"]["country"], kind=kind,
        expected_purchase=f"{cls} replacement or upgrade" if kind != "new_method" and cls else
        (f"{cls} for a new method" if cls else None),
        cpv_guess=CPV.get(cls or "", ["38000000"]), product_classes=[cls] if cls else [], extractor=EXTRACTOR,
        details_json=json.dumps({
            "doi": w["doi"], "openalex_id": w["id"], "paper_title": w["title"], "year": w["year"],
            "grant_ids": m["grant_ids"], "funders": m["funders"], "lab_head": m["lab_head"], "topic": m["topic"],
            "corresponding_authors": [a["name"] for a in w["authors"] if a["corresponding"]],
            "last_author": next((a["name"] for a in w["authors"] if a["position"] == "last"), None),
            "fulltext_origin": w.get("fulltext_origin"), "quote_section": w.get("quote_source"),
            "needs_translation": lang != "en", **details}, ensure_ascii=False))


def signals(ms: list[dict], methods: list[dict], rows: list[InstalledBase]) -> list[Signal]:
    life = lifetimes()
    out: dict[str, Signal] = {}
    for m in ms:
        if not m["work"].get("publication_date"):
            continue
        name = " ".join(x for x in (m["brand"], m["model"]) if x) or m["cls"]
        s = _signal(m, "instrument_seen", f"{name} ({m['cls']}) in methods, {m['buyer']['openalex_name']}",
                    {"brand": m["brand"], "model": m["model"], "instrument_class": m["cls"], "facility": m["facility"]},
                    m["cls"])
        out[s.signal_id] = s
    # instrument_aging: one signal per confirming paper that already shows the instrument near its
    # replacement window. At any as-of date the newest visible one is "the latest confirming paper".
    groups, _ = _groups(ms)
    by_ib = {r.ib_id: r for r in rows}
    for (buyer_id, cls, brand, mkey), g in groups.items():
        r = by_ib.get(_sid(buyer_id, cls, brand or "", mkey))
        if r is None:
            continue
        seen_papers: set[str] = set()
        for m in sorted(g, key=lambda m: m["work"]["publication_date"] or ""):
            w = m["work"]
            if not w.get("publication_date") or w["id"] in seen_papers:
                continue
            seen_papers.add(w["id"])
            if r.replacement_due_year > w["year"] + life["aging_margin_years"]:
                continue
            name = " ".join(x for x in (r.brand, r.model) if x) or r.instrument_class
            s = _signal(m, "instrument_aging", f"{name} at {r.org_name}: first seen {r.first_year}, "
                        f"replacement due {r.replacement_due_year} (assumed lifetime)",
                        {"ib_id": r.ib_id, "brand": r.brand, "model": r.model, "instrument_class": r.instrument_class,
                         "first_year": r.first_year, "last_year_at_signal": w["year"],
                         "n_mentions_at_signal": len(seen_papers), "age_at_signal_years": w["year"] - r.first_year,
                         "likely_age_years": r.likely_age_years, "replacement_due_year": r.replacement_due_year,
                         "lifetime_years_assumed": r.replacement_due_year - r.first_year,
                         "lifetime_is_assumption": True, "fleet_count": r.fleet_count,
                         "fleet_advantage": r.fleet_advantage}, r.instrument_class)
            out[s.signal_id] = s
    for m in methods:
        if m["work"].get("publication_date"):
            s = _signal(m, "new_method", f"New method at {m['buyer']['openalex_name']}: {m['method']}",
                        {"new_method": m["method"], "needs_class": m["cls"]}, m["cls"])
            out[s.signal_id] = s
    return list(out.values())


def deep_case(ms: list[dict], snippets: list[dict]) -> dict:
    """9.3: University of Turku papers whose methods name a Nikon Ti2, and the installed base as of 2026-01-01."""
    papers = {}
    for s in snippets:
        if s["queried_buyer"] != "FI-2458963":
            continue
        for q in s["methods_sents"]:
            if "nikon" in q.lower() and ("ti2" in q.lower() or "ti-2" in q.lower()):
                papers.setdefault(s["id"], {"doi": s["doi"], "year": s["year"], "date": s["publication_date"],
                                            "title": s["title"], "quote": q, "url": s["fulltext_url"] or s["doi"],
                                            "section": s["quote_source"]})
    turku = [m for m in ms if m["buyer"]["buyer_id"] == "FI-2458963"]
    rows_2026 = [r.model_dump() for r in installed_base(turku, as_of=date(2026, 1, 1))
                 if r.brand == "Nikon" and "ti2" in ex.model_key(r.model)]
    return {"papers": sorted(papers.values(), key=lambda p: p["date"] or ""), "installed_base_as_of_2026_01_01": rows_2026}


def version_date(s: dict) -> None:
    """A preprint PDF can be a later version than the OpenAlex date ('/early/2019/02/25/' on bioRxiv).
    The quote is public from the version date, so the work takes the later date."""
    m = re.search(r"/early/(\d{4})/(\d{2})/(\d{2})/", s.get("fulltext_url") or "")
    if m and s.get("fulltext_origin") == "oa_pdf" and "-".join(m.groups()) > (s["publication_date"] or ""):
        s["openalex_publication_date"] = s["publication_date"]
        s["publication_date"], s["year"] = "-".join(m.groups()), int(m.group(1))


def build_all(snippets: list[dict], resolved: list[dict]) -> dict:
    for s in snippets:
        version_date(s)
    by_inst = {b["openalex_id"]: b for b in resolved if b.get("openalex_id")}
    ext_file = OUT / "extractions.jsonl"
    extracts = {}
    if ext_file.exists():
        for line in ext_file.read_text().splitlines():
            d = json.loads(line)
            if d["extract"]:
                extracts[d["id"]] = d["extract"]
    ms, methods = mentions(snippets, extracts, by_inst)
    rows = installed_base(ms)
    sigs = signals(ms, methods, rows)
    n_ib = write_table("installed_base", rows, part="main")
    n_sig = write_table("signals", sigs, part="openalex")
    case = deep_case(ms, snippets)
    (OUT / "deep_case_9_3.json").write_text(json.dumps(case, indent=1, ensure_ascii=False, default=str))
    return {"extractions": len(extracts), "verified_mentions": len(ms), "installed_base_rows": n_ib,
            "fleet_rows": sum(r.fleet_advantage for r in rows), "signals": n_sig,
            "signals_by_kind": Counter(s.kind for s in sigs), "deep_case_papers": len(case["papers"]),
            "deep_case_rows_2026": len(case["installed_base_as_of_2026_01_01"])}
