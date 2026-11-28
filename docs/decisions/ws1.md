# ws1 decisions (part 1: ingest)

1. **Link-only stub rows.** 3,169 dataset rows have no type, no date and no title. They hold only a portal link. The `Notice` model needs a date and a title. So these rows keep `notice_type` "unknown" and take the first `published_at` and the first title of the same `tender_id`. Every stub has a dated sibling.
   No signal comes from a stub. A contract request asks for a `stub` flag.
2. **Dates.** `published_at` and `deadline` are timestamps with a time zone. They become dates in the Europe/Brussels zone, which is the TED publication zone.
3. **Values.** `value_eur` uses the notice value, or else the sum of the lot values. The currency is the notice currency, or else the first lot currency. A static rate table converts to EUR. The rates are approximate (late 2026) and feed coarse tiers only. An unknown currency gives no value.
4. **Contract dates.** `contract_start` is the earliest lot start and `contract_end` is the latest lot end. `contract_duration_days` is the gap between them, or else the longest lot duration.
5. **TED fields.** `eu_funds` is true when any entry is "eu-funds". `is_framework` is true when any entry is "fa-w-rc", "fa-wo-rc" or "fa-mix". Both are null when `ted_fields` has no such key.
6. **Language.** A static map from the country. Belgium, Luxembourg, Switzerland and "INTL" give null because each has more than one main language.
7. **Buyer grouping.** Union-find per country over the normalized name and the normalized registration id. A registration id keeps only its digits when it has 4 or more digits, without leading zeros. A registration id that has more than 25 different names counts as a placeholder and does not merge. The buyer id is `<country>-<registration digits>`, or `<country>-n-<name slug>` when no id is known.
8. **Buyer type.** Keyword rules on the ASCII-folded name. The first match wins, in this order: defence, ministry, Spanish regional department, hospital, university, school, research institute, utility, region, municipality, central government. A university hospital is a hospital. A Finnish hyvinvointialue is a hospital.
   When no keyword matches, the TED `main_activity` and `buyer_legal_type` fields decide. About 28% of the buyers stay "other".
9. **Contract clock signals.** One signal per notice at most. A signal needs the notice URL. 208 eligible notices have no URL, so they give no signal.
   `quote_en` is a copy of the quote, and `details.needs_translation` is true when the language is not "en". `retrieved_at` is the time stamp of the dataset file.
10. **Documents.** `documents.search()` runs a case-insensitive regular expression over `hf_documents` in DuckDB. The page is the last `--- page N ---` marker before the first match. One search over all documents takes about 6 seconds.

# ws1 decisions (part 2: linking, hit matcher, baselines, TED history)

11. **Procedures.** One procedure per `tender_id` first. The first notice of each type gives `prior_info_ref`, `call_ref`, `award_ref` and `cancellation_ref`. Stubs count only in `notice_refs`.
12. **PIN links beyond `tender_id`.** A PIN-only group (a PIN, no call and no award) links to a call group without a PIN when all of these are true:
    - The resolved `buyer_id` is the same.
    - A 3-digit CPV prefix is the same.
    - `token_set_ratio` of the cleaned titles is 70 or more, and `token_sort_ratio` is 50 or more.
    - The PIN comes 0 to 548 days (18 months) before the call.
    The best PIN wins: the highest title score, then the shortest gap. The PIN group then joins the call procedure, with `link_method` "pin_match".
    `link_confidence` is the title score divided by 100. It is multiplied by 0.9 when no 5-digit CPV prefix is the same.
13. **Title cleaning.** The TED prefix ("Suomi – CPV label – ") is removed. Text is folded to ASCII. Stop words and PIN words ("RFI", "tietopyyntö", "markedsdialog" and so on) are removed. The `token_sort_ratio` guard stops a one-word title from matching every title that contains that word.
14. **A PIN can announce more than one call.** So a PIN can link to more than one procedure, and its `notice_refs` can be in more than one procedure.
15. **Hit matcher score.** The score is 0.4 buyer + 0.3 CPV + 0.3 text.
    - Buyer: 1.0 for the same `buyer_id`. It is 0.9 when the country is the same and the name `token_set_ratio` is 90 or more. A notice with no buyer match is not a candidate.
    - CPV: 1.0 for the same prefix at the configured depth. It is 0.5 for the same 2-digit division, or when the prediction has no CPV.
    - Text: 1.0 when the prediction text and the notice share a product class (multilingual word list in `hit_matcher.PRODUCT_TERMS`). Else it is the share of the prediction's 6-letter word stems that are in the notice title and description.
    - When the class is the same but the notice title is about parts, service, reagents or an upgrade, the text part is 0.4.
    The verdict is "hit" at 0.85 or more. It is "borderline" at 0.7 or more when the text part is 0.2 or more. Else it is "miss".
16. **Candidates.** Competition and prior_info notices, plus award notices of `tender_id` groups that have no call. All origins are candidates. Each candidate has an `origin`, so the harness can count TED history apart from the dataset. There is one candidate per purchase (`tender_id`, or the TED procedure id).
17. **Speed.** The default matcher loads about 18,500 candidates once (about 16 seconds). Indexes are by `buyer_id` and by (country, 3-digit CPV). 20,000 calls take about 2 seconds.
    An unresolved buyer name is first looked up in the buyer name variants. Then a fuzzy name match runs over the candidates of the same country and CPV prefix.
18. **Adjudication.** `adjudicate(candidates)` sends only the "borderline" candidates to the strong tier. It uses the prompt `adjudicate_hit.v1`, workstream "ws1", step "adjudicate_hit", with the client cache. A failed call keeps the verdict "borderline", and the harness must not count it as a hit.
    `adjudicate(candidates, dry_run=True)` returns the cost estimate. A test on 6 real borderline cases cost USD 0.019, and the verdicts were correct.
19. **TED API matching.** The dataset is a sample of tenders, so a correct prediction can have no tender in the data. `match_ted_api()` sends one TED query for each prediction: the buyer name phrase (legal suffix removed), the country, the CPV division (2 digits) and the window. It uses the same score.
    The CPV division is used in the query because generic codes such as 38000000 are common. The score still uses the configured depth.
    The disk cache of `connectors/http.py` keeps the results. Notices that the dataset has are removed. Awards of a TED procedure that has a call in the results are removed.
    Each call is a network request at 1 per second. Call it only for predictions that have no dataset hit and whose window is closed.
20. **Baselines.** The test tenders are the first calls of procedures with `call_date` in the test period.
    - B1 is the earliest of these: a procedure PIN (`tender_id` or `pin_match`), or a `prior_info_notice` signal of the same buyer and 3-digit CPV prefix 0 to 548 days before the call.
    - B2 is the earliest of these: an award signal of the same buyer and CPV prefix, published before the call, with `contract_end` 91 to 365 days after the call (lead from the award publication). Or a cancellation of the same buyer and CPV prefix 0 to 182 days before the call.
    `baseline_rows()` gives `BaselineRow` objects for `backtest.json`.
21. **Baseline predictions.** `baseline_predictions(as_of)` uses contract clock signals (all parts) with `public_date` on or before `as_of`. The windows are:
    - contract_end: end minus 365 days to end minus 91 days.
    - cancellation: the date to the date plus 182 days.
    - prior_info: the date to the date plus 365 days.
    The window start is never before `as_of`. A window that closed before `as_of` gives no prediction. `prediction_id` is "<playbook>:<signal_id>", the same for each `as_of`, so the harness can count one prediction per signal. Single-bid awards give no prediction because they have no window.
22. **TED history scope.** The TED API has no Finnish notices before late 2016 (802 FIN notices in 2016, the first in October). There are three queries:
    - Deep case buyers by Y-tunnus or by name, every CPV.
    - Finnish universities ("yliopisto", "university"), CPV 33, 38, 39 and 45.
    - The five university hospital districts and the wellbeing services counties ("hyvinvointialue"), CPV 331, 38, 391 and 45. Consumables (3314), corrections and modifications are not included.
    Notices that the dataset has are skipped.
23. **TED API field gaps.** Notices before eForms (before about November 2023) have no real title in the API. The title is "Suomi-City: <CPV label>". They also have no description, no winner and no duration.
    For the deep case buyers, the public TED XML (Formex R2.0.9) gives the real title, the description, the duration, the winners and the bid count. Other old notices keep the generic title.
24. **Contract end for TED awards.** An eForms award usually has no duration. The duration comes from the call with the same `procedure-identifier`. The contract end is the conclusion date plus that duration.
    For old deep case awards, the duration comes from the call that the XML names (`NOTICE_NUMBER_OJ`).
25. **TED buyers.** A TED notice maps to an existing buyer by the normalized registration id, then by the normalized name, in the same country. The rest go through `linker.buyers.resolve()` as new entities in part "ted_api". An id that is the same as a dataset id gets the suffix "-ted".
26. **2016/S 120-212960.** This notice is older than the TED API coverage. It comes from the public XML at ted.europa.eu (`XML_ONLY` in `ted_history.py`).
27. **Generic TED titles do not link.** A title such as "Suomi-Oulu: Toimistokalusteet" is only a CPV label. Such titles gave false PIN links between unrelated notices with the same CPV label (698 links in a first run). Now `clean_title()` returns an empty string for them, so they do not link.

## Results (2026-11-29)

- TED history: 4,555 notices in `notices/ted_api` (2016 to 2025). 842 deep case notices have XML fields. 26 new buyers are in `buyers/ted_api`. There are 1,021 signals in `signals/contract_clock_ted`: 605 prior_info_notice, 356 contract_end and 60 single_bid_award.
- Procedures: 17,153 rows in `procedures/main`. There are 285 PIN-to-call links beyond `tender_id`: 207 in the dataset, 74 in the TED history, and 4 between the two. 179 procedures have a PIN by `tender_id`.
- Baselines, test period 2026-06-01 to 2026-11-30, 5,101 test tenders:
  - B1: 317 tenders (6.2%), median lead 106 days.
  - B2: 113 tenders (2.2%), median lead 205 days.
- University Properties of Finland has only 1 notice in the TED API for 2016 to 2025.

## Deep case notices (spec section 9)

| Case | Notice | Date | Note |
|---|---|---|---|
| Tampere biosafety cabinets | ted:FI:340043-2026 | 2026-05-19 | Dataset. HILMA hilma:FI:49199_20260517 is 2026-05-17. Same `tender_id` 01a18e30-b52b-77a0-a0e8-64e8bc336803. |
| Change notice | ted:FI:389510-2026 | 2026-06-08 | Dataset type "competition". The deadline moves from 2026-06-15 to 2026-06-22. |
| Biosafety award | ted:FI:501447-2026, hilma:FI:53628_20260719 | 2026-07-20, 2026-07-19 | Dataset. |
| Incubators | ted:FI:448371-2026 | 2026-06-30 | Dataset. HILMA 2026-06-29. Awards ted:FI:669814-2026 (2026-09-29) and hilma 2026-09-27. |
| RF chamber | ted:FI:420958-2026 | 2026-06-18 | Dataset. Change ted:FI:576004-2026 (2026-08-20). Awards ted:FI:732509-2026 and hilma:FI:59888_20261022 (2026-10-22). |
| SEM | 514087-2026 | 2026-07-24 | Not in the dataset. TED API only. The notice text does not name Noodi or a new laboratory. |
| Micro-CT | 512824-2026 | 2026-07-24 | Not in the dataset. It is a change notice. The first call is 467158-2026 (2026-07-07). The text does not name Noodi. |
| Helsinki TIMS call | ted:FI:39841-2025 | 2025-01-20 | In `notices/ted_api`. |
| Helsinki TIMS award | ted:FI:391708-2025 | 2025-06-17 | Contract signed 2025-06-03, Isotopx Ltd, EUR 602,757. The spec date of 3 June 2025 is the contract date, not the award notice date. |
| Turku VEAT | 318596-2026 | 2026-05-08 | Not in the dataset. EUR 218,026. The text names HILMA 2016-0016596 and TED 2016/S 120-212960. |
| Turku award | 403943-2026 | 2026-06-12 | Not in the dataset. BergmanLabora AB, EUR 218,026. This confirms the aggregator claim. |
| Turku 2016 call | ted:FI:212960-2016 | 2016-06-24 | In `notices/ted_api`, from the TED XML. "Widefield Microscope.", EUR 220,000, deadline 2016-08-17. No award notice is in the TED API. |
