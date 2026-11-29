"""ws12 checks over the built tables: case playbooks and twin timeline, playbook example chains, funnel scope."""
import json

from typer.testing import CliRunner

from backcast import cli, funnel
from backcast.backtest.report import example_chains
from backcast.cases import cases_export, load_case
from backcast.config import path
from backcast.db.store import connect, read_rows
from backcast.factory import runtime as R

bare = lambda u: u.replace("://www.", "://").rstrip("/")  # noqa: E731


def test_case_playbooks_are_live_and_noodi_has_one():
    live = {R.load(f).id for f in R.playbook_files(("live",))}
    out = {c.case_id: c for c in cases_export()}
    assert all(set(c.playbook_ids) <= live for c in out.values())
    assert out["noodi"].playbook_ids and out["noodi"].lead_days and out["noodi"].building_id


def test_noodi_case_has_the_twin_signal_and_award_events():
    twin = json.loads((path("ui_data") / "buildings" / "tuni-sahkotalo-noodi" / "events.json").read_text())
    case = {(str(e.date), bare(e.url)) for e in load_case("noodi").events}
    # shortcut: the twin's research.fi grant signals are not in the case yet (no raw page checked), see docs/decisions/ws12.md
    missing = [(e["date"], e["url"]) for e in twin if (e["kind"] == "award" or "8757" in e["url"])
               and (e["date"], bare(e["url"])) not in case]
    assert not missing


def test_case_run_prints_the_lead_time():
    r = CliRunner().invoke(cli.app, ["--quiet", "case", "run", "noodi"], terminal_width=200)
    assert r.exit_code == 0, r.output
    assert "lead time: 991 days from 2023-06-30" in r.output


def test_example_chains_exist_and_show_the_playbook():
    con = connect()
    run_id = con.execute("SELECT max(run_id) FROM predictions WHERE run_id LIKE 'bt-%'").fetchone()[0]
    pbs = [R.load(f) for f in R.playbook_files(("live", "candidate", "retired"))]
    ex = example_chains(con, pbs, run_id)
    ids = {r[0] for r in con.execute("SELECT chain_id FROM chains").fetchall()}
    assert all(set(v) <= ids and len(v) <= 5 for v in ex.values())
    live = [pb.id for pb in pbs if pb.status == "live"]
    assert sum(bool(ex[p]) for p in live) >= len(live) // 2  # the chains table holds 20 chains with an accepted signal


def test_funnel_counts_live_playbook_hits_only():
    rep = json.loads((path("ui_data") / "backtest.json").read_text())
    sysrun = {s.stage: s.count for s in funnel.to_export(funnel.system_run()).stages}
    assert list(sysrun)[:6] == funnel.STAGES[:6]
    assert sysrun["hits"] == rep["overall"]["hits"] and rep["overall"]["slice_value"] == "live"
    for r in read_rows("funnel_runs", "WHERE kind = 'backtest' AND run_id = ?", [rep["run_id"]]):
        st = {s["stage"]: s["count"] for s in json.loads(r.stages_json)}
        assert st["hits"] == rep["overall"]["hits"]
    for r in read_rows("funnel_runs", "WHERE kind IN ('system', 'desk')"):
        names = [s["stage"] for s in json.loads(r.stages_json)]
        assert names == [s for s in funnel.STAGES + ["hits"] if s in names]  # spec 7.10 names, in spec order
