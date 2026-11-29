# Cover image text (draft)

Place: `submission/cover.png`, 1600x1200, rendered from the `#/cover` route (spec 15.5). Every line must read at 400x300, so keep each line short.

Deft: paste only the text under "Text", one line at a time or as one block. Keep the line breaks.

## Text

Backcast

See public tenders before they drop.

{{median_lead_days}} days

median lead time before the tender, {{n_tenders}} tenders in the dataset

## Layout (from brand/MOODBOARD.md)

- Line 1: the title, Fredoka, the largest text. Do not change "Backcast".
- Line 2: the tagline, Inter. Short form of the title field, so it fits at 400x300.
- Line 3: the key number, JetBrains Mono, in `#4a90f0`.
- Line 4: the label of the number, Inter, muted foreground.
- The SVG logo `brand/backcast.svg` in the top left, unchanged.

## Placeholders

| Placeholder | Form | Source |
|---|---|---|
| `{{median_lead_days}}` | integer | `docs/BACKTEST.md` |
| `{{n_tenders}}` | integer | `docs/BACKTEST.md` |

## Notes

- If line 4 is too long at 400x300, drop the part after the comma. The number and "median lead time before the tender" must stay.
