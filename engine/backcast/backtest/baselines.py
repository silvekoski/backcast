"""Baselines for the backtest (spec 7.5). Deterministic, no LLM.

For each test tender (the first call of a procedure in the test period):
- B0, call for tenders: lead 0.
- B1, prior information: the earliest PIN or market consultation linked to the procedure, or a prior_info_notice
  signal of the same buyer and CPV prefix 0 to 18 months before the call.
- B2, contract clock: an earlier award of the same buyer and CPV prefix whose contract ends 3 to 12 months after
  the call (lead from the award publication), or a cancellation of the same buyer and CPV prefix 0 to 6 months
  before the call.
`baseline_predictions(as_of)` turns contract clock signals into predictions for the ws4 harness.

Run: uv run python -m backcast.backtest.baselines
"""
from __future__ import annotations

import json
import statistics
from collections import defaultdict
from datetime import date, timedelta

from backcast.config import config
from backcast.db.store import connect
from backcast.models import BaselineRow

PIN_DAYS, CANCEL_DAYS = 548, 182
END_MIN_DAYS, END_MAX_DAYS = 91, 365
WINDOWS = {  # kind -> (playbook_id, start offset, end offset), days from the anchor date
    "contract_end": ("B2_contract_end", -365, -91),
    "cancellation": ("B2_cancellation", 0, 182),
    "prior_info_notice": ("B1_prior_info", 0, 365),
}


def _digits() -> int:
    return config()["backtest"]["cpv_match_digits"]


def _cpv(codes, digits: int) -> set[str]:
    return {c[:digits] for c in codes or [] if c and len(c) >= digits}


def _rows(con, sql: str, params=None) -> list[dict]:
    rel = con.execute(sql, params or [])
    cols = [c[0] for c in rel.description]
    return [dict(zip(cols, r)) for r in rel.fetchall()]


def load_signals(con=None) -> list[dict]:
    con = con or connect()
    rows = _rows(con, "SELECT signal_id, kind, public_date, buyer_id, buyer_name, country, cpv_guess, title, quote, "
                      "url, value_tier, details_json FROM signals WHERE family = 'contract_clock'")
    for r in rows:
        d = json.loads(r["details_json"] or "{}")
        r["contract_end"] = date.fromisoformat(d["contract_end"]) if d.get("contract_end") else None
    return rows


def test_tenders(start: date, end: date, con=None) -> list[dict]:
    con = con or connect()
    return _rows(con, "SELECT procedure_id, call_ref, call_date, buyer_id, country, cpv_codes, prior_info_ref, "
                      "prior_info_date, link_method FROM procedures WHERE call_date BETWEEN ? AND ? "
                      "ORDER BY call_date, procedure_id", [start, end])


def compute(start: date | None = None, end: date | None = None, tenders: list[dict] | None = None,
            signals: list[dict] | None = None) -> list[dict]:
    """One dict per test tender with the B1 and B2 lead times (None when the baseline has no signal)."""
    bt = config()["backtest"]
    start = start or date.fromisoformat(str(bt["test_start"]))
    end = end or date.fromisoformat(str(bt["test_end"]))
    con = None if tenders is not None and signals is not None else connect()
    tenders = tenders if tenders is not None else test_tenders(start, end, con)
    signals = signals if signals is not None else load_signals(con)
    digits = _digits()
    by_buyer = defaultdict(list)
    for s in signals:
        if s["buyer_id"]:
            by_buyer[s["buyer_id"]].append(s)
    out = []
    for t in tenders:
        day, cpv = t["call_date"], _cpv(t["cpv_codes"], digits)
        b1 = []
        if t["prior_info_date"] and t["prior_info_date"] <= day:
            b1.append(((day - t["prior_info_date"]).days, t["prior_info_ref"], "procedure:" + t["link_method"]))
        b2 = []
        for s in by_buyer.get(t["buyer_id"], []):
            gap = (day - s["public_date"]).days
            if not (cpv & _cpv(s["cpv_guess"], digits)):
                continue
            if s["kind"] == "prior_info_notice" and 0 <= gap <= PIN_DAYS:
                b1.append((gap, s["signal_id"], "signal"))
            elif s["kind"] == "contract_end" and gap > 0 and s["contract_end"] and \
                    END_MIN_DAYS <= (s["contract_end"] - day).days <= END_MAX_DAYS:
                b2.append((gap, s["signal_id"], "contract_end"))
            elif s["kind"] == "cancellation" and 0 <= gap <= CANCEL_DAYS:
                b2.append((gap, s["signal_id"], "cancellation"))
        e1, e2 = max(b1, default=None), max(b2, default=None)
        out.append(dict(procedure_id=t["procedure_id"], call_ref=t["call_ref"], call_date=day,
                        buyer_id=t["buyer_id"], country=t["country"], b0_lead=0,
                        b1_lead=e1[0] if e1 else None, b1_ref=e1[1] if e1 else None, b1_via=e1[2] if e1 else None,
                        b2_lead=e2[0] if e2 else None, b2_ref=e2[1] if e2 else None, b2_via=e2[2] if e2 else None))
    return out


def _row(name: str, label: str, leads: list[int]) -> BaselineRow:
    return BaselineRow(baseline=name, name=label, tenders_covered=len(leads),
                       median_lead_days=statistics.median(leads) if leads else None,
                       share_over_365=round(sum(x >= 365 for x in leads) / len(leads), 3) if leads else None,
                       share_under_180=round(sum(x < 180 for x in leads) / len(leads), 3) if leads else None)


def baseline_rows(results: list[dict]) -> list[BaselineRow]:
    return [_row("B0", "Call for tenders", [0 for _ in results]),
            _row("B1", "Prior information notices", [r["b1_lead"] for r in results if r["b1_lead"] is not None]),
            _row("B2", "Contract clock", [r["b2_lead"] for r in results if r["b2_lead"] is not None])]


def baseline_predictions(as_of: date, signals: list[dict] | None = None) -> list[dict]:
    """Prediction dicts (fields of models.Prediction) from contract clock signals public on or before as_of.
    The window starts no earlier than as_of. A window that closed before as_of gives no prediction.
    prediction_id does not depend on as_of, so the harness can count one prediction per signal."""
    digits = _digits()
    out = []
    for s in signals if signals is not None else load_signals():
        if s["public_date"] > as_of or s["kind"] not in WINDOWS:
            continue
        anchor = s["contract_end"] if s["kind"] == "contract_end" else s["public_date"]
        if anchor is None:
            continue
        playbook, a, b = WINDOWS[s["kind"]]
        start, end = max(anchor + timedelta(days=a), as_of), anchor + timedelta(days=b)
        if end < as_of:
            continue
        out.append(dict(
            prediction_id=f"{playbook}:{s['signal_id']}", run_id="baseline", playbook_id=playbook,
            playbook_version=1, as_of=as_of, signal_ids=[s["signal_id"]], buyer_id=s["buyer_id"],
            buyer_name=s["buyer_name"], country=s["country"],
            expected_purchase=(s["quote"] or s["title"] or "").split("\n")[0][:300],
            cpv_prefixes=sorted(_cpv(s["cpv_guess"], digits)), window_start=start, window_end=end, score=1.0,
            value_tier=s["value_tier"] or "unknown"))
    return out


def run() -> dict:
    results = compute()
    n = len(results)
    rows = baseline_rows(results)
    by_via = defaultdict(int)
    for r in results:
        if r["b1_via"]:
            by_via["b1_" + r["b1_via"]] += 1
        if r["b2_via"]:
            by_via["b2_" + r["b2_via"]] += 1
    return {"test_tenders": n,
            "baselines": [dict(r.model_dump(), coverage=round(r.tenders_covered / n, 3) if n else None) for r in rows],
            "covered_by": dict(by_via)}


if __name__ == "__main__":
    print(json.dumps(run(), indent=1, default=str))
