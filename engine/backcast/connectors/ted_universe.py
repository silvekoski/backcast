"""TED API hit universe (spec 7.1 step 4, 7.5). The dataset is a sample, TED has every above-threshold EU tender.

For each distinct buyer of table `predictions` (all parts) and table `signals`, fetch the TED notices published
2025-06-01 to 2026-11-26 (train and test alike) that can be a hit: calls and awards without a call. Buyers of
one country go into one query in groups of GROUP, so each buyer is queried once. A notice is kept only for a queried buyer whose name or reg id really matches a
returned buyer. Publication numbers that table `notices` has already are skipped.
Writes table part notices/ted_api_test (origin "ted_api").

Run: uv run python -m backcast.connectors.ted_universe [--check]
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

from rapidfuzz import fuzz

from backcast.connectors import ted_api
from backcast.connectors.ted_history import FIELDS, ISO2, to_notice
from backcast.db.store import connect, table_path, write_table
from backcast.linker.buyers import lookup_buyer_id, normalize_name, normalize_reg
from backcast.linker.hit_matcher import ted_name
from backcast.models import Notice

START, END = "20250601", "20261126"
PART = "ted_api_test"
GROUP = 8        # buyers per query
MAX_NAMES = 3    # name variants per buyer in the query
CAP = 2000       # items per query. A group above it is split into one query per buyer.
PAGE = 250       # TED API maximum page size
NAME_MIN = 90    # token_sort_ratio of normalized names
# What the harness can count as a hit: calls, and awards without a call. PINs and other awards never hit.
TYPES = ("(notice-type IN (cn-standard cn-social cn-desg pin-cfc-standard pin-cfc-social qu-sy) OR "
         "(notice-type IN (can-standard can-social can-desg) AND procedure-type = neg-wo-call))")
DESC_MAX = 1000  # the matcher reads 600 characters. Long texts would cost GBs of memory over 200k notices.


def query_buyers(con) -> list[dict]:
    """One dict per distinct buyer: key, buyer_id, country, query names, normalized names, reg ids."""
    known = {r[0]: r[1:] for r in con.execute("SELECT buyer_id, name, name_variants, reg_ids, country FROM buyers")
             .fetchall()}
    out: dict = {}
    for bid, name, country in con.execute("SELECT buyer_id, buyer_name, country FROM predictions UNION "
                                          "SELECT buyer_id, buyer_name, country FROM signals").fetchall():
        bname, variants, regs, bcountry = known.get(bid) or (None, [], [], None)
        country = bcountry or country
        if country not in ISO2 or not (bid or name):
            continue
        key = bid or f"{country}:{normalize_name(name)}"
        b = out.setdefault(key, dict(key=key, buyer_id=bid, country=country, raw=[], regs=set()))
        b["raw"] += [n for n in (bname, *(variants or []), name) if n and n not in b["raw"]]
        b["regs"] |= {normalize_reg(r) for r in regs or []} - {None}
    for b in out.values():
        b["norm"] = {normalize_name(n) for n in b["raw"]} - {""}
        b["names"] = list(dict.fromkeys(n for n in map(ted_name, b["raw"]) if n))[:MAX_NAMES]
    return sorted((b for b in out.values() if b["names"]), key=lambda b: (b["country"], b["key"]))


def groups(buyers: list[dict], size: int = GROUP) -> list[list[dict]]:
    by_country = defaultdict(list)
    for b in buyers:
        by_country[b["country"]].append(b)
    return [v[i:i + size] for v in by_country.values() for i in range(0, len(v), size)]


def query(group: list[dict]) -> str:
    names = " OR ".join(f'buyer-name ~ "{n}"' for b in group for n in b["names"])
    return (f"({names}) AND buyer-country = {ISO2[group[0]['country']]} AND publication-date >= {START} "
            f"AND publication-date <= {END} AND {TYPES}")


def fetch_group(group: list[dict], stats: Counter | None = None) -> tuple[list[tuple[dict, list[dict]]], Counter]:
    """(item, group) pairs and query counts. One stats Counter per call, so threads never share one."""
    stats = Counter() if stats is None else stats
    q = query(group)
    res = ted_api.search(q, FIELDS, limit=PAGE)
    total, items = res.get("totalNoticeCount", 0), res.get("notices", [])
    stats["queries"] += 1
    if total > CAP and len(group) > 1:
        stats["split_groups"] += 1
        return [x for b in group for x in fetch_group([b], stats)[0]], stats
    stats["empty_queries"] += total == 0
    stats["capped_queries"] += total > CAP
    page = 1
    while items and len(items) < min(total, CAP):  # own paging: search_all pages by 100, the API allows 250
        page += 1
        more = ted_api.search(q, FIELDS, limit=PAGE, page=page).get("notices", [])
        if not more:
            break
        items += more
    stats["requests"] += page
    return [(slim(it), group) for it in items[:CAP]], stats


def slim(it: dict) -> dict:
    """What merge needs from a TED item. A full item holds every language (about 16 KB), so keep only this."""
    n = to_notice(it)
    if n and n["description"]:
        n["description"] = n["description"][:DESC_MAX]
    return {"pub": it.get("publication-number"), "notice": n, "names": _names(it),
            "regs": {normalize_reg(r) for r in it.get("buyer-identifier") or []} - {None}}


def _names(item: dict) -> list[str]:
    v = item.get("buyer-name") or {}
    vals = v.values() if isinstance(v, dict) else [v]
    return list(dict.fromkeys(n for x in vals for n in (x if isinstance(x, list) else [x]) if n))


@lru_cache(maxsize=200_000)
def _lookup(name: str, country: str) -> str | None:
    return lookup_buyer_id(name, country)


def owners(item: dict, group: list[dict]) -> list[tuple[dict, str]]:
    """Queried buyers that really match a buyer of a slim item (reg id, lookup_buyer_id or a close name),
    each with the matching published name."""
    names, regs, out = item["names"], item["regs"], []
    for b in group:
        hit = next((n for n in names if (b["buyer_id"] and _lookup(n, b["country"]) == b["buyer_id"])
                    or any(fuzz.token_sort_ratio(normalize_name(n), v) >= NAME_MIN for v in b["norm"])), None)
        if hit is None and b["regs"] & regs:
            hit = names[0] if names else b["raw"][0]
        if hit is not None:
            out.append((b, hit))
    return out


def known_pubnos(con) -> set[str]:
    """Publication numbers of TED notices in table `notices`, without this part (so a rerun is the same)."""
    files = [p.as_posix() for p in table_path("notices").parent.glob("*.parquet") if p.stem not in (PART, "_empty")]
    if not files:
        return set()
    refs = con.execute("SELECT notice_ref FROM read_parquet(?, union_by_name=true) WHERE source = 'ted'", [files])
    return {r[0].rsplit(":", 1)[-1] for r in refs.fetchall()}


def merge(fetched: list[tuple[dict, list[dict]]], have: set[str], stats: Counter) -> list[dict]:
    """Notice dicts, one per (notice, matching queried buyer). Calls and awards of one TED procedure share the
    tender_id of its earliest notice, so the harness sees the first call date of the procedure."""
    rows: dict[tuple, dict] = {}
    for it, group in fetched:
        pub = it["pub"]
        if pub in have:
            stats["skipped_known"] += 1
            continue
        own = owners(it, group)
        if not own:
            stats["dropped_no_buyer_match"] += 1
            continue
        base = it["notice"]
        if not base:
            continue
        for b, name in own:
            rows.setdefault((pub, b["key"]), dict(base, country=b["country"], buyer_id=b["buyer_id"]
                                                  or _lookup(name, b["country"]), buyer_name=name))
    by_pub = defaultdict(list)
    for (pub, key), r in sorted(rows.items()):
        by_pub[pub].append(r)
    for pub, rs in by_pub.items():  # joint procurement: one row per buyer, notice_ref unique
        for i, r in enumerate(rs):
            r["notice_ref"] = f"ted:{r['country']}:{pub}" + (f"#{r['buyer_id'] or i}" if i else "")
    first: dict[str, tuple] = {}
    out = [r for rs in by_pub.values() for r in rs]
    for r in out:
        if r["notice_type"] in ("competition", "award") and r.get("procedure_identifier"):
            k = (r["published_at"], r["tender_id"])
            first[r["procedure_identifier"]] = min(first.get(r["procedure_identifier"], k), k)
    for r in out:
        if r["notice_type"] in ("competition", "award") and r.get("procedure_identifier"):
            r["tender_id"] = first[r["procedure_identifier"]][1]
    return out


def run(workers: int = 4) -> dict:
    con = connect()
    buyers = query_buyers(con)
    gs = groups(buyers)
    stats, fetched = Counter(), []
    with ThreadPoolExecutor(workers) as ex:  # connectors/http.py keeps the per-host rate limit across threads
        for items, st in ex.map(fetch_group, gs):
            fetched += items
            stats += st
    stats["items"] = len(fetched)
    rows = merge(fetched, known_pubnos(con), stats)
    notices = [Notice.model_validate(r) for r in rows]
    n = write_table("notices", notices, part=PART)
    with_rows = {r["buyer_id"] or r["buyer_name"] for r in rows}
    return {"buyers": len(buyers), "query_groups": len(gs), **dict(stats), "notices": n,
            "buyers_with_notices": len(with_rows),
            "by_type": dict(Counter(x.notice_type for x in notices).most_common()),
            "by_country": dict(Counter(x.country for x in notices).most_common()),
            "test_period_calls": sum(1 for x in notices if x.notice_type == "competition"
                                     and str(x.published_at) >= "2026-06-01")}


def check(playbook: str = "pb-m-pin-names-equipment") -> dict:
    """Outcome and hit-origin counts for one playbook and the baselines, train and test (no LLM)."""
    from backcast.backtest import harness as H
    from backcast.factory import runtime as R
    d, f = H.data(), R.find(playbook)
    evs = {playbook: H.evaluate(R.load(f), R.load_raw(f), "check", d, folds=("train", "test"), use_llm=False)}
    evs.update(H.evaluate_baselines("check", d, folds=("train", "test")))
    return {f"{k}:{fo}": dict(Counter(p["outcome"] for p in ps),
                              hit_origin=dict(Counter(p["hit_origin"] for p in ps if p["outcome"] == "hit")))
            for k, ev in evs.items() for fo, ps in ev["preds"].items()}


if __name__ == "__main__":
    print(json.dumps(check() if "--check" in sys.argv else run(), indent=1, default=str))
