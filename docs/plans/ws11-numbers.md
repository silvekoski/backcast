# ws11 numbers check: deck, cover and social image

Every number on the 12 slides of `submission/deck.pdf`, on `submission/cover.png` and on `submission/social.png`, with its source.
Run: `bt-20261129-050905` (`ui/public/data/backtest.json`). The deck and the cover read the export files at runtime (`ui/src/deck/data.ts`), so no number is typed into the code.
Checked by eye on the rendered PNGs against the source field (2026-11-29).

Formats: `pct()` shows a ratio with at most one decimal (0.6627 shows as 66.3%). `usd()` shows two decimals, or four decimals below one cent. Lead times are shown as they are in the file, with no rounding (504.5 stays 504.5).

## Slide 1: title and problem

| Shown | Source |
|---|---|
| 77 days | `docs/sources/viran-brief.md` (Viran challenge brief, D11). Cited on the slide. |
| 1 in 4 | `docs/sources/viran-brief.md` (Viran challenge brief, D11). Cited on the slide. |

## Slide 2: insight (the angles)

| Shown | Source |
|---|---|
| B0 call for tenders: 0 days | `backtest.json` `baselines[B0].median_lead_days` = 0.0 |
| B1 prior information notices: 152 days | `baselines[B1].median_lead_days` = 152.0 |
| B2 contract clock: 166 days | `baselines[B2].median_lead_days` = 166.0 |
| Backcast playbooks (live): 504.5 days | `baselines[Backcast].median_lead_days` = 504.5 |
| 37,303 test tenders | `n_tenders_test` = 37303 |
| 1 Jun 2026 to 26 Nov 2026 | `test_period` = ["2026-06-01", "2026-11-26"] |

## Slide 3: proof

| Shown | Source |
|---|---|
| 991 days | `cases.json` `[case_id=noodi].lead_days` = 991 (2023-06-30 to 2026-03-17) |
| 30 Jun 2023, 7 May 2024, 3 Mar 2025, 17 Mar 2026 | `cases.json` `[case_id=noodi].events[].date` (also `cases/noodi.yaml`): the first signal, press and construction event, then the first tender |
| tampere.fi, tuni.fi, hankintailmoitukset.fi | host of each event `url` in `cases.json` |
| English text of the zoning plan quote | `buildings/tuni-sahkotalo-noodi/signals.json` `[signal_id=constr-08e37b76fa929963].quote_en` (language `fi`) |
| Zoning plan 8757 | `cases/noodi.yaml`, first event title |
| 55 hits in the test period | `overall.hits` = 55 |
| 66.3% precision | `overall.precision` = 0.6627 |
| 471 median lead time per hit, in days | `overall.median_lead_days` = 471.0 |
| 67.3% hits a year or more ahead | `overall.share_over_365` = 0.673 |
| 37,303 test tenders, 1 Jun 2026 to 26 Nov 2026 | `n_tenders_test`, `test_period` |
| 27 buyers | `overall.buyers` = 27 |
| 12 countries | `overall.countries` = 12 |

## Slide 4: playbooks

| Shown | Source |
|---|---|
| 21 candidate | `n_candidate` = 21 |
| 5 live | `n_live` = 5 |
| 1 retired | `n_retired` = 1 |
| 5 live playbooks, 2 proposed | `n_live` = 5, `n_proposed_live` = 2 |
| Grant or EU project names an instrument (human): 18, 60%, 435.5 days | `playbooks.json` `backtest.test` of pb-k7-grant-names-instrument. Same in `backtest.json` `by_playbook`: hits 18, precision 0.6, median_lead_days 435.5 |
| Prior information notice names an instrument (mined): 15, 100%, 558 days | pb-m-pin-names-equipment: 15, 1.0, 558.0 |
| Instrument in papers reaches replacement age (human): 10, 50%, 390 days | pb-k16-instrument-aging: 10, 0.5, 390.0 |
| Paper adopts a new method (proposed): 7, 58.3%, 471 days | pb-new-method-needs-instrument-class: 7, 0.5833, 471.0 |
| Aging fleet of the same instrument class (proposed): 5, 83.3%, 498 days | pb-aging-instrument-fleet-replacement: 5, 0.8333, 498.0 |

The test hits of the five live playbooks add up to 55, the same as `overall.hits`.

## Slide 5: results

| Shown | Source |
|---|---|
| 55 hits | `overall.hits` = 55 |
| 42 distinct tenders | `baselines[Backcast].tenders_covered` = 42 (BACKTEST.md: "55 predictions on 42 distinct tenders") |
| 28 false alarms | `overall.false_alarms` = 28 |
| 156 pending | `overall.pending` = 156 |
| 66.3% precision | `overall.precision` = 0.6627 |
| 471 days per hit | `overall.median_lead_days` = 471.0 |
| B1 and B2 missed 27 | `overall.hits_missed_by_baselines` = 27 |
| B0 row: 37,303, 0 days, 0%, 100% | `baselines[B0]`: tenders_covered 37303, median_lead_days 0.0, share_over_365 0.0, share_under_180 1.0 |
| B1 row: 1,572, 152 days, 21.6%, 55.9% | `baselines[B1]`: 1572, 152.0, 0.216, 0.559 |
| B2 row: 998, 166 days, 14%, 56.4% | `baselines[B2]`: 998, 166.0, 0.14, 0.564 |
| Backcast row: 42, 504.5 days, 73.8%, 16.7% | `baselines[Backcast]`: 42, 504.5, 0.738, 0.167 |
| 37,303 test tenders, 1 Jun 2026 to 26 Nov 2026 | `n_tenders_test`, `test_period` |
| $0.04 per hit | `cost_per_hit_usd` = 0.041376 (BACKTEST.md: USD 0.0414). Rounded to two decimals by `usd()`. |

The table counts each tender once (504.5 days, 73.8%). The text counts each hit (471 days, 67.3%). The slide caption says so.

## Slide 6: one picture, slide 7: four steps

No numbers.

## Slide 8: 3D twin

| Shown | Source |
|---|---|
| 18 rooms | `ui/public/data/buildings/tuni-sahkotalo-noodi/building.json` `rooms` (length 18) |
| 54 predicted items | `buildings/tuni-sahkotalo-noodi/items.json` (length 54) |
| 14 already tendered | `items.json`, items with `timeline.tender_published` (14) |
| zoning plan 8757, 9.2.2020 | `building.json` `plan_license` (text of the source) |

## Slide 9: funnel and cost

| Shown | Source |
|---|---|
| Sources scanned: 100. Items read by an LLM: 3,774. (line under the chart) | `funnel.json` `[kind=system].stages[0].count` = 100, `stages[3].count` = 3774. Each is smaller than the next stage, so it is not a funnel step |
| 189,938 / 11,825 / 11,819 / 11,582 / 239 / 55 (chart) | `funnel.json` `[kind=system].stages[1,2,4,5,6,7].count` |
| 6.2%, 99.9%, 98%, 2.1%, 23% | ratios of the chart counts, drawn by the kit `FunnelChart` (11,825/189,938 = 0.0623, 11,819/11,825 = 0.9995, 11,582/11,819 = 0.980, 239/11,582 = 0.0206, 55/239 = 0.230) |
| "Most signals come from rules alone" (copy, no number shown) | `stages[2]` rule: rule-only signals plus LLM items = 11,825, so rule-only signals = 11,825 - 3,774 = 8,051 of 11,819 signals |
| $0.0001 per signal | `cost_per_signal_usd` = 0.000127 (BACKTEST.md: USD 0.0001) |
| $0.04 per hit | `cost_per_hit_usd` = 0.041376 |
| $4.58 of a $30.00 budget | `budget.json` `spent_usd` = 4.575827, `total_usd` = 30.0 |

239 predictions = 55 hits + 28 false alarms + 156 pending (`overall`).

## Slide 10: supplier brief

| Shown | Source |
|---|---|
| Card | `cards.json` `2026-W48:sup-instruments:565cdd4e01` (rank 18, status sent): confocal microscopes at Tampere University Hospital, playbook pb-new-method-needs-instrument-class |
| Window 29 Nov 2026 to 24 Nov 2027 | same card, `window_start` = 2026-11-29, `window_end` = 2027-11-24 |
| Signal public on 24 Nov 2025 | same card, `signals[0].public_date` = 2025-11-24 |
| November 2025, 3D (talking point and question) | same card, `brief.talking_points[0]` and `brief.questions[0]` (generated brief text) |
| EUR 445,000 median past award | same card, `brief.price_intel.p50_eur` = 445000.0 |

## Slide 11: MCP

No numbers. The 12 tool names match `engine/backcast/mcp_server.py`.

## Slide 12: links and team

"PromptHack 05" is the event name.

## Cover (`submission/cover.png`) and social image (`submission/social.png`)

| Shown | Source |
|---|---|
| 471 days, median lead time per hit | `overall.median_lead_days` = 471.0 (counted per hit) |
| 37,303 test tenders (cover and social image) | `n_tenders_test` = 37303 |

## Review fixes (2026-11-29, ws11 fixer)

Re-checked on the new render (`/tmp/deck-shots/*.png`, `/tmp/ws11fix-cover/`): slide 3 events and quote, slide 9 funnel, slide 10 card, the cover and the social label. The PDF has no ellipsis cut left (it had 10 on page 3 and 7 on page 10).
