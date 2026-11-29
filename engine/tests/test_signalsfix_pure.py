"""Signals fix: direct-award detection, B1 and procedures, construction rule, translation batches. No dataset."""
from datetime import date, datetime

import pytest

from backcast.backtest import baselines as B
from backcast.cascade import signals as SG
from backcast.connectors import contract_clock as C
from backcast.extract import translate as TR
from backcast.linker import procedures as P
from backcast.models import Notice

pytestmark = pytest.mark.pure


def notice(ref, title, proc=None, desc=None, ntype="prior_info"):
    return Notice(notice_ref=ref, tender_id=ref, notice_type=ntype, published_at=date(2026, 1, 5), source="ted",
                  origin="dataset", country="FI", language="fi", title=title, description=desc,
                  procedure_type=proc, url="https://ted.europa.eu/x")


@pytest.mark.parametrize("proc,title,desc,expected", [
    ("direct_award", "Laite", None, True),
    ("neg-wo-call", "Upgrade of NMR spectrometer", None, True),
    ("V", "BD FACSAria Fusion Cell Sorter.", None, True),
    (None, "SUORAHANKINTA: Potilasvalvonnan laitteisto", None, True),
    (None, "Vrijwillige transparantie vooraf", None, True),
    (None, "Avviso", "procedura negoziata senza previa pubblicazione del bando", True),
    (None, "Voluntary ex-ante transparency notice", None, True),
    (None, "Microscope", "Notice of intention: direkte tildeling til Zeiss", True),
    # real PINs that only mention a direct award route or a Swedish advance notice
    (None, "Framework", "using Two Stage, Single Stage and Direct Award procurement routes", False),
    (None, "Förhandsinsyn inför upphandling av regionbusstrafik", None, False),
    ("open", "Ennakkoilmoitus: elektronimikroskooppi", None, False),
])
def test_is_direct_award(proc, title, desc, expected):
    assert C.is_direct_award(proc, title, desc) is expected


def test_signal_kinds_and_refs():
    ns = [notice("a", "Ennakkoilmoitus: elektronimikroskooppi"), notice("b", "Laite", proc="neg-wo-call"),
          notice("c", "Mikroskooppi")]
    sigs, _ = C.signals_from_notices(ns, datetime(2026, 1, 6), direct_refs={"c"})
    kinds = {s.signal_id: s.kind for s in sigs}
    assert kinds == {"cc:a": "prior_info_notice", "cc:b": "direct_award_notice", "cc:c": "direct_award_notice"}
    assert next(s for s in sigs if s.signal_id == "cc:b").title.startswith("Direct award or VEAT notice")


def test_b1_ignores_direct_award_signals():
    tender = dict(procedure_id="P", call_ref="c", call_date=date(2026, 7, 1), buyer_id="FI-1", country="FI",
                  cpv_codes=["38511000"], prior_info_ref=None, prior_info_date=None, link_method="tender_id")
    base = dict(public_date=date(2026, 3, 1), buyer_id="FI-1", buyer_name="B", country="FI", cpv_guess=["38510000"],
                title="t", quote="q", url="u", value_tier="unknown", contract_end=None)
    r = B.compute(tenders=[tender], signals=[dict(base, signal_id="veat", kind="direct_award_notice")])[0]
    assert r["b1_lead"] is None
    r = B.compute(tenders=[tender], signals=[dict(base, signal_id="pin", kind="prior_info_notice")])[0]
    assert r["b1_ref"] == "pin"


def test_procedures_skip_direct_award_as_pin():
    def n(ref, ntype, day):
        return dict(notice_ref=ref, tender_id="T", notice_type=ntype, published_at=day, buyer_id="FI-1",
                    country="FI", title="Electron microscope", cpv_codes=["38511000"])
    ns = [n("veat", "prior_info", date(2026, 1, 1)), n("pin", "prior_info", date(2026, 2, 1)),
          n("call", "competition", date(2026, 5, 1))]
    assert P.group(ns)["T"]["prior_info_ref"] == "veat"
    assert P.group(ns, {"veat"})["T"]["prior_info_ref"] == "pin"
    assert P.group(ns[:1] + ns[2:], {"veat"})["T"]["prior_info_ref"] is None


def test_construction_needs_works_or_design():
    assert not SG.is_construction(["33000000", "71900000"])  # HUSLAB lab analytics
    assert not SG.is_construction(["71600000"])
    assert SG.is_construction(["71200000"]) and SG.is_construction(["45214000", "33000000"])


def test_translate_falls_back_to_single_quotes(monkeypatch, tmp_path):
    monkeypatch.setattr(TR, "STORE", tmp_path / "t.json")
    calls = []

    def fake(jobs):
        calls.append(len(jobs))
        out = []
        for j in jobs:
            n = j["prompt"].count("\n[")  # one "[k]" line per quote
            # a whole batch fails (content filter), single quotes work
            out.append(None if n > 1 else TR.Batch(items=[TR.Item(id=1, en="EN " + j["prompt"].split("[1]\n")[1][:3])]))
        return out
    monkeypatch.setattr(TR, "complete_many", fake)
    store = {}
    assert TR.translate(["aaa x", "bbb y", "ccc z"], store, size=3) == 3
    assert calls == [1, 3]
    assert store[TR._key("bbb y")] == "EN bbb"
    assert TR.needs("fi", "q", "q") and TR.needs("fi", "q", "") and not TR.needs("en", "q", "q")
    assert not TR.needs("fi", "q", "query")
