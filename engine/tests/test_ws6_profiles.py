"""ws6: supplier profiles validate, and product_match ranks the right product line (R7, K6, K18)."""
import re

import pytest

from backcast.adapters.supplier_store import SupplierProfileStore, YamlSupplierProfileStore
from backcast.desk.profiles import load_profiles, product_classes, product_match

STORE = YamlSupplierProfileStore()


def best(text, cpv=(), classes=(), department=None):
    """Best (supplier_id, line_id, score) over all suppliers."""
    hits = [(p.supplier_id, *product_match(p, text, list(cpv), list(classes), department)[:2]) for p in STORE.list()]
    return max(hits, key=lambda h: h[2])


def match(supplier_id, text, cpv=(), classes=(), department=None):
    return product_match(STORE.get(supplier_id), text, list(cpv), list(classes), department)


def test_profiles_validate():
    profiles = load_profiles()
    assert {p.supplier_id for p in profiles} == {"sup-instruments", "sup-labfurniture", "sup-medtech"}
    assert isinstance(STORE, SupplierProfileStore)
    for p in profiles:
        assert not p.synthetic and p.sources and p.known_wins and p.countries_served
        for line in p.product_lines:
            assert line.product_class in product_classes()
            assert {"fi", "sv", "de", "en"} <= set(line.keywords), line.line_id
            assert line.cpv_codes and all(re.fullmatch(r"\d{8}", c) for c in line.cpv_codes)
            assert line.spec_heavy  # instruments, lab fit-out and medical devices are specified (K18)
        for w in p.known_wins:
            assert re.fullmatch(r"[a-z_]+:[A-Z]{2}:\S+", w.notice_ref) and w.url.startswith("https://")


def test_known_wins_from_dataset_exist():
    from backcast.db.store import connect
    con = connect()
    try:
        con.execute("SELECT 1 FROM hf_notices LIMIT 1")
    except Exception:
        pytest.skip("raw dataset not present")
    for p in load_profiles():
        for w in p.known_wins:
            if w.notice_ref.startswith("ted:") and "ted.europa.eu" in w.url:
                continue  # TED API notices outside the dataset sample
            n = con.execute("SELECT count(*) FROM hf_notices WHERE notice_ref = ?", [w.notice_ref]).fetchone()[0]
            assert n >= 1, w.notice_ref


def test_tampere_biosafety_and_glove_boxes_go_to_lab_supplier():
    sid, line, score = best("Biosafety cabinets and glove boxes (for new laboratory facility)",
                            ["38000000", "42514000"], ["biosafety_cabinet", "glove_box"])
    assert (sid, line) == ("sup-labfurniture", "waldner-gloveboxes") and score >= 0.6


def test_biosafety_cabinet_alone_has_no_strong_match():
    # None of the three suppliers lists a Class II biosafety cabinet, so only a weak category match is allowed.
    assert best("16 Class II biosafety cabinets for a new laboratory", ["38000000"], ["biosafety_cabinet"])[2] < 0.1


def test_scanning_electron_microscope_goes_to_sem_line():
    assert best("Scanning electron microscope", ["38511100"], ["electron_microscope"])[:2] == ("sup-instruments", "zeiss-sem")


def test_fib_sem_goes_to_fib_line():
    line, _, _ = match("sup-instruments", "Focused Ion Beam Scanning Electron Microscope", ["38511000"], ["electron_microscope"])
    assert line == "zeiss-fibsem"


def test_category_only_scores_far_below_product_class():
    _, cat, why = match("sup-instruments", "Laboratory, optical and precision equipment", ["38000000"], [])
    _, cls, _ = match("sup-instruments", "Micro-CT system", ["38000000"], ["micro_ct"])
    assert cat < 0.1 and cls >= 0.5 and cls - cat >= 0.4
    assert any("category only" in r for r in why)


def test_class_beats_cpv_beats_keyword():
    _, kw, _ = match("sup-instruments", "Svepelektronmikroskop", [], [])
    _, cpv, _ = match("sup-instruments", "Equipment", ["38511100"], [])
    _, cls, _ = match("sup-instruments", "Equipment", [], ["electron_microscope"])
    assert 0 < kw < cpv < cls


def test_fume_hoods_go_to_fume_hood_line():
    assert best("Flusssäure-Laborabzüge", ["39180000"], ["fume_hood"])[:2] == ("sup-labfurniture", "waldner-fume-hoods")


def test_lab_furniture_in_lithuanian():
    assert best("Laboratoriniai baldai", ["39180000"], ["lab_furniture"])[:2] == ("sup-labfurniture", "waldner-lab-furniture")


def test_department_fit_k6():
    text, cpv, cls = "Angiografialaitteistot HUS Sydän- ja keuhkokeskukseen", ["33115100"], ["imaging_xray"]
    line, fit, _ = match("sup-medtech", text, cpv, cls, "cardiology")
    _, miss, why = match("sup-medtech", text, cpv, cls, "dermatology")
    assert line == "philips-igt" and fit > miss and any("not served" in r for r in why)


def test_icu_patient_monitors():
    assert best("Potilasmonitorit teho-osastolle", ["33195100"], ["patient_monitor"], "intensive care")[:2] == (
        "sup-medtech", "philips-monitoring")


def test_no_match_returns_none():
    assert match("sup-medtech", "Payroll service", ["79211000"], ["payroll_service"]) == (None, 0.0, ["no product line matches"])
