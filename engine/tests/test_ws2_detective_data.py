"""Tender detective output (chains/main, funnel_runs/detective). Needs the dataset and a detective run."""
import json
import re

import pytest

from backcast.db.store import connect, table_path
from backcast.detective.sample import DEEP_REFS

pytestmark = pytest.mark.skipif(not table_path("chains", "main").exists(), reason="run backcast.detective first")


def _n(t):
    return re.sub(r"\s+", " ", t or "").strip()


def test_chains_trace_to_signals_with_exact_quotes():
    con = connect()
    chains = con.execute("SELECT tender_ref, links_json, earliest_lead_days, families, explanation FROM chains").fetchall()
    signals = dict(con.execute("SELECT signal_id, quote FROM signals").fetchall())
    links = [link for _, lj, *_ in chains for link in json.loads(lj)]
    assert chains and links
    assert all(1 <= link["lead_days"] <= 1096 for link in links)
    known = [link for link in links if link["signal_id"] in signals]
    assert len(known) >= 0.95 * len(links), "chains cite signals that are gone: rerun the detective"
    assert all(_n(link["quote"]) in _n(signals[link["signal_id"]]) for link in known if link["accepted"])
    for ref, lj, lead, fams, expl in chains:
        acc = [link for link in json.loads(lj) if link["accepted"]]
        assert lead == (max(link["lead_days"] for link in acc) if acc else None)
        assert bool(fams) == bool(acc) and expl.endswith(".") and ";" not in expl


def test_deep_cases_and_funnel():
    con = connect()
    refs = {r[0] for r in con.execute("SELECT tender_ref FROM chains").fetchall()}
    assert set(DEEP_REFS) <= refs
    fintims = json.loads(con.execute("SELECT links_json FROM chains WHERE tender_ref = 'ted:FI:790608-2024'").fetchone()[0])
    assert any(link["signal_id"] == "rfi:71205" and link["accepted"] for link in fintims)
    stages = json.loads(con.execute("SELECT stages_json FROM funnel_runs WHERE kind = 'detective'").fetchone()[0])
    counts = [s["count"] for s in stages]
    assert len(stages) == 9 and counts[1] >= counts[-1] and counts[5] >= counts[6] >= counts[7]
