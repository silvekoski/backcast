# ws12 part 1 plan: README and docs

Inputs: docs/BACKTEST.md, ui/public/data/backtest.json, budget.json, cases.json, chains.json, cases/*.yaml, config.yaml, docs/sources/viran-brief.md, docs/decisions/*.md, video/beats.json, engine/tests, engine/backcast/mcp_server.py, engine/backcast/adapters/*.py.

Outputs: README.md, docs/DEMO.md, docs/REQUIREMENTS.md, docs/PLAYBOOK_SPEC.md (two ws4 notes), docs/INTEGRATION_ADAPTERS.md (check), CREDITS.md, submission/copy/readme-intro.deft.md, docs/INTEGRATION.md (link and tool check).

Steps:
1. Run the cheap commands (no LLM): --version, budget, funnel, case run (4 cases), brief, and the --dry-run form of fetch, papers, detect, cascade, backtest, factory run, desk. Compare data/tables, ui/public/data and playbooks before and after, so nothing changes.
2. List the MCP tools through the mcp package client and compare them with docs/INTEGRATION.md.
3. Write the README from the numbers below. Copy the results table from docs/BACKTEST.md.
4. Write DEMO.md from the UI routes. Check the clicks on a local preview (port 5183).
5. Fill REQUIREMENTS.md with honest status and proof.

Number sources (working list):
- Hits 55 on 42 distinct tenders, false alarms 28, pending 156, precision 0.6627, median lead 471 days, 67% at 365 days or more, 14% under 180 days, 37,303 test tenders, 27 hits missed by B1 and B2: docs/BACKTEST.md "Headline".
- Baseline table (B0 37,303 / 0, B1 1,572 / 152, B2 998 / 166, Backcast 42 / 504.5): docs/BACKTEST.md "Backcast against the baselines".
- 26 playbooks tested, 5 live: docs/BACKTEST.md "Multiple testing" and "Headline".
- Ledger total USD 4.5757, detective USD 1.5797, factory USD 0.7774, producers USD 1.4983: docs/BACKTEST.md "LLM cost" and ui/public/data/budget.json (spent_usd 4.575827).
- Budget USD 30, stop at USD 27: config.yaml budget.
- Cap 20 signals per supplier per week: config.yaml desk.cap_per_supplier_week.
- Noodi lead time 991 days (2023-06-30 zoning plan proposal to 2026-03-17 first tender): cases/noodi.yaml, ui/public/data/cases.json.
- FINTIMS lead time 741 days (2022-12-13 grant to 2024-12-23 tender): cases/fintims.yaml, cases.json.
- Turku microscope: 2016-06-24 tender, 2026-05-08 VEAT to the incumbent: cases/turku-microscope.yaml. No lead time (cases.json lead_days null).
- fi-roadmap: 21 infrastructures, roadmap 3 Dec 2024: cases/fi-roadmap.yaml summary. No lead time.
- 77 days and 1 in 4: docs/sources/viran-brief.md (Viran challenge brief).
- 11,819 signals, 120 chains, 32 countries: ui/public/data/meta.json.

Checks: every link answers, every number matches its source, each quick-start command that spends no LLM money runs.

Number sources added at the review:
- 40 of 45 sent cards without a unit, 5 with a paper author: ui/public/data/cards.json (status sent, org_unit).
- 1,628 pending over 26 tested playbooks: ui/public/data/backtest.json, sum of by_playbook pending. 156 pending for the 5 live playbooks: backtest.json overall.pending, docs/BACKTEST.md "Headline".
- 34 of 55 hits are TED API notices: docs/BACKTEST.md "Headline".
- 4-minute video: video/src/timeline.json (last scene ends at frame 7200) and video/video.config.json (fps 30), so 240 seconds.
- 27 playbooks (5 live, 21 candidate, 1 retired): backtest.json n_live, n_candidate, n_retired, and the playbooks/ folders.
- 102 Europe PMC files: data/raw/europepmc.
- 18 dataset quotes in the Noodi case: cases/noodi.yaml (source hf).
- 10 rows not met (8 partly met, 2 not met): docs/REQUIREMENTS.md.
