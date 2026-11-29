# ws6 decisions: supplier profiles

## Method

- Winners come from `hf_notices.awards` with company names normalized in SQL (lower case, non-alphanumerics removed). The TED API (`winner-name ~ "..."`) adds wins outside the dataset sample.
- A distributor's brand is profiled only when the award notice names the brand. Otherwise we chose a manufacturer that wins under its own name or its own subsidiary.
- Drafts come from the cheap tier (`prompts/supplier_profile.v1.md`, cached in `data/cache/supplier_drafts/`). The YAML files are hand-reviewed versions of the drafts.

## (a) Scientific instruments: Carl Zeiss Microscopy (sup-instruments)

Candidates considered:

| Candidate | Evidence | Verdict |
|---|---|---|
| Carl Zeiss (Carl Zeiss Oy / AB / AS / A/S) | Tampere University "Fast 3D live cell imaging microscope" (ted:FI:760550-2026). University of Helsinki GeminiSEM 460 (TED 196740-2025). SEM wins at Bergen, Chalmers and Gothenburg. Micro-CT at Uppsala. Confocal at Lund, Aarhus, DTU and Helsinki. | Chosen |
| Thermo Fisher (Thermo Electron, FEI) | Jyväskylä EA-IRMS, Oslo LC-HRMS, Copenhagen Orbitrap, Kripos SEM/EDS, UMC Utrecht TEMs. | Strong, but the portfolio is very broad. No Tampere win. |
| JEOL Europe | Twente HR-SEM, NFI SEM/EDX, Clermont TEM. | No Nordic wins in the data. |
| Bruker Nordic | Jyväskylä NMR console (direct award). | One Finnish win only. |
| Spectral AB | Aalto FE-SEM, SGU SEM. | Distributor. The notices do not name the brand. |
| Oy G.W. Berg & Co | Tampere and Helsinki microscopes. | Distributor. The notices do not name the brand. |

Why Zeiss: it wins directly in all five Nordic countries. It covers four product classes that the Tampere, Helsinki and Turku cases need: `electron_microscope`, `confocal_microscope`, `light_microscope` and `micro_ct`. Tampere tenders 514087-2026 (SEM) and 512824-2026 (micro-CT) fall inside its lines. Surgical microscopes (Carl Zeiss Meditec) are a different business. We left them out of the profile and out of `known_wins`.

## (b) Lab furniture: Waldner Laboreinrichtungen (sup-labfurniture)

| Candidate | Evidence | Verdict |
|---|---|---|
| Waldner (Waldner Laboreinrichtungen, Labortech Waldner S.L., Waldner Srl, Waldner Benelux) | 40 or more direct lab furniture and fume hood wins in DE, AT, IT, ES, NL, BE, LT and FR. Dataset row placsp:ES:18055832. | Chosen |
| Oy Teknocalor Ab, Labo Line Oy | Won the Tampere biosafety cabinet tender (ted:FI:501447-2026). | Distributors. The award notice names no brand. |
| Kojair Tech Oy | Finnish biosafety cabinet maker. One TED win (HUSLAB, TED 45998-2024). | Too few wins for a backtest. |
| Köttermann | About ten lab furniture wins in DE, ES and CH. | Fewer wins than Waldner and fewer countries. |

Why Waldner: it has the most direct wins with real lab furniture CPV codes (39180000, 39181000). Its public pages list fume hoods, lab furniture, service modules, media ceilings, gloveboxes and isolators.

Limit: Waldner does not list Class II biosafety cabinets. So the Tampere tender "Biosafety cabinets and glove boxes" matches the Waldner glovebox line, not a cabinet line. A tender for cabinets only gets a weak category match (below 0.1). This is the correct R7 behavior for this supplier. To demo a cabinet match, add a cabinet maker profile later (Kojair is the best Finnish option).

Waldner Tecnologie Medicali (an Italian medical distributor), Schlosserei Waldner and Waldner AG (Swiss construction) are different companies. Their wins are not in `known_wins`.

## (c) Medtech: Philips (sup-medtech)

| Candidate | Evidence | Verdict |
|---|---|---|
| Philips (Philips Oy, Philips Belgium Commercial) | HUS angiography for the heart and lung centre, Kymenlaakso and Päijät-Häme coronary angiography, HUS CT (1+4), MRI patient monitor (Sansia), ICU patient monitors (Etelä-Savo), MRI and hybrid X-ray room at AZ Sint-Jan Brugge. | Chosen |
| Siemens Healthineers (Siemens Healthcare Oy) | CT at HUS, Pohjois-Pohjanmaa and the Helsinki vet hospital, SPECT-CT at Soite, 3T MRI at Pirkanmaa. | Strong, but the wins are mostly radiology. |
| GE HealthCare | Many PL and RO wins, few Nordic wins. | Fewer Nordic wins. |
| Olympus | Endoscopy towers in FI, many consumable lots. | Mostly consumables (spec light, K18). |

Why Philips: its Finnish wins span three departments (cardiology, radiology, intensive care). This gives the department rule (K6) real test cases.

## Product match (R7, K6)

- Deterministic weights: product class 0.5, specific CPV up to 0.2, keyword 0.15, model or spec words 0.1, department fit 0.05.
- A CPV match at division level only (two digits, for example 38000000) adds 0.04. So a category-only match stays below 0.1, and a class match starts at 0.5.
- Spec words only refine a match that has another reason. They never start a match.
- A department that the line does not serve multiplies the score by 0.75.
- Keywords of four characters or fewer (SEM, MRT, REM) need word boundaries. Longer keywords use substring match, so Finnish compound words still match.
- In YAML, the key `no` (Norwegian) and the country code `NO` must be quoted. YAML 1.1 reads them as a boolean.
- Part 2 change: a signal CPV code can be broader than the line code (signal 4521, line 4521461). Such a match now counts as group level (depth 3, 0.1) at most. Before this change, building works contracts matched the lab furniture line at 0.15.

# ws6 part 2: signal desk and briefs

## Playbooks

- The desk uses the ws4 runtime (`factory/runtime.py`) and the ws4 harness data (`backtest/harness.py`). `desk/engine.py` is a thin wrapper. It does not have its own rule evaluator.
- Source order: `playbooks/live`, else `playbooks/candidate`. On 2026-11-29 no playbook is live, so the desk ran on 6 candidate playbooks. Each card from a candidate playbook starts its rule text with "Candidate playbook, not yet gated."
- The contract clock comes from `ContractEndSource` (the ws1 baselines B1 and B2). The card shows the baseline id, for example `B2_contract_end`.
- Rerun: `uv run python -m backcast.desk.run`. It picks up live playbooks as soon as ws4 moves them. LLM calls are cached, so a rerun with the same inputs costs nothing.

## Week and roadmap

- The week is the ISO week of the newest signal date (2026-11-26, so 2026-W48). The as-of date is the Sunday of that week. No signal after that date enters a card. An assert in `desk_run` checks this.
- Roadmap forward rule (`roadmap-firi-2025`, spec 9.4): one prediction per host of each roadmap infrastructure in `cases/fi-roadmap.yaml`. The window is 2026-01-01 to 2027-12-31, clipped to the as-of date.
- The roadmap adds no equipment of its own. Product classes and `expected_purchase` come from research.fi grants with the same infrastructure name (title match of 90 or more). Infrastructures without such a grant get no product class, so they rarely match a supplier.
- Seven roadmap infrastructures reach a card: Euro-BioImaging, Biocenter Finland, Instruct-ERIC, Otanano, INAR RI, MAGICS and the Jyväskylä Accelerator Laboratory.
- The roadmap signals live in the cards only (kind `infrastructure_roadmap`, source `aka`). They are not in table `signals`, because ws6 owns no part of it.

## Ranking (R5, R6, K18)

- Score = playbook precision x product match x lead time fit x value tier weight x specification factor.
- Precision: the test precision in the playbook YAML. When it is empty, the default is the gate minimum (0.10). Today every playbook uses this default.
- Lead time fit, from the as-of date to the middle of the window: 365 days or more gives 1.0. From 180 days it is 0.85, from 90 days 0.7, and below 90 days 0.5. Over 3 years gives 0.6, because a window in 2031 is not actionable this week. No value is zero, so nothing drops early.
- Value tier weight and the specification factor (1.3 for spec-heavy lines, 0.6 for payroll, consumables and cleaning) come from `config.yaml` key `desk`.
- A supplier match needs a product match of 0.15 or more. Below that only the CPV category matches, and category alone is not enough (R7).
- Dedupe key: supplier, buyer (id, else the folded name), unit and product line. The best score wins. The chains merge, and the rule text lists the other playbooks that fired.

## Review pass (R19)

- First a rule: the ws1 hit matcher looks for a matching call for tenders between the newest signal of the prediction and the as-of date. A hit means the tender is already out. The card moves to Removed with the notice reference. Notices after the as-of date are never read.
- Then the cheap tier (`prompts/desk_review.v2.md`) reads the cards in rank order, until 20 cards stay or 40 cards are read. It removes clear noise only and gives a reason.
- Version 1 of the prompt kept seismic sensors matched to patient monitors. Version 2 names that case. It removes a card when the match rests only on a CPV code or one shared word.
- Statuses: the top 20 cards that are not removed are `sent`. Here `sent` means published to the supplier desk of the demo. No message goes to anyone. The other cards are `queued`.

## Briefs (spec 7.11)

- Deterministic parts go to every exported card. The cheap tier writes the pitch (`prompts/brief_pitch.v1.md`) for the 20 sent cards per supplier only.
- Contacts: roles first. Then names from the chain and from papers at the same buyer and product class, each with its source URL. Grant names come from `fundingGroupPerson` in the cached research.fi pages. Minutes give the decision body only.
- The desk never reads contact fields of procurement notices (dataset terms).
- Price intel: `AwardPercentiles`. Bid notes: the most frequent notice language of the buyer, and its most frequent national portal (else TED). A local representative note appears when the buyer country differs from the supplier country and the language is not English.

## Funnel (spec 7.10)

- The desk stages are exact counts. The upstream stages come from the tables and the ledger, and each rule text says so. "Items after the prefilter" is a lower bound: signals from rule-only extractors plus items that an LLM read.
- The LLM cost of a stage is the mean uncached cost per call times the calls of the run. So a rerun from the cache shows the same cost.

## Exports

- `data/desk/cards.json` holds every card of every run, keyed by week. `ui/public/data/cards.json` holds the sent and removed cards and the top 100 queued cards per supplier and week.
