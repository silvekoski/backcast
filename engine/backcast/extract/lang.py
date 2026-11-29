"""Tiny language guess for fi / sv / en record text. Sources such as research.fi put text in the wrong field."""
from __future__ import annotations

import re

STOP = {
    "fi": set("ja että sekä myös joka jotka jonka tai kuin tämä tässä ei se sen niiden ovat ole olla voidaan mukaan "
              "kanssa eri uusia uuden osana tutkimus tutkimuksen hankkeen hankkeessa avulla lisäksi".split()),
    "sv": set("och är att som för med av till den det de ett på om inom samt också kan har vid från eller".split()),
    "en": set("the and of to in is are for with this that by as be will an from which or its at research "
               "infrastructure national new facility development".split()),
}
FI_END = re.compile(r"\w(?:nen|ssa|ssä|sta|stä|lla|llä|iden|uksen|isen|oiden|jen|ten|ksi|aan|ään)$")
FI_VV = re.compile(r"aa|ii|uu|yy|ää|öö")


def guess(text: str | None) -> str | None:
    """'fi', 'sv', 'en' or None when the text gives no clue (for example an acronym)."""
    words = re.findall(r"[a-zåäö]+", re.sub(r"https?://\S+", " ", text or "").lower())
    score = {k: sum(w in v for w in words) for k, v in STOP.items()}
    score["fi"] += sum(0.5 * bool(FI_END.search(w)) + 0.3 * bool(FI_VV.search(w)) + 0.2 * (w.count("ä") + w.count("ö"))
                      for w in words)
    score["sv"] += sum(w.count("å") for w in words)
    best = max(score, key=score.get)
    return best if score[best] >= 1 else None
