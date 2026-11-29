"""ws6 desk: ranking, dedupe, cap, weeks, roadmap parsing and contact rules. No dataset needed."""
from datetime import date

import pytest

from backcast.adapters import org_mapper
from backcast.desk import run
from backcast.desk.roadmap import _name
from backcast.models import SignalCard

pytestmark = pytest.mark.pure


def _card(cid: str, score: float, status: str = "queued") -> SignalCard:
    return SignalCard(card_id=cid, supplier_id="s", week="2026-W48", title=cid, buyer_id=None, buyer_name=None,
                      country="FI", expected_purchase="x", product_line_id="l", product_match_score=0.5,
                      window_start=date(2027, 1, 1), window_end=date(2027, 6, 1), value_tier="unknown",
                      playbook_id="p", rule_text="r", score=score, rank=0, status=status)


def test_weeks():
    assert run.week_of(date(2026, 11, 26)) == "2026-W48"
    assert run.week_end("2026-W48") == date(2026, 11, 29)


def test_lead_fit_prefers_a_year_ahead_and_never_drops():
    assert run.lead_fit(400) == 1.0 > run.lead_fit(200) > run.lead_fit(100) > run.lead_fit(10) > 0
    assert 0 < run.lead_fit(2000) < run.lead_fit(400)


def test_rank_score_factors():
    base = run.rank_score(0.1, 0.5, 400, "1M-10M", True, "electron_microscope")
    assert base == pytest.approx(0.1 * 0.5 * 1.0 * 1.0 * 1.3)
    assert run.rank_score(0.1, 0.5, 400, "1M-10M", True, "consumables") < base        # K18 light class
    assert run.rank_score(0.1, 0.5, 400, "1M-10M", False, "electron_microscope") < base
    assert run.rank_score(0.1, 0.5, 400, "unknown", True, "electron_microscope") < base
    assert run.rank_score(0.1, 0.01, 10, "<100k", False, "consumables") > 0            # low, never dropped


def test_dedupe_one_card_per_buyer_unit_line_and_merges_chain():
    k = run.dedupe_key("s", None, "Tampereen yliopisto", "Lab A", "l1", "p1")
    assert k == run.dedupe_key("s", None, "TAMPEREEN YLIOPISTO", "lab a", "l1", "p2")
    cands = [dict(key=k, score=0.2, signal_ids=["a"], playbook_id="p1", also=[]),
             dict(key=k, score=0.5, signal_ids=["b"], playbook_id="p2", also=[]),
             dict(key="other", score=0.1, signal_ids=["c"], playbook_id="p1", also=[])]
    out = run.dedupe(cands)
    assert len(out) == 2
    best = next(c for c in out if c["key"] == k)
    assert best["score"] == 0.5 and best["signal_ids"] == ["b", "a"] and best["also"] == ["p1"]


def test_cap_skips_removed_and_queues_the_rest():
    cards = [_card(f"c{i}", 1 - i / 100) for i in range(30)]
    cards[0].status, cards[0].removed_reason = "removed", "noise"
    out = run.apply_cap(cards, 20)
    assert [c.rank for c in out] == list(range(1, 31))
    assert out[0].status == "removed"
    assert sum(c.status == "sent" for c in out) == 20
    assert all(c.status == "queued" for c in out[21:])


def test_roadmap_title_parsing_keeps_commas_inside_brackets():
    name, hosts = _name("Roadmap 2025-2028: Open Geospatial (Geoportti). Hosts: Finnish Geospatial Research "
                        "Institute (FGI) in the National Land Survey, University of Turku")
    assert name == "Open Geospatial (Geoportti)"
    assert hosts == ["Finnish Geospatial Research Institute (FGI) in the National Land Survey", "University of Turku"]


def test_contacts_never_come_from_notices(monkeypatch):
    buyer = org_mapper._keys(regs=["0245896-3"])
    monkeypatch.setattr(org_mapper, "_research_fi_people",
                        lambda: {"7": [("Ada Lovelace", "leader", buyer, "University of Turku")]})
    monkeypatch.setattr(org_mapper, "_paper_authors", lambda: {"W1": [("B", buyer, "University of Turku")]})
    notice = dict(source="ted", url="https://ted.europa.eu/x", details_json='{"contact": "Jane Buyer"}')
    assert org_mapper._names(notice, buyer) == []
    grant = dict(source="research_fi", url="https://research.fi/en/results/funding/7", details_json='{"project_id": 7}')
    (c,) = org_mapper._names(grant, buyer)
    assert c.name == "Ada Lovelace" and c.source_kind == "grant" and c.source_url.startswith("https://research.fi")
    paper = dict(source="openalex", url="https://doi.org/1",
                 details_json='{"openalex_id": "W1", "lab_head": "None", "last_author": "B"}')
    assert [x.name for x in org_mapper._names(paper, buyer)] == ["B"]
