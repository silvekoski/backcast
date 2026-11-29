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


def system_run() -> FunnelRun:
    """One funnel over everything in the tables now: fetched items, LLM reads, signals, buyer links. The predictions
    and hits are the headline of the backtest report (live playbooks, test period), so they match the Backtest page."""
    con = connect()
    one = lambda q: con.execute(q).fetchone()[0] or 0  # noqa: E731
    hf = one("SELECT count(*) FROM hf_notices") if path("hf_notices").exists() else 0
    db = ops()
    fetched = db.execute("SELECT count(*) FROM fetch_log WHERE status BETWEEN 200 AND 299").fetchone()[0]
    llm_calls, llm_cost = db.execute("SELECT count(*), coalesce(sum(cost_usd), 0) FROM budget_ledger WHERE cached = 0").fetchone()
    signals = one("SELECT count(*) FROM signals")
    linked = one("SELECT count(*) FROM signals WHERE buyer_id IS NOT NULL")
    sources = one("SELECT count(DISTINCT source) FROM signals")  # the same count as "signal_sources" in meta.json
    rep = _report()
    ov = rep.get("overall") or {}
    last = max([p.stat().st_mtime for p in table_path("signals").parent.glob("*.parquet")] or [0])
    stages = [
        FunnelStage(stage="sources scanned", count=sources, rule="Distinct sources of the signals in table signals"),
        FunnelStage(stage="items fetched", count=hf + fetched, rule="Dataset notices plus fetched pages and API answers"),
        FunnelStage(stage="items read by an LLM", count=llm_calls, llm_cost_usd=round(llm_cost, 6),
                    rule="Only the prefilter shortlist goes to an LLM; cached repeats are free and not counted"),
        FunnelStage(stage="signals extracted", count=signals,
                    rule="A signal needs a fetched URL, a public date and an exact quote"),
        FunnelStage(stage="signals linked to a buyer", count=linked,
                    rule="Registration id, exact name, then fuzzy name inside the country"),
    ]
    if ov.get("hits") is not None:
        scope = f"live playbooks, test period of backtest {rep.get('run_id')}"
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
