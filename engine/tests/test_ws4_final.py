"""ws4 part 2b: live playbooks get a new version, hits by origin, chance p-value, proposed angle check."""
from __future__ import annotations

import pytest
import yaml

from backcast.backtest import metrics as M
from backcast.backtest import report as rep
from backcast.factory import loop as L
from backcast.factory import runtime as R
from backcast.models import Playbook

pytestmark = pytest.mark.pure

PB = dict(id="pb-x", version=1, status="live", origin="mined", name="x", fields={},
          trigger={"family": "contract_clock", "kinds": ["pin"], "sources": ["dataset"],
                   "rules": {"all": [{"field": "signal.kind", "op": "eq", "value": "pin"}]}},
          link={"buyer_from": "signal.buyer_id", "expected_purchase_from": "signal.expected_purchase"},
          window={"min_days": 0, "max_days": 120, "typical_days": 60}, score={"base": 0.5})


def test_live_playbook_is_never_rewritten_in_place(tmp_path, monkeypatch):
    monkeypatch.setattr(rep, "path", lambda key: tmp_path / key)
    f = tmp_path / "playbooks" / "live" / "pb-x.yaml"
    pb = Playbook.model_validate(PB)
    rep.dump_playbook(pb, None, f)                       # new file: no history, version stays
    assert pb.version == 1 and not (tmp_path / "playbooks" / "history").exists()
    rep.dump_playbook(pb, None, f)                       # same content: no new version
    assert pb.version == 1
    pb.backtest.run_id = "bt-2"
    rep.dump_playbook(pb, None, f)                       # new numbers: old file kept, version 2
    old = yaml.safe_load((tmp_path / "playbooks" / "history" / "pb-x.v1.yaml").read_text())
    new = yaml.safe_load(f.read_text())
    assert old["version"] == 1 and old["backtest"]["run_id"] is None
    assert new["version"] == 2 == pb.version and new["backtest"]["run_id"] == "bt-2"


def test_candidate_playbook_is_updated_in_place(tmp_path, monkeypatch):
    monkeypatch.setattr(rep, "path", lambda key: tmp_path / key)
    f = tmp_path / "playbooks" / "candidate" / "pb-x.yaml"
    pb = Playbook.model_validate({**PB, "status": "candidate"})
    rep.dump_playbook(pb, None, f)
    pb.backtest.run_id = "bt-2"
    rep.dump_playbook(pb, None, f)
    assert pb.version == 1 and yaml.safe_load(f.read_text())["backtest"]["run_id"] == "bt-2"


def test_hits_by_origin_and_chance_p():
    preds = [dict(outcome="hit", hit_origin="dataset", matched_tender="T1"),
             dict(outcome="hit", hit_origin="dataset", matched_tender="T1"),
             dict(outcome="hit", hit_origin="ted_api", matched_tender="T2"),
             dict(outcome="false_alarm", hit_origin=None, matched_tender=None)]
    assert rep.by_origin(preds) == {"dataset": {"hits": 2, "distinct_tenders": 1},
                                    "ted_api": {"hits": 1, "distinct_tenders": 1}}
    assert M.chance_p(0, 5, 0.2) is None and M.chance_p(1, 0, 0.5) == pytest.approx(0.5)
    assert M.chance_p(3, 0, 0.5) == pytest.approx(0.125)   # three hits in three tries at 0.5


def test_proposed_angle_must_name_existing_source_and_kind():
    cat = R.Catalog(triples={("contract_clock", "dataset", "pin"), ("papers_grants", "cordis", "grant")})
    assert L.angle_errors(PB, cat) == []
    assert L.angle_errors({**PB, "trigger": {**PB["trigger"], "sources": []}}, cat)
    assert L.angle_errors({**PB, "trigger": {**PB["trigger"], "kinds": ["grant"]}}, cat)  # kind of another family
    assert L.angle_errors({**PB, "trigger": {**PB["trigger"], "sources": ["cordis"]}}, cat)
