Manual plain-English pass (Deft not available, see docs/DECISIONS.md D8).

# Cover image text

Place: `submission/cover.png`, 1600x1200, rendered from the `#/cover` route (spec 15.5) with `scripts/render_cover.mjs`. Draft: `cover.draft.md`.

The two placeholders stay in the text on purpose. `ui/src/pages/Cover.tsx` splits the text at `{{median_lead_days}}` into the big number and its label, and fills both values from `ui/public/data/backtest.json` at render time. A literal number here would break that split. The section "As rendered" shows the filled text.

## Text

Backcast

See public tenders before they drop.

{{median_lead_days}} days

median lead time per hit, {{n_tenders_test}} test tenders

## As rendered

- Backcast
- See public tenders before they drop.
- 471 days
- median lead time per hit, 37,303 test tenders

## Sources of the numbers

| Number | Source |
|---|---|
| 471 | `ui/public/data/backtest.json` overall.median_lead_days 471.0 |
| 37,303 | `ui/public/data/backtest.json` n_tenders_test |

## Checks (spec 0.7)

- Lines are short for 400x300. The label has 45 characters filled.
- No em dash, no semicolon, no new claim.

## Changes from the draft

- The label said "{{n_tenders}} tenders in the dataset" (12,850, the whole dataset). The median of 471 days comes from the test period, so the label now names the 37,303 test tenders of that backtest.
- Review fix (2026-11-29, ws11 fixer): the label said "median lead time before the tender, backtest on 37,303 test tenders". Slide 2 of the deck shows 504.5 days, the median per tender, so a bare "median lead time" read as two values for one thing. The label now says "per hit" (471 is `overall.median_lead_days`, counted per hit). It is also shorter, so the cover shows it larger and it reads at 400x300.
- Line 2 is the short form of the title, not the 109-character tagline. The tagline does not read at 400x300. The deck shows the full tagline on slides 1 and 12 (docs/decisions/ws11.md).
