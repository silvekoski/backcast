import pytest

pytestmark = pytest.mark.pure


def test_help_prints_usage_and_spends_nothing(monkeypatch, capsys):
    from backcast.extract import translate
    monkeypatch.setattr(translate, "complete_many", lambda *a, **k: pytest.fail("help must not call the LLM"), raising=False)
    translate.main(["--help"])
    assert capsys.readouterr().out.strip()
