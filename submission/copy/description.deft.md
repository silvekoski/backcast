Manual plain-English pass (Deft not available, see docs/DECISIONS.md D8).

# Description

Field: PromptHack description. Limit: 5,000 characters. Format: plain text, a blank line starts a paragraph, a line that starts with "-" is a bullet. The hub shows each line on its own line (CSS white-space pre-line), so the numbered steps stay a list. Draft: `description.draft.md`. Order (spec 15.7): problem, product, one example, how it works, results, known limits. Lead (D12): the angles, the dated proof and the readable playbooks.

## Text

Public buyers write the specification months before the tender, often with the first supplier who talks to them. The call for tenders comes a median 77 days before contract start, and 1 in 4 EU contracts gets a single bid (Viran challenge brief).

Backcast finds what a public buyer will buy before the tender exists. It reads papers that name an aging instrument or a new method, research grants that name an instrument, and prior information notices that name equipment. Each angle becomes a playbook, a readable rule with a trigger, a time window, the expected item and its known failure modes. Every signal and hit traces back to a playbook and a quoted public source.

Example: the Noodi chain. On 7 May 2024, Tampere University announced the renovation and expansion of its Sähkötalo building. Noodi, the new part, is a hub for experimental research. On 19 May 2026, the university called for tenders for 16 Class II biosafety cabinets and 2 glove boxes for Noodi (TED 340043-2026). The lead time, from the signal public date to the tender, is 742 days. Tenders for an RF chamber (772 days) and for incubators (784 days) followed in June 2026. Backcast also reads the public floor plan of Sähkötalo and shows in a 3D twin what each room will need. A live playbook has a dated case too: a University of Helsinki grant for a mass spectrometer was public 741 days before its tender.

How the engine works:
1. Sources and prefilter. Backcast reads the dataset, older TED notices, research.fi grants, CORDIS projects, OpenAlex methods sections, council minutes and public floor plans. Deterministic filters (CPV code, buyer type, keyword lists in every dataset language) let under 5% of candidate items reach an LLM.
2. Extraction. Claude Haiku reads only that shortlist, with structured output that pydantic checks and a cache, so a rerun costs nothing.
3. Tender detective. It starts from a real tender and searches 36 months back. Deterministic features rank the candidates, and a Claude Sonnet judge accepts or rejects each one with a reason and an exact quote.
4. Playbook factory. It mines patterns from training chains and also proposes new angles. A playbook is YAML. Its trigger makes no LLM call and uses a small safe expression language.
5. Backtest gate. Weekly as-of dates replay tenders the factory never saw, with all TED notices of the same buyers as the hit universe. A playbook goes live only with 5 distinct tenders from 3 buyers, precision of at least 0.10, a median lead of 180 days, a win over B1 prior information notices and B2 contract clock, both test folds, and precision of at least 1.2 times the base rate.
6. Signal desk and MCP. Each week the live playbooks run on new data. Each prediction is matched to a product line of a supplier, at most 20 cards a week, each with a brief. An MCP server gives Viran's Claude 12 tools to list, run and backtest playbooks and to explain each signal.

Why this design:
- No black box. Every flag is a readable rule plus a dated, quoted public source.
- Deterministic first. Filters, links, triggers and scores are code and YAML. LLMs only extract, judge and propose, so the same input gives the same output, at USD 0.04 per hit.
- The machine finds new angles by itself, and the gate rejects every angle that does not beat the official early notices and chance.

Results of the backtest. Test period 1 Jun 2026 to 26 Nov 2026, 37,303 test tenders: 5,101 from the dataset, the rest TED notices of the same buyers.
- 5 live playbooks out of 26 tested. The machine proposed 2 of them and mined 1 from real chains.
- 55 hits on 42 distinct tenders, 28 false alarms and 156 pending. Precision is 66.3%.
- Median lead time per tender of 504.5 days, against 152 days for B1 prior information notices and 166 days for B2 contract clock. Per hit, the median is 471 days, and 67.3% of hits came 365 days or more before the tender. B1 and B2 missed 27 of the 42 hit tenders.
- The run used USD 4.58 of the USD 30 LLM budget.

Known limits:
- The data covers about one year, so many predictions are still pending. Pending is never counted as a false alarm.
- 26 playbooks were tested on the same test period of about six months, so one can pass the gate by luck. After a Bonferroni correction, 2 of the 5 live playbooks keep a chance p-value under 0.05 (0.012 and 0.037). The other 3 do not.
- 35 of the 55 hits are in Finland. Recall on the addressable tenders is 2%.
- Most hits match the tender on buyer, product code (CPV) and words, not on the exact product class.
- National copies of TED notices are not removed, so distinct tender counts can be too high.
- The construction playbooks behind the Noodi example are still candidates. Their lift over the base rate is 0.46 and 0.58, below the gate.

Next steps: resolve the 156 pending predictions as new tenders come in, and remove national copies of TED notices. Then check false alarms against national portals and add signal sources outside Finland.

## Sources of the numbers

| Number in the text | Source |
|---|---|
| 77 days, 1 in 4 | `docs/sources/viran-brief.md` (Viran challenge brief, D11) |
| 7 May 2024 | `ui/public/data/chains.json`, chain:ted:FI:340043-2026, signal press:construction-set-begin-... public_date 2024-05-07. Also `cases/noodi.yaml` |
| 19 May 2026, TED 340043-2026 | `ui/public/data/chains.json` tender_published, `cases/noodi.yaml` |
| 16 Class II biosafety cabinets, 2 glove boxes | `cases/noodi.yaml` (event 2026-05-19) |
| 742 days | `ui/public/data/chains.json`, chain:ted:FI:340043-2026, earliest_lead_days |
| RF chamber 772 days, 18 Jun 2026 | `ui/public/data/chains.json`, chain:ted:FI:420958-2026 |
| incubators 784 days, 30 Jun 2026 | `ui/public/data/chains.json`, chain:ted:FI:448371-2026 |
| 741 days (FINTIMS grant 13 Dec 2022, tender 23 Dec 2024) | `cases/fintims.yaml`, `ui/public/data/chains.json` chain:ted:FI:790608-2024 (signal rfi:71205) |
| 20 signals | `config.yaml` desk.cap_per_supplier_week |
| 1.2 | `config.yaml` gate.min_lift, `docs/BACKTEST.md` gate checks |
| 1 Jun 2026 to 26 Nov 2026 | `ui/public/data/backtest.json` test_period |
| 37,303 and 5,101 | `ui/public/data/backtest.json` n_tenders_test, `docs/BACKTEST.md` headline |
| 5 live, 26 tested, 2 proposed, 1 mined | `ui/public/data/backtest.json` n_live, n_proposed_live, by_playbook (26 rows), `docs/BACKTEST.md` headline origins |
| 55 hits, 42 distinct tenders, 28 false alarms, 156 pending (also in Next steps) | `ui/public/data/backtest.json` overall, `docs/BACKTEST.md` headline |
| 66.3% | `ui/public/data/backtest.json` overall.precision 0.6627, shown as the UI formats it |
| 504.5 days per tender, 152, 166 days | `ui/public/data/backtest.json` baselines[Backcast], baselines[B1], baselines[B2] median_lead_days (per tender covered). `docs/BACKTEST.md` table "Backcast against the baselines" |
| 471 days per hit | `ui/public/data/backtest.json` overall.median_lead_days (per hit) |
| 67.3% | `ui/public/data/backtest.json` overall.share_over_365 0.673 |
| 27 of the 42 hit tenders | `ui/public/data/backtest.json` overall.hits_missed_by_baselines (distinct hit tenders, `engine/backcast/backtest/metrics.py`) and baselines[Backcast].tenders_covered 42 |
| USD 0.04 | `ui/public/data/backtest.json` cost_per_hit_usd 0.041376 |
| USD 4.58, USD 30 | `ui/public/data/budget.json` spent_usd 4.575827, total_usd 30 |
| 0.012, 0.037, 0.05, 2 of 5 | `docs/BACKTEST.md` multiple testing (adjusted p of pb-m-pin-names-equipment and pb-aging-instrument-fleet-replacement) |
| 35 of 55 in Finland | `ui/public/data/backtest.json` by_country FI hits 35 |
| 2% | `ui/public/data/backtest.json` overall.recall_addressable 0.0202 |
| 0.46 and 0.58 | `docs/BACKTEST.md`, lift of pb-construction-project-fitout-equipment and pb-k3-construction-fitout |

## Checks (spec 0.7)

- Length and format: counted by `scripts/check_submission.py`. Plain text, no markdown marks, no links, no tagline repeat.
- Facts: every number is in the table above. The checker also finds each number in the source files.
- Names: one name for one thing. Backcast, playbook, signal, tender detective, playbook factory, signal desk, backtest, hit, false alarm, pending, lead time, B1 prior information notices, B2 contract clock, live, candidate, proposed, mined. The angles in the product paragraph are the angles of the 5 live playbooks, with the same words as deck insight.body. "Building plans" and "contract end dates" in step 1 are the same words as in the README and the deck.
- No em dash, no semicolon. Sentences of 25 words or fewer.

## Changes from the draft

- The draft placeholders are filled from the files in the table. "the official early notices" is now "B1 prior information notices" (the official term).
- The example now uses the dates and the lead time of the Noodi chain in `chains.json`. "Two years later" became the exact dates and 742 days.
- New paragraph with the FINTIMS and Turku cases (D12). The review fixes below removed the Turku case.
- The "6 to 18 months" window of the draft is gone. The live grant playbook uses another window (60 to 900 days), and the text needs no window.
- Results: 55 hits are on 42 distinct tenders. The text says both, because a hit is a prediction and two predictions can hit one tender.
- Known limits: six bullets from `docs/BACKTEST.md`, with the multiple-testing note and the failed construction playbooks.

## Review fixes (2026-11-29)

- Problem: two sentences, with the Viran challenge brief cited (junction-submit rule). Product: four sentences.
- "Every flag traces back to a playbook, a rule and a quoted public source" is now "Every signal and hit traces back to a playbook and a quoted public source". "Flag" is not in the term list, and "a rule" read as a second thing.
- "Building news" is now "building plans", as in the README and the deck. "Contract dates" is now "contract end dates" in both places.
- The Turku case is gone. The tender detective accepted none of its 10 signals (chain:ted:FI:318596-2026, families empty, earliest_lead_days null), so it is not a Backcast find. One worked example (Noodi) and one dated case of a live playbook (FINTIMS) stay, under D12. See `docs/decisions/ws9-part2.md` D4.
- "Viran's own Claude can run every step" claimed too much. The 12 MCP tools in `engine/backcast/mcp_server.py` list, run and backtest playbooks, propose playbooks, and read chains, signals, briefs, the funnel, buildings and the budget. No tool runs the tender detective or the weekly signal desk. The sentence now names what the tools do.
- "At most 20 signals" is now "at most 20 signal cards". The cap counts cards (`engine/backcast/desk/run.py`, `config.yaml` desk.cap_per_supplier_week), and a card can hold more than one signal.
- The lead time comparison mixed a median per hit (471) with medians per tender (152, 166). It now compares per tender (504.5 against 152 and 166) and gives 471 as the median per hit.
- "CPV" is now "product code (CPV)". "VEAT" left with the Turku case.
- New "Next steps" paragraph (the PromptHack guide asks for what comes next). Each step answers a known limit.

## Final review fixes (2026-11-29)

- Angles: the product paragraph named building plans and contract end dates, but no live playbook uses them. The construction playbooks are candidates (lift 0.46 and 0.58). pb-k11-contract-end fails the lead time check.
- The paragraph now names the angles of the 5 live playbooks. Papers: pb-k16-instrument-aging, pb-aging-instrument-fleet-replacement and pb-new-method-needs-instrument-class. Research grants: pb-k7-grant-names-instrument. Notices that name equipment: pb-m-pin-names-equipment, the source of the 15 contract_clock hits.
- Deck insight.body names the same angles. Building plans stay only in the Noodi example, which the known limits mark as a candidate.
- "B1 and B2 missed 27 of the hits" is now "27 of the 42 hit tenders". `hits_missed_by_baselines` counts distinct hit tenders, not hits. The deck results.body has the same fix. `docs/BACKTEST.md` is frozen and keeps its words.
- How it works: the four bullets are now the numbered steps 1 to 4 (junction-submit, spec 15.7 template).
- Decision on FINTIMS (replaces `docs/decisions/ws9-part2.md` D9): the FINTIMS paragraph is now one sentence at the end of the Noodi example. The description has one example (junction-submit). The sentence keeps the only dated case of a live playbook (D12), because the Noodi playbooks are candidates. Do not flag the sentence as a second example.
