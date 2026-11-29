"""Forward predictions for 2026 and 2027 from the Finnish research infrastructure roadmap 2025 to 2028 (spec 9.4).

Each roadmap event in cases/fi-roadmap.yaml names one infrastructure and its hosts (exact quote, fetched page).
One prediction per host. Product classes and the expected purchase come from research_fi grants with the same
infrastructure name (title match >= 90), so the roadmap itself adds no invented equipment.
"""
from __future__ import annotations

import hashlib
import re
from datetime import date, datetime

from rapidfuzz import fuzz

from backcast.cases import load_case
from backcast.linker.buyers import lookup_buyer_id
from backcast.linker.hit_matcher import SUPPRESS, product_classes
from backcast.models import Prediction, Signal

PLAYBOOK_ID = "roadmap-firi-2025"
RULE = ("Candidate forward rule (spec 9.4): the FIRI roadmap 2025 to 2028 names the host. Funding runs 2025 to 2029. "
        "Expect equipment tenders in 2026 and 2027. Equipment comes from research.fi grants of the same infrastructure.")
WINDOW = (date(2026, 1, 1), date(2027, 12, 31))
_TIERS = ["unknown", "<100k", "100k-1M", "1M-10M", ">10M"]


def _name(title: str) -> tuple[str, list[str]]:
    """'Roadmap 2025-2028: X. Hosts: A, B' -> ('X', ['A', 'B'])."""
    name, hosts = title.split(": ", 1)[1].rsplit(". Hosts: ", 1)
    return name, [h.strip() for h in re.split(r",\s*(?![^()]*\))", hosts) if h.strip()]


def roadmap_signals_and_predictions(grants: list[dict], as_of: date, run_id: str,
                                    name_ids: dict[str, str] | None = None) -> tuple[list[Signal], list[Prediction]]:
    """grants: research_fi signal rows (dicts). name_ids: extra buyer name -> buyer_id map (for English names)."""
    if as_of > WINDOW[1]:
        return [], []
    case = load_case("fi-roadmap")
    sigs, preds = [], []
    for ev in case.events:
        if not ev.title.startswith("Roadmap 2025-2028:") or ev.date > as_of:
            continue
        name, hosts = _name(ev.title)
        short = re.sub(r"\s*\(.*?\)", "", name).casefold()
        matched = [g for g in grants if g["public_date"] <= as_of and max(
            fuzz.token_set_ratio(short, (g["title"] or "").casefold()),
            fuzz.token_set_ratio(short, (g.get("title_en") or "").casefold())) >= 90]
        found = {c for g in matched for c in g["product_classes"] or [] if c != "other"} | \
            product_classes(" ".join(f"{g['title']} {g['expected_purchase'] or ''}" for g in matched))
        # the hit matcher rule over the union of all grants: X-ray in a diffractometer grant is not X-ray imaging
        classes = sorted(c for c in found if not SUPPRESS.get(c, set()) & found)
        purchases = sorted({g["expected_purchase"] for g in matched if g["expected_purchase"]})
        # no cut here: the card cuts it at a word boundary (run.purchase_text)
        expected = "; ".join(purchases) or f"research infrastructure equipment for {name}"
        sid = "roadmap:" + hashlib.sha1(name.encode()).hexdigest()[:12]
        sig = Signal(signal_id=sid, family="papers_grants", source=ev.source, url=ev.url, public_date=ev.date,
                     date_confidence="high", retrieved_at=datetime.combine(ev.date, datetime.min.time()),
                     language="en", title=ev.title[:200], quote=ev.quote or ev.title, quote_en=ev.quote or ev.title,
                     buyer_name=hosts[0], country="FI", kind="infrastructure_roadmap", expected_purchase=expected,
                     product_classes=classes, extractor="desk.roadmap.v1 (cases/fi-roadmap.yaml)")
        sigs.append(sig)
        for host in hosts:
            bid = lookup_buyer_id(host, "FI") or (name_ids or {}).get(host)
            own = [g for g in matched if bid and g["buyer_id"] == bid]
            tier = max((g["value_tier"] or "unknown" for g in own), key=_TIERS.index, default="unknown")
            preds.append(Prediction(
                prediction_id=f"{PLAYBOOK_ID}:{sid}:{bid or host}", run_id=run_id, playbook_id=PLAYBOOK_ID,
                playbook_version=1, as_of=as_of, signal_ids=[sid] + [g["signal_id"] for g in own],
                buyer_id=bid, buyer_name=host, country="FI", expected_purchase=expected,
                cpv_prefixes=sorted({c[:3] for g in own for c in g["cpv_guess"] or [] if len(c) >= 3}),
                window_start=max(WINDOW[0], as_of), window_end=WINDOW[1], score=0.5, value_tier=tier))
    return sigs, preds
