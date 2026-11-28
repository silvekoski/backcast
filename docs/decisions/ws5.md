# ws5 decisions: building cascade (engine part)

## D1. Floor plan source

We searched for 45 minutes. We checked the dataset documents, the Tarjouspalvelu tender pages, the Tampere University and SYK pages, the Tampere zoning documents, and the architect.

- No public room-level floor plan of Noodi exists. The tender pages on Tarjouspalvelu need a login after the deadline, so the original drawing files are not available.
- The RF chamber tender has `Appendix_floorplan.pdf`. The dataset has its text only (room SF212A, "Anechoic RF Chamber", "LAB.itc", "37,5 m2"). We use these quotes, but we cannot use the geometry.
- Decision: we use the public Sähkötalo floor plans. Tampere University says that Noodi is built "within the Sähkötalo building".
  - Plans: floors 1, 2 and 3 by Toivo Korhonen, 10.3.1976, from the City of Tampere building control archive.
  - Source: pages 11 to 13 of the building history survey for zoning plan 8757: https://www.tampere.fi/sites/default/files/2022-11/sahkotalo_rakennushistoriaselvitys_09022020_8757.pdf
  - Wing letters and the wings that Noodi replaces: Kuva 19 (SYK) in the zoning report https://www.tampere.fi/sites/default/files/2025-05/8757_selostus_20250519.pdf (page 24). The quote is "Purettavat siivet C, D, G, H, K ja O".
  - Noodi programme per floor: Kuva 20 (SYK, 26/04/2023) in the same report (page 25).
- Licence: a public planning document of the City of Tampere. No open licence is stated. We use it for research and the demo, with attribution. The text is in `sources.PLAN_LICENSE` and in `building.json`.
- We did not generate or draw a floor plan.

## D2. Room granularity

- The 1976 scan is too coarse for room labels. A room in the twin is a wing zone.
- The vision tier gives the retained wings. Each box then moves to the strongest wall line nearby.
- On each floor, the Noodi zone is the box around the demolished wings. These are the wings C, D, G, H, K and L in Kuva 19 of the owner.
- The department of a Noodi zone is the owner's programme text for that floor.
- The walls layer clears the old 1976 walls inside the Noodi zone and keeps a band along its outline.
- The F wing on floor 2 carries the RF chamber room facts (SF212A) from the tender documents.
- Wings M and N were built after 1976, so they are not on the plan.

## D3. Room types

- The room types for the retained wings come from the owner's diagrams (`sources.WING_FACTS`). The vision type is a fallback.
- The room type for a Noodi floor comes from a fixed keyword rule on the programme text: Bio, then Chemistry, then MET-lab, then Material.

## D4. Department rule (K6)

- `twin.DEPT_RULE` maps the programme words to product classes. For example, "MET-lab" maps to biosafety cabinet, incubator, centrifuge and cold storage.
- `twin.TENDER_RULES` places a real tender in the first floor whose programme matches its class.
- For example, biosafety cabinets of the MET faculty go to the floor with "MET-laboratories". Grinding machines go to "Material Science".
- These rules are human rules. They are written in code, and each placement records the rule.

## D5. Real tenders in the twin

- 11 Tampere University tenders name Noodi, Sähkötalo or "new laboratory facility" in the title or in the documents. All 11 are room events with the award date and the winner when an award notice exists.
- When a TED notice exists, the item uses the TED reference and the TED date (for example 340043-2026, 448371-2026, 420958-2026). The earlier Hilma date is in the group data.
- SEM 514087-2026 and micro-CT 512824-2026 are not in table `notices`. A TED full-text search for "Noodi" does not find them. We did not tie them to a room.
- "Laboratoriopesukoneet välinehuollolle (uuteen laboratoriotilaan)" does not name Noodi. We left it out.

## D6. Signal dates

- The zoning proposal for plan 8757 is dated 5.6.2023, and its file is under `/2023-06/`. We use 30.6.2023 with date confidence "medium", because this date is not too early.
- The press releases use the date on the page (7.5.2024 and 28.10.2025).

## D7. Room-to-purchase map

- Anchors: 229 construction award projects (CPV 45) of Finnish universities, research institutes and hospitals. They come from TED history (2016 to 2026) and table `notices`.
- Supply notices: CPV 30, 32, 33, 34, 38, 39, 42 and 48 by the same buyer key in the next 36 months.
- The buyer key joins a property company and its user (Aalto, Helsinki, HUS). It also joins a hospital district and the wellbeing county that followed it.
- SYK owns the buildings of many universities, so we do not link SYK awards to a user.
- Each row has `before_count`, the same count in the 36 months before the award. For hospitals, the counts after and before are close. This shows that a large buyer buys most classes anyway.
- So the map is weak evidence for hospitals, and it is better for universities.
- The cheap tier only suggests room types for each CPV class. `room_map.CLASS_ROOMS` adds a fixed product-class-to-room rule.

## D8. Stoa references

- `refs/junction-2026/stoa-desk` and `stoa-drawings` have no licence file. We did not copy code.
- We wrote new code that follows the ink and walls method (darkness against the paper, thick strokes, a band along the outlines). Nothing goes into CREDITS.md from these references.

## D9. Fit-out mining

- The keyword list is in `cascade/fitout_keywords.yaml` (8 languages). We use it because ws2 has no `fitout_left_to_user` list.
- The SQL prefilter makes one pass over the text. The cheap tier reads only 60 shortlisted documents.
- A quote stays only if it is in the source text. A signal stays only if it names an item class or an item word.
