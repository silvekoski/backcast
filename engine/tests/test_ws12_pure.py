"""ws12 checks that need no dataset: case lead time, the cost of one detective chain, the factory funnel stages."""
import json
from datetime import date

import pytest

from backcast.cases import lead_span, load_case
from backcast.detective.engine import chain_costs
from backcast.factory import loop
from backcast.models import Case, CaseEvent

pytestmark = pytest.mark.pure


def _ev(d: str, kind: str, verified: bool = True) -> CaseEvent:
    return CaseEvent(date=date.fromisoformat(d), kind=kind, title=kind, url="https://x.test/", source="x", quote="q",
                     verified=verified)


def test_lead_span_earliest_verified_signal_to_first_tender_after_it():
    c = Case(case_id="t", title="t", summary="s", buyer_name="b", country="FI", events=[
        _ev("2020-01-01", "tender"), _ev("2020-06-01", "press", verified=False), _ev("2021-01-01", "grant"),
        _ev("2021-03-01", "award"), _ev("2021-04-01", "tender"), _ev("2022-01-01", "tender")])
    first, tender = lead_span(c)
    assert (first.date, tender.date) == (date(2021, 1, 1), date(2021, 4, 1))
    no_signal = c.model_copy(update={"events": [_ev("2020-01-01", "tender"), _ev("2021-01-01", "award")]})
    assert lead_span(no_signal) is None


def test_case_files_carry_lead_days_and_the_noodi_twin():
    noodi, fintims = load_case("noodi"), load_case("fintims")
    assert noodi.building_id == "tuni-sahkotalo-noodi"
    assert noodi.lead_days == (date(2026, 3, 17) - date(2023, 6, 30)).days  # zoning plan 8757 to the first tender
    assert fintims.lead_days == 741  # grant decision 2022-12-13 to the TED contract notice 2024-12-23
    assert load_case("turku-microscope").lead_days is None  # a 2016 tender and a 2026 direct award, no signal event
    assert [e.date for e in noodi.events] == sorted(e.date for e in noodi.events)


def test_one_tender_gets_its_own_cost_not_the_detective_total():
    w = {"chain:ted:FI:340043-2026": 0.02}
    assert chain_costs(w, run_usd=0.0336, all_usd=1.29, old={}) == {"chain:ted:FI:340043-2026": 0.0336}
    # fully cached rerun: nothing spent now, the chain keeps its stored cost
    assert chain_costs(w, 0.0, 1.29, old={"chain:ted:FI:340043-2026": 0.033647}) == {"chain:ted:FI:340043-2026": 0.033647}
    full = chain_costs({"a": 1.0, "b": 3.0}, 0.0, 2.0)  # full run: total split by prompt size
    assert full == {"a": 0.5, "b": 1.5}


def test_factory_funnel_never_grows_after_compiled(monkeypatch):
    written = []
    monkeypatch.setattr(loop, "write_table", lambda name, rows, part: written.extend(rows))
    monkeypatch.setattr(loop.M, "ledger", lambda: {"factory_usd": 0.5})
    gate = {f"old-{i}": {"status": "candidate"} for i in range(21)}
    gate |= {"new-1": {"status": "live"}, "new-2": {"status": "candidate"}, "old-live": {"status": "retired"}}
    loop._funnel("fac-test", {"chains": 120, "chains_used": 51, "patterns": 4, "proposals": 6, "compiled": 2,
                              "new": ["new-1", "new-2"], "gate": gate})
    st = {s["stage"]: s for s in json.loads(written[0].stages_json)}
    assert list(st) == ["chains read", "chains of train tenders", "candidate patterns", "proposals", "compiled",
                        "gated", "live"]
    assert (st["compiled"]["count"], st["gated"]["count"], st["live"]["count"]) == (2, 2, 1)
    assert "gated again: 22" in st["live"]["rule"] and "retired: 1" in st["live"]["rule"]
