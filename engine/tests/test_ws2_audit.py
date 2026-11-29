"""ws2 truthfulness audit (extract/audit.py)."""
from datetime import date, datetime

import pytest

from backcast.db.store import table_path
from backcast.extract import audit


@pytest.mark.pure
def test_date_rules():
    sig = {"source": "research_fi", "public_date": date(2022, 12, 13), "date_confidence": "high",
           "retrieved_at": datetime(2026, 11, 29), "details_json": "{}"}
    assert audit.date_ok(sig, {"fundingApprovalDate": "2022-12-13"}, "")[0]
    assert not audit.date_ok(sig, {"fundingApprovalDate": "2023-01-02"}, "")[0]
    press = {**sig, "source": "press", "public_date": date(2025, 3, 4)}
    assert audit.date_ok(press, {}, "Text Published on 4.3.2025 more")[0]
    assert not audit.date_ok(press, {}, "Published on 5.3.2025")[0]
    assert audit.norm(" a\n\tb  ") == "a b"


@pytest.mark.skipif(not table_path("signals", "minutes").exists(), reason="ws2 signals not built")
def test_sample_quotes_and_dates_trace_to_raw_cache():
    res = audit.run(n=40, seed=7, net=False)
    for src, r in res.items():
        assert not {"no_raw_source", "quote_not_in_source", "public_date"} & set(r["problems"]), (src, r["examples"])
        assert r["problems"].get("quote_language", 0) <= 2, (src, r["examples"])  # proper names fool the guesser
