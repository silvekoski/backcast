Manual plain-English pass (Deft not available, see docs/DECISIONS.md D8).

# Video script (final)

Place: the 4:00 video, `video/out/backcast.mp4` (spec 15.3). Source of truth: `video/beats.json` (`"frozen": true`). `npm run bind` fills each number from the repo files and writes `video/script.json`, which the voice and the captions use. Draft: `video-script.draft.md`.

Lead (D12): the hook uses the Viran challenge brief facts (D11), then the pitch line, then the machine, the dated proof and the readable playbook. The UI appears as the place where the proof is visible.

Voice: ElevenLabs `lFlVeySAnvqZnJlprb7g`, model `eleven_v4`, one clip per scene with the previous and next line as context. Measured pace of the final clips: 142 words per minute (523 words in 220 seconds of voice).

Last change: s13, s14, s21 and s22 have new text and new voice clips. s13 gives the median lead per hit, s14 the median lead per tender. The other 22 clips did not change.

## Script

**s00** (part 0, no voice): Intro card: brand/backcast.svg.

**s01** (part 1)

> Viran's challenge brief gives two numbers. From a call for tenders to the contract start, the median is 77 days. And 1 in 4 EU contracts gets a single bid.

Numbers: `call_to_start_days` from docs/sources/viran-brief.md (Viran challenge brief); `single_bid_share` from docs/sources/viran-brief.md (Viran challenge brief)

Screen: Heading "Viran's challenge brief", then two number cards (77 days, 1 in 4), each number on its word. Source line: Viran challenge brief, TED data Dec 2025 to Nov 2026.

Source: docs/sources/viran-brief.md

**s02** (part 1)

> The buyer writes the specification months earlier, often with the first supplier who talks to them. When the tender is public, the race is mostly over.

Screen: A timeline: specification, call for tenders, contract start. Then a real case card: University of Turku, TED 318596-2026, a direct award (VEAT) without a call for tenders.

Source: docs/SPEC.md 1.2, docs/sources/viran-brief.md, cases/turku-microscope.yaml (8 May 2026 VEAT, 2016 EU tender, BergmanLabora AB, EUR 218,026)

**s03** (part 2)

> Viran collects, matches and qualifies tenders. Backcast adds one step before them: anticipate. It finds the purchase before the tender exists.

Screen: The four steps on a rail, Anticipate lights up first.

Source: docs/SPEC.md 1.1

**s04** (part 2)

> We did not find one signal. We built a machine that finds and proves signals.

Screen: The pitch line, word by word.

Source: ui/public/data/meta.json (pitch)

**s05** (part 3)

> Backcast runs from one command line, and every step leaves a trace.

Screen: Tape term-banner: backcast --version with the ASCII logo.

Source: video/tapes/banner.tape

**s06** (part 3)

> The tender detective starts from a real tender: 16 biosafety cabinets for Noodi, a new research building in Tampere. It searches back in time and finds a signal 742 days earlier.

Numbers: `noodi_cabinets` from cases/noodi.yaml (ted:FI:340043-2026, Lot 1: 16 Class II biosafety cabinets); `noodi_chain_lead_days` from ui/public/data/chains.json (chain:ted:FI:340043-2026, earliest_lead_days)

Screen: Tape term-detect: backcast detect --tender ted:FI:340043-2026, the example row with lead_days 742.

Source: cases/noodi.yaml, ui/public/data/chains.json, video/tapes/detect.tape

**s07** (part 3)

> The playbook factory turns these chains into rules. It also proposes new angles of its own. A dry run shows the cost before any model call.

Screen: Tape term-factory: backcast factory run --dry-run. The banner holds until "dry", then the table with the cost estimate.

Source: video/tapes/factory.tape

**s08** (part 3)

> The backtest checks each rule on six months of tenders it never saw. Of 26 playbooks, 5 passed the gate and went live.

Numbers: `test_months` from docs/BACKTEST.md (test period 2026-06-01 to 2026-11-26, about six months); `n_tested` from docs/BACKTEST.md (Multiple testing: 26 playbooks), backtest.json by_playbook (26 rows); `n_live` from ui/public/data/backtest.json (n_live)

Screen: Tape term-backtest: backcast backtest --report, the results table of the published run bt-20261129-050905 (test period, 26 playbooks tested, 5 live, 55 hits).

Source: video/tapes/backtest.tape, ui/public/data/backtest.json (run_id, test_period, by_playbook, n_live, n_candidate, overall), docs/BACKTEST.md

**s09** (part 4)

> Here is the dated proof. Tampere University announced the building on May seventh, twenty twenty-four. The biosafety cabinet tender came on May nineteenth, twenty twenty-six.

Numbers: `noodi_announce_date` from ui/public/data/cases.json ([case_id=noodi].events[kind=press].date|min); `noodi_tender_date` from ui/public/data/cases.json ([case_id=noodi].events[notice_ref=ted:FI:340043-2026].date|min)

Screen: Take R7-cases, zoomed on the Noodi timeline (the Facts panel stays out of the shot): the replay starts.

Source: cases/noodi.yaml

**s10** (part 4)

> The time slider replays each public signal on its real date, with its link and the exact quote.

Screen: Take R7-cases: the slider moves, the events appear.

Source: ui/public/data/cases.json (noodi)

**s11** (part 4)

> Each rule is a playbook that a person can read. This one came from the machine itself.

Screen: Take R3b-playbook (16:9), zoomed on the page top: the list, the click on the playbook, its badges (origin proposed), backtest table and note.

Source: ui/public/data/playbooks.json, playbooks/live/pb-aging-instrument-fleet-replacement.yaml (origin proposed)

**s12** (part 4)

> When papers show three or more instruments of one class at a buyer, seven years old or more, expect a replacement tender in 180 to 720 days.

Numbers: `fleet_min` from playbooks/live/pb-aging-instrument-fleet-replacement.yaml (details.fleet_count gte 3); `age_min` from playbooks/live/pb-aging-instrument-fleet-replacement.yaml (details.age_at_signal_years gte 7); `window_min` from playbooks/live/pb-aging-instrument-fleet-replacement.yaml (window.min_days); `window_max` from playbooks/live/pb-aging-instrument-fleet-replacement.yaml (window.max_days)

Screen: Take R3b-playbook: the note's rule, then a zoom out and a scroll to the YAML and the definition (window 180 to 720 days).

Source: playbooks/live/pb-aging-instrument-fleet-replacement.yaml

**s13** (part 4)

> In the test period, the live playbooks scored 55 hits on 42 tenders, at 66 percent precision. The median hit came 471 days before its tender.

Numbers: `hits` from ui/public/data/backtest.json (overall.hits); `hit_tenders` from ui/public/data/backtest.json (baselines[baseline=Backcast].tenders_covered); `precision` from ui/public/data/backtest.json (overall.precision); `median_lead_days` from ui/public/data/backtest.json (overall.median_lead_days)

Screen: Take R4-backtest: the KPI tiles. Marks on hits (42 distinct tenders), precision and the median lead time of the hit predictions. Callout on 471: median per hit.

Source: ui/public/data/backtest.json (overall: hits, precision, median_lead_days per hit; baselines Backcast tenders_covered), docs/BACKTEST.md (Headline)

**s14** (part 4)

> Per tender, the median lead time is 504.5 days. Prior information notices give 152. The contract clock gives 166.

Numbers: `tender_median_days` from ui/public/data/backtest.json (baselines[baseline=Backcast].median_lead_days); `b1_median_days` from ui/public/data/backtest.json (baselines[baseline=B1].median_lead_days); `b2_median_days` from ui/public/data/backtest.json (baselines[baseline=B2].median_lead_days)

Screen: Take R4-backtest: the baseline table (each row counts distinct tenders, Backcast 505 days, 504.5 rounded) and the lead time chart. Callouts, each on its word: Backcast 504.5 days, B1 152 days, B2 166 days, all median per tender.

Source: ui/public/data/backtest.json (baselines Backcast, B1, B2: median_lead_days per tender)

**s15** (part 4)

> The funnel shows each step and its cost. All model calls cost $4.58, about 4 cents per hit.

Numbers: `llm_cost_total` from ui/public/data/backtest.json (llm_cost_total_usd); `cost_per_hit` from ui/public/data/backtest.json (cost_per_hit_usd)

Screen: Take R5-funnel, then tape term-budget.

Source: ui/public/data/backtest.json (llm_cost_total_usd, cost_per_hit_usd), ui/public/data/budget.json, ui/public/data/funnel.json

**s16** (part 5)

> A new building is a strong signal, because every new room needs new equipment.

Screen: Take R6-buildings: the twin from above.

Source: ui/public/data/buildings/

**s17** (part 5)

> Backcast reads the public floor plan and builds a 3D model. Each room gets what similar rooms needed in past tenders.

Screen: Take R9-twin-replay: the time slider, rooms light up when their signals arrive.

Source: ui/public/data/buildings/, docs/DECISIONS.md D7

**s18** (part 5)

> Click a room to see its evidence: the tender, the date and the quote from the source.

Screen: Take R10-twin-room: a room click opens the evidence panel.

Source: ui/public/data/buildings/

**s19** (part 5)

> Or walk through the building, and see which rooms still wait for their equipment.

Screen: Take R11-twin-walk: the Walk mode game. The technician walks in through the entrance to the first ticket ring, and E opens the evidence panel. A mark on the signal ticket and a callout: the rooms that wait.

Source: ui/public/data/buildings/

**s20** (part 6)

> For a supplier, the signal desk makes a short weekly list: at most 20 signals, each matched to a real product line.

Numbers: `desk_cap` from config.yaml (desk.cap_per_supplier_week)

Screen: Take R1-signals: the queue for one supplier and week, then the Removed tab.

Source: config.yaml (desk.cap_per_supplier_week), ui/public/data/cards.json

**s21** (part 6)

> The brief lists who to contact, past prices for this class, instruments seen in the buyer's papers, and questions to ask.

Screen: Take R2-signal: the signal detail, then the brief section by section, each on its phrase: named contacts, price intel, installed base, then the questions (a mark on the Questions list).

Source: ui/public/data/cards.json

**s22** (part 7)

> Viran's own Claude can run the playbooks, explain every signal and read the briefs, because Backcast is also an M-C-P server.

Screen: Tape term-mcp: Claude Code starts with the backcast server.

Source: video/tapes/mcp.tape, docs/INTEGRATION.md

**s23** (part 7)

> Claude lists the playbooks, explains a signal with its sources, and runs a playbook. Every tool call is on screen.

Screen: Tape term-mcp: list_playbooks, explain_signal with Claude's explanation, the third question, the budget_status result, run_playbook, the answer.

Source: video/tapes/mcp.tape

**s24** (part 8)

> 5 live playbooks. 55 hits. A median lead time of 471 days.

Numbers: `n_live` from ui/public/data/backtest.json (n_live); `hits` from ui/public/data/backtest.json (overall.hits); `median_lead_days` from ui/public/data/backtest.json (overall.median_lead_days)

Screen: Three numbers on cards.

Source: ui/public/data/backtest.json (n_live, overall)

**s25** (part 8)

> We did not find one signal. We built a machine that finds and proves signals.

Screen: Take R8-about: the About page opens with the pitch line. The second sentence goes full screen.

Source: ui/public/data/meta.json (pitch)

**s26** (part 8)

> Backcast. The demo, the code and the backtest report are on GitHub.

Screen: End card: the SVG logo, the demo, code, backtest report and video addresses.

Source: video/video.config.json (url, repo)

## Checks (spec 0.7, step 4)

- Every number, name, date and claim matches its source file (the Numbers line of each scene). The 77 days and the 1 in 4 cite "Viran's challenge brief" (docs/sources/viran-brief.md). `uv run --project .. python vo/check_numbers.py` checks the voice text and the screen text against the source files (23 checks).
- "55 hits on 42 tenders": BACKTEST.md counts 55 hit predictions on 42 distinct tenders. The script never says "55 tenders".
- Per hit and per tender. 471 days is the median lead of the 55 hit predictions (`overall.median_lead_days`), so s13 says "the median hit". 504.5 days is the median of the 42 tenders, with the best lead of each tender (`baselines`, row Backcast). B1 (152 days) and B2 (166 days) count tenders in the same way. So s14 compares per tender with per tender.
- s14 says 504.5 days, as the description, the deck and the release notes do. The s14 callout shows 504.5 days. The UI baseline table rounds it to 505 days. The s13 callout says "median per hit", the three s14 callouts say "median per tender".
- s21 names the four brief sections that the take shows, in the same order: contacts, price intel (past awards of this instrument class at this buyer, with P25, P50 and P75), installed base (the instruments that the buyer's papers name) and questions.
- s22: the backcast MCP server has the tools `list_playbooks`, `run_playbook`, `explain_signal` and `get_brief` (engine/backcast/mcp_server.py). So Claude can run the playbooks, explain a signal and read a brief.
- No em dashes, no semicolons, no marketing adjectives. One name for one thing: tender detective, playbook factory, signal desk, backtest, playbook, signal, hit, lead time, prior information notices (B1), contract clock (B2).
- One idea per sentence. s07 and s13 had two ideas in one sentence in the first draft. Both are split now.
- Spelled out for the voice: the years ("twenty twenty-four", "twenty twenty-six"), the dates ("May seventh", "May nineteenth"), and "M-C-P". The captions show "MCP" (vo/captions.py). "3D", "EU", "$4.58" and the numbers read correctly in the voice test.
- "often" appeared twice in s02. The second one is now "mostly" (the word of the spec 15.7 description).
- Nothing new is claimed. The Turku case is a card on s02 only, because the brief puts the Viran facts first and the Noodi chain carries the dated proof.
- Length: 523 words. With the voice clips, the scene lead-ins and the pauses, the video is 243.4 seconds (4:00 within 5 seconds). The pause after a scene is now 12 frames (it was 18), so the four longer lines fit.
