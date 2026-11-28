import pytest

from backcast.prefilter.filters import LANGUAGES, LISTS, buyer_type_ok, cpv_match, load_lists, match_any, match_keywords

pytestmark = pytest.mark.pure


def test_every_language_has_every_list():
    for lang in LANGUAGES:
        d = load_lists(lang)
        assert set(LISTS) <= set(d), lang
        assert all(d[k] for k in LISTS), lang


def test_stem_and_inflection():
    assert "massaspektrometr" in match_keywords("Hankitaan massaspektrometrin huolto", "instruments", ["fi"])
    assert match_keywords("uuden laboratoriorakennuksen hankesuunnitelma", "lab_construction", ["fi"])
    assert match_keywords("Die fristlose Kündigung des Vertrags", "contract_termination", ["de"])


def test_compound_inside_word_and_no_false_hit():
    assert match_keywords("Isoreinraumlabor", "instruments", ["de"]) == ["reinraum"]
    assert match_keywords("Kahvinkeitin ja toimistotuolit", "instruments", ["fi"]) == []


def test_alias_greek_and_all_langs():
    assert match_keywords("ηλεκτρονικό μικροσκόπιο", "instruments", ["el"])
    assert match_keywords("ny forskningsinfrastruktur", "research_infrastructure", ["nb"])
    assert match_any("A new research building with a mass spectrometer", ["instruments", "lab_construction"])


def test_buyer_and_cpv_filters():
    assert buyer_type_ok("university", "papers_grants") and not buyer_type_ok("utility", "papers_grants")
    assert buyer_type_ok("utility", "contract_clock")
    assert cpv_match(["38433000", "79000000"], "instruments") == ["38433000"]
    assert cpv_match(["45214400"], ["452"]) == ["45214400"]
