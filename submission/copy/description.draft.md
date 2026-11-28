# Description (draft)

Field: PromptHack description. Limit: 5,000 characters, markdown. Source: spec 15.7 starting draft.

Rules (junction-submit): problem, product, one example, how it works in at most four steps, results in at most four bullets, known limits. Do not repeat the tagline or the links.

Deft: paste only the text under "Text". Count the characters again after Deft and after the placeholders are filled.

## Text

Public buyers write the specification months before a tender is published, often with the first supplier who talks to them. By the time the tender is public, the race is mostly over: {{single_bid_share}} EU contracts gets a single bid.

Backcast finds what a buyer will buy before the tender exists. It turns real tenders into playbooks. A playbook is a readable rule, for example "a research infrastructure grant names an instrument, so expect a tender in {{grant_window}}". A factory writes new playbooks by itself and tests them on tenders it did not learn from. Only the playbooks that beat the official early notices go live. Every flag traces back to a rule and a quoted public source.

Example: Tampere University announced its Noodi research building in {{noodi_announce_month}}. {{noodi_gap}} later it tendered biosafety cabinets, incubators and an RF chamber for it. Backcast reads the floor plan of {{twin_building}}, predicts what each room will buy, and shows it in a 3D model you can walk through.

How it works:
1. The tender detective starts from a real tender and searches back in time: grants, papers, building approvals, minutes and contract dates.
2. The playbook factory turns these chains into rules and backtests them against history.
3. The signal desk runs the live rules on new data and matches each signal to a supplier's real products, at most {{desk_weekly_cap}} a week.
4. Viran's own Claude runs all of it through an MCP server.

Results ({{test_period}}, {{n_tenders}} tenders in {{n_countries}} countries):
- {{n_live}} live playbooks, {{n_proposed}} of them proposed by the machine itself
- {{hits}} hits at {{precision}} precision, median lead time {{median_lead_days}} days, against {{b1_median_days}} days for the official early notices
- {{share_over_365}} of hits came {{lead_threshold_months}} months or more before the tender
- LLM cost of {{cost_per_hit}} per hit

Known limits: {{limit_1}} {{limit_2}}

## Placeholders

| Placeholder | Form | Source |
|---|---|---|
| `{{single_bid_share}}` | "1 in 4" | Spec 1.2. The lead confirms a public source for it. |
| `{{grant_window}}` | "6 to 18 months" | The grant playbook in `playbooks/`, field for the lead window |
| `{{noodi_announce_month}}` | "May 2024" | `cases/noodi.yaml`, first event date |
| `{{noodi_gap}}` | "Two years" | `cases/noodi.yaml`, first event to first equipment tender in the text |
| `{{twin_building}}` | "Noodi" or the replacement building | `cases/noodi.yaml` or the twin case file |
| `{{desk_weekly_cap}}` | "20" | `config.yaml`, signal desk weekly limit |
| `{{test_period}}` | date range | `docs/BACKTEST.md` |
| `{{n_tenders}}` | integer | `docs/BACKTEST.md` |
| `{{n_countries}}` | integer, "32" in the spec draft | `docs/BACKTEST.md` |
| `{{n_live}}` | integer | `docs/BACKTEST.md` |
| `{{n_proposed}}` | integer | `docs/BACKTEST.md` |
| `{{hits}}` | integer | `docs/BACKTEST.md` |
| `{{precision}}` | percent | `docs/BACKTEST.md` |
| `{{median_lead_days}}` | integer | `docs/BACKTEST.md` |
| `{{b1_median_days}}` | integer | `docs/BACKTEST.md`, baseline B1 |
| `{{share_over_365}}` | percent | `docs/BACKTEST.md` |
| `{{lead_threshold_months}}` | "12" | `docs/BACKTEST.md`, the threshold used for the share |
| `{{cost_per_hit}}` | "USD 0.00" | `docs/BACKTEST.md` or `backcast budget` |
| `{{limit_1}}`, `{{limit_2}}` | one sentence each | `docs/BACKTEST.md`, known limits |

## Notes

- Grammar: "{{single_bid_share}} EU contracts gets" reads correctly only with "1 in 4". If the value changes, fix the verb.
- The example names three tenders (biosafety cabinets, incubators, RF chamber). Each must be in `cases/noodi.yaml`. If the twin uses another building, rewrite the example for that building.
- The writing lint blocks three words of the spec draft. Paragraph two now says "what a buyer will buy". Step 1 says "building approvals". The B1 bullet says "the official early notices", the same name as in paragraph two. The lead can put the official PIN term back in the final text.
