"""Older TED notices (2016-01-01 to 2025-11-30) from the TED API.

Writes table parts notices/ted_api, buyers/ted_api and signals/contract_clock_ted.
Run: uv run python -m backcast.connectors.ted_history
"""
from __future__ import annotations

import json
import re
from collections import Counter
from datetime import date, datetime, timedelta

from bs4 import BeautifulSoup

from backcast.config import value_tier
from backcast.connectors import ted_api
from backcast.connectors.contract_clock import signals_from_notices
from backcast.connectors.hf_dataset import EUR_RATES, LANGUAGE
from backcast.connectors.http import fetch
from backcast.db.store import connect, table_path, write_table
from backcast.linker.buyers import normalize_name, normalize_reg, resolve
from backcast.models import Buyer, Notice

START, END = "20160101", "20251130"
FIELDS = [
    "publication-number", "publication-date", "notice-type", "notice-title", "title-proc", "description-proc",
    "description-lot", "buyer-name", "buyer-identifier", "buyer-country", "classification-cpv", "winner-name",
    "total-value", "total-value-cur", "contract-conclusion-date", "duration-period-value-lot",
    "duration-period-unit-lot", "contract-duration-start-date-lot", "contract-duration-end-date-lot",
    "deadline-receipt-tender-date-lot", "procedure-identifier", "procedure-type", "place-of-performance",
    "main-activity", "buyer-legal-type",
]
_D = f" AND publication-date >= {START} AND publication-date <= {END}"
_HOSP = ("Helsingin ja Uudenmaan sairaanhoitopiiri", "HUS-yhtymä", "Varsinais-Suomen sairaanhoitopiiri",
         "Pirkanmaan sairaanhoitopiiri", "Pohjois-Pohjanmaan sairaanhoitopiiri", "Pohjois-Savon sairaanhoitopiiri",
         "hyvinvointialue")
# Deep case buyers (spec section 9): Y-tunnus plus Finnish and English names, every CPV.
DEEP_REG_IDS = ["2844561-8", "2268637-3", "0313471-7", "0245896-3"]
DEEP_NAMES = ["Tampere University", "Tampereen yliopisto", "Suomen Yliopistokiinteistöt",
              "University Properties of Finland", "Helsingin yliopisto", "University of Helsinki",
              "Turun yliopisto", "University of Turku"]
QUERIES = {
    "deep": "(buyer-identifier IN (" + " ".join(f'"{r}"' for r in DEEP_REG_IDS) + ") OR "
            + " OR ".join(f'buyer-name ~ "{n}"' for n in DEEP_NAMES) + ")" + _D,
    "universities": 'buyer-country = FIN AND (buyer-name ~ "yliopisto" OR buyer-name ~ "university")'
                    " AND classification-cpv IN (33* 38* 39* 45*)" + _D,
    # Hospitals: medical equipment, lab, furniture and works only. Consumables (3314) and corrections are left out.
    "hospitals": "buyer-country = FIN AND (" + " OR ".join(f'buyer-name ~ "{n}"' for n in _HOSP) + ")"
                 " AND classification-cpv IN (331* 38* 391* 45*) AND NOT classification-cpv = 3314*"
                 " AND notice-type NOT IN (corr can-modif)" + _D,
}
# Known notices that are older than the TED API coverage (FIN notices start in late 2016): read the XML.
XML_ONLY = ["212960-2016"]

ISO3 = {"FIN": "FI", "SWE": "SE", "NOR": "NO", "DNK": "DK", "DEU": "DE", "FRA": "FR", "ITA": "IT", "ESP": "ES",
        "PRT": "PT", "NLD": "NL", "BEL": "BE", "LUX": "LU", "AUT": "AT", "CHE": "CH", "POL": "PL", "CZE": "CZ",
        "SVK": "SK", "SVN": "SI", "HRV": "HR", "HUN": "HU", "ROU": "RO", "BGR": "BG", "GRC": "EL", "CYP": "CY",
        "MLT": "MT", "IRL": "IE", "GBR": "GB", "EST": "EE", "LVA": "LV", "LTU": "LT", "ISL": "IS", "LIE": "LI"}
ISO2 = {v: k for k, v in ISO3.items()}
LANG3 = {"fi": "fin", "sv": "swe", "en": "eng", "de": "deu", "fr": "fra", "es": "spa", "it": "ita", "nl": "nld",
         "pl": "pol", "pt": "por", "da": "dan", "no": "nor", "cs": "ces", "et": "est", "lv": "lav", "lt": "lit",
         "hu": "hun", "ro": "ron", "sk": "slk", "sl": "slv", "hr": "hrv", "bg": "bul", "el": "ell", "is": "isl"}
LANG2 = {v: k for k, v in LANG3.items()}
_UNIT_DAYS = {"DAY": 1, "WEEK": 7, "MONTH": 30.44, "YEAR": 365.25}


def notice_type(code: str) -> str:
    """TED notice-type code to the dataset vocabulary. VEAT counts as prior_info, as in the dataset."""
    code = code or ""
    if code.startswith(("cn", "pin-cfc")) or code in ("qu-sy", "subco"):
        return "competition"
    if code.startswith("pin") or code in ("pmc", "veat"):
        return "prior_info"
    if code in ("can-modif", "corr"):
        return "modification"
    if code.startswith("can"):
        return "award"
    return "unknown"


def _texts(v, lang3: str) -> list[str]:
    """TED multilingual value (dict of lang to str or list, a list, or a str) in the preferred language."""
    if isinstance(v, dict):
        v = v.get(lang3) or v.get("eng") or next(iter(v.values()), None)
    if v is None:
        return []
    return [x for x in (v if isinstance(v, list) else [v]) if x]


def _lang_of(v, lang3: str) -> str | None:
    if isinstance(v, dict):
        k = lang3 if lang3 in v else "eng" if "eng" in v else next(iter(v), None)
        return LANG2.get(k)
    return None


def _d(s) -> date | None:
    if isinstance(s, list):
        s = min(s) if s else None
    try:
        return date.fromisoformat(s[:10]) if s else None
    except ValueError:
        return None


def _duration_days(values, units) -> int | None:
    best = None
    for v, u in zip(values or [], units or []):
        try:
            d = round(float(v) * _UNIT_DAYS[u.upper()])
        except (KeyError, ValueError, AttributeError):
            continue
        best = max(best or 0, d)
    return best


def _eur(value, cur) -> float | None:
    cur = (cur[0] if isinstance(cur, list) and cur else cur) or "EUR"
    try:
        return float(value) * EUR_RATES[cur] if value is not None and cur in EUR_RATES else None
    except (TypeError, ValueError):
        return None


def to_notice(item: dict, durations: dict[str, int] | None = None) -> dict | None:
    """One TED API search item to a Notice dict (origin ted_api). `durations` maps procedure-identifier to the
    contract duration of its call, for awards that do not repeat it. Returns None without a date."""
    pub = item.get("publication-number")
    published = _d(item.get("publication-date"))
    if not pub or not published:
        return None
    country = ISO3.get((item.get("buyer-country") or ["?"])[0], (item.get("buyer-country") or ["??"])[0][:2])
    lang3 = LANG3.get(LANGUAGE.get(country, "en"), "eng")
    titles = _texts(item.get("notice-title"), lang3)
    desc = _texts(item.get("description-proc"), lang3) or _texts(item.get("description-lot"), lang3)
    names = _texts(item.get("buyer-name"), lang3)
    ntype = notice_type(item.get("notice-type"))
    start = _d(item.get("contract-duration-start-date-lot")) or _d(item.get("contract-conclusion-date"))
    end = _d(max(item.get("contract-duration-end-date-lot") or [""]) or None)
    dur = _duration_days(item.get("duration-period-value-lot"), item.get("duration-period-unit-lot"))
    if dur is None and durations:
        dur = durations.get(item.get("procedure-identifier"))
    if end is None and start and dur and ntype == "award":
        end = start + timedelta(days=dur)
    value = _eur(item.get("total-value"), item.get("total-value-cur"))
    winners = sorted({w for w in _texts(item.get("winner-name"), lang3)})
    return dict(
        notice_ref=f"ted:{country}:{pub}", tender_id=f"ted:{pub}", notice_type=ntype, published_at=published,
        source="ted", origin="ted_api", country=country,
        language=_lang_of(item.get("notice-title"), lang3) or LANGUAGE.get(country),
        title=titles[0] if titles else "", description=desc[0] if desc else None,
        buyer_name=names[0] if names else None, buyer_raw_id=(item.get("buyer-identifier") or [None])[0],
        procedure_type=item.get("procedure-type"),
        cpv_codes=list(dict.fromkeys(item.get("classification-cpv") or [])),
        nuts_codes=[p for p in dict.fromkeys(item.get("place-of-performance") or []) if p[:2] == country and p not in ISO3],
        value_eur=value, value_tier=value_tier(value),
        deadline=_d(item.get("deadline-receipt-tender-date-lot")), url=ted_api.notice_url(pub),
        contract_start=start, contract_end=end, contract_duration_days=dur, award_companies=winners,
        activities=item.get("main-activity"), legal_types=item.get("buyer-legal-type"),
        procedure_identifier=item.get("procedure-identifier"),
    )


# --------------------------------------------------------------------------- Formex XML (pre-eForms notices)

def _txt(node) -> str | None:
    return re.sub(r"\s+", " ", node.get_text(" ", strip=True)) if node else None


def formex(pub: str) -> dict | None:
    """Fields from the public TED XML of an old (Formex R2.0.9) notice. Returns None if the fetch fails."""
    raw = fetch("ted_web", f"https://ted.europa.eu/en/notice/{pub}/xml", suffix=".xml")
    if not raw:
        return None
    s = BeautifulSoup(raw, "xml")
    form = s.find("FORM_SECTION")
    form = next((c for c in form.children if getattr(c, "name", None)), None) if form else None
    if form is None:
        return None
    body = form.find("ADDRESS_CONTRACTING_BODY")
    obj = form.find("OBJECT_CONTRACT")
    lot = obj.find("OBJECT_DESCR") if obj else None
    dur = lot.find("DURATION") if lot else None
    dur_days = None
    if dur and dur.get("TYPE") and _txt(dur):
        try:
            dur_days = round(float(_txt(dur)) * _UNIT_DAYS[dur["TYPE"].upper()])
        except (KeyError, ValueError):
            pass
    contractors = sorted({_txt(c.find("OFFICIALNAME")) for c in form.find_all("ADDRESS_CONTRACTOR")
                          if c.find("OFFICIALNAME")})
    bids = [int(_txt(b)) for b in form.find_all("NB_TENDERS_RECEIVED") if (_txt(b) or "").isdigit()]
    concl = [_txt(c) for c in form.find_all("DATE_CONCLUSION_CONTRACT")]
    prev = form.find("NOTICE_NUMBER_OJ")
    m = re.search(r"(\d{4})/S \d+-(\d+)", _txt(prev) or "") if prev else None
    val = form.find("VAL_TOTAL") or form.find("VAL_OBJECT")
    td = _txt(s.find("TD_DOCUMENT_TYPE")) or ""
    pub_d = _txt(s.find("DATE_PUB"))
    return dict(
        ojs=_txt(s.find("NO_DOC_OJS")),
        published_at=date(int(pub_d[:4]), int(pub_d[4:6]), int(pub_d[6:8])) if pub_d else None,
        doc_type=td, language=(form.get("LG") or "").lower() or None,
        notice_type=("award" if "award" in td.lower() else "competition" if td.lower().startswith("contract notice")
                     else "prior_info" if "prior information" in td.lower() or "ex ante" in td.lower()
                     else "modification" if "corrigendum" in td.lower() or "modification" in td.lower()
                     else "unknown"),
        buyer_name=_txt(body.find("OFFICIALNAME")) if body else None,
        buyer_raw_id=_txt(body.find("NATIONALID")) if body else None,
        country=(body.find("COUNTRY") or {}).get("VALUE") if body else None,
        title=_txt(obj.find("TITLE")) if obj else None,
        description=_txt(obj.find("SHORT_DESCR", recursive=False)) if obj else None,
        cpv_codes=list(dict.fromkeys(c["CODE"] for c in obj.find_all("CPV_CODE"))) if obj else [],
        value_eur=_eur(_txt(val), val.get("CURRENCY")) if val else None,
        duration_days=dur_days, contract_start=_d(min(concl)) if concl else None,
        award_companies=contractors, bids_min=min(bids) if bids else None,
        deadline=_d(_txt(form.find("DATE_RECEIPT_TENDERS"))),
        prev_pub=f"{int(m.group(2))}-{m.group(1)}" if m else None,  # "2016/S 120-212960" -> "212960-2016"
    )


def enrich(row: dict, fx: dict) -> dict:
    """Overwrite the generic API title ("Suomi-Oulu: <CPV label>") and empty fields with the XML values."""
    for k in ("title", "description", "buyer_raw_id", "deadline", "contract_start", "bids_min"):
        if fx.get(k):
            row[k] = fx[k]
    if fx.get("award_companies") and not row.get("award_companies"):
        row["award_companies"] = fx["award_companies"]
    if fx.get("duration_days") and not row.get("contract_duration_days"):
        row["contract_duration_days"] = fx["duration_days"]
    return row


def notice_from_xml(pub: str) -> dict | None:
    fx = formex(pub)
    if not fx or not fx["published_at"]:
        return None
    country = fx["country"] or "FI"
    return dict(
        notice_ref=f"ted:{country}:{pub}", tender_id=f"ted:{pub}", notice_type=fx["notice_type"],
        published_at=fx["published_at"], source="ted", origin="ted_api", country=country,
        language=fx["language"] or LANGUAGE.get(country), title=fx["title"] or "", description=fx["description"],
        buyer_name=fx["buyer_name"], buyer_raw_id=fx["buyer_raw_id"], cpv_codes=fx["cpv_codes"],
        value_eur=fx["value_eur"], value_tier=value_tier(fx["value_eur"]), deadline=fx["deadline"],
        url=ted_api.notice_url(pub), contract_start=fx["contract_start"],
        contract_duration_days=fx["duration_days"], award_companies=fx["award_companies"], bids_min=fx["bids_min"],
    )


# --------------------------------------------------------------------------- buyers

def resolve_buyers(rows: list[dict]) -> tuple[list[Buyer], dict[str, str]]:
    """Map rows to existing buyers by registration id, then by normalized name, per country.
    The rest go through linker.buyers.resolve() as new entities. Returns (new buyers, notice_ref -> buyer_id)."""
    con = connect()
    existing = _existing_buyers(con)
    by_reg, by_name = {}, {}
    for bid, country, names, regs in existing:
        for r in regs or []:
            if normalize_reg(r):
                by_reg.setdefault((country, normalize_reg(r)), bid)
        for n in names or []:
            by_name.setdefault((country, normalize_name(n)), bid)
    mapping, rest = {}, []
    for r in rows:
        reg = normalize_reg(r.get("buyer_raw_id"))
        bid = by_reg.get((r["country"], reg)) if reg else None
        bid = bid or by_name.get((r["country"], normalize_name(r.get("buyer_name") or "")))
        if bid:
            mapping[r["notice_ref"]] = bid
        elif r.get("buyer_name"):
            rest.append(r)
    new, new_map = resolve(rest)
    taken = {b[0] for b in existing}
    renamed = {}
    for b in new:
        if b.buyer_id in taken:  # an id clash with a dataset entity that has another name and reg id
            renamed[b.buyer_id] = b.buyer_id + "-ted"
            b.buyer_id += "-ted"
    mapping.update({k: renamed.get(v, v) for k, v in new_map.items()})
    return new, mapping


def _existing_buyers(con) -> list[tuple]:
    files = [p.as_posix() for p in table_path("buyers").parent.glob("*.parquet")
             if p.stem not in ("ted_api", "_empty")]
    if not files:
        return []
    return con.execute("SELECT buyer_id, country, name_variants, reg_ids FROM read_parquet(?, union_by_name=true)",
                       [files]).fetchall()


# --------------------------------------------------------------------------- run

def pull(max_per_query: int = 5000) -> tuple[list[dict], dict]:
    items, per_query = {}, {}
    for key, q in QUERIES.items():
        n = 0
        for it in ted_api.search_all(q, FIELDS, max_items=max_per_query):
            items.setdefault(it["publication-number"], it)
            n += 1
        per_query[key] = n
    return list(items.values()), per_query


def veat_refs(items: list[dict] | None = None) -> set[str]:
    """notice_refs of TED API notices of type veat (filed as prior_info). Reads the cached search results."""
    items = items if items is not None else pull()[0]
    pubs = {it["publication-number"] for it in items if it.get("notice-type") == "veat"}
    refs = connect().execute("SELECT notice_ref FROM notices WHERE origin = 'ted_api'").fetchall()
    return {r[0] for r in refs if r[0].rsplit(":", 1)[-1] in pubs}


def dataset_pubnos() -> set[str]:
    con = connect()
    refs = con.execute("SELECT notice_ref FROM notices WHERE origin = 'dataset' AND source = 'ted'").fetchall()
    return {r[0].rsplit(":", 1)[-1] for r in refs}


def is_deep(row: dict) -> bool:
    reg = row.get("buyer_raw_id") or ""
    name = (row.get("buyer_name") or "").lower()
    return reg in DEEP_REG_IDS or any(n.lower() in name for n in DEEP_NAMES)


def run(xml_enrich: bool = True) -> dict:
    items, per_query = pull()
    have = dataset_pubnos()
    n_api = len(items)
    items = [it for it in items if it["publication-number"] not in have]
    skipped = n_api - len(items)
    durations = {}
    for it in items:
        d = _duration_days(it.get("duration-period-value-lot"), it.get("duration-period-unit-lot"))
        if d and it.get("procedure-identifier") and notice_type(it.get("notice-type")) == "competition":
            durations[it["procedure-identifier"]] = d
    rows = [r for r in (to_notice(it, durations) for it in items) if r]
    for pub in XML_ONLY:
        if pub not in have and not any(r["notice_ref"].endswith(":" + pub) for r in rows):
            r = notice_from_xml(pub)
            if r:
                rows.append(r)
    n_xml = 0
    if xml_enrich:
        # Pre-eForms API items carry only a generic title ("Suomi-Oulu: <CPV label>"). For the deep case buyers,
        # read the XML for the real title, description, duration, winners and bids.
        xml_durations = {}
        for r in rows:
            if is_deep(r) and r["published_at"] < date(2024, 1, 1) and r["notice_type"] != "unknown":
                fx = formex(r["notice_ref"].rsplit(":", 1)[-1])
                if fx:
                    enrich(r, fx)
                    r["_prev"] = fx.get("prev_pub")
                    if fx.get("duration_days"):
                        xml_durations[r["notice_ref"].rsplit(":", 1)[-1]] = fx["duration_days"]
                    n_xml += 1
        for r in rows:  # award contract end = conclusion date + duration of the call it refers to
            if r["notice_type"] == "award" and not r.get("contract_end") and r.get("contract_start"):
                dur = r.get("contract_duration_days") or xml_durations.get(r.get("_prev") or "")
                if dur:
                    r["contract_end"] = r["contract_start"] + timedelta(days=dur)
                    r["contract_duration_days"] = dur
    buyers, mapping = resolve_buyers(rows)
    for r in rows:
        r["buyer_id"] = mapping.get(r["notice_ref"])
    notices = [Notice.model_validate(r) for r in rows]
    n_notices = write_table("notices", notices, part="ted_api")
    n_buyers = write_table("buyers", buyers, part="ted_api")
    veat = {r["notice_ref"] for it, r in zip(items, map(to_notice, items)) if r and it.get("notice-type") == "veat"}
    signals, no_url = signals_from_notices(notices, datetime.now().replace(microsecond=0), veat)
    n_signals = write_table("signals", signals, part="contract_clock_ted")
    return {
        "api_items_per_query": per_query, "skipped_in_dataset": skipped,
        "notices": n_notices, "xml_enriched": n_xml,
        "by_type": dict(Counter(n.notice_type for n in notices).most_common()),
        "by_year": dict(sorted(Counter(n.published_at.year for n in notices).items())),
        "with_contract_end": sum(1 for n in notices if n.contract_end),
        "matched_existing_buyers": sum(1 for n in notices if n.buyer_id) - sum(b.n_notices for b in buyers),
        "new_buyers": n_buyers, "signals": n_signals,
        "signals_by_kind": dict(Counter(s.kind for s in signals).most_common()),
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=1, default=str))
