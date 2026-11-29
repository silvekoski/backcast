"""Cheap tier extraction for shortlisted funding decisions (research.fi, CORDIS). Runs only after the prefilter."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel

from backcast.desk.profiles import product_classes
from backcast.llm.client import complete_many, estimate_usd, load_prompt, render

PROMPT = "extract_grant.v1"
CPV_PROMPT = "grant_cpv.v1"
MAX_DESC = 2500
OUT_TOKENS = 350


class GrantExtract(BaseModel):
    funding_type: Literal["research_infrastructure", "equipment", "project", "other"]
    purchase_likely: bool
    instruments_named: list[str]
    product_classes: list[str]
    expected_purchase: str
    cpv_guess: list[str]
    org_unit: str
    quote_en: str


class CpvGuess(BaseModel):
    cpv_guess: list[str]


def _class_cpv() -> dict[str, str]:
    """Product class -> 8-digit CPV, from the longest prefix in cascade.room_map.CPV_CLASS."""
    from backcast.cascade.room_map import CPV_CLASS
    out: dict[str, str] = {}
    for p in sorted(CPV_CLASS, key=len, reverse=True):
        if CPV_CLASS[p] != "other":
            out.setdefault(CPV_CLASS[p], p.ljust(8, "0"))
    return out


def prompt_for(g: dict, prompt: str = PROMPT) -> str:
    """g: funder, funding_type_src, call, amount_eur, org, title, description, quote (to translate or None)."""
    tmpl, _ = load_prompt(prompt)
    return render(tmpl, source=g.get("source", ""), funder=g.get("funder", ""),
                  funding_type_src=g.get("funding_type_src", ""), call=g.get("call", ""),
                  amount=g.get("amount_eur") or "unknown", org=g.get("org", ""), title=g.get("title", ""),
                  description=(g.get("description") or "")[:MAX_DESC], classes=", ".join(sorted(product_classes())),
                  quote=g.get("quote") or "(already translated, return empty string)")


def estimate(inputs: list[dict], prompt: str = PROMPT) -> float:
    return sum(estimate_usd("cheap", len(prompt_for(g, prompt)), OUT_TOKENS) for g in inputs)


def clean(ex: GrantExtract) -> GrantExtract:
    vocab = product_classes()
    ex.product_classes = sorted({c for c in ex.product_classes if c in vocab})
    ex.cpv_guess = [c for c in (re.sub(r"\D", "", x)[:8] for x in ex.cpv_guess) if len(c) == 8][:3]
    return ex


def extract(inputs: list[dict], prompt: str = PROMPT, workstream: str = "ws2", step: str = "grant_extract") -> dict:
    """{input["id"]: GrantExtract} for every input the LLM answered."""
    _, version = load_prompt(prompt)
    jobs = [dict(tier="cheap", prompt=prompt_for(g, prompt), prompt_version=version, workstream=workstream,
                 step=step, schema=GrantExtract, max_tokens=800) for g in inputs]
    res = complete_many(jobs)
    out = {g["id"]: clean(x) for g, x in zip(inputs, res) if x is not None}
    fill(out, workstream)
    return out


def fill(extracts: dict, workstream: str = "ws2") -> list:
    """Every grant that names equipment gets expected_purchase, product_classes and cpv_guess.
    Rules first (instrument names, class -> CPV), the cheap tier only for a CPV that no rule gives. Returns those keys."""
    from backcast.detective.engine import classes_of
    vocab, class_cpv, need = product_classes(), _class_cpv(), []
    for key, ex in extracts.items():
        names = [x.strip() for x in ex.instruments_named if x.strip()]
        if not ex.purchase_likely or not (names or ex.expected_purchase.strip()):
            continue
        ex.expected_purchase = ex.expected_purchase.strip() or ", ".join(names[:3])
        cls = (set(ex.product_classes) | (classes_of("; ".join(names + [ex.expected_purchase])) & vocab)) - {"other"}
        ex.product_classes = sorted(cls) or ["other"]
        ex.cpv_guess = ex.cpv_guess or [class_cpv[c] for c in ex.product_classes if c in class_cpv][:3]
        if not ex.cpv_guess:
            need.append(key)
    tmpl, version = load_prompt(CPV_PROMPT)
    jobs = [dict(tier="cheap", prompt=render(tmpl, purchase=extracts[k].expected_purchase,
                                             items="; ".join(extracts[k].instruments_named)),
                 prompt_version=version, workstream=workstream, step="grant_cpv", schema=CpvGuess, max_tokens=600)
            for k in need]
    for k, res in zip(need, complete_many(jobs) if jobs else []):
        if res is not None:
            extracts[k].cpv_guess = [c for c in (re.sub(r"\D", "", x)[:8] for x in res.cpv_guess) if len(c) == 8][:3]
    return need
