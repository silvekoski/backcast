Manual plain-English pass (Deft not available, see docs/DECISIONS.md D8).

# Social preview text

Place 1: the social preview image, 1280x640, the `#/cover?social=1` route. `ui/src/pages/Cover.tsx` reads the "Image" block and fills `{{median_lead_days}}` from `ui/public/data/backtest.json` at render time, so that placeholder stays.

Place 2: the GitHub repository description (350 characters at most). Nothing renders it, so this file fills its number.

## Text

### Image

Backcast

See public tenders before they drop.

{{median_lead_days}} days median lead time per hit, {{n_tenders_test}} test tenders

### Repository description

Backcast finds public tenders before the buyer publishes them. Readable playbooks, backtested on 37,303 test tenders, with a quoted source for every signal.

## As rendered

- Image: "Backcast", "See public tenders before they drop.", "471 days", "median lead time per hit, 37,303 test tenders".

## Sources of the numbers

| Number | Source |
|---|---|
| 471 | `ui/public/data/backtest.json` overall.median_lead_days 471.0 |
| 37,303 | `ui/public/data/backtest.json` n_tenders_test (image and repository description) |

## Checks (spec 0.7)

- The repository description has 156 characters, limit 350.
- The image uses the same number and label as the cover.
- No em dash, no semicolon, no new claim.

## Changes from the draft

- "backtested on {{n_tenders}} real tenders" is now "backtested on 37,303 test tenders", the same count as the cover label.
- Review fix (2026-11-29, ws11 fixer): the image label is now the same as the cover label, "median lead time per hit, {{n_tenders_test}} test tenders". "Per hit" keeps 471 apart from the 504.5 days per tender on slide 2 of the deck. Line 2 is the short form of the title, as on the cover.
