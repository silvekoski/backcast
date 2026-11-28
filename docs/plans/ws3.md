# ws3 Papers and installed base

## Inputs

- Tables `buyers` and `notices` (ws1 part 1).
- OpenAlex API, no key and no email. The free budget is about 1,000 list calls or 100 search calls per day and IP.
- Europe PMC full text XML (open access subset) and open access PDFs with a Creative Commons license.
- Keyword list "instruments" in `engine/backcast/prefilter/keywords/en.yaml` (ws2), plus the brand list in `engine/backcast/papers/instrument_terms.yaml`.

## Outputs

- Table part `installed_base/main`.
- Table part `signals/openalex`: kinds `instrument_seen`, `instrument_aging` and `new_method`, family `papers_grants`.
- `config/lifetimes.yaml`: replacement window per instrument class. All values are assumptions.
- `data/papers/`: institutions.json, pull_stats.json, snippets.jsonl, extractions.jsonl, deep_case_9_3.json.

## Steps

1. Select research buyers: universities, research institutes and university hospitals. Take all of Finland and the 25 largest other buyers by count of CPV 38 or 331 notices.
2. Join each buyer to an OpenAlex institution: fuzzy match on the names, plus a short alias file for wellbeing counties that run university hospitals.
3. Per institution, run one OpenAlex search for instrument brands (2016 to 2026). Keep up to 80 works for Finland and 30 for other countries. Add the deep case query (University of Turku, full text "Ti2").
4. Read the methods and acknowledgment sections. Keep the sentences that name a brand and an instrument type.
5. Send only these sentences, the acknowledgments and the abstract to the cheap tier. Check each quote against the source text.
6. Attribute each instrument to a buyer. Build installed base rows, the fleet rule (K16) and the signals.

## Run

```
uv run python -m backcast.papers.run --dry-run
uv run python -m backcast.papers.run
uv run python -m backcast.papers.run --build-only
uv run pytest -q engine/tests/test_ws3_*.py
```

## Checks

- Every quote in a signal is a sentence of the fetched text.
- Every signal has a URL and a publication date.
- The deep case finds University of Turku papers with a Nikon Ti2, and the installed base flags its age as of 2026-01-01.
- LLM spend stays inside USD 2.5 (workstream "ws3").
