"""ws6 fix: review findings on cards and briefs. Product match rule (R7), playbook scope, tender already out,
price intel basis and scope, contact affiliation and the expected purchase text. No dataset needed."""
from datetime import date, datetime

import pytest

from backcast.adapters import org_mapper
from backcast.adapters.price_advisor import AwardPercentiles
from backcast.desk import run
from backcast.desk.profiles import load_profiles, real_match
from backcast.models import Prediction, Signal, SignalCard

pytestmark = pytest.mark.pure

AS_OF = date(2026, 11, 29)
SUPS = {p.supplier_id: p for p in load_profiles()}


def _pred(text: str, cpv: list[str], pb: str = "pb-x", buyer: str = "FI-1") -> Prediction:
    return Prediction(prediction_id=f"p:{text[:10]}", run_id="r", playbook_id=pb, playbook_version=1, as_of=AS_OF,
                      signal_ids=[], buyer_id=buyer, buyer_name="B", country="FI", expected_purchase=text,
                      cpv_prefixes=cpv, window_start=date(2027, 3, 1), window_end=date(2028, 3, 1), score=0.5)


def _info(served: dict | None = None) -> dict:
    return {"precision": {}, "rule": {}, "served": served or {}}


def test_category_only_match_is_held_low_and_never_sent():
    """Finding 5: 'Ultrasound systems' on a microscopy grant matched only through CPV 33112."""
    cands, _ = run.match_cards([_pred("advanced 3D high-resolution microscopy systems", ["33112"]),
                                _pred("Ecografi, ultrasonografi e apparecchi doppler", ["33112"], buyer="FI-2")],
                               {}, [SUPS["sup-medtech"]], _info(), AS_OF, "2026-W48")
    weak, real = sorted(cands, key=lambda c: c["score"])
    assert weak["held"] and not real_match(weak["reasons"]) and weak["line"].product_class == "ultrasound"
    assert not real["held"] and real_match(real["reasons"])  # a keyword on a 5-digit CPV code is specific
    assert weak["score"] < real["score"] * run.CATEGORY_ONLY_WEIGHT * 1.01
    assert "held in the queue" in run.to_card(weak, {}, _info(), "2026-W48").rule_text
    cards = [run.to_card(c, {}, _info(), "2026-W48") for c in (weak, real)]
    held = cards[0].card_id
    out = run.apply_cap(cards, 20, {held})
    assert [(c.card_id == held, c.status) for c in out] == [(False, "sent"), (True, "queued")]


def test_scoped_playbook_gives_other_suppliers_cards_only_on_a_class_match():
    """Finding 8: a playbook served to sup-instruments made sup-medtech cards from a keyword or CPV."""
    served = _info({"pb-x": ["sup-instruments"]})
    weak = _pred("Suomi – Laakinnalliset laitteet – Infuusiojarjestelma", ["331"])
    weak.signal_ids = ["s1"]  # the quote names MRI: a keyword and a CPV group, no class
    sigs = {"s1": dict(title="Infuusiojarjestelma", quote_en="Infuusiopumppu, MRI-yhteensopiva", product_classes=[],
                       cpv_guess=["33194000"])}
    assert run.match_cards([weak], sigs, [SUPS["sup-medtech"]], served, AS_OF, "2026-W48")[0] == []
    (held,), _ = run.match_cards([weak], sigs, [SUPS["sup-medtech"]], _info(), AS_OF, "2026-W48")  # unscoped
    assert held["held"]
    strong = _pred("Magnetic resonance imaging system 3T", ["33113"])
    assert run.match_cards([strong], {}, [SUPS["sup-medtech"]], served, AS_OF, "2026-W48")[0] == []  # no class
    strong.signal_ids = ["s2"]
    sigs["s2"] = dict(title="MRI", quote_en="3T MRI", product_classes=["imaging_mri"], cpv_guess=["33113000"])
    (c,), _ = run.match_cards([strong], sigs, [SUPS["sup-medtech"]], served, AS_OF, "2026-W48")
    assert c["reasons"][0] == "product class imaging_mri"


def test_real_match_needs_a_class_model_or_two_specific_reasons():
    assert real_match(["product class ultrasound"]) and real_match(["model Azurion"])
    assert real_match(["CPV 33112 ~ 33112 (depth 5)", "keyword ultrasonograf (pl)"])
    assert real_match(["keyword confocal (en)", "spec or use case cell, scan"])
    assert not real_match(["CPV 33112 ~ 33112 (depth 5)"])                              # CPV alone
    assert not real_match(["CPV 331 ~ 331131 (depth 3)", "keyword MRI (en)"])           # keyword on a CPV group
    assert not real_match(["CPV 452 ~ 4521461 (depth 3)", "spec or use case building, service"])


def test_chain_classes_follow_the_hit_matcher_suppress_rule():
    """Instruct-ERIC grants name X-ray diffraction: no X-ray imaging card for the angiography line."""
    p = _pred("cryo-electron microscope and NMR spectrometer upgrades", [])
    p.signal_ids = ["g"]
    sigs = {"g": dict(title="Instruct-ERIC", quote_en="", cpv_guess=[],
                      product_classes=["electron_microscope", "imaging_xray", "xray_diffractometer"])}
    cands, _ = run.match_cards([p], sigs, [SUPS["sup-medtech"]], _info(), AS_OF, "2026-W48")
    assert not any("imaging_xray" in " ".join(c["reasons"]) for c in cands)


def _sig(sid: str, d: date) -> Signal:
    return Signal(signal_id=sid, family="contract_clock", source="ted", url="https://ted.europa.eu/x", public_date=d,
                  date_confidence="high", retrieved_at=datetime(2026, 11, 1), language="it", title="PIN",
                  quote="q", quote_en="q", kind="prior_info_notice", extractor="t")


class _Matcher:
    def __init__(self, hits):
        self.hits = hits

    def match(self, *a, **k):
        return self.hits


def test_tender_already_out_removes_a_card_whose_window_opens_later():
    """Finding 2: the rank 1 CONSIP card (window from 2026-12-01) had its tender out on 2026-09-29."""
    card = SignalCard(card_id="c", supplier_id="s", week="2026-W48", title="t", buyer_id="IT-1", buyer_name="CONSIP",
                      country="IT", expected_purchase="Ecografi", product_line_id="l", product_match_score=0.5,
                      window_start=date(2026, 12, 1), window_end=date(2029, 8, 7), value_tier="unknown",
                      playbook_id="pb-m-pin-names-equipment", rule_text="r", score=1, rank=1, status="queued",
                      signals=[_sig("cc:pin", date(2026, 8, 3))])
    line = SUPS["sup-medtech"].product_lines[0]
    chains = {"cc:pin": [("ted:IT:668138-2026", date(2026, 9, 29), "Ecografi")]}
    why = run.already_published(card, line, _Matcher([]), ["cc:pin"], AS_OF, chains)
    assert why and "ted:IT:668138-2026" in why and "chain" in why
    assert run.already_published(card, line, _Matcher([]), ["cc:pin"], AS_OF, {}) is None
    later = {"cc:pin": [("ted:IT:9", date(2026, 12, 15), "x")]}  # after as_of: never read
    assert run.already_published(card, line, _Matcher([]), ["cc:pin"], AS_OF, later) is None
    hit = dict(verdict="hit", notice_type="competition", notice_ref="ted:IT:668138-2026", tender_id="t1",
               published_at=date(2026, 9, 29), title="Ecografi")
    assert "ted:IT:668138-2026" in run.already_published(card, line, _Matcher([hit]), ["cc:pin"], AS_OF, {})


def _award(buyer, country, title, cpv, value, btype="hospital"):
    return dict(buyer_id=buyer, buyer_name=buyer, country=country, published_at=date(2026, 1, 1), title=title,
                award_companies=["W"], value_eur=value, value_tier="100k-1M", url="https://ted.europa.eu/a",
                cpv_codes=cpv, buyer_type=btype)


def test_price_intel_matches_class_or_cpv_group_and_country_with_a_true_label():
    """Findings 6 and 17: an Italian ultrasound card listed Finnish urology and infusion pump awards."""
    rows = [_award("FI-a", "FI", "Ultraaanilaite", ["33112000"], 100_000),
            _award("FI-b", "FI", "Ultrasound scanner", ["33112000"], 200_000),
            _award("FI-c", "FI", "Ecograf portatil", ["33112000"], 300_000),
            _award("FI-d", "FI", "Infuusioautomaatit", ["33194000"], 900_000),  # same 3-digit CPV, other product
            _award("FI-e", "FI", "Urologian tarvikkeet", ["33141000"], 800_000),
            _award("FI-f", "FI", "Ultrasonics film thickness", ["38000000"], 5_000_000),  # class word, other division
            _award("SE-a", "SE", "Kaiku- ja dopplerlaitteet", ["33112000"], 50_000, "university")]  # CPV group only
    adv = AwardPercentiles(rows)
    fi = adv.advise("ultrasound", ["33112000"], "FI-z", "FI")
    assert {a.buyer for a in fi.past_awards} == {"FI-a", "FI-b", "FI-c"} and fi.p50_eur == 200_000
    assert "title names ultrasound" in fi.note and "buyers in FI" in fi.note
    it = adv.advise("ultrasound", ["33112000"], "IT-1", "IT")  # no IT award, no hospital elsewhere for IT-1
    assert it.past_awards == [] and it.p50_eur is None and it.note.startswith("No past award")
    se = adv.advise("ultrasound", ["33112000"], "SE-z", "SE")
    assert [a.buyer for a in se.past_awards] == ["SE-a"] and "CPV group 33112" in se.note and se.p50_eur is None
    similar = adv.advise("ultrasound", ["33112000"], "IT-1", "IT", buyer_type="hospital")
    assert {a.buyer for a in similar.past_awards} == {"FI-a", "FI-b", "FI-c"} and "hospital buyers" in similar.note


def test_contacts_need_an_affiliation_at_the_buyer(monkeypatch):
    """Finding 24: 'Last author' contacts from PTB Braunschweig and Massachusetts General Hospital."""
    hus = org_mapper._keys(["I2800394112"], ["1567535-0"], ["HUS-yhtymä"])
    ptb = org_mapper._keys(["I999"], names=["Physikalisch-Technische Bundesanstalt"])
    monkeypatch.setattr(org_mapper, "_paper_authors", lambda: {"W1": [
        ("Sippy Kaur", org_mapper._keys(["I2800394112"]), "Helsinki University Hospital"),
        ("L. Büermann", ptb, "Physikalisch-Technische Bundesanstalt")]})
    monkeypatch.setattr(org_mapper, "_research_fi_people", lambda: {"7": [
        ("Ada", "leader", org_mapper._keys(regs=["1567535-0"]), "HUS"), ("Eve", "partner", ptb, "PTB")]})
    paper = dict(source="openalex", url="https://doi.org/1", details_json='{"openalex_id": "W1", "lab_head": "Nobody",'
                 ' "corresponding_authors": ["Sippy Kaur"], "last_author": "L Büermann"}')
    (c,) = org_mapper._names(paper, hus)
    assert c.name == "Sippy Kaur" and "Helsinki University Hospital" in c.role and c.source_url == "https://doi.org/1"
    grant = dict(source="research_fi", url="https://research.fi/7", details_json='{"project_id": 7}')
    assert [x.name for x in org_mapper._names(grant, hus)] == ["Ada"]
    assert org_mapper._names(paper) == [] and org_mapper._names(grant) == []  # unknown buyer: roles only


def test_expected_purchase_is_built_once_and_cut_at_a_word():
    """Finding 7: 'Italia – Ecografi ... serviz Italia – Ecografi ...' and 'Viventis Deep Light-Shee'."""
    title = "Italia – Ecografi, ultrasonografi e apparecchi doppler – Gara a procedura aperta per un Accordo Quadro"
    text = f"Prior information notice: {title[:90]} {title}\nLa procedura riguarda ecotomografi e servizi"
    assert run.purchase_text(text) == f"{title} La procedura riguarda ecotomografi e servizi"
    cut = ("Prior information notice: Viventis Deep Light-Sheet-Mikroskops Viventis Deep Light-Sheet-Mikroskops "
           "Beschaffung des Viventis Deep Light-Shee")
    assert run.purchase_text(cut, cut=True) == "Viventis Deep Light-Sheet-Mikroskops Beschaffung des Viventis Deep…"
    long = run.purchase_text("word " * 50 + "x" * 10, limit=40)
    assert long.endswith("…") and len(long) <= 41 and " ".join(long[:-1].split()) == long[:-1]
    assert run.purchase_text("thin film fabrication devices") == "thin film fabrication devices"
    pin = "Suomi – Lääketieteelliset laitteet ja tuotteet – Tietopyyntö: Piirturipaperit"
    assert run.purchase_text(f"{pin} {pin[:-6]}", cut=True) == pin  # second copy cut inside its last word


def test_dedupe_prefers_a_real_match_over_a_held_one():
    held = dict(key="k", score=0.9, signal_ids=["a"], playbook_id="p1", also=[], held=True)
    real = dict(key="k", score=0.1, signal_ids=["b"], playbook_id="p2", also=[], held=False)
    (best,) = run.dedupe([held, real])
    assert best is real and best["signal_ids"] == ["b", "a"]
