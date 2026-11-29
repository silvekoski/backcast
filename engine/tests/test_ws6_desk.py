"""ws6 desk on the real tables: invariants of the stored run and a dry run (no LLM call, nothing written)."""
import json

import pytest

from backcast.config import path
from backcast.desk import run

STAGES = ["sources scanned", "items fetched", "items after the prefilter", "items read by an LLM", "signals extracted",
          "signals linked to a buyer", "predictions", "predictions matched to a supplier", "ranked",
          "after the review pass", "after the cap"]


@pytest.fixture(scope="module")
def cards():
    if not run.store_file().exists():
        pytest.skip("no desk run yet: uv run python -m backcast.desk.run")
    return run.get_signals()


def test_dry_run_is_complete_and_writes_nothing():
    before = run.store_file().stat().st_mtime if run.store_file().exists() else None
    res = run.desk_run(supplier_id="sup-medtech", dry_run=True)
    assert [s for s, _ in res["stages"]] == STAGES
    assert res["sent"] <= 20 and res["llm_cost_usd"] == 0 and res["estimate_usd"] >= 0
    assert (run.store_file().stat().st_mtime if run.store_file().exists() else None) == before


def test_cap_and_statuses(cards):
    by = {}
    for c in cards:
        by.setdefault((c.supplier_id, c.week), []).append(c)
    for group in by.values():
        assert sum(c.status == "sent" for c in group) <= 20
        assert all(c.removed_reason for c in group if c.status == "removed")
        sent = [c.rank for c in group if c.status == "sent"]
        queued = [c.rank for c in group if c.status == "queued"]
        assert not queued or not sent or max(sent) < min(queued)


def test_every_signal_is_sourced_and_not_from_the_future(cards):
    for c in cards:
        assert c.signals, c.card_id
        for s in c.signals:
            assert s.url.startswith("http") and s.quote and s.public_date <= run.week_end(c.week)


def test_briefs_contacts_are_roles_first_and_never_from_notices(cards):
    sent = [c for c in cards if c.status == "sent"]
    assert sent and all(c.brief for c in sent)
    for c in sent:
        assert c.brief.contacts[0].name is None  # a role comes first
        assert all(x.source_kind in (None, "paper", "grant", "minutes") for x in c.brief.contacts)
        assert all(x.source_url for x in c.brief.contacts if x.name)
        assert c.brief.bid_notes and c.brief.bid_notes.portal
    assert run.get_brief(sent[0].card_id) == sent[0].brief


def test_candidate_cards_say_so_and_roadmap_is_forward(cards):
    from backcast.desk.engine import load_playbooks
    pbs, source = load_playbooks()
    if source == "candidate":
        assert all("Candidate playbook" in c.rule_text for c in cards if c.playbook_id.startswith("pb-"))
    road = [c for c in cards if any(s.kind == "infrastructure_roadmap" for s in c.signals)]
    assert road, "the FIRI roadmap gives forward cards"
    assert all(c.window_end.year <= 2029 for c in road)


def test_ui_export_matches_models():
    from backcast.models import SignalCard, SupplierProfile
    ui = path("ui_data")
    if not (ui / "cards.json").exists():
        pytest.skip("no export yet")
    for c in json.loads((ui / "cards.json").read_text()):
        SignalCard.model_validate(c)
    assert len([SupplierProfile.model_validate(s) for s in json.loads((ui / "suppliers.json").read_text())]) == 3
