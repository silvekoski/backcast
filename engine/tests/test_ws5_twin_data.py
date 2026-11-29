"""Twin item data: playbook, signals, supplier, state dates, room types and windows (reads the exported JSON only)."""
import json

import pytest

from backcast.config import path
from backcast.desk.profiles import load_profiles
from backcast.factory import runtime as PB

pytestmark = pytest.mark.pure

D = path("ui_data") / "buildings" / "tuni-sahkotalo-noodi"
TAXONOMY = {"bsl2_lab", "cell_culture_lab", "chemistry_lab", "cleanroom", "imaging_suite", "electron_microscopy_room",
            "rf_lab", "operating_room", "patient_room", "lecture_hall", "seminar_room", "office", "open_office",
            "silent_room", "workshop", "storage", "technical_room", "corridor"}


@pytest.fixture(scope="module")
def data():
    if not (D / "signals.json").exists():
        pytest.skip("run backcast.cascade.twin first")
    load = lambda f: json.loads((D / f).read_text())  # noqa: E731
    return load("building.json"), load("items.json"), {s["signal_id"]: s for s in load("signals.json")}


def test_every_item_has_a_playbook_that_fires_on_a_cited_signal(data):
    _, items, sigs = data
    pbs = {}
    for i in items:
        assert i["playbook_id"], i["item_id"]
        pb = pbs.setdefault(i["playbook_id"], PB.load(PB.find(i["playbook_id"])))
        assert any(PB.trigger_passes(pb, PB.context(sigs[s])) for s in i["signal_ids"]), i["item_id"]


def test_predicted_ghost_comes_before_the_item_signal(data):
    _, items, sigs = data
    assert all(i["timeline"]["predicted_at"] for i in items)
    specific = [i for i in items if i["timeline"]["signal_public"]]
    assert specific, "no item-specific signal"
    for i in specific:
        t = i["timeline"]
        assert t["predicted_at"] < t["signal_public"]
        assert any(sigs[s]["public_date"] == t["signal_public"] for s in i["signal_ids"])
    for i in items:  # the ghost shows for at least one day before the next state
        t = i["timeline"]
        nxt = min(d for d in (t["signal_public"], t["tender_published"], t["awarded_at"], "9999") if d)
        assert t["predicted_at"] < nxt


def test_suppliers_match_the_item_class(data):
    _, items, _ = data
    lines = {(p.supplier_id, ln.line_id): ln.product_class for p in load_profiles() for ln in p.product_lines}
    matched = [i for i in items if i["supplier_id"]]
    assert matched
    assert all(lines[(i["supplier_id"], i["product_line_id"])] == i["item_class"] for i in matched)


def test_room_types_and_windows(data):
    b, items, _ = data
    assert {r["room_type"] for r in b["rooms"]} <= TAXONOMY
    rf = next(r for r in b["rooms"] if r["room_type"] == "rf_lab")
    assert rf["height_m"] == 5.5
    windows = {(i["window_start"], i["window_end"]) for i in items}
    assert len(windows) > 3 and all(s < e for s, e in windows)
