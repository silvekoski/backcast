# ws2 plan: sources (prefilter, research.fi, CORDIS, minutes, press)

Spec: 7.2, 2.2 (K1 to K15), 3. Time box 2.5 hours. LLM slice USD 3.0 (workstream `ws2`).

## Inputs

- Tables `buyers` and `notices` (ws1 part 1).
- research.fi open API, CORDIS open data, Helsinki Ahjo open API, university news pages. All through `connectors/http.py`.

## Outputs

- `engine/backcast/prefilter/keywords/<lang>.yaml` and `prefilter/filters.py`. No LLM calls after the one-time generation.
- Connectors `connectors/research_fi.py`, `cordis.py`, `minutes.py`, `press.py`. Each has `fetch()`, `parse()`, `to_signals()` and a `--dry-run` path.
- Buyer resolution helper `extract/buyer_match.py`. LLM extraction in `extract/grants.py` and `extract/minutes.py` with prompts `prompts/extract_*.md`.
- Table parts `signals/research_fi`, `signals/cordis`, `signals/minutes`, `signals/press`.
- Tests `engine/tests/test_ws2_*.py`.

## Steps

1. Keyword lists first (ws3 and ws5 read them). One cheap call per language. Review by eye.
2. research.fi: funding decisions 2019 to 2026 for dataset buyers. Rules first, cheap tier on the shortlist. FINTIMS must appear.
3. CORDIS: projects with participants that match dataset buyers and pass the prefilter.
4. Minutes: Helsinki Ahjo. Decisions to buy, to invest and to end a contract. Stop after 30 minutes if no source works.
5. Press: Tampere University news (Noodi, Sahkotalo) and similar.
6. Report counts, buyer matches, date ranges, examples and spend.

## Checks

- Every signal has a fetched URL, a public date, an exact quote and a stable `signal_id`.
- Reruns give the same signal ids.
- Under 5% of candidate items reach an LLM. Spend stays under USD 3.0.
