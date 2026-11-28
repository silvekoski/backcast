"""Checks on the built tables. Run `uv run python -m backcast.connectors.hf_dataset` first."""
import json

import pytest

from backcast.db.store import connect, table_path

pytestmark = [pytest.mark.needs_data,
              pytest.mark.skipif(not table_path("notices", "main").exists(), reason="notices/main not built")]


@pytest.fixture(scope="module")
def con():
    return connect()


def test_notice_count_and_unique_ref(con):
    n, refs = con.execute("SELECT count(*), count(DISTINCT notice_ref) FROM notices WHERE origin = 'dataset'").fetchone()
    assert n == 28524 and refs == n


def test_buyer_ids_resolve(con):
    missing = con.execute("SELECT count(*) FROM notices n LEFT JOIN buyers b USING (buyer_id) "
                          "WHERE n.buyer_id IS NOT NULL AND b.buyer_id IS NULL").fetchone()[0]
    assert missing == 0
    assert con.execute("SELECT count(*) - count(DISTINCT buyer_id) FROM buyers").fetchone()[0] == 0


def test_contract_clock_signals(con):
    rows = con.execute("SELECT signal_id, url, public_date, kind, quote, details_json FROM signals "
                       "WHERE family = 'contract_clock'").fetchall()
    assert rows
    assert all(r[1] and r[2] for r in rows)
    assert len({r[0] for r in rows}) == len(rows)
    for sid, _, _, kind, quote, details in rows:
        d = json.loads(details)
        assert sid == "cc:" + d["notice_ref"]
        if kind == "contract_end":
            assert d["contract_end"] and "single_bid" in d


def test_quote_is_exact_title(con):
    bad = con.execute("SELECT count(*) FROM signals s JOIN notices n ON s.signal_id = 'cc:' || n.notice_ref "
                      "WHERE NOT starts_with(s.quote, n.title) OR s.public_date <> n.published_at").fetchone()[0]
    assert bad == 0


def test_value_eur_tiers(con):
    eur = con.execute("SELECT value_eur, value_tier FROM notices WHERE notice_ref IN "
                      "(SELECT notice_ref FROM hf_notices WHERE currency = 'EUR' AND value = 50000) LIMIT 1").fetchone()
    if eur:
        assert eur == (50000.0, "<100k")
