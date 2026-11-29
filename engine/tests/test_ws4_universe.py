"""ws4 TED API hit universe: merge of TED items into notices, the matcher index rule and the hit origin flag."""
from collections import Counter
from datetime import date

import duckdb
import pytest

from backcast.backtest import harness as H
from backcast.connectors import ted_universe as U
from backcast.linker.hit_matcher import CANDIDATE_SQL

from test_ws4_harness import N, S, TEST, run

pytestmark = pytest.mark.pure

TAMPERE = dict(key="FI-1", buyer_id="FI-1", country="FI", raw=["Tampereen yliopisto"], names=["Tampereen yliopisto"],
               norm={"tampereen yliopisto"}, regs={"28445618"})
OULU = dict(key="FI-2", buyer_id="FI-2", country="FI", raw=["Oulun yliopisto"], names=["Oulun yliopisto"],
            norm={"oulun yliopisto"}, regs=set())


def item(pub, ntype="cn-standard", names=("Tampereen yliopisto",), regs=(), proc="P1", day="2026-07-01+02:00"):
    return {"publication-number": pub, "publication-date": day, "notice-type": ntype, "procedure-type": "open",
            "notice-title": {"fin": "Konfokaalimikroskoopin hankinta"}, "buyer-name": {"fin": list(names)},
            "buyer-identifier": list(regs), "buyer-country": ["FIN"], "classification-cpv": ["38515200"],
            "procedure-identifier": proc}


@pytest.fixture(autouse=True)
def no_db_lookup(monkeypatch):
    monkeypatch.setattr(U, "_lookup", lambda name, country: None)


def merged(items, have=()):
    stats = Counter()
    rows = U.merge([(U.slim(it), [TAMPERE, OULU]) for it in items], set(have), stats)
    return {r["notice_ref"]: r for r in rows}, stats


def test_merge_keeps_only_real_buyer_matches_and_skips_known_notices():
    rows, stats = merged([item("1-2026"), item("2-2026", names=["Tampereen ammattikorkeakoulu Oy"]),
                          item("3-2026"), item("4-2026", names=["Tampere University Properties"], regs=["2844561-8"])],
                         have={"3-2026"})
    assert set(rows) == {"ted:FI:1-2026", "ted:FI:4-2026"}  # 2: other buyer, 3: already in table notices
    assert stats["skipped_known"] == 1 and stats["dropped_no_buyer_match"] == 1
    r = rows["ted:FI:1-2026"]
    assert r["origin"] == "ted_api" and r["buyer_id"] == "FI-1" and r["buyer_name"] == "Tampereen yliopisto"
    assert r["url"] == "https://ted.europa.eu/en/notice/-/detail/1-2026" and r["published_at"] == date(2026, 7, 1)
    assert rows["ted:FI:4-2026"]["buyer_id"] == "FI-1"  # reg id match


def test_joint_procurement_gives_one_row_per_buyer_and_procedure_shares_the_first_tender_id():
    rows, _ = merged([item("5-2026", names=["Oulun yliopisto", "Tampereen yliopisto"], proc="P2"),
                      item("6-2026", ntype="can-standard", proc="P2", day="2026-09-01+02:00"),
                      item("7-2026", ntype="pin-only", proc="P2", day="2026-05-01+02:00")])
    assert {r["buyer_id"] for r in rows.values() if r["notice_ref"].split("#")[0] == "ted:FI:5-2026"} == {"FI-1", "FI-2"}
    assert len(rows) == 4 and len(set(rows)) == 4
    assert rows["ted:FI:6-2026"]["tender_id"] == "ted:5-2026"  # award joins the call of its procedure
    assert rows["ted:FI:7-2026"]["tender_id"] == "ted:7-2026"  # a PIN keeps its own id (never a hit)


def test_query_groups_one_country_and_each_buyer_once():
    bs = [dict(TAMPERE, key=f"FI-{i}") for i in range(10)] + [dict(OULU, key="SE-1", country="SE")]
    gs = U.groups(bs, size=4)
    assert [len(g) for g in gs] == [4, 4, 2, 1]
    assert sorted(b["key"] for g in gs for b in g) == sorted(b["key"] for b in bs)
    q = U.query(gs[0])
    assert q.count('buyer-name ~ "Tampereen yliopisto"') == 4 and "buyer-country = FIN" in q
    assert "publication-date >= 20250601" in q and "publication-date <= 20261126" in q


def test_matcher_index_keeps_ted_api_awards_only_without_a_call():
    con = duckdb.connect()
    con.execute("""CREATE TABLE notices AS SELECT * FROM (VALUES
        ('d-award', 'T1', 'award', 'dataset', 'open'),
        ('t-call', 'ted:1', 'competition', 'ted_api', 'open'),
        ('t-award-open', 'ted:2', 'award', 'ted_api', 'open'),
        ('t-award-direct', 'ted:3', 'award', 'ted_api', 'neg-wo-call'),
        ('t-pin', 'ted:4', 'prior_info', 'ted_api', NULL))
        AS t(notice_ref, tender_id, notice_type, origin, procedure_type)""")
    con.execute("""ALTER TABLE notices ADD COLUMN published_at DATE; ALTER TABLE notices ADD COLUMN country VARCHAR;
        ALTER TABLE notices ADD COLUMN title VARCHAR; ALTER TABLE notices ADD COLUMN description VARCHAR;
        ALTER TABLE notices ADD COLUMN buyer_id VARCHAR; ALTER TABLE notices ADD COLUMN buyer_name VARCHAR;
        ALTER TABLE notices ADD COLUMN buyer_raw_id VARCHAR; ALTER TABLE notices ADD COLUMN cpv_codes VARCHAR[];
        ALTER TABLE notices ADD COLUMN url VARCHAR""")
    refs = {r[0] for r in con.execute(CANDIDATE_SQL).fetchall()}
    assert refs == {"d-award", "t-call", "t-award-direct", "t-pin"}


def test_hit_origin_flag_keeps_ref_and_url_for_dataset_and_ted_api():
    p, = run([S("a", date(2026, 5, 25))], [N("call", "T2", date(2026, 7, 1))])[0]
    assert (p["outcome"], p["hit_origin"], p["matched_notice_ref"]) == ("hit", "dataset", "call")
    assert p["matched_url"] == "https://example.org/call"
    p, = run([S("a", date(2026, 5, 25))], [N("ted:FI:9-2026", "ted:9-2026", date(2026, 7, 1), origin="ted_api")])[0]
    assert (p["outcome"], p["hit_origin"], p["matched_tender"]) == ("hit", "ted_api", "ted:9-2026")
    assert p["matched_url"] == "https://example.org/ted:FI:9-2026" and p["lead_days"] == 37


def test_baseline_prediction_scores_on_the_same_universe_and_train_tender_stays_out():
    _, d = run([S("a", date(2026, 5, 25))], [N("t", "ted:9-2026", date(2026, 7, 1), origin="ted_api"),
                                             N("old", "ted:8-2026", date(2026, 5, 20), origin="ted_api")])
    b1 = dict(prediction_id="B1_prior_info:x", playbook_id="B1_prior_info", as_of=date(2026, 6, 1), signal_ids=[],
              buyer_id="FI-1", buyer_name="Tampere University", country="FI", cpv_prefixes=["385"],
              expected_purchase="confocal microscope", window_start=date(2026, 6, 1), window_end=date(2026, 12, 31))
    p, = H.score([b1], TEST, d)
    assert (p["outcome"], p["hit_origin"], p["matched_notice_ref"]) == ("hit", "ted_api", "t")
    b1["window_start"] = date(2026, 5, 1)  # the May notice is public before the test period: never a test hit
    p, = H.score([dict(b1, window_end=date(2026, 5, 31))], TEST, d)
    assert p["outcome"] != "hit"


def test_dataset_hit_wins_over_a_better_ranked_ted_api_hit():
    notices = [N("ted:FI:9-2026", "ted:9-2026", date(2026, 7, 1), origin="ted_api"),
               N("call", "T2", date(2026, 7, 20), title="Confocal microscope system")]
    p, = run([S("a", date(2026, 5, 25))], notices)[0]
    assert (p["hit_origin"], p["matched_notice_ref"]) == ("dataset", "call")


def test_ted_copy_of_the_own_tender_is_not_a_hit():
    notices = [N("own", "T3", date(2026, 7, 1)), N("ted:FI:9-2026", "ted:9-2026", date(2026, 7, 3), origin="ted_api")]
    p, = run([S("a", date(2026, 5, 25), tender="T3")], notices)[0]
    assert p["outcome"] != "hit"
    notices[1] = N("ted:FI:9-2026", "ted:9-2026", date(2026, 8, 20), origin="ted_api")
    p, = run([S("a", date(2026, 5, 25), tender="T3")], notices)[0]
    assert (p["outcome"], p["hit_origin"]) == ("hit", "ted_api")
