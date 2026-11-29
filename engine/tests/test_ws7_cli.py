"""ws7 part 2 checks that need no dataset: banner, CLI wiring, workstream hooks, funnel costs, MCP tool list, API paths."""
import asyncio

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from rich.console import Console
from typer.testing import CliRunner

from mcp.server.mcpserver.exceptions import ToolError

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


def test_funnel_cost_per_signal_and_hit_come_from_the_backtest_report(monkeypatch):
    monkeypatch.setattr(funnel, "_report", lambda: {"cost_per_signal_usd": 0.0001, "cost_per_hit_usd": 0.2})
    stages = ('[{"stage": "items read by an LLM", "count": 10, "rule": "x", "llm_cost_usd": 2.0},'
              ' {"stage": "signals extracted", "count": 4, "rule": "y"}, {"stage": "hits", "count": 2, "rule": "z"}]')
    run = lambda kind: FunnelRun(run_id="r", created_at="2026-11-01T00:00:00", kind=kind, stages_json=stages)  # noqa: E731
    for kind in ("system", "desk"):
        e = funnel.to_export(run(kind))
        assert e.cost_per_signal_usd == 0.0001 and e.cost_per_hit_usd == 0.2
    e = funnel.to_export(run("backtest"))
    assert e.cost_per_signal_usd is None and e.cost_per_hit_usd is None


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
    monkeypatch.setattr(M, "supplier_ids", lambda: ["s"])
    monkeypatch.setitem(M.HOOKS, "get_signals", ("backcast.no_such_module:x",))
    r = M.get_signals("s")
    assert M.get_signals("s", week="2026-48")["week"] == "2026-W48"
    for bad in ({"supplier_id": "nope"}, {"supplier_id": "s", "week": "48"}):
        with pytest.raises(ToolError):
            M.get_signals(**bad)
    assert r["week"] == "2026-W48" and r["weeks"] == ["2026-W47", "2026-W48"] and r["n"] == 20
    ids = [c["card_id"] for c in r["cards"]]
    assert "c5" not in ids and ids[0] == "c3" and all("brief" not in c for c in r["cards"])


def test_iso_week_accepts_both_spec_forms_and_rejects_the_rest():
    assert export.iso_week("2026-48") == export.iso_week("2026-W48") == export.iso_week("2026-w48 ") == "2026-W48"
    assert export.iso_week("2026-1") == "2026-W01" and export.iso_week(None) is None
    for bad in ("2026", "48", "2026-W60", "2026-00", "W48-2026", "2026-W48x"):
        with pytest.raises(ValueError):
            export.iso_week(bad)


def test_bad_week_is_a_usage_error_not_a_traceback():
    r = CliRunner().invoke(cli.app, ["-q", "desk", "--week", "48", "--dry-run"])
    assert r.exit_code == 2 and "ISO week" in r.output and "Traceback" not in r.output


CARDS = [{"card_id": "w:a:1", "supplier_id": "a", "week": "2026-W48", "rank": 1, "status": "sent", "brief": {"for": "a"},
          "signals": [{"signal_id": "x"}]},
         {"card_id": "w:b:1", "supplier_id": "b", "week": "2026-W48", "rank": 3, "status": "sent", "brief": {"for": "b"},
          "signals": [{"signal_id": "x"}]},
         {"card_id": "w:b:2", "supplier_id": "b", "week": "2026-W48", "rank": 9, "status": "removed",
          "removed_reason": "tender already published", "brief": None, "signals": [{"signal_id": "y"}]}]


def test_brief_filters_by_supplier_and_says_why_there_is_none(monkeypatch):
    monkeypatch.setattr(export, "read_export", lambda name: CARDS)
    assert export.brief_for("x") == {"for": "a"} and export.brief_for("x", "b") == {"for": "b"}
    assert export.brief_for("w:b:1") == {"for": "b"}
    with pytest.raises(LookupError, match="removed at the review pass.*tender already published"):
        export.brief_for("y")
    with pytest.raises(LookupError, match="No signal card for a holds y"):
        export.brief_for("y", "a")


def test_mcp_get_brief_raises_a_tool_error_with_the_reason(monkeypatch):
    from backcast import mcp_server as M
    monkeypatch.setattr(export, "read_export", lambda name: CARDS)
    assert M.get_brief("x", "b") == {"for": "b"}
    with pytest.raises(ToolError, match="removed"):
        M.get_brief("y")


def test_banner_tops_the_root_help_and_quiet_works_after_the_subcommand():
    for args in ([], ["--help"]):
        r = CliRunner().invoke(cli.app, args)
        assert "B A C K C A S T" in r.output and "Usage" in r.output, args
        assert r.output.count("B A C K C A S T") == 1, args
    r = CliRunner().invoke(cli.app, ["--help", "-q"])
    assert "B A C K C A S T" not in r.output and "Usage" in r.output
    r = CliRunner().invoke(cli.app, ["budget", "--quiet"])
    assert r.exit_code == 0 and "B A C K C A S T" not in r.output and "budget slices" in r.output


def test_flags_have_help_and_no_bool_type_column():
    import re
    r = CliRunner().invoke(cli.app, ["-q", "backtest", "--help"], env={"COLUMNS": "160"})
    out = re.sub(r"\x1b\[[0-9;]*m", "", r.output)  # rich forces colour in GitHub Actions
    line = next(ln for ln in out.splitlines() if "--dry-run" in ln)
    assert "<bool>" not in line and "estimate the LLM" in line


def test_a_bad_id_gives_one_line_and_exit_1():
    def boom(**_):
        raise KeyError("no playbook 'nope'")
    with pytest.raises(cli.typer.Exit) as e:
        cli.run_hook("backtest", boom)
    assert e.value.exit_code == 1


def test_explain_rule_for_a_baseline_id():
    from backcast.mcp_server import _rule
    r = _rule("B2_contract_end", None)
    assert r["kind"] == "baseline" and r["name"].startswith("Baseline B2") and "contract end" in r["rule_text"]
    assert _rule("roadmap-firi-2025", None)["kind"] == "roadmap"
