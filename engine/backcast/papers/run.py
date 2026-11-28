"""ws3 pipeline: OpenAlex works -> methods and acknowledgment snippets -> cheap LLM extraction ->
installed_base/main and signals/openalex.

    uv run python -m backcast.papers.run --dry-run      # OpenAlex and full text only, LLM cost estimate
    uv run python -m backcast.papers.run                # full run
    uv run python -m backcast.papers.run --build-only   # rebuild tables from cached results
"""
from __future__ import annotations

import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import typer
import yaml

from backcast.config import path
from backcast.connectors import openalex as oa
from backcast.extract import papers as ex
from backcast.llm.client import BudgetExceeded, budget_lines, complete_many
from backcast.papers import fulltext
from backcast.papers.installed_base import build_all

OUT = path("data") / "papers"
TERMS = Path(__file__).with_name("instrument_terms.yaml")
# Deep case 9.3: University of Turku, Nikon Ti2 based widefield microscope (TED 318596-2026)
DEEP_QUERIES = [("FI-2458963", "Ti2")]  # "Ti-2" splits into tokens and returns 1,960 noise hits
app = typer.Typer(add_completion=False)


def _slim(w: dict, buyer_id: str) -> dict:
    return {
        "id": w["id"].rsplit("/", 1)[-1], "doi": w.get("doi"), "title": w.get("title") or "",
        "publication_date": w.get("publication_date"), "year": w.get("publication_year"),
        "language": w.get("language") or "en", "ids": w.get("ids") or {},
        "best_oa_location": w.get("best_oa_location"),
        "corresponding_institution_ids": [i.rsplit("/", 1)[-1] for i in w.get("corresponding_institution_ids") or []],
        "authors": [{"name": a["author"]["display_name"], "position": a.get("author_position"),
                     "corresponding": a.get("is_corresponding", False),
                     "institutions": [(i["id"].rsplit("/", 1)[-1], i["display_name"]) for i in a.get("institutions") or []]}
                    for a in (w.get("authorships") or [])[:40]],
        "topic": ((w.get("primary_topic") or {}).get("display_name")),
        "awards": [{"funder": a.get("funder_display_name"), "award_id": a.get("funder_award_id")}
                   for a in w.get("awards") or []],
        "abstract": oa.abstract(w.get("abstract_inverted_index")),
        "queried_buyer": buyer_id,
    }


def pull(top_other: int, cap_fi: int, cap_other: int) -> tuple[list[dict], list[dict], list[dict]]:
    """Resolve buyers and pull works. Returns (resolved buyers, works, per-institution stats)."""
    resolved = oa.resolve_buyers(oa.research_buyers(top_other))
    targets = [b for b in resolved if b["openalex_id"] and (b["country"] != "FI" or b["n_instr"] > 0)]
    query = yaml.safe_load(TERMS.read_text())["openalex_query"]
    works: dict[str, dict] = {}
    stats = []
    for b in targets:
        count, ws = oa.works(b["openalex_id"], query)
        cap = cap_fi if b["country"] == "FI" else cap_other
        kept = 0
        for w in ws:
            if kept >= cap:
                break
            wid = w["id"].rsplit("/", 1)[-1]
            if wid not in works:
                works[wid] = _slim(w, b["buyer_id"])
                kept += 1
        stats.append({"buyer_id": b["buyer_id"], "name": b["name"], "openalex": b["openalex_id"],
                      "hits": count, "pulled": len(ws), "kept": kept})
    by_id = {b["buyer_id"]: b for b in resolved}
    for buyer_id, phrase in DEEP_QUERIES:
        count, ws = oa.fulltext_works(by_id[buyer_id]["openalex_id"], phrase)
        for w in ws:
            works.setdefault(w["id"].rsplit("/", 1)[-1], _slim(w, buyer_id))["deep_case"] = "9.3"
        stats.append({"buyer_id": buyer_id, "name": f"deep case fulltext {phrase}", "hits": count,
                      "pulled": len(ws), "kept": len(ws)})
    return resolved, list(works.values()), stats


def read_snippets(works: list[dict], workers: int = 12) -> list[dict]:
    """Add methods sentences, acknowledgment text and award ids to each work (cached HTTP)."""
    ids = sorted({i for i in map(fulltext.pmc_id, works) if i})
    jats: dict[str, bytes] = {}
    with ThreadPoolExecutor(3) as pool:  # NCBI allows 3 requests per second without a key
        for part in pool.map(fulltext.pmc_batch, [ids[i:i + 20] for i in range(0, len(ids), 20)]):
            jats.update(part)
    print(f"PMC XML: {len(jats)} of {len(ids)} PMC ids")

    def one(w: dict) -> dict:
        try:
            s = fulltext.sections(w, jats.get(fulltext.pmc_id(w) or ""))
        except Exception as e:  # a broken PDF or XML must not stop the batch
            s = {"methods": "", "ack": "", "award_ids": [], "url": None, "origin": None, "error": repr(e)[:200]}
        sents = ex.instrument_sentences(s["methods"])
        source = "methods"
        if not sents:
            sents, source = ex.instrument_sentences(w["abstract"]), "abstract"
        return {**w, "methods_sents": sents, "quote_source": source if sents else None, "ack": s["ack"][:3000],
                "award_ids": s["award_ids"], "fulltext_url": s["url"], "fulltext_origin": s["origin"]}
    with ThreadPoolExecutor(workers) as pool:
        return list(pool.map(one, works))


def ws3_spent() -> float:
    return sum(b["cost_usd"] for b in budget_lines() if b["workstream"] == "ws3")


def affiliations(w: dict) -> str:
    names = Counter(n for a in w["authors"] for _, n in a["institutions"])
    return "; ".join(n for n, _ in names.most_common(6))


@app.command()
def main(dry_run: bool = typer.Option(False, help="No LLM calls; print counts and the cost estimate."),
         build_only: bool = typer.Option(False, help="Rebuild tables from data/papers/*.jsonl, no LLM calls."),
         from_cache: bool = typer.Option(False, help="Reuse data/papers/snippets.jsonl instead of pulling again."),
         top_other: int = 25, cap_fi: int = 80, cap_other: int = 30, max_usd: float = 2.3,
         slice_usd: float = 2.4) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    if build_only or from_cache:
        snippets = [json.loads(x) for x in (OUT / "snippets.jsonl").read_text().splitlines()]
        resolved = json.loads((OUT / "institutions.json").read_text())
    else:
        resolved, works, stats = pull(top_other, cap_fi, cap_other)
        (OUT / "institutions.json").write_text(json.dumps(resolved, ensure_ascii=False, indent=1))
        (OUT / "pull_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1))
        print(f"institutions resolved: {sum(1 for b in resolved if b['openalex_id'])}/{len(resolved)}; "
              f"works kept: {len(works)}; OpenAlex credits this run (upper bound): {oa.credits_used()}")
        snippets = read_snippets(works)
        with (OUT / "snippets.jsonl").open("w") as f:
            for s in snippets:
                f.write(json.dumps(s, ensure_ascii=False) + "\n")
    short = [s for s in snippets if s["methods_sents"]]
    prompts = [ex.build_prompt(s["title"], s["year"], affiliations(s), s["methods_sents"], s["ack"], s["abstract"])
               for s in short]
    est = ex.estimate(prompts)
    print(f"funnel: works {len(snippets)} -> full text {sum(1 for s in snippets if s['fulltext_origin'])} "
          f"-> instrument sentences {len(short)} (methods {sum(1 for s in short if s['quote_source'] == 'methods')}); "
          f"LLM estimate USD {est:.3f} for {len(prompts)} calls (cheap tier)")
    if dry_run:
        return
    if build_only:
        print(json.dumps(build_all(snippets, resolved), indent=1, ensure_ascii=False))
        return
    if est > max_usd:  # keep the shortlist inside the slice: deep case, then Finland, then the rest
        fi = {b["buyer_id"] for b in resolved if b["country"] == "FI"}
        pairs = sorted(zip(short, prompts), key=lambda sp: (sp[0].get("deep_case") is None,
                                                            sp[0]["queried_buyer"] not in fi))
        keep = int(len(pairs) * max_usd / est)
        short, prompts = [s for s, _ in pairs[:keep]], [p for _, p in pairs[:keep]]
    results: list = []
    try:  # chunks, so the real ws3 spend can stop the run before the slice is gone
        for i in range(0, len(prompts), 150):
            if ws3_spent() >= slice_usd:
                print(f"ws3 slice reached (USD {ws3_spent():.3f}); {len(prompts) - i} calls skipped")
                break
            results += complete_many([ex.job(p) for p in prompts[i:i + 150]], max_workers=16)
            print(f"LLM calls {len(results)}/{len(prompts)}, ws3 spend USD {ws3_spent():.3f}")
    except BudgetExceeded as e:
        print(f"budget stop: {e}")
    with (OUT / "extractions.jsonl").open("w") as f:
        for s, r in zip(short, results):
            f.write(json.dumps({"id": s["id"], "extract": r.model_dump() if r else None}, ensure_ascii=False) + "\n")
    report = build_all(snippets, resolved)
    print(json.dumps(report, indent=1, ensure_ascii=False))
    print(json.dumps([b for b in budget_lines() if b["workstream"] == "ws3"], indent=1))


if __name__ == "__main__":
    app()
