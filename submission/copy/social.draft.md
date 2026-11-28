# Social preview text (draft)

Place 1: the social preview image, 1280x640 PNG, the same elements as the cover (spec 15.5).

Place 2: the GitHub repository description, set with `gh repo create` (spec 15.6, item 3). GitHub allows 350 characters.

Deft: paste only the text under "Text". Keep the two parts apart.

## Text

### Image

Backcast

See public tenders before they drop.

{{median_lead_days}} days median lead time before the tender

### Repository description

Backcast finds public tenders before they are published. Readable playbooks, backtested on {{n_tenders}} real tenders, with a quoted source for every signal.

## Placeholders

| Placeholder | Form | Source |
|---|---|---|
| `{{median_lead_days}}` | integer | `docs/BACKTEST.md` |
| `{{n_tenders}}` | integer | `docs/BACKTEST.md` |

## Notes

- The image uses the same number and the same label as the cover. Change both or neither.
- The repository description is about 160 characters with the number filled in.
