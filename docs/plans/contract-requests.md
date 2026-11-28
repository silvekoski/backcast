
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
