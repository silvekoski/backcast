"""ws7 part 2 checks that need no dataset: banner, CLI wiring, workstream hooks, funnel costs, MCP tool list, API paths."""
import asyncio

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from rich.console import Console
from typer.testing import CliRunner

from backcast import cli, export, funnel
from backcast.banner import LOGO, print_banner
from backcast.models import FunnelRun

pytestmark = pytest.mark.pure


def test_banner_is_the_logo_file_unchanged():
    con = Console(record=True, color_system=None, width=120)
    print_banner(con)
    assert con.export_text() == LOGO.rstrip("\n") + "\n"
    assert "B A C K C A S T" in LOGO


def test_version_prints_banner_and_quiet_hides_it():
    r = CliRunner().invoke(cli.app, ["--version"])
    assert r.exit_code == 0 and "B A C K C A S T" in r.output and "backcast 1.0.0" in r.output
    r = CliRunner().invoke(cli.app, ["--quiet", "--version"])
    assert r.exit_code == 0 and "B A C K C A S T" not in r.output


def test_every_spec_command_exists():
    import typer.main
    group = typer.main.get_command(cli.app)
    for name in ("ingest", "link", "fetch", "detect", "papers", "backtest", "cascade", "desk", "brief", "budget", "funnel"):
        assert name in group.commands, name
    assert "run" in group.commands["factory"].commands and "run" in group.commands["case"].commands
    assert "ui" in group.commands["export"].commands


def test_missing_workstream_function_gives_a_clear_message(monkeypatch):
    monkeypatch.setitem(cli.HOOKS, "factory", ("backcast.no_such_module:run",))
    r = CliRunner().invoke(cli.app, ["-q", "factory", "run", "--dry-run"])
    assert r.exit_code == 2 and "not available yet" in r.output and "Traceback" not in r.output


def test_call_passes_known_kwargs_and_refuses_an_impossible_dry_run():
    def f(a, b=1):
        return a + b
    assert export.call(f, a=1, b=2, extra=9) == 3
    with pytest.raises(export.NotReady):
        export.call(f, a=1, dry_run=True)
    with pytest.raises(export.NotReady):
        export.hook("backcast.no_such_module:x", "backcast.funnel:no_such_function")
    assert export.hook("backcast.no_such_module:x", "backcast.funnel:record") is funnel.record


def test_funnel_cost_per_signal_and_hit():
    run = FunnelRun(run_id="r", created_at="2026-11-01T00:00:00", kind="test", stages_json=(
        '[{"stage": "items read by an LLM", "count": 10, "rule": "x", "llm_cost_usd": 2.0},'
        ' {"stage": "signals extracted", "count": 4, "rule": "y"}, {"stage": "hits", "count": 2, "rule": "z"}]'))
    e = funnel.to_export(run)
    assert e.cost_per_signal_usd == 0.5 and e.cost_per_hit_usd == 1.0


def test_export_validates_against_the_contract(tmp_path):
    with pytest.raises(ValidationError):
        export.write_json(tmp_path / "budget.json", "budget.json", {"total_usd": "lots"})
    assert not (tmp_path / "budget.json").exists()


def test_mcp_server_has_the_12_spec_tools():
    from mcp import Client
    from backcast.mcp_server import mcp

    async def names():
        async with Client(mcp) as c:
            return {t.name for t in (await c.list_tools()).tools}, (await c.list_resource_templates()).resource_templates

    tools, templates = asyncio.run(names())
    assert tools == {"list_playbooks", "get_playbook", "run_playbook", "backtest_playbook", "propose_playbooks",
                     "get_signals", "get_chain", "explain_signal", "get_brief", "get_funnel", "get_building", "budget_status"}
    assert [t.uri_template for t in templates] == ["playbook://{playbook_id}"]


def test_api_serves_only_json_inside_the_export_folder():
    from backcast.api import app
    c = TestClient(app)
    for bad in ("/data/../../.env", "/data/%2e%2e/%2e%2e/config.yaml", "/data/buildings/x/plan_f1.png"):
        assert c.get(bad).status_code == 404, bad
    assert c.get("/tables/not_a_table").status_code == 404


def test_get_signals_caps_at_20_and_skips_removed_cards(monkeypatch):
    from backcast import mcp_server as M
    cards = [{"card_id": f"c{i}", "supplier_id": "s", "week": "2026-W47" if i < 3 else "2026-W48", "rank": i,
              "status": "removed" if i == 5 else "queued", "brief": {"x": 1}} for i in range(30)]
    monkeypatch.setattr(M, "_cards", lambda: cards)
    monkeypatch.setitem(M.HOOKS, "get_signals", ("backcast.no_such_module:x",))
    r = M.get_signals("s")
    assert r["week"] == "2026-W48" and r["weeks"] == ["2026-W47", "2026-W48"] and r["n"] == 20
    ids = [c["card_id"] for c in r["cards"]]
    assert "c5" not in ids and ids[0] == "c3" and all("brief" not in c for c in r["cards"])
