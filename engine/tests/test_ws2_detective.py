"""Tender detective (spec 7.3): pure logic, no dataset needed."""
import json
from datetime import date

import pytest

from backcast.detective.engine import (Judgement, Judgements, build_chain, classes_of, clip, exact_quote, explanation,
                                       features, select_top, short_title, ted_extras, unit_of)
from backcast.detective.sample import purchase_kind, stratify

pytestmark = pytest.mark.pure


def sig(i, **kw):
    s = dict(signal_id=f"s{i}", family="papers_grants", source="research_fi", kind="infrastructure_grant",
             url=f"https://x.org/{i}", public_date=date(2024, 1, 1), title=f"Grant {i}",
             quote="FINTIMS funds a Thermal Ionisation Mass Spectrometer (TIMS) and a clean room.", quote_en="",
             buyer_id="FI-1", buyer_name="University of Helsinki", org_unit=None, location=None, country="FI",
             _classes={"mass_spectrometer"}, _stems={"fintim", "therma"}, _cpv3={"384"},
             _name="university of helsinki", _text="grant")
    s.update(kw)
    return s


KEYS = dict(buyer_id="FI-1", names=["university of helsinki"], unit_tokens=[], classes=["mass_spectrometer"],
            stems=["fintim", "ionisa"], cpv3=["384"], cpv_related=[], place=[], cities=[], prior_field="sup-instruments",
            country="FI")


def test_short_terms_need_whole_words():
    assert "electron_microscope" in classes_of("New SEM for the clean room")
    assert "electron_microscope" not in classes_of("Seminar about the temperature of the system")
    assert "mass_spectrometer" in classes_of("Thermal Ionisation Mass Spectrometer")


def test_short_title_and_clip():
    assert short_title("Suomi – Laboratoriolaitteet – Micro-CT system") == "Micro-CT system"
    assert short_title("Micro-CT system") == "Micro-CT system"
    text = "one two three four five"
    assert clip(text, 12) == "one two" and clip(text, 100) == text
    assert clip(text, 12) in text


def test_exact_quote_keeps_only_source_text():
    s = sig(1)
    q, ok = exact_quote("funds a Thermal Ionisation  Mass Spectrometer", s)
    assert ok and q in s["quote"].replace("  ", " ")
    q, ok = exact_quote("funds a new spectrometer", s)  # not in the source: fall back to the stored quote
    assert not ok and q in s["quote"]


def test_unit_phrase_and_tokens():
    unit, tokens = unit_of("The University of Turku / Turku Bioscience Centre intends to procure", {"turku", "university"})
    assert unit == "turku bioscience centre" and tokens == {"bioscience"}
    assert unit_of("devices for laboratory use", set()) == (None, set())


def test_features_and_top_selection():
    pub = date(2025, 6, 1)
    f = features(sig(1), KEYS, pub, "other")
    assert f["buyer"] == 1 and f["product"] == 1 and f["cpv"] == 1 and f["time"] == 1 and f["lead_days"] == 517
    late = features(sig(2, public_date=date(2025, 3, 1)), KEYS, pub, "other")
    assert late["time"] == 0.5 and late["score"] < f["score"]
    cands = [(sig(i, kind="instrument_seen"), dict(f)) for i in range(5)]
    cands += [(sig(9), dict(f)), (sig(10), dict(f, score=1.0))]
    top = select_top(cands, 10)
    assert [s["signal_id"] for s, _ in top] == ["s0", "s1", "s2", "s9"]  # 3 per kind, low score out
    assert len(select_top(cands, 2)) == 2


def test_build_chain_lead_times_and_quotes():
    pub = date(2025, 6, 1)
    top = [(sig(1, public_date=date(2023, 1, 1)), features(sig(1, public_date=date(2023, 1, 1)), KEYS, pub, "other")),
           (sig(2), features(sig(2), KEYS, pub, "other")),
           (sig(3), features(sig(3), KEYS, pub, "other"))]
    v = Judgements(judgements=[
        Judgement(item=1, reason="The grant funds this TIMS.", quote="a Thermal Ionisation Mass Spectrometer (TIMS)",
                  accepted=True, confidence=0.9),
        Judgement(item=2, reason="Paraphrased quote.", quote="money for a TIMS", accepted=True, confidence=2.0),
        Judgement(item=3, reason="Other product.", quote="clean room", accepted=False, confidence=0.8)])
    t = dict(notice_ref="ted:FI:1-2025", tender_id="ted:1-2025", title="Suomi – X – TIMS", published_at=pub,
             buyer_id="FI-1", buyer_name="University of Helsinki", country="FI", cpv_codes=["38000000"])
    trace = []
    chain, acc = build_chain(t, "new", top, v, trace)
    links = json.loads(chain.links_json)
    assert [x["accepted"] for x in links] == [True, True, False]
    assert chain.earliest_lead_days == (pub - date(2023, 1, 1)).days
    assert all(x["quote"] in sig(1)["quote"] for x in links)
    assert chain.families == ["papers_grants"] and chain.tender_title == "TIMS"
    assert [s["step"] for s in trace] == [6, 7] and trace[0]["links"][1]["confidence"] == 1.0
    assert not trace[0]["links"][1]["quote_verified"]
    assert chain.explanation.startswith("The earliest of 2 accepted signals came")
    none, _ = build_chain(t, "new", top, None, [])
    assert none.earliest_lead_days is None and "None of the 3 signals" in none.explanation


def test_explanation_reads_as_one_sentence():
    s = sig(1, family="contract_clock", source="ted", title="Prior information notice: Microscope,")
    from backcast.models import ChainLink
    text = explanation([(s, ChainLink(signal_id="s1", lead_days=400, score=7, accepted=True, reason="r", quote="q"))], 5)
    assert text == ('One accepted signal came 400 days before this tender: an earlier notice from ted, public '
                    '2024-01-01, "Prior information notice: Microscope".')
    assert explanation([], 0).startswith("No public signal")


def test_purchase_kind_renewal():
    awards = {("B", "385"): date(2020, 1, 1)}
    assert purchase_kind("B", ["38510000"], date(2024, 1, 1), awards, 3) == "renewal"
    assert purchase_kind("B", ["38000000"], date(2024, 1, 1), awards, 3) == "new"  # division codes do not count
    assert purchase_kind("B", ["38510000"], date(2019, 1, 1), awards, 3) == "new"
    assert purchase_kind(None, ["38510000"], date(2024, 1, 1), awards, 3) == "unknown"


def test_stratify_deep_first_all_countries_balanced_strata():
    rows = [dict(notice_ref=f"{c}-{f}-{k}-{i}", country=c, field=f, kind=k)
            for c in ("FI", "SE", "DE", "PL") for f in ("sup-instruments", "sup-labfurniture", "sup-medtech", "other")
            for k in ("new", "renewal") for i in range(3)]
    rows.append(dict(notice_ref="MT-other-new-0", country="MT", field="other", kind="new"))
    picks = stratify(rows, 20, deep=["deep-1", "deep-2"])
    assert picks[:2] == ["deep-1", "deep-2"] and len(picks) == 20 == len(set(picks))
    by = {r["notice_ref"]: r for r in rows}
    assert {by[p]["country"] for p in picks[2:]} == {"FI", "SE", "DE", "PL", "MT"}
    strata = [(by[p]["field"], by[p]["kind"]) for p in picks[2:] if by[p]["field"] != "other"]
    counts = {s: strata.count(s) for s in set(strata)}
    assert len(counts) == 6 and max(counts.values()) - min(counts.values()) <= 1
    assert stratify(rows, 12, deep=["deep-1", "deep-2"]) == picks[:12]  # a smaller sample is a prefix


def test_ted_extras():
    raw = json.dumps({"additional-info-proc": {"eng": "Devices go to the new building called 'Noodi'."},
                      "additional-classification-proc": ["42514000", "x"], "place-of-performance-city-lot": ["Tampere"]})
    text, cpv, cities = ted_extras(raw)
    assert "Noodi" in text and cpv == ["42514000"] and cities == ["Tampere"]
    assert ted_extras(None) == ("", [], []) and ted_extras("{bad") == ("", [], [])
