import pytest

from backcast.linker.buyers import classify, normalize_name, normalize_reg, resolve

KNOWN = [
    ("Tampere University Foundation sr", "university"),
    ("Pirkanmaan hyvinvointialue", "hospital"),
    ("Helsingin kaupunki", "municipality"),
    ("HUS-yhtymä", "hospital"),
    ("Uniwersytet Gdański", "university"),
    ("UNIWERSYTECKI SZPITAL KLINICZNY NR 2 PUM W SZCZECINIE", "hospital"),
    ("Sør-Trøndelag fylkeskommune, Bygge- og eiendomstjenesten", "region"),
    ("Bergen kommune - Innkjøp konsern", "municipality"),
    ("Forsvarsministeriets Materiel- og Indkøbsstyrelse", "defence"),
    ("Stadtwerke München GmbH", "utility"),
    ("Gemeente Utrecht", "municipality"),
    ("Consejería de Educación, Ciencia y Universidades", "region"),
    ("Koninklijk Belgisch Instituut voor Natuurwetenschappen", "research_institute"),
    ("Tampereen ammattikorkeakoulu Oy", "university"),
    ("Ministry of Justice", "central_government"),
    ("ΔΗΜΟΣ ΣΙΦΝΟΥ", "municipality"),
]


@pytest.mark.parametrize("name,expected", KNOWN)
def test_classify_known_names(name, expected):
    assert classify(name) == expected


def test_normalize():
    assert normalize_name("Tampere University Foundation sr") == "tampere university foundation"
    assert normalize_name("Hansel Oy") == normalize_name("HANSEL OY") == "hansel"
    assert normalize_reg("BE 0207 502 301") == normalize_reg("0207502301") == "207502301"
    assert normalize_reg("n/a") is None


def test_resolve_merges_by_reg_and_name():
    rows = [
        {"notice_ref": "a", "country": "FI", "buyer_name": "Helsingin kaupunki", "buyer_raw_id": "0201256-6"},
        {"notice_ref": "b", "country": "FI", "buyer_name": "Helsingin kaupunki, Stara", "buyer_raw_id": "02012566"},
        {"notice_ref": "c", "country": "FI", "buyer_name": "HELSINGIN KAUPUNKI", "buyer_raw_id": None},
        {"notice_ref": "d", "country": "SE", "buyer_name": "Helsingin kaupunki", "buyer_raw_id": None},
        {"notice_ref": "e", "country": "FI", "buyer_name": None, "buyer_raw_id": None},
    ]
    buyers, mapping = resolve(rows)
    assert mapping["a"] == mapping["b"] == mapping["c"] == "FI-2012566"
    assert mapping["d"] != mapping["a"] and "e" not in mapping
    fi = next(b for b in buyers if b.buyer_id == "FI-2012566")
    assert fi.buyer_type == "municipality" and fi.n_notices == 3
