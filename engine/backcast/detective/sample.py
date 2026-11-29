"""Stratified tender sample for the detective (spec 7.3, K19).

Pool: the first call of each procedure since 2019-06-01 (36 months of sources before it), no stub rows.
Strata: supplier field (the three suppliers/*.yaml profiles, or "other") x purchase kind (new or renewal).
Renewal: an earlier award of the same buyer with the same CPV prefix (backtest.cpv_match_digits). Division
codes such as 38000000 are left out of that check, because nearly every lab purchase carries them.
Order: deep case tenders, then one tender per country, then the six field strata in turn, one country at a time.
The order is stable (sha1 of the notice_ref), so a smaller sample is a prefix of a larger one.
"""
from __future__ import annotations

import hashlib
from collections import defaultdict
from datetime import date
from itertools import cycle

from backcast.config import config
from backcast.desk.profiles import load_profiles, product_match

# Deep case tenders (cases/*.yaml, spec section 9). SEM, micro-CT and the Turku VEAT are not in the dataset sample,
# the engine reads them from the TED API. Micro-CT: 467158-2026 is the first call, 512824-2026 republishes it.
DEEP_REFS = [
    "ted:FI:340043-2026",  # Tampere University, biosafety cabinets and glove boxes (Noodi)
    "ted:FI:448371-2026",  # Tampere University, shaking and CO2 incubators (Noodi)
    "ted:FI:420958-2026",  # Tampere University, anechoic RF chamber (Sahkotalo)
    "ted:FI:514087-2026",  # Tampere University, high-resolution SEM
    "ted:FI:467158-2026",  # Tampere University, micro-CT system
    "ted:FI:318596-2026",  # University of Turku, widefield microscope upgrade (VEAT)
    "ted:FI:790608-2024",  # University of Helsinki, FINTIMS thermal ionisation mass spectrometer
]
POOL_START = date(2019, 6, 1)
FIELD_MIN = 0.15  # product_match score: a product class, a keyword, or a CPV match at 4 digits or more


def _key(ref: str) -> str:
    return hashlib.sha1(ref.encode()).hexdigest()


def cpv_prefixes(codes, digits: int) -> set[str]:
    return {c[:digits] for c in codes or [] if c and len(c) >= digits and not c.endswith("000000")}


def field_of(text: str, cpv_codes: list[str], classes: list[str], profiles) -> str:
    """Supplier id whose product lines fit the tender best, or "other"."""
    score, sid = max(((product_match(p, text, cpv_codes, classes)[1], p.supplier_id) for p in profiles),
                     key=lambda x: x[0], default=(0.0, "other"))
    return sid if score >= FIELD_MIN else "other"


def purchase_kind(buyer_id: str | None, cpv_codes, published: date, awards: dict, digits: int) -> str:
    if not buyer_id:
        return "unknown"
    first = [awards[(buyer_id, p)] for p in cpv_prefixes(cpv_codes, digits) if (buyer_id, p) in awards]
    return "renewal" if first and min(first) < published else "new"


def award_index(con) -> dict:
    """(buyer_id, CPV prefix) -> date of the earliest award notice."""
    digits = config()["backtest"]["cpv_match_digits"]
    out: dict = {}
    for bid, codes, pub in con.execute("SELECT buyer_id, cpv_codes, published_at FROM notices "
                                       "WHERE notice_type = 'award' AND buyer_id IS NOT NULL").fetchall():
        for p in cpv_prefixes(codes, digits):
            if (bid, p) not in out or pub < out[(bid, p)]:
                out[(bid, p)] = pub
    return out


def pool(con, classes_of) -> list[dict]:
    """Every eligible tender with its country, field and purchase kind."""
    digits = config()["backtest"]["cpv_match_digits"]
    profiles = load_profiles()
    awards = award_index(con)
    rel = con.execute(
        "SELECT p.call_ref, p.call_date, n.country, n.buyer_id, n.cpv_codes, n.title, left(n.description, 600) "
        "FROM procedures p JOIN notices n ON n.notice_ref = p.call_ref "
        "WHERE p.call_date >= ? AND NOT coalesce(n.stub, false)", [POOL_START])
    rows = []
    for ref, pub, country, bid, cpv, title, desc in rel.fetchall():
        text = f"{title or ''} {desc or ''}"
        rows.append(dict(notice_ref=ref, published=pub, country=country, buyer_id=bid,
                         field=field_of(text, cpv or [], sorted(classes_of(text)), profiles),
                         kind=purchase_kind(bid, cpv, pub, awards, digits)))
    return rows


def stratify(rows: list[dict], size: int, deep: list[str] = DEEP_REFS) -> list[str]:
    """Deep cases, then one tender per country, then the stratum with the fewest picks, one country at a time."""
    picks = list(dict.fromkeys(deep))[:size]
    taken = set(picks)
    rows = sorted(rows, key=lambda r: _key(r["notice_ref"]))
    strata = [(f, k) for f in ("sup-instruments", "sup-labfurniture", "sup-medtech") for k in ("new", "renewal")]
    cell: dict[tuple, list[dict]] = defaultdict(list)  # (field, kind, country) -> rows
    by_country: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        cell[(r["field"], r["kind"], r["country"])].append(r)
        by_country[r["country"]].append(r)
    count = {s: 0 for s in strata}

    def take(r: dict) -> None:
        picks.append(r["notice_ref"])
        taken.add(r["notice_ref"])
        if (r["field"], r["kind"]) in count:
            count[(r["field"], r["kind"])] += 1

    countries = sorted(by_country, key=_key)
    covered = {r["country"] for r in rows if r["notice_ref"] in taken}
    for c in countries:  # every country once, from the stratum that has the fewest picks so far
        if len(picks) >= size or c in covered:
            continue
        options = [r for r in by_country[c] if r["notice_ref"] not in taken]
        in_strata = [r for r in options if (r["field"], r["kind"]) in count]
        if in_strata or options:
            take(min(in_strata, key=lambda r: count[(r["field"], r["kind"])]) if in_strata else options[0])
    turn = {s: cycle(countries) for s in strata}
    empty: set = set()
    while len(picks) < size and len(empty) < len(strata):
        s = min((x for x in strata if x not in empty), key=lambda x: count[x])  # the stratum with the fewest picks
        for _ in range(len(countries)):  # next country of this stratum that still has a free tender
            c = next(turn[s])
            free = [r for r in cell[(s[0], s[1], c)] if r["notice_ref"] not in taken]
            if free:
                take(free[0])
                break
        else:
            empty.add(s)
    return picks
