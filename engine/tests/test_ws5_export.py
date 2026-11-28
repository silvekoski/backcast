"""The exported twin, tables and room-to-purchase map (needs the built outputs)."""
import json

import pytest

from backcast.cascade import plan as P
from backcast.cascade import sources as S
from backcast.cascade.room_map import MAP_PATH
from backcast.config import path
from backcast.db.store import connect
from backcast.models import TwinBuilding, TwinEvent, TwinItem

D = path("ui_data") / "buildings" / S.BUILDING_ID
pytestmark = pytest.mark.skipif(not (D / "building.json").exists(), reason="run backcast.cascade.twin first")


def _load():
    b = TwinBuilding.model_validate_json((D / "building.json").read_text())
    items = [TwinItem.model_validate(x) for x in json.loads((D / "items.json").read_text())]
    events = [TwinEvent.model_validate(x) for x in json.loads((D / "events.json").read_text())]
    return b, items, events


def test_json_validates_and_images_exist():
    b, items, events = _load()
    assert b.plan_source_url.startswith("https://") and b.plan_license
    for f in b.floors:
        for img in (f.plan_image, f.ink_image, f.walls_image):
            assert (D / img).exists()
        assert max(f.width_px, f.height_px) <= 2048
    room_ids = {r.room_id for r in b.rooms}
    assert all(i.room_id in room_ids for i in items)
    assert all(rid in room_ids for e in events for rid in e.room_ids)


def test_polygons_close_and_overlap_little():
    b, _, _ = _load()
    for f in b.floors:
        polys = [r.polygon for r in b.rooms if r.floor == f.floor]
        assert all(P.closed_ok(p) for p in polys)
        for i in range(len(polys)):
            for j in range(i + 1, len(polys)):
                assert P.overlap_share(polys[i], polys[j]) < 0.2


def test_known_noodi_tenders_are_room_events():
    _, items, events = _load()
    refs = {i.timeline.tender_ref for i in items if i.timeline.tender_ref}
    for ref in ("ted:FI:340043-2026", "ted:FI:448371-2026", "ted:FI:420958-2026"):
        assert ref in refs
    rf = next(i for i in items if i.timeline.tender_ref == "ted:FI:420958-2026")
    assert rf.item_class == "rf_chamber" and "sf212a" in rf.room_id
    assert any(e.kind == "tender" and e.room_ids for e in events)
    predicted = [i for i in items if i.timeline.predicted_at and i.timeline.tender_published]
    assert predicted and all(i.timeline.predicted_at < i.timeline.tender_published for i in predicted)


def test_map_counts_come_with_evidence():
    m = json.loads(MAP_PATH.read_text())
    assert m["awards"] > 50 and m["rows"]
    for r in m["rows"]:
        assert r["evidence_count"] >= 2 and r["examples"] and r["evidence_count"] <= r["projects_total"]


def test_construction_signals_have_url_date_quote():
    con = connect()
    rows = con.execute("SELECT kind, url, public_date, quote FROM signals WHERE family='permits_construction'").fetchall()
    kinds = {r[0] for r in rows}
    assert {"construction_project", "fitout_left_to_user"} <= kinds
    assert all(r[1] and r[2] and r[3] for r in rows)
