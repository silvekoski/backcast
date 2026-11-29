"""Procedure linker v1: notice histories of one purchase into table part procedures/main.

1. Group notices by tender_id.
   A VEAT or direct-award notice (filed as prior_info in the dataset) is not a PIN and never fills prior_info_ref.
2. Link a prior information notice (PIN) from another group to a call when the buyer entity is the same, a 3-digit
   CPV prefix matches, the titles are similar and the PIN comes 0 to 18 months before the call.

Run: uv run python -m backcast.linker.procedures
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from datetime import date

from rapidfuzz import fuzz

from backcast.db.store import connect, table_path, write_table
from backcast.linker.buyers import fold
from backcast.models import Procedure

TITLE_MIN = 70          # rapidfuzz token_set_ratio on normalized titles
MAX_GAP_DAYS = 548      # 18 months
CPV_DIGITS = 3
_STOP = set("ja och and the of for to av for und der die das des de la le les el los en et i a an".split())
# PIN boilerplate words that say "this is a PIN or a market dialogue", not what is bought.
_STOP |= set("rfi rfp tietopyynto ennakkoilmoitus markkinavuoropuhelu markkinavuoropuheluun kutsu markkinakartoitus "
             "markedsdialog markedsundersokelse veiledende kunngjoring vorinformation marktconsultatie marknadsdialog "
             "forhandsannonsering prior information notice market consultation sounding pin".split())
# shortcut: only Finnish generic TED titles are known (TED history pulls FI only), add countries when it grows.
_GENERIC = re.compile(r"^(Suomi|Finland)-[^:]{2,40}: ")
SORT_MIN = 50           # guard: a one-word title is a subset of anything, so token_set_ratio alone says 100


def clean_title(title: str | None) -> str:
    """Drop the TED prefix ("Suomi – <CPV label> – " or "Suomi-Oulu: "), fold to ASCII, keep words."""
    t = title or ""
    if _GENERIC.match(t):  # old TED API notice: the title is only "Suomi-City: <CPV label>", useless for linking
        return ""
    parts = t.split(" – ")
    if len(parts) >= 3:
        t = parts[-1]
    return " ".join(w for w in re.sub(r"[^a-z0-9]+", " ", fold(t)).split() if w not in _STOP)


def cpv_prefixes(codes, digits: int = CPV_DIGITS) -> set[str]:
    return {c[:digits] for c in codes or [] if c and len(c) >= digits}


def load_notices() -> list[dict]:
    # notices/ted_api_test (the ws4 backtest universe) stays out. The harness reads it on its own.
    files = [table_path("notices", p).as_posix() for p in ("main", "ted_api")]
    rel = connect().execute("SELECT notice_ref, tender_id, notice_type, published_at, buyer_id, country, title, "
                            "cpv_codes FROM read_parquet(?) ORDER BY published_at, notice_ref", [files])
    cols = [c[0] for c in rel.description]
    return [dict(zip(cols, r)) for r in rel.fetchall()]


def group(notices: list[dict], direct: set[str] | frozenset = frozenset()) -> dict[str, dict]:
    """One procedure dict per tender_id. Stubs (notice_type "unknown") count only in notice_refs.
    direct: notice_refs of VEAT or direct-award notices. They are filed as prior_info but are not a PIN."""
    by_tid: dict[str, list[dict]] = defaultdict(list)
    for n in notices:
        by_tid[n["tender_id"]].append(n)
    procs = {}
    for tid, ns in by_tid.items():
        ns.sort(key=lambda n: (n["published_at"], n["notice_ref"]))
        buyers = Counter(n["buyer_id"] for n in ns if n["buyer_id"])
        p = dict(procedure_id=tid, buyer_id=buyers.most_common(1)[0][0] if buyers else None,
                 cpv_codes=sorted({c for n in ns for c in n["cpv_codes"] or []}),
                 notice_refs=[n["notice_ref"] for n in ns], link_confidence=1.0, link_method="tender_id")
        for key, ntype in (("prior_info", "prior_info"), ("call", "competition"), ("award", "award"),
                           ("cancellation", "cancellation")):
            first = next((n for n in ns if n["notice_type"] == ntype and n["notice_ref"] not in direct), None)
            p[f"{key}_ref"], p[f"{key}_date"] = (first["notice_ref"], first["published_at"]) if first else (None, None)
        main = next((n for n in ns if n["notice_ref"] in (p["call_ref"], p["prior_info_ref"], p["award_ref"])), ns[0])
        p.update(country=main["country"], title=main["title"])
        procs[tid] = p
    return procs


def link_pins(procs: dict[str, dict], title_min: int = TITLE_MIN) -> list[dict]:
    """Attach the best PIN-only procedure to each call that has no PIN of its own. Changes procs in place.
    A PIN can announce several calls, so it can link to more than one. Returns the links."""
    pins = defaultdict(list)
    for p in procs.values():
        if p["prior_info_ref"] and not p["call_ref"] and not p["award_ref"] and p["buyer_id"]:
            pins[p["buyer_id"]].append(dict(p, _clean=clean_title(p["title"]), _cpv=cpv_prefixes(p["cpv_codes"])))
    links = []
    for p in procs.values():
        if not p["call_ref"] or p["prior_info_ref"] or p["buyer_id"] not in pins:
            continue
        ct, ccpv, best = clean_title(p["title"]), cpv_prefixes(p["cpv_codes"]), None
        for q in pins[p["buyer_id"]]:
            gap = (p["call_date"] - q["prior_info_date"]).days
            if not 0 <= gap <= MAX_GAP_DAYS or not (ccpv & q["_cpv"]) or not ct or not q["_clean"]:
                continue
            sim = fuzz.token_set_ratio(ct, q["_clean"])
            if sim >= title_min and fuzz.token_sort_ratio(ct, q["_clean"]) >= SORT_MIN and (best is None or (sim, -gap) > (best[0], -best[1])):
                best = (sim, gap, q)
        if best:
            sim, gap, q = best
            deep_cpv = bool(cpv_prefixes(p["cpv_codes"], 5) & cpv_prefixes(q["cpv_codes"], 5))
            links.append(dict(call=p["procedure_id"], pin=q["procedure_id"], sim=sim, gap=gap,
                              confidence=round(sim / 100 * (1.0 if deep_cpv else 0.9), 2)))
    absorbed = set()
    for lk in links:
        p, q = procs[lk["call"]], procs[lk["pin"]]
        p.update(prior_info_ref=q["prior_info_ref"], prior_info_date=q["prior_info_date"],
                 notice_refs=q["notice_refs"] + p["notice_refs"], link_confidence=lk["confidence"],
                 link_method="pin_match")
        absorbed.add(lk["pin"])
    for pid in absorbed:  # the PIN now lives in the call's procedure
        procs.pop(pid, None)
    return links


def build(notices: list[dict] | None = None, direct: set[str] | None = None) -> tuple[list[Procedure], dict]:
    if direct is None:
        from backcast.connectors.contract_clock import direct_award_refs
        direct = direct_award_refs() if notices is None else set()
    procs = group(notices if notices is not None else load_notices(), direct)
    n_groups = len(procs)
    links = link_pins(procs)
    rows = [Procedure.model_validate(p) for p in procs.values()]
    stats = {
        "tender_groups": n_groups, "procedures": len(rows),
        "with_call": sum(1 for r in rows if r.call_ref),
        "pin_by_tender_id": sum(1 for r in rows if r.link_method == "tender_id" and r.prior_info_ref and r.call_ref),
        "pin_links_beyond_tender_id": len(links),
        "pins_absorbed": len({lk["pin"] for lk in links}),
        "direct_award_notices_skipped": len(direct),
        "median_pin_gap_days": sorted(lk["gap"] for lk in links)[len(links) // 2] if links else None,
    }
    return rows, stats


def run() -> dict:
    rows, stats = build()
    stats["written"] = write_table("procedures", rows, part="main")
    return stats


if __name__ == "__main__":
    print(json.dumps(run(), indent=1, default=str))
