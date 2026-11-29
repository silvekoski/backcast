"""ws7 part 2 checks over the built tables: the UI export, explain_signal and the read API."""
import asyncio
import json

from fastapi.testclient import TestClient
from pydantic import TypeAdapter

from backcast.db.store import connect
from backcast.export import export_ui
from backcast.models import EXPORT_MODELS


def test_export_is_valid_and_deterministic(tmp_path, monkeypatch):
    from backcast import export
    for name in export.HOOKS:  # the ws4 and ws6 exports write into ui/public/data, keep the test inside tmp_path
        monkeypatch.setitem(export.HOOKS, name, ("backcast.no_such_module:x",))
    a, b = tmp_path / "a", tmp_path / "b"
    status = export_ui(a)
    export_ui(b)
    written = [f for f, s in status.items() if s.startswith("written")]
    assert {"meta.json", "budget.json", "chains.json", "funnel.json", "cases.json", "suppliers.json"} <= set(written)
    for f in written:
        TypeAdapter(EXPORT_MODELS[f]).validate_json((a / f).read_text())
        if f not in ("budget.json", "funnel.json"):  # these read the live LLM ledger and fetch log, which other runs change
            assert (a / f).read_bytes() == (b / f).read_bytes(), f
    meta = json.loads((a / "meta.json").read_text())
    assert meta["links"]["repo"] == "https://github.com/silvekoski/backcast" and meta["dataset"]["notices"] > 0


def test_explain_signal_returns_the_full_path():
    from mcp import Client
    from backcast.mcp_server import mcp
    sid = connect().execute("SELECT signal_id FROM signals WHERE buyer_id IS NOT NULL ORDER BY signal_id LIMIT 1").fetchone()[0]

    async def go():
        async with Client(mcp) as c:
            return await c.call_tool("explain_signal", {"signal_id": sid})

    r = asyncio.run(go())
    assert not r.is_error
    out = json.loads(r.content[0].text)
    for key in ("source", "quote", "rule", "playbook", "score", "funnel_stage"):
        assert key in out
    assert out["source"]["url"].startswith("http") and out["quote"] and out["funnel_stage"]


def test_api_reads_tables_and_filters_by_column():
    from backcast.api import app
    c = TestClient(app)
    counts = c.get("/tables").json()
    assert counts["signals"] > 0
    row = c.get("/tables/signals", params={"limit": 1}).json()["rows"][0]
    same = c.get("/tables/signals", params={"signal_id": row["signal_id"]}).json()["rows"]
    assert [r["signal_id"] for r in same] == [row["signal_id"]]
    assert c.get("/tables/signals", params={"no_such_column": 1}).status_code == 400


def test_each_sent_card_traces_to_a_playbook_or_a_named_rule():
    from backcast.mcp_server import _cards, explain_signal
    one_per_rule = {c["playbook_id"]: c for c in _cards() if c["status"] == "sent"}
    assert one_per_rule
    for pid, c in one_per_rule.items():
        pb = explain_signal(c["signals"][0]["signal_id"])["playbook"]
        assert pb and pb["id"] == pid and pb["kind"] in ("playbook", "baseline", "roadmap"), pid
        assert pb.get("name") and (pb["kind"] == "playbook" or pb["rule_text"]), pid
