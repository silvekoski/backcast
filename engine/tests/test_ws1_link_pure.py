"""ws1 part 2 logic on small synthetic rows. Runs without the dataset."""
from datetime import date

import pytest

from backcast.backtest import baselines as B
from backcast.connectors import ted_history as T
from backcast.linker import hit_matcher as H
from backcast.linker import procedures as P

pytestmark = pytest.mark.pure


def n(ref, tid, ntype, day, buyer="FI-1", cpv=("38511000",), title="Electron microscope", country="FI"):
    return dict(notice_ref=ref, tender_id=tid, notice_type=ntype, published_at=day, buyer_id=buyer, country=country,
                title=title, cpv_codes=list(cpv))


def test_clean_title_drops_ted_prefix_and_pin_words():
    t = "Suomi – Laboratoriolaitteet, optiset ja tarkkuuslaitteet – Biosafety cabinets and glove boxes"
    assert P.clean_title(t) == "biosafety cabinets glove boxes"
    assert P.clean_title("Tietopyyntö: Elektronimikroskooppi") == "elektronimikroskooppi"


def test_pin_linking_rules():
    notices = [
        n("pin-ok", "A", "prior_info", date(2026, 1, 10), cpv=("38500000",), title="RFI: Electron microscope"),
        n("pin-other-buyer", "C", "prior_info", date(2026, 1, 10), buyer="FI-2"),
        n("pin-too-old", "D", "prior_info", date(2024, 1, 10)),
        n("call", "B", "competition", date(2026, 5, 1)),
        n("award", "B", "award", date(2026, 8, 1)),
        n("call2", "E", "competition", date(2026, 5, 1), cpv=("45000000",), title="Electron microscope"),
    ]
    procs = P.group(notices)
    links = P.link_pins(procs)
    assert [(lk["call"], lk["pin"]) for lk in links] == [("B", "A")]
    b = procs["B"]
    assert b["prior_info_ref"] == "pin-ok" and b["link_method"] == "pin_match" and 0 < b["link_confidence"] <= 1
    assert b["notice_refs"][0] == "pin-ok" and "A" not in procs
    assert procs["E"]["prior_info_ref"] is None  # CPV division 45 does not match 385
    assert "C" in procs and "D" in procs


def test_one_word_title_is_not_a_subset_match():
    notices = [n("pin", "A", "prior_info", date(2026, 1, 1), title="Repeated procedure"),
               n("call", "B", "competition", date(2026, 2, 1), title="Charging park for heavy electric vehicles")]
    procs = P.group(notices)
    assert P.link_pins(procs) == []


def test_product_classes_multilingual():
    assert "biosafety_cabinet" in H.product_classes("Mikrobiologiset turvakaapit")
    assert "biosafety_cabinet" in H.product_classes("Sicherheitswerkbank Klasse II")
    assert H.product_classes("Scanning electron microscope") == {"electron_microscope"}
    assert H.product_classes("Widefield microscope") == {"light_microscope"}
    assert "micro_ct" in H.product_classes("Micro-CT (Micro computed tomography) system")
    assert "imaging_ct" not in H.product_classes("Micro-CT (Micro computed tomography) system")


def cand(ref, tid, day, title, buyer="FI-1", cpv=("38510000",), ntype="competition", name="Tampere University"):
    return dict(notice_ref=ref, tender_id=tid, notice_type=ntype, published_at=day, origin="dataset", country="FI",
                title=title, description=None, buyer_id=buyer, buyer_name=name, cpv_codes=list(cpv), url="u")


@pytest.fixture
def matcher():
    rows = [cand("sem-ted", "T1", date(2026, 7, 24), "High-resolution scanning electron microscope"),
            cand("sem-hilma", "T1", date(2026, 7, 23), "Scanning electron microscope (SEM)"),
            cand("prep", "T2", date(2026, 6, 16), "Electron microscopic sample preparation devices"),
            cand("glass", "T3", date(2026, 6, 1), "Glassware washers"),
            cand("other", "T4", date(2026, 7, 1), "Scanning electron microscope", buyer="FI-9", name="Other Uni"),
            cand("old", "T5", date(2025, 1, 1), "Scanning electron microscope")]
    buyers = [dict(buyer_id="FI-1", name="Tampere University", name_variants=["Tampere University Foundation sr"],
                   reg_ids=["2844561-8"], country="FI")]
    return H.Matcher(rows, buyers)


def test_match_hit_dedup_window_and_buyer(matcher):
    res = matcher.match("FI-1", None, "FI", ["385"], "scanning electron microscope", date(2026, 6, 1),
                        date(2026, 12, 31))
    refs = [r["notice_ref"] for r in res]
    assert refs[0] == "sem-hilma" and res[0]["verdict"] == "hit"  # one per tender, the earliest of equal scores
    assert "sem-ted" not in refs and "other" not in refs and "old" not in refs
    prep = next(r for r in res if r["notice_ref"] == "prep")
    assert prep["verdict"] != "hit"  # same class, but sample preparation for it
    assert next(r for r in res if r["notice_ref"] == "glass")["verdict"] == "miss"


def test_match_resolves_buyer_by_name(matcher):
    res = matcher.match(None, "Tampere University Foundation sr", "FI", ["385"], "SEM", date(2026, 6, 1),
                        date(2026, 12, 31))
    assert res and res[0]["parts"]["buyer"] == 1.0


def test_score_cpv_and_verdict():
    assert H.score_cpv(["385"], ["38510000"], 3) == 1.0
    assert H.score_cpv(["385"], ["38000000"], 3) == 0.5
    assert H.score_cpv(["385"], ["45000000"], 3) == 0.0
    assert H.score_cpv([], ["45000000"], 3) == 0.5
    assert H.verdict(0.9, 0) == "hit" and H.verdict(0.75, 0.3) == "borderline" and H.verdict(0.75, 0.1) == "miss"


def test_adjudicate_passes_non_borderline_through_without_llm():
    c = dict(notice_ref="x", verdict="hit")
    assert H.adjudicate([c]) == [c]


def test_ted_name_is_safe():
    assert H.ted_name('Tampere University Foundation sr') == "Tampere University Foundation"
    assert '"' not in H.ted_name('Evil" OR buyer-name ~ "x')


def test_ted_notice_type_and_to_notice():
    assert T.notice_type("cn-standard") == "competition" and T.notice_type("pin-cfc-social") == "competition"
    assert T.notice_type("veat") == "prior_info" and T.notice_type("pmc") == "prior_info"
    assert T.notice_type("can-modif") == "modification" and T.notice_type("can-standard") == "award"
    item = {"publication-number": "391708-2025", "publication-date": "2025-06-17+02:00", "notice-type": "can-standard",
            "notice-title": {"eng": "Finland – Lab – TIMS", "fin": "Suomi – Lab – TIMS"},
            "buyer-name": {"eng": ["University of Helsinki"]}, "buyer-identifier": ["0313471-7"],
            "buyer-country": ["FIN"], "classification-cpv": ["38000000", "38000000"],
            "winner-name": {"eng": ["Isotopx Ltd"]}, "total-value": 602757, "total-value-cur": ["EUR"],
            "contract-conclusion-date": ["2025-06-03Z"], "procedure-identifier": "p1",
            "place-of-performance": ["FI1B1", "FIN"]}
    r = T.to_notice(item, durations={"p1": 731})
    assert r["notice_ref"] == "ted:FI:391708-2025" and r["tender_id"] == "ted:391708-2025"
    assert r["origin"] == "ted_api" and r["title"] == "Suomi – Lab – TIMS" and r["language"] == "fi"
    assert r["url"].endswith("391708-2025") and r["cpv_codes"] == ["38000000"] and r["nuts_codes"] == ["FI1B1"]
    assert r["contract_start"] == date(2025, 6, 3) and r["contract_end"] == date(2027, 6, 4)
    assert r["award_companies"] == ["Isotopx Ltd"] and r["value_tier"] == "100k-1M"


def sig(sid, kind, day, buyer="FI-1", cpv=("38510000",), end=None):
    return dict(signal_id=sid, kind=kind, public_date=day, buyer_id=buyer, buyer_name="B", country="FI",
                cpv_guess=list(cpv), title="t", quote="Old SEM\nmore", url="u", value_tier="unknown",
                contract_end=end)


def test_baselines_b1_b2():
    tender = dict(procedure_id="P", call_ref="c", call_date=date(2026, 7, 1), buyer_id="FI-1", country="FI",
                  cpv_codes=["38511000"], prior_info_ref="pin", prior_info_date=date(2026, 3, 1),
                  link_method="pin_match")
    signals = [sig("pin-old", "prior_info_notice", date(2025, 6, 1)),
               sig("pin-too-old", "prior_info_notice", date(2024, 6, 1)),
               sig("award", "contract_end", date(2022, 7, 1), end=date(2027, 1, 1)),
               sig("award-late", "contract_end", date(2021, 7, 1), end=date(2028, 1, 1)),
               sig("cancel", "cancellation", date(2026, 5, 1)),
               sig("other-cpv", "cancellation", date(2026, 1, 1), cpv=("45000000",))]
    r = B.compute(tenders=[tender], signals=signals)[0]
    assert r["b1_lead"] == (date(2026, 7, 1) - date(2025, 6, 1)).days and r["b1_ref"] == "pin-old"
    assert r["b2_lead"] == (date(2026, 7, 1) - date(2022, 7, 1)).days and r["b2_via"] == "contract_end"
    rows = B.baseline_rows([r])
    assert [x.tenders_covered for x in rows] == [1, 1, 1]


def test_baseline_predictions_no_leakage_and_windows():
    signals = [sig("future", "cancellation", date(2026, 9, 1)),
               sig("cancel", "cancellation", date(2026, 5, 1)),
               sig("closed", "cancellation", date(2025, 1, 1)),
               sig("award", "contract_end", date(2022, 7, 1), end=date(2027, 6, 1))]
    preds = B.baseline_predictions(date(2026, 7, 1), signals)
    ids = {p["prediction_id"]: p for p in preds}
    assert set(ids) == {"B2_cancellation:cancel", "B2_contract_end:award"}
    assert all(p["window_start"] >= date(2026, 7, 1) for p in preds)
    assert ids["B2_contract_end:award"]["window_end"] == date(2027, 3, 2)
    assert ids["B2_cancellation:cancel"]["expected_purchase"] == "Old SEM"
