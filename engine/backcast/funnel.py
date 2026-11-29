"""Funnel runs (spec 7.10, R9, R12): stage counts, the rule at each stage and the LLM cost at each stage.

Producers call `record(run_id, kind, stages)` once per run. It writes table `funnel_runs`, part = kind.
`system_run()` builds one funnel over the current tables, so the UI has a funnel before any run records one.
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


def _cost_per(stages: list[FunnelStage], name: str) -> float | None:
    n = next((s.count for s in stages if s.stage == name), 0)
    return round(sum(s.llm_cost_usd for s in stages) / n, 6) if n else None


def to_export(run: FunnelRun) -> FunnelExport:
    stages = [FunnelStage.model_validate(s) for s in json.loads(run.stages_json)]
    return FunnelExport(run_id=run.run_id, created_at=run.created_at, kind=run.kind, stages=stages,
                        cost_per_signal_usd=_cost_per(stages, "signals extracted"), cost_per_hit_usd=_cost_per(stages, "hits"))


def system_run() -> FunnelRun:
    """One funnel over everything in the tables now: fetched items, LLM reads, signals, buyer links, predictions."""
    con = connect()
    one = lambda q: con.execute(q).fetchone()[0] or 0  # noqa: E731
    hf = one("SELECT count(*) FROM hf_notices") if path("hf_notices").exists() else 0
    db = ops()
    fetched = db.execute("SELECT count(*) FROM fetch_log WHERE status BETWEEN 200 AND 299").fetchone()[0]
    sources = db.execute("SELECT count(DISTINCT source) FROM fetch_log WHERE status BETWEEN 200 AND 299").fetchone()[0]
    llm_calls, llm_cost = db.execute("SELECT count(*), coalesce(sum(cost_usd), 0) FROM budget_ledger WHERE cached = 0").fetchone()
    signals = one("SELECT count(*) FROM signals")
    linked = one("SELECT count(*) FROM signals WHERE buyer_id IS NOT NULL")
    preds = one("SELECT count(*) FROM predictions")
    hits = one("SELECT count(*) FROM predictions WHERE outcome = 'hit'")
    last = max([p.stat().st_mtime for p in table_path("signals").parent.glob("*.parquet")] or [0])
    stages = [
        FunnelStage(stage="sources scanned", count=sources + (1 if hf else 0),
                    rule="The provided dataset plus each public source that connectors/http.py fetched from"),
        FunnelStage(stage="items fetched", count=hf + fetched, rule="Dataset notices plus fetched pages and API answers"),
        FunnelStage(stage="items read by an LLM", count=llm_calls, llm_cost_usd=round(llm_cost, 6),
                    rule="Only the prefilter shortlist goes to an LLM; cached repeats are free and not counted"),
        FunnelStage(stage="signals extracted", count=signals,
                    rule="A signal needs a fetched URL, a public date and an exact quote"),
        FunnelStage(stage="signals linked to a buyer", count=linked,
                    rule="Registration id, exact name, then fuzzy name inside the country"),
    ]
    if preds:
        stages += [FunnelStage(stage="predictions", count=preds, rule="A live playbook fired as of a weekly date"),
                   FunnelStage(stage="hits", count=hits, rule="A real tender matched the prediction inside its window")]
    return FunnelRun(run_id="system", created_at=datetime.fromtimestamp(last).replace(microsecond=0) if last else datetime(2026, 1, 1),
                     kind="system", stages_json=json.dumps([s.model_dump() for s in stages], ensure_ascii=False))


def runs(include_system: bool = True) -> list[FunnelExport]:
    """Every recorded run, newest first, then the system funnel."""
    rows = sorted(read_rows("funnel_runs"), key=lambda r: (r.created_at, r.run_id), reverse=True)
    return [to_export(r) for r in rows] + ([to_export(system_run())] if include_system else [])


def get(run_id: str) -> FunnelExport | None:
    return next((r for r in runs() if r.run_id == run_id), None)
