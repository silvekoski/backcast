import pytest

from backcast.config import path
from backcast.connectors.documents import get_text, search

pytestmark = [pytest.mark.needs_data,
              pytest.mark.skipif(not path("hf_documents").exists(), reason="dataset not downloaded")]


def test_search_snippet_and_page():
    hits = search(["mass spectrometer"], limit=3)
    assert hits
    h = hits[0]
    assert "mass spectrometer" in h["snippet"].lower()
    assert h["page"] is None or h["page"] >= 1
    assert "mass spectrometer" in get_text(h["document_id"]).lower()
    scoped = search("mass spectrometer", notice_refs=[h["notice_ref"]], limit=10)
    assert scoped and all(x["notice_ref"] == h["notice_ref"] for x in scoped)
