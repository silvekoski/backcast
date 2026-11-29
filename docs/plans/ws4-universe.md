# ws4 part 2a plan: TED API hit universe

Spec: 7.1 (hit matcher), 7.5. Time box 60 minutes. No LLM.

## Inputs

- Buyers of table `predictions` (all parts) and of table `signals`, with the name variants and reg ids from `buyers`.
- TED search API v3 through `connectors/ted_api.py` (cached, rate-limited).

## Outputs

- `engine/backcast/connectors/ted_universe.py`: bulk fetch, normalize, write part `notices/ted_api_test`.
- `linker/hit_matcher.py`: the candidate index keeps TED API awards only when they have no call.
- `backtest/harness.py`: a match on a TED API notice is a hit, with `hit_origin` "dataset" or "ted_api".
- Tests `engine/tests/test_ws4_universe.py`.

## Steps

1. Collect the buyers. Group them per country, a few buyers per query. Each buyer is in one query only.
2. Fetch 2025-06-01 to 2026-11-26 (train and test). Keep a notice only when a returned buyer name or reg id matches a queried buyer.
3. Skip publication numbers that table `notices` has already. Write the part. Report counts.
4. Harness and matcher changes. Quick check on one playbook and B1, before and after.

## Checks

- Unit tests for the merge (dedupe, buyer check, skip of known notices) and for the origin flag.
- The ws4 harness tests still pass.
