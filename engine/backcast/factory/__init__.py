"""Playbook factory and backtest entry points for the CLI and the MCP server (ws7)."""
from __future__ import annotations

from datetime import date


def run_playbook(playbook_id: str, as_of: date | str, countries: list[str] | None = None) -> list[dict]:
    """Fire one playbook on every signal public on or before as_of. Returns open predictions (no outcome)."""
    from backcast.backtest import harness as H
    from backcast.factory import runtime as R
    as_of = date.fromisoformat(str(as_of)) if not isinstance(as_of, date) else as_of
    f = R.find(playbook_id)
    pb, raw = R.load(f), R.load_raw(f)
    if countries:
        pb = pb.model_copy(update={"countries": countries})
    preds = H.simulate(pb, raw, H.Period("live", 0, as_of, as_of))
    return [{k: (v.isoformat() if isinstance(v, date) else v) for k, v in p.items()} for p in preds]


def backtest_playbook(playbook_id: str, fold: int | None = None) -> dict:
    """Backtest one playbook. fold None: train, test and both folds with the gate. 0: train and test. 1 or 2: one fold."""
    from backcast.backtest.report import backtest_run
    s = backtest_run(playbook=playbook_id, fold=fold, write=False, refresh_yaml=False)
    return s["playbooks"][playbook_id]


def propose_playbooks(n: int = 3) -> list[dict]:
    """The factory's propose and compile steps only. Returns candidates with compile errors. Nothing is written."""
    from backcast.factory import loop as L
    from backcast.factory import runtime as R
    from backcast.llm.client import complete
    cat = R.catalog()
    out = []
    for j in L.jobs_for([], 0, n):
        res = complete(**j["job"])
        for item in (res.playbooks if res else []):
            raw, errs = L._parse(item.yaml, cat)
            out.append({"yaml": item.yaml, "note_md": item.note_md, "compile_errors": errs})
    return out


def factory_run(dry_run: bool = False, **kw) -> dict:
    from backcast.factory.loop import factory_run as run
    return run(dry_run=dry_run, **kw)


def backtest_run(playbook: str | None = None, fold: int | None = None, **kw) -> dict:
    from backcast.backtest.report import backtest_run as run
    return run(playbook=playbook, fold=fold, **kw)


def write_report() -> dict:
    from backcast.backtest.report import write_report as write
    return write()
