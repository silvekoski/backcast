"""Deterministic prefilter: multilingual keyword lists, buyer type and CPV prefix filters. No LLM calls.

Keyword lists live in prefilter/keywords/<lang>.yaml (list name -> terms). A term matches a word that
starts with it (stems catch inflections). In compound-word languages a term of 7 or more letters also
matches inside a word (German "reinraum" inside "isoreinraumlabor").
Text and terms are compared ASCII-folded and lower case.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import yaml
from unidecode import unidecode

KEYWORD_DIR = Path(__file__).parent / "keywords"

# dataset language codes (notices.language). "no" is Norwegian Bokmal; "nb" is accepted as an alias.
LANGUAGES = {
    "fi": "Finnish", "sv": "Swedish", "no": "Norwegian (Bokmal)", "da": "Danish", "de": "German",
    "fr": "French", "es": "Spanish", "it": "Italian", "pl": "Polish", "pt": "Portuguese", "nl": "Dutch",
    "el": "Greek", "ro": "Romanian", "cs": "Czech", "hu": "Hungarian", "et": "Estonian", "lv": "Latvian",
    "lt": "Lithuanian", "hr": "Croatian", "sl": "Slovenian", "sk": "Slovak", "bg": "Bulgarian",
    "en": "English", "is": "Icelandic",
}
ALIASES = {"nb": "no", "nn": "no", "ga": "en", "mt": "en"}
LISTS = ["instruments", "lab_equipment", "lab_construction", "medical_devices", "construction_project",
         "equipment_procured_separately", "contract_termination", "purchase_decision", "research_infrastructure"]
COMPOUND_LANGS = {"de", "nl", "sv", "da", "no", "fi", "et", "hu", "is"}

# buyer types that each signal family cares about (buyers.buyer_type)
FAMILY_BUYER_TYPES = {
    "papers_grants": {"university", "research_institute", "hospital"},
    "permits_construction": {"university", "research_institute", "hospital", "municipality", "region"},
    "minutes": {"university", "research_institute", "hospital", "municipality", "region"},
    "contract_clock": None,  # every buyer type
}

# CPV prefixes per keyword list (notices.cpv_codes, 8-digit strings)
CPV_PREFIXES = {
    "instruments": ["3843", "3851", "3852", "3854", "3855", "3857", "3858", "3890", "4252"],
    "lab_equipment": ["3800", "3843", "3895", "3911", "3918", "4251", "4299"],
    "lab_construction": ["45214", "45215", "4521", "4545", "71"],
    "medical_devices": ["331", "3315", "3316", "3318", "3319", "3896"],
    "construction_project": ["45", "71"],
}


def fold(text: str) -> str:
    return unidecode(text or "").lower()


def _lang(code: str) -> str:
    return ALIASES.get(code, code)


@lru_cache
def load_lists(lang: str) -> dict[str, list[str]]:
    p = KEYWORD_DIR / f"{_lang(lang)}.yaml"
    return yaml.safe_load(p.read_text()) or {} if p.exists() else {}


def _pattern(term: str) -> str:
    # words of a multi-word term may carry endings ("uuden laboratoriorakennuksen")
    return r"\w*[\s\-]+".join(re.escape(w) for w in fold(term).split())


@lru_cache
def _regex(list_name: str, langs: tuple[str, ...]) -> tuple[re.Pattern | None, list[tuple[str, re.Pattern]]]:
    """One combined regex for fast rejection, plus one regex per term to name the hits."""
    seen: dict[str, tuple[str, str]] = {}  # folded term -> (original, pattern)
    for lang in langs:
        for t in load_lists(lang).get(list_name, []):
            f = fold(t).strip()
            if len(f) < 3 or f in seen:
                continue
            inner = _lang(lang) in COMPOUND_LANGS and len(f) >= 7 and " " not in f
            seen[f] = (t, re.escape(f) if inner else r"(?<![a-z0-9])" + _pattern(f))
    if not seen:
        return None, []
    pats = [p for _, p in sorted(seen.values(), key=lambda x: -len(x[1]))]
    return re.compile("|".join(pats)), [(o, re.compile(p)) for o, p in seen.values()]


def match_keywords(text: str, list_name: str, langs: list[str] | None = None) -> list[str]:
    """Terms of `list_name` found in `text`. `langs` None means every language file."""
    if list_name not in LISTS:
        raise KeyError(f"unknown keyword list {list_name!r}")
    use = tuple(sorted({_lang(x) for x in langs})) if langs else tuple(sorted(LANGUAGES))
    rx, terms = _regex(list_name, use)
    t = fold(text)
    if rx is None or not rx.search(t):
        return []
    return sorted({o for o, r in terms if r.search(t)})


def match_any(text: str, list_names: list[str], langs: list[str] | None = None) -> dict[str, list[str]]:
    """{list_name: terms} for every list with at least one hit."""
    out = {n: match_keywords(text, n, langs) for n in list_names}
    return {k: v for k, v in out.items() if v}


def buyer_type_ok(buyer_type: str | None, family: str) -> bool:
    allowed = FAMILY_BUYER_TYPES.get(family)
    return allowed is None or buyer_type in allowed


def cpv_match(cpv_codes: list[str] | None, prefixes: list[str] | str) -> list[str]:
    """CPV codes that start with one of the prefixes. `prefixes` may be a CPV_PREFIXES key."""
    pre = CPV_PREFIXES[prefixes] if isinstance(prefixes, str) else prefixes
    return [c for c in cpv_codes or [] if any(str(c).startswith(p) for p in pre)]
