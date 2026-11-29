"""Supplier profiles: load and validate suppliers/*.yaml, and match a prediction to a product line (R7, K6).

product_match is deterministic. Weights: product class 0.5 > specific CPV 0.2 > keyword 0.15,
plus spec or use-case evidence 0.1 (a model name, or two spec words, on top of another match) and department
fit 0.05. A department the line does not serve
multiplies the score by 0.75. A CPV match at division level only (for example 38000000) adds 0.04,
so a category-only match stays far below a product-class match.

Drafting: `uv run python -m backcast.desk.profiles draft <supplier_id> <company> <url>...` reads public
pages with connectors/http.py and asks the cheap tier for a draft. A person reviews the draft and writes
the YAML by hand.
"""
from __future__ import annotations

import json
import re
import sys
from functools import lru_cache
from pathlib import Path

import yaml
from bs4 import BeautifulSoup
from pydantic import BaseModel

from backcast.config import ROOT, path
from backcast.models import ProductLine, SupplierProfile

W_CLASS, W_KEYWORD, W_SPEC, W_DEPT, DEPT_MISS = 0.5, 0.15, 0.1, 0.05, 0.75
CPV_DEPTH_SCORE = {2: 0.04, 3: 0.1, 4: 0.15}  # depth 5+ scores 0.2
_STOP = {"with", "and", "for", "the", "from", "system", "systems", "laboratory", "research", "imaging", "high",
         # generic words that made spec evidence for kindergarten works and glassware (review finding 5)
         "work", "works", "supply", "materials", "energy", "service", "services", "building", "buildings", "school"}


@lru_cache
def product_classes() -> frozenset[str]:
    """The vocabulary from docs/PLAYBOOK_SPEC.md, section 'Product classes'."""
    text = (ROOT / "docs" / "PLAYBOOK_SPEC.md").read_text()
    section = text.split("## Product classes", 1)[1].split("\n## ", 1)[0]
    return frozenset(re.findall(r"`([a-z0-9_]+)`", section))


def validate(profile: SupplierProfile, filename: str | None = None) -> SupplierProfile:
    if filename and Path(filename).stem != profile.supplier_id:
        raise ValueError(f"{filename}: supplier_id {profile.supplier_id} does not match the file name")
    ids = [pl.line_id for pl in profile.product_lines]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{profile.supplier_id}: duplicate line_id")
    bad = [pl.product_class for pl in profile.product_lines if pl.product_class not in product_classes()]
    if bad:
        raise ValueError(f"{profile.supplier_id}: product classes not in docs/PLAYBOOK_SPEC.md: {bad}")
    return profile


def load_profile(file: Path) -> SupplierProfile:
    return validate(SupplierProfile.model_validate(yaml.safe_load(file.read_text())), file.name)


def load_profiles(folder: Path | None = None) -> list[SupplierProfile]:
    return [load_profile(f) for f in sorted((folder or path("suppliers")).glob("*.yaml"))]


# --------------------------------------------------------------------------- matching

def _cpv(code: str) -> str:
    """Significant prefix: '38511000' -> '38511', '3851' -> '3851'. Drops the check digit."""
    digits = re.sub(r"\D", "", code.split("-")[0])[:8]
    return digits.rstrip("0") if len(digits) == 8 else digits


def _cpv_depth(signal_cpvs: list[str], line_cpvs: list[str]) -> tuple[int, str]:
    best, why = 0, ""
    for s in filter(None, map(_cpv, signal_cpvs)):
        for c in filter(None, map(_cpv, line_cpvs)):
            if s.startswith(c) or c.startswith(s):
                d = len(c) if s.startswith(c) else min(len(s), 3)  # a broader signal code is a category match only
                if d > best:
                    best, why = d, f"{s} ~ {c}"
    return best, why


def _hits(text: str, terms: list[str]) -> list[str]:
    """Substring match keeps compound words (pyyhkäisyelektronimikroskooppi). Short acronyms (SEM, MRT) need word bounds."""
    return [t for t in terms if t and (re.search(rf"(?<!\w){re.escape(t.casefold())}(?!\w)", text)
                                       if len(t) <= 4 else t.casefold() in text)]


def score_line(line: ProductLine, text: str, cpv_prefixes: list[str], classes: list[str],
               department: str | None) -> tuple[float, list[str]]:
    text = (text or "").casefold()
    score, reasons = 0.0, []
    if line.product_class != "other" and line.product_class in classes:
        score += W_CLASS
        reasons.append(f"product class {line.product_class}")
    depth, why = _cpv_depth(cpv_prefixes, line.cpv_codes)
    if depth >= 2:
        score += CPV_DEPTH_SCORE.get(depth, 0.2)
        reasons.append(f"CPV {why} (depth {depth}{', category only' if depth == 2 else ''})")
    kw = [f"{t} ({lang})" for lang, terms in sorted(line.keywords.items()) for t in _hits(text, terms)]
    if kw:
        score += W_KEYWORD
        reasons.append("keyword " + ", ".join(kw[:3]))
    models = _hits(text, line.models) if score > 0 else []
    words = {w for p in line.key_specs + line.use_cases for w in re.findall(r"[a-z0-9-]{4,}", p.casefold())} - _STOP
    spec = sorted(w for w in words if re.search(rf"\b{re.escape(w)}", text)) if score > 0 and not models else []
    if score > 0 and (models or len(spec) >= 2):  # specs refine a match, they never start one
        score += W_SPEC
        reasons.append("model " + ", ".join(models[:2]) if models else "spec or use case " + ", ".join(spec[:3]))
    if department and line.departments and score > 0:
        dep = department.casefold()
        if any(d.casefold() in dep or dep in d.casefold() for d in line.departments):
            score += W_DEPT
            reasons.append(f"department {department} served")
        else:
            score *= DEPT_MISS
            reasons.append(f"department {department} not served (x{DEPT_MISS})")
    return round(min(score, 1.0), 4), reasons


def real_match(reasons: list[str]) -> bool:
    """R7: a product class or a model name, or product words (keyword, spec or use case) backed by a second specific
    reason (the other kind of product word, or a CPV code of 4 digits or more). A CPV code alone, a keyword on a CPV
    group, or spec words on a CPV group are a category-only match."""
    has = lambda prefix: any(r.startswith(prefix) for r in reasons)
    if has("product class ") or has("model "):
        return True
    cpv = max((int(m.group(1)) for r in reasons if (m := re.search(r"\(depth (\d+)", r))), default=0)
    words = has("keyword ") + has("spec or use case ")
    return words == 2 or (words == 1 and cpv >= 4)


def product_match(profile: SupplierProfile, expected_purchase: str, cpv_prefixes: list[str] | None = None,
                  product_classes: list[str] | None = None, department: str | None = None,
                  ) -> tuple[str | None, float, list[str]]:
    """Best product line of one supplier for one prediction: (line_id, score 0..1, reasons)."""
    best: tuple[str | None, float, list[str]] = (None, 0.0, ["no product line matches"])
    for line in profile.product_lines:  # first line wins a tie, so the result is stable
        s, why = score_line(line, expected_purchase, cpv_prefixes or [], product_classes or [], department)
        if s > best[1]:
            best = (line.line_id, s, why)
    return best


# --------------------------------------------------------------------------- drafting (cheap tier)

class DraftLine(BaseModel):
    name: str
    product_class: str
    models: list[str]
    key_specs: list[str]
    use_cases: list[str]
    departments: list[str]


class DraftProfile(BaseModel):
    description: str
    product_lines: list[DraftLine]


def page_text(url: str, max_chars: int = 6000) -> str:
    from backcast.connectors.http import fetch
    raw = fetch("supplier_web", url, suffix=".html")
    if not raw:
        return ""
    soup = BeautifulSoup(raw, "lxml")
    for t in soup(["script", "style", "nav", "footer", "header", "noscript"]):
        t.decompose()
    return " ".join(soup.get_text(" ").split())[:max_chars]


def draft(supplier_id: str, company: str, urls: list[str], dry_run: bool = False) -> DraftProfile | float | None:
    from backcast.llm.client import complete, estimate_usd, load_prompt, render
    template, version = load_prompt("supplier_profile.v1")
    pages = "\n\n".join(f"URL: {u}\n{page_text(u)}" for u in urls)
    prompt = render(template, company=company, classes=", ".join(sorted(product_classes())), pages=pages)
    if dry_run:
        return estimate_usd("cheap", len(prompt), 5000)
    out = complete(tier="cheap", prompt=prompt, prompt_version=version, workstream="ws6",
                   step=f"supplier_draft:{supplier_id}", schema=DraftProfile, max_tokens=5000)
    if out is not None:
        target = path("data") / "cache" / "supplier_drafts" / f"{supplier_id}.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps({"company": company, "sources": urls, **out.model_dump()}, indent=2))
    return out


if __name__ == "__main__":
    cmd, *args = sys.argv[1:]
    if cmd == "draft":
        dry = "--dry-run" in args
        args = [a for a in args if a != "--dry-run"]
        res = draft(args[0], args[1], args[2:], dry_run=dry)
        print(f"estimate USD {res:.4f}" if dry else (res.model_dump_json(indent=2) if res else "draft failed"))
    elif cmd == "check":
        for p in load_profiles():
            print(p.supplier_id, p.company, len(p.product_lines), "lines", len(p.known_wins), "wins")
