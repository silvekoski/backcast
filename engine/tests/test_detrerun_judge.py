"""Detective judge v2 (Turku finding): the prompt tells the judge that a direct award is a done purchase."""
from datetime import date

import pytest

from backcast.detective.engine import features, judge_job
from tests.test_ws2_detective import KEYS, sig

pytestmark = pytest.mark.pure


def test_judge_v2_shows_direct_award_kind_and_rule():
    pub = date(2026, 5, 8)
    s = sig(1, family="contract_clock", source="ted", kind="direct_award_notice",
            title="Direct award or VEAT notice: Wide-field light microscope", public_date=date(2023, 5, 19))
    t = dict(notice_ref="ted:FI:318596-2026", buyer_name="Turun yliopisto", country="FI", published_at=pub,
             cpv_codes=["38518100"], value_tier="100k-1M", eu_funds=None, title="Suomi – X – Upgrade",
             description="The existing system was purchased following TED 2016/S 120-212960.", documents="")
    job = judge_job(t, dict(KEYS, unit=None), [(s, features(s, KEYS, pub, "other"))])
    assert job["prompt_version"] == "detective_judge.v2"
    assert "contract_clock / ted / direct_award_notice, public 2023-05-19 (1085 days" in job["prompt"]
    assert "A direct award, a VEAT notice or a contract award tells that the buyer already bought" in job["prompt"]
    assert "2016/S 120-212960" in job["prompt"]
