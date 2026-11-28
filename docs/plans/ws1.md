# ws1 Data, part 1: ingest

## Inputs

- data/raw/hf/notices.parquet (28,524 rows), read through DuckDB.
- data/raw/hf/documents.parquet, read only through the `hf_documents` view. The text is not copied.

## Outputs

- Table part `notices/main`: one row per dataset notice, origin "dataset".
- Table part `buyers/main`: resolved buyer entities with a buyer type.
- Table part `signals/contract_clock`: deterministic contract clock signals, one or none per notice.
- Module `connectors/documents.py`: `search()` and `get_text()` over `hf_documents`.

## Steps

1. Transform the notices in DuckDB SQL. Convert values to EUR with a static rate table. Take the contract dates over the lots. Parse `ted_fields`.
2. Resolve buyers with union-find over the normalized name and the normalized registration id, per country. Classify the type with keyword rules. Use the TED legal type and main activity when no keyword matches.
3. Write the resolved `buyer_id` into each notice.
4. Build the contract clock signals with `contract_clock.signals_from_notices()`. Part 2 calls the same function for TED API notices.

## Run

```
uv run python -m backcast.connectors.hf_dataset
uv run pytest -q engine/tests/test_ws1_*.py
```

## Checks

- Notice count is 28,524 and `notice_ref` is unique.
- Every contract clock signal has a URL and a public date.
- Buyer types are correct for 10 known names.
- Document search returns a snippet and a page number.

# ws1 Data, part 2: linking, hit matcher, baselines, TED history

## Inputs

- Table parts `notices/main`, `buyers/main` and `signals/contract_clock` from part 1.
- TED search API v3 through `connectors/ted_api.py`.

## Outputs

- `linker/procedures.py`: table part `procedures/main`.
- `linker/hit_matcher.py`: `match()`, `adjudicate()` and `match_ted_api()` for the ws4 harness.
- `backtest/baselines.py`: B0, B1 and B2 per test tender, and `baseline_predictions(as_of)`.
- `connectors/ted_history.py`: table parts `notices/ted_api`, `buyers/ted_api` and `signals/contract_clock_ted`.
- Prompt `prompts/adjudicate_hit.v1.md`.
- Tests `engine/tests/test_ws1_link*.py`.

## Steps

1. Group the notices by `tender_id`. Then link each PIN to a call with the same buyer, the same 3-digit CPV prefix and a similar title, 0 to 18 months before the call.
2. Hit matcher with in-memory indexes by buyer and CPV prefix. A deterministic score gives hit, borderline or miss. Only borderline cases go to the strong tier.
3. Baselines from procedures and contract clock signals.
4. TED history for the deep case buyers and for Finnish universities, hospitals and wellbeing services counties (CPV 33, 38, 39, 45).
5. Find the deep case notices and report them.

## Run

```
uv run python -m backcast.connectors.ted_history
uv run python -m backcast.linker.procedures
uv run python -m backcast.backtest.baselines
uv run pytest -q engine/tests/test_ws1_link*.py
```

## Checks

- Each procedure has one or more notices. PIN links point backward in time by 0 to 18 months.
- The matcher finds a known tender from its own buyer, CPV and title.
- Baseline predictions use only signals that are public on or before the as-of date.
- Each TED history notice has a URL, a date and an origin of "ted_api".
