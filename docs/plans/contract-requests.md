
## ws1 (2026-11-29)

- `Notice`: add `stub: bool = False`. 3,169 dataset rows are link-only stubs with no date and no title. ws1 fills them from the first notice of the same tender. A flag lets consumers skip them. Until then, skip `notice_type == "unknown"`.

## ws6: award name aliases on SupplierProfile

- Request: add `award_name_patterns: list[str]` to `SupplierProfile`. These are regular expressions over normalized award company names. The by_supplier backtest slice needs them to find the real wins of a supplier.
- Workaround until then: sup-instruments `carl zeiss (oy|ab|aktiebolag|as|a/s|b\.v\.|iberia)` (not Meditec). sup-labfurniture `waldner (laboreinrichtungen|benelux|srl)|labortech waldner|^waldner$` (not Tecnologie Medicali, not Schlosserei). sup-medtech `philips (oy|belgium|polska|ib[eé]rica|medical)`.

## ws3 (2026-11-29)

- `llm.client.complete()`: add an optional `extra: dict | None` that goes into the request body. The cheap tier (claude-haiku-5.5) spends 500 to 1,500 reasoning tokens per call by default. With `reasoning: {"enabled": false}` or a low effort, extraction calls would cost about half. Until then, ws3 uses `max_tokens=3000`.

## Lead: applied on 2026-11-29 01:30

- `Notice.stub` added.
- `SupplierProfile.award_name_patterns` added. ws6: move the patterns into the YAML files.
- `complete(..., extra=None)` added. The cheap and vision tiers now send `reasoning: {"enabled": false}` by default.
- `ui/src/types/backcast.ts` regenerated.

## ws5 part 2 (3D twin)

- Request: add `quote: str | None` and `signal_id: str | None` to `TwinEvent`, or export the signals that twin items cite (for example `buildings/<id>/signals.json` as `list[Signal]`). Twin items cite `constr-*` signal ids. These are not in `chains.json` or `cards.json`, so the room panel shows the ids without their quotes.
- Workaround until then: the panel shows each event title, date and link from `events.json`. It shows a `quote` key on an event when the export has one.

## ws7 part 2: `store.build_duckdb()` fails on DuckDB 2.0.1

- `src.execute(...).arrow()` raises AttributeError: DuckDB 2 removed `.arrow()`. The fix is `.to_arrow_table()` (one word in `db/store.py`).
- Workaround until then: `api.py` catches the error and builds the same file with `ATTACH` and `CREATE TABLE out.<name> AS SELECT * FROM <name>`.

## ws4 (2026-11-29)

- `Window`: add `anchor_from: str | None = None`, a dotted path to the date that the window counts from (default: the signal public date). With an anchor, negative offsets are allowed. The K11 contract end playbook needs it (`details.contract_end`, -365 to -91 days). Workaround: the runtime reads it from the raw YAML and the writer keeps it.
- `BacktestResult`: add `base_rate: float | None` and `lift: float | None` (R18 check). Workaround: the numbers are in docs/BACKTEST.md, `backtest_runs.config_json` and data/backtest/last_run.json.
- `BacktestReport`: add `baseline_results: list[BacktestResult]` (B1 and B2 through the same harness: hits, false alarms, precision). Workaround: they are in the table `backtest_results` with `slice_kind = "baseline"` and in docs/BACKTEST.md.
- docs/PLAYBOOK_SPEC.md: link fields are expressions in the same language as `score.add[].when` (a dotted path still works). `fields.buyer_types` is a filter when it is not empty.

## Twin review fixes (2026-11-29)

- Request: add `"buildings/<id>/signals.json": list[Signal]` and `"buildings/<id>/chains.json": list[ChainExport]` to `models.EXPORT_MODELS`. Workaround until then: `export.BUILDING_EXTRA` holds the two keys, and `ui/src/lib/data.ts` types them.
