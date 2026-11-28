"""Cheap tier structured extraction from paper snippets (ws3).

Input is only the instrument sentences of the methods section, the acknowledgment text and the
abstract. The LLM returns instruments, grants, the lab head and the research direction. Each
instrument quote is checked against the source text. A quote that is not in the source is
replaced by the closest source sentence, or the instrument is dropped.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel
from rapidfuzz import fuzz

from backcast.llm.client import estimate_usd, load_prompt, render
from backcast.prefilter.filters import match_keywords

PROMPT = "extract_paper_instruments.v2"
TERMS = Path(__file__).resolve().parents[1] / "papers" / "instrument_terms.yaml"

ProductClass = Literal[
    "mass_spectrometer", "electron_microscope", "light_microscope", "confocal_microscope", "micro_ct", "nmr",
    "xray_diffractometer", "chromatography", "sequencer", "flow_cytometer", "spectrometer", "lab_analyzer",
    "cleanroom", "biosafety_cabinet", "fume_hood", "glove_box", "incubator", "ult_freezer", "centrifuge",
    "autoclave", "rf_chamber", "imaging_mri", "imaging_ct", "imaging_xray", "ultrasound", "surgical_robot",
    "endoscopy", "radiotherapy", "lab_diagnostics", "other",
]


class Instrument(BaseModel):
    brand: str | None
    model: str | None
    instrument_class: ProductClass
    facility: str | None
    quote: str


class Grant(BaseModel):
    funder: str
    grant_number: str | None
    program: str | None


class PaperExtract(BaseModel):
    instruments: list[Instrument]
    grants: list[Grant]
    lab_head: str | None
    topic: str
    new_method: str | None
    new_method_class: ProductClass | None
    new_method_quote: str | None


@lru_cache
def terms() -> dict:
    return yaml.safe_load(TERMS.read_text())


@lru_cache
def _brand_rx() -> list[tuple[str, re.Pattern]]:
    # word boundaries: "Illumina" must not match "illumination"
    return [(b, re.compile(r"(?<![a-z0-9])(?:" + "|".join(v) + r")(?![a-z])", re.I)) for b, v in terms()["brands"].items()]


@lru_cache
def _class_rx() -> re.Pattern:
    return re.compile("|".join(t for v in terms()["classes"].values() for t in v), re.I)


def brand_of(text: str | None) -> str | None:
    """Canonical brand named in `text`, or None."""
    for b, rx in _brand_rx():
        if text and rx.search(text):
            return b
    return None


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z(\[])|\n", text or "") if len(s.strip()) > 15]


def instrument_sentences(text: str, max_chars: int = 5000) -> list[str]:
    """Sentences that name a brand and an instrument type (own list or the ws2 list "instruments")."""
    out, n = [], 0
    for s in sentences(text):
        if brand_of(s) and (_class_rx().search(s) or match_keywords(s, "instruments", ["en"])):
            if n + len(s) > max_chars:
                break
            out.append(s)
            n += len(s)
    return out


def build_prompt(title: str, year: int, affiliations: str, methods: list[str], ack: str, abstract: str) -> str:
    tpl, _ = load_prompt(PROMPT)
    return render(tpl, title=title, year=year, affiliations=affiliations[:300],
                  methods="\n".join(f"- {s}" for s in methods[:14])[:3500] or "(none)",
                  ack=(ack or "(none)")[:900], abstract=(abstract or "(none)")[:700])


def job(prompt: str, step: str = "paper_extract") -> dict:
    return dict(tier="cheap", prompt=prompt, prompt_version=PROMPT, workstream="ws3", step=step,
                schema=PaperExtract, max_tokens=3000)  # the cheap model spends 500 to 1,500 reasoning tokens first


def estimate(prompts: list[str]) -> float:
    # measured: the strict JSON schema adds about 2,500 input tokens, reasoning plus JSON is 700 to 2,300 tokens
    return sum(estimate_usd("cheap", len(p) + 9000, 2000) for p in prompts)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def verify_quote(quote: str, source_sentences: list[str]) -> str | None:
    """Return the exact source sentence for a quote, or None when the quote is not in the source."""
    q = _norm(quote)
    if not q:
        return None
    for s in source_sentences:
        if q in _norm(s):
            return s
    best = max(source_sentences, key=lambda s: fuzz.partial_ratio(q, _norm(s)), default=None)
    if best and fuzz.partial_ratio(q, _norm(best)) >= 92:
        return best
    return None


ACCESSORY = re.compile(r"objective|camera|lens|software|\bkit\b|detector|filter|\bcube\b", re.I)


def clean_model(model: str | None) -> str | None:
    """None for parts that are not an instrument model (objective, camera, software)."""
    return None if not model or ACCESSORY.search(model) else model.strip()


def model_key(model: str | None) -> str:
    """Model name for grouping: 'Eclipse Ti2-E' -> 'ti2e', 'Zeiss LSM 880' -> 'lsm880'."""
    m = re.sub(r"\b(eclipse|series|system|microscope|inverted|upright|confocal|scanner|imaging|spinning dis[ck]|"
               r"zeiss|carl|nikon|leica|olympus|thermo|fisher|scientific|bruker|tcs)\b", "", (model or "").lower())
    return re.sub(r"[^a-z0-9]", "", m)
