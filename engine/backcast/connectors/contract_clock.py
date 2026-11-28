"""Contract clock signals from notices. Deterministic, no LLM.

At most one signal per notice. ws1 part 2 calls `signals_from_notices` for TED API notices.
"""
from __future__ import annotations

import json
from datetime import datetime

from backcast.models import Notice, Signal

EXTRACTOR = "contract_clock.v1"


def _kind(n: Notice) -> str | None:
    if n.notice_type == "prior_info":
        return "prior_info_notice"
    if n.notice_type == "award" and n.contract_end:
        return "contract_end"
    if n.notice_type == "award" and n.bids_min == 1:
        return "single_bid_award"
    if n.notice_type == "cancellation":
        return "cancellation"
    return None


_HEADLINE = {
    "prior_info_notice": "Prior information notice",
    "contract_end": "Awarded contract ends",
    "single_bid_award": "Single-bid award",
    "cancellation": "Tender cancelled",
}


def signal_from_notice(n: Notice, retrieved_at: datetime) -> Signal | None:
    kind = _kind(n)
    if not kind or not n.url:
        return None
    quote = n.title + (f"\n{n.description[:300]}" if n.description else "")
    details = {"notice_ref": n.notice_ref, "tender_id": n.tender_id, "notice_type": n.notice_type,
               "needs_translation": n.language != "en"}
    if kind == "contract_end":
        details.update(contract_end=n.contract_end.isoformat(),
                       contract_start=n.contract_start.isoformat() if n.contract_start else None,
                       duration=n.contract_duration_days, award_company=n.award_companies, bids=n.bids_min,
                       single_bid=n.bids_min == 1)
    elif kind == "single_bid_award":
        details.update(award_company=n.award_companies, bids=n.bids_min, single_bid=True)
    head = _HEADLINE[kind] + (f" {n.contract_end.isoformat()}" if kind == "contract_end" else "")
    return Signal(
        signal_id=f"cc:{n.notice_ref}", family="contract_clock", source=n.source, url=n.url,
        public_date=n.published_at, date_confidence="high", retrieved_at=retrieved_at,
        language=n.language or "unknown", title=f"{head}: {n.title}"[:200], quote=quote,
        quote_en=quote,  # shortcut: no LLM translation here, needs_translation flags it for a later pass
        buyer_id=n.buyer_id, buyer_name=n.buyer_name, location=n.nuts_codes[0] if n.nuts_codes else None,
        country=n.country, kind=kind, cpv_guess=n.cpv_codes, value_tier=n.value_tier, extractor=EXTRACTOR,
        details_json=json.dumps(details, ensure_ascii=False),
    )


def signals_from_notices(notices: list[Notice], retrieved_at: datetime) -> tuple[list[Signal], int]:
    """Returns (signals, count of eligible notices skipped because they have no url)."""
    out, no_url = [], 0
    for n in notices:
        s = signal_from_notice(n, retrieved_at)
        if s:
            out.append(s)
        elif _kind(n) and not n.url:
            no_url += 1
    return out, no_url
