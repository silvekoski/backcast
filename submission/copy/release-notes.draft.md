# Release notes v1.0.0 (draft)

Place: the GitHub release for tag `v1.0.0` (spec 15.6, item 5).

Deft: paste only the text under "Text".

## Text

Backcast v1.0.0 is the PromptHack 05 entry for the Viran challenge "Win before the tender drops".

What is in this release:

- `backcast.mp4`: the {{video_length}} video, with captions in `backcast.srt`.
- `deck.pdf`: the slide deck, {{n_slides}} slides.
- `BACKTEST.md`: the backtest report.

What Backcast does:

- The tender detective starts from a real tender and finds the public signals that came before it.
- The playbook factory turns these chains into readable rules and backtests them on tenders it did not learn from.
- The signal desk runs the live rules on new data and matches each signal to a supplier's products.
- The MCP server lets Viran's own Claude run all of it.

Results ({{test_period}}, {{n_tenders}} tenders):

- {{n_live}} live playbooks, {{n_proposed}} of them proposed by the machine itself.
- {{hits}} hits at {{precision}} precision.
- Median lead time {{median_lead_days}} days, against {{b1_median_days}} days for the official early notices.
- LLM cost of {{cost_per_hit}} per hit.

Every number comes from `docs/BACKTEST.md`. Every signal has a URL, a date and a quote from a public source.

Known limits: {{limit_1}} {{limit_2}}

## Placeholders

| Placeholder | Form | Source |
|---|---|---|
| `{{video_length}}` | "4:00" | `ffprobe` on `video/out/backcast.mp4` |
| `{{n_slides}}` | integer | `deck.pdf` page count |
| `{{test_period}}` | date range | `docs/BACKTEST.md` |
| `{{n_tenders}}` | integer | `docs/BACKTEST.md` |
| `{{n_live}}` | integer | `docs/BACKTEST.md` |
| `{{n_proposed}}` | integer | `docs/BACKTEST.md` |
| `{{hits}}` | integer | `docs/BACKTEST.md` |
| `{{precision}}` | percent | `docs/BACKTEST.md` |
| `{{median_lead_days}}` | integer | `docs/BACKTEST.md` |
| `{{b1_median_days}}` | integer | `docs/BACKTEST.md`, baseline B1 |
| `{{cost_per_hit}}` | "USD 0.00" | `docs/BACKTEST.md` or `backcast budget` |
| `{{limit_1}}`, `{{limit_2}}` | one sentence each | `docs/BACKTEST.md`, known limits |

## Notes

- "PromptHack 05" and "Win before the tender drops" are names. Deft must not change them.
- Spec 0.7 lists release notes as marketing text, so this text goes through Deft.
