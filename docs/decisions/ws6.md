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
