"""OpenAlex connector (https://api.openalex.org).

No email and no API key go into requests. The generic User-Agent comes from connectors/http.py.
Without a key, OpenAlex gives one shared free budget per IP and day: about 1,000 list calls or
100 search calls. A search call (`search=` or `*.search` filter) costs ten list calls. Every
response is cached on disk, so a re-run costs nothing.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

import yaml
from rapidfuzz import fuzz
from unidecode import unidecode

from backcast.connectors.http import fetch
from backcast.db.store import connect

BASE = "https://api.openalex.org"
SOURCE = "openalex"
COST = {"list": 1, "search": 10}  # credits per call, from the x-ratelimit-cost-usd header
_calls = {"list": 0, "search": 0}
ALIASES = Path(__file__).resolve().parents[1] / "papers" / "institution_aliases.yaml"
WORK_FIELDS = ("id,doi,title,publication_date,publication_year,language,type,ids,authorships,"
               "corresponding_institution_ids,primary_topic,best_oa_location,open_access,awards,funders,"
               "abstract_inverted_index")


def get(endpoint: str, params: dict) -> dict | None:
    """One cached OpenAlex call. Returns the parsed JSON or None."""
    kind = "search" if ("search" in params or ".search:" in params.get("filter", "")) else "list"
    raw = fetch(SOURCE, f"{BASE}/{endpoint}", params=params, suffix=".json")
    _calls[kind] += 1
    return json.loads(raw) if raw else None


def credits_used() -> int:
    """Credits of the calls in this process, cached calls included (upper bound)."""
    return sum(COST[k] * n for k, n in _calls.items())


def abstract(inverted: dict | None) -> str:
    """Rebuild abstract text from an OpenAlex inverted index."""
    if not inverted:
        return ""
    pos = [(i, w) for w, idx in inverted.items() for i in idx]
    return " ".join(w for _, w in sorted(pos))


# --------------------------------------------------------------------------- institutions

def _norm(s: str) -> str:
    s = unidecode(s or "").lower()
    s = re.sub(r"\b(sr|oy|ab|ltd|gmbh|ggmbh|hf|vsi|pv|foundation|stiftelsen|(hovedenhet))\b", " ", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def country_institutions(cc: str) -> list[dict]:
    """The 200 largest research organisations of a country (one list call)."""
    d = get("institutions", {
        "filter": f"country_code:{cc},type:education|healthcare|facility|nonprofit|government,works_count:>300",
        "sort": "works_count:desc", "per_page": "200",
        "select": "id,display_name,display_name_alternatives,display_name_acronyms,type,works_count,geo,ror"})
    return (d or {}).get("results", [])


@lru_cache
def _aliases() -> dict:
    return yaml.safe_load(ALIASES.read_text()) or {}


def match_institution(name: str, insts: list[dict]) -> tuple[dict | None, float]:
    """Best fuzzy match of a buyer name over display names and alternatives. Score 0..100."""
    nb = _norm(name)
    best, score = None, 0.0
    for inst in insts:
        for alt in [inst["display_name"], *(inst.get("display_name_alternatives") or [])]:
            na = _norm(alt)
            if not na:
                continue
            # token_sort guards against a short name that is a subset of a long one
            s = min(fuzz.token_set_ratio(nb, na), fuzz.token_sort_ratio(nb, na) + 15)
            if s > score:
                best, score = inst, s
    return best, score


def research_buyers(top_other: int = 25) -> list[dict]:
    """Dataset buyers that do research: universities, research institutes and university hospitals.
    All of Finland, plus the `top_other` largest other buyers by count of CPV 38 or 331 notices."""
    q = """
    select b.buyer_id, b.name, b.country, b.buyer_type,
           count(distinct n.notice_ref) filter (where len(list_filter(n.cpv_codes,
               lambda c: c like '38%' or c like '331%')) > 0) as n_instr
    from buyers b left join notices n on n.buyer_id = b.buyer_id
    where b.buyer_type in ('university', 'research_institute')
       or (b.buyer_type = 'hospital' and regexp_matches(lower(b.name),
           'univ|yliopist|klinik|clinic|hyvinvointialue|hus-yhtym|uniklinik|chu |umc'))
    group by all
    """
    rows = [dict(zip(["buyer_id", "name", "country", "buyer_type", "n_instr"], r))
            for r in connect().execute(q).fetchall()]
    fi = [r for r in rows if r["country"] == "FI"]
    other = sorted((r for r in rows if r["country"] not in ("FI", "INTL") and r["n_instr"] > 0),
                   key=lambda r: -r["n_instr"])[:top_other]
    return sorted(fi, key=lambda r: -r["n_instr"]) + other


def resolve_buyers(buyers: list[dict], min_score: float = 88) -> list[dict]:
    """Map each buyer to an OpenAlex institution. Aliases (institution_aliases.yaml) win over fuzzy match."""
    by_cc: dict[str, list[dict]] = {}
    out = []
    for b in buyers:
        insts = by_cc.setdefault(b["country"], country_institutions(b["country"]))
        alias = _aliases().get(b["buyer_id"])
        if alias:
            inst = next((i for i in insts if i["id"].endswith(alias["openalex"])), None)
            score, how = 100.0, "alias"
            if inst is None:  # outside the top 200: fetch it directly (one list call)
                inst = get(f"institutions/{alias['openalex']}", {})
        else:
            inst, score = match_institution(b["name"], insts)
            how = "fuzzy"
        ok = inst is not None and score >= min_score
        out.append({**b, "openalex_id": inst["id"].rsplit("/", 1)[-1] if ok else None,
                    "openalex_name": inst["display_name"] if ok else (inst or {}).get("display_name"),
                    "city": ((inst or {}).get("geo") or {}).get("city") if ok else None,
                    "match_score": round(score, 1), "match_how": how if ok else "rejected"})
    # one institution belongs to one buyer: the buyer with the most instrument notices wins
    seen: set[str] = set()
    for r in sorted(out, key=lambda r: -r["n_instr"]):
        if r["openalex_id"] in seen:
            r["match_how"], r["openalex_id"] = "duplicate", None
        elif r["openalex_id"]:
            seen.add(r["openalex_id"])
    return out


# --------------------------------------------------------------------------- works

def works(inst_id: str, query: str, *, years: str = "2016-2026", per_page: int = 200,
          extra_filter: str = "") -> tuple[int, list[dict]]:
    """One page of works of an institution whose title, abstract or full text matches `query`.
    `query` uses OpenAlex boolean syntax, for example '(Nikon OR Zeiss)'. Returns (count, works)."""
    f = f"institutions.id:{inst_id},publication_year:{years},type:article|preprint|review"
    if extra_filter:
        f += "," + extra_filter
    d = get("works", {"filter": f, "search": query, "per_page": str(per_page), "select": WORK_FIELDS})
    if not d:
        return 0, []
    return d["meta"]["count"], d["results"]


def fulltext_works(inst_id: str, phrase: str, *, years: str = "2016-2026") -> tuple[int, list[dict]]:
    """Works of an institution whose indexed full text contains `phrase` (fulltext.search filter)."""
    d = get("works", {"filter": f"institutions.id:{inst_id},publication_year:{years},fulltext.search:{phrase}",
                      "per_page": "200", "select": WORK_FIELDS})
    if not d:
        return 0, []
    return d["meta"]["count"], d["results"]
