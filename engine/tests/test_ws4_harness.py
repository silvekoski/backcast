"""ws4 harness and metrics on synthetic rows: leakage, train/test separation, pending, firing once. No dataset."""
from collections import defaultdict
from datetime import date

import pytest

from backcast.backtest import harness as H
from backcast.backtest import metrics as M
from backcast.factory import runtime as R
from backcast.linker.hit_matcher import Matcher
from backcast.models import Playbook

pytestmark = pytest.mark.pure

TEST = H.Period("test", 0, date(2026, 6, 1), date(2026, 11, 26))


def S(sid, day, buyer="FI-1", tender=None, conf="high", cls="confocal microscope"):
    return dict(signal_id=sid, family="papers_grants", source="research_fi", kind="infrastructure_grant",
                public_date=day, date_confidence=conf, title=f"Grant names a {cls}", quote=cls, quote_en=cls,
                buyer_id=buyer, buyer_name="Tampere University", country="FI", cpv_guess=["38515200"],
                value_tier="unknown", expected_purchase=cls, details={"funding_type": "equipment",
                                                                       "tender_id": tender})


def N(ref, tid, day, ntype="competition", buyer="FI-1", title="Confocal microscope", origin="dataset"):
    return dict(notice_ref=ref, tender_id=tid, notice_type=ntype, published_at=day, origin=origin, country="FI",
                title=title, description="", buyer_id=buyer, buyer_name="Tampere University", buyer_raw_id=None,
                cpv_codes=["38515200"], url=f"https://example.org/{ref}")


def fake_data(signals, notices, first=None):
    d = object.__new__(H.Data)
    d.signals = sorted(signals, key=lambda s: (s["public_date"], s["signal_id"]))
    d.by_id = {s["signal_id"]: s for s in d.signals}
    d.buyers = {"FI-1": {"buyer_id": "FI-1", "buyer_type": "university", "country": "FI"},
                "FI-2": {"buyer_id": "FI-2", "buyer_type": "university", "country": "FI"}}
    d.first_date = {}
    for n in notices:
        if n["notice_type"] in H.TENDER_TYPES:
            d.first_date[n["tender_id"]] = min(d.first_date.get(n["tender_id"], n["published_at"]), n["published_at"])
    d.first_date.update(first or {})
    d.tender_meta = {n["tender_id"]: dict(first=d.first_date[n["tender_id"]], origin=n["origin"],
                                          buyer_id=n["buyer_id"], country="FI", cpv=n["cpv_codes"], title=n["title"])
                     for n in notices if n["tender_id"] in d.first_date}
    d.history = defaultdict(list)
    d._matcher = Matcher([dict(n) for n in notices], [{"buyer_id": "FI-1", "name": "Tampere University",
                                                        "name_variants": [], "reg_ids": [], "country": "FI"}])
    return d


PB = dict(id="pb-test", version=1, status="candidate", origin="human", name="t", fields={},
          trigger={"family": "papers_grants", "kinds": [], "sources": [],
                   "rules": {"all": [{"field": "details.funding_type", "op": "eq", "value": "equipment"}]}},
          link={"buyer_from": "signal.buyer_id", "expected_purchase_from": "signal.expected_purchase"},
          window={"min_days": 0, "max_days": 120, "typical_days": 60}, score={"base": 0.5})


def run(signals, notices, period=TEST, first=None, **pbkw):
    d = fake_data(signals, notices, first)
    pb = Playbook.model_validate({**PB, **pbkw})
    return H.score(H.simulate(pb, None, period, d), period, d), d


def test_no_prediction_uses_a_signal_after_its_as_of():
    sigs = [S(f"s{i}", date(2026, 5, 1 + i * 7 % 28) if i < 4 else date(2026, 6 + i % 5, 3), buyer=f"FI-{i % 2 + 1}",
              cls=["confocal microscope", "centrifuge", "autoclave"][i % 3]) for i in range(12)]
    preds, d = run(sigs, [])
    assert preds
    for p in preds:
        for sid in p["signal_ids"]:
            assert d.by_id[sid]["public_date"] <= p["as_of"], (sid, p["as_of"])
        assert p["window_start"] >= p["as_of"]
        assert p["as_of"] in H.as_of_dates(TEST)


def test_fires_once_per_signal_set_and_joins_same_date_signals():
    sigs = [S("a", date(2026, 6, 2)), S("b", date(2026, 6, 4)), S("c", date(2026, 7, 1))]
    preds, _ = run(sigs, [])
    assert len(preds) == 1  # c has the same key while the window is open
    assert preds[0]["signal_ids"] == ["a", "b"] and preds[0]["as_of"] == date(2026, 6, 8)


def test_train_tender_never_counts_in_test():
    # The tender's first call is before the test period. A later change notice falls inside the window.
    notices = [N("call", "T1", date(2026, 5, 20)), N("change", "T1", date(2026, 6, 10))]
    preds, _ = run([S("a", date(2026, 5, 25))], notices)
    assert preds[0]["outcome"] != "hit"


def test_hit_inside_window_and_period_with_lead_from_signal_date():
    preds, _ = run([S("a", date(2026, 5, 25))], [N("call", "T2", date(2026, 7, 1))])
    p = preds[0]
    assert p["outcome"] == "hit" and p["matched_notice_ref"] == "call" and p["lead_days"] == 37


def test_own_tender_does_not_count_but_a_ted_api_tender_does():
    preds, _ = run([S("a", date(2026, 5, 25), tender="T3")], [N("call", "T3", date(2026, 7, 1))])
    assert preds[0]["outcome"] != "hit"
    preds, _ = run([S("a", date(2026, 5, 25))], [N("ted", "ted:1", date(2026, 7, 1), origin="ted_api")])
    assert preds[0]["outcome"] == "hit" and preds[0]["hit_origin"] == "ted_api"


def test_pending_is_never_a_false_alarm():
    preds, _ = run([S("a", date(2026, 11, 1))], [], window={"min_days": 0, "max_days": 300, "typical_days": 100})
    assert preds[0]["outcome"] == "pending"
    preds, _ = run([S("a", date(2026, 6, 2))], [], window={"min_days": 0, "max_days": 30, "typical_days": 10})
    assert preds[0]["outcome"] == "false_alarm"
    r = M.result([dict(outcome="pending", lead_days=None)] * 5 + [dict(outcome="false_alarm", lead_days=None)],
                 "r", 0, "test", "playbook", "x")
    assert r.false_alarms == 1 and r.pending == 5 and r.precision == 0.0


def test_low_date_confidence_stays_out_of_lead_metrics():
    preds, _ = run([S("a", date(2026, 5, 25), conf="low")], [N("call", "T2", date(2026, 7, 1))])
    assert preds[0]["outcome"] == "hit" and preds[0]["lead_ok"] is False
    r = M.result(preds, "r", 0, "test", "playbook", "x")
    assert r.hits == 1 and r.median_lead_days is None


def test_closed_window_at_first_visibility_gives_no_prediction():
    preds, _ = run([S("old", date(2025, 1, 1))], [])
    assert preds == []


def test_metrics_and_gate_use_config_numbers():
    hits = [dict(outcome="hit", lead_days=200 + i, lead_ok=True, hit_buyer=f"B{i % 3}", hit_country="FI",
                 matched_tender=f"T{i}") for i in range(5)]
    fas = [dict(outcome="false_alarm", lead_days=None)] * 20
    r = M.result(hits + fas, "r", 0, "test", "playbook", "x", covered={"T0"}, cost=0.5)
    assert r.precision == 0.2 and r.buyers == 3 and r.hits_missed_by_baselines == 4 and r.cost_per_hit_usd == 0.1
    f = M.result(hits[:2] + fas[:5], "r", 1, "test", "playbook", "x")
    checks, ok = M.gate(r, hits + fas, f, f, baseline_median=205, lift_value=2.0)
    assert ok, [c for c in checks if not c.passed]
    checks, ok = M.gate(r, hits + fas, f, f, baseline_median=205, lift_value=0.97)  # no better than chance
    assert not ok and not next(c for c in checks if c.name == "min_lift_over_base_rate").passed
    dup = [dict(h, matched_tender="T0") for h in hits]  # five predictions, one tender
    checks, ok = M.gate(r, dup + fas, f, f, baseline_median=205, lift_value=2.0)
    assert not ok and not next(c for c in checks if c.name == "min_hits").passed


def test_base_rate_counts_buyers_of_same_type_with_same_cpv_in_window():
    notices = [N("a", "T1", date(2026, 7, 1)), N("b", "T2", date(2026, 7, 5), buyer="FI-2"),
               N("c", "T3", date(2026, 12, 1), buyer="FI-2")]
    d = fake_data([], notices)
    br = M.BaseRate(d)
    p = dict(buyer_id="FI-1", country="FI", cpv_prefixes=["385"], outcome="hit",
             window_start=date(2026, 6, 1), window_end=date(2026, 7, 2))
    assert br.one(p, p["window_start"], p["window_end"]) == 0.5  # FI-1 yes, FI-2 only later
    assert br.rate([p], TEST.end) == 0.5 and M.lift(0.4, 0.5) == 0.8
