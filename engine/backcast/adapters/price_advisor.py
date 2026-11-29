"""PriceAdvisor (spec 7.12, K17, K23): a coarse price range from past award notices.

Viran can replace AwardPercentiles with its own price recommendation.
"""
from __future__ import annotations

from typing import Protocol, runtime_checkable

import numpy as np

from backcast.db.store import connect
from backcast.linker.hit_matcher import product_classes
from backcast.models import PastAward, PriceIntel


@runtime_checkable
class PriceAdvisor(Protocol):
    def advise(self, product_class: str, cpv_prefixes: list[str], buyer_id: str | None,
               country: str | None) -> PriceIntel: ...


class AwardPercentiles:
    """Minimal version: percentiles of award values for the same product class (title terms) or CPV group.
    Scope: the same buyer when it has 3 or more awards, else the same country, else all countries.
    The incumbent is the latest winner at the same buyer."""

    def __init__(self):
        rel = connect().execute(
            "SELECT buyer_id, buyer_name, country, published_at, title, award_companies, value_eur, value_tier, url,"
            " cpv_codes FROM notices WHERE notice_type = 'award' AND NOT stub ORDER BY published_at DESC")
        cols = [c[0] for c in rel.description]
        self.rows = [dict(zip(cols, r)) for r in rel.fetchall()]
        for r in self.rows:
            r["_classes"] = product_classes(r["title"])
            r["_cpv3"] = {c[:3] for c in r["cpv_codes"] or []}

    def advise(self, product_class: str, cpv_prefixes: list[str], buyer_id: str | None,
               country: str | None) -> PriceIntel:
        cpv3 = {c[:3] for c in cpv_prefixes or [] if len(c) >= 3}
        same = [r for r in self.rows if product_class in r["_classes"] or (not r["_classes"] and cpv3 & r["_cpv3"])]
        at_buyer = [r for r in same if buyer_id and r["buyer_id"] == buyer_id]
        pool = next((p for p in (at_buyer, [r for r in same if r["country"] == country], same)
                     if sum(r["value_eur"] is not None for r in p) >= 3), at_buyer or same)
        vals = [r["value_eur"] for r in pool if r["value_eur"] and r["value_eur"] > 0]
        p25, p50, p75 = (float(round(x, -3)) for x in np.percentile(vals, [25, 50, 75])) if vals else (None,) * 3
        incumbent = next((r["award_companies"][0] for r in at_buyer if r["award_companies"]), None)
        past = [PastAward(buyer=r["buyer_name"] or "", date=r["published_at"], title=r["title"][:200],
                          company=(r["award_companies"] or [None])[0], value_eur=r["value_eur"],
                          value_tier=r["value_tier"], url=r["url"]) for r in list({id(r): r for r in at_buyer + pool}.values())[:5]]
        scope = "this buyer" if pool is at_buyer else ("this country" if pool and pool[0]["country"] == country
                                                       else "all countries")
        return PriceIntel(incumbent=incumbent, past_awards=past, p25_eur=p25, p50_eur=p50, p75_eur=p75,
                          note=f"Coarse: {len(vals)} award values for {product_class} in {scope}. Award values can be "
                               "framework ceilings or placeholders.")
