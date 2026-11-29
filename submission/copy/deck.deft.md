Manual plain-English pass (Deft not available, see docs/DECISIONS.md D8).

# Deck copy (final)

Place: the `#/deck` route, 12 slides at 1920x1080 (spec 15.4). Draft: `deck.draft.md` (a copy of `ui/src/deck/deck.draft.md`), rewritten by hand with the spec 0.7 checks.
The deck loads this file first (`ui/src/deck/copy.ts`). A change needs a new build.

Rules: keep each `### key` heading and each `{{placeholder}}`. The deck fills the placeholders from `ui/public/data/*.json` at runtime.
The only numbers written by hand are the two hook facts of the Viran challenge brief (D11).

Slide order (D12, the angles and the dated proof first): 1 title and problem, 2 insight (the angles), 3 proof, 4 playbooks, 5 results, 6 one picture, 7 four steps, 8 3D twin, 9 funnel and cost, 10 supplier brief, 11 MCP, 12 links and team.

## Text

### problem
Public buyers write the specification months before the tender. They often write it with the first supplier who talks to them.

**77 days** is the median time from a call for tenders to the contract start. **1 in 4** EU contracts gets a single bid. *Viran challenge brief.*

### insight.title
The plan is public long before the tender

### insight.body
Backcast reads public traces from before the call for tenders. Papers name an aging instrument or a new method. Research grants name an instrument. Building plans add new laboratories. Prior information notices name equipment.

### insight.caption
Median lead time over the tenders that each method covers. Backtest on {{n_tenders_test}} test tenders, {{test_period}}.

### proof.title
Proof: a dated chain from signal to tender

### proof.body
Every signal has a URL, a public date and an exact quote. Lead time is the number of days from the signal public date to the tender. Every hit traces back to a playbook and its signal.

### proof.caption
Backtest on {{n_tenders_test}} test tenders, {{test_period}}. The hits come from {{hit_buyers}} buyers in {{hit_countries}} countries.

### factory.title
Playbooks that a person can read

### factory.body
A playbook is a readable rule: a trigger, a time window and the item to expect. The playbook factory mines playbooks from real chains and proposes new ones. A playbook goes live only when it beats B1 and B2 on test tenders and works in both folds.

### factory.live
{{n_live_playbooks}}. The playbook factory proposed {{n_proposed}} of them.

### results.title
Results against the baselines

### results.body
The live playbooks made {{hits}} hits on {{hit_tenders}} distinct tenders, with {{false_alarms}} false alarms and {{pending}} pending. Precision is {{precision}}. The median lead time is {{median_lead_days}} days per hit. B1 and B2 missed {{hits_missed_by_baselines}} of the {{hit_tenders}} hit tenders.

### results.limits
Known limits: the dataset covers about one year, so many windows are still open. A false alarm can still be a real tender on a national portal. Many playbooks were tested on the same period, so one of them can pass the gate by luck.

### results.caption
Backtest on {{n_tenders_test}} test tenders, {{test_period}}. The table counts each tender once. LLM cost of {{cost_per_hit}} per hit.

### picture.title
Backcast in one picture

### picture.body
Viran collects, matches and qualifies tenders. Backcast adds one step before them: it finds the need before the tender exists.

### picture.first
Public signals become playbooks. Live playbooks turn new signals into a weekly list for each supplier.

### picture.collect
Every tender from the major platforms.

### picture.match
Each tender against what a company sells.

### picture.qualify
Read the documents and check if the company can win.

### steps.title
How it works in four steps

### steps.1
**Tender detective.** It starts from a real tender and searches back in time: grants, papers, building plans, minutes and contract end dates.

### steps.2
**Playbook factory.** It turns these chains into playbooks and backtests them on tenders it did not learn from.

### steps.3
**Signal desk.** It runs the live playbooks on new data and matches each signal to the real products of a supplier.

### steps.4
**MCP server.** Viran's own Claude can list, run and backtest playbooks, propose new ones, and read chains, signals and briefs.

### twin.title
The 3D twin

### twin.body
Backcast reads the floor plan of a real building. It predicts what each room will buy and links each prediction to its signals.

### funnel.title
The funnel and the cost

### funnel.body
Cheap rules read everything first. Most signals come from rules alone, with no LLM. An LLM reads only the items that pass the prefilter. The line under the chart counts them.

### funnel.budget
LLM spend for the whole project: {{spent_usd}} of a {{total_usd}} budget.

### brief.title
The supplier brief

### brief.body
Each signal comes with a brief: who to contact, a price note and bid notes. When the data has them, the brief also names the incumbent, past prices and questions for pre-market dialogue. Backcast shows contacts in the demo only. It sends nothing.

### mcp.title
Viran's Claude runs Backcast through MCP

### mcp.body
The Backcast MCP server gives Viran's own Claude the same tools as the team. Claude can list playbooks, run them, explain a signal and read the brief.

### mcp.tools
- `list_playbooks(status)`
- `get_playbook(id)`
- `run_playbook(id, as_of, countries)`
- `backtest_playbook(id, fold)`
- `propose_playbooks(n)`
- `get_signals(supplier_id, week)`
- `get_chain(tender_id)`
- `explain_signal(signal_id)`
- `get_brief(signal_id)`
- `get_funnel(run_id)`
- `get_building(building_id)`
- `budget_status()`

### mcp.explain
`explain_signal` returns the full path of a signal:

- the source
- the quote
- the rule
- the playbook
- the score
- the funnel stage

### close.title
Links and team

### close.body
Built for PromptHack 05, Viran challenge "Win before the tender drops".

### links
- Demo: https://silvekoski.github.io/backcast/
- Video: https://silvekoski.github.io/backcast/video/
- Deck: https://silvekoski.github.io/backcast/#/deck
- Repository: https://github.com/silvekoski/backcast
- Backtest report: https://github.com/silvekoski/backcast/blob/main/docs/BACKTEST.md
- MCP guide: https://github.com/silvekoski/backcast/blob/main/docs/INTEGRATION.md

### team
silvekoski, founder. Team "bob the builder".

## Plain-English pass (spec 0.7 checks)

- Facts unchanged: every number is a `{{placeholder}}` filled from `ui/public/data/*.json`, except "77 days" and "1 in 4". Those two come from `docs/sources/viran-brief.md` and the slide cites "Viran challenge brief" (D11).
- Fixes against the draft:
  - results.body said "finds {{hits}} tenders". The backtest counts hits per prediction: 55 hits on 42 distinct tenders (`overall.hits`, `baselines[Backcast].tenders_covered`). The text now says hits on distinct tenders and adds false alarms and pending.
  - results.body now says "per hit", because the table shows the median per tender (`baselines[Backcast].median_lead_days`) and the text the median per hit (`overall.median_lead_days`).
  - proof.caption said "in {{n_countries}} countries". That count is for the whole dataset. The caption now gives the buyers and countries of the hits (`overall.buyers`, `overall.countries`).
  - "official early notices" is now "B1", and "flag" is now "hit", "rule" is now "playbook" where the text means a playbook (one name for one thing).
  - The new results.limits block replaces the first two known limits of `backtest.json`. The first one gives a pending count for all playbooks (1,628), which reads as a contradiction next to the pending count of the live playbooks (156).
  - The new links block lists all six links. `meta.json` has only two.
- Limits: each slide passes the export check of `scripts/export_deck.mjs` (no cut text, no element outside its slide).
- No em dashes, no semicolons, no marketing adjectives, nothing new claimed. Every sentence has 25 words or fewer (insight.body was one sentence of 38 words, now five short sentences).
- Review fixes (2026-11-29, ws9 fixer):
  - steps.1 said "building approvals" and "contract dates". No connector reads approvals. It now says "building plans" and "contract end dates", the same words as the description and the README.
  - steps.4 said "Viran's own Claude runs all of it". No MCP tool runs the tender detective or the weekly signal desk (`engine/backcast/mcp_server.py`, 12 tools). It now names what the tools do, with the same words as the description.
  - brief.body said that each brief names the incumbent, past prices and questions. In `ui/public/data/cards.json`, all 142 kept cards have contacts, a price note and bid notes. Only 45 have questions, 54 name an incumbent and 102 have a median past price. The text now says "when the data has them".
- Review fixes (2026-11-29, ws11 fixer):
  - factory.body said a playbook goes live when "it beats B1 and B2 on test tenders, in both folds". The gate checks `beats_baselines` once over the whole test period. The fold check only needs at least 1 hit and precision of at least 0.1 in each fold (`config.yaml` gate, `docs/BACKTEST.md` gate line). It now says "beats B1 and B2 on test tenders and works in both folds".
  - funnel.body now says why the chart has more signals (11,819) than items read by an LLM (3,774). The prefilter stage counts rule-only signals plus LLM items (11,825, `funnel.json` system run), so 8,051 signals come from rules alone. The slide moves the LLM count to the line under the chart.
  - mcp.explain is now a list with the same six parts, so the card fills the left column. `explain_signal` in `engine/backcast/mcp_server.py` returns these parts.
- Final review fixes (2026-11-29):
  - results.body said "B1 and B2 missed {{hits_missed_by_baselines}} of these hits". That number counts distinct hit tenders (`engine/backcast/backtest/metrics.py`), so it read as 27 of 55 hits. It now says "of the {{hit_tenders}} hit tenders" (27 of 42).
  - The draft is now also in `submission/copy/deck.draft.md` (spec 15.8 item 6). `ui/src/deck/copy.ts` loads this deft file first, so the deck does not change.
