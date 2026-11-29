"""PriceAdvisor (spec 7.12, K17, K23): a coarse price range from past award notices.

Viran can replace AwardPercentiles with its own price recommendation.
"""
from __future__ import annotations

import re
from typing import Protocol, runtime_checkable

import numpy as np

from backcast.db.store import connect
from backcast.linker.hit_matcher import product_classes
from backcast.models import PastAward, PriceIntel

MIN_VALUES = 3  # award values a pool needs before it gives percentiles


@runtime_checkable
class PriceAdvisor(Protocol):
    def advise(self, product_class: str, cpv_prefixes: list[str], buyer_id: str | None,
               country: str | None) -> PriceIntel: ...


def _cpv_groups(codes) -> set[str]:
    """CPV group of 5 digits (33112000 -> 33112), or the whole code when it is shorter (4 digits at least)."""
    return {d[:5] for d in (re.sub(r"\D", "", c.split("-")[0]) for c in codes or []) if len(d) >= 4}


class AwardPercentiles:
    """Minimal version. Basis: awards whose title names the same product class, else (when the class gives too few
    values) awards with no class in the title and the same 5-digit CPV group. Scope: this buyer, else the buyer's
    country, else buyers of the same type (hospital, university, ...). Never unrelated awards from any country.
    The incumbent is the latest winner at the same buyer. The note says which basis and scope made the numbers."""

    def __init__(self, rows: list[dict] | None = None):
        if rows is None:
            rel = connect().execute(
                "SELECT n.buyer_id, n.buyer_name, n.country, n.published_at, n.title, n.award_companies, n.value_eur,"
                " n.value_tier, n.url, n.cpv_codes, b.buyer_type FROM notices n LEFT JOIN buyers b USING (buyer_id)"
                " WHERE n.notice_type = 'award' AND NOT n.stub ORDER BY n.published_at DESC")
            cols = [c[0] for c in rel.description]
            rows = [dict(zip(cols, r)) for r in rel.fetchall()]
        self.rows = rows
        self.types: dict[str, str] = {}
        for r in rows:
            r["_classes"] = product_classes(r["title"])
            r["_cpv"] = _cpv_groups(r["cpv_codes"])
            if r["buyer_id"] and r.get("buyer_type"):
                self.types[r["buyer_id"]] = r["buyer_type"]

    def advise(self, product_class: str, cpv_prefixes: list[str], buyer_id: str | None,
               country: str | None, buyer_type: str | None = None) -> PriceIntel:
        groups = _cpv_groups(cpv_prefixes)
        btype = buyer_type or self.types.get(buyer_id or "")
        div = {g[:2] for g in groups}  # a class word in a title of another CPV division is another product
        bases = [(f"title names {product_class}", [r for r in self.rows if product_class in r["_classes"]
                                                   and (not div or not r["_cpv"] or div & {c[:2] for c in r["_cpv"]})]),
                 (f"CPV group {'/'.join(sorted(groups))}, no other class in the title",
                  [r for r in self.rows if not r["_classes"] and groups & r["_cpv"]] if groups else [])]
        scopes = [("this buyer", lambda r: bool(buyer_id) and r["buyer_id"] == buyer_id),
                  (f"buyers in {country}", lambda r: bool(country) and r["country"] == country),
                  (f"{btype} buyers in all countries", lambda r: btype not in (None, "other")
                   and r.get("buyer_type") == btype)]
        pools = [(b, s, [r for r in rows if keep(r)]) for b, rows in bases for s, keep in scopes]
        n_vals = lambda p: sum(1 for r in p if r["value_eur"] and r["value_eur"] > 0)
        # the first pool with enough values, else the first pool with any award (listed, no percentiles)
        basis, scope, pool = next((x for x in pools if n_vals(x[2]) >= MIN_VALUES),
                                  next((x for x in pools if x[2]), (None, None, [])))
        vals = [r["value_eur"] for r in pool if r["value_eur"] and r["value_eur"] > 0]
        p25, p50, p75 = (float(round(x, -3)) for x in np.percentile(vals, [25, 50, 75])) \
            if len(vals) >= MIN_VALUES else (None,) * 3
        at_buyer = [r for _, rows in bases for r in rows if buyer_id and r["buyer_id"] == buyer_id]
        mine = {id(r) for r in at_buyer}
        incumbent = next((r["award_companies"][0] for r in at_buyer if r["award_companies"]), None)
        listed = list({id(r): r for r in [r for r in pool if id(r) in mine] + pool}.values())[:5]
        past = [PastAward(buyer=r["buyer_name"] or "", date=r["published_at"], title=r["title"][:200],
                          company=(r["award_companies"] or [None])[0], value_eur=r["value_eur"],
                          value_tier=r["value_tier"], url=r["url"]) for r in listed]
        if not pool:
            note = (f"No past award for {product_class} (title or CPV group) at this buyer, in {country} or at "
                    f"similar buyers.")
        else:
            note = (f"Coarse: {len(vals)} award value{'' if len(vals) == 1 else 's'} where the {basis}, from {scope}. Past awards listed: "
                    f"{sum(id(r) in mine for r in listed)} at this buyer, {len(listed)} in total, same basis and "
                    f"scope.{'' if p50 else ' Too few values for a price range.'} Award values can be framework "
                    "ceilings or placeholders.")
        return PriceIntel(incumbent=incumbent, past_awards=past, p25_eur=p25, p50_eur=p50, p75_eur=p75, note=note)
