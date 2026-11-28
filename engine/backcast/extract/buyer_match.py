"""Resolve an organisation name (and registration id) from a source against table `buyers`.

Order: registration id in the same country, exact normalized name or variant, then fuzzy name
(rapidfuzz token_sort_ratio >= 94 inside the country). No LLM.
Names drop a trailing "(ABBR)" and fold German ae/oe/ue, so "UNIVERSITAET" equals "Universität".
"""
from __future__ import annotations

import re
from functools import lru_cache

from rapidfuzz import fuzz, process

from backcast.db.store import connect
from backcast.linker.buyers import normalize_name, normalize_reg


def key(name: str) -> str:
    n = normalize_name(re.sub(r"\([^)]*\)\s*$", "", name or ""))
    return re.sub(r"([aou])e", r"\1", n)


class BuyerIndex:
    def __init__(self, rows: list[tuple]):
        # rows: (buyer_id, name, name_variants, reg_ids, country, buyer_type)
        self.by_reg: dict[tuple[str, str], str] = {}
        self.by_name: dict[tuple[str, str], str] = {}
        self.names: dict[str, dict[str, str]] = {}  # country -> {normalized name: buyer_id}
        self.info: dict[str, dict] = {}
        for bid, name, variants, regs, country, btype in rows:
            self.info[bid] = {"name": name, "country": country, "buyer_type": btype}
            for r in regs or []:
                if (nr := normalize_reg(r)):
                    self.by_reg.setdefault((country, nr), bid)
            for n in {name, *(variants or [])}:
                nn = key(n)
                if len(nn) >= 4:
                    self.by_name.setdefault((country, nn), bid)
                    self.names.setdefault(country, {}).setdefault(nn, bid)

    def resolve(self, name: str | None, country: str | None, reg_id: str | None = None,
                min_score: int = 94) -> tuple[str | None, str, float]:
        """(buyer_id, method, score). method is "reg_id", "name", "fuzzy" or "none"."""
        country = (country or "").upper()
        if country == "GR":
            country = "EL"
        if reg_id and (nr := normalize_reg(reg_id)) and (country, nr) in self.by_reg:
            return self.by_reg[(country, nr)], "reg_id", 100.0
        nn = key(name or "")
        if len(nn) < 4:
            return None, "none", 0.0
        if (country, nn) in self.by_name:
            return self.by_name[(country, nn)], "name", 100.0
        choices = self.names.get(country)
        if choices:
            hit = process.extractOne(nn, choices.keys(), scorer=fuzz.token_sort_ratio, score_cutoff=min_score)
            if hit:
                return choices[hit[0]], "fuzzy", float(hit[1])
        return None, "none", 0.0


@lru_cache
def buyer_index() -> BuyerIndex:
    rows = connect().execute(
        "SELECT buyer_id, name, name_variants, reg_ids, country, buyer_type FROM buyers").fetchall()
    return BuyerIndex(rows)
