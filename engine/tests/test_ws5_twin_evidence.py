"""Per-building evidence export: every signal id that a twin item cites resolves to a quote and a URL."""
import json

import pytest
from pydantic import ValidationError

from backcast.config import path
from backcast.export import validate_file, write_json

pytestmark = pytest.mark.pure

BUILDINGS = path("ui_data") / "buildings"
IDS = json.loads((BUILDINGS / "index.json").read_text()) if (BUILDINGS / "index.json").exists() else []


@pytest.mark.parametrize("bid", IDS)
def test_item_signals_and_chains_resolve(bid):
    d = BUILDINGS / bid
    if not (d / "signals.json").exists():
        pytest.skip("run backcast export ui first")
    items = json.loads((d / "items.json").read_text())
    validate_file(d / "signals.json", f"buildings/{bid}/signals.json")
    validate_file(d / "chains.json", f"buildings/{bid}/chains.json")
    sigs = {s["signal_id"]: s for s in json.loads((d / "signals.json").read_text())}
    cited = {s for i in items for s in i.get("signal_ids") or []}
    assert cited <= set(sigs), f"unresolved: {sorted(cited - set(sigs))}"
    assert all(sigs[s]["quote"] and sigs[s]["url"].startswith("http") for s in cited)
    refs = {i["timeline"]["tender_ref"] for i in items if i["timeline"].get("tender_ref")}
    assert {c["chain"]["tender_ref"] for c in json.loads((d / "chains.json").read_text())} <= refs


def test_write_json_validates_building_evidence(tmp_path):
    assert write_json(tmp_path / "s.json", "buildings/x/signals.json", []) == 0
    with pytest.raises(ValidationError):
        write_json(tmp_path / "c.json", "buildings/x/chains.json", [{"chain": {}}])
