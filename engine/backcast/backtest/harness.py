"""Backtest harness (spec 7.5). Deterministic except for cached playbook LLM steps.

- Weekly as-of dates in each period (config.yaml `backtest`). A playbook sees only signals with public_date <= as_of.
- Each signal is offered to a playbook once, at the first as-of date where it is visible. Signals that give the same
  (playbook, buyer, CPV, purchase) key at that date form one signal set and one prediction. While that prediction's
  window is open, later signals with the same key do not fire again.
- The window never starts before as_of. A window that closed before as_of gives no prediction.
- Outcome (ws1 hit matcher): hit when a tender (competition, or an award without a call) of the predicted buyer
  matches inside the window and its first call is inside the evaluated period. The tender can be a dataset tender or
  a TED API notice (connectors/ted_universe.py, origin "ted_api"): same rule for playbooks and baselines.
  `hit_origin` says which. A prediction cannot hit the tender its own signal came from. False alarm when the window
  closed inside the data. Else pending.
- Lead time = first call date of the matched tender minus the earliest signal public date.
  Signals with date_confidence "low" stay out of lead time metrics (`lead_ok` False).
- Periods: train = 365 days before train_end. Test fold 0 = test_start..data end. Fold 1 = test_start..fold2_split,
  fold 2 = fold2_split..data end (stability check).
"""
from __future__ import annotations

import bisect
import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache

from backcast.config import config
from backcast.db.store import connect, table_path
from backcast.factory import runtime as R

TENDER_TYPES = ("competition", "award")
TWIN_DAYS = 7  # a TED API tender this close to the own tender of the signal counts as its copy


@dataclass(frozen=True)
class Period:
    name: str          # "train" | "test"
    fold: int
    start: date
    end: date          # inclusive, never after the last dataset date

    @property
    def tag(self) -> str:
        return f"{self.name}{self.fold}"


def _d(x) -> date:
    return x if isinstance(x, date) else date.fromisoformat(str(x))


def _rows(con, sql: str, params=None) -> list[dict]:
    rel = con.execute(sql, params or [])
    cols = [c[0] for c in rel.description]
    return [dict(zip(cols, r)) for r in rel.fetchall()]


@lru_cache(maxsize=1)
def data_end() -> date:
    return connect().execute("SELECT max(published_at) FROM notices WHERE origin = 'dataset'").fetchone()[0]


def periods() -> dict[str, Period]:
    bt = config()["backtest"]
    train_end, t0, t1, split = (_d(bt[k]) for k in ("train_end", "test_start", "test_end", "fold2_split"))
    end = min(t1, data_end())
    return {"train": Period("train", 0, train_end - timedelta(days=365), train_end - timedelta(days=1)),
            "test": Period("test", 0, t0, end),
            "fold1": Period("test", 1, t0, split - timedelta(days=1)),
            "fold2": Period("test", 2, split, end)}


def as_of_dates(p: Period) -> list[date]:
    step = config()["backtest"]["step_days"]
    out, d = [], p.start
    while d <= p.end:
        out.append(d)
        d += timedelta(days=step)
    return out


# --------------------------------------------------------------------------- data, loaded once

class Data:
    def __init__(self, con=None):
        con = con or connect()
        self.signals = _rows(con, "SELECT * FROM signals ORDER BY public_date, signal_id")
        for s in self.signals:
            s["details"] = json.loads(s.get("details_json") or "{}")
        self.by_id = {s["signal_id"]: s for s in self.signals}
        self.buyers = {b["buyer_id"]: b for b in _rows(con, "SELECT * FROM buyers")}
        # first call of each tender (dataset), else its first award (direct awards)
        self.first_date: dict[str, date] = {}
        self.tender_meta: dict[str, dict] = {}
        for r in _rows(con, """
            SELECT tender_id, origin, coalesce(min(published_at) FILTER (WHERE notice_type = 'competition'),
                   min(published_at) FILTER (WHERE notice_type = 'award')) AS first,
                   any_value(buyer_id) AS buyer_id, any_value(country) AS country,
                   flatten(list(cpv_codes)) AS cpv, any_value(title) FILTER (WHERE notice_type = 'competition') AS title
            FROM notices WHERE NOT coalesce(stub, false) AND notice_type IN ('competition', 'award') GROUP BY tender_id, origin"""):
            if r["first"]:
                self.first_date[r["tender_id"]] = r["first"]
                self.tender_meta[r["tender_id"]] = r
        # buyer history for derived flags: sorted first-call dates with CPV codes. The TED API hit universe only
        # scores outcomes, so it stays out of the flags and the playbooks fire as before.
        uni = table_path("notices", "ted_api_test")
        uni = {r[0] for r in con.execute("SELECT DISTINCT tender_id FROM read_parquet(?)", [uni.as_posix()])
               .fetchall()} if uni.exists() else set()
        hist = defaultdict(list)
        for tid, m in self.tender_meta.items():
            if m["buyer_id"] and tid not in uni:
                hist[m["buyer_id"]].append((m["first"], tuple(sorted({c[:3] for c in m["cpv"] or [] if c}))))
        self.history = {b: sorted(v) for b, v in hist.items()}
        # buyers seen in the TED API universe: their tenders are fully observed (dataset plus TED)
        self.universe_buyers = {self.tender_meta[t]["buyer_id"] for t in uni if t in self.tender_meta} - {None}
        self._matcher = None

    @property
    def matcher(self):
        if self._matcher is None:
            from backcast.linker.hit_matcher import default_matcher
            self._matcher = default_matcher()
        return self._matcher

    def derived(self, s: dict) -> dict:
        """Buyer flags from tenders published before the signal date only (no look-ahead)."""
        h = self.history.get(s.get("buyer_id") or "", [])
        i = bisect.bisect_left(h, (s["public_date"],))
        cpv = [c for c in s.get("cpv_guess") or [] if c]
        same = any(any(p.startswith(c[:3]) or c.startswith(p) for c in cpv) for _, ps in h[:i] for p in ps) \
            if cpv else False
        return {"has_prior_tender_same_cpv": same, "n_tenders_before": i}

    def context(self, s: dict) -> dict:
        return R.context(s, self.buyers.get(s.get("buyer_id") or ""), self.derived(s))

    def buyer_type(self, buyer_id: str | None) -> str | None:
        return (self.buyers.get(buyer_id or "") or {}).get("buyer_type")


_DATA: Data | None = None


def data() -> Data:
    global _DATA
    if _DATA is None:
        _DATA = Data()
    return _DATA


def _resolve_buyer(name: str, country: str | None) -> str | None:
    from backcast.linker.buyers import lookup_buyer_id
    return name if name in data().buyers else lookup_buyer_id(name, country)


# --------------------------------------------------------------------------- simulation

def triggered(pb, d: Data, until: date) -> list[dict]:
    """Contexts of signals that pass the trigger (zero LLM calls), public on or before `until`."""
    out = []
    for s in d.signals:
        if s["public_date"] > until:
            break
        if s["family"] != pb.trigger.family:
            continue
        ctx = d.context(s)
        if R.trigger_passes(pb, ctx):
            out.append(ctx)
    return out


def _key(p: dict) -> tuple:
    from backcast.linker.buyers import normalize_name
    return (p["playbook_id"], p["buyer_id"] or normalize_name(p["buyer_name"] or ""), tuple(p["cpv_prefixes"]),
            R.purchase_key(p["expected_purchase"], p["cpv_prefixes"]))


def simulate(pb, raw: dict | None, period: Period, d: Data | None = None, use_llm: bool = True,
             stats: dict | None = None) -> list[dict]:
    """Prediction dicts for one playbook over the weekly as-of dates of one period."""
    d = d or data()
    trig = triggered(pb, d, period.end)
    if stats is not None:
        stats["scanned"] = stats.get("scanned", 0) + sum(1 for s in d.signals if s["public_date"] <= period.end
                                                         and s["family"] == pb.trigger.family)
        stats["triggered"] = stats.get("triggered", 0) + len(trig)
        stats["llm_items"] = stats.get("llm_items", 0) + (len(trig) if pb.llm_steps else 0)
    preds, open_by_key, i = [], {}, 0
    for as_of in as_of_dates(period):
        batch = []
        while i < len(trig) and trig[i]["signal"]["public_date"] <= as_of:
            batch.append(trig[i])
            i += 1
        for ctx in batch:
            p = R.fire(pb, ctx, as_of, raw, _resolve_buyer, use_llm)
            if p is None:
                continue
            k = _key(p)
            prev = open_by_key.get(k)
            if prev is not None and prev["window_end"] >= as_of:
                if prev["as_of"] == as_of:  # same as-of date: the signal joins the set
                    prev["signal_ids"].append(ctx["signal"]["signal_id"])
                continue
            p["prediction_id"] = f"{period.tag}:{pb.id}:v{pb.version}:{ctx['signal']['signal_id']}"
            open_by_key[k] = p
            preds.append(p)
    return preds


def simulate_baseline(period: Period, d: Data | None = None) -> list[dict]:
    """B1 and B2 predictions from backtest/baselines.py with the same as-of and one-firing rules."""
    from backcast.backtest.baselines import baseline_predictions, load_signals
    sigs = load_signals()
    seen, preds, open_by_key = set(), [], {}
    for as_of in as_of_dates(period):
        for p in baseline_predictions(as_of, sigs):
            if p["prediction_id"] in seen:
                continue
            seen.add(p["prediction_id"])
            k = _key(p)
            prev = open_by_key.get(k)
            if prev is not None and prev["window_end"] >= as_of:
                if prev["as_of"] == as_of:
                    prev["signal_ids"] += p["signal_ids"]
                continue
            p["prediction_id"] = f"{period.tag}:{p['prediction_id']}"
            open_by_key[k] = p
            preds.append(p)
    return preds


# --------------------------------------------------------------------------- scoring

def own_tenders(p: dict, d: Data) -> set[str]:
    return {d.by_id[s]["details"].get("tender_id") for s in p["signal_ids"] if s in d.by_id} - {None}


def score(preds: list[dict], period: Period, d: Data | None = None) -> list[dict]:
    """Set outcome, matched_notice_ref, lead_days, plus helper keys (matched_tender, lead_ok, hit_buyer, ...)."""
    d = d or data()
    digits = config()["backtest"]["cpv_match_digits"]
    for p in preds:
        ws, we = p["window_start"], min(p["window_end"], period.end)
        sigs = [d.by_id[s] for s in p["signal_ids"] if s in d.by_id]
        first_sig = min((s["public_date"] for s in sigs), default=p["as_of"])
        p.update(outcome=None, matched_notice_ref=None, lead_days=None, matched_tender=None, hit_buyer=None,
                 hit_country=None, local_ted_ref=None, hit_origin=None, borderline=False,
                 lead_ok=all(s["date_confidence"] != "low" for s in sigs if s["public_date"] == first_sig))
        hits = []
        if ws <= we:
            own = own_tenders(p, d)
            own_days = [d.first_date[t] for t in own if t in d.first_date]
            for c in d.matcher.match(p["buyer_id"], p["buyer_name"], p["country"], p["cpv_prefixes"],
                                     p["expected_purchase"], ws, we, digits, top_k=100):
                if c["verdict"] == "borderline":
                    p["borderline"] = True
                if c["verdict"] != "hit" or c["notice_type"] not in TENDER_TYPES or c["tender_id"] in own:
                    continue
                fd = d.first_date.get(c["tender_id"], c["published_at"])
                if not max(ws, period.start) <= fd <= we:
                    continue  # tender already public before the window or outside the period
                if (c.get("origin") or "dataset") != "dataset" and any(abs((fd - x).days) <= TWIN_DAYS for x in own_days):
                    continue  # likely the TED copy of the own tender (a national portal notice is also on TED)
                hits.append((c, fd))
        # best-ranked dataset hit first, so the dataset hit count stays as before the TED API universe
        hit = min(hits, key=lambda h: (h[0].get("origin") or "dataset") != "dataset", default=None)
        if hit:
            c, fd = hit
            p.update(outcome="hit", matched_notice_ref=c["notice_ref"], matched_tender=c["tender_id"],
                     lead_days=(fd - first_sig).days, hit_buyer=c.get("buyer_id") or p["buyer_id"],
                     hit_country=c.get("country") or p["country"], matched_url=c.get("url"),
                     hit_origin=c.get("origin") or "dataset")
        elif p["window_end"] <= period.end:
            p["outcome"] = "false_alarm"
        else:
            p["outcome"] = "pending"
    return preds


def ted_api_check(preds: list[dict], limit: int = 200) -> int:
    """Look for false alarms on TED (the dataset is a sample). Sets `ted_ref` and `ted_url`. Counts only a hit
    with a real notice URL whose date is inside the window. Never changes the outcome. Returns the queries made."""
    from backcast.linker.hit_matcher import match_ted_api
    n = 0
    for p in preds:
        if p["outcome"] != "false_alarm" or n >= limit or not p.get("buyer_name"):
            continue
        n += 1
        try:
            cands = match_ted_api(p["buyer_name"], p["country"], p["cpv_prefixes"], p["expected_purchase"],
                                  p["window_start"], p["window_end"], buyer_id=p["buyer_id"])
        except Exception as e:  # network trouble must not stop the backtest
            p["ted_error"] = str(e)[:200]
            continue
        for c in cands:
            if c["verdict"] == "hit" and c.get("url") and p["window_start"] <= c["published_at"] <= p["window_end"]:
                p.update(ted_ref=c["notice_ref"], ted_url=c["url"])
                break
    return n


# --------------------------------------------------------------------------- one playbook, all periods

@lru_cache(maxsize=4)
def _baseline_leads(start: date, end: date) -> list[dict]:
    """B1 and B2 lead rows (baselines.compute) for the dataset test tenders plus the TED API tenders, so that
    "missed by B1 and B2" and the gate baseline use the same tender universe as the hits."""
    from backcast.backtest.baselines import compute, load_signals
    rows = compute(start, end)
    have = {r["procedure_id"] for r in rows}  # in case the procedure linker ran over the TED API notices too
    ted = [dict(procedure_id=t, call_ref=None, call_date=m["first"], buyer_id=m["buyer_id"], country=m["country"],
                cpv_codes=m["cpv"], prior_info_ref=None, prior_info_date=None, link_method="")
           for t, m in data().tender_meta.items()
           if m["origin"] == "ted_api" and start <= m["first"] <= end and t not in have]
    return rows + (compute(start, end, ted, load_signals()) if ted else [])


@lru_cache(maxsize=4)
def covered_tenders(start: date, end: date) -> frozenset:
    """Tender ids whose first call B1 or B2 (backtest/baselines.py) saw coming."""
    rows = _baseline_leads(start, end)
    refs = [r["call_ref"] for r in rows if r["b1_lead"] is not None or r["b2_lead"] is not None]
    tid = dict(connect().execute("SELECT notice_ref, tender_id FROM notices WHERE notice_ref IN (SELECT unnest(?))",
                                 [refs]).fetchall()) if refs else {}
    return frozenset(tid.values()) | frozenset(r["procedure_id"] for r in rows
                                               if r["b1_lead"] is not None or r["b2_lead"] is not None)


@lru_cache(maxsize=1)
def baseline_median() -> float | None:
    """The larger median lead of B1 and B2 over the test tenders (the gate compares against the stronger one)."""
    from backcast.backtest.baselines import baseline_rows
    p = periods()["test"]
    meds = [r.median_lead_days for r in baseline_rows(_baseline_leads(p.start, p.end))[1:]
            if r.median_lead_days is not None]
    return max(meds) if meds else None


def evaluate(pb, raw: dict | None, run_id: str = "adhoc", d: Data | None = None, folds=("train", "test", "fold1",
             "fold2"), use_llm: bool = True, ted_limit: int = 0) -> dict:
    """Predictions, metrics, gate and base rate for one playbook."""
    from backcast.backtest import metrics as M
    d = d or data()
    P, out = periods(), {"preds": {}, "results": {}, "stats": {}}
    psc = M.per_signal_cost(d)
    for f in folds:
        st = {}
        preds = score(simulate(pb, raw, P[f], d, use_llm, st), P[f], d)
        if f == "test" and ted_limit:
            st["ted_queries"] = ted_api_check(preds, ted_limit)
        p = P[f]
        cov = covered_tenders(p.start, p.end)
        cost = M.playbook_cost(pb, d, p.end, psc)
        out["preds"][f], out["stats"][f] = preds, st
        out["results"][f] = M.result(preds, run_id, p.fold, p.name, "playbook", pb.id, set(cov), None, cost)
    if {"test", "fold1", "fold2"} <= set(folds):
        br = M.BaseRate(d).rate(out["preds"]["test"], P["test"].end)
        out["base_rate"], out["lift"] = br, M.lift(out["results"]["test"].precision, br)
        out["gate"], out["gate_passed"] = M.gate(out["results"]["test"], out["preds"]["test"],
                                                 out["results"]["fold1"], out["results"]["fold2"], baseline_median(),
                                                 out["lift"])
    return out


def evaluate_baselines(run_id: str, d: Data | None = None, folds=("train", "test", "fold1", "fold2")) -> dict:
    """B1 and B2 predictions through the same as-of, scoring and metric rules. Keyed by baseline playbook id."""
    from backcast.backtest import metrics as M
    d = d or data()
    P, out = periods(), defaultdict(lambda: {"preds": {}, "results": {}})
    for f in folds:
        p = P[f]
        preds = score(simulate_baseline(p, d), p, d)
        cov = set(covered_tenders(p.start, p.end))
        for bid in sorted({x["playbook_id"] for x in preds}):
            mine = [x for x in preds if x["playbook_id"] == bid]
            out[bid]["preds"][f] = mine
            out[bid]["results"][f] = M.result(mine, run_id, p.fold, p.name, "baseline", bid, cov)
    br = M.BaseRate(d)
    for bid, v in out.items():
        if "test" in v["preds"]:
            v["base_rate"] = br.rate(v["preds"]["test"], P["test"].end)
            v["lift"] = M.lift(v["results"]["test"].precision, v["base_rate"])
    return dict(out)
