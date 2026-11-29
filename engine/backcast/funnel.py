"""Funnel runs (spec 7.10, R9, R12): stage counts, the rule at each stage and the LLM cost at each stage.

Producers call `record(run_id, kind, stages)` once per run. It writes table `funnel_runs`, part = kind.
`system_run()` builds one funnel over the current tables, so the UI has a funnel before any run records one.
Cost per signal, cost per hit and the hit count have one definition each: the backtest report (spec 0.1 item 2).
"""
from __future__ import annotations

import json
from datetime import datetime

from backcast.config import path
from backcast.db.store import connect, ops, read_rows, table_path, write_table
from backcast.models import FunnelExport, FunnelRun, FunnelStage

# spec 7.10, in order
STAGES = [
    "sources scanned", "items fetched", "items after the prefilter", "items read by an LLM", "signals extracted",
    "signals linked to a buyer", "predictions", "predictions matched to a supplier", "ranked",
    "after the review pass", "after the cap",
]


def record(run_id: str, kind: str, stages: list[FunnelStage | dict], created_at: datetime | None = None) -> FunnelRun:
    """Add or replace one run in funnel_runs (part = kind). Other runs of the same kind stay."""
    st = [FunnelStage.model_validate(s if isinstance(s, dict) else s.model_dump()) for s in stages]
    row = FunnelRun(run_id=run_id, created_at=created_at or datetime.now().replace(microsecond=0), kind=kind,
                    stages_json=json.dumps([s.model_dump() for s in st], ensure_ascii=False))
    old = read_rows("funnel_runs", "WHERE kind = ? AND run_id <> ?", [kind, run_id]) if table_path("funnel_runs", kind).exists() else []
    write_table("funnel_runs", [*old, row], part=kind)
    return row


def _report() -> dict:
    """backtest.json, the one place where cost per signal, cost per hit and the headline hits are computed."""
    p = path("ui_data") / "backtest.json"
    return json.loads(p.read_text()) if p.exists() else {}


def to_export(run: FunnelRun) -> FunnelExport:
    """Only the runs over the whole pipeline (system, desk) carry cost per signal and per hit, from the backtest report."""
    stages = [FunnelStage.model_validate(s) for s in json.loads(run.stages_json)]
    rep = _report() if run.kind in ("system", "desk") else {}
    return FunnelExport(run_id=run.run_id, created_at=run.created_at, kind=run.kind, stages=stages,
                        cost_per_signal_usd=rep.get("cost_per_signal_usd"), cost_per_hit_usd=rep.get("cost_per_hit_usd"))


def upstream_stages(con, sigs: list[dict], scope: str) -> list[FunnelStage]:
    """The first six stages of spec 7.10, one definition for every run (system and desk), so the same stage means the
    same thing in each run. sigs: the signals in scope (keys extractor and buyer_id), scope: the rule of that set."""
    n_sources = con.execute("SELECT count(DISTINCT source) FROM (SELECT source FROM signals UNION ALL "
                            "SELECT source FROM notices)").fetchone()[0]
    n_notices = con.execute("SELECT count(*) FROM notices").fetchone()[0]
    db = ops()
    n_fetch = db.execute("SELECT count(*) FROM fetch_log WHERE status BETWEEN 200 AND 299").fetchone()[0]
    upstream = "workstream NOT IN ('desk', 'dev', 'ws6', 'demo')"
    n_llm, llm_cost = db.execute(f"SELECT count(*), COALESCE(SUM(cost_usd), 0) FROM budget_ledger WHERE cached = 0 "
                                 f"AND {upstream}").fetchone()
    by_llm = sum(1 for s in sigs if any(x in (s.get("extractor") or "") for x in "+/"))  # module+prompt
    st = [
        ("sources scanned", n_sources, "distinct signal sources and notice portals in the tables", 0.0),
        ("items fetched", n_notices + n_fetch, "notices (dataset and TED API) plus pages and API calls in fetch_log", 0.0),
        ("items after the prefilter", len(sigs) - by_llm + n_llm,
         "lower bound: signals from rule-only extractors plus items that an LLM read", 0.0),
        ("items read by an LLM", n_llm, "uncached LLM calls of the source workstreams in the ledger", llm_cost),
        ("signals extracted", len(sigs), scope, 0.0),
        ("signals linked to a buyer", sum(1 for s in sigs if s.get("buyer_id")), "buyer_id resolved", 0.0),
    ]
    return [FunnelStage(stage=a, count=int(b), rule=c, llm_cost_usd=round(float(d), 6)) for a, b, c, d in st]


def system_run() -> FunnelRun:
    """One funnel over everything in the tables now: the spec 7.10 upstream stages (same definitions as the desk),
    then the product predictions and hits. Those are the headline of the backtest report (live playbooks only, test
    period; no candidates, no baselines), so they match the Backtest page and its cost per hit."""
    con = connect()
    sigs = [{"extractor": e, "buyer_id": b} for e, b in con.execute("SELECT extractor, buyer_id FROM signals").fetchall()]
    stages = upstream_stages(con, sigs, "all signals in table signals")
    rep = _report()
    ov = rep.get("overall") or {}
    last = max([p.stat().st_mtime for p in table_path("signals").parent.glob("*.parquet")] or [0])
    if ov.get("hits") is not None:
        scope = f"{ov.get('slice_value') or 'live'} playbooks only, test period of backtest {rep.get('run_id')}"
        stages += [FunnelStage(stage="predictions", count=ov["hits"] + (ov.get("false_alarms") or 0) + (ov.get("pending") or 0),
                               rule=f"A playbook fired as of a weekly date: {scope}"),
                   FunnelStage(stage="hits", count=ov["hits"],
                               rule=f"A real tender matched the prediction inside its window: {scope}")]
    return FunnelRun(run_id="system", created_at=datetime.fromtimestamp(last).replace(microsecond=0) if last else datetime(2026, 1, 1),
                     kind="system", stages_json=json.dumps([s.model_dump() for s in stages], ensure_ascii=False))


def runs(include_system: bool = True) -> list[FunnelExport]:
    """Every recorded run, newest first, then the system funnel."""
    rows = sorted(read_rows("funnel_runs"), key=lambda r: (r.created_at, r.run_id), reverse=True)
    return [to_export(r) for r in rows] + ([to_export(system_run())] if include_system else [])


def get(run_id: str) -> FunnelExport | None:
    return next((r for r in runs() if r.run_id == run_id), None)
