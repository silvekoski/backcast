Manual plain-English pass (Deft not available, see docs/DECISIONS.md D8).

# Release notes v1.0.0

Place: the GitHub release for tag `v1.0.0` (spec 15.6, item 5). Draft: `release-notes.draft.md`.

## Text

Backcast v1.0.0 is the PromptHack 05 entry for the Viran challenge "Win before the tender drops".

What is in this release:

- `backcast.mp4`: the video, with captions in `backcast.srt`.
- `deck.pdf`: the slide deck.
- `BACKTEST.md`: the backtest report.

What Backcast does:

- The tender detective starts from a real tender and finds the public signals that came before it. Each signal has a URL, a public date and an exact quote.
- The playbook factory turns these chains into readable playbooks and also proposes new angles by itself.
- The backtest runs each playbook on tenders it did not learn from. Only playbooks that beat B1 prior information notices and B2 contract clock go live.
- The signal desk runs the live playbooks on new data and matches each signal to the products of a supplier.
- Through the MCP server, Viran's own Claude can list, run and backtest playbooks, propose new ones, and read chains, signals and briefs.

Dated proof: Tampere University announced the renovation and expansion of its Sähkötalo building on 7 May 2024. The tender for 16 biosafety cabinets for Noodi, its new part, came on 19 May 2026. The lead time is 742 days.

Results (test period 1 Jun 2026 to 26 Nov 2026, 37,303 test tenders):

- 5 live playbooks out of 26 tested. The machine proposed 2 of them.
- 55 hits on 42 distinct tenders at 66.3% precision, with 28 false alarms and 156 pending.
- Median lead time per tender 504.5 days, against 152 days for B1 prior information notices and 166 days for B2 contract clock. Per hit, the median is 471 days.
- LLM cost of USD 0.04 per hit.

The results come from `docs/BACKTEST.md`. The Noodi dates come from `cases/noodi.yaml` and `ui/public/data/chains.json`.

Known limits: the data covers about one year, so many predictions are still pending. 26 playbooks were tested on the same test period. After a Bonferroni correction, only 2 of the 5 live playbooks keep a chance p-value under 0.05. `docs/BACKTEST.md` lists every known limit.

## Sources of the numbers

| Number in the text | Source |
|---|---|
| 7 May 2024, 19 May 2026, 16 biosafety cabinets, 742 days | `cases/noodi.yaml`, `ui/public/data/chains.json` chain:ted:FI:340043-2026 |
| 1 Jun 2026 to 26 Nov 2026, 37,303 | `ui/public/data/backtest.json` test_period, n_tenders_test |
| 5, 26, 2 | `ui/public/data/backtest.json` n_live, by_playbook, n_proposed_live |
| 55, 42, 66.3%, 28, 156 | `ui/public/data/backtest.json` overall, `docs/BACKTEST.md` headline |
| 504.5, 152, 166 days (per tender) | `ui/public/data/backtest.json` baselines[Backcast], baselines[B1], baselines[B2] median_lead_days, `docs/BACKTEST.md` table "Backcast against the baselines" |
| 471 days (per hit) | `ui/public/data/backtest.json` overall.median_lead_days |
| USD 0.04 | `ui/public/data/backtest.json` cost_per_hit_usd 0.041376 |
| 0.05, 2 of 5 | `docs/BACKTEST.md` multiple testing |

## Checks (spec 0.7)

- Facts: every number is in the table above and in the source files (`scripts/check_submission.py`).
- No em dash, no semicolon. Names as in every other material.

## Changes from the draft

- The video length and the slide count are gone. Neither `backcast.mp4` nor `deck.pdf` existed when this text was written, so they could not be counted.
- "the official early notices" is now "B1 prior information notices".
- New "Dated proof" paragraph (D12). The multiple-testing note is part of the known limits.

## Review fixes (2026-11-29)

- "The MCP server lets Viran's own Claude run all of it" claimed too much. No MCP tool runs the tender detective or the weekly signal desk (`engine/backcast/mcp_server.py`, 12 tools). The line now names what the tools do, with the same words as the description.
- The median comparison is now per tender (504.5 against 152 and 166). The median per hit (471) follows in its own sentence, as in the description and the deck.
