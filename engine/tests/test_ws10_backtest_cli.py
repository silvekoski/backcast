"""ws10 checks of the two backtest views in the video: --report (the published run) and a --playbook run (its own slice)."""
import pytest
from typer.testing import CliRunner

from backcast import cli, export

pytestmark = pytest.mark.pure

REPORT = {"run_id": "bt-1", "test_period": ["2026-06-01", "2026-11-26"], "by_playbook": [{}] * 26, "n_live": 5,
          "n_candidate": 21, "overall": {"slice_kind": "overall", "slice_value": "live", "hits": 55, "false_alarms": 28,
                                         "pending": 156, "precision": 0.6627, "median_lead_days": 471.0}}


def test_report_shows_the_published_run_and_runs_nothing(monkeypatch):
    monkeypatch.setattr(export, "read_export", lambda name: REPORT if name == "backtest.json" else None)
    monkeypatch.setattr(cli, "run_hook", lambda *a, **k: pytest.fail("--report must not run a backtest"))
    r = CliRunner().invoke(cli.app, ["--quiet", "backtest", "--report"])
    assert r.exit_code == 0, r.output
    for text in ("bt-1", "2026-06-01 to 2026-11-26", "playbooks_tested", "26", "live", "55", "0.6627", "471"):
        assert text in r.output, text


def test_report_without_backtest_json_is_one_line_and_exit_1(monkeypatch):
    monkeypatch.setattr(export, "read_export", lambda name: None)
    r = CliRunner().invoke(cli.app, ["--quiet", "backtest", "--report"])
    assert r.exit_code == 1 and "No backtest.json" in r.output


def test_a_playbook_run_shows_its_own_slice_not_overall_live(monkeypatch):
    one = {"slice_kind": "playbook", "slice_value": "pb-x", "hits": 5, "precision": 0.8333}
    summary = {"slices": {"overall": {"slice_kind": "overall", "slice_value": "live", "hits": 5}},
               "playbooks": {"pb-x": {"results": {"test": one}}}}
    monkeypatch.setattr(cli, "run_hook", lambda *a, **k: summary)
    r = CliRunner().invoke(cli.app, ["--quiet", "backtest", "--playbook", "pb-x"])
    assert r.exit_code == 0, r.output
    assert "playbook" in r.output and "pb-x" in r.output and "0.8333" in r.output
    assert "overall" not in r.output
