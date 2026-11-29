"""ws4 playbook runtime: expression language, conditions, compile step, firing and window math. No dataset."""
from datetime import date

import pytest

from backcast.factory import runtime as R
from backcast.models import Condition, Playbook

pytestmark = pytest.mark.pure


def sig(**kw):
    s = dict(signal_id="s1", family="papers_grants", source="research_fi", kind="infrastructure_grant",
             public_date=date(2026, 1, 10), date_confidence="high", title="Grant for a confocal microscope",
             quote="We will buy a confocal microscope.", quote_en="We will buy a confocal microscope.",
             buyer_id="FI-1", buyer_name="Tampere University", country="FI", cpv_guess=["38515200"],
             value_tier="1M-10M", expected_purchase="confocal_microscope", details={"funding_type": "equipment",
             "instruments_named": ["confocal microscope"], "contract_end": "2026-12-31"})
    s.update(kw)
    return s


def ctx(**kw):
    return R.context(sig(**kw), {"buyer_id": "FI-1", "buyer_type": "university", "country": "FI"},
                     {"has_prior_tender_same_cpv": True})


def pb(**kw):
    d = dict(id="pb-test", version=1, status="candidate", origin="human", name="t", fields={},
             trigger={"family": "papers_grants", "kinds": ["infrastructure_grant"], "sources": ["research_fi"],
                      "rules": {"all": [{"field": "details.funding_type", "op": "in", "value": ["equipment"]}]}},
             link={"buyer_from": "signal.buyer_id", "expected_purchase_from": "signal.expected_purchase"},
             window={"min_days": 30, "max_days": 400, "typical_days": 200}, score={"base": 0.5, "add": []})
    d.update(kw)
    return d


# --------------------------------------------------------------------------- expressions

@pytest.mark.parametrize("bad", ["__import__('os')", "len(text)", "details['x']", "lambda: 1", "text.lower()",
                                 "[x for x in text]", "a if b else c", "1 + 2", "signal.title[0]"])
def test_expression_whitelist_rejects(bad):
    with pytest.raises((ValueError, SyntaxError)):
        R.parse_expr(bad)


def test_expression_eval():
    c = ctx()
    assert R.eval_expr("value_tier in ['1M-10M', '>10M'] and buyer.buyer_type == 'university'", c) is True
    assert R.eval_expr("buyer.has_prior_tender_same_cpv", c) is True
    assert R.eval_expr("details.missing", c) is None
    assert R.eval_expr("details.missing > 3", c) is False  # None compares as false, no crash
    assert R.eval_expr("not details.missing", c) is True
    assert R.eval_expr("details.missing or signal.buyer_name", c) == "Tampere University"
    assert R.eval_expr("'fixed text'", c) == "fixed text"
    assert R.eval_expr("funding_type == 'equipment'", c) is True  # bare name falls back to details


def test_conditions():
    c = ctx()
    ok = lambda f, op, v=None: R.check(Condition(field=f, op=op, value=v), c)  # noqa: E731
    assert ok("details.funding_type", "in", ["equipment"]) and ok("details.funding_type", "not_in", ["x"])
    assert ok("signal.cpv_guess", "in", ["38515200"])  # list field: any item
    assert ok("signal.country", "eq", "FI") and ok("signal.country", "neq", "SE")
    assert ok("buyer.buyer_type", "eq", "university")
    assert ok("signal.public_date", "gte", "2026-01-01") and not ok("signal.public_date", "lte", "2025-12-31")
    assert ok("text", "contains_any", ["CONFOCAL"]) and ok("details.instruments_named", "contains_any",
                                                            ["confocal microscope"])
    assert ok("text", "keyword_list", "instruments")
    assert ok("text", "regex", r"confocal\s+micro") and not ok("text", "regex", "electron")
    assert ok("details.instruments_named", "exists") and not ok("details.missing", "exists")
    assert ok("details.missing", "not_in", ["a"]) and not ok("details.missing", "in", ["a"])


# --------------------------------------------------------------------------- compile

def test_compile_accepts_valid_and_short_condition_form():
    raw = pb(trigger={"family": "papers_grants", "kinds": [], "sources": [],
                      "rules": {"all": [{"field": "details.funding_type", "in": ["equipment"]}]}})
    assert R.compile_playbook(raw) == []


@pytest.mark.parametrize("change,needle", [
    ({"trigger": {"family": "papers_grants", "rules": {"all": [{"field": "foo.bar", "op": "exists"}]}}},
     "unknown field"),
    ({"trigger": {"family": "papers_grants", "rules": {"all": [{"field": "text", "op": "like", "value": "x"}]}}},
     "schema"),
    ({"trigger": {"family": "papers_grants", "rules": {"all": [{"field": "text", "op": "keyword_list",
                                                                "value": "nope"}]}}}, "unknown keyword list"),
    ({"trigger": {"family": "papers_grants", "rules": {"all": [{"field": "text", "op": "in", "value": []}]}}},
     "non-empty list"),
    ({"trigger": {"family": "papers_grants", "rules": {"all": [{"field": "text", "op": "regex", "value": "("}]}}},
     "bad regex"),
    ({"trigger": {"family": "papers_grants", "rules": {}}}, "empty rule group"),
    ({"score": {"base": 0.5, "add": [{"when": "len(text) > 3", "value": 0.1}]}}, "not allowed"),
    ({"score": {"base": 0.5, "add": [{"when": "signal.nope == 1", "value": 0.1}]}}, "unknown signal field"),
    ({"llm_steps": [{"id": "x", "tier": "cheap", "prompt": "prompts/missing.v9.md", "output_schema": "Nope"}]},
     "not found"),
    ({"window": {"min_days": 400, "max_days": 30, "typical_days": 200}}, "window"),
    ({"link": {"buyer_from": "signal.buyer_id", "expected_purchase_from": "extract.instrument"}}, "extract"),
    ({"id": "Bad Id"}, "id"),
    ({"expected_cpv_prefixes": ["38x"]}, "CPV prefix"),
])
def test_compile_rejects(change, needle):
    errs = R.compile_playbook(pb(**change))
    assert errs and any(needle in e for e in errs), errs


def test_compile_with_catalog_checks_sources_kinds_and_details_keys():
    cat = R.Catalog(triples={("papers_grants", "research_fi", "infrastructure_grant")},
                    details_keys={"infrastructure_grant": {"funding_type"}})
    assert R.compile_playbook(pb(), cat) == []
    bad = pb(trigger={"family": "papers_grants", "kinds": ["tweet"], "sources": ["twitter"],
                      "rules": {"all": [{"field": "details.nope", "op": "exists"}]}})
    errs = R.compile_playbook(bad, cat)
    assert any("sources" in e for e in errs) and any("kinds" in e for e in errs) and \
        any("details key" in e for e in errs)
    errs = R.compile_playbook(pb(origin="proposed", trigger={"family": "papers_grants", "rules": {
        "all": [{"field": "details.funding_type", "op": "exists"}]}}), cat)
    assert any("must name its sources and kinds" in e for e in errs)


def test_seed_playbooks_compile():
    files = R.playbook_files(("live", "candidate", "retired"))
    assert files
    for f in files:
        assert R.compile_playbook(R.load_raw(f)) == [], f.name


# --------------------------------------------------------------------------- firing and window math

def test_trigger_and_window_never_start_before_as_of():
    p = Playbook.model_validate(pb())
    c = ctx()
    assert R.trigger_passes(p, c)
    early = R.fire(p, c, date(2026, 1, 12))
    assert early["window_start"] == date(2026, 2, 9) and early["window_end"] == date(2027, 2, 14)
    late = R.fire(p, ctx(), date(2026, 6, 1))
    assert late["window_start"] == date(2026, 6, 1)  # clipped to as_of
    assert R.fire(p, ctx(), date(2027, 3, 1)) is None  # window closed before as_of
    assert early["expected_purchase"] == "confocal microscope"  # class name becomes words


def test_anchor_from_allows_negative_offsets():
    raw = pb(window={"min_days": -365, "max_days": -91, "typical_days": -180, "anchor_from": "details.contract_end"})
    assert R.compile_playbook(raw) == []
    p = Playbook.model_validate(raw)
    out = R.fire(p, ctx(), date(2026, 1, 12), raw)
    assert out["window_start"] == date(2026, 1, 12) and out["window_end"] == date(2026, 10, 1)
    assert R.compile_playbook(pb(window={"min_days": -10, "max_days": 30, "typical_days": 0})) != []


def test_score_is_clipped_and_buyer_type_filters():
    p = Playbook.model_validate(pb(score={"base": 0.9, "add": [{"when": "True", "value": 0.5}]}))
    assert R.fire(p, ctx(), date(2026, 1, 12))["score"] == 1.0
    p = Playbook.model_validate(pb(score={"base": 0.1, "add": [{"when": "True", "value": -0.5}]}))
    assert R.fire(p, ctx(), date(2026, 1, 12))["score"] == 0.0
    p = Playbook.model_validate(pb(fields={"buyer_types": ["hospital"]}))
    assert R.fire(p, ctx(), date(2026, 1, 12)) is None


def test_trigger_filters_family_kind_source_country():
    p = Playbook.model_validate(pb(countries=["SE"]))
    assert not R.trigger_passes(p, ctx())
    p = Playbook.model_validate(pb())
    assert not R.trigger_passes(p, ctx(kind="eu_project"))
    assert not R.trigger_passes(p, ctx(source="cordis"))
    assert not R.trigger_passes(p, ctx(family="minutes"))
