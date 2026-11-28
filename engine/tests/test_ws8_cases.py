"""Golden test for the deep cases (spec 9, 11 rule 1): every event has a source, every verified quote is real."""
import os

import pytest

from backcast.cases import CASE_IDS, golden_expectations, load_case, quote_found, raw_path
from backcast.config import path

CASES = [load_case(c) for c in CASE_IDS]
EVENTS = [(c.case_id, i, e) for c in CASES for i, e in enumerate(c.events)]


def test_all_cases_present():
    assert sorted(p.stem for p in path("cases").glob("*.yaml")) == sorted(CASE_IDS)


@pytest.mark.parametrize("case_id,i,ev", EVENTS, ids=[f"{c}-{i}" for c, i, _ in EVENTS])
def test_event_has_url_and_quote(case_id, i, ev):
    assert ev.url.startswith("https://") and ev.quote and ev.source


@pytest.mark.parametrize("case_id,i,ev", [x for x in EVENTS if x[2].verified], ids=lambda x: str(x))
def test_verified_quote_in_raw_fetch(case_id, i, ev):
    if os.environ.get("CI"):  # data/ is gitignored, so CI has no raw cache and no dataset
        pytest.skip("raw cache not in CI")
    if ev.source != "hf" and not raw_path(ev.source, ev.url).exists():
        pytest.fail(f"no cached fetch for {ev.url} (run the case fetch again)")
    assert quote_found(ev), f"quote not in fetched page: {ev.url}"


def test_golden_expectations():
    noodi = golden_expectations("noodi")
    assert any(ref == "ted:FI:448371-2026" and kind == "tender" for _, kind, ref in noodi)
    assert not any("514087" in ref or "512824" in ref for _, _, ref in noodi)  # SEM and micro-CT are not Noodi
    assert len([1 for _, kind, _ in golden_expectations("fi-roadmap") if kind == "grant"]) == 22


def test_fake_quote_fails():
    ev = load_case("noodi").events[0].model_copy(update={"quote": "Noodi will be built on the Moon."})
    if raw_path(ev.source, ev.url).exists():
        assert not quote_found(ev)
