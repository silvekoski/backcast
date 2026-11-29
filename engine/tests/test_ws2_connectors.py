from datetime import date, datetime

import pytest

from backcast.connectors import cordis, minutes, press, research_fi

FINTIMS_HIT = {"_source": {
    "projectId": 71205, "projectAcronym": "FINTIMS", "funderProjectNumber": "352841",
    "projectNameFi": "Thermal Ionisation Mass Spectrometer (TIMS) and metal-free clean room facility",
    "projectNameEn": "Thermal Ionisation Mass Spectrometer (TIMS) and metal-free clean room facility",
    "projectDescriptionFi": "Johdanto. FINTIMS on infrastruktuuri, joka sisältää mittauslaitteiston sekä puhdastilan näytteenkäsittelyyn.",
    "projectDescriptionEn": "Intro. FINTIMS establishes a mass spectrometric and metal-free clean room facility.",
    "amount_in_EUR": 1283533.0, "funderNameEn": "Research Council of Finland", "typeOfFundingNameEn": "Research infrastructure",
    "callProgrammeNameEn": "FIRI: call for local research infrastructures", "fundingApprovalDate": "2022-12-13",
    "fundingStartYear": 2023, "fundingEndDate": "2025-12-31",
    "fundingGroupPerson": [
        {"projectId": 71216, "fundedPerson": 0, "roleInFundingGroup": "partner", "shareOfFundingInEur": 62928.0,
         "consortiumOrganizationNameFi": "Luonnonvarakeskus", "consortiumOrganizationBusinessId": "0244629-2"},
        {"projectId": 71205, "fundedPerson": 1, "roleInFundingGroup": "leader", "shareOfFundingInEur": 1283533.0,
         "consortiumOrganizationNameFi": "Helsingin yliopisto", "consortiumOrganizationNameEn": "University of Helsinki",
         "consortiumOrganizationBusinessId": "0313471-7"}]}}


@pytest.mark.pure
def test_research_fi_parse_and_quotes():
    r = research_fi.parse([FINTIMS_HIT])[0]
    assert r["orgs"] == [{"business_id": "0313471-7", "name": "Helsingin yliopisto", "name_en": "University of Helsinki",
                          "role": "leader", "share_eur": 1283533.0}]
    q, lang, qe, needs = research_fi.quotes(r)
    assert lang == "fi" and not needs
    # projectNameFi holds the English title: the quote keeps only Finnish text, the English title goes to quote_en
    assert q == "FINTIMS on infrastruktuuri, joka sisältää mittauslaitteiston sekä puhdastilan näytteenkäsittelyyn."
    assert qe.splitlines() == ["Thermal Ionisation Mass Spectrometer (TIMS) and metal-free clean room facility",
                               "FINTIMS establishes a mass spectrometric and metal-free clean room facility."]


@pytest.mark.pure
def test_research_fi_swapped_description_fields():
    # rfi:26333: research.fi stores the English description in the Finnish field and the reverse
    r = {"title_fi": "Otaniemen mikro- ja nanoteknologioiden infrastruktuuri",
         "title_en": "Otaniemi Micro- and Nanotechnology Research Infrastructure", "title_sv": "", "desc_sv": "",
         "desc_fi": "OtaNano is a national research infrastructure offering a wide variety of facilities.",
         "desc_en": "OtaNano on kansallinen tutkimusinfrastruktuuri, joka tarjoaa laajan valikoiman laitteistoja."}
    q, lang, qe, needs = research_fi.quotes(r)
    assert (lang, needs) == ("fi", False)
    assert q.splitlines() == [r["title_fi"], r["desc_en"]] and qe.splitlines() == [r["title_en"], r["desc_fi"]]
    sv = {**r, "title_fi": "", "title_en": "", "desc_en": "", "desc_fi": "Den finländska forskningsinfrastrukturen "
          "för allmän opinion är ett mångvetenskapligt nätverk och det samlar data."}
    assert research_fi.quotes(sv)[1:] == ("sv", sv["desc_fi"], True)
    link = {**r, "desc_fi": "", "desc_en": "https://example.org/research-infrastructure"}
    assert research_fi.quotes(link)[0] == r["title_fi"]


@pytest.mark.pure
def test_lang_guess():
    from backcast.extract.lang import guess
    assert guess("FinLive RI on uusi tuotantoeläinten tutkimusinfrastruktuuri.") == "fi"
    assert guess("Finnish Livestock Research Infrastructure") == "en"
    assert guess("Diskriminering mellan prostatacancer och benign prostatahyperplasi") == "sv"
    assert guess("FIN-ML") is None and guess("https://www2.helsinki.fi/en/research-infrastructures") is None


@pytest.mark.pure
def test_grant_fill_rules(monkeypatch):
    from backcast.extract import grants
    monkeypatch.setattr(grants, "complete_many", lambda jobs: [grants.CpvGuess(cpv_guess=["38000000-5"])] * len(jobs))
    base = dict(funding_type="research_infrastructure", purchase_likely=True, cpv_guess=[], org_unit="", quote_en="")
    ex = {1: grants.GrantExtract(instruments_named=["thermal ionisation mass spectrometer", "electron microscope"],
                                 product_classes=["other"], expected_purchase="", **base),
          2: grants.GrantExtract(instruments_named=["research vessel"], product_classes=[], expected_purchase="", **base),
          3: grants.GrantExtract(instruments_named=[], product_classes=[], expected_purchase="", **base)}
    assert grants.fill(ex) == [2]
    assert ex[1].expected_purchase == "thermal ionisation mass spectrometer, electron microscope"
    assert ex[1].product_classes == ["electron_microscope", "mass_spectrometer"] and ex[1].cpv_guess == ["38511000"]
    assert ex[2].product_classes == ["other"] and ex[2].cpv_guess == ["38000000"]
    assert ex[3].expected_purchase == "" and ex[3].cpv_guess == []


def test_research_fi_signal_is_stable_and_resolved():
    short = research_fi.prefilter(research_fi.parse([FINTIMS_HIT]))
    assert short and short[0]["buyer"]["buyer_id"] == "FI-3134717" and short[0]["infra"]
    a = research_fi.to_signals(short, {}, datetime(2026, 11, 29), "t")
    b = research_fi.to_signals(short, {}, datetime(2026, 11, 29), "t")
    assert [s.signal_id for s in a] == [s.signal_id for s in b] == ["rfi:71205"]
    s = a[0]
    assert s.kind == "infrastructure_grant" and s.public_date == date(2022, 12, 13) and s.date_confidence == "high"
    assert s.value_tier == "1M-10M" and s.url == "https://research.fi/en/results/funding/71205"


def test_written_signals_have_required_fields():
    from backcast.db.store import connect
    rows = connect().execute("SELECT signal_id, url, quote, public_date, source FROM signals WHERE source IN "
                             "('research_fi','cordis','minutes','press')").fetchall()
    if not rows:
        pytest.skip("ws2 signals not built")
    assert len({r[0] for r in rows}) == len(rows)
    assert all(r[1].startswith("http") and r[2].strip() and r[3] for r in rows)
    assert "rfi:71205" in {r[0] for r in rows}  # FINTIMS


@pytest.mark.pure
def test_cordis_helpers():
    assert cordis._num("2073781,25") == 2073781.25 and cordis._num("") is None
    p = {"title": "IMPRESS", "objective": "Intro text here. We build an electron microscope platform. End."}
    assert cordis.quote(p) == "IMPRESS\nWe build an electron microscope platform."


@pytest.mark.pure
def test_minutes_prefilter_and_quote():
    items = [{"title": "§ 250 Aikuispotilaiden suun terveydenhuoltopalveluiden hankinnan keskeyttäminen"},
             {"title": "§ 311 Oikaisuvaatimus vahingonkorvausasiassa (salassa pidettävä)"},
             {"title": "§ 303 Kokouksen laillisuus ja päätösvaltaisuus"}]
    assert [i["title"][:5] for i in minutes.title_prefilter(items)] == ["§ 250"]
    text = "Perustelut\nAluehallitus päätti asiasta aiemmin vuonna 2023.\nHyvinvointialue päättää sopimuksen irtisanomisesta palveluntuottajan kanssa."
    q, hits = minutes.pick_quote(text, "§ 1 Sopimuksen irtisanominen")
    assert "irtisanomisesta" in q and "contract_termination" in hits
    q, _ = minutes.pick_quote(text + "\nAluehallitus päättää käynnistää hankinnan uudesta palvelusta.", "§ 2 Hankinta")
    assert q.startswith("Aluehallitus päättää käynnistää")


@pytest.mark.pure
def test_press_parse():
    html = ("<html><body><main><h1>New lab building</h1><p>Published on 7.5.2024</p>"
            "<p>Short.</p><p>The university starts the construction project of a new research building next year.</p>"
            "</main></body></html>").encode()
    p = press.parse(html)
    assert p["public_date"] == date(2024, 5, 7)
    assert p["quote"] == "The university starts the construction project of a new research building next year."
