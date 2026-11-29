"""Backtest metrics (spec 7.5), the gate (spec 7.4) and the base-rate check against overfitting (R18).

Counting rules:
- precision = hits / (hits + false alarms). Pending predictions are never false alarms and stay out of precision.
- Lead time metrics use hits whose earliest signal has date_confidence high or medium.
- buyers and countries count the hits only. The gate counts distinct tenders hit, so two predictions that hit
  the same tender count once.
- hits_missed_by_baselines: hit tenders that neither B1 nor B2 (backtest/baselines.py) covers.
- Base rate: for each resolved prediction, the share of buyers of the same type and country that publish a tender
  with an overlapping CPV prefix inside the same window. Buyers and tenders come from the same universe as the hits
  (buyers of the TED API universe, dataset and TED tenders). The mean over the playbook's predictions is the base rate.
  lift = precision / base rate. The base rate needs only a CPV match while a hit also needs a text match, so the
  lift is a conservative (low) estimate.
"""
from __future__ import annotations

import statistics
from collections import defaultdict
from datetime import date

from backcast.config import config
from backcast.models import BacktestResult, GateCheck, PeriodStats

STEP_SOURCES = {"grant_extract": "research_fi", "cordis_extract": "cordis", "minutes_extract": "minutes",
                "paper_extract": "openalex", "fitout_extract": "hf_documents"}
PRODUCER_WS = ("ws2", "ws3", "ws5")
FIELD_LABELS = {"33": "medical equipment (CPV 33)", "38": "lab and precision instruments (CPV 38)",
                "39": "furniture and fit-out (CPV 39)", "45": "construction works (CPV 45)",
                "none": "no CPV"}


def _median(xs):
    return round(statistics.median(xs), 1) if xs else None


def result(preds: list[dict], run_id: str, fold: int, period: str, kind: str, value: str,
           covered: set[str] | None = None, addressable: set[str] | None = None, cost: float = 0.0
           ) -> BacktestResult:
    hits = [p for p in preds if p["outcome"] == "hit"]
    fa = sum(p["outcome"] == "false_alarm" for p in preds)
    leads = [p["lead_days"] for p in hits if p.get("lead_ok", True)]
    n = len(hits)
    rec = None
    if addressable:
        rec = round(len({p["matched_tender"] for p in hits} & addressable) / len(addressable), 4)
    return BacktestResult(
        run_id=run_id, fold=fold, period=period, slice_kind=kind, slice_value=value, hits=n, false_alarms=fa,
        pending=sum(p["outcome"] == "pending" for p in preds),
        precision=round(n / (n + fa), 4) if n + fa else None, recall_addressable=rec,
        median_lead_days=_median(leads),
        share_over_365=round(sum(x >= 365 for x in leads) / len(leads), 3) if leads else None,
        share_under_180=round(sum(x < 180 for x in leads) / len(leads), 3) if leads else None,
        buyers=len({p["hit_buyer"] for p in hits if p.get("hit_buyer")}),
        countries=len({p["hit_country"] for p in hits if p.get("hit_country")}),
        hits_missed_by_baselines=len({p["matched_tender"] for p in hits} - (covered or set())) if covered is not None
        else 0,
        llm_cost_usd=round(cost, 6), cost_per_hit_usd=round(cost / n, 6) if n else None)


def period_stats(r: BacktestResult) -> PeriodStats:
    return PeriodStats(**{k: getattr(r, k) for k in PeriodStats.model_fields})


def distinct_hits(preds: list[dict]) -> int:
    return len({p["matched_tender"] for p in preds if p["outcome"] == "hit"})


def gate(test: BacktestResult, test_preds: list[dict], fold1: BacktestResult, fold2: BacktestResult,
         baseline_median: float | None, lift_value: float | None = None) -> tuple[list[GateCheck], bool]:
    """Gate checks of spec 7.4 with the config.yaml numbers as they are."""
    g = config()["gate"]
    th = distinct_hits(test_preds)
    adv = (test.median_lead_days - baseline_median) if test.median_lead_days is not None and baseline_median \
        is not None else None
    cph = test.cost_per_hit_usd if test.hits else None
    checks = [
        GateCheck(name="min_hits", passed=th >= g["min_hits"], value=th, threshold=g["min_hits"]),
        GateCheck(name="min_buyers", passed=test.buyers >= g["min_buyers"], value=test.buyers,
                  threshold=g["min_buyers"]),
        GateCheck(name="min_precision", passed=(test.precision or 0) >= g["min_precision"], value=test.precision,
                  threshold=g["min_precision"]),
        GateCheck(name="min_median_lead_days", passed=(test.median_lead_days or 0) >= g["min_median_lead_days"],
                  value=test.median_lead_days, threshold=g["min_median_lead_days"]),
        GateCheck(name="beats_baselines",
                  passed=test.hits_missed_by_baselines >= g["min_beats_baseline_hits"] or
                  (adv is not None and adv >= g["or_median_lead_advantage_days"]),
                  value={"hits_missed_by_baselines": test.hits_missed_by_baselines,
                         "median_lead_advantage_days": adv},
                  threshold={"min_beats_baseline_hits": g["min_beats_baseline_hits"],
                             "or_median_lead_advantage_days": g["or_median_lead_advantage_days"],
                             "baseline_median_lead_days": baseline_median}),
        GateCheck(name="stable_two_folds",
                  passed=all(f.hits >= 1 and (f.precision or 0) >= g["min_precision"] for f in (fold1, fold2)),
                  value={"fold1": {"hits": fold1.hits, "precision": fold1.precision},
                         "fold2": {"hits": fold2.hits, "precision": fold2.precision}},
                  threshold={"min_hits_each_fold": 1, "min_precision_each_fold": g["min_precision"]}),
        GateCheck(name="max_cost_per_hit_usd", passed=cph is not None and cph <= g["max_cost_per_hit_usd"],
                  value=cph, threshold=g["max_cost_per_hit_usd"]),
        # R18: a playbook must beat the chance that a buyer of the same type tenders this class anyway
        GateCheck(name="min_lift_over_base_rate", passed=lift_value is not None and lift_value >= g.get("min_lift", 1.2),
                  value=lift_value, threshold=g.get("min_lift", 1.2)),
    ]
    return checks, all(c.passed for c in checks)


# --------------------------------------------------------------------------- base rate (R18)

class BaseRate:
    def __init__(self, d, period_tag: str = ""):
        self.d = d
        self.by_cc = defaultdict(list)       # (country, cpv2) -> [(first date, buyer_id, cpv codes)]
        self.pop = defaultdict(set)          # (country, buyer type) -> buyers with a tender
        # Same universe as the hits: buyers of the TED API universe with their dataset and TED tenders. Without a
        # universe (tests, old data) the dataset tenders of every buyer.
        obs = getattr(d, "universe_buyers", None)
        for tid, m in d.tender_meta.items():
            if not m["buyer_id"] or (m["buyer_id"] not in obs if obs else m["origin"] != "dataset"):
                continue
            btype = d.buyer_type(m["buyer_id"]) or "other"
            self.pop[(m["country"], btype)].add(m["buyer_id"])
            self.pop[(m["country"], "*")].add(m["buyer_id"])
            for c2 in {c[:2] for c in m["cpv"] or [] if c}:
                self.by_cc[(m["country"], c2)].append((m["first"], m["buyer_id"], m["cpv"] or []))

    def one(self, p: dict, start: date, end: date) -> float | None:
        btype = self.d.buyer_type(p.get("buyer_id")) or "*"
        pop = self.pop.get((p.get("country"), btype)) or set()
        if not pop:
            return None
        pre = [x[:3] for x in p.get("cpv_prefixes") or [] if x]
        if pre:
            rows = [r for c2 in {x[:2] for x in pre} for r in self.by_cc.get((p.get("country"), c2), [])]
            ok = {b for day, b, cpv in rows if start <= day <= end and b in pop
                  and any(c.startswith(x) for c in cpv for x in pre)}
        else:
            ok = {b for (ctry, _), rows in self.by_cc.items() if ctry == p.get("country")
                  for day, b, _ in rows if start <= day <= end and b in pop}
        return len(ok) / len(pop)

    def rate(self, preds: list[dict], period_end: date) -> float | None:
        vals = [self.one(p, p["window_start"], min(p["window_end"], period_end)) for p in preds
                if p["outcome"] in ("hit", "false_alarm")]
        vals = [v for v in vals if v is not None]
        return round(sum(vals) / len(vals), 4) if vals else None


def lift(precision: float | None, base: float | None) -> float | None:
    return round(precision / base, 2) if precision is not None and base else None


# --------------------------------------------------------------------------- LLM cost from the ledger (spec 6.3)

def ledger() -> dict:
    """Spend by step: signal producers, factory, detective, all."""
    from backcast.llm.client import budget_lines
    lines = budget_lines()
    by_step = defaultdict(float)
    for ln in lines:
        by_step[(ln["workstream"], ln["step"])] += ln["cost_usd"]
    producer = sum(v for (ws, _), v in by_step.items() if ws in PRODUCER_WS)
    return {"lines": lines, "by_step": dict(by_step), "producer_usd": round(producer, 6),
            "factory_usd": round(sum(v for (ws, _), v in by_step.items() if ws == "factory"), 6),
            "detective_usd": round(sum(v for (ws, _), v in by_step.items() if ws == "detective"), 6),
            "total_usd": round(sum(by_step.values()), 6)}


def per_signal_cost(d, led: dict | None = None) -> dict[str, float]:
    """USD per signal for each source that an LLM step produced."""
    led = led or ledger()
    n = defaultdict(int)
    for s in d.signals:
        n[s["source"]] += 1
    out = defaultdict(float)
    for (ws, step), usd in led["by_step"].items():
        src = STEP_SOURCES.get(step)
        if src and n[src]:
            out[src] += usd / n[src]
    return dict(out)


def playbook_cost(pb, d, period_end: date, psc: dict[str, float], led: dict | None = None) -> float:
    """Extraction cost of every signal the playbook's trigger reads, plus its own LLM steps."""
    t = pb.trigger
    usd = sum(psc.get(s["source"], 0.0) for s in d.signals if s["public_date"] <= period_end
              and s["family"] == t.family and (not t.sources or s["source"] in t.sources)
              and (not t.kinds or s["kind"] in t.kinds))
    led = led or ledger()
    usd += sum(v for (ws, step), v in led["by_step"].items() if ws == "factory" and step == f"llm_step:{pb.id}")
    return usd


def chance_p(hits: int, false_alarms: int, base: float | None) -> float | None:
    """Chance of `hits` or more hits in hits + false_alarms resolved predictions when each one hits with the base
    rate (binomial tail). The base rate needs only a CPV match, so this overstates the chance (a cautious p-value)."""
    if not hits or base is None:
        return None
    from scipy.stats import binom
    return float(binom.sf(hits - 1, hits + false_alarms, base))
