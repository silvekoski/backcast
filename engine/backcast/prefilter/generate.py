"""One-time generation of the multilingual keyword lists (cheap tier). Run once, then review by hand.

uv run python -m backcast.prefilter.generate [--dry-run] [--langs fi,sv]
After this, the prefilter makes no LLM calls.
"""
from __future__ import annotations

import sys

import yaml
from pydantic import BaseModel

from backcast.llm.client import complete_many, estimate_usd, load_prompt, render
from backcast.prefilter.filters import KEYWORD_DIR, LANGUAGES, LISTS


class KeywordLists(BaseModel):
    instruments: list[str]
    lab_equipment: list[str]
    lab_construction: list[str]
    medical_devices: list[str]
    construction_project: list[str]
    equipment_procured_separately: list[str]
    contract_termination: list[str]
    purchase_decision: list[str]
    research_infrastructure: list[str]


assert list(KeywordLists.model_fields) == LISTS


def main(argv: list[str]) -> None:
    langs = LANGUAGES
    if "--langs" in argv:
        langs = {k: LANGUAGES[k] for k in argv[argv.index("--langs") + 1].split(",")}
    tmpl, version = load_prompt("keywords_generate.v1")
    jobs = [dict(tier="cheap", prompt=render(tmpl, lang=code, language_name=name), prompt_version=version,
                 workstream="ws2", step=f"keywords:{code}", schema=KeywordLists, max_tokens=8000)
            for code, name in langs.items()]
    est = sum(estimate_usd("cheap", len(j["prompt"]), 2500) for j in jobs)
    print(f"{len(jobs)} languages, estimated USD {est:.3f}")
    if "--dry-run" in argv:
        return
    for (code, _), res in zip(langs.items(), complete_many(jobs)):
        if res is None:
            print(f"{code}: failed")
            continue
        data = {k: sorted({t.strip().lower() for t in v if t.strip()}) for k, v in res.model_dump().items()}
        (KEYWORD_DIR / f"{code}.yaml").write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False))
        print(f"{code}: {sum(map(len, data.values()))} terms")


if __name__ == "__main__":
    main(sys.argv[1:])
