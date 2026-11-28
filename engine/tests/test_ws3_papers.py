"""ws3: OpenAlex helpers, snippet selection, quote check, installed base and fleet rule. No network."""
import json
from datetime import date

import pytest

from backcast.connectors import openalex as oa
from backcast.extract import papers as ex
from backcast.papers import fulltext
from backcast.papers import installed_base as ib

pytestmark = pytest.mark.pure

METHODS = ("Cells were seeded on glass. Single cell tracking was performed at 37 °C by automated imaging with "
           "the Nikon Eclipse Ti2-E microscope and NIS-Elements AR 5.1. Antibodies were from Thermo Fisher. "
           "Flow cytometry was done on a BD LSRFortessa.")


def test_abstract_from_inverted_index():
    assert oa.abstract({"Nikon": [0], "microscope": [2], "Ti2": [1]}) == "Nikon Ti2 microscope"
    assert oa.abstract(None) == ""


def test_match_institution_uses_alternative_names():
    insts = [{"id": "https://openalex.org/I1", "display_name": "University of Turku",
              "display_name_alternatives": ["Turun yliopisto"]},
             {"id": "https://openalex.org/I2", "display_name": "Turku University of Applied Sciences",
              "display_name_alternatives": []}]
    inst, score = oa.match_institution("Turun yliopisto", insts)
    assert inst["id"].endswith("I1") and score == 100
    inst, score = oa.match_institution("Turun ammattikorkeakoulu Oy", insts)
    assert score < 88  # no false join to the university


def test_instrument_sentences_need_brand_and_instrument():
    sents = ex.instrument_sentences(METHODS)
    assert any("Ti2-E" in s for s in sents)
    assert any("LSRFortessa" in s for s in sents)
    assert not any("Antibodies" in s for s in sents)  # brand without an instrument type
    assert ex.brand_of("Carl Zeiss Microscopy") == "Zeiss"
    assert ex.brand_of("Thermo Scientific Orbitrap") == "Thermo Fisher"


def test_verify_quote_rejects_invented_text():
    sents = ex.instrument_sentences(METHODS)
    assert "Ti2-E" in ex.verify_quote("automated imaging with the Nikon Eclipse Ti2-E microscope", sents)
    assert ex.verify_quote("We used a Zeiss LSM 980 confocal microscope.", sents) is None


def test_model_key_and_merge():
    assert ex.model_key("Eclipse Ti2-E") == "ti2e"
    assert ib._merge_models({"ti2", "ti2e", "ti2ecrestv3"}) == {"ti2": "ti2", "ti2e": "ti2", "ti2ecrestv3": "ti2"}
    assert ib._merge_models({"780", "lsm780"}) == {"780": "lsm780", "lsm780": "lsm780"}
    assert ib._merge_models({"lsm", "lsm880", "lsm780"})["lsm"] == "lsm"  # ambiguous stays generic


def test_jats_sections():
    xml = b"""<article><body><sec sec-type="methods"><title>Methods</title><p>Imaging used a Nikon Ti2.</p>
    <sec><title>Statistics</title><p>t-test.</p></sec></sec><sec><title>Results</title><p>x</p></sec></body>
    <back><ack><p>Funded by the Research Council of Finland (grant 123456).</p></ack></back>
    <front><funding-group><award-group><award-id>123456</award-id></award-group></funding-group></front></article>"""
    s = fulltext.jats_sections(xml)
    assert "Nikon Ti2" in s["methods"] and "t-test" in s["methods"] and "Results" not in s["methods"]
    assert "123456" in s["ack"] and s["award_ids"] == ["123456"]


def _m(year, model, buyer="FI-1", cls="light_microscope", brand="Nikon", wid=None):
    w = {"id": wid or f"W{year}{model}", "year": year, "publication_date": f"{year}-05-01", "doi": f"https://doi.org/x/{year}",
         "fulltext_url": None, "title": "t", "authors": [], "language": "en", "quote_source": "methods"}
    return {"work": w, "buyer": {"buyer_id": buyer, "openalex_name": "Org", "name": "Org", "country": "FI"},
            "quote": f"We used a {brand} {model} in {year}.", "brand": brand, "model": model, "cls": cls,
            "facility": "Core", "grant_ids": ["G1"], "funders": [], "lab_head": None, "topic": None}


def test_installed_base_age_fleet_and_as_of():
    ms = [_m(2018, "Ti2"), _m(2021, "Eclipse Ti2-E"), _m(2023, "Ti2-E"), _m(2019, "Ti-E")]
    rows = {r.model: r for r in ib.installed_base(ms)}
    ti2 = next(r for r in rows.values() if "Ti2" in r.model)
    assert (ti2.first_year, ti2.last_year, ti2.n_mentions) == (2018, 2023, 3)
    assert ti2.likely_age_years == 8 and ti2.replacement_due_year == 2018 + ib.lifetimes()["classes"]["light_microscope"]
    assert ti2.fleet_count == 2 and ti2.fleet_advantage  # Ti2 and Ti-E: two Nikon models in one class
    old = ib.installed_base(ms, as_of=date(2020, 1, 1))
    assert {r.last_year for r in old} == {2018, 2019} and all(r.likely_age_years <= 2 for r in old)


def test_aging_signal_dates_and_details():
    ms = [_m(2018, "Ti2"), _m(2025, "Ti2")]
    rows = ib.installed_base(ms)
    sigs = ib.signals(ms, [], rows)
    aging = [s for s in sigs if s.kind == "instrument_aging"]
    assert len(aging) == 1 and aging[0].public_date == date(2025, 5, 1)
    d = json.loads(aging[0].details_json)
    assert d["replacement_due_year"] == rows[0].replacement_due_year and d["lifetime_is_assumption"]
    assert d["grant_ids"] == ["G1"]
    assert sum(s.kind == "instrument_seen" for s in sigs) == 2


def test_pmc_batch_splits_articles(monkeypatch):
    xml = (b'<pmc-articleset><article><front><article-meta><article-id pub-id-type="pmcid">PMC1</article-id>'
           b'</article-meta></front><body><sec><title>Methods</title><p>A Zeiss LSM 880 was used.</p></sec></body>'
           b'</article><article><front><article-meta><article-id pub-id-type="pmcid">PMC2</article-id></article-meta>'
           b'</front></article></pmc-articleset>')
    monkeypatch.setattr(fulltext, "fetch", lambda *a, **k: xml)
    got = fulltext.pmc_batch(["1", "2"])
    assert set(got) == {"1", "2"}
    work = {"ids": {"pmcid": "https://www.ncbi.nlm.nih.gov/pmc/articles/1"}}
    s = fulltext.sections(work, got["1"])
    assert s["origin"] == "pmc" and "LSM 880" in s["methods"] and s["url"].endswith("PMC1/")


def test_preprint_version_date_wins():
    s = {"fulltext_url": "https://www.biorxiv.org/content/biorxiv/early/2019/02/25/353086.full.pdf",
         "fulltext_origin": "oa_pdf", "publication_date": "2018-06-22", "year": 2018}
    ib.version_date(s)
    assert (s["publication_date"], s["year"], s["openalex_publication_date"]) == ("2019-02-25", 2019, "2018-06-22")


def test_fleet_ignores_generic_and_accessory_models():
    ms = [_m(2018, "LSM 780", cls="confocal_microscope", brand="Zeiss"),
          _m(2019, "LSM 880", cls="confocal_microscope", brand="Zeiss"),
          _m(2020, "LSM", cls="confocal_microscope", brand="Zeiss")]
    rows = ib.installed_base(ms)
    assert {r.fleet_count for r in rows} == {2}  # 780 and 880, the generic "LSM" does not count
    assert ex.clean_model("Plan-Apochromat 63x objective") is None and ex.clean_model("LSM 880") == "LSM 880"
    assert ex.brand_of("SpectraX light engine for illumination") is None
