"""ws1 part 2 checks on the built tables. Build them first:
uv run python -m backcast.connectors.ted_history && uv run python -m backcast.linker.procedures"""
from datetime import date

import pytest

from backcast.backtest import baselines as B
from backcast.db.store import connect, table_path
from backcast.linker import hit_matcher as H

pytestmark = pytest.mark.skipif(not table_path("procedures", "main").exists(), reason="procedures/main not built")


@pytest.fixture(scope="module")
def con():
    con = connect()
    # ws1 owns notices/main and notices/ted_api. notices/ted_api_test is the ws4 universe and stays out of procedures.
    parts = [table_path("notices", p).as_posix() for p in ("main", "ted_api") if table_path("notices", p).exists()]
    con.execute(f"CREATE TEMP VIEW ws1_notices AS SELECT * FROM read_parquet({parts!r}, union_by_name=true)")
    return con


def test_procedures_link_backward_in_time(con):
    bad = con.execute("SELECT count(*) FROM procedures WHERE link_method = 'pin_match' AND NOT "
                      "(date_diff('day', prior_info_date, call_date) BETWEEN 0 AND 548)").fetchone()[0]
    assert bad == 0
    n, ids = con.execute("SELECT count(*), count(DISTINCT procedure_id) FROM procedures").fetchone()
    assert n == ids and n > 10000
    assert con.execute("SELECT count(*) FROM procedures WHERE link_method = 'pin_match'").fetchone()[0] > 100
    assert con.execute("SELECT count(*) FROM procedures WHERE len(notice_refs) = 0").fetchone()[0] == 0


def test_every_dataset_notice_sits_in_a_procedure(con):
    missing = con.execute("SELECT count(*) FROM ws1_notices WHERE notice_ref NOT IN "
                          "(SELECT unnest(notice_refs) FROM procedures)").fetchone()[0]
    assert missing == 0


def test_matcher_finds_tampere_biosafety_cabinets():
    res = H.match("FI-28445618", None, "FI", ["385", "425"], "Class II biosafety cabinets and glove boxes",
                  date(2026, 5, 1), date(2026, 6, 30))
    assert res[0]["verdict"] == "hit"
    assert res[0]["tender_id"] == "01a18e30-b52b-77a0-a0e8-64e8bc336803"


def test_ted_api_notices(con):
    if not table_path("notices", "ted_api").exists():
        pytest.skip("notices/ted_api not built")
    rows = con.execute("SELECT count(*), count(url), min(published_at), max(published_at), "
                       "count(*) FILTER (WHERE tender_id NOT LIKE 'ted:%') FROM ws1_notices WHERE origin = 'ted_api'"
                       ).fetchone()
    assert rows[0] > 1000 and rows[1] == rows[0] and rows[4] == 0
    assert rows[2] >= date(2016, 1, 1) and rows[3] <= date(2025, 11, 30)
    dup = con.execute("SELECT count(*) FROM (SELECT notice_ref FROM notices GROUP BY 1 HAVING count(*) > 1)"
                      ).fetchone()[0]
    assert dup == 0
    assert con.execute("SELECT count(*) FROM notices WHERE notice_ref = 'ted:FI:212960-2016'").fetchone()[0] == 1


def test_baseline_predictions_use_only_public_signals():
    as_of = date(2026, 6, 1)
    signals = B.load_signals()
    public = {s["signal_id"]: s["public_date"] for s in signals}
    preds = B.baseline_predictions(as_of, signals)
    assert preds
    assert all(public[p["signal_ids"][0]] <= as_of and p["window_end"] >= as_of for p in preds)
