# ws2 part 2 plan: tender detective

Spec: 7.3, 1.4, 2.1 (R2, R3, R4, R9, R17), 2.2 (K19). Time box 2 hours. LLM slice USD 3.0 (workstream `detective`).

## Inputs

- Tables `notices`, `procedures`, `buyers`, `signals` (all producers).
- `suppliers/*.yaml` for the three supplier fields. `cases/*.yaml` for the deep case tenders.
- TED API (through `connectors/ted_api.py`) for deep case tenders that are not in `notices`.

## Outputs

- `engine/backcast/detective/__init__.py` with `detect(sample=None, tender_ref=None, dry_run=False)`.
- `engine/backcast/detective/engine.py`: the 7 steps. `engine/backcast/detective/sample.py`: the stratified sample.
- Prompts `prompts/detective_judge.v1.md` (strong tier) and `prompts/detective_terms.v1.md` (cheap tier).
- Table parts `chains/main` and `funnel_runs/detective`. One step trace per chain in `data/detective/traces/`.
- Tests `engine/tests/test_ws2_detective*.py`.

## Steps

1. Sample: deep case tenders first. Then one tender per country. Then fill six strata (3 supplier fields, new or renewal) in turn, one country at a time.
2. For each tender, run the 7 fixed steps of spec 7.3 and log each step.
3. Dry run first: count the LLM jobs and print the cost estimate. Cut the sample when the estimate is above the slice.
4. Real run. Write chains and the funnel.

## Checks

- Every accepted link has a signal with a URL, a public date and a quote that is exact text of the signal.
- Lead time is 1 to 1,096 days for every link.
- Spend stays under USD 3.0. A rerun costs nothing (LLM cache).
