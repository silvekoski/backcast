"""ws10: the video script binds every number from the export files (video/vo/bind.py)."""
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "video" / "vo"))
import bind  # noqa: E402

BEATS = json.loads((ROOT / "video" / "beats.json").read_text())


def files():
    cases = [yaml.safe_load((ROOT / "cases" / f"{c}.yaml").read_text()) for c in ("noodi", "turku-microscope")]
    backtest = json.loads((ROOT / "ui" / "dev-fixtures" / "data" / "backtest.json").read_text())
    return {"cases": cases, "backtest": backtest, "config": yaml.safe_load((ROOT / "config.yaml").read_text())}


def test_spoken_forms():
    assert bind.year_words(2016) == "twenty sixteen"
    assert bind.year_words(2024) == "twenty twenty-four"
    assert bind.year_words(2030) == "twenty thirty"
    assert bind.say(0.33, "pct") == "33 percent"
    assert bind.say(0.14, "usd") == "14 cents"
    assert bind.say(2.4, "usd") == "$2.40"
    assert bind.say(1234.0, "int") == "1,234"
    assert bind.say("2024-05-07", "month_year") == "May twenty twenty-four"


def test_case_values_from_the_case_files():
    rows, missing, _ = bind.bind(BEATS, files())
    assert not missing, missing
    text = {r["id"]: r.get("text", "") for r in rows}
    assert "May twenty twenty-four" in text["s11"] and "22 months" in text["s11"]
    assert "May twenty twenty-six" in text["s01"]
    assert "about 10 years" in text["s02"]
    assert not any("{{" in t for t in text.values())


def test_missing_file_stays_a_placeholder_and_strict_needs_frozen():
    rows, missing, confirm = bind.bind(BEATS, {"cases": None, "backtest": None, "config": None})
    assert "hits" in missing and "{{hits}}" in next(r["text"] for r in rows if r["id"] == "s14")
    assert "call_to_start_days" in confirm
    assert BEATS["frozen"] is False  # the voice step refuses the script until the Deft pass


def test_sfx_words_are_in_the_bound_text():
    rows, _, _ = bind.bind(BEATS, files())
    norm = lambda w: "".join(ch for ch in w.lower() if ch.isalnum() or ch == "_")
    for r in rows:
        words = {norm(w) for w in r.get("text", "").split()}
        for c in r.get("sfx", []):
            if "word" in c:
                assert norm(c["word"]) in words, (r["id"], c["word"])
